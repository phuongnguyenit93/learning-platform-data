# Quy trình request và approval

Trong chương **Quy trình quản trị**, quy trình *request và approval* xác định cách một yêu cầu được khởi tạo, kiểm tra, đánh giá, phê duyệt hoặc từ chối, triển khai và lưu bằng chứng. Quy trình giúp bảo đảm quyết định được đưa ra bởi đúng người, dựa trên thông tin đầy đủ và trong giới hạn thẩm quyền đã được tổ chức quy định.

Trong module **SECURITY_GOVERNANCE_RISK**, quy trình này hỗ trợ quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động đến lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Các yêu cầu như chấp nhận rủi ro, xin ngoại lệ chính sách, thay đổi kiểm soát, phê duyệt phương án xử lý hoặc cấp nguồn lực cần có chủ sở hữu, căn cứ, người phê duyệt và bằng chứng phục vụ quyết định cũng như kiểm toán.

## 1. Request và approval là gì?

**Request** là yêu cầu chính thức đề nghị tổ chức xem xét hoặc cho phép thực hiện một hành động, thay đổi hoặc quyết định. **Approval** là quyết định chấp thuận của vai trò có thẩm quyền sau khi xem xét thông tin, rủi ro, tác động và điều kiện liên quan.

Một quy trình request và approval thường trả lời các câu hỏi:

- Ai được quyền gửi yêu cầu và yêu cầu phải có thông tin gì?
- Ai kiểm tra tính đầy đủ và xác định đúng loại yêu cầu?
- Ai đánh giá tác động, rủi ro và nghĩa vụ tuân thủ?
- Ai có quyền phê duyệt, từ chối, yêu cầu bổ sung hoặc chuyển cấp?
- Điều kiện nào phải được đáp ứng trước khi triển khai?
- Yêu cầu được theo dõi, hết hạn và đóng như thế nào?
- Bằng chứng nào cần lưu để chứng minh quyết định và việc thực hiện?

Quy trình có thể áp dụng cho nhiều loại yêu cầu, nhưng không phải yêu cầu nào cũng cần cùng một cấp phê duyệt. Mức độ kiểm tra và thẩm quyền cần tương xứng với tác động, mức rủi ro, phạm vi và nghĩa vụ của tổ chức.

## 2. Những loại yêu cầu thường gặp trong governance bảo mật

Tổ chức nên xác định danh mục yêu cầu để người gửi chọn đúng loại và hệ thống có thể áp dụng luồng xử lý phù hợp.

| Loại yêu cầu | Mục đích | Thông tin hoặc đầu ra cần có |
|---|---|---|
| Chấp nhận rủi ro (risk acceptance) | Đề nghị chấp nhận rủi ro còn lại trong một phạm vi và thời hạn xác định | Hồ sơ rủi ro, tác động, phương án đã xem xét, lý do, người chịu trách nhiệm và ngày rà soát |
| Ngoại lệ chính sách hoặc tiêu chuẩn | Xin phép tạm thời không đáp ứng một yêu cầu đã ban hành | Điều khoản, lý do, phạm vi, biện pháp bù đắp, thời hạn và kế hoạch khắc phục |
| Thay đổi kiểm soát | Đề nghị triển khai, thay thế hoặc điều chỉnh một biện pháp kiểm soát | Mục tiêu kiểm soát, thiết kế, tác động, chủ sở hữu và kế hoạch kiểm thử |
| Kế hoạch xử lý rủi ro | Xin phê duyệt phương án giảm thiểu, tránh, chuyển giao hoặc xử lý rủi ro | Phương án, chi phí, lợi ích, nguồn lực, mốc thực hiện và rủi ro còn lại |
| Cấp nguồn lực bảo mật | Đề nghị ngân sách, nhân sự, công cụ hoặc dịch vụ để xử lý rủi ro | Căn cứ kinh doanh, mức rủi ro, lựa chọn, chi phí vòng đời và kết quả mong đợi |
| Đánh giá nhà cung cấp | Xin phê duyệt sử dụng hoặc tiếp tục sử dụng nhà cung cấp có liên quan đến dữ liệu hoặc hệ thống | Phạm vi dịch vụ, dữ liệu, kết quả thẩm định, điều khoản và biện pháp giám sát |
| Phân loại hoặc thay đổi tài sản | Đề nghị xác nhận chủ sở hữu, mức phân loại hoặc yêu cầu bảo vệ | Mô tả tài sản, dữ liệu, mục đích, phụ thuộc và tác động |
| Thay đổi quyền truy cập nhạy cảm | Xin cấp, sửa hoặc gia hạn quyền truy cập có tác động đáng kể | Danh tính, mục đích, phạm vi quyền, thời hạn và phê duyệt của chủ sở hữu |

