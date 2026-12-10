# Bàn giao bộ test có mô hình, truy vết, ưu tiên và kết quả mong đợi

Một bộ test chỉ thực sự hữu ích khi người tiếp nhận có thể hiểu nó kiểm tra điều gì, vì sao cần kiểm tra, chạy như thế nào và dựa vào đâu để kết luận PASS hoặc FAIL. Danh sách test case rời rạc có thể chứa nhiều bước nhưng vẫn thiếu mô hình hành vi, thiếu liên kết đến yêu cầu, không cho biết rủi ro nào được ưu tiên và không mô tả kết quả mong đợi đủ rõ. Khi người khác nhận bàn giao, họ phải tự suy đoán ngữ cảnh hoặc hỏi lại người viết.

**Bàn giao bộ test (test design handoff)** là việc đóng gói các quyết định và artifact cần thiết để một người hoặc nhóm khác có thể review, thực thi, phân tích kết quả và duy trì bộ test. Bộ bàn giao cần kết nối yêu cầu với mô hình, kỹ thuật thiết kế, test case, mức ưu tiên, oracle, dữ liệu, môi trường và bằng chứng. Mỗi thành phần phải có phạm vi và trạng thái rõ ràng.

Bài học này tổng hợp quy trình thiết kế test từ yêu cầu đến bàn giao. Ví dụ xuyên suốt là chức năng ghi danh khóa học của một nền tảng học tập. Ta sẽ làm rõ yêu cầu và giả định, mô hình hóa quy tắc và trạng thái, chọn lớp dữ liệu và giá trị biên, lập bảng quyết định, đánh giá rủi ro, viết test case có expected result, xây dựng ma trận truy vết và chuẩn bị gói bàn giao. Các con số, ID và chính sách trong ví dụ chỉ minh họa cách làm; dự án thực tế phải xác nhận chúng với chủ sở hữu nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định phạm vi và điều kiện đầu vào của một gói test design.
- Chuyển yêu cầu và tiêu chí chấp nhận thành mô hình có thể kiểm tra.
- Kết hợp equivalence partitioning, boundary value analysis, decision table và state transition.
- Chọn tổ hợp tham số theo rủi ro thay vì liệt kê máy móc mọi trường hợp.
- Viết test case có ID, mục tiêu, tiền điều kiện, dữ liệu, bước và expected result.
- Xác định oracle cho kết quả, trạng thái cuối và tác dụng phụ.
- Đánh giá mức ưu tiên test dựa trên rủi ro và mục tiêu phát hành.
- Phân biệt mức ưu tiên test với severity của defect.
- Truy vết hai chiều từ yêu cầu và rủi ro đến test và bằng chứng.
- Chuẩn bị dữ liệu, môi trường, dependency và hướng dẫn thực thi.
- Ghi rõ giới hạn, giả định, khoảng trống và rủi ro còn lại.
- Bàn giao bộ test để nhóm khác có thể review và tiếp tục công việc.

## 1. Bộ test cần bàn giao những gì?

Một gói test design tốt giúp người nhận trả lời nhanh các câu hỏi:

- Phạm vi nào đang được kiểm tra?
- Yêu cầu và quy tắc nào là nguồn chính thức?
- Hành vi được mô hình hóa ra sao?
- Rủi ro nào quan trọng nhất?
- Những tình huống nào cần chạy?
- Mỗi test cần dữ liệu và trạng thái ban đầu nào?
- Kết quả nào được xem là đúng?
- Test nào cần chạy trước và vì sao?
- Test đã được chạy chưa, kết quả và bằng chứng ở đâu?
- Điều gì chưa được kiểm tra hoặc còn phụ thuộc quyết định?

### 1.1. Thành phần tối thiểu của gói bàn giao

| Artifact | Nội dung | Mục đích |
|---|---|---|
| Scope and context | Phạm vi, phiên bản, ngoài phạm vi, giả định | Xác định ranh giới |
| Requirement baseline | Yêu cầu, business rule, acceptance criteria | Nguồn để thiết kế test |
| Behavior model | State model, decision table, flow hoặc invariant | Diễn tả hành vi |
| Test design techniques | Lớp tương đương, biên, tổ hợp và rủi ro | Giải thích cách chọn case |
| Risk register | Rủi ro, tác động, khả năng và biện pháp | Xác định ưu tiên |
| Test case catalog | ID, mục tiêu, dữ liệu, bước, expected result | Hướng dẫn thực thi |
| Traceability matrix | Liên kết requirement, risk, model và test | Kiểm tra độ bao phủ |
| Execution guidance | Môi trường, fixture, dependency, cleanup | Tái lập kết quả |
| Evidence and status | Kết quả chạy, log, report, defect | Hỗ trợ quyết định |
| Open items | Câu hỏi, blocker, gap và owner | Quản lý phần chưa hoàn tất |

Không phải dự án nào cũng cần mười file riêng. Các thành phần có thể nằm trong một tài liệu hoặc công cụ quản lý, nhưng thông tin và liên kết phải tìm được.

### 1.2. Phân biệt thiết kế, thực thi và kết quả

- **Test design:** xác định điều kiện, dữ liệu, hành động và expected result.
- **Test implementation:** tạo automation hoặc chuẩn bị quy trình chạy.
- **Test execution:** thực hiện test trong môi trường cụ thể.
- **Test result:** ghi nhận PASS, FAIL, BLOCKED hoặc NOT RUN cùng bằng chứng.

Một test case được viết đầy đủ không có nghĩa test đã chạy. Không ghi trạng thái PASS trước khi có kết quả thực thi.

### 1.3. Người nhận bàn giao

Người nhận có thể là tester khác, automation engineer, developer, QA lead, product owner hoặc nhóm vận hành. Gói bàn giao cần đủ ngữ cảnh để người nhận không phải dựa vào trí nhớ của tác giả.

## 2. Tình huống tích hợp: ghi danh khóa học

Ta dùng một tình huống minh họa để kết nối các kỹ thuật thiết kế test.

### 2.1. Mô tả nghiệp vụ ban đầu

“Người học đủ điều kiện có thể ghi danh khóa học khi đăng ký đang mở và còn chỗ. Hệ thống phải ngăn ghi danh trùng và không được vượt sức chứa. Nếu khóa học có phí, chỉ xác nhận ghi danh sau khi thanh toán thành công.”

Đây là mô tả hữu ích để bắt đầu nhưng chưa đủ để tạo test. Cần làm rõ thuật ngữ, điều kiện, trạng thái và tác dụng phụ.

