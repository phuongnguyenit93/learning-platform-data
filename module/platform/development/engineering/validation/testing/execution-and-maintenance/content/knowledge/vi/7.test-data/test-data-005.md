# Đặt lại dữ liệu mà không phá trạng thái của lần chạy khác

Trong một môi trường kiểm thử dùng chung, nhiều test run có thể cùng tạo đơn hàng, tài khoản, giao dịch, thông điệp và file. Khi một lần chạy kết thúc, nhóm cần đưa dữ liệu của lần chạy đó về trạng thái sạch để có thể thực thi lại. Nếu thao tác reset xóa theo điều kiện quá rộng, dùng chung một tài khoản hoặc làm rỗng toàn bộ queue, nó có thể phá dữ liệu mà một test run khác vẫn đang sử dụng.

Đặt lại dữ liệu an toàn bắt đầu từ việc xác định quyền sở hữu. Mỗi dữ liệu và tài nguyên có thể thay đổi cần được liên kết với test run, worker hoặc test case đã tạo ra nó. Quy trình reset chỉ tác động tới phạm vi được cấp quyền, kiểm tra trạng thái trước khi xóa, có thể chạy lại khi bị gián đoạn và xác minh sau khi hoàn tất. Cách làm này giữ cho test suite có thể chạy song song, tái lập và truy vết được trong CI/CD.

## 1. Mục tiêu và nguyên tắc reset dữ liệu

Reset dữ liệu là thao tác đưa trạng thái do kiểm thử tạo ra về một trạng thái đã xác định. Trạng thái đích có thể là dữ liệu ban đầu của fixture, một snapshot sạch, một schema mới hoặc không còn dữ liệu thuộc test run đã kết thúc.

Một quy trình reset tốt cần đáp ứng các nguyên tắc sau:

1. **Có phạm vi:** chỉ xử lý dữ liệu thuộc run/worker/test case được chỉ định.
2. **Có chủ sở hữu:** mỗi tài nguyên có run ID, worker ID hoặc định danh lease có thể kiểm chứng.
3. **Không can thiệp run đang hoạt động:** không reset dữ liệu khi test khác vẫn giữ quyền sử dụng.
4. **Có thể lặp lại:** nếu cleanup bị gián đoạn, chạy lại không gây hỏng hoặc xóa nhầm dữ liệu.
5. **Có thể xác minh:** sau reset, kiểm tra dữ liệu thuộc phạm vi đã được xử lý và dữ liệu ngoài phạm vi vẫn nguyên vẹn.
6. **Có truy vết:** ghi nhận ai yêu cầu, tài nguyên nào được xử lý, thời điểm, kết quả và lỗi còn lại.

Không nên xem reset là một câu lệnh `DELETE` hoặc `TRUNCATE` đơn lẻ. Một test run có thể tạo dữ liệu ở database, cache, message broker, object storage, search index và dịch vụ bên ngoài. Reset chỉ hoàn chỉnh khi các trạng thái có thể ảnh hưởng tới lần chạy tiếp theo đều được xử lý theo chính sách.

## 2. Phân loại dữ liệu theo quyền sở hữu

Trước khi thiết kế cleanup, hãy lập danh mục dữ liệu và xác định ai sở hữu nó. Có thể chia thành các nhóm sau:

| Nhóm dữ liệu | Đặc điểm | Cách quản lý khi reset |
|---|---|---|
| Baseline dùng chung, chỉ đọc | Dữ liệu tham chiếu hoặc fixture chuẩn được nhiều run sử dụng. | Giữ nguyên; cấp quyền đọc; tạo bản sao riêng nếu test cần sửa. |
| Dữ liệu thuộc test run | Được tạo hoặc thay đổi trong một lần chạy. | Gắn `test_run_id`; chỉ reset khi run đã kết thúc và không còn lease hoạt động. |
| Dữ liệu thuộc worker | Dùng để cô lập các test chạy song song trong cùng run. | Gắn cả `test_run_id` và `worker_id`; cleanup đúng worker hoặc đúng run theo yêu cầu. |
| Dữ liệu thuộc test case | Dữ liệu tạm của một test cụ thể. | Gắn `test_case_id` hoặc fixture ID; cleanup ở teardown nếu test không cần giữ lại để điều tra. |
| Tài nguyên được cấp bằng lease | Account, device, tenant hoặc tài nguyên pool có chủ sở hữu tạm thời. | Thu hồi lease sau khi xác nhận worker đã dừng và reset trạng thái tài nguyên. |
| Bằng chứng thực thi | Log, trace, screenshot, report và defect evidence. | Áp dụng retention riêng; không xóa cùng dữ liệu nghiệp vụ nếu còn cần điều tra. |

