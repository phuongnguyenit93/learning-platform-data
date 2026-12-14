# Phép kiểm thử độc lập với thứ tự và kết quả của ca khác

> **Chương: Cấu trúc phép kiểm thử** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một test tốt phải cho kết quả ổn định khi được chạy riêng, chạy sau test khác hoặc chạy cùng nhiều test trong một suite. Nếu một test chỉ pass khi chạy trước test khác, phụ thuộc dữ liệu còn sót lại hoặc làm thay đổi trạng thái khiến test sau fail, bộ kiểm thử đang có phụ thuộc ẩn. Những phụ thuộc này tạo ra order-dependent tests, flaky tests và kết quả khó tái hiện. Bài học này giải thích tính độc lập của test, cách nhận diện shared state và tác động ngoài ý muốn, cách tổ chức setup/teardown, dữ liệu và môi trường riêng, cũng như cách xác minh suite có thể chạy theo thứ tự khác nhau hoặc song song mà vẫn đáng tin.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích test independence và vì sao kết quả của một test không nên phụ thuộc vào test khác.
2. Phân biệt test độc lập, test phụ thuộc thứ tự, flaky test và test có chủ đích kiểm tra chuỗi workflow.
3. Nhận diện nguồn phụ thuộc ẩn: database, file, cache, queue, biến toàn cục, clock, random seed, môi trường và dịch vụ ngoài.
4. Thiết kế fixture, setup, teardown và cleanup để tạo trạng thái ban đầu xác định.
5. Dùng dữ liệu riêng, định danh duy nhất và namespace để tránh va chạm giữa test.
6. Chuẩn bị test có thể chạy riêng, theo thứ tự ngẫu nhiên và song song khi phù hợp.
7. Điều tra test chỉ fail khi chạy trong suite hoặc chỉ pass sau khi chạy một test khác.
8. Biết khi nào nên tách test và khi nào một chuỗi nhiều bước là mục tiêu kiểm thử hợp lệ.
9. Ghi nhận giới hạn cô lập và bằng chứng để đánh giá độ tin cậy của test suite.

## 2. Test independence là gì?

**Test independence** là đặc tính một test có thể được thực thi trong phạm vi đã xác định mà kết quả của nó không bị chi phối bởi thứ tự chạy hoặc tác động ngoài ý muốn từ các test khác.

Một test độc lập thường có các đặc điểm:

- Tự chuẩn bị dữ liệu và tiền điều kiện cần thiết.
- Không dựa vào dữ liệu do test khác tạo ra.
- Không giả định test khác đã chạy trước hoặc chưa chạy.
- Không để lại trạng thái làm thay đổi kết quả của test sau.
- Có thể chạy riêng và tái hiện với cùng điều kiện.
- Có thể chạy song song nếu tài nguyên và môi trường hỗ trợ.
- Dọn dẹp tài nguyên do chính nó tạo ra, hoặc dùng namespace có vòng đời rõ ràng.

Độc lập không có nghĩa mọi test phải chạy trong một sandbox riêng hoàn toàn. Một số tài nguyên có thể dùng chung nếu được thiết kế an toàn, bất biến hoặc có cơ chế cô lập phù hợp. Điều cần tránh là trạng thái dùng chung không được kiểm soát.

### 2.1. Ví dụ test phụ thuộc thứ tự

Giả sử test A tạo một tài khoản có email test-user@example.test. Test B kiểm tra đăng nhập bằng tài khoản đó nhưng không tự tạo tài khoản.

- Chạy A rồi B: B pass.
- Chạy riêng B: B fail vì tài khoản không tồn tại.
- Chạy B trước A: B fail.
- Chạy cả suite lần nữa: có thể fail do A không tạo được tài khoản trùng email từ lần trước.

Test B phụ thuộc vào test A và dữ liệu tồn tại từ lần chạy trước. Kết quả suite không còn phản ánh chính xác mục tiêu của từng test.

### 2.2. Độc lập với thứ tự và độc lập với kết quả

Hai khía cạnh liên quan:

- **Order independence:** test cho kết quả tương tự dù chạy trước hay sau các test khác.
- **Outcome independence:** pass/fail của test khác không làm thay đổi điều kiện hoặc kết quả của test hiện tại.

Ví dụ, test B không được chỉ hoạt động khi test A pass. Nếu A fail vì lỗi riêng, B vẫn nên chuẩn bị điều kiện của nó và chạy được nếu không có phụ thuộc sản phẩm thực sự.

### 2.3. Không nhầm với kiểm thử chuỗi nghiệp vụ

Một workflow nhiều bước có thể cố ý phụ thuộc trạng thái:

1. Tạo đơn.
2. Thanh toán.
3. Giao hàng.
4. Hoàn tất đơn.

Đây là một test scenario hoặc workflow test hợp lệ nếu mục tiêu là xác minh chuỗi hành động xuyên suốt. Nhưng các bước nên được thể hiện như một scenario có tiền điều kiện và mục tiêu chung, không nên tách thành các test case rời rạc mà test sau âm thầm dựa vào test trước.

Nếu test B cần kết quả của A, hãy:

- Gộp chúng thành một scenario có chủ đích; hoặc
- Cho B tự tạo trạng thái ban đầu bằng API/fixture phù hợp; hoặc
- Dùng dữ liệu đã seed và quản lý vòng đời rõ ràng.

## 3. Vì sao test cần độc lập?

Phụ thuộc ẩn làm suy giảm chất lượng bằng chứng và tăng chi phí bảo trì:

- **Kết quả không ổn định:** cùng một test lúc pass, lúc fail tùy thứ tự.
- **Khó tái hiện:** developer chạy riêng không thấy lỗi mà CI gặp.
- **Khó định vị nguyên nhân:** test fail có thể do test trước để lại dữ liệu.
- **Không thể chạy song song an toàn:** test tranh chấp dữ liệu hoặc tài nguyên.
- **Pipeline chậm:** nhóm buộc phải chạy tuần tự để tránh lỗi.
- **False positive:** test báo lỗi vì trạng thái còn sót, không phải defect sản phẩm.
- **False negative:** test bỏ qua bước setup vì dữ liệu từ test trước tình cờ làm điều kiện pass.
- **Bảo trì khó:** thay đổi hoặc bỏ test A làm test B bất ngờ fail.

Một suite xanh chỉ có ý nghĩa khi từng kết quả có thể được giải thích. Nếu test chỉ pass trong một thứ tự cố định mà không có lý do nghiệp vụ, suite đang che giấu rủi ro.

## 4. Các nguồn phụ thuộc ẩn

### 4.1. Database và dữ liệu dùng chung

Đây là nguồn phổ biến nhất:

- Test tạo bản ghi nhưng không xóa.
- Test dùng ID/email cố định và bị trùng giữa các lần chạy.
- Test giả định bảng rỗng.
- Test thay đổi trạng thái của một bản ghi mà test khác đang đọc.
- Test phụ thuộc sequence/auto-increment có giá trị cụ thể.
- Test cleanup quá rộng, xóa dữ liệu của test khác.
- Transaction rollback không bao phủ thao tác chạy ở connection hoặc service khác.

**Câu hỏi kiểm tra:**

- Test có tạo dữ liệu riêng không?
- Có định danh duy nhất theo test run không?
- Trạng thái ban đầu được xác minh hay chỉ giả định?
- Cleanup có xóa đúng dữ liệu do test tạo không?
- Test song song có thể cập nhật cùng một bản ghi không?

### 4.2. File system và object storage

- Nhiều test cùng ghi một đường dẫn.
- File tạm không được xóa.
- Test giả định file được tạo từ lần chạy trước.
- Tên file cố định làm ghi đè kết quả.
- Test đọc file trong thư mục làm việc phụ thuộc máy hoặc runner.
- Object storage bucket dùng chung có key trùng.

Nên dùng thư mục tạm hoặc prefix riêng theo test, kiểm tra kết quả trong phạm vi đó và cleanup sau khi hoàn tất.

### 4.3. Cache, queue và event

- Cache key dùng chung làm test đọc giá trị cũ.
- Test không xóa cache sau khi thay đổi dữ liệu.
- Queue còn message từ lần chạy trước.
- Consumer xử lý chậm khiến test sau đọc nhầm event.
- Test xóa toàn bộ queue làm mất message của test khác.
- Event đến trễ làm assertion phụ thuộc timing.

Nên dùng correlation ID, topic/queue hoặc namespace riêng khi khả thi. Khi không thể cô lập, lọc theo định danh của test và xác định rõ mốc quan sát.

### 4.4. Biến toàn cục, singleton và trạng thái tiến trình

- Test thay đổi biến môi trường rồi không khôi phục.
- Singleton giữ cache hoặc trạng thái giữa các test.
- Fake clock không được reset.
- Random generator dùng chung bị thay đổi seed.
- Locale/timezone được đổi ở cấp tiến trình.
- Test monkey-patch module nhưng không khôi phục.

Những thay đổi này có thể ảnh hưởng test khác ngay cả khi không có database dùng chung.

### 4.5. Network, dịch vụ ngoài và tài khoản dùng chung

