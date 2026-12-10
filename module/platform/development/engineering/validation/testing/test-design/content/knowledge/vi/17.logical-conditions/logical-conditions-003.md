# Condition/decision coverage và giới hạn còn lại

Một quyết định trong chương trình thường được tạo từ nhiều điều kiện nhỏ. Ví dụ, hệ thống chỉ cho phép phê duyệt yêu cầu khi người dùng đang hoạt động, có quyền quản lý và ngân sách còn đủ. Kiểm thử cần xác minh từng điều kiện có thể nhận giá trị đúng và sai, đồng thời xác minh kết quả chung của quyết định có thể là cho phép hoặc từ chối.

**Condition/decision coverage (bao phủ điều kiện và quyết định, thường viết C/DC)** kết hợp hai yêu cầu: mỗi điều kiện Boolean thành phần phải được đánh giá với cả giá trị true và false; mỗi quyết định tổng thể cũng phải cho ra cả true và false. Tiêu chí này giúp phát hiện những khoảng trống mà chỉ kiểm tra kết quả chung của một biểu thức có thể bỏ qua.

Tuy vậy, C/DC vẫn không chứng minh từng điều kiện có ảnh hưởng độc lập đến kết quả, không kiểm tra mọi tổ hợp điều kiện và không bảo đảm logic nghiệp vụ đúng. Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, cần dùng C/DC như một tiêu chí cấu trúc có giới hạn, kết hợp với MC/DC khi cần chứng minh tính độc lập, cùng phân lớp tương đương, giá trị biên, bảng quyết định, kiểm thử trạng thái và kiểm thử theo rủi ro.

## 1. Condition và decision là gì?

Để hiểu C/DC, cần phân biệt **condition (điều kiện thành phần)** và **decision (quyết định tổng thể)**.

- **Condition:** một biểu thức Boolean nguyên tử, có giá trị true hoặc false, tham gia vào một quyết định.
- **Decision:** biểu thức Boolean hoàn chỉnh được đánh giá để chọn hướng xử lý.
- **Decision outcome:** kết quả cuối cùng của decision, thường là true hoặc false.
- **Condition outcome:** giá trị true hoặc false của từng condition khi condition đó được đánh giá.

Ví dụ:

~~~javascript
if (user.isActive && user.role === "MANAGER" && budget >= request.amount) {
  approveRequest();
} else {
  rejectRequest();
}
~~~

Quyết định tổng thể có thể được ký hiệu:

\[
D = A \land B \land C
\]

Trong đó:

- A: tài khoản người dùng đang hoạt động.
- B: vai trò là MANAGER.
- C: ngân sách còn đủ cho yêu cầu.

A, B và C là ba điều kiện thành phần. D là kết quả của toàn bộ biểu thức.

Nếu cả ba điều kiện đều true thì D true và hệ thống phê duyệt. Nếu ít nhất một điều kiện false thì D false và hệ thống từ chối.

### 1.1. Một decision có thể chứa nhiều condition

Ví dụ:

~~~javascript
if ((age >= 18 && hasVerifiedEmail) || isGuardianApproved) {
  allowRegistration();
}
~~~

Có ba điều kiện nguyên tử:

- A: age >= 18.
- B: hasVerifiedEmail.
- C: isGuardianApproved.

Quyết định tổng thể:

\[
D = (A \land B) \lor C
\]

Không nên nhầm số lượng điều kiện với số lượng quyết định. Trong ví dụ này có ba condition nhưng chỉ có một decision tại câu lệnh if.

### 1.2. Điều kiện nguyên tử cần được xác định nhất quán

Một điều kiện nguyên tử là một biểu thức được xem như một đơn vị khi tính coverage. Với amount >= 500000, điều kiện nguyên tử là toàn bộ phép so sánh. Các giá trị của amount là dữ liệu đầu vào cho điều kiện đó.

Không nên tự tách amount >= 500000 thành các điều kiện con như amount và 500000. Việc phân rã phải theo cấu trúc logic thực tế và cách công cụ đo coverage nhận diện điều kiện.

### 1.3. Decision outcome khác với kết quả nghiệp vụ

Decision true có thể dẫn đến hành động phê duyệt, nhưng điều đó không có nghĩa yêu cầu đã được phê duyệt đúng. Ví dụ, hệ thống có thể đi đúng nhánh true nhưng tính sai số tiền hoặc ghi sai người phê duyệt.

C/DC đo việc các điều kiện và quyết định được đánh giá với các kết quả cần thiết. Test case vẫn phải có expected result để kiểm tra hành vi nghiệp vụ và tác dụng phụ.

## 2. Condition coverage và decision coverage

C/DC kết hợp hai tiêu chí riêng. Nên hiểu và theo dõi từng tiêu chí trước khi xem kết quả tổng hợp.

### 2.1. Condition coverage

**Condition coverage (bao phủ điều kiện)** yêu cầu mỗi condition thành phần được đánh giá ít nhất một lần với true và ít nhất một lần với false.

Với decision \(D = A \land B\), cần bảo đảm:

- A được đánh giá là true.
- A được đánh giá là false.
- B được đánh giá là true.
- B được đánh giá là false.

Condition coverage không yêu cầu mọi tổ hợp A và B phải xuất hiện. Nó chỉ yêu cầu mỗi condition đã nhận đủ hai kết quả.

