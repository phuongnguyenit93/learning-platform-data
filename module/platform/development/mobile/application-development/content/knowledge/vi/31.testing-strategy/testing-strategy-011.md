# Liên kết yêu cầu, ca kiểm thử, kết quả và bằng chứng

## 1. Vì sao một danh sách ca kiểm thử “đã chạy” chưa đủ?

Một nhóm phát triển ứng dụng di động thường có ba loại thông tin nằm ở ba nơi: **yêu cầu sản phẩm** trong backlog, **ca kiểm thử** trong công cụ quản lý QA và **ảnh chụp/log/kết quả tự động** rải rác trong CI hoặc máy kiểm thử. Khi chuẩn bị phát hành, người phụ trách hỏi: “Yêu cầu không đồng bộ trùng trên iOS đã được kiểm chứng chưa? Test nào thất bại? Có bằng chứng của đúng bản build sắp phát hành không?” Nếu ba nơi không có liên kết đáng tin, câu trả lời thường chỉ là cảm giác “hình như đã kiểm”.

**Liên kết truy vết (traceability)** là quan hệ có thể kiểm tra được giữa **nguồn gốc yêu cầu → tiêu chí chấp nhận → ca kiểm thử → lần thực thi/kết quả → bằng chứng → lỗi được ghi nhận → quyết định phát hành**. Liên kết phải **hai chiều**: từ một yêu cầu tìm được các test chứng minh nó; từ một screenshot/test run tìm được yêu cầu, phiên bản app và điều kiện tạo ra bằng chứng đó.

Bài thuộc chương **Chiến lược kiểm thử** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, bao quát phát triển, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Không có SPECIAL_NOTE hoặc PRACTICE_CONTEXT riêng; mọi dữ liệu phía dưới là **fixture giả định dành cho học tập**, không phải kết quả QA thực của một sản phẩm.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa và giới hạn của liên kết **REQ ↔ TC ↔ RUN ↔ EVD ↔ DEF**.
2. Viết yêu cầu kiểm chứng được, gắn **acceptance criteria**, risk và platform scope.
3. Tạo ca kiểm thử có **tiền điều kiện, test data, thao tác, expected result, oracle và cleanup**.
4. Lưu kết quả đúng **app build, OS, thiết bị, backend/API version, thời điểm và trạng thái chạy**.
5. Thu thập bằng chứng **đủ truy nguyên, bảo vệ dữ liệu nhạy cảm và gắn đúng lần thực thi**.
6. Phân biệt **test case coverage, execution coverage, pass rate, requirement verification và risk coverage**.
7. Giải thích **PASS/FAIL/BLOCKED/NOT_RUN/FLAKY**, liên kết defect và xử lý retest.
8. Thiết kế **release gate có thể tự động hóa** nhưng không che các rủi ro Android/iOS.
9. Thực hiện bộ bài tập theo cùng fixture và tự đối chiếu kết quả tính toán.

## 2. Năm đối tượng nền tảng và cách đọc ID

| Đối tượng | Mã ví dụ | Đại diện cho | Không đại diện cho |
|---|---|---|---|
| **Requirement** | REQ-02 | Điều sản phẩm phải bảo đảm, kèm điều kiện kiểm chứng | Một thao tác test đơn lẻ. |
| **Test case** | TC-04 | Kịch bản kiểm chứng yêu cầu với input và oracle | Một kết quả chạy cố định. |
| **Execution / result** | RUN-RC03-TC04 | Một lần chạy TC-04 trên một build/environment cụ thể | Mọi lần chạy TC-04 trong tương lai. |
| **Evidence** | EVD-RC03-004 | Bằng chứng có provenance của RUN-RC03-TC04 | Chứng cứ PASS nếu không biết nội dung và run. |
| **Defect** | DEF-21 | Vấn đề được xác minh hoặc cần điều tra | Tự động là một requirement hoặc một testcase. |

**REQ-02 → TC-04 → RUN-RC03-TC04 → EVD-RC03-004 → DEF-21** là một chuỗi minh họa hoàn chỉnh. Không đủ nếu chỉ viết “TC-04 có video” mà không chỉ ra video của **lần chạy nào**, trên **build nào**, và video cho thấy **expected/actual khác nhau ở đâu**.

### 2.1. Truy vết hai chiều (bidirectional)

**Forward traceability** trả lời: từ REQ-02, những ca nào đang bảo vệ nó, ca nào fail, bao nhiêu platform được kiểm? **Backward traceability** trả lời: từ TC-04, yêu cầu/tiêu chí chấp nhận nào khiến ta phải chạy nó, và nếu yêu cầu bị xóa thì test có còn lý do tồn tại không?

**Evidence-to-run traceability** trả lời: từ một artifact log, đó là lần chạy nào, do ai/hệ thống nào tạo, có quyền truy cập hợp lệ, có đúng build phát hành? **Defect-to-impact traceability** trả lời: một lỗi đồng bộ trên iOS ảnh hưởng những REQ, release gate và thiết bị nào.

### 2.2. Liên kết không đồng nghĩa chứng minh

Gắn nhãn REQ-02 trong test không tự bảo đảm REQ-02 được kiểm. Test cần **oracle có thể bác bỏ**, chạy trên môi trường phù hợp, có kết quả và bằng chứng. Một ca “App mở được” dù được link với “Không gửi trùng khi sync offline” **không kiểm chứng được** tiêu chí đó.

## 3. Đồ thị truy vết nhiều-một và nhiều-nhiều

~~~mermaid
flowchart LR
    PRD["Nguồn yêu cầu / thay đổi"] --> REQ["REQ và acceptance criteria"]
    REQ -->|covered by| TC["Test cases + test data"]
    TC -->|executed as| RUN["Run theo build/platform"]
    RUN -->|produced| EVD["Evidence + provenance"]
    RUN -->|failure links| DEF["Defect + severity + triage"]
    DEF -->|impacts| REQ
    RUN --> GATE["Release gate"]
    REQ --> GATE
    EVD --> GATE
    DEF --> GATE
~~~

Một yêu cầu có thể cần **nhiều ca**: REQ-02 có TC-03 Android và TC-04 iOS. Một ca có thể kiểm **nhiều yêu cầu** nếu thực sự có assertion riêng cho từng tiêu chí; ví dụ một test logout rồi mở thông báo cũ có thể bảo vệ cả bảo mật REQ-03 lẫn navigation REQ-04. Tuy nhiên, gắn quá nhiều yêu cầu vào một ca mơ hồ sẽ gây **coverage ảo**.

### 3.1. Các quan hệ nên lưu tách biệt

~~~text
requirement       REQ-02
  criterion       AC-02-A  "retry tạo tối đa một remote report"
  platform scope  Android, iOS

test_case         TC-04
  verifies        REQ-02 / AC-02-A
  platform        iOS

test_run          RUN-RC03-TC04
  test_case_id    TC-04
  build_id        IOS-2.4.0-137
  result          FAIL

evidence          EVD-RC03-004
  run_id          RUN-RC03-TC04
  kind            server-log + test-assertion

defect            DEF-21
  run_id          RUN-RC03-TC04
  affected_req    REQ-02
  status          OPEN
~~~

### 3.2. Đừng gộp ID requirement và tên automation test

Tên hàm test có thể thay khi refactor; ID **TC-04** phải ổn định để lịch sử không đứt. Link trong test metadata/CI report gắn TC ID vào lần chạy, nhưng **run ID** được tạo mới mỗi lần thực thi. Không tái dùng RUN-RC03-TC04 để ghi đè PASS lên FAIL cũ.

## 4. Quy ước fixture chung của bài

Ứng dụng giả định **FieldNotes** cho kỹ thuật viên ghi biên bản ngoại tuyến, đồng bộ khi có mạng, nhận thông báo, đính kèm ảnh và thao tác trên Android/iOS. Hai ứng dụng native dùng cùng backend nhưng có các triển khai lifecycle, permission và accessibility riêng.

| Trường | Giá trị giả lập |
|---|---|
| Product / release candidate | **FieldNotes 2.4.0 / RC-03** |
| Android build | **AND-2.4.0-24052** |
| iOS build | **IOS-2.4.0-137** |
| Backend | **API-STG-2026.12-RC3** |
| Database test | **STG-FIELDNOTES-03**, reset đầu mỗi test có ghi |
| Thời gian test run | **15/12/2026, UTC** |
| Tài khoản giả | **USER-A**, **USER-B** |
| Biên bản mẫu | **REPORT-101**, **REPORT-102** |
| Offline retry operation | **OP-101** (stable idempotency key) |
| OS, thiết bị | Android API 35 trên thiết bị kiểm thử; iOS 18 trên thiết bị kiểm thử |
| Test suite | **SUITE-MOBILE-RC03** |

**Version/thiết bị chỉ là fixture**, không khẳng định đã chạy trên những thiết bị thật. Nếu dùng lại tài liệu để kiểm RC khác, phải tạo **run mới**, giữ nguyên lịch sử RC-03 và ghi thông tin thiết bị thật. Thời điểm UTC dùng để đối chiếu log, không dùng đồng hồ client làm nguồn duy nhất của thứ tự nghiệp vụ.

### 4.1. Trạng thái trong fixture

Mỗi testcase dưới đây **độc lập trừ khi mô tả chuỗi bước trong chính test**. Không lấy trạng thái sau TC-04 (hai bản ghi trùng) làm trạng thái đầu của TC-05. Quy trình test phải có **setup/reset/cleanup** để kết quả không phụ thuộc thứ tự test chạy.

### 4.2. Người học cần làm gì với dữ liệu này?

Từ bộ dữ liệu cố định của bài, học viên sẽ viết **traceability matrix**, tính coverage, chỉ ra lỗi và gap, thiết kế một release gate rồi làm bài tập có đáp án. Các kết quả mẫu đều là **minh họa**, tuyệt đối không được đưa vào báo cáo của một dự án thật như evidence production.

## 5. Tám yêu cầu có thể kiểm chứng

| ID | Yêu cầu | Điều kiện chấp nhận (rút gọn) | Rủi ro | Nền tảng |
|---|---|---|---|---|
| **REQ-01** | Tạo biên bản ngoại tuyến | Lưu local draft khi offline và mở lại thấy nội dung | Cao | Android, iOS |
| **REQ-02** | Đồng bộ retry không trùng | Gửi cùng OP-101 nhiều lần chỉ tạo một REPORT-101 trên server | **Critical** | Android, iOS |
| **REQ-03** | Cô lập dữ liệu theo account | USER-B không xem hoặc sửa draft/notification thuộc USER-A | **Critical** | Android, iOS |
| **REQ-04** | Mở notification cũ an toàn | Mở notification của biên bản đã kết thúc dẫn tới read-only hoặc Forbidden | Cao | Android, iOS |
| **REQ-05** | Tác vụ nền có điều kiện | Upload được retry khi đủ điều kiện, không hứa chạy đúng giây | Trung bình | Android, iOS |
| **REQ-06** | Từ chối quyền camera | Không crash; vẫn nhập nội dung chữ và có giải thích quyền | Cao | Android, iOS |
| **REQ-07** | Khôi phục sau process death | Draft đã commit tồn tại sau khi app bị kết thúc/khởi động lại | Cao | Android, iOS |
| **REQ-08** | Hỗ trợ accessibility | Có label, focus đúng và thao tác cơ bản với screen reader | Cao | Android, iOS |

### 5.1. Viết acceptance criteria đủ quan sát được

**REQ-02 / AC-02-A:**

> Với biên bản REPORT-101 đang chờ đồng bộ, khi client gửi **cùng operationId OP-101 hai lần** do mất ACK, backend phải lưu **chính xác một** bản ghi đã commit, trả **cùng remote ID** cho lần retry và không tạo hai side effects.

Các điều kiện có thể đo là **remote row count = 1**, **idempotency mapping OP-101 → REPORT-101** và **response lần thứ hai không tạo thêm row**. Một assertion “Sync báo thành công” không đủ để chứng minh AC-02-A.

**REQ-03 / AC-03-A:**

> Sau USER-A logout và USER-B login trên cùng thiết bị, B không đọc được draft local của A hoặc nội dung chi tiết A qua deep link; API trả kết quả từ chối phù hợp.

Tiêu chí này cần **kiểm cache local lẫn API**, không chỉ xem màn login thay đổi chữ USER-B.

**REQ-07 / AC-07-A:**

> Sau khi local DB xác nhận transaction lưu draft, nếu process bị kết thúc rồi app khởi chạy lại, draft vẫn tồn tại đúng nội dung và không thành draft trùng.

Không dùng một biến StateFlow/ViewModel sống trong RAM làm oracle cho **persistence across process death**.

## 6. Từ yêu cầu đến oracle kiểm thử

| Câu hỏi | Ví dụ kém | Phiên bản kiểm được |
|---|---|---|
| Expected result là gì? | “Đồng bộ chạy đúng” | “COUNT(report where operationId=OP-101) = 1 sau 2 retries”. |
| Test đã setup thế nào? | “Tắt mạng” | “Network fake bắt POST và mất response sau server COMMIT”. |
| Dữ liệu ban đầu? | “Đã có báo cáo” | “DB reset, local REPORT-101 PENDING, server row count = 0”. |
| Quan sát tại đâu? | “Nhìn giao diện” | “Assert UI status + server row ID + trace id”. |
| Platform nào? | “Mobile” | “Android API35 build 24052; iOS18 build137 chạy riêng”. |
| Cleanup? | “Không cần” | “Xóa test user/records và reset notification/camera permission state”. |

### 6.1. Oracle phải độc lập với implementation đang test

Nếu app có bug “retry tạo 2 rows”, một assertion so **TextView hiện một report** vẫn pass do UI dedupe. Oracle tốt dùng **server test API/DB query có quyền** để đếm remote rows và đối chiếu operation key. Với permission denial, kiểm **crash log + UI fallback + action availability**, không chỉ screenshot.

### 6.2. Có thể có nhiều cấp bằng chứng

Screenshot chứng minh UI tại một thời điểm; log có trace ID chứng minh call sequence; server query chứng minh bền vững; artifact accessibility tree chứng minh label/focus. Không loại bằng chứng nào **tự động** có độ tin cậy cao nhất cho mọi loại yêu cầu. Chọn evidence phù hợp **risk và acceptance criteria**.

## 7. Danh mục 16 ca kiểm thử theo yêu cầu và nền tảng

Mỗi yêu cầu có hai ca đại diện, **một Android và một iOS**. Đây là bộ kiểm thử **tối thiểu cho fixture**, không có nghĩa một yêu cầu sản xuất chỉ cần đúng hai ca. Các ca dưới đây có ID ổn định để liên kết với run và bằng chứng sau này.

| ID | Yêu cầu | Platform | Điều kiện/thao tác cốt lõi | Oracle chính |
|---|---|---|---|---|
| **TC-01** | REQ-01 | Android | Mất mạng, tạo REPORT-101, thoát/vào danh sách | Draft hiện đủ nội dung từ local DB. |
| **TC-02** | REQ-01 | iOS | Mất mạng, tạo REPORT-101, đổi màn/quay lại | Draft vẫn đọc đúng từ local persistent store. |
| **TC-03** | REQ-02 | Android | Gửi OP-101, mất HTTP ACK sau COMMIT, retry | Server COUNT(OP-101)=1, remote ID không đổi. |
| **TC-04** | REQ-02 | iOS | Cùng fault injection và expected như TC-03 | Server COUNT(OP-101)=1, không duplicate. |
| **TC-05** | REQ-03 | Android | A logout → B login → mở draft/deep link A | No A content in B UI/cache; API denies. |
| **TC-06** | REQ-03 | iOS | A logout → B login → mở draft/deep link A | No A content in B UI/cache; API denies. |
| **TC-07** | REQ-04 | Android | A chạm notification của report đã COMPLETED | Chỉ read-only; không gọi Resume. |
| **TC-08** | REQ-04 | iOS | A chạm notification của report đã COMPLETED | Chỉ read-only; không gọi Resume. |
| **TC-09** | REQ-05 | Android | Thử WorkManager với network constraint và retry | Không upload khi thiếu mạng; retry khi đủ điều kiện. |
| **TC-10** | REQ-05 | iOS | Thử BGTaskScheduler/foreground reconciliation | Tồn tại queue; retry khi OS cho chạy/foreground. |
| **TC-11** | REQ-06 | Android | Deny quyền camera khi đính kèm ảnh | Không crash; nhập chữ tiếp được. |
| **TC-12** | REQ-06 | iOS | Deny quyền camera và quay về form | Không crash; form còn dữ liệu, có fallback. |
| **TC-13** | REQ-07 | Android | Commit draft rồi kill process và relaunch | Đúng một draft, nội dung bền vững. |
| **TC-14** | REQ-07 | iOS | Commit draft rồi terminate/relaunch process | Đúng một draft, nội dung bền vững. |
| **TC-15** | REQ-08 | Android | Duyệt form bằng TalkBack, bật accessibility | Label và focus đọc đúng, submit làm được. |
| **TC-16** | REQ-08 | iOS | Duyệt form bằng VoiceOver | Label và focus đọc đúng, submit làm được. |