Danh mục cần đủ rõ để phân biệt yêu cầu thông thường với yêu cầu có thể làm thay đổi mức rủi ro. Chẳng hạn, yêu cầu cấp quyền truy cập theo vai trò đã chuẩn hóa có thể đi theo luồng vận hành; yêu cầu cấp quyền quản trị rộng hoặc kéo dài ngoài thời hạn chuẩn cần được đánh giá và phê duyệt ở cấp phù hợp.

## 3. Nguyên tắc thiết kế quy trình

Một quy trình request và approval đáng tin cậy cần tuân theo các nguyên tắc sau:

1. **Một yêu cầu có một mã định danh:** mọi trao đổi, tài liệu và quyết định liên quan có thể được truy xuất về cùng hồ sơ.
2. **Thông tin đủ để quyết định:** yêu cầu nêu rõ mục đích, phạm vi, tài sản, tác động, thời hạn và người chịu trách nhiệm.
3. **Đúng thẩm quyền:** người phê duyệt được xác định theo loại yêu cầu, mức rủi ro, hạn mức và văn bản ủy quyền.
4. **Tách biệt hợp lý:** người đề xuất không tự phê duyệt yêu cầu của mình khi cần kiểm soát độc lập.
5. **Đánh giá theo rủi ro:** yêu cầu có tác động lớn cần được xem xét sâu hơn và nâng cấp đúng cấp.
6. **Quyết định có điều kiện rõ ràng:** phê duyệt phải nêu phạm vi, thời hạn, điều kiện và tiêu chí hoàn thành nếu có.
7. **Không triển khai trước khi được phép:** hành động cần phê duyệt phải chờ quyết định hợp lệ, trừ quyền khẩn cấp đã được quy định.
8. **Có thể kiểm tra:** mọi bước quan trọng đều để lại dấu vết về người thực hiện, thời điểm, nội dung và kết quả.
9. **Theo dõi đến khi đóng:** phê duyệt không kết thúc trách nhiệm; cần kiểm tra việc triển khai và rủi ro còn lại.
10. **Rà soát khi bối cảnh thay đổi:** yêu cầu, ngoại lệ và quyết định có thời hạn phải được xem xét lại khi giả định ban đầu không còn đúng.

## 4. Vai trò và trách nhiệm

Tên chức danh có thể khác nhau giữa các tổ chức. Điều quan trọng là xác định rõ vai trò đề xuất, đánh giá, quyết định, thực hiện và giám sát.

| Vai trò | Trách nhiệm trong quy trình |
|---|---|
| Người yêu cầu (requester) | Nêu nhu cầu, mục đích, phạm vi, thời hạn và cung cấp thông tin chính xác |
| Quản lý trực tiếp hoặc chủ sở hữu nghiệp vụ | Xác nhận nhu cầu, mức độ cần thiết và tác động đến hoạt động |
| Chủ sở hữu tài sản hoặc dữ liệu | Xác nhận giá trị, phân loại, yêu cầu bảo vệ và phạm vi sử dụng |
| Chủ sở hữu rủi ro (risk owner) | Đánh giá rủi ro, đề xuất phương án và chịu trách nhiệm về rủi ro còn lại trong phạm vi được giao |
| Chủ sở hữu kiểm soát (control owner) | Đánh giá tác động đến kiểm soát, xác nhận khả năng vận hành và bằng chứng |
| Bộ phận an ninh thông tin / quản trị rủi ro | Tư vấn phương pháp, đánh giá chuyên môn, kiểm tra tiêu chí và theo dõi rủi ro |
| Pháp chế / tuân thủ / quyền riêng tư | Đánh giá nghĩa vụ pháp lý, hợp đồng, quy định và yêu cầu bảo vệ dữ liệu |
| Người phê duyệt (approver) | Ra quyết định trong phạm vi thẩm quyền và nêu rõ điều kiện |
| Người thực hiện (implementer) | Triển khai quyết định được duyệt và cung cấp bằng chứng hoàn thành |
| Bộ phận quản lý quy trình hoặc hệ thống yêu cầu | Kiểm tra tính đầy đủ, định tuyến, theo dõi SLA và lưu hồ sơ |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế và vận hành của quy trình theo phạm vi kiểm toán |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng với yêu cầu rủi ro cao cần xem xét tách người đề xuất, người đánh giá và người phê duyệt. Người tư vấn chuyên môn không mặc nhiên có quyền chấp nhận rủi ro nghiệp vụ. Người thực hiện thay đổi kỹ thuật cũng không tự động có quyền phê duyệt thay đổi đó.

## 5. Thông tin tối thiểu của một request

Một biểu mẫu hoặc hệ thống tiếp nhận nên yêu cầu các trường đủ để phân loại, đánh giá và quyết định. Không nên yêu cầu thông tin không cần thiết khiến quy trình trở nên nặng nề, nhưng các trường quan trọng không được bỏ qua.

