# Vì sao chạy qua mã không đồng nghĩa với kiểm chứng đúng hành vi

> **Chương:** Độ bao phủ và số liệu  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Test chạy qua code chưa chắc đã kiểm tra đúng điều cần kiểm tra

Một hàm tính giá vé có áp dụng mã giảm giá. Test gọi hàm, nhận được một con số và kết thúc thành công. Công cụ báo 100% statement coverage. Nhưng test chỉ kiểm tra rằng kết quả lớn hơn 0. Nếu hàm tính sai 250.000 đồng thành 270.000 đồng, test vẫn PASS.

Một trường hợp khác: test gọi API tạo booking, nhận HTTP 200 và xác nhận response tồn tại. Code của nhánh xử lý thành công đã chạy, nhưng test không kiểm tra booking thuộc đúng khách hàng, tổng tiền chính xác hay có ticket nào được phát hành. Hệ thống có thể tạo dữ liệu sai mà coverage vẫn tăng.

**Code coverage (độ bao phủ mã)** đo phần mã nguồn hoặc cấu trúc điều khiển đã được thực thi trong một tập test. **Behavioral verification (kiểm chứng hành vi)** xác định kết quả quan sát có đáp ứng requirement, contract, rule hoặc invariant đã định nghĩa hay không.

Hai việc có liên quan nhưng không thay thế nhau:
- Code coverage cho biết test đã đi tới những phần nào của code theo loại coverage đang đo.
- Assertion/oracle cho biết test đã kiểm tra điều gì và kết quả có đúng không.
- Requirements coverage cho biết yêu cầu nào đã có test hoặc bằng chứng.
- Risk coverage cho biết rủi ro quan trọng nào đã được kiểm tra đủ sâu.
- Test effectiveness cho biết test có khả năng phát hiện defect đáng kể hay không.

Một test có thể thực thi nhiều dòng nhưng không có assertion hữu ích. Một test có thể xác minh một hành vi quan trọng qua API hoặc UI nhưng chỉ chạy một phần nhỏ code. Mục tiêu không phải đạt một con số coverage thật cao; mục tiêu là có bằng chứng phù hợp cho các hành vi và rủi ro cần bảo vệ.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Giải thích vì sao code execution không đồng nghĩa với kiểm chứng đúng hành vi.
- Phân biệt statement, line, branch, condition, MC/DC, function và path coverage.
- Phân biệt code coverage với requirements, test, data và risk coverage.
- Đọc và tính các tỷ lệ coverage với mẫu số và phạm vi rõ ràng.
- Nhận diện test có coverage cao nhưng assertion yếu hoặc oracle sai.
- Sử dụng coverage để tìm vùng chưa được thực thi và đặt câu hỏi kiểm thử tiếp theo.
- Kết hợp coverage với mutation testing, review requirement và phân tích rủi ro.
- Viết báo cáo coverage trung thực, có giới hạn và có hành động cải thiện.

## 2. Execution, assertion và oracle là ba việc khác nhau

Một test thường có ít nhất ba hoạt động:

1. **Execution:** chạy chương trình với input và điều kiện cụ thể.
2. **Observation:** thu thập output, state, event, response hoặc side effect.
3. **Verification:** so sánh observation với expected result bằng oracle và assertion.

Ví dụ:

~~~typescript
function finalPrice(amount: number, discount: number): number {
  return amount - discount;
}

test("calculates a discounted price", () => {
  const actual = finalPrice(300000, 50000);
  expect(actual).toBeGreaterThan(0);
});
~~~

Test gọi hàm và thực thi các statement. Nhưng assertion chỉ chứng minh kết quả lớn hơn 0. Kết quả 260.000 hoặc 270.000 đều có thể PASS dù expected là 250.000.

Assertion phù hợp hơn:

~~~typescript
expect(finalPrice(300000, 50000)).toBe(250000);
~~~

Cần kiểm tra thêm các rule như discount không âm, discount không vượt amount, currency/rounding và giới hạn theo policy. Một assertion chính xác cho một input không chứng minh toàn bộ rule đã đúng.

### 2.1. Vai trò của oracle

Test oracle là căn cứ xác định actual result có đúng không. Nguồn có thể là:
- Requirement và acceptance criteria.
- Business rule hoặc policy.
- API/event contract.
- Invariant dữ liệu.
- Tiêu chuẩn hoặc công thức đã được phê duyệt.
- Kết quả tham chiếu được xác minh độc lập.

