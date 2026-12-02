# Đọc và ghi tương thích trong giai đoạn chuyển tiếp

Khi thay đổi cấu trúc dữ liệu hoặc cách ứng dụng lưu thông tin, phiên bản cũ và mới thường phải cùng hoạt động trong một khoảng thời gian. Rolling update thay instance theo từng đợt; mobile app có thể không được cập nhật ngay; worker có thể còn xử lý message cũ; job định kỳ có thể chạy sau khi đợt phát hành đã kết thúc. Trong giai đoạn đó, nhiều phiên bản có thể đọc và ghi cùng một nguồn dữ liệu.

Nếu phiên bản mới chỉ đọc được cấu trúc mới trong khi dữ liệu cũ chưa được chuyển đổi, request có thể lỗi. Nếu phiên bản cũ không hiểu dữ liệu mà phiên bản mới vừa ghi, rollback code cũng có thể thất bại. Nếu hai phiên bản cùng ghi một trường theo quy tắc khác nhau, dữ liệu có thể bị ghi đè hoặc sai ngữ nghĩa dù cả hai request đều trả thành công.

**Đọc tương thích** là khả năng phiên bản ứng dụng đọc và diễn giải đúng dữ liệu ở cả dạng cũ lẫn dạng mới trong giai đoạn chuyển tiếp. **Ghi tương thích** là khả năng phiên bản ứng dụng ghi dữ liệu theo cách mà các phiên bản còn hoạt động và các consumer liên quan vẫn có thể hiểu và xử lý an toàn.

## 1. Vì sao phải giữ khả năng đọc và ghi tương thích?

Một lần triển khai thường không thay đổi mọi thành phần cùng lúc. Ví dụ, khi nâng `orders-api` từ phiên bản `2.4` lên `2.5`, có thể còn một số replica `2.4` đang phục vụ, trong khi replica `2.5` đã bắt đầu nhận traffic. Cả hai cùng truy cập database. Worker xử lý queue có thể được triển khai ở một pipeline khác và chưa nâng cấp.

Khả năng tương thích trong giai đoạn chuyển tiếp giúp:

- **Rollout liên tục:** thay từng instance mà không cần dừng toàn bộ hệ thống.
- **Rollback có điều kiện:** phiên bản cũ vẫn đọc được dữ liệu mới được tạo trong thời gian chuyển tiếp.
- **Backfill an toàn:** dữ liệu được chuyển đổi từng phần trong khi ứng dụng tiếp tục hoạt động.
- **Consumer độc lập:** API, worker, báo cáo và tích hợp có thể nâng cấp theo thứ tự phù hợp.
- **Giảm downtime:** không phải khóa toàn bộ thao tác đọc/ghi chỉ để đổi schema.
- **Phát hiện lỗi sớm:** có thể so sánh kết quả đọc cũ/mới trước khi chuyển hoàn toàn.

Tương thích không có nghĩa hai phiên bản phải hoạt động giống hệt nhau mãi mãi. Nó tạo ra một hợp đồng chuyển tiếp có giới hạn thời gian, sau đó cấu trúc cũ được loại bỏ khi đã xác minh không còn consumer phụ thuộc.

## 2. Phân biệt tương thích đọc và tương thích ghi

Đọc và ghi là hai hướng khác nhau, cần kiểm tra riêng. Một phiên bản có thể đọc cả hai dạng dữ liệu nhưng chỉ ghi dạng mới; hoặc có thể ghi đồng thời hai dạng nhưng chỉ đọc dạng cũ. Mỗi lựa chọn có tác động khác nhau đến thứ tự triển khai.

| Khả năng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Đọc tương thích | Code có đọc đúng bản ghi cũ và mới không? | Phiên bản mới đọc `full_name` cũ hoặc `first_name`/`last_name` mới |
| Ghi tương thích | Dữ liệu được ghi có còn được phiên bản khác hiểu không? | Phiên bản mới tiếp tục cập nhật `full_name` trong giai đoạn phiên bản cũ còn chạy |
| Chuyển đổi dữ liệu | Có thể chuyển bản ghi cũ sang dạng mới mà không mất ý nghĩa không? | Backfill tách tên đầy đủ thành tên và họ theo quy tắc được xác nhận |
| Rollback compatibility | Phiên bản cũ có thể đọc dữ liệu đã được phiên bản mới ghi không? | Cột cũ tiếp tục được duy trì tới khi rollback window kết thúc |
| Consumer compatibility | Worker, báo cáo và tích hợp có hiểu cả hai dạng không? | Consumer mới đọc message cũ; consumer cũ bỏ qua field mới |

