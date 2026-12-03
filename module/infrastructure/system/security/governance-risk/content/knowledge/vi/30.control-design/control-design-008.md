# Đánh giá control design

## 1. Control design là gì?

**Control design (thiết kế kiểm soát)** mô tả cách một biện pháp kiểm soát được xây dựng để xử lý một nguyên nhân, sự kiện hoặc hậu quả trong kịch bản rủi ro. Thiết kế cho biết kiểm soát cần đạt mục tiêu gì, hoạt động như thế nào, áp dụng cho phạm vi nào, ai chịu trách nhiệm, được thực hiện khi nào và tạo ra bằng chứng gì.

**Đánh giá control design (đánh giá thiết kế kiểm soát)** là quá trình xem xét liệu kiểm soát, nếu được triển khai và vận hành đúng như mô tả, có đủ khả năng xử lý rủi ro đã xác định hay không. Việc đánh giá tập trung vào tính phù hợp, đầy đủ và khả năng thực hiện của thiết kế so với kịch bản rủi ro, mục tiêu kiểm soát, khẩu vị rủi ro và yêu cầu áp dụng.

Ví dụ, tổ chức muốn ngăn người không có thẩm quyền truy cập tài khoản quản trị. Thiết kế kiểm soát có thể yêu cầu mọi tài khoản đặc quyền dùng MFA, quyền chỉ được cấp khi có phê duyệt, phiên truy cập phải được ghi log và quyền tạm thời tự hết hạn. Khi đánh giá thiết kế, người xem xét cần xác định liệu các yêu cầu đó có xử lý các đường dẫn truy cập trái phép, bao phủ mọi loại tài khoản đặc quyền, có cơ chế cho tài khoản khẩn cấp và tạo được bằng chứng để kiểm tra hay không.

Một thiết kế được mô tả tốt chưa chứng minh kiểm soát đã được triển khai hoặc vận hành hiệu quả. Đây là điểm cần giữ rõ trong toàn bộ quy trình quản trị rủi ro. Đánh giá thiết kế trả lời câu hỏi “nếu làm đúng như thiết kế thì kiểm soát có phù hợp không?”; việc xác minh triển khai và vận hành trả lời các câu hỏi tiếp theo về trạng thái thực tế.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá control design giúp xác định kiểm soát nào đủ phù hợp để xử lý rủi ro, kiểm soát nào cần thiết kế lại và khoảng trống nào cần đưa vào kế hoạch treatment. Kết quả cần hỗ trợ quyết định có căn cứ, phân định trách nhiệm và lưu bằng chứng phục vụ kiểm toán.

## 2. Phân biệt thiết kế, triển khai và hiệu lực vận hành

Ba lớp đánh giá có quan hệ với nhau nhưng không thay thế nhau:

| Lớp xem xét | Câu hỏi chính | Ví dụ với kiểm soát MFA |
|---|---|---|
| Design effectiveness – Hiệu quả thiết kế | Nếu thực hiện đúng, kiểm soát có xử lý đúng rủi ro và bao phủ đủ phạm vi không? | Thiết kế yêu cầu MFA cho mọi tài khoản đặc quyền, kể cả tài khoản nhà cung cấp và tài khoản khẩn cấp, có quy tắc ngoại lệ rõ ràng |
| Implementation – Triển khai | Thiết kế đã được cấu hình hoặc đưa vào sử dụng trong phạm vi dự kiến chưa? | Chính sách MFA đã được cấu hình trên các hệ thống thuộc phạm vi và có danh sách tài khoản áp dụng |
| Operating effectiveness – Hiệu lực vận hành | Kiểm soát có được thực hiện nhất quán, đúng thời điểm và xử lý ngoại lệ đúng cách không? | Log xác thực và kiểm tra mẫu cho thấy MFA được yêu cầu ở các lần đăng nhập đặc quyền trong kỳ |

Một kiểm soát có thể được thiết kế phù hợp nhưng chưa triển khai. Khi đó, thiết kế có thể được đánh giá là phù hợp, nhưng kiểm soát chưa làm giảm rủi ro hiện tại. Ngược lại, một quy trình có thể được thực hiện đều đặn nhưng thiết kế sai mục tiêu; ví dụ, nhóm rà soát quyền mỗi tháng nhưng chỉ rà soát nhân viên chính thức, bỏ qua tài khoản dịch vụ và nhà cung cấp. Việc thực hiện đúng lịch không khắc phục được thiếu sót trong thiết kế.

## 3. Mục tiêu của đánh giá control design

Đánh giá thiết kế giúp tổ chức:

- Xác định kiểm soát có xử lý đúng nguyên nhân hoặc hậu quả của risk scenario hay không.
- Kiểm tra phạm vi bao phủ đối với tài sản, dữ liệu, người dùng, môi trường và bên thứ ba.
- Phát hiện thiếu sót về vai trò, tần suất, điều kiện kích hoạt, phê duyệt và xử lý ngoại lệ.
- Xem xét liệu kiểm soát có thể tạo ra bằng chứng đủ tin cậy để xác minh.
- Nhận diện phụ thuộc và điều kiện thất bại có thể làm giảm hiệu lực dự kiến.
- Xác định control gap và hành động thiết kế lại hoặc bổ sung.
- Cung cấp cơ sở trước khi đầu tư triển khai hoặc dựa vào kiểm soát để đánh giá rủi ro.

