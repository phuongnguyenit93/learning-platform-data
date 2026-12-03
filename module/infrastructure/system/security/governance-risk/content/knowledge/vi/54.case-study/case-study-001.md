# Governance cho doanh nghiệp nhỏ

Doanh nghiệp nhỏ thường phải quản lý nhiều rủi ro an toàn thông tin trong khi nguồn lực, nhân sự chuyên trách và ngân sách còn hạn chế. Một công ty có thể chỉ có một nhóm IT nhỏ, dùng dịch vụ cloud và SaaS, thuê ngoài vận hành website, kế toán hoặc hỗ trợ khách hàng. Dù quy mô nhân sự không lớn, doanh nghiệp vẫn xử lý dữ liệu khách hàng, thông tin thanh toán, hồ sơ nhân viên, hợp đồng và tài sản trí tuệ. Một sự cố tài khoản, cấu hình lưu trữ sai, nhà cung cấp ngừng dịch vụ hoặc mất dữ liệu có thể ảnh hưởng trực tiếp đến doanh thu, niềm tin và khả năng tiếp tục hoạt động.

Governance cho doanh nghiệp nhỏ là cách thiết lập quyền quyết định, trách nhiệm, chính sách và cơ chế giám sát phù hợp với quy mô và mức rủi ro của doanh nghiệp. Mục tiêu không phải tạo ra một bộ máy quản trị cồng kềnh. Doanh nghiệp cần biết điều gì quan trọng, rủi ro nào cần ưu tiên, ai có quyền quyết định, kiểm soát nào phải được thực hiện và bằng chứng nào chứng minh công việc đã hoàn thành.

Bài học sử dụng một doanh nghiệp thương mại điện tử giả định để minh họa cách xây dựng quản trị GRC theo hướng thực tế. Người học sẽ đi từ bối cảnh kinh doanh, tài sản và rủi ro đến vai trò, khẩu vị rủi ro, chính sách, kiểm soát, nhà cung cấp, ứng phó sự cố, báo cáo và lộ trình triển khai. Các ví dụ là tình huống học tập; mỗi doanh nghiệp cần điều chỉnh theo pháp nhân, ngành nghề, dữ liệu, hợp đồng và nghĩa vụ thực tế.

## 1. Bối cảnh doanh nghiệp nhỏ

Hãy xem xét Công ty An Bình, một doanh nghiệp bán lẻ trực tuyến có 42 nhân viên, một văn phòng và một kho hàng. Công ty bán sản phẩm qua website, mạng xã hội và sàn thương mại điện tử. Hệ thống công nghệ gồm:

- Website và nền tảng thương mại điện tử do nhà cung cấp cloud vận hành.
- Dịch vụ thanh toán của một đối tác trung gian.
- Phần mềm quản lý đơn hàng và kho.
- SaaS quản lý quan hệ khách hàng và hỗ trợ khách hàng.
- Dịch vụ thư điện tử và lưu trữ tài liệu.
- Phần mềm kế toán và dịch vụ kê khai thuê ngoài.
- Máy tính nhân viên, thiết bị mạng văn phòng và thiết bị tại kho.
- Một nhà cung cấp hỗ trợ kỹ thuật website theo hợp đồng.

Doanh nghiệp không có CISO hoặc phòng GRC riêng. Giám đốc điều hành quyết định ngân sách và mức rủi ro kinh doanh. Quản lý vận hành phụ trách kho và đơn hàng. Kế toán trưởng phụ trách thanh toán, đối soát và dữ liệu tài chính. Một nhân viên IT phối hợp nhà cung cấp để quản lý tài khoản, thiết bị và dịch vụ. Các trưởng bộ phận chịu trách nhiệm về nhân viên và quy trình thuộc phạm vi của mình.

### 1.1. Mục tiêu kinh doanh

An Bình muốn duy trì website và xử lý đơn hàng ổn định, bảo vệ thông tin khách hàng, thanh toán chính xác, giao hàng đúng hạn và đáp ứng nghĩa vụ với khách hàng, đối tác và cơ quan có thẩm quyền. Doanh nghiệp cũng cần tránh chi phí đầu tư kiểm soát vượt quá khả năng tài chính.

Những mục tiêu này tạo ra các câu hỏi quản trị:

- Dịch vụ nào phải được ưu tiên khi có gián đoạn?
- Dữ liệu nào cần bảo vệ ở mức cao?
- Ai được phép truy cập đơn hàng, thông tin khách hàng và dữ liệu kế toán?
- Ai phê duyệt thanh toán, thay đổi tài khoản ngân hàng của nhà cung cấp hoặc hoàn tiền?
- Nhà cung cấp nào có thể làm doanh nghiệp ngừng hoạt động nếu mất dịch vụ?
- Doanh nghiệp cần báo cáo sự cố cho ai theo luật hoặc hợp đồng?
- Rủi ro nào có thể chấp nhận và rủi ro nào phải giảm trước khi tiếp tục?

### 1.2. Vì sao doanh nghiệp nhỏ vẫn cần governance?

Quy mô nhỏ có thể khiến một người kiêm nhiều vai trò, nhưng điều đó không làm giảm tác động của một quyết định sai. Nếu một nhân viên có quyền tạo nhà cung cấp, thay đổi thông tin thanh toán và phê duyệt chuyển tiền, doanh nghiệp có thể khó phát hiện gian lận. Nếu tài khoản quản trị website dùng chung và không bật MFA, một lần lộ mật khẩu có thể ảnh hưởng toàn bộ kênh bán hàng.

Governance giúp doanh nghiệp xác định các quyết định quan trọng và thiết lập kiểm soát tương xứng. Một quy trình ngắn có người chịu trách nhiệm và bằng chứng rõ ràng thường hữu ích hơn một chính sách dài mà không ai thực hiện.

## 2. Nguyên tắc governance tương xứng

Doanh nghiệp nhỏ nên áp dụng các nguyên tắc sau:

1. **Tập trung vào mục tiêu kinh doanh:** Ưu tiên bảo vệ hoạt động, dữ liệu, khách hàng và dòng tiền.
2. **Đơn giản nhưng có trách nhiệm:** Mỗi hoạt động trọng yếu có người sở hữu, người phê duyệt và bằng chứng.
3. **Theo rủi ro:** Dành nhiều nguồn lực hơn cho tài sản và kịch bản có tác động lớn.
4. **Tận dụng kiểm soát có sẵn:** Dùng MFA, backup, log, phân quyền và báo cáo từ dịch vụ hiện có nếu phù hợp.
5. **Tách nhiệm vụ ở điểm nhạy cảm:** Nếu không thể tách người, dùng phê duyệt hoặc rà soát bù đắp.
6. **Ưu tiên phòng ngừa dễ duy trì:** Chọn biện pháp ít phụ thuộc vào thao tác phức tạp và có thể kiểm tra.
7. **Ghi nhận quyết định:** Quyết định chấp nhận rủi ro, ngoại lệ hoặc chi tiêu cần có căn cứ.
8. **Cải tiến theo chu kỳ:** Rà soát khi có thay đổi, sự cố, nhà cung cấp mới hoặc phát hiện kiểm toán.

Không cần thành lập nhiều hội đồng nếu số lượng người ít. Có thể tổ chức một cuộc họp rủi ro ngắn theo tháng hoặc quý, với thành phần phù hợp và biên bản quyết định. Điều quan trọng là không để rủi ro trọng yếu bị bỏ qua vì mọi người nghĩ người khác đang phụ trách.

## 3. Xác định phạm vi và bối cảnh quản trị

Trước khi lập risk register, doanh nghiệp cần thống nhất phạm vi:

- Pháp nhân và địa điểm hoạt động.
- Sản phẩm, dịch vụ và quy trình nghiệp vụ.
- Hệ thống, dữ liệu và thiết bị được sử dụng.
- Nhân viên, nhà thầu, đối tác và nhà cung cấp có quyền truy cập.
- Kênh bán hàng, thanh toán, giao hàng và hỗ trợ khách hàng.
- Nghĩa vụ pháp lý, hợp đồng, giấy phép và cam kết với khách hàng.

### 3.1. Bản đồ hoạt động và phụ thuộc

Một sơ đồ đơn giản giúp nhận diện các thành phần cần bảo vệ:

~~~mermaid
flowchart LR
    C["Khách hàng"] --> W["Website / cửa hàng trực tuyến"]
    W --> P["Đối tác thanh toán"]
    W --> O["Quản lý đơn hàng"]
    O --> I["Quản lý kho"]
    O --> S["CRM / hỗ trợ khách hàng"]
    O --> D["Dịch vụ giao hàng"]
    F["Kế toán"] --> A["Phần mềm kế toán"]
    W --> CL["Cloud provider"]
    S --> SA["Nhà cung cấp SaaS"]
    IT["Nhân viên IT"] --> CL
    IT --> SA
    V["Nhà cung cấp hỗ trợ website"] --> W
~~~

Sơ đồ thể hiện các phụ thuộc chính, chưa phải sơ đồ kiến trúc kỹ thuật đầy đủ. Doanh nghiệp nên bổ sung luồng dữ liệu, quyền truy cập, nơi lưu trữ và đầu mối liên hệ của từng nhà cung cấp khi cần đánh giá sâu.

### 3.2. Xác định tài sản trọng yếu

Không cần lập danh mục quá phức tạp ở giai đoạn đầu. Có thể bắt đầu với các trường: mã tài sản, tên, loại, chủ sở hữu, nơi lưu trữ hoặc vận hành, dữ liệu liên quan, mức độ quan trọng và nhà cung cấp phụ thuộc.

| Tài sản | Chủ sở hữu | Dữ liệu hoặc chức năng | Tác động nếu mất |
|---|---|---|---|
| Website bán hàng | Quản lý kinh doanh | Danh mục, giỏ hàng, đơn hàng | Mất doanh thu và gián đoạn bán hàng |
| Cơ sở dữ liệu khách hàng | Quản lý chăm sóc khách hàng | Tên, liên hệ, lịch sử mua hàng | Tiết lộ dữ liệu, mất niềm tin |
| Nền tảng thanh toán | Kế toán trưởng | Giao dịch, trạng thái thanh toán | Sai lệch tiền và khiếu nại |
| Hệ thống kho | Quản lý vận hành | Tồn kho, trạng thái giao hàng | Giao sai hoặc chậm đơn |
| Phần mềm kế toán | Kế toán trưởng | Hóa đơn, công nợ, sổ sách | Ảnh hưởng báo cáo và nghĩa vụ |
| Danh tính quản trị | Nhân viên IT | Quyền truy cập hệ thống | Chiếm quyền và lan rộng sự cố |
| Thư điện tử doanh nghiệp | Giám đốc vận hành | Trao đổi, hợp đồng, đặt lại mật khẩu | Gian lận, mất liên lạc và lộ thông tin |

### 3.3. Phân loại dữ liệu

Doanh nghiệp có thể dùng ba hoặc bốn mức đơn giản, ví dụ:

- **Công khai:** Thông tin đã được phép công bố như danh mục sản phẩm.
- **Nội bộ:** Tài liệu vận hành và thông tin không dành cho công chúng.
- **Bảo mật:** Hợp đồng, dữ liệu kinh doanh, thông tin nhân viên và thông tin khách hàng.
- **Nhạy cảm cao:** Thông tin xác thực, dữ liệu tài chính, bí mật kinh doanh hoặc dữ liệu có yêu cầu bảo vệ đặc biệt.

Mỗi mức cần có quy tắc truy cập, chia sẻ, lưu trữ, truyền và xóa. Không nên gắn nhãn dữ liệu mà không quy định hành vi bảo vệ tương ứng.

## 4. Thiết lập vai trò và quyền quyết định

Một doanh nghiệp nhỏ có thể kết hợp nhiều vai trò trong cùng một người. Tuy nhiên, phải xác định rõ trách nhiệm và kiểm soát xung đột.

| Vai trò | Trách nhiệm trong governance |
|---|---|
| Giám đốc điều hành | Phê duyệt chính sách, ngân sách, khẩu vị rủi ro và rủi ro vượt thẩm quyền |
| Quản lý vận hành | Sở hữu rủi ro về đơn hàng, kho, giao hàng và tính liên tục |
| Kế toán trưởng | Sở hữu kiểm soát thanh toán, đối soát, dữ liệu tài chính và phân tách nhiệm vụ |
| Nhân viên IT | Vận hành tài khoản, thiết bị, backup, cấu hình và phối hợp nhà cung cấp |
| Trưởng bộ phận | Xác nhận nhu cầu truy cập, đào tạo và thực hiện quy trình trong nhóm |
| Chủ sở hữu dữ liệu | Xác định phân loại, mục đích, quyền truy cập và thời hạn lưu giữ |
| Nhà cung cấp | Thực hiện dịch vụ và kiểm soát theo hợp đồng; thông báo và phối hợp sự cố |
| Người rà soát độc lập | Kiểm tra các giao dịch hoặc quyền nhạy cảm do người khác thực hiện |

