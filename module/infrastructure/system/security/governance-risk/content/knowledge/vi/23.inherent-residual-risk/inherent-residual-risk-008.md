# Không đánh đồng control với risk

Control (kiểm soát) và risk (rủi ro) có quan hệ chặt chẽ trong quản trị an toàn thông tin, nhưng chúng mô tả hai khái niệm khác nhau. **Risk là ảnh hưởng của sự không chắc chắn đối với mục tiêu; control là biện pháp được thiết kế và thực hiện để duy trì hoặc thay đổi rủi ro.** Một tổ chức có thể có nhiều control nhưng vẫn chịu rủi ro cao nếu các biện pháp không phù hợp, không bao phủ đúng kịch bản hoặc không vận hành hiệu quả. Ngược lại, một rủi ro có thể được đánh giá thấp trong một bối cảnh cụ thể dù số lượng control ít, nếu kịch bản có khả năng xảy ra thấp và hậu quả hạn chế theo tiêu chí đã phê duyệt.

Trong chương trình SECURITY_GOVERNANCE_RISK, việc phân biệt hai khái niệm giúp tổ chức mô tả đúng kịch bản, xác định risk owner và control owner, đánh giá inherent risk, xem xét hiệu lực kiểm soát, ước lượng residual risk và đưa ra quyết định phù hợp với risk appetite. Nếu coi control là risk, tổ chức dễ đánh giá rủi ro bằng số lượng biện pháp hoặc điểm kiểm soát, bỏ qua mục tiêu bị đe dọa và hậu quả có thể xảy ra.

## 1. Risk và control trả lời hai câu hỏi khác nhau

**Risk** trả lời: điều gì không chắc chắn có thể xảy ra và ảnh hưởng thế nào đến mục tiêu? Một hồ sơ rủi ro cần nêu mục tiêu, nguyên nhân hoặc nguồn rủi ro, sự kiện có thể xảy ra và hậu quả. Ví dụ: “Do tài khoản quản trị dùng mật khẩu yếu, đối tượng bên ngoài có thể chiếm quyền truy cập vào hệ thống CRM, dẫn đến lộ dữ liệu khách hàng và gián đoạn hoạt động hỗ trợ”.

**Control** trả lời: tổ chức đang làm gì để ngăn sự kiện, phát hiện sự kiện, hạn chế hậu quả hoặc duy trì rủi ro trong giới hạn? Với kịch bản trên, control có thể gồm xác thực đa yếu tố, quản lý tài khoản đặc quyền, giới hạn truy cập từ xa, ghi nhật ký, cảnh báo đăng nhập bất thường và quy trình ứng phó.

| Khía cạnh | Risk (rủi ro) | Control (kiểm soát) |
|---|---|---|
| Bản chất | Ảnh hưởng của sự không chắc chắn đối với mục tiêu | Biện pháp hoặc cơ chế tác động đến rủi ro |
| Câu hỏi | Điều gì có thể xảy ra và hậu quả là gì? | Làm gì để ngăn ngừa, phát hiện hoặc hạn chế hậu quả? |
| Thành phần | Mục tiêu, nguyên nhân, sự kiện, hậu quả, khả năng xảy ra và tác động | Mục tiêu kiểm soát, hoạt động, người thực hiện, phạm vi, tần suất và bằng chứng |
| Người chịu trách nhiệm | Risk owner chịu trách nhiệm quản lý rủi ro | Control owner chịu trách nhiệm về thiết kế và vận hành control |
| Cách đánh giá | Khả năng xảy ra, tác động và tiêu chí rủi ro | Mức phù hợp của thiết kế, triển khai và hiệu lực vận hành |
| Kết quả | Mức rủi ro vốn có, hiện tại hoặc còn lại theo phương pháp | Kết luận về thiết kế và hiệu lực của biện pháp |
| Ví dụ | Dữ liệu khách hàng có thể bị truy cập trái phép | Phân quyền tối thiểu, MFA, giám sát truy cập và rà soát quyền |

Control không phải là một loại risk. Control có thể ảnh hưởng đến likelihood hoặc impact của risk, nhưng bản thân sự tồn tại của control không mô tả mức rủi ro.

## 2. Vì sao không được đồng nhất control với risk?

Đồng nhất hai khái niệm thường dẫn đến các sai lầm trong sổ đăng ký rủi ro, báo cáo quản trị và quyết định đầu tư.

### 2.1. Có control không có nghĩa là risk đã thấp

Một tổ chức có thể ghi nhận rằng hệ thống đã có MFA, mã hóa, tường lửa và giám sát. Tuy nhiên, nếu tài khoản dịch vụ không dùng MFA, khóa mã hóa bị lưu cùng dữ liệu, quy tắc tường lửa quá rộng hoặc cảnh báo không được xử lý, kịch bản rủi ro vẫn có thể xảy ra với hậu quả nghiêm trọng.

