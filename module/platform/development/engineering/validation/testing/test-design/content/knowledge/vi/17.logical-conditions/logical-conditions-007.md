# Quan hệ phụ thuộc khiến một số tổ hợp logic không khả thi

Khi thiết kế test cho nhiều điều kiện Boolean, không phải mọi tổ hợp `true` và `false` đều có thể xuất hiện trong một trạng thái hợp lệ của hệ thống. Một điều kiện có thể kéo theo điều kiện khác; hai điều kiện có thể loại trừ lẫn nhau; một cờ có thể được suy ra từ nhiều cờ khác; hoặc một hành động chỉ hợp lệ sau khi một sự kiện trước đó đã xảy ra. Những quan hệ này làm thu hẹp không gian tổ hợp có thể xảy ra.

Nếu giả định mọi điều kiện đều độc lập, nhóm có thể tạo ra các test setup mâu thuẫn với nghiệp vụ, tính sai mẫu số pairwise/condition coverage hoặc kết luận nhầm rằng còn thiếu test cho một tổ hợp không thể đạt. Ngược lại, nếu loại bỏ mọi tổ hợp bị quy tắc cấm mà không xét khả năng tiếp cận, nhóm có thể bỏ sót negative test quan trọng ở API hoặc đường nhập khác.

Trong **VALIDATION_TESTING_TEST_DESIGN**, các quan hệ logic cần được chuyển thành điều kiện đầu vào, expected result và liên kết truy vết rõ ràng. Bài viết này giải thích các dạng phụ thuộc phổ biến, cách xác định không gian tổ hợp khả thi và cách dùng chúng khi thiết kế test, đánh giá coverage và kiểm tra dữ liệu không nhất quán.

## 1. Tại sao các điều kiện không phải lúc nào cũng độc lập?

Với `n` điều kiện Boolean độc lập, có tối đa `2^n` tổ hợp. Nhưng trong hệ thống thực tế, điều kiện thường có quan hệ với nhau. Ví dụ:

- Một giao dịch được hoàn tiền thì trước đó phải có thanh toán thành công.
- Một người dùng có quyền quản trị hiệu lực thì phải được xác thực.
- Một giao dịch không thể vừa có kết quả cuối cùng là thành công vừa có kết quả cuối cùng là thất bại.
- Trạng thái `Đủ điều kiện` được tính từ các điều kiện xác minh danh tính và thu nhập.
- Thời điểm phê duyệt không thể sớm hơn thời điểm gửi yêu cầu.

Các quan hệ này giới hạn những bộ giá trị hợp lệ. Nếu tạo test bằng cách kết hợp mọi giá trị mà không áp dụng ràng buộc, có thể xuất hiện những trường hợp không có ý nghĩa trong mô hình nghiệp vụ.

### 1.1. Phân biệt tổ hợp logic, trạng thái dữ liệu và đầu vào có thể gửi

Một bộ giá trị có thể được xem xét ở ba phạm vi khác nhau:

| Phạm vi | Câu hỏi | Ví dụ |
|---|---|---|
| Mô hình logic | Những giá trị nào có thể đồng thời đúng trong một trạng thái hợp lệ? | `isRefunded = true` kéo theo `wasPaid = true` |
| Hợp đồng đầu vào | Client có thể gửi những trường và giá trị nào? | API chỉ nhận `paymentStatus`, không nhận các cờ `isPaid` và `isFailed` riêng |
| Dữ liệu đang lưu / lịch sử | Hệ thống có thể chứa dữ liệu cũ, không nhất quán hoặc sự kiện đến sai thứ tự không? | Bản ghi cũ có `isRefunded = true` nhưng thiếu lịch sử thanh toán |

Một tổ hợp không thể xuất hiện trong trạng thái logic hợp lệ vẫn có thể được gửi qua một API thiếu validation, tệp import hoặc dữ liệu migration. Vì vậy, phải xác định phạm vi đang kiểm thử trước khi quyết định loại tổ hợp khỏi test.

