# Phân biệt migration, bản sao lưu và dữ liệu khởi tạo

## 1. Ba công việc thường bị nhầm lẫn

Một ứng dụng bán hàng chuẩn bị phát hành phiên bản mới. Nhóm phát triển cần thêm cột vào bảng đơn hàng, bảo vệ dữ liệu hiện tại trước khi triển khai và tạo sẵn danh mục trạng thái để ứng dụng sử dụng. Ba việc này liên quan đến dữ liệu nhưng giải quyết ba vấn đề khác nhau:

- **Migration** thay đổi cấu trúc hoặc dữ liệu hiện có theo một phiên bản được kiểm soát. Ví dụ: thêm cột `delivery_note`, chuyển đổi giá trị cũ sang định dạng mới hoặc tạo index.
- **Bản sao lưu (backup)** tạo bản sao có thể dùng để khôi phục cơ sở dữ liệu về một trạng thái đã lưu. Ví dụ: lưu bản backup trước đợt phát hành và giữ WAL để phục hồi đến một thời điểm.
- **Dữ liệu khởi tạo (seed/initial data)** đưa vào hệ thống những dữ liệu cần có để ứng dụng bắt đầu hoạt động. Ví dụ: danh mục trạng thái đơn hàng, loại tiền tệ hoặc cấu hình mặc định.

Ba công việc có thể xuất hiện trong cùng một quy trình phát hành, nhưng không thay thế cho nhau. Backup không tự nâng cấp schema; migration không tạo ra bản sao phục hồi; seed không phải là bản backup của dữ liệu nghiệp vụ.

Bài này thuộc chương **Vòng đời dữ liệu** của **DATABASE_FUNDAMENTALS**. Chương trình xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc chọn, kết nối, vận hành kho dữ liệu. Vì vậy, nội dung đặt migration, backup và seed trong vòng đời thiết kế, triển khai, vận hành và phục hồi dữ liệu.

Sau bài học, người học có thể:

1. Nêu mục tiêu và đầu ra của migration, backup và seed.
2. Phân biệt schema migration, data migration và dữ liệu tham chiếu khởi tạo.
3. Giải thích vì sao migration cần có thứ tự, lịch sử phiên bản và chiến lược tương thích.
4. Chọn loại backup và mô tả cách kiểm tra khả năng phục hồi.
5. Thiết kế seed có tính lặp lại, ổn định và an toàn.
6. Xây dựng trình tự triển khai có backup, migration, seed và xác minh.
7. Nhận biết các lỗi phổ biến khi rollback, restore hoặc chạy seed trên production.

Các ví dụ lệnh và SQL trong bài sử dụng **PostgreSQL**. Khái niệm áp dụng rộng hơn, nhưng cú pháp, khả năng transactional DDL, công cụ migration và phương thức backup khác nhau giữa các DBMS. Luôn kiểm tra tài liệu của phiên bản đang vận hành.

---

## 2. Bản chất và mục tiêu của từng khái niệm

### 2.1. Migration: đưa cơ sở dữ liệu từ phiên bản này sang phiên bản khác

Migration là một thay đổi được mô tả và quản lý có phiên bản. Nó có thể tác động đến:

- **Schema:** bảng, cột, kiểu dữ liệu, constraint, view, function, index.
- **Dữ liệu hiện có:** đổi định dạng, chuẩn hóa giá trị, tách/gộp cột, chuyển dữ liệu sang bảng mới.
- **Cấu trúc phụ thuộc:** khóa ngoại, trigger, quyền, sequence và các đối tượng liên quan.

Ví dụ, phiên bản đầu của bảng khách hàng chỉ lưu tên đầy đủ:

```sql
CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

Phiên bản sau muốn lưu tên và họ riêng. Migration có thể thêm cột mới, chuyển đổi dữ liệu cũ, cập nhật ứng dụng rồi mới loại bỏ cột cũ. Đây là một quá trình chuyển đổi có thứ tự, không chỉ là một câu `ALTER TABLE`.

### 2.2. Backup: giữ một điểm có thể khôi phục

Backup là bản sao của dữ liệu hoặc cơ sở dữ liệu được tạo theo một phương thức và thời điểm cụ thể. Nó phục vụ các tình huống như:

- Lỗi phần cứng hoặc hỏng storage.
- Xóa nhầm bảng hoặc ghi đè dữ liệu.
- Lỗi ứng dụng làm sai lệch dữ liệu.
- Sự cố bảo mật hoặc mã hóa dữ liệu trái phép.
- Cần khôi phục môi trường để điều tra hoặc kiểm thử.

Một tệp backup chỉ có giá trị vận hành khi tổ chức biết nó thuộc database nào, được tạo lúc nào, cần thêm thành phần nào để restore và đã từng được kiểm tra phục hồi.

### 2.3. Seed: cung cấp dữ liệu ban đầu có chủ đích

Seed là tập dữ liệu được nạp để ứng dụng có các giá trị hoặc cấu hình cần thiết. Ví dụ:

- Các trạng thái đơn hàng: `PENDING`, `PAID`, `CANCELLED`.
- Danh mục quốc gia, loại tiền tệ hoặc đơn vị đo.
- Quyền và vai trò mặc định.
- Các loại thông báo, phương thức giao hàng.
- Cấu hình hệ thống không bí mật.

Seed thường được quản lý cùng mã nguồn hoặc quy trình triển khai để có thể áp dụng cho môi trường mới. Seed không nên chứa mật khẩu production, token, khóa bí mật hoặc dữ liệu cá nhân thật chỉ để tiện dựng môi trường.

### 2.4. So sánh trực tiếp

| Tiêu chí | Migration | Backup | Seed |
| --- | --- | --- | --- |
| Mục tiêu | Chuyển database sang phiên bản mới | Có khả năng khôi phục dữ liệu | Cung cấp dữ liệu khởi tạo cần thiết |
| Đầu vào | Phiên bản schema/data hiện tại và thay đổi mong muốn | Database hoặc tập dữ liệu ở thời điểm backup | Bộ dữ liệu chuẩn đã định nghĩa |
| Đầu ra | Schema/dữ liệu ở trạng thái mới | Bản sao lưu và metadata phục hồi | Các hàng dữ liệu được thêm/cập nhật |
| Khi thực hiện | Khi triển khai thay đổi hoặc chuyển đổi dữ liệu | Theo lịch, trước thay đổi quan trọng hoặc theo chính sách | Khi tạo môi trường, cài đặt hoặc phát hành |
| Tính lặp lại | Phải quản lý thứ tự và trạng thái đã áp dụng | Tạo nhiều bản theo thời điểm/chính sách lưu giữ | Nên có tính idempotent |
| Cách xác minh | Phiên bản migration, schema và dữ liệu sau chuyển đổi | Restore thử, tính toàn vẹn và thời gian phục hồi | Kiểm tra khóa, số lượng và giá trị mong đợi |
| Không thay thế | Không phải backup | Không phải migration hoặc seed | Không phải backup hoặc migration |

Một cách nhớ ngắn gọn:

- Migration trả lời: **database cần thay đổi như thế nào?**
- Backup trả lời: **nếu xảy ra sự cố, khôi phục từ đâu và đến thời điểm nào?**
- Seed trả lời: **một hệ thống mới cần những dữ liệu nền nào để hoạt động?**

---

## 3. Phân loại migration

### 3.1. Schema migration

Schema migration thay đổi định nghĩa cấu trúc. Ví dụ thêm cột:

```sql
ALTER TABLE shop.orders
ADD COLUMN delivery_note TEXT;
```

Các thay đổi khác có thể gồm:

- Tạo hoặc xóa bảng.
- Thêm, sửa hoặc loại bỏ cột.
- Thêm primary key, foreign key, unique hoặc check constraint.
- Tạo index.
- Thay đổi kiểu dữ liệu hoặc default.
- Tạo view, function, trigger.

Không phải mọi thay đổi schema đều có chi phí giống nhau. Thêm một cột nullable có thể nhẹ hơn việc đổi kiểu dữ liệu trên bảng lớn hoặc thêm constraint cần quét toàn bộ hàng. Cần xem hành vi khóa, rewrite bảng và thời gian thực hiện theo DBMS/version cụ thể.

### 3.2. Data migration

Data migration chuyển dữ liệu hiện có sang cách biểu diễn mới trong khi giữ đúng ý nghĩa nghiệp vụ.

Ví dụ, cột `full_name` cũ được thay thế dần bằng `given_name` và `family_name`. Việc tách tên có thể không hoàn toàn xác định vì tên người có nhiều quy tắc; migration cần một chính sách rõ ràng và cách xử lý các trường hợp không phân tích được.

Một ví dụ dễ xác định hơn là chuẩn hóa mã trạng thái:

```sql
UPDATE shop.orders
SET status = 'CANCELLED'
WHERE status = 'CANCELED';
```

Đây là chuyển đổi giá trị dữ liệu. Trước khi chạy, cần biết số hàng bị ảnh hưởng, quy tắc tương đương nghiệp vụ, khả năng ứng dụng cũ còn ghi giá trị cũ và cách xử lý nếu câu lệnh bị gián đoạn.

### 3.3. Migration kết hợp schema và data

Một thay đổi thường gồm nhiều bước. Ví dụ thêm cột `status_code` để thay thế cột text `status`:

1. Thêm cột mới, ban đầu cho phép NULL.
2. Triển khai ứng dụng có thể đọc cột mới và tiếp tục tương thích với cột cũ.
3. Backfill dữ liệu hiện tại sang cột mới.
4. Xác minh các hàng đã chuyển đổi và xử lý hàng chưa hợp lệ.
5. Chuyển ứng dụng sang ghi/đọc cột mới.
6. Sau khi không còn consumer cũ, thêm constraint phù hợp.
7. Ở một lần phát hành sau, loại bỏ cột cũ.

Tách thành nhiều migration nhỏ giúp giảm rủi ro và dễ quan sát. Với bảng lớn, backfill có thể chia thành lô để hạn chế transaction kéo dài, lock lâu, WAL tăng mạnh và áp lực replication.

### 3.4. Versioned migration và lịch sử đã áp dụng

Một công cụ migration thường quản lý các script có phiên bản, chẳng hạn:

```text
V001__create_customers.sql
V002__create_orders.sql
V003__add_delivery_note.sql
V004__normalize_order_status.sql
```

Tên và cú pháp phụ thuộc công cụ. Điểm quan trọng là mỗi migration có định danh ổn định và hệ thống ghi nhận migration nào đã chạy thành công.

Bảng lịch sử migration có thể chứa:

- Version hoặc migration ID.
- Tên migration.
- Thời điểm áp dụng.
- Checksum của nội dung script.
- Phiên bản công cụ hoặc người triển khai (nếu chính sách cho phép).

Ví dụ truy vấn một bảng lịch sử giả định:

```sql
SELECT version, description, installed_on, success
FROM schema_migrations
ORDER BY version;
```

Tên bảng và cột trên chỉ minh họa; công cụ thực tế có schema riêng.

**Không sửa nội dung của migration đã chạy ở môi trường dùng chung** chỉ để làm cho file hiện tại đẹp hơn. Việc thay đổi script cũ có thể làm checksum sai hoặc khiến hai môi trường có lịch sử khác nhau. Khi cần sửa logic, tạo migration mới để sửa tiếp trạng thái database.

### 3.5. Migration tiến và rollback

Migration tiến (*forward migration*) đưa database sang trạng thái mới. Rollback có thể chỉ một trong hai việc:

- **Rollback giao dịch:** hủy các thay đổi chưa commit trong transaction hiện tại.
- **Down migration:** script cố gắng đưa schema/dữ liệu từ trạng thái mới về trạng thái cũ.

Hai khái niệm không giống nhau. Sau khi migration đã commit, lệnh `ROLLBACK` của transaction trước đó không thể tự hoàn tác nó.

Không phải mọi migration đều có thể đảo ngược hoàn toàn. Ví dụ xóa cột hoặc gộp nhiều giá trị có thể làm mất thông tin. Trong trường hợp đó, khôi phục từ backup hoặc viết một migration khắc phục có thể là cách phù hợp hơn.

---

## 4. Thiết kế migration an toàn

### 4.1. Xác định trạng thái trước và sau

Mỗi migration nên trả lời:

- Database hiện tại có schema và dữ liệu ở trạng thái nào?
- Trạng thái mong muốn sau migration là gì?
- Những ứng dụng hoặc job nào đang đọc/ghi các đối tượng bị thay đổi?
- Có constraint hoặc index nào phụ thuộc?
- Thay đổi có làm mất dữ liệu hay không?
- Có cần triển khai ứng dụng theo nhiều bước?
- Cần xác minh bằng truy vấn hoặc chỉ số nào?

Migration không nên chỉ là một câu SQL rời rạc thiếu ngữ cảnh. Ghi rõ mục tiêu, giả định và điều kiện thành công giúp người vận hành hiểu tác động.

### 4.2. Ưu tiên expand-and-contract cho thay đổi không tương thích

Mô hình *expand-and-contract* chia thay đổi lớn thành hai giai đoạn.

**Expand:** thêm cấu trúc mới nhưng vẫn giữ cấu trúc cũ để ứng dụng cũ và mới có thể cùng hoạt động trong giai đoạn chuyển tiếp.

**Migrate:** chuyển dữ liệu và consumer sang cấu trúc mới.

**Contract:** chỉ loại bỏ cấu trúc cũ sau khi xác nhận không còn ứng dụng, báo cáo, job hoặc tích hợp nào phụ thuộc.

Ví dụ đổi tên cột không nên luôn được thực hiện bằng cách drop cột cũ và add cột mới trong một lần deploy. Với hệ thống có nhiều phiên bản ứng dụng chạy đồng thời, thay đổi tức thời có thể khiến instance cũ lỗi ngay sau migration.

### 4.3. Backfill theo lô

Một câu `UPDATE` trên hàng chục triệu bản ghi có thể tạo transaction lớn, giữ row version lâu, tăng WAL và làm chậm replication. Có thể chia backfill theo khóa hoặc khoảng dữ liệu.

Ví dụ minh họa cập nhật một lô theo khóa chính:

```sql
WITH batch AS (
    SELECT order_id
    FROM shop.orders
    WHERE status_code IS NULL
      AND status IN ('PENDING', 'PAID', 'CANCELLED')
    ORDER BY order_id
    LIMIT 1000
)
UPDATE shop.orders AS o
SET status_code = CASE o.status
    WHEN 'PENDING' THEN 'P'
    WHEN 'PAID' THEN 'A'
    WHEN 'CANCELLED' THEN 'C'
    ELSE NULL
