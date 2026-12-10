# Dùng báo cáo coverage để tìm khoảng trống thiết kế

## Mục tiêu học tập

Sau bài học, bạn có thể đọc báo cáo coverage để xác định phần cấu trúc chương trình chưa được thực thi; phân biệt statement, branch/decision, condition, MC/DC, path và loop coverage; truy ngược từng khoảng trống tới điều kiện hoặc hành vi nghiệp vụ; thiết kế test case bổ sung với đầu vào và expected result cụ thể; đồng thời đánh giá giới hạn của số liệu coverage để tránh kết luận sai về chất lượng kiểm thử.

## 1. Báo cáo coverage giúp trả lời câu hỏi nào?

Báo cáo coverage (code coverage report) cho biết những phần nào của chương trình đã được thực thi trong một lần chạy hoặc một tập test. Báo cáo thường hiển thị tỷ lệ dòng lệnh, câu lệnh, nhánh, điều kiện, hàm hoặc đường đi đã được chạy. Khi xem chi tiết, người kiểm thử có thể tìm những đoạn mã chưa được chạm tới, những nhánh chỉ chạy theo một hướng và những điều kiện chưa có dữ liệu kiểm tra.

Trong thiết kế kiểm thử, báo cáo coverage là một nguồn bằng chứng để tìm khoảng trống. Ví dụ, một hàm kiểm tra mã giảm giá có nhánh chấp nhận và nhánh từ chối. Nếu báo cáo cho thấy chỉ nhánh chấp nhận được thực thi, bộ test chưa chứng minh hệ thống xử lý đúng trường hợp từ chối. Người kiểm thử cần quay lại quy tắc nghiệp vụ, xác định điều kiện làm nhánh từ chối xảy ra và bổ sung test case có expected result rõ ràng.

Báo cáo coverage thường được tạo bằng công cụ đo đạc (instrumentation) hoặc phân tích khi chạy test. Nó phản ánh cấu trúc chương trình trong phạm vi được đo và những lần chạy đã được ghi nhận. Vì vậy, trước khi diễn giải số liệu, cần biết:

- Phiên bản mã nguồn hoặc commit nào được đo.
- Tập test nào đã chạy và môi trường nào được sử dụng.
- Những thư mục, module hoặc file nào nằm trong phạm vi đo.
- Loại coverage nào đang được báo cáo.
- Mã sinh tự động, thư viện ngoài hoặc file bị loại trừ có nằm trong mẫu số không.
- Kết quả đã được gộp từ các tiến trình hoặc job chạy song song chưa.

Coverage cho biết test đã đi qua cấu trúc nào. Nó không tự chứng minh rằng assertion đúng, kết quả nghiệp vụ đúng hoặc mọi yêu cầu đã được kiểm tra. Hãy dùng báo cáo như bản đồ để đặt câu hỏi thiết kế tiếp theo.

## 2. Phân biệt structural coverage với requirement coverage

Hai góc nhìn này bổ sung cho nhau nhưng đo những điều khác nhau.

- **Structural coverage (bao phủ cấu trúc):** đo mức độ test thực thi các phần tử cấu trúc trong mã hoặc mô hình, như câu lệnh, nhánh, điều kiện và đường đi.
- **Requirement coverage (bao phủ yêu cầu):** đo mức độ yêu cầu, quy tắc nghiệp vụ hoặc tiêu chí chấp nhận đã được liên kết với test case và kết quả thực thi.
- **Behavior/scenario coverage (bao phủ hành vi/kịch bản):** đo những hành vi hoặc luồng nghiệp vụ đã được kiểm tra, chẳng hạn thanh toán thành công, từ chối, timeout và thử lại.

Một yêu cầu có thể được bao phủ bởi test case nhưng một nhánh mã tương ứng vẫn chưa chạy vì dữ liệu chưa kích hoạt nhánh. Ngược lại, mã có thể được thực thi bởi test nhưng không có assertion kiểm tra kết quả nghiệp vụ hoặc không truy vết được tới yêu cầu.

| Góc nhìn | Đơn vị được theo dõi | Câu hỏi chính |
|---|---|---|
| Structural coverage | Dòng lệnh, câu lệnh, nhánh, điều kiện, hàm, đường đi | Phần cấu trúc nào đã được thực thi? |
| Requirement coverage | Yêu cầu, quy tắc, tiêu chí chấp nhận | Yêu cầu nào có test và kết quả? |
| Scenario coverage | Luồng chính, luồng thay thế, ngoại lệ | Hành vi nghiệp vụ nào đã được kiểm tra? |
| Risk coverage | Rủi ro, tác động và khả năng xảy ra | Rủi ro quan trọng nào đã có biện pháp kiểm tra? |

Không thể dùng một tỷ lệ để thay thế các góc nhìn còn lại. Một dự án có thể đạt 95% statement coverage nhưng vẫn thiếu test cho quy tắc hoàn tiền quan trọng. Một yêu cầu có thể được gắn test ID nhưng test chỉ chạy nhánh thành công, chưa kiểm tra nhánh lỗi.

Khi tìm khoảng trống thiết kế, hãy đối chiếu báo cáo coverage với yêu cầu và kịch bản. Mục tiêu là xác định phần cấu trúc chưa được chạy có tương ứng với hành vi nào cần kiểm tra, và phần cấu trúc đã chạy có được xác minh bằng expected result hay chưa.

## 3. Các loại structural coverage thường gặp

