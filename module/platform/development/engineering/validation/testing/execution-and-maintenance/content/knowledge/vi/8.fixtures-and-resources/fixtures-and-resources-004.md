# Cleanup khi assertion thất bại hoặc khởi tạo dở dang

Test không phải lúc nào cũng đi đến bước kết thúc bình thường. Một assertion có thể thất bại giữa luồng, dịch vụ phụ trợ có thể timeout, hoặc bước khởi tạo chỉ tạo được một phần tài nguyên rồi phát sinh lỗi. Nếu cleanup chỉ chạy ở cuối test theo luồng thành công, dữ liệu, tài khoản, container, browser context, cổng mạng hoặc file tạm có thể bị bỏ lại. Những tài nguyên tồn dư này làm lần chạy sau thất bại, gây tranh chấp giữa worker và khiến kết quả khó tái lập.

Trong vận hành kiểm thử, cleanup phải được thiết kế ngay từ lúc tạo fixture hoặc cấp phát tài nguyên. Mỗi tài nguyên cần có thao tác thu hồi rõ ràng, được đăng ký ngay sau khi tạo thành công và có thể chạy an toàn khi test thất bại hoặc setup dừng giữa chừng. Quy trình cũng phải giữ được lỗi gốc để phân tích, ghi nhận lỗi cleanup riêng và bảo toàn bằng chứng cần thiết.

## 1. Vì sao cleanup phải xử lý cả thất bại và setup dở dang

Một test thường trải qua các giai đoạn: chuẩn bị dữ liệu, cấp phát tài nguyên, thực thi hành động, kiểm tra kết quả và thu hồi. Lỗi có thể xuất hiện ở bất kỳ giai đoạn nào.

| Tình huống | Điều có thể đã được tạo | Rủi ro nếu cleanup không chạy đúng |
|---|---|---|
| Assertion thất bại | Đơn hàng, bản ghi database, session hoặc message. | Dữ liệu sai còn tồn tại và ảnh hưởng test tiếp theo. |
| Setup thất bại giữa chừng | Container đã chạy nhưng service chưa sẵn sàng; tài khoản đã tạo nhưng chưa gán role. | Tài nguyên mồ côi, account pool bị chiếm hoặc môi trường ở trạng thái nửa cấu hình. |
| Timeout hoặc mất kết nối | Job từ xa có thể đã tạo tài nguyên dù client không nhận được phản hồi. | Retry tạo trùng tài nguyên hoặc cleanup không biết tài nguyên nào cần thu hồi. |
| Test bị hủy hoặc process bị kill | Teardown trong process có thể không được gọi. | Tài nguyên tồn tại sau khi pipeline kết thúc. |
| Cleanup tự phát sinh lỗi | Một số tài nguyên đã được thu hồi, số khác còn tồn tại. | Không biết trạng thái thực tế; lần chạy sau có thể đụng tài nguyên cũ. |

Cleanup tốt cần xem thất bại là một đường đi bình thường của vòng đời test. Nó không thể bảo đảm mọi tiến trình đều chạy được teardown, nhưng có thể giảm rủi ro bằng cách đăng ký finalizer sớm, thao tác thu hồi idempotent, lưu ownership và có cơ chế cleanup cấp run để xử lý phần còn sót.

## 2. Nguyên tắc thiết kế cleanup đáng tin cậy

### 2.1. Đăng ký cleanup ngay sau khi cấp phát

Sau khi tạo thành công một tài nguyên, đăng ký thao tác thu hồi của tài nguyên đó ngay lập tức. Không đợi tạo xong toàn bộ fixture mới đăng ký một hàm cleanup tổng hợp.

Ví dụ, nếu setup tạo database schema rồi khởi chạy container và bước cấu hình container thất bại, cleanup vẫn cần biết schema và container đã được tạo. Mỗi bước cấp phát thành công phải có một hành động bù tương ứng đã được ghi nhận.

### 2.2. Thu hồi theo thứ tự ngược

Nếu tài nguyên B phụ thuộc vào tài nguyên A, thường cần thu hồi B trước A. Ví dụ: dừng client/worker trước khi xóa queue; dừng container trước khi xóa volume; xóa record con trước record cha. Vì vậy, cleanup thường chạy theo thứ tự ngược với thứ tự khởi tạo (Last In, First Out - LIFO).

### 2.3. Cleanup phải idempotent

