# Quy trình đánh giá rủi ro (Risk Assessment Process)

Tổ chức không thể quản lý tốt rủi ro nếu chỉ lập danh sách các mối đe dọa hoặc ghi nhận những điểm yếu kỹ thuật. Một đánh giá có ích phải làm rõ mục tiêu nào có thể bị ảnh hưởng, kịch bản nào có thể xảy ra, khả năng và hậu quả ra sao, kiểm soát hiện tại tác động thế nào và ai cần quyết định hành động tiếp theo. **Quy trình đánh giá rủi ro (risk assessment process)** cung cấp cách làm có cấu trúc để chuyển những thông tin đó thành cơ sở ưu tiên và ra quyết định.

Trong an toàn thông tin, đánh giá rủi ro giúp tổ chức hiểu khả năng thông tin, hệ thống, dịch vụ hoặc hoạt động bị ảnh hưởng bởi sự cố như truy cập trái phép, mất dữ liệu, thay đổi sai lệch hay gián đoạn. Kết quả hỗ trợ lựa chọn biện pháp bảo vệ, phân bổ nguồn lực, chấp nhận rủi ro còn lại và giải trình với lãnh đạo, khách hàng, đối tác hoặc kiểm toán.

Trong module **SECURITY_GOVERNANCE_RISK**, quy trình này kết nối nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn cách ứng phó và theo dõi rủi ro còn lại. Một đánh giá tốt cần có phạm vi rõ, tiêu chí thống nhất, bằng chứng có thể kiểm tra, người chịu trách nhiệm và lịch xem xét lại.

## 1. Đánh giá rủi ro là gì?

**Rủi ro (risk)** là ảnh hưởng của sự không chắc chắn đối với mục tiêu. Trong quản trị an toàn thông tin, tổ chức thường tập trung vào những ảnh hưởng bất lợi như lộ thông tin, dữ liệu bị sửa trái phép, dịch vụ không sẵn sàng, mất khả năng truy vết hoặc vi phạm nghĩa vụ pháp lý và hợp đồng.

**Đánh giá rủi ro (risk assessment)** là quá trình tổng thể gồm nhận diện rủi ro, phân tích rủi ro và đánh giá rủi ro so với tiêu chí đã xác định. Quá trình này giúp tổ chức hiểu điều gì có thể xảy ra, vì sao, hậu quả có thể là gì, mức độ đáng quan tâm ra sao và cần ưu tiên xử lý thế nào.

Ba hoạt động cốt lõi có quan hệ nối tiếp:

| Hoạt động | Câu hỏi chính | Kết quả |
|---|---|---|
| Nhận diện rủi ro (risk identification) | Điều gì có thể xảy ra, với tài sản hoặc mục tiêu nào, do nguyên nhân nào? | Danh sách kịch bản rủi ro được mô tả đủ rõ |
| Phân tích rủi ro (risk analysis) | Khả năng xảy ra, hậu quả và hiệu lực kiểm soát hiện tại ra sao? | Hiểu biết về mức rủi ro và độ không chắc chắn |
| Đánh giá rủi ro (risk evaluation) | Mức rủi ro có thể chấp nhận không, cần ưu tiên hoặc chuyển cấp thế nào? | Quyết định giữ, xử lý, chuyển cấp hoặc phân tích thêm |

Trong thực tế, cụm từ “risk assessment” đôi khi được dùng để chỉ riêng ba hoạt động trên, đôi khi được dùng rộng hơn để nói về cả quy trình quản lý rủi ro. Để tránh nhầm lẫn, bài này dùng “đánh giá rủi ro” cho nhận diện, phân tích và đánh giá; “xử lý rủi ro” cho quyết định và triển khai biện pháp sau đó. Hai phần liên kết chặt chẽ trong chu trình quản trị.

Đánh giá rủi ro không nhằm dự đoán chính xác mọi sự cố. Mục tiêu là tạo ra nhận định đủ tin cậy để lựa chọn hành động phù hợp với mục tiêu, khẩu vị rủi ro và nguồn lực của tổ chức.

## 2. Phân biệt đánh giá rủi ro với các hoạt động liên quan

Một số hoạt động có thể cung cấp đầu vào cho đánh giá rủi ro nhưng không thay thế toàn bộ quy trình:

- **Quét lỗ hổng:** phát hiện điểm yếu kỹ thuật trong tài sản được quét. Kết quả cần được đặt trong bối cảnh tài sản, khả năng khai thác, kiểm soát và hậu quả để trở thành kịch bản rủi ro có ý nghĩa.
- **Kiểm thử xâm nhập:** kiểm tra khả năng khai thác một số điểm yếu trong phạm vi và thời điểm xác định. Kết quả không đại diện cho mọi mối đe dọa hoặc mọi điều kiện vận hành.
- **Phân tích tác động kinh doanh (BIA):** tập trung vào hậu quả của gián đoạn hoạt động theo thời gian và các phụ thuộc cần duy trì. BIA là đầu vào quan trọng cho việc đánh giá rủi ro sẵn sàng và phục hồi.
- **Đánh giá tuân thủ:** xác định mức độ đáp ứng yêu cầu pháp lý, hợp đồng hoặc chính sách. Một phát hiện không tuân thủ có thể là nguyên nhân, điều kiện hoặc hậu quả của rủi ro, nhưng cần phân tích thêm để hiểu ảnh hưởng đến mục tiêu.
- **Quản lý sự cố:** tập trung phát hiện, ứng phó và khôi phục khi sự kiện đã xảy ra. Thông tin sự cố là dữ liệu quan trọng để cập nhật đánh giá rủi ro.

Ví dụ, báo cáo quét cho thấy máy chủ có lỗ hổng nghiêm trọng. Thông tin đó chưa tự cho biết mức rủi ro của tổ chức. Cần xác định máy chủ chứa dữ liệu gì, có kết nối với mạng bên ngoài không, lỗ hổng có thể bị khai thác trong điều kiện thực tế không, kiểm soát nào đang bảo vệ hệ thống và hậu quả nếu bị xâm nhập.

## 3. Nguyên tắc của một quy trình đánh giá tốt

Quy trình cần được thiết kế để hỗ trợ quyết định, không chỉ tạo ra điểm số hoặc hồ sơ. Những nguyên tắc sau giúp kết quả hữu ích và có thể bảo vệ khi được xem xét lại:

- **Gắn với mục tiêu:** mọi rủi ro cần chỉ ra mục tiêu, dịch vụ, tài sản hoặc nghĩa vụ có thể bị ảnh hưởng.
- **Phù hợp bối cảnh:** phương pháp và mức chi tiết phải tương xứng với quy mô, mức độ quan trọng, loại dữ liệu và môi trường hoạt động.
- **Có sự tham gia đúng vai trò:** chủ sở hữu tài sản, chủ sở hữu rủi ro, người vận hành, chuyên gia an toàn thông tin và các bên liên quan cùng đóng góp thông tin.
- **Dựa trên bằng chứng:** sử dụng dữ liệu, hồ sơ, quan sát và nhận định chuyên môn có nguồn gốc rõ ràng; phân biệt dữ kiện với giả định.
- **Nhất quán nhưng không máy móc:** tiêu chí phải được định nghĩa để so sánh, đồng thời cho phép ghi nhận đặc thù của từng kịch bản.
- **Xem xét bất định:** nêu rõ giới hạn dữ liệu, giả định, phạm vi và mức tin cậy của kết quả.
- **Có thể hành động:** kết quả phải dẫn đến quyết định, người chịu trách nhiệm, thời hạn và cách theo dõi.
- **Được cập nhật:** đánh giá lại khi tài sản, hệ thống, nhà cung cấp, mối đe dọa hoặc mục tiêu thay đổi.

Không nên để điểm số tạo ra cảm giác chính xác giả tạo. Một kết quả “12/25” không có nhiều ý nghĩa nếu tổ chức chưa định nghĩa cách chấm, khoảng thời gian, tác động và giả định dùng để tính điểm.

## 4. Thiết lập bối cảnh, phạm vi và tiêu chí

Trước khi nhận diện kịch bản, cần xác định rõ đánh giá được thực hiện để hỗ trợ quyết định nào và giới hạn ở đâu. Nếu phạm vi không rõ, nhóm đánh giá có thể bỏ sót phụ thuộc quan trọng hoặc mở rộng đến mức không thể hoàn thành.

### Xác định mục tiêu và lý do đánh giá

Lý do có thể là:

- Đưa một hệ thống, ứng dụng hoặc dịch vụ mới vào vận hành.
- Thay đổi kiến trúc, tích hợp hệ thống hoặc chuyển dữ liệu lên đám mây.
- Đánh giá định kỳ một tài sản hoặc quy trình trọng yếu.
- Xem xét nhà cung cấp, đối tác hoặc hoạt động thuê ngoài.
- Phản hồi sự cố, phát hiện kiểm toán hoặc lỗ hổng mới.
- Đáp ứng yêu cầu pháp lý, hợp đồng hoặc quyết định của lãnh đạo.
- Xem xét ngoại lệ hoặc chấp nhận rủi ro còn lại.

Mục tiêu nên mô tả quyết định cần được hỗ trợ. Ví dụ: “Đánh giá rủi ro an toàn thông tin của cổng thanh toán trước khi mở rộng cho thị trường mới, nhằm xác định biện pháp cần hoàn thành trước ngày triển khai.”

### Xác định phạm vi

Phạm vi cần nêu:

- Đơn vị, dịch vụ, quy trình hoặc dự án được đánh giá.
- Tài sản, dữ liệu, hệ thống và môi trường liên quan.
- Địa điểm, vùng hạ tầng, nhà cung cấp và kết nối bên ngoài.
- Khoảng thời gian và trạng thái vận hành được xem xét.
- Ranh giới trách nhiệm giữa tổ chức và bên thứ ba.
- Những nội dung nằm ngoài phạm vi và lý do loại trừ.

Phạm vi không chỉ là danh sách máy chủ. Cần xem xét con người, quy trình, danh tính, thiết bị, dữ liệu, mạng, dịch vụ đám mây, nhà cung cấp và các thành phần hỗ trợ. Một ứng dụng có thể phụ thuộc vào dịch vụ định danh, cổng thanh toán, nền tảng ghi log hoặc hệ thống sao lưu; nếu bỏ qua các phụ thuộc này, kết quả sẽ thiếu bối cảnh.

### Hiểu bối cảnh nội bộ và bên ngoài

Bối cảnh nội bộ gồm mục tiêu, cấu trúc quản trị, văn hóa, chính sách, năng lực nhân sự, quy trình, công nghệ, ngân sách và mức chấp nhận rủi ro. Bối cảnh bên ngoài gồm yêu cầu pháp lý, hợp đồng, khách hàng, đối thủ, môi trường đe dọa, nhà cung cấp, điều kiện kinh tế và thay đổi công nghệ.

Các yếu tố này ảnh hưởng đến cả khả năng xảy ra và tác động. Một hệ thống xử lý dữ liệu nhạy cảm có thể có tác động cao dù số lượng bản ghi không lớn; một dịch vụ có thể ít bị tấn công trực tiếp nhưng vẫn có rủi ro đáng kể do phụ thuộc vào nhà cung cấp duy nhất.

### Xác định tiêu chí rủi ro

**Tiêu chí rủi ro (risk criteria)** là các điều kiện dùng để đánh giá mức độ đáng quan tâm và quyết định cách xử lý. Tiêu chí cần được thống nhất trước khi chấm điểm, có thể gồm:

- Thang đo khả năng xảy ra và khoảng thời gian tham chiếu.
- Thang đo tác động theo các khía cạnh liên quan.
- Cách xác định mức rủi ro và mức ưu tiên.
- Ngưỡng chấp nhận, ngưỡng cần phê duyệt hoặc chuyển cấp.
- Yêu cầu bắt buộc từ pháp luật, hợp đồng và chính sách.
- Mức độ bằng chứng cần có để kết luận kiểm soát hiệu quả.

Tiêu chí phải phản ánh **khẩu vị rủi ro (risk appetite)** và **ngưỡng dung sai/chấp nhận (risk tolerance)** do cấp có thẩm quyền xác định. Ví dụ, tổ chức có thể chấp nhận một mức gián đoạn nhất định đối với công cụ nội bộ nhưng không chấp nhận việc truy cập trái phép dữ liệu cá nhân nhạy cảm. Cần nêu rõ cách hiểu và cấp có thẩm quyền cho từng loại quyết định.

## 5. Nhận diện tài sản và mục tiêu cần bảo vệ