END
FROM batch
WHERE o.order_id = batch.order_id;
```

Ứng dụng vận hành cần lặp lại lệnh theo lô cho đến khi không còn hàng cần chuyển đổi, theo dõi tiến độ và kiểm tra trường hợp `ELSE NULL`. Ví dụ chỉ có ý nghĩa nếu cột `status_code` đã được tạo và bảng có các cột tương ứng.

Để tránh vòng lặp xử lý cùng hàng, điều kiện chọn batch phải loại những hàng đã hoàn tất. Nếu quá trình bị dừng, lần chạy tiếp theo có thể tiếp tục từ các hàng còn lại.

### 4.4. Tính idempotent và tính an toàn khi chạy lại

Migration thường được đánh dấu đã áp dụng và không tự chạy lại. Tuy nhiên, một số thao tác vận hành hoặc backfill cần có thể tiếp tục sau khi bị gián đoạn.

Một thao tác idempotent có thể chạy nhiều lần mà vẫn đạt cùng trạng thái mong muốn. Ví dụ:

```sql
UPDATE shop.orders
SET status = 'CANCELLED'
WHERE status = 'CANCELED';
```

Sau lần đầu, nếu không có hàng mới mang giá trị cũ thì lần chạy sau không thay đổi thêm dữ liệu.

Không phải câu lệnh có `IF NOT EXISTS` đều đủ an toàn. Ví dụ `CREATE TABLE IF NOT EXISTS` chỉ tránh lỗi khi tên bảng đã tồn tại; nó không chứng minh bảng hiện tại có đúng cột, kiểu, constraint hay cấu trúc mà migration mong đợi.

### 4.5. Transaction và giới hạn của DDL

PostgreSQL hỗ trợ nhiều loại DDL chạy trong transaction, nhưng không phải mọi lệnh đều được phép trong transaction block. Ví dụ `CREATE INDEX CONCURRENTLY` không được chạy trong transaction block thông thường.

Vì vậy, không nên giả định toàn bộ migration có thể được bao trong một transaction duy nhất. Kiểm tra đặc tính của từng lệnh, công cụ migration và phiên bản DBMS. Nếu migration gồm nhiều bước không nguyên tử, cần có trạng thái tiến độ, quy trình tiếp tục hoặc hướng xử lý khi thất bại giữa chừng.

### 4.6. Lock, thời gian chạy và tác động đến ứng dụng

Trước khi chạy migration trên bảng lớn, đánh giá:

- Loại lock mà lệnh yêu cầu và thời gian giữ lock.
- Có rewrite bảng hoặc quét toàn bảng không.
- Tác động tới truy vấn đang chạy và giao dịch dài.
- WAL phát sinh và độ trễ replication.
- Dung lượng đĩa tạm và dung lượng index mới.
- Thời gian triển khai trong giờ cao điểm hay thấp điểm.
- Khả năng ứng dụng cũ và mới cùng hoạt động.

Chạy thử trên bản sao dữ liệu có kích thước và phân bố gần production sẽ giúp ước lượng tốt hơn. Môi trường nhỏ chỉ xác minh cú pháp và logic cơ bản, không dự đoán chính xác thời gian chạy trên production.

---

## 5. Bản sao lưu: loại, phạm vi và khả năng phục hồi

### 5.1. Logical backup

Logical backup lưu biểu diễn logic của đối tượng và dữ liệu, thường qua các câu lệnh hoặc định dạng dump có thể restore vào database.

Trong PostgreSQL, `pg_dump` tạo logical dump cho một database. Ví dụ custom format:

```bash
pg_dump -Fc -d shopdb -f shopdb_20261215.dump
```

Có thể liệt kê nội dung archive:

```bash
pg_restore --list shopdb_20261215.dump
```

Restore vào database đã được tạo sẵn:

```bash
createdb shopdb_restore_test
pg_restore -d shopdb_restore_test shopdb_20261215.dump
```

Logical backup thuận tiện khi cần khôi phục một database hoặc di chuyển dữ liệu giữa một số phiên bản tương thích. Tuy nhiên, một database dump riêng không nhất thiết bao gồm mọi đối tượng cấp cluster, role hoặc cấu hình bên ngoài database. Cần backup thêm global objects khi yêu cầu phục hồi chúng.

### 5.2. Physical backup

Physical backup sao chép các tệp dữ liệu ở mức vật lý theo phương thức được DBMS hỗ trợ. Với PostgreSQL, có thể tạo base backup bằng `pg_basebackup`:

```bash
pg_basebackup -D /backup/base_20261215 -Fp -Xs -P
```

Physical backup thường phù hợp cho khôi phục toàn cluster và kết hợp với WAL để phục hồi theo thời điểm. Nó gắn chặt hơn với phiên bản, kiến trúc và cơ chế lưu trữ của DBMS; không nên coi tệp physical backup là một logical dump có thể import tùy ý.

### 5.3. Full, incremental và differential

Các thuật ngữ mô tả phạm vi dữ liệu được sao lưu:

- **Full backup:** bản sao đầy đủ theo định nghĩa công cụ.
- **Incremental backup:** lưu phần thay đổi kể từ một backup trước đó, có thể cần chuỗi backup để restore.
- **Differential backup:** lưu thay đổi kể từ một full backup gốc, thường cần full gốc và bản differential gần nhất.

Không phải mọi DBMS hoặc công cụ đều hỗ trợ cùng các loại và cách ghép chuỗi. PostgreSQL truyền thống thường kết hợp base backup với WAL archiving cho PITR; một số giải pháp backup bổ sung có cơ chế incremental riêng.

### 5.4. WAL và Point-in-Time Recovery (PITR)

PostgreSQL ghi các thay đổi vào Write-Ahead Log (WAL). Khi cấu hình archive và lưu trữ WAL đúng cách, có thể khôi phục base backup rồi phát lại WAL đến một thời điểm hoặc transaction mục tiêu.

PITR hữu ích khi cần phục hồi tới ngay trước một thao tác xóa nhầm hoặc lỗi dữ liệu. Tuy nhiên, nó cần:

1. Một base backup hợp lệ.
2. Tất cả WAL cần thiết kể từ base backup đến thời điểm mục tiêu.
3. Cấu hình phục hồi phù hợp.
4. Quy trình thử nghiệm và kiểm tra kết quả sau restore.

Nếu thiếu một đoạn WAL bắt buộc, chuỗi phục hồi có thể không hoàn tất được. Giữ WAL mà không có base backup phù hợp cũng không đủ để khôi phục toàn bộ database.

### 5.5. Backup nhất quán

Backup phải đại diện cho một trạng thái có thể phục hồi nhất quán theo cơ chế của DBMS. Với logical dump, công cụ thường sử dụng snapshot nhất quán theo cách riêng. Với physical backup, phải tuân theo quy trình backup được DBMS hỗ trợ và bảo đảm WAL cần thiết.

Không tự sao chép thư mục data đang được database sử dụng rồi coi đó là một bản backup hợp lệ. Việc sao chép file trực tiếp có thể thu được các trang ở những thời điểm khác nhau và thiếu thông tin cần để phục hồi.

### 5.6. Backup không đồng nghĩa replication

Replication giữ một hoặc nhiều bản sao cập nhật theo thay đổi từ hệ thống chính. Nó phục vụ tính sẵn sàng, phân tải đọc hoặc dự phòng tùy kiến trúc.

Nếu một người dùng xóa nhầm hàng và thao tác được replicate, bản sao replica cũng có thể nhận thao tác xóa. Nếu dữ liệu bị mã hóa trái phép, thay đổi có thể lan sang replica. Do đó:

- Replication không thay thế backup độc lập.
- Backup cần có chính sách lưu giữ và bảo vệ riêng.
- Nên có bản sao tách biệt khỏi môi trường production.
- Restore phải được kiểm tra, không chỉ kiểm tra việc backup job báo thành công.

---

## 6. RPO, RTO và chính sách backup

### 6.1. RPO: chấp nhận mất tối đa bao nhiêu dữ liệu?

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa mà nghiệp vụ có thể chấp nhận, thường diễn đạt bằng khoảng thời gian.

Ví dụ RPO 15 phút nghĩa là trong tình huống sự cố, mục tiêu là khôi phục dữ liệu tới một điểm không cũ hơn quá 15 phút so với thời điểm sự cố, theo kiến trúc và giả định đã xác định.

RPO ảnh hưởng tới:

- Tần suất backup.
- Tần suất archive WAL hoặc log.
- Độ trễ replication nếu có.
- Khả năng lưu trữ log và truyền log sang nơi khác.
- Giám sát khoảng trống trong chuỗi backup.

### 6.2. RTO: cần bao lâu để hệ thống hoạt động lại?

**Recovery Time Objective (RTO)** là thời gian mục tiêu để khôi phục dịch vụ sau sự cố.

RTO bao gồm nhiều bước, không chỉ thời gian chép tệp:

- Chuẩn bị hạ tầng và database server.
- Lấy backup phù hợp.
- Restore dữ liệu và replay log.
- Kiểm tra schema, dữ liệu, quyền và kết nối.
- Chuyển ứng dụng sang database đã phục hồi.
- Xác minh luồng nghiệp vụ trọng yếu.

Một backup rất lớn có thể đáp ứng RPO nhưng không đáp ứng RTO nếu restore mất quá nhiều giờ. Cần diễn tập trên hạ tầng và quy mô thực tế.

### 6.3. Retention và nhiều lớp lưu trữ

Chính sách backup cần xác định:

- Bao lâu tạo full/base backup.
- Lưu WAL/log trong khoảng thời gian nào.
- Giữ bao nhiêu bản hàng ngày, hàng tuần, hàng tháng.
- Bản nào nằm ngoài site hoặc vùng lỗi.
- Bản nào được mã hóa và ai có quyền truy cập.
- Cách kiểm tra checksum, tính toàn vẹn và khả năng đọc.
- Khi nào xóa bản hết hạn và ai phê duyệt.

Không giữ duy nhất bản backup mới nhất. Nếu lỗi hoặc dữ liệu hỏng đã tồn tại trước khi backup mới được tạo, bản mới có thể đã chứa trạng thái hỏng đó.

### 6.4. Bảo vệ bản backup

Backup thường chứa dữ liệu nhạy cảm tương đương database gốc. Cần:

- Mã hóa khi truyền và khi lưu trữ.
- Quản lý khóa mã hóa riêng, có kiểm soát quyền.
- Giới hạn quyền đọc, xóa và thay đổi retention.
- Theo dõi truy cập và hoạt động xóa.
- Giữ bản sao bất biến hoặc chống sửa/xóa nếu chính sách yêu cầu.
- Không commit tệp backup, mật khẩu hoặc credential vào repository.

---

## 7. Seed và dữ liệu khởi tạo

### 7.1. Seed data khác dữ liệu nghiệp vụ phát sinh

Seed thường là dữ liệu có chủ đích và ổn định, được định nghĩa trước để hệ thống hoạt động. Ví dụ:

```sql
CREATE TABLE shop.order_statuses (
    status_code TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE
);
```

Dữ liệu khởi tạo:

```sql
INSERT INTO shop.order_statuses
    (status_code, display_name, is_terminal)
