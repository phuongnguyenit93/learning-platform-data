# Nhiệm vụ người dùng và tiêu chí khả năng sử dụng

Khả năng sử dụng (usability) mô tả mức độ người dùng mục tiêu có thể hoàn thành nhiệm vụ với sản phẩm một cách hiệu quả, hiệu suất phù hợp và dễ chịu trong bối cảnh sử dụng xác định. Khi thiết kế test, không nên chỉ kiểm tra nút có bấm được hoặc màn hình có hiển thị đúng. Cần mô tả người dùng muốn đạt mục tiêu gì, họ phải thực hiện những bước nào, điều kiện nào được xem là hoàn thành và trải nghiệm có đáp ứng tiêu chí chất lượng đã thống nhất hay không.

Một yêu cầu như “màn hình phải dễ dùng” chưa đủ để tạo test có thể đánh giá. Yêu cầu cần được chuyển thành nhiệm vụ thực tế và tiêu chí quan sát được, chẳng hạn: người dùng mới có thể tìm hóa đơn của tháng trước, tải đúng file và hoàn thành trong thời gian mục tiêu mà không cần trợ giúp; nếu nhập sai bộ lọc, hệ thống phải giải thích cách sửa và không làm mất dữ liệu đã nhập.

Bài học này hướng dẫn chuyển nhiệm vụ người dùng thành kịch bản kiểm thử và tiêu chí khả năng sử dụng có thể đo lường. Nội dung bao gồm xác định nhóm người dùng và bối cảnh, viết task scenario không dẫn dắt, định nghĩa thành công, đo hiệu quả/hiệu suất/sự hài lòng, ghi nhận lỗi và trợ giúp, kiểm tra khả năng tiếp cận, chọn ngưỡng chấp nhận và truy vết kết quả.

Sau bài học, người học có thể:

- Phân biệt user task, user goal, workflow, usability requirement và test case.
- Xác định nhóm người dùng, thiết bị, môi trường và điều kiện sử dụng.
- Viết nhiệm vụ thực tế, rõ mục tiêu và không tiết lộ sẵn cách thao tác.
- Định nghĩa tiêu chí hoàn thành, hoàn thành một phần, lỗi nghiêm trọng và cần trợ giúp.
- Chọn chỉ số effectiveness, efficiency và satisfaction phù hợp.
- Thiết kế test cho khả năng học, khả năng ghi nhớ, phòng ngừa lỗi và phục hồi.
- Xác định ngưỡng chấp nhận dựa trên rủi ro và baseline.
- Kết hợp usability testing với functional testing và accessibility testing.
- Thu thập bằng chứng, phân tích kết quả và truy vết tới yêu cầu phi chức năng.

## 1. Nhiệm vụ người dùng là gì?

Nhiệm vụ người dùng (user task) là một hoạt động có mục tiêu mà người dùng thực hiện bằng sản phẩm để đạt một kết quả có ý nghĩa. Nhiệm vụ được mô tả theo mục tiêu và bối cảnh của người dùng, không chỉ theo danh sách nút hoặc màn hình mà hệ thống cung cấp.

Ví dụ:

- “Tìm và tải hóa đơn của đơn hàng gần nhất.”
- “Đổi địa chỉ giao hàng trước khi đơn được xác nhận.”
- “Tạo một lịch hẹn vào thời gian còn trống và gửi lời mời cho người tham dự.”
- “Khôi phục quyền truy cập sau khi quên mật khẩu.”
- “Kiểm tra khoản thanh toán đã được ghi nhận hay chưa.”

Các mô tả này nói về kết quả mà người dùng cần đạt. Một test case có thể xác định điều kiện ban đầu, dữ liệu, môi trường và kết quả được xem là hoàn thành.

### 1.1. Phân biệt goal, task và interaction

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| User goal | Kết quả rộng hơn mà người dùng muốn đạt | Quản lý chi phí cá nhân |
| User task | Công việc cụ thể để tiến tới goal | Tìm hóa đơn tháng trước và tải về |
| Workflow | Chuỗi nhiệm vụ hoặc bước nghiệp vụ liên quan | Đăng nhập → lọc hóa đơn → mở chi tiết → tải file |
| Interaction | Một hành động với giao diện | Chọn bộ lọc tháng, nhấn Tải xuống |
| Usability criterion | Điều kiện đánh giá mức dễ dàng/chính xác khi hoàn thành | Ít nhất 90% người tham gia hoàn thành không cần trợ giúp |

Một test tập trung quá nhiều vào interaction có thể bỏ qua việc người dùng có đạt goal hay không. Ngược lại, chỉ kiểm tra kết quả cuối mà không quan sát lỗi, thời gian và trợ giúp có thể bỏ lỡ vấn đề usability.

### 1.2. Nhiệm vụ nên phản ánh công việc thật

Nhiệm vụ có ý nghĩa thường bắt nguồn từ:

- Công việc người dùng thực hiện thường xuyên.
- Tác vụ quan trọng nhưng ít xảy ra, như khôi phục tài khoản.
- Tác vụ có rủi ro cao, như xác nhận thanh toán hoặc xóa dữ liệu.
- Tác vụ mới sau khi sản phẩm thay đổi.
- Tác vụ có tỷ lệ bỏ dở, hỗ trợ hoặc khiếu nại cao.
- Tác vụ cần thực hiện trong điều kiện đặc biệt như thiết bị nhỏ, mạng chậm hoặc hỗ trợ công nghệ.

Không nên chọn nhiệm vụ chỉ vì màn hình đó vừa được phát triển. Hãy chọn theo mục tiêu người dùng và rủi ro sản phẩm.

## 2. Tiêu chí khả năng sử dụng

Một tiêu chí usability cần mô tả điều gì được đo, với ai, trong điều kiện nào và mức nào được xem là chấp nhận được.

