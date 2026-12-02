# Thu thập ít hơn không có nghĩa là thiếu

## 1. Vì sao cần học cách thu thập vừa đủ?

Một ứng dụng đăng ký tài khoản yêu cầu họ tên đầy đủ, ngày sinh, giới tính, địa chỉ, số điện thoại, nghề nghiệp và ảnh giấy tờ tùy thân, dù chức năng hiện tại chỉ là tạo tài khoản để học trực tuyến bằng email. Biểu mẫu có thể trông “đầy đủ”, nhưng phần lớn dữ liệu được yêu cầu chưa có lý do nghiệp vụ rõ ràng. Mỗi trường bổ sung kéo theo chi phí bảo vệ, phân quyền, lưu giữ, xử lý yêu cầu xóa và nguy cơ lộ lọt.

Ngược lại, nếu một dịch vụ giao hàng không có địa chỉ nhận hàng hoặc phương thức liên lạc phù hợp, đơn hàng có thể không được thực hiện. Xóa mọi trường khỏi biểu mẫu cũng không phải là tối thiểu hóa đúng cách.

Điểm mấu chốt của bài học là: **thu thập ít hơn không có nghĩa là cung cấp thiếu dữ liệu cho nghiệp vụ; đó là chỉ thu thập lượng dữ liệu cần thiết, với độ chi tiết thích hợp, tại thời điểm cần dùng và trong thời hạn có căn cứ**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, kiến thức này liên kết trực tiếp với việc kiểm kê và phân loại dữ liệu, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ, masking, chính sách retention, xóa dữ liệu, cùng bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau khi học, bạn có thể:

- Giải thích vì sao “ít nhất có thể” và “ít nhất nhưng vẫn đủ cho mục đích” là hai cách hiểu khác nhau.
- Đánh giá từng trường dữ liệu bằng nhu cầu nghiệp vụ có thể chứng minh, thay vì thu thập “để phòng khi cần”.
- Thiết kế thời điểm thu thập, độ chính xác, mức truy cập và thời hạn lưu giữ phù hợp cho mỗi trường.
- Dùng phương án thay thế ít nhạy cảm hơn: cờ điều kiện, dữ liệu tổng hợp, lựa chọn khoảng giá trị, che một phần hoặc xử lý tạm thời.
- Phát hiện việc thu thập thừa qua biểu mẫu, API, sự kiện, log, hệ thống phân tích, dữ liệu thử nghiệm và bản sao.
- Đo mức độ “đủ” qua kết quả nghiệp vụ và mức độ “tối thiểu” qua lượng dữ liệu thực sự thu thập, lưu giữ, chia sẻ.

## 2. Tối thiểu hóa dữ liệu thực sự có nghĩa là gì?

**Tối thiểu hóa dữ liệu (data minimization)** là nguyên tắc hạn chế dữ liệu được thu thập, sử dụng, tiết lộ và lưu giữ trong phạm vi phù hợp với mục đích cụ thể, có căn cứ. Dữ liệu cần **phù hợp, liên quan và giới hạn ở mức cần thiết** cho mục đích đó. “Cần thiết” phải được giải thích bằng chức năng, quy trình hoặc nghĩa vụ thực tế; không phải chỉ bằng mong muốn có thêm thông tin.

Giả sử mục đích là gửi tài liệu học tập đến hộp thư của người học. Địa chỉ email có thể là đầu vào cần thiết cho phương thức gửi này. Ngày sinh chính xác, ảnh căn cước và vị trí GPS liên tục thường không cần cho mục đích gửi email. Nếu chương trình học có yêu cầu độ tuổi, hệ thống vẫn cần xác minh điều kiện đó; cách thực hiện có thể chỉ cần kết quả “đủ tuổi” từ quy trình xác minh phù hợp, thay vì lưu ngày sinh và ảnh giấy tờ lâu dài.

### 2.1. Công thức tư duy: tối thiểu nhưng đủ

Có thể hình dung bộ dữ liệu cần thiết như sau:

`Dữ liệu cần thiết = dữ liệu đủ để hoàn thành mục đích hợp lệ, đáp ứng chất lượng dịch vụ và nghĩa vụ áp dụng, sau khi đã loại các trường hoặc mức chi tiết có thể thay thế an toàn.`

Đây là **nguyên tắc thiết kế**, không phải công thức toán học để tự động tính số trường. Mức dữ liệu đủ phụ thuộc bối cảnh. Cùng là email, một hệ thống đăng ký nhận bản tin và một hệ thống xác minh giao dịch có thể cần các biện pháp xác thực và bằng chứng khác nhau.

| Khái niệm | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Đủ (adequate)** | Có đủ thông tin để chức năng vận hành đúng và đạt yêu cầu an toàn, chất lượng không? | Giao hàng cần điểm nhận chính xác cho đơn hàng cụ thể |
| **Liên quan (relevant)** | Trường này có liên hệ trực tiếp với mục đích đã nêu không? | Email liên quan đến việc gửi thông báo khóa học |
| **Không vượt mức cần thiết (limited)** | Có cách đạt mục đích bằng ít dữ liệu hoặc ít chi tiết hơn không? | Chỉ cần “đã đủ tuổi” thay vì lưu toàn bộ ngày sinh nếu trường hợp cho phép |
| **Đúng thời điểm** | Có phải thu thập trường đó ngay bây giờ không? | Chỉ hỏi địa chỉ giao hàng khi người dùng đặt hàng vật lý |
| **Đúng thời hạn** | Cần giữ giá trị gốc bao lâu? | Xóa mã OTP sau khi hết hiệu lực theo chính sách |
| **Đúng phạm vi người nhận** | Ai thực sự cần thấy dữ liệu này? | Đơn vị giao nhận chỉ nhận dữ liệu phục vụ chuyến giao hàng |

