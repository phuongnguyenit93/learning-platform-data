# Giảm nhiễu log nhưng vẫn giữ thông tin khi test thất bại

Log kiểm thử là bằng chứng quan trọng để xác định điều gì đã xảy ra, ở test nào, trong điều kiện nào và vì sao kết quả không đạt. Tuy nhiên, khi suite có hàng nghìn test hoặc chạy trên nhiều worker, log quá chi tiết có thể che khuất lỗi thật, làm tăng chi phí lưu trữ và khiến việc điều tra mất thời gian. Ngược lại, giảm log quá mạnh có thể xóa mất thông tin cần thiết để tái hiện lỗi.

Mục tiêu vận hành là giữ log ngắn gọn ở luồng theo dõi trực tiếp, đồng thời bảo toàn bằng chứng chẩn đoán có cấu trúc cho các test thất bại. Cách làm hiệu quả kết hợp mức log rõ ràng, capture theo test, lọc sự kiện lặp, lưu artifact khi lỗi và định danh xuyên suốt từ CI đến test runner.

## 1. Vì sao log kiểm thử dễ trở nên nhiễu?

Nhiễu log thường xuất hiện khi hệ thống ghi quá nhiều sự kiện có giá trị chẩn đoán thấp hoặc ghi lặp cùng một thông tin. Một số nguyên nhân phổ biến:

- Ghi log cho mọi vòng lặp, từng bản ghi hoặc từng request thành công trong một test tải lớn.
- Nhiều lớp cùng ghi lại một lỗi: HTTP client, service, middleware, test helper và test runner.
- Retry tạo nhiều stack trace giống nhau nhưng không liên kết các lần thử với nhau.
- Mỗi worker ghi cùng một sự kiện hoặc ghi vào một file chung khiến dòng log xen lẫn.
- Log chứa payload lớn, response body hoặc dữ liệu nhạy cảm không cần thiết.
- Log debug được bật mặc định trong toàn bộ pipeline, kể cả các job chỉ cần phản hồi nhanh.
- Test thất bại chỉ để lại thông báo assertion ngắn, trong khi log chi tiết đã bị tắt hoặc không được lưu thành artifact.

Ví dụ, một test xử lý 10.000 bản ghi có thể ghi một dòng cho mỗi bản ghi. Nếu chỉ có một bản ghi lỗi ở cuối, người điều tra phải tìm qua hàng nghìn dòng lặp. Tốt hơn là ghi tổng số bản ghi, thời lượng và kết quả tổng hợp; chỉ ghi chi tiết của bản ghi lỗi cùng định danh đủ để truy xuất.

## 2. Phân tầng log theo người sử dụng

Không phải mọi người đọc log đều cần cùng một mức chi tiết. Có thể tách thông tin thành ba tầng:

| Tầng | Đối tượng | Nội dung | Cách hiển thị |
|---|---|---|---|
| Tóm tắt lần chạy | Người theo dõi pipeline, reviewer | Tổng số test, pass/fail/skip, thời lượng, nhóm lỗi | Console hoặc summary của CI |
| Log vận hành | Người trực CI, người điều tra bước đầu | Cảnh báo, lỗi, sự kiện vòng đời test và tài nguyên | Console có lọc theo mức và nhóm |
| Bằng chứng chi tiết | Người xử lý defect hoặc flaky test | Stack trace, log theo test, stdout/stderr, request ID, artifact và trạng thái môi trường | Artifact có định danh run/test/worker và thời hạn lưu |

Luồng console nên ưu tiên thông tin có thể dẫn tới hành động. Bằng chứng chi tiết được lưu riêng và chỉ cần mở khi có test thất bại hoặc khi cần điều tra. Điều này giúp pipeline dễ đọc mà vẫn giữ đủ dữ liệu cho phân tích sau đó.

Không nên chỉ giữ log của test thất bại rồi xóa toàn bộ ngữ cảnh trước đó. Lỗi thường bắt nguồn từ một thao tác thành công trước assertion, ví dụ cấu hình bị thay đổi, dữ liệu bị ghi sai hoặc một request bắt đầu timeout. Hãy giữ một cửa sổ sự kiện trước lỗi, log setup/teardown và các thông tin liên quan trong cùng test.