Một thay đổi chỉ tương thích đọc nhưng không tương thích ghi có thể gây lỗi sau lần cập nhật dữ liệu đầu tiên. Ngược lại, ghi cả dạng cũ và mới mà không kiểm soát nguồn sự thật có thể tạo hai giá trị lệch nhau. Vì vậy, phải xác định rõ phiên bản nào đọc trường nào, ghi trường nào và trong giai đoạn nào.

## 3. Mô hình expand-and-contract

Expand-and-contract là cách chia thay đổi phá vỡ tương thích thành các bước nhỏ, để ứng dụng cũ và mới cùng hoạt động trong khoảng chuyển tiếp.

Các giai đoạn chính:

1. **Expand:** thêm cấu trúc mới theo cách không làm phiên bản cũ lỗi, ví dụ thêm cột nullable hoặc bảng mới.
2. **Deploy compatibility code:** phát hành code có thể đọc cấu trúc cũ và mới, đồng thời giữ cách ghi tương thích.
3. **Backfill:** chuyển dữ liệu hiện có sang cấu trúc mới theo batch có checkpoint.
4. **Switch reads/writes:** chuyển dần đường đọc và đường ghi sang cấu trúc mới sau khi dữ liệu được xác minh.
5. **Observe:** theo dõi consumer, lỗi, độ lệch dữ liệu và thời gian rollback cần thiết.
6. **Contract:** xóa cấu trúc cũ sau khi mọi consumer đã chuyển và không còn yêu cầu rollback về phiên bản phụ thuộc cấu trúc cũ.

```mermaid
flowchart TD
    A[Schema cu va app cu] --> B[Expand: them schema moi]
    B --> C[Deploy code doc/ghi tuong thich]
    C --> D[Backfill du lieu cu]
    D --> E[Validate va doi chieu]
    E --> F[Chuyen duong doc/ghi sang moi]
    F --> G[Theo doi consumer va rollback window]
    G --> H[Contract: xoa cau truc cu]
```

Tách `contract` thành một thay đổi riêng rất quan trọng. Nếu gộp việc xóa cột cũ vào cùng release với code mới, rollback có thể không còn khả thi. Khi cấu trúc mới đã được dùng trong production, hãy đợi đến khi có bằng chứng mọi phiên bản cũ đã rời hệ thống trước khi xóa cấu trúc chuyển tiếp.

## 4. Ví dụ thay đổi schema: từ `full_name` sang hai trường tên

Giả sử bảng `customers` hiện có cột `full_name`. Phiên bản mới muốn lưu riêng `first_name` và `last_name` để tìm kiếm, hiển thị và chuẩn hóa dữ liệu.

Schema ban đầu:

```sql
CREATE TABLE customers (
  id BIGINT PRIMARY KEY,
  full_name VARCHAR(200) NOT NULL
);
```

Schema mở rộng:

```sql
ALTER TABLE customers
  ADD COLUMN first_name VARCHAR(100),
  ADD COLUMN last_name VARCHAR(100);
```

Trong bước expand, cột `full_name` vẫn được giữ nguyên. Phiên bản cũ tiếp tục đọc và ghi `full_name`; phiên bản mới có thể đọc dữ liệu cũ nếu hai cột mới chưa có giá trị. Cần xác định quy tắc tách tên trước khi backfill vì tên có thể có nhiều thành phần, tiền tố, hậu tố hoặc cách viết khác nhau.

Một kế hoạch tương thích có thể là:

- Phiên bản mới đọc `first_name` và `last_name` khi chúng đã được điền; nếu chưa, dùng `full_name` qua hàm chuyển đổi có quy tắc.
- Trong giai đoạn phiên bản cũ còn chạy, đường ghi của phiên bản mới tiếp tục duy trì `full_name` hoặc cập nhật cả ba trường theo một quy tắc nhất quán.
- Backfill các bản ghi cũ theo batch và ghi nhận checkpoint.
- Khi đã xác minh dữ liệu, chuyển mọi đường đọc sang hai cột mới.
- Chờ hết rollback window và xác nhận không còn consumer đọc `full_name`.
- Xóa `full_name` trong một migration riêng.