Không lấy chính output của implementation để làm expected một cách máy móc. Nếu code và test dùng chung một công thức sai, cả hai có thể đồng ý với nhau mà vẫn sai nghiệp vụ.

### 2.2. Assertion yếu tạo coverage giả tạo

Các assertion sau thường chưa đủ:
- Response tồn tại.
- Status nằm trong nhóm 2xx.
- Giá trị là truthy.
- Collection không rỗng.
- Không có exception.
- Hàm được gọi.
- Màn hình có một element.

Chúng có thể hữu ích như một phần test, nhưng cần bổ sung điều kiện gắn với mục tiêu: giá trị, trạng thái, quyền, uniqueness, side effect hoặc nội dung người dùng cần thấy.

## 3. Code coverage đo điều gì?

Code coverage được công cụ tính bằng cách ghi nhận các đơn vị mã hoặc cấu trúc điều khiển được thực thi khi test chạy, sau đó so sánh với phạm vi mà công cụ xem là có thể đo.

Ví dụ, công cụ có thể báo:
- 85% statements.
- 72% branches.
- 91% functions.
- 78% lines.

Các tỷ lệ này không có nghĩa “85% chất lượng” hay “72% defect đã được phát hiện”. Mỗi loại coverage trả lời một câu hỏi hẹp khác nhau.

### 3.1. Phạm vi đo cần được xác định

Trước khi đọc số liệu, làm rõ:
- Coverage tính cho source code nào?
- Có loại trừ generated code, vendor code hoặc migration không?
- Test nào được đưa vào phép đo: unit, integration, E2E hay tất cả?
- Chạy trên build/commit nào?
- Công cụ và phiên bản nào?
- Có tính code được transpile/generated hay source gốc?
- File nào bị exclude và lý do?
- Report có tính các test bị skip hoặc flaky không?

Hai báo cáo cùng ghi 80% có thể không so sánh được nếu mẫu số, loại coverage hoặc phạm vi khác nhau.

## 4. Statement coverage và line coverage

**Statement coverage** đo tỷ lệ statement có thể thực thi đã được thực thi ít nhất một lần. **Line coverage** đo tỷ lệ dòng được công cụ đánh dấu là đã chạy, theo cách công cụ định nghĩa.

Ví dụ:

~~~typescript
function holdSeat(available: boolean): string {
  const message = "Seat unavailable";
  if (available) {
    return "HELD";
  }
  return message;
}
~~~

Nếu test chỉ gọi holdSeat(true):
- Dòng khai báo hàm được thực thi.
- Statement khai báo message được thực thi.
- Điều kiện được đánh giá.
- Nhánh trả về HELD được thực thi.
- Nhánh trả về message chưa thực thi.

Line/statement coverage có thể vẫn khá cao, nhưng test chưa kiểm tra tình huống ghế không khả dụng.

### 4.1. Giới hạn của line coverage

Một dòng có thể chứa nhiều biểu thức hoặc điều kiện. Việc dòng đó chạy không chứng minh mọi biểu thức trong dòng đã được đánh giá theo các giá trị khác nhau.

Ví dụ:

~~~typescript
if (isAuthenticated && hasPermission && isOwner) {
  return showBooking();
}
~~~

Một lần chạy với cả ba điều kiện true thực thi dòng if, nhưng chưa kiểm tra các tình huống từng điều kiện false. Test có thể chưa phát hiện lỗi authorization.

### 4.2. Khi nào statement/line coverage hữu ích?

- Tìm file hoặc đoạn code chưa có test chạm tới.
- Xác định vùng thực thi hoàn toàn chưa được quan sát.
- Theo dõi xu hướng sau thay đổi.
- Hỗ trợ review các nhánh code mới.

Không dùng line coverage như bằng chứng độc lập rằng logic đã được kiểm chứng.

## 5. Branch coverage và decision coverage

**Branch coverage** đo các nhánh kết quả của decision đã được thực thi. Với một if, thường cần chạy cả nhánh true và false; với switch, cần bao phủ các nhánh/case theo cách công cụ xác định.

Ví dụ:

~~~typescript
function checkoutAllowed(
  authenticated: boolean,
  hasPermission: boolean
): boolean {
  if (authenticated && hasPermission) {
    return true;
  }
  return false;
}
~~~

Hai test:
- authenticated=true, hasPermission=true.
- authenticated=false, hasPermission=true.

Có thể thực thi cả nhánh true và false của decision. Nhưng test thứ hai chưa chứng minh điều kiện hasPermission=false được kiểm tra độc lập.

