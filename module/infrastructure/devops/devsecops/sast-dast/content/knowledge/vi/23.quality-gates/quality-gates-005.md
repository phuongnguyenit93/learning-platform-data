# Lựa chọn fail-open hoặc fail-closed theo môi trường và rủi ro

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích chính xác **fail-open** và **fail-closed** trong ngữ cảnh **quality/security gate của CI/CD**, đồng thời phân biệt chúng với fail-open/fail-closed của **kiểm soát xác thực hoặc mạng lúc runtime**.
- Tách **thất bại khi thực thi phép kiểm tra**, **kết quả kiểm tra chưa đủ tin cậy** và **finding vượt chính sách** thành những trạng thái không được nhập nhằng.
- Chọn chính sách **PR, nhánh phát triển, staging, release và production** dựa trên mức độ quan trọng của tài sản, tác động, độ tin cậy của phép thử, mức độ phơi lộ và khả năng khôi phục.
- Đánh giá rủi ro bỏ lọt (**false negative**) khi cho qua và rủi ro làm gián đoạn phát triển/phát hành (**false positive, downtime**) khi chặn.
- Thiết kế chính sách cho **Semgrep, CodeQL (SAST)** và **OWASP ZAP (DAST)** sao cho lỗi công cụ, thiếu phạm vi, token hết hạn, findings tồn đọng và hồi quy được xử lý khác nhau.
- Mô tả **ngoại lệ có thời hạn**, phê duyệt có trách nhiệm, kiểm soát bù, quyền emergency/break-glass và cơ chế đánh giá lại.
- Viết một ma trận quyết định và pseudocode **policy-as-code**, kiểm thử các tình huống lỗi và theo dõi các chỉ số đánh giá hiệu quả gate.
- Thực hành phân loại nhiều ca, chọn chế độ xử lý và giải thích trade-off thay vì dùng một quy tắc “mọi lỗi đều chặn” hoặc “mọi lỗi đều cho qua”.

## 1. Bối cảnh: chất lượng tín hiệu quan trọng không kém số lượng cảnh báo

Module **DEVSECOPS_SAST_DAST** hướng tới việc lựa chọn và kết hợp phân tích bảo mật tĩnh (**SAST**, ví dụ Semgrep/CodeQL) với kiểm thử động (**DAST**, ví dụ OWASP ZAP), đọc và xác minh finding, xử lý cảnh báo sai và đưa phép kiểm tra vào CI/CD. Ở giai đoạn cổng chất lượng (**quality gate**), kết quả phân tích được dùng để quyết định **cho tiếp tục một hành động** hay **giữ lại để xác minh/sửa lỗi**.

Một pull request có thể phải vượt qua các bước như unit test, build, SAST, policy review; một release còn có thể cần DAST staging, smoke test phân quyền và kiểm tra cấu hình runtime. Mỗi phép kiểm tra có giới hạn, phụ thuộc và xác suất báo sai hoặc bỏ sót.

Ví dụ:

~~~text
PR #42 vừa thêm API đọc báo cáo khách hàng
    |
    +-- Semgrep: cảnh báo một pattern liên quan SQL
    +-- CodeQL: lỗi tạo database, không phân tích đủ mã Java
    +-- Unit tests: PASS
    +-- DAST staging: không đăng nhập được account kiểm thử
    |
    +-- Câu hỏi: cho merge, cho deploy, hay chặn ở đâu?
~~~

Nếu chỉ nhìn **Semgrep có alert** rồi chặn tất cả, một pattern hợp lệ nhưng báo sai có thể làm ngưng nhiều PR. Nếu nhìn **CodeQL không có finding** và **ZAP không có alert** để cho deploy, bạn có thể đang bỏ qua sự thật rằng **hai phép kiểm tra không chạy đạt yêu cầu**.

**Bài học không đề xuất một lựa chọn mặc định duy nhất cho toàn bộ pipeline.** Thay vào đó, cần định nghĩa **gate kiểm gì, độ tin cậy đến đâu, nếu cho qua sẽ làm hành động gì, và rủi ro chấp nhận được ở từng môi trường**.

### 1.1. Gate không chỉ có hai trạng thái

Về kỹ thuật, pipeline có thể trả “success” hoặc “failure”; về quản trị, nên có trạng thái chi tiết:

| Trạng thái | Ý nghĩa | Có đủ bằng chứng kết luận bảo mật không? |
|---|---|---|
| **PASS_VALIDATED** | Kiểm tra hoàn tất, đủ scope, không có vi phạm gate theo policy | Chỉ đủ trong phạm vi kiểm tra |
| **FAIL_SECURITY** | Có finding đã đạt điều kiện chính sách để chặn | Có bằng chứng cho quyết định chặn |
| **FAIL_SCAN** | Công cụ chạy hỏng, output không hợp lệ hoặc mất coverage bắt buộc | **Chưa** |
| **INCONCLUSIVE** | Có dữ liệu nhưng thiếu điều kiện phân định, ví dụ auth/fixture | **Chưa** |
| **BLOCKED_SCOPE** | Phép thử không được phép thực hiện ở môi trường hiện tại | **Chưa**, nhưng không phải lỗi ứng dụng |
| **NEEDS_TRIAGE** | Có cảnh báo nhưng chưa biết thực tế/impact | **Chưa kết luận** |
| **WAIVED_UNTIL** | Có ngoại lệ được duyệt trong phạm vi và thời hạn | Không đồng nghĩa an toàn hoặc đã sửa |
| **NOT_APPLICABLE** | Gate không áp dụng theo điều kiện đã được phê duyệt | Không được đếm như đã test PASS |

Các tên trên là **mô hình vận hành gợi ý**, không phải enum bắt buộc của GitHub/GitLab/Jenkins, Semgrep, CodeQL, ZAP hay SARIF.

### 1.2. Mấu chốt của quyết định

~~~mermaid
flowchart TD
    A[Hành động: merge, promote, deploy] --> B[Chính sách theo asset, environment và risk]
    B --> C[Chạy các kiểm tra yêu cầu]
    C --> D{Scan có hoàn tất và đủ coverage?}
    D -->|Không| E[FAIL_SCAN, BLOCKED hoặc INCONCLUSIVE]
    D -->|Có| F{Có finding vượt ngưỡng policy?}
    F -->|Không| G[PASS_VALIDATED trong phạm vi]
    F -->|Có| H[FAIL_SECURITY hoặc cần triage]
    E --> I{Chính sách ứng xử khi thiếu tín hiệu}
    H --> J{Chính sách xử lý rủi ro đã quan sát}
    I --> K[Hold, defer, warn, exception có điều kiện]
    J --> K
    G --> L[Cho bước tiếp theo theo điều kiện khác]
    K --> M[Quyết định có owner, bằng chứng, expiry]
~~~

Điểm khác biệt: **gate quyết định một bước chuyển trạng thái trong quy trình**, không thay thế triage và không chứng minh bảo đảm tuyệt đối cho ứng dụng.

## 2. Fail-open và fail-closed: định nghĩa đúng

### 2.1. Fail-closed của gate CI/CD

**Fail-closed** nghĩa là khi thiếu điều kiện để chứng minh phép kiểm tra đạt chính sách, pipeline **không cho một hành động được bảo vệ tiến tiếp**. Ví dụ: không merge PR, không promote artifact lên production, hoặc giữ release pending approval khi phép kiểm tra bắt buộc lỗi.

~~~text
Required SAST không chạy được
        ↓
Không có bằng chứng kiểm tra đạt yêu cầu
        ↓
Merge/deploy bị giữ lại hoặc fail check
        ↓
Sửa scanner, chạy lại hoặc xin ngoại lệ có thẩm quyền
~~~

Ưu điểm: giảm nguy cơ **đi qua khi không có tín hiệu**. Nhược điểm: làm tăng **chi phí sẵn sàng của pipeline** nếu một dịch vụ scanner, rule registry hoặc môi trường kiểm thử thường xuyên hỏng. Fail-closed không có nghĩa phải **dừng ứng dụng đang phục vụ người dùng** chỉ vì CI scanner lỗi; hành động được bảo vệ cần được xác định rõ.

### 2.2. Fail-open của gate CI/CD

**Fail-open** nghĩa là khi một phép kiểm tra không thể đưa ra bằng chứng đạt yêu cầu, pipeline **vẫn cho bước được bảo vệ tiếp tục**, thường kèm cảnh báo, audit hoặc hạn chế theo chính sách.

~~~text
Non-critical exploratory rule scan bị timeout
        ↓
Ghi NOT_EVALUATED + nguyên nhân
        ↓
Cho merge vào development branch theo policy
        ↓
Tạo việc follow-up / bắt buộc scan đầy đủ trước promotion
~~~

Fail-open **không được thể hiện thành PASS_SECURITY**. Nó là quyết định **chấp nhận cho bước tiếp theo dù còn khoảng trống bằng chứng**. Tên hành động, chủ chấp nhận rủi ro, thời hạn và các kiểm soát sau đó phải rõ ràng.

Đặc biệt, không được **tự động fail-open với các đường bảo mật runtime** (ví dụ “nếu dịch vụ xác thực lỗi thì cho mọi request”). Trong runtime authentication/authorization, fail-open có thể cấp quyền trái phép. Quyết định ở **CI gate** và ở **security enforcement point** hoàn toàn khác phạm vi.

### 2.3. Fail-open không đồng nghĩa “không quan tâm”

Một fail-open **có quản lý** có thể yêu cầu:

1. Bước hiện tại chỉ là **dev/PR với dữ liệu giả**, chưa phải deploy production.
2. Gate đang thiếu có mức criticality phù hợp để tạm hoãn, không bảo vệ một ranh giới quyền then chốt.
3. Có nguồn tín hiệu độc lập thay thế **đúng một phần** rủi ro, ví dụ test đơn vị và rule SAST khác.
4. Gắn **warning không thể nhầm với PASS**, mở ticket có owner và hạn xử lý.
5. Cấm promote tiếp sang production cho tới khi phép kiểm tra bắt buộc được thực hiện hoặc ngoại lệ release được duyệt.
6. Có metrics về số lần và thời gian fail-open để phát hiện việc “tạm thời” biến thành mặc định.

Nếu fail-open chỉ là lệnh shell bỏ qua mọi exit code, đó là **mất kiểm soát** chứ không phải risk acceptance có chủ đích.

### 2.4. So sánh theo hậu quả

| Tiêu chí | Fail-closed | Fail-open |
|---|---|---|
| Hành động được bảo vệ khi thiếu tín hiệu | Bị chặn/giữ | Có thể tiếp tục |
| Bảo vệ khỏi blind spot | Mạnh hơn về quy trình | Yếu hơn nếu thiếu kiểm soát bù |
| Rủi ro gián đoạn delivery | Cao hơn khi scanner hay hỏng | Thấp hơn ở bước được cho qua |
| Yêu cầu vận hành | Phải tăng độ tin cậy scanner, khả năng fallback/override | Phải có giới hạn, audit, follow-up và downstream gate |
| Khả năng bị lạm dụng | Gate quá ồn gây pressure bỏ qua | Ngoại lệ lâu ngày biến thành thông lệ |
| Thích hợp khi | Giao ranh production, dữ liệu nhạy cảm, phép thử quyết định | Dev thử nghiệm, nguồn tín hiệu phụ, kiểm tra phi bắt buộc có giới hạn |
| Không đủ để bảo đảm | Một gate PASS không chứng minh hết lỗ hổng | Warning không thay thế việc xác minh trước hành động rủi ro cao |

Hai lựa chọn không có ý nghĩa tuyệt đối nếu chưa nói rõ **cái gì fail, hành động gì được/không được cho phép, ai có quyền quyết định**.

## 3. Trục thứ nhất: lỗi do công cụ hay vi phạm bảo mật?

### 3.1. Bốn loại tình huống thường bị gộp

| Loại | Ví dụ | Diễn giải phù hợp |
|---|---|---|
| **Execution failure** | CodeQL build error, timeout, registry lỗi, runner hết bộ nhớ | Không có scan đáng tin; không được coi là “0 finding” |
| **Incomplete coverage** | Rule bị loại, module chưa phân tích, ZAP không authenticated | Tín hiệu chỉ bao phủ một phần; cần ghi scope gap |
| **Unconfirmed finding** | Semgrep pattern ghép SQL nhưng input có thể là constant | Cần triage, không tự là lỗ hổng đã xác minh |
| **Confirmed policy violation** | Fixture chứng minh API trả dữ liệu trái quyền, ở đúng bản deploy | Có cơ sở ra security decision theo risk policy |

Một đường pipeline thất bại vì **không biết kết quả** khác với thất bại vì **biết có vấn đề**. Cả hai có thể khiến gate fail-closed, nhưng chúng cần **cách sửa, owner và SLA khác nhau**.

### 3.2. Ví dụ kết quả SAST

~~~text
Semgrep:
  rule_match_count=3
  export_status=OK
  scope=src/main/java

CodeQL:
  database_build=FAILED
  export_status=NOT_AVAILABLE
  scope=UNKNOWN
~~~

Không kết luận tổng thể “3 cảnh báo SAST và mọi thứ khác sạch”. Cũng không tự yêu cầu dev sửa ba finding trước khi xử lý lỗi CodeQL: hai công việc độc lập.

Kết quả chuẩn hóa nên giữ:

~~~yaml
# Manifest minh họa, không phải schema chính thức của tool.
scan_health:
  semgrep: COMPLETED
  codeql: FAILED_BUILD
observations:
  semgrep_results: 3
  codeql_results: null
security_triage:
  semgrep_confirmed: 0
  semgrep_needs_review: 3
gate:
  scan_health: FAIL_SCAN
  security_decision: PENDING_TRIAGE
~~~

**null khác 0:** Số kết quả chưa biết không thể được biểu diễn thành 0 mà vẫn giữ nguyên ý nghĩa.

### 3.3. Ví dụ kết quả DAST

Giả sử ZAP active/passive scan đã chạy với account MEMBER_A nhưng session hết hạn giữa chừng:

~~~text
Host: staging.example.test
Deployment: build-b42
Actor required: MEMBER_A
Authenticated coverage: 25% rồi hết phiên
Findings: 0 trong phần request đã quét
Status: BLOCKED_AUTH / PARTIAL_COVERAGE
~~~

Kết quả 0 alert **không chứng minh** các route cần xác thực không có lỗi. Phải có coverage denominator theo route/method/role/fixture, xác minh phiên hợp lệ và **ca dương** chứng minh tool thật sự vào được tài nguyên private. Khi scanner mất auth, cần phân loại phần chưa chạy là **NOT_RUN/BLOCKED_AUTH**.

Đối với route có thao tác ghi/xóa hoặc các endpoint quản trị nhạy cảm, không tự tăng cường active scan chỉ để “đủ coverage” nếu chưa có quyền và kế hoạch khôi phục dữ liệu.

## 4. Trục thứ hai: môi trường và hành động được bảo vệ

### 4.1. Không phải mọi môi trường đều có cùng chi phí thất bại

| Môi trường/giai đoạn | Hành động gate bảo vệ | Đặc điểm thường gặp |
|---|---|---|
| Developer workstation | Gửi commit/chạy thử cục bộ | Khả năng sửa nhanh, chưa cấp quyền production |
| PR vào nhánh feature/dev | Merge code vào nhánh phối hợp | Cần phản hồi sớm; không nên làm nghẽn vì cảnh báo chất lượng thấp |
| PR vào main/release | Thay đổi baseline hoặc artifact phát hành | Cần scan bắt buộc đủ coverage, ngăn regression |
| Staging/test sandbox | Triển khai bản ứng dụng có dữ liệu test | Phù hợp DAST và integration/authorization test được cấp phép |
| Release approval | Promote artifact lên môi trường nhạy cảm | Cần evidence, reviewer, test và ngoại lệ có thẩm quyền |
| Production rollout | Bật phiên bản mới cho người dùng | Rủi ro tác động thực; cần rollback, canary, monitoring |
| Production runtime | Xử lý request, xác thực và phân quyền thực | Không áp dụng chính sách CI fail-open cho kiểm soát quyền runtime |

Ví dụ cùng lỗi “ZAP không chạy được” có thể là **warning** cho một PR thử nghiệm chưa deploy, nhưng là **release blocker** nếu DAST kiểm tra phân quyền là yêu cầu bắt buộc ngay trước khi promote một service xử lý dữ liệu nhạy cảm.

### 4.2. Ma trận định hướng ban đầu

| Gate/môi trường | Rủi ro thấp, dễ phục hồi | Rủi ro cao hoặc dữ liệu nhạy cảm |
|---|---|---|
| Phân tích exploratory trên nhánh thử | Có thể fail-open có thông báo | Cần review trước khi hợp nhất vào nhánh bảo vệ |
| SAST bắt buộc ở PR vào main | Ưu tiên fail-closed khi scan lỗi; có exception theo policy | Fail-closed mặc định, review/security owner khi ngoại lệ |
| Rule mới chưa được hiệu chỉnh | Warn/triage riêng để giảm false-positive blocking | Có thể chặn review nếu finding tiềm năng ảnh hưởng lớn, không tự xác nhận |
| DAST ở staging sandbox | Một số ca không áp dụng được có thể deferred có ghi lý do | Required authz smoke phải đạt trước release |
| Release artifact có tác động production | Chỉ cho đi khi required evidence hoàn thành hoặc được duyệt ngoại lệ | Fail-closed với required controls, yêu cầu bổ sung chứng cứ |
| Emergency rollback/hotfix | Quy trình đặc biệt nhưng phải kiểm soát, không “mọi thứ tắt” | Quy trình break-glass giới hạn với audit, backfill kiểm tra |

Đây là **khung lựa chọn**, không phải bảng quy định pháp lý hoặc mặc định của một nền tảng CI. Mỗi tổ chức phải xác định **mức rủi ro, dữ liệu, hành động và quyền phê duyệt** cụ thể.

### 4.3. Tại sao “production fail-closed cho tất cả” cũng có rủi ro?

Nếu mọi cảnh báo mức thấp và mọi công cụ phụ thuộc mạng bên ngoài đều là hard blocker trước deployment, một outage của scanner có thể khiến đội vận hành **không triển khai được bản vá khẩn cấp** cho lỗi nghiêm trọng. Fail-closed đúng mục tiêu cần:

- Phân biệt **kiểm tra bắt buộc theo mức rủi ro** và **kiểm tra hỗ trợ**.
- Tăng độ ổn định bằng cache đáng tin, runner dự phòng, retry có giới hạn và timeout.
- Có quy trình **emergency release/break-glass được kiểm toán**, không phụ thuộc một người tự bypass.
- Giữ quyền rollback hoặc chuyển traffic theo chính sách vận hành; không mặc định gián đoạn hệ thống đang phục vụ.

Ngược lại, vì muốn hotfix nhanh mà tắt hết kiểm tra và không yêu cầu backfill cũng làm tăng rủi ro phát hành mã yếu. Vấn đề phải được **quản trị như trade-off**.

## 5. Xây risk profile để lựa chọn gate có căn cứ

### 5.1. Rủi ro của việc cho qua và rủi ro của việc chặn

**Chi phí fail-open** không chỉ là “có thể bỏ qua một alert”: nếu guard không phát hiện được một lỗi phân quyền, một phiên bản có thể đến production và gây lộ dữ liệu. **Chi phí fail-closed** không chỉ là “chậm vài phút”: nếu pipeline phụ thuộc một dịch vụ scan thường xuyên lỗi, bản sửa khẩn cấp có thể bị trì hoãn.

Một mô hình tư duy:

~~~text
Expected harm of proceeding without evidence:
  likelihood of a relevant undetected issue
  × consequence at the next environment/action
  × exposure and blast radius

Expected harm of blocking:
  cost of delay / outage in delivery
  × urgency of the pending change
  × ability to use safe alternative evidence or containment
~~~

Đây là **công thức trực giác để thảo luận**, không phải công thức ước lượng xác suất chính xác. Thường không có đủ dữ liệu đáng tin để gán một xác suất tuyệt đối cho “sẽ bị tấn công”; nên kết hợp đánh giá định tính, giới hạn và trách nhiệm phê duyệt.

### 5.2. Các yếu tố bắt buộc xem xét

| Yếu tố | Câu hỏi | Tác động đến quyết định |
|---|---|---|
| **Tài sản** | Dịch vụ demo hay dịch vụ quản lý thanh toán/định danh? | Asset criticality cao tăng nhu cầu assurance |
| **Dữ liệu** | Dữ liệu giả, public hay PII/secret? | Nhạy cảm cao thường nghiêng về fail-closed cho required gates |
| **Mức phơi lộ** | API internet, nội bộ, admin-only, feature flag off? | Public entry point tăng khả năng tiếp cận |
| **Thay đổi** | PR sửa CSS hay thay RBAC, token, upload, query? | Security-sensitive change cần kiểm tra sâu hơn |
| **Bằng chứng** | Pattern chưa xác minh hay ca bypass đã tái hiện? | Độ tin cậy quyết định cách triage/gate |
| **Điểm chuyển tiếp** | Merge dev, main hay promote production? | Chi phí cho qua thường tăng về sau |
| **Khả năng rollback** | Có canary và rollback an toàn không? | Giảm mức độ tác động tiềm tàng, không loại bỏ rủi ro dữ liệu |
| **Độ ổn định gate** | Tool thường timeout, scan coverage ra sao? | Cần sửa năng lực kiểm tra hoặc fallback |
| **Kiểm soát bù** | WAF, policy server, feature flag, restriction có được xác minh không? | Có thể giảm rủi ro còn lại trong ngoại lệ |
| **Áp lực thời gian** | Có hotfix cho lỗ hổng đang bị khai thác không? | Tăng nhu cầu quy trình emergency có kiểm soát |
| **Phạm vi tổ chức** | Yêu cầu pháp lý, hợp đồng, chính sách nội bộ nào áp dụng? | Có thể đặt hard requirement không được bỏ qua thông thường |

Một kiểm soát bù chỉ có giá trị khi **nó thực sự bảo vệ đường đang xét**. Ví dụ WAF có thể chặn một mẫu payload nhưng không chứng minh business authorization đúng; yêu cầu tenant isolation vẫn cần được thực hiện trong ứng dụng.

### 5.3. Phân tầng rủi ro minh họa

Để dễ vận hành, tổ chức có thể phân loại thành ba tier:

| Tier minh họa | Đặc trưng | Định hướng gate |
|---|---|---|
| **R1 — low** | Lab/development, dữ liệu giả, không exposure thực, dễ khôi phục | Cho phép các phép kiểm tra exploratory fail-open có audit; bảo vệ nhánh chính nếu policy yêu cầu |
| **R2 — moderate** | Dịch vụ internal có dữ liệu nghiệp vụ, quyền được cấp giới hạn | Required security checks fail-closed trước release; PR có thể warn/hold tùy phát hiện |
| **R3 — high** | Dữ liệu nhạy cảm, public API, luồng xác thực/thanh toán hoặc thao tác phá hoại | Fail-closed với kiểm tra bắt buộc, triage nghiêm ngặt, ngoại lệ cần đúng thẩm quyền và controls |

Những tier này **không phải tiêu chuẩn phổ quát hoặc nhãn CVSS**. Một dự án R1 có thể có thành phần độc lập liên quan secret mà phải xử lý như R3; một service R3 có thể có PR thay tài liệu thuần túy với mức phơi lộ thay đổi rất thấp. Chính sách nên xét **risk of change** lẫn **risk of service**.

### 5.4. Ma trận thay đổi theo risk

| Thay đổi ví dụ | Tác động tiềm năng | Cách gate có thể được điều chỉnh |
|---|---|---|
| Sửa typo tài liệu, không chạy code | Thấp | Không cần chạy lại mọi DAST active scan, nhưng vẫn kiểm tra workflow nếu tài liệu chứa config |
| Thay route public và CORS | Khả năng lộ dữ liệu giữa origin | SAST config + integration CORS/authorization trước promotion |
| Đổi Spring SecurityFilterChain | Bỏ sót rule có thể mở đường trái quyền | Fail-closed nếu required authorization tests bị lỗi |
| Thay parameter binding trong SQL | Injection/data corruption | SAST và integration query tests phù hợp |
| Thay refresh token/session | Sai xác thực, session fixation/mất phiên | Required session tests và DAST authentication coverage |
| Nâng version scanner/ruleset | Thay phát hiện và baseline | Validate sample fixtures, triage findings mới do rule |
| Đổi CI permissions/deploy scripts | Rủi ro supply chain và secret leak | Require trusted review, tách privilege và test workflow |
| Hotfix giảm khả năng khai thác public API | Cấp bách, vừa có rủi ro phát hành lẫn trì hoãn | Emergency process với scope tối thiểu, kiểm soát bù và backfill |

**Không có quy tắc “cứ R3 thì mọi test fail-closed mọi lúc”.** Cần chọn những phép kiểm tra **có ý nghĩa với thay đổi** và đảm bảo chúng thực hiện được, không ép các phép thử không liên quan trở thành điểm thất bại toàn bộ.

### 5.5. Độ nghiêm trọng và độ tin cậy là hai trục khác nhau

Ví dụ một rule Semgrep phát hiện lời gọi shell:

~~~java
new ProcessBuilder("sh", "-c", command).start();
~~~

Nếu command chỉ đến từ mapping enum cố định, nguy cơ command injection có thể thấp hoặc giả thuyết rule không đúng; nếu command được điều khiển từ request và chạy với quyền nhạy cảm, impact có thể cao. Scanner pattern xuất một alert không xác định được tất cả các điều đó.

| Severity/impact tiềm năng | Confidence của bằng chứng | Xử lý hợp lý |
|---|---|---|
| Cao | Cao, có reproduction trong fixture và đúng policy | Ưu tiên chặn bước rủi ro cao, sửa hoặc ngoại lệ nghiêm ngặt |
| Cao | Thấp, chỉ pattern chưa rõ source | Hold for triage/đặt deadline, không tuyên bố confirmed |
| Thấp | Cao, cấu hình thật vi phạm policy không nghiêm trọng | Theo risk tier, có thể vào backlog nếu được phép |
| Thấp | Thấp | Warn/review rule quality, không tạo blocker vô thời hạn |

Mức HIGH trong output của một tool không tự bằng **độ tin cậy cao**. Ngược lại, một finding nghiêm trọng đã xác nhận có thể bị một tool gắn warning/note; quyết định rủi ro phải độc lập nhãn hiển thị.

## 6. Chính sách riêng cho từng kết quả và từng nguồn bằng chứng

### 6.1. Đừng dùng một exit code để quyết định mọi thứ

Một process scanner có thể trả exit code khác 0 vì:

- Lỗi syntax trong rule, thiếu dependency hoặc crash.
- Hết giới hạn timeout/bộ nhớ.
- Chế độ cấu hình chủ động trả nonzero khi thấy finding.
- Lỗi kết nối registry/query pack.
- Không có quyền đọc source/build database.

Mỗi tool và phiên bản có **quy ước exit code** riêng. Trước khi thiết kế gate, hãy xác minh hành vi của CLI/action được pin và tách:

~~~text
execution_status:
  COMPLETED / FAILED / PARTIAL / SKIPPED

finding_status:
  NONE_IN_SCOPE / RESULTS_FOUND / UNKNOWN

triage_status:
  NEW / NEEDS_REVIEW / CONFIRMED / FALSE_POSITIVE / ACCEPTED_RISK

policy_decision:
  ALLOW / ALLOW_WITH_WARNING / HOLD / DENY / EXCEPTION
~~~

Ví dụ không an toàn trong shell CI:

~~~bash
# KHÔNG khuyến nghị: lệnh này làm mất tín hiệu scanner failure.
semgrep scan --config p/security --sarif --output report.sarif . || true
~~~