VALUES
    ('PENDING', 'Đang chờ xử lý', FALSE),
    ('PAID', 'Đã thanh toán', FALSE),
    ('CANCELLED', 'Đã hủy', TRUE);
```

Các hàng này là dữ liệu tham chiếu, giúp ứng dụng dùng cùng một tập mã trạng thái. Chúng không đại diện cho những đơn hàng thực tế của khách hàng.

### 7.2. Seed nên idempotent

Một seed có thể được chạy lại trong quá trình dựng môi trường hoặc triển khai. Nếu chạy lại mà tạo ra bản ghi trùng, có thể phát sinh lỗi hoặc dữ liệu không nhất quán.

PostgreSQL hỗ trợ `ON CONFLICT`:

```sql
INSERT INTO shop.order_statuses
    (status_code, display_name, is_terminal)
VALUES
    ('PENDING', 'Đang chờ xử lý', FALSE),
    ('PAID', 'Đã thanh toán', FALSE),
    ('CANCELLED', 'Đã hủy', TRUE)
ON CONFLICT (status_code) DO UPDATE
SET display_name = EXCLUDED.display_name,
    is_terminal = EXCLUDED.is_terminal;
```

Câu lệnh dùng `status_code` làm khóa ổn định. Chạy lại sẽ cập nhật cùng các hàng thay vì tạo bản ghi mới.

Tuy nhiên, chỉ dùng `DO UPDATE` khi seed được quyền quản lý những cột đó. Nếu người vận hành được phép tùy chỉnh tên hiển thị trong production, việc seed ghi đè mỗi lần deploy có thể xóa mất tùy chỉnh hợp lệ. Khi đó có thể dùng `DO NOTHING`, hoặc tách dữ liệu mặc định và dữ liệu cấu hình do người dùng quản lý.

### 7.3. Khóa ổn định và dữ liệu phụ thuộc

Seed nên dùng khóa tự nhiên hoặc mã ổn định khi phù hợp, ví dụ `status_code`, `currency_code`, `role_code`. Tránh dựa vào ID tự tăng được sinh ngẫu nhiên nếu các script khác tham chiếu ID đó ở nhiều môi trường.

Nếu seed có quan hệ cha-con, phải nạp theo thứ tự đảm bảo khóa ngoại:

1. Bảng danh mục cha.
2. Bảng danh mục con tham chiếu cha.
3. Các cấu hình hoặc quan hệ phụ thuộc tiếp theo.

Có thể dùng transaction khi các thao tác hỗ trợ transaction để tránh trạng thái seed mới chỉ được nạp một phần.

### 7.4. Seed, fixture và dữ liệu mẫu

Các thuật ngữ có thể khác nhau giữa framework, nhưng thường có cách dùng:

- **Seed/reference data:** dữ liệu nền cần thiết cho ứng dụng, có thể xuất hiện trong nhiều môi trường.
- **Fixture/test data:** dữ liệu dựng riêng để kiểm thử một tình huống, thường không phải dữ liệu production.
- **Demo/sample data:** dữ liệu minh họa để trình diễn hoặc học tập.

Không nạp fixture có hàng nghìn khách hàng giả, đơn hàng giả hoặc dữ liệu thử nghiệm vào production chỉ vì nó nằm trong cùng thư mục seed. Tách lệnh và cấu hình theo môi trường giúp tránh chạy nhầm.

### 7.5. Dữ liệu khởi tạo nhạy cảm

Không đóng gói mật khẩu mặc định, API token, private key hoặc credential production trong seed script. Nếu hệ thống cần tài khoản quản trị ban đầu, tạo qua quy trình bootstrap có kiểm soát, chẳng hạn:

- Sinh lời mời hoặc mật khẩu dùng một lần qua kênh bảo mật.
- Lấy secret từ secret manager hoặc cơ chế triển khai được phê duyệt.
- Bắt buộc đổi thông tin xác thực ban đầu.
- Ghi audit event và giới hạn quyền.
- Không ghi secret vào log.

---

## 8. Migration, backup và seed phối hợp trong một lần phát hành

### 8.1. Trình tự tham khảo

Một quy trình triển khai có thể gồm:

1. **Rà soát thay đổi:** xác định schema, data, ứng dụng và job bị ảnh hưởng.
2. **Kiểm tra backup:** xác nhận bản backup gần nhất hợp lệ, có đủ WAL nếu cần PITR và có nơi restore.
3. **Diễn tập:** chạy migration và restore thử trên môi trường gần production.
4. **Tạo backup theo kế hoạch phát hành:** nếu mức rủi ro và chính sách yêu cầu.
5. **Chạy migration expand:** thêm cấu trúc mới theo cách tương thích.
6. **Chạy data migration/backfill:** chuyển dữ liệu theo lô, theo dõi tiến độ.
7. **Triển khai ứng dụng:** chuyển dần consumer sang cấu trúc mới.
8. **Chạy seed:** nạp hoặc đồng bộ dữ liệu tham chiếu cần có cho phiên bản mới.
9. **Xác minh:** kiểm tra schema, constraint, số lượng, dữ liệu và luồng nghiệp vụ.
10. **Contract ở lần phát hành phù hợp:** loại bỏ cấu trúc cũ sau khi xác nhận không còn consumer phụ thuộc.

Đây là trình tự tham khảo, không phải thứ tự bắt buộc cho mọi ứng dụng. Ví dụ, một seed cần khóa ngoại vào bảng mới có thể phải chạy sau schema migration nhưng trước khi ứng dụng mới khởi động. Các bước phải được sắp theo dependency thực tế.

### 8.2. Kiểm tra trước và sau migration

Ví dụ thêm cột `delivery_note`:

```sql
ALTER TABLE shop.orders
ADD COLUMN delivery_note TEXT;
```

Trước triển khai, có thể kiểm tra cột đã tồn tại hay chưa bằng catalog phù hợp. Sau migration, kiểm tra định nghĩa:

```sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'shop'
  AND table_name = 'orders'
  AND column_name = 'delivery_note';
