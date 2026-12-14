# Bảng quyết định cho các quy tắc kết hợp nhiều điều kiện

> **Chương:** Tư duy thiết kế ca  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao cần bảng quyết định?

Một cửa hàng trực tuyến áp dụng mã giảm giá theo ba điều kiện:
- Mã giảm giá có hợp lệ không?
- Giá trị giỏ hàng có đạt mức tối thiểu không?
- Khách hàng có thuộc nhóm được hưởng ưu đãi không?

Nếu chỉ thử một trường hợp thành công, nhóm chưa biết hệ thống xử lý thế nào khi mã sai, giỏ hàng chưa đủ giá trị hoặc khách không đủ điều kiện. Nếu mỗi tester tự kết hợp các điều kiện theo cách riêng, có thể bỏ sót tổ hợp hoặc đưa ra expected result không nhất quán.

**Bảng quyết định (decision table)** là kỹ thuật thiết kế kiểm thử biểu diễn các tổ hợp điều kiện và hành động/kết quả tương ứng. Mỗi cột quy tắc (rule) mô tả một tổ hợp đầu vào và kết quả cần xảy ra. Kỹ thuật này đặc biệt hữu ích khi nghiệp vụ có nhiều điều kiện kết hợp, điều kiện ưu tiên hoặc nhiều kết quả khác nhau.

Bảng quyết định giúp:
- Làm rõ quy tắc nghiệp vụ và các điều kiện còn mơ hồ.
- Nhận diện tổ hợp bị thiếu, mâu thuẫn hoặc không thể xảy ra.
- Tạo test case có hệ thống thay vì chọn ví dụ ngẫu nhiên.
- Đánh giá mức bao phủ theo quy tắc và tổ hợp điều kiện.
- Trao đổi với product owner, nghiệp vụ, developer và QA bằng cùng một biểu diễn.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Giải thích cấu trúc bảng quyết định và ý nghĩa của từng thành phần.
- Chuyển quy tắc nghiệp vụ thành điều kiện, hành động và các cột rule.
- Phân biệt giá trị điều kiện, giá trị hành động và ký hiệu “không quan trọng”.
- Tạo bảng đầy đủ, rút gọn bảng mà không làm mất quy tắc.
- Nhận diện tổ hợp không hợp lệ, không thể xảy ra hoặc chưa được đặc tả.
- Chuyển từng rule thành test case với dữ liệu và expected result rõ ràng.
- Đánh giá rule coverage và condition-combination coverage theo đúng mẫu số.
- Chọn mức bao phủ phù hợp với rủi ro và duy trì bảng khi yêu cầu thay đổi.

## 2. Khi nào nên dùng bảng quyết định?

Dùng bảng quyết định khi kết quả phụ thuộc vào nhiều điều kiện kết hợp, chẳng hạn:
- Áp dụng mã giảm giá theo loại khách hàng, giá trị đơn và khu vực.
- Phê duyệt giao dịch theo hạn mức, vai trò và trạng thái xác minh.
- Tính phí giao hàng theo vùng, trọng lượng và chương trình miễn phí.
- Cho phép đăng nhập theo mật khẩu, MFA, trạng thái tài khoản và thiết bị.
- Hoàn tiền theo trạng thái thanh toán, thời hạn và trạng thái sử dụng dịch vụ.
- Quyết định quyền truy cập theo vai trò, tài nguyên và trạng thái sở hữu.

Không cần dùng bảng quyết định cho mọi bài toán. Nếu chỉ có một điều kiện đơn giản hoặc hành vi phụ thuộc chủ yếu vào chuỗi trạng thái theo thời gian, decision table có thể không phải biểu diễn phù hợp nhất. Có thể kết hợp với equivalence partitioning, boundary value analysis hoặc state transition testing.

### 2.1. Dấu hiệu cho thấy bảng quyết định hữu ích

- Có từ hai điều kiện trở lên cùng ảnh hưởng đến kết quả.
- Một điều kiện có thể làm thay đổi ý nghĩa của điều kiện khác.
- Nghiệp vụ có quy tắc ưu tiên, ngoại lệ hoặc điều kiện loại trừ.
- Nhóm thường tranh luận expected result của các trường hợp kết hợp.
- Lịch sử defect cho thấy lỗi xuất hiện ở nhánh kết hợp, không phải từng điều kiện riêng lẻ.

## 3. Cấu trúc của bảng quyết định

Bảng quyết định chuẩn thường có bốn phần:

1. **Condition stubs:** danh sách điều kiện cần đánh giá.
2. **Condition entries:** giá trị của từng điều kiện trong mỗi rule.
3. **Action stubs:** danh sách hành động hoặc kết quả có thể xảy ra.
4. **Action entries:** hành động nào được thực hiện trong từng rule.

Mỗi cột quy tắc đại diện cho một tổ hợp điều kiện.

Ví dụ cấu trúc tổng quát:

| Thành phần | Rule 1 | Rule 2 | Rule 3 |
|---|---|---|---|
| **Điều kiện A** | Có | Có | Không |
| **Điều kiện B** | Có | Không | — |
| **Điều kiện C** | Không | Có | — |
| **Hành động X** | Thực hiện | Không | Không |
| **Hành động Y** | Không | Thực hiện | Thực hiện |

Ký hiệu “—” nghĩa là giá trị điều kiện đó không ảnh hưởng đến kết quả của rule trong cột đang xét. Nó không đồng nghĩa với false hoặc dữ liệu bị thiếu. Phải giải thích rõ ký hiệu trong quy ước của bảng.

### 3.1. Điều kiện và hành động khác nhau

- **Điều kiện** mô tả yếu tố đầu vào hoặc trạng thái mà hệ thống đánh giá.
- **Hành động** mô tả kết quả hệ thống phải thực hiện nếu rule được thỏa mãn.

Ví dụ:
- Điều kiện: tài khoản đang hoạt động?
- Điều kiện: mật khẩu đúng?
- Điều kiện: MFA hợp lệ?
- Hành động: cho phép đăng nhập.
- Hành động: từ chối đăng nhập.
- Hành động: yêu cầu xác minh bổ sung.

Không đặt hành động vào hàng điều kiện hoặc ngược lại. Phân tách rõ giúp bảng dễ review và chuyển thành test.

## 4. Xác định điều kiện từ quy tắc nghiệp vụ

Bước đầu tiên không phải là lập ngay các cột. Hãy đọc quy tắc và xác định các yếu tố thực sự làm thay đổi quyết định.

Với mã giảm giá:
- C1: Mã có tồn tại và đang hiệu lực?
- C2: Giá trị giỏ hàng có đạt mức tối thiểu?
- C3: Khách hàng có thuộc nhóm thành viên được áp dụng?

Các điều kiện cần:
- Có định nghĩa rõ ràng.
- Có thể xác định giá trị bằng dữ liệu hoặc trạng thái.
- Không trộn nhiều câu hỏi vào một điều kiện nếu chúng có thể tạo ra kết quả khác nhau.
- Có phạm vi và nguồn quy tắc được phê duyệt.

### 4.1. Tách điều kiện ghép

Không nên viết một điều kiện quá rộng:

> “Khách đủ điều kiện ưu đãi?”

Câu này có thể bao gồm mã hợp lệ, số tiền tối thiểu, loại khách, khu vực, ngày áp dụng và giới hạn sử dụng. Nếu kết quả sai, khó biết yếu tố nào gây ra.

Nên tách thành các điều kiện độc lập nếu từng yếu tố có thể thay đổi quyết định:
- Mã hợp lệ?
- Đơn đạt mức tối thiểu?
- Khách thuộc nhóm được áp dụng?
- Khu vực nằm trong phạm vi chương trình?
- Mã còn lượt sử dụng?

Không tách máy móc nếu các yếu tố luôn được đánh giá như một khối và không có quy tắc riêng. Hãy cân bằng khả năng phân tích với độ phức tạp.

### 4.2. Điều kiện phải có miền giá trị rõ

Điều kiện có thể là:
- Boolean: Có/Không.
- Nhiều giá trị: Trạng thái tài khoản là ACTIVE, LOCKED hay PENDING.
- Khoảng số: tổng đơn dưới, bằng hoặc trên ngưỡng.
- Tập giá trị: khu vực thuộc danh sách được hỗ trợ.
- Điều kiện thời gian: trước, tại hoặc sau thời điểm hết hạn.

Trước khi lập bảng, chuẩn hóa các miền giá trị và xác định quy tắc biên. Nếu “đạt mức tối thiểu” chưa rõ có bao gồm giá trị đúng bằng ngưỡng không, phải làm rõ requirement trước khi chốt expected result.

## 5. Xác định hành động và kết quả cần kiểm tra

Sau khi liệt kê điều kiện, xác định mọi hành động/kết quả quan trọng mà hệ thống có thể tạo ra.

Với ví dụ mã giảm giá:
- A1: Áp dụng mức giảm.
- A2: Hiển thị lý do mã không hợp lệ.
- A3: Hiển thị yêu cầu đạt giá trị đơn tối thiểu.
- A4: Hiển thị thông báo khách không thuộc nhóm được áp dụng.

Một rule có thể kích hoạt nhiều hành động cùng lúc. Ví dụ từ chối mã và ghi audit event có thể đồng thời xảy ra. Vì vậy, không giả định mỗi rule chỉ có đúng một action.

### 5.1. Phân biệt kết quả hiển thị và side effect

Expected result có thể gồm:
- Response API.
- Thông báo UI.
- Trạng thái dữ liệu.
- Giao dịch hoặc side effect.
- Audit log.
- Event/message được phát.
- Quyền truy cập được cấp hoặc từ chối.

Nếu test chỉ kiểm tra thông báo “Mã không hợp lệ” mà không kiểm tra tổng tiền, hệ thống vẫn có thể áp dụng giảm giá sai. Chọn action và oracle theo rủi ro, không chỉ theo giao diện.