| Trường | Nội dung cần ghi |
|---|---|
| Mã yêu cầu | Mã định danh duy nhất do hệ thống cấp |
| Loại yêu cầu | Chấp nhận rủi ro, ngoại lệ, thay đổi kiểm soát, cấp nguồn lực hoặc loại khác |
| Người yêu cầu | Tên, đơn vị, vai trò và thông tin liên hệ |
| Mục đích | Vấn đề cần giải quyết và kết quả mong muốn |
| Phạm vi | Tài sản, dữ liệu, hệ thống, quy trình, đơn vị hoặc nhà cung cấp liên quan |
| Căn cứ | Hồ sơ rủi ro, sự cố, phát hiện kiểm toán, yêu cầu nghiệp vụ hoặc nghĩa vụ áp dụng |
| Tác động | Tác động đến bí mật, toàn vẹn, sẵn sàng, khách hàng, vận hành, tài chính và tuân thủ |
| Thời hạn | Ngày bắt đầu, ngày kết thúc hoặc thời điểm cần quyết định |
| Phương án | Các lựa chọn đã xem xét và phương án được đề xuất |
| Biện pháp bảo vệ | Kiểm soát hiện có, biện pháp bù đắp và cách giám sát |
| Chủ sở hữu | Người chịu trách nhiệm về rủi ro hoặc kết quả sau quyết định |
| Tài liệu đính kèm | Đánh giá rủi ro, sơ đồ, báo cáo, hợp đồng hoặc bằng chứng liên quan |

Với yêu cầu ngoại lệ hoặc chấp nhận rủi ro, cần có lý do không thể đáp ứng yêu cầu chuẩn, phạm vi chính xác, rủi ro còn lại, phương án thay thế, thời hạn và kế hoạch khắc phục. Cụm từ “do cần thiết cho kinh doanh” chưa đủ để làm căn cứ phê duyệt.

## 6. Quy trình request và approval từ đầu đến cuối

### Bước 1: Khởi tạo yêu cầu

Người yêu cầu chọn loại yêu cầu phù hợp và cung cấp thông tin tối thiểu. Hệ thống cấp mã, ghi nhận thời điểm và xác nhận đã tiếp nhận.

Yêu cầu cần mô tả kết quả mong muốn thay vì chỉ đề nghị một giải pháp đã chọn sẵn. Ví dụ, thay vì ghi “cho phép tắt MFA”, người gửi nên mô tả hệ thống cũ chưa hỗ trợ MFA, tài khoản bị ảnh hưởng, nhu cầu vận hành, thời hạn và các lựa chọn thay thế đã xem xét.

### Bước 2: Kiểm tra tính đầy đủ và hợp lệ

Đầu mối tiếp nhận kiểm tra trường bắt buộc, phạm vi, người yêu cầu và tài liệu đính kèm. Nếu thiếu thông tin, yêu cầu được trả lại để bổ sung với lý do rõ ràng.

Ở bước này cũng cần xác định yêu cầu có thuộc phạm vi quy trình hay phải chuyển sang quy trình khác, chẳng hạn xử lý sự cố khẩn cấp hoặc quản lý thay đổi.

### Bước 3: Phân loại và định tuyến

Yêu cầu được phân loại theo mức độ rủi ro, mức độ khẩn cấp, tài sản liên quan và loại quyết định. Hệ thống hoặc điều phối viên xác định các bên cần tham vấn và cấp phê duyệt theo ma trận quyền hạn.

Yêu cầu có ảnh hưởng đến dữ liệu nhạy cảm, hệ thống trọng yếu, nghĩa vụ pháp lý hoặc khẩu vị rủi ro cần được nâng cấp phù hợp.

### Bước 4: Đánh giá chuyên môn và tác động

Các chủ sở hữu và chuyên gia xem xét:

- Mục tiêu nghiệp vụ và tính cần thiết.
- Tài sản, dữ liệu, hệ thống và phụ thuộc liên quan.
- Khả năng xảy ra và tác động của rủi ro.
- Rủi ro vốn có và rủi ro còn lại dự kiến.
- Mức phù hợp với khẩu vị rủi ro và yêu cầu bắt buộc.
- Tính khả thi, chi phí và tác động vận hành.
- Các phương án thay thế và biện pháp bù đắp.
- Khả năng giám sát, kiểm tra và thu hồi quyết định.

Kết quả đánh giá cần ghi rõ dữ kiện, giả định và điểm chưa chắc chắn. Khi thông tin không đủ để đánh giá rủi ro trọng yếu, người thẩm định cần yêu cầu bổ sung hoặc trình cấp có thẩm quyền quyết định việc tiếp tục.

### Bước 5: Đề xuất quyết định

Người đánh giá tổng hợp phương án và đưa ra khuyến nghị: phê duyệt, phê duyệt có điều kiện, từ chối, yêu cầu bổ sung hoặc chuyển cấp. Khuyến nghị phải nêu căn cứ và hệ quả của từng lựa chọn.

### Bước 6: Phê duyệt theo thẩm quyền

Người phê duyệt xem xét hồ sơ và đưa ra quyết định. Quyết định có thể gồm:

- **Approved:** chấp thuận trong phạm vi và thời hạn xác định.
- **Approved with conditions:** chấp thuận khi đáp ứng các điều kiện cụ thể.
- **Rejected:** từ chối, kèm lý do và hướng xử lý tiếp theo nếu phù hợp.
- **More information required:** yêu cầu bổ sung thông tin trước khi quyết định.
- **Escalated:** chuyển cấp cao hơn do vượt thẩm quyền hoặc cần quyết định quản trị.

Phê duyệt phải được ghi nhận trong hệ thống hoặc hồ sơ chính thức. Tin nhắn không có xác thực thẩm quyền hoặc trao đổi miệng không nên được coi là bằng chứng phê duyệt chính thức, trừ khi chính sách có quy định rõ cơ chế khẩn cấp và cách hoàn thiện hồ sơ sau đó.

### Bước 7: Triển khai quyết định

Sau khi được phê duyệt, người thực hiện triển khai trong phạm vi cho phép. Nếu điều kiện tiên quyết chưa đạt, chưa được chuyển sang bước thực hiện tương ứng.

Mọi thay đổi cần tuân theo quy trình quản lý thay đổi liên quan. Người thực hiện ghi lại thời điểm, hệ thống, cấu hình hoặc hành động đã thực hiện và kết quả kiểm tra.

### Bước 8: Xác minh và theo dõi

Chủ sở hữu kiểm soát hoặc người kiểm tra độc lập xác nhận kết quả theo tiêu chí đã đặt. Với ngoại lệ, cần theo dõi biện pháp bù đắp, thời hạn và kế hoạch khắc phục. Với chấp nhận rủi ro, cần theo dõi các giả định, thay đổi và ngày đánh giá lại.

### Bước 9: Đóng yêu cầu và lưu bằng chứng

Yêu cầu chỉ được đóng khi có quyết định, bằng chứng triển khai, xác nhận điều kiện và chủ sở hữu theo dõi tiếp theo. Nếu quyết định bị từ chối hoặc hủy, hồ sơ vẫn phải lưu lý do và trạng thái cuối cùng.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Khởi tạo request"] --> B["Kiểm tra tính đầy đủ"]
    B -->|Thiếu thông tin| C["Trả lại bổ sung"]
    C --> A
    B -->|Hợp lệ| D["Phân loại và định tuyến"]
    D --> E["Đánh giá rủi ro và tác động"]
    E --> F["Đề xuất quyết định"]
    F --> G{"Đúng thẩm quyền?"}
    G -->|Không| H["Nâng cấp cấp phê duyệt"]
    H --> I["Ra quyết định"]
    G -->|Có| I
    I -->|Từ chối| J["Ghi lý do và đóng"]
    I -->|Yêu cầu bổ sung| C
    I -->|Phê duyệt| K["Triển khai điều kiện và hành động"]
    K --> L["Xác minh, theo dõi"]
    L --> M["Đóng và lưu bằng chứng"]
~~~

## 7. Đánh giá rủi ro trước khi phê duyệt

Quyết định phê duyệt cần dựa trên mức rủi ro và mục tiêu của yêu cầu. Một khung đánh giá có thể gồm:

### 7.1. Xác định tài sản và phạm vi

Ghi nhận hệ thống, dữ liệu, dịch vụ, quy trình, người dùng và nhà cung cấp bị ảnh hưởng. Xác định chủ sở hữu và mức độ quan trọng của từng tài sản.

### 7.2. Đánh giá tác động

Xem xét tác động nếu yêu cầu được chấp thuận và nếu yêu cầu bị từ chối hoặc trì hoãn. Các chiều tác động có thể gồm:

- Bí mật: dữ liệu có thể bị xem hoặc tiết lộ trái phép không?
- Toàn vẹn: dữ liệu hoặc cấu hình có thể bị thay đổi sai lệch không?
- Sẵn sàng: dịch vụ có thể gián đoạn hoặc không đáp ứng mục tiêu phục hồi không?
- Tuân thủ: có nghĩa vụ pháp lý, hợp đồng hoặc quy định nào bị ảnh hưởng không?
- Kinh doanh: doanh thu, khách hàng, hoạt động và uy tín có thể chịu tác động gì?

### 7.3. Xác định rủi ro và biện pháp xử lý

Ghi nhận mối đe dọa, điểm yếu, khả năng xảy ra, tác động và kiểm soát hiện có. Xem xét các lựa chọn tránh, giảm thiểu, chuyển giao hoặc chấp nhận rủi ro.

Một yêu cầu không nên được phê duyệt chỉ vì người gửi đã đề xuất biện pháp kỹ thuật. Cần kiểm tra biện pháp đó có thực sự xử lý nguyên nhân và giảm rủi ro đến mức chấp nhận được hay không.

### 7.4. Đối chiếu khẩu vị và hạn mức

Nếu rủi ro còn lại vượt khẩu vị hoặc giới hạn ủy quyền, yêu cầu phải được nâng cấp. Người phê duyệt cần có quyền quyết định đối với loại rủi ro và mức tác động đó.

