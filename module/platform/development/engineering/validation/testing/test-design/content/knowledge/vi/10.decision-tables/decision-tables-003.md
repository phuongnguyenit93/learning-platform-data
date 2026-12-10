# Xây dựng bảng đầy đủ trước khi tối giản

## Mục tiêu học tập

Sau bài học, bạn có thể chuyển quy tắc nghiệp vụ có nhiều điều kiện thành bảng quyết định đầy đủ; liệt kê các tổ hợp điều kiện có thể xảy ra; xác định hành động hoặc kết quả cho từng quy tắc; phát hiện tổ hợp không hợp lệ, khoảng trống và mâu thuẫn; rồi tối giản bảng mà vẫn bảo toàn hành vi đã xác nhận. Bạn cũng có thể chuyển từng quy tắc thành test case có dữ liệu, kết quả mong đợi và liên kết truy vết.

## 1. Bảng quyết định là gì?

**Bảng quyết định (Decision Table)** là kỹ thuật biểu diễn quy tắc nghiệp vụ bằng các điều kiện, các giá trị của điều kiện và hành động hoặc kết quả tương ứng. Mỗi cột quy tắc mô tả một tổ hợp điều kiện; phần hành động cho biết hệ thống cần làm gì khi tổ hợp đó xảy ra.

Kỹ thuật này phù hợp khi kết quả phụ thuộc vào nhiều điều kiện cùng lúc. Ví dụ, việc chấp nhận mã giảm giá có thể phụ thuộc vào trạng thái thành viên, hiệu lực của mã, giá trị đơn hàng và việc đơn hàng đã có ưu đãi khác hay chưa. Kiểm tra từng điều kiện riêng lẻ chưa đủ để chứng minh hệ thống xử lý đúng khi chúng kết hợp.

Một bảng quyết định giúp nhóm trả lời các câu hỏi:

- Những điều kiện nào ảnh hưởng đến quyết định?
- Mỗi điều kiện có những giá trị hoặc trạng thái nào?
- Những tổ hợp nào có thể xảy ra?
- Mỗi tổ hợp dẫn đến hành động hoặc kết quả nào?
- Có tổ hợp nào chưa được quy định, mâu thuẫn hoặc không thể xảy ra không?
- Những quy tắc nào có thể gộp sau khi đã xác định đầy đủ hành vi?

**Xây dựng bảng đầy đủ trước khi tối giản** là nguyên tắc quan trọng. Bảng đầy đủ giúp nhìn thấy toàn bộ tổ hợp trong phạm vi mô hình hóa. Sau khi mỗi tổ hợp đã được đánh giá và có hành động rõ ràng, nhóm mới xem xét gộp những quy tắc có cùng hành vi. Nếu tối giản quá sớm, điều kiện bị bỏ qua có thể che khuất một trường hợp chưa được xem xét hoặc một khác biệt nghiệp vụ.

## 2. Khi nào nên dùng bảng quyết định?

Dùng bảng quyết định khi:

- Kết quả phụ thuộc vào hai hoặc nhiều điều kiện.
- Các điều kiện có thể kết hợp theo nhiều cách.
- Quy tắc có nhiều nhánh chấp nhận, từ chối hoặc xử lý ngoại lệ.
- Có quy tắc ưu tiên khi nhiều điều kiện cùng đúng hoặc cùng sai.
- Nhóm cần chứng minh đã xem xét các tổ hợp liên quan.
- Các bên đang có cách hiểu khác nhau về hành vi trong từng tổ hợp.

Ví dụ thường gặp:

- Xét quyền truy cập theo vai trò, trạng thái tài khoản và loại tài nguyên.
- Tính phí hoặc ưu đãi theo khu vực, giá trị đơn hàng và phương thức giao hàng.
- Phê duyệt giao dịch theo hạn mức, loại khách hàng và mức độ rủi ro.
- Cho phép hoàn tiền theo trạng thái đơn hàng, thời hạn và phương thức thanh toán.
- Xử lý đăng nhập theo trạng thái tài khoản, mật khẩu và yếu tố xác thực bổ sung.

Bảng quyết định không phải lựa chọn tốt nhất cho mọi bài toán. Nếu hành vi chủ yếu phụ thuộc vào thứ tự sự kiện và trạng thái trước đó, kiểm thử chuyển trạng thái có thể phù hợp hơn. Nếu chỉ có một điều kiện dạng khoảng giá trị, phân lớp tương đương và phân tích giá trị biên có thể đơn giản hơn. Với quy tắc có nhiều điều kiện tương tác, bảng quyết định giúp làm rõ logic kết hợp.

## 3. Cấu trúc của bảng quyết định

Một bảng quyết định thường có bốn phần:

1. **Điều kiện (conditions):** các yếu tố ảnh hưởng tới quyết định.
2. **Giá trị điều kiện (condition entries):** giá trị hoặc trạng thái của từng điều kiện trong một quy tắc.
3. **Quy tắc (rules):** mỗi cột mô tả một tổ hợp giá trị điều kiện.
4. **Hành động (actions):** hành vi hoặc kết quả cần áp dụng cho quy tắc đó.