Nếu không thể tách `full_name` chính xác thành hai trường, cần quyết định cách xử lý bản ghi không rõ ràng, có thể giữ nguyên dữ liệu gốc hoặc yêu cầu quy trình làm sạch riêng. Không nên tự suy diễn và ghi đè dữ liệu gốc bằng kết quả tách không chắc chắn.

## 5. Thiết kế đường đọc tương thích

Trong giai đoạn chuyển tiếp, code đọc cần xử lý được bản ghi chưa backfill, bản ghi đã backfill và bản ghi mới được tạo trong lúc rollout. Một cách phổ biến là ưu tiên cấu trúc mới nếu dữ liệu đã có, nếu chưa thì đọc cấu trúc cũ.

Ví dụ logic khái niệm:

```text
function getCustomerName(customer):
    if customer.first_name and customer.last_name:
        return join(customer.first_name, customer.last_name)
    return customer.full_name
```

Đường đọc cần chú ý:

- Phân biệt `NULL`, chuỗi rỗng và giá trị chưa được backfill.
- Không giả định mọi bản ghi mới đều có cấu trúc mới trong khi phiên bản cũ vẫn ghi.
- Có metric đếm số lần phải fallback về trường cũ.
- Không để fallback che giấu dữ liệu lỗi hoặc backfill bị dừng quá lâu.
- Giữ nguyên thứ tự, phân trang, lọc và semantics của API trong giai đoạn chuyển tiếp.
- Kiểm tra các truy vấn báo cáo, export và batch job, không chỉ request của API chính.

Fallback nên được xem là cơ chế tạm thời có thể quan sát. Nếu tỷ lệ đọc từ trường cũ không giảm theo kế hoạch, cần điều tra consumer cũ hoặc bản ghi chưa được chuyển thay vì giữ fallback vô thời hạn.

## 6. Thiết kế đường ghi tương thích

Đường ghi thường khó hơn đường đọc vì cùng một thao tác có thể cập nhật nhiều trường hoặc nhiều hệ thống. Có ba mô hình thường gặp:

### Chỉ ghi cấu trúc cũ trong bước đầu

Sau khi thêm schema mới, ứng dụng vẫn ghi trường cũ. Code đọc mới có thể đọc cả cũ và mới. Backfill chuyển dữ liệu cũ, sau đó mới chuyển writer sang cấu trúc mới. Cách này đơn giản khi chưa cần ghi dữ liệu mới vào schema mới ngay.

### Ghi kép (dual-write)

Ứng dụng cập nhật cả cấu trúc cũ và mới trong cùng một luồng. Cách này giúp phiên bản cũ và mới cùng đọc được dữ liệu, nhưng tạo rủi ro hai lần ghi không nhất quán nếu một phía thành công còn phía kia thất bại.

### Chỉ ghi cấu trúc mới sau khi mọi writer cũ đã được loại bỏ

Khi tất cả instance và consumer cũ đã rời hệ thống, có thể chuyển writer sang cấu trúc mới. Cần xác minh không còn job, script vận hành hoặc tích hợp bên ngoài ghi trực tiếp vào cấu trúc cũ.

Không nên dùng dual-write như một giải pháp mặc định. Nếu có thể dùng một nguồn sự thật và một bước backfill có checkpoint, thường dễ kiểm soát hơn việc duy trì hai bản sao có thể lệch nhau.

## 7. Rủi ro của dual-write và cách giữ dữ liệu nhất quán

Dual-write có thể xảy ra trong một database transaction nếu cả hai trường/bảng nằm trong cùng transaction và cùng database. Khi ghi qua hai hệ thống khác nhau, ví dụ database và message broker, không thể giả định hai lần ghi sẽ cùng thành công.

Các tình huống cần xử lý:

- Ghi trường mới thành công nhưng ghi trường cũ thất bại.
- Ghi database thành công nhưng publish event thất bại.
- Request retry sau timeout nhưng lần đầu đã commit.
- Hai phiên bản cùng cập nhật cùng bản ghi với quy tắc khác nhau.
- Backfill ghi đè giá trị mới vừa được request cập nhật.
- Job chạy lại và tạo dữ liệu trùng.

Các biện pháp giảm rủi ro:

- Dùng transaction khi các thay đổi thuộc cùng database và transaction boundary phù hợp.
- Dùng transactional outbox hoặc CDC để phát event gắn với thay đổi đã commit.
- Gắn idempotency key hoặc operation ID để nhận diện lần xử lý lặp.
- Dùng optimistic locking/version column để phát hiện ghi đè đồng thời.
- Xác định một nguồn sự thật (source of truth) trong mỗi giai đoạn.
- Có reconciliation job phát hiện và sửa lệch dữ liệu theo quy tắc được phê duyệt.
- Ghi metric cho số lần ghi thất bại một phía và số bản ghi lệch.

Nếu hai trường được đồng bộ bằng ứng dụng, cần xác định trường nào là authoritative. Không nên cho phép một phiên bản ghi trường A rồi phiên bản khác ghi trường B mà không có quy tắc giải quyết xung đột.

## 8. Backfill trong khi hệ thống vẫn nhận ghi mới

Backfill là quá trình chuyển đổi dữ liệu hiện có sang cấu trúc mới. Với hệ thống lớn, backfill thường chạy theo batch để hạn chế tải và có thể tiếp tục sau lỗi.

Một job backfill tốt cần:

- **Phạm vi xác định:** bảng, partition, tenant hoặc khoảng khóa được xử lý.
- **Checkpoint:** ghi lại điểm đã hoàn thành để tiếp tục mà không quét lại toàn bộ dữ liệu.
- **Idempotency:** chạy lại một batch không tạo kết quả sai hoặc nhân đôi.
- **Giới hạn tải:** batch size, concurrency, rate limit và thời gian nghỉ phù hợp với production workload.
- **Xử lý bản ghi mới:** bản ghi phát sinh trong lúc backfill phải được chuyển đổi bởi writer tương thích hoặc được bắt kịp bằng một lượt reconciliation.
- **Xử lý bản ghi bị cập nhật đồng thời:** backfill không được ghi đè thay đổi mới hơn từ request người dùng.
- **Theo dõi tiến độ:** số bản ghi đã xử lý, còn lại, lỗi, retry, tốc độ và thời gian dự kiến.
- **Đối soát:** so sánh count, checksum, tổng hợp và invariant nghiệp vụ.

Ví dụ, backfill quét theo `id` tăng dần. Nếu một bản ghi được người dùng cập nhật sau khi batch đã đọc nhưng trước khi batch ghi kết quả, job có thể ghi đè giá trị mới. Có thể dùng điều kiện update theo `updated_at`/version đã đọc, transaction phù hợp hoặc chỉ cập nhật khi trường đích còn `NULL`. Cách cụ thể tùy mô hình dữ liệu và semantics nghiệp vụ.

Không nên chạy một câu `UPDATE` toàn bảng trong giờ cao điểm nếu chưa đánh giá lock, WAL/transaction log, replication lag và tác động tới query production. Chạy theo batch có giới hạn và quan sát giúp giảm rủi ro hơn.

## 9. Đọc kép (dual-read) và so sánh kết quả

Trong một số thay đổi, ứng dụng có thể đọc cả nguồn cũ và nguồn mới để so sánh kết quả trước khi chuyển nguồn chính. Đây thường được gọi là dual-read hoặc shadow read.

Một quy trình có thể là:

1. Đọc nguồn cũ để trả kết quả cho request.
2. Đọc nguồn mới ở chế độ không gây side effect.
3. Chuẩn hóa kết quả về cùng biểu diễn.
4. So sánh giá trị, ghi metric hoặc log chênh lệch có kiểm soát.
5. Không để kết quả nguồn mới ảnh hưởng response người dùng cho đến khi đủ tin cậy.
6. Sau khi tỷ lệ sai khác nằm trong ngưỡng, chuyển nguồn mới thành nguồn chính.

Dual-read có thể tăng tải gấp đôi lên database hoặc dịch vụ phụ thuộc. Cần giới hạn tỷ lệ request, timeout, concurrency và loại bỏ dữ liệu nhạy cảm khỏi log so sánh. Không nên ghi toàn bộ payload vào log để điều tra mismatch.

Khi hai nguồn có eventual consistency, chênh lệch trong thời gian ngắn có thể là bình thường. Cần định nghĩa cửa sổ đồng bộ và điều kiện so sánh để không coi mọi sai khác tức thời là lỗi.

## 10. Backfill, CDC và bắt kịp thay đổi mới