Công thức thường dùng:

\[
\text{Condition coverage} =
\frac{\text{Số kết quả condition đã quan sát}}
{\text{Tổng số kết quả condition cần quan sát}}
\times 100\%
\]

Nếu có \(n\) điều kiện Boolean và mỗi điều kiện có hai kết quả cần kiểm tra, mẫu số lý thuyết là \(2n\). Cách công cụ xử lý condition không được đánh giá do short-circuit có thể khác nhau; cần xem định nghĩa của công cụ.

### 2.2. Decision coverage

**Decision coverage (bao phủ quyết định)** yêu cầu mỗi decision tổng thể được đánh giá với cả true và false ít nhất một lần.

Với một decision Boolean D, cần có:

- Ít nhất một test làm D = true.
- Ít nhất một test làm D = false.

Công thức:

\[
\text{Decision coverage} =
\frac{\text{Số kết quả decision đã quan sát}}
{\text{Tổng số kết quả decision cần quan sát}}
\times 100\%
\]

Nếu có \(m\) decision Boolean, mẫu số lý thuyết là \(2m\).

Decision coverage thường tương ứng với việc kiểm tra cả hai hướng của decision trong mã. Tuy nhiên, tên gọi và cách đếm có thể khác giữa tiêu chuẩn, ngôn ngữ và công cụ.

### 2.3. Condition/decision coverage

C/DC đạt khi cả hai điều kiện sau đều đạt:

1. Mỗi condition trong phạm vi được đánh giá với true và false.
2. Mỗi decision trong phạm vi có kết quả true và false.

Không nên chỉ lấy trung bình hai tỷ lệ rồi tuyên bố đạt C/DC. Một báo cáo có condition coverage 100% nhưng decision coverage 50% vẫn chưa đáp ứng tiêu chí kết hợp.

Có thể ghi riêng:

| Tiêu chí | Kết quả | Yêu cầu để đạt C/DC |
|---|---:|---:|
| Condition coverage | 100% | 100% |
| Decision coverage | 100% | 100% |
| C/DC | Đạt | Cả hai tiêu chí cùng đạt |

Một số công cụ cung cấp chỉ số condition/decision coverage trực tiếp; số khác báo riêng condition và branch/decision. Hãy ghi rõ cách tính thay vì giả định mọi công cụ dùng cùng một định nghĩa.

## 3. Ví dụ cơ bản với AND

Xét quyết định:

~~~javascript
function canApprove(isManager, hasBudget) {
  if (isManager && hasBudget) {
    return true;
  }
  return false;
}
~~~

Ký hiệu:

- A = isManager.
- B = hasBudget.
- D = A AND B.

Bảng chân trị:

| A | B | D = A AND B |
|---|---|---|
| True | True | True |
| True | False | False |
| False | True | False |
| False | False | False |

Một bộ test C/DC có thể gồm:

| Test ID | A: Manager? | B: Có ngân sách? | Decision D | Kết quả |
|---|---|---|---|---|
| TC-01 | True | True | True | Cho phép phê duyệt |
| TC-02 | True | False | False | Từ chối do thiếu ngân sách |
| TC-03 | False | True | False | Từ chối do không đủ vai trò |

Trong bộ test này:

- A nhận true ở TC-01 và TC-02; false ở TC-03.
- B nhận true ở TC-01 và TC-03; false ở TC-02.
- D nhận true ở TC-01; false ở TC-02 và TC-03.

Do đó, cả condition coverage và decision coverage đều đạt 100% đối với biểu thức minh họa.

### 3.1. Vì sao không cần mọi tổ hợp để đạt C/DC?

Với hai condition Boolean, có bốn tổ hợp lý thuyết. Bộ test trên chỉ dùng ba tổ hợp nhưng vẫn bao phủ hai giá trị của từng condition và hai kết quả của decision.

Điều này cho thấy C/DC không phải kiểm thử toàn bộ tổ hợp. Khi có nhiều điều kiện hơn, số tổ hợp tăng theo \(2^n\), còn C/DC chỉ yêu cầu mỗi condition và decision nhận đủ kết quả. Vì vậy, vẫn có thể còn các tổ hợp chưa được kiểm tra.

### 3.2. Expected result cần nêu nguyên nhân

TC-02 và TC-03 đều cho D = false, nhưng nguyên nhân khác nhau. Nếu nghiệp vụ cần thông báo hoặc mã lỗi riêng, phải xác minh từng nguyên nhân:

- TC-02: người dùng có quyền nhưng ngân sách không đủ.
- TC-03: ngân sách đủ nhưng người dùng không có vai trò phê duyệt.

C/DC ghi nhận kết quả logic; bảng quyết định và assertion nghiệp vụ xác minh lý do từ chối.

## 4. Giới hạn quan trọng: C/DC không chứng minh tính độc lập của condition

Condition coverage và decision coverage cùng đạt 100% vẫn chưa chứng minh rằng từng condition có thể độc lập làm thay đổi decision. Đây là khoảng trống mà **MC/DC (Modified Condition/Decision Coverage)** giải quyết.

Xét biểu thức:

\[
D = A \land (B \lor C)
\]

Trong đó A, B và C là ba điều kiện Boolean.