Ví dụ cấu trúc:

| Thành phần | R1 | R2 | R3 |
|---|---|---|---|
| Điều kiện 1 | Có | Có | Không |
| Điều kiện 2 | Có | Không | Có |
| Hành động A | Thực hiện | Không | Không |
| Hành động B | Không | Thực hiện | Thực hiện |

Tên điều kiện phải là câu hỏi có thể xác định được giá trị. “Tài khoản hợp lệ?” rõ hơn “Tài khoản”. Hành động cũng cần mô tả điều hệ thống thực hiện, chẳng hạn “Cho phép tạo giao dịch”, “Từ chối do tài khoản bị khóa” hoặc “Tính phí 25.000 đồng”.

### 3.1. Điều kiện

Điều kiện thường được viết dưới dạng câu hỏi hoặc thuộc tính có ảnh hưởng đến quyết định:

- Tài khoản có đang hoạt động không?
- Mã có còn hiệu lực không?
- Giá trị đơn hàng có đạt ngưỡng không?
- Người yêu cầu có đúng vai trò không?
- Giao dịch có vượt hạn mức không?

Chỉ đưa vào bảng những điều kiện có thể làm thay đổi hành động trong phạm vi đang phân tích. Nếu một thuộc tính không ảnh hưởng đến kết quả, không cần thêm nó chỉ để bảng trông đầy đủ hơn.

### 3.2. Giá trị điều kiện

Với điều kiện nhị phân, có thể dùng:

- **Y (Yes):** điều kiện đúng.
- **N (No):** điều kiện sai.

Với điều kiện có nhiều trạng thái, ghi trực tiếp các giá trị đã được xác nhận, ví dụ ACTIVE, LOCKED, CLOSED. Với điều kiện dạng số, có thể dùng các miền như “nhỏ hơn 500.000”, “từ 500.000 trở lên”, nếu ranh giới đã được xác định.

