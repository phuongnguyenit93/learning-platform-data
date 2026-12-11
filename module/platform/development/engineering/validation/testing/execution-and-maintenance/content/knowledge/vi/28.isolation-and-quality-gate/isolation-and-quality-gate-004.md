# Giữ test bị cách ly tiếp tục được chạy và theo dõi

Khi một test thất thường hoặc đang có defect làm cản trở pipeline, nhóm có thể tạm đưa test đó ra khỏi quality gate bắt buộc để các thay đổi khác vẫn được kiểm tra. Tuy nhiên, nếu test bị cách ly cũng bị bỏ khỏi lịch chạy, nhóm sẽ mất tín hiệu về việc lỗi còn tồn tại, có tái diễn hay đã được sửa. Cách ly chỉ hữu ích khi test **vẫn tiếp tục được thực thi, kết quả vẫn được ghi nhận và có người chịu trách nhiệm đưa nó trở lại gate chính**.

Trong vận hành kiểm thử, quarantine là một trạng thái quản lý có chủ đích. Nó tách ảnh hưởng của một test đang không đáng tin cậy khỏi quyết định chặn build, đồng thời duy trì quan sát để xử lý defect. Bài học này trình bày cách thiết kế lịch chạy riêng, giữ bằng chứng, theo dõi chỉ số, đặt thời hạn và đưa test trở lại quality gate một cách có kiểm soát.

## 1. Quarantine có nghĩa là gì?

Một test được quarantine vẫn thuộc inventory của test suite và vẫn được chọn chạy theo lịch đã định. Kết quả của nó được lưu riêng và hiển thị rõ ràng, nhưng failure của test không trực tiếp làm thất bại gate chính trong thời gian quarantine có hiệu lực.

Phân biệt các trạng thái:

| Cách xử lý | Test có được chạy? | Kết quả có được theo dõi? | Ảnh hưởng tới gate chính |
| --- | --- | --- | --- |
| Quarantine | Có, trong lane hoặc lịch chạy được chỉ định | Có, bắt buộc | Thường không chặn gate chính; vẫn tạo cảnh báo/defect |
| Skip | Không chạy trong lần đó | Chỉ có trạng thái skipped | Không chặn gate; không tạo bằng chứng mới về hành vi |
| Exclude khỏi selection | Không được chọn vào suite | Có thể không xuất hiện trong report | Không chặn gate và dễ bị quên |
| Expected failure (xfail) | Có | Có, được phân loại theo quy tắc framework | Phụ thuộc chính sách xử lý xfail/xpass |
| Disable/remove | Không chạy và có thể mất khỏi inventory | Không có kết quả mới | Không chặn gate; rủi ro bị mất kiểm soát cao |

Quarantine không đồng nghĩa với việc tuyên bố test đã pass hoặc lỗi đã được chấp nhận vĩnh viễn. Trạng thái phải thể hiện rằng test còn rủi ro, vẫn đang được quan sát và cần xử lý.

### Khi nào nên quarantine?

Quarantine có thể phù hợp khi:

- Test đã được xác nhận là flaky và failure không phản ánh ổn định chất lượng thay đổi đang kiểm tra.
- Một defect đã biết khiến test thất bại, ticket đã được tạo và có kế hoạch sửa.
- Một dependency hoặc môi trường tạm thời không ổn định khiến kết quả test không thể dùng làm gate đáng tin cậy.
- Test đang được sửa chữa và cần tiếp tục thu thập dữ liệu để xác định điều kiện gây lỗi.

Không quarantine chỉ vì test đỏ khó điều tra hoặc làm chậm việc merge. Nếu test bảo vệ một luồng quan trọng như xác thực, thanh toán, quyền truy cập, tính toàn vẹn dữ liệu hoặc an toàn vận hành, việc bỏ failure khỏi gate cần có đánh giá rủi ro và biện pháp kiểm soát thay thế. Có thể giữ một tập kiểm tra tương đương ở gate chính, giới hạn phạm vi thay đổi hoặc yêu cầu phê duyệt release cho đến khi test được khôi phục.

## 2. Giới hạn phạm vi cách ly

Quarantine nên áp dụng cho phạm vi nhỏ nhất đủ xử lý vấn đề. Một test chỉ lỗi trên một browser có thể được cách ly trong browser đó; không nên tự động cách ly mọi test của toàn bộ suite. Một lỗi chỉ xảy ra trên một nhánh thử nghiệm có thể cần chính sách khác với nhánh release.