Danh sách control chỉ cho biết tổ chức đã xác định hoặc triển khai một số biện pháp. Để kết luận risk giảm, cần xác minh biện pháp có liên quan trực tiếp đến kịch bản, bao phủ đúng phạm vi, được cấu hình phù hợp và vận hành hiệu quả.

### 2.2. Không có control được ghi nhận không tự động chứng minh risk cao

Một rủi ro có thể có khả năng xảy ra thấp hoặc tác động hạn chế theo bối cảnh, dù hồ sơ chưa ghi nhận một control cụ thể. Tuy nhiên, thiếu control có thể làm tăng bất định và khiến tổ chức không có cơ sở để chứng minh rủi ro được quản lý. Cần đánh giá kịch bản và bằng chứng thực tế thay vì mặc định “không có control = risk cao nhất”.

### 2.3. Control thất bại là một sự kiện hoặc nguyên nhân, không phải toàn bộ risk

“MFA không hoạt động” mô tả tình trạng của một control. Để ghi nhận risk, cần xác định mục tiêu nào bị ảnh hưởng, sự kiện nào có thể xảy ra và hậu quả nào có thể phát sinh. Ví dụ: “Do MFA không được áp dụng cho tài khoản quản trị từ xa, kẻ tấn công có thể chiếm tài khoản và truy cập dữ liệu khách hàng, dẫn đến tiết lộ thông tin và gián đoạn dịch vụ”.

### 2.4. Số lượng control không phản ánh mức giảm risk

Mười control yếu hoặc trùng lặp không nhất thiết tốt hơn hai control có thiết kế phù hợp và được vận hành đáng tin cậy. Nhiều control cùng dựa trên một nguồn định danh, một người phê duyệt hoặc một nền tảng giám sát có thể cùng thất bại khi điểm phụ thuộc chung bị xâm phạm.

### 2.5. Control có thể tạo ra risk mới

Biện pháp kiểm soát cũng có thể phát sinh tác dụng phụ. Ví dụ, quy trình phê duyệt nhiều cấp có thể làm chậm xử lý sự cố; một hệ thống DLP cấu hình sai có thể chặn hoạt động hợp lệ; tập trung toàn bộ khóa mã hóa vào một dịch vụ có thể tạo điểm lỗi hoặc mục tiêu tấn công có giá trị cao. Do đó, tổ chức cần đánh giá cả rủi ro do việc triển khai và vận hành control tạo ra.

## 3. Phân biệt risk, control gap, control failure và control weakness

Các thuật ngữ này thường xuất hiện cùng nhau trong đánh giá, nhưng không thể thay thế cho nhau.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk | Kịch bản không chắc chắn có thể ảnh hưởng đến mục tiêu | Tài khoản bị chiếm có thể dẫn đến lộ dữ liệu khách hàng |
| Control gap | Khoảng trống giữa yêu cầu kiểm soát và những gì đang được triển khai | Tiêu chuẩn yêu cầu MFA cho mọi tài khoản quản trị nhưng một nhóm tài khoản chưa được áp dụng |
| Control weakness | Điểm yếu trong thiết kế, phạm vi, cấu hình hoặc cách vận hành của control | MFA chỉ áp dụng cho đăng nhập tương tác, bỏ qua API token có quyền cao |
| Control failure | Control không thực hiện được chức năng dự kiến trong một trường hợp hoặc khoảng thời gian | Cảnh báo truy cập bất thường được tạo nhưng không có người xử lý |
| Control deficiency | Thiếu sót hoặc khiếm khuyết của control được xác định theo tiêu chí đánh giá | Quy trình rà soát quyền không có bằng chứng phê duyệt của owner |
| Control exception | Trường hợp được cho phép không đáp ứng một yêu cầu trong phạm vi và thời hạn nhất định | Hệ thống cũ được phê duyệt ngoại lệ MFA trong thời gian nâng cấp, kèm biện pháp bù trừ |

Một control gap hoặc control failure có thể làm likelihood tăng, impact tăng hoặc cả hai, tùy cơ chế. Tuy nhiên, cần mô tả hậu quả đối với mục tiêu để xác định risk. Không nên ghi “thiếu MFA” làm tên risk nếu chưa nói rõ sự kiện và hậu quả.

## 4. Control tác động đến risk như thế nào?

Control được lựa chọn để thay đổi một hoặc nhiều thành phần của kịch bản rủi ro. Có thể tác động đến:

- **Likelihood:** giảm khả năng sự kiện xảy ra hoặc giảm cơ hội để nguyên nhân dẫn đến sự kiện.
- **Impact:** hạn chế phạm vi, mức độ hoặc thời gian của hậu quả nếu sự kiện xảy ra.
- **Khả năng phát hiện và phản ứng:** giúp tổ chức nhận biết, khoanh vùng và xử lý sớm; qua đó có thể hạn chế hậu quả lan rộng.
- **Khả năng phục hồi:** giúp khôi phục hoạt động hoặc dữ liệu và giảm thời gian chịu ảnh hưởng.