## 6. Ví dụ đầy đủ: quy tắc áp dụng mã giảm giá

### 6.1. Quy tắc nghiệp vụ giả định

Một chương trình ưu đãi được chủ sở hữu sản phẩm xác nhận như sau:
1. Nếu mã không hợp lệ hoặc hết hạn, từ chối và hiển thị lý do mã không hợp lệ.
2. Nếu mã hợp lệ nhưng đơn chưa đạt giá trị tối thiểu, từ chối và hiển thị mức tối thiểu cần đạt.
3. Nếu mã hợp lệ, đơn đạt mức tối thiểu nhưng khách không thuộc nhóm thành viên được áp dụng, từ chối và hiển thị điều kiện thành viên.
4. Chỉ khi cả ba điều kiện đều đạt, áp dụng giảm giá.

Để minh họa, giả sử ngưỡng đơn là 500.000 VND và chương trình chỉ áp dụng cho thành viên Gold. Đây là dữ liệu ví dụ; trong dự án thật, các giá trị phải lấy từ chính sách đã duyệt.

### 6.2. Điều kiện và hành động

**Điều kiện**

- C1: Mã giảm giá hợp lệ và còn hiệu lực?
- C2: Tổng giá trị đơn đạt tối thiểu 500.000 VND?
- C3: Khách hàng là thành viên Gold?

**Hành động**

- A1: Áp dụng giảm giá.
- A2: Hiển thị lỗi mã không hợp lệ/hết hạn.
- A3: Hiển thị yêu cầu đạt mức tối thiểu.
- A4: Hiển thị điều kiện thành viên Gold.

### 6.3. Bảng quyết định rút gọn

| Điều kiện / Hành động | R1 | R2 | R3 | R4 |
|---|---:|---:|---:|---:|
| **C1. Mã hợp lệ?** | Không | Có | Có | Có |
| **C2. Đơn đạt tối thiểu?** | — | Không | Có | Có |
| **C3. Khách là Gold?** | — | — | Không | Có |
| **A1. Áp dụng giảm giá** | Không | Không | Không | Có |
| **A2. Báo mã không hợp lệ** | Có | Không | Không | Không |
| **A3. Báo chưa đạt tối thiểu** | Không | Có | Không | Không |
| **A4. Báo điều kiện thành viên** | Không | Không | Có | Không |

Giải thích:
- R1: Mã không hợp lệ; các điều kiện còn lại không làm thay đổi quyết định.
- R2: Mã hợp lệ nhưng đơn chưa đủ giá trị; điều kiện thành viên chưa cần xét để quyết định từ chối theo thứ tự ưu tiên đã nêu.
- R3: Mã hợp lệ, đơn đủ giá trị, khách không phải Gold.
- R4: Cả ba điều kiện đạt; áp dụng giảm giá.

Bảng rút gọn biểu diễn bốn rule có thể phân biệt theo thứ tự quyết định. Dấu “—” có nghĩa điều kiện không ảnh hưởng tới action trong rule đó. Nếu nghiệp vụ yêu cầu hiển thị đồng thời tất cả lý do từ chối, bảng cần thay đổi để biểu diễn nhiều action cùng lúc và không được dùng thứ tự ưu tiên giả định ở đây.

### 6.4. Bảng đầy đủ cho ba điều kiện Boolean

Với ba điều kiện độc lập, có tối đa:

\[
2^3 = 8
\]

tổ hợp. Bảng đầy đủ cho thấy rõ cả tám tổ hợp:

| Rule | C1: Mã hợp lệ | C2: Đơn đạt tối thiểu | C3: Gold | Kết quả |
|---|---|---|---|---|
| F1 | Không | Không | Không | A2 |
| F2 | Không | Không | Có | A2 |
| F3 | Không | Có | Không | A2 |
| F4 | Không | Có | Có | A2 |
| F5 | Có | Không | Không | A3 |
| F6 | Có | Không | Có | A3 |
| F7 | Có | Có | Không | A4 |
| F8 | Có | Có | Có | A1 |

Nếu mỗi tổ hợp có một kết quả giống nhau với một số điều kiện không quan trọng, có thể gộp thành rule rút gọn. Việc rút gọn phải giữ nguyên semantics và các action cần kiểm tra.

## 7. Cách chuyển bảng quyết định thành test case

Mỗi cột rule có thể trở thành một hoặc nhiều test case. Trước khi viết test, hãy xác định:
- Dữ liệu cụ thể để tạo điều kiện của rule.
- Trạng thái ban đầu.
- Cách kích hoạt quyết định.
- Expected action.
- Oracle để xác minh action và side effect.

Ví dụ cho bảng mã giảm giá:

| Test ID | Rule | Dữ liệu chính | Expected result |
|---|---|---|---|
| TC-PROMO-01 | R1 | Mã hết hạn; đơn 700.000; khách Gold | Từ chối mã, báo mã không hợp lệ; không giảm tiền. |
| TC-PROMO-02 | R2 | Mã hợp lệ; đơn 450.000; khách Gold | Từ chối, báo cần đạt 500.000; không giảm tiền. |
| TC-PROMO-03 | R3 | Mã hợp lệ; đơn 700.000; khách Silver | Từ chối, báo điều kiện thành viên; không giảm tiền. |
| TC-PROMO-04 | R4 | Mã hợp lệ; đơn 700.000; khách Gold | Áp dụng đúng mức giảm; tổng tiền sau giảm khớp quy tắc. |

Đây là một test đại diện cho mỗi rule trong bảng rút gọn. Nếu cần chứng minh mọi tổ hợp Boolean, hãy dùng bảng đầy đủ và chạy đủ tám tổ hợp, hoặc thiết kế test set theo tiêu chí coverage đã xác định.

### 7.1. Không chỉ kiểm tra action chính

Với R4, không chỉ kiểm tra thông báo “Áp dụng thành công”. Cần kiểm tra:
- Mức giảm chính xác.
- Tổng tiền trước/sau giảm.
- Thuế/phí được tính theo quy tắc.
- Mã sử dụng có được ghi nhận đúng không.
- Không áp dụng vượt số lần hoặc sai đơn.
- Payment request dùng đúng số tiền.

Với R1–R3, kiểm tra hệ thống không tạo side effect áp dụng ưu đãi.

## 8. Rút gọn bảng và ký hiệu “không quan trọng”

Bảng đầy đủ có thể tăng nhanh khi số điều kiện tăng. Rút gọn bảng giúp giảm số rule cần biểu diễn bằng cách gộp các cột có cùng hành động và khác biệt chỉ ở những điều kiện không ảnh hưởng kết quả.

### 8.1. Khi nào có thể gộp?

Có thể gộp hai rule nếu:
- Action/result giống nhau.
- Khác biệt ở một hoặc nhiều condition không làm thay đổi quyết định.
- Không có yêu cầu phải phân biệt riêng các tổ hợp đó.
- Việc gộp không che giấu một rủi ro hoặc nghĩa vụ audit.

Ví dụ F1 và F2 trong bảng đầy đủ đều có C1 = Không, cùng action A2. Có thể gộp thành R1 với C2 = — và C3 = —.

### 8.2. “Không quan trọng” không phải “không biết”

Ký hiệu “—” chỉ hợp lệ khi giá trị của điều kiện không ảnh hưởng action trong rule. Nó không có nghĩa:
- Không thu thập dữ liệu.
- Điều kiện chưa được kiểm tra vì thiếu thời gian.
- Giá trị nào cũng được phép về mặt nghiệp vụ.
- Điều kiện có thể bị bỏ qua dù tạo side effect khác.

Nếu một điều kiện chưa rõ, ghi requirement cần làm rõ hoặc đánh dấu unknown; không dùng “—” để che khoảng trống đặc tả.

### 8.3. Cẩn thận với thứ tự ưu tiên

Ví dụ bảng rút gọn mã giảm giá ưu tiên báo mã không hợp lệ trước, sau đó mới kiểm tra mức tối thiểu và thành viên. Nếu hệ thống cần hiển thị nhiều lý do cùng lúc, rule phải biểu diễn tất cả action tương ứng.

Khi nghiệp vụ có ưu tiên, phải ghi rõ:
- Điều kiện nào được đánh giá trước?
- Hệ thống dừng ở lỗi đầu tiên hay tổng hợp nhiều lỗi?
- Có action nào luôn chạy dù rule khác thất bại?
- Có audit/notification bắt buộc nào xảy ra trong mọi trường hợp?

Không tự suy ra thứ tự từ cách viết bảng; thứ tự phải đến từ quy tắc đã được xác nhận.

## 9. Tổ hợp không thể xảy ra, không hợp lệ và chưa được đặc tả

Không phải mọi tổ hợp toán học đều có thể xuất hiện trong hệ thống thật.

Ví dụ:
- Tài khoản vừa ACTIVE vừa LOCKED nếu trạng thái được mô hình hóa loại trừ nhau.
- Đơn đã hủy nhưng vẫn ở trạng thái chờ thanh toán nếu state model cấm tổ hợp đó.
- Một người vừa không phải thành viên vừa có cấp bậc Gold nếu định nghĩa dữ liệu không cho phép.

Phân biệt:

| Loại tổ hợp | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Valid/possible** | Có thể xảy ra theo nghiệp vụ và dữ liệu. | Xác định expected result và test. |
| **Invalid/impossible** | Vi phạm invariant hoặc không thể tạo trong hệ thống. | Ghi constraint; nếu có thể đi vào qua API/import, kiểm tra hệ thống xử lý an toàn. |
| **Unspecified/unknown** | Requirement chưa xác định kết quả. | Yêu cầu product/business làm rõ trước khi chốt oracle. |
| **Not applicable** | Điều kiện không liên quan trong rule đã xác định. | Dùng “—” với lý do rõ. |

