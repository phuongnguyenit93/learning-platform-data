# Kiểm chứng cleanup không che mất lỗi ban đầu

Một test có thể phát hiện đúng lỗi của sản phẩm nhưng vẫn để lại dữ liệu hoặc tài nguyên tạm trong môi trường. Vì vậy, test suite thường dùng fixture, teardown hoặc finalizer để xóa bản ghi, đóng kết nối, dừng container, thu hồi tài khoản và giải phóng tài nguyên sau khi chạy. Những bước này rất cần thiết, nhưng chính chúng cũng có thể thất bại.

Một tình huống nguy hiểm xảy ra khi test gặp lỗi ban đầu, sau đó cleanup tiếp tục phát sinh lỗi và làm báo cáo chỉ hiển thị lỗi cleanup. Người điều tra có thể mất dấu nguyên nhân khiến test thất bại. Tình huống ngược lại cũng có thể xảy ra: cleanup bị bỏ qua hoặc lỗi cleanup bị nuốt, khiến test báo thành công trong khi môi trường còn dữ liệu rác hoặc tài nguyên bị rò rỉ.

**Cleanup không che mất lỗi ban đầu** nghĩa là hệ thống phải giữ được cả kết quả của phần kiểm thử và kết quả của quá trình dọn dẹp. Nếu cả hai cùng lỗi, báo cáo phải thể hiện cả hai với ngữ cảnh và bằng chứng riêng. Nếu test thành công nhưng cleanup thất bại, lần chạy vẫn phải báo lỗi vận hành hoặc trạng thái không hoàn tất theo chính sách. Nếu test thất bại nhưng cleanup thành công, lỗi test ban đầu phải được giữ nguyên.

Bài học này trình bày cách thiết kế vòng đời fixture và tài nguyên, tổ chức teardown an toàn, giữ lỗi chính và lỗi phụ, xử lý setup thất bại một phần, kiểm chứng cleanup và tích hợp vào CI/CD để kết quả có thể tái lập và truy vết.

Sau bài học, người học có thể:

- Phân biệt setup, fixture, teardown, finalizer và cleanup.
- Giải thích cách lỗi cleanup có thể che hoặc làm mất thông tin lỗi ban đầu.
- Thiết kế cleanup có tính idempotent và chỉ tác động lên tài nguyên do test sở hữu.
- Đăng ký cleanup ngay sau khi tạo tài nguyên, kể cả khi setup chưa hoàn tất.
- Giữ riêng lỗi trong pha test và pha teardown trong báo cáo.
- Tổng hợp lỗi chính và lỗi cleanup khi một thao tác quản lý tài nguyên tự điều phối cả hai.
- Xác minh cleanup thực sự hoàn tất và không để lại tài nguyên rác.
- Quản lý timeout, retry, chạy song song và bằng chứng trong CI/CD.

## 1. Vòng đời fixture và tài nguyên kiểm thử

### 1.1. Các pha trong một test

Một test có thể sử dụng tài nguyên bên ngoài như bản ghi database, tài khoản, bucket, queue, container, file tạm hoặc server giả lập. Vòng đời thường có các pha:

1. **Setup:** tạo hoặc chuẩn bị trạng thái ban đầu.
2. **Execution:** chạy hành vi cần kiểm tra và xác nhận kết quả.
3. **Teardown:** giải phóng tài nguyên hoặc khôi phục trạng thái.
4. **Verification:** xác nhận tài nguyên đã được dọn dẹp theo yêu cầu.

Fixture là cơ chế đóng gói setup và teardown để nhiều test dùng chung cách chuẩn bị tài nguyên. Finalizer là hành động được đăng ký để chạy khi vòng đời test hoặc fixture kết thúc. Cleanup là công việc thực tế như xóa bản ghi, đóng file hoặc dừng service.

Không nên coi việc gọi hàm xóa là bằng chứng cleanup đã thành công. Cần xác nhận trạng thái sau cleanup, ví dụ truy vấn không còn bản ghi, container đã dừng hoặc kết nối đã đóng.

### 1.2. Lỗi có thể xảy ra ở từng pha

| Pha | Ví dụ lỗi | Tác động |
|---|---|---|
| Setup | Không tạo được tài khoản hoặc database tạm | Test chưa thể chạy; có thể đã tạo một phần tài nguyên |
| Execution | Assertion thất bại hoặc API trả kết quả sai | Có lỗi cần điều tra ở sản phẩm hoặc test |
| Teardown | Xóa bản ghi thất bại, đóng kết nối timeout | Tài nguyên còn tồn tại; môi trường có thể bị bẩn |
| Verification | Cleanup trả thành công nhưng tài nguyên vẫn còn | Lần chạy có vẻ sạch nhưng trạng thái thực tế chưa được khôi phục |

Một test run có thể có nhiều lỗi cùng lúc. Ví dụ, assertion phát hiện số dư sai, trong khi API xóa tài khoản test trả lỗi do dịch vụ phụ thuộc không sẵn sàng. Cả hai thông tin đều quan trọng: lỗi số dư là phát hiện kiểm thử; lỗi xóa tài khoản là vấn đề cleanup cần được xử lý riêng.