```

Nếu migration có backfill, cần kiểm tra số hàng còn thiếu:

```sql
SELECT COUNT(*) AS rows_without_status_code
FROM shop.orders
WHERE status_code IS NULL;
```

Kết quả mong đợi phụ thuộc nghiệp vụ; không phải mọi cột mới đều cần NOT NULL ngay lập tức.

### 8.3. Kiểm tra seed

Với danh mục trạng thái, kiểm tra tập mã:

```sql
SELECT status_code, display_name, is_terminal
FROM shop.order_statuses
ORDER BY status_code;
```

Có thể kiểm tra tính duy nhất bằng primary key và tính đầy đủ bằng truy vấn so sánh với danh sách mã mong đợi. Đừng chỉ dựa vào việc script kết thúc exit code 0; hãy xác nhận nội dung trong database đúng với yêu cầu.

### 8.4. Khi nào cần restore thay vì rollback migration?

Không phải mọi lỗi migration đều yêu cầu restore toàn database.

- Nếu migration chưa commit và còn trong transaction, có thể rollback transaction theo khả năng DBMS.
- Nếu migration đã commit nhưng lỗi nhỏ, một migration khắc phục có thể là phương án an toàn hơn.
- Nếu dữ liệu bị xóa hoặc ghi đè không thể tái tạo, cần đánh giá restore backup hoặc PITR.
- Nếu chỉ một phần dữ liệu bị ảnh hưởng, có thể restore vào môi trường tạm rồi trích xuất phần cần khôi phục, sau khi đánh giá quan hệ và tính nhất quán.
- Nếu schema đã thay đổi và ứng dụng mới ghi dữ liệu theo định dạng mới, restore cả database về trạng thái cũ có thể làm mất các giao dịch hợp lệ phát sinh sau backup. Cần lập kế hoạch đối soát hoặc replay dữ liệu.

Restore là thao tác có phạm vi ảnh hưởng lớn. Thực hiện trên đích đã xác định, giữ bản hiện tại để điều tra khi cần và kiểm tra dữ liệu sau phục hồi trước khi mở lại traffic.

---

## 9. Một ví dụ xuyên suốt: phát hành cột mã trạng thái

Giả sử bảng `shop.orders` đang lưu trạng thái dạng text. Phiên bản ứng dụng mới muốn dùng mã ngắn để chuẩn hóa và giảm phụ thuộc vào chuỗi hiển thị.

Ví dụ giả định bảng hiện tại có các cột `order_id`, `status` và các trường nghiệp vụ khác. Một schema rút gọn để minh họa là:

```sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status TEXT NOT NULL
);
```

### 9.1. Expand: thêm cột mới

```sql
ALTER TABLE shop.orders
ADD COLUMN status_code CHAR(1);
```

Cột ban đầu cho phép NULL để ứng dụng cũ vẫn hoạt động trong thời gian chuyển tiếp.

### 9.2. Seed bảng tham chiếu

```sql
CREATE TABLE shop.order_statuses (
    status_code CHAR(1) PRIMARY KEY,
    status_name TEXT NOT NULL
);

