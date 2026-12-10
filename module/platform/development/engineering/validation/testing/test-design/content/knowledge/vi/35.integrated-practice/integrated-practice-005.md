# Thiết kế test cho biểu thức logic và giải thích mức bao phủ

## Mục tiêu và phạm vi

Nhiều yêu cầu nghiệp vụ được biểu diễn bằng một biểu thức logic gồm nhiều điều kiện kết hợp AND, OR và NOT. Ví dụ, một người dùng chỉ được đọc hồ sơ khi đã xác thực, tài khoản còn hoạt động và người đó là chủ hồ sơ hoặc có quyền quản trị trong phạm vi tài nguyên. Nếu chỉ kiểm tra một trường hợp được phép và một trường hợp bị từ chối, nhóm có thể bỏ sót lỗi ở từng điều kiện, lỗi đặt ngoặc, lỗi đảo dấu hoặc nhánh logic không được kích hoạt.

Thiết kế test cho biểu thức logic cần làm rõ ba điều: mỗi điều kiện nguyên tử có ý nghĩa gì, toàn bộ biểu thức quyết định kết quả ra sao, và mức bao phủ nào được yêu cầu. Truth table giúp nhìn thấy kết quả của các tổ hợp điều kiện. Condition coverage kiểm tra từng điều kiện nhận cả giá trị đúng và sai. Decision coverage kiểm tra kết quả tổng thể có cả true và false. Modified Condition/Decision Coverage (MC/DC) kiểm tra từng điều kiện có thể làm thay đổi kết quả quyết định một cách độc lập khi các điều kiện còn lại được giữ phù hợp.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học hướng dẫn chuyển yêu cầu nghiệp vụ thành biểu thức logic rõ ràng, tạo test vector, chọn tiêu chí bao phủ, xây dựng test case có input và expected result, rồi giải thích bằng chứng và giới hạn của bộ test. Trọng tâm là thiết kế có chủ đích: mỗi test phải chứng minh một điều kiện hoặc rủi ro cụ thể; báo cáo phải nêu chính xác coverage objective và mẫu số được dùng.

Sau bài học, người học có thể:

- Tách một business rule thành điều kiện nguyên tử và biểu thức quyết định.
- Xác định ý nghĩa, miền giá trị và quan hệ phụ thuộc giữa các điều kiện.
- Dùng dấu ngoặc và truth table để tránh hiểu sai thứ tự ưu tiên logic.
- Phân biệt condition, decision, condition/decision, MC/DC và multiple-condition coverage.
- Chọn test vector theo tiêu chí bao phủ đã thống nhất.
- Giải thích vì sao từng test được chọn và điều kiện nào nó làm thay đổi kết quả.
- Xử lý short-circuit evaluation, điều kiện không thể xảy ra và dữ liệu phụ thuộc.
- Viết expected result cho cả response, state, side effect và bảo mật dữ liệu.
- Bổ sung test theo rủi ro ngoài bộ test logic tối thiểu.
- Phân biệt coverage thiết kế với coverage thực thi.
- Báo cáo coverage có mẫu số, bằng chứng và giới hạn rõ ràng.

## 1. Biểu thức logic trong yêu cầu và mã nguồn

### 1.1. Từ câu nghiệp vụ đến quyết định

Một câu như “người dùng được phép đọc hồ sơ nếu đã đăng nhập, tài khoản đang hoạt động và là chủ hồ sơ hoặc được cấp quyền quản trị trong phạm vi” chứa nhiều điều kiện. Nếu không tách rõ, hai người có thể hiểu khác nhau về phạm vi của từ “hoặc”.

Viết lại thành biểu thức có ngoặc:

~~~text
ALLOW = AUTHENTICATED
        AND ACCOUNT_ACTIVE
        AND (RESOURCE_OWNER OR ADMIN_GRANTED_IN_SCOPE)
~~~

Dấu ngoặc có ý nghĩa nghiệp vụ: quyền sở hữu hoặc quyền quản trị là hai cách thay thế nhau để đáp ứng điều kiện truy cập tài nguyên. Cả hai cách đều phải đi cùng xác thực và trạng thái tài khoản hợp lệ.

### 1.2. Xác định điều kiện nguyên tử

Một điều kiện nguyên tử là mệnh đề có thể đánh giá đúng hoặc sai trong một lần ra quyết định. Với ví dụ trên:

| Ký hiệu | Điều kiện | Giá trị TRUE khi |
|---|---|---|
| A | AUTHENTICATED | Request có danh tính đã được xác thực hợp lệ |
| B | ACCOUNT_ACTIVE | Tài khoản của danh tính đó đang hoạt động |
| C | RESOURCE_OWNER | Danh tính là chủ sở hữu hồ sơ được yêu cầu |
| D | ADMIN_GRANTED_IN_SCOPE | Danh tính có quyền quản trị được cấp và quyền đó bao phủ hồ sơ này |

Biểu thức trở thành:

~~~text
ALLOW = A AND B AND (C OR D)
~~~

Định nghĩa điều kiện cần cụ thể. Ví dụ, D không chỉ có nghĩa “người dùng có role ADMIN”; nó phải bao gồm cả việc grant còn hiệu lực và resource nằm trong scope. Nếu chỉ kiểm tra role mà bỏ qua scope, biểu thức sẽ không còn phản ánh đúng rule bảo mật.

### 1.3. Condition và decision

- **Condition** là một mệnh đề thành phần như A, B, C hoặc D.
- **Decision** là kết quả của toàn bộ biểu thức, ở đây là ALLOW.
- **Decision outcome** là TRUE hoặc FALSE.
- **Test vector** là một tổ hợp giá trị được gán cho các condition.
- **Expected result** là kết quả mong đợi khi áp dụng biểu thức cùng các hậu điều kiện nghiệp vụ.

