# Chuyển chính sách giảm giá hoặc phân quyền thành bảng quyết định

Trong **VALIDATION_TESTING_TEST_DESIGN**, nhiều kết quả nghiệp vụ phụ thuộc đồng thời vào một số điều kiện. Một đơn hàng có được giảm giá hay không có thể phụ thuộc vào hạng thành viên, giá trị đơn, hiệu lực coupon, nhóm sản phẩm và quy tắc cộng dồn ưu đãi. Một người dùng có được đọc hoặc sửa tài nguyên hay không có thể phụ thuộc vào danh tính, vai trò, tenant, quyền trên đối tượng và trạng thái tài nguyên. Nếu viết test theo từng câu mô tả riêng lẻ, nhóm dễ bỏ sót tổ hợp điều kiện, tạo expected không nhất quán hoặc lặp test mà không tăng coverage.

Bảng quyết định (decision table) chuyển chính sách thành các điều kiện và hành động có thể kiểm tra. Mỗi cột biểu diễn một rule: một tổ hợp điều kiện và kết quả tương ứng. Bảng giúp nhìn thấy nhánh còn thiếu, rule chồng lấn, điều kiện không thể xảy ra và kết quả mâu thuẫn trước khi viết test case.

Bài học này hướng dẫn chuyển một chính sách giảm giá hoặc phân quyền thành decision table, rút ra các trường hợp kiểm thử, chọn dữ liệu đại diện và duy trì truy vết. Ví dụ sử dụng chính sách giảm giá và chính sách truy cập để minh họa cùng một phương pháp trong hai miền nghiệp vụ.

Sau bài học, người học có thể:

- Tách chính sách dạng văn bản thành điều kiện, giá trị và hành động.
- Xác định các rule và tổ hợp điều kiện có ý nghĩa.
- Dùng ký hiệu Có/Không, giá trị cụ thể và don't care đúng cách.
- Phát hiện rule thiếu, chồng lấn, mâu thuẫn hoặc không thể xảy ra.
- Rút gọn bảng mà vẫn giữ coverage của các quyết định quan trọng.
- Chuyển mỗi rule thành test case với precondition, input, action và expected result.
- Chọn dữ liệu biên và dữ liệu phân biệt các rule.
- Kiểm tra thứ tự ưu tiên và điều kiện loại trừ.
- Áp dụng bảng quyết định cho giảm giá và phân quyền.
- Liên kết policy, rule, risk, test case và bằng chứng.

## 1. Khi nào nên dùng bảng quyết định?

Bảng quyết định phù hợp khi kết quả phụ thuộc vào nhiều điều kiện kết hợp. Nó đặc biệt hữu ích với chính sách có câu như “nếu A và B, trừ khi C, nhưng nếu D thì...”.

### Ví dụ chính sách giảm giá

- Thành viên VIP được giảm 10%.
- Thành viên thường được giảm 5%.
- Khách không phải thành viên không được giảm theo hạng.
- Đơn phải đạt mức tối thiểu mới được áp dụng ưu đãi.
- Một số sản phẩm bị loại trừ.
- Coupon có thể có điều kiện riêng và quy tắc cộng dồn.

Chỉ kiểm tra một đơn VIP có thể không phát hiện lỗi khi coupon hết hạn, đơn chưa đạt ngưỡng hoặc sản phẩm thuộc nhóm loại trừ.

### Ví dụ chính sách phân quyền

- User đã xác thực mới được truy cập.
- User phải có quyền phù hợp với hành động.
- Tài nguyên phải thuộc tenant hoặc phạm vi được phép.
- Một số trạng thái tài nguyên chỉ cho phép đọc.
- Admin có thể có quyền rộng hơn trong tenant của mình, nhưng không mặc nhiên có quyền cross-tenant.

Một test chỉ kiểm tra role có thể bỏ sót lỗi object-level authorization hoặc tenant isolation.

### Dấu hiệu nên lập decision table

- Có từ hai điều kiện nghiệp vụ trở lên ảnh hưởng tới kết quả.
- Các điều kiện có thể kết hợp theo nhiều cách.
- Có ngoại lệ hoặc rule ưu tiên.
- Nhóm khó liệt kê hết nhánh bằng văn xuôi.
- Các test hiện tại có expected không thống nhất.
- Cần chứng minh từng rule đã có test đại diện.

Nếu chỉ có một điều kiện đơn giản với hai kết quả, một vài test trực tiếp có thể đủ. Không cần tạo bảng phức tạp cho một quy tắc không có tổ hợp.

## 2. Thành phần của bảng quyết định

Một bảng quyết định thường có bốn phần:

1. Điều kiện (conditions): yếu tố ảnh hưởng tới quyết định.
2. Giá trị điều kiện (condition entries): giá trị của từng điều kiện trong mỗi rule.
3. Hành động (actions): kết quả hệ thống phải thực hiện.
4. Rule: một cột kết hợp các giá trị điều kiện và xác định hành động.

### Ví dụ cấu trúc

