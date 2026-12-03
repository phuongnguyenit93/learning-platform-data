# Risk của hệ thống legacy: nhận diện, đánh giá và quản trị trong dự án, sản phẩm

Hệ thống legacy là hệ thống cũ vẫn đang được tổ chức sử dụng để vận hành quy trình, lưu trữ dữ liệu hoặc cung cấp một phần dịch vụ. Một hệ thống có thể được xem là legacy vì công nghệ đã hết hỗ trợ, kiến trúc khó thay đổi, phụ thuộc vào phần mềm hoặc phần cứng lỗi thời, thiếu tài liệu, khó tuyển người có kỹ năng phù hợp hoặc không còn đáp ứng yêu cầu hiện tại. Tuổi đời chỉ là một dấu hiệu; hệ thống lâu năm nhưng vẫn được hỗ trợ, kiểm soát tốt và đáp ứng nhu cầu chưa chắc có mức rủi ro cao.

Trong quản trị rủi ro an toàn thông tin, hệ thống legacy thường tạo ra khoảng cách giữa yêu cầu hiện tại và khả năng kỹ thuật, vận hành của hệ thống. Khoảng cách này có thể làm tăng nguy cơ xâm nhập, mất dữ liệu, gián đoạn, sai lệch giao dịch hoặc không đáp ứng nghĩa vụ của tổ chức. Rủi ro còn có thể xuất hiện trong dự án thay thế, nâng cấp hoặc tích hợp hệ thống legacy với sản phẩm mới.

Quản trị rủi ro legacy vì vậy cần được thực hiện xuyên suốt: khi lập danh mục tài sản, đánh giá kiến trúc, lập kế hoạch dự án, phát triển sản phẩm, vận hành, chuyển đổi dữ liệu và ngừng hệ thống. Mục tiêu là hiểu hệ thống đang hỗ trợ mục tiêu nào, tổ chức còn phụ thuộc vào điều gì, kịch bản nào có thể xảy ra và ai có trách nhiệm quyết định cách xử lý.

## 1. Nhận diện một hệ thống legacy

Không nên phân loại một hệ thống là legacy chỉ vì nó đã chạy nhiều năm. Hãy xem xét các đặc điểm kỹ thuật, vận hành và kinh doanh cùng nhau.

| Dấu hiệu | Biểu hiện thường gặp | Vì sao cần quan tâm |
|---|---|---|
| Hết vòng đời hỗ trợ | Hệ điều hành, cơ sở dữ liệu, thiết bị hoặc phần mềm không còn nhận bản vá bảo mật từ nhà cung cấp. | Lỗ hổng mới có thể không có bản sửa chính thức; tổ chức phải dựa vào biện pháp bù trừ hoặc thay thế. |
| Công nghệ lỗi thời | Giao thức cũ, thuật toán yếu, thư viện không còn duy trì hoặc định dạng dữ liệu khó xử lý. | Khả năng tương thích và mức bảo vệ có thể không đáp ứng yêu cầu hiện tại. |
| Kiến trúc khó thay đổi | Ứng dụng nguyên khối, phụ thuộc chặt, không có giao diện rõ ràng hoặc triển khai thủ công. | Một thay đổi nhỏ có thể gây tác động ngoài dự kiến và làm tăng thời gian khắc phục. |
| Thiếu tài liệu | Không có sơ đồ luồng dữ liệu, hướng dẫn khôi phục hoặc mô tả tích hợp đầy đủ. | Nhóm vận hành khó hiểu hệ thống và có thể bỏ sót phụ thuộc quan trọng. |
| Thiếu kỹ năng | Chỉ một vài nhân sự hiểu mã nguồn, cấu hình hoặc quy trình xử lý sự cố. | Nghỉ việc hoặc không sẵn sàng của nhân sự chủ chốt có thể làm gián đoạn hỗ trợ. |
| Phụ thuộc nhà cung cấp | Thiết bị, phần mềm hoặc dịch vụ chỉ còn được hỗ trợ hạn chế; hợp đồng khó gia hạn. | Tổ chức có thể không nhận được bản vá, linh kiện hoặc hỗ trợ đúng lúc. |
| Kiểm soát không phù hợp | Thiếu xác thực mạnh, ghi nhật ký, phân quyền chi tiết, mã hóa hoặc giám sát. | Khả năng phát hiện và ngăn chặn sự cố có thể thấp hơn yêu cầu. |
| Khó đáp ứng nhu cầu mới | Không hỗ trợ quy mô, tích hợp, báo cáo hoặc yêu cầu quyền riêng tư hiện tại. | Hệ thống có thể cản trở mục tiêu sản phẩm và tạo ra quy trình xử lý thủ công. |

Một hệ thống legacy có thể bao gồm nhiều thành phần: ứng dụng, máy chủ, cơ sở dữ liệu, thiết bị mạng, thiết bị công nghiệp, phần mềm nhúng, tập lệnh, bảng tính, giao diện trao đổi tệp và quy trình thủ công. Nếu chỉ kiểm kê máy chủ mà bỏ qua các thành phần phụ trợ, tổ chức có thể đánh giá thiếu phạm vi rủi ro.

## 2. Hiểu bối cảnh và mức độ phụ thuộc

Trước khi đánh giá rủi ro, cần biết hệ thống legacy đang phục vụ mục tiêu nào và điều gì sẽ xảy ra nếu hệ thống không còn hoạt động. Một hệ thống cũ có thể không còn quan trọng nếu đã được thay thế; ngược lại, một ứng dụng nhỏ nhưng xử lý bước xác nhận thanh toán hoặc điều khiển thiết bị thiết yếu có thể có mức độ trọng yếu cao.

Việc khảo sát nên làm rõ:

- **Chủ sở hữu nghiệp vụ:** đơn vị chịu trách nhiệm về quy trình và kết quả mà hệ thống hỗ trợ.
- **Chủ sở hữu kỹ thuật:** nhóm chịu trách nhiệm cấu hình, vận hành, bảo trì và khôi phục.
- **Tài sản và dữ liệu:** loại dữ liệu được lưu, mức nhạy cảm, yêu cầu toàn vẹn và thời gian cần truy cập.
- **Quy trình phụ thuộc:** hoạt động nào dừng hoặc phải chuyển sang xử lý thủ công nếu hệ thống gián đoạn.
- **Tích hợp:** hệ thống nào gửi dữ liệu đến hoặc nhận dữ liệu từ legacy; có kết nối theo lô, API, hàng đợi hay tệp trao đổi.
- **Nhà cung cấp:** bên nào cung cấp giấy phép, hỗ trợ, linh kiện, dịch vụ lưu trữ hoặc bảo trì.
- **Yêu cầu phục hồi:** thời gian khôi phục mục tiêu (RTO), điểm khôi phục mục tiêu (RPO) và mức gián đoạn có thể chấp nhận.
- **Nghĩa vụ liên quan:** yêu cầu hợp đồng, kiểm toán, lưu trữ, bảo vệ dữ liệu hoặc quy định áp dụng.

Sơ đồ luồng dữ liệu và sơ đồ phụ thuộc cần thể hiện cả đường đi thực tế, bao gồm tài khoản dịch vụ, kết nối quản trị, tác vụ định kỳ, bản sao dữ liệu và bên thứ ba. Phỏng vấn người vận hành là cần thiết vì một số phụ thuộc chỉ tồn tại trong tập lệnh hoặc quy trình thủ công mà tài liệu kiến trúc không ghi nhận.

## 3. Viết kịch bản rủi ro legacy

Một nhãn như “hệ thống cũ”, “máy chủ hết hạn” hoặc “nợ kỹ thuật” chưa phải là kịch bản rủi ro đủ rõ. Cần mô tả nguyên nhân, sự kiện có thể xảy ra và hậu quả đối với mục tiêu.

Có thể dùng cấu trúc:

> Do **[điều kiện hoặc nguyên nhân liên quan đến hệ thống legacy]**, **[sự kiện rủi ro]** có thể xảy ra đối với **[hệ thống, dữ liệu hoặc quy trình]**, dẫn đến **[hậu quả đối với hoạt động, khách hàng hoặc nghĩa vụ của tổ chức]** trong **[kỳ đánh giá]**.

Ví dụ:

> Do máy chủ chạy hệ điều hành đã hết hỗ trợ và không thể áp dụng bản vá bảo mật mới, kẻ tấn công có thể khai thác lỗ hổng trên dịch vụ truy cập từ mạng doanh nghiệp để chiếm quyền máy chủ, làm lộ dữ liệu đơn hàng và gián đoạn hoạt động xử lý giao dịch.

Kịch bản này có thể tiếp tục được làm rõ bằng các câu hỏi: máy chủ có truy cập từ mạng bên ngoài không; dịch vụ nào đang mở; dữ liệu nào được lưu; có phân đoạn mạng không; tài khoản quản trị được bảo vệ ra sao; nhật ký có được giám sát không; bản sao lưu đã được khôi phục thử chưa?

Một hệ thống có thể có nhiều kịch bản độc lập. Ví dụ, khai thác lỗ hổng, lỗi phần cứng, sai lệch dữ liệu khi chuyển đổi và mất kiến thức vận hành có nguyên nhân, hậu quả và phương án xử lý khác nhau. Không nên gom tất cả thành một rủi ro chung khiến chủ sở hữu và biện pháp xử lý trở nên mơ hồ.

## 4. Các nhóm rủi ro thường gặp

### 4.1. Lỗ hổng và thiếu hỗ trợ bảo mật

Khi nhà cung cấp ngừng hỗ trợ, hệ thống có thể không còn nhận bản vá cho lỗ hổng mới. Các thành phần lỗi thời cũng có thể không tương thích với công cụ bảo vệ hiện tại. Nguy cơ tăng khi hệ thống có kết nối rộng, xử lý dữ liệu nhạy cảm hoặc có tài khoản đặc quyền.

Việc đánh giá cần xác định chính xác thành phần và phiên bản, trạng thái hỗ trợ, mức phơi lộ, lỗ hổng đã biết, khả năng áp dụng biện pháp giảm thiểu và thời gian dự kiến còn phải duy trì hệ thống. Không nên chỉ dựa vào nhãn “critical” của một lỗ hổng mà bỏ qua khả năng tiếp cận và bối cảnh triển khai.

### 4.2. Xác thực và quản lý quyền truy cập

Legacy có thể dùng tài khoản dùng chung, mật khẩu tĩnh, cơ chế xác thực cũ hoặc quyền truy cập được cấp từ lâu nhưng chưa rà soát. Một số ứng dụng không hỗ trợ xác thực đa yếu tố hoặc không tích hợp được với hệ thống quản lý danh tính hiện tại.

Rủi ro gồm tài khoản cũ tiếp tục hoạt động, nhân viên đã nghỉ vẫn có quyền truy cập, tài khoản dịch vụ có quyền quá rộng hoặc không thể truy vết ai thực hiện một thao tác. Tổ chức cần lập danh sách tài khoản, chủ sở hữu, mục đích, quyền, phương thức xác thực và quy trình thu hồi.

### 4.3. Mất tính toàn vẹn và chất lượng dữ liệu

Định dạng dữ liệu cũ, quy tắc nghiệp vụ không được tài liệu hóa hoặc giao diện tích hợp không có kiểm tra đầy đủ có thể làm dữ liệu bị sai, thiếu hoặc trùng. Một bản ghi sai có thể lan sang nhiều hệ thống nếu dữ liệu được đồng bộ tự động.

Các rủi ro này đặc biệt quan trọng trong dự án di chuyển dữ liệu. Cần xác định nguồn dữ liệu có thẩm quyền, quy tắc chuyển đổi, cách xử lý bản ghi bất thường, đối soát số lượng và giá trị, cũng như người phê duyệt kết quả.

### 4.4. Sẵn sàng và khả năng phục hồi

Phần cứng cũ có thể khó thay thế; thiết bị dự phòng có thể không còn sẵn; phần mềm sao lưu có thể không hỗ trợ nền tảng; quy trình phục hồi có thể phụ thuộc vào một chuyên gia. Hệ thống có thể vẫn chạy bình thường nhưng không có khả năng khôi phục khi xảy ra sự cố lớn.

