# So sánh chạy riêng, chạy cả suite và chạy trên CI

Một test có thể đạt khi chạy riêng nhưng thất bại khi chạy cùng toàn bộ test suite hoặc chỉ thất bại trên CI. Ba kết quả này cho thấy test đang được thực thi trong những bối cảnh khác nhau: tiến trình, thứ tự, dữ liệu, tài nguyên, cấu hình và môi trường. Muốn tìm đúng nguyên nhân, cần so sánh có kiểm soát giữa các bối cảnh đó thay vì chỉ chạy lại test nhiều lần.

Trong vận hành kiểm thử, việc so sánh phải trả lời được: lỗi có tái hiện trong một tiến trình mới không, có cần test khác chạy trước không, có liên quan đến chạy song song không, và khác biệt nào giữa máy cá nhân với CI có thể giải thích lỗi. Kết quả điều tra cần gắn với commit, lệnh chạy, dữ liệu, seed, cấu hình và bằng chứng để người khác có thể lặp lại.

## 1. Hiểu đúng ba bối cảnh chạy

“Chạy riêng”, “chạy cả suite” và “chạy trên CI” không phải ba mức độ lớn nhỏ đơn thuần. Mỗi bối cảnh có thể thay đổi một hoặc nhiều điều kiện.

| Bối cảnh | Đặc điểm | Điều có thể làm test thất bại |
|---|---|---|
| Chạy riêng | Chỉ chọn một test; thường chạy trong tiến trình mới | Test thiếu setup, dữ liệu không tồn tại, dependency ngoài không sẵn sàng |
| Chạy cùng nhóm hoặc toàn suite | Nhiều test cùng tiến trình hoặc cùng môi trường; có thể có thứ tự và trạng thái dùng chung | Test trước để lại trạng thái, fixture không được reset, dữ liệu/tệp/tài nguyên bị dùng chung |
| Chạy trên CI | Chạy theo workflow, runner, container, shard và cấu hình của pipeline | Khác runtime, biến môi trường, quyền, network, dữ liệu, số worker, cách checkout hoặc bước setup |

Cần phân biệt hai ý nghĩa của “chạy riêng”:

- **Lệnh riêng, tiến trình mới:** test runner được khởi động lại, module và biến trong bộ nhớ được khởi tạo lại. Trạng thái ở database, cache, filesystem hoặc dịch vụ ngoài vẫn có thể tồn tại.
- **Chạy một mình trong cùng tiến trình:** test được chọn riêng trong một lệnh, nhưng nếu runner/plugin giữ tiến trình hoặc có setup dùng chung thì trạng thái có thể khác với lần chạy mới.

Khi điều tra, ghi rõ cách chạy riêng nào đã dùng. Một test đạt trong tiến trình mới không chứng minh nó độc lập với test khác nếu dữ liệu hoặc tài nguyên ngoài tiến trình vẫn được chia sẻ.

## 2. Giữ cố định điều kiện trước khi so sánh

So sánh chỉ có ý nghĩa khi biết những biến nào được giữ nguyên và biến nào thay đổi. Trước lần chạy đầu tiên, lưu:

- Commit SHA, nhánh, build ID và artifact được kiểm tra.
- Lệnh chạy đầy đủ, test selector, thứ tự test và thư mục làm việc.
- Phiên bản test runner, plugin, runtime, dependency lockfile và hệ điều hành.
- Biến môi trường liên quan, timezone, locale và cấu hình ứng dụng.
- Dữ liệu test, snapshot/schema, seed ngẫu nhiên và trạng thái cache.
- Số worker, shard, concurrency, retry và timeout.
- Phiên bản dịch vụ phụ trợ, network, quyền truy cập và trạng thái runner.
- Log, stack trace, báo cáo, thời điểm và artifact của lần chạy.

Không đưa secret, token, mật khẩu hoặc dữ liệu cá nhân vào báo cáo. Có thể lưu tên biến môi trường cùng giá trị đã khử nhạy cảm, checksum cấu hình hoặc trạng thái đã bật/tắt để người điều tra so sánh.

Khi một lần chạy thất bại, lưu bằng chứng trước khi reset môi trường hoặc dọn dữ liệu. Việc chạy lại có thể làm mất trạng thái ban đầu đã gây ra lỗi.

## 3. Lập ma trận tái hiện

Thực hiện theo từng bước, thay đổi một yếu tố mỗi lần. Ma trận dưới đây giúp phân loại lỗi:

| Lần chạy | Phạm vi | Tiến trình và thứ tự | Mục đích |
|---|---|---|---|
| A | Test lỗi | Tiến trình mới | Xác nhận test tự chạy có đạt không |
| B | Test nghi vấn trước + test lỗi | Cùng một lệnh, đúng thứ tự | Kiểm tra ảnh hưởng từ test chạy trước |
| C | Nhóm test nhỏ | Cùng tiến trình | Thu hẹp tập test có liên quan |
| D | Toàn suite tuần tự | Một worker | Phát hiện phụ thuộc thứ tự và trạng thái dùng chung |
| E | Toàn suite song song | Số worker giống CI | Phát hiện tranh chấp tài nguyên và dữ liệu |
| F | CI với cùng commit | Runner và workflow thực tế | Phát hiện khác biệt cấu hình hoặc hạ tầng |

Không phải lỗi nào cũng cần chạy đủ cả sáu bước. Nếu lỗi chỉ xuất hiện trong CI, hãy bắt đầu bằng việc xác nhận commit và lệnh thực tế, sau đó tái hiện trong môi trường gần CI nhất. Nếu lỗi xuất hiện sau một test cụ thể, tập trung vào thứ tự và trạng thái dùng chung.

## 4. Bước A: Chạy test lỗi riêng trong tiến trình mới

Chạy test bằng selector đầy đủ và lưu log, báo cáo:

```bash
pytest -q tests/test_checkout.py::test_payment_timeout \
  --junitxml=isolated.xml
```

Ghi lại:

- Test có được thu thập và thực thi đúng không?
- Fixture nào được tạo, dữ liệu nào được chuẩn bị?
- Lỗi xảy ra trong collection, setup, phần thân test hay teardown?
- Test thất bại ngay hay chỉ thất bại không ổn định qua nhiều lần?
- Có request nào timeout, dependency nào không sẵn sàng hoặc dữ liệu nào thiếu?

Nếu test thất bại ngay cả khi chạy riêng, điều tra logic của test, setup/fixture, dữ liệu và dependency trước. Nếu test đạt, chưa thể kết luận test không có lỗi; có thể điều kiện gây lỗi chỉ xuất hiện sau một thao tác khác hoặc dưới tải song song.

Nếu lỗi không ổn định, chạy lặp lại với cùng commit và điều kiện. Ghi số lần đạt/thất bại, seed, thời gian và worker. Tránh chỉ giữ lần chạy cuối cùng hoặc dùng retry để biến kết quả thành đạt.

## 5. Bước B: Chạy test nghi vấn cùng test lỗi

Khi test riêng đạt nhưng suite thất bại, chọn test có khả năng tạo hoặc thay đổi trạng thái liên quan. Chạy chúng trong cùng một tiến trình theo đúng thứ tự nghi vấn:

```bash
pytest -q \
  tests/test_settings.py::test_changes_default_setting \
  tests/test_checkout.py::test_payment_timeout
```

Nếu test lỗi chỉ thất bại khi chạy sau test đầu, đã có bằng chứng về mối liên hệ thứ tự. Tiếp theo, đổi thứ tự để kiểm tra chiều ảnh hưởng:

```bash
pytest -q \
  tests/test_checkout.py::test_payment_timeout \
  tests/test_settings.py::test_changes_default_setting
```

Diễn giải kết quả:

- **Chỉ lỗi khi test A chạy trước:** A có thể để lại trạng thái mà test lỗi phụ thuộc hoặc làm hỏng.
- **Lỗi dù thứ tự nào:** hai test có thể tranh chấp trạng thái, hoặc nguyên nhân nằm ở fixture/tài nguyên chung.
- **Không tái hiện khi chạy cặp:** cần mở rộng nhóm nghi vấn hoặc xem yếu tố thứ ba như fixture session, dữ liệu nền hay dịch vụ ngoài.

Kiểm tra biến toàn cục, singleton, cache, cấu hình, database, tệp tạm, cổng mạng, queue và tác vụ nền. Đặc biệt chú ý cleanup khi test trước thất bại: teardown không hoàn tất có thể để lại trạng thái ảnh hưởng test sau.

## 6. Bước C: Thu hẹp nhóm test gây ảnh hưởng

Nếu chưa biết test nào gây nhiễm trạng thái, dùng cách thu hẹp có kiểm soát:

1. Lấy danh sách test chạy trước test lỗi trong lần chạy thất bại.
2. Chia nhóm nghi vấn thành các phần nhỏ và chạy cùng test lỗi trong cùng tiến trình.
3. Giữ nguyên thứ tự tương đối và cấu hình để điều kiện tái hiện không thay đổi ngoài ý muốn.
4. Tiếp tục chia nhóm có thể tái hiện cho đến khi còn một test hoặc một nhóm nhỏ.
5. Bỏ test nghi vấn khỏi chuỗi để kiểm tra lỗi có biến mất không; thêm lại để xác nhận lỗi xuất hiện lại.