## 3. Dùng mức log nhất quán

Định nghĩa ý nghĩa từng mức để mọi module ghi log cùng cách:

| Mức | Dùng khi | Ví dụ |
|---|---|---|
| DEBUG | Chi tiết kỹ thuật chỉ cần khi điều tra sâu | Tham số truy vấn đã được làm sạch, nhánh xử lý, thời gian từng bước |
| INFO | Sự kiện có ý nghĩa trong luồng thực thi | Bắt đầu test, tạo fixture, hoàn tất một giao dịch tổng hợp |
| WARNING | Bất thường có thể tiếp tục nhưng cần theo dõi | Retry do timeout tạm thời, cache miss bất thường |
| ERROR | Một thao tác hoặc test không thể hoàn tất đúng | Request thất bại, fixture không tạo được dữ liệu, assertion thất bại |
| CRITICAL | Hệ thống hoặc môi trường không thể tiếp tục an toàn | Mất kết nối hạ tầng trọng yếu, dữ liệu môi trường bị hỏng nghiêm trọng |

Không dùng `ERROR` cho mọi trường hợp test có kết quả âm tính theo nghiệp vụ nếu đó là hành vi được mong đợi. Ví dụ, kiểm thử xác nhận API trả HTTP 404 cho tài nguyên không tồn tại có thể là một test đạt; log mức INFO hoặc DEBUG tùy giá trị vận hành. Ngược lại, một lỗi assertion không được hạ xuống DEBUG chỉ để làm console yên tĩnh.

Đặt ngưỡng console và ngưỡng capture riêng. Console có thể chỉ hiển thị WARNING trở lên trong khi test runner vẫn capture INFO hoặc DEBUG cho test thất bại. Cách tách này giảm nhiễu trực tiếp mà không làm mất ngữ cảnh.

## 4. Capture log theo test thay vì in tất cả ra console

Test runner thường hỗ trợ thu stdout, stderr và log theo từng test. Với pytest, capture được bật mặc định; nội dung capture thường được hiển thị trong báo cáo khi test thất bại. Tùy chọn `-s` hoặc `--capture=no` tắt capture và thường khiến log của mọi test đổ trực tiếp ra console, vì vậy không nên bật trong pipeline thông thường nếu suite có nhiều output.

Ví dụ chạy pytest với log capture ở mức INFO và xuất báo cáo JUnit XML:

```bash
pytest -q \
  --log-level=INFO \
  --show-capture=all \
  --junitxml=reports/junit.xml
```

`--show-capture=all` yêu cầu pytest hiển thị các phần stdout, stderr và log đã capture trong báo cáo lỗi. Có thể chọn `stdout`, `stderr`, `log` hoặc `no` nếu chỉ cần một loại nội dung. Không nên dùng `--show-capture=no` khi cần chẩn đoán từ output của test.

Nếu cần log trực tiếp khi test đang chạy, bật live logging với mức cao hơn, ví dụ WARNING, trong khi capture log ở mức INFO:

```ini
# pytest.ini
[pytest]
log_cli = true
log_cli_level = WARNING
log_level = INFO
```

Trong cấu hình này, WARNING trở lên được phát trực tiếp; log từ INFO trở lên vẫn được pytest capture và có thể xuất hiện ở phần chi tiết của test thất bại. Hành vi cụ thể còn phụ thuộc phiên bản pytest và plugin được cài, vì vậy nên kiểm tra bằng một test mẫu cố ý thất bại trước khi áp dụng rộng.

Đối với các test chạy song song bằng pytest-xdist, tránh để nhiều worker cùng ghi vào một file log không có cơ chế đồng bộ. Có thể tạo file theo worker hoặc thu log qua cơ chế tập trung có gắn worker ID. Nếu test runner hoặc plugin không bảo đảm thứ tự dòng giữa các tiến trình, không suy luận thứ tự toàn cục chỉ từ thứ tự file.

## 5. Ghi log có cấu trúc và định danh rõ ràng

Log có cấu trúc giúp tìm kiếm, lọc và tổng hợp bằng máy. Mỗi sự kiện nên có các trường nhất quán:

- `timestamp`: thời điểm theo UTC hoặc định dạng có timezone.
- `level`: mức log.
- `event`: tên sự kiện ổn định, ví dụ `test.started`, `fixture.created`, `request.failed`.
- `run_id`, `commit_sha`: định danh lần chạy và phiên bản mã.
- `test_id`, `suite`, `shard_id`, `worker_id`: vị trí thực thi.
- `request_id` hoặc `correlation_id`: liên kết với request và trace liên quan.
- `duration_ms`, `status`, `error_type`: số liệu và trạng thái có thể tổng hợp.

Ví dụ một sự kiện JSON:

```json
{
  "timestamp": "2026-12-11T05:10:22.341Z",
  "level": "ERROR",
  "event": "request.failed",
  "run_id": "ci-8421",
  "test_id": "tests/test_checkout.py::test_payment_timeout",
  "worker_id": "gw2",
  "request_id": "req-71c9",
  "duration_ms": 3000,
  "status": 504,
  "error_type": "GatewayTimeout"
}
```

Tên sự kiện nên ổn định theo thời gian, không đưa ID động vào tên event. Đặt ID trong field riêng để hệ thống có thể nhóm các sự kiện cùng loại. Dùng UTC hoặc timestamp có offset để liên kết log giữa runner, ứng dụng và dịch vụ phụ trợ.

Ví dụ với Python logging, có thể truyền ngữ cảnh bằng `extra` và ghi exception cùng stack trace:

```python
import logging

logger = logging.getLogger(__name__)

def call_service(client, run_id, test_id, worker_id):
    try:
        response = client.get("/health")
        logger.info(
            "service response received",
            extra={
                "event": "service.response",
                "run_id": run_id,
                "test_id": test_id,
                "worker_id": worker_id,
                "status": response.status_code,
            },
        )
        response.raise_for_status()
    except Exception:
        logger.exception(
            "service request failed",
            extra={
                "event": "service.request_failed",
                "run_id": run_id,
                "test_id": test_id,
                "worker_id": worker_id,
            },
        )
        raise
```

`extra` chỉ đưa các field vào `LogRecord`; formatter hoặc logging handler phải được cấu hình để xuất các field đó thành JSON hoặc định dạng có cấu trúc. `logger.exception()` cần được gọi bên trong khối `except` để ghi thông tin exception. Sau khi ghi log, dùng `raise` để giữ nguyên lỗi cho test runner; không nuốt exception chỉ vì đã có log.

## 6. Giảm log lặp mà không che giấu lỗi

Một sự kiện có thể lặp hàng nghìn lần khi một dịch vụ phụ trợ không sẵn sàng hoặc một vòng lặp xử lý nhiều bản ghi. Thay vì ghi toàn bộ nội dung giống nhau, có thể áp dụng các cách sau:

### Ghi tổng hợp thay cho từng phần tử

Thay vì log mỗi bản ghi thành công, ghi số lượng và thời gian tổng:

```python
logger.info(
    "batch processing completed",
    extra={
        "event": "batch.completed",
        "processed_count": len(items),
        "failed_count": len(failures),
        "duration_ms": elapsed_ms,
    },
)
```

Nếu có lỗi, ghi riêng các ID lỗi và loại lỗi. Chỉ đưa payload cần thiết vào log; không ghi toàn bộ dữ liệu của batch nếu một vài field đủ để truy vết.

### Gộp sự kiện lặp và giữ bộ đếm

Khi cùng một cảnh báo lặp lại, có thể ghi lần đầu, sau đó gộp các lần tiếp theo thành bộ đếm theo khoảng thời gian. Bản ghi tổng hợp cần có `event`, `first_seen`, `last_seen`, `count`, `sample` và phạm vi worker. Như vậy người điều tra biết lỗi xuất hiện bao nhiêu lần và ở đâu mà không phải đọc hàng nghìn dòng giống nhau.

### Lấy mẫu có điều kiện