### 5.1. Branch coverage không bảo đảm từng condition được kiểm tra

Với decision A && B, có thể đạt cả kết quả true và false mà không làm cho từng điều kiện A và B lần lượt ảnh hưởng đến kết quả.

Ví dụ:
- Test 1: A=true, B=true → decision true.
- Test 2: A=false, B=true → decision false.

Chưa có test A=true, B=false. Nếu code có lỗi khiến quyền bị bỏ qua trong một trường hợp, branch coverage có thể không chỉ ra khoảng trống này.

### 5.2. Decision coverage và branch coverage

Các tiêu chuẩn hoặc công cụ có thể dùng thuật ngữ decision/branch với định nghĩa và cách đếm khác nhau. Trong báo cáo, ghi rõ tool và metric definition. Không giả định mọi hệ thống đo hai loại này hoàn toàn giống nhau.

## 6. Condition coverage

**Condition coverage** đo việc từng điều kiện Boolean nguyên tử nhận cả giá trị true và false ít nhất một lần.

Với:

~~~typescript
if (isAuthenticated && hasPermission && isOwner) {
  showBooking();
}
~~~

Các điều kiện là:
- A = isAuthenticated.
- B = hasPermission.
- C = isOwner.

Một bộ test condition coverage cần có dữ liệu khiến mỗi điều kiện ít nhất một lần true và một lần false.

Tuy nhiên, condition coverage riêng lẻ không bảo đảm toàn bộ decision outcome true và false, và không nhất thiết chứng minh từng điều kiện độc lập gây ra thay đổi ở decision.

## 7. Modified Condition/Decision Coverage (MC/DC)

**MC/DC** yêu cầu chứng minh mỗi điều kiện nguyên tử có thể độc lập làm thay đổi kết quả của decision, trong khi các điều kiện còn lại được giữ phù hợp theo phương pháp MC/DC áp dụng.

MC/DC được dùng trong một số lĩnh vực có yêu cầu assurance cao, ví dụ hệ thống hàng không hoặc phần mềm an toàn. Không phải mọi dự án đều cần MC/DC; chọn theo tiêu chuẩn, hậu quả failure và yêu cầu assurance.

Với decision:

~~~typescript
A && B && C
~~~

Một tập test minh họa để cho thấy mỗi điều kiện có thể độc lập làm đổi decision:

| Test | A | B | C | Decision |
|---|---:|---:|---:|---:|
| T1 | T | T | T | T |
| T2 | F | T | T | F |
| T3 | T | F | T | F |
| T4 | T | T | F | F |

- T1 và T2 chứng minh ảnh hưởng độc lập của A.
- T1 và T3 chứng minh ảnh hưởng độc lập của B.
- T1 và T4 chứng minh ảnh hưởng độc lập của C.

Đây là ví dụ đơn giản với điều kiện AND không có short-circuit side effect. Với logic phức tạp hơn, cần áp dụng định nghĩa MC/DC và phân tích điều kiện masking phù hợp. Không dùng bảng này như một quy tắc tự động cho mọi biểu thức.

## 8. Function coverage

**Function coverage** đo tỷ lệ function hoặc method được gọi ít nhất một lần trong tập test, theo cách công cụ định nghĩa.

Function coverage giúp tìm function chưa được thực thi, nhưng không nói:
- Function được gọi với bao nhiêu input.
- Các nhánh trong function đã được chạy chưa.
- Output có đúng không.
- Side effect có đúng không.
- Function có được gọi trong trạng thái hợp lệ không.

Một function có thể được gọi một lần với input bình thường và đạt function coverage 100%, trong khi các nhánh lỗi, biên và quyền truy cập chưa được kiểm tra.

## 9. Path coverage và giới hạn bùng nổ tổ hợp

**Path coverage** xem xét các đường đi qua cấu trúc điều khiển của chương trình. Với một function đơn giản, có thể liệt kê một số path. Với loop, recursion, concurrency hoặc số lượng điều kiện lớn, số path có thể tăng rất nhanh hoặc không hữu hạn.

Ví dụ ba decision độc lập có thể tạo tối đa nhiều tổ hợp nhánh; loop có thể chạy 0, 1, 2 hoặc nhiều lần; input và state làm không gian path lớn hơn nữa.

