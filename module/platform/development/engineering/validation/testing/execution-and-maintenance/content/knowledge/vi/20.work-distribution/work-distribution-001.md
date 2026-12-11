# Chia suite thành shard theo lớp, nhóm hoặc dữ liệu

Khi test suite phát triển, thời gian chạy toàn bộ kiểm thử có thể vượt quá thời gian phản hồi mà nhóm mong muốn. Một cách xử lý là chia suite thành các phần nhỏ gọi là *shard*, sau đó chạy các shard đồng thời trên nhiều job hoặc runner. Mỗi shard chịu trách nhiệm cho một tập test xác định; khi tất cả shard hoàn tất, hệ thống tổng hợp kết quả để quyết định trạng thái của lần kiểm thử.

Có ba hướng chia phổ biến: chia theo lớp kiểm thử như unit, integration và end-to-end; chia theo nhóm chức năng hoặc thành phần; và chia theo dữ liệu hoặc định danh test case. Cách chia phù hợp phụ thuộc vào cấu trúc suite, thời lượng test, mức độ độc lập, dữ liệu dùng chung và khả năng của CI/CD. Mục tiêu không chỉ là tạo nhiều job, mà là rút ngắn thời gian hoàn tất mà vẫn giữ kết quả đầy đủ, ổn định và có thể truy vết.

## 1. Shard là gì và khác worker như thế nào?

Shard là một phân vùng logic của tập test. Một pipeline có thể tạo nhiều job, mỗi job nhận một shard. Trong một job, test runner còn có thể dùng nhiều worker để thực thi test của shard đó.

| Khái niệm | Phạm vi | Ví dụ |
|---|---|---|
| Test suite | Toàn bộ tập kiểm thử cần thực thi | 1.200 test của sản phẩm |
| Shard | Một phần test được giao cho một job hoặc runner | Shard 0 chạy 300 test, shard 1 chạy 300 test |
| Worker | Tiến trình hoặc luồng thực thi bên trong một lần chạy test runner | Job của shard 0 dùng 4 worker |
| Matrix job | Job được CI tạo theo các giá trị của ma trận | 3 job tương ứng với unit, integration và e2e |

Ví dụ, một suite có 900 test có thể được chia thành 3 shard, mỗi shard khoảng 300 test, rồi mỗi job dùng 2 worker. Khi đó có 3 job CI và tổng cộng 6 worker. Số lượng test bằng nhau chưa chắc làm thời gian chạy bằng nhau vì mỗi test có thời lượng khác nhau.

Sharding ở cấp job phù hợp khi cần chạy trên nhiều máy, nhiều container hoặc nhiều môi trường độc lập. Phân phối bằng worker phù hợp khi muốn một test runner tự điều phối các test trong cùng một job. Có thể kết hợp cả hai, nhưng cần kiểm soát tổng số tiến trình để không làm quá tải cơ sở dữ liệu, dịch vụ kiểm thử hoặc runner.

## 2. Chọn chiến lược chia shard

Trước khi chọn kỹ thuật, hãy xác định mục tiêu chính: phản hồi nhanh cho PR, tăng độ phủ kiểm thử, giới hạn tải lên một môi trường dùng chung hay chạy song song một suite lớn. Ba chiến lược sau giải quyết các vấn đề khác nhau.

| Chiến lược | Cách chia | Phù hợp khi | Rủi ro cần quản lý |
|---|---|---|---|
| Theo lớp kiểm thử | Unit, integration, API, UI hoặc end-to-end | Các lớp có yêu cầu môi trường, thời lượng và tần suất khác nhau | Một lớp có thể lớn hơn nhiều lớp còn lại |
| Theo nhóm chức năng | Thành phần, domain, service, package hoặc nhóm nghiệp vụ | Cần khoanh vùng chủ sở hữu và lỗi theo khu vực sản phẩm | Nhóm có kích thước và thời gian không cân bằng |
| Theo dữ liệu hoặc test case | ID, tenant, partition key, tập tham số hoặc hash ổn định | Nhiều test cùng cấu trúc nhưng chạy trên các bộ dữ liệu độc lập | Dữ liệu có thể bị trùng, thiếu hoặc phân phối lệch |

