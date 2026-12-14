# Tên, định danh và khả năng truy vết của ca kiểm thử

> **Chương:** Ca kiểm thử và bộ kiểm  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao một ca kiểm thử cần tên, định danh và liên kết rõ ràng?

Một nhóm kiểm thử hệ thống đặt vé xem phim có hàng trăm ca kiểm thử. Trong buổi triage, một người nói: “Test giữ ghế lỗi ở lần chạy hôm qua.” Người khác hỏi: “Test nào? Có phải test hai khách cùng chọn ghế cuối cùng không? Hay test giữ ghế hết hạn?” Nhóm tìm thấy nhiều trường hợp có tên gần giống nhau, một số test chỉ được gọi là Test 01, Test 02, và defect không liên kết đến ca kiểm thử đã phát hiện nó.

Khi không nhận diện được chính xác ca kiểm thử:
- Nhóm khó xác định test nào đã chạy trên build nào.
- Một defect có thể bị gán nhầm cho test khác.
- Yêu cầu quan trọng không có bằng chứng rõ ràng.
- Test bị trùng lặp hoặc bị bỏ quên khi thay đổi.
- Người mới khó hiểu mục đích và phạm vi của bộ kiểm.
- Báo cáo coverage có thể đếm sai hoặc tạo cảm giác đầy đủ giả.

**Tên ca kiểm thử** giúp con người hiểu nhanh mục đích của ca. **Định danh (ID)** giúp tham chiếu duy nhất và ổn định tới ca đó. **Khả năng truy vết (traceability)** nối ca kiểm thử với yêu cầu, rủi ro, dữ liệu, lượt chạy, defect và quyết định liên quan.

Ba yếu tố này hỗ trợ nhau nhưng không thay thế nhau. Tên dễ hiểu không bảo đảm duy nhất; ID duy nhất không giải thích mục đích; ID và tên tốt cũng chưa tạo traceability nếu thiếu liên kết với test basis và bằng chứng thực thi.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt test case, test scenario, test procedure, test suite, test run và test result.
- Đặt tên ca kiểm thử ngắn gọn, có ý nghĩa và nhất quán.
- Thiết kế ID duy nhất, ổn định, không phụ thuộc trạng thái hoặc thông tin dễ thay đổi.
- Ghi các trường thông tin cần thiết để người khác hiểu, thực thi và bảo trì test.
- Truy vết hai chiều giữa requirement, acceptance criteria, risk, test case, defect và build.
- Phân biệt ID của ca kiểm thử với ID của từng lần thực thi.
- Đánh giá coverage bằng mẫu số rõ ràng và nhận diện khoảng trống truy vết.
- Quản lý thay đổi, phiên bản, test trùng lặp và ca kiểm thử hết hiệu lực.

## 2. Phân biệt các đối tượng cần được nhận diện

Trong một quy trình kiểm thử, nhiều đối tượng có quan hệ nhưng không đồng nghĩa.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| **Requirement** | Yêu cầu hoặc quy tắc cần được đáp ứng. | Một ghế không có hai lượt giữ còn hiệu lực cùng lúc. |
| **Test condition** | Khía cạnh/tình huống cần kiểm tra. | Khách thứ hai yêu cầu ghế đang được khách thứ nhất giữ. |
| **Test scenario** | Mô tả ở mức cao một luồng hoặc tình huống kiểm thử. | Hai khách cạnh tranh giữ ghế cuối cùng. |
| **Test case** | Bộ điều kiện, dữ liệu, bước và kết quả mong đợi đủ cụ thể để thực hiện/đánh giá. | Tạo ghế A12 trống, gửi hai yêu cầu đồng thời và đối chiếu trạng thái cuối. |
| **Test procedure** | Hướng dẫn trình tự thực hiện một hoặc nhiều test case. | Đăng nhập, tạo suất chiếu, đặt dữ liệu, chạy request và thu log. |
| **Test suite** | Nhóm test case được tổ chức theo mục đích hoặc phạm vi. | Bộ regression cho quy trình giữ ghế. |
| **Test run / execution** | Một lần thực thi một ca hoặc một suite trên build/môi trường cụ thể. | Chạy TC-HOLD-014 trên build 2.8.1 ở staging. |
| **Test result** | Kết quả của một lần thực thi. | Pass, fail, blocked hoặc not run theo quy ước. |
| **Defect** | Vấn đề trong sản phẩm hoặc hiện vật cần được xử lý. | Hai request cùng tạo lượt giữ hợp lệ cho A12. |

### 2.1. Vì sao cần phân biệt?

Một test case có thể được thực thi nhiều lần:
- Trên nhiều build.
- Trên nhiều trình duyệt/thiết bị.
- Với dữ liệu khác nhau.
- Bởi nhiều người hoặc nhiều agent tự động.
- Trong nhiều test cycle.

Do đó, **ID của test case không nên bị thay đổi mỗi lần chạy**. Mỗi lần chạy cần có execution/run ID riêng để giữ lịch sử và bằng chứng.

Tương tự, một test suite có thể chứa nhiều test case; suite có thể được sắp xếp lại mà không làm thay đổi định danh của từng case.

## 3. Đặc điểm của tên ca kiểm thử tốt

Tên cần giúp người đọc hiểu nhanh **đối tượng/hành vi và điều kiện quan trọng**. Không nên viết tên thành cả một quy trình dài hoặc chỉ ghi một từ chung chung.