### 1.3. Phân biệt lỗi chính và lỗi cleanup

Trong bài học này:

- **Lỗi chính (primary failure):** lỗi xảy ra trong thao tác mà test đang xác minh, thường là assertion, exception của ứng dụng hoặc lỗi thực thi test.
- **Lỗi cleanup (cleanup failure):** lỗi xảy ra khi giải phóng hoặc khôi phục tài nguyên.
- **Lỗi setup (setup failure):** lỗi trong quá trình chuẩn bị tài nguyên.
- **Lỗi verification:** cleanup đã chạy nhưng kiểm tra hậu điều kiện không đạt.

Thuật ngữ primary failure mô tả thứ tự và mục tiêu điều tra, không có nghĩa lỗi cleanup luôn ít nghiêm trọng hơn. Cleanup có thể gây rò rỉ dữ liệu, chi phí hoặc ảnh hưởng test khác. Hệ thống cần giữ cả hai lỗi và phân loại tác động riêng.

## 2. Vì sao cleanup có thể che mất lỗi ban đầu?

### 2.1. Exception trong finally có thể thay thế exception trước đó

Trong nhiều ngôn ngữ, nếu phần test phát sinh exception rồi khối `finally` tiếp tục phát sinh exception khác, exception từ cleanup có thể trở thành lỗi nổi bật mà người đọc thấy đầu tiên.

Ví dụ Python:

```python
try:
    assert actual_balance == expected_balance
finally:
    delete_test_account(account_id)  # Nếu lệnh này lỗi, traceback có thể tập trung vào cleanup
```

Đoạn code này vẫn cố gắng chạy cleanup, nhưng nếu thao tác xóa cũng phát sinh exception thì cách biểu diễn kết quả có thể khiến lỗi assertion khó nhận ra. Không nên kết luận rằng `finally` tự động bảo toàn đầy đủ mọi lỗi.

### 2.2. Nuốt lỗi cleanup làm test báo sai trạng thái

Một cách xử lý khác là bỏ qua mọi exception:

```python
try:
    delete_test_account(account_id)
except Exception:
    pass
```

Cách này làm mất bằng chứng rằng tài nguyên chưa được dọn dẹp. Test có thể được báo PASS dù tài khoản, dữ liệu hoặc container vẫn còn tồn tại. Nếu cleanup là điều kiện của tính độc lập giữa các test, lỗi bị nuốt có thể làm các lần chạy sau thất bại ngẫu nhiên.

### 2.3. Chỉ ghi log rồi tiếp tục cũng chưa đủ

Ghi log cleanup error có ích, nhưng nếu framework vẫn đánh dấu test PASS và không có trạng thái riêng cho teardown thì người xem báo cáo có thể bỏ qua lỗi. Cleanup failure cần được đưa vào kết quả test run hoặc một trạng thái vận hành được theo dõi.

### 2.4. Nhiều cleanup cùng thất bại

Một test có thể tạo nhiều tài nguyên: database record, file tạm, queue subscription và container. Nếu cleanup dừng ngay ở hành động đầu tiên bị lỗi, những tài nguyên sau có thể không được giải phóng.

Cần chạy các cleanup độc lập theo thứ tự ngược với thứ tự tạo, thu thập mọi lỗi và báo cáo chúng. Tuy nhiên, không nên tiếp tục cleanup nếu hành động sau có thể gây hại vì tài nguyên nền chưa được giải phóng; khi đó phải đánh dấu phụ thuộc và dừng an toàn.

## 3. Nguyên tắc thiết kế cleanup đáng tin cậy

### 3.1. Đăng ký cleanup ngay sau khi tạo tài nguyên

Đừng đợi tới khi toàn bộ setup hoàn tất mới đăng ký teardown. Nếu setup tạo được database nhưng thất bại khi tạo tài khoản, database tạm vẫn cần được dọn.

Quy tắc thực hành:

- Tạo một tài nguyên.
- Ngay sau khi nhận được định danh tài nguyên, đăng ký hành động cleanup.
- Tiếp tục tạo tài nguyên kế tiếp.
- Nếu setup dừng giữa chừng, các cleanup đã đăng ký vẫn có thể chạy.

Nếu thao tác tạo tài nguyên có thể tạo một phần rồi timeout trước khi trả về ID, cần dùng correlation ID hoặc namespace theo run để tìm và xử lý tài nguyên mồ côi. Không xóa theo một điều kiện rộng có thể ảnh hưởng tài nguyên của người khác.

### 3.2. Cleanup phải có tính idempotent

Idempotent nghĩa là chạy một hoặc nhiều lần vẫn đưa hệ thống về cùng trạng thái mong muốn. Ví dụ, xóa một bản ghi đã không còn tồn tại có thể được xem là thành công nếu hợp đồng cleanup quy định rõ trạng thái đó.

Một cleanup tốt cần xác định:

- Tài nguyên đã tồn tại hay chưa.
- Tài nguyên có thuộc lần chạy hiện tại không.
- Tài nguyên đã được xóa hoặc đóng trước đó chưa.
- Trạng thái nào được xem là hoàn tất.
- Khi lỗi tạm thời xảy ra, có được retry không và giới hạn bao nhiêu lần.

Không được coi mọi lỗi “not found” hay “conflict” là thành công theo mặc định. Cần phân biệt trạng thái đã dọn xong với việc xóa nhầm ID, sai quyền hoặc tài nguyên không thuộc sở hữu của test.

### 3.3. Chỉ cleanup tài nguyên thuộc quyền sở hữu của test

Đặt định danh tài nguyên theo run, case và worker, ví dụ:

```text
test-resource/<run-id>/<case-id>/<worker-id>
```

Gắn nhãn hoặc metadata để xác định owner, thời điểm tạo và thời hạn. Cleanup chỉ được tác động tới tài nguyên có owner phù hợp. Không dùng lệnh xóa toàn bộ dữ liệu trong một tenant hoặc namespace dùng chung chỉ vì test cần làm sạch.

Với tài nguyên chia sẻ, cần có quy tắc đồng bộ, lease hoặc cơ chế tham chiếu để tránh một test xóa tài nguyên mà test khác đang sử dụng.

### 3.4. Dọn dẹp theo thứ tự phụ thuộc

Nếu tài nguyên A phụ thuộc vào B, hãy dừng hoặc xóa A trước khi giải phóng B. Ví dụ:

1. Dừng worker đang xử lý.
2. Xóa subscription hoặc queue consumer.
3. Xóa message hoặc dữ liệu test.
4. Đóng kết nối.
5. Giải phóng container hoặc database tạm.

Thứ tự cụ thể tùy kiến trúc. Ghi lại quan hệ phụ thuộc để cleanup không xóa nền tảng trước khi tài nguyên con đã dừng.

### 3.5. Không để cleanup làm thay đổi bằng chứng

Nếu test thất bại, dữ liệu và log cần thiết có thể phải được giữ lại để điều tra. Cleanup nên phân biệt:

- Tài nguyên tạm có thể xóa ngay.
- Dữ liệu liên quan trực tiếp đến lỗi cần chụp bằng chứng trước khi xóa.
- Tài nguyên cần giữ theo chính sách retention hoặc phục vụ điều tra.
- Tài nguyên có thể xóa nhưng cần lưu ID và trạng thái cuối.

Không nên giữ toàn bộ dữ liệu thất bại vô thời hạn. Hãy chụp bằng chứng cần thiết, che dữ liệu nhạy cảm và đặt thời hạn cho tài nguyên được giữ lại.

## 4. Giữ lỗi ban đầu và lỗi cleanup trong cùng kết quả

Mục tiêu là không mất thông tin ở cả hai phía. Cách thực hiện phụ thuộc framework, nhưng cần duy trì một số nguyên tắc chung.

### 4.1. Khi test và cleanup là hai pha riêng

Nếu framework quản lý teardown riêng, hãy để framework ghi nhận kết quả của từng pha. Không bắt exception của test rồi chuyển thành PASS. Không nuốt exception trong teardown.

Với pytest, một fixture dùng `yield` có thể viết như sau:

```python
import pytest

@pytest.fixture
def test_order(api):
    order = api.create_order()
    yield order
    api.delete_order(order.id)
```

Phần trước `yield` là setup; phần sau `yield` là teardown. Pytest báo cáo pha gọi test (call) và pha teardown riêng. Nếu assertion trong test thất bại và việc xóa đơn hàng cũng thất bại, báo cáo có thể thể hiện lỗi ở cả hai pha thay vì buộc người viết fixture phải tự đổi lỗi test thành một kết quả khác.

Cần xác minh reporter hoặc plugin CI đang sử dụng có giữ cả call failure và teardown error trong artifact tổng hợp hay không. Một báo cáo rút gọn chỉ hiện dòng cuối cùng có thể làm mất thông tin dù runner đã ghi nhận hai pha.

### 4.2. Đăng ký finalizer ngay sau khi tạo tài nguyên

Với pytest, có thể đăng ký finalizer ngay khi đã tạo được tài nguyên:

```python
import pytest

@pytest.fixture
def test_account(request, account_api):
    account = account_api.create_account()

    def cleanup():
        response = account_api.delete_account(account.id)
        if response.status_code not in (204, 404):
            raise RuntimeError(
                f"cleanup failed for test account {account.id}: "
                f"HTTP {response.status_code}"
            )

    request.addfinalizer(cleanup)
    return account
```

Trong ví dụ, HTTP 404 được xem là trạng thái đã không còn tài nguyên theo hợp đồng minh họa; hệ thống thực tế phải xác định rõ mã nào biểu thị cleanup hoàn tất. Nếu tạo account thành công rồi một fixture setup khác thất bại, finalizer đã đăng ký vẫn có thể chạy.

