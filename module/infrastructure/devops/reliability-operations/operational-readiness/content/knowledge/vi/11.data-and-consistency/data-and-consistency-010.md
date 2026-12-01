# Xác định giới hạn và rủi ro của thao tác dữ liệu thủ công

Trong vận hành production, đôi khi đội ngũ cần sửa dữ liệu trực tiếp để khắc phục lỗi, đối soát giao dịch, hoàn tất một đợt migration, xử lý bản ghi sai hoặc khôi phục trạng thái sau sự cố. Những thao tác này có thể giải quyết vấn đề nhanh, nhưng cũng có thể tạo ra sai lệch khó phát hiện, làm mất dấu vết nghiệp vụ, kích hoạt side effect ngoài dự kiến hoặc ảnh hưởng nhiều khách hàng hơn phạm vi ban đầu.

Thao tác dữ liệu thủ công là bất kỳ thay đổi dữ liệu nào được con người khởi tạo hoặc điều khiển ngoài luồng xử lý nghiệp vụ thông thường đã được ứng dụng tự động kiểm soát. Ví dụ gồm chạy câu lệnh SQL trực tiếp, chỉnh sửa bản ghi qua giao diện quản trị, chạy script sửa dữ liệu, replay message, cập nhật trạng thái đơn hàng, xóa dữ liệu trùng hoặc can thiệp vào bảng vận hành. Dù thao tác được thực hiện bằng console, SQL client hay script đã chuẩn bị, rủi ro vẫn cần được đánh giá theo tác động và khả năng phục hồi.

Trong Operational Readiness Review (ORR), đội ngũ phải chứng minh rằng thao tác thủ công có giới hạn rõ, có người chịu trách nhiệm, được phê duyệt phù hợp, có thể kiểm tra trước khi chạy, có dấu vết kiểm toán và có cách xác minh kết quả. Một câu lệnh chạy thành công không đồng nghĩa dữ liệu đã đúng. Cần xác nhận cả trạng thái trong nguồn dữ liệu, các hệ thống phụ thuộc và kết quả mà người dùng nhìn thấy.

## 1. Nhận diện thao tác dữ liệu thủ công

### 1.1. Các loại thao tác thường gặp

| Loại thao tác | Ví dụ | Rủi ro chính |
|---|---|---|
| Sửa một hoặc nhiều bản ghi | Cập nhật trạng thái đơn, điều chỉnh thuộc tính khách hàng | Chọn sai bản ghi, ghi đè thay đổi mới, vi phạm quy tắc nghiệp vụ |
| Xóa dữ liệu | Xóa bản ghi trùng, dữ liệu thử hoặc dữ liệu hết hạn | Xóa nhầm dữ liệu còn cần thiết, phá vỡ quan hệ tham chiếu hoặc audit trail |
| Chèn dữ liệu bù | Tạo bản ghi còn thiếu sau lỗi tích hợp | Tạo trùng, thiếu khóa liên kết hoặc không kích hoạt quy trình phụ thuộc |
| Sửa dữ liệu hàng loạt | Chuẩn hóa mã, đổi trạng thái theo điều kiện | Phạm vi lớn hơn dự kiến, khóa bảng, quá tải database |
| Backfill hoặc replay | Chạy lại event, tính lại dữ liệu dẫn xuất | Side effect lặp, thứ tự sự kiện sai, tải tăng đột biến |
| Migration hoặc chuyển đổi | Chuyển schema, đổi định dạng hoặc mã hóa | Không tương thích phiên bản, dữ liệu dở dang, khó quay lui |
| Can thiệp trạng thái vận hành | Đánh dấu job hoàn tất, mở khóa tài khoản, reset counter | Che giấu lỗi gốc, bỏ qua kiểm soát nghiệp vụ |
| Sửa dữ liệu qua giao diện quản trị | Nhân viên hỗ trợ chỉnh địa chỉ hoặc trạng thái | Thiếu xác nhận, quyền quá rộng, không lưu lý do và bằng chứng |

Không phải mọi thao tác thủ công đều nguy hiểm như nhau. Một truy vấn chỉ đọc để điều tra thường có rủi ro thấp hơn thao tác cập nhật hoặc xóa, nhưng truy vấn đọc trên production vẫn có thể gây tải lớn, lộ dữ liệu hoặc khóa tài nguyên nếu dùng sai. Cần phân loại cả thao tác đọc và ghi theo quyền, quy mô và tác động.

### 1.2. Phân biệt sửa dữ liệu với sửa cấu hình

Sửa dữ liệu thay đổi trạng thái nghiệp vụ hoặc dữ liệu vận hành đã được lưu. Sửa cấu hình thay đổi cách ứng dụng hoặc nền tảng hoạt động, ví dụ endpoint, feature flag, timeout hoặc policy. Hai loại có thể tác động lẫn nhau: thay đổi cấu hình có thể khiến ứng dụng ghi dữ liệu theo cách khác; sửa dữ liệu có thể làm một job hoặc workflow tiếp tục chạy.

Trong một kế hoạch thay đổi, cần ghi rõ phần nào là data change, phần nào là config change và phần nào là code/deployment change. Không gộp chúng vào một yêu cầu chung khiến người phê duyệt không thấy đầy đủ tác động.

### 1.3. Xác định nguồn dữ liệu chuẩn

Trước khi sửa, phải biết hệ thống nào là nguồn có thẩm quyền cho dữ liệu đang can thiệp. Một trạng thái đơn hàng có thể xuất hiện trong database giao dịch, cache, search index, data warehouse, message broker và hệ thống đối tác. Không phải mọi bản sao đều có quyền quyết định trạng thái thật.

Nếu sửa một bản sao dẫn xuất mà không cập nhật nguồn chuẩn, dữ liệu có thể bị ghi đè khi đồng bộ tiếp theo. Nếu sửa nguồn chuẩn nhưng không phát event hoặc cập nhật hệ thống phụ thuộc, các thành phần khác có thể tiếp tục hiển thị dữ liệu cũ. Xác định nguồn chuẩn và luồng lan truyền trước khi chọn nơi thao tác.

## 2. Đánh giá rủi ro trước khi thao tác

### 2.1. Phạm vi ảnh hưởng (blast radius)

