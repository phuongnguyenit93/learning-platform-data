# Phân tích quy trình

Rủi ro an toàn thông tin thường phát sinh trong lúc tổ chức thực hiện công việc: nhân viên tiếp nhận yêu cầu, xác minh danh tính, nhập dữ liệu, phê duyệt giao dịch, chia sẻ thông tin, vận hành hệ thống hoặc phối hợp với nhà cung cấp. Nếu chỉ kiểm tra danh sách tài sản hay rà quét kỹ thuật, tổ chức có thể bỏ qua cách công việc thực sự diễn ra và những điểm mà sai sót, lạm dụng hoặc gián đoạn có thể ảnh hưởng đến mục tiêu kinh doanh. **Phân tích quy trình (process analysis)** giúp nhìn hoạt động theo từng bước, vai trò, thông tin, hệ thống và phụ thuộc để nhận diện rủi ro trong bối cảnh thực tế.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Phân tích quy trình là một cách tiếp cận quan trọng ở giai đoạn nhận diện: nó cho biết thông tin được tạo, truy cập, thay đổi và chuyển giao như thế nào; ai có quyền quyết định; kiểm soát nằm ở đâu; và sự cố tại một bước có thể lan sang bước khác ra sao. Kết quả phân tích tạo căn cứ để xây dựng risk statement, xác định chủ sở hữu và ưu tiên đánh giá.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của phân tích quy trình trong nhận diện rủi ro an toàn thông tin.
- Xác định phạm vi, mục tiêu, chủ sở hữu, đầu vào, đầu ra, các bước và bên liên quan của một quy trình.
- Thu thập và đối chiếu thông tin qua tài liệu, phỏng vấn, quan sát và dữ liệu vận hành.
- Lập sơ đồ quy trình và nhận diện luồng thông tin, hệ thống, tài sản, điểm quyết định và phụ thuộc.
- Phát hiện rủi ro tại từng bước bằng cách xem xét sai sót, hành vi cố ý, sự cố kỹ thuật và gián đoạn bên thứ ba.
- Đánh giá điểm kiểm soát hiện có, khoảng trống và hậu quả đối với mục tiêu.
- Chuyển phát hiện thành kịch bản rủi ro có chủ sở hữu và bằng chứng để đưa vào hồ sơ rủi ro.

## 1. Phân tích quy trình trong nhận diện rủi ro

**Quy trình (process)** là tập hợp các hoạt động có liên quan được thực hiện theo một trình tự hoặc logic nhất định để chuyển đầu vào thành đầu ra phục vụ một mục tiêu. Quy trình có thể đi qua nhiều cá nhân, phòng ban, hệ thống và nhà cung cấp. Ví dụ: tuyển dụng, tiếp nhận khách hàng, xử lý đơn hàng, thanh toán, quản lý thay đổi, phát hành phần mềm, xử lý sự cố và kết thúc hợp đồng nhân viên.

**Phân tích quy trình** là hoạt động tìm hiểu cách quy trình được thiết kế và vận hành thực tế, xác định các bước, vai trò, thông tin, tài sản, hệ thống, quyết định, kiểm soát và phụ thuộc. Trong nhận diện rủi ro, mục đích là tìm ra điều gì có thể sai lệch, bị lạm dụng, bị gián đoạn hoặc không đáp ứng yêu cầu tại từng bước, cùng hậu quả đối với mục tiêu.

Ví dụ, quy trình thanh toán nhà cung cấp có thể gồm tiếp nhận hóa đơn, kiểm tra thông tin, đối chiếu đơn mua, phê duyệt, tạo lệnh thanh toán và đối soát ngân hàng. Nếu chỉ xem hệ thống kế toán, tổ chức có thể bỏ qua rủi ro email giả mạo yêu cầu đổi tài khoản nhận tiền, người phê duyệt dùng chung tài khoản hoặc dữ liệu nhà cung cấp được sửa mà không có xác minh độc lập.

### Phân tích quy trình trả lời những câu hỏi nào?

- Quy trình tồn tại để đạt mục tiêu gì và kết quả nào được xem là thành công?
- Quy trình bắt đầu, kết thúc ở đâu; những hoạt động nào nằm trong phạm vi?
- Ai thực hiện, ai phê duyệt, ai sở hữu và ai giám sát từng bước?
- Thông tin nào được thu thập, tạo ra, sử dụng, sửa đổi, lưu trữ hoặc chia sẻ?
- Hệ thống, thiết bị, địa điểm và nhà cung cấp nào hỗ trợ quy trình?
- Điểm quyết định và điểm chuyển giao nào có thể tạo sai sót hoặc bị lạm dụng?
- Kiểm soát nào đang ngăn ngừa, phát hiện hoặc khắc phục sự cố?
- Nếu một bước hoặc phụ thuộc không hoạt động, quy trình và mục tiêu kinh doanh bị ảnh hưởng ra sao?

Phân tích cần xem cả quy trình được mô tả trong tài liệu và cách nhân viên thực sự làm việc. Quy trình chính thức có thể không phản ánh các thao tác thủ công, bảng tính cá nhân, kênh trao đổi không chính thức hoặc ngoại lệ đã trở thành thông lệ.

## 2. Phạm vi và nguyên tắc phân tích

Trước khi thu thập thông tin, cần xác định phạm vi để việc phân tích đủ sâu và có thể hoàn thành.

### Xác định quy trình cần phân tích

Chọn quy trình dựa trên mục tiêu kinh doanh, mức độ quan trọng của dịch vụ, loại dữ liệu, mức độ phụ thuộc công nghệ, nghĩa vụ và tín hiệu rủi ro. Các quy trình xử lý dữ liệu nhạy cảm, giao dịch tài chính, truy cập đặc quyền, vận hành dịch vụ trọng yếu hoặc hoạt động phụ thuộc nhiều nhà cung cấp thường cần được ưu tiên.