Phân loại này ngăn nhầm lẫn giữa dữ liệu dùng chung và dữ liệu tạm. Ví dụ, danh mục sản phẩm chuẩn có thể là baseline chỉ đọc; đơn hàng tạo bởi `run-1842` là dữ liệu thuộc run; file trace của test `PAY-021` là bằng chứng cần giữ theo thời hạn điều tra.

### 2.1. Dùng định danh duy nhất cho mỗi lần chạy

Mỗi test run cần một ID duy nhất, không tái sử dụng giữa các lần chạy. Có thể kết hợp project, thời điểm hoặc ID pipeline với một thành phần ngẫu nhiên/duy nhất. Worker và test case có định danh con.

Ví dụ:

```text
test_run_id: run-1842
worker_id: worker-02
test_case_id: PAY-021
```

Các bản ghi, message, cache key và file do test tạo nên lưu các định danh phù hợp. Không dùng email thật, tên khách hàng, token hoặc dữ liệu nhạy cảm làm run ID hay resource name.

### 2.2. Gắn ownership ngay lúc tạo dữ liệu

Ownership cần được gắn ở bước seed hoặc tạo fixture, không đợi đến lúc cleanup mới suy đoán từ tên hay thời gian tạo. Ví dụ, record có thể lưu `test_run_id`, `worker_id`, `test_case_id` và `created_by_test`.

Nếu một hệ thống không thể lưu trực tiếp các trường này, hãy dùng cơ chế phân vùng tương đương như schema riêng, tenant riêng, database riêng, bucket prefix hoặc queue riêng. Nếu không xác định được quyền sở hữu một cách đáng tin cậy, không tự động xóa dữ liệu đó.

## 3. Chọn chiến lược reset phù hợp

Không có một cách reset phù hợp cho mọi loại test. Chọn theo ranh giới dữ liệu, khả năng rollback, mức độ song song và tác động bên ngoài.

| Chiến lược | Khi phù hợp | Giới hạn cần biết |
|---|---|---|
| Database/schema riêng theo run | Test tích hợp, migration hoặc test có nhiều thao tác ghi. | Tốn tài nguyên; cần provision và drop đúng owner. |
| Tenant hoặc partition theo run | Ứng dụng hỗ trợ phân tách dữ liệu theo tenant/partition. | Mọi API và truy vấn phải thực thi tenant boundary. |
| Xóa theo `test_run_id` | Database dùng chung nhưng record có ownership rõ ràng. | Phải xử lý đúng thứ tự quan hệ và mọi bảng liên quan. |
| Transaction rollback | Test đồng bộ, thao tác trong cùng database và cùng transaction. | Không hoàn tác được message, tác vụ async hoặc side effect ở dịch vụ ngoài. |
| Khôi phục snapshot/clone | Cần trạng thái ban đầu lớn, ổn định và có thể tạo bản sao nhanh. | Snapshot phải nhất quán; khôi phục không được ghi đè snapshot dùng chung hoặc run khác. |
| Teardown/compensation | Test gọi dịch vụ ngoài hoặc tạo side effect không thể rollback. | Cần thao tác bù có kiểm soát; một số side effect không thể đảo ngược hoàn toàn. |

Có thể kết hợp nhiều chiến lược. Ví dụ, database dùng schema riêng theo run, cache dùng prefix theo run, account dùng lease theo worker và sandbox bên ngoài dùng idempotency key theo run.

### 3.1. Dùng baseline bất biến và bản sao có thể thay đổi

Fixture nền nên được quản lý như dữ liệu tham chiếu bất biến. Nếu test cần sửa một sản phẩm, khách hàng hoặc cấu hình mẫu, hãy clone fixture vào vùng riêng của run trước khi sửa.

Mô hình này giúp nhiều run có cùng điểm xuất phát mà không tranh chấp dữ liệu. Không reset baseline dùng chung về trạng thái ban đầu sau mỗi test; thay vào đó, loại bỏ hoặc dựng lại bản sao thuộc run.