Blast radius là phạm vi dữ liệu, người dùng, dịch vụ và quy trình có thể bị ảnh hưởng nếu thao tác sai hoặc vượt giới hạn. Đánh giá phạm vi theo:

- Số lượng bản ghi và tỷ lệ so với tổng dữ liệu.
- Tenant, khách hàng, tài khoản hoặc nhóm nghiệp vụ bị tác động.
- Kho dữ liệu, bảng, partition, topic hoặc bucket liên quan.
- Các dịch vụ đọc hoặc ghi dữ liệu đó.
- Tác vụ nền, báo cáo, thanh toán, thông báo hoặc tích hợp được kích hoạt.
- Khoảng thời gian dữ liệu bị ảnh hưởng và khả năng lan truyền sang bản sao.

Một câu lệnh cập nhật 20 bản ghi có thể có blast radius lớn nếu 20 bản ghi đó đại diện cho các giao dịch tài chính quan trọng. Ngược lại, một đợt cập nhật hàng triệu bản ghi có thể có rủi ro thấp hơn nếu dữ liệu dẫn xuất, có thể tái tạo và đã được kiểm thử kỹ. Không dùng row count đơn lẻ làm thước đo rủi ro.

### 2.2. Phân loại mức độ nghiêm trọng

Có thể đánh giá theo ma trận tác động và khả năng xảy ra:

| Mức | Đặc điểm | Kiểm soát tối thiểu tham khảo |
|---|---|---|
| Thấp | Truy vấn đọc giới hạn, dữ liệu không nhạy cảm, không tạo side effect | Owner thực hiện, truy vấn có giới hạn, tránh tải production bất thường |
| Trung bình | Sửa ít bản ghi có thể khôi phục, phạm vi rõ, có kiểm tra sau thao tác | Ticket/change record, review độc lập, snapshot hoặc bản ghi trước/sau |
| Cao | Sửa/xóa hàng loạt, dữ liệu khách hàng hoặc giao dịch, ảnh hưởng nhiều dịch vụ | Phê duyệt của owner dữ liệu/nghiệp vụ, dry-run, backup/restore plan, hai người kiểm soát, cửa sổ thay đổi |
| Nghiêm trọng | Thao tác không thể đảo ngược, dữ liệu tài chính/định danh quan trọng, ảnh hưởng diện rộng hoặc có nghĩa vụ pháp lý | Phê duyệt cấp có thẩm quyền, đánh giá rủi ro chuyên môn, kiểm thử đại diện, giám sát trực tiếp, phương án dừng và phục hồi được chứng minh |

Đây là mô hình tham khảo. Tổ chức cần định nghĩa mức độ, người phê duyệt và yêu cầu cụ thể theo chính sách nội bộ. Nếu chưa biết tác động hoặc chưa xác định được nguồn dữ liệu chuẩn, coi đó là khoảng trống cần giải quyết trước khi ghi dữ liệu.

### 2.3. Xem xét tính nhạy cảm và nghĩa vụ dữ liệu

Thao tác có thể liên quan đến dữ liệu cá nhân, thông tin thanh toán, hồ sơ khách hàng, dữ liệu sức khỏe, bí mật kinh doanh hoặc dữ liệu phải lưu giữ theo hợp đồng/quy định. Cần kiểm tra quyền truy cập, mục đích sử dụng, phạm vi hiển thị trong log, thời hạn lưu, yêu cầu phê duyệt và nghĩa vụ thông báo nếu dữ liệu bị thay đổi hoặc lộ.

Không xuất dữ liệu production đầy đủ ra máy cá nhân chỉ để chuẩn bị script. Chỉ lấy trường cần thiết, che hoặc giả danh hóa khi phù hợp, lưu trong vị trí được kiểm soát và xóa bản tạm theo chính sách. Bằng chứng trước/sau phải tránh chứa dữ liệu nhạy cảm vượt quá nhu cầu kiểm toán.

### 2.4. Kiểm tra phụ thuộc và side effect

Một thay đổi trong database có thể kích hoạt trigger, CDC, event publisher, cache invalidation, search indexing, webhook, notification hoặc batch job. Xóa một bản ghi có thể không chỉ xóa dữ liệu mà còn làm mất quan hệ, gây lỗi báo cáo hoặc tạo trạng thái mồ côi ở hệ thống khác.

Trước thao tác, xác định:

- Trigger, stored procedure, constraint và cascade behavior.
- CDC stream, outbox, event bus và consumer downstream.
- Cache, search index, materialized view và warehouse.
- Job định kỳ, reconciliation và retry worker.
- Tích hợp đối tác hoặc thao tác bên ngoài không thể rollback bằng transaction database.

Nếu không biết side effect, không thể đánh giá đầy đủ cách khôi phục. Cần xem kiến trúc, kiểm tra trong môi trường phù hợp hoặc hỏi owner hệ thống phụ thuộc trước khi thao tác.

## 3. Xác định giới hạn thao tác

### 3.1. Giới hạn theo số bản ghi

Mỗi thao tác ghi cần có giới hạn số bản ghi tối đa hoặc tiêu chí dừng tương đương. Giới hạn phải dựa trên phạm vi đã được phê duyệt, không chỉ dựa trên số lượng script có thể xử lý.

Ví dụ, yêu cầu chỉ sửa 200 giao dịch nhưng truy vấn điều kiện có thể khớp 20.000 bản ghi là không an toàn. Cần xác định tập ID mục tiêu hoặc điều kiện chính xác, chạy truy vấn đếm trước, so sánh với số lượng dự kiến và dừng nếu vượt ngưỡng.

Không đặt một ngưỡng chung như 100 hoặc 1.000 bản ghi cho mọi hệ thống. Một bảng nhỏ có thể chịu tải tốt với batch lớn, trong khi bảng nóng có index phức tạp hoặc replica lag nhạy cảm cần batch nhỏ hơn nhiều.

### 3.2. Giới hạn theo thời gian và tải

Đặt giới hạn cho thời lượng chạy, thời gian giữ transaction, CPU, I/O, lock wait, số kết nối và tốc độ cập nhật. Một thao tác đúng về dữ liệu vẫn có thể làm dịch vụ gián đoạn nếu khóa bảng lâu, tạo replication lag hoặc chiếm connection pool.