Không nhất thiết bắt đầu bằng toàn bộ quy trình của tổ chức. Có thể chọn một quy trình đầu-cuối hoặc một đoạn có rủi ro cao, nhưng phải ghi rõ ranh giới và các giao diện bên ngoài phạm vi có thể ảnh hưởng đến kết quả.

### Xác định mục tiêu và tiêu chí thành công

Ghi rõ quy trình tạo ra kết quả gì, phục vụ ai và tiêu chí nào thể hiện quy trình hoạt động đúng. Ví dụ, mục tiêu của quy trình xử lý đơn hàng là ghi nhận đơn chính xác, thu tiền đúng, chuyển thông tin đến kho và giao hàng theo cam kết. Các tiêu chí có thể gồm độ chính xác giao dịch, thời gian xử lý, khả năng truy vết và tính sẵn sàng.

Mục tiêu giúp xác định hậu quả đáng quan tâm. Một chậm trễ vài phút có thể không đáng kể với báo cáo nội bộ nhưng có thể ảnh hưởng lớn đến một giao dịch thanh toán hoặc dịch vụ cần phản hồi theo thời hạn.

### Xác định ranh giới đầu-cuối

Ghi nhận sự kiện bắt đầu, đầu vào, điều kiện kết thúc, đầu ra và đối tượng nhận đầu ra. Làm rõ quy trình có bao gồm bước chuẩn bị, phê duyệt, xử lý ngoại lệ, đối soát, lưu hồ sơ và kết thúc hay không.

Ví dụ, quy trình cấp quyền có thể bắt đầu khi quản lý gửi yêu cầu, nhưng cần xác định có bao gồm xác minh nhu cầu, phê duyệt, cấp quyền kỹ thuật, thông báo cho người dùng, rà soát và thu hồi quyền hay không. Nếu chỉ phân tích đến lúc tài khoản được tạo, rủi ro quyền tồn tại quá lâu sẽ bị bỏ qua.

### Xem xét nhiều cách vận hành

Một quy trình có thể có luồng chuẩn, luồng ngoại lệ, luồng khẩn cấp và luồng xử lý thủ công khi hệ thống lỗi. Cần hỏi về ca làm việc khác nhau, địa điểm khác nhau, nhóm người dùng khác nhau và các trường hợp khối lượng tăng đột biến. Những cách vận hành ít xảy ra nhưng có tác động lớn vẫn cần được xem xét.

### Phân biệt thiết kế và thực tế

Ghi nhận riêng quy trình được quy định và quy trình thực tế. Nếu hai luồng khác nhau, cần tìm nguyên nhân và đánh giá rủi ro do sai lệch. Không nên tự kết luận hành vi khác tài liệu là vi phạm nếu chưa hiểu lý do; có thể tài liệu đã lỗi thời, quy trình thực tế đã thay đổi hoặc nhân viên đang dùng cách xử lý tạm thời.

## 3. Thu thập thông tin về quy trình

Không có một nguồn duy nhất mô tả đầy đủ cách quy trình hoạt động. Nên kết hợp nhiều phương pháp và đối chiếu thông tin để tránh phụ thuộc vào một góc nhìn.

### Rà soát tài liệu

Tài liệu có thể gồm sơ đồ quy trình, quy trình thao tác chuẩn, chính sách, biểu mẫu, hướng dẫn, ma trận phân quyền, danh mục hệ thống, hợp đồng, thỏa thuận dịch vụ, hồ sơ sự cố, báo cáo kiểm toán và chỉ số vận hành.

Khi rà soát, cần kiểm tra phiên bản, ngày hiệu lực, chủ sở hữu và phạm vi. Tài liệu cũ có thể giúp hiểu lịch sử nhưng không nên được coi là mô tả hiện tại nếu chưa xác minh.

### Phỏng vấn người thực hiện và chủ sở hữu

Phỏng vấn chủ sở hữu quy trình, nhân viên trực tiếp xử lý, người phê duyệt, IT, an toàn thông tin, pháp chế và nhà cung cấp khi cần. Câu hỏi nên đi theo công việc thực tế:

- Anh/chị nhận yêu cầu từ đâu và làm thế nào để xác minh yêu cầu hợp lệ?
- Thông tin được nhập, kiểm tra, sửa và chuyển cho ai?
- Bước nào cần phê duyệt và ai có quyền phê duyệt?
- Khi hệ thống lỗi hoặc dữ liệu thiếu, anh/chị xử lý thế nào?
- Có thao tác thủ công, tệp riêng hoặc kênh trao đổi khác quy trình không?
- Những lỗi, gian lận hoặc sự cố nào từng xảy ra hoặc suýt xảy ra?
- Làm sao biết bước đã hoàn thành và có bằng chứng gì?

Nên hỏi người thực hiện về ví dụ gần đây thay vì chỉ hỏi họ có tuân thủ quy trình hay không. Câu trả lời chung như “mọi thứ đều được kiểm tra” cần được làm rõ bằng thao tác, tiêu chí và hồ sơ thực tế.

### Quan sát trực tiếp

Quan sát một hoặc nhiều lượt thực hiện giúp phát hiện thao tác không được mô tả trong tài liệu: ghi chép tạm, dùng tài khoản chung, chuyển tệp qua email cá nhân, bỏ qua bước khi quá tải hoặc phê duyệt qua kênh không chính thức. Cần thông báo và thực hiện quan sát phù hợp với quy định về quyền riêng tư, bảo mật và hoạt động của tổ chức.

Quan sát một lần không chứng minh mọi lượt đều giống nhau. Nên xem xét các trường hợp bình thường, ngoại lệ và khối lượng cao nếu có thể.

### Phân tích dữ liệu vận hành

Dữ liệu như nhật ký hệ thống, hồ sơ giao dịch, thời gian xử lý, hàng đợi, lỗi, yêu cầu hỗ trợ, kết quả đối soát và lịch sử thay đổi có thể cho thấy nơi thường xảy ra chậm trễ hoặc sai lệch. Dữ liệu cần được hiểu theo nguồn, phạm vi, chất lượng và giới hạn.