## 2. Các dạng quan hệ phụ thuộc logic

### 2.1. Kéo theo (implication)

Ký hiệu `A => B` nghĩa là nếu A đúng thì B bắt buộc đúng. Điều này tương đương với việc tổ hợp `A = true, B = false` không hợp lệ trong mô hình.

Ví dụ: `isRefunded => wasPaid` — nếu một đơn đã hoàn tiền thì lịch sử phải có thanh toán thành công trước đó.

| A: isRefunded | B: wasPaid | Hợp lệ theo quan hệ A => B? |
|---|---|---|
| false | false | Có |
| false | true | Có |
| true | false | Không |
| true | true | Có |

Không được suy ngược `B => A`. Một đơn đã thanh toán không có nghĩa là đã hoàn tiền. Đây là lỗi thường gặp khi chuyển một quy tắc một chiều thành quan hệ hai chiều.

### 2.2. Loại trừ lẫn nhau (mutual exclusion)

Hai điều kiện loại trừ lẫn nhau khi chúng không thể cùng đúng trong cùng một ngữ cảnh. Ký hiệu thường dùng là `NOT (A AND B)` hoặc `A => NOT B`.

Ví dụ, với kết quả cuối cùng của một giao dịch, `paymentSucceeded` và `paymentFailed` không thể cùng đúng. Nếu hệ thống lưu trạng thái bằng một enum `paymentStatus`, hai cờ này có thể được suy ra từ cùng một giá trị enum.

| paymentSucceeded | paymentFailed | Hợp lệ? |
|---|---|---|
| false | false | Có, nếu giao dịch đang chờ hoặc chưa có kết quả cuối |
| true | false | Có |
| false | true | Có |
| true | true | Không |

Phải xác định đúng phạm vi thời gian. Một giao dịch có thể từng thất bại ở lần thử trước rồi thành công ở lần thử sau. Lịch sử sự kiện có thể chứa cả `PaymentFailed` và `PaymentSucceeded`; điều bị loại trừ ở đây là hai cờ kết quả cuối cùng đồng thời đúng cho cùng một lần xử lý hoặc cùng một trạng thái hiện tại.

### 2.3. Tương đương (equivalence)

Hai điều kiện tương đương khi luôn có cùng giá trị trong phạm vi mô hình: `A <=> B`. Khi đó chỉ có hai tổ hợp hợp lệ: cả hai false hoặc cả hai true.

Ví dụ, nếu `isEligible` được định nghĩa chính xác là `isIdentityVerified AND isIncomeVerified`, thì `isEligible` không tương đương riêng với từng cờ đầu vào. Nó là một điều kiện dẫn xuất từ cả hai. Ngược lại, hai cờ `isAccountLocked` và `cannotLogin` chỉ tương đương nếu đặc tả xác nhận chúng luôn cùng giá trị; không nên tự suy luận quan hệ này vì người dùng cũng có thể không đăng nhập được do mật khẩu sai hoặc dịch vụ ngừng hoạt động.

### 2.4. Điều kiện dẫn xuất (derived condition)

Một điều kiện dẫn xuất được tính từ các điều kiện khác thay vì được nhập độc lập. Ví dụ:

`isEligible = identityVerified AND incomeVerified`

Nếu `isEligible` do backend tính, không nên mô hình hóa nó như một tham số độc lập trong generator. Với hai đầu vào `identityVerified` và `incomeVerified`, giá trị `isEligible` được xác định duy nhất.

| identityVerified | incomeVerified | isEligible được suy ra | Trạng thái tổ hợp |
|---|---|---|---|
| false | false | false | Khả thi |
| false | true | false | Khả thi |
| true | false | false | Khả thi |
| true | true | true | Khả thi |