Đánh giá thiết kế không nhằm chứng minh rằng mọi tình huống đều có thể được ngăn chặn. Mục tiêu là xác định liệu thiết kế có hợp lý và tương xứng với mức rủi ro, nghĩa vụ và nguồn lực hay không, đồng thời ghi nhận phần rủi ro mà kiểm soát không thể xử lý.

## 4. Đầu vào cần có

Trước khi đánh giá, cần thu thập các thông tin sau:

1. **Risk scenario:** nguyên nhân, sự kiện, hậu quả, tài sản và mục tiêu bị ảnh hưởng.
2. **Risk assessment:** mức rủi ro, khả năng xảy ra, tác động, độ tin cậy và khoảng thời gian đánh giá.
3. **Control objective:** kết quả cần đạt để ngăn ngừa, phát hiện, hạn chế hoặc khôi phục.
4. **Control description:** mô tả hoạt động, vai trò, phạm vi, tần suất, điều kiện kích hoạt và đầu ra.
5. **Yêu cầu áp dụng:** chính sách, tiêu chuẩn nội bộ, nghĩa vụ pháp lý, hợp đồng và cam kết dịch vụ.
6. **Bối cảnh vận hành:** kiến trúc, luồng dữ liệu, phụ thuộc, loại tài khoản, môi trường và nhà cung cấp.
7. **Giới hạn và giả định:** năng lực kỹ thuật, nguồn lực, thời gian, ngoại lệ và điều kiện chưa được xác minh.

Nếu thiếu thông tin quan trọng, cần ghi rõ khoảng trống và người chịu trách nhiệm bổ sung. Không nên kết luận thiết kế phù hợp chỉ vì tên kiểm soát nghe có vẻ đúng hoặc vì một công cụ đã được mua.

## 5. Nguyên tắc đánh giá thiết kế

### 5.1. Bắt đầu từ rủi ro và mục tiêu

Đánh giá cần bắt đầu bằng kịch bản và mục tiêu kiểm soát. Một kiểm soát chỉ có ý nghĩa khi có thể giải thích nó làm giảm khả năng xảy ra, giảm hậu quả, tăng phát hiện hoặc hỗ trợ khôi phục như thế nào.

Ví dụ, sao lưu dữ liệu có thể hỗ trợ khôi phục sau khi dữ liệu bị xóa hoặc mã hóa. Tuy nhiên, sao lưu không trực tiếp ngăn người có quyền tải dữ liệu ra ngoài. Nếu risk scenario là rò rỉ dữ liệu, không nên đánh giá sao lưu như một biện pháp phòng ngừa rò rỉ.

### 5.2. Đánh giá theo phạm vi thực tế

Phạm vi cần bao gồm mọi tài sản và danh tính có liên quan đến kịch bản. Với kiểm soát truy cập, cần xem xét nhân viên, nhà thầu, nhà cung cấp, tài khoản dịch vụ, tài khoản quản trị và tài khoản khẩn cấp. Với kiểm soát sao lưu, cần xem xét dữ liệu, hệ thống, bản sao, vị trí lưu, quyền truy cập và quy trình khôi phục.

### 5.3. Thiết kế phải có thể thực hiện

Kiểm soát cần có vai trò, nguồn lực, công cụ, thông tin và thời gian phù hợp. Một yêu cầu “rà soát toàn bộ quyền mỗi ngày” có thể không khả thi nếu số lượng tài khoản rất lớn và không có công cụ hỗ trợ. Thiết kế nên dựa trên mức trọng yếu, tần suất thay đổi và khả năng vận hành thực tế.

### 5.4. Thiết kế phải tạo được bằng chứng

Nếu không thể xác định hoạt động có được thực hiện hay không, tổ chức khó giám sát và giải trình. Thiết kế cần chỉ rõ log, báo cáo, ticket, biên bản, kết quả kiểm thử hoặc dấu vết phê duyệt nào được tạo ra, ai rà soát và lưu ở đâu.

### 5.5. Xem xét thất bại và ngoại lệ

Không chỉ đánh giá điều kiện bình thường. Cần xem điều gì xảy ra khi công cụ lỗi, người phụ trách vắng mặt, log không gửi được, nhà cung cấp không phản hồi, tài khoản khẩn cấp được sử dụng hoặc kiểm soát bị vô hiệu hóa. Thiết kế tốt có cơ chế phát hiện, báo cáo và xử lý các tình huống này.

## 6. Các tiêu chí đánh giá control design

Có thể dùng bộ tiêu chí sau để xem xét một kiểm soát. Không phải tiêu chí nào cũng có trọng số như nhau; mức quan trọng phụ thuộc vào kịch bản và mục tiêu.