### 2.1. Ba khía cạnh thường dùng

| Khía cạnh | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| Effectiveness – hiệu quả đạt mục tiêu | Người dùng có hoàn thành đúng nhiệm vụ không? | Tỷ lệ hoàn thành, độ chính xác, số lỗi nghiêm trọng |
| Efficiency – hiệu suất thực hiện | Người dùng cần bao nhiêu thời gian/công sức? | Thời gian hoàn thành, số bước, số lần quay lại, mức trợ giúp |
| Satisfaction – mức hài lòng | Người dùng cảm thấy trải nghiệm dễ chịu và phù hợp đến đâu? | Điểm đánh giá sau nhiệm vụ, thang đo chuẩn hóa, nhận xét |

Ba khía cạnh bổ sung cho nhau. Người dùng có thể hoàn thành nhiệm vụ nhưng mất quá nhiều thời gian; hoặc hoàn thành nhanh nhưng mắc lỗi làm kết quả sai. Không nên dùng một chỉ số duy nhất để đại diện cho toàn bộ usability.

### 2.2. Tiêu chí phải gắn với nhóm người dùng và bối cảnh

Ví dụ cùng một nhiệm vụ “tạo lịch hẹn” có thể khác nhau giữa:

- Người dùng mới và người dùng đã được đào tạo.
- Nhân viên nội bộ và khách hàng bên ngoài.
- Máy tính có màn hình lớn và điện thoại.
- Người dùng thao tác bằng chuột, bàn phím hoặc screen reader.
- Mạng ổn định và kết nối có độ trễ cao.

Một ngưỡng thời gian không có ý nghĩa nếu không xác định nhóm người dùng và điều kiện test. Ghi rõ đối tượng, kinh nghiệm, thiết bị, dữ liệu và môi trường trước khi so sánh kết quả.

### 2.3. Viết tiêu chí có thể kiểm chứng

Yêu cầu mơ hồ:

> Người dùng có thể dễ dàng tìm hóa đơn.

Yêu cầu có thể kiểm chứng:

> Trong bài kiểm thử có hướng dẫn tối thiểu, ít nhất 9 trên 10 người dùng thuộc nhóm nhân viên kế toán mới có thể tìm và tải đúng hóa đơn được chỉ định trong vòng 90 giây, không cần người điều phối trợ giúp và không tải nhầm hóa đơn.

Con số trong ví dụ chỉ minh họa. Ngưỡng thực tế phải dựa trên mức rủi ro, baseline, kỳ vọng sản phẩm và cách lấy mẫu.

## 3. Xác định người dùng mục tiêu và bối cảnh

Usability không phải thuộc tính trừu tượng của giao diện. Nó phụ thuộc vào người dùng, mục tiêu, thiết bị và bối cảnh.

### 3.1. Mô tả nhóm người dùng

Với mỗi nhóm, ghi nhận các yếu tố liên quan đến nhiệm vụ:

- Vai trò và quyền hạn.
- Mức độ quen thuộc với sản phẩm hoặc lĩnh vực.
- Tần suất thực hiện nhiệm vụ.
- Kiến thức hoặc thuật ngữ chuyên môn.
- Ngôn ngữ và nhu cầu bản địa hóa.
- Khả năng vận động, thị giác, thính giác hoặc nhận thức có liên quan tới cách tương tác.
- Công nghệ hỗ trợ hoặc phương thức nhập liệu thường dùng.

Không gán đặc điểm cho mọi thành viên của một nhóm chỉ dựa trên tuổi, nghề nghiệp hoặc một nhãn persona. Chọn tiêu chí tuyển người tham gia dựa trên khả năng thực hiện nhiệm vụ và mục tiêu nghiên cứu.

### 3.2. Mô tả bối cảnh sử dụng

Ghi rõ:

- Thiết bị, kích thước màn hình và hệ điều hành.
- Trình duyệt, phiên bản ứng dụng hoặc cấu hình.
- Mạng và điều kiện kết nối.
- Môi trường yên tĩnh hay có gián đoạn.
- Thời gian và áp lực công việc.
- Dữ liệu sẵn có và trạng thái ban đầu.
- Có tài liệu hướng dẫn, trợ giúp hoặc người hỗ trợ hay không.

### 3.3. Chọn mẫu người tham gia phù hợp

Người tham gia cần đại diện cho nhóm người dùng mà yêu cầu đang nhắm tới. Một nhóm nhỏ có thể hữu ích để phát hiện vấn đề định tính, nhưng không tự động chứng minh tỷ lệ hoàn thành của toàn bộ quần thể.

Phân biệt:

- **Usability study định tính:** tìm vấn đề, hiểu hành vi và nguyên nhân; mẫu thường nhỏ, tập trung quan sát sâu.
- **Usability benchmark định lượng:** ước lượng tỷ lệ hoàn thành, thời gian hoặc điểm số; cần thiết kế mẫu, tiêu chí và phương pháp phân tích phù hợp.
- **Acceptance test:** xác minh tiêu chí đã thỏa thuận trong điều kiện kiểm thử xác định.

Không dùng một vài phiên quan sát để tuyên bố chắc chắn “95% người dùng sẽ hoàn thành”. Báo cáo cần nêu cỡ mẫu, nhóm người tham gia và giới hạn suy luận.

## 4. Chuyển yêu cầu thành nhiệm vụ kiểm thử

Một task scenario tốt cho người tham gia biết mục tiêu và bối cảnh cần thiết, nhưng không chỉ sẵn từng bước giao diện.

### 4.1. Cấu trúc một task scenario

Một kịch bản có thể gồm:

1. **Bối cảnh:** tình huống người dùng đang gặp.
2. **Mục tiêu:** kết quả họ cần đạt.
3. **Thông tin đầu vào:** dữ liệu cần thiết để thực hiện.
4. **Điều kiện ban đầu:** tài khoản, trạng thái hoặc quyền.
5. **Điều kiện kết thúc:** bằng chứng cho biết nhiệm vụ đã hoàn thành.
6. **Ràng buộc:** thời hạn hoặc quy tắc nghiệp vụ nếu có.

### 4.2. Ví dụ task tốt

> Bạn cần gửi lại cho bộ phận mua hàng hóa đơn của đơn hàng đã giao trong tháng trước. Hãy tìm đúng hóa đơn của đơn hàng có mã tham chiếu được cung cấp và lưu file để đính kèm vào email nội bộ.

Kịch bản này nêu mục tiêu, bối cảnh và dữ liệu tìm kiếm nhưng không nói “mở menu Hóa đơn, chọn tháng, nhấn nút Tải”. Người tham gia có thể dùng cách họ cho là tự nhiên.

### 4.3. Ví dụ task dẫn dắt

> Nhấn menu Hóa đơn ở thanh bên trái, chọn bộ lọc tháng trước, nhập mã đơn hàng và bấm nút màu xanh Tải xuống.

Kịch bản này kiểm tra khả năng làm theo chỉ dẫn, không kiểm tra người dùng có tự tìm ra cách hoàn thành nhiệm vụ hay không. Có thể dùng khi mục tiêu là kiểm tra hướng dẫn hoặc quy trình đào tạo, nhưng không nên dùng làm bài đo khả năng khám phá giao diện.

### 4.4. Tránh mơ hồ và tránh tiết lộ đáp án

Task không nên:

- Thiếu dữ liệu để người tham gia xác định đúng tài nguyên.
- Dùng thuật ngữ nội bộ mà người dùng mục tiêu không biết.
- Nói rõ vị trí nút hoặc chuỗi thao tác nếu đang đánh giá khả năng khám phá.
- Chứa nhiều mục tiêu không liên quan trong cùng một task.
- Yêu cầu một hành động ngoài phạm vi quyền hoặc dữ liệu có sẵn.

Nếu task có nhiều cách hợp lệ để đạt mục tiêu, tiêu chí hoàn thành phải chấp nhận mọi cách phù hợp thay vì chỉ chấm một đường đi duy nhất.

## 5. Định nghĩa hoàn thành và hoàn thành một phần

“Hoàn thành” phải dựa trên kết quả nghiệp vụ đúng, không chỉ dựa trên việc người tham gia nhấn nút cuối.

### 5.1. Mức độ kết quả

| Kết quả | Định nghĩa | Ví dụ |
|---|---|---|
| Hoàn thành thành công (success) | Đạt mục tiêu đúng và đáp ứng điều kiện bắt buộc | Tải đúng hóa đơn cần tìm |
| Hoàn thành có lỗi (completed with error) | Đạt mục tiêu nhưng có lỗi hoặc thao tác sai cần phục hồi | Tải nhầm một file rồi tìm lại đúng file |
| Hoàn thành một phần (partial) | Đạt một phần mục tiêu nhưng thiếu kết quả bắt buộc | Tìm đúng hóa đơn nhưng không tải được file |
| Thất bại (failure) | Không đạt mục tiêu hoặc tạo kết quả sai | Tải hóa đơn của đơn khác |
| Bỏ dở (abandoned) | Người tham gia dừng trước khi hoàn tất | Dừng vì không biết tiếp tục ở đâu |
| Cần trợ giúp (assisted) | Chỉ hoàn thành sau gợi ý hoặc can thiệp của người điều phối | Điều phối viên chỉ vị trí bộ lọc |

Quy tắc tính assisted/partial vào tỷ lệ thành công phải được định nghĩa trước. Không thay đổi cách tính sau khi đã xem kết quả.

### 5.2. Tiêu chí hoàn thành nên quan sát được

Ví dụ task “đổi địa chỉ giao hàng”:

- Địa chỉ mới được lưu cho đúng đơn hàng.
- Địa chỉ hiển thị sau khi tải lại hoặc mở lại chi tiết.
- Người tham gia không đổi nhầm đơn khác.
- Nếu đơn đã khóa chỉnh sửa, hệ thống thông báo rõ và không thay đổi dữ liệu.

Không chấm hoàn thành chỉ vì màn hình hiển thị toast “Đã lưu” nếu dữ liệu thực tế chưa được lưu.

### 5.3. Lỗi nghiêm trọng và lỗi nhỏ

Phân loại lỗi dựa trên tác động:

- **Critical error:** gây kết quả sai nghiêm trọng, mất dữ liệu, thao tác tài chính sai hoặc vi phạm quyền.
- **Major error:** ngăn hoàn thành hoặc buộc người dùng phải nhờ trợ giúp.
- **Minor error:** gây chậm hoặc nhầm lẫn nhưng người dùng tự sửa được mà không làm sai kết quả.
- **Slip/recoverable error:** thao tác nhầm nhưng giao diện giúp nhận biết và phục hồi an toàn.

Severity cần được xác định trước bằng tiêu chí nhất quán. Một lỗi ít xảy ra nhưng gây hậu quả lớn vẫn có thể cần ưu tiên cao.

## 6. Đo effectiveness – mức đạt mục tiêu

Effectiveness đo người dùng có đạt mục tiêu đúng hay không.

### 6.1. Tỷ lệ hoàn thành nhiệm vụ

Một cách tính đơn giản:

\[
\text{Completion Rate} =
\frac{\text{Số lượt hoàn thành theo định nghĩa}}{\text{Tổng lượt hợp lệ}} \times 100\%
\]

Ví dụ: 18 trong 20 người tham gia hoàn thành đúng task mà không cần trợ giúp, completion rate là 90% theo định nghĩa strict success.

Nếu có lượt assisted hoặc partial, báo cáo riêng thay vì tự động gộp vào success. Mẫu số cần nêu rõ lượt nào bị loại và vì sao.