Nếu thêm `isEligible` như một biến Boolean độc lập, không gian thô sẽ có `2^3 = 8` tổ hợp. Nhưng chỉ 4 tổ hợp phù hợp với công thức dẫn xuất. Bốn tổ hợp còn lại mâu thuẫn với quy tắc tính.

### 2.5. Điều kiện có ít nhất một / đúng một (inclusive OR / exactly one)

Một nhóm điều kiện có thể yêu cầu ít nhất một điều kiện đúng (`A OR B`) hoặc đúng chính xác một điều kiện (`A XOR B`). Hai quy tắc tạo không gian khả thi khác nhau.

| A | B | Ít nhất một đúng (A OR B) | Đúng chính xác một (A XOR B) |
|---|---|---|---|
| false | false | Không | Không |
| false | true | Có | Có |
| true | false | Có | Có |
| true | true | Có | Không |

Ví dụ, người dùng phải chọn ít nhất một kênh liên hệ: email hoặc điện thoại. Nếu chính sách yêu cầu chọn đúng một kênh, việc chọn cả hai cũng không hợp lệ. Test phải bám theo đúng quy tắc đã được xác nhận, không mặc định OR là XOR.

### 2.6. Quan hệ thứ tự và điều kiện thời gian

Một số phụ thuộc không chỉ là quan hệ Boolean mà còn là thứ tự giữa các sự kiện hoặc giá trị thời gian:

- `approvedAt >= submittedAt`.
- `startDate <= endDate`.
- Chỉ được hoàn tiền sau khi thanh toán thành công.
- Chỉ được đóng hồ sơ sau khi đã xử lý hoặc từ chối.
- Một lần thử lại chỉ được phép trong khoảng thời gian quy định kể từ lần thất bại gần nhất.

Khi chuyển thành test, cần kiểm tra cả giá trị đúng, tại biên và sai thứ tự. Nếu có múi giờ hoặc đồng hồ bất đồng bộ, phải xác định nguồn thời gian và cách so sánh trước khi cố định expected result.

## 3. Mô hình hóa ràng buộc và không gian khả thi

Trước khi sinh tổ hợp, hãy viết các quan hệ phụ thuộc thành biểu thức rõ ràng. Có thể dùng bảng chân trị, biểu thức Boolean, constraint solver hoặc quy tắc trong tài liệu mô hình.

### 3.1. Ví dụ kết hợp nhiều quan hệ

Giả sử hệ thống quản lý kết quả thanh toán và hoàn tiền với các điều kiện:

- `P`: giao dịch đã thanh toán thành công.
- `F`: giao dịch có kết quả cuối là thất bại.
- `R`: giao dịch đã hoàn tiền.
- `W`: giao dịch đã được xác thực.

Các quy tắc minh họa:

1. `P AND F` không được đồng thời đúng.
2. `R => P`.
3. `P => W`.

Biểu thức constraint có thể viết:

```text
NOT (P AND F)
AND (R IMPLIES P)
AND (P IMPLIES W)
```

Với bốn biến Boolean có 16 tổ hợp thô. Sau khi áp dụng các constraint, sáu tổ hợp hợp lệ là:

| P | F | R | W | Giải thích |
|---|---|---|---|---|
| false | false | false | false | Chưa có kết quả và chưa xác thực |
| false | false | false | true | Đã xác thực nhưng chưa có kết quả cuối |
| false | true | false | false | Thất bại trước khi đạt trạng thái xác thực thành công |
| false | true | false | true | Đã xác thực nhưng kết quả cuối là thất bại |
| true | false | false | true | Thanh toán thành công, chưa hoàn tiền |
| true | false | true | true | Thanh toán thành công và đã hoàn tiền |

Các tổ hợp còn lại vi phạm ít nhất một constraint. Chỉ dùng sáu tổ hợp trên cho positive tests của mô hình giả định này. Nếu một đường nhập có thể tạo ra tổ hợp bị loại, hãy kiểm tra validation hoặc tính toàn vẹn dữ liệu riêng.

### 3.2. Sơ đồ quan hệ