Vì vậy:
- 100% path coverage thường không khả thi cho hệ thống thực tế.
- Chọn path theo rủi ro, boundary và failure mode.
- Dùng decision table, equivalence partitioning và pairwise khi phù hợp.
- Ghi rõ giới hạn và tiêu chí chọn path.
- Không tuyên bố “đã test mọi đường đi” nếu không có bằng chứng.

### 9.1. Path khác branch

Branch coverage chỉ yêu cầu từng nhánh decision được thực thi. Path coverage xét tổ hợp đường đi qua nhiều decision. Có thể đạt branch coverage mà vẫn bỏ sót nhiều tổ hợp path.

## 10. So sánh các loại code coverage

| Metric | Đo điều gì? | Không chứng minh điều gì? |
|---|---|---|
| Line | Dòng code được thực thi. | Giá trị đúng hoặc mọi condition đã chạy. |
| Statement | Statement được thực thi. | Behavior đúng hoặc mọi nhánh đã chạy. |
| Function | Function/method được gọi. | Nội dung function đã được kiểm tra đủ. |
| Branch/decision | Các kết quả nhánh của decision. | Từng condition độc lập hoặc mọi path. |
| Condition | Mỗi condition có true và false. | Decision outcome/independence đầy đủ. |
| MC/DC | Mỗi condition độc lập ảnh hưởng decision. | Tính đúng của requirement và mọi system behavior. |
| Path | Đường đi qua cấu trúc điều khiển. | Mọi input, state, timing hoặc concurrency. |

Các metric có quan hệ nhưng không thay thế nhau. Nên báo tên metric cụ thể thay vì chỉ ghi “coverage”.

## 11. Requirements coverage và test coverage

Code coverage tập trung vào source code. **Requirements coverage** tập trung vào việc các requirement/acceptance criteria đã được liên kết với test hoặc bằng chứng hay chưa. **Test coverage** có thể được dùng theo nghĩa rộng để chỉ phạm vi test đã thiết kế/thực thi trên các test basis; cần định nghĩa rõ trong báo cáo.

Ví dụ requirement:
- AC-01: Khách có thể giữ ghế còn trống.
- AC-02: Không có hai hold ACTIVE cho cùng show/seat.
- AC-03: Khách không xem được booking của tenant khác.
- AC-04: Callback thanh toán lặp không tạo ticket trùng.

Một test suite có thể chạy qua nhiều dòng code mà chưa có test cho AC-03. Ngược lại, AC-03 có thể được kiểm tra bằng API test và security test mà không cần bao phủ toàn bộ code của authorization service.

### 11.1. Traceability matrix

| Requirement | Test case | Loại test | Trạng thái | Evidence |
|---|---|---|---|---|
| AC-01 | TC-HOLD-001 | API + UI | PASS | Run 501 |
| AC-02 | TC-HOLD-014 | Integration/concurrency | BLOCKED | DB env unavailable |
| AC-03 | TC-AUTH-008 | API security | PASS | Run 503 |
| AC-04 | TC-PAY-021 | Contract + integration | NOT RUN | Chưa có sandbox window |

Traceability giúp phát hiện requirement chưa có test, test bị blocked và requirement chỉ có test ở một lớp. Không coi test được viết là test đã chạy; không coi test PASS là toàn bộ requirement đã được bao phủ.

## 12. Risk coverage: ưu tiên điều có thể gây hại

**Risk coverage** xem xét các rủi ro đã được kiểm tra và có bằng chứng phù hợp. Một risk có thể liên quan nhiều requirement, nhiều test và nhiều lớp kiểm thử.

Đánh giá rủi ro thường cân nhắc:
- Khả năng xảy ra.
- Mức độ tác động.
- Phạm vi người dùng/dữ liệu.
- Khả năng phát hiện trước khi gây hậu quả.
- Độ phức tạp và dependency.
- Lịch sử defect hoặc thay đổi gần đây.

### 12.1. Ví dụ risk register cho đặt vé

| Risk ID | Rủi ro | Mức rủi ro | Bằng chứng cần có |
|---|---|---|---|
| R-01 | Hai khách cùng giữ một ghế | Cao | Concurrency/integration test và invariant |
| R-02 | Thu sai tổng tiền | Cao | Unit, API và payment integration |
| R-03 | Lộ booking giữa tenant | Rất cao | Authorization/security tests |
| R-04 | Callback lặp phát hành vé trùng | Cao | Idempotency/replay test |
| R-05 | Lỗi căn lề ở trang ít dùng | Thấp | Visual/manual check theo phạm vi hỗ trợ |