Bảng chân trị:

| A | B | C | D = A AND (B OR C) |
|---|---|---|---|
| T | T | T | T |
| T | T | F | T |
| T | F | T | T |
| T | F | F | F |
| F | T | T | F |
| F | T | F | F |
| F | F | T | F |
| F | F | F | F |

Một bộ test sau đáp ứng C/DC:

| Test | A | B | C | D |
|---|---|---|---|---|
| TC-01 | T | T | T | T |
| TC-02 | T | F | F | F |
| TC-03 | F | T | T | F |

Kiểm tra:

- A nhận T ở TC-01, TC-02 và F ở TC-03.
- B nhận T ở TC-01, TC-03 và F ở TC-02.
- C nhận T ở TC-01, TC-03 và F ở TC-02.
- D nhận T ở TC-01 và F ở TC-02, TC-03.

Như vậy, condition coverage và decision coverage đều đạt.

Tuy nhiên, tập test chưa chứng minh B và C có ảnh hưởng độc lập đến D:

- Để chứng minh B độc lập, cần giữ A = T và C = F, rồi thay đổi B. Cặp cần có là TTF và TFF.
- Để chứng minh C độc lập, cần giữ A = T và B = F, rồi thay đổi C. Cặp cần có là TFT và TFF.
- TC-01, TC-02 và TC-03 không có TTF hoặc TFT, nên chưa có các cặp cần thiết cho B và C.

C/DC đạt 100% nhưng MC/DC chưa đạt. Đây là giới hạn quan trọng khi quyết định chỉ dùng C/DC.

### 4.1. C/DC chứng minh điều gì và không chứng minh điều gì?

| Câu hỏi | C/DC có chứng minh không? |
|---|---|
| Mỗi condition đã nhận true và false chưa? | Có |
| Mỗi decision đã cho kết quả true và false chưa? | Có |
| Mỗi condition độc lập làm thay đổi decision chưa? | Không |
| Mọi tổ hợp condition đã được chạy chưa? | Không |
| Mọi đường đi của chương trình đã được chạy chưa? | Không |
| Kết quả nghiệp vụ của mỗi nhánh có đúng không? | Không, cần expected result |
| Các giá trị biên của dữ liệu đã được kiểm tra chưa? | Không, cần BVA |

## 5. MC/DC bổ sung điều gì?

**MC/DC** yêu cầu chứng minh mỗi condition thành phần có thể độc lập ảnh hưởng đến kết quả decision. Để làm điều đó, cần có các cặp test mà:

- Hai test chỉ khác nhau ở condition đang xét (theo dạng unique-cause), hoặc đáp ứng quy tắc masking được áp dụng.
- Các condition còn lại được giữ ổn định hoặc được xử lý theo quy tắc che khuất hợp lệ.
- Kết quả decision thay đổi giữa hai test.

Với \(D = A \land (B \lor C)\), có thể chọn các test:

| Test | A | B | C | D | Vai trò |
|---|---|---|---|---|---|
| M1 | T | T | F | T | Cơ sở cho A và B |
| M2 | F | T | F | F | A thay đổi, D thay đổi |
| M3 | T | F | T | T | C thay đổi trong cặp với M4 |
| M4 | T | F | F | F | Cơ sở cho B và C |

- A: M1 so với M2; B = T và C = F được giữ nguyên, D đổi.
- B: M1 so với M4; A = T và C = F được giữ nguyên, D đổi.
- C: M3 so với M4; A = T và B = F được giữ nguyên, D đổi.

Đối với A, M1 và M2 giữ giá trị đầu vào B = T, C = F; A đổi và D đổi. Với ngôn ngữ dùng short-circuit, B và C có thể không được đánh giá ở M2 dù giá trị đầu vào vẫn được giữ. Công cụ và tiêu chuẩn MC/DC có thể xử lý điều này theo quy tắc riêng; phải xác minh cách đo trước khi kết luận.

### 5.1. Unique-cause MC/DC và masking MC/DC

Có nhiều cách triển khai MC/DC:

- **Unique-cause MC/DC:** cặp test chứng minh một condition thay đổi trong khi các condition còn lại giữ nguyên giá trị.
- **Masking MC/DC:** cho phép một số condition khác thay đổi hoặc không được đánh giá nếu chúng bị che khuất về mặt logic và không ảnh hưởng đến kết quả của cặp đang xét.

Với biểu thức phức tạp hoặc có short-circuit, việc chọn cặp test có thể khó hơn. Cần tuân theo tiêu chuẩn và quy tắc của công cụ được dự án chấp nhận. Không được gọi một bộ test là MC/DC nếu chỉ mới đáp ứng C/DC.

### 5.2. Khi nào cần MC/DC?

Cân nhắc MC/DC khi:

- Quyết định điều khiển chức năng an toàn hoặc có hậu quả nghiêm trọng.
- Tiêu chuẩn hoặc hợp đồng yêu cầu mức bao phủ này.
- Biểu thức có nhiều điều kiện kết hợp phức tạp.
- Lỗi phụ thuộc vào việc một điều kiện cụ thể có tác động đến kết quả hay không.
- Cần bằng chứng mạnh hơn C/DC cho review hoặc chứng nhận.

