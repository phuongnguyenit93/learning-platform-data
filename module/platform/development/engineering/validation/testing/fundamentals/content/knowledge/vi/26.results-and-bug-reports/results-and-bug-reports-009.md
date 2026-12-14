# Vòng đời một báo lỗi và việc xác nhận sau khi sửa

> **Chương:** Kết quả và báo lỗi  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Một báo lỗi có giá trị phải giúp nhóm tái hiện và xác nhận vấn đề

Tester thực hiện luồng đặt vé. Khi hai khách cùng giữ một ghế, hệ thống đôi lúc tạo hai lượt giữ còn hiệu lực. Tester gửi một tin nhắn: “Đặt vé bị lỗi, sửa giúp”. Nhà phát triển không biết build nào, suất chiếu nào, dữ liệu nào, hai request có chạy đồng thời hay không và kết quả mong đợi là gì. Nhóm phải hỏi lại, chạy lại nhiều lần và có thể không tái hiện được.

Sau đó tester gửi một báo lỗi khác với thông tin: build, môi trường, tài khoản test, suất chiếu, ghế, hai request ID, các bước tái hiện, expected result, actual result, thời điểm và log đã lọc dữ liệu nhạy cảm. Nhóm có thể điều tra, xác định phạm vi ảnh hưởng, sửa lỗi và lên kế hoạch xác nhận.

**Báo lỗi (defect/bug report)** là bản ghi có cấu trúc mô tả một sai lệch giữa hành vi thực tế và hành vi được yêu cầu hoặc kỳ vọng, kèm thông tin cần thiết để đánh giá, tái hiện, xử lý và xác nhận. Báo lỗi tốt giúp các vai trò dùng chung một sự thật có thể kiểm chứng.

**Vòng đời báo lỗi (defect lifecycle)** là chuỗi trạng thái và hoạt động từ lúc phát hiện, ghi nhận, phân loại, ưu tiên, giao xử lý, sửa, xác nhận lại đến đóng hoặc mở lại. Tên trạng thái và quy trình cụ thể có thể khác nhau giữa các nhóm, nhưng mỗi chuyển trạng thái cần có điều kiện và trách nhiệm rõ.

Báo lỗi không nhằm quy trách nhiệm cá nhân. Mục tiêu là mô tả rủi ro và bằng chứng để nhóm cải thiện sản phẩm.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Phân biệt failure quan sát được, defect trong sản phẩm và báo lỗi ghi nhận defect.
- Viết tiêu đề, mô tả, bước tái hiện, expected/actual result và evidence rõ ràng.
- Ghi nhận build, môi trường, dữ liệu, tần suất và điều kiện xảy ra.
- Phân biệt severity với priority và đánh giá tác động theo rủi ro.
- Tham gia triage, xử lý duplicate, incomplete, not-a-defect và không tái hiện được.
- Theo dõi vòng đời từ New đến Closed/Reopened theo workflow của nhóm.
- Xác nhận bản sửa bằng retest và đánh giá regression liên quan.
- Ghi nhận kết quả xác nhận, giới hạn và bằng chứng để hỗ trợ quyết định release.

## 2. Phân biệt failure, defect và defect report

Ba khái niệm thường bị dùng thay thế nhau, nhưng chúng mô tả các phần khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Error** | Hành động hoặc suy nghĩ sai của con người có thể tạo ra vấn đề. | Người viết công thức tính phí bỏ sót điều kiện mã giảm giá. |
| **Defect/Fault/Bug** | Sai sót trong sản phẩm, mã, cấu hình, tài liệu hoặc dữ liệu. | Hàm tính tổng không trừ discount đúng. |
| **Failure** | Hành vi sai được quan sát khi chạy hoặc sử dụng hệ thống. | Khách bị thu 300.000 đồng thay vì 250.000 đồng. |
| **Defect report** | Bản ghi mô tả và theo dõi defect dựa trên bằng chứng. | Ticket ghi build, input, expected/actual, steps và ảnh hưởng. |

Không phải mọi defect đều tạo failure trong mọi điều kiện. Một nhánh code sai có thể chưa được kích hoạt. Ngược lại, failure quan sát được có thể do môi trường, dữ liệu hoặc test setup chứ chưa chắc là defect sản phẩm.

### 2.1. Khi nào nên tạo defect report?

Tạo báo lỗi khi có bằng chứng về sai lệch so với requirement, contract, tiêu chuẩn hoặc hành vi được chấp nhận. Nếu chưa chắc nguyên nhân, vẫn có thể ghi nhận một issue điều tra với nhãn phù hợp, nhưng phải mô tả observation và mức độ chưa chắc chắn.

Không tự kết luận “code lỗi” khi mới thấy timeout một lần. Hãy ghi lại failure, điều kiện, môi trường và bằng chứng; sau đó phân loại cùng nhóm.

### 2.2. Không biến mọi câu hỏi thành defect

Các tình huống sau có thể cần xử lý khác:
- Requirement chưa rõ: tạo clarification/question.
- Cấu hình môi trường sai: ghi environment issue hoặc incident theo quy trình.
- Test script sai: tạo test defect.
- Hành vi đúng theo requirement nhưng chưa phù hợp nhu cầu: đề xuất change/enhancement.
- Failure không tái hiện được: giữ evidence, tiếp tục điều tra hoặc theo dõi theo policy.