### 6.2. Độ chính xác

Độ chính xác có thể được đo bằng:

- Tỷ lệ chọn đúng tài nguyên.
- Tỷ lệ nhập đúng dữ liệu.
- Tỷ lệ thao tác không gây thay đổi sai.
- Số lỗi critical/major trên mỗi lượt.
- Tỷ lệ kết quả cuối thỏa tất cả điều kiện nghiệp vụ.

### 6.3. Kiểm tra lỗi và phục hồi

Không chỉ đếm số lỗi. Cần quan sát:

- Người dùng có nhận ra lỗi không?
- Thông báo có giúp hiểu nguyên nhân và cách sửa không?
- Người dùng có thể quay lại mà không mất dữ liệu không?
- Có tạo hành động không thể đảo ngược trước khi xác nhận không?
- Người dùng có vô tình lặp thao tác gây giao dịch trùng không?

Một giao diện có thể có nhiều lỗi nhỏ nhưng khả năng phục hồi tốt; hoặc có ít lỗi nhưng một lỗi duy nhất gây hậu quả nghiêm trọng. Cần phân tích cả tần suất và tác động.

## 7. Đo efficiency – thời gian và công sức

Efficiency xem xét nguồn lực cần thiết để hoàn thành task, thường gồm thời gian, số bước, số lần quay lại, số lần nhập lại và mức trợ giúp.

### 7.1. Time on task

Đo thời gian từ mốc bắt đầu được định nghĩa đến khi đạt điều kiện hoàn thành. Cần thống nhất:

- Bắt đầu khi người điều phối đọc task hay khi người tham gia bắt đầu thao tác?
- Có dừng đồng hồ khi người tham gia hỏi câu ngoài phạm vi không?
- Thời gian tải hệ thống có được tính không?
- Lượt bị bỏ dở được ghi nhận ra sao?
- Người tham gia được trợ giúp có tính vào phân tích nào?

Không loại thời gian chờ hệ thống nếu hiệu suất thực tế mà người dùng trải nghiệm cũng bao gồm thời gian đó. Có thể báo riêng thời gian thao tác và thời gian chờ để xác định nguyên nhân.

### 7.2. Số bước và đường đi

Số click không phải lúc nào cũng là thước đo tốt. Một luồng có ít click nhưng dễ gây nhầm lẫn có thể tệ hơn luồng có nhiều bước nhưng rõ ràng. Nên ghi:

- Số hành động cần thiết theo đường đi thực tế.
- Số bước quay lại hoặc undo.
- Số lần chuyển màn hình không cần thiết.
- Số lần nhập lại dữ liệu.
- Điểm dừng hoặc vòng lặp khiến người dùng không tiến triển.

So sánh với đường đi tối thiểu chỉ có ý nghĩa nếu đường đi đó đã được xác định và là lựa chọn hợp lệ cho nhóm người dùng.

### 7.3. Mức trợ giúp

Ghi riêng:

- Không trợ giúp.
- Nhắc lại mục tiêu task.
- Làm rõ dữ liệu đầu vào.
- Gợi ý chung.
- Chỉ vị trí điều khiển.
- Hướng dẫn từng bước hoặc người điều phối thao tác hộ.

Mỗi mức trợ giúp có thể ảnh hưởng tới cách phân loại completion. Định nghĩa trước để hai người đánh giá cùng một lượt có kết quả nhất quán.

## 8. Đo satisfaction – trải nghiệm và cảm nhận

Satisfaction bổ sung góc nhìn chủ quan mà completion rate và thời gian không thể hiện đầy đủ.

### 8.1. Câu hỏi sau nhiệm vụ

Sau mỗi task, có thể hỏi:

- Bạn thấy nhiệm vụ này dễ hay khó?
- Bạn có tự tin rằng mình đã hoàn thành đúng không?
- Có bước nào khiến bạn không biết nên làm gì tiếp theo không?
- Bạn có cảm thấy kiểm soát được thao tác và kết quả không?
- Nếu phải làm lại, bạn có biết bắt đầu từ đâu không?

Nên dùng câu hỏi trung lập và thang đo nhất quán. Tránh câu hỏi dẫn dắt như “Bạn có thấy màn hình mới dễ dùng hơn không?” nếu chưa có cơ sở so sánh.

### 8.2. Single Ease Question (SEQ)

SEQ thường là câu hỏi ngắn sau một nhiệm vụ, yêu cầu người tham gia đánh giá mức dễ/khó trên thang điểm được định nghĩa. Khi dùng, ghi rõ chiều thang đo, nhãn hai đầu và cách tính.

SEQ hữu ích để so sánh cảm nhận giữa các task hoặc phiên bản trong cùng nghiên cứu. Không nên coi một điểm SEQ đơn lẻ là bằng chứng đầy đủ rằng sản phẩm đáp ứng mọi yêu cầu usability.

### 8.3. System Usability Scale (SUS)

SUS là bảng câu hỏi chuẩn hóa gồm 10 phát biểu, thường dùng để đánh giá cảm nhận usability tổng thể sau khi người tham gia đã có trải nghiệm với hệ thống. Cần sử dụng đúng cách chấm điểm và diễn giải; không tự thay đổi câu hỏi rồi vẫn gọi kết quả là SUS chuẩn.

SUS đo cảm nhận tổng thể, không thay thế quan sát hoàn thành task. Một điểm tổng thể tốt vẫn có thể che giấu một workflow rủi ro cao mà người dùng thường thất bại.

### 8.4. Phân tích nhận xét định tính

Ghi nguyên văn hoặc tóm tắt có kiểm soát các nhận xét liên quan tới:

- Thuật ngữ khó hiểu.
- Không nhận ra trạng thái hệ thống.
- Không biết bước tiếp theo.
- Lo ngại về hậu quả của thao tác.
- Thiếu phản hồi sau khi hành động.
- Cảm giác mất quyền kiểm soát hoặc thiếu tin cậy.