Với chức năng thông thường, C/DC có thể là một tiêu chí cấu trúc hữu ích; việc nâng lên MC/DC nên dựa trên rủi ro và yêu cầu.

## 6. Short-circuit và điều kiện không được đánh giá

Nhiều ngôn ngữ dùng short-circuit evaluation cho toán tử logic:

- Với A && B, nếu A false thì B có thể không được đánh giá.
- Với A || B, nếu A true thì B có thể không được đánh giá.

Điều này ảnh hưởng trực tiếp đến cách đo condition coverage.

Ví dụ:

~~~javascript
if (user.isActive && hasPermission(user, resource)) {
  showResource();
}
~~~

Nếu user.isActive là false, hàm hasPermission có thể không được gọi. Test đó đã làm decision false, nhưng chưa cung cấp bằng chứng về kết quả của condition hasPermission.

### 6.1. Phân biệt false với not evaluated

Ba trạng thái cần phân biệt trong báo cáo:

- **True:** condition đã được đánh giá và cho kết quả true.
- **False:** condition đã được đánh giá và cho kết quả false.
- **Not evaluated:** chương trình không đánh giá condition do short-circuit hoặc luồng điều khiển không đi tới.

Không được tính not evaluated như false. Nếu công cụ không hiển thị rõ trạng thái này, cần xem tài liệu coverage và cách instrument.

### 6.2. Thiết kế test để condition được đánh giá

Với A && B, muốn quan sát B cả true và false thì cần tạo tình huống A = true để chương trình đi tới B.

Ví dụ:

| Test | A | B | D | B có được đánh giá? |
|---|---|---|---|---|
| TC-01 | T | T | T | Có |
| TC-02 | T | F | F | Có |
| TC-03 | F | T | F | Không, do short-circuit |

TC-01 và TC-02 cung cấp hai kết quả của B. TC-01 và TC-03 cung cấp hai kết quả của A. Tập test có thể đáp ứng C/DC theo cách đo phù hợp, nhưng cần kiểm tra công cụ có ghi nhận điều kiện bị bỏ qua như thế nào.

### 6.3. Tác dụng phụ trong condition là rủi ro thiết kế

Tránh đặt thao tác có tác dụng phụ vào điều kiện Boolean, ví dụ gọi hàm cập nhật dữ liệu trong biểu thức điều kiện. Short-circuit có thể khiến thao tác đó không chạy ở một số trường hợp.

Nếu mã hiện tại có tác dụng phụ trong condition, test cần xác minh cả việc hàm có được gọi hay không, số lần gọi và trạng thái dữ liệu sau đó. Đây có thể là dấu hiệu cần review thiết kế mã.

## 7. C/DC với nhiều condition

Khi số condition tăng, số tổ hợp toàn bộ tăng theo hàm mũ. Với \(n\) condition Boolean, có tối đa:

\[
2^n
\]

tổ hợp đầu vào. C/DC không yêu cầu tất cả các tổ hợp này, nhưng vẫn cần mỗi condition nhận true/false và mỗi decision cho ra true/false.

Ví dụ decision:

\[
D = A \land B \land C \land D_4
\]

Một test có tất cả điều kiện true sẽ tạo decision true. Để tạo decision false, có thể chỉ cần một condition false. Nhưng để bao phủ condition coverage, mỗi condition phải có một test cho true và một test cho false trong khi được đánh giá.

### 7.1. Không gộp các condition có ý nghĩa nghiệp vụ khác nhau

Ví dụ:

~~~javascript
if (isActive && hasRole && isWithinLimit && isBeforeDeadline) {
  processRequest();
}
~~~

Bốn condition có ý nghĩa khác nhau:

- Tài khoản đang hoạt động.
- Người dùng có vai trò phù hợp.
- Yêu cầu nằm trong hạn mức.
- Yêu cầu được gửi trước thời hạn.

Một test duy nhất làm toàn bộ điều kiện false không thể chứng minh từng condition đã được kiểm tra cả hai giá trị. Cần thiết kế dữ liệu để mỗi condition có thể được đánh giá true và false.

### 7.2. Condition coverage không phải pairwise coverage

C/DC không yêu cầu mọi cặp giá trị giữa các condition xuất hiện. Pairwise yêu cầu mọi cặp giá trị khả thi giữa từng cặp tham số xuất hiện. Hai tiêu chí đo khác nhau.

Một bộ test có thể đạt C/DC nhưng không đạt pairwise; ngược lại, một bộ pairwise có thể không đạt C/DC nếu một condition không nhận đủ hai kết quả hoặc decision không có đủ hai kết quả. Không dùng hai báo cáo thay thế nhau.

### 7.3. Tổ hợp rủi ro cao vẫn cần test riêng

Nếu một quy tắc chỉ xảy ra khi A, B, C và D đều true, C/DC không đảm bảo tổ hợp đó đã được chạy. Cần thêm test kích hoạt chính xác nhánh nghiệp vụ này và xác minh kết quả. Decision table giúp liệt kê quy tắc; risk-based testing giúp ưu tiên tổ hợp.

## 8. C/DC không kiểm tra giá trị biên của dữ liệu

Một condition như:

~~~javascript
if (amount >= 500000) {
  applyDiscount();
}
~~~

Có thể đạt condition/decision coverage với amount = 600.000 và amount = 400.000. Nhưng hai test này chưa kiểm tra điểm biên 500.000.