Việc phân loại đúng giúp backlog defect phản ánh rủi ro sản phẩm.

## 3. Báo lỗi nằm trong vòng phản hồi chất lượng

Một defect thường đi qua nhiều vai trò:
- Tester hoặc người dùng phát hiện và ghi nhận.
- QA/triage kiểm tra chất lượng thông tin và phạm vi.
- Product owner hoặc người phụ trách nghiệp vụ đánh giá tác động.
- Developer phân tích nguyên nhân và đề xuất sửa.
- Reviewer kiểm tra thay đổi.
- QA xác nhận bản sửa.
- Release owner quyết định có đủ bằng chứng để phát hành.

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ. Điều quan trọng là các quyết định và bằng chứng được ghi lại.

### 3.1. Báo lỗi cần trả lời bốn câu hỏi

1. **Điều gì xảy ra?** Mô tả observation cụ thể.
2. **Điều gì đáng lẽ phải xảy ra?** Nêu expected result và nguồn căn cứ.
3. **Làm thế nào tái hiện?** Cung cấp điều kiện và các bước đủ chính xác.
4. **Tác động là gì?** Nêu người dùng, dữ liệu, nghiệp vụ, tần suất và mức độ ảnh hưởng.

Nếu thiếu một trong bốn câu hỏi, người nhận có thể phải điều tra thêm trước khi bắt đầu xử lý.

## 4. Tiêu đề báo lỗi rõ và có thể tìm kiếm

Tiêu đề nên nêu hành vi sai, đối tượng hoặc điều kiện quan trọng. Tránh tiêu đề chung như:
- “Bug”.
- “Lỗi đặt vé”.
- “Không hoạt động”.
- “Urgent!!!”.

Một mẫu hữu ích:

~~~text
[Area] [Condition] — [Observed incorrect behavior]
~~~

Ví dụ:
- [Booking] Hai request giữ cùng ghế đồng thời tạo hai hold ACTIVE
- [Payment] Callback trùng event ID phát hành thêm vé
- [Import] File UTF-8 có dấu bị hiển thị sai trong báo cáo
- [Access] Người dùng tenant B xem được đơn của tenant A

### 4.1. Tiêu đề không nên kết luận nguyên nhân khi chưa có bằng chứng

“Database race condition làm trùng hold” có thể là giả thuyết, chưa chắc là sự thật. Tiêu đề nên mô tả observation: “Hai request đồng thời tạo hai hold ACTIVE cho cùng ghế”. Phân tích nguyên nhân được ghi riêng khi có bằng chứng.

## 5. Các trường quan trọng của một defect report

Một báo lỗi có thể dùng mẫu sau:

| Trường | Nội dung cần ghi | Vì sao cần |
|---|---|---|
| ID | Mã duy nhất do công cụ cấp | Tham chiếu và liên kết. |
| Title | Hành vi sai cụ thể | Tìm kiếm và triage. |
| Summary | Mô tả ngắn vấn đề | Hiểu nhanh. |
| Environment | QA/staging, OS, browser, device, service version | Xác định phạm vi. |
| Build/commit | Phiên bản có failure | Tái hiện và xác nhận fix. |
| Preconditions | Trạng thái ban đầu, quyền, dữ liệu | Tạo đúng điều kiện. |
| Steps to reproduce | Các bước tuần tự, chính xác | Tái hiện. |
| Expected result | Hành vi đúng và căn cứ | Xác định oracle. |
| Actual result | Observation, error code, giá trị sai | Chứng minh failure. |
| Reproducibility | Luôn xảy ra, thỉnh thoảng, tỷ lệ | Đánh giá và điều tra. |
| Severity | Mức độ ảnh hưởng | Đánh giá rủi ro. |
| Priority | Mức khẩn cấp xử lý | Lập kế hoạch. |
| Evidence | Log, screenshot, trace, request ID đã lọc | Điều tra. |
| Scope/impact | Người dùng, tenant, dữ liệu, luồng bị ảnh hưởng | Đánh giá phạm vi. |
| Workaround | Cách giảm tác động nếu có | Vận hành tạm thời. |
| Links | Requirement, test case, release, incident, duplicate | Truy xuất nguồn. |

Không phải công cụ nào cũng có đủ field. Có thể đưa một số thông tin vào phần mô tả, miễn là người đọc tìm được và cập nhật được.

## 6. Viết bước tái hiện có thể thực hiện lại

Bước tái hiện nên là các hành động cụ thể, theo đúng thứ tự, đủ để một người khác thực hiện.

### 6.1. Cấu trúc cơ bản

1. Mở đúng môi trường và build.
2. Đăng nhập bằng vai trò/tài khoản test phù hợp.
3. Chuẩn bị dữ liệu ban đầu.
4. Thực hiện thao tác.
5. Ghi thời điểm hoặc request ID nếu có.
6. Quan sát kết quả.

Ví dụ:

~~~text
Preconditions:
- Environment: QA
- Build: web 2.8.1, booking-service 2.8.1
- Show: SHOW-101, status OPEN
- Seat: A12, status AVAILABLE
- Customers: H1 and H2, both have booking permission
- No active hold exists for SHOW-101/A12

Steps:
1. Sign in as H1 in browser session A.
2. Sign in as H2 in browser session B.
3. Submit the hold request for SHOW-101/A12 from both sessions
   within the same test window.