Không thể lấy số lượng trường thấp nhất làm thước đo duy nhất. Một hệ thống thiếu dữ liệu xác minh giao dịch có thể tăng gian lận; thiếu địa chỉ giao hàng có thể làm tăng đơn thất bại; thiếu bằng chứng cần thiết theo quy định có thể tạo vi phạm. Mục tiêu là **dữ liệu có lý do tồn tại**, không phải biểu mẫu ngắn bằng mọi giá.

### 2.2. Phân biệt sáu quyết định thường bị gộp làm một

Khi xem xét một trường dữ liệu, cần tách các quyết định sau:

1. **Có thu thập không?** Nếu không có mục đích rõ ràng, không thu thập.
2. **Thu thập giá trị nào?** Chỉ thu phần cần thiết: một điều kiện đúng/sai, khoảng tuổi hoặc địa chỉ ở mức thành phố có thể đủ cho từng nghiệp vụ.
3. **Thu thập vào lúc nào?** Trì hoãn đến thời điểm phát sinh nhu cầu thực tế.
4. **Có cần lưu lại không?** Một số giá trị chỉ cần xử lý trong bộ nhớ hoặc phiên ngắn hạn, không cần lưu vào cơ sở dữ liệu.
5. **Ai được tiếp cận hoặc nhận bản sao?** Thu thập hợp lý không đồng nghĩa được chia sẻ rộng rãi.
6. **Giữ đến khi nào?** Thời hạn lưu giữ dựa trên mục đích và nghĩa vụ áp dụng, không tự động kéo dài theo thời hạn tồn tại của tài khoản.

Ví dụ, một nhà cung cấp thanh toán có thể xử lý dữ liệu thẻ trong luồng thanh toán. Ứng dụng bán hàng cần biết trạng thái thanh toán hoặc mã tham chiếu giao dịch; điều đó không đồng nghĩa ứng dụng phải nhận, ghi log hay lưu toàn bộ thông tin thẻ. Khả năng dùng một nhà cung cấp phù hợp và chỉ giữ kết quả cần thiết là một quyết định tối thiểu hóa ở cấp kiến trúc.

## 3. “Cần cho nghiệp vụ” phải có bằng chứng

Một câu nói như “biết ngày sinh sẽ giúp cá nhân hóa tốt hơn” chưa đủ để biến ngày sinh thành trường bắt buộc cho chức năng đăng nhập. Để xác định tính cần thiết, hãy bắt đầu từ **mục đích cụ thể** và **đầu ra bắt buộc**.

### 3.1. Cây quyết định cho từng trường

```mermaid
flowchart TD
    A["Xét một trường dữ liệu"] --> B{"Có mục đích cụ thể và hợp lệ?"}
    B -- "Không" --> X["Không thu thập"]
    B -- "Có" --> C{"Không có trường này thì mục đích có thất bại?"}
    C -- "Không" --> D["Loại bỏ hoặc đặt thành tùy chọn có lý do"]
    C -- "Có" --> E{"Có phương án ít nhạy cảm hoặc ít chi tiết hơn?"}
    E -- "Có" --> F["Dùng phương án thay thế phù hợp"]
    E -- "Không" --> G["Chỉ thu đúng giá trị cần thiết"]
    D --> H["Xác định lúc dùng, ai cần và thời hạn"]
    F --> H
    G --> H
    H --> I["Kiểm chứng bằng kết quả nghiệp vụ, rủi ro và chính sách"]
```

Nút “mục đích có thất bại?” là một phép kiểm tra tư duy; không phải mọi trường hợp đều chỉ có hai trạng thái đúng/sai. Có dữ liệu dùng để giảm rủi ro đáng kể hoặc đáp ứng nghĩa vụ cần được cân nhắc theo khả năng thay thế, mức độ tác động và quy tắc đang áp dụng. Điều quan trọng là phải ghi rõ lập luận và kiểm chứng nó.

### 3.2. Năm câu hỏi thực tế trước khi thêm trường

**(1) Trường phục vụ chức năng nào?** Hãy viết cụ thể: “gửi biên nhận mua hàng qua email”, thay vì “cải thiện trải nghiệm”.

**(2) Điều gì xảy ra nếu không có trường?** Nếu chức năng vẫn chạy đúng, trường này có thể không cần. Nếu việc thiếu trường làm tăng rủi ro, xác định rủi ro đó và dữ liệu nhỏ nhất đủ để xử lý.

**(3) Có cách thay thế ít dữ liệu hơn?** Chẳng hạn gửi mã xác thực qua một kênh đã có, nhận kết quả xác minh từ nhà cung cấp, hoặc dùng mã tham chiếu thay cho giá trị gốc.

**(4) Có cần thu ngay và lưu lâu dài?** Địa chỉ giao hàng chỉ cần khi có đơn hàng vật lý, còn mã OTP chỉ có giá trị trong một khoảng thời gian ngắn.

**(5) Ai chịu trách nhiệm phê duyệt?** Product owner xác nhận nhu cầu; data owner, bộ phận bảo mật và pháp chế/quyền riêng tư tham gia theo quy trình của tổ chức khi có rủi ro hoặc nghĩa vụ đặc biệt.

Nếu không trả lời được, trường dữ liệu chưa có căn cứ đủ rõ để đưa vào luồng thu thập bắt buộc.

### 3.3. Bảng truy vết mục đích tới dữ liệu

Một bảng nhỏ giúp đội sản phẩm, kỹ thuật và bảo mật đưa ra cùng một quyết định:

| Mục đích | Dữ liệu đề xuất | Cần thiết? | Thay thế/giảm chi tiết | Thời điểm và lưu giữ |
| --- | --- | --- | --- | --- |
| Đăng ký học trực tuyến bằng email | Email | Có đối với phương thức này | Xác thực bằng liên kết; tránh yêu cầu thêm số điện thoại mặc định | Khi đăng ký; giữ khi tài khoản còn cần dùng theo chính sách |
| Hiển thị tên trong lớp học | Tên hiển thị | Có cho chức năng hiển thị tên, nhưng không nhất thiết là họ tên pháp lý | Bí danh/tên hiển thị do người dùng chọn | Khi người dùng tham gia lớp |
| Xác định khả năng tham gia chương trình theo tuổi | Ngày sinh chính xác | Chưa chắc | Kết quả “đủ điều kiện” từ phương thức xác minh phù hợp | Khi tham gia chương trình có giới hạn tuổi; tránh lưu bằng chứng thô nếu không cần |
| Gửi sách bản in | Địa chỉ giao hàng | Có khi gửi hàng vật lý | Chỉ thu trường cần thiết để chuyển phát | Khi đặt sách; lưu theo nhu cầu hoàn tất đơn và nghĩa vụ liên quan |
| Phân tích số lượt truy cập theo khu vực | GPS chính xác theo thời gian thực | Thường không | Vùng địa lý tổng quát, dữ liệu tổng hợp hoặc số đếm | Thu/xử lý theo mục đích phân tích đã xác định |
| Hỗ trợ lỗi ứng dụng | Toàn bộ body request chứa dữ liệu cá nhân | Thông thường không | Mã lỗi, correlation ID, phiên bản ứng dụng, thuộc tính kỹ thuật đã lọc | Tại thời điểm lỗi; retention log có giới hạn |

Đây là bảng minh họa, không phải chính sách bắt buộc cho mọi hệ thống. Chẳng hạn quy trình xác minh tuổi, kế toán hoặc chống gian lận có thể đòi hỏi thông tin bổ sung trong những điều kiện cụ thể. Khi đó cần chứng minh căn cứ, giới hạn mục đích và kiểm soát phù hợp.

## 4. Các kỹ thuật thu thập tối thiểu mà vẫn đủ

### 4.1. Bỏ những trường không phục vụ mục đích hiện tại

Đây là biện pháp mạnh nhất. Một trường chưa được thu thập sẽ không nằm trong cơ sở dữ liệu, không bị đưa vào bản sao lưu, log hoặc dữ liệu thử nghiệm của ứng dụng.

Nếu người dùng chỉ tạo tài khoản đọc bài viết, hãy xem xét bỏ nghề nghiệp, địa chỉ nhà và giấy tờ định danh nếu chúng không hỗ trợ yêu cầu rõ ràng nào. Việc một trường “có thể hữu ích trong tương lai” không tự nó là lý do thu thập ngay.

### 4.2. Thu thập theo tiến trình (progressive collection)

Yêu cầu dữ liệu tại thời điểm chức năng thực sự cần. Thay vì bắt người học nhập địa chỉ nhận sách ngay ở bước tạo tài khoản, chỉ hỏi khi họ đặt mua bản in. Thiết kế này giúp giảm dữ liệu tồn tại trong hệ thống và giảm cản trở đối với người dùng chỉ sử dụng tính năng số.

Lưu ý: trì hoãn thu thập không giải quyết mọi vấn đề. Khi người dùng cuối cùng cung cấp dữ liệu, vẫn phải có mục đích, nhãn phân loại, giới hạn truy cập và retention tương ứng.

### 4.3. Chọn độ chi tiết thấp nhất đủ sử dụng

| Nhu cầu | Độ chi tiết có thể dư thừa | Dạng đầu vào ít hơn nếu phù hợp |
| --- | --- | --- |
| Kiểm tra đủ điều kiện theo ngưỡng tuổi | Ngày/tháng/năm sinh và giấy tờ định danh lưu lâu dài | Trạng thái đã đủ điều kiện được xác minh bằng quy trình phù hợp |
| Chọn ngôn ngữ giao diện | Quốc tịch, nơi sinh | Mã ngôn ngữ người dùng chọn |
| Tổng hợp nhu cầu theo khu vực | Địa chỉ chính xác, vị trí liên tục | Tỉnh/thành hoặc vùng được chọn |
| Hiển thị tên cho người cùng nhóm | Họ tên pháp lý | Tên hiển thị |
| Tra cứu đơn hàng | Toàn bộ hồ sơ khách hàng | Mã đơn và điều kiện xác thực thích hợp |
| Đếm người sử dụng tính năng | Toàn bộ lịch sử thao tác theo danh tính | Số đếm đã tổng hợp, nếu đáp ứng mục đích |

**Không được nhầm “giảm chi tiết” với “đã ẩn danh”.** Một trường tưởng như ít nhạy cảm vẫn có thể giúp tái nhận diện khi kết hợp với các nguồn khác. Cần xem xét rủi ro của toàn bộ tập dữ liệu dẫn xuất.

### 4.4. Xử lý tạm thời thay vì lưu vĩnh viễn

Một số dữ liệu chỉ cần đi qua luồng xử lý:

- Mã OTP cần để xác minh tại một thời điểm, sau đó hết hạn; không cần giữ plaintext vô thời hạn.
- Ảnh giấy tờ trong quy trình xác minh có thể được một hệ thống được phê duyệt xử lý để trả kết quả xác minh; bên sử dụng nên xem có thể chỉ giữ kết quả và bằng chứng tối thiểu theo nghĩa vụ hay không.
- Dữ liệu kỹ thuật dùng phát hiện sự cố có thể được giữ ngắn hạn và tự động hết hạn, thay vì đi vào kho phân tích lâu dài.

Kỹ thuật này yêu cầu xử lý lỗi và retry cẩn thận. Dữ liệu chỉ được xử lý tạm thời vẫn có thể rơi vào log, trace, hàng đợi hoặc bản dump nếu đường đi chưa được kiểm soát.

### 4.5. Tách “phải có” khỏi “tùy chọn”