Tài sản là những gì có giá trị hoặc cần thiết cho hoạt động và mục tiêu của tổ chức. Trong an toàn thông tin, tài sản có thể là:

- Dữ liệu khách hàng, dữ liệu nhân sự, hồ sơ tài chính, sở hữu trí tuệ và thông tin xác thực.
- Ứng dụng, cơ sở dữ liệu, máy chủ, thiết bị đầu cuối và hạ tầng mạng.
- Tài khoản, khóa mã hóa, chứng thư, token và hệ thống quản lý danh tính.
- Quy trình kinh doanh, dịch vụ số, năng lực thanh toán và kênh hỗ trợ.
- Nhân sự chủ chốt, kiến thức vận hành và quan hệ với nhà cung cấp.

Mỗi tài sản quan trọng cần có chủ sở hữu hoặc người chịu trách nhiệm, mục đích sử dụng, mức phân loại, vị trí lưu trữ, người dùng, phụ thuộc và yêu cầu bảo vệ. Việc nhận diện tài sản giúp xác định hậu quả nếu tài sản bị lộ, bị thay đổi, mất hoặc không thể sử dụng.

Không phải tài sản nào cũng cần cùng mức bảo vệ. Tổ chức nên ưu tiên theo giá trị đối với mục tiêu, mức nhạy cảm, nghĩa vụ, khả năng thay thế và tác động nếu bị gián đoạn. Cần xem xét cả tài sản phụ thuộc: một dịch vụ có thể không chứa dữ liệu nhạy cảm nhưng là điểm kiểm soát truy cập của nhiều hệ thống trọng yếu.

## 6. Nhận diện kịch bản rủi ro

Nhận diện rủi ro là xác định điều gì có thể xảy ra, vì sao, ở đâu, với tài sản nào và ảnh hưởng mục tiêu nào. Kịch bản cần đủ cụ thể để phân tích, nhưng không cần mô tả chi tiết kỹ thuật đến mức biến thành một báo cáo điều tra lỗ hổng.

### Các thành phần của một kịch bản

Một kịch bản an toàn thông tin thường xem xét:

1. **Tài sản hoặc mục tiêu:** thông tin, hệ thống, dịch vụ hoặc hoạt động cần bảo vệ.
2. **Mối đe dọa (threat):** tác nhân hoặc sự kiện có thể gây hại, chẳng hạn kẻ tấn công, mã độc, lỗi con người, thiên tai hoặc sự cố nhà cung cấp.
3. **Điểm yếu hoặc điều kiện dễ bị tác động (vulnerability):** lỗ hổng kỹ thuật, quyền quá rộng, quy trình thiếu bước kiểm tra, phụ thuộc đơn lẻ hoặc thiếu năng lực phục hồi.
4. **Sự kiện rủi ro:** điều có thể xảy ra, chẳng hạn tài khoản bị chiếm, dữ liệu bị xuất trái phép, giao dịch bị sửa hoặc dịch vụ ngừng hoạt động.
5. **Hậu quả:** tác động đến bí mật, toàn vẹn, sẵn sàng, pháp lý, tài chính, khách hàng, uy tín hoặc mục tiêu khác.

Có thể dùng mẫu phát biểu:

> Do **[tác nhân hoặc điều kiện]**, **[sự kiện]** có thể xảy ra đối với **[tài sản/quy trình]**, dẫn đến **[hậu quả đối với mục tiêu]**.

Ví dụ: “Do tài khoản quản trị của nhà cung cấp chưa được bảo vệ bằng xác thực mạnh và quyền truy cập không được giới hạn theo thời gian, tài khoản có thể bị chiếm dụng để truy cập hệ thống quản lý khách hàng, dẫn đến việc dữ liệu cá nhân bị xem hoặc xuất trái phép.”

Phát biểu này giúp nhóm đánh giá nhận ra điều kiện có thể làm sự kiện xảy ra, tài sản chịu ảnh hưởng và hậu quả cần xem xét. Nhóm có thể tiếp tục phân tích khả năng khai thác, kiểm soát hiện có và mức độ ảnh hưởng.

### Nguồn nhận diện rủi ro

Thông tin có thể đến từ:

- Danh mục tài sản, sơ đồ kiến trúc, luồng dữ liệu và bản đồ phụ thuộc.
- Phỏng vấn chủ sở hữu tài sản, người vận hành, người dùng và chuyên gia.
- Báo cáo quét lỗ hổng, kiểm thử xâm nhập và rà soát cấu hình.
- Nhật ký, cảnh báo, sự cố, khiếu nại và bài học sau sự cố.
- Kết quả kiểm toán, tự đánh giá, đánh giá nhà cung cấp và kiểm tra tuân thủ.
- Thay đổi công nghệ, quy trình, nhân sự, thị trường và môi trường đe dọa.
- Kịch bản giả định hoặc diễn tập như mất điện, mã độc tống tiền, rò rỉ dữ liệu và gián đoạn nhà cung cấp.

Nên kết hợp góc nhìn từ trên xuống và từ dưới lên. Góc nhìn từ trên xuống bắt đầu bằng mục tiêu và hậu quả kinh doanh; góc nhìn từ dưới lên xem xét tài sản, điểm yếu, cấu hình và sự kiện kỹ thuật. Kết hợp hai hướng giúp tránh bỏ sót rủi ro kinh doanh hoặc tạo danh sách lỗ hổng không gắn với mục tiêu.

## 7. Phân tích khả năng xảy ra và tác động

Sau khi nhận diện kịch bản, nhóm đánh giá xác định mức độ rủi ro. Phân tích cần xem xét khả năng sự kiện xảy ra trong khoảng thời gian cụ thể và hậu quả nếu sự kiện xảy ra.

### Đánh giá khả năng xảy ra

Khả năng xảy ra có thể được đánh giá dựa trên:

- Mức độ phổ biến và năng lực của tác nhân đe dọa.
- Mức độ phơi nhiễm của tài sản và khả năng tiếp cận.
- Khả năng khai thác điểm yếu trong điều kiện thực tế.
- Lịch sử sự cố, dữ liệu ngành và thông tin tình báo phù hợp.
- Hiệu lực của kiểm soát phòng ngừa và khả năng phát hiện.
- Tần suất hoạt động, số lượng người dùng và mức độ thay đổi của hệ thống.