| Loại control | Mục đích chính | Ví dụ | Thành phần risk thường bị tác động |
|---|---|---|---|
| Preventive – Phòng ngừa | Ngăn sự kiện hoặc giảm cơ hội xảy ra | MFA, hardening, phân quyền tối thiểu, đào tạo nhận thức | Thường giảm likelihood |
| Detective – Phát hiện | Nhận biết sự kiện hoặc sai lệch | SIEM alert, giám sát truy cập, rà soát nhật ký | Có thể giảm impact nếu phát hiện đủ sớm; cũng tăng khả năng quan sát |
| Corrective – Khắc phục | Sửa nguyên nhân hoặc trạng thái không phù hợp | Vá lỗ hổng, thu hồi quyền thừa, sửa cấu hình | Giảm likelihood tái diễn hoặc giảm phơi nhiễm |
| Responsive – Ứng phó | Khoanh vùng và hạn chế hậu quả sau sự kiện | Cô lập máy, khóa tài khoản, thu hồi token | Thường giảm impact và thời gian phơi lộ |
| Recovery – Phục hồi | Khôi phục hoạt động hoặc dữ liệu | Backup, restore test, kế hoạch DR | Giảm tác động về sẵn sàng và thời gian gián đoạn |
| Directive – Định hướng | Hướng dẫn hành vi và trách nhiệm | Chính sách, tiêu chuẩn, quy trình, đào tạo | Có thể ảnh hưởng likelihood thông qua hành vi và quyết định |
| Compensating – Bù trừ | Thay thế hoặc bổ sung khi control chính chưa thể triển khai | Bastion host có MFA thay cho MFA trực tiếp trên hệ thống cũ | Giảm likelihood hoặc impact tùy thiết kế |

Phân loại trên mô tả mục đích chính; một control có thể thực hiện nhiều chức năng. Ví dụ, giám sát có thể phát hiện truy cập bất thường và kích hoạt khóa tài khoản tự động, vừa phát hiện vừa hạn chế hậu quả.

### 4.1. Một control có thể tác động đến nhiều risk

MFA có thể giảm khả năng chiếm tài khoản ở nhiều hệ thống. Tuy nhiên, control dùng chung cũng tạo phụ thuộc: nếu dịch vụ định danh trung tâm bị xâm phạm hoặc ngừng hoạt động, nhiều hệ thống có thể cùng bị ảnh hưởng. Vì vậy, không nên chỉ liên kết control với một risk; cần mô hình hóa quan hệ nhiều-nhiều và nhận diện rủi ro tập trung.

### 4.2. Một risk có thể cần nhiều control

Để quản lý rủi ro lộ dữ liệu, tổ chức có thể cần kết hợp phân loại dữ liệu, giảm thiểu dữ liệu, phân quyền, mã hóa, DLP, giám sát, ứng phó và quản lý nhà cung cấp. Mỗi control xử lý một phần của kịch bản. Không nên cho rằng một control duy nhất giải quyết toàn bộ risk nếu còn đường tấn công hoặc hậu quả khác chưa được kiểm soát.

## 5. Không dùng điểm control thay cho mức risk

Một số tổ chức chấm điểm control theo trạng thái như “đã có”, “một phần”, “chưa có” hoặc “hiệu quả cao/thấp”. Những điểm này hữu ích để quản lý chương trình kiểm soát, nhưng không tự động là điểm risk.

Ví dụ, một đơn vị có 90% control được đánh dấu “đã triển khai”. Con số đó không cho biết:

- 10% control còn thiếu có liên quan đến rủi ro trọng yếu hay không.
- 90% control đã triển khai có bao phủ đúng tài sản và kịch bản không.
- Các control có được vận hành đúng tần suất và có bằng chứng không.
- Một số control có cùng phụ thuộc và có thể thất bại đồng thời không.
- Rủi ro còn lại có nằm trong appetite và tolerance không.

Do đó, cần duy trì hai góc nhìn riêng:

| Góc nhìn | Câu hỏi quản trị | Dữ liệu cần có |
|---|---|---|
| Risk view | Tổ chức đang chịu những kịch bản rủi ro nào và mức độ ra sao? | Risk scenario, likelihood, impact, risk owner, inherent/current/residual rating, treatment status |
| Control view | Các biện pháp nào đang được dùng và có hiệu lực đến đâu? | Control objective, control owner, design, implementation, operating evidence, test result, deficiency |

Hai góc nhìn phải liên kết với nhau nhưng không gộp thành một chỉ số duy nhất nếu phương pháp không có căn cứ rõ ràng. Dashboard có thể trình bày cả mức risk và trạng thái control để lãnh đạo hiểu nguyên nhân, khoảng trống và hành động cần thiết.