Khi quyết định phạm vi, xác định:

- Test ID hoặc danh sách test ID chính xác.
- Branch, môi trường, browser, runner hoặc cấu hình áp dụng.
- Lý do cách ly và bằng chứng của các lần thất bại.
- Tầng kiểm thử và mức độ quan trọng của hành vi được bảo vệ.
- Lane thay thế sẽ chạy test và tần suất thực thi.
- Gate nào được miễn failure và gate nào vẫn bắt buộc.

Tránh marker quá rộng như quarantine cả thư mục hoặc package khi chỉ một test có vấn đề. Nếu phải cách ly một nhóm, ghi rõ quan hệ kỹ thuật giữa các test và kiểm tra inventory để chắc chắn không loại nhầm test ổn định.

## 3. Hồ sơ quarantine cần có thời hạn và người chịu trách nhiệm

Mỗi mục quarantine cần một record có thể kiểm toán. Tối thiểu nên lưu:

| Trường | Nội dung |
| --- | --- |
| Test ID | Định danh ổn định của test hoặc nhóm test |
| Reason | Flaky, product defect, environment issue hoặc lý do đã xác minh |
| Evidence | Run ID, log/report, failure signature và liên kết defect |
| Owner | Người hoặc nhóm chịu trách nhiệm sửa và theo dõi |
| Created at | Thời điểm bắt đầu quarantine |
| Expires at | Ngày hết hạn hoặc ngày bắt buộc review |
| Scope | Branch, environment, runner, browser và loại pipeline áp dụng |
| Execution policy | Lịch chạy, trigger, lane và số lần thực thi dự kiến |
| Gate policy | Cách xử lý failure trong thời gian quarantine |
| Exit criteria | Điều kiện để kết thúc quarantine |
| Risk/mitigation | Rủi ro bị giảm bởi cách ly và kiểm soát thay thế |

Ví dụ metadata minh họa:

~~~yaml
quarantine:
  test_id: "CHECKOUT-042"
  reason: "flaky-timeout"
  issue: "QA-1842"
  owner: "checkout-test-team"
  created_at: "2026-12-11"
  expires_at: "2026-12-25"
  scope:
    branches: ["main", "release/*"]
    environments: ["staging"]
  execution:
    on_pull_request: true
    scheduled: "nightly"
    capture_evidence: true
  gate:
    blocking: false
    report_failure: true
  exit_criteria:
    - "root_cause_fixed"
    - "stable_runs_verified"
    - "owner_approval"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của một framework cụ thể. Dùng định dạng và trường mà hệ thống quản lý test của tổ chức hỗ trợ. Không lưu token, mật khẩu hoặc dữ liệu nhạy cảm trong record.

Không tạo quarantine vô thời hạn. Nếu đến ngày hết hạn mà chưa sửa xong, owner phải review lại bằng chứng, rủi ro và lịch hoàn tất; người có thẩm quyền cần gia hạn có lý do và ngày review mới. Mục quá hạn hoặc không có owner phải được đưa lên dashboard như một vấn đề quản trị.

## 4. Thiết kế lane chạy riêng

Một mô hình phổ biến chia suite thành hai lane:

1. **Required lane:** chạy test đang đủ tin cậy và có failure chặn quality gate.
2. **Quarantine lane:** chạy test bị cách ly, lưu kết quả và bằng chứng; failure được báo cáo, tạo cảnh báo hoặc ticket nhưng không trực tiếp chặn gate chính theo chính sách đã duyệt.

~~~mermaid
flowchart TD
    A[Commit hoặc pull request] --> B[Chọn test theo inventory]
    B --> C[Required lane]
    B --> D[Quarantine lane]
    C --> E{Required tests đạt?}
    E -->|Không| F[Quality gate thất bại]
    E -->|Có| G[Gate chính đạt]
    D --> H[Chạy test quarantine]
    H --> I[Thu thập report và evidence]
    I --> J[Dashboard, cảnh báo và defect]
    G --> K[Quyết định CI theo gate chính]
    J --> L[Owner điều tra và sửa]
    L --> M[Đánh giá điều kiện đưa lại gate]
    M --> C
~~~

Lane quarantine cần có lịch chạy đủ gần với thay đổi đang được kiểm tra. Một số lựa chọn:

- Chạy trên mỗi pull request đối với test liên quan tới module hoặc file bị thay đổi.
- Chạy toàn bộ quarantine suite theo lịch hằng ngày hoặc nhiều lần mỗi ngày tùy mức rủi ro.
- Chạy sau khi deploy lên staging để quan sát tương tác với artifact mới.
- Chạy lặp có giới hạn trên runner hoặc cấu hình đối chứng khi cần đo tính ổn định.

Không để test chỉ chạy mỗi khi owner nhớ tới. Lịch phải được tự động hóa, có người nhận cảnh báo khi job không chạy hoặc report bị thiếu.

## 5. Giữ kết quả quarantine tách biệt nhưng có thể truy vết

Report của quarantine lane cần giữ đầy đủ dữ liệu như một lần chạy bình thường:

- Test ID, test run ID, execution ID, attempt ID và shard ID.
- Commit SHA hoặc artifact digest, branch và pipeline run.
- Runner image, runtime, browser, môi trường và cấu hình.
- Dataset revision, seed và concurrency nếu có ảnh hưởng.
- Trạng thái từng attempt, thời lượng, retry và failure signature.
- Screenshot, log, trace hoặc report cần thiết đã được làm sạch dữ liệu.
- Quarantine record ID, issue và owner liên quan.

Tổng hợp report phải phân biệt ít nhất các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Passed in quarantine | Test đã chạy và đạt trong lần quan sát |
| Failed in quarantine | Test đã chạy và thất bại; cần phân loại và điều tra |
| Passed after retry | Attempt đầu thất bại nhưng attempt sau đạt |
| Infra error | Runner hoặc môi trường không tạo được kết quả có thể đánh giá |
| Not executed | Lane không chạy hoặc test không được chọn |
| Expired quarantine | Mục quarantine đã tới hạn review nhưng chưa có quyết định |

Một lần pass trong quarantine không tự động chứng minh test đã ổn định. Một lần fail cũng không nhất thiết là lỗi mới; cần so sánh failure signature và điều kiện với defect đã biết. Tuy nhiên, mọi lần fail phải còn nhìn thấy được trong report và dashboard.

## 6. Ví dụ tích hợp với pytest và CI

Có thể dùng marker để phân biệt test trong required lane và quarantine lane. Ví dụ khai báo marker trong cấu hình pytest:

~~~ini
[pytest]
markers =
    quarantined: test continues to run in a non-blocking monitoring lane
~~~

Gắn marker và tham chiếu ticket ngay trong test:

~~~python
import pytest

@pytest.mark.quarantined
@pytest.mark.issue("QA-1842")
def test_checkout_confirmation_after_payment():
    # Test vẫn thực hiện đầy đủ các bước và assertion.
    ...
~~~

Marker issue trong ví dụ cần được đăng ký hoặc thay bằng metadata mà dự án đang dùng. Không xóa assertion để test tự pass; mục tiêu là quan sát kết quả thật trong lane riêng.

Required lane có thể chọn tất cả test không mang marker:

~~~bash
pytest -m "not quarantined" --junitxml=reports/required.xml
~~~

Quarantine lane chọn các test có marker:

~~~bash
pytest -m quarantined --junitxml=reports/quarantine.xml
~~~

Ví dụ workflow GitHub Actions rút gọn:

~~~yaml
jobs:
  required-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run required tests
        run: pytest -m "not quarantined" --junitxml=reports/required.xml
      - name: Upload required report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: required-test-report
          path: reports/required.xml

  quarantine-monitor:
    needs: required-tests
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run quarantined tests
        id: quarantine
        continue-on-error: true
        run: pytest -m quarantined --junitxml=reports/quarantine.xml
      - name: Record quarantine result
        if: always()
        env:
          QUARANTINE_OUTCOME: ${{ steps.quarantine.outcome }}
        run: echo "Quarantine test step: $QUARANTINE_OUTCOME" >> "$GITHUB_STEP_SUMMARY"
      - name: Upload quarantine report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: quarantine-report
          path: reports/quarantine.xml
~~~

Đây là ví dụ cấu trúc. Dự án cần tạo thư mục report trước khi chạy và xác nhận runner có hành vi phù hợp với phiên bản pytest/Actions đang dùng. Step chạy quarantine được đánh dấu **continue-on-error** để failure của nó không dừng job; trường outcome và JUnit report vẫn phải được lưu để dashboard nhận biết test đã fail. **if: always()** cho phép lane chạy sau khi required job thất bại, nhưng pipeline cần kiểm soát thời gian và tài nguyên để tránh chạy vô hạn khi job trước bị hủy toàn bộ workflow.

