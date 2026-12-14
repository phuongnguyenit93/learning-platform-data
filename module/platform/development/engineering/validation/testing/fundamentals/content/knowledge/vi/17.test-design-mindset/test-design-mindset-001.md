# Thiết kế từ hành vi bên ngoài, cấu trúc mã và kinh nghiệm

Khi kiểm thử chức năng đăng ký lớp học, có thể bắt đầu từ câu hỏi người dùng nhìn thấy: học viên đủ điều kiện có đăng ký được lớp còn chỗ không, người không đủ điều kiện có bị từ chối không, và hệ thống xử lý thế nào khi hai người cùng tranh chỗ cuối. Nhưng chỉ nhìn hành vi bên ngoài chưa chắc phát hiện được mọi đường đi trong code. Một nhánh xử lý lỗi database có thể chưa từng được kích hoạt; một điều kiện kiểm tra quyền có thể bị bỏ qua trong một đường gọi nội bộ. Ngược lại, chỉ đọc code cũng không cho biết người học có hiểu thông báo hay có hoàn thành được nhiệm vụ trong thực tế. Kinh nghiệm từ incident và cách người dùng thường mắc lỗi có thể gợi ra những tình huống mà yêu cầu và code review chưa nêu.

Vì vậy, người kiểm thử có thể thiết kế ca từ ba góc nhìn bổ sung cho nhau:

1. **Hành vi bên ngoài (specification-based / black-box):** dựa trên yêu cầu, hợp đồng và cách hệ thống được kỳ vọng phản hồi với input, trạng thái và hành động.
2. **Cấu trúc mã (structure-based / white-box):** dựa trên cấu trúc bên trong như câu lệnh, nhánh, điều kiện, luồng dữ liệu và xử lý ngoại lệ.
3. **Kinh nghiệm (experience-based):** dựa trên hiểu biết của người kiểm thử, lỗi từng gặp, đặc điểm người dùng, checklist, heuristic và khám phá có chủ đích.

Ba góc nhìn trả lời những câu hỏi khác nhau. Chúng không phải ba cấp độ chất lượng và cũng không thay thế lẫn nhau. Một chiến lược tốt kết hợp chúng theo rủi ro, mục tiêu và loại bằng chứng cần có.

Bài học thuộc chương **Tư duy thiết kế ca** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào tư duy chọn góc nhìn và kỹ thuật thiết kế, để test suite có cơ sở rõ ràng và không chỉ là danh sách thao tác được nghĩ ra ngẫu nhiên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa thiết kế dựa trên hành vi bên ngoài, cấu trúc mã và kinh nghiệm.
2. Chọn kỹ thuật black-box phù hợp như phân vùng tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và use case.
3. Đọc cấu trúc code ở mức cần thiết để thiết kế white-box test cho statement, branch, condition, luồng dữ liệu và ngoại lệ.
4. Dùng exploratory testing, error guessing, checklist và kinh nghiệm incident để tìm tình huống có rủi ro.
5. Kết hợp ba góc nhìn trên cùng một tính năng mà không nhầm lẫn giữa requirement coverage và code coverage.
6. Xây dựng test condition, dữ liệu, expected result và oracle từ từng góc nhìn.
7. Ưu tiên ca theo rủi ro, khả năng phát hiện defect, chi phí và phạm vi.
8. Nhận biết giới hạn của từng kỹ thuật và tránh coi số lượng test hoặc tỷ lệ coverage là bằng chứng chất lượng tuyệt đối.

## 1. Thiết kế kiểm thử là gì?

**Thiết kế kiểm thử (test design)** là quá trình chuyển test basis, rủi ro và mục tiêu kiểm thử thành test conditions, test cases, test data và expected results. Test basis có thể là yêu cầu, user story, acceptance criteria, hợp đồng API, mô hình nghiệp vụ, kiến trúc, code, incident report hoặc quy định áp dụng.

Một thiết kế tốt trả lời được:

- Đang kiểm tra điều gì và vì sao?
- Nguồn nào làm căn cứ cho hành vi mong đợi?
- Trạng thái ban đầu, input và hành động là gì?
- Những tình huống đại diện, biên và lỗi nào cần thử?
- Kết quả được quan sát ở đâu và so sánh bằng oracle nào?
- Rủi ro nào được bao phủ, rủi ro nào chưa?
- Có thể tái hiện và tự động hóa ca này không?

Thiết kế kiểm thử không đơn thuần là viết bước bấm nút. Trước khi viết procedure, người kiểm thử cần xây dựng mô hình về hành vi, trạng thái, dữ liệu, cấu trúc và các cách hệ thống có thể thất bại.

### 1.1. Test basis và góc nhìn thiết kế

| Test basis | Góc nhìn thường dùng | Câu hỏi ví dụ |
| --- | --- | --- |
| Yêu cầu, user story, acceptance criteria | Hành vi bên ngoài | Người dùng đủ điều kiện có đăng ký được không? |
| API contract, schema, business rules | Hành vi bên ngoài | Response, trạng thái và lỗi có theo hợp đồng không? |
| Sơ đồ trạng thái, luồng nghiệp vụ | Hành vi bên ngoài | Những chuyển trạng thái nào được phép? |
| Source code, control flow, data flow | Cấu trúc mã | Nhánh lỗi, điều kiện và đường dữ liệu nào chưa được thực thi? |
| Incident, defect lịch sử, phản hồi hỗ trợ | Kinh nghiệm | Lỗi nào từng xảy ra và có thể tái diễn trong điều kiện nào? |
| Heuristic và checklist chuyên môn | Kinh nghiệm | Những giả định phổ biến nào có thể sai? |

Một test basis có thể hỗ trợ nhiều góc nhìn. Ví dụ acceptance criteria cho biết giới hạn sức chứa; code cho thấy có nhánh xử lý race condition; incident cũ gợi ý kiểm tra retry sau timeout. Kết hợp các nguồn làm rõ vì sao cần một test case và bằng chứng nào sẽ chứng minh nó.

### 1.2. Không đồng nhất góc nhìn với cấp độ kiểm thử

Black-box, white-box và experience-based là **cách thiết kế hoặc cách tiếp cận**. Unit, component, integration, system và acceptance là **cấp độ kiểm thử**. Có thể dùng black-box ở cấp unit khi chỉ biết hợp đồng hàm; có thể dùng white-box ở cấp integration khi cần bao phủ nhánh adapter; có thể dùng exploratory testing ở cấp system.

Tương tự, manual và automated là cách thực thi. Một test case black-box có thể được chạy thủ công hoặc tự động; một test white-box có thể dùng unit test framework hoặc công cụ phân tích.

## 2. Thiết kế từ hành vi bên ngoài: specification-based / black-box