```mermaid
flowchart TD
    W[W: Đã xác thực] -->|bắt buộc| P[P: Thanh toán thành công]
    P -->|bắt buộc trước đó| R[R: Đã hoàn tiền]
    P -. loại trừ .- F[F: Kết quả cuối thất bại]
```

Sơ đồ thể hiện các phụ thuộc chính, nhưng biểu thức constraint mới là căn cứ chính xác để tính không gian tổ hợp. Cần xác định rõ chiều của mũi tên: `R => P` không có nghĩa `P => R`.

### 3.3. Dùng bảng chân trị có ràng buộc

Với số biến nhỏ, liệt kê bảng chân trị giúp rà soát trực tiếp. Với số biến lớn hơn, có thể dùng công cụ sinh tổ hợp có hỗ trợ constraint. Dù dùng công cụ nào, nên kiểm tra thủ công một số trường hợp:

- Một tổ hợp chắc chắn hợp lệ.
- Một tổ hợp vi phạm riêng từng constraint.
- Một tổ hợp vi phạm nhiều constraint cùng lúc.
- Một tổ hợp ở ranh giới của điều kiện thời gian hoặc số lượng.
- Một tổ hợp bị công cụ loại nhưng cần xác minh có thực sự bất khả thi theo hợp đồng hay không.

Constraint model sai có thể loại nhầm test hợp lệ hoặc giữ lại tổ hợp mâu thuẫn. Vì vậy, các ràng buộc cần được truy vết tới yêu cầu và được review như logic sản phẩm.

## 4. Phân biệt tổ hợp bất khả thi và tổ hợp không hợp lệ nhưng có thể gửi

Đây là phân biệt quan trọng khi lập kế hoạch kiểm thử.

| Nhóm | Đặc điểm | Cách xử lý |
|---|---|---|
| Bất khả thi theo mô hình | Không thể biểu diễn trong trạng thái hợp lệ hoặc không thể tạo qua hợp đồng đầu vào đang xét | Loại khỏi mẫu số positive combination coverage; ghi constraint và lý do |
| Không hợp lệ nhưng có thể gửi | Client, API, import hoặc hệ thống ngoài có thể gửi tổ hợp vi phạm | Tạo negative test, xác minh từ chối và không phát sinh side effect |
| Dữ liệu lưu không nhất quán | Có thể xuất hiện do lỗi cũ, migration, đồng bộ hoặc lỗi ghi dữ liệu | Kiểm tra integrity, phát hiện, cách ly hoặc phục hồi theo chính sách |
| Tình huống lịch sử / chuyển tiếp | Các sự kiện trước và sau có thể làm nhiều cờ từng đúng ở những thời điểm khác nhau | Mô hình hóa theo thời gian và lịch sử; không áp dụng constraint trạng thái hiện tại cho toàn bộ event history |

Ví dụ, nếu API chỉ nhận `paymentStatus` là một enum, nó không thể nhận đồng thời `isPaid=true` và `isFailed=true` vì hai cờ không thuộc schema. Nhưng nếu API nhận cả hai cờ Boolean, request có thể gửi cả hai cùng true. Khi đó tổ hợp là negative test có thể tiếp cận, không được loại khỏi kế hoạch chỉ vì nó mâu thuẫn nghiệp vụ.

### 4.1. Kiểm tra tại đúng ranh giới

Một giao diện có thể không cho chọn tổ hợp bị cấm, nhưng backend vẫn phải xác thực nếu API nhận dữ liệu trực tiếp. Tương tự, dữ liệu import và tích hợp không được mặc nhiên tin cậy chỉ vì nguồn gửi đã có kiểm tra riêng.

Với từng ranh giới đầu vào, hãy hỏi:

- Những trường nào client thực sự được phép truyền?
- Giá trị nào do server tính hoặc chỉ đọc?
- Constraint nào được kiểm tra ở backend?
- Khi vi phạm, hệ thống trả lỗi gì và dữ liệu có được giữ nguyên không?
- Có đường nhập khác nào có thể tạo dữ liệu không nhất quán không?