Không suy diễn cảm xúc hoặc động cơ mà người tham gia không nói hoặc không thể quan sát được.

## 9. Thiết kế task cho khả năng học và ghi nhớ

Usability không chỉ là hoàn thành một lần. Một số sản phẩm cần người dùng mới học nhanh; sản phẩm khác cần người dùng quay lại sau thời gian dài vẫn nhớ cách thao tác.

### 9.1. Learnability

Khả năng học thể hiện người dùng mới có thể hiểu và thực hiện tác vụ sau thời gian làm quen phù hợp hay không.

Test có thể gồm:

- Lượt đầu không hướng dẫn.
- Lượt sau có tài liệu hoặc hướng dẫn chuẩn.
- So sánh số lỗi và thời gian giữa các lượt.
- Xác minh người dùng hiểu được thuật ngữ, trạng thái và phản hồi.

### 9.2. Memorability

Khả năng ghi nhớ xem người dùng có thể quay lại sau một khoảng thời gian và tiếp tục task mà không cần học lại toàn bộ hay không.

Thiết kế test:

- Thực hiện task ở phiên đầu.
- Không sử dụng sản phẩm trong khoảng thời gian được định nghĩa.
- Quay lại với cùng nhóm nhiệm vụ hoặc biến thể tương đương.
- Đo thời gian, lỗi và mức trợ giúp.

Khoảng cách giữa hai phiên phải được ghi rõ. Một lần quay lại sau vài phút không đại diện cho việc ghi nhớ sau nhiều tuần.

### 9.3. Tài liệu và trợ giúp

Nếu sản phẩm yêu cầu người dùng dựa vào hướng dẫn, test riêng:

- Có tìm thấy trợ giúp từ nơi người dùng gặp khó không?
- Nội dung có đúng phiên bản sản phẩm không?
- Ví dụ có khớp ngữ cảnh và thuật ngữ không?
- Người dùng có thể quay lại đúng bước sau khi đọc không?
- Trợ giúp có che khuất hoặc làm gián đoạn công việc không cần thiết không?

## 10. Thiết kế test cho phòng ngừa lỗi và phục hồi

Một giao diện có usability tốt giúp người dùng tránh lỗi, nhận ra lỗi và phục hồi an toàn.

### 10.1. Phòng ngừa lỗi

Ví dụ tiêu chí:

- Hành động phá hủy có xác nhận rõ và nêu đối tượng bị tác động.
- Nút hành động bị vô hiệu hóa khi điều kiện bắt buộc chưa thỏa.
- Form chỉ rõ định dạng và giới hạn trước khi submit.
- Giá trị mặc định không dẫn tới lựa chọn rủi ro ngoài ý muốn.
- Các lựa chọn không tương thích được giải thích.

Test cần xác minh cả giao diện lẫn logic server. Một nút bị disable không thay thế validation phía server.

### 10.2. Nhận biết lỗi

- Thông báo xuất hiện gần trường liên quan hoặc vị trí dễ nhận biết.
- Nội dung mô tả vấn đề và cách khắc phục.
- Không chỉ dựa vào màu sắc để truyền trạng thái.
- Focus được chuyển tới nơi cần sửa khi phù hợp.
- Thông báo không biến mất quá nhanh trước khi người dùng đọc được.

### 10.3. Phục hồi

- Dữ liệu hợp lệ đã nhập không bị mất sau lỗi.
- Người dùng có thể sửa trường sai mà không nhập lại toàn bộ.
- Có undo hoặc cách hủy khi thao tác có thể đảo ngược.
- Với thao tác không thể đảo ngược, có xác nhận và thông tin hậu quả rõ.
- Sau timeout, giao diện cho biết trạng thái chưa rõ và tránh gửi trùng hành động tài chính.

### 10.4. Test lỗi không nên chỉ quan sát thông báo

Nếu người dùng nhận thông báo “Không thể lưu”, cần xác minh dữ liệu thực tế chưa bị lưu một phần hoặc không bị lưu trùng. Nếu response mất sau khi server đã commit, giao diện cần cung cấp cách tra cứu trạng thái thay vì khuyến khích bấm lại vô điều kiện.

## 11. Kết hợp usability và accessibility

Usability và accessibility liên quan nhưng không đồng nhất. Accessibility kiểm tra khả năng tiếp cận và sử dụng của người có các nhu cầu, khả năng và công nghệ hỗ trợ khác nhau. Một test usability chung không tự động chứng minh sản phẩm đáp ứng tiêu chuẩn accessibility.

### 11.1. Các phương thức tương tác

Khi phù hợp với người dùng và tiêu chuẩn sản phẩm, kiểm tra task bằng:

- Bàn phím mà không cần chuột.
- Screen reader.
- Phóng to hoặc zoom trình duyệt.
- Độ tương phản và chế độ màu.
- Điều khiển bằng giọng nói hoặc thiết bị hỗ trợ.
- Thiết bị di động và kích thước màn hình nhỏ.

### 11.2. Tiêu chí có thể kiểm chứng

- Mọi chức năng chính có thể thao tác bằng bàn phím.
- Focus hiển thị rõ và đi theo thứ tự có ý nghĩa.
- Tên accessible của control mô tả đúng chức năng.
- Lỗi form được liên kết với trường và được công nghệ hỗ trợ thông báo.
- Không dùng màu sắc làm tín hiệu duy nhất.
- Nội dung và thao tác không bị cắt khi zoom theo mức yêu cầu.

### 11.3. Nhiệm vụ đại diện

Ví dụ task “đổi địa chỉ giao hàng” cần được thực hiện bằng bàn phím hoặc screen reader nếu nhóm người dùng mục tiêu sử dụng các phương thức này. Ghi lại điểm người dùng không thể nhận biết tên control, trạng thái hoặc thông báo lỗi. Không chỉ chạy công cụ quét tự động rồi kết luận toàn bộ task accessible.

