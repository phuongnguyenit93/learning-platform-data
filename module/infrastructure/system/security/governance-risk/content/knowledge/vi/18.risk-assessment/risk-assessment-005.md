# Xác định impact

## Mở đầu: cùng một sự kiện có thể gây ra nhiều mức tác động

Một công ty cung cấp dịch vụ trực tuyến phát hiện cơ sở dữ liệu khách hàng không thể truy cập. Trong giờ đầu, bộ phận vận hành chỉ thấy một dịch vụ bị gián đoạn. Sau khi điều tra, tổ chức nhận ra hệ thống này còn hỗ trợ thanh toán, chăm sóc khách hàng và đối soát với đối tác. Nếu dịch vụ ngừng trong thời gian dài, khách hàng không thể hoàn tất giao dịch, doanh thu bị ảnh hưởng, nhân viên phải xử lý thủ công, nghĩa vụ hợp đồng có thể bị vi phạm và niềm tin của khách hàng suy giảm. Tác động thực tế vì vậy rộng hơn nhiều so với lỗi kỹ thuật ban đầu.

Trong đánh giá rủi ro, **impact (tác động)** mô tả mức độ hậu quả đối với tài sản, con người, dịch vụ, mục tiêu và bên liên quan nếu một kịch bản rủi ro xảy ra. Xác định impact giúp tổ chức hiểu điều gì có thể bị tổn hại, nghiêm trọng đến đâu, trong phạm vi và khoảng thời gian nào. Đây là một đầu vào quan trọng để xác định mức rủi ro, so sánh với khẩu vị rủi ro và lựa chọn biện pháp ứng phó.

Trong module **SECURITY_GOVERNANCE_RISK**, đánh giá tác động kết nối việc nhận diện tài sản với quyết định quản trị: hệ thống nào cần ưu tiên bảo vệ, loại dữ liệu nào có hậu quả lớn nếu bị lộ hoặc thay đổi, dịch vụ nào cần khôi phục trước, ai có quyền chấp nhận rủi ro và cần bằng chứng gì để giải trình. Impact phải được xác định theo kịch bản cụ thể và mục tiêu của tổ chức, không chỉ dựa trên tên tài sản hoặc một điểm số chung.

## 1. Impact trong đánh giá rủi ro là gì?

Impact là mức độ hậu quả có thể phát sinh khi một sự kiện rủi ro xảy ra. Hậu quả có thể trực tiếp hoặc gián tiếp, tức thời hoặc kéo dài, chỉ ảnh hưởng một tài sản hoặc lan sang nhiều dịch vụ và bên liên quan.

Ví dụ, nếu một tài khoản quản trị bị chiếm đoạt, các hậu quả có thể gồm:

- Kẻ tấn công xem hoặc sao chép dữ liệu nhạy cảm.
- Cấu hình hệ thống bị thay đổi, làm dịch vụ ngừng hoạt động.
- Dữ liệu giao dịch bị sửa, khiến số liệu báo cáo sai.
- Tổ chức phải điều tra, khôi phục và thông báo theo nghĩa vụ áp dụng.
- Khách hàng mất niềm tin hoặc chấm dứt sử dụng dịch vụ.
- Nhân viên phải làm việc thủ công, làm tăng chi phí và thời gian xử lý.

Một đánh giá impact có chất lượng cần trả lời:

1. Tài sản, dịch vụ, quy trình, cá nhân hoặc mục tiêu nào bị ảnh hưởng?
2. Loại hậu quả nào có thể xảy ra: tài chính, hoạt động, dữ liệu, pháp lý, khách hàng, danh tiếng, an toàn hay chiến lược?
3. Mức độ ảnh hưởng trong từng chiều là bao nhiêu?
4. Phạm vi ảnh hưởng gồm bao nhiêu hệ thống, hồ sơ, người dùng, khách hàng hoặc địa điểm?
5. Hậu quả kéo dài bao lâu và có thể phục hồi đến mức nào?
6. Có phụ thuộc hoặc hiệu ứng dây chuyền nào làm hậu quả lan rộng không?
7. Căn cứ nào hỗ trợ đánh giá và điểm nào còn chưa chắc chắn?
8. Biện pháp hiện có có thể giới hạn hậu quả ra sao?

Impact không phải là xác suất sự kiện xảy ra. Một kịch bản có thể có khả năng xảy ra thấp nhưng hậu quả rất nghiêm trọng. Ngược lại, một sự kiện xảy ra thường xuyên có thể chỉ gây tác động nhỏ mỗi lần. Hai yếu tố này cần được đánh giá riêng trước khi kết hợp thành mức rủi ro theo phương pháp của tổ chức.

### Phân biệt impact, likelihood và risk

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Impact (tác động) | Nếu kịch bản xảy ra, hậu quả nghiêm trọng đến đâu? | Mất dịch vụ thanh toán trong 8 giờ làm ảnh hưởng giao dịch và khách hàng. |
| Likelihood (khả năng xảy ra) | Kịch bản có thể xảy ra thường xuyên hoặc dễ đến mức nào trong khoảng thời gian xác định? | Khả năng xảy ra được đánh giá dựa trên mức phơi nhiễm, mối đe dọa, điểm yếu và dữ liệu. |
| Risk (rủi ro) | Kết hợp khả năng và tác động theo phương pháp đánh giá để xác định mức rủi ro | Kịch bản có likelihood trung bình và impact rất cao có thể cần ưu tiên xử lý. |

Không nên giảm impact chỉ vì sự kiện khó xảy ra. Nếu hậu quả có thể rất lớn, thông tin đó vẫn cần được giữ nguyên để người ra quyết định thấy rõ kịch bản nghiêm trọng. Khả năng xảy ra sẽ được đánh giá ở phần riêng.

## 2. Xác định đối tượng và phạm vi bị tác động

Trước khi chấm điểm, cần xác định chính xác điều gì có thể bị ảnh hưởng. Một kịch bản mơ hồ như “hệ thống bị tấn công” không đủ để ước lượng hậu quả. Cần biết hệ thống nào, xử lý loại dữ liệu gì, phục vụ dịch vụ nào và phụ thuộc vào thành phần nào.

### 2.1. Bắt đầu từ tài sản và mục tiêu

Đối tượng đánh giá có thể là:

- **Thông tin và dữ liệu:** dữ liệu cá nhân, hồ sơ khách hàng, giao dịch, tài chính, mã nguồn, bí mật kinh doanh và dữ liệu vận hành.
- **Ứng dụng và nền tảng:** ứng dụng nghiệp vụ, cơ sở dữ liệu, API, dịch vụ định danh, nền tảng đám mây và hệ thống tích hợp.
- **Hạ tầng:** máy chủ, mạng, lưu trữ, thiết bị đầu cuối, thiết bị bảo mật và cơ sở vật lý.
- **Dịch vụ và quy trình:** thanh toán, bán hàng, chăm sóc khách hàng, sản xuất, báo cáo và quản lý nhân sự.
- **Con người và bên liên quan:** khách hàng, nhân viên, đối tác, nhà cung cấp và cộng đồng.
- **Mục tiêu tổ chức:** doanh thu, khả năng hoạt động, nghĩa vụ, chất lượng dịch vụ, niềm tin và mục tiêu chiến lược.