### 3.2. Khi dùng transaction rollback

Transaction rollback hữu ích khi test thực hiện các thao tác đồng bộ trong một database và mọi thao tác đều dùng cùng transaction. Nó không đủ nếu ứng dụng commit qua connection khác, gửi message, chạy background job hoặc gọi cổng thanh toán sandbox.

Với test cần xác minh dữ liệu đã commit, rollback có thể làm thay đổi chính hành vi đang kiểm thử. Trong trường hợp đó, dùng schema/tenant riêng hoặc cleanup theo run ID sau khi test kết thúc.

### 3.3. Khi cần khôi phục snapshot

Snapshot cần được tạo từ một trạng thái nhất quán và có version. Mỗi run nhận một clone riêng; không khôi phục trực tiếp snapshot dùng chung trong khi run khác đang đọc. Sau khi reset, kiểm tra version snapshot, schema, sequence/counter và các phụ thuộc đi kèm.

Nếu snapshot lớn hoặc thời gian restore dài, có thể duy trì pool bản sao sạch. Mỗi bản sao phải được cấp bằng lease độc quyền; chỉ trả lại pool sau khi xác minh dữ liệu đã sạch.

## 4. Quản lý trạng thái và khóa trước khi reset

Một lỗi nguy hiểm là reset dữ liệu khi worker khác vẫn đang sử dụng. Vì vậy, mỗi test run cần trạng thái vòng đời và cơ chế lease/lock để phối hợp giữa executor và cleanup.

### 4.1. Trạng thái vòng đời của test run

Một state machine tham khảo:

```text
CREATED -> PREPARING -> READY -> RUNNING -> FINISHED
                                      |          |
                                      v          v
                                  CANCELLED   RESETTING
                                      |          |
                                      +----------+
                                                 v
                                              CLEANED
```

Trong triển khai thực tế, `FAILED` có thể là trạng thái kết thúc riêng; cả `FINISHED`, `FAILED` và `CANCELLED` đều có thể chuyển sang `RESETTING` khi đã xác nhận không còn worker hoạt động. Không chuyển sang `CLEANED` nếu vẫn còn tài nguyên chưa được xử lý hoặc đang được giữ để điều tra.

### 4.2. Xác nhận không còn lease hoạt động

Trước khi reset, kiểm tra:

- Run đã kết thúc hoặc bị hủy theo quy trình.
- Tất cả worker đã báo hoàn tất hoặc lease đã hết hạn và được thu hồi an toàn.
- Không còn test case đang chạy hoặc background job thuộc run.
- Không có người vận hành đang giữ quyền điều tra trên tài nguyên cần reset.
- Run không ở trạng thái `retained-for-investigation`.

Heartbeat và lease expiry giúp phát hiện worker mất kết nối. Tuy nhiên, lease hết hạn không luôn chứng minh tiến trình đã dừng; nếu runner vẫn có thể ghi dữ liệu, cần fencing token, thu hồi credential hoặc xác minh tiến trình đã bị chặn trước khi cleanup.

### 4.3. Chuyển trạng thái nguyên tử

Với dữ liệu nằm trong một database, có thể khóa bản ghi run và chỉ chuyển trạng thái nếu run đang ở trạng thái kết thúc. Ví dụ SQL minh họa:

```sql
BEGIN;

SELECT status, owner_id
FROM test_runs
WHERE run_id = :run_id
FOR UPDATE;

-- Ứng dụng kiểm tra owner và trạng thái kết thúc trước khi tiếp tục.
UPDATE test_runs
SET status = 'RESETTING'
WHERE run_id = :run_id
  AND status IN ('FINISHED', 'FAILED', 'CANCELLED');

-- Chỉ tiếp tục nếu đúng một run được chuyển sang RESETTING.
-- Nếu không, ROLLBACK và báo run đang hoạt động hoặc sai owner.

COMMIT;
```

Đây là bước claim quyền reset, không phải toàn bộ cleanup. Mọi writer phải tôn trọng trạng thái run/lease hoặc fencing token; chỉ khóa một hàng run sẽ không tự chặn một tiến trình không kiểm tra trạng thái đó.

## 5. Reset dữ liệu trong database theo phạm vi run

Database dùng chung cần quy tắc ownership rõ ràng. Mỗi bảng có dữ liệu kiểm thử nên có `test_run_id` hoặc liên kết tới một bảng cha có thể truy vấn chắc chắn theo run.