### 7.5. Đặt điều kiện và thời hạn

Quyết định cần nêu điều kiện bắt buộc, chủ sở hữu, thời hạn hoàn thành, biện pháp giám sát và sự kiện khiến quyết định phải được xem xét lại.

## 8. Ma trận phân cấp phê duyệt

Ma trận phê duyệt giúp xác định đúng cấp quyết định. Bảng sau là ví dụ tham khảo; tổ chức phải điều chỉnh theo điều lệ, khẩu vị rủi ro và văn bản ủy quyền.

| Loại yêu cầu | Đánh giá hoặc tham vấn | Cấp phê duyệt tham khảo | Điều kiện cần lưu ý |
|---|---|---|---|
| Yêu cầu vận hành chuẩn trong quy trình đã duyệt | Quản lý trực tiếp, chủ sở hữu tài sản hoặc hệ thống | Quản lý hoặc chủ sở hữu được ủy quyền | Đúng danh mục, phạm vi và tiêu chí chuẩn |
| Thay đổi kiểm soát có tác động giới hạn | Chủ sở hữu kiểm soát, an ninh thông tin, quản lý thay đổi | Chủ sở hữu kiểm soát hoặc cấp quản lý theo phân quyền | Có đánh giá tác động và kiểm thử |
| Ngoại lệ tiêu chuẩn trong phạm vi hẹp | Chủ sở hữu tài sản, an ninh thông tin, risk owner | Cấp được ủy quyền theo chính sách ngoại lệ | Có biện pháp bù đắp, thời hạn và kế hoạch khắc phục |
| Chấp nhận rủi ro thấp hoặc trung bình | Risk owner và quản trị rủi ro | Risk owner hoặc quản lý được ủy quyền | Trong khẩu vị và hạn mức đã ban hành |
| Chấp nhận rủi ro cao hoặc vượt hạn mức | Ban điều hành, risk committee, pháp chế khi cần | Cấp quản trị được quy định trong ma trận ủy quyền | Có phân tích phương án và căn cứ rõ |
| Rủi ro trọng yếu vượt khẩu vị tổ chức | Ban điều hành và chức năng quản trị rủi ro | Hội đồng hoặc cấp có thẩm quyền theo điều lệ | Quyết định chính thức, điều kiện và giám sát |
| Đầu tư bảo mật vượt ngân sách được giao | Chủ sở hữu chương trình, tài chính, CISO | Cấp điều hành hoặc hội đồng theo ngưỡng | Chi phí vòng đời, lợi ích và rủi ro nếu trì hoãn |

Ma trận cần quy định thêm:

- Hạn mức tài chính hoặc mức rủi ro được phép phê duyệt.
- Quyền phê duyệt thay thế khi người có thẩm quyền vắng mặt.
- Cơ chế đồng phê duyệt nếu nhiều chức năng có quyền bắt buộc.
- Cách xử lý bất đồng giữa người đánh giá và người phê duyệt.
- Trường hợp bắt buộc tham vấn pháp chế hoặc quyền riêng tư.
- Điều kiện nâng cấp khi yêu cầu có phạm vi liên đơn vị hoặc ảnh hưởng đến nhiều tài sản.

## 9. Thời hạn xử lý và quản lý trạng thái

Quy trình cần đặt thời hạn xử lý theo loại yêu cầu và mức độ rủi ro. Không nên dùng cùng một SLA cho yêu cầu vận hành thông thường và yêu cầu chấp nhận rủi ro nghiêm trọng.

Ví dụ về trạng thái:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Draft | Người yêu cầu đang chuẩn bị | Gửi yêu cầu |
| Submitted | Đã gửi và được ghi nhận | Tiếp nhận kiểm tra |
| Needs information | Thiếu thông tin hoặc bằng chứng | Người yêu cầu bổ sung |
| Under review | Đang được đánh giá | Hoàn tất thẩm định |
| Pending approval | Đã có khuyến nghị, chờ quyết định | Người có thẩm quyền quyết định |
| Approved | Được chấp thuận | Đáp ứng điều kiện trước triển khai |
| Approved with conditions | Được chấp thuận kèm điều kiện | Xác nhận điều kiện và thực hiện |
| Rejected | Bị từ chối | Ghi lý do và thông báo |
| In implementation | Đang triển khai | Nộp bằng chứng hoàn thành |
| Monitoring | Đang theo dõi điều kiện hoặc rủi ro còn lại | Đánh giá lại hoặc hết hạn |
| Closed | Đã hoàn tất hoặc kết thúc hợp lệ | Lưu hồ sơ |

SLA cần xác định thời điểm bắt đầu tính, thời điểm tạm dừng khi chờ bổ sung, lịch làm việc, người chịu trách nhiệm và cách nâng cấp khi quá hạn. Với yêu cầu khẩn cấp, cần có thời hạn phản hồi riêng và kênh liên lạc dự phòng.