Đánh giá cần xem xét tình trạng phần cứng, phụ tùng, cấu hình dự phòng, phụ thuộc điện và mạng, thời gian sửa chữa, bản sao lưu, khả năng khôi phục và phương án vận hành thay thế. Một bản sao lưu chỉ có giá trị khi có thể khôi phục được trong thời gian và mức dữ liệu yêu cầu.

### 4.5. Mã hóa, giao thức và tích hợp

Hệ thống cũ có thể sử dụng giao thức truyền thông không còn phù hợp, thuật toán mật mã yếu, chứng thư hết hạn hoặc cơ chế trao đổi khóa khó thay thế. Tích hợp qua tệp phẳng, thư mục dùng chung hoặc kết nối không được giám sát có thể làm tăng nguy cơ sửa đổi hoặc lộ dữ liệu.

Nhóm cần lập bản đồ kết nối, xác định dữ liệu trao đổi, phương thức xác thực, mã hóa khi truyền và lưu trữ, quyền truy cập vào điểm tích hợp, cơ chế kiểm tra toàn vẹn và xử lý khi truyền dữ liệu thất bại.

### 4.6. Phụ thuộc nhà cung cấp và chuỗi cung ứng

Một ứng dụng có thể chỉ chạy trên thiết bị hoặc giấy phép từ một nhà cung cấp đã ngừng sản xuất. Hỗ trợ có thể phụ thuộc vào hợp đồng đặc biệt, nhân sự bên ngoài hoặc linh kiện khó tìm. Nếu nhà cung cấp thay đổi sản phẩm hoặc ngừng dịch vụ, tổ chức có thể không có đủ thời gian chuyển đổi.

Rủi ro cần được đánh giá qua tình trạng hợp đồng, thời hạn hỗ trợ, khả năng thay thế, quyền truy cập mã nguồn hoặc tài liệu, khả năng chuyển dữ liệu, nhà thầu phụ và mức phụ thuộc vào một bên duy nhất.

### 4.7. Thiếu kiến thức và nhân sự chủ chốt

Một số hệ thống được xây dựng từ lâu và chỉ còn một vài người hiểu cách vận hành. Những quy tắc nghiệp vụ có thể nằm trong kinh nghiệm cá nhân, tập lệnh cục bộ hoặc tài liệu chưa cập nhật. Khi người đó nghỉ việc hoặc không sẵn sàng, tổ chức có thể mất khả năng xử lý sự cố hoặc thay đổi hệ thống.

Biện pháp phù hợp gồm phỏng vấn, ghi lại quy trình, quản lý mã nguồn và cấu hình, chuyển giao kiến thức, đào tạo người thay thế và kiểm tra khả năng thực hiện nhiệm vụ mà không phụ thuộc một cá nhân.

### 4.8. Rủi ro trong chuyển đổi và hiện đại hóa

Thay thế legacy có thể giảm một số rủi ro dài hạn nhưng tạo ra rủi ro chuyển đổi: mất dữ liệu, gián đoạn, sai ánh xạ, tích hợp không hoạt động, quyền truy cập bị cấp sai hoặc người dùng chưa sẵn sàng. Nếu dự án phải vận hành song song hai hệ thống, dữ liệu có thể không đồng nhất và bề mặt tấn công tăng lên.

Do đó, quyết định hiện đại hóa cần có kế hoạch chuyển đổi, kiểm thử, đối soát, khôi phục, truyền thông, đào tạo, quản lý quyền và tiêu chí ngừng hệ thống cũ.

## 5. Đánh giá mức độ rủi ro

Đánh giá rủi ro legacy cần xem xét cả khả năng xảy ra và hậu quả của từng kịch bản. Có thể sử dụng thang định tính hoặc dữ liệu định lượng tùy mức độ quan trọng và dữ liệu sẵn có.

### Đánh giá likelihood

Các yếu tố có thể làm tăng khả năng xảy ra gồm:

- Thành phần đã hết hỗ trợ hoặc có lỗ hổng chưa thể vá.
- Hệ thống phơi lộ trên mạng hoặc có nhiều đường tích hợp.
- Tài khoản cũ, quyền rộng hoặc cơ chế xác thực yếu.
- Kiểm soát giám sát, phân đoạn và phát hiện không đầy đủ.
- Sự cố tương tự đã xảy ra hoặc có dấu hiệu bất thường.
- Thay đổi sắp tới làm tăng tải, số người dùng hoặc mức phơi lộ.

Các yếu tố làm giảm khả năng xảy ra chỉ nên được ghi nhận khi có bằng chứng. Ví dụ, phân đoạn mạng có thể giảm đường tiếp cận nhưng cần kiểm tra quy tắc thực tế, ngoại lệ và kết nối quản trị.

### Đánh giá impact

Hậu quả cần được xem xét trên nhiều chiều:

| Chiều tác động | Câu hỏi |
|---|---|
| Bí mật | Dữ liệu nào có thể bị truy cập hoặc tiết lộ? Có thông tin khách hàng hoặc dữ liệu cá nhân không? |
| Toàn vẹn | Giao dịch, cấu hình, hồ sơ hoặc quyết định nào có thể bị sửa đổi? |
| Sẵn sàng | Quy trình nào bị dừng? Mất bao lâu để khôi phục? |
| Tài chính | Chi phí khôi phục, gián đoạn, thay thế hoặc xử lý hợp đồng là bao nhiêu? |
| Khách hàng và uy tín | Khách hàng có bị ảnh hưởng, mất niềm tin hoặc phải thay đổi cách sử dụng dịch vụ không? |
| Pháp lý và tuân thủ | Có nghĩa vụ thông báo, lưu trữ, bảo vệ dữ liệu hoặc kiểm toán nào bị ảnh hưởng không? |
| An toàn và vận hành | Hệ thống có điều khiển quy trình vật lý hoặc hoạt động thiết yếu không? |

Không nên đánh giá tác động chỉ bằng giá trị tài sản phần cứng. Một máy chủ có giá trị thay thế thấp vẫn có thể hỗ trợ quy trình thiết yếu hoặc chứa dữ liệu quan trọng.