Black-box test design xây dựng ca từ điều hệ thống phải làm, không cần biết cách code được triển khai. Người kiểm thử xem hệ thống như một hộp nhận input, có trạng thái và tạo output hoặc side effect.

Góc nhìn này đặc biệt hữu ích khi kiểm tra:

- Tính đúng đắn theo yêu cầu và hợp đồng.
- Hành vi người dùng và luồng nghiệp vụ.
- API public và tích hợp giữa thành phần.
- Quy tắc dữ liệu, giới hạn và trạng thái.
- Các tình huống hợp lệ và không hợp lệ.

Black-box không có nghĩa là chỉ click UI. Có thể kiểm tra qua API, message, file, database read model hoặc giao diện, miễn expected được suy ra từ specification và hành vi quan sát.

### 2.1. Phân vùng tương đương (equivalence partitioning)

Input được chia thành các nhóm mà hệ thống được kỳ vọng xử lý tương tự. Thay vì thử mọi giá trị, chọn đại diện từ mỗi nhóm có ý nghĩa.

Ví dụ lớp học nhận tối đa 30 học viên:

| Phân vùng | Dữ liệu đại diện | Kỳ vọng |
| --- | --- | --- |
| Số lượng hiện tại hợp lệ và còn chỗ | 12 học viên CONFIRMED | Đăng ký có thể được chấp nhận nếu các điều kiện khác đạt |
| Đã đầy | 30 học viên CONFIRMED | Từ chối đăng ký mới |
| Dữ liệu không hợp lệ | Capacity âm hoặc thiếu | Từ chối dữ liệu/cấu hình theo hợp đồng |
| Trạng thái lớp không nhận đăng ký | CLOSED | Từ chối |
| Người dùng không đủ điều kiện | Tài khoản SUSPENDED | Từ chối |

Phân vùng cần dựa trên quy tắc xử lý. Hai giá trị chỉ thuộc cùng một lớp tương đương khi có căn cứ rằng chúng được xử lý theo cùng cách liên quan đến mục tiêu test. Không nên chia lớp chỉ theo cảm tính.

### 2.2. Phân vùng hợp lệ và không hợp lệ

Với trường email, có thể có các lớp:

- Địa chỉ hợp lệ theo quy tắc sản phẩm.
- Thiếu phần local hoặc domain.
- Có khoảng trắng hoặc ký tự không được phép theo chính sách.
- Vượt độ dài tối đa.
- Rỗng/null nếu trường bắt buộc.

Không cần tự định nghĩa chuẩn email riêng nếu sản phẩm đã có hợp đồng hoặc thư viện xác thực được chọn. Test expected phải phản ánh quy tắc thực tế đã duyệt, không áp đặt một regex do người kiểm thử tự nghĩ ra.

### 2.3. Phân tích giá trị biên (boundary value analysis)

Defect thường xuất hiện tại ranh giới giữa hai vùng xử lý. Với capacity 30, các giá trị quan trọng là:

| Số học viên hiện tại | Vị trí | Kỳ vọng |
| ---: | --- | --- |
| 28 | Dưới biên | Còn chỗ |
| 29 | Ngay dưới biên | Còn đúng một chỗ |
| 30 | Tại biên | Đã đầy |
| 31 | Trên biên | Trạng thái vượt giới hạn cần được ngăn chặn/điều tra |

Nếu kiểm tra số lượng đăng ký mới, cũng cần xét lượng đăng ký và capacity còn lại. Ví dụ còn một chỗ nhưng request đăng ký hai người phải được xử lý theo quy tắc nguyên tử: từ chối toàn bộ hay cho phép một phần? Expected cần nêu rõ.

### 2.4. Bảng quyết định (decision table)

Bảng quyết định phù hợp khi kết quả phụ thuộc nhiều điều kiện kết hợp.

Ví dụ chính sách đăng ký lớp:

| Điều kiện | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Tài khoản ACTIVE | Có | Có | Không | Có |
| Lớp OPEN | Có | Có | Có | Không |
| Còn chỗ | Có | Không | Có | Có |
| Đã đăng ký trước đó | Không | Không | Không | Không |
| Hành động | Cho đăng ký | Từ chối | Từ chối | Từ chối |

Bảng quyết định làm rõ điều kiện nào dẫn tới hành động nào và giúp phát hiện tổ hợp chưa được đặc tả. Nếu có nhiều điều kiện, hãy loại các tổ hợp không thể xảy ra hoặc gom rule tương đương có căn cứ. Không nên liệt kê mọi tổ hợp một cách máy móc.

### 2.5. Kiểm thử chuyển trạng thái (state transition testing)

Khi hành vi phụ thuộc trạng thái trước đó, mô hình trạng thái giúp thiết kế ca cho chuyển đổi hợp lệ và không hợp lệ.

Ví dụ đăng ký lớp:

~~~mermaid
stateDiagram-v2
    [*] --> NOT_REGISTERED
    NOT_REGISTERED --> PENDING: gửi đăng ký
    PENDING --> CONFIRMED: còn chỗ và đủ điều kiện
    PENDING --> REJECTED: không đủ điều kiện
    CONFIRMED --> CANCELLED: hủy hợp lệ
    REJECTED --> NOT_REGISTERED: sửa điều kiện / đăng ký lại theo policy
    CANCELLED --> [*]
~~~

Ca kiểm thử có thể bao gồm:

- NOT_REGISTERED → PENDING → CONFIRMED.
- PENDING → REJECTED khi lớp đầy.
- CONFIRMED → CANCELLED khi chính sách cho phép hủy.
- Thử chuyển CANCELLED → CONFIRMED nếu không được phép.
- Gửi cùng yêu cầu nhiều lần để kiểm tra idempotency.

State transition testing hữu ích cho workflow, payment, approval, account lifecycle và xử lý ticket. Cần kiểm tra cả trạng thái, event và quyền thực hiện transition.

### 2.6. Use-case và end-to-end scenario

Use-case testing bắt đầu từ mục tiêu của actor và luồng tương tác. Một use case thường có:

- Actor chính và các actor/phụ thuộc.
- Tiền điều kiện.
- Trigger.
- Luồng chính.
- Luồng thay thế.
- Luồng ngoại lệ.
- Hậu điều kiện.

Ví dụ “học viên đăng ký lớp” có luồng chính khi còn chỗ, luồng thay thế khi lớp chờ duyệt và luồng ngoại lệ khi lớp vừa đầy. Thiết kế từ use case giúp bảo đảm test phản ánh nhiệm vụ người dùng, thay vì chỉ kiểm tra từng endpoint riêng lẻ.

### 2.7. Kiểm thử tổ hợp và pairwise

Khi nhiều yếu tố có thể kết hợp — browser, role, loại thiết bị, trạng thái mạng, loại file — số tổ hợp đầy đủ có thể rất lớn. Pairwise testing chọn tập ca sao cho mọi cặp giá trị của các yếu tố xuất hiện ít nhất một lần, theo mô hình đã xác định.