Có thể lấy mẫu một tỷ lệ log thành công có tần suất rất cao, nhưng không được lấy mẫu mù các sự kiện thất bại. Luôn giữ ERROR/CRITICAL, exception, assertion failure, timeout, dữ liệu kiểm thử sai và thông tin môi trường liên quan. Với WARNING, chỉ áp dụng lọc hoặc gộp khi đã xác định rõ loại cảnh báo nào có thể bỏ qua; giữ bộ đếm và một mẫu đại diện.

Nếu cần giới hạn tốc độ log, bộ giới hạn nên phân biệt loại sự kiện và cung cấp số lượng bị loại hoặc gộp. Một thông báo như `suppressed_count=1840` giúp nhận ra log đã được nén. Không âm thầm loại bỏ toàn bộ log sau khi đạt ngưỡng.

### Không lặp lại stack trace ở mọi tầng

Một tầng chịu trách nhiệm ghi stack trace đầy đủ; các tầng gọi phía trên có thể bổ sung ngữ cảnh ngắn và giữ exception chain. Tránh để mỗi lớp vừa log exception vừa bọc exception mới mà không giữ nguyên nguyên nhân. Điều này vừa giảm nhiễu vừa tránh mất gốc lỗi.

## 7. Chỉ ghi chi tiết nhạy cảm khi có nhu cầu

Log chi tiết có thể chứa token, mật khẩu, cookie, header xác thực, dữ liệu cá nhân, thông tin thanh toán hoặc payload nghiệp vụ. Giữ log đầy đủ không có nghĩa là lưu mọi dữ liệu thô.

Áp dụng các nguyên tắc:

- Không ghi secret hoặc credential; lọc các header như `Authorization`, `Cookie` và trường nhạy cảm trong JSON.
- Che hoặc băm định danh người dùng nếu chỉ cần liên kết các sự kiện.
- Giới hạn độ dài payload và ghi kích thước, content type hoặc checksum khi đủ dùng.
- Tránh lưu body của request/response mặc định; chỉ bật capture có chọn lọc cho test điều tra và dùng dữ liệu giả lập.
- Đặt quyền truy cập artifact theo vai trò và thời hạn lưu phù hợp.
- Ghi rõ nếu log đã được redaction hoặc cắt ngắn để người điều tra hiểu giới hạn bằng chứng.

Nếu cần lưu request/response để điều tra, hãy dùng một allowlist field, dữ liệu tổng hợp hoặc fixture giả lập. Không đưa log chứa dữ liệu nhạy cảm vào artifact công khai hoặc báo cáo PR.

## 8. Bảo toàn bằng chứng khi test thất bại

Một gói bằng chứng đủ tốt cần giúp người khác xác định chính xác test, lần chạy và điều kiện đã tạo ra lỗi. Tối thiểu nên có:

- Tên test đầy đủ, suite, shard, worker và attempt/retry.
- Commit SHA, build ID, phiên bản runner, runtime và dependency liên quan.
- Kết quả assertion hoặc exception cùng stack trace đầy đủ.
- Log đã capture của test, stdout/stderr và sự kiện ngay trước lỗi.
- Dữ liệu đầu vào hoặc snapshot ID, seed, cấu hình và biến môi trường đã được làm sạch.
- Request/correlation ID, trace hoặc ảnh chụp màn hình nếu test cần giao diện.
- JUnit XML hoặc báo cáo tương đương, thời lượng và trạng thái test.
- Thông tin dịch vụ phụ trợ, trạng thái môi trường và log hạ tầng liên quan.

Giữ một cửa sổ log trước và sau thời điểm thất bại. Ví dụ, khi timeout ở request cuối, cần biết request nào chạy ngay trước đó, queue depth thay đổi ra sao và service có vừa khởi động lại hay không. Với test dài, có thể dùng ring buffer: giữ các sự kiện gần nhất trong bộ nhớ và xả buffer ra artifact khi test thất bại. Cần đảm bảo buffer không chỉ được ghi sau khi tiến trình đã chết.

Đối với test đạt, có thể chỉ lưu summary và một mẫu log hoặc không lưu log chi tiết nếu chính sách cho phép. Với test thất bại, luôn lưu gói bằng chứng đầy đủ theo cấu hình đã định. Không xóa log của lần thử đầu khi retry thành công; lần thất bại ban đầu có thể là bằng chứng duy nhất của flaky test.

