# Tách database, schema hoặc tenant cho test chạy đồng thời

Khi nhiều test hoặc CI worker cùng ghi vào một database, chúng có thể đọc hoặc thay đổi dữ liệu của nhau. Một test xóa bản ghi mà test khác đang kiểm tra, hai worker cùng tạo một mã đơn cố định, hoặc migration của một job chạy giữa lúc job khác đang thực thi đều có thể làm kết quả chập chờn. Tăng số worker mà không thiết kế vùng dữ liệu riêng thường làm lỗi kiểu này xuất hiện thường xuyên hơn.

**Cô lập database cho test chạy đồng thời** là việc phân chia nơi lưu trữ và phạm vi dữ liệu để mỗi test, worker hoặc test run chỉ nhìn thấy và thay đổi phần tài nguyên mà nó sở hữu. Có thể cô lập bằng database riêng, schema riêng hoặc tenant riêng. Mỗi cách có mức cách ly, chi phí cấp phát, yêu cầu quyền và độ phức tạp vận hành khác nhau.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, lựa chọn này cần gắn với vòng đời test run: tạo namespace, chạy migration, seed dữ liệu, cấp connection, thực thi song song, thu bằng chứng và cleanup. Mục tiêu là cho phép test chạy đồng thời mà vẫn có trạng thái ban đầu xác định, không tranh chấp dữ liệu và có thể truy vết khi một worker thất bại.

## 1. Vì sao dùng chung database dễ gây lỗi?

Giả sử hai worker cùng chạy test tạo đơn hàng. Cả hai đều dùng tenant `qa`, customer ID `1001` và mã đơn `ORDER-001`. Khi chạy tuần tự, test có thể pass vì mỗi lần dữ liệu được xóa trước khi test tiếp theo bắt đầu. Khi chạy đồng thời, các tình huống sau có thể xảy ra:

- Worker A tạo `ORDER-001`; worker B gặp lỗi unique constraint khi tạo cùng mã.
- Worker A xóa customer để cleanup trong lúc worker B đang kiểm tra customer đó.
- Worker A cập nhật trạng thái đơn sang `CANCELLED`; worker B đang mong đợi `PENDING`.
- Một test seed lại bảng danh mục trong lúc test khác đang đọc.
- Hai job cùng chạy migration hoặc reset schema, khiến transaction của job còn lại thất bại.
- Test retry dùng lại dữ liệu của attempt trước và đọc nhầm trạng thái cũ.

Đây là các dạng **data race** và **state leakage** ở tầng dữ liệu. Chúng có thể biểu hiện thành lỗi assertion, deadlock, timeout, unique violation hoặc test chỉ fail khi chạy song song. Một suite pass khi chạy riêng từng test nhưng fail khi chạy đồng thời thường cần được kiểm tra về ownership và isolation trước khi tăng timeout hoặc thêm retry.

## 2. Ba phạm vi cô lập phổ biến

| Chiến lược | Cách tổ chức | Mức cô lập tương đối | Chi phí vận hành |
|---|---|---|---|
| Database riêng cho mỗi worker/run | Mỗi worker hoặc run có database riêng, gồm schema và dữ liệu riêng | Cao | Cao hơn về cấp phát, migration, connection và dung lượng |
| Schema riêng cho mỗi worker/run | Dùng chung database server/database nhưng mỗi worker có schema riêng | Trung bình đến cao nếu mọi truy vấn được định tuyến đúng schema | Trung bình |
| Tenant riêng cho mỗi worker/run | Dùng chung database/schema; mọi bản ghi nghiệp vụ được phân vùng theo tenant ID | Phụ thuộc việc mọi truy vấn và quyền truy cập đều thực thi tenant isolation | Thấp hơn về cấp phát, nhưng đòi hỏi kiểm soát truy vấn chặt |

Không có một cách tối ưu cho mọi hệ thống. Database riêng phù hợp khi cần kiểm tra migration, database-level setting hoặc tránh ảnh hưởng chéo ở mức cao. Schema riêng thường cân bằng giữa isolation và chi phí. Tenant riêng có thể hiệu quả khi ứng dụng đã thiết kế multi-tenant tốt và mục tiêu test chính là luồng nghiệp vụ theo tenant.

## 3. Chọn phạm vi theo thứ cần cô lập

Trước khi quyết định database, schema hay tenant, hãy xác định tài nguyên nào có thể bị test thay đổi:

- Bảng nghiệp vụ và các quan hệ dữ liệu.
- Sequence, identity counter, unique key và dữ liệu tham chiếu.
- Schema migration, extension, stored procedure, trigger và quyền database.
- Connection, transaction, lock và session setting.
- Tenant configuration, role, account và feature flag.
- Queue, outbox, audit record hoặc dữ liệu được ghi bởi worker bất đồng bộ.

Nếu test cần xác minh việc nâng cấp schema, dùng tenant riêng không đủ vì các tenant vẫn chia sẻ cùng schema và migration. Nếu test chỉ tạo đơn hàng trong một ứng dụng multi-tenant đã thực thi tenant filtering ở mọi truy vấn, tenant riêng có thể đủ. Nếu test sửa global reference data, schema hoặc database riêng thường phù hợp hơn.

## 4. Database riêng cho mỗi worker hoặc test run

Với chiến lược này, mỗi worker hoặc run được cấp một database độc lập. Ví dụ:

```text
ci_run_8421_worker_1
ci_run_8421_worker_2
ci_run_8421_worker_3
```

Mỗi database có thể được tạo từ template/snapshot hoặc được khởi tạo mới, sau đó chạy migration và seed dữ liệu cần thiết. Worker chỉ nhận connection string của database mình sở hữu.

**Ưu điểm**

- Dữ liệu và schema tách biệt rõ ràng.
- Test có thể reset database mà không ảnh hưởng worker khác.
- Phù hợp với migration test, database-level configuration và test cần thay đổi global state.
- Dễ truy vết resource theo run ID và worker ID.

**Đánh đổi**

- Tốn thời gian tạo database, chạy migration và seed.
- Tăng số connection pool, dung lượng và tài nguyên server.
- CI account cần quyền tạo/xóa database hoặc cần một provisioner chuyên trách.
- Số worker bị giới hạn bởi quota, dung lượng và khả năng của database server.

Database riêng không tự động loại bỏ mọi xung đột. Nếu các worker cùng gọi một API ngoài database, ghi vào object storage chung hoặc gửi message vào cùng queue, các tài nguyên đó vẫn cần namespace riêng. Cũng cần bảo đảm connection string không bị cấu hình nhầm sang database dùng chung.

## 5. Ví dụ cấp database riêng

Quy trình cấp phát có thể được điều phối bởi CI hoặc một fixture cấp session:

```text
run_id = 8421
worker_id = 2
database_name = ci_run_8421_worker_2

1. Xác minh tên database thuộc namespace được phép.
2. Tạo database hoặc clone từ template đã được phê duyệt.
3. Chạy migration đúng phiên bản ứng dụng.
4. Seed reference data và fixture nền.
5. Cấp connection string riêng cho worker.
6. Chạy test và thu report.
7. Đóng connection pool.
8. Xóa database nếu owner và run state đã được xác minh.
```

Ví dụ SQL dưới đây minh họa PostgreSQL. Tên database là định danh do pipeline tạo; cần kiểm tra quy tắc đặt tên và quyền của tài khoản CI trước khi sử dụng:

```sql
CREATE DATABASE ci_run_8421_worker_2;
```

Sau khi kết nối vào database mới, chạy migration và seed. Lệnh xóa chỉ được chạy sau khi mọi connection của worker đã đóng và đã xác minh database thuộc run kết thúc:

```sql
DROP DATABASE ci_run_8421_worker_2;
```

Không chạy lệnh xóa với tên được ghép từ input chưa kiểm tra. Không cấp quyền database administration rộng cho test code; nên để provisioner hoặc CI service account quản lý tạo/xóa database, còn test process chỉ nhận quyền cần thiết trên database của nó.

## 6. Schema riêng cho mỗi worker hoặc run

Schema riêng chia namespace bảng và object bên trong một database chung. Ví dụ PostgreSQL:

```sql
CREATE SCHEMA ci_run_8421_worker_2;

CREATE TABLE ci_run_8421_worker_2.orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_ref TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);
```

Worker khác dùng schema khác, chẳng hạn `ci_run_8421_worker_3`. Database server, database và một số cấu hình vẫn dùng chung, nhưng bảng nghiệp vụ và dữ liệu được phân tách theo schema.

**Ưu điểm**