## 12. Viết usability test case

Một test case usability nên mô tả cả nhiệm vụ, điều kiện và cách quan sát.

### 12.1. Mẫu test case

```markdown
## Test ID: USA-INV-01

- Requirement ID:
- User group/persona:
- User goal:
- Task scenario:
- Product/version:
- Device/browser/input method:
- Initial state and test data:

### Success criteria
- Correct outcome:
- Allowed alternative paths:
- Forbidden/critical errors:
- Completion classification:

### Measurements
- Start/end event:
- Time-on-task:
- Completion/partial/failure:
- Number and severity of errors:
- Assistance level:
- Backtracking/re-entry:
- Post-task satisfaction question:

### Procedure
1. Give the neutral task scenario.
2. Observe without leading the participant.
3. Record actions, errors and questions.
4. Stop at the predefined completion or time limit.
5. Ask the post-task questions.

### Evidence
- Observation notes:
- Event/log data:
- Screen recording reference, if consented:
- Result and deviations:
```

### 12.2. Ví dụ: tìm và tải hóa đơn

**Nhóm người dùng:** nhân viên kế toán mới sử dụng hệ thống.

**Bối cảnh:** có nhiều hóa đơn trong các tháng gần đây; người dùng nhận được mã đơn hàng cần tìm.

**Task scenario:** “Bộ phận mua hàng cần bản hóa đơn của đơn hàng ORD-2408 để đối chiếu. Hãy tìm đúng hóa đơn và lưu file vào thư mục tải xuống.”

**Điều kiện hoàn thành:** file được tải đúng, mã hóa đơn và mã đơn hàng khớp, file mở được và không phải hóa đơn của đơn khác.

**Chỉ số:** completion rate, time-on-task, số lần mở nhầm, số lần dùng bộ lọc sai, mức trợ giúp và SEQ sau task.

**Lỗi nghiêm trọng:** tải hoặc gửi nhầm hóa đơn chứa dữ liệu của khách hàng khác.

### 12.3. Ví dụ: cập nhật địa chỉ giao hàng

**Task scenario:** “Bạn vừa chuyển đến địa chỉ mới. Hãy cập nhật địa chỉ giao hàng cho đơn hàng đang ở trạng thái cho phép chỉnh sửa.”

**Điều kiện hoàn thành:** đúng đơn được cập nhật, địa chỉ mới hiển thị sau khi mở lại, đơn khác không thay đổi.

**Trường hợp biến thể:** đơn đã được bàn giao cho vận chuyển và không còn cho phép sửa. Hệ thống cần giải thích giới hạn và hướng dẫn bước tiếp theo.

**Chỉ số:** completion, time, số lần chọn nhầm đơn, lỗi nhập địa chỉ, khả năng hiểu trạng thái và mức tự tin sau thao tác.

## 13. Quy trình điều phối một usability test

1. Xác định mục tiêu đánh giá và câu hỏi cần trả lời.
2. Chọn nhóm người dùng và tiêu chí tuyển người tham gia.
3. Chọn nhiệm vụ có ý nghĩa và dữ liệu đại diện.
4. Viết task scenario trung lập, không hướng dẫn đường đi.
5. Định nghĩa success, partial, failure, assisted và critical error.
6. Chọn chỉ số và cách ghi nhận trước khi chạy.
7. Pilot kịch bản để phát hiện task mơ hồ hoặc dữ liệu không đủ.
8. Hướng dẫn người điều phối giữ thái độ trung lập và không trợ giúp ngoài quy tắc.
9. Thực hiện task, quan sát và ghi bằng chứng.
10. Hỏi cảm nhận sau task và phỏng vấn ngắn khi cần.
11. Phân tích định lượng và định tính theo nhóm người dùng.
12. Ghi vấn đề, mức độ ảnh hưởng, bằng chứng và đề xuất cải thiện.
13. Chạy lại task sau thay đổi để xác minh tiêu chí đã cải thiện.

### 13.1. Vai trò người điều phối

Người điều phối cần:

- Đọc task đúng nội dung đã chuẩn bị.
- Không chỉ vị trí nút hoặc sửa lỗi thay người tham gia.
- Chỉ trả lời câu hỏi làm rõ trong phạm vi quy định.
- Ghi nhận khi phải trợ giúp và mức trợ giúp.
- Không khen/chê một lựa chọn trong lúc test.
- Dừng phiên khi có rủi ro dữ liệu hoặc người tham gia không thoải mái.

### 13.2. Think-aloud

Think-aloud yêu cầu người tham gia nói ra suy nghĩ khi thực hiện nhiệm vụ. Kỹ thuật này giúp hiểu vì sao họ chọn một hành động hoặc hiểu sai thông tin. Tuy nhiên, việc nói thành lời có thể làm tăng thời gian task và thay đổi hành vi.

Nếu đo time-on-task, cần quyết định có dùng think-aloud hay không và không so sánh trực tiếp kết quả với benchmark được đo trong điều kiện khác. Có thể tách một phiên quan sát định tính và một phiên đo hiệu suất.

## 14. Chọn ngưỡng chấp nhận và phân tích kết quả

Ngưỡng usability không nên được chọn sau khi đã nhìn thấy dữ liệu. Xác định trước để tránh điều chỉnh tiêu chí nhằm làm kết quả trông tốt hơn.

### 14.1. Ví dụ acceptance criteria