Pairwise hữu ích để giảm số tổ hợp khi nhiều lỗi phát sinh từ tương tác giữa hai yếu tố. Nó không bảo đảm phát hiện lỗi chỉ xuất hiện ở tổ hợp ba hoặc nhiều yếu tố, cũng không thay thế test cho tổ hợp rủi ro cao đã biết.

Ví dụ yếu tố:

| Yếu tố | Giá trị |
| --- | --- |
| Role | Học viên, giảng viên |
| Browser | Browser A, Browser B |
| Network | Bình thường, độ trễ cao |
| File | PDF hợp lệ, file vượt giới hạn |

Có thể dùng công cụ tạo pairwise set, nhưng cần review ràng buộc thực tế, ví dụ giảng viên không chạy luồng nộp bài của học viên nếu use case không cho phép.

## 3. Thiết kế từ cấu trúc mã: structure-based / white-box

White-box test design sử dụng hiểu biết về cấu trúc bên trong để chọn input và đường thực thi. Mục tiêu là kiểm tra các câu lệnh, nhánh, điều kiện, luồng dữ liệu và xử lý lỗi mà black-box test có thể chưa bao phủ.

Góc nhìn này thường hữu ích ở unit, component và integration level, nhưng có thể áp dụng ở cấp cao hơn khi cần hiểu luồng gọi hoặc kiến trúc.

### 3.1. Statement coverage

Statement coverage đo tỷ lệ câu lệnh thực thi đã được chạy trong tập test:

\[
Statement\ coverage =
\frac{\text{số câu lệnh được thực thi}}{\text{tổng câu lệnh có thể đo}}
\times 100\%
\]

Ví dụ một hàm có câu lệnh kiểm tra trạng thái, kiểm tra capacity và tạo registration. Test chỉ đi qua nhánh cho đăng ký thành công có thể chạy nhiều statement nhưng bỏ qua các statement xử lý từ chối.

Statement coverage cho biết code đã được thực thi, không chứng minh expected đúng. Một test có thể chạy câu lệnh sai và vẫn PASS nếu không có assertion phù hợp.

### 3.2. Branch coverage

Branch coverage xem các nhánh quyết định (true/false hoặc các outcome) đã được thực thi chưa. Ví dụ:

~~~python
def can_register(account_active, class_open, seats_left):
    if not account_active:
        return False
    if not class_open:
        return False
    if seats_left <= 0:
        return False
    return True
~~~

Để bao phủ các nhánh, cần test:

- account_active = False.
- account_active = True, class_open = False.
- account_active = True, class_open = True, seats_left = 0.
- account_active = True, class_open = True, seats_left = 1.

Do short-circuit evaluation, một lần chạy có thể không đánh giá các điều kiện phía sau. Vì vậy test data phải được chọn để từng decision outcome được thực thi.

### 3.3. Condition coverage và multiple-condition thinking

Condition coverage xem mỗi điều kiện boolean thành phần đã nhận cả giá trị true và false hay chưa. Với biểu thức:

~~~python
eligible = account_active and class_open and seats_left > 0
~~~

Các điều kiện thành phần là account_active, class_open và seats_left > 0. Một bộ test chỉ đổi giá trị đầu tiên có thể không làm các điều kiện sau được đánh giá do short-circuit.

Condition coverage và branch coverage đo hai điều khác nhau. Có thể đạt condition coverage nhưng chưa đạt mọi outcome của decision trong một số cấu trúc phức tạp. Với hệ thống yêu cầu độ đảm bảo cao, có thể cần tiêu chí mạnh hơn như Modified Condition/Decision Coverage (MC/DC), theo tiêu chuẩn và chính sách áp dụng.

MC/DC yêu cầu chứng minh mỗi điều kiện thành phần có thể độc lập làm thay đổi kết quả quyết định, trong khi các điều kiện khác được giữ phù hợp. Đây là kỹ thuật nghiêm ngặt hơn, thường xuất hiện trong lĩnh vực có yêu cầu assurance cao; không cần áp dụng máy móc cho mọi dự án.

### 3.4. Path coverage và giới hạn tổ hợp đường đi

Path coverage xem các đường đi qua control flow. Với vòng lặp, đệ quy hoặc nhiều điều kiện, số đường đi có thể rất lớn hoặc vô hạn. Vì vậy full path coverage thường không thực tế ở chương trình phức tạp.

Thay vì tuyên bố bao phủ mọi path, hãy chọn:

- Đường chính.
- Đường từ chối.
- Đường exception.
- Đường retry/timeout.
- Đường biên vòng lặp (0 lần, 1 lần, nhiều lần hoặc giới hạn).
- Đường có rủi ro cao hoặc từng gây incident.

Ghi rõ phạm vi path được chọn và lý do.

### 3.5. Data-flow testing

Data-flow testing quan tâm nơi biến được định nghĩa, sử dụng và thay đổi. Có thể tìm:

- Biến dùng trước khi khởi tạo.
- Giá trị bị ghi đè trước khi dùng.
- Nhánh sử dụng giá trị cũ.
- Dữ liệu nhạy cảm đi tới log hoặc output không phù hợp.
- Trạng thái được cập nhật ở một nhánh nhưng bị bỏ quên ở nhánh khác.

Ví dụ, biến seats_left được đọc trước khi transaction khóa hàng; một request đồng thời có thể làm giá trị cũ không còn đúng khi ghi. White-box review giúp nhận ra điểm cần concurrency test, nhưng chỉ đọc code chưa chứng minh race condition xảy ra; cần test động có kiểm soát hoặc phân tích đồng thời phù hợp.

### 3.6. Exception, error handling và resource cleanup

Thiết kế từ cấu trúc mã cần xem:

- Exception nào có thể phát sinh?
- Có catch đúng loại lỗi không?
- Có nuốt exception rồi trả success không?
- Transaction có rollback khi bước sau thất bại không?
- Lock, file handle, connection hoặc temporary file có được giải phóng không?
- Retry có lặp side effect không?

Ví dụ đăng ký lớp: nếu ghi registration thành công nhưng phát event thất bại, hệ thống có cơ chế outbox/retry không? Nếu transaction rollback, số chỗ có bị trừ sai không? Những câu hỏi này gợi ra test condition cho lỗi phụ thuộc.

### 3.7. Code coverage không phải thước đo chất lượng duy nhất

Coverage cao có thể vẫn có test yếu:

- Câu lệnh được chạy nhưng không có assertion đúng.
- Expected được tính bằng cùng logic implementation.
- Chỉ test happy path với một role.
- Không kiểm tra side effect hoặc dữ liệu cuối.
- Không mô phỏng concurrency và failure.