### 3.1. Cấu trúc gợi ý

Có thể dùng cấu trúc:

**[Hành động/đối tượng] + [điều kiện quan trọng] + [kết quả hoặc mục đích cần xác minh]**

Ví dụ:

| Tên yếu | Tên tốt hơn |
|---|---|
| Test giữ ghế | Từ chối giữ ghế đang được khách khác giữ hợp lệ |
| Test 01 | Không tạo hai lượt giữ khi hai khách yêu cầu cùng ghế đồng thời |
| Test timeout | Không phát hành vé trùng khi callback thanh toán được gửi lại |
| Kiểm tra lỗi | Hiển thị hướng dẫn sửa khi email không đúng định dạng |
| Test quyền | Từ chối nhân viên quầy truy cập đơn ngoài phạm vi được cấp |

Tên tốt không nhất thiết phải theo đúng một mẫu ngữ pháp duy nhất. Điều quan trọng là nhất quán, có ý nghĩa và không gây hiểu nhầm.

### 3.2. Tên mô tả mục đích, không mô tả kết quả thực tế

Không đặt tên:
- “Test pass”.
- “Lỗi thanh toán”.
- “Đã fix giữ ghế”.
- “Build 2.8.1 test”.
- “Test của An”.

Những nội dung này mô tả kết quả, trạng thái, phiên bản hoặc người thực hiện. Chúng có thể thay đổi theo lần chạy. Tên nên mô tả hành vi cần kiểm tra, ví dụ “Không tạo giao dịch thứ hai khi gửi lại cùng yêu cầu thanh toán”.

### 3.3. Tên nên ổn định theo thời gian

Nếu thay đổi nhỏ về câu chữ hoặc trạng thái test khiến tên phải đổi thường xuyên, việc tìm kiếm và báo cáo sẽ khó hơn. Chỉ đổi tên khi ý nghĩa/phạm vi của ca thực sự thay đổi, và ghi lại thay đổi theo quy trình quản lý test.

Tránh nhúng vào tên:
- Ngày chạy.
- Người chạy.
- Build/version.
- Trạng thái pass/fail.
- Severity của defect hiện tại.
- Môi trường tạm thời.
- Số thứ tự có thể bị thay đổi khi sắp xếp.

Các thông tin này nên là metadata riêng.

## 4. Thiết kế ID duy nhất cho test case

**Test case ID** là định danh được dùng để tham chiếu một ca kiểm thử xuyên suốt vòng đời của nó.

Một ID tốt thường có các thuộc tính:

1. **Duy nhất:** không trùng với ca khác trong phạm vi quy định.
2. **Ổn định:** không đổi chỉ vì tên, priority, owner hoặc vị trí trong suite thay đổi.
3. **Ngắn gọn:** thuận tiện cho ticket, log, báo cáo và trao đổi.
4. **Có thể tham chiếu:** công cụ, tài liệu và con người dùng được cùng một ID.
5. **Không tái sử dụng:** ID đã nghỉ hưu không cấp cho ca mới.
6. **Có phạm vi quản lý:** biết hệ thống/module hoặc repository nào sở hữu ID.

### 4.1. Ví dụ một quy ước ID

Nhóm có thể chọn dạng:

~~~text
TC-[DOMAIN]-[NUMBER]
~~~

Ví dụ:
- TC-HOLD-014
- TC-PAY-021
- TC-AUTH-008
- TC-REPORT-006

Trong đó:
- TC biểu thị test case.
- HOLD/PAY/AUTH/REPORT là mã miền nghiệp vụ hoặc nhóm chức năng.
- NUMBER là số duy nhất trong namespace đã quy định.

Đây chỉ là quy ước minh họa. Dự án có thể dùng UUID, ID do công cụ sinh hoặc mã theo cấu trúc khác. Điều quan trọng là quy tắc được thống nhất và không tạo xung đột.

### 4.2. ID có ngữ nghĩa hay ID thuần?

| Cách | Ưu điểm | Rủi ro |
|---|---|---|
| ID có tiền tố miền, ví dụ TC-HOLD-014 | Dễ nhận biết nhóm chức năng bằng mắt. | Nếu module đổi tên hoặc tái cấu trúc, tiền tố có thể lỗi thời. |
| ID tuần tự, ví dụ TC-00142 | Đơn giản, ổn định, ít phụ thuộc taxonomy. | Không thể suy ra mục đích nếu không tra cứu metadata. |
| UUID hoặc ID do hệ thống sinh | Duy nhất trên phạm vi rộng, thuận lợi tích hợp. | Khó đọc và trao đổi thủ công. |

Có thể kết hợp: một ID ổn định do hệ thống cấp và một mã hiển thị ngắn. Nếu dùng tiền tố miền, hãy xem đó là namespace nhận diện ban đầu, không phải mô tả đầy đủ cấu trúc hiện tại.

### 4.3. Không nhúng metadata dễ thay đổi vào ID

Không nên tạo ID kiểu:
- TC-HIGH-OPEN-HOLD-014.
- TC-QA-AN-2026-12-14-01.
- TC-BUILD-281-PASS-014.

Priority, status, owner, ngày chạy và build có thể đổi. Nếu chúng nằm trong ID, mỗi lần cập nhật sẽ khiến liên kết cũ bị hỏng hoặc phải đổi ID.