### Inherent, current và target residual risk

- **Inherent risk:** mức rủi ro nền trước khi tính đến các kiểm soát hiện có.
- **Current risk:** mức rủi ro hiện tại sau khi xem xét kiểm soát đang vận hành và hiệu lực đã được kiểm chứng.
- **Target residual risk:** mức rủi ro còn lại dự kiến sau khi hoàn tất các biện pháp xử lý.

Không được ghi mức target như thể đã đạt được khi dự án mới chỉ phê duyệt ngân sách hoặc đang triển khai. Current risk chỉ được cập nhật khi có bằng chứng về cấu hình, phạm vi, vận hành và kết quả kiểm thử.

### Ma trận điểm minh họa

Tổ chức có thể chấm likelihood và impact theo thang 1–5 rồi nhân hai điểm để hỗ trợ sắp xếp:

\[
\text{Risk score} = \text{Likelihood} \times \text{Impact}
\]

Ví dụ, likelihood 4 và impact 5 tạo điểm 20. Ngưỡng thấp, trung bình, cao hoặc nghiêm trọng phải do tổ chức quy định. Phép nhân là quy ước phân loại, không phải xác suất hay giá trị tổn thất chính xác. Cần giữ lại điểm thành phần, kịch bản, căn cứ và các quy tắc ưu tiên đặc biệt. Một hệ thống điều khiển hoạt động thiết yếu có thể cần được xem xét cấp cao ngay cả khi điểm tổng không cao.

## 6. Thu thập bằng chứng về hệ thống legacy

Đánh giá đáng tin cậy cần kết hợp tài liệu, dữ liệu kỹ thuật và hiểu biết vận hành. Có thể sử dụng các nguồn sau:

| Nguồn | Thông tin cần xác minh |
|---|---|
| Danh mục tài sản | Chủ sở hữu, phiên bản, vị trí, môi trường, mức độ quan trọng và trạng thái hỗ trợ. |
| Quét cấu hình và lỗ hổng | Thành phần lỗi thời, dịch vụ mở, cấu hình yếu và lỗ hổng đã biết. |
| Sơ đồ mạng và luồng dữ liệu | Kết nối, vùng mạng, giao diện, điểm trao đổi tệp và bên nhận dữ liệu. |
| Quản lý danh tính | Tài khoản người dùng, tài khoản dịch vụ, quyền đặc quyền và cơ chế xác thực. |
| Nhật ký và cảnh báo | Sự kiện truy cập, thay đổi, lỗi, hoạt động bất thường và thời gian lưu log. |
| Hồ sơ sự cố | Sự cố trước đây, thời gian khắc phục, nguyên nhân và hành động còn tồn đọng. |
| Hợp đồng và thông tin nhà cung cấp | Hỗ trợ, giấy phép, linh kiện, thời hạn và phương án thay thế. |
| Kết quả sao lưu, khôi phục | Phạm vi dữ liệu, thời gian phục hồi, điểm phục hồi và kết quả diễn tập. |
| Phỏng vấn vận hành | Tác vụ thủ công, phụ thuộc không được ghi tài liệu và kiến thức nằm ở cá nhân. |
| Hồ sơ dự án | Kế hoạch nâng cấp, quyết định ngoại lệ, ngân sách và các mốc ngừng hệ thống. |

Nếu không thể cài công cụ quét trên hệ thống cũ vì nguy cơ gây gián đoạn, cần chọn phương pháp thu thập ít xâm lấn, phối hợp với chủ hệ thống và ghi rõ giới hạn bằng chứng. Không nên tự ý thực hiện kiểm thử có thể ảnh hưởng môi trường sản xuất.

## 7. Lựa chọn phương án xử lý

Không phải mọi hệ thống legacy đều phải thay thế ngay. Quyết định cần cân bằng mức rủi ro, mức độ quan trọng, chi phí, khả năng kỹ thuật, thời gian và phụ thuộc nghiệp vụ.

| Phương án | Khi nào có thể phù hợp | Điểm cần quản trị |
|---|---|---|
| Giữ nguyên có kiểm soát (retain) | Hệ thống còn cần thiết, rủi ro trong ngưỡng và có kiểm soát bù trừ đáng tin cậy. | Thời hạn chấp nhận, giám sát, ngoại lệ, kế hoạch dự phòng và điều kiện đánh giá lại. |
| Khắc phục tại chỗ (remediate) | Có thể nâng cấp thành phần, thay cấu hình hoặc bổ sung kiểm soát mà không cần thay toàn bộ. | Tính tương thích, kiểm thử, cửa sổ thay đổi và khả năng quay lui. |
| Cô lập hoặc giới hạn (isolate) | Không thể vá ngay nhưng có thể giảm đường tiếp cận và phạm vi ảnh hưởng. | Phân đoạn mạng, hạn chế truy cập, giám sát, kênh quản trị và kiểm tra ngoại lệ. |
| Nâng cấp hoặc tái nền tảng (upgrade/replatform) | Có thể chuyển sang phiên bản hoặc nền tảng được hỗ trợ mà vẫn giữ phần lớn chức năng. | Tương thích, kiểm thử tích hợp, dữ liệu và hỗ trợ của nhà cung cấp. |
| Tái cấu trúc hoặc thay thế (refactor/replace) | Kiến trúc cũ cản trở kiểm soát, khả năng mở rộng hoặc mục tiêu sản phẩm. | Phạm vi dự án, kiến trúc mục tiêu, chuyển đổi dữ liệu, đào tạo và ngân sách. |
| Ngừng sử dụng (retire) | Quy trình đã được thay thế hoặc hệ thống không còn tạo giá trị cần thiết. | Phụ thuộc còn sót, lưu trữ hợp lệ, thu hồi quyền và xóa dữ liệu an toàn. |

### Giữ lại có kiểm soát

Nếu phải tiếp tục sử dụng, quyết định cần nêu rõ lý do, người phê duyệt, phạm vi, thời hạn và kiểm soát bù trừ. Ví dụ, hệ điều hành không còn nhận bản vá có thể được đặt trong vùng mạng riêng, chỉ cho phép truy cập qua máy trung gian được quản lý, giới hạn tài khoản đặc quyền, giám sát lưu lượng và tăng tần suất kiểm tra. Các biện pháp này giảm một số đường tấn công nhưng không làm cho nền tảng trở thành hệ thống được hỗ trợ.