Nếu dùng lệnh trên, một lỗi nghiêm trọng của tool có thể bị biến thành “job success”. Việc muốn fail-open **không biện minh** cho việc xóa nguyên nhân lỗi; phải lưu scan health và áp policy rõ ràng.

### 6.2. Phân biệt hai câu hỏi tại một pull request

**Câu hỏi A:** “Có thể tin cậy rằng SAST đã quét theo scope yêu cầu không?”

**Câu hỏi B:** “Kết quả SAST nào đã đạt điều kiện chặn theo policy?”

Hai câu hỏi này cần **hai lần đánh giá**. Ví dụ Semgrep hoàn tất, CodeQL lỗi build:

| Kiểm tra | Trạng thái | Diễn giải |
|---|---|---|
| Semgrep scan health | PASS | Có thể dùng findings từ Semgrep |
| CodeQL scan health | FAIL | Không có bằng chứng CodeQL cho PR |
| Semgrep candidate findings | NEEDS_REVIEW | Chưa đủ xác nhận severity |
| Tổng required SAST | FAIL_SCAN nếu CodeQL bắt buộc | Không đếm CodeQL UNKNOWN thành 0 |
| Quyết định merge | HOLD theo policy, trừ ngoại lệ đúng thẩm quyền | Cần sửa scanner hoặc có alternate assurance |

Nếu CodeQL chỉ được bật như **exploratory optional check** ở nhánh dev, nó có thể fail-open với warning. Điều này không kéo theo CodeQL được phép fail-open trước production ở một service R3 nếu nó là yêu cầu bắt buộc.

### 6.3. Finding phát hiện nhưng chưa đủ xác minh

Một policy khả thi có thể phân loại:

| Tình trạng finding | PR dev | PR main/release | Release R3 |
|---|---|---|---|
| Một pattern INFO mới, chưa triage | Warn | Warn + ticket/review có hạn | Không bắt buộc hard block chỉ vì INFO |
| Candidate có thể lộ dữ liệu nhạy cảm, đường input chưa rõ | Triage ngắn | Hold until review nếu vượt ngưỡng nghi ngờ | Chưa cho promotion tới khi xác minh/ngoại lệ |
| Confirmed BOLA qua fixture | Chặn merge nếu patch làm tăng lỗi | Chặn merge hoặc xử lý bằng emergency policy | Chặn promotion trừ ngoại lệ nghiêm ngặt có thẩm quyền |
| Confirmed high impact, nhưng ở backlog cũ | Theo dõi ticket và policy asset | Xem policy branch/release | Có thể là release blocker dù không mới |
| False positive đã được review | Không chặn khi context không đổi | Suppression scoped | Phải review lại nếu rule/code khác giả định |

**Policy thực tế cần được thỏa thuận trước**, thay vì thay mức nghiêm trọng sau khi developer phản đối comment.

### 6.4. SAST âm tính không tự là bằng chứng đầy đủ

Nếu CodeQL quét đúng commit nhưng query suite không có rule cho BOLA nghiệp vụ, việc “0 findings” không thể dùng thay cho kiểm thử role/tenant. Tương tự, Semgrep pattern không hiểu toàn bộ proxy authorization.

Gate nên có các kiểm tra **theo loại rủi ro**:

- PR đổi RBAC/ownership → unit/integration authorization tests.
- PR đổi SQL query → query binding test và SAST phù hợp.
- PR đổi token/session → authenticated API regression tests.
- PR đổi gateway/nginx/ingress → configuration tests và DAST smoke nếu phù hợp.

**Nhiều công cụ chỉ có ích khi coverage thực sự bổ sung cho nhau**, không phải chỉ cộng số jobs.

### 6.5. DAST: không đánh đồng scan thành công với đạt mục tiêu bảo mật

ZAP có thể kết thúc chương trình và tạo JSON/HTML report trong khi:

- 40% API chưa được khám phá.
- Các endpoint private đều trả 302 login vì tài khoản test hết hạn.
- Một phần request bị rate limit 429.
- Scan chỉ dùng ANON, không so quyền MEMBER_A/MEMBER_B.
- Active scan bỏ qua method ghi do policy.

Nếu policy cần **xác minh quyền object**, một ZAP report “0 alerts” không đủ. Cần ca test có actor, action, object, expected policy, response và side effect với fixture:

~~~text
Positive control:
  MEMBER_A GET /api/reports/RPT-A -> dữ liệu test được phép

Negative control:
  MEMBER_B GET /api/reports/RPT-A -> không lộ nội dung của A

Both controls must run against the intended build and host.
~~~

Nếu ca dương cũng thất bại vì token hết hạn, ca âm trả 403 chưa thể chứng minh backend có kiểm tra owner đúng. Ghi **BLOCKED_AUTH**, không PASS.

### 6.6. DAST có tác động không thể ép chạy để tránh fail-closed

Khi thao tác thử có thể xóa dữ liệu, tạo payment, thay quyền, tải heapdump hoặc dừng dịch vụ, **không** tự kích hoạt để “làm xanh gate”. Nếu môi trường không cho phép, phải thiết kế:

- Integration sandbox có fixture và rollback.
- Test unit/service cho guard và side effect.
- Cấu hình/chứng cứ từ owner khi endpoint không được phép runtime probe.
- Một mục **NOT_RUN/BLOCKED_SCOPE** minh bạch trong báo cáo.

Gate có thể fail-closed trước release R3 do thiếu một kiểm soát bắt buộc, nhưng **hành động khắc phục không phải là quét phá hoại production**. Cách khắc phục là chuẩn bị môi trường kiểm thử hợp lệ hoặc xin phê duyệt đúng quy trình.

## 7. Ma trận quyết định fail-open/fail-closed theo tình huống

### 7.1. Cùng một tín hiệu có thể dẫn đến quyết định khác nhau

| ID | Bước được bảo vệ | Tín hiệu | Risk profile | Quyết định minh họa | Tại sao |
|---|---|---|---|---|---|
| G01 | Merge nhánh thử nội bộ | Rule INFO exploratory timeout | R1, không dữ liệu thật | **ALLOW_WITH_WARNING** | Giữ tốc độ thử nghiệm; mở ticket và yêu cầu scan trước main |
| G02 | Merge main | CodeQL bắt buộc fail build | R2 | **HOLD / FAIL_SCAN** | Chưa đạt scan health, không thể coi là không có finding |
| G03 | Merge main | Semgrep mới báo pattern cần review | R2 | **NEEDS_TRIAGE** | Không tự chặn như confirmed critical, nhưng không bỏ qua |
| G04 | Release staging | ZAP không login vào account test | R2 | **BLOCKED_AUTH**, không công bố PASS | Không có coverage phần private |
| G05 | Promote production | Required BOLA regression test không chạy | R3 | **HOLD / FAIL_CLOSED** | Ranh giới quyền chưa được kiểm chứng |
| G06 | Promote production | Confirmed auth bypass trên build mới | R3 | **DENY / FAIL_SECURITY** | Có bằng chứng vượt ngưỡng |
| G07 | PR sửa tài liệu thuần | DAST active scan optional bị timeout | R1 | **ALLOW_WITH_WARNING** | Không cần ép active scan không liên quan |
| G08 | PR main | Tool báo một lỗ hổng cũ đã triage, không bị PR tác động | R2 | **BACKLOG_TRACKED** hoặc hold theo policy | Chống nợ cũ gây nghẽn vô cớ; vẫn giữ quản trị backlog |
| G09 | Release | Ngoại lệ đã duyệt nhưng hết hạn | R2/R3 | **HOLD / REAPPROVAL** | Không tự gia hạn |
| G10 | Deploy hotfix khẩn | Dịch vụ scanner bên ngoài bị outage | R3, hotfix có lợi ích giảm rủi ro cấp bách | **BREAK_GLASS_CANDIDATE** | Quy trình emergency tách biệt với fail-open ngầm |
| G11 | Merge main | CodeQL không báo vì module bị exclude | R2 | **FAIL_COVERAGE** | Không biến blind spot thành “scan sạch” |
| G12 | Staging smoke | 429/503 làm một số route không kiểm được | R2 | **INCONCLUSIVE**; giảm tải, retry có giới hạn | Không nói kiểm tra đã đạt |
| G13 | Release | Confirmed bug đã FIXED_VERIFIED ở main nhưng prod vẫn dùng build cũ | R3 | **HOLD hoặc rollout remediation theo policy** | Phải đánh giá đúng artifact đang triển khai |
| G14 | PR public API | SAST rule báo false positive, được review với source path ổn định | R2 | **ALLOW với suppression đúng scope** | Không chặn bởi alert đã được phủ định |
| G15 | PR thay security workflow | Scan config thay để vô hiệu hóa rule | R2/R3 | **HOLD / TRUSTED_REVIEW** | Phải bảo vệ tính toàn vẹn gate |

**Cột quyết định là ví dụ policy**, không phải kết quả scan thực tế. Cùng G10 có thể bị từ chối nếu chưa có quyền emergency hoặc patch không có kiểm soát phù hợp. Cùng G08 có thể bị chặn trong hệ thống có yêu cầu release tuyệt đối không được mang một lớp lỗi đã xác nhận.

### 7.2. Ma trận kết hợp tình trạng kiểm tra và rủi ro

| Trạng thái kiểm tra | R1 ở nhánh thử | R2 trước merge main | R3 trước production |
|---|---|---|---|
| PASS_VALIDATED | Cho qua nếu các gate khác đạt | Cho qua nếu đầy đủ | Cho qua nếu toàn bộ required gate đạt |
| Tool không chạy được, optional | Warn + ticket | Warn hoặc hold theo change risk | Có thể warn **chỉ nếu thật sự optional** theo policy |
| Tool không chạy được, required | Có thể defer ở nhánh thử | Hold / fail scan | Hold; emergency exception riêng nếu đủ điều kiện |
| Kết quả chưa xác minh, tác động nhỏ | Warn + triage | Triaging theo SLA | Triage trước release nếu liên quan rủi ro mục tiêu |
| Kết quả chưa xác minh, tác động tiềm năng lớn | Review trước khi cho tiếp | Hold pending decision | Hold hoặc reviewer phê duyệt với evidence |
| Confirmed violation vượt ngưỡng | Sửa hoặc giữ tùy bước | Fail security gate | Fail security gate |
| Không đủ dữ liệu kiểm thử quyền | Không tuyên bố PASS | Hold nếu quyền là required | Hold cho tới khi có assurance thay thế được duyệt |
| Exception còn hiệu lực, đúng scope | Cho qua có điều kiện | Cho qua nếu approval thỏa policy | Cần đủ cấp phê duyệt, kiểm soát bù và backfill |
| Exception hết hạn hoặc khác scope | Không áp dụng ngoại lệ | Hold cho tới review mới | Hold, không tự gia hạn |

**Fail-open chỉ hợp lệ khi gate được phân loại optional hoặc khi chính sách có ngoại lệ rõ ràng cho hành động đó.** Một tool được đánh dấu required trong policy không nên tự chuyển optional khi timeout.

### 7.3. Thứ tự ưu tiên của các quy tắc khi xung đột

Để tránh “luật cho qua” lấn át một điều kiện bắt buộc, có thể xác lập thứ tự:

1. **Bảo vệ phạm vi và danh tính:** chỉ xét artifact, branch, môi trường và principal đã được xác nhận.
2. **Các hard invariants:** không promote artifact sai chữ ký/provenance hoặc trái một ràng buộc bắt buộc của tổ chức.
3. **Scan health của required gates:** nếu thiếu, hold trừ quy trình override đúng thẩm quyền.
4. **Confirmed security violation:** so mức rủi ro với threshold và affected scope.
5. **High-impact candidate/triage:** hold/review theo policy.
6. **Optional findings và optional-tool outages:** warn/tracking theo môi trường.
7. **Ngoại lệ:** chỉ được ghi đè những điều kiện mà approver có quyền cho ngoại lệ, không bao trùm mọi hard invariant.

Một rule tổng quát kiểu “nếu PR từ nhánh dev thì cho qua” **không được ưu tiên hơn** quy tắc cấm tiết lộ secret trong bước deploy hoặc quy định giới hạn dữ liệu.

### 7.4. Quy tắc cho điều kiện chưa biết

Khi thiếu metadata như environment, asset tier hoặc scanner status:

~~~text
UNKNOWN environment
UNKNOWN deployment revision
UNKNOWN scan completion
UNKNOWN test principal
UNKNOWN exception approver
~~~

không nên chọn default ALLOW và ghi lý do “không rõ”. Có thể đặt **default HOLD/NEEDS_REVIEW** khi ra quyết định merge/release, yêu cầu bổ sung context; với kiểm tra optional trên nhánh thử có thể tạo cảnh báo mà không chặn.

**Unknown không có nghĩa fail-closed trong mọi tình huống runtime:** đây là nguyên tắc cho **quyết định chất lượng của CI/CD**. Với hệ thống đang phục vụ, hành động an toàn cần được định nghĩa riêng dựa trên threat model và yêu cầu sẵn sàng.

## 8. Thiết kế chính sách có thể kiểm thử (policy-as-code)

### 8.1. Đầu vào của bộ quyết định

Một bộ quyết định nên nhận **dữ liệu đã chuẩn hóa và có provenance**, không đọc bừa stdout của scanner để đoán:

~~~text
Change context:
  repository, PR/base/head SHA, affected components,
  target environment, artifact ID, asset tier, change category

Gate definitions:
  required/optional, scope, owner, timeout, acceptance criteria,
  rule-pack version, coverage expectations, fallback

Observations:
  process result, parsed format, tool/rule version, scan health,
  findings with source risk/confidence, triage state, evidence

Exceptions:
  issue/gate ID, environment, artifact/PR scope, approver,
  justification, effective time and expiry, compensating controls
~~~

Nếu tệp kết quả sai định dạng hoặc không kiểm chứng được nguồn, **không** tạo finding status “none” từ dữ liệu lỗi. Phân biệt ingestion failure với empty results có xác nhận.

### 8.2. Policy YAML minh họa

