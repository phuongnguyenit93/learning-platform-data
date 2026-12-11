# Điều tra test chỉ thất bại khi chạy cùng suite

Một test chạy riêng thì thành công nhưng thất bại khi chạy cùng toàn bộ test suite là dấu hiệu có sự phụ thuộc ẩn giữa các test hoặc giữa test với môi trường thực thi. Test có thể đang đọc trạng thái do test trước để lại, dùng chung dữ liệu hoặc tài nguyên, cạnh tranh khi chạy song song, hoặc dựa vào cấu hình toàn cục đã bị thay đổi. Lỗi cũng có thể xuất phát từ thứ tự thực thi, thời gian, tác vụ nền hay dịch vụ bên ngoài.

Trong hoạt động tổ chức và vận hành kiểm thử, loại lỗi này cần được điều tra như một vấn đề về khả năng cô lập và tính tái lập. Mục tiêu là tìm được điều kiện gây lỗi, thu thập bằng chứng đủ để truy vết, sửa nguyên nhân và chứng minh test vẫn ổn định trong cấu hình CI/CD thực tế.

## 1. Nhận diện đúng hiện tượng

Trước khi sửa, cần xác định chính xác điều kiện làm test thất bại. Một số biểu hiện thường gặp:

- Test `test_b` chỉ thất bại sau khi `test_a` chạy trong cùng tiến trình.
- Test chạy tuần tự thì ổn định nhưng thất bại khi bật chạy song song.
- Test thất bại không đều giữa các lần chạy, dù commit và cấu hình không đổi.
- Test chạy được trên máy cá nhân nhưng thất bại trong CI do khác hệ điều hành, múi giờ, biến môi trường, phiên bản dịch vụ hoặc cách chia shard.
- Test chạy riêng trong một tiến trình mới thành công, nhưng chạy sau các test khác trong cùng tiến trình lại thất bại.

Phân biệt ba dạng phụ thuộc chính giúp chọn cách tái hiện phù hợp:

| Dạng lỗi | Dấu hiệu | Hướng điều tra ban đầu |
|---|---|---|
| Phụ thuộc thứ tự | Lỗi xuất hiện ổn định sau một test hoặc nhóm test cụ thể | Giữ nguyên thứ tự và chạy lần lượt các test nghi vấn trong cùng một tiến trình |
| Tranh chấp đồng thời | Lỗi tăng khi chạy nhiều worker; thứ tự test không giải thích được kết quả | So sánh chạy tuần tự với chạy song song; kiểm tra tài nguyên dùng chung và thao tác không nguyên tử |
| Không ổn định theo môi trường hoặc thời điểm | Cùng lệnh nhưng lúc đạt, lúc không; hoặc chỉ lỗi ở một môi trường | Ghi nhận seed, thời gian, cấu hình, dữ liệu, dịch vụ phụ thuộc và số lần lặp |

Các dạng này có thể cùng tồn tại. Ví dụ, hai test vừa dùng chung một bản ghi cơ sở dữ liệu vừa chạy song song có thể tạo ra lỗi lúc có lúc không.

## 2. Những nguồn gây nhiễm trạng thái thường gặp

