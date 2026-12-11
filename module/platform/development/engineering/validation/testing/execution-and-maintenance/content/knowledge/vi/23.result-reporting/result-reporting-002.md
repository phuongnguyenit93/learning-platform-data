# Phân biệt số test case, lượt thực thi và trường hợp có tham số

Một báo cáo kiểm thử có thể ghi “1.000 test”, nhưng con số đó chưa cho biết có bao nhiêu kịch bản đã được thiết kế, bao nhiêu biến thể dữ liệu đã chạy, bao nhiêu lần thực thi thực sự diễn ra hay có bao nhiêu lần retry. Nếu các khái niệm này bị gộp lại, nhóm dễ tính sai tỷ lệ pass, đánh giá sai phạm vi kiểm thử và không giải thích được vì sao số liệu giữa CI, test runner và dashboard khác nhau.

Khi tổ chức và vận hành test suite, cần phân biệt rõ **test case definition**, **parameterized test instance**, **execution** và **attempt**. Các khái niệm có quan hệ với nhau nhưng không có cùng đơn vị đếm. Báo cáo tốt nên công bố từng loại số lượng cùng quy tắc tổng hợp, để người đọc hiểu chính xác mẫu số của mọi tỷ lệ.

## 1. Bốn khái niệm cần tách biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Test case definition (định nghĩa test case) | Kịch bản kiểm thử được thiết kế, gồm mục tiêu, tiền điều kiện, thao tác và kết quả mong đợi | “Người dùng không có quyền không thể sửa địa chỉ” |
| Parameterized test instance (trường hợp tham số) | Một biến thể cụ thể được sinh ra từ định nghĩa test khi thay bộ tham số đầu vào | Cùng kịch bản trên chạy với vai trò viewer, guest và anonymous |
| Execution (lượt thực thi logic) | Một lần một test instance được lập lịch và thực hiện trong một ngữ cảnh cụ thể như run, môi trường hoặc commit | Trường hợp viewer được chạy trên staging trong pipeline 8421 |
| Attempt (lần thử) | Một lần runner thực sự chạy execution; retry hoặc rerun có thể tạo thêm attempt | Lần đầu timeout, lần retry chạy lại và pass |

Một test suite run là phiên chạy của một tập test đã chọn trong một pipeline hoặc một yêu cầu kiểm thử. Suite run có thể được chia thành nhiều job/shard, nhưng việc chia shard tự nó không làm tăng số test case definition. Một execution có thể có nhiều attempt nếu hệ thống retry; các attempt cần được liên kết với cùng execution để không đếm thành nhiều test instance độc lập.

## 2. Test case definition: đơn vị thiết kế và quản lý phạm vi

Test case definition mô tả điều cần xác minh, độc lập với dữ liệu cụ thể của từng lần chạy. Một định nghĩa tốt có ID ổn định, mục tiêu, tiền điều kiện, dữ liệu đầu vào ở mức khái quát, các bước và kết quả mong đợi.

Ví dụ định nghĩa:

```text
ID: AUTH-014
Tên: Người dùng không có quyền không thể sửa địa chỉ
Tiền điều kiện: Có một địa chỉ thuộc tenant thử nghiệm
Thao tác: Gửi yêu cầu cập nhật bằng danh tính không có quyền sửa
Kết quả mong đợi: Hệ thống từ chối và dữ liệu không thay đổi
```

Định nghĩa này vẫn là một test case dù được chạy với nhiều người dùng, nhiều loại địa chỉ hoặc trên nhiều môi trường. Khi báo cáo phạm vi thiết kế, đếm ID definition duy nhất trong phiên bản test suite đã chọn. Không đếm số dòng dữ liệu tham số hoặc số lần retry thành số test case được thiết kế.

ID nên ổn định qua các lần đổi tên hiển thị hoặc sắp xếp lại file. Nếu chỉ dùng tên test làm ID, đổi tên hàm có thể làm dashboard hiểu nhầm rằng một test cũ bị xóa và một test mới được thêm. Có thể giữ một test ID tường minh trong annotation, marker hoặc metadata của framework.

## 3. Parameterized test: một định nghĩa, nhiều biến thể

Parameterized test cho phép chạy cùng một kịch bản với nhiều bộ dữ liệu. Mục tiêu là giảm mã lặp và kiểm tra nhiều điều kiện đầu vào theo cùng một quy tắc. Mỗi bộ tham số được mở rộng thành một instance có thể được runner thu thập và báo cáo riêng.