## 6. Đánh giá control khác với đánh giá risk

Đánh giá control xem xét liệu biện pháp có được thiết kế đúng, triển khai đầy đủ và vận hành hiệu quả. Đánh giá risk xem xét khả năng xảy ra và tác động của kịch bản đối với mục tiêu. Hai hoạt động dùng một phần bằng chứng chung nhưng có câu hỏi và kết luận khác nhau.

### 6.1. Ba chiều đánh giá control

| Chiều đánh giá | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Design effectiveness – Hiệu lực thiết kế | Nếu được thực hiện đúng, control có xử lý nguyên nhân hoặc giảm hậu quả của kịch bản không? | Mục tiêu kiểm soát, yêu cầu, thiết kế, sơ đồ luồng, phân tích phạm vi |
| Implementation – Mức độ triển khai | Control đã được cấu hình hoặc đưa vào sử dụng ở đúng tài sản và phạm vi chưa? | Cấu hình, danh sách hệ thống, biên bản nghiệm thu, mẫu tài khoản |
| Operating effectiveness – Hiệu lực vận hành | Control có được thực hiện nhất quán, đúng người, đúng tần suất và có kết quả phù hợp không? | Nhật ký, mẫu rà soát, ticket, kết quả kiểm thử, bằng chứng xử lý ngoại lệ |

Một chính sách được ký duyệt có thể chứng minh yêu cầu đã được phê duyệt, nhưng không chứng minh người dùng tuân thủ. Một công cụ DLP được cài đặt có thể chứng minh triển khai, nhưng chưa chứng minh quy tắc bao phủ đúng dữ liệu hoặc cảnh báo được xử lý. Kết luận control cần dựa trên bằng chứng phù hợp với từng chiều.

### 6.2. Đánh giá risk sau khi hiểu control

Sau khi xác định control nào có liên quan và mức hiệu lực của chúng, risk owner hoặc người đánh giá mới xem xét chúng ảnh hưởng ra sao đến likelihood và impact. Việc giảm risk cần có lập luận nhân quả:

1. Kịch bản có nguyên nhân hoặc đường dẫn nào?
2. Control nào tác động vào nguyên nhân, sự kiện hoặc hậu quả đó?
3. Control bao phủ những tài sản, tài khoản, dữ liệu và môi trường nào?
4. Bằng chứng nào cho thấy control đã triển khai và vận hành?
5. Phần kịch bản nào vẫn còn khả năng xảy ra?
6. Hậu quả nào vẫn có thể xuất hiện nếu sự kiện xảy ra?
7. Mức likelihood và impact sau khi xem xét control là gì?

Nếu không trả lời được các câu hỏi này, không nên tự động hạ risk rating chỉ vì control đã được ghi nhận trong danh mục.

## 7. Inherent risk, current risk và residual risk trong quan hệ với control

Các trạng thái risk cần được định nghĩa theo phương pháp của tổ chức. Một cách dùng phổ biến là:

- **Inherent risk:** mức rủi ro trước khi tính đến tác dụng của control.
- **Current risk:** mức rủi ro hiện tại khi xét các control đang thực sự vận hành tại thời điểm đánh giá.
- **Residual risk:** mức rủi ro còn lại sau khi đã xem xét các biện pháp xử lý hoặc control được triển khai theo phạm vi đánh giá.
- **Target residual risk:** mức rủi ro còn lại mà tổ chức dự kiến đạt được sau kế hoạch xử lý.

Một số phương pháp dùng “residual risk” để chỉ rủi ro sau các control hiện có, không tách riêng current risk. Vì vậy, tài liệu phương pháp cần quy định rõ cách dùng. Dù dùng thuật ngữ nào, control vẫn là biện pháp tác động đến risk; nó không phải bản thân risk.

```mermaid
flowchart TD
    A[Risk scenario: nguyên nhân, sự kiện, hậu quả] --> B[Đánh giá inherent risk]
    B --> C[Nhận diện controls liên quan]
    C --> D[Đánh giá thiết kế, triển khai và vận hành]
    D --> E[Phân tích tác động lên likelihood và impact]
    E --> F[Đánh giá current / residual risk]
    F --> G{So với appetite và tolerance?}
    G -->|Trong giới hạn| H[Theo dõi và rà soát]
    G -->|Vượt giới hạn| I[Bổ sung treatment hoặc chuyển cấp]
    I --> C
```

### 7.1. Ví dụ về một control được đánh giá tốt nhưng residual risk vẫn cao