Hệ thống không nên tự động chuyển yêu cầu sang Approved chỉ vì hết thời gian chờ. Im lặng không phải là phê duyệt, trừ khi một cơ chế được quy định rõ và được phép áp dụng cho đúng loại yêu cầu.

## 10. Ngoại lệ và yêu cầu khẩn cấp

Một số tình huống cần hành động nhanh, chẳng hạn lỗ hổng đang bị khai thác, tài khoản bị chiếm hoặc dịch vụ trọng yếu đang gián đoạn. Quy trình khẩn cấp có thể rút ngắn bước nhưng vẫn phải bảo đảm quyền hạn và dấu vết quyết định.

Quy trình khẩn cấp cần quy định:

- Điều kiện để phân loại yêu cầu là khẩn cấp.
- Vai trò có quyền kích hoạt và người thay thế.
- Hành động nào được phép thực hiện ngay.
- Giới hạn phạm vi và thời gian của quyền khẩn cấp.
- Cách ghi nhận lý do, đánh giá rủi ro và người ra quyết định.
- Thời điểm phải thông báo cho chủ sở hữu rủi ro và cấp quản trị.
- Thời hạn hoàn thiện hồ sơ và hậu kiểm sau hành động.

Một hành động khẩn cấp không được trở thành ngoại lệ vô thời hạn. Sau khi ổn định tình hình, cần hoàn thiện hồ sơ, đánh giá tác động, xác nhận rủi ro còn lại và trình phê duyệt bổ sung nếu chính sách yêu cầu.

## 11. Phân biệt approval, risk acceptance và exception

Ba khái niệm có liên quan nhưng không thể dùng thay thế cho nhau.

- **Approval:** chấp thuận một yêu cầu hoặc hành động cụ thể trong phạm vi, điều kiện và thẩm quyền xác định.
- **Risk acceptance:** quyết định chấp nhận một mức rủi ro còn lại sau khi đã đánh giá các lựa chọn xử lý. Quyết định cần thuộc về chủ thể có thẩm quyền chịu trách nhiệm về rủi ro.
- **Exception:** cho phép sai khác có kiểm soát so với một yêu cầu chính sách hoặc tiêu chuẩn trong phạm vi và thời hạn xác định.

Một ngoại lệ có thể cần approval và có thể làm phát sinh risk acceptance, nhưng phê duyệt ngoại lệ không tự động chứng minh rủi ro đã được đánh giá hoặc chấp nhận đúng cấp.

Ví dụ, tổ chức cho phép một hệ thống cũ chưa đáp ứng yêu cầu MFA trong 60 ngày. Quyết định ngoại lệ cần ghi rõ hệ thống và tài khoản bị ảnh hưởng, lý do kỹ thuật, biện pháp bù đắp, chủ sở hữu, thời hạn và kế hoạch triển khai MFA. Risk owner phải xem xét rủi ro còn lại và cấp có thẩm quyền phải chấp thuận theo ma trận ủy quyền.

## 12. Bằng chứng và dấu vết kiểm toán

Một quy trình có thể tạo ra quyết định nhanh nhưng vẫn không đáng tin cậy nếu không lưu được bằng chứng. Hồ sơ cần cho phép tái dựng ai yêu cầu, ai đánh giá, ai quyết định, hành động nào đã được thực hiện và kết quả ra sao.

| Giai đoạn | Bằng chứng cần lưu | Điều cần xác minh |
|---|---|---|
| Khởi tạo | Mã yêu cầu, biểu mẫu, người gửi, thời điểm và tài liệu đính kèm | Yêu cầu có mục đích, phạm vi và chủ sở hữu rõ không? |
| Kiểm tra | Danh sách trường hợp lệ, yêu cầu bổ sung và phản hồi | Việc kiểm tra có theo tiêu chí thống nhất không? |
| Đánh giá | Hồ sơ rủi ro, tác động, ý kiến chuyên môn và phương án | Có xem xét tài sản, khẩu vị và nghĩa vụ liên quan không? |
| Phê duyệt | Quyết định, người phê duyệt, thời điểm, điều kiện và căn cứ | Người phê duyệt có đúng thẩm quyền không? |
| Triển khai | Phiếu thay đổi, nhật ký thao tác, kết quả kiểm thử | Hành động có đúng phạm vi được duyệt không? |
| Theo dõi | Báo cáo điều kiện, kiểm soát bù đắp, ngày rà soát | Rủi ro còn lại và ngoại lệ có được theo dõi không? |
| Đóng | Xác nhận hoàn thành, lý do đóng, hồ sơ cuối cùng | Điều kiện đã đáp ứng và bằng chứng đã lưu đủ chưa? |

Bằng chứng cần có nguồn gốc, thời gian, người tạo hoặc phê duyệt, phạm vi và khả năng truy xuất. Quyền sửa hoặc xóa hồ sơ cần được kiểm soát. Với quyết định nhạy cảm, nên duy trì lịch sử thay đổi và nhật ký truy cập.

