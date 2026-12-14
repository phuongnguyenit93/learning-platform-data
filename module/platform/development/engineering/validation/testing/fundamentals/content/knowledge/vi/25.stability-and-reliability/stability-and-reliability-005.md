# Trạng thái dùng chung và phụ thuộc thứ tự thực thi

> **Chương: Độ ổn định và tin cậy** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một test có thể pass khi chạy riêng nhưng fail khi chạy cùng suite; cũng có test chỉ pass nếu một test khác đã chạy trước. Những hiện tượng này thường xuất phát từ trạng thái dùng chung bị thay đổi mà không được quản lý: dữ liệu trong database, cache, file, queue, biến toàn cục, singleton, clock, cấu hình hoặc tài nguyên bên ngoài. Khi nhiều test cùng đọc/ghi các trạng thái đó, kết quả có thể phụ thuộc thứ tự, thời điểm và mức độ song song. Bài học này giúp nhận diện trạng thái dùng chung, hiểu cơ chế gây phụ thuộc thứ tự và race condition, chọn cách cô lập hoặc quản lý vòng đời tài nguyên, rồi điều tra failure một cách có hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích shared state, mutable state, state leakage và order-dependent test.
2. Phân biệt phụ thuộc thứ tự thực thi với race condition do chạy đồng thời.
3. Nhận diện trạng thái dùng chung trong tiến trình, database, file, cache, queue, cấu hình và dịch vụ ngoài.
4. Phân tích cách setup, teardown, fixture scope và cleanup tạo hoặc loại bỏ phụ thuộc ẩn.
5. Chọn chiến lược cô lập: dữ liệu riêng, namespace, resource tạm, reset có kiểm soát hoặc serialization có chủ đích.
6. Thiết kế test có trạng thái ban đầu xác định và có thể tái hiện.
7. Dùng chạy lặp, đảo thứ tự, chạy song song và bisection để phát hiện test phụ thuộc.
8. Phân biệt test workflow có chủ đích với test độc lập bị ràng buộc ngầm vào test khác.
9. Ghi nhận giới hạn khi tài nguyên phải dùng chung và thiết lập quy tắc phối hợp phù hợp.

## 2. Trạng thái dùng chung là gì?

**State (trạng thái)** là thông tin mô tả tình trạng hiện tại của một đối tượng hoặc hệ thống. Trạng thái có thể là số dư tài khoản, trạng thái đơn hàng, giá trị biến, nội dung file, message trong queue hoặc cấu hình đang được tiến trình sử dụng.

**Shared state (trạng thái dùng chung)** là trạng thái có thể được truy cập bởi nhiều thành phần, test, thread, process hoặc lần chạy khác nhau.

**Mutable shared state (trạng thái dùng chung có thể thay đổi)** là trạng thái mà nhiều bên có thể đọc và ghi. Đây là nguồn rủi ro lớn vì một bên thay đổi có thể làm thay đổi điều kiện của bên khác.

Ví dụ:

- Hai test cùng cập nhật một tài khoản trong database.
- Nhiều test dùng chung một object fixture có thể thay đổi.
- Một test thay đổi biến môi trường và không khôi phục.
- Một test đọc message đầu tiên trong queue dùng chung.
- Một singleton lưu cache giữa các test.
- Hai test cùng ghi một file hoặc cùng dùng một mailbox.

### 2.1. Shared state không nhất thiết là global variable

Trạng thái dùng chung có thể nằm ở bất cứ đâu:

| Phạm vi | Ví dụ | Ai có thể chia sẻ? |
| --- | --- | --- |
| Biến trong test process | Global variable, singleton, module cache | Nhiều test trong cùng process |
| Thread | Object mutable được nhiều thread truy cập | Các thread trong một process |
| Database | Bản ghi, sequence, schema, transaction | Nhiều test/process/ứng dụng |
| Filesystem | File, thư mục, lock file | Nhiều test/process |
| Cache | Key/value, session, distributed cache | Nhiều service/test |
| Queue/event broker | Message, consumer offset, group | Nhiều producer/consumer/test |
| Dịch vụ ngoài | Sandbox merchant, mailbox, API quota | Nhiều test hoặc nhóm |
| Môi trường | Environment variable, feature flag, timezone | Nhiều test hoặc toàn bộ process |

### 2.2. Trạng thái bất biến và trạng thái có thể thay đổi

Không phải mọi tài nguyên dùng chung đều nguy hiểm như nhau:

- **Immutable shared data:** dữ liệu được tạo một lần và không thay đổi trong thời gian test. Có thể chia sẻ an toàn hơn nếu không có đường ghi hoặc mutation.
- **Mutable shared data:** dữ liệu có thể bị thay đổi. Cần cô lập, đồng bộ hoặc reset có kiểm soát.
- **External state:** trạng thái nằm ngoài process, ví dụ database hoặc provider sandbox. Khó reset hoàn toàn và có thể bị người khác thay đổi.

