# Phê duyệt ngoại lệ rủi ro

Trong thực tế, có lúc một đơn vị không thể đáp ứng đầy đủ một yêu cầu bảo mật trong thời hạn hoặc điều kiện hiện tại. Ví dụ, một hệ thống cũ chưa hỗ trợ xác thực đa yếu tố, một nhà cung cấp cần thêm thời gian để khắc phục điểm yếu, hoặc một dự án cần dùng giải pháp tạm thời trong giai đoạn chuyển đổi. Nếu đơn vị tự ý bỏ qua yêu cầu, tổ chức sẽ mất khả năng kiểm soát rủi ro và khó giải trình khi xảy ra sự cố. Nếu mọi trường hợp đều bị từ chối mà không xem xét bối cảnh, hoạt động có thể bị đình trệ hoặc phát sinh cách làm ngoài quy trình.

**Phê duyệt ngoại lệ rủi ro** là quy trình có kiểm soát để xem xét và cho phép một sai lệch có giới hạn so với chính sách, tiêu chuẩn hoặc yêu cầu kiểm soát nội bộ, sau khi đánh giá rủi ro, biện pháp bù đắp, thời hạn và thẩm quyền. Ngoại lệ phải có phạm vi cụ thể, lý do chính đáng, người chịu trách nhiệm, điều kiện áp dụng và ngày hết hiệu lực.

Trong quản trị rủi ro an toàn thông tin, phê duyệt ngoại lệ giúp tổ chức đưa ra quyết định minh bạch khi chưa thể đáp ứng một yêu cầu. Việc phê duyệt không làm biến mất rủi ro và không tự động miễn trừ nghĩa vụ pháp luật, quy định bắt buộc hoặc cam kết hợp đồng. Tổ chức vẫn phải đánh giá rủi ro còn lại, theo dõi điều kiện đã phê duyệt và kết thúc ngoại lệ khi hết hạn hoặc khi điều kiện không còn phù hợp.

## 1. Ngoại lệ rủi ro là gì?

**Risk exception (ngoại lệ rủi ro)** là sự cho phép có thời hạn và phạm vi xác định để một hoạt động, hệ thống, tài sản hoặc đơn vị tạm thời không đáp ứng một yêu cầu kiểm soát hoặc yêu cầu nội bộ đã được quy định. Ngoại lệ thường phát sinh khi có lý do vận hành, kỹ thuật, kinh doanh hoặc chuyển đổi khiến việc tuân thủ ngay lập tức không khả thi.

Ví dụ:

- Một ứng dụng cũ chưa hỗ trợ MFA và cần thời gian thay thế; trong thời gian đó, tổ chức giới hạn truy cập qua mạng quản trị, dùng jump host và giám sát phiên.
- Một nhà cung cấp cần thêm thời gian để triển khai mã hóa theo tiêu chuẩn của tổ chức; tổ chức đánh giá dữ liệu, phạm vi truy cập và biện pháp tạm thời trước khi xem xét.
- Một máy chủ cần duy trì phiên bản phần mềm chưa được hỗ trợ trong thời gian ngắn để hoàn tất di chuyển; ngoại lệ yêu cầu cô lập mạng, giám sát tăng cường và kế hoạch ngừng sử dụng.
- Một quy trình nghiệp vụ cần quyền truy cập tạm thời rộng hơn trong giai đoạn xử lý sự cố; quyền phải giới hạn người, mục đích và thời gian.

Ngoại lệ phải mô tả rõ yêu cầu nào không được đáp ứng, đối tượng nào chịu ảnh hưởng, vì sao cần sai lệch và trong thời gian bao lâu. Cụm từ chung như “xin miễn bảo mật cho hệ thống” không đủ để đánh giá hoặc phê duyệt.

## 2. Phân biệt ngoại lệ, chấp nhận rủi ro và miễn trừ

Các khái niệm này có liên quan nhưng không đồng nghĩa. Phân biệt rõ giúp tránh việc một chữ ký phê duyệt bị hiểu thành đã giải quyết mọi nghĩa vụ.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Ngoại lệ (exception) | Cho phép sai lệch có giới hạn so với yêu cầu nội bộ hoặc kiểm soát trong phạm vi và thời hạn xác định | Cho phép hệ thống cũ chưa áp dụng MFA trong 60 ngày với kiểm soát bù đắp |
| Chấp nhận rủi ro (risk acceptance) | Quyết định của người có thẩm quyền chấp nhận mức rủi ro còn lại sau khi xem xét tác động và phương án | Chủ sở hữu rủi ro chấp nhận rủi ro còn lại ở mức được ủy quyền, kèm điều kiện và ngày xem xét |
| Miễn trừ (waiver) | Cách gọi một quyết định không áp dụng yêu cầu trong phạm vi nhất định; cần được định nghĩa theo chính sách nội bộ | Miễn áp dụng một điều khoản nội bộ cho một loại tài sản nếu người có thẩm quyền cho phép |
| Không tuân thủ (non-compliance) | Tình trạng yêu cầu chưa được đáp ứng, có thể đã xảy ra mà chưa được phê duyệt | Hệ thống không bật MFA và không có ngoại lệ hợp lệ |
| Khắc phục (remediation) | Hành động đưa hoạt động trở lại trạng thái đáp ứng yêu cầu | Nâng cấp ứng dụng để hỗ trợ MFA và kiểm thử trước khi kết thúc ngoại lệ |

Một ngoại lệ có thể cần đi kèm quyết định chấp nhận rủi ro, nhưng hai quyết định cần được xem xét theo đúng thẩm quyền. Người có quyền cho phép sai lệch khỏi một tiêu chuẩn nội bộ chưa chắc có quyền chấp nhận mọi mức rủi ro hoặc quyết định về nghĩa vụ pháp lý.

### Ngoại lệ không thay thế nghĩa vụ bắt buộc

Quy trình nội bộ không thể được dùng để tự miễn trừ luật, quy định bắt buộc, điều kiện giấy phép hoặc cam kết hợp đồng mà tổ chức phải tuân thủ. Nếu yêu cầu liên quan là nghĩa vụ bắt buộc, cần tham vấn chức năng pháp chế/tuân thủ và xác định phương án hợp pháp. Trường hợp không thể đáp ứng nghĩa vụ, phải xử lý theo cơ chế pháp lý hoặc quản trị phù hợp; không ghi nhận đơn giản như một ngoại lệ nội bộ.