Dùng trường riêng:
- Priority: High.
- Status: Active.
- Owner: QA team.
- Build: 2.8.1.
- Execution date: thời điểm chạy.
- Environment: staging.

### 4.4. Phạm vi duy nhất và không tái sử dụng

Trước khi cấp ID, nhóm cần xác định namespace:
- Duy nhất trong một project?
- Duy nhất trong module?
- Duy nhất trên toàn tổ chức?
- Có tích hợp với công cụ quản lý test/issue không?

Nếu test bị xóa hoặc nghỉ hưu, giữ record lịch sử và đánh dấu trạng thái retired/deprecated theo quy trình. Không tái sử dụng ID đó cho một ca khác, vì defect, report hoặc audit cũ có thể trỏ nhầm sang nội dung mới.

## 5. Phân biệt tên, ID và các trường metadata

Một test case có thể có tên rõ và ID ổn định, nhưng vẫn cần metadata để lọc, quản lý và thực thi.

| Trường | Mục đích | Ví dụ |
|---|---|---|
| Test case ID | Tham chiếu duy nhất, ổn định. | TC-HOLD-014 |
| Name | Mô tả hành vi cần kiểm tra. | Từ chối giữ ghế đang được khách khác giữ hợp lệ |
| Objective | Vì sao cần test. | Xác minh tính duy nhất của lượt giữ ghế. |
| Requirement links | Yêu cầu/tiêu chí được kiểm tra. | REQ-HOLD-02, AC-HOLD-02 |
| Risk links | Failure/rủi ro liên quan. | RISK-BOOK-03 |
| Level/type | Cấp độ và loại test. | Integration, functional, concurrency |
| Priority | Thứ tự ưu tiên theo bối cảnh. | High |
| Preconditions | Trạng thái cần có trước khi chạy. | A12 đang HELD và chưa hết hạn. |
| Test data | Dữ liệu đầu vào/fixture. | H1, H2, show-2026-12-20, seat A12 |
| Steps/procedure | Các thao tác hoặc request cần thực hiện. | Gửi yêu cầu giữ ghế từ H2. |
| Expected result | Kết quả cần quan sát. | H2 bị từ chối; hold H1 vẫn còn hiệu lực. |
| Environment | Điều kiện thực thi. | Staging, database test, API version. |
| Automation reference | Script/job liên quan nếu có. | pipeline suite hoặc repository path |
| Owner | Người/nhóm bảo trì. | Booking QA |
| Status | Vòng đời của test case. | Draft, Active, Deprecated, Retired |
| Version/change history | Lịch sử sửa nội dung. | Cập nhật sau CR-HOLD-08 |

Không phải mọi công cụ đều có đủ trường. Nếu công cụ giới hạn, có thể lưu metadata trong liên kết hoặc tài liệu có kiểm soát, miễn là không làm mất khả năng truy vết.

## 6. Phân biệt test case ID và execution ID

Đây là điểm dễ gây nhầm khi báo cáo.

- **Test case ID:** nhận diện định nghĩa kiểm thử, ví dụ TC-HOLD-014.
- **Execution ID / Test run ID:** nhận diện một lần thực thi, ví dụ RUN-2026-1214-037.
- **Build ID:** phiên bản sản phẩm được thử, ví dụ build 2.8.1+abc123.
- **Environment ID:** môi trường/cấu hình được dùng, ví dụ staging-eu hoặc staging-vn.
- **Defect ID:** vấn đề được ghi nhận, ví dụ BUG-4821.

Một test case có thể có nhiều execution:

| Test case | Execution | Build | Environment | Result |
|---|---|---|---|---|
| TC-HOLD-014 | RUN-037 | 2.8.0 | Staging | Fail |
| TC-HOLD-014 | RUN-052 | 2.8.1 | Staging | Pass |
| TC-HOLD-014 | RUN-061 | 2.8.1 | Pre-production | Pass |

Nếu nhóm chỉ lưu một trạng thái “Pass” trên test case và ghi đè kết quả cũ, lịch sử failure và bằng chứng retest sẽ mất. Giữ riêng định nghĩa test và từng lần thực thi.

## 7. Cấu trúc nội dung của một test case có thể truy vết

Một test case nên đủ thông tin để người khác hiểu mục đích, chuẩn bị đúng điều kiện và đánh giá kết quả nhất quán.

### 7.1. Các phần chính

1. **Identity:** ID, tên, mục tiêu và trạng thái.
2. **Traceability:** requirement, acceptance criteria, risk hoặc change liên quan.
3. **Scope:** cấp độ, loại test, component/system và phạm vi ngoài.
4. **Preconditions:** trạng thái hệ thống, tài khoản, quyền và dependency.
5. **Data:** input, fixture, giá trị biên và dữ liệu cần reset.
6. **Procedure:** bước thao tác hoặc request.
7. **Expected result:** kết quả theo từng bước hoặc kết quả cuối.
8. **Oracle/evidence:** căn cứ so sánh và cách thu bằng chứng.
9. **Execution context:** build, môi trường, config và execution ID.
10. **Maintenance:** owner, version, ngày review và lịch sử thay đổi.

### 7.2. Mẫu test case