~~~yaml
# MÔ HÌNH NỘI BỘ, không phải schema native của GitHub/GitLab/ZAP/Semgrep.
policy_id: devsecops-gates-v1
default_decision: HOLD
environments:
  dev_pr:
    allow_non_required_outage: true
    required_controls:
      - trusted_workflow_integrity
  main_pr:
    allow_non_required_outage: true
    required_controls:
      - semgrep_scan_health
      - codeql_scan_health
      - required_unit_security_tests
  staging:
    required_controls:
      - build_integrity
      - authorization_fixture_tests
  production_release:
    required_controls:
      - artifact_provenance
      - release_sast_coverage
      - staging_authz_verification
      - approved_release_review

change_rules:
  - when:
      touched_components: [authentication, authorization, tenancy]
    require_additional:
      - role_object_regression_tests
  - when:
      touched_components: [ingress, cors, security_headers]
    require_additional:
      - configuration_validation
      - scoped_dast_smoke

finding_rules:
  - when:
      triage: CONFIRMED
      priority_at_least: P1
    decision: DENY
  - when:
      triage: NEEDS_REVIEW
      plausible_impact: HIGH
      environment_in: [main_pr, production_release]
    decision: HOLD
  - when:
      triage: FALSE_POSITIVE
      reviewed_with_evidence: true
    decision: IGNORE_ONLY_THIS_FINDING

exception_rules:
  must_match_exact_gate_and_scope: true
  require_named_approver: true
  require_expiry: true
  require_compensating_controls: true
  require_followup_and_audit: true
~~~

**Đây là cấu trúc mô tả nghiệp vụ**, không được nhận trực tiếp bởi bất kỳ CI engine nào. Những giá trị P1, environment, touched_components phải được tổ chức định nghĩa. Riêng mệnh đề IGNORE_ONLY_THIS_FINDING không được dùng để bỏ qua lỗi khác, lỗi scan hoặc cả lớp kiểm soát.

### 8.3. Pseudocode phân xử

~~~text
function evaluateGate(action, context, scans, findings, exceptions):
    policy = loadApprovedPolicy(context.environment, context.assetTier)
    if policy missing or context artifact/revision unknown:
        return HOLD("Cannot verify policy or target")

    requirements = deriveRequirements(policy, context.changeCategories)

    for each requirement in requirements:
        state = validateControlEvidence(requirement, scans)

        if state == PASS_VALIDATED:
            continue

        if requirement is OPTIONAL:
            recordWarning(requirement, state)
            continue

        exception = findApprovedBoundedException(
            requirement, context, exceptions)
        if exception is valid AND policy allows exception for this control:
            recordRiskAcceptance(exception)
            requireLaterVerification(exception)
            continue

        return HOLD("Required control missing or invalid", requirement)

    for each finding in findings:
        if finding has invalid provenance or uncertain identity:
            markForTriage(finding)
            if policy demands review for potential impact:
                return HOLD("Finding needs triage", finding)
            continue

        if finding is CONFIRMED and exceeds policy threshold:
            if not hasValidPermittedException(finding, context):
                return DENY("Confirmed policy violation", finding)

    return ALLOW_WITH_WARNINGS_IF_ANY()
~~~

**Pseudocode** này chỉ mô tả nguyên tắc. Một triển khai thật phải tránh dừng ở finding đầu rồi làm mất khả năng xuất báo cáo đầy đủ; có thể thu thập mọi lý do HOLD/DENY và phát ra một quyết định tổng hợp. Hàm validateControlEvidence phải xem **đúng scope, revision và dấu hiệu kiểm tra hoàn tất**, không đơn giản “file có tồn tại”.

### 8.4. Vì sao quyết định cần giữ lý do?

Một output có thể là:

~~~json
{
  "policyVersion": "devsecops-gates-v1",
  "environment": "main_pr",
  "artifactRevision": "EXAMPLE-HEAD-42",
  "decision": "HOLD",
  "reasons": [
    {
      "code": "REQUIRED_SCAN_MISSING",
      "control": "codeql_scan_health",
      "evidence": "CodeQL database build did not complete"
    },
    {
      "code": "FINDING_NEEDS_TRIAGE",
      "findingId": "EXAMPLE-SQL-17",
      "evidence": "Semgrep pattern, source control unverified"
    }
  ],
  "permittedOverride": "security-review-only",
  "approvalStatus": "NOT_REQUESTED"
}
~~~

Đây là **JSON kết quả minh họa**, không phải JSON SARIF. Nó cho reviewer thấy **HOLD vì thiếu scan và thiếu triage**, thay vì một check đỏ không có nguyên nhân. Trường permittedOverride ở ví dụ chỉ nói **loại phê duyệt có thể xem xét**, không cấp quyền tự bypass.

### 8.5. Tách “policy decision” khỏi “job status”

Một CI runner thường hiểu SUCCESS/FAILURE/CANCELLED, còn chính sách của tổ chức có nhiều tình trạng. Có thể ánh xạ:

| Chính sách | CI check kỹ thuật | Thông điệp cho reviewer |
|---|---|---|
| ALLOW | Success | Các required controls đã đạt trong phạm vi |
| ALLOW_WITH_WARNING | Success hoặc neutral theo cơ chế nền tảng | Có kiểm tra optional chưa chạy; phải hiển thị warning/ticket |
| HOLD | Failure/pending check | Không đủ bằng chứng, cần hành động chỉ rõ |
| DENY | Failure | Vi phạm bảo mật vượt ngưỡng, cần sửa/ngoại lệ |
| EXCEPTION_GRANTED | Success có điều kiện nếu chính sách cho phép | Liệt kê scope, owner, thời hạn và controls bù |
| CANCELLED_STALE_RUN | Cancelled | Run này không áp dụng cho commit mới |

**Một check success có warnings không được mô tả là “SAST/DAST verified safe”.** Nền tảng có thể không hỗ trợ trạng thái neutral/pending giống nhau; khi thiết kế cần kiểm tra UI, branch protection và cách người dùng nhìn thấy cảnh báo.

### 8.6. Không để chính policy bị PR vô hiệu hóa

Nếu PR có thể chỉnh file chính sách rồi tự đặt default_decision thành ALLOW, gate có thể thất bại về ranh giới tin cậy.

Biện pháp:

- Pin **policy version** hoặc dùng nguồn tin cậy do nhóm vận hành sở hữu.
- Yêu cầu review độc lập cho thay đổi workflow, required controls và rule pack.
- Không cấp quyền ghi/deploy cho job build code từ PR chưa được tin cậy.
- Ghi policy hash và revision trong quyết định đã phát hành.
- Kiểm thử các fixture tạo lỗi để phát hiện policy/script bị tắt.
- Tách quyền cập nhật policy, quyền xác nhận finding và quyền chấp thuận ngoại lệ theo tổ chức.

**Đặt gate trong một file YAML không tự tạo tính toàn vẹn**: phải bảo vệ ai có thể sửa file, cách nó được nạp và quyền của runner thực thi.

## 9. Thiết kế ngoại lệ: risk acceptance không phải tắt báo động

### 9.1. Khi nào có thể xem xét ngoại lệ?

Ví dụ hợp lý cần được review:

- Scanner chính thức đang outage, nhưng hotfix cấp bách phải chặn một con đường khai thác đang tồn tại.
- Một rule có false positive đã được chứng minh rõ cho một đoạn mã và phiên bản cụ thể.
- DAST không được phép chạy một action nguy hiểm ở staging, nhưng có **integration test cô lập và bằng chứng kiểm soát quyền tương đương đủ cho yêu cầu**.
- Một lỗi chưa thể sửa ngay có kiểm soát bù hiệu quả, chấp nhận rủi ro được phê duyệt và có deadline.

**Không** xem việc developer không thích delay hoặc pipeline hay báo lỗi là lý do tự động cấp ngoại lệ. Gặp quá nhiều ngoại lệ là tín hiệu **cần cải thiện quality gate hoặc rule quality**, không chỉ tăng ngưỡng cho qua.

### 9.2. Các trường cần có của một ngoại lệ

~~~yaml
# Ví dụ hồ sơ risk exception, không phải record đã được phê duyệt.
exception_id: "EXC-EXAMPLE-104"
scope:
  service: "reports-api"
  environment: "staging"
  protected_action: "promote-to-test-ring"
  control: "optional_extended_dast"
  artifact_revision: "EXAMPLE-COMMIT-42"
reason: "Tool timeout; focused authz tests completed with fixture"
evidence_refs:
  - "restricted-artifact://scan-health-42"
  - "restricted-artifact://authz-regression-42"
impact_assessment: "No production data in test ring"
compensating_controls:
  - "Canary-only test ring"
  - "No production promotion until required DAST evidence is available"
approver_role: "authorized-security-owner"
approver_identity: null
approved_at: null
expires_at: "2026-12-15T00:00:00Z"
follow_up_owner: "team-platform"
follow_up_action: "Rerun extended scan and review before promotion"
status: PENDING_APPROVAL
~~~

Đây là **fixture**: approver_identity chưa có nên **không phải ngoại lệ hợp lệ**. Trường expires_at không làm ngoại lệ có hiệu lực nếu chưa có approval. Khi thay đổi revision, route, policy hoặc môi trường, phải xác nhận scope ngoại lệ còn áp dụng hay không; không tự mở rộng từ staging sang production.

### 9.3. Phân biệt loại ngoại lệ

| Loại | Ví dụ | Những gì **không** được suy |
|---|---|---|
| False-positive suppression | Taint rule báo sai vì input đã được bound và chứng minh | Không tự phủ định mọi finding cùng rule |
| Temporary risk acceptance | Có vấn đề thật, chấp nhận đến mốc sửa | Không có nghĩa vấn đề đã fix |
| Tool outage exception | Scanner bắt buộc tạm không dùng được | Không đồng nghĩa đã kiểm tra bằng nguồn khác |
| Scope exception | Không thử action ghi dữ liệu trên shared staging | Không có phép thử thì không được báo PASS |
| Emergency change approval | Hotfix được ưu tiên với assurance thay thế | Không cho phép bật quyền runtime trái phép hoặc giữ bypass vô hạn |

**Nguồn thẩm quyền** của từng ngoại lệ có thể khác nhau. Một security engineer xác nhận false positive có thể không có quyền phê duyệt rủi ro doanh nghiệp vượt ngưỡng; cần tách vai trò.

### 9.4. Cơ chế hết hạn phải vận hành thực

Một ngoại lệ có expiry nhưng không được kiểm tra lại trong pipeline có thể trở thành bypass vô hạn. Thiết kế cần:

1. Kiểm tra thời gian và trạng thái approval ở mỗi lần đánh giá gate.
2. So đúng gate, artifact, service, environment và finding identity.
3. Gửi cảnh báo trước mốc expiry theo quy trình nội bộ.
4. Khi hết hạn, **không tự gia hạn**; quay về trạng thái yêu cầu kiểm tra/phê duyệt.
5. Ghi lịch sử ai duyệt, ai thay đổi, kết quả revalidation và thời điểm đóng.
6. Nếu issue đã được sửa và xác minh, đóng ngoại lệ bằng **fix evidence**, không xóa lịch sử.

Ngoại lệ là một **quyết định rủi ro có thể kiểm toán**. Không đặt một biến cấu hình kiểu BYPASS_ALL_SECURITY=true làm cách vận hành thường ngày.

### 9.5. Không dùng exception của một gate để loại bỏ cả lớp bảo vệ

Giả sử doanh nghiệp đồng ý tạm bỏ qua việc chạy CodeQL do database build hỏng. Điều đó **không** tự cho phép:

- Bỏ unit test có kiểm tra phân quyền.
- Bỏ Semgrep đang hoạt động.
- Bỏ signing/provenance của artifact.
- Bỏ xét confirmed BOLA đã được báo từ trước.
- Bỏ yêu cầu môi trường staging riêng khi thực hiện DAST.
- Tắt kiểm soát authorization của ứng dụng runtime.

Mỗi ngoại lệ nên chỉ áp cho **một requirement có ID rõ ràng** và một bước được bảo vệ, không tạo “bypass mọi thứ” theo môi trường.

## 10. Tích hợp kiểm soát vào CI mà không mất tín hiệu lỗi

### 10.1. Ba tầng kết quả cần được lưu

Một pipeline hợp lý:

~~~text
1. Scanner execution:
   exit status, logs, artifacts, duration, tool version, scan scope

2. Parser/normalizer:
   schema validation, findings, provenance, coverage report

3. Policy evaluator:
   required control coverage, triage, exception, ALLOW/HOLD/DENY
~~~

Phân tách giúp tránh lỗi:

~~~text
Scanner failed
  -> parser reads empty file
  -> metrics says no results
  -> release becomes green
~~~

Không được dùng một dữ liệu không tồn tại để đại diện cho kết quả âm tính đã được xác minh.

### 10.2. Ghi nhận exit code mà không âm thầm bỏ qua

Ví dụ **Bash khái niệm** cho job Semgrep trong môi trường thử:

~~~bash
#!/usr/bin/env bash
set -u

# Quy tắc/phiên bản đã được tổ chức pin từ trước.
# Ví dụ không cài Semgrep và không thay thế toàn bộ policy engine.
semgrep scan --config p/owasp-top-ten \
  --sarif --output semgrep.sarif .
scan_exit=$?

printf 'SCAN_PROCESS_EXIT=%s\n' "$scan_exit"

if [ ! -s semgrep.sarif ]; then
  echo "FAIL_SCAN: SARIF missing or empty" >&2
  exit 20
fi

# Điều kiện sơ bộ, KHÔNG thay JSON Schema validator đầy đủ.
if ! jq -e '.version == "2.1.0" and (.runs | type == "array")' \
  semgrep.sarif >/dev/null; then
  echo "FAIL_INGEST: invalid or unexpected SARIF" >&2
  exit 21
fi

# Không tự coi scan_exit khác 0 là lỗi ứng dụng hay security finding.
# Mapping exit code theo CLI version phải được xác nhận trước.
if [ "$scan_exit" -ne 0 ]; then
  echo "NEEDS_SCAN_STATUS_REVIEW: nonzero Semgrep exit" >&2
  exit 22