## 3. Khi nào cần yêu cầu ngoại lệ?

Ngoại lệ có thể được xem xét khi có lý do cụ thể, thời gian giới hạn và phương án quản lý rủi ro khả thi. Một số tình huống thường gặp:

- **Giới hạn công nghệ:** hệ thống cũ hoặc thiết bị chuyên dụng chưa hỗ trợ kiểm soát theo chuẩn hiện hành.
- **Phụ thuộc nhà cung cấp:** nhà cung cấp chưa thể đáp ứng ngay một yêu cầu trong hợp đồng hoặc tiêu chuẩn nội bộ.
- **Chuyển đổi hệ thống:** cần giai đoạn chuyển tiếp khi di chuyển dữ liệu, thay đổi kiến trúc hoặc hợp nhất nền tảng.
- **Nhu cầu vận hành đặc biệt:** hoạt động khẩn cấp hoặc quy trình thiết yếu cần cách thực hiện tạm thời khác với quy định thông thường.
- **Tính tương thích:** một kiểm soát có thể gây lỗi cho thiết bị, ứng dụng hoặc quy trình chuyên dụng nếu áp dụng ngay.
- **Thiếu hụt nguồn lực có kế hoạch:** tổ chức cần thời gian bố trí ngân sách hoặc năng lực, đồng thời có biện pháp giảm thiểu tạm thời.

Không nên dùng ngoại lệ chỉ vì đơn vị không muốn thực hiện kiểm soát, chưa lập kế hoạch, không muốn chịu chi phí hoặc muốn hợp thức hóa tình trạng không tuân thủ kéo dài. Trước khi yêu cầu ngoại lệ, đơn vị cần xem xét giải pháp thay thế và chứng minh vì sao chưa thể đáp ứng yêu cầu.

## 4. Nguyên tắc phê duyệt ngoại lệ

Một chương trình ngoại lệ hiệu quả cần tuân theo các nguyên tắc sau:

- **Có căn cứ:** yêu cầu phải nêu lý do, yêu cầu bị sai lệch, phạm vi và bằng chứng hỗ trợ.
- **Giới hạn phạm vi:** chỉ áp dụng cho tài sản, hệ thống, người dùng, quy trình hoặc nhà cung cấp được xác định.
- **Có thời hạn:** mọi ngoại lệ cần ngày bắt đầu, ngày hết hạn và mốc rà soát.
- **Đánh giá rủi ro trước khi quyết định:** xem xét khả năng xảy ra, tác động, mức rủi ro còn lại và khẩu vị.
- **Ưu tiên phương án thay thế:** xem xét liệu có cách tuân thủ khác ít rủi ro hơn không.
- **Có kiểm soát bù đắp:** khi phù hợp, triển khai biện pháp giảm khả năng xảy ra hoặc tác động trong thời gian ngoại lệ.
- **Đúng thẩm quyền:** người phê duyệt phải có quyền theo mức rủi ro và loại yêu cầu.
- **Tách trách nhiệm:** người yêu cầu không tự phê duyệt ngoại lệ của mình nếu không có cơ chế độc lập phù hợp.
- **Có thể truy vết:** lưu quyết định, điều kiện, bằng chứng, người phê duyệt và lịch sử thay đổi.
- **Được theo dõi:** kiểm tra điều kiện, KRI, sự cố, thay đổi bối cảnh và tiến độ khắc phục.
- **Kết thúc rõ ràng:** đóng, gia hạn hoặc thu hồi theo quy trình; không để ngoại lệ tự kéo dài.

Phê duyệt ngoại lệ là một quyết định quản trị có điều kiện, không phải một thủ tục ký tên. Người phê duyệt cần hiểu rủi ro đang được chấp nhận, giới hạn của biện pháp bù đắp và hậu quả nếu điều kiện không được duy trì.

## 5. Thông tin cần có trong yêu cầu ngoại lệ

Yêu cầu ngoại lệ cần đủ thông tin để người rà soát đánh giá và người có thẩm quyền ra quyết định. Có thể dùng biểu mẫu hoặc bản ghi trên hệ thống GRC.

| Trường thông tin | Nội dung cần cung cấp | Ví dụ |
|---|---|---|
| Exception ID | Mã định danh duy nhất | EXC-2026-014 |
| Requester | Người gửi yêu cầu và đơn vị | Quản lý ứng dụng CRM |
| Requirement reference | Chính sách, tiêu chuẩn hoặc kiểm soát cần ngoại lệ | Tiêu chuẩn IAM-STD-04, yêu cầu MFA |
| Reason/business justification | Lý do và nhu cầu nghiệp vụ | Ứng dụng cũ chưa hỗ trợ giao thức MFA; đang trong kế hoạch thay thế |
| Scope | Hệ thống, tài sản, dữ liệu, người dùng, địa điểm hoặc nhà cung cấp | Hai máy chủ CRM cũ trong môi trường sản xuất |
| Deviation | Mô tả chính xác yêu cầu không được đáp ứng | Chưa thể áp dụng MFA trực tiếp cho tài khoản dịch vụ |
| Start/end date | Ngày bắt đầu và hết hạn | 10/12/2026 đến 08/02/2027 |
| Alternatives considered | Các phương án đã xem xét và lý do chưa chọn | Nâng cấp ngay không khả thi do phụ thuộc nhà cung cấp |
| Risk scenario | Nguyên nhân, sự kiện và tác động có thể xảy ra | Tài khoản dịch vụ bị chiếm đoạt dẫn đến truy cập trái phép |
| Risk assessment | Likelihood, impact, inherent và residual risk | Residual risk cao trước kiểm soát bù đắp |
| Compensating controls | Biện pháp giảm thiểu trong thời gian ngoại lệ | Giới hạn IP, vault quản lý bí mật, giám sát phiên |
| Remediation plan | Kế hoạch đưa hệ thống về trạng thái tuân thủ | Nâng cấp ứng dụng, kiểm thử và triển khai MFA |
| Owner and resources | Người chịu trách nhiệm, nhân sự và ngân sách | Chủ sở hữu CRM, nhóm IAM và nhà cung cấp |
| Monitoring | Chỉ báo, tần suất kiểm tra và điều kiện chuyển cấp | Rà soát nhật ký hằng ngày, cảnh báo đăng nhập ngoài dải IP |
| Approval | Người rà soát và người phê duyệt theo thẩm quyền | Chủ sở hữu rủi ro và cấp quản lý được ủy quyền |
| Evidence | Tài liệu, kết quả kiểm tra và liên kết hồ sơ | Sơ đồ kiến trúc, báo cáo IAM, kế hoạch nâng cấp |