Nếu dữ liệu thay đổi liên tục, một lần snapshot rồi backfill có thể bỏ sót cập nhật phát sinh sau thời điểm snapshot. Có thể kết hợp backfill với Change Data Capture (CDC) hoặc transaction log để bắt kịp thay đổi mới.

Một cách triển khai khái niệm:

1. Ghi nhận vị trí bắt đầu trong transaction log hoặc CDC stream.
2. Chạy backfill snapshot theo batch.
3. Thu thập các thay đổi phát sinh sau điểm bắt đầu.
4. Áp dụng thay đổi CDC vào cấu trúc mới theo thứ tự và semantics phù hợp.
5. Đối soát dữ liệu giữa nguồn cũ và nguồn mới.
6. Chờ replication lag hoặc backlog giảm về ngưỡng chấp nhận.
7. Chuyển đọc/ghi sang nguồn mới khi đã xác minh.

CDC cần xử lý ordering, duplicate event, delete/tombstone, schema evolution và restart từ offset/checkpoint. Không nên giả định event stream luôn đến đúng một lần hoặc không bao giờ bị trễ. Consumer cần idempotent và có khả năng replay.

Nếu không dùng CDC, có thể dùng dual-write trong thời gian chuyển tiếp hoặc chạy lượt reconciliation cuối. Lựa chọn phụ thuộc khả năng của database, khối lượng ghi và yêu cầu consistency.

## 11. Tương thích trong API, event và job nền

Thay đổi dữ liệu không chỉ ảnh hưởng database schema. API response, event payload, cache entry, file export và job nền đều có thể chứa biểu diễn dữ liệu cũ.

- **API:** server mới nên tiếp tục chấp nhận request cũ; response mới không nên xóa field mà client còn sử dụng trước khi hết deprecation window.
- **Event:** consumer mới đọc được message cũ; producer chỉ phát field hoặc enum mới sau khi consumer cũ đã được cập nhật hoặc có fallback.
- **Background job:** job cũ có thể chạy sau khi rollout; cần kiểm kê scheduler và đảm bảo job đọc/ghi tương thích.
- **Cache:** nếu serialization format thay đổi, có thể dùng key namespace/version mới và chiến lược hết hạn cache cũ.
- **Search index:** cập nhật mapping hoặc reindex cần dual index, alias switch và cách quay lại index cũ nếu cần.
- **File/export:** consumer có thể lưu file lâu dài; cần version format, header hoặc schema metadata để phân biệt.
- **Data warehouse/report:** truy vấn và ETL có thể phụ thuộc tên cột cũ lâu hơn ứng dụng online; phải đưa chúng vào inventory consumer.

Một thay đổi database được xem là hoàn tất chỉ khi các consumer liên quan đã chuyển, không chỉ khi API chính đã dùng schema mới.

## 12. Tính nhất quán, thứ tự ghi và giải quyết xung đột

Trong giai đoạn chuyển tiếp, nhiều phiên bản có thể cập nhật cùng một bản ghi. Cần xác định quy tắc để tránh ghi đè lẫn nhau.

Các cơ chế phổ biến:

- **Optimistic concurrency:** mỗi bản ghi có version hoặc `updated_at`; update chỉ thành công nếu phiên bản đọc vẫn còn hiện hành.
- **Pessimistic locking:** khóa bản ghi hoặc phạm vi dữ liệu trong transaction; cần đánh giá contention và deadlock.
- **Idempotency:** cùng một operation ID không tạo nhiều tác động khi request được retry.
- **Deterministic transformation:** cùng input và version quy tắc tạo cùng output, giúp backfill có thể chạy lại.
- **Conflict resolution:** quy định rõ nguồn nào thắng khi hai giá trị khác nhau, ví dụ theo version, timestamp đáng tin cậy hoặc owner nghiệp vụ.
- **Reconciliation:** phát hiện và xử lý sai khác theo batch, có audit và giới hạn tác động.

Không nên dùng timestamp đơn thuần nếu đồng hồ giữa các writer không đồng bộ hoặc độ chính xác không đủ. Với dữ liệu quan trọng, version counter hoặc transaction sequence có thể đáng tin cậy hơn. Quy tắc xung đột phải phản ánh nghiệp vụ; “giá trị ghi sau thắng” không phải lúc nào cũng đúng.

## 13. Kiểm tra tương thích và đối soát trước khi chuyển nguồn chính