Một hệ thống lưu trữ hồ sơ khách hàng có MFA và mã hóa. Các control này được triển khai và có bằng chứng vận hành tốt. Tuy nhiên, hệ thống còn một API tích hợp dùng khóa dài hạn, quyền truy cập quá rộng và không có giám sát tải dữ liệu. Kịch bản trích xuất dữ liệu qua API vẫn có likelihood đáng kể và impact cao. Kết luận đúng là một số control hoạt động tốt nhưng residual risk của kịch bản vẫn cao do còn đường truy cập khác.

### 7.2. Ví dụ về control yếu nhưng risk rating không tự động bằng mức cao nhất

Một tài sản thử nghiệm không chứa dữ liệu thật, không kết nối môi trường sản xuất và có thể được tái tạo nhanh. Một yêu cầu kiểm soát chưa được triển khai có thể là control gap, nhưng impact của một số kịch bản vẫn hạn chế theo bối cảnh. Tổ chức vẫn cần xử lý gap theo chính sách, nhưng không nên thay thế đánh giá risk bằng một quy tắc máy móc “thiếu control = rất cao”. Nếu tài sản sau đó được kết nối với dữ liệu thật, risk phải được đánh giá lại.

## 8. Ví dụ xuyên suốt: rủi ro lộ dữ liệu khách hàng

Một doanh nghiệp lưu dữ liệu khách hàng trong dịch vụ CRM trên nền tảng đám mây. Nhân viên, ứng dụng tích hợp và nhà cung cấp có các mức quyền truy cập khác nhau.

### 8.1. Mô tả risk scenario

“Do quyền truy cập API của một ứng dụng tích hợp quá rộng và khóa API không được xoay vòng kịp thời, đối tượng chiếm được khóa có thể trích xuất hồ sơ khách hàng, dẫn đến lộ thông tin cá nhân, nguy cơ lừa đảo, chi phí ứng phó và ảnh hưởng niềm tin khách hàng.”

Đây là risk vì nó mô tả nguyên nhân, sự kiện và hậu quả đối với mục tiêu bảo vệ dữ liệu và duy trì niềm tin.

### 8.2. Nhận diện control

| Control | Mục tiêu kiểm soát | Owner điển hình | Bằng chứng |
|---|---|---|---|
| Cấp quyền API theo phạm vi tối thiểu | Giới hạn dữ liệu và thao tác mà ứng dụng tích hợp có thể truy cập | Control owner IAM / nền tảng | Cấu hình scope, phê duyệt quyền, kết quả rà soát |
| Lưu khóa API trong secret manager | Ngăn khóa bị lưu trong mã nguồn hoặc tệp cấu hình không an toàn | Control owner nền tảng | Cấu hình vault, nhật ký truy cập bí mật |
| Xoay vòng khóa định kỳ và khi nghi lộ | Giảm thời gian sử dụng khóa bị lộ | Control owner tích hợp | Lịch xoay vòng, ticket và nhật ký thu hồi |
| Giám sát lượng dữ liệu xuất | Phát hiện hành vi trích xuất bất thường | Control owner SOC / vận hành | Cảnh báo, quy tắc phát hiện và hồ sơ điều tra |
| Quy trình ứng phó lộ dữ liệu | Khoanh vùng, thu hồi khóa và hạn chế hậu quả | Incident response owner | Biên bản diễn tập, ticket sự cố và thời gian phản ứng |

### 8.3. Đánh giá control

Đội đánh giá kiểm tra scope API có giới hạn đúng dữ liệu không, khóa có thực sự nằm trong secret manager không, chu kỳ xoay vòng có được thực hiện không và cảnh báo có được xử lý trong thời hạn không. Nếu chỉ có tài liệu mô tả quy trình mà không có nhật ký thực hiện, chưa đủ căn cứ kết luận hiệu lực vận hành.

### 8.4. Đánh giá risk

Risk owner xem xét các control có thể giảm likelihood trích xuất trái phép, đồng thời đánh giá impact nếu dữ liệu vẫn bị lấy. Nếu API có quyền rộng và giám sát chưa đầy đủ, likelihood có thể vẫn ở mức cao. Nếu dữ liệu chứa thông tin nhạy cảm hoặc phạm vi khách hàng lớn, impact có thể cao. Residual risk vì thế có thể vượt appetite dù nhiều control khác đang hoạt động tốt.

### 8.5. Quyết định xử lý

Tổ chức có thể giảm quyền API, tách khóa theo từng ứng dụng, bổ sung giới hạn tốc độ, phát hiện mẫu truy vấn bất thường, xoay vòng khóa và kiểm tra lại. Risk owner theo dõi mức risk sau khi các biện pháp thực sự vận hành; control owner cung cấp bằng chứng về control; GRC duy trì liên kết và báo cáo.

## 9. Tránh đếm trùng và chấm điểm sai

Khi nhiều control cùng xử lý một risk, cần tránh cộng điểm hiệu quả của từng control như thể chúng độc lập. Ví dụ, MFA, conditional access và kiểm tra thiết bị có thể cùng dựa trên một hệ thống định danh. Nếu hệ thống định danh bị xâm phạm, cả ba có thể mất hiệu lực đồng thời.