Một test vector có thể làm decision FALSE vì nhiều lý do. Để chứng minh một condition có ảnh hưởng độc lập, cần chọn các vector sao cho khi thay đổi condition đó, các condition khác giữ nguyên và decision đổi theo.

### 1.4. Chuẩn hóa trước khi thiết kế test

Trước khi lập bảng chân trị, cần xác nhận:
- Tên và ý nghĩa từng condition.
- Kiểu dữ liệu và miền giá trị.
- Giá trị mặc định khi thiếu dữ liệu.
- Cách xử lý NULL, unknown hoặc lỗi truy vấn.
- Các condition có phụ thuộc lẫn nhau không.
- Có condition nào không thể cùng TRUE không.
- Biểu thức có dùng short-circuit không.
- Quy tắc được áp dụng ở client, service, database hay nhiều lớp.

Không biến một giá trị không xác định thành TRUE theo mặc định. Với authorization, lỗi đọc quyền hoặc dữ liệu không đầy đủ thường phải xử lý theo nguyên tắc deny by default, nhưng expected result chính xác vẫn cần lấy từ security requirement và contract.

## 2. Thứ tự ưu tiên và dấu ngoặc

### 2.1. AND, OR và NOT

Trong nhiều ngôn ngữ, NOT có độ ưu tiên cao hơn AND, và AND cao hơn OR. Tuy nhiên, không nên dựa vào trí nhớ về precedence khi mô tả business rule. Dùng ngoặc để biểu đạt ý nghĩa rõ ràng.

Hai biểu thức sau không tương đương:

~~~text
A AND B OR C
(A AND B) OR C
A AND (B OR C)
~~~

Theo quy tắc precedence thông dụng, biểu thức đầu thường được hiểu là (A AND B) OR C. Nhưng nếu business rule muốn A là điều kiện bắt buộc cho cả B và C thì phải viết A AND (B OR C).

### 2.2. Ví dụ lỗi do thiếu ngoặc

Yêu cầu: chỉ người đã xác thực và còn hoạt động mới được truy cập; sau đó phải là chủ hồ sơ hoặc admin trong scope.

Biểu thức đúng:

~~~text
A AND B AND (C OR D)
~~~

Biểu thức dễ viết sai:

~~~text
A AND B AND C OR D
~~~

Biểu thức sai cho phép D làm toàn bộ decision TRUE ngay cả khi A hoặc B là FALSE, tùy theo precedence. Đây là lỗi authorization có thể dẫn đến truy cập trái phép. Một test chỉ dùng A=B=C=D=TRUE sẽ không phát hiện được lỗi này vì cả biểu thức đúng và sai đều trả TRUE.

### 2.3. Test cho precedence

Nên chọn các vector phân biệt hai cách đặt ngoặc:
- A=FALSE, B=TRUE, C=FALSE, D=TRUE.
- A=TRUE, B=FALSE, C=FALSE, D=TRUE.
- A=TRUE, B=TRUE, C=FALSE, D=TRUE.
- A=TRUE, B=TRUE, C=TRUE, D=FALSE.

Các vector này giúp xác định liệu điều kiện D có bị dùng để bỏ qua A hoặc B hay không. Expected result phải dựa trên biểu thức đã được business/security owner xác nhận.

## 3. Xây dựng truth table

### 3.1. Truth table là gì?

Truth table liệt kê các tổ hợp TRUE/FALSE của condition và kết quả decision tương ứng. Với n condition độc lập, có tối đa 2^n tổ hợp. Bảng giúp:
- Kiểm tra logic có khớp requirement.
- Nhận diện tổ hợp cho phép và từ chối.
- Tìm điều kiện có thể bị che khuất bởi điều kiện khác.
- Chọn test vector theo coverage criteria.
- Phát hiện rule thiếu trường hợp hoặc có mâu thuẫn.

Truth table không tự chứng minh rằng dữ liệu thực tế có thể tạo ra mọi tổ hợp. Cần kiểm tra constraint nghiệp vụ và trạng thái hệ thống.

### 3.2. Truth table cho biểu thức mẫu

Biểu thức:

~~~text
ALLOW = A AND B AND (C OR D)
~~~

| A | B | C | D | ALLOW |
|---:|---:|---:|---:|---|
| F | F | F | F | F |
| F | F | F | T | F |
| F | F | T | F | F |
| F | F | T | T | F |
| F | T | F | F | F |
| F | T | F | T | F |
| F | T | T | F | F |
| F | T | T | T | F |
| T | F | F | F | F |
| T | F | F | T | F |
| T | F | T | F | F |
| T | F | T | T | F |
| T | T | F | F | F |
| T | T | F | T | T |
| T | T | T | F | T |
| T | T | T | T | T |

Chỉ có ba tổ hợp cho phép: A và B đều TRUE, đồng thời C hoặc D ít nhất một điều kiện TRUE. Mọi tổ hợp khác phải bị từ chối theo rule đã mô tả.

### 3.3. Đọc bảng theo từng lớp

Có thể phân nhóm kết quả:
- A=FALSE: luôn DENY, bất kể B, C, D.
- A=TRUE và B=FALSE: luôn DENY, bất kể C, D.
- A=TRUE, B=TRUE, C=FALSE, D=FALSE: DENY.
- A=TRUE, B=TRUE, C=FALSE, D=TRUE: ALLOW.
- A=TRUE, B=TRUE, C=TRUE: ALLOW dù D TRUE hay FALSE.

Cách đọc theo nhóm giúp nhận ra điều kiện bắt buộc và điều kiện thay thế. Nó cũng giúp chọn test có khả năng phân biệt các lỗi logic.