Ví dụ, nếu nhóm 16 test tái hiện lỗi, chia thành hai nhóm 8 test trước lỗi. Nếu nhóm đầu tái hiện, tiếp tục chia nhóm đó; nếu cả hai nhóm riêng đều không tái hiện nhưng 16 test cùng nhau có lỗi, có thể có tương tác giữa các nhóm và cần kiểm tra cặp hoặc trạng thái chung.

Khi thứ tự test được runner tự quyết định, lưu thứ tự thu thập/thực thi thực tế. Nếu dùng plugin xáo trộn thứ tự, lưu seed và phiên bản plugin. Chỉ bật xáo trộn khi đã có cách tái hiện bằng seed cố định; nếu không, mỗi lần chạy có thể tạo một thứ tự khác và làm mất khả năng so sánh.

## 7. Bước D: So sánh toàn suite tuần tự và song song

Chạy toàn suite tuần tự để phát hiện phụ thuộc thứ tự mà không có tranh chấp đồng thời. Sau đó chạy song song với số worker tương đương CI.

Với pytest-xdist đã được cài:

```bash
# Chạy tuần tự trong một worker
pytest -q -n 0

# Chạy song song với bốn worker
pytest -q -n 4
```

Nếu suite tuần tự thất bại, ưu tiên điều tra thứ tự, trạng thái trong tiến trình, fixture và dữ liệu được giữ lại. Nếu tuần tự đạt nhưng song song thất bại, tập trung vào:

- Nhiều worker cùng sửa một bản ghi, tài khoản, tenant hoặc schema.
- Tên tệp, cổng, queue key hoặc cache key cố định.
- Thao tác đọc-sửa-ghi không nguyên tử hoặc thiếu transaction/lock phù hợp.
- Tài nguyên phụ trợ không chịu được concurrency hiện tại.
- Test dựa vào thứ tự hoàn tất của tác vụ bất đồng bộ.
- Worker dùng chung biến môi trường hoặc thư mục làm việc bị thay đổi.

Đừng giả định lỗi song song là lỗi của test runner. Có thể ứng dụng hoặc database đang bộc lộ race condition thật. Chỉ giảm số worker để xác định ngưỡng tái hiện; bản sửa cần giải quyết quyền sở hữu tài nguyên và tính đồng bộ phù hợp.

## 8. Bước F: Đối chiếu môi trường CI

Khi test chạy được trên máy cá nhân nhưng thất bại trên CI, trước tiên xác nhận CI đang kiểm tra đúng commit và đúng mã nguồn. Với PR, một số nền tảng chạy merge commit tạm thời hoặc trạng thái hợp nhất giả lập; điều này có thể khác commit nhánh nguồn mà người phát triển đang chạy.

So sánh các nhóm sau:

| Nhóm | Máy cá nhân | CI cần xác minh |
|---|---|---|
| Mã nguồn | Branch và commit hiện tại | Commit SHA, merge ref, checkout depth và submodule |
| Runtime | Phiên bản cài trên máy | Phiên bản runtime trong image/runner |
| Dependency | Môi trường local và cache | Lockfile, package index, cache và bước cài đặt |
| Hệ điều hành | Windows/macOS/Linux | Image runner, kernel, filesystem và phân biệt chữ hoa/thường |
| Cấu hình | File local, biến shell | Secret/variable, default, timezone, locale và feature flag |
| Dữ liệu | Database/cache local | Snapshot, migration, seed, tenant và quyền truy cập |
| Tài nguyên | CPU, RAM và network local | Quota, container limit, concurrency, disk và network policy |
| Thực thi | Lệnh test được gõ thủ công | Workflow, selector, marker, shard, worker, timeout và retry |

Các khác biệt thường gặp:

- **Phân biệt chữ hoa/thường trong đường dẫn:** đường dẫn có thể hoạt động trên một filesystem nhưng lỗi trên filesystem khác.
- **Timezone và locale:** ngày tháng, định dạng số hoặc so sánh chuỗi có thể thay đổi.
- **Thứ tự test:** máy cá nhân chỉ chạy một test; CI chạy toàn suite hoặc xáo trộn thứ tự.
- **Quyền truy cập:** CI chạy bằng user khác, thiếu quyền ghi thư mục hoặc không truy cập được secret.
- **Tài nguyên:** runner có CPU/memory quota thấp hơn, bị throttling hoặc chịu tải nền.
- **Network:** DNS, proxy, firewall, TLS hoặc rate limit khác với máy cá nhân.
- **Dữ liệu:** CI tạo database mới, còn máy cá nhân có dữ liệu cũ hoặc cache đã nóng.
- **Trigger và checkout:** pipeline chạy merge commit, branch khác hoặc artifact khác với phiên bản local.

