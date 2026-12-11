# Kiểm tra migration trên dữ liệu cũ và đường nâng cấp

Database migration thay đổi cấu trúc hoặc dữ liệu để đưa một phiên bản database từ trạng thái cũ sang trạng thái mới. Một migration có thể chạy thành công trên database rỗng nhưng thất bại khi gặp dữ liệu đã tồn tại nhiều năm: cột có giá trị `NULL`, bản ghi trùng, chuỗi sai định dạng, khóa ngoại mồ côi, bảng lớn hoặc dữ liệu được ghi đồng thời trong lúc nâng cấp. Vì vậy, kiểm thử migration cần sử dụng dữ liệu đại diện cho trạng thái cũ và xác minh toàn bộ đường nâng cấp mà sản phẩm hỗ trợ.

Mục tiêu không chỉ là xác nhận câu lệnh SQL không báo lỗi. Nhóm cần chứng minh rằng dữ liệu cũ được bảo toàn hoặc chuyển đổi đúng, ràng buộc mới phù hợp với dữ liệu thực tế, ứng dụng tương thích trong giai đoạn triển khai và hệ thống có phương án phục hồi khi migration bị gián đoạn. Kết quả cần tái lập được qua schema version, migration revision, database engine, dataset revision và bằng chứng kiểm tra sau nâng cấp.

## 1. Migration và đường nâng cấp là gì?

Migration là thay đổi có quản lý đối với schema hoặc dữ liệu. Nó có thể thêm/xóa/đổi tên cột, tạo index, thay đổi constraint, chuyển đổi kiểu dữ liệu, chuẩn hóa dữ liệu, tách bảng hoặc hợp nhất cấu trúc.

Đường nâng cấp (upgrade path) mô tả các bước đưa một database từ phiên bản nguồn đến phiên bản đích. Ví dụ, hệ thống hiện hỗ trợ database schema v3, v4 và v5. Khi phát hành v5, cần xác định:

- Chỉ hỗ trợ nâng trực tiếp từ v4 lên v5 hay hỗ trợ từ v3 lên v5 qua các migration liên tiếp?
- Database mới cài đặt sẽ được tạo trực tiếp ở schema v5 hay chạy lần lượt tất cả migration từ đầu?
- Ứng dụng phiên bản cũ và mới có thể cùng hoạt động trong thời gian rolling deployment không?
- Có hỗ trợ downgrade schema hay chiến lược phục hồi là roll-forward/restore backup?
- Dữ liệu lịch sử có cần chuyển đổi, giữ nguyên hoặc lưu trữ theo quy định nghiệp vụ không?

| Khái niệm | Ý nghĩa | Bằng chứng cần lưu |
|---|---|---|
| Schema version | Phiên bản cấu trúc database hiện tại | Migration history và schema revision |
| Migration | Một thay đổi được định danh và quản lý phiên bản | File migration, checksum, thời điểm áp dụng |
| Source version | Phiên bản schema trước nâng cấp | Snapshot hoặc metadata database cũ |
| Target version | Phiên bản schema sau nâng cấp | Revision đích và cấu trúc đã xác minh |
| Upgrade path | Chuỗi migration từ source đến target | Danh sách migration và kết quả từng bước |
| Dataset revision | Phiên bản dữ liệu dùng để kiểm thử | Seed/snapshot ID, nguồn tạo và checksum |

Migration schema và migration dữ liệu thường liên quan nhưng không đồng nhất. Thêm cột là thay đổi schema; điền giá trị cho hàng triệu bản ghi cũ là công việc chuyển đổi dữ liệu. Cần kiểm tra cả hai phần và quan hệ giữa chúng.

## 2. Xác định phạm vi nâng cấp cần hỗ trợ

Trước khi viết test, xác định chính sách hỗ trợ phiên bản. Không phải hệ thống nào cũng cho phép nâng từ mọi phiên bản cũ lên phiên bản mới nhất. Một số sản phẩm yêu cầu nâng tuần tự qua từng major version; một số hỗ trợ nâng trực tiếp từ một số bản LTS.

Lập ma trận source-target rõ ràng:

| Đường nâng cấp | Có hỗ trợ? | Cách kiểm thử |
|---|---|---|
| Database mới → schema mới nhất | Có | Tạo database rỗng và chạy quy trình cài đặt/migration chuẩn |
| Phiên bản liền trước → phiên bản mới | Có | Khôi phục snapshot phiên bản trước, chạy upgrade |
| Phiên bản cũ nhất còn hỗ trợ → mới nhất | Theo chính sách | Kiểm tra trực tiếp hoặc qua từng phiên bản trung gian |
| Phiên bản đã hết hỗ trợ → mới nhất | Không hoặc có điều kiện | Xác minh thông báo từ chối và hướng dẫn nâng cấp trung gian |
| Schema mới → schema cũ | Thường hạn chế | Chỉ kiểm thử nếu có downgrade được hỗ trợ chính thức |

Không suy ra rằng migration chạy tuần tự từ đầu đồng nghĩa mọi upgrade path đều được hỗ trợ. Nếu sản phẩm yêu cầu người dùng nâng v3 lên v4 trước khi lên v5, tài liệu và công cụ nâng cấp cần kiểm tra điều kiện đó và báo lỗi rõ khi người dùng cố bỏ qua bước.