Ví dụ, số lượng giao dịch bị trả lại có thể tăng do lỗi tích hợp, dữ liệu đầu vào không chính xác hoặc quy trình kiểm tra chưa đủ. Chỉ số là tín hiệu cần điều tra, chưa tự động chứng minh nguyên nhân.

### Đối chiếu nhiều nguồn

Nếu tài liệu nói rằng mọi yêu cầu đều được phê duyệt trước khi cấp quyền, nhưng nhật ký cho thấy có tài khoản được tạo trước thời điểm phê duyệt, cần xác minh sự khác biệt. Có thể là lỗi đồng bộ thời gian, quy trình khẩn cấp, dữ liệu không đầy đủ hoặc kiểm soát không hoạt động. Kết luận phải dựa trên bằng chứng bổ sung.

## 4. Mô tả các thành phần của quy trình

Một mô tả hữu ích cần thể hiện các thành phần đủ để phân tích luồng công việc và điểm rủi ro.

| Thành phần | Nội dung cần ghi nhận | Ví dụ trong quy trình thanh toán |
|---|---|---|
| Mục tiêu | Kết quả quy trình cần đạt | Thanh toán đúng nhà cung cấp, đúng số tiền và đúng hạn |
| Sự kiện bắt đầu | Điều kiện kích hoạt quy trình | Nhận hóa đơn từ nhà cung cấp |
| Đầu vào | Thông tin hoặc tài liệu cần xử lý | Hóa đơn, đơn mua, biên bản nghiệm thu, thông tin tài khoản |
| Hoạt động | Các bước thực hiện theo thứ tự hoặc điều kiện | Kiểm tra hóa đơn, đối chiếu, phê duyệt, tạo lệnh thanh toán |
| Vai trò | Người thực hiện, phê duyệt, giám sát và bên nhận | Kế toán công nợ, quản lý ngân sách, người phê duyệt thanh toán |
| Quyết định | Điều kiện chấp nhận, từ chối hoặc chuyển cấp | Hóa đơn hợp lệ và khớp đơn mua hay không |
| Đầu ra | Kết quả được tạo hoặc chuyển giao | Lệnh thanh toán, chứng từ và thông báo |
| Thông tin | Dữ liệu được xem, tạo, sửa hoặc chia sẻ | Thông tin nhà cung cấp, số tiền, tài khoản ngân hàng |
| Hệ thống và thiết bị | Ứng dụng, hạ tầng và công cụ hỗ trợ | ERP, email, ngân hàng điện tử, máy trạm |
| Kiểm soát | Cơ chế ngăn ngừa, phát hiện hoặc khắc phục | Phân tách nhiệm vụ, xác minh thay đổi tài khoản, đối soát |
| Phụ thuộc | Nhà cung cấp, dịch vụ hoặc quy trình khác | Ngân hàng, hệ thống mua hàng, nhà cung cấp hóa đơn điện tử |
| Ngoại lệ | Cách xử lý khi luồng chuẩn không thể thực hiện | Hóa đơn khẩn cấp, thiếu chứng từ, hệ thống ngân hàng lỗi |

Nên ghi nhận cả người hoặc hệ thống nhận đầu ra của mỗi bước. Rủi ro có thể phát sinh tại điểm chuyển giao, khi trách nhiệm không rõ hoặc thông tin bị thay đổi giữa hai đơn vị.

## 5. Lập sơ đồ quy trình

Sơ đồ giúp các bên nhìn thấy thứ tự hoạt động, vai trò, điểm quyết định và luồng thông tin. Có thể dùng lưu đồ đơn giản, sơ đồ swimlane hoặc BPMN tùy độ phức tạp.

### Lưu đồ cơ bản

Các ký hiệu thường dùng:

- Hình chữ nhật: hoạt động hoặc bước xử lý.
- Hình thoi: quyết định hoặc điều kiện rẽ nhánh.
- Hình bầu dục: điểm bắt đầu hoặc kết thúc.
- Mũi tên: luồng công việc hoặc thứ tự bước.
- Ký hiệu tài liệu hoặc kho dữ liệu: thông tin được tạo, sử dụng hoặc lưu trữ.

Sơ đồ không cần quá phức tạp. Mục tiêu là giúp người đọc xác định nơi có dữ liệu, quyền quyết định, kiểm soát và phụ thuộc.

### Swimlane theo vai trò

Swimlane chia sơ đồ theo cá nhân, nhóm hoặc hệ thống chịu trách nhiệm. Cách này đặc biệt hữu ích khi quy trình đi qua nhiều phòng ban. Điểm chuyển lane giúp nhận diện giao diện cần kiểm soát như bàn giao dữ liệu, phê duyệt, xác minh danh tính và xác nhận hoàn thành.

Ví dụ luồng xử lý quyền truy cập:

```text
Người dùng          Quản lý             Data/System Owner        IT / IAM
    |                  |                         |                   |
    |-- Gửi yêu cầu -->|                         |                   |
    |                  |-- Xác nhận nhu cầu ---->|                   |
    |                  |                         |-- Phê duyệt ------|
    |                  |                         |                   |-- Cấp quyền
    |<---------------- Thông báo hoàn tất ---------------------------|
    |                  |                         |                   |
    |             Rà soát quyền theo chu kỳ / khi đổi vai trò         |
    |                  |                         |                   |-- Thu hồi
```

Sơ đồ trên chỉ minh họa luồng cơ bản. Quy trình thực tế có thể có bước xác minh danh tính, kiểm tra xung đột nhiệm vụ, phê duyệt bổ sung, cấp quyền tạm thời, kiểm tra sau cấp và xử lý yêu cầu khẩn cấp.

### Mô tả bằng BPMN hoặc công cụ tương đương

Với quy trình phức tạp, BPMN có thể biểu diễn sự kiện, hoạt động, cổng quyết định, thông điệp và lane theo vai trò. Không cần sử dụng ký hiệu chuyên sâu nếu người tham gia không quen. Sơ đồ phải có chú giải, phạm vi, phiên bản, người xác nhận và ngày cập nhật.