Trước khi chuyển đường đọc hoặc đường ghi, cần có bằng chứng dữ liệu mới tương đương với dữ liệu cũ theo tiêu chí đã định.

Những kiểm tra thường dùng:

1. **Row count:** số lượng bản ghi theo bảng, partition hoặc tenant.
2. **Null/missing rate:** số trường thiếu, null hoặc không chuyển đổi được.
3. **Uniqueness:** khóa chính, khóa tự nhiên và unique constraint.
4. **Referential integrity:** quan hệ khóa ngoại và liên kết giữa bảng.
5. **Aggregates:** tổng tiền, số lượng đơn, số trạng thái theo nhóm và các phép tổng hợp quan trọng.
6. **Checksums/hashes:** so sánh dữ liệu đã chuẩn hóa theo partition khi phù hợp.
7. **Business invariants:** trạng thái hợp lệ, thời gian, đơn vị, tổng phụ và quy tắc nghiệp vụ.
8. **Read comparison:** chạy shadow read và đo mismatch theo loại.
9. **Performance:** latency, query plan, index usage, lock và replication lag.
10. **Consumer validation:** kiểm tra API, worker, báo cáo, export và job định kỳ.

Không nên chuyển nguồn chính chỉ vì row count bằng nhau. Hai tập dữ liệu có thể cùng số bản ghi nhưng giá trị sai hoặc quan hệ khác nhau. Cần chọn invariant có ý nghĩa với nghiệp vụ và xác định ngưỡng sai khác được phép, nếu có.

## 14. Rollback khi dữ liệu mới đã được ghi

Rollback ứng dụng và rollback dữ liệu là hai quyết định riêng. Việc đưa image cũ trở lại không đảm bảo dữ liệu đã được ghi theo format mới có thể được đọc đúng.

Trước khi rollout, cần trả lời:

- Phiên bản cũ có đọc được mọi dữ liệu mới có thể được ghi trong rollback window không?
- Có giữ trường/bảng cũ đồng bộ đủ lâu không?
- Nếu dual-write lệch, cách nào xác định bản đúng và phục hồi?
- Backfill có thể đảo ngược hay cần chạy migration roll-forward?
- Có backup/snapshot và đã kiểm tra restore chưa?
- Có event/message đã phát mà consumer cũ không hiểu không?
- Có side effect bên ngoài cần compensation không?

Nếu dữ liệu mới tương thích với phiên bản cũ, có thể rollback code trong giới hạn đã kiểm chứng. Nếu không, lựa chọn an toàn có thể là roll-forward: giữ schema mới và triển khai bản sửa tương thích, thay vì cố khởi động code cũ. Với chuyển đổi mất mát, có thể cần restore hoặc quy trình bù trừ, nhưng phải cân nhắc dữ liệu hợp lệ phát sinh sau thời điểm backup.

## 15. Ví dụ: chuyển dữ liệu đơn hàng sang cấu trúc mới

Giả sử hệ thống hiện lưu địa chỉ giao hàng trong một cột `shipping_address`. Phiên bản mới muốn tách thành `street`, `district`, `city` và `postal_code` để hỗ trợ tính phí vận chuyển.

Một kế hoạch chuyển đổi có thể gồm:

1. Thêm các cột mới nullable; giữ `shipping_address`.
2. Phát hành API mới có thể đọc địa chỉ cấu trúc nếu có, nếu chưa thì dùng chuỗi cũ.
3. Trong giai đoạn phiên bản cũ còn chạy, writer mới tiếp tục cập nhật trường cũ theo định dạng mà phiên bản cũ hiểu; đồng thời ghi trường mới theo quy tắc được xác nhận.
4. Chạy backfill theo batch, parse địa chỉ với quy tắc rõ và đánh dấu các bản ghi không thể tách chính xác.
5. Dùng shadow read để so sánh địa chỉ tái tạo từ các cột mới với chuỗi gốc, ghi nhận mismatch theo loại.
6. Sửa dữ liệu lỗi hoặc giữ bản ghi trong danh sách xử lý thủ công; không tự suy diễn địa chỉ không chắc chắn.
7. Chuyển tính phí vận chuyển sang đọc cấu trúc mới sau khi đạt tiêu chí chất lượng.
8. Kiểm tra worker, báo cáo và đối tác còn dùng chuỗi cũ; chờ hết rollback window.
9. Ngừng ghi và xóa `shipping_address` trong một migration riêng sau khi không còn consumer phụ thuộc.