Một object được khai báo là constant nhưng chứa list/dictionary mutable vẫn có thể bị sửa. Cần xét khả năng mutation thực tế, không chỉ tên biến hoặc cách khai báo.

## 3. Phụ thuộc thứ tự thực thi là gì?

**Order-dependent test** là test có kết quả thay đổi theo việc test khác đã chạy trước hay chưa, hoặc theo thứ tự thực thi trong suite.

Ví dụ:

- Test A tạo user.
- Test B đăng nhập bằng user đó nhưng không tự tạo.
- A rồi B: pass.
- Chạy riêng B: fail.

Test B đang dựa vào trạng thái do A tạo ra. Nếu A được đổi tên, skip hoặc chạy ở worker khác, B có thể fail.

### 3.1. Cơ chế phụ thuộc

Giả sử trạng thái ban đầu là S0:

```mermaid
flowchart TD
    S0["Trạng thái ban đầu S0"] --> A["Test A: tạo hoặc sửa dữ liệu"]
    A --> S1["Trạng thái sau A: S1"]
    S1 --> B["Test B: đọc dữ liệu và kiểm tra"]
    B --> R["Kết quả B phụ thuộc A"]
    S0 --> B2["Chạy riêng B"]
    B2 --> R2["Kết quả khác vì chưa có A"]
```

Test B không tự thiết lập điều kiện của nó. Nó chỉ pass trong một lịch sử thực thi cụ thể.

### 3.2. Các kiểu phụ thuộc phổ biến

| Kiểu phụ thuộc | Biểu hiện |
| --- | --- |
| Setup dependency | Test B cần dữ liệu do A tạo |
| Cleanup dependency | Test B chỉ pass vì A đã dọn trạng thái |
| Mutation dependency | A sửa object mà B đọc |
| Sequence dependency | Test giả định ID tăng hoặc thứ tự bản ghi cụ thể |
| Cache dependency | B đọc cache do A làm nóng hoặc xóa |
| Queue dependency | B đọc message do A gửi |
| Configuration dependency | A thay đổi config mà B cần |
| Timing dependency | B chỉ pass khi A chạy đủ lâu hoặc scheduler đã kích hoạt |

### 3.3. Không phải mọi thứ tự đều sai

Một workflow test có thể cố ý xác minh chuỗi hành động như đăng ký, xác minh email rồi đăng nhập. Khi đó các bước là một scenario thống nhất có tiền điều kiện, dữ liệu và kết quả chung.

Phụ thuộc trở thành vấn đề khi những test được xem là độc lập lại âm thầm dựa vào trạng thái do test khác để lại. Nếu thứ tự là một phần của mục tiêu, hãy thể hiện nó trong cùng scenario hoặc workflow, không dựa vào vị trí test trong suite.

## 4. Phân biệt phụ thuộc thứ tự với race condition

Hai vấn đề thường bị nhầm:

**Order dependency** xảy ra khi một test chạy trước làm thay đổi trạng thái khiến test sau có kết quả khác. Vấn đề có thể xảy ra ngay cả khi suite chạy tuần tự.

**Race condition** xảy ra khi kết quả phụ thuộc vào sự xen kẽ thời điểm thực thi của nhiều thao tác đồng thời. Nó thường lộ ra khi chạy song song hoặc khi scheduler thay đổi thứ tự giữa các thao tác.

| Khía cạnh | Order dependency | Race condition |
| --- | --- | --- |
| Điều kiện | Test trước để lại trạng thái cho test sau | Nhiều thao tác đồng thời tranh chấp trạng thái |
| Có cần chạy song song? | Không | Thường có, hoặc cần xen kẽ thao tác |
| Dấu hiệu | Đảo thứ tự làm test đổi kết quả | Chạy song song/lặp lại mới dễ tái hiện |
| Ví dụ | Test A tạo user, test B dùng user | Hai request cùng trừ số lượng cuối |
| Cách xử lý | Tự chuẩn bị dữ liệu, cô lập, cleanup | Đồng bộ đúng, transaction/locking, invariant và test concurrency |

Một test suite có thể có cả hai vấn đề. Cô lập dữ liệu giữa test giúp tránh nhiễm chéo, nhưng không thay thế kiểm thử concurrency của chính sản phẩm.

## 5. Những nguồn trạng thái dùng chung thường gặp

### 5.1. Biến toàn cục, singleton và module state

Ví dụ:

```python
CURRENT_USER = None
CACHE = {}


def test_admin_access():
    global CURRENT_USER
    CURRENT_USER = {"role": "admin"}
    assert CURRENT_USER["role"] == "admin"


def test_guest_access():
    # Test này có thể đọc nhầm CURRENT_USER từ test trước
    assert CURRENT_USER is None
```

