# Phát hiện dữ liệu dùng chung gây lỗi khi chạy song song

Một test suite có thể chạy ổn định khi thực thi tuần tự nhưng thất bại không đều khi chia cho nhiều worker. Một nguyên nhân phổ biến là các test cùng đọc hoặc sửa một tài nguyên dùng chung: tài khoản kiểm thử, giỏ hàng, đơn hàng, bản ghi database, file tạm, cache key, queue, cổng mạng hoặc dữ liệu seed. Khi nhiều test cùng thao tác, thứ tự hoàn tất không còn cố định. Một test có thể đọc dữ liệu sau khi test khác đã sửa, cleanup của test này có thể xóa dữ liệu test kia, hoặc hai worker có thể cùng tạo một bản ghi với định danh cố định.

Bài thực hành này hướng dẫn điều tra một lỗi chỉ xuất hiện khi chạy song song, xác định dữ liệu hoặc tài nguyên bị chia sẻ, thiết kế cách cô lập, sửa fixture và xác minh trong CI. Tình huống xuyên suốt là suite checkout có nhiều test dùng chung một tài khoản và một giỏ hàng cố định. Khi chạy một worker, các test lần lượt làm mới trạng thái nên đều đạt. Khi chạy nhiều worker, một test xóa giỏ hàng trong lúc test khác đang xác minh thanh toán, dẫn đến kết quả thất thường.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, người thực hiện có thể:

- Nhận biết dấu hiệu test bị ảnh hưởng bởi dữ liệu hoặc tài nguyên dùng chung.
- Tái hiện có kiểm soát lỗi bằng cách thay đổi số worker và thứ tự chạy.
- Thu thập bằng chứng gắn với test ID, run ID, worker, seed và dữ liệu.
- Phân biệt race condition, state leakage, cleanup chéo và lỗi môi trường.
- Tìm tài nguyên chung trong fixture, factory, database, cache, filesystem và service phụ trợ.
- Thiết kế dữ liệu riêng cho từng test hoặc worker, có cleanup theo đúng quyền sở hữu.
- Xác minh test chạy độc lập, tuần tự, song song và trên CI.
- Ghi nhận defect, mức độ ảnh hưởng và bằng chứng trước/sau sửa.

Đầu ra cuối cùng của bài thực hành là một test suite không còn phụ thuộc vào thứ tự hoặc chia sẻ trạng thái ngoài chủ đích; mỗi test có dữ liệu riêng, có thể chạy lại và cho kết quả nhất quán dưới mức concurrency mục tiêu.

## 2. Tình huống và cấu trúc hệ thống

Giả sử dự án có các test sau:

| Test ID | Hành vi | Tài nguyên cần dùng |
|---|---|---|
| `test_cart_total` | Xác minh tổng tiền của giỏ hàng | Account `qa-checkout`, cart ID `cart-001` |
| `test_payment_confirmation` | Xác nhận thanh toán và tạo đơn | Cùng account, cart ID `cart-001`, payment stub |
| `test_empty_cart_after_checkout` | Kiểm tra giỏ hàng được làm trống sau checkout | Cùng cart ID `cart-001` |
| `test_coupon_limit` | Kiểm tra giới hạn sử dụng coupon | Coupon code `PROMO-TEST` với usage counter dùng chung |

Account được tạo bởi fixture session-scoped. Cart fixture có function scope nhưng mỗi lần gọi đều reset rồi trả lại cùng một cart ID cố định. Teardown của `test_empty_cart_after_checkout` xóa các item trong cart để chuẩn bị cho lần chạy tiếp theo. Vì cart nằm trong service bên ngoài tiến trình test, scope của fixture không tạo ra bản sao dữ liệu.

Khi chạy tuần tự, các test thường hoàn tất theo thứ tự và trạng thái được reset giữa các test. Khi chạy song song, có thể xảy ra chuỗi sự kiện:

1. Worker A đọc cart `cart-001` để tính tổng tiền.
2. Worker B xác nhận thanh toán và bắt đầu xóa item khỏi cart.
3. Worker A đọc lại cart hoặc truy vấn item sau khi Worker B đã xóa.
4. Assertion của Worker A nhận tổng bằng 0 hoặc thiếu item.
5. Lần chạy tiếp theo có thứ tự khác nên lỗi biến mất.

Đây là ví dụ về shared mutable state. Dữ liệu dùng chung chỉ an toàn khi các test không sửa nó, hoặc có cơ chế đồng bộ và hợp đồng sở hữu rõ ràng. Trong phần lớn test nghiệp vụ, cách tốt hơn là cấp dữ liệu riêng cho từng test.

## 3. Nhận biết dấu hiệu lỗi do dữ liệu dùng chung

Một lỗi có thể liên quan đến shared data nếu có một hoặc nhiều dấu hiệu:

- Chạy riêng từng test đều đạt nhưng chạy suite song song lại thất bại.
- Lỗi phụ thuộc worker count, shard, thứ tự hoặc lịch chạy.
- Stack trace và assertion thay đổi giữa các lần chạy cùng commit.
- Lỗi xuất hiện ở các test khác nhau nhưng cùng account, tenant, cart, order hoặc key.
- Một test thất bại sau khi test khác cập nhật hoặc cleanup dữ liệu.
- Database báo unique constraint, deadlock, serialization conflict hoặc bản ghi không tồn tại.
- File bị ghi đè, biến mất hoặc nội dung bị trộn khi nhiều test chạy cùng lúc.
- Cache hoặc queue trả dữ liệu thuộc run/test khác.
- Lỗi biến mất khi chạy `-n 0` hoặc giảm số worker.

Các dấu hiệu này chỉ là giả thuyết ban đầu. Chạy song song thất bại cũng có thể do thiếu CPU, database quá tải, timeout không phù hợp hoặc lỗi hạ tầng. Cần bằng chứng liên kết giữa các test và tài nguyên trước khi kết luận.

## 4. Thiết lập baseline trước khi thay đổi

Trước khi điều tra, ghi nhận trạng thái ban đầu để mọi lần chạy có thể so sánh:

- Commit SHA và build ID.
- Phiên bản test runner, plugin parallel và runtime.
- Lệnh chạy đầy đủ, marker, filter, shard và số worker.
- Dataset version, seed, account, tenant và định danh tài nguyên test.
- Môi trường, database/service version, connection pool và cấu hình concurrency.
- Test ID, run ID, worker ID, attempt và timestamp của từng failure.
- Log ứng dụng, query log hoặc trace liên quan nếu có.
- Số lần chạy và số lần thất bại; giữ cả lần fail đầu tiên và retry.

Không reset database hoặc xóa file log ngay sau khi phát hiện lỗi. Trạng thái còn lại có thể là bằng chứng quan trọng để xác định test nào đã thay đổi dữ liệu. Khi cần reset để chạy lại, lưu snapshot hoặc export các record liên quan trước đó theo chính sách dữ liệu của dự án.

## 5. Ma trận tái hiện có kiểm soát

Thay đổi từng yếu tố để tìm điều kiện kích hoạt lỗi. Với pytest và pytest-xdist, có thể bắt đầu bằng:

```bash
# Một worker: tạo baseline tuần tự
pytest -q -n 0 tests/checkout/

# Hai worker
pytest -q -n 2 tests/checkout/

# Bốn worker
pytest -q -n 4 tests/checkout/

# Tăng số lần lặp để quan sát tính không ổn định
pytest -q -n 4 --count=20 tests/checkout/test_cart.py
```

Lệnh `--count` cần plugin hỗ trợ, chẳng hạn pytest-repeat; nếu repository không dùng plugin này, lặp bằng cơ chế CI hoặc lệnh runner phù hợp. Không thêm plugin mới chỉ để chạy ví dụ nếu quy trình dự án không cho phép.

Ma trận kiểm tra:

| Lần chạy | Cấu hình | Mục đích |
|---|---|---|
| A | Một test, tiến trình mới | Xác nhận test tự chạy có đạt không |
| B | Nhóm test nghi vấn, một worker | Xác định lỗi có liên quan thứ tự hay state leakage tuần tự |
| C | Cùng nhóm test, hai worker | Kiểm tra tương tác khi có concurrency |
| D | Cùng nhóm test, số worker bằng CI | Tái hiện điều kiện thực tế |
| E | Toàn suite tuần tự | Tìm test trước đó để lại trạng thái |
| F | Toàn suite song song | Đo phạm vi ảnh hưởng trong suite thật |
| G | Chạy lại với dataset/namespace mới | Xác định dữ liệu tồn dư có làm sai kết quả không |

Giữ nguyên commit, cấu hình và dataset trong các phép so sánh trừ yếu tố đang chủ động thay đổi. Nếu đổi đồng thời worker count, seed và dataset, sẽ khó xác định yếu tố nào làm lỗi xuất hiện.

## 6. Xác định test và tài nguyên có liên quan

Khi lỗi xuất hiện, bắt đầu từ test thất bại và truy ngược các thao tác đọc/ghi tài nguyên của nó.

### Lập bản đồ tài nguyên

| Loại tài nguyên | Cách chia sẻ thường gặp | Câu hỏi điều tra |
|---|---|---|
| Database row | Cùng ID hoặc cùng natural key | Test nào insert/update/delete record này? |
| Account/user/tenant | Tài khoản cố định trong seed | Có test đổi password, role, trạng thái hoặc tenant không? |
| Cart/order/coupon | ID/code cố định trong fixture | Test có cùng sửa trạng thái, item hoặc counter không? |
| File/directory | Đường dẫn tạm cố định | Worker có ghi đè hoặc xóa file của worker khác không? |
| Cache | Key dùng chung | TTL, invalidation hoặc namespace có bị trùng không? |
| Queue/topic | Consumer cùng nhận message | Message có correlation ID và routing riêng không? |
| Port/process | Cổng hoặc process name cố định | Hai test có khởi động service cùng cổng không? |
| External service | Sandbox account/API quota dùng chung | Có rate limit hoặc state thay đổi giữa các request không? |

Tìm trong fixture, factory, setup/teardown, helper, seed script và cấu hình môi trường. Một test có thể không nhắc trực tiếp `cart-001` nhưng gọi helper tạo cart cố định. Hãy theo dõi đường gọi tới nơi sinh ID và nơi cleanup.

### Đối chiếu theo worker

Ghi worker ID cùng resource ID trong log. Nếu hai worker ghi cùng `cart-001` hoặc cùng `PROMO-TEST`, đã có bằng chứng mạnh về chia sẻ. Nếu mỗi worker có resource riêng nhưng vẫn lỗi, mở rộng điều tra tới service phụ trợ, connection pool hoặc trạng thái toàn cục.

## 7. Phân biệt các kiểu lỗi cạnh tranh

Các lỗi do shared data thường thuộc một số dạng sau:

| Dạng | Cơ chế | Ví dụ |
|---|---|---|
| Write-write race | Hai test cùng sửa một tài nguyên | Hai worker cùng giảm coupon usage counter |
| Read-write race | Một test đọc khi test khác đang sửa/xóa | Test tổng tiền đọc cart trong lúc test checkout xóa item |
| Cleanup interference | Teardown của test này xóa dữ liệu test khác đang dùng | Cleanup xóa toàn bộ order theo account dùng chung |
| Duplicate creation | Nhiều test cùng tạo natural key cố định | Hai worker insert username `qa-user` |
| Stale shared state | Cache/global singleton giữ dữ liệu từ test trước | Mock server hoặc cache không reset giữa test |
| Order dependency | Kết quả test phụ thuộc test khác đã chạy trước | Test giả định coupon còn usage vì test trước chưa dùng |
| Resource collision | Hai test dùng chung file, port, queue hoặc tên schema | Worker ghi đè `report.csv` |