Không nên kết luận “CI không ổn định” trước khi xác minh các điều kiện này. Hãy lưu manifest môi trường và lệnh chạy từ log CI.

## 9. Tái hiện CI trên môi trường gần tương đương

Sau khi biết image, runtime, dependency và lệnh chạy của CI, thử tái hiện trong container hoặc môi trường có cấu hình tương tự. Ví dụ:

```bash
# Xem phiên bản runtime và test runner
python --version
pytest --version

# Cài đúng dependency từ lockfile của dự án
pip install -r requirements.txt

# Chạy đúng selector/lệnh đã ghi nhận từ CI
pytest -q tests/test_checkout.py::test_payment_timeout
```

Các lệnh trên là minh họa; phải dùng đúng package manager và lockfile của repository. Nếu CI dùng Docker image, ưu tiên chạy cùng image digest thay vì chỉ dùng một tag có thể thay đổi. Nếu CI dùng database/service container, cần dựng đúng phiên bản và cấu hình tương đương.

Tái hiện gần CI có thể khoanh vùng khác biệt nhưng không bảo đảm tái tạo được runner vật lý, network policy hoặc tải nền của nền tảng. Nếu lỗi chỉ xuất hiện trên một runner cụ thể, cần giữ lại runner label, image, vùng, thời điểm và log hạ tầng để nhóm vận hành kiểm tra.

## 10. Phân loại nguyên nhân từ mẫu kết quả

Ma trận kết quả giúp định hướng điều tra:

| Chạy riêng | Cùng suite tuần tự | Song song | CI | Hướng nghi vấn chính |
|---|---|---|---|---|
| Fail | Fail | Fail | Fail | Lỗi test, setup, dữ liệu hoặc dependency cơ bản |
| Pass | Fail | Fail | Fail | Phụ thuộc thứ tự, trạng thái dùng chung hoặc fixture không reset |
| Pass | Pass | Fail | Fail | Race condition, dữ liệu/tài nguyên dùng chung hoặc quá tải phụ trợ |
| Pass | Pass | Pass | Fail | Khác biệt môi trường, quyền, network, commit hoặc cấu hình CI |
| Không ổn định | Không ổn định | Không ổn định | Không ổn định | Timing, dữ liệu biến động, dependency ngoài hoặc flaky test |
| Pass | Pass | Pass | Pass ở lần chạy lại | Lỗi có thể tạm thời; cần giữ bằng chứng lần thất bại và xác định nguyên nhân trước khi đóng |

Đây là hướng dẫn suy luận, không phải quy tắc tuyệt đối. Ví dụ một lỗi dữ liệu ngoài có thể chỉ xảy ra trên CI vì CI dùng chung một database; một race condition cũng có thể xảy ra khi chạy tuần tự nếu tác vụ nền chưa hoàn tất.

Phân loại cuối cùng nên ghi rõ mức độ tin cậy: nguyên nhân đã xác nhận, giả thuyết đang kiểm tra hay chưa đủ bằng chứng. Không biến một tương quan như “test A chạy trước test B” thành kết luận nguyên nhân nếu chưa thử bỏ A và thêm lại A để xác nhận.

## 11. Thu thập bằng chứng và quản lý defect

Khi phát hiện khác biệt, tạo một hồ sơ điều tra có thể chia sẻ. Tối thiểu gồm:

- Test ID và lệnh chạy chính xác cho từng bối cảnh.
- Commit SHA và artifact digest nếu có.
- Thứ tự test hoặc seed xáo trộn, số worker và shard.
- Runtime, OS/image, dependency, cấu hình và biến môi trường đã khử nhạy cảm.
- Dữ liệu/snapshot ID, trạng thái cache và định danh tài nguyên dùng chung.
- Stack trace, log trước lỗi, JUnit XML, request ID/trace và thời gian.
- Kết quả từng lần chạy, gồm cả retry và lần chạy đạt sau thất bại.
- Nguyên nhân đã xác nhận hoặc giả thuyết, cách tái hiện và bước tiếp theo.