Nếu lệnh tạo account timeout trước khi trả về ID, đoạn code không có ID để đăng ký cleanup. Hãy tạo tài nguyên với nhãn duy nhất theo run ID, sau đó có cơ chế tìm tài nguyên theo nhãn trong vùng sở hữu của test.

### 4.3. Khi một helper tự điều phối cả thao tác và cleanup

Có trường hợp test runner hoặc helper tự quản lý cả thực thi và cleanup trong cùng một hàm. Khi đó, nếu cả hai cùng lỗi, có thể gom hai exception thành một nhóm thay vì để lỗi sau thay thế lỗi trước.

Ví dụ với Python 3.11 trở lên:

```python
def run_with_cleanup(operation, cleanup):
    try:
        operation()
    except BaseException as primary_error:
        try:
            cleanup()
        except BaseException as cleanup_error:
            raise BaseExceptionGroup(
                "operation and cleanup both failed",
                [primary_error, cleanup_error],
            ) from None
        raise
    else:
        cleanup()
```

Hành vi của helper:

- Operation lỗi, cleanup thành công: giữ và phát lại lỗi operation.
- Operation thành công, cleanup lỗi: phát sinh lỗi cleanup để run không bị coi là hoàn tất sạch.
- Cả operation và cleanup cùng lỗi: phát ra nhóm chứa cả hai lỗi.
- Cả hai thành công: hàm kết thúc bình thường.

Đây là ví dụ tối giản. Trong mã sản phẩm, cần bổ sung metadata run/case, log có cấu trúc và xử lý timeout phù hợp. Việc bắt `BaseException` ở đây nhằm đảm bảo cleanup được thử ngay cả khi luồng thực thi bị ngắt; không nên dùng nó để nuốt hoặc bỏ qua lỗi. Nếu không cần xử lý các tín hiệu như KeyboardInterrupt, có thể giới hạn phạm vi bắt lỗi theo chính sách của ứng dụng.

### 4.4. Không dùng cleanup để sửa trạng thái test

Không nên viết logic kiểu: nếu test fail thì cleanup thành công sẽ đổi kết quả thành pass. Cleanup là một pha độc lập. Nó chỉ xác nhận tài nguyên đã được giải phóng, không thay đổi kết quả kiểm tra hành vi.

Tương tự, cleanup fail không chứng minh assertion ban đầu sai. Báo cáo phải giữ hai kết luận riêng để nhóm có thể xử lý đúng owner.

## 5. Xử lý setup thất bại một phần

Một trong những trường hợp dễ bị bỏ sót là setup tạo được một số tài nguyên rồi dừng trước khi fixture sẵn sàng trả về cho test.

Ví dụ, test cần:

1. Tạo tenant tạm.
2. Tạo user trong tenant.
3. Tạo đơn hàng.
4. Gắn subscription để nhận sự kiện.

Nếu bước 3 thất bại, tenant và user đã được tạo vẫn cần cleanup. Nếu chỉ dùng teardown sau khi test bắt đầu, một phần tài nguyên có thể bị bỏ lại.

### 5.1. Mẫu đăng ký từng cleanup

```python
import pytest

@pytest.fixture
def checkout_context(request, api):
    tenant = api.create_tenant()
    request.addfinalizer(lambda: api.delete_tenant(tenant.id))

    user = api.create_user(tenant_id=tenant.id)
    request.addfinalizer(lambda: api.delete_user(user.id))

    order = api.create_order(user_id=user.id)
    request.addfinalizer(lambda: api.delete_order(order.id))

    return {
        "tenant": tenant,
        "user": user,
        "order": order,
    }
```

Finalizer được đăng ký ngay sau từng thao tác tạo thành công. Pytest chạy finalizer theo thứ tự ngược với thứ tự đăng ký, nên đơn hàng được xóa trước user và tenant. Thứ tự này phù hợp với quan hệ phụ thuộc trong ví dụ.

Trong thực tế, mỗi cleanup cần kiểm tra kết quả và chỉ xóa tài nguyên thuộc lần chạy. Nếu một tài nguyên có thể được tạo một phần trước khi API trả lỗi, cần thêm cơ chế tìm theo nhãn hoặc correlation ID.

### 5.2. Dùng stack quản lý tài nguyên

Khi có nhiều loại tài nguyên, một resource stack có thể giúp tập trung quản lý thứ tự teardown. Mỗi tài nguyên được đăng ký với callback ngay sau khi tạo. Khi stack đóng, callback được gọi theo thứ tự ngược.

Có thể dùng `contextlib.ExitStack` trong Python để quản lý nhiều context manager hoặc callback. Tuy nhiên, cần hiểu cách thư viện xử lý exception trong callback và cách framework báo cáo lỗi. Nếu yêu cầu là thu thập mọi cleanup failure và kết hợp với lỗi chính, hãy dùng một cleanup coordinator có kiểm soát lỗi rõ ràng thay vì giả định mọi stack tự động tổng hợp tất cả exception theo cách mong muốn.

### 5.3. Tạo tài nguyên với nhãn truy vết