- Nhiều test dùng chung sandbox merchant/account.
- Test gửi email tới cùng mailbox và đọc nhầm message.
- Rate limit của provider ảnh hưởng test sau.
- Dịch vụ ngoài thay đổi dữ liệu hoặc phản hồi theo thời gian.
- Một test tạo subscription/webhook mà không hủy.

Nếu không thể tạo dependency riêng, cần dùng định danh tương quan, kiểm soát giới hạn, cleanup và ghi rõ giới hạn của test.

### 4.6. Thời gian, lịch và random

- Test phụ thuộc ngày hiện tại hoặc múi giờ máy.
- Test tạo token có hạn dùng quá ngắn.
- Test phụ thuộc scheduler chạy đúng thời điểm.
- Random data không được seed hoặc seed bị chia sẻ.
- Test so sánh timestamp chính xác đến độ phân giải không được cam kết.

Nên dùng clock có thể điều khiển, seed riêng và khoảng thời gian theo contract. Không dùng thời gian chờ cố định tùy tiện để che vấn đề đồng bộ.

## 5. Nguyên tắc thiết kế test độc lập

### 5.1. Arrange – Act – Assert

Tổ chức test thành ba phần:

1. **Arrange:** tạo dữ liệu, dependency và trạng thái ban đầu.
2. **Act:** thực hiện một hành động chính.
3. **Assert:** xác minh kết quả, trạng thái và tác động có ý nghĩa.

Mỗi test cần tự chuẩn bị phần Arrange của nó. Không dựa vào Arrange của test khác.

```python
def test_user_can_sign_in(user_repository, auth_service):
    user = user_repository.create(
        email="signin-case-001@example.test",
        password_hash=hash_password("correct-password"),
        active=True,
    )

    result = auth_service.sign_in(
        email=user.email,
        password="correct-password",
    )

    assert result.authenticated is True
    assert result.user_id == user.id
```

Test tự tạo tài khoản cần thiết. Nó có thể chạy riêng mà không cần một test đăng ký tài khoản trước đó.

### 5.2. Mỗi test sở hữu dữ liệu của mình

Ưu tiên:

- Tạo dữ liệu theo test thay vì dựa vào dữ liệu tồn tại sẵn.
- Dùng ID, email, username hoặc correlation ID duy nhất.
- Lưu các định danh đã tạo để cleanup đúng phạm vi.
- Tránh cập nhật fixture dùng chung nếu không có cơ chế khôi phục.
- Không dùng dữ liệu ngẫu nhiên không thể tái hiện; nếu random, lưu seed và input.

### 5.3. Thiết lập trạng thái ban đầu rõ ràng

Không giả định database đang rỗng, cache đã xóa hoặc queue không có message. Hãy chuẩn bị trạng thái cụ thể và xác minh tiền điều kiện.

Ví dụ, thay vì test “số dư là 100.000” dựa trên tài khoản seed chung, hãy tạo tài khoản riêng với số dư ban đầu 100.000 và xác minh trước khi thực hiện giao dịch.

### 5.4. Cleanup có phạm vi

Cleanup cần:

- Chỉ xóa dữ liệu do test tạo.
- Chạy kể cả khi assertion fail hoặc test timeout.
- Không phụ thuộc test khác để dọn dẹp.
- Có thể chạy lại an toàn.
- Báo lỗi nếu cleanup thất bại.

Không nên dùng lệnh xóa toàn bộ bảng/queue/bucket trong môi trường có nhiều test hoặc nhiều nhóm cùng sử dụng.

## 6. Setup, teardown và fixture

Fixture là cơ chế chuẩn bị và quản lý tài nguyên dùng trong test. Fixture tốt giúp giảm lặp lại nhưng không che giấu phụ thuộc.

### 6.1. Phạm vi fixture

| Phạm vi | Vòng đời | Khi phù hợp |
| --- | --- | --- |
| Function/test | Tạo mới cho từng test và dọn sau test | Dữ liệu có thể thay đổi, cần cô lập cao |
| Class | Dùng chung trong một nhóm test của class | Tài nguyên bất biến hoặc setup tốn kém có kiểm soát |
| Module/file | Dùng trong một module test | Server/test resource dùng chung nhưng trạng thái được cô lập |
| Session/run | Dùng suốt một test run | Tài nguyên bất biến, không mang state thay đổi giữa test |

Phạm vi càng rộng thì khả năng chia sẻ trạng thái càng lớn. Không chọn session-scoped fixture chỉ vì setup chậm nếu object có thể bị test thay đổi.

### 6.2. Ví dụ fixture theo từng test

