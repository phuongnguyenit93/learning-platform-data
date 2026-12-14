# So sánh giá trị, tập hợp và cấu trúc dữ liệu theo ý nghĩa

Một API trả về danh sách quyền của người dùng: ["read", "write"]. Test mong đợi ["write", "read"] và báo FAIL. Có phải sản phẩm sai? Chưa chắc. Nếu hợp đồng nói đây là tập quyền không có thứ tự, hai kết quả tương đương. Ngược lại, nếu API trả lịch sử giao dịch theo thời gian, đảo thứ tự hai phần tử có thể là lỗi nghiêm trọng. Tương tự, hai object JSON có thể khác thứ tự key nhưng mang cùng dữ liệu; một trường bị thiếu lại không tương đương với trường có giá trị null; hai số thập phân nhìn gần bằng nhau chưa chắc đáp ứng quy tắc tiền tệ.

Để đánh giá đúng, assertion phải so sánh **ý nghĩa của dữ liệu theo hợp đồng**, không chỉ so sánh hình thức biểu diễn. Người kiểm thử cần biết khi nào dùng bằng nhau tuyệt đối, khi nào bỏ qua thứ tự, khi nào kiểm tra tập con, khi nào so sánh cấu trúc sâu, khi nào áp dụng tolerance và khi nào phải phân biệt rõ missing, null, empty hoặc default.

Bài học này trình bày cách quan sát actual result và viết assertion cho giá trị đơn, tập hợp và cấu trúc dữ liệu. Nội dung bao gồm lựa chọn semantics so sánh, chuẩn hóa dữ liệu có kiểm soát, xử lý kiểu dữ liệu và trường động, xây dựng thông báo lỗi hữu ích, kiểm tra snapshot/schema và tránh assertion quá chặt hoặc quá dễ dãi.

Bài học thuộc chương **Assertion và quan sát** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Assertion tốt giúp chuyển observation thành verdict có căn cứ, có thể tái hiện và dễ điều tra.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao assertion phải phản ánh semantics của hợp đồng thay vì so sánh biểu diễn thô.
2. Chọn phép so sánh phù hợp cho scalar, collection, object và schema.
3. Phân biệt equality, identity, membership, subset, superset, multiset và sequence equality.
4. Xử lý trường hợp thiếu, null, empty, default và optional theo schema.
5. So sánh cấu trúc JSON/object sâu, bao gồm nested object, array, map và enum.
6. Dùng normalization và tolerance có căn cứ mà không che giấu defect.
7. Thiết kế assertion cho invariant, schema, snapshot và dữ liệu có trường động.
8. Viết failure message và diff giúp định vị sai lệch.
9. Tránh over-assertion, under-assertion và assertion phụ thuộc implementation.
10. Tổ chức assertion theo condition và risk để kết luận PASS/FAIL rõ ràng.

## 1. Assertion là gì và nó chứng minh điều gì?

**Assertion** là một điều kiện kiểm tra được đánh giá trên observation/actual result. Nếu điều kiện đúng, assertion PASS; nếu sai, assertion FAIL. Trong test case, assertion là cách diễn đạt có thể thực thi hoặc kiểm tra được của một phần expected result.

Ví dụ:

- status bằng CONFIRMED: trạng thái phải đúng chính xác.
- items chứa product_id: danh sách phải có phần tử.
- total không âm: tổng không được nhỏ hơn 0.
- response khớp schema: cấu trúc phản hồi phải tuân thủ schema.
- actual_time không vượt allowed_limit: thời gian nằm trong ngưỡng.

Assertion không tự tạo ra expected. Người viết test phải xác định căn cứ: requirement, contract, business rule, invariant hoặc oracle độc lập. Assertion chỉ áp dụng phép kiểm tra lên actual theo căn cứ đó.

### 1.1. Observation, assertion và verdict

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Observation | Điều thực tế được thu nhận | API trả status CONFIRMED và total 245000 |
| Expected | Điều phải xảy ra theo yêu cầu | Đơn CONFIRMED, tổng 245.000 VND |
| Assertion | Phép kiểm tra | status đúng và total bằng 245000 |
| Evidence | Dữ liệu hỗ trợ kết luận | Response, order record, request ID |
| Verdict | Kết quả đánh giá | PASS hoặc FAIL cho condition tương ứng |

Một response có thể chứa nhiều trường; mỗi assertion nên kiểm tra một thuộc tính có ý nghĩa. Nếu chỉ kiểm tra status code, test có thể bỏ sót total sai, thiếu ID hoặc side effect không đúng.

### 1.2. Assertion phải theo mục tiêu kiểm thử

Không cần so sánh mọi byte trong mọi response. Hãy xác định condition:

- Nếu test kiểm tra status, assert status.
- Nếu test kiểm tra quyền, assert response không tiết lộ dữ liệu và trạng thái không đổi.
- Nếu test kiểm tra thứ tự, assert thứ tự theo khóa đã quy định.
- Nếu test kiểm tra schema, assert trường bắt buộc, kiểu và constraint.
- Nếu test kiểm tra tính toán, assert giá trị theo oracle độc lập.

Một assertion tốt vừa đủ chặt để phát hiện sai lệch có ý nghĩa, vừa không buộc implementation phải dùng một cách biểu diễn không thuộc hợp đồng.

## 2. Chọn semantics so sánh trước khi viết assertion

Trước khi chọn hàm so sánh, trả lời:

1. Giá trị là scalar, sequence, set, multiset, map hay object?
2. Thứ tự có ý nghĩa không?
3. Có trường động được sinh tự động không?
4. Kiểu và độ chính xác nào được hợp đồng bảo đảm?
5. Missing, null, empty và default có khác nhau không?
6. Có normalization nào được hợp đồng cho phép?
7. Cần so toàn bộ dữ liệu hay chỉ một thuộc tính/invariant?
8. Nguồn expected có độc lập với implementation không?

Nếu chưa trả lời được, hãy làm rõ hợp đồng hoặc test basis trước khi viết assertion. Không nên để framework quyết định semantics thay cho người thiết kế test.

## 3. So sánh giá trị đơn (scalar)

### 3.1. Equality và identity

**Equality** kiểm tra hai giá trị có tương đương theo quy tắc kiểu dữ liệu hay không. **Identity** kiểm tra hai tham chiếu có trỏ tới cùng một đối tượng hay không. Với kiểm thử nghiệp vụ, equality thường quan trọng hơn identity.

Ví dụ:

~~~python
expected_status = "CONFIRMED"
actual_status = response["status"]
assert actual_status == expected_status
~~~

Không nên dùng kiểm tra identity cho chuỗi hoặc số nếu mục tiêu là so sánh giá trị. Một số ngôn ngữ có tối ưu tham chiếu khiến hai object cùng giá trị đôi khi trỏ tới cùng vùng nhớ; điều đó không phải semantics của API.

### 3.2. Boolean và enum

Với boolean, so sánh đúng true/false; tránh kiểm tra truthiness nếu các giá trị khác như 1, "yes" hoặc object rỗng có thể được xem là true trong ngôn ngữ.

Với enum, kiểm tra đúng tập giá trị được phép:

~~~python
assert response["status"] in {
    "PENDING",
    "CONFIRMED",
    "REJECTED",
}
~~~

Nếu test case yêu cầu trạng thái cụ thể, kiểm tra đúng giá trị đó. Kiểm tra membership chỉ xác nhận giá trị hợp lệ về mặt enum, chưa chứng minh chuyển trạng thái nghiệp vụ đúng.

### 3.3. String equality và quy tắc văn bản

Chuỗi có thể khác nhau ở:

- Hoa/thường.
- Khoảng trắng đầu/cuối hoặc nhiều khoảng trắng liên tiếp.
- Unicode normalization.
- Dấu câu và ký tự xuống dòng.
- Locale và định dạng.
- Encoding hoặc ký tự điều khiển.

Không tự động trim, lowercase hoặc normalize mọi chuỗi. Chỉ áp dụng nếu hợp đồng quy định. Ví dụ:

- Mã OTP, chữ ký hoặc token: thường cần so chính xác.
- Tên hiển thị: có thể có quy tắc trim/normalize đã thống nhất.
- Nội dung email: có thể cần so cấu trúc hoặc một số đoạn quan trọng thay vì toàn bộ HTML.

Nếu sản phẩm phải bảo toàn chuỗi người dùng nhập, normalization trong assertion có thể che defect làm mất dấu hoặc thay đổi dữ liệu.

### 3.4. Numeric equality

Số nguyên có thể so sánh chính xác khi đơn vị và kiểu rõ ràng. Với số thực, cần xem độ chính xác biểu diễn và semantics nghiệp vụ.

Ví dụ 0,1 + 0,2 trong floating point có thể không bằng chính xác 0,3. Nếu so sánh số thực gần đúng, có thể dùng:

\[
|actual - expected| \leq \epsilon
\]

Hoặc tolerance tương đối:

\[
\frac{|actual - expected|}{\max(|expected|,\delta)} \leq r
\]

Trong đó epsilon, r và delta phải có lý do từ độ chính xác được cam kết. Không tăng tolerance chỉ để làm test PASS.

### 3.5. Tiền tệ và quy tắc làm tròn

Với tiền, nên dùng integer theo đơn vị nhỏ nhất phù hợp hoặc decimal chính xác. Expected cần ghi:

- Currency.
- Đơn vị lưu trữ.
- Quy tắc làm tròn.
- Làm tròn theo dòng hay tổng.
- Thứ tự áp dụng thuế, phí và chiết khấu.