### 2.2. Các câu hỏi cần xác nhận

- Tài khoản nào được xem là đủ điều kiện?
- Vai trò nào có quyền ghi danh?
- Đăng ký mở được xác định theo thời gian hay cờ trạng thái?
- Reservation đang chờ có chiếm chỗ không?
- Chỗ được giữ trước hay sau khi thanh toán?
- Nếu thanh toán timeout, hệ thống giữ chỗ bao lâu?
- Request lặp có dùng idempotency key không?
- Nếu hai người cùng tranh chỗ cuối, kết quả nào được phép?
- Khi khóa học đóng trong lúc request đang xử lý, quy tắc nào chi phối?
- Event xác nhận được phát ở thời điểm nào?

### 2.3. Quy tắc minh họa được dùng trong bài

Để có một ví dụ nhất quán, giả sử chủ sở hữu đã xác nhận các quy tắc sau:

| Rule ID | Quy tắc |
|---|---|
| ENR-R01 | Chỉ tài khoản đang hoạt động có vai trò learner được ghi danh |
| ENR-R02 | Khóa học phải ở trạng thái OPEN và trong thời gian đăng ký |
| ENR-R03 | Enrollment đang hoạt động và reservation còn hiệu lực cùng chiếm sức chứa |
| ENR-R04 | Không được vượt sức chứa của khóa học |
| ENR-R05 | Một learner chỉ có một enrollment hoạt động cho cùng khóa học |
| ENR-R06 | Request lặp với cùng idempotency key không tạo tác dụng phụ trùng |
| ENR-R07 | Khóa học có phí chỉ được xác nhận sau khi payment được capture thành công |
| ENR-R08 | Payment timeout giữ reservation trong thời hạn đã cấu hình, sau đó giải phóng nếu chưa xác nhận |
| ENR-R09 | Event EnrollmentConfirmed chỉ phát sau khi enrollment được commit |

Các quy tắc này là giả định của ví dụ. Trong dự án thật, phải thay bằng rule đã được phê duyệt và ghi nguồn, version cùng owner.

### 2.4. Phạm vi

Trong phạm vi ví dụ:

- Kiểm tra điều kiện tài khoản và vai trò.
- Trạng thái khóa học và thời gian đăng ký.
- Sức chứa, reservation và ghi danh trùng.
- Idempotency.
- Kết quả thanh toán.
- Event xác nhận.
- Một số tương tác đồng thời và lỗi dependency.

Ngoài phạm vi ví dụ:

- Thiết kế giao diện và khả năng tiếp cận.
- Đối soát kế toán đầy đủ.
- Penetration testing toàn hệ thống.
- Kiểm thử tải production ở quy mô lớn.

Ngoài phạm vi không có nghĩa là không quan trọng. Các mục đó cần được theo dõi trong kế hoạch kiểm thử tổng thể nếu thuộc release.

## 3. Chốt baseline và tiêu chí chấp nhận

Trước khi mô hình hóa, tạo một baseline có thể truy vết.

### 3.1. Acceptance criteria

| AC ID | Điều kiện | Kết quả mong đợi |
|---|---|---|
| ENR-AC01 | Learner active và khóa học OPEN | Có thể tiếp tục kiểm tra điều kiện ghi danh |
| ENR-AC02 | Tài khoản inactive hoặc role không phải learner | Bị từ chối, không tạo reservation |
| ENR-AC03 | Đăng ký đóng hoặc ngoài thời gian cho phép | Bị từ chối |
| ENR-AC04 | Enrollment và reservation đã chiếm hết chỗ | Request mới bị từ chối |
| ENR-AC05 | Learner đã có enrollment hoạt động | Không tạo enrollment hoạt động thứ hai |
| ENR-AC06 | Cùng idempotency key được gửi lặp | Trả kết quả tương đương, không tạo tác dụng phụ trùng |
| ENR-AC07 | Payment được capture thành công | Enrollment được xác nhận |
| ENR-AC08 | Payment timeout và reservation hết hạn | Reservation được giải phóng theo chính sách |
| ENR-AC09 | Enrollment đã commit | Event xác nhận được phát theo hợp đồng |
| ENR-AC10 | Hai request tranh chỗ cuối | Không vượt sức chứa; số xác nhận phù hợp với tài nguyên còn lại |

### 3.2. Acceptance criteria phải quan sát được

“Không tạo tác dụng phụ trùng” cần cụ thể hóa:

- Số enrollment hoạt động.
- Số reservation.
- Số payment record hoặc giao dịch capture.
- Số event logic được phát.
- Idempotency key và kết quả được lưu.

Nếu chỉ kiểm tra HTTP 200 hoặc 409, test có thể bỏ qua dữ liệu sai ở phía sau.

### 3.3. Ghi rõ điều chưa được quyết định

Nếu chính sách chưa xác định thời hạn reservation, không tự chọn một giá trị trong test case rồi coi đó là yêu cầu. Ghi một open question, owner và thời hạn quyết định. Test phụ thuộc vào quyết định đó có trạng thái blocked ở thiết kế hoặc chờ clarification.

## 4. Mô hình hóa hành vi

Mô hình giúp nhìn ra các trạng thái, điều kiện và chuyển đổi mà danh sách test đơn lẻ dễ bỏ sót.

### 4.1. Mô hình trạng thái enrollment

<text color="secondary" size="sm">Mô hình khái niệm; trạng thái và chuyển đổi cần đối chiếu với hợp đồng thực tế.</text>

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Rejected: điều kiện không hợp lệ
    Requested --> Reserved: còn chỗ và giữ chỗ thành công
    Reserved --> PaymentPending: cần thanh toán
    Reserved --> Confirmed: khóa học miễn phí
    PaymentPending --> Confirmed: payment captured
    PaymentPending --> Reserved: payment timeout, còn trong thời hạn
    PaymentPending --> Expired: reservation hết hạn
    Reserved --> Expired: hết thời hạn giữ chỗ
    Confirmed --> Cancelled: hủy theo chính sách
    Rejected --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Confirmed --> [*]
~~~

### 4.2. Các bất biến

Một số invariant quan trọng:

\[
activeEnrollments + activeReservations \le capacity
\]

\[
count(activeEnrollment(learner, course)) \le 1
\]

Với một idempotency key trong phạm vi được định nghĩa:

- Không tạo nhiều enrollment hoặc payment capture do retry.
- Request lặp trả lại kết quả phù hợp với request đầu.
- Không phát thêm tác dụng phụ nghiệp vụ ngoài hợp đồng.