Công cụ và ngôn ngữ có thể dùng tên gọi hoặc cách tính hơi khác nhau. Hãy đọc định nghĩa của công cụ đang dùng và xác định mẫu số trước khi so sánh kết quả.

### 3.1. Statement coverage – bao phủ câu lệnh

Statement coverage đo tỷ lệ câu lệnh thực thi được đã được chạy ít nhất một lần.

\[
\text{Statement coverage} =
\frac{\text{Số câu lệnh đã thực thi}}
{\text{Tổng số câu lệnh được đo}}
\times 100\%
\]

Ví dụ, hàm có 10 câu lệnh thực thi được và test chạy qua 8 câu thì statement coverage là 80%.

Statement coverage giúp tìm đoạn mã chưa từng được thực thi. Tuy nhiên, một câu lệnh điều kiện có thể được chạy mà chỉ có một kết quả của điều kiện xảy ra. Vì vậy, statement coverage không bảo đảm mọi nhánh của quyết định đều đã được kiểm tra.

### 3.2. Branch/decision coverage – bao phủ nhánh/quyết định

Branch coverage kiểm tra các kết quả có thể đi ra từ một điểm rẽ nhánh. Với điều kiện Boolean đơn giản, thường cần cả kết quả True và False. Với cấu trúc switch, cần xem từng nhánh case, default hoặc cách công cụ định nghĩa nhánh.

\[
\text{Branch coverage} =
\frac{\text{Số nhánh đã thực thi}}
{\text{Tổng số nhánh được đo}}
\times 100\%
\]

Ví dụ:

~~~text
if (balance >= amount) {
    approve();
} else {
    reject();
}
~~~

Để bao phủ hai nhánh, cần ít nhất một test có **balance >= amount** và một test có điều kiện sai. Chỉ chạy test có số dư đủ sẽ thực thi câu lệnh if và approve, nhưng chưa kiểm tra nhánh reject.

Decision coverage thường được dùng gần nghĩa với branch coverage đối với các quyết định Boolean. Tuy nhiên, cách đếm nhánh ở các cấu trúc như exception handler, switch, short-circuit hoặc biểu thức điều kiện có thể khác giữa công cụ. Hãy dùng định nghĩa cụ thể của báo cáo.

### 3.3. Condition coverage – bao phủ điều kiện thành phần

Một quyết định có thể gồm nhiều điều kiện nhỏ. Condition coverage kiểm tra mỗi điều kiện thành phần nhận cả giá trị True và False ít nhất một lần.

Ví dụ:

~~~text
if (isMember && couponValid) {
    applyDiscount();
}
~~~

Hai điều kiện là **isMember** và **couponValid**. Bộ test cần làm mỗi điều kiện có lúc True, có lúc False. Nhưng điều đó chưa chắc làm toàn bộ quyết định nhận cả True và False.

Với biểu thức **A || B**, hai lần chạy **(A=True, B=False)** và **(A=False, B=True)** làm A và B đều có cả True lẫn False, nhưng quyết định **A || B** luôn True. Như vậy condition coverage có thể đạt trong khi nhánh False của quyết định chưa được chạy.

### 3.4. MC/DC – Modified Condition/Decision Coverage

MC/DC yêu cầu chứng minh mỗi điều kiện thành phần có thể làm thay đổi kết quả của quyết định một cách độc lập, trong khi các điều kiện còn lại được giữ phù hợp theo quy tắc MC/DC đang áp dụng.

Ví dụ với quyết định **A && B**:

| Test | A | B | Kết quả quyết định |
|---|---|---|---|
| 1 | True | True | True |
| 2 | False | True | False |
| 3 | True | False | False |

- So sánh test 1 và 2: chỉ A thay đổi, kết quả quyết định thay đổi.
- So sánh test 1 và 3: chỉ B thay đổi, kết quả quyết định thay đổi.

Bộ ba này cho thấy ảnh hưởng độc lập của A và B đối với quyết định. Với biểu thức nhiều điều kiện, cần xây dựng các cặp test chứng minh từng điều kiện có ảnh hưởng riêng. Một số tiêu chuẩn và công cụ phân biệt biến thể MC/DC, chẳng hạn unique-cause và masking; cần tuân theo định nghĩa áp dụng cho dự án.

MC/DC mạnh hơn condition coverage thông thường và hữu ích ở phần mềm có yêu cầu đảm bảo cao. Nó đòi hỏi thiết kế dữ liệu có chủ đích; không thể chỉ nhìn tỷ lệ branch rồi suy ra MC/DC đã đạt.

### 3.5. Multiple-condition coverage – bao phủ mọi tổ hợp điều kiện

Với một quyết định có n điều kiện Boolean độc lập, multiple-condition coverage yêu cầu kiểm tra mọi tổ hợp giá trị của chúng. Số tổ hợp lý thuyết là:

\[
2^n
\]

Ba điều kiện tạo ra 8 tổ hợp; năm điều kiện tạo ra 32 tổ hợp. Cách này có thể phát hiện tương tác phức tạp giữa điều kiện, nhưng chi phí tăng nhanh. Ràng buộc logic có thể khiến một số tổ hợp không thể xảy ra; phải ghi căn cứ loại trừ và xác định mẫu số phù hợp.

### 3.6. Function/method coverage – bao phủ hàm/phương thức

Function coverage đo tỷ lệ hàm hoặc phương thức được gọi ít nhất một lần. Chỉ biết một hàm đã được gọi chưa cho biết mọi nhánh bên trong hàm đã chạy.