```python
import pytest


@pytest.fixture
def user_repository(database):
    repository = UserRepository(database)
    created_ids = []

    def create_user(**values):
        user = repository.create(**values)
        created_ids.append(user.id)
        return user

    yield create_user

    for user_id in created_ids:
        repository.delete(user_id)


def test_active_user_can_sign_in(user_repository, auth_service):
    user = user_repository(
        email="active-001@example.test",
        password="correct-password",
        active=True,
    )

    result = auth_service.sign_in(user.email, "correct-password")

    assert result.authenticated is True
```

Đây là ví dụ minh họa về fixture có vòng đời theo test. Trong hệ thống thật, password cần được hash theo cơ chế ứng dụng; teardown cần xử lý lỗi và tài nguyên liên quan theo đúng API của repository.

### 6.3. Teardown phải an toàn

Một teardown tốt không:

- Xóa dữ liệu không thuộc test.
- Che giấu lỗi gốc bằng exception cleanup không liên quan.
- Giả định setup luôn hoàn tất.
- Chỉ chạy khi test pass.

Nếu cleanup thất bại, cần lưu thông tin để xử lý rác dữ liệu và tránh test sau bị ảnh hưởng. Có thể dùng namespace tạm có TTL để giảm rủi ro tài nguyên bị bỏ sót.

### 6.4. Tránh fixture có quá nhiều hành vi ngầm

Fixture không nên âm thầm:

- Tạo nhiều loại tài khoản và trạng thái khác nhau.
- Bật feature flag toàn cục.
- Gọi API ngoài.
- Seed dữ liệu không liên quan.
- Chạy một chuỗi workflow dài.

Khi fixture quá phức tạp, người đọc khó biết test bắt đầu từ trạng thái nào. Nên tạo factory rõ ràng với tham số thể hiện điều kiện cần.

## 7. Cô lập database và transaction

### 7.1. Database riêng hoặc schema riêng

Tạo database/schema riêng theo test run hoặc worker giúp giảm va chạm:

- Mỗi worker có namespace riêng.
- Migration chạy trên schema tương ứng.
- Test chỉ đọc/ghi dữ liệu thuộc namespace.
- Cleanup có thể xóa đúng schema sau run.

Chi phí hạ tầng cao hơn, nhưng phù hợp khi test song song hoặc cần xác minh database thật.

### 7.2. Transaction rollback

Một số test chạy trong transaction rồi rollback sau mỗi test. Cách này nhanh và hữu ích nếu tất cả thao tác được thực hiện trên cùng transaction/connection.

Giới hạn:

- Service có thể mở connection khác.
- Message queue hoặc email không rollback theo database transaction.
- Background worker có thể đọc dữ liệu chưa được rollback.
- Transaction isolation có thể khác hành vi production.
- Test cần kiểm tra commit thực tế thì không thể chỉ dựa vào rollback.

Không giả định rollback bao phủ mọi side effect. Phải hiểu transaction boundary của hệ thống.

### 7.3. Tránh cleanup toàn cục

Một test không nên xóa toàn bộ bảng hoặc reset toàn bộ database dùng chung nếu các test khác đang chạy. Hãy dùng:

- Database/schema riêng.
- Tenant hoặc namespace riêng.
- ID riêng và cleanup theo ID.
- Test run ID để lọc dữ liệu.
- Fixture được tạo và hủy trong cùng scope.

### 7.4. Sequence và ID tự tăng

Test không nên phụ thuộc ID luôn bắt đầu từ 1 hoặc luôn bằng một giá trị cố định, trừ khi sequence là đối tượng đang kiểm thử. Dùng ID trả về từ thao tác tạo và truyền tiếp vào assertion.

## 8. Cô lập file, cache, queue và event

### 8.1. File và object storage

- Dùng thư mục tạm riêng cho mỗi test.
- Dùng file name/prefix duy nhất.
- Không đọc file được tạo bởi test khác.
- Cleanup chỉ các file/prefix thuộc test.
- Kiểm tra file đã đóng/flush trước khi đọc nếu có ghi bất đồng bộ.

### 8.2. Cache

- Dùng cache key có namespace.
- Khởi tạo cache state rõ ràng.
- Tránh xóa cache toàn cục khi test chạy song song.
- Nếu test mục tiêu là cache invalidation, xác minh đúng key và trạng thái liên quan.
- Không để TTL phụ thuộc đồng hồ thật nếu có thể dùng clock kiểm soát.

### 8.3. Queue và event

- Gắn correlation ID hoặc test run ID.
- Dùng queue/topic riêng nếu khả thi.
- Lọc message theo ID của test.
- Xác định consumer offset hoặc trạng thái ban đầu.
- Không xóa message của test khác.
- Cleanup message và consumer group theo namespace.