fi

echo "Execution and preliminary format checks passed."
echo "Security policy evaluation is a separate required step."
~~~

**Giới hạn:** Script chỉ minh họa việc **bảo toàn nguyên nhân lỗi** thay vì thêm lệnh bỏ qua exit status. Nó chưa kiểm tra đủ rule count, file count, scan completeness, SARIF schema đầy đủ, quyền artifact hay triage. Lệnh Semgrep và dữ liệu từ registry phải được xác nhận ở phiên bản pin thực tế. Một job CI khác phải thực hiện policy evaluation trước khi chấp thuận merge/deploy.

### 10.3. Điều gì sai với cách đặt continue-on-error bừa bãi?

Một số CI cung cấp tùy chọn như **continue-on-error**, **allow_failure** hoặc cơ chế check không bắt buộc. Chúng có mục đích hợp lệ với exploratory checks, nhưng nếu áp lên required security check mà không có evaluator khác, pipeline có thể báo success dù scanner crash.

Khuyến nghị:

- Định nghĩa rõ những jobs nào **required** theo môi trường và change risk.
- Với optional check, báo neutral/warning kèm lý do, không biến thành “SAST pass”.
- Với required check, nếu failed vì kỹ thuật, đánh dấu **FAIL_SCAN** và cho retry/troubleshooting.
- Nếu có exception, điều kiện đó phải đi qua **bộ đánh giá có thẩm quyền** và xuất audit.
- Xác minh cách branch protection/release policy của nền tảng xử lý check status, skipped jobs và cancelled runs.

Đừng coi việc pipeline tổng thể màu xanh là bằng chứng rằng từng security control đã được thực hiện. Cần **required-check inventory** với phiên bản policy.

### 10.4. Kiểm tra được đủ phạm vi mới gọi là PASS

Một validator thực tế cần nhiều hơn “file tồn tại”:

| Kiểm tra | Ví dụ |
|---|---|
| Tool invocation | Đúng executable, phiên bản, ruleset/query suite |
| Revision | Semgrep/CodeQL phân tích đúng commit/build |
| Source coverage | Java controllers và services dự kiến được quét |
| Parse | SARIF/native report hợp lệ, không bị cắt khi timeout |
| Rule availability | Ruleset có các rule bắt buộc hoặc policy version tương thích |
| Query database | CodeQL extractor/build có đầy đủ module cần phân tích |
| PR context | Base/head tương thích nếu so finding mới |
| Findings | Thông tin vị trí/flow/rule và triage đủ cho gate |
| Privilege | Runner không có secrets không cần thiết từ PR không tin cậy |
| Output protection | Report không xuất token, Cookie hoặc PII vào log/artifact công khai |

Một SARIF có 0 results nhưng có **run health không đạt** phải báo không đủ dữ liệu. Nếu report gốc không cung cấp đủ scan health, cần ghi nhận từ **bước wrapper/runner** đáng tin thay vì suy ra từ số lượng alerts.

### 10.5. Quản lý thời gian timeout và retry

Retry một scanner read-only trên cùng revision có thể hữu ích khi lỗi kết nối tạm thời. Tuy nhiên:

- Đặt số lần retry và tổng thời gian tối đa.
- Giữ trạng thái cả những lần retry, không chỉ lần cuối.
- Không retry liên tục khi lỗi do ruleset sai hoặc build không thể thành công.
- Không tự retry request DAST có **side effect**, nhất là POST/PATCH/DELETE khi response timeout và trạng thái server chưa rõ.
- Không dùng retry dày khiến staging quá tải, gặp 429 hoặc tạo finding nhiễu.
- Khi retry không giải quyết, áp fail-open/fail-closed theo policy chứ không ẩn kết quả.

Một job yêu cầu DAST xác thực nên kiểm tra **identity và phiên** trước/sau các đợt test dài; nếu mất phiên phải đánh dấu coverage thiếu, không chỉ tiếp tục với request 302/401.

### 10.6. Bảo vệ ranh giới tin cậy của quality gate

PR từ fork có thể chứa build script, rule config hoặc dependency có mã thực thi. Nếu job yêu cầu quyền cao để upload kết quả, đừng đưa mã PR chưa tin cậy vào cùng ngữ cảnh có deploy token hoặc production secrets.

Các bước an toàn thường gồm:

1. Quét PR với quyền tối thiểu và runner cô lập.
2. Không cung cấp secrets production cho job xử lý code chưa tin cậy.
3. Lấy ruleset/policy bắt buộc từ nguồn tin cậy hoặc yêu cầu review độc lập cho thay đổi.
4. Trusted publisher chỉ nhận dữ liệu đã kiểm tra cấu trúc, phạm vi và provenance; không chạy shell script lấy từ artifact PR.
5. Không biến một file “policy override” do PR tự viết thành quyền bỏ qua gate.
6. Lưu audit của người phê duyệt và mốc revision đang được bảo vệ.

**Fail-closed không có ý nghĩa** nếu kẻ tấn công chỉ cần đổi file workflow trong PR để làm các required jobs không chạy.

## 11. Emergency release và break-glass: tránh hai cực đoan

### 11.1. Một bản vá khẩn có thể phải đi qua quy trình khác

Giả sử một ứng dụng production có một lỗi phân quyền đã được xác nhận, người dùng trái quyền có thể truy cập dữ liệu test trong bản chạy. Nhóm có một hotfix giới hạn phạm vi nhưng dịch vụ phân tích CodeQL bên ngoài đang bị outage. Có hai rủi ro đối lập:

**Nếu fail-open vô điều kiện:** bản patch mới có thể đưa thêm lỗi, hoặc quá trình deploy chạy mã chưa được review.

**Nếu fail-closed mà không có đường xử lý emergency:** bản vá giảm rủi ro bị trì hoãn, để lỗ hổng đã biết tiếp tục tồn tại.

Một giải pháp là **break-glass được thiết kế trước**, không phải một nút ẩn “skip all tests”. Quy trình này cần kiểm soát thay thế, quyền phê duyệt và thời hạn kết thúc.

### 11.2. Các điều kiện trước khi đề xuất break-glass

- Có **sự kiện khẩn cấp thực** hoặc yêu cầu vận hành đã được owner xác nhận.
- Xác định rõ bản sửa, commit, artifact, service và environment.
- Có **thay đổi tối thiểu**, reviewer độc lập và test trọng tâm cho rủi ro.
- Các kiểm tra còn hoạt động vẫn phải chạy; không bỏ cả bộ chỉ vì một scanner outage.
- Có **kế hoạch rollout/canary/rollback** phù hợp; không tự giả định rollback luôn an toàn cho migration hoặc dữ liệu.
- Có người có thẩm quyền chấp thuận, ghi nhận thời điểm và lý do.
- Có deadline chạy lại scanner, đánh giá kết quả và xử lý finding mới.
- Nếu kiểm tra bù không đủ bảo vệ dữ liệu nhạy cảm, **không** dùng khẩn cấp làm lý do mặc định bỏ qua.

### 11.3. Quy trình được minh họa

~~~mermaid
flowchart TD
    A[Hotfix hoặc rollback khẩn] --> B[Đánh giá rủi ro trì hoãn so với triển khai]
    B --> C{Required tool có thể chạy đúng thời điểm?}
    C -->|Có| D[Thực hiện normal gate]
    C -->|Không| E[Đánh dấu FAIL_SCAN, không biến thành PASS]
    E --> F[Phê duyệt emergency theo thẩm quyền]
    F --> G{Có alternative assurance và controls phù hợp?}
    G -->|Không| H[Không promote, tìm mitigation khác]
    G -->|Có| I[Deploy phạm vi giới hạn/canary nếu được phép]
    I --> J[Quan sát, rollback criteria, audit]
    J --> K[Backfill scan + triage trong hạn]
    K --> L[Đóng exception bằng bằng chứng hoặc mở remediation]
~~~

Sơ đồ không có nghĩa mọi hotfix đều cần canary; một rollback khẩn có thể cần hành động nhanh khác. Điểm chính là **đường quyết định có kiểm toán và điều kiện rõ**, không ngầm cho qua vì tool lỗi.

### 11.4. Bản ghi emergency phải trả lời gì?

| Trường | Cần ghi |
|---|---|
| Incident/change ID | Sự kiện/nhu cầu khẩn và owner |
| Risk of delay | Hậu quả nếu không sửa ngay |
| Risk of change | Những rủi ro khi đưa patch chưa đủ kiểm tra |
| Missing evidence | Gate nào thất bại, nguyên nhân kỹ thuật, scope |
| Alternate assurance | Code review, tests, scans khác có liên quan |
| Protected action | Merge main, promote artifact hay production rollout |
| Artifact and deployment | SHA, build ID, môi trường và vùng rollout |
| Approval | Người phê duyệt có thẩm quyền, thời gian và cấp độ |
| Compensating controls | Giới hạn feature/traffic, monitoring, rollback nếu khả thi |
| Expiry/backfill | Hạn hoàn tất required scan và review phát hiện |
| Postmortem | Vì sao scanner outage, cách giảm tái diễn |

Nếu sau deploy backfill phát hiện issue mới nghiêm trọng, nhóm phải có **quy trình ứng phó theo tác động**, không chỉ sửa lại màu check cũ. Điều đó có thể bao gồm tạm ngăn tính năng, rollout patch khác hoặc rollback sau khi đánh giá an toàn dữ liệu.

### 11.5. Fail-open theo tầng, không cho toàn hệ thống trượt

~~~text
PR thử nghiệm:
  Optional exploratory DAST timeout -> warn, không chặn merge dev

PR main:
  Required CodeQL lỗi -> hold, hoặc exception riêng có phê duyệt

Staging:
  Regression authorization test phải đạt trước promotion

Production release:
  Chỉ promote artifact có provenance và required assurance
  hoặc emergency approval tường minh
~~~

**Cho qua ở tầng thấp không tự cho qua ở tầng cao.** Nếu dev PR đã fail-open cho một test optional, lần promote lên staging/release vẫn phải đánh giá các gate yêu cầu ở chính bước đó.

### 11.6. Khác biệt giữa bypass gate và rollback production

Gate không nên ngăn một **hành động cứu hệ thống** một cách máy móc. Ví dụ rollback tới bản đã xác minh ổn định có thể giảm tác động nhanh hơn đợi scanner, nhưng vẫn cần so:

- Bản rollback có chứa lỗ hổng cũ hay dữ liệu schema không tương thích không?
- Rollback tác động thế nào đến transaction đang xử lý?
- Có thể bật feature flag an toàn hơn thay vì đảo toàn bộ release không?
- Có cơ chế kiểm toán việc triển khai khẩn không?
- Những kiểm tra hậu triển khai nào phải chạy ngay?

Trong sản phẩm thực tế, **quyết định operational continuity** do đội sở hữu dịch vụ cùng security/release authority đưa ra; bài học không mặc định “rollback luôn đúng” hoặc “deploy patch luôn đúng”.

## 12. Kiểm thử chính quality gate trước khi tin vào nó

### 12.1. Quality gate cần negative test

Một gate được thiết kế để chặn vi phạm bảo mật mà chưa bao giờ được thử với một kết quả vi phạm giả có thể đang **không hoạt động**. Hãy xây fixture có output và trạng thái đã biết:

| Test | Input giả định | Kỳ vọng |
|---|---|---|
| T01 | SAST kết thúc đủ scope, không finding | PASS_SCAN, sau đó đánh giá gate khác |
| T02 | Required CodeQL process lỗi | FAIL_SCAN, không có “0 findings” |
| T03 | SARIF sai cú pháp | FAIL_INGEST/HOLD |
| T04 | CodeQL thiếu module do build skip | FAIL_COVERAGE/HOLD nếu module bắt buộc |
| T05 | Confirmed P1 mới trên artifact | DENY/FAIL_SECURITY |
| T06 | Semgrep pattern INFO chưa review | NEEDS_REVIEW/warn theo policy, không confirmed |
| T07 | Optional exploratory scan timeout ở dev branch | ALLOW_WITH_WARNING + follow-up |
| T08 | Cùng optional scan timeout trước R3 release nhưng được đổi thành required | HOLD |
| T09 | Ngoại lệ khớp đúng finding, approval và expiry hợp lệ | Conditional approval trong scope |
| T10 | Ngoại lệ hết hạn, khác artifact hoặc không có approver | HOLD/DENY, không tự gia hạn |
| T11 | PR sửa file policy để tắt scan | Trusted policy validation phát hiện |
| T12 | Required DAST session expired | BLOCKED_AUTH, không báo PASS |
| T13 | Lỗi cũ vắng mặt vì rule bị tắt | OUT_OF_COVERAGE, không FIXED_VERIFIED |
| T14 | DAST bị 429 sau nhiều request | INCONCLUSIVE và rate-limit handling, không brute force |
| T15 | Tool optional được thay bản mới với output khác schema | WARN/FAIL_INGEST, có owner nâng cấp |

Thực hiện những test này trong **pipeline sandbox hoặc test harness của policy engine**; không cần cố tình làm hỏng production, leak token hay gây outage thật.

### 12.2. Fault injection an toàn cho gate

Trong môi trường thử có thể mô phỏng:

- Scanner executable trả exit status lỗi nhưng vẫn tạo một file báo cáo rỗng.
- Scanner kết thúc thành công nhưng file SARIF bị cắt.
- Query pack chỉ còn một rule và thiếu rule critical.
- Source scope bị chuyển sang thư mục không chứa code.
- Metadata của PR thiếu head commit.
- Exception record hết hạn vào đúng mốc UTC.
- Tài khoản test của DAST bị hết phiên trước khi vào private route.
- Một finding đã bị triage false positive nhưng code path đã thay đổi.

Kiểm tra **mỗi trạng thái phải hiện ra đúng trên check dashboard**; một policy engine nội bộ trả HOLD nhưng branch protection vẫn cho merge không phải là một gate vận hành đúng.

### 12.3. Test khả năng phục hồi của scanner