Ví dụ:

~~~python
assert order.currency == "VND"
assert order.total_minor_units == 245000
~~~

Đơn vị minor_units trong ví dụ là quy ước schema giả định. Không dùng epsilon cho số tiền nếu nghiệp vụ yêu cầu chính xác từng đơn vị.

### 3.6. Date, time và duration

So sánh ngày giờ cần xác định:

- Timezone.
- Precision (giây, mili giây, micro giây).
- Clock nguồn client hay server.
- Mốc inclusive/exclusive.
- DST và locale.
- Dạng lưu UTC hay local time.

Nếu expected là “được tạo sau thời điểm request bắt đầu và trước thời điểm kết thúc”, có thể kiểm tra miền:

~~~python
assert request_started_at <= created_at
assert created_at <= response_received_at
~~~

Không so timestamp đến microsecond nếu hợp đồng chỉ bảo đảm tới giây. Nhưng cũng không được làm tròn thời gian nếu độ chính xác cao hơn là một phần của yêu cầu.

## 4. So sánh collection: sequence, set và multiset

Collection có nhiều semantics khác nhau. Một danh sách có thể là chuỗi có thứ tự, tập không thứ tự hoặc đa tập cho phép phần tử lặp. Chọn sai phép so sánh sẽ tạo false positive hoặc false negative.

### 4.1. Sequence equality: thứ tự có ý nghĩa

Dùng sequence equality khi thứ tự là một phần của hợp đồng:

- Lịch sử sự kiện theo thời gian.
- Các bước workflow.
- Kết quả được sắp xếp theo điểm hoặc ngày.
- Danh sách ưu tiên.
- Chuỗi token hoặc dữ liệu có vị trí.

Ví dụ:

~~~python
expected = ["CREATED", "PAID", "SHIPPED"]
actual = order.history
assert actual == expected
~~~

Nếu actual là CREATED, SHIPPED, PAID, test phải FAIL khi hợp đồng yêu cầu lịch sử đúng thứ tự.

### 4.2. Set equality: thứ tự không có ý nghĩa, không cho phép trùng

Dùng set equality khi dữ liệu biểu diễn một tập thành viên duy nhất:

~~~python
expected_permissions = {"read", "write"}
actual_permissions = set(user.permissions)
assert actual_permissions == expected_permissions
~~~

Lưu ý: chuyển list thành set sẽ loại phần tử trùng. Nếu việc trùng lặp là một lỗi cần phát hiện, không được chuyển sang set rồi so sánh.

### 4.3. Membership, subset và superset

Các phép kiểm tra:

- contains(x): collection phải có phần tử x.
- subset(A, B): mọi phần tử của A đều thuộc B.
- superset(A, B): B là tập con của A.
- disjoint(A, B): hai tập không có phần tử chung.

Ví dụ, tập quyền thực tế phải chứa quyền bắt buộc nhưng có thể có thêm quyền không nhạy cảm:

~~~python
required = {"view_course", "submit_assignment"}
actual = set(user.permissions)
assert required.issubset(actual)
~~~

Nếu mục tiêu là least privilege, cần kiểm tra cả phần tử không được phép:

~~~python
forbidden = {"manage_users", "view_all_grades"}
assert actual.isdisjoint(forbidden)
~~~

Chỉ kiểm tra subset có thể bỏ sót quyền thừa. Chỉ kiểm tra không có quyền cấm có thể bỏ sót quyền bắt buộc bị thiếu. Chọn assertion theo chính sách.

### 4.4. Multiset: số lần xuất hiện có ý nghĩa

Multiset (bag) quan tâm số lần mỗi phần tử xuất hiện nhưng không quan tâm thứ tự. Phù hợp khi danh sách có thể không có thứ tự nhưng không được mất hoặc nhân đôi phần tử.

Ví dụ: ba dòng hàng hóa có mã A, B, A. So sánh set sẽ biến thành {A, B} và bỏ mất thông tin có hai dòng A. Multiset equality sẽ kiểm tra A xuất hiện hai lần và B xuất hiện một lần.

~~~python
from collections import Counter
assert Counter(actual_skus) == Counter(expected_skus)
~~~

### 4.5. Không sort tùy tiện để làm test xanh

Sort actual và expected trước khi so sánh chỉ hợp lệ nếu thứ tự không thuộc contract và sorting key phản ánh đúng identity của phần tử.

Nếu API yêu cầu sắp xếp theo created_at, sort cả hai list theo id rồi so có thể che defect thứ tự. Nếu collection là tập quyền, so sánh set lại hợp lý.

## 5. So sánh object và cấu trúc dữ liệu sâu

### 5.1. Object equality theo field