Risk coverage không nên chỉ là checkbox “đã có test”. Cần xác định test đã chạy chưa, kết quả gì, độ tin cậy của môi trường và phần rủi ro còn lại.

### 12.2. Risk-weighted coverage

Có thể dùng trọng số để tổng hợp mức bao phủ rủi ro, nhưng phải công bố cách tính.

Ví dụ:
- Rất cao: trọng số 5.
- Cao: trọng số 3.
- Trung bình: trọng số 2.
- Thấp: trọng số 1.

Giả sử có 4 risk:
- R-01, trọng số 5, đã có evidence PASS phù hợp.
- R-02, trọng số 3, đã có evidence PASS.
- R-03, trọng số 5, mới có test thiết kế nhưng chưa chạy.
- R-04, trọng số 2, đã có evidence PASS.

Nếu chỉ tính các risk có evidence PASS phù hợp, tỷ lệ có trọng số là:

\[
\frac{5+3+2}{5+3+5+2}\times 100 \approx 66.7\%
\]

Không tính R-03 là covered chỉ vì test đã được viết. Phải phân biệt planned, executed, passed, failed và blocked. Trọng số là mô hình quản lý của nhóm, không phải xác suất defect chính xác.

## 13. Data coverage và boundary coverage

Một test suite có thể bao phủ nhiều statement nhưng chỉ dùng một bộ dữ liệu đơn giản. Cần đánh giá dữ liệu đã đại diện cho các equivalence partitions, boundary và state quan trọng chưa.

### 13.1. Equivalence partitions

Chia input thành các nhóm được kỳ vọng có hành vi tương đương:
- Số lượng vé hợp lệ.
- Số lượng bằng 0.
- Số lượng âm.
- Số lượng vượt giới hạn.
- Kiểu dữ liệu sai.

Mỗi partition cần ít nhất một test đại diện; nhóm rủi ro cao có thể cần nhiều test hơn.

### 13.2. Boundary value coverage

Với giới hạn quantity từ 1 đến 8:
- 0: dưới biên.
- 1: đúng biên dưới.
- 2: gần biên dưới.
- 7: gần biên trên.
- 8: đúng biên trên.
- 9: vượt biên.

Kiểm tra boundary giúp tìm lỗi off-by-one mà statement coverage không thể hiện.

### 13.3. State coverage

Với booking:
- AVAILABLE.
- HELD.
- EXPIRED.
- CONFIRMED.
- CANCELLED.

Cần xác định transition hợp lệ và các trạng thái bị từ chối. Một test có thể thực thi cùng function nhưng chỉ đi qua state AVAILABLE, bỏ sót các state khác.

## 14. Coverage của API, UI và integration

Coverage không chỉ áp dụng cho source code. Có thể theo dõi phạm vi các endpoint, role, workflow và browser state đã kiểm tra.

### 14.1. API coverage

Các chiều cần cân nhắc:
- Endpoint và method.
- Success/error response.
- Authentication/authorization.
- Validation và boundary.
- Role/tenant.
- State transition.
- Idempotency/concurrency.
- Pagination/filter/sort.
- Version compatibility.
- Rate limit và failure mode.

Một endpoint được gọi không có nghĩa mọi behavior của endpoint đã được kiểm tra.

### 14.2. UI coverage

Các chiều có thể gồm:
- User journey và task.
- Page/component.
- Loading/empty/error/success states.
- Role và permission.
- Keyboard/accessibility.
- Viewport/browser/device.
- Validation và recovery.
- Responsive/visual behavior.

Không dùng số lượng màn hình đã mở làm UI coverage. Cần xác định hành vi và trạng thái nào đã được xác minh.

### 14.3. Integration coverage

Xem xét các ranh giới:
- Service ↔ database.
- Producer ↔ broker ↔ consumer.
- Application ↔ payment provider.
- API gateway ↔ service.
- Identity provider ↔ application.
- File storage ↔ processing worker.

Ghi rõ dependency nào thật, dependency nào được thay bằng mock/fake và semantics nào chưa được xác minh.

## 15. Coverage report: đọc mẫu số trước khi đọc phần trăm

Giả sử report hiển thị:
- Statements: 420/500 = 84%.
- Branches: 70/100 = 70%.
- Functions: 48/50 = 96%.

Có thể kết luận:
- Theo công cụ và phạm vi report, 84% statement đã được thực thi.
- 30 branch chưa được thực thi.
- 2 function chưa được gọi.