### Ghi nhận luồng thông tin riêng

Sơ đồ quy trình mô tả hoạt động; sơ đồ luồng dữ liệu cho biết thông tin đi từ nguồn nào đến đích nào, qua hệ thống nào và được chia sẻ với ai. Hai sơ đồ bổ sung cho nhau. Với dữ liệu nhạy cảm, cần ghi cả bản sao, xuất dữ liệu, nhật ký, sao lưu, môi trường thử nghiệm và truy cập hỗ trợ từ xa khi liên quan.

## 6. Nhận diện rủi ro tại từng bước

Sau khi mô tả quy trình, phân tích từng bước bằng một tập câu hỏi nhất quán. Có thể xem xét sáu nhóm tình huống:

1. **Sai sót hoặc thiếu sót:** nhập sai, bỏ bước, kiểm tra không đầy đủ, xử lý nhầm người nhận hoặc không cập nhật dữ liệu.
2. **Hành vi cố ý hoặc lạm dụng:** giả mạo, gian lận, vượt quyền, sử dụng dữ liệu sai mục đích, che giấu thay đổi hoặc thông đồng.
3. **Lỗi công nghệ:** hệ thống ngừng hoạt động, cấu hình sai, tích hợp lỗi, mất đồng bộ, lỗi phần mềm hoặc thiết bị hỏng.
4. **Mất tính bí mật, toàn vẹn hoặc sẵn sàng:** thông tin bị lộ, bị sửa, bị xóa hoặc không thể truy cập khi cần.
5. **Thất bại của bên thứ ba:** nhà cung cấp không đáp ứng, bị sự cố, mất năng lực hoặc thay đổi dịch vụ không được thông báo.
6. **Thiếu tuân thủ hoặc khả năng truy vết:** không đáp ứng nghĩa vụ, thiếu hồ sơ, không xác định được người phê duyệt hoặc không chứng minh được hành động.

### Câu hỏi theo từng bước

- Đầu vào có thể giả mạo, sai, thiếu hoặc đến từ nguồn không đáng tin không?
- Danh tính người gửi và người thực hiện có được xác minh không?
- Người thực hiện có quyền vượt quá nhu cầu công việc không?
- Có một người vừa tạo, vừa phê duyệt và vừa đối soát cùng giao dịch không?
- Dữ liệu có thể bị sửa đổi hoặc chia sẻ mà không để lại dấu vết không?
- Hệ thống có điểm lỗi đơn, phụ thuộc chung hoặc giới hạn năng lực không?
- Khi bước thất bại, có cơ chế phát hiện, cảnh báo, xử lý và khôi phục không?
- Bằng chứng có đầy đủ, chính xác và được bảo vệ không?
- Ngoại lệ có được phê duyệt, giới hạn thời gian và rà soát không?

### Xem xét điểm chuyển giao

Điểm chuyển giao thường có rủi ro vì một bên gửi thông tin còn bên khác tiếp nhận và dựa vào thông tin đó. Cần kiểm tra định dạng, tính toàn vẹn, người nhận, xác nhận tiếp nhận, thời điểm, kênh truyền và trách nhiệm khi dữ liệu bị thiếu hoặc sai.

Ví dụ, khi bộ phận nhân sự thông báo nhân viên nghỉ việc cho IT, nếu danh sách không bao gồm tài khoản tại ứng dụng do nhà cung cấp quản lý thì quyền có thể còn hiệu lực. Rủi ro nằm ở giao diện giữa quy trình nhân sự và quản lý danh tính, không chỉ ở hệ thống IAM.

## 7. Phân tích kiểm soát trong quy trình

Không chỉ ghi nhận điều có thể sai; cần tìm hiểu các kiểm soát hiện có và bằng chứng cho thấy chúng đang hoạt động.

### Phân loại kiểm soát theo chức năng

- **Ngăn ngừa (preventive):** giảm khả năng sự kiện xảy ra, như phân quyền, xác thực mạnh, phê duyệt trước và phân tách nhiệm vụ.
- **Phát hiện (detective):** phát hiện sự kiện hoặc sai lệch, như cảnh báo, đối soát, rà soát nhật ký và kiểm tra mẫu.
- **Khắc phục (corrective):** giảm hậu quả hoặc khôi phục, như thu hồi quyền, phục hồi bản sao lưu, sửa dữ liệu và xử lý sự cố.

Một quy trình tốt thường kết hợp các loại kiểm soát. Chỉ dựa vào phát hiện sau sự kiện có thể không đủ nếu hậu quả xảy ra nhanh hoặc khó đảo ngược.

### Đánh giá điểm kiểm soát

Với mỗi kiểm soát, ghi nhận:

- Mục tiêu kiểm soát và rủi ro cần xử lý.
- Người sở hữu, người thực hiện và người phê duyệt.
- Thời điểm hoặc tần suất thực hiện.
- Phạm vi hệ thống, dữ liệu và giao dịch được bao phủ.
- Tiêu chí đạt, ngưỡng và cách xử lý ngoại lệ.
- Bằng chứng thiết kế và bằng chứng vận hành.
- Phụ thuộc vào dữ liệu, công cụ hoặc nhà cung cấp.

Không nên kết luận kiểm soát hiệu quả chỉ vì quy trình có nêu một bước kiểm tra. Cần xác minh bước đó có thực sự được thực hiện, bởi người có thẩm quyền, trên đầy đủ phạm vi và có kết quả phù hợp hay không.

### Tìm khoảng trống kiểm soát

Khoảng trống có thể là không có kiểm soát, kiểm soát thiết kế sai, phạm vi không đầy đủ, thực hiện không nhất quán, bằng chứng không đáng tin hoặc không có người chịu trách nhiệm. Một kiểm soát cũng có thể bị vô hiệu hóa bởi bước khác, ví dụ phê duyệt được thực hiện nhưng người phê duyệt dùng chung tài khoản với người tạo giao dịch.