## 9. Lưu artifact và liên kết với pipeline

Log chi tiết nên được lưu dưới dạng artifact có thời hạn, tên dễ truy xuất và định danh không trùng. Ví dụ cấu trúc:

```text
artifacts/
  run-8421/
    summary.json
    junit.xml
    environment.json
    logs/
      gw0-test-checkout.log
      gw1-test-catalog.log
    traces/
      req-71c9.trace
    screenshots/
      test-payment-timeout.png
```

Mỗi artifact nên liên kết với run ID, commit SHA và test ID. Khi nhiều shard chạy đồng thời, thêm shard ID hoặc worker ID vào tên file để tránh ghi đè. Artifact tổng hợp có thể chứa đường dẫn hoặc chỉ mục tới các file chi tiết.

Ví dụ GitHub Actions lưu báo cáo kể cả khi test thất bại:

```yaml
steps:
  - name: Prepare report folder
    run: mkdir -p reports

  - name: Run tests
    run: pytest -q --log-level=INFO --junitxml=reports/junit.xml

  - name: Upload diagnostic evidence
    if: always()
    uses: actions/upload-artifact@v4
    with:
      name: test-evidence-${{ github.run_id }}-${{ github.run_attempt }}
      path: |
        reports/
        logs/
      if-no-files-found: warn
      retention-days: 14
```

`if: always()` cho phép bước upload được xét chạy sau khi bước test thất bại. Thư mục phải được tạo và các file phải thực sự được ghi ra. Với job bị hủy đột ngột hoặc runner mất kết nối, không thể bảo đảm mọi artifact đều được upload; cần ghi rõ giới hạn này trong quy trình lưu bằng chứng.

Đặt thời hạn lưu theo giá trị điều tra và yêu cầu vận hành. Log chi tiết có thể giữ ngắn hơn báo cáo tổng hợp; bằng chứng liên quan incident hoặc defect nghiêm trọng có thể cần được chuyển vào kho lưu trữ có kiểm soát theo chính sách của tổ chức.

## 10. Xử lý retry và flaky test

Retry có thể giúp xác định lỗi tạm thời, nhưng nếu chỉ lưu kết quả cuối cùng, một test thất bại ở lần đầu rồi đạt ở lần hai sẽ bị hiểu nhầm là ổn định. Cần lưu mỗi attempt riêng:

| Trường | Ý nghĩa |
|---|---|
| `test_id` | Test được thực thi |
| `attempt` | Số thứ tự lần thử |
| `initial_status` | Kết quả lần đầu |
| `final_status` | Kết quả sau chính sách retry |
| `failure_type` | Assertion, timeout, infrastructure, setup hoặc loại khác |
| `retry_reason` | Lý do cho phép chạy lại |
| `evidence_ref` | Artifact/log của từng attempt |

Chỉ retry lỗi tạm thời đã phân loại và có giới hạn. Không retry assertion deterministic để che regression. Khi test đạt sau retry, vẫn ghi nhận trạng thái flaky và mở hoặc cập nhật defect theo chính sách. Log của lần thất bại đầu tiên phải được giữ cùng log của lần chạy lại để so sánh điều kiện.

Nếu log được gộp qua nhiều attempt, phải giữ trường attempt và không trộn sự kiện của các lần chạy thành một chuỗi không phân biệt. Mỗi attempt cần có thời gian bắt đầu, kết thúc và worker riêng.

## 11. Thiết kế log cho test song song và test tải

Khi suite chạy trên nhiều worker, log có thể đến không theo thứ tự thời gian hiển thị. Đừng dựa vào thứ tự dòng trong console để kết luận test nào gây lỗi. Hãy dùng timestamp, test ID, worker ID và correlation ID.

Với test song song:

- Gắn worker ID và shard ID vào mọi log của test.
- Dùng file hoặc stream riêng cho worker nếu logger không an toàn khi nhiều tiến trình cùng ghi.
- Đồng bộ thời gian giữa runner và dịch vụ phụ trợ.
- Giữ thứ tự sự kiện trong cùng một request bằng sequence hoặc trace span khi cần.
- Khi tổng hợp, giữ nguồn gốc của từng dòng log và không loại bỏ sự kiện lỗi chỉ vì trùng message.