Invariant là oracle mạnh vì kiểm tra điều kiện phải đúng bất kể thứ tự xử lý hợp lệ.

### 4.3. Decision table

| Điều kiện | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Tài khoản active | Y | N | Y | Y | Y |
| Role là learner | Y | Y | N | Y | Y |
| Đăng ký mở | Y | Y | Y | N | Y |
| Còn chỗ sau khi tính reservation | Y | Y | Y | Y | N |
| Kết quả | Cho tiếp tục | Từ chối | Từ chối | Từ chối | Từ chối |

Decision table trên chỉ thể hiện điều kiện trước khi xử lý payment. Những quy tắc về duplicate, payment và trạng thái sau request cần mô hình riêng.

### 4.4. Phân lớp tương đương

| Thuộc tính | Lớp hợp lệ | Lớp không hợp lệ / đặc biệt |
|---|---|---|
| Tài khoản | Active | Inactive, suspended, missing |
| Vai trò | learner | instructor, admin, unknown |
| Course status | OPEN | CLOSED, DRAFT, ARCHIVED, unknown |
| Remaining capacity | Số nguyên dương | 0, số âm, null hoặc sai kiểu nếu API nhận được |
| Idempotency key | Chuỗi hợp lệ, duy nhất trong phạm vi | Rỗng, quá dài, trùng với payload khác |
| Payment result | CAPTURED | DECLINED, PENDING, TIMEOUT, UNKNOWN |

### 4.5. Giá trị biên

Với sức chứa 30:

| Case | Enrollment hoạt động | Reservation còn hiệu lực | Tổng chiếm chỗ | Mục tiêu |
|---|---:|---:|---:|---|
| B1 | 28 | 1 | 29 | Còn một chỗ |
| B2 | 29 | 1 | 30 | Đúng sức chứa |
| B3 | 30 | 0 | 30 | Đã đầy |
| B4 | 30 | 1 | 31 | Trạng thái dữ liệu vi phạm invariant |

B4 có thể không tạo được qua API hợp lệ. Nó vẫn có thể hữu ích cho kiểm tra dữ liệu lỗi, migration hoặc cơ chế tự phục hồi nếu phạm vi yêu cầu xử lý trạng thái bất thường.

### 4.6. Mô hình thời gian

Với reservation có thời hạn T:

- Trước T: reservation còn hiệu lực.
- Đúng thời điểm T: cần xác định quy ước so sánh.
- Sau T: reservation hết hạn.

Không dùng sleep cố định để kiểm tra thời gian. Inject clock hoặc dùng test clock có thể điều khiển để kiểm tra trước, tại và sau biên một cách tái lập.

## 5. Chọn kỹ thuật và giải thích vì sao

Mỗi kỹ thuật giải quyết một loại câu hỏi. Không cần ép mọi kỹ thuật vào mọi yêu cầu.

| Kỹ thuật | Dùng khi | Ví dụ |
|---|---|---|
| Equivalence partitioning | Nhiều giá trị có cùng quy tắc | Tài khoản active và inactive |
| Boundary value analysis | Hành vi thay đổi tại giới hạn | Chỗ còn 1, 0 hoặc reservation hết hạn |
| Decision table | Nhiều điều kiện kết hợp | Role, course status, capacity |
| State transition | Kết quả phụ thuộc trạng thái trước và sự kiện | Reserved sang Confirmed hoặc Expired |
| Pairwise / combination | Có nhiều tham số và tương tác | Role × course status × payment |
| Risk-based testing | Không thể kiểm tra mọi tổ hợp | Ưu tiên double enrollment và payment duplication |
| Concurrency testing | Nhiều thao tác có thể tranh cùng tài nguyên | Hai learner tranh chỗ cuối |
| Contract testing | Nhiều dịch vụ trao đổi qua API/event | EnrollmentConfirmed event |

### 5.1. Không nhầm kỹ thuật với số lượng test

Một test có thể đồng thời kiểm tra boundary và state transition. Ghi các kỹ thuật áp dụng để giải thích mục tiêu, nhưng không đếm trùng test khi báo tổng số case.

### 5.2. Giữ lại test có giá trị riêng

Nếu hai test có cùng đầu vào, cùng trạng thái và cùng expected result, hãy xem chúng có thực sự kiểm tra hai rủi ro khác nhau không. Nếu không, có thể gộp hoặc bỏ một test trùng lặp. Không gộp khi tác dụng phụ, môi trường hoặc ranh giới khác nhau.

## 6. Đánh giá rủi ro và xác định ưu tiên

Ưu tiên giúp nhóm quyết định test nào cần chạy trước và cần bằng chứng mạnh hơn. Nó không thay thế việc xác định phạm vi.

### 6.1. Risk register

| Risk ID | Kịch bản | Tác động | Khả năng | Mức ưu tiên minh họa |
|---|---|---|---|---|
| R-01 | Ghi danh vượt sức chứa | Cao | Trung bình | P1 |
| R-02 | Một learner có enrollment trùng | Cao | Trung bình | P1 |
| R-03 | Payment retry gây capture trùng | Rất cao | Trung bình | P1 |
| R-04 | Người không đủ quyền ghi danh | Cao | Thấp/trung bình | P1 |
| R-05 | Reservation hết hạn không được giải phóng | Trung bình/cao | Trung bình | P2 |
| R-06 | Event xác nhận phát trước commit | Cao | Thấp/trung bình | P1 |
| R-07 | Thông báo chậm sau xác nhận | Trung bình | Trung bình | P2 |

Các mức trên chỉ là ví dụ. Dự án cần dùng thang risk đã thống nhất và có owner xác nhận.

### 6.2. Chấm điểm có căn cứ

Có thể đánh giá theo:

- Impact: hậu quả đối với dữ liệu, tiền, quyền, vận hành và người dùng.
- Likelihood: khả năng xảy ra trong điều kiện sử dụng dự kiến.
- Detectability: khả năng phát hiện trước khi hậu quả lan rộng.
- Exposure: số người dùng, tenant hoặc giao dịch có thể bị ảnh hưởng.

Không nên cộng điểm máy móc nếu tổ chức chưa định nghĩa thang đo. Một rủi ro bảo mật có thể cần ưu tiên cao ngay cả khi khả năng xảy ra được đánh giá thấp.

### 6.3. Priority của test

Ví dụ:

- P0: cần chạy ngay để xác minh điều kiện phát hành quan trọng hoặc rủi ro nghiêm trọng.
- P1: ưu tiên cao trong chu kỳ kiểm thử hiện tại.
- P2: cần kiểm tra trong phạm vi release, sau các luồng rủi ro cao hơn.
- P3: kiểm tra bổ sung hoặc cải thiện khi có thời gian phù hợp.

Thang P0-P3 cần được thống nhất với nhóm. Không mặc định P0/P1 có cùng ý nghĩa ở mọi tổ chức.

### 6.4. Priority khác severity

- **Test priority** cho biết mức ưu tiên thực hiện test.
- **Defect severity** cho biết mức độ nghiêm trọng của lỗi đã phát hiện.

Một test ưu tiên cao có thể PASS. Một test ưu tiên thấp có thể phát hiện defect severity cao. Không suy ra severity từ priority của test.

### 6.5. Xác định thứ tự chạy

Một thứ tự thực tế:

1. Smoke test xác nhận môi trường và luồng chính hoạt động.
2. Test quyền, sức chứa, duplicate và payment.
3. Test trạng thái, timeout, retry và event.
4. Test concurrency và integration.
5. Test tương thích, dữ liệu bất thường và trường hợp ít rủi ro hơn.

Thứ tự có thể thay đổi theo release, dependency và chi phí chuẩn bị môi trường. Ghi lý do nếu test cần được chạy trước hoặc sau một điều kiện khác.

## 7. Xác định oracle và expected result

Expected result cần cho người thực thi biết điều gì phải đúng. Oracle là cách xác định kết quả quan sát có phù hợp với expected result hay không.

### 7.1. Các lớp kết quả cần kiểm tra

- Response: status, error code, payload.
- Persistent state: enrollment, reservation, payment.
- Event/message: loại event, payload, số lượng và thời điểm.
- Side effects: email, payment capture, audit log.
- Invariants: sức chứa, uniqueness, trạng thái hợp lệ.
- Timing: deadline, timeout, latency nếu thuộc tiêu chí.

### 7.2. Ví dụ expected result đầy đủ

Với trường hợp khóa học đã đầy:

~~~text
Expected:
1. API trả 409 với errorCode COURSE_FULL.
2. Không tạo enrollment mới cho learner.
3. Không tạo reservation mới.
4. Không gọi payment provider.
5. Không phát EnrollmentConfirmed.
6. Số chỗ bị chiếm không thay đổi.
7. Audit log ghi nhận request bị từ chối nếu policy yêu cầu.
~~~

Nếu audit log không thuộc hợp đồng của test, không thêm assertion chỉ vì có thể truy vấn nó. Expected result cần phản ánh requirement và rủi ro thực.

### 7.3. Tránh oracle mơ hồ

Không nên ghi “Hệ thống xử lý đúng”, “Hiển thị thông báo phù hợp”, “Dữ liệu được cập nhật” hoặc “Không có lỗi”. Hãy chỉ rõ giá trị, trạng thái, mã lỗi, bản ghi hoặc tác dụng phụ nào cần xuất hiện hoặc không được xuất hiện.

### 7.4. Oracle khi kết quả hợp lệ không duy nhất

Hai learner tranh chỗ cuối có thể có một trong hai người thắng nếu chính sách không quy định ưu tiên. Expected result nên kiểm tra:

- Chính xác một enrollment được xác nhận.
- Người còn lại bị từ chối hoặc nhận kết quả hợp lệ theo contract.
- Tổng số chỗ chiếm không vượt capacity.
- Không tạo payment hoặc event trùng.

Không hard-code learner A phải thắng nếu hợp đồng không cam kết thứ tự ưu tiên.

## 8. Cấu trúc test case để bàn giao

Một test case cần đủ thông tin để người khác có thể thực thi độc lập.

### 8.1. Trường dữ liệu

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất và ổn định |
| Title | Tên mô tả điều kiện và kết quả |
| Requirement / AC | Nguồn yêu cầu |
| Rule / Risk ID | Quy tắc và rủi ro liên quan |
| Technique | Kỹ thuật thiết kế |
| Priority | Mức ưu tiên |
| Preconditions | Trạng thái ban đầu |
| Test data | Dữ liệu và giá trị cụ thể |
| Steps | Hành động theo thứ tự |
| Expected result | Kết quả cụ thể |
| Oracle / evidence | Cách quan sát và bằng chứng |
| Environment | Môi trường và dependency |
| Cleanup | Dữ liệu/tài nguyên cần dọn |
| Status | Designed, ready, executed, blocked... |

### 8.2. Quy tắc đặt tên

Tên nên nêu hành động, điều kiện đặc biệt và kết quả, ví dụ:

- rejects enrollment when course has no remaining capacity
- returns the original result for a repeated idempotency key
- releases reservation after payment timeout and expiry
- publishes confirmation only after enrollment commit

Tránh tên chỉ có số thứ tự hoặc “works correctly”.

### 8.3. Test case có thể tham số hóa

Nếu nhiều case cùng cấu trúc và chỉ khác dữ liệu, có thể dùng data table. Mỗi hàng vẫn cần ID, tên và expected result riêng. Nếu setup hoặc assertion khác nhau về bản chất, tách test.

### 8.4. Ví dụ template

~~~text
Test ID:
Title:
Requirement / AC:
Rule / Risk:
Technique:
Priority:

Preconditions:
Test data:
Steps:
1.
2.
3.

Expected result:
1.
2.
3.

Oracle / evidence:
Environment / dependencies:
Cleanup:
Status:
~~~

## 9. Bộ test tích hợp minh họa

Các test dưới đây minh họa cách kết nối mô hình, truy vết, ưu tiên và expected result. Dữ liệu và trạng thái cần được tạo trong môi trường riêng cho mỗi test.

### 9.1. Danh mục test case