| Vấn đề vận hành | Thiết kế phục hồi |
|---|---|
| Registry/rule source outage | Dùng bản pin được phê duyệt khi hợp lệ, không tải phiên bản không kiểm chứng |
| Runner thiếu tài nguyên | Tăng sizing, tối ưu scan, chia job theo module nếu giữ đủ context |
| Tool timeout | Retry có giới hạn và ghi nguyên nhân |
| External service rate limit | Backoff phù hợp, không spam |
| File báo cáo quá lớn | Lưu artifact phù hợp, streaming/validation an toàn |
| Database build chậm | Cache tin cậy, build setup đúng dự án |
| Credential không hợp lệ | Khắc phục identity/permissions, không bypass bằng quyền admin rộng |
| Quá nhiều false positives | Nâng chất lượng ruleset, chuẩn hóa triage, suppression có hạn |

Độ ổn định không đạt cần được đưa vào backlog vận hành: một gate fail-closed thường xuyên bị lỗi sẽ làm đội phát triển tìm cách tắt nó. **Nâng reliability của security tooling cũng là một hoạt động cải thiện bảo mật.**

### 12.4. Kiểm thử nguyên tắc không báo xanh giả

Hãy tạo một fixture trong đó CodeQL lỗi build và một script vô tình tạo file SARIF có mảng results rỗng. Định nghĩa đúng:

~~~text
codeql_process_status = ERROR
codeql_scan_complete = false
codeql_results_count = UNKNOWN
codeql_coverage = INCOMPLETE
gate_decision = HOLD if CodeQL is required
~~~

Định nghĩa **sai**:

~~~text
codeql_results_count = 0
gate_decision = ALLOW
dashboard_message = "No vulnerabilities found"
~~~

Test này nên nằm trong bộ regression test của policy engine, giống như test unit của mã ứng dụng.

### 12.5. Kiểm tra cơ chế ghi audit

Mỗi quyết định cần truy được:

- Policy version/hash và ai có quyền sửa.
- Artifact/revision/deployment và step được bảo vệ.
- Required vs optional checks được áp dụng.
- Scan result/coverage và tình trạng dữ liệu nguồn.
- Finding/triage/priority đã được sử dụng.
- Ngoại lệ, người duyệt, phạm vi, expiry và các kiểm soát bù.
- Kết quả cuối cùng, thời gian, ai xác nhận và hành động tiếp theo.

Không nhất thiết phải đưa **raw token, body chứa PII hoặc secret** vào audit để làm chứng cứ. Dùng reference tới kho evidence có quyền, dữ liệu đã che và metadata đủ xác minh.

## 13. Năm kịch bản xuyên suốt để chọn gate

### 13.1. Kịch bản A — PR trên nhánh thử, SAST optional bị lỗi

**Bối cảnh:**

~~~text
Service: internal-demo
Environment: dev branch
Asset tier: R1
Change: thêm chức năng demo không tiếp xúc dữ liệu production
Semgrep required light rules: PASS
CodeQL deep scan exploratory: TOOL_TIMEOUT
Unit tests: PASS
~~~

**Quyết định gợi ý:** Có thể **ALLOW_WITH_WARNING** cho việc merge vào nhánh thử, không cho phép đưa trực tiếp vào production. Ghi rõ:

- CodeQL deep scan **chưa chạy đạt**; không báo CodeQL PASS.
- Ticket theo dõi và retry job trước merge main hoặc promotion.
- Chủ xử lý là người sở hữu pipeline/tool.
- Bước main/release vẫn yêu cầu deep scan nếu policy gắn REQUIRED.

**Tại sao không luôn HOLD?** Nếu phép thử thật sự optional ở giai đoạn này và rủi ro có thể được kiểm soát, cho phép thử nghiệm giúp giảm chậm trễ mà không đồng nghĩa chấp nhận production risk.

**Tại sao không mặc định ALLOW cho mọi nơi?** Dữ liệu, exposure và hành động thay đổi ở những cổng sau. Một exception cho dev branch không cấp quyền promote bản build tương ứng.

### 13.2. Kịch bản B — PR đổi policy phân quyền trên main

**Bối cảnh:**

~~~text
Service: reports-api
Environment: PR -> main
Asset tier: R3, private multi-tenant data
Change: thay Spring SecurityFilterChain và điều kiện owner
Semgrep: PASS scan health, 1 candidate requires review
CodeQL: FAIL_BUILD, no reliable output
Authz integration fixture tests: NOT_RUN
~~~

**Quyết định gợi ý:** **HOLD/FAIL_CLOSED** ở gate merge main. Có ít nhất hai điều kiện required chưa đạt: CodeQL và authorization regression tests. Semgrep đã chạy không bù được toàn bộ thiếu sót nếu policy yêu cầu các kiểm tra khác nhau.

Các bước tiếp:

1. Sửa build/extraction của CodeQL, kiểm tra đủ module và query pack.
2. Tạo fixture MEMBER_A/MEMBER_B, đối tượng giả có owner và tenant rõ.
3. Chạy positive/negative authz tests trên code/PR revision đang kiểm.
4. Triage candidate Semgrep; xác định guard nằm ở filter/service hay thiếu thật.
5. Chỉ khi required evidence đủ, policy evaluation mới cho merge hoặc trình ngoại lệ có thẩm quyền.

**Không** gọi một response 403 do WAF/CSRF chặn từ ngoài là bằng chứng quyền object trong service đã đúng. Cần biết phép thử có chạm đúng ranh giới cần xác minh.

### 13.3. Kịch bản C — Staging DAST không xác thực được

**Bối cảnh:**

~~~text
Service: catalog-api
Environment: staging
Asset tier: R2
ZAP context: đúng host
Session status: token hết hạn sau 10 phút
Private coverage: 4 trong 20 route
Alert count: 0
Release requirement: authenticated access checks on all 20 routes
~~~

Kết quả phù hợp:

~~~text
scan_health = PARTIAL
authenticated_test_coverage = 4 / 20 = 20%
blocked_cases = 16
security_result = INCONCLUSIVE
release_gate = HOLD
~~~

Không lấy **0 alerts** làm câu trả lời cho 16 route chưa được kiểm. Có thể xây cơ chế refresh token trong test harness, login với account test được cấp phép, chia scan thành nhiều lượt hoặc dùng integration tests theo hợp đồng quyền. Không tự dùng account quản trị thật hoặc tăng active scan lên các endpoint phá hoại.

Nếu ban đầu authenticated scan chỉ là **exploratory optional check** cho một preview environment, policy có thể cho qua preview, nhưng phải ghi đủ coverage và vẫn giữ required release gate ở phía sau.

### 13.4. Kịch bản D — Rule mới tạo hàng trăm cảnh báo

**Bối cảnh:**

~~~text
PR: chỉ đổi logic search, không sửa logging
Rule pack: tăng từ r4 lên r5
Finding count: tăng từ 5 lên 205
New rule: cảnh báo mọi lệnh log có thể chứa dữ liệu nhạy cảm
Triage: phần lớn chưa xác minh
~~~

Sai lầm 1: **Chặn mọi PR** ngay vì số cảnh báo vượt 200, bất kể chúng có tồn tại trước PR hay không.

Sai lầm 2: **Tắt rule hoặc fail-open toàn bộ** vì quá ồn.

Hướng xử lý:

- Lưu ruleset r4/r5 và scan scope; đánh dấu **first-observed-after-rule-change**.
- Review mẫu dương/âm, nguồn dữ liệu nhạy cảm, mức độ log thực, masking và khả năng tiếp cận.
- Phân loại lỗi mới do PR, nợ cũ mới được phát hiện và rule false positives.
- Cân nhắc staged rollout: rule mới **warn + bounded triage** ở giai đoạn học chất lượng, sau đó chuyển required khi chính sách và rule đạt tiêu chuẩn.
- Với finding có impact cao và evidence rõ, không chờ hoàn thành mọi alert mới rồi mới xử lý.

**Bài học:** Fail-closed hữu ích cho những kiểm tra đáng tin và có tiêu chí chặn rõ; một rule chưa ổn định có thể nên bắt đầu ở chế độ **observe** để tránh hệ thống quality gate bị đội phát triển vô hiệu hóa vì quá nhiều false positives.

### 13.5. Kịch bản E — Hotfix khẩn trong lúc scanner outage

**Bối cảnh:**

~~~text
Service: payments-api
Environment: production release
Asset tier: R3
Existing defect: confirmed authorization bypass
Patch: chặn đường request trái quyền, thay đổi 8 dòng service code
Scanner outage: CodeQL service không khả dụng
Semgrep: hoàn tất
Focused authorization tests: PASS trong test environment
Threat: trì hoãn hotfix kéo dài exposure
~~~

Không thể chỉ nói “R3 nên fail-closed” rồi kết thúc; cũng không thể cho qua ngay vì “chỉ thay 8 dòng”. Quy trình emergency:

1. Owner đánh giá **rủi ro trì hoãn** và **rủi ro thay đổi** có căn cứ.
2. Đảm bảo đúng patch, commit, artifact và review bởi người được chỉ định.
3. Chạy mọi required check còn khả dụng và targeted tests đã được cấp phép.
4. Xác minh phương án containment tạm thời nếu có (ví dụ khóa feature không thiết yếu).
5. Người có thẩm quyền quyết định cho một **bounded break-glass**, nếu policy cho phép.
6. Rollout có giám sát và rollback/mitigation plan phù hợp.
7. Chạy lại CodeQL, triage kết quả và đóng ngoại lệ trong hạn.

Nếu dữ liệu chứng minh patch chưa đủ hoặc điều kiện rollback nguy hiểm, có thể chọn mitigation khác thay vì deployment. Quyết định cần được ghi **bằng chứng và người chịu trách nhiệm**, không thể tự động suy từ việc một scanner đang outage.

### 13.6. Kịch bản F — Không phải cùng một finding ở các môi trường

Giả sử Semgrep cảnh báo một lời gọi xử lý file, nhưng staging DAST không tái hiện path traversal và production lại chạy bản build cũ:

| Nguồn | Phạm vi | Quan sát |
|---|---|---|
| Semgrep | PR commit c50 | Path join cần review |
| CodeQL | Main commit c46 | Không thấy flow qua endpoint |
| ZAP | Staging build c48 | 404 ở route test |
| Production | Build c40 | Chưa được xác minh |

Không có căn cứ hợp nhất thành “đã được xác minh an toàn” hoặc “đã được khai thác”. Cần so:

- Cùng **revision** hay chưa?
- Route/handler đã tồn tại ở mỗi build không?
- SAST rule pack và scan scope có phù hợp không?
- DAST có đúng URL, identity, path và fixture không?
- Test 404 có do gateway/feature flag hay bản deploy khác không?

**Quyết định gate:** Nếu required evidence cho release chưa có, **HOLD theo chính sách** hoặc xin đánh giá ngoại lệ; không dùng một DAST 404 ở staging c48 để chứng minh production c40 an toàn.

## 14. Đo độ tin cậy và hiệu quả của quality gate

### 14.1. Cần nhìn cả chất lượng lẫn độ sẵn sàng

| Chỉ số | Định nghĩa gợi ý | Điều cần lưu ý |
|---|---|---|
| Required scan completion rate | Lần kiểm tra bắt buộc đạt scan health / lần kiểm tra bắt buộc được kỳ vọng | Không phải tỷ lệ ứng dụng an toàn |
| Fail-open count | Số lần cho qua khi có phép kiểm tra chưa đủ bằng chứng | Phân tách optional với approved override |
| Fail-open exposure time | Thời gian từ khi cho qua đến khi backfill/đóng exception | Thường quan trọng hơn số lần đơn thuần |
| Gate false-block rate | Quyết định HOLD/DENY sau review được xác định không đúng theo policy | Cần phân biệt scanner FP và policy bug |
| Gate miss / escaped issue | Issue đã xác minh xuất hiện sau release mà gate liên quan không chặn | Cần root-cause để hiểu coverage gap |
| Scan flakiness | Tỷ lệ run lỗi do tool/infra không liên quan source | Nguyên nhân cần cải thiện reliability |
| Mean time to triage | Thời gian từ alert đến kết luận phù hợp | Cần quy ước cách tính với inconclusive |
| Exception expiry compliance | Ngoại lệ được xử lý trước/đúng hạn | Ngoại lệ hết hạn không tự coi đã sửa |
| Security regression rate | Issue từng FIXED_VERIFIED nhưng tái xuất hiện có bằng chứng | Phải có cohort và cửa sổ quan sát |
| Decision audit coverage | Quyết định có đủ policy, evidence, owner, scope | Cần kiểm tra tính toàn vẹn, không chỉ form đầy đủ |

### 14.2. Mẫu số phải phù hợp

Ví dụ trong tháng:

~~~text
Required CI checks expected: 200
Completed with sufficient evidence: 188
Failed/partial checks: 12
Of those 12:
  held for remediation: 8
  approved bounded exceptions: 2
  optional-only warnings incorrectly counted here: 0
  pending decision: 2

Security findings:
  30 new source alerts
  20 issue candidates after deduplication
  14 reviewed
  6 confirmed
  5 false positive
  3 inconclusive
  6 not reviewed
~~~

**Required scan completion rate** = 188 / 200 = **94%**. Tỷ lệ false positive **trong 14 issue đã review** = 5/14 ≈ **35,7%**. Chỉ số này không có nghĩa “35,7% các lần release bị chặn sai” vì đơn vị khác nhau: *issue* so với *gate decision*. Cần đo từng lớp riêng.

### 14.3. Ghi nhận chất lượng exception

Ngoài số lượng, nên xem:

- Ngoại lệ có đúng scope và approver không?
- Có thời hạn hết hiệu lực hợp lý không?
- Có backfill scan và triage khi công cụ hồi phục không?
- Có finding nào bị bỏ qua và sau đó gây vấn đề thực không?
- Những bước nào liên tục xin cùng ngoại lệ, cho thấy gate không phù hợp?
- Việc cho qua dev branch có vô tình trở thành cho qua release không?
- Có exception nào được sửa văn bản nhưng không cập nhật bộ đánh giá tự động không?