Không nên xóa tổ hợp không hợp lệ khỏi phân tích mà không ghi lý do. Một API có thể nhận dữ liệu sai dù UI không cho tạo; xử lý dữ liệu không hợp lệ có thể là một test quan trọng.

## 10. Điều kiện có nhiều hơn hai giá trị

Không phải mọi điều kiện đều Boolean. Ví dụ trạng thái tài khoản:
- ACTIVE.
- LOCKED.
- PENDING_VERIFICATION.

Hoặc vùng giao hàng:
- INNER_CITY.
- OUTER_CITY.
- UNSUPPORTED.

Có thể biểu diễn nhiều giá trị trong một hàng:

| Điều kiện / Hành động | R1 | R2 | R3 |
|---|---|---|---|
| Trạng thái tài khoản | ACTIVE | LOCKED | PENDING |
| Mật khẩu đúng? | Có | — | Có |
| A1: Cho đăng nhập | Có | Không | Không |
| A2: Báo tài khoản khóa | Không | Có | Không |
| A3: Yêu cầu xác minh | Không | Không | Có |

Cần xác định liệu một điều kiện đa trị có các giá trị loại trừ nhau và bao phủ toàn bộ miền hay không. Nếu còn trạng thái UNKNOWN hoặc dữ liệu null, phải quyết định rõ cách xử lý.

### 10.1. Kết hợp nhiều miền giá trị

Nếu có 3 điều kiện với số giá trị lần lượt là 3, 4 và 2, số tổ hợp đầy đủ tối đa là:

\[
3 \times 4 \times 2 = 24
\]

Không dùng công thức 2^n nếu điều kiện không phải Boolean. Số tổ hợp có thể giảm nếu có ràng buộc loại trừ hoặc các giá trị không liên quan đến quyết định.

## 11. Rủi ro tổ hợp tăng nhanh và cách chọn mức bao phủ

Với n điều kiện Boolean độc lập, số tổ hợp đầy đủ là:

\[
N = 2^n
\]

| Số điều kiện Boolean | Tổ hợp đầy đủ |
|---:|---:|
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1.024 |

Khi số điều kiện tăng, kiểm thử đầy đủ có thể tốn kém. Tuy nhiên, không nên rút gọn chỉ để giảm số test mà không đánh giá rủi ro.

### 11.1. Các mức coverage thường gặp

- **Rule coverage:** mỗi rule trong bảng được thực thi ít nhất một lần.
- **Condition coverage:** mỗi điều kiện nhận từng giá trị cần kiểm tra (ví dụ true và false).
- **Condition-combination coverage:** các tổ hợp điều kiện được thực thi theo tiêu chí xác định; full combination coverage bao phủ mọi tổ hợp hợp lệ.
- **Action coverage:** mỗi hành động/kết quả quan trọng được kích hoạt ít nhất một lần.

Các tiêu chí này khác nhau. Rule coverage trên bảng rút gọn không tự động đồng nghĩa full combination coverage của bảng đầy đủ.

### 11.2. Ví dụ phân biệt

Với bảng mã giảm giá rút gọn có bốn rule, chạy một test cho mỗi rule có thể đạt 100% rule coverage. Nhưng mỗi rule có dấu “—” bao gồm nhiều tổ hợp cụ thể; nếu chỉ chạy một đại diện, chưa chắc mọi tổ hợp đầy đủ đã được thử.

Ví dụ R1 có C1 = Không, C2 = —, C3 = —. Một test dùng C2 = Có, C3 = Có chưa kiểm tra trường hợp C2 = Không, C3 = Không. Nếu hai điều kiện không ảnh hưởng action, có thể không cần full combination coverage; nhưng quyết định này phải dựa trên rủi ro và đặc tả.

### 11.3. Pairwise và các kỹ thuật giảm tổ hợp

Pairwise testing chọn tập test sao cho mọi cặp giá trị của các điều kiện được bao phủ ít nhất một lần. Nó hữu ích khi tương tác chủ yếu được giả định ở từng cặp, nhưng không đảm bảo phát hiện defect chỉ xuất hiện khi ba hoặc nhiều điều kiện kết hợp.

Có thể cân nhắc:
- Pairwise/covering arrays.
- Risk-based selection.
- Equivalence partitioning.
- Boundary value analysis.
- Decision table reduction.
- Exploratory testing cho các tương tác khó mô hình hóa.

Với nghiệp vụ thanh toán, quyền truy cập hoặc an toàn, nếu failure ở tổ hợp cụ thể có hậu quả nghiêm trọng, cần kiểm tra đầy đủ các tổ hợp trọng yếu thay vì dựa vào pairwise đơn thuần.

## 12. Kết hợp bảng quyết định với phân vùng tương đương và giá trị biên

Decision table giúp kiểm tra **tổ hợp điều kiện**. Equivalence partitioning và boundary value analysis giúp chọn dữ liệu đại diện bên trong từng điều kiện.