Yêu cầu thiếu thông tin trọng yếu nên được trả lại để bổ sung hoặc chuyển sang trạng thái cần làm rõ. Không nên phê duyệt dựa trên một mô tả chung mà chưa biết tài sản, phạm vi, thời hạn và tác động.

## 6. Đánh giá rủi ro trước khi phê duyệt

Trước khi xem xét ngoại lệ, cần đánh giá kịch bản có thể phát sinh từ sai lệch. Việc đánh giá phải dựa trên phương pháp rủi ro đã được tổ chức phê duyệt.

### Xác định kịch bản

Mô tả theo cấu trúc:

**Do [nguyên nhân/điều kiện], [sự kiện] có thể xảy ra đối với [tài sản/dịch vụ], dẫn đến [tác động].**

Ví dụ: “Do hệ thống cũ chưa hỗ trợ MFA và tài khoản quản trị có thể truy cập từ xa, tài khoản có thể bị chiếm đoạt, dẫn đến truy cập trái phép vào dữ liệu khách hàng và gián đoạn dịch vụ”.

### Xem xét các chiều tác động

- Tính bí mật, toàn vẹn và khả dụng của thông tin.
- Dịch vụ, quy trình và khách hàng bị ảnh hưởng.
- Tác động tài chính, hợp đồng, pháp lý và tuân thủ.
- Uy tín, niềm tin và mục tiêu chiến lược.
- Khả năng lan truyền sang hệ thống hoặc bên thứ ba khác.
- Mức độ khó phát hiện, ứng phó và phục hồi.

### Xác định rủi ro vốn có và còn lại

Inherent risk phản ánh mức rủi ro trước khi tính hiệu lực kiểm soát. Residual risk phản ánh mức còn lại sau khi xem xét kiểm soát hiện có và biện pháp bù đắp dự kiến hoặc đã triển khai. Cần phân biệt:

- **Residual risk hiện tại:** mức rủi ro dựa trên các kiểm soát đang thực sự vận hành tại thời điểm đánh giá.
- **Residual risk dự kiến trong thời gian ngoại lệ:** mức rủi ro sau khi các biện pháp bù đắp được triển khai và xác minh.
- **Target residual risk sau khắc phục:** mức mục tiêu khi yêu cầu ban đầu được đáp ứng hoặc hệ thống được thay thế.

Không được coi biện pháp bù đắp chưa triển khai là kiểm soát hiện hữu. Nếu kế hoạch nói rằng một biện pháp sẽ được bật trong tuần tới, actual residual risk hiện tại vẫn phải phản ánh tình trạng trước khi biện pháp đó hoạt động.

### So sánh với khẩu vị và giới hạn

Nếu residual risk dự kiến vượt khẩu vị hoặc ngưỡng chấp nhận, cần chuyển cấp theo thẩm quyền. Một ngoại lệ có thể bị từ chối ngay cả khi có lý do vận hành hợp lý, nếu tác động tiềm tàng quá lớn, không có biện pháp bù đắp đủ tin cậy hoặc không có người có thẩm quyền chấp nhận mức rủi ro đó.

## 7. Kiểm soát bù đắp (compensating controls)

**Kiểm soát bù đắp** là biện pháp thay thế hoặc bổ sung được triển khai để giảm rủi ro trong khi yêu cầu ban đầu chưa thể đáp ứng. Kiểm soát bù đắp cần xử lý đúng nguyên nhân hoặc tác động của kịch bản, có phạm vi, owner và bằng chứng vận hành.

Ví dụ khi hệ thống chưa hỗ trợ MFA:

- Chỉ cho phép truy cập qua mạng quản trị hoặc jump server được kiểm soát.
- Giới hạn nguồn IP và thiết bị được phép kết nối.
- Dùng kho quản lý bí mật để lưu và luân chuyển thông tin xác thực.
- Giảm số lượng tài khoản đặc quyền và áp dụng quyền tối thiểu.
- Ghi nhật ký phiên, giám sát bất thường và cảnh báo theo thời gian phù hợp.
- Rà soát quyền thường xuyên hơn trong thời gian ngoại lệ.
- Có quy trình khóa tài khoản khẩn cấp và đầu mối trực xử lý.

### Tiêu chí đánh giá kiểm soát bù đắp

| Tiêu chí | Câu hỏi cần kiểm tra |
|---|---|
| Phù hợp kịch bản | Kiểm soát có xử lý đúng nguyên nhân hoặc giảm tác động của rủi ro không? |
| Phạm vi bao phủ | Tất cả tài sản, tài khoản, người dùng và môi trường trong ngoại lệ đã được bao phủ chưa? |
| Hiệu lực thiết kế | Biện pháp có đủ mạnh và độc lập với điểm yếu đang được ngoại lệ không? |
| Hiệu lực vận hành | Có bằng chứng cho thấy biện pháp hoạt động đúng và liên tục không? |
| Khả năng giám sát | Có người theo dõi, ngưỡng cảnh báo và quy trình xử lý không? |
| Khả năng phục hồi | Nếu sự kiện xảy ra, tổ chức có thể giới hạn tác động và khôi phục không? |
| Thời hạn | Biện pháp có duy trì được trong toàn bộ thời gian ngoại lệ không? |
| Phụ thuộc | Biện pháp có phụ thuộc cùng một hệ thống hoặc nhà cung cấp đang tạo ra rủi ro không? |

Kiểm soát bù đắp không nhất thiết tương đương hoàn toàn với yêu cầu ban đầu. Người đánh giá cần giải thích mức giảm rủi ro dự kiến và giới hạn còn lại. Nếu không có biện pháp bù đắp khả thi, cần cân nhắc từ chối ngoại lệ, thu hẹp phạm vi hoặc dừng hoạt động rủi ro.

## 8. Quy trình phê duyệt ngoại lệ

Một quy trình chuẩn có thể gồm các bước sau:

### Bước 1: Gửi yêu cầu

