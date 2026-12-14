# Tìm điều kiện còn thiếu hoặc mâu thuẫn trong một đặc tả

**Chương:** Thực hành tổng hợp  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt điều kiện còn thiếu, điều kiện mơ hồ và điều kiện mâu thuẫn trong đặc tả.
2. Rà soát yêu cầu theo actor, trạng thái, dữ liệu, thời gian, quyền, kết quả và side effect.
3. Đặt câu hỏi làm rõ ngắn gọn, trung lập và gắn với quyết định cần được xác nhận.
4. Ghi nhận giả định, nguồn quyết định, người xác nhận và tác động nếu giả định sai.
5. Dùng decision table để phát hiện tổ hợp điều kiện chưa được mô tả hoặc có kết quả xung đột.
6. Dùng phân tích giá trị biên để tìm khoảng trống tại ngưỡng số lượng, thời gian và giới hạn.
7. Chuyển câu trả lời đã thống nhất thành acceptance criteria có thể kiểm thử.
8. Ưu tiên câu hỏi cần làm rõ theo rủi ro và chi phí của việc hiểu sai.
9. Tạo hồ sơ review đặc tả đủ rõ để tester, developer và chủ sở hữu nghiệp vụ cùng sử dụng.

## 1. Vì sao phải tìm điều kiện thiếu hoặc mâu thuẫn?

Test case chỉ có thể kiểm tra đáng tin cậy khi người thiết kế hiểu hệ thống phải làm gì trong từng điều kiện liên quan. Đặc tả thường mô tả luồng chính trước, nhưng có thể bỏ sót trạng thái hiếm, người dùng khác vai trò, dữ liệu biên, thời điểm chuyển trạng thái hoặc cách xử lý khi hai quy tắc cùng áp dụng.

Ví dụ, một yêu cầu viết:

> Khách hàng có thể hủy đơn trong vòng 24 giờ. Đơn đã giao không được hủy. Đơn đã thanh toán sẽ được hoàn tiền.

Đoạn mô tả này có vẻ dễ hiểu, nhưng vẫn chưa trả lời:

- 24 giờ được tính từ lúc tạo đơn, thanh toán hay xác nhận đơn?
- Tại đúng mốc 24 giờ thì còn được hủy không?
- Nếu đơn đã giao trong vòng 24 giờ thì quy tắc nào được ưu tiên?
- Đơn giao một phần được xử lý thế nào?
- Ai được hủy: chủ đơn, nhân viên hỗ trợ hay quản trị viên?
- Hoàn tiền được thực hiện ngay hay tạo yêu cầu hoàn tiền?
- Nếu khách nhấn hủy hai lần thì có tạo hai yêu cầu hoàn tiền không?

Nếu nhóm tự suy đoán, mỗi người có thể hiểu một cách. Tester viết test theo một giả định, developer triển khai theo giả định khác, còn người dùng nhận một hành vi không được chủ sở hữu nghiệp vụ quyết định.

Rà soát đặc tả nhằm làm lộ các khoảng trống đó trước khi chúng trở thành code, test sai hoặc tranh luận muộn trong giai đoạn nghiệm thu. Mục tiêu không phải làm tài liệu dài hơn bằng mọi giá; mục tiêu là xác định đủ quy tắc để đưa ra quyết định nhất quán và kiểm chứng được.

## 2. Ba dạng vấn đề trong đặc tả

### 2.1. Điều kiện còn thiếu (missing condition)

Điều kiện còn thiếu xuất hiện khi đặc tả không nói hệ thống phải làm gì trong một tình huống có liên quan.

Ví dụ:

- Có quy tắc hủy đơn trong 24 giờ nhưng không nói mốc thời gian bắt đầu.
- Mô tả quyền của khách hàng nhưng không nói nhân viên hỗ trợ có quyền thao tác thay hay không.
- Nêu hoàn tiền nhưng không mô tả trường hợp provider trả PENDING.
- Mô tả tạo tài khoản nhưng không nói email đã tồn tại được xử lý thế nào.
- Nêu giới hạn tải tệp nhưng không nói giới hạn tính theo byte, KiB hay MiB.

Một điều kiện thiếu không nhất thiết là lỗi của người viết. Nó có thể nằm ngoài phạm vi ban đầu hoặc chỉ được phát hiện khi nhóm xem xét các tình huống thực tế.

### 2.2. Điều kiện mơ hồ (ambiguous condition)

Điều kiện mơ hồ xuất hiện khi một câu có thể được hiểu theo nhiều cách hợp lý, dẫn đến kết quả khác nhau.

Ví dụ:

- “Đơn gần đây” không có khoảng thời gian cụ thể.
- “Số lượng lớn” không nêu ngưỡng.
- “Phản hồi nhanh” không có thời hạn đo.
- “Người dùng hợp lệ” không nêu trạng thái, vai trò hoặc điều kiện xác thực.
- “Có thể hủy trước khi xử lý” không định nghĩa thời điểm bắt đầu xử lý.

Từ ngữ như nhanh, gần đây, hợp lý, đủ điều kiện, thường xuyên hoặc sớm cần được chuyển thành quy tắc có thể quan sát nếu chúng ảnh hưởng đến quyết định hệ thống.

### 2.3. Điều kiện mâu thuẫn (contradictory condition)

Điều kiện mâu thuẫn xuất hiện khi hai quy tắc hoặc hai nguồn đặc tả đưa ra kết quả không thể đồng thời đúng trong cùng một tình huống, hoặc không nêu quy tắc ưu tiên khi chúng xung đột.

Ví dụ:

- Quy tắc A: mọi đơn trong 24 giờ đều được hủy.
- Quy tắc B: đơn đã giao không được hủy.
- Tình huống: đơn được giao sau 2 giờ, khách yêu cầu hủy ở giờ thứ 3.

Nếu “mọi đơn trong 24 giờ” được hiểu là không có ngoại lệ, A cho phép hủy còn B từ chối. Đặc tả phải nêu rõ B là ngoại lệ ưu tiên, hay quy tắc A chỉ áp dụng cho các trạng thái chưa giao.