Coverage thấp cũng có thể phản ánh code không thuộc phạm vi test hoặc generated code, cần xem bối cảnh. Hãy dùng coverage để tìm vùng chưa được thực thi và định hướng test, không dùng một tỷ lệ duy nhất để chứng nhận chất lượng.

## 4. Thiết kế từ kinh nghiệm: experience-based

Experience-based test design dùng hiểu biết của người kiểm thử, lịch sử lỗi, hành vi người dùng và heuristic để tìm tình huống đáng thử. Kỹ thuật này hữu ích khi specification không đầy đủ, hệ thống phức tạp hoặc rủi ro thực tế khó liệt kê hết.

### 4.1. Error guessing

Error guessing là dự đoán những nơi dễ phát sinh lỗi dựa trên kinh nghiệm. Ví dụ:

- Nhấn nút đăng ký hai lần.
- Refresh trang ngay sau khi gửi.
- Mất mạng sau khi server xử lý nhưng trước khi client nhận response.
- Dùng hai tab để thao tác cùng một tài nguyên.
- Thay đổi role hoặc membership trong lúc session còn hiệu lực.
- Nhập dữ liệu có khoảng trắng đầu/cuối, Unicode hoặc giá trị rất dài.
- Thực hiện thao tác tại đúng thời điểm deadline.
- Mở lại link cũ sau khi quyền đã bị thu hồi.

Error guessing không phải đoán tùy tiện. Mỗi giả thuyết nên gắn với một cơ chế lỗi có thể giải thích, chẳng hạn retry không idempotent, cache stale hoặc kiểm tra quyền chỉ ở UI.

### 4.2. Checklist-based testing

Checklist ghi lại các điểm cần kiểm tra dựa trên kinh nghiệm và tiêu chuẩn của nhóm.

Ví dụ checklist cho đăng ký lớp:

- Đăng ký khi còn chỗ.
- Đăng ký khi lớp vừa đầy.
- Đăng ký trùng.
- Học viên bị khóa.
- Lớp đã đóng hoặc bị hủy.
- Hai request đồng thời tranh chỗ cuối.
- Timeout và retry.
- Hủy đăng ký và hoàn chỗ.
- Quyền xem danh sách lớp.
- Thông báo và audit.

Checklist giúp giảm bỏ sót, nhưng không thay thế expected chi tiết. Nếu chỉ đánh dấu “đã kiểm tra retry” mà không ghi điều kiện và oracle, người khác không biết retry nào đã được thử.

### 4.3. Exploratory testing

Exploratory testing kết hợp học hỏi, thiết kế và thực thi trong cùng phiên. Người kiểm thử quan sát hệ thống, hình thành giả thuyết, thử nghiệm, cập nhật hiểu biết và điều chỉnh bước tiếp theo.

Một phiên exploratory tốt có:

- **Charter:** mục tiêu và phạm vi phiên.
- **Timebox:** khoảng thời gian dự kiến.
- **Test ideas:** hướng khám phá ban đầu.
- **Notes:** thao tác, dữ liệu, trạng thái và quan sát.
- **Evidence:** ảnh, log, request ID hoặc record cần thiết.
- **Debrief:** phát hiện, câu hỏi còn mở và test case cần lưu lại.

Ví dụ charter:

> Trong 45 phút, khám phá luồng đăng ký lớp khi mạng không ổn định và nhiều tab cùng mở. Tập trung vào đăng ký trùng, trạng thái hiển thị không nhất quán và khả năng chiếm chỗ vượt capacity. Dùng hai tài khoản thử và lớp sandbox có đúng một chỗ còn lại.

Exploratory không đồng nghĩa kiểm thử không có kế hoạch. Charter đặt giới hạn và mục tiêu; ghi chú giúp tái hiện; debrief chuyển phát hiện quan trọng thành test case hoặc defect.

### 4.4. Heuristic và tour

Heuristic là gợi ý suy nghĩ, không phải quy tắc đảm bảo phát hiện lỗi. Một số tour có thể dùng:

- **User tour:** đi qua hành trình như người dùng mới, người dùng thường xuyên hoặc người dùng có quyền hạn khác nhau.
- **Data tour:** thử dữ liệu rỗng, nhỏ, lớn, trùng, Unicode, lỗi định dạng và dữ liệu tích lũy.
- **State tour:** đi qua trạng thái chính, trạng thái trung gian, trạng thái lỗi và chuyển trạng thái bất thường.
- **Interface tour:** xem thông điệp, điều hướng, bàn phím, responsive và khả năng tiếp cận.
- **Dependency tour:** xem hành vi khi API, database, storage, email hoặc queue chậm/lỗi.
- **Time tour:** xem deadline, hết hạn session, thời điểm chuyển ngày và job định kỳ.

Các tour giúp mở rộng góc nhìn có hệ thống, đặc biệt khi requirement chưa mô tả hết tình huống.

### 4.5. Học từ defect và incident lịch sử

Defect cũ là nguồn test idea giá trị. Khi một lỗi được sửa, hãy hỏi:

- Điều kiện nào đã kích hoạt lỗi?
- Vì sao test hiện tại không phát hiện?
- Có lớp input, trạng thái hoặc role nào bị bỏ sót?
- Có thể tạo regression test ổn định không?
- Có nên bổ sung checklist hoặc rule tĩnh?
- Cùng cơ chế lỗi có xuất hiện ở feature khác không?

Không chỉ sao chép bước tái hiện cũ. Hãy xác định cơ chế gốc và các biến thể có khả năng gây lỗi tương tự.

## 5. So sánh ba góc nhìn

| Tiêu chí | Hành vi bên ngoài (black-box) | Cấu trúc mã (white-box) | Kinh nghiệm (experience-based) |
| --- | --- | --- | --- |
| Căn cứ chính | Requirement, contract, business model | Source, control/data flow, architecture | Kinh nghiệm, incident, heuristic, exploratory |
| Câu hỏi | Hệ thống có làm đúng điều được yêu cầu? | Những đường code/điều kiện nào cần được thực thi? | Điều gì dễ bị bỏ sót hoặc có thể hỏng trong thực tế? |
| Kỹ thuật | Equivalence, boundary, decision table, state transition, use case, pairwise | Statement, branch, condition, path, data-flow, exception | Error guessing, checklist, exploratory, tours |
| Thời điểm thường dùng | Từ yêu cầu tới system/acceptance | Khi có code hoặc cấu trúc đủ để phân tích | Xuyên suốt, nhất là khi có bất định |
| Điểm mạnh | Bám hành vi và nhu cầu; không phụ thuộc implementation | Phát hiện nhánh/đường chưa được chạy và lỗi cấu trúc | Linh hoạt, tận dụng tri thức ngầm và lịch sử lỗi |
| Giới hạn | Có thể bỏ sót đường code chưa được mô tả; requirement có thể thiếu | Có thể kiểm tra code nhưng bỏ qua mục đích nghiệp vụ; coverage không chứng minh đúng | Khó lặp lại nếu ghi chép kém; phụ thuộc kỹ năng |
| Bằng chứng | Expected từ specification và actual quan sát | Coverage, assertion, data-flow và kết quả thực thi | Notes, evidence, defect, test idea được xác minh |