Một thao tác cleanup có thể được gọi nhiều lần do retry, teardown và sweeper cùng xử lý. Nếu tài nguyên đã được thu hồi, lần gọi tiếp theo nên xác nhận trạng thái đã sạch và kết thúc an toàn. Không được tạo side effect mới hoặc xóa một tài nguyên khác khi chạy lại.

### 2.4. Kiểm tra quyền sở hữu trước khi thu hồi

Chỉ cleanup tài nguyên mà test run hoặc worker đang sở hữu. Sử dụng run ID, worker ID, lease ID, namespace hoặc storage prefix đã ghi nhận lúc cấp phát. Không xóa dựa trên tên chung như `test`, `qa` hoặc thời gian tạo đơn thuần.

### 2.5. Giữ lỗi gốc và báo lỗi cleanup riêng

Nếu assertion đã thất bại, lỗi đó là nguyên nhân chính của test failure. Cleanup cũng có thể thất bại, nhưng không nên che mất assertion gốc. Báo cáo cần thể hiện cả hai: lỗi thực thi và lỗi thu hồi tài nguyên. Nếu test ban đầu thành công nhưng cleanup thất bại, kết quả cũng phải phản ánh môi trường chưa được dọn sạch.

### 2.6. Giữ bằng chứng trước khi xóa tài nguyên

Với test thất bại, có thể cần log, screenshot, trace, request/response hoặc dữ liệu trạng thái để điều tra. Thu thập và upload bằng chứng cần giữ trước khi xóa tài nguyên chứa chúng. Bằng chứng có retention riêng; không nên giữ toàn bộ môi trường vô thời hạn chỉ vì một assertion thất bại.

## 3. Mô hình vòng đời fixture và tài nguyên

Fixture thường bao gồm setup, sử dụng và teardown. Cần phân biệt lỗi xảy ra trong setup, lỗi trong test body và lỗi trong teardown vì mỗi tình huống có trạng thái tài nguyên khác nhau.

```text
          Bắt đầu test
               |
               v
        Khởi tạo fixture
               |
        +------+------+
        |             |
     Thành công     Có lỗi giữa setup
        |             |
        v             v
  Đăng ký finalizer  Cleanup phần đã tạo
        |             |
        v             v
   Chạy test body   Báo setup failure
        |
   +----+----+
   |         |
  Pass     Assertion/error
   |         |
   +----+----+
        |
        v
  Thu thập bằng chứng cần giữ
        |
        v
  Chạy cleanup theo LIFO
        |
   +----+----+
   |         |
  Clean    Cleanup failure
   |         |
   v         v
 Kết thúc   Báo lỗi cleanup riêng
```

Sơ đồ mô tả luồng logic. Với process bị kill, mất máy hoặc runner bị hủy cưỡng bức, phần teardown trong process có thể không chạy; cần cleanup cấp test run hoặc sweeper để xử lý tài nguyên còn lại.

## 4. Xử lý setup dở dang trong Python

### 4.1. Dùng `try/finally` cho tài nguyên đơn giản

Với một tài nguyên được cấp phát trong cùng một hàm, đăng ký `finally` ngay sau khi có handle hợp lệ:

```python
resource = create_temporary_resource()
try:
    configure_resource(resource)
    run_assertions(resource)
finally:
    delete_temporary_resource(resource)
```

Nếu `configure_resource` hoặc assertion thất bại, `finally` vẫn được chạy khi luồng điều khiển rời khỏi khối `try` theo cơ chế exception thông thường. Tuy nhiên, nếu `create_temporary_resource()` thất bại trước khi trả về handle, chưa có handle để cleanup. Với API từ xa có thể tạo tài nguyên nhưng timeout trước khi trả lời, cần correlation/idempotency key để truy vấn lại trạng thái thay vì giả định không có tài nguyên.

### 4.2. Dùng `contextlib.ExitStack` cho nhiều tài nguyên

Khi setup tạo nhiều tài nguyên động, `ExitStack` giúp đăng ký callback ngay sau từng bước thành công và tự gọi chúng theo thứ tự ngược khi thoát khỏi context:

```python
from contextlib import ExitStack


def run_test():
    with ExitStack() as stack:
        schema = create_test_schema()
        stack.callback(drop_test_schema, schema)

        container = start_test_container(schema)
        stack.callback(stop_test_container, container.id)

        account = lease_test_account()
        stack.callback(release_test_account, account.lease_id)

        configure_application(container, account)
        assert_payment_flow(container, account)
```