Không thể kết luận:
- 84% logic đã đúng.
- 96% function đã được kiểm chứng.
- Chỉ còn 16% defect.
- Release an toàn.

### 15.1. Luôn giữ numerator và denominator

Báo cáo nên có:
- Covered/total.
- Percentage.
- Metric type.
- Scope/exclusions.
- Build/commit.
- Test suites included.
- Timestamp.
- Trend so với baseline.
- Vùng uncovered có rủi ro.

Tỷ lệ 100% trên 20 dòng không tương đương 100% trên 20.000 dòng. Mẫu số và phạm vi ảnh hưởng cách diễn giải.

### 15.2. Exclusion phải minh bạch

Có thể loại trừ generated code hoặc vendor code nếu có lý do. Nhưng không loại trừ code khó test hoặc rủi ro cao chỉ để tăng tỷ lệ. Mọi exclusion nên có owner, lý do và review định kỳ.

## 16. Coverage trend và coverage gate

Coverage trend theo dõi thay đổi theo thời gian hoặc theo commit. Một gate có thể yêu cầu:
- Coverage không giảm dưới ngưỡng đã thống nhất.
- Code mới có test phù hợp.
- Không có vùng critical mới bị uncovered.
- Các test quan trọng đã chạy và PASS.
- Risk coverage đạt điều kiện release.

### 16.1. Ngưỡng không thay thế review

Một gate 80% có thể khuyến khích cải thiện, nhưng cũng có thể tạo động cơ viết assertion yếu hoặc exclude code. Gate cần kết hợp:
- Review chất lượng test.
- Mutation testing hoặc fault seeding khi phù hợp.
- Critical-path/risk coverage.
- Test execution status.
- Defect và flaky trends.

### 16.2. Coverage giảm có thể có lý do hợp lệ

Refactor, generated code, thay đổi phạm vi hoặc bỏ code không còn dùng có thể làm tỷ lệ thay đổi. Hãy xem diff và mẫu số thay vì tự động coi mọi mức giảm là regression chất lượng.

## 17. Mutation testing: kiểm tra test có phát hiện thay đổi sai không

**Mutation testing** tạo các thay đổi nhỏ có chủ ý trong code (mutants), ví dụ:
- Đổi toán tử lớn hơn thành lớn hơn hoặc bằng.
- Đổi phép cộng thành phép trừ.
- Bỏ một điều kiện.
- Thay true bằng false.
- Đổi giới hạn hoặc giá trị trả về.

Sau đó chạy test suite:
- **Killed mutant:** test phát hiện thay đổi và fail theo kỳ vọng.
- **Survived mutant:** test vẫn PASS dù code đã bị thay đổi.
- **Equivalent mutant:** thay đổi không làm thay đổi behavior có thể quan sát trong phạm vi liên quan.
- **Invalid/unreachable mutant:** mutant không thể được chạy hoặc không hợp lệ theo công cụ.

Mutation score thường được tính:

\[
\text{Mutation score} =
\frac{\text{Killed mutants}}
{\text{Valid non-equivalent mutants}}
\times 100
\]

Công cụ có thể dùng cách phân loại và mẫu số khác; cần đọc định nghĩa của tool.

### 17.1. Mutation testing phát hiện assertion yếu

Ví dụ test chỉ kiểm tra price lớn hơn 0. Nếu thay công thức amount trừ discount thành amount cộng discount, test vẫn có thể PASS. Mutant sống sót cho thấy test chưa phân biệt implementation đúng và sai trong tình huống đó.

### 17.2. Giới hạn mutation testing

- Mutant tương đương khó phân loại.
- Chi phí chạy có thể cao.
- Không bao phủ mọi loại defect.
- Không chứng minh requirement đầy đủ.
- Mutator có thể không tạo ra defect quan trọng của miền nghiệp vụ.
- Mutation score cao vẫn có thể bỏ sót rủi ro ngoài code được phân tích.

Dùng mutation testing có chọn lọc cho logic quan trọng và xem survivor như gợi ý review test, không phải một bảng xếp hạng chất lượng tuyệt đối.

## 18. Defect seeding và test effectiveness

Một cách khác để đánh giá khả năng phát hiện là đưa defect giả lập có kiểm soát vào môi trường test:
- Sai công thức giá.
- Bỏ kiểm tra quyền.
- Đổi điều kiện biên.
- Bỏ deduplication.
- Làm mất một event.

Nếu test không phát hiện, cần xem lại test design, data, oracle hoặc execution. Chỉ thực hiện trong môi trường an toàn, có kiểm soát và có cách hoàn nguyên.