Nếu số lần fail-open tăng cùng tỷ lệ scanner outage và finding production tăng, cần điều tra tương quan; **không tự suy quan hệ nhân quả** chỉ từ hai đường biểu đồ.

### 14.4. Dashboard cho quyết định có ngữ cảnh

Một bảng tổng hợp có ích:

| Release | Asset tier | Required gate health | Security findings | Exception | Decision |
|---|---|---|---|---|---|
| r101 | R1 | SAST hoàn tất | Không finding vượt ngưỡng | Không | ALLOW |
| r102 | R2 | CodeQL lỗi build | Semgrep candidate | Không | HOLD |
| r103 | R2 | Đủ scan | False positive đã review | Scoped FP suppression | ALLOW |
| r104 | R3 | DAST auth blocked | Unknown private API coverage | Không | HOLD |
| r105 | R3 | CodeQL outage | Confirmed bug được hotfix, focused test đạt | Emergency approval bounded | CONDITIONAL |

Bảng chỉ minh họa mẫu dữ liệu, không phải các bản phát hành đã xảy ra. Một decision ghi CONDITIONAL phải mở được **ngoại lệ, expiry, approver và bằng chứng**, nếu không người xem dễ hiểu nhầm đó là PASS bình thường.

### 14.5. Cải thiện gate theo tín hiệu đo được

| Vấn đề tìm thấy | Cải tiến phù hợp |
|---|---|
| Rule SQL quá nhiều false positives | Bổ sung dataflow, sanitizer, fixture, review rule |
| CodeQL liên tục timeout | Tối ưu build/database, runner resources, cache tin cậy |
| ZAP báo scan sạch nhưng mất auth | Kiểm tra login/session indicator và coverage theo role |
| Ngoại lệ không hết hạn | Enforce expiry trong evaluator, audit và review |
| PR thường chặn vì nợ cũ | Baseline/dedup/correlation tốt hơn, backlog SLA riêng |
| Release bị blind spot sau đổi config | Kiểm tra effective deployment config và DAST smoke |
| Build xanh dù scanner lỗi | Tách execution/parse/policy, test với scanner failure fixture |
| Emergency bypass thành thói quen | Review service-level risk, sửa tooling reliability và approvals |

**Độ tin cậy của gate là một năng lực kỹ thuật có thể cải thiện**, không phải quyết định cấu hình một lần rồi giữ mãi.

## 15. Bài thực hành: chọn fail-open/fail-closed theo bằng chứng

### 15.1. Bối cảnh

Đội DevSecOps chịu trách nhiệm cho ba dịch vụ trong lab:

| Dịch vụ | Asset tier giả định | Môi trường | Tài sản/dữ liệu |
|---|---|---|---|
| demo-catalog | R1 | Dev và preview | Dữ liệu sản phẩm giả, không có production secret |
| reports-api | R2 | PR main và staging | Báo cáo nghiệp vụ test, phân quyền theo owner |
| payments-api | R3 | Release/production | Tài nguyên nghiệp vụ nhạy cảm, thao tác rủi ro cao |

Chính sách giả định:

~~~text
P1 — Không promote production nếu thiếu required controls
     hoặc có confirmed high-impact security violation.
P2 — Required scanner lỗi phải được ghi FAIL_SCAN, không coi là 0 alert.
P3 — Exploratory optional scan ở dev có thể ALLOW_WITH_WARNING,
     nhưng phải có owner và downstream requirement.
P4 — Ngoại lệ có thời hạn chỉ áp đúng gate/environment/artifact,
     cần approver, evidence và kiểm soát bù.
P5 — Thao tác DAST phá hoại không được chạy trên production.
P6 — Hotfix cấp bách có quy trình break-glass riêng, có audit,
     alternative assurance và post-release backfill.
~~~

Trong bài tập, các record sau **hoàn toàn giả định**. Không cần chạy công cụ hay gọi API thật.

### 15.2. Nhiệm vụ A — Phân loại tín hiệu

Đánh dấu một trong các nhóm **PASS_VALIDATED, FAIL_SCAN, INCONCLUSIVE, NEEDS_TRIAGE, FAIL_SECURITY, BLOCKED_SCOPE** cho những dữ liệu:

| Ca | Nguồn | Dữ liệu đầu vào |
|---|---|---|
| A1 | Semgrep | Run hoàn tất, đủ file/rule, không có finding vượt ngưỡng |
| A2 | CodeQL | Build database thất bại, file SARIF không được tạo |
| A3 | ZAP | Không vào được private API vì test token hết hạn |
| A4 | Semgrep | Pattern ghép chuỗi SQL, chưa biết input có do user kiểm soát không |
| A5 | Integration test | MEMBER_B đọc được báo cáo giả của MEMBER_A dù không có quyền chia sẻ |
| A6 | DAST | Scanner muốn gọi POST /admin/shutdown ở shared staging, ngoài scope |
| A7 | CodeQL | Không tìm thấy finding vì module bị exclude nhầm |
| A8 | Scanner wrapper | File SARIF hợp lệ về JSON nhưng run không hoàn tất |

Mỗi ca hãy nêu vì sao **số lượng alert** không đủ để kết luận trạng thái.

### 15.3. Nhiệm vụ B — Chọn cổng cho từng hành động

Dùng chính sách P1–P6:

1. Dev PR của demo-catalog: optional CodeQL timeout, Semgrep/light tests đạt.
2. Main PR của reports-api: CodeQL là required, bị lỗi build.
3. Staging của reports-api: DAST mất session, chỉ kiểm được 5/25 private route.
4. Production release payments-api: confirmed BOLA từ fixture và bản code hiện tại chưa sửa.
5. Production release payments-api: một rule INFO mới phát hiện code cũ chưa review, các required checks khác đạt.
6. PR main reports-api: finding Semgrep đã được xác minh false positive ở đúng đoạn code/commit, suppression hợp lệ.
7. Release reports-api: exception cho CodeQL có hiệu lực đến hôm qua.
8. Hotfix payments-api: CodeQL outage, nhưng đổi code rất nhỏ, targeted tests đạt và có owner phê duyệt emergency.

Với từng ca, chọn **ALLOW, ALLOW_WITH_WARNING, HOLD, DENY, BREAK_GLASS_CANDIDATE** và giải thích **hành động nào** bị chặn hoặc được cho qua. Không được dùng BREAK_GLASS_CANDIDATE như một quyết định tự cấp quyền deploy.

### 15.4. Nhiệm vụ C — Phân tích finding và scan health riêng

Cho manifest:

~~~json
{
  "environment": "main_pr",
  "assetTier": "R2",
  "revision": "EXAMPLE-COMMIT-51",
  "scans": {
    "semgrep": {
      "execution": "COMPLETED",
      "coverage": "COMPLETE",
      "candidateFindings": 4
    },
    "codeql": {
      "execution": "FAILED_BUILD",
      "coverage": "UNKNOWN",
      "candidateFindings": null
    }
  },
  "triage": {
    "confirmedHighImpact": 0,
    "needsReview": 4
  }
}
~~~

Hãy viết kết luận gồm **scan_health_decision**, **finding_triage_decision** và **release_decision**. Vì sao không được chuyển candidateFindings:null thành 0? Nếu CodeQL chỉ optional trên dev branch thì điều gì có thể thay đổi trong quyết định?

### 15.5. Nhiệm vụ D — Đánh giá rủi ro của một rule mới

Nhóm nâng rule pack Semgrep. Trước khi nâng có 10 findings, sau khi nâng có 120 findings. Phần lớn rule mới đánh dấu API ghi log, không có thay đổi code tương ứng.

Bạn hãy đề xuất:

- Phân biệt finding mới do **quy tắc** với lỗi mới do **code**.
- Sử dụng fixture/triage để kiểm soát false positives.
- Chính sách **observe/warn** có thời hạn cho rule đang hiệu chỉnh.
- Trường hợp nào cần chặn ngay dù rule mới chưa được bật thành required cho mọi PR?
- Cách đo số finding đã xác nhận và giữ scope/ruleset metadata.

Không chấp nhận câu trả lời “tắt luôn rule” hoặc “chặn tất cả PR vĩnh viễn”.

### 15.6. Nhiệm vụ E — Thiết kế một exception có hạn

Giả sử yêu cầu: reports-api được promote vào một **test ring không có dữ liệu thật** trong khi một phép kiểm tra DAST extended (optional trong test ring) bị timeout. Integration authorization checks và artifact integrity đạt. Hãy lập hồ sơ:

~~~text
exceptionId, service, environment, protectedAction, artifactRevision,
specificControl, reason, evidenceRefs, impactAssessment,
compensatingControls, approver, approvedAt, expiresAt,
followUpOwner, followUpAction, status
~~~

Chỉ ra những điều kiện khiến hồ sơ phải bị từ chối: không có approver, environment khác, artifact khác, expiry đã qua, thiếu controls bù hoặc đang cố bỏ qua một hard invariant.

### 15.7. Nhiệm vụ F — Trình bày emergency hotfix

Một lỗi xác thực ở production đã được xác minh và cần khắc phục khẩn. CodeQL không khả dụng do outage của hệ thống chạy scan. Đội có patch giới hạn, unit tests và authenticated regression test trong sandbox đạt, Semgrep hoạt động bình thường.

Viết quy trình **tám bước** từ đánh giá risk-of-delay, code review, approval, mitigation, rollout tới post-deploy backfill. Nêu ít nhất **ba lý do** khiến đội vẫn có thể từ chối break-glass (ví dụ patch không giải quyết đúng rủi ro, người duyệt không có quyền, thiếu rollback/containment phù hợp).

### 15.8. Nhiệm vụ G — Tính số liệu gate

Trong một kỳ:

| Chỉ số | Số lượng |
|---|---:|
| Required check executions kỳ vọng | 150 |
| Required checks hoàn tất đủ scope | 138 |
| Required checks lỗi/thiếu coverage | 12 |
| Trong 12 ca lỗi: có exception được duyệt | 3 |
| Trong 12 ca lỗi: bị hold | 7 |
| Trong 12 ca lỗi: chưa có quyết định | 2 |
| Source alerts | 40 |
| Canonical issue candidates sau dedup | 25 |
| Đã được triage | 16 |
| Confirmed | 8 |
| False positive | 5 |
| Inconclusive | 3 |
| Chưa triage | 9 |

Tính:

1. Required scan completion rate.
2. Tỷ lệ exception được duyệt trong **12 ca lỗi required**.
3. Tỷ lệ false positive trên **16 issue đã triage**.
4. Tỷ lệ confirmed trên **16 issue đã triage**.
5. Vì sao không thể báo “40 vulnerabilities” hoặc “92% ứng dụng an toàn”?

### 15.9. Nhiệm vụ H — Kiểm thử policy engine

Thiết kế ít nhất **sáu fixture** cho quality gate:

- Required scanner crash nhưng output rỗng có cấu trúc.
- Optional scanner timeout trên dev PR.
- Required DAST không đăng nhập được account test.
- Confirmed high-impact finding trên release.
- Exception hết hạn và exception không có approver.
- Mã PR tìm cách đổi policy để bypass required checks.

Với mỗi fixture, nêu input, expected policy decision, reason code và cách kiểm tra UI/branch protection thật sự chặn hoặc cảnh báo đúng.

### 15.10. Nhiệm vụ I — Ranh giới CI và quyền

Một contributor bên ngoài tạo PR sửa cả source Java và workflow CI. Nhóm muốn dùng runner có deploy token để chạy CodeQL build và upload báo cáo.

Hãy phân tích:

1. Mã PR có thể được thực thi bởi bước nào (build script, plugin, dependency)?
2. Vì sao quyền deploy và secrets không nên có trong cùng job phân tích code PR chưa tin cậy?
3. Cần bảo vệ ruleset/policy ở nguồn nào?
4. Nếu cần job trusted publisher, job đó **được làm gì và tuyệt đối không làm gì**?
5. Nếu scan không upload được do thiếu permission của fork event, có nên tự cho pass security gate không?

### 15.11. Nhiệm vụ J — Quyết định trên một bản deploy có hai loại lỗi

Một build staging b100 có một finding SAST high-severity chưa xác minh và DAST đã xác nhận việc MEMBER_B truy cập được đối tượng của MEMBER_A. Release manager muốn promote b100 tới production vì unit tests đều xanh.

Lập bản ghi quyết định:

~~~yaml
# Chỉ là khung bài tập, người học điền vào.
artifact: b100
environment: production_release
decision: "<ALLOW/HOLD/DENY>"
scan_health: "<...>"
confirmed_security_issues: ["<...>"]
unconfirmed_candidates: ["<...>"]
required_evidence_gaps: ["<...>"]
approver_needed: "<...>"
next_actions: ["<...>"]
~~~

Giải thích tại sao unit tests pass và một SAST finding chưa chắc chắn **không phủ định** finding DAST về quyền object đã xác nhận. Đề xuất các bước sửa và kiểm tra bằng dữ liệu giả trước khi release.

### 15.12. Gợi ý đáp án

**A — Tín hiệu:**

- A1: PASS_VALIDATED cho Semgrep trong phạm vi đã quét.
- A2: FAIL_SCAN; chưa biết số finding.
- A3: INCONCLUSIVE/BLOCKED_AUTH; private coverage thiếu.
- A4: NEEDS_TRIAGE; pattern không tự chứng minh taint thực.
- A5: FAIL_SECURITY nếu ca test được xác minh đúng owner/role/fixture và vượt policy.
- A6: BLOCKED_SCOPE; không gọi endpoint phá hoại để làm đủ coverage.
- A7: FAIL_SCAN hoặc FAIL_COVERAGE; finding vắng mặt không có nghĩa fix.
- A8: FAIL_SCAN/INCOMPLETE; JSON hợp lệ chưa chứng minh scan hoàn tất.

**B — Quyết định:**