- Cấp phát nhanh và nhẹ hơn database riêng trong nhiều hệ thống.
- Mỗi worker có thể chạy migration trên schema riêng.
- Có thể dùng chung database server, extension và một số dữ liệu nền.
- Cleanup theo schema và owner dễ kiểm soát nếu naming/tagging nhất quán.

**Đánh đổi**

- Mọi connection phải truy cập đúng schema.
- Migration, ORM mapping, sequence và stored procedure phải được cấu hình theo schema.
- Connection pool có thể tái sử dụng connection với session setting còn sót.
- Một số object hoặc extension thuộc phạm vi database, không thuộc schema riêng.
- Test có thể vô tình truy cập schema mặc định nếu search path hoặc mapping sai.

Schema riêng chỉ cách ly hiệu quả khi tất cả câu truy vấn và object được tạo đều thuộc đúng schema. Một câu SQL không định danh schema có thể đọc nhầm bảng trong `public` hoặc schema mặc định nếu cấu hình connection không chính xác.

## 7. Định tuyến connection tới schema đúng

Với PostgreSQL, có thể dùng schema-qualified name hoặc cấu hình `search_path` cho connection. Cách định tuyến phải nhất quán giữa ứng dụng, migration tool, ORM và test fixture.

Ví dụ truy vấn có định danh schema rõ ràng:

```sql
SELECT id, external_ref, status
FROM ci_run_8421_worker_2.orders
WHERE external_ref = 'order-run-8421-worker-2-001';
```

Hoặc thiết lập search path cho connection được cấp riêng cho worker:

```sql
SET search_path TO ci_run_8421_worker_2;
```

Nếu sử dụng connection pool, không được thay đổi session setting rồi trả connection về pool mà không reset. Connection đó có thể được worker khác mượn và tiếp tục truy cập schema trước. Có thể dùng connection pool riêng theo schema, cấu hình schema ở mỗi lần lấy connection và reset trước khi release, hoặc dùng `SET LOCAL` bên trong transaction khi mọi thao tác liên quan nằm trong transaction đó.

Ví dụ `SET LOCAL`:

```sql
BEGIN;
SET LOCAL search_path TO ci_run_8421_worker_2;

SELECT id, status
FROM orders
WHERE external_ref = 'order-run-8421-worker-2-001';

COMMIT;
```

`SET LOCAL` chỉ có hiệu lực trong transaction hiện tại. Không dùng ví dụ này cho thao tác được thực hiện ở connection hoặc transaction khác mà chưa thiết lập schema tương ứng. Cần kiểm tra cách framework quản lý transaction và connection pool trước khi chọn cách định tuyến.

## 8. Tenant riêng cho mỗi worker hoặc test run

Trong hệ thống multi-tenant, mỗi worker có thể dùng một tenant ID riêng nhưng chia sẻ database và schema. Ứng dụng phân vùng bản ghi theo `tenant_id`.

Ví dụ:

```text
ci-8421-worker-1
  tenant_id = qa_8421_1

ci-8421-worker-2
  tenant_id = qa_8421_2
```

Test của worker 2 chỉ tạo và đọc dữ liệu trong tenant `qa_8421_2`. Các tenant có thể dùng chung bảng `orders`, `customers` và `products`.

**Ưu điểm**

- Tạo tenant thường nhanh hơn tạo database hoặc schema.
- Phù hợp với kiến trúc multi-tenant thực tế của ứng dụng.
- Dễ chạy nhiều test song song nếu truy vấn, quyền và dữ liệu được phân vùng đúng.
- Có thể kiểm tra thêm các quy tắc phân quyền giữa tenant.

**Đánh đổi**

- Một truy vấn thiếu tenant predicate có thể đọc hoặc sửa dữ liệu của tenant khác.
- Các bảng global hoặc cấu hình dùng chung vẫn có thể bị tranh chấp.
- Migration và schema được chia sẻ; không thể kiểm tra migration độc lập theo tenant.
- Cần bảo đảm mọi job dùng đúng tenant context, kể cả tác vụ bất đồng bộ và background worker.
- Nếu hệ thống không có tenant isolation thực sự, chỉ thêm cột `tenant_id` vào fixture không tạo ra ranh giới an toàn.

Tenant isolation cần được thực thi ở tầng truy vấn, repository, database row-level security hoặc cơ chế tương đương. Test nên xác minh tenant A không đọc, cập nhật hoặc xóa được dữ liệu tenant B, thay vì chỉ giả định context đã được gắn đúng.