| Tiêu chí | Câu hỏi đánh giá | Dấu hiệu thiết kế phù hợp |
|---|---|---|
| Relevance – Tính liên quan | Control có xử lý đúng nguyên nhân, sự kiện hoặc hậu quả không? | Mối liên hệ với risk scenario được giải thích rõ |
| Coverage – Phạm vi bao phủ | Control có bao phủ đủ tài sản, danh tính, dữ liệu và môi trường không? | Phạm vi và ngoại lệ được xác định, có căn cứ |
| Precision – Độ chính xác | Control có xác định đúng điều kiện cần ngăn hoặc phát hiện không? | Quy tắc, ngưỡng và tiêu chí quyết định rõ |
| Timeliness – Tính kịp thời | Control được thực hiện đủ sớm để ngăn hoặc hạn chế hậu quả không? | Tần suất và thời gian phản hồi phù hợp với tốc độ rủi ro |
| Ownership – Trách nhiệm | Có người chịu trách nhiệm thực hiện, rà soát và xử lý ngoại lệ không? | Vai trò, quyền hạn và cơ chế thay thế rõ |
| Feasibility – Tính khả thi | Có đủ nhân lực, kỹ năng, công cụ và nguồn lực không? | Quy trình có thể vận hành trong điều kiện thực tế |
| Evidence – Bằng chứng | Hoạt động có tạo dấu vết kiểm tra được không? | Nguồn, nội dung, thời gian và người xác nhận được quy định |
| Resilience – Khả năng chịu lỗi | Điều gì xảy ra khi control hoặc phụ thuộc bị lỗi? | Có cảnh báo, xử lý sự cố, dự phòng hoặc kiểm soát bù trừ |
| Consistency – Tính nhất quán | Control có áp dụng đồng đều theo quy tắc không? | Quy tắc chuẩn, kiểm soát thay đổi và xử lý ngoại lệ rõ |
| Proportionality – Tính tương xứng | Mức kiểm soát có phù hợp với mức rủi ro và yêu cầu không? | Mức bảo vệ phù hợp mức trọng yếu, không tạo khoảng trống không chấp nhận được |

## 7. Đánh giá thiết kế theo loại kiểm soát

### 7.1. Kiểm soát phòng ngừa (preventive)

Kiểm soát phòng ngừa nhằm ngăn nguyên nhân hoặc hành động gây hại trước khi sự kiện xảy ra. Khi đánh giá, cần xem:

- Điều kiện hoặc hành động nào bị ngăn chặn?
- Quy tắc có bao phủ mọi đường truy cập liên quan không?
- Có thể bỏ qua, vô hiệu hóa hoặc đi vòng kiểm soát không?
- Có cơ chế xử lý tài khoản đặc quyền, ngoại lệ và tình huống khẩn cấp không?
- Kiểm soát có được áp dụng trước thời điểm rủi ro phát sinh không?

Ví dụ: MFA là kiểm soát phòng ngừa đối với một số đường dẫn chiếm quyền tài khoản. Thiết kế cần quy định phương thức xác thực, phạm vi tài khoản, điều kiện miễn trừ, quy trình khôi phục, xử lý thiết bị mất và giám sát thay đổi phương thức xác thực. Nếu chỉ yêu cầu MFA cho người dùng thông thường mà bỏ qua tài khoản quản trị hoặc tài khoản dịch vụ, thiết kế chưa bao phủ đầy đủ.

### 7.2. Kiểm soát phát hiện (detective)

Kiểm soát phát hiện nhằm nhận biết sự kiện hoặc dấu hiệu bất thường đủ sớm để tổ chức hành động. Cần xem:

- Nguồn dữ liệu có bao phủ tài sản và hoạt động trọng yếu không?
- Quy tắc phát hiện có gắn với hành vi hoặc dấu hiệu cần nhận biết không?
- Ngưỡng cảnh báo có phù hợp để hạn chế cảnh báo giả và bỏ sót không?
- Ai nhận cảnh báo, trong thời gian nào và theo kênh nào?
- Có quy trình phân loại, điều tra, chuyển cấp và đóng cảnh báo không?
- Có xử lý khi log bị gián đoạn hoặc nguồn dữ liệu không gửi sự kiện không?

Ví dụ: cảnh báo tải dữ liệu bất thường chỉ hữu ích nếu nền tảng ghi nhận đủ hoạt động xuất dữ liệu, ngưỡng được thiết kế theo vai trò và có người xử lý cảnh báo. Một dashboard chỉ hiển thị log mà không có quy trình xử lý chưa tạo thành một kiểm soát phát hiện đầy đủ.

### 7.3. Kiểm soát khắc phục và khôi phục

Kiểm soát khắc phục xử lý sai lệch hoặc điều kiện không an toàn đã được phát hiện; kiểm soát khôi phục đưa dịch vụ và dữ liệu về trạng thái chấp nhận được. Cần xem xét:

- Ai có quyền kích hoạt hành động và trong điều kiện nào?
- Mục tiêu thời gian phản hồi, khôi phục và mức dữ liệu có thể mất là gì?
- Quy trình có phụ thuộc vào nhà cung cấp hoặc nhân sự duy nhất không?
- Có kiểm thử, diễn tập và tiêu chí xác nhận kết quả không?
- Có cơ chế tránh đưa lại cấu hình hoặc dữ liệu lỗi vào vận hành không?

Ví dụ: bản sao lưu chỉ là một thành phần của thiết kế khôi phục. Cần quy định lịch sao lưu, phạm vi dữ liệu, quyền bảo vệ bản sao, tính tách biệt, thời gian lưu, kiểm tra tính toàn vẹn, quy trình khôi phục và kiểm thử định kỳ.

## 8. Đánh giá mức độ cụ thể của mô tả control

Một mô tả control nên trả lời được ai làm gì, với đối tượng nào, khi nào, bằng cách nào, ai rà soát và bằng chứng nào được lưu.

Có thể dùng cấu trúc:

> **[Vai trò]** thực hiện **[hoạt động]** đối với **[phạm vi]** theo **[tần suất/điều kiện kích hoạt]** bằng **[công cụ/quy trình]**; **[vai trò rà soát]** kiểm tra kết quả, ngoại lệ được xử lý theo **[quy trình]**, và bằng chứng được lưu tại **[nguồn]**.