Chọn cửa sổ thay đổi theo tải thực tế, tránh peak và tác vụ bảo trì cạnh tranh tài nguyên. Tuy nhiên, không mặc định ban đêm là an toàn: batch, backup hoặc đối soát có thể chạy đúng thời điểm đó.

### 3.3. Giới hạn theo phạm vi nghiệp vụ

Giới hạn theo tenant, khách hàng, khoảng thời gian, trạng thái hoặc nhóm giao dịch. Tránh điều kiện quá rộng như “mọi bản ghi đang lỗi” nếu định nghĩa lỗi chưa rõ. Có thể chia theo tenant hoặc partition để giới hạn tác động và dễ xác minh.

Với dữ liệu có thứ tự, cần xác định khoảng thời gian hoặc watermark. Với dữ liệu quan hệ, cần xác định tập bản ghi cha/con và thứ tự cập nhật để không tạo orphan record hoặc vi phạm constraint.

### 3.4. Giới hạn theo tốc độ và kích thước batch

Với thao tác hàng loạt, xử lý theo batch có giới hạn giúp kiểm soát tải và tạo điểm kiểm tra giữa các đợt. Batch size và rate phải được thử trong điều kiện đại diện. Theo dõi lock, latency, replica lag, queue backlog và error rate sau mỗi batch.

Không tăng tốc chỉ vì batch đầu tiên chạy nhanh. Tác động có thể tích lũy khi cache bị invalidation, WAL tăng, index phải cập nhật hoặc consumer downstream chậm dần. Cần có khoảng nghỉ và ngưỡng dừng.

### 3.5. Giới hạn quyền và thời gian truy cập

Tài khoản dùng để thao tác cần quyền tối thiểu cho đúng schema, bảng và hành động. Khi có thể, tách quyền đọc, ghi và quyền quản trị. Cấp quyền tạm thời, có thời hạn, gắn với ticket và thu hồi sau khi hoàn tất.

Không dùng tài khoản ứng dụng hoặc tài khoản quản trị toàn hệ thống nếu một role hẹp hơn đáp ứng được yêu cầu. Với thao tác đặc quyền, sử dụng break-glass theo quy trình, ghi audit và rà soát sau khi sử dụng.

## 4. Kiểm soát trước khi thực hiện

### 4.1. Yêu cầu thay đổi và lý do nghiệp vụ

Mỗi thao tác production cần có yêu cầu ghi rõ:

- Vấn đề cần giải quyết và lý do không thể xử lý qua luồng ứng dụng thông thường.
- Dịch vụ, môi trường, nguồn dữ liệu và loại dữ liệu bị tác động.
- Chủ sở hữu nghiệp vụ, owner kỹ thuật và người thực hiện.
- Phạm vi, điều kiện chọn bản ghi và số lượng dự kiến.
- Tác động tới hệ thống phụ thuộc và người dùng.
- Thời gian thực hiện, thời gian dừng và điều kiện hủy.
- Cách kiểm tra trước, cách phục hồi và tiêu chí hoàn tất.
- Bằng chứng cần lưu và nơi lưu có kiểm soát.

Lý do nghiệp vụ cần đủ cụ thể để người phê duyệt hiểu tại sao thao tác cần thiết, thay vì chỉ ghi “fix data”.

### 4.2. Phê duyệt và kiểm soát hai người

Người đề xuất không nên tự phê duyệt thao tác có rủi ro cao. Tùy mức độ, cần xác nhận từ data owner, service owner, chủ nghiệp vụ, DBA, security hoặc người chịu trách nhiệm rủi ro.

Với thao tác có blast radius lớn hoặc khó đảo ngược, áp dụng nguyên tắc hai người: một người chuẩn bị và giải thích thao tác, người thứ hai kiểm tra phạm vi, điều kiện và kết quả dry-run trước khi cho phép chạy. Người giám sát có thể theo dõi độc lập trong lúc thực hiện.

Approval phải gắn với nội dung cụ thể: script hoặc commit hash, môi trường, điều kiện lọc, giới hạn số lượng và cửa sổ thực hiện. Nếu script hoặc phạm vi thay đổi sau phê duyệt, cần review lại.

### 4.3. Chuẩn bị truy vấn đọc và dry-run

Trước khi chạy ghi, chuẩn bị truy vấn chỉ đọc để xác định chính xác bản ghi mục tiêu. Kiểm tra:

- Số lượng và phân bố bản ghi theo trạng thái/tenant/thời gian.
- Một số mẫu đại diện, bao gồm trường hợp biên.
- Quan hệ khóa ngoại và bản ghi liên quan.
- Giá trị hiện tại và giá trị dự kiến sau thay đổi.
- Điều kiện không được phép thay đổi.

Dry-run nên tạo báo cáo dự kiến: số bản ghi sẽ ảnh hưởng, ID hoặc khóa tham chiếu cần thiết, giá trị trước/sau đã che dữ liệu nhạy cảm và các cảnh báo. Nếu kết quả khác với phạm vi đã phê duyệt, dừng và điều tra.

### 4.4. Xác minh môi trường và nguồn dữ liệu

Trước khi thực hiện, xác minh rõ account/project, hostname, database, schema, tenant, role và môi trường. Không chỉ dựa vào tên connection profile hoặc prompt terminal. Với thao tác phá hủy, nên có bước xác nhận độc lập như environment ID hoặc resource ID được so sánh với ticket.

Kiểm tra truy vấn đang chạy trên primary hay replica, có dùng read-only endpoint không và dữ liệu replica có đủ mới không. Không chạy câu lệnh ghi trên replica hoặc endpoint không rõ vai trò.

### 4.5. Kiểm tra backup và khả năng phục hồi

Trước thao tác có nguy cơ mất hoặc ghi đè dữ liệu, xác nhận có backup/snapshot hoặc bản ghi trước thao tác phù hợp. Kiểm tra backup gần nhất đã hoàn tất, có thể truy cập và có thể restore. Nếu chỉ cần phục hồi một nhóm bản ghi, có thể lưu tập giá trị trước/sau theo cách bảo vệ và có thể tái áp dụng.

Backup không tự động là rollback. Restore toàn database có thể xóa các giao dịch hợp lệ phát sinh sau snapshot. Cần quyết định trước phạm vi phục hồi: rollback transaction, phục hồi bản ghi chọn lọc, point-in-time recovery vào môi trường tạm, hoặc forward-fix/compensation.