INSERT INTO shop.order_statuses(status_code, status_name)
VALUES
    ('P', 'Đang chờ xử lý'),
    ('A', 'Đã thanh toán'),
    ('C', 'Đã hủy')
ON CONFLICT (status_code) DO UPDATE
SET status_name = EXCLUDED.status_name;
```

Đây là seed cho bảng danh mục. Nó không chuyển đổi các đơn hàng hiện có.

### 9.3. Data migration: chuyển dữ liệu hiện tại

```sql
UPDATE shop.orders
SET status_code = CASE status
    WHEN 'PENDING' THEN 'P'
    WHEN 'PAID' THEN 'A'
    WHEN 'CANCELLED' THEN 'C'
END
WHERE status_code IS NULL;
```

Trên bảng lớn, thực hiện theo lô và đo tác động. Trước khi thêm constraint, kiểm tra các giá trị không được ánh xạ:

```sql
SELECT status, COUNT(*) AS row_count
FROM shop.orders
WHERE status_code IS NULL
GROUP BY status
ORDER BY status;
```

Nếu kết quả có hàng, cần xác định cách xử lý thay vì gán một mã mặc định không đúng nghiệp vụ.

### 9.4. Xác minh tính nhất quán

```sql
SELECT COUNT(*) AS mismatched_rows
FROM shop.orders
WHERE status_code IS DISTINCT FROM
    CASE status
        WHEN 'PENDING' THEN 'P'
        WHEN 'PAID' THEN 'A'
        WHEN 'CANCELLED' THEN 'C'
    END;