Nếu `start_test_container` thất bại, callback xóa schema đã đăng ký vẫn chạy. Nếu `lease_test_account` thất bại, callback dừng container và xóa schema chạy theo LIFO. Khi test body có assertion thất bại, các callback đã đăng ký vẫn được thực hiện.

Thứ tự đăng ký cần phản ánh phụ thuộc. Trong ví dụ, account được cấp sau container nên được trả trước; container được dừng trước khi xóa schema mà nó sử dụng.

### 4.3. Lưu ý khi một hàm cấp phát thất bại sau khi đã tạo tài nguyên

`ExitStack` chỉ có thể thu hồi những tài nguyên mà code đã nhận diện và đăng ký callback. Nếu API tạo tài nguyên từ xa nhưng client timeout trước khi nhận ID, code không thể cleanup bằng handle chưa biết.

Để xử lý tình huống đó:

- Gửi idempotency key hoặc request ID ổn định khi tạo tài nguyên.
- Gắn run ID/owner label vào tài nguyên ngay trong request tạo.
- Khi timeout, truy vấn lại theo idempotency key hoặc owner label.
- Chỉ cleanup tài nguyên khớp chính xác với run và trạng thái đã xác minh.
- Ghi nhận trường hợp không xác định được kết quả để cleanup cấp run xử lý sau.

Không retry lệnh tạo mù quáng khi chưa biết request đầu đã thành công hay chưa; điều đó có thể tạo nhiều tài nguyên trùng.

## 5. Dùng fixture pytest an toàn khi setup hoặc assertion thất bại

### 5.1. Yield fixture và giới hạn quan trọng

Với pytest, phần code sau `yield` là teardown của fixture. Nó chạy sau khi test sử dụng fixture kết thúc, kể cả khi assertion trong test body thất bại. Tuy nhiên, nếu fixture phát sinh exception trước khi tới `yield`, phần teardown sau `yield` không được chạy.

Ví dụ đơn giản khi mọi bước setup trước `yield` không có tài nguyên trung gian cần thu hồi:

```python
import pytest


@pytest.fixture
def temporary_schema():
    schema = create_test_schema()
    yield schema
    drop_test_schema(schema)
```

Nếu `create_test_schema()` trả về thành công, assertion trong test thất bại vẫn dẫn tới teardown. Nhưng nếu fixture tạo schema, sau đó còn cấu hình user/permission và cấu hình đó lỗi trước `yield`, phần teardown không được chạy. Cần đăng ký finalizer ngay sau khi tạo schema.

### 5.2. Đăng ký `request.addfinalizer` ngay khi tài nguyên được tạo

```python
import pytest


@pytest.fixture
def payment_environment(request):
    schema = create_test_schema()
    request.addfinalizer(lambda: drop_test_schema(schema))

    account = create_test_account()
    request.addfinalizer(lambda: delete_test_account(account.id))

    configure_account_permissions(account, schema)
    return {"schema": schema, "account": account}
```

Nếu `create_test_account` hoặc `configure_account_permissions` thất bại, finalizer của những tài nguyên đã tạo vẫn được pytest gọi. Các finalizer được thực hiện theo thứ tự ngược với thứ tự đăng ký, do đó account được xóa trước schema.

Chỉ đăng ký finalizer sau khi có kết quả cấp phát thành công và handle đủ để thu hồi. Nếu API có thể tạo tài nguyên dù trả timeout, cần cơ chế idempotency/correlation như phần trước.

### 5.3. Kết hợp `yield` với `ExitStack`

Với nhiều tài nguyên, có thể dùng `ExitStack` để gom teardown trong một fixture:

```python
import pytest
from contextlib import ExitStack


@pytest.fixture
def isolated_payment_environment():
    with ExitStack() as stack:
        schema = create_test_schema()
        stack.callback(drop_test_schema, schema)

        queue = create_test_queue()
        stack.callback(delete_test_queue, queue.name)

        account = lease_test_account()
        stack.callback(release_test_account, account.lease_id)

        configure_payment_environment(schema, queue, account)
        yield {
            "schema": schema,
            "queue": queue,
            "account": account,
        }
```

Nếu một bước cấu hình trước `yield` thất bại, khi context `ExitStack` thoát ra, callback đã đăng ký được gọi. Nếu test body thất bại sau `yield`, fixture tiếp tục teardown và thoát context.