Phân biệt nguyên nhân giúp chọn cách sửa. Unique constraint violation thường gợi ý duplicate creation; dữ liệu biến mất sau teardown gợi ý cleanup interference; kết quả đọc thay đổi trong lúc chạy gợi ý read-write race.

## 8. Ví dụ test và fixture có lỗi

Đoạn mã minh họa dưới đây dùng một cart ID cố định. Fixture chỉ trả lại ID mà không tạo trạng thái riêng; teardown của từng test lại xóa toàn bộ item trong cart.

```python
import pytest

SHARED_CART_ID = "cart-001"

@pytest.fixture
def shared_cart(api_client):
    api_client.reset_cart(SHARED_CART_ID)
    yield SHARED_CART_ID
    api_client.clear_cart(SHARED_CART_ID)

def test_cart_total(api_client, shared_cart):
    api_client.add_item(shared_cart, sku="SKU-A", quantity=2)
    result = api_client.get_cart_total(shared_cart)
    assert result.total == 200

def test_empty_cart_after_checkout(api_client, shared_cart):
    api_client.add_item(shared_cart, sku="SKU-B", quantity=1)
    api_client.checkout(shared_cart)
    assert api_client.get_cart(shared_cart).items == []
```

Khi hai test chạy đồng thời, fixture của mỗi test đều reset cùng cart. Teardown của test checkout có thể xóa item mà test tính tổng tiền vừa thêm. Việc fixture có function scope không tự làm dữ liệu bên ngoài trở nên độc lập; nó chỉ tạo một lần fixture cho mỗi test. Nếu hai fixture cùng trỏ tới một record bên ngoài, chúng vẫn chia sẻ trạng thái.

## 9. Thiết kế nguyên tắc cô lập dữ liệu

Mỗi test nên sở hữu tài nguyên mutable của chính nó. Một thiết kế tốt thường tuân theo:

- **Unique identity:** tạo ID riêng cho test hoặc worker; không dùng ID cố định cho dữ liệu có thể sửa.
- **Explicit ownership:** biết test nào tạo tài nguyên và test nào được phép cleanup.
- **Narrow cleanup:** chỉ xóa record/file/message do test hiện tại tạo.
- **Deterministic setup:** trạng thái ban đầu được tạo rõ ràng, không phụ thuộc test chạy trước.
- **Independent teardown:** cleanup của một test không tác động tài nguyên của test khác.
- **Repeatability:** cùng seed và input tạo trạng thái có thể tái tạo, nhưng định danh runtime vẫn không va chạm.
- **No hidden global mutation:** tránh thay đổi biến global, singleton, environment hoặc cache dùng chung nếu không khôi phục.

Có thể dùng UUID, run ID, worker ID hoặc test ID để tạo namespace. Ví dụ:

```text
cart_id = test-cycle-8421-gw2-test-cart-total-<uuid>
```

Không đưa dữ liệu nhạy cảm vào định danh. ID nên dễ truy vết nhưng không chứa email, token hoặc thông tin cá nhân.

## 10. Sửa fixture bằng dữ liệu riêng cho từng test

Một cách sửa là tạo cart mới cho mỗi lần fixture được gọi và chỉ cleanup cart đó. Ví dụ khái niệm:

```python
from uuid import uuid4
import pytest

@pytest.fixture
def isolated_cart(api_client, test_run_id, worker_id):
    cart_id = f"{test_run_id}-{worker_id}-{uuid4().hex}"
    api_client.create_cart(cart_id=cart_id)
    yield cart_id
    api_client.delete_cart(cart_id)

def test_cart_total(api_client, isolated_cart):
    api_client.add_item(isolated_cart, sku="SKU-A", quantity=2)
    result = api_client.get_cart_total(isolated_cart)
    assert result.total == 200

def test_empty_cart_after_checkout(api_client, isolated_cart):
    api_client.add_item(isolated_cart, sku="SKU-B", quantity=1)
    api_client.checkout(isolated_cart)
    assert api_client.get_cart(isolated_cart).items == []
```