| Test ID | Tình huống | Kỹ thuật | Risk | Priority |
|---|---|---|---|---|
| ENR-T01 | Learner hợp lệ ghi danh khóa học miễn phí | Equivalence | R-01 | P1 |
| ENR-T02 | Tài khoản inactive bị từ chối | Decision table | R-04 | P1 |
| ENR-T03 | Role không phải learner bị từ chối | Decision table | R-04 | P1 |
| ENR-T04 | Đăng ký đã đóng bị từ chối | State/negative | R-01 | P1 |
| ENR-T05 | Còn đúng một chỗ thì ghi danh thành công | Boundary | R-01 | P1 |
| ENR-T06 | Đã hết chỗ thì từ chối và không có side effect | Boundary | R-01 | P1 |
| ENR-T07 | Learner đã có enrollment hoạt động không được tạo bản thứ hai | Equivalence/invariant | R-02 | P1 |
| ENR-T08 | Request lặp cùng idempotency key không tạo tác dụng phụ trùng | Idempotency | R-02/R-03 | P1 |
| ENR-T09 | Payment captured dẫn đến enrollment confirmed | State transition | R-03 | P1 |
| ENR-T10 | Payment declined không xác nhận enrollment | Decision/state | R-03 | P1 |
| ENR-T11 | Payment timeout và reservation hết hạn thì giải phóng chỗ | Time boundary/state | R-05 | P2 |
| ENR-T12 | Hai request tranh chỗ cuối không vượt capacity | Concurrency/invariant | R-01 | P1 |
| ENR-T13 | Callback payment lặp không capture hoặc xác nhận trùng | Idempotency/contract | R-03 | P1 |
| ENR-T14 | Event xác nhận chỉ xuất hiện sau commit | Integration/contract | R-06 | P1 |

### 9.2. Chi tiết ENR-T01

~~~text
Test ID: ENR-T01
Title: allows an active learner to enroll in an open free course
Requirement: ENR-AC01
Rules: ENR-R01, ENR-R02
Technique: Equivalence partitioning
Priority: P1

Preconditions:
- Learner LEARNER-17 đang active và có role learner.
- Course COURSE-10 đang OPEN.
- Registration window đang có hiệu lực.
- Course miễn phí và còn 2 chỗ.
- Learner chưa có enrollment hoạt động.

Steps:
1. Gửi request ghi danh cho LEARNER-17 và COURSE-10.
2. Đọc response.
3. Truy vấn enrollment và reservation.
4. Thu thập event liên quan.

Expected:
- Response thành công theo API contract.
- Có đúng một enrollment của learner cho course.
- Enrollment chuyển sang CONFIRMED.
- Không tạo payment request cho course miễn phí.
- Event EnrollmentConfirmed được phát sau commit theo contract.
- Tổng enrollment và reservation không vượt capacity.

Evidence:
- Request/response.
- Enrollment record.
- Payment mock call count.
- Event record và correlation ID.
~~~

### 9.3. Chi tiết ENR-T06

~~~text
Test ID: ENR-T06
Title: rejects enrollment when no capacity remains
Requirement: ENR-AC04
Rules: ENR-R03, ENR-R04
Technique: Boundary value analysis
Priority: P1

Preconditions:
- Course COURSE-10 có capacity 30.
- Có 29 enrollment hoạt động.
- Có 1 reservation còn hiệu lực.
- Learner LEARNER-18 đủ điều kiện và chưa ghi danh.

Steps:
1. Gửi request ghi danh.
2. Đọc response.
3. Truy vấn enrollment và reservation.
4. Kiểm tra payment call và event.

Expected:
- Response bị từ chối với errorCode COURSE_FULL.
- Không tạo enrollment hoặc reservation mới.
- Không gọi payment provider.
- Không phát EnrollmentConfirmed.
- Tổng số chỗ bị chiếm vẫn bằng 30.
~~~

### 9.4. Chi tiết ENR-T08

~~~text
Test ID: ENR-T08
Title: returns the same business outcome for a repeated idempotency key
Requirement: ENR-AC06
Rules: ENR-R05, ENR-R06
Technique: Idempotency / risk-based
Priority: P1

Preconditions:
- Learner và course đủ điều kiện.
- Course còn chỗ.
- Idempotency key KEY-ENR-901 chưa được sử dụng.

Steps:
1. Gửi request với key KEY-ENR-901.
2. Lưu response và enrollment ID.
3. Gửi lại request giống hệt với cùng key.
4. Truy vấn enrollment, payment và event.

Expected:
- Request thứ hai trả kết quả tương đương theo API contract.
- Chỉ có một enrollment nghiệp vụ.
- Chỉ có một payment operation nếu course có phí.
- Không phát event xác nhận trùng về mặt nghiệp vụ.
- Cả hai response tham chiếu cùng kết quả hoặc resource theo contract.
~~~

### 9.5. Chi tiết ENR-T12

~~~text
Test ID: ENR-T12
Title: prevents capacity overflow when two learners compete for the last seat
Requirement: ENR-AC10
Rules: ENR-R03, ENR-R04
Technique: Concurrency / invariant
Priority: P1

Preconditions:
- Course capacity là 30.
- Có 29 chỗ đang bị chiếm.
- Learner A và B đều đủ điều kiện.
- Cả hai chưa có enrollment.
- Test có barrier sau khi hai request tới điểm tranh chấp.

Steps:
1. Khởi chạy hai request gần đồng thời.
2. Chờ cả hai request tới barrier.
3. Giải phóng barrier.
4. Chờ hai request hoàn tất với deadline.
5. Truy vấn enrollment, reservation, payment và event.

Expected:
- Không vượt capacity.
- Tối đa một request tạo enrollment mới được xác nhận.
- Request còn lại bị từ chối hoặc nhận kết quả hợp lệ theo contract.
- Không tạo reservation hoặc payment trùng.
- Event xác nhận chỉ tương ứng với enrollment đã commit.
- Test lưu trace hoặc correlation ID của cả hai request.
~~~

### 9.6. Chi tiết ENR-T14

~~~text
Test ID: ENR-T14
Title: publishes enrollment confirmation only after the enrollment commit
Requirement: ENR-AC09
Rule: ENR-R09
Technique: Integration / contract
Priority: P1

Preconditions:
- Course và learner đủ điều kiện.
- Có thể quan sát transaction result và event outbox/broker.

Steps:
1. Gửi request ghi danh.
2. Điều khiển hoặc mô phỏng lỗi trước khi transaction commit.
3. Kiểm tra enrollment và event.
4. Chạy lại luồng thành công.
5. Kiểm tra commit và event sau commit.

Expected:
- Nếu transaction rollback, không có enrollment CONFIRMED và không có event xác nhận hợp lệ.
- Nếu transaction commit, enrollment tồn tại ở trạng thái CONFIRMED.
- Event tham chiếu đúng enrollment đã commit.
- Retry không tạo event hoặc enrollment trùng ngoài contract.
~~~

## 10. Ma trận truy vết

Ma trận truy vết cho biết yêu cầu, rule và rủi ro nào được kiểm tra bởi test nào.

### 10.1. Requirement-to-test matrix