### 5.4. Chọn scope fixture phù hợp

Fixture `function` thường phù hợp với dữ liệu cần độc lập cho từng test. Fixture `class`, `module` hoặc `session` giảm thời gian tạo tài nguyên nhưng làm tăng phạm vi chia sẻ và hậu quả nếu trạng thái bị thay đổi.

Trước khi dùng fixture scope rộng, xác định:

- Test có thay đổi trạng thái fixture không?
- Các test có chạy song song trên cùng fixture không?
- Một test thất bại có làm fixture không còn hợp lệ cho test tiếp theo không?
- Có thể reset trạng thái giữa các test mà không ảnh hưởng test khác không?
- Nếu fixture setup thất bại, ai chịu trách nhiệm thu hồi tài nguyên đã tạo?

Không dùng fixture `session` chứa tài khoản hoặc database có thể bị test thay đổi nếu không có cơ chế phân vùng/reset rõ ràng.

## 6. Cleanup trong các ngôn ngữ và framework khác

Nguyên tắc chung là dùng cơ chế quản lý vòng đời của ngôn ngữ/framework, đồng thời đăng ký cleanup ngay sau khi acquire.

### 6.1. Java: `try-with-resources` và `AutoCloseable`

```java
try (TestContainer container = TestContainer.start();
     TestAccount account = TestAccount.lease()) {
    configure(container, account);
    assertPaymentFlow(container, account);
}
```

Các đối tượng `AutoCloseable` được đóng theo thứ tự ngược khi rời khỏi khối `try`, kể cả khi assertion ném exception. Cần triển khai `close()` idempotent và chỉ giải phóng tài nguyên mà instance sở hữu.

Nếu setup của constructor tạo tài nguyên rồi ném exception trước khi đối tượng được trả về, `try-with-resources` không có instance để gọi `close()`. Constructor hoặc factory cần tự rollback phần đã tạo khi thất bại, hoặc dùng factory/holder đăng ký cleanup sau mỗi bước cấp phát.

### 6.2. JavaScript/TypeScript: `try/finally`

```typescript
const environment = await createEnvironment();
try {
  await configureEnvironment(environment);
  await expectPaymentFlow(environment).toPass();
} finally {
  await environment.dispose();
}
```

Nếu tạo nhiều tài nguyên riêng rẽ, dùng một danh sách disposer và gọi theo thứ tự ngược. Đảm bảo `dispose()` chờ hoàn tất cleanup bất đồng bộ; không khởi chạy promise cleanup rồi bỏ quên.

### 6.3. JUnit: lifecycle callback và extension

JUnit cung cấp `@AfterEach`, `@AfterAll` và extension callbacks. Dùng `@AfterEach` cho tài nguyên theo test; extension có thể quản lý acquire/release chung và lưu trạng thái theo test context. Tuy nhiên, teardown callback không thể bảo đảm chạy khi JVM hoặc agent bị kill cưỡng bức. Tài nguyên từ xa vẫn cần TTL hoặc cleanup cấp run.

Không đặt toàn bộ cleanup vào một phương thức `@AfterAll` nếu mỗi test cần trạng thái riêng. Phạm vi lifecycle phải khớp với phạm vi sở hữu tài nguyên.

## 7. Xử lý lỗi cleanup mà không che lỗi assertion gốc

Cleanup cũng có thể thất bại: database không kết nối, API xóa timeout, quyền bị thu hồi hoặc tài nguyên đã được người khác thay đổi. Cần phân biệt lỗi gốc và lỗi cleanup.

### 7.1. Không nuốt exception

Mẫu sau rất nguy hiểm:

```python
try:
    run_test()
finally:
    try:
        cleanup()
    except Exception:
        pass
```

Nó làm mất thông tin rằng cleanup thất bại và có thể để lại tài nguyên mồ côi. Ngược lại, nếu cleanup ném exception mới mà framework chỉ hiển thị exception cuối, lỗi cleanup có thể che mất assertion ban đầu.

### 7.2. Ghi nhận cả hai lỗi

Với code điều phối riêng, có thể bắt lỗi gốc, chạy cleanup, rồi tổng hợp cả hai lỗi:

```python
def run_with_cleanup(action, cleanup):
    primary_error = None
    cleanup_error = None

    try:
        action()
    except BaseException as exc:
        primary_error = exc

    try:
        cleanup()
    except BaseException as exc:
        cleanup_error = exc

    if primary_error and cleanup_error:
        raise BaseExceptionGroup(
            "Test execution and cleanup both failed",
            [primary_error, cleanup_error],
        )
    if primary_error:
        raise primary_error
    if cleanup_error:
        raise cleanup_error
```

Ví dụ dùng `BaseExceptionGroup` yêu cầu Python 3.11 trở lên và giữ được cả exception hệ thống nếu chúng xuất hiện cùng lỗi cleanup. Trong code thực tế, cần cân nhắc chính sách xử lý `KeyboardInterrupt` và `SystemExit`; không nên chuyển chúng thành lỗi test thông thường. Với pytest, có thể để framework báo riêng lỗi test và lỗi teardown, miễn là log/fixture không nuốt một trong hai.

### 7.3. Phân loại kết quả thực thi và cleanup

Nên báo cáo hai trạng thái riêng:

| Test execution | Cleanup | Kết quả cần thể hiện |
|---|---|---|
| Pass | Pass | Test pass, tài nguyên đã sạch. |
| Fail | Pass | Test fail do assertion/lỗi thực thi; cleanup hoàn tất. |
| Pass | Fail | Test body pass nhưng cleanup fail; môi trường cần được xử lý trước khi tái sử dụng. |
| Fail | Fail | Giữ lỗi test gốc và lỗi cleanup riêng; đánh dấu tài nguyên có thể còn tồn tại. |
| Setup fail | Pass | Setup không hoàn tất; phần tài nguyên đã tạo được thu hồi. |
| Setup fail | Fail | Setup fail và cleanup chưa hoàn tất; cần cleanup cấp run hoặc điều tra. |

Không đánh dấu test run sạch nếu còn tài nguyên chưa xác minh. Có thể giữ trạng thái `CLEANUP_FAILED` hoặc `RETAINED_FOR_INVESTIGATION` kèm owner và thời hạn.

## 8. Cleanup phải an toàn khi retry và khi tài nguyên không tồn tại

Một thao tác cleanup tốt xử lý được cả hai trường hợp: tài nguyên vẫn tồn tại và tài nguyên đã được thu hồi bởi lần chạy trước. Điều này giúp retry sau timeout mà không cần người vận hành đoán trạng thái.

Ví dụ pseudocode:

```python
def delete_owned_resource(resource_id, run_id):
    resource = find_resource(resource_id)

    if resource is None:
        return "already-absent"

    if resource.owner_run_id != run_id:
        raise OwnershipError("Resource is not owned by this test run")

    if resource.is_in_use:
        raise ResourceBusyError("Resource is still in use")

    delete_resource(resource_id)
    return "deleted"
```

Không coi lỗi `not found` là lỗi nghiêm trọng nếu trạng thái đích là tài nguyên không còn tồn tại. Nhưng lỗi ownership mismatch phải dừng cleanup; tuyệt đối không tiếp tục xóa theo ID gần giống hoặc tên prefix rộng hơn.

Với API từ xa, truyền idempotency key khi tạo tài nguyên và lưu resource ID ngay khi nhận được. Nếu timeout, truy vấn lại theo key/owner label trước khi thử tạo mới. Với account pool, chỉ trả lease sau khi reset trạng thái và xác minh thành công.

## 9. Cleanup tài nguyên nhiều lớp và theo thứ tự phụ thuộc

Một fixture tích hợp có thể cấp phát nhiều loại tài nguyên. Cần lập dependency graph để xác định thứ tự teardown.

Ví dụ một test thanh toán:

1. Tạo database schema.
2. Tạo queue và subscription.
3. Khởi chạy service/container kết nối database và queue.
4. Lease tài khoản kiểm thử.
5. Tạo browser context hoặc API client.
6. Chạy test và thu thập kết quả.

Thứ tự cleanup hợp lý thường là:

1. Đóng browser context/API client và ngăn thao tác mới.
2. Thu hồi session hoặc account lease sau khi xác nhận không còn request.
3. Dừng service/container và consumer.
4. Xử lý message/job thuộc run.
5. Xóa queue/subscription.
6. Xóa database schema sau khi service đã dừng.
7. Xóa file tạm nhưng giữ lại evidence cần lưu.

Thứ tự chính xác phụ thuộc hệ thống. Ví dụ, nếu cần đọc log từ container sau khi dừng, phải thu thập log trước khi xóa container. Nếu cần chờ consumer hoàn tất message trước khi xóa queue, bước drain phải diễn ra trước teardown queue.