## 5. Thiết kế test cho quan hệ kéo theo và loại trừ

Với mỗi constraint, cần có test chứng minh các trường hợp hợp lệ quan trọng và test negative nếu tổ hợp vi phạm có thể tiếp cận.

### 5.1. Test quan hệ kéo theo

Với `A => B`, thiết kế test cho:

- `A=false, B=false`: tổ hợp hợp lệ nếu không có constraint khác.
- `A=false, B=true`: tổ hợp hợp lệ; xác minh không suy ngược quan hệ.
- `A=true, B=true`: tổ hợp hợp lệ.
- `A=true, B=false`: tổ hợp mâu thuẫn; kiểm tra nếu có thể gửi hoặc tạo qua đường nhập.

Ví dụ `isRefunded => wasPaid`:

| Test ID | isRefunded | wasPaid | Kịch bản | Kết quả kỳ vọng |
|---|---|---|---|---|
| IMP-01 | false | false | Chưa thanh toán | Không có thông tin hoàn tiền |
| IMP-02 | false | true | Đã thanh toán, chưa hoàn tiền | Hợp lệ; trạng thái hoàn tiền vẫn false |
| IMP-03 | true | true | Đã thanh toán rồi hoàn tiền | Hợp lệ; liên kết giao dịch hoàn tiền với thanh toán gốc |
| IMP-04 | true | false | Dữ liệu mâu thuẫn | Nếu có thể gửi/import, từ chối hoặc cách ly; không ghi nhận hoàn tiền như dữ liệu hợp lệ |

IMP-02 là test quan trọng để ngăn lỗi suy luận ngược: đã thanh toán không có nghĩa đã hoàn tiền.

### 5.2. Test loại trừ lẫn nhau

Với `NOT (A AND B)`, test cả hai trạng thái riêng và trường hợp cả hai cùng true nếu có thể gửi. Với kết quả thanh toán:

- Thành công, thất bại false: chấp nhận kết quả thành công.
- Thất bại, thành công false: chấp nhận kết quả thất bại.
- Cả hai false: chấp nhận trạng thái đang chờ nếu mô hình cho phép.
- Cả hai true: từ chối payload mâu thuẫn hoặc giữ nguyên dữ liệu theo hợp đồng.

Không nên tạo test bằng cách cập nhật hai cờ trong database nếu hệ thống dùng một enum và không có đường ghi hai cờ. Nếu mục tiêu là kiểm tra migration hoặc phát hiện dữ liệu hỏng, hãy ghi rõ đó là test integrity với fixture có chủ đích.

## 6. Thiết kế test cho điều kiện dẫn xuất

Với `eligible = identityVerified AND incomeVerified`, test nên tác động vào hai đầu vào độc lập và kiểm tra giá trị dẫn xuất. Không cần tạo ba tham số độc lập nếu API chỉ nhận hai trường xác minh.

| Test ID | identityVerified | incomeVerified | eligible kỳ vọng | Mục tiêu |
|---|---|---|---|---|
| DER-01 | false | false | false | Cả hai điều kiện chưa đạt |
| DER-02 | false | true | false | Chỉ xác minh thu nhập |
| DER-03 | true | false | false | Chỉ xác minh danh tính |
| DER-04 | true | true | true | Đủ cả hai điều kiện |

Nếu client gửi thêm `eligible`, cần xác định hợp đồng: trường đó bị từ chối vì không được phép, bị bỏ qua vì server luôn tính lại, hay được chấp nhận từ một nguồn tin cậy có xác thực. Test không được giả định backend sẽ tin giá trị client gửi.

Một số hệ thống có thể lưu giá trị dẫn xuất để tối ưu truy vấn. Khi đó, test cần xác minh giá trị lưu được cập nhật đồng bộ khi một điều kiện nguồn thay đổi. Ví dụ, khi `incomeVerified` chuyển từ true về false, `eligible` phải được tính lại thành false theo quy tắc hiện hành.