### 7.1. Tại sao TC-03 và TC-04 không thể gộp thành một run?

Backend idempotency chung nhưng **client retry và lifecycle riêng**: Android coroutine/WorkManager, iOS async task/BGTaskScheduler. Một kết quả PASS trên Android **không chứng minh** iOS đã gọi cùng idempotency key. Có thể tái sử dụng **test data, oracle và API harness**, nhưng lưu **run khác** cho mỗi platform/build.

### 7.2. Tại sao có cả TC-01 và TC-13?

REQ-01 kiểm **hành vi tạo/sử dụng draft ngoại tuyến trong một lượt UI**. REQ-07 kiểm **bền vững qua process death**. Một lần đổi màn không chứng minh DB đã commit và file còn tồn tại sau process kill; hai yêu cầu có liên quan nhưng oracle khác nhau.

### 7.3. Mỗi ca có thể cần nhiều bộ dữ liệu

TC-05 nên chạy với draft thuộc A **và** với một notification/deep link chứa resourceId của A. Với production, nên mở rộng thành nhiều test cases nếu dữ liệu và tuyến lỗi khác nhau đáng kể. Không tăng coverage chỉ vì nhân các parameter sets không thêm oracle/risk.

## 8. Mẫu một test case hoàn chỉnh, không chỉ là tên ca

Ví dụ **TC-04 / REQ-02 / AC-02-A**:

~~~yaml
testCaseId: TC-04
title: "iOS retry offline sync without duplicate server report"
requirementLinks:
  - requirementId: REQ-02
    acceptanceCriterionId: AC-02-A
platform: iOS
testType: integration
priority: critical
preconditions:
  - "User USER-A đã login hợp lệ"
  - "Server test DB không có operationId OP-101"
  - "Local REPORT-101 có trạng thái PENDING"
testData:
  reportId: REPORT-101
  operationId: OP-101
  userId: USER-A
steps:
  - "Giả lập server COMMIT thành công nhưng chặn HTTP response"
  - "Client nhận timeout và giữ cùng operationId"
  - "Cho network phục hồi để client retry"
  - "Đọc trạng thái local và server test fixture"
expected:
  - "Server chỉ có một remote row cho OP-101"
  - "Hai lần gửi trả cùng remote report ID khi reconcile"
  - "Local report không tạo bản trùng, không báo lỗi mất dữ liệu"
cleanup:
  - "Reset USER-A, OP-101, REPORT-101 ở test backend"
  - "Clear local cache và network fault hooks"
automationId: "IOS.SyncRecoveryTests/testRetryAfterLostAck"
owner: mobile-ios-qa
version: 3
~~~

### 8.1. Dữ liệu YAML trong bài có ý nghĩa gì?

Đây là **ví dụ định dạng**, không yêu cầu dự án phải lưu test case bằng YAML. Có thể lưu tương đương trong Xray/Zephyr/TestRail hoặc database/JSON. Quan trọng là **trường bắt buộc** và **liên kết có thể kiểm**, không phải tên công cụ.

### 8.2. Yêu cầu thay đổi thì làm gì?

Nếu AC-02-A đổi từ **at-most-once per operation** sang **at-most-once per user+payload**, test cần **review oracle và dữ liệu**. Không ghi đè TC-04 version 3 mà mất lịch sử của RC-03; tạo revision/test-case version phù hợp, gắn với requirement revision và đánh giá những run trước đó còn hợp lệ không.

## 9. Ma trận truy vết yêu cầu → test case

| Requirement | Android testcase | iOS testcase | Có ca thiết kế cho cả hai? | Risk |
|---|---|---|---|---|
| REQ-01 | TC-01 | TC-02 | **Có** | Cao |
| REQ-02 | TC-03 | TC-04 | **Có** | Critical |
| REQ-03 | TC-05 | TC-06 | **Có** | Critical |
| REQ-04 | TC-07 | TC-08 | **Có** | Cao |
| REQ-05 | TC-09 | TC-10 | **Có** | Trung bình |
| REQ-06 | TC-11 | TC-12 | **Có** | Cao |
| REQ-07 | TC-13 | TC-14 | **Có** | Cao |
| REQ-08 | TC-15 | TC-16 | **Có** | Cao |

Ở giai đoạn **thiết kế**, **8/8 requirements có test case trên cả Android và iOS = 100% requirement design coverage**. Kết luận này **chưa nói test đã chạy hay đã PASS**. Một bảng truy vết chỉ có hai cột REQ/TC sẽ dừng ở mức **planned coverage**; để quyết định release phải nối sang RUN/EVD/DEF.

### 9.1. Ma trận phải cho phép truy vấn ngược

Từ TC-16, hệ thống phải trả **REQ-08 / accessibility / iOS**. Từ REQ-08, hệ thống phải trả cả **TC-15 Android và TC-16 iOS**, gồm run hiện hành và run lịch sử. Nếu requirement mới không có test, đó là **coverage gap**; nếu test không có requirement/risk charter, đó là **orphan test** cần review, không nhất thiết phải xóa.

### 9.2. Không dùng số test làm thước đo chất lượng duy nhất

REQ-02 Critical có 100 unit tests trivial nhưng không test **response lost after COMMIT** vẫn chưa được bảo vệ. Các chỉ số coverage nên phản ánh **acceptance criteria, platform, failure modes và evidence quality**, không cổ vũ nhân bản testcase để tăng tỷ lệ.

## 10. Bộ kết quả của lần chạy RC-03

Kết quả sau là **mẫu giả định**, được cố ý xây dựng có ca FAIL, BLOCKED và NOT_RUN để người học tính coverage đúng. Tất cả run thuộc **SUITE-MOBILE-RC03** với đúng build tương ứng ở mục 4.

| Case | Requirement | Platform | Run ID | Result | Evidence ID | Defect/blocker |
|---|---|---|---|---|---|---|
| **TC-01** | REQ-01 | Android | RUN-RC03-TC01 | **PASS** | EVD-RC03-001 | — |
| **TC-02** | REQ-01 | iOS | RUN-RC03-TC02 | **PASS** | EVD-RC03-002 | — |
| **TC-03** | REQ-02 | Android | RUN-RC03-TC03 | **PASS** | EVD-RC03-003 | — |
| **TC-04** | REQ-02 | iOS | RUN-RC03-TC04 | **FAIL** | EVD-RC03-004 | **DEF-21** |
| **TC-05** | REQ-03 | Android | RUN-RC03-TC05 | **PASS** | EVD-RC03-005 | — |
| **TC-06** | REQ-03 | iOS | RUN-RC03-TC06 | **PASS** | EVD-RC03-006 | — |
| **TC-07** | REQ-04 | Android | RUN-RC03-TC07 | **PASS** | EVD-RC03-007 | — |
| **TC-08** | REQ-04 | iOS | RUN-RC03-TC08 | **PASS** | EVD-RC03-008 | — |
| **TC-09** | REQ-05 | Android | RUN-RC03-TC09 | **BLOCKED** | EVD-RC03-009 | **BLOCK-03** |
| **TC-10** | REQ-05 | iOS | RUN-RC03-TC10 | **PASS** | EVD-RC03-010 | — |
| **TC-11** | REQ-06 | Android | RUN-RC03-TC11 | **PASS** | EVD-RC03-011 | — |
| **TC-12** | REQ-06 | iOS | RUN-RC03-TC12 | **FAIL** | EVD-RC03-012 | **DEF-22** |
| **TC-13** | REQ-07 | Android | RUN-RC03-TC13 | **PASS** | EVD-RC03-013 | — |
| **TC-14** | REQ-07 | iOS | RUN-RC03-TC14 | **PASS** | EVD-RC03-014 | — |
| **TC-15** | REQ-08 | Android | RUN-RC03-TC15 | **PASS** | EVD-RC03-015 | — |
| **TC-16** | REQ-08 | iOS | RUN-RC03-TC16 | **NOT_RUN** | **Không có** | **SCHEDULE-04** |

### 10.1. Ý nghĩa chính xác của status

- **PASS:** Các assertions đã chạy và đạt theo oracle của testcase trên đúng phạm vi build/environment.
- **FAIL:** Test đã chạy, actual khác expected; cần triage xem lỗi sản phẩm, test hay môi trường.
- **BLOCKED:** Không thể thực thi các bước kiểm chứng vì điều kiện bên ngoài chưa sẵn sàng; **không được tính PASS**.
- **NOT_RUN:** Chưa bắt đầu thực thi trong run này; **không phải FAIL**, cũng không có evidence thực thi.
- **SKIPPED:** Nếu hệ thống hỗ trợ, phải có lý do (quy tắc filter/được cho phép bỏ) và chính sách riêng; **không âm thầm đổi thành PASS**.

### 10.2. Vì sao BLOCKED vẫn có EVD-RC03-009?

EVD-RC03-009 là **bằng chứng môi trường/điều kiện chặn** (ví dụ cấu hình test lab không kích hoạt được WorkManager fake constraints), **không phải bằng chứng ứng dụng đạt REQ-05**. Với TC-16 **NOT_RUN**, không được dựng một ảnh/video giả để lấp chỗ trống; có thể có lịch chạy SCHEDULE-04, nhưng đó không là execution evidence.

### 10.3. Bốn thay đổi cần xử lý ở RC-03

**TC-04 FAIL:** server tạo hai bản ghi cho cùng OP-101 trên iOS → **DEF-21**, ảnh hưởng REQ-02 Critical. **TC-12 FAIL:** iOS crash khi người dùng từ chối camera → **DEF-22**, ảnh hưởng REQ-06 High. **TC-09 BLOCKED:** test lab Android không hỗ trợ cấu hình điều kiện mạng → **BLOCK-03**, khiến REQ-05 chưa đủ bằng chứng. **TC-16 NOT_RUN:** VoiceOver chưa được xếp lịch → **SCHEDULE-04**, khiến REQ-08 chưa được xác minh toàn bộ.

## 11. Registry bằng chứng cho đúng lần chạy

| Evidence ID | Run | Dạng bằng chứng | Giúp xác minh điều gì? |
|---|---|---|---|
| EVD-RC03-001 | TC-01 Android PASS | Local DB snapshot + UI assertion | Draft offline đã lưu. |
| EVD-RC03-002 | TC-02 iOS PASS | Persistent-store assertion + screenshot | Draft iOS đọc lại được. |
| EVD-RC03-003 | TC-03 Android PASS | Fake network trace + server count | Retry Android tạo một remote row. |
| **EVD-RC03-004** | **TC-04 iOS FAIL** | API trace + server count **2** + diff expected1 | Có duplicate remote row, link DEF-21. |
| EVD-RC03-005 | TC-05 Android PASS | Profile switch log (redacted) + API 403 | B không đọc draft A. |
| EVD-RC03-006 | TC-06 iOS PASS | Auth-scope test + cache assertion | B không đọc data A. |
| EVD-RC03-007 | TC-07 Android PASS | Notification tap test + zero POST Resume | Không hồi sinh report terminal. |
| EVD-RC03-008 | TC-08 iOS PASS | XCTest output + zero mutation | Mở notification cũ an toàn. |
| **EVD-RC03-009** | **TC-09 BLOCKED** | Lab error + setup failure trace | Lý do không chạy; **không chứng minh feature**. |
| EVD-RC03-010 | TC-10 iOS PASS | Scheduler fake/event trace | Retry khi có điều kiện được mô phỏng. |
| EVD-RC03-011 | TC-11 Android PASS | Permission-denied UI + crash-free assertion | Fallback Android đúng. |
| **EVD-RC03-012** | **TC-12 iOS FAIL** | Crash report + screen transition trace | iOS crash khi deny camera; link DEF-22. |
| EVD-RC03-013 | TC-13 Android PASS | DB persistence/process recreation trace | Draft còn sau kill/relaunch. |
| EVD-RC03-014 | TC-14 iOS PASS | Persistent store reopen + XCTest | Draft còn sau termination/relaunch. |
| EVD-RC03-015 | TC-15 Android PASS | TalkBack test notes + hierarchy | Android screen reader khả dụng. |

**EVD IDs chỉ là nhãn giả định**, không phải file hiện có trên ổ đĩa. Trong dự án thật, mỗi record cần **đường dẫn artifact tồn tại, checksum và access controls**; nếu không thể mở được evidence, không được báo evidence=PASS theo tên ID.

### 11.1. Một ảnh màn hình không tự chứng minh không có duplicate

EVD-RC03-004 nên chứa **truy vấn server COUNT(OP-101)=2**, log retry với trace/correlation ID và expected=1. Một screenshot màn danh sách iOS chỉ hiện một hàng **không đủ** vì UI có thể dedupe hai remote rows. Bằng chứng phải gắn đúng oracle.

### 11.2. Bằng chứng blocked không được giả làm product defect

TC-09 có BLOCK-03 về **lab/network-constraint setup**. Triage có thể phát hiện sản phẩm lỗi, nhưng **trước khi đủ điều kiện chạy**, không được lập luận “WorkManager của app FAIL” chỉ từ setup error. Ghi blocker với owner, bước khắc phục và retest.

## 12. Tính coverage bằng đúng mẫu số

Từ bảng RC-03:

- **16 test cases** theo kế hoạch, gồm **12 PASS, 2 FAIL, 1 BLOCKED, 1 NOT_RUN**.

- **8 requirements** có test được thiết kế trên cả hai platform.

- **4 requirements** có **cả hai platform PASS**: REQ-01, REQ-03, REQ-04, REQ-07.

Các công thức:

| Chỉ số | Công thức | RC-03 |
|---|---|---:|
| **Requirement design coverage** | Yêu cầu có test case thiết kế / tất cả yêu cầu | **8/8 = 100%** |
| **Cross-platform design coverage** | Yêu cầu có Android và iOS testcase / 8 | **8/8 = 100%** |
| **Execution coverage** | (PASS + FAIL) / tổng test cases | **14/16 = 87,5%** |
| **Pass rate trên test đã thực thi** | PASS / (PASS + FAIL) | **12/14 ≈ 85,7%** |
| **Pass trên toàn kế hoạch** | PASS / tất cả test cases | **12/16 = 75%** |
| **Requirement fully verified** | Yêu cầu có tất cả ca bắt buộc PASS / tổng yêu cầu | **4/8 = 50%** |
| **Critical requirements verified** | REQ-02/REQ-03 đạt trên hai platform / 2 | **1/2 = 50%** |
| **Critical testcase pass ratio** | PASS critical tests / critical executed | **3/4 = 75%** |

### 12.1. Vì sao 100% design coverage vẫn có thể NO-GO?

REQ-02 có cả TC-03 và TC-04, nên **được thiết kế đủ**. Nhưng TC-04 **FAIL**, do đó **REQ-02 chưa được xác minh**. REQ-08 cũng có TC-15 và TC-16, nhưng TC-16 chưa chạy. **Không dùng 100% test mapping để công bố sản phẩm đã đạt toàn bộ yêu cầu.**

### 12.2. Phân tích theo nền tảng

| Platform | Planned | PASS | FAIL | BLOCKED | NOT_RUN | Execution | Pass of executed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Android | 8 | **7** | 0 | **1** | 0 | **7/8** | **7/7 = 100%** |
| iOS | 8 | **5** | **2** | 0 | **1** | **7/8** | **5/7 ≈ 71,4%** |
| **Tổng** | **16** | **12** | **2** | **1** | **1** | **14/16** | **12/14 ≈ 85,7%** |

Android pass rate trong các test **đã chạy** là 100%, nhưng **TC-09 chưa có bằng chứng**. Không nói “Android 100% đạt” nếu tính đầy đủ cả yêu cầu và blocked runs. iOS có hai lỗi thực thi và một vùng chưa kiểm VoiceOver; không lấy kết quả Android để thay.

### 12.3. Đừng lấy phần trăm chạy làm phần trăm yêu cầu

**87,5% execution** không có nghĩa **87,5% yêu cầu đạt**. Một requirement có test fail trên một platform vẫn là **unverified hoặc failed** theo acceptance criteria, dù nhiều test khác pass. **50% fully verified** mới phản ánh kết quả nghiệp vụ theo rule fixture.

### 12.4. Không cộng evidence artifact như số ca được bảo vệ

Một run có thể xuất ra **5 ảnh và 3 logs**. Tám artifact đó không biến một testcase thành tám lần kiểm thử. Đơn vị đếm coverage là **requirement/criterion/testcase/run** theo định nghĩa, không phải số file upload.

## 13. Bảng yêu cầu → kết quả hai platform → trạng thái xác minh

| Requirement | Android run | iOS run | Tình trạng REQ tại RC-03 | Lý do |
|---|---|---|---|---|
| **REQ-01** | PASS TC-01 | PASS TC-02 | **VERIFIED** | Hai platform đạt AC offline draft. |
| **REQ-02** | PASS TC-03 | **FAIL TC-04** | **FAILED** | iOS duplicate row, DEF-21. |
| **REQ-03** | PASS TC-05 | PASS TC-06 | **VERIFIED** | A/B isolation đạt theo các ca. |
| **REQ-04** | PASS TC-07 | PASS TC-08 | **VERIFIED** | Old notifications vào read-only. |
| **REQ-05** | **BLOCKED TC-09** | PASS TC-10 | **NOT_VERIFIED/BLOCKED** | Android chưa được quan sát. |
| **REQ-06** | PASS TC-11 | **FAIL TC-12** | **FAILED** | iOS crash khi camera denied. |
| **REQ-07** | PASS TC-13 | PASS TC-14 | **VERIFIED** | Draft persistence qua process death. |
| **REQ-08** | PASS TC-15 | **NOT_RUN TC-16** | **NOT_VERIFIED/NOT_RUN** | Chưa kiểm VoiceOver iOS. |