Test đầu thay đổi biến toàn cục và không khôi phục. Test sau giả định trạng thái ban đầu là None. Kết quả phụ thuộc thứ tự.

**Cách giảm rủi ro:**

- Truyền trạng thái qua tham số hoặc fixture riêng.
- Tránh global mutable state.
- Nếu buộc phải thay đổi global, lưu giá trị cũ và khôi phục trong finally/teardown.
- Không chạy song song test cùng sửa global state.
- Reset singleton qua API được thiết kế rõ ràng; tránh patch nội bộ tùy tiện.

### 5.2. Database

Các dạng nhiễm trạng thái:

- Test tạo bản ghi nhưng không xóa.
- Dùng email/username cố định gây trùng.
- Test giả định bảng rỗng.
- Test cập nhật cùng một bản ghi.
- Cleanup xóa cả dữ liệu do test khác tạo.
- Sequence hoặc auto-increment bị giả định có giá trị cố định.
- Transaction rollback không bao phủ connection hoặc service khác.

**Biện pháp:**

- Tạo dữ liệu theo test với ID riêng.
- Dùng database/schema/tenant riêng khi cần.
- Xóa đúng bản ghi thuộc test.
- Không dùng count toàn bảng làm oracle khi nhiều test cùng ghi.
- Xác minh trạng thái ban đầu thay vì giả định.
- Dùng transaction rollback khi ranh giới transaction thực sự bao phủ thao tác.

### 5.3. Filesystem và object storage

- Test dùng cùng file path và ghi đè nhau.
- File tạm còn lại từ lần chạy trước.
- Test đọc output của test khác.
- Tên file dựa trên timestamp có thể trùng.
- Cleanup xóa cả thư mục dùng chung.

Nên tạo thư mục/prefix riêng theo test hoặc run ID, giữ danh sách tài nguyên do test tạo và chỉ xóa trong phạm vi đó.

### 5.4. Cache và session

- Test A ghi cache key; test B đọc giá trị cũ.
- Một test xóa cache toàn cục làm test khác mất dữ liệu.
- Session dùng chung khiến test đăng nhập ảnh hưởng test phân quyền.
- TTL phụ thuộc clock thật hoặc môi trường.

Dùng cache key namespace riêng, session riêng và clock có thể điều khiển. Nếu mục tiêu là kiểm tra cache invalidation, hãy xác minh đúng key và điều kiện; tránh xóa toàn bộ cache dùng chung.

### 5.5. Queue, event và consumer offset

- Queue còn message từ test trước.
- Test đọc message đầu tiên và giả định đó là message của nó.
- Hai consumer group dùng chung offset.
- Cleanup xóa message của test khác.
- Event đến trễ làm test sau đọc nhầm.

Dùng correlation ID/test run ID, topic hoặc queue riêng khi phù hợp, consumer group riêng và lọc message theo định danh. Không giả định queue rỗng nếu broker dùng chung.

### 5.6. Cấu hình và environment variables

- Test đổi timezone, locale hoặc feature flag toàn cục.
- Test đặt biến môi trường nhưng không khôi phục.
- Test dùng chung file config và sửa trực tiếp.
- Một test bật chế độ mock khiến test sau không gọi dependency thật.

Lưu cấu hình cũ, thay đổi trong scope test và khôi phục dù test fail. Với test chạy song song, ưu tiên inject config theo instance thay vì sửa process-global state.

### 5.7. Clock, random và scheduler

- Test phụ thuộc ngày hiện tại hoặc múi giờ máy.
- Fake clock được chia sẻ và một test advance thời gian cho test khác.
- Random generator dùng chung bị tiêu thụ theo thứ tự khác nhau.
- Scheduler hoặc background worker chạy giữa hai assertion.

Inject clock/generator riêng cho test; ghi seed khi dùng random; điều khiển scheduler trong test. Không dùng sleep cố định để mong một background job hoàn tất.

### 5.8. Dịch vụ ngoài và tài khoản sandbox

- Nhiều test dùng chung merchant hoặc mailbox.
- Provider rate limit làm test sau fail.
- Test tạo subscription/webhook nhưng không hủy.
- Dữ liệu provider thay đổi bởi người hoặc job khác.

Dùng tài khoản/prefix riêng nếu có thể, correlation ID, giới hạn tần suất và cleanup theo API. Ghi rõ phần nào phụ thuộc trạng thái sandbox bên ngoài.

## 6. Vòng đời trạng thái: setup, act và cleanup

Một test đáng tin phải xác định ai sở hữu trạng thái và trạng thái tồn tại trong bao lâu.

### 6.1. Arrange – Act – Assert – Cleanup