### 3.4. Truth table không phải lúc nào cũng là test suite

Với 4 condition độc lập, 16 dòng có thể quản lý được. Với 12 condition, có tới 4.096 tổ hợp. Nếu điều kiện có constraint hoặc nhiều giá trị, số tổ hợp có thể lớn hơn nữa. Không phải mọi tổ hợp đều cần chạy trong mọi test level.

Hãy dùng truth table để hiểu logic, sau đó chọn tập test theo coverage criterion, risk, feasibility và cost. Ghi rõ những tổ hợp chưa kiểm tra và lý do.

## 4. Các tiêu chí coverage cho biểu thức logic

### 4.1. Condition coverage

Condition coverage yêu cầu mỗi condition nguyên tử được đánh giá TRUE ít nhất một lần và FALSE ít nhất một lần trong tập test.

~~~text
Condition coverage =
  Số condition đã có cả TRUE và FALSE
  / Tổng số condition trong biểu thức
  x 100%
~~~

Với A, B, C, D, mỗi condition cần được thể hiện ở cả hai giá trị. Condition coverage không yêu cầu decision tổng thể phải đổi kết quả khi condition đổi.

### 4.2. Decision coverage

Decision coverage yêu cầu toàn bộ decision có kết quả TRUE ít nhất một lần và FALSE ít nhất một lần.

~~~text
Decision coverage =
  Số decision đã có cả TRUE và FALSE
  / Tổng số decision trong phạm vi
  x 100%
~~~

Một decision có nhiều condition vẫn chỉ là một decision. Đạt decision coverage không có nghĩa từng condition đã được kiểm tra cả TRUE lẫn FALSE.

### 4.3. Condition/decision coverage

Condition/decision coverage kết hợp hai mục tiêu:
- Mỗi condition có cả TRUE và FALSE.
- Mỗi decision có cả TRUE và FALSE.

Tiêu chí này mạnh hơn chỉ condition coverage hoặc chỉ decision coverage, nhưng chưa đảm bảo mỗi condition độc lập làm thay đổi decision. Một condition có thể thay đổi mà kết quả tổng thể vẫn bị condition khác che.

### 4.4. Modified Condition/Decision Coverage (MC/DC)

MC/DC yêu cầu chứng minh mỗi condition nguyên tử có thể độc lập ảnh hưởng đến kết quả decision. Với mỗi condition:
- Có một cặp test mà giá trị condition đó thay đổi.
- Các condition còn lại được giữ cùng giá trị theo phương pháp MC/DC được chọn.
- Kết quả decision thay đổi giữa hai test.

MC/DC thường được dùng trong những hệ thống có yêu cầu assurance cao. Cần thống nhất phương pháp áp dụng, cách xử lý short-circuit và tiêu chuẩn ngành liên quan.

### 4.5. Multiple-condition coverage

Multiple-condition coverage yêu cầu kiểm tra mọi tổ hợp TRUE/FALSE của các condition. Với n condition độc lập, cần tối đa 2^n tổ hợp.

Đây là tiêu chí mạnh về tổ hợp logic nhưng chi phí tăng theo hàm mũ. Nó có thể không thực tế với biểu thức lớn, và các tổ hợp không khả thi cần được xử lý có căn cứ.

### 4.6. So sánh các tiêu chí

| Tiêu chí | Mục tiêu | Điều không được đảm bảo |
|---|---|---|
| Condition coverage | Mỗi condition TRUE và FALSE | Decision đổi kết quả |
| Decision coverage | Decision TRUE và FALSE | Mỗi condition có cả hai giá trị |
| Condition/decision | Bao phủ cả condition và decision | Tính độc lập của từng condition |
| MC/DC | Mỗi condition độc lập ảnh hưởng decision | Mọi tổ hợp condition |
| Multiple-condition | Mọi tổ hợp condition | Tính khả thi nghiệp vụ nếu constraint chưa xét |

Không dùng từ “100% logic coverage” nếu không nói rõ tiêu chí. Cùng một tập test có thể đạt 100% decision coverage nhưng chưa đạt MC/DC.

### 4.7. Branch coverage và path coverage

Branch coverage thường kiểm tra các nhánh điều khiển đi ra từ decision trong code. Với một decision nhị phân, nó thường tương ứng việc đi qua cả nhánh TRUE và FALSE, nhưng cách công cụ tính có thể phụ thuộc cấu trúc code.

Path coverage kiểm tra các đường đi qua nhiều decision hoặc vòng lặp. Số path có thể tăng rất nhanh, đặc biệt khi có loop. Không đồng nhất branch coverage, decision coverage và path coverage; báo cáo theo đúng metric của công cụ và mục tiêu test.

## 5. Chọn test vector theo MC/DC

### 5.1. Bộ test vector tối thiểu cho biểu thức mẫu

Biểu thức:

~~~text
ALLOW = A AND B AND (C OR D)
~~~

Một tập năm vector có thể chứng minh unique-cause MC/DC trên mô hình logic:

| Test | A | B | C | D | ALLOW | Condition được chứng minh |
|---|---:|---:|---:|---:|---|---|
| T1 | T | T | T | F | T | Baseline cho A, B, C |
| T2 | F | T | T | F | F | A: T1 so với T2 |
| T3 | T | F | T | F | F | B: T1 so với T3 |
| T4 | T | T | F | F | F | C: T1 so với T4 |
| T5 | T | T | F | T | T | D: T4 so với T5 |

Giải thích từng cặp:
- **A:** T1 và T2 chỉ thay A; decision đổi TRUE thành FALSE.
- **B:** T1 và T3 chỉ thay B; decision đổi TRUE thành FALSE.
- **C:** T1 và T4 chỉ thay C; decision đổi TRUE thành FALSE.
- **D:** T4 và T5 chỉ thay D; decision đổi FALSE thành TRUE.