## 9. Bảo đảm tenant context không bị rò rỉ

Tenant context thường được truyền qua request context, security principal, transaction/session hoặc một cơ chế trong ORM. Khi chạy song song, tránh lưu tenant ID trong biến static hoặc mutable singleton có thể bị ghi đè giữa các thread.

Các điểm cần kiểm tra:

- Tenant ID được xác định từ danh tính hoặc context đã xác thực, không tin trực tiếp giá trị tùy ý từ request.
- Repository và query luôn áp dụng tenant scope.
- Background job, event consumer và scheduled task mang theo tenant context cần thiết.
- Connection/session được reset khi trả về pool.
- Cache key chứa tenant ID nếu dữ liệu cache có phạm vi tenant.
- Unique constraint được thiết kế đúng phạm vi: global hay unique trong từng tenant.
- Cleanup chỉ xóa dữ liệu của tenant thuộc run hiện tại.

Nếu database hỗ trợ row-level security, có thể dùng policy để bổ sung lớp bảo vệ. Tuy nhiên, policy chỉ có tác dụng nếu được bật đúng cho bảng, role và session; cần kiểm tra cả quyền owner/bypass policy của test connection. Không dùng row-level security như giả định thay thế cho test xác minh tenant boundary.

## 10. So sánh chi tiết và cách chọn

| Câu hỏi | Database riêng | Schema riêng | Tenant riêng |
|---|---|---|---|
| Cần thay đổi schema/migration độc lập? | Phù hợp nhất | Phù hợp nếu migration tool hỗ trợ schema target | Không phù hợp khi schema dùng chung |
| Cần kiểm tra database-level setting? | Phù hợp | Hạn chế vì database dùng chung | Hạn chế |
| Cần tạo nhanh nhiều worker? | Tốn tài nguyên hơn | Thường cân bằng | Thường nhẹ nhất nếu app hỗ trợ tốt |
| Cần tránh truy vấn chéo? | Ranh giới database rõ | Ranh giới schema, cần định tuyến đúng | Phụ thuộc tenant enforcement ở mọi đường truy cập |
| Cần kiểm tra tenant authorization? | Có thể test, nhưng tenant isolation không được chia sẻ | Có thể test | Phù hợp trực tiếp |
| Cần cleanup? | Drop database | Drop schema | Xóa dữ liệu tenant và tenant metadata |
| Rủi ro cấu hình sai | Connection trỏ nhầm database | Search path/ORM mapping trỏ nhầm schema | Thiếu tenant filter hoặc context bị rò rỉ |

Một cách lựa chọn thực tế:

- Chọn **database riêng** khi test cần isolation mạnh, migration độc lập hoặc thay đổi global database state.
- Chọn **schema riêng** khi muốn cô lập bảng và migration theo worker nhưng vẫn dùng chung database server/database.
- Chọn **tenant riêng** khi ứng dụng đã có multi-tenant enforcement đáng tin cậy và test chủ yếu thay đổi dữ liệu nghiệp vụ.
- Chọn **chạy tuần tự hoặc dùng lock** khi tài nguyên không thể cô lập an toàn và test cần thay đổi một trạng thái toàn cục.

## 11. Kết hợp phạm vi theo loại test

Không nhất thiết mọi test trong suite phải dùng cùng một phạm vi. Ví dụ:

| Loại test | Isolation gợi ý | Lý do |
|---|---|---|
| Unit test dùng repository fake | Không cần database thật | Test tập trung vào logic component. |
| Repository integration test | Database hoặc schema riêng theo worker | Cần xác minh SQL và constraint mà không va chạm dữ liệu. |
| Migration test | Database riêng cho từng scenario/version | Có thể nâng cấp từ schema cũ mà không ảnh hưởng suite khác. |
| API test multi-tenant | Tenant riêng theo worker và kiểm tra cross-tenant access | Xác minh dữ liệu và quyền theo tenant. |
| Test dùng reference data bất biến | Có thể chia sẻ baseline read-only | Tránh seed lặp lại nếu không có test nào được phép sửa. |
| Test sửa global configuration | Database/schema riêng hoặc serialize bằng lock | Global state không được phân vùng theo tenant. |