Các chỉ số khác:
- Defect detection rate theo phạm vi và thời gian.
- Escaped defects sau release.
- Reopen rate.
- Flaky test rate.
- Failure diagnosis time.
- Risk coverage.
- Requirement/test traceability.
- Test execution coverage.

Không có một chỉ số đơn lẻ đại diện cho test effectiveness. Cần xem nhiều bằng chứng và ngữ cảnh.

## 19. Một test có coverage cao nhưng vẫn không có giá trị

Các ví dụ phổ biến:
- Gọi function nhưng không assert output.
- Assert mọi response đều truthy.
- Assert mock được gọi mà không kiểm tra contract cần thiết.
- Chỉ test happy path.
- Không kiểm tra side effect hoặc state.
- Expected result được sao chép từ actual implementation.
- Dùng dữ liệu không kích hoạt nhánh quan trọng.
- Test bị skip nhưng report vẫn gộp vào một tỷ lệ không rõ.
- Test flaky được rerun đến khi pass.
- Assertion bị vô hiệu hóa hoặc không được await.

### 19.1. Review chất lượng test bằng câu hỏi

- Nếu đưa vào một defect hợp lý, test có fail không?
- Test có kiểm tra expected result độc lập không?
- Input có kích hoạt đúng behavior không?
- Có kiểm tra state và side effect cần thiết không?
- Failure message có giải thích sai lệch không?
- Test có chạy trên đúng build và environment không?
- Có vùng rủi ro nào chưa được bao phủ dù code đã chạy?

## 20. Tính coverage và diễn giải ví dụ

Giả sử một module có 100 statements có thể đo. Test suite thực thi 82 statements:
\[
\text{Statement coverage} = \frac{82}{100}\times 100 = 82\%
\]

Cùng module có 40 branches, 28 đã được thực thi:
\[
\text{Branch coverage} = \frac{28}{40}\times 100 = 70\%
\]

Một requirement matrix có 12 acceptance criteria:
- 8 có test đã chạy và PASS.
- 2 có test nhưng BLOCKED.
- 1 có test thiết kế nhưng NOT RUN.
- 1 chưa có test.

Có thể báo:
- 82% statement coverage.
- 70% branch coverage.
- 8/12 acceptance criteria có bằng chứng PASS.
- 2 criteria blocked, 1 not run, 1 chưa có test.

Không gộp các metric thành một con số chung. Chúng có mẫu số và ý nghĩa khác nhau.

### 20.1. Phân biệt test existence và execution

| Trạng thái | Ý nghĩa |
|---|---|
| Designed | Test đã được thiết kế. |
| Implemented | Test đã được viết. |
| Executed | Test đã chạy. |
| Passed | Test chạy và đáp ứng expected. |
| Failed | Test chạy và phát hiện sai lệch. |
| Blocked | Không thể chạy/kết luận do điều kiện. |
| Not run | Chưa được thực hiện. |
| Inconclusive | Bằng chứng chưa đủ để kết luận. |

Test implemented không có nghĩa requirement covered. Test failed có thể là bằng chứng quan trọng về defect; không nên loại khỏi coverage report mà không giải thích.

## 21. Quy trình cải thiện coverage có ý nghĩa

1. Xác định requirement, acceptance criteria và risk.
2. Liên kết test case với test basis.
3. Chạy test và thu code coverage theo metric cần thiết.
4. Tìm vùng uncovered và hiểu vì sao chưa chạy.
5. Kiểm tra assertion/oracle ở các vùng đã chạy.
6. Bổ sung dữ liệu biên, negative cases, state và side effect.
7. Dùng mutation testing/fault seeding cho logic quan trọng khi phù hợp.
8. Bổ sung integration/security/UI evidence tại ranh giới cần thiết.
9. Cập nhật traceability và risk register.
10. Báo cáo numerator, denominator, exclusions, trạng thái và residual risk.

### 21.1. Không chạy theo phần trăm

Nếu uncovered code là nhánh xử lý dữ liệu thanh toán lỗi, rủi ro có thể cao. Nếu uncovered code là một adapter generated không được dùng trong release, rủi ro có thể thấp hơn. Phải điều tra ý nghĩa của vùng chưa bao phủ trước khi quyết định ưu tiên.

## 22. Bài tập thực hành

### Tình huống

Một nhóm báo cáo:
- Line coverage: 95%.
- Branch coverage: 80%.
- 100% API endpoints đã được gọi.
- 90% test case PASS.