Một trường `optional` vẫn là dữ liệu được thu thập nếu người dùng điền vào. Vì thế, đánh dấu tùy chọn không thay thế việc xác định mục đích và thời hạn lưu giữ. Đối với trường bổ sung, giao diện cần giải thích rõ lợi ích, không dùng lời nhắc gây hiểu nhầm, và phải hoạt động hợp lý nếu người dùng không cung cấp.

Nếu nghiệp vụ có nhiều phương thức tương đương, có thể thu thập **một trong các đầu vào thay thế** thay vì tất cả. Ví dụ, khi xác minh tài khoản hỗ trợ email hoặc ứng dụng xác thực, không nhất thiết luôn bắt buộc thêm số điện thoại. Mỗi phương thức cần được đánh giá riêng về mức an toàn và tính khả dụng.

## 5. Tối thiểu hóa trong thiết kế hệ thống

### 5.1. Mô hình luồng dữ liệu trước khi viết biểu mẫu

Hãy xác định từng thành phần sẽ nhận dữ liệu trong toàn bộ hành trình:

```mermaid
flowchart LR
    A["Người dùng"] -->|Trường cần cho bước hiện tại| B["Giao diện / API"]
    B -->|Kiểm tra và chuẩn hóa| C["Xử lý nghiệp vụ"]
    C -->|Chỉ dữ liệu cần lưu| D[("Kho dữ liệu")]
    C -->|Chỉ kết quả cần thiết| E["Dịch vụ phụ thuộc"]
    C -->|Mã sự kiện và thuộc tính an toàn| F["Log / Audit"]
    D --> G["Retention / Xóa / Backup"]
    E --> H["Giới hạn mục đích, người nhận"]
```

Mỗi mũi tên là một quyết định về phạm vi chia sẻ. Ví dụ, dịch vụ gửi email cần địa chỉ nhận và nội dung gửi; nó thường không cần số căn cước, lịch sử mua hàng hoặc mọi trường của đối tượng `User`.

### 5.2. API chỉ nhận trường được phép

Giả sử endpoint đăng ký người học chỉ cần email và tên hiển thị. Thiết kế API nên định nghĩa rõ đầu vào được chấp nhận thay vì dùng một đối tượng hồ sơ lớn có hàng chục trường:

```json
{
  "email": "learner@example.test",
  "displayName": "Minh"
}
```