Thang định tính có thể sử dụng các mức hiếm, ít khả năng, có thể, nhiều khả năng và gần như chắc chắn. Mỗi mức cần có mô tả cụ thể và khoảng thời gian tham chiếu. “Có thể xảy ra trong một năm” và “có thể xảy ra trong mười năm” không nên được chấm như nhau.

Nếu có dữ liệu đáng tin cậy, tổ chức có thể sử dụng tần suất lịch sử hoặc mô hình định lượng. Tuy nhiên, sự kiện hiếm, thay đổi nhanh hoặc chưa từng xảy ra trong tổ chức thường có dữ liệu hạn chế. Không có sự cố trong quá khứ không chứng minh rằng khả năng xảy ra bằng không.

### Đánh giá tác động

Tác động cần được xem xét trên nhiều khía cạnh, tùy bối cảnh:

- **Vận hành:** thời gian gián đoạn, năng lực xử lý, mức độ ảnh hưởng đến dịch vụ và khả năng phục hồi.
- **Tài chính:** tổn thất trực tiếp, chi phí điều tra, khắc phục, bồi thường và doanh thu bị mất.
- **Pháp lý và tuân thủ:** vi phạm nghĩa vụ bảo vệ dữ liệu, báo cáo sự cố, hợp đồng hoặc yêu cầu ngành.
- **Khách hàng và đối tác:** ảnh hưởng đến quyền lợi, giao dịch, chất lượng dịch vụ và niềm tin.
- **Uy tín:** mức độ công khai, phạm vi ảnh hưởng và thời gian cần để khôi phục niềm tin.
- **Con người:** an toàn, quyền riêng tư và khả năng thực hiện công việc.
- **Chiến lược:** ảnh hưởng đến mục tiêu dài hạn, kế hoạch mở rộng hoặc khả năng cạnh tranh.

Không nên chỉ tính chi phí sửa chữa hệ thống. Một sự cố có thể gây tác động lớn vì dữ liệu nhạy cảm bị lộ, dù thời gian khôi phục kỹ thuật ngắn. Ngược lại, một sự cố kỹ thuật kéo dài có thể gây tổn thất vận hành nghiêm trọng dù không có dữ liệu bị tiết lộ.

### Xem xét kiểm soát hiện tại

Phân tích cần xác định các kiểm soát hiện có và mức độ chúng làm thay đổi khả năng hoặc tác động. Kiểm soát có thể là chính sách, quy trình, cấu hình kỹ thuật, phân tách nhiệm vụ, đào tạo, giám sát, sao lưu hoặc thỏa thuận nhà cung cấp.

Không nên giả định rằng kiểm soát có trong tài liệu thì chắc chắn hoạt động. Cần phân biệt:

- **Thiết kế:** kiểm soát có phù hợp để xử lý kịch bản không?
- **Triển khai:** kiểm soát đã được áp dụng đúng phạm vi chưa?
- **Vận hành:** kiểm soát có hoạt động đều đặn và được giám sát không?
- **Bằng chứng:** có dữ liệu hoặc hồ sơ chứng minh hiệu lực không?

Nếu kiểm soát không có bằng chứng hoặc chỉ bao phủ một phần tài sản, cần ghi rõ giả định và giới hạn. Một kiểm soát được thiết kế tốt nhưng không được vận hành có thể không làm giảm mức rủi ro như mong đợi.

## 8. Rủi ro vốn có, rủi ro hiện tại và rủi ro còn lại

Các thuật ngữ này giúp làm rõ mức rủi ro trước và sau khi xét đến kiểm soát. Tổ chức cần định nghĩa cách sử dụng nhất quán trong phương pháp của mình.

- **Rủi ro vốn có (inherent risk):** mức rủi ro của kịch bản trước khi tính đến tác động giảm thiểu của các kiểm soát.
- **Rủi ro hiện tại (current risk):** mức rủi ro trong điều kiện vận hành hiện tại, có xét đến những kiểm soát đang thực sự tồn tại và hoạt động. Một số tổ chức dùng thuật ngữ này thay cho rủi ro còn lại ở thời điểm đánh giá.
- **Rủi ro còn lại (residual risk):** mức rủi ro còn tồn tại sau khi đã tính đến các biện pháp kiểm soát hoặc xử lý được triển khai.

Ví dụ, rủi ro vốn có của việc tài khoản quản trị bị chiếm có thể cao do quyền truy cập rộng và tác động lớn. MFA, quản lý phiên, phân quyền tối thiểu và giám sát có thể làm giảm khả năng hoặc tác động. Phần rủi ro vẫn tồn tại sau các kiểm soát được đánh giá là rủi ro còn lại.

Không nên trừ một số điểm kiểm soát khỏi điểm rủi ro một cách tùy ý. Cần giải thích kiểm soát tác động đến thành phần nào của kịch bản, bằng chứng hiệu lực ra sao và còn những điều kiện nào chưa được kiểm soát.

## 9. Phương pháp định tính, bán định lượng và định lượng

Tổ chức có thể lựa chọn phương pháp theo mức độ quan trọng, độ phức tạp và dữ liệu sẵn có.

| Phương pháp | Cách thực hiện | Ưu điểm | Giới hạn |
|---|---|---|---|
| Định tính | Dùng mô tả như thấp, trung bình, cao hoặc hiếm, có thể, nhiều khả năng | Dễ trao đổi, phù hợp khi dữ liệu hạn chế | Phụ thuộc nhận định; cần định nghĩa thang đo rõ |
| Bán định lượng | Gán điểm cho khả năng và tác động, dùng ma trận hoặc quy tắc xếp hạng | Hỗ trợ so sánh và ưu tiên nhiều kịch bản | Điểm số có thể tạo cảm giác chính xác hơn dữ liệu thực tế |
| Định lượng | Ước tính tần suất và tổn thất bằng số liệu, mô hình hoặc phân tích xác suất | Có thể hỗ trợ quyết định chi phí và phân bổ nguồn lực | Đòi hỏi dữ liệu, giả định và năng lực mô hình; kết quả có thể rất nhạy với đầu vào |

### Ma trận khả năng và tác động

Một ma trận 5 × 5 có thể hỗ trợ xếp hạng. Ví dụ minh họa dưới đây dùng điểm 1 đến 5 cho khả năng và tác động; tổ chức phải tự định nghĩa tiêu chí, ngưỡng và cách xử lý.