Bộ này đồng thời có condition coverage và decision coverage. Nó dùng năm test thay vì liệt kê cả 16 tổ hợp, nhưng chỉ đạt mục tiêu logic đã mô tả; chưa phải bằng chứng cho mọi failure mode của hệ thống phân quyền.

### 5.2. Vì sao mỗi vector được chọn?

- T1 chứng minh một trường hợp hợp lệ qua nhánh chủ sở hữu.
- T2 cô lập điều kiện xác thực.
- T3 cô lập trạng thái hoạt động của tài khoản.
- T4 chứng minh khi không phải chủ sở hữu và không có admin grant thì bị từ chối.
- T5 chứng minh admin grant trong scope có thể thay thế quyền sở hữu.

Nếu bỏ T4, khó chứng minh D độc lập làm đổi decision vì cần một cặp có C=FALSE. Nếu bỏ T5, không có trường hợp decision được cho phép thông qua nhánh admin.

### 5.3. Unique-cause và masking MC/DC

Trong unique-cause MC/DC, một cặp test thay đổi đúng một condition, các condition khác giữ nguyên và decision phải đổi. Với một số biểu thức hoặc constraint, có thể không tạo được cặp như vậy.

Masking MC/DC cho phép xem xét trường hợp một condition khác bị che khuất về mặt logic, theo quy tắc của phương pháp được áp dụng. Đây là kỹ thuật cần hiểu và ghi rõ, không phải lý do để tùy tiện thay đổi nhiều condition trong một cặp test.

Nếu tiêu chuẩn hoặc công cụ yêu cầu một biến thể MC/DC cụ thể, hãy dùng đúng định nghĩa đó và lưu evidence của từng cặp condition.

### 5.4. Short-circuit evaluation

Trong biểu thức A AND B AND (C OR D), ngôn ngữ có thể dừng đánh giá khi A=FALSE hoặc B=FALSE. Vì vậy:
- Giá trị test data được gán cho B, C, D có thể tồn tại nhưng code không thực sự evaluate các condition đó.
- Condition coverage theo source instrumentation có thể khác với việc chỉ liệt kê các giá trị trong truth table.
- Công cụ MC/DC có thể cần ghi nhận điều kiện được đánh giá và điều kiện bị short-circuit.
- Cần xác định coverage objective là logic-level hay source-code-level.

Không tuyên bố đạt MC/DC của source chỉ bằng cách nhìn bảng vector. Hãy kiểm tra báo cáo instrumentation và phương pháp được tổ chức chấp nhận.

## 6. Chuyển test vector thành test case thực thi được

### 6.1. Chuẩn bị dữ liệu theo condition

Mỗi condition cần có fixture hoặc cách thiết lập rõ:
- A: token hợp lệ hoặc request không có token.
- B: account active hoặc inactive.
- C: hồ sơ thuộc user hoặc thuộc user khác.
- D: admin grant hợp lệ bao phủ resource hoặc không có grant/ngoài scope.

Không chỉ đổi một boolean trong mock nếu mục tiêu là xác minh behavior qua boundary thật. Test unit có thể dùng stub để kiểm tra logic; integration/security test cần xác minh dữ liệu, grant và scope được hệ thống thực sự đọc.

### 6.2. Test case T1 — chủ sở hữu hợp lệ

| Trường | Nội dung |
|---|---|
| Test ID | TC-AUTH-LOGIC-001 |
| Vector | A=T, B=T, C=T, D=F |
| Precondition | User đã xác thực, account active, hồ sơ thuộc user |
| Action | Gửi request đọc hồ sơ |
| Expected decision | ALLOW |
| Expected response | Response thành công theo API contract |
| Expected state | Không thay đổi quyền hoặc trạng thái hồ sơ |
| Negative assertion | Không trả dữ liệu ngoài phạm vi hồ sơ được yêu cầu |
| Evidence | Request/response, user ID, resource owner và audit/trace phù hợp |

### 6.3. Test case T2 — chưa xác thực

| Trường | Nội dung |
|---|---|
| Test ID | TC-AUTH-LOGIC-002 |
| Vector | A=F, B=T, C=T, D=F |
| Precondition | Fixture user và resource hợp lệ; request không có credential hợp lệ |
| Action | Gửi request đọc hồ sơ |
| Expected decision | DENY |
| Expected response | Unauthorized hoặc lỗi theo contract |
| Expected state | Không tạo session hoặc access grant |
| Negative assertion | Không trả body chứa dữ liệu hồ sơ |
| Evidence | Response, access log và kiểm tra không rò rỉ dữ liệu |

### 6.4. Test case T3 — tài khoản không hoạt động

| Trường | Nội dung |
|---|---|
| Test ID | TC-AUTH-LOGIC-003 |
| Vector | A=T, B=F, C=T, D=F |
| Precondition | Có credential/session được tạo trước khi tài khoản bị vô hiệu hóa; account hiện inactive |
| Action | Dùng credential đó gửi request đọc hồ sơ |
| Expected decision | DENY |
| Expected response | Forbidden hoặc lỗi theo contract |
| Expected state | Không tạo quyền truy cập mới |
| Negative assertion | Quyền sở hữu hồ sơ không được dùng để vượt qua trạng thái inactive |
| Evidence | Account state, response và audit event |

Precondition này quan trọng: nếu hệ thống không thể tạo session cho inactive account, cần dùng token đã cấp trước khi vô hiệu hóa để xác minh server có kiểm tra trạng thái hiện tại hay không.

### 6.5. Test case T4 — không phải chủ sở hữu và không có admin grant