4. Record both request IDs and response bodies.
5. Query the active holds for SHOW-101/A12 using the approved test view.

Expected:
- Exactly one request succeeds.
- The other request is rejected as unavailable/conflict.
- Exactly one active hold exists.

Actual:
- Both requests returned success.
- Two active holds exist for the same show and seat.
~~~

Đây là ví dụ minh họa. Endpoint, trạng thái và mã lỗi thực tế phải theo contract của hệ thống được kiểm thử.

### 6.2. Tránh bước mơ hồ

Không viết:
- “Thử đặt vé vài lần”.
- “Làm như bình thường”.
- “Refresh rồi lỗi”.
- “Chạy test và thấy fail”.

Hãy nêu chính xác trang, thao tác, dữ liệu, vai trò, thời điểm và observation. Nếu lỗi phụ thuộc concurrency, ghi cách tạo đồng thời và evidence tương ứng.

### 6.3. Nếu không thể tái hiện ổn định

Ghi:
- Số lần thử và số lần xảy ra.
- Khoảng thời gian, tải hoặc điều kiện đặc biệt.
- Build, môi trường và thiết bị.
- Request/event/correlation ID.
- Log hoặc trace.
- Những yếu tố đã thay đổi giữa lần pass và fail.

Ví dụ: “Xảy ra 3/20 lần khi hai request bắt đầu trong cùng khoảng thời gian; chưa tái hiện khi chạy tuần tự.” Thông tin này hữu ích hơn kết luận “lỗi ngẫu nhiên”.

## 7. Expected result và actual result phải tách biệt

Expected result phải đến từ requirement, acceptance criteria, API contract, business rule hoặc tiêu chuẩn đã thống nhất. Actual result phải là observation có thể kiểm chứng.

| Nội dung | Ví dụ tốt | Ví dụ chưa đủ |
|---|---|---|
| Expected | “Chỉ một hold ACTIVE cho mỗi show/seat.” | “Hệ thống hoạt động đúng.” |
| Actual | “Hai hold ACTIVE HOLD-101 và HOLD-102 được lưu.” | “Có vẻ bị trùng.” |
| Nguồn expected | “Booking rule BR-12, acceptance criterion AC-4.” | Không có nguồn. |
| Bằng chứng | Request ID, state query, trace đã lọc. | Chỉ có lời kể. |

Không viết expected theo cách implementation hiện đang hoạt động. Nếu requirement mâu thuẫn hoặc chưa rõ, ghi rõ cần xác nhận thay vì tự quyết định.

## 8. Severity và priority không giống nhau

**Severity** mô tả mức độ nghiêm trọng của tác động khi defect xảy ra. **Priority** mô tả mức khẩn cấp hoặc thứ tự cần xử lý trong kế hoạch. Hai yếu tố liên quan nhưng không đồng nhất.

| Ví dụ | Severity có thể là | Priority có thể là |
|---|---|---|
| Thu sai tiền cho nhiều khách | Critical/High | P0/P1 |
| Mất chức năng chính ở một vai trò nhỏ | High | P1/P2 tùy release |
| Lỗi căn lề ở trang ít dùng | Low | P3/P4 |
| Lộ dữ liệu cá nhân giữa tenant | Critical | P0 |
| Lỗi chính tả trên banner chiến dịch sắp chạy | Low | Có thể P1 do thời điểm |

Tên mức và thang điểm tùy tổ chức. Không áp dụng bảng này như quy tắc cứng.

### 8.1. Đánh giá severity

Cân nhắc:
- Mức thiệt hại nghiệp vụ hoặc tài chính.
- Số người dùng/tenant bị ảnh hưởng.
- Dữ liệu có mất, sai hoặc lộ không.
- Có vi phạm bảo mật, quyền riêng tư hoặc tuân thủ không.
- Chức năng chính có bị chặn không.
- Có workaround an toàn không.
- Failure có thể lan rộng hoặc lặp lại không.

### 8.2. Đánh giá priority

Cân nhắc:
- Release/deadline gần hay xa.
- Mức ảnh hưởng tới mục tiêu hiện tại.
- Có workaround không.
- Chi phí trì hoãn.
- Dependency với công việc khác.
- Tần suất và khả năng khai thác.
- Nguồn lực và thứ tự xử lý đã thống nhất.

Một defect có severity cao thường cần ưu tiên cao, nhưng quyết định cuối cần xem bối cảnh release và rủi ro tổng thể. Không hạ severity chỉ vì chưa có kế hoạch sửa ngay.

## 9. Reproducibility và tần suất xảy ra

Reproducibility giúp nhóm đánh giá độ tin cậy của bằng chứng và cách điều tra.

Có thể ghi:
- Always: tái hiện trong mọi lần thử với cùng điều kiện.
- Frequent: xảy ra thường xuyên nhưng không phải mọi lần.
- Intermittent: xảy ra không đều, thường phụ thuộc timing/state.
- Once: chỉ quan sát một lần, chưa tái hiện lại.
- Not reproducible: chưa tái hiện được trong điều kiện đã thử.

Nên ghi cả mẫu số khi có thể, ví dụ 8/10 lần. “Thỉnh thoảng” không đủ để đánh giá.

### 9.1. Không tái hiện được không có nghĩa không tồn tại