| Khả năng \ Tác động | 1 – Không đáng kể | 2 – Nhỏ | 3 – Trung bình | 4 – Lớn | 5 – Nghiêm trọng |
|---|---:|---:|---:|---:|---:|
| 5 – Gần như chắc chắn | 5 | 10 | 15 | 20 | 25 |
| 4 – Nhiều khả năng | 4 | 8 | 12 | 16 | 20 |
| 3 – Có thể | 3 | 6 | 9 | 12 | 15 |
| 2 – Ít khả năng | 2 | 4 | 6 | 8 | 10 |
| 1 – Hiếm | 1 | 2 | 3 | 4 | 5 |

Nếu dùng tích điểm, tổ chức có thể xác định các dải thấp, trung bình, cao và nghiêm trọng. Tuy nhiên, cùng một điểm có thể hình thành từ tổ hợp khác nhau. Một rủi ro có tác động nghiêm trọng nhưng khả năng thấp vẫn có thể cần báo cáo cấp cao do nghĩa vụ pháp lý hoặc hậu quả không thể chấp nhận. Vì vậy, ma trận là công cụ hỗ trợ thảo luận, không phải quyết định tự động.

### Phương pháp định lượng

Trong trường hợp có dữ liệu, một mô hình đơn giản có thể ước tính tổn thất kỳ vọng:

\[
\text{Tổn thất kỳ vọng} = \text{Tần suất sự kiện dự kiến} \times \text{Tổn thất trung bình mỗi sự kiện}
\]

Ví dụ, nếu tổ chức ước tính một loại sự cố có thể xảy ra trung bình 0,2 lần mỗi năm và tổn thất trung bình là 500 triệu đồng mỗi lần, tổn thất kỳ vọng theo mô hình là 100 triệu đồng mỗi năm. Đây là giá trị kỳ vọng dựa trên giả định, không phải dự báo rằng mỗi năm chắc chắn mất đúng số tiền đó. Mô hình cần nêu nguồn dữ liệu, phạm vi, độ biến động và các tổn thất khó định lượng như uy tín hoặc quyền lợi khách hàng.

## 10. Đánh giá rủi ro so với tiêu chí và ưu tiên xử lý

Sau khi phân tích, nhóm đánh giá so sánh mức rủi ro với tiêu chí đã thống nhất. Mục tiêu là xác định rủi ro nào có thể được giữ lại, rủi ro nào cần xử lý, rủi ro nào cần chuyển cấp và rủi ro nào cần thêm thông tin.

Việc đánh giá cần xem xét:

- Mức rủi ro hiện tại hoặc rủi ro còn lại so với khẩu vị và ngưỡng chấp nhận.
- Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu bắt buộc có thể áp dụng.
- Tính cấp thiết và thời gian có thể xảy ra tác động.
- Mức độ không chắc chắn và chất lượng bằng chứng.
- Mối liên hệ hoặc phụ thuộc giữa các rủi ro.
- Khả năng chấp nhận, giảm thiểu hoặc chuyển giao trong thực tế.

Một rủi ro có điểm trung bình vẫn có thể cần ưu tiên nếu ảnh hưởng đến một nghĩa vụ pháp lý nghiêm ngặt hoặc dịch vụ thiết yếu. Một rủi ro có điểm cao nhưng đã có biện pháp xử lý đang triển khai cũng cần được theo dõi đến khi bằng chứng xác nhận mức rủi ro giảm.

Kết quả đánh giá cần ghi rõ quyết định và lý do. Nếu dữ liệu chưa đủ, có thể yêu cầu phân tích bổ sung, kiểm tra kỹ thuật hoặc ý kiến chuyên gia. Không nên tự động xếp rủi ro thấp chỉ vì thiếu thông tin.

## 11. Xử lý rủi ro sau đánh giá

Đánh giá tạo ra cơ sở cho quyết định xử lý. Các phương án thường gồm:

- **Tránh rủi ro:** dừng hoặc thay đổi hoạt động tạo ra rủi ro khi không thể đưa rủi ro về mức phù hợp hoặc lợi ích không đủ bù đắp.
- **Giảm thiểu rủi ro:** triển khai hoặc cải thiện kiểm soát để giảm khả năng xảy ra, mức tác động hoặc cả hai.
- **Chia sẻ/chuyển giao rủi ro:** phân bổ một phần tổn thất hoặc trách nhiệm qua hợp đồng, bảo hiểm hoặc thỏa thuận với bên khác. Việc này không tự động loại bỏ trách nhiệm của tổ chức.
- **Chấp nhận rủi ro:** giữ lại rủi ro sau khi người có thẩm quyền hiểu mức rủi ro còn lại, lý do và điều kiện theo dõi.

Một kế hoạch xử lý cần có:

1. Rủi ro và mục tiêu cần đạt.
2. Biện pháp hoặc thay đổi được lựa chọn.
3. Người chịu trách nhiệm và người phê duyệt.
4. Nguồn lực, phụ thuộc và thời hạn.
5. Tiêu chí hoàn thành và bằng chứng cần thu thập.
6. Mức rủi ro dự kiến sau xử lý và cách đánh giá lại.

Không phải mọi rủi ro đều được giảm bằng công nghệ. Một số trường hợp cần thay đổi quy trình, hợp đồng, quyền hạn, cách lưu trữ dữ liệu, cách vận hành hoặc dừng hoạt động. Biện pháp cần xử lý đúng nguyên nhân và có thể duy trì.

### Chấp nhận rủi ro

Chấp nhận rủi ro phải được thực hiện bởi người có thẩm quyền theo khẩu vị, ngưỡng và phân cấp đã phê duyệt. Hồ sơ chấp nhận cần nêu kịch bản, mức rủi ro còn lại, lý do, lựa chọn khác đã cân nhắc, người phê duyệt, thời hạn và điều kiện đánh giá lại. Chủ sở hữu rủi ro cần theo dõi các điều kiện và báo cáo khi bối cảnh thay đổi.

Chức năng an toàn thông tin hoặc quản trị rủi ro có thể tư vấn, thách thức giả định và theo dõi, nhưng không mặc nhiên thay người có thẩm quyền quyết định chấp nhận. Kiểm toán nội bộ đánh giá độc lập quy trình và bằng chứng, không nhận trách nhiệm quản lý rủi ro thay ban điều hành.

## 12. Giao tiếp, tham vấn và ghi nhận kết quả