Không có quy tắc bắt buộc phải chọn duy nhất một chiều. Có thể chia trước theo lớp, rồi chia lớp integration thành các shard theo thời lượng; hoặc chia test dữ liệu lớn theo hash bên trong nhóm API. Tuy nhiên, mỗi test cần có quy tắc phân công rõ ràng để tránh chạy trùng hoặc bị bỏ sót.

## 3. Chia theo lớp kiểm thử

Các lớp kiểm thử thường khác nhau về tốc độ, độ tin cậy của môi trường và loại lỗi cần phát hiện. Unit test thường chạy nhanh và ít phụ thuộc; integration test cần cơ sở dữ liệu, queue hoặc dịch vụ phụ trợ; end-to-end test cần ứng dụng đã triển khai và có thể tốn nhiều thời gian hơn.

Một cách tổ chức là gắn marker cho từng lớp. Ví dụ với pytest:

```ini
# pytest.ini
[pytest]
markers =
    unit: kiểm thử đơn vị
    integration: kiểm thử tích hợp
    e2e: kiểm thử đầu cuối
```

Mỗi test được gắn marker phù hợp:

```python
import pytest

@pytest.mark.unit
def test_calculate_total():
    assert calculate_total([10, 20]) == 30

@pytest.mark.integration
def test_order_is_saved(repository):
    order = create_order(repository, items=["book"])
    assert repository.get_order(order.id) == order

@pytest.mark.e2e
def test_customer_can_complete_checkout(browser):
    # Thực hiện luồng checkout qua giao diện ứng dụng
    ...
```

Có thể chạy từng lớp riêng:

```bash
pytest -m unit
pytest -m integration
pytest -m e2e
```

Trong CI, một ma trận có thể tạo một job cho mỗi lớp:

```yaml
strategy:
  fail-fast: false
  matrix:
    test-layer: [unit, integration, e2e]

steps:
  - name: Run test layer
    run: pytest -m "${{ matrix.test-layer }}"
```

Đây là ví dụ phần cấu hình job; workflow thực tế vẫn cần checkout mã, cài dependency và chuẩn bị dịch vụ tương ứng. Nếu integration test cần database còn e2e cần browser và ứng dụng đang chạy, hãy cấu hình môi trường riêng theo lớp thay vì cài mọi dịch vụ cho tất cả job.

**Ưu điểm:** dễ hiểu, dễ gắn chủ sở hữu, có thể chọn phạm vi theo rủi ro của thay đổi và áp dụng chính sách khác nhau cho từng lớp. Unit test có thể chạy ở mọi PR; e2e suite rộng có thể chạy trên nhánh chính hoặc theo lịch.

**Hạn chế:** lớp test thường không cân bằng. Ví dụ unit test có thể hoàn tất trong vài phút trong khi e2e mất hàng chục phút. Nếu mỗi lớp chỉ có một job, việc thêm runner không tự cân bằng thời gian giữa các lớp. Khi đó có thể chia riêng lớp dài thành nhiều shard con.

Một test có thể mang nhiều marker, chẳng hạn vừa là integration vừa thuộc nhóm payments. Nếu tạo shard theo lớp, hãy quy định marker lớp nào quyết định việc phân công. Không dùng selector chồng lấn khiến cùng một test chạy ở nhiều job ngoài chủ đích.

## 4. Chia theo nhóm chức năng hoặc thành phần

Chia theo nhóm giúp gắn kết quả với cấu trúc sản phẩm và đội ngũ phụ trách. Nhóm có thể là service, package, domain nghiệp vụ, module, API hoặc luồng người dùng. Ví dụ một nền tảng thương mại điện tử có các nhóm catalog, orders, payments và identity.

Với pytest, có thể dùng marker nhóm:

```ini
[pytest]
markers =
    catalog: kiểm thử chức năng danh mục
    orders: kiểm thử đơn hàng
    payments: kiểm thử thanh toán
    identity: kiểm thử xác thực và tài khoản
```

Các job CI chạy theo nhóm:

```bash
pytest -m catalog
pytest -m orders
pytest -m payments
pytest -m identity
```