Trong Java, có thể dùng DTO chuyên biệt và xác thực đầu vào:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record RegisterLearnerRequest(
    @NotBlank @Email String email,
    @NotBlank @Size(max = 80) String displayName
) {}
```

DTO này chỉ thể hiện hai trường phục vụ luồng đăng ký minh họa; hệ thống thực tế còn cần cơ chế xác minh email, kiểm soát lạm dụng, quản lý phiên và xác định dữ liệu an ninh tối thiểu theo rủi ro. Việc rút gọn DTO không thay thế các kiểm soát đó.

Các lưu ý triển khai:

1. **Allowlist trường đầu vào:** từ chối hoặc xử lý nghiêm các thuộc tính ngoài schema theo chính sách; không ánh xạ tùy tiện request vào entity chứa nhiều thông tin nhạy cảm.
2. **Không ghi nguyên request body:** validation error và exception handler không nên xuất toàn bộ payload ra log.
3. **Không tự bổ sung trường qua SDK:** analytics, error monitoring và session replay cần được rà soát vì có thể thu giá trị biểu mẫu ngoài ý định.
4. **Tách DTO cho từng mục đích:** đăng ký, đặt sách, thay đổi phương thức liên lạc và xác minh danh tính có bộ trường khác nhau.

### 5.3. Truy vấn và phản hồi chỉ mang dữ liệu cần sử dụng

Giả sử danh sách khóa học chỉ cần mã, tiêu đề và trạng thái đăng ký. Truy vấn có phép chiếu rõ ràng sẽ giúp tránh đưa toàn bộ hồ sơ người học vào luồng:

```sql
SELECT course_id, course_title, enrollment_status
FROM learner_course_view
WHERE learner_id = :authenticated_learner_id;
```

Điều kiện `:authenticated_learner_id` phải được xác định từ ngữ cảnh danh tính đáng tin cậy ở backend, không tin giá trị `learner_id` do người gọi tự khai. Phép chiếu trường hỗ trợ tối thiểu hóa, còn phân quyền cần kiểm tra riêng.

Tương tự, phản hồi của API không nên trả toàn bộ entity rồi yêu cầu frontend ẩn trường. Khi dữ liệu thô đã ra khỏi vùng kiểm soát tin cậy, việc ẩn bằng CSS hoặc JavaScript không ngăn được truy cập qua công cụ phát triển trình duyệt hay cache.

### 5.4. Masking, tokenization và tổng hợp: dùng đúng mục đích

- **Masking:** che một phần giá trị khi hiển thị; phù hợp khi người dùng cần nhận ra một số thông tin nhưng không cần toàn bộ. Ví dụ hiển thị số điện thoại ở dạng `******1234`. Giá trị đầy đủ có thể vẫn được lưu ở backend, nên masking không đồng nghĩa đã giảm thu thập.
- **Tokenization:** thay giá trị bằng mã tham chiếu để các hệ thống chỉ xử lý mã nếu có thể. Kho ánh xạ và khả năng truy xuất giá trị gốc vẫn cần bảo vệ.
- **Pseudonymization:** thay định danh bằng mã có thể liên kết lại theo điều kiện nhất định; dữ liệu sau xử lý có thể vẫn là dữ liệu cá nhân.
- **Tổng hợp:** chỉ truyền số liệu ở mức nhóm, nhưng cần đánh giá khả năng suy luận, nhất là các nhóm quá nhỏ.
- **Ẩn danh hóa:** chỉ có cơ sở xem dữ liệu không còn định danh cá nhân khi đã đánh giá rủi ro tái nhận diện theo hoàn cảnh thực tế; đổi tên cột, băm đơn giản hoặc bỏ họ tên chưa đủ.

Các kỹ thuật này góp phần giảm phạm vi lộ dữ liệu, nhưng cần phân biệt ba câu hỏi: **có cần thu giá trị gốc không, có cần lưu giá trị gốc không và có cần đưa giá trị gốc cho bên nhận không**. Một hệ thống có thể trả lời “có” cho câu đầu nhưng “không” cho hai câu sau.

## 6. Thu thập tối thiểu xuyên suốt vòng đời

Tối thiểu hóa không kết thúc ở form đăng ký. Dữ liệu có thể nhân lên qua database, cache, queue, event, log, data lake, dashboard, bản xuất, bản sao lưu và dữ liệu kiểm thử. Nếu một lần thu thập tạo ra mười bản sao không cần thiết, mục tiêu hạn chế rủi ro vẫn chưa đạt.

| Giai đoạn | Nguyên tắc áp dụng | Ví dụ thực hiện |
| --- | --- | --- |
| Thiết kế/kiểm kê | Liên kết từng dữ liệu với mục đích, owner và người nhận | Data inventory, bảng mục đích-trường |
| Thu thập | Chỉ trường cần, thời điểm cần, độ chi tiết vừa đủ | Form theo bước, DTO allowlist, tùy chọn thay thế |
| Xử lý | Chỉ dùng dữ liệu cho tác vụ được phép | Quyền theo mục đích; dữ liệu tạm trong bộ nhớ |
| Lưu trữ | Hạn chế các bản ghi và bản sao không cần thiết | Trường dữ liệu cụ thể, mã tham chiếu, tách kho nhạy cảm |
| Chia sẻ | Chỉ chuyển dữ liệu bên nhận cần | Projection, masking, hợp đồng/API có schema cụ thể |
| Giám sát/log | Ghi thông tin phục vụ vận hành, hạn chế payload nhạy cảm | Correlation ID, mã lỗi, trạng thái; lọc PII |
| Phân tích/kiểm thử | Dùng tập dữ liệu giảm chi tiết hoặc tổng hợp phù hợp | Dữ liệu tổng hợp/tổng hợp giả lập, dữ liệu được xử lý bảo vệ |
| Retention và xóa | Giữ đúng thời hạn, xử lý bản sao và phục hồi | TTL, lịch xóa, kiểm tra các hệ thống dẫn xuất |

### 6.1. Log là một điểm thu thập dữ liệu

Đoạn code sau có vẻ tiện khi debug nhưng dễ vô tình nhân bản dữ liệu cá nhân, token hoặc bí mật:

```java
// Tránh: request có thể chứa dữ liệu cá nhân, token hoặc thông tin bí mật.
log.info("Register request: {}", request);
```

Thay vào đó, xác định trường có ích cho chẩn đoán, không ghi nguyên giá trị nhạy cảm:

```java
log.info(
    "registration_attempt requestId={} outcome={}",
    requestId,
    "accepted"
);
```

Giá trị `requestId` phải là định danh kỹ thuật được quản lý phù hợp; không được chứa thông tin nhạy cảm hoặc tự trở thành khóa tra cứu rộng rãi không kiểm soát. Việc điều tra sự cố có thể cần thêm dữ liệu kỹ thuật theo phạm vi và thời hạn rõ ràng, nhưng không mặc định ghi toàn bộ payload. Cũng cần lọc dữ liệu ở trace, exception, APM, message queue, audit và các hệ thống giám sát bên thứ ba.

### 6.2. Retention: “còn lưu được” không có nghĩa “còn cần”

Mỗi nhóm dữ liệu nên có các thuộc tính:

- **Mục đích lưu giữ:** phục vụ đơn đang xử lý, hậu mãi, an toàn hệ thống, nghĩa vụ kế toán hoặc căn cứ khác.
- **Điểm bắt đầu tính thời hạn:** tạo tài khoản, kết thúc giao dịch, đóng yêu cầu, hoặc sự kiện được chính sách xác định.
- **Thời hạn và điều kiện ngoại lệ:** thống nhất với yêu cầu nghiệp vụ, hợp đồng và pháp luật áp dụng; không dùng một thời hạn tùy ý cho mọi loại dữ liệu.
- **Hành động khi hết hạn:** xóa, ẩn danh hóa theo quy trình phù hợp, hoặc chuyển sang trạng thái hạn chế sử dụng nếu có căn cứ tiếp tục lưu.
- **Bản sao cần xử lý:** cache, index, file xuất, backup, môi trường thử nghiệm và bên nhận đã được chia sẻ.

Ví dụ minh họa về cấu hình có thể kiểm tra:

```yaml
data_policy:
  field: email_verification_token
  purpose: verify_email
  collection_point: email_verification
  storage: transient
  expiry_trigger: token_expired_or_used
  log_raw_value: false
  allowed_recipients: [verification_service]