### 2.1. Kiểm tra database mới và database đã tồn tại

Hai đường này có thể tạo trạng thái khác nhau:

- **Fresh install:** database rỗng được dựng từ đầu đến schema mới nhất.
- **Upgrade:** database có schema và dữ liệu từ phiên bản trước được chuyển đổi.

Fresh install có thể bỏ qua các lỗi chỉ xuất hiện trên dữ liệu cũ, chẳng hạn bản ghi có giá trị null hoặc trùng lặp. Ngược lại, upgrade path có thể chạy qua nhiều migration trong khi fresh install dùng baseline schema đã đóng gói. Nếu hệ thống hỗ trợ cả hai, phải kiểm tra cả hai và xác nhận kết quả cuối có cấu trúc tương đương.

## 3. Xây dựng bộ dữ liệu cũ đại diện

Một migration test chỉ có giá trị khi dữ liệu đầu vào phản ánh các trạng thái mà hệ thống có thể gặp trong thực tế. Chỉ tạo một vài hàng dữ liệu sạch thường không đủ.

### 3.1. Thu thập đặc điểm dữ liệu hiện hữu

Phân tích schema và dữ liệu của phiên bản nguồn để xác định:

- Cột nullable, giá trị mặc định và trường bắt buộc.
- Giá trị cũ không còn hợp lệ theo quy tắc mới.
- Bản ghi trùng theo khóa tự nhiên hoặc khóa nghiệp vụ.
- Chuỗi rỗng, khoảng trắng, khác biệt hoa/thường và Unicode.
- Giá trị số ngoài miền, độ chính xác decimal và dữ liệu vượt giới hạn cột.
- Ngày giờ cũ, timezone, ngày biên và giá trị không hợp lệ.
- Quan hệ cha-con, khóa ngoại mồ côi và dữ liệu thiếu liên kết.
- Bản ghi đã xóa mềm, trạng thái lịch sử và dữ liệu lưu trữ.
- Bảng lớn, phân bố dữ liệu lệch và các nhóm dữ liệu hiếm.

Đừng chỉ kiểm tra dữ liệu trung bình. Các trường hợp hiếm như một mã khách hàng có khoảng trắng cuối, một đơn hàng không có địa chỉ giao hàng hoặc một timestamp ở ranh giới ngày có thể làm migration thất bại.

### 3.2. Các nhóm dữ liệu cần có

| Nhóm dữ liệu | Ví dụ | Rủi ro migration |
|---|---|---|
| Dữ liệu bình thường | Bản ghi đủ trường và quan hệ hợp lệ | Kiểm tra chuyển đổi cơ bản |
| Giá trị thiếu | `NULL`, chuỗi rỗng, trường chưa từng được điền | Backfill và constraint mới |
| Giá trị trùng | Email hoặc mã nghiệp vụ trùng theo quy tắc mới | Unique constraint và xử lý xung đột |
| Giá trị biên | Số lớn nhất, số âm, ngày cuối tháng, chuỗi dài tối đa | Tràn kiểu, cắt dữ liệu, sai rounding |
| Giá trị không chuẩn | Khoảng trắng, chữ hoa/thường, Unicode, định dạng cũ | Chuẩn hóa và chuyển đổi |
| Quan hệ phức tạp | Nhiều cấp cha-con, bản ghi mồ côi | Thay đổi khóa ngoại và thứ tự cập nhật |
| Dữ liệu lịch sử | Bản ghi archived hoặc soft-deleted | Bảo toàn audit và lịch sử |
| Dữ liệu khối lượng lớn | Hàng triệu bản ghi, phân bố lệch | Thời gian, lock, disk và hiệu năng |

### 3.3. Dùng snapshot an toàn

Nếu cần dữ liệu từ production, dùng bản sao đã được phê duyệt, giảm thiểu trường dữ liệu và ẩn danh hoặc giả danh theo chính sách. Kiểm tra nguy cơ tái nhận diện, giới hạn quyền truy cập và thời hạn lưu trữ. Không sao chép trực tiếp dữ liệu cá nhân hoặc bí mật production vào máy cá nhân, CI artifact hay container test.

Một snapshot phục vụ migration test cần ghi rõ:

- Phiên bản database engine và schema nguồn.
- Thời điểm snapshot và migration history tại thời điểm đó.
- Dataset revision, nguồn tạo và cách ẩn danh.
- Số lượng bản ghi theo bảng quan trọng.
- Checksum hoặc metadata giúp xác định đúng snapshot.
- Các thao tác đã thực hiện sau khi restore trước khi chạy migration.

Nếu không thể dùng dữ liệu production-derived, tạo synthetic dataset theo phân bố và quy tắc nghiệp vụ thực tế. Synthetic data nên bao gồm cả trường hợp bất thường đã biết, không chỉ dữ liệu lý tưởng.

## 4. Thiết kế bộ kiểm thử migration