Chia nhóm có ích khi nhóm phát triển sở hữu một khu vực sản phẩm và cần nhận thông báo lỗi trực tiếp. Nó cũng giúp chạy tập test liên quan đến vùng mã thay đổi. Tuy nhiên, kiểm thử xuyên nhiều thành phần cần được phân công có chủ đích. Ví dụ luồng checkout có thể liên quan catalog, orders và payments; không nên gắn test đó vào ba marker nhóm rồi để ba job cùng chạy một test. Có thể tạo một nhóm riêng như `checkout_e2e` hoặc quy định một nhóm sở hữu chính.

Để tránh nhóm mất cân bằng, theo dõi thời lượng từng nhóm và chia nhỏ nhóm quá lớn. Một cách thực tế là giữ cấu trúc theo domain để dễ quản lý, rồi chia nhóm dài thành shard dựa trên thời lượng test. Đừng tạo quá nhiều nhóm nhỏ chỉ để tăng số job: chi phí khởi tạo runner, cài dependency và chuẩn bị môi trường có thể lớn hơn phần thời gian tiết kiệm.

## 5. Chia theo dữ liệu hoặc test case

Chia theo dữ liệu phù hợp với các test có cùng cấu trúc nhưng chạy trên nhiều bản ghi, tenant, tài khoản, khu vực, cấu hình hoặc bộ tham số. Thay vì giao cả tập dữ liệu cho mỗi job, mỗi shard nhận một phần xác định.

Ví dụ, một bộ kiểm thử tương thích cần chạy trên 1.000 mã sản phẩm. Có thể phân chia mã sản phẩm vào 4 shard dựa trên một hàm băm ổn định của ID. Mỗi shard nhận khoảng một phần tư số mã, và cùng một ID luôn được giao cho cùng shard khi số shard không thay đổi.

```python
import hashlib

def shard_for(key: str, shard_count: int) -> int:
    if shard_count < 1:
        raise ValueError("shard_count phải lớn hơn 0")

    digest = hashlib.sha256(key.encode("utf-8")).digest()
    stable_number = int.from_bytes(digest[:8], "big")
    return stable_number % shard_count

def select_cases(cases, shard_index: int, shard_count: int):
    if not 0 <= shard_index < shard_count:
        raise ValueError("shard_index nằm ngoài phạm vi")

    return [
        case for case in cases
        if shard_for(str(case["id"]), shard_count) == shard_index
    ]
```

Ví dụ sử dụng:

```python
cases = load_product_cases()
my_cases = select_cases(cases, shard_index=1, shard_count=4)

for case in my_cases:
    verify_product(case)
```

Hàm băm SHA-256 giúp kết quả phân công ổn định giữa các tiến trình và lần chạy với cùng khóa, số shard và thuật toán. Không nên dùng hàm `hash()` mặc định của Python để phân shard qua nhiều tiến trình hoặc lần chạy vì giá trị băm của một số kiểu dữ liệu có thể được ngẫu nhiên hóa giữa các tiến trình.

Với dữ liệu lớn, cần kiểm tra ba điều kiện:

1. **Đầy đủ:** hợp của các shard phải bao phủ toàn bộ tập dữ liệu cần kiểm thử.
2. **Không trùng:** một test case hoặc bản ghi không bị chạy ở nhiều shard nếu không có chủ đích.
3. **Cân bằng:** số lượng và chi phí xử lý giữa các shard không chênh lệch quá lớn.

Chia theo `hash(key) % N` có thể làm nhiều bản ghi đổi shard khi thay đổi số shard từ `N` sang `N+1`. Nếu cần giữ ổn định phần lớn ánh xạ khi mở rộng hoặc thu hẹp, cân nhắc consistent hashing hoặc phân dữ liệu vào số bucket cố định rồi gán bucket cho runner. Dù chọn cách nào, phải phiên bản hóa quy tắc phân vùng để có thể tái hiện kết quả cũ.

Không chia dữ liệu chỉ bằng số thứ tự nếu dữ liệu có thể được sắp xếp khác nhau giữa các lần chạy. Nếu dùng khoảng ID hoặc range, cần bảo đảm tập dữ liệu không bị thiếu, thay đổi hoặc trùng trong lúc các shard đang chạy. Với dữ liệu động, hãy chụp snapshot hoặc cố định phiên bản dữ liệu cho toàn bộ lần chạy.