Nên mô tả rõ dependency và điều kiện hoàn tất của từng bước thay vì chỉ dựa vào thứ tự dòng code.

## 10. Lưu bằng chứng và quản lý tài nguyên còn sót

Khi assertion thất bại, dữ liệu và tài nguyên đôi khi là bằng chứng quan trọng. Không nên xóa ngay mọi thứ trước khi xác định cần giữ gì để điều tra.

### 10.1. Chọn bằng chứng cần giữ

Có thể giữ:

- Test ID, run ID, worker ID và phiên bản build.
- Assertion message, stack trace và log đã redact.
- Screenshot, browser trace, request/response đã loại bỏ secret.
- ID của record hoặc resource liên quan, không nhất thiết giữ toàn bộ dữ liệu.
- Snapshot trạng thái cần thiết và thời điểm thu thập.
- Defect ID hoặc liên kết điều tra.

Không giữ token, password, cookie, dữ liệu production hoặc thông tin cá nhân không cần thiết. Bằng chứng cần lưu ở vùng có quyền truy cập và retention được quản lý.

### 10.2. Đánh dấu tài nguyên cần giữ để điều tra

Nếu cần giữ một tài nguyên như database schema hoặc container để tái hiện lỗi, đánh dấu rõ owner, lý do, người phụ trách và thời hạn hết hạn. Không giữ cả namespace hoặc account pool nếu chỉ cần một snapshot hoặc log.

Trạng thái có thể là `RETAINED_FOR_INVESTIGATION`. Khi hết thời hạn, cleanup job phải kiểm tra trạng thái và quyết định đã được ghi nhận trước khi thu hồi.

### 10.3. Cleanup cấp run là lớp dự phòng

Teardown trong process không chạy được nếu runner bị kill, máy mất điện hoặc job bị hủy cưỡng bức. Vì vậy, mỗi tài nguyên từ xa cần có owner/run ID và TTL. Cleanup cấp run hoặc sweeper định kỳ tìm tài nguyên quá hạn, xác nhận run không còn hoạt động rồi thu hồi đúng phạm vi.

Sweeper cần hỗ trợ dry-run, kiểm tra lease/heartbeat, owner guard và audit log. Không xóa tài nguyên chỉ dựa trên tuổi hoặc tiền tố tên.

## 11. Ví dụ: setup tạo một phần tài nguyên rồi thất bại

Giả sử fixture cần tạo schema, queue và tài khoản để kiểm thử callback thanh toán. Schema và queue được tạo thành công, nhưng API cấp account timeout.

Nếu code chỉ có một teardown ở cuối fixture sau khi toàn bộ setup hoàn tất, pytest có thể không gọi teardown vì fixture chưa tới `yield`. Cách xử lý tốt hơn là đăng ký callback ngay sau khi từng tài nguyên được tạo:

```python
import pytest
from contextlib import ExitStack


@pytest.fixture
def payment_dependencies():
    with ExitStack() as stack:
        schema = create_test_schema()
        stack.callback(drop_test_schema, schema)

        queue = create_test_queue()
        stack.callback(delete_test_queue, queue.name)

        account = create_test_account_with_idempotency_key(
            "run-1842-worker-01-payment-account"
        )
        stack.callback(delete_test_account, account.id)

        configure_callback(schema, queue, account)
        yield schema, queue, account
```

Trong tình huống account API timeout, hàm tạo account cần truy vấn lại theo idempotency key để xác định account đã được tạo hay chưa. Nếu tìm thấy account thuộc đúng run, trả handle để đăng ký callback; nếu không xác định được trạng thái, ghi cleanup task theo correlation key và để quy trình cấp run xử lý. Không gửi lại lệnh tạo account với key mới ngay lập tức.

Nếu assertion trong test body thất bại, `ExitStack` thu hồi account, queue và schema theo thứ tự ngược. Nếu `configure_callback` thất bại trước `yield`, các callback đã đăng ký vẫn chạy khi context thoát.

## 12. Kiểm thử chính cơ chế cleanup

Cleanup là code vận hành quan trọng, cần có kiểm thử riêng để chứng minh các đường thất bại được xử lý.

### 12.1. Các tình huống cần kiểm tra