~~~yaml
testCaseId: TC-HOLD-014
name: Tu choi giu ghe dang duoc khach khac giu hop le
objective: Xac minh mot ghe khong co hai luot giu con hieu luc
traceability:
  requirements:
    - REQ-HOLD-02
  acceptanceCriteria:
    - AC-HOLD-02
  risks:
    - RISK-BOOK-03
scope:
  level: integration
  type:
    - functional
    - concurrency
preconditions:
  - Ghe A12 dang duoc H1 giu va chua het han
data:
  seat: A12
  firstCustomer: H1
  secondCustomer: H2
steps:
  - H2 gui yeu cau giu ghe A12
expected:
  - H2 khong nhan duoc luot giu thanh cong
  - Luot giu cua H1 van con hieu luc
  - Khong ton tai hai luot giu hop le cho A12
oracle:
  - Booking API contract
  - Quy tac duy nhat trong du lieu hold
status: Active
owner: Booking QA
~~~

Đây là mẫu minh họa, không phải schema bắt buộc của mọi công cụ. Nội dung thật cần dùng encoding/ngôn ngữ thống nhất và có thể liên kết tới tài liệu gốc.

### 7.3. Expected result phải cụ thể

Tránh:
- “Hệ thống hoạt động đúng.”
- “Hiển thị lỗi.”
- “Không bị trùng.”
- “Kết quả như mong muốn.”

Nên nêu:
- Response/status/mã lỗi theo contract.
- Trạng thái bản ghi trước và sau.
- Invariant cần duy trì.
- Side effect được phép hoặc không được phép.
- Dữ liệu hoặc thông báo người dùng cần quan sát.

Ví dụ “H2 bị từ chối” chưa đủ nếu hệ thống vẫn tạo một hold record thứ hai. Khi rủi ro liên quan tính duy nhất, expected result cần kiểm tra cả response và trạng thái cuối.

## 8. Truy vết là gì và vì sao cần hai chiều?

**Traceability** là khả năng liên kết một hiện vật với nguồn gốc, mục tiêu, hiện vật phụ thuộc và bằng chứng liên quan.

Trong kiểm thử, thường cần hai chiều:

- **Forward traceability:** từ yêu cầu/rủi ro đến test case, suite và execution để biết yêu cầu đã có bằng chứng chưa.
- **Backward traceability:** từ test case/finding/result trở về requirement, risk hoặc mục đích để biết test có căn cứ và có còn cần thiết không.

~~~mermaid
flowchart LR
    R["Requirement / Acceptance Criteria"] --> C["Test Condition / Scenario"]
    K["Risk"] --> C
    C --> T["Test Case ID"]
    T --> S["Test Suite"]
    T --> X["Execution / Run"]
    X --> E["Evidence / Result"]
    X --> D["Defect"]
    D --> T
    CH["Change Request"] --> R
    CH --> T
~~~

Một requirement có thể liên kết nhiều test case; một test case cũng có thể kiểm tra nhiều requirement hoặc risk. Đây là quan hệ nhiều-nhiều, không phải luôn một-một.

### 8.1. Forward traceability

Ví dụ:
- REQ-HOLD-02 có các test TC-HOLD-014, TC-HOLD-015 và TC-HOLD-019.
- TC-HOLD-014 nằm trong suite ST-HOLD-REGRESSION.
- Các execution RUN-037 và RUN-052 ghi kết quả trên hai build.
- RUN-037 liên kết BUG-4821.

Người quản lý có thể xác định yêu cầu đã được kiểm tra chưa, test nào chưa chạy và failure nào đang ảnh hưởng.

### 8.2. Backward traceability

Từ TC-HOLD-014, người đọc cần biết:
- Vì sao test tồn tại?
- Requirement/acceptance criteria nào cần bằng chứng?
- Risk nào được giảm thiểu?
- Oracle lấy từ quy tắc/hợp đồng nào?
- Test có còn đúng sau thay đổi không?

Nếu không tìm được test basis, có thể test đã lỗi thời, trùng lặp hoặc đang kiểm tra một giả định chưa được phê duyệt.

## 9. Ma trận truy vết requirement–risk–test

Ma trận là một cách trình bày phổ biến; hệ thống quản lý test có thể lưu các liên kết tương đương dưới dạng graph hoặc quan hệ dữ liệu.

Ví dụ:

| Requirement / AC | Risk | Test case | Level/type | Suite | Trạng thái bằng chứng |
|---|---|---|---|---|---|
| REQ-HOLD-01: giữ ghế theo thời hạn | Ghế bị giữ quá lâu | TC-HOLD-010, TC-HOLD-011 | Unit, integration | ST-HOLD-CORE | TC-HOLD-010 pass; TC-HOLD-011 chưa chạy |
| REQ-HOLD-02: không giữ trùng | Bán trùng ghế | TC-HOLD-014, TC-HOLD-015 | Integration, system | ST-HOLD-REGRESSION | Một fail, một pass |
| REQ-PAY-03: retry không thu tiền trùng | Thu tiền hai lần | TC-PAY-021, TC-PAY-022 | Integration, system | ST-PAY-CRITICAL | TC-PAY-022 blocked |
| REQ-AUTH-04: chỉ chủ đơn được xem | Rò rỉ dữ liệu | TC-AUTH-008 | API/system security | ST-AUTH | Pass trên build đã ghi |
| REQ-UX-05: trạng thái giữ chỗ rõ ràng | Khách tưởng đã mua vé | TC-UX-003 | Acceptance/usability | ST-USER-JOURNEY | Finding cần đánh giá lại |