Cần kết hợp Boundary Value Analysis:

| Test | amount | Kết quả mong đợi |
|---|---:|---|
| TC-01 | 499.999 | Không áp dụng |
| TC-02 | 500.000 | Áp dụng |
| TC-03 | 500.001 | Áp dụng |

C/DC cho biết condition và decision đã có true/false; BVA kiểm tra chính xác hành vi quanh ngưỡng.

Các trường hợp cần cân nhắc thêm:

- Null hoặc trường bị bỏ qua.
- Giá trị nhỏ nhất và lớn nhất.
- Kiểu dữ liệu sai.
- Số âm hoặc số 0.
- Độ chính xác thập phân.
- Giá trị thời gian sát hạn.
- Múi giờ và độ chính xác timestamp.

## 9. C/DC không chứng minh các đường đi và trạng thái đã được kiểm tra

Một chương trình có thể có nhiều decision nối tiếp. C/DC bảo đảm từng condition và decision có đủ kết quả, nhưng không bảo đảm mọi chuỗi kết quả giữa các decision đã xảy ra.

Ví dụ:

~~~javascript
if (account.isActive) {
  if (order.isValid) {
    if (payment.isSuccessful) {
      confirmOrder();
    }
  }
}
~~~

Có ba decision lồng nhau. Một bộ test có thể bao phủ true và false cho từng decision nhưng vẫn bỏ sót một số đường đi kết hợp.

Cần cân nhắc:

- Branch coverage cho từng hướng điều khiển.
- Path hoặc transition-pair coverage cho chuỗi quan trọng.
- State transition testing cho vòng đời đối tượng.
- Decision table cho tổ hợp điều kiện nghiệp vụ.
- Sequence testing cho thứ tự sự kiện.

Nếu quy trình có trạng thái như PENDING, CONFIRMED, CANCELLED và EXPIRED, C/DC không thay thế kiểm thử chuyển trạng thái.

## 10. C/DC không kiểm tra thứ tự, thời gian và đồng thời

Các condition có thể được đánh giá đúng nhưng thứ tự sự kiện vẫn sai. Ví dụ, condition payment.isSuccessful có thể true khi callback đến muộn sau khi đơn đã hết hạn. Một test C/DC có thể bao phủ true và false của condition nhưng không kiểm tra thời điểm callback đến so với deadline.

Các tình huống cần test chuyên biệt:

- Sự kiện đến trước hoặc sau thời hạn.
- Callback được gửi lặp.
- Hai thao tác cập nhật cùng một đối tượng đồng thời.
- Trạng thái thay đổi giữa lúc kiểm tra condition và lúc ghi dữ liệu.
- Dependency timeout sau khi đã thực hiện tác dụng phụ.
- Retry hoặc compensation làm thay đổi kết quả.

C/DC là tiêu chí cấu trúc tại các điểm quyết định. Nó không tự chứng minh hệ thống xử lý race condition, thời gian hoặc sự kiện bất đồng bộ đúng.

## 11. C/DC không bảo đảm expected result và quy tắc nghiệp vụ đúng

Một test có thể đi qua đầy đủ true và false của mọi condition nhưng dùng expected result sai. Coverage sẽ vẫn cao vì công cụ chỉ ghi nhận luồng thực thi.

Ví dụ, quy tắc phê duyệt yêu cầu ngân sách phải đủ nhưng code dùng điều kiện budget <= request.amount thay vì budget >= request.amount. Bộ test có thể đạt C/DC cho biểu thức sai đó nếu test được thiết kế theo chính biểu thức hiện tại.

Vì vậy, test design cần xuất phát từ yêu cầu và quy tắc nghiệp vụ:

- Xác định logic đúng từ nguồn yêu cầu.
- Đối chiếu biểu thức trong mã với quy tắc đó.
- Viết expected result độc lập với cách cài đặt.
- Kiểm tra cả trạng thái và tác dụng phụ.
- Liên kết test với Requirement ID và Rule ID.

Coverage cấu trúc cho biết test đã đi qua mã nào; kiểm thử dựa trên yêu cầu cho biết hành vi có đúng hợp đồng hay không.

## 12. So sánh các tiêu chí bao phủ logic

| Tiêu chí | Yêu cầu | Không bảo đảm |
|---|---|---|
| Statement coverage | Mỗi câu lệnh được thực thi | Mọi kết quả decision |
| Decision / branch coverage | Mỗi decision có true và false hoặc các nhánh cần thiết | Mỗi condition thành phần có đủ true/false |
| Condition coverage | Mỗi condition được đánh giá true và false | Decision tổng thể có đủ true/false |
| Condition/decision coverage (C/DC) | Cả condition coverage và decision coverage | Tính độc lập của từng condition |
| MC/DC | Mỗi condition độc lập làm thay đổi decision theo tiêu chí đã chọn | Mọi tổ hợp và mọi đường đi |
| Multiple-condition coverage | Mọi tổ hợp condition được kiểm tra | Mọi đường đi dài hoặc trạng thái nếu không mô hình hóa |
| Path coverage | Các đường đi khả thi được kiểm tra trong phạm vi | Bao phủ vô hạn khi có vòng lặp nếu không giới hạn |