### 4.1. Quy tắc phân tách nhiệm vụ tối thiểu

Nếu nguồn lực hạn chế, doanh nghiệp vẫn nên tách hoặc bổ sung rà soát cho các hoạt động:

- Người tạo nhà cung cấp không tự phê duyệt thanh toán đầu tiên cho nhà cung cấp đó.
- Người đề nghị hoàn tiền không tự phê duyệt khoản hoàn tiền có giá trị vượt ngưỡng nội bộ.
- Người yêu cầu quyền quản trị không tự phê duyệt quyền của mình.
- Người thay đổi thông tin tài khoản ngân hàng phải được xác minh qua kênh độc lập.
- Người quản trị hệ thống không tự xóa toàn bộ nhật ký liên quan đến hoạt động của mình.

Nếu chỉ có một người thực hiện thao tác kỹ thuật, giám đốc hoặc người được ủy quyền có thể rà soát log và báo cáo sau đó. Đây là kiểm soát bù đắp; cần ghi người rà soát, tần suất và bằng chứng.

### 4.2. Ma trận quyền quyết định

Doanh nghiệp cần xác định ai có thể:

- Phê duyệt tài khoản và quyền truy cập thông thường.
- Phê duyệt quyền quản trị và truy cập dữ liệu nhạy cảm.
- Chấp nhận rủi ro còn lại.
- Phê duyệt ngoại lệ chính sách.
- Kích hoạt kế hoạch ứng phó sự cố và liên tục kinh doanh.
- Phê duyệt thông báo cho khách hàng hoặc cơ quan có thẩm quyền.
- Phê duyệt thay đổi lớn đối với hệ thống và nhà cung cấp.

Quyền quyết định phải được ghi trong chính sách hoặc quy định ủy quyền. Một người thực hiện công việc không mặc nhiên có thẩm quyền chấp nhận rủi ro của doanh nghiệp.

## 5. Xác định khẩu vị và ngưỡng rủi ro

Khẩu vị rủi ro mô tả mức và loại rủi ro mà doanh nghiệp sẵn sàng chấp nhận để đạt mục tiêu. Ngưỡng rủi ro cụ thể hóa khẩu vị thành tiêu chí có thể theo dõi.

Ví dụ, An Bình có thể đặt nguyên tắc:

- Không chấp nhận việc tài khoản quản trị dùng mật khẩu yếu hoặc không có MFA nếu dịch vụ hỗ trợ MFA.
- Không chấp nhận lưu dữ liệu thanh toán nhạy cảm vượt nhu cầu và phạm vi được phép.
- Chỉ chấp nhận gián đoạn website trong giới hạn được lãnh đạo phê duyệt.
- Có thể chấp nhận một số gián đoạn ngắn của công cụ nội bộ nếu có phương án làm việc thay thế.
- Không chấp nhận ngoại lệ truy cập dữ liệu khách hàng không có chủ sở hữu và thời hạn.
- Có thể chấp nhận rủi ro thấp trong thời gian ngắn nếu có biện pháp bù đắp và kế hoạch khắc phục.

### 5.1. Chuyển khẩu vị thành ngưỡng

| Chủ đề | Ngưỡng hoặc nguyên tắc minh họa | Người quyết định |
|---|---|---|
| Tài khoản quản trị | MFA bắt buộc khi dịch vụ hỗ trợ; quyền được rà soát định kỳ | Giám đốc và chủ sở hữu hệ thống |
| Website bán hàng | Mục tiêu khôi phục theo BIA; có trang thông báo và quy trình nhận đơn thay thế | Giám đốc vận hành |
| Dữ liệu khách hàng | Chỉ truy cập theo nhiệm vụ; chia sẻ ra ngoài phải được phê duyệt | Chủ sở hữu dữ liệu |
| Thanh toán | Giao dịch vượt ngưỡng nội bộ cần phê duyệt thứ hai | Kế toán trưởng |
| Nhà cung cấp trọng yếu | Phải có đầu mối sự cố, phương án liên tục và điều kiện kết thúc dịch vụ | Giám đốc |
| Ngoại lệ | Có lý do, người phê duyệt, thời hạn và biện pháp bù đắp | Theo ma trận ủy quyền |

Các ngưỡng định lượng như thời gian khôi phục, giá trị giao dịch hoặc thời hạn rà soát phải được xác định từ dữ liệu và nhu cầu thực tế. Bảng trên chỉ minh họa cách biến nguyên tắc thành quyết định.

## 6. Xây dựng risk register đơn giản

Risk register là danh mục các kịch bản rủi ro cần theo dõi. Mỗi rủi ro nên mô tả nguyên nhân, sự kiện và hậu quả, tránh chỉ ghi một nhãn chung như “rủi ro mạng”.

### 6.1. Cấu trúc bản ghi

Một bản ghi tối thiểu có thể gồm:

- Mã rủi ro và ngày nhận diện.
- Tài sản, quy trình hoặc mục tiêu bị ảnh hưởng.
- Nguyên nhân và sự kiện rủi ro.
- Hậu quả có thể xảy ra.
- Khả năng và tác động theo thang đã thống nhất.
- Kiểm soát hiện có và bằng chứng.
- Mức rủi ro hiện tại.
- Phương án xử lý và hành động.
- Chủ sở hữu rủi ro, người thực hiện và thời hạn.
- Rủi ro còn lại và người phê duyệt.
- Ngày rà soát tiếp theo và trạng thái.

### 6.2. Ví dụ về kịch bản rủi ro