Không có góc nhìn nào tự nó hoàn chỉnh. Black-box giúp biết hành vi cần đạt; white-box cho biết code đã đi qua những cấu trúc nào; kinh nghiệm giúp đặt câu hỏi mà specification hoặc code coverage chưa gợi ra.

## 6. Ví dụ xuyên suốt: thiết kế kiểm thử cho đăng ký lớp học

### 6.1. Bối cảnh nghiệp vụ

Một nền tảng học trực tuyến có chức năng đăng ký lớp. Các quy tắc đã được chủ sản phẩm xác nhận:

1. Chỉ tài khoản ACTIVE có quyền học trong kỳ hiện tại được đăng ký.
2. Lớp phải ở trạng thái OPEN và còn chỗ.
3. Một học viên không thể có hai registration CONFIRMED cho cùng một lớp.
4. Khi còn đúng một chỗ, chỉ một trong các yêu cầu đồng thời có thể được xác nhận.
5. Nếu request bị timeout sau khi server đã xử lý, retry với cùng idempotency key không tạo đăng ký trùng.
6. Học viên chỉ xem đăng ký của mình; giảng viên chỉ xem danh sách lớp được phân công.
7. Kết quả cuối phải được hiển thị rõ và có thể truy vấn lại.

Giả sử lớp L-101 có capacity 30, đang có 29 học viên CONFIRMED. Học viên A và B đều ACTIVE, chưa đăng ký lớp này. Đây là tình huống rủi ro cao vì hai request có thể tranh chỗ cuối.

### 6.2. Góc nhìn hành vi bên ngoài

Từ specification, nhóm thiết kế các lớp và điều kiện:

| Kỹ thuật | Test idea | Expected |
| --- | --- | --- |
| Equivalence partitioning | Học viên ACTIVE, lớp OPEN, còn chỗ | Đăng ký có thể được xác nhận |
| Equivalence partitioning | Tài khoản SUSPENDED | Từ chối, không tạo registration |
| Boundary value | Capacity còn 1 chỗ | Một đăng ký mới có thể thành công |
| Boundary value | Capacity còn 0 chỗ | Từ chối |
| Decision table | Lớp CLOSED nhưng còn chỗ | Từ chối vì trạng thái lớp |
| State transition | NOT_REGISTERED → PENDING → CONFIRMED | Chuyển trạng thái hợp lệ |
| State transition | CONFIRMED → CONFIRMED qua request lặp | Không tạo bản ghi trùng |
| Use case | Học viên đăng ký và xem lại kết quả | Kết quả và trạng thái nhất quán |

Các ca black-box không cần biết hệ thống dùng SQL lock, optimistic concurrency hay queue. Expected được xác định từ hợp đồng và quy tắc nghiệp vụ.

### 6.3. Góc nhìn cấu trúc mã

Giả sử code có logic khái quát:

~~~python
def register(student, course, idempotency_key):
    if not student.active:
        return "REJECTED"
    if course.status != "OPEN":
        return "REJECTED"
    if course.confirmed_count >= course.capacity:
        return "FULL"
    if already_registered(student.id, course.id):
        return "DUPLICATE"
    create_registration(student.id, course.id, idempotency_key)
    return "CONFIRMED"
~~~

Từ cấu trúc này, người kiểm thử nhận ra các nhánh:

- Tài khoản không active.
- Lớp không OPEN.
- Lớp đã đầy.
- Học viên đã đăng ký.
- Tạo registration thành công.

Có thể thiết kế unit/component tests để mỗi nhánh được thực thi và assertion xác minh kết quả. Nhưng code trên còn một câu hỏi quan trọng: kiểm tra confirmed_count và tạo registration có nằm trong một thao tác nguyên tử không? Hai request có thể cùng đọc 29 rồi cùng tạo bản ghi thứ 30 và 31.

White-box review vì thế gợi ý concurrency test và kiểm tra cơ chế khóa/constraint. Một test chỉ đạt branch coverage vẫn có thể không phát hiện race condition nếu mọi lần chạy tuần tự.

### 6.4. Góc nhìn kinh nghiệm

Từ incident ở các hệ thống tương tự, người kiểm thử có thể đề xuất:

- Người dùng nhấn nút hai lần do giao diện phản hồi chậm.
- Người dùng mở hai tab và gửi cùng lúc.
- Request đầu đã ghi dữ liệu nhưng response bị mất; client retry.
- Hai học viên tranh chỗ cuối.
- Giảng viên thay đổi trạng thái lớp trong khi học viên đang gửi request.
- Session hết hạn giữa lúc thao tác.
- Cache hiển thị còn chỗ dù database đã đầy.
- Job thông báo chạy trễ hoặc gửi lặp.

Những ý tưởng này cần được chuyển thành condition có tiền điều kiện, bước thực hiện và expected. Không ghi chung “thử các tình huống bất thường”.

### 6.5. Kết hợp thành test set có mục tiêu

| ID | Góc nhìn chính | Condition | Mục tiêu bằng chứng |
| --- | --- | --- | --- |
| TC-REG-01 | Black-box | A đăng ký lớp OPEN còn chỗ | Hành vi nghiệp vụ đúng |
| TC-REG-02 | Black-box | Lớp vừa đầy | Boundary và từ chối đúng |
| TC-REG-03 | White-box | Mỗi nhánh kiểm tra điều kiện được thực thi | Branch coverage và assertion |
| TC-REG-04 | Experience-based | Nhấn đăng ký hai lần | Phát hiện duplicate do thao tác lặp |
| TC-REG-05 | Experience-based + black-box | Hai học viên tranh chỗ cuối | Capacity không vượt giới hạn |
| TC-REG-06 | Experience-based + white-box | Mất response sau commit rồi retry | Idempotency và phục hồi |
| TC-REG-07 | Black-box | Học viên xem registration của người khác | Authorization đúng |
| TC-REG-08 | White-box + black-box | Database insert lỗi sau khi kiểm tra chỗ | Rollback/consistency đúng |

Một ca có thể mang nhiều góc nhìn. Cột “góc nhìn chính” giúp biết test basis nổi bật, không cấm kết hợp.

### 6.6. Thiết kế ca tranh chỗ cuối

**Mục tiêu:** xác minh hai yêu cầu đồng thời không làm số đăng ký CONFIRMED vượt capacity.

**Tiền điều kiện:**