Không có một tiêu chí nào chứng minh toàn bộ chất lượng phần mềm. Mức bao phủ cần được chọn theo yêu cầu, rủi ro và tiêu chuẩn của dự án.

## 13. Quy trình thiết kế test theo C/DC

Có thể áp dụng quy trình sau để chuyển biểu thức logic thành test case có dữ liệu và expected result.

### Bước 1: Xác định decision trong phạm vi

Đọc yêu cầu và mã nguồn liên quan. Ghi vị trí quyết định, mục đích nghiệp vụ và biểu thức Boolean được đánh giá.

### Bước 2: Tách condition thành phần

Phân rã biểu thức thành các condition nguyên tử theo cấu trúc logic. Gán Condition ID và ghi ý nghĩa nghiệp vụ của từng condition.

### Bước 3: Xác định giá trị của decision

Liệt kê điều kiện để decision true và false. Nếu có short-circuit, ghi rõ condition nào có thể không được đánh giá.

### Bước 4: Lập bảng chân trị hoặc bảng quyết định

Liệt kê các tổ hợp cần thiết, các tổ hợp khả thi và hành động tương ứng. Không giả định mọi tổ hợp đều hợp lệ.

### Bước 5: Chọn test đạt condition coverage

Với từng condition, tạo ít nhất một tình huống được đánh giá true và một tình huống được đánh giá false. Giữ các điều kiện khác phù hợp để đi đến condition cần kiểm tra.

### Bước 6: Chọn test đạt decision coverage

Bảo đảm mỗi decision tổng thể được đánh giá true và false. Với decision lồng nhau, thỏa các điều kiện dẫn đường trước.

### Bước 7: Đánh giá có cần MC/DC không

Nếu cần chứng minh từng condition có ảnh hưởng độc lập, chọn các cặp test theo MC/DC thay vì dừng ở C/DC.

### Bước 8: Bổ sung dữ liệu biên và test nghiệp vụ

Dùng BVA cho ngưỡng, decision table cho tổ hợp nghiệp vụ, state transition cho vòng đời và test theo rủi ro cho các tình huống có hậu quả lớn.

### Bước 9: Xác minh expected result

Kiểm tra phản hồi, trạng thái, dữ liệu được lưu, dữ liệu không được thay đổi, tác dụng phụ và log cần thiết.

### Bước 10: Thu thập coverage và truy vết

Chạy test, lưu báo cáo condition/decision, ghi các condition chưa đánh giá, liên kết Condition ID, Decision ID, Requirement ID và Test Case ID.

## 14. Ví dụ xuyên suốt: quyết định cho phép truy cập báo cáo

Giả sử quy tắc nghiệp vụ:

- Tài khoản phải đang hoạt động.
- Người dùng và báo cáo phải thuộc cùng tenant.
- Người dùng phải là ADMIN hoặc chủ sở hữu báo cáo.

Biểu thức:

~~~javascript
function canViewReport(user, report) {
  return user.isActive &&
    user.tenantId === report.tenantId &&
    (user.role === "ADMIN" || report.ownerId === user.id);
}
~~~

Đặt:

- A: user.isActive.
- B: user.tenantId === report.tenantId.
- C: user.role === "ADMIN".
- D: report.ownerId === user.id.

Quyết định:

\[
R = A \land B \land (C \lor D)
\]

### 14.1. Condition và decision

| ID | Điều kiện | Ý nghĩa |
|---|---|---|
| A | isActive | Tài khoản có đang hoạt động |
| B | tenant match | Người dùng và báo cáo cùng tenant |
| C | role = ADMIN | Người dùng có vai trò quản trị |
| D | owner match | Người dùng là chủ sở hữu báo cáo |
| R | A AND B AND (C OR D) | Quyết định cho phép xem |

### 14.2. Bộ test C/DC đại diện

| Test | A | B | C | D | R | Kết quả |
|---|---|---|---|---|---|---|
| TC-ACL-01 | T | T | T | F | T | Cho phép ADMIN xem trong tenant |
| TC-ACL-02 | F | T | T | T | F | Từ chối tài khoản không hoạt động |
| TC-ACL-03 | T | F | T | T | F | Từ chối khác tenant |
| TC-ACL-04 | T | T | F | T | T | Cho phép chủ sở hữu |
| TC-ACL-05 | T | T | F | F | F | Từ chối người không có quyền |

Bộ test này cho mỗi condition A, B, C và D cả true và false; decision R cũng có true và false. Cần kiểm tra cách công cụ xử lý short-circuit: khi A false hoặc B false, các condition phía sau có thể không được đánh giá. Các test TC-ACL-01, TC-ACL-04 và TC-ACL-05 cung cấp các giá trị cần thiết cho C và D khi luồng đi tới phần biểu thức đó.

### 14.3. Expected result và tác dụng phụ

Ngoài kết quả cho phép hoặc từ chối, xác minh:

- Khi được phép, response chỉ chứa báo cáo thuộc tenant hiện tại.
- Khi bị từ chối, không trả nội dung báo cáo hoặc metadata nhạy cảm.
- Không ghi nhận lượt truy cập thành công cho trường hợp bị từ chối.
- Audit log ghi nhận kết quả theo chính sách.
- Thay đổi role, tenant hoặc ownership được phản ánh theo thời điểm hiệu lực đã quy định.