### Tránh đếm kiểm soát thay cho đánh giá rủi ro

Số lượng kiểm soát không cho biết rủi ro đã giảm bao nhiêu. Một kiểm soát có thể bao phủ nhiều tình huống nhưng yếu ở điểm quyết định quan trọng. Cần đánh giá khả năng ngăn ngừa hoặc phát hiện sự kiện, mức giảm tác động và bằng chứng thực tế.

## 8. Xác định tài sản và phụ thuộc trong quy trình

Mỗi bước quy trình có thể sử dụng nhiều loại tài sản. Cần ghi nhận những tài sản có ảnh hưởng đến mục tiêu và những phụ thuộc có thể làm rủi ro lan rộng.

| Nhóm tài sản hoặc phụ thuộc | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Thông tin và dữ liệu | Hồ sơ khách hàng, hóa đơn, hợp đồng, giao dịch | Tiết lộ, sai lệch, mất dữ liệu, lưu giữ không phù hợp |
| Ứng dụng và phần mềm | ERP, CRM, hệ thống quản lý tài liệu, API | Lỗi ứng dụng, truy cập trái phép, thay đổi không kiểm soát |
| Hạ tầng | Máy chủ, mạng, đám mây, thiết bị lưu trữ | Gián đoạn, cấu hình sai, lỗi điểm đơn |
| Danh tính và quyền | Tài khoản nhân viên, tài khoản dịch vụ, tài khoản nhà cung cấp | Chiếm quyền, quyền tồn tại quá hạn, lạm dụng đặc quyền |
| Con người và tri thức | Nhân viên xử lý, chuyên gia, người phê duyệt | Sai sót, thiếu kỹ năng, phụ thuộc cá nhân, thông đồng |
| Địa điểm và thiết bị | Văn phòng, kho, thiết bị đầu cuối, thiết bị di động | Mất cắp, truy cập vật lý, hỏng hóc hoặc môi trường không phù hợp |
| Nhà cung cấp và đối tác | Ngân hàng, dịch vụ đám mây, nhà vận chuyển, đơn vị xử lý dữ liệu | Gián đoạn, rò rỉ, thay đổi dịch vụ, phụ thuộc tập trung |
| Hồ sơ và bằng chứng | Nhật ký, phiếu phê duyệt, biên bản, bản sao lưu | Thiếu, sai, bị sửa hoặc không truy xuất được |

### Xác định phụ thuộc trọng yếu

Hỏi điều gì sẽ xảy ra nếu một hệ thống, người có kỹ năng, kết nối, địa điểm hoặc nhà cung cấp không sẵn sàng. Xem xét phụ thuộc chung giữa nhiều quy trình. Ví dụ, nhiều dịch vụ có thể cùng dùng một nhà cung cấp định danh; sự cố tại nhà cung cấp đó có thể ảnh hưởng đồng thời đến đăng nhập, phê duyệt và giám sát.

### Nhận diện tài sản không chính thức

Bảng tính cá nhân, thư mục chia sẻ, email, tin nhắn, thiết bị di động và tài khoản dùng chung có thể trở thành một phần của quy trình thực tế. Chúng cần được xem xét nếu lưu hoặc chuyển thông tin có giá trị. Không nên bỏ qua chỉ vì chúng không xuất hiện trong danh mục hệ thống chính thức.

## 9. Chuyển phát hiện thành kịch bản rủi ro

Một phát hiện trong quá trình phân tích chưa tự động là risk statement hoàn chỉnh. Cần chuyển nó thành kịch bản thể hiện điều kiện, sự kiện và hậu quả đối với mục tiêu.

Ví dụ phát hiện: “Danh sách nhân viên nghỉ việc được gửi qua email mỗi tuần và IT cập nhật quyền thủ công”. Đây là mô tả cách vận hành và có thể là một điểm yếu. Kịch bản rủi ro có thể là:

> Do việc thông báo nghỉ việc và thu hồi quyền phụ thuộc vào danh sách gửi thủ công theo tuần, tài khoản của nhân viên đã nghỉ có thể tiếp tục truy cập các ứng dụng trong khoảng thời gian chưa được cập nhật, dẫn đến truy cập trái phép hoặc tiết lộ thông tin nội bộ.

Một kịch bản cần chỉ rõ:

- Quy trình và mục tiêu bị ảnh hưởng.
- Bước hoặc điểm chuyển giao liên quan.
- Tài sản, hệ thống và bên liên quan.
- Nguyên nhân hoặc điều kiện góp phần.
- Sự kiện không mong muốn có thể xảy ra.
- Hậu quả nếu sự kiện xảy ra.
- Kiểm soát hiện có và bằng chứng cần kiểm tra.
- Chủ sở hữu rủi ro và các đơn vị phối hợp.

### Một phát hiện có thể tạo ra nhiều rủi ro

Một điểm yếu có thể dẫn đến nhiều kịch bản. Ví dụ, quyền truy cập rộng có thể làm tăng nguy cơ xem dữ liệu trái phép, sửa đổi dữ liệu hoặc xóa dữ liệu. Nếu hậu quả, chủ sở hữu hoặc cách xử lý khác nhau đáng kể, nên tách thành các risk statement riêng.

### Một rủi ro có thể liên quan nhiều bước

Sự kiện có thể bắt đầu ở một bước và tác động đến nhiều bước tiếp theo. Ví dụ, dữ liệu nhà cung cấp bị thay đổi trái phép có thể ảnh hưởng đến phê duyệt, thanh toán, đối soát và báo cáo. Cần mô tả phạm vi lan truyền để tránh đánh giá chỉ tại điểm phát sinh.

## 10. Quy trình phân tích quy trình từng bước

Có thể sử dụng trình tự sau cho một buổi phân tích có cấu trúc.

### Bước 1: Chọn quy trình và xác định mục tiêu

Chọn quy trình dựa trên mức độ quan trọng, rủi ro và phạm vi được giao. Ghi mục tiêu, chủ sở hữu, khách hàng nội bộ hoặc bên ngoài và kết quả cần duy trì.