Nếu broker dùng chung, test phải tránh giả định queue rỗng. Có thể chờ đúng event theo correlation ID thay vì lấy message đầu tiên.

## 9. Tính xác định: clock, random và môi trường

Test độc lập cần điều kiện có thể tái tạo. Nếu kết quả phụ thuộc thời gian, random hoặc môi trường, phải kiểm soát hoặc ghi nhận các yếu tố đó.

### 9.1. Điều khiển thời gian

Ví dụ token hết hạn sau 15 phút. Không nên đợi 15 phút trong test. Dùng clock abstraction hoặc fake clock để đặt thời điểm:

```python
from datetime import datetime, timedelta, timezone


class FakeClock:
    def __init__(self, now):
        self.now = now

    def current_time(self):
        return self.now

    def advance(self, delta):
        self.now += delta


def test_token_expires_after_configured_lifetime(token_service):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    clock = FakeClock(start)
    token_service.clock = clock

    token = token_service.issue(lifetime=timedelta(minutes=15))
    assert token_service.is_valid(token) is True

    clock.advance(timedelta(minutes=16))

    assert token_service.is_valid(token) is False
```

Ví dụ giả định service cho phép inject clock. Trong dự án thật, cần xác minh quy tắc biên: token hết hạn đúng tại thời điểm nào và clock được dùng ở thành phần nào.

### 9.2. Random seed

Nếu test cần random:

- Dùng seed riêng cho test.
- Ghi seed khi failure.
- Không chia sẻ một random generator có state giữa test.
- Ưu tiên truyền generator vào component thay vì dùng global random.
- Kiểm tra property/invariant thay vì phụ thuộc một kết quả ngẫu nhiên duy nhất.

### 9.3. Environment variables và global settings

Nếu test sửa environment variable, timezone, locale hoặc feature flag ở cấp tiến trình:

- Lưu giá trị cũ.
- Thay đổi trong scope test.
- Khôi phục trong teardown/finally.
- Tránh chạy song song những test cùng sửa global setting.
- Nếu cần song song, tách process hoặc inject config riêng cho từng test.

## 10. Chạy test độc lập, ngẫu nhiên và song song

Một suite nên được đánh giá ở nhiều chế độ để tìm phụ thuộc ẩn.

### 10.1. Chạy riêng từng test

Chọn test nghi ngờ và chạy độc lập nhiều lần:

- Nếu test fail riêng nhưng pass trong suite, có thể đang dựa vào setup từ test khác.
- Nếu test pass riêng nhưng fail trong suite, có thể có shared state hoặc thứ tự.
- Nếu test lúc pass lúc fail riêng, kiểm tra timing, random, dependency và môi trường.

### 10.2. Xáo trộn thứ tự

Chạy suite với thứ tự ngẫu nhiên hoặc seed khác nhau. Khi failure xuất hiện:

- Lưu seed/thứ tự chạy.
- Xác định test chạy ngay trước.
- Thử chạy test fail sau các test nghi ngờ.
- Tìm tài nguyên hoặc dữ liệu dùng chung.

Không chỉ sửa thứ tự để pipeline xanh; cần sửa phụ thuộc gốc hoặc ghi rõ workflow có chủ đích.

### 10.3. Chạy song song

Chạy song song có thể phát hiện:

- ID/email trùng.
- Shared database record.
- Race condition trong fixture/cleanup.
- File path hoặc cache key dùng chung.
- Queue consumer cạnh tranh.
- Global state bị thay đổi.

Chạy song song không phải mục tiêu bắt buộc cho mọi suite. Nếu test kiểm tra race condition, concurrency hoặc tài nguyên độc quyền, cần thiết kế synchronization và oracle cụ thể. Các test khác nên dùng tài nguyên riêng.

### 10.4. Ví dụ lệnh chạy minh họa

```bash
# Chạy một test riêng
pytest tests/test_checkout.py::test_valid_checkout

# Chạy suite với thứ tự ngẫu nhiên nếu plugin hỗ trợ
pytest --randomly-seed=12345

# Chạy nhiều worker nếu plugin phù hợp đã được cài đặt
pytest -n 4
```

Các lệnh phụ thuộc framework/plugin của dự án. Không tự giả định tùy chọn random order hoặc parallel đã có sẵn; kiểm tra công cụ và cấu hình trước khi áp dụng.

## 11. Nhận diện order-dependent tests

### 11.1. Dấu hiệu thường gặp