Mâu thuẫn cũng có thể xuất hiện giữa:

- Hai mục trong cùng tài liệu.
- Tài liệu nghiệp vụ và acceptance criteria.
- API contract và mô tả giao diện.
- Đặc tả mới và phiên bản cũ chưa được đánh dấu thay thế.
- Quy tắc sản phẩm và quy định pháp lý hoặc chính sách tổ chức.

### 2.4. Phân biệt ba dạng

| Dạng | Câu hỏi chẩn đoán | Ví dụ | Việc cần làm |
|---|---|---|---|
| Thiếu | Tình huống này có được đề cập không? | Không nói đơn giao một phần được hủy không | Hỏi quy tắc còn thiếu |
| Mơ hồ | Có hơn một cách hiểu hợp lý không? | “Đơn gần đây” | Yêu cầu định nghĩa đo được |
| Mâu thuẫn | Hai quy tắc có thể dẫn đến kết quả trái nhau không? | Trong 24 giờ được hủy nhưng đơn đã giao không được hủy | Xác định ngoại lệ và thứ tự ưu tiên |

Một câu có thể đồng thời có nhiều vấn đề. Ví dụ, từ “gần đây” vừa mơ hồ vừa khiến nhóm không thể xác định các trường hợp nằm trong hay ngoài cửa sổ hủy.

## 3. Quy trình rà soát đặc tả

Rà soát có hệ thống giúp tránh chỉ đọc câu chữ theo luồng chính. Có thể dùng quy trình sau:

1. Xác định mục tiêu nghiệp vụ và phạm vi của tính năng.
2. Xác định actor, quyền và đối tượng dữ liệu.
3. Liệt kê trạng thái trước, trong và sau thao tác.
4. Trích xuất điều kiện, ngưỡng, ngoại lệ và kết quả.
5. Tìm trường hợp chưa được mô tả, từ ngữ mơ hồ và quy tắc xung đột.
6. Tạo câu hỏi làm rõ, kèm ví dụ cụ thể và tác động.
7. Dùng decision table để kiểm tra tổ hợp điều kiện.
8. Dùng boundary analysis tại các ngưỡng và thời điểm chuyển tiếp.
9. Chuyển câu trả lời đã được xác nhận thành acceptance criteria.
10. Ghi giả định còn mở, người chịu trách nhiệm và thời điểm cần quyết định.

~~~mermaid
flowchart TD
    A["Đọc mục tiêu và phạm vi"] --> B["Liệt kê actor, trạng thái, dữ liệu"]
    B --> C["Trích xuất điều kiện và kết quả"]
    C --> D["Tìm thiếu, mơ hồ, mâu thuẫn"]
    D --> E["Decision table và boundary analysis"]
    E --> F["Đặt câu hỏi kèm ví dụ và tác động"]
    F --> G["Chủ sở hữu xác nhận quy tắc"]
    G --> H["Cập nhật acceptance criteria"]
    H --> I["Thiết kế test case"]
~~~

### 3.1. Đọc theo hành vi, không chỉ theo đoạn văn

Một đoạn văn có thể gộp nhiều quy tắc. Hãy tách thành các phần:

- Ai thực hiện?
- Thao tác gì?
- Trên đối tượng nào?
- Khi nào được phép?
- Khi nào bị từ chối?
- Hệ thống phản hồi gì?
- Trạng thái thay đổi ra sao?
- Side effect nào xảy ra?
- Có giới hạn hoặc thời hạn nào?

Nếu một phần chưa có câu trả lời, ghi nhận khoảng trống thay vì tự điền.

### 3.2. Kiểm tra cả luồng bình thường và luồng ngoại lệ

Ngoài happy path, xem xét:

- Dữ liệu rỗng, thiếu, sai kiểu hoặc vượt giới hạn.
- Trạng thái không còn hợp lệ tại thời điểm thao tác.
- Người dùng không đủ quyền.
- Dependency timeout hoặc từ chối.
- Hai thao tác xảy ra gần như đồng thời.
- Request bị gửi lại.
- Một side effect thành công nhưng side effect khác thất bại.
- Dữ liệu được cập nhật giữa lúc hiển thị và lúc xác nhận.

Không cần liệt kê mọi khả năng tưởng tượng. Chọn tình huống có liên quan đến mục tiêu và rủi ro của tính năng.

## 4. Đặt câu hỏi làm rõ

Một câu hỏi tốt làm rõ một quyết định cụ thể. Nó không chỉ nói “yêu cầu chưa rõ”, mà chỉ ra cách hiểu khác nhau và hệ quả của từng cách.

### 4.1. Cấu trúc câu hỏi

Có thể dùng mẫu:

1. **Trích dẫn quy tắc:** câu nào trong đặc tả đang cần làm rõ?
2. **Tình huống:** điều kiện cụ thể nào chưa được xác định?
3. **Các cách hiểu:** có những lựa chọn hợp lý nào?
4. **Tác động:** mỗi lựa chọn ảnh hưởng kết quả hoặc test ra sao?
5. **Câu hỏi quyết định:** chủ sở hữu xác nhận cách nào?

Ví dụ:

> Đặc tả cho phép hủy đơn trong 24 giờ nhưng không nêu mốc bắt đầu. Nhóm có thể tính từ lúc tạo đơn, thanh toán thành công hay xác nhận đơn? Nếu chọn mốc khác nhau, một đơn thanh toán chậm có thể có kết quả hủy khác nhau. Vui lòng xác nhận mốc thời gian chính thức.

### 4.2. Các nhóm câu hỏi cần xem xét