| Trường | Nội dung |
|---|---|
| Test ID | TC-AUTH-LOGIC-004 |
| Vector | A=T, B=T, C=F, D=F |
| Precondition | User active; hồ sơ thuộc user khác; không có admin grant |
| Action | Gửi request đọc hồ sơ |
| Expected decision | DENY |
| Expected response | Forbidden hoặc lỗi theo contract |
| Expected state | Không tạo read access hoặc side effect |
| Negative assertion | Không lộ dữ liệu qua response, cache hoặc log hiển thị cho caller |
| Evidence | Response, ownership fixture, permission lookup và audit |

### 6.6. Test case T5 — admin grant trong scope

| Trường | Nội dung |
|---|---|
| Test ID | TC-AUTH-LOGIC-005 |
| Vector | A=T, B=T, C=F, D=T |
| Precondition | User active; không sở hữu hồ sơ; admin grant còn hiệu lực và scope bao phủ hồ sơ |
| Action | Gửi request đọc hồ sơ |
| Expected decision | ALLOW |
| Expected response | Response thành công theo API contract |
| Expected state | Không thay đổi quyền hoặc ownership |
| Negative assertion | Chỉ dữ liệu thuộc scope được cấp mới được trả |
| Evidence | Grant ID, scope, resource ID, response và audit event |

### 6.7. Test vector cần có actual result

Bảng vector là cơ sở thiết kế. Khi thực thi, từng test cần ghi:
- Build và commit.
- Test case revision.
- Fixture/data version.
- Environment.
- Actual response và state.
- Verdict.
- Log, trace hoặc artifact.
- Thời điểm và execution ID.

Không đánh dấu PASS chỉ vì vector cho kết quả đúng trên giấy. PASS cần bằng chứng rằng implementation thực tế đáp ứng expected result.

## 7. Bổ sung test ngoài bộ MC/DC tối thiểu

### 7.1. Bộ MC/DC không bao phủ mọi rủi ro

Năm vector mẫu tập trung chứng minh ảnh hưởng độc lập của bốn condition. Chúng chưa bao phủ tất cả:
- Token hết hạn hoặc chữ ký sai.
- Account bị khóa giữa hai request.
- Admin grant hết hạn hoặc bị thu hồi.
- Resource chuyển tenant.
- Scope có wildcard hoặc phân cấp.
- Cache giữ permission cũ.
- Permission service timeout.
- Resource không tồn tại.
- Dữ liệu owner hoặc grant bị NULL.
- Race condition giữa revoke và read.
- Audit event bị thiếu.
- API version hoặc role mapping khác nhau.

Các trường hợp này cần test theo requirement, threat model và risk.

### 7.2. Negative test cho admin scope

D có thể được tạo từ nhiều điều kiện nội bộ, ví dụ:

~~~text
D = ADMIN_ROLE
    AND GRANT_ACTIVE
    AND RESOURCE_IN_SCOPE
~~~

Nếu D được tính như một condition tổng hợp trong biểu thức ngoài, MC/DC ở mức ngoài không chứng minh từng thành phần của D. Cần mở rộng biểu thức hoặc thiết kế test riêng cho:
- Không có admin role.
- Grant đã thu hồi.
- Grant hết hạn.
- Resource ngoài scope.
- Scope rỗng hoặc sai tenant.
- Quyền chỉ đọc so với quyền sửa.

Phân biệt coverage của biểu thức cấp cao với coverage của logic dùng để tính từng condition.

### 7.3. Default deny và lỗi dependency

Nếu permission lookup lỗi hoặc trả dữ liệu không xác định, hệ thống cần có expected behavior rõ. Với hệ thống phân quyền, thông thường không được cấp quyền chỉ vì dependency lỗi. Test cần kiểm tra:
- Timeout.
- Connection reset.
- Response không đúng schema.
- Grant record không tồn tại.
- Cache miss.
- Cache stale.
- Retry hoặc circuit breaker.
- Audit và alert.

Không đưa trạng thái unknown vào TRUE chỉ để tránh request thất bại.

### 7.4. State và concurrency

Logic có thể đúng khi mỗi request độc lập nhưng sai khi trạng thái thay đổi đồng thời. Ví dụ:
- Admin grant bị thu hồi cùng lúc request đọc bắt đầu.
- Account bị khóa sau khi token phát hành.
- Ownership chuyển sang user khác.
- Cache permission chưa invalidated.
- Hai request kiểm tra quyền và sử dụng tài nguyên ở hai thời điểm khác nhau.

Cần xác định điểm kiểm tra quyền có tính nhất quán với hành động sử dụng tài nguyên. Thiết kế test theo timing, event ordering và consistency requirement nếu rủi ro này thuộc scope.

## 8. Constraint và tổ hợp không thể xảy ra

### 8.1. Không phải mọi tổ hợp đều khả thi

Ví dụ:
- Nếu A=FALSE vì request không có identity, B và C có thể không xác định.
- Nếu account không tồn tại, không thể có ownership hợp lệ.
- Admin grant có thể chỉ được tạo cho account active.
- Một resource có thể chỉ thuộc một tenant tại một thời điểm.

Truth table logic vẫn có thể liệt kê mọi tổ hợp Boolean, nhưng test thực tế cần phân biệt:
- Tổ hợp hợp lệ và có thể tạo.
- Tổ hợp không hợp lệ do dữ liệu.
- Tổ hợp không thể xảy ra theo invariant.
- Tổ hợp unknown vì hệ thống không xác định được.

### 8.2. Ghi constraint rõ ràng

Mỗi constraint cần có:
- Mô tả.
- Nguồn requirement hoặc data model.
- Phạm vi áp dụng.
- Có thể kiểm chứng ở tầng nào.
- Các tổ hợp bị loại.
- Cách xử lý nếu dữ liệu vi phạm constraint.