Requester tạo yêu cầu, nêu yêu cầu cần sai lệch, lý do, phạm vi, thời hạn, tài sản, kịch bản rủi ro và kế hoạch khắc phục. Yêu cầu cần được gửi trước khi bắt đầu sai lệch, trừ trường hợp khẩn cấp được quy định riêng.

### Bước 2: Kiểm tra tính hợp lệ và phạm vi

Điều phối GRC hoặc bộ phận tiếp nhận kiểm tra thông tin, xác định yêu cầu có thuộc phạm vi chính sách nội bộ hay liên quan đến nghĩa vụ bắt buộc. Nếu liên quan pháp luật, hợp đồng hoặc quy định chuyên ngành, chuyển pháp chế/tuân thủ rà soát trước khi đi tiếp.

### Bước 3: Đánh giá rủi ro

Risk owner và các chuyên gia liên quan phân tích kịch bản, likelihood, impact, mức residual risk hiện tại và dự kiến, so sánh với khẩu vị và xem xét tác động thứ cấp.

### Bước 4: Đề xuất kiểm soát bù đắp và kế hoạch khắc phục

Xác định biện pháp thay thế, owner, thời hạn triển khai, cách kiểm tra và bằng chứng. Kế hoạch khắc phục cần nêu mốc đưa hệ thống hoặc hoạt động trở lại trạng thái đáp ứng yêu cầu.

### Bước 5: Rà soát độc lập và xác định thẩm quyền

An toàn thông tin, GRC, compliance, pháp chế hoặc chủ sở hữu kiểm soát rà soát theo phạm vi chuyên môn. Xác định cấp phê duyệt theo mức residual risk, loại yêu cầu và quy tắc ủy quyền.

### Bước 6: Ra quyết định

Người có thẩm quyền có thể phê duyệt, phê duyệt có điều kiện, yêu cầu bổ sung thông tin, trả lại để thiết kế phương án khác hoặc từ chối. Quyết định phải ghi rõ phạm vi, điều kiện, thời hạn và lý do.

### Bước 7: Đăng ký và truyền đạt

Ghi ngoại lệ vào sổ theo dõi, liên kết với risk register, tài sản, kiểm soát và action item. Thông báo cho các bên cần biết về điều kiện, trách nhiệm, ngày hết hạn và quy trình báo cáo.

### Bước 8: Theo dõi và rà soát

Owner thực hiện kiểm soát bù đắp, cập nhật chỉ báo, báo cáo sự cố và tiến độ khắc phục. Người giám sát kiểm tra bằng chứng theo tần suất hoặc sự kiện kích hoạt đã thống nhất.

### Bước 9: Kết thúc, gia hạn hoặc thu hồi

Trước ngày hết hạn, tổ chức xác minh đã khắc phục hay chưa. Ngoại lệ được đóng khi yêu cầu ban đầu đã đáp ứng hoặc sai lệch không còn áp dụng. Nếu cần gia hạn, phải đánh giá lại và phê duyệt lại. Nếu điều kiện bị vi phạm hoặc rủi ro tăng vượt giới hạn, có thể thu hồi ngoại lệ và dừng hoạt động liên quan.

```mermaid
flowchart TD
    A[Đơn vị gửi yêu cầu ngoại lệ] --> B[Kiểm tra phạm vi và tính hợp lệ]
    B --> C{Có nghĩa vụ bắt buộc bị ảnh hưởng?}
    C -- Có --> D[Pháp chế/tuân thủ đánh giá phương án hợp lệ]
    D --> E{Có phương án hợp lệ?}
    E -- Không --> X[Từ chối hoặc dừng hoạt động]
    E -- Có --> F[Đánh giá kịch bản và residual risk]
    C -- Không --> F
    F --> G[Đề xuất kiểm soát bù đắp và khắc phục]
    G --> H[Rà soát chuyên môn và xác định thẩm quyền]
    H --> I{Quyết định}
    I -- Từ chối --> X
    I -- Bổ sung --> G
    I -- Phê duyệt --> J[Đăng ký ngoại lệ và triển khai điều kiện]
    J --> K[Giám sát và rà soát định kỳ]
    K --> L{Đến hạn hoặc có trigger?}
    L -- Chưa --> K
    L -- Có --> M{Đã khắc phục?}
    M -- Có --> N[Đóng ngoại lệ]
    M -- Chưa --> O[Đánh giá lại: gia hạn, thu hồi hoặc chuyển cấp]
    O --> K
```

## 9. Thẩm quyền phê duyệt

Thẩm quyền cần dựa trên mức độ rủi ro, loại yêu cầu, phạm vi ảnh hưởng và giới hạn ủy quyền. Không nên để mọi ngoại lệ đều do một người phê duyệt hoặc để requester tự quyết định.

Một ma trận tham khảo:

| Mức độ/loại ngoại lệ | Rà soát chuyên môn | Cấp phê duyệt gợi ý |
|---|---|---|
| Rủi ro thấp, phạm vi nhỏ, thời hạn ngắn | Owner kiểm soát và GRC | Quản lý đơn vị được ủy quyền hoặc risk owner theo chính sách |
| Rủi ro trung bình hoặc liên quan nhiều hệ thống | An toàn thông tin, GRC và owner tài sản | Lãnh đạo đơn vị hoặc người được ủy quyền phù hợp |
| Rủi ro cao, dữ liệu nhạy cảm hoặc dịch vụ trọng yếu | CISO, GRC, pháp chế/tuân thủ và owner nghiệp vụ | Ban điều hành hoặc ủy ban có thẩm quyền theo ma trận ủy quyền |
| Rủi ro vượt khẩu vị hoặc có tác động chiến lược | Các chức năng chuyên môn và risk committee | Cấp quản trị cao nhất được giao thẩm quyền chấp nhận |
| Liên quan nghĩa vụ pháp luật/hợp đồng bắt buộc | Pháp chế/tuân thủ đánh giá | Không dùng phê duyệt ngoại lệ nội bộ để miễn trừ nghĩa vụ; xử lý theo cơ chế hợp pháp |

Đây chỉ là cấu trúc tham khảo. Tổ chức phải quy định rõ thẩm quyền trong chính sách và ma trận ủy quyền thực tế. Khi người phê duyệt có xung đột lợi ích hoặc là requester, cần cơ chế thay thế độc lập.