Một hàm **calculateFee()** có thể được gọi trong nhiều test nhưng chỉ chạy đường xử lý giao hàng tiêu chuẩn. Nhánh miễn phí hoặc nhánh khu vực đặc biệt vẫn có thể chưa được kiểm tra.

### 3.7. Path coverage – bao phủ đường đi

Path coverage xem xét chuỗi các nhánh hoặc chuyển tiếp đi qua chương trình. Một hàm có nhiều quyết định có thể tạo ra nhiều đường đi kết hợp. Vòng lặp làm số đường đi tăng rất nhanh hoặc không giới hạn.

Bao phủ mọi đường đi thường không khả thi với chương trình thực tế. Nhóm có thể đặt giới hạn độ dài đường đi, số lần lặp hoặc tập đường đi theo rủi ro. Phải ghi rõ phạm vi và giới hạn thay vì tuyên bố “100% path coverage” khi chỉ kiểm tra một tập hữu hạn.

### 3.8. Loop coverage – bao phủ vòng lặp

Với vòng lặp, các trường hợp quan trọng thường gồm:

- Không lặp lần nào.
- Lặp đúng một lần.
- Lặp nhiều lần.
- Đạt giới hạn cho phép.
- Vượt hoặc chạm giới hạn theo cách hệ thống quy định.

Ví dụ, bộ xử lý danh sách cần được kiểm tra với danh sách rỗng, một phần tử và nhiều phần tử. Nếu có giới hạn kích thước, bổ sung các trường hợp tại ranh giới và vượt giới hạn. Chỉ chạy vòng lặp với một danh sách dài không bảo đảm nhánh danh sách rỗng đã được kiểm tra.

### 3.9. Các loại coverage khác

Tùy công cụ và mục tiêu, báo cáo còn có thể gồm:

- **Call coverage:** các lời gọi giữa hàm hoặc thành phần đã được thực hiện.
- **Exception coverage:** các nhánh xử lý ngoại lệ đã được kích hoạt.
- **Data-flow coverage:** các quan hệ định nghĩa và sử dụng biến (def-use) được kiểm tra.
- **Model/state/transition coverage:** trạng thái và chuyển tiếp trong mô hình hành vi đã được thực hiện.
- **API/endpoint coverage:** các endpoint hoặc operation được gọi trong phạm vi đo.

Các loại này có đơn vị và cách tính riêng. Không cộng hoặc so sánh tỷ lệ giữa chúng như thể cùng một đại lượng.

## 4. Đọc một báo cáo coverage đúng cách

Một báo cáo thường có phần tổng quan và phần chi tiết theo package, module, file, lớp hoặc hàm. Đừng dừng ở con số tổng; cần tìm chính xác phần cấu trúc nào chưa được thực thi và vì sao.

### 4.1. Đọc phạm vi và mẫu số

Trước khi diễn giải, xác nhận:

- File nào được đưa vào báo cáo.
- File nào bị loại trừ và lý do.
- Có tính mã sinh tự động hoặc mã adapter không.
- Có bỏ qua test helper, generated source hoặc dependency ngoài không.
- Công cụ đo dòng, câu lệnh, nhánh hay điều kiện.
- Mẫu số có thay đổi giữa các lần chạy không.

Một báo cáo có thể hiển thị 100% vì chỉ đo một thư mục nhỏ. Nếu module quan trọng bị loại khỏi phạm vi, tỷ lệ tổng không đại diện cho toàn bộ sản phẩm.

### 4.2. Đọc tổng quan rồi đi xuống chi tiết

Một cách đọc hiệu quả:

1. Xem tỷ lệ tổng của từng loại coverage.
2. Tìm module hoặc package có tỷ lệ thấp hoặc giảm mạnh.
3. Mở file và hàm có nhiều nhánh chưa chạy.
4. Xem dòng hoặc điều kiện được đánh dấu chưa bao phủ.
5. Đọc đoạn mã xung quanh để hiểu guard và tác động.
6. Đối chiếu với yêu cầu, bảng quyết định hoặc kịch bản.
7. Xác định test data nào có thể kích hoạt phần chưa bao phủ.

Đừng ưu tiên chỉ theo tỷ lệ thấp nhất. Một module ít dòng nhưng xử lý quyền truy cập hoặc tính tiền có thể có rủi ro cao hơn một module lớn xử lý định dạng hiển thị.

### 4.3. Phân biệt chưa thực thi với chưa có bằng chứng

Một số báo cáo dùng màu để biểu thị dòng đã chạy và chưa chạy; một số hiển thị nhánh thiếu theo từng quyết định. Hãy kiểm tra chú giải và định nghĩa của công cụ.

- Dòng chưa chạy có thể là nhánh chưa được kích hoạt.
- Dòng được chạy không chứng minh kết quả đã được assertion.
- Nhánh có thể chưa được đo do cấu hình instrumentation.
- Dữ liệu coverage có thể thiếu nếu test process không xuất hoặc không gộp file kết quả.
- Một phần mã có thể được chạy trong test khác nhưng không nằm trong tập kết quả đang xem.

Nếu dữ liệu báo cáo không đầy đủ, hãy sửa cách thu thập trước khi kết luận rằng test design có khoảng trống.

### 4.4. So sánh giữa các lần chạy

Khi so sánh hai báo cáo, cần giữ cùng phạm vi đo hoặc giải thích thay đổi. Ghi nhận:

- Commit hoặc build ID.
- Tập test và cấu hình chạy.
- Phiên bản công cụ.
- Bộ lọc và file loại trừ.
- Môi trường và cờ cấu hình.
- Các thay đổi trong mã nguồn làm mẫu số tăng hoặc giảm.