### 4.6. Kiểm tra script và câu lệnh

Script phải được review như một thay đổi phần mềm: có version, người viết, người kiểm tra, tham số rõ, log có kiểm soát và điều kiện dừng. Tránh ghép chuỗi SQL từ đầu vào không tin cậy. Dùng parameterized query và quyền tối thiểu.

Kiểm tra các điểm:

- Điều kiện `WHERE` có đủ khóa định danh và phạm vi không.
- Có khả năng cập nhật tất cả bản ghi do thiếu điều kiện không.
- Có xử lý `NULL`, múi giờ, kiểu dữ liệu và collation đúng không.
- Có ảnh hưởng trigger, cascade, generated column hoặc constraint không.
- Có transaction boundary và cách xử lý lỗi giữa chừng không.
- Có thể chạy lại an toàn hay không; nếu không, cách ngăn chạy lặp là gì.
- Output và log có làm lộ dữ liệu nhạy cảm không.

## 5. Thực hiện an toàn với transaction và batch

### 5.1. Dùng transaction khi phù hợp

Transaction có thể giúp nhóm nhiều thay đổi thành một đơn vị commit/rollback nếu database và thao tác hỗ trợ. Ví dụ minh họa dưới đây dùng placeholder và phải được điều chỉnh, review, thử nghiệm theo hệ quản trị cơ sở dữ liệu thực tế:

```sql
BEGIN;

-- Kiểm tra số bản ghi mục tiêu trước khi cập nhật.
SELECT COUNT(*)
FROM orders
WHERE order_id IN (:approved_order_ids)
  AND status = 'PENDING_REVIEW';

-- Chỉ cập nhật tập ID đã được phê duyệt.
UPDATE orders
SET status = 'REQUIRES_RECONCILIATION',
    updated_at = CURRENT_TIMESTAMP
WHERE order_id IN (:approved_order_ids)
  AND status = 'PENDING_REVIEW';

-- Kiểm tra số dòng bị ảnh hưởng và trạng thái sau cập nhật.
SELECT order_id, status
FROM orders
WHERE order_id IN (:approved_order_ids);

-- Chỉ COMMIT sau khi xác minh kết quả theo quy trình.
-- Nếu có sai lệch và transaction vẫn mở, ROLLBACK.
```

Trong vận hành thật, không để transaction mở trong lúc chờ phê duyệt hoặc trao đổi dài. Cần ghi nhận row count do client/driver trả về, kiểm tra lock và thời gian transaction. Một số thao tác DDL hoặc tính năng database có thể tự commit hoặc không hỗ trợ rollback như mong đợi; phải xác minh hành vi của hệ quản trị cụ thể.

### 5.2. Optimistic concurrency và điều kiện trạng thái

Để tránh ghi đè thay đổi mới của ứng dụng hoặc người dùng, dùng điều kiện trạng thái hiện tại hoặc version. Ví dụ:

```sql
UPDATE customer_profile
SET contact_status = 'VERIFIED',
    version = version + 1
WHERE customer_id = :customer_id
  AND contact_status = 'PENDING'
  AND version = :expected_version;
```

Nếu số dòng cập nhật là 0, dữ liệu có thể đã thay đổi hoặc không còn thỏa điều kiện. Không tự động bỏ điều kiện version để “cho câu lệnh chạy được”; cần đọc lại trạng thái và đánh giá xung đột.

### 5.3. Batching cho dữ liệu lớn

Với hàng loạt bản ghi, chia thành batch theo khóa ổn định hoặc khoảng thời gian. Mỗi batch cần có giới hạn số lượng, thời gian, tốc độ và checkpoint. Sau mỗi batch, kiểm tra row count, lỗi, latency, lock, replication lag và downstream backlog.

Thiết kế batch cần tránh:

- Quét toàn bảng lặp lại cho mỗi batch.
- Dùng offset trên tập dữ liệu thay đổi liên tục khiến bỏ sót hoặc xử lý trùng.
- Giữ một transaction khổng lồ làm tăng lock và log.
- Chạy nhiều worker đồng thời trên cùng bản ghi mà không có cơ chế khóa hoặc idempotency.
- Tăng tốc vượt năng lực replication hoặc consumer downstream.

Nếu batch thất bại giữa chừng, phải biết batch nào đã commit, batch nào chưa chạy và cách tiếp tục mà không lặp side effect. Lưu checkpoint bền vững và dùng khóa định danh thao tác.

### 5.4. Idempotency và khả năng chạy lại

Một thao tác idempotent cho cùng kết quả cuối khi được thực hiện lặp lại trong điều kiện xác định. Điều này hữu ích khi script bị timeout hoặc người vận hành không biết lệnh đã commit hay chưa.

Thiết kế idempotency có thể dùng:

- Bảng operation log với operation ID duy nhất.
- Điều kiện trạng thái trước khi cập nhật.
- Unique constraint hoặc idempotency key.
- Upsert có quy tắc rõ ràng và không ghi đè dữ liệu mới ngoài ý muốn.
- Checkpoint theo batch và ghi nhận số bản ghi đã xử lý.

Không mặc định câu lệnh `UPDATE` là idempotent chỉ vì chạy nhiều lần không tạo thêm hàng. Cập nhật timestamp, tăng counter, phát event hoặc gọi API ngoài có thể tạo side effect khác nhau mỗi lần.

### 5.5. Locking và isolation

Transaction isolation, row lock và table lock ảnh hưởng tới thao tác đồng thời của ứng dụng. Khóa quá rộng hoặc kéo dài có thể làm request production chờ, timeout và tạo retry storm. Cần hiểu isolation level, deadlock behavior, lock timeout và cách database chọn victim.

Nếu cần khóa bản ghi, giới hạn tập bản ghi và thời gian giữ khóa. Tránh thao tác thủ công trong giờ cao điểm nếu không có bằng chứng tải cho thấy an toàn. Theo dõi lock wait, deadlock, long-running transaction và replica lag trong khi thực hiện.

## 6. Xử lý side effect và hệ thống phụ thuộc

### 6.1. Trigger, CDC và event

Một câu lệnh SQL có thể kích hoạt trigger hoặc CDC, tạo event cho các consumer. Nếu sửa dữ liệu mà không hiểu luồng này, có thể phát thông báo sai, cập nhật search index không đúng hoặc làm hệ thống thanh toán xử lý lại giao dịch.