## 10. Quyết định phê duyệt cần ghi những gì?

Một quyết định rõ ràng giúp các bên hiểu chính xác điều gì được phép và điều gì vẫn bị cấm.

Nội dung quyết định nên có:

- Mã ngoại lệ và phiên bản yêu cầu.
- Yêu cầu/chính sách/kiểm soát được cho phép sai lệch.
- Hệ thống, tài sản, người dùng, dữ liệu, địa điểm và phạm vi cụ thể.
- Lý do phê duyệt và các phương án đã xem xét.
- Mức rủi ro còn lại được chấp nhận hoặc điều kiện chấp nhận.
- Kiểm soát bù đắp bắt buộc, owner và bằng chứng cần nộp.
- Ngày bắt đầu, ngày hết hạn và mốc rà soát.
- Kế hoạch khắc phục cuối cùng và thời hạn đưa về tuân thủ.
- Người phê duyệt, vai trò, ngày quyết định và cơ sở thẩm quyền.
- Điều kiện chuyển cấp, thu hồi hoặc chấm dứt sớm.

### Các dạng quyết định

| Quyết định | Khi sử dụng | Điều cần ghi |
|---|---|---|
| Approved | Hồ sơ đủ, rủi ro trong giới hạn được chấp nhận và điều kiện rõ | Phạm vi, thời hạn, kiểm soát và owner |
| Approved with conditions | Có thể cho phép nếu hoàn thành điều kiện trước hoặc trong thời hạn xác định | Điều kiện tiên quyết, thời hạn, người xác minh và hậu quả nếu không đạt |
| Pending information | Thiếu dữ liệu để đánh giá | Thông tin cần bổ sung, người cung cấp và hạn phản hồi |
| Returned for redesign | Phương án hiện tại chưa đủ giảm rủi ro | Yêu cầu thiết kế lại hoặc phương án thay thế |
| Rejected | Rủi ro không chấp nhận được, thiếu thẩm quyền hoặc không có phương án hợp lệ | Lý do từ chối và yêu cầu cần tuân thủ |
| Revoked | Điều kiện phê duyệt bị vi phạm hoặc rủi ro thay đổi đáng kể | Thời điểm thu hồi, hành động tức thời và người chịu trách nhiệm |

Phê duyệt có điều kiện cần nêu rõ điều kiện nào phải hoàn thành trước khi ngoại lệ có hiệu lực. Nếu điều kiện tiên quyết chưa đạt, requester không được tự hiểu rằng ngoại lệ đã được phép sử dụng.

## 11. Thời hạn và quản lý ngày hết hiệu lực

Ngoại lệ cần có thời hạn tương xứng với lý do và kế hoạch khắc phục. Thời hạn không nên được đặt tùy ý hoặc kéo dài chỉ vì chưa hoàn thành công việc.

Khi đặt thời hạn, xem xét:

- Mức độ rủi ro và tác động nếu tiếp tục sai lệch.
- Thời gian thực tế để nâng cấp, thay thế hoặc triển khai kiểm soát.
- Phụ thuộc nhà cung cấp, ngân sách, nhân sự và cửa sổ thay đổi.
- Khả năng duy trì kiểm soát bù đắp trong toàn bộ thời gian.
- Tần suất rà soát cần thiết trước ngày hết hạn.
- Nghĩa vụ hoặc cam kết có thời hạn ngắn hơn.

Hệ thống nên gửi nhắc trước ngày hết hạn theo các mốc do tổ chức quy định. Owner cần bắt đầu đánh giá lại đủ sớm để có thể khắc phục hoặc xin gia hạn trước khi ngoại lệ hết hiệu lực.

Khi ngoại lệ hết hạn mà chưa có quyết định gia hạn hợp lệ, trạng thái phê duyệt không còn hiệu lực. Tổ chức cần thực hiện hành động đã định trước, ví dụ dừng truy cập, cô lập hệ thống, áp dụng kiểm soát bắt buộc hoặc chuyển cấp khẩn cấp. Không được tự động gia hạn chỉ vì requester chưa phản hồi.

## 12. Gia hạn ngoại lệ

Gia hạn là một quyết định mới dựa trên tình trạng hiện tại, không phải thao tác kéo dài ngày hết hạn. Mỗi yêu cầu gia hạn cần nêu:

1. Lý do chưa khắc phục được sai lệch.
2. Tiến độ thực tế so với kế hoạch trước đó.
3. Rủi ro còn lại hiện tại và thay đổi kể từ lần phê duyệt trước.
4. Tình trạng vận hành của kiểm soát bù đắp và bằng chứng.
5. Sự cố, cảnh báo, ngoại lệ con hoặc thay đổi mới phát sinh.
6. Kế hoạch khắc phục cập nhật, owner, nguồn lực và mốc hoàn thành.
7. Thời hạn gia hạn đề xuất và lý do chọn thời hạn đó.
8. Phê duyệt lại theo đúng thẩm quyền.

Gia hạn lặp lại nhiều lần là tín hiệu cần xem xét nguyên nhân gốc. Có thể kế hoạch thay thế không khả thi, nguồn lực chưa được cấp, kiến trúc không phù hợp hoặc ngoại lệ đã trở thành cách vận hành thường xuyên. Khi đó, cần quyết định thay đổi hệ thống, thay đổi quy trình, dừng hoạt động hoặc chấp nhận rủi ro ở cấp phù hợp thay vì gia hạn hình thức.

## 13. Giám sát trong thời gian ngoại lệ

Sau khi được phê duyệt, ngoại lệ cần được theo dõi theo điều kiện đã đặt ra. Việc giám sát giúp xác nhận biện pháp bù đắp vẫn hoạt động và rủi ro không vượt giới hạn.

Các nội dung theo dõi có thể gồm:

- Trạng thái và phạm vi triển khai kiểm soát bù đắp.
- KRI hoặc chỉ báo cảnh báo liên quan đến kịch bản.
- Nhật ký, cảnh báo, sự cố và near miss.
- Tài khoản, người dùng, thiết bị hoặc nhà cung cấp thuộc phạm vi.
- Tiến độ khắc phục và các mốc dự án.
- Thay đổi kiến trúc, dữ liệu, cấu hình hoặc mức độ phơi nhiễm.
- Ngày rà soát tiếp theo và tình trạng phê duyệt.