`test_run_id` và `worker_id` trong ví dụ là fixture/giá trị do dự án cung cấp; cần thay bằng cơ chế tương ứng. UUID giảm nguy cơ va chạm, còn run/worker prefix giúp truy vết. Nếu API tự sinh cart ID, hãy dùng ID trả về thay vì tự đặt nếu đó là hợp đồng đúng của hệ thống.

Cleanup nên chạy trong `finally` hoặc teardown của fixture để được gọi cả khi assertion thất bại. Tuy nhiên, cleanup cần chịu được tình huống tài nguyên đã hết hạn hoặc đã được xóa; lỗi cleanup phải được ghi nhận, không được che khuất lỗi gốc.

## 11. Cô lập database và transaction

Database thường là nơi shared data gây lỗi khó phát hiện nhất. Có nhiều chiến lược, mỗi chiến lược có giới hạn:

| Chiến lược | Cách hoạt động | Lưu ý |
|---|---|---|
| Transaction per test | Test chạy trong transaction và rollback sau khi hoàn tất | Chỉ rollback các thao tác thuộc connection/transaction đó; không tự cô lập tác động từ worker khác |
| Database/schema per worker | Mỗi worker dùng database hoặc schema riêng | Tốn tài nguyên hơn, cần migration và cleanup theo worker |
| Namespace/tenant per test | Mỗi test có tenant hoặc ID riêng | Phù hợp nếu ứng dụng thực sự cô lập dữ liệu theo tenant |
| Unique rows | Mỗi test tạo record với ID/key riêng | Cần đảm bảo mọi truy vấn và cleanup đều dùng ID riêng |
| Serialized access | Dùng lock hoặc chạy tuần tự với tài nguyên không thể cô lập | Giảm concurrency và cần timeout/lock ownership rõ ràng |

Một transaction rollback ở connection A không hoàn tác thao tác commit của connection B. Vì vậy, không giả định transaction fixture tự giải quyết race giữa nhiều worker. Nếu service xử lý request qua connection pool riêng, test transaction ở phía client có thể không bao trùm các thao tác service thực hiện.

Nếu dùng schema/database per worker, tên nên có run ID và worker ID, ví dụ `test_8421_gw2`. Migration phải chạy trên đúng schema trước khi worker bắt đầu; teardown chỉ xóa schema thuộc run hiện tại sau khi mọi test đã kết thúc.

## 12. Xử lý dữ liệu dùng chung không thể tạo mới

Một số tài nguyên không dễ nhân bản: sandbox account có quota, thiết bị phần cứng, tenant được cấp sẵn, license hoặc service bên ngoài. Khi không thể tạo riêng, cân nhắc:

1. Chia vùng dữ liệu riêng trong tài nguyên chung, nếu hệ thống hỗ trợ namespace an toàn.
2. Dùng lock có thời hạn và chủ sở hữu rõ ràng cho đoạn thao tác không thể song song.
3. Chạy nhóm test phụ thuộc tài nguyên ở một worker hoặc job riêng.
4. Tạo simulator/fake cho các test không cần xác minh tích hợp thật.
5. Dùng sandbox/test account riêng theo worker hoặc suite nếu nhà cung cấp hỗ trợ.

Lock là giải pháp điều phối khi không thể cô lập, không phải lựa chọn mặc định. Cần đảm bảo lock được giải phóng khi test timeout hoặc worker bị dừng, có TTL và xử lý stale lock. Nếu tài nguyên chỉ có một bản và mọi test đều cần sửa nó, hãy ghi rõ giới hạn concurrency của suite thay vì giả định có thể chạy song song an toàn.

## 13. Cô lập file, cache, queue và service phụ trợ

Shared data không chỉ nằm trong database.

### Filesystem