Trước thao tác, xác định event nào sẽ được phát, consumer nào nhận và liệu thao tác thủ công có cần phát event nghiệp vụ tương ứng không. Không tự tạo event giả chỉ để ép downstream cập nhật nếu chưa hiểu schema, ordering, idempotency và quyền sở hữu event contract.

### 6.2. Cache và dữ liệu dẫn xuất

Sau khi sửa nguồn chuẩn, cache có thể giữ giá trị cũ; search index hoặc materialized view có thể cần rebuild/reindex. Cần có quy trình invalidation hoặc tái tạo, đồng thời theo dõi tải phát sinh. Không sửa trực tiếp cache hoặc index như thể đó là nguồn dữ liệu chuẩn trừ khi kiến trúc quy định rõ.

### 6.3. Giao dịch ngoài database

Thanh toán, gửi email/SMS, cấp quyền hoặc gọi API đối tác không nằm trong cùng transaction ACID của database nội bộ. Nếu thao tác thủ công thay đổi trạng thái đơn hàng nhưng không đối soát với nhà cung cấp thanh toán, dữ liệu nội bộ có thể không khớp giao dịch thật.

Với side effect ngoài hệ thống, cần xác định cách tra cứu trạng thái, idempotency key, cơ chế compensation và người có quyền thực hiện. Không giả định rollback database sẽ thu hồi được thanh toán hoặc email đã gửi.

### 6.4. Thứ tự cập nhật và nhất quán cuối cùng

Một thao tác có thể cần cập nhật nhiều hệ thống theo thứ tự. Ghi rõ hệ thống nào là nguồn chuẩn, hệ thống nào là bản sao, cơ chế retry và điều kiện xác nhận đồng bộ hoàn tất. Nếu nhất quán cuối cùng được chấp nhận, phải xác định khoảng thời gian và cách phát hiện khi đồng bộ bị kẹt.

## 7. Rollback, compensation và phục hồi

### 7.1. Phân biệt rollback với compensation

Rollback đưa thay đổi về trạng thái trước trong phạm vi cơ chế cho phép, ví dụ transaction chưa commit hoặc phục hồi một bản ghi bằng giá trị đã lưu. Compensation là một hành động mới nhằm bù lại tác động nghiệp vụ đã xảy ra, ví dụ hoàn tiền sau khi giao dịch đã được thanh toán hoặc phát một event điều chỉnh.

Không phải thao tác nào cũng có thể đảo ngược. Xóa dữ liệu đã phát tán, gửi email, tạo giao dịch thanh toán hoặc gửi thông báo cho đối tác có thể không thể thu hồi hoàn toàn. Khi đó, cần quy trình compensation và phê duyệt nghiệp vụ.

### 7.2. Chọn phương án phục hồi theo phạm vi

| Phương án | Khi phù hợp | Giới hạn cần hiểu |
|---|---|---|
| Transaction rollback | Thay đổi chưa commit và database hỗ trợ | Không đảo ngược side effect ngoài transaction |
| Khôi phục giá trị trước/sau | Tập bản ghi nhỏ, giá trị trước đã lưu an toàn | Cần xử lý thay đổi mới phát sinh sau thao tác |
| Chạy script sửa ngược | Có phép biến đổi đảo ngược và dữ liệu không bị thay đổi tiếp | Không phải mọi phép biến đổi đều có inverse chính xác |
| Point-in-time recovery | Sự cố dữ liệu diện rộng hoặc cần khôi phục về thời điểm trước | Có thể ảnh hưởng giao dịch hợp lệ phát sinh sau thời điểm đó |
| Restore sang môi trường tạm rồi trích xuất | Cần phục hồi chọn lọc từ backup | Cần đối soát và tránh đưa dữ liệu cũ ghi đè dữ liệu mới |
| Compensation nghiệp vụ | Side effect đã xảy ra và không thể rollback kỹ thuật | Cần owner nghiệp vụ, quy trình đối soát và dấu vết riêng |

### 7.3. Chuẩn bị dữ liệu trước/sau

Với thao tác có rủi ro, lưu snapshot hoặc tập giá trị trước thao tác đủ để phục hồi. Chỉ lưu trường cần thiết, mã hóa và giới hạn quyền truy cập. Gắn dữ liệu với operation ID, thời điểm, script version và danh sách khóa bản ghi.

Sau thao tác, lưu kết quả mới và trạng thái xử lý. Không ghi dữ liệu nhạy cảm đầy đủ vào log; có thể lưu checksum, số lượng, ID nội bộ hoặc tham chiếu tới kho evidence được bảo vệ.

### 7.4. Điều kiện không được rollback tự động

Không rollback mù quáng nếu ứng dụng hoặc người dùng đã cập nhật bản ghi sau thao tác, nếu credential đã rotation, hoặc nếu một giao dịch bên ngoài đã hoàn tất. Trong các trường hợp này, rollback có thể xóa thay đổi hợp lệ hoặc tạo trạng thái bất nhất mới.

Runbook cần chỉ rõ khi nào dừng và chuyển sang forward-fix hoặc compensation. Nếu không biết trạng thái hiện tại, trước tiên phải thu thập bằng chứng và đối soát.

## 8. Quy trình thao tác dữ liệu thủ công trong production

### Bước 1: Tiếp nhận và phân loại yêu cầu

Ghi mục tiêu nghiệp vụ, dữ liệu liên quan, mức độ rủi ro, lý do cần thao tác thủ công và người chịu trách nhiệm. Xác định có thể sửa qua ứng dụng hoặc công cụ chuẩn hay không. Nếu cần bypass luồng bình thường, ghi rõ lý do.

### Bước 2: Xác định nguồn chuẩn và phạm vi

Xác định database/schema/tenant, nguồn dữ liệu chuẩn, bản ghi mục tiêu, quan hệ phụ thuộc và side effect. Xác định số lượng tối đa, khoảng thời gian, điều kiện dừng và tác động người dùng.

### Bước 3: Chuẩn bị script và phương án phục hồi

Đưa script vào version control hoặc kho thay đổi được phê duyệt. Chuẩn bị truy vấn đọc, dry-run, snapshot hoặc bản ghi trước/sau, transaction/batch strategy và phương án rollback/compensation. Xác định log và evidence sẽ lưu ở đâu.