| Requirement / AC | Rule | Test ID | Priority | Trạng thái thiết kế |
|---|---|---|---|---|
| ENR-AC01 | ENR-R01, R02 | T01 | P1 | Designed |
| ENR-AC02 | ENR-R01 | T02, T03 | P1 | Designed |
| ENR-AC03 | ENR-R02 | T04 | P1 | Designed |
| ENR-AC04 | ENR-R03, R04 | T05, T06, T12 | P1 | Designed |
| ENR-AC05 | ENR-R05 | T07, T08 | P1 | Designed |
| ENR-AC06 | ENR-R06 | T08, T13 | P1 | Designed |
| ENR-AC07 | ENR-R07 | T09, T10 | P1 | Designed |
| ENR-AC08 | ENR-R08 | T11 | P2 | Designed |
| ENR-AC09 | ENR-R09 | T14 | P1 | Designed |
| ENR-AC10 | ENR-R03, R04 | T12 | P1 | Designed |

### 10.2. Risk-to-test matrix

| Risk ID | Test ID | Oracle chính | Bằng chứng |
|---|---|---|---|
| R-01 | T05, T06, T12 | Capacity invariant | DB state, request trace |
| R-02 | T07, T08 | Một enrollment hoạt động | Enrollment records |
| R-03 | T08, T09, T10, T13 | Payment và event không trùng | Provider calls, payment records |
| R-04 | T02, T03 | Từ chối đúng quyền | API response, không có side effect |
| R-05 | T11 | Reservation hết hạn được giải phóng | Clock, reservation state |
| R-06 | T14 | Event sau commit | Transaction/outbox/event trace |

### 10.3. Truy vết ngược

Mỗi test cần có nguồn:

- Requirement hoặc acceptance criteria.
- Business rule.
- Risk.
- Defect regression nếu có.

Nếu test không có nguồn, ghi lý do như exploratory, resilience hoặc technical risk. Không để test tồn tại chỉ vì đã có sẵn từ trước.

### 10.4. Phát hiện yêu cầu chưa được bao phủ

Khi một acceptance criterion không có test:

1. Kiểm tra xem criterion có nằm trong scope không.
2. Xác định có test nào bao phủ gián tiếp nhưng chưa được liên kết không.
3. Nếu chưa có, ghi coverage gap.
4. Đánh giá rủi ro và owner.
5. Thiết kế test hoặc xin quyết định loại trừ có căn cứ.

## 11. Dữ liệu, môi trường và khả năng tái lập

Test case không thể bàn giao đầy đủ nếu thiếu hướng dẫn chuẩn bị.

### 11.1. Bộ dữ liệu nền

Ví dụ dữ liệu cần:

- Learner active, inactive và các role khác.
- Course OPEN, CLOSED và course miễn phí/có phí.
- Course có capacity còn 1, bằng 0 và đã đầy do reservation.
- Learner đã có enrollment và learner chưa ghi danh.
- Payment provider response: captured, declined, timeout.
- Idempotency key mới và key đã sử dụng.

### 11.2. Cô lập dữ liệu

- Mỗi test tạo dữ liệu riêng hoặc namespace riêng.
- Không phụ thuộc test khác chạy trước.
- Dùng ID xác định hoặc seed được lưu.
- Cleanup sau cả PASS và FAIL.
- Không xóa dữ liệu dùng chung của nhóm khác.
- Không đưa dữ liệu cá nhân thật hoặc secret vào fixture.

### 11.3. Môi trường

Ghi rõ:

- Application build và commit.
- Database engine/version và isolation level nếu liên quan.
- Payment stub hoặc sandbox.
- Message broker và schema version.
- Feature flags.
- Clock/timezone.
- Số worker và cấu hình concurrency.
- Endpoint hoặc dependency cần truy cập.

### 11.4. Dependency thật và giả lập

Fake hoặc stub phù hợp để kiểm tra logic và điều khiển lỗi. Integration test cần dependency thật hoặc môi trường tương đương khi mục tiêu là xác minh transaction, locking, schema, network hoặc semantics của provider.

Ghi rõ test nào dùng fake, test nào dùng sandbox và giới hạn bằng chứng của từng loại.

### 11.5. Thời gian và bất đồng bộ

- Dùng injected clock cho expiry.
- Dùng condition-based wait có deadline cho event.
- Không dùng sleep cố định làm đồng bộ hóa.
- Lưu correlation ID và event ID.
- Khi timeout, thu thập trạng thái task, queue và dependency.

## 12. Hướng dẫn thực thi và trạng thái test

Người nhận cần biết test nào có thể chạy ngay, test nào phụ thuộc môi trường và cách ghi kết quả.

### 12.1. Trạng thái thiết kế

- Draft: đang soạn, chưa đủ để review.
- In review: đang được rà soát.
- Approved: nội dung được chấp nhận.
- Ready: đã đủ dữ liệu và điều kiện để thực thi.
- Deprecated: không còn dùng, có liên kết thay thế.

### 12.2. Trạng thái thực thi

- PASS: tất cả assertion bắt buộc đạt.
- FAIL: ít nhất một expected result không đạt.
- BLOCKED: không thể thực thi vì dependency hoặc môi trường.
- NOT RUN: chưa thực thi.
- SKIPPED: không chạy theo quyết định hoặc điều kiện kế hoạch đã ghi.
- INCONCLUSIVE: có chạy nhưng bằng chứng không đủ để kết luận.

Không gộp BLOCKED, NOT RUN và SKIPPED thành PASS.

### 12.3. Thứ tự và dependency

Nếu test cần một môi trường hoặc dữ liệu cụ thể:

- Ghi dependency.
- Chỉ rõ bước chuẩn bị.
- Nêu điều kiện bắt đầu.
- Ghi timeout.
- Định nghĩa cleanup.

Test độc lập nên có thể chạy riêng hoặc song song. Test theo chuỗi trạng thái cần ghi rõ quan hệ và lý do.

### 12.4. Tiêu chí dừng

Một số test có thể dừng khi:

- Phát hiện nguy cơ mất dữ liệu.
- Payment sandbox bị lỗi ngoài phạm vi.
- Môi trường không còn đáng tin cậy.
- Invariant quan trọng bị vi phạm.
- Có thể ảnh hưởng dữ liệu dùng chung.

Tiêu chí dừng giúp tránh tạo thêm tác dụng phụ khi test đã chứng minh điều kiện nguy hiểm.

## 13. Bằng chứng và báo cáo kết quả

Một kết quả test cần liên kết được với lần chạy cụ thể.

### 13.1. Metadata lần chạy