- Tạo thư mục tạm riêng theo run/test thay vì ghi `report.csv` cố định.
- Dùng API tạo file tạm an toàn và đóng handle sau khi dùng.
- Cleanup đúng thư mục do test tạo; không xóa thư mục cha dùng chung.
- Trên Windows và Linux, kiểm tra khác biệt về lock file, path case và quyền.

### Cache

- Thêm namespace theo run/test cho cache key mutable.
- Không dùng key chung như `current_user` hoặc `cart` trong test song song.
- Kiểm tra TTL và invalidation; cleanup chỉ xóa key thuộc test.
- Nếu test cần xác minh cache dùng chung thực sự, thiết kế test riêng có kiểm soát và không chạy đồng thời với test sửa cùng key.

### Queue và event bus

- Dùng correlation ID và routing key riêng cho test.
- Consumer test phải lọc message thuộc run/test hiện tại.
- Dọn message theo correlation ID, không purge toàn queue dùng chung.
- Xác minh retry và duplicate delivery không làm test khác nhận message.

### Port và process

- Dùng cổng động hoặc port reservation thay vì hard-code một port.
- Tên process/container/network riêng theo run/worker.
- Đảm bảo cleanup process sau timeout và khi worker bị hủy.

## 14. Phân tích bằng log và timeline liên worker

Để chứng minh hai test tương tác trên cùng tài nguyên, log cần có các trường:

- Timestamp có timezone hoặc UTC.
- Test ID, run ID, worker ID và attempt.
- Resource ID hoặc namespace đã khử nhạy cảm.
- Operation: create/read/update/delete/cleanup.
- Trạng thái trước và sau thao tác nếu phù hợp.
- Correlation ID, request ID hoặc transaction ID.
- Kết quả, exception và thời gian xử lý.

Ví dụ timeline:

| Thời gian | Worker | Test | Resource | Hoạt động |
|---|---|---|---|---|
| 10:00:00.100 | gw0 | `test_cart_total` | `cart-001` | Thêm SKU-A |
| 10:00:00.130 | gw1 | `test_empty_cart_after_checkout` | `cart-001` | Reset cart |
| 10:00:00.180 | gw0 | `test_cart_total` | `cart-001` | Đọc items, nhận danh sách rỗng |
| 10:00:00.210 | gw1 | `test_empty_cart_after_checkout` | `cart-001` | Checkout và cleanup |

Timeline này cho thấy hai test dùng chung cart và thao tác reset/cleanup xen giữa. Chỉ log lỗi assertion sẽ không đủ để thấy mối liên hệ. Log operation giúp tìm ra tài nguyên chung và thứ tự thực tế.

Không ghi toàn bộ payload nếu chứa dữ liệu nhạy cảm. Có thể log resource ID giả lập, hash có kiểm soát hoặc loại thao tác để liên kết sự kiện mà không tiết lộ nội dung.

## 15. Xác minh sau khi sửa

Sau khi thay fixture bằng dữ liệu riêng, không chỉ chạy lại test đã thất bại một lần. Xác minh theo từng tầng:

1. Chạy từng test riêng trong tiến trình mới.
2. Chạy cặp test nghi vấn cùng một worker theo cả hai thứ tự.
3. Chạy nhóm test nghi vấn với hai worker và số worker bằng CI.
4. Chạy toàn suite tuần tự.
5. Chạy toàn suite song song với concurrency mục tiêu.
6. Lặp lại đủ số lần để kiểm tra tính ổn định; ghi sample size và số lần fail.
7. Kiểm tra database/file/cache/queue sau run để xác nhận không còn cleanup chéo hoặc dữ liệu tồn dư.
8. Xác nhận test vẫn phát hiện được regression nghiệp vụ thật.

Điều kiện chấp nhận:

- Mỗi test có resource ID riêng theo phạm vi thiết kế.
- Không có thao tác cleanup xóa tài nguyên của test khác.
- Không có race/unique constraint/deadlock liên quan dữ liệu dùng chung trong cửa sổ xác minh.
- Kết quả nhất quán ở cấu hình tuần tự và song song được hỗ trợ.
- Không tăng skip, retry hoặc quarantine để che lỗi.
- Test discovery và số lượng test không giảm ngoài chủ đích.
- Log và artifact đủ để truy vết run, worker, test và resource.