Không loại tổ hợp chỉ vì khó tạo dữ liệu. Nếu tổ hợp đó có thể xuất hiện do corruption hoặc integration bug, nó có thể là một negative test có giá trị.

### 8.3. Unreachable combination và coverage report

Nếu một test vector không thể tạo:
- Ghi rõ lý do và bằng chứng.
- Xác định nó bị loại khỏi mẫu số nào.
- Đánh giá có cần test bằng fault injection hoặc lower-level fixture không.
- Không tự động tính nó như đã được bao phủ.

Một condition được giả định là unreachable nhưng chưa có bằng chứng có thể che một lỗi tích hợp.

## 9. Biểu thức có nhiều giá trị hơn Boolean

### 9.1. Ba trạng thái: TRUE, FALSE, UNKNOWN

Trong SQL hoặc hệ thống có nullable data, điều kiện có thể có UNKNOWN. Ví dụ account status chưa được đồng bộ hoặc permission lookup trả NULL. Khi đó, truth table Boolean hai giá trị không đủ.

Cần xác định:
- UNKNOWN có bị coi như FALSE không?
- Có trả lỗi kỹ thuật không?
- Có retry hoặc fallback không?
- Có ghi audit/metric không?
- Có thể cấp quyền trong trạng thái này không?

Với authorization, cách xử lý an toàn thường là deny khi không thể xác minh quyền, nhưng phải được thể hiện trong requirement và test oracle.

### 9.2. So sánh giá trị, ngưỡng và enum

Condition không phải lúc nào cũng là một boolean được lưu sẵn. Ví dụ:
- balance >= amount.
- retryCount < maxRetries.
- status IN (ACTIVE, PENDING).
- timestamp <= effectiveAt.
- region matches policyRegion.

Cần phân tích từng condition bằng equivalence partitioning và boundary value trước khi ghép thành biểu thức logic. Ví dụ với balance >= amount, kiểm tra amount nhỏ hơn, bằng và lớn hơn balance, cùng trường hợp null, precision và rounding nếu liên quan.

### 9.3. Kiểm tra NOT và double negation

Các biểu thức có NOT dễ bị đảo nghĩa:
- NOT ACCOUNT_LOCKED.
- ACCOUNT_STATUS != DISABLED.
- NOT (A OR B) tương đương NOT A AND NOT B theo De Morgan.
- NOT (A AND B) tương đương NOT A OR NOT B.

Khi refactor biểu thức, kiểm tra tương đương logic và giữ test phân biệt các trường hợp quan trọng. Không dựa vào việc code trông ngắn hơn để kết luận semantics không đổi.

## 10. Đơn giản hóa biểu thức và bảo toàn semantics

### 10.1. Refactor không được đổi behavior ngoài ý muốn

Một biểu thức có thể được rút gọn bằng luật đại số Boolean. Ví dụ:

~~~text
A AND (B OR C)
==
(A AND B) OR (A AND C)
~~~

Hai biểu thức tương đương trong logic Boolean hai giá trị. Tuy nhiên, nếu B hoặc C có side effect, exception, query hoặc giá trị UNKNOWN, hành vi thực thi có thể khác. Ngôn ngữ và runtime có thể áp dụng short-circuit theo thứ tự khác nhau.

### 10.2. Kiểm tra tương đương

Khi refactor:
1. Ghi biểu thức cũ và mới.
2. So sánh truth table trên miền Boolean.
3. Xét constraint và nullable semantics.
4. Xét side effect hoặc exception khi evaluate.
5. Chạy test regression theo coverage objective.
6. Lưu rationale và revision của logic.

Có thể dùng SAT/SMT solver hoặc property-based test để tìm counterexample cho hai biểu thức. Công cụ hỗ trợ tìm sai khác, nhưng người thiết kế vẫn phải xác định domain và semantics đúng.

### 10.3. Mutation testing cho biểu thức logic

Mutation testing tạo các biến thể lỗi có chủ đích, ví dụ:
- Đổi AND thành OR.
- Bỏ một condition.
- Đảo một condition.
- Bỏ hoặc thay dấu ngoặc.
- Thay >= thành >.
- Bỏ kiểm tra scope.

Nếu test suite không phát hiện một mutation có ý nghĩa, có thể bộ test chưa đủ nhạy với lỗi đó. Mutation score không thay coverage criteria và không tự chứng minh chất lượng toàn diện; cần xem mutant nào tương đương hoặc không khả thi.

## 11. Báo cáo coverage cho biểu thức logic

### 11.1. Nêu rõ phạm vi

Báo cáo cần ghi:
- Biểu thức và revision.
- Danh sách condition.
- Mức coverage yêu cầu.
- Test vector và test ID.
- Constraint hoặc tổ hợp bị loại.
- Source instrumentation/tool version nếu đo coverage code.
- Build và environment.
- Execution result.
- Các gap còn lại.

### 11.2. Ví dụ báo cáo

Với biểu thức A AND B AND (C OR D), bộ T1-T5 có thể được báo cáo ở mức logic design như sau:

| Chỉ số | Kết quả | Giải thích |
|---|---:|---|
| Số condition | 4 | A, B, C, D |
| Số vector được thiết kế | 5 | T1 đến T5 |
| Condition coverage theo vector | 100% | Mỗi condition có T và F |
| Decision coverage theo vector | 100% | ALLOW có T và F |
| Unique-cause MC/DC theo vector | 100% | Có cặp độc lập cho A, B, C, D |
| Multiple-condition coverage | Chưa đạt | Chỉ kiểm tra 5/16 tổ hợp |
| Execution coverage | Chưa xác định | Cần execution record |
| Pass rate | Chưa xác định | Cần verdict PASS/FAIL |