Một tài nguyên nên mang metadata:

- Run ID.
- Test ID hoặc Case ID.
- Worker ID.
- Thời điểm tạo.
- Owner hoặc namespace.
- TTL hoặc thời hạn dự kiến.
- Mục đích tạo tài nguyên.

Nếu setup timeout hoặc runner bị dừng đột ngột, một job thu hồi tài nguyên mồ côi có thể tìm các tài nguyên quá hạn theo nhãn. Job thu hồi phải áp dụng đúng phạm vi và policy, không xóa tài nguyên chỉ vì nó có tên giống mẫu.

## 6. Kiểm chứng cleanup thực sự hoàn tất

Cleanup trả về không lỗi chưa chắc trạng thái đã sạch. Cần xác minh hậu điều kiện phù hợp với loại tài nguyên.

| Tài nguyên | Hành động cleanup | Cách xác minh |
|---|---|---|
| Database record | Xóa bản ghi | Truy vấn theo ID và xác nhận không còn |
| Tài khoản test | Vô hiệu hóa hoặc xóa | Kiểm tra trạng thái và khả năng đăng nhập |
| File tạm | Xóa file | Kiểm tra file không còn và handle đã đóng |
| Container | Stop và remove | Kiểm tra container không còn chạy hoặc đã bị xóa |
| Queue subscription | Unsubscribe | Kiểm tra consumer/subscription không còn hoạt động |
| Port hoặc server tạm | Stop server, đóng socket | Kiểm tra process và port đã giải phóng |
| Cloud resource | Xóa resource | Kiểm tra trạng thái cuối từ API/control plane |
| Lock hoặc lease | Release | Xác nhận lease không còn thuộc worker cũ |

### 6.1. Phân biệt trạng thái cleanup

Có thể dùng các trạng thái:

- `CLEANED`: tài nguyên đã được giải phóng và hậu điều kiện đạt.
- `ALREADY_ABSENT`: tài nguyên không còn tồn tại và đây là trạng thái hợp lệ theo hợp đồng.
- `CLEANUP_FAILED`: hành động cleanup thất bại.
- `VERIFICATION_FAILED`: hành động trả thành công nhưng hậu điều kiện không đạt.
- `SKIPPED`: cleanup không được thực hiện vì lý do đã ghi nhận.
- `NOT_REQUIRED`: test không tạo tài nguyên cần dọn.

Không gộp `CLEANUP_FAILED`, `VERIFICATION_FAILED` hoặc `SKIPPED` thành `CLEANED`. Nếu một tài nguyên được giữ lại có chủ đích để điều tra, cần ghi owner, lý do và thời hạn thay vì đánh dấu đã cleanup.

### 6.2. Cleanup có retry giới hạn

Một số lỗi cleanup có thể tạm thời, ví dụ API quản lý tài nguyên trả 503. Có thể retry theo chính sách:

- Chỉ retry lỗi được phân loại là tạm thời.
- Giới hạn số lần và tổng thời gian.
- Dùng backoff có giới hạn.
- Giữ nguyên lỗi ở lần đầu và các lần sau.
- Không retry thao tác không idempotent nếu có nguy cơ tạo tác động trùng.
- Sau khi hết retry, đánh dấu cleanup failure và tạo bằng chứng.

Retry không được biến một lần cleanup thất bại thành kết quả sạch mà không lưu lịch sử. Nếu lần đầu xóa timeout nhưng lần sau xác nhận tài nguyên đã biến mất, báo cáo có thể ghi kết quả cuối là ALREADY_ABSENT hoặc CLEANED theo hợp đồng, kèm các attempt đã xảy ra.

### 6.3. Timeout và cleanup bất đồng bộ

Cleanup có thể cần chờ job nền hoặc cloud control plane hoàn tất. Hãy đặt timeout theo loại tài nguyên và ghi lại thời gian thực tế. Nếu hết timeout, phân biệt hành động đã gửi nhưng chưa xác nhận với hành động bị từ chối.

Không chờ vô hạn trong teardown vì một tài nguyên bị treo có thể giữ worker CI mãi mãi. Khi timeout, ghi resource ID, trạng thái cuối cùng quan sát được và cách xử lý tiếp theo.

## 7. Báo cáo lỗi và bằng chứng

Báo cáo cần giúp người đọc trả lời được:

- Test ban đầu thất bại ở đâu?
- Cleanup bắt đầu và kết thúc lúc nào?
- Tài nguyên nào đã được tạo?
- Tài nguyên nào đã được dọn sạch hoặc còn tồn tại?
- Cleanup failure có làm mất dữ liệu điều tra không?
- Ai hoặc job nào chịu trách nhiệm xử lý phần còn lại?

### 7.1. Tách pha trong báo cáo

Một test run có thể ghi các pha riêng:

| Pha | Trạng thái | Nội dung |
|---|---|---|
| Setup | PASS | Tạo tenant và user thành công |
| Execution | FAIL | Assertion số dư không khớp |
| Teardown | FAIL | Xóa user trả HTTP 503 |
| Verification | BLOCKED | Không xác nhận được tenant đã sạch vì API quản lý không khả dụng |