| Thành phần | Rule 1 | Rule 2 | Rule 3 |
|---|---|---|---|
| Điều kiện A | Có | Có | Không |
| Điều kiện B | Có | Không | — |
| Hành động X | Thực hiện | Không | Không |
| Hành động Y | Không | Thực hiện | Thực hiện |

Ký hiệu “—” nghĩa là điều kiện không ảnh hưởng tới rule đó (don't care). Nó không có nghĩa dữ liệu bị thiếu hoặc không biết giá trị.

Mỗi cột cần trả lời: điều kiện nào phải đúng, điều kiện nào phải sai, điều kiện nào không ảnh hưởng, hành động nào phải xảy ra và hành động nào bị cấm. Nếu không thể diễn giải một cột thành câu nghiệp vụ rõ ràng, cần xem lại cách chia điều kiện hoặc cách rút gọn.

### Phân biệt condition và action

“User có role ADMIN” là điều kiện đầu vào. “Cho phép cập nhật” là hành động/quyết định. Không đặt kết quả mong muốn vào phần condition vì như vậy bảng sẽ giả định trước kết luận.

## 3. Chuyển chính sách văn bản thành điều kiện

Trước khi lập bảng, tách câu chính sách thành các mệnh đề có thể xác định giá trị.

### Bước 1: xác định quyết định cuối

Viết kết quả cần quyết định bằng một câu:

- Có áp dụng discount không?
- Discount rate là bao nhiêu?
- Có cho phép hành động không?
- Có được đọc, tạo, sửa hoặc xóa tài nguyên không?
- Có yêu cầu phê duyệt bổ sung không?

Nếu chính sách tạo ra nhiều kết quả độc lập, có thể cần nhiều action rows hoặc nhiều decision table liên kết.

### Bước 2: tách điều kiện

Ví dụ: “Áp dụng giảm giá thành viên nếu tài khoản đang hoạt động, đơn đạt ngưỡng và sản phẩm không bị loại trừ.”

Điều kiện:

- Là thành viên?
- Tài khoản đang hoạt động?
- Đơn đạt ngưỡng?
- Sản phẩm có bị loại trừ?

### Bước 3: xác định miền giá trị

| Điều kiện | Giá trị có thể |
|---|---|
| Hạng thành viên | VIP, STANDARD, NONE |
| Tài khoản hoạt động | Có, Không |
| Đơn đạt ngưỡng | Có, Không |
| Sản phẩm bị loại trừ | Có, Không |

Không dùng Có/Không cho một điều kiện có ba hoặc nhiều trạng thái nếu điều đó làm mất khác biệt nghiệp vụ.

### Bước 4: xác định hành động

Ví dụ: áp dụng giảm 10%, áp dụng giảm 5%, không áp dụng giảm giá, từ chối yêu cầu, yêu cầu phê duyệt hoặc cho phép đọc nhưng không cho phép sửa.

### Bước 5: ghi giả định và câu hỏi chưa rõ

Nếu chính sách không nói rõ coupon có cộng dồn với discount thành viên hay không, không tự chọn cách tính. Ghi đây là điểm cần xác nhận. Một bảng quyết định tốt làm lộ chỗ chưa rõ thay vì che nó bằng giả định.

## 4. Quy tắc viết điều kiện tốt

Điều kiện cần độc lập về ý nghĩa, có miền giá trị rõ và có thể xác định trước khi thực hiện hành động.

### Tránh condition gộp nhiều ý

Không nên dùng một điều kiện “user hợp lệ” nếu nó gộp:

- Đã xác thực.
- Tài khoản hoạt động.
- Có role phù hợp.
- Có quyền trên resource.
- Thuộc tenant đúng.

Tách thành các điều kiện riêng giúp thấy chính xác rule nào quyết định kết quả và test nào còn thiếu.

### Tránh điều kiện trùng ý

“User đã đăng nhập” và “token hợp lệ” có thể liên quan nhưng không nhất thiết tương đương. Token hợp lệ là một bằng chứng xác thực; trạng thái đăng nhập có thể có thêm session, revocation hoặc context. Chỉ hợp nhất khi policy xác định chúng là cùng một predicate.

### Dùng điều kiện có thể quan sát

“Khách hàng tốt” quá mơ hồ. Thay bằng thuộc tính có thể xác định, ví dụ LoyaltyTier = GOLD, AccountStatus = ACTIVE hoặc RiskScore nhỏ hơn ngưỡng đã được phê duyệt. Không tạo ngưỡng số nếu policy chưa quy định.

### Phân biệt trạng thái và sự kiện

“Payment đã capture” là trạng thái hoặc kết quả đã được xác nhận. “Nhận callback PaymentCaptured” là sự kiện. Hai khái niệm có thể khác nhau nếu callback đến lặp hoặc sai thứ tự. Chọn đúng loại condition theo policy.

## 5. Lập bảng quyết định đầy đủ trước khi rút gọn

Với n điều kiện Boolean, số tổ hợp lý thuyết là 2^n. Nếu có điều kiện nhiều giá trị, số tổ hợp là tích số giá trị của từng điều kiện. Không phải tất cả tổ hợp đều hợp lệ, nhưng bảng ban đầu giúp phát hiện những trường hợp chưa được xem xét.

### Ví dụ hai điều kiện

Chính sách: chỉ cho phép cập nhật khi user đã xác thực và có quyền EDIT.

| Condition | Rule 1 | Rule 2 | Rule 3 | Rule 4 |
|---|---|---|---|---|
| Đã xác thực? | Có | Có | Không | Không |
| Có quyền EDIT? | Có | Không | Có | Không |
| Cho phép cập nhật? | Có | Không | Không | Không |

Bảng liệt kê đủ bốn tổ hợp. Nó cho thấy xác thực và quyền đều cần thiết.

### Điều kiện không thể xảy ra

Nếu một tổ hợp không thể tồn tại theo mô hình, ghi rõ lý do. Ví dụ, nếu hệ thống không thể cấp quyền cho principal chưa xác thực, tổ hợp “chưa xác thực nhưng có permission context hợp lệ” có thể không phải trạng thái sản phẩm có thể tạo. Tuy vậy, vẫn có thể cần test request giả mạo claim để xác minh server không tin dữ liệu do client tự gửi.

Không bỏ tổ hợp chỉ vì nó hiếm; phải có căn cứ mô hình hoặc kiến trúc.

### Phân loại tổ hợp

- Valid: có thể xảy ra trong hệ thống.
- Invalid by model: bị ràng buộc dữ liệu hoặc state model ngăn.
- Adversarial input: dữ liệu cố ý giả mạo để kiểm tra boundary.
- Unknown: chưa đủ thông tin.

Unknown cần được làm rõ hoặc quản lý như giả định; không tự coi là invalid.

## 6. Rút gọn bảng bằng don't care và rule grouping

Sau khi liệt kê tổ hợp, có thể rút gọn các cột tương đương. Rút gọn làm bảng dễ đọc và giúp tạo test đại diện, nhưng không được che mất điều kiện có ảnh hưởng.

### Don't care

Nếu một điều kiện không ảnh hưởng đến kết quả của một rule, dùng “—”.

Ví dụ: khi user chưa xác thực, quyết định luôn là DENY dù user có claim role nào:

| Condition | Rule 1 |
|---|---|
| Đã xác thực? | Không |
| Có role EDIT? | — |
| Có quyền trên object? | — |
| Decision | DENY |

Điều này có nghĩa các điều kiện còn lại không thay đổi kết quả trong rule này. Test có thể chọn một đại diện, nhưng vẫn cần kiểm tra server không tin claim do client giả mạo nếu đó là rủi ro riêng.

### Gộp rule tương đương

Nếu hai tổ hợp chỉ khác một condition mà action giống nhau, có thể gộp bằng don't care khi condition đó thực sự không ảnh hưởng:

| Condition | Rule A | Rule B | Rule gộp |
|---|---|---|---|
| Đã xác thực? | Có | Có | Có |
| Role EDIT? | Có | Không | — |
| Có object permission? | Không | Không | Không |
| Decision | DENY | DENY | DENY |

### Khi không được gộp

Không gộp nếu audit event, error code, response contract hoặc side effect khác nhau; nếu condition ảnh hưởng đến rủi ro; hoặc nếu cần chứng minh một security control cụ thể. Unauthenticated và authenticated-but-forbidden đều bị từ chối, nhưng có thể cần test riêng vì authentication failure và authorization failure là hai boundary khác nhau.

## 7. Phát hiện rule chồng lấn và mâu thuẫn

Một policy có thể có nhiều rule cùng khớp một input. Nếu action khác nhau, kết quả sẽ phụ thuộc thứ tự đánh giá hoặc implementation.

### Rule overlap

Ví dụ:
- Rule A: VIP được giảm 10%.
- Rule B: Coupon hợp lệ được giảm 15%.
- Chính sách chưa nói rõ có cộng dồn hay ưu tiên rule nào.

Một đơn VIP có coupon hợp lệ khớp cả hai rule. Chính sách chưa xác định kết quả.

### Rule conflict

Nếu cùng một tổ hợp điều kiện dẫn tới Rule A = ALLOW và Rule B = DENY, đây là mâu thuẫn cần giải quyết. Không dùng thứ tự dòng trong bảng để âm thầm chọn kết quả nếu policy chưa quy định precedence.

### Các câu hỏi review

- Các rule có điều kiện loại trừ nhau không?
- Một input có thể khớp nhiều rule không?
- Nếu nhiều rule khớp, rule nào ưu tiên?
- Có hành động nào phải cộng dồn không?
- Có rule mặc định khi không rule nào khớp không?
- Có rule nào không bao giờ khớp vì điều kiện mâu thuẫn không?

### Default rule

Đối với quyết định nhạy cảm, cần quy định rõ hành vi mặc định. Authorization thường dùng default deny: nếu không có rule allow phù hợp, từ chối. Với discount, default có thể là không áp dụng ưu đãi. Default phải xuất phát từ policy và được thể hiện trong bảng.

## 8. Ví dụ hoàn chỉnh: bảng quyết định cho chính sách giảm giá

Giả sử chính sách đã được chủ sở hữu nghiệp vụ xác nhận:

- Thành viên VIP có thể nhận giảm 10%.
- Thành viên STANDARD có thể nhận giảm 5%.
- Khách không phải thành viên không có giảm giá theo hạng.
- Tài khoản phải ACTIVE.
- Đơn phải có subtotal từ 500.000 trở lên.
- Sản phẩm bị loại trừ không được hưởng discount thành viên.
- Không có coupon trong phạm vi ví dụ này.

### Xác định conditions

| Mã | Điều kiện | Giá trị |
|---|---|---|
| C1 | Hạng thành viên | VIP, STANDARD, NONE |
| C2 | Tài khoản ACTIVE? | Có, Không |
| C3 | Subtotal đạt 500.000? | Có, Không |
| C4 | Có sản phẩm bị loại trừ? | Có, Không |

### Xác định actions

- A1: áp dụng giảm 10%.
- A2: áp dụng giảm 5%.
- A3: không áp dụng giảm giá thành viên.
- A4: từ chối thao tác nếu tài khoản không ACTIVE, theo giả định contract của ví dụ.

Nếu nghiệp vụ thực tế vẫn cho khách hàng inactive xem giá nhưng không checkout, cần tách “tính giá hiển thị” khỏi “cho phép đặt hàng”. Không dùng một action để gộp hai quyết định khác nhau.

### Bảng quyết định

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| C1: Hạng thành viên | VIP | VIP | STANDARD | STANDARD | NONE | — |
| C2: Tài khoản ACTIVE? | Có | Có | Có | Có | Có | Không |
| C3: Subtotal đạt ngưỡng? | Có | Không | Có | Không | Có/Không | — |
| C4: Có sản phẩm loại trừ? | Không | — | Không | — | — | — |
| A1: Giảm 10% | Có | Không | Không | Không | Không | Không |
| A2: Giảm 5% | Không | Không | Có | Không | Không | Không |
| A3: Không giảm thành viên | Không | Có | Không | Có | Có | — |
| A4: Từ chối thao tác | Không | Không | Không | Không | Không | Có |

Trong bảng, các rule dùng “—” khi điều kiện không ảnh hưởng đến quyết định. Cột R6 là rule inactive. Các giá trị trong bảng là ví dụ; cần xác nhận chính sách thực tế trước khi dùng.

### Chọn test data

| Test ID | Hạng | ACTIVE | Subtotal | Có sản phẩm loại trừ? | Expected |
|---|---|---|---:|---|---|
| TC-DISC-01 | VIP | Có | 600.000 | Không | Giảm 10% |
| TC-DISC-02 | VIP | Có | 499.999 | Không | Không giảm |
| TC-DISC-03 | STANDARD | Có | 600.000 | Không | Giảm 5% |
| TC-DISC-04 | STANDARD | Có | 499.999 | Không | Không giảm |
| TC-DISC-05 | NONE | Có | 600.000 | Không | Không giảm |
| TC-DISC-06 | VIP | Có | 600.000 | Có | Không giảm thành viên |
| TC-DISC-07 | VIP | Không | 600.000 | Không | Từ chối theo policy |

### Kiểm tra boundary

Với ngưỡng 500.000:
- 499.999: dưới ngưỡng.
- 500.000: đúng ngưỡng.
- 500.001: trên ngưỡng.

TC-DISC-01 với 600.000 không chứng minh điều kiện “từ 500.000 trở lên”. Cần có test đúng biên 500.000.

### Expected result chi tiết

Không chỉ assert discount rate. Có thể cần kiểm tra:
- Discount amount được tính đúng.
- Subtotal không bị thay đổi.
- Total sau discount đúng theo quy tắc làm tròn.
- Không áp dụng đồng thời hai mức discount nếu policy cấm cộng dồn.
- Tài khoản inactive không tạo order nếu action là từ chối checkout.

Nếu policy có tax, coupon hoặc rounding, chúng là các quy tắc liên quan cần được mô hình hóa riêng hoặc thêm điều kiện/action có chủ đích.

## 9. Ví dụ hoàn chỉnh: bảng quyết định cho phân quyền

Giả sử policy:

- Principal phải được xác thực.
- User có thể đọc tài nguyên nếu tài nguyên thuộc tenant của mình và có quyền READ.
- User có thể sửa tài nguyên nếu tài nguyên thuộc tenant của mình, có quyền EDIT và trạng thái tài nguyên là DRAFT.
- ADMIN trong tenant có thể đọc và sửa tài nguyên trong tenant đó.
- Không có quyền cross-tenant.
- Mặc định DENY.

### Xác định conditions

| Mã | Điều kiện | Giá trị |
|---|---|---|
| C1 | Principal đã xác thực? | Có, Không |
| C2 | Tài nguyên cùng tenant? | Có, Không |
| C3 | Có quyền READ? | Có, Không |
| C4 | Có quyền EDIT? | Có, Không |
| C5 | Actor là ADMIN trong tenant? | Có, Không |
| C6 | Resource state là DRAFT? | Có, Không |
| C7 | Action | READ, UPDATE |

Action là đầu vào được chọn cho một lần đánh giá; có thể lập hai bảng riêng cho READ và UPDATE để không trộn các kết quả.

### Decision table cho READ

| Condition / Action | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| C1: Authenticated? | Không | Có | Có | Có |
| C2: Same tenant? | — | Không | Có | Có |
| C3: READ permission? | — | — | Có | Không |
| C5: Tenant ADMIN? | — | — | — | Có |
| A1: ALLOW READ | Không | Không | Có | Có |
| A2: DENY | Có | Có | Không | Không |

R4 biểu diễn admin trong tenant có thể đọc theo policy. Cần kiểm tra admin ở tenant khác vẫn bị deny, vì quyền admin không vượt tenant boundary.

### Decision table cho UPDATE

| Condition / Action | U1 | U2 | U3 | U4 | U5 |
|---|---|---|---|---|---|
| C1: Authenticated? | Không | Có | Có | Có | Có |
| C2: Same tenant? | — | Không | Có | Có | Có |
| C4: EDIT permission? | — | — | Có | Không | — |
| C5: Tenant ADMIN? | — | — | — | — | Có |
| C6: Resource DRAFT? | — | — | Có | — | Có |
| A1: ALLOW UPDATE | Không | Không | Có | Không | Có |
| A2: DENY | Có | Có | Không | Có | Không |

Bảng này cần được đối chiếu với policy chi tiết: nếu admin vẫn phải tuân thủ trạng thái DRAFT thì U5 đúng; nếu admin có ngoại lệ được sửa trạng thái khác, cần bổ sung rule và test riêng. Không suy diễn quyền admin từ tên role.

### Bộ test đại diện

| Test ID | Actor/context | Resource | Action | Expected |
|---|---|---|---|---|
| TC-AUTH-01 | Chưa xác thực | Bất kỳ | READ | DENY |
| TC-AUTH-02 | User tenant A, có READ | Tài nguyên tenant B | READ | DENY |
| TC-AUTH-03 | User tenant A, có READ | Tài nguyên A | READ | ALLOW |
| TC-AUTH-04 | User tenant A, không có EDIT | Tài nguyên A ở DRAFT | UPDATE | DENY |
| TC-AUTH-05 | User tenant A, có EDIT | Tài nguyên A ở DRAFT | UPDATE | ALLOW |
| TC-AUTH-06 | User tenant A, có EDIT | Tài nguyên A không ở DRAFT | UPDATE | DENY |
| TC-AUTH-07 | Admin tenant A | Tài nguyên tenant B | READ/UPDATE | DENY |

### Kiểm tra không chỉ response

Với mọi trường hợp DENY, xác minh:
- Không trả nội dung tài nguyên ngoài quyền.
- Không thay đổi dữ liệu.
- Không phát event nghiệp vụ.
- Audit ghi đúng principal, resource, action và outcome nếu policy yêu cầu.

Với ALLOW, xác minh chỉ tài nguyên trong scope được truy cập và hành động đúng quyền được thực hiện.

## 10. Chuyển rule thành test case theo Arrange, Act, Assert

Mỗi rule được chuyển thành một test case hoặc một data row có thể thực thi.

### Arrange

Chuẩn bị actor, role, tenant hoặc membership; tài nguyên và trạng thái; input và giá trị biên; policy/configuration version; dependency nếu có.

### Act

Thực hiện một quyết định: tính discount, áp dụng coupon, đọc tài nguyên, cập nhật tài nguyên hoặc gửi request/command tương ứng.

### Assert

Kiểm tra decision hoặc response, giá trị discount hoặc quyền được cấp, persisted state, event và side effect, hành vi bị cấm, audit evidence nếu cần.

### Mẫu test case

~~~text
Test ID:
Policy ID:
Rule ID:
Requirement / Risk ID:

Arrange:
- Actor and context:
- Resource/order state:
- Condition values:
- Input:

Act:
- Operation:

Assert:
- Decision:
- Expected response/result:
- Expected state:
- Expected side effects:
- Forbidden side effects:
- Audit evidence:

Cleanup:
~~~

## 11. Từ bảng quyết định tới bộ test tối thiểu

Mục tiêu là chọn test đại diện cho các rule cần bảo vệ, đồng thời giữ test cho boundary và rủi ro đặc biệt.

### Rule coverage

Rule coverage yêu cầu mỗi rule có ít nhất một test thực thi. Nếu bảng có sáu rule hợp lệ, cần chứng minh sáu rule đều được kiểm tra hoặc giải thích vì sao một test parameterized có nhiều data row bao phủ chúng.

### Condition coverage

Condition coverage kiểm tra mỗi điều kiện nhận các giá trị quan trọng. Ví dụ, authenticated phải có cả Có và Không; same tenant phải có cả Có và Không.

Condition coverage riêng lẻ không bảo đảm mọi tổ hợp được kiểm tra. Một bộ test có thể chạm cả Có/Không của từng condition nhưng bỏ lỡ tương tác giữa hai condition.

### Rule/decision coverage

Mỗi cột rule cần được thực thi ít nhất một lần. Với chính sách có rủi ro cao, nên kiểm tra cả positive và negative rule.

### Boundary coverage

Decision table thường dùng điều kiện phân loại như “đạt ngưỡng”. Bổ sung test giá trị ngay dưới, đúng tại và ngay trên ngưỡng để xác minh predicate được tính đúng.

### Pairwise và tổ hợp rủi ro

Khi có nhiều condition, số tổ hợp tăng nhanh. Có thể dùng pairwise hoặc risk-based selection để giảm số test, nhưng không thay thế test cho rule nghiệp vụ quan trọng, không bỏ tổ hợp đã gây incident, không bỏ tổ hợp xung đột hoặc precedence, và không dùng pairwise để khẳng định mọi rule đã được kiểm tra.

Nếu chính sách có tương tác ba điều kiện quan trọng, cần test đúng tổ hợp đó dù pairwise không chọn.

### Một rule có thể cần nhiều test

Một rule “subtotal >= 500.000” có thể cần ít nhất ba test biên. Rule coverage là một chiều; boundary coverage là chiều khác. Đừng nhầm một test trên 600.000 với việc đã kiểm tra ngưỡng.

## 12. Phát hiện rule không đầy đủ hoặc không nhất quán

Bảng quyết định giúp phát hiện vấn đề trong chính sách trước khi test được triển khai.

### Rule thiếu

Một tổ hợp không có cột hoặc không khớp rule nào. Cần xác định đây là tổ hợp hợp lệ chưa có quyết định, trạng thái không thể xảy ra, trường hợp có default rule hay thiếu điều kiện trong mô hình.

### Rule chồng lấn

Một input khớp nhiều rule. Nếu actions giống nhau, có thể rút gọn sau khi xác minh. Nếu actions khác nhau, cần precedence hoặc làm rõ policy.

### Rule mâu thuẫn

Cùng một tổ hợp điều kiện nhưng có hai action đối lập. Ví dụ cùng user, resource, tenant và action vừa ALLOW vừa DENY.

### Rule không thể xảy ra

Điều kiện của một rule tự mâu thuẫn, chẳng hạn AccountStatus = ACTIVE và AccountStatus = LOCKED cùng lúc, Subtotal < 500.000 và Subtotal >= 500.000, hoặc resource thuộc hai tenant trong mô hình chỉ có một owner tenant.

Có thể đây là rule viết sai hoặc một trạng thái corruption test cần tạo có chủ đích. Ghi rõ ý định.

### Default behavior

Nếu không có rule nào khớp, cần biết hệ thống làm gì. Với authorization, default deny thường là nguyên tắc an toàn; với discount, default no discount có thể là chính sách. Phải xác nhận theo nguồn có thẩm quyền.

## 13. Kiểm tra thứ tự ưu tiên và ngoại lệ

Một số policy có rule tổng quát và rule đặc biệt. Bảng cần thể hiện precedence hoặc điều kiện loại trừ.

Ví dụ:
- Rule chung: user có EDIT được cập nhật tài nguyên DRAFT.
- Rule đặc biệt: tài nguyên LOCKED không được cập nhật bởi user thông thường.
- Rule đặc biệt hơn: compliance officer được phép đọc LOCKED nhưng không sửa.

Nếu không xác định thứ tự hoặc phạm vi, một user có thể khớp cả rule allow chung và rule deny đặc biệt.

Có thể biểu diễn bằng cách thêm điều kiện loại trừ vào rule chung, đánh dấu priority/precedence rõ, tách decision table theo loại hành động hoặc dùng default deny và chỉ liệt kê các trường hợp allow.

Test precedence cần có:
- Chỉ khớp rule chung.
- Chỉ khớp rule đặc biệt.
- Đồng thời thỏa điều kiện của rule chung và ngoại lệ.
- Điều kiện ngoại lệ gần đúng nhưng chưa thỏa.

Expected phải xác nhận rule nào thắng và vì sao.

## 14. Kiểm tra dữ liệu và fixture cho từng rule

Một bảng đúng vẫn có thể tạo test yếu nếu fixture không thể hiện đúng condition.

### Dữ liệu phải làm rõ điều kiện

Ví dụ test tenant:
- Principal có tenant A.
- Resource có tenant B.
- Permission READ được cấp cho principal trong tenant A.
- Không có cross-tenant exception.

Không chỉ tạo hai ID khác nhau rồi giả định chúng thuộc hai tenant khác nhau. Fixture cần biểu diễn quan hệ tenant rõ ràng.

### Kiểm tra dữ liệu biên

Với subtotal:
- Dùng số tiền có đơn vị và scale rõ.
- Xác định currency.
- Xác định tax/discount được tính trước hay sau threshold.
- Kiểm tra rounding.
- Tránh floating-point nếu domain dùng decimal hoặc integer minor units.

### Dữ liệu trạng thái

Với authorization, resource state phải được tạo qua factory hoặc fixture có trạng thái rõ. Không dùng một object đã bị test khác sửa.

### Fixture tối thiểu

Mỗi test chỉ cần actor, resource và policy condition liên quan. Fixture nhỏ làm cho rule dễ đọc hơn và giảm phụ thuộc.

## 15. Xác minh expected result và side effect

Decision table thường thể hiện quyết định chính, nhưng test cần kiểm tra những tác động theo sau.

### Với discount

Kiểm tra discount rate, discount amount, subtotal, total sau discount, rounding theo currency policy và việc không áp dụng ưu đãi trùng. Nếu checkout bị từ chối, kiểm tra order không được tạo hoặc không chuyển trạng thái trái phép.

### Với authorization

Kiểm tra ALLOW hoặc DENY theo policy, response theo API contract, không lộ dữ liệu ngoài scope, không cập nhật tài nguyên khi DENY, không phát event hoặc gọi dependency có side effect trái phép và audit record chính xác nếu yêu cầu.

Một request trả 403 nhưng dữ liệu vẫn bị sửa là lỗi. Một request trả 200 nhưng discount sai số tiền cũng là lỗi. Assertion cần theo dõi kết quả nghiệp vụ và bằng chứng persistence phù hợp.

## 16. Tối giản bảng và test suite có kiểm soát

Bảng đầy đủ có thể lớn. Rút gọn bằng don't care, rule grouping hoặc phân tách thành các bảng nhỏ, nhưng cần bảo toàn quyết định.

### Tách quyết định độc lập

Nếu workflow có hai quyết định: user có được truy cập không và nếu được truy cập thì có được sửa không, có thể tách thành hai decision table liên kết. Tránh một bảng khổng lồ vừa quyết định authentication, authorization, validation và business state nếu các quyết định có oracle riêng.

### Gộp rule khi tương đương

Chỉ gộp khi điều kiện khác biệt thực sự không ảnh hưởng, action và side effect giống nhau, không làm mất boundary hoặc risk coverage và có thể giải thích bằng don't care.

### Giữ test độc nhất

Không loại test nếu nó là trường hợp duy nhất bảo vệ một role hoặc tenant boundary, giá trị biên, exception/precedence rule, defect đã xảy ra hoặc side effect quan trọng.

### Đánh giá coverage trước và sau

Ghi số rule, condition value, boundary, risk và side effect được kiểm tra trước/sau khi tối giản. Số test giảm không tự chứng minh suite tốt hơn.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Gộp nhiều ý vào một condition | Không biết rule nào quyết định | Tách condition theo predicate |
| Dùng Có/Không cho condition nhiều trạng thái | Mất khác biệt nghiệp vụ | Liệt kê miền giá trị thực |
| Bỏ tổ hợp chưa nghĩ tới | Thiếu rule hoặc default behavior | Lập bảng đầy đủ trước khi rút gọn |
| Dùng don't care tùy tiện | Che mất nhánh có rủi ro | Chứng minh condition không ảnh hưởng |
| Không xác định precedence | Rule chồng lấn cho kết quả tùy implementation | Ghi priority hoặc làm rõ policy |
| Chỉ kiểm tra một rule allow | Bỏ sót default deny và negative cases | Test allow, deny và ngoại lệ |
| Chỉ assert status code | Bỏ sót sai dữ liệu hoặc side effect | Kiểm tra state, amount, event và audit |
| Bỏ qua boundary | Lỗi ngưỡng không được phát hiện | Test dưới, tại và trên biên |
| Dùng fixture không biểu diễn quan hệ | Test tenant/ownership không đáng tin | Tạo quan hệ rõ trong fixture |
| Coi pairwise là coverage đầy đủ | Bỏ sót rule kết hợp quan trọng | Giữ test cho interaction và risk đã biết |
| Tối giản chỉ để giảm số test | Mất bằng chứng độc lập | Đánh giá coverage delta |
| Dùng implementation làm nguồn expected | Có thể tái tạo cùng lỗi trong test oracle | Dùng policy được xác nhận |

## 18. Mẫu decision table và test case

### Mẫu decision table

| Conditions / Actions | R1 | R2 | R3 |
|---|---|---|---|
| C1: Điều kiện thứ nhất | Có | Không | — |
| C2: Điều kiện thứ hai | Có | — | Không |
| C3: Điều kiện thứ ba | Không | Có | — |
| A1: Hành động thứ nhất | Có | Không | Không |
| A2: Hành động thứ hai | Không | Có | Có |

### Mẫu mô tả rule

~~~text
Policy ID:
Rule ID:
Source/version:
Decision:

Conditions:
- C1:
- C2:
- C3:

Condition values:
- C1:
- C2:
- C3:

Action:
- A1:
- A2:

Precedence:
Default behavior:
Exceptions:
Assumptions/questions:
~~~

### Mẫu test case

~~~text
Test ID:
Policy ID:
Rule ID:
Requirement / Risk ID:

Arrange:
- Actor and context:
- Resource/order state:
- Condition values:
- Fixture:

Act:
- Operation:

Assert:
- Decision:
- Expected response/result:
- Expected persisted state:
- Expected side effects:
- Forbidden side effects:
- Audit/evidence:

Boundary/variant rationale:
Cleanup:
~~~

### Ma trận truy vết

| Policy | Rule | Test ID | Coverage dimension | Evidence |
|---|---|---|---|---|
| DISC-POLICY-01 | VIP + active + threshold + eligible product | TC-DISC-01 | Rule/positive | Discount amount and order total |
| DISC-POLICY-01 | Below threshold | TC-DISC-02 | Boundary/negative | No discount |
| DISC-POLICY-01 | Excluded product | TC-DISC-06 | Exception | Discount not applied |
| AUTH-POLICY-01 | Same tenant + READ permission | TC-AUTH-03 | Allow rule | Response and resource data |
| AUTH-POLICY-01 | Cross tenant | TC-AUTH-02 | Deny/security risk | No disclosure or state change |
| AUTH-POLICY-01 | Unauthenticated | TC-AUTH-01 | Authentication boundary | Deny and no side effect |

Các ID là ví dụ minh họa. Trong dự án thực tế, liên kết tới policy, requirement, risk và test ID đang được quản lý.

## 19. Quy trình chuyển chính sách thành decision table và test

1. **Chọn quyết định:** xác định kết quả nghiệp vụ cần tính hoặc cho phép.
2. **Chốt nguồn chuẩn:** lấy policy, requirement và phiên bản đã được xác nhận.
3. **Tách điều kiện:** chuyển câu văn thành các predicate có thể xác định.
4. **Xác định miền giá trị:** Có/Không, enum, khoảng số hoặc trạng thái.
5. **Xác định actions:** kết quả được phép, bị từ chối và side effect.
6. **Liệt kê tổ hợp:** tạo bảng đầy đủ trước khi rút gọn.
7. **Kiểm tra tính hợp lệ:** đánh dấu valid, impossible, adversarial hoặc unknown.
8. **Tìm overlap/conflict:** xác định rule chồng lấn, precedence và default.
9. **Rút gọn có căn cứ:** dùng don't care và gộp rule tương đương.
10. **Chọn test data:** đại diện từng rule, condition value, boundary và risk.
11. **Viết test case:** Arrange, Act, Assert với expected cụ thể.
12. **Xác minh side effect:** state, persistence, event, audit và hành vi bị cấm.
13. **Truy vết:** liên kết policy, rule, requirement, risk, test và evidence.
14. **Review coverage:** xác nhận không mất rule hoặc boundary khi tối giản.

## 20. Checklist trước khi hoàn tất

- [ ] Quyết định cần kiểm tra được mô tả rõ.
- [ ] Policy và phiên bản có thẩm quyền được xác định.
- [ ] Điều kiện được tách thành predicate độc lập, có thể quan sát.
- [ ] Miền giá trị của từng condition được liệt kê đầy đủ.
- [ ] Condition nhiều trạng thái không bị ép thành Boolean sai nghĩa.
- [ ] Actions và forbidden effects được xác định.
- [ ] Bảng có các rule cần thiết và default behavior rõ.
- [ ] Tổ hợp không thể xảy ra có lý do.
- [ ] Tổ hợp unknown được làm rõ hoặc ghi thành giả định.
- [ ] Rule overlap, conflict và precedence được xử lý.
- [ ] Don't care chỉ dùng khi condition thực sự không ảnh hưởng.
- [ ] Mỗi rule quan trọng có test đại diện.
- [ ] Condition coverage và boundary coverage được xem xét riêng.
- [ ] Các interaction có rủi ro cao được kiểm tra.
- [ ] Fixture biểu diễn đúng actor, resource, tenant và trạng thái.
- [ ] Expected result kiểm tra cả response và nghiệp vụ.
- [ ] Side effect, persistence và audit được xác minh khi cần.
- [ ] Test có Policy ID, Rule ID, Requirement ID, Risk ID và Test ID.
- [ ] Việc rút gọn không làm mất bằng chứng độc lập.

## Kết luận

Bảng quyết định biến chính sách nhiều điều kiện thành các rule có thể review và kiểm thử. Hãy bắt đầu từ quyết định cần đưa ra, tách predicate, xác định miền giá trị và actions, rồi liệt kê tổ hợp trước khi rút gọn. Kiểm tra rule thiếu, overlap, conflict, precedence và default behavior giúp phát hiện sự mơ hồ trước khi viết test. Khi mỗi rule được chuyển thành test có fixture đúng, expected cụ thể, boundary và side effect phù hợp, nhóm có thể chứng minh chính sách giảm giá hoặc phân quyền được thực thi nhất quán và có khả năng truy vết.