Nếu phiên bản mới ghi địa chỉ cấu trúc nhưng phiên bản cũ chỉ hiểu chuỗi cũ, việc duy trì trường cũ trong giai đoạn chuyển tiếp cho phép rollback. Nếu không thể biểu diễn ngược dữ liệu mới thành chuỗi cũ mà không mất thông tin, phải giữ rollback window ngắn hơn hoặc chọn roll-forward/maintenance window có kiểm soát.

## 16. Checklist đọc và ghi tương thích

Trước khi bắt đầu chuyển đổi dữ liệu, hãy xác nhận:

- [ ] Đã xác định các phiên bản ứng dụng, writer, reader, job và consumer có thể cùng tồn tại.
- [ ] Đã mô tả rõ cấu trúc cũ, cấu trúc mới và ý nghĩa từng trường.
- [ ] Đã xác định phiên bản mới đọc được dữ liệu cũ và dữ liệu mới.
- [ ] Đã xác định phiên bản cũ có đọc được dữ liệu do phiên bản mới ghi trong rollback window không.
- [ ] Đã chọn nguồn sự thật cho từng trường trong mỗi giai đoạn.
- [ ] Đã xác định có cần dual-write, dual-read, CDC hoặc adapter không.
- [ ] Đã xử lý null, default, bản ghi lỗi và dữ liệu không thể chuyển đổi.
- [ ] Backfill có batch, checkpoint, idempotency, rate limit và xử lý cập nhật đồng thời.
- [ ] Đã có metric về tiến độ, mismatch, fallback read và lỗi ghi.
- [ ] Đã đối soát row count, quan hệ, aggregate và invariant nghiệp vụ.
- [ ] Đã kiểm tra API, message, cache, báo cáo và job định kỳ.
- [ ] Đã xác định điều kiện chuyển nguồn đọc/ghi và điều kiện dừng.
- [ ] Đã xác định rollback, roll-forward, restore hoặc compensation phù hợp.
- [ ] Chỉ contract/xóa cấu trúc cũ sau khi mọi consumer đã chuyển và rollback window kết thúc.

## 17. Những sai lầm thường gặp

- **Chỉ làm code mới đọc được schema mới:** bỏ sót bản ghi cũ chưa backfill và dữ liệu được tạo trong lúc rollout.
- **Chỉ giữ đường đọc cũ mà không giữ đường ghi:** phiên bản cũ có thể không hiểu dữ liệu mới vừa được ghi.
- **Dual-write không có nguồn sự thật:** hai trường lệch nhau và không biết giá trị nào đúng.
- **Backfill không có checkpoint:** job lỗi phải chạy lại toàn bộ, tăng tải và nguy cơ ghi đè.
- **Backfill ghi đè request mới:** dữ liệu vừa được người dùng cập nhật bị thay bằng giá trị được tính từ snapshot cũ.
- **Chuyển read path trước khi đối soát:** lỗi chuyển đổi chỉ xuất hiện sau khi dữ liệu mới trở thành nguồn chính.
- **Không kiểm tra consumer ngoài API:** báo cáo, ETL hoặc job định kỳ vẫn có thể đọc cấu trúc cũ.
- **Xóa schema cũ cùng lần rollout code:** rollback ứng dụng không còn tương thích.
- **Coi row count bằng nhau là dữ liệu đúng:** giá trị và quan hệ nghiệp vụ vẫn có thể sai.
- **Không xử lý backlog và CDC:** message cũ hoặc thay đổi mới có thể bị bỏ sót.
- **Giữ fallback vô thời hạn:** lỗi dữ liệu hoặc consumer cũ không được phát hiện và cấu trúc cũ không bao giờ được loại bỏ.

Đọc và ghi tương thích là nền tảng để thay đổi dữ liệu mà không buộc toàn bộ hệ thống dừng cùng lúc. Hãy mở rộng schema trước, phát hành code có thể hiểu cả hai dạng, chuyển dữ liệu có checkpoint, đối soát trước khi đổi nguồn chính và chỉ xóa cấu trúc cũ khi mọi consumer đã rời đi. Mỗi giai đoạn cần một nguồn sự thật, metric và điều kiện dừng rõ ràng; như vậy rollout, rollback và phục hồi dữ liệu đều dựa trên trạng thái có thể kiểm chứng.