1. **Arrange:** tạo tài nguyên, dữ liệu và trạng thái ban đầu riêng.
2. **Act:** thực hiện hành động cần kiểm tra.
3. **Assert:** quan sát kết quả theo oracle.
4. **Cleanup:** giải phóng hoặc xóa đúng tài nguyên do test tạo.

Cleanup cần chạy kể cả khi assertion fail hoặc test timeout. Nếu cleanup thất bại, phải ghi nhận vì nó có thể gây nhiễm trạng thái cho lần chạy sau.

### 6.2. Mỗi test nên sở hữu dữ liệu có thể thay đổi

Ví dụ tạo user riêng:

```python
from uuid import uuid4


def test_user_can_sign_in(user_repository, auth_service):
    email = f"user-{uuid4()}@example.test"
    user = user_repository.create(
        email=email,
        password="correct-password",
        active=True,
    )

    result = auth_service.sign_in(email, "correct-password")

    assert result.authenticated is True
    assert result.user_id == user.id
```

ID ngẫu nhiên giúp tránh va chạm, nhưng khi test fail cần lưu email/ID được tạo để điều tra và cleanup. Nếu cần tái hiện tuyệt đối, dùng run ID và seed có thể ghi nhận thay vì random không kiểm soát.

### 6.3. Fixture scope

| Scope | Vòng đời | Rủi ro nếu chứa mutable state |
| --- | --- | --- |
| Function/test | Tạo và hủy mỗi test | Thấp hơn nếu fixture thực sự tạo mới |
| Class | Dùng chung trong một class | Test trong class có thể làm thay đổi nhau |
| Module | Dùng chung trong một file test | Nhiễm trạng thái giữa nhiều test |
| Session/run | Dùng cả test run | Phạm vi ảnh hưởng lớn, dễ phụ thuộc thứ tự |

Fixture scope rộng không mặc nhiên sai. Có thể dùng chung server hoặc dữ liệu bất biến; nhưng object mutable và tài nguyên có side effect cần được cô lập hoặc reset rõ ràng.

### 6.4. Cleanup phải theo ownership

Không dùng cleanup toàn cục trên tài nguyên được nhiều test sử dụng. Ưu tiên:

- Xóa theo ID do test tạo.
- Xóa theo namespace/test run.
- Dùng schema/database riêng cho worker.
- Dùng TTL cho resource tạm khi có hỗ trợ.
- Ghi nhận cleanup failure và có quy trình dọn rác riêng.

## 7. Chiến lược quản lý shared state

Không phải lúc nào cũng có thể tạo tài nguyên riêng hoàn toàn. Chọn chiến lược theo loại state và mục tiêu test.

| Chiến lược | Cách làm | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Fresh resource | Tạo mới cho mỗi test | Object, user, file, record | Tốn thời gian/tài nguyên |
| Namespace riêng | Prefix theo test/worker/run | DB schema, cache key, queue, bucket | Cần quản lý namespace và cleanup |
| Immutable fixture | Dùng dữ liệu chỉ đọc | Reference data ổn định | Không phù hợp nếu test cần mutation |
| Reset có kiểm soát | Khôi phục trạng thái xác định | Local test DB, fake, simulator | Reset phải bao phủ mọi state liên quan |
| Transaction rollback | Rollback sau test | DB operations cùng transaction | Không rollback side effect ngoài DB |
| Snapshot/restore | Khôi phục snapshot trước test | Môi trường tích hợp có thể reset | Tốn thời gian, cần tránh ghi đè thay đổi của người khác |
| Serialization/lock | Chạy tuần tự hoặc khóa resource | Tài nguyên độc quyền không thể tách | Giảm throughput, cần lock timeout |
| Fake/simulator | Thay dependency bên ngoài | Unit/component và lỗi khó tái hiện | Không chứng minh tích hợp thật |

### 7.1. Tạo mới thường an toàn hơn reset toàn cục

Reset toàn cục có thể:

- Xóa dữ liệu của test khác đang chạy.
- Làm mất trạng thái do nhóm khác tạo.
- Không reset được cache/provider/queue.
- Tạo khoảng thời gian giữa reset và setup khiến test khác xen vào.

Nếu có thể, tạo dữ liệu mới với định danh riêng và cleanup đúng ownership. Reset toàn bộ chỉ phù hợp trong môi trường độc quyền hoặc quy trình đã khóa tài nguyên.

### 7.2. Namespace theo test run

Ví dụ tên tài nguyên:

```text
run-20261214-worker-2-test-order-017
```

Namespace có thể được dùng cho:

- Database schema hoặc tenant.
- Cache key prefix.
- Object storage path.
- Queue/topic hoặc consumer group.
- Email alias hoặc external reference.

Không đưa secret hoặc dữ liệu cá nhân vào tên namespace. Định danh nên ngắn, duy nhất trong phạm vi cần thiết và có thể liên kết tới test report.

## 8. Phụ thuộc thứ tự do setup và cleanup