Sau release, khách hàng vẫn gặp:
1. Một số mã giảm giá tính sai ở đúng ngưỡng tối thiểu.
2. User tenant A xem được một booking thuộc tenant B.
3. Callback thanh toán lặp tạo ticket trùng.
4. UI hiển thị “Thành công” trước khi workflow hoàn tất.

**Yêu cầu:**
1. Giải thích vì sao các metric hiện tại không chứng minh hành vi đúng.
2. Chỉ ra loại coverage còn thiếu cho từng vấn đề.
3. Đề xuất test basis/oracle cho từng defect.
4. Bổ sung boundary, authorization, idempotency và async test cases.
5. Chỉ ra các assertion yếu có thể tồn tại trong suite.
6. Đề xuất cách dùng mutation testing hoặc fault seeding.
7. Thiết kế risk coverage report có trạng thái PASS/FAIL/BLOCKED/NOT RUN.
8. Đề xuất coverage gate không khuyến khích chạy theo số lượng.
9. Nêu giới hạn của kết luận sau khi cải thiện.

### Gợi ý lời giải

- Discount: bổ sung boundary/data coverage ở đúng ngưỡng, decision/condition cases và assertion giá trị chính xác.
- Tenant isolation: bổ sung requirements/risk coverage và API security tests theo resource/tenant, kiểm tra response không lộ dữ liệu.
- Duplicate callback: bổ sung event/contract/integration tests, idempotency và invariant payment/ticket.
- UI success sớm: bổ sung async workflow/UI state test, xác minh success chỉ xuất hiện ở terminal state theo contract.
- Mutation: đổi toán tử biên, bỏ điều kiện tenant hoặc deduplication; kiểm tra test có fail không.
- Báo cáo: giữ riêng code coverage, requirement coverage, risk coverage và test execution status; liệt kê blocked/not run và residual risk.

## 23. Checklist đánh giá độ bao phủ và chất lượng test

**Metric và phạm vi**
- [ ] Đã ghi rõ line/statement/branch/condition/function/path metric?
- [ ] Có numerator, denominator và scope?
- [ ] Build, commit, tool và test suite được xác định?
- [ ] Exclusion có lý do và owner?
- [ ] Không diễn giải phần trăm thành chất lượng hoặc số defect?

**Behavior và requirement**
- [ ] Expected result có oracle độc lập?
- [ ] Requirement/acceptance criteria liên kết với test?
- [ ] Assertion kiểm tra giá trị/state/side effect có ý nghĩa?
- [ ] Negative, boundary và state cases được xem xét?
- [ ] API/UI/integration boundary phù hợp đã có bằng chứng?

**Risk và effectiveness**
- [ ] Rủi ro cao có test đã chạy và kết quả rõ?
- [ ] Blocked, failed, not run và inconclusive được tách riêng?
- [ ] Vùng uncovered được đánh giá theo ý nghĩa?
- [ ] Mutation/fault seeding được cân nhắc cho logic quan trọng?
- [ ] Flaky test và escaped defect được theo dõi?
- [ ] Residual risk được công bố?

## 24. Ghi nhớ

**Chạy qua code chỉ chứng minh code đã được thực thi; nó không chứng minh hành vi đúng.** Line, statement, function, branch, condition, MC/DC và path coverage cho biết những phần khác nhau của cấu trúc chương trình đã được chạy. Mỗi metric có giới hạn và không thay thế assertion, oracle hoặc requirement.

Muốn đánh giá chất lượng kiểm thử, hãy kết hợp code coverage với requirements/test traceability, data/boundary coverage, API/UI/integration coverage và risk coverage. Đọc numerator, denominator, phạm vi, exclusions và trạng thái thực thi trước khi diễn giải phần trăm. Dùng mutation testing hoặc fault seeding có chọn lọc để tìm assertion yếu; kiểm tra state, side effect và các ranh giới có hậu quả cao.

Một báo cáo tốt không chỉ nói “đạt 90%”. Nó phải cho biết 90% của metric nào, trên phạm vi nào, test nào đã PASS, vùng nào chưa được kiểm tra, rủi ro còn lại và bước tiếp theo. Trước khi kết luận suite đủ mạnh, hãy hỏi: **“Nếu một defect quan trọng được đưa vào, test nào sẽ phát hiện nó, assertion nào sẽ thất bại và bằng chứng nào chứng minh requirement đã được kiểm tra?”**