Ma trận này cho thấy:
- Có requirement đã có test nhưng chưa đủ kết quả.
- Một số risk có thể liên quan nhiều test.
- Một test có thể nằm trong nhiều suite theo mục đích.
- Status cần gắn với execution cụ thể, không chỉ với test case định nghĩa.

## 10. Truy vết từ test case đến defect và bằng chứng

Khi test fail, defect cần tham chiếu đúng execution và test case.

Ví dụ:
- Test case: TC-HOLD-014.
- Execution: RUN-2026-1214-037.
- Build: 2.8.0+abc123.
- Environment: staging.
- Result: Fail.
- Defect: BUG-4821.
- Evidence: hai request ID, timestamp, response và trạng thái DB.
- Requirement: REQ-HOLD-02.
- Risk: RISK-BOOK-03.

Khi defect được sửa:
- Giữ nguyên test case ID nếu mục đích và nội dung test vẫn là cùng một ca.
- Tạo execution mới cho confirmation/retest.
- Ghi build mới và liên kết defect đã sửa.
- Chạy regression theo vùng ảnh hưởng.
- Không ghi đè lần chạy fail ban đầu.

### 10.1. Một test fail không nhất thiết luôn là defect sản phẩm

Cần triage:
- Test case có đúng và cập nhật không?
- Build/môi trường/dữ liệu có đúng?
- Expected result có căn cứ không?
- Failure có thể do dependency hoặc môi trường?
- Có tái hiện được không?
- Có vi phạm requirement/risk thực sự không?

Nếu test sai, sửa test có kiểm soát và ghi lý do. Nếu sản phẩm sai, tạo defect. Nếu môi trường chặn, đánh dấu blocked. Traceability giúp tránh gán lỗi sai đối tượng.

## 11. Tổ chức test suite mà không làm mất ID của test case

Một **test suite** là nhóm ca kiểm thử được tổ chức theo mục tiêu, phạm vi, cấp độ, loại hoặc lượt chạy.

Ví dụ:
- ST-HOLD-CORE: các test cốt lõi cho giữ ghế.
- ST-PAY-REGRESSION: regression cho thanh toán.
- ST-SECURITY-API: kiểm tra quyền truy cập API.
- ST-RELEASE-SMOKE: smoke test trước/sau deploy.
- ST-USER-ACCEPTANCE: kịch bản nghiệm thu người dùng.

Một test case có thể thuộc nhiều suite. Không tạo bản sao test case chỉ vì cần đưa nó vào suite khác; dùng liên kết/thành viên suite.

### 11.1. Suite ID và Test case ID khác nhau

Ví dụ:
- Suite: ST-HOLD-REGRESSION.
- Test case: TC-HOLD-014.
- Execution: RUN-052.

Suite có thể được tái cấu trúc, đổi tên hoặc thêm/bớt thành viên. Test case ID nên giữ ổn định nếu định nghĩa test không thay đổi về bản chất.

### 11.2. Suite cần mô tả mục đích và quy tắc chọn

Mỗi suite nên nêu:
- Mục đích.
- Phạm vi và phần loại trừ.
- Điều kiện vào/ra.
- Thành viên hoặc tiêu chí truy vấn thành viên.
- Thứ tự/dependency nếu có.
- Môi trường và dữ liệu yêu cầu.
- Người sở hữu và tần suất review.

Tránh suite có tên chung như “All tests” nhưng không có định nghĩa rõ về nội dung và thời điểm cập nhật.

## 12. Định danh test parameterized và dữ liệu biến thể

Một test case có thể dùng nhiều bộ dữ liệu. Cần quyết định khi nào các bộ dữ liệu là các biến thể của cùng một ca và khi nào chúng đại diện cho mục tiêu kiểm tra khác nhau.

### 12.1. Một định nghĩa, nhiều data row

Ví dụ test giới hạn số vé từ 1 đến 6:

| Case ID | Data set | Input | Expected |
|---|---|---:|---|
| TC-QTY-006 | D01 | 1 | Chấp nhận |
| TC-QTY-006 | D02 | 6 | Chấp nhận |
| TC-QTY-006 | D03 | 0 | Từ chối |
| TC-QTY-006 | D04 | 7 | Từ chối |

Nếu các hàng dữ liệu kiểm tra cùng một quy tắc và cấu trúc test, có thể dùng một test case parameterized với data row ID riêng. Mỗi lần thực thi cần lưu cả case ID và data row ID.

### 12.2. Khi nào nên tách test case?

Tách thành ID riêng khi:
- Mục tiêu/requirement khác nhau.
- Điều kiện trước và oracle khác đáng kể.
- Quy trình thực hiện khác.
- Mức rủi ro hoặc quyền sở hữu khác.
- Cần báo cáo pass/fail độc lập cho quyết định phát hành.
- Một biến thể cần được bảo trì hoặc lên lịch riêng.

Không tách chỉ vì một giá trị input khác nếu các biến thể có cùng mục đích và cấu trúc; nhưng cũng không gom những hành vi khác nhau vào một ca khiến kết quả không thể đánh giá rõ.

## 13. Đặt tên và ID theo cấp độ, loại và miền nghiệp vụ

