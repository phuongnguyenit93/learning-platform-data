# Thay đổi lược đồ, thay đổi dữ liệu và tương thích với ứng dụng

Một hệ thống quản lý khóa học đang chạy có thể phục vụ hàng nghìn học viên trong khi đội phát triển vẫn cần thêm tính năng, sửa quy tắc nghiệp vụ và thay đổi cấu trúc dữ liệu. Một thay đổi tưởng như đơn giản — đổi tên cột, thêm trường bắt buộc hoặc chuyển kiểu dữ liệu — có thể làm phiên bản ứng dụng đang chạy lỗi ngay khi nó gửi truy vấn.

**Thay đổi cơ sở dữ liệu phải được phối hợp với vòng đời của ứng dụng.** Trong giai đoạn triển khai, nhiều phiên bản ứng dụng có thể cùng hoạt động: instance mới đã được cập nhật, instance cũ chưa dừng, worker nền vẫn chạy và báo cáo có thể dùng schema riêng. Một thay đổi an toàn cần giữ cho các phiên bản đang được hỗ trợ hiểu được cấu trúc dữ liệu trong suốt quá trình chuyển đổi.

Bài học thuộc chương **Vòng đời dữ liệu** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng PostgreSQL làm ví dụ chính, đồng thời đề cập các khác biệt giữa những DBMS. Trọng tâm là phân biệt thay đổi lược đồ với thay đổi dữ liệu, đánh giá tương thích giữa ứng dụng và schema, rồi triển khai theo các bước có thể kiểm tra và phục hồi.

Sau bài học, bạn có thể:

- Phân biệt schema migration, data migration và thay đổi logic ứng dụng.
- Giải thích tương thích ngược, tương thích xuôi và tương thích hai chiều.
- Lập kế hoạch thay đổi khi phiên bản ứng dụng cũ và mới cùng chạy.
- Áp dụng chiến lược expand-and-contract để triển khai thay đổi không gián đoạn.
- Thêm cột, đổi tên trường, đổi kiểu dữ liệu và thêm ràng buộc theo nhiều giai đoạn.
- Backfill dữ liệu theo lô, có thể chạy lại và theo dõi tiến độ.
- Chọn thời điểm tạo chỉ mục, xác thực constraint và loại bỏ cấu trúc cũ.
- Hiểu tác động của DDL, khóa bảng, transaction và khác biệt giữa DBMS.
- Thiết kế migration có version, kiểm thử, rollback hoặc roll-forward.
- Phối hợp deploy ứng dụng, migration, worker, báo cáo và các consumer khác.

## 1. Ba loại thay đổi cần phân biệt

Một lần phát hành thường gồm nhiều thay đổi khác nhau. Hãy tách chúng ra trước khi lên kế hoạch.

### 1.1. Thay đổi lược đồ (schema migration)

Schema mô tả cấu trúc và các quy tắc của dữ liệu, ví dụ:

- Tạo, sửa hoặc xóa bảng.
- Thêm, đổi tên hoặc xóa cột.
- Thay đổi kiểu dữ liệu.
- Tạo hoặc xóa chỉ mục.
- Thêm khóa chính, khóa ngoại, UNIQUE hoặc CHECK.
- Tạo view, sequence, function, trigger.
- Thay đổi quyền sở hữu hoặc quyền truy cập đối tượng.

Những thay đổi này thường dùng DDL như CREATE, ALTER và DROP.

### 1.2. Thay đổi dữ liệu (data migration)

Data migration biến đổi các hàng đang lưu theo mô hình mới hoặc quy tắc nghiệp vụ mới:

- Điền giá trị cho cột mới.
- Chuẩn hóa mã trạng thái.
- Tách một trường thành nhiều trường.
- Gộp các giá trị trùng lặp.
- Chuyển dữ liệu sang bảng mới.
- Tạo khóa tham chiếu cho dữ liệu lịch sử.
- Loại bỏ dữ liệu không còn hợp lệ theo chính sách.

Những thao tác này thường dùng DML như INSERT, UPDATE và DELETE, hoặc một chương trình migration đọc rồi ghi dữ liệu theo lô.

### 1.3. Thay đổi ứng dụng (application change)

Ứng dụng phải biết cách đọc và ghi theo schema mới:

- Đổi tên thuộc tính trong model/ORM.
- Thay đổi câu SQL.
- Chuyển sang cột hoặc bảng mới.
- Ghi đồng thời vào hai cấu trúc trong thời gian chuyển tiếp.
- Thay đổi cách diễn giải trạng thái hoặc giá trị mặc định.
- Ngừng sử dụng trường cũ.

Schema migration có thể thành công nhưng ứng dụng vẫn lỗi nếu mã nguồn chưa được cập nhật. Ngược lại, ứng dụng mới có thể được triển khai trước khi schema sẵn sàng và gặp lỗi thiếu cột hoặc thiếu quyền.

### Bảng phân biệt

| Loại thay đổi | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Schema | Thêm cột display_name. | Cấu trúc mới có tương thích với mã cũ không? |
| Data | Điền display_name từ full_name. | Dữ liệu hiện có được chuyển đổi đúng và đủ chưa? |
| Application | Chuyển truy vấn sang display_name. | Phiên bản mới có chạy được với schema trong giai đoạn chuyển tiếp không? |

Ba loại thay đổi liên quan chặt chẽ, nhưng không nhất thiết phải triển khai trong cùng một thời điểm hoặc một transaction.

## 2. Tương thích giữa ứng dụng và schema

Hãy gọi schema cũ là S1, schema mới là S2; ứng dụng cũ là A1, ứng dụng mới là A2.

Một đợt rolling deployment có thể tạo ra các cặp kết hợp:

| Ứng dụng | Schema | Đánh giá |
| --- | --- | --- |
| A1 | S1 | Hệ thống trước thay đổi, thường đang hoạt động. |
| A1 | S2 | Cần kiểm tra tương thích ngược: schema mới có còn hỗ trợ mã cũ không? |
| A2 | S1 | Cần kiểm tra tương thích xuôi: mã mới có chạy khi schema chưa mở rộng không? |
| A2 | S2 | Trạng thái đích sau khi triển khai hoàn tất. |

Không phải mọi thay đổi đều cần hỗ trợ cả bốn tổ hợp. Tuy nhiên, trong một đợt triển khai cuốn chiếu, A1 và A2 có thể cùng tồn tại; do đó, tổ hợp A1/S2 và A2/S2 thường cần được bảo đảm. Nếu deploy ứng dụng trước migration, A2/S1 cũng có thể xuất hiện.

### Tương thích ngược (backward compatibility)

Schema mới vẫn hỗ trợ ứng dụng cũ.

Ví dụ: thêm cột nullable mới mà không xóa hoặc đổi tên cột cũ. Ứng dụng cũ tiếp tục đọc/ghi cột cũ; schema mới vẫn giữ cột đó.

### Tương thích xuôi (forward compatibility)

Ứng dụng mới có thể hoạt động với schema cũ hoặc schema chưa hoàn tất thay đổi.