- Test fail khi chạy riêng nhưng pass trong toàn suite.
- Test pass riêng nhưng fail sau một test cụ thể.
- Kết quả thay đổi khi đổi thứ tự.
- Test chỉ fail khi chạy song song.
- Test phụ thuộc ID, timestamp hoặc dữ liệu đã tồn tại.
- Xóa hoặc đổi tên test khác làm test hiện tại fail.
- Chạy lại suite nhiều lần cho kết quả khác nhau.
- Test bị skip khiến test sau fail.

### 11.2. Quy trình điều tra

1. Ghi nhận test ID, build, môi trường, seed và thứ tự chạy.
2. Chạy test lỗi riêng để xác định nó có tự chuẩn bị đủ điều kiện không.
3. Chạy test nghi ngờ trước/sau test lỗi để xác định quan hệ.
4. Kiểm tra dữ liệu, file, cache, queue, global state và dependency.
5. Xem setup/teardown có chạy đầy đủ khi test fail không.
6. Tái hiện bằng dữ liệu và thứ tự tối thiểu.
7. Sửa nguyên nhân: ownership dữ liệu, fixture scope, cleanup, clock, random hoặc dependency.
8. Chạy lại test riêng, shuffled suite và parallel suite phù hợp.

### 11.3. Dùng bisection để tìm test gây nhiễm

Khi suite lớn, có thể chia đôi danh sách test:

- Chạy nửa đầu rồi test lỗi.
- Chạy nửa sau rồi test lỗi.
- Thu hẹp nhóm test làm thay đổi kết quả.
- Tiếp tục đến khi tìm được test hoặc nhóm test gây nhiễm.

Phương pháp này chỉ giúp tìm nguồn thay đổi trạng thái. Sau đó vẫn cần xác định tài nguyên cụ thể và sửa phụ thuộc gốc.

## 12. Test phụ thuộc có chủ đích và cách tổ chức đúng

Không phải mọi chuỗi hành động đều sai. Một số mục tiêu kiểm thử cần xác minh workflow:

- Đăng ký → xác minh email → đăng nhập.
- Tạo đơn → thanh toán → giao hàng.
- Tạo tài liệu → phê duyệt → phát hành.

Hãy tổ chức thành một test scenario hoặc workflow rõ ràng:

1. Một test/story có mục tiêu end-to-end.
2. Các bước và trạng thái phụ thuộc được mô tả trong cùng scenario.
3. Dữ liệu và resource được tạo riêng cho scenario.
4. Cleanup được thực hiện sau khi toàn bộ scenario hoàn tất.
5. Failure report cho biết bước nào không đạt.

Tránh chia workflow thành test rời rạc rồi dựa vào thứ tự chạy toàn suite. Nếu một bước cần được tái sử dụng, hãy chuyển phần setup thành fixture/factory/API helper có thể gọi độc lập.

## 13. Cô lập không có nghĩa là mock mọi thứ

Test independence thường cần kiểm soát dependency, nhưng mock toàn bộ hệ thống có thể làm test không còn kiểm tra hành vi tích hợp.

Chọn mức cô lập theo mục tiêu:

| Mục tiêu | Cách phù hợp |
| --- | --- |
| Kiểm tra logic thuần | Unit test, dependency giả hoặc không có dependency |
| Kiểm tra service và persistence | Fake repository hoặc database test riêng |
| Kiểm tra transaction/constraint | Database thật hoặc test container |
| Kiểm tra message contract | Broker/test consumer phù hợp hoặc contract test |
| Kiểm tra tích hợp provider | Sandbox hoặc simulator có contract |
| Kiểm tra end-to-end | Môi trường tích hợp với dữ liệu test riêng |

Một test có thể cô lập dữ liệu nhưng vẫn dùng database thật. Mục tiêu là loại bỏ ảnh hưởng không liên quan và giữ lại những dependency cần thiết để chứng minh claim.

## 14. Checklist review tính độc lập của test

### Dữ liệu và trạng thái

- [ ] Test tự tạo hoặc xác minh dữ liệu ban đầu.
- [ ] Không phụ thuộc dữ liệu do test khác tạo.
- [ ] Dùng ID/namespace riêng khi dữ liệu có thể va chạm.
- [ ] Không giả định database, cache hoặc queue đang rỗng.
- [ ] Cleanup chỉ tác động tài nguyên do test sở hữu.

### Setup và teardown

- [ ] Fixture có scope phù hợp với khả năng thay đổi state.
- [ ] Setup rõ ràng và không ẩn workflow dài.
- [ ] Teardown chạy khi test fail/timeout.
- [ ] Cleanup failure được ghi nhận.
- [ ] Global state được khôi phục.