Ví dụ C2: tổng đơn đạt mức tối thiểu 500.000 VND.
- Phân vùng dưới ngưỡng: 0 đến 499.999.
- Phân vùng đạt/ngang ngưỡng: từ 500.000 trở lên, nếu rule là lớn hơn hoặc bằng.
- Giá trị biên: 499.999, 500.000, 500.001.

Một rule R4 “mã hợp lệ, đơn đạt tối thiểu, khách Gold” có thể cần nhiều test data để kiểm tra biên C2:
- 500.000: phải đạt.
- 499.999: không đạt và thuộc rule khác.
- 500.001: phải đạt.

Không cần nhân mọi giá trị biên với mọi tổ hợp nếu không có lý do. Hãy chọn kết hợp theo rủi ro, nhưng bảo đảm các giá trị có thể làm thay đổi quyết định đều được xem xét.

## 13. Chọn dữ liệu và oracle cho từng rule

Mỗi rule cần ít nhất một bộ dữ liệu cụ thể và một expected result có thể xác minh.

### 13.1. Bảng test data minh họa

| Rule | Mã | Giá trị đơn | Hạng khách | Kết quả |
|---|---|---:|---|---|
| R1 | Hết hạn | 700.000 | Gold | Từ chối: mã không hợp lệ |
| R2 | Hợp lệ | 450.000 | Gold | Từ chối: chưa đạt mức tối thiểu |
| R3 | Hợp lệ | 700.000 | Silver | Từ chối: không đủ điều kiện thành viên |
| R4 | Hợp lệ | 700.000 | Gold | Áp dụng giảm giá |

Dữ liệu nên được cô lập để mỗi test không ảnh hưởng test khác. Mã hết hạn phải có thời gian tham chiếu rõ; không dùng một coupon dùng chung có thể đã hết lượt hoặc bị test khác tiêu thụ.

### 13.2. Oracle cần xác minh gì?

- Rule nào được chọn.
- Action nào xảy ra và action nào không xảy ra.
- Thông báo hoặc response đúng.
- Tổng tiền trước/sau, thuế/phí và currency.
- Trạng thái coupon usage.
- Audit/event nếu có yêu cầu.
- Không có side effect sai khi từ chối.

Nếu hệ thống không trả rule ID, có thể xác minh bằng các kết quả quan sát được. Không yêu cầu implementation phải lộ cấu trúc nội bộ chỉ để test thuận tiện, trừ khi có interface kiểm thử được thiết kế rõ.

## 14. Quản lý thứ tự đánh giá và nhiều lý do cùng lúc

Một số nghiệp vụ:
- Dừng ở điều kiện đầu tiên không đạt.
- Hiển thị tất cả lý do không đạt.
- Chạy một số hành động bất kể kết quả điều kiện.
- Có hành động bù trừ nếu một bước sau thất bại.

Bảng quyết định cần biểu diễn đúng semantics đó.

### 14.1. Ví dụ hai cách xử lý khác nhau

**Cách A — lỗi đầu tiên theo thứ tự**
- Mã không hợp lệ → chỉ báo mã không hợp lệ.
- Nếu mã hợp lệ nhưng đơn thiếu giá trị → báo ngưỡng tối thiểu.
- Nếu hai điều kiện trên đạt nhưng khách không đủ hạng → báo điều kiện thành viên.

**Cách B — tổng hợp mọi lý do**
- Mã không hợp lệ và đơn thiếu giá trị → có thể báo cả hai, nếu chính sách cho phép.
- Khách không đủ hạng cũng được thông báo cùng lúc khi điều kiện đó có ý nghĩa.

Hai cách có thể tạo cùng quyết định cuối là “không áp dụng giảm giá”, nhưng khác trải nghiệm và action. Test chỉ kiểm tra discount = 0 sẽ bỏ sót khác biệt thông báo.

### 14.2. Action độc lập và action phụ thuộc

Một số action có thể luôn xảy ra:
- Ghi audit event.
- Ghi metric.
- Ghi nhận lý do từ chối.
- Không tạo payment request.

Một số action chỉ xảy ra nếu điều kiện khác đạt:
- Áp dụng discount.
- Cập nhật coupon usage.
- Tính lại tổng tiền.

Hãy đưa các action có ý nghĩa vào bảng để tránh chỉ kiểm tra kết quả cuối mà bỏ sót side effect.

## 15. Bảng quyết định khi có quy tắc ưu tiên truy cập

Ví dụ hệ thống tra cứu đơn có quy tắc:
- Người dùng đã đăng nhập?
- Người dùng là chủ đơn?
- Người dùng có role hỗ trợ được ủy quyền?
- Đơn có tồn tại?

Actions:
- Cho phép xem.
- Từ chối truy cập.
- Trả thông báo không tìm thấy.
- Ghi audit event.

Cần làm rõ ưu tiên giữa “đơn không tồn tại” và “người dùng không có quyền” để tránh tiết lộ sự tồn tại của đơn cho người không được phép. Đây là quyết định bảo mật, không được tự suy luận từ implementation.

