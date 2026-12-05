# Đọc execution plan và thiết kế chỉ mục theo truy vấn thực tế

Một truy vấn repository chậm không tự được sửa bằng cách thêm index vào mọi cột xuất hiện trong tên method. Database tối ưu câu SQL thực sự nhận được, dựa trên tham số, phân bố dữ liệu, thống kê và các index hiện có.

Execution plan giúp trả lời: database đọc dữ liệu bằng cách nào, ước lượng có gần thực tế không, công việc lớn nằm ở đâu và một index mới có thay đổi công việc đó hay không.

Bài học dùng PostgreSQL 17 để minh họa cú pháp và cơ chế cụ thể. Nguyên tắc áp dụng cho tầng persistence Spring Data JPA, nhưng tên node và công cụ phải được điều chỉnh khi dùng hệ quản trị khác.

## 1. Bắt đầu từ SQL mà ứng dụng thực sự chạy

Với Spring Data JPA, đầu vào phân tích không chỉ là:

```java
findByTenantIdAndStatusAndCategory(...);
```

Cần biết:

- SQL Hibernate phát ra.
- Kiểu và giá trị bind parameter.
- Danh sách cột được select.
- Join phát sinh từ query hoặc fetch plan.
- Order by, limit và offset.
- Query count nếu trả Page.
- Các query lazy phát sinh khi mapping hoặc serialize.

Ví dụ một màn hình catalog cần 50 khóa học mới nhất của một đơn vị, đã xuất bản và thuộc category được chọn:

```sql
select c.id, c.title, c.created_at
from courses c
where c.tenant_id = 42
  and c.status = 'PUBLISHED'
  and c.category = 'spring'
order by c.created_at desc, c.id desc
limit 50;
```

Đây là một truy vấn cụ thể có thể thiết kế index. Truy vấn “tìm mọi khóa học”, truy vấn không có category và truy vấn đếm có thể cần đánh giá khác.

Không thay một parameter hiếm gặp bằng một giá trị thuận tiện rồi coi plan đó đại diện cho toàn bộ workload.

## 2. EXPLAIN và EXPLAIN ANALYZE khác nhau

Chỉ xem ước lượng:

```sql
explain
select c.id, c.title, c.created_at
from courses c
where c.tenant_id = 42
  and c.status = 'PUBLISHED'
  and c.category = 'spring'
order by c.created_at desc, c.id desc
limit 50;
```

Xem thực thi cùng thông tin buffer:

```sql
explain (analyze, buffers)
select c.id, c.title, c.created_at
from courses c
where c.tenant_id = 42
  and c.status = 'PUBLISHED'
  and c.category = 'spring'
order by c.created_at desc, c.id desc
limit 50;
```

| Lựa chọn | Thông tin chính |
| --- | --- |
| EXPLAIN | Plan và ước lượng của planner |
| ANALYZE | Chạy query, bổ sung số liệu thực tế |
| BUFFERS | Hoạt động buffer/I/O liên quan |
| FORMAT JSON | Dạng dữ liệu có cấu trúc cho công cụ phân tích |

ANALYZE ở đây **thực sự thực thi câu lệnh**. Điều này đặc biệt quan trọng nếu phân tích UPDATE/DELETE hoặc SELECT có tác động phụ. Ví dụ xuyên suốt bài là SELECT đọc thông thường; với thao tác ghi, phải chọn môi trường và cách kiểm soát giao dịch thích hợp.

Execution time tại database không phải toàn bộ thời gian endpoint: chờ connection, truyền dữ liệu, dựng entity, mapping và serialize còn nằm ở các phần khác. [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/17/sql-explain.html).

## 3. Đọc cây plan theo luồng dữ liệu

Một cấu trúc có thể gặp trước khi có index phù hợp:

```text
Limit
  -> Sort
       Sort Key: created_at DESC, id DESC
       -> Seq Scan on courses
            Filter: tenant/status/category
```

Đây là **sơ đồ rút gọn minh họa**, không phải kết quả benchmark đã chạy.