Tỷ lệ có thể giảm dù test không kém đi, đơn giản vì mã mới được thêm vào. Tỷ lệ có thể tăng khi một phần mã bị xóa hoặc bị loại khỏi phạm vi. Hãy xem cả số lượng phần tử đã bao phủ và chưa bao phủ, không chỉ phần trăm.

## 5. Quy trình biến khoảng trống coverage thành test case

Báo cáo chỉ ra vị trí cấu trúc chưa được thực thi. Người thiết kế kiểm thử cần giải thích hành vi tương ứng và tạo test case để kiểm tra nó.

### Bước 1: Chốt báo cáo và phiên bản mã

Ghi build/commit, test suite, môi trường, loại coverage và phạm vi file. Bảo đảm báo cáo được tạo từ lần chạy đầy đủ, không bị thiếu kết quả từ job hoặc tiến trình.

### Bước 2: Xác định phần tử chưa bao phủ

Chọn dòng, câu lệnh, nhánh, điều kiện hoặc chuyển tiếp cụ thể. Ghi file, hàm, dòng hoặc ID phần tử nếu công cụ cung cấp.

### Bước 3: Đọc mã và tìm quy tắc chi phối

Đọc đủ đoạn mã liên quan để xác định:

- Điều kiện nào dẫn tới nhánh chưa chạy?
- Dữ liệu hoặc trạng thái nào làm điều kiện đúng/sai?
- Nhánh thực hiện tác động gì?
- Kết quả nào người dùng hoặc hệ thống có thể quan sát?
- Quy tắc nghiệp vụ hoặc yêu cầu nào cho phép hành vi đó?

Không suy ra expected result chỉ từ tên hàm hoặc thông báo trong mã. Hãy đối chiếu hợp đồng và quy tắc đã xác nhận.

### Bước 4: Phân loại nguyên nhân khoảng trống

Một đoạn mã chưa chạy có thể do:

- Chưa có test case cho hành vi.
- Có test nhưng dữ liệu không kích hoạt đúng nhánh.
- Tiền điều kiện hoặc fixture không được thiết lập đúng.
- Test bị skip, bị chặn hoặc không chạy trong job đo coverage.
- Nhánh phụ thuộc môi trường, feature flag hoặc quyền chưa được cấu hình.
- Mã không thể đạt tới do lỗi logic hoặc trạng thái không hợp lệ.
- Mã đã lỗi thời hoặc không còn cần thiết.
- Báo cáo thiếu dữ liệu hoặc cấu hình đo sai.

Phân loại trước khi sửa giúp tránh thêm test vô ích cho mã chết hoặc sửa sai cấu hình đo.

### Bước 5: Thiết kế test case cho nhánh

Ghi tối thiểu:

- Test case ID và yêu cầu liên quan.
- Điểm đầu/tiền điều kiện.
- Dữ liệu làm điều kiện nhánh được kích hoạt.
- Hành động hoặc sự kiện.
- Expected result ở giao diện, API hoặc trạng thái dữ liệu.
- Assertion cho tác động quan trọng và bất biến.
- Bằng chứng cần thu thập.

Nếu nhánh là điều kiện từ chối, test cần xác minh cả phản hồi từ chối và việc không có tác động ngoài dự kiến. Nếu nhánh là xử lý lỗi, cần kiểm tra khả năng retry, rollback hoặc trạng thái chờ theo quy tắc.

### Bước 6: Chạy test và xem lại báo cáo

Chạy test trong cùng phạm vi đo, kiểm tra test thực sự chạy, assertion đạt và phần tử coverage được ghi nhận. Một test mới có thể tăng coverage nhưng vẫn không có giá trị nếu chỉ thực thi mã mà không kiểm tra hành vi.

### Bước 7: Đánh giá tác động và cập nhật truy vết

Cập nhật liên kết giữa yêu cầu, quy tắc, phần tử cấu trúc và test case. Nếu khoảng trống là mã chết hoặc hành vi ngoài phạm vi, ghi quyết định và người phê duyệt thay vì cố tạo dữ liệu không thể xảy ra.

## 6. Ví dụ xuyên suốt: tìm khoảng trống trong điều kiện áp dụng mã giảm giá

Giả sử quy tắc nghiệp vụ đã xác nhận:

- Chỉ khách hàng đang hoạt động mới được áp dụng mã.
- Mã phải hợp lệ và chưa hết hạn.
- Tổng giá trị hàng hóa phải đạt mức tối thiểu của mã.
- Nếu tất cả điều kiện đạt, hệ thống áp dụng giảm giá.
- Nếu điều kiện không đạt, hệ thống từ chối theo lý do đã quy định.

Mã giả:

~~~text
function canApplyCoupon(customer, coupon, order):
    if not customer.active:
        return "ACCOUNT_INACTIVE"

    if coupon.valid and not coupon.expired and order.total >= coupon.minimum:
        return "COUPON_APPLIED"

    return "COUPON_REJECTED"
~~~

Quyết định thứ hai có ba điều kiện thành phần:

- A: coupon.valid
- B: not coupon.expired
- C: order.total >= coupon.minimum

Để kiểm tra nhánh áp dụng và nhánh từ chối, cần có ít nhất một lần quyết định thứ hai đúng và một lần sai. Để kiểm tra từng điều kiện độc lập theo MC/DC cho biểu thức A AND B AND C, có thể dùng các bộ dữ liệu sau:

| Test | Khách active? | A: Mã hợp lệ | B: Chưa hết hạn | C: Đạt ngưỡng | Kết quả mong đợi |
|---|---|---|---|---|---|
| TC-CP-01 | Có | True | True | True | COUPON_APPLIED |
| TC-CP-02 | Có | False | True | True | COUPON_REJECTED |
| TC-CP-03 | Có | True | False | True | COUPON_REJECTED |
| TC-CP-04 | Có | True | True | False | COUPON_REJECTED |
| TC-CP-05 | Không | True | True | True | ACCOUNT_INACTIVE |

So sánh TC-CP-01 với TC-CP-02 cho thấy A thay đổi một mình và kết quả quyết định thay đổi. So sánh TC-CP-01 với TC-CP-03 chứng minh ảnh hưởng riêng của B. So sánh TC-CP-01 với TC-CP-04 chứng minh ảnh hưởng riêng của C. TC-CP-05 kiểm tra nhánh từ chối do tài khoản không hoạt động.

Trong ví dụ này, bốn ca đầu đáp ứng mục tiêu MC/DC cho quyết định ba điều kiện theo cách unique-cause đơn giản; ca thứ năm kiểm tra quyết định trước đó. Khi dùng công cụ hoặc chuẩn có quy tắc MC/DC cụ thể, cần xác nhận cách xử lý điều kiện không được đánh giá do short-circuit.

### 6.1. Diễn giải một báo cáo giả định

Giả sử báo cáo sau lần chạy đầu cho thấy:

| Phần tử | Kết quả |
|---|---|
| if not customer.active – nhánh True | Đã bao phủ |
| if not customer.active – nhánh False | Đã bao phủ |
| Quyết định A AND B AND C – nhánh True | Đã bao phủ |
| Quyết định A AND B AND C – nhánh False | Đã bao phủ |
| Điều kiện A nhận False | Chưa bao phủ |
| Điều kiện B nhận False | Đã bao phủ |
| Điều kiện C nhận False | Chưa bao phủ |

Báo cáo cho thấy nhánh tổng thể đã chạy cả hai hướng, nhưng điều kiện A và C chưa từng nhận False. Điều kiện B đã nhận False nên nhánh từ chối của quyết định được kích hoạt. Nếu mục tiêu chỉ là branch coverage, có thể đã đủ. Nếu yêu cầu là condition coverage hoặc MC/DC, cần bổ sung TC-CP-02 và TC-CP-04; giữ TC-CP-03 làm trường hợp B=False để tạo cặp so sánh với TC-CP-01.

Sau khi thêm các ca, cần xác minh:
- Test thực sự chạy trong tập kết quả coverage.
- Mỗi điều kiện nhận True và False.
- Mỗi cặp test MC/DC chỉ thay đổi điều kiện mục tiêu trong khi các điều kiện còn lại được giữ phù hợp.
- Kết quả trả về đúng mã nghiệp vụ.
- Không có giảm giá được ghi nhận khi một điều kiện không đạt.
- Không có thay đổi dữ liệu ngoài dự kiến khi bị từ chối.

Ví dụ cho thấy phần trăm branch có thể đạt nhưng mục tiêu bao phủ điều kiện vẫn chưa đạt. Cần đọc đúng loại coverage đang được yêu cầu.

## 7. Dùng khoảng trống để phát hiện vấn đề trong thiết kế test

Không phải mọi dòng chưa bao phủ đều cần một test case mới. Hãy xem nguyên nhân và ý nghĩa nghiệp vụ.

| Dấu hiệu trong báo cáo | Câu hỏi cần đặt ra | Hướng xử lý có thể phù hợp |
|---|---|---|
| Một nhánh từ chối chưa chạy | Có lớp dữ liệu không hợp lệ nào chưa có test? | Bổ sung test cho lớp hoặc điều kiện từ chối. |
| Một điều kiện luôn True | Có thiếu dữ liệu làm nó False, hay quy tắc khiến False bất khả thi? | Bổ sung test âm hoặc ghi căn cứ bất khả thi. |
| Một điều kiện luôn False | Fixture có thiết lập sai không? Có nhánh cấu hình chưa bật? | Sửa fixture/môi trường hoặc bổ sung dữ liệu phù hợp. |
| Một catch/exception handler chưa chạy | Lỗi phụ thuộc nào có thể kích hoạt? | Dùng stub/fault injection an toàn và kiểm tra xử lý lỗi. |
| Một vòng lặp chỉ chạy một lần | Có trường hợp rỗng hoặc nhiều phần tử? | Bổ sung test 0, 1, nhiều lần và ranh giới. |
| Một hàm không được gọi | Chức năng chưa được kiểm thử, không còn dùng hay bị loại khỏi scope? | Truy vết tới yêu cầu; bổ sung test, loại mã hoặc ghi lý do. |
| Một nhánh chỉ chạy trong môi trường đặc biệt | Cấu hình/feature flag nào kích hoạt nó? | Thêm cấu hình test được kiểm soát và ghi rõ điều kiện. |
| Coverage giảm sau thay đổi | Mã mới có nhánh mới hay phạm vi đo thay đổi? | Xem diff mã, test và cấu hình báo cáo. |

### 7.1. Thiếu test hay mã không thể đạt tới?

Một nhánh chưa chạy có thể là mã chết (dead code), nhánh không thể đạt (unreachable code), hoặc nhánh hợp lệ nhưng chưa có dữ liệu kích hoạt.

Hãy kiểm tra:

1. Có đường đi hợp lệ từ điểm đầu đến đoạn mã không?
2. Guard có thể đúng trong miền dữ liệu và trạng thái thực tế không?
3. Có ràng buộc nào làm tổ hợp đầu vào bất khả thi không?
4. Mã có còn được gọi hoặc còn thuộc phạm vi sản phẩm không?
5. Có cấu hình hoặc feature flag khiến đoạn mã chỉ hoạt động trong môi trường khác không?

Nếu mã được cho là cần thiết nhưng không thể đạt tới, đây có thể là lỗi trong thiết kế hoặc triển khai. Nếu mã không còn cần thiết, cần quyết định loại bỏ hoặc loại trừ có kiểm soát. Không tạo test bằng cách phá vỡ bất biến chỉ để làm tỷ lệ coverage tăng.

### 7.2. Phân biệt test chưa chạy với test chạy nhưng không đo

Có thể test đã chạy trong pipeline nhưng báo cáo không ghi nhận vì:
- Test chạy trên build khác với build được instrument.
- Worker hoặc tiến trình con không xuất dữ liệu coverage.
- Kết quả từ nhiều shard chưa được merge.
- File nằm ngoài include filter.
- Test bị skip hoặc chạy trong job không thu thập coverage.

Trước khi thay đổi test design, hãy xác nhận dữ liệu coverage đáng tin cậy. Nếu không, nhóm có thể thêm test trùng lặp mà không giải quyết nguyên nhân.

## 8. Đọc các khoảng trống theo loại cấu trúc

### 8.1. Khoảng trống statement

Khi một câu lệnh chưa chạy, tìm điều kiện và đường đi dẫn tới câu lệnh. Câu lệnh có thể nằm trong:
- Nhánh if chưa được kích hoạt.
- case chưa được chọn.
- Handler ngoại lệ chưa được gọi.
- Hàm chưa được gọi.
- Vòng lặp không có phần tử phù hợp.

Hãy thiết kế test để kích hoạt đúng đường đi và kiểm tra tác động. Nếu câu lệnh là log hoặc telemetry, expected result có thể là sự kiện/log được ghi đúng theo hợp đồng quan sát.

### 8.2. Khoảng trống branch

Với mỗi quyết định, lập bảng các kết quả có thể xảy ra. Nếu nhánh True đã chạy mà False chưa chạy, xác định đầu vào khiến điều kiện sai. Với điều kiện kết hợp, phân biệt nhánh quyết định tổng thể với từng điều kiện thành phần.

Không dùng một giá trị đầu vào “gần giống” mà không chứng minh nó làm điều kiện chuyển sang hướng mong muốn. Kiểm tra dữ liệu thực tế sau khi chuẩn hóa, làm tròn hoặc áp dụng default.

### 8.3. Khoảng trống condition và MC/DC

Liệt kê từng điều kiện nguyên tử. Tạo bảng tổ hợp và đánh dấu:
- Điều kiện nào đã nhận True/False.
- Quyết định tổng thể có nhận True/False.
- Cặp test nào chứng minh ảnh hưởng độc lập của từng điều kiện.
- Tổ hợp nào không thể xảy ra do ràng buộc.

Với biểu thức short-circuit, một điều kiện phía sau có thể không được đánh giá trong một lần chạy. Cần hiểu cách công cụ tính condition coverage và thiết kế các test để điều kiện thực sự được đánh giá khi cần.

### 8.4. Khoảng trống loop

Đọc số lần lặp thực tế và điều kiện thoát. Với vòng lặp xử lý danh sách, hãy xem xét danh sách rỗng, một phần tử, nhiều phần tử và kích thước tại giới hạn. Với vòng lặp retry, kiểm tra lần đầu, lần tiếp theo, thành công sau retry và vượt giới hạn theo chính sách.

### 8.5. Khoảng trống exception

Một handler chưa được thực thi có thể cần mô phỏng lỗi của phụ thuộc. Hãy xác định:
- Lỗi nào có thể xảy ra?
- Thành phần nào phát sinh lỗi?
- Hệ thống cần retry, rollback, chuyển trạng thái chờ hay trả lỗi?
- Có tài nguyên nào phải giải phóng?
- Bằng chứng nào xác nhận không có tác động trùng?

Dùng stub, fake hoặc fault injection trong môi trường kiểm thử được kiểm soát. Không gây lỗi trên hệ thống thật chỉ để tăng coverage.

## 9. Ưu tiên khoảng trống theo rủi ro

Không phải khoảng trống nào cũng có cùng mức quan trọng. Ưu tiên theo tác động nghiệp vụ, khả năng xảy ra, độ phức tạp và mức độ phơi nhiễm.

Có thể đánh giá theo các câu hỏi:

- Nếu nhánh sai, có gây mất tiền, lộ dữ liệu, mất quyền hoặc sai trạng thái không?
- Điều kiện có được sử dụng thường xuyên không?
- Nhánh có phụ thuộc nhiều dịch vụ hoặc xử lý bất đồng bộ không?
- Có lịch sử defect ở khu vực này không?
- Mã mới thay đổi gần đây không?
- Test có thể tái hiện và kiểm tra kết quả đáng tin cậy không?

Một ma trận ưu tiên đơn giản:

| Mức | Dấu hiệu | Hành động |
|---|---|---|
| Cao | Ảnh hưởng tiền, quyền, dữ liệu nhạy cảm, tính toàn vẹn hoặc giao dịch quan trọng | Thiết kế test có mục tiêu ngay; cân nhắc branch/condition/MC/DC cao hơn. |
| Trung bình | Ảnh hưởng chức năng chính nhưng có giới hạn hoặc có thể khôi phục | Bổ sung test cho nhánh và dữ liệu đại diện trong kế hoạch gần nhất. |
| Thấp | Mã ít dùng, tác động nhỏ, có workaround rõ | Ghi nhận, xác minh phạm vi và xử lý theo kế hoạch. |