| Nguồn phụ thuộc | Cách trạng thái lọt từ test này sang test khác | Ví dụ |
|---|---|---|
| Biến hoặc singleton toàn cục | Test thay đổi giá trị nhưng không khôi phục | Cờ tính năng, cấu hình mặc định, registry, cache trong bộ nhớ |
| Dữ liệu dùng chung | Test đọc hoặc ghi cùng một bản ghi, tài khoản hay khóa duy nhất | Test A xóa người dùng mà test B đang cần |
| Tệp và thư mục | Nhiều test dùng cùng đường dẫn hoặc không dọn dữ liệu tạm | Hai test cùng ghi `/tmp/report.json` |
| Cổng mạng và dịch vụ cục bộ | Test giả định cổng cố định hoặc dịch vụ đã sẵn sàng | Worker khác chiếm cổng trước khi test bind |
| Tác vụ bất đồng bộ | Test kết thúc trước khi tác vụ nền hoàn tất hoặc không dừng worker | Hàng đợi còn thông điệp từ lần chạy trước |
| Đồng hồ và múi giờ | Test phụ thuộc thời gian thực hoặc timezone của máy | Token hết hạn sớm hơn dự kiến; ngày đổi theo UTC và giờ địa phương |
| Cache và trạng thái tiến trình | Dữ liệu được giữ trong module, lớp hoặc tiến trình | Test đầu nạp cache; test sau mong cache rỗng |
| Dịch vụ ngoài | Trạng thái, giới hạn tốc độ hoặc dữ liệu bên ngoài thay đổi | API trả về dữ liệu khác hoặc giới hạn request bị dùng hết |
| Cấu hình môi trường | Biến môi trường, locale hoặc thư mục làm việc bị sửa | Test đổi `FEATURE_FLAG` nhưng không phục hồi |

Không nên kết luận rằng lỗi do chạy song song chỉ vì nó xảy ra trong CI. CI có thể khác máy cá nhân ở dữ liệu ban đầu, thứ tự thu thập test, số worker, quyền truy cập, phiên bản runtime hoặc thời gian chờ.

## 3. Giữ lại bằng chứng trước khi tái hiện

Lần chạy thất bại đầu tiên thường chứa manh mối quan trọng. Trước khi chạy lại, lưu các thông tin sau:

- Commit hoặc build ID, phiên bản ứng dụng, test runner và plugin.
- Lệnh thực thi đầy đủ, danh sách test được chọn, thứ tự chạy và cách chia shard.
- Số worker, chế độ tuần tự/song song, seed ngẫu nhiên nếu có và số lần lặp.
- Hệ điều hành, runtime, timezone, locale, biến môi trường liên quan và thư mục làm việc.
- Phiên bản dịch vụ phụ trợ, trạng thái cơ sở dữ liệu, dữ liệu test và cấu hình container.
- Log, stack trace, báo cáo test, ảnh chụp màn hình hoặc artifact cần thiết để hiểu trạng thái lúc lỗi xảy ra.

Ẩn thông tin bí mật như token, mật khẩu và dữ liệu cá nhân trước khi lưu hoặc chia sẻ log. Nếu test chạy trong container hoặc worker riêng, ghi nhận định danh của container/worker và tên tài nguyên mà test sử dụng. Những thông tin này giúp liên kết log với đúng lần chạy.

Không chỉ lưu dòng báo lỗi cuối cùng. Cần giữ cả test thất bại, test chạy ngay trước đó, log của tác vụ nền và dấu thời gian. Một assertion sai có thể là hậu quả của thao tác ghi dữ liệu trước đó chứ không phải nguyên nhân đầu tiên.

## 4. Quy trình điều tra có kiểm soát

### Bước 1: Xác nhận khác biệt giữa chạy riêng và chạy cùng suite

Chạy test thất bại riêng để xác nhận trạng thái cơ sở, sau đó chạy lại trong cùng lệnh với các test nghi vấn. Ví dụ với pytest:

```bash
# Chạy riêng trong một tiến trình mới
pytest -q tests/test_api.py::test_reads_default_setting

# Chạy hai test trong cùng một tiến trình, giữ thứ tự được chỉ định
pytest -q tests/test_settings.py::test_changes_default_setting tests/test_api.py::test_reads_default_setting
```

Nếu test thứ hai chỉ thất bại ở lệnh thứ hai, test đầu tiên là một ứng viên gây nhiễm trạng thái. Đây chưa phải bằng chứng kết luận: test có thể phụ thuộc vào một fixture dùng chung hoặc môi trường bên ngoài. Hãy lặp lại và thay đổi từng điều kiện một.

### Bước 2: Tách phụ thuộc thứ tự khỏi tranh chấp song song

Giữ nguyên commit, dữ liệu và cấu hình rồi so sánh:

1. Chạy tuần tự toàn bộ suite.
2. Chạy song song với đúng cấu hình CI.
3. Chạy lặp lại nhiều lần trong cùng cấu hình để đo tính ổn định.
4. Nếu có cơ chế xáo trộn thứ tự, chạy với seed cố định để tái hiện rồi lưu seed đó.

Với pytest-xdist, có thể dùng `pytest -n 0` để tắt worker song song và `pytest -n auto` để bật số worker tự động. Chỉ dùng các tùy chọn này khi dự án đã cài và cấu hình plugin tương ứng. Nếu chạy tuần tự luôn đạt nhưng chạy song song thất bại, ưu tiên kiểm tra tài nguyên dùng chung, thao tác đọc-sửa-ghi, khóa đồng bộ và dữ liệu có định danh cố định.

Nếu chạy tuần tự vẫn thất bại sau một test cụ thể, tập trung vào thứ tự, fixture, cache và trạng thái toàn cục. Một test có thể cần chạy trước để tạo trạng thái mà test sau vô tình dựa vào; cũng có thể test trước đã làm hỏng trạng thái mà test sau cần.

### Bước 3: Thu hẹp nhóm test gây ảnh hưởng

Giữ nguyên tiến trình và thứ tự của nhóm test khi thu hẹp. Bắt đầu với test lỗi cùng các test chạy trước nó; chia nhóm nghi vấn thành các phần nhỏ, chạy lại và tiếp tục thu hẹp phần làm lỗi xuất hiện. Cách chia đôi chỉ hữu ích khi điều kiện gây lỗi được giữ nguyên; với nhiều tương tác, cần thử các cặp hoặc nhóm test khác nhau.

Một cách đơn giản là chạy trực tiếp một chuỗi test theo thứ tự nghi vấn:

```bash
pytest -q tests/test_cache.py::test_populates_cache tests/test_api.py::test_uses_default
```

Sau đó thay test đầu tiên bằng từng ứng viên khác, hoặc chạy từng nửa của nhóm test trước lỗi. Khi tìm được một test có khả năng gây ảnh hưởng, thử bỏ nó khỏi chuỗi và xác nhận lỗi biến mất; tiếp đó chạy nó cùng test lỗi để xác nhận lỗi xuất hiện trở lại. Đây là kiểm tra quan hệ nhân quả mạnh hơn việc chỉ thấy hai test thường chạy gần nhau.

### Bước 4: Kiểm tra các ranh giới trạng thái

Với từng test nghi vấn, kiểm tra các điểm sau:

- **Thiết lập:** Test có tạo đầy đủ dữ liệu và cấu hình nó cần hay đang dựa vào dữ liệu từ test khác?
- **Phạm vi fixture:** Fixture có phạm vi `module`, `class` hoặc `session` trong khi trạng thái cần được làm mới cho từng test không?
- **Dọn dẹp:** Mọi thay đổi có được hoàn tác khi assertion thất bại hoặc exception xảy ra không?
- **Tài nguyên:** Tên tệp, khóa dữ liệu, tài khoản, cổng hoặc queue có duy nhất cho từng test/worker không?
- **Đồng thời:** Có thao tác đọc rồi ghi mà không có giao dịch hoặc khóa phù hợp không? Hai test có thể ghi đè dữ liệu của nhau không?
- **Thời gian:** Test có dùng đồng hồ thực, `sleep`, deadline hoặc timezone mặc định không?
- **Tác vụ nền:** Test có chờ tác vụ hoàn tất và dừng worker trước khi kết thúc không?
- **Cache và cấu hình:** Có trạng thái toàn cục nào cần reset hoặc khôi phục không?

Đặt log ở ranh giới trước và sau khi đọc/ghi tài nguyên. Gắn test ID, worker ID và định danh dữ liệu vào log để xác định test nào đã tạo hoặc thay đổi trạng thái. Tránh thêm `sleep` dài để “chờ cho ổn”: việc đó thường chỉ làm lỗi khó tái hiện hơn và che mất điều kiện tranh chấp.