| Nhóm | Câu hỏi gợi ý |
|---|---|
| Actor | Ai được thực hiện? Có người đại diện hoặc quản trị viên không? |
| Authentication | Người dùng cần đăng nhập hoặc xác minh gì? |
| Authorization | Quyền được kiểm tra theo vai trò, chủ sở hữu hay tenant? |
| State | Trạng thái nào cho phép hoặc cấm thao tác? |
| Data | Trường nào bắt buộc? Giá trị hợp lệ và giới hạn là gì? |
| Time | Mốc bắt đầu, kết thúc, timezone và tính bao gồm biên ra sao? |
| Priority | Khi hai quy tắc cùng áp dụng, quy tắc nào ưu tiên? |
| Concurrency | Điều gì xảy ra nếu hai request đến đồng thời? |
| Retry | Request lặp có tạo side effect lặp không? |
| Failure | Dependency lỗi thì trạng thái và thông báo nào được trả? |
| Side effect | Có gửi email, hoàn tiền, cập nhật tồn kho hoặc phát event không? |
| Audit | Có cần lưu người thao tác, thời điểm và lý do không? |
| Non-functional | Thời gian phản hồi, tải, bảo mật và khả năng truy cập yêu cầu ra sao? |

### 4.3. Câu hỏi trung lập

Nên tránh câu hỏi đã ngầm áp đặt giải pháp:

**Chưa tốt:** “Chúng ta nên dùng 24 giờ kể từ lúc thanh toán đúng không?”

**Tốt hơn:** “Mốc 24 giờ được tính từ sự kiện nào: tạo đơn, xác nhận đơn hay thanh toán thành công? Mục tiêu nghiệp vụ của cửa sổ này là gì?”

Câu hỏi trung lập giúp chủ sở hữu quyết định dựa trên nghiệp vụ thay vì chỉ đồng ý với đề xuất đầu tiên.

### 4.4. Hỏi đủ cụ thể để trả lời

Tránh gửi một câu quá rộng như “Luồng hủy đơn cần xử lý thế nào?”. Tách thành các quyết định:

- Trạng thái nào cho phép hủy?
- Mốc thời gian tính từ đâu?
- Biên 24 giờ có được bao gồm không?
- Đơn đã giao một phần có thể hủy phần còn lại không?
- Khi đã thanh toán, refund được tạo vào thời điểm nào?

Một câu hỏi có thể có nhiều tiểu ý nếu chúng cùng một quyết định, nhưng nên tránh gộp nhiều chủ đề không liên quan trong một ticket.

## 5. Ghi nhận giả định và giới hạn

Khi chưa có câu trả lời, nhóm có thể cần tiếp tục phân tích hoặc chuẩn bị test. Khi đó phải tách rõ điều đã được xác nhận và điều đang giả định.

### 5.1. Giả định (assumption)

Giả định là cách hiểu tạm thời được dùng để tiến hành công việc khi chưa có xác nhận đầy đủ. Giả định không tự động trở thành requirement.

Một giả định nên có:

- Nội dung cụ thể.
- Lý do phải tạm dùng.
- Người hoặc nhóm có quyền xác nhận.
- Mức rủi ro nếu sai.
- Phần test hoặc triển khai bị ảnh hưởng.
- Thời hạn cần xác nhận.

Ví dụ:

~~~text
Assumption ID: ASM-ORDER-04
Nội dung: Tạm hiểu cửa sổ hủy được tính từ lúc đơn được xác nhận.
Trạng thái: Chưa xác nhận
Lý do: Đặc tả chưa nêu mốc thời gian.
Ảnh hưởng: Boundary tests tại 24 giờ; xử lý đơn thanh toán chậm.
Owner xác nhận: Product Owner
Hạn cần quyết định: Trước khi chốt acceptance criteria.
~~~

### 5.2. Không biến giả định thành sự thật qua nhiều tài liệu

Nếu một giả định được chép vào test case, ticket và tài liệu kỹ thuật mà không giữ nhãn chưa xác nhận, người đọc sau có thể tưởng đó là quy tắc chính thức.

Khi giả định được xác nhận:

1. Ghi người xác nhận và thời điểm.
2. Cập nhật nguồn đặc tả chính thức.
3. Cập nhật acceptance criteria.
4. Cập nhật test case bị ảnh hưởng.
5. Đóng hoặc đánh dấu clarification item đã giải quyết.

### 5.3. Khi chưa thể quyết định

Ghi rõ phần nào chưa thể test, mức rủi ro và điều kiện để tiếp tục. Không đánh dấu một test là PASS nếu nó chỉ dựa trên giả định chưa được chấp thuận.

## 6. Decision table để phát hiện khoảng trống và xung đột

Decision table biểu diễn tổ hợp điều kiện và kết quả tương ứng. Nó đặc biệt hữu ích khi một quyết định phụ thuộc nhiều yếu tố.

### 6.1. Thành phần

- **Conditions:** các điều kiện đầu vào.
- **Rules:** các tổ hợp giá trị của điều kiện.
- **Actions/Outcomes:** kết quả hệ thống phải thực hiện.
- **Unspecified:** tổ hợp chưa có quy tắc.
- **Conflict:** cùng một tổ hợp có nhiều kết quả không tương thích.

### 6.2. Ví dụ đơn giản

Một chức năng áp dụng mã giảm giá có điều kiện:

- Mã còn hạn.
- Đơn đạt giá trị tối thiểu.
- Khách là thành viên.

Decision table có thể giúp nhóm nhìn ra trường hợp chưa được đặc tả:

| Quy tắc | Mã còn hạn | Đạt tối thiểu | Là thành viên | Kết quả |
|---|---|---|---|---|
| R1 | Có | Có | Có | Chưa rõ mức giảm |
| R2 | Có | Có | Không | Chưa rõ có áp dụng không |
| R3 | Có | Không | Có | Chưa rõ có ngoại lệ cho thành viên không |
| R4 | Có | Không | Không | Có thể từ chối, cần xác nhận |
| R5 | Không | Có | Có | Cần xác nhận mã hết hạn có luôn bị từ chối không |
| R6 | Không | Không | Không | Chưa đủ quy tắc để kết luận |

Bảng này cố ý ghi “chưa rõ” khi đặc tả chưa cung cấp kết quả. Không nên điền PASS/REJECT theo cảm tính để làm bảng trông hoàn chỉnh.

### 6.3. Tìm quy tắc trùng và xung đột

Nếu hai rule có cùng điều kiện nhưng kết quả khác nhau, cần kiểm tra:

- Có điều kiện bị bỏ sót không?
- Một rule có phải ngoại lệ của rule kia không?
- Thứ tự ưu tiên có được quy định không?
- Hai rule thuộc hai phiên bản hoặc hai actor khác nhau không?

Nếu một tổ hợp điều kiện có thể khớp nhiều rule, cần quy định thứ tự ưu tiên hoặc làm rõ các điều kiện để chúng loại trừ nhau.

### 6.4. Rút gọn decision table

Sau khi quy tắc được xác nhận, có thể gộp các cột hoặc tổ hợp cho kết quả giống nhau nếu việc gộp không che mất điều kiện quan trọng. Không rút gọn trước khi hiểu rõ các ngoại lệ.

## 7. Phân tích giá trị biên (Boundary Value Analysis)

Nhiều đặc tả dùng ngưỡng số hoặc thời gian. Lỗi thường xuất hiện tại điểm chuyển giữa hai kết quả, đặc biệt khi không rõ dấu lớn hơn, lớn hơn hoặc bằng, trước hay đến hạn.

### 7.1. Ngưỡng số

Giả sử một yêu cầu quy định đơn hàng được miễn phí giao hàng khi tổng tiền đạt 500.000.

Các câu hỏi cần xác nhận:

- “Đạt 500.000” có nghĩa là lớn hơn hoặc bằng hay chỉ lớn hơn?
- Tổng tiền tính trước hay sau giảm giá?
- Có tính phí dịch vụ hoặc thuế không?
- Đơn có nhiều loại tiền tệ được xử lý thế nào?

Nếu đã xác nhận điều kiện là tổng tiền sau giảm giá lớn hơn hoặc bằng 500.000, các giá trị biên cần kiểm tra:

| Giá trị | Mục đích |
|---:|---|
| 499.999 | Ngay dưới ngưỡng |
| 500.000 | Đúng tại ngưỡng |
| 500.001 | Ngay trên ngưỡng |

Nếu chưa xác nhận phép so sánh hoặc cách tính tổng, chưa thể kết luận expected cho cả ba trường hợp.

### 7.2. Ngưỡng thời gian

Với cửa sổ hủy 24 giờ, cần hỏi:

- Tính từ sự kiện nào?
- Thời điểm đúng 24 giờ còn được hủy không?
- Dùng UTC hay timezone của người dùng?
- Thời gian được so sánh theo giây, phút hay ngày lịch?
- Nếu hệ thống nhận request đúng hạn nhưng xử lý sau hạn thì lấy thời điểm nào?

Sau khi quy tắc được xác nhận, có thể kiểm tra:

- 23 giờ 59 phút 59 giây.
- Đúng 24 giờ.
- 24 giờ và 1 giây.

### 7.3. Giới hạn tối thiểu và tối đa

Với trường số lượng từ 1 đến 100:

- 0: dưới giới hạn.
- 1: giá trị hợp lệ nhỏ nhất.
- 100: giá trị hợp lệ lớn nhất.
- 101: vượt giới hạn.

Nếu hệ thống cho phép số lượng thập phân, cần làm rõ kiểu dữ liệu và quy tắc làm tròn. Không tự giả định chỉ vì giao diện đang hiển thị số nguyên.

### 7.4. Biên trạng thái

Không chỉ số và thời gian mới có biên. Chuyển trạng thái cũng có các ranh giới:

- PENDING sang CONFIRMED.
- CONFIRMED sang SHIPPED.
- SHIPPED sang DELIVERED.
- CANCELLED là trạng thái cuối hay có thể khôi phục?

Hãy hỏi thao tác được phép trước, tại và sau thời điểm chuyển trạng thái, đặc biệt khi event bất đồng bộ đến trễ.

## 8. Viết acceptance criteria có thể kiểm thử

Acceptance criteria (tiêu chí chấp nhận) mô tả điều kiện để một hành vi được xem là đáp ứng yêu cầu. Tiêu chí tốt có actor, precondition, action, expected result và các ngoại lệ liên quan.

### 8.1. Cấu trúc Given–When–Then

- **Given:** trạng thái và điều kiện ban đầu.
- **When:** hành động hoặc sự kiện.
- **Then:** kết quả quan sát được.

Ví dụ sau khi quy tắc đã được xác nhận:

~~~gherkin
Scenario: Chủ đơn hủy đơn chưa giao trong cửa sổ cho phép
  Given đơn hàng thuộc về khách hàng hiện tại
  And đơn chưa được giao
  And thời gian từ lúc đơn được xác nhận nhỏ hơn 24 giờ
  When khách hàng gửi yêu cầu hủy
  Then hệ thống chấp nhận yêu cầu hủy
  And trạng thái đơn chuyển sang CANCELLED
~~~

Ví dụ này chỉ hợp lệ nếu chủ sở hữu đã xác nhận mốc tính thời gian, điều kiện sở hữu và trạng thái đích.

### 8.2. Expected phải quan sát được

Tránh tiêu chí:

- “Hệ thống xử lý hợp lý.”
- “Thông báo thân thiện.”
- “Hủy nhanh.”
- “Dữ liệu được cập nhật đúng.”

Thay bằng kết quả đo hoặc quan sát:

- HTTP status và error code.
- Trạng thái đơn sau thao tác.
- Bản ghi refund được tạo với trạng thái nào.
- Email/event được phát ra một lần hay không.
- Thời gian phản hồi tối đa trong điều kiện tải xác định.
- Nội dung thông báo và vị trí hiển thị.

### 8.3. Tách quy tắc và ví dụ

Ví dụ minh họa giúp hiểu requirement nhưng không phải lúc nào cũng bao phủ toàn bộ miền. Nếu tài liệu ghi “Ví dụ: đơn 100.000 được giảm 10.000”, không tự suy ra mọi đơn đều giảm 10% trừ khi công thức được nêu.

Hãy ghi rõ:

- Quy tắc tổng quát.
- Ví dụ minh họa.
- Ngoại lệ.
- Trường hợp biên.