## 13. Theo dõi sau phê duyệt và quản lý vòng đời

Phê duyệt chỉ cho phép hành động trong điều kiện đã nêu. Chủ sở hữu cần bảo đảm điều kiện được thực hiện và rủi ro được theo dõi.

Với mỗi yêu cầu đã phê duyệt, cần xác định:

- Người chịu trách nhiệm triển khai.
- Người xác nhận kết quả và tiêu chí nghiệm thu.
- Thời hạn thực hiện và ngày hiệu lực.
- Điều kiện bắt buộc trước khi triển khai.
- Biện pháp giám sát và bằng chứng cần cung cấp.
- Ngày hết hạn hoặc ngày rà soát tiếp theo.
- Sự kiện kích hoạt xem xét lại, như thay đổi hệ thống hoặc mức rủi ro.
- Cách gia hạn, thu hồi hoặc đóng quyết định.

Với ngoại lệ, hệ thống cần cảnh báo trước ngày hết hạn. Gia hạn phải có đánh giá mới và phê duyệt lại. Với chấp nhận rủi ro, chủ sở hữu cần theo dõi xem các giả định có còn đúng và mức rủi ro có thay đổi hay không. Nếu rủi ro vượt ngưỡng, cần nâng cấp ngay thay vì đợi đến ngày rà soát định kỳ.

## 14. Ví dụ: xin ngoại lệ MFA cho hệ thống cũ

Một đơn vị vận hành hệ thống cũ dùng để xử lý một quy trình nghiệp vụ quan trọng. Hệ thống chưa hỗ trợ xác thực đa yếu tố (MFA) cho tài khoản quản trị. Đơn vị muốn tiếp tục sử dụng hệ thống trong ba tháng trước khi hoàn tất nâng cấp.

**Yêu cầu được gửi**

Người yêu cầu ghi rõ hệ thống, tài khoản quản trị, mục đích sử dụng, lý do chưa thể triển khai MFA, số lượng người dùng, thời hạn đề nghị và kế hoạch nâng cấp.

**Đánh giá**

- Chủ sở hữu hệ thống xác nhận phạm vi và phụ thuộc kỹ thuật.
- Chủ sở hữu nghiệp vụ đánh giá tác động nếu tạm dừng hệ thống.
- An ninh thông tin đánh giá nguy cơ chiếm quyền tài khoản và đề xuất kiểm soát bù đắp.
- Risk owner xác định mức rủi ro còn lại và phương án xử lý.
- Pháp chế hoặc tuân thủ được tham vấn nếu hệ thống xử lý dữ liệu hoặc hoạt động chịu nghĩa vụ đặc thù.

**Quyết định**

Người có thẩm quyền có thể phê duyệt có điều kiện, ví dụ:

1. Chỉ cho phép một nhóm tài khoản quản trị được chỉ định.
2. Yêu cầu truy cập qua máy chủ trung gian và xác thực mạnh tại lớp truy cập.
3. Giới hạn nguồn mạng, thời gian và thiết bị được phép truy cập.
4. Ghi nhật ký đầy đủ và rà soát hoạt động quản trị thường xuyên.
5. Cấm tạo tài khoản quản trị mới nếu chưa được phê duyệt riêng.
6. Hoàn tất kế hoạch nâng cấp trước ngày hết hạn ngoại lệ.
7. Báo cáo ngay khi xuất hiện dấu hiệu bất thường hoặc biện pháp bù đắp thất bại.

**Triển khai và theo dõi**

Nhóm kỹ thuật chỉ thực hiện sau khi quyết định có hiệu lực. Chủ sở hữu kiểm soát xác minh các biện pháp bù đắp; risk owner theo dõi rủi ro còn lại; hệ thống yêu cầu cảnh báo trước ngày hết hạn. Nếu kế hoạch nâng cấp bị trễ, phải đánh giá lại rủi ro và xin gia hạn theo đúng thẩm quyền.

Hồ sơ cần lưu yêu cầu ban đầu, đánh giá, quyết định, bằng chứng triển khai, kết quả giám sát và quyết định kết thúc hoặc gia hạn. Việc ngoại lệ hết hạn không tự động có nghĩa hệ thống đã đáp ứng MFA; quyền ngoại lệ cần được đóng và trạng thái tuân thủ được xác nhận riêng.

## 15. Chỉ số đánh giá quy trình request và approval

Chỉ số cần phản ánh tốc độ, chất lượng quyết định, tuân thủ thẩm quyền và kết quả sau phê duyệt.