## 7. Quan hệ phụ thuộc và kiểm thử tổ hợp

Pairwise hoặc t-way testing giúp giảm số lượng tổ hợp khi có nhiều tham số. Nhưng generator phải hiểu các constraint để chỉ tính coverage trên những bộ hợp lệ có thể xảy ra.

### 7.1. Tạo covering set trên không gian khả thi

Quy trình:

1. Liệt kê tham số và miền giá trị.
2. Xác định tham số độc lập, tham số dẫn xuất và constraint giữa các tham số.
3. Phân loại constraint cấu trúc, constraint nghiệp vụ và constraint theo trạng thái.
4. Xác nhận các constraint với yêu cầu và chủ sở hữu nghiệp vụ.
5. Sinh tập tổ hợp hợp lệ sau khi áp dụng constraint.
6. Tính pairwise/t-way coverage trên các cặp hoặc bộ giá trị còn khả thi.
7. Tạo negative suite riêng cho những constraint bị vi phạm nhưng có thể gửi.
8. Ghi rõ tổ hợp nào bị loại khỏi mẫu số và lý do.

Không nên yêu cầu generator bao phủ một cặp giá trị không thể cùng xuất hiện trong bất kỳ trạng thái hợp lệ nào. Tuy nhiên, phải có bằng chứng constraint thực sự áp dụng cho phạm vi đang kiểm thử.

### 7.2. Khi một cặp giá trị không thể xuất hiện

Giả sử `paymentSucceeded` và `paymentFailed` loại trừ lẫn nhau. Pairwise generator không cần tạo cặp `(true, true)` trong positive suite. Coverage được tính trên những cặp khả thi theo constraint. Báo cáo nên ghi rõ cặp bị loại và constraint tương ứng thay vì âm thầm bỏ qua.

Nếu hệ thống nhận hai cờ từ request, tạo negative test cho `(true, true)`. Như vậy, cùng một bộ giá trị có thể không thuộc positive coverage nhưng vẫn là một trường hợp cần kiểm tra validation.

## 8. Quan hệ phụ thuộc ảnh hưởng đến Condition Coverage và MC/DC

Condition coverage yêu cầu mỗi điều kiện con nhận cả true và false. MC/DC yêu cầu chứng minh mỗi điều kiện con có thể độc lập làm thay đổi kết quả quyết định theo tiêu chí được áp dụng. Khi có constraint giữa điều kiện, một số cặp kiểm tra độc lập có thể không khả thi.

Ví dụ, quyết định `canUsePremiumFeature = isMember AND hasPremiumEntitlement` có hai điều kiện con. Giả sử mô hình quy định `hasPremiumEntitlement => isMember`. Khi `hasPremiumEntitlement = true`, `isMember` bắt buộc true; cặp cần có để chứng minh riêng ảnh hưởng của `isMember` (giữ entitlement true rồi đổi membership từ true sang false) là bất khả thi trong trạng thái hợp lệ. Ngược lại, có thể giữ `isMember = true` và thay đổi `hasPremiumEntitlement` để kiểm tra ảnh hưởng độc lập của điều kiện entitlement.

Trong trường hợp này, không được tạo một trạng thái thành viên false nhưng vẫn có entitlement true chỉ để hoàn thành unique-cause MC/DC. Hãy ghi nhận ràng buộc, xác minh nó thuộc yêu cầu thật và áp dụng cách đánh giá MC/DC phù hợp với tiêu chuẩn dự án. Nếu API nhận trực tiếp cả hai cờ, tổ hợp mâu thuẫn có thể được giữ thành negative test để xác minh backend từ chối.

Khi unique-cause MC/DC không thể đạt do ràng buộc logic, hãy:

- Ghi lại constraint khiến cặp giá trị độc lập không khả thi.
- Xác nhận constraint là yêu cầu thật, không phải giả định của test setup.
- Áp dụng cách xử lý điều kiện không khả thi theo tiêu chuẩn dự án. Chỉ dùng masking MC/DC khi tiêu chuẩn được chọn cho phép và cặp test thực sự đáp ứng định nghĩa của phương pháp đó.
- Báo cáo điều kiện không thể chứng minh độc lập và lý do.
- Giữ test hộp đen cho hành vi nghiệp vụ và negative test cho đầu vào mâu thuẫn nếu có thể gửi.

Không tự tuyên bố đạt MC/DC nếu chưa áp dụng đúng định nghĩa và quy tắc của tiêu chuẩn được chọn. Coverage cần ghi rõ cách tính và những điều kiện bị loại do infeasible combinations.

## 9. Phụ thuộc theo trạng thái và lịch sử

Một số quan hệ chỉ đúng trong một thời điểm hoặc một trạng thái nhất định. Ví dụ, `paymentSucceeded` và `paymentFailed` loại trừ nhau cho kết quả cuối của một lần thanh toán, nhưng lịch sử có thể ghi nhận lần đầu thất bại và lần thử lại sau đó thành công.

Khi thiết kế test chuỗi, phân biệt:

- **Trạng thái hiện tại:** điều kiện đang đúng tại thời điểm quan sát.
- **Sự kiện lịch sử:** điều đã xảy ra trước đó, có thể không còn là trạng thái hiện tại.
- **Điều kiện dẫn xuất từ lịch sử:** ví dụ `wasPaidBeforeRefund`, `retryCount` hoặc `hasPriorFailure`.
- **Ràng buộc thời gian:** thứ tự và khoảng cách giữa các sự kiện.

Ví dụ:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Failed: PaymentFailed
    Pending --> Paid: PaymentSucceeded
    Failed --> Pending: RetryAllowed
    Paid --> Refunded: RefundApproved