Một object có thể gồm nhiều trường. Không nhất thiết mọi trường đều thuộc mục tiêu test:

~~~json
{
  "id": "ORD-104",
  "status": "CONFIRMED",
  "total": 245000,
  "currency": "VND",
  "createdAt": "2026-12-14T09:30:00Z"
}
~~~

Test có thể kiểm tra:

- ID tồn tại và đúng định dạng.
- Status chính xác.
- Total và currency đúng.
- CreatedAt nằm trong miền hợp lệ.

Không nên bỏ qua toàn bộ object chỉ vì createdAt động. Hãy xác định từng field có semantics gì và dùng assertion tương ứng.

### 5.2. Deep equality

Deep equality so sánh đệ quy các field và collection lồng nhau. Nó phù hợp khi toàn bộ cấu trúc thuộc contract và không có trường động cần xử lý riêng.

Tuy nhiên, deep equality có thể quá chặt nếu:

- JSON object không cam kết thứ tự key.
- Response có metadata động.
- Field mới được thêm theo kiểu backward-compatible.
- Một trường optional có thể vắng mặt.
- Array không có semantics về thứ tự.

Nếu contract yêu cầu đúng schema và dữ liệu đầy đủ, deep comparison có thể hữu ích. Nếu không, hãy dùng field-level assertions và schema validation.

### 5.3. JSON object và thứ tự key

JSON object về mặt semantics là tập các member name/value; thứ tự key không nên là điều kiện nếu hợp đồng không quy định. Vì vậy, parse JSON rồi so object thường phù hợp hơn so chuỗi JSON nguyên văn.

Ví dụ hai biểu diễn sau có thể tương đương:

~~~json
{"status":"CONFIRMED","total":245000}
~~~

~~~json
{"total":245000,"status":"CONFIRMED"}
~~~

Nhưng array trong JSON vẫn có thứ tự. Không được áp dụng quy tắc bỏ thứ tự cho mọi collection bên trong object.

### 5.4. Schema validation

Schema assertion kiểm tra cấu trúc và constraint:

- Field bắt buộc.
- Kiểu dữ liệu.
- Enum.
- Format.
- Min/max.
- Pattern.
- Nested object.
- Array item schema.
- Additional properties theo policy.

Schema validation hữu ích cho API contract và event payload. Tuy nhiên, schema hợp lệ không chứng minh business value đúng. Ví dụ total là integer và không âm nhưng vẫn có thể sai do tính chiết khấu.

### 5.5. Object identity và khóa nghiệp vụ

Khi so sánh collection object, cần chọn khóa định danh:

- ID duy nhất.
- Composite key, ví dụ student_id và assignment_id.
- Business key theo hợp đồng.

Không nên so hai object bằng toàn bộ field nếu một số field động không quan trọng; cũng không nên chỉ so ID nếu cần kiểm tra nội dung. Có thể map theo ID rồi assertion các field nghiệp vụ.

### 5.6. Nested structures

Với cấu trúc lồng nhau, failure message cần chỉ ra đường dẫn field:

~~~text
expected: order.items[1].quantity = 2
actual:   order.items[1].quantity = 1
~~~

Path cụ thể giúp xác định sai lệch mà không cần đọc toàn bộ payload.

## 6. Missing, null, empty và default

Đây là nguồn lỗi phổ biến khi kiểm tra API, cấu hình và dữ liệu.

### 6.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa thường gặp | Có tương đương nhau không? |
| --- | --- | --- |
| Missing | Field không xuất hiện | Không mặc định tương đương null |
| null | Field hiện diện nhưng không có giá trị | Có thể khác missing theo schema |
| Empty string | Chuỗi có độ dài 0 | Khác null nếu kiểu là string |
| Empty array | Collection hiện diện nhưng không có phần tử | Khác missing |
| Empty object | Object hiện diện nhưng không có member | Khác null/missing |
| Default | Giá trị được áp dụng khi không cung cấp | Cần xem hợp đồng |

Ví dụ API có trường middleName:

- Missing có thể nghĩa là client không yêu cầu thay đổi.
- Null có thể nghĩa là xóa giá trị hiện tại.
- Empty string có thể là tên đệm rỗng.

Trong API PATCH, phân biệt này đặc biệt quan trọng. Nếu test normalize tất cả thành None, nó có thể che defect cập nhật dữ liệu.

### 6.2. Optional và nullable không giống nhau

- **Optional:** field có thể không xuất hiện.
- **Nullable:** field có thể xuất hiện với giá trị null.

Một field có thể vừa optional vừa nullable, hoặc chỉ một trong hai. Assertion cần bám schema:

~~~python
assert "middleName" in response
assert response["middleName"] is None
~~~

Hai assertion trên kiểm tra field hiện diện và có null. Nếu contract cho phép field vắng mặt, không nên yêu cầu nó luôn hiện diện.