Nếu vẫn thất bại, kiểm tra xem có tài nguyên chung ở tầng khác hay không. Ví dụ cart đã riêng nhưng account vẫn dùng chung và một test khóa tài khoản; hoặc database row đã riêng nhưng cache key vẫn cố định.

## 16. Tích hợp vào CI/CD

CI cần tái hiện concurrency gần với cách suite được vận hành thực tế. Ghi rõ:

- Số worker và shard.
- Chiến lược phân phối test.
- Cách tạo run ID, worker ID và namespace dữ liệu.
- Cách cấp database/schema hoặc tenant.
- Cách cleanup sau khi mọi worker kết thúc.
- Retry policy và nơi lưu từng attempt.
- Cách upload log/artifact khi job fail hoặc bị cancel.
- Cách xử lý worker chết giữa chừng và thu hồi tài nguyên còn sót.

Ví dụ lệnh:

```bash
# Chạy suite tuần tự để đối chiếu
pytest -q -n 0 tests/checkout/

# Chạy song song theo số worker mục tiêu
pytest -q -n 4 tests/checkout/

# Chạy lại nhóm test liên quan sau khi sửa
pytest -q -n 4 tests/checkout/test_cart.py tests/checkout/test_payment.py
```

Không chỉ dựa vào chạy local trên máy nhiều CPU. CI có thể dùng container, database service, network policy và quota khác. Bản xác minh cuối phải chạy trên image và cấu hình gần với gate thực tế.

Cleanup tài nguyên theo run nên được thực hiện sau khi mọi worker hoàn tất hoặc đã bị xác nhận dừng. Nếu cleanup chạy khi một worker vẫn hoạt động, nó có thể tái tạo đúng race mà bài đang xử lý. Dùng job cleanup riêng với trạng thái hoàn tất của toàn bộ matrix/shard làm điều kiện.

## 17. Quản lý defect và bằng chứng

Nếu lỗi đã gây gián đoạn pipeline, tạo defect hoặc flaky-test issue. Nội dung cần có:

- Summary mô tả test và biểu hiện lỗi khi chạy song song.
- Commit, build, CI run ID và số worker.
- Test ID và các test có khả năng tương tác.
- Dataset, seed, resource ID đã khử nhạy cảm.
- Timeline operation theo worker.
- Tần suất lỗi và sample size.
- Phân loại nguyên nhân: shared row, cleanup interference, duplicate creation, cache/file/queue collision hoặc chưa rõ.
- Ảnh hưởng pipeline, số lần retry và thời gian bị mất.
- Owner, next action, due date và tiêu chí xác minh.

Nếu có mitigation như chạy tuần tự hoặc quarantine, ghi scope, người duyệt, rủi ro, thời hạn và cách khôi phục. Không đóng defect chỉ vì test đạt một lần sau khi giảm worker; phải xác minh ở mức concurrency cần hỗ trợ.

## 18. Ví dụ kế hoạch xử lý hoàn chỉnh

Giả sử CI cho thấy `test_cart_total` thất bại 4 lần trong 50 run khi dùng bốn worker; test chạy riêng luôn đạt. Timeline cho thấy `test_empty_cart_after_checkout` xóa cùng `cart-001` trong thời gian test tính tổng tiền đang chạy.

Kế hoạch xử lý:

1. **Triage:** phân loại là test data isolation issue, gắn owner QA Automation và lưu 4 run ID.
2. **Xác nhận:** chạy hai test cùng worker và nhiều worker; quan sát resource ID trong log.
3. **Phân tích:** xác định fixture trả về cart cố định và teardown xóa toàn bộ item.
4. **Thiết kế sửa:** tạo cart riêng mỗi test, thêm run/worker prefix và UUID, cleanup đúng cart ID.
5. **Kiểm tra tầng phụ:** xác minh account, coupon và payment stub cũng không chia sẻ state mutable.
6. **Retest:** chạy từng test, cặp test hai thứ tự, suite tuần tự và suite song song bốn worker.
7. **Regression:** xác nhận checkout vẫn làm trống đúng cart của chính nó và không ảnh hưởng cart khác.
8. **CI verification:** chạy trên runner image và database service của pipeline, lưu báo cáo và artifact.
9. **Đóng issue:** chỉ đóng khi đạt cửa sổ xác minh và không có failure liên quan trong điều kiện mục tiêu.

Nếu cần tạm thời chạy nhóm test này tuần tự, phải ghi đây là mitigation, có thời hạn và người chịu trách nhiệm đưa lại song song. Việc serialize có thể giảm tác động nhưng không chứng minh dữ liệu đã được cô lập.

## 19. Mẫu báo cáo điều tra

```text
SHARED TEST DATA INVESTIGATION

Issue ID:
Test cycle / CI run:
Commit SHA:
Runner / environment:
Worker count / shard strategy:

Failing test IDs:
Related test IDs:
Failure frequency / sample size:
Reproduction command:
Dataset version / seed:

Shared resource type:
Resource identifier (redacted if needed):
Operations observed:
Timeline / correlation IDs:
Root cause:
Evidence links:

Fix:
Owner:
Mitigation (if any):
Verification matrix:
Residual risk:
Decision / approver:
```

Mẫu này giúp người khác tái lập điều tra và hiểu tại sao nhóm kết luận có shared state. Liên kết tới log/trace/artifact thay vì chép payload nhạy cảm vào ticket.

## 20. Checklist phát hiện và sửa lỗi dữ liệu dùng chung

### Tái hiện và điều tra

- [ ] Đã xác nhận test riêng và test tuần tự có kết quả baseline.
- [ ] Đã thử số worker khác nhau và cấu hình gần CI.
- [ ] Đã lưu commit, run ID, test ID, worker, seed và dataset.
- [ ] Đã giữ log và trạng thái dữ liệu trước khi reset.
- [ ] Đã lập bản đồ tài nguyên đọc/ghi/cleanup của các test liên quan.
- [ ] Đã đối chiếu timeline để xác định thao tác xen kẽ.

### Sửa và xác minh

- [ ] Mỗi test sở hữu dữ liệu mutable riêng hoặc có cơ chế lock được thiết kế rõ.
- [ ] ID/namespace không va chạm giữa run, worker và test.
- [ ] Cleanup chỉ tác động tài nguyên do test hiện tại tạo.
- [ ] Transaction, database/schema và connection được hiểu đúng phạm vi.
- [ ] File, cache, queue, port và service phụ trợ được cô lập khi cần.
- [ ] Đã chạy test riêng, theo cặp, suite tuần tự và song song.
- [ ] Đã xác minh ở concurrency và CI image mục tiêu.
- [ ] Không tăng retry/skip/quarantine để che lỗi.
- [ ] Regression và bằng chứng sau sửa đã được lưu.

## Kết luận

Lỗi chỉ xuất hiện khi chạy song song thường là dấu hiệu các test đang chia sẻ trạng thái mutable hoặc tranh chấp tài nguyên. Cách điều tra hiệu quả là tái hiện bằng cách thay đổi có kiểm soát số worker, ghi log theo test/worker/resource và dựng timeline các thao tác đọc, ghi, reset, cleanup. Bản sửa nên cấp dữ liệu riêng cho từng test, giới hạn cleanup theo quyền sở hữu và cô lập database, file, cache, queue hoặc service phụ trợ phù hợp. Chỉ khi test đạt ở cả chế độ tuần tự lẫn song song trên cấu hình CI mục tiêu, không còn side effect chéo và vẫn giữ coverage nghiệp vụ, nhóm mới có đủ bằng chứng để đóng vấn đề.