Các phần trăm trên chỉ mô tả thiết kế vector logic. Chúng không phải kết quả coverage instrumentation của source code và không phải tỷ lệ test đã thực thi.

### 11.3. Công thức và mẫu số

Có thể dùng:

~~~text
Condition coverage =
  Conditions có cả TRUE và FALSE / Tổng conditions

Decision coverage =
  Decisions có cả TRUE và FALSE / Tổng decisions

MC/DC coverage =
  Conditions có cặp test chứng minh ảnh hưởng độc lập
  / Tổng conditions thuộc decision

Multiple-condition coverage =
  Tổ hợp đã kiểm tra / Tổ hợp khả thi trong scope
~~~

Khi tính theo code, dùng định nghĩa của công cụ và tiêu chuẩn đã chọn. Khi tính theo thiết kế, dùng coverage objective đã xác định trước. Không trộn số test case, số vector, số condition và số execution instance thành một mẫu số.

### 11.4. Design coverage và execution coverage

Tách riêng:
- **Designed:** vector hoặc objective đã có test case.
- **Approved:** test design đã được review.
- **Ready:** dữ liệu và môi trường sẵn sàng.
- **Executed:** có execution attempt.
- **Verdict:** PASS hoặc FAIL.
- **Blocked/Skipped/Not run:** chưa có bằng chứng xác minh đầy đủ.

Một bộ test có 100% MC/DC được thiết kế nhưng chỉ chạy 60% test chưa cung cấp bằng chứng thực thi đầy đủ. Một bộ test đã chạy hết nhưng không đáp ứng tiêu chí MC/DC cũng chưa có design coverage theo mục tiêu đó.

## 12. Lỗi thường gặp khi thiết kế test cho biểu thức logic

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Không định nghĩa condition nguyên tử | Người viết test hiểu condition khác nhau | Viết predicate và miền giá trị rõ |
| Bỏ ngoặc trong business rule | Có thể thay đổi precedence và quyền truy cập | Dùng ngoặc tường minh |
| Chỉ test một trường hợp TRUE và một FALSE | Nhiều condition không được kiểm tra | Chọn coverage criterion |
| Gọi decision coverage là MC/DC | Phóng đại bằng chứng | Báo đúng tiêu chí và cặp độc lập |
| Đếm giá trị gán nhưng không xem short-circuit | Condition có thể không được evaluate | Kiểm tra instrumentation |
| Dùng truth table mà bỏ constraint | Test vector không thể tạo hoặc không có ý nghĩa | Ghi khả thi và invariant |
| Bỏ qua NULL/UNKNOWN | Hành vi khi thiếu dữ liệu không rõ | Xác định semantics ba trạng thái |
| Chỉ mock toàn bộ dependency | Không kiểm tra integration và data mapping | Bổ sung test boundary/integration |
| Chỉ kiểm tra response code | Có thể rò dữ liệu hoặc tạo side effect | Kiểm tra body, state và audit |
| Coi MC/DC là đủ cho security | Bỏ sót token, scope, cache, race và audit | Bổ sung risk/threat-based test |
| Chấp nhận mutation score như bằng chứng duy nhất | Có thể còn mutant tương đương hoặc gap ngoài logic | Review mutant và coverage khác |
| Sửa biểu thức nhưng không lưu revision | Không biết test chạy theo logic nào | Version expression và execution |
| Gộp design coverage với execution coverage | Báo cáo sai mức xác minh | Tách lifecycle và chỉ số |
| Không kiểm tra precedence khi refactor | Thay đổi behavior ngoài ý muốn | Truth table và regression test |

## 13. Quy trình thiết kế test cho biểu thức logic

1. **Thu thập nguồn:** xác định requirement, business rule, security policy hoặc code decision.
2. **Viết lại bằng ngôn ngữ rõ:** diễn đạt ai được phép/làm gì/trong điều kiện nào.
3. **Tách condition:** gán ID và định nghĩa TRUE/FALSE cho từng condition.
4. **Chuẩn hóa biểu thức:** dùng AND, OR, NOT và ngoặc tường minh.
5. **Xác định domain:** giá trị, nullability, boundary và nguồn dữ liệu của mỗi condition.
6. **Ghi constraint:** xác định tổ hợp hợp lệ, không hợp lệ và không thể xảy ra.
7. **Lập truth table:** tính decision cho các tổ hợp cần thiết.
8. **Chọn coverage criterion:** condition, decision, condition/decision, MC/DC hoặc multiple-condition.
9. **Chọn test vector:** giải thích mỗi vector bao phủ condition, decision hoặc cặp MC/DC nào.
10. **Tạo test case:** precondition, input, action, expected response, state và side effect.
11. **Bổ sung risk cases:** null, stale permission, timeout, expiry, race, tenant và scope.
12. **Review oracle:** xác nhận expected result độc lập và đúng requirement.
13. **Thực thi:** ghi build, environment, data, actual result và evidence.
14. **Đọc coverage report:** xác minh instrumentation và các condition được evaluate.
15. **Phân tích gap:** nêu tổ hợp chưa chạy, constraint, blocker và residual risk.
16. **Lưu traceability:** liên kết requirement revision, expression, test vector, test case và run.

## 14. Mẫu biểu dùng trong thực tế

### 14.1. Mẫu định nghĩa condition

| Field | Nội dung |
|---|---|
| Condition ID | COND-AUTH-01 |
| Symbol | A |
| Name | AUTHENTICATED |
| Definition | Request có identity đã xác thực |
| True when | Token hợp lệ theo policy |
| False when | Không có token hoặc token không hợp lệ |
| Unknown/error | Quy tắc xử lý khi identity provider lỗi |
| Source | Requirement/security rule |
| Data setup | Fixture hoặc request header |
| Related tests | Test ID |