## 5. Sửa bằng cách làm cho mỗi test tự chủ

Một test được cô lập cần tự tạo trạng thái đầu vào, sử dụng tài nguyên có phạm vi rõ ràng, kiểm tra kết quả và dọn dẹp những gì nó tạo ra. Một số mẫu sửa thường dùng:

### Dùng dữ liệu riêng cho từng test

Tránh dùng ID cố định như `customer-1` nếu nhiều test hoặc worker có thể truy cập cùng một cơ sở dữ liệu. Tạo định danh riêng và dọn dữ liệu bằng fixture có teardown:

```python
import uuid
import pytest

@pytest.fixture
def customer_id(repository):
    value = f"test-{uuid.uuid4().hex}"
    yield value
    repository.delete_customer(value)

def test_customer_can_be_loaded(repository, customer_id):
    repository.create_customer(customer_id, name="Lan")

    customer = repository.get_customer(customer_id)

    assert customer.name == "Lan"
```

Fixture `yield` cho phép teardown sau test, kể cả khi test kết thúc bằng lỗi assertion. Việc dọn dẹp vẫn cần được thiết kế an toàn nếu thao tác tạo dữ liệu thất bại giữa chừng. Với dữ liệu trong cơ sở dữ liệu, có thể dùng transaction rollback hoặc schema/tenant riêng; cần kiểm tra rằng worker nền và kết nối khác không ghi ngoài transaction đó.

### Dùng vùng tạm riêng cho tệp

Không ghi vào một đường dẫn chung trong thư mục tạm của máy. Với pytest, `tmp_path` cung cấp thư mục riêng cho mỗi test:

```python
def test_report_is_written(tmp_path):
    report_path = tmp_path / "report.json"

    write_report(report_path)

    assert report_path.exists()
```

Nếu test cần chia sẻ tệp giữa nhiều tiến trình, hãy tạo thư mục theo run ID và worker ID, đồng thời quy định rõ tiến trình nào sở hữu việc dọn dẹp.

### Khôi phục cấu hình sau test

Thay đổi biến môi trường hoặc cấu hình toàn cục phải được hoàn nguyên. Fixture `monkeypatch` của pytest tự khôi phục biến môi trường và thuộc tính đã thay đổi sau test:

```python
def test_feature_flag_enabled(monkeypatch):
    monkeypatch.setenv("FEATURE_FLAG", "true")

    assert read_feature_flag() is True
```

Với cache, registry hoặc singleton, cung cấp API reset rõ ràng hoặc tiêm đối tượng phụ thuộc vào test. Không dựa vào việc test runner sẽ tự tạo tiến trình mới cho từng test, vì nhiều runner giữ nguyên tiến trình để tiết kiệm thời gian.

### Kiểm soát đồng thời và thời gian

Nếu nhiều worker cùng cập nhật một tài nguyên, hãy dùng khóa, transaction hoặc thao tác nguyên tử phù hợp với hệ thống. Tốt hơn nữa, thiết kế dữ liệu riêng cho mỗi worker khi nghiệp vụ cho phép. Không dùng một mutex trong test để che lỗi race trong chính ứng dụng nếu môi trường thật cũng có thể gặp race.

Đối với logic thời gian, truyền clock vào thành phần cần kiểm thử hoặc dùng thư viện giả lập thời gian có cơ chế khôi phục sau test. Đối với tác vụ bất đồng bộ, chờ điều kiện hoàn tất có giới hạn thời gian và kiểm tra lỗi của tác vụ; sau đó hủy và chờ worker dừng. Không dùng thời gian chờ cố định thay cho tín hiệu hoàn tất có thể quan sát.

## 6. Xác minh bản sửa và duy trì test suite

Sau khi sửa nguyên nhân, xác minh ở nhiều mức:

1. Chạy riêng test từng thất bại để xác nhận hành vi mong đợi.
2. Chạy chuỗi test đã tái hiện lỗi để xác nhận phụ thuộc cũ đã biến mất.
3. Chạy toàn bộ suite tuần tự và theo cấu hình song song của CI.
4. Lặp lại các nhóm test nhạy cảm hoặc chạy với seed khác nhau nếu hệ thống hỗ trợ.
5. Chạy lại trên môi trường CI đại diện, lưu báo cáo, log và cấu hình thực thi.

Không coi một lần chạy đạt là đủ để kết luận lỗi ngẫu nhiên đã được xử lý. Với test từng thất bại không ổn định, cần số lần lặp đủ để tăng độ tin cậy và ghi lại điều kiện mỗi lần chạy. Nếu lỗi vẫn xuất hiện, giữ trạng thái defect đang mở và bổ sung bằng chứng thay vì đóng lỗi chỉ vì lần chạy cuối thành công.

Trong CI/CD, nên duy trì các lớp kiểm tra sau:

| Lớp kiểm tra | Mục đích | Bằng chứng cần lưu |
|---|---|---|
| Test riêng hoặc nhóm nhỏ | Phản hồi nhanh và khoanh vùng lỗi | Lệnh chạy, log, kết quả assertion |
| Toàn bộ suite | Phát hiện phụ thuộc thứ tự và nhiễm trạng thái | Danh sách test, thứ tự, báo cáo tổng |
| Chạy song song theo cấu hình CI | Phát hiện tranh chấp tài nguyên | Số worker, shard, worker ID, log theo test |
| Chạy lặp hoặc xáo trộn có seed | Phát hiện lỗi không ổn định và phụ thuộc thứ tự | Seed, số lần lặp, tỷ lệ đạt/thất bại |
| Chạy trên môi trường đại diện | Phát hiện khác biệt cấu hình và dịch vụ | Phiên bản runtime, container, cấu hình và artifact |

Theo dõi test flaky như một defect có chủ sở hữu, mức độ ảnh hưởng, bằng chứng, nguyên nhân giả định và thời hạn xử lý. Nếu cần tạm cách ly test khỏi bước chặn phát hành, phải ghi nhận rõ lý do, phạm vi ảnh hưởng và điều kiện đưa test trở lại. Retry tự động có thể giúp thu thập thêm bằng chứng nhưng không được dùng để biến một test không ổn định thành kết quả đạt đáng tin cậy.

## 7. Checklist điều tra

- [ ] Đã lưu commit, lệnh chạy, cấu hình, thứ tự, seed và log của lần thất bại.
- [ ] Đã xác nhận test chạy riêng đạt và tái hiện được lỗi khi chạy cùng nhóm test.
- [ ] Đã so sánh chạy tuần tự với chạy song song khi phù hợp.
- [ ] Đã thu hẹp được test hoặc tài nguyên có liên quan bằng cách giữ nguyên điều kiện tái hiện.
- [ ] Đã kiểm tra fixture, dữ liệu, cache, cấu hình toàn cục, tệp, cổng, đồng hồ và tác vụ nền.
- [ ] Đã sửa nguyên nhân và làm rõ quyền sở hữu, phạm vi sống của tài nguyên.
- [ ] Đã chạy lại test riêng, nhóm tái hiện, toàn suite và cấu hình CI liên quan.
- [ ] Đã lưu bằng chứng xác minh và cập nhật defect/flaky-test record.

## Kết luận

Test chỉ thất bại khi chạy cùng suite thường cho thấy ranh giới cô lập chưa rõ hoặc môi trường thực thi có trạng thái dùng chung. Điều tra hiệu quả bắt đầu bằng việc bảo toàn bằng chứng, tái hiện có kiểm soát, phân biệt phụ thuộc thứ tự với tranh chấp đồng thời, rồi thu hẹp nhóm test gây ảnh hưởng. Bản sửa tốt làm cho dữ liệu, cấu hình và tài nguyên có vòng đời rõ ràng, đồng thời được xác minh lại trong điều kiện chạy thực tế của CI/CD. Nhờ vậy, kết quả kiểm thử có thể tái lập, giải thích và truy vết qua các lần thực thi.