- Lớp L-101 có capacity 30 và 29 registration CONFIRMED.
- A và B ACTIVE, chưa đăng ký L-101.
- Hai tài khoản có session riêng.
- Môi trường test cho phép điều khiển thời điểm gửi request.

**Thực hiện:**

1. Chuẩn bị hai request đăng ký với hai idempotency key khác nhau.
2. Gửi gần như đồng thời qua hai client thử.
3. Thu response, request ID, trace và timestamp.
4. Đợi trạng thái cuối theo timeout đã định.
5. Đọc số registration CONFIRMED và quan hệ học viên/lớp từ nguồn dữ liệu thử có thẩm quyền.

**Expected:**

- Không quá một request được xác nhận thành công.
- Số registration CONFIRMED cuối cùng không vượt 30.
- Không có registration CONFIRMED trùng cho cùng một học viên/lớp.
- Request còn lại nhận kết quả từ chối hoặc trạng thái chờ theo hợp đồng.
- Không có side effect thừa như hai thông báo xác nhận cho một registration.

**Góc nhìn đóng góp:**

- Black-box: capacity và expected nghiệp vụ.
- White-box: transaction, lock, unique constraint, nhánh xử lý conflict.
- Experience-based: tranh chỗ cuối và timing race từng gây lỗi.

## 7. Từ ý tưởng tới test case có thể thực thi

Một test idea chưa phải test case. Cần chuyển nó thành cấu trúc đủ rõ để người khác chạy và đánh giá.

### 7.1. Mẫu test case

~~~text
Test Case ID:
Title:
Risk / Requirement:
Design perspective: Black-box / White-box / Experience-based / Combined
Technique:
Preconditions:
Test data:
Steps:
Expected result:
Oracle / source:
Evidence to collect:
Postconditions / cleanup:
Priority:
Automation candidate:
Limitations:
~~~

### 7.2. Ví dụ hoàn chỉnh

| Trường | Nội dung |
| --- | --- |
| ID | TC-REG-06 |
| Title | Retry sau khi response mất không tạo registration thứ hai |
| Risk/requirement | R-REG-05: một ý định đăng ký chỉ tạo một kết quả |
| Design perspective | Kết hợp black-box, white-box và experience-based |
| Technique | State transition, error guessing, data-flow/transaction review |
| Preconditions | A ACTIVE; L-101 OPEN còn chỗ; chưa có registration của A |
| Data | Idempotency key K-TEST-01; request payload cố định |
| Steps | Gửi request; mô phỏng mất response sau khi server commit; retry cùng key; truy vấn trạng thái cuối |
| Expected | Một registration; response retry trả kết quả nhất quán; không có side effect lặp |
| Oracle | Quy tắc idempotency và nguồn dữ liệu đăng ký |
| Evidence | Request ID, trace, registration ID, record count, event/outbox record |
| Cleanup | Thu hồi session và xóa fixture |
| Priority | Cao do nguy cơ dữ liệu trùng và sai capacity |
| Automation | Có thể tự động trong integration test với fault injection có kiểm soát |
| Limitations | Cần mô phỏng đúng điểm mất response; chưa bao phủ mọi lỗi mạng |

### 7.3. Expected phải độc lập

Không dùng hàm register() đang kiểm thử để xác định expected registration count. Expected phải đến từ quy tắc capacity/idempotency và dữ liệu fixture độc lập. Khi kiểm tra số bản ghi, dùng nguồn có thẩm quyền và query read-only hoặc API kiểm tra được phê duyệt.

## 8. Chọn góc nhìn theo câu hỏi và rủi ro

Không cần áp dụng cả ba góc nhìn ở cùng mức độ cho mọi tính năng. Hãy bắt đầu từ rủi ro và câu hỏi cần trả lời.

| Tình huống | Góc nhìn ưu tiên | Bổ sung |
| --- | --- | --- |
| Requirement mới có nhiều rule và boundary | Black-box | Experience-based để tìm ambiguity |
| Code thay đổi ở hàm tính toán quan trọng | White-box | Black-box với ví dụ nghiệp vụ độc lập |
| Incident do retry hoặc timeout | Experience-based | White-box xem luồng lỗi; black-box tạo regression |
| API phân quyền theo tenant | Black-box | White-box review enforcement point và experience-based với IDOR/BOLA ideas |
| Refactor cấu trúc nội bộ nhưng contract giữ nguyên | White-box | Black-box regression để bảo vệ hành vi |
| UI mới, người dùng chưa quen | Experience-based | Black-box theo acceptance criteria và usability observation |
| Xử lý concurrent update | White-box | Experience-based gợi ý timing; black-box xác minh invariant |
| Tích hợp dịch vụ ngoài | Black-box contract | White-box xem adapter; experience-based thử timeout, retry, rate limit |

### 8.1. Ưu tiên theo rủi ro

Có thể đánh giá rủi ro bằng cách xem:

- **Impact:** hậu quả nếu defect xảy ra.
- **Likelihood:** khả năng điều kiện xảy ra.
- **Exposure:** mức độ người dùng hoặc hệ thống có thể chạm tới.
- **Detectability:** khả năng phát hiện trước khi gây tác động.
- **Change risk:** mức thay đổi và lịch sử ổn định của thành phần.

Đây là các yếu tố để thảo luận và phân loại; nếu tổ chức dùng risk matrix hoặc scoring model thì cần theo đúng mô hình đã thống nhất. Không nên tự tạo một điểm số có vẻ chính xác nhưng thiếu dữ liệu.

Ví dụ:

| Rủi ro | Tác động | Góc nhìn thiết kế nên dùng |
| --- | --- | --- |
| Vượt capacity khi đăng ký đồng thời | Cao | Black-box invariant + white-box concurrency path + kinh nghiệm race |
| Nhãn nút hiển thị sai | Thấp/trung bình tùy tác động | Black-box UI + exploratory/user observation |
| Học viên xem bài người khác | Rất cao | Black-box authorization matrix + white-box policy enforcement + experience-based ID manipulation ideas |
| Hàm format ngày sai locale | Trung bình | Black-box locale/boundary + experience-based timezone cases |

### 8.2. Chi phí và khả năng tái sử dụng

Một test case có giá trị cao nếu nó bao phủ rủi ro quan trọng, có oracle rõ, ổn định và chi phí duy trì hợp lý. Không nên chọn test chỉ vì dễ tự động hóa hoặc dễ đạt coverage. Một exploratory session có thể tìm ra một defect nghiêm trọng; một unit test nhỏ có thể bảo vệ nhánh tính tiền; một E2E test có thể xác nhận hành trình cốt lõi. Mỗi loại có vị trí riêng.

## 9. Coverage: đo điều gì và không đo điều gì?

Từ ba góc nhìn, có nhiều dạng coverage khác nhau:

| Coverage | Câu hỏi | Nguồn |
| --- | --- | --- |
| Requirement coverage | Yêu cầu/acceptance criteria nào có test? | Requirement traceability |
| Risk coverage | Rủi ro nào có condition và bằng chứng? | Risk register, test plan |
| Input/partition coverage | Các phân vùng và giá trị biên nào đã thử? | Black-box design |
| State/transition coverage | Trạng thái và chuyển trạng thái nào đã đi qua? | State model |
| Decision/condition coverage | Nhánh và điều kiện code nào đã được thực thi? | White-box coverage tool |
| Data-flow coverage | Các định nghĩa/sử dụng dữ liệu nào đã được kiểm tra? | Data-flow analysis/test |
| Experience coverage | Những tour, charter, heuristic và lịch sử lỗi nào đã được xem xét? | Exploratory notes/checklist |

Không thể cộng các coverage này thành một phần trăm duy nhất nếu không có mô hình rõ. 100% branch coverage không có nghĩa mọi requirement đều được kiểm tra. 100% requirement mapping không có nghĩa code path và error handling đã được thực thi. Một checklist được đánh dấu đầy đủ không chứng minh mọi lỗi kinh nghiệm có thể dự đoán đã được tìm thấy.

### 9.1. Ma trận truy vết

| Risk/requirement | Black-box condition | White-box focus | Experience idea | Evidence/status |
| --- | --- | --- | --- | --- |
| Capacity không vượt 30 | Boundary 29/30/31; tranh chỗ cuối | Transaction/lock/unique constraint | Hai request đồng thời | Test run + DB state |
| Không đăng ký trùng | Duplicate request | Idempotency branch | Double-click, refresh, retry | Registration count |
| Không truy cập chéo lớp | Role/tenant matrix | Authorization enforcement path | Thay resource ID | API response + state |
| Lớp đóng không nhận đăng ký | State transition | Branch class.status | Đóng lớp giữa phiên | State/audit evidence |
| Lỗi database không làm sai trạng thái | Error response and invariant | Exception/rollback path | DB timeout sau kiểm tra chỗ | Trace + DB state |

Ma trận không chỉ ghi tên test. Nó nối lý do kiểm thử với cách thiết kế, nơi quan sát và bằng chứng thực tế. Khi risk thay đổi, nhóm có thể xác định condition cần thêm hoặc chạy lại.

## 10. Tổ chức test suite và tránh trùng lặp

### 10.1. Gom theo mục tiêu, không chỉ theo màn hình

Một suite có thể tổ chức theo:

- Nghiệp vụ: đăng ký lớp, nộp bài, chấm điểm.
- Rủi ro: quyền truy cập, tính toàn vẹn, retry, concurrency.
- Cấp độ: unit, component, integration, system, acceptance.
- Kỹ thuật: boundary, state transition, branch, exploratory.
- Điều kiện môi trường: browser, thiết bị, tải hoặc dependency.

Một test case có thể được gắn nhiều nhãn nhưng cần một định danh và nguồn quản lý rõ. Không tạo bản sao chỉ để xuất hiện trong nhiều suite nếu có thể tham chiếu.

### 10.2. Tránh test trùng lặp

Hai test không trùng chỉ vì chúng dùng cùng endpoint. Hãy so sánh:

- Condition và risk có giống nhau không?
- Dữ liệu và trạng thái có khác biệt quan trọng không?
- Oracle có kiểm tra cùng thuộc tính không?
- Có khác cấp độ hoặc nguồn evidence không?
- Một test có bảo vệ regression cụ thể mà test kia không có?

Nếu hai test thực sự kiểm tra cùng condition, cùng oracle và cùng phạm vi, cân nhắc hợp nhất hoặc giữ một test ở cấp phù hợp hơn. Nếu một test kiểm tra API contract và test khác kiểm tra UI journey, chúng có thể bổ sung nhau.

### 10.3. Test pyramid và vị trí của góc nhìn

Unit/component tests thường chạy nhanh và phù hợp với nhiều white-box condition. Integration/API tests phù hợp kiểm tra contract, transaction và quyền ở backend. System/E2E kiểm tra hành trình bên ngoài nhưng thường tốn thời gian và dễ phụ thuộc môi trường. Exploratory và usability testing cung cấp insight mà automation khó thay thế.

Không có tỷ lệ pyramid cố định cho mọi dự án. Hãy chọn tầng test theo rủi ro, khả năng cô lập oracle, tốc độ phản hồi và chi phí bảo trì.

## 11. Kết hợp thủ công và tự động trong thiết kế

### 11.1. Khi nào nên tự động hóa?

Phù hợp khi:

- Expected rõ và có thể kiểm tra máy móc.
- Test cần chạy thường xuyên hoặc trên nhiều build.
- Dữ liệu/fixture có thể tạo và cleanup an toàn.
- Kết quả ổn định và có thể tái hiện.
- Chi phí bảo trì thấp hơn giá trị lặp lại.

Ví dụ: boundary test capacity, kiểm tra trạng thái API, branch assertion, retry/idempotency trong integration test.

### 11.2. Khi nào nên kiểm thử thủ công hoặc khám phá?

Phù hợp khi:

- Requirement còn mơ hồ hoặc cần học về hành vi.
- Cần đánh giá thông điệp, khả năng hiểu và usability.
- Cần người kiểm thử điều chỉnh giả thuyết trong lúc khám phá.
- Tình huống phức tạp chưa có fixture hoặc oracle tự động ổn định.
- Cần quan sát cách người dùng thực hiện nhiệm vụ.

Ví dụ: exploratory tour cho học viên mới, đánh giá thông báo khi lớp vừa đầy, kiểm tra trải nghiệm trên thiết bị hỗ trợ.

### 11.3. Tự động hóa không thay thế tư duy thiết kế

Script chạy nhanh nhưng có thể:

- Dùng dữ liệu không đại diện.
- Chỉ kiểm tra status code.
- Có expected sao chép từ implementation.
- Không xác minh side effect.
- Bỏ qua rủi ro đã biết.
- Tạo false positive do timing.

Trước khi tự động hóa, cần xác định test basis, condition, oracle, evidence và cleanup. Nếu không, nhóm chỉ tự động hóa một chuỗi thao tác mà chưa biết nó chứng minh điều gì.