Ví dụ với pytest:

```python
import pytest

@pytest.mark.parametrize(
    "role, expected_status",
    [
        pytest.param("viewer", 403, id="viewer-denied"),
        pytest.param("guest", 403, id="guest-denied"),
        pytest.param("anonymous", 401, id="anonymous-unauthorized"),
    ],
)
def test_user_without_edit_permission_cannot_update_address(
    client, role, expected_status
):
    response = client.as_role(role).put(
        "/test-data/address-1",
        json={"label": "Home updated"},
    )
    assert response.status_code == expected_status
```

Ở cấp thiết kế, đây là **1 test case definition**. Sau khi pytest mở rộng ba bộ tham số, runner có **3 parameterized instances**. Nếu mỗi instance được chạy một lần trên staging, sẽ có 3 executions ban đầu. Các tên `id` như `viewer-denied` giúp nhận diện biến thể trong log và report.

Không phải framework nào cũng dùng cùng cách biểu diễn parameterized test. Một số runner tạo một test result riêng cho từng bộ tham số; một số công cụ báo một test cha cùng các kết quả con. Vì vậy, cần thống nhất quy ước đếm ở tầng dữ liệu báo cáo thay vì giả định cấu trúc XML hoặc tên hiển thị của mọi framework giống nhau.

### Chọn tham số có ý nghĩa

Một bộ tham số nên đại diện cho một điều kiện khác biệt cần kiểm tra, chẳng hạn:

- Vai trò hoặc nhóm quyền.
- Loại dữ liệu hợp lệ, không hợp lệ hoặc biên.
- Locale, múi giờ hoặc định dạng ngày.
- Phiên bản API hoặc loại client được hỗ trợ.
- Trạng thái nghiệp vụ và chuyển trạng thái.

Tránh tạo hàng nghìn bộ tham số trùng lặp mà không tăng độ bao phủ có ý nghĩa. Nếu có nhiều chiều tham số, tích Descartes có thể làm số instance tăng rất nhanh. Ví dụ 4 vai trò × 5 loại dữ liệu × 3 locale tạo ra 60 instances cho một definition. Hãy xác định tổ hợp nào thực sự cần kiểm tra, dùng phân lớp hoặc pairwise testing khi phù hợp, và ghi rõ tổ hợp bị loại khỏi phạm vi.

Không đưa mật khẩu, token, email thật hoặc dữ liệu cá nhân vào parameter ID vì các ID thường xuất hiện trong log, URL report và tên artifact. Dùng nhãn ổn định, không nhạy cảm như `viewer`, `invalid-date` hoặc `locale-vi`.

## 4. Execution và attempt: phân biệt lần chạy với lần thử lại

Execution là lần một parameterized instance được đưa vào một ngữ cảnh kiểm thử xác định. Ngữ cảnh đó thường gồm test run, commit hoặc artifact, môi trường, cấu hình và runner. Cùng một instance chạy trên staging và production là hai executions khác nhau nếu hai môi trường thuộc hai mục tiêu kiểm tra riêng.

Attempt là lần runner thử thực hiện execution đó. Retry tự động sau timeout, rerun một test thất bại hoặc chạy lại cùng job có thể tạo attempt mới. Để thống kê không bị sai, lưu quan hệ cha-con:

```text
Test case definition: AUTH-014
  Parameter instance: AUTH-014[viewer-denied]
    Execution: run-8421 / staging / AUTH-014[viewer-denied]
      Attempt 1: failed (timeout)
      Attempt 2: passed
```

Trong ví dụ, có 1 definition, 1 parameter instance, 1 execution và 2 attempts. Kết quả cuối cùng của execution có thể được quy định là `passed_after_retry`, nhưng lịch sử attempt đầu tiên vẫn phải được giữ để nhận diện flaky test hoặc vấn đề môi trường.

### Retry và rerun khác nhau ở đâu?

Retry thường do runner hoặc chính sách CI tự động chạy lại sau một lỗi được phân loại. Rerun có thể do người vận hành chủ động chạy lại test, job hoặc toàn suite. Về mặt báo cáo, cả hai đều có thể tạo thêm lần thử, nhưng cần ghi lý do và người/điều kiện khởi tạo.

