# Thay đổi dữ liệu

## Tách triển khai ứng dụng khỏi thay đổi lược đồ và dữ liệu

Một bản triển khai ứng dụng thường đi kèm thay đổi database: thêm cột, tạo index, đổi kiểu dữ liệu, chuyển bảng hoặc cập nhật cách đọc và ghi dữ liệu. Nếu gộp tất cả vào một thao tác duy nhất, nhóm có thể gặp tình huống ứng dụng mới đã chạy nhưng migration chưa hoàn tất, hoặc rollback ứng dụng khiến phiên bản cũ không còn đọc được schema mới. Rủi ro tăng lên khi nhiều replica chạy đồng thời, khi rollout kéo dài hoặc khi một phần request vẫn được xử lý bởi phiên bản cũ.

Tách triển khai ứng dụng khỏi thay đổi lược đồ và dữ liệu nghĩa là quản lý chúng như các bước có vòng đời, điều kiện và bằng chứng riêng. Schema được chuẩn bị theo hướng tương thích; ứng dụng mới được triển khai khi các điều kiện dữ liệu đã sẵn sàng; dữ liệu được chuyển đổi theo từng giai đoạn; cấu trúc cũ chỉ bị loại bỏ sau khi không còn phiên bản hay consumer nào phụ thuộc.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cách tiếp cận này giúp rollout có thể dừng, tiếp tục hoặc quay về phiên bản ứng dụng trước mà không làm database rơi vào trạng thái không tương thích. Nó cũng làm rõ rằng rollback mã ứng dụng không tự động đảo ngược dữ liệu đã ghi.

### 1. Vì sao không nên gộp application deployment và database migration?

Ứng dụng và database có đặc điểm thay đổi khác nhau:

- Artifact ứng dụng thường có thể thay thế hoặc chạy song song theo phiên bản.
- Database chứa trạng thái lâu dài, được nhiều instance và nhiều dịch vụ cùng sử dụng.
- Migration có thể khóa bảng, ghi lại nhiều dữ liệu, tạo index lâu hoặc làm thay đổi cách diễn giải dữ liệu.
- Một thay đổi schema có thể không đảo ngược được nếu ứng dụng mới đã ghi dữ liệu theo định dạng mới.
- Phiên bản cũ và mới có thể cùng chạy trong rolling, blue-green hoặc canary rollout.

Ví dụ, phiên bản `orders-api 3.2` muốn đổi cột `shipping_address` từ chuỗi tự do sang cấu trúc JSON. Nếu migration đổi kiểu và xóa cột cũ ngay trước khi triển khai, replica `3.1` còn chạy có thể thất bại khi truy vấn. Nếu triển khai ứng dụng mới trước nhưng schema chưa có cấu trúc cần thiết, phiên bản `3.2` cũng không thể khởi động hoặc xử lý request.

Tách các bước cho phép nhóm chuẩn bị schema trước, triển khai mã tương thích với cả trạng thái cũ và mới, chuyển dữ liệu có kiểm soát rồi mới loại bỏ cấu trúc cũ. Nhờ đó, trong phần lớn vòng rollout, cả phiên bản ứng dụng cũ và mới đều có thể hoạt động với cùng database.

### 2. Phân biệt schema migration, data migration và application deployment

Ba loại thay đổi thường liên quan nhưng không giống nhau:

| Hoạt động | Thay đổi chính | Ví dụ | Rủi ro cần quản lý |
|---|---|---|---|
| Schema migration | Cấu trúc và ràng buộc database | Thêm cột, bảng, index, constraint hoặc view | Lock, thời gian thực thi, tương thích với phiên bản đang chạy |
| Data migration | Giá trị và cách biểu diễn dữ liệu hiện có | Backfill cột mới, chuẩn hóa địa chỉ, chuyển dữ liệu giữa bảng | Tính toàn vẹn, mất dữ liệu, tải database và khả năng chạy lại |
| Application deployment | Mã và cấu hình của tiến trình ứng dụng | Triển khai binary/container image mới | Startup, API behavior, dependency và tương thích schema |

Một thay đổi tính năng có thể cần cả ba hoạt động. Tuy nhiên, nên xác định thứ tự và điều kiện riêng cho từng hoạt động thay vì xem chúng như một gói không thể tách.

Schema migration thường có thể được chạy bằng một job hoặc pipeline riêng với quyền database giới hạn. Data migration có thể kéo dài nhiều giờ hoặc nhiều ngày và cần checkpoint. Application deployment có thể diễn ra nhiều lần trong khi migration dữ liệu vẫn tiếp tục. Cách phân chia này giúp nhóm quan sát tiến độ và xử lý lỗi đúng lớp.

### 3. Tương thích giữa nhiều phiên bản ứng dụng

Trong quá trình rollout, phiên bản cũ và mới thường cùng tồn tại. Một schema an toàn cho rollout cần được đánh giá với tất cả phiên bản có thể truy cập database trong khoảng thời gian đó.

Hai khái niệm quan trọng:

- **Backward compatibility:** schema hoặc dữ liệu mới vẫn cho phép phiên bản ứng dụng cũ tiếp tục hoạt động.
- **Forward compatibility:** phiên bản ứng dụng mới có thể hoạt động với schema hoặc dữ liệu cũ trong giới hạn đã thiết kế.

Với rolling deployment, cần cả hai chiều trong giai đoạn chuyển tiếp: phiên bản cũ phải chịu được schema đã được mở rộng; phiên bản mới phải xử lý được dữ liệu chưa chuyển đổi hoàn toàn. Tùy loại thay đổi, có thể đạt tương thích bằng cách thêm cột nullable, dùng default, đọc fallback hoặc ghi song song trong một thời gian.

Không phải mọi thay đổi đều có thể tương thích ngược và xuôi. Đổi tên hoặc xóa cột, đổi kiểu dữ liệu không tương thích, thay đổi semantics của giá trị hoặc siết constraint có thể làm một phiên bản thất bại. Những thay đổi đó cần được chia thành các bước nhỏ, giữ cấu trúc cũ trong giai đoạn chuyển tiếp.

### 4. Mô hình Expand-and-Contract

**Expand-and-contract** là cách chia một thay đổi phá vỡ tương thích thành các bước mở rộng trước và thu hẹp sau. Ý tưởng là thêm cấu trúc mới trong khi vẫn giữ cấu trúc cũ, chuyển ứng dụng và dữ liệu sang cấu trúc mới, rồi chỉ xóa cấu trúc cũ khi mọi consumer đã chuyển xong.

Một chu kỳ điển hình:

1. **Expand:** thêm cột, bảng, index hoặc API mới mà không xóa cấu trúc cũ.
2. **Deploy compatible code:** triển khai phiên bản có thể đọc/ghi theo cách tương thích với cả hai cấu trúc.
3. **Migrate/backfill:** chuyển dữ liệu hiện có sang cấu trúc mới, có checkpoint và xác minh.
4. **Switch reads:** chuyển dần việc đọc sang cấu trúc mới sau khi dữ liệu đã sẵn sàng.
5. **Stop old writes:** ngừng ghi vào cấu trúc cũ sau khi xác nhận không còn consumer cần nó.
6. **Contract:** xóa cột, bảng, index hoặc code cũ trong một lần thay đổi riêng.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Schema cũ và ứng dụng cũ"] --> B["Expand: thêm cấu trúc mới"]
    B --> C["Deploy mã tương thích"]
    C --> D["Backfill và đồng bộ dữ liệu"]
    D --> E["Đọc từ cấu trúc mới"]
    E --> F["Ngừng ghi và dùng cấu trúc cũ"]
    F --> G["Xác minh không còn consumer cũ"]
    G --> H["Contract: xóa cấu trúc cũ"]
    H --> I["Ứng dụng và schema chỉ còn mô hình mới"]
~~~

Các bước có thể kéo dài qua nhiều release. Không cần thực hiện expand, backfill, switch và contract trong cùng một cửa sổ triển khai. Việc giữ cấu trúc cũ trong thời gian chuyển tiếp tạo cơ hội dừng rollout hoặc khôi phục phiên bản ứng dụng khi phát hiện vấn đề.

### 5. Ví dụ đổi tên một cột an toàn

Giả sử database có cột `customer_name`, nhóm muốn chuyển sang `display_name`. Đổi tên trực tiếp bằng một lệnh `ALTER TABLE ... RENAME COLUMN` có thể làm phiên bản ứng dụng cũ không còn hoạt động.

Một cách triển khai theo giai đoạn:

**Giai đoạn 1 — Expand:** thêm cột mới, giữ cột cũ:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name TEXT;
~~~

**Giai đoạn 2 — Deploy tương thích:** phiên bản ứng dụng mới có thể đọc `display_name` nếu có giá trị, nếu chưa có thì fallback sang `customer_name`. Trong giai đoạn chuyển tiếp, ứng dụng mới ghi giá trị phù hợp vào cả hai cột hoặc dùng một cơ chế đồng bộ có kiểm soát. Cần lưu ý các replica cũ vẫn chỉ ghi `customer_name`; dual-write trong phiên bản mới không tự đồng bộ những thay đổi do phiên bản cũ tạo ra.

Để xử lý các lần ghi từ phiên bản cũ, có thể dùng trigger/CDC trong giai đoạn chuyển tiếp, hoặc đợi đến khi mọi old writer đã dừng rồi chạy một lượt catch-up backfill và reconciliation cuối. Không chuyển đọc sang `display_name` khi vẫn còn writer cũ có thể cập nhật `customer_name` mà không đồng bộ sang cột mới.

**Giai đoạn 3 — Backfill:** sao chép dữ liệu cũ sang cột mới theo batch:

~~~sql
UPDATE customers
SET display_name = customer_name
WHERE display_name IS NULL;
~~~