Một mô hình thường hiệu quả là database/schema riêng theo worker, tenant riêng theo test hoặc scenario và reference data chỉ đọc được seed một lần. Phần dữ liệu có thể thay đổi được tạo theo test để cleanup nhỏ và chính xác.

## 12. Tạo namespace ổn định và duy nhất

Mỗi tài nguyên dữ liệu cần tên có thể truy vết và không trùng giữa các run đồng thời. Một namespace có thể được tạo từ:

```text
<environment>-<pipeline-id>-<job-id>-<worker-id>

Ví dụ:
ci-8421-job-3-worker-2
```

Tên cần tuân thủ giới hạn ký tự và độ dài của database engine. Nếu giới hạn tên ngắn, dùng một phần định danh cùng hash ổn định để tránh va chạm. Không đưa email, tên người dùng hoặc dữ liệu cá nhân vào tên database/schema/tenant.

Các giá trị nên được lưu trong metadata run:

- Run ID, job ID, worker/shard ID và attempt ID.
- Database/schema/tenant được cấp.
- Connection profile hoặc endpoint đã được chọn (không ghi secret).
- Migration version và seed version.
- Thời điểm tạo, TTL, owner và trạng thái cleanup.
- Test report và resource IDs liên quan.

Retry cần có quy tắc rõ. Có thể tái sử dụng cùng namespace nếu trạng thái được reset hoàn toàn và attempt được ghi riêng; hoặc tạo namespace mới cho mỗi attempt để tránh đọc dữ liệu sót. Không để retry âm thầm dùng dữ liệu không biết nguồn gốc.

## 13. Migration khi nhiều worker chạy đồng thời

Migration là một nguồn tranh chấp phổ biến. Nếu nhiều worker cùng chạy migration trên một schema/database dùng chung, chúng có thể cạnh tranh lock, chạy cùng DDL hoặc ghi nhận version migration không nhất quán.

Các chiến lược thường dùng:

- **Database/schema riêng:** mỗi worker chạy migration trên vùng riêng. Đây là lựa chọn phù hợp khi cần test migration song song.
- **Tenant dùng chung schema:** chạy migration một lần trước khi mở test gate; các worker chỉ seed dữ liệu tenant riêng.
- **Shared database baseline:** provisioner tạo database, migrate và seed baseline trước; worker chỉ nhận connection khi trạng thái đã sẵn sàng.
- **Migration test chuyên biệt:** dùng database riêng để dựng schema phiên bản cũ, nâng cấp và kiểm tra dữ liệu sau migration.

Không để từng test method tự chạy migration trên schema dùng chung. Nếu cần kiểm tra migration, tách thành job/test suite có lifecycle riêng và tránh chạy đồng thời với suite đang sử dụng schema đó.

Sau migration, ghi version đã áp dụng và xác minh schema tương thích trước khi test bắt đầu. Nếu migration fail, đánh dấu lỗi setup/migration và giữ log; không tiếp tục chạy test nghiệp vụ trên một schema ở trạng thái nửa hoàn tất.

## 14. Seed dữ liệu và reference data

Seed cần nhất quán với phạm vi cô lập. Database/schema riêng có thể seed toàn bộ baseline; tenant riêng có thể chỉ seed phần dữ liệu thuộc tenant. Dữ liệu tham chiếu dùng chung nên bất biến hoặc có quyền chỉ đọc.

Nguyên tắc:

1. Tách reference data khỏi dữ liệu scenario có thể thay đổi.
2. Gắn phiên bản cho seed dataset và ghi lại trong run metadata.
3. Dùng mã định danh duy nhất theo namespace cho dữ liệu do test tạo.
4. Không phụ thuộc vào dữ liệu còn lại từ run trước.
5. Chạy seed trước khi mở gate thực thi và xác minh số lượng/trạng thái cần thiết.
6. Không để một worker refresh/truncate bảng dùng chung trong khi worker khác đang đọc.

Nếu dữ liệu nền lớn, có thể tạo template/snapshot read-only rồi clone hoặc copy-on-write cho mỗi database/schema. Kiểm tra cách database engine xử lý snapshot và storage quota; không giả định clone là miễn phí hoặc hoàn toàn không chia sẻ tài nguyên vật lý.

## 15. Transaction rollback không thay thế hoàn toàn database isolation

Một số test dùng transaction riêng rồi rollback để dọn dữ liệu sau test. Đây là cách hữu ích nhưng không giải quyết mọi vấn đề của test chạy đồng thời.