Một bảng quyết định có thể phát hiện:
- Khách chưa đăng nhập nhưng vẫn truy cập được.
- Người không sở hữu đơn và không có role vẫn xem được.
- Nhân viên hỗ trợ có quyền nhưng không có audit event.
- Đơn không tồn tại làm lộ thông tin qua response khác biệt.

Với access control, cần kiểm tra cả positive và negative rules, response, side effect, audit và dữ liệu không bị lộ.

## 16. Duy trì bảng quyết định khi yêu cầu thay đổi

Khi thêm một điều kiện mới, số tổ hợp có thể tăng gấp đôi nếu Boolean; khi thay đổi action hoặc ưu tiên, nhiều rule cũ có thể không còn đúng.

Quy trình cập nhật:
1. Ghi change ID và nguồn requirement.
2. Xác định điều kiện/action thêm, sửa hoặc bỏ.
3. Cập nhật miền giá trị và constraint.
4. Tạo lại bảng đầy đủ hoặc đối chiếu các rule bị ảnh hưởng.
5. Kiểm tra rule trùng, rule thiếu, rule mâu thuẫn và rule không thể xảy ra.
6. Cập nhật test case, data, expected result và traceability.
7. Chạy confirmation và regression theo rủi ro.
8. Giữ phiên bản bảng và lịch sử quyết định.

Không chỉ sửa bảng rút gọn. Giữ được logic gốc giúp reviewer hiểu tại sao rule được gộp và đánh giá ảnh hưởng khi điều kiện thay đổi.

### 16.1. Phát hiện rule bị trùng hoặc mâu thuẫn

- **Duplicate rule:** cùng tổ hợp điều kiện nhưng có action khác nhau; cần làm rõ precedence hoặc sửa đặc tả.
- **Conflicting action:** một rule vừa yêu cầu cho phép vừa yêu cầu từ chối cùng hành vi.
- **Missing rule:** một tổ hợp hợp lệ không có cột hoặc không có kết quả.
- **Unreachable rule:** rule không thể đạt do constraint hoặc rule trước luôn chặn.
- **Ambiguous don't-care:** dùng “—” nhưng điều kiện thực tế có thể làm thay đổi action.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Liệt kê điều kiện nhưng không xác định action | Không biết cần xác minh kết quả nào. | Ghi rõ hành động, response và side effect. |
| Bỏ sót điều kiện ngầm | Bảng thiếu tổ hợp quan trọng. | Review policy, ngoại lệ và lịch sử defect với nghiệp vụ. |
| Dùng “—” cho dữ liệu chưa rõ | Che khoảng trống đặc tả. | Phân biệt don't-care với unknown và invalid. |
| Rút gọn bảng không kiểm tra tương đương | Mất rule hoặc gộp sai kết quả. | So sánh action và semantics trước/sau rút gọn. |
| Không làm rõ thứ tự ưu tiên | Expected result không nhất quán. | Xác định first-error hay aggregate errors. |
| Chỉ test rule thành công | Bỏ sót nhánh từ chối và side effect. | Bao phủ rule hợp lệ, không hợp lệ và ngoại lệ. |
| Coi rule coverage là full combination coverage | Báo cáo bao phủ quá mức. | Ghi rõ loại coverage và mẫu số. |
| Dùng pairwise cho mọi rủi ro | Bỏ sót lỗi chỉ xuất hiện ở tổ hợp nhiều điều kiện. | Mở rộng full/targeted combinations theo rủi ro. |
| Không kiểm tra giá trị biên | Lỗi tại ngưỡng bị bỏ sót. | Kết hợp boundary value analysis. |
| Không cập nhật bảng khi policy đổi | Test expected result lỗi thời. | Version hóa bảng và phân tích ảnh hưởng. |

## 18. Bài tập thực hành

### Tình huống

Một dịch vụ giao hàng quyết định phí và khả năng giao dựa trên:
- C1: Địa chỉ có thuộc khu vực hỗ trợ?
- C2: Khối lượng đơn không vượt giới hạn?
- C3: Người mua có gói miễn phí giao hàng?
- C4: Đơn có đạt giá trị tối thiểu để dùng gói miễn phí?

Quy tắc đã được xác nhận:
1. Khu vực không hỗ trợ thì từ chối giao.
2. Nếu khu vực hỗ trợ nhưng khối lượng vượt giới hạn thì từ chối giao.
3. Nếu hai điều kiện trên đạt và khách có gói miễn phí, chỉ miễn phí khi đơn đạt mức tối thiểu.
4. Các trường hợp còn lại áp dụng phí giao hàng chuẩn.

**Yêu cầu:**
1. Xác định condition stubs và action stubs.
2. Tạo bảng quyết định rút gọn có dùng “—” đúng nghĩa.
3. Liệt kê các rule và test case đại diện.
4. Chọn giá trị biên cho khối lượng và mức tối thiểu.
5. Nêu các action/side effect cần kiểm tra ngoài phí hiển thị.
6. Phân biệt rule coverage và full condition-combination coverage.