| ID | Kịch bản | Tác động chính | Kiểm soát hiện có |
|---|---|---|---|
| R-01 | Tài khoản email của nhân viên bị chiếm đoạt, kẻ tấn công dùng email giả mạo yêu cầu thay đổi thông tin thanh toán | Mất tiền, gian lận và ảnh hưởng đối tác | MFA, xác minh qua kênh độc lập, phê duyệt thanh toán |
| R-02 | Website hoặc cloud provider gián đoạn, doanh nghiệp không nhận được đơn hàng | Mất doanh thu và giảm uy tín | SLA, backup cấu hình, trang thông báo và phương án tiếp nhận thay thế |
| R-03 | Quyền truy cập CRM không được thu hồi khi nhân viên nghỉ việc | Truy cập trái phép dữ liệu khách hàng | Quy trình nghỉ việc, danh sách tài khoản và rà soát quyền |
| R-04 | Thiết bị nhân viên bị nhiễm mã độc, dữ liệu nội bộ bị truy cập hoặc mã hóa | Gián đoạn, mất dữ liệu và chi phí khôi phục | Cập nhật, endpoint protection, backup và phân quyền |
| R-05 | Nhà cung cấp hỗ trợ website dùng tài khoản quản trị chung | Khó quy trách nhiệm và tăng nguy cơ lạm dụng | Tài khoản riêng, giới hạn thời gian, log và rà soát |
| R-06 | Bản sao lưu không thể khôi phục hoặc bị ảnh hưởng cùng môi trường chính | Kéo dài gián đoạn và mất dữ liệu | Backup tách biệt, quyền xóa riêng và kiểm thử restore |

### 6.3. Chấm điểm nhất quán

Doanh nghiệp có thể dùng thang ba mức hoặc năm mức cho khả năng và tác động. Ví dụ:

- Khả năng thấp: hiếm gặp trong bối cảnh hiện tại, có kiểm soát và ít dấu hiệu.
- Khả năng trung bình: có thể xảy ra, phụ thuộc một số điều kiện hoặc đã có sự kiện tương tự.
- Khả năng cao: dễ xảy ra, đang có dấu hiệu hoặc kiểm soát yếu.

Tác động cần xem xét doanh thu, khách hàng, dữ liệu, pháp lý, vận hành và uy tín. Có thể dùng ma trận để phân loại thấp, trung bình, cao. Nếu dùng phép nhân điểm khả năng và tác động, cần nhớ đây là cách ưu tiên tương đối, không phải xác suất toán học chính xác.

### 6.4. Ưu tiên xử lý

Rủi ro cao cần được xem xét sớm và có kế hoạch giảm thiểu. Rủi ro trung bình cần có chủ sở hữu, kiểm soát và lịch rà soát. Rủi ro thấp vẫn cần ghi nhận nếu ảnh hưởng đến nghĩa vụ hoặc có thể tăng khi bối cảnh thay đổi.

Không nên ưu tiên chỉ dựa vào điểm tổng. Một rủi ro có hậu quả pháp lý hoặc ảnh hưởng dữ liệu nhạy cảm có thể cần chuyển cấp dù khả năng được đánh giá thấp.

## 7. Chính sách và kiểm soát tối thiểu

Doanh nghiệp nhỏ không cần viết hàng chục chính sách dài ngay từ đầu. Có thể bắt đầu bằng một chính sách an toàn thông tin ngắn, sau đó có các quy trình hoặc tiêu chuẩn triển khai cho những chủ đề trọng yếu.

### 7.1. Bộ chính sách ban đầu

| Chính sách / quy trình | Nội dung tối thiểu |
|---|---|
| An toàn thông tin tổng thể | Mục tiêu, phạm vi, trách nhiệm, nguyên tắc và xử lý vi phạm |
| Quản lý truy cập | Tạo, thay đổi, rà soát và thu hồi tài khoản; MFA; quyền đặc quyền |
| Phân loại và xử lý dữ liệu | Nhãn dữ liệu, chia sẻ, lưu trữ, truyền, lưu giữ và xóa |
| Quản lý thiết bị | Cập nhật, khóa màn hình, mã hóa, phần mềm được phép và xử lý mất thiết bị |
| Sao lưu và khôi phục | Phạm vi, tần suất, bảo vệ bản sao, kiểm thử và trách nhiệm |
| Ứng phó sự cố | Báo cáo, phân loại, liên hệ, cô lập, thông báo và rút kinh nghiệm |
| Quản lý nhà cung cấp | Thẩm định, quyền truy cập, hợp đồng, sự cố và kết thúc dịch vụ |
| Quản lý thay đổi | Yêu cầu, đánh giá tác động, phê duyệt, kiểm thử và quay lui |

### 7.2. Kiểm soát ưu tiên

Một tập kiểm soát khởi đầu có thể gồm:

- MFA cho email, cloud, tài khoản quản trị và dịch vụ quan trọng.
- Tài khoản riêng cho từng người; không dùng chung nếu có thể.
- Quyền tối thiểu và rà soát quyền theo chu kỳ.
- Cập nhật hệ điều hành, trình duyệt và phần mềm quan trọng.
- Bảo vệ thiết bị đầu cuối và khóa thiết bị khi mất.
- Backup dữ liệu quan trọng và kiểm thử khôi phục.
- Hạn chế chia sẻ công khai và kiểm soát quyền truy cập dữ liệu.
- Ghi nhận thay đổi quản trị và sự kiện bảo mật.
- Quy trình xác minh độc lập đối với thay đổi tài khoản ngân hàng và giao dịch nhạy cảm.
- Đào tạo nhận biết phishing và báo cáo sự cố.

### 7.3. Chính sách phải có người thực hiện

Mỗi chính sách cần có chủ sở hữu, người phê duyệt, đối tượng áp dụng, ngày hiệu lực, cách truyền thông và lịch rà soát. Cần chuyển yêu cầu chính sách thành quy trình cụ thể. Ví dụ, câu “quyền phải được rà soát” cần chỉ rõ ai rà soát, rà soát những hệ thống nào, khi nào, cách ghi kết quả và ai xử lý quyền không còn phù hợp.

## 8. Quản trị danh tính và quyền truy cập

Đối với doanh nghiệp nhỏ, email doanh nghiệp thường là danh tính trung tâm vì nó dùng để đăng nhập nhiều dịch vụ và khôi phục tài khoản. Nếu email bị chiếm đoạt, kẻ tấn công có thể đặt lại mật khẩu các dịch vụ khác.

Các bước quản trị thực tế:

1. Dùng tài khoản riêng cho từng nhân viên.
2. Bật MFA cho email, cloud, kế toán, CRM và tài khoản quản trị.
3. Không dùng tài khoản quản trị cho công việc thông thường.
4. Cấp quyền theo vị trí và nhiệm vụ; tránh cấp quyền quản trị toàn cục.
5. Ghi nhận người yêu cầu và người phê duyệt quyền nhạy cảm.
6. Khi nhân viên đổi vai trò, rà soát và gỡ quyền cũ.
7. Khi nhân viên nghỉ việc, khóa tài khoản và thu hồi phiên, token, thiết bị và quyền bên thứ ba.
8. Rà soát danh sách tài khoản và quyền ít nhất theo chu kỳ phù hợp với mức rủi ro.
9. Quản lý tài khoản dịch vụ và khóa API có owner, mục đích, phạm vi và thời hạn.

Nếu nhân viên IT là người duy nhất có quyền quản trị, giám đốc cần có phương án khẩn cấp được bảo vệ và biết cách liên hệ nhà cung cấp. Không nên chia sẻ mật khẩu quản trị qua tin nhắn hoặc lưu trong tài liệu không kiểm soát.

## 9. Quản trị nhà cung cấp

Doanh nghiệp nhỏ thường phụ thuộc vào cloud, SaaS, thanh toán, giao hàng và nhà thầu kỹ thuật. Nhà cung cấp có thể xử lý dữ liệu hoặc có quyền truy cập hệ thống, vì vậy cần quản lý theo mức trọng yếu.

### 9.1. Phân loại nhà cung cấp

| Mức | Đặc điểm | Cách quản lý |
|---|---|---|
| Trọng yếu | Mất dịch vụ gây ngừng bán hàng, thanh toán hoặc mất dữ liệu quan trọng | Đánh giá trước khi ký, hợp đồng rõ, đầu mối sự cố, backup/exit và rà soát định kỳ |
| Quan trọng | Ảnh hưởng một quy trình nhưng có phương án thay thế tạm thời | Xác định dữ liệu, quyền, SLA và đầu mối hỗ trợ |
| Thông thường | Tác động hạn chế, không xử lý dữ liệu nhạy cảm | Ghi nhận, kiểm tra điều khoản cơ bản và rà soát khi thay đổi |

### 9.2. Hồ sơ nhà cung cấp

Hồ sơ tối thiểu gồm tên dịch vụ, chủ sở hữu nội bộ, dữ liệu xử lý, quyền truy cập, hợp đồng, thời hạn, đầu mối hỗ trợ, cam kết dịch vụ, điều khoản sự cố, nơi lưu dữ liệu và phương án kết thúc.

### 9.3. Điều khoản cần quan tâm

- Phạm vi dịch vụ và trách nhiệm mỗi bên.
- Quyền truy cập của nhân viên nhà cung cấp và nhà thầu phụ.
- Bảo vệ dữ liệu, vị trí xử lý và mục đích sử dụng.
- Thông báo và phối hợp khi xảy ra sự cố.
- Thời gian hỗ trợ và cam kết khôi phục.
- Quyền xuất dữ liệu, xóa dữ liệu và hỗ trợ chuyển đổi.
- Cách xử lý khi hợp đồng kết thúc.

Không nên giả định rằng chứng nhận hoặc cam kết bảo mật của nhà cung cấp thay thế việc đánh giá quyền truy cập và cấu hình của doanh nghiệp. Khách hàng vẫn chịu trách nhiệm với các quyết định và dữ liệu thuộc phạm vi của mình.

## 10. Ứng phó sự cố và thông báo

Doanh nghiệp cần một quy trình ngắn để nhân viên biết cách báo cáo sự cố. Quy trình nên có:

- Kênh báo cáo dễ nhớ, dùng được khi email hoặc hệ thống chính không khả dụng.
- Người tiếp nhận và người thay thế.
- Cách phân loại sự cố và mức độ khẩn cấp.
- Hành động ban đầu để bảo vệ tài khoản, thiết bị, dữ liệu và bằng chứng.
- Người có thẩm quyền quyết định tạm dừng dịch vụ hoặc kích hoạt phương án dự phòng.
- Đầu mối liên hệ nhà cung cấp, khách hàng, pháp chế và cơ quan có thẩm quyền khi cần.
- Cách lưu timeline, quyết định, bằng chứng và hành động khắc phục.

### 10.1. Ví dụ: email giả mạo yêu cầu đổi tài khoản ngân hàng

Nhân viên kế toán nhận email có vẻ đến từ nhà cung cấp, yêu cầu đổi số tài khoản nhận tiền. Email dùng tên miền gần giống và có nội dung thúc giục thanh toán.

Quy trình nên yêu cầu:

1. Không thay đổi thông tin chỉ dựa trên email.
2. Xác minh qua số điện thoại hoặc kênh liên hệ đã lưu từ trước.
3. Báo quản lý kế toán và ghi nhận email đáng ngờ.
4. Nếu đã thao tác, liên hệ ngân hàng và người có thẩm quyền ngay.
5. Bảo toàn email, header, thời gian và lịch sử giao dịch.
6. Kiểm tra tài khoản email, phiên đăng nhập và quy tắc chuyển tiếp bất thường.
7. Đánh giá có dữ liệu hoặc tài khoản nào khác bị ảnh hưởng không.
8. Ghi nhận nguyên nhân và cải thiện quy trình xác minh.

### 10.2. Thông báo theo nghĩa vụ

Không phải mọi sự cố đều có cùng nghĩa vụ thông báo. Doanh nghiệp cần xác định vai trò pháp lý, loại dữ liệu, phạm vi địa lý, ngành nghề, hợp đồng và tiêu chí kích hoạt. Pháp chế hoặc người có chuyên môn cần xác nhận người nhận, thời hạn và nội dung. Không tự đặt một thời hạn chung cho mọi sự cố.

## 11. Liên tục kinh doanh và khôi phục

Doanh nghiệp nhỏ cần xác định hoạt động nào phải tiếp tục khi hệ thống chính bị gián đoạn. Với An Bình, các hoạt động quan trọng có thể là nhận đơn, xác nhận thanh toán, quản lý tồn kho, giao hàng và hỗ trợ khách hàng.

### 11.1. Xác định ưu tiên