### 13.1. Không cho PASS bù FAIL

REQ-06 Android PASS nhưng iOS FAIL. Nếu acceptance criterion yêu cầu cả hai nền tảng, điểm PASS Android **không bù** lỗi crash iOS. Việc gộp thành “1/2 pass → 50% đạt yêu cầu” có thể phục vụ dashboard chi tiết nhưng **không phải VERIFIED**.

### 13.2. Test bị bỏ ngoài phạm vi khác test chưa chạy

Nếu sau khi review một yêu cầu thật sự chỉ áp dụng Android, iOS có thể được đánh dấu **NOT_APPLICABLE** với quyết định sản phẩm/kiến trúc được duyệt. Đây là **thay đổi requirement scope có revision**, không phải đổi trạng thái TC-12 FAIL thành N/A để tăng số đạt ngay trước release.

### 13.3. Risk-weighted coverage cần công thức công khai

Một số nhóm gán trọng số Critical=5, High=3, Medium=1 và tính tổng trọng số verified. Có thể làm vậy nếu tiêu chí được thống nhất, nhưng đừng thay thế bảng trạng thái đầy đủ bằng một “điểm rủi ro” khiến lỗi Critical bị ẩn bởi nhiều yêu cầu nhỏ. Với fixture, **REQ-02 Critical FAIL tự nó đủ chặn release**, dù mọi yêu cầu Medium pass.

## 14. Release gate: điều kiện ra quyết định, không phải cảm giác

Ví dụ quy tắc được nhóm chọn **trước** khi chạy RC-03:

| Gate | Điều kiện | RC-03 | Đạt? |
|---|---|---|---|
| G-01 | 100% yêu cầu đang active có ca trên cả Android/iOS | **8/8** | Có |
| G-02 | 100% Critical requirements được xác minh trên mọi platform bắt buộc | **1/2** | **Không** |
| G-03 | Không có defect P0/P1 mở ảnh hưởng luồng phát hành | **DEF-21, DEF-22 P1 mở** | **Không** |
| G-04 | Execution coverage ≥95% | **87,5%** | **Không** |
| G-05 | Pass rate trên executed tests ≥95% | **85,7%** | **Không** |
| G-06 | Không có blocked test thiết yếu chưa có workaround | **TC-09 BLOCKED** | **Không** |
| G-07 | Có bằng chứng đúng build cho tất cả Critical PASS/FAIL | Có EVD-003/004/005/006 | Có, trong fixture |
| G-08 | Accessibility bắt buộc theo scope đã được kiểm trên Android/iOS | TC-16 NOT_RUN | **Không** |

**Kết luận fixture: NO-GO cho RC-03.** Dù tỷ lệ design coverage là 100%, REQ-02 Critical đang FAIL, iOS camera crash, Android background test bị chặn và VoiceOver chưa chạy. **Không được ghi GO bằng cách đổi FAIL/BLOCKED sang SKIPPED**.

### 14.1. Gate khác dashboard

Dashboard trình bày số liệu; **release gate** là một phép quyết định có điều kiện/rủi ro. Có thể cho phép **risk acceptance** với lý do và người phê duyệt có quyền, nhưng điều đó phải ghi quyết định/expiry/mitigation minh bạch, không thay đổi kết quả test gốc.

### 14.2. Khi nào được đổi NO-GO sang GO?

Đội sửa **DEF-21/DEF-22**, gỡ **BLOCK-03**, chạy **TC-09/TC-16**, và tạo **run mới trên build ứng viên mới**. Sau đó review **regression scope**, requirement status và evidence của build mới. Không tái dùng PASS của bản build cũ mà không có quy tắc reuse evidence/impact analysis hợp lệ.

### 14.3. Release gate cần định nghĩa trước, không “đặt lại sau khi thấy lỗi”

Ngưỡng 95% của fixture là **chính sách giả định** để học, không phải quy định chính thức của Google/Apple/ISTQB. Dự án thật chọn ngưỡng theo rủi ro bảo mật, pháp lý, người dùng và kinh nghiệm. Việc điều chỉnh gate phải qua thay đổi được phê duyệt, có audit, không âm thầm hạ chuẩn để ra hàng.

## 15. Defect và blocker phải nối về run/evidence

| ID | Loại | Liên kết | Mô tả | Ưu tiên xử lý | Trạng thái |
|---|---|---|---|---|---|
| **DEF-21** | Product defect | TC-04, RUN-RC03-TC04, EVD-RC03-004, REQ-02 | iOS retry cùng OP-101 tạo 2 remote rows | **P1** | OPEN |
| **DEF-22** | Product defect | TC-12, RUN-RC03-TC12, EVD-RC03-012, REQ-06 | iOS crash sau deny quyền camera | **P1** | OPEN |
| **BLOCK-03** | Lab blocker | TC-09, RUN-RC03-TC09, EVD-RC03-009, REQ-05 | Test fixture không kích hoạt được network constraints của WorkManager | **Test infrastructure** | OPEN |
| **SCHEDULE-04** | Execution planning | TC-16, RUN-RC03-TC16, REQ-08 | Chưa xếp lịch VoiceOver trên iOS | **QA planning** | OPEN |

### 15.1. Severity khác priority

**Severity** thể hiện mức tác động thực của lỗi (crash, mất dữ liệu, lộ thông tin); **priority** là mức khẩn cấp phải sửa do nhóm quyết định. DEF-21 có risk Critical nên có thể được xếp P1; DEF-22 là crash trên luồng permission nên cũng P1 trong fixture. Không phải mọi FAIL mặc định là P1; phải triage bằng expected, actual, reproducibility, reach và business impact.

### 15.2. Một defect có thể ảnh hưởng nhiều test

Nếu DEF-21 cũng gây FAIL cho test restore hoặc conflict handling, giữ **một defect gốc với nhiều run links** khi cùng root cause, không tạo hàng chục ticket giống hệt để “chứng minh đã xử lý”. Ngược lại, hai lỗi độc lập không nên gộp chỉ vì đều xảy ra trên iOS.

### 15.3. Đóng defect không tự biến lịch sử FAIL thành PASS

Sau sửa DEF-21, giữ nguyên **RUN-RC03-TC04 = FAIL**. Chạy lại trên build mới, tạo **RUN-RC04-TC04 = PASS** với evidence mới, rồi liên kết **verified fix** và review regression. Dashboard “latest applicable run” có thể hiển thị PASS của RC-04, nhưng hồ sơ RC-03 phải còn nguyên.

## 16. Mô hình dữ liệu để quản lý truy vết

Một hệ thống QA nhỏ có thể lưu quan hệ dưới đây trong SQL. Schema minh họa dùng cú pháp gần PostgreSQL; production thêm audit/roles/retention, không yêu cầu phải tạo database thật trong bước viết tài liệu.

~~~sql
CREATE TABLE requirements (
    requirement_id TEXT PRIMARY KEY,
    revision INTEGER NOT NULL,
    title TEXT NOT NULL,
    priority TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    source_uri TEXT NOT NULL
);

CREATE TABLE acceptance_criteria (
    criterion_id TEXT PRIMARY KEY,
    requirement_id TEXT NOT NULL
        REFERENCES requirements(requirement_id),
    criterion_text TEXT NOT NULL,
    criterion_revision INTEGER NOT NULL
);

CREATE TABLE test_cases (
    test_case_id TEXT PRIMARY KEY,
    case_revision INTEGER NOT NULL,
    platform TEXT NOT NULL,
    title TEXT NOT NULL,
    expected_oracle TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL
);

CREATE TABLE test_case_criteria (
    test_case_id TEXT NOT NULL
        REFERENCES test_cases(test_case_id),
    criterion_id TEXT NOT NULL
        REFERENCES acceptance_criteria(criterion_id),
    review_state TEXT NOT NULL,
    PRIMARY KEY (test_case_id, criterion_id)
);

CREATE TABLE test_runs (
    run_id TEXT PRIMARY KEY,
    suite_id TEXT NOT NULL,
    test_case_id TEXT NOT NULL
        REFERENCES test_cases(test_case_id),
    case_revision INTEGER NOT NULL,
    app_build_id TEXT NOT NULL,
    backend_build_id TEXT NOT NULL,
    platform TEXT NOT NULL,
    os_version TEXT NOT NULL,
    device_profile_id TEXT NOT NULL,
    result TEXT NOT NULL,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    attempt_number INTEGER NOT NULL
);

CREATE TABLE evidence (
    evidence_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL
        REFERENCES test_runs(run_id),
    evidence_kind TEXT NOT NULL,
    storage_uri TEXT NOT NULL,
    sha256_hex TEXT NOT NULL,
    capture_time TIMESTAMPTZ NOT NULL,
    privacy_class TEXT NOT NULL,
    retention_until TIMESTAMPTZ
);

CREATE TABLE defects (
    defect_id TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    severity TEXT NOT NULL,
    priority TEXT NOT NULL,
    state TEXT NOT NULL
);

CREATE TABLE defect_run_links (
    defect_id TEXT NOT NULL REFERENCES defects(defect_id),
    run_id TEXT NOT NULL REFERENCES test_runs(run_id),
    relation_kind TEXT NOT NULL,
    PRIMARY KEY (defect_id, run_id)
);
~~~

### 16.1. Một run là một attempt, không ghi đè khi retry

**RUN-RC03-TC04** là attempt được lưu với **app build/OS/backend cụ thể**. Khi retest, ghi run ID mới và attempt_number mới. Không UPDATE result cũ từ FAIL sang PASS chỉ để dashboard đẹp; nếu công cụ chỉ cho một trường Latest Status, cần giữ execution history riêng.

### 16.2. Requirement revision và testcase revision là hai chiều khác nhau

**REQ-02 rev3** có thể được kiểm bằng **TC-04 rev5**. Run phải biết cả điều kiện chấp nhận cụ thể mà test lúc đó chứng minh. Schema tối giản lưu case_revision trên run; production nên lưu **requirement/criterion baseline** hoặc immutable snapshot của mapping tại thời điểm phát hành, vì mapping sau này có thể đổi.

### 16.3. Dữ liệu bằng chứng không nằm nguyên trong database quan hệ

Screenshot, video, XCTest result bundle và log lớn thường nằm trong **artifact storage có access control và retention**; bảng evidence chỉ lưu URI/provenance/checksum. Không gắn raw screenshot chứa email/tokens vào một hàng JSON mở rộng mà mọi người trong dự án đều đọc được.

## 17. Query phát hiện gap và orphan test

Một công cụ truy vết phải trả lời **bằng dữ liệu**, không chỉ bằng danh sách người test nhập tay. Ví dụ tìm yêu cầu active chưa có bất kỳ testcase được review:

~~~sql
SELECT
    r.requirement_id,
    r.title
FROM requirements r
WHERE r.lifecycle_state = 'ACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM acceptance_criteria ac
      JOIN test_case_criteria tcc
        ON tcc.criterion_id = ac.criterion_id
      JOIN test_cases tc
        ON tc.test_case_id = tcc.test_case_id
      WHERE ac.requirement_id = r.requirement_id
        AND tcc.review_state = 'APPROVED'
        AND tc.lifecycle_state = 'ACTIVE'
  );
~~~

### 17.1. Tìm gap theo platform

Một yêu cầu có TC Android nhưng không có TC iOS vẫn chưa đủ nếu scope yêu cầu **cả hai**:

~~~sql
WITH required_platforms AS (
    SELECT p.platform
    FROM (VALUES ('Android'), ('iOS')) AS p(platform)
)
SELECT r.requirement_id, rp.platform AS missing_platform
FROM requirements r
CROSS JOIN required_platforms rp
WHERE r.lifecycle_state = 'ACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM acceptance_criteria ac
      JOIN test_case_criteria tcc
        ON tcc.criterion_id = ac.criterion_id
      JOIN test_cases tc
        ON tc.test_case_id = tcc.test_case_id
      WHERE ac.requirement_id = r.requirement_id
        AND tc.platform = rp.platform
        AND tcc.review_state = 'APPROVED'
        AND tc.lifecycle_state = 'ACTIVE'
  );
~~~

**Giới hạn cố ý:** fixture đang coi cả tám requirements đều áp dụng Android/iOS. Trong production phải có bảng **requirement_platform_scope** và NOT_APPLICABLE được duyệt; không CROSS JOIN hai platform vô điều kiện cho một tính năng Android-only thật.

### 17.2. Tìm orphan tests

~~~sql
SELECT tc.test_case_id, tc.title
FROM test_cases tc
WHERE tc.lifecycle_state = 'ACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM test_case_criteria tcc
      WHERE tcc.test_case_id = tc.test_case_id
        AND tcc.review_state = 'APPROVED'
  );
~~~

**Orphan** không tự động là test vô ích. Test bảo vệ **regression, performance, crash, exploratory charter hoặc security invariant** có thể có một nguồn justification khác requirement user story. Trước khi xóa, gắn nó vào **risk register/system invariant** hoặc yêu cầu phi chức năng được định nghĩa rõ.

## 18. Query phát hiện kết quả PASS thiếu evidence

Một PASS mà không có artifact hoặc oracle record được yêu cầu phải bị review:

~~~sql
SELECT
    tr.run_id,
    tr.test_case_id,
    tr.app_build_id
FROM test_runs tr
LEFT JOIN evidence e
  ON e.run_id = tr.run_id
WHERE tr.suite_id = 'SUITE-MOBILE-RC03'
  AND tr.result = 'PASS'
GROUP BY tr.run_id, tr.test_case_id, tr.app_build_id
HAVING COUNT(e.evidence_id) = 0;
~~~

**Có evidence record không có nghĩa content hợp lệ.** Bước tiếp theo phải kiểm URI tồn tại, checksum đúng, người có quyền mở được, redaction, artifact thuộc run đúng build và có assertion đủ cho acceptance criteria. Một CSV report tự sinh “passed=1” không chứng minh backend COUNT=1 nếu đó là dữ kiện cần test.

### 18.1. PASS từ automation mà không có ảnh/video có thể hợp lệ không?

Có. Một **unit test thuần** có kết quả runner/CI, build metadata và assertions đủ rõ có thể không cần screenshot. Một **visual accessibility test** lại cần hierarchy/VoiceOver notes hoặc video có scope phù hợp. Chính sách evidence **dựa trên loại yêu cầu và rủi ro**, không nhất thiết yêu cầu mỗi PASS phải có ảnh.

### 18.2. Đừng lấy test run mới nhất trong toàn bộ lịch sử

Một testcase có thể PASS trên **development build 2.4.1** nhưng đang báo release cho **2.4.0 RC-03**. Query “ORDER BY finished_at DESC LIMIT 1” trên mọi builds sẽ ghép sai. Trước tiên filter theo **release baseline, target build/platform, backend version/environment**, rồi mới chọn attempt hợp lệ mới nhất.

### 18.3. Rerun không xóa lịch sử lỗi

Nếu TC-04 fail ở attempt 1 và pass ở attempt 2 trên **cùng build**, vẫn cần ghi **flakiness/variance** để điều tra. Không được chỉ hiện PASS cuối rồi quên defect nếu nguyên nhân chưa rõ. Với behavior không deterministic, có thể yêu cầu ổn định N lần hoặc xác định nguyên nhân và coverage phù hợp rủi ro.

## 19. Một evidence manifest đủ để truy nguyên

Ví dụ metadata của **EVD-RC03-004**, bằng chứng giả lập cho lỗi duplicate iOS:

~~~json
{
  "evidenceId": "EVD-RC03-004",
  "runId": "RUN-RC03-TC04",
  "testCaseId": "TC-04",
  "requirementIds": ["REQ-02"],
  "suiteId": "SUITE-MOBILE-RC03",
  "result": "FAIL",
  "platform": "iOS",
  "appBuildId": "IOS-2.4.0-137",
  "backendBuildId": "API-STG-2026.12-RC3",
  "environment": "STG-FIELDNOTES-03",
  "osVersion": "18",
  "deviceProfile": "iOS test device, fixture",
  "capturedAtUtc": "2026-12-15T08:21:00Z",
  "oracle": {
    "operationId": "OP-101",
    "expectedRemoteRows": 1,
    "actualRemoteRows": 2
  },
  "defectId": "DEF-21",
  "artifacts": [
    {
      "kind": "redacted-server-query",
      "uri": "artifact://rc03/tc04/server-count.json",
      "sha256": "COMPUTE_WHEN_UPLOADED"
    },
    {
      "kind": "redacted-api-trace",
      "uri": "artifact://rc03/tc04/api-trace.txt",
      "sha256": "COMPUTE_WHEN_UPLOADED"
    }
  ],
  "privacyClass": "INTERNAL_TEST_DATA",
  "isExample": true
}
~~~