Failure có thể phụ thuộc:
- Race condition.
- Tải hoặc tài nguyên.
- Dữ liệu hiếm.
- Clock/timezone.
- Cache/replica lag.
- Browser/device/version.
- Thứ tự event hoặc retry.
- Cấu hình feature flag.
- Network hoặc provider.

Giữ lại evidence gốc và mô tả điều kiện đã thử. Không tự đóng chỉ vì một lần chạy lại pass.

## 10. Evidence: ảnh, log, trace và dữ liệu

Evidence cần giúp người nhận xác nhận observation và tái hiện, nhưng phải an toàn.

### 10.1. Evidence hữu ích

- Screenshot hoặc video thể hiện trạng thái UI.
- Request/response đã lọc secret.
- Request ID, event ID, workflow ID và correlation ID.
- Log có timestamp và component/version.
- Trace hoặc span liên quan.
- Record/state trước và sau.
- File input tối thiểu có thể tái hiện.
- Browser console/network capture khi phù hợp.
- Kết quả test tự động và report.

### 10.2. Evidence cần có ngữ cảnh

Một screenshot không ghi build, user role hoặc bước trước đó có thể khó sử dụng. Tên file nên liên kết với defect ID hoặc execution ID; mô tả cần nói ảnh chứng minh điều gì.

### 10.3. Bảo vệ dữ liệu nhạy cảm

- Không đính kèm password, API key, session cookie hoặc token.
- Mask email, số điện thoại, địa chỉ và dữ liệu cá nhân khi không cần.
- Dùng dữ liệu test/synthetic thay dữ liệu khách hàng thật.
- Không đưa thông tin thẻ hoặc secret vào screenshot/log.
- Giới hạn quyền truy cập artifact.
- Tuân thủ retention và quy trình xóa evidence.

Nếu cần dữ liệu nhạy cảm để điều tra, dùng kênh bảo mật và quyền truy cập được phê duyệt; không chèn trực tiếp vào ticket phổ thông.

## 11. Triage: đánh giá và phân loại báo lỗi

Triage là hoạt động nhóm đánh giá báo lỗi để quyết định tính hợp lệ, mức ảnh hưởng, ưu tiên, owner và hướng xử lý.

### 11.1. Câu hỏi trong triage

1. Có đủ thông tin để hiểu và tái hiện không?
2. Expected result có căn cứ không?
3. Đây là defect sản phẩm, test issue, environment issue hay yêu cầu thay đổi?
4. Có báo lỗi trùng không?
5. Phạm vi và tác động là gì?
6. Severity/priority phù hợp chưa?
7. Có workaround hoặc biện pháp giảm rủi ro không?
8. Ai chịu trách nhiệm và khi nào cần quyết định tiếp?

### 11.2. Kết quả triage thường gặp

- Accept: xác nhận defect cần xử lý.
- Need information: cần bổ sung bước/evidence.
- Duplicate: liên kết với báo lỗi gốc.
- Not a defect: hành vi đúng theo requirement/contract.
- Environment issue: lỗi do cấu hình/hạ tầng.
- Test issue: lỗi trong script, data hoặc setup.
- Deferred: chấp nhận rủi ro và hoãn có chủ đích.
- Enhancement: đề xuất thay đổi ngoài behavior hiện tại.

Không dùng “Not a defect” để bỏ qua một nhu cầu người dùng có thật; có thể cần ghi enhancement hoặc clarification riêng.

## 12. Duplicate và liên kết báo lỗi

Nhiều người có thể phát hiện cùng một vấn đề. Duplicate nên được liên kết với báo lỗi gốc để:
- Giữ một nơi theo dõi trạng thái sửa.
- Không mất bằng chứng từ các lần phát hiện khác.
- Biết phạm vi ảnh hưởng rộng hơn.
- Tránh đếm nhiều lần cùng một defect trong báo cáo.

Khi đánh dấu duplicate:
- Ghi ID của báo lỗi gốc.
- Kiểm tra evidence mới có bổ sung điều kiện hoặc môi trường khác không.
- Giữ thông tin về người dùng/luồng bị ảnh hưởng nếu khác.
- Không xóa báo lỗi gốc hoặc bằng chứng có giá trị.

Nếu hai failure có cùng biểu hiện nhưng nguyên nhân khác nhau, có thể cần hai defect liên kết thay vì gộp vội.

## 13. Vòng đời báo lỗi và trách nhiệm ở mỗi bước

Workflow mẫu:

~~~mermaid
flowchart TD
    A["Detected"] --> B["New / Reported"]
    B --> C["Triage"]
    C -->|Need details| D["Need Information"]
    D --> C
    C -->|Accepted| E["Assigned"]
    C -->|Duplicate| F["Linked to Existing"]
    C -->|Not a defect / Environment / Test issue| G["Reclassified or Closed"]
    C -->|Deferred| H["Deferred"]
    E --> I["In Progress"]
    I --> J["Resolved / Ready for Retest"]
    J --> K["Retest"]
    K -->|Pass| L["Closed"]
    K -->|Fail| M["Reopened"]
    M --> I
    H --> C
~~~

Đây là workflow tham khảo. Nhóm có thể dùng trạng thái khác, nhưng cần quy định rõ điều kiện vào/ra.