ID có thể phản ánh miền chức năng để dễ tìm kiếm. Cấp độ và loại nên được lưu thành metadata hoặc tag nếu chúng có thể thay đổi theo cách tổ chức test.

Ví dụ một test case có thể:
- Ban đầu được chạy thủ công ở cấp integration.
- Sau đó được tự động hóa qua API.
- Được đưa vào suite regression và release gate.

Nếu ID nhúng “MANUAL-INTEGRATION”, việc tự động hóa sẽ khiến ID không còn đúng. Vì vậy, ưu tiên ID ổn định; metadata mô tả cách chạy hiện tại.

### 13.1. Quy tắc đặt tên nhất quán

Một quy ước thực tế có thể:
- Dùng danh từ/hành động cụ thể.
- Nêu điều kiện phân biệt.
- Nêu kết quả cần xác minh nếu giúp giảm mơ hồ.
- Dùng một thuật ngữ thống nhất cho trạng thái nghiệp vụ.
- Tránh viết tắt không phổ biến.
- Tránh chứa thông tin cá nhân, secret hoặc dữ liệu thật.
- Giữ tên ngắn vừa đủ để đọc trên dashboard.

Ví dụ:
- “Từ chối giữ ghế đã bán”.
- “Giải phóng ghế sau khi lượt giữ hết hạn”.
- “Không tạo giao dịch thứ hai khi callback được gửi lặp”.
- “Chỉ chủ đơn được xem chi tiết vé”.
- “Thông báo rõ trạng thái thanh toán đang chờ xác nhận”.

## 14. Quản lý vòng đời và thay đổi test case

Test case cũng là tài sản cần bảo trì. Khi sản phẩm và yêu cầu thay đổi, nội dung test có thể cần sửa, thay thế hoặc nghỉ hưu.

### 14.1. Trạng thái vòng đời gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang soạn, chưa được duyệt để dùng chính thức. |
| Review | Đang được kiểm tra nội dung, oracle và truy vết. |
| Active | Được chấp nhận để thực thi. |
| Deprecated | Không khuyến nghị dùng; có thể còn giữ để chuyển đổi. |
| Retired | Không còn nằm trong phạm vi chạy hiện hành; lịch sử vẫn được giữ. |
| Blocked | Không thể thực thi do điều kiện cụ thể; đây thường là trạng thái execution hơn là trạng thái định nghĩa test. |

Nên phân biệt trạng thái định nghĩa test với trạng thái từng lần chạy. Một test case có thể Active nhưng execution gần nhất Blocked.

### 14.2. Khi nào giữ ID, khi nào tạo ID mới?

**Giữ ID** khi:
- Sửa câu chữ nhưng mục đích test không đổi.
- Cập nhật dữ liệu hoặc bước để phù hợp implementation mới.
- Bổ sung evidence hoặc metadata.
- Thay đổi cách thực thi nhưng vẫn xác minh cùng hành vi và oracle.

**Cân nhắc tạo ID mới** khi:
- Mục tiêu kiểm tra thay đổi đáng kể.
- Requirement/oracle mới làm test trở thành một ca khác.
- Tách một test quá lớn thành các ca độc lập có thể báo cáo riêng.
- Gộp các ca trùng lặp theo quy trình có lưu liên kết và lịch sử.

Không xóa dấu vết ID cũ. Nếu thay thế, ghi quan hệ superseded-by hoặc merged-into theo khả năng của công cụ.

### 14.3. Version và lịch sử thay đổi

Mỗi thay đổi quan trọng nên ghi:
- Ai thay đổi và khi nào.
- Lý do/change ID.
- Nội dung trước/sau hoặc mô tả thay đổi.
- Requirement/risk/test suite bị ảnh hưởng.
- Test cần chạy lại.
- Người review/phê duyệt nếu quy trình yêu cầu.

Một ca kiểm thử đã chạy trên build cũ phải giữ nội dung hoặc phiên bản tương ứng để có thể hiểu lịch sử kết quả.

## 15. Truy vết khi tự động hóa test

Khi một test case được tự động hóa, cần liên kết:
- Test case ID.
- Automation script/test method ID hoặc path.
- Pipeline/job/suite.
- Data fixture hoặc parameter set.
- Build, commit và môi trường.
- Execution ID và kết quả.
- Defect phát sinh.

Không đồng nhất tên hàm test trong code với test case ID nếu mapping chưa được quản lý. Refactor hoặc đổi tên method có thể làm mất liên kết trong báo cáo.

### 15.1. Ví dụ mapping

| Test case ID | Automation reference | Suite/job |
|---|---|---|
| TC-HOLD-014 | booking/hold/concurrency.spec | booking-integration |
| TC-PAY-021 | payment/idempotency.spec | payment-regression |
| TC-AUTH-008 | auth/order-access.spec | api-security |

Nếu script bị xóa hoặc đổi tên, cập nhật mapping và kiểm tra test case vẫn có thể thực thi bằng phương pháp khác nếu cần.

### 15.2. Manual và automated dùng chung ID khi nào?

Nếu manual và automated kiểm tra cùng một mục tiêu, điều kiện và oracle, có thể cùng tham chiếu một test case ID, nhưng cần phân biệt execution method. Nếu hai cách thực thi kiểm tra phạm vi hoặc oracle khác nhau, nên tách test case hoặc mô tả rõ biến thể.