### 8.1. Setup không đầy đủ

Test B không tự tạo tài khoản, mà đọc một tài khoản được seed bởi test A. Khi A không chạy hoặc seed thay đổi, B fail.

**Cách sửa:** B tự tạo account trong Arrange hoặc gọi factory/fixture có contract rõ. Nếu mục tiêu là kiểm tra toàn bộ quy trình đăng ký rồi đăng nhập, gộp hai bước thành một workflow test.

### 8.2. Cleanup quá muộn hoặc không chạy

Test A tạo file tạm; teardown chỉ chạy khi test pass. Nếu assertion fail, file còn lại và test A lần sau đọc nhầm file cũ.

**Cách sửa:** dùng finally/fixture teardown, tên file riêng, kiểm tra file được tạo trong run hiện tại và báo cleanup failure.

### 8.3. Cleanup quá rộng

Test A xóa tất cả bản ghi trong bảng Orders. Test B đang dùng một order riêng nhưng bị xóa giữa chừng.

**Cách sửa:** xóa theo ID/namespace hoặc dùng database riêng. Không dùng truncate toàn bảng trong môi trường shared.

### 8.4. Fixture mutable dùng chung

```python
import pytest


@pytest.fixture(scope="module")
def shared_cart():
    return {"items": []}


def test_add_item(shared_cart):
    shared_cart["items"].append("BOOK")
    assert len(shared_cart["items"]) == 1


def test_cart_starts_empty(shared_cart):
    # Phụ thuộc test_add_item đã chạy hay chưa
    assert shared_cart["items"] == []
```

Fixture module-scoped trả cùng một dictionary mutable. Test đầu sửa object; test sau thấy thay đổi.

Phiên bản cô lập:

```python
@pytest.fixture
def cart():
    return {"items": []}


def test_add_item(cart):
    cart["items"].append("BOOK")
    assert cart["items"] == ["BOOK"]


def test_cart_starts_empty(cart):
    assert cart["items"] == []
```

Mỗi test nhận một object mới. Nếu fixture tốn kém và cần dùng scope rộng, có thể giữ resource bất biến dùng chung nhưng tạo state mutable riêng bên trong từng test.

## 9. Shared state và chạy song song

Chạy song song có thể làm lộ lỗi mà chạy tuần tự không thấy. Hai test cùng thao tác trên một tài nguyên có thể xen kẽ:

1. Test A đọc số lượng tồn là 1.
2. Test B đọc số lượng tồn là 1.
3. A giữ sản phẩm và ghi tồn còn 0.
4. B cũng giữ sản phẩm dựa trên giá trị đã đọc.
5. Kết quả có thể bán vượt tồn nếu sản phẩm không bảo vệ invariant.

Đây là race condition trong hệ thống cần được kiểm tra và xử lý bằng transaction, locking, optimistic concurrency hoặc cơ chế phù hợp.

### 9.1. Không nhầm isolation của test với concurrency safety của sản phẩm

- Nếu hai test không cần dùng cùng account, hãy cho chúng account riêng để tránh test interference.
- Nếu mục tiêu là kiểm tra hai request cùng tranh chấp một account/stock, hãy thiết kế concurrency test có chủ đích.

Không cô lập dữ liệu trong concurrency test đến mức loại bỏ chính điều kiện tranh chấp đang cần kiểm tra.

### 9.2. Cách đồng bộ trong concurrency test

- Dùng barrier/latch để đưa các worker tới điểm bắt đầu có kiểm soát.
- Dùng dữ liệu xác định và giới hạn số worker.
- Ghi timestamp, request ID và trạng thái quan sát được.
- Xác minh invariant cuối, không chỉ kiểm tra từng response.
- Có timeout và cleanup để tránh test treo.

### 9.3. Tài nguyên không thể chia nhỏ

Một số test phải dùng chung thiết bị, sandbox account hoặc một môi trường duy nhất. Có thể:

- Khóa tài nguyên theo test run.
- Đặt lịch chạy tuần tự.
- Dùng lease có thời hạn và owner rõ.
- Đặt timeout/heartbeat cho lock.
- Đảm bảo release lock trong finally.

Serialization là giải pháp vận hành khi không thể cô lập, nhưng không nên dùng để che giấu một race condition thuộc sản phẩm.

## 10. Phát hiện test phụ thuộc thứ tự

### 10.1. Chạy riêng

Chọn test nghi ngờ và chạy riêng:

- Fail riêng nhưng pass trong suite: có thể thiếu setup và dựa vào trạng thái do test trước tạo.
- Pass riêng nhưng fail trong suite: có thể bị test trước làm nhiễm state.
- Kết quả thay đổi qua các lần chạy riêng: có thể phụ thuộc timing, random, external state hoặc cleanup.

### 10.2. Đảo thứ tự