Ví dụ chưa đủ cụ thể:

> Nhóm IT thường xuyên kiểm tra quyền truy cập.

Ví dụ tốt hơn:

> Nhóm quản trị danh tính rà soát quyền đặc quyền trên các hệ thống production vào ngày làm việc đầu tiên mỗi tháng, đối chiếu với danh sách nhân sự và yêu cầu công việc. Chủ sở hữu hệ thống xác nhận quyền cần giữ lại; quyền không còn hợp lệ được thu hồi trong hai ngày làm việc. Báo cáo rà soát, phê duyệt ngoại lệ và log thu hồi được lưu trong hệ thống quản lý truy cập.

Mô tả thứ hai giúp đánh giá được phạm vi, tần suất, trách nhiệm, hành động và bằng chứng. Tuy nhiên, vẫn cần kiểm tra liệu chu kỳ hằng tháng có đủ kịp thời so với tốc độ thay đổi quyền và mức rủi ro hay không.

## 9. Quy trình đánh giá control design

### Bước 1. Xác định risk scenario và mục tiêu kiểm soát

Chọn một kịch bản đủ cụ thể, xác định nguyên nhân, sự kiện, hậu quả, tài sản và mục tiêu bị ảnh hưởng. Viết mục tiêu kiểm soát theo kết quả cần đạt, ví dụ “chỉ danh tính được phê duyệt mới có thể truy cập dữ liệu khách hàng”.

### Bước 2. Thu thập mô tả và tài liệu thiết kế

Thu thập chính sách, quy trình, sơ đồ kiến trúc, cấu hình dự kiến, ma trận quyền, tài liệu nhà cung cấp, phân công vai trò và yêu cầu bằng chứng. Phân biệt tài liệu thiết kế với bằng chứng cho thấy đã triển khai.

### Bước 3. Lập bản đồ quan hệ risk-control

Chỉ rõ control tác động đến nguyên nhân, sự kiện hay hậu quả nào. Xác định nó là phòng ngừa, phát hiện, khắc phục hay khôi phục. Nếu một control được liên kết với nhiều risk, đánh giá sự phù hợp riêng cho từng kịch bản.

### Bước 4. Kiểm tra phạm vi và ngoại lệ

Đối chiếu phạm vi thiết kế với danh mục tài sản, dữ liệu, tài khoản, môi trường và bên thứ ba. Liệt kê các ngoại lệ, lý do, người phê duyệt và thời hạn. Xác định phần chưa được bao phủ.

### Bước 5. Đánh giá tiêu chí thiết kế

Xem xét tính liên quan, coverage, độ chính xác, thời điểm, trách nhiệm, tính khả thi, bằng chứng, khả năng chịu lỗi, tính nhất quán và tính tương xứng. Ghi nhận điểm mạnh, thiếu sót và căn cứ cho từng nhận định.

### Bước 6. Walkthrough – đi theo quy trình thực tế dự kiến

Trao đổi với người thiết kế và người vận hành dự kiến; lần theo một tình huống từ đầu đến cuối. Ví dụ, với yêu cầu cấp quyền quản trị, kiểm tra cách yêu cầu được tạo, phê duyệt, cấp, giám sát, thu hồi và lưu bằng chứng. Walkthrough giúp phát hiện bước thiếu, vai trò không rõ hoặc phụ thuộc chưa được mô tả.

Walkthrough là kỹ thuật tìm hiểu thiết kế và luồng xử lý. Nó không thay thế kiểm tra mẫu hoạt động trong kỳ để kết luận hiệu lực vận hành.

### Bước 7. Xác định điểm yếu thiết kế và mức độ ảnh hưởng

Ghi rõ thiếu sót, phần kịch bản chưa được xử lý, mức rủi ro có thể duy trì và hậu quả nếu thiếu sót xảy ra. Ưu tiên các gap có thể làm mất tác dụng của kiểm soát trọng yếu hoặc tạo đường đi vòng.

### Bước 8. Kết luận và đề xuất

Đưa ra kết luận theo thang đánh giá đã được tổ chức phê duyệt. Nêu điều kiện cần sửa, hành động thiết kế lại, người chịu trách nhiệm và thời hạn. Nếu thiết kế phù hợp nhưng chưa triển khai, ghi rõ kết quả đánh giá thiết kế và trạng thái triển khai riêng.

```mermaid
flowchart TD
    A[Chọn risk scenario và control objective] --> B[Thu thập tài liệu thiết kế]
    B --> C[Lập bản đồ risk-control]
    C --> D[Kiểm tra phạm vi và ngoại lệ]
    D --> E[Đánh giá tiêu chí thiết kế]
    E --> F[Walkthrough quy trình]
    F --> G[Xác định design gap]
    G --> H[Kết luận và đề xuất]
    H --> I[Thiết kế lại hoặc chuyển sang xác minh triển khai]
```

## 10. Thang kết luận đánh giá thiết kế

Tổ chức cần chuẩn hóa thang kết luận để các nhóm sử dụng nhất quán. Ví dụ:

| Kết luận | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Adequate – Phù hợp | Thiết kế xử lý được mục tiêu và phạm vi rủi ro đã xác định; các điểm quan trọng được quy định rõ | Chuyển sang đánh giá triển khai và vận hành; ghi nhận điều kiện hoặc phụ thuộc cần theo dõi |
| Partially adequate – Phù hợp một phần | Thiết kế có tác dụng nhưng còn thiếu phạm vi, điều kiện, trách nhiệm hoặc bằng chứng ở một số phần | Thiết kế bổ sung, giới hạn phạm vi hoặc áp dụng biện pháp bù trừ |
| Inadequate – Không phù hợp | Thiết kế không xử lý nguyên nhân/hậu quả trọng yếu hoặc có lỗ hổng làm kiểm soát dễ bị bỏ qua | Thiết kế lại trước khi dựa vào control để giảm mức rủi ro |
| Not assessable – Chưa đủ cơ sở đánh giá | Thiếu tài liệu, phạm vi hoặc thông tin cần thiết để kết luận | Yêu cầu bổ sung thông tin; ghi người cung cấp và thời hạn |
| Not applicable – Không áp dụng | Có căn cứ cho thấy control không liên quan đến kịch bản hoặc phạm vi | Ghi lý do và người xác nhận; không dùng để che giấu khoảng trống |

Thang trên là ví dụ. Một số tổ chức có thể dùng mức khác hoặc kết luận theo từng tiêu chí. Điều quan trọng là định nghĩa rõ ý nghĩa, điều kiện và quyền phê duyệt của từng mức. Không nên cộng các điểm thứ bậc rồi diễn giải như xác suất hoặc mức giảm rủi ro định lượng nếu phương pháp không hỗ trợ.

### 10.1. Ghi nhận độ tin cậy

Kết luận thiết kế và độ tin cậy của kết luận nên được ghi riêng. Ví dụ, thiết kế có thể được đánh giá là “Phù hợp một phần” với độ tin cậy cao vì tài liệu và walkthrough đầy đủ; hoặc “Chưa đủ cơ sở” với độ tin cậy thấp vì thiếu sơ đồ luồng dữ liệu và chưa xác định phạm vi tài khoản.

Độ tin cậy có thể dựa trên tính đầy đủ, tính cập nhật, nguồn gốc và khả năng kiểm chứng của thông tin. Không nên hạ kết luận rủi ro chỉ vì thiếu bằng chứng; thiếu bằng chứng là lý do cần xác minh thêm và có thể áp dụng cách tiếp cận thận trọng.

## 11. Ví dụ thực tế: thiết kế kiểm soát truy cập đặc quyền

### 11.1. Risk scenario và control objective

Một tổ chức thuê nhà cung cấp hỗ trợ hệ thống xử lý đơn hàng. Tài khoản hỗ trợ từ xa có quyền quản trị trên môi trường production. Nếu thông tin xác thực bị lộ hoặc tài khoản bị sử dụng sai mục đích, người không có thẩm quyền có thể truy cập máy chủ, thay đổi cấu hình hoặc làm gián đoạn dịch vụ.

**Control objective:** chỉ danh tính được xác minh và phê duyệt mới được truy cập đặc quyền; quyền chỉ tồn tại trong thời gian cần thiết; mọi phiên được ghi nhận và có thể điều tra.

### 11.2. Thiết kế kiểm soát được đề xuất

| Control ID | Mô tả thiết kế | Chức năng |
|---|---|---|
| CD-01 | Mỗi tài khoản nhà cung cấp gắn với một danh tính cá nhân; cấm dùng tài khoản dùng chung cho truy cập đặc quyền | Phòng ngừa và truy vết |
| CD-02 | Mọi phiên cần ticket, người nội bộ phê duyệt, mục đích và thời hạn cụ thể | Phòng ngừa |
| CD-03 | Cấp quyền đúng thời gian qua hệ thống quản lý truy cập đặc quyền; tự thu hồi khi hết phiên | Phòng ngừa |
| CD-04 | Bắt buộc MFA và giới hạn nguồn kết nối theo thiết bị hoặc mạng được phê duyệt | Phòng ngừa |
| CD-05 | Ghi log hoặc ghi hình phiên; cảnh báo đăng nhập ngoài lịch, thao tác nhạy cảm và lỗi gửi log | Phát hiện |
| CD-06 | Có quy trình khóa tài khoản, thu hồi phiên và điều tra khi phát hiện bất thường | Khắc phục |

### 11.3. Kết quả đánh giá thiết kế minh họa

| Tiêu chí | Nhận định | Kết luận |
|---|---|---|
| Tính liên quan | Các control xử lý đường dẫn từ thông tin xác thực bị lộ đến truy cập production | Phù hợp |
| Phạm vi | Thiết kế có đề cập nhà cung cấp nhưng chưa nêu tài khoản khẩn cấp và tài khoản dịch vụ | Phù hợp một phần |
| Trách nhiệm | Có phê duyệt của người nội bộ nhưng chưa xác định người thay thế khi người phê duyệt vắng mặt | Phù hợp một phần |
| Tính kịp thời | Quyền tự thu hồi khi hết phiên, nhưng chưa quy định thời gian thu hồi khi có cảnh báo khẩn cấp | Phù hợp một phần |
| Bằng chứng | Có ticket, log phiên và cảnh báo, nhưng chưa quy định thời gian lưu và người rà soát | Phù hợp một phần |
| Khả năng chịu lỗi | Chưa có quy tắc khi hệ thống quản lý truy cập đặc quyền hoặc log bị gián đoạn | Không phù hợp ở điểm này |