| Giai đoạn | Trách nhiệm chính | Bằng chứng/kết quả |
|---|---|---|
| Detected/Reported | Người phát hiện | Observation và defect report. |
| Triage | QA, product, engineering | Phân loại, severity, priority, owner. |
| Assigned | Người nhận xử lý | Phạm vi và kế hoạch. |
| In Progress | Developer/team | Phân tích, thay đổi và liên kết commit/PR. |
| Resolved/Ready for Retest | Developer/reviewer | Build có fix và mô tả thay đổi. |
| Retest | QA/tester | Kết quả xác nhận trên đúng build. |
| Closed | Owner theo quy trình | Evidence PASS và điều kiện đóng. |
| Reopened | QA/triage | Bằng chứng fix chưa giải quyết defect. |
| Deferred | Product/release owner | Rủi ro chấp nhận, lý do và thời điểm xem lại. |

### 13.1. Resolved không đồng nghĩa Closed

Resolved thường có nghĩa nhóm phát triển đã đưa ra bản sửa hoặc đánh dấu đã xử lý. Closed chỉ nên được dùng khi điều kiện xác nhận của quy trình đã đạt. Một số workflow dùng “Fixed” thay cho “Resolved”; ý nghĩa vẫn cần được thống nhất.

### 13.2. Không tự thay đổi trạng thái khi thiếu bằng chứng

Nếu developer nói “đã sửa” nhưng chưa có build testable, defect có thể ở trạng thái Ready for Retest/Resolved theo workflow, nhưng chưa nên đóng. Tester cần ghi nhận kết quả xác nhận độc lập.

## 14. Phân tích nguyên nhân và ghi nhận sửa lỗi

Developer có thể điều tra root cause, nhưng báo lỗi ban đầu không cần đoán nguyên nhân. Hãy tách:
- Observation: điều đã thấy.
- Hypothesis: giả thuyết đang điều tra.
- Root cause: nguyên nhân được xác minh.
- Fix: thay đổi nhằm khắc phục.
- Prevention: thay đổi quy trình/kiến trúc/test để giảm tái diễn.

### 14.1. Thông tin khi chuyển sang retest

Người sửa nên cung cấp:
- Build/commit có fix.
- Mô tả ngắn hành vi được thay đổi.
- Điều kiện hoặc nguyên nhân đã xác nhận nếu biết.
- Cấu hình/feature flag cần thiết.
- Migration hoặc dữ liệu cần chuẩn bị.
- Những vùng bị ảnh hưởng.
- Test developer đã chạy.
- Giới hạn còn tồn tại.

Không chỉ viết “Done”. Tester cần biết bản build nào có thể xác nhận và điều kiện nào đã thay đổi.

## 15. Retest: xác nhận defect đã được sửa

**Retest** (confirmation testing) là thực hiện lại test hoặc kịch bản đã phát hiện defect trên bản build có fix để xác định sai lệch ban đầu đã được khắc phục hay chưa.

### 15.1. Trước khi retest

Xác minh:
- Build/version đúng với bản fix.
- Môi trường và cấu hình phù hợp.
- Feature flag và migration đã áp dụng.
- Dữ liệu ban đầu đáp ứng preconditions.
- Test account có đúng role/quyền.
- Dependency cần thiết sẵn sàng.
- Báo lỗi gốc và expected result còn chính xác.

Nếu chạy nhầm build cũ, kết quả fail không chứng minh bản fix thất bại. Nếu setup khác với điều kiện ban đầu, kết quả pass cũng chưa chứng minh defect đã được sửa.

### 15.2. Thực hiện retest

1. Đọc lại defect report và steps.
2. Tạo lại preconditions.
3. Chạy đúng các bước đã gây failure.
4. Quan sát actual result trên build có fix.
5. So sánh với expected result.
6. Kiểm tra state/side effect liên quan.
7. Thu evidence mới.
8. Ghi PASS/FAIL/BLOCKED và điều kiện thực hiện.

Retest nên tái tạo được điều kiện gây lỗi ban đầu. Nếu defect là concurrency, chạy tuần tự không phải retest đủ. Nếu lỗi chỉ xảy ra ở một browser/version, cần kiểm tra đúng môi trường đó hoặc ghi rõ giới hạn.

### 15.3. Kết quả retest

- **PASS:** failure ban đầu không còn và điều kiện xác nhận đã được đáp ứng.
- **FAIL:** defect vẫn tái hiện hoặc sai lệch liên quan còn tồn tại.
- **BLOCKED:** không thể xác nhận do build, môi trường, dữ liệu hoặc dependency không sẵn sàng.
- **INCONCLUSIVE:** bằng chứng chưa đủ hoặc điều kiện tái hiện không được kiểm soát.

Không đổi BLOCKED thành PASS chỉ vì không thấy lỗi trong một lần chạy không hợp lệ.

## 16. Reopened hay tạo defect mới?

Nếu retest cho thấy cùng defect vẫn tồn tại, có thể reopen báo lỗi gốc theo workflow. Cần bổ sung:
- Build đã test.
- Bước tái hiện.
- Expected/actual mới.
- Evidence mới.
- Khác biệt so với lần trước.

Nếu bản sửa giải quyết lỗi ban đầu nhưng tạo ra một lỗi khác, hãy tạo defect mới và liên kết với defect gốc. Không gộp mọi regression vào ticket cũ vì sẽ làm mất lịch sử và phạm vi.