Điểm quan trọng là trạng thái thành công của workflow không được diễn giải thành “mọi test đều pass”. Required gate và quarantine monitoring phải hiển thị riêng. Nếu report quarantine không được tạo hoặc upload thất bại, ghi trạng thái thiếu bằng chứng; không xem đó là một lần chạy thành công.

## 7. Đảm bảo quarantine lane thực sự tiếp tục chạy

Một chính sách chỉ có giá trị khi được thực thi đều đặn. Cần kiểm tra các tình huống khiến test bị bỏ quên:

- Bộ lọc test có vô tình loại test quarantine khỏi mọi job không?
- Workflow có chạy khi required lane fail, timeout hoặc bị retry không?
- Lịch nightly có bị tắt khi nhánh không có commit mới không?
- Test có bị bỏ qua do marker, tag, path filter hoặc điều kiện môi trường không?
- Runner có đủ tài nguyên để chạy quarantine suite không?
- Job có timeout trước khi tới test hoặc trước khi upload report không?
- Report có được gắn với đúng commit và quarantine record không?

Theo dõi **execution coverage** của quarantine lane:

Execution coverage = actual executions / planned executions × 100%.

Ví dụ, nếu một test cần chạy trên 20 pull request có thay đổi liên quan và 5 lượt nightly, tổng số executions dự kiến là 25. Nếu chỉ có 20 execution records hợp lệ, coverage là 80%. Cần tìm nguyên nhân của 5 lượt thiếu: workflow không trigger, test selection sai, runner lỗi hay report upload thất bại.

Không dùng số lượng test được khai báo trong marker làm bằng chứng rằng test đã được chạy. Chỉ một execution record có trạng thái và metadata hợp lệ mới chứng minh lần chạy đã diễn ra.

## 8. Dashboard và chỉ số cần theo dõi

Dashboard quarantine cần cho biết cả tình trạng test và sức khỏe của cơ chế theo dõi:

| Chỉ số | Cách hiểu | Câu hỏi vận hành |
| --- | --- | --- |
| Active quarantine count | Số test đang ở trạng thái quarantine | Có bao nhiêu test đang nằm ngoài gate chính? |
| Quarantine age | Thời gian từ lúc bắt đầu cách ly | Test nào đã bị cách ly quá lâu? |
| Execution coverage | Số executions thực tế so với kế hoạch | Test có tiếp tục được chạy đúng lịch không? |
| First-attempt failure rate | Tỷ lệ attempt đầu thất bại | Test có đang cải thiện hay xấu đi? |
| Retry rate | Tỷ lệ execution cần chạy lại | Kết quả có phụ thuộc retry không? |
| Final failure rate | Tỷ lệ execution vẫn fail sau retry | Có defect chưa được xử lý không? |
| Evidence completeness | Tỷ lệ lần fail có report/log/evidence cần thiết | Có đủ dữ liệu để điều tra không? |
| Expired/ownerless count | Số mục quá hạn hoặc thiếu owner | Có mục quarantine nào bị bỏ quên? |
| Time to resolution | Thời gian từ quarantine tới khi được khôi phục | Nhóm xử lý tồn đọng nhanh đến đâu? |

Hiển thị số đếm cùng tỷ lệ, khoảng thời gian, phạm vi và trạng thái. Một test chỉ chạy hai lần không nên được trình bày với tỷ lệ 0% như thể có độ tin cậy cao. Nếu có retry, báo cả first-attempt result và kết quả cuối.

Nên có danh sách hành động rõ ràng: test ID, owner, ticket, ngày bắt đầu, ngày hết hạn, lần chạy gần nhất, failure gần nhất, số ngày chưa chạy và điều kiện đưa lại gate. Dashboard không chỉ là biểu đồ; nó phải giúp xác định ai cần làm gì tiếp theo.

## 9. Xử lý kết quả trong thời gian cách ly

Mỗi lần quarantine lane chạy cần được xử lý theo kết quả:

**Khi test fail:**

- Lưu report, log và evidence như một test failure bình thường.
- So sánh failure signature với defect đã biết.
- Nếu là lỗi cũ, cập nhật ticket và xu hướng.
- Nếu có dấu hiệu lỗi mới hoặc phạm vi ảnh hưởng tăng, đánh giá lại rủi ro và gate policy.
- Nếu lỗi liên quan tới môi trường, tạo hành động cho owner môi trường thay vì chỉ gắn nhãn flaky.