### 8.4. Tiêu chí từ chối cũng quan trọng

Acceptance criteria nên mô tả cả hành vi không được phép:

- Người không phải chủ đơn bị từ chối.
- Đơn đã giao không chuyển sang CANCELLED nếu chính sách cấm.
- Request lặp không tạo refund thứ hai.
- Lỗi provider không làm đơn chuyển sang trạng thái thành công giả.

## 9. Worked specification review: rà soát yêu cầu hủy đơn

Phần này minh họa cách đi từ một đoạn mô tả chưa đầy đủ đến danh sách câu hỏi và acceptance criteria. Đây là bài tập review giả định; các câu trả lời chính sách phải do chủ sở hữu nghiệp vụ xác nhận.

### 9.1. Đặc tả ban đầu

~~~text
Khách hàng có thể hủy đơn trong vòng 24 giờ.
Đơn đã giao không được hủy.
Đơn đã thanh toán sẽ được hoàn tiền.
Đơn gần đây được ưu tiên xử lý.
~~~

### 9.2. Tách các quy tắc đã thấy

| ID | Quy tắc được nêu | Điều đã biết | Điều chưa biết |
|---|---|---|---|
| S1 | Khách có thể hủy trong 24 giờ | Có giới hạn thời gian | Mốc bắt đầu và biên bao gồm |
| S2 | Đơn đã giao không được hủy | Trạng thái DELIVERED bị cấm | SHIPPED, PARTIALLY_SHIPPED xử lý ra sao |
| S3 | Đơn đã thanh toán được hoàn tiền | Có liên quan payment | Refund ngay hay bất đồng bộ; lỗi và trạng thái chờ |
| S4 | Đơn gần đây ưu tiên xử lý | Có khái niệm ưu tiên | “Gần đây” là bao lâu; ưu tiên ảnh hưởng thứ tự hay quyền hủy |

### 9.3. Phân loại vấn đề

**Điều kiện thiếu:**

- Không nêu vai trò ngoài khách hàng.
- Không nêu trạng thái đơn đang xử lý.
- Không nêu hủy một phần.
- Không nêu tác động đến tồn kho, vận chuyển và khuyến mãi.
- Không nêu xử lý refund thất bại hoặc pending.
- Không nêu request lặp và hai request đồng thời.

**Điều kiện mơ hồ:**

- “Trong vòng 24 giờ” chưa có mốc thời gian và quy tắc tại biên.
- “Đã giao” có thể chỉ DELIVERED hoặc gồm cả SHIPPED.
- “Đơn gần đây” không có định nghĩa.
- “Được hoàn tiền” chưa nêu thời điểm và trạng thái hoàn tiền.

**Điều kiện có thể mâu thuẫn:**

- Quy tắc 24 giờ có thể cho phép một đơn đã giao nếu được giao sớm.
- Quy tắc cấm hủy đơn đã giao lại từ chối chính đơn đó.
- Chưa có quy tắc ưu tiên khi cả hai cùng đúng.

### 9.4. Đặt câu hỏi làm rõ

| ID | Câu hỏi | Vì sao cần quyết định |
|---|---|---|
| Q1 | 24 giờ tính từ lúc tạo, xác nhận hay thanh toán? | Thay đổi cửa sổ đủ điều kiện |
| Q2 | Đúng 24 giờ có còn được chấp nhận không? | Xác định toán tử biên |
| Q3 | SHIPPED và PARTIALLY_SHIPPED có được hủy không? | Phân biệt các trạng thái vận chuyển |
| Q4 | Khi đơn đã giao nhưng vẫn trong 24 giờ, quy tắc nào ưu tiên? | Giải quyết xung đột S1/S2 |
| Q5 | Nhân viên hỗ trợ có thể hủy thay khách không? | Xác định actor và quyền |
| Q6 | Refund được tạo ngay hay chỉ sau khi provider xác nhận? | Xác định state và side effect |
| Q7 | Nếu refund PENDING hoặc thất bại thì đơn ở trạng thái nào? | Tránh trạng thái tài chính không nhất quán |
| Q8 | “Đơn gần đây” ảnh hưởng thứ tự xử lý hay điều kiện được hủy? | Làm rõ ý nghĩa của ưu tiên |
| Q9 | Hai yêu cầu hủy đồng thời được xử lý thế nào? | Xác định concurrency và idempotency |
| Q10 | Hủy đơn có trả hàng về tồn kho và hủy vận đơn không? | Xác định side effect liên hệ thống |

### 9.5. Decision table trước khi có câu trả lời

Trong lúc chờ xác nhận, bảng phải thể hiện chỗ chưa biết:

| Rule | Chủ đơn? | Trong 24 giờ? | Trạng thái giao | Đã thanh toán? | Kết quả theo đặc tả hiện tại |
|---|---|---|---|---|---|
| R1 | Có | Có | Chưa giao | Chưa | Có vẻ được hủy, nhưng chưa rõ mốc thời gian |
| R2 | Có | Có | Chưa giao | Có | Hủy và refund, nhưng trạng thái refund chưa rõ |
| R3 | Có | Có | Đã giao | Có | Xung đột giữa S1 và S2 |
| R4 | Có | Không | Chưa giao | Có | Có vẻ ngoài cửa sổ; cần xác nhận biên và mốc |
| R5 | Không | Có | Chưa giao | Có | Có vẻ không được phép theo phạm vi “khách hàng”; quyền khác chưa rõ |
| R6 | Có | Có | Giao một phần | Có | Chưa được đặc tả |
| R7 | Có | Có | Chưa giao | Có, refund PENDING | Chưa được đặc tả |

Không dùng bảng này để tự quyết định kết quả. Nó là bằng chứng cho thấy những tổ hợp nào cần chủ sở hữu xác nhận.

### 9.6. Ví dụ câu trả lời đã được giả định để minh họa

Giả sử trong một buổi review, Product Owner xác nhận các quy tắc sau:

1. Cửa sổ 24 giờ tính từ lúc đơn chuyển sang CONFIRMED.
2. Đúng thời điểm 24 giờ vẫn được hủy.
3. Chỉ đơn chưa chuyển sang SHIPPED mới được hủy.
4. Quy tắc trạng thái vận chuyển ưu tiên hơn cửa sổ thời gian.
5. Chỉ chủ đơn được hủy qua ứng dụng; nhân viên hỗ trợ có luồng riêng được audit.
6. Nếu đã thanh toán, hệ thống tạo yêu cầu refund; đơn chuyển sang CANCELLED_REFUND_PENDING cho tới khi provider xác nhận.
7. Request hủy lặp với cùng idempotency key không tạo refund thứ hai.

Đây là bộ quyết định giả định dùng để minh họa cách ghi nhận. Không được áp dụng cho sản phẩm thật nếu chưa có xác nhận tương ứng.

### 9.7. Acceptance criteria sau khi xác nhận

~~~gherkin
Scenario: Hủy đơn đã xác nhận và chưa giao đúng tại mốc 24 giờ
  Given đơn thuộc về khách hàng hiện tại
  And đơn ở trạng thái CONFIRMED
  And đơn chưa chuyển sang SHIPPED
  And thời gian từ lúc CONFIRMED đến lúc nhận request bằng 24 giờ
  When khách hàng gửi yêu cầu hủy hợp lệ
  Then hệ thống chấp nhận yêu cầu hủy
  And đơn chuyển sang trạng thái phù hợp với kết quả refund

Scenario: Từ chối hủy đơn đã chuyển sang SHIPPED
  Given đơn thuộc về khách hàng hiện tại
  And đơn ở trạng thái SHIPPED
  When khách hàng gửi yêu cầu hủy
  Then hệ thống từ chối yêu cầu
  And đơn giữ nguyên trạng thái SHIPPED

Scenario: Không tạo refund trùng khi request hủy được gửi lại
  Given đơn đã có yêu cầu hủy và refund đang chờ xử lý
  When cùng yêu cầu được gửi lại với cùng idempotency key
  Then hệ thống trả về kết quả nhất quán
  And không tạo thêm refund
~~~

Các tiêu chí trên phải được bổ sung expected cụ thể cho mã phản hồi, error code, event và dữ liệu audit theo API contract thực tế.

## 10. Ưu tiên câu hỏi cần làm rõ

Không phải mọi câu hỏi đều cần được trả lời trước cùng một thời điểm. Ưu tiên theo hậu quả của việc hiểu sai, khả năng xảy ra và mức độ chặn công việc.

### 10.1. Nhóm ưu tiên

| Mức | Đặc điểm | Ví dụ | Cách xử lý |
|---|---|---|---|
| P0 - Chặn quyết định | Có thể gây mất tiền, sai quyền, mất dữ liệu, vi phạm chính sách hoặc hành vi không thể đảo ngược | Ai được hoàn tiền? Đơn đã giao có được hủy? | Làm rõ trước khi chốt thiết kế/test hoặc phát hành |
| P1 - Ảnh hưởng luồng chính | Có thể làm thay đổi kết quả chính hoặc khiến acceptance criteria không xác định | Mốc 24 giờ tính từ đâu? | Làm rõ sớm trong refinement |
| P2 - Trường hợp biên quan trọng | Ảnh hưởng một nhóm hoặc một điều kiện hiếm nhưng có tác động đáng kể | Hủy đơn giao một phần | Lên lịch xác nhận trước khi hoàn tất phạm vi liên quan |
| P3 - Cải thiện/ít tác động | Không chặn luồng chính và có thể xử lý sau theo kế hoạch | Cách sắp xếp hiển thị danh sách ưu tiên | Ghi backlog hoặc quyết định theo guideline đã có |

Mức ưu tiên phải dựa trên bối cảnh sản phẩm. Một trường hợp ít xảy ra vẫn có thể là P0 nếu hậu quả nghiêm trọng.

### 10.2. Chấm điểm rủi ro đơn giản

Có thể dùng thang 1–5 cho:

- Impact: hậu quả nếu hiểu sai.
- Likelihood: khả năng tình huống xảy ra.
- Uncertainty: mức thiếu chắc chắn của đặc tả.

Một điểm sàng lọc đơn giản:

\[
\text{Clarification Risk} = Impact \times Likelihood \times Uncertainty
\]

Đây là công cụ sắp xếp tương đối, không phải xác suất khoa học hoặc tiêu chuẩn bắt buộc. Với rủi ro bảo mật, tài chính hoặc tuân thủ, không nên để điểm số thấp làm mất yêu cầu bắt buộc phải xác nhận.

### 10.3. Ưu tiên theo dependency

Một câu hỏi có thể chặn nhiều quyết định khác. Ví dụ, mốc bắt đầu cửa sổ 24 giờ ảnh hưởng:

- Acceptance criteria.
- Boundary test.
- Tính toán trạng thái.
- Thông báo trên UI.
- Báo cáo audit.

Hãy ưu tiên câu hỏi có nhiều phụ thuộc để giảm làm lại.

## 11. Mẫu tài liệu clarification

Có thể dùng một mẫu chung để lưu câu hỏi và kết quả quyết định.

~~~text
SPECIFICATION REVIEW / CLARIFICATION

Feature:
Specification title/version:
Requirement ID:
Reviewer:
Review date:

Issue ID:
Issue type: MISSING / AMBIGUOUS / CONTRADICTORY
Priority: P0 / P1 / P2 / P3

Source text:
Observed scenario:
What is known:
What is unknown:
Possible interpretations:
Impact if misunderstood:

Clarification question:
Decision owner:
Decision due date:

Decision:
Decision source/link:
Confirmed by:
Confirmed date:

Updated acceptance criteria:
Affected test cases:
Affected implementation/API/data:
Remaining assumptions:
Status: OPEN / ANSWERED / DEFERRED / REJECTED
~~~

### 11.1. Một issue nên tập trung vào một quyết định

Nếu một đoạn đặc tả có năm khoảng trống độc lập, nên tạo các issue liên kết thay vì một ticket quá lớn. Người trả lời có thể xử lý từng quyết định và nhóm có thể theo dõi phần nào còn mở.