Chạy suite theo thứ tự ngẫu nhiên hoặc đảo thứ tự có kiểm soát. Khi failure xảy ra:

- Lưu seed hoặc danh sách thứ tự.
- Xác định test chạy ngay trước test fail.
- Tái hiện bằng cặp test tối thiểu.
- Kiểm tra tài nguyên mà cả hai cùng truy cập.

### 10.3. Chạy lặp

Chạy test hoặc suite nhiều lần để tìm lỗi phụ thuộc trạng thái tồn dư. Cần ghi nhận:

- Run ID.
- Seed.
- Build và environment.
- Worker/process.
- Thứ tự test.
- Dữ liệu và resource ID.
- Kết quả từng lần, bao gồm retry.

Không chỉ ghi kết quả pass cuối cùng nếu trước đó đã có failure.

### 10.4. Chạy song song

Nếu test pass tuần tự nhưng fail song song, kiểm tra:

- Database record dùng chung.
- Fixture hoặc singleton mutable.
- File/cache key/queue dùng chung.
- Cleanup của test này xóa tài nguyên test khác.
- External rate limit hoặc account quota.
- Race condition trong test harness hoặc sản phẩm.

### 10.5. Bisection

Với suite lớn, có thể chia danh sách test để tìm test gây nhiễm:

1. Chạy một nửa suite rồi test fail.
2. Chạy nửa còn lại rồi test fail.
3. Thu hẹp nhóm test làm thay đổi kết quả.
4. Tiếp tục đến khi tìm được test hoặc cặp test tối thiểu.
5. Xác định resource/state cụ thể và sửa nguyên nhân.

Bisection giúp tìm nguồn thay đổi, nhưng không thay thế phân tích ownership và lifecycle của tài nguyên.

## 11. Quy trình điều tra một failure phụ thuộc trạng thái

1. **Ghi nhận hiện tượng:** test ID, build, môi trường, thời điểm, thứ tự và worker.
2. **Tái hiện riêng:** xác định test có tự chuẩn bị đủ state không.
3. **Tái hiện theo cặp:** chạy test nghi ngờ trước/sau test fail.
4. **Lập bản đồ tài nguyên:** database, cache, file, queue, config, global state và provider.
5. **So sánh trước/sau:** xác định test trước đã tạo, sửa hoặc xóa điều gì.
6. **Kiểm tra setup/teardown:** fixture scope, cleanup khi failure và reset.
7. **Phân loại:** order dependency, race condition, external instability, product defect hoặc test harness defect.
8. **Sửa nguyên nhân:** ownership, namespace, fresh resource, transaction, lock hoặc clock.
9. **Xác minh:** chạy riêng, đảo thứ tự, lặp và song song theo mục tiêu.
10. **Ghi lại:** mô tả nguyên nhân, biện pháp và giới hạn còn lại.

Không nên chỉ đổi thứ tự test hoặc thêm retry để làm pipeline xanh. Cách đó giữ nguyên phụ thuộc và có thể che giấu failure thật.

## 12. Công cụ và kỹ thuật hỗ trợ

### 12.1. Test runner

Các test runner thường hỗ trợ:

- Chạy một test cụ thể.
- Chạy theo marker/tag.
- Chạy lại test fail.
- Randomize order bằng plugin hoặc tùy chọn.
- Chạy song song bằng worker.
- Xuất log/seed để tái hiện.

Tùy chọn cụ thể phụ thuộc framework và plugin đã cài. Cần xác minh cấu hình dự án trước khi dùng lệnh.

### 12.2. Resource naming

Đặt tên tài nguyên theo run/test/worker giúp:

- Tìm dữ liệu gây failure.
- Cleanup chính xác.
- Tránh collision.
- Liên kết log với test report.

### 12.3. Observability

Log/trace nên ghi:

- Test run ID và correlation ID.
- Resource ID hoặc namespace.
- Worker/process.
- Request sequence và timestamp.
- Cleanup result.

Không ghi secret, token hoặc dữ liệu nhạy cảm không cần thiết vào log.

### 12.4. Static review và code review

Khi review test, tìm:

- Global mutable variable.
- Fixture scope quá rộng.
- Hard-coded IDs hoặc file path.
- Cleanup toàn cục.
- Environment variable không khôi phục.
- Test đọc dữ liệu do test khác tạo.
- Queue consumer đọc message không lọc correlation ID.
- Retry/sleep không có căn cứ.

## 13. Khi nào có thể dùng chung trạng thái?

Chia sẻ state có thể hợp lệ nếu có kiểm soát:

- Dữ liệu reference bất biến.
- Server hoặc container dùng chung nhưng mỗi test có session/namespace riêng.
- Schema dùng chung nhưng mỗi test sở hữu record có ID riêng và không sửa cùng bản ghi.
- Cache dùng chung nhưng key tách biệt và test không xóa toàn cục.
- Tài nguyên độc quyền được khóa và lịch chạy tuần tự có chủ đích.