### Bước 4: Review và phê duyệt

Người kiểm tra độc lập xác nhận điều kiện lọc, giới hạn, môi trường, role, số lượng dự kiến và phương án phục hồi. Chủ nghiệp vụ/data owner phê duyệt tác động. Với thao tác nghiêm trọng, xác nhận người giám sát và cửa sổ thực hiện.

### Bước 5: Xác minh trước khi chạy

Kiểm tra lại connection, environment ID, database role, thời điểm, backup, trạng thái hệ thống và số lượng bản ghi. Chạy dry-run và so sánh kết quả với phê duyệt. Nếu có bất kỳ khác biệt nào, dừng.

### Bước 6: Thực hiện theo giới hạn

Chạy đúng script và tham số đã phê duyệt. Theo dõi row count, thời gian, lock, CPU/I/O, replication lag, queue, error rate và cảnh báo. Thực hiện theo batch nếu cần; dừng khi vượt ngưỡng hoặc kết quả khác dự kiến.

### Bước 7: Xác minh sau thao tác

Đọc lại dữ liệu, đối chiếu số lượng và invariant nghiệp vụ, kiểm tra các hệ thống phụ thuộc, cache, event và báo cáo. Chạy truy vấn xác nhận độc lập với điều kiện chọn bản ghi tương ứng. Xác minh người dùng hoặc quy trình nghiệp vụ có kết quả mong đợi.

### Bước 8: Đóng thay đổi và lưu dấu vết

Ghi số bản ghi dự kiến/thực tế, thời gian, script version, người thực hiện, người giám sát, kết quả, sai lệch, hành động phục hồi và link evidence. Thu hồi quyền tạm thời, xóa dữ liệu tạm theo chính sách và cập nhật runbook nếu phát hiện khoảng trống.

## 9. Ví dụ minh họa: sửa trạng thái đơn hàng sau lỗi tích hợp

Giả sử một lỗi tích hợp khiến một nhóm đơn hàng đã được thanh toán thành công ở cổng thanh toán nhưng trong database nội bộ vẫn ở trạng thái `PAYMENT_PENDING`. Đội hỗ trợ yêu cầu cập nhật các đơn này sang trạng thái đã thanh toán để quy trình kho vận tiếp tục.

**Rủi ro:** nếu chỉ cập nhật trạng thái mà không xác minh giao dịch với cổng thanh toán, có thể đánh dấu nhầm đơn chưa thanh toán. Nếu phát lại event nhiều lần, hệ thống có thể tạo lệnh xuất kho trùng. Nếu cập nhật quá nhiều đơn, database lock và downstream backlog có thể tăng.

**Xác định nguồn chuẩn:** cổng thanh toán là nguồn xác nhận trạng thái thu tiền; database đơn hàng là nguồn trạng thái nội bộ; event bus thông báo thay đổi cho kho vận và hóa đơn. Đội ngũ phải đối chiếu transaction ID, amount, currency, order ID và kết quả xác nhận, không chỉ dựa vào danh sách do người dùng gửi.

**Giới hạn:** yêu cầu chỉ bao gồm các order ID đã được đối soát, trong một khoảng thời gian cụ thể. Dry-run phải cho đúng số đơn dự kiến, tất cả đều ở trạng thái `PAYMENT_PENDING`, không có refund/chargeback và chưa có event fulfillment đã phát. Nếu có bản ghi không thỏa, đưa vào danh sách ngoại lệ thay vì cố cập nhật.

**Kiểm soát thực hiện:** script version được review bởi DBA và owner nghiệp vụ. Thao tác dùng điều kiện trạng thái hiện tại, transaction hoặc batch nhỏ phù hợp, operation ID để tránh chạy lặp. Event được phát theo outbox hoặc quy trình đã phê duyệt, với idempotency key cho consumer. Người giám sát theo dõi database latency, lock, queue lag và tỷ lệ lỗi.

**Xác minh:** sau cập nhật, đối chiếu số đơn với kết quả đối soát cổng thanh toán, kiểm tra trạng thái đơn, event outbox, trạng thái kho vận và hóa đơn. Chỉ đóng yêu cầu khi các hệ thống có trạng thái nhất quán theo quy tắc nghiệp vụ. Các trường hợp không khớp được chuyển sang quy trình xử lý ngoại lệ.

**Phục hồi:** nếu phát hiện cập nhật nhầm trước khi event được xử lý, có thể phục hồi trạng thái theo bản ghi trước và kiểm tra transaction. Nếu event đã kích hoạt xuất kho hoặc hóa đơn, không chỉ sửa database ngược; cần phối hợp nghiệp vụ để compensation và đối soát các side effect.

Ví dụ cho thấy một thao tác dữ liệu có thể tác động nhiều hệ thống và cần xác định nguồn chuẩn, giới hạn, side effect cùng điều kiện phục hồi trước khi thực hiện.

## 10. Quyền truy cập, audit và ứng phó khẩn cấp

### 10.1. Least privilege và quyền tạm thời

Tài khoản thao tác cần quyền đúng schema, bảng và hành động. Dùng tài khoản cá nhân hoặc danh tính có thể truy vết; không chia sẻ credential giữa nhiều người. Cấp quyền trong thời gian cần thiết và thu hồi sau thao tác.

Tách quyền đọc/dry-run khỏi quyền ghi nếu nền tảng cho phép. Người phê duyệt không nhất thiết phải có quyền thực thi. Với thao tác có rủi ro cao, có thể yêu cầu hai danh tính hoặc cơ chế approval trong công cụ quản trị.

### 10.2. Audit trail

Audit trail cần ghi:

- Ai yêu cầu, ai phê duyệt, ai chuẩn bị và ai thực hiện.
- Thời điểm, môi trường, database/resource ID và role sử dụng.
- Script/version/hash, tham số và operation ID.
- Số lượng bản ghi dự kiến, số lượng thực tế và kết quả.
- Truy vấn hoặc bằng chứng trước/sau ở dạng bảo vệ dữ liệu.
- Sai lệch, lỗi, retry, rollback/compensation và quyết định liên quan.

Audit log nên được lưu ở nơi có quyền truy cập phù hợp và chống sửa/xóa trái phép theo yêu cầu tổ chức. Không ghi password, token hoặc dữ liệu cá nhân không cần thiết vào log.

