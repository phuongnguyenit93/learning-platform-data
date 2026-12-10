# Tìm mâu thuẫn, thiếu quy tắc và thứ tự ưu tiên chưa rõ

Một bảng quyết định có thể trông đầy đủ nhưng vẫn dẫn đến hành vi không xác định. Một tổ hợp điều kiện có thể không khớp quy tắc nào; hai quy tắc có thể cùng khớp nhưng yêu cầu các hành động khác nhau; hoặc bảng có thể ghi nhiều hành động mà không nói hành động nào được ưu tiên. Những vấn đề này thường xuất hiện khi yêu cầu được bổ sung qua nhiều lần trao đổi, khi các chính sách nằm ở nhiều tài liệu hoặc khi bảng được rút gọn mà không kiểm tra lại.

Trước khi dùng bảng quyết định làm cơ sở sinh test case, cần kiểm tra ít nhất bốn thuộc tính: **đầy đủ**, **không mâu thuẫn**, **xác định được kết quả** và **có căn cứ truy vết**. Một bảng tốt phải cho biết mọi tổ hợp hợp lệ trong phạm vi được xử lý ra sao, những tổ hợp không thể xảy ra có lý do rõ ràng, và cách giải quyết khi nhiều quy tắc cùng khớp.

Bài học này tập trung vào việc rà soát bảng quyết định để tìm quy tắc còn thiếu, quy tắc trùng hoặc chồng lấn, hành động mâu thuẫn và thứ tự ưu tiên chưa được xác nhận. Sau khi tìm thấy vấn đề, người thiết kế phải biến nó thành câu hỏi cụ thể cho chủ sở hữu nghiệp vụ và tạo test case để bảo vệ quyết định đã được xác nhận.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Kiểm tra tính đầy đủ và tính loại trừ lẫn nhau của các quy tắc trong bảng quyết định.
- Phân biệt tổ hợp chưa có quy tắc với tổ hợp không thể xảy ra và điều kiện không quan tâm.
- Phát hiện quy tắc trùng, chồng lấn, mâu thuẫn và hành động không xác định.
- Nhận diện thứ tự ưu tiên ngầm hoặc khác nhau giữa các nguồn.
- Đánh giá các chính sách giải quyết nhiều quy tắc cùng khớp.
- Xác định câu hỏi cần chủ sở hữu nghiệp vụ quyết định thay vì tự suy đoán.
- Sửa mô hình sau khi quy tắc được xác nhận và kiểm tra lại toàn bộ tổ hợp.
- Tạo test case cho khoảng trống, xung đột, ưu tiên và các hành động bị cấm.
- Duy trì truy vết từ nguồn nghiệp vụ đến quy tắc và test case.

## 1. Bốn thuộc tính cần có của bảng quyết định

Một bảng quyết định mô tả điều kiện và hành động cho một phạm vi quyết định xác định. Trước khi kiểm tra từng cột, hãy xác nhận bảng đáp ứng các thuộc tính sau:

| Thuộc tính | Câu hỏi kiểm tra | Dấu hiệu có vấn đề |
|---|---|---|
| Đầy đủ (completeness) | Mọi tổ hợp hợp lệ trong phạm vi có được xử lý không? | Có tổ hợp không khớp quy tắc nào |
| Không chồng lấn ngoài ý muốn (mutual exclusivity) | Một tổ hợp có khớp nhiều quy tắc không? | Nhiều cột cùng áp dụng cho một đầu vào |
| Xác định (determinism) | Mỗi tổ hợp có một kết quả rõ ràng theo chính sách không? | Hai quy tắc đưa ra hành động trái ngược hoặc không rõ thứ tự |
| Truy vết (traceability) | Mỗi điều kiện và hành động dựa trên nguồn nào? | Không biết ai xác nhận quy tắc hoặc căn cứ ở đâu |

Không phải mọi bảng đều phải loại trừ hoàn toàn các quy tắc. Một số hệ thống cố ý cho phép nhiều quy tắc cùng khớp để kết hợp hành động, cộng dồn ưu đãi hoặc áp dụng chính sách ưu tiên. Khi đó, cơ chế kết hợp phải được mô tả rõ. Vấn đề là chồng lấn không có chủ đích hoặc không có cách giải quyết đã được xác nhận.

### 1.1. Xác định phạm vi trước khi đếm tổ hợp

Số tổ hợp chỉ có ý nghĩa khi biết chính xác phạm vi quyết định. Ghi rõ:

- Sự kiện hoặc thao tác làm phát sinh quyết định.
- Đối tượng được xét và trạng thái ban đầu.
- Các điều kiện được đưa vào bảng.
- Miền giá trị của từng điều kiện.
- Các điều kiện nằm ngoài phạm vi và được kiểm tra ở bước khác.
- Hành động hoặc kết quả mà bảng chịu trách nhiệm xác định.

Ví dụ, bảng ghi danh có thể giả định người dùng đã xác thực và khóa học tồn tại. Nếu xác thực được kiểm tra ở một lớp khác, không cần đưa điều kiện đăng nhập vào mọi quy tắc của bảng này. Tuy nhiên, giả định đó phải được ghi rõ để tránh hiểu nhầm rằng bảng đã bao phủ phân quyền.