### Bước 2: Xác định ranh giới và bên liên quan

Ghi sự kiện bắt đầu, kết thúc, đầu vào, đầu ra, đơn vị tham gia, nhà cung cấp và quy trình liên kết. Xác định người có thể xác nhận mô tả thực tế.

### Bước 3: Thu thập bằng chứng và mô tả luồng hiện tại

Rà soát tài liệu, phỏng vấn, quan sát và xem dữ liệu vận hành. Lập sơ đồ luồng chuẩn và các luồng ngoại lệ. Ghi khác biệt giữa tài liệu và thực tế.

### Bước 4: Liệt kê từng bước và điểm quyết định

Với mỗi bước, ghi người thực hiện, hệ thống, thông tin, quyền cần có, đầu vào, đầu ra, điều kiện chấp nhận và điểm chuyển giao. Làm rõ hoạt động thủ công và tự động.

### Bước 5: Xác định tài sản và phụ thuộc

Gắn từng bước với dữ liệu, ứng dụng, hạ tầng, danh tính, con người, địa điểm, nhà cung cấp và hồ sơ liên quan. Xác định điểm lỗi đơn và phụ thuộc chung.

### Bước 6: Nhận diện sự kiện và điều kiện rủi ro

Xem xét sai sót, lạm dụng, lỗi công nghệ, gián đoạn, tiết lộ, sửa đổi, mất dữ liệu, vi phạm nghĩa vụ và thất bại của bên thứ ba. Tập trung vào điểm chuyển giao, quyền phê duyệt và ngoại lệ.

### Bước 7: Xác định kiểm soát hiện có

Ghi kiểm soát ngăn ngừa, phát hiện và khắc phục; người chịu trách nhiệm; phạm vi; tần suất; bằng chứng; ngoại lệ và phụ thuộc. Xác minh cách kiểm soát vận hành thực tế.

### Bước 8: Phân tích hậu quả và xây dựng risk statement

Liên kết sự kiện với mục tiêu, hoạt động và bên liên quan. Viết kịch bản rõ ràng, tránh gộp nhiều sự kiện khác nhau. Ghi giả định và thông tin cần xác minh.

### Bước 9: Xác nhận và đưa vào hồ sơ rủi ro

Trao đổi với chủ sở hữu quy trình và risk owner để xác nhận phạm vi, nguyên nhân, sự kiện và hậu quả. Gán người chịu trách nhiệm, liên kết tài sản, kiểm soát và bằng chứng.

### Bước 10: Chuyển sang đánh giá và theo dõi

Đánh giá khả năng xảy ra, tác động và hiệu lực kiểm soát theo phương pháp của tổ chức. Ưu tiên rủi ro, giao hành động và xác định điều kiện rà soát lại khi quy trình thay đổi.

## 11. Tình huống thực hành: phân tích quy trình xử lý đơn hàng trực tuyến

Một doanh nghiệp bán lẻ nhận đơn hàng qua website và ứng dụng di động. Đơn hàng được ghi vào hệ thống thương mại điện tử, chuyển sang hệ thống quản lý kho, thanh toán qua nhà cung cấp bên ngoài và giao cho đơn vị vận chuyển. Bộ phận hỗ trợ khách hàng có thể chỉnh sửa một số thông tin khi khách yêu cầu.

### Mục tiêu và phạm vi

Mục tiêu của quy trình là tiếp nhận đơn hàng chính xác, thu tiền đúng, giao hàng đúng người và cập nhật trạng thái để khách hàng theo dõi. Phạm vi bắt đầu khi khách gửi đơn và kết thúc khi đơn được giao, đối soát và hồ sơ được lưu theo yêu cầu.

Các bên tham gia gồm khách hàng, nền tảng bán hàng, bộ phận thanh toán, kho, hỗ trợ khách hàng, nhà cung cấp thanh toán, đơn vị vận chuyển và nhóm vận hành hệ thống.

### Mô tả luồng quy trình

| Bước | Hoạt động | Vai trò / hệ thống | Thông tin chính | Điểm cần kiểm tra |
|---|---|---|---|---|
| 1 | Khách tạo đơn | Khách hàng, website/app | Sản phẩm, số lượng, địa chỉ, thông tin liên hệ | Xác thực phiên, kiểm tra dữ liệu đầu vào và chống tạo đơn giả |
| 2 | Xác nhận đơn | Nền tảng thương mại điện tử | Mã đơn, giá, tồn kho, trạng thái | Tính toàn vẹn giá và trạng thái; chống gửi lặp |
| 3 | Xử lý thanh toán | Cổng thanh toán và hệ thống đơn hàng | Số tiền, mã giao dịch, trạng thái thanh toán | Xác minh phản hồi, bảo vệ thông tin thanh toán và đối soát |
| 4 | Chuyển yêu cầu đến kho | Hệ thống đơn hàng, WMS | Mã đơn, mặt hàng, địa chỉ giao | Xác thực giao diện tích hợp và tính đầy đủ dữ liệu |
| 5 | Soạn và bàn giao hàng | Nhân viên kho, đơn vị vận chuyển | Phiếu lấy hàng, mã vận đơn | Xác minh đơn, người nhận và bằng chứng bàn giao |
| 6 | Hỗ trợ thay đổi | Nhân viên hỗ trợ, CRM | Yêu cầu đổi địa chỉ hoặc hủy đơn | Xác minh người yêu cầu, thẩm quyền và thời điểm thay đổi |
| 7 | Giao hàng và đóng đơn | Đơn vị vận chuyển, nền tảng | Trạng thái giao, xác nhận nhận hàng | Tính xác thực của trạng thái và bảo vệ thông tin người nhận |
| 8 | Đối soát và lưu hồ sơ | Tài chính, hệ thống báo cáo | Giao dịch, hoàn tiền, phí và chứng từ | Đối soát độc lập, quyền truy cập và lưu giữ bằng chứng |

### Nhận diện rủi ro theo bước