**Đây là manifest minh họa, không phải kết quả đã tạo thật.** Các URI và hash là placeholder, **không phải đường dẫn có thể mở hoặc checksum thật**. Trong sản phẩm, CI/uploader phải tính SHA-256 thực sau khi tạo và redaction artifact, ghi storage URI thật, và xác nhận retrieval trước khi công bố evidence present.

### 19.1. Bằng chứng phải gắn đúng nội dung kiểm

Với TC-04, một server query cho **operationId OP-101** là artifact mang ý nghĩa chính. Log cần có trace ID cho cả lần gửi đầu và retry, cho thấy server COMMIT hai lần hoặc client gửi idempotency key khác nhau; video thao tác chỉ giúp tái hiện UI. Kết luận **FAIL** phải dựa vào **actualRemoteRows=2 khác expected=1**.

### 19.2. Checksum không chứng minh nguồn là chân thật

SHA-256 chỉ cho biết bytes không thay sau lúc tính (nếu quá trình lưu/verify đáng tin). Nó **không chứng minh** screenshot do đúng thiết bị tạo, run được thực thi thật, hoặc log không bị chỉnh trước upload. Cần provenance từ runner, CI job identity, access control, timestamp và audit.

### 19.3. Redaction và hai phiên bản bằng chứng

Khi artifact thô chứa token/PII, có thể lưu bản gốc ở nơi **hạn chế truy cập và thời hạn ngắn**, tạo bản đã che dữ liệu để chia sẻ rộng hơn. **Mỗi bản có hash riêng**; ghi quan hệ original→redacted theo policy để tránh việc checksum của bản thô được trình bày như checksum của bản đã chỉnh.

## 20. Chứng cứ chất lượng phải trả lời đủ sáu câu hỏi

| Câu hỏi | Trường/provenance cần lưu |
|---|---|
| **Kiểm điều gì?** | Requirement ID + criterion ID + testcase version. |
| **Chạy lúc nào?** | UTC start/end + suite run ID + attempt. |
| **Chạy cái gì?** | App build ID, Git SHA/CI build, backend version, feature flags. |
| **Chạy ở đâu?** | Android/iOS version, thiết bị/simulator, locale, mạng, permission state. |
| **Expected/actual ra sao?** | Oracle value, assertion, result status, log cần thiết. |
| **Có thể kiểm lại không?** | Artifact URI thật, checksum, retention và access policy. |

### 20.1. Tái hiện đúng điều kiện mạng

“Offline test” cần ghi **network toggled**, **API fault mode** (timeout, mất ACK sau server COMMIT, 503, DNS), **retry scheduler**, **local DB state trước/sau**, **idempotency key**. Chỉ viết “mất Wi-Fi” không đủ, vì điện thoại có thể tự chuyển sang mobile data.

### 20.2. OS lifecycle là một phần của test configuration

Android force-stop, swipe away, process kill do OS và app background không hoàn toàn giống nhau; iOS terminate by user và OS-suspended cũng khác. Một bằng chứng “app kill” phải ghi **cách kết thúc process, lúc nào local transaction đã commit, lúc nào app được relaunch**. Không mô tả một type crash để suy mọi background behavior.

### 20.3. Quyền truy cập và tài khoản test

Với TC-05/TC-06, cần mô tả **USER-A logout + USER-B login**, dữ liệu cache/notification, session generation và endpoint authorization. Không lưu access tokens thô; test nên dùng **tài khoản giả độc lập**, redacted API traces và dữ liệu được reset.

## 21. Traceability trong pipeline CI/CD

~~~mermaid
flowchart TD
    A["Requirement baseline + acceptance criteria"] --> B["Select tests by impact/risk"]
    C["Android APK/AAB + build metadata"] --> D["Run instrumented/unit tests"]
    E["iOS .app + build metadata"] --> F["Run XCTest/XCUITest"]
    B --> D
    B --> F
    G["Backend staging version + fixtures"] --> D
    G --> F
    D --> H["Parse test results into RUN records"]
    F --> H
    H --> I["Upload redacted artifacts + checksums"]
    I --> J["Validate REQ/TC/RUN/EVD links"]
    J --> K["Coverage + defect + gate evaluation"]
    K --> L{"Release gate?"}
    L -- "PASS" --> M["Proposed GO (approval policy)"]
    L -- "FAIL / unknown" --> N["NO-GO / remediation"]
~~~

### 21.1. Build once, test đúng artifact phát hành

Android và iOS có **artifacts riêng**. CI nên lưu binary hash/build identifier và ghép test results với artifact chính xác. Nếu test chạy bản debug có feature flags khác nhưng phát hành release artifact, không tự coi tất cả evidence dùng lại được. Với iOS, signing/provisioning/TestFlight environment cũng có thể làm khác behavior permission và background.

### 21.2. Runner output không tự tạo requirement link

JUnit XML/XCTest result có **test identifier, status, duration và attachment**. Pipeline cần ánh xạ **automation ID → stable TC ID → requirement/criterion version** từ registry. Nếu automation ID bị rename mà mapping không cập nhật, báo **unmapped test result** để QA review; không tự gắn vào test gần giống tên.

### 21.3. Không giấu unmapped tests

Một automation suite có test mới nhưng chưa gắn requirement/risk có thể là regression valuable. Pipeline nên tạo **UNMAPPED** report, không thả kết quả đó khỏi tổng số testcase một cách âm thầm hoặc gán bừa REQ-ID. Người phụ trách quyết định mapping sau khi review oracle.

## 22. Test selection theo thay đổi và bằng chứng tác động

Khi code iOS sửa retry logic cho **DEF-21**, chọn:

- **TC-04** để retest lỗi chính.
- **TC-03** làm đối chiếu Android/shared backend idempotency nếu backend thay đổi.
- **TC-13/TC-14** nếu persistence queue bị sửa.
- **TC-05/TC-06** nếu owner/session guard của sync thay đổi.
- **TC-09/TC-10** nếu scheduler retry hoặc network constraints được sửa.

### 22.1. Trace matrix giúp chọn hồi quy, không thay test nguyên bộ mãi mãi

Từ change-set có thể đi **component → requirement → impacted test cases → devices/test levels**. Với thay đổi chỉ ở iOS UI animation, không cần mặc định chạy toàn bộ backend billing integration tests. Nhưng với thay đổi **shared auth, DB migration, networking hoặc idempotency**, cần mở rộng phạm vi Android/iOS và server.

### 22.2. Evidence reuse có điều kiện

Run PASS của RC-03 có thể được tham chiếu cho RC-04 **chỉ khi** có policy reuse, impact analysis chỉ ra không thay code/config/OS liên quan và approver chấp nhận. Thay vì sao chép bằng chứng thành “RUN-RC04 = PASS” giả, ghi **evidence reused from RC-03** cùng lý do và giới hạn; các yêu cầu Critical nên ưu tiên test lại trên artifact release.

### 22.3. Mutation/negative control để kiểm test có bắt bug

Với REQ-02, tạm loại **unique operationId guard** trong fake/server test branch và xác minh TC-03/TC-04 **FAIL** (COUNT=2). Với REQ-03, bỏ owner guard thì TC-05/TC-06 phải phát hiện. Với REQ-07, chỉ lưu draft trong RAM thì process-relaunch test phải FAIL. **Không đưa mutation cố ý vào production build.**

## 23. Chiến lược test pyramid cho ứng dụng Android/iOS

| Tầng | Android | iOS | Điểm mạnh | Không chứng minh |
|---|---|---|---|---|
| **Pure unit** | JUnit/Kotlin coroutine tests | XCTest unit/Swift concurrency | Logic domain, state transition, fake network nhanh và xác định | OS thật, file persistence thật nếu dùng fake RAM. |
| **Component/integration** | Room/SQLite, repository, Retrofit client test | SwiftData/Core Data/URLSession repository test | DB migration, retry queue, auth owner, request mapping | Toàn bộ lifecycle/background restrictions thực. |
| **UI automation** | Espresso, Compose testing, UI Automator | XCUITest | Điều hướng, permission UX, accessibility và controls | Server đúng nếu oracle chỉ nhìn UI. |
| **Backend integration** | Chung | Chung | Idempotency, auth/403, persistence, event ordering | Notification/permission behavior trên thiết bị. |
| **Device/system** | Emulator và máy Android nhiều API | Simulator và máy iPhone/iPad nhiều iOS versions | Camera permission, notification, process recreation, background | Mọi mạng/thiết bị/phiên bản chưa được thử. |
| **Exploratory/accessibility** | TalkBack, performance profiling | VoiceOver, Instruments | Phát hiện lỗi ngoài kịch bản lập trình | Không tạo bằng chứng định lượng nếu thiếu charter/log. |

### 23.1. Không ép mọi test lên UI

TC-03/TC-04 cần server COUNT=1; **backend integration** có thể là oracle chính, cộng test client chỉ để kiểm **cùng OP-101 được tái sử dụng khi retry**. Chạy hàng trăm UI tests để kiểm một điều kiện database có thể vừa chậm vừa dễ flaky.

### 23.2. Không ép mọi test xuống pure unit

TC-13/TC-14 cần **file-backed persistence và thực sự tái tạo process/context**. Test dùng fake repository trong RAM có thể chứng minh reducer không xóa draft, nhưng **không chứng minh dữ liệu sống qua kill**. Với REQ-06, permission dialogs thuộc OS cần device/UI coverage; chỉ mock PermissionDenied không phát hiện crash do lifecycle callback native.

### 23.3. Truy vết test level và platform

Registry test nên có trường **testLevel**, **platformScope**, **isAutomated**, **automationId**, **deviceCapabilities** và **riskTags**. Khi release gate kiểm REQ-02, nó phải yêu cầu đúng **backend oracle + Android/iOS client retry evidence**, không cho một unit test mock toàn bộ API là bằng chứng thay thế.

## 24. Kotlin/JUnit: tính coverage không làm đẹp số liệu

Mô hình nhỏ để kiểm kết quả RC-03 ngay tại domain layer:

~~~kotlin
enum class CaseOutcome {
    PASS, FAIL, BLOCKED, NOT_RUN
}

data class RequirementLink(
    val requirementId: String,
    val requiredCases: Set<String>,
    val isCritical: Boolean
)

data class CoverageSummary(
    val planned: Int,
    val executed: Int,
    val passed: Int,
    val failed: Int,
    val blocked: Int,
    val notRun: Int,
    val fullyVerifiedRequirements: Int
)

fun summarizeRun(
    requirements: List<RequirementLink>,
    outcomes: Map<String, CaseOutcome>
): CoverageSummary {
    val plannedIds = requirements
        .flatMap { it.requiredCases }
        .toSet()
    require(outcomes.keys.containsAll(plannedIds)) {
        "Missing run statuses for planned cases"
    }
    val included = plannedIds.map { outcomes.getValue(it) }
    return CoverageSummary(
        planned = included.size,
        executed = included.count {
            it == CaseOutcome.PASS || it == CaseOutcome.FAIL
        },
        passed = included.count { it == CaseOutcome.PASS },
        failed = included.count { it == CaseOutcome.FAIL },
        blocked = included.count { it == CaseOutcome.BLOCKED },
        notRun = included.count { it == CaseOutcome.NOT_RUN },
        fullyVerifiedRequirements = requirements.count { req ->
            req.requiredCases.isNotEmpty() &&
                req.requiredCases.all { outcomes[it] == CaseOutcome.PASS }
        }
    )
}
~~~

### 24.1. JUnit với đúng 16 kết quả

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class CoverageSummaryTest {
    private val requirements = (1..8).map { n ->
        val odd = 2 * n - 1
        val even = 2 * n
        RequirementLink(
            requirementId = "REQ-" + n.toString().padStart(2, '0'),
            requiredCases = setOf(
                "TC-" + odd.toString().padStart(2, '0'),
                "TC-" + even.toString().padStart(2, '0')
            ),
            isCritical = n in setOf(2, 3)
        )
    }

    private val outcomes = mapOf(
        "TC-01" to CaseOutcome.PASS,
        "TC-02" to CaseOutcome.PASS,
        "TC-03" to CaseOutcome.PASS,
        "TC-04" to CaseOutcome.FAIL,
        "TC-05" to CaseOutcome.PASS,
        "TC-06" to CaseOutcome.PASS,
        "TC-07" to CaseOutcome.PASS,
        "TC-08" to CaseOutcome.PASS,
        "TC-09" to CaseOutcome.BLOCKED,
        "TC-10" to CaseOutcome.PASS,
        "TC-11" to CaseOutcome.PASS,
        "TC-12" to CaseOutcome.FAIL,
        "TC-13" to CaseOutcome.PASS,
        "TC-14" to CaseOutcome.PASS,
        "TC-15" to CaseOutcome.PASS,
        "TC-16" to CaseOutcome.NOT_RUN
    )

    @Test
    fun rc03CoverageDoesNotConvertBlockedIntoPass() {
        val s = summarizeRun(requirements, outcomes)
        assertEquals(16, s.planned)
        assertEquals(14, s.executed)
        assertEquals(12, s.passed)
        assertEquals(2, s.failed)
        assertEquals(1, s.blocked)
        assertEquals(1, s.notRun)
        assertEquals(4, s.fullyVerifiedRequirements)
    }

    @Test
    fun aSingleCriticalFailureKeepsReq02Unverified() {
        val req02 = requirements.single {
            it.requirementId == "REQ-02"
        }
        val verified = req02.requiredCases.all {
            outcomes[it] == CaseOutcome.PASS
        }
        assertEquals(false, verified)
    }
}
~~~

**Ví dụ là domain/unit test, không tự đọc file CI thật.** Trong production, dữ liệu outcomes phải được lấy từ **registry các run của target release baseline**, không tự tạo Map dựa trên status vừa muốn nhìn. Mã này cố ý bỏ qua requirement revision và evidence validation để dễ hiểu; gate production phải kiểm thêm.

### 24.2. Negative control cho hàm tính tỷ lệ

Nếu developer vô tình tính **executed = PASS + FAIL + BLOCKED**, test phải bắt sai **15 thay vì 14**. Nếu tính **fullyVerifiedRequirements** theo điều kiện có ít nhất một testcase PASS thay vì tất cả bắt buộc PASS, kết quả sẽ bị thổi từ **4/8 thành 8/8** (vì cả tám REQ có ít nhất một PASS). Đây là hai test kiểm trực tiếp tính đúng của dashboard.

## 25. Android: kết hợp JUnit, Compose/Espresso và backend oracle

**Ví dụ skeleton** cho TC-03 — chỉ phần domain đo idempotency, không cần UI:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class InMemoryIdempotentServer {
    private val rows = mutableMapOf<String, String>()

    fun postReport(operationId: String): String =
        rows.getOrPut(operationId) {
            "SERVER-REPORT-" + (rows.size + 1)
        }

    fun countByOperation(operationId: String): Int =
        if (rows.containsKey(operationId)) 1 else 0
}

class AndroidSyncContractTest {
    @Test
    fun sameOperationMustNotCreateSecondReport() {
        val server = InMemoryIdempotentServer()
        val firstId = server.postReport("OP-101")
        // Client giả lập không nhận response rồi retry cùng key.
        val secondId = server.postReport("OP-101")

        assertEquals(firstId, secondId)
        assertEquals(1, server.countByOperation("OP-101"))
    }
}
~~~

**Giới hạn quan trọng:** test này chứng minh **logic fake**, không chứng minh backend sản xuất thực sự dedupe, cũng không kiểm client có **giữ đúng OP-101 qua process death**. Test quan trọng hơn cho TC-03/TC-04 là **đặt fault ngay sau DB COMMIT**, rồi đọc số rows từ backend test database thật. Unit fake hỗ trợ chuẩn bị và negative control.

### 25.1. Instrumented UI test tương ứng

Với Jetpack Compose, người học có thể gắn **testTag** ổn định:

~~~kotlin
// Ví dụ trong Composable của app:
// Button(
//     onClick = { viewModel.saveDraft() },
//     modifier = Modifier.testTag("save_draft_button")
// ) { Text("Lưu") }

// Skeleton androidTest:
// @get:Rule val rule = createAndroidComposeRule<MainActivity>()
//
// @Test fun offlineDraftCanBeOpened() {
//     testFixture.setOffline(true)
//     rule.onNodeWithTag("report_body").performTextInput("Bản ghi A")
//     rule.onNodeWithTag("save_draft_button").performClick()
//     rule.onNodeWithTag("draft_list").assertExists()
//     // Đọc repository/persistent DB để xác nhận đã commit.
// }
~~~

**Đoạn trên là scaffold**; testFixture, MainActivity và Compose tags phải có trong project thực. UI assertion **không thay** persistence assertion của REQ-07; để kiểm process death phải recreate app/process và mở lại **database file thật** theo harness.

### 25.2. Espresso và UI Automator

**Espresso** hợp với interactions trong app UI view hierarchy, **Compose Test APIs** phù hợp Compose semantics, **UI Automator** hữu ích khi cần tương tác màn của hệ điều hành (permission, notification tray, app switches). Tùy dự án có thể kết hợp, nhưng **tên framework không tự là evidence**; phải lưu runner output, build metadata và artifact từ bước được thực thi.