### Hiện đại hóa theo giai đoạn

Thay thế từng thành phần có thể giảm rủi ro và tránh một lần chuyển đổi quá lớn. Tuy nhiên, giai đoạn chạy song song cần quản lý quyền truy cập, đồng bộ dữ liệu, trách nhiệm vận hành và điểm kết thúc rõ ràng. Nếu hai hệ thống cùng ghi dữ liệu, phải xác định nguồn nào là dữ liệu có thẩm quyền trong từng giai đoạn.

### Ngừng hệ thống

Ngừng ứng dụng không chỉ là tắt máy chủ. Cần xác nhận không còn người dùng, tác vụ định kỳ, API, tài khoản dịch vụ, chứng thư, khóa, bản sao dữ liệu hoặc kết nối với hệ thống khác. Dữ liệu phải được lưu, chuyển hoặc xóa theo mục đích, hợp đồng và yêu cầu áp dụng. Cần thu hồi giấy phép, quyền truy cập, DNS, định tuyến và tài khoản nhà cung cấp khi phù hợp; đồng thời lưu bằng chứng hoàn tất.

## 8. Tích hợp rủi ro legacy vào quản trị dự án

Dự án nâng cấp hoặc thay thế legacy thường chịu áp lực tiến độ và ngân sách. Nếu rủi ro chỉ được xem xét sát ngày phát hành, nhóm có thể phát hiện quá muộn rằng dữ liệu không chuyển được, hệ thống mới thiếu một chức năng thiết yếu hoặc không thể quay lui an toàn.

Nên tích hợp quản trị rủi ro vào các cổng quyết định của dự án:

| Giai đoạn | Công việc về rủi ro | Điều kiện để chuyển bước |
|---|---|---|
| Khởi động | Xác định mục tiêu, phạm vi, chủ sở hữu, phụ thuộc và hệ thống liên quan. | Có danh mục tài sản, mục tiêu nghiệp vụ và người chịu trách nhiệm. |
| Khảo sát và thiết kế | Đánh giá hiện trạng, kịch bản rủi ro, yêu cầu bảo mật, quyền riêng tư và khả năng phục hồi. | Kiến trúc mục tiêu và phương án xử lý rủi ro được phê duyệt. |
| Xây dựng và kiểm thử | Kiểm thử bảo mật, tích hợp, hiệu năng, dữ liệu, phân quyền và khôi phục. | Lỗi trọng yếu được xử lý hoặc có quyết định ngoại lệ hợp lệ. |
| Diễn tập chuyển đổi | Thử chuyển dữ liệu, đối soát, chuyển hướng lưu lượng, quay lui và vận hành song song. | Có bằng chứng đạt tiêu chí chuyển đổi và kế hoạch quay lui khả thi. |
| Go-live | Rà soát quyền, giám sát, hỗ trợ, sao lưu, kế hoạch ứng phó và chấp nhận rủi ro còn lại. | Người có thẩm quyền phê duyệt dựa trên bằng chứng. |
| Ổn định và bàn giao | Theo dõi sự cố, xử lý tồn đọng, đào tạo vận hành và xác nhận hệ thống cũ được ngừng đúng cách. | Chủ sở hữu vận hành nhận bàn giao và các phụ thuộc đã được xử lý. |

### Yêu cầu bảo mật trong thiết kế dự án

Kiến trúc mới cần xác định yêu cầu xác thực, phân quyền, mã hóa, ghi nhật ký, quản lý khóa, phân đoạn, sao lưu, khôi phục, quản lý lỗ hổng và giám sát. Yêu cầu phải gắn với kịch bản rủi ro và có cách kiểm thử. Ví dụ, nếu rủi ro là tài khoản quản trị bị chiếm đoạt, yêu cầu cần quy định cách bảo vệ tài khoản, giới hạn phiên, ghi nhận hoạt động và thu hồi quyền.

### Kiểm soát chuyển đổi dữ liệu

Kế hoạch di chuyển dữ liệu cần mô tả nguồn, đích, ánh xạ trường, quy tắc biến đổi, xử lý dữ liệu lỗi, mã hóa khi truyền, quyền truy cập tạm thời và người phê duyệt. Sau mỗi lần chuyển thử hoặc chuyển chính thức, cần đối soát số lượng bản ghi, tổng giá trị, quan hệ tham chiếu và các trường quan trọng.

Không nên xóa nguồn dữ liệu cũ ngay khi lần chuyển đầu tiên hoàn tất. Cần có tiêu chí xác nhận dữ liệu đích, thời gian theo dõi, khả năng quay lui và quyết định lưu trữ hoặc xóa dữ liệu nguồn. Quyền truy cập vào bản sao chuyển đổi cũng phải được giới hạn.

### Kế hoạch quay lui và tính liên tục

Kế hoạch quay lui cần xác định điều kiện kích hoạt, người ra quyết định, dữ liệu nào được đồng bộ ngược, cách xử lý giao dịch phát sinh trong thời gian chuyển đổi và thời hạn cho phép quay lui. Nếu hệ thống mới đã nhận giao dịch mà hệ thống cũ không thể tiếp nhận lại, phương án quay lui có thể không khả thi như dự kiến.

Diễn tập cần mô phỏng các tình huống quan trọng, bao gồm lỗi tích hợp, sai lệch dữ liệu, hiệu năng không đạt và mất kết nối. Kết quả diễn tập phải được ghi lại cùng vấn đề, người xử lý và thời hạn khắc phục.

## 9. Quản trị legacy trong vòng đời sản phẩm

Không phải mọi hệ thống legacy đều thuộc một dự án thay thế riêng. Một số là thành phần nền của sản phẩm đang phục vụ khách hàng. Nhóm sản phẩm cần đưa rủi ro legacy vào kế hoạch phát triển, vận hành và hỗ trợ.

Các thực hành hữu ích gồm:

- Duy trì danh mục thành phần và phiên bản, bao gồm thư viện, hệ điều hành, nền tảng dữ liệu và dịch vụ bên ngoài.
- Theo dõi thời điểm hết hỗ trợ và lập kế hoạch nâng cấp trước khi phụ thuộc trở nên nghiêm trọng.
- Đưa nợ kỹ thuật và rủi ro bảo mật vào backlog sản phẩm với chủ sở hữu, mức ưu tiên và tiêu chí hoàn thành.
- Đặt yêu cầu bảo mật, quyền riêng tư và khả năng phục hồi cho tính năng mới ngay từ giai đoạn thiết kế.
- Duy trì kiểm thử hồi quy để thay đổi một thành phần không làm hỏng chức năng cũ.
- Có chính sách ngừng hỗ trợ phiên bản, thông báo khách hàng và lộ trình chuyển đổi hợp lý.
- Theo dõi lỗi, sự cố, hiệu năng, thời gian phục hồi và ngoại lệ bảo mật trong quá trình vận hành.

Quyết định giữ một thành phần cũ cần được xem xét định kỳ. Khi số người dùng, dữ liệu hoặc kết nối tăng, mức rủi ro có thể thay đổi dù phần mềm không thay đổi. Tương tự, một bản vá hoặc biện pháp cô lập có thể giảm rủi ro và cho phép tổ chức kéo dài thời gian chuyển đổi, nhưng cần ghi rõ thời hạn và điều kiện đánh giá lại.

## 10. Ví dụ: quản trị rủi ro của hệ thống ERP legacy

Một doanh nghiệp sử dụng hệ thống ERP đã triển khai hơn mười năm để quản lý đơn hàng, kho và công nợ. Máy chủ chạy nền tảng đã hết hỗ trợ. Một số báo cáo được tạo bằng tập lệnh riêng; nhóm vận hành chỉ còn hai người hiểu quy trình. ERP trao đổi dữ liệu với cổng bán hàng mới qua thư mục tệp dùng chung và xử lý một số giao dịch tài chính quan trọng.

### Bối cảnh và kịch bản

Nhóm dự án ghi nhận các yếu tố: ERP vẫn là hệ thống có thẩm quyền đối với công nợ; dữ liệu khách hàng và giao dịch được lưu trong cơ sở dữ liệu; máy chủ không thể nhận bản vá bảo mật mới; quyền truy cập quản trị chưa được rà soát gần đây; quy trình khôi phục chưa được diễn tập đầy đủ.

Một số kịch bản được ghi nhận:

| Mã | Kịch bản rủi ro | Tác động có thể xảy ra |
|---|---|---|
| L-01 | Do nền tảng hết hỗ trợ và có dịch vụ truy cập từ vùng mạng rộng, kẻ tấn công có thể khai thác lỗ hổng để chiếm quyền máy chủ ERP. | Lộ dữ liệu khách hàng, sửa đổi giao dịch hoặc gián đoạn xử lý đơn hàng. |
| L-02 | Do tài khoản quản trị cũ chưa được rà soát và dùng chung, người không còn nhiệm vụ có thể tiếp tục truy cập hoặc thao tác không truy vết được. | Thay đổi dữ liệu công nợ, khó điều tra và khó quy trách nhiệm. |
| L-03 | Do trao đổi dữ liệu qua thư mục dùng chung không có đối soát đầy đủ, tệp giao dịch có thể bị sửa, gửi trùng hoặc xử lý thiếu. | Sai lệch tồn kho, đơn hàng hoặc số liệu tài chính. |
| L-04 | Do kiến thức vận hành tập trung ở hai nhân sự, việc họ không sẵn sàng có thể làm chậm xử lý sự cố và khôi phục. | Kéo dài gián đoạn và tăng nguy cơ lỗi thao tác. |
| L-05 | Do chưa kiểm thử khôi phục với phiên bản phần mềm và dữ liệu hiện tại, doanh nghiệp có thể không khôi phục ERP trong thời gian yêu cầu. | Ngừng xử lý đơn hàng và đối soát công nợ trong thời gian dài. |

### Đánh giá và quyết định

Nhóm dùng ma trận 1–5 theo chính sách nội bộ. Với L-01, nhóm tạm đánh giá likelihood 4 và impact 5 vì nền tảng hết hỗ trợ, có đường tiếp cận mạng và xử lý dữ liệu quan trọng. Điểm 20 được xếp mức ưu tiên cao theo ngưỡng minh họa của doanh nghiệp. Điểm số đi kèm giả định và cần được cập nhật sau khi kiểm tra cấu hình mạng và lỗ hổng thực tế.

Doanh nghiệp chưa thể thay ERP ngay vì phải hoàn tất đối soát tài chính và kiểm thử hệ thống thay thế. Ban điều hành phê duyệt kế hoạch hai giai đoạn:

1. **Giảm rủi ro trong thời gian chuyển tiếp:** cô lập vùng mạng ERP, chỉ cho phép kết nối từ các điểm tích hợp được phê duyệt, dùng máy trung gian quản trị, rà soát tài khoản, thu hồi tài khoản không còn cần, tăng giám sát, kiểm tra bản sao lưu và diễn tập khôi phục.
2. **Thay thế có kiểm soát:** lập bản đồ dữ liệu, xác nhận nguồn dữ liệu có thẩm quyền, chuyển thử nhiều lần, đối soát giao dịch, kiểm thử quyền và tích hợp, diễn tập quay lui, đào tạo người dùng và đặt điều kiện ngừng ERP cũ.

Các biện pháp chuyển tiếp có thể giảm khả năng khai thác và giới hạn phạm vi ảnh hưởng, nhưng không xóa bỏ rủi ro do nền tảng hết hỗ trợ. Quyết định chấp nhận phần rủi ro còn lại cần ghi rõ người phê duyệt, thời hạn, KRI, phương án dự phòng và điều kiện dừng hoặc đẩy nhanh dự án.

### Bằng chứng trước khi ngừng hệ thống cũ