### Điều kiện chuyển cấp hoặc thu hồi

Ngoại lệ cần được xem xét lại ngay khi:

- Có sự cố hoặc dấu hiệu cho thấy kịch bản đang xảy ra.
- Kiểm soát bù đắp ngừng hoạt động hoặc không đạt tiêu chí.
- Phạm vi sử dụng vượt quá tài sản/người dùng đã được phê duyệt.
- Rủi ro tăng vượt khẩu vị hoặc giới hạn cho phép.
- Có thay đổi nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu nội bộ.
- Owner rời vai trò hoặc không còn khả năng duy trì điều kiện.
- Ngoại lệ hết hạn hoặc kế hoạch khắc phục bị chậm nghiêm trọng.

Nếu điều kiện an toàn không còn được duy trì, người có trách nhiệm phải kích hoạt biện pháp đã định trước, bao gồm thu hồi quyền, cô lập tài sản hoặc dừng hoạt động khi cần thiết.

## 14. Sổ theo dõi ngoại lệ rủi ro

Tổ chức nên duy trì một danh mục ngoại lệ tập trung, có thể nằm trong nền tảng GRC hoặc được liên kết với risk register. Danh mục giúp biết ngoại lệ nào đang hiệu lực, ai chịu trách nhiệm, khi nào hết hạn và có bao nhiêu trường hợp lặp lại.

| Trường | Ý nghĩa |
|---|---|
| Exception ID | Mã định danh duy nhất |
| Requirement reference | Yêu cầu bị sai lệch |
| Scope | Tài sản, hệ thống, dữ liệu, đơn vị và người dùng |
| Requester / owner | Người yêu cầu và người chịu trách nhiệm duy trì |
| Risk ID | Liên kết đến bản ghi rủi ro |
| Inherent/residual risk | Mức rủi ro và căn cứ đánh giá |
| Compensating controls | Kiểm soát bù đắp và trạng thái |
| Decision / approver | Quyết định và người phê duyệt |
| Start / expiry date | Ngày bắt đầu và ngày hết hiệu lực |
| Review date | Ngày rà soát tiếp theo |
| Remediation action | Hành động đưa về tuân thủ |
| Status | Draft, Pending, Approved, Expiring, Expired, Revoked, Closed |
| Evidence | Liên kết đến hồ sơ và bằng chứng |
| Renewal history | Lịch sử gia hạn và lý do |

Danh mục cần có quy tắc cập nhật và đối chiếu với risk register, action tracker, danh mục tài sản và hệ thống quản lý kiểm soát. Tránh tạo các bản ghi ngoại lệ rời rạc trong email mà không có nơi theo dõi chính thức.

## 15. Ví dụ: ngoại lệ MFA cho ứng dụng cũ

Một tổ chức vận hành ứng dụng CRM cũ phục vụ một nhóm khách hàng. Ứng dụng chưa hỗ trợ MFA cho tài khoản quản trị. Nhà cung cấp xác nhận cần khoảng hai tháng để nâng cấp. Đơn vị nghiệp vụ muốn tiếp tục vận hành trong thời gian chuyển đổi.

### Yêu cầu ngoại lệ

Đơn vị gửi yêu cầu cho phép hai tài khoản quản trị của ứng dụng chưa áp dụng MFA trong tối đa 60 ngày. Phạm vi chỉ gồm máy chủ CRM production được liệt kê trong hồ sơ. Đơn vị cung cấp kế hoạch nâng cấp, lịch kiểm thử và người chịu trách nhiệm.

### Đánh giá và điều kiện

| Nội dung | Đánh giá minh họa |
|---|---|
| Yêu cầu bị sai lệch | MFA bắt buộc với tài khoản quản trị |
| Lý do | Ứng dụng chưa hỗ trợ MFA; nhà cung cấp đang phát triển bản nâng cấp |
| Kịch bản | Tài khoản quản trị bị chiếm đoạt dẫn đến truy cập trái phép và thay đổi dữ liệu khách hàng |
| Rủi ro vốn có | Cao theo ma trận nội bộ giả định |
| Residual risk hiện tại | Cao trước khi có biện pháp bù đắp |
| Biện pháp bù đắp | Chỉ truy cập qua jump host, giới hạn IP, lưu bí mật trong vault, ghi nhật ký phiên và rà soát quyền hằng tuần |
| Điều kiện | Không tạo thêm tài khoản; mọi phiên quản trị phải có ticket và được giám sát; cảnh báo bất thường phải được xử lý theo SLA |
| Thời hạn | 60 ngày, không tự động gia hạn |
| Kế hoạch khắc phục | Nâng cấp ứng dụng, kiểm thử MFA, triển khai và xác minh toàn bộ tài khoản thuộc phạm vi |

### Quyết định và theo dõi

Chức năng an toàn thông tin kiểm tra thiết kế kiểm soát bù đắp; GRC xác minh mức rủi ro và thẩm quyền; pháp chế/tuân thủ xác nhận không có nghĩa vụ bắt buộc bị miễn trừ. Người có thẩm quyền quyết định phê duyệt có điều kiện, yêu cầu triển khai jump host và vault trước khi ngoại lệ có hiệu lực.

Trong thời gian ngoại lệ, owner cung cấp báo cáo hằng tuần về tài khoản, phiên truy cập, cảnh báo và tiến độ nâng cấp. Nếu phát hiện đăng nhập ngoài dải IP hoặc kiểm soát giám sát ngừng hoạt động, ngoại lệ được chuyển cấp và có thể bị thu hồi.

Trước ngày hết hạn, tổ chức kiểm thử MFA trên phiên bản mới. Nếu tất cả tài khoản thuộc phạm vi đáp ứng yêu cầu và bằng chứng được xác minh, ngoại lệ được đóng. Nếu chưa hoàn tất, requester phải nộp yêu cầu gia hạn với đánh giá mới; việc gia hạn không được mặc nhiên chấp thuận.

## 16. Trường hợp khẩn cấp

Một số tình huống khẩn cấp có thể không cho phép hoàn tất quy trình thông thường trước khi hành động, ví dụ cần khôi phục dịch vụ thiết yếu hoặc xử lý sự cố đang diễn ra. Tổ chức có thể thiết kế quy trình ngoại lệ khẩn cấp riêng, nhưng phải xác định trước:

- Những tình huống nào được coi là khẩn cấp và ai có quyền kích hoạt.
- Phạm vi hành động tạm thời được phép.
- Kiểm soát tối thiểu không được bỏ qua.
- Người phải được thông báo ngay và kênh chuyển cấp.
- Thời hạn phê duyệt khẩn cấp và thời điểm rà soát sau hành động.
- Yêu cầu ghi nhận bằng chứng và đánh giá rủi ro sau sự kiện.
- Điều kiện dừng hoặc khôi phục về trạng thái bình thường.

Sau khi xử lý tình huống, cần hoàn thiện hồ sơ và rà soát quyết định trong thời hạn do chính sách quy định. Không nên dùng nhãn “khẩn cấp” để hợp thức hóa ngoại lệ kéo dài hoặc né tránh phê duyệt thông thường.

## 17. Đóng hoặc thu hồi ngoại lệ

Ngoại lệ có thể kết thúc theo một trong các trường hợp:

- **Đóng do khắc phục:** yêu cầu ban đầu đã được đáp ứng và có bằng chứng xác minh.
- **Đóng do không còn áp dụng:** tài sản hoặc hoạt động đã ngừng, được loại bỏ an toàn hoặc chuyển sang phạm vi khác.
- **Thu hồi:** điều kiện phê duyệt bị vi phạm, rủi ro tăng hoặc xuất hiện sự kiện khiến việc tiếp tục ngoại lệ không còn phù hợp.
- **Hết hạn:** đến ngày hết hiệu lực mà không có gia hạn được phê duyệt; trạng thái cần chuyển theo quy trình và thực hiện hành động đã định trước.
- **Thay thế:** ngoại lệ cũ được thay bằng một quyết định mới có phạm vi và mã tham chiếu rõ ràng.

Khi đóng, cần lưu ngày kết thúc, lý do, người xác minh, bằng chứng khắc phục và trạng thái của risk record liên quan. Nếu rủi ro vẫn tồn tại sau khi ngoại lệ kết thúc, risk register cần tiếp tục theo dõi theo trạng thái phù hợp.

## 18. Chỉ số theo dõi chương trình ngoại lệ

Các chỉ số giúp GRC và lãnh đạo đánh giá chất lượng quản lý ngoại lệ. Cần định nghĩa cách tính, nguồn dữ liệu, tần suất và người chịu trách nhiệm.

| Chỉ số | Cách tính/góc nhìn | Ý nghĩa |
|---|---|---|
| Số ngoại lệ đang hiệu lực | Đếm ngoại lệ đã phê duyệt và chưa đóng/hết hạn | Quy mô sai lệch đang được cho phép |
| Ngoại lệ sắp hết hạn | Số ngoại lệ hết hạn trong khoảng thời gian sắp tới | Giúp chủ động khắc phục hoặc đánh giá gia hạn |
| Ngoại lệ quá hạn | Số ngoại lệ hết hiệu lực nhưng chưa đóng hoặc chưa có quyết định mới | Phát hiện sai lệch không còn được phê duyệt |
| Tỷ lệ gia hạn | Số ngoại lệ được gia hạn trên số ngoại lệ đến hạn | Có thể cho thấy kế hoạch khắc phục chưa thực tế |
| Số lần gia hạn trung bình | Số lần gia hạn theo từng ngoại lệ hoặc nhóm | Nhận diện ngoại lệ kéo dài thành trạng thái thường xuyên |
| Ngoại lệ theo mức rủi ro | Phân nhóm theo residual risk và khẩu vị | Tập trung giám sát các trường hợp trọng yếu |
| Tỷ lệ kiểm soát bù đắp đạt yêu cầu | Số biện pháp vượt kiểm tra trên số biện pháp được kiểm tra | Đánh giá mức duy trì điều kiện phê duyệt |
| Thời gian xử lý yêu cầu | Thời gian từ gửi đến quyết định | Đánh giá hiệu quả quy trình và điểm nghẽn |
| Ngoại lệ theo yêu cầu/đơn vị | Phân nhóm theo chính sách, hệ thống và đơn vị | Phát hiện vấn đề mang tính hệ thống |
| Sự cố trong thời gian ngoại lệ | Số sự cố/near miss liên quan đến ngoại lệ đang hiệu lực | Đánh giá xu hướng và tính phù hợp của biện pháp |

Không nên đặt mục tiêu đơn giản là giảm số lượng ngoại lệ bằng cách từ chối mọi yêu cầu hoặc không ghi nhận sai lệch. Mục tiêu là bảo đảm ngoại lệ được kiểm soát, minh bạch, có thời hạn và được khắc phục phù hợp.

## 19. Bằng chứng và hồ sơ cần lưu

Một hồ sơ ngoại lệ hoàn chỉnh nên cho phép người rà soát tái dựng được yêu cầu, đánh giá, quyết định và tình trạng sau phê duyệt.

Các bằng chứng có thể gồm:

- Yêu cầu ngoại lệ đã gửi và thông tin phạm vi.
- Chính sách, tiêu chuẩn hoặc kiểm soát bị sai lệch.
- Căn cứ nghiệp vụ, kỹ thuật và các phương án đã xem xét.
- Hồ sơ đánh giá rủi ro vốn có và còn lại.
- Ý kiến rà soát của an toàn thông tin, GRC, pháp chế/tuân thủ và owner liên quan.
- Quyết định phê duyệt, điều kiện, người phê duyệt và ngày hết hạn.
- Bằng chứng triển khai và kiểm tra kiểm soát bù đắp.
- KRI, báo cáo giám sát, sự cố và các lần chuyển cấp.
- Kế hoạch khắc phục, action item, mốc tiến độ và bằng chứng đóng.
- Hồ sơ gia hạn, thu hồi hoặc kết thúc.
- Lịch sử thay đổi, người cập nhật và lý do.

Hồ sơ có thể chứa chi tiết lỗ hổng, kiến trúc, dữ liệu khách hàng hoặc thông tin nhà cung cấp. Cần phân loại, giới hạn quyền truy cập, bảo vệ tính toàn vẹn và lưu theo yêu cầu pháp lý, hợp đồng và chính sách lưu trữ của tổ chức.