Một số nguyên tắc cần tuân thủ:

- Không cộng số lượng control để suy ra mức giảm risk.
- Không trừ điểm control khỏi risk score nếu phương pháp chưa quy định quan hệ và căn cứ.
- Không giả định các control độc lập khi chúng có chung nền tảng, dữ liệu, nhân sự hoặc quy trình.
- Không tính một control vào nhiều kịch bản nếu phạm vi thực tế không bao phủ tất cả.
- Không hạ likelihood chỉ vì có control phát hiện; cần xem control có ngăn sự kiện hay chỉ phát hiện sau khi xảy ra.
- Không hạ impact chỉ vì có backup nếu kịch bản là tiết lộ dữ liệu; backup chủ yếu hỗ trợ khôi phục tính sẵn sàng và có thể tạo thêm bản sao cần bảo vệ.
- Không coi chứng nhận hoặc báo cáo của nhà cung cấp là bằng chứng tự động cho mọi cấu hình và trách nhiệm thuộc khách hàng.
- Không kết luận residual risk thấp khi chưa kiểm tra các control trọng yếu và phụ thuộc chung.

Nếu sử dụng mô hình định lượng hoặc bán định lượng, cần mô tả cách control làm thay đổi tham số likelihood, tần suất, phạm vi hoặc tổn thất. Nếu dùng thang định tính, cần ghi lập luận và bằng chứng thay vì chỉ thay đổi điểm số theo cảm nhận.

## 10. Control có thể tạo ra rủi ro riêng

Control không chỉ giảm risk; nó cũng có thể làm phát sinh risk khi thiết kế hoặc vận hành không phù hợp.

| Control hoặc cách triển khai | Rủi ro mới có thể phát sinh | Cách quản lý |
|---|---|---|
| Tập trung xác thực vào một dịch vụ định danh | Dịch vụ định danh trở thành điểm lỗi hoặc mục tiêu có giá trị cao | Thiết kế dự phòng, bảo vệ đặc quyền, giám sát và kiểm thử khôi phục |
| Mã hóa toàn bộ dữ liệu | Mất khóa có thể làm dữ liệu không thể truy cập; quản lý khóa yếu có thể làm mất lợi ích bảo mật | Tách quyền, sao lưu khóa an toàn, quy trình khôi phục và luân chuyển |
| DLP chặn tự động | Chặn nhầm hoạt động hợp lệ, làm gián đoạn quy trình thiết yếu | Kiểm thử quy tắc, quy trình ngoại lệ và giám sát false positive |
| Phê duyệt nhiều cấp | Trì hoãn cấp quyền khẩn cấp hoặc xử lý sự cố | Thiết kế luồng khẩn cấp có kiểm soát và rà soát hồi tố |
| Thu thập log rộng | Tập trung nhiều dữ liệu nhạy cảm, tăng chi phí và nguy cơ lộ log | Giảm thiểu dữ liệu log, phân quyền, mã hóa và thời hạn lưu giữ |
| Backup tập trung | Bản sao lưu trở thành mục tiêu tấn công hoặc điểm lộ dữ liệu | Tách biệt, immutable backup, mã hóa và kiểm tra quyền truy cập |

Những rủi ro do control tạo ra cần được ghi nhận thành kịch bản risk riêng khi chúng có ảnh hưởng đáng kể đến mục tiêu. Không nên chỉ ghi “control không tốt” nếu hậu quả có thể mô tả cụ thể.

## 11. Liên kết risk register với control register

Risk register và control register phục vụ hai mục tiêu quản lý khác nhau. Chúng cần liên kết bằng định danh để có thể truy vết từ kịch bản đến biện pháp và bằng chứng.

### 11.1. Trường thông tin trong risk register

| Trường | Nội dung |
|---|---|
| Risk ID | Mã định danh rủi ro |
| Objective / asset | Mục tiêu, dịch vụ, tài sản hoặc dữ liệu bị ảnh hưởng |
| Scenario | Nguyên nhân, sự kiện và hậu quả |
| Inherent rating | Mức rủi ro trước khi xem xét control theo phương pháp |
| Existing controls | Các control liên quan và ID tham chiếu |
| Current / residual rating | Mức rủi ro hiện tại hoặc còn lại theo định nghĩa của tổ chức |
| Risk owner | Người chịu trách nhiệm quản lý risk |
| Treatment | Phương án và hành động xử lý |
| Acceptance / escalation | Quyết định chấp nhận hoặc chuyển cấp |
| Review date | Ngày đánh giá lại |

### 11.2. Trường thông tin trong control register