| Hoạt động | Tác động khi gián đoạn | Phương án thay thế |
|---|---|---|
| Nhận đơn hàng | Mất doanh thu, khách chuyển sang đối thủ | Trang thông báo, kênh nhận đơn thay thế được kiểm soát |
| Xác nhận thanh toán | Rủi ro giao hàng khi chưa thu tiền hoặc ghi nhận sai | Đối soát với đối tác thanh toán trước khi xác nhận |
| Quản lý kho | Sai tồn kho, giao thiếu hoặc trùng | Bản xuất tồn kho có kiểm soát và quy trình đối chiếu |
| Hỗ trợ khách hàng | Khiếu nại không được xử lý | Kênh liên hệ dự phòng và danh sách yêu cầu ưu tiên |
| Kế toán | Chậm đối soát và nghĩa vụ báo cáo | Bản sao dữ liệu và quy trình làm việc thay thế |

### 11.2. RTO và RPO

RTO là mục tiêu thời gian khôi phục dịch vụ về mức hoạt động được xác định. RPO là mục tiêu điểm khôi phục, thể hiện mức mất dữ liệu tối đa tính theo thời gian. Hai mục tiêu phải được phê duyệt dựa trên tác động kinh doanh và khả năng kỹ thuật.

Ví dụ, An Bình có thể đặt mục tiêu nội bộ rằng hệ thống đơn hàng cần phục hồi trong một khoảng thời gian ngắn hơn hệ thống báo cáo nội bộ. Đây chỉ là cách ưu tiên; giá trị cụ thể phải được xác định qua BIA và thử nghiệm khôi phục.

### 11.3. Kiểm tra backup

Doanh nghiệp cần xác nhận:

- Dữ liệu và cấu hình nào được backup.
- Backup được lưu ở đâu và ai có quyền xóa.
- Có bản sao tách khỏi môi trường chính hay không.
- Có thể truy cập khóa cần thiết để khôi phục không.
- Ai thực hiện và ai xác nhận dữ liệu sau khôi phục.
- Đã kiểm thử restore trong thời gian gần đây chưa.

Trạng thái “backup thành công” không chứng minh dữ liệu có thể phục hồi. Cần kiểm thử định kỳ với phạm vi phù hợp.

## 12. Tuân thủ và hồ sơ bằng chứng

Doanh nghiệp cần xác định nghĩa vụ thực tế theo loại dữ liệu, hoạt động, địa bàn, ngành nghề và hợp đồng. Không nên sao chép danh sách nghĩa vụ của một doanh nghiệp khác mà không kiểm tra phạm vi áp dụng.

Một danh mục nghĩa vụ có thể có các trường:

- Nguồn yêu cầu và điều khoản tham chiếu.
- Hoạt động, pháp nhân, dữ liệu hoặc dịch vụ áp dụng.
- Người chịu trách nhiệm.
- Kiểm soát đáp ứng.
- Bằng chứng cần lưu.
- Thời hạn hoặc chu kỳ rà soát.
- Trạng thái và hành động khi chưa đáp ứng.

### 12.1. Bằng chứng tối thiểu

| Hoạt động | Bằng chứng có thể lưu |
|---|---|
| Phê duyệt chính sách | Phiên bản chính sách, ngày hiệu lực, người phê duyệt |
| Cấp quyền | Yêu cầu, lý do, người phê duyệt và quyền thực tế |
| Rà soát quyền | Danh sách quyền, quyết định giữ/gỡ và bằng chứng thực hiện |
| Backup | Báo cáo backup và kết quả kiểm thử khôi phục |
| Quản lý nhà cung cấp | Hồ sơ đánh giá, hợp đồng và đầu mối sự cố |
| Đào tạo | Danh sách tham dự, nội dung và kết quả xác nhận |
| Ứng phó sự cố | Timeline, quyết định, bằng chứng và hành động |
| Khắc phục phát hiện | Owner, thời hạn, bằng chứng và xác minh đóng |

Không cần lưu mọi email hoặc ảnh chụp màn hình. Chỉ giữ bằng chứng đủ để chứng minh kiểm soát đã được thực hiện, có nguồn và thời điểm rõ ràng. Hạn chế dữ liệu cá nhân và thông tin bí mật trong hồ sơ; áp dụng quyền truy cập và thời hạn lưu giữ phù hợp.

## 13. Báo cáo quản trị cho lãnh đạo

Lãnh đạo doanh nghiệp nhỏ cần một báo cáo ngắn, tập trung vào quyết định. Báo cáo theo tháng hoặc quý có thể gồm:

- Ba đến năm rủi ro trọng yếu và xu hướng.
- Sự cố đã xảy ra và tác động.
- Kiểm soát quan trọng chưa thực hiện hoặc không hiệu quả.
- Hành động khắc phục quá hạn.
- Ngoại lệ sắp hết hạn hoặc vượt khẩu vị.
- Nhà cung cấp trọng yếu có thay đổi hoặc vấn đề.
- Trạng thái backup và kiểm thử khôi phục.
- Quyết định hoặc ngân sách cần lãnh đạo phê duyệt.

### 13.1. Chỉ số gợi ý

| Chỉ số | Câu hỏi quản trị |
|---|---|
| Tỷ lệ tài khoản trọng yếu bật MFA | Danh tính có được bảo vệ phù hợp không? |
| Số tài khoản không còn owner | Có tài khoản mồ côi không? |
| Tỷ lệ nhân viên hoàn thành đào tạo | Nhân viên có biết cách nhận diện và báo cáo sự cố không? |
| Tỷ lệ backup được kiểm thử | Có thể phục hồi dữ liệu không? |
| Số finding mức cao quá hạn | Rủi ro trọng yếu nào chưa được xử lý? |
| Tỷ lệ nhà cung cấp trọng yếu được rà soát | Phụ thuộc bên ngoài có được quản lý không? |
| Thời gian thu hồi quyền khi nghỉ việc | Quy trình Leaver có hiệu quả không? |
| Số sự cố lặp lại | Nguyên nhân gốc đã được xử lý chưa? |

Chỉ số cần có định nghĩa, phạm vi và người chịu trách nhiệm. Một con số đơn lẻ không thể hiện đầy đủ rủi ro; cần xem xét xu hướng, nguyên nhân và tác động.

## 14. Quy trình họp rủi ro định kỳ

Một cuộc họp rủi ro hàng tháng hoặc hàng quý có thể kéo dài 30–60 phút tùy số vấn đề. Thành phần gồm giám đốc, quản lý vận hành, kế toán, IT và chủ sở hữu liên quan.