### 5.1. Xóa theo khóa sở hữu, không theo điều kiện rộng

Ví dụ an toàn hơn là xóa đúng dữ liệu thuộc run:

```sql
DELETE FROM order_items
WHERE test_run_id = :run_id;

DELETE FROM orders
WHERE test_run_id = :run_id;
```

Trước khi chạy, cần xác minh schema, quyền và số lượng record dự kiến. Không dùng `DELETE FROM orders` hoặc `TRUNCATE orders` trên bảng dùng chung để dọn dữ liệu của một test run.

Nếu bảng con không có `test_run_id`, có thể join qua bảng cha để giới hạn phạm vi. Cần kiểm tra quan hệ và kế hoạch query trước khi xóa; không suy ra owner từ một giá trị business có thể trùng.

### 5.2. Xóa theo thứ tự quan hệ

Khi có foreign key, xóa bảng con trước bảng cha hoặc dùng cascade được thiết kế riêng cho vùng dữ liệu của run. Ví dụ:

```sql
BEGIN;

DELETE FROM payment_attempts
WHERE test_run_id = :run_id;

DELETE FROM order_items
WHERE test_run_id = :run_id;

DELETE FROM orders
WHERE test_run_id = :run_id;

DELETE FROM test_customers
WHERE test_run_id = :run_id;

COMMIT;
```

Tên bảng và thứ tự phải theo mô hình dữ liệu thực tế. Nếu `payment_attempts` tham chiếu `orders`, phải xóa attempt trước order. Transaction giúp các thao tác trong cùng database cùng thành công hoặc cùng rollback nếu có lỗi.

### 5.3. Thêm kiểm tra bảo vệ trước khi xóa

Một cleanup job nên:

- Nhận run ID rõ ràng từ execution record, không tự tạo điều kiện xóa từ tên môi trường.
- Kiểm tra owner, trạng thái run và lease.
- Đếm số record dự kiến xóa và so với ngưỡng an toàn.
- Kiểm tra các bảng liên quan đều có điều kiện lọc theo run.
- Dùng parameterized query, không nối chuỗi SQL từ input tự do.
- Ghi số lượng record đã xóa và trạng thái transaction.
- Dừng nếu số lượng vượt ngưỡng hoặc không xác định được ownership.

Với thao tác có nguy cơ lớn, chạy dry-run trước để hiển thị số lượng và phạm vi record dự kiến xử lý. Dry-run không thay thế xác minh quyền, nhưng giúp phát hiện selector quá rộng trước khi thực thi.

### 5.4. Tránh xung đột sequence và dữ liệu tham chiếu

Không reset sequence/identity dùng chung nếu run khác có thể đang tạo record. Việc đặt sequence về một giá trị cũ có thể tạo primary key trùng hoặc làm hỏng các transaction đang chạy. Nếu cần ID dễ đọc, dùng ID riêng theo run hoặc UUID thay vì điều chỉnh sequence toàn cục.

Không xóa dữ liệu tham chiếu dùng chung như currency, product catalog baseline hoặc role chuẩn. Nếu test sửa dữ liệu tham chiếu, hãy clone vào schema/tenant riêng hoặc khôi phục bản sao riêng của run.

## 6. Reset queue, cache, file và dịch vụ phụ trợ

Dữ liệu kiểm thử không chỉ nằm trong database. Nếu bỏ sót message, cache key hoặc file, lần chạy sau có thể nhận trạng thái cũ dù database đã sạch.

### 6.1. Message broker và background job

Mỗi message hoặc job cần correlation ID/run ID nếu có thể. Khi reset:

1. Dừng hoặc chặn producer thuộc run đã kết thúc.
2. Xác nhận consumer không còn xử lý message của run.
3. Xóa hoặc xử lý bù chỉ message/job thuộc run.
4. Kiểm tra retry queue, dead-letter queue và delayed job.
5. Ghi lại số lượng message đã xử lý và trạng thái consumer.

Không purge toàn bộ queue dùng chung chỉ để dọn một run. Nếu broker không hỗ trợ xóa message theo thuộc tính, hãy dùng queue riêng theo run, routing key riêng hoặc consumer filter có kiểm soát. Với message đã được xử lý và tạo side effect, cần cleanup dữ liệu đích hoặc thực hiện compensation tương ứng.