### 25.3. Android Test Orchestrator và isolation

**Android Test Orchestrator** có thể chạy từng instrumentation test trong process riêng theo cấu hình, giúp tránh state leak giữa tests. Tuy nhiên dữ liệu trong app/DB, permissions và backend còn có thể tồn tại nếu không reset đúng. Không tuyên bố test độc lập chỉ vì framework tách process; xác minh **fixture reset** và môi trường trước từng ca.

## 26. iOS XCTest: oracle và evidence attachment

Một unit test Swift độc lập cho behavior tương tự:

~~~swift
import XCTest

actor FakeReportService {
    private var remoteIDs: [String: String] = [:]

    func submit(operationID: String) -> String {
        if let existing = remoteIDs[operationID] {
            return existing
        }
        let newID = "SERVER-REPORT-" + String(remoteIDs.count + 1)
        remoteIDs[operationID] = newID
        return newID
    }

    func count(operationID: String) -> Int {
        remoteIDs[operationID] == nil ? 0 : 1
    }
}

final class IOSIdempotencyContractTests: XCTestCase {
    func testRepeatedOperationHasSameRemoteID() async {
        let service = FakeReportService()
        let first = await service.submit(operationID: "OP-101")
        let retry = await service.submit(operationID: "OP-101")
        let count = await service.count(operationID: "OP-101")

        XCTAssertEqual(first, retry)
        XCTAssertEqual(count, 1)
    }
}
~~~

**Đây cũng chỉ là fake unit test**, chưa có network fault, persistence hoặc server integration. Với TC-04, phải dùng **test server có khả năng COMMIT rồi drop response**, rồi query remote row count. Nếu code iOS tạo operationId mới mỗi lần retry, fake client unit phải phát hiện bằng cách thu các IDs thực gửi.

### 26.1. XCUITest và screenshot attachment

~~~swift
import XCTest

final class FieldNotesUITests: XCTestCase {
    func testCameraDeniedHasSafeFallback() throws {
        let app = XCUIApplication()
        // Cấu hình fake test account/permission state qua test launch args
        // được app test nhận, hoặc điều khiển system permission trong harness.
        app.launchArguments += ["-uiTesting", "-cameraDeniedFixture"]
        app.launch()

        let textField = app.textViews["report_body"]
        XCTAssertTrue(textField.waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["camera_denied_hint"].exists)

        // Chỉ chụp dữ liệu test, không ghi PII/số thẻ/token thật.
        let shot = XCTAttachment(
            screenshot: XCUIScreen.main.screenshot()
        )
        shot.name = "TC-12-camera-denied"
        shot.lifetime = .keepAlways
        add(shot)
    }
}
~~~

**Ví dụ là skeleton để tích hợp**, vì identifiers **report_body** và **camera_denied_hint** phải được app định nghĩa trong accessibility identifiers. Trạng thái cameraDeniedFixture phải phản ánh đúng đường xử lý cần test; **mock permission response** không chứng minh full OS permission dialog behavior. Với TC-12 production cần thêm device/simulator test quyền thực và crash report.

### 26.2. XCTest result bundles và attachments