**Kết luận tổng thể minh họa: Phù hợp một phần.** Thiết kế đã xử lý các đường dẫn chính nhưng còn khoảng trống về tài khoản đặc biệt, người phê duyệt thay thế, xử lý lỗi hệ thống và quản lý bằng chứng. Trước khi dựa vào kiểm soát để giảm mức rủi ro, cần bổ sung các điều kiện này.

### 11.4. Hành động cải thiện thiết kế

1. Đưa tài khoản khẩn cấp và tài khoản dịch vụ vào phạm vi, quy định cách cấp và giám sát riêng.
2. Xác định người phê duyệt thay thế và quy trình khẩn cấp có giới hạn thời gian.
3. Quy định hành động khi hệ thống quản lý truy cập đặc quyền lỗi: tạm dừng truy cập từ xa hoặc dùng quy trình bù trừ được phê duyệt.
4. Xác định thời gian lưu log, người rà soát, tiêu chí cảnh báo và xử lý khi nguồn log bị mất.
5. Quy định thời gian thu hồi quyền khi phát hiện bất thường và bằng chứng xác nhận đã thu hồi.

Sau khi thiết kế được cập nhật, cần đánh giá lại các tiêu chí còn thiếu. Khi thiết kế đạt yêu cầu, nhóm triển khai mới cấu hình và tiếp tục kiểm tra hoạt động thực tế.

## 12. Các phương pháp thu thập bằng chứng thiết kế

Đánh giá thiết kế có thể sử dụng nhiều phương pháp bổ trợ:

- **Document review:** đọc chính sách, quy trình, tiêu chuẩn cấu hình, sơ đồ, ma trận quyền và tài liệu kiến trúc.
- **Interview:** trao đổi với người thiết kế, control owner, risk owner và người vận hành dự kiến để làm rõ vai trò và tình huống.
- **Walkthrough:** lần theo một giao dịch hoặc tình huống giả định từ lúc khởi tạo đến khi hoàn tất, phê duyệt, giám sát và lưu bằng chứng.
- **Design inspection:** kiểm tra cấu hình mẫu, quy tắc, ngưỡng, biểu mẫu, luồng phê duyệt và cơ chế xử lý lỗi được thiết kế.
- **Scenario analysis:** thử đặt các tình huống như tài khoản khẩn cấp, người phê duyệt vắng mặt, log bị gián đoạn hoặc nhà cung cấp thay đổi để tìm điểm thiếu.
- **Mapping:** đối chiếu control objective với risk scenario, yêu cầu nội bộ và nghĩa vụ áp dụng để tìm phần chưa được đáp ứng.

Kết quả phỏng vấn cần được xác nhận khi dùng làm căn cứ quan trọng. Tài liệu đã ban hành cần được kiểm tra phiên bản và phạm vi hiệu lực. Một bản thiết kế trên slide không đủ chứng minh cấu hình triển khai thực tế.

## 13. Xác định và quản lý design gap

Design gap là phần thiếu trong thiết kế khiến kiểm soát không đạt mục tiêu hoặc không bao phủ đầy đủ rủi ro. Gap có thể thuộc một trong các nhóm:

| Nhóm gap | Ví dụ | Hướng xử lý |
|---|---|---|
| Mục tiêu sai hoặc chưa rõ | Control không xử lý hậu quả chính của kịch bản | Viết lại control objective và liên kết risk-control |
| Thiếu phạm vi | Bỏ qua tài khoản dịch vụ hoặc môi trường cloud | Mở rộng phạm vi, lập danh mục và quy định ngoại lệ |
| Thiếu bước kiểm soát | Có phê duyệt nhưng không có thu hồi quyền | Bổ sung bước và điểm kiểm tra |
| Tần suất không phù hợp | Rà soát quyền hằng năm dù quyền thay đổi liên tục | Điều chỉnh chu kỳ hoặc kích hoạt theo sự kiện |
| Trách nhiệm không rõ | Không có người xử lý cảnh báo ngoài giờ | Chỉ định owner, người thay thế và cơ chế chuyển cấp |
| Bằng chứng không đủ | Không lưu log hoặc không có dấu vết phê duyệt | Thiết kế nguồn bằng chứng và quy tắc lưu trữ |
| Không xử lý ngoại lệ | Tài khoản khẩn cấp có thể bỏ qua kiểm soát | Thiết kế quy trình ngoại lệ, giám sát và hậu kiểm |
| Không chịu được lỗi | Khi công cụ lỗi, hoạt động tiếp tục không kiểm soát | Xác định fail-safe, biện pháp bù trừ và điều kiện dừng |

Mỗi gap cần có mã, mô tả, risk liên quan, mức độ, người chịu trách nhiệm, hành động, thời hạn và tiêu chí đóng. Gap trọng yếu có thể cần biện pháp tạm thời và chuyển cấp trước khi thiết kế lại hoàn tất.

## 14. Mẫu hồ sơ đánh giá control design

Mẫu YAML sau minh họa cách ghi nhận đánh giá. Các giá trị chỉ để hướng dẫn cấu trúc, không phải kết quả đã được phê duyệt.