## 6. Cân bằng thời lượng giữa các shard

Chia đều số lượng test là cách khởi đầu đơn giản nhưng không tối ưu nếu thời lượng khác nhau. Giả sử có 8 test, trong đó một test mất 10 phút còn bảy test còn lại mỗi test mất 1 phút. Chia 4 test cho mỗi shard có thể tạo một shard mất 13 phút và shard kia chỉ mất 4 phút. Pipeline chỉ hoàn tất khi shard chậm nhất kết thúc.

Mục tiêu cân bằng là giảm thời gian của shard dài nhất, thường được gọi là *makespan*. Một xấp xỉ hữu ích là sắp xếp test theo thời lượng giảm dần rồi lần lượt giao test tiếp theo cho shard đang có tổng thời lượng thấp nhất. Đây là heuristic tham lam; không bảo đảm nghiệm tối ưu tuyệt đối nhưng thường tốt hơn chia đều theo số lượng.

Nguồn dữ liệu thời lượng có thể lấy từ lịch sử CI, báo cáo JUnit XML hoặc test runner. Khi dùng lịch sử, cần:

- Ghi thời lượng theo test ID ổn định, không chỉ theo tên file.
- Tách thời gian khởi động môi trường khỏi thời gian thực thi test nếu cần so sánh công bằng.
- Dùng trung vị hoặc trung bình có giới hạn để giảm ảnh hưởng của một lần chạy bất thường.
- Cập nhật dữ liệu định kỳ vì test và dependency có thể thay đổi thời lượng.
- Dự phòng cho test có thời gian biến động lớn và các bước teardown.

Thời gian tổng của pipeline không chỉ là tổng thời lượng test chia cho số shard. Có thể ước lượng:

\[
T_{pipeline} \approx T_{setup} + \max(T_1, T_2, \ldots, T_n) + T_{aggregate}
\]

Trong đó `T_setup` là chi phí chuẩn bị job, `T_i` là thời lượng shard thứ i và `T_aggregate` là thời gian tổng hợp kết quả. Nếu tạo quá nhiều shard, chi phí khởi tạo runner, tải dependency và kết nối dịch vụ có thể làm tổng thời gian tăng.

Một số test có thời lượng phụ thuộc dữ liệu hoặc môi trường. Không nên để một test dài luôn nằm trong shard riêng mà bỏ qua nguyên nhân khiến nó chậm. Hãy xác định đó là test có tải lớn cần thiết, test đang rò rỉ tài nguyên hay test bị flaky do chờ không ổn định.

## 7. Phân phối test bên trong một job

Sharding cấp CI và phân phối worker trong test runner là hai tầng khác nhau. Ví dụ với pytest-xdist, `-n 4` tạo bốn worker trong cùng lần chạy. Tùy chọn `--dist` quyết định cách nhóm hoặc phân phối test cho worker:

```bash
# Phân phối test để các worker nhận công việc theo khả năng sẵn sàng
pytest -n 4 --dist=load

# Giữ test trong cùng một file trên cùng worker
pytest -n 4 --dist=loadfile

# Giữ test trong cùng module hoặc lớp theo phạm vi thu thập
pytest -n 4 --dist=loadscope
```

Các chế độ cụ thể phụ thuộc phiên bản pytest-xdist. `loadfile` hoặc `loadscope` có thể hữu ích khi một nhóm test chia sẻ fixture ở phạm vi file hoặc lớp. Tuy nhiên, gom test vào cùng worker không tự sửa được phụ thuộc trạng thái; fixture và dữ liệu vẫn cần được thiết kế đúng.

Phân phối worker động thường giúp cân bằng thời lượng trong một job. Shard tĩnh ở cấp CI giúp cô lập môi trường, chạy trên nhiều runner hoặc áp dụng chính sách riêng. Nếu kết hợp cả hai, hãy tính tổng concurrency: 5 shard với 4 worker mỗi shard có thể tạo 20 tiến trình đồng thời. Cơ sở dữ liệu hoặc dịch vụ test phải chịu được mức tải đó.

## 8. Bảo đảm shard độc lập và tái lập