### 16.1. Ví dụ

- Lỗi gốc: callback lặp tạo hai vé.
- Sau fix: callback lặp không tạo vé trùng, nhưng callback hợp lệ lần đầu không phát hành vé.
- Defect gốc có thể PASS retest ở điều kiện duplicate.
- Lỗi mới là regression khác cần ticket mới, liên kết với thay đổi đã sửa.

Nếu một phần của cùng quy tắc vẫn sai, có thể reopen defect gốc. Triage quyết định dựa trên phạm vi và nguyên nhân đã xác minh.

## 17. Retest không thay thế regression testing

**Retest** trả lời: “Defect cụ thể này đã được sửa chưa?” **Regression testing** trả lời: “Thay đổi có làm hỏng hành vi khác vốn đang hoạt động không?”

| Khía cạnh | Retest | Regression |
|---|---|---|
| Mục tiêu | Xác nhận defect gốc. | Phát hiện tác động ngoài dự kiến. |
| Phạm vi | Hẹp, tập trung vào failure ban đầu. | Các chức năng liên quan theo rủi ro. |
| Test basis | Defect report và expected result gốc. | Requirement, dependency và lịch sử rủi ro. |
| Kết quả | PASS/FAIL/BLOCKED cho defect. | Kết quả của các test liên quan. |
| Thời điểm | Sau khi có bản sửa. | Sau thay đổi và trước release theo policy. |

Ví dụ sửa logic tính discount:
- Retest: chạy lại đúng order và mã giảm giá đã tạo ra số tiền sai.
- Regression: kiểm tra các loại discount, giới hạn tối thiểu, hoàn tiền, hóa đơn và tổng tiền ở các luồng liên quan.

### 17.1. Chọn regression theo rủi ro

Cân nhắc:
- Component và dependency thay đổi.
- Luồng nghiệp vụ gọi tới component.
- Severity của defect gốc.
- Defect tương tự từng xảy ra.
- Dữ liệu và quyền bị ảnh hưởng.
- Phạm vi release và thời gian.
- Những invariant có thể bị vi phạm.

Không cần chạy toàn bộ suite trong mọi trường hợp, nhưng phải ghi rõ phạm vi đã chạy và phần chưa chạy.

## 18. Kiểm tra bản sửa qua nhiều điều kiện

Một fix có thể giải quyết trường hợp tái hiện nhưng vẫn sai ở biên hoặc nhánh khác.

Sau retest chính, cân nhắc:
- Giá trị biên trước/sau điều kiện.
- Input hợp lệ và không hợp lệ.
- Vai trò/quyền khác nhau.
- Dữ liệu trùng và retry.
- Trạng thái trước/sau.
- Browser/device/version bị ảnh hưởng.
- Tải/concurrency nếu liên quan.
- Side effect và dữ liệu đã tồn tại.
- Backward compatibility hoặc migration.

Không mở rộng retest vô hạn. Chọn biến thể gắn với defect, thay đổi và rủi ro; phần còn lại thuộc regression hoặc test scope khác.

## 19. Bằng chứng xác nhận sau sửa

Một ghi chú retest nên có:

| Trường | Ví dụ |
|---|---|
| Defect ID | BUG-204 |
| Fix build | web 2.8.2 / service 2.8.2 |
| Environment | QA |
| Retest date | Ngày/giờ chạy theo timezone đã ghi |
| Tester | Vai trò/người thực hiện theo quy trình |
| Original scenario | Hai khách cùng giữ một ghế |
| Preconditions | Show mở, ghế AVAILABLE, hai account hợp lệ |
| Result | PASS/FAIL/BLOCKED |
| Actual observation | Một hold thành công, request còn lại bị từ chối |
| State verification | Chỉ một hold ACTIVE |
| Evidence | Request IDs, trace, screenshot đã lọc |
| Regression scope | Các test đã chạy và chưa chạy |
| Remaining risk | Giới hạn còn lại nếu có |

### 19.1. Evidence phải gắn đúng build

Ghi rõ version hoặc commit. Một ảnh chụp sau fix nhưng không có build/environment có thể không chứng minh được bản phát hành nào đã được xác nhận.

### 19.2. Không xóa bằng chứng failure cũ

Giữ liên kết đến evidence ban đầu để so sánh trước/sau. Evidence mới bổ sung kết quả retest; không ghi đè lịch sử khiến nhóm mất dấu vết.

## 20. Ví dụ hoàn chỉnh: báo lỗi và xác nhận fix cho callback trùng

### 20.1. Báo lỗi ban đầu

**Title:** [Payment] Callback cùng event ID phát hành hai vé cho một order

**Summary:** Khi provider gửi lại callback thành công với cùng event ID, hệ thống tạo thêm ticket cho order đã thanh toán.

**Environment:** QA, payment sandbox, build booking-service 2.8.1.

**Preconditions:**
- Order O-200 ở trạng thái PENDING.
- Chưa có ticket cho order.
- Event EVT-9001 có chữ ký hợp lệ.
- Test account và sandbox reference được cô lập.

**Steps:**
1. Gửi callback thành công EVT-9001.
2. Chờ workflow xử lý xong.
3. Xác minh order PAID và ticket được tạo.
4. Gửi lại nguyên callback EVT-9001.
5. Chờ workflow kết thúc.
6. Truy vấn số ticket thuộc order O-200.