### 6.2. Cache và session store

Thiết kế cache key có prefix theo run/tenant khi dữ liệu có vòng đời kiểm thử, ví dụ:

```text
test:qa:run-1842:worker-01:payment:order-123
```

Reset chỉ xóa key thuộc prefix đã xác minh. Không dùng lệnh xóa toàn bộ database/cache instance dùng chung. Đặt TTL là lớp dự phòng, không thay thế cleanup có kiểm soát.

Session store cũng cần xử lý theo account/session lease. Khi trả tài khoản về pool, thu hồi session/token liên quan để lần chạy tiếp theo không kế thừa trạng thái đăng nhập cũ.

### 6.3. Object storage và file system

Gắn run ID và worker ID vào prefix hoặc thư mục. Cleanup cần xác minh prefix chính xác, owner metadata và trạng thái run trước khi xóa. Không xóa theo wildcard rộng như toàn bộ `qa/*` hoặc thư mục gốc chứa artifact của nhiều pipeline.

Với file system cục bộ, mỗi worker nên có workspace riêng. Khi xóa, xác minh đường dẫn nằm trong workspace do run tạo và không phải symbolic link dẫn ra ngoài phạm vi. Sau khi upload artifact cần giữ, kiểm tra upload thành công trước khi xóa bản local.

### 6.4. Search index và dữ liệu dẫn xuất

Nếu test cập nhật search index, analytics store hoặc read model, cần gắn run ID hoặc tạo index/partition riêng. Việc xóa record trong database không tự động xóa dữ liệu đã được đồng bộ bất đồng bộ.

Sau cleanup, chờ consumer/indexer xử lý hết sự kiện thuộc run rồi kiểm tra trạng thái dẫn xuất. Nếu hệ thống có eventual consistency, dùng điều kiện chờ có timeout và báo rõ khi chưa đạt trạng thái sạch; không dùng một khoảng sleep cố định làm bằng chứng.

### 6.5. Dịch vụ bên ngoài và side effect không thể rollback

Một test có thể gửi email, tạo giao dịch sandbox, phát webhook hoặc gọi dịch vụ thanh toán. Không phải side effect nào cũng có thể xóa hoàn toàn. Hãy dùng sandbox, tài khoản kiểm thử, correlation ID và idempotency key theo run. Nếu có API hủy/void, thực hiện compensation theo quy trình của nhà cung cấp.

Không gửi dữ liệu kiểm thử tới production chỉ để kiểm tra cleanup. Với side effect không thể đảo ngược, dùng mock hoặc sandbox được phê duyệt và ghi rõ giới hạn trong kết quả test.

## 7. Thiết kế cleanup idempotent và có thể tiếp tục

Cleanup có thể bị ngắt do timeout, runner bị hủy hoặc một dịch vụ phụ trợ tạm thời không sẵn sàng. Quy trình cần cho phép chạy lại mà không xóa nhầm hoặc lặp side effect.

### 7.1. Idempotency theo run ID

Mỗi bước cleanup cần xác định trạng thái đích. Nếu dữ liệu thuộc run đã không còn, bước xóa có thể được xem là hoàn tất. Nếu tài nguyên đã được thu hồi, thao tác release lease lần nữa phải trả về trạng thái an toàn. Không dùng run ID cũ cho một lần chạy mới.

Ví dụ pseudocode:

```python
def cleanup_run(run_id):
    run = load_run(run_id)
    assert_owned_by_cleanup_service(run)
    assert_run_is_terminal(run)
    assert_no_active_worker_leases(run_id)

    mark_resetting_if_needed(run_id)

    run_cleanup_step(run_id, "database", cleanup_database)
    run_cleanup_step(run_id, "queue", cleanup_run_messages)
    run_cleanup_step(run_id, "cache", cleanup_cache_prefix)
    run_cleanup_step(run_id, "storage", cleanup_storage_prefix)
    run_cleanup_step(run_id, "accounts", release_account_leases)

    verify_run_is_clean(run_id)
    mark_cleaned(run_id)
```

`run_cleanup_step` nên lưu trạng thái `PENDING`, `RUNNING`, `DONE` hoặc `FAILED`, thời điểm và thông tin lỗi đã được làm sạch. Nếu job chạy lại, nó tiếp tục từ bước chưa hoàn tất và vẫn xác minh các bước `DONE` khi cần.