Không nên tạo một ID mới chỉ vì chuyển từ manual sang automation nếu nội dung kiểm thử không thay đổi về bản chất.

## 16. Đo coverage từ traceability

Coverage là chỉ số hữu ích nếu định nghĩa và mẫu số rõ. Có thể đo nhiều loại:

- Requirement coverage.
- Acceptance criteria coverage.
- Risk coverage.
- Test design coverage.
- Test execution coverage.
- Automation coverage.
- Defect-to-test traceability.

### 16.1. Ví dụ công thức

Một định nghĩa có thể dùng:

$$
\text{Requirement trace coverage} =
\frac{\text{Số requirement trong phạm vi có ít nhất một test case liên kết}}{\text{Tổng requirement trong phạm vi}} \times 100\%
$$

Ví dụ có 20 requirement trong phạm vi; 18 requirement có ít nhất một test case liên kết. Requirement trace coverage là 90%.

Con số này **không** có nghĩa 90% yêu cầu đã được thực thi hoặc đạt. Báo cáo nên tách:
- Có test được thiết kế.
- Có test đã thực thi.
- Có test pass.
- Có defect/finding.
- Có rủi ro chưa được kiểm tra.

### 16.2. Coverage theo risk

Một risk có thể cần nhiều test case và nhiều loại bằng chứng. Ví dụ risk bán trùng ghế có thể cần:
- Unit test trạng thái.
- Integration test concurrency.
- System test hành trình hai khách.
- Kiểm tra dữ liệu cuối.
- Operational monitoring cho bất thường.

Một liên kết tới một test case chưa chứng minh risk đã được kiểm soát. Cần đánh giá chất lượng và trạng thái bằng chứng.

### 16.3. Tránh tối ưu chỉ số giả

Không nên:
- Tăng số lượng test bằng cách tách vụn mà không tăng giá trị bằng chứng.
- Xóa requirement khỏi mẫu số để coverage tăng.
- Gắn một test chung vào nhiều requirement mà không có expected result phù hợp.
- Tính blocked/not run là executed pass.
- Coi automation coverage là requirement coverage.

Mỗi báo cáo cần nêu phạm vi, định nghĩa, trạng thái và giới hạn.

## 17. Công cụ và quy tắc quản trị ID

Công cụ quản lý test có thể hỗ trợ:
- Cấp ID tự động.
- Tìm kiếm theo ID, tên, tag và requirement.
- Liên kết test với issue/requirement/defect.
- Lưu lịch sử sửa đổi.
- Tổ chức suite và execution.
- Xuất báo cáo traceability/coverage.
- Đồng bộ với pipeline automation.

Dù dùng spreadsheet, test management platform hay issue tracker, nhóm cần quy tắc thống nhất.

### 17.1. Quy tắc quản trị tối thiểu

- Một nơi có thẩm quyền cấp ID.
- Không trùng và không tái sử dụng ID đã nghỉ hưu.
- Tên và metadata theo quy ước.
- Mỗi test Active có owner hoặc nhóm bảo trì.
- Requirement/risk link được review.
- Thay đổi test có lịch sử.
- Execution lưu build, môi trường, data và kết quả.
- Defect liên kết tới execution/test case.
- Test không còn hiệu lực được deprecated/retired có lý do.

### 17.2. Review chất lượng test case

Trước khi đưa Active, người review có thể hỏi:
- ID đã duy nhất chưa?
- Tên có nói đúng mục đích không?
- Test có test basis và risk link không?
- Preconditions/data có đủ và có thể tái tạo?
- Steps có thể thực hiện nhất quán?
- Expected result có oracle cụ thể?
- Phạm vi có trùng với test khác không?
- Test có thể chạy độc lập hay cần dependency?
- Cách lưu evidence và xử lý failure đã rõ?

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Dùng tên “Test 01”, “Test login” | Không phân biệt được mục đích và điều kiện. | Đặt tên theo hành vi và điều kiện cần xác minh. |
| Dùng ID thay đổi theo priority/status/build | Liên kết cũ bị hỏng khi metadata đổi. | ID ổn định; metadata lưu riêng. |
| Tái sử dụng ID đã xóa | Lịch sử defect/report trỏ nhầm ca mới. | Giữ ID cũ ở trạng thái retired. |
| Nhầm test case ID với execution ID | Ghi đè lịch sử chạy và mất bằng chứng. | Tách định nghĩa test và từng lần chạy. |
| Một test case gom quá nhiều mục tiêu | Fail không rõ nguyên nhân, coverage khó đánh giá. | Tách theo mục tiêu/oracle độc lập. |
| Tạo test trùng chỉ để đưa vào suite khác | Bảo trì nhiều bản sao, kết quả lệch nhau. | Dùng suite membership/link. |
| Không liên kết test với requirement/risk | Không biết test tồn tại để chứng minh điều gì. | Duy trì traceability hai chiều. |
| Chỉ liên kết requirement, không ghi execution | Có test trên giấy nhưng không có bằng chứng đã chạy. | Liên kết run, build, environment và result. |
| Đổi test nhưng không lưu version/history | Không giải thích được kết quả cũ. | Ghi change history và giữ snapshot/phiên bản. |
| Gắn mọi warning/defect vào test gần nhất | Mất khả năng điều tra và báo cáo đúng. | Liên kết defect với execution thực sự phát hiện nó. |