### 14.4. Bổ sung test chuyên biệt

C/DC không bao phủ hết mọi quy tắc liên quan đến truy cập. Cần cân nhắc:

- ADMIN thuộc tenant khác.
- Chủ sở hữu đã bị khóa.
- Báo cáo bị xóa hoặc chuyển quyền sở hữu.
- Quyền bị thu hồi giữa lúc request đang xử lý.
- ID báo cáo không tồn tại.
- User ID hoặc tenant ID bị giả mạo trong request.
- Hai request truy cập đồng thời khi quyền đang thay đổi.

Những trường hợp này cần test theo quyền, trạng thái, ranh giới tenant và rủi ro bảo mật.

## 15. Viết test case và expected result

Mỗi test case cần cho biết condition nào đang được kiểm tra, decision nào được kích hoạt và cách xác minh kết quả.

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã test duy nhất |
| Requirement ID | Yêu cầu nghiệp vụ nguồn |
| Decision ID | Mã quyết định |
| Condition IDs | Các điều kiện thành phần liên quan |
| Condition values | True, false hoặc not evaluated |
| Preconditions | Trạng thái và quyền ban đầu |
| Input data | Giá trị cụ thể tạo ra condition |
| Action | Hành động thực hiện |
| Expected decision | True hoặc false |
| Expected behavior | Hành vi nghiệp vụ |
| Expected side effects | Dữ liệu, sự kiện, log và tác dụng phụ |
| Evidence | Kết quả test và coverage report |
| Cleanup | Cách khôi phục dữ liệu |

### 15.1. Gherkin minh họa

~~~gherkin
Scenario: Cho phép quản lý phê duyệt khi tài khoản hoạt động và ngân sách đủ
  Given người dùng có tài khoản đang hoạt động
  And người dùng có vai trò MANAGER
  And ngân sách còn đủ cho yêu cầu
  When người dùng gửi yêu cầu phê duyệt
  Then decision cho phép phê duyệt là true
  And yêu cầu chuyển sang trạng thái APPROVED
  And thông tin người phê duyệt được ghi nhận chính xác
~~~

~~~gherkin
Scenario: Từ chối quản lý khi ngân sách không đủ
  Given người dùng có tài khoản đang hoạt động
  And người dùng có vai trò MANAGER
  And ngân sách không đủ cho yêu cầu
  When người dùng gửi yêu cầu phê duyệt
  Then decision cho phép phê duyệt là false
  And yêu cầu không chuyển sang APPROVED
  And không ghi nhận tác dụng phụ phê duyệt
~~~

Các kịch bản cần dùng dữ liệu cụ thể trong test run. Nếu expected result còn phụ thuộc quy tắc chưa được xác nhận, cần làm rõ trước khi chốt test oracle.

## 16. Đọc báo cáo và xử lý khoảng trống C/DC

Báo cáo coverage cần cho biết condition và decision nào chưa có đủ kết quả.

### 16.1. Ma trận condition coverage

| Condition ID | True đã quan sát? | False đã quan sát? | Trạng thái |
|---|---|---|---|
| A | Có | Có | Covered |
| B | Có | Có | Covered |
| C | Có | Chưa | Missing false |
| D | Chưa | Có | Missing true |

### 16.2. Ma trận decision coverage

| Decision ID | True đã quan sát? | False đã quan sát? | Trạng thái |
|---|---|---|---|
| R1 | Có | Có | Covered |
| R2 | Có | Chưa | Missing false |
| R3 | Chưa | Có | Missing true |

Một bộ test chỉ đạt C/DC khi cả ma trận condition và ma trận decision đều không còn kết quả bắt buộc bị thiếu trong phạm vi.

### 16.3. Phân biệt chưa đánh giá với false

Với short-circuit hoặc decision lồng nhau, một condition có thể không được đánh giá trong một số test. Báo cáo cần giữ trạng thái not evaluated riêng. Không được tính nó là false để làm tăng condition coverage.

### 16.4. Condition đã chạy nhưng test fail

Coverage có thể ghi nhận condition và decision đã được đánh giá dù assertion thất bại. Vì vậy, báo cáo nên có hai trục:

- Coverage: condition và decision đã được thực thi với các kết quả nào.
- Test result: expected result có được đáp ứng không.

Test fail vẫn là bằng chứng về đường thực thi, nhưng không phải bằng chứng hệ thống đúng.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra decision true và false | Condition thành phần có thể thiếu một giá trị | Theo dõi condition coverage riêng |
| Cho rằng C/DC chứng minh tính độc lập | Bỏ sót condition bị che khuất bởi condition khác | Dùng MC/DC khi cần |
| Nhầm not evaluated với false | Báo cáo condition coverage sai | Theo dõi trạng thái chưa đánh giá |
| Bỏ qua short-circuit | Một condition không được thực thi như dự kiến | Thiết kế test để đi tới condition |
| Cho rằng C/DC kiểm tra mọi tổ hợp | Bỏ sót tổ hợp nhiều điều kiện | Dùng decision table hoặc multiple-condition testing |
| Không kiểm tra giá trị biên | Có thể bỏ sót lỗi tại ngưỡng | Kết hợp BVA |
| Không kiểm tra nhánh lồng nhau | Decision sâu chưa được đánh giá | Thỏa điều kiện dẫn đường trước |
| Dùng biểu thức mã làm expected result | Có thể xác nhận một lỗi cài đặt là đúng | Lấy expected result từ yêu cầu |
| Chỉ nhìn tỷ lệ tổng | Không biết condition hoặc decision nào còn thiếu | Lập ma trận chi tiết theo ID |
| Không xét trạng thái và thứ tự | Bỏ sót lỗi thời gian hoặc chuỗi sự kiện | Kết hợp state/sequence testing |
| Tính coverage là test pass | Che khuất lỗi assertion | Theo dõi coverage và kết quả test riêng |
| Không lưu cấu hình công cụ | Không tái tạo được số liệu | Ghi tool, version, scope và cách tính |