### 14.2. Mẫu biểu thức quyết định

| Field | Nội dung |
|---|---|
| Decision ID | DEC-AUTH-01 |
| Business statement | Điều kiện cho phép đọc hồ sơ |
| Expression | A AND B AND (C OR D) |
| Condition IDs | A, B, C, D |
| Decision TRUE | Cho phép đọc trong scope |
| Decision FALSE | Từ chối truy cập |
| Null/unknown policy | Deny hoặc lỗi theo requirement |
| Constraints | Các tổ hợp không khả thi |
| Requirement revision | Revision nguồn |
| Reviewer | Người xác nhận semantics |

### 14.3. Mẫu test vector

| Vector ID | A | B | C | D | Expected decision | Coverage purpose |
|---|---:|---:|---:|---:|---|---|
| V1 | T | T | T | F | T | Baseline |
| V2 | F | T | T | F | F | A independent effect |
| V3 | T | F | T | F | F | B independent effect |
| V4 | T | T | F | F | F | C independent effect |
| V5 | T | T | F | T | T | D independent effect |

### 14.4. Mẫu test case

| Field | Nội dung |
|---|---|
| Test ID | TC-AUTH-LOGIC-001 |
| Decision ID | DEC-AUTH-01 |
| Vector ID | V1 |
| Requirement ID | REQ-AUTH-01 |
| Preconditions | User active, authenticated, resource owned |
| Input | Request và fixture |
| Action | Gửi request đọc hồ sơ |
| Expected decision | TRUE |
| Expected response | Theo API contract |
| Expected state | Không tạo side effect ngoài policy |
| Negative assertions | Không lộ dữ liệu ngoài scope |
| Evidence | Response, state, audit/trace |
| Design status | DRAFT/APPROVED/READY |
| Execution status | NOT RUN/PASS/FAIL/... |

### 14.5. Mẫu coverage summary

| Coverage item | Numerator | Denominator | Result |
|---|---:|---:|---:|
| Conditions có cả TRUE/FALSE | 4 | 4 | 100% |
| Decision có TRUE/FALSE | 1 | 1 | 100% |
| Conditions có MC/DC pair | 4 | 4 | 100% |
| Boolean combinations tested | 5 | 16 | 31,25% |
| Test case executed | Theo run | Test được chọn | Tính riêng |
| Test verdict PASS | Theo run | PASS + FAIL | Pass rate |

Ghi rõ đây là ví dụ thiết kế logic. Nếu constraint loại bỏ tổ hợp, denominator multiple-condition phải là số tổ hợp khả thi trong scope và danh sách bị loại phải có lý do.

## 15. Checklist trước khi bàn giao

### Logic và requirement

- [ ] Business rule có nguồn và revision.
- [ ] Condition nguyên tử có định nghĩa không nhập nhằng.
- [ ] TRUE/FALSE được mô tả theo dữ liệu quan sát được.
- [ ] Biểu thức có ngoặc và precedence rõ.
- [ ] NOT và các nhánh OR/AND được kiểm tra.
- [ ] NULL/UNKNOWN/error semantics được xác định.
- [ ] Constraint và tổ hợp không khả thi có căn cứ.
- [ ] Condition tổng hợp được phân rã khi có risk riêng.

### Test design và coverage

- [ ] Truth table được lập hoặc có cách phân tích tương đương.
- [ ] Coverage criterion được chọn và ghi tên chính xác.
- [ ] Condition coverage có cả TRUE/FALSE cho từng condition.
- [ ] Decision coverage có cả TRUE/FALSE.
- [ ] MC/DC có cặp test độc lập cho từng condition.
- [ ] Short-circuit được xem xét với instrumentation.
- [ ] Test vector có mục đích coverage rõ.
- [ ] Test case có precondition, input, action và expected result.
- [ ] Expected result kiểm tra response, state và side effect phù hợp.
- [ ] Test rủi ro bổ sung ngoài bộ tối thiểu đã được xem xét.
- [ ] Security, tenant, scope, expiry và failure path được cân nhắc.

### Thực thi và báo cáo

- [ ] Mỗi run ghi build, environment, data và test revision.
- [ ] Actual result và evidence được lưu.
- [ ] PASS/FAIL có assertion outcome.
- [ ] BLOCKED/SKIPPED/NOT RUN được báo riêng.
- [ ] Design coverage tách khỏi execution coverage.
- [ ] Công thức và mẫu số được công bố.
- [ ] Tool/source instrumentation version được ghi khi cần.
- [ ] Coverage claim không vượt quá tiêu chí thực sự đạt.
- [ ] Gap và residual risk có owner hoặc quyết định xử lý.

## Kết luận

Thiết kế test cho biểu thức logic bắt đầu từ việc định nghĩa chính xác từng condition và viết biểu thức có ngoặc rõ ràng. Truth table cho biết decision với từng tổ hợp; condition và decision coverage cho biết các giá trị và kết quả đã được quan sát; MC/DC cho thấy từng condition có thể độc lập làm thay đổi decision. Các tiêu chí này trả lời những câu hỏi khác nhau và không nên gộp thành một nhãn coverage chung.

Một bộ test nhỏ có thể chứng minh một tiêu chí logic mạnh nếu mỗi vector được chọn có lý do rõ. Tuy nhiên, bộ vector tối thiểu không thay thế test theo rủi ro về dữ liệu, dependency, thời gian, tenant, cache, concurrency và security. Hãy ghi rõ constraint, short-circuit, NULL/UNKNOWN, version của biểu thức và bằng chứng thực thi. Báo cáo cần phân biệt điều đã thiết kế, điều đã chạy và điều thực sự được xác minh để kết luận có thể kiểm tra lại.