### 10.3. Break-glass trong sự cố

Trong sự cố nghiêm trọng, có thể cần thao tác khẩn cấp trước khi hoàn tất quy trình thông thường. Break-glass phải có điều kiện kích hoạt, người có thẩm quyền, quyền giới hạn, giám sát, audit và rà soát sau sự cố.

Ngay cả trong tình huống khẩn cấp, cần giữ các kiểm soát tối thiểu: xác nhận môi trường và nguồn dữ liệu, giới hạn phạm vi, lưu bằng chứng trước/sau, có người quan sát nếu khả thi và xác minh kết quả. Sau khi dịch vụ ổn định, hoàn thiện change record, thu hồi quyền và đánh giá liệu thao tác có tạo thêm rủi ro hay không.

### 10.4. Khi phát hiện thao tác sai

Nếu câu lệnh chạy sai phạm vi, ảnh hưởng vượt dự kiến hoặc kết quả không rõ:

1. Dừng script hoặc batch tiếp theo bằng cơ chế đã chuẩn bị.
2. Không chạy thêm lệnh sửa ngược khi chưa hiểu trạng thái hiện tại.
3. Thông báo incident commander/service owner và data owner theo mức độ.
4. Bảo toàn audit log, operation ID, output và snapshot/bằng chứng liên quan.
5. Xác định phạm vi dữ liệu, side effect và hệ thống downstream đã nhận thay đổi.
6. Chọn rollback, restore chọn lọc hoặc compensation cùng người có thẩm quyền.
7. Đối soát và xác minh sau phục hồi; ghi nhận bài học và hành động ngăn tái diễn.

## 11. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Phân loại thao tác | Chính sách phân loại read/write, reversible/irreversible và mức rủi ro | Chọn một thao tác mẫu và xác định đúng cấp phê duyệt |
| Ownership | Data owner, service owner, người thực hiện và người kiểm tra | Kiểm tra ma trận trách nhiệm và đường chuyển cấp |
| Quyền truy cập | Role, quyền tạm thời, break-glass và audit | Xác minh tài khoản chỉ có quyền cần thiết và có thể truy vết |
| Phạm vi | Ticket, điều kiện lọc, row count và blast radius | Chạy dry-run, đối chiếu số lượng với phê duyệt |
| Script | Version, review, parameterization và điều kiện dừng | Kiểm tra script được phê duyệt khớp nội dung thực thi |
| Phục hồi | Backup, snapshot, before/after record và rollback/compensation plan | Kiểm tra khả năng restore hoặc phục hồi chọn lọc |
| Side effect | Trigger, CDC, event, cache và downstream mapping | Lần theo một bản ghi qua các hệ thống liên quan |
| Thực thi | Timeline, batch checkpoint, row count và metrics | Diễn tập trong môi trường phù hợp hoặc xem evidence thao tác gần nhất |
| Xác minh | Invariant, reconciliation, post-check và owner xác nhận | Đối chiếu nguồn chuẩn, bản sao và kết quả nghiệp vụ |
| Audit | Log, approval, operation ID và evidence location | Kiểm tra người khác có thể tái dựng ai đã làm gì và khi nào |

### 11.1. Tiêu chí đánh giá

Một quy trình thao tác dữ liệu có thể được xem là sẵn sàng khi:

- Phân loại được thao tác và xác định người có quyền phê duyệt.
- Biết nguồn dữ liệu chuẩn, phạm vi ảnh hưởng và side effect.
- Có giới hạn số lượng, thời gian, tốc độ và điều kiện dừng.
- Có dry-run và cách xác minh môi trường, bản ghi mục tiêu.
- Script được review, có version và có thể truy vết.
- Có phương án backup/rollback/compensation phù hợp với tính đảo ngược.
- Có người giám sát, dashboard và runbook khi thao tác ảnh hưởng production.
- Có kiểm tra sau thao tác trên dữ liệu và hệ thống phụ thuộc.
- Có audit trail, thu hồi quyền tạm thời và xử lý ngoại lệ.

Nếu chưa xác định được dữ liệu nào là nguồn chuẩn, không có cách khôi phục hợp lý hoặc thao tác không có giới hạn, cần ghi nhận là khoảng trống nghiêm trọng trước khi cho phép thực hiện.

## 12. Mẫu runbook thao tác dữ liệu

Mẫu dưới đây giúp chuẩn hóa thông tin cần có. Điều chỉnh theo công cụ và chính sách của tổ chức.

```yaml
data_operation:
  operation_id: <unique-change-id>
  service: <service-id>
  environment: production
  purpose: <business-reason>
  source_of_truth: <system-and-data-owner>
  data_scope:
    entity: <table-or-entity>
    selection_reference: <approved-query-or-id-list>
    expected_records: <count>
    maximum_records: <approved-limit>
  risk:
    severity: <low|medium|high|critical>
    blast_radius: <impact-description>
    downstream_effects: <dependency-list>
  controls:
    requester: <role-or-person>
    approver: <role-or-person>
    executor: <role-or-person>
    reviewer: <role-or-person>
    script_version: <commit-or-hash>
    dry_run_evidence: <link>
    backup_or_before_state: <link>
    stop_conditions: <conditions>
  execution:
    window: <approved-window>
    batch_size: <tested-value>
    rate_limit: <tested-limit>
    monitoring: <dashboard-link>
  recovery:
    method: <rollback|restore|compensation|forward-fix>
    runbook: <link>
  verification:
    post_checks: <query-or-checklist-link>
    reconciliation: <evidence-link>
    result: <pending|passed|failed>
  audit:
    started_at: <timestamp>
    completed_at: <timestamp>
    actual_records: <count>
    evidence_location: <protected-link>
```

Mẫu không chứa giá trị dữ liệu hoặc secret thật. `selection_reference` nên trỏ tới truy vấn/script đã review trong kho được kiểm soát, không chỉ tới một đoạn SQL dán trong ticket không có version.

## 13. Checklist trước, trong và sau thao tác

### Trước khi thực hiện