Cách đọc:

1. Scan tạo các hàng phù hợp.
2. Sort nhận các hàng đó để xác định thứ tự.
3. Limit chỉ lấy số phần tử yêu cầu.

Limit 50 không có nghĩa scan chỉ đọc 50 hàng. Nếu phải lọc rồi sort một tập lớn trước, database vẫn có thể làm nhiều công việc để biết 50 hàng nào đứng đầu.

Khi có index phục vụ đúng thứ tự, một cấu trúc khác có thể là:

```text
Limit
  -> Index Scan using idx_courses_catalog
       Index Cond: tenant/status/category
```

Cấu trúc này có cơ hội lấy trực tiếp các hàng đầu tiên theo thứ tự index. Nhưng phải xem plan thực tế, số hàng và buffer để biết có đạt được lợi ích đó không.

Không cộng thời gian/cost của tất cả node như các khoản độc lập: node cha thường đã bao công việc của node con. Với parallel plan hoặc node chạy nhiều lần, cách quy đổi còn cần xem worker và loops.

## 4. Những trường số liệu cần đọc trước

Một node PostgreSQL thường có phần ước lượng và phần thực tế.

| Trường | Cách hiểu |
| --- | --- |
| `cost=startup..total` | Chi phí ước lượng theo đơn vị của planner |
| `rows` trong phần cost | Số hàng đầu ra ước lượng của node |
| `width` | Độ rộng hàng ước lượng |
| `actual time` | Thời gian thực tế tại node, đơn vị ms |
| `actual rows` | Hàng thực tế đầu ra |
| `loops` | Số lần node được thực hiện |
| `Rows Removed by Filter` | Hàng bị loại sau bước lọc |
| `Buffers` | Thông tin truy cập buffer theo loại |

Cost không phải milliseconds. Đừng so `cost=1000` với actual time 10 ms rồi kết luận planner “sai 100 lần”.

Với node chạy nhiều lần, actual rows/time thường được trình bày theo trung bình mỗi lần. Ví dụ một inner scan trả trung bình 3 hàng với loops 10.000 có thể tạo tổng lượng đầu ra khoảng 30.000 hàng, chứ không chỉ 3.