Trạng thái tổng thể không thể là PASS. Báo cáo giữ lỗi assertion là phát hiện chính của test và cleanup failure là vấn đề tài nguyên cần xử lý. Verification bị blocked cho biết trạng thái môi trường chưa thể xác minh.

### 7.2. Ví dụ run manifest

```yaml
run_id: RUN-STG-2026-12-11-031
test_id: TC-CHECKOUT-CLEANUP
case_id: CHECKOUT-RESOURCE-004
environment: staging
resource_owner:
  run_id: RUN-STG-2026-12-11-031
  worker_id: worker-2
phases:
  setup:
    status: PASS
  execution:
    status: FAIL
    failure_id: TEST-FAIL-018
    summary: expected total did not match actual total
  teardown:
    status: FAIL
    failure_id: CLEANUP-FAIL-006
    resource_id: test-order-031-004
    summary: delete request timed out
  verification:
    status: BLOCKED
overall_status: FAIL_WITH_CLEANUP_FAILURE
evidence:
  test_report: test-report.html
  cleanup_log: cleanup-worker-2.log
  correlation_id: run-031-checkout-004
```

Đây là cấu trúc minh họa. Báo cáo thực tế nên ghi timestamp, attempt, build và liên kết log. Không đưa token, mật khẩu hoặc dữ liệu cá nhân vào trường summary.

### 7.3. Bảo toàn lỗi ban đầu

Nếu test và cleanup cùng lỗi, báo cáo nên giữ:

- Exception type và stack trace của test.
- Assertion expected/actual.
- Exception type và stack trace của cleanup.
- Resource ID và hành động cleanup.
- Thời điểm và attempt của từng pha.
- Trạng thái verification.
- Liên kết defect hoặc ticket vận hành.

Không thay exception ban đầu bằng một chuỗi log chung như “teardown failed”. Cũng không chỉ giữ lỗi đầu tiên rồi bỏ qua cleanup failure. Hai lỗi có thể thuộc hai nhóm owner khác nhau và cần xử lý độc lập.

## 8. Tích hợp fixture và cleanup vào CI/CD

Cleanup không chỉ là việc của test framework. Pipeline cần đảm bảo tài nguyên được quản lý kể cả khi job bị hủy, worker mất kết nối hoặc runner bị dừng.

### 8.1. Trước khi chạy

- Xác định tài nguyên test được phép tạo.
- Tạo namespace theo run hoặc worker.
- Ghi owner, TTL và cơ chế cleanup.
- Xác nhận quyền xóa chỉ giới hạn trong namespace của test.
- Đăng ký cơ chế thu hồi khi job kết thúc bất thường.
- Kiểm tra reporter có phân biệt call failure và teardown error.

### 8.2. Trong khi chạy

- Đăng ký cleanup ngay sau khi tạo tài nguyên.
- Ghi resource ID và correlation ID.
- Không dùng chung tài nguyên mutable giữa các test song song nếu không có đồng bộ.
- Giữ thứ tự cleanup theo quan hệ phụ thuộc.
- Nếu test thất bại, lưu bằng chứng cần thiết trước khi xóa tài nguyên liên quan.

### 8.3. Sau khi chạy

- Thực hiện teardown và verification.
- Tổng hợp mọi lỗi cleanup, không nuốt exception.
- Đánh dấu test run có cleanup failure nếu còn tài nguyên chưa xác minh.
- Tạo ticket hoặc cảnh báo cho tài nguyên mồ côi theo policy.
- Chạy job thu hồi quá hạn trong namespace được phép.
- Lưu báo cáo và thời hạn giữ bằng chứng.

### 8.4. Xử lý job bị hủy hoặc runner mất kết nối

Teardown trong tiến trình không thể bảo đảm chạy khi máy runner bị tắt đột ngột. Với tài nguyên bên ngoài, cần cơ chế dự phòng như TTL, lease hết hạn, tag owner và scheduled sweeper.

Sweeper phải kiểm tra owner, tuổi tài nguyên và trạng thái trước khi xóa. Không dùng quy tắc kiểu “xóa tất cả tài nguyên có tiền tố test” trong môi trường chia sẻ nếu không có xác minh quyền sở hữu.

## 9. Ví dụ thực tế: test tạo đơn hàng nhưng cleanup thất bại

Giả sử test tạo đơn hàng tạm, kiểm tra tổng tiền rồi xóa đơn. Assertion phát hiện tổng tiền sai. Trong teardown, dịch vụ quản lý đơn hàng trả timeout khi xóa.

### 9.1. Kết quả cần ghi nhận

- Setup: PASS, tạo được đơn hàng với ID riêng.
- Execution: FAIL, expected là 180.000 nhưng actual là 200.000.
- Teardown: FAIL, yêu cầu xóa đơn timeout.
- Verification: BLOCKED, chưa xác nhận đơn hàng đã bị xóa hay chưa.