### 7.2. Cleanup ledger cho nhiều hệ thống

Khi cleanup trải qua database, queue, cache và storage, không có một transaction ACID chung bao trùm tất cả. Dùng cleanup ledger hoặc workflow dạng saga để theo dõi từng bước.

| Bước | Trạng thái cần lưu | Điều kiện hoàn tất |
|---|---|---|
| Database | `PENDING/RUNNING/DONE/FAILED` | Không còn record thuộc run trong các bảng đã đăng ký. |
| Queue/job | `PENDING/RUNNING/DONE/FAILED` | Message/job thuộc run đã được xử lý hoặc thu hồi. |
| Cache/session | `PENDING/RUNNING/DONE/FAILED` | Không còn key/session thuộc run cần reset. |
| Storage | `PENDING/RUNNING/DONE/FAILED` | Prefix tạm đã xóa hoặc artifact cần giữ đã được chuyển vào vùng retention. |
| Account lease | `PENDING/RUNNING/DONE/FAILED` | Lease đã trả, session đã thu hồi và account đạt trạng thái sạch. |
| Verification | `PENDING/RUNNING/DONE/FAILED` | Các kiểm tra sau reset đều đạt. |

Nếu một bước thất bại, giữ run ở trạng thái `RESETTING` hoặc `CLEANUP_FAILED`, ghi rõ bước còn lại và retry có giới hạn. Không đánh dấu `CLEANED` chỉ vì job cleanup đã kết thúc.

### 7.3. Tách cleanup dữ liệu khỏi lưu giữ bằng chứng

Dữ liệu nghiệp vụ tạm có thể cần xóa ngay sau run, trong khi log, screenshot, trace và report cần giữ để phân tích defect. Hai nhóm phải có policy và owner riêng.

Khi run thất bại, có thể đặt trạng thái `retained-for-investigation` cho đúng tài nguyên cần giữ, kèm người phụ trách và thời hạn. Không giữ toàn bộ môi trường vô thời hạn; cũng không xóa bằng chứng trước khi upload và xác nhận lưu trữ thành công.

## 8. Ví dụ: reset run-1842 mà không ảnh hưởng run-1843

Giả sử hai pipeline cùng kiểm thử thanh toán trên một database QA. Run `run-1842` dùng schema `test_run_1842`; run `run-1843` dùng schema `test_run_1843`. Cả hai có account lease, cache prefix và storage prefix riêng.

Thông tin ownership:

| Tài nguyên | Run 1842 | Run 1843 |
|---|---|---|
| Database schema | `test_run_1842` | `test_run_1843` |
| Account lease | `lease-run1842` | `lease-run1843` |
| Cache prefix | `test:run-1842:*` | `test:run-1843:*` |
| Storage prefix | `qa/payments/run-1842/` | `qa/payments/run-1843/` |
| Message correlation | `run-1842` | `run-1843` |

Khi run 1842 kết thúc, cleanup xác nhận run đã terminal, worker lease đã hết và không còn job đang xử lý. Sau đó cleanup chỉ xóa schema `test_run_1842`, thu hồi `lease-run1842`, xử lý message có correlation `run-1842`, xóa cache prefix và storage prefix của run đó.

Run 1843 vẫn đang chạy nên cleanup không truy cập schema, account, cache key, message hoặc storage prefix của run này. Sau reset, hệ thống kiểm tra số record còn lại trong schema 1842, xác nhận schema 1843 vẫn tồn tại và một probe đọc dữ liệu run 1843 vẫn thành công. Bằng chứng cleanup được gắn với test run 1842.

Nếu hai run cùng dùng một schema database và chỉ phân biệt bằng `test_run_id`, cleanup phải áp dụng điều kiện theo run ID cho mọi bảng liên quan. Không được thay bằng thao tác truncate bảng hoặc reset sequence dùng chung.

## 9. Phát hiện và xử lý lỗi reset