Một bộ test đầy đủ thường gồm nhiều lớp kiểm tra. Mỗi lớp trả lời một câu hỏi khác nhau.

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Migration execution | Migration có chạy hết và được ghi nhận đúng không? | Không có exception, history table ghi đúng version/checksum |
| Schema validation | Cấu trúc mới có đúng không? | Cột, kiểu, index, constraint và default |
| Data validation | Dữ liệu cũ có được chuyển đổi đúng không? | Giá trị sau backfill khớp quy tắc |
| Integrity validation | Quan hệ và ràng buộc có còn hợp lệ không? | Không có orphan, duplicate hoặc vi phạm constraint |
| Application compatibility | Ứng dụng đọc/ghi được schema mới không? | Repository, ORM, API smoke test |
| Upgrade compatibility | Các phiên bản ứng dụng có tương thích trong rollout không? | App cũ và app mới hoạt động trên schema mở rộng |
| Performance validation | Migration có đáp ứng giới hạn vận hành không? | Thời gian, lock duration, WAL/disk và throughput |
| Recovery validation | Có thể phục hồi sau lỗi không? | Restore backup hoặc chạy forward repair |

Không dùng một câu lệnh `migrate` thành công làm bằng chứng duy nhất. Migration có thể hoàn tất nhưng chuyển dữ liệu sai, bỏ sót bản ghi hoặc làm ứng dụng cũ không tương thích.

## 5. Quy trình kiểm thử upgrade trên dữ liệu cũ

Một quy trình có thể tái lập gồm các bước sau:

1. **Chọn source version.** Xác định schema và application version nguồn được hỗ trợ.
2. **Chuẩn bị database nguồn.** Khởi tạo bằng đúng migration cũ hoặc restore snapshot đã định danh.
3. **Nạp dữ liệu cũ.** Dùng dataset revision đại diện, bao gồm dữ liệu biên và dữ liệu lịch sử.
4. **Ghi baseline.** Lưu row count, tổng kiểm soát, trạng thái quan hệ và các giá trị nghiệp vụ quan trọng.
5. **Tạo backup/snapshot.** Xác minh có thể restore trước khi thử migration.
6. **Chạy upgrade bằng công cụ production dùng.** Dùng đúng migration runner, thứ tự, quyền và cấu hình.
7. **Kiểm tra migration history.** Xác nhận version, checksum, trạng thái và không có migration dở dang.
8. **Kiểm tra schema và dữ liệu.** So sánh invariants, quan hệ, số lượng và kết quả chuyển đổi.
9. **Chạy ứng dụng trên schema mới.** Thực hiện smoke, integration và regression test phù hợp.
10. **Đánh giá hiệu năng và khả năng phục hồi.** Đo thời gian, lock, tài nguyên và thử quy trình phục hồi trong môi trường kiểm thử.
11. **Lưu bằng chứng.** Gắn Test Run ID, source/target version, dataset revision, migration revision và report.

Không chỉnh sửa snapshot nguồn sau khi đã ghi baseline. Nếu cần thay dữ liệu để thử một trường hợp khác, tạo dataset revision hoặc execution mới để kết quả có thể đối chiếu.

## 6. Kiểm tra tính đúng đắn của dữ liệu sau migration

Kiểm tra sau migration phải dựa trên các bất biến nghiệp vụ (data invariants), không chỉ kiểm tra số lượng hàng.

### 6.1. Kiểm tra số lượng bản ghi

Nếu migration chỉ thêm cột hoặc index, số lượng bản ghi thường cần giữ nguyên. Nếu migration gộp, tách hoặc loại bỏ bản ghi theo quy tắc đã phê duyệt, cần định nghĩa phép đối chiếu tương ứng.

Ví dụ:

```sql
SELECT COUNT(*) AS customer_count
FROM customer;

SELECT COUNT(*) AS order_count
FROM orders;
```

Lưu kết quả trước và sau. Không mặc định mọi bảng phải có cùng row count; hãy giải thích các thay đổi có chủ đích như deduplicate, archive hoặc split record bằng quy tắc được phê duyệt.

### 6.2. Kiểm tra tổng kiểm soát và quan hệ

Các tổng kiểm soát có thể gồm:

- Tổng số tiền theo currency và trạng thái.
- Số lượng đơn hàng theo trạng thái.
- Số khách hàng active/inactive/archived.
- Min/max timestamp hoặc giá trị số.
- Số bản ghi có null ở trường mới.
- Số khóa ngoại không tìm thấy bản ghi cha.

Ví dụ kiểm tra khóa ngoại mồ côi:

```sql
SELECT COUNT(*) AS orphan_order_count
FROM orders o
LEFT JOIN customer c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

Kết quả cần bằng giá trị được kỳ vọng theo chính sách dữ liệu. Nếu hệ thống cho phép tham chiếu đến khách hàng đã archive hoặc đã xóa mềm, truy vấn phải phản ánh đúng quy tắc đó.

### 6.3. Kiểm tra chuyển đổi theo quy tắc

Với mỗi trường được chuyển đổi, định nghĩa ánh xạ đầu vào-đầu ra. Ví dụ, nếu chuẩn hóa email bằng cách loại khoảng trắng đầu/cuối và chuyển về chữ thường, kiểm tra một tập trường hợp:

| Giá trị cũ | Giá trị sau chuyển đổi mong đợi |
|---|---|
| `"  QA@EXAMPLE.TEST "` | `qa@example.test` |
| `"user@example.test"` | `user@example.test` |
| `NULL` | `NULL` hoặc giá trị thay thế theo quy tắc đã phê duyệt |
| `""` | Xử lý theo chính sách: giữ rỗng, chuyển null hoặc đưa vào danh sách cần sửa |

Không tự đặt default cho dữ liệu cũ nếu không có căn cứ nghiệp vụ. Một giá trị không biết không đồng nghĩa với giá trị mặc định. Nếu migration không thể xác định dữ liệu đúng, cần giữ nguyên, đánh dấu ngoại lệ hoặc dừng upgrade theo chính sách thay vì đoán.

## 7. Ví dụ: thêm trường email chuẩn hóa trên dữ liệu cũ

Giả sử bảng `customer` hiện có cột `email` với dữ liệu lịch sử. Phiên bản mới cần dùng `email_normalized` để so sánh không phân biệt hoa thường và muốn bảo đảm giá trị này duy nhất. Rủi ro chính là dữ liệu cũ có null, chuỗi rỗng, khoảng trắng hoặc hai email khác chữ hoa/thường nhưng trở thành cùng giá trị sau chuẩn hóa.

### 7.1. Khảo sát dữ liệu trước migration

Đếm giá trị thiếu và phát hiện collision dự kiến:

```sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN email IS NULL THEN 1 ELSE 0 END) AS null_emails,
    SUM(CASE WHEN TRIM(email) = '' THEN 1 ELSE 0 END) AS blank_emails
FROM customer;

SELECT LOWER(TRIM(email)) AS normalized_candidate,
       COUNT(*) AS duplicate_count