Ví dụ: phiên bản ứng dụng mới tạm thời vẫn đọc cột cũ nếu cột mới chưa được backfill.

### Tương thích hai chiều

Trong giai đoạn chuyển đổi, ứng dụng và schema có thể cần hỗ trợ cả cách biểu diễn cũ lẫn mới. Đây thường là mục tiêu của một migration nhiều bước, không phải trạng thái cuối cùng.

**Không giả định thay đổi schema là nguyên tử với deploy ứng dụng.** Trong hệ thống có nhiều instance, worker, job định kỳ hoặc replica, thời điểm mỗi thành phần chuyển phiên bản có thể khác nhau.

## 3. Thay đổi phá vỡ tương thích và thay đổi có tính bổ sung

Một cách phân loại hữu ích là xem thay đổi có làm mã đang chạy mất khả năng thực hiện thao tác cũ hay không.

| Thay đổi | Mức rủi ro tương thích thường gặp | Lý do |
| --- | --- | --- |
| Thêm cột nullable | Thấp | Truy vấn cũ thường không cần biết cột mới. |
| Thêm bảng mới | Thấp | Đối tượng cũ vẫn còn. |
| Thêm chỉ mục | Thường thấp về logic | Có thể ảnh hưởng I/O, khóa và hiệu năng lúc tạo. |
| Thêm CHECK/FK chưa xác thực | Có thể tương thích | Dữ liệu cũ chưa được kiểm tra; dữ liệu mới vẫn phải tuân thủ. |
| Thêm cột NOT NULL không có giá trị mặc định | Cao | Hàng hiện có và lệnh INSERT cũ có thể không đáp ứng. |
| Đổi tên cột | Cao | SQL cũ tham chiếu tên cũ sẽ lỗi. |
| Xóa cột | Cao | Ứng dụng, báo cáo hoặc job còn dùng cột sẽ lỗi. |
| Đổi kiểu dữ liệu | Trung bình đến cao | Có thể ép kiểu, mất dữ liệu, rewrite bảng hoặc làm driver mapping lỗi. |
| Thu hẹp độ dài/precision | Cao | Dữ liệu hiện tại hoặc dữ liệu mới có thể không vừa. |
| Thêm UNIQUE | Cao nếu có dữ liệu trùng | Migration có thể thất bại hoặc chặn ghi. |
| Thay đổi ý nghĩa mã trạng thái | Cao về ngữ nghĩa | SQL vẫn chạy nhưng ứng dụng có thể hiểu sai dữ liệu. |

Tính tương thích không chỉ là “SQL có chạy hay không”. Ứng dụng còn phải hiểu đúng ý nghĩa của dữ liệu, quy tắc null, đơn vị đo, timezone và trạng thái nghiệp vụ.

## 4. Chiến lược expand-and-contract

**Expand-and-contract** là cách triển khai thay đổi theo hai nhóm giai đoạn:

- **Expand:** mở rộng schema theo hướng bổ sung, giữ cấu trúc cũ để phiên bản đang chạy tiếp tục hoạt động.
- **Contract:** sau khi ứng dụng và dữ liệu đã chuyển sang cấu trúc mới, loại bỏ cấu trúc cũ.

Giữa hai giai đoạn có thể cần backfill, xác minh và chờ một khoảng thời gian để bảo đảm không còn consumer cũ.

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A["Schema S1 + ứng dụng A1"]
    B["Expand: thêm cấu trúc mới, giữ cấu trúc cũ"]
    C["Deploy ứng dụng tương thích cả hai cấu trúc"]
    D["Backfill và xác minh dữ liệu"]
    E["Chuyển đọc sang cấu trúc mới"]
    F["Ngừng ghi và sử dụng cấu trúc cũ"]
    G["Contract: xóa cấu trúc cũ ở lần phát hành sau"]
    H["Schema S2 + ứng dụng mới"]
    A --> B --> C --> D --> E --> F --> G --> H