| Trường | Nội dung |
|---|---|
| Control ID | Mã định danh control |
| Control objective | Mục tiêu mà control cần đạt |
| Description | Mô tả hoạt động kiểm soát |
| Type | Preventive, detective, corrective, responsive, recovery hoặc loại phù hợp |
| Scope | Tài sản, hệ thống, dữ liệu và môi trường được bao phủ |
| Control owner | Người chịu trách nhiệm về control |
| Operator / frequency | Người thực hiện và tần suất |
| Design / implementation | Kết quả đánh giá thiết kế và triển khai |
| Operating evidence | Bằng chứng vận hành và kết quả kiểm tra |
| Deficiency / exception | Khoảng trống, điểm yếu hoặc ngoại lệ liên quan |
| Linked risks | Danh sách Risk ID mà control hỗ trợ xử lý |

### 11.3. Mối liên kết giữa hai sổ

Một risk có thể liên kết nhiều control và một control có thể hỗ trợ nhiều risk. Quan hệ nên được quản lý qua ID, phạm vi bao phủ và vai trò owner. Khi control thay đổi, các risk liên quan cần được rà soát để xác định likelihood, impact hoặc residual risk có thay đổi không.

```mermaid
flowchart LR
    R1[Risk R-01: Chiếm tài khoản] --> C1[Control C-01: MFA]
    R1 --> C2[Control C-02: Rà soát quyền]
    R2[Risk R-02: Lộ dữ liệu] --> C2
    R2 --> C3[Control C-03: DLP]
    R3[Risk R-03: Gián đoạn dịch vụ] --> C4[Control C-04: Backup và restore test]
    C1 --> E1[Evidence]
    C2 --> E2[Evidence]
    C3 --> E3[Evidence]
    C4 --> E4[Evidence]
```

## 12. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm về risk | Trách nhiệm về control |
|---|---|---|
| Risk owner | Mô tả kịch bản, xác nhận đánh giá, chọn phương án xử lý và theo dõi residual risk | Bảo đảm có control phù hợp được xác định và giao owner; không nhất thiết trực tiếp vận hành |
| Control owner | Cung cấp thông tin về ảnh hưởng của control đến risk | Chịu trách nhiệm thiết kế, duy trì, giám sát và cung cấp bằng chứng vận hành |
| Control operator | Báo cáo sự kiện hoặc điểm yếu ảnh hưởng đến risk | Thực hiện hoạt động control theo quy trình và lưu bằng chứng |
| GRC / Risk management | Hướng dẫn phương pháp, kiểm tra tính nhất quán và tổng hợp risk profile | Duy trì control mapping, theo dõi deficiency và kết quả kiểm tra |
| Information Security | Tư vấn kịch bản, mối đe dọa, điểm yếu và phương án xử lý | Xây dựng tiêu chuẩn, thiết kế hoặc đánh giá control kỹ thuật |
| Internal Audit / Assurance | Đánh giá độc lập quy trình quản lý risk | Kiểm tra thiết kế và hiệu lực control theo phạm vi kiểm toán |
| Senior management | Phê duyệt appetite, quyết định chấp nhận hoặc xử lý risk vượt thẩm quyền | Cấp nguồn lực và giám sát các control trọng yếu |

Risk owner và control owner có thể trao đổi thường xuyên nhưng không nên làm mờ trách nhiệm. Risk owner chịu trách nhiệm về quyết định đối với risk; control owner chịu trách nhiệm về biện pháp cụ thể. Một người có thể kiêm nhiệm nếu được phân công hợp lệ và có cơ chế kiểm tra phù hợp.

## 13. Cách viết risk và control rõ ràng

### 13.1. Mẫu viết risk

Có thể dùng cấu trúc:

> Do [nguyên nhân hoặc điều kiện], [sự kiện không mong muốn] có thể xảy ra đối với [tài sản, dịch vụ hoặc mục tiêu], dẫn đến [hậu quả].

Ví dụ:

> Do tài khoản quản trị của nhà cung cấp không được rà soát và thu hồi đúng hạn, người không còn nhiệm vụ có thể tiếp tục truy cập hệ thống CRM, dẫn đến xem hoặc trích xuất dữ liệu khách hàng và ảnh hưởng nghĩa vụ bảo vệ dữ liệu.

### 13.2. Mẫu viết control

Một mô tả control nên nêu:

- Mục tiêu kiểm soát.
- Hành động hoặc cơ chế được thực hiện.
- Phạm vi tài sản, người dùng hoặc hệ thống.
- Người chịu trách nhiệm và người trực tiếp thực hiện.
- Tần suất hoặc điều kiện kích hoạt.
- Bằng chứng được tạo ra.
- Cách phát hiện và xử lý khi control không hoạt động.

Ví dụ:

> Hằng tháng, control owner IAM rà soát danh sách tài khoản quản trị CRM với danh sách nhân sự và nhà cung cấp còn hiệu lực; mọi quyền không còn nhu cầu phải được thu hồi trong thời hạn quy định. Báo cáo rà soát, xác nhận của owner và ticket thu hồi được lưu làm bằng chứng.