## 20. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Requester | Mô tả nhu cầu, phạm vi, lý do và cung cấp thông tin chính xác |
| Business/asset owner | Xác nhận tác động nghiệp vụ, tài sản, phạm vi và nhu cầu tiếp tục hoạt động |
| Risk owner | Đánh giá kịch bản, residual risk, đề xuất xử lý và chịu trách nhiệm theo dõi |
| Control owner | Giải thích yêu cầu, thiết kế kiểm soát và đánh giá kiểm soát bù đắp |
| Information Security | Rà soát mối đe dọa, điểm yếu, biện pháp kỹ thuật và bằng chứng an toàn |
| GRC/Risk function | Điều phối quy trình, phương pháp, sổ ngoại lệ, thẩm quyền và theo dõi hết hạn |
| Legal/Compliance | Xác định nghĩa vụ bắt buộc, hợp đồng và giới hạn của ngoại lệ nội bộ |
| Procurement/Vendor management | Phối hợp khi ngoại lệ liên quan nhà cung cấp và điều khoản dịch vụ |
| Approver/risk authority | Quyết định theo thẩm quyền, xem xét điều kiện và chấp nhận rủi ro trong giới hạn được giao |
| Exception owner | Duy trì kiểm soát bù đắp, tiến độ khắc phục và báo cáo trong thời hạn |
| Internal Audit | Đánh giá độc lập tính phù hợp và hiệu lực của chương trình ngoại lệ |

Trong tổ chức nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng cần tránh tự yêu cầu, tự đánh giá và tự phê duyệt một ngoại lệ có rủi ro đáng kể mà không có rà soát độc lập phù hợp.

## 21. Những sai lệch thường gặp

- **Phê duyệt không có thời hạn:** ngoại lệ trở thành trạng thái vĩnh viễn và khó kiểm soát.
- **Phạm vi mơ hồ:** không rõ hệ thống, tài khoản hoặc dữ liệu nào được phép sai lệch.
- **Không đánh giá residual risk:** quyết định chỉ dựa trên lý do vận hành mà không hiểu hậu quả.
- **Coi kiểm soát dự kiến là kiểm soát hiện có:** phê duyệt trước khi biện pháp bù đắp được triển khai hoặc xác minh.
- **Thiếu người chịu trách nhiệm:** không ai theo dõi điều kiện, ngày hết hạn hoặc kế hoạch khắc phục.
- **Requester tự phê duyệt:** thiếu kiểm tra độc lập và dễ tạo xung đột lợi ích.
- **Dùng ngoại lệ để miễn nghĩa vụ bắt buộc:** tạo rủi ro pháp lý và tuân thủ nghiêm trọng.
- **Gia hạn tự động:** bỏ qua việc đánh giá lại bối cảnh và rủi ro hiện tại.
- **Không theo dõi kiểm soát bù đắp:** biện pháp mất hiệu lực nhưng ngoại lệ vẫn được coi là hợp lệ.
- **Không liên kết risk register:** không thấy được tác động đến hồ sơ rủi ro và khẩu vị.
- **Không đóng hoặc thu hồi:** ngoại lệ hết hạn nhưng tài sản vẫn tiếp tục hoạt động như cũ.
- **Chỉ lưu email:** thiếu sổ theo dõi chính thức và lịch sử quyết định có thể truy vết.

## 22. Liên hệ với các khung và tiêu chuẩn

Các khung và tiêu chuẩn cung cấp định hướng cho quản lý rủi ro, kiểm soát, trách nhiệm và bằng chứng. Cách tổ chức phê duyệt ngoại lệ cụ thể cần được thiết kế trong chính sách và ma trận thẩm quyền nội bộ.

- **ISO/IEC 27001** yêu cầu tổ chức đánh giá và xử lý rủi ro an toàn thông tin theo tiêu chí đã xác định, đồng thời duy trì thông tin dạng văn bản về kết quả. Ngoại lệ cần được xem xét trong mối liên hệ với quy trình xử lý rủi ro và kiểm soát áp dụng.
- **ISO/IEC 27005** cung cấp hướng dẫn quản lý rủi ro an toàn thông tin, hỗ trợ đánh giá, xử lý, chấp nhận và theo dõi rủi ro. Hồ sơ ngoại lệ cần liên kết với đánh giá và quyết định rủi ro tương ứng.
- **NIST Cybersecurity Framework 2.0** hỗ trợ quản trị và quản lý rủi ro an ninh mạng, bao gồm chính sách, vai trò, trách nhiệm và giám sát kết quả. Chương trình ngoại lệ có thể dùng để quản lý sai lệch và theo dõi biện pháp xử lý.
- **NIST SP 800-30** hướng dẫn đánh giá rủi ro dựa trên mối đe dọa, điểm yếu, khả năng xảy ra và tác động; các yếu tố này hữu ích khi đánh giá yêu cầu ngoại lệ.
- **COBIT** hỗ trợ thiết lập trách nhiệm, quyết định và giám sát trong quản trị công nghệ thông tin, có thể giúp tổ chức xác định thẩm quyền và cơ chế theo dõi ngoại lệ.

Các khung tham chiếu không thay thế ma trận ủy quyền, quy định pháp luật hoặc điều khoản hợp đồng áp dụng. Tổ chức cần xác định rõ yêu cầu nào có thể được xem xét ngoại lệ nội bộ, ai có thẩm quyền và bằng chứng nào phải lưu.

## Kết luận

Phê duyệt ngoại lệ rủi ro cho phép tổ chức quản lý có trách nhiệm những trường hợp chưa thể đáp ứng ngay yêu cầu bảo mật. Một quyết định tốt cần xác định rõ yêu cầu bị sai lệch, lý do, phạm vi, kịch bản rủi ro, residual risk, kiểm soát bù đắp, người chịu trách nhiệm, thẩm quyền và ngày hết hiệu lực.

Quy trình phải bao gồm đánh giá trước phê duyệt, rà soát nghĩa vụ bắt buộc, quyết định có điều kiện, đăng ký tập trung, giám sát, gia hạn và kết thúc. Ngoại lệ không được tự động kéo dài hoặc dùng để che giấu tình trạng không tuân thủ. Khi được quản lý bằng bằng chứng và trách nhiệm rõ ràng, chương trình ngoại lệ giúp tổ chức cân bằng nhu cầu vận hành với yêu cầu bảo vệ thông tin, đồng thời duy trì khả năng giải trình trước lãnh đạo và kiểm toán.