| Dấu hiệu | Nguyên nhân có thể có | Cách xử lý |
|---|---|---|
| Dữ liệu run khác biến mất | Selector cleanup thiếu run ID hoặc owner check. | Dừng cleanup, xác định phạm vi ảnh hưởng, khôi phục theo quy trình và sửa ownership guard. |
| Reset thất bại giữa chừng | Một hệ thống phụ trợ timeout hoặc quyền bị thu hồi. | Giữ trạng thái cleanup chưa hoàn tất, ghi step lỗi và retry idempotent. |
| Worker vẫn ghi sau khi cleanup bắt đầu | Lease chưa hết, tiến trình chưa dừng hoặc writer không kiểm tra run state. | Chặn writer bằng lease/fencing token, xác nhận worker dừng rồi mới tiếp tục. |
| Queue còn message cũ | Message không mang run ID hoặc cleanup chỉ xử lý queue chính. | Thêm correlation, xử lý retry/dead-letter/delayed job và xác minh consumer. |
| Test sau vẫn thấy cache/session cũ | Prefix hoặc session store chưa được cleanup. | Kiểm tra key namespace, TTL và thu hồi session theo account lease. |
| File artifact bị xóa nhầm | Cleanup dùng wildcard hoặc prefix không có owner check. | Giới hạn quyền xóa, xác minh owner/run ID và tách evidence retention. |
| Dữ liệu dẫn xuất vẫn còn | Search index/read model chưa xử lý sự kiện xóa. | Chờ điều kiện đồng bộ với timeout và xác minh index/partition. |
| Account pool cấp lại tài khoản còn trạng thái cũ | Reset account không hoàn tất hoặc lease được trả quá sớm. | Giữ account ở trạng thái quarantined, reset/verify rồi mới đưa về pool. |

Khi phát hiện cleanup vượt phạm vi, ưu tiên dừng job và bảo toàn bằng chứng. Không chạy lại lệnh xóa rộng hơn để “làm sạch cho chắc”.

## 10. Tích hợp reset dữ liệu vào CI/CD

Pipeline nên quản lý seed, execute, collect và cleanup như các bước có trạng thái riêng:

```text
Create unique test run and ownership record
                  |
                  v
Provision isolated data scope and seed fixtures
                  |
                  v
Verify baseline and ownership boundaries
                  |
                  v
Acquire worker leases and execute tests
                  |
                  v
Stop writers and confirm all leases are released
                  |
                  v
Collect and retain required evidence
                  |
                  v
Run scoped, idempotent cleanup steps
                  |
                  v
Verify data and resources are reset
                  |
                  v
Mark run CLEANED or CLEANUP_FAILED
```

### 10.1. Phân biệt teardown của test và cleanup của run

Teardown của test case xử lý fixture ngắn hạn ngay sau test, ví dụ xóa record vừa tạo hoặc đóng browser context. Cleanup cấp run xử lý các tài nguyên tồn tại lâu hơn, chẳng hạn schema, tenant, account lease và storage prefix. Cleanup cấp môi trường xử lý tài nguyên hết TTL hoặc bị bỏ sót.

Ba lớp này bổ sung cho nhau. Không nên chỉ dựa vào teardown từng test vì process có thể bị kill trước khi teardown chạy. Cũng không nên chờ cleanup toàn môi trường mới xóa dữ liệu của test case vì điều đó làm tăng nguy cơ can thiệp chéo.

### 10.2. Dùng TTL và sweeper có ownership guard

Sweeper định kỳ có thể tìm run quá hạn hoặc cleanup bị bỏ dở. Trước khi reset, phải kiểm tra run status, heartbeat/lease, owner, thời hạn và trạng thái giữ lại để điều tra. Nên có chế độ dry-run hiển thị run và tài nguyên dự kiến xử lý.

Không dùng điều kiện kiểu “mọi dữ liệu cũ hơn 24 giờ” để xóa trên database dùng chung nếu không có ownership. Thời gian tạo không chứng minh dữ liệu đã hết người sử dụng.

### 10.3. Báo cáo trạng thái cleanup

Kết quả pipeline nên phân biệt:

- `CLEANED`: mọi bước cleanup và xác minh đều hoàn tất.
- `CLEANUP_FAILED`: còn bước chưa hoàn tất hoặc có lỗi cần xử lý.
- `RETAINED`: một phần tài nguyên được giữ có chủ đích để điều tra, kèm owner và expiry.
- `NOT_REQUIRED`: run không tạo tài nguyên cần reset và điều kiện này đã được xác minh.

Không gộp `CLEANUP_FAILED` vào trạng thái test pass. Báo cáo cần hiển thị test result và cleanup result riêng để nhóm biết môi trường đã sẵn sàng cho lần chạy tiếp theo hay chưa.