Lệnh trên chỉ minh họa lượt sao chép ban đầu cho những hàng chưa có giá trị mới. Điều kiện `display_name IS NULL` không đồng bộ một thay đổi về `customer_name` nếu hàng đó đã có `display_name`; do đó, nó không thay thế CDC, trigger hoặc reconciliation khi old writer còn hoạt động. Với bảng lớn, không nên chạy một câu lệnh cập nhật toàn bảng trong giờ cao điểm mà chưa đánh giá lock, WAL/transaction log, replication lag, I/O và thời gian thực thi. Nên chia batch theo khóa hoặc phạm vi, có checkpoint và giới hạn tốc độ.

**Giai đoạn 4 — Switch reads:** sau khi xác minh dữ liệu mới đã đầy đủ, ứng dụng chuyển sang đọc `display_name`. Vẫn giữ `customer_name` để các phiên bản cũ hoặc consumer chưa chuyển tiếp tục hoạt động.

**Giai đoạn 5 — Stop old writes:** khi không còn phiên bản hoặc job nào cần cột cũ, dừng ghi vào `customer_name`. Theo dõi thêm trong khoảng thời gian đủ dài để phát hiện consumer bị bỏ sót.

**Giai đoạn 6 — Contract:** trong một migration riêng, xóa cột cũ sau khi rollback window đã kết thúc và việc khôi phục dữ liệu đã được đánh giá:

~~~sql
ALTER TABLE customers
DROP COLUMN customer_name;
~~~

Lệnh contract là thay đổi phá vỡ tương thích và cần được review kỹ. Nếu còn một ứng dụng, báo cáo hoặc job đọc cột cũ, việc xóa sẽ gây lỗi dù API chính đã hoạt động ổn định.

### 6. Tách migration khỏi startup của mọi replica

Một lỗi thiết kế thường gặp là để mỗi instance ứng dụng tự chạy migration khi khởi động. Trong rolling deployment, nhiều replica có thể khởi động gần như cùng lúc và cùng cố gắng thay đổi schema.

Điều này có thể gây:

- Nhiều tiến trình chạy cùng một migration.
- Tranh chấp lock hoặc deadlock.
- Replica khởi động chậm và bị startup probe đánh fail.
- Một số replica chạy code mới trong khi migration chưa hoàn tất.
- Khó xác định migration nào đã commit khi rollout thất bại.
- Quyền database của ứng dụng phải rộng hơn mức cần thiết.

Một mô hình an toàn hơn là chạy migration qua một job/pipeline có kiểm soát:

1. Xác định migration cần chạy cho release.
2. Kiểm tra trạng thái hiện tại của schema và migration history.
3. Lấy lock hoặc dùng cơ chế bảo đảm chỉ một migration runner thực hiện tại một thời điểm.
4. Chạy migration bằng principal riêng có quyền đúng phạm vi.
5. Xác minh schema sau migration.
6. Chỉ sau khi điều kiện đạt mới cho phép rollout ứng dụng phụ thuộc vào schema mới.

Ứng dụng runtime thường chỉ cần quyền đọc/ghi dữ liệu nghiệp vụ. Quyền tạo bảng, xóa cột hoặc thay đổi schema nên được giới hạn cho migration identity. Nếu nền tảng không có job riêng, cần có cơ chế leader/lock và đảm bảo migration idempotent để tránh nhiều instance cùng thực hiện.

### 7. Migration history, versioning và idempotency

Hệ thống migration thường lưu lịch sử các thay đổi đã áp dụng, gồm version hoặc identifier, thời điểm, trạng thái và đôi khi checksum. Lịch sử này giúp pipeline biết migration nào đã chạy và tránh áp dụng lại một cách vô tình.

Một migration nên có:

- Identifier/version duy nhất và thứ tự rõ ràng.
- Mô tả mục đích và phạm vi thay đổi.
- Điều kiện trước khi chạy (precondition).
- Thao tác thực hiện và điều kiện hoàn tất.
- Kiểm tra sau khi chạy (postcondition).
- Đánh giá lock, thời gian, tải và khả năng rollback.
- Chủ sở hữu và liên kết với release hoặc change record.

**Idempotency** là khả năng chạy lại một thao tác mà không tạo thêm tác động sai lệch khi nó đã được áp dụng. Không phải mọi DDL đều tự idempotent. Có thể dùng điều kiện kiểm tra tồn tại trước khi tạo đối tượng, migration history hoặc một cơ chế lock/transaction phù hợp.

Không nên sửa nội dung một migration đã chạy ở production nếu công cụ dựa vào checksum hoặc lịch sử bất biến. Khi cần thay đổi, hãy tạo migration mới để lịch sử có thể truy vết. Nếu migration thất bại giữa chừng, cần biết database có rollback toàn bộ transaction hay đã để lại một phần trạng thái; không giả định mọi hệ quản trị và mọi DDL đều có transactional behavior giống nhau.

### 8. Data backfill: chuyển dữ liệu hiện có theo từng đợt

Schema migration thường nhanh hơn data migration. Thêm cột có thể chỉ mất thời gian ngắn, nhưng chuyển hàng triệu hoặc hàng tỷ bản ghi cần chiến lược riêng.

Một backfill có kiểm soát nên:

- Chia dữ liệu thành batch có giới hạn.
- Dùng khóa ổn định hoặc key range để xác định tiến độ.
- Lưu checkpoint để có thể tiếp tục sau khi job bị dừng.
- Có thể chạy lại mà không nhân đôi hoặc làm sai dữ liệu.
- Giới hạn tốc độ để không làm database chính quá tải.
- Theo dõi lỗi, số bản ghi xử lý, replication lag và thời gian mỗi batch.
- Có cách xử lý bản ghi mới được tạo hoặc cập nhật trong lúc backfill.
- Xác minh kết quả bằng count, checksum, invariant hoặc so sánh nghiệp vụ.

Ví dụ, job backfill có thể xử lý theo từng khoảng ID thay vì cập nhật toàn bảng:

~~~sql
UPDATE customers
SET display_name = customer_name
WHERE id > :last_id
  AND id <= :next_id
  AND display_name IS NULL;
~~~

Các tham số `:last_id` và `:next_id` được job xác định theo checkpoint. Cách chia batch cần phù hợp với phân bố khóa và khả năng của database; một số hệ thống dùng timestamp, partition hoặc cursor thay cho ID tuần tự.

Nếu job bị dừng, nó có thể tiếp tục từ checkpoint sau khi xác minh batch trước đã commit. Tuy nhiên, checkpoint chỉ ghi sau khi transaction dữ liệu tương ứng hoàn tất; nếu ghi checkpoint trước, job có thể bỏ sót dữ liệu khi bị crash.

### 9. Xử lý dữ liệu thay đổi trong khi backfill

Một thách thức quan trọng là dữ liệu vẫn tiếp tục được ghi trong lúc backfill. Nếu job chỉ sao chép dữ liệu cũ một lần, các bản ghi mới hoặc bản ghi được cập nhật sau khi batch đã đi qua có thể không được đồng bộ.

Có một số chiến lược:

**Dual-write có kiểm soát:** ứng dụng ghi cả cấu trúc cũ và mới trong cùng một luồng logic. Cần xác định thứ tự ghi, xử lý lỗi một phía và khả năng retry. Nếu hai lần ghi không nằm trong cùng transaction hoặc không có cơ chế bù trừ, dữ liệu có thể lệch.

**Change Data Capture (CDC):** ghi nhận thay đổi phát sinh sau mốc snapshot và áp dụng sang cấu trúc mới. CDC giúp đồng bộ các bản ghi được cập nhật trong lúc backfill nhưng cần quản lý offset, thứ tự sự kiện, duplicate và lag.

**Write-through hoặc trigger:** database đồng bộ giá trị mới sang cấu trúc còn lại khi có thao tác ghi. Trigger cần được thiết kế và quan sát cẩn thận vì logic ẩn trong database có thể làm tăng độ phức tạp khi điều tra.

**Đóng băng ghi trong cửa sổ ngắn:** phù hợp với hệ thống nhỏ hoặc thay đổi yêu cầu tính nhất quán nghiêm ngặt, nhưng có thể gây gián đoạn và không phù hợp với dịch vụ liên tục.

Không có chiến lược nào miễn phí. Dual-write ở tầng ứng dụng làm tăng số nhánh lỗi; CDC tăng thành phần vận hành; trigger làm logic ghi khó thấy; freeze writes ảnh hưởng khả năng phục vụ. Hãy chọn cách phù hợp với quy mô, yêu cầu nhất quán và khả năng phục hồi.

### 10. Tránh dual-write không nhất quán

Một đoạn code ghi hai nơi tuần tự có thể gặp lỗi một nửa:

~~~typescript
await writeOldSchema(record);
await writeNewSchema(record);
~~~

Nếu lần ghi đầu thành công nhưng lần thứ hai thất bại, hai cấu trúc không còn đồng bộ. Retry toàn bộ có thể tạo duplicate hoặc ghi đè dữ liệu mới hơn.

Các biện pháp giảm rủi ro:

- Dùng transaction khi cả hai thay đổi nằm trong cùng một database và hệ quản trị hỗ trợ transaction phù hợp.
- Thiết kế thao tác idempotent với khóa duy nhất hoặc version.
- Ghi nhận trạng thái đồng bộ để có thể retry hoặc sửa lệch.
- Dùng transactional outbox khi cần phát sự kiện đồng bộ với transaction dữ liệu.
- Có job reconciliation để phát hiện và xử lý bản ghi không khớp.
- Định nghĩa nguồn dữ liệu có thẩm quyền trong từng giai đoạn.
- Không chuyển sang đọc nguồn mới cho đến khi có bằng chứng dữ liệu đã đồng bộ.

Với hai database hoặc hai hệ thống độc lập, transaction phân tán có thể không khả thi hoặc không phù hợp. Khi đó, nên thiết kế quy trình eventual consistency có retry, idempotency, dead-letter handling và reconciliation rõ ràng thay vì giả định hai lần ghi sẽ luôn thành công cùng lúc.

### 11. Thứ tự triển khai và điều kiện cho từng bước