Nếu chỉ hiển thị “delete order timed out”, nhóm phát triển có thể bỏ lỡ lỗi tính tiền. Nếu bỏ qua cleanup exception, môi trường có thể còn đơn test và ảnh hưởng những lần chạy sau.

### 9.2. Quy trình xử lý

1. Giữ lại assertion failure, expected/actual và run ID.
2. Ghi resource ID của đơn hàng và owner.
3. Thử cleanup lại theo chính sách retry có giới hạn nếu lỗi timeout được xem là tạm thời.
4. Kiểm tra trạng thái đơn hàng bằng API quản lý hoặc truy vấn được phê duyệt.
5. Nếu đơn vẫn tồn tại, chuyển sang trạng thái cleanup failure và tạo ticket cho owner.
6. Nếu đơn đã biến mất, ghi nhận trạng thái cuối và lịch sử retry.
7. Không thay đổi kết quả execution ban đầu.
8. Sau khi tài nguyên được xử lý, chạy lại test với dữ liệu mới để xác minh bản sửa.

### 9.3. Quyết định kết quả

| Execution | Cleanup | Verification | Kết quả run |
|---|---|---|---|
| PASS | PASS | PASS | PASS |
| FAIL | PASS | PASS | FAIL |
| PASS | FAIL | FAIL/BLOCKED | FAIL_WITH_CLEANUP_FAILURE |
| FAIL | FAIL | FAIL/BLOCKED | FAIL_WITH_CLEANUP_FAILURE |
| PASS | PASS | FAIL | FAIL_WITH_VERIFICATION_FAILURE |
| BLOCKED | NOT RUN | NOT RUN | BLOCKED |

Bảng này là mô hình trạng thái tham khảo. Nhóm có thể dùng tên trạng thái khác, nhưng phải bảo toàn được kết quả của từng pha và không để cleanup thành công ghi đè lỗi execution.

## 10. Quản lý cleanup failure và tài nguyên mồ côi

Một cleanup failure cần được quản lý như một sự kiện vận hành có owner, mức độ và hành động tiếp theo.

### 10.1. Phân loại nguyên nhân

| Nhóm | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Lỗi quyền | 401/403 hoặc thiếu quyền xóa | Kiểm tra scope của service account và owner |
| Lỗi phụ thuộc | Database, API hoặc cloud control plane không sẵn sàng | Khôi phục phụ thuộc và retry có giới hạn |
| Resource không tồn tại | 404 hoặc trạng thái đã xóa | Xác minh hợp đồng idempotent và owner |
| Resource đang được dùng | Conflict hoặc lock | Dừng consumer, giải phóng dependency rồi cleanup |
| Timeout | Không nhận xác nhận trong thời hạn | Kiểm tra trạng thái thực tế trước khi retry |
| Cleanup code lỗi | Sai ID, thứ tự hoặc điều kiện | Sửa fixture/finalizer và bổ sung kiểm tra |
| Runner bị dừng | Không có teardown event | Dùng TTL, lease và sweeper |

### 10.2. Tài nguyên mồ côi

Tài nguyên mồ côi là tài nguyên do test tạo ra nhưng không được giải phóng sau khi run kết thúc hoặc bị gián đoạn. Ví dụ gồm container, database, user, file tạm, queue hoặc cloud resource.

Mỗi tài nguyên nên có:

- Owner và Run ID.
- Case ID hoặc worker ID.
- Thời điểm tạo và TTL.
- Trạng thái cleanup gần nhất.
- Liên kết tới log và lần chạy.
- Trạng thái giữ lại để điều tra nếu có.

Job thu hồi cần có chế độ dry-run hoặc báo cáo candidate trước khi xóa, đặc biệt ở môi trường dùng chung. Chỉ xóa tài nguyên quá hạn khi đã xác minh đúng owner và phạm vi.

### 10.3. Theo dõi xu hướng

Nếu cùng một loại cleanup liên tục thất bại, có thể fixture đang thiết kế sai, API quản lý thiếu ổn định hoặc môi trường không có đủ quyền. Không nên xử lý từng lần bằng thao tác thủ công mà không tìm nguyên nhân gốc.

Theo dõi theo loại tài nguyên, fixture, môi trường, worker và nguyên nhân để tìm cụm lỗi lặp.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng finally nhưng không xử lý khả năng cleanup cũng lỗi | Exception cleanup có thể che lỗi trước | Giữ cả primary và cleanup exception |
| Bắt cleanup exception rồi pass | Test báo sạch dù tài nguyên còn tồn tại | Đưa cleanup failure vào kết quả run |
| Đăng ký teardown sau khi setup hoàn tất | Setup lỗi giữa chừng để lại tài nguyên | Đăng ký cleanup ngay sau từng lần tạo |
| Xóa tài nguyên theo điều kiện rộng | Có thể xóa dữ liệu của test khác | Gắn owner, run ID và namespace riêng |
| Chỉ kiểm tra HTTP response | API trả thành công nhưng tài nguyên vẫn còn | Xác minh hậu điều kiện |
| Retry vô hạn | Worker treo và che dấu lỗi phụ thuộc | Retry có giới hạn và giữ lịch sử attempt |
| Dừng cleanup sau lỗi đầu tiên | Các tài nguyên độc lập còn lại bị bỏ sót | Thu thập lỗi và tiếp tục cleanup an toàn |
| Cleanup xóa bằng chứng | Khó tái hiện defect | Lưu bằng chứng đã lọc trước khi xóa |
| Không có TTL hoặc sweeper | Runner bị dừng làm tài nguyên tồn tại lâu | Gắn TTL và job thu hồi có kiểm soát |
| Gộp lỗi test và lỗi cleanup thành một thông báo | Khó phân công owner và triage | Báo cáo riêng từng pha và liên kết cùng run |