Tỷ lệ coverage thấp là tín hiệu cần điều tra, không phải tự động là mức rủi ro cao. Một nhánh chưa chạy trong kiểm tra quyền có thể quan trọng hơn nhiều dòng chưa chạy trong định dạng giao diện.

## 10. Tăng coverage mà vẫn giữ chất lượng test

Mục tiêu không phải làm mọi dòng đổi màu xanh. Mục tiêu là kiểm tra hành vi có ý nghĩa và có bằng chứng.

### 10.1. Gắn assertion với hành vi

Mỗi test mới cần kiểm tra expected result, không chỉ gọi hàm hoặc đi qua dòng mã. Ví dụ, khi kích hoạt nhánh từ chối thanh toán, cần xác minh mã kết quả, trạng thái đơn, số giao dịch và tác động tồn kho theo yêu cầu.

### 10.2. Kiểm tra cả trạng thái và tác động phụ

Một nhánh có thể trả đúng thông báo nhưng vẫn ghi dữ liệu sai. Với thao tác thay đổi dữ liệu, kiểm tra:
- Trạng thái trước và sau.
- Số bản ghi được tạo/cập nhật.
- Quan hệ giữa các bản ghi.
- Tác động đến hệ thống phụ thuộc.
- Bất biến và khả năng lặp an toàn.

### 10.3. Dùng mutation testing như phép kiểm tra bổ sung

Mutation testing tạo các thay đổi nhỏ có chủ ý trong mã, chẳng hạn đổi **>=** thành **>** hoặc đảo một điều kiện, rồi kiểm tra xem test có phát hiện thay đổi hay không. Nếu test vẫn pass sau một mutation có ý nghĩa, assertion có thể chưa đủ nhạy hoặc dữ liệu chưa chạm đúng khác biệt.

Mutation testing không thay thế coverage. Nó bổ sung góc nhìn về khả năng test phát hiện lỗi. Chọn mutation có ý nghĩa và diễn giải kết quả theo công cụ; không phải mọi mutation đều hợp lệ hoặc cần được giết bởi test.

### 10.4. Tránh test chỉ để chạm dòng

Một test gọi hàm với dữ liệu giả nhưng không có assertion có thể tăng statement coverage mà không kiểm tra hành vi. Test dựa vào chi tiết triển khai dễ hỏng khi refactor và không chứng minh quy tắc nghiệp vụ.

Mỗi test cần trả lời: yêu cầu hoặc rủi ro nào được kiểm tra, dữ liệu nào kích hoạt hành vi, và kết quả nào chứng minh hệ thống xử lý đúng?

### 10.5. Giữ test độc lập và tái lập

Dữ liệu, môi trường và trạng thái ban đầu cần được thiết lập rõ. Test chạy song song không được dùng chung tài nguyên gây ảnh hưởng lẫn nhau. Cleanup cần khôi phục dữ liệu thuộc test run sau khi bằng chứng được lưu.

## 11. Cách đặt mục tiêu coverage và báo cáo ngoại lệ

Mục tiêu coverage nên được xác định theo loại phần mềm, rủi ro, tiêu chuẩn và phạm vi. Không có một tỷ lệ duy nhất phù hợp cho mọi dự án.

Khi đặt mục tiêu, ghi rõ:
- Loại coverage được yêu cầu.
- Phạm vi mã được đo.
- Cách xử lý mã sinh tự động và mã ngoài phạm vi.
- Mức bao phủ tối thiểu hoặc mục tiêu theo module.
- Các nhánh không thể đạt và căn cứ.
- Cách xử lý test bị chặn hoặc môi trường chưa hỗ trợ.
- Người phê duyệt ngoại lệ và thời điểm xem xét lại.

Không được loại một nhánh khỏi mẫu số chỉ vì khó kiểm thử hoặc làm giảm tỷ lệ. Mọi exclusion cần có lý do, phạm vi và phê duyệt theo quy trình dự án.

Báo cáo hữu ích nên gồm:
- Tổng quan statement/branch/condition hoặc loại đã chọn.
- Module và file có khoảng trống đáng chú ý.
- Danh sách nhánh/điều kiện chưa bao phủ.
- Test case bổ sung và yêu cầu liên quan.
- Các phần tử bất khả thi hoặc được loại trừ cùng căn cứ.
- Kết quả thực thi và assertion.
- So sánh với baseline hoặc build trước.
- Rủi ro còn lại và hành động tiếp theo.

## 12. Truy vết từ coverage gap đến test case

Để tránh tạo test không có mục đích, duy trì liên kết giữa cấu trúc mã và hành vi nghiệp vụ.

| Thành phần | Thông tin ví dụ |
|---|---|
| Requirement | REQ-COUPON-04: chỉ áp dụng mã còn hiệu lực. |
| Business rule | Mã hợp lệ, chưa hết hạn và đơn đạt ngưỡng. |
| Source element | Hàm canApplyCoupon, điều kiện A AND B AND C. |
| Coverage gap | Điều kiện not coupon.expired chưa từng False. |
| Test case | TC-CP-03: mã hợp lệ nhưng đã hết hạn. |
| Expected result | Trả COUPON_REJECTED, không ghi nhận giảm giá. |
| Evidence | Test result, trạng thái đơn, dữ liệu ưu đãi và báo cáo coverage. |
| Defect link | Mã lỗi nếu kết quả thực tế khác kỳ vọng. |