## 18. Mẫu báo cáo Condition/Decision Coverage

Có thể dùng mẫu sau trong test plan hoặc test report:

| Trường | Nội dung |
|---|---|
| Coverage Scope ID | Module, package hoặc chức năng |
| Build / Commit | Phiên bản mã được đo |
| Decision ID | Mã quyết định |
| Decision expression | Biểu thức logic |
| Condition IDs | Các điều kiện nguyên tử |
| Condition outcomes | True, false, not evaluated |
| Decision outcomes | True, false |
| Test Case IDs | Test tạo từng kết quả |
| Condition coverage | Tỷ lệ condition coverage |
| Decision coverage | Tỷ lệ decision coverage |
| C/DC result | Đạt hoặc chưa đạt |
| MC/DC required? | Có hoặc không, kèm căn cứ |
| Tool / Version | Công cụ và phiên bản |
| Exclusions | Nhánh hoặc condition loại trừ và lý do |
| Requirement / Rule IDs | Liên kết yêu cầu và quy tắc |
| Evidence | Test run, coverage report, log |

Ví dụ ghi nhận:

~~~text
Scope: APPROVAL-RULES
Build: release-candidate-12

Decision D1: A && B
Conditions:
  A - isManager: TRUE / FALSE observed
  B - hasBudget: TRUE / FALSE observed
Decision:
  D1: TRUE / FALSE observed

Condition coverage: 4/4 outcomes
Decision coverage: 2/2 outcomes
C/DC: 100% - MET
MC/DC: assessed separately
Tests: TC-APR-01, TC-APR-02, TC-APR-03
~~~

Đây là ví dụ định dạng. Số liệu dự án phải lấy từ test run và công cụ coverage thực tế. Cần lưu rõ condition nào không được đánh giá do short-circuit.

## 19. Checklist review trước khi chốt C/DC

**Mô hình logic**
- Mỗi decision đã được xác định rõ chưa?
- Các condition nguyên tử đã được tách và gán ID chưa?
- Biểu thức logic có phản ánh đúng yêu cầu nghiệp vụ không?
- Các condition có thể không được đánh giá do short-circuit không?

**Bao phủ condition và decision**
- Mỗi condition đã được đánh giá cả true và false chưa?
- Mỗi decision đã có kết quả true và false chưa?
- Not evaluated có được phân biệt với false không?
- Các quyết định lồng nhau đã được tiếp cận bằng tiền điều kiện phù hợp chưa?
- C/DC được tính từ cả hai tiêu chí riêng chưa?

**Giới hạn còn lại**
- Có cần MC/DC để chứng minh ảnh hưởng độc lập không?
- Có tổ hợp nhiều điều kiện rủi ro cao chưa được chạy không?
- Có giá trị biên, trạng thái, thứ tự hoặc thời gian cần test riêng không?
- Có quy tắc quyền hoặc dữ liệu nhạy cảm cần test chuyên biệt không?
- Expected result có độc lập với mã nguồn và được lấy từ yêu cầu không?

**Báo cáo và truy vết**
- Công cụ, phiên bản, phạm vi và cách đếm đã rõ chưa?
- Test fail có được phân biệt với condition chưa thực thi không?
- Condition ID, Decision ID, Requirement ID và Test Case ID có liên kết không?
- Có bằng chứng cho từng kết quả true/false không?
- Các giới hạn và exclusions đã được ghi rõ chưa?

## 20. Kết luận

Condition/decision coverage kết hợp bao phủ điều kiện và bao phủ quyết định. Nó yêu cầu mỗi condition thành phần được đánh giá với true và false, đồng thời mỗi decision tổng thể có cả kết quả true và false. Nhờ đó, C/DC cung cấp bằng chứng tốt hơn so với chỉ kiểm tra nhánh tổng thể.

Tuy nhiên, C/DC không chứng minh từng condition độc lập làm thay đổi decision, không kiểm tra mọi tổ hợp, giá trị biên, đường đi trạng thái, thứ tự sự kiện hoặc tính đúng đắn của expected result. Khi cần chứng minh ảnh hưởng độc lập, hãy dùng MC/DC theo tiêu chuẩn phù hợp. Với các khoảng trống còn lại, kết hợp decision table, BVA, state transition, kiểm thử theo rủi ro và xác minh tác dụng phụ. Báo cáo nên tách condition coverage, decision coverage và MC/DC, đồng thời ghi rõ cách xử lý short-circuit để người review hiểu chính xác điều gì đã và chưa được kiểm tra.