```

Đơn ở trạng thái `Refunded` phải có lịch sử `Paid` trước đó, nhưng không nhất thiết `isPaidNow = true`. Nếu dùng một cờ duy nhất cho cả “đã từng thanh toán” và “đang ở trạng thái đã thanh toán”, mô hình sẽ dễ tạo mâu thuẫn. Hãy đặt tên và định nghĩa biến rõ theo thời điểm.

## 10. Quy trình phân tích và thiết kế test

1. **Liệt kê điều kiện:** xác định các biến Boolean, enum, tham số và trạng thái tham gia quyết định.
2. **Định nghĩa ngữ nghĩa:** ghi rõ mỗi điều kiện nói về trạng thái hiện tại, lịch sử, quyền, dữ liệu đầu vào hay giá trị dẫn xuất.
3. **Tìm quan hệ phụ thuộc:** xác định implication, mutual exclusion, equivalence, derived condition, cardinality và precedence.
4. **Viết constraint:** chuyển quan hệ thành biểu thức có thể kiểm tra; nêu phạm vi và thời điểm áp dụng.
5. **Tạo không gian khả thi:** lập bảng chân trị hoặc dùng constraint solver; xác minh các tổ hợp biên bằng ví dụ thủ công.
6. **Đánh giá khả năng tiếp cận:** xác định tổ hợp mâu thuẫn có thể gửi qua UI, API, import, integration hoặc dữ liệu cũ không.
7. **Thiết kế positive tests:** chọn đại diện trong không gian khả thi, bao phủ điều kiện và tương tác quan trọng.
8. **Thiết kế negative/integrity tests:** kiểm tra tổ hợp mâu thuẫn có thể tiếp cận và dữ liệu không nhất quán từ các đường nhập khác.
9. **Đánh giá coverage:** tính pairwise/t-way trên không gian hợp lệ; đánh giá condition/MC/DC theo constraint và tiêu chuẩn.
10. **Truy vết và duy trì:** liên kết từng constraint, tổ hợp bị loại và test với requirement ID; cập nhật khi quy tắc thay đổi.

### 10.1. Checklist rà soát

- Mỗi điều kiện có định nghĩa và phạm vi thời gian rõ ràng không?
- Các quan hệ kéo theo có bị hiểu nhầm thành quan hệ hai chiều không?
- Các điều kiện loại trừ có đúng cho trạng thái hiện tại hay cả lịch sử?
- Các giá trị dẫn xuất có bị mô hình hóa nhầm thành tham số độc lập không?
- Constraint có nguồn yêu cầu và người xác nhận không?
- Tổ hợp bị loại có thực sự bất khả thi theo hợp đồng không?
- Tổ hợp bị nghiệp vụ cấm nhưng có thể gửi có negative test chưa?
- Pairwise/t-way coverage có dùng đúng không gian khả thi làm mẫu số không?
- Condition coverage và MC/DC có được báo cáo theo đúng định nghĩa không?
- Dữ liệu cũ, import và tích hợp có thể tạo trạng thái mâu thuẫn không?
- Các test có kiểm tra dữ liệu, trạng thái, lịch sử và side effect không?

## 11. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Giả định mọi điều kiện độc lập | Sinh ra tổ hợp mâu thuẫn và test setup không thực tế | Mô hình hóa constraint trước khi sinh tổ hợp |
| Đảo chiều implication | Loại nhầm tổ hợp hợp lệ | Viết rõ `A => B` và kiểm tra bảng chân trị |
| Nhầm OR với XOR | Bỏ sót trường hợp nhiều lựa chọn cùng đúng hoặc chấp nhận sai | Xác nhận chính sách “ít nhất một” hay “đúng một” |
| Coi giá trị dẫn xuất là input độc lập | Không gian tổ hợp phình ra và có trạng thái bất nhất | Tính giá trị dẫn xuất từ nguồn hoặc kiểm tra tính nhất quán |
| Loại mọi tổ hợp bị cấm khỏi test | Bỏ sót validation ở API hoặc import | Tách positive coverage và negative suite |
| Dùng lịch sử như trạng thái hiện tại | Kết luận sai khi có retry hoặc hoàn tiền | Tách current state, event history và derived history |
| Cố đạt coverage bằng cách phá bất biến | Test không phản ánh luồng nghiệp vụ hợp lệ | Tạo fixture qua luồng hợp lệ hoặc đánh dấu integrity test riêng |
| Không ghi lý do tổ hợp bị loại | Người khác không thể kiểm tra mẫu số coverage | Truy vết constraint và phạm vi áp dụng |
| Tuyên bố MC/DC khi cặp độc lập không khả thi | Báo cáo coverage sai | Chọn phương pháp phù hợp và công khai constraint |

## 12. Kết luận

Quan hệ phụ thuộc giữa các điều kiện làm cho một số tổ hợp Boolean không thể đồng thời xuất hiện trong trạng thái hợp lệ. Những quan hệ thường gặp gồm kéo theo, loại trừ lẫn nhau, tương đương, điều kiện dẫn xuất, cardinality và thứ tự thời gian. Mô hình hóa đúng các quan hệ này giúp xác định không gian khả thi và tránh sinh test mâu thuẫn.

Khi lập kế hoạch, hãy phân biệt tổ hợp bất khả thi theo hợp đồng với tổ hợp nghiệp vụ bị cấm nhưng có thể gửi. Loại nhóm thứ nhất khỏi mẫu số positive coverage và ghi rõ lý do; giữ nhóm thứ hai trong negative suite để xác minh hệ thống từ chối an toàn. Với các phép đo condition coverage hoặc MC/DC, cần xem xét constraint trước khi đánh giá khả năng độc lập của từng điều kiện. Mỗi quyết định loại trừ và mỗi test bổ sung phải truy vết được tới quy tắc nghiệp vụ cụ thể.