Sự chênh lệch giữa estimated rows và actual rows cần được xem trong ngữ cảnh: một node dưới Limit có thể bị dừng sớm, nên không phải mọi chênh lệch đều là lỗi ước lượng. [PostgreSQL: Using EXPLAIN](https://www.postgresql.org/docs/17/using-explain.html).

## 5. Nhận diện các node thường gặp

| Node | Ý nghĩa khái quát | Điều cần hỏi |
| --- | --- | --- |
| Seq Scan | Đọc bảng theo cách tuần tự | Đang cần phần lớn bảng hay lọc rất ít hàng? |
| Index Scan | Dùng index rồi đọc hàng bảng | Có nhiều lần truy cập heap không? |
| Index Only Scan | Có thể lấy dữ liệu từ index | Heap Fetches còn nhiều không? |
| Bitmap Index/Heap Scan | Tập hợp vị trí rồi đọc heap | Lọc được bao nhiêu và còn cần sort không? |
| Sort | Sắp xếp đầu vào | Đầu vào lớn thế nào, có spill ra disk không? |
| Nested Loop | Với mỗi hàng ngoài, chạy phía trong | Inner node chạy bao nhiêu lần? |
| Hash Join | Xây/probe bảng băm | Bộ nhớ, số batch và lượng dữ liệu ra sao? |
| Merge Join | Ghép theo thứ tự phù hợp | Cần sort hai phía hay có index hỗ trợ? |

Không có một loại join luôn tốt nhất. Nested Loop có thể rất hiệu quả khi tập ngoài nhỏ và lookup phía trong rẻ. Cùng node đó có thể tốn kém nếu tập ngoài lớn hơn ước lượng nhiều lần.

Seq Scan cũng có thể là lựa chọn hợp lý trên bảng nhỏ hoặc query cần đọc phần lớn hàng. Mục tiêu là giảm công việc phù hợp với query, không phải buộc mọi plan có chữ Index.

## 6. Một schema thực hành đủ để phân tích

Trong một database test mới:

```sql
create table courses (
    id bigint generated by default as identity primary key,
    tenant_id bigint not null,
    status varchar(20) not null,
    category varchar(50) not null,
    title varchar(200) not null,
    created_at timestamptz not null,
    description text
);
```

Có thể tạo dữ liệu mẫu PostgreSQL:

```sql
insert into courses (
    tenant_id,
    status,
    category,
    title,
    created_at,
    description
)
select
    1 + ((g - 1) % 100),
    case
        when (((g - 1) / 100) % 10) < 8
            then 'PUBLISHED'
        else 'DRAFT'
    end,
    case (((g - 1) / 1000) % 3)
        when 0 then 'spring'
        when 1 then 'java'
        else 'database'
    end,
    'Khóa học ' || g,
    timestamptz '2025-01-01 00:00:00+00'
        + g * interval '1 minute',
    repeat('Nội dung minh họa. ', 10)
from generate_series(1, 200000) as s(g);

analyze courses;
```

Dữ liệu này chỉ phục vụ thực hành, không đại diện đầy đủ cho phân bố sản phẩm. Môi trường thật có thể có tenant lớn vượt trội, category hiếm, khoảng thời gian mới được truy cập nhiều hoặc trạng thái phân bố rất lệch.

Trước khi thêm index mới, kiểm tra index hiện có:

```sql
select indexname, indexdef
from pg_indexes
where schemaname = 'public'
  and tablename = 'courses';
```

Primary key đã có index riêng, nhưng index ID không tự phục vụ tốt mọi tổ hợp tenant/status/category/order.

## 7. Thiết kế composite index từ query cụ thể

Với query catalog ở phần 1, một ứng viên B-tree:

```sql
create index idx_courses_catalog
on courses (
    tenant_id,
    status,
    category,
    created_at desc,
    id desc
);
```

Cách suy luận:

| Phần query | Vai trò trong ứng viên index |
| --- | --- |
| `tenant_id = ...` | Cố định phạm vi tenant |
| `status = ...` | Cố định trạng thái |
| `category = ...` | Cố định category |
| `order by created_at desc, id desc` | Thứ tự trong phần index đã cố định các khóa trước |
| `limit 50` | Cơ hội dừng sớm sau khi có đủ kết quả |

Đây là một ứng viên cho đúng query, không phải index bắt buộc cho mọi ứng dụng có bảng courses.

Trong B-tree nhiều cột, các điều kiện bằng nhau trên những cột đầu có vai trò quan trọng trong thu hẹp phần index phải đọc. Điều kiện range trên cột tiếp theo và những điều kiện phía sau có tác động khác nhau. [PostgreSQL Multicolumn Indexes](https://www.postgresql.org/docs/17/indexes-multicolumn.html).

Không áp dụng máy móc “cột chọn lọc nhất luôn đứng đầu”. Với một query cố định tất cả ba cột đầu bằng equality, còn phải xem các query khác sử dụng prefix nào và yêu cầu order ra sao.

## 8. Vì sao index theo từng cột chưa chắc tương đương?

Ba index riêng trên tenant_id, status và category có thể được planner kết hợp trong một số trường hợp. Nhưng chúng không tự cung cấp thứ tự `created_at, id` như composite index phục vụ query này.

Một plan bitmap có thể lọc tốt rồi vẫn phải sort.

Ngược lại, tạo composite index rất dài cho mọi tổ hợp cũng không hợp lý. Index tốn dung lượng và công việc bảo trì khi ghi; một tập index đơn/composite gọn có thể phục vụ nhiều query hơn.

Hãy so các ứng viên bằng workload và plan, thay vì coi index nhiều cột luôn tốt hơn index một cột hoặc ngược lại.

## 9. Equality, range và ORDER BY phải được xét cùng nhau

Giả sử query có category:

```sql
where tenant_id = 42
  and status = 'PUBLISHED'
  and category = 'spring'
order by created_at desc, id desc
```

Ứng viên ở phần 7 phù hợp về cấu trúc.

Nhưng query khác bỏ category:

```sql
where tenant_id = 42
  and status = 'PUBLISHED'
order by created_at desc, id desc
```

Trong index cũ, category nằm trước created_at. Các hàng vẫn được phân nhóm theo category; không mặc nhiên có một luồng chung đúng thứ tự created_at cho mọi category.

Một ứng viên khác cho query không category có thể là:

```sql
create index idx_courses_tenant_status_latest
on courses (
    tenant_id,
    status,
    created_at desc,
    id desc
);
```

Không tạo cả hai chỉ vì có thể. Cần biết query nào quan trọng, tần suất và chi phí ghi bổ sung.

B-tree có thể quét xuôi hoặc ngược; các hướng ASC/DESC và null ordering cần phù hợp với ORDER BY, đặc biệt khi hướng nhiều cột bị trộn. [Indexes and ORDER BY](https://www.postgresql.org/docs/17/indexes-ordering.html).

## 10. Range và phân trang sâu

Offset sâu:

```sql
select id, title, created_at
from courses
where tenant_id = 42
  and status = 'PUBLISHED'
  and category = 'spring'
order by created_at desc, id desc
offset 10000
limit 50;
```

Ngay cả khi có index hỗ trợ lọc/order, database vẫn có thể phải đi qua nhiều phần tử trước range cần trả.

Nếu use case chỉ cần “đọc tiếp sau phần tử cuối”, keyset là một lựa chọn:

```sql
select id, title, created_at
from courses
where tenant_id = 42
  and status = 'PUBLISHED'
  and category = 'spring'
  and (created_at, id) < (:lastCreatedAt, :lastId)
order by created_at desc, id desc
limit 50;
```

Đây là row-value comparison theo SQL PostgreSQL; không sao chép nguyên cú pháp vào JPQL mà chưa kiểm tra hỗ trợ.

Index theo filter và thứ tự giúp truy vấn tìm range tiếp theo. Nhưng keyset thay đổi hợp đồng điều hướng: không tự cho phép nhảy tới một page number tùy ý.

Nếu dữ liệu thay đổi giữa các request, cần xác định yêu cầu nhất quán của danh sách. Có index không tự tạo snapshot xuyên nhiều transaction.

## 11. Covering index và Index Only Scan

Query chỉ cần id, title và created_at. Index cơ sở đã có các khóa lọc/order nhưng chưa chứa title.

Một ứng viên thay thế có thể là:

```sql
create index idx_courses_catalog_cover
on courses (
    tenant_id,
    status,
    category,
    created_at desc,
    id desc
)
include (title);
```

`title` là payload, không phải khóa dẫn đường hay sắp xếp. INCLUDE có thể tạo cơ hội lấy dữ liệu cần dùng từ index.

Nhưng Index Only Scan không có nghĩa luôn không truy cập heap. PostgreSQL còn cần kiểm tra visibility theo MVCC; visibility map quyết định nhiều trường hợp có tránh được heap fetch hay không. Hãy nhìn `Heap Fetches` trong plan.

Cột include càng rộng, index càng lớn và chi phí ghi càng tăng. Không INCLUDE description dài chỉ để cố tạo covering index cho một SELECT toàn entity. [Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/17/indexes-index-only-scans.html).

Projection/DTO trong Spring Data JPA có thể giúp query chỉ chọn cột cần thiết. Nhưng map entity sang DTO sau khi đã tải entity không làm SQL ban đầu trở nên hẹp hơn.

## 12. Partial index cho một tập dữ liệu quan trọng

Nếu một nhóm query luôn tìm khóa học đã xuất bản, có thể đánh giá:

```sql
create index idx_courses_published_catalog
on courses (
    tenant_id,
    category,
    created_at desc,
    id desc
)
where status = 'PUBLISHED';
```

Status trở thành predicate của index nên không cần giữ như một search key trong ví dụ này.

Partial index có ích khi tập được index và workload làm cho nó thực sự nhỏ/hữu dụng hơn ứng viên toàn bảng. Nếu phần lớn hàng đã PUBLISHED, lợi ích về kích thước có thể ít hơn dự đoán.

Planner phải chứng minh điều kiện query ngụ ý predicate của partial index tại lúc lập plan. Cách diễn đạt predicate và parameterization ảnh hưởng khả năng đó. [PostgreSQL Partial Indexes](https://www.postgresql.org/docs/17/indexes-partial.html).

Không kết luận rằng một query test với literal PUBLISHED chứng minh mọi prepared statement từ ứng dụng sẽ dùng partial index.

## 13. Prepared statement có thể có plan khác query literal

Hibernate thường dùng bind parameter. PostgreSQL có custom plan theo giá trị cụ thể và generic plan có thể tái sử dụng cho nhiều giá trị.

Một prepared statement minh họa:

```sql
prepare catalog_query(bigint, text, text) as
select id, title, created_at
from courses
where tenant_id = $1
  and status = $2
  and category = $3
order by created_at desc, id desc
limit 50;
```

Quan sát bằng:

```sql
explain (analyze, buffers)
execute catalog_query(42, 'PUBLISHED', 'spring');
```

Generic plan không biết một tham số status luôn là PUBLISHED cho mọi lần gọi, nên không thể mặc nhiên dựa vào partial index chỉ dành cho trạng thái đó. Custom plan có thêm thông tin của một lần thực thi cụ thể; hãy xem plan thực tế.

Đây không có nghĩa mọi query có parameter đều không dùng được partial index trong mọi hoàn cảnh. Cần phân biệt phần predicate nào là literal, phần nào là bind và plan nào được dùng.

PostgreSQL mô tả cơ chế lựa chọn generic/custom plan và cách EXPLAIN EXECUTE quan sát nó. [PostgreSQL PREPARE](https://www.postgresql.org/docs/17/sql-prepare.html).

Cũng phải kiểm tra kiểu bind: một kiểu/cast khác có thể làm query không khớp biểu thức index như bạn tưởng.

## 14. Expression index khi query dùng hàm

Nếu query thực tế là:

```sql
select id, title
from courses
where lower(title) = lower(:title);
```

một index B-tree thông thường trên title không tự tương đương với index trên lower(title).

Có thể đánh giá:

```sql
create index idx_courses_lower_title
on courses (lower(title));
```

Expression phải phù hợp với query và semantics của database. Với workload tenant-specific, có thể còn cần xem tổ hợp tenant và biểu thức.

Expression index làm tăng công việc tính toán/bảo trì khi ghi. Nó không phải index miễn phí chỉ vì query ngắn hơn. [Indexes on Expressions](https://www.postgresql.org/docs/17/indexes-expressional.html).

Tương tự, tìm `LIKE '%spring%'` không nên mặc định được giải quyết bởi một B-tree bình thường trên title. Nếu cần tìm nội dung, đánh giá cơ chế tìm kiếm phù hợp thay vì thêm index không khớp toán tử.

## 15. Ước lượng sai: xem thống kê trước khi ép planner

Giả sử một node ước lượng 20 hàng nhưng thực tế trả 10.000 hàng và được dùng làm phía ngoài Nested Loop. Sai lệch đó có thể làm một lựa chọn join vốn tưởng rẻ trở nên đắt.

Các khả năng:

- Dữ liệu vừa được nạp/thay đổi nhiều.
- Giá trị phân bố lệch.
- Một vài tenant có kích thước vượt trội.
- Các cột filter có tương quan.
- Statistics target chưa diễn tả đủ phân bố.
- Parameterized plan không đại diện tốt cho một giá trị đặc biệt.

Có thể cập nhật thống kê:

```sql
analyze courses;
```

Nếu chứng minh các cột có tương quan và ước lượng tổ hợp kém, PostgreSQL có extended statistics:

```sql
create statistics st_courses_filters
    (dependencies, mcv)
on tenant_id, status, category
from courses;

analyze courses;
```

Đây là một ứng viên xử lý vấn đề thống kê đã quan sát, không phải lệnh bắt buộc cho mọi bảng nhiều cột. Extended statistics không tạo index và không thay đổi cấu trúc dữ liệu truy cập. [Statistics Used by the Planner](https://www.postgresql.org/docs/17/planner-stats.html).

Không tắt Seq Scan hoặc ép một plan chỉ để làm kết quả có hình dạng mong muốn. Trước tiên cần hiểu tại sao planner đánh giá phương án đó rẻ hơn.

## 16. Join: index phải phục vụ đường tra cứu thực tế

Ví dụ danh sách đăng ký của một học viên:

```sql
select e.id, e.created_at, c.title
from enrollments e
join courses c on c.id = e.course_id
where e.learner_id = :learnerId
order by e.created_at desc, e.id desc
limit 50;
```

Một câu hỏi hợp lý:

- Có thể lọc/sắp xếp enrollments theo learner_id trước không?
- Mỗi hàng phía ngoài tra cứu courses bằng primary key có rẻ không?
- Số vòng lặp inner scan bằng bao nhiêu?
- Join có nhân số hàng ngoài mong đợi không?

Ứng viên cho phía enrollments có thể là:

```sql
create index idx_enrollments_learner_latest
on enrollments (
    learner_id,
    created_at desc,
    id desc
);
```

Đây là ví dụ riêng, giả định bảng enrollments có các cột tương ứng. Không cần tạo index course_id mới chỉ vì nhìn thấy join: courses.id đã là khóa chính phục vụ phía lookup trong query này. Những query ngược chiều hoặc thao tác khác có thể có nhu cầu khác.

Nếu ORM phát ra nhiều query do N+1, mỗi query có plan tốt vẫn không sửa được số lượt gọi quá lớn. Cần xem cả fetch plan/projection và số SQL trên một request.

## 17. Query dữ liệu và query count là hai bài toán

Một Page trong Spring Data có thể cần:

```sql
-- Đọc dữ liệu có order/limit.
select id, title, created_at
from courses
where tenant_id = :tenantId
  and status = :status
  and category = :category
order by created_at desc, id desc
limit :pageSize;
```

và một query tổng:

```sql
select count(*)
from courses
where tenant_id = :tenantId
  and status = :status
  and category = :category;
```

Query đầu có thể dừng sau 50 hàng với index đúng thứ tự. Query count vẫn cần tính toàn bộ tập phù hợp theo cơ chế database.

Đo từng câu riêng. Một màn hình chậm có thể do count chứ không phải query trả content.

Nếu giao diện chỉ cần biết còn dữ liệu, Slice hoặc một thiết kế cursor có thể giảm nhu cầu đếm. Đây là thay đổi hợp đồng sử dụng, không phải một index mới.

Với join, count phải đếm đúng đối tượng nghiệp vụ. Một count nhanh nhưng đếm các hàng join bị nhân lên vẫn là kết quả sai.

## 18. Index có chi phí và cần được quản lý như schema

Mỗi index mới có thể ảnh hưởng:

- Dung lượng.
- INSERT/UPDATE/DELETE.
- WAL và I/O.
- Cache.
- Vacuum và bảo trì.
- Thời gian triển khai migration.

Index rộng hoặc nhiều index chồng lấn có thể cải thiện một truy vấn đọc nhưng làm chậm workload ghi. Vì vậy, trước khi tạo ứng viên mới, hãy xem index hiện có và khả năng tái sử dụng prefix.

Trong PostgreSQL, cách tạo index thông thường và CREATE INDEX CONCURRENTLY có đặc điểm khóa/thực thi khác nhau. Với bảng đang phục vụ ghi, cần chọn phương án migration theo vận hành; không sao chép lệnh thực hành vào mọi môi trường. [PostgreSQL CREATE INDEX](https://www.postgresql.org/docs/17/sql-createindex.html).

`@Index` trong JPA có thể mô tả metadata, nhưng index-specific features như partial predicate, INCLUDE hoặc cách tạo concurrent cần được quản lý bằng schema tooling phù hợp. Không coi việc thêm annotation là bằng chứng index đã tồn tại trên database vận hành.

## 19. Quy trình đo trước và sau

Một phiếu ghi kết quả hữu ích:

| Hạng mục | Nội dung cần ghi |
| --- | --- |
| SQL và tham số | Cùng cấu trúc, giá trị và kiểu dữ liệu |
| Dữ liệu | Số hàng, phân bố, tenant/category điển hình |
| Schema | Index và statistics trước/sau |
| Plan | Scan, join, sort, row estimate, actual rows, loops |
| I/O | Buffers, heap fetches, temp I/O nếu có |
| Database time | Planning/execution theo phạm vi đo |
| Endpoint time | Thời gian người gọi thực sự chờ |
| Chi phí ghi | Tác động lên import/update cùng workload |

Thực hiện nhiều lần với cache/warm-up được ghi nhận. Không so một lần baseline lạnh với một lần sau index đã có cache ấm rồi quy toàn bộ khác biệt cho index.

Cần kiểm tra nhiều nhóm tham số: tenant lớn và nhỏ, giá trị phổ biến và hiếm, page đầu và range sâu. Một plan tốt cho một trường hợp không bảo đảm tốt cho tất cả.

EXPLAIN ANALYZE cũng có overhead quan sát. Dùng nó để hiểu cách thực thi, rồi xác minh độ trễ bằng phép đo ứng dụng phù hợp.

Không sử dụng các số minh họa của tài liệu như một mục tiêu benchmark cố định.

## 20. Dấu hiệu và hướng điều tra

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| Scan nhiều rồi loại gần hết | Filter có thể chưa thành điều kiện index hữu ích |
| Có index nhưng vẫn sort lớn | Index chưa phục vụ đúng thứ tự hoặc thiếu equality prefix |
| Inner scan có loops rất lớn | Nested Loop và cardinality phía ngoài |
| Estimate lệch nhiều | Statistics, tương quan, giá trị bind |
| Index Only Scan vẫn nhiều Heap Fetches | Visibility và tần suất cập nhật bảng |
| Query literal nhanh, ứng dụng chậm | Prepared plan, kiểu bind, SQL khác hoặc công việc ngoài database |
| Query content nhanh nhưng Page chậm | Query count |
| Mỗi SQL nhanh nhưng request có rất nhiều SQL | N+1 hoặc logic gọi repository lặp |
| Thêm index làm ghi chậm | Số index, độ rộng và tần suất cập nhật |
| Seq Scan trên bảng nhỏ | Có thể là lựa chọn hợp lý, đo thay vì ép index |

## 21. Bài thực hành

1. Tạo schema/dữ liệu test và lấy baseline plan của query catalog.
2. Ghi lại scan, sort, estimated/actual rows và buffers.
3. Thử composite index phục vụ tenant/status/category/order.
4. Bỏ category khỏi query và giải thích vì sao index cũ chưa chắc giữ đúng order chung.
5. So sánh ứng viên covering và partial trong các biến thể riêng, kiểm tra Heap Fetches và predicate.
6. Quan sát prepared statement với các bộ tham số khác nhau.
7. Đo query count riêng với query content.
8. Tạo dữ liệu lệch theo tenant, so ước lượng và xem xét statistics.
9. So offset sâu với keyset theo cùng thứ tự.
10. Ghi cả lợi ích đọc và chi phí ghi của index được chọn.

Kết quả cần đạt là khả năng nối một triệu chứng với công việc trong plan, đề xuất một index có lý do từ query và xác minh lại bằng dữ liệu thực tế.