### 13.3. Những cách ghi cần tránh

| Cách ghi chưa tốt | Vấn đề | Cách viết tốt hơn |
|---|---|---|
| Risk: Không có MFA | Chỉ nêu control gap, chưa có sự kiện và hậu quả | Do tài khoản quản trị không có MFA, đối tượng chiếm mật khẩu có thể truy cập hệ thống và trích xuất dữ liệu khách hàng |
| Risk: Tường lửa yếu | Không rõ mục tiêu hoặc tác động | Do rule tường lửa cho phép truy cập quá rộng, dịch vụ quản trị có thể bị truy cập từ mạng không tin cậy, dẫn đến chiếm quyền hệ thống |
| Control: Bảo mật tốt | Không mô tả hoạt động, phạm vi và bằng chứng | Hệ thống yêu cầu MFA cho tài khoản đặc quyền; cấu hình và báo cáo xác thực được rà soát hằng tháng |
| Control: Có backup | Không nói rõ phạm vi, tần suất và khả năng khôi phục | Dữ liệu giao dịch được sao lưu hằng ngày, bản sao được tách biệt và kiểm thử khôi phục theo lịch đã phê duyệt |
| Risk: Có 5 control nên thấp | Dùng số lượng control thay cho đánh giá risk | Đánh giá từng control theo phạm vi và hiệu lực, sau đó xem xét tác động đến likelihood và impact của kịch bản |

## 14. Tự kiểm tra: đã phân biệt risk và control đúng chưa?

Khi rà soát một hồ sơ, hãy tự hỏi:

- Mô tả risk có nêu mục tiêu, nguyên nhân, sự kiện và hậu quả không?
- Tên risk có đang chỉ là tên một control bị thiếu hoặc lỗi không?
- Control được liên kết có tác động thực sự đến kịch bản nào?
- Control làm giảm likelihood, impact hay chỉ cải thiện khả năng phát hiện?
- Phạm vi triển khai có bao phủ toàn bộ tài sản, tài khoản và môi trường liên quan không?
- Có bằng chứng về thiết kế, triển khai và hiệu lực vận hành không?
- Có phụ thuộc chung khiến nhiều control có thể thất bại đồng thời không?
- Control có tạo ra rủi ro mới hoặc tác dụng phụ nào không?
- Residual risk được đánh giá từ kịch bản và hiệu lực control hay chỉ từ điểm control?
- Risk owner và control owner đã được phân định rõ chưa?
- Khi control thay đổi hoặc thất bại, risk liên quan có được đánh giá lại không?
- Kết luận có được so sánh với appetite, tolerance và thẩm quyền chấp nhận không?

## 15. Bài tập áp dụng

Một tổ chức phát hiện rằng nhân viên có thể tải danh sách khách hàng từ hệ thống CRM về máy cá nhân. Hệ thống có MFA, mã hóa đường truyền và phần mềm chống mã độc trên máy trạm. Tuy nhiên, quyền xuất dữ liệu được cấp rộng và không có cảnh báo khi tải số lượng lớn.

Hãy thực hiện các yêu cầu:

1. Viết một risk scenario có nguyên nhân, sự kiện và hậu quả rõ ràng.
2. Liệt kê các control hiện có và phân loại mục tiêu của từng control.
3. Xác định control gap hoặc weakness còn tồn tại.
4. Nêu bằng chứng cần thu thập để đánh giá design, implementation và operating effectiveness.
5. Giải thích MFA, mã hóa đường truyền và chống mã độc tác động đến phần nào của kịch bản.
6. Đề xuất control bổ sung để giới hạn quyền xuất dữ liệu và phát hiện tải dữ liệu bất thường.
7. Xác định ai là risk owner, control owner và người vận hành các biện pháp.
8. Giải thích vì sao không thể kết luận residual risk thấp chỉ vì hệ thống đã có ba control.

Một câu trả lời tốt cần tách bạch mô tả risk khỏi mô tả control, nêu quan hệ nhân quả và dùng bằng chứng để giải thích vì sao mức likelihood hoặc impact thay đổi. Cần chỉ rõ phần rủi ro vẫn còn sau khi xem xét các biện pháp hiện tại.

Phân biệt control với risk là điều kiện để quản trị rủi ro có căn cứ. Risk mô tả điều không chắc chắn có thể ảnh hưởng đến mục tiêu; control mô tả biện pháp tổ chức dùng để tác động đến kịch bản đó. Khi hai khái niệm được ghi nhận riêng nhưng liên kết bằng phạm vi, owner và bằng chứng, tổ chức có thể đánh giá inherent và residual risk thực chất hơn, tránh chấm điểm theo số lượng control và đưa ra quyết định phù hợp với khẩu vị rủi ro.