**Khi test pass:**

- Ghi nhận attempt pass và điều kiện chạy.
- Không tự xóa quarantine chỉ sau một lần pass.
- Tiếp tục chạy theo lịch để tích lũy bằng chứng đủ đại diện.
- So sánh với baseline và kiểm tra test có còn bao phủ hành vi cần bảo vệ.

**Khi lane không chạy hoặc thiếu report:**

- Ghi trạng thái **not executed** hoặc **evidence missing**.
- Cảnh báo owner của lane và owner test.
- Khôi phục lịch chạy hoặc sửa cơ chế upload.
- Không cập nhật số liệu như thể test đã pass.

Nếu quarantine test phát hiện một defect nghiêm trọng mới, chính sách non-blocking không nên ngăn việc báo động. Có thể nâng severity, yêu cầu đánh giá release hoặc tạm dừng triển khai theo quy trình incident/risk của tổ chức. Quarantine chỉ thay đổi cách tính gate cho test đó, không làm giảm mức độ nghiêm trọng của bằng chứng.

## 10. Thời hạn, review và xử lý quarantine quá hạn

Mỗi mục quarantine cần ngày hết hạn hoặc mốc review bắt buộc. Trước khi tới hạn, owner cần:

1. Xem lịch sử executions và failure signatures.
2. Kiểm tra ticket, tiến độ sửa và các dependency đang chặn.
3. Đánh giá rủi ro nếu tiếp tục để test ngoài gate.
4. Xác nhận lịch chạy và evidence vẫn hoạt động.
5. Chọn khôi phục, gia hạn có lý do hoặc thay thế test.

Không tự động gia hạn chỉ vì test vẫn đang fail. Gia hạn cần owner, lý do, rủi ro còn lại, biện pháp bù trừ và ngày review mới. Các mục quá hạn cần được hiển thị nổi bật trong báo cáo vận hành và escalation theo quy định của nhóm.

Một trạng thái vòng đời đơn giản:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Proposed | Đang đề nghị quarantine, chưa có hiệu lực |
| Active | Được phê duyệt, đang chạy trong lane theo dõi |
| Review due | Đến hạn xem xét |
| Overdue | Quá hạn nhưng chưa có quyết định |
| Ready to restore | Đã đáp ứng điều kiện kỹ thuật, chờ xác nhận |
| Restored | Đã trở lại required gate |
| Replaced/retired | Được thay thế hoặc loại bỏ có quyết định và bằng chứng |

Không xóa lịch sử khi trạng thái thay đổi. Giữ ngày bắt đầu, ngày kết thúc, lý do, người phê duyệt và liên kết tới kết quả xác minh.

## 11. Điều kiện đưa test trở lại quality gate

Quyết định khôi phục cần dựa trên nguyên nhân và mức rủi ro, không chỉ dựa vào số lần pass gần nhất. Các điều kiện thường gồm:

- Nguyên nhân đã được xác định và sửa, hoặc rủi ro đã được xử lý theo phương án được phê duyệt.
- Regression test xác nhận defect cũ không còn xuất hiện.
- Test chạy ổn định qua tập điều kiện đại diện: runner, browser, môi trường, concurrency và dữ liệu có liên quan.
- First-attempt failure và retry rate nằm trong ngưỡng chấp nhận theo chính sách của suite.
- Evidence và report được thu thập đầy đủ.
- Owner và người có thẩm quyền xác nhận phạm vi, ngày khôi phục và gate policy.

Không có một số lần pass cố định phù hợp cho mọi test. Một test quan trọng, từng lỗi hiếm hoặc phụ thuộc nhiều môi trường cần bằng chứng rộng hơn test ít rủi ro. Có thể đặt tiêu chí như số executions tối thiểu, số chu kỳ CI, các runner phải bao phủ và giới hạn trên của khoảng tin cậy; các giá trị phải dựa trên rủi ro và baseline.

Một quy trình khôi phục có thể gồm hai bước:

1. **Canary restore:** chạy test trong một nhánh hoặc pipeline giới hạn với gate bắt đầu được bật cho phạm vi nhỏ, trong khi vẫn theo dõi report.
2. **Full restore:** sau khi canary đạt tiêu chí, đưa test về required lane cho toàn bộ phạm vi và xóa marker quarantine theo quy trình review.