### Gợi ý lời giải

**Conditions**
- C1: Khu vực hỗ trợ?
- C2: Khối lượng trong giới hạn?
- C3: Có gói miễn phí?
- C4: Đơn đạt mức tối thiểu?

**Actions**
- A1: Từ chối giao.
- A2: Miễn phí giao hàng.
- A3: Tính phí chuẩn.

Bảng rút gọn theo thứ tự ưu tiên:

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| C1. Khu vực hỗ trợ? | Không | Có | Có | Có | Có |
| C2. Khối lượng trong giới hạn? | — | Không | Có | Có | Có |
| C3. Có gói miễn phí? | — | — | Không | Có | Có |
| C4. Đơn đạt mức tối thiểu? | — | — | — | Không | Có |
| A1. Từ chối giao | Có | Có | Không | Không | Không |
| A2. Miễn phí giao hàng | Không | Không | Không | Không | Có |
| A3. Tính phí chuẩn | Không | Không | Có | Có | Không |

Test đại diện:
- R1: địa chỉ ngoài khu vực.
- R2: địa chỉ hợp lệ, khối lượng vượt giới hạn.
- R3: giao được, không có gói miễn phí.
- R4: có gói miễn phí nhưng đơn dưới ngưỡng.
- R5: có gói miễn phí và đơn đạt ngưỡng.

Boundary tests:
- Khối lượng ngay dưới, đúng bằng và ngay trên giới hạn.
- Giá trị đơn ngay dưới, đúng bằng và ngay trên mức tối thiểu.

Ngoài phí hiển thị, kiểm tra order total, payment amount, shipment creation, coupon/benefit usage và audit nếu có. Năm rule rút gọn được thực thi không có nghĩa mọi tổ hợp đầy đủ của bốn điều kiện đã được chạy; nếu cần full combination coverage, phải xác định các tổ hợp hợp lệ và tạo test tương ứng.

## 19. Mẫu bảng quyết định và checklist review

### 19.1. Mẫu trống

~~~text
DECISION TABLE

CONDITIONS
C1:
C2:
C3:
C4:

RULES
             R1  R2  R3  R4
C1:
C2:
C3:
C4:

ACTIONS
A1:
A2:
A3:

RULE NOTES
- Rule priority:
- Don't-care notation:
- Invalid/impossible combinations:
- Unspecified combinations:
- Source requirement / owner:
~~~

### 19.2. Checklist

**Phân tích quy tắc**
- [ ] Điều kiện được tách đủ rõ và có miền giá trị?
- [ ] Điều kiện ghép đã được tách khi cần?
- [ ] Ngưỡng, thời gian và trạng thái biên đã được xác định?
- [ ] Action và side effect quan trọng được liệt kê?
- [ ] Thứ tự ưu tiên và cách tổng hợp lỗi được xác nhận?

**Xây dựng bảng**
- [ ] Các tổ hợp hợp lệ được bao phủ theo mục tiêu?
- [ ] Rule thiếu, trùng, mâu thuẫn hoặc không thể xảy ra được xem xét?
- [ ] Ký hiệu “—” chỉ dùng khi điều kiện thực sự không ảnh hưởng?
- [ ] Rút gọn bảng giữ nguyên semantics và action?
- [ ] Nguồn requirement và người xác nhận được ghi?

**Thiết kế test**
- [ ] Mỗi rule quan trọng có test case và dữ liệu đại diện?
- [ ] Expected result có oracle rõ?
- [ ] Có kiểm tra side effect và trạng thái cuối?
- [ ] Giá trị biên được kết hợp phù hợp?
- [ ] Coverage được gọi đúng tên và có mẫu số?

**Bảo trì**
- [ ] Bảng và test case có version/change history?
- [ ] Khi requirement đổi, impact analysis được thực hiện?
- [ ] Rule mới được truy vết tới test và defect liên quan?
- [ ] Rủi ro và tổ hợp chưa chạy được báo cáo?

## 20. Ghi nhớ

**Bảng quyết định biến các quy tắc kết hợp nhiều điều kiện thành những rule có thể review và kiểm thử.** Bắt đầu bằng cách xác định điều kiện, miền giá trị, hành động và thứ tự ưu tiên. Tạo bảng đầy đủ để nhìn thấy các tổ hợp; chỉ rút gọn khi có thể chứng minh các điều kiện được bỏ qua thực sự không làm thay đổi kết quả.

Mỗi rule quan trọng cần được chuyển thành test case có dữ liệu, trạng thái ban đầu, expected result và oracle. Hãy phân biệt rule coverage với full condition-combination coverage, kết hợp giá trị biên và ưu tiên theo rủi ro. Khi quy tắc thay đổi, cập nhật bảng, test case và traceability cùng nhau.

Trước khi chốt một bảng, hãy hỏi: **“Mọi tổ hợp hợp lệ đã có quyết định rõ chưa, các action có đúng thứ tự và side effect không, và bộ test đang chứng minh loại coverage nào?”**