- Test run ID.
- Test ID và phiên bản test.
- Build/commit.
- Environment.
- Dataset hoặc seed.
- Thời điểm bắt đầu/kết thúc.
- Người hoặc pipeline thực thi.
- Kết quả.
- Artifact và log.

### 13.2. Bằng chứng theo loại test

| Loại test | Bằng chứng gợi ý |
|---|---|
| API | Request, response, headers, correlation ID |
| Database | Truy vấn trạng thái, transaction result |
| State transition | Trạng thái trước/sau và event |
| Concurrency | Trace, request IDs, invariant snapshot |
| Payment | Provider sandbox reference, payment record |
| Event | Event ID, schema version, payload và thời điểm |
| Performance | Workload, percentile, throughput, error rate |

### 13.3. Bảo vệ dữ liệu trong bằng chứng

Che token, mật khẩu, thông tin thanh toán và dữ liệu cá nhân. Dùng dữ liệu giả lập trong report khi có thể. Lưu artifact ở nơi có quyền truy cập phù hợp.

### 13.4. Báo cáo FAIL

Một báo cáo lỗi cần có:

- Test ID và tên.
- Expected và actual.
- Điều kiện ban đầu.
- Bước thất bại.
- Correlation ID hoặc trace.
- Build và môi trường.
- Mức độ ảnh hưởng dự kiến.
- Link defect nếu đã tạo.

Không sửa expected result chỉ để làm test PASS. Trước tiên xác minh test, requirement và implementation.

## 14. Khoảng trống và rủi ro còn lại trong gói bàn giao

Một gói test phải nói rõ điều gì chưa được xác minh.

### 14.1. Các trạng thái gap

- Not designed: chưa có test.
- Designed, not run: có test nhưng chưa chạy.
- Blocked: không thể chạy vì điều kiện ngoài test.
- Partial: chỉ một phần tiêu chí được kiểm tra.
- N/A: không áp dụng theo phạm vi đã phê duyệt.
- Accepted risk: người có thẩm quyền chấp nhận rủi ro có giới hạn.

### 14.2. Ví dụ gap

| Gap | Mô tả | Tác động | Hành động |
|---|---|---|---|
| GAP-01 | Chưa chạy concurrency test với DB tương đương production | Có thể bỏ sót vượt sức chứa | Cấp môi trường integration |
| GAP-02 | Payment sandbox không hỗ trợ mô phỏng callback trễ | Chưa xác minh hết hạn reservation | Bổ sung simulator hoặc contract test |
| GAP-03 | Chưa thử tải đỉnh | Chưa biết latency và saturation ở tải release | Thực hiện load/capacity test |

### 14.3. Chấp nhận rủi ro

Nếu không thể đóng gap trước mốc phát hành, cần ghi:

- Rủi ro và hậu quả.
- Bằng chứng hiện có.
- Phần chưa xác minh.
- Mitigation hoặc giới hạn rollout.
- Owner.
- Approver có thẩm quyền.
- Thời hạn xem xét lại.
- Metric hoặc tín hiệu theo dõi.

Tester cung cấp bằng chứng và đánh giá; quyết định chấp nhận rủi ro thuộc người có thẩm quyền.

## 15. Quy trình bàn giao cho nhóm khác

Một handoff không chỉ gửi link file. Người bàn giao cần dẫn người nhận qua cấu trúc, trạng thái và những điểm cần chú ý.

### 15.1. Trước bàn giao

- Hoàn tất phạm vi và baseline.
- Kiểm tra các test case có ID duy nhất.
- Xác minh expected result đủ cụ thể.
- Kiểm tra liên kết traceability.
- Xác nhận priority và lý do.
- Ghi environment, data và dependency.
- Đánh dấu các câu hỏi còn mở.
- Đính kèm bằng chứng nếu đã thực thi.

### 15.2. Trong buổi bàn giao

1. Nêu mục tiêu và phạm vi.
2. Trình bày mô hình hành vi.
3. Giải thích các kỹ thuật và cách chọn case.
4. Chỉ ra các rủi ro P0/P1 hoặc mức ưu tiên tương ứng.
5. Walkthrough một test case thành công và một test case lỗi.
6. Trình bày cách tạo dữ liệu và chạy test.
7. Mở ma trận truy vết.
8. Nêu gap, blocker và quyết định cần người nhận.
9. Xác nhận owner cho các hành động tiếp theo.

### 15.3. Sau bàn giao

- Người nhận xác nhận đã truy cập được artifact.
- Chạy thử một test đại diện nếu điều kiện cho phép.
- Ghi câu hỏi hoặc điểm chưa rõ.
- Chuyển owner của test và dữ liệu.
- Cập nhật trạng thái handoff.
- Theo dõi action item đến khi đóng.

### 15.4. Điều kiện handoff hoàn tất

Handoff có thể được xem là hoàn tất khi:

- Người nhận xác định được nguồn yêu cầu.
- Có thể tìm test theo ID và requirement.
- Biết test nào cần ưu tiên.
- Hiểu expected result và oracle.
- Có hướng dẫn chuẩn bị môi trường và dữ liệu.
- Biết trạng thái thực thi và nơi lưu evidence.
- Biết các gap và người chịu trách nhiệm.

Nếu một điều kiện quan trọng chưa đạt, ghi handoff là partial hoặc blocked thay vì complete.

## 16. Mẫu gói bàn giao

~~~text
TEST DESIGN HANDOFF

1. CONTEXT
Module / feature:
Release / build:
Requirement baseline:
Test design version:
Prepared by:
Handoff date:
Receiving team:

2. SCOPE
In scope:
Out of scope:
Assumptions:
Open questions:

3. SOURCE AND MODELS
Requirement IDs:
Business rule IDs:
Acceptance criteria:
State model / decision table:
Invariants:

4. TEST STRATEGY
Techniques used:
Risk approach:
Priority definitions:
Execution order:

5. TEST CATALOG
Test ID:
Title:
Requirement / Risk:
Priority:
Preconditions:
Data:
Steps:
Expected:
Oracle / evidence:
Environment:
Cleanup:
Status:

6. TRACEABILITY
Requirement -> Rule -> Model -> Test -> Evidence:
Uncovered requirements:
Uncovered risks:

7. EXECUTION
Run ID:
Build:
Environment:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence links:
Defects:

8. GAPS AND RESIDUAL RISKS
Gap ID:
Description:
Impact:
Mitigation:
Owner:
Approver:
Review date:

9. HANDOFF
Receiving owner:
Access confirmed:
Representative test run:
Questions:
Action items:
Handoff status:
~~~