Trước khi tắt ERP, nhóm xác nhận số liệu công nợ và tồn kho đã đối soát; báo cáo cần lưu đã được chuyển; các hệ thống tích hợp đã chuyển sang nguồn mới; người dùng không còn truy cập; tài khoản dịch vụ, khóa và chứng thư đã được thu hồi; dữ liệu được lưu hoặc xóa theo chính sách; hợp đồng và giấy phép được xử lý; hồ sơ phê duyệt và kết quả kiểm thử được lưu lại.

## 11. Vai trò và trách nhiệm

Rủi ro legacy thường đi qua nhiều đơn vị. Cần chỉ định một người chịu trách nhiệm về rủi ro và phân công rõ ai cung cấp bằng chứng, ai triển khai kiểm soát và ai phê duyệt.

| Vai trò | Trách nhiệm |
|---|---|
| Risk owner | Chịu trách nhiệm theo dõi kịch bản, đề xuất xử lý và báo cáo mức rủi ro còn lại. |
| Chủ sở hữu nghiệp vụ | Xác định tác động, mức gián đoạn chấp nhận được và yêu cầu chức năng. |
| Chủ sở hữu hệ thống | Duy trì danh mục, cấu hình, vận hành, truy cập và kế hoạch khôi phục. |
| Kiến trúc sư và nhóm dự án | Thiết kế phương án chuyển đổi, kiểm thử, tích hợp và quay lui. |
| An toàn thông tin | Đánh giá mối đe dọa, lỗ hổng, kiểm soát, giám sát và bằng chứng bảo mật. |
| Quản lý dữ liệu | Xác định nguồn dữ liệu có thẩm quyền, chất lượng, lưu giữ và đối soát. |
| Mua sắm và quản lý nhà cung cấp | Theo dõi hợp đồng, hỗ trợ, giấy phép và phụ thuộc bên thứ ba. |
| Lãnh đạo hoặc hội đồng rủi ro | Phê duyệt ngoại lệ, nguồn lực và chấp nhận rủi ro vượt thẩm quyền nhóm. |

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng quyền phê duyệt và trách nhiệm thực hiện vẫn cần được phân biệt. Người chịu trách nhiệm về mục tiêu nghiệp vụ phải tham gia quyết định mức gián đoạn hoặc sai lệch dữ liệu có thể chấp nhận.

## 12. Chỉ số theo dõi rủi ro legacy

Chỉ số rủi ro chính (KRI) giúp phát hiện khi mức phơi nhiễm thay đổi. Chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất cập nhật, chủ sở hữu, ngưỡng cảnh báo và hành động khi vượt ngưỡng.

| KRI | Cách theo dõi | Hành động khi vượt ngưỡng |
|---|---|---|
| Tỷ lệ tài sản legacy đã kiểm kê | Số tài sản legacy có chủ sở hữu, phiên bản và phụ thuộc được ghi nhận trên tổng số tài sản đã phát hiện. | Bổ sung kiểm kê và xác minh các tài sản chưa rõ chủ sở hữu. |
| Số thành phần hết hỗ trợ còn phơi lộ | Đếm hệ điều hành, ứng dụng, thư viện hoặc thiết bị hết hỗ trợ có kết nối mạng hoặc xử lý dữ liệu quan trọng. | Rà soát đường tiếp cận, áp dụng kiểm soát bù trừ và cập nhật lộ trình thay thế. |
| Lỗ hổng nghiêm trọng quá hạn | Số lỗ hổng chưa khắc phục quá thời hạn xử lý được phê duyệt. | Đánh giá lại exposure, giới hạn truy cập hoặc xin quyết định ngoại lệ có thời hạn. |
| Tài khoản đặc quyền chưa rà soát | Số tài khoản không có chủ sở hữu hoặc chưa xác minh nhu cầu và quyền. | Thu hồi, khóa hoặc xác nhận lại trước thời hạn. |
| Kết quả kiểm thử khôi phục | Tỷ lệ lần diễn tập đạt RTO/RPO và phạm vi dữ liệu yêu cầu. | Lập kế hoạch khắc phục và diễn tập lại. |
| Phụ thuộc chưa được xử lý | Số giao diện, tác vụ hoặc nhà cung cấp chưa có phương án khi ngừng legacy. | Bổ sung vào kế hoạch chuyển đổi và chỉ định người xử lý. |
| Tiến độ xử lý ngoại lệ | Số ngoại lệ đã hết hạn hoặc chưa có người phê duyệt. | Escalate đến cấp có thẩm quyền và đánh giá lại việc tiếp tục vận hành. |

Không nên chỉ báo cáo số lượng hệ thống legacy. Một hệ thống hết hỗ trợ nhưng được cô lập, không chứa dữ liệu quan trọng và có phương án thay thế có thể khác đáng kể với hệ thống cùng tuổi đang kết nối rộng và xử lý giao dịch thiết yếu. KRI cần được đọc cùng bối cảnh, kịch bản và hiệu lực kiểm soát.

## 13. Quản lý ngoại lệ và chấp nhận rủi ro

Có thể có lý do chính đáng để tiếp tục sử dụng một hệ thống legacy trong thời gian giới hạn: hệ thống thay thế chưa sẵn sàng, dữ liệu chưa thể chuyển, thiết bị chuyên dụng chưa có phương án thay thế hoặc việc ngừng ngay sẽ gây gián đoạn nghiêm trọng. Khi đó, tổ chức cần quản lý ngoại lệ một cách có kiểm soát.

Một hồ sơ ngoại lệ nên ghi:

- Hệ thống, tài sản và kịch bản rủi ro liên quan.
- Lý do tiếp tục vận hành và mục tiêu nghiệp vụ cần bảo vệ.
- Mức rủi ro hiện tại, bằng chứng và giới hạn đánh giá.
- Kiểm soát bù trừ, người thực hiện và cách kiểm tra hiệu lực.
- Risk owner và người có thẩm quyền phê duyệt.
- Ngày bắt đầu, ngày hết hạn và điều kiện xem xét lại.
- Kế hoạch khắc phục hoặc thay thế, ngân sách và mốc tiến độ.
- KRI, ngưỡng cảnh báo và hành động nếu điều kiện xấu đi.