Defect nên ghi rõ phạm vi ảnh hưởng: chỉ local, cả suite, chỉ song song, chỉ CI hay nhiều môi trường. Gắn owner, mức độ nghiêm trọng, commit liên quan và bằng chứng. Với flaky test, lưu tỷ lệ thất bại theo số lần chạy và điều kiện; không đóng defect chỉ vì một lần chạy sau đó đạt.

Nếu tạm cách ly test khỏi status check bắt buộc, cần có lý do, chủ sở hữu, thời hạn và kế hoạch đưa test trở lại. Việc retry hoặc quarantine không thay thế việc sửa nguyên nhân.

## 12. Ví dụ quy trình điều tra hoàn chỉnh

Giả sử `test_payment_timeout` đạt khi chạy riêng nhưng thất bại trong CI sau khi `test_changes_default_timeout` chạy.

1. Lưu run ID, commit, lệnh CI, worker, log và cấu hình timeout trước khi chạy lại.
2. Chạy `test_payment_timeout` trong tiến trình mới. Nếu đạt, ghi nhận đây là kết quả baseline.
3. Chạy hai test trong cùng một lệnh với `test_changes_default_timeout` trước. Nếu lỗi xuất hiện, lặp lại để xác nhận.
4. Đảo thứ tự hai test. Nếu lỗi biến mất, nghi vấn test đầu đã thay đổi cấu hình timeout toàn cục.
5. Kiểm tra fixture và teardown của test đầu; xác định cấu hình được lưu ở singleton hoặc biến môi trường và không được khôi phục.
6. Sửa fixture để lưu giá trị cũ và khôi phục trong teardown, kể cả khi assertion hoặc exception xảy ra.
7. Chạy lại test riêng, cặp test theo cả hai thứ tự, toàn suite tuần tự và cấu hình CI.
8. Lưu báo cáo trước/sau, cập nhật defect với nguyên nhân và commit sửa lỗi.

Ví dụ minh họa fixture khôi phục cấu hình trong pytest:

```python
import pytest

@pytest.fixture
def default_timeout(settings):
    previous = settings.request_timeout
    settings.request_timeout = 3.0
    try:
        yield settings.request_timeout
    finally:
        settings.request_timeout = previous

def test_changes_default_timeout(default_timeout):
    assert default_timeout == 3.0
```

Trong ứng dụng thực, có thể dùng `monkeypatch`, dependency injection hoặc API cấu hình có phạm vi thay vì sửa trực tiếp singleton. Điều quan trọng là trạng thái được khôi phục trong `finally`/teardown và test khác không phụ thuộc thứ tự.

## 13. Checklist so sánh ba bối cảnh chạy

- [ ] Đã lưu commit, artifact, lệnh chạy và cấu hình của lần thất bại.
- [ ] Đã xác định “chạy riêng” là tiến trình mới hay chỉ chọn một test trong runner hiện tại.
- [ ] Đã chạy test lỗi riêng và lưu kết quả cùng log.
- [ ] Đã thử chạy cùng test nghi vấn theo đúng thứ tự và đảo thứ tự.
- [ ] Đã thu hẹp nhóm test nếu chưa xác định được nguồn gây ảnh hưởng.
- [ ] Đã so sánh toàn suite tuần tự với chạy song song theo cấu hình CI.
- [ ] Đã đối chiếu commit, runtime, dependency, OS, dữ liệu, quyền và network giữa local/CI.
- [ ] Đã kiểm tra fixture, cache, biến toàn cục, tệp, database, queue và tác vụ nền.
- [ ] Đã giữ seed, worker, shard, retry và log cho từng attempt.
- [ ] Đã phân loại nguyên nhân là xác nhận, giả thuyết hay chưa đủ bằng chứng.
- [ ] Đã chạy xác minh sau sửa ở phạm vi riêng, suite và CI phù hợp.
- [ ] Đã cập nhật defect/flaky-test record và lưu bằng chứng có thể truy vết.

## Kết luận

So sánh chạy riêng, chạy cùng suite và chạy trên CI giúp xác định lỗi bắt nguồn từ test, trạng thái dùng chung, concurrency hay khác biệt môi trường. Hãy giữ cố định commit và dữ liệu, thay đổi từng điều kiện, kiểm tra thứ tự, so sánh tuần tự với song song rồi đối chiếu manifest CI. Bằng chứng cần bao gồm lệnh, seed, worker, cấu hình, log và kết quả của mọi attempt. Khi nguyên nhân được xác nhận và bản sửa được kiểm tra trong bối cảnh đã gây lỗi, kết quả kiểm thử mới có thể được xem là ổn định và truy vết được.