Đánh giá rủi ro cần sự tham gia của người hiểu hoạt động và người có chuyên môn. Chủ sở hữu tài sản hiểu giá trị, dữ liệu và phụ thuộc; đội kỹ thuật hiểu kiến trúc và kiểm soát; pháp lý hiểu nghĩa vụ; quản trị rủi ro hỗ trợ phương pháp; lãnh đạo quyết định ưu tiên và chấp nhận trong phạm vi thẩm quyền.

Tham vấn cần diễn ra trong suốt quá trình, đặc biệt khi xác định phạm vi, tiêu chí, kịch bản và tác động. Khi các bên có nhận định khác nhau, cần ghi lại cơ sở, bằng chứng và người chịu trách nhiệm về quyết định cuối cùng. Sự bất đồng không nên bị che đi bằng cách lấy trung bình các điểm số.

### Hồ sơ đánh giá rủi ro

Một hồ sơ hoặc sổ đăng ký rủi ro (risk register) có thể chứa các trường sau:

| Trường | Nội dung |
|---|---|
| Mã rủi ro | Mã định danh duy nhất để theo dõi |
| Mục tiêu/tài sản | Hoạt động, dữ liệu, hệ thống hoặc nghĩa vụ bị ảnh hưởng |
| Phát biểu rủi ro | Nguyên nhân/điều kiện, sự kiện và hậu quả |
| Mối đe dọa và điểm yếu | Tác nhân, nguồn sự kiện và điều kiện dễ bị tác động |
| Kiểm soát hiện tại | Biện pháp đang tồn tại, phạm vi và bằng chứng hiệu lực |
| Khả năng và tác động | Mức đánh giá, khoảng thời gian và căn cứ |
| Mức rủi ro | Kết quả phân tích theo phương pháp đã thống nhất |
| Rủi ro vốn có/còn lại | Mức trước và sau khi xét kiểm soát hoặc xử lý |
| Chủ sở hữu rủi ro | Người chịu trách nhiệm theo dõi và đề xuất xử lý |
| Quyết định và hành động | Tránh, giảm thiểu, chia sẻ hoặc chấp nhận; kế hoạch tương ứng |
| Người phê duyệt | Cấp có thẩm quyền đối với quyết định hoặc ngoại lệ |
| Thời hạn và trạng thái | Mốc hoàn thành, trạng thái xử lý và ngày đánh giá lại |
| Bằng chứng và giả định | Nguồn dữ liệu, giới hạn, mức tin cậy và tài liệu liên quan |

Hồ sơ cần đủ rõ để người khác hiểu vì sao rủi ro được chấm ở mức đó và quyết định nào đã được đưa ra. Không nên chỉ lưu điểm số mà thiếu kịch bản, tác động, kiểm soát, chủ sở hữu và bằng chứng.

## 13. Giám sát và xem xét lại đánh giá

Rủi ro thay đổi theo thời gian. Một đánh giá có thể trở nên lỗi thời khi tài sản thay đổi, dữ liệu mới được thu thập, quyền truy cập mở rộng, nhà cung cấp thay đổi, lỗ hổng mới xuất hiện hoặc biện pháp kiểm soát không còn hoạt động.

Tổ chức cần xác định tần suất xem xét theo mức độ quan trọng và tốc độ thay đổi. Ngoài rà soát định kỳ, cần đánh giá lại khi có sự kiện kích hoạt như:

- Hệ thống, ứng dụng hoặc dịch vụ mới được đưa vào vận hành.
- Thay đổi lớn về kiến trúc, kết nối, dữ liệu hoặc quyền truy cập.
- Phát hiện lỗ hổng nghiêm trọng hoặc thay đổi môi trường đe dọa.
- Sự cố, dấu hiệu xâm nhập hoặc thất bại của kiểm soát.
- Nhà cung cấp trọng yếu thay đổi, gặp sự cố hoặc thay điều khoản dịch vụ.
- Yêu cầu pháp lý, hợp đồng hoặc khẩu vị rủi ro thay đổi.
- Biện pháp xử lý hoàn thành và cần xác minh mức rủi ro còn lại.

Chủ sở hữu rủi ro theo dõi chỉ số, sự kiện và hành động. Chức năng quản trị rủi ro tổng hợp xu hướng, rủi ro vượt ngưỡng và ngoại lệ quá hạn. Lãnh đạo xem xét thông tin để điều chỉnh ưu tiên, ngân sách hoặc quyết định chấp nhận. Kiểm toán nội bộ có thể đánh giá độc lập tính phù hợp của quy trình và độ tin cậy của hồ sơ.

## 14. Quy trình đánh giá rủi ro tổng thể

Quy trình có thể được tổ chức thành các bước liên kết như sau:

```mermaid
flowchart TD
    A[Thiết lập mục tiêu, bối cảnh, phạm vi và tiêu chí] --> B[Nhận diện tài sản và phụ thuộc]
    B --> C[Nhận diện kịch bản rủi ro]
    C --> D[Phân tích khả năng, tác động và kiểm soát]
    D --> E[Đánh giá so với khẩu vị và ngưỡng]
    E --> F{Mức rủi ro có chấp nhận được?}
    F -->|Có| G[Ghi nhận quyết định và điều kiện theo dõi]
    F -->|Không| H[Lập kế hoạch xử lý và phê duyệt]
    H --> I[Triển khai biện pháp]
    I --> J[Đánh giá rủi ro còn lại]
    J --> G
    G --> K[Giám sát, tham vấn và xem xét lại]
    K --> C
```

Giao tiếp, tham vấn và ghi nhận bằng chứng diễn ra xuyên suốt, không chỉ ở bước cuối. Khi thông tin mới làm thay đổi giả định, nhóm đánh giá có thể quay lại bước nhận diện hoặc phân tích. Nếu rủi ro vượt ngưỡng, vấn đề cần được chuyển đến đúng cấp thay vì chờ kỳ đánh giá kế tiếp.

## 15. Ví dụ thực hành: đánh giá rủi ro rò rỉ dữ liệu khách hàng

Giả sử một doanh nghiệp cung cấp dịch vụ trực tuyến lưu trữ thông tin định danh, địa chỉ liên hệ và lịch sử giao dịch của khách hàng. Một nhà cung cấp hỗ trợ kỹ thuật được cấp quyền truy cập từ xa vào môi trường vận hành.

### Bước 1: Xác định bối cảnh và phạm vi