Rollback có thể phù hợp khi:

- Test và code được kiểm tra dùng cùng connection/transaction.
- Mọi thao tác ghi đều nằm trong transaction đó.
- Không có background worker hoặc service khác cần nhìn thấy dữ liệu chưa commit.
- Test không cần xác minh hành vi commit hoặc transaction boundary thật.

Rollback không đủ khi:

- Ứng dụng mở connection riêng và commit độc lập.
- Test gọi API qua HTTP tới một service process khác.
- Message/event được publish ra broker hoặc job bất đồng bộ được xử lý ngoài transaction.
- Side effect xảy ra ở cache, object storage, email sink hoặc provider.
- Test cần xác minh isolation level, locking, commit hoặc migration thật.
- Sequence/identity hoặc resource ngoài transaction không được hoàn nguyên theo cách test kỳ vọng.

Nếu hai test dùng cùng database và cùng một bản ghi, rollback không nhất thiết ngăn chúng đọc/ghi cạnh tranh trước khi rollback. Transaction isolation level ảnh hưởng hiện tượng quan sát được nhưng không thay thế việc thiết kế dữ liệu riêng. Khi chạy song song, ưu tiên namespace hoặc bản ghi riêng; dùng rollback như cơ chế cleanup bổ sung khi phù hợp.

## 16. Cô lập connection pool và transaction context

Connection pool giúp giảm chi phí mở kết nối nhưng có thể làm rò rỉ session state nếu worker chia sẻ pool hoặc connection được trả về mà chưa reset.

Các nguyên tắc vận hành:

- Pool được cấu hình cho đúng database/schema/tenant scope; không dùng một pool có mutable session state cho nhiều namespace nếu không có reset chắc chắn.
- Connection được trả về pool sau khi transaction kết thúc hoặc rollback.
- Session setting như `search_path`, role, timezone và isolation level được reset trước khi connection được tái sử dụng.
- Tenant context không được lưu trong biến global dùng chung giữa thread.
- Giới hạn tổng connection của tất cả worker để không vượt `max_connections` hoặc quota tương đương.
- Khi teardown, dừng worker/task bất đồng bộ trước khi đóng pool và xóa database/schema.

Nếu mỗi worker tạo pool riêng, tính tổng số connection dự kiến: số worker nhân với pool maximum, cộng connection của ứng dụng, migration và monitoring. Tăng worker mà không tính pool có thể gây lỗi “too many connections” dù dữ liệu đã được cô lập tốt.

## 17. Tránh tranh chấp trên khóa và dữ liệu dùng chung

Ngay cả khi mỗi worker có database/schema/tenant riêng, một số tài nguyên có thể vẫn dùng chung: global catalog, bảng sequence trung tâm, lock nghiệp vụ, counter, scheduler hoặc bảng cấu hình. Cần xác định các tài nguyên này trong thiết kế suite.

Biện pháp thường dùng:

- Dùng dữ liệu tham chiếu chỉ đọc.
- Tạo bản ghi riêng thay vì cập nhật một bản ghi cố định.
- Dùng khóa duy nhất có namespace theo run/worker.
- Cấp tài nguyên qua allocator/lease nếu không thể tự tạo an toàn.
- Dùng lock có timeout cho thao tác thực sự cần độc quyền.
- Serialize riêng nhóm test phải sửa global state.
- Không dùng sleep hoặc retry lặp lại để che tranh chấp dữ liệu.

Lock chỉ nên bảo vệ phần tài nguyên không thể phân vùng. Nếu test suite thường xuyên phải serialize nhiều test vì cùng ghi một bản ghi, cần xem lại cách thiết kế fixture và namespace.

## 18. Ví dụ tổ chức test song song theo worker

Giả sử CI chạy bốn worker cho integration suite của dịch vụ đơn hàng. Mỗi worker nhận database riêng và có thể chạy nhiều test method song song bên trong worker.

```text
Pipeline run: ci-8421

Worker 1 -> database ci_8421_w1 -> seed v12
Worker 2 -> database ci_8421_w2 -> seed v12
Worker 3 -> database ci_8421_w3 -> seed v12
Worker 4 -> database ci_8421_w4 -> seed v12

Mỗi test:
  - tạo customer/order với external_ref riêng
  - ghi test_id và attempt_id vào metadata
  - cleanup dữ liệu do test sở hữu

Kết thúc worker:
  - dừng async task và đóng connection pool
  - thu report/log
  - provisioner xác minh owner rồi drop database
```