Trước khi chia sẻ, hãy trả lời:

1. Ai sở hữu trạng thái?
2. Ai được đọc và ghi?
3. Vòng đời bắt đầu/kết thúc khi nào?
4. Có thể reset hoặc tái tạo không?
5. Nếu một test fail giữa chừng thì trạng thái còn lại ra sao?
6. Test khác có thể quan sát hoặc thay đổi trạng thái đó không?

Nếu không trả lời được, trạng thái đang được chia sẻ mà chưa có hợp đồng quản lý rõ.

## 14. Workflow nhiều bước và test độc lập

Một chuỗi nghiệp vụ có thể cần nhiều trạng thái liên tiếp:

```mermaid
flowchart TD
    A["Tạo tài khoản"] --> B["Xác minh email"]
    B --> C["Đăng nhập"]
    C --> D["Thực hiện giao dịch"]
    D --> E["Kiểm tra lịch sử"]
```

Đây là một workflow test hợp lệ nếu mục tiêu là xác minh hành trình người dùng. Nên:

- Tạo dữ liệu riêng cho toàn workflow.
- Ghi rõ bước nào tạo trạng thái cho bước tiếp.
- Nếu một bước fail, dừng hoặc báo trạng thái các bước sau là blocked.
- Cleanup toàn bộ resource do workflow tạo.
- Không để test độc lập khác dựa vào tài khoản hoặc giao dịch của workflow.

Nếu cần test riêng bước đăng nhập, test đó phải tự tạo user hoặc nhận fixture được quản lý độc lập. Không yêu cầu test đăng ký phải chạy trước trong suite.

## 15. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng fixture mutable ở scope rộng | Test sau thấy mutation của test trước | Dùng fixture riêng hoặc giữ fixture chung bất biến |
| Dùng ID/email cố định | Trùng dữ liệu giữa run/worker | Tạo ID riêng theo test/run |
| Cleanup toàn bảng | Xóa dữ liệu test khác | Cleanup theo ownership/namespace |
| Giả định queue rỗng | Đọc nhầm event cũ | Correlation ID và consumer scope riêng |
| Sửa global config không khôi phục | Test sau chạy trong cấu hình sai | Inject config hoặc restore trong teardown |
| Chỉ chạy suite theo thứ tự cố định | Phụ thuộc ẩn không được phát hiện | Random order và chạy test riêng |
| Dùng retry để che failure | Che giấu nhiễm state hoặc race | Điều tra nguyên nhân và lưu mọi lần fail |
| Tuần tự hóa tất cả test | Pipeline chậm, race của sản phẩm có thể bị bỏ sót | Cô lập test thường; chỉ khóa resource độc quyền |
| Dùng reset toàn cục trên môi trường shared | Ảnh hưởng nhóm khác | Database/namespace riêng hoặc reset có lock |
| Gộp các test rời thành phụ thuộc ngầm | Khó chạy riêng và bảo trì | Tạo workflow scenario rõ ràng hoặc tự setup |

## 16. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Nhận diện state leakage

Test A thêm sản phẩm vào một cart dùng chung. Test B kiểm tra cart mới phải rỗng. B chỉ fail khi chạy sau A.

**Câu hỏi:** Nguyên nhân là gì? Nêu hai cách sửa.

**Đáp án gợi ý:** Hai test dùng chung mutable cart. Dùng cart mới cho mỗi test hoặc tạo cart ID riêng; nếu fixture dùng chung chỉ nên chứa cấu hình bất biến.

### Bài tập 2 — Database cleanup

Test A xóa toàn bộ bảng Orders sau khi chạy. Test B chạy song song và đang đọc order của chính nó.

**Câu hỏi:** Vì sao cleanup sai? Nên thay đổi gì?

**Đáp án gợi ý:** Cleanup không tôn trọng ownership và có thể xóa dữ liệu test khác. Dùng database/schema/tenant riêng hoặc xóa đúng order ID do test tạo.

### Bài tập 3 — Phụ thuộc thứ tự

Test đăng nhập pass trong suite nhưng fail khi chạy riêng vì không có user.

**Câu hỏi:** Có nên ép test đăng ký chạy trước?

**Đáp án gợi ý:** Không nếu hai test được xem là độc lập. Test đăng nhập tự tạo user trong Arrange. Nếu mục tiêu là đăng ký rồi đăng nhập, gộp thành một workflow scenario.

### Bài tập 4 — Race condition

Hai test song song cùng giữ sản phẩm cuối cùng. Mỗi test đều đọc tồn kho bằng 1 và cả hai đều thành công.

**Câu hỏi:** Đây là order dependency hay race condition? Cần test gì?