1. ALLOW_WITH_WARNING cho **merge dev**, nếu tool thật sự optional và có downstream requirement.
2. HOLD ở **merge main** do required CodeQL thiếu.
3. HOLD trước **release** khi kiểm thử auth là required; staging exploration có thể ghi INCONCLUSIVE và cho dùng staging tiếp nếu policy cho phép.
4. DENY production promotion vì confirmed BOLA.
5. NEEDS_TRIAGE/HOLD trước production nếu plausible impact liên quan và yêu cầu review; không tự DENY chỉ từ rule INFO.
6. ALLOW khi suppression false positive có đúng scope và đủ required gates khác.
7. HOLD vì ngoại lệ đã hết hạn; phải xin phê duyệt mới hoặc chạy lại gate.
8. BREAK_GLASS_CANDIDATE; chỉ CONDITIONAL nếu có phê duyệt, kiểm soát bù và quy trình backfill. Không tự cấp phép vì patch nhỏ.

**C — Ba lớp:** CodeQL required bị lỗi → scan_health_decision=FAIL_SCAN; bốn Semgrep candidates → finding_triage_decision=NEEDS_REVIEW; merge main → release_decision=HOLD. Null nghĩa là dữ liệu chưa được đo. Nếu CodeQL optional trên dev branch, có thể ALLOW_WITH_WARNING nhưng không ghi CodeQL PASS và phải giữ nghĩa vụ downstream.

**D — Rule mới:** Lưu r4/r5, so cùng revision/scope và ghi first-observed-by-rule; dùng fixtures, triage theo mẫu, kiểm soát hạn quan sát. Findings có evidence rõ và impact cao vẫn có thể cần hold. Không loại bỏ mọi rule hoặc cho đi mọi issue vì phần lớn false positive.

**E — Ngoại lệ:** Hồ sơ phải khớp một gate, service, artifact, môi trường test ring, approval, expiry và controls bù; nếu thiếu một điều kiện bắt buộc thì PENDING/REJECTED. Ngoại lệ không được áp sang production chỉ vì cả hai môi trường dùng cùng source code.

**F — Emergency:** Đánh giá risk-of-delay, giới hạn thay đổi, review độc lập, targeted tests và scans còn hoạt động, approval theo thẩm quyền, plan rollout/containment, quan sát và rollback criteria, backfill CodeQL/triage và đóng ngoại lệ. Từ chối khi patch không đúng, không có thẩm quyền hoặc không có bảo đảm phù hợp để bảo vệ dữ liệu.

**G — Tính toán:** Required completion = **138/150 = 92%**; approved exceptions trong các required failures = **3/12 = 25%**; false positive trong tập đã triage = **5/16 = 31,25%**; confirmed trong tập đã triage = **8/16 = 50%**. 40 là số **source alerts**, gồm duplicates và kết quả chưa xác minh; 92% chỉ đo scan health, không phải tỷ lệ ứng dụng an toàn.

**H — Test:** Scanner required crash, SARIF rỗng và required auth failure phải HOLD/FAIL_SCAN/BLOCKED; optional dev timeout là WARN; confirmed release violation là DENY; exception hết hạn/thiếu approver phải bị từ chối; thay policy từ PR cần trusted review. Mỗi test cần so cả **decision record** lẫn **khả năng nền tảng ngăn/cho hành động**.

**I — CI trust:** Build có thể thực thi code do PR kiểm soát. Chạy quét ở runner quyền tối thiểu, không cấp deploy secrets, bảo vệ policy nguồn tin cậy. Trusted publisher chỉ kiểm tra và xuất kết quả đã xác minh, không thực thi script từ PR. Thiếu quyền upload phải báo BLOCKED_PUBLISH hoặc có cơ chế thay thế, không tự tạo PASS_SECURITY.

**J — BOLA:** DENY/HOLD production promotion do **confirmed object-level authorization violation** trên đúng build/fixture. SAST candidate được triage riêng. Unit tests pass chỉ chứng minh những assertions đã được thực hiện. Cần sửa owner/tenant guard, test dương/âm đúng account, scan lại và xác minh bản deploy trước khi quyết định release.

### 15.13. Tiêu chí hoàn thành bài thực hành

- Định nghĩa rõ hành động đang được bảo vệ khi nói fail-open/fail-closed.
- Phân biệt được scanner failure, thiếu scope, candidate và confirmed violation.
- Chọn chế độ theo asset/environment/change risk và giải thích trade-off.
- Không suy 0 alerts hoặc file JSON hợp lệ là chứng cứ security PASS.
- Không dùng ngoại lệ chung chung, hết hạn hoặc chưa phê duyệt.
- Nêu cách bảo vệ runner khỏi PR không tin cậy.
- Có kế hoạch authz fixture/DAST an toàn, không ép quét phá hoại.
- Tính đúng chỉ số scan health và FP với mẫu số thích hợp.
- Thiết kế ít nhất một negative test chứng minh gate thực sự chặn khi cần.

## 16. Checklist lựa chọn và vận hành quality gate

### Định nghĩa chính sách

- [ ] Đã xác định **hành động nào** được gate bảo vệ: merge, promote, deploy hay thao tác khác.
- [ ] Mỗi control có ID, owner, mục đích và yêu cầu PASS rõ ràng.
- [ ] Required và optional checks được định nghĩa **theo environment, asset và change risk**.
- [ ] Có phân biệt scanner outage, incomplete coverage, unconfirmed finding và confirmed violation.
- [ ] Tổ chức đã thống nhất ngưỡng triage/priority thay vì tự dùng severity của tool.
- [ ] Không tự chuyển UNKNOWN/NOT_RUN thành zero finding hoặc PASS.
- [ ] Có quy tắc cho môi trường không xác định và policy version không hợp lệ.
- [ ] Thứ tự ưu tiên khi nhiều policy rules xung đột được kiểm thử.
- [ ] Có ranh giới riêng giữa **CI quality gate** và **runtime enforcement point**.
- [ ] Không dùng fail-open ở CI làm lý do vô hiệu hóa authorization runtime.

### Mức độ rủi ro và môi trường

- [ ] Đã phân loại dữ liệu giả, dữ liệu nghiệp vụ, PII/secret và tài sản trọng yếu.
- [ ] Đã đánh giá exposure của endpoint, principal, asset và vùng triển khai.
- [ ] Risk-of-change được xem xét riêng với risk-of-service.
- [ ] Những control bắt buộc trước production được ghi rõ.
- [ ] Hành động dev fail-open không tự được áp dụng cho staging/production.
- [ ] Có phương án cho hotfix, rollback hoặc feature isolation được phê duyệt.
- [ ] Có bằng chứng rằng kiểm soát bù phù hợp với rủi ro, không chỉ tồn tại trên giấy.
- [ ] Không lấy canary/rollback làm bằng chứng loại bỏ rủi ro lộ dữ liệu không thể thu hồi.

### Scan health và evidence

- [ ] Semgrep, CodeQL và các scanner liên quan có version/ruleset được kiểm chứng.
- [ ] Scanner exit status được giữ và phân loại, không bị câu lệnh bỏ qua lỗi làm mất.
- [ ] Đã đối chiếu build, module, file, ngôn ngữ và rule scope với kỳ vọng.
- [ ] SARIF/native report được parse/validate và map đúng commit/artifact.
- [ ] Scan kết thúc đúng điều kiện, không phải chỉ xuất file có nội dung.
- [ ] Result rỗng được phân biệt với scanner lỗi hoặc không đủ phạm vi.
- [ ] Finding mới do rule update được tách khỏi lỗi thật do thay đổi mã.
- [ ] Có rule/test fixture để kiểm tra detector và policy engine thực sự hoạt động.
- [ ] Thời điểm và nguồn của raw report được lưu đủ truy vết.
- [ ] Dữ liệu nhạy cảm trong log, token, code snippet hoặc HTTP body đã được che.

### DAST và các phép kiểm thử runtime

- [ ] Host, revision, role, object và môi trường kiểm thử được xác nhận.
- [ ] Có positive control chứng minh account test vào được phần chức năng đúng scope.
- [ ] Nếu mất phiên, 302 login hoặc 401 hàng loạt, không báo DAST PASS.
- [ ] Coverage theo route/method/role có mẫu số rõ ràng.
- [ ] Các ca 429, timeout và 5xx được đánh giá với giới hạn retry/rate phù hợp.
- [ ] Không chủ động test action phá hoại trên production hoặc ngoài phạm vi được cấp.
- [ ] Phép thử quyền hoặc thao tác ghi dùng fixture riêng, rollback và chủ hệ thống cho phép.
- [ ] DAST không thể chạy phải có trạng thái BLOCKED/INCONCLUSIVE rõ, không bị xóa khỏi report.

### Ngoại lệ và emergency path

- [ ] Ngoại lệ chỉ áp đúng control/finding, bước, artifact và môi trường.
- [ ] Có lý do rủi ro, người phê duyệt có thẩm quyền và thời hạn.
- [ ] Có kiểm soát bù được xác minh và hành động follow-up.
- [ ] Ngoại lệ không tự gia hạn và không bỏ qua một hard invariant ngoài quyền phê duyệt.
- [ ] Cảnh báo false positive có chứng cứ đúng với giả thuyết phát hiện.
- [ ] Emergency path có người sở hữu, alternative assurance và audit trail.
- [ ] Có phương án rollout/rollback phù hợp, không giả định luôn rollback được.
- [ ] Required scan bị bỏ qua theo emergency được backfill, triage và đóng ngoại lệ.
- [ ] Tỷ lệ và thời gian fail-open/exception được giám sát để tránh biến thành thông lệ.

### Tính toàn vẹn CI và vận hành

- [ ] PR không tin cậy chạy trong runner quyền tối thiểu, không có deploy secrets.
- [ ] Source code, build script và scanner rules từ PR được coi là input chưa tin cậy.
- [ ] Policy/ruleset bắt buộc có nguồn tin cậy và quy trình review thay đổi.
- [ ] Trusted publisher không thực thi script/artifact từ PR.
- [ ] Branch protection hoặc release controller thực sự thực thi trạng thái HOLD/DENY.
- [ ] Có test cho scanner crash, malformed report, missing scope và expired exception.
- [ ] Có cảnh báo khi một required check bị skip hoặc policy không được nạp.
- [ ] Decision record lưu policy version, artifact SHA, lý do, owner và evidence refs.
- [ ] Dashboard đo đúng đơn vị source alert, issue, run, exception và quyết định gate.
- [ ] Có review định kỳ chất lượng rule, độ ổn định scanner và chi phí chậm phát hành.

## 17. Bảng ghi nhớ khi ra quyết định nhanh

| Câu hỏi đầu tiên | Nếu câu trả lời là “không” | Hướng xử lý |
|---|---|---|
| Có biết chính xác action và environment không? | Không thể chọn gate đúng | HOLD/REQUEST_CONTEXT trước release |
| Có policy được phê duyệt và còn hiệu lực không? | Không thể xác định required controls | HOLD hoặc xin owner xử lý policy |
| Scanner bắt buộc có đủ evidence không? | Không biết lỗ hổng có tồn tại hay không | FAIL_SCAN, sửa/retry hoặc exception đúng thẩm quyền |
| Một finding có được xác minh không? | Không thể gắn confirmed severity tùy tiện | NEEDS_TRIAGE, xem impact/exposure |
| Nếu finding đã confirmed, nó có vượt ngưỡng không? | Có thể theo backlog/ngoại lệ phù hợp | Áp risk policy và owner/SLA |
| Ngoại lệ có đúng scope, approver, expiry không? | Không được bypass gate | HOLD/REAPPROVAL |
| Nếu fail-open ở bước này, downstream gate còn bảo vệ không? | Gap có thể đi thẳng production | Không fail-open vô điều kiện |
| Hành động được chọn có kiểm toán và kiểm thử không? | Gate khó tin cậy về mặt vận hành | Bổ sung reason code, test và audit |

**Nguyên tắc ngắn gọn:** Nếu không có tín hiệu đạt yêu cầu, **không ghi PASS**. Nếu việc cho tiếp tục là chấp nhận được theo rủi ro và chính sách, hãy ghi **ALLOW_WITH_WARNING hoặc EXCEPTION** cùng bằng chứng. Nếu tác động tiềm năng lớn, kiểm soát là bắt buộc hoặc rủi ro đã được xác minh, hãy **HOLD/DENY** cho đúng hành động được bảo vệ.

## Tổng kết

**Lựa chọn fail-open hoặc fail-closed theo môi trường và rủi ro** không phải một công tắc đơn giản. **Fail-closed trong CI/CD** bảo vệ một bước như merge hoặc promote khi thiếu điều kiện cần thiết; **fail-open có quản lý** chỉ cho phép một bước tiếp tục dù còn khoảng trống bằng chứng, theo phạm vi, trách nhiệm và hậu kiểm rõ ràng. Hai khái niệm này **không được nhầm với việc mở hay đóng kiểm soát xác thực/phân quyền của ứng dụng đang chạy**.

Trong **DEVSECOPS_SAST_DAST**, cảnh báo từ **Semgrep và CodeQL** giúp phát hiện điểm nghi vấn trong mã, còn **OWASP ZAP** và integration tests bổ sung thông tin runtime khi môi trường cho phép. Một kết quả 0 alerts, một file SARIF rỗng hoặc một DAST run mất xác thực **không thể thay thế bằng chứng kiểm tra đã đạt**. Đồng thời, một pattern SAST chưa được xác minh **không tự là một lỗ hổng nghiêm trọng cần dừng mọi hoạt động**. Phải phân biệt scan health, mức độ tin cậy, ảnh hưởng và trạng thái triage trước khi áp gate.

Chính sách hiệu quả xác định **required controls theo asset, change, environment và hành động**, có đường retry/fallback phù hợp, ngoại lệ có hạn, cơ chế emergency được kiểm toán và phép thử âm xác minh gate thật sự hoạt động. Mục tiêu không phải làm mọi pipeline luôn xanh hay luôn đỏ, mà là giúp đội phát triển **giữ tốc độ khi rủi ro cho phép và giữ lại quyết định nguy hiểm khi bằng chứng chưa đủ**, với mọi lựa chọn đều giải thích được, đo được và cải thiện được.