- Assertion thất bại sau khi fixture đã khởi tạo đầy đủ.
- Mỗi bước setup lần lượt thất bại sau khi tài nguyên trước đó đã được tạo.
- API tạo tài nguyên timeout nhưng tài nguyên thực tế đã được tạo từ xa.
- Cleanup được gọi hai lần liên tiếp.
- Tài nguyên đã bị xóa trước khi cleanup chạy.
- Tài nguyên thuộc run khác được đưa nhầm vào cleanup request.
- Cleanup một tài nguyên thất bại nhưng các callback khác vẫn được thử theo chính sách.
- Runner bị hủy và cleanup cấp run/sweeper phải thu hồi phần còn lại.
- Bằng chứng được upload thành công trước khi resource chứa nó bị xóa.

### 12.2. Kiểm tra thứ tự và số lần cleanup

Có thể dùng fake resource để xác nhận cleanup được đăng ký ngay sau acquire và chạy LIFO:

```python
from contextlib import ExitStack


def test_cleanup_runs_in_reverse_acquisition_order():
    events = []

    with ExitStack() as stack:
        events.append("create-schema")
        stack.callback(events.append, "drop-schema")

        events.append("start-container")
        stack.callback(events.append, "stop-container")

        events.append("lease-account")
        stack.callback(events.append, "release-account")

    assert events == [
        "create-schema",
        "start-container",
        "lease-account",
        "release-account",
        "stop-container",
        "drop-schema",
    ]
```

Nên có thêm test mô phỏng exception sau từng bước setup và xác nhận mọi callback đã đăng ký đều được gọi. Với cleanup từ xa, kiểm tra ownership guard, idempotency và trạng thái ledger thay vì chỉ mock hàm xóa.

### 12.3. Không để test cleanup làm mất lỗi cần phát hiện

Khi cố tình làm cleanup thất bại, test phải xác nhận lỗi cleanup được ghi nhận và run không bị đánh dấu `CLEANED`. Khi assertion và cleanup cùng thất bại, cả hai lỗi cần xuất hiện trong báo cáo hoặc log có cấu trúc.

## 13. Checklist trước khi đưa fixture vào sử dụng

- [ ] Mỗi tài nguyên có owner/run ID hoặc lease ID rõ ràng.
- [ ] Cleanup được đăng ký ngay sau khi tài nguyên tạo thành công.
- [ ] Setup thất bại ở từng bước vẫn thu hồi được các tài nguyên đã tạo trước đó.
- [ ] Cleanup chạy theo thứ tự ngược phù hợp với quan hệ phụ thuộc.
- [ ] Cleanup idempotent và xử lý an toàn trường hợp tài nguyên đã không còn.
- [ ] Ownership guard ngăn xóa tài nguyên của run/worker khác.
- [ ] Assertion failure không làm bỏ qua teardown.
- [ ] Cleanup failure không bị nuốt và không che lỗi gốc.
- [ ] Bằng chứng cần giữ được thu thập trước khi xóa tài nguyên.
- [ ] Tài nguyên giữ để điều tra có owner, lý do và expiry.
- [ ] Có cleanup cấp run/TTL cho trường hợp process bị kill.
- [ ] Có test cho setup partial failure, assertion failure, retry và ownership mismatch.
- [ ] Báo cáo tách test result và cleanup result.

## 14. Duy trì cleanup khi test suite thay đổi

Khi thêm fixture hoặc tài nguyên mới, review cần xem cả setup và teardown. Mọi API tạo tài nguyên phải có cách truy vấn lại sau timeout, định danh ownership và thao tác thu hồi tương ứng. Khi thay đổi dependency, cập nhật thứ tự cleanup để không xóa tài nguyên mà một service vẫn đang sử dụng.

Theo dõi tỷ lệ cleanup failure, số tài nguyên tồn dư, thời gian teardown và số lần setup dở dang. Nếu một test thường xuyên để lại tài nguyên, không chỉ tăng thời gian chờ hoặc thêm retry; hãy xác định bước cấp phát nào không đăng ký cleanup, thao tác nào không idempotent hoặc lease nào không được thu hồi.

Cleanup đáng tin cậy giúp test thất bại mà môi trường vẫn có thể được đưa về trạng thái kiểm soát. Khi finalizer được đăng ký đúng lúc, thứ tự thu hồi rõ ràng, lỗi được báo cáo đầy đủ và cleanup cấp run có thể xử lý phần còn sót, nhóm có thể chạy test song song mà không để một assertion lỗi làm hỏng những lần chạy khác.