- [ ] Có lý do nghiệp vụ và xác định vì sao cần thao tác thủ công.
- [ ] Đã xác định nguồn dữ liệu chuẩn và owner.
- [ ] Đã đánh giá blast radius, dữ liệu nhạy cảm và side effect.
- [ ] Có giới hạn bản ghi, thời gian, batch, tốc độ và điều kiện dừng.
- [ ] Đã xác minh môi trường, database/resource ID và role.
- [ ] Có truy vấn đọc, dry-run và số lượng dự kiến.
- [ ] Script/version được review và phê duyệt gắn với đúng phạm vi.
- [ ] Backup/before-state và phương án rollback/compensation đã sẵn sàng.
- [ ] Có người giám sát, dashboard và runbook phù hợp.

### Trong khi thực hiện

- [ ] Chạy đúng script và tham số đã phê duyệt.
- [ ] Theo dõi row count, batch checkpoint và operation ID.
- [ ] Theo dõi latency, lock, CPU/I/O, replication lag và downstream backlog.
- [ ] Dừng khi vượt giới hạn hoặc kết quả khác dry-run.
- [ ] Không tự ý mở rộng phạm vi hoặc tăng tốc khi chưa review.
- [ ] Ghi lại lỗi, retry và mọi quyết định thay đổi trong lúc thực hiện.

### Sau khi thực hiện

- [ ] Đọc lại và xác minh dữ liệu nguồn chuẩn.
- [ ] Kiểm tra invariant nghiệp vụ, constraint và quan hệ dữ liệu.
- [ ] Đối soát event, cache, search index và hệ thống phụ thuộc.
- [ ] Xác nhận kết quả với owner nghiệp vụ/data owner.
- [ ] Lưu số lượng thực tế, thời gian và evidence trước/sau.
- [ ] Thu hồi quyền tạm thời và xóa dữ liệu tạm theo chính sách.
- [ ] Đóng change record hoặc tạo incident/follow-up nếu có sai lệch.
- [ ] Cập nhật runbook và guardrail nếu phát hiện khoảng trống.

## 14. Những sai lầm thường gặp

**Chạy UPDATE hoặc DELETE trước khi xem tập bản ghi.** Điều kiện lọc có thể rộng hơn dự kiến. Luôn chạy truy vấn đọc/dry-run, kiểm tra row count và giới hạn tối đa.

**Chỉ dùng transaction làm biện pháp an toàn.** Transaction không bảo vệ side effect ngoài database, không thay thế backup và có thể không áp dụng cho mọi DDL hoặc thao tác. Phải hiểu semantics của hệ quản trị và hệ thống phụ thuộc.

**Sửa bản sao thay vì nguồn chuẩn.** Cache hoặc search index có thể bị ghi đè trong lần đồng bộ sau. Xác định nguồn chuẩn và quy trình lan truyền.

**Không tính tới trigger và event.** Một lần cập nhật có thể phát thông báo hoặc kích hoạt giao dịch downstream. Lần theo side effect trước khi thực hiện.

**Chạy lại script sau timeout mà không biết lần đầu đã commit chưa.** Có thể tạo duplicate hoặc lặp side effect. Dùng operation ID, idempotency và checkpoint để xác định trạng thái.

**Không giới hạn batch hoặc tốc độ.** Thao tác có thể gây lock, replica lag và quá tải downstream. Thử nghiệm batch size, rate limit và điều kiện dừng.

**Rollback bằng cách khôi phục toàn bộ backup.** Có thể xóa giao dịch hợp lệ phát sinh sau snapshot. Chọn rollback transaction, phục hồi chọn lọc hoặc compensation theo phạm vi.

**Người thực hiện tự phê duyệt.** Thiếu kiểm tra độc lập làm tăng nguy cơ sai phạm vi. Áp dụng separation of duties theo mức rủi ro.

**Không xác minh sau thao tác.** Row count thành công không chứng minh trạng thái nghiệp vụ đúng. Đối soát nguồn chuẩn và các hệ thống phụ thuộc.

**Bằng chứng chứa dữ liệu nhạy cảm.** Audit trail cần đủ để tái dựng thao tác nhưng không nên sao chép toàn bộ dữ liệu cá nhân hoặc secret vào ticket/log.

## 15. Duy trì kiểm soát trong vòng đời dịch vụ

Thao tác dữ liệu thủ công thường xuất hiện khi hệ thống có lỗi, migration hoặc quy trình hỗ trợ chưa bao phủ một trường hợp. Sau mỗi lần thao tác, cần xem xét liệu nguyên nhân gốc có thể được xử lý trong ứng dụng, công cụ quản trị hoặc quy trình tự động để giảm nhu cầu can thiệp trực tiếp.

Service owner và data owner nên định kỳ rà soát:

- Các thao tác thủ công đã thực hiện, tần suất và loại lỗi dẫn tới thao tác.
- Tài khoản và quyền đặc biệt còn được cấp.
- Script cũ, truy vấn chưa có owner hoặc quy trình không còn phù hợp.
- Các side effect và phụ thuộc đã thay đổi.
- Kết quả rollback/restore drill và khả năng phục hồi chọn lọc.
- Phát hiện audit, sai lệch dữ liệu và hành động khắc phục còn mở.

Có thể chuẩn hóa các thao tác lặp lại thành công cụ nội bộ có kiểm tra đầu vào, preview, giới hạn, approval, audit và xác minh sau thực hiện. Tự động hóa không loại bỏ rủi ro; công cụ vẫn cần quyền tối thiểu, test, version và kiểm soát phạm vi.

Hồ sơ dịch vụ nên liên kết tới chính sách thao tác dữ liệu, runbook, script đã review, nguồn dữ liệu chuẩn, dashboard, quy trình backup/restore và đầu mối phê duyệt. Khi người nhận bàn giao biết thao tác nào được phép, giới hạn ở đâu, ai chịu trách nhiệm và cách xác minh kết quả, đội ngũ có thể xử lý ngoại lệ production mà vẫn bảo vệ tính toàn vẹn, nhất quán và khả năng kiểm toán của dữ liệu.

Thao tác dữ liệu thủ công chỉ nên được thực hiện khi mục đích, phạm vi và rủi ro đã rõ. Việc giới hạn số lượng, thời gian, quyền và side effect; kiểm tra trước bằng dry-run; thực hiện có giám sát; rồi xác minh và lưu bằng chứng giúp giảm khả năng một lần sửa dữ liệu biến thành sự cố lớn hơn.