| Nhóm | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Khối lượng | Số yêu cầu theo loại và mức rủi ro | Hiểu nhu cầu và tải xử lý |
| Tốc độ | Thời gian trung bình từ gửi đến quyết định; tỷ lệ đạt SLA | Đánh giá hiệu quả quy trình |
| Chất lượng | Tỷ lệ yêu cầu bị trả lại do thiếu thông tin; tỷ lệ quyết định phải sửa | Đánh giá chất lượng đầu vào và thẩm định |
| Thẩm quyền | Tỷ lệ phê duyệt đúng cấp; số trường hợp phê duyệt sai thẩm quyền | Đánh giá tuân thủ phân quyền |
| Rủi ro | Số yêu cầu làm tăng rủi ro còn lại; số ngoại lệ mức cao đang mở | Theo dõi mức phơi nhiễm |
| Điều kiện | Tỷ lệ điều kiện phê duyệt hoàn thành đúng hạn | Đánh giá việc thực hiện quyết định |
| Ngoại lệ | Số ngoại lệ hết hạn, được gia hạn hoặc chưa khắc phục | Phát hiện rủi ro tồn đọng |
| Bằng chứng | Tỷ lệ hồ sơ có đủ đánh giá, quyết định và bằng chứng thực hiện | Đánh giá khả năng kiểm toán |
| Hiệu quả | Tỷ lệ yêu cầu dẫn đến giảm rủi ro theo mục tiêu | Đánh giá giá trị thực tế |

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, người phụ trách, tần suất và ngưỡng hành động. Thời gian xử lý ngắn không phải lúc nào cũng tốt nếu chất lượng đánh giá suy giảm. Tỷ lệ phê duyệt cao cũng không chứng minh quy trình hiệu quả; cần xem xét cả yêu cầu bị từ chối, điều kiện không hoàn thành và rủi ro sau triển khai.

## 16. Những lỗi thường gặp

- **Yêu cầu thiếu thông tin:** người phê duyệt không hiểu phạm vi, mục đích hoặc tác động.
- **Không có chủ sở hữu rủi ro:** không ai chịu trách nhiệm theo dõi rủi ro còn lại sau quyết định.
- **Phê duyệt sai thẩm quyền:** người phê duyệt không có quyền đối với loại yêu cầu hoặc mức rủi ro đó.
- **Người yêu cầu tự phê duyệt:** làm suy yếu tính độc lập và khả năng kiểm soát xung đột lợi ích.
- **Đồng nhất approval với risk acceptance:** một yêu cầu được chấp thuận nhưng rủi ro chưa được đánh giá hoặc chấp nhận đúng cấp.
- **Phê duyệt không có điều kiện hoặc thời hạn:** ngoại lệ tiếp tục tồn tại mà không được xem xét lại.
- **Triển khai trước khi phê duyệt:** tạo ra trạng thái đã thay đổi nhưng không có căn cứ hợp lệ.
- **Không theo dõi điều kiện:** quyết định có điều kiện nhưng không có người xác nhận hoàn thành.
- **Dùng phê duyệt im lặng:** yêu cầu tự động được coi là chấp thuận khi người phê duyệt chưa phản hồi.
- **Thiếu bằng chứng:** không thể xác định ai đã quyết định và hành động nào được thực hiện.
- **Đóng hồ sơ quá sớm:** yêu cầu được đánh dấu hoàn tất ngay sau khi phê duyệt dù chưa triển khai hoặc kiểm tra.
- **Gia hạn ngoại lệ lặp lại:** biện pháp tạm thời trở thành giải pháp dài hạn mà không có quyết định đầu tư hoặc xử lý rủi ro phù hợp.

## 17. Tự kiểm tra quy trình

Trước khi đưa quy trình vào vận hành hoặc đánh giá một yêu cầu, hãy kiểm tra:

1. Loại yêu cầu và mục đích có được xác định rõ không?
2. Hồ sơ có tài sản, phạm vi, tác động, thời hạn và chủ sở hữu không?
3. Rủi ro và nghĩa vụ liên quan có được đánh giá trước khi quyết định không?
4. Người đánh giá và người phê duyệt có đúng vai trò, thẩm quyền và mức độc lập không?
5. Ma trận phê duyệt có ngưỡng, hạn mức và tuyến nâng cấp rõ không?
6. Quyết định có ghi căn cứ, điều kiện, thời hạn và người chịu trách nhiệm không?
7. Hành động có chờ phê duyệt hợp lệ và tuân theo quy trình thay đổi liên quan không?
8. Bằng chứng có đủ để tái dựng yêu cầu, đánh giá, quyết định và triển khai không?
9. Ngoại lệ và rủi ro còn lại có ngày rà soát, cảnh báo hết hạn và cơ chế gia hạn không?
10. Chỉ số có đo cả tốc độ, chất lượng, thẩm quyền và hiệu quả giảm rủi ro không?

Một quy trình request và approval tốt giúp tổ chức đưa ra quyết định nhất quán, đúng thẩm quyền và dựa trên rủi ro. Khi yêu cầu có thông tin đầy đủ, người phê duyệt có giới hạn rõ, hành động được xác minh và hồ sơ được lưu xuyên suốt, tổ chức có thể giải trình cách mình quản lý rủi ro và chứng minh các quyết định bảo mật đã được thực hiện có kiểm soát.