Tổ chức có thể chọn một trong hai mô hình dữ liệu cho rerun thủ công:

- Nếu rerun là phần tiếp tục điều tra cùng một execution trong cùng điều kiện, liên kết nó như attempt tiếp theo và ghi rõ `trigger=manual-rerun`.
- Nếu rerun là một chiến dịch hoặc test run mới, tạo execution/run ID mới và liên kết tới lần trước bằng `rerun_of`.

Điều quan trọng là quy tắc phải nhất quán. Không cộng một rerun vào số parameter instances của chiến dịch gốc nếu dashboard đang đo số instance duy nhất; cũng không bỏ mất lần chạy đó nếu báo cáo đo tổng effort hoặc độ ổn định.

## 5. Ví dụ tính số lượng trong một chiến dịch

Giả sử có một definition `AUTH-014` với ba bộ tham số: viewer, guest và anonymous. Pipeline chạy cả ba instance trên hai môi trường staging và pre-production. Một execution bị timeout và được retry một lần.

| Đơn vị đếm | Cách tính | Kết quả |
| --- | --- | ---: |
| Test case definitions | Một ID thiết kế | 1 |
| Parameterized instances | Ba bộ tham số | 3 |
| Executions ban đầu | 3 instances × 2 môi trường | 6 |
| Attempts | 6 lần đầu + 1 retry | 7 |

Nếu báo cáo ghi “7 test cases”, người đọc có thể hiểu nhầm phạm vi thiết kế có bảy kịch bản. Nếu ghi “3 executions”, số liệu lại bỏ qua việc chạy trên hai môi trường. Cách trình bày rõ ràng là báo riêng 1 definition, 3 parameter instances, 6 executions và 7 attempts.

Với chiến dịch có nhiều test, nên bổ sung các số lượng theo trạng thái cuối của execution: passed, failed, skipped, blocked, cancelled và not run. Đồng thời báo số attempt đã retry và số execution có kết quả thay đổi sau retry. Không tính attempt đầu thất bại và attempt sau thành công như hai executions độc lập khi cả hai thuộc cùng một execution.

## 6. Định danh để liên kết dữ liệu báo cáo

Một mô hình dữ liệu có thể dùng các khóa sau:

| Trường | Vai trò |
| --- | --- |
| `test_case_id` | Định danh definition ổn định |
| `parameter_instance_id` | Định danh một tổ hợp tham số đã mở rộng |
| `execution_id` | Định danh instance được chạy trong một ngữ cảnh cụ thể |
| `attempt_id` | Định danh một lần runner thực hiện execution |
| `test_run_id` | Định danh phiên chạy suite hoặc chiến dịch |
| `environment_id` | Môi trường hoặc cấu hình triển khai được kiểm tra |
| `shard_id` | Runner/shard nhận execution |
| `commit_sha` / `artifact_digest` | Phiên bản mã nguồn hoặc artifact được kiểm tra |

Ví dụ record attempt:

```json
{
  "test_case_id": "AUTH-014",
  "parameter_instance_id": "AUTH-014[viewer-denied]",
  "execution_id": "exec-8421-001",
  "attempt_id": "attempt-2",
  "test_run_id": "run-8421",
  "environment_id": "staging",
  "shard_id": "shard-01",
  "commit_sha": "a1b2c3d4e5f6",
  "attempt_number": 2,
  "trigger": "automatic-retry",
  "status": "passed"
}
```

Record này là dữ liệu minh họa. Parameter instance ID không nên chứa giá trị nhạy cảm hoặc dữ liệu đầu vào đầy đủ. Nếu cần điều tra bằng giá trị tham số, lưu bản dữ liệu test có kiểm soát và chỉ tham chiếu bằng ID hoặc phiên bản dataset.

## 7. Tổng hợp kết quả mà không đếm trùng

Khi kết hợp report từ nhiều shard, job hoặc môi trường, cần xác định khóa dùng để khử trùng lặp. Một nguyên tắc hữu ích:

- Đếm definition theo `test_case_id` duy nhất trong phiên bản suite.
- Đếm parameter instance theo `test_case_id + parameter_instance_id`.
- Đếm execution theo `execution_id` duy nhất trong chiến dịch.
- Đếm attempt theo `attempt_id` duy nhất.
- Đếm kết quả cuối bằng một trạng thái được tính từ các attempt theo chính sách đã công bố.