## 17. Rà soát chất lượng gói test trước khi bàn giao

### 17.1. Tính đầy đủ

- Có đủ requirement và acceptance criteria trong phạm vi.
- Mô hình phản ánh điều kiện và trạng thái quan trọng.
- Test case bao phủ luồng chính, từ chối, biên và rủi ro.
- Expected result kiểm tra kết quả và tác dụng phụ cần thiết.
- Gap và ngoài phạm vi được ghi rõ.

### 17.2. Tính nhất quán

- Tên trạng thái và mã lỗi nhất quán giữa model và test.
- Dữ liệu test không mâu thuẫn với tiền điều kiện.
- Expected result không mâu thuẫn với rule.
- Priority có cùng ý nghĩa trong toàn bộ catalog.
- Traceability không trỏ đến ID đã xóa hoặc sai phiên bản.

### 17.3. Tính khả thi

- Có thể tạo dữ liệu và trạng thái cần thiết.
- Môi trường và dependency được xác định.
- Oracle có nguồn quan sát rõ.
- Test có deadline, retry và cleanup khi cần.
- Test có thể tái lập.

### 17.4. Tính bảo trì

- ID ổn định.
- Test không trùng lặp không cần thiết.
- Provider và fixture có owner.
- Thay đổi yêu cầu có thể xác định test bị ảnh hưởng.
- Tài liệu có version và ngày cập nhật.

## 18. Các sai lầm thường gặp khi bàn giao

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ gửi danh sách test case | Người nhận thiếu mô hình và ngữ cảnh | Gửi cả source, model, risk và traceability |
| Không chốt baseline | Không biết test dựa trên yêu cầu nào | Gắn version và scope |
| Expected result chỉ nói “thành công” | Không thể kết luận chắc chắn | Nêu response, state và side effects |
| Không ghi priority | Nhóm chạy test theo thứ tự tùy tiện | Gắn priority và căn cứ rủi ro |
| Priority dựa trên cảm tính | Luồng quan trọng có thể bị xếp thấp | Dùng risk criteria và owner |
| Gộp test design với execution | Báo cáo PASS không có bằng chứng | Tách trạng thái design và run |
| Không có dữ liệu và cleanup | Test khó tái lập, ảnh hưởng lẫn nhau | Ghi fixture, namespace và cleanup |
| Chỉ kiểm tra response | Bỏ sót dữ liệu hoặc event sai | Kiểm tra oracle nhiều lớp |
| Không truy vết ngược | Test không rõ lý do tồn tại | Liên kết test đến rule, risk hoặc mục tiêu |
| Không ghi gap | Người nhận tưởng phạm vi đã đầy đủ | Báo Not designed, Blocked và Partial |
| Bàn giao qua lời nói | Kiến thức bị mất khi đổi người | Lưu artifact và biên bản |
| Đóng handoff khi chưa chạy thử | Người nhận có thể không thực thi được | Xác nhận truy cập và chạy test đại diện |

## 19. Quy trình tổng hợp từ yêu cầu đến handoff

1. Xác định phạm vi, baseline và người nhận.
2. Làm rõ yêu cầu, rule, acceptance criteria và giả định.
3. Mô hình hóa decision, state, flow và invariant.
4. Phân lớp dữ liệu và xác định giá trị biên.
5. Chọn tổ hợp và kỹ thuật theo rủi ro.
6. Tạo risk register và xác định priority.
7. Viết test case có ID, tiền điều kiện, dữ liệu, bước và expected result.
8. Xác định oracle, bằng chứng và tác dụng phụ.
9. Xây dựng ma trận truy vết hai chiều.
10. Chuẩn bị môi trường, fixture, dependency và cleanup.
11. Review chéo với người hiểu nghiệp vụ và người triển khai.
12. Thực thi test phù hợp và lưu kết quả.
13. Ghi gap, blocker, defect và residual risk.
14. Đóng gói artifact và hướng dẫn cho người nhận.
15. Xác nhận người nhận có thể tìm, hiểu và chạy test đại diện.

## 20. Checklist bàn giao cuối cùng

- [ ] Phạm vi, release và baseline có version rõ ràng.
- [ ] Requirement và acceptance criteria có nguồn chính thức.
- [ ] Business rule và thuật ngữ đã được xác nhận.
- [ ] State model, decision table hoặc flow phản ánh hành vi cần kiểm tra.
- [ ] Invariant quan trọng được ghi rõ.
- [ ] Equivalence classes và boundary values có lý do chọn.
- [ ] Các tổ hợp được chọn theo rủi ro và tương tác.
- [ ] Risk register có tác động, khả năng và owner.
- [ ] Priority của test được giải thích và phân biệt với severity.
- [ ] Mỗi test có ID, tên, nguồn, tiền điều kiện và dữ liệu.
- [ ] Steps đủ rõ để người khác thực hiện.
- [ ] Expected result cụ thể và quan sát được.
- [ ] Oracle bao gồm response, state và side effect khi cần.
- [ ] Test độc lập, tái lập và có cleanup.
- [ ] Environment và dependency được mô tả.
- [ ] Traceability từ requirement/risk đến test và evidence đầy đủ.
- [ ] Trạng thái design và execution được phân biệt.
- [ ] PASS/FAIL/BLOCKED/NOT RUN có bằng chứng phù hợp.
- [ ] Gap và residual risk được ghi rõ, có owner và action.
- [ ] Giới hạn và ngoài phạm vi không bị che giấu.
- [ ] Người nhận có quyền truy cập artifact.
- [ ] Người nhận hiểu cách ưu tiên và chạy test.
- [ ] Có xác nhận handoff và danh sách action tiếp theo.

## Kết luận

Bàn giao bộ test là bàn giao cả lý do, mô hình, cách kiểm tra và bằng chứng, không chỉ là một danh sách test case. Hãy bắt đầu từ baseline đã xác nhận, mô hình hóa quy tắc và trạng thái, chọn kỹ thuật theo dữ liệu và rủi ro, rồi viết expected result có oracle quan sát được. Ma trận truy vết nối yêu cầu và rủi ro với test; hướng dẫn môi trường và dữ liệu giúp người nhận tái lập; gap và residual risk cho biết phần nào chưa được chứng minh. Handoff chỉ hoàn tất khi người nhận có thể hiểu phạm vi, tìm nguồn, xác định thứ tự ưu tiên, thực thi test và tiếp tục duy trì bộ test mà không phải suy đoán ý định của tác giả.