| Chỉ số | Ngưỡng minh họa | Cách diễn giải |
|---|---|---|
| Strict task completion | Ít nhất 90% | Người dùng hoàn thành đúng, không trợ giúp |
| Critical error | 0 | Không chấp nhận lỗi gây hậu quả nghiêm trọng |
| Time-on-task | Median không quá 90 giây | Đánh giá thời gian điển hình; cần xem cả phân phối |
| Assisted completion | Báo riêng | Không gộp vào strict success |
| SEQ | Đạt ngưỡng đã thống nhất | Đánh giá cảm nhận sau từng task |

Các con số chỉ là ví dụ. Với task tài chính hoặc bảo mật, có thể cần ngưỡng critical error bằng 0 và kiểm thử thêm ngoài usability study. Với task ít rủi ro, có thể ưu tiên giảm thời gian hoặc số bước.

### 14.2. Không chỉ dùng trung bình

Thời gian task thường có phân phối lệch vì một số lượt rất lâu. Median và percentile có thể hữu ích hơn mean. Báo cáo nên nêu:

- Số người và số lượt hợp lệ.
- Completion rate và cách phân loại.
- Median, percentile hoặc phân phối time-on-task.
- Lỗi theo severity và tần suất.
- Mức trợ giúp.
- Điểm satisfaction và cách tính.
- Khác biệt giữa nhóm người dùng hoặc thiết bị nếu mẫu đủ để so sánh.

### 14.3. Kết hợp số liệu với quan sát

Nếu 8/10 người hoàn thành nhưng 6 người đều dừng ở cùng một bước, đó là tín hiệu về một điểm nghẽn cụ thể. Nếu thời gian dài nhưng không có lỗi, có thể người dùng đang kiểm tra thông tin cẩn thận hoặc giao diện phản hồi chậm. Dữ liệu định lượng cho biết điều gì xảy ra; quan sát và phỏng vấn giúp hiểu nguyên nhân.

### 14.4. Phân biệt usability defect và lỗi chức năng

- **Functional defect:** thao tác đúng theo hợp đồng nhưng hệ thống trả kết quả sai hoặc không thực hiện.
- **Usability defect:** hệ thống có thể hoạt động đúng nhưng người dùng khó nhận ra cách làm, trạng thái hoặc kết quả.
- **Kết hợp:** thông báo mơ hồ khiến người dùng gửi lại thao tác đã thành công, tạo giao dịch trùng.

Ghi nhận cả loại lỗi và tác động. Một vấn đề usability có thể dẫn tới lỗi nghiệp vụ nghiêm trọng.

## 15. Truy vết từ yêu cầu tới task và bằng chứng

Mỗi tiêu chí cần liên kết tới nhiệm vụ, nhóm người dùng và bằng chứng thực thi.

| Requirement ID | Yêu cầu | User task | Usability criterion | Test ID | Evidence |
|---|---|---|---|---|---|
| USA-REQ-01 | Người dùng tìm được hóa đơn | Tìm hóa đơn theo mã đơn | Strict completion ≥ ngưỡng | USA-INV-01 | Kết quả, thời gian, lỗi |
| USA-REQ-02 | Người dùng sửa được địa chỉ khi đơn cho phép | Cập nhật địa chỉ giao hàng | Đúng đơn, không cần trợ giúp | USA-ADDR-01 | Trạng thái trước/sau, observation |
| USA-REQ-03 | Người dùng hiểu lý do thao tác bị chặn | Sửa đơn đã bàn giao | Nhận biết giới hạn và bước tiếp theo | USA-ADDR-02 | Câu trả lời, lỗi, mức trợ giúp |
| USA-REQ-04 | Form giúp người dùng sửa dữ liệu sai | Nhập thông tin thanh toán | Lỗi được nhận biết, dữ liệu hợp lệ không mất | USA-PAY-03 | Recording/notes, response, state |

### 15.1. Truy vết hai chiều

- Từ requirement đi tới task/test để xác minh mỗi yêu cầu đã được đánh giá.
- Từ test result quay lại requirement để xác định tác động của lỗi.
- Một task có thể bao phủ nhiều requirement; ghi rõ từng liên kết.
- Một requirement có thể cần nhiều task cho các nhóm người dùng hoặc bối cảnh khác nhau.

## 16. Dữ liệu, quyền riêng tư và đạo đức khi usability test

Usability test thường quan sát người tham gia và có thể ghi màn hình, giọng nói hoặc dữ liệu tài khoản. Cần thu thập đúng phạm vi và thông báo rõ mục đích.

Các điểm cần kiểm soát:

- Có sự đồng ý phù hợp trước khi ghi âm/ghi hình.
- Dùng tài khoản và dữ liệu test, tránh dữ liệu thật không cần thiết.
- Che thông tin cá nhân, token, địa chỉ và thông tin thanh toán trong bằng chứng.
- Giới hạn người được truy cập recording và thời gian lưu giữ.
- Không gây áp lực buộc người tham gia tiếp tục khi họ muốn dừng.
- Phân biệt dữ liệu nghiên cứu với đánh giá hiệu suất cá nhân của nhân viên.
- Báo cáo kết quả theo nhóm hoặc dạng đã giảm nhận diện khi phù hợp.

Người tham gia đang kiểm thử sản phẩm; họ không phải đối tượng bị chấm năng lực. Mục tiêu là tìm cách cải thiện hệ thống và quy trình.

## 17. Những sai lầm thường gặp

**Viết task theo tên nút.** Task trở thành hướng dẫn thao tác và không đo khả năng tự tìm cách hoàn thành. Hãy mô tả mục tiêu và bối cảnh.

**Không định nghĩa success trước.** Người quan sát có thể chấm khác nhau hoặc thay đổi tiêu chí sau khi thấy kết quả. Xác định outcome và quy tắc phân loại từ đầu.

**Chỉ đo thời gian.** Người dùng có thể làm nhanh nhưng sai. Kết hợp completion, accuracy, error severity và satisfaction.

**Gộp lượt cần trợ giúp vào thành công.** Điều này làm tỷ lệ completion bị thổi phồng. Báo riêng strict success và assisted completion.

