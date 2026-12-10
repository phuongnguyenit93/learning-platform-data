# Bao phủ quy tắc và giới hạn khi chỉ chọn luồng thường gặp

## Mục tiêu

Một chức năng thường có nhiều điều kiện đầu vào và mỗi tổ hợp điều kiện có thể dẫn đến một kết quả khác nhau. Nếu chỉ kiểm thử luồng thường gặp, chẳng hạn người dùng đủ quyền, dữ liệu hợp lệ và mọi dependency hoạt động bình thường, nhóm có thể xác nhận được một hành trình thành công nhưng bỏ sót các quy tắc từ chối, ngoại lệ và tương tác giữa điều kiện.

Bảng quyết định (Decision Table Testing) giúp liệt kê điều kiện, tổ hợp điều kiện và hành động tương ứng một cách có hệ thống. Nhờ đó, nhóm có thể nhìn thấy quy tắc nào đã được kiểm tra, quy tắc nào chưa có test case và những tổ hợp nào cần được xác nhận là không thể xảy ra. Kỹ thuật này đặc biệt hữu ích với nghiệp vụ có nhiều điều kiện `AND`, `OR`, thứ tự ưu tiên hoặc kết quả khác nhau theo từng nguyên nhân.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bảng quyết định hỗ trợ chuyển quy tắc nghiệp vụ thành test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Bài học tập trung vào cách xây dựng bảng bao phủ các quy tắc, đánh giá khoảng trống khi chỉ chọn luồng phổ biến, giảm bảng một cách có căn cứ và hiểu giới hạn của kỹ thuật.

## 1. Vì sao chỉ chọn luồng thường gặp là chưa đủ?

Luồng thường gặp (happy path hoặc typical flow) thường mô tả trường hợp mọi điều kiện đều thuận lợi: người dùng có quyền, dữ liệu hợp lệ, tài nguyên còn đủ, dịch vụ phụ trợ phản hồi và thao tác được chấp nhận. Đây là luồng cần kiểm thử, nhưng nó chỉ chứng minh một phần hành vi.

Một chức năng có thể còn phải xử lý:

- Một điều kiện không đạt, ví dụ khách hàng không thuộc nhóm được hưởng ưu đãi.
- Nhiều điều kiện cùng không đạt, ví dụ mã hết hạn và đơn hàng chưa đạt ngưỡng.
- Dữ liệu hoặc trạng thái thay đổi giữa lúc kiểm tra và lúc xác nhận.
- Quy tắc ưu tiên khi nhiều nguyên nhân từ chối cùng xuất hiện.
- Ngoại lệ, giá trị biên hoặc trạng thái không phổ biến nhưng có hậu quả lớn.
- Tổ hợp đầu vào không hợp lệ hoặc không thể xảy ra theo mô hình nghiệp vụ.

Nếu chỉ kiểm thử luồng thành công, lỗi như bỏ qua kiểm tra quyền, tính sai ngưỡng, áp dụng sai ưu đãi hoặc thay đổi dữ liệu khi từ chối có thể không bị phát hiện.

### 1.1. Ví dụ về khoảng trống của luồng phổ biến

Giả sử một mã giảm giá chỉ được áp dụng khi khách hàng là thành viên, giá trị hàng đạt ngưỡng và mã còn hiệu lực. Một test case với cả ba điều kiện đều đúng chứng minh nhánh chấp nhận hoạt động. Nó chưa chứng minh hệ thống từ chối đúng khi từng điều kiện sai, hoặc xử lý ra sao khi hai hay ba điều kiện cùng sai.

| Điều kiện thành viên | Đạt ngưỡng | Mã còn hạn | Hành vi kỳ vọng |
|---|---|---|---|
| Có | Có | Có | Chấp nhận mã |
| Có | Có | Không | Từ chối vì mã hết hạn |
| Có | Không | Có | Từ chối vì chưa đạt ngưỡng |
| Không | Có | Có | Từ chối vì khách hàng không đủ điều kiện |

Bốn dòng trên đã thể hiện luồng thành công và ba trường hợp chỉ có một điều kiện sai. Nhưng còn các tổ hợp có hai hoặc ba điều kiện sai. Nếu thông báo, thứ tự ưu tiên hoặc tác động dữ liệu phụ thuộc vào những tổ hợp đó, nhóm cần xem xét chúng trước khi kết luận độ bao phủ đã đủ.

### 1.2. Luồng phổ biến và độ bao phủ quy tắc là hai khái niệm khác nhau

Một test case có thể đi qua nhiều bước và tạo ra nhiều bằng chứng nhưng vẫn chỉ kiểm tra một quy tắc quyết định. Ngược lại, một bảng quyết định nhỏ có thể cho thấy nhiều quy tắc chưa được đại diện dù bộ test hiện tại có nhiều kịch bản giao diện.

Vì vậy, khi đánh giá bộ test, hãy hỏi:

- Mỗi quy tắc trong bảng đã có ít nhất một test case chưa?
- Mỗi điều kiện đã được kiểm tra ở cả các giá trị quan trọng chưa?
- Các kết quả và tác động nghiệp vụ khác nhau đã được xác minh chưa?
- Các tổ hợp nhiều điều kiện sai hoặc tương tác rủi ro cao đã được xem xét chưa?
- Những tổ hợp chưa kiểm thử có lý do rõ ràng và rủi ro còn lại được chấp nhận không?

## 2. Cấu trúc của bảng quyết định

Bảng quyết định biểu diễn mối quan hệ giữa điều kiện và hành động. Mỗi cột quy tắc mô tả một tổ hợp giá trị điều kiện; phần hành động cho biết hệ thống phải làm gì khi tổ hợp đó xảy ra.

Các thành phần chính:

- **Điều kiện (condition):** câu hỏi hoặc yếu tố làm thay đổi quyết định, thường có giá trị Có/Không, Đúng/Sai hoặc một tập giá trị.
- **Hành động (action):** kết quả hoặc tác động mà hệ thống phải thực hiện.
- **Quy tắc (rule):** một cột mô tả tổ hợp điều kiện và hành động tương ứng.
- **Giá trị không quan tâm (don't care):** ký hiệu cho biết điều kiện đó có thể nhận bất kỳ giá trị nào mà không làm thay đổi hành động của quy tắc đã rút gọn.
- **Mã quy tắc:** định danh dùng để truy vết đến test case và yêu cầu nguồn.

### 2.1. Bảng điều kiện và bảng hành động

Một mẫu đơn giản:

| Thành phần | R1 | R2 | R3 |
|---|---|---|---|
| Điều kiện A | Có | Có | Không |
| Điều kiện B | Có | Không | Không |
| Hành động 1 | Có | Không | Không |
| Hành động 2 | Không | Có | Có |

Trong bảng này, R1, R2 và R3 là ba quy tắc khác nhau. Khi chuyển thành test case, mỗi quy tắc cần có dữ liệu cụ thể, tiền điều kiện, hành động kích hoạt và expected result.

### 2.2. Dùng Có/Không, Đúng/Sai và giá trị khác

Với điều kiện nhị phân, dùng `Y/N` hoặc `Có/Không` để tránh diễn giải mơ hồ. Với điều kiện có nhiều giá trị, liệt kê rõ các giá trị có ý nghĩa, ví dụ trạng thái tài khoản `ACTIVE`, `LOCKED`, `PENDING`.

Không ép một điều kiện nhiều trạng thái thành Có/Không nếu việc gộp làm mất khác biệt về hành vi. Nếu `LOCKED` và `DELETED` có phản hồi hoặc tác động khác nhau, chúng nên là các giá trị điều kiện riêng hoặc các điều kiện tách biệt.

### 2.3. Ý nghĩa của dấu “không quan tâm”

Ký hiệu `-` có nghĩa là giá trị điều kiện không ảnh hưởng đến hành động của quy tắc đang biểu diễn. Nó không có nghĩa là nhóm đã kiểm thử mọi giá trị của điều kiện đó.

Ví dụ, nếu mọi yêu cầu từ tài khoản bị khóa đều bị từ chối theo cùng một kết quả, bất kể mã giảm giá còn hạn hay không, có thể viết một quy tắc với `Tài khoản hoạt động = Không` và các điều kiện khác là `-`. Quy tắc rút gọn này đại diện cho nhiều tổ hợp cụ thể, nhưng không tự chứng minh các tổ hợp đó đã được thực thi riêng.

Chỉ dùng `-` khi hành động và kết quả quan sát được thực sự không đổi. Nếu hệ thống phải hiển thị các lý do từ chối khác nhau, ghi log khác nhau hoặc có tác động khác nhau tùy điều kiện, không thể bỏ qua điều kiện đó.

## 3. Xây dựng bảng từ quy tắc nghiệp vụ

### Bước 1: Xác định quyết định cần kiểm tra

Viết rõ quyết định mà hệ thống phải đưa ra, chẳng hạn chấp nhận mã ưu đãi, cho phép đăng nhập, phê duyệt yêu cầu hoặc tính mức phí. Không bắt đầu bằng danh sách màn hình hoặc thao tác giao diện.

### Bước 2: Thu thập điều kiện ảnh hưởng đến quyết định

Đọc đặc tả, acceptance criteria, quy tắc nghiệp vụ và hợp đồng liên quan. Liệt kê các điều kiện có thể làm thay đổi hành động hoặc kết quả.

Ví dụ với mã ưu đãi:

- Khách hàng có thuộc nhóm được phép không?
- Giá trị hàng đủ điều kiện có đạt ngưỡng không?
- Mã còn hiệu lực tại thời điểm áp dụng không?

Mỗi điều kiện phải có định nghĩa có thể đánh giá. “Khách hàng phù hợp” cần được chuyển thành vai trò, hạng thành viên hoặc tiêu chí cụ thể đã được xác nhận.

### Bước 3: Xác định các giá trị điều kiện

Với mỗi điều kiện, xác định các giá trị có thể xảy ra và cách phân loại chúng. Điều kiện nhị phân có hai giá trị. Điều kiện nhiều trạng thái có thể cần nhiều giá trị hoặc cần tách thành các điều kiện độc lập.

### Bước 4: Liệt kê các tổ hợp và kết quả

Tạo các cột quy tắc cho các tổ hợp có thể xảy ra. Với `n` điều kiện nhị phân độc lập, có tối đa `2^n` tổ hợp. Không được bỏ qua tổ hợp chỉ vì nó ít gặp; trước hết phải xác định nó không thể xảy ra, không có kết quả khác biệt hoặc có rủi ro thấp và được loại theo một quyết định có căn cứ.

### Bước 5: Xác định hành động và thứ tự ưu tiên

Với mỗi tổ hợp, ghi hành động, trạng thái, thông báo hoặc tác động cần thiết. Nếu nhiều điều kiện cùng sai và hệ thống chỉ hiển thị một lý do, phải có quy tắc ưu tiên được phê duyệt. Không tự suy đoán điều kiện nào được xét trước.

### Bước 6: Rà soát tính đầy đủ và nhất quán

Kiểm tra mọi tổ hợp, phát hiện cột trùng, cột thiếu, hành động mâu thuẫn và điều kiện không có ý nghĩa. Hỏi chủ sở hữu nghiệp vụ xác nhận những trường hợp chưa rõ hoặc không thể xảy ra.

### Bước 7: Chuyển quy tắc thành test case

Mỗi quy tắc được chọn cần có test case liên kết đến mã quy tắc, điều kiện, dữ liệu, hành động và expected result. Test case có thể dùng một hay nhiều assertion nếu chúng cùng xác minh một quyết định nghiệp vụ.

## 4. Ví dụ đầy đủ: quyết định áp dụng mã giảm giá

Giả sử quy tắc nghiệp vụ đã được phê duyệt như sau:

1. Chỉ khách hàng thuộc nhóm thành viên được phép mới được dùng mã.
2. Giá trị hàng đủ điều kiện phải đạt tối thiểu 300.000 đồng.
3. Mã phải còn hiệu lực tại thời điểm áp dụng.
4. Nếu cả ba điều kiện đều đạt, mã được chấp nhận và giảm 10% giá trị hàng đủ điều kiện.
5. Nếu nhiều điều kiện cùng không đạt, hệ thống hiển thị một lý do theo thứ tự ưu tiên: tư cách thành viên, ngưỡng giá trị, rồi hiệu lực mã.
6. Khi mã bị từ chối, phí giao hàng, giá trị hàng và trạng thái ưu đãi hiện tại của đơn không thay đổi.

Đây là ví dụ giả định để minh họa phương pháp. Trong dự án thực tế, ngưỡng, tỷ lệ giảm, điều kiện thành viên và thứ tự ưu tiên phải lấy từ nguồn đã được phê duyệt.

### 4.1. Xác định điều kiện

| Mã | Điều kiện | Có (Y) | Không (N) |
|---|---|---|---|
| C1 | Khách hàng đủ điều kiện thành viên? | Thuộc nhóm được phép | Không thuộc nhóm được phép |
| C2 | Giá trị hàng đạt ngưỡng? | Từ 300.000 đồng trở lên | Dưới 300.000 đồng |
| C3 | Mã còn hiệu lực? | Còn hiệu lực tại thời điểm áp dụng | Đã hết hiệu lực hoặc chưa có hiệu lực |

Với ba điều kiện nhị phân, bảng đầy đủ có `2^3 = 8` tổ hợp.

### 4.2. Bảng quyết định đầy đủ

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| C1: Đủ điều kiện thành viên? | Y | Y | Y | Y | N | N | N | N |
| C2: Đạt ngưỡng? | Y | Y | N | N | Y | Y | N | N |
| C3: Mã còn hiệu lực? | Y | N | Y | N | Y | N | Y | N |
| **A1: Chấp nhận mã, giảm 10%** | Y | N | N | N | N | N | N | N |
| **A2: Từ chối vì tư cách thành viên** | N | N | N | N | Y | Y | Y | Y |
| **A3: Từ chối vì chưa đạt ngưỡng** | N | N | Y | Y | N | N | N | N |
| **A4: Từ chối vì mã không có hiệu lực** | N | Y | N | N | N | N | N | N |

Mỗi cột thể hiện một quy tắc có kết quả xác định. Thứ tự ưu tiên đã nêu giải thích vì sao R4 (khách hàng đủ điều kiện, chưa đạt ngưỡng và mã không hiệu lực) được từ chối vì ngưỡng; R6, R7 và R8 được từ chối vì tư cách thành viên.

### 4.3. Liên kết quy tắc với test case

| Test case | Quy tắc | Dữ liệu đại diện | Expected result |
|---|---|---|---|
| TC-PROMO-01 | R1 | Thành viên; hàng 350.000 đồng; mã còn hạn | Chấp nhận mã; giảm 35.000 đồng theo công thức 10% |
| TC-PROMO-02 | R2 | Thành viên; hàng 350.000 đồng; mã hết hạn | Từ chối vì mã không có hiệu lực; dữ liệu đơn giữ nguyên |
| TC-PROMO-03 | R3 | Thành viên; hàng 250.000 đồng; mã còn hạn | Từ chối vì chưa đạt ngưỡng; dữ liệu đơn giữ nguyên |
| TC-PROMO-04 | R4 | Thành viên; hàng 250.000 đồng; mã hết hạn | Từ chối vì chưa đạt ngưỡng theo thứ tự ưu tiên; dữ liệu đơn giữ nguyên |
| TC-PROMO-05 | R5 | Không phải thành viên; hàng 350.000 đồng; mã còn hạn | Từ chối vì tư cách thành viên; dữ liệu đơn giữ nguyên |
| TC-PROMO-06 | R6 | Không phải thành viên; hàng 350.000 đồng; mã hết hạn | Từ chối vì tư cách thành viên theo thứ tự ưu tiên |
| TC-PROMO-07 | R7 | Không phải thành viên; hàng 250.000 đồng; mã còn hạn | Từ chối vì tư cách thành viên theo thứ tự ưu tiên |
| TC-PROMO-08 | R8 | Không phải thành viên; hàng 250.000 đồng; mã hết hạn | Từ chối vì tư cách thành viên theo thứ tự ưu tiên |

Trong ví dụ này, mỗi test case kiểm tra một cột của bảng đầy đủ. Có thể dùng một fixture hoặc dữ liệu chuẩn để tạo tài khoản và đơn hàng, nhưng cần bảo đảm trạng thái ban đầu đúng với điều kiện của từng quy tắc.

### 4.4. Một test case chi tiết

**TC-PROMO-04 — Ưu tiên từ chối do chưa đạt ngưỡng khi mã cũng hết hạn**

- **Liên kết:** Quy tắc R4; điều khoản về ngưỡng và thứ tự ưu tiên.
- **Tiền điều kiện:** Khách hàng thuộc nhóm thành viên; đơn chưa áp dụng mã; giá trị hàng đủ điều kiện là 250.000 đồng; mã đã hết hiệu lực; phí giao hàng hiện tại là 25.000 đồng.
- **Hành động:** Khách hàng áp dụng mã giảm giá.
- **Kết quả kỳ vọng:** Mã bị từ chối; lý do hiển thị là chưa đạt ngưỡng theo thứ tự ưu tiên đã xác nhận.
- **Assertion bổ sung:** Trạng thái mã áp dụng không thay đổi; giá trị hàng vẫn là 250.000 đồng; phí giao hàng vẫn là 25.000 đồng; không tạo giao dịch giảm giá.
- **Bằng chứng:** Mã phản hồi, nội dung lý do từ chối, trạng thái đơn trước/sau và bản ghi giao dịch liên quan nếu có.

Test case này kiểm tra một tổ hợp nhiều điều kiện sai. Nếu nhóm chỉ có TC-PROMO-01, lỗi ưu tiên giữa ngưỡng và hiệu lực mã sẽ không được phát hiện.

## 5. Đánh giá độ bao phủ của bảng quyết định

Không nên dùng một con số bao phủ duy nhất để khẳng định chất lượng bộ test. Cần phân biệt các mức bao phủ vì mỗi mức trả lời một câu hỏi khác nhau.

### 5.1. Bao phủ quy tắc (rule coverage)

Rule coverage đo tỷ lệ các quy tắc được thực thi ít nhất một lần.

\[
\text{Rule coverage} = \frac{\text{Số quy tắc đã kiểm thử}}{\text{Tổng số quy tắc khả thi}} \times 100\%
\]

Trong bảng 8 quy tắc, nếu chỉ chạy R1 thì rule coverage là `1/8 = 12,5%`. Nếu chạy R1, R2, R3 và R5 thì rule coverage là `4/8 = 50%`. Bộ test thứ hai đã kiểm tra một luồng thành công và từng nguyên nhân từ chối riêng lẻ, nhưng vẫn chưa kiểm tra các tổ hợp nhiều điều kiện sai R4, R6, R7 và R8.

### 5.2. Bao phủ điều kiện (condition coverage)

Condition coverage kiểm tra mỗi điều kiện đã nhận đủ các giá trị cần thiết hay chưa. Với điều kiện nhị phân, thường cần ít nhất một lần Y và một lần N cho mỗi điều kiện.

Bộ test R1, R2, R3 và R5 đã cho thấy:

- C1 nhận cả Y và N.
- C2 nhận cả Y và N.
- C3 nhận cả Y và N.

Như vậy, bộ test có condition coverage 100% theo định nghĩa đơn giản này, nhưng rule coverage mới 50%. Điều đó chứng minh kiểm tra từng giá trị điều kiện không đồng nghĩa đã kiểm tra mọi tổ hợp. Khi quy tắc có tương tác hoặc thứ tự ưu tiên, cần xem xét rule coverage và các tổ hợp rủi ro.

### 5.3. Bao phủ hành động và kết quả

Action coverage xem xét các hành động được thực thi, chẳng hạn chấp nhận, từ chối và giữ nguyên dữ liệu. Outcome coverage xem xét các kết quả nghiệp vụ khác nhau, chẳng hạn từ chối do thiếu quyền, do không đạt ngưỡng hoặc do hết hạn.

Một số quy tắc có thể dẫn đến cùng một hành động tổng quát nhưng khác kết quả chi tiết. Ví dụ, R2 và R3 đều từ chối mã nhưng lý do khác nhau. Nếu lý do là một phần của yêu cầu, chỉ kiểm tra hành động “từ chối” là chưa đủ.

### 5.4. Không đồng nhất bao phủ bảng với bao phủ mã nguồn

Rule coverage là thước đo dựa trên các quy tắc nghiệp vụ trong bảng. Nó không tự động tương đương với statement, branch, condition hoặc path coverage của mã nguồn. Một rule có thể gọi nhiều nhánh kỹ thuật; nhiều rule có thể dùng chung một nhánh. Cần dùng thêm các bằng chứng kiểm thử phù hợp với mục tiêu kỹ thuật khi cần.

## 6. Giới hạn khi chỉ chọn các quy tắc thường gặp

### 6.1. Bỏ sót tổ hợp nhiều điều kiện sai

Một nhóm test có thể kiểm tra thành công và mỗi nguyên nhân từ chối riêng lẻ nhưng vẫn bỏ sót trường hợp hai hoặc nhiều điều kiện cùng sai. Các tổ hợp đó có thể làm lộ lỗi thứ tự ưu tiên, thông báo, ghi nhận kiểm toán hoặc trạng thái dữ liệu.

### 6.2. Không phát hiện lỗi tương tác giữa điều kiện

Một điều kiện có thể đúng riêng lẻ nhưng kết hợp với điều kiện khác lại dẫn đến nhánh sai. Ví dụ, mã ưu đãi còn hạn nhưng chỉ được áp dụng cho một nhóm khách hàng ở một khu vực. Nếu chỉ kiểm thử thành viên ở khu vực hỗ trợ và khách vãng lai ở khu vực khác, nhóm có thể không phát hiện lỗi khi hai yếu tố được kết hợp ngược lại.

### 6.3. Bỏ qua thứ tự ưu tiên

Khi nhiều điều kiện không đạt, hệ thống có thể phải chọn một lý do, một mã lỗi hoặc một bước xử lý. Nếu test chỉ kiểm tra từng điều kiện riêng, lỗi ưu tiên sẽ không xuất hiện. Thứ tự ưu tiên phải được mô tả trong quy tắc và được kiểm tra bằng các tổ hợp có nhiều điều kiện sai.

### 6.4. Bỏ qua trạng thái và thời điểm

Bảng quyết định thường mô tả một thời điểm hoặc trạng thái nhất định. Nếu điều kiện thay đổi trong khi giao dịch đang xử lý, chẳng hạn tồn kho giảm sau bước kiểm tra, một bảng tĩnh có thể không phát hiện lỗi tranh chấp. Cần kết hợp kiểm thử chuyển trạng thái, đồng thời hoặc thời gian khi nghiệp vụ phụ thuộc các yếu tố này.

### 6.5. Bỏ qua dữ liệu biên và miền đầu vào

Một điều kiện như “đạt ngưỡng” có thể được biểu diễn thành Y/N, nhưng bảng không tự xác định giá trị 299.999, 300.000 hay 300.001 đồng được phân loại đúng. Cần kết hợp phân lớp tương đương và kiểm thử giá trị biên để xác minh cách tính và toán tử so sánh.

### 6.6. Bỏ qua lỗi dependency và yêu cầu phi chức năng

Bảng quyết định nghiệp vụ không tự bao phủ timeout, mất kết nối, giới hạn tải, bảo mật kênh truyền, khả năng phục hồi hoặc hiệu năng. Nếu các điều kiện này ảnh hưởng đến quyết định, cần mô hình hóa chúng trong bảng phù hợp hoặc thiết kế kiểm thử chuyên biệt.

### 6.7. Tập quy tắc ban đầu có thể chưa đầy đủ

Bảng chỉ bao phủ những điều kiện mà nhóm đã nhận diện. Nếu yêu cầu bỏ sót một điều kiện, ví dụ giới hạn số lần sử dụng mã hoặc trạng thái đơn đã thanh toán, một bảng được kiểm thử 100% vẫn có thể không phản ánh đầy đủ nghiệp vụ. Cần rà soát nguồn yêu cầu và trao đổi với chủ sở hữu nghiệp vụ.

## 7. Giảm kích thước bảng mà không làm mất quy tắc quan trọng

Với `n` điều kiện nhị phân, số tổ hợp lý thuyết tăng theo `2^n`. Sáu điều kiện tạo 64 tổ hợp; mười điều kiện tạo 1.024 tổ hợp. Không phải lúc nào cũng cần viết một cột test riêng cho từng tổ hợp, nhưng mọi quyết định rút gọn phải có căn cứ.

### 7.1. Gộp các quy tắc có cùng hành động

Nếu nhiều tổ hợp dẫn đến cùng hành động và không có khác biệt về thông báo, trạng thái, tác động phụ hoặc bằng chứng cần kiểm tra, có thể gộp chúng bằng dấu `-`.

Ví dụ, nếu bất kỳ khách hàng không đủ điều kiện nào đều bị từ chối với cùng một phản hồi và không có lý do riêng, có thể gộp các tổ hợp còn lại thành một quy tắc: C1 = N, C2 = -, C3 = -.

Tuy nhiên, quy tắc gộp không chứng minh từng tổ hợp đã được chạy. Nếu cần kiểm tra điều kiện hoặc tương tác, vẫn phải chọn test case bổ sung cho các giá trị đó.

### 7.2. Loại trừ tổ hợp không thể xảy ra

Một số tổ hợp không thể xảy ra theo mô hình dữ liệu hoặc quy trình, ví dụ trạng thái `PAID` và `UNPAID` cùng lúc nếu trường trạng thái là enum đơn trị. Ghi rõ lý do loại trừ và căn cứ từ mô hình hoặc quy tắc.

Không loại một tổ hợp chỉ vì nó ít gặp hoặc khó tạo dữ liệu. Nếu có thể xảy ra trong thực tế hoặc do lỗi tích hợp, cần xem xét nó như một trường hợp kiểm thử.

### 7.3. Dùng bảng phân rã hoặc bảng con

Với nghiệp vụ lớn, tách bảng theo quyết định hoặc nhóm điều kiện, ví dụ:

- Bảng xác thực tư cách người dùng.
- Bảng xác định điều kiện đơn hàng.
- Bảng tính ưu đãi.
- Bảng xác định tác động thanh toán.

Giữa các bảng, ghi rõ đầu ra của bảng trước trở thành điều kiện đầu vào của bảng sau. Kiểm tra tích hợp để bảo đảm kết quả ghép đúng.

### 7.4. Dùng pairwise có kiểm soát

Pairwise testing chọn tập test sao cho mọi cặp giá trị giữa các tham số đều xuất hiện ít nhất một lần. Nó có thể giảm số tổ hợp khi nhiều tham số tương tác độc lập ở mức cặp.

Pairwise không đảm bảo bao phủ mọi tổ hợp ba hoặc nhiều điều kiện, không bảo đảm bao phủ mọi rule trong bảng và không thay thế những tổ hợp được yêu cầu cụ thể. Nếu quy tắc ưu tiên phụ thuộc vào ba điều kiện cùng sai, cần test đúng tổ hợp đó ngay cả khi pairwise đã bao phủ mọi cặp.

### 7.5. Ưu tiên theo rủi ro

Khi nguồn lực có hạn, ưu tiên tổ hợp có khả năng và tác động lớn:

- Điều kiện liên quan đến quyền truy cập, tiền, dữ liệu hoặc giao dịch.
- Quy tắc có thứ tự ưu tiên hoặc nhiều nhánh.
- Tổ hợp có lịch sử lỗi hoặc vừa thay đổi.
- Trường hợp có khả năng tạo trạng thái không thể phục hồi.
- Các nhánh lỗi dependency hoặc retry có thể gây tác động lặp.

Việc ưu tiên phải đi kèm ghi nhận phần chưa kiểm thử và rủi ro còn lại. Không báo 100% bao phủ quy tắc nếu một số rule khả thi đã bị bỏ qua.

## 8. Những trường hợp cần kết hợp kỹ thuật khác

Decision Table Testing là một kỹ thuật thiết kế test case, không phải phương pháp thay thế mọi kỹ thuật khác.

| Đặc điểm của quy tắc | Kỹ thuật bổ sung phù hợp | Lý do |
|---|---|---|
| Có ngưỡng số hoặc khoảng giá trị | Phân lớp tương đương, giá trị biên | Xác định đại diện và kiểm tra điểm chuyển |
| Phụ thuộc trạng thái trước và sự kiện | State Transition Testing | Kiểm tra chuyển hợp lệ, không hợp lệ và trạng thái cuối |
| Nhiều tham số độc lập, số tổ hợp lớn | Pairwise hoặc tổ hợp có kiểm soát | Giảm số lượng tổ hợp có căn cứ |
| Có rủi ro cao hoặc hậu quả nghiêm trọng | Risk-based testing | Ưu tiên nhánh có tác động lớn |
| Có xử lý đồng thời hoặc bất đồng bộ | Concurrency, integration và eventual consistency testing | Kiểm tra tranh chấp, thứ tự và hội tụ |
| Có yêu cầu về tốc độ, tải hoặc phục hồi | Performance, resilience hoặc recovery testing | Kiểm tra thuộc tính phi chức năng |

Ví dụ, bảng quyết định có thể nói đơn hàng được xác nhận khi tồn kho đủ. Kiểm thử giá trị biên xác định số lượng đúng bằng tồn; kiểm thử đồng thời xác minh hai yêu cầu cùng tranh chấp đơn vị cuối cùng; kiểm thử trạng thái xác minh đơn chuyển từ `PENDING` sang `CONFIRMED` đúng quy tắc.

## 9. Chuyển bảng quyết định thành bộ test có truy vết

Mỗi test case nên liên kết hai chiều với quy tắc. Một mẫu thông tin hữu ích gồm:

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã duy nhất của test case |
| Decision Table ID | Mã bảng quyết định nguồn |
| Rule ID | Mã cột quy tắc được kiểm tra |
| Requirement / Rule source | Mã yêu cầu hoặc quy tắc đã phê duyệt |
| Conditions | Giá trị điều kiện cụ thể trong test |
| Preconditions | Trạng thái và dữ liệu ban đầu |
| Action | Hành động nghiệp vụ kích hoạt quyết định |
| Expected result | Hành động, trạng thái, thông báo và tác động mong đợi |
| Assertions | Các điều kiện kiểm tra cụ thể |
| Evidence | Phản hồi, dữ liệu, sự kiện hoặc log hợp lệ |
| Status | PASS, FAIL, BLOCKED hoặc trạng thái dự án quy định |

### 9.1. Từ cột quy tắc sang dữ liệu kiểm thử

Với mỗi cột, chuyển giá trị điều kiện thành dữ liệu cụ thể. Ví dụ, C2 = Y cần chọn giá trị nằm rõ trong lớp đạt ngưỡng khi mục tiêu là kiểm tra rule; sau đó bổ sung giá trị đúng tại ngưỡng trong bộ BVA riêng. C3 = N cần xác định mã hết hạn hay chưa đến thời điểm hiệu lực nếu hai tình huống có hành vi khác nhau.

Không để điều kiện trong bảng chỉ là “đúng” hoặc “sai” mà không biết cách tạo dữ liệu để đạt điều kiện đó.

### 9.2. Một rule có thể cần nhiều test case

Một cột quy tắc có thể cần nhiều dữ liệu đại diện nếu lớp đầu vào rộng, có giá trị biên, có biến thể kỹ thuật hoặc có rủi ro cao. Ví dụ, R1 chấp nhận mã ưu đãi có thể cần một test ở giá trị hàng nằm giữa miền hợp lệ và các test bổ sung ở ngưỡng, tiền tệ khác hoặc locale khác nếu được hỗ trợ.

Rule coverage 100% không có nghĩa mọi giá trị trong từng lớp đã được kiểm thử. Hãy báo cáo rõ rule coverage và các kỹ thuật bổ sung.

### 9.3. Không gộp test case chỉ để giảm số lượng

Có thể kiểm tra nhiều assertion trong một test case nếu chúng cùng xác minh một quyết định. Nhưng các rule có tiền điều kiện, hành động hoặc kết quả độc lập nên được tách để báo cáo chính xác. Nếu một test case chạy nhiều rule tuần tự, lỗi ở rule đầu có thể khiến rule sau không được thực thi.

## 10. Phân tích một bộ test chỉ chọn luồng phổ biến

Quay lại bảng mã ưu đãi có tám quy tắc. Giả sử bộ test hiện tại chỉ có:

- TC-PROMO-01: R1, tất cả điều kiện đạt.
- TC-PROMO-02: R2, chỉ mã hết hạn.
- TC-PROMO-03: R3, chỉ giá trị dưới ngưỡng.
- TC-PROMO-05: R5, chỉ khách hàng không đủ điều kiện.

Bộ test này đã kiểm tra mọi giá trị Y/N của từng điều kiện nhưng chỉ bao phủ 4/8 quy tắc, tương đương 50% rule coverage. Bốn tổ hợp còn lại có nhiều điều kiện sai cùng lúc và chưa được xác minh. Trong ví dụ, R4, R6, R7 và R8 đặc biệt quan trọng vì chúng kiểm tra thứ tự ưu tiên của lý do từ chối.

Một đánh giá có căn cứ cần ghi:

| Khoảng trống | Rủi ro | Hành động đề xuất |
|---|---|---|
| R4 chưa kiểm tra | Hệ thống có thể chọn sai lý do giữa ngưỡng và hiệu lực mã | Bổ sung test có cả hai điều kiện sai |
| R6–R8 chưa kiểm tra | Có thể sai thứ tự ưu tiên khi tư cách thành viên không đạt cùng điều kiện khác | Bổ sung ít nhất tổ hợp đại diện theo yêu cầu ưu tiên |
| Giá trị đúng tại ngưỡng chưa kiểm tra | Có thể dùng sai toán tử `>` thay vì `>=` | Bổ sung BVA tại 299.999, 300.000 và 300.001 đồng |
| Mã chưa đến ngày hiệu lực chưa kiểm tra | Có thể bị xử lý khác mã đã hết hạn | Xác nhận quy tắc và bổ sung lớp riêng nếu hành vi khác |

Nếu các rule R6–R8 đều được chứng minh có cùng kết quả quan sát và không có yêu cầu kiểm tra từng tổ hợp, có thể cân nhắc gộp bằng dấu `-`. Tuy nhiên, nếu mục tiêu là xác minh thứ tự ưu tiên, vẫn cần các tổ hợp phân biệt được thứ tự đó.

## 11. Lỗi thường gặp khi dùng bảng quyết định

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ tạo cột cho luồng thành công | Bỏ sót nhánh từ chối và ngoại lệ | Liệt kê tổ hợp điều kiện và hành động trước khi chọn test |
| Chỉ kiểm tra từng điều kiện sai riêng lẻ | Không phát hiện lỗi khi nhiều điều kiện cùng sai | Bổ sung tổ hợp rủi ro và quy tắc ưu tiên |
| Dùng `-` tùy tiện | Gộp nhầm các kết quả khác nhau | Chỉ dùng khi hành động và kết quả quan sát thực sự không đổi |
| Không ghi thứ tự ưu tiên | Expected result không xác định khi nhiều điều kiện sai | Xác nhận quy tắc ưu tiên với chủ sở hữu nghiệp vụ |
| Gộp trạng thái có hành vi khác nhau | Bỏ sót nhánh xử lý | Tách trạng thái hoặc điều kiện theo kết quả |
| Loại tổ hợp vì hiếm gặp | Bỏ qua lỗi có hậu quả lớn | Dựa vào khả năng xảy ra, tác động và bằng chứng không thể xảy ra |
| Nhầm condition coverage với rule coverage | Đánh giá quá cao độ bao phủ | Báo cáo từng loại bao phủ riêng |
| Dùng pairwise thay cho mọi rule bắt buộc | Bỏ sót tương tác nhiều điều kiện | Bổ sung test cho rule và tổ hợp đã xác định |
| Bỏ qua giá trị biên | Không kiểm tra cách phân loại điều kiện | Kết hợp EP và BVA |
| Không truy vết cột với test case | Khó biết quy tắc nào còn thiếu | Gắn Decision Table ID và Rule ID vào test case |

## 12. Checklist trước khi chốt bảng quyết định

- [ ] Quyết định nghiệp vụ và phạm vi kiểm thử được xác định rõ.
- [ ] Mọi điều kiện làm thay đổi kết quả đều được liệt kê.
- [ ] Giá trị của từng điều kiện được định nghĩa rõ và không nhập nhằng.
- [ ] Các tổ hợp khả thi đã được xem xét; tổ hợp bị loại có lý do.
- [ ] Mỗi rule có hành động và expected result cụ thể.
- [ ] Quy tắc ưu tiên khi nhiều điều kiện cùng sai đã được xác nhận.
- [ ] Dấu `-` chỉ được dùng khi điều kiện thực sự không ảnh hưởng kết quả.
- [ ] Luồng thành công, từ chối, ngoại lệ và tổ hợp rủi ro cao được xem xét.
- [ ] Rule coverage, condition coverage và outcome coverage được phân biệt.
- [ ] Giá trị biên, trạng thái, đồng thời và lỗi dependency được kiểm tra bằng kỹ thuật phù hợp.
- [ ] Mỗi test case truy vết đến bảng, rule và nguồn yêu cầu.
- [ ] Khoảng trống kiểm thử và rủi ro còn lại được ghi nhận.

Bảng quyết định giúp nhóm nhìn thấy quan hệ giữa điều kiện và hành động thay vì chỉ dựa vào những hành trình phổ biến. Một bộ test có chất lượng cần bao phủ các quy tắc khả thi và những tương tác có ý nghĩa, đồng thời nêu rõ giới hạn của các tổ hợp chưa kiểm thử. Khi kết hợp bảng với phân lớp tương đương, giá trị biên, kiểm thử trạng thái và ưu tiên theo rủi ro, nhóm có thể giải thích được vì sao phạm vi kiểm thử là phù hợp với yêu cầu và rủi ro của sản phẩm.