```

Ưu điểm:

- Có thể triển khai từng bước.
- Giảm nguy cơ ứng dụng cũ gặp schema thiếu cột hoặc thiếu bảng.
- Có thời gian kiểm tra dữ liệu đã chuyển đổi.
- Có thể quay lại phiên bản ứng dụng cũ trong giai đoạn cấu trúc cũ vẫn còn.
- Dễ chia nhỏ công việc DDL và backfill lớn.

Đánh đổi:

- Tạm thời phải duy trì hai cách biểu diễn dữ liệu.
- Mã ứng dụng có thể phức tạp hơn trong thời gian chuyển tiếp.
- Cần theo dõi tiến độ backfill và consumer cũ.
- Phải có tiêu chí rõ ràng trước khi contract.

## 5. Ví dụ xuyên suốt: đổi full_name thành display_name

Giả sử bảng học viên hiện có:

```sql
CREATE TABLE app.students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE
);
```

Ứng dụng A1 đọc và ghi cột full_name. Yêu cầu mới muốn dùng display_name để thể hiện tên hiển thị.

**Không nên đổi tên cột trực tiếp ngay khi A1 còn chạy.** Nếu chạy ALTER TABLE RENAME COLUMN, các câu SQL cũ sẽ tham chiếu tên không tồn tại.

Thay vào đó, chia thành các giai đoạn.

### Giai đoạn 1 — Expand schema

Thêm cột mới nhưng cho phép NULL:

```sql
ALTER TABLE app.students
ADD COLUMN display_name VARCHAR(200);
```

A1 vẫn tiếp tục đọc và ghi full_name. Schema mới có cả hai cột.

### Giai đoạn 2 — Deploy ứng dụng cầu nối

A2 được thiết kế để tương thích với cả hai cột:

- Khi ghi học viên mới, cập nhật cả full_name và display_name trong cùng transaction.
- Trong giai đoạn đầu, vẫn đọc full_name hoặc có fallback nếu display_name chưa có.
- Không xóa hoặc ngừng cập nhật cột cũ ngay.

Nếu A1 và A2 cùng chạy, A1 chỉ ghi full_name. Vì vậy cần có kế hoạch xử lý các bản ghi do A1 cập nhật trong lúc rollout: chờ toàn bộ A1 được drain trước khi backfill, hoặc dùng một cơ chế đồng bộ tạm thời ở database. Không được giả định một lần backfill đã hoàn tất là đủ nếu vẫn còn writer chỉ cập nhật cột cũ.

### Giai đoạn 3 — Backfill

Sau khi các writer cũ đã được drain, hoặc cơ chế đồng bộ đã được triển khai và kiểm thử, sao chép dữ liệu cũ:

```sql
UPDATE app.students
SET display_name = full_name
WHERE display_name IS NULL;
```

Với bảng lớn, không nên chạy một UPDATE duy nhất nếu nó tạo transaction quá dài, nhiều WAL hoặc lock ảnh hưởng workload. Hãy backfill theo lô và có thể tiếp tục sau khi job bị gián đoạn.

### Giai đoạn 4 — Chuyển đọc

Khi dữ liệu đã được backfill và kiểm tra, A3 có thể đọc display_name. Trong thời gian chuyển tiếp, vẫn có thể ghi cả hai cột để phiên bản cũ hoặc báo cáo chưa được chuyển đổi tiếp tục hoạt động.

### Giai đoạn 5 — Contract

Chỉ khi không còn ứng dụng, báo cáo, worker, ETL hoặc consumer nào đọc/ghi full_name, mới xem xét xóa cột cũ trong một migration riêng:

```sql
ALTER TABLE app.students
DROP COLUMN full_name;
```

Đây là thao tác phá vỡ tương thích. Không gộp nó vào cùng lần deploy đầu tiên thêm display_name.

## 6. Rolling deployment và phiên bản ứng dụng chạy đồng thời

Trong rolling deployment, nền tảng lần lượt thay instance cũ bằng instance mới. Trong một khoảng thời gian, cả hai phiên bản có thể cùng nhận request.

Ví dụ:

```text
Thời điểm T1: API-A1, API-A1, API-A1
Thời điểm T2: API-A2, API-A1, API-A1
Thời điểm T3: API-A2, API-A2, API-A1
Thời điểm T4: API-A2, API-A2, API-A2
```

Nếu schema bị đổi tên hoặc xóa cột ngay tại T2, hai instance A1 còn lại có thể lỗi.

Trước khi triển khai, xác định tất cả consumer:

- API server.
- Worker nền và scheduler.
- Job định kỳ.
- Công cụ quản trị.
- Báo cáo và BI.
- ETL/ELT và data pipeline.
- CDC hoặc logical replication consumer.
- Ứng dụng mobile/desktop có thể dùng phiên bản cũ lâu hơn.
- Dịch vụ đối tác hoặc hệ thống tích hợp.

Một bảng chỉ có thể được contract khi **mọi consumer được hỗ trợ** đã chuyển đổi hoặc có cơ chế tương thích.

## 7. Thứ tự deploy an toàn

Một trình tự thường dùng:

1. Triển khai migration expand, bổ sung cột/bảng/chỉ mục tương thích.
2. Kiểm tra schema mới đã sẵn sàng trên database đích.
3. Triển khai phiên bản ứng dụng có thể làm việc với cả cấu trúc cũ và mới.
4. Drain các instance cũ hoặc bật cơ chế đồng bộ cho writer cũ.
5. Chạy backfill và kiểm tra dữ liệu.
6. Chuyển ứng dụng sang đọc cấu trúc mới.
7. Theo dõi lỗi, số liệu và các consumer còn dùng cấu trúc cũ.
8. Ngừng ghi cấu trúc cũ.
9. Chờ qua khoảng thời gian an toàn theo lịch job, cache và consumer.
10. Triển khai migration contract để xóa cấu trúc cũ.

Có trường hợp phải đổi thứ tự, nhưng cần lập ma trận tương thích trước khi làm. Đừng chạy migration phá vỡ tương thích trước khi biết phiên bản ứng dụng nào còn kết nối.

## 8. Thêm cột mới và giá trị mặc định

Thêm cột là thay đổi thường gặp, nhưng cần phân biệt ba tình huống:

- Cột nullable không có default.
- Cột có default.
- Cột NOT NULL.

### 8.1. Thêm cột nullable

```sql
ALTER TABLE app.courses
ADD COLUMN visibility VARCHAR(20);
```

Các câu INSERT cũ không nêu cột mới thường có thể tiếp tục hoạt động vì giá trị mới là NULL. Tuy nhiên, ứng dụng phải chấp nhận NULL khi đọc dữ liệu cũ.

### 8.2. Thêm default

```sql
ALTER TABLE app.courses
ADD COLUMN visibility VARCHAR(20) DEFAULT 'public';
```

Default được áp dụng khi INSERT bỏ qua cột đó; nó không có nghĩa mọi client đều đã biết trường mới.

Trong PostgreSQL từ phiên bản 11, thêm cột với một default không volatile thường có thể tránh rewrite toàn bộ bảng bằng cách lưu giá trị mặc định trong metadata. Default volatile hoặc hành vi ở phiên bản/DBMS khác có thể dẫn tới rewrite hoặc chi phí lớn. Hãy kiểm tra phiên bản và thử trên dữ liệu có kích thước tương tự production.

### 8.3. Thêm cột NOT NULL

Nếu bảng đã có dữ liệu, không thể tùy tiện thêm cột NOT NULL mà không bảo đảm mọi hàng có giá trị hợp lệ.

Một quy trình an toàn thường là:

1. Thêm cột nullable.
2. Cập nhật ứng dụng để ghi giá trị mới.
3. Backfill hàng hiện có.
4. Kiểm tra không còn NULL.
5. Thêm và xác thực constraint.
6. Chuyển cột thành NOT NULL nếu phù hợp.

Ví dụ kiểm tra:

```sql
SELECT count(*) AS missing_visibility
FROM app.courses
WHERE visibility IS NULL;
```

Chỉ chuyển sang NOT NULL sau khi kết quả bằng 0 và mọi writer đang hoạt động đều cung cấp giá trị.

## 9. Backfill dữ liệu theo lô

Backfill là quá trình điền hoặc chuyển đổi dữ liệu đã tồn tại để đáp ứng schema mới.

Với bảng lớn, nên chia thành batch:

- Mỗi batch xử lý một số lượng hàng giới hạn.
- Commit sau mỗi batch.
- Lưu checkpoint hoặc dùng điều kiện xác định hàng chưa xử lý.
- Có thể chạy lại mà không tạo kết quả sai.
- Có giới hạn tốc độ để tránh chiếm hết I/O và CPU.
- Theo dõi số hàng đã xử lý, lỗi và thời gian mỗi batch.

Ví dụ bảng students có khóa chính student_id. Có thể cập nhật từng nhóm ID:

```sql
WITH batch AS (
    SELECT student_id
    FROM app.students
    WHERE display_name IS NULL
      AND full_name IS NOT NULL
    ORDER BY student_id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE app.students AS s
SET display_name = s.full_name
FROM batch
WHERE s.student_id = batch.student_id;
```

Ứng dụng/job chạy câu lệnh này lặp lại theo transaction cho tới khi không còn hàng phù hợp. SKIP LOCKED hữu ích khi nhiều worker cùng xử lý batch, nhưng có thể bỏ qua hàng đang bị khóa; job phải tiếp tục chạy để xử lý những hàng còn lại.

Điều kiện display_name IS NULL làm ví dụ có tính lặp lại, nhưng chỉ phù hợp nếu NULL thực sự có nghĩa là chưa backfill. Nếu NULL là một giá trị nghiệp vụ hợp lệ, cần cột trạng thái migration hoặc checkpoint riêng.

### Vì sao tránh transaction khổng lồ?

Một transaction cập nhật hàng triệu bản ghi có thể:

- Giữ row/table lock lâu hơn cần thiết.
- Tạo nhiều WAL và tăng replication lag.
- Tăng áp lực vacuum do phiên bản hàng cũ.
- Tạo rollback rất tốn thời gian nếu thất bại.
- Gây cạnh tranh với truy vấn ứng dụng.
- Làm transaction ID và snapshot bị giữ lâu.

Batch nhỏ làm giảm phạm vi mỗi transaction và cho phép job tạm dừng/tiếp tục. Kích thước batch phải được đo theo workload, không có một con số đúng cho mọi hệ thống.

## 10. Đồng bộ ghi trong giai đoạn chuyển tiếp

Khi dữ liệu tồn tại ở cả cột cũ và cột mới, cần định nghĩa nguồn sự thật và quy tắc đồng bộ.

Có ba cách thường gặp:

### Cách A — Ứng dụng dual-write

Ứng dụng mới ghi cả hai cột trong cùng transaction:

```sql
UPDATE app.students
SET full_name = $1,
    display_name = $1
WHERE student_id = $2;
```

Ưu điểm: logic hiển thị rõ trong mã ứng dụng. Đánh đổi: mọi writer phải được cập nhật; writer cũ chỉ ghi cột cũ sẽ làm hai cột lệch nhau.

### Cách B — Trigger tạm thời

Trigger ở database có thể đồng bộ giá trị cũ và mới trong lúc nhiều phiên bản ứng dụng cùng tồn tại.

Ưu điểm: writer cũ không cần biết cột mới. Đánh đổi: logic đồng bộ nằm trong database, phải xử lý thứ tự ưu tiên khi cả hai cột cùng được cập nhật, recursion, hiệu năng và quyền thực thi.

Nếu dùng trigger, hãy định nghĩa rõ trường nào là nguồn dữ liệu chuẩn trong mỗi giai đoạn. Trigger không nên tự đoán khi cả hai giá trị đều thay đổi mà không có quy tắc.

### Cách C — Drain writer cũ rồi backfill

Có thể chờ mọi instance chỉ ghi cột cũ dừng hoàn toàn, sau đó mới backfill và chuyển sang dual-write hoặc chỉ ghi cột mới.

Cách này đơn giản hơn nếu hệ thống kiểm soát được toàn bộ writer. Cần tính cả worker nền, cron job và dịch vụ bên ngoài; chỉ kiểm tra API server là chưa đủ.

### Không để hai nguồn sự thật tồn tại vô thời hạn

Dual-write là giải pháp chuyển tiếp. Nếu kéo dài mà không có thời điểm kết thúc, dữ liệu có thể sai lệch, code phức tạp và mọi thay đổi sau này phải duy trì hai cấu trúc.

## 11. Kiểm tra dữ liệu sau backfill

Không chỉ kiểm tra job đã chạy xong. Cần xác minh dữ liệu theo quy tắc nghiệp vụ.

Ví dụ so sánh hai cột:

```sql
SELECT count(*) AS mismatched_rows
FROM app.students
WHERE display_name IS DISTINCT FROM full_name;
```

Trong PostgreSQL, IS DISTINCT FROM so sánh cả trường hợp NULL theo cách xác định. Nếu display_name được phép khác full_name theo quy tắc nghiệp vụ, hãy dùng phép kiểm tra tương ứng thay vì so sánh bằng nhau đơn giản.

Một số kiểm tra khác:

- Số hàng nguồn và đích.
- Số hàng còn NULL.
- Số khóa không ánh xạ được.
- Giá trị bị cắt do giới hạn độ dài.
- Dữ liệu trùng sau khi chuẩn hóa.
- Vi phạm khóa ngoại.
- Tổng tiền, số lượng hoặc checksum theo nhóm.
- Mẫu dữ liệu ở các trường hợp biên.
- Bản ghi được cập nhật trong khi backfill đang chạy.

Có thể lưu kết quả kiểm tra và thời điểm xác minh trong hệ thống theo dõi migration. Không đánh dấu hoàn tất chỉ vì câu lệnh UPDATE trả về số hàng.

## 12. Thêm constraint an toàn khi bảng đã lớn

Ràng buộc mới có thể buộc DBMS kiểm tra hàng triệu hàng và có thể khóa ghi trong thời gian đáng kể.

Trong PostgreSQL, có thể thêm một số CHECK hoặc FOREIGN KEY ở trạng thái NOT VALID rồi xác thực riêng.

Ví dụ:

```sql
ALTER TABLE app.enrollments
ADD CONSTRAINT enrollments_student_fk
FOREIGN KEY (student_id)
REFERENCES app.students(student_id)
NOT VALID;
```

Constraint mới được áp dụng cho thao tác ghi mới, nhưng dữ liệu lịch sử chưa được xác thực tại thời điểm ADD. Sau khi xử lý dữ liệu cũ:

```sql
ALTER TABLE app.enrollments
VALIDATE CONSTRAINT enrollments_student_fk;
```

Cách này tách việc cài đặt constraint khỏi việc quét xác thực toàn bộ dữ liệu. VALIDATE vẫn sử dụng tài nguyên và khóa phù hợp; hãy xem tài liệu phiên bản và đo trên môi trường thử nghiệm.

### CHECK constraint

```sql
ALTER TABLE app.courses
ADD CONSTRAINT courses_capacity_nonnegative
CHECK (capacity >= 0)
NOT VALID;

ALTER TABLE app.courses
VALIDATE CONSTRAINT courses_capacity_nonnegative;
```

Nếu dữ liệu hiện tại vi phạm điều kiện, phải sửa dữ liệu trước khi validation thành công.

### Chuyển sang NOT NULL

Sau khi backfill, kiểm tra NULL và xác thực điều kiện. Có thể thêm CHECK với NOT VALID, xác thực, rồi đổi thuộc tính cột nếu phù hợp:

```sql
ALTER TABLE app.students
ADD CONSTRAINT students_display_name_present
CHECK (display_name IS NOT NULL)
NOT VALID;

ALTER TABLE app.students
VALIDATE CONSTRAINT students_display_name_present;

ALTER TABLE app.students
ALTER COLUMN display_name SET NOT NULL;
```

Ở các phiên bản PostgreSQL hỗ trợ tối ưu tương ứng, constraint CHECK đã xác thực có thể giúp tránh quét lại bảng khi đặt NOT NULL. Dù vậy, thao tác ALTER vẫn cần khóa bảng ở mức phù hợp; hãy kiểm tra đúng phiên bản và lên lịch theo tải.

## 13. Tạo chỉ mục trong khi ứng dụng vẫn hoạt động

Chỉ mục mới có thể giúp truy vấn theo cột mới nhanh hơn, nhưng tạo index trên bảng lớn có thể tiêu thụ I/O, CPU và gây khóa.

PostgreSQL hỗ trợ:

```sql
CREATE INDEX CONCURRENTLY idx_students_display_name
ON app.students (display_name);
```

CREATE INDEX CONCURRENTLY cho phép INSERT, UPDATE và DELETE thông thường tiếp tục trong phần lớn quá trình xây dựng chỉ mục. Tuy nhiên:

- Nó thực hiện nhiều giai đoạn và có thể chờ transaction cũ.
- Vẫn tiêu thụ I/O, CPU và dung lượng.
- Không thể chạy bên trong transaction block thông thường.
- Nếu thất bại, có thể để lại index ở trạng thái invalid; cần kiểm tra catalog và xử lý trước khi thử lại.
- Không có nghĩa là hoàn toàn không khóa hoặc không ảnh hưởng hiệu năng.

Trong migration tool tự động bọc mọi migration bằng transaction, câu CREATE INDEX CONCURRENTLY có thể thất bại. Cần cấu hình migration riêng không transactional theo hướng dẫn của tool.

Sau khi tạo index, kiểm tra trạng thái hợp lệ và kế hoạch truy vấn. Không chỉ dựa vào việc lệnh trả về thành công.

## 14. Đổi tên cột, bảng và kiểu dữ liệu

Đổi tên trực tiếp thường là thay đổi phá vỡ tương thích:

```sql
ALTER TABLE app.students
RENAME COLUMN full_name TO display_name;
```

Sau lệnh này, truy vấn còn dùng full_name sẽ lỗi. Với ứng dụng triển khai cuốn chiếu, nên dùng cột mới, dual-write/backfill, chuyển đọc, rồi xóa cột cũ ở lần phát hành sau.

### Đổi kiểu dữ liệu

Ví dụ muốn đổi mã lớp từ số nguyên sang chuỗi:

```sql
ALTER TABLE app.courses
ALTER COLUMN course_code TYPE VARCHAR(30)
USING course_code::VARCHAR(30);
```

Cần đánh giá:

- Có chuyển đổi được mọi giá trị không?
- Có mất precision hoặc thông tin không?
- Có cần rewrite bảng không?
- Chỉ mục, khóa ngoại, view, function và ORM có bị ảnh hưởng không?
- Driver có mapping kiểu mới giống kỳ vọng không?
- Các truy vấn so sánh/sắp xếp có thay đổi kết quả không?

Với bảng lớn hoặc chuyển đổi không tương thích, có thể dùng cột mới và backfill theo giai đoạn thay vì ALTER TYPE trực tiếp.

### Thu hẹp kiểu dữ liệu

Giảm VARCHAR(200) xuống VARCHAR(50), giảm precision số hoặc đổi timestamp sang kiểu khác có thể thất bại nếu dữ liệu hiện có vượt giới hạn. Trước hết phải thống kê, làm sạch và xác định cách xử lý giá trị vượt ngưỡng.

## 15. Thay đổi enum và mã trạng thái

Một cột status có thể lưu các giá trị như active, completed, cancelled. Thêm trạng thái mới không chỉ là thay đổi kiểu dữ liệu; mọi consumer phải hiểu ý nghĩa mới.

Rủi ro:

- Ứng dụng cũ có thể từ chối giá trị mới.
- Báo cáo có thể bỏ qua trạng thái mới.
- Bộ lọc hoặc switch statement có thể xử lý sai.
- Tác vụ đồng bộ có thể làm mất giá trị chưa biết.
- Enum database có thể có quy tắc thêm/đổi giá trị riêng.

Một cách tương thích hơn là triển khai ứng dụng có khả năng đọc giá trị chưa biết và có nhánh fallback trước khi bắt đầu ghi trạng thái mới. Sau đó mới bật tính năng tạo trạng thái đó bằng feature flag hoặc rollout có kiểm soát.

Với PostgreSQL enum, các thao tác thêm giá trị có quy tắc transaction và khả năng sử dụng giá trị mới phụ thuộc phiên bản. Nếu cần migration linh hoạt, CHECK constraint trên text hoặc bảng tham chiếu trạng thái có thể dễ thay đổi hơn trong một số mô hình.

Không đổi ý nghĩa một mã trạng thái đang tồn tại mà không có data migration và kế hoạch đồng bộ các consumer.

## 16. Xóa cột hoặc bảng: bước contract phải đến sau

DROP COLUMN hoặc DROP TABLE là thay đổi phá vỡ tương thích và có thể làm mất dữ liệu.

Trước khi xóa, cần xác minh:

- Không còn phiên bản ứng dụng cũ truy cập.
- Không còn worker, cron, báo cáo hoặc ETL dùng đối tượng.
- Không còn view, function, trigger hoặc stored procedure phụ thuộc.
- Không còn consumer CDC hoặc hệ thống ngoài đọc trường đó.
- Dữ liệu cần lưu đã được chuyển sang nơi đích.
- Có backup hoặc phương án phục hồi phù hợp.
- Đã qua thời gian quan sát đủ để phát hiện consumer chạy không thường xuyên.

Trong PostgreSQL có thể dùng catalog và truy vấn phụ thuộc để điều tra, nhưng việc tìm phụ thuộc trong DB không thể phát hiện mọi SQL được tạo động trong ứng dụng hoặc công cụ ngoài. Cần kết hợp catalog, search source code, log truy vấn và xác nhận chủ sở hữu consumer.

**Không xóa cột chỉ vì truy vấn chính không còn dùng.** Một báo cáo chạy hàng tháng hoặc một job cũ có thể vẫn phụ thuộc.

## 17. Data migration có thể không đảo ngược

Một migration chỉ thêm cột thường có thể rollback schema dễ hơn. Nhưng một migration biến đổi dữ liệu có thể mất thông tin.

Ví dụ:

- Gộp hai trường thành một có thể làm mất cách phân biệt ban đầu.
- Làm tròn số tiền có thể mất precision.
- Chuẩn hóa chuỗi có thể bỏ dấu hoặc ký tự.
- Xóa bản ghi trùng có thể loại dữ liệu hợp lệ.
- Chuyển timezone sai có thể làm thay đổi thời điểm.
- Mã hóa lại dữ liệu nhưng không giữ khóa có thể không giải mã được.

Trước khi chạy data migration:

1. Xác định dữ liệu nguồn và đích.
2. Lưu quy tắc chuyển đổi và ví dụ trước/sau.
3. Kiểm tra giá trị biên, NULL, duplicate và encoding.
4. Ước lượng số hàng và thời gian.
5. Thử trên bản sao dữ liệu đại diện.
6. Lưu checkpoint và kết quả xác minh.
7. Xác định cách phục hồi nếu job dừng giữa chừng.
8. Đảm bảo dữ liệu cần thiết được backup theo chính sách.

Rollback code không đồng nghĩa rollback dữ liệu. Đôi khi lựa chọn an toàn là **roll-forward** bằng một migration sửa lỗi mới, thay vì cố đảo ngược một biến đổi đã được ứng dụng ghi tiếp.

## 18. Versioning và lịch sử migration

Một hệ thống nên lưu migration nào đã được áp dụng lên database.

Một bảng lịch sử đơn giản có thể gồm:

```sql
CREATE TABLE app.schema_migrations (
    version VARCHAR(100) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    checksum VARCHAR(128)
);
```

Migration runner thường:

- Đọc danh sách migration được đóng gói cùng release.
- So sánh với các version đã áp dụng.
- Chạy migration chưa có trong lịch sử.
- Ghi nhận version sau khi thành công.
- Chặn hoặc cảnh báo khi checksum của migration đã chạy bị thay đổi.
- Dùng lock hoặc cơ chế điều phối để tránh hai runner áp dụng cùng migration đồng thời.

Đây là mô hình khái niệm; các công cụ như Flyway, Liquibase, Alembic, Prisma Migrate hoặc framework khác có cấu trúc bảng và quy tắc riêng.

### Không sửa migration đã chạy ở môi trường dùng chung

Nếu migration đã áp dụng ở staging hoặc production, thay đổi file cũ có thể làm lịch sử không còn khớp checksum hoặc tạo trạng thái khác nhau giữa môi trường.

Thông thường, tạo migration mới để sửa hoặc bổ sung. Giữ lịch sử migration có thể kiểm toán và tái dựng.

## 19. Transaction DDL và khác biệt giữa DBMS

Một số DBMS hỗ trợ nhiều thao tác DDL trong transaction; một số thao tác có ngoại lệ hoặc tự commit.

### PostgreSQL

Nhiều lệnh DDL có thể chạy trong transaction, nhưng có ngoại lệ đáng chú ý như CREATE INDEX CONCURRENTLY không được chạy trong transaction block thông thường. Một số thao tác ALTER TABLE cần khóa mạnh hoặc có thể rewrite bảng.

### MySQL

Hành vi DDL và implicit commit phụ thuộc phiên bản, storage engine và loại thao tác. InnoDB hỗ trợ nhiều dạng online DDL, nhưng mức độ INSTANT/INPLACE/COPY và lock vẫn tùy thay đổi.

### SQL Server

Nhiều thao tác DDL có thể tham gia transaction, nhưng vẫn cần đánh giá schema lock, thời gian giữ khóa và tác động tới workload. Online index operations phụ thuộc edition, phiên bản và loại index.

### Oracle Database

Nhiều câu DDL có implicit commit trước/sau thao tác. Không giả định có thể rollback toàn bộ migration DDL như trong một transaction PostgreSQL.

### SQLite

SQLite hỗ trợ transaction cho nhiều thay đổi schema, nhưng ALTER TABLE có giới hạn phụ thuộc phiên bản. Một số thay đổi cần tạo bảng mới, sao chép dữ liệu, xóa bảng cũ và đổi tên.

| Câu hỏi | Việc cần làm |
| --- | --- |
| DDL có transactional không? | Kiểm tra loại lệnh và phiên bản DBMS. |
| Có implicit commit không? | Xác định ranh giới rollback thực tế. |
| Có rewrite bảng không? | Ước lượng thời gian, dung lượng và I/O. |
| Khóa nào được lấy? | Kiểm tra mức khóa và thời gian chờ. |
| Có online/concurrent mode không? | Xác minh giới hạn và điều kiện sử dụng. |
| Migration tool có tự bọc transaction không? | Cấu hình ngoại lệ cho lệnh không hỗ trợ transaction. |

Không chuyển nguyên migration SQL giữa các DBMS mà không đánh giá lại semantics.

## 20. Khóa và thời gian gián đoạn khi thay đổi schema

DDL có thể cần khóa bảng hoặc metadata. Một lệnh ALTER tưởng như nhanh vẫn có thể phải chờ transaction dài đang truy cập bảng.

Trong PostgreSQL, nhiều dạng ALTER TABLE cần ACCESS EXCLUSIVE; một số thao tác có mức khóa nhẹ hơn. Thời gian giữ khóa có thể ngắn nếu thao tác chỉ đổi metadata, nhưng việc chờ lấy khóa vẫn có thể gây hàng đợi cho truy vấn sau đó.

Thực hành:

- Đặt lock timeout phù hợp cho migration.
- Chạy thay đổi trong thời điểm tải thấp khi cần.
- Không để transaction ứng dụng kéo dài khi migration bắt đầu.
- Chia nhỏ thao tác lớn.
- Dùng concurrent index build khi phù hợp.
- Theo dõi lock wait và hoạt động bảng.
- Có kế hoạch dừng migration nếu vượt ngưỡng thời gian.

Ví dụ PostgreSQL:

```sql
SET lock_timeout = '3s';
SET statement_timeout = '10min';

ALTER TABLE app.students
ADD COLUMN display_name VARCHAR(200);
```

Timeout giúp migration thất bại sớm nếu không lấy được khóa trong giới hạn. Cần chạy lại theo quy trình sau khi xử lý nguyên nhân; không tăng timeout vô hạn để ép lệnh qua.

## 21. Migration runner và điều phối triển khai

Không nên để mọi instance ứng dụng tự chạy DDL lúc khởi động nếu không có cơ chế điều phối rõ ràng.

Các rủi ro:

- Nhiều instance cùng chạy một migration.
- Request bị chậm khi startup.
- Quyền runtime phải rộng hơn cần thiết.
- Một instance deploy lại có thể chạy migration ngoài dự kiến.
- Lỗi migration làm nhiều instance khởi động thất bại.
- Khó phân biệt lỗi ứng dụng với lỗi schema.

Mô hình thường dùng:

1. Pipeline triển khai chạy migration runner riêng.
2. Runner dùng role migration có quyền phù hợp.
3. Runner lấy lock/lease để chỉ một tiến trình thực hiện.
4. Migration hoàn tất và được ghi version.
5. Pipeline xác minh schema.
6. Sau đó mới rollout ứng dụng tương thích.

Trong một số nền tảng, migration có thể chạy trong job triển khai riêng. Dù chọn cách nào, phải bảo đảm chỉ một runner áp dụng một version tại một thời điểm.

## 22. Kiểm thử tương thích trước khi phát hành

Không chỉ kiểm thử phiên bản mới với schema mới. Cần kiểm tra các tổ hợp có thể xuất hiện trong lúc rollout.

Một ma trận kiểm thử:

| Kiểm thử | Mục tiêu |
| --- | --- |
| A1 + S1 | Xác nhận baseline trước thay đổi. |
| A1 + S2 expanded | Đảm bảo schema bổ sung không phá ứng dụng cũ. |
| A2 + S2 expanded trước backfill | Kiểm tra fallback và xử lý dữ liệu chưa chuyển. |
| A2 + dữ liệu đã backfill | Xác minh ứng dụng đọc và ghi cấu trúc mới. |
| Worker cũ + S2 | Đảm bảo job cũ vẫn chạy trong rollout nếu còn được hỗ trợ. |
| A2 + S2 contracted | Xác nhận không còn phụ thuộc cấu trúc cũ. |
| Restore backup + migration | Xác nhận có thể phục hồi và nâng cấp lại. |

Ngoài test chức năng, cần kiểm tra:

- Query plan và chỉ mục.
- Thời gian lock.
- WAL/replication lag.
- Tốc độ backfill.
- Dữ liệu NULL, duplicate và giá trị biên.
- ORM schema cache và prepared statement.
- View, trigger, function và báo cáo.
- Khả năng chạy lại job sau lỗi.

## 23. Theo dõi sau migration

Sau khi migration hoàn tất, tiếp tục quan sát ứng dụng và database.

Chỉ số hữu ích:

- Tỷ lệ lỗi SQL theo mã lỗi.
- Lỗi missing column/table/type.
- Tỷ lệ request thành công.
- Query latency theo percentile.
- Lock wait và deadlock.
- Số hàng chưa backfill.
- Số hàng không khớp giữa cột cũ và mới.
- Số instance hoặc worker còn phiên bản cũ.
- Replication lag và WAL growth.
- Kích thước bảng/chỉ mục.
- Tỷ lệ kết nối và pool wait.
- Số lần job migration retry.

Đặt tiêu chí hoàn tất trước khi bắt đầu: ví dụ không còn hàng cần backfill, không có lỗi truy vấn mới, mọi worker đã dùng phiên bản mới và không còn log truy cập cấu trúc cũ trong khoảng thời gian đủ dài.

## 24. Rollback và roll-forward

Có hai hướng xử lý khi migration hoặc release có lỗi.

### Rollback

Quay lại phiên bản ứng dụng hoặc schema trước đó. Rollback phù hợp khi:

- Thay đổi có thể đảo ngược.
- Cấu trúc cũ vẫn còn.
- Dữ liệu chưa bị biến đổi mất mát.
- Phiên bản cũ vẫn tương thích với schema hiện tại.

Trong expand-and-contract, có thể rollback ứng dụng về A1 khi schema mới vẫn giữ cột cũ.

### Roll-forward

Tạo migration hoặc release mới để sửa trạng thái hiện tại. Phù hợp khi:

- Dữ liệu đã được biến đổi.
- Migration DDL không thể rollback hoàn toàn.
- Một thao tác destructive đã chạy.
- Hệ thống đã nhận dữ liệu mới mà schema cũ không biểu diễn được.

### Quyết định trước khi triển khai

Trước mỗi migration, trả lời:

- Có thể rollback DDL không?
- Có thể đảo ngược data transformation không?
- Ứng dụng cũ có chạy với schema đã mở rộng không?
- Nếu migration dừng giữa chừng, trạng thái nào còn lại?
- Có thể chạy lại an toàn không?
- Khi nào cần roll-forward?
- Backup nào dùng được và mất bao lâu để phục hồi?

Không đặt một lệnh DROP hoặc chuyển đổi mất dữ liệu vào migration mà không có phương án phục hồi được diễn tập.

## 25. Ví dụ kế hoạch phát hành đổi tên cột

Giả sử muốn thay full_name bằng display_name.

| Release / bước | Schema | Ứng dụng | Dữ liệu |
| --- | --- | --- | --- |
| Baseline | Chỉ có full_name | A1 đọc/ghi full_name | Dữ liệu cũ |
| Expand | Thêm display_name nullable | A1 vẫn chạy | Cột mới còn NULL |
| Bridge | Giữ cả hai cột | A2 ghi cả hai, đọc cột cũ hoặc fallback | Writer mới duy trì đồng bộ |
| Drain | Không đổi schema | Dừng toàn bộ A1 và writer cũ | Không còn writer chỉ ghi cột cũ |
| Backfill | Giữ cả hai cột | A2 tiếp tục dual-write | Sao chép full_name sang display_name theo lô |
| Verify | Giữ cả hai cột | A2 có thể đọc display_name ở chế độ kiểm soát | Đối chiếu số hàng và giá trị |
| Switch | Giữ cả hai cột | A3 đọc display_name; có thể vẫn dual-write | Cột mới là nguồn đọc |
| Stop old writes | Giữ cả hai cột | Ngừng ghi full_name sau khi mọi consumer chuyển đổi | Theo dõi sai lệch |
| Contract | Xóa full_name | Phiên bản mới chỉ dùng display_name | Chỉ còn cấu trúc mới |

Kế hoạch này tách thời điểm deploy, chuyển dữ liệu và xóa cấu trúc cũ. Mỗi giai đoạn có thể được kiểm tra độc lập.

## 26. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Đổi tên cột trong lúc app cũ vẫn chạy | Truy vấn cũ lỗi ngay. | Thêm cột mới, chuyển dần rồi xóa cột cũ. |
| Thêm NOT NULL ngay cho bảng có dữ liệu | Migration thất bại hoặc gây scan/lock lớn. | Thêm nullable, backfill, validate rồi đặt NOT NULL. |
| Chỉ cập nhật API, quên worker | Job nền vẫn truy cập cột cũ. | Liệt kê mọi consumer trước contract. |
| Backfill khi writer cũ còn chạy | Dữ liệu mới có thể bị bỏ sót hoặc lệch. | Drain writer cũ hoặc dùng cơ chế đồng bộ đã kiểm thử. |
| Backfill một transaction khổng lồ | WAL lớn, lock lâu, rollback nặng. | Chia batch, checkpoint và giới hạn tốc độ. |
| Không kiểm tra dữ liệu sau backfill | Job chạy xong nhưng dữ liệu sai. | Đối chiếu count, NULL, duplicate và quy tắc nghiệp vụ. |
| Tạo index thường trên bảng lớn lúc cao điểm | Có thể chặn ghi và tăng tải. | Xem xét concurrent/online index build. |
| Nghĩ CONCURRENTLY không có tác động | Vẫn tiêu thụ tài nguyên, có thể chờ và để lại index invalid khi lỗi. | Giám sát, kiểm tra trạng thái và xử lý lỗi. |
| Xóa cột ngay sau khi chuyển API | Báo cáo/ETL cũ có thể hỏng. | Chờ toàn bộ consumer và thời gian quan sát. |
| Sửa migration đã chạy | Lịch sử môi trường lệch nhau. | Tạo migration mới. |
| Tin rollback ứng dụng sẽ đảo dữ liệu | Data transformation có thể không đảo ngược. | Chuẩn bị roll-forward và backup. |
| Chạy DDL qua mọi app instance | Nhiều runner tranh chấp, startup lỗi. | Dùng migration job riêng và lock điều phối. |
| Không tính khác biệt DBMS | Implicit commit, rewrite hoặc lock khác dự kiến. | Đọc tài liệu và thử trên đúng phiên bản. |
| Thay đổi ý nghĩa trạng thái nhưng không chuyển consumer | Dữ liệu hợp lệ về cú pháp nhưng sai nghiệp vụ. | Triển khai reader tương thích trước khi phát sinh giá trị mới. |

## 27. Quy trình lập kế hoạch migration

Trước khi sửa schema hoặc dữ liệu, hãy đi theo các bước:

1. **Mô tả mục tiêu nghiệp vụ:** dữ liệu và ứng dụng cần thay đổi điều gì?
2. **Liệt kê đối tượng bị ảnh hưởng:** bảng, cột, index, constraint, view, function và consumer.
3. **Phân loại thay đổi:** additive hay breaking; DDL hay DML; có mất dữ liệu không?
4. **Lập ma trận tương thích:** phiên bản app nào phải chạy với schema nào?
5. **Chọn chiến lược:** expand-and-contract, direct migration có cửa sổ bảo trì hoặc phương án online khác.
6. **Xác định nguồn sự thật:** trong giai đoạn dual-write, cột/bảng nào là chuẩn?
7. **Thiết kế backfill:** batch, checkpoint, idempotency, retry và giới hạn tải.
8. **Đánh giá khóa và rewrite:** thời gian, I/O, WAL, replica và dung lượng.
9. **Lập thứ tự deploy:** migration, ứng dụng, worker, backfill, chuyển đọc và contract.
10. **Xác định kiểm tra:** dữ liệu, query plan, lỗi, hiệu năng và consumer cũ.
11. **Chuẩn bị rollback/roll-forward:** biết rõ điều kiện và giới hạn.
12. **Theo dõi sau phát hành:** chỉ contract khi đạt tiêu chí hoàn tất.

### Checklist trước production

- [ ] Đã liệt kê API, worker, job, báo cáo và consumer liên quan.
- [ ] Đã phân loại thay đổi tương thích hay phá vỡ.
- [ ] Đã lập ma trận phiên bản ứng dụng/schema.
- [ ] Đã có migration expand giữ cấu trúc cũ.
- [ ] Đã xác định cách đồng bộ ghi trong giai đoạn chuyển tiếp.
- [ ] Backfill chia lô, có thể chạy lại và có checkpoint.
- [ ] Đã kiểm tra NULL, duplicate, FK, CHECK và dữ liệu biên.
- [ ] Đã đánh giá index build, DDL lock, rewrite, WAL và replica lag.
- [ ] Migration runner được điều phối một lần.
- [ ] Đã kiểm thử ứng dụng cũ và mới với schema tương ứng.
- [ ] Có tiêu chí đo để xác nhận mọi consumer đã chuyển đổi.
- [ ] Contract được tách thành bước phát hành riêng.
- [ ] Có backup và phương án rollback/roll-forward được xem xét.
- [ ] Có log, metrics và người chịu trách nhiệm theo dõi sau deploy.

## 28. Bài tập tự kiểm tra

### Bài 1 — Phân biệt schema và data migration

Thêm cột display_name là loại migration nào? Sao chép full_name sang display_name là loại nào?

**Gợi ý:** Thêm cột là schema migration; sao chép giá trị giữa các cột là data migration.

### Bài 2 — Tương thích ngược

Vì sao thêm một cột nullable thường ít rủi ro hơn đổi tên cột ngay lập tức?

**Gợi ý:** Ứng dụng cũ không cần tham chiếu cột mới; tên cột cũ vẫn tồn tại nên truy vấn cũ tiếp tục hoạt động.

### Bài 3 — Rolling deployment

Có ba instance A1 và bạn thay lần lượt bằng A2. Vì sao không nên xóa cột mà A1 đang dùng ngay lúc instance A2 đầu tiên khởi động?

**Gợi ý:** Hai phiên bản cùng tồn tại trong rollout. A1 còn lại sẽ lỗi khi truy cập cột đã xóa.

### Bài 4 — Expand-and-contract

Nêu bốn giai đoạn chính khi thay một cột cũ bằng cột mới mà không dừng ứng dụng.

**Gợi ý:** Expand schema, deploy ứng dụng tương thích, backfill/chuyển đọc và contract xóa cấu trúc cũ sau khi mọi consumer đã chuyển.

### Bài 5 — Backfill idempotent

Vì sao điều kiện chỉ cập nhật hàng có display_name IS NULL có thể giúp job backfill chạy lại?

**Gợi ý:** Hàng đã xử lý thường không bị cập nhật lại. Tuy nhiên, chỉ đúng nếu NULL biểu thị chưa xử lý; nếu NULL là giá trị hợp lệ cần trạng thái riêng.

### Bài 6 — Writer cũ

Backfill đã hoàn tất nhưng một worker cũ vẫn ghi full_name. Rủi ro là gì?

**Gợi ý:** display_name không được cập nhật theo thay đổi mới, làm hai cột lệch nhau. Cần drain worker hoặc có cơ chế đồng bộ tạm thời.

### Bài 7 — NOT NULL

Vì sao thường thêm cột nullable, backfill rồi mới đặt NOT NULL?

**Gợi ý:** Ứng dụng cũ có thể không cung cấp giá trị mới; hàng hiện có cũng chưa có dữ liệu. Chia bước giúp duy trì tương thích và kiểm tra trước khi ép constraint.

### Bài 8 — Concurrent index

CREATE INDEX CONCURRENTLY trong PostgreSQL có thể chạy trong transaction block thông thường không?

**Gợi ý:** Không. Cần migration không transactional theo cơ chế của migration tool; vẫn phải theo dõi tài nguyên và trạng thái index nếu lệnh thất bại.

### Bài 9 — NOT VALID constraint

Mục đích của thêm FOREIGN KEY NOT VALID rồi VALIDATE CONSTRAINT là gì?

**Gợi ý:** Tách việc cài constraint cho ghi mới khỏi việc xác thực dữ liệu lịch sử, giảm một số tác động so với thêm và quét toàn bộ trong cùng bước.

### Bài 10 — Rollback

Một data migration đã chuẩn hóa chuỗi và loại bỏ thông tin gốc. Có thể chắc chắn rollback ứng dụng sẽ phục hồi dữ liệu ban đầu không?

**Gợi ý:** Không. Thay đổi dữ liệu có thể mất thông tin và không đảo ngược. Cần backup hoặc kế hoạch roll-forward.

### Bài 11 — Consumer ngoài API

API đã chuyển sang cột mới nhưng báo cáo tháng vẫn đọc cột cũ. Có thể xóa cột cũ không?

**Gợi ý:** Chưa. Phải chuyển đổi hoặc dừng báo cáo và xác nhận không còn consumer được hỗ trợ nào phụ thuộc cột cũ.

### Bài 12 — DDL transaction

Vì sao không thể giả định mọi migration DDL đều rollback được giống nhau trên PostgreSQL, MySQL và Oracle?

**Gợi ý:** Các DBMS có quy tắc transaction DDL và implicit commit khác nhau; từng lệnh cũng có ngoại lệ riêng.

### Bài 13 — Feature flag

Khi thêm trạng thái mới vào cột status, vì sao nên triển khai khả năng đọc trạng thái mới trước khi bật chức năng ghi nó?

**Gợi ý:** Phiên bản cũ hoặc báo cáo chưa biết giá trị mới có thể lỗi hoặc diễn giải sai. Reader phải tương thích trước khi dữ liệu mới xuất hiện.

### Bài 14 — Contract

Nêu các điều kiện tối thiểu trước khi xóa cột cũ.

**Gợi ý:** Mọi API, worker, báo cáo, ETL và consumer đã chuyển; không còn truy cập cũ trong khoảng quan sát; dữ liệu đã được xác minh và có phương án phục hồi phù hợp.

---

**Ghi nhớ:** Thay đổi schema, thay đổi dữ liệu và thay đổi ứng dụng là ba phần của cùng một vòng đời nhưng cần được triển khai có thứ tự. Khi phiên bản cũ và mới có thể cùng chạy, hãy ưu tiên thay đổi bổ sung, giữ cấu trúc cũ trong giai đoạn chuyển tiếp, backfill theo lô và xác minh dữ liệu trước khi chuyển đọc. Chỉ contract — đổi tên hoặc xóa cấu trúc cũ — sau khi mọi API, worker, báo cáo và consumer đã chuyển đổi. Migration cần có version, kiểm thử trên đúng DBMS, kiểm soát khóa và tài nguyên, cùng phương án rollback hoặc roll-forward được xác định trước.
