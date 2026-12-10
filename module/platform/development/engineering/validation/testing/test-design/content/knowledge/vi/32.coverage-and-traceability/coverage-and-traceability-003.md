# Ma trận truy vết và cách phát hiện yêu cầu chưa có test

## Mục tiêu học tập

Sau bài học, bạn có thể xây dựng ma trận truy vết giữa yêu cầu, tiêu chí chấp nhận và test case; đọc ma trận theo cả hai chiều để tìm yêu cầu chưa có test và test không có nguồn gốc rõ ràng; phân biệt liên kết thiết kế với bằng chứng thực thi; tính và diễn giải các chỉ số bao phủ; ưu tiên khoảng trống theo rủi ro; và duy trì truy vết khi yêu cầu, test hoặc phiên bản phát hành thay đổi.

## 1. Vì sao cần ma trận truy vết

Một bộ test có thể chạy xanh nhưng vẫn bỏ sót quy tắc nghiệp vụ quan trọng. Ngược lại, một danh sách yêu cầu có thể đầy đủ nhưng không có bằng chứng cho thấy từng yêu cầu đã được kiểm tra. Ma trận truy vết giúp kết nối hai phía:

- Yêu cầu nào được kiểm tra bởi test case nào?
- Tiêu chí chấp nhận nào vẫn chưa có test?
- Test case nào không liên kết với yêu cầu hoặc rủi ro nào?
- Test đã được thiết kế, sẵn sàng chạy hay đã thực thi?
- Kết quả nào chứng minh yêu cầu trong baseline hiện tại?
- Khi yêu cầu thay đổi, những test nào cần xem xét hoặc chạy lại?

Trong kiểm thử thiết kế, mục tiêu không phải tạo thật nhiều đường liên kết. Mỗi liên kết cần có ý nghĩa: test case phải kiểm tra trực tiếp một kết quả, điều kiện hoặc quy tắc được mô tả trong yêu cầu.

Ma trận truy vết hỗ trợ:
- Phát hiện yêu cầu bị bỏ quên trước khi phát hành.
- Đánh giá độ bao phủ theo phạm vi và mức rủi ro.
- Phân tích tác động khi yêu cầu thay đổi.
- Chọn regression test phù hợp.
- Giải thích bằng chứng kiểm thử cho review, audit và nghiệm thu.
- Nhận diện test dư thừa, test lỗi thời hoặc test không rõ mục đích.

Ma trận chỉ phản ánh chất lượng của mô hình truy vết và bằng chứng được ghi nhận. Một yêu cầu có liên kết test vẫn có thể chưa được kiểm tra đầy đủ nếu test sai, assertion yếu hoặc dữ liệu không đại diện cho quy tắc.

## 2. Các khái niệm cần phân biệt

### 2.1. Yêu cầu và tiêu chí chấp nhận

**Yêu cầu (requirement)** mô tả năng lực, ràng buộc hoặc thuộc tính mà hệ thống phải đáp ứng. Mỗi yêu cầu nên có mã định danh ổn định, nội dung rõ, nguồn, phiên bản, trạng thái phê duyệt và mức ưu tiên hoặc rủi ro.

**Tiêu chí chấp nhận (acceptance criterion, AC)** cụ thể hóa điều kiện để xác định yêu cầu đã được đáp ứng. Một yêu cầu có thể có nhiều tiêu chí chấp nhận.

Ví dụ:

- REQ-ORDER-02: Hệ thống tính tổng tiền đơn hàng chính xác.
  - AC-ORDER-02A: Tổng tiền hàng bằng tổng thành tiền của các dòng hàng.
  - AC-ORDER-02B: Phí giao hàng được cộng theo lựa chọn giao hàng.
  - AC-ORDER-02C: Mã giảm giá hợp lệ được trừ theo quy tắc và giới hạn đã công bố.

Nếu chỉ liên kết REQ-ORDER-02 với một test kiểm tra tổng tiền hàng, ma trận ở cấp yêu cầu có thể trông như đã được bao phủ. Nhưng hai tiêu chí phí giao hàng và giảm giá vẫn chưa được kiểm tra. Vì vậy, nên truy vết tới cấp tiêu chí chấp nhận khi yêu cầu có nhiều quy tắc độc lập.

### 2.2. Test case và test execution

**Test case** là thiết kế kiểm thử: tiền điều kiện, dữ liệu, bước thực hiện, kết quả mong đợi và liên kết yêu cầu. Test case có thể được thực thi thủ công hoặc tự động.

**Test execution** là một lần chạy test case trong một môi trường, build và baseline cụ thể. Execution ghi nhận thời điểm chạy, người hoặc pipeline thực thi, kết quả, log và bằng chứng liên quan.

Không đồng nhất hai trạng thái:
- Có test case nghĩa là đã có thiết kế kiểm thử.
- Có execution nghĩa là test đã được chạy.
- Execution PASS nghĩa là lần chạy đó đáp ứng assertion đã thiết kế.
- PASS không tự chứng minh test đủ mạnh để bao phủ toàn bộ ý nghĩa của yêu cầu.

### 2.3. Ma trận truy vết

Ma trận truy vết (Requirements Traceability Matrix, RTM) là bảng hoặc cấu trúc dữ liệu thể hiện quan hệ giữa các yêu cầu và các tạo tác kiểm thử.