```yaml
design_assessment_id: CDA-EXAMPLE-01
risk_id: RSK-THIRD-PARTY-ACCESS-01
control_id: CTL-PAM-01
title: Đánh giá thiết kế kiểm soát truy cập đặc quyền của nhà cung cấp
scope:
  - Tài khoản hỗ trợ từ xa
  - Máy chủ production xử lý đơn hàng
risk_scenario: >-
  Nếu thông tin xác thực nhà cung cấp bị lộ, người không có thẩm quyền
  có thể truy cập production và làm gián đoạn dịch vụ.
control_objective: >-
  Chỉ danh tính được phê duyệt mới có quyền truy cập đặc quyền trong
  thời gian cần thiết; phiên được ghi nhận và có thể điều tra.
design_description:
  - Mỗi nhà cung cấp dùng danh tính cá nhân
  - Phiên cần ticket và phê duyệt
  - Quyền được cấp đúng thời gian và tự thu hồi
  - MFA và giới hạn nguồn kết nối
  - Log phiên, cảnh báo và quy trình thu hồi khẩn cấp
assessment_criteria:
  relevance: Phù hợp
  coverage: Phù hợp một phần
  precision: Phù hợp
  timeliness: Phù hợp một phần
  ownership: Phù hợp một phần
  feasibility: Phù hợp
  evidence: Phù hợp một phần
  resilience: Chưa phù hợp
overall_design_conclusion: Phù hợp một phần
confidence: Trung bình
design_gaps:
  - gap_id: DG-01
    description: Chưa quy định xử lý tài khoản khẩn cấp và tài khoản dịch vụ
    owner: Nhóm quản trị truy cập đặc quyền
    action: Bổ sung phạm vi và quy trình giám sát riêng
  - gap_id: DG-02
    description: Chưa có phương án khi hệ thống quản lý truy cập đặc quyền lỗi
    owner: Chủ sở hữu nền tảng
    action: Thiết kế fail-safe và quy trình bù trừ có giới hạn
evidence_reviewed:
  - Tài liệu quy trình cấp quyền
  - Sơ đồ kết nối hỗ trợ từ xa
  - Ma trận vai trò và trách nhiệm
limitations:
  - Chưa xác minh cấu hình triển khai thực tế
risk_owner: Chủ sở hữu dịch vụ xử lý đơn hàng
control_owner: Nhóm quản trị truy cập đặc quyền
assessor: Bộ phận quản trị rủi ro và an toàn thông tin
assessment_date: 2026-12-03
next_review_trigger:
  - Thay đổi kiến trúc truy cập
  - Thêm loại tài khoản hoặc nhà cung cấp
  - Phát hiện sự cố liên quan
```

Hồ sơ thực tế cần ghi nguồn, phiên bản, ngày hiệu lực và tham chiếu bằng chứng. Nếu chưa kiểm tra cấu hình hoặc hoạt động, phải ghi rõ giới hạn; không dùng kết luận thiết kế để khẳng định control đã vận hành hiệu quả.

## 15. Vai trò và trách nhiệm

- **Risk owner:** xác nhận kịch bản, mục tiêu, mức rủi ro và mức độ phù hợp của thiết kế với rủi ro.
- **Control owner:** cung cấp mô tả, phạm vi, nguồn lực, quy trình và xác nhận khả năng vận hành của kiểm soát.
- **Control designer hoặc kiến trúc sư:** thiết kế cơ chế, quy tắc, luồng dữ liệu, phụ thuộc và phương án xử lý lỗi.
- **Nhóm an toàn thông tin:** đánh giá yêu cầu bảo mật, mối đe dọa, điểm yếu và tính phù hợp kỹ thuật.
- **Bộ phận quản trị rủi ro:** duy trì tiêu chí, phương pháp, kết luận và liên kết với risk register.
- **Chủ sở hữu nghiệp vụ hoặc dữ liệu:** xác nhận tác động, phạm vi, yêu cầu vận hành và mức độ trọng yếu.
- **Pháp chế hoặc tuân thủ:** hỗ trợ xác định nghĩa vụ và yêu cầu bắt buộc liên quan.
- **Người phê duyệt:** chấp thuận thiết kế hoặc chấp nhận phần rủi ro còn lại theo thẩm quyền.
- **Kiểm toán nội bộ:** đánh giá độc lập quy trình và bằng chứng theo phạm vi được giao.

Người thiết kế có thể giải thích cách kiểm soát hoạt động, nhưng đánh giá cần có sự xem xét phù hợp từ risk owner và các bên liên quan. Với kiểm soát trọng yếu, nên có rà soát độc lập để giảm nguy cơ tự xác nhận thiết kế của chính mình.

## 16. Sai lầm thường gặp khi đánh giá control design

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ xem tên hoặc mục đích chung của control | Không biết cơ chế có xử lý kịch bản không | Đối chiếu từng bước nguyên nhân, sự kiện và hậu quả |
| Nhầm thiết kế với triển khai | Đánh giá thấp rủi ro khi control chưa hoạt động | Ghi riêng design, implementation và operating effectiveness |
| Bỏ qua tài khoản hoặc tài sản ngoại lệ | Phạm vi bao phủ bị đánh giá quá cao | Đối chiếu danh mục tài sản, danh tính và môi trường |
| Không xem xét thời điểm thực hiện | Control có thể phản ứng quá chậm | So sánh tần suất và thời gian phản hồi với tốc độ rủi ro |
| Không xác định người xử lý | Cảnh báo hoặc ngoại lệ không được hành động | Ghi owner, người thay thế và quyền chuyển cấp |
| Không thiết kế bằng chứng | Không thể xác minh control có được thực hiện | Quy định log, báo cáo, phê duyệt và nơi lưu |
| Bỏ qua tình huống lỗi | Control có thể bị vô hiệu mà không ai biết | Thiết kế fail-safe, cảnh báo và biện pháp bù trừ |
| Dùng walkthrough để kết luận hiệu lực vận hành | Chưa có bằng chứng về hoạt động trong cả kỳ | Thực hiện kiểm tra triển khai và kiểm tra mẫu vận hành riêng |
| Dùng điểm số cơ học | Che khuất thiếu sót trọng yếu | Nêu kết luận theo tiêu chí và lý do, áp dụng quy tắc chuyển cấp |
| Không cập nhật khi risk scenario thay đổi | Thiết kế không còn phù hợp | Rà soát khi thay đổi tài sản, mối đe dọa, kiến trúc hoặc nghĩa vụ |