**Dùng task không đại diện.** Một tác vụ demo đơn giản không chứng minh workflow quan trọng ngoài thực tế dễ dùng. Chọn task theo tần suất, rủi ro và mục tiêu người dùng.

**Người điều phối dẫn dắt.** Gợi ý vị trí nút làm sai lệch kết quả. Chuẩn hóa script và mức trợ giúp.

**Dùng mẫu nhỏ để kết luận tỷ lệ lớn.** Nghiên cứu định tính giúp phát hiện vấn đề nhưng không tự chứng minh tỷ lệ quần thể. Báo rõ giới hạn mẫu.

**Coi điểm hài lòng là bằng chứng duy nhất.** Cảm nhận tốt không chứng minh task hoàn thành chính xác. Kết hợp hành vi quan sát được.

**Bỏ qua accessibility.** Task hoàn thành bằng chuột không chứng minh người dùng bàn phím hoặc screen reader có thể hoàn thành.

**Chỉ kiểm tra giao diện mà không kiểm tra kết quả nghiệp vụ.** Toast thành công không chứng minh dữ liệu đã lưu đúng. Xác minh trạng thái cuối.

## 18. Checklist review nhiệm vụ và tiêu chí usability

- Nhóm người dùng và bối cảnh sử dụng đã được xác định chưa?
- Task có xuất phát từ mục tiêu thực tế không?
- Scenario có trung lập và không chỉ sẵn đường đi không?
- Dữ liệu và trạng thái ban đầu có đủ để thực hiện task không?
- Điều kiện success, partial, failure, abandoned và assisted đã rõ chưa?
- Lỗi critical/major/minor có định nghĩa nhất quán không?
- Có đo effectiveness, efficiency và satisfaction phù hợp không?
- Mốc bắt đầu/kết thúc time-on-task có được chuẩn hóa không?
- Mức trợ giúp và hành vi người điều phối có được ghi nhận không?
- Có kiểm tra khả năng nhận biết lỗi và phục hồi không?
- Có xem xét keyboard, screen reader và các nhu cầu accessibility phù hợp không?
- Ngưỡng chấp nhận được đặt trước và có căn cứ không?
- Cỡ mẫu và giới hạn suy luận có được báo cáo không?
- Có kết hợp số liệu với quan sát định tính không?
- Kết quả có được xác minh ở trạng thái nghiệp vụ cuối không?
- Recording và dữ liệu người tham gia có được bảo vệ không?
- Test ID truy vết được tới requirement và bằng chứng không?

## 19. Tự kiểm tra kiến thức

1. User task khác interaction như thế nào?
2. Vì sao task scenario không nên chỉ dẫn vị trí nút khi đánh giá khả năng khám phá?
3. Strict completion và assisted completion nên được báo cáo ra sao?
4. Vì sao cần đo effectiveness, efficiency và satisfaction cùng nhau?
5. Khi nào time-on-task nên tách thời gian thao tác khỏi thời gian chờ hệ thống?
6. Một nghiên cứu định tính với vài người tham gia có thể chứng minh completion rate 95% của toàn bộ người dùng không?
7. Vì sao cần xác minh trạng thái nghiệp vụ sau khi người tham gia thấy thông báo thành công?
8. Usability testing và accessibility testing bổ sung cho nhau như thế nào?

**Gợi ý trả lời:**

1. User task là công việc hướng tới mục tiêu; interaction là hành động cụ thể như click, nhập hoặc chọn điều khiển.
2. Vì chỉ dẫn đường đi đo khả năng làm theo hướng dẫn, không đo khả năng tự khám phá và hoàn thành mục tiêu.
3. Định nghĩa trước và báo riêng; strict completion chỉ gồm lượt đáp ứng tiêu chí không trợ giúp, assisted completion cần hỗ trợ.
4. Vì hoàn thành đúng, công sức/thời gian và cảm nhận là các khía cạnh khác nhau; một chỉ số không thể đại diện cho tất cả.
5. Khi cần phân biệt độ trễ của hệ thống với thời gian thao tác của người dùng; vẫn phải báo thời gian tổng nếu đó là trải nghiệm thực tế.
6. Không. Mẫu định tính nhỏ giúp phát hiện vấn đề và hiểu hành vi, không đủ để suy luận tỷ lệ quần thể.
7. Vì UI có thể hiển thị thành công dù dữ liệu chưa lưu hoặc lưu sai; cần kiểm tra kết quả thật.
8. Usability quan sát mức người dùng đạt mục tiêu trong bối cảnh; accessibility kiểm tra khả năng tiếp cận và sử dụng qua các phương thức/nhu cầu khác nhau. Cả hai cần tiêu chí riêng và bổ sung cho nhau.

## 20. Ghi nhớ khi thiết kế test nhiệm vụ người dùng

- Bắt đầu từ mục tiêu và bối cảnh người dùng, không bắt đầu từ danh sách nút.
- Mô tả task trung lập, đủ dữ liệu và không tiết lộ đường đi nếu đang đo khả năng khám phá.
- Định nghĩa success, partial, failure, assisted và critical error trước khi test.
- Đánh giá effectiveness, efficiency và satisfaction bằng các chỉ số phù hợp.
- Ghi rõ nhóm người dùng, thiết bị, điều kiện và mức trợ giúp.
- Kết hợp quan sát hành vi với phản hồi chủ quan; không dùng một điểm số làm bằng chứng duy nhất.
- Kiểm tra phòng ngừa lỗi, nhận biết lỗi và phục hồi an toàn.
- Kết hợp usability với accessibility và xác minh trạng thái nghiệp vụ thực tế.
- Đặt ngưỡng chấp nhận trước, nêu cỡ mẫu và giới hạn suy luận.
- Truy vết requirement tới task, test ID, kết quả và bằng chứng.