**Đáp án gợi ý:** Đây là race condition trong xử lý đồng thời. Tạo concurrency test có barrier để hai request tranh chấp cùng stock; xác minh invariant chỉ một reservation thành công và tồn kho không âm. Sản phẩm cần transaction/locking hoặc cơ chế concurrency control phù hợp.

### Bài tập 5 — Queue dùng chung

Test B đọc message đầu tiên trong queue và fail ngẫu nhiên khi test A chạy trước.

**Câu hỏi:** Cách cô lập phù hợp?

**Đáp án gợi ý:** Dùng queue/topic/consumer group riêng nếu có thể; nếu không, gắn correlation ID riêng và chỉ đọc message thuộc test B. Không xóa toàn queue dùng chung.

### Bài tập 6 — Global timezone

Một test đổi timezone toàn process rồi fail trước teardown. Các test sau kiểm tra ngày và giờ sai.

**Câu hỏi:** Làm thế nào giảm rủi ro?

**Đáp án gợi ý:** Tránh global timezone bằng cách inject clock/timezone vào component. Nếu bắt buộc thay global, khôi phục trong finally/fixture teardown và không chạy song song các test cùng sửa cấu hình.

### Bài tập 7 — Shared sandbox account

Nhiều test dùng chung một tài khoản payment sandbox; provider giới hạn số giao dịch mỗi phút.

**Câu hỏi:** Các yếu tố nào cần quản lý?

**Đáp án gợi ý:** Dùng account riêng nếu được cấp; nếu không, quản lý quota, lịch chạy, transaction reference, cleanup/void theo quy trình, correlation ID và giới hạn concurrency. Ghi rõ giới hạn phụ thuộc provider.

### Bài tập 8 — Phân biệt workflow

Một test tạo đơn, thanh toán và kiểm tra lịch sử giao dịch theo chuỗi.

**Câu hỏi:** Khi nào đây là thiết kế hợp lệ?

**Đáp án gợi ý:** Hợp lệ khi toàn bộ chuỗi là một scenario end-to-end có mục tiêu, dữ liệu riêng, bước và hậu điều kiện rõ, cleanup chung. Không hợp lệ nếu ba test độc lập phụ thuộc vào dữ liệu của nhau qua thứ tự suite.

## 17. Checklist review trạng thái dùng chung

### Nhận diện

- [ ] Đã xác định mọi trạng thái mutable mà test có thể đọc/ghi.
- [ ] Đã xem xét global, singleton, database, file, cache, queue, config và dịch vụ ngoài.
- [ ] Đã phân biệt state bất biến với state có thể thay đổi.
- [ ] Đã xác định ownership và vòng đời của từng tài nguyên.

### Cô lập và vòng đời

- [ ] Test tự tạo tiền điều kiện cần thiết.
- [ ] Dữ liệu có ID/namespace riêng khi cần.
- [ ] Fixture scope phù hợp với mutation.
- [ ] Cleanup chỉ xóa resource do test sở hữu.
- [ ] Teardown vẫn chạy khi assertion fail hoặc timeout.
- [ ] Reset không ảnh hưởng test/nhóm khác.

### Thứ tự và concurrency

- [ ] Test có thể chạy riêng.
- [ ] Kết quả không phụ thuộc test trước.
- [ ] Đã xem xét random/shuffled order.
- [ ] Đã kiểm tra chạy lặp khi có dấu hiệu flaky.
- [ ] Đã xem xét chạy song song và race condition.
- [ ] Workflow phụ thuộc được tổ chức thành scenario rõ.

### Bằng chứng

- [ ] Ghi test ID, build, environment, seed và thứ tự khi điều tra.
- [ ] Correlation ID liên kết được resource và event.
- [ ] Cleanup failure được quan sát.
- [ ] Kết quả test không bị retry che khuất.
- [ ] Giới hạn do tài nguyên dùng chung được ghi rõ.

---

## Ghi nhớ

Trạng thái dùng chung có thể nằm trong biến toàn cục, singleton, database, file, cache, queue, cấu hình, clock, random hoặc dịch vụ ngoài. Khi nhiều test cùng thay đổi trạng thái mà không quản lý ownership và vòng đời, kết quả có thể phụ thuộc thứ tự hoặc thời điểm chạy. Hãy phân biệt order dependency với race condition; tự chuẩn bị tiền điều kiện, dùng dữ liệu/namespace riêng, fixture scope phù hợp và cleanup theo ownership. Phát hiện phụ thuộc bằng cách chạy riêng, đảo thứ tự, chạy lặp và chạy song song; điều tra resource bị thay đổi trước khi thêm retry hoặc ép thứ tự. Workflow nhiều bước vẫn hợp lệ khi được tổ chức thành scenario có chủ đích. **Một suite đáng tin phải kiểm soát được trạng thái mà mỗi test đọc, thay đổi và để lại.**