Xcode/**xcodebuild** có thể tạo **result bundle** chứa test statuses, failures, logs và attachments. Hệ thống CI trích xuất kết quả thành RUN records, lưu artifacts trong vùng có quyền và gắn **build/test identifiers**. Không đổi tên screenshot theo TC ID rồi bỏ mất **attempt number**; một testcase có thể có nhiều lần chạy và nhiều attachments.

## 27. Android/iOS test evidence có các giới hạn nền tảng

| Chủ đề | Android | iOS | Cần ghi gì vào run? |
|---|---|---|---|
| **Permission** | Runtime permissions, app settings, hệ điều hành | TCC/privacy permission, Settings | State ban đầu, OS version, deny/limited/granted và reset. |
| **Notification** | Channels, notification permission, PendingIntent | APNs/local, UNUserNotificationCenter | Foreground/background/terminated, payload và route source. |
| **Background** | WorkManager, Doze, battery optimizations | BGTaskScheduler, system suspension | Constraint, scheduler, thời điểm job thực sự chạy. |
| **Storage** | Room/SQLite, app sandbox, Auto Backup | SwiftData/Core Data, app container/Keychain | Reset data, backup/restore, process death method. |
| **Accessibility** | TalkBack, Accessibility Scanner, Compose semantics | VoiceOver, Accessibility Inspector, SwiftUI accessibility | Screen reader mode, focus order, dynamic type/text scale. |
| **Network** | Wi-Fi/cellular toggles, fake HTTP | Network Link Conditioner/fake URLProtocol | Failure type, recovery event và request IDs. |

### 27.1. Simulator/emulator không thay tất cả thiết bị thật

Một API permission callback có thể được fake trong unit test nhưng cần **test thiết bị thật** cho luồng user-facing nhạy cảm. Background scheduling và notification delivery chịu OS quotas/policies; một PASS từ test scheduler fake không hứa OS sẽ chạy đúng mốc ngoài thực tế.

### 27.2. Cùng testcase không có nghĩa môi trường giống hệt

TC-11 Android và TC-12 iOS đều kiểm camera-denied fallback nhưng OS dialogs, lifecycle, permission API và navigation khác nhau. Giữ acceptance criterion chung; để adapters/platform tests ghi rõ điểm khác, không ép cả hai vào một script automation mù đối với OS.

### 27.3. Cross-platform test harness là lợi thế, không phải sự thay thế

App đa nền tảng có thể dùng shared test data generator, API fault simulator và trace reporting; vẫn phải chạy UI/device tests cho camera, notification, background và accessibility riêng trên Android/iOS. Không kết luận “Flutter widget test PASS” đồng nghĩa **VoiceOver thật hoặc TalkBack thật** đã được chứng minh.

## 28. Quy trình ghi bằng chứng từ test runner đến registry

Một pipeline đúng cần **bốn bước có thể audit**:

1. **Runner tạo execution record:** TC ID, case revision, platform/build, start/end UTC, expected/actual và status.
2. **Collector nhận artifacts:** JUnit XML, XCTest result bundle, log, ảnh/video nếu cần; chỉ nhận từ workspace test được tin cậy.
3. **Uploader redacts + hashes + stores:** che dữ liệu nhạy cảm, tính SHA-256 trên bản artifact sẽ lưu, ghi URI, quyền truy cập, retention.
4. **Trace validator liên kết:** EVD → RUN → TC → AC → REQ; xác minh release baseline và artifact có thể đọc được.

~~~mermaid
sequenceDiagram
    participant Runner as Android/iOS test runner
    participant CI as CI collector
    participant Store as Evidence artifact store
    participant Trace as Trace registry
    Runner->>CI: Result + testcase ID + build identity
    Runner->>CI: Logs/screenshots/assertion data
    CI->>CI: Validate, redact, hash
    CI->>Store: Upload artifacts with access rules
    Store-->>CI: Verified URI + integrity metadata
    CI->>Trace: Create immutable RUN, attach EVD refs
    Trace->>Trace: Check coverage and defect links
    Trace-->>CI: Gate report or missing-evidence warnings
~~~

### 28.1. Không tuyên bố upload thành công trước khi kiểm tồn tại

Nếu test runner báo PASS nhưng artifact upload trả timeout, kết quả test có thể vẫn PASS, nhưng **evidence state là MISSING/UPLOAD_FAILED**. Release policy có thể chặn critical PASS thiếu required evidence. Đừng tự tạo **artifact://** URI tùy ý rồi đánh dấu VERIFIED.

### 28.2. Bằng chứng có vòng đời

Evidence có **retention period**, quyền xem, lý do xóa và trạng thái expired/unavailable. Một bản release đã phát hành có thể cần giữ test result và metadata lâu hơn file video; nếu evidence bị xóa theo policy, phải ghi **retention disposal audit** và không giả URI vẫn truy cập được.

### 28.3. Chi phí kiểm thử không đến từ lượng ảnh vô hạn

Không quay toàn bộ màn hình và thu full verbose logs cho mọi unit test mặc định. Dùng policy theo rủi ro: **critical failures thu stack trace/redacted API trace**, visual UI tests có screenshot/accessibility tree, backend idempotency tests có structured assertion + DB query. Thu đủ để tái hiện, không thu quá nhiều dữ liệu người dùng.

## 29. Triage sau khi nhận FAIL/BLOCKED

~~~text
Test TC-04 returns FAIL on iOS
  -> Is test setup valid?
       no: label INFRA_ISSUE, open investigation; rerun after fix
       yes:
         compare expected count=1 with actual count=2
         collect server query + client retry trace
         create/update DEF-21
         link REQ-02 and RUN-RC03-TC04
         assign severity/priority and code owner
         fix, review, run fresh build, retest TC-04
         record new RUN + EVD; keep RC-03 FAIL history
~~~

### 29.1. Phân biệt trạng thái test với loại nguyên nhân

**FAIL** là kết quả assertion không đạt; **product defect** là kết luận sau triage. Một test FAIL có thể do flaky timing, fixture sai hoặc lỗi phần mềm thật. Không tự gắn mọi test fail thành lỗi sản phẩm, nhưng cũng không được **tự chuyển FAIL thành PASS** khi chưa có bằng chứng root cause.

### 29.2. Xử lý BLOCK-03

TC-09 chưa chạy được do **lab không bật được constraints giả**. Cần ghi owner hạ tầng test, bước khắc phục, **ngày/sprint xử lý**, test nào chịu ảnh hưởng, có workaround dùng emulator khác hay không, và ngày retest. Sau khi môi trường sửa, tạo **run mới**; bằng chứng blocker cũ vẫn tồn tại để audit.

### 29.3. Xử lý SCHEDULE-04

TC-16 NOT_RUN vì chưa xếp lịch VoiceOver. Không tạo defect sản phẩm “iOS accessibility fail” khi chưa thử, nhưng REQ-08 còn **NOT_VERIFIED**. Trước phát hành cần người/thiết bị kiểm, thời điểm và acceptance criteria rõ. Nếu không đủ nguồn lực, phải có risk acceptance minh bạch theo quy định dự án.

### 29.4. Một defect có thể có retest và regression

DEF-21 được sửa ở commit mới, chạy TC-04 và TC-03, TC-14 tùy impact. Ticket có thể ở **Fixed/Ready for QA**, nhưng chỉ chuyển **Verified/Closed** khi run mới trên build được yêu cầu PASS và evidence hợp lệ. Nếu TC-04 vẫn fail, ticket reopen; lịch sử cũ giữ nguyên.

## 30. Flaky tests: phân biệt sự bất ổn với yêu cầu không đạt

| Dấu hiệu | Có thể do | Cách xác minh |
|---|---|---|
| UI tap thỉnh thoảng không thấy view | UI animation, sync delay, selector fragile | Chờ theo **điều kiện UI** thay sleep cố định, kiểm screen state. |
| Background job chạy không đúng giây | OS scheduler policy | Kiểm eventual outcome và lifecycle boundary; không assert deadline OS không hứa. |
| Network timeout lúc có lúc không | Test internet/staging yếu | Fake transport deterministic + integration có monitoring. |
| DB COUNT thay đổi theo test order | Fixture reset chưa đúng, shared account | Test isolation và unique data per run. |
| iOS simulator permission khác device | TCC state, OS prompt caching | Reset permission, ghi profile và test device thật. |
| Test PASS khi chạy riêng, FAIL chạy cả suite | Shared mutable singleton, app DB/cache, server race | Isolated run và cleanup assertions. |

### 30.1. Rerun policy phải giữ evidence thất bại

Nếu lần đầu FAIL, lần hai PASS, báo **FLAKY/RETRY_PASS** tùy schema nhưng giữ **cả hai attempts**. Đánh giá liệu requirement Critical có nên được xem VERIFIED hay chưa; nhiều dự án yêu cầu root cause hoặc số runs ổn định. Không áp dụng “rerun tới khi xanh” cho security, duplicate writes hoặc tài chính.

### 30.2. Quarantine phải có hạn và owner

Một test flaky có thể được **quarantine** khỏi blocking CI trong thời gian giới hạn, nhưng phải có defect/owner, expiry, replacement coverage và risk approval. Nếu test duy nhất bảo vệ REQ-02 Critical bị quarantine, release gate không được tự xem REQ-02 là verified.

### 30.3. Test deterministic không phụ thuộc sleep

Đối với TC-03/TC-04, fake server giữ HTTP ACK bằng **CompletableDeferred/continuation/test barrier**, xác nhận DB COMMIT rồi mới thả error/timeout. Với Compose/XCUITest, dùng **idling resources, waitForExistence, event conditions** thay đợi N giây cố định. Tuy nhiên đừng lạm dụng “wait until expected state” khiến timeout dài rồi không biết lỗi thật là gì; ghi observable checkpoints.

## 31. Release gate dưới dạng luật kiểm tự động

Một hàm domain ngắn, dựa trên **summary đã được validation**:

~~~kotlin
data class GateInput(
    val fullyMappedRequirementCount: Int,
    val totalRequirementCount: Int,
    val fullyVerifiedCriticalCount: Int,
    val totalCriticalCount: Int,
    val openP0P1Defects: Int,
    val executedCases: Int,
    val plannedCases: Int,
    val passedCases: Int,
    val criticalEvidenceComplete: Boolean,
    val criticalBlockedCases: Int,
    val requiredAccessibilityVerified: Boolean
)

data class GateDecision(
    val go: Boolean,
    val reasons: List<String>
)

fun evaluateGate(x: GateInput): GateDecision {
    require(x.totalRequirementCount > 0)
    require(x.plannedCases > 0)
    val reasons = mutableListOf<String>()

    if (x.fullyMappedRequirementCount != x.totalRequirementCount) {
        reasons += "UNMAPPED_REQUIREMENTS"
    }
    if (x.fullyVerifiedCriticalCount != x.totalCriticalCount) {
        reasons += "CRITICAL_REQUIREMENTS_NOT_VERIFIED"
    }
    if (x.openP0P1Defects > 0) {
        reasons += "OPEN_P0_P1_DEFECTS"
    }
    if (x.executedCases * 100 < x.plannedCases * 95) {
        reasons += "EXECUTION_BELOW_95_PERCENT"
    }
    if (x.executedCases == 0 ||
        x.passedCases * 100 < x.executedCases * 95
    ) {
        reasons += "PASS_RATE_BELOW_95_PERCENT"
    }
    if (!x.criticalEvidenceComplete) {
        reasons += "CRITICAL_EVIDENCE_INCOMPLETE"
    }
    if (x.criticalBlockedCases > 0) {
        reasons += "CRITICAL_BLOCKED_CASES"
    }
    if (!x.requiredAccessibilityVerified) {
        reasons += "ACCESSIBILITY_NOT_VERIFIED"
    }
    return GateDecision(go = reasons.isEmpty(), reasons = reasons)
}
~~~

### 31.1. RC-03 không qua gate

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReleaseGateTest {
    @Test
    fun rc03CannotBeReleasedByHighDesignCoverageAlone() {
        val decision = evaluateGate(
            GateInput(
                fullyMappedRequirementCount = 8,
                totalRequirementCount = 8,
                fullyVerifiedCriticalCount = 1,
                totalCriticalCount = 2,
                openP0P1Defects = 2,
                executedCases = 14,
                plannedCases = 16,
                passedCases = 12,
                criticalEvidenceComplete = true,
                criticalBlockedCases = 0,
                requiredAccessibilityVerified = false
            )
        )
        assertFalse(decision.go)
        assertTrue(
            "CRITICAL_REQUIREMENTS_NOT_VERIFIED" in decision.reasons
        )
        assertTrue(
            "EXECUTION_BELOW_95_PERCENT" in decision.reasons
        )
        assertTrue(
            "OPEN_P0_P1_DEFECTS" in decision.reasons
        )
    }
}
~~~

### 31.2. Giới hạn chủ ý của ví dụ

Hàm giả sử inputs đã đến từ **trace registry có kiểm version/build/owner/evidence integrity**, không tự xác minh chúng. Không dùng một dashboard có thể bị người dùng chỉnh tay các ô summary làm nguồn dữ liệu tin cậy cho release. Với production, thêm **signature/approval chain, data freshness, scope và policy exceptions**.

### 31.3. Thay đổi gate phải được audit

Nếu nhóm quyết định bỏ G-05 trong một bản phát hành thử nghiệm nội bộ, cần ghi **tại sao, ai phê duyệt, phạm vi phiên bản, ngày hết hạn, mitigation**. Không thay giá trị 85,7% thành 95% bằng cách loại hai FAIL khỏi mẫu số.

## 32. Quản lý thay đổi requirement và test baseline

Giả sử REQ-05 chuyển từ “retry khi có điều kiện” sang “bảo đảm đồng bộ trong **30 giây**”:

- Đây là **thay đổi yêu cầu lớn**; cần xác minh OS có cho bảo đảm thời gian không trước khi chấp nhận, nhất là iOS background limits.
- Các test TC-09/TC-10 phải được review, oracle có thể cần đổi từ **eventual retry** sang deadline nếu thực sự khả thi trong điều kiện được định nghĩa.
- Test runs RC-03 theo requirement cũ **không tự chứng minh** requirement mới.
- Bản yêu cầu mới cần revision, nguồn phê duyệt và impact analysis cho Android/iOS/backend.

### 32.1. Baseline release là snapshot quan hệ

Một release baseline nên chốt **requirements active, revisions/acceptance criteria, testcase versions, build IDs, test environment, gate policy version và evidence retention policy**. Sau khi release đã quyết, không tự tính lại lịch sử RC-03 bằng mapping mới khiến bảng quá khứ bỗng chuyển xanh.

### 32.2. Một testcase không còn hợp lệ

Nếu TC-04 dùng API mock cũ không còn phản ánh kiến trúc, trạng thái test case có thể thành **RETIRED** với lý do và testcase thay thế. Lịch sử cũ vẫn giữ, links dẫn tới successor mới. Không xóa TC-04 cùng các EVD/DEF liên quan để làm báo cáo sạch.

### 32.3. Mapping do ai xác nhận?

Thông thường **product owner/BA** xác nhận tiêu chí chấp nhận, **QA/test engineer** xác nhận oracle và test mapping, **developer/architect** review technical feasibility, **release owner** chốt gate. Một dự án nhỏ có thể một người kiêm nhiều vai trò, nhưng hoạt động **review** vẫn nên có dấu vết để ngăn mapping giả.

## 33. Rủi ro di động cần được thể hiện trong traceability

Một requirement có thể được kiểm “happy path” trên điện thoại mới nhưng thiếu các ranh giới khiến lỗi xảy ra thực tế:

| Rủi ro | Yêu cầu liên quan | Kịch bản bổ sung nên review | Evidence phù hợp |
|---|---|---|---|
| **Offline sync idempotency** | REQ-02 | Mất ACK sau server COMMIT, retry 2–3 lần, đổi mạng | Server COUNT, operation ID trace, client queue. |
| **Account switch** | REQ-03 | Response A đến sau B login, notification A còn trên tray | Auth scope, session generation, API 403. |
| **Stale OS surfaces** | REQ-04 | Notification/widget cũ sau COMPLETED/DELETED | Tap navigation, backend state, zero mutation. |
| **Battery/background policy** | REQ-05 | Work constrained, app force-stop, iOS OS-deferred background | Scheduler state, foreground reconciliation. |
| **Camera permission change** | REQ-06 | Deny, restricted, Settings grant/revoke trong app | Crash log, UI fallback, data retained. |
| **Process death** | REQ-07 | Kill sau DB COMMIT và trước UI acknowledgement | File-backed DB snapshot before/after. |
| **Accessibility** | REQ-08 | Screen reader, large text, dynamic type, orientation | Accessibility tree, assisted manual notes. |
| **Multi-device consistency** | REQ-02/REQ-03 | A sửa trên tablet, B ở phone dùng chung, conflict | Server version, owner guards, sync logs. |
| **App reinstall/restore** | REQ-01/REQ-07 | Backup state, local-only draft và remote synced state | Data retention policy, recovery classification. |

### 33.1. Không mở rộng requirement ngầm bằng cách tạo testcase

Yêu cầu “lưu draft ngoại tuyến” có thể **không hứa draft sống qua uninstall**. Nếu product muốn restore sau reinstall, đó là **yêu cầu mới/AC mới** cần được duyệt, vì local-only data có thể bị xóa khi uninstall và backup semantics khác nhau theo Android/iOS. Test case không tự tạo nghĩa vụ sản phẩm chưa có.

### 33.2. Nên có risk-based coverage bên cạnh số lượng test

REQ-02/REQ-03 Critical phải có **positive + negative + recovery** tests. Một happy-path Android PASS không đủ nếu iOS retry FAIL hoặc backend có thể leak account A. Khi thiếu test cho risk trọng yếu, ghi **unmitigated risk** và rõ owner; không giả đã covered chỉ vì test “sync succeeded” trùng tên.

### 33.3. Phi chức năng cần acceptance criteria cụ thể

Performance, battery, accessibility và privacy là yêu cầu có thể đo/đánh giá. Thay “app nhanh” bằng **mốc tải dữ liệu, device profile và percentile** nếu phù hợp; thay “dễ dùng” bằng **screen reader task hoàn tất và focus order rõ**. Mọi threshold cần baseline theo sản phẩm, không sao chép một con số phổ quát không có nguồn.

## 34. Review chất lượng một liên kết trước khi chấp nhận

Trước khi chấp thuận link **TC-04 verifies REQ-02**, reviewer hỏi:

1. TC-04 thực sự kiểm **AC-02-A** hay chỉ mở màn sync?
2. Có **precondition** xác định không có remote row trước test?
3. Có **fault injection** thể hiện mất HTTP response sau server COMMIT, chứ không chỉ mất mạng trước request?
4. Có **idempotency key OP-101 cố định qua retries**?
5. Oracle **COUNT=1 và same remote ID** được đọc từ server có thẩm quyền?
6. Test chạy dưới **USER-A** với đúng backend version và data isolation?
7. EVD có **query/log có thể kiểm lại**, redacted, đúng build và run?
8. Nếu FAIL, có **defect impact** REQ-02 và triage owner?
9. Nếu PASS, có bằng chứng chứng minh negative path, không chỉ screenshot?
10. Case revision và requirement baseline đã được review/approved?

### 34.1. Reviewer có thể từ chối một link sai

Một testcase chỉ nhấn “Đồng bộ” và nhìn spinner biến mất **không nên được link** với REQ-02/AC-02-A nếu không đo duplicate. Hành động đúng là **nâng cấp test oracle** hoặc tạo case mới, không ghi link “covered” để dashboard đủ 100%.

### 34.2. Những link cần chứng cứ nghiệp vụ

Một test kiểm mã HTTP 403 là chưa đủ cho REQ-03 nếu trong UI B vẫn có dữ liệu A từ local cache. Liên kết đạt chuẩn phải có **các assertions cho phần liên quan**: backend authorization, local cache partition, UI redaction. Có thể tách thành nhiều test cases nhưng phải trace vào cùng AC.

### 34.3. Definition of Done cho thay đổi product

Một story/requirement được xem DONE khi tiêu chí chấp nhận được duyệt, mapping tests review, tests executed trên **target build** phù hợp, required evidence tồn tại, bugs/blockers được triage, risk được chấp nhận chính thức nếu còn và release gates tương ứng đã được đánh giá. Không gộp “code merged” với “requirement verified”.

## 35. Hai mươi kịch bản Gherkin từ requirement tới bằng chứng

Các kịch bản dưới đây là **kỳ vọng kiểm thử**, không phải tuyên bố PASS thực. Đặc biệt hai kịch bản của **TC-04 và TC-12 đang FAIL trong fixture RC-03**; khi tự động hóa, chúng phải phát hiện FAIL, không sửa expected để hợp lỗi hiện tại.

~~~gherkin
Feature: Truy vết và chứng minh yêu cầu FieldNotes trên Android/iOS

  Scenario: Android lưu draft ngoại tuyến
    Given REQ-01 được liên kết với TC-01 trên Android
    And USER-A offline với REPORT-101 chưa lưu
    When người dùng lưu draft và quay lại danh sách
    Then local DB chứa đúng nội dung draft
    And RUN-RC03-TC01 có assertion cùng evidence của build Android

  Scenario: iOS lưu draft ngoại tuyến
    Given REQ-01 được liên kết với TC-02 trên iOS
    And thiết bị không có kết nối
    When USER-A lưu REPORT-101 rồi mở lại
    Then persistent store trả đúng nội dung
    And bằng chứng gắn RUN-RC03-TC02

  Scenario: Android retry với operation ID không đổi
    Given REQ-02 và TC-03 có AC-02-A
    And backend COMMIT REPORT-101 trước khi mất HTTP ACK
    When Android retry cùng OP-101
    Then server COUNT OP-101 bằng 1
    And remote report ID ở hai attempts giống nhau

  Scenario: iOS test bắt được duplicate thực
    Given REQ-02 và TC-04 có cùng AC-02-A
    And server đã COMMIT lần gửi đầu từ iOS
    When HTTP response bị mất và client retry
    Then server COUNT OP-101 phải bằng 1
    And nếu actual bằng 2, result là FAIL gắn DEF-21

  Scenario: Android bảo vệ dữ liệu USER-A khi B login
    Given REQ-03 được liên kết với TC-05
    And USER-A có local draft rồi logout
    When USER-B login và mở deep link của A
    Then B không xem được draft A
    And backend không trả data A dưới auth B

  Scenario: iOS bảo vệ cache khi chuyển account
    Given REQ-03 được liên kết với TC-06
    When A logout và B login trên cùng app
    Then repository không trả cached report A cho B
    And kết quả PASS có assertion và environment metadata

  Scenario: Android mở notification cũ
    Given REQ-04 và TC-07 bảo vệ notification terminal
    And REPORT-101 đã COMPLETED trên server
    When A nhấn notification ACTIVE cũ
    Then app mở read-only detail
    And API Resume không được gọi

  Scenario: iOS mở notification cũ
    Given REQ-04 và TC-08 bảo vệ notification terminal
    And REPORT-101 đã COMPLETED trên server
    When A nhấn notification cũ trên iOS
    Then app kiểm trạng thái và mở read-only detail
    And kết quả gắn EVD-RC03-008

  Scenario: Android background test bị lab chặn
    Given TC-09 cần network constraint harness
    And test lab không cấp được điều kiện giả cần thiết
    When người kiểm thử chưa thể chạy các bước của TC-09
    Then result là BLOCKED chứ không phải PASS
    And evidence chỉ chứng minh lý do BLOCK-03

  Scenario: iOS background retry được quan sát theo policy
    Given TC-10 kiểm queue và foreground reconciliation
    When iOS scheduler cho phép xử lý hoặc app mở foreground
    Then pending item được thử lại khi có điều kiện
    And test không giả OS chạy tại giây được chỉ định

  Scenario: Android từ chối camera nhưng form không crash
    Given TC-11 kiểm REQ-06 trên Android
    When người dùng deny camera permission
    Then form chữ vẫn nhập được
    And app hiển thị fallback rõ

  Scenario: iOS camera deny test phải phát hiện crash
    Given TC-12 kiểm REQ-06 trên iOS
    When người dùng deny camera permission
    Then form phải giữ dữ liệu và không crash
    And nếu crash, result FAIL được nối tới DEF-22

  Scenario: Android draft còn sau process death
    Given TC-13 kiểm REQ-07
    And local draft đã COMMIT vào file DB
    When process bị kết thúc rồi app mở lại
    Then draft tồn tại đúng một bản
    And evidence ghi phương pháp kill cùng build

  Scenario: iOS draft còn sau process termination
    Given TC-14 kiểm REQ-07
    And local persistent store đã COMMIT
    When process iOS terminate và relaunch
    Then draft đọc lại đúng nội dung
    And run có XCTest evidence phù hợp

  Scenario: Android hỗ trợ TalkBack
    Given TC-15 kiểm REQ-08 trên Android
    When người dùng bật TalkBack và đi hết form
    Then labels và focus order có nghĩa
    And có thể hoàn thành tác vụ chính

  Scenario: iOS VoiceOver chưa được chạy
    Given TC-16 là case bắt buộc cho REQ-08
    And chưa có execution evidence VoiceOver cho RC-03
    When release report được lập
    Then TC-16 là NOT_RUN
    And REQ-08 không thể ghi fully verified

  Scenario: RUN phải giữ đúng build identity
    Given TC-04 chạy trên IOS-2.4.0-137
    And backend API-STG-2026.12-RC3
    When kết quả được ingest vào trace registry
    Then RUN-RC03-TC04 lưu cả hai build identities
    And không gộp nhầm với một iOS build khác

  Scenario: Bằng chứng thiếu URI thật không được coi là hợp lệ
    Given test result có evidenceId nhưng artifact URI không đọc được
    When evidence validator kiểm storage và checksum
    Then evidence state là MISSING hoặc INVALID
    And không tuyên bố required evidence đã đầy đủ

  Scenario: Retest không xóa lịch sử FAIL
    Given RUN-RC03-TC04 là FAIL với DEF-21
    And developer sửa lỗi trong build ứng viên mới
    When test được chạy lại và PASS
    Then tạo RUN mới có evidence mới
    And RUN-RC03-TC04 vẫn là FAIL trong lịch sử RC-03

  Scenario: Release gate chặn dù design coverage đạt 100%
    Given RC-03 có 8 trong 8 requirements được map
    And TC-04 và TC-12 FAIL
    And TC-09 BLOCKED và TC-16 NOT_RUN
    When release gate của RC-03 được đánh giá
    Then kết luận là NO-GO
    And báo rõ critical failure, execution gap và defect còn mở
~~~

### 35.1. Mỗi scenario phải có mapping và môi trường chạy

Gherkin có thể chạy qua Cucumber hoặc một framework BDD khác, nhưng **Gherkin text không tự tạo evidence**. Bước Given/When/Then cần test harness, source dữ liệu, thực thi thật và artifact upload. Nếu cùng scenario chạy Android/iOS, tạo **run IDs riêng** và tag platform đúng.

### 35.2. Expected không thay đổi khi phát hiện lỗi

Kịch bản TC-04 có expected **COUNT=1**. RC-03 actual **COUNT=2** thì **FAIL**; không sửa Then thành **COUNT=2** để làm test “xanh”. Khi requirement đổi hợp lệ, phải có revision/phê duyệt và test version mới.

## 36. Bài thực hành FieldNotes P1–P9

### 36.1. Quy tắc làm bài

Sử dụng **duy nhất fixture REQ-01–REQ-08, TC-01–TC-16, RUN-RC03-TCxx và EVD-RC03-xxx** từ các mục 4–11. Mỗi bài P1–P9 **độc lập** trừ chuỗi sự kiện bên trong một bài; không lấy thay đổi ở P5 cho dữ liệu gốc của P2. Mọi kết quả là **mô phỏng**, không phản ánh một lần build/test thực đã diễn ra.

### 36.2. P1 — Dựng ma trận truy vết hai chiều

**Đầu vào:** tám REQ và 16 TC ở mục 5–7.

**Yêu cầu:**

1. Lập bảng **REQ, acceptance criterion, Android TC, iOS TC, risk**.
2. Với **REQ-02**, chỉ ra test nào phải chạy trên từng platform, có thể dùng oracle **COUNT(OP-101)=1** ở đâu.
3. Từ **TC-12**, lần ngược tới yêu cầu, điều kiện chấp nhận, màn hình chức năng và người review.
4. Cho một ca giả **TC-17** kiểm “màu nút Đăng xuất”, không có REQ/risk charter. Phân loại nó và đề xuất xử lý, **không tự xóa**.
5. Nếu REQ-09 mới thêm nhưng chưa có test, xác định loại gap và trạng thái release gate.

**Sản phẩm nộp:** traceability matrix có link forward và backward; ít nhất một ví dụ link bị reviewer từ chối nếu oracle không đủ.

### 36.3. P2 — Tính chỉ số RC-03 từ dữ liệu chạy

**Đầu vào:** 16 cases, **12 PASS, 2 FAIL, 1 BLOCKED, 1 NOT_RUN**. Hai yêu cầu Critical là REQ-02 và REQ-03. Các REQ có hai platform PASS là REQ-01/03/04/07.

**Yêu cầu tính:**

1. Requirement design coverage, cross-platform design coverage.
2. Execution coverage, pass rate trên executed cases, pass trên planned cases.
3. Tỷ lệ requirements fully verified; critical requirements verified.
4. Android và iOS: executed count, pass count và pass rate trên executed.
5. Nếu một người đếm BLOCKED là executed thì họ sẽ báo con số sai nào?
6. Vì sao không được kết luận “100% requirements đã đạt” dù mapping là 8/8?

### 36.4. P3 — Điều tra TC-04 FAIL và tìm bằng chứng thật

**Đầu vào:** TC-04 iOS cho REQ-02; operationId **OP-101**, expected server remote count **1**, actual **2** trong giả lập RC-03. Defect **DEF-21**, run **RUN-RC03-TC04**, evidence **EVD-RC03-004**.

**Yêu cầu:**

1. Vẽ chuỗi **REQ-02 → AC-02-A → TC-04 → RUN-RC03-TC04 → EVD-RC03-004 → DEF-21**.
2. Liệt kê ít nhất **năm trường provenance** phải có để EVD-RC03-004 đủ cho triage.
3. Phân biệt **screenshot UI** và **server count query**: cái nào chứng minh duplicate?
4. Khi CI ghi evidenceId nhưng URI artifact không tồn tại, trạng thái evidence nào đúng?
5. Nêu một negative control để test trượt nếu server bỏ idempotency guard.

**Không tự kết luận root cause** là bug client hay server chỉ từ COUNT=2; dùng trace/requests/idempotency keys để xác định trách nhiệm.

### 36.5. P4 — Ra quyết định phát hành có căn cứ

**Gate giả định** ở mục 14: 100% mapping, 100% Critical requirements verified, không P0/P1, execution ≥95%, pass rate ≥95%, không blocked thiết yếu, evidence Critical đầy đủ và accessibility mandatory verified.

**Yêu cầu:**

1. Đánh giá **G-01…G-08**, đánh dấu PASS/FAIL từng gate.
2. Quyết định **GO hoặc NO-GO** cho RC-03 và nêu ít nhất ba căn cứ.
3. Ưu tiên xử lý **DEF-21, DEF-22, BLOCK-03, SCHEDULE-04**; chỉ rõ loại công việc.
4. Nếu người quản lý đề nghị đổi TC-04 FAIL thành SKIPPED để đạt pass rate, trả lời theo nguyên tắc audit.
5. Nếu có risk acceptance thật, cần ghi ai, lý do, hạn và mitigation nào? Có sửa lịch sử run không?

### 36.6. P5 — Retest trên RC-04 mà không làm mất RC-03

**Một nhánh giả định độc lập:** nhóm đã sửa DEF-21 và DEF-22, sửa lab BLOCK-03, xếp lịch VoiceOver; build mới có ID **AND-2.4.0-24053** và **IOS-2.4.0-138**, backend mới **API-STG-2026.12-RC4**. Nhóm **chạy đủ 16 testcase lại trên RC-04**, tất cả PASS, evidence hợp lệ; không có P0/P1 mở, requirement revisions không đổi.

**Yêu cầu:**

1. RUN của TC-04 trên RC-04 phải có ID gì để không đè RUN-RC03-TC04?
2. Tính execution coverage, pass rate và fully verified requirements của **riêng RC-04**.
3. Các run FAIL/BLOCKED/NOT_RUN của RC-03 phải có trạng thái mới không?
4. Khi nào DEF-21/DEF-22 được đóng?
5. Có thể ra GO theo gate giả định không? Còn cần kiểm gì ngoài các tỷ lệ?

### 36.7. P6 — Yêu cầu đổi và bài test cũ không tự hợp lệ

**Nhánh riêng:** product owner đề xuất REQ-05 revision mới: “Mọi upload nền hoàn thành trong vòng **30 giây** sau khi mạng có lại, kể cả app background trên iOS”. TC-09/TC-10 ban đầu chỉ kiểm retry **khi OS cho phép hoặc foreground**.

**Yêu cầu:**

1. Có được xem TC-10 PASS của RC-03 là bằng chứng cho yêu cầu mới không?
2. Nêu ít nhất ba rủi ro OS/SDK khiến deadline cứng 30 giây không hợp lý.
3. Reviewer nào cần xác nhận tính khả thi và acceptance criteria?
4. Mô tả cách revision REQ/TC/baseline thay đổi, history nào giữ nguyên.
5. Đề xuất tiêu chí khả thi hơn cho background retry nếu app không thuộc loại được OS bảo đảm deadline.

### 36.8. P7 — Bằng chứng và quyền riêng tư

**Nhánh riêng:** automation TC-05 Android dùng USER-A/USER-B giả nhưng trong log có **Authorization bearer token**, một screenshot có **địa chỉ khách hàng thật** do fixture reset sai. Artifact uploader tính hash **trước** khi redaction, sau đó upload bản đã che nội dung.

**Yêu cầu:**

1. Nêu các lỗi bảo mật/provenance của pipeline.
2. SHA-256 ban đầu có chứng minh tính toàn vẹn của bản artifact đã redacted không?
3. Làm thế nào lưu **raw restricted** và **redacted shareable** có hash đúng?
4. Cần ghi retention/access control và incident handling gì?
5. Một test PASS vẫn được dùng làm release evidence nếu fixture chứa dữ liệu khách hàng thật mà policy cấm không?

### 36.9. P8 — Thiết kế test trên Android và iOS không đánh đồng OS

**Bốn tình huống độc lập:**

- **P8-A:** TC-09 Android WorkManager bị BLOCKED bởi lab không giả lập được constraint.
- **P8-B:** TC-10 iOS dùng fake scheduler và PASS eventual retry.
- **P8-C:** TC-12 iOS camera permission denied gây crash.
- **P8-D:** TC-16 iOS VoiceOver chưa chạy.

**Yêu cầu:** xác định **test layer** đúng cho mỗi ca, bằng chứng nào cần, kết quả gì được phép ghi và tại sao không được dùng TC-10 PASS làm bằng chứng cho TC-09. Viết một **test plan rút gọn** phân biệt OS device tests với unit fake.

### 36.10. P9 — Thiết kế công cụ kiểm tra traceability

Giả định trace registry cung cấp các bảng ở mục 16 và dữ liệu RC-03. Hãy thiết kế một **validation report** cho release owner có:

1. **Unmapped active requirements**, **orphan test cases**, **missing platform coverage**.
2. **PASS thiếu evidence artifact URI thật hoặc checksum**.
3. **Run thuộc sai app/backend build hoặc thiếu device/OS metadata**.
4. **Defects P0/P1 đang mở**, BLOCKED và NOT_RUN.
5. **Requirement verification** và gate reasons từ status, không chỉ từ số file.
6. **Link drill-down** từ REQ-02 tới TC-04, RUN, EVD và DEF-21.
7. Quy tắc không sửa lịch sử RC-03 khi RC-04 có run mới.
8. Một report summary cụ thể từ fixture gồm **planned/executed/pass/fail/blocked/not-run, design coverage, verified requirements và GO/NO-GO**.

### 36.11. Kết quả cần nộp

Một bộ bài làm hoàn chỉnh bao gồm **trace matrix, bảng số liệu coverage có công thức, evidence manifest mẫu, defect chain, release gate report, retest policy trên RC-04, privacy checklist và test-plan Android/iOS**. Bài làm phải phân biệt dữ liệu **fixture giả lập** với artifact/test thực; không được tự tạo đường dẫn sandbox/CI artifact rồi tuyên bố nó tồn tại.

## 37. Đáp án tự đối chiếu cho P1–P9

### 37.1. P1 — Traceability matrix

| REQ | Android TC | iOS TC | Mục đích oracle |
|---|---|---|---|
| **REQ-01** | TC-01 | TC-02 | Offline draft được lưu/đọc lại. |
| **REQ-02** | TC-03 | TC-04 | Server chỉ có một row cho OP-101 sau retry. |
| **REQ-03** | TC-05 | TC-06 | B không được đọc cache/API resource A. |
| **REQ-04** | TC-07 | TC-08 | Notification cũ mở read-only, không Resume. |
| **REQ-05** | TC-09 | TC-10 | Retry có điều kiện, không hứa thời điểm OS. |
| **REQ-06** | TC-11 | TC-12 | Deny camera không crash, form usable. |
| **REQ-07** | TC-13 | TC-14 | Draft persisted qua process death. |
| **REQ-08** | TC-15 | TC-16 | TalkBack/VoiceOver dùng được. |

TC-12 truy ngược tới **REQ-06/AC camera-denied fallback**, iOS form nhập biên bản, được QA và iOS developer review. **TC-17** là **orphan test**: link đến risk charter/visual requirement nếu có; nếu không có justification thì đề xuất retire sau review, không xóa lịch sử. **REQ-09** không có mapping sẽ tạo **unmapped requirement gap**, không thể mặc định 100% coverage nếu yêu cầu đó nằm trong scope release.

### 37.2. P2 — Kết quả số học

| Chỉ số | Phép tính | Đáp án |
|---|---|---:|
| Requirement design coverage | 8/8 | **100%** |
| Android+iOS planned mapping | 8/8 | **100%** |
| Execution coverage | (12+2)/16 | **87,5%** |
| Pass rate executed | 12/(12+2) | **≈85,7%** |
| Pass planned | 12/16 | **75%** |
| Fully verified requirements | 4/8 | **50%** |
| Critical fully verified | 1/2 | **50%** |
| Critical case pass | 3/4 | **75%** |
| Android executed/pass | 7/8 planned; 7/7 executed PASS | **87,5% executed; 100% pass** |
| iOS executed/pass | 7/8 planned; 5/7 executed PASS | **87,5% executed; ≈71,4% pass** |

Nếu đếm BLOCKED như executed sẽ báo **15/16 = 93,75%** thay vì **14/16 = 87,5%**; vẫn không đạt 95%, nhưng số sai. Mapping 8/8 chỉ bảo đảm **đã thiết kế testcase**, còn FAIL/BLOCKED/NOT_RUN khiến yêu cầu chưa được chứng minh.

### 37.3. P3 — Chuỗi chứng cứ của DEF-21

~~~text
REQ-02 / AC-02-A (exactly one remote report per OP-101)
    -> TC-04 (iOS retry after lost HTTP ACK)
    -> RUN-RC03-TC04 (IOS-2.4.0-137 + API-STG-2026.12-RC3)
    -> EVD-RC03-004 (server query count = 2, trace + oracle)
    -> DEF-21 (P1, OPEN)
    -> Gate G-02/G-03/G-05 FAIL -> NO-GO
~~~

**Provenance tối thiểu:** TC ID/case version, build ID, backend/environment, OS/device, UTC timestamp, test data OP-101, expected=1/actual=2, source of query/log, artifact URI thật, checksum và access policy. **Server count query** là bằng chứng duplicate; screenshot UI chỉ hỗ trợ triage. URI không tồn tại → **MISSING/INVALID_EVIDENCE**, không ghi evidence complete. Negative control: bỏ unique/idempotency guard và kiểm COUNT tăng **2**, testcase phải FAIL.

### 37.4. P4 — Gate decision

| Gate | Kết quả |
|---|---|
| G-01: 100% mapping | **PASS** |
| G-02: Critical verified | **FAIL** (REQ-02) |
| G-03: No open P0/P1 | **FAIL** (DEF-21, DEF-22) |
| G-04: Execution ≥95% | **FAIL** (87,5%) |
| G-05: Pass rate ≥95% | **FAIL** (85,7%) |
| G-06: No essential blocker | **FAIL** (TC-09) |
| G-07: Critical evidence | **PASS trong fixture**, nhưng artifact thật cần validate |
| G-08: Accessibility verified | **FAIL** (TC-16) |

**NO-GO**. Ưu tiên sửa **DEF-21 Critical risk**, **DEF-22 crash**, xử lý **BLOCK-03 test lab**, xếp lịch **SCHEDULE-04 VoiceOver**. Không đổi FAIL thành SKIPPED. Nếu có risk acceptance cần **approver, phạm vi, thời hạn, mitigation và lý do**, giữ status run gốc; với REQ-02 Critical, thường không nên waiver nếu dữ liệu có thể bị ghi trùng.

### 37.5. P5 — RC-04 phải có run mới

**RUN-RC04-TC04** là ID mới tương ứng TC-04, iOS build **IOS-2.4.0-138** và backend **API-STG-2026.12-RC4**; tương tự tất cả 15 tests còn lại của RC-04. Theo giả định bài, RC-04 có **16 PASS / 16 planned**, nên **execution=100%, pass rate=100%, fully verified=8/8=100%, critical=2/2**. **RUN-RC03-TC04 vẫn FAIL**, TC-09 vẫn BLOCKED và TC-16 vẫn NOT_RUN **trong lịch sử RC-03**.

DEF-21/DEF-22 đóng khi fix đã review, retest trên build đúng và có evidence. Theo giả định không còn open P1 và mọi evidence/metadata/gate đều hợp lệ, **RC-04 có thể được đề xuất GO**; release owner vẫn cần duyệt **binary signing, environment configuration, release rollout/risk policy, crash/performance telemetry và store compliance** tùy phạm vi thực tế. Một bảng test tốt không tự thay bước phê duyệt phát hành.

### 37.6. P6 — Requirement revision phải được xem xét lại

**Không**, TC-10 PASS theo eventual retry không chứng minh deadline cứng 30 giây. **iOS background execution không được bảo đảm đúng lúc**, Android Doze/battery/network restrictions cũng có thể hoãn job; app có thể bị force-quit/thiết bị offline lâu hơn 30 giây. Product owner, platform architect và QA cần duyệt requirement mới, nêu điều kiện nào thực sự kiểm soát được. Thay bằng tiêu chí như **“khi app foreground hoặc OS cấp execution và mạng sẵn sàng, queue thử lại có backoff; dữ liệu không mất/không gửi trùng”**, nếu đúng kỳ vọng sản phẩm. Tạo **REQ-05 revision mới, TC revisions mới** và baseline mới; không viết lại kết quả RC-03 theo hợp đồng cũ.

### 37.7. P7 — Privacy và integrity

Raw bearer token trong logs và địa chỉ khách hàng thật **vi phạm nguyên tắc tối thiểu hóa dữ liệu và chính sách fixture**. Phải **quarantine artifacts, hạn chế truy cập, loại/rotate exposed token theo chính sách sự cố, thông báo owner bảo mật/privacy**, thay fixture bằng dữ liệu tổng hợp và retest khi cần. Hash tính trên **raw bytes không khớp bản đã redacted**: hash lại sau redaction và lưu metadata raw/restricted riêng nếu có quyền giữ. Evidence chứa dữ liệu không được phép **không dùng như bản shareable release proof**, dù assertion test có thể PASS; điều tra, xử lý theo policy và tạo evidence sạch.

### 37.8. P8 — Bốn loại chứng cứ không hoán đổi

| Nhánh | Tầng | Trạng thái RC-03 | Bằng chứng hợp lệ |
|---|---|---|---|
| P8-A / TC-09 | Android integration/device + lab | **BLOCKED** | Lab failure và config để unblock, chưa là behavior proof. |
| P8-B / TC-10 | iOS fake scheduler + foreground integration | **PASS trong scope fake** | Event trace + queue assertion, không chứng minh BGTask chạy đúng giây thực. |
| P8-C / TC-12 | iOS permission UI/device + crash | **FAIL** | Crash report, permission state, UI trace và DEF-22. |
| P8-D / TC-16 | iOS VoiceOver manual/device | **NOT_RUN** | Chưa có execution evidence; chỉ có lịch/chỉ định nguồn lực. |

**Không lấy TC-10 PASS thay TC-09** vì platform adapter, scheduler và môi trường khác nhau. Cần test native/device nơi OS được xem là thành phần hành vi, và test fake/DB khi yêu cầu oracle deterministic.

### 37.9. P9 — Report tự động hóa

~~~json
{
  "suiteId": "SUITE-MOBILE-RC03",
  "isExample": true,
  "planned": 16,
  "executed": 14,
  "passed": 12,
  "failed": 2,
  "blocked": 1,
  "notRun": 1,
  "requirementDesignCoverage": "8/8",
  "requirementFullyVerified": "4/8",
  "criticalRequirementFullyVerified": "1/2",
  "executionCoverage": "14/16",
  "passRateExecuted": "12/14",
  "openP1Defects": ["DEF-21", "DEF-22"],
  "testBlockers": ["BLOCK-03"],
  "pendingTests": ["TC-16"],
  "decision": "NO_GO",
  "reasonCodes": [
    "CRITICAL_REQUIREMENTS_NOT_VERIFIED",
    "OPEN_P0_P1_DEFECTS",
    "EXECUTION_BELOW_95_PERCENT",
    "PASS_RATE_BELOW_95_PERCENT",
    "ESSENTIAL_TEST_BLOCKED",
    "ACCESSIBILITY_NOT_VERIFIED"
  ]
}
~~~

**Đây là JSON mô phỏng, không phải report CI có thật.** Validator còn phải phát hiện **unmapped/orphan/missing-platform/missing-evidence/wrong-build** và tạo drill-down. “Evidence exists” được công bố chỉ sau khi kiểm URI thật, hash, quyền truy cập và đúng run. Không ghi đè report RC-03 khi dữ liệu RC-04 đến.

### 37.10. Rubric đề xuất

| Trọng số | Tiêu chí | Dấu hiệu đạt |
|---:|---|---|
| **20%** | Traceability hai chiều | REQ↔TC↔RUN↔EVD↔DEF có thể đi ngược/xuôi. |
| **20%** | Coverage và mẫu số | 14/16 executed, 12/14 pass, 4/8 verified đúng. |
| **15%** | Oracle/evidence | TC-04 có server COUNT, provenance, checksum/access. |
| **15%** | Release gate | NO-GO có lý do, không che FAIL/BLOCKED/NOT_RUN. |
| **10%** | Native mobile test strategy | Android/iOS distinct device/lifecycle/permissions. |
| **10%** | Change/retest history | RC-04 run mới, RC-03 không bị rewrite. |
| **10%** | Privacy và review | Token/PII redaction, test fixture và approval đúng. |

Rubric phục vụ học tập, không phải cấu hình chấm điểm tự động của hệ thống.

## 38. Câu hỏi tự kiểm tra trước khi áp dụng vào dự án

| Câu hỏi | Câu trả lời cần đạt |
|---|---|
| **1.** Một REQ có hai TC nhưng chưa chạy có được đánh dấu VERIFIED không? | **Không.** Chỉ design covered. |
| **2.** RUN-RC03-TC04 FAIL sau đó RC-04 PASS có được sửa RC-03 không? | **Không.** Tạo run mới, giữ history. |
| **3.** Một test FAIL có hai screenshots có được tính hai executions không? | **Không.** Một attempt/run có nhiều artifacts. |
| **4.** TC-09 BLOCKED có evidence lab setup có được tính PASS không? | **Không.** Evidence chỉ chứng minh lý do bị chặn. |
| **5.** Tại sao test iOS PASS không thay Android? | Platform SDK, OS behavior và build khác. |
| **6.** 14/16 là chỉ số gì? | **Execution coverage**, exclude BLOCKED/NOT_RUN. |
| **7.** 12/14 là chỉ số gì? | **Pass rate** trong các test thực thi. |
| **8.** Tại sao 4/8 mới là fully verified? | Chỉ REQ-01,03,04,07 có hai platform PASS. |
| **9.** Evidence SHA-256 có chứng minh test đã chạy thật không? | Không; cần runner/CI provenance. |
| **10.** Địa chỉ khách hàng thật trong screenshot test có nên đưa CI artifact chung không? | Không; privacy incident/redaction/retest theo policy. |
| **11.** Nếu requirement revision thay đổi, run cũ tự được cập nhật không? | Không; impact analysis, test revision và baseline mới. |
| **12.** App quá trình chết do OS giống force-stop không? | Không hoàn toàn; ghi method/lifecycle rõ. |
| **13.** TC-03 kiểm server COUNT có cần UI screenshot không? | Không bắt buộc; structured server assertion/trace có thể đủ. |
| **14.** Có thể GO khi open Critical defect nếu design coverage 100% không? | Theo gate fixture, **NO-GO**. |
| **15.** Một test case được liên kết nhiều REQ có tăng execution count không? | Không; một run, nhiều requirement assertions đã review. |
| **16.** Query “latest test result” nên lọc theo gì? | Release/build/platform/environment/criterion baseline rồi mới attempt. |

### 38.1. Tự đánh giá lỗ hổng quan trọng nhất

Hãy chọn một feature trong ứng dụng thật: ví dụ đăng nhập bằng refresh token, lưu ảnh camera, tiếp tục upload khi background hoặc restore giao dịch đã mua. Viết **một requirement có oracle đo được**, ít nhất một test Android và một test iOS nếu scope yêu cầu, một mẫu run/evidence rõ build và một tình huống lỗi sẽ làm test FAIL. Nếu chưa thể nói **điều gì làm test FAIL**, testcase chưa bảo vệ requirement đầy đủ.

### 38.2. Khi thiếu công cụ quản lý test chuyên dụng

Nhóm nhỏ có thể bắt đầu với **requirement IDs trong issue tracker, test definitions trong repo và CI JSON/JUnit/XCTest artifacts**. Chỉ cần giữ **ID ổn định, mapping review, result history, build metadata và evidence links có thể truy cập**. Không cần mua test management platform trước khi giải quyết được tính đúng của oracle và source-of-truth.

## 39. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Gắn REQ tag cho bất kỳ test nào có tên gần giống | Coverage ảo | Review oracle và AC link. |
| Có test design là công bố requirement PASS | Không biết lỗi trên build hiện hành | Nối tiếp RUN/EVD và rule verified. |
| Đếm PASS/total mà không nêu mẫu số | Dashboard sai | Định nghĩa planned/executed rõ. |
| Đếm BLOCKED là PASS hoặc executed | Thổi tỷ lệ | BLOCKED không phải execution. |
| Đếm NOT_RUN là FAIL product | Tạo defect không có bằng chứng | Truy scheduling/coverage gap riêng. |
| Đếm screenshots như số test | Coverage nhân tạo | Dùng run ID làm đơn vị execution. |
| Đếm một test nhiều REQ thành nhiều executions | Kết quả vượt số planned | Phân biệt mapping edges và runs. |
| Không giữ case revision | Không biết oracle lịch sử | Immutable baseline và case revision. |
| Đổi result FAIL thành PASS sau sửa code | Mất audit lỗi đã có | New run, giữ old run. |
| Dùng build mới nhất của mọi branch thay release build | Ghép sai evidence | Filter target baseline/build trước. |
| Bỏ backend version khỏi run | Không tái hiện API behavior | Lưu app + backend build/flags. |
| Không lưu OS/device/locale | Không tái hiện native failure | Device/environment metadata. |
| Chỉ chụp màn UI khi test database behavior | Không chứng minh commit/idempotency | Server DB oracle và trace. |
| Dùng UI list một dòng để chứng minh server row count=1 | Server có thể tồn tại duplicates | Query authoritative server rows. |
| Dùng fake network như device E2E evidence | Không kiểm OS thực | Ghi test level, device tests riêng. |
| Gọi TC-13 PASS khi chỉ recreate ViewModel | Không chứng minh process persistence | Kill/relaunch + file DB reopen. |
| Không phân biệt force-stop và OS process death | Sai lifecycle conclusion | Ghi chính xác termination method. |
| Chờ sleep để tạo race | Flaky test và CI không ổn | Gate/barrier + deterministic scheduler. |
| Không reset local DB hay permissions | Test order affects result | Per-test setup/cleanup. |
| Chạy cùng USER-A trên tests song song không scope | Crosstalk data, sai COUNT | Unique fixtures per run, DB isolation. |
| Không có negative control | Test có thể luôn xanh | Cố ý phá guard trong test branch. |
| Không ghi expected/actual | Khó triage FAIL | Oracle values và diff rõ. |
| Dùng hash giả điền vào evidence | Không xác minh integrity | Uploader tính SHA-256 thật. |
| Hash bản thô nhưng upload bản đã redacted | Hash mismatch | Hash đúng bytes sau redaction. |
| Chỉ có evidence ID, URI không tồn tại | Không thể kiểm chứng | Validate artifact retrieval. |
| Lưu raw access token trong log | Rò credential | Mask/redact và secret storage. |
| Chụp ảnh khách hàng thật cho test | Vi phạm privacy policy | Synthetic data + incident handling. |
| Không quy định retention | Evidence tích lũy vô hạn/biến mất bất ngờ | Retention policy và audit. |
| Quên platform scope khi tính requirement pass | Android xanh che iOS đỏ | Both-platform gate nếu required. |
| Bỏ một case Critical khỏi suite để tăng pass | Không còn coverage bảo vệ risk | Waiver có review hoặc fix. |
| Retest tới khi xanh nhưng không giữ FAIL | Che flaky | Lưu attempts, phân loại cause. |
| Quarantine mãi testcase Critical | Gating mất ý nghĩa | Expiry/owner/replacement coverage. |
| Gắn mọi FAIL thành product defect | Mất thời gian sửa giả | Triage test/config/app root cause. |
| Coi lab BLOCKED là product FAIL | Tạo bug sai nguyên nhân | Infrastructure blocker và retest. |
| Không liên kết DEF với EVD | Developer không tái hiện | DEF↔RUN↔artifact↔REQ. |
| Close defect ngay khi code merged | Fix chưa được kiểm | Verify trên new build/run. |
| Reuse evidence không ghi impact analysis | PASS build cũ trở thành chứng cứ mới giả | Evidence reuse policy/audit. |
| Requirement thay nhưng dùng test oracle cũ | Test pass nhưng sai yêu cầu mới | Re-review mapping và case version. |
| Áp deadline background không được OS hứa | Test lặp fail vì mục tiêu phi thực tế | Domain khả thi và OS constraints. |
| Chỉ nhìn pass rate, bỏ Critical defects | Release nguy hiểm | Hard release gates theo risk. |
| Chỉnh gate sau khi thấy FAIL | Mất governance | Predefined policy, approval history. |
| Không ghi người duyệt waiver | Không có trách nhiệm rõ | Approver, reason, expiry, mitigation. |
| Coi CI job xanh là user requirement đạt | Một số tests chưa map/không chạy | Full trace validation và release baseline. |
| Tưởng cross-platform shared logic thay native tests | Bỏ permission/background differences | Adapter + Android/iOS evidence riêng. |

## 40. Checklist vận hành truy vết trước mỗi release

### 40.1. Yêu cầu và test design

- [ ] Mọi requirement active có **stable ID, owner, source, revision, acceptance criteria**.
- [ ] Mỗi criterion có **oracle đo được** và đánh giá rủi ro.
- [ ] Platform scope Android/iOS được định nghĩa; N/A phải có lý do được duyệt.
- [ ] REQ↔TC mappings được review, không chỉ khớp tên.
- [ ] Mỗi TC có setup, input/fixtures, steps, expected, cleanup và automation ID nếu có.
- [ ] Tests bảo vệ negative paths, offline, auth, process death và permissions khi risk đòi hỏi.
- [ ] Gaps/orphan tests được phân loại và có owner.
- [ ] Baseline của release chốt requirement/case revisions trước báo cáo.

### 40.2. Kết quả thực thi

- [ ] Mỗi attempt có **run ID mới**, không ghi đè FAIL quá khứ.
- [ ] Run ghi **app build, backend build, platform, OS/device, environment/flags**.
- [ ] Result chỉ dùng PASS/FAIL/BLOCKED/NOT_RUN theo định nghĩa công khai.
- [ ] Excluded/skipped/quarantined tests không bị tính PASS ngầm.
- [ ] Failed run có triage và defect link hoặc kết luận rõ root cause.
- [ ] Blocked tests có blocker/owner/remediation, không kết luận feature PASS/FAIL giả.
- [ ] NOT_RUN tests có lý do lịch/nguồn lực, không có fake execution evidence.
- [ ] Các test chạy song song có fixtures phân vùng và cleanup.
- [ ] Flaky/rerun giữ attempts cũ; Critical tests có policy ổn định.

### 40.3. Evidence và privacy

- [ ] PASS/FAIL Critical có đúng loại oracle, expected/actual và artifact phù hợp.
- [ ] EVD gắn đúng **RUN, build, TC, AC/REQ**.
- [ ] Artifact URI có thật và đã xác minh đọc được theo quyền.
- [ ] SHA-256 được tính từ đúng bytes lưu, hash được kiểm khi retrieval.
- [ ] Redaction trước khi chia sẻ, nguồn raw hạn chế và audit nếu có.
- [ ] Không có raw auth tokens, customer PII, passwords hoặc transaction secrets trong logs/screenshots.
- [ ] Evidence retention và quyền xóa/archival được áp dụng.
- [ ] Evidence upload thất bại không được ghi VERIFIED.
- [ ] Có ít nhất một sample evidence được reviewer kiểm trực tiếp.

### 40.4. Android/iOS và bản build

- [ ] Android chạy test đúng APK/AAB/config, unit/integration/device scopes rõ.
- [ ] Android instrumentation có dữ liệu OS permission/background/process lifecycle thực khi cần.
- [ ] iOS XCTest/XCUITest chạy đúng app/simulator/device/SDK, result bundle đầy đủ.
- [ ] iOS VoiceOver/accessibility không được thay bằng TalkBack results.
- [ ] Background job tests không giả deadline hệ điều hành không hứa.
- [ ] Offline/retry tests ghi network failure mode, operation ID và DB state.
- [ ] Security/account isolation được đo cả UI cache và backend API.
- [ ] Cross-platform shared logic được test chung, native adapters được test riêng.

### 40.5. Báo cáo và release gate

- [ ] Planned/executed/pass/fail/blocked/not-run có mẫu số công khai.
- [ ] Requirement fully verified tính theo **tất cả tests bắt buộc PASS**.
- [ ] Critical requirements có coverage và evidence đủ trên mọi platform scope.
- [ ] Không còn P0/P1 mở trái gate hoặc có waiver theo đúng governance.
- [ ] Blocked/NOT_RUN coverage gaps xuất hiện rõ trên dashboard.
- [ ] Defect triage và retest plan có owner, build target, thời điểm.
- [ ] Gate policy version và approver được lưu cùng release decision.
- [ ] GO/NO-GO có lý do đọc được, không chỉ một màu hiển thị.
- [ ] Không chuyển FAIL RC-03 thành PASS khi RC-04 chạy lại.
- [ ] Report có drill-down từ REQ tới EVD/DEF, evidence metadata được kiểm.

## 41. Tài liệu và tiêu chuẩn tham khảo

Các tài liệu sau được cung cấp để người học đối chiếu API, phương pháp kiểm thử và chất lượng evidence. **API và behavior phụ thuộc SDK/OS phiên bản dự án thật**; không dùng ví dụ trong bài thay cho kiểm thử trên binary phát hành.

### 41.1. Nguyên tắc và phương pháp truy vết kiểm thử

- [ISTQB — Certified Tester Foundation Level](https://istqb.org/certifications/certified-tester-foundation-level/): test basis, test analysis/design, test execution/reporting, defect management và traceability trong nền tảng kiểm thử.
- [ISO/IEC/IEEE 29119 — Software testing](https://www.iso.org/standard/79749.html): tham khảo bộ tiêu chuẩn về quy trình/tài liệu kiểm thử; việc áp dụng tiêu chuẩn có thể yêu cầu quyền truy cập văn bản đầy đủ.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): tiêu chí kiểm soát security/privacy ứng dụng di động và cách xem risk.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): phương pháp kiểm thử bảo mật ứng dụng mobile, authentication/storage/network/platform interaction.
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/): nguyên tắc accessibility có thể giúp thiết kế tiêu chí kiểm tra UI; phạm vi bắt buộc tùy sản phẩm và quy định.

### 41.2. Android testing và instrumentation

- [Android Developers — Test your app](https://developer.android.com/training/testing): chiến lược và loại hình kiểm thử Android.
- [Android Developers — Fundamentals of testing](https://developer.android.com/training/testing/fundamentals): test structure, assertions và công cụ.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): Compose semantics, test rules, interaction và assertion.
- [Android Developers — Espresso](https://developer.android.com/training/testing/espresso): UI testing với View-based apps.
- [Android Developers — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator): UI tests có tương tác ngoài app và một số system surfaces.
- [Android Developers — Android Test Orchestrator](https://developer.android.com/training/testing/instrumented-tests/androidx-test-libraries/orchestrator): isolation instrumentation tests.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): test worker logic và constraints với fake/test scheduler.
- [Firebase Test Lab](https://firebase.google.com/docs/test-lab): triển khai test trên nhiều device profiles; báo cáo cần gắn đúng artifact và run.

### 41.3. Apple testing và result artifacts

- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): XCTest unit/integration/UI framework và assertions.
- [Apple Developer — XCUIApplication](https://developer.apple.com/documentation/xctest/xcuiapplication): XCUITest khởi chạy/tương tác ứng dụng.
- [Apple Developer — XCTAttachment](https://developer.apple.com/documentation/xctest/xctattachment): lưu ảnh, dữ liệu, logs vào test results.
- [Apple Developer — Testing with Xcode](https://developer.apple.com/documentation/xcode/testing-with-xcode): chạy tests và xem kết quả trong Xcode.
- [Apple Developer — Running tests and interpreting results](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results): cách xem failure và kết quả automation.
- [Apple Developer — Automating the test process](https://developer.apple.com/documentation/xcode/automating-the-test-process): CI/test execution từ command line.
- [Apple Developer — Accessibility](https://developer.apple.com/documentation/accessibility): VoiceOver, accessibility identifiers/labels và hỗ trợ user.

### 41.4. Dùng tài liệu tham khảo thế nào cho đúng?

**Không copy một đoạn hướng dẫn về UI test rồi tự ghi PASS cho mọi requirement.** Một tài liệu chính thức giúp chọn API/tool, còn bằng chứng phải là **test run thực của đúng bản build** với expected/actual, environment và artifact tương ứng. Nếu phiên bản SDK thay đổi test API/callback, cập nhật **test-case revision và automation mapping** có review.

## 42. Kết luận

**Liên kết yêu cầu, ca kiểm thử, kết quả và bằng chứng là một hệ thống chứng minh, không phải một bảng checkbox.** Mỗi requirement phải có acceptance criteria kiểm được; mỗi testcase phải có oracle và môi trường; mỗi kết quả phải gắn đúng một execution trên đúng app/backend build; mỗi evidence phải có provenance và integrity; mỗi defect phải cho phép lần ngược tới rủi ro bị ảnh hưởng. Những liên kết này cần đi **hai chiều** và giữ lịch sử khi test được sửa/chạy lại.

Fixture FieldNotes RC-03 minh họa điều đó rõ ràng: **8/8 yêu cầu có test thiết kế trên Android/iOS = 100% design coverage**, nhưng chỉ **14/16 test được thực thi = 87,5%**, **12/14 thực thi đạt ≈85,7%**, và **4/8 yêu cầu được xác minh đầy đủ = 50%**. REQ-02 Critical thất bại trên iOS, REQ-06 có crash khi deny camera, REQ-05 bị lab BLOCKED và REQ-08 chưa chạy VoiceOver. Vì vậy kết luận đúng là **NO-GO** theo gate của bài, **không được biến test thiếu bằng chứng thành PASS**.

Khi nhóm sửa lỗi ở RC-04, cách làm đúng không phải sơn xanh RC-03, mà là **tạo run/evidence mới trên build mới**, xác minh điều kiện chấp nhận và đánh giá lại release gate, giữ hồ sơ cũ có thể audit. Đây là năng lực cốt lõi của chiến lược kiểm thử ứng dụng di động: **biết yêu cầu nào được bảo vệ, bằng test nào, trên thiết bị nào, với chứng cứ nào và vì sao quyết định phát hành có thể được tin cậy**.