## 11. Bằng chứng và chỉ số theo dõi

Để truy vết một lần reset, lưu:

- Run ID, worker ID, test case ID và owner.
- Trạng thái run trước reset và kết quả kiểm tra lease.
- Danh sách database/schema/table, queue, cache prefix, storage prefix và account lease thuộc phạm vi.
- Số lượng record/message/key/file dự kiến xử lý và thực tế đã xử lý.
- Cleanup step ID, trạng thái, thời điểm bắt đầu/kết thúc và lỗi đã redact.
- Kết quả xác minh sau reset và tài nguyên được giữ lại.
- Liên kết tới test run, defect và evidence cần bảo toàn.

Các chỉ số hữu ích:

- Tỷ lệ cleanup thành công ngay lần đầu.
- Số cleanup retry và thời gian hoàn tất.
- Số tài nguyên tồn đọng quá TTL.
- Số lần cleanup bị chặn vì run/worker còn hoạt động.
- Số sự cố xóa nhầm hoặc phát hiện dữ liệu chéo giữa các run.
- Thời gian chuẩn bị fixture và thời gian reset theo chiến lược.
- Tỷ lệ flaky test có nguyên nhân từ dữ liệu tồn dư hoặc tranh chấp.

Không ghi nội dung secret hoặc dữ liệu cá nhân vào cleanup log. Dùng ID và số lượng đã được phê duyệt để chứng minh phạm vi xử lý.

## 12. Checklist trước khi bật reset tự động

- [ ] Mỗi test run có ID duy nhất và ownership record.
- [ ] Dữ liệu mutable được gắn run ID/worker ID hoặc nằm trong partition riêng.
- [ ] Baseline dùng chung được bảo vệ khỏi thao tác ghi/xóa ngoài ý muốn.
- [ ] Run phải ở trạng thái kết thúc và không còn worker lease trước khi reset.
- [ ] Writer tôn trọng run state hoặc fencing token để tránh ghi trong lúc cleanup.
- [ ] Chiến lược reset phù hợp với database, queue, cache, storage và dịch vụ ngoài.
- [ ] SQL cleanup có điều kiện phạm vi, parameter binding và kiểm tra số lượng.
- [ ] Quan hệ dữ liệu được xử lý đúng thứ tự; không truncate bảng dùng chung.
- [ ] Queue, retry/dead-letter, cache, session và dữ liệu dẫn xuất được xử lý.
- [ ] External side effect dùng sandbox/idempotency/compensation phù hợp.
- [ ] Cleanup idempotent, có ledger cho các bước nhiều hệ thống và có thể tiếp tục sau lỗi.
- [ ] Evidence cần điều tra được giữ theo retention riêng.
- [ ] Dry-run, owner guard, TTL và sweeper được kiểm tra.
- [ ] Có xác minh sau reset và báo cáo riêng trạng thái cleanup.

Nếu một điều kiện quan trọng chưa đạt, không bật cleanup tự động trên môi trường dùng chung. Bắt đầu với một run cô lập, kiểm tra phạm vi ở chế độ dry-run và xác minh dữ liệu của run khác vẫn nguyên vẹn trước khi mở rộng.

## 13. Duy trì tính an toàn khi test suite phát triển

Khi thêm test, người viết cần khai báo dữ liệu và tài nguyên mà test tạo, cập nhật hoặc xóa; phạm vi ownership; hậu điều kiện; và cách cleanup. Khi thay đổi schema, queue, cache hoặc luồng tích hợp, cần cập nhật cleanup ledger và các bước xác minh tương ứng.

Nếu test flaky chỉ xuất hiện khi chạy song song, hãy kiểm tra dữ liệu tồn dư, account lease, message trễ, cache key và storage prefix trước khi tăng retry. Nếu reset làm một run khác thất bại, kiểm tra điều kiện lọc, ownership metadata và thời điểm cleanup so với lease của run đang hoạt động.

Đặt lại dữ liệu an toàn không chỉ giúp lần chạy tiếp theo có trạng thái sạch. Nó còn bảo vệ kết quả của những run đang hoạt động, giữ được bằng chứng cần điều tra và cho phép nhóm biết chính xác dữ liệu nào đã được tạo, xử lý hoặc giữ lại. Đây là nền tảng để vận hành test suite song song mà vẫn có kết quả đáng tin cậy và truy vết được.