### 6.3. Default value

Nếu API không nhận locale, sản phẩm có thể dùng default vi-VN. Test nên kiểm tra:

- Field vắng mặt thì default có được áp dụng?
- Field null có dùng default hay bị từ chối?
- Field empty có được xem là thiếu hay là giá trị hợp lệ?
- Default có thay đổi theo tenant hoặc user không?

Không suy đoán default từ môi trường hiện tại. Expected phải lấy từ contract hoặc policy.

## 7. Normalization: khi nào được chuẩn hóa trước khi so sánh?

Normalization biến các biểu diễn được xem là tương đương theo hợp đồng về dạng chuẩn trước khi so sánh. Nó hữu ích, nhưng có thể làm mất thông tin.

### 7.1. Các dạng normalization

- Chuẩn hóa timezone về UTC.
- Chuẩn hóa Unicode theo quy tắc được chấp thuận.
- Chuẩn hóa định dạng số hoặc decimal.
- Chuẩn hóa thứ tự key của object khi serialize.
- Chuẩn hóa đường dẫn hoặc separator theo nền tảng.
- Chuẩn hóa case cho identifier không phân biệt hoa/thường.

### 7.2. Nguyên tắc an toàn

1. Chỉ normalize khi contract cho phép.
2. Ghi rõ phép biến đổi.
3. Giữ raw actual để điều tra.
4. Không normalize field đang là mục tiêu kiểm tra.
5. Không bỏ qua khác biệt có ý nghĩa nghiệp vụ.

Ví dụ nếu test kiểm tra chữ ký HMAC, không được thay đổi thứ tự byte hoặc chuẩn hóa nội dung trước khi verify. Nếu test kiểm tra tên hiển thị theo Unicode normalization, cần xác định form chuẩn mà sản phẩm cam kết.

### 7.3. So sánh đường dẫn và URL

Đường dẫn file có thể khác separator giữa Windows và Linux; URL có thể khác encoding hoặc trailing slash. Trước khi normalize, xác định hợp đồng:

- Path là logical identifier hay filesystem path?
- URL có phân biệt query parameter order không?
- Percent-encoding nào được chấp nhận?
- Trailing slash có thay đổi resource không?

Không bỏ query parameter hoặc fragment nếu nó ảnh hưởng tới hành vi.

## 8. Tolerance và phép so sánh gần đúng

### 8.1. Absolute tolerance

Phù hợp khi sai số cho phép gần như cố định:

\[
|actual - expected| \leq \epsilon
\]

Ví dụ phép đo cảm biến có sai số tối đa 0,2 đơn vị.

### 8.2. Relative tolerance

Phù hợp khi sai số cho phép tỷ lệ với độ lớn:

\[
|actual - expected| \leq r \times |expected|
\]

Với expected gần 0, cần thêm absolute floor:

\[
|actual - expected| \leq \max(\epsilon, r \times |expected|)
\]

Các tham số phải có nguồn từ độ chính xác, yêu cầu hoặc phương pháp đo.

### 8.3. Range assertion

Nếu expected là một miền:

~~~python
assert lower_bound <= actual <= upper_bound
~~~

Phải định nghĩa biên inclusive hay exclusive. Ví dụ “không vượt 2 giây” khác “nhỏ hơn 2 giây”.

### 8.4. Tolerance không thay thế kiểm tra semantics

Không dùng tolerance để:

- Chấp nhận số tiền sai.
- Bỏ qua một đơn vị hàng hóa bị thiếu.
- Bỏ qua timestamp vượt deadline.
- Che sai lệch quyền truy cập.
- Làm giảm yêu cầu chính xác của identifier.

Tolerance chỉ dành cho đại lượng có sai số hợp lệ và đã được định nghĩa.

## 9. Invariant và assertion dựa trên quan hệ

Không phải lúc nào cũng biết trước toàn bộ giá trị expected. Có thể kiểm tra quan hệ phải đúng giữa nhiều field hoặc nhiều bản ghi.

Ví dụ:

- subtotal trừ discount cộng shipping bằng total.
- Tổng refund không vượt tổng đã thanh toán.
- Mọi item trong order đều thuộc cùng order ID.
- Một student/assignment chỉ có tối đa một submission CONFIRMED.
- Người không có quyền không làm thay đổi resource.
- Mỗi event có correlation ID liên kết với operation tương ứng.

### 9.1. Invariant giữa nhiều object

~~~python
assert order.total == (
    order.subtotal - order.discount + order.shipping
)
assert sum(refund.amount for refund in refunds) <= payment.amount
~~~

Các phép tính trong ví dụ cần dùng kiểu tiền tệ chính xác và quy tắc làm tròn đã thống nhất.

### 9.2. Referential integrity

Khi API trả order cùng items, kiểm tra:

- Mỗi item tham chiếu đúng order.
- Product ID tồn tại trong fixture.
- Quantity hợp lệ.
- Không có item trùng ngoài quy tắc.
- Tổng tiền khớp với các dòng và phí.

Một response có schema đúng vẫn có thể có liên kết sai giữa các object.

### 9.3. Metamorphic relation

Khi không dễ biết expected chính xác cho từng input, có thể kiểm tra quan hệ giữa nhiều lần chạy:

- Tăng quantity từ 1 lên 2 làm subtotal tăng theo giá đơn vị, nếu không có quy tắc khác.
- Đảo thứ tự các item không làm thay đổi tổng nếu thứ tự không có ý nghĩa.
- Cùng idempotency key không tạo kết quả nghiệp vụ thứ hai.
- Thêm quyền không liên quan không làm mất quyền hiện có.

Metamorphic testing cần quan hệ được suy ra từ rule độc lập. Không tự đặt quan hệ có thể không đúng với nghiệp vụ.

## 10. Snapshot và golden-file assertions

Snapshot testing lưu một biểu diễn tham chiếu rồi so kết quả mới với snapshot. Nó hữu ích cho:

- Cấu trúc JSON phức tạp.
- UI rendering.
- Nội dung tài liệu hoặc báo cáo.
- Serialization.
- Kết quả chuyển đổi dữ liệu.

### 10.1. Snapshot có thể giúp gì?

- Phát hiện thay đổi ngoài dự kiến ở nhiều field.
- Dễ review diff.
- Giảm việc viết assertion cho mọi thuộc tính nhỏ.
- Giữ ví dụ đầu ra đã được duyệt.

### 10.2. Rủi ro snapshot

- Snapshot cũ có thể đã sai.
- Trường động làm test flaky.
- Reviewer có thể chấp nhận update mà không hiểu thay đổi.
- Snapshot quá lớn khiến diff khó đọc.
- Test có thể phụ thuộc chi tiết implementation không thuộc contract.

### 10.3. Quy trình cập nhật snapshot

1. Chạy test và xem diff.
2. Xác định thay đổi có đúng yêu cầu không.
3. Kiểm tra trường động và dữ liệu nhạy cảm.
4. Review bởi người hiểu test basis.
5. Cập nhật snapshot có chủ đích.
6. Lưu lý do trong review/commit.

Không dùng chế độ update all snapshots để làm suite xanh mà không xem xét diff.

## 11. Schema assertions và contract validation

Schema assertion kiểm tra hình dạng dữ liệu; contract validation kiểm tra giao tiếp theo thỏa thuận giữa consumer và provider.

### 11.1. Kiểm tra cấu trúc

Ví dụ schema JSON khái quát:

~~~json
{
  "type": "object",
  "required": ["id", "status", "total", "currency"],
  "properties": {
    "id": {"type": "string"},
    "status": {
      "type": "string",
      "enum": ["PENDING", "CONFIRMED", "REJECTED"]
    },
    "total": {"type": "integer", "minimum": 0},
    "currency": {"type": "string", "minLength": 3, "maxLength": 3}
  }
}
~~~

Schema này là minh họa. Schema thực tế phải theo contract đã duyệt, gồm quy tắc additional properties, format, nullable và versioning.

### 11.2. Schema PASS không có nghĩa nghiệp vụ PASS

Payload sau có thể hợp schema nhưng sai nghiệp vụ:

~~~json
{
  "id": "ORD-104",
  "status": "CONFIRMED",
  "total": 250000,
  "currency": "VND"
}
~~~

Nếu expected total là 245.000 VND, schema PASS nhưng business assertion FAIL. Cần dùng cả hai loại assertion.

### 11.3. Backward compatibility

Khi provider thêm field optional, consumer cũ có thể vẫn phải hoạt động. Test không nên fail chỉ vì xuất hiện field mới nếu contract cho phép. Ngược lại, nếu provider xóa field bắt buộc hoặc đổi enum, contract test cần phát hiện.

## 12. Failure diagnostics: làm cho assertion thất bại dễ hiểu

Một assertion FAIL chỉ hữu ích khi người đọc biết sai lệch ở đâu.

### 12.1. Failure message tốt

Nên có:

- Tên condition hoặc assertion.
- Expected và actual.
- Đường dẫn field/index.
- Đơn vị và tolerance nếu có.
- Entity ID, test run ID hoặc correlation ID.
- Nguồn actual và build/environment.

Ví dụ:

~~~text
Assertion failed: order.items[1].quantity
Expected: 2
Actual:   1
Order ID: ORD-104
Test run: RUN-2026-014
Requirement: REQ-ORDER-12
~~~

### 12.2. Diff cho collection

Khi collection lớn, báo:

- Phần tử thiếu.
- Phần tử thừa.
- Phần tử trùng.
- Sai thứ tự.
- Field khác nhau trong object.

Không chỉ in hai danh sách hàng trăm phần tử nếu có thể tạo diff tập trung.

### 12.3. Bảo vệ dữ liệu nhạy cảm trong diagnostics

Failure message và artifact có thể được lưu lâu hoặc chia sẻ rộng. Cần che:

- Password, token, cookie, private key.
- Dữ liệu cá nhân không cần thiết.
- Nội dung bài nộp hoặc thông tin thanh toán thật.
- Header nhạy cảm và secret trong URL.

Giữ identifier giả hoặc correlation ID để điều tra mà không lộ dữ liệu.

## 13. Over-assertion và under-assertion

### 13.1. Over-assertion: kiểm tra quá nhiều chi tiết không thuộc hợp đồng

Ví dụ test API chỉ cần xác nhận order CONFIRMED nhưng lại assert:

- Thứ tự key JSON.
- Exact timestamp đến microsecond.
- Internal field không public.
- Thứ tự collection không được quy định.
- Câu chữ log nội bộ.

Hậu quả: test dễ fail khi refactor hoặc thay đổi không ảnh hưởng hành vi người dùng. Cách khắc phục là giữ assertion gắn với requirement, contract và risk.

### 13.2. Under-assertion: kiểm tra quá ít

Ví dụ chỉ kiểm tra HTTP 200, không kiểm tra:

- Order status.
- Total.
- Owner.
- Side effect.
- Dữ liệu không được lộ.

Hậu quả: defect nghiêm trọng có thể đi qua. Cách khắc phục là liệt kê các condition và invariant có ý nghĩa, đặc biệt với dữ liệu, tiền, quyền và trạng thái.

### 13.3. Assertion phụ thuộc implementation

Không dùng chính hàm đang kiểm thử để tạo expected. Không assert lời gọi private method chỉ vì hiện tại code có method đó, trừ khi mục tiêu là một contract nội bộ được quản lý. Ưu tiên quan sát hành vi qua public boundary và dùng white-box assertion có lý do.

## 14. Ví dụ xuyên suốt: assertion cho API danh sách bài nộp

### 14.1. Hợp đồng giả định

API trả danh sách bài nộp của một bài tập:

- Chỉ người có quyền mới xem được.
- Mỗi submission có id, studentId, status, submittedAt.
- Kết quả sắp xếp giảm dần theo submittedAt.
- Mỗi student chỉ có một submission CONFIRMED cho assignment.
- Field feedback optional; khi chưa có nhận xét, provider có thể bỏ field hoặc trả null theo schema version đã chọn.

### 14.2. Expected fixture

~~~json
[
  {
    "id": "SUB-103",
    "studentId": "STU-03",
    "status": "CONFIRMED",
    "submittedAt": "2026-12-14T09:30:00Z"
  },
  {
    "id": "SUB-102",
    "studentId": "STU-02",
    "status": "CONFIRMED",
    "submittedAt": "2026-12-14T09:20:00Z",
    "feedback": null
  },
  {
    "id": "SUB-101",
    "studentId": "STU-01",
    "status": "PENDING",
    "submittedAt": "2026-12-14T09:10:00Z"
  }
]
~~~

### 14.3. Assertions theo semantics

**Thứ tự:**

~~~python
times = [parse_time(x["submittedAt"]) for x in actual]
assert times == sorted(times, reverse=True)
~~~

**ID duy nhất:**

~~~python
ids = [x["id"] for x in actual]
assert len(ids) == len(set(ids))
~~~

**Trạng thái hợp lệ:**

~~~python
allowed = {"PENDING", "CONFIRMED", "REJECTED"}
assert all(x["status"] in allowed for x in actual)
~~~

**Không có submission CONFIRMED trùng student:**

~~~python
confirmed_students = [
    x["studentId"] for x in actual
    if x["status"] == "CONFIRMED"
]
assert len(confirmed_students) == len(set(confirmed_students))
~~~

**Field feedback:**

Nếu schema version cho phép missing hoặc null, assertion phải chấp nhận đúng hai trạng thái đó; nếu version yêu cầu field luôn hiện diện, cần assert presence. Không được tùy tiện biến missing thành null trong normalization.

### 14.4. Assertion quyền truy cập

Khi người không có quyền gọi API:

- Assert status theo contract (ví dụ 403 hoặc 404).
- Assert response không chứa submission IDs hoặc dữ liệu riêng tư.
- Assert không tạo audit success hoặc side effect sai.
- Assert dữ liệu không thay đổi.

Chỉ kiểm tra status code có thể bỏ sót trường hợp response 403 nhưng vẫn lộ dữ liệu trong body.

## 15. Bài tập thực hành: chọn phép so sánh phù hợp

Một API trả kết quả đơn hàng:

~~~json
{
  "id": "ORD-200",
  "status": "CONFIRMED",
  "permissions": ["write", "read"],
  "items": [
    {"sku": "A-1", "quantity": 2},
    {"sku": "B-2", "quantity": 1}
  ],
  "total": 245000,
  "createdAt": "2026-12-14T09:30:00Z",
  "note": null
}
~~~

Expected theo contract:

- Status phải là CONFIRMED.
- Permissions là tập không có thứ tự và phải gồm read, write, không được gồm admin.
- Items là danh sách có thứ tự theo dòng giỏ hàng.
- Total chính xác là 245.000 VND.
- CreatedAt phải nằm trong khoảng từ lúc gửi request đến lúc nhận response.
- Note có thể missing hoặc null.

### Câu hỏi

1. Nên dùng phép so sánh nào cho permissions?
2. Có thể sort items trước khi so sánh không?
3. Dùng tolerance cho total có phù hợp không?
4. Kiểm tra createdAt bằng exact equality hay range?
5. Missing và null của note có được xem tương đương không?
6. Nêu hai assertion bổ sung giúp phát hiện defect mà status CONFIRMED chưa thể chứng minh.

### Lời giải định hướng

**1. Permissions:** dùng set equality nếu expected yêu cầu đúng hai quyền; nếu chỉ yêu cầu hai quyền bắt buộc và cho phép quyền khác, dùng subset nhưng phải kiểm tra tập quyền cấm riêng. Vì contract nói không được có admin, assertion cần kiểm tra disjoint với tập admin.

**2. Items:** không sort nếu thứ tự theo dòng giỏ hàng là một phần của contract. So sánh sequence theo thứ tự hoặc theo index.

**3. Total:** không dùng tolerance vì tiền phải chính xác theo đơn vị và quy tắc tiền tệ. So sánh exact với kiểu số/decimal phù hợp.

**4. CreatedAt:** dùng range assertion vì timestamp được sinh trong quá trình request, không biết trước exact value. Phải thống nhất timezone và precision.

**5. Note:** theo contract, missing hoặc null đều được phép; có thể chấp nhận cả hai cho condition này. Nếu test riêng semantics PATCH hoặc phân biệt xóa/không cập nhật, phải kiểm tra chính xác presence.

**6. Assertion bổ sung:** kiểm tra total bằng tổng dòng hàng và các khoản phí/chiết khấu theo oracle độc lập; kiểm tra ID duy nhất và mỗi SKU/quantity đúng; kiểm tra quyền người gọi; kiểm tra dữ liệu được lưu trong nguồn có thẩm quyền.

## 16. Checklist viết assertion có ý nghĩa

### Semantics

- [ ] Đã xác định kiểu dữ liệu và ý nghĩa của collection?
- [ ] Thứ tự có thuộc hợp đồng không?
- [ ] Phần tử trùng có được phép không?
- [ ] Equality, membership, subset, multiset hay range phù hợp?
- [ ] Missing, null, empty và default đã được phân biệt?

### Giá trị và cấu trúc

- [ ] Numeric type, đơn vị, precision và rounding rõ?
- [ ] Timezone, timestamp precision và boundary rõ?
- [ ] JSON/object được parse và so theo semantics?
- [ ] Schema assertion được kết hợp với business assertion?
- [ ] Trường động được kiểm tra bằng pattern/range thay vì bỏ qua toàn bộ?

### Oracle và normalization

- [ ] Expected có nguồn độc lập và phiên bản rõ?
- [ ] Normalization được hợp đồng cho phép?
- [ ] Raw actual vẫn được giữ để điều tra?
- [ ] Tolerance có căn cứ và không che defect?
- [ ] Snapshot được review trước khi cập nhật?

### Diagnostics và coverage

- [ ] Assertion gắn với một condition có ý nghĩa?
- [ ] Failure message chỉ ra field/path, expected và actual?
- [ ] Diff cho collection chỉ ra missing/extra/duplicate/order?
- [ ] Evidence được gắn với build, fixture và run ID?
- [ ] Dữ liệu nhạy cảm được che trong log và report?
- [ ] Có tránh over-assertion và under-assertion?

**Ghi nhớ:** assertion đáng tin cậy phải so sánh theo ý nghĩa mà requirement hoặc contract cam kết. Scalar có thể cần equality hoặc tolerance; collection có thể là sequence, set hoặc multiset; object cần kiểm tra field và cấu trúc; missing, null, empty và default phải được phân biệt. Chuẩn hóa chỉ khi được phép, giữ raw evidence, viết diff dễ hiểu và kiểm tra đủ các invariant quan trọng. Mục tiêu không phải làm mọi test xanh, mà là làm cho mỗi PASS/FAIL phản ánh đúng điều đã được kiểm chứng.