Các cột thường có:
- Requirement ID và phiên bản.
- Acceptance Criterion ID.
- Mô tả ngắn.
- Test Case ID.
- Tầng kiểm thử.
- Loại kiểm thử hoặc kỹ thuật thiết kế.
- Mức rủi ro.
- Trạng thái test design.
- Kết quả thực thi theo baseline.
- Link tới test, báo cáo hoặc bằng chứng.

Ma trận có thể được lưu trong spreadsheet, test management tool, issue tracker hoặc cơ sở dữ liệu. Hình thức lưu trữ không quan trọng bằng việc ID ổn định, quan hệ rõ và dữ liệu được cập nhật.

## 3. Truy vết hai chiều

Truy vết phải đọc được từ yêu cầu tới test và từ test quay lại yêu cầu.

**Chiều đi: yêu cầu được bảo vệ bằng những test nào?**

~~~mermaid
flowchart LR
    R["Requirement"] --> A["Acceptance Criteria"]
    A --> T["Test Cases"]
    T --> E["Test Executions"]
    E --> B["Build, log và bằng chứng"]
~~~

- **Forward traceability:** từ requirement/AC đi tới test case, execution và kết quả. Dùng để tìm yêu cầu chưa có test hoặc chưa có bằng chứng chạy.
- **Backward traceability:** từ test case quay lại requirement, AC, rủi ro hoặc defect. Dùng để xác định test có mục đích gì, đánh giá tác động thay đổi và tìm test không còn cần thiết.

Một mô hình có thể có nhiều-nhiều:
- Một AC cần nhiều test case: test thành công, test lỗi, kiểm tra biên, quyền truy cập hoặc kiểm tra ở nhiều tầng.
- Một test case có thể kiểm tra nhiều AC liên quan, nhưng chỉ nên gom khi cùng một hành vi và kết quả có thể xác minh độc lập.
- Một requirement có thể được chia thành nhiều AC, mỗi AC có một tập test riêng.

Tránh một test case quá lớn kiểm tra nhiều quy tắc không liên quan. Khi test thất bại, người đọc cần xác định được tiêu chí nào không đạt.

## 4. Chuẩn hóa yêu cầu trước khi lập ma trận

Một ma trận tốt bắt đầu từ yêu cầu có thể kiểm thử. Trước khi tạo liên kết, hãy kiểm tra:

1. **Có định danh ổn định:** ví dụ REQ-ORDER-03, AC-ORDER-03B. Không dùng số dòng hoặc vị trí trong tài liệu làm ID.
2. **Có nội dung cụ thể:** tránh các câu như “hệ thống xử lý nhanh”, “giao diện thân thiện” nếu chưa có thước đo hoặc điều kiện.
3. **Có kết quả quan sát được:** mô tả đầu ra, trạng thái, giới hạn hoặc hành vi cần xác minh.
4. **Có phạm vi và điều kiện:** xác định vai trò, dữ liệu, trạng thái và ngoại lệ.
5. **Có tiêu chí chấp nhận:** chia yêu cầu lớn thành các quy tắc nhỏ có thể kiểm tra.
6. **Có trạng thái và phiên bản:** phân biệt draft, approved, changed, deprecated và baseline áp dụng.
7. **Có thể xác định testability:** nếu chưa thể kiểm thử, ghi rõ lý do, chủ sở hữu và việc cần làm để làm rõ.

Ví dụ yêu cầu “đơn hàng phải được tạo nhanh” chưa đủ để thiết kế test. Cần thống nhất:
- Đo từ thời điểm nào tới thời điểm nào?
- Phân vị hoặc ngưỡng nào được áp dụng?
- Mức tải và kích thước dữ liệu ra sao?
- Môi trường đo và số lần lặp là gì?

Sau khi các điều kiện được định nghĩa, có thể tạo AC có thể đo và liên kết với performance test.

## 5. Cấu trúc ma trận ở cấp yêu cầu và tiêu chí chấp nhận

Ví dụ một hệ thống đặt hàng có các yêu cầu:

| Requirement / AC | Quy tắc cần chứng minh | Test case liên kết | Trạng thái thiết kế | Kết quả baseline |
|---|---|---|---|---|
| AC-ORDER-01A | Khách hàng hợp lệ tạo được đơn hàng | TC-ORD-001, TC-ORD-002 | READY | PASS |
| AC-ORDER-02A | Tổng tiền hàng tính đúng | TC-ORD-003 | READY | PASS |
| AC-ORDER-02B | Phí giao hàng được cộng đúng | TC-ORD-004 | READY | PASS |
| AC-ORDER-03A | Tồn kho không đủ thì từ chối đặt hàng | — | Chưa có test | — |
| AC-ORDER-03B | Từ chối đặt hàng không được capture thanh toán | — | Chưa có test | — |
| AC-ORDER-04A | Gửi lại cùng idempotency key không tạo đơn trùng | TC-ORD-005 | READY | Chưa chạy |
| AC-ORDER-05A | Chỉ chủ đơn hàng được xem thông tin đơn | TC-ORD-006, TC-ORD-007 | READY | Một test FAIL |

Cách đọc:
- AC-ORDER-03A và AC-ORDER-03B không có test case. Đây là khoảng trống thiết kế rõ ràng.
- AC-ORDER-04A đã có test case READY nhưng chưa có execution trong baseline. Đây là khoảng trống bằng chứng thực thi.
- AC-ORDER-05A có test nhưng một lần chạy thất bại. Đây là vấn đề cần điều tra, không phải yêu cầu thiếu test.
- Các AC khác có test và kết quả PASS trong baseline, nhưng vẫn cần xem nội dung test có đủ đại diện cho quy tắc hay không.