Một test suite chỉ có thể chia shard đáng tin cậy khi test không dựa vào thứ tự hoặc trạng thái do shard khác tạo ra. Trước khi bật chạy song song, kiểm tra các phụ thuộc sau:

- **Dữ liệu:** mỗi shard dùng tenant, schema, ID hoặc namespace riêng; thao tác dọn dữ liệu không xóa dữ liệu của shard khác.
- **Tệp:** đường dẫn tạm có run ID và shard ID; không ghi chung một file nếu không có cơ chế đồng bộ.
- **Cổng và dịch vụ:** dùng cổng động hoặc tài nguyên riêng; không giả định mọi runner có thể bind cùng cổng cố định trên một host.
- **Queue và cache:** dùng key riêng, reset có kiểm soát và không tiêu thụ thông điệp của shard khác.
- **Tài khoản:** tránh nhiều shard thay đổi cùng một tài khoản hoặc cùng một trạng thái phiên.
- **Thời gian và seed:** lưu seed, timezone, clock và dữ liệu đầu vào cần thiết để tái hiện.
- **Fixture và teardown:** bảo đảm cleanup chạy khi test lỗi hoặc job bị hủy; có cơ chế thu hồi tài nguyên còn sót lại.

Nếu một nhóm test thật sự cần chạy theo thứ tự, hãy gom chúng vào cùng một shard và thể hiện phụ thuộc đó trong cấu hình. Đây là giải pháp có giới hạn; về lâu dài nên làm rõ setup/teardown để mỗi test tự tạo trạng thái cần thiết. Không nên tạo phụ thuộc giữa các shard vì thứ tự hoàn tất của job không được bảo đảm.

Để tái lập một lần chạy, lưu ít nhất commit SHA, phiên bản workflow, tổng số shard, thuật toán phân chia, shard index, danh sách test thực tế, seed, phiên bản dữ liệu và cấu hình môi trường. Với phân chia theo thời lượng, lưu snapshot file lịch sử thời lượng đã dùng để tính ánh xạ.

## 9. Tổng hợp kết quả từ nhiều shard

Khi suite được chia nhỏ, trạng thái thành công của một job không đủ để kết luận toàn bộ suite đã đạt. Pipeline tổng hợp phải xác nhận mọi shard bắt buộc đã hoàn tất và báo cáo của từng shard đã được thu thập.

Quy trình tổng hợp thường gồm:

1. Mỗi shard chạy test đã được giao và tạo báo cáo riêng.
2. Job tải báo cáo, log và artifact lên nơi lưu trữ với tên có run ID và shard ID.
3. Job tổng hợp chờ tất cả shard kết thúc, kiểm tra có shard nào bị thiếu, bị hủy hoặc không tạo báo cáo.
4. Báo cáo chung kết hợp số test đạt, thất bại, bỏ qua, thời lượng và retry.
5. Pipeline trả trạng thái thất bại nếu có test thất bại hoặc shard bắt buộc không hoàn tất theo chính sách.

Nên đặt tên artifact có tính duy nhất, ví dụ `junit-run-<run-id>-shard-<index>.xml`. Khi tổng hợp JUnit XML, tránh ghi đè file giữa các shard. Nếu hai shard vô tình chạy cùng một test ID, công cụ tổng hợp có thể đếm trùng hoặc làm sai số liệu.

Job tổng hợp cần chạy cả khi một shard thất bại để vẫn thu thập được bằng chứng. Trong GitHub Actions, có thể dùng điều kiện `if: always()` cho bước upload artifact hoặc job tổng hợp, nhưng phải kiểm tra trạng thái của tất cả job phụ thuộc trước khi trả kết quả cuối cùng. `always()` không có nghĩa là bỏ qua lỗi của shard.

Phân biệt các trạng thái sau trong báo cáo:

| Trạng thái | Ý nghĩa |
|---|---|
| Passed | Shard chạy đủ test được giao và không có test thất bại |
| Failed | Có test thất bại hoặc lỗi kiểm thử được xác định |
| Cancelled | Job bị hủy trước khi hoàn tất |
| Missing | Không có kết quả cho shard bắt buộc |
| Infrastructure error | Không thể đánh giá test do runner, dịch vụ hoặc môi trường lỗi |
| Skipped | Shard được bỏ qua theo điều kiện cấu hình đã biết |