## 12. Những sai lầm thường gặp khi chọn góc nhìn

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng black-box | Có thể bỏ sót nhánh lỗi và đường code chưa được kích hoạt | Bổ sung white-box và error-path review |
| Chỉ dùng white-box | Code coverage cao nhưng sai yêu cầu hoặc trải nghiệm | Bắt đầu từ requirement và user behavior |
| Chỉ dựa vào kinh nghiệm | Test phụ thuộc cá nhân, khó lặp lại | Ghi charter, evidence và chuyển phát hiện thành case |
| Coi branch coverage là chất lượng | Nhánh đã chạy nhưng assertion có thể yếu | Kiểm tra oracle, expected và hậu trạng thái |
| Coi exploratory là ngẫu nhiên | Khó tái hiện và không rõ mục tiêu | Dùng charter, timebox, notes và debrief |
| Tạo quá nhiều tổ hợp | Suite chậm, khó bảo trì | Dùng equivalence, pairwise và risk-based selection |
| Không xem incident lịch sử | Lỗi cũ dễ tái diễn | Đưa defect/incident vào test ideas và regression |
| Chỉ kiểm tra happy path | Bỏ qua từ chối, timeout, retry và trạng thái lỗi | Thiết kế negative, boundary và exception paths |
| Viết test trước khi hiểu oracle | PASS/FAIL thiếu căn cứ | Làm rõ requirement, contract và nguồn dữ liệu |
| Chạy mọi thứ ở E2E | Chậm và khó định vị lỗi | Đưa condition xuống unit/component/API khi phù hợp |
| Đo coverage mà không ghi phạm vi | Phần trăm gây hiểu nhầm | Ghi tool, loại coverage, excluded code và build |

## 13. Bài tập thực hành: thiết kế kiểm thử cho đăng ký lớp

Một lớp học có capacity 20. Hiện có 19 học viên CONFIRMED. Hai học viên A và B đều ACTIVE, chưa đăng ký. Hệ thống cho phép đăng ký qua web và API. Quy tắc:

- Tài khoản ACTIVE mới được đăng ký.
- Lớp phải OPEN.
- Không vượt capacity.
- Một học viên không có hai registration CONFIRMED cho cùng lớp.
- Retry cùng idempotency key không tạo bản ghi thứ hai.
- Học viên không xem được registration của người khác.

### Câu hỏi

1. Nêu ba test idea từ hành vi bên ngoài.
2. Nêu ba test idea từ cấu trúc mã hoặc luồng xử lý.
3. Nêu ba test idea từ kinh nghiệm hoặc incident thường gặp.
4. Thiết kế một test case cho tình huống hai học viên tranh chỗ cuối.
5. Chỉ ra evidence cần thu và oracle phù hợp.
6. Giải thích vì sao 100% branch coverage chưa đủ chứng minh tính đúng đắn.

### Lời giải định hướng

**1. Hành vi bên ngoài:**

- Học viên ACTIVE đăng ký khi còn một chỗ.
- Tài khoản SUSPENDED bị từ chối.
- Lớp CLOSED không nhận đăng ký.

**2. Cấu trúc mã:**

- Thực thi nhánh account inactive.
- Thực thi nhánh class status không OPEN.
- Thực thi nhánh capacity đầy và nhánh tạo registration; review transaction/unique constraint.

**3. Kinh nghiệm:**

- Double-click nút đăng ký.
- Mất response sau khi server commit rồi retry.
- Hai tab hoặc hai client gửi đồng thời khi còn một chỗ.

**4. Test case tranh chỗ cuối:**

- Precondition: lớp OPEN, 19/20 CONFIRMED; A và B ACTIVE, chưa đăng ký.
- Action: gửi hai request gần đồng thời bằng session riêng.
- Expected: chỉ một request được xác nhận; số CONFIRMED cuối bằng 20; không có registration trùng; request còn lại nhận kết quả từ chối/chờ theo hợp đồng.
- Cleanup: xóa fixture hoặc reset lớp về trạng thái ban đầu.

**5. Evidence và oracle:**

- Oracle: capacity 20 và quy tắc một registration hợp lệ cho mỗi học viên/lớp.
- Evidence: request ID, response, trace, registration ID, số bản ghi và trạng thái cuối từ nguồn dữ liệu thử có thẩm quyền.
- Có thể thêm audit/event nếu nghiệp vụ yêu cầu.

**6. Branch coverage chưa đủ:** các nhánh có thể đã chạy tuần tự nhưng race condition chỉ xuất hiện khi hai request đồng thời. Coverage cũng không chứng minh expected đúng, quyền truy cập chéo được ngăn chặn hoặc side effect không lặp. Cần test concurrency, black-box invariant và kinh nghiệm retry.

## 14. Checklist thiết kế ca từ ba góc nhìn

### Hành vi bên ngoài

- [ ] Test basis có requirement, contract hoặc rule được duyệt?
- [ ] Đã phân vùng input hợp lệ/không hợp lệ?
- [ ] Đã xem giá trị biên và điều kiện kết hợp?
- [ ] Đã mô hình hóa state transition và luồng thay thế?
- [ ] Expected và oracle có thể kiểm chứng?

### Cấu trúc mã

- [ ] Đã xem nhánh, điều kiện và đường lỗi có rủi ro?
- [ ] Có test cho exception, rollback, retry và cleanup?
- [ ] Coverage metric được hiểu đúng và ghi phạm vi?
- [ ] Có assertion kiểm tra kết quả chứ không chỉ thực thi code?
- [ ] Đã xem luồng dữ liệu và điểm thực thi quyền quan trọng?

### Kinh nghiệm

- [ ] Đã xem defect/incident lịch sử và phản hồi người dùng?
- [ ] Có error guessing dựa trên cơ chế lỗi có thể giải thích?
- [ ] Exploratory session có charter, timebox, notes và debrief?
- [ ] Checklist/tour phản ánh rủi ro của sản phẩm?
- [ ] Phát hiện quan trọng được chuyển thành test case hoặc regression?

### Kết hợp và quản lý coverage

- [ ] Ba góc nhìn bổ sung nhau theo rủi ro?
- [ ] Không nhầm góc nhìn thiết kế với cấp độ hoặc cách thực thi?
- [ ] Test case có ID, condition, data, expected, oracle và evidence?
- [ ] Có truy vết requirement/risk tới test và verdict?
- [ ] Không dùng số lượng test hoặc một tỷ lệ coverage làm bằng chứng duy nhất?
- [ ] Có ghi rõ rủi ro và phạm vi chưa được kiểm tra?

**Ghi nhớ:** thiết kế từ hành vi bên ngoài giúp xác định hệ thống phải làm gì; thiết kế từ cấu trúc mã giúp tìm những nhánh, điều kiện và đường dữ liệu cần kiểm tra; thiết kế từ kinh nghiệm giúp đặt câu hỏi về lỗi thực tế và tình huống dễ bị bỏ sót. Hãy kết hợp ba góc nhìn theo rủi ro, chuyển test idea thành condition có oracle và evidence rõ ràng, rồi truy vết kết quả tới yêu cầu và defect. Test suite có giá trị khi nó giải thích được **vì sao chọn ca, ca chứng minh điều gì và phần nào vẫn chưa được bao phủ**.