```

Nếu ứng dụng đã chuyển hoàn toàn sang mã mới và không còn ghi trạng thái cũ, có thể cân nhắc thêm foreign key:

```sql
ALTER TABLE shop.orders
ADD CONSTRAINT fk_orders_status_code
FOREIGN KEY (status_code)
REFERENCES shop.order_statuses(status_code);
```

Trên production, cần xem các hàng NULL, khóa và chi phí kiểm tra constraint trước khi thực hiện. Không thêm constraint nếu dữ liệu chưa thỏa điều kiện.

### 9.5. Contract: loại bỏ cấu trúc cũ ở bước sau

Chỉ khi ứng dụng, báo cáo, job và tích hợp không còn đọc/ghi `status`, mới lên kế hoạch loại bỏ cột đó. Thao tác contract cần một migration riêng và phải có bằng chứng rằng không còn consumer phụ thuộc.

Ví dụ này cho thấy ba công việc có vai trò khác nhau:

- Thêm cột và constraint là schema migration.
- Chuyển từng hàng từ text sang mã là data migration.
- Nạp danh mục `order_statuses` là seed.
- Tạo bản backup và thử restore trước phát hành là biện pháp phục hồi.

---

## 10. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Coi backup là cách nâng cấp schema | Database restore vẫn ở schema cũ | Dùng migration có phiên bản sau khi xác minh restore |
| Coi migration là backup | Không có bản sao để phục hồi dữ liệu bị mất | Duy trì backup và kiểm tra restore độc lập |
| Chạy seed mỗi lần deploy mà không có khóa ổn định | Bản ghi trùng hoặc ID tham chiếu sai | Dùng unique key và xử lý conflict có chủ đích |
| Seed ghi đè cấu hình production | Mất tùy chỉnh hợp lệ | Phân biệt dữ liệu mặc định và cấu hình do vận hành quản lý |
| Sửa file migration đã chạy | Lịch sử/checksum giữa môi trường không còn nhất quán | Tạo migration mới |
| Đổi tên hoặc xóa cột ngay khi deploy | Instance ứng dụng cũ có thể lỗi | Dùng expand-and-contract |
| Backfill toàn bảng trong một transaction rất lớn | Lock, WAL, bloat và replication lag tăng | Chia lô, đo tiến độ và kiểm soát tải |
| Giả định mọi DDL đều transactional | Script có thể thất bại giữa các bước | Kiểm tra giới hạn từng lệnh và DBMS |
| Tin rollback luôn đảo ngược được data migration | Dữ liệu đã mất có thể không khôi phục được | Lưu giữ dữ liệu cũ hoặc chuẩn bị migration khắc phục/restore |
| Chỉ kiểm tra backup job thành công | Bản backup có thể không restore được | Diễn tập restore định kỳ |
| Chỉ có replica mà không có backup | Lỗi logic có thể lan sang replica | Backup độc lập và lưu giữ theo chính sách |
| Lưu backup duy nhất trên cùng máy production | Sự cố máy hoặc quyền truy cập có thể làm mất cả hai | Lưu bản sao tách biệt và kiểm soát truy cập |
| Restore trực tiếp lên database đang phục vụ | Có thể ghi đè dữ liệu hợp lệ | Restore vào đích cô lập, xác minh rồi chuyển traffic |
| Dùng fixture test trên production | Dữ liệu giả làm nhiễu nghiệp vụ và báo cáo | Tách seed, fixture và sample data theo môi trường |
| Đưa secret vào seed hoặc repository | Rò rỉ credential | Dùng secret manager hoặc bootstrap bảo mật |

---

## 11. Bài tập vận dụng

### Bài 1 — Phân loại thao tác

Phân loại mỗi thao tác là migration, backup hay seed:

1. Thêm cột `phone_verified_at` vào bảng khách hàng.
2. Tạo logical dump trước một lần phát hành.
3. Nạp danh sách mã tiền tệ được hệ thống hỗ trợ.
4. Chuyển `CANCELED` thành `CANCELLED` trong dữ liệu hiện tại.
5. Khôi phục database từ base backup và WAL.

**Gợi ý:** 1 là schema migration; 2 và 5 thuộc quy trình backup/restore; 3 là seed; 4 là data migration.

### Bài 2 — Migration có thể đảo ngược không?

Một migration xóa cột `legacy_code` sau khi đã gộp giá trị của nó vào `new_code`.

**Câu hỏi:** Vì sao down migration có thể không khôi phục được dữ liệu ban đầu? Cần chuẩn bị gì?

**Gợi ý:** Nếu nhiều giá trị cũ đã gộp thành một giá trị mới, thông tin gốc không còn suy ra được. Cần giữ cột/bản sao dữ liệu, backup hoặc thiết kế chuyển đổi nhiều bước.

### Bài 3 — Thiết kế expand-and-contract

Ứng dụng đổi từ `full_name` sang `given_name` và `family_name`.

**Yêu cầu:** Đề xuất thứ tự triển khai để ứng dụng phiên bản cũ và mới có thể cùng chạy.

**Gợi ý:** Thêm cột mới; cập nhật ứng dụng tương thích; backfill; chuyển đọc/ghi; xác minh consumer; loại bỏ cột cũ trong lần phát hành sau.

### Bài 4 — Seed chạy nhiều lần

Viết câu lệnh seed cho ba mã trạng thái và đảm bảo chạy lại không tạo hàng trùng.

**Gợi ý:** Tạo primary key trên `status_code`, sau đó dùng `INSERT ... ON CONFLICT` với chính sách UPDATE hoặc DO NOTHING phù hợp quyền sở hữu dữ liệu.

### Bài 5 — Backup và replica

Một hệ thống có primary và replica đồng bộ. Người vận hành chạy lệnh xóa nhầm dữ liệu trên primary.

**Câu hỏi:** Vì sao replica không nhất thiết giúp khôi phục?

**Gợi ý:** Thao tác xóa hợp lệ về mặt replication có thể được truyền sang replica. Cần backup/PITR độc lập hoặc một bản sao lịch sử không nhận thao tác lỗi.

### Bài 6 — RPO và RTO

Nghiệp vụ yêu cầu mất dữ liệu tối đa 10 phút và dịch vụ hoạt động lại trong 1 giờ.

**Yêu cầu:** Giải thích hai con số này ảnh hưởng thế nào tới backup, WAL, hạ tầng và diễn tập.

**Gợi ý:** RPO ảnh hưởng độ mới của điểm phục hồi; RTO ảnh hưởng tốc độ lấy backup, restore, replay log, xác minh và chuyển traffic. Phải đo qua diễn tập.

### Bài 7 — Backfill bảng lớn

Một bảng có 30 triệu đơn cần chuyển đổi trạng thái.

**Câu hỏi:** Vì sao không nên mặc định chạy một UPDATE duy nhất? Hãy nêu cách chia lô và chỉ số cần theo dõi.

**Gợi ý:** Chia theo khóa chính hoặc khoảng dữ liệu; theo dõi số hàng còn lại, thời gian batch, WAL, lock, replication lag và tải ứng dụng.

### Bài 8 — Quyết định restore hay corrective migration

Một migration đã commit và làm sai tên hiển thị của 20 mã danh mục. Không có dữ liệu nghiệp vụ nào bị mất.

**Câu hỏi:** Có nhất thiết restore toàn database không?

**Gợi ý:** Thường có thể dùng migration khắc phục hoặc cập nhật dữ liệu có kiểm soát. Restore toàn database có thể làm mất các giao dịch hợp lệ sau backup.

### Bài 9 — Seed và cấu hình vận hành

Seed đặt tên hiển thị mặc định cho một loại phí. Bộ phận vận hành đã tùy chỉnh tên này trên production.

**Câu hỏi:** Dùng `ON CONFLICT DO UPDATE` có thể gây vấn đề gì? Hãy đề xuất chính sách.

**Gợi ý:** Seed có thể ghi đè tùy chỉnh. Xác định cột nào do mã nguồn quản lý và cột nào do vận hành quản lý; có thể dùng DO NOTHING hoặc tách bảng/cột.

### Bài 10 — Kiểm tra backup

Một job backup báo thành công mỗi đêm nhưng chưa từng restore thử.

**Yêu cầu:** Lập các bước xác minh tối thiểu.

**Gợi ý:** Kiểm tra artifact và metadata; restore vào môi trường cô lập; kiểm tra schema, dữ liệu, quyền, extension và luồng truy vấn quan trọng; đo thời gian; ghi nhận kết quả.

---

## 12. Bảng kiểm trước khi phát hành và phục hồi

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Migration | Đã xác định schema/data thay đổi và dependency chưa? |
| Migration | Có version, thứ tự chạy và lịch sử áp dụng không? |
| Migration | Có đánh giá lock, rewrite, WAL, replication lag và thời gian không? |
| Migration | Ứng dụng cũ/mới có tương thích trong giai đoạn chuyển tiếp không? |
| Migration | Backfill có chia lô và có thể tiếp tục sau gián đoạn không? |
| Migration | Có truy vấn xác minh và kế hoạch xử lý lỗi không? |
| Backup | Có bản backup hợp lệ và đủ thành phần để restore không? |
| Backup | RPO/RTO và retention đã được xác định chưa? |
| Backup | WAL/log cần thiết có liên tục và được lưu đúng nơi không? |
| Backup | Bản backup được mã hóa, phân quyền và tách khỏi production chưa? |
| Backup | Đã diễn tập restore và đo thời gian phục hồi chưa? |
| Seed | Seed có khóa ổn định và chính sách chạy lại không? |
| Seed | Seed có ghi đè cấu hình production do vận hành quản lý không? |
| Seed | Dữ liệu cha được nạp trước dữ liệu con theo foreign key chưa? |
| Seed | Fixture và sample data có bị tách khỏi production không? |
| Release | Trình tự migration, deploy, seed và kiểm tra có đúng dependency không? |
| Recovery | Nếu phải restore, database đích có cô lập và có kế hoạch chuyển traffic không? |
| Recovery | Có đối soát giao dịch phát sinh sau điểm backup không? |

## 13. Ghi nhớ

- **Migration** quản lý thay đổi schema và dữ liệu theo phiên bản. Nó cần thứ tự, lịch sử, kiểm tra tương thích và kế hoạch xử lý khi thất bại.
- **Backup** tạo điểm phục hồi. Một bản backup chỉ đáng tin khi có đủ thành phần, được bảo vệ và đã được restore thử.
- **Seed** cung cấp dữ liệu nền có chủ đích. Seed nên có khóa ổn định, chạy lại an toàn và không ghi đè cấu hình do người vận hành sở hữu.
- Schema migration, data migration và seed có thể phối hợp trong cùng một lần phát hành, nhưng mỗi loại có trách nhiệm riêng.
- Replica hỗ trợ tính sẵn sàng, không thay thế backup độc lập.
- RPO mô tả mức mất dữ liệu chấp nhận được; RTO mô tả thời gian mục tiêu để khôi phục dịch vụ.
- Với thay đổi không tương thích, expand-and-contract giúp ứng dụng nhiều phiên bản cùng hoạt động trong giai đoạn chuyển tiếp.
- Backup, migration và seed phải được xác minh bằng kết quả thực tế: schema, dữ liệu, constraint, khả năng restore và luồng nghiệp vụ.

Quản lý tốt migration, backup và seed giúp dữ liệu được thay đổi có kiểm soát, có thể phục hồi khi sự cố và sẵn sàng cho ứng dụng ở từng môi trường. Đây là phần thiết yếu của vòng đời dữ liệu và vận hành cơ sở dữ liệu trong **DATABASE_FUNDAMENTALS**.