| Bước | Điều kiện hoặc điểm yếu | Sự kiện có thể xảy ra | Hậu quả tiềm tàng |
|---|---|---|---|
| Tạo đơn | Kiểm tra đầu vào và giới hạn tốc độ chưa phù hợp | Bot hoặc người dùng tạo đơn giả với số lượng lớn | Tồn kho bị giữ sai, hệ thống quá tải và nhân viên phải xử lý thủ công |
| Xác nhận đơn | Giá hoặc trạng thái đơn có thể bị sửa qua giao diện không được bảo vệ đầy đủ | Đơn hàng được xác nhận với giá hoặc trạng thái sai | Thất thoát doanh thu, khiếu nại và sai lệch dữ liệu |
| Thanh toán | Phản hồi từ nhà cung cấp chưa được xác minh đầy đủ | Đơn được đánh dấu đã thanh toán dù giao dịch chưa thành công | Giao hàng không thu được tiền hoặc phát sinh gian lận |
| Chuyển kho | Tích hợp thiếu kiểm tra tính toàn vẹn và chống gửi lặp | Kho nhận yêu cầu trùng hoặc sai mặt hàng | Giao nhầm, thiếu hàng và sai lệch tồn kho |
| Bàn giao vận chuyển | Xác minh người nhận và chứng từ chưa đầy đủ | Hàng được bàn giao sai người hoặc trạng thái giao bị giả mạo | Mất hàng, tranh chấp và chi phí bồi hoàn |
| Hỗ trợ thay đổi | Nhân viên có quyền sửa địa chỉ mà không xác minh đủ | Kẻ gian giả mạo khách hàng yêu cầu đổi địa chỉ | Đơn bị chuyển hướng và thất thoát hàng hóa |
| Đóng đơn | Trạng thái giao hàng phụ thuộc hoàn toàn vào dữ liệu bên ngoài | Trạng thái bị cập nhật sai hoặc chậm | Khiếu nại, hoàn tiền sai và báo cáo không chính xác |
| Đối soát | Quyền sửa dữ liệu và phê duyệt chưa tách biệt | Giao dịch bị điều chỉnh mà không có dấu vết phù hợp | Sai lệch tài chính và khó điều tra |

Các kịch bản cần được xác minh bằng hồ sơ giao dịch, nhật ký tích hợp, quy trình hỗ trợ, phân quyền và kết quả đối soát. Không nên kết luận một lỗ hổng tồn tại chỉ từ giả định; cần ghi rõ điều đã quan sát và điều cần kiểm tra thêm.

### Kiểm soát cần xem xét

Các kiểm soát có thể gồm xác thực khách hàng theo mức rủi ro, kiểm tra đầu vào, chống gửi lặp, xác minh chữ ký hoặc cơ chế tin cậy của thông điệp tích hợp, đối soát thanh toán, phân quyền theo vai trò, phê duyệt thay đổi đơn hàng, ghi nhật ký, xác minh người nhận và giám sát ngoại lệ.

Đối với yêu cầu đổi địa chỉ, có thể yêu cầu xác minh khách hàng qua kênh tin cậy, giới hạn thời điểm được sửa, ghi nhận người thực hiện và yêu cầu phê duyệt bổ sung cho đơn giá trị cao. Biện pháp cụ thể cần phù hợp với trải nghiệm khách hàng, mức rủi ro và khả năng vận hành.

### Chuyển thành risk statement

Ví dụ:

> Do nhân viên hỗ trợ có thể thay đổi địa chỉ giao hàng dựa trên yêu cầu qua kênh chưa được xác minh độc lập, kẻ gian có thể giả mạo khách hàng để chuyển hướng đơn hàng, dẫn đến mất hàng hóa, tranh chấp và tổn thất tài chính.

Risk owner có thể là chủ sở hữu nghiệp vụ của quy trình xử lý đơn hàng. Action owner có thể gồm quản lý hỗ trợ khách hàng, nhóm nền tảng và nhóm an toàn thông tin. Hồ sơ rủi ro cần liên kết với bước hỗ trợ thay đổi, dữ liệu địa chỉ, quyền sửa đơn, kiểm soát xác minh và bằng chứng nhật ký.

## 12. Tài liệu đầu ra của hoạt động phân tích

Một buổi phân tích nên tạo ra các đầu ra có thể sử dụng tiếp trong quản trị rủi ro.

| Đầu ra | Nội dung tối thiểu | Mục đích sử dụng |
|---|---|---|
| Mô tả quy trình | Mục tiêu, phạm vi, ranh giới, đầu vào, đầu ra và chủ sở hữu | Xác nhận bối cảnh phân tích |
| Sơ đồ quy trình | Các bước, vai trò, điểm quyết định và chuyển giao | Nhìn thấy luồng công việc và giao diện |
| Sơ đồ luồng thông tin | Nguồn, đích, hệ thống, nơi lưu và bên nhận | Nhận diện tài sản và luồng dữ liệu |
| Danh mục tài sản và phụ thuộc | Thông tin, hệ thống, con người, địa điểm và nhà cung cấp | Liên kết với quản trị tài sản |
| Danh sách kiểm soát | Mục tiêu, owner, operator, tần suất, phạm vi và bằng chứng | Đánh giá thiết kế và vận hành |
| Danh sách phát hiện | Sai lệch, khoảng trống, ngoại lệ và thông tin cần xác minh | Theo dõi vấn đề và nguyên nhân |
| Risk statement | Nguyên nhân/điều kiện, sự kiện và hậu quả | Đưa vào hồ sơ rủi ro |
| Danh sách hành động | Hành động, chủ sở hữu, thời hạn và bằng chứng hoàn thành | Xử lý khoảng trống và giảm rủi ro |

Đầu ra cần có phiên bản, ngày, người lập, người xác nhận và phạm vi. Nếu sơ đồ chỉ là bản nháp, phải ghi trạng thái để tránh bị dùng như mô tả đã được phê duyệt.

## 13. Vai trò và trách nhiệm trong phân tích quy trình