Không được coi `Missing`, `Cancelled` hoặc `Infrastructure error` là `Passed`. Nếu một shard bị bỏ qua có chủ đích, báo cáo phải nêu điều kiện và phạm vi test không được thực thi.

## 10. Chọn số shard và theo dõi hiệu quả

Số shard cần dựa trên thời lượng, giới hạn runner, chi phí môi trường và khả năng chịu tải của dịch vụ phụ trợ. Bắt đầu với số lượng nhỏ, đo thời gian của từng shard, sau đó tăng hoặc giảm dựa trên dữ liệu.

Theo dõi các chỉ số:

- Thời gian từ lúc trigger đến khi tất cả shard hoàn tất.
- Thời gian chuẩn bị và thời gian thực thi riêng của từng shard.
- Chênh lệch giữa shard nhanh nhất và chậm nhất.
- Mức sử dụng CPU, bộ nhớ, dung lượng đĩa và số kết nối dịch vụ.
- Tỷ lệ shard thất bại do test, hạ tầng hoặc timeout.
- Tỷ lệ test chạy trùng, bị bỏ sót hoặc không có báo cáo.
- Chi phí runner và thời gian chờ trong hàng đợi CI.

Nếu thời gian pipeline không giảm khi tăng số shard, kiểm tra xem bottleneck nằm ở queue của CI, khởi tạo môi trường, cơ sở dữ liệu, API phụ trợ hay một shard quá dài. Tăng concurrency có thể làm dịch vụ dùng chung quá tải và khiến test flaky hơn. Khi đó, giới hạn số job đồng thời hoặc cấp tài nguyên riêng thường hiệu quả hơn.

Khi thay đổi số shard hoặc thuật toán phân chia, thực hiện kiểm tra đối chiếu: hợp các danh sách test từ mọi shard phải bằng đúng danh sách test kỳ vọng; giao của hai shard bất kỳ phải rỗng nếu chính sách yêu cầu mỗi test chạy đúng một lần. Có thể giữ một lần chạy toàn suite định kỳ để phát hiện lỗi trong chính cơ chế phân vùng.

## 11. Checklist triển khai sharding

- [ ] Đã xác định mục tiêu chia suite và phạm vi test cần chạy ở mỗi trigger.
- [ ] Mỗi test có quy tắc phân công rõ ràng theo lớp, nhóm hoặc dữ liệu.
- [ ] Các selector không chồng lấn ngoài chủ đích và không bỏ sót test.
- [ ] Đã đo thời lượng và cân bằng shard theo chi phí thực thi.
- [ ] Dữ liệu, tệp, cổng, cache và queue được cô lập giữa các shard.
- [ ] Đã kiểm soát tổng số job và worker để tránh quá tải dịch vụ phụ trợ.
- [ ] Mỗi shard lưu log, báo cáo và artifact với định danh duy nhất.
- [ ] Job tổng hợp xác nhận mọi shard bắt buộc đã hoàn tất.
- [ ] Trạng thái thiếu, hủy, bỏ qua và lỗi hạ tầng được phân biệt với thành công.
- [ ] Lưu commit, thuật toán, số shard, shard index, danh sách test và seed để tái lập.
- [ ] Có chạy đối chiếu toàn suite hoặc kiểm tra tính đầy đủ của phép phân vùng.

## Kết luận

Chia suite thành shard giúp giảm thời gian chờ và mở rộng năng lực kiểm thử khi test được phân công hợp lý. Chia theo lớp phù hợp với các yêu cầu môi trường khác nhau; chia theo nhóm gắn kết kết quả với thành phần và chủ sở hữu; chia theo dữ liệu phù hợp với các bộ test lặp trên nhiều bản ghi hoặc tham số. Dù dùng chiến lược nào, cần bảo đảm mỗi test được phân công đầy đủ, tài nguyên được cô lập, thời lượng được cân bằng và kết quả của mọi shard được tổng hợp. Khi lưu lại quy tắc phân chia cùng bằng chứng thực thi, nhóm có thể tái lập lỗi và tin cậy trạng thái CI/CD.