Nếu bốn worker dùng schema riêng thay vì database riêng, chúng có thể dùng chung một database server/database; mỗi connection phải được định tuyến đúng schema. Nếu dùng tenant riêng, tất cả truy vấn và job nền cần thực thi tenant scope. Chọn phương án dựa trên những gì test đang xác minh và khả năng isolation đã được chứng minh của ứng dụng.

## 19. Kiểm tra isolation có thực sự hoạt động

Không chỉ tin vào tên database/schema/tenant. Nên có kiểm tra xác minh một worker không nhìn thấy hoặc sửa dữ liệu thuộc worker khác.

Ví dụ kiểm tra tenant boundary:

1. Worker A tạo customer trong tenant A.
2. Worker B tạo customer khác trong tenant B.
3. Worker A truy vấn customer của tenant A và nhận đúng bản ghi của mình.
4. Worker A thử truy cập ID của customer tenant B theo đường API được kiểm tra.
5. Hệ thống từ chối hoặc không tiết lộ bản ghi theo chính sách đã định.
6. Hai worker cùng cập nhật dữ liệu riêng và xác minh kết quả không bị ghi đè.

Với schema isolation, xác minh truy vấn từ connection của worker A không đọc được bảng dữ liệu của worker B khi dùng cấu hình ứng dụng bình thường. Với database isolation, xác minh connection string và credential của worker A trỏ đúng database, không thể truy cập database của worker B ngoài quyền được cấp.

Thực hiện kiểm tra isolation cả ở điều kiện chạy song song và chạy lặp lại. Một lỗi chỉ xuất hiện khi timing thay đổi có thể bị bỏ sót nếu test isolation luôn chạy tuần tự.

## 20. Cleanup, ownership và xử lý run bị gián đoạn

Database/schema/tenant tạm cần có owner, run ID và TTL. Cleanup phải chạy kể cả khi assertion fail, test timeout hoặc pipeline bị hủy. Một janitor có thể thu hồi tài nguyên quá TTL, nhưng chỉ sau khi xác minh run đã kết thúc và resource thuộc phạm vi quản lý.

Quy trình cleanup:

1. Dừng test worker và background process có thể còn dùng connection.
2. Thu report, log, migration version và metadata cần lưu.
3. Đóng transaction và connection pool.
4. Xác minh database/schema/tenant thuộc run đã kết thúc.
5. Xóa đúng resource ID hoặc namespace; không dùng lệnh xóa diện rộng.
6. Kiểm tra lại inventory và ghi trạng thái cleanup.
7. Nếu xóa thất bại, lưu owner, resource ID, lỗi và thời điểm retry/TTL.

Với tenant riêng trong database dùng chung, cleanup nên xóa theo tenant ID đã được xác minh. Không `TRUNCATE` bảng chung hoặc xóa theo điều kiện rộng có thể ảnh hưởng tenant khác. Với schema, chỉ drop schema của worker sở hữu và xác minh connection không còn hoạt động. Với database, đóng connection trước khi drop và dùng quyền provisioner hạn chế phạm vi.

## 21. Chỉ số theo dõi khi tăng concurrency

Khi tăng số worker, theo dõi cả hiệu quả và dấu hiệu tranh chấp:

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| Database/schema/tenant provisioning time | Thời gian cấp vùng dữ liệu | Tăng mạnh khi số worker tăng |
| Migration duration | Thời gian đưa schema về đúng version | Lock contention hoặc migration chạy trùng |
| Active DB connections | Số kết nối từ test và ứng dụng | Tiến sát giới hạn connection |
| Lock wait/deadlock count | Tranh chấp khóa | Tăng theo concurrency hoặc tập trung một bảng |
| Unique constraint violations | Va chạm khóa duy nhất | ID/fixture không có namespace riêng |
| Test retry/flaky rate | Tỷ lệ test phải chạy lại hoặc cho kết quả không ổn định | State leakage hoặc race condition |
| Cleanup failure/orphan count | Tài nguyên chưa được thu hồi | Tích lũy database/schema/tenant qua các run |
| Test duration per worker | Thời gian chạy từng worker | Một worker chậm do dữ liệu lớn hoặc contention |