Chấp nhận rủi ro không có nghĩa chuyển trách nhiệm sang nhóm kỹ thuật. Người có thẩm quyền cần hiểu hậu quả, thời gian tiếp tục phơi nhiễm và các phương án khả thi. Ngoại lệ hết hạn phải được xem xét lại; không tự động gia hạn chỉ vì dự án thay thế chậm tiến độ.

## 14. Những sai lầm thường gặp

**Đồng nhất tuổi đời với mức rủi ro.** Hệ thống lâu năm có thể được kiểm soát tốt; hệ thống mới cũng có thể có cấu hình yếu. Đánh giá dựa trên kịch bản, phụ thuộc và bằng chứng.

**Chỉ kiểm kê máy chủ.** Tập lệnh, tài khoản dịch vụ, thiết bị, giao diện, bản sao dữ liệu và quy trình thủ công có thể tạo ra rủi ro đáng kể. Cần lập bản đồ toàn bộ phụ thuộc.

**Cho rằng không thể vá nghĩa là không thể giảm rủi ro.** Có thể hạn chế đường tiếp cận, phân đoạn, giám sát, giảm quyền và chuẩn bị phục hồi. Các biện pháp bù trừ cần được kiểm chứng và có thời hạn.

**Thay hệ thống mà không quản trị chuyển đổi.** Dự án có thể tạo ra sai lệch dữ liệu, lỗi tích hợp hoặc gián đoạn mới. Cần chuyển thử, đối soát, diễn tập và có kế hoạch quay lui.

**Chỉ tập trung vào ngày go-live.** Hệ thống cũ có thể vẫn còn tài khoản, kết nối, dữ liệu và tác vụ sau khi hệ thống mới hoạt động. Cần có tiêu chí ngừng và bằng chứng decommission.

**Dựa vào một nhân sự chủ chốt.** Kiến thức không được ghi lại làm tăng rủi ro vận hành. Cần tài liệu hóa, chuyển giao và kiểm tra người thay thế.

**Coi kế hoạch thay thế là kiểm soát hiện tại.** Rủi ro chỉ giảm khi biện pháp đã triển khai và được kiểm chứng. Trước đó, cần quản lý exposure hiện tại bằng kiểm soát đang hoạt động.

**Gia hạn ngoại lệ không giới hạn.** Mỗi ngoại lệ cần chủ sở hữu, thời hạn, điều kiện xem xét lại và kế hoạch xử lý cụ thể.

## 15. Checklist quản trị rủi ro hệ thống legacy

### Nhận diện và khảo sát

- [ ] Hệ thống, phiên bản, thành phần, chủ sở hữu và nhà cung cấp đã được kiểm kê.
- [ ] Trạng thái hỗ trợ và thời điểm hết hỗ trợ đã được xác minh.
- [ ] Dữ liệu, quy trình và dịch vụ phụ thuộc đã được xác định.
- [ ] Sơ đồ mạng, luồng dữ liệu, giao diện và tài khoản dịch vụ đã được rà soát.
- [ ] Tài liệu vận hành, khôi phục và kiến thức nhân sự đã được kiểm tra.

### Đánh giá và quyết định

- [ ] Kịch bản rủi ro được mô tả theo nguyên nhân, sự kiện và hậu quả.
- [ ] Likelihood và impact có căn cứ, giả định và kỳ đánh giá rõ ràng.
- [ ] Kiểm soát hiện tại được xác minh bằng bằng chứng.
- [ ] Mức rủi ro được so sánh với appetite và tolerance.
- [ ] Phương án retain, remediate, isolate, upgrade, replace hoặc retire đã được xem xét.
- [ ] Risk owner và người có thẩm quyền chấp nhận rủi ro đã được xác định.

### Dự án và chuyển đổi

- [ ] Yêu cầu bảo mật và quyền riêng tư được đưa vào thiết kế.
- [ ] Kế hoạch chuyển đổi dữ liệu, đối soát và kiểm thử đã được phê duyệt.
- [ ] Tích hợp, quyền truy cập và vận hành song song được quản lý.
- [ ] Kế hoạch quay lui và tính liên tục đã được diễn tập.
- [ ] Tiêu chí go-live và điều kiện chấp nhận rủi ro còn lại đã rõ.
- [ ] Đào tạo, bàn giao và hỗ trợ sau phát hành đã được chuẩn bị.

### Ngừng và giám sát

- [ ] Tài khoản, khóa, chứng thư, kết nối và tác vụ legacy đã được xử lý.
- [ ] Dữ liệu được lưu, chuyển hoặc xóa theo yêu cầu áp dụng.
- [ ] Bằng chứng ngừng hệ thống và xác nhận của chủ sở hữu được lưu.
- [ ] KRI, ngưỡng cảnh báo và người theo dõi đã được xác định.
- [ ] Ngoại lệ có thời hạn và được rà soát định kỳ.

## 16. Kết nối quản trị legacy với mục tiêu dài hạn

Rủi ro của hệ thống legacy thường phản ánh các quyết định tích lũy qua nhiều năm: lựa chọn kiến trúc, đầu tư, mua sắm, quản lý thay đổi và mức ưu tiên bảo trì. Vì vậy, giải quyết rủi ro không chỉ là xử lý một lỗ hổng hoặc thay một máy chủ. Tổ chức cần hiểu hệ thống hỗ trợ mục tiêu nào, rủi ro nào đang được chấp nhận và chi phí tiếp tục duy trì là bao nhiêu.

Một danh mục legacy được quản trị tốt sẽ cho biết hệ thống nào cần cô lập ngay, hệ thống nào có thể nâng cấp, hệ thống nào cần dự án thay thế và hệ thống nào nên ngừng. Quyết định được hỗ trợ bởi kịch bản rủi ro, bằng chứng kỹ thuật, tác động nghiệp vụ, kế hoạch chuyển đổi và người chịu trách nhiệm.

Khi rủi ro legacy được tích hợp vào quản trị dự án và sản phẩm, tổ chức có thể giảm bất ngờ trong chuyển đổi, bảo vệ dữ liệu và dịch vụ thiết yếu, sử dụng nguồn lực đúng ưu tiên và chứng minh cơ sở của các quyết định trước lãnh đạo, khách hàng và kiểm toán.