Chuỗi truy vết:

**Requirement → Business rule → Source element/branch → Coverage gap → Test case → Expected result → Execution evidence → Defect**

Một yêu cầu có thể liên quan tới nhiều nhánh. Một nhánh có thể hỗ trợ nhiều yêu cầu. Duy trì liên kết hai chiều giúp nhóm đánh giá tác động khi yêu cầu hoặc mã nguồn thay đổi.

## 13. Những lỗi thường gặp khi đọc báo cáo

- **Chỉ nhìn phần trăm tổng:** tỷ lệ cao có thể che khuất nhánh quan trọng chưa chạy. Hãy xem chi tiết theo module, hàm và loại coverage.
- **Đồng nhất statement với branch coverage:** câu lệnh đã chạy nhưng một hướng quyết định có thể chưa chạy. Hãy đọc đúng metric.
- **Coi condition coverage là MC/DC:** mỗi điều kiện có True/False chưa chứng minh ảnh hưởng độc lập tới kết quả quyết định. Hãy lập các cặp test MC/DC.
- **Coi 100% coverage là không còn lỗi:** test có thể thực thi mã mà không kiểm tra output hoặc assertion. Hãy xem chất lượng expected result và bổ sung kỹ thuật phù hợp.
- **Tạo test chỉ để chạy dòng:** coverage tăng nhưng hành vi không được xác minh. Hãy gắn test với yêu cầu và rủi ro.
- **Bỏ qua mã không thể đạt tới:** có thể tồn tại lỗi logic hoặc mã chết. Hãy phân tích reachability và quyết định có căn cứ.
- **Loại nhánh khó kiểm thử:** mẫu số đẹp hơn nhưng khoảng trống vẫn còn. Hãy ghi lý do và phê duyệt ngoại lệ.
- **So sánh báo cáo khác phạm vi:** phần trăm thay đổi do file filter hoặc build khác. Hãy kiểm tra cấu hình và baseline.
- **Không kiểm tra test có thực sự chạy:** test bị skip hoặc job lỗi nhưng báo cáo vẫn được dùng. Hãy đối chiếu log thực thi.
- **Không kiểm tra dữ liệu và assertion:** nhánh đã chạy nhưng kết quả nghiệp vụ sai vẫn có thể được tính là covered. Hãy xác minh cả trạng thái và tác động.
- **Bỏ qua điều kiện short-circuit:** một biểu thức được quyết định trước khi mọi điều kiện được đánh giá. Hãy hiểu cách công cụ đo và thiết kế dữ liệu phù hợp.
- **Không lưu truy vết:** nhóm không biết test nào bao phủ nhánh hoặc vì sao nhánh bị loại. Hãy ghi ID và căn cứ.

## 14. Checklist trước khi bàn giao

Trước khi kết luận từ báo cáo coverage, hãy kiểm tra:

- Build/commit, tập test và môi trường đo được ghi lại.
- Phạm vi file, module và các exclusions được xác nhận.
- Định nghĩa và mẫu số của từng metric được hiểu đúng.
- Báo cáo có dữ liệu đầy đủ từ các job/tiến trình cần thiết.
- Các khoảng trống được xác định tới dòng, hàm, nhánh hoặc điều kiện.
- Mỗi khoảng trống được đối chiếu với mã, yêu cầu và quy tắc.
- Nguyên nhân được phân loại: thiếu test, sai dữ liệu, cấu hình, test bị chặn, mã chết hoặc thiếu dữ liệu báo cáo.
- Test bổ sung có tiền điều kiện, dữ liệu kích hoạt và expected result rõ.
- Assertion kiểm tra cả phản hồi và tác động dữ liệu quan trọng.
- Mục tiêu branch, condition hoặc MC/DC được phân biệt.
- Vòng lặp, ngoại lệ và điều kiện biên được xem xét khi phù hợp.
- Rủi ro được dùng để ưu tiên khoảng trống.
- Các phần tử không thể đạt hoặc được loại trừ có căn cứ và phê duyệt.
- Coverage được chạy lại trên cùng phạm vi sau khi bổ sung test.
- Test result, coverage result và defect được liên kết.
- Giới hạn còn lại được báo cáo rõ, không suy diễn từ một tỷ lệ tổng.

## 15. Nguyên tắc thực hành

Hãy bắt đầu bằng việc xác nhận báo cáo đo đúng build, đúng tập test và đúng loại coverage. Tìm khoảng trống ở cấp module, hàm, nhánh và điều kiện; đọc mã để hiểu guard cùng tác động; sau đó đối chiếu với yêu cầu và quy tắc nghiệp vụ. Thiết kế test để kích hoạt nhánh cần kiểm tra, đồng thời xác minh expected result, trạng thái dữ liệu và bất biến.

Statement coverage cho biết câu lệnh đã chạy; branch coverage cho biết các hướng quyết định đã được thực thi; condition và MC/DC đi sâu hơn vào ảnh hưởng của từng điều kiện; path và loop coverage xem xét chuỗi hành vi và số lần lặp. Chọn metric theo rủi ro và mục tiêu của hệ thống. Khi mỗi khoảng trống được truy vết tới test case và bằng chứng, báo cáo coverage trở thành công cụ cải thiện thiết kế kiểm thử thay vì chỉ là một con số trong pipeline.