Tên tài sản không phải là mục tiêu cuối cùng của đánh giá. Cần truy từ tài sản đến dịch vụ và mục tiêu mà tài sản hỗ trợ. Một máy chủ có thể có giá trị phần cứng thấp nhưng lại hỗ trợ hệ thống định danh dùng chung cho toàn doanh nghiệp; tác động khi máy chủ đó mất khả năng hoạt động có thể rất lớn.

### 2.2. Xác định phạm vi ảnh hưởng

Phạm vi cần làm rõ:

- Số lượng hệ thống, thiết bị, địa điểm hoặc đơn vị liên quan.
- Số hồ sơ, bản ghi hoặc loại dữ liệu bị ảnh hưởng.
- Số khách hàng, nhân viên, đối tác hoặc người dùng có thể chịu hậu quả.
- Mức độ nhạy cảm và khả năng nhận diện cá nhân của dữ liệu.
- Các dịch vụ phụ thuộc và quy trình bị gián đoạn.
- Phạm vi địa lý và nhà cung cấp liên quan.
- Thời gian bắt đầu, thời gian phát hiện và thời gian dự kiến phục hồi.

Không nên chỉ dùng số lượng làm đại diện cho impact. Một hồ sơ chứa thông tin xác thực đặc quyền hoặc dữ liệu đặc biệt nhạy cảm có thể tạo hậu quả lớn hơn nhiều hồ sơ thông thường. Phạm vi cần được xem xét cùng mức độ nhạy cảm, khả năng lạm dụng và nghĩa vụ.

### 2.3. Phân tích phụ thuộc và hiệu ứng dây chuyền

Hậu quả thường lan qua các quan hệ phụ thuộc. Ví dụ:

\`\`\`mermaid
flowchart TD
    A[Sự cố nền tảng định danh] --> B[Người dùng không đăng nhập được]
    A --> C[Tài khoản dịch vụ không xác thực được]
    B --> D[CRM và cổng khách hàng gián đoạn]
    C --> E[Đồng bộ đơn hàng và thanh toán bị lỗi]
    D --> F[Chăm sóc khách hàng chậm]
    E --> G[Đối soát và giao dịch tồn đọng]
    F --> H[Ảnh hưởng khách hàng và chi phí vận hành]
    G --> H
\`\`\`

Khi đánh giá, cần xem xét chuỗi phụ thuộc vào danh tính, mạng, DNS, nhà cung cấp, dữ liệu, nhân sự chủ chốt và quy trình thủ công. Một hệ thống có thể không phải tài sản quan trọng nhất xét riêng lẻ nhưng lại là điểm phụ thuộc chung của nhiều dịch vụ.

## 3. Các chiều tác động cần xem xét

Một kịch bản có thể gây nhiều loại hậu quả. Tổ chức nên sử dụng các chiều phù hợp với hoạt động và nghĩa vụ của mình, thay vì ép mọi hậu quả vào một tiêu chí tài chính.

### 3.1. Tác động tài chính

Tác động tài chính gồm tổn thất trực tiếp và chi phí phát sinh:

- Mất doanh thu, giao dịch hoặc cơ hội kinh doanh.
- Chi phí điều tra, ứng phó, phục hồi và thuê chuyên gia.
- Chi phí thay thế thiết bị, phần mềm hoặc dịch vụ.
- Bồi thường, hoàn tiền, tín dụng dịch vụ hoặc hỗ trợ khách hàng.
- Chi phí pháp lý, tư vấn, kiểm toán và thông báo.
- Chi phí làm thêm, xử lý thủ công hoặc thuê nguồn lực tạm thời.
- Tiền phạt hoặc nghĩa vụ tài chính nếu có căn cứ áp dụng.

Khi ước lượng, cần xác định kỳ thời gian, đơn vị tiền tệ, nguồn dữ liệu và giả định. Không nên cộng trùng chi phí giữa các nhóm hoặc coi mọi mức phạt tiềm năng là chắc chắn sẽ xảy ra. Nếu chưa thể định lượng, ghi khoảng ước lượng hoặc mức định tính và nêu lý do.

### 3.2. Tác động hoạt động và dịch vụ

Chiều này đánh giá khả năng tổ chức tiếp tục cung cấp sản phẩm, dịch vụ hoặc thực hiện quy trình:

- Thời gian gián đoạn và mức độ suy giảm dịch vụ.
- Số lượng giao dịch, yêu cầu hoặc quy trình bị tồn đọng.
- Khả năng xử lý thủ công và giới hạn của phương án dự phòng.
- Mức độ ảnh hưởng đến các đơn vị hoặc địa điểm khác.
- Thời gian cần để khôi phục hoạt động bình thường.
- Ảnh hưởng đến các mốc giao hàng, thanh toán, sản xuất hoặc cam kết dịch vụ.

Thời gian gián đoạn cần được đánh giá theo thời điểm. Một giờ ngừng dịch vụ trong đêm có thể có tác động khác một giờ ngừng trong giờ cao điểm hoặc thời gian chốt sổ.

### 3.3. Tác động đến tính bảo mật, toàn vẹn và sẵn sàng

Ba thuộc tính cơ bản của an toàn thông tin giúp mô tả loại tổn hại:

| Thuộc tính | Câu hỏi | Ví dụ hậu quả |
| --- | --- | --- |
| Bảo mật (Confidentiality) | Thông tin có bị xem, tiết lộ hoặc sử dụng bởi người không được phép không? | Lộ dữ liệu khách hàng, bí mật kinh doanh hoặc thông tin xác thực. |
| Toàn vẹn (Integrity) | Thông tin hoặc hệ thống có bị sửa đổi, phá hủy hoặc làm sai lệch trái phép không? | Số dư, hồ sơ giao dịch hoặc cấu hình bị thay đổi sai. |
| Sẵn sàng (Availability) | Người có thẩm quyền có thể truy cập và sử dụng thông tin/dịch vụ khi cần không? | Dịch vụ thanh toán không hoạt động hoặc dữ liệu không thể truy xuất. |

Một kịch bản có thể ảnh hưởng đồng thời nhiều thuộc tính. Ví dụ, ransomware có thể làm mất khả năng truy cập dữ liệu (availability), phá hủy hoặc mã hóa dữ liệu (integrity/availability), đồng thời đánh cắp dữ liệu trước đó (confidentiality). Cần đánh giá riêng từng hậu quả.

### 3.4. Tác động đến quyền riêng tư và cá nhân

Khi dữ liệu cá nhân bị lộ, mất, sửa hoặc sử dụng sai mục đích, hậu quả có thể gồm:

- Cá nhân bị lừa đảo, mạo danh hoặc chiếm đoạt tài khoản.
- Tiết lộ thông tin riêng tư hoặc thông tin nhạy cảm.
- Phân biệt đối xử, tổn hại quyền lợi hoặc ảnh hưởng đến an toàn cá nhân.
- Mất khả năng kiểm soát dữ liệu hoặc mất niềm tin.
- Nghĩa vụ hỗ trợ, thông báo, điều tra và xử lý yêu cầu của chủ thể dữ liệu.

Impact cần xét loại dữ liệu, số người bị ảnh hưởng, khả năng nhận diện, mức độ nhạy cảm, khả năng kết hợp với nguồn khác và hậu quả có thể xảy ra với từng nhóm cá nhân. Số lượng hồ sơ không phải tiêu chí duy nhất.

### 3.5. Tác động pháp lý, quy định và hợp đồng

Sự kiện có thể làm tổ chức không đáp ứng yêu cầu pháp luật, quy định ngành, hợp đồng hoặc cam kết với khách hàng. Cần xác định:

- Nghĩa vụ nào áp dụng cho hoạt động và loại dữ liệu liên quan?
- Có thời hạn thông báo hoặc yêu cầu lưu giữ bằng chứng không?
- Có nguy cơ tranh chấp, khiếu nại, kiểm tra hoặc xử lý vi phạm không?
- Hợp đồng có quy định mức dịch vụ, bảo mật, bồi thường hoặc quyền kiểm toán không?
- Có nghĩa vụ với cơ quan quản lý, khách hàng hoặc đối tác không?

Đánh giá cần tham vấn pháp chế và tuân thủ. Không nên tự khẳng định một sự kiện chắc chắn vi phạm luật hoặc chắc chắn bị phạt nếu chưa có căn cứ về phạm vi, nghĩa vụ và tình tiết.

### 3.6. Tác động danh tiếng và niềm tin

Danh tiếng liên quan đến mức độ tin cậy của khách hàng, đối tác, nhân viên, nhà đầu tư và cộng đồng. Các yếu tố có thể gồm:

- Mức độ nhạy cảm của sự kiện và nhóm bên liên quan.
- Khả năng thông tin được công bố hoặc lan truyền.
- Tính minh bạch và tốc độ phản hồi của tổ chức.
- Lịch sử sự cố và khả năng tái diễn.
- Mức độ ảnh hưởng đến cam kết thương hiệu hoặc chất lượng dịch vụ.
- Khả năng khách hàng rời bỏ hoặc đối tác giảm hợp tác.

Danh tiếng khó định lượng trực tiếp. Có thể dùng chỉ báo như số khiếu nại, tỷ lệ khách hàng rời bỏ, phản hồi khảo sát hoặc mức độ ảnh hưởng truyền thông, nhưng cần nêu giả định và tránh quy kết nhân quả chỉ từ tương quan.

### 3.7. Tác động chiến lược

Một sự kiện có thể ảnh hưởng đến mục tiêu dài hạn, khả năng cạnh tranh, kế hoạch mở rộng, quan hệ đối tác hoặc năng lực cốt lõi. Ví dụ, mất quyền kiểm soát công nghệ quan trọng có thể làm chậm một chương trình chuyển đổi; lộ mã nguồn hoặc bí mật thiết kế có thể làm suy giảm lợi thế cạnh tranh.

Tác động chiến lược thường không xuất hiện ngay trong chi phí xử lý sự cố. Cần xem xét thời gian ảnh hưởng, khả năng phục hồi vị thế và các lựa chọn kinh doanh bị mất.

### 3.8. Tác động đến an toàn con người và môi trường

Đối với hệ thống điều khiển, thiết bị y tế, giao thông, năng lượng hoặc cơ sở vật lý, lỗi công nghệ và thông tin có thể ảnh hưởng trực tiếp đến sức khỏe, tính mạng hoặc môi trường. Tổ chức cần xem xét:

- Nguy cơ gây thương tích hoặc mất an toàn.
- Khả năng làm sai lệch dữ liệu hỗ trợ quyết định quan trọng.
- Mức độ ảnh hưởng đến môi trường hoặc cộng đồng.
- Khả năng cô lập, dừng an toàn và phục hồi.

Nếu có khả năng ảnh hưởng an toàn con người, chiều này cần được đánh giá riêng và có thể cần tiêu chí ưu tiên cao hơn các điểm số tổng hợp khác.

## 4. Xây dựng thang đo impact

Thang đo cần giúp nhiều người đánh giá nhất quán. Một thang 5 mức thường dễ áp dụng, nhưng tên gọi và ngưỡng phải được tổ chức định nghĩa theo quy mô, ngành và khẩu vị rủi ro.

### 4.1. Ví dụ thang tác động tổng quát

| Mức | Tên | Mô tả tổng quát |
| --- | --- | --- |
| 1 | Không đáng kể | Ảnh hưởng rất nhỏ, cục bộ, xử lý bằng hoạt động thường ngày; không ảnh hưởng đáng kể đến mục tiêu hoặc bên liên quan. |
| 2 | Nhỏ | Gián đoạn hoặc tổn thất giới hạn; đơn vị xử lý được trong thời gian ngắn bằng nguồn lực hiện có; nghĩa vụ chính vẫn được đáp ứng. |
| 3 | Trung bình | Ảnh hưởng rõ đến một quy trình hoặc nhóm khách hàng; cần phối hợp nhiều đơn vị, phát sinh chi phí hoặc tồn đọng; có thể cần báo cáo quản lý. |
| 4 | Lớn | Ảnh hưởng đáng kể đến dịch vụ trọng yếu, nhiều đơn vị hoặc nhóm khách hàng; cần điều phối cấp cao, có nguy cơ vi phạm cam kết hoặc nghĩa vụ. |
| 5 | Nghiêm trọng | Ảnh hưởng diện rộng hoặc kéo dài, đe dọa mục tiêu trọng yếu, quyền lợi nhiều người, an toàn con người hoặc khả năng tồn tại/hoạt động của tổ chức. |

Đây là mô tả khung. Nếu chỉ dùng các từ “nhỏ”, “trung bình” và “lớn” mà không có ví dụ hoặc ngưỡng, người đánh giá có thể cho điểm khác nhau. Tổ chức nên bổ sung tiêu chí định lượng và định tính cho từng chiều.

### 4.2. Ví dụ tiêu chí theo thời gian gián đoạn

| Mức impact | Thời gian gián đoạn dịch vụ tham khảo | Mô tả |
| --- | --- | --- |
| 1 | Dưới 15 phút | Không ảnh hưởng đáng kể đến người dùng hoặc được xử lý tự động. |
| 2 | Từ 15 phút đến dưới 1 giờ | Một nhóm nhỏ bị ảnh hưởng, có phương án thay thế đơn giản. |
| 3 | Từ 1 giờ đến dưới 4 giờ | Một quy trình nghiệp vụ bị suy giảm, cần phối hợp xử lý. |
| 4 | Từ 4 giờ đến dưới 1 ngày | Dịch vụ quan trọng bị gián đoạn, tồn đọng đáng kể hoặc vi phạm cam kết có thể xảy ra. |
| 5 | Từ 1 ngày trở lên | Dịch vụ trọng yếu bị gián đoạn kéo dài hoặc ảnh hưởng nghiêm trọng đến mục tiêu. |

Ngưỡng trên chỉ là ví dụ để minh họa cách cụ thể hóa thang đo. Một hệ thống thanh toán, dịch vụ y tế hoặc hệ thống thử nghiệm sẽ có mức chấp nhận gián đoạn khác nhau. Không nên áp dụng cùng một bảng thời gian cho mọi tài sản.

### 4.3. Ví dụ tiêu chí theo phạm vi dữ liệu

| Mức impact | Phạm vi dữ liệu tham khảo | Yếu tố cần xem xét |
| --- | --- | --- |
| 1 | Không có dữ liệu nhạy cảm hoặc chỉ dữ liệu thử nghiệm giả lập | Khả năng liên kết lại với cá nhân và mức phơi lộ thực tế. |
| 2 | Một số lượng nhỏ bản ghi nội bộ có độ nhạy thấp | Mục đích sử dụng và khả năng gây ảnh hưởng. |
| 3 | Một nhóm dữ liệu khách hàng hoặc nhân viên có thông tin nhận diện | Loại trường dữ liệu, nhóm cá nhân và khả năng lạm dụng. |
| 4 | Nhiều bản ghi hoặc dữ liệu nhạy cảm, thông tin xác thực, dữ liệu tài chính | Khả năng gây tổn hại, nghĩa vụ và phạm vi ảnh hưởng. |
| 5 | Dữ liệu diện rộng, dữ liệu đặc biệt nhạy cảm hoặc thông tin có thể gây nguy hiểm nghiêm trọng | Số người, mức nhạy cảm, hậu quả cá nhân và tác động toàn tổ chức. |

Không nên sử dụng một ngưỡng số bản ghi duy nhất để xếp mức cho mọi loại dữ liệu. Một số lượng nhỏ thông tin xác thực đặc quyền có thể gây tác động rất lớn; một tập dữ liệu lớn đã được ẩn danh đúng cách có thể có rủi ro khác.

### 4.4. Xây dựng tiêu chí theo bối cảnh

Để xây thang đo phù hợp, tổ chức nên:

1. Xác định mục tiêu, dịch vụ và tài sản cần bảo vệ.
2. Xác định các chiều tác động liên quan.
3. Thu thập ví dụ sự cố, yêu cầu dịch vụ, nghĩa vụ và dữ liệu tổn thất.
4. Đặt mô tả cho từng mức theo từng chiều.
5. Xác định ngưỡng thời gian, phạm vi, chi phí hoặc mức ảnh hưởng khi có dữ liệu phù hợp.
6. Thử nghiệm trên các kịch bản thực tế và so sánh kết quả giữa người đánh giá.
7. Điều chỉnh định nghĩa, phê duyệt và công bố phương pháp.
8. Rà soát khi mô hình kinh doanh, dữ liệu hoặc nghĩa vụ thay đổi.

## 5. Đánh giá định tính và định lượng

Tổ chức có thể đánh giá impact bằng nhận định định tính, số liệu định lượng hoặc kết hợp cả hai.

### 5.1. Đánh giá định tính

Đánh giá định tính sử dụng mô tả và thang mức để xếp hậu quả. Phương pháp này hữu ích khi dữ liệu tổn thất chưa đầy đủ, kịch bản khó định lượng hoặc cần đánh giá nhiều chiều.

Ưu điểm:

- Dễ triển khai và giải thích.
- Có thể xét tác động phi tài chính như quyền riêng tư, danh tiếng và an toàn.
- Phù hợp với kịch bản mới hoặc ít dữ liệu lịch sử.

Hạn chế:

- Dễ chịu ảnh hưởng bởi nhận định chủ quan.
- Các đơn vị có thể hiểu mức “lớn” khác nhau.
- Khó so sánh nếu định nghĩa và ví dụ không thống nhất.

Để tăng độ nhất quán, cần dùng mô tả có tiêu chí, ví dụ tham chiếu, hướng dẫn về bằng chứng và quy trình rà soát các đánh giá khác biệt.

### 5.2. Đánh giá định lượng

Đánh giá định lượng sử dụng dữ liệu và mô hình để ước lượng hậu quả bằng con số, khoảng giá trị hoặc thời gian. Ví dụ:

- Doanh thu bị mất trong mỗi giờ dịch vụ ngừng.
- Chi phí khôi phục và điều tra.
- Số giao dịch tồn đọng.
- Số hồ sơ hoặc cá nhân bị ảnh hưởng.
- Thời gian cần để khôi phục hoạt động.
- Chi phí thay thế, thuê dịch vụ hoặc làm thêm.
- Tổn thất dự kiến theo một kịch bản cụ thể.

Ví dụ, nếu dịch vụ tạo doanh thu trung bình 120 triệu đồng mỗi giờ và bị gián đoạn 3 giờ, doanh thu gộp có nguy cơ bị ảnh hưởng là 360 triệu đồng. Đây chưa phải tổng tổn thất ròng: có thể có giao dịch được xử lý bù sau khi khôi phục, đồng thời còn chi phí hỗ trợ, hoàn tiền và phục hồi. Cần tách số liệu quan sát được, ước lượng và giả định.

Ưu điểm của định lượng là hỗ trợ so sánh chi phí, lập ngân sách và phân tích phương án. Hạn chế là phụ thuộc dữ liệu, mô hình và giả định; những tác động như niềm tin, quyền riêng tư hoặc an toàn con người có thể không thể chuyển thành tiền một cách đáng tin cậy.

### 5.3. Ước lượng theo khoảng và độ không chắc chắn

Khi không thể xác định một giá trị chính xác, có thể sử dụng khoảng thấp – cơ sở – cao:

| Kịch bản | Chi phí xử lý trực tiếp ước lượng | Giả định |
| --- | ---: | --- |
| Thấp | 200–300 triệu đồng | Phạm vi ảnh hưởng nhỏ, khôi phục nhanh, không cần thay thế lớn |
| Cơ sở | 300–600 triệu đồng | Cần điều tra, hỗ trợ khách hàng và làm thêm |
| Cao | 600 triệu–1 tỷ đồng | Gián đoạn kéo dài, cần phục hồi mở rộng và tư vấn bên ngoài |

Các giá trị trên chỉ minh họa cách biểu diễn khoảng, không phải mức tham chiếu của ngành. Báo cáo cần ghi nguồn dữ liệu, kỳ giá, phạm vi chi phí và những yếu tố chưa biết. Không nên dùng giá trị trung bình của khoảng nếu không có cơ sở xác suất.

## 6. Đánh giá impact theo kịch bản

Impact cần gắn với một kịch bản rủi ro có cấu trúc. Kịch bản mô tả nguyên nhân hoặc điều kiện, sự kiện, tài sản và hậu quả. Nếu chỉ chấm impact cho tên một rủi ro chung, người đánh giá có thể đang hình dung những hậu quả khác nhau.

### 6.1. Cấu trúc kịch bản

Có thể dùng mẫu:

**Do [nguyên nhân/điều kiện], [sự kiện] có thể xảy ra đối với [tài sản/dịch vụ], dẫn đến [hậu quả cụ thể] trong [phạm vi/thời gian].**

Ví dụ:

> Do tài khoản quản trị đám mây chưa được bảo vệ bằng xác thực mạnh và nhật ký chưa được giám sát tập trung, kẻ tấn công có thể chiếm quyền quản trị, truy cập kho dữ liệu khách hàng và làm gián đoạn ứng dụng bán hàng, dẫn đến lộ dữ liệu, giao dịch tồn đọng và chi phí phục hồi.

Kịch bản này xác định được tài khoản, nền tảng, dữ liệu, dịch vụ và các chiều hậu quả. Nhóm đánh giá có thể ước lượng impact riêng cho lộ dữ liệu, gián đoạn và chi phí.

### 6.2. Chọn kịch bản hợp lý

Kịch bản cần đủ cụ thể để đánh giá và đủ thực tế để hỗ trợ quyết định. Cần tránh hai cực:

- Kịch bản quá nhẹ, bỏ qua phụ thuộc hoặc hậu quả có thể xảy ra.
- Kịch bản cực đoan không có căn cứ, gộp nhiều giả định hiếm gặp và tạo ra con số không hữu ích.

Nên xem xét một kịch bản nghiêm trọng nhưng hợp lý (severe but plausible) khi đánh giá các dịch vụ trọng yếu. Kịch bản này cần có cơ sở từ kiến trúc, mối đe dọa, điểm yếu, sự cố tương tự hoặc phân tích chuyên môn. Với một số lĩnh vực, tổ chức có thể cần thêm kịch bản cực đoan để kiểm tra sức chịu đựng, nhưng phải phân biệt rõ mục đích stress test với đánh giá rủi ro thông thường.

### 6.3. Xác định khoảng thời gian

Impact phụ thuộc thời gian. Một sự kiện có thể gây hậu quả nhỏ trong vài phút nhưng rất lớn nếu kéo dài một ngày. Cần xác định:

- Khoảng thời gian từ khi xảy ra đến khi phát hiện.
- Thời gian trước khi hậu quả bắt đầu tăng đáng kể.
- Thời gian gián đoạn hoặc mất kiểm soát.
- Thời gian cần để khôi phục dịch vụ và dữ liệu.
- Thời gian cần để xử lý tồn đọng và trở lại hoạt động bình thường.

RTO (Recovery Time Objective) là mục tiêu thời gian khôi phục; RPO (Recovery Point Objective) là mục tiêu điểm khôi phục dữ liệu. Hai chỉ tiêu này hỗ trợ hiểu hậu quả của gián đoạn và mất dữ liệu, nhưng không thay thế toàn bộ đánh giá impact.

### 6.4. Xét cả hậu quả trực tiếp và gián tiếp

Hậu quả trực tiếp xuất hiện ngay từ sự kiện, như mất quyền truy cập hoặc lộ dữ liệu. Hậu quả gián tiếp có thể xuất hiện sau đó, như khiếu nại, điều tra, mất khách hàng, chậm giao hàng hoặc chi phí tái thiết.

Ví dụ, lỗi hệ thống thanh toán trực tiếp làm giao dịch thất bại; hậu quả gián tiếp có thể là đơn hàng bị hủy, khách hàng chuyển sang đối thủ và nhân viên phải đối soát thủ công. Cần tránh cộng trùng cùng một khoản tổn thất ở nhiều nhóm.

## 7. Kết hợp nhiều chiều tác động

Một kịch bản có thể có điểm tài chính trung bình nhưng tác động quyền riêng tư rất cao. Nếu lấy trung bình các chiều, kết quả tổng hợp có thể che khuất hậu quả nghiêm trọng.

### 7.1. Hồ sơ impact theo từng chiều

Nên ghi riêng từng chiều trước khi đưa ra kết luận tổng thể:

| Chiều | Điểm minh họa | Căn cứ |
| --- | ---: | --- |
| Tài chính | 3 - Trung bình | Chi phí ứng phó và doanh thu bị ảnh hưởng ở mức có thể quản lý |
| Hoạt động | 4 - Lớn | Dịch vụ trọng yếu gián đoạn trong nhiều giờ |
| Bảo mật dữ liệu | 5 - Nghiêm trọng | Có khả năng lộ dữ liệu nhạy cảm trên diện rộng |
| Quyền riêng tư | 5 - Nghiêm trọng | Nhiều cá nhân có thể chịu rủi ro lạm dụng thông tin |
| Pháp lý/tuân thủ | 4 - Lớn | Có thể phát sinh nghĩa vụ thông báo và điều tra |
| Danh tiếng | 4 - Lớn | Niềm tin khách hàng có thể suy giảm đáng kể |

Đây là điểm minh họa. Cách tổng hợp cần theo phương pháp tổ chức đã phê duyệt.

### 7.2. Chọn quy tắc tổng hợp

Một số cách tổ chức có thể sử dụng:

- **Mức cao nhất (maximum):** lấy chiều có impact cao nhất làm mức tổng thể. Cách này dễ bảo đảm hậu quả nghiêm trọng không bị che khuất.
- **Quy tắc ưu tiên:** áp dụng ngưỡng bắt buộc cho một số chiều như an toàn con người, dữ liệu đặc biệt nhạy cảm hoặc dịch vụ trọng yếu.
- **Điểm tổng hợp có trọng số:** dùng trọng số được phê duyệt để phản ánh mức quan trọng của từng chiều, nhưng vẫn cần ngưỡng chặn cho hậu quả nghiêm trọng.
- **Báo cáo đa chiều không gộp:** giữ nguyên điểm theo từng chiều và để người quyết định xem toàn bộ hồ sơ.

Không có một quy tắc phù hợp cho mọi tổ chức. Nếu sử dụng điểm trung bình hoặc trọng số, cần giải thích lý do, cách xác định trọng số và trường hợp nào không được phép bù trừ giữa các chiều.

### 7.3. Tránh bù trừ hậu quả nghiêm trọng

Ví dụ, một kịch bản có tác động tài chính mức 2, hoạt động mức 2, nhưng an toàn con người mức 5. Nếu lấy trung bình, impact tổng thể có thể bị kéo xuống. Tổ chức cần quy định rằng một chiều vượt ngưỡng nghiêm trọng sẽ kích hoạt mức đánh giá hoặc báo cáo tương ứng, dù các chiều khác thấp.

Tương tự, tác động quyền riêng tư hoặc nghĩa vụ pháp lý có thể cần được báo cáo riêng thay vì quy đổi hoàn toàn sang chi phí. Quy tắc này giúp người phê duyệt thấy các hậu quả không thể bù trừ bằng lợi ích tài chính.

## 8. Impact vốn có và impact còn lại

Trong một số phương pháp, tổ chức phân biệt impact vốn có và impact còn lại để hiểu kiểm soát có thể làm giảm hậu quả như thế nào.

**Impact vốn có (inherent impact)** là mức hậu quả của kịch bản nếu chưa xét đến hiệu lực của các kiểm soát được thiết kế để hạn chế tác động. Nó phản ánh mức độ nghiêm trọng tiềm tàng của kịch bản trong bối cảnh tài sản và mục tiêu.

**Impact còn lại (residual impact)** là mức hậu quả dự kiến sau khi xét đến các kiểm soát có khả năng giới hạn phạm vi hoặc mức độ tổn hại, chẳng hạn phân đoạn hệ thống, bản sao lưu độc lập, mã hóa, cơ chế khôi phục hoặc quy trình ứng phó.

Không phải kiểm soát nào cũng làm giảm impact. Một kiểm soát có thể chủ yếu giảm likelihood, chẳng hạn MFA làm khó việc chiếm đoạt tài khoản. Một kiểm soát khác có thể giảm impact, chẳng hạn sao lưu độc lập giúp giới hạn thời gian mất dịch vụ. Nhiều kiểm soát ảnh hưởng đến cả hai yếu tố.

Khi xác định impact còn lại, cần kiểm tra:

- Kiểm soát có thực sự giới hạn hậu quả trong kịch bản không?
- Phạm vi và mức độ bao phủ có đầy đủ không?
- Kiểm soát đã được kiểm thử và vận hành hiệu quả chưa?
- Có phụ thuộc chung khiến nhiều kiểm soát cùng thất bại không?
- Kết quả phục hồi có đạt mục tiêu đã phê duyệt không?

Không được giảm impact chỉ vì tổ chức đã mua một công cụ hoặc viết một quy trình. Cần bằng chứng cho thấy kiểm soát có khả năng và thực sự giới hạn hậu quả. Nếu chưa có bằng chứng, phải ghi rõ giả định và độ không chắc chắn.

### Ví dụ kiểm soát làm giảm impact

Một dịch vụ bị mã hóa dữ liệu có thể gây gián đoạn dài nếu bản sao lưu trực tuyến cùng miền quản trị cũng bị ảnh hưởng. Khi tổ chức có bản sao lưu bất biến, tách biệt quyền quản trị và đã kiểm thử khôi phục, thời gian và phạm vi mất dữ liệu có thể giảm. Kiểm soát này không nhất thiết làm giảm khả năng bị tấn công, nhưng có thể giảm hậu quả khi sự kiện xảy ra.

## 9. Phân biệt impact assessment với Business Impact Analysis

Đánh giá tác động trong quản lý rủi ro và phân tích tác động kinh doanh (Business Impact Analysis — BIA) có liên quan nhưng có mục đích khác nhau.

| Nội dung | Impact trong risk assessment | BIA |
| --- | --- | --- |
| Câu hỏi chính | Nếu kịch bản rủi ro xảy ra, hậu quả là gì và nghiêm trọng đến đâu? | Nếu hoạt động bị gián đoạn, hoạt động nào quan trọng, hậu quả tăng theo thời gian ra sao và cần khôi phục khi nào? |
| Điểm xuất phát | Kịch bản rủi ro cụ thể | Sản phẩm, dịch vụ, quy trình và hoạt động |
| Trọng tâm | Hậu quả của một sự kiện hoặc kịch bản | Mức độ quan trọng, phụ thuộc và nhu cầu liên tục/khôi phục |
| Đầu ra | Mức impact theo chiều, giả định và căn cứ | Ưu tiên khôi phục, RTO, RPO, nguồn lực và phụ thuộc |
| Cách sử dụng | Xếp mức rủi ro và chọn phương án ứng phó | Thiết kế kế hoạch liên tục và phục hồi |

BIA có thể cung cấp dữ liệu rất hữu ích cho đánh giá impact, đặc biệt về thời gian gián đoạn, quy trình trọng yếu, phụ thuộc và mức tồn đọng. Tuy nhiên, impact của một rủi ro an toàn thông tin còn có thể bao gồm lộ dữ liệu, sửa đổi trái phép, quyền riêng tư, gian lận hoặc nghĩa vụ mà BIA tập trung vào gián đoạn có thể chưa bao phủ đầy đủ.

## 10. Quy trình xác định impact

Một quy trình thực hành có thể gồm các bước sau:

1. **Xác nhận kịch bản:** mô tả nguyên nhân, sự kiện, tài sản và hậu quả có thể xảy ra.
2. **Xác định mục tiêu và bên liên quan:** làm rõ dịch vụ, dữ liệu, cá nhân, đối tác và nghĩa vụ bị ảnh hưởng.
3. **Xác định phạm vi:** số lượng hệ thống, hồ sơ, người dùng, địa điểm và phụ thuộc.
4. **Chọn chiều tác động:** tài chính, hoạt động, dữ liệu, quyền riêng tư, pháp lý, danh tiếng, chiến lược và an toàn.
5. **Ước lượng mức độ:** sử dụng tiêu chí định tính, dữ liệu định lượng hoặc kết hợp.
6. **Xác định thời gian:** xem xét thời điểm, thời lượng, tốc độ tăng hậu quả và khả năng phục hồi.
7. **Phân tích phụ thuộc:** xác định hiệu ứng dây chuyền, tác động tích lũy và các điểm lỗi chung.
8. **Xét kiểm soát:** đánh giá kiểm soát nào làm giảm khả năng, kiểm soát nào giới hạn hậu quả.
9. **Tổng hợp impact:** áp dụng quy tắc tổng hợp hoặc giữ hồ sơ đa chiều theo phương pháp.
10. **Ghi giả định và độ tin cậy:** nêu dữ liệu đã xác minh, ước lượng và thông tin còn thiếu.
11. **Rà soát với chủ sở hữu:** chủ sở hữu tài sản, quy trình, dữ liệu và rủi ro xác nhận phạm vi, tác động.
12. **Cập nhật hồ sơ:** ghi kết quả vào sổ đăng ký rủi ro và chuyển sang bước kết hợp với likelihood, so sánh khẩu vị và lựa chọn ứng phó.

### Câu hỏi hướng dẫn khi đánh giá

| Chủ đề | Câu hỏi |
| --- | --- |
| Tài sản | Tài sản hoặc dịch vụ nào bị ảnh hưởng? Có phải tài sản trọng yếu không? |
| Dữ liệu | Dữ liệu nào có thể bị lộ, sửa, mất hoặc không thể truy cập? |
| Phạm vi | Bao nhiêu hồ sơ, người dùng, khách hàng, hệ thống hoặc địa điểm có thể bị ảnh hưởng? |
| Thời gian | Hậu quả tăng nhanh thế nào nếu sự kiện kéo dài? |
| Phụ thuộc | Dịch vụ nào khác phụ thuộc vào thành phần này? |
| Khách hàng | Khách hàng có bị mất quyền truy cập, thiệt hại hoặc phải thay đổi hành vi không? |
| Nghĩa vụ | Có yêu cầu pháp lý, quy định, hợp đồng hoặc thông báo nào bị ảnh hưởng không? |
| Phục hồi | Có thể khôi phục dữ liệu và dịch vụ trong giới hạn nào? |
| Kiểm soát | Biện pháp hiện có giới hạn hậu quả thực tế đến đâu? |
| Bằng chứng | Dữ liệu nào hỗ trợ điểm đánh giá và điều gì vẫn chưa biết? |

## 11. Ghi nhận impact trong hồ sơ rủi ro

Một bản ghi impact cần đủ thông tin để người khác hiểu và kiểm tra cách đánh giá. Các trường nên có:

| Trường | Nội dung |
| --- | --- |
| Risk ID và tên rủi ro | Mã và mô tả kịch bản |
| Tài sản/dịch vụ | Hệ thống, dữ liệu, quy trình hoặc mục tiêu liên quan |
| Kịch bản | Nguyên nhân, sự kiện và hậu quả |
| Phạm vi | Số lượng, nhóm bị ảnh hưởng, địa điểm và phụ thuộc |
| Chiều tác động | Tài chính, hoạt động, bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, pháp lý, danh tiếng, chiến lược, an toàn |
| Mức từng chiều | Điểm và mô tả tương ứng |
| Impact tổng thể | Kết quả theo quy tắc tổng hợp được phê duyệt |
| Thời gian | Thời lượng gián đoạn, thời gian phục hồi và kỳ đánh giá |
| Kiểm soát liên quan | Kiểm soát làm giảm likelihood hoặc impact |
| Impact vốn có/còn lại | Mức trước và sau khi xét kiểm soát, nếu phương pháp yêu cầu |
| Căn cứ | Dữ liệu, báo cáo, BIA, hợp đồng, thử nghiệm và ý kiến chuyên môn |
| Giả định/độ tin cậy | Điều đã xác minh, điều ước lượng và điểm chưa chắc chắn |
| Người xác nhận | Chủ sở hữu tài sản, dịch vụ, dữ liệu hoặc rủi ro |
| Ngày đánh giá | Ngày và phiên bản phương pháp sử dụng |

### Ví dụ bản ghi impact

**Risk ID:** RA-018  
**Kịch bản:** Do bản sao lưu dữ liệu giao dịch không được tách khỏi miền quản trị chính, sự kiện mã hóa trái phép có thể làm mất khả năng truy cập cả hệ thống sản xuất và bản sao lưu, dẫn đến gián đoạn dịch vụ thanh toán và mất dữ liệu giao dịch.

| Chiều | Đánh giá | Căn cứ minh họa |
| --- | --- | --- |
| Hoạt động | 5 - Nghiêm trọng | Dịch vụ thanh toán có thể ngừng quá thời gian gián đoạn chấp nhận được |
| Toàn vẹn/sẵn sàng dữ liệu | 5 - Nghiêm trọng | Có nguy cơ không khôi phục được dữ liệu giao dịch mới nhất |
| Tài chính | 4 - Lớn | Mất doanh thu, chi phí khôi phục và xử lý tồn đọng |
| Khách hàng | 4 - Lớn | Khách hàng không hoàn tất giao dịch và cần hỗ trợ |
| Pháp lý/hợp đồng | 3 - Trung bình | Cần đánh giá cam kết dịch vụ và nghĩa vụ áp dụng |
| Danh tiếng | 4 - Lớn | Có thể làm giảm niềm tin nếu gián đoạn kéo dài |

**Quy tắc tổng hợp:** áp dụng mức cao nhất cho các chiều trọng yếu; không dùng trung bình để hạ mức tác động hoạt động và dữ liệu.  
**Giả định:** chưa có bản sao lưu độc lập được kiểm thử; phạm vi giao dịch và thời gian phục hồi cần xác minh.  
**Hành động đánh giá tiếp:** kiểm tra kiến trúc sao lưu, kết quả diễn tập và phụ thuộc khôi phục.

Các điểm số và nội dung chỉ minh họa cách ghi hồ sơ. Trong thực tế cần dùng tiêu chí, dữ liệu và thẩm quyền đã được tổ chức phê duyệt.

## 12. Bằng chứng và nguồn dữ liệu

Impact không nên chỉ dựa vào cảm nhận của một người đánh giá. Có thể thu thập bằng chứng từ:

- Danh mục tài sản, phân loại dữ liệu và sơ đồ kiến trúc.
- Sơ đồ luồng dữ liệu, tích hợp và phụ thuộc dịch vụ.
- BIA, RTO, RPO và kế hoạch liên tục kinh doanh.
- Dữ liệu giao dịch, doanh thu, chi phí và số liệu vận hành.
- Hồ sơ sự cố, tổn thất, khiếu nại và kết quả điều tra.
- Hợp đồng, SLA, yêu cầu pháp lý và nghĩa vụ thông báo.
- Báo cáo thử nghiệm khôi phục, kiểm thử bảo mật và kiểm tra kiểm soát.
- Khảo sát, phản hồi khách hàng và dữ liệu chất lượng dịch vụ.
- Ý kiến của chủ sở hữu dữ liệu, quy trình, dịch vụ, pháp chế và chuyên gia liên quan.

### Đánh giá chất lượng bằng chứng

Khi sử dụng một nguồn, cần kiểm tra:

- **Tính liên quan:** dữ liệu có đúng với kịch bản và tài sản đang đánh giá không?
- **Tính đầy đủ:** phạm vi dữ liệu có bỏ sót bản sao, đơn vị hoặc nhóm người dùng không?
- **Tính mới:** dữ liệu có phản ánh cấu hình, hoạt động và nghĩa vụ hiện tại không?
- **Tính tin cậy:** nguồn có được xác minh, có thể truy xuất và có người chịu trách nhiệm không?
- **Tính đại diện:** số liệu mẫu có đại diện cho toàn bộ phạm vi hay chỉ một phần?
- **Khả năng so sánh:** kỳ đo, định nghĩa và đơn vị có nhất quán không?

Nếu dữ liệu chưa đầy đủ, cần ghi rõ giới hạn và mức độ tin cậy. Không nên tạo cảm giác chính xác giả bằng cách đưa ra một điểm số có nhiều chữ số trong khi dữ liệu chỉ là ước lượng sơ bộ.

## 13. Tổng hợp, so sánh và sử dụng kết quả impact

Sau khi xác định impact, tổ chức kết hợp với likelihood theo phương pháp đã phê duyệt để xếp mức rủi ro. Kết quả giúp:

- So sánh với khẩu vị và ngưỡng chấp nhận.
- Xác định rủi ro cần báo cáo lên cấp quản trị.
- Ưu tiên kiểm soát, đầu tư và nguồn lực.
- Chọn phương án giảm thiểu, tránh, chuyển giao/chia sẻ hoặc chấp nhận.
- Xác định yêu cầu phục hồi và thứ tự ưu tiên dịch vụ.
- Đặt chỉ số theo dõi và điều kiện đánh giá lại.

Ví dụ, hai rủi ro có likelihood tương tự nhưng impact khác nhau có thể cần mức ưu tiên khác nhau. Rủi ro mất dữ liệu của hệ thống thử nghiệm có thể được xử lý theo cách khác với rủi ro mất dữ liệu giao dịch của hệ thống trọng yếu.

Không nên sử dụng điểm impact như một quyết định tự động. Người có thẩm quyền cần xem xét kịch bản, bằng chứng, nghĩa vụ bắt buộc, độ không chắc chắn, khả năng kiểm soát và các chiều tác động không thể quy đổi thành một điểm duy nhất.

### Ngưỡng impact và cơ chế báo cáo

Tổ chức có thể đặt ngưỡng để kích hoạt:

- Báo cáo ngay cho chủ sở hữu rủi ro hoặc quản lý dịch vụ.
- Chuyển cấp đến CISO, ban điều hành hoặc ủy ban rủi ro.
- Kích hoạt quy trình ứng phó sự cố hoặc liên tục kinh doanh.
- Yêu cầu đánh giá tác động quyền riêng tư hoặc pháp lý.
- Tạm dừng hoạt động hoặc hạn chế kết nối trong điều kiện xác định.
- Trình quyết định về nguồn lực, ngoại lệ hoặc chấp nhận rủi ro.

Ngưỡng cần được phê duyệt, truyền đạt và liên kết với thẩm quyền. Một impact nghiêm trọng có thể cần báo cáo dù likelihood thấp hoặc điểm rủi ro tổng thể chưa vượt ngưỡng.

## 14. Tình huống thực tế: xác định impact khi dữ liệu khách hàng bị lộ

Một nhóm giám sát phát hiện một tệp dữ liệu khách hàng được chia sẻ qua liên kết có thể truy cập bởi người ngoài tổ chức. Tệp chứa tên, thông tin liên hệ, lịch sử giao dịch và một số trường nhận diện. Chưa xác định được có bao nhiêu người đã tải tệp.

**Bước 1 — Xác nhận kịch bản.** Nhóm ứng phó xác định nguồn tệp, quyền chia sẻ, thời gian liên kết tồn tại, loại dữ liệu, hệ thống lưu trữ và nhóm người có thể truy cập. Liên kết được thu hồi và bằng chứng được bảo toàn theo quy trình.

**Bước 2 — Xác định phạm vi.** Chủ sở hữu dữ liệu đối chiếu số bản ghi, thời gian chia sẻ, nhật ký truy cập và các bản sao. Nếu nhật ký không đầy đủ, cần ghi rõ số người có thể bị ảnh hưởng là ước lượng, không khẳng định đó là số người đã tải.

**Bước 3 — Đánh giá chiều quyền riêng tư.** Xem xét loại trường dữ liệu, khả năng nhận diện, khả năng kết hợp với nguồn khác và hậu quả có thể xảy ra với cá nhân. Nếu dữ liệu có thể hỗ trợ mạo danh hoặc lừa đảo, impact cần phản ánh khả năng gây tổn hại đó.

**Bước 4 — Đánh giá chiều hoạt động và tài chính.** Ước lượng chi phí điều tra, hỗ trợ khách hàng, thu hồi chia sẻ, tư vấn và khắc phục quy trình. Xem xét nguồn lực cần để rà soát nhật ký và thông báo.

**Bước 5 — Đánh giá pháp lý và hợp đồng.** Pháp chế/tuân thủ xác định nghĩa vụ thông báo, thời hạn, cơ quan hoặc bên cần nhận thông tin theo quy định áp dụng. Không tự suy đoán nghĩa vụ khi chưa xác minh phạm vi.

**Bước 6 — Đánh giá danh tiếng và niềm tin.** Xem xét nhóm khách hàng, mức nhạy cảm, khả năng lan truyền, phản hồi và lịch sử sự cố. Ghi rõ các yếu tố chưa chắc chắn.

**Bước 7 — Tổng hợp impact.** Các chiều được ghi riêng. Nếu quyền riêng tư hoặc pháp lý đạt ngưỡng nghiêm trọng, quy tắc tổ chức có thể yêu cầu chuyển cấp ngay cả khi chi phí trực tiếp thấp.

**Bước 8 — Theo dõi và cập nhật.** Khi nhật ký hoặc điều tra cung cấp thêm dữ liệu, phạm vi và impact được cập nhật. Hồ sơ lưu phiên bản đánh giá, căn cứ thay đổi và người xác nhận.

Tình huống cho thấy đánh giá impact cần phân biệt số bản ghi trong tệp, số người có khả năng truy cập và số người thực tế bị truy cập. Ba con số này có ý nghĩa khác nhau và cần được báo cáo chính xác.

## 15. Những sai lầm thường gặp khi xác định impact

- **Đồng nhất impact với likelihood.** Kịch bản khó xảy ra vẫn có thể gây hậu quả rất nghiêm trọng.
- **Chỉ đánh giá thiệt hại tài chính.** Quyền riêng tư, hoạt động, nghĩa vụ, danh tiếng và an toàn có thể quan trọng hơn chi phí trực tiếp.
- **Chấm điểm theo tên tài sản.** Cần đánh giá kịch bản và mục tiêu chịu ảnh hưởng, không chỉ dựa vào nhãn “hệ thống trọng yếu”.
- **Không xác định phạm vi và thời gian.** Thiếu số lượng, thời lượng và phụ thuộc làm điểm impact thiếu căn cứ.
- **Bỏ qua hậu quả dây chuyền.** Sự cố một thành phần có thể ảnh hưởng nhiều dịch vụ phụ thuộc.
- **Lấy trung bình làm mất hậu quả nghiêm trọng.** Một chiều tác động rất cao có thể bị che khuất bởi các chiều thấp.
- **Dùng con số chính xác giả.** Ước lượng cần có khoảng, giả định và độ tin cậy.
- **Giảm impact vì kiểm soát tồn tại trên giấy.** Chỉ giảm khi có căn cứ rằng kiểm soát giới hạn hậu quả thực tế.
- **Coi BIA thay thế toàn bộ impact assessment.** BIA hỗ trợ phân tích gián đoạn nhưng không bao phủ mọi hậu quả an toàn thông tin.
- **Không cập nhật khi có dữ liệu mới.** Impact ban đầu có thể thay đổi sau điều tra, xác minh phạm vi hoặc thay đổi phụ thuộc.
- **Không ghi căn cứ và người xác nhận.** Điểm số không thể giải trình hoặc kiểm toán.
- **Để điểm số quyết định thay con người.** Quyết định cần xem xét nghĩa vụ, khẩu vị, bất định và thẩm quyền.

## 16. Tự kiểm tra chất lượng đánh giá impact

Khi xem xét một đánh giá tác động, hãy tự hỏi:

1. Kịch bản rủi ro đã nêu rõ nguyên nhân, sự kiện, tài sản và hậu quả chưa?
2. Đối tượng, phạm vi và mục tiêu bị ảnh hưởng đã được xác định chưa?
3. Có xem xét đầy đủ các chiều tài chính, hoạt động, dữ liệu, quyền riêng tư, pháp lý, danh tiếng, chiến lược và an toàn không?
4. Phạm vi ảnh hưởng, thời lượng và tốc độ tăng hậu quả có được đánh giá không?
5. Các phụ thuộc và hiệu ứng dây chuyền có được xem xét không?
6. Impact có được đánh giá riêng với likelihood không?
7. Thang đo có tiêu chí rõ và phù hợp với bối cảnh tài sản/dịch vụ không?
8. Dữ liệu, giả định, khoảng ước lượng và độ tin cậy có được ghi nhận không?
9. Quy tắc tổng hợp có tránh che khuất hậu quả nghiêm trọng không?
10. Kiểm soát nào làm giảm impact có bằng chứng về hiệu lực không?
11. Chủ sở hữu tài sản, dữ liệu, dịch vụ và rủi ro đã xác nhận đánh giá chưa?
12. Kết quả có được liên kết với khẩu vị rủi ro, phương án ứng phó và cơ chế báo cáo không?

Nếu chưa trả lời rõ, cần bổ sung dữ liệu hoặc nêu giới hạn đánh giá trước khi dùng kết quả làm căn cứ cho quyết định quan trọng.

## Kết luận

Xác định impact là bước đánh giá mức độ hậu quả nếu một kịch bản rủi ro xảy ra. Đánh giá cần bắt đầu từ tài sản, dịch vụ và mục tiêu bị ảnh hưởng, sau đó xem xét nhiều chiều như tài chính, hoạt động, bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, pháp lý, danh tiếng, chiến lược và an toàn con người. Phạm vi, thời gian, phụ thuộc, hậu quả trực tiếp và gián tiếp đều ảnh hưởng đến mức độ tác động.

Một kết quả đáng tin cậy cần tách impact khỏi likelihood, sử dụng thang đo có tiêu chí, ghi bằng chứng và giả định, đánh giá hiệu lực của kiểm soát và tránh để điểm tổng hợp che khuất hậu quả nghiêm trọng. Khi được liên kết với khẩu vị rủi ro, thẩm quyền và phương án ứng phó, impact giúp tổ chức ưu tiên bảo vệ tài sản, duy trì dịch vụ và giải trình quyết định dựa trên căn cứ rõ ràng.