Sau khi khôi phục, tiếp tục theo dõi trong một khoảng thời gian để xác nhận không có regression mới. Nếu test lại flaky, mở lại điều tra và ghi lịch sử quarantine mới hoặc cập nhật record hiện tại theo chính sách audit; không xóa lịch sử cũ.

## 12. Quản lý rủi ro khi test nằm ngoài gate chính

Khi quarantine, tổ chức đang chấp nhận một khoảng giảm bảo vệ ở một phần phạm vi kiểm thử. Cần ghi nhận:

- Hành vi hoặc rủi ro mà test vốn bảo vệ.
- Tác động nếu defect tương ứng lọt qua trong thời gian cách ly.
- Các kiểm tra thay thế đang còn hiệu lực.
- Release hoặc thay đổi nào cần review thủ công.
- Người phê duyệt và thời hạn chấp nhận rủi ro.

Với test bảo vệ hành vi quan trọng, không nên để toàn bộ lớp kiểm soát biến mất. Có thể duy trì test contract tương đương, smoke test nhỏ hơn, kiểm tra thủ công có ghi bằng chứng hoặc một gate khác trong cùng luồng release. Biện pháp thay thế phải thực sự kiểm tra hành vi liên quan; một health check chỉ xác nhận service đang sống không thay thế được test kiểm tra tính đúng đắn của thanh toán hoặc phân quyền.

Nếu không có biện pháp thay thế hợp lý, quyết định quarantine có thể cần giới hạn release hoặc yêu cầu phê duyệt rủi ro rõ ràng. Không nên mặc định mọi test flaky đều có thể bỏ khỏi gate mà không đánh giá tác động.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Quarantine đồng nghĩa với skip | Mất dữ liệu mới, không biết test đã ổn định chưa | Chạy trong lane riêng với lịch rõ ràng |
| Không có owner hoặc expiry | Test bị cách ly vô thời hạn | Bắt buộc owner và ngày review |
| Chỉ báo trạng thái CI xanh | Failure của quarantine bị che khuất | Hiển thị required gate và quarantine health riêng |
| Retry đến khi pass rồi bỏ kết quả đầu | Che dấu flaky behavior | Lưu từng attempt và first-attempt failure rate |
| Report thiếu vẫn coi là pass | Mất khả năng giám sát | Đánh dấu evidence missing và cảnh báo |
| Cách ly cả package vì một test | Giảm phạm vi kiểm thử quá mức | Giới hạn theo test ID và điều kiện gây lỗi |
| Tự khôi phục sau một lần pass | Đưa test chưa ổn định trở lại gate | Dùng tiêu chí theo rủi ro và bằng chứng nhiều lần chạy |
| Quarantine test quan trọng mà không có bù trừ | Tạo khoảng trống bảo vệ release | Đánh giá rủi ro và duy trì kiểm soát thay thế |

## 14. Tiêu chí hoàn thành

Quy trình quarantine có thể xem là vận hành được khi:

- Test vẫn thuộc inventory và được chạy tự động theo lịch hoặc trigger đã định.
- Failure của test được tách khỏi gate chính theo chính sách rõ, nhưng vẫn xuất hiện trong report và dashboard.
- Mỗi mục có test ID, lý do, evidence, owner, issue, scope, ngày bắt đầu, expiry và exit criteria.
- Required lane và quarantine lane có kết quả riêng, đồng thời liên kết về cùng commit/artifact và test run.
- Có giám sát execution coverage, failure rate, retry, evidence completeness, tuổi quarantine và mục quá hạn.
- Job không chạy, test không được chọn hoặc report upload thất bại được báo như thiếu quan sát, không phải pass.
- Rủi ro của việc đưa test ra khỏi gate được đánh giá và có kiểm soát thay thế khi cần.
- Việc khôi phục test dựa trên nguyên nhân, bằng chứng ổn định, phê duyệt và theo dõi sau khôi phục.

Hãy chọn một test đang bị quarantine và lần theo toàn bộ vòng đời: xác nhận record và owner, kiểm tra test có chạy trong lane riêng, xem report của từng attempt, kiểm tra cảnh báo và ngày hết hạn, rồi xác định điều kiện đưa test trở lại gate. Nếu không tìm được execution gần nhất hoặc không có người chịu trách nhiệm, cơ chế quarantine chưa hoàn chỉnh. Mục tiêu là giữ được tín hiệu chất lượng trong suốt thời gian cách ly và khôi phục đầy đủ vai trò bảo vệ của test khi nguyên nhân đã được xử lý.