Ký hiệu **–** thường biểu thị “không quan trọng đối với quy tắc này” (don't care): hành động vẫn như nhau dù điều kiện đó có giá trị nào trong miền đã mô hình hóa. Ký hiệu này chỉ được dùng khi nhóm đã chứng minh điều kiện thực sự không làm thay đổi hành động của quy tắc. Nó không có nghĩa là chưa biết giá trị, không áp dụng dữ liệu hoặc chưa phân tích.

### 3.3. Quy tắc

Mỗi cột quy tắc là một tổ hợp giá trị điều kiện. Với \(n\) điều kiện nhị phân độc lập, số tổ hợp lý thuyết là:

\[
2^n
\]

Với các điều kiện có lần lượt \(v_1, v_2, \ldots, v_n\) giá trị, số tổ hợp lý thuyết là:

\[
\prod_{i=1}^{n} v_i
\]

Đây là số tổ hợp trước khi loại các trường hợp không thể xảy ra do ràng buộc nghiệp vụ. Ví dụ, một giao dịch không thể vừa ở trạng thái “chưa được tạo” vừa ở trạng thái “đã thanh toán” tại cùng thời điểm. Nhóm cần ghi rõ các tổ hợp không thể xảy ra và lý do; không âm thầm bỏ chúng khỏi bảng.

### 3.4. Hành động

Phần hành động mô tả những gì hệ thống phải làm hoặc kết quả cần có. Có thể dùng:

- **X:** hành động được thực hiện.
- Ô trống hoặc **–:** hành động không được thực hiện, nếu quy ước của bảng đã xác định rõ.
- Giá trị cụ thể: mức phí, trạng thái, mã kết quả hoặc loại thông báo.

Hãy phân biệt “không thực hiện hành động” với “chưa biết hành động”. Ô trống chỉ có nghĩa khi quy ước đã nói rõ. Nếu yêu cầu chưa xác định hành vi, hãy ghi là câu hỏi mở hoặc cần làm rõ; không để trống rồi coi như đã hoàn tất.

## 4. Quy trình xây dựng bảng đầy đủ

### Bước 1: Xác định một quyết định cần mô hình hóa

Chọn một hành vi hoặc quyết định nghiệp vụ có phạm vi rõ. Ví dụ: “Hệ thống có chấp nhận áp dụng mã giảm giá cho đơn hàng hiện tại không?”

Một bảng nên tập trung vào một quyết định hoặc một nhóm hành động liên quan. Nếu cố đưa toàn bộ quy trình thanh toán, giao hàng, hoàn tiền và quản lý tài khoản vào cùng một bảng, số điều kiện sẽ tăng nhanh và bảng khó rà soát.

### Bước 2: Trích xuất điều kiện từ yêu cầu

Đọc yêu cầu, quy tắc và ví dụ đã xác nhận để tìm các điều kiện có ảnh hưởng tới quyết định. Viết mỗi điều kiện sao cho người đọc có thể xác định giá trị một cách nhất quán.

Ví dụ:

- Tài khoản thành viên đang hoạt động?
- Mã giảm giá còn hiệu lực?
- Giá trị hàng hóa sau giảm có đạt ngưỡng tối thiểu?
- Đơn hàng đã có ưu đãi khác?

Tránh gộp hai câu hỏi độc lập vào một điều kiện như “Thành viên và mã đều hợp lệ?”. Nếu gộp, nhóm khó biết tổ hợp nào gây ra hành vi và có thể bỏ sót cách xử lý riêng cho từng điều kiện.

### Bước 3: Xác định miền giá trị của từng điều kiện

Với từng điều kiện, liệt kê các giá trị có thể có và phạm vi áp dụng.

Ví dụ:

| Điều kiện | Các giá trị trong mô hình |
|---|---|
| Tài khoản thành viên đang hoạt động? | Y / N |
| Mã giảm giá còn hiệu lực? | Y / N |
| Giá trị hàng hóa đạt ngưỡng? | Y / N |
| Đơn hàng đã có ưu đãi khác? | Y / N |

Nếu điều kiện không thực sự nhị phân, đừng ép nó thành Y/N. Ví dụ trạng thái tài khoản có thể gồm ACTIVE, LOCKED, PENDING và CLOSED; việc gộp các trạng thái thành Y/N chỉ phù hợp khi mọi trạng thái trong cùng nhóm có cùng hành vi cần kiểm tra.

### Bước 4: Liệt kê toàn bộ tổ hợp

Với bốn điều kiện nhị phân, có \(2^4 = 16\) tổ hợp lý thuyết. Với ba điều kiện nhị phân, có \(2^3 = 8\) tổ hợp.

Có thể liệt kê theo thứ tự nhị phân, bảng tính hoặc công cụ tạo tổ hợp. Điều quan trọng là không bỏ qua một tổ hợp chỉ vì nó có vẻ ít gặp hoặc khó chuẩn bị dữ liệu. Hãy đánh giá từng tổ hợp sau khi đã liệt kê.

### Bước 5: Đánh giá tính khả thi của từng tổ hợp

Với mỗi cột, xác định tổ hợp đó có thể xảy ra trong hệ thống hay không.

- Nếu có thể xảy ra, giữ lại để xác định hành động.
- Nếu không thể xảy ra, ghi rõ ràng buộc làm cho tổ hợp đó bất khả thi.
- Nếu chưa đủ thông tin, đánh dấu cần xác nhận.
- Nếu chỉ xảy ra sau một chuỗi sự kiện, ghi rõ tiền điều kiện hoặc trạng thái cần thiết.

Không đánh dấu một tổ hợp là “không thể xảy ra” chỉ vì nhóm chưa biết cách tạo dữ liệu. Khả năng chuẩn bị dữ liệu và khả năng xảy ra trong nghiệp vụ là hai vấn đề khác nhau.

### Bước 6: Điền hành động cho từng quy tắc

Dùng yêu cầu hoặc quyết định đã xác nhận để xác định hành động tương ứng với từng tổ hợp. Hãy xem xét:

- Hệ thống chấp nhận hay từ chối?
- Có nhiều hành động cùng được thực hiện không?
- Có hành động nào loại trừ hành động khác không?
- Nếu nhiều điều kiện không thỏa mãn, hệ thống trả một lý do ưu tiên hay tất cả lý do?
- Có thay đổi dữ liệu, tính phí, ghi log hoặc phát thông điệp không?
- Nếu không có hành động nào được mô tả, có quy tắc mặc định không?

Nếu không thể điền hành động vì yêu cầu còn mơ hồ, ghi câu hỏi làm rõ. Không tự chọn một hành động để lấp ô trống.

### Bước 7: Rà soát tính đầy đủ và nhất quán

Trước khi tối giản, kiểm tra:

- Mọi tổ hợp có thể xảy ra đều có hành động hoặc kết quả được xác nhận.
- Không có cột nào chứa các giá trị điều kiện mâu thuẫn.
- Không có hai quy tắc cùng áp dụng cho một tổ hợp nhưng cho hành động khác nhau, trừ khi có quy tắc ưu tiên được xác định.
- Không có tổ hợp hợp lệ nào bị bỏ quên.
- Các hành động không mâu thuẫn với quy tắc nguồn.
- Quy tắc mặc định hoặc trường hợp còn lại được thể hiện rõ.
- Các giả định và câu hỏi mở được tách khỏi phần đã xác nhận.

### Bước 8: Tối giản sau khi bảng đầy đủ đã được xác nhận

Chỉ bắt đầu gộp quy tắc khi từng tổ hợp đã được xem xét. Việc gộp cần giữ nguyên hành động và ý nghĩa nghiệp vụ. Phần tiếp theo sẽ hướng dẫn cách làm.

## 5. Ví dụ xuyên suốt: quyết định áp dụng mã giảm giá

Giả sử chủ sở hữu nghiệp vụ đã xác nhận quy tắc minh họa sau:

1. Chỉ thành viên đang hoạt động mới được áp dụng mã.
2. Mã phải còn hiệu lực.
3. Giá trị hàng hóa sau giảm ở cấp mặt hàng phải từ 500.000 đơn vị tiền tệ trở lên.
4. Mã không được kết hợp với ưu đãi khác.
5. Khi nhiều điều kiện không đạt, hệ thống chỉ hiển thị một lý do từ chối theo thứ tự ưu tiên: tài khoản không hoạt động trước, sau đó mã không hợp lệ/hết hạn, cuối cùng là đơn hàng chưa đạt ngưỡng hoặc đã có ưu đãi khác.
6. Nếu tất cả điều kiện đều đạt, hệ thống áp dụng mã và tính khoản giảm theo quy tắc của chương trình.

Đây là quy tắc giả định đã được xác nhận trong ví dụ học tập, không phải hành vi mặc định cho mọi hệ thống. Đặc biệt, thứ tự ưu tiên thông báo phải được chủ sở hữu nghiệp vụ xác nhận trong hệ thống thực tế.

Để tập trung vào việc xây dựng bảng, trước hết xét ba điều kiện:

- **C1:** Thành viên đang hoạt động?
- **C2:** Mã còn hiệu lực?
- **C3:** Giá trị hàng hóa đạt ngưỡng tối thiểu?

Trong phần minh họa này, bảng được giới hạn ở đơn hàng chưa có ưu đãi khác; đây là tiền điều kiện cố định, không phải biến điều kiện trong bảng ba chiều. Trường hợp đơn hàng đã có ưu đãi nằm ngoài phạm vi bảng này và cần được mô hình hóa bằng quy tắc hoặc bảng bổ sung nếu cần kiểm tra. Vì vậy, tám cột dưới đây bao phủ đầy đủ ba điều kiện được liệt kê trong phạm vi tiền điều kiện đã nêu.

### 5.1. Liệt kê toàn bộ tổ hợp trước khi điền hành động

Ba điều kiện nhị phân tạo ra tám tổ hợp:

| Quy tắc | C1: Thành viên hoạt động? | C2: Mã còn hiệu lực? | C3: Đạt ngưỡng? |
|---|---|---|---|
| R1 | Y | Y | Y |
| R2 | Y | Y | N |
| R3 | Y | N | Y |
| R4 | Y | N | N |
| R5 | N | Y | Y |
| R6 | N | Y | N |
| R7 | N | N | Y |
| R8 | N | N | N |

Ở bước này, chưa gộp cột nào. Mỗi tổ hợp được giữ riêng để nhóm có thể đánh giá hành vi, kể cả khi sau này một số cột có cùng kết quả.

### 5.2. Điền hành động cho từng tổ hợp

Theo thứ tự ưu tiên đã xác nhận trong ví dụ:

- Nếu C1 = N, từ chối vì tài khoản thành viên không hoạt động, bất kể C2 và C3.
- Nếu C1 = Y và C2 = N, từ chối vì mã không hợp lệ hoặc hết hạn, bất kể C3.
- Nếu C1 = Y, C2 = Y và C3 = N, từ chối vì đơn hàng chưa đạt ngưỡng.
- Chỉ khi C1 = Y, C2 = Y và C3 = Y thì áp dụng mã.

Bảng quyết định đầy đủ:

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| **C1. Thành viên đang hoạt động?** | Y | Y | Y | Y | N | N | N | N |
| **C2. Mã còn hiệu lực?** | Y | Y | N | N | Y | Y | N | N |
| **C3. Giá trị hàng hóa đạt ngưỡng?** | Y | N | Y | N | Y | N | Y | N |
| **A1. Áp dụng mã giảm giá** | X |  |  |  |  |  |  |  |
| **A2. Từ chối: tài khoản không hoạt động** |  |  |  |  | X | X | X | X |
| **A3. Từ chối: mã không hợp lệ/hết hạn** |  |  | X | X |  |  |  |  |
| **A4. Từ chối: chưa đạt ngưỡng** |  | X |  |  |  |  |  |  |
| **A5. Tính khoản giảm theo chương trình** | X |  |  |  |  |  |  |  |

Trong bảng này, ô trống ở phần hành động có nghĩa là hành động đó không được thực hiện theo quy ước của bảng. Nó không có nghĩa là chưa có quyết định. Nếu hệ thống phải hiển thị nhiều lý do cùng lúc, cấu trúc hành động sẽ khác và cần được xác nhận riêng.

Bảng cho thấy rõ:

- R1 là trường hợp duy nhất được áp dụng mã.
- R2 bị từ chối do giá trị hàng hóa chưa đạt ngưỡng.
- R3 và R4 bị từ chối do mã không còn hiệu lực; điều kiện ngưỡng không làm thay đổi lý do ưu tiên.
- R5 đến R8 đều bị từ chối do tài khoản không hoạt động; hai điều kiện còn lại không làm thay đổi kết quả trong quy tắc này.

### 5.3. Kiểm tra tính đầy đủ của bảng

Trước khi tối giản, hãy rà soát từng cột:

| Quy tắc | Câu hỏi rà soát | Kết quả theo ví dụ |
|---|---|---|
| R1 | Tất cả điều kiện đều đạt thì có hành động áp dụng mã không? | Có: áp dụng và tính khoản giảm. |
| R2 | Mã còn hiệu lực và tài khoản hợp lệ nhưng đơn hàng chưa đạt ngưỡng thì sao? | Từ chối do chưa đạt ngưỡng. |
| R3 | Mã hết hạn khi các điều kiện khác đạt thì sao? | Từ chối do mã không hợp lệ/hết hạn. |
| R4 | Cả mã và ngưỡng đều không đạt thì lý do nào được ưu tiên? | Từ chối do mã không hợp lệ/hết hạn theo thứ tự đã xác nhận. |
| R5–R8 | Tài khoản không hoạt động thì các điều kiện còn lại có thay đổi kết quả không? | Không: luôn từ chối do tài khoản không hoạt động. |

Nếu chủ sở hữu nghiệp vụ chưa xác nhận thứ tự ưu tiên giữa các lý do, R4 chưa thể có expected result chính thức. Khi đó, cần ghi câu hỏi mở thay vì tự chọn một lý do.

## 6. Tối giản bảng mà không làm mất quy tắc

Tối giản bảng quyết định là gộp các cột quy tắc có cùng hành động khi một hoặc nhiều điều kiện không ảnh hưởng đến kết quả. Mục đích là làm bảng dễ đọc và giảm lặp lại, đồng thời giữ nguyên hành vi đã được xác nhận.

Chỉ tối giản sau khi bảng đầy đủ đã được rà soát. Không dùng dấu “–” để che một điều kiện chưa được xem xét.

### 6.1. Tìm các quy tắc có cùng hành động

So sánh các cột:

- R3 và R4 có cùng hành động: từ chối do mã không hợp lệ/hết hạn. Hai cột chỉ khác C3.
- R5, R6, R7 và R8 có cùng hành động: từ chối do tài khoản không hoạt động. Các cột này khác nhau ở C2 và C3.

Vì kết quả không thay đổi theo những điều kiện khác biệt đó, các cột có thể được gộp theo quy tắc ưu tiên đã xác nhận.

### 6.2. Thay điều kiện không ảnh hưởng bằng dấu “–”

Bảng sau khi tối giản:

| Điều kiện / hành động | M1 | M2 | M3 | M4 |
|---|---|---|---|---|
| **C1. Thành viên đang hoạt động?** | Y | Y | Y | N |
| **C2. Mã còn hiệu lực?** | Y | Y | N | – |
| **C3. Giá trị hàng hóa đạt ngưỡng?** | Y | N | – | – |
| **A1. Áp dụng mã giảm giá** | X |  |  |  |
| **A2. Từ chối: tài khoản không hoạt động** |  |  |  | X |
| **A3. Từ chối: mã không hợp lệ/hết hạn** |  |  | X |  |
| **A4. Từ chối: chưa đạt ngưỡng** |  | X |  |  |
| **A5. Tính khoản giảm theo chương trình** | X |  |  |  |

Diễn giải:

- **M1:** Thành viên hoạt động, mã còn hiệu lực và đơn hàng đạt ngưỡng → áp dụng mã.
- **M2:** Thành viên hoạt động, mã còn hiệu lực nhưng đơn hàng chưa đạt ngưỡng → từ chối do chưa đạt ngưỡng.
- **M3:** Thành viên hoạt động nhưng mã không còn hiệu lực → từ chối do mã không hợp lệ/hết hạn, bất kể giá trị đơn hàng.
- **M4:** Thành viên không hoạt động → từ chối do tài khoản không hoạt động, bất kể mã và giá trị đơn hàng.

Mỗi dấu “–” trong bảng tối giản có lý do: điều kiện đó đã được thay đổi trong các cột đầy đủ mà hành động vẫn không đổi. Dấu này không được dùng cho một điều kiện chưa biết hoặc một tổ hợp chưa được đánh giá.

### 6.3. Điều kiện để gộp quy tắc

Chỉ gộp khi tất cả điều kiện sau được đáp ứng:

1. Các cột có cùng tập hành động và cùng kết quả nghiệp vụ.
2. Khác biệt giữa các cột chỉ nằm ở điều kiện không làm thay đổi hành động.
3. Không có tác động phụ khác nhau như ghi log, gửi thông báo, cập nhật dữ liệu hoặc phát sự kiện.
4. Không có khác biệt về mã lỗi, thông điệp, quyền, thời hạn hoặc bằng chứng cần lưu.
5. Các điều kiện được bỏ qua thực sự không quan trọng trong phạm vi quy tắc đang mô hình hóa.
6. Việc gộp không che khuất một yêu cầu hoặc rủi ro riêng cần kiểm tra.

Nếu hai quy tắc đều từ chối nhưng trả mã lỗi khác nhau, chúng không có cùng kết quả và không nên gộp thành một quy tắc duy nhất. Nếu hệ thống ghi nhận lý do từ chối cho mục đích kiểm toán, lý do khác nhau cũng có thể là hành vi cần giữ riêng.

### 6.4. Lưu lại liên kết giữa bảng đầy đủ và bảng tối giản

Không xóa mất dấu vết của các cột gốc. Hãy lưu mã quy tắc ban đầu và quy tắc tối giản tương ứng:

| Quy tắc đầy đủ | Quy tắc tối giản | Lý do gộp |
|---|---|---|
| R1 | M1 | Không gộp; chỉ có một tổ hợp được chấp nhận. |
| R2 | M2 | Không gộp; hành động khác các quy tắc còn lại. |
| R3, R4 | M3 | C3 không ảnh hưởng vì mã đã không hợp lệ theo thứ tự ưu tiên. |
| R5, R6, R7, R8 | M4 | C2 và C3 không ảnh hưởng khi tài khoản không hoạt động. |

Liên kết này giúp nhóm giải thích vì sao bảng được tối giản và xác định các test case cần xem lại khi thứ tự ưu tiên thay đổi.

## 7. Chuyển quy tắc thành test case

Mỗi quy tắc có thể kiểm thử cần được chuyển thành một hoặc nhiều test case. Test case phải có tiền điều kiện, dữ liệu đầu vào, hành động và kết quả mong đợi cụ thể.

Với bảng đầy đủ ở ví dụ trên, có thể tạo bộ test case bao phủ từng tổ hợp:

| Test case | Thành viên hoạt động? | Mã còn hiệu lực? | Đạt ngưỡng? | Kết quả mong đợi |
|---|---|---|---|---|
| TC-DT-01 (R1) | Y | Y | Y | Áp dụng mã và tính khoản giảm. |
| TC-DT-02 (R2) | Y | Y | N | Từ chối do chưa đạt ngưỡng. |
| TC-DT-03 (R3) | Y | N | Y | Từ chối do mã không hợp lệ/hết hạn. |
| TC-DT-04 (R4) | Y | N | N | Từ chối do mã không hợp lệ/hết hạn theo thứ tự ưu tiên. |
| TC-DT-05 (R5) | N | Y | Y | Từ chối do tài khoản không hoạt động. |
| TC-DT-06 (R6) | N | Y | N | Từ chối do tài khoản không hoạt động. |
| TC-DT-07 (R7) | N | N | Y | Từ chối do tài khoản không hoạt động. |
| TC-DT-08 (R8) | N | N | N | Từ chối do tài khoản không hoạt động. |

Để các ca có thể thực thi lặp lại, cần xác định dữ liệu cụ thể. Ví dụ, với R1: tài khoản thành viên ACTIVE, mã còn hiệu lực, giá trị hàng hóa sau giảm là 600.000 đơn vị tiền tệ, không có ưu đãi khác. Expected result cần nêu trạng thái mã được chấp nhận và công thức/mức giảm theo chương trình đã xác nhận. Với R2: giữ tài khoản và mã hợp lệ, thay giá trị hàng hóa thành 499.999; expected result là từ chối do chưa đạt ngưỡng.

### 7.1. Bao phủ quy tắc và bao phủ tổ hợp

Cần phân biệt hai mục tiêu:

- **Bao phủ quy tắc tối giản:** có ít nhất một ca đại diện cho mỗi quy tắc M1–M4.
- **Bao phủ từng tổ hợp đầy đủ:** có ca cho từng tổ hợp R1–R8 có thể xảy ra.

Một ca đại diện cho M4 chứng minh hành vi khi tài khoản không hoạt động trong một bộ dữ liệu cụ thể. Nó không tự động chứng minh tất cả tổ hợp R5–R8 nếu mục tiêu kiểm thử yêu cầu bao phủ từng tổ hợp. Khi nhóm muốn xác nhận rằng C2 và C3 thực sự không ảnh hưởng, có thể giữ các ca R5–R8 hoặc chọn tập kiểm thử phù hợp với mức rủi ro và mục tiêu bao phủ đã thống nhất.

Tối giản bảng giúp biểu diễn quy tắc ngắn gọn; nó không tự động quyết định số test case phải chạy. Quyết định chọn test cần căn cứ vào yêu cầu bao phủ, rủi ro, độ độc lập của điều kiện và chi phí thực thi.

### 7.2. Ghi kết quả mong đợi có thể quan sát

Tránh expected result chung chung như “mã bị lỗi” hoặc “hệ thống xử lý đúng”. Hãy ghi:

- Trạng thái áp dụng mã có được chấp nhận hay không.
- Lý do từ chối theo quy tắc nào.
- Mã lỗi hoặc nội dung thông báo nếu hợp đồng đã quy định.
- Khoản giảm và tổng tiền sau khi áp dụng nếu được chấp nhận.
- Không có thay đổi dữ liệu ngoài dự kiến khi bị từ chối.
- Bằng chứng cần thu thập như mã đơn hàng, phản hồi API hoặc lịch sử ưu đãi.

Nếu yêu cầu chưa xác định thông báo hoặc thứ tự ưu tiên, không tự tạo giá trị mong đợi. Ghi câu hỏi làm rõ và đánh dấu test case liên quan chưa thể chốt.

## 8. Bảng quyết định với điều kiện nhiều giá trị

Không phải điều kiện nào cũng chỉ có Y/N. Ví dụ trạng thái tài khoản có thể là ACTIVE, LOCKED hoặc PENDING; phương thức thanh toán có thể là CARD, BANK_TRANSFER hoặc WALLET.

Khi đó, số tổ hợp lý thuyết được tính bằng tích số lượng giá trị của từng điều kiện. Nếu có ba điều kiện với lần lượt 3, 2 và 4 giá trị, bảng đầy đủ có tối đa \(3 \times 2 \times 4 = 24\) tổ hợp trước khi đánh giá tính khả thi.

Cách làm vẫn tương tự:

1. Xác định tất cả giá trị hợp lệ của từng điều kiện.
2. Liệt kê tổ hợp đầy đủ trong phạm vi.
3. Ghi tổ hợp không thể xảy ra và căn cứ.
4. Điền hành động đã xác nhận.
5. Kiểm tra khoảng trống, mâu thuẫn và quy tắc mặc định.
6. Tối giản các cột có cùng hành động khi điều kiện thực sự không ảnh hưởng.

Không gộp nhiều trạng thái chỉ vì tất cả đều dẫn tới từ chối. Nếu ACTIVE, LOCKED và PENDING tạo ra mã lỗi, khả năng thử lại hoặc hành động hỗ trợ khác nhau, hãy giữ chúng thành các giá trị riêng.

Với điều kiện dạng khoảng, hãy chia thành các miền không chồng lấn. Ví dụ, số dư có thể được phân thành “nhỏ hơn 0”, “bằng 0”, “lớn hơn 0 và không vượt hạn mức”, và “vượt hạn mức”. Ranh giới phải dùng đúng toán tử đã được xác nhận, chẳng hạn lớn hơn hay lớn hơn hoặc bằng.

## 9. Tổ hợp không thể xảy ra và quy tắc mặc định

### 9.1. Tổ hợp không thể xảy ra

Một số tổ hợp không thể tồn tại do ràng buộc nghiệp vụ hoặc trạng thái hệ thống. Ví dụ, một đơn hàng không thể đồng thời là “chưa tạo” và “đã thanh toán”; một tài khoản không thể đồng thời có hai trạng thái loại trừ nhau tại cùng một thời điểm.

Với mỗi tổ hợp bất khả thi:

- Ghi mã hoặc cột quy tắc.
- Nêu ràng buộc khiến tổ hợp không thể xảy ra.
- Xác định nguồn xác nhận ràng buộc.
- Không tạo test case chức năng cho tổ hợp không thể chuẩn bị, trừ khi cần kiểm tra tính toàn vẹn dữ liệu hoặc bảo vệ hệ thống trước request sai.

Đừng loại một tổ hợp chỉ vì nó hiếm gặp. Hiếm gặp vẫn có thể xảy ra và có rủi ro cao.

### 9.2. Quy tắc mặc định

Nếu yêu cầu quy định hành vi cho mọi tổ hợp còn lại, hãy biểu diễn rõ quy tắc mặc định. Ví dụ: “Mọi loại tài khoản không nằm trong danh sách được phép đều bị từ chối”. Quy tắc này cần xác định phạm vi giá trị còn lại và hành động cụ thể.

Không dùng “else” hoặc “các trường hợp khác” để che một miền dữ liệu chưa được phân tích. Nếu miền còn lại có nhiều hành vi khác nhau, hãy tách thành các quy tắc riêng.

## 10. Rà soát bảng trước và sau khi tối giản

### 10.1. Rà soát bảng đầy đủ

Trước khi gộp, hãy kiểm tra:

- Các điều kiện có liên quan đến quyết định và được viết rõ.
- Mỗi điều kiện có miền giá trị đầy đủ.
- Mọi tổ hợp lý thuyết đã được liệt kê.
- Các tổ hợp bất khả thi có căn cứ.
- Mỗi tổ hợp có thể xảy ra có hành động hoặc câu hỏi mở rõ ràng.
- Các trường hợp nhiều điều kiện cùng không đạt đã được xử lý.
- Quy tắc ưu tiên, nếu có, đã được xác nhận.
- Không có hai quy tắc mâu thuẫn hoặc chồng lấn.
- Không có khoảng trống hoặc hành động chưa xác định bị che bằng ô trống.

### 10.2. Rà soát bảng tối giản

Sau khi gộp, hãy kiểm tra:

- Mỗi quy tắc tối giản có thể ánh xạ về một hoặc nhiều quy tắc đầy đủ.
- Hành động và kết quả nghiệp vụ không thay đổi.
- Mỗi dấu “–” có căn cứ cho thấy điều kiện không ảnh hưởng.
- Không mất mã lỗi, thông báo, tác động dữ liệu hoặc yêu cầu audit riêng.
- Không có quy tắc nào bị bao phủ bởi hai cột tối giản với hành động khác nhau.
- Có thể tái tạo hoặc truy ngược bảng đầy đủ khi cần.
- Bộ test case vẫn đáp ứng mục tiêu bao phủ đã thống nhất.

## 11. Những lỗi thường gặp

- **Tối giản ngay khi vừa liệt kê điều kiện:** các tổ hợp chưa được đánh giá có thể biến mất. Hãy tạo và rà soát bảng đầy đủ trước.
- **Bỏ cột vì cho rằng ít xảy ra:** tình huống hiếm nhưng có hậu quả lớn có thể bị bỏ sót. Hãy đánh giá khả năng và tác động thay vì loại theo cảm tính.
- **Dùng dấu “–” cho dữ liệu chưa biết:** bảng trông gọn nhưng không thể hiện khoảng trống yêu cầu. Hãy ghi câu hỏi mở và chờ xác nhận.
- **Gộp các quy tắc chỉ vì cùng từ chối:** chúng có thể trả lý do, mã lỗi hoặc thực hiện tác động phụ khác nhau. Chỉ gộp khi hành vi đầy đủ giống nhau.
- **Không xác định thứ tự ưu tiên:** khi nhiều điều kiện không đạt, các bên có thể mong đợi lý do khác nhau. Hãy hỏi và ghi quy tắc ưu tiên.
- **Nhầm tổ hợp khó chuẩn bị với tổ hợp bất khả thi:** dữ liệu khó tạo vẫn có thể đại diện cho một tình huống thực tế. Hãy yêu cầu căn cứ nghiệp vụ để đánh dấu không thể xảy ra.
- **Để ô hành động trống mà không có quy ước:** người đọc không biết đó là không thực hiện hay chưa xác định. Hãy định nghĩa ký hiệu và ghi rõ câu hỏi còn mở.
- **Coi bảng tối giản là danh sách test case hoàn chỉnh:** một quy tắc tổng quát có thể đại diện cho nhiều tổ hợp gốc. Hãy xác định mục tiêu bao phủ trước khi quyết định số ca.
- **Không lưu liên kết giữa quy tắc gốc và quy tắc tối giản:** khi yêu cầu thay đổi, nhóm khó xác định tổ hợp nào bị ảnh hưởng. Hãy giữ mã quy tắc và lịch sử gộp.

## 12. Checklist bàn giao

Trước khi bàn giao bảng quyết định và bộ test case, hãy xác nhận:

- Phạm vi quyết định được mô hình hóa rõ ràng.
- Điều kiện được trích từ yêu cầu hoặc quy tắc đã xác nhận.
- Mỗi điều kiện có các giá trị và miền dữ liệu được định nghĩa.
- Bảng đầy đủ liệt kê toàn bộ tổ hợp lý thuyết trong phạm vi.
- Tổ hợp bất khả thi có lý do và nguồn xác nhận.
- Mọi tổ hợp có thể xảy ra có hành động hoặc trạng thái câu hỏi mở.
- Thứ tự ưu tiên khi nhiều điều kiện không đạt đã được xác nhận.
- Quy ước Y/N, X, ô trống và dấu “–” được giải thích.
- Bảng đầy đủ không có khoảng trống hoặc hành động mâu thuẫn.
- Việc tối giản chỉ gộp các quy tắc có cùng hành vi.
- Mỗi dấu “–” có căn cứ.
- Có liên kết giữa quy tắc đầy đủ và quy tắc tối giản.
- Test case có tiền điều kiện, dữ liệu, hành động và expected result rõ.
- Mục tiêu bao phủ quy tắc hay bao phủ từng tổ hợp được xác định.
- Các giả định, rủi ro và câu hỏi chưa giải quyết được ghi nhận riêng.

## 13. Nguyên tắc thực hành

Hãy bắt đầu bằng một quyết định nghiệp vụ có phạm vi rõ, xác định các điều kiện và giá trị của chúng, rồi liệt kê toàn bộ tổ hợp trước khi điền hành động. Đánh giá từng tổ hợp về tính khả thi, xác định kết quả theo quy tắc đã xác nhận và làm rõ mọi khoảng trống. Chỉ khi bảng đầy đủ nhất quán, mới gộp những cột có cùng hành vi và thay các điều kiện không ảnh hưởng bằng dấu “–”.

Bảng đầy đủ giúp nhóm nhìn thấy mọi tổ hợp cần xem xét; bảng tối giản giúp trình bày quy tắc ngắn gọn hơn. Giữ liên kết giữa hai bảng và xác định rõ mục tiêu bao phủ giúp chuyển quy tắc thành test case có căn cứ, tránh bỏ sót trường hợp quan trọng và duy trì khả năng truy vết khi yêu cầu thay đổi.