### 11.2. Gắn nguồn có thẩm quyền

Khi có nhiều tài liệu, ghi:

- Tên và version tài liệu.
- Requirement ID hoặc đường dẫn.
- Người có quyền quyết định.
- Quyết định mới có thay thế quy tắc cũ không.
- Thời điểm có hiệu lực.

Không dùng một tin nhắn trao đổi không chính thức làm nguồn duy nhất nếu quyết định cần được ghi vào đặc tả chính thức.

## 12. Từ câu trả lời đến test case

Sau khi câu hỏi được trả lời, cần chuyển kết quả thành testable rules.

### 12.1. Cập nhật nguồn đặc tả

Ghi quy tắc mới hoặc sửa quy tắc cũ, đánh version và liên kết clarification. Nếu quyết định thay đổi phạm vi, cập nhật các tài liệu liên quan.

### 12.2. Tạo acceptance criteria

Mỗi tiêu chí cần:

- Actor và quyền.
- Precondition.
- Action/event.
- Expected result.
- State transition.
- Side effect.
- Boundary hoặc ngoại lệ liên quan.

### 12.3. Sinh test case từ decision table

Sau khi decision table hoàn chỉnh:

1. Mỗi rule khác biệt về kết quả cần có test đại diện.
2. Bảo đảm có test cho điều kiện bị từ chối.
3. Kiểm tra các giá trị biên của điều kiện số/thời gian.
4. Kiểm tra side effect và trạng thái cuối.
5. Kiểm tra request lặp hoặc concurrency nếu có rủi ro.
6. Ghi traceability từ test tới requirement/decision.

### 12.4. Xác minh expected độc lập

Không lấy output của implementation làm expected duy nhất. Expected cần dựa trên quyết định nghiệp vụ đã xác nhận, công thức độc lập hoặc contract chính thức. Nếu test chỉ lặp lại cùng logic với code, nó có thể lặp lại cùng sai lầm.

## 13. Các sai lầm thường gặp khi review đặc tả

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đọc happy path | Bỏ sót từ chối và trạng thái hiếm | Rà actor, state, error và side effect |
| Tự điền quy tắc còn thiếu | Tester và developer có thể hiểu khác nhau | Đặt câu hỏi và ghi assumption |
| Chấp nhận từ mơ hồ | Expected không đo được | Yêu cầu ngưỡng hoặc định nghĩa quan sát |
| Không tìm xung đột giữa hai rule | Hệ thống có thể đưa ra hai kết quả | Dùng decision table và kiểm tra precedence |
| Hỏi quá rộng | Chủ sở hữu khó trả lời | Đưa tình huống và lựa chọn cụ thể |
| Hỏi theo hướng dẫn dắt | Nhận câu trả lời xác nhận giả định của reviewer | Dùng câu hỏi trung lập |
| Chỉ ghi câu trả lời trong chat | Quyết định không truy vết được | Cập nhật nguồn đặc tả và acceptance criteria |
| Dùng ví dụ làm quy tắc tổng quát | Bỏ sót miền dữ liệu | Tách rule, example và exception |
| Bỏ qua boundary | Lỗi tại đúng ngưỡng | Kiểm tra ngay dưới, tại và ngay trên ngưỡng |
| Gộp nhiều câu hỏi vào một ticket | Khó biết quyết định nào còn mở | Tách issue theo quyết định |
| Đánh dấu assumption là confirmed | Test dựa trên chính sách chưa được duyệt | Gắn trạng thái và owner rõ ràng |
| Viết acceptance criteria không quan sát được | Không thể xác định PASS/FAIL | Nêu response, state và side effect cụ thể |

## 14. Checklist rà soát đặc tả

### Phạm vi và actor

- [ ] Mục tiêu và phạm vi được xác định.
- [ ] Các actor và vai trò liên quan được liệt kê.
- [ ] Quyền sở hữu, tenant và authorization rõ ràng.
- [ ] Các actor ngoài luồng chính được xem xét.

### Điều kiện và trạng thái

- [ ] Precondition được nêu.
- [ ] Trạng thái đầu vào và trạng thái cuối được xác định.
- [ ] Điều kiện cho phép và từ chối được mô tả.
- [ ] Ngoại lệ và thứ tự ưu tiên không mâu thuẫn.
- [ ] Request lặp và thao tác đồng thời được xem xét.

### Dữ liệu và thời gian

- [ ] Trường bắt buộc, kiểu và miền hợp lệ được xác định.
- [ ] Min/max và giá trị biên được làm rõ.
- [ ] Mốc thời gian, timezone và quy tắc bao gồm biên được nêu.
- [ ] Quy tắc làm tròn, tiền tệ và đơn vị được xác định nếu liên quan.

### Kết quả và side effect

- [ ] Expected result quan sát được.
- [ ] Error code và thông báo phù hợp được mô tả.
- [ ] Side effect và trạng thái bất đồng bộ được nêu.
- [ ] Retry, timeout và partial failure được xem xét.
- [ ] Audit hoặc trace được xác định nếu cần.

### Quản lý quyết định

- [ ] Câu hỏi có owner và deadline.
- [ ] Assumption được đánh dấu chưa xác nhận.
- [ ] Quyết định có nguồn và version.
- [ ] Acceptance criteria và test case được cập nhật sau khi xác nhận.
- [ ] Rủi ro còn mở được ghi lại.

## 15. Bài tập vận dụng

### Bài tập 1 — Tìm điều kiện mơ hồ

**Đặc tả:** “Người dùng có thể tải lên tệp lớn nếu tài khoản đủ điều kiện.”

Hãy nêu ít nhất năm điểm cần làm rõ.

**Gợi ý đáp án:**

- “Tệp lớn” là kích thước bao nhiêu?
- Đơn vị là byte, KiB hay MiB?
- Tài khoản đủ điều kiện dựa trên gói dịch vụ, trạng thái thanh toán hay quyền?
- Có giới hạn loại file và MIME type không?
- Tải nhiều file cùng lúc có tính tổng dung lượng không?
- Khi vượt giới hạn, hệ thống trả lỗi gì và có lưu file một phần không?
- Có giới hạn theo người dùng, tenant hay ngày không?