Phân tích quy trình cần người hiểu nghiệp vụ và người có chuyên môn về rủi ro, dữ liệu và công nghệ.

| Vai trò | Trách nhiệm |
|---|---|
| Process owner – Chủ sở hữu quy trình | Xác nhận mục tiêu, phạm vi, luồng công việc và tác động nghiệp vụ; chịu trách nhiệm về quy trình |
| Process participants – Người tham gia | Mô tả công việc thực tế, ngoại lệ, thao tác thủ công và vấn đề gặp phải |
| Risk owner – Chủ sở hữu rủi ro | Xác nhận rủi ro thuộc phạm vi và theo dõi quyết định xử lý |
| Information / data owner | Xác định giá trị, phân loại, quyền sử dụng và tác động liên quan đến thông tin |
| IT / System owner | Mô tả hệ thống, tích hợp, cấu hình, phụ thuộc và kiểm soát kỹ thuật |
| Information security / Risk | Điều phối phương pháp, nhận diện kịch bản, phân tích kiểm soát và duy trì hồ sơ rủi ro |
| Legal / Privacy / Compliance | Tư vấn nghĩa vụ, dữ liệu cá nhân, hợp đồng và yêu cầu chuyên ngành |
| Nhà cung cấp hoặc đối tác | Cung cấp thông tin về dịch vụ, giao diện, trách nhiệm và kiểm soát trong phạm vi hợp đồng |

Người phân tích cần ghi nhận ý kiến khác nhau và xác định nội dung cần xác minh. Không nên để một cá nhân tự xác nhận toàn bộ quy trình nếu các bước nằm ở nhiều đơn vị hoặc phụ thuộc nhà cung cấp.

## 14. Những sai lầm thường gặp

**Chỉ đọc quy trình trên giấy.** Tài liệu có thể lỗi thời hoặc bỏ qua thao tác thực tế. Cần kết hợp phỏng vấn, quan sát và dữ liệu vận hành.

**Chọn phạm vi quá rộng.** Phân tích toàn bộ tổ chức trong một lần dễ dẫn đến mô tả hời hợt. Nên xác định quy trình, mục tiêu và ranh giới đủ rõ, đồng thời ghi nhận các giao diện ngoài phạm vi.

**Bỏ qua luồng ngoại lệ.** Sự cố thường xuất hiện khi quy trình chuẩn không thể thực hiện. Cần xem cách xử lý khẩn cấp, thủ công, thiếu dữ liệu và hệ thống gián đoạn.

**Chỉ tập trung vào công nghệ.** Rủi ro có thể phát sinh từ phân công, phê duyệt, bàn giao, năng lực, hợp đồng hoặc cách nhân viên sử dụng thông tin. Cần xem toàn bộ quy trình và các bên liên quan.

**Không ghi nhận điểm chuyển giao.** Nhiều lỗi xuất hiện khi thông tin hoặc trách nhiệm chuyển từ đơn vị này sang đơn vị khác. Cần xác định người gửi, người nhận, xác nhận và bằng chứng.

**Coi kiểm soát trong tài liệu là kiểm soát đang hoạt động.** Phải kiểm tra bằng chứng thực tế, phạm vi và tính nhất quán của việc thực hiện.

**Nhầm phát hiện với risk statement.** “Không có phê duyệt” là phát hiện; cần mô tả sự kiện và hậu quả có thể xảy ra để hình thành kịch bản rủi ro.

**Gộp nhiều kịch bản khác nhau.** Một tuyên bố quá rộng làm khó đánh giá và phân công. Tách kịch bản khi nguyên nhân, hậu quả hoặc chủ sở hữu khác nhau đáng kể.

**Không xác nhận sơ đồ với người vận hành.** Sơ đồ do người phân tích tự dựng có thể bỏ sót bước hoặc mô tả sai. Cần walkthrough và xác nhận của chủ sở hữu quy trình.

**Không cập nhật khi quy trình thay đổi.** Tích hợp mới, nhà cung cấp mới, thay đổi vai trò hoặc tự động hóa có thể làm xuất hiện rủi ro mới. Cần gắn phân tích với quản lý thay đổi.

## 15. Câu hỏi tự kiểm tra

1. Vì sao phân tích quy trình giúp nhận diện rủi ro tốt hơn việc chỉ kiểm tra danh mục hệ thống?
2. Hãy xác định ranh giới đầu-cuối của quy trình cấp quyền truy cập và nêu hai điểm chuyển giao quan trọng.
3. Phân biệt quy trình được thiết kế với cách quy trình thực tế đang được thực hiện. Cần dùng nguồn nào để xác minh?
4. Một quy trình có sử dụng bảng tính cá nhân để xử lý dữ liệu khách hàng. Những rủi ro nào cần được xem xét?
5. Vì sao cần phân tích cả luồng ngoại lệ và thao tác thủ công?
6. Hãy nêu ví dụ về kiểm soát ngăn ngừa, phát hiện và khắc phục trong quy trình thanh toán.
7. Chuyển phát hiện “nhân viên hỗ trợ có quyền sửa địa chỉ giao hàng” thành một risk statement có nguyên nhân, sự kiện và hậu quả.
8. Những đầu ra nào cần được lưu sau một buổi phân tích quy trình?

## Kết luận

Phân tích quy trình giúp nhận diện rủi ro trong bối cảnh công việc thực tế bằng cách làm rõ mục tiêu, phạm vi, bước xử lý, vai trò, thông tin, hệ thống, kiểm soát và phụ thuộc. Việc kết hợp tài liệu, phỏng vấn, quan sát và dữ liệu vận hành giúp phát hiện cả sai lệch trong luồng chuẩn, thao tác thủ công và rủi ro tại điểm chuyển giao. Khi phát hiện được chuyển thành kịch bản có nguyên nhân, sự kiện, hậu quả, chủ sở hữu và bằng chứng, tổ chức có thể đánh giá, ưu tiên và xử lý rủi ro gắn với hoạt động kinh doanh một cách nhất quán.