**Expected:**
- Callback duplicate được xử lý idempotent.
- Order vẫn PAID.
- Chỉ có một ticket cho order.
- Không phát sinh payment logic thứ hai.

**Actual:**
- Có hai ticket cho cùng order sau lần callback thứ hai.

**Evidence:**
- Hai request/correlation IDs.
- Event ID EVT-9001.
- Build và timestamp.
- Query result đã loại bỏ dữ liệu nhạy cảm.
- Trace của hai lần xử lý.

### 20.2. Xác nhận sau sửa

Developer cung cấp build 2.8.2 và liên kết thay đổi. Tester:
1. Kiểm tra đúng build 2.8.2 trong QA.
2. Tạo order O-201 mới ở PENDING.
3. Gửi callback EVT-9002.
4. Chờ task đạt trạng thái cuối.
5. Gửi lại đúng EVT-9002.
6. Chờ xử lý duplicate.
7. Xác minh order PAID và chỉ có một payment/ticket logic.
8. Lưu evidence mới.

Nếu tất cả điều kiện đạt, ghi retest PASS cho defect gốc. Sau đó chạy regression liên quan đến callback hợp lệ, callback từ chối, amount/currency mismatch, event ID khác nhau và retry sau timeout.

## 21. Báo cáo kết quả kiểm thử và tổng hợp defect

Một báo cáo test run nên phân biệt:
- Passed: test chạy và đáp ứng expected.
- Failed: test chạy và quan sát sai lệch.
- Blocked: không thể chạy hoặc kết luận vì dependency/precondition.
- Not run: chưa thực hiện.
- Inconclusive: evidence chưa đủ.

Không gộp Blocked hoặc Not run vào Passed. Khi báo cáo defect:
- Tổng defect theo severity/priority.
- Defect mới, reopened, deferred và closed.
- Defect còn mở theo release.
- Defect có workaround.
- Defect liên quan security/data loss.
- Retest PASS/FAIL/BLOCKED.
- Regression scope và kết quả.

### 21.1. Đọc số liệu trong ngữ cảnh

Một release có ít defect mở không tự động có chất lượng cao nếu coverage thấp hoặc test bị blocked. Một release có nhiều defect được tìm thấy trong giai đoạn kiểm thử có thể phản ánh hoạt động phát hiện tốt hơn.

Cần xem cùng:
- Risk coverage.
- Test execution coverage.
- Severity distribution.
- Escaped defects.
- Reopen rate.
- Defect age.
- Failure diagnosis time.
- Tỷ lệ test flaky/blocked.

Không dùng số lượng bug đơn lẻ để xếp hạng cá nhân hoặc nhóm.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Tiêu đề “Bug không chạy” | Khó tìm và khó triage. | Nêu area, điều kiện và hành vi sai. |
| Thiếu expected result | Không có oracle để xác định defect. | Trích requirement/contract liên quan. |
| Steps mơ hồ | Người khác không tái hiện được. | Ghi preconditions, data và từng bước. |
| Đoán root cause trong report | Hướng điều tra bị lệch. | Tách observation và hypothesis. |
| Không ghi build/environment | Không biết phạm vi xảy ra. | Ghi version, config và thiết bị. |
| Severity và priority bị gộp | Quyết định xử lý thiếu nhất quán. | Đánh giá riêng tác động và urgency. |
| Đóng khi developer báo đã sửa | Chưa có bằng chứng bản fix hoạt động. | Retest trên đúng build. |
| Chỉ retest happy path | Bỏ sót boundary và nhánh liên quan. | Chọn regression theo rủi ro. |
| Chạy nhầm build | Kết luận pass/fail không đáng tin. | Xác minh build trước retest. |
| Reopen mọi regression vào ticket cũ | Mất lịch sử và phạm vi lỗi mới. | Tạo defect mới và liên kết khi behavior khác. |
| Không giữ evidence gốc | Không so sánh trước/sau. | Bảo toàn evidence theo retention. |
| Đính kèm secret/PII | Tạo rủi ro bảo mật và quyền riêng tư. | Mask và dùng dữ liệu test. |
| Gộp blocked vào pass | Báo cáo chất lượng sai. | Giữ trạng thái riêng. |

## 23. Mẫu defect report và retest record

### 23.1. Mẫu defect report

~~~text
DEFECT ID:
TITLE:

SUMMARY:
[Điều gì xảy ra, trong điều kiện nào, ảnh hưởng gì?]

ENVIRONMENT:
- Environment:
- Build / commit:
- OS / browser / device:
- Config / feature flags:

PRECONDITIONS:
- Role/account alias:
- Data state:
- Dependency state:

STEPS TO REPRODUCE:
1.
2.
3.

EXPECTED RESULT:
[Hành vi theo requirement/contract; ghi nguồn.]

ACTUAL RESULT:
[Observation cụ thể; error code/value/state.]

REPRODUCIBILITY:
[Always / frequency / attempts]

IMPACT:
[User, data, business flow, scope]

SEVERITY:
PRIORITY:
WORKAROUND:

EVIDENCE:
[Log/trace/request IDs/screenshot đã lọc dữ liệu nhạy cảm]

RELATED:
[Requirement / test case / duplicate / incident]
~~~

### 23.2. Mẫu retest record