## 19. Bài tập thực hành

### Tình huống

Một nhóm xây dựng chức năng đăng nhập và đặt vé. Danh sách hiện tại có:
- Test 1: Login.
- Test 2: Login lỗi.
- Test 3: Đặt vé.
- Test 4: Thanh toán.
- Test 5: Giữ ghế.

Không có ID theo quy ước, không có liên kết requirement, không lưu build của lần chạy. Một defect “khách có thể xem đơn của người khác” được phát hiện nhưng không rõ test nào đã chạy.

**Yêu cầu:**

1. Đề xuất quy tắc ID và cách đặt tên cho năm test hiện có.
2. Bổ sung requirement/risk link cho ít nhất ba test.
3. Phân biệt test case ID, suite ID, execution ID và defect ID.
4. Thiết kế một record test case hoàn chỉnh cho việc ngăn truy cập đơn trái phép.
5. Mô tả cách truy vết từ defect trở lại test và requirement.
6. Nêu cách giữ lịch sử khi test được tự động hóa hoặc thay đổi.

### Gợi ý lời giải

Một quy ước ví dụ:
- TC-AUTH-001 — Đăng nhập với thông tin hợp lệ.
- TC-AUTH-002 — Từ chối đăng nhập khi mật khẩu không hợp lệ.
- TC-BOOK-001 — Tạo đơn đặt vé với ghế còn trống.
- TC-PAY-001 — Xác nhận đơn sau thanh toán thành công.
- TC-HOLD-001 — Giữ ghế còn trống trong thời hạn quy định.

Test ngăn truy cập đơn trái phép:
- ID: TC-AUTH-008.
- Requirement: REQ-AUTH-04 — chỉ chủ đơn hoặc role được ủy quyền xem chi tiết.
- Risk: RISK-SEC-02 — lộ dữ liệu đơn/vé.
- Preconditions: H1 có đơn; H2 đăng nhập hợp lệ nhưng không sở hữu đơn.
- Steps: H2 gọi API đọc đơn của H1.
- Expected: API từ chối theo contract; không trả dữ liệu nhạy cảm; không có side effect trái phép; sự kiện truy cập được ghi theo chính sách.
- Oracle: access-control policy, API contract và audit requirement.

Trace:
REQ-AUTH-04 → TC-AUTH-008 → suite ST-AUTH-REGRESSION → execution RUN-2026-1214-008 → defect BUG-4821 → build/environment/evidence. Khi sửa, tạo execution mới và giữ kết quả cũ.

Nếu chuyển sang automation mà mục tiêu/oracle không đổi, giữ TC-AUTH-008 và thêm automation reference. Nếu thay đổi mục tiêu kiểm tra, tạo ID mới và liên kết superseded-by.

## 20. Checklist tên, ID và traceability

### Định danh và tên
- [ ] ID duy nhất trong namespace đã thống nhất?
- [ ] ID ổn định và không chứa status, owner, ngày hoặc build?
- [ ] ID đã nghỉ hưu không được tái sử dụng?
- [ ] Tên mô tả hành vi/điều kiện thay vì kết quả hoặc người chạy?
- [ ] Thuật ngữ và cách viết nhất quán?

### Nội dung test case
- [ ] Có objective và test basis rõ?
- [ ] Có requirement/acceptance criteria và risk link?
- [ ] Preconditions, data, steps và expected result đủ cụ thể?
- [ ] Có oracle và cách thu evidence?
- [ ] Level/type/priority/owner được lưu thành metadata phù hợp?

### Truy vết và thực thi
- [ ] Có forward và backward traceability?
- [ ] Suite ID, test case ID và execution ID được phân biệt?
- [ ] Execution ghi build, environment, data và result?
- [ ] Defect liên kết với đúng execution và test case?
- [ ] Thay đổi test có lịch sử/version?
- [ ] Coverage có định nghĩa và mẫu số rõ?

### Bảo trì
- [ ] Test trùng lặp được nhận diện?
- [ ] Test lỗi thời được deprecated/retired có lý do?
- [ ] Automation reference được cập nhật khi script đổi?
- [ ] Owner và nhịp review được xác định?

## 21. Ghi nhớ

**Tên giúp con người hiểu ca kiểm thử; ID giúp tham chiếu duy nhất và ổn định; traceability giải thích ca kiểm thử chứng minh điều gì và bằng chứng nằm ở đâu.** Đừng gộp test case với lần thực thi, suite hoặc defect. Hãy giữ ID ổn định, đặt tên theo hành vi, lưu metadata riêng và nối requirement/risk với test, execution, build, evidence và defect.

Traceability có giá trị khi được duy trì hai chiều và cập nhật cùng thay đổi. Một test được thiết kế nhưng chưa chạy không phải bằng chứng đạt; một test pass không chứng minh mọi yêu cầu liên quan đã được kiểm tra; một ID duy nhất nhưng không có test basis cũng chưa giải thích được giá trị của ca.

Trước khi đưa một ca vào suite chính thức, hãy hỏi: **“Người khác có hiểu ca này kiểm tra điều gì, tìm được nó bằng ID nào, biết yêu cầu/rủi ro nào cần bằng chứng và lần chạy nào chứng minh kết quả không?”**