### Thời gian, random và dependency

- [ ] Clock/timezone có thể kiểm soát hoặc được ghi nhận.
- [ ] Random seed riêng và có thể tái hiện.
- [ ] Dependency ngoài được cô lập hoặc sandbox theo mục tiêu.
- [ ] Retry/rate limit không ảnh hưởng test khác.
- [ ] Message/event được lọc theo correlation ID.

### Thứ tự và chạy song song

- [ ] Test có thể chạy riêng.
- [ ] Kết quả không phụ thuộc test chạy trước.
- [ ] Đã xem xét chạy shuffled order.
- [ ] Chạy song song không tranh chấp tài nguyên ngoài ý muốn.
- [ ] Workflow phụ thuộc được gom thành scenario có chủ đích.

## 15. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Tìm phụ thuộc ẩn

Test B đăng nhập bằng tài khoản test-user@example.test. Test A tạo tài khoản này. Test B chỉ pass khi chạy sau A.

**Câu hỏi:** Nêu nguyên nhân và hai cách sửa.

**Đáp án gợi ý:** Test B phụ thuộc dữ liệu do A tạo. Có thể cho B tự tạo tài khoản bằng fixture/factory riêng; hoặc tổ chức A và B thành một workflow scenario duy nhất nếu mục tiêu là kiểm tra đăng ký rồi đăng nhập.

### Bài tập 2 — Shared cleanup

Test A tạo bản ghi trong database. Test B cũng tạo bản ghi. Teardown của A xóa toàn bộ bảng.

**Câu hỏi:** Rủi ro khi chạy song song là gì? Sửa thế nào?

**Đáp án gợi ý:** Teardown A có thể xóa dữ liệu B đang dùng. Dùng ID riêng và xóa theo ID, hoặc database/schema riêng theo worker/test run. Không dùng cleanup toàn cục trên tài nguyên chia sẻ.

### Bài tập 3 — Test chỉ fail trong suite

Một test đổi timezone toàn cục sang UTC+7 nhưng không khôi phục. Test sau kiểm tra ngày hết hạn và fail trên runner dùng UTC.

**Câu hỏi:** Cần điều tra và sửa gì?

**Đáp án gợi ý:** Kiểm tra global timezone và thứ tự test. Dùng clock/timezone inject theo test; nếu phải thay global setting, lưu và khôi phục trong finally/teardown. Tránh chạy song song test cùng sửa global timezone.

### Bài tập 4 — Queue dùng chung

Test A gửi event vào queue. Test B đọc message đầu tiên và cho rằng đó là event của nó.

**Câu hỏi:** Vì sao test B không độc lập? Nên làm gì?

**Đáp án gợi ý:** Queue có thể chứa message từ A hoặc test run trước. Dùng correlation ID riêng, queue/topic/consumer group riêng nếu phù hợp, lọc đúng event và xác minh trạng thái ban đầu. Cleanup không được xóa message của test khác.

### Bài tập 5 — Phân biệt workflow và phụ thuộc ẩn

Một scenario tạo đơn, thanh toán và giao hàng theo thứ tự.

**Câu hỏi:** Khi nào đây là test hợp lệ và khi nào là test phụ thuộc thứ tự?

**Đáp án gợi ý:** Hợp lệ khi ba bước là một workflow có mục tiêu end-to-end, setup và cleanup cùng thuộc scenario. Là phụ thuộc ẩn nếu chúng là các test độc lập nhưng test thanh toán cần dữ liệu test tạo đơn chạy trước mà không tự chuẩn bị.

### Bài tập 6 — Test pass riêng, fail song song

Hai test đều cập nhật cùng một tài khoản. Chạy riêng từng test đều pass; chạy song song có lúc fail.

**Câu hỏi:** Nguyên nhân có thể là gì và cách xử lý?

**Đáp án gợi ý:** Shared state/race condition hoặc fixture dùng chung. Dùng tài khoản riêng cho mỗi test; nếu mục tiêu là kiểm tra concurrency trên cùng tài khoản, thiết kế một concurrency test có synchronization, dữ liệu xác định và oracle riêng.

### Bài tập 7 — Random data

Test tạo username ngẫu nhiên nhưng không ghi seed. Khi CI fail, developer không tái hiện được.

**Câu hỏi:** Cần thay đổi gì?

**Đáp án gợi ý:** Dùng seed riêng và ghi seed/input khi failure; truyền random generator vào test; tránh global random state dùng chung. Nếu giá trị ngẫu nhiên không cần thiết, dùng ID duy nhất có thể tái tạo từ test run.

### Bài tập 8 — Fixture scope