Một quy trình tách riêng thường có thứ tự như sau:

| Bước | Thao tác | Điều kiện trước khi tiếp tục |
|---|---|---|
| 1 | Kiểm tra backup, restore và migration plan | Có thể khôi phục dữ liệu; rủi ro và lock đã được đánh giá |
| 2 | Expand schema | Thay đổi bổ sung không làm hỏng phiên bản đang chạy |
| 3 | Triển khai mã tương thích | Ứng dụng mới đọc được dữ liệu cũ và schema mới |
| 4 | Bật ghi/sync sang cấu trúc mới | Có kiểm soát lỗi, retry, idempotency và nguồn dữ liệu |
| 5 | Backfill dữ liệu cũ | Có checkpoint, rate limit và metric tiến độ |
| 6 | Xác minh dữ liệu | Count, checksum, invariant và nghiệp vụ đạt |
| 7 | Chuyển đọc sang cấu trúc mới | Dữ liệu đã đầy đủ và độ trễ đồng bộ trong ngưỡng |
| 8 | Ngừng sử dụng cấu trúc cũ | Không còn consumer hoặc writer cũ |
| 9 | Contract schema | Rollback window kết thúc và có phê duyệt thay đổi phá vỡ |
| 10 | Đóng migration | Lịch sử, tài liệu, metric và kế hoạch vận hành được cập nhật |

Tùy thay đổi, một số bước có thể gộp hoặc lặp lại. Ví dụ, ứng dụng có thể được triển khai trước khi backfill hoàn tất nhưng vẫn đọc fallback từ cột cũ. Tuy nhiên, bước contract phải đợi đến khi không còn consumer phụ thuộc cấu trúc cũ.

### 12. Rollback ứng dụng không phải rollback dữ liệu

Đây là một trong những nguyên tắc quan trọng nhất khi triển khai thay đổi dữ liệu.

**Rollback ứng dụng** thay artifact hoặc cấu hình về phiên bản trước. **Rollback schema/data** thay đổi database trở về cấu trúc hoặc trạng thái dữ liệu trước đó. Hai hành động này có tác động và khả năng thực hiện khác nhau.

Ví dụ, phiên bản mới thêm cột `display_name` và ghi dữ liệu vào đó. Nếu rollout thất bại, có thể chuyển traffic về phiên bản cũ vì cột `customer_name` vẫn còn và chưa bị thay đổi. Nhưng nếu đã xóa cột cũ hoặc chỉ ghi dữ liệu theo định dạng mới, phiên bản cũ có thể không hoạt động.

Với data migration, thao tác đảo ngược có thể không an toàn:

- Thông tin đã bị chuẩn hóa hoặc gộp có thể không khôi phục được dạng ban đầu.
- Một giá trị mới có thể không biểu diễn được trong schema cũ.
- Dữ liệu phát sinh sau migration có thể bị mất nếu restore toàn database về snapshot cũ.
- Trigger hoặc dual-write có thể đã tạo side effect ở hệ thống khác.
- Consumer đã xử lý message theo schema mới có thể không thể “quay ngược” tác động.

Vì vậy, ưu tiên thiết kế migration theo hướng có thể tiếp tục tiến lên (roll-forward) khi phù hợp. Nếu cần rollback dữ liệu, phải có kế hoạch cụ thể, kiểm tra tính đảo ngược, backup và quy trình phục hồi đã được thử nghiệm.

### 13. Thiết kế rollback window

Rollback window là khoảng thời gian mà nhóm dự kiến có thể quay lại phiên bản ứng dụng trước nếu phát hiện vấn đề. Trong khoảng này, schema và dữ liệu cần duy trì tương thích với phiên bản cũ.

Để xác định cửa sổ:

- Thời gian quan sát sau rollout và các chu kỳ tải quan trọng.
- Thời gian hỗ trợ phiên bản client cũ.
- Thời gian chạy của batch job hoặc tác vụ định kỳ.
- Thời gian backfill và xác minh dữ liệu.
- Thời gian phát hiện vấn đề hiếm.
- Khả năng khôi phục artifact và cấu hình cũ.
- Tình trạng dữ liệu mà phiên bản cũ sẽ phải đọc.

Không nên chạy contract migration ngay sau khi traffic đạt 100% phiên bản mới. Cần chờ rollback window kết thúc và xác minh không còn consumer. Nếu phải giữ schema cũ lâu hơn, đó có thể là lựa chọn hợp lý hơn chi phí của một rollback không thể thực hiện.

### 14. Migration có thể gây lock và ảnh hưởng hiệu năng

Một lệnh DDL ngắn trong môi trường thử nghiệm có thể tạo lock hoặc rewrite bảng lớn trong production. Tác động phụ thuộc hệ quản trị, phiên bản, loại thay đổi, kích thước dữ liệu, index và workload.

Trước khi chạy migration, cần đánh giá:

- Loại lock và thời gian giữ lock.
- Có rewrite toàn bảng hoặc tạo index đồng bộ không.
- Mức tăng I/O, CPU, WAL/transaction log và replication lag.
- Dung lượng cần thêm trong lúc giữ cả cấu trúc cũ và mới.
- Thời gian chạy dự kiến và điều kiện timeout.
- Ảnh hưởng đến transaction đang mở và query dài.
- Khả năng hủy thao tác và trạng thái còn lại sau khi hủy.
- Cửa sổ bảo trì và phương án dừng nếu vượt ngưỡng.

Với bảng lớn, có thể cần tạo index theo chế độ online/concurrently nếu hệ quản trị hỗ trợ, chia batch backfill, đặt lock timeout và statement timeout, hoặc chạy migration theo partition. Cú pháp và mức độ an toàn khác nhau giữa PostgreSQL, MySQL, SQL Server và các dịch vụ managed database; cần xác minh hành vi trên đúng phiên bản.

Không chạy một migration nặng lần đầu trên production mà chưa đo bằng dữ liệu có kích thước và phân bố gần thực tế. Môi trường staging quá nhỏ có thể không bộc lộ lock, thời gian và replication lag.

#### Siết constraint theo giai đoạn

Các constraint như `NOT NULL`, `UNIQUE` và foreign key có thể yêu cầu quét dữ liệu, tạo index hoặc khóa bảng. Nếu bật constraint ngay khi dữ liệu cũ còn giá trị thiếu hoặc trùng, các lần ghi mới có thể thất bại. Một quy trình an toàn thường thêm cấu trúc hoặc constraint ở chế độ ít ảnh hưởng mà hệ quản trị hỗ trợ, làm sạch/backfill dữ liệu, kiểm tra các vi phạm rồi mới xác thực hoặc siết constraint. Cần xác minh cú pháp, mức lock và khả năng thực hiện online trên đúng hệ quản trị và phiên bản database.

### 15. Kiểm soát quyền và pipeline migration

Migration có quyền thay đổi schema và dữ liệu nên cần được kiểm soát riêng với quyền runtime.

Một mô hình quyền phù hợp:

- **Application identity:** quyền đọc/ghi dữ liệu nghiệp vụ cần thiết, không mặc định có quyền tạo/xóa bảng.
- **Migration identity:** quyền thực hiện đúng DDL/DML được phê duyệt, chỉ dùng trong job migration.
- **Read-only verification identity:** quyền truy vấn metadata hoặc dữ liệu cần thiết để xác minh, không sửa dữ liệu.
- **Break-glass DBA identity:** quyền khẩn cấp, được bảo vệ, audit và chỉ dùng khi quy trình thông thường không đủ.

Pipeline migration nên:

1. Xác định database và môi trường đích.
2. Xác minh artifact migration và checksum.
3. Kiểm tra trạng thái migration history.
4. Tạo bản plan hoặc báo cáo tác động nếu công cụ hỗ trợ.
5. Thực hiện với lock/serialization để tránh hai migration chạy đồng thời.
6. Ghi log tiến độ và kết quả mà không để lộ dữ liệu nhạy cảm.
7. Chạy postcondition và lưu bằng chứng.
8. Chỉ mở gate cho application rollout khi migration đạt điều kiện.

Không nên cho phép pipeline triển khai ứng dụng tự động chạy mọi migration không giới hạn trong startup. Các thay đổi contract hoặc data migration dài nên có review và bước phê duyệt riêng.

### 16. Kiểm tra tính toàn vẹn sau migration

Một migration hoàn tất về mặt kỹ thuật chưa chắc dữ liệu đã đúng về mặt nghiệp vụ. Cần xác minh bằng nhiều loại kiểm tra:

- **Row count:** số lượng bản ghi nguồn và đích có phù hợp không?
- **Checksum/hash:** nội dung của tập dữ liệu tương ứng có khớp theo cách tính đã định nghĩa không?
- **Null/duplicate checks:** có giá trị bắt buộc bị thiếu hoặc khóa bị trùng không?
- **Referential integrity:** khóa ngoại và quan hệ giữa các bảng có còn hợp lệ không?
- **Business invariant:** tổng tiền, số lượng đơn, trạng thái hoặc các bất biến nghiệp vụ có giữ đúng không?
- **Sampling:** kiểm tra một tập bản ghi đại diện và các trường hợp biên.
- **Lag/consistency:** CDC hoặc dual-write có bắt kịp dữ liệu mới không?
- **Application-level test:** phiên bản ứng dụng mới đọc/ghi và thực hiện luồng nghiệp vụ đúng không?

Ví dụ, khi chuyển cột phí vận chuyển, việc đếm số bản ghi đã backfill không chứng minh giá trị tính phí đúng. Cần so sánh kết quả theo quy tắc nghiệp vụ, đơn vị tiền tệ, làm tròn và các trường hợp miễn phí hoặc ngoại lệ.