### Bài tập 2 — Tìm mâu thuẫn

**Đặc tả A:** “Mọi người dùng đã xác thực đều có thể xem hồ sơ.”  
**Đặc tả B:** “Hồ sơ nhân sự chỉ được xem bởi nhân viên thuộc phòng nhân sự.”

Hãy mô tả xung đột và câu hỏi cần gửi.

**Gợi ý đáp án:**

Hai rule có thể xung đột với hồ sơ nhân sự. Cần xác định rule B là ngoại lệ ưu tiên, phân loại hồ sơ theo mức độ nhạy cảm, và vai trò nào được xem từng loại. Không nên tự kết luận “đã xác thực” đồng nghĩa có quyền đọc mọi hồ sơ.

### Bài tập 3 — Boundary analysis

**Đặc tả:** “Giao dịch được miễn phí khi giá trị đạt 1.000.000.”

Hãy liệt kê test value và các câu hỏi cần làm rõ.

**Gợi ý đáp án:**

- 999.999.
- 1.000.000.
- 1.000.001.

Cần xác nhận đơn vị tiền, tổng trước/sau phí hoặc giảm giá, cách làm tròn, điều kiện lớn hơn hay lớn hơn hoặc bằng, và giao dịch nhiều loại tiền.

### Bài tập 4 — Tạo decision table

**Đặc tả:** “Khách thành viên được giảm giá cho đơn trên 500.000. Mã giảm giá không áp dụng cùng ưu đãi khác.”

Hãy xác định điều kiện và các tổ hợp cần làm rõ.

**Gợi ý đáp án:**

Điều kiện: thành viên, tổng đơn, mã giảm giá có hiệu lực, có ưu đãi khác. Cần hỏi “trên 500.000” có loại trừ đúng 500.000 không; tổng được tính trước hay sau phí; nếu khách thành viên nhập mã thì ưu đãi thành viên hay mã được ưu tiên; “ưu đãi khác” gồm voucher vận chuyển hay điểm thưởng không. Decision table cần để trống kết quả ở các tổ hợp chưa được xác nhận.

### Bài tập 5 — Ưu tiên clarification

**Tình huống:** Có ba câu hỏi:

1. Ai có quyền hoàn tiền cho giao dịch đã quyết toán?
2. Nhãn nút có dùng “Lưu” hay “Lưu thay đổi”?
3. Cửa sổ dùng thử kết thúc vào thời điểm nào và timezone nào?

Hãy đề xuất thứ tự ưu tiên và giải thích.

**Gợi ý đáp án:**

1. Quyền hoàn tiền thường P0 vì liên quan tiền và quyền truy cập.
2. Mốc kết thúc dùng thử thường P1 hoặc P0 tùy tác động đến thanh toán/khóa dịch vụ; cần làm rõ timezone và biên.
3. Nhãn nút thường P2/P3 nếu không gây hiểu nhầm nghiêm trọng hoặc rủi ro accessibility.

Thứ tự cuối cùng phải dựa trên tác động và bối cảnh sản phẩm, không chỉ theo ví dụ.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Điều kiện còn thiếu khác điều kiện mơ hồ thế nào?  
**Đáp án:** Điều kiện còn thiếu chưa được mô tả; điều kiện mơ hồ đã được nêu nhưng có nhiều cách hiểu hợp lý.

**Câu 2.** Khi nào hai quy tắc được xem là mâu thuẫn?  
**Đáp án:** Khi cùng một tình huống có thể khớp cả hai nhưng chúng đưa ra kết quả không tương thích hoặc không nêu quy tắc ưu tiên.

**Câu 3.** Vì sao nên dùng decision table?  
**Đáp án:** Nó làm lộ các tổ hợp điều kiện, kết quả chưa xác định, rule trùng và xung đột.

**Câu 4.** Boundary analysis nên kiểm tra những giá trị nào quanh ngưỡng?  
**Đáp án:** Thường là ngay dưới, đúng tại và ngay trên ngưỡng, sau khi quy tắc biên đã được xác nhận.

**Câu 5.** Assumption có phải requirement không?  
**Đáp án:** Không. Nó là cách hiểu tạm thời và phải được đánh dấu, có owner xác nhận trước khi trở thành quy tắc chính thức.

**Câu 6.** Acceptance criteria tốt cần có gì?  
**Đáp án:** Actor, precondition, action, expected result và các trạng thái/side effect quan trọng có thể quan sát.

**Câu 7.** Vì sao cần ưu tiên clarification?  
**Đáp án:** Một số khoảng trống có thể gây mất tiền, sai quyền hoặc chặn thiết kế; giải quyết chúng sớm giảm rủi ro và làm lại.

## Ghi nhớ

Rà soát đặc tả là hoạt động tìm ra những điều chưa được nói, những từ có nhiều cách hiểu và những quy tắc có thể dẫn đến kết quả trái nhau. Hãy đọc theo actor, quyền, trạng thái, dữ liệu, thời gian, kết quả và side effect; dùng câu hỏi trung lập để làm rõ từng quyết định; ghi assumption với trạng thái và người xác nhận.

Decision table giúp nhìn thấy tổ hợp điều kiện chưa có kết quả hoặc có rule xung đột. Boundary analysis giúp kiểm tra vùng chuyển tiếp ngay dưới, tại và trên ngưỡng. Sau khi chủ sở hữu xác nhận, chuyển quyết định thành acceptance criteria quan sát được và test case có expected rõ ràng. Ưu tiên câu hỏi theo tác động, khả năng xảy ra và mức bất định; không biến giả định thành chính sách, không dùng ví dụ thay cho quy tắc tổng quát và không tự giải quyết mâu thuẫn nghiệp vụ. Một đặc tả đủ rõ giúp tester thiết kế test đúng, developer triển khai nhất quán và nhóm cùng hiểu thế nào là hành vi được chấp nhận.