Agenda gợi ý:

1. Xem lại thay đổi kinh doanh, hệ thống, dữ liệu và nhà cung cấp.
2. Xem các rủi ro cao và thay đổi mức rủi ro.
3. Xem sự cố, near miss và bài học.
4. Kiểm tra hành động khắc phục và ngoại lệ quá hạn.
5. Xem trạng thái kiểm soát trọng yếu.
6. Quyết định nguồn lực, thời hạn và người chịu trách nhiệm.
7. Xác định vấn đề cần chuyển cấp hoặc xin tư vấn.

Biên bản cần ghi quyết định, người phê duyệt, owner, thời hạn và ngày theo dõi. Không cần ghi lại toàn bộ cuộc trò chuyện; tập trung vào điều đã quyết định và căn cứ.

## 15. Lộ trình triển khai trong 90 ngày

Doanh nghiệp có thể triển khai governance theo từng bước nhỏ, ưu tiên các kiểm soát có tác động cao và chi phí duy trì hợp lý.

### Ngày 1–30: Hiểu và ưu tiên

- Xác định mục tiêu, phạm vi và người chịu trách nhiệm.
- Liệt kê dịch vụ, tài sản, dữ liệu và nhà cung cấp trọng yếu.
- Xác định ba đến năm kịch bản rủi ro ưu tiên.
- Thiết lập khẩu vị rủi ro và ma trận quyết định sơ bộ.
- Rà soát tài khoản quản trị, MFA và quyền truy cập dữ liệu.
- Xác định nghĩa vụ pháp lý và hợp đồng cần tư vấn xác nhận.

### Ngày 31–60: Thiết lập kiểm soát

- Ban hành chính sách an toàn thông tin ngắn.
- Chuẩn hóa quy trình cấp, đổi và thu hồi quyền.
- Thiết lập xác minh độc lập cho thanh toán nhạy cảm.
- Kiểm tra backup và thực hiện ít nhất một lần restore test phù hợp.
- Hoàn thiện danh mục nhà cung cấp và đầu mối sự cố.
- Đào tạo nhân viên về phishing và báo cáo sự cố.
- Tạo risk register và action tracker có owner, hạn.

### Ngày 61–90: Kiểm tra và vận hành

- Tổ chức tabletop về chiếm đoạt email hoặc gián đoạn website.
- Kiểm tra việc thu hồi quyền của một trường hợp nhân sự thay đổi hoặc nghỉ việc.
- Rà soát bằng chứng của các kiểm soát ưu tiên.
- Họp rủi ro đầu tiên và phê duyệt hành động còn mở.
- Điều chỉnh chính sách, ngưỡng và báo cáo theo kết quả.
- Lập kế hoạch cho quý tiếp theo.

~~~mermaid
flowchart TD
    A["Ngày 1–30: Hiểu và ưu tiên"] --> B["Ngày 31–60: Thiết lập kiểm soát"]
    B --> C["Ngày 61–90: Kiểm tra và vận hành"]
    C --> D["Rà soát kết quả và rủi ro còn lại"]
    D --> E["Cập nhật kế hoạch quý tiếp theo"]
    E --> A
~~~

Lộ trình này là điểm khởi đầu. Nếu doanh nghiệp đang có sự cố nghiêm trọng hoặc nghĩa vụ sắp đến hạn, cần ưu tiên xử lý tình huống đó thay vì chờ theo lịch 90 ngày.

## 16. Case study tổng hợp: Email bị chiếm đoạt và nguy cơ gian lận thanh toán

### 16.1. Tình huống

Một nhân viên kế toán của An Bình nhận email yêu cầu thanh toán một hóa đơn nhà cung cấp. Email có vẻ hợp lệ và đính kèm thông báo thay đổi tài khoản ngân hàng. Nhân viên thực hiện cập nhật thông tin nhà cung cấp trên phần mềm kế toán. Sau đó, nhà cung cấp gọi điện hỏi vì sao khoản thanh toán chưa đến. Cùng thời điểm, IT phát hiện tài khoản email của nhân viên có một phiên đăng nhập bất thường và một quy tắc tự động chuyển tiếp thư đến địa chỉ bên ngoài.

### 16.2. Mục tiêu ứng phó

- Ngăn giao dịch gian lận nếu khoản tiền chưa được chuyển.
- Xác định tài khoản và dữ liệu nào có thể bị truy cập.
- Bảo toàn email, log và lịch sử thay đổi nhà cung cấp.
- Khôi phục quyền kiểm soát tài khoản.
- Xác định nghĩa vụ thông báo và phối hợp với ngân hàng, nhà cung cấp.
- Giảm nguy cơ lặp lại bằng cách thay đổi quy trình xác minh thanh toán.

### 16.3. Hành động tức thời

| Nhóm | Hành động | Người phụ trách |
|---|---|---|
| Tài khoản | Khóa phiên bất thường, đổi thông tin xác thực, kiểm tra MFA và quy tắc chuyển tiếp | IT |
| Thanh toán | Tạm dừng giao dịch liên quan và liên hệ ngân hàng theo kênh chính thức | Kế toán trưởng |
| Nhà cung cấp | Gọi số đã lưu trước đó để xác minh thay đổi tài khoản | Kế toán |
| Bằng chứng | Lưu email, header, log đăng nhập và lịch sử thay đổi | IT |
| Quản trị | Mở hồ sơ sự cố, ghi timeline và phân công chỉ huy | Giám đốc vận hành |
| Pháp lý | Đánh giá dữ liệu, hợp đồng và nghĩa vụ thông báo | Người phụ trách pháp chế/tuân thủ hoặc tư vấn |

### 16.4. Đánh giá rủi ro

Nguyên nhân có thể gồm phishing, mật khẩu bị lộ, thiếu xác thực độc lập khi thay đổi tài khoản ngân hàng và quyền truy cập email quá rộng. Hậu quả có thể là mất tiền, lộ hóa đơn, hợp đồng, dữ liệu khách hàng hoặc thông tin đăng nhập dịch vụ khác.

Doanh nghiệp cần xác định tiền đã chuyển hay chưa, email nào bị truy cập, có dữ liệu nào bị tải xuống, tài khoản khác có bị ảnh hưởng và quy tắc chuyển tiếp có tồn tại lâu không. Không nên kết luận chỉ dựa trên một dấu hiệu đăng nhập.