## 17. Bài tập thực hành

Một doanh nghiệp lưu dữ liệu khách hàng trên nền tảng đám mây. Control owner đề xuất kiểm soát “rà soát quyền truy cập mỗi quý”. Mô tả hiện tại chỉ ghi rằng quản trị viên xuất danh sách người dùng và gửi cho trưởng bộ phận xác nhận. Tài liệu chưa nêu cách rà soát tài khoản dịch vụ, tài khoản nhà cung cấp, quyền chia sẻ liên kết, thời hạn xử lý quyền không còn phù hợp hoặc cách lưu bằng chứng.

Hãy thực hiện các yêu cầu:

1. Xác định control objective gắn với kịch bản truy cập trái phép dữ liệu khách hàng.
2. Đánh giá thiết kế hiện tại theo các tiêu chí relevance, coverage, timeliness, ownership và evidence.
3. Chỉ ra các khoảng trống thiết kế và giải thích ảnh hưởng của từng khoảng trống.
4. Viết lại mô tả control đủ cụ thể để có thể kiểm chứng.
5. Đề xuất cách xử lý tài khoản dịch vụ, nhà cung cấp và quyền chia sẻ liên kết.
6. Xác định bằng chứng cần tạo và người rà soát.
7. Phân biệt điều gì có thể kết luận ở giai đoạn thiết kế và điều gì phải chờ kiểm tra triển khai, vận hành.

**Gợi ý phân tích:** Mục tiêu là bảo đảm chỉ danh tính và quyền được phê duyệt mới có thể truy cập dữ liệu cần thiết. Thiết kế hiện tại có mục đích phù hợp nhưng phạm vi chưa đầy đủ, chưa có thời hạn thu hồi và chưa quy định bằng chứng xử lý ngoại lệ. Mô tả có thể được bổ sung thành: quản trị viên xuất danh sách quyền của người dùng, tài khoản dịch vụ, nhà cung cấp và liên kết chia sẻ vào đầu mỗi quý; chủ sở hữu dữ liệu xác nhận nhu cầu; quyền không còn hợp lệ được thu hồi trong thời hạn xác định; ngoại lệ có owner và ngày hết hạn; báo cáo, phê duyệt và log thu hồi được lưu. Sau khi thiết kế phù hợp, cần kiểm tra cấu hình và chọn mẫu các kỳ rà soát để xác minh hoạt động thực tế.

## 18. Checklist trước khi kết luận thiết kế

- [ ] Risk scenario, tài sản và mục tiêu kiểm soát được xác định rõ.
- [ ] Control xử lý đúng nguyên nhân, sự kiện hoặc hậu quả liên quan.
- [ ] Mô tả control nêu người thực hiện, hành động, phạm vi và tần suất.
- [ ] Tài khoản, dữ liệu, môi trường và bên thứ ba được xem xét đầy đủ.
- [ ] Ngoại lệ, tài khoản khẩn cấp và tình huống đặc biệt có quy tắc.
- [ ] Thời điểm thực hiện và thời gian phản hồi phù hợp với tốc độ rủi ro.
- [ ] Vai trò, quyền hạn, người thay thế và cơ chế chuyển cấp được xác định.
- [ ] Thiết kế khả thi với nguồn lực, công cụ và kỹ năng hiện có.
- [ ] Bằng chứng, nơi lưu và người rà soát được quy định.
- [ ] Tình huống lỗi, phụ thuộc và điều kiện thất bại được xem xét.
- [ ] Kết luận thiết kế được tách biệt với trạng thái triển khai và hiệu lực vận hành.
- [ ] Design gap có owner, hành động, thời hạn và tiêu chí đóng.
- [ ] Mức độ tin cậy và giới hạn đánh giá được ghi lại.
- [ ] Có điều kiện rà soát lại khi risk scenario hoặc môi trường thay đổi.

## 19. Kết luận

Đánh giá control design xác định liệu một kiểm soát, nếu được triển khai và vận hành đúng như mô tả, có phù hợp để xử lý kịch bản rủi ro hay không. Việc đánh giá cần xem xét mục tiêu, tính liên quan, phạm vi bao phủ, độ chính xác, thời điểm, trách nhiệm, tính khả thi, bằng chứng và khả năng xử lý lỗi. Kết luận phải phân biệt rõ thiết kế với triển khai và hiệu lực vận hành; các khoảng trống cần được ghi thành hành động có người chịu trách nhiệm và thời hạn. Khi thiết kế được đánh giá trên cơ sở kịch bản và bằng chứng, tổ chức có thể quyết định kiểm soát nào đủ phù hợp, kiểm soát nào cần cải thiện và khi nào có cơ sở đánh giá lại rủi ro còn lại.