Mục tiêu đánh giá là xác định điều kiện truy cập của nhà cung cấp có phù hợp trước khi gia hạn hợp đồng hay không. Phạm vi gồm hệ thống quản lý khách hàng, tài khoản hỗ trợ, kết nối từ xa, nhật ký truy cập, điều khoản hợp đồng và quy trình cấp/thu hồi quyền.

Tiêu chí được xác định theo mức độ nhạy cảm của dữ liệu, nghĩa vụ bảo vệ thông tin, khẩu vị rủi ro và yêu cầu kiểm soát truy cập của tổ chức. Truy cập trái phép vào dữ liệu khách hàng được xem là rủi ro cần chuyển cấp nếu vượt ngưỡng đã phê duyệt.

### Bước 2: Nhận diện kịch bản

Kịch bản được mô tả: “Do tài khoản hỗ trợ của nhà cung cấp có quyền truy cập rộng, sử dụng thông tin xác thực chưa được bảo vệ đầy đủ và không có giới hạn thời gian rõ ràng, tài khoản có thể bị chiếm hoặc sử dụng sai mục đích, dẫn đến việc dữ liệu khách hàng bị xem hoặc xuất trái phép.”

Tài sản liên quan là dữ liệu khách hàng, hệ thống quản lý khách hàng và khả năng cung cấp dịch vụ. Điều kiện dễ bị tác động gồm quyền rộng, xác thực chưa đủ mạnh và giám sát chưa đầy đủ.

### Bước 3: Phân tích

Nhóm đánh giá xem xét mức độ phơi nhiễm của tài khoản, phương thức xác thực, lịch sử truy cập, phạm vi quyền, cơ chế giám sát, điều khoản hợp đồng và khả năng phát hiện. Tác động được xem xét theo số lượng và độ nhạy cảm của dữ liệu, nghĩa vụ thông báo, chi phí điều tra, ảnh hưởng khách hàng và uy tín.

Giả sử tổ chức dùng thang định tính đã thống nhất và đánh giá khả năng ở mức “có thể”, tác động ở mức “nghiêm trọng”. Kiểm soát hiện tại chỉ có phê duyệt tài khoản và nhật ký đăng nhập cơ bản; chưa có MFA bắt buộc, quyền chưa giới hạn theo thời gian và cảnh báo chưa được theo dõi đầy đủ. Nhóm ghi rõ căn cứ và giới hạn dữ liệu để tránh coi nhận định này là số đo chính xác.

### Bước 4: Đánh giá và quyết định

Mức rủi ro được so sánh với ngưỡng đã phê duyệt. Vì tác động có thể nghiêm trọng và kiểm soát hiện tại chưa đủ, chủ sở hữu rủi ro đề xuất không duy trì quyền truy cập rộng theo cấu hình hiện tại. Tổ chức yêu cầu xác thực mạnh, tài khoản định danh riêng, quyền tối thiểu, phê duyệt theo từng yêu cầu hỗ trợ và giới hạn thời gian.

### Bước 5: Xử lý và đánh giá lại

Nhà cung cấp và đội vận hành triển khai thay đổi; chủ sở hữu tài sản xác nhận phạm vi quyền; an toàn thông tin kiểm tra cấu hình và cơ chế giám sát. Sau khi triển khai, nhóm đánh giá lại khả năng và tác động dựa trên bằng chứng mới. Rủi ro còn lại được ghi nhận và trình cấp có thẩm quyền chấp nhận nếu nằm trong giới hạn.

### Bước 6: Theo dõi

Tổ chức theo dõi số tài khoản bên thứ ba, tỷ lệ tài khoản áp dụng MFA, quyền quá hạn, thời gian thu hồi sau hỗ trợ, cảnh báo truy cập bất thường và kết quả rà soát. Khi hợp đồng thay đổi hoặc xuất hiện sự cố, đánh giá được mở lại.

Ví dụ cho thấy đánh giá rủi ro là quá trình kết nối tài sản, kịch bản, bằng chứng và quyết định. Việc triển khai kiểm soát chỉ hoàn thành một phần công việc; tổ chức vẫn cần xác minh hiệu lực và theo dõi rủi ro còn lại.

## 16. Những sai lầm thường gặp

- **Chỉ liệt kê mối đe dọa:** tên như “mã độc”, “tin tặc” hoặc “lỗi người dùng” chưa mô tả tài sản, sự kiện và hậu quả. Cần xây dựng kịch bản cụ thể.
- **Đồng nhất lỗ hổng với rủi ro:** lỗ hổng là một điều kiện có thể bị khai thác; mức rủi ro còn phụ thuộc phơi nhiễm, kiểm soát và tác động.
- **Đánh giá mà không có mục tiêu:** điểm số không gắn với hoạt động hoặc nghĩa vụ khiến tổ chức khó xác định mức độ quan trọng.
- **Dùng cùng một thang đo cho mọi tài sản:** tác động của dữ liệu cá nhân, dịch vụ thanh toán và công cụ nội bộ có thể rất khác nhau.
- **Chấm điểm chỉ dựa trên cảm nhận:** cần ghi rõ bằng chứng, giả định, người tham gia và mức độ không chắc chắn.
- **Cho rằng kiểm soát trên giấy đang hoạt động:** cần xác minh thiết kế, triển khai, vận hành và bằng chứng.
- **Không xem xét phụ thuộc bên ngoài:** nhà cung cấp, dịch vụ định danh, mạng và nền tảng dùng chung có thể tạo rủi ro tập trung.
- **Coi điểm tổng là quyết định tự động:** nghĩa vụ bắt buộc, tác động nghiêm trọng hoặc khẩu vị rủi ro có thể yêu cầu chuyển cấp dù điểm không cao.
- **Chấp nhận rủi ro không đúng thẩm quyền:** cần xác định chủ sở hữu rủi ro và cấp phê duyệt theo ngưỡng.
- **Không cập nhật sau thay đổi:** đánh giá cũ có thể không còn phản ánh kiến trúc, dữ liệu, kiểm soát hoặc môi trường đe dọa hiện tại.

## 17. Vai trò và trách nhiệm trong quy trình

Quy trình cần phân định ai cung cấp thông tin, ai đánh giá, ai quyết định và ai theo dõi. Một cách phân công phổ biến gồm:

| Vai trò | Trách nhiệm trong đánh giá rủi ro |
|---|---|
| Chủ sở hữu tài sản | Xác định giá trị, phân loại, yêu cầu bảo vệ và tác động nếu tài sản bị ảnh hưởng |
| Chủ sở hữu rủi ro | Chịu trách nhiệm về kịch bản rủi ro, đánh giá, đề xuất ứng phó và theo dõi rủi ro còn lại |
| Đơn vị vận hành | Cung cấp thông tin hệ thống, kiểm soát, sự cố và bằng chứng thực tế |
| Bộ phận an toàn thông tin | Hỗ trợ phương pháp, phân tích kỹ thuật, tư vấn kiểm soát và thách thức giả định |
| Chức năng quản trị rủi ro | Duy trì tiêu chí, hướng dẫn, tổng hợp và báo cáo hồ sơ rủi ro |
| Pháp lý/tuân thủ/quyền riêng tư | Làm rõ nghĩa vụ, tác động pháp lý và yêu cầu thông báo |
| Lãnh đạo hoặc cấp có thẩm quyền | Phê duyệt khẩu vị, ưu tiên nguồn lực và chấp nhận rủi ro trong phạm vi được giao |
| Kiểm toán nội bộ | Đánh giá độc lập thiết kế và hiệu quả của quy trình quản trị rủi ro |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng cần tránh để người đề xuất vừa tự phê duyệt vừa tự xác nhận hiệu quả kiểm soát trong tình huống có xung đột. Quyết định vượt thẩm quyền phải được chuyển cấp. Kiểm toán nội bộ không thay chủ sở hữu rủi ro thực hiện đánh giá hoặc quản lý hành động.

## 18. Bằng chứng và chỉ số theo dõi quy trình

Để quy trình có thể kiểm tra, tổ chức cần lưu hồ sơ về phạm vi, tiêu chí, người tham gia, kịch bản, phân tích, quyết định và hành động. Bằng chứng có thể gồm:

- Tài liệu xác định bối cảnh, phạm vi, mục tiêu và tiêu chí đánh giá.
- Danh mục tài sản, sơ đồ luồng dữ liệu và bản đồ phụ thuộc.
- Phát biểu rủi ro, giả định, nguồn dữ liệu và kết quả phân tích.
- Bằng chứng về kiểm soát hiện tại như cấu hình, nhật ký, kết quả kiểm tra và quy trình.
- Biên bản tham vấn, ý kiến khác biệt và phê duyệt.
- Sổ đăng ký rủi ro, quyết định xử lý và hồ sơ chấp nhận rủi ro.
- Kế hoạch hành động, người phụ trách, thời hạn và bằng chứng hoàn thành.
- Kết quả đánh giá lại, rủi ro còn lại và lịch sử thay đổi.

Một số chỉ số hỗ trợ theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản trọng yếu có đánh giá rủi ro còn hiệu lực | Độ bao phủ đánh giá đối với tài sản quan trọng |
| Tỷ lệ rủi ro có chủ sở hữu được chỉ định | Mức độ rõ ràng của trách nhiệm |
| Tỷ lệ đánh giá có đủ phạm vi, tiêu chí và bằng chứng | Chất lượng hồ sơ và khả năng kiểm tra |
| Số rủi ro vượt ngưỡng chưa có kế hoạch xử lý | Khoảng trống cần chuyển cấp và ưu tiên |
| Số quyết định chấp nhận rủi ro quá hạn xem xét | Rủi ro có thể đang được giữ lại mà không còn đủ căn cứ |
| Tỷ lệ hành động xử lý hoàn thành đúng hạn | Tiến độ xử lý các khoảng trống đã được phê duyệt |
| Tỷ lệ đánh giá được cập nhật sau sự kiện kích hoạt | Khả năng phản ánh thay đổi trong môi trường |
| Số phát hiện kiểm toán lặp lại liên quan đến đánh giá rủi ro | Dấu hiệu vấn đề quy trình chưa được xử lý tận gốc |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, chủ sở hữu và ngưỡng hành động. Tỷ lệ đánh giá cao không tự chứng minh rủi ro được quản lý tốt; cần xem xét chất lượng kịch bản, độ tin cậy của bằng chứng và việc xử lý rủi ro vượt ngưỡng.

## 19. Cách áp dụng quy trình trong thực tế

Khi tổ chức cần đánh giá một hệ thống, dịch vụ hoặc hoạt động, có thể sử dụng trình tự thực hành sau:

1. **Xác định quyết định cần hỗ trợ:** nêu lý do đánh giá và kết quả cần có.
2. **Chốt phạm vi và tiêu chí:** xác định mục tiêu, tài sản, hệ thống, thời gian, khẩu vị và ngưỡng rủi ro.
3. **Thu thập bối cảnh và bằng chứng:** phỏng vấn đúng vai trò, kiểm tra hồ sơ, dữ liệu kỹ thuật và phụ thuộc.
4. **Viết kịch bản rủi ro:** mô tả điều kiện, sự kiện, tài sản và hậu quả.
5. **Phân tích khả năng, tác động và kiểm soát:** ghi rõ thang đo, khoảng thời gian, giả định và độ tin cậy.
6. **Đánh giá và xếp ưu tiên:** so sánh với tiêu chí, xác định rủi ro vượt ngưỡng và nhu cầu chuyển cấp.
7. **Quyết định xử lý:** chọn cách ứng phó, người chịu trách nhiệm, nguồn lực và thời hạn.
8. **Ghi nhận và truyền đạt:** cập nhật sổ đăng ký rủi ro, quyết định, bằng chứng và ý kiến liên quan.
9. **Đánh giá rủi ro còn lại:** xác minh kiểm soát sau xử lý và trình cấp có thẩm quyền chấp nhận khi phù hợp.
10. **Giám sát và xem xét lại:** theo dõi chỉ số, sự kiện kích hoạt và thay đổi trong mục tiêu hoặc môi trường.

Một quy trình đánh giá rủi ro có giá trị khi người ra quyết định hiểu rõ điều gì có thể xảy ra, mức độ ảnh hưởng, cơ sở của nhận định và lựa chọn hành động. Khi tiêu chí nhất quán, trách nhiệm rõ ràng và bằng chứng được duy trì, tổ chức có thể ưu tiên nguồn lực theo rủi ro, theo dõi rủi ro còn lại và chứng minh quyết định quản trị một cách minh bạch.