## 12. Checklist review fixture và cleanup

Trước khi đưa fixture vào test suite, hãy xác nhận:

- [ ] Mục tiêu và vòng đời của từng tài nguyên được xác định.
- [ ] Tài nguyên có owner, Run ID, Case ID hoặc namespace riêng.
- [ ] Cleanup được đăng ký ngay sau khi tạo tài nguyên.
- [ ] Setup lỗi một phần vẫn có thể giải phóng tài nguyên đã tạo.
- [ ] Cleanup idempotent và có hậu điều kiện rõ.
- [ ] Cleanup chỉ tác động lên tài nguyên thuộc quyền sở hữu của test.
- [ ] Thứ tự teardown tuân thủ quan hệ phụ thuộc.
- [ ] Lỗi cleanup không bị nuốt hoặc đổi thành PASS.
- [ ] Lỗi execution và cleanup được báo cáo riêng.
- [ ] Nhiều cleanup failure được thu thập và lưu bằng chứng.
- [ ] Retry và timeout có giới hạn.
- [ ] Tài nguyên cần giữ để điều tra có owner và thời hạn.
- [ ] Có TTL hoặc cơ chế thu hồi khi runner bị dừng.
- [ ] Reporter CI giữ được call failure và teardown error.
- [ ] Verification xác nhận trạng thái thực tế sau cleanup.

## 13. Chỉ số vận hành cleanup

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Cleanup success rate | Tỷ lệ cleanup hoàn tất theo hậu điều kiện | Theo dõi theo fixture và loại tài nguyên |
| Cleanup failure rate | Tần suất lỗi trong teardown | Tìm API hoặc phụ thuộc không ổn định |
| Orphan resource count | Số tài nguyên test còn sót | Đánh giá chất lượng thu hồi và TTL |
| Cleanup duration | Thời gian giải phóng tài nguyên | Tìm bước chậm hoặc timeout không phù hợp |
| Retry frequency | Số lần cleanup cần retry | Phát hiện lỗi tạm thời lặp lại |
| Setup partial-failure count | Số lần setup dừng sau khi tạo một phần tài nguyên | Kiểm tra vị trí đăng ký finalizer |
| Verification failure rate | Tỷ lệ cleanup trả thành công nhưng hậu điều kiện không đạt | Phát hiện API hoặc xác minh thiếu tin cậy |
| Dual-failure count | Số run có cả execution failure và cleanup failure | Kiểm tra chất lượng báo cáo và khả năng điều tra |

Không tối ưu cleanup success rate bằng cách bỏ qua exception hoặc giảm tiêu chí xác minh. Một tỷ lệ cao chỉ có ý nghĩa khi tài nguyên thực sự được giải phóng và lỗi ban đầu vẫn được giữ lại.

## 14. Nguyên tắc vận hành cần ghi nhớ

- Tách kết quả setup, execution, teardown và verification.
- Đăng ký cleanup ngay khi tài nguyên được tạo.
- Giữ nguyên lỗi ban đầu và ghi riêng lỗi cleanup nếu cả hai cùng xảy ra.
- Không nuốt cleanup exception hoặc đổi test failure thành PASS.
- Làm cleanup idempotent, có timeout và retry giới hạn.
- Chỉ xóa tài nguyên có owner và phạm vi rõ ràng.
- Cleanup theo thứ tự ngược với quan hệ phụ thuộc.
- Xác minh hậu điều kiện thay vì chỉ tin vào phản hồi của lệnh xóa.
- Bảo toàn bằng chứng cần thiết trước khi dọn dữ liệu liên quan tới lỗi.
- Dùng TTL và sweeper có kiểm soát cho tài nguyên mồ côi.
- Kiểm tra reporter CI có giữ lỗi ở cả pha test và pha teardown.

Fixture và cleanup đáng tin cậy giúp các lần chạy độc lập, môi trường ít bị nhiễm dữ liệu cũ và kết quả kiểm thử dễ điều tra hơn. Khi lỗi ban đầu và lỗi dọn dẹp được ghi nhận riêng, nhóm có thể sửa đúng defect của sản phẩm đồng thời xử lý trách nhiệm vận hành của tài nguyên còn sót, mà không đánh mất bằng chứng của bất kỳ pha nào.