### 16.5. Hành động khắc phục

- Bắt buộc xác minh thay đổi tài khoản ngân hàng qua kênh độc lập đã đăng ký.
- Yêu cầu phê duyệt thứ hai đối với giao dịch vượt ngưỡng.
- Bật MFA và rà soát phương thức khôi phục email.
- Cảnh báo quy tắc chuyển tiếp ra ngoài và đăng nhập bất thường.
- Rà soát quyền quản trị email và phần mềm kế toán.
- Đào tạo nhân viên về giả mạo nhà cung cấp.
- Kiểm tra các thay đổi tài khoản ngân hàng gần đây.
- Cập nhật risk register, owner và thời hạn.

### 16.6. Quyết định của lãnh đạo

Giám đốc xem xét mức thiệt hại, khả năng lặp lại, chi phí kiểm soát và mức rủi ro còn lại. Nếu biện pháp mới yêu cầu thêm bước phê duyệt, doanh nghiệp cần bảo đảm quy trình vẫn đáp ứng thời gian thanh toán. Nếu có nghĩa vụ thông báo, quyết định phải dựa trên quy định và hợp đồng áp dụng, với căn cứ và thời hạn được xác nhận.

### 16.7. Bài học quản trị

Sự cố không chỉ là vấn đề email. Nó cho thấy một chuỗi kiểm soát phụ thuộc lẫn nhau: danh tính, xác thực, quy trình thay đổi nhà cung cấp, phê duyệt thanh toán, giám sát và ứng phó. Quản trị tốt giúp nhận diện chuỗi này trước sự cố và phân công rõ ai phải hành động.

## 17. Những sai lầm thường gặp ở doanh nghiệp nhỏ

- **Cho rằng doanh nghiệp nhỏ không phải mục tiêu:** Tài khoản, dữ liệu và quyền truy cập vẫn có giá trị với kẻ tấn công.
- **Giao toàn bộ trách nhiệm cho IT:** Rủi ro liên quan nghiệp vụ, pháp lý, nhân sự, nhà cung cấp và tài chính.
- **Viết chính sách quá dài:** Nhân viên không hiểu hoặc không thể thực hiện.
- **Không có người sở hữu rủi ro:** Vấn đề tồn tại nhưng không ai theo dõi.
- **Chấm điểm rủi ro tùy cảm tính:** Không có tiêu chí thống nhất hoặc căn cứ.
- **Chấp nhận rủi ro bằng lời nói:** Không có người phê duyệt, thời hạn hoặc biện pháp bù đắp.
- **Dùng tài khoản chung:** Không truy vết được ai thực hiện hành động.
- **Không kiểm tra backup:** Chỉ tin trạng thái thành công mà chưa thử khôi phục.
- **Tin hoàn toàn vào nhà cung cấp:** Không biết dữ liệu ở đâu, ai truy cập và cách kết thúc dịch vụ.
- **Không kiểm tra quyền khi nhân viên nghỉ việc:** Tài khoản hoặc phiên truy cập vẫn tồn tại.
- **Không lưu bằng chứng:** Không chứng minh được kiểm soát đã được thực hiện.
- **Chỉ họp khi có sự cố:** Không theo dõi thay đổi và rủi ro mới.

## 18. Tự kiểm tra

Hãy xem doanh nghiệp đã có câu trả lời rõ cho các câu hỏi sau chưa:

1. Ai chịu trách nhiệm cuối cùng về quản trị rủi ro an toàn thông tin?
2. Ba đến năm tài sản hoặc hoạt động nào quan trọng nhất?
3. Dữ liệu nào cần bảo vệ ở mức cao và ai là chủ sở hữu?
4. Ai có quyền cấp và phê duyệt quyền truy cập?
5. Quyền quản trị và tài khoản nhân viên nghỉ việc được thu hồi thế nào?
6. Rủi ro nào vượt khẩu vị và cần hành động ngay?
7. Nhà cung cấp nào có thể làm doanh nghiệp ngừng hoạt động?
8. Doanh nghiệp có thể phục hồi dữ liệu quan trọng từ backup không?
9. Nhân viên biết báo cáo sự cố qua kênh nào?
10. Bằng chứng nào được lưu để chứng minh kiểm soát?
11. Ai có thẩm quyền chấp nhận rủi ro hoặc ngoại lệ?
12. Lãnh đạo xem báo cáo rủi ro theo chu kỳ nào?

**Bài tập áp dụng:** Chọn một doanh nghiệp nhỏ mà bạn biết hoặc tiếp tục dùng Công ty An Bình. Hãy xây dựng một bộ governance tối thiểu gồm:

- Danh sách năm tài sản trọng yếu và chủ sở hữu.
- Ba đến năm kịch bản rủi ro với nguyên nhân, sự kiện và hậu quả.
- Khẩu vị rủi ro cho danh tính, dữ liệu, thanh toán, nhà cung cấp và tính liên tục.
- Bảng vai trò và quyền quyết định.
- Năm chính sách hoặc quy trình ưu tiên.
- Ít nhất tám kiểm soát có người thực hiện, tần suất và bằng chứng.
- Một hồ sơ nhà cung cấp trọng yếu.
- Quy trình báo cáo và xử lý một sự cố.
- Một trang báo cáo lãnh đạo gồm rủi ro, hành động quá hạn và quyết định cần phê duyệt.

Sau khi hoàn thành, hãy trình bày cách doanh nghiệp sẽ duy trì các hoạt động này khi nhân viên kiêm nhiệm nhiều vai trò và ngân sách hạn chế. Chỉ ra kiểm soát nào cần thực hiện ngay, kiểm soát nào có thể triển khai theo giai đoạn và rủi ro nào cần được lãnh đạo chấp nhận bằng quyết định có thời hạn.

Governance cho doanh nghiệp nhỏ hiệu quả khi trách nhiệm và quyết định rõ ràng, rủi ro được ưu tiên theo tác động kinh doanh, kiểm soát có thể duy trì và bằng chứng được lưu đúng mức. Một mô hình đơn giản được thực hiện đều đặn sẽ giúp doanh nghiệp hiểu rủi ro, bảo vệ hoạt động và cải thiện từng bước khi quy mô thay đổi.