~~~text
DEFECT ID:
FIX BUILD / COMMIT:
ENVIRONMENT:
RETEST DATE:
TESTER / ROLE:

ORIGINAL SCENARIO:
PRECONDITIONS:
STEPS EXECUTED:

EXPECTED:
ACTUAL:
RESULT: PASS / FAIL / BLOCKED / INCONCLUSIVE

STATE / SIDE EFFECT CHECK:
EVIDENCE:
REGRESSION SCOPE:
REGRESSION RESULT:
REMAINING RISK:
NEXT ACTION:
~~~

### 23.3. Checklist trước khi gửi báo lỗi

- [ ] Tiêu đề mô tả hành vi sai cụ thể.
- [ ] Có build, môi trường và cấu hình.
- [ ] Preconditions và dữ liệu có thể tạo lại.
- [ ] Steps đủ chính xác.
- [ ] Expected có nguồn căn cứ.
- [ ] Actual là observation cụ thể.
- [ ] Reproducibility có tần suất/mẫu số nếu có.
- [ ] Severity và priority được đánh giá riêng.
- [ ] Evidence liên kết đúng request/trace/build.
- [ ] Secret và dữ liệu cá nhân đã được bảo vệ.
- [ ] Đã kiểm tra duplicate hoặc issue liên quan.

### 23.4. Checklist trước khi đóng defect

- [ ] Đúng build có fix đã được xác minh.
- [ ] Retest dùng đúng preconditions và kịch bản gốc.
- [ ] Expected/actual được ghi rõ.
- [ ] State và side effect liên quan đã được kiểm tra.
- [ ] Evidence mới được lưu và liên kết.
- [ ] Regression theo rủi ro đã chạy hoặc giới hạn được ghi.
- [ ] Không còn failure gốc.
- [ ] Nếu có failure khác, đã quyết định reopen hay tạo defect mới.
- [ ] Trạng thái Closed theo đúng workflow và owner.

## 24. Bài tập thực hành

### Tình huống

Trong môi trường QA, tester phát hiện sau khi thanh toán thành công, trang lịch sử đơn đôi lúc vẫn hiển thị PENDING trong vài giây. Email xác nhận đến sau đó. Khi refresh, trạng thái thường chuyển sang PAID. Một lần khác, khách bị trừ tiền nhưng không thấy vé.

**Yêu cầu:**
1. Xác định đây có thể là một hay nhiều defect.
2. Ghi observation, expected result và các câu hỏi cần làm rõ về eventual consistency.
3. Viết tiêu đề và defect report cho trường hợp bị trừ tiền nhưng không có vé.
4. Đề xuất severity/priority dựa trên tác động.
5. Xác định evidence cần thu thập.
6. Nêu các trạng thái triage có thể xảy ra.
7. Đề xuất retest sau fix.
8. Chọn regression tests cho payment, order history, ticket issuance và notification.
9. Phân biệt khi nào reopen ticket gốc và khi nào tạo defect mới.
10. Nêu điều kiện cần có trước khi đóng defect.

### Gợi ý lời giải

Trạng thái PENDING xuất hiện trong vài giây có thể là consistency delay hợp lệ hoặc defect nếu vượt giới hạn được cam kết. Cần xác định SLA/contract cho status và thời gian cập nhật, ghi timestamp, build, order ID, payment reference và correlation ID.

Trường hợp bị trừ tiền nhưng không có vé có tác động tài chính và nghiệp vụ cao. Báo lỗi cần ghi:
- Order/payment reference đã mask.
- Thời điểm và provider response/callback.
- Trạng thái payment/order/ticket.
- Request/event/correlation IDs.
- Các bước tái hiện và tần suất.
- Expected: sau payment success, workflow phát hành vé theo contract hoặc có trạng thái xử lý/compensation rõ.

Retest cần dùng build có fix và sandbox reference mới, kiểm tra callback hợp lệ, callback duplicate, timeout, retry, amount mismatch và worker failure. Regression cần bao gồm trạng thái lịch sử đơn, phát hành vé, notification và idempotency. Nếu failure gốc vẫn còn thì reopen; nếu fix đã giải quyết nhưng tạo failure khác, tạo defect mới và liên kết.

## 25. Ghi nhớ

**Báo lỗi tốt biến một quan sát thành thông tin có thể tái hiện, ưu tiên và xác nhận.** Hãy tách expected result khỏi actual result, ghi build/môi trường/dữ liệu, mô tả các bước chính xác và cung cấp evidence an toàn. Severity phản ánh mức tác động; priority phản ánh mức khẩn cấp xử lý. Triage xác định đúng loại issue và owner.

Khi developer đưa bản sửa, Resolved chưa tự động có nghĩa Closed. Retest phải chạy lại kịch bản gốc trên đúng build và preconditions, kiểm tra state/side effect và lưu evidence. Regression mở rộng theo rủi ro để tìm ảnh hưởng ngoài dự kiến. Nếu lỗi gốc còn tồn tại thì reopen; nếu xuất hiện behavior sai khác, tạo defect mới và liên kết.

Trước khi đóng một báo lỗi, hãy hỏi: **“Người khác có thể tái hiện vấn đề từ báo cáo này, xác nhận bản sửa trên đúng build và hiểu rõ phần regression nào đã hoặc chưa được kiểm tra không?”**