Khi ứng dụng vẫn ghi dữ liệu trong lúc xác minh, hai lần đếm ở hai thời điểm có thể khác nhau một cách hợp lệ. Hãy so sánh trên cùng snapshot hoặc dùng watermark/sequence để xác định tập dữ liệu đã được xử lý; phần thay đổi sau watermark cần được đối chiếu qua CDC hoặc một lượt catch-up. Nếu không thể có snapshot chung, cần định nghĩa rõ sai số hoặc độ trễ cho phép thay vì yêu cầu hai con số tức thời phải bằng nhau.

### 17. Ví dụ end-to-end: thêm trạng thái giao hàng

Giả sử `orders-api 4.0` cần thêm trạng thái giao hàng chi tiết hơn. Schema hiện tại chỉ có `shipping_status` dạng chuỗi. Phiên bản mới cần bảng `shipment_events` để lưu lịch sử sự kiện.

**Chuẩn bị schema:** tạo bảng mới và index cần thiết nhưng giữ cột cũ. Các phiên bản hiện tại tiếp tục đọc/ghi `shipping_status`.

**Triển khai mã tương thích:** phiên bản mới có thể đọc trạng thái từ bảng mới nếu đã có sự kiện, nếu chưa thì fallback sang cột cũ. Khi phát sinh sự kiện mới, ứng dụng ghi theo cơ chế đồng bộ đã thiết kế. Nếu ghi vào cả hai nơi, transaction hoặc reconciliation phải xử lý trường hợp một phía thất bại.

**Backfill:** job migration tạo sự kiện khởi tạo từ trạng thái hiện tại của từng đơn hàng theo batch. Job lưu checkpoint, giới hạn tốc độ và có thể chạy lại. Các thay đổi phát sinh sau snapshot được đồng bộ qua CDC hoặc dual-write.

**Xác minh:** so sánh số đơn có trạng thái, số event khởi tạo, các invariant về thứ tự thời gian và kết quả đọc giữa nguồn cũ với nguồn mới. Điều tra mọi chênh lệch trước khi chuyển traffic đọc.

**Switch reads:** bật cờ hoặc cấu hình để phiên bản mới đọc từ `shipment_events` cho một cohort. Theo dõi lỗi, latency và kết quả nghiệp vụ. Nếu có vấn đề, chuyển đọc về cột cũ trong khi schema cũ vẫn còn.

**Stop old path:** sau khi mọi consumer đã chuyển và rollback window kết thúc, ngừng ghi/đọc `shipping_status`. Theo dõi để chắc chắn không còn truy cập cột cũ.

**Contract:** xóa cột cũ trong một migration riêng và cập nhật code. Việc xóa diễn ra sau khi đã xác nhận dữ liệu mới đầy đủ, backup/restore phù hợp và không còn phiên bản cũ được hỗ trợ.

Ví dụ này tách thay đổi schema, data migration và application rollout thành các bước có thể theo dõi. Nếu backfill thất bại, nhóm có thể dừng job và tiếp tục sau checkpoint trong khi ứng dụng vẫn dùng đường đọc cũ.

### 18. Các tình huống lỗi và cách phản ứng

| Tình huống | Rủi ro | Hướng xử lý |
|---|---|---|
| Expand migration thất bại | Schema có thể ở trạng thái một phần tùy hệ quản trị | Kiểm tra migration history và schema thực tế; không chạy lại mù quáng |
| Backfill bị dừng | Một phần dữ liệu chưa chuyển | Xác minh checkpoint và idempotency, tiếp tục theo batch |
| Dual-write lệch dữ liệu | Hai cấu trúc không đồng nhất | Tạm dừng switch reads, reconciliation và sửa các bản ghi lệch |
| CDC lag tăng | Cấu trúc mới chưa nhận đủ thay đổi | Giảm tốc độ ghi hoặc tăng năng lực consumer; không chuyển đọc khi chưa bắt kịp |
| Phiên bản mới lỗi sau rollout | Có thể cần quay lại artifact cũ | Chuyển traffic về stable nếu schema vẫn tương thích; giữ migration mở rộng |
| Contract migration đã chạy nhưng phát hiện consumer cũ | Ứng dụng cũ có thể lỗi | Khôi phục cấu trúc nếu khả thi hoặc roll-forward consumer; đánh giá backup và downtime |
| Constraint mới từ chối dữ liệu | Ghi mới có thể thất bại | Phân tích dữ liệu vi phạm, làm sạch/backfill và bật constraint theo giai đoạn |
| Database quá tải trong migration | Request production chậm hoặc timeout | Pause/giảm batch, theo dõi lock/replication lag và tiếp tục trong cửa sổ an toàn |

Khi không chắc trạng thái dữ liệu, ưu tiên dừng bước chuyển đổi tiếp theo và giữ cấu trúc cũ. Không chạy migration bù hoặc restore database theo suy đoán vì có thể làm mất các giao dịch hợp lệ đã phát sinh.

### 19. Backup, restore và kế hoạch phục hồi

Backup là một phần của kế hoạch migration nhưng không thay thế thiết kế tương thích. Trước thay đổi có rủi ro cao, cần xác nhận:

- Backup gần nhất hoàn tất và có thể truy cập.
- Thời điểm phục hồi (RPO) và thời gian phục hồi (RTO) phù hợp.
- Quy trình restore đã được thử nghiệm trên môi trường tương đương.
- Backup bao gồm các thành phần cần thiết: dữ liệu, transaction log, metadata và cấu hình liên quan.
- Có đủ dung lượng và quyền để restore.
- Có cách xác minh dữ liệu sau restore.
- Biết rõ restore toàn database sẽ làm mất những giao dịch nào phát sinh sau thời điểm backup.

Với hệ thống có yêu cầu liên tục, có thể cần point-in-time recovery, replica hoặc snapshot nhất quán. Tuy nhiên, phục hồi từ backup có thể yêu cầu chuyển đổi traffic, tạm dừng ghi hoặc chấp nhận mất một phần dữ liệu theo RPO. Kế hoạch phải được diễn tập, không chỉ ghi trong tài liệu.

### 20. Những nhầm lẫn thường gặp

**Cho rằng migration thành công đồng nghĩa rollout an toàn.** Migration có thể hoàn tất nhưng phiên bản cũ không tương thích hoặc dữ liệu backfill sai. Cần kiểm tra cả schema, dữ liệu và ứng dụng.

**Đổi tên hoặc xóa cột trong cùng release với code mới.** Replica cũ hoặc job nền có thể vẫn truy cập cột. Dùng expand-and-contract và tách contract thành bước riêng.

**Chạy migration từ mọi instance khi startup.** Nhiều replica có thể tranh lock và chạy trùng. Dùng migration job/pipeline có serialization.

**Coi rollback artifact là rollback database.** Dữ liệu đã ghi hoặc schema đã thay đổi có thể không đảo ngược. Thiết kế tương thích và xác định rõ phương án roll-forward.

**Backfill toàn bảng trong một transaction lớn.** Có thể tạo lock, log lớn, replication lag và ảnh hưởng workload. Chia batch, checkpoint và giới hạn tốc độ.

**Dual-write rồi giả định hai nơi luôn giống nhau.** Một phía có thể thất bại hoặc retry tạo duplicate. Cần transaction phù hợp, idempotency, reconciliation hoặc CDC.

**Chuyển đọc trước khi backfill/CDC hoàn tất.** Ứng dụng có thể trả dữ liệu thiếu hoặc cũ. Đặt gate theo lag, count, checksum và invariant.

**Xóa schema cũ ngay khi traffic đạt 100%.** Client cũ, worker, report hoặc rollback window có thể còn phụ thuộc. Chỉ contract khi đã xác minh không còn consumer.

### 21. Danh sách kiểm tra trước khi thay đổi schema và dữ liệu

Trước khi phát hành thay đổi có tác động đến database, nhóm nên xác nhận:

- [ ] Đã phân loại rõ schema migration, data migration và application deployment.
- [ ] Đã xác định các phiên bản ứng dụng, job và consumer có thể chạy đồng thời.
- [ ] Thay đổi được chia theo expand-and-contract nếu cần giữ tương thích.
- [ ] Migration có version, owner, precondition, postcondition và lịch sử thực thi.
- [ ] Chỉ một migration runner có thể thực hiện thay đổi tại một thời điểm.
- [ ] Application identity và migration identity có quyền tách biệt.
- [ ] Lock, thời gian chạy, dung lượng, I/O, replication lag và tác động tải đã được đánh giá.
- [ ] Backfill có batch, checkpoint, retry và idempotency.
- [ ] Dữ liệu phát sinh trong lúc backfill được đồng bộ bằng chiến lược rõ ràng.
- [ ] Dual-write/CDC có cách xử lý lỗi, duplicate và reconciliation.
- [ ] Có kiểm tra count, checksum, constraint và business invariant.
- [ ] Phiên bản cũ và mới cùng hoạt động được trong cửa sổ rollout.
- [ ] Rollback window được xác định; schema cũ chưa bị xóa trong thời gian cần giữ khả năng quay lại.
- [ ] Backup, restore và point-in-time recovery đã được xác minh theo yêu cầu.
- [ ] Contract migration có review và điều kiện riêng sau khi không còn consumer cũ.
- [ ] Có metric, log, người chịu trách nhiệm và kế hoạch dừng khi migration gây ảnh hưởng.

### Kết luận

Thay đổi schema và dữ liệu cần được quản lý như một phần riêng trong vòng đời triển khai. Mô hình expand-and-contract cho phép mở rộng cấu trúc trước, triển khai mã tương thích, backfill và xác minh dữ liệu, chuyển dần đường đọc/ghi rồi mới loại bỏ cấu trúc cũ. Migration nên chạy qua job có kiểm soát, có version, lock, quyền riêng, checkpoint và postcondition. Rollback ứng dụng không tự đảo ngược dữ liệu; vì vậy cần duy trì tương thích trong rollback window, xác minh backup/restore và chuẩn bị roll-forward khi thay đổi không thể đảo ngược an toàn. Khi tách các bước này, nhóm có thể triển khai ứng dụng liên tục mà vẫn bảo vệ tính toàn vẹn và khả năng phục hồi của dữ liệu.