Với test tải hoặc benchmark, không ghi một log cho mỗi request thành công nếu tốc độ rất cao. Thu thập histogram, counter và summary ở phía generator; ghi mẫu request lỗi với ID, status, latency và trace ID. Giữ raw metrics để phân tích p95/p99 và lưu log chi tiết có giới hạn cho các lỗi đại diện. Nếu sampling, ghi rõ tỷ lệ lấy mẫu và tổng số sự kiện bị bỏ hoặc gộp.

## 12. Quy trình điều tra khi log quá nhiều hoặc thiếu thông tin

Khi một lần chạy khó đọc hoặc không đủ bằng chứng, thực hiện theo trình tự:

1. **Xác định nguồn nhiễu:** test nào, logger nào, worker nào và loại sự kiện nào tạo nhiều dòng nhất?
2. **Xác định thông tin có giá trị:** field nào giúp phân biệt lỗi, request, dữ liệu và môi trường?
3. **Điều chỉnh tầng hiển thị:** giảm mức live console, bật capture theo test và lưu artifact chi tiết.
4. **Gộp sự kiện lặp:** tổng hợp counter, giữ mẫu đại diện và số lượng bị gộp.
5. **Kiểm tra failure path:** tạo một test cố ý thất bại để xác nhận stack trace, log, stdout/stderr và artifact vẫn xuất hiện.
6. **Kiểm tra retry và song song:** xác nhận attempt, shard và worker được phân biệt, không ghi đè file.
7. **Kiểm tra redaction và quyền truy cập:** bảo đảm log đủ hữu ích nhưng không lộ dữ liệu nhạy cảm.
8. **Đo lại:** so sánh dung lượng log, thời gian đọc điều tra và tỷ lệ lỗi có đủ bằng chứng trước/sau thay đổi.

Không đánh giá thành công chỉ bằng việc dung lượng log giảm. Một cấu hình tốt phải giảm thời gian tìm lỗi mà vẫn giữ đủ thông tin để tái hiện. Nếu sau khi thay đổi không thể xác định test, request hoặc môi trường gây lỗi, mức lọc đã quá mạnh.

## 13. Checklist giảm nhiễu và giữ bằng chứng

- [ ] Mỗi mức log có ý nghĩa thống nhất giữa các module.
- [ ] Console ưu tiên summary và cảnh báo có thể hành động.
- [ ] Log stdout/stderr và logging được capture theo test.
- [ ] Test thất bại giữ stack trace, log trước lỗi và thông tin setup/teardown.
- [ ] Mỗi sự kiện có run ID, test ID và worker/shard ID khi cần.
- [ ] Sự kiện lặp được gộp kèm bộ đếm và mẫu đại diện.
- [ ] Sampling chỉ áp dụng có kiểm soát cho log thành công; lỗi không bị loại âm thầm.
- [ ] Retry lưu riêng từng attempt và không xóa bằng chứng thất bại ban đầu.
- [ ] Artifact có tên duy nhất, liên kết commit và run, có thời hạn lưu.
- [ ] Log đã được redaction và giới hạn quyền truy cập.
- [ ] Đã thử một test thất bại có chủ đích để xác nhận đường thu thập bằng chứng.
- [ ] Dung lượng log và thời gian điều tra được đo lại sau khi thay đổi.

## Kết luận

Giảm nhiễu log cần bắt đầu từ việc xác định thông tin nào giúp vận hành và điều tra, sau đó tách console summary khỏi bằng chứng chi tiết. Capture theo test, log có cấu trúc, định danh run/test/worker, gộp sự kiện lặp và lưu artifact khi thất bại giúp log ngắn gọn mà vẫn truy vết được. Cần kiểm tra failure path, giữ riêng từng retry attempt, bảo vệ dữ liệu nhạy cảm và đo hiệu quả sau thay đổi. Khi làm đúng, nhóm có thể đọc pipeline nhanh hơn mà vẫn tái hiện và phân tích được test thất bại.