Đo baseline ở mức concurrency thấp rồi tăng dần. Nếu thời gian không giảm dù thêm worker, có thể bottleneck nằm ở database connection, lock, migration, I/O hoặc tài nguyên dùng chung. Không chỉ tăng worker để rút ngắn thời gian; cần kiểm tra tổng tải và độ ổn định của kết quả.

## 22. Những sai lầm thường gặp

- **Dùng chung một database và dữ liệu cố định cho mọi worker:** tạo unique conflict và state leakage.
- **Cho rằng tenant ID tự bảo đảm cô lập:** query hoặc background job thiếu tenant scope vẫn có thể truy cập chéo.
- **Tạo schema riêng nhưng không định tuyến connection:** một số query vẫn rơi vào schema mặc định.
- **Thay đổi `search_path` trong connection pool mà không reset:** worker sau có thể truy cập schema trước.
- **Chạy migration đồng thời trên schema chung:** gây lock hoặc version metadata không nhất quán.
- **Dùng rollback thay cho mọi hình thức isolation:** thao tác trên connection khác hoặc side effect ngoài database không được rollback.
- **Dùng chung account hoặc global reference có thể sửa:** test vẫn tranh chấp dù bảng nghiệp vụ đã tách.
- **Tạo ID cố định:** các worker va chạm unique key hoặc cleanup nhầm bản ghi.
- **Không tính tổng connection pool:** tăng worker làm database hết connection.
- **Cleanup bằng lệnh rộng:** có thể xóa dữ liệu hoặc schema của run khác.
- **Không lưu migration/seed version:** khó tái lập lỗi do khác trạng thái ban đầu.
- **Coi zero deadlock là bằng chứng isolation đúng:** dữ liệu vẫn có thể bị đọc chéo hoặc ghi đè mà không phát sinh deadlock.

## 23. Checklist chọn và vận hành isolation

**Thiết kế phạm vi**

- [ ] Xác định dữ liệu, schema, tenant và tài nguyên nào có thể bị test thay đổi.
- [ ] Chọn database riêng, schema riêng, tenant riêng hoặc serialize theo rủi ro.
- [ ] Xác định namespace duy nhất theo run, worker và attempt.
- [ ] Xác định dữ liệu tham chiếu nào được chia sẻ ở chế độ chỉ đọc.
- [ ] Kiểm tra mọi query, job nền và cache có thực thi đúng scope.

**Chuẩn bị database**

- [ ] Provision database/schema/tenant trước khi test bắt đầu.
- [ ] Migration chạy đúng phạm vi và đúng phiên bản.
- [ ] Seed dữ liệu hoàn tất và có version.
- [ ] Connection string, search path hoặc tenant context đúng worker.
- [ ] Connection pool và transaction được reset trước khi tái sử dụng.
- [ ] Tổng connection và quota phù hợp số worker.

**Thực thi và xác minh**

- [ ] Mỗi test dùng ID/fixture riêng cho dữ liệu có thể thay đổi.
- [ ] Test cross-worker/tenant/schema isolation được thực hiện.
- [ ] Lock, deadlock, unique conflict và retry được theo dõi.
- [ ] Không chạy migration/reset trên vùng dữ liệu đang được worker khác sử dụng.
- [ ] Report ghi run ID, worker ID, database/schema/tenant và seed version.

**Cleanup**

- [ ] Dừng background task và đóng connection pool.
- [ ] Thu bằng chứng trước khi xóa dữ liệu/môi trường.
- [ ] Chỉ xóa resource đã xác minh owner và run kết thúc.
- [ ] Kiểm tra orphan resource và ghi lỗi cleanup.
- [ ] TTL/janitor có grace period và phạm vi thu hồi rõ ràng.

Tách database, schema hoặc tenant giúp test chạy đồng thời mà không chia sẻ trạng thái có thể thay đổi. Database riêng phù hợp khi cần ranh giới mạnh và migration độc lập; schema riêng cân bằng giữa chi phí với phạm vi bảng; tenant riêng hiệu quả khi ứng dụng thực thi tenant isolation đầy đủ. Kết hợp namespace theo worker, migration/seed có phiên bản, connection pool được quản lý, kiểm tra cross-scope và cleanup theo ownership giúp kết quả song song ổn định, tái lập và truy vết được trong CI/CD.