FROM customer
WHERE email IS NOT NULL
  AND TRIM(email) <> ''
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1;
```

Truy vấn trên minh họa cho SQL engine hỗ trợ các hàm này; cú pháp tổng hợp có thể cần điều chỉnh theo database. Kết quả duplicate phải được phân tích theo chính sách nghiệp vụ. Không thể tạo unique index an toàn trước khi quyết định xử lý các collision.

### 7.2. Mở rộng schema

Thêm cột nullable trước để ứng dụng cũ vẫn có thể hoạt động:

```sql
ALTER TABLE customer
ADD COLUMN email_normalized VARCHAR(320);
```

Không đặt `NOT NULL` hoặc unique constraint ngay khi thêm cột nếu các hàng cũ chưa được backfill và kiểm tra. Migration đầu tiên chỉ mở rộng schema, không phá vỡ code cũ.

### 7.3. Backfill dữ liệu theo batch

Với bảng nhỏ trong test có kiểm soát, có thể dùng một câu lệnh cập nhật. Với bảng lớn, nên xử lý theo batch để giới hạn transaction, lock và lượng log/WAL.

Ví dụ PostgreSQL dùng khóa chính `id` và batch tối đa 1.000 hàng:

```sql
WITH batch AS (
    SELECT id
    FROM customer
    WHERE email_normalized IS NULL
      AND email IS NOT NULL
      AND BTRIM(email) <> ''
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE customer c
SET email_normalized = LOWER(BTRIM(c.email))
FROM batch
WHERE c.id = batch.id;
```

Worker backfill lặp lại câu lệnh cho đến khi không còn hàng phù hợp. Cú pháp này dành cho PostgreSQL; engine khác cần chiến lược batch tương ứng. `SKIP LOCKED` có thể hữu ích khi nhiều worker chia sẻ bảng, nhưng cần quản lý tiến độ để bảo đảm mọi hàng cuối cùng đều được xử lý.

Backfill phải có thể tiếp tục sau khi bị gián đoạn. Điều kiện chọn hàng chưa xử lý và phép gán xác định giúp chạy lại an toàn trong ví dụ này. Nếu phép chuyển đổi có side effect hoặc phụ thuộc thời gian, cần lưu checkpoint và thiết kế idempotency rõ ràng.

### 7.4. Xử lý dữ liệu thiếu và collision

Sau backfill, kiểm tra hàng chưa được chuyển đổi:

```sql
SELECT COUNT(*) AS missing_normalized_email
FROM customer
WHERE email IS NOT NULL
  AND BTRIM(email) <> ''
  AND email_normalized IS NULL;
```

Tiếp tục kiểm tra collision:

```sql
SELECT email_normalized, COUNT(*) AS duplicate_count
FROM customer
WHERE email_normalized IS NOT NULL
GROUP BY email_normalized
HAVING COUNT(*) > 1;
```

Nếu có collision, nhóm cần xác định quy tắc: hợp nhất tài khoản, đổi email theo xác minh người dùng, giữ bản ghi cũ ở trạng thái cần xử lý hay dừng áp dụng unique constraint. Không tự động xóa một trong các khách hàng chỉ để migration thành công.

### 7.5. Tạo unique index và chuyển ứng dụng

Chỉ sau khi dữ liệu đã đạt điều kiện mới tạo unique index. Với PostgreSQL, `CREATE UNIQUE INDEX CONCURRENTLY` có thể giảm thời gian khóa ghi so với cách tạo index thông thường trên bảng lớn, nhưng có giới hạn riêng và không chạy được bên trong transaction block. Migration runner cần hỗ trợ đánh dấu migration không transactional theo cấu hình phù hợp.

```sql
CREATE UNIQUE INDEX CONCURRENTLY ux_customer_email_normalized
ON customer (email_normalized);
```

Sau khi index được xác minh, ứng dụng có thể chuyển sang đọc/ghi trường mới theo kế hoạch. Nếu hệ thống còn chạy phiên bản ứng dụng cũ, cần bảo đảm các ghi từ phiên bản cũ không tạo ra hàng mới chưa được chuẩn hóa. Có thể dùng giai đoạn dual-write, trigger tương thích hoặc giữ backfill lặp lại cho đến khi toàn bộ instance cũ đã được thay thế.

Ví dụ này minh họa vì sao migration phải kiểm tra cả dữ liệu cũ và đường rollout. Chỉ thêm cột, backfill một lần rồi chuyển ứng dụng có thể chưa đủ nếu các instance cũ vẫn tiếp tục ghi dữ liệu trong lúc triển khai.

## 8. Chiến lược Expand-and-Contract

Với hệ thống cần hoạt động liên tục, migration phá vỡ tương thích có thể làm ứng dụng cũ lỗi trong lúc rolling deployment. Chiến lược expand-and-contract chia thay đổi thành các bước tương thích ngược.

1. **Expand schema.** Thêm cột/bảng/index mới theo cách ứng dụng cũ có thể bỏ qua. Tránh xóa hoặc đổi tên ngay trường cũ.
2. **Deploy compatibility code.** Phiên bản ứng dụng trung gian có thể đọc cấu trúc cũ và mới, hoặc ghi đồng thời theo quy tắc rõ ràng.
3. **Backfill.** Chuyển dữ liệu lịch sử theo batch, có checkpoint và khả năng chạy lại.
4. **Verify and switch reads.** Kiểm tra dữ liệu mới, chuyển ứng dụng đọc từ trường mới và theo dõi sai lệch.
5. **Stop legacy writes.** Xác nhận mọi instance/consumer cũ đã được thay thế; không còn tiến trình ghi theo schema cũ.
6. **Contract schema.** Chỉ sau thời gian xác minh mới xóa cột/bảng cũ hoặc constraint tương thích tạm thời.

Trong giai đoạn rollout, cần kiểm thử ma trận tương thích:

| Ứng dụng | Schema mở rộng | Kỳ vọng |
|---|---|---|
| Phiên bản cũ | Trước expand | Hoạt động như baseline |
| Phiên bản cũ | Sau expand | Vẫn hoạt động nếu thay đổi được thiết kế tương thích ngược |
| Phiên bản trung gian | Sau expand và trong backfill | Đọc/ghi theo quy tắc chuyển tiếp |
| Phiên bản mới | Sau backfill | Dùng dữ liệu mới và đáp ứng invariant |
| Phiên bản mới | Sau contract | Không còn phụ thuộc trường cũ |

Dual-write có thể tạo sai lệch nếu hai trường được cập nhật không nguyên tử hoặc một đường ghi bị bỏ sót. Cần xác định nguồn dữ liệu chuẩn, cách xử lý lỗi ghi một nửa và cách đối soát. Không chuyển đọc sang trường mới cho đến khi dữ liệu đã được xác minh đủ điều kiện.

## 9. Kiểm tra migration trong lúc có ghi đồng thời

Ở môi trường thật, ứng dụng có thể tiếp tục nhận request trong khi migration hoặc backfill chạy. Test chỉ trên database tĩnh chưa bao phủ được rủi ro này.

Thiết kế tình huống kiểm tra:

- Một transaction đang cập nhật hàng trong lúc backfill muốn khóa cùng hàng.
- Một bản ghi mới được tạo sau khi batch backfill đã quét qua vùng ID tương ứng.
- Ứng dụng cũ ghi dữ liệu trong giai đoạn schema mới đã được mở rộng.
- Ứng dụng mới đọc trường mới trong khi một số hàng chưa backfill.
- Một consumer xử lý message dựa trên schema cũ trong lúc producer đã phát payload mới.

Kiểm tra tính nhất quán sau khi các thao tác đồng thời hoàn tất. Dùng barrier hoặc điều phối test để tạo đúng thứ tự cần kiểm tra thay vì dựa vào sleep. Ghi lại transaction, thời điểm, lock wait và trạng thái dữ liệu cuối.

Nếu migration cần khóa bảng, xác định loại lock và thời gian giữ lock của database engine. Một migration có thể nhanh trên vài trăm hàng nhưng gây downtime đáng kể trên bảng production lớn. Kiểm tra trên volume đại diện và theo dõi lock duration, transaction duration, replication lag và dung lượng log khi có liên quan.

## 10. Kiểm tra hiệu năng và rủi ro vận hành

Migration trên dữ liệu lớn có thể thất bại vì thời gian chạy, lock, disk hoặc replication lag dù logic chuyển đổi đúng.

Các yếu tố cần đo:

- Thời gian hoàn tất từng migration và tổng upgrade path.
- Thời gian giữ lock và số request bị chờ hoặc timeout.
- Số lượng hàng xử lý mỗi batch và throughput.
- CPU, RAM, disk, temporary space và WAL/transaction log.
- Replication lag hoặc ảnh hưởng đến read replica.
- Tỷ lệ lỗi và khả năng tiếp tục sau khi worker bị dừng.
- Thời gian tạo index, validate constraint và chạy kiểm tra sau migration.

Volume test cần đại diện cho quy mô và phân bố production, không chỉ nhân bản số lượng hàng một cách ngẫu nhiên. Nếu bảng có index, partition, foreign key hoặc trigger, giữ các đặc điểm đó trong môi trường kiểm thử.

### 10.1. Tạo index và constraint trên bảng lớn

Việc tạo index hoặc thêm constraint có thể quét toàn bộ bảng và giữ lock. Database engine khác nhau có cách hỗ trợ online/concurrent DDL khác nhau. Với PostgreSQL, `CREATE INDEX CONCURRENTLY` có các điều kiện riêng; với MySQL/InnoDB, mức hỗ trợ online DDL phụ thuộc loại thay đổi và phiên bản; với SQL Server, một số thao tác có tùy chọn online theo edition và loại index.

Không sao chép một cú pháp online DDL từ engine này sang engine khác. Kiểm tra đúng phiên bản database production, giới hạn transaction của migration tool và kế hoạch khi thao tác online thất bại giữa chừng.

### 10.2. Transaction và migration dài

Không phải mọi DDL đều transactional trên mọi database. PostgreSQL hỗ trợ transaction cho nhiều thay đổi schema, nhưng một số thao tác như tạo index concurrently không thể chạy trong transaction block. Một số thao tác DDL của MySQL có implicit commit. Migration tool có thể mặc định bọc changeset trong transaction, vì vậy cần cấu hình đúng cho thao tác đặc thù.

Với backfill dài, transaction quá lớn có thể giữ lock lâu, tạo lượng log lớn hoặc gây khó phục hồi. Cân nhắc batch commit, checkpoint và khả năng resume. Đảm bảo mỗi batch có thể chạy lại mà không nhân đôi hoặc làm sai dữ liệu.

## 11. Migration failure, retry và phục hồi

Một migration có thể thất bại vì constraint mới vi phạm dữ liệu cũ, disk đầy, lock timeout, mất kết nối hoặc tiến trình bị dừng. Cần biết database đang ở trạng thái nào trước khi quyết định retry.

### 11.1. Xác định trạng thái sau lỗi

Sau khi migration thất bại, kiểm tra:

- Migration history ghi trạng thái gì? Đã hoàn tất, thất bại hay còn bản ghi dở dang?
- Những DDL/DML nào đã commit?
- Có transaction rollback tự động hay có thao tác đã commit từng phần?
- Index/constraint có ở trạng thái hợp lệ hay chưa?
- Backfill đã xử lý đến checkpoint nào?
- Ứng dụng có đang chạy với schema một phần hay không?

Không chạy lại migration một cách mù quáng. Nếu công cụ đánh dấu migration failed, phải dùng quy trình repair/resume được hỗ trợ. Nếu một migration không transactional đã tạo một phần tài nguyên, kiểm tra và xử lý trạng thái đó trước khi retry.

### 11.2. Idempotency và checkpoint

Một backfill có thể chạy lại an toàn nếu:

- Xác định được hàng chưa xử lý bằng trạng thái hoặc checkpoint.
- Phép chuyển đổi là xác định và không tạo side effect lặp.
- Có khóa hoặc điều kiện ngăn cập nhật hai lần sai cách.
- Có thể đối soát số hàng đã xử lý và số hàng còn lại.

Không cố biến mọi schema migration thành idempotent bằng cách bỏ qua lỗi nếu object đã tồn tại. Cách đó có thể che giấu schema drift. Migration versioned nên được quản lý bằng history/checksum; khi đã áp dụng ở môi trường dùng chung, không sửa nội dung migration cũ mà tạo migration mới để sửa sai.

### 11.3. Rollback hay roll-forward?

Rollback ứng dụng và rollback database là hai việc khác nhau. Đưa ứng dụng về phiên bản cũ không tự động đưa schema và dữ liệu về trạng thái cũ.

| Phương án | Khi phù hợp | Rủi ro cần đánh giá |
|---|---|---|
| Rollback transaction | Migration nằm trong transaction và chưa commit | DDL engine/tool có thể không hỗ trợ đầy đủ |
| Downgrade migration | Có migration ngược đã được thiết kế và kiểm thử | Có thể mất dữ liệu mới hoặc không đảo ngược được phép biến đổi |
| Roll-forward fix | Schema đã thay đổi, sửa bằng migration mới | Cần giữ ứng dụng tương thích với trạng thái trung gian |
| Restore backup/PITR | Cần quay về mốc dữ liệu trước thay đổi | Mất các ghi phát sinh sau mốc restore nếu không có kế hoạch replay |

Với thay đổi phá hủy dữ liệu, roll-forward hoặc restore thường cần được đánh giá kỹ hơn downgrade tự động. Một cột đã bị xóa hoặc dữ liệu đã bị gộp có thể không thể khôi phục chỉ bằng script ngược. Trước khi triển khai, xác định RPO/RTO, backup, point-in-time recovery và cách xử lý ghi mới trong quá trình phục hồi.

## 12. Kiểm tra bằng Flyway hoặc Liquibase

Migration test nên dùng cùng công cụ và cơ chế mà pipeline/production dùng. Không chỉ chạy SQL thủ công nếu production thực thi thông qua Flyway hoặc Liquibase, vì history, checksum, transaction và thứ tự có thể khác.

### 12.1. Flyway

Flyway thường quản lý migration versioned qua tên file như `V1__create_customer.sql`, `V2__add_email_normalized.sql`. Bảng history lưu version, description, checksum và trạng thái áp dụng. Test cần xác minh:

- Migration được khám phá đúng location và thứ tự.
- Version và checksum được ghi nhận như mong đợi.
- Không có migration pending ngoài dự kiến.
- `validate` phát hiện checksum mismatch hoặc history không nhất quán.
- Upgrade từ schema cũ chạy qua đúng chuỗi version.

Không sửa file versioned migration đã áp dụng ở môi trường dùng chung; thay đổi checksum sẽ làm validation thất bại. Tạo migration version mới để sửa lỗi hoặc bổ sung chuyển đổi.

### 12.2. Liquibase

Liquibase quản lý thay đổi qua changelog và changeset, với định danh, author, path và checksum. Test cần xác minh changeset được áp dụng đúng, `DATABASECHANGELOG` phản ánh trạng thái mong đợi và precondition/failure behavior hoạt động đúng.

Nếu dùng `preConditions`, cần test cả nhánh thỏa và không thỏa điều kiện. Cấu hình `onFail`/`onError` phải phản ánh chính sách: fail migration, mark ran, warn hoặc skip. Không dùng `MARK_RAN` chỉ để làm pipeline xanh khi schema thực tế chưa được xác minh.

### 12.3. Kiểm thử lịch sử migration

Tạo database từ migration cũ hoặc restore snapshot source version, sau đó chạy migration mới qua đúng runner. Kiểm tra history table, checksum, thứ tự và schema cuối. Với fresh install, chạy toàn bộ migration từ đầu và so sánh schema cuối với đường upgrade.

## 13. Kiểm tra tính tương đương giữa fresh install và upgrade

Nếu hệ thống hỗ trợ cả cài mới và nâng cấp, hai đường nên hội tụ về một trạng thái schema và dữ liệu nền tương đương.

Một cách kiểm tra:

1. Tạo database A rỗng và chạy toàn bộ migration đến target version.
2. Tạo database B ở source version, nạp old dataset rồi chạy upgrade path.
3. So sánh schema metadata: bảng, cột, kiểu, index, constraint, default và sequence.
4. So sánh reference data hoặc seed data theo quy tắc.
5. Chạy cùng bộ contract/integration test trên cả hai database.
6. Ghi rõ những khác biệt dữ liệu được phép do database B có lịch sử giao dịch.

Không yêu cầu dữ liệu nghiệp vụ của hai database phải giống nhau vì một bên rỗng và một bên có lịch sử. Điều cần tương đương là cấu trúc, quy tắc, dữ liệu tham chiếu và khả năng thực thi ứng dụng theo phiên bản đích.

## 14. Tự động hóa migration test trong CI/CD

Một pipeline có thể tạo database tạm bằng Testcontainers hoặc dịch vụ database cô lập, sau đó thực hiện upgrade test trên nhiều source version.

Luồng tham khảo:

```mermaid
flowchart TD
    A[Checkout source và migration files] --> B[Resolve database engine/version]
    B --> C[Tạo database source version]
    C --> D[Load old dataset revision]
    D --> E[Record baseline invariants]
    E --> F[Run migration tool]
    F --> G{Upgrade thành công?}
    G -- Không --> H[Thu thập logs/history và fail setup]
    G -- Có --> I[Validate schema và data invariants]
    I --> J[Run application smoke/regression]
    J --> K[Measure duration và lock/resource usage]
    K --> L[Publish report và evidence]
```

Pipeline nên tách các loại kết quả:

- **Migration setup failure:** không thể tạo database hoặc nạp source dataset.
- **Migration execution failure:** migration tool không hoàn tất.
- **Data validation failure:** migration chạy xong nhưng dữ liệu không đáp ứng invariant.
- **Application regression failure:** ứng dụng không hoạt động đúng trên schema mới.
- **Performance threshold failure:** thời gian hoặc mức tài nguyên vượt giới hạn đã định.

Phân loại rõ giúp nhóm biết lỗi nằm ở hạ tầng, migration, dữ liệu hay ứng dụng. Không gộp mọi trường hợp thành một test fail chung.

### 14.1. Ma trận CI theo phiên bản nguồn

Nếu sản phẩm hỗ trợ nhiều source version, có thể tạo matrix job:

| Job | Database source | Dataset | Kết quả mong đợi |
|---|---|---|---|
| Fresh install | Empty | Reference seed | Đạt target schema |
| Previous release | Schema vN-1 | Dataset thông thường và biên | Upgrade thành công |
| Oldest supported | Schema vN-k | Snapshot đại diện | Đạt target qua path hỗ trợ |
| Legacy unsupported | Schema ngoài phạm vi | Dataset tương ứng | Từ chối có hướng dẫn rõ |
| Large volume | Schema nguồn được chọn | Synthetic volume lớn | Đạt giới hạn thời gian/lock |

Không nhất thiết chạy mọi job ở mọi pull request. Có thể chạy tập nhanh ở PR và ma trận đầy đủ theo lịch hoặc trước release, miễn quality gate và phạm vi được ghi rõ.

## 15. Bằng chứng và khả năng truy vết

Mỗi lần migration test cần liên kết được:

- Test Run ID và execution ID.
- Application build/source revision.
- Database engine, version và image digest.
- Source schema version và target schema version.
- Migration tool/version, migration revision và checksum.
- Dataset/snapshot revision và cách ẩn danh.
- Baseline counts/invariants trước nâng cấp.
- Thời gian migration, trạng thái từng bước và log lỗi.
- Kết quả schema/data validation sau nâng cấp.
- Report ứng dụng, performance và recovery test.

Không lưu password, connection string có credential, dữ liệu cá nhân hoặc payload nhạy cảm trong report. Dùng secret reference hoặc endpoint đã làm sạch. Artifact cần có quyền truy cập và thời hạn lưu phù hợp với mức nhạy cảm của dataset.

## 16. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ test trên database rỗng | Bỏ sót null, duplicate và dữ liệu lịch sử | Dùng snapshot hoặc synthetic dataset đại diện |
| Chỉ xác nhận migration command exit 0 | Dữ liệu có thể bị chuyển đổi sai | Kiểm tra schema, invariants, quan hệ và ứng dụng |
| Tạo unique constraint trước khi xử lý duplicate | Migration fail hoặc phải dừng ghi | Phân tích collision, xử lý dữ liệu rồi mới enforce |
| Backfill một transaction quá lớn | Lock lâu, log tăng và khó phục hồi | Chia batch, checkpoint và đo hiệu năng |
| Giả định DDL luôn transactional | Retry có thể gặp schema một phần | Kiểm tra đặc tính engine và migration tool |
| Sửa migration đã áp dụng | Checksum mismatch và lệch môi trường | Tạo migration mới để sửa |
| Dùng dữ liệu production chưa bảo vệ | Rò rỉ dữ liệu nhạy cảm | Ẩn danh, giảm thiểu và kiểm soát truy cập |
| Xóa cột cũ cùng lúc deploy code mới | App cũ có thể lỗi trong rolling deployment | Dùng expand-and-contract |
| Dual-write nhưng không đối soát | Hai trường có thể lệch nhau | Xác định nguồn chuẩn, atomicity và reconciliation |
| Retry migration không kiểm tra trạng thái | Tạo dữ liệu trùng hoặc lỗi schema | Kiểm tra history, checkpoint và phần đã commit |
| Chỉ kiểm tra downgrade script | Mất dữ liệu khi rollback | Có backup/PITR và phương án roll-forward |
| Test trên volume nhỏ hơn production nhiều | Bỏ sót lock và thời gian thực thi | Dùng volume/phân bố đại diện và đặt ngưỡng |

## 17. Checklist kiểm thử migration trên dữ liệu cũ

**Phạm vi và nguồn dữ liệu**

- [ ] Đã xác định source version, target version và các upgrade path được hỗ trợ.
- [ ] Đã phân biệt fresh install với upgrade từ database đã tồn tại.
- [ ] Dataset có revision, nguồn tạo và được ẩn danh/giảm thiểu phù hợp.
- [ ] Dataset có null, duplicate, biên, Unicode, lịch sử và quan hệ phức tạp khi phù hợp.
- [ ] Snapshot nguồn có thể restore và baseline đã được ghi lại.

**Thực thi migration**

- [ ] Dùng đúng migration tool, version, cấu hình và thứ tự production sử dụng.
- [ ] Migration history/checksum/version được xác minh.
- [ ] Backfill có batch/checkpoint và có thể tiếp tục an toàn.
- [ ] DDL, transaction, lock và giới hạn của database engine đã được đánh giá.
- [ ] Kịch bản có ghi đồng thời và rolling deployment đã được xem xét.

**Xác minh sau nâng cấp**

- [ ] Schema, index, constraint, default và sequence đạt trạng thái đích.
- [ ] Row count và các tổng kiểm soát phù hợp với quy tắc chuyển đổi.
- [ ] Không có duplicate/orphan hoặc dữ liệu thiếu ngoài dự kiến.
- [ ] Giá trị chuyển đổi đúng theo mapping và quy tắc nghiệp vụ.
- [ ] Ứng dụng và consumer tương thích với schema sau nâng cấp.
- [ ] Fresh install và upgrade path hội tụ về trạng thái schema tương đương.

**Hiệu năng, phục hồi và truy vết**

- [ ] Đã đo thời gian, lock, disk/log và replication lag nếu có.
- [ ] Đã kiểm thử failure/retry và trạng thái migration một phần.
- [ ] Có phương án rollback, roll-forward hoặc restore/PITR được kiểm chứng.
- [ ] Test Run ID, source/target version, dataset revision và migration checksum được lưu.
- [ ] Report và artifact không chứa secret hoặc dữ liệu nhạy cảm.

Kiểm thử migration trên dữ liệu cũ giúp phát hiện các lỗi chỉ xuất hiện sau thời gian vận hành dài: dữ liệu thiếu chuẩn, bản ghi trùng, lịch sử phức tạp, khối lượng lớn và tương tác với phiên bản ứng dụng đang chạy. Khi kiểm tra cả đường fresh install, upgrade path, tính đúng đắn dữ liệu, khả năng tương thích và phục hồi, nhóm có thể phát hành thay đổi database với bằng chứng rõ ràng và khả năng truy vết trong CI/CD.