Một fixture session-scoped tạo object cart. Nhiều test cùng thêm/xóa sản phẩm trong cart.

**Câu hỏi:** Vì sao scope này nguy hiểm? Chọn scope nào?

**Đáp án gợi ý:** State cart bị thay đổi và tồn tại qua nhiều test, nên test phụ thuộc thứ tự. Dùng function-scoped fixture hoặc tạo cart mới cho từng test. Chỉ dùng session scope cho resource bất biến hoặc được cô lập bên trong từng test.

## 16. Ví dụ quy trình khắc phục một suite phụ thuộc thứ tự

Giả sử CI báo:

- Test đăng nhập pass khi chạy sau test đăng ký.
- Test đăng nhập fail khi chạy riêng.
- Test chạy lần hai fail vì email đã tồn tại.

Quy trình:

1. **Ghi nhận:** lưu test ID, build, thứ tự, dữ liệu và failure message.
2. **Tái hiện:** chạy test đăng nhập riêng và sau test đăng ký.
3. **Tìm state dùng chung:** kiểm tra user record, fixture và email cố định.
4. **Xác định claim:** test đăng nhập cần xác minh xác thực với một tài khoản hợp lệ.
5. **Sửa setup:** test tự tạo tài khoản với email riêng theo test run.
6. **Sửa cleanup:** xóa đúng tài khoản do test tạo, không xóa toàn bảng.
7. **Kiểm tra lại:** chạy riêng, shuffled suite và parallel suite.
8. **Ghi kết quả:** test không còn phụ thuộc test đăng ký; dữ liệu và cleanup được cô lập.

Không nên chỉ thay thứ tự test để đăng ký luôn chạy trước. Điều đó giữ nguyên phụ thuộc và làm suite dễ hỏng khi thêm hoặc sắp xếp test.

## 17. Tiêu chí chấp nhận một test độc lập

Một test có thể được review là độc lập khi:

- Mục tiêu và oracle rõ ràng.
- Tiền điều kiện được tạo hoặc xác minh trong chính test/scenario.
- Không cần test khác chạy trước.
- Kết quả không phụ thuộc dữ liệu tồn dư từ lần chạy trước.
- Tài nguyên được cô lập hoặc chia sẻ có kiểm soát.
- Cleanup có phạm vi và an toàn.
- Test có thể chạy riêng với kết quả ổn định.
- Thay đổi thứ tự suite không làm thay đổi kết quả.
- Chạy song song không tạo tranh chấp ngoài mục tiêu test.
- Nếu có phụ thuộc có chủ đích, nó được mô tả như một workflow/scenario.

Đây là tiêu chí review, không phải lời bảo đảm tuyệt đối. Dependency ngoài, hạ tầng và hệ thống phân tán vẫn có thể tạo biến thiên; cần ghi rõ điều kiện và giới hạn.

## 18. Checklist trước khi hoàn tất test

- [ ] Test có tên và mục tiêu riêng.
- [ ] Arrange tạo đủ dữ liệu và tiền điều kiện.
- [ ] Không phụ thuộc thứ tự hoặc kết quả của test khác.
- [ ] Dữ liệu và định danh không va chạm.
- [ ] Shared state, global settings và singleton được kiểm soát.
- [ ] Clock, timezone và random seed được xác định.
- [ ] File, cache, queue và external resource được cô lập.
- [ ] Teardown/cleanup chạy an toàn cả khi failure.
- [ ] Test chạy riêng và trong suite cho kết quả nhất quán.
- [ ] Đã xem xét shuffled order và parallel execution khi phù hợp.
- [ ] Workflow phụ thuộc được tổ chức thành scenario có chủ đích.
- [ ] Evidence và giới hạn môi trường được ghi lại.

---

## Ghi nhớ

Một test độc lập tự chuẩn bị điều kiện, sở hữu hoặc cô lập dữ liệu, kiểm tra hành vi theo oracle và không để lại trạng thái ảnh hưởng test khác. Phụ thuộc ẩn thường đến từ database, file, cache, queue, global state, clock, random, dependency ngoài và cleanup không đúng phạm vi. Hãy dùng Arrange–Act–Assert, fixture có scope phù hợp, dữ liệu/namespace riêng, clock và seed kiểm soát được, teardown an toàn; sau đó chạy test riêng, đổi thứ tự và chạy song song khi phù hợp. Một workflow nhiều bước vẫn hợp lệ nếu được tổ chức thành scenario có mục tiêu và vòng đời rõ. **Độc lập với thứ tự giúp mỗi kết quả test có thể giải thích, tái hiện và tin cậy hơn.**