### 1.2. Tính số tổ hợp lý thuyết

Nếu bảng có n điều kiện nhị phân độc lập, số tổ hợp lý thuyết tối đa là:

\[
N = 2^n
\]

Nếu các điều kiện có số lượng giá trị khác nhau, số tổ hợp tối đa là tích số giá trị của từng điều kiện. Ví dụ, ba điều kiện nhị phân và một điều kiện có ba giá trị tạo ra:

\[
N = 2 \times 2 \times 2 \times 3 = 24
\]

Đây là số tổ hợp về mặt toán học. Một số tổ hợp có thể không thể xảy ra do ràng buộc nghiệp vụ; một số có thể bị loại khỏi phạm vi; nhưng không được tự loại chúng chỉ vì khó tạo dữ liệu hoặc chưa từng xuất hiện.

## 2. Phân biệt khoảng trống, tổ hợp không thể xảy ra và điều kiện không quan tâm

Ba trường hợp này thường bị nhầm lẫn nhưng có ý nghĩa khác nhau.

| Trường hợp | Ý nghĩa | Cách xử lý |
|---|---|---|
| Thiếu quy tắc (missing rule) | Có tổ hợp hợp lệ nhưng không có quy tắc xác định kết quả | Bổ sung quy tắc sau khi chủ sở hữu nghiệp vụ xác nhận |
| Tổ hợp không thể xảy ra (impossible combination) | Tổ hợp vi phạm một ràng buộc đã được xác nhận | Ghi lý do loại trừ và bảo đảm hệ thống không thể tạo trạng thái đó trong phạm vi |
| Không quan tâm (don't care) | Giá trị của một điều kiện không làm thay đổi hành động của quy tắc đang xét | Dùng ký hiệu phù hợp sau khi chứng minh hai giá trị cho cùng kết quả |

### 2.1. Thiếu quy tắc

Một tổ hợp bị bỏ sót khi không cột nào trong bảng khớp với các giá trị điều kiện đó. Ví dụ, nếu bảng chỉ mô tả người dùng hợp lệ và người dùng bị khóa, nhưng không nói tài khoản đang chờ xác minh được xử lý ra sao, trạng thái chờ xác minh có thể là một khoảng trống.

Khoảng trống không đồng nghĩa với hệ thống sẽ từ chối an toàn. Hệ thống có thể rơi vào nhánh mặc định, bỏ qua kiểm tra hoặc thực hiện hành động không mong muốn. Cần xác định kết quả mong đợi trước khi tạo test case chính thức.

### 2.2. Tổ hợp không thể xảy ra

Ví dụ, một bản ghi không thể đồng thời ở trạng thái Đã hủy và Đang chờ xác nhận nếu mô hình trạng thái quy định hai trạng thái loại trừ nhau. Tổ hợp này có thể được đánh dấu không áp dụng, nhưng phải có căn cứ từ mô hình hoặc bất biến đã xác nhận.

Nếu một tổ hợp chỉ “khó xảy ra” hoặc “hiện chưa thấy trong dữ liệu”, chưa đủ lý do để loại bỏ. Cần phân biệt ràng buộc nghiệp vụ với giới hạn của dữ liệu thử hiện tại.

### 2.3. Điều kiện không quan tâm

Ký hiệu dấu gạch ngang thường biểu thị điều kiện không ảnh hưởng đến hành động trong một quy tắc. Ví dụ, nếu đăng ký đã đóng thì kết quả từ chối không phụ thuộc vào số chỗ còn lại:

| Điều kiện | Quy tắc đăng ký đóng |
|---|---|
| Đăng ký đang mở? | N |
| Người học đủ điều kiện tiên quyết? | - |
| Còn chỗ? | - |
| Kết quả | Từ chối vì đăng ký đã đóng |

Ký hiệu này không phải là giá trị thiếu, dữ liệu null hoặc một tổ hợp chưa được phân tích. Nó chỉ hợp lệ khi mọi giá trị có thể của điều kiện đó đều dẫn đến cùng tập hành động trong quy tắc đang xét. Nếu hệ thống phải trả thêm lý do khi một điều kiện khác không đạt, điều kiện đó có thể không còn là không quan tâm đối với toàn bộ đầu ra.

## 3. Nhận diện các dạng mâu thuẫn

Mâu thuẫn có thể xuất hiện ở điều kiện, hành động, phạm vi hoặc nguồn quy định. Một số dạng thường gặp:

| Dạng vấn đề | Biểu hiện | Ví dụ |
|---|---|---|
| Cùng đầu vào, khác hành động | Hai quy tắc khớp cùng tổ hợp nhưng một quy tắc chấp nhận, quy tắc kia từ chối | Một quy tắc cho vào danh sách chờ, quy tắc khác từ chối vì thiếu điều kiện tiên quyết |
| Hành động loại trừ nhau | Một cột yêu cầu tạo giao dịch, cột khác yêu cầu không tạo giao dịch | Vừa xác nhận thanh toán vừa đánh dấu giao dịch bị từ chối |
| Điều kiện không nhất quán | Cùng khái niệm được định nghĩa khác nhau ở các quy tắc | Một tài liệu coi 60 điểm là đạt, tài liệu khác yêu cầu lớn hơn 60 |
| Phạm vi không nhất quán | Hai nguồn dùng thời điểm hoặc đối tượng khác nhau | Một quy tắc xét thời điểm gửi yêu cầu, quy tắc khác xét thời điểm xử lý |
| Hành động thiếu hoặc không đầy đủ | Có kết quả chính nhưng bỏ qua tác dụng phụ bắt buộc | Tạo ghi danh nhưng không cập nhật sức chứa |
| Thứ tự ngầm | Kết quả phụ thuộc thứ tự kiểm tra nhưng thứ tự không được mô tả | Nhánh đầu tiên khớp được thực hiện mà không có quy định ưu tiên |
| Mâu thuẫn giữa nguồn | Yêu cầu, hợp đồng API và mô hình đưa ra kết quả khác nhau | API cho phép trường null nhưng quy tắc nghiệp vụ yêu cầu trường bắt buộc |

Không phải mọi hành động khác nhau đều là mâu thuẫn. Một quy tắc có thể tạo bản ghi nghiệp vụ, quy tắc khác có thể ghi audit log. Cần xem các hành động có thể cùng xảy ra hay không và hợp đồng có cho phép kết hợp không.

### 3.1. Kiểm tra hành động theo từng tổ hợp

Với mỗi tổ hợp, hãy lập danh sách toàn bộ hành động được yêu cầu. Sau đó phân loại:

- **Tương thích:** có thể cùng xảy ra và cùng phục vụ kết quả nghiệp vụ.
- **Bổ sung:** một hành động là tác dụng phụ bắt buộc của hành động khác.
- **Loại trừ:** hai hành động không thể cùng xảy ra theo hợp đồng.
- **Chưa rõ:** nguồn không nói hai hành động có thể kết hợp hay không.

Ví dụ, “trả lỗi CAPACITY_REACHED” và “ghi audit record từ chối” tương thích. “Tạo ghi danh Đã xác nhận” và “không tạo ghi danh” loại trừ nhau. “Gửi email xác nhận” và “đưa vào danh sách chờ” cần được xác định theo chính sách thông báo, không tự suy ra.

## 4. Phát hiện quy tắc trùng và chồng lấn

Hai quy tắc có thể trùng hoặc chồng lấn theo nhiều cách:

- **Trùng hoàn toàn:** cùng điều kiện và cùng hành động.
- **Chồng lấn tương đương:** cùng khớp một số tổ hợp và yêu cầu cùng hành động.
- **Chồng lấn mâu thuẫn:** cùng khớp ít nhất một tổ hợp nhưng yêu cầu hành động khác nhau.
- **Bao hàm:** một quy tắc tổng quát khớp mọi tổ hợp của một quy tắc cụ thể.

Ví dụ:

| Điều kiện | R1 | R2 |
|---|---:|---:|
| Đăng ký đang mở | Y | Y |
| Đủ điều kiện tiên quyết | Y | - |
| Còn chỗ | N | N |
| Danh sách chờ bật | Y | Y |
| Hành động | Thêm danh sách chờ | Từ chối |

R2 bao hàm tổ hợp của R1 nhưng yêu cầu hành động khác. Với đầu vào khớp R1, cả hai quy tắc cùng áp dụng. Đây là chồng lấn mâu thuẫn nếu không có cơ chế ưu tiên hoặc kết hợp hành động được xác nhận.

### 4.1. Quy tắc trùng hoàn toàn

Nếu hai cột có cùng giá trị điều kiện và cùng hành động, có thể là dữ liệu nhập lặp hoặc một quy tắc bị tách không cần thiết. Trước khi gộp, kiểm tra:

- Hai cột có nguồn hoặc mục đích khác nhau không?
- Có khác biệt về audit, thông báo hoặc tác dụng phụ không?
- Có yêu cầu báo cáo riêng theo hai quy tắc không?
- Có phiên bản hoặc phạm vi áp dụng khác nhau không?

Nếu thực sự giống nhau, có thể hợp nhất và giữ lại liên kết truy vết đến mọi nguồn liên quan. Không xóa quy tắc chỉ dựa vào việc hai dòng trông giống nhau.

### 4.2. Quy tắc tổng quát và quy tắc cụ thể

Một quy tắc dùng dấu gạch ngang có thể bao phủ nhiều tổ hợp hơn quy tắc cụ thể. Ví dụ:

- R1: đăng ký mở, người học chưa đủ điều kiện, bất kể số chỗ → từ chối.
- R2: đăng ký mở, người học chưa đủ điều kiện, hết chỗ và danh sách chờ bật → đưa vào danh sách chờ.

R2 là một trường hợp con của R1. Nếu cả hai đều có hiệu lực, cần biết quy tắc nào thắng hoặc hành động nào được kết hợp. Không giả định quy tắc cụ thể luôn có ưu tiên cao hơn nếu nguồn chưa xác nhận.

## 5. Thứ tự ưu tiên khi nhiều quy tắc cùng khớp

Khi có chồng lấn, hệ thống cần một cơ chế giải quyết rõ ràng. Một số mô hình phổ biến:

| Cơ chế | Cách hoạt động | Cần xác nhận |
|---|---|---|
| Ưu tiên tường minh (priority) | Mỗi quy tắc có mức ưu tiên; quy tắc ưu tiên cao hơn được chọn | Giá trị ưu tiên, cách xử lý khi bằng điểm |
| Quy tắc cụ thể thắng (specificity) | Quy tắc có điều kiện cụ thể hơn được chọn thay cho quy tắc tổng quát | Cách đo độ cụ thể và xử lý khi hai quy tắc ngang nhau |
| Khớp đầu tiên (first match) | Quy tắc đầu tiên trong thứ tự cấu hình được áp dụng | Thứ tự cấu hình có ổn định và được quản lý phiên bản không |
| Kết hợp hành động (combine) | Tất cả hành động tương thích của các quy tắc khớp được thực hiện | Hành động nào được phép kết hợp; xử lý hành động xung đột |
| Từ chối thắng (deny overrides) | Nếu có quy tắc từ chối khớp, kết quả cuối là từ chối | Có trả tất cả lý do hay chỉ lý do ưu tiên |
| Chấp nhận thắng (permit overrides) | Một quy tắc chấp nhận có thể thắng các quy tắc từ chối | Phạm vi áp dụng và rủi ro vượt qua kiểm soát |

Đây là các kiểu chính sách khác nhau, không phải thứ tự ưu tiên mặc định. Chọn cơ chế nào là quyết định nghiệp vụ hoặc kiến trúc cần được ghi trong hợp đồng. Với hệ thống quyền truy cập, chẳng hạn, chính sách từ chối thắng có thể phù hợp; với chương trình khuyến mãi, có thể cho phép cộng dồn một số ưu đãi nhưng cấm cộng dồn các ưu đãi khác.

### 5.1. Ưu tiên theo thứ tự không được ngầm định

Nếu hệ thống dùng first match, thứ tự các quy tắc là một phần của đặc tả. Đổi vị trí hai quy tắc có thể đổi kết quả dù điều kiện không thay đổi. Vì vậy:

- Ghi thứ tự hoặc mức ưu tiên thành trường rõ ràng.
- Không dựa vào thứ tự hiển thị trong tài liệu nếu hợp đồng không nói thứ tự đó có hiệu lực.
- Kiểm tra thay đổi cấu hình và thứ tự sau khi cập nhật.
- Tạo test cho trường hợp nhiều quy tắc cùng khớp.

### 5.2. Ưu tiên theo độ cụ thể cần định nghĩa

Quy tắc “cụ thể hơn” không phải lúc nào cũng hiển nhiên. Một quy tắc có nhiều điều kiện hơn chưa chắc phản ánh mức ưu tiên nghiệp vụ cao hơn. Ví dụ, quy tắc theo nhóm người dùng có thể cụ thể hơn quy tắc theo trạng thái thanh toán, nhưng nhóm nào phải thắng phụ thuộc chính sách.

Nếu dùng specificity, cần xác định tiêu chí cụ thể, ví dụ thứ tự ưu tiên theo loại quy tắc, mức độ khớp hoặc cấu trúc phân cấp. Không để người triển khai tự chọn cách hiểu.

### 5.3. Kết hợp nhiều hành động

Nếu chính sách cho phép nhiều quy tắc cùng khớp và kết hợp hành động, hãy kiểm tra:

- Hành động có tương thích và có thể thực hiện đồng thời không?
- Có hành động nào phải chạy trước?
- Nếu một hành động thất bại, hành động khác có phải rollback hoặc bù trừ không?
- Có thể tạo thông báo hoặc giao dịch trùng không?
- Kết quả cuối được ghi nhận ở đâu?

Ví dụ, một người học có thể được giảm giá theo tư cách thành viên và theo mã khuyến mãi. Nếu hai ưu đãi được cộng dồn, cần quy định thứ tự tính, mức giảm tối đa và cách làm tròn. Nếu không được cộng dồn, cần xác định ưu đãi nào được chọn và lý do.

## 6. Quy trình rà soát bảng quyết định

Sử dụng quy trình sau trước khi biến bảng thành bộ test case:

1. **Xác nhận phạm vi và nguồn.** Ghi yêu cầu, phiên bản, chủ sở hữu, tác nhân, đối tượng và thời điểm ra quyết định.
2. **Chuẩn hóa điều kiện.** Mỗi điều kiện phải có định nghĩa, miền giá trị và thời điểm đánh giá rõ ràng.
3. **Chuẩn hóa hành động.** Phân biệt kết quả chính, tác dụng phụ bắt buộc và hành động bị cấm.
4. **Tính số tổ hợp lý thuyết.** Xác định số tổ hợp tối đa trong phạm vi.
5. **Liệt kê tổ hợp hợp lệ.** Dùng ràng buộc đã xác nhận để loại tổ hợp không thể xảy ra; ghi căn cứ cho từng loại trừ.
6. **Kiểm tra khoảng trống.** Tìm tổ hợp hợp lệ không khớp quy tắc nào.
7. **Kiểm tra chồng lấn.** Tìm tổ hợp khớp nhiều quy tắc và so sánh tập hành động.
8. **Kiểm tra trùng và bao hàm.** Tìm quy tắc giống nhau hoặc quy tắc tổng quát bao phủ quy tắc cụ thể.
9. **Kiểm tra ưu tiên.** Xác định chính sách khi nhiều quy tắc khớp; ghi các trường hợp còn mơ hồ.
10. **Đối chiếu nguồn.** So sánh bảng với yêu cầu, hợp đồng, mô hình trạng thái và tiêu chí chấp nhận.
11. **Làm rõ và sửa mô hình.** Chỉ sửa hành động hoặc ưu tiên sau khi người có thẩm quyền xác nhận.
12. **Sinh test và rà soát lại.** Tạo test cho quy tắc bình thường, khoảng trống đã được giải quyết, xung đột, ưu tiên và tác dụng phụ.

Không bỏ qua bước kiểm tra lại sau khi sửa. Một quy tắc mới có thể lấp khoảng trống nhưng tạo ra chồng lấn với quy tắc khác.

## 7. Ví dụ xuyên suốt: rà soát bảng quyết định ghi danh khóa học

Giả sử nền tảng học trực tuyến quyết định kết quả ghi danh dựa trên bốn điều kiện:

| Mã | Điều kiện | Giá trị |
|---|---|---|
| C1 | Thời gian đăng ký đang mở? | Y / N |
| C2 | Người học đã hoàn thành môn tiên quyết? | Y / N |
| C3 | Khóa học còn chỗ? | Y / N |
| C4 | Khóa học cho phép danh sách chờ? | Y / N |

Phạm vi ví dụ giả định người dùng đã xác thực, khóa học tồn tại và dữ liệu đầu vào hợp lệ. Bảng chỉ quyết định một kết quả chính cho yêu cầu ghi danh. Audit log được xử lý theo quy tắc riêng và không được xem là hành động ghi danh.

Các hành động có thể có:

- A1: Tạo bản ghi ghi danh ở trạng thái Đã ghi danh.
- A2: Tạo một mục trong danh sách chờ.
- A3: Từ chối vì đăng ký đã đóng.
- A4: Từ chối vì chưa hoàn thành môn tiên quyết.
- A5: Từ chối vì khóa học đã đủ chỗ và không có danh sách chờ.

### 7.1. Bảng nháp có vấn đề

Nhóm ban đầu tạo bảng sau:

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| C1: Đăng ký đang mở | Y | Y | Y | N | Y | Y | Y |
| C2: Đủ điều kiện tiên quyết | Y | Y | Y | - | N | N | - |
| C3: Còn chỗ | Y | N | N | - | Y | N | N |
| C4: Danh sách chờ bật | - | Y | N | - | - | Y | Y |
| **A1: Tạo ghi danh** | Y | N | N | N | N | N | N |
| **A2: Tạo mục danh sách chờ** | N | Y | N | N | N | N | Y |
| **A3: Từ chối vì đăng ký đóng** | N | N | N | Y | N | N | N |
| **A4: Từ chối vì thiếu tiên quyết** | N | N | N | N | Y | Y | N |
| **A5: Từ chối vì đủ chỗ** | N | N | Y | N | N | N | N |

Bảng nháp này có ba vấn đề cần xử lý.

### 7.2. Vấn đề 1: thiếu quy tắc

Xét tổ hợp:

- C1 = Y: đăng ký đang mở.
- C2 = N: người học chưa hoàn thành môn tiên quyết.
- C3 = N: khóa học hết chỗ.
- C4 = N: danh sách chờ tắt.

Tổ hợp này không khớp R1 đến R7. Không thể kết luận hệ thống sẽ tự động từ chối chỉ vì hành động đó có vẻ hợp lý. Cần xác nhận quy tắc: khi người học chưa đủ điều kiện và khóa học cũng hết chỗ, lý do nào là kết quả chính? Nếu hệ thống chỉ trả một lý do, có thể cần thứ tự ưu tiên. Nếu hệ thống trả tất cả lý do, hành động đầu ra phải cho phép nhiều lý do.

### 7.3. Vấn đề 2: hai quy tắc chồng lấn và mâu thuẫn

Xét tổ hợp C1 = Y, C2 = N, C3 = N, C4 = Y:

- R6 khớp và yêu cầu A4: từ chối vì thiếu môn tiên quyết.
- R7 cũng khớp và yêu cầu A2: tạo mục danh sách chờ.

Hai hành động này có thể xung đột theo chính sách ghi danh. Người học chưa đủ điều kiện có được vào danh sách chờ hay không? Nếu không, R6 phải thắng; nếu có, quy tắc R7 phải được giới hạn hoặc hành động từ chối tiên quyết cần thay đổi. Không tự quyết định chỉ dựa trên việc R6 có nhiều điều kiện cụ thể hơn.

### 7.4. Vấn đề 3: thứ tự ưu tiên chưa rõ

R4 dùng C1 = N và bỏ qua các điều kiện còn lại. Điều đó hàm ý đăng ký đã đóng sẽ quyết định kết quả trước mọi điều kiện khác. Tuy nhiên, bảng chưa ghi rõ đây là chính sách ưu tiên hay chỉ là cách rút gọn.

Nếu hệ thống phải trả tất cả lý do từ chối, người học vừa thiếu tiên quyết vừa gửi yêu cầu sau khi đóng đăng ký có thể nhận hai lý do. Nếu hệ thống chỉ trả một lý do, cần biết lý do nào đứng trước. Phải xác nhận hành vi trước khi coi dấu gạch ngang là không quan tâm.

### 7.5. Làm rõ chính sách với chủ sở hữu nghiệp vụ

Trong ví dụ, chủ sở hữu sản phẩm xác nhận:

1. Đăng ký đã đóng luôn là lý do từ chối chính; các điều kiện khác không làm thay đổi kết quả quyết định ghi danh.
2. Người học chưa hoàn thành môn tiên quyết không được ghi danh hoặc vào danh sách chờ.
3. Chỉ người học đủ điều kiện mới được đưa vào danh sách chờ khi hết chỗ và chính sách danh sách chờ đang bật.
4. Khi còn chỗ và người học đủ điều kiện, tạo ghi danh.
5. Khi hết chỗ, người học đủ điều kiện nhưng danh sách chờ tắt, từ chối vì đủ chỗ.

Đây là quyết định giả định cho ví dụ học tập. Trong dự án thật, phải ghi người xác nhận, nguồn và phiên bản chính sách.

### 7.6. Bảng sau khi sửa

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| C1: Đăng ký đang mở | N | Y | Y | Y | Y |
| C2: Đủ điều kiện tiên quyết | - | N | Y | Y | Y |
| C3: Còn chỗ | - | - | Y | N | N |
| C4: Danh sách chờ bật | - | - | - | Y | N |
| **A1: Tạo ghi danh** | N | N | Y | N | N |
| **A2: Tạo mục danh sách chờ** | N | N | N | Y | N |
| **A3: Từ chối vì đăng ký đóng** | Y | N | N | N | N |
| **A4: Từ chối vì thiếu tiên quyết** | N | Y | N | N | N |
| **A5: Từ chối vì đủ chỗ** | N | N | N | N | Y |

Bảng sau khi sửa có các quy tắc không chồng lấn và bao phủ mọi tổ hợp nhị phân trong phạm vi:

- C1 = N: R1 áp dụng cho mọi giá trị C2, C3 và C4.
- C1 = Y, C2 = N: R2 áp dụng cho mọi giá trị C3 và C4.
- C1 = Y, C2 = Y, C3 = Y: R3 áp dụng cho cả hai giá trị C4.
- C1 = Y, C2 = Y, C3 = N, C4 = Y: R4 áp dụng.
- C1 = Y, C2 = Y, C3 = N, C4 = N: R5 áp dụng.

Với bốn điều kiện nhị phân, có 2^4 = 16 tổ hợp. R1 bao phủ 8 tổ hợp, R2 bao phủ 4, R3 bao phủ 2, R4 bao phủ 1 và R5 bao phủ 1. Tổng là 16. Mỗi tổ hợp trong phạm vi khớp đúng một quy tắc.

Việc dùng dấu gạch ngang trong R1, R2 và R3 là có chủ đích: chính sách đã xác nhận các điều kiện còn lại không làm thay đổi hành động của quy tắc tương ứng.

## 8. Sinh test case để xác minh khoảng trống, chồng lấn và ưu tiên

Sau khi bảng được xác nhận, cần có test case cho từng quy tắc và các tình huống từng gây vấn đề. Không chỉ kiểm tra các cột đã sửa; cần giữ lại dữ liệu chứng minh lỗi trước đây không tái xuất hiện.

| Mã test | Tổ hợp điều kiện | Quy tắc mong đợi | Kết quả cần xác minh |
|---|---|---|---|
| TC-DEC-001 | N, Y, Y, Y | R1 | Từ chối vì đăng ký đóng; không tạo ghi danh hoặc mục danh sách chờ |
| TC-DEC-002 | Y, N, N, Y | R2 | Từ chối vì thiếu tiên quyết; không tạo mục danh sách chờ |
| TC-DEC-003 | Y, N, N, N | R2 | Từ chối vì thiếu tiên quyết; xác minh tổ hợp từng bị thiếu trong bảng nháp |
| TC-DEC-004 | Y, Y, Y, N | R3 | Tạo đúng một ghi danh; C4 không ảnh hưởng khi còn chỗ |
| TC-DEC-005 | Y, Y, N, Y | R4 | Tạo đúng một mục danh sách chờ |
| TC-DEC-006 | Y, Y, N, N | R5 | Từ chối vì đủ chỗ; không tạo ghi danh hoặc danh sách chờ |

TC-DEC-002 xác minh quyết định từ chối tiên quyết thắng hành động danh sách chờ. TC-DEC-003 xác minh khoảng trống trước đây đã được xử lý. TC-DEC-001 xác minh ưu tiên đăng ký đóng dù các điều kiện còn lại đều đạt. TC-DEC-004 xác minh ký hiệu không quan tâm ở C4 là đúng với chính sách.

### 8.1. Kiểm tra hành động không được xảy ra

Với mỗi test, cần xác minh cả hành động phải xảy ra và hành động phải vắng mặt. Ví dụ, TC-DEC-002 không chỉ kiểm tra mã lỗi mà còn phải kiểm tra:

- Không có bản ghi ghi danh.
- Không có mục danh sách chờ.
- Sức chứa không thay đổi.
- Không phát sự kiện ghi danh thành công.
- Audit record từ chối được ghi nếu chính sách audit yêu cầu.

Các khẳng định này giúp phát hiện trường hợp hệ thống trả đúng lý do nhưng vẫn để lại tác dụng phụ từ quy tắc chồng lấn.

### 8.2. Kiểm tra thứ tự khi thứ tự có hiệu lực

Nếu hệ thống thực thi theo first match, tạo test cho cùng một tổ hợp nhưng thay đổi thứ tự cấu hình trong môi trường kiểm thử nếu cấu hình đó được phép thay đổi. Kết quả phải tuân theo thứ tự hoặc mức ưu tiên đã được đặc tả. Nếu thứ tự không được phép ảnh hưởng, bảng phải được thiết kế để các quy tắc không chồng lấn hoặc dùng cơ chế giải quyết rõ ràng khác.

Không kiểm tra thay đổi thứ tự cấu hình nếu hợp đồng không cho phép thay đổi hoặc nếu việc sửa cấu hình vượt phạm vi kiểm thử. Trong trường hợp đó, xác minh cấu hình có thứ tự đúng và kiểm tra các tổ hợp có thể khớp nhiều quy tắc.

## 9. Rà soát mâu thuẫn giữa nhiều nguồn

Bảng quyết định có thể nhất quán nội bộ nhưng vẫn trái với yêu cầu hoặc hợp đồng khác. Hãy đối chiếu:

| Nguồn | Nội dung cần so sánh |
|---|---|
| Yêu cầu nghiệp vụ | Điều kiện, ngưỡng, ngoại lệ và kết quả người dùng |
| Tiêu chí chấp nhận | Ví dụ cụ thể và cách xác định đạt |
| Đặc tả chức năng/API | Trường bắt buộc, mã lỗi, phản hồi và hành vi khi dữ liệu thiếu |
| Hợp đồng sự kiện | Sự kiện được phát, điều kiện phát và bảo đảm không phát trùng |
| Mô hình trạng thái | Trạng thái hợp lệ, chuyển đổi được phép và bất biến |
| Chính sách hoặc quy định | Thứ tự ưu tiên và trường hợp ngoại lệ |

Nếu hai nguồn mâu thuẫn, không tự coi tài liệu mới hơn là nguồn có hiệu lực nếu quy trình quản lý yêu cầu không quy định như vậy. Ghi rõ:

- Mã và phiên bản của hai nguồn.
- Câu hoặc quy tắc mâu thuẫn.
- Tổ hợp điều kiện bị ảnh hưởng.
- Hành vi khác nhau mà mỗi nguồn đang yêu cầu.
- Tác động đến test case và dữ liệu.
- Người có thẩm quyền cần xác nhận.

Sau khi có quyết định, cập nhật bảng, ví dụ, test case và ma trận truy vết đồng bộ. Nếu chưa có quyết định, đánh dấu câu hỏi còn mở và không dùng một giả định chưa phê duyệt làm oracle chính thức.

## 10. Kiểm tra bảng sau khi rút gọn

Rút gọn bảng bằng ký hiệu không quan tâm có thể làm bảng dễ đọc hơn nhưng cũng có thể che giấu khoảng trống hoặc xung đột. Sau mỗi lần gộp:

1. Khai triển quy tắc rút gọn thành các tổ hợp cụ thể.
2. So sánh tập hành động trước và sau khi gộp.
3. Kiểm tra các tổ hợp được bao phủ bởi quy tắc khác.
4. Kiểm tra xem có quy tắc tổng quát nào tạo chồng lấn mới không.
5. Xác nhận mọi hành động và lý do vẫn được giữ lại.
6. Chạy lại các test cho biên và tổ hợp bị ảnh hưởng.

Ví dụ, gộp hai quy tắc chỉ hợp lệ nếu cả hai giá trị của điều kiện bị bỏ qua đều dẫn đến cùng kết quả. Nếu một giá trị cần gửi thêm lý do hoặc tạo tác dụng phụ khác, không thể gộp chúng thành một quy tắc với dấu gạch ngang.

### 10.1. Không dùng ký hiệu không quan tâm để che khoảng trống

Nếu chưa biết hành động cho một giá trị điều kiện, không điền dấu gạch ngang để làm bảng trông đầy đủ. Ký hiệu này là khẳng định rằng giá trị đó không ảnh hưởng đến hành động. Khi chưa có bằng chứng hoặc quyết định, phải ghi câu hỏi mở.

Tương tự, không đánh dấu một tổ hợp là không thể xảy ra chỉ để giảm số cột. Cần có ràng buộc hoặc bất biến được xác nhận.

## 11. Ưu tiên kiểm thử theo mức độ ảnh hưởng

Khi bảng có nhiều quy tắc, không phải mọi vấn đề đều có cùng mức rủi ro. Ưu tiên rà soát và kiểm thử các tình huống có thể gây:

- Cấp quyền hoặc từ chối quyền sai.
- Thu tiền, hoàn tiền hoặc tính phí sai.
- Tạo dữ liệu trùng hoặc mất dữ liệu.
- Vượt sức chứa hoặc phá vỡ bất biến.
- Bỏ qua điều kiện bảo mật hoặc điều kiện đủ tiêu chuẩn.
- Chuyển trạng thái không hợp lệ.
- Gửi thông báo hoặc sự kiện gây tác động dây chuyền.

Một khoảng trống trong quy tắc cấp chứng chỉ có thể dẫn đến cấp sai quyền lợi. Một chồng lấn giữa điều kiện tiên quyết và danh sách chờ có thể cho phép người học chưa đủ điều kiện được ghi danh. Những vấn đề này cần được làm rõ trước khi phát hành, kể cả khi chúng hiếm gặp.

Có thể dùng điểm khả năng xảy ra và mức ảnh hưởng để xếp hạng, nhưng không để điểm tổng hợp che khuất mâu thuẫn nghiêm trọng về bảo mật, tài chính hoặc dữ liệu. Ghi lý do ưu tiên và rủi ro còn lại nếu một tổ hợp chưa thể kiểm thử.

## 12. Mẫu ghi nhận vấn đề của bảng quyết định

Khi phát hiện một vấn đề, hãy ghi nhận theo mẫu:

| Trường | Nội dung cần ghi |
|---|---|
| Mã vấn đề | Định danh duy nhất |
| Bảng / quyết định | Tên chức năng hoặc bảng đang rà soát |
| Tổ hợp điều kiện | Các giá trị cụ thể gây ra vấn đề |
| Loại vấn đề | Thiếu quy tắc, chồng lấn, mâu thuẫn, trùng, ưu tiên chưa rõ hoặc nguồn mâu thuẫn |
| Quy tắc liên quan | Mã các cột hoặc quy tắc đang khớp |
| Hành động khác nhau | Kết quả mà mỗi quy tắc đang yêu cầu |
| Căn cứ nguồn | Tài liệu, phiên bản, mục hoặc quyết định |
| Câu hỏi cần xác nhận | Câu hỏi cụ thể dành cho chủ sở hữu |
| Tác động kiểm thử | Test case, oracle hoặc dữ liệu bị ảnh hưởng |
| Người quyết định và trạng thái | Chủ sở hữu, thời hạn và quyết định cuối |

Ví dụ ghi nhận:

| Trường | Ví dụ |
|---|---|
| Mã vấn đề | DEC-ISSUE-02 |
| Bảng / quyết định | Ghi danh khóa học |
| Tổ hợp | C1=Y, C2=N, C3=N, C4=Y |
| Loại vấn đề | Chồng lấn mâu thuẫn |
| Quy tắc liên quan | R6 và R7 |
| Hành động khác nhau | R6 từ chối vì thiếu tiên quyết; R7 thêm danh sách chờ |
| Câu hỏi cần xác nhận | Người học chưa hoàn thành môn tiên quyết có được vào danh sách chờ không? |
| Tác động kiểm thử | Chưa thể chốt oracle cho TC-DEC-002 |
| Trạng thái | Chờ chủ sở hữu nghiệp vụ xác nhận |

Mẫu này giúp vấn đề được giải quyết có trách nhiệm và tránh việc người viết test tự đặt ra quy tắc nghiệp vụ.

## 13. Checklist rà soát trước khi chốt bảng quyết định

- [ ] Phạm vi quyết định, tác nhân và thời điểm đánh giá đã rõ.
- [ ] Mỗi điều kiện có định nghĩa và miền giá trị cụ thể.
- [ ] Số tổ hợp lý thuyết đã được tính.
- [ ] Tổ hợp không thể xảy ra có căn cứ được xác nhận.
- [ ] Không còn tổ hợp hợp lệ nào bị thiếu quy tắc.
- [ ] Các quy tắc trùng hoặc bao hàm đã được xem xét.
- [ ] Mọi chồng lấn đều có hành động tương thích hoặc cơ chế ưu tiên rõ.
- [ ] Không có hành động loại trừ nhau cùng được áp dụng ngoài chủ đích.
- [ ] Ký hiệu không quan tâm chỉ dùng khi điều kiện thực sự không ảnh hưởng đến kết quả.
- [ ] Thứ tự first match, priority hoặc specificity được mô tả nếu có hiệu lực.
- [ ] Hành động chính, tác dụng phụ và lý do trả về đã được xác định.
- [ ] Bảng đã được đối chiếu với yêu cầu, hợp đồng và mô hình trạng thái.
- [ ] Các vấn đề chưa giải quyết có người phụ trách và trạng thái rõ.
- [ ] Test case bao phủ quy tắc, khoảng trống từng được phát hiện và tình huống ưu tiên.
- [ ] Sau khi rút gọn, bảng đã được khai triển và kiểm tra lại.

## Kết luận

Rà soát bảng quyết định là bước cần thiết trước khi dùng nó để tạo test case. Người thiết kế phải tìm tổ hợp hợp lệ chưa có quy tắc, tổ hợp không thể xảy ra nhưng thiếu căn cứ, quy tắc trùng hoặc chồng lấn và hành động mâu thuẫn. Khi nhiều quy tắc cùng khớp, thứ tự ưu tiên hoặc cách kết hợp hành động phải được xác nhận rõ ràng. Sau khi chủ sở hữu nghiệp vụ giải quyết các câu hỏi, hãy cập nhật bảng, kiểm tra lại toàn bộ tổ hợp và tạo test case cho cả kết quả mong đợi lẫn hành động không được phép. Nhờ vậy, bảng quyết định trở thành cơ sở kiểm thử xác định, nhất quán và có thể truy vết.