Không dùng tên test đơn lẻ làm khóa khử trùng nếu cùng một test chạy ở nhiều môi trường hoặc shard. Không dùng `test_case_id` để gộp các parameter instances vì như vậy sẽ mất thông tin biến thể. Khi report bị gửi lại do upload retry, deduplicate theo ID của record thay vì cộng số dòng nhận được.

### Trạng thái và mẫu số

Các trạng thái cần được phân biệt:

| Trạng thái | Ý nghĩa trong báo cáo |
| --- | --- |
| Passed | Execution hoàn tất và đạt điều kiện cuối cùng theo chính sách |
| Failed | Execution hoàn tất nhưng có assertion hoặc lỗi test chưa được giải quyết |
| Passed after retry | Attempt đầu không đạt, attempt sau đạt; cần giữ dấu hiệu retry |
| Skipped | Test instance được phát hiện/chọn nhưng bị bỏ qua theo điều kiện rõ ràng |
| Blocked | Không thể chạy vì dependency, môi trường hoặc điều kiện tiên quyết |
| Cancelled | Bị hủy trước khi có kết quả cuối cùng |
| Not run | Nằm trong phạm vi dự kiến nhưng không được thực thi |

Không nên gộp `skipped`, `blocked`, `cancelled` và `not run` vào `passed`. Cũng không nên đưa test chưa được phát hiện hoặc đã bị loại khỏi phạm vi vào mẫu số mà không ghi rõ quy tắc.

Ví dụ, tỷ lệ pass theo execution có thể được định nghĩa:

\[
Pass\ Rate = \frac{Passed\ executions}{Completed\ executions} \times 100\%
\]

Trong đó `Completed executions` là tổng execution có trạng thái cuối `passed`, `failed` hoặc `passed after retry`, tùy chính sách tổ chức. Nếu muốn tính theo attempt, phải đặt tên chỉ số là tỷ lệ pass theo attempt và dùng tổng attempt làm mẫu số. Hai chỉ số trả lời hai câu hỏi khác nhau, không thể thay thế nhau.

Nếu một execution thất bại ở attempt đầu nhưng thành công ở attempt sau, báo cáo có thể xếp kết quả cuối là `passed after retry`. Tỷ lệ pass cuối cùng vẫn có thể tính là pass theo execution, trong khi tỷ lệ retry và số execution flaky được báo riêng. Cách này giữ cả góc nhìn kết quả và độ ổn định.

## 8. Xử lý parameterized test trong CI và sharding

Khi runner mở rộng test tham số, cần quyết định sharding xảy ra ở cấp definition hay parameter instance. Nếu mỗi definition được gán nguyên một shard, một definition có nhiều bộ tham số có thể tạo tải lớn ở shard đó. Nếu mỗi parameter instance được phân phối riêng, tải có thể cân bằng hơn nhưng cần bảo đảm dữ liệu độc lập và report giữ được quan hệ về definition gốc.

Manifest phân phối nên ghi cả hai định danh. Ví dụ:

```json
{
  "test_run_id": "run-8421",
  "shard_id": "shard-01",
  "items": [
    {
      "test_case_id": "AUTH-014",
      "parameter_instance_id": "AUTH-014[viewer-denied]"
    },
    {
      "test_case_id": "AUTH-014",
      "parameter_instance_id": "AUTH-014[guest-denied]"
    }
  ]
}
```

Report tổng hợp cần gom kết quả theo đúng khóa. Nếu cùng parameter instance được chạy trên hai môi trường, phải có hai execution ID. Nếu một execution được retry trên shard khác, attempt mới vẫn trỏ về execution gốc và ghi shard/runner thực tế của attempt đó.

Với framework xuất JUnit XML, kiểm tra cách adapter biểu diễn test tham số và retry. Một số adapter dùng `classname`/`name` để tạo các testcase riêng; một số ghi thông tin retry bằng phần mở rộng. Không giả định thuộc tính `tests` trong mọi báo cáo đều tương ứng với số definition thiết kế. Nên chuẩn hóa report về mô hình ID nội bộ trước khi tính dashboard.

## 9. Thiết kế dashboard và báo cáo kết quả

Một báo cáo có ích nên tách số lượng theo tầng:

| Nhóm chỉ số | Nên hiển thị |
| --- | --- |
| Phạm vi thiết kế | Số test case definitions, phiên bản suite và số definition mới/thay đổi |
| Phạm vi sau mở rộng | Số parameter instances, số bộ dữ liệu và số instance theo nhóm |
| Thực thi | Số executions theo môi trường, commit, shard và loại test |
| Độ tin cậy | Số attempts, tỷ lệ retry, passed after retry, flaky executions và timeout |
| Kết quả cuối | Passed, failed, skipped, blocked, cancelled, not run |
| Thời gian | Thời lượng execution, tổng effort theo attempt và thời gian hoàn tất suite |

Khi báo cáo cho người quản lý, có thể hiển thị số definition và tỷ lệ bao phủ phạm vi ở phần tổng quan; phần vận hành nên hiển thị instances, executions, attempts và trạng thái chi tiết. Không dùng một con số “total tests” duy nhất nếu nó không có định nghĩa rõ.

Nên ghi chú cách tính ngay cạnh chỉ số hoặc trong tài liệu dashboard. Ví dụ: “Tỷ lệ pass theo execution, tính trên execution đã có kết quả cuối; retry được gộp vào execution gốc; skipped và blocked không nằm trong mẫu số.” Cách ghi này giúp so sánh số liệu giữa các phiên bản dashboard và các nhóm.

## 10. Quy trình kiểm tra tính nhất quán của báo cáo

Trước khi phát hành báo cáo, thực hiện các bước sau:

1. Xác nhận phiên bản test suite và danh sách definition trong phạm vi.
2. Xác nhận parameter instances đã được mở rộng; kiểm tra số bộ tham số và ID bị trùng.
3. Xác nhận mỗi execution có một ngữ cảnh rõ ràng: run, commit/artifact, môi trường và shard.
4. Xác nhận mỗi attempt liên kết tới đúng execution và có số thứ tự/lý do retry.
5. Tổng hợp trạng thái cuối của execution theo chính sách, không cộng attempt như execution mới.
6. Đối chiếu số liệu từ từng shard với report tổng hợp; kiểm tra report upload lặp hoặc thiếu.
7. Công bố định nghĩa mẫu số, cách xử lý skipped/blocked/not run và cách tính retry.

Một số dấu hiệu dữ liệu không nhất quán:

- Số executions nhỏ hơn số parameter instances dù tất cả đều được lên lịch trên một môi trường.
- Một parameter instance có nhiều execution ID trong cùng một run mà không có lý do rerun được ghi nhận.
- Attempt có tham chiếu tới execution không tồn tại.
- Tổng số trạng thái cuối không bằng tổng executions đã hoàn tất và chưa hoàn tất theo mô hình báo cáo.
- Report tổng hợp có số test lớn hơn tổng các shard do cùng một artifact được upload hoặc nhập nhiều lần.

Các sai khác có thể xuất phát từ filter, test discovery, retry, shard failure hoặc adapter report. Hãy giữ dữ liệu nguồn và log tổng hợp để xác định nguyên nhân trước khi sửa số liệu bằng tay.

## 11. Tiêu chí hoàn thành

Báo cáo phân biệt đúng các đơn vị đếm khi:

- Mỗi test case definition có ID ổn định và được đếm riêng với parameter instances.
- Mỗi tổ hợp tham số có ID nhận diện an toàn, không lộ dữ liệu nhạy cảm.
- Mỗi execution gắn với test run, commit/artifact, môi trường và shard phù hợp.
- Mỗi attempt có ID riêng, số thứ tự, trạng thái và lý do retry/rerun.
- Trạng thái cuối của execution được tính theo chính sách công bố và vẫn giữ lịch sử attempt.
- Các report từ shard/job được hợp nhất mà không đếm trùng hoặc bỏ sót.
- Dashboard nêu rõ đơn vị đếm, mẫu số và cách xử lý skipped, blocked, cancelled, not run.

Hãy thử lấy một test parameterized có ít nhất ba bộ dữ liệu, chạy trên hai môi trường và cố ý mô phỏng một retry trong môi trường test. Đối chiếu số definition, parameter instances, executions và attempts trong report thô lẫn dashboard. Khi các con số khớp với mô hình đã định nghĩa và có thể truy ngược tới từng record, nhóm có thể sử dụng báo cáo để đánh giá phạm vi, chất lượng và độ ổn định của test suite một cách nhất quán.