Một ma trận cấp yêu cầu có thể gộp các AC vào một hàng để báo cáo cấp quản lý. Tuy nhiên, dữ liệu gốc nên giữ ID từng AC để tránh một liên kết duy nhất che khuất các tiêu chí chưa được kiểm tra.

## 6. Thiết kế liên kết có ý nghĩa

Mỗi liên kết requirement–test nên có thông tin đủ để người review hiểu vì sao test đó chứng minh yêu cầu.

Có thể lưu:
- Requirement ID và version.
- Acceptance Criterion ID.
- Test Case ID và version.
- Loại quan hệ, ví dụ verifies hoặc covers.
- Trạng thái liên kết: current, needs_review, obsolete.
- Người tạo hoặc người review.
- Ngày review gần nhất.
- Ghi chú về phạm vi được kiểm tra.

### 6.1. Phân biệt quan hệ kiểm thử

| Quan hệ | Ý nghĩa | Có tính là bao phủ trực tiếp? |
|---|---|---|
| Verifies | Test xác minh kết quả hoặc điều kiện của AC | Có |
| Covers | Scenario bao phủ một phần được chỉ rõ của AC | Có, nếu phần đó được xác định |
| Derived from | Test được thiết kế từ requirement | Chưa đủ nếu không có assertion xác minh |
| Depends on | Test cần điều kiện hoặc thành phần khác để chạy | Không tự tạo bao phủ |
| Regression for | Test bảo vệ hành vi liên quan defect đã sửa | Có nếu liên kết thêm tới AC phù hợp |
| Mitigates risk | Test kiểm tra biện pháp kiểm soát rủi ro | Chỉ tính cho AC/risk tương ứng khi có bằng chứng |

Không tính liên kết derived from hoặc depends on như bằng chứng verifies. Một test có thể cần dữ liệu từ một requirement khác nhưng điều đó không có nghĩa nó kiểm tra requirement kia.

### 6.2. Kiểm tra chất lượng từng liên kết

Trước khi đánh dấu liên kết current, hãy hỏi:
- Test có kiểm tra đúng điều kiện hoặc kết quả trong AC không?
- Expected result có xuất phát từ yêu cầu hoặc quy tắc được phê duyệt không?
- Test có dữ liệu và trạng thái cần thiết không?
- Có assertion cho cả kết quả mong đợi và tác động bị cấm không?
- Test đang kiểm tra toàn bộ AC hay chỉ một phần?
- Test có còn phù hợp với phiên bản yêu cầu hiện tại không?

Nếu chỉ một phần AC được kiểm tra, tạo liên kết tới phần đó hoặc chia AC nhỏ hơn. Không gắn toàn bộ AC vào test chỉ vì tên test giống tên yêu cầu.

## 7. Phát hiện yêu cầu chưa có test

Đây là mục đích quan trọng của forward traceability. Hãy lọc tập yêu cầu thuộc phạm vi baseline hiện tại, sau đó tìm AC không có liên kết current tới test case còn hiệu lực.

Một quy trình thủ công trong spreadsheet:

1. Lọc requirement có trạng thái Approved và thuộc release/baseline đang xét.
2. Loại các requirement được xác nhận Not Applicable, nhưng phải có lý do và người phê duyệt.
3. Hiển thị từng Acceptance Criterion thành một dòng.
4. Đếm số Test Case ID có liên kết current.
5. Lọc các dòng có số lượng bằng 0.
6. Ưu tiên theo rủi ro, mức độ ảnh hưởng và thời hạn.
7. Giao owner để tạo test, làm rõ yêu cầu hoặc ghi nhận ngoại lệ có kiểm soát.

Không lọc theo trạng thái “đã hoàn thành” của requirement rồi bỏ các yêu cầu đang approved nhưng chưa triển khai. Các yêu cầu thuộc phạm vi release vẫn cần được đánh giá về testability và bằng chứng.

### 7.1. Các trạng thái khoảng trống cần phân biệt

| Trạng thái phát hiện | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| No link | AC chưa liên kết với test case nào | Thiết kế test hoặc làm rõ AC |
| Draft only | Có test nháp nhưng chưa review | Hoàn thiện và review test |
| Not ready | Test đã liên kết nhưng chưa sẵn sàng thực thi | Bổ sung dữ liệu, môi trường hoặc automation |
| Not executed | Test sẵn sàng nhưng chưa chạy trong baseline | Đưa vào test run |
| Blocked | Không thể chạy vì dependency hoặc môi trường | Xử lý blocker, đánh giá rủi ro còn lại |
| Failed | Test đã chạy nhưng kết quả không đạt | Điều tra defect hoặc sai lệch yêu cầu |
| Stale link | Requirement/test đã đổi phiên bản, liên kết chưa được review | Phân tích tác động và xác nhận lại |
| Not applicable | Có lý do được phê duyệt để không kiểm thử | Lưu lý do, phạm vi và người phê duyệt |

Các trạng thái này không nên bị gộp thành một ô “covered”. Một requirement có test nháp khác với requirement đã có test chạy PASS trên đúng build.

### 7.2. Ví dụ phát hiện bằng bộ lọc

Giả sử bảng có cột AC ID, Test Case IDs, Test Design Status, Baseline Result và Risk. Lọc:

- Test Case IDs rỗng → yêu cầu chưa có liên kết test.
- Test Design Status = DRAFT → có thiết kế nhưng chưa review.
- Test Design Status = READY và Baseline Result rỗng → chưa có bằng chứng chạy.
- Baseline Result = FAIL → có bằng chứng lỗi.
- Link Status = NEEDS_REVIEW → có thay đổi cần xác nhận.

Tạo một danh sách gap riêng với owner, due date, risk và quyết định xử lý. Không chỉ sửa ô trống trong ma trận mà không cập nhật nguồn dữ liệu của test case.

## 8. Tìm test case không có yêu cầu liên kết

Backward traceability tìm test case không có requirement, AC, risk hoặc defect làm nguồn gốc.

Các trường hợp có thể gồm:
- Test cũ còn sót sau khi chức năng bị loại bỏ.
- Test được tạo để điều tra một defect nhưng chưa được liên kết.
- Test kỹ thuật hoặc non-functional có nguồn từ tiêu chuẩn, policy hay risk register riêng.
- Test trùng lặp hoặc có phạm vi không rõ.
- Requirement bị xóa hoặc đổi ID nhưng liên kết chưa cập nhật.

Không xóa tự động mọi test không có requirement. Một số test có mục đích hợp lệ nhưng nguồn truy vết là tiêu chuẩn bảo mật, SLA, kiến trúc hoặc rủi ro vận hành. Hãy gắn nguồn phù hợp và ghi rõ ngoại lệ.

Mỗi test case active nên trả lời được: test bảo vệ hành vi, yêu cầu, rủi ro hoặc defect nào? Nếu không trả lời được, cần review giá trị của test.

## 9. Mô hình dữ liệu cho truy vết

Khi quản lý nhiều yêu cầu và test case, quan hệ nhiều-nhiều nên được lưu thành bảng liên kết riêng thay vì chỉ ghi một chuỗi ID trong ô spreadsheet.

Mô hình khái niệm:

~~~mermaid
erDiagram
    REQUIREMENT ||--o{ ACCEPTANCE_CRITERION : contains
    ACCEPTANCE_CRITERION ||--o{ TRACE_LINK : maps
    TEST_CASE ||--o{ TRACE_LINK : verifies
    TEST_CASE ||--o{ TEST_EXECUTION : runs
    RELEASE_BASELINE ||--o{ REQUIREMENT : scopes
    RELEASE_BASELINE ||--o{ TEST_EXECUTION : records
~~~

Các bảng cốt lõi:

| Bảng | Trường tiêu biểu | Mục đích |
|---|---|---|
| requirements | requirement_id, version, title, status, baseline_id, risk | Quản lý yêu cầu |
| acceptance_criteria | criterion_id, requirement_id, requirement_version, version, statement, testability | Lưu tiêu chí kiểm thử được theo phiên bản yêu cầu |
| test_cases | test_case_id, version, title, status, level, method | Quản lý test case |
| trace_links | criterion_id, criterion_version, test_case_id, test_case_version, relation_type, link_status, reviewed_at | Quản lý liên kết theo đúng phiên bản hai đầu |
| test_executions | execution_id, test_case_id, test_case_version, baseline_id, build_id, result, executed_at | Lưu bằng chứng thực thi |

Có thể thêm bảng defect, risk, component, environment và test suite nếu cần phân tích tác động hoặc báo cáo sâu hơn.

Mỗi lần requirement thay đổi cần giữ lịch sử phiên bản. Không ghi đè nội dung cũ rồi để các test link trông như vẫn xác minh phiên bản mới. Một liên kết cần cho biết nó đã được review với phiên bản nào.

## 10. Truy vấn tìm Acceptance Criterion chưa có test

Ví dụ SQL dưới đây giả định các bảng đã được chuẩn hóa như phần trước. Truy vấn lấy AC thuộc requirement Approved và baseline được chọn, nhưng không có liên kết bao phủ current (VERIFIES hoặc COVERS) tới test case chưa retired. Liên kết DEPENDS_ON hoặc DERIVED_FROM không được tính là bằng chứng bao phủ trực tiếp.

~~~sql
SELECT
    ac.criterion_id,
    ac.requirement_id,
    ac.statement
FROM acceptance_criteria ac
JOIN requirements r
    ON r.requirement_id = ac.requirement_id
   AND r.version = ac.requirement_version
LEFT JOIN trace_links l
    ON l.criterion_id = ac.criterion_id
   AND l.criterion_version = ac.version
   AND l.link_status = 'CURRENT'
   AND l.relation_type IN ('VERIFIES', 'COVERS')
LEFT JOIN test_cases tc
    ON tc.test_case_id = l.test_case_id
   AND tc.version = l.test_case_version
   AND tc.status <> 'RETIRED'
WHERE r.baseline_id = :baseline_id
  AND r.status = 'APPROVED'
  AND ac.testability = 'TESTABLE'
GROUP BY
    ac.criterion_id,
    ac.requirement_id,
    ac.statement
HAVING COUNT(DISTINCT tc.test_case_id) = 0;
~~~

Kết quả là danh sách AC chưa có test case còn hiệu lực. Nếu một AC có test ở trạng thái DRAFT, truy vấn vẫn xem là đã có thiết kế liên kết; cần báo cáo trạng thái readiness riêng để không nhầm với test có thể chạy.

Để tìm AC chưa có test sẵn sàng, có thể dùng cùng mô hình và đếm riêng test case READY:

~~~sql
SELECT
    ac.criterion_id,
    ac.requirement_id,
    COUNT(DISTINCT tc.test_case_id) AS linked_test_count,
    SUM(
        CASE WHEN tc.status = 'READY' THEN 1 ELSE 0 END
    ) AS ready_test_count
FROM acceptance_criteria ac
JOIN requirements r
    ON r.requirement_id = ac.requirement_id
   AND r.version = ac.requirement_version
LEFT JOIN trace_links l
    ON l.criterion_id = ac.criterion_id
   AND l.criterion_version = ac.version
   AND l.link_status = 'CURRENT'
   AND l.relation_type IN ('VERIFIES', 'COVERS')
LEFT JOIN test_cases tc
    ON tc.test_case_id = l.test_case_id
   AND tc.version = l.test_case_version
   AND tc.status <> 'RETIRED'
WHERE r.baseline_id = :baseline_id
  AND r.status = 'APPROVED'
  AND ac.testability = 'TESTABLE'
GROUP BY ac.criterion_id, ac.requirement_id
HAVING SUM(
    CASE WHEN tc.status = 'READY' THEN 1 ELSE 0 END
) = 0;
~~~

Truy vấn thứ hai tìm AC không có test READY. AC chưa có test và AC chỉ có test nháp sẽ cùng xuất hiện, vì cả hai đều chưa có test sẵn sàng.

## 11. Truy vấn tìm test case không có liên kết

Để phát hiện test case chưa có liên kết current tới AC, dùng left join theo chiều ngược. Truy vấn này chỉ kiểm tra quan hệ AC trong trace_links; nếu hệ thống lưu nguồn risk, standard hoặc defect ở bảng riêng, hãy kiểm tra các quan hệ đó trước khi kết luận test không có nguồn gốc.

~~~sql
SELECT
    tc.test_case_id,
    tc.title,
    tc.status,
    tc.level
FROM test_cases tc
LEFT JOIN trace_links l
    ON l.test_case_id = tc.test_case_id
   AND l.test_case_version = tc.version
   AND l.link_status = 'CURRENT'
WHERE tc.status <> 'RETIRED'
GROUP BY
    tc.test_case_id,
    tc.title,
    tc.status,
    tc.level
HAVING COUNT(l.criterion_id) = 0;
~~~

Review kết quả theo nhóm:
- Test phải được liên kết tới AC hoặc requirement.
- Test non-functional liên kết tới SLA, policy, standard hoặc risk.
- Test regression liên kết tới AC và defect gốc.
- Test thử nghiệm tạm thời cần có owner và ngày hết hạn.

Mục tiêu là làm rõ nguồn gốc và phạm vi của test, không phải ép mọi test vào một requirement nghiệp vụ bất kỳ.

## 12. Từ liên kết tới bằng chứng thực thi

Sau khi biết AC có test case, hãy kiểm tra test đó đã chạy trong baseline cần đánh giá chưa.

Có thể dùng truy vấn để tìm test READY chưa có execution trong baseline:

~~~sql
SELECT
    ac.criterion_id,
    tc.test_case_id,
    tc.title
FROM acceptance_criteria ac
JOIN requirements r
    ON r.requirement_id = ac.requirement_id
   AND r.version = ac.requirement_version
JOIN trace_links l
    ON l.criterion_id = ac.criterion_id
   AND l.criterion_version = ac.version
   AND l.link_status = 'CURRENT'
   AND l.relation_type IN ('VERIFIES', 'COVERS')
JOIN test_cases tc
    ON tc.test_case_id = l.test_case_id
   AND tc.version = l.test_case_version
   AND tc.status = 'READY'
LEFT JOIN test_executions e
    ON e.test_case_id = tc.test_case_id
   AND e.test_case_version = tc.version
   AND e.baseline_id = :baseline_id
WHERE r.baseline_id = :baseline_id
  AND r.status = 'APPROVED'
  AND ac.testability = 'TESTABLE'
  AND e.execution_id IS NULL;
~~~

Truy vấn này giả định mỗi test case có một execution record cho baseline cần kiểm tra. Nếu hệ thống cho phép chạy lại nhiều lần, cần xác định quy tắc chọn lần chạy có hiệu lực, thường là lần chạy mới nhất theo test case, build, environment và baseline.

Một execution có thể có các kết quả:
- PASS: assertion đạt.
- FAIL: assertion không đạt.
- BLOCKED: không thể thực thi vì dependency hoặc môi trường.
- SKIPPED: bị bỏ qua theo cấu hình hoặc quyết định có ghi nhận.
- CANCELLED: lần chạy bị hủy.
- NOT RUN: trạng thái kế hoạch, thường không phải execution record thực tế.

Không dùng một lần PASS cũ ở build khác để chứng minh baseline hiện tại. Báo cáo phải nêu rõ build, môi trường, phiên bản test và thời điểm chạy.

## 13. Chỉ số bao phủ và cách diễn giải

Không có một tỷ lệ duy nhất mô tả toàn bộ chất lượng truy vết. Nên báo cáo riêng thiết kế, thực thi, kết quả và rủi ro.

### 13.1. Bao phủ liên kết yêu cầu–test

Tỷ lệ AC có ít nhất một liên kết bao phủ current (VERIFIES hoặc COVERS) tới test case còn hiệu lực trên tổng số AC testable thuộc phạm vi:

\[
\text{Traceability Coverage} =
\frac{\text{Số AC có ít nhất một liên kết VERIFIES/COVERS current}}
{\text{Tổng AC testable trong baseline}}
\times 100\%
\]

Đây là chỉ số về độ đầy đủ của liên kết. Test nháp vẫn có thể tạo liên kết thiết kế; nếu muốn đo readiness, cần một chỉ số khác. Các quan hệ phụ thuộc hoặc nguồn gốc thiết kế không được tính vào tử số.

### 13.2. Bao phủ test sẵn sàng

\[
\text{Ready Test Coverage} =
\frac{\text{Số AC có ít nhất một test case READY}}
{\text{Tổng AC testable trong baseline}}
\times 100\%
\]

Chỉ số này giúp phân biệt có test trên giấy với có test đủ điều kiện thực thi.

### 13.3. Bao phủ thực thi

\[
\text{Execution Coverage} =
\frac{\text{Số AC có test READY được thực thi trong baseline}}
{\text{Tổng AC testable trong baseline}}
\times 100\%
\]

Nếu một AC có nhiều test bắt buộc, hãy xác định rõ điều kiện “được thực thi”: mọi test bắt buộc đã chạy hay chỉ cần một test. Đối với release gate, thường cần kiểm tra từng test bắt buộc.

Trong chỉ số này, execution được xem là đã thực thi nếu test thực sự chạy và trả PASS hoặc FAIL. BLOCKED, SKIPPED và CANCELLED không tạo bằng chứng kiểm tra hành vi.

### 13.4. Bao phủ PASS

\[
\text{Passing AC Coverage} =
\frac{\text{Số AC có đầy đủ test bắt buộc PASS trong baseline}}
{\text{Tổng AC testable cần kiểm tra trong baseline}}
\times 100\%
\]

Một AC có một test PASS và một test bắt buộc FAIL không nên được tính là hoàn toàn PASS. Hãy xác định rõ nhóm test bắt buộc cho từng AC.

### 13.5. Bao phủ có trọng số rủi ro

Có thể gán trọng số cho AC theo mức rủi ro, ví dụ:
- Critical = 5.
- High = 4.
- Medium = 2.
- Low = 1.

\[
\text{Risk-weighted Coverage} =
\frac{\sum \text{trọng số AC đã đạt điều kiện bao phủ}}
{\sum \text{trọng số AC trong phạm vi}}
\times 100\%
\]

Phải ghi rõ “đạt điều kiện bao phủ” nghĩa là có test current, có test READY hay có đầy đủ execution PASS. Ba cách đo trả lời ba câu hỏi khác nhau. Không dùng tỷ lệ có trọng số để che khuất một AC Critical chưa có test.

### 13.6. Không nhầm requirement coverage với code coverage

| Chỉ số | Trả lời câu hỏi |
|---|---|
| Requirement/AC traceability | Quy tắc nào đã có test liên kết? |
| Test readiness | Test nào đã sẵn sàng thực thi? |
| Execution coverage | Test nào đã chạy trong baseline? |
| Passing coverage | Quy tắc nào có đủ bằng chứng PASS? |
| Line/branch coverage | Mã nguồn nào đã được thực thi qua test? |

Line coverage cao không chứng minh tất cả yêu cầu được kiểm tra. Ngược lại, RTM đầy đủ cũng không đảm bảo mọi nhánh mã đã được thực thi. Có thể dùng các chỉ số bổ sung cho nhau, nhưng không thay thế lẫn nhau.

## 14. Ví dụ tính toán và diễn giải

Giả sử baseline có 5 AC testable:

| AC | Liên kết test current | Test READY | Kết quả baseline |
|---|---:|---:|---|
| AC-01 | 2 | 2 | PASS, PASS |
| AC-02 | 1 | 1 | PASS |
| AC-03 | 0 | 0 | Không có test |
| AC-04 | 1 | 1 | Chưa chạy |
| AC-05 | 2 | 2 | PASS, FAIL |

Theo quy tắc tính mỗi AC có ít nhất một liên kết current:
- Traceability coverage = 4/5 = 80%.
- Ready test coverage = 4/5 = 80%.
- Execution coverage = 3/5 = 60% nếu AC-01, AC-02 và AC-05 đã có execution; AC-04 chưa chạy.
- Passing AC coverage = 2/5 = 40% vì AC-05 có một test bắt buộc FAIL.

Các tỷ lệ này không thể được gộp thành một nhãn “80% hoàn thành”. Chúng cho thấy:
- Một AC hoàn toàn thiếu thiết kế test.
- Một AC có test nhưng thiếu bằng chứng chạy.
- Một AC có test đã chạy nhưng còn thất bại.
- Hai AC có bằng chứng PASS theo tập test đã xác định.

Bước tiếp theo là xử lý khoảng trống AC-03, chạy TC của AC-04 và điều tra lỗi thuộc AC-05. Nếu AC-03 có rủi ro cao, cần ưu tiên thiết kế test trước khi xử lý các công việc có mức ảnh hưởng thấp hơn.

## 15. Ưu tiên khoảng trống theo rủi ro

Không phải mọi khoảng trống đều có mức độ khẩn cấp như nhau. Đánh giá dựa trên:
- Mức độ ảnh hưởng nếu hành vi sai.
- Khả năng xảy ra lỗi.
- Số người dùng hoặc quy trình bị ảnh hưởng.
- Khả năng phát hiện lỗi sau khi phát hành.
- Nghĩa vụ pháp lý, bảo mật hoặc hợp đồng.
- Khả năng rollback hoặc khôi phục.

Có thể dùng điểm đơn giản:

\[
\text{Risk Score} = \text{Impact} \times \text{Likelihood}
\]

Ví dụ thang điểm 1–5. Điểm này là cách xếp hàng công việc, không phải xác suất chính xác. Tổ chức cần định nghĩa tiêu chí nhất quán và thêm các yếu tố bắt buộc nếu có.

Ví dụ danh sách gap:

| AC | Gap | Rủi ro | Ưu tiên xử lý |
|---|---|---|---|
| AC-ORDER-03A | Không có test cho tồn kho không đủ | Critical | Thiết kế ngay |
| AC-ORDER-03B | Không kiểm tra việc không capture tiền khi bị từ chối | Critical | Thiết kế ngay |
| AC-ORDER-04A | Test idempotency chưa chạy | High | Chạy trước release |
| AC-ORDER-05A | Test quyền truy cập FAIL | High | Điều tra và xác nhận |
| AC-ORDER-02B | Phí giao hàng đã PASS | Medium | Theo dõi regression |

Với hành vi tài chính, bảo mật, quyền riêng tư, mất dữ liệu hoặc an toàn, có thể áp dụng release gate riêng. Không nên để điểm trung bình toàn bộ ma trận bù trừ một khoảng trống Critical.

## 16. Phân tích tác động khi yêu cầu thay đổi

Khi một requirement hoặc AC thay đổi, ma trận truy vết giúp xác định phạm vi cần review:

1. Xác định requirement ID và version thay đổi.
2. Lấy tất cả AC bị thêm, sửa, xóa hoặc thay thế.
3. Tìm test case liên kết current với AC đó.
4. Tìm test phụ thuộc vào component, API, dữ liệu hoặc workflow bị ảnh hưởng.
5. Đánh dấu liên kết và test cần review.
6. Cập nhật expected result, dữ liệu và test step nếu cần.
7. Chọn regression suite theo mức tác động và rủi ro.
8. Chạy test trên baseline mới và lưu execution.

Một liên kết tới phiên bản yêu cầu cũ không tự động chứng minh phiên bản mới. Khi AC đổi semantics, trạng thái link nên chuyển sang NEEDS_REVIEW cho tới khi người có trách nhiệm xác nhận.

Không xóa lịch sử liên kết cũ. Giữ version và ngày hiệu lực để có thể giải thích test nào đã chứng minh yêu cầu trong một release trước đó.

### 16.1. Ví dụ thay đổi yêu cầu

Trước thay đổi:
- AC-ORDER-02B: Phí giao hàng được cộng theo lựa chọn giao hàng.

Sau thay đổi:
- Phí giao hàng phụ thuộc thêm khu vực và trọng lượng.
- Đơn hàng vượt giới hạn trọng lượng phải chuyển sang phương thức giao khác hoặc bị từ chối.

Tác động:
- Test phí giao hàng hiện tại cần review vì dữ liệu chưa có khu vực và trọng lượng.
- Bổ sung lớp tương đương theo khu vực.
- Kiểm tra biên trọng lượng.
- Kiểm tra lựa chọn phương thức giao thay thế.
- Cập nhật expected total và trace link tới phiên bản AC mới.

Chỉ đổi văn bản yêu cầu mà không đánh dấu test cũ cần review sẽ tạo cảm giác bao phủ giả.

## 17. Tổ chức dashboard và báo cáo

Một dashboard hữu ích nên cho phép xem cả tổng quan và danh sách hành động.

Các chỉ số có thể gồm:
- Tổng số requirement và AC trong baseline.
- Số AC chưa có test.
- Số AC chỉ có test DRAFT.
- Số AC chưa có test READY.
- Số AC chưa được thực thi.
- Số AC có test FAIL hoặc BLOCKED.
- Số link NEEDS_REVIEW hoặc OBSOLETE.
- Số test case không có liên kết.
- Khoảng trống theo risk, team, component và release.
- Xu hướng gap qua các sprint hoặc baseline.

Mỗi con số cần drill down tới ID và bằng chứng. Một biểu đồ “coverage 95%” mà không thể mở danh sách 5% còn thiếu sẽ ít giá trị cho nhóm thực hiện.

Báo cáo cũng cần ghi:
- Baseline và build đang xét.
- Environment và thời điểm lấy dữ liệu.
- Quy tắc loại trừ N/A.
- Cách tính mẫu số và tử số.
- Trạng thái test được xem là current/ready.
- Người chịu trách nhiệm cho dữ liệu.

Không so sánh hai tỷ lệ coverage nếu baseline, phạm vi hoặc quy tắc tính khác nhau.

## 18. Quy trình duy trì ma trận trong vòng đời phát triển

### Khi tiếp nhận yêu cầu
- Gán ID và version.
- Xác định owner, nguồn và trạng thái phê duyệt.
- Chia thành AC có thể kiểm thử.
- Ghi risk và testability.

### Khi thiết kế test
- Tạo test case với ID ổn định.
- Liên kết test tới đúng AC.
- Ghi rõ test verifies phần nào của AC.
- Chọn test level và phương pháp.
- Review nội dung và expected result.

### Khi chuẩn bị release
- Chốt baseline và phạm vi.
- Lọc AC không có test current.
- Lọc AC chưa có test READY.
- Lọc test chưa chạy, FAIL hoặc BLOCKED.
- Ưu tiên gap theo risk.
- Xác định owner và quyết định release cho từng gap.

### Khi thực thi
- Lưu kết quả theo test ID, build, environment và baseline.
- Ghi log, screenshot, request/response hoặc artifact phù hợp.
- Liên kết defect khi test FAIL.
- Không ghi đè kết quả lần chạy trước.

### Khi thay đổi
- Tăng version requirement/AC.
- Đánh dấu link và test cần review.
- Thực hiện impact analysis.
- Cập nhật test và chạy lại.
- Lưu lịch sử quyết định và bằng chứng.

## 19. Các lỗi thường gặp khi dùng ma trận truy vết

- **Chỉ truy vết ở cấp requirement lớn:** một test liên kết làm cả requirement trông như được bao phủ dù nhiều AC chưa có test. Hãy phân rã và liên kết ở cấp tiêu chí.
- **Dùng tên thay ID:** tên yêu cầu có thể thay đổi hoặc trùng. Dùng ID ổn định và giữ lịch sử version.
- **Liên kết theo từ khóa:** test có cùng tên tính năng chưa chắc kiểm tra đúng quy tắc. Review nội dung Given, When, Then và assertion.
- **Tính test DRAFT như test READY:** thiết kế chưa review chưa thể được xem là sẵn sàng chạy. Báo riêng từng mức.
- **Tính test đã liên kết như đã PASS:** link chỉ chứng minh quan hệ thiết kế. Cần execution theo baseline.
- **Không có chiều truy vết ngược:** test không rõ nguồn gốc có thể bị bỏ sót hoặc tồn tại lâu sau khi yêu cầu thay đổi.
- **Gộp nhiều AC không liên quan vào một test:** khi test fail khó xác định quy tắc nào lỗi. Chia test hoặc tạo assertion có thể truy vết riêng.
- **Xóa test cũ mà không giữ lịch sử:** mất bằng chứng của release trước. Dùng trạng thái RETIRED và version.
- **Không cập nhật khi requirement thay đổi:** link cũ tạo cảm giác test còn phù hợp. Đánh dấu NEEDS_REVIEW.
- **Dùng một tỷ lệ duy nhất:** tỷ lệ cao có thể che khuất AC Critical chưa có test hoặc test chưa chạy. Báo riêng traceability, readiness, execution và pass.
- **Xem N/A như cách làm đẹp số liệu:** mọi loại trừ phải có lý do, owner, người phê duyệt và phạm vi áp dụng.
- **Không gắn execution với build:** kết quả cũ bị dùng nhầm cho phiên bản mới. Lưu baseline và build rõ ràng.
- **Không có owner cho gap:** khoảng trống được phát hiện nhưng không được xử lý. Giao người phụ trách và hạn hoàn thành.

## 20. Checklist review ma trận truy vết

### Chất lượng yêu cầu
- Requirement có ID ổn định và version.
- Trạng thái phê duyệt và baseline rõ.
- AC cụ thể, độc lập và có thể kiểm thử.
- N/A có lý do và phê duyệt.
- Risk và owner được ghi nhận.

### Chất lượng liên kết
- Mỗi AC testable có ít nhất một liên kết test current.
- Liên kết chỉ ra phần AC được xác minh.
- Test case không retired và có đúng version.
- Quan hệ verifies được phân biệt với depends on hoặc derived from.
- Test case có nguồn requirement, risk, standard hoặc defect hợp lệ.

### Chất lượng thực thi
- Test bắt buộc đã chạy trên baseline hiện tại.
- Kết quả gắn với build và environment.
- FAIL và BLOCKED có owner hoặc defect.
- Không dùng PASS cũ để chứng minh build mới.
- Bằng chứng đủ để review và tái hiện.

### Chất lượng báo cáo
- Mẫu số chỉ gồm AC testable trong phạm vi.
- Traceability, readiness, execution và passing coverage được tách riêng.
- Gap có thể drill down tới ID.
- Khoảng trống được sắp xếp theo risk.
- Link lỗi thời và test không có nguồn được rà soát.
- Mỗi gap có người phụ trách và quyết định xử lý.

## 21. Nguyên tắc thực hành

Hãy bắt đầu bằng một baseline và một tập yêu cầu đã được làm rõ. Chia requirement thành các tiêu chí chấp nhận có thể kiểm thử, sau đó liên kết từng tiêu chí với test case thực sự xác minh kết quả của nó. Đọc ma trận theo cả hai chiều: từ AC để tìm test còn thiếu, và từ test để tìm nguồn gốc hoặc mục đích còn mơ hồ.

Theo dõi riêng test đã thiết kế, test sẵn sàng, test đã chạy và test PASS. Dùng truy vấn hoặc bộ lọc để phát hiện AC chưa có liên kết current, test chưa READY, execution còn thiếu và kết quả FAIL. Ưu tiên khoảng trống theo rủi ro, lưu bằng chứng theo baseline và đánh dấu các liên kết cần review khi yêu cầu thay đổi.

Ma trận truy vết có ích khi nó dẫn tới hành động cụ thể: biết chính xác quy tắc nào chưa được kiểm tra, test nào cần bổ sung hoặc chạy lại, ai chịu trách nhiệm và bằng chứng nào cho phép kết luận release đã đáp ứng phạm vi yêu cầu.