```

Đây là cấu trúc khái niệm để bàn về yêu cầu; chưa phải cấu hình dùng trực tiếp cho một framework cụ thể. Với token, thời hạn hết hiệu lực, cơ chế lưu giá trị xác minh và khả năng vô hiệu hóa cần được thiết kế phù hợp với rủi ro an ninh. Không lưu token dạng thô trong log hoặc bản xuất.

**Ngoại lệ chính đáng:** có trường hợp dữ liệu cần giữ phục vụ tranh chấp, kiểm toán, phòng chống gian lận hoặc nghĩa vụ pháp luật. Khi đó, cần ghi rõ cơ sở, phạm vi và thời hạn; không nên dùng một ngoại lệ để kéo dài mọi dữ liệu của tài khoản vô hạn.

### 6.3. Bản sao, môi trường thử nghiệm và dữ liệu dẫn xuất

Nếu cần dữ liệu để phát triển hoặc kiểm thử, ưu tiên **dữ liệu tổng hợp giả lập** đáp ứng các tình huống của phần mềm. Nếu phải dùng bản trích từ sản xuất, cần có đánh giá rủi ro, giảm định danh/masking phù hợp, kiểm soát truy cập và retention riêng. Một bản sao đã thay tên nhưng còn ngày sinh, địa chỉ và mã khách hàng có thể vẫn tái nhận diện được.

Các event và hệ thống phân tích cũng cần hợp đồng dữ liệu rõ ràng. Thay vì phát sự kiện `UserUpdated` chứa toàn bộ hồ sơ, có thể phát sự kiện chỉ gồm định danh kỹ thuật, loại thay đổi và metadata tối thiểu, nếu consumer vẫn hoàn thành nhiệm vụ. Mỗi consumer phải được xem xét theo mục đích nhận dữ liệu.

Với backup, kế hoạch xóa có thể cần lộ trình kỹ thuật riêng. Không nên tuyên bố “đã xóa hoàn toàn” khi dữ liệu vẫn còn trong bản sao lưu có thể phục hồi. Cần có thời hạn, cơ chế hạn chế truy cập, quy trình phục hồi và biện pháp tránh tái xuất hiện dữ liệu đã hết hạn.

## 7. Tình huống thực hành: nền tảng học trực tuyến

### 7.1. Yêu cầu ban đầu

Một nhóm phát triển đề xuất biểu mẫu đăng ký gồm mười trường:

1. Email.
2. Mật khẩu.
3. Họ tên pháp lý.
4. Tên hiển thị.
5. Ngày sinh.
6. Số điện thoại.
7. Địa chỉ cư trú.
8. Nghề nghiệp.
9. Trình độ học tập.
10. Ảnh giấy tờ tùy thân.

Trong bản phát hành đầu tiên, sản phẩm chỉ có ba tính năng: tạo tài khoản, truy cập khóa học miễn phí và hiển thị tên trong thảo luận. Đội sản phẩm dự kiến mở thêm lớp có điều kiện độ tuổi, giao tài liệu in và chứng chỉ xác minh danh tính ở các phiên bản sau.

Nếu lấy tương lai làm lý do yêu cầu đủ mười trường ngay hôm nay, số lượng dữ liệu nhạy cảm tích lũy lớn hơn nhu cầu của bản phát hành hiện tại.

### 7.2. Tái thiết kế theo từng mục đích

| Tính năng | Dữ liệu thực sự cần xem xét | Cách thu thập hợp lý |
| --- | --- | --- |
| Đăng ký và liên hệ qua email | Email và thông tin xác minh liên quan | Thu tại đăng ký, xác minh; không yêu cầu điện thoại nếu không cần |
| Đăng nhập | Bằng chứng xác thực theo phương thức đã chọn | Nếu dùng mật khẩu thì lưu dạng dẫn xuất an toàn; nếu dùng liên kết đăng nhập/SSO thì không cần thu mật khẩu riêng |
| Thảo luận trong lớp | Tên hiển thị | Cho chọn bí danh phù hợp; không bắt buộc họ tên pháp lý |
| Khóa học miễn phí thông thường | Mã tài khoản và thông tin tiến độ cần thiết | Không cần địa chỉ cư trú hay ảnh giấy tờ |
| Khóa học có điều kiện tuổi | Kết quả kiểm tra đủ điều kiện | Thu khi đăng ký khóa đó và đánh giá phương thức chứng minh phù hợp |
| Giao sách bản in | Địa chỉ nhận và kênh liên lạc cần thiết | Thu khi người dùng đặt sách; chỉ chia sẻ thông tin cần cho giao nhận |
| Cấp chứng chỉ cần xác minh danh tính | Thông tin/bằng chứng theo yêu cầu chứng chỉ | Luồng riêng khi yêu cầu chứng chỉ; kiểm soát nghiêm ngặt việc lưu bằng chứng |
| Cá nhân hóa gợi ý học tập | Sở thích hoặc tiến độ có liên quan | Xem xét dùng tín hiệu đã có và cho phép người dùng điều chỉnh; tránh thu đặc điểm cá nhân không cần |

Kết quả thiết kế có thể là biểu mẫu đăng ký ngắn gồm **email và tên hiển thị**, cùng phương thức xác thực phù hợp. Khi người dùng mua sách, ứng dụng mới thu địa chỉ giao nhận. Khi người dùng tham gia một chương trình có điều kiện đặc biệt, ứng dụng mới thực hiện bước xác minh tương ứng.

Đây là **mô hình theo mục đích**. Nó giúp dữ liệu đủ cho tính năng hiện hành và vẫn có cách mở rộng khi nghiệp vụ thật sự xuất hiện.

### 7.3. Không giảm chất lượng hoặc an toàn

Rút gọn biểu mẫu không được gây ra các lỗ hổng mới. Ví dụ:

- Không bỏ xác thực chỉ để giảm trường: lựa chọn phương thức xác thực an toàn, hạn chế mật khẩu hoặc bí mật phải lưu nếu có thể.
- Không bỏ dữ liệu giao hàng bắt buộc với đơn hàng vật lý: hỏi đúng lúc và chỉ chia sẻ với bên giao nhận.
- Không bỏ bằng chứng cần thiết theo nghĩa vụ chứng chỉ: thu qua luồng riêng, giới hạn người xem và thời hạn.
- Không bỏ hoàn toàn tín hiệu chống lạm dụng: xác định tín hiệu kỹ thuật tối thiểu dựa trên rủi ro, tránh thu vết thiết bị và vị trí quá chi tiết một cách vô hạn.
- Không ép người dùng cung cấp trường không liên quan chỉ vì hệ thống đang có sẵn cột dữ liệu.

Nếu sau khi bỏ một trường, tỷ lệ giao hàng thất bại hoặc tỷ lệ không thể xác minh tăng đáng kể, hãy điều tra căn nguyên. Có thể cần khôi phục một trường thực sự cần thiết, cải thiện kiểm tra hợp lệ hoặc bổ sung phương thức thay thế. **Tối thiểu hóa là tối ưu có ràng buộc**, có đo lường và điều chỉnh, không phải phong trào giảm số lượng trường.

### 7.4. Kiểm tra những nơi thu thập ngoài biểu mẫu

Khi thử nghiệm luồng đăng ký, nhóm phát triển phát hiện:

- SDK phân tích tự động ghi sự kiện chứa nội dung trường `displayName`.
- Middleware log nguyên JSON của yêu cầu khi lỗi validation.
- Sự kiện `LearnerRegistered` truyền cả đối tượng người dùng cho nhiều consumer.
- Một bảng dữ liệu kiểm thử được sao chép từ dữ liệu sản xuất cũ.

Sửa biểu mẫu không giải quyết các vấn đề này. Nhóm cần chỉnh cấu hình SDK, dùng allowlist trong log, thu nhỏ schema sự kiện và thay dữ liệu thử nghiệm bằng bộ phù hợp. Kết quả mới thực sự làm giảm lượng dữ liệu được thu thập, sao chép và lưu giữ ở cấp hệ thống.

## 8. Đánh giá thế nào để biết “ít hơn” vẫn “đủ”?

Cần theo dõi **cả hiệu quả nghiệp vụ lẫn mức giảm dữ liệu**. Nếu chỉ tối ưu số trường, hệ thống có thể trở nên thiếu thông tin, kém an toàn hoặc đẩy gánh nặng sang các bước xử lý thủ công.

| Góc nhìn | Chỉ số minh họa | Ý nghĩa |
| --- | --- | --- |
| Độ đủ nghiệp vụ | Tỷ lệ hoàn tất đăng ký, giao hàng thành công, lỗi xác minh do thiếu dữ liệu | Phát hiện việc giảm trường gây gián đoạn chức năng |
| Chất lượng đầu vào | Tỷ lệ trường bắt buộc hợp lệ, số lượt yêu cầu bổ sung thông tin | Kiểm tra dữ liệu được thu có thực sự sử dụng được |
| Mức tối thiểu khi thu | Số trường có căn cứ mục đích, tỷ lệ trường không cần/không dùng được loại bỏ | Đánh giá phần dữ liệu thừa |
| Mức tối thiểu khi chia sẻ | Số thuộc tính trong từng API/event/export, số consumer nhận dữ liệu thô | Kiểm soát phạm vi người nhận và mức chi tiết |
| Retention | Tỷ lệ bản ghi hết hạn đã xử lý, số bản sao chưa có chủ sở hữu/thời hạn | Giảm thời gian dữ liệu tồn tại ngoài nhu cầu |
| Log và môi trường thử nghiệm | Số phát hiện payload nhạy cảm trong log, tỷ lệ bộ test dùng dữ liệu tổng hợp | Kiểm tra các kênh sao chép thường bị bỏ sót |
| Rủi ro | Sự cố lộ dữ liệu, truy cập vượt phạm vi, các trường hợp không đáp ứng nghĩa vụ | Đánh giá hậu quả thực tế của thiết kế |

Các chỉ số cần được xem trong cùng bối cảnh. Tỷ lệ lỗi xác minh tăng không tự động chứng minh cần thu nhiều dữ liệu hơn; nguyên nhân có thể là cách xác minh, chất lượng UX hoặc lỗi kiểm tra đầu vào. Ngược lại, số trường giảm mạnh cũng không tự động chứng minh mức bảo vệ tốt hơn nếu bản ghi log và bản xuất vẫn chứa payload đầy đủ.

### 8.1. Thử nghiệm phương án thay thế

Giả sử nhóm muốn bỏ số điện thoại khỏi đăng ký, chuyển sang email:

1. Xác định chức năng số điện thoại đang phục vụ: đăng nhập, phục hồi tài khoản, xác minh hoặc thông báo.
2. Kiểm tra phương thức thay thế có đáp ứng yêu cầu an toàn, phục hồi và trải nghiệm cho nhóm người dùng liên quan không.
3. Đo tỷ lệ hoàn tất đăng ký, tỷ lệ phục hồi thành công, rủi ro chiếm đoạt tài khoản và các sự cố hỗ trợ.
4. Chọn phương án thu ít dữ liệu nhất vẫn đáp ứng tiêu chí đã đặt ra.
5. Cập nhật tài liệu mục đích, schema, quyền truy cập và retention theo quyết định.

Nếu phương thức thay thế không đáp ứng an toàn hoặc khả năng phục hồi, cần điều chỉnh. Không nên tuyên bố rằng mọi hệ thống đều có thể bỏ số điện thoại trong mọi hoàn cảnh.

## 9. Các nhầm lẫn phổ biến

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Ít dữ liệu nhất luôn tốt nhất.” | Có thể thiếu dữ liệu thiết yếu để thực hiện chức năng hoặc đáp ứng nghĩa vụ | Thu ít nhất **trong phạm vi vẫn đủ cho mục đích hợp lệ** |
| “Đã có sự đồng ý là có thể thu mọi thứ.” | Sự đồng ý, nơi áp dụng, không tự chứng minh mọi dữ liệu đều cần hoặc việc sử dụng không giới hạn | Xác định mục đích, căn cứ phù hợp và giới hạn cần thiết cho từng loại dữ liệu |
| “Đặt trường thành tùy chọn là đã tối thiểu hóa.” | Người dùng vẫn có thể cung cấp; hệ thống vẫn lưu, chia sẻ và phải bảo vệ | Đánh giá có cần đưa trường vào sản phẩm ngay từ đầu không |
| “Không có trường trên giao diện thì ứng dụng không thu thập.” | SDK, IP, cookie, log, trace và sự kiện có thể thu ngầm | Kiểm kê mọi điểm thu và luồng đi của dữ liệu |
| “Ẩn số điện thoại ở frontend là đủ.” | Payload thô có thể đã tới trình duyệt hoặc hệ thống khác | Lọc/masking tại lớp xử lý tin cậy trước khi dữ liệu được trả ra |
| “Dữ liệu đã mã hóa thì có thể giữ mãi.” | Mã hóa bảo vệ tính bí mật nhưng không xóa bỏ yêu cầu về mục đích và retention | Mã hóa kết hợp với giới hạn thu thập, phân quyền và xóa đúng hạn |
| “Có thể thu trước để làm AI hoặc analytics về sau.” | Mục đích mơ hồ làm mở rộng dữ liệu và rủi ro ngoài nhu cầu hiện tại | Định nghĩa mục đích phân tích cụ thể, mức tổng hợp và dữ liệu cần thiết |
| “Bỏ khỏi database là xong.” | Cache, event, log, backup và bản sao kiểm thử có thể còn dữ liệu | Quản lý lineage, retention và quy trình xóa trên toàn bộ vòng đời |

## 10. Bài tập tự kiểm tra

Một ứng dụng đặt lịch tư vấn trực tuyến muốn thu các trường sau ngay ở màn hình đặt lịch: email, họ tên pháp lý, biệt danh, số điện thoại, địa chỉ nhà, ngày sinh, ghi chú nội dung cần tư vấn và ảnh giấy tờ. Người dùng chỉ đặt một cuộc gọi video với chuyên viên; chưa có yêu cầu thanh toán hoặc xác minh danh tính đặc biệt.

Hãy thử trả lời:

1. Trường nào thực sự cần cho việc đặt và tổ chức cuộc gọi? Có lựa chọn nào thay thế được không?
2. Nội dung ghi chú tự do có thể chứa dữ liệu nhạy cảm nào? Có nên đưa hướng dẫn và giới hạn nội dung người dùng nhập không?
3. Có cần lưu địa chỉ nhà và ảnh giấy tờ ngay khi đặt lịch không? Nếu một loại buổi tư vấn cần xác minh, nên tổ chức luồng bổ sung thế nào?
4. Chuyên viên cần nhận các trường nào trước cuộc gọi? Dịch vụ gửi thông báo cần nhận các trường nào?
5. Dữ liệu đặt lịch, lịch sử cuộc gọi, log và bản sao lưu nên được quản lý retention theo mục đích nào?

**Gợi ý đối chiếu:** email hoặc một kênh liên hệ thích hợp có thể cần để gửi thông tin buổi tư vấn; tên hiển thị có thể đủ cho lịch hẹn; họ tên pháp lý, địa chỉ và giấy tờ cần được chứng minh bằng yêu cầu riêng nếu có. Ghi chú chỉ nên thu trong phạm vi cần chuẩn bị tư vấn, với hướng dẫn rõ ràng và chính sách xử lý dữ liệu nhạy cảm. Không có bộ đáp án áp dụng cho mọi dịch vụ, vì những quy trình tư vấn thuộc lĩnh vực chịu điều chỉnh đặc biệt có thể có nghĩa vụ khác.

### Checklist trước khi phát hành một luồng thu thập

- [ ] Mỗi trường có mục đích sử dụng cụ thể và người chịu trách nhiệm.
- [ ] Có bằng chứng rằng trường bắt buộc thực sự cần cho chức năng, an toàn hoặc nghĩa vụ áp dụng.
- [ ] Đã xem xét phương án ít nhạy cảm hơn, giảm độ chi tiết và trì hoãn thu thập.
- [ ] Schema API giới hạn đầu vào; phản hồi và event chỉ truyền các trường cần thiết.
- [ ] Có nhãn phân loại, quyền truy cập và phạm vi người nhận đối với dữ liệu nhạy cảm.
- [ ] Log, trace, SDK phân tích và dữ liệu kiểm thử không vô tình sao chép payload nhạy cảm.
- [ ] Retention được xác định theo mục đích; có quy trình hết hạn/xóa và xử lý bản sao.
- [ ] Các chỉ số nghiệp vụ và an toàn vẫn đạt yêu cầu sau khi giảm dữ liệu.
- [ ] Các thay đổi về mục đích, bên nhận hoặc thời hạn đều được đánh giá lại.

## 11. Ghi nhớ cốt lõi

**Tối thiểu hóa là quyết định thiết kế có căn cứ**, bắt đầu trước khi tạo biểu mẫu và tiếp tục cho đến khi dữ liệu được xóa đúng quy trình. Hỏi “có thể thu được những gì?” thường dẫn đến tập dữ liệu ngày càng lớn. Hỏi “chức năng này cần chứng minh điều gì, với lượng dữ liệu nhỏ nhất đủ và an toàn?” tạo cơ sở cho hệ thống vừa hữu ích vừa hạn chế rủi ro.

Trong phạm vi `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hãy liên kết quyết định thu thập với **kiểm kê → phân loại → mục đích → quyền truy cập và chia sẻ → masking/giảm chi tiết → retention và xóa → giám sát bản sao, log, dữ liệu kiểm thử**. Nếu thiếu một mắt xích, dữ liệu ban đầu có thể đã tối giản nhưng vẫn bị sử dụng hoặc lưu giữ quá mức.

**Tài liệu đọc thêm:** Các nguyên tắc giới hạn mục đích và tối thiểu hóa trong những khung bảo vệ dữ liệu như OECD Privacy Guidelines và các nguyên tắc quản trị dữ liệu cá nhân áp dụng theo phạm vi pháp lý; NIST Privacy Framework cho cách quản trị rủi ro quyền riêng tư; OWASP Logging Cheat Sheet cho thực hành giới hạn dữ liệu nhạy cảm trong log. Đây là định hướng khái niệm và kỹ thuật; quyết định cụ thể phải tuân thủ chính sách tổ chức và yêu cầu pháp luật hiện hành.
