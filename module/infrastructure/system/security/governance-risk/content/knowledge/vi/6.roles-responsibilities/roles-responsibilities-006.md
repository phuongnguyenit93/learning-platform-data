# Data owner

Dữ liệu có thể được lưu trong nhiều hệ thống, đi qua nhiều quy trình và được nhiều nhóm cùng sử dụng. Khi dữ liệu bị lộ, sai lệch, mất hoặc không thể truy cập, hậu quả thường xuất hiện ở hoạt động nghiệp vụ trước khi thể hiện thành sự cố kỹ thuật. Vì vậy, tổ chức cần một vai trò chịu trách nhiệm về giá trị, mục đích sử dụng, mức độ quan trọng và yêu cầu bảo vệ dữ liệu. Vai trò đó thường được gọi là **data owner (chủ sở hữu dữ liệu)**.

Data owner giúp kết nối nhu cầu nghiệp vụ với quản trị dữ liệu và an toàn thông tin. Người này xác định dữ liệu nào quan trọng, ai được phép sử dụng, cần bảo vệ ở mức nào, lưu giữ trong bao lâu và xử lý ra sao khi có thay đổi hoặc sự cố. Bộ phận công nghệ có thể vận hành cơ sở dữ liệu và hệ thống lưu trữ, nhưng quyết định dữ liệu nào có giá trị đối với hoạt động và cách sử dụng dữ liệu thuộc về phía nghiệp vụ được giao trách nhiệm.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Data owner là một vai trò quan trọng trong chuỗi đó: cung cấp bối cảnh và giá trị của tài sản dữ liệu, xác định hậu quả nghiệp vụ, phê duyệt quyết định sử dụng và truy cập trong phạm vi thẩm quyền, phối hợp chọn biện pháp xử lý và cung cấp bằng chứng để lãnh đạo, kiểm toán đánh giá.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò data owner trong quản trị dữ liệu và quản trị rủi ro an toàn thông tin.
- Phân biệt data owner với data steward, data custodian, system owner, data processor và các vai trò liên quan.
- Xác định trách nhiệm của data owner trong vòng đời dữ liệu.
- Mô tả cách data owner quyết định phân loại, truy cập, chia sẻ, lưu giữ và xử lý dữ liệu.
- Phối hợp với an toàn thông tin, công nghệ, quyền riêng tư và pháp chế để đánh giá rủi ro.
- Thiết lập cơ chế ủy quyền, rà soát, báo cáo và lưu bằng chứng cho các quyết định về dữ liệu.

## 1. Data owner là ai?

**Data owner** là cá nhân hoặc vai trò quản lý nghiệp vụ được tổ chức chỉ định chịu trách nhiệm giải trình về một tập dữ liệu hoặc nhóm dữ liệu trong phạm vi xác định. Data owner hiểu mục đích nghiệp vụ, giá trị, mức độ quan trọng và tác động nếu dữ liệu bị mất, tiết lộ, thay đổi sai hoặc không thể sử dụng. Người này đưa ra hoặc phê duyệt các quyết định về dữ liệu trong phạm vi thẩm quyền, đồng thời bảo đảm có người thực hiện và kiểm soát phù hợp.

Data owner thường là lãnh đạo đơn vị nghiệp vụ, trưởng bộ phận hoặc người quản lý quy trình tạo ra hay sử dụng dữ liệu. Ví dụ:

- Giám đốc nhân sự hoặc người được ủy quyền có thể là data owner đối với hồ sơ nhân viên.
- Lãnh đạo kinh doanh có thể là data owner đối với dữ liệu khách hàng và cơ hội bán hàng.
- Giám đốc tài chính hoặc người được phân công có thể sở hữu trách nhiệm nghiệp vụ đối với dữ liệu kế toán và giao dịch tài chính.
- Người đứng đầu bộ phận vận hành có thể là data owner đối với dữ liệu phục vụ quản lý đơn hàng hoặc hoạt động kho.

Một người có thể chịu trách nhiệm cho nhiều tập dữ liệu liên quan nếu có đủ thẩm quyền và hiểu biết. Ngược lại, một tập dữ liệu lớn có thể cần nhiều data owner cho các miền nghiệp vụ hoặc mục đích sử dụng khác nhau. Tổ chức cần chỉ định rõ ranh giới để tránh khoảng trống hoặc chồng chéo trách nhiệm.

### Data ownership không chỉ là quyền sở hữu theo nghĩa pháp lý

Từ “owner” trong data owner thường chỉ **trách nhiệm quản trị nội bộ**. Nó không tự động có nghĩa người đó là chủ sở hữu tài sản theo luật, có quyền định đoạt mọi dữ liệu, hoặc có thể bỏ qua quyền của cá nhân, khách hàng, đối tác và nghĩa vụ pháp lý. Quyền quyết định phải nằm trong thẩm quyền được tổ chức giao và tuân thủ các yêu cầu áp dụng.

Ví dụ, trưởng bộ phận kinh doanh có thể là data owner của dữ liệu khách hàng trong hệ thống CRM. Người này có thể xác định nhu cầu nghiệp vụ, phê duyệt nhóm nhân viên cần truy cập và yêu cầu chất lượng dữ liệu. Tuy nhiên, việc sử dụng dữ liệu cho mục đích mới, chia sẻ cho bên thứ ba hoặc lưu giữ vượt thời hạn có thể cần ý kiến của pháp chế, quyền riêng tư và cấp phê duyệt khác.

## 2. Vì sao tổ chức cần data owner?

Khi không có người chịu trách nhiệm về dữ liệu, các quyết định thường bị phân tán. Bộ phận nghiệp vụ cho rằng công nghệ chịu trách nhiệm bảo vệ; công nghệ cho rằng nghiệp vụ phải xác định quyền truy cập; an toàn thông tin chỉ có thể đề xuất kiểm soát nhưng không biết tác động của dữ liệu; còn kiểm toán khó xác định ai phải giải trình khi yêu cầu không được thực hiện.

Data owner khắc phục khoảng trống đó bằng cách tạo một đầu mối chịu trách nhiệm về quyết định nghiệp vụ liên quan đến dữ liệu. Vai trò này đem lại một số lợi ích:

- **Làm rõ giá trị và mức độ quan trọng:** dữ liệu được ưu tiên theo tác động đến hoạt động, khách hàng và nghĩa vụ, thay vì chỉ theo dung lượng hay nơi lưu trữ.
- **Xác định yêu cầu bảo vệ phù hợp:** mức phân loại và kiểm soát phản ánh độ nhạy cảm, mục đích, rủi ro và nhu cầu sử dụng.
- **Quản lý quyền truy cập có căn cứ:** người phê duyệt hiểu ai cần dữ liệu, để làm gì và trong bao lâu.
- **Giảm dữ liệu dư thừa và sử dụng sai mục đích:** xác định thời hạn lưu giữ, điều kiện chia sẻ và quy trình xử lý khi dữ liệu không còn cần thiết.
- **Tăng khả năng ứng phó sự cố:** xác định nhanh dữ liệu nào bị ảnh hưởng, mức độ quan trọng, chủ thể liên quan và hành động nghiệp vụ cần thực hiện.
- **Hỗ trợ giải trình và kiểm toán:** quyết định có chủ sở hữu, được phê duyệt, ghi nhận và có thể truy xuất.

Data owner cũng giúp tổ chức cân bằng giữa bảo vệ và khai thác dữ liệu. Kiểm soát quá lỏng có thể làm tăng nguy cơ lộ lọt hoặc sai lệch; kiểm soát quá chặt có thể cản trở quy trình hợp pháp và làm giảm giá trị dữ liệu. Quyết định cần dựa trên mục đích, rủi ro và nghĩa vụ thực tế.

## 3. Phạm vi trách nhiệm của data owner

Trách nhiệm cụ thể phụ thuộc mô hình quản trị của tổ chức, nhưng thường bao gồm các nhóm công việc sau.

### Xác định và duy trì danh mục dữ liệu

Data owner phối hợp với các đơn vị liên quan để xác định dữ liệu thuộc phạm vi quản lý. Mỗi tập dữ liệu nên có tên, mô tả, mục đích, nguồn tạo, định dạng hoặc hệ thống chính, đơn vị sử dụng, bên nhận, mức độ quan trọng và người liên hệ.

Danh mục cần phản ánh dữ liệu thực tế, kể cả bản sao, tệp xuất, báo cáo, kho dữ liệu phân tích, bản sao lưu và dữ liệu được chia sẻ với nhà cung cấp. Nếu chỉ ghi tên ứng dụng mà không nhận diện tập dữ liệu bên trong, tổ chức có thể bỏ sót các bản sao hoặc luồng xử lý tạo ra rủi ro.

Data owner cần thông báo khi có tập dữ liệu mới, thay đổi mục đích, hợp nhất nguồn, chuyển hệ thống, ngừng sử dụng hoặc thay đổi nhà cung cấp. Việc cập nhật danh mục có thể được giao cho data steward thực hiện, nhưng data owner vẫn chịu trách nhiệm bảo đảm thông tin được duy trì.

### Xác định mục đích và giá trị nghiệp vụ

Data owner làm rõ dữ liệu được tạo ra hoặc thu thập để hỗ trợ quy trình nào, kết quả nào và ai cần sử dụng. Người này xác định mức độ quan trọng khi dữ liệu bị mất, lộ, sai lệch, không sẵn sàng hoặc không thể chứng minh nguồn gốc.

Giá trị không chỉ nằm ở doanh thu trực tiếp. Dữ liệu có thể cần thiết để trả lương, xử lý khiếu nại, chứng minh giao dịch, duy trì an toàn, đáp ứng yêu cầu kiểm tra hoặc bảo vệ quyền lợi của khách hàng và nhân viên.

### Phân loại và xác định yêu cầu xử lý

Data owner phối hợp với an toàn thông tin, quyền riêng tư và pháp chế để phân loại dữ liệu theo chính sách của tổ chức và nghĩa vụ áp dụng. Việc phân loại có thể xem xét:

- Mức độ nhạy cảm và hậu quả khi tiết lộ.
- Yêu cầu về tính chính xác, toàn vẹn và khả năng truy vết.
- Nhu cầu sẵn sàng và thời gian gián đoạn có thể chấp nhận.
- Nghĩa vụ pháp lý, hợp đồng, quyền riêng tư và thời hạn lưu giữ.
- Phạm vi chia sẻ, vị trí xử lý và yêu cầu đối với bên thứ ba.

Data owner xác nhận phân loại phản ánh đúng ngữ cảnh nghiệp vụ và yêu cầu xử lý tương ứng. Bộ phận an toàn thông tin có thể cung cấp tiêu chí và hướng dẫn kỹ thuật, nhưng không nên tự suy đoán giá trị nghiệp vụ thay cho người sở hữu trách nhiệm.

### Phê duyệt truy cập và chia sẻ dữ liệu

Data owner xác định nhóm vai trò cần truy cập, mục đích, phạm vi dữ liệu và thời gian cần thiết. Quyết định phải tuân thủ nguyên tắc quyền tối thiểu, phân tách nhiệm vụ và các quy tắc nội bộ. Việc cấp quyền kỹ thuật thường do bộ phận quản trị hệ thống thực hiện sau khi nhận phê duyệt hợp lệ.

Với chia sẻ nội bộ hoặc bên ngoài, data owner cần xác định mục đích, loại dữ liệu, bên nhận, phương thức truyền, điều kiện sử dụng, thời hạn, trách nhiệm bảo vệ và cách thu hồi hoặc xóa dữ liệu. Những trường hợp có dữ liệu cá nhân, dữ liệu nhạy cảm hoặc chuyển xuyên biên giới cần được chuyển đến chức năng chuyên môn để xác minh điều kiện pháp lý.

### Quản lý chất lượng và tính toàn vẹn

Data owner xác định tiêu chí chất lượng dữ liệu như độ chính xác, đầy đủ, nhất quán, kịp thời, hợp lệ và khả năng truy xuất nguồn gốc. Người này xác định mức sai lệch có thể chấp nhận, quy trình sửa lỗi, người được phép thay đổi dữ liệu quan trọng và cơ chế đối soát.

Ví dụ, dữ liệu tài khoản ngân hàng hoặc thông tin thanh toán sai có thể làm giao dịch thất bại hoặc chuyển tiền nhầm. Data owner cần phối hợp thiết kế kiểm tra đầu vào, phê duyệt thay đổi quan trọng, nhật ký và quy trình xử lý dữ liệu sai.

### Xác định lưu giữ, lưu trữ và tiêu hủy

Data owner xác định nhu cầu nghiệp vụ đối với thời gian lưu giữ và phối hợp với pháp chế, quyền riêng tư, quản trị hồ sơ để đối chiếu nghĩa vụ áp dụng. Khi dữ liệu hết mục đích sử dụng và hết thời hạn phải lưu, data owner yêu cầu xóa hoặc tiêu hủy theo quy trình được phê duyệt, bao gồm bản sao và bản sao lưu theo khả năng kỹ thuật, chính sách và yêu cầu liên quan.

Không nên tự đặt thời hạn chỉ vì dung lượng lưu trữ hoặc chi phí. Lưu quá lâu có thể tăng tác động nếu dữ liệu bị lộ; xóa quá sớm có thể làm mất bằng chứng hoặc vi phạm nghĩa vụ lưu hồ sơ.

### Tham gia đánh giá rủi ro và xử lý sự cố

Data owner cung cấp thông tin về giá trị dữ liệu, tác động nghiệp vụ, bên liên quan và mức độ ưu tiên khi đánh giá rủi ro. Người này phối hợp chọn biện pháp xử lý, xác định điều kiện vận hành và đánh giá rủi ro còn lại trong phạm vi thẩm quyền được giao.

Khi xảy ra sự cố, data owner hỗ trợ xác định tập dữ liệu bị ảnh hưởng, độ nhạy cảm, độ tin cậy của bản sao, hoạt động bị gián đoạn, khách hàng hoặc nhân viên có thể bị tác động và nhu cầu khôi phục. Việc thông báo ra bên ngoài hoặc quyết định pháp lý phải theo quy trình ứng phó và thẩm quyền đã xác định, phối hợp với pháp chế, quyền riêng tư và lãnh đạo.

## 4. Data owner trong vòng đời dữ liệu

Trách nhiệm của data owner kéo dài từ khi dữ liệu được đề xuất tạo hoặc thu thập cho đến khi dữ liệu được lưu trữ lâu dài, chuyển giao hoặc tiêu hủy. Mỗi giai đoạn có những quyết định cần thiết.

| Giai đoạn | Quyết định hoặc trách nhiệm của data owner | Bằng chứng có thể lưu |
|---|---|---|
| Đề xuất và thu thập | Xác định mục đích, nhu cầu, loại dữ liệu, phạm vi và cơ sở nghiệp vụ; phối hợp xác minh yêu cầu áp dụng | Đề xuất thu thập, mô tả mục đích, đánh giá tác động và phê duyệt |
| Tạo lập và nhập dữ liệu | Xác định nguồn, tiêu chí chất lượng, quy tắc kiểm tra và người được phép tạo hoặc sửa | Quy tắc dữ liệu, kiểm tra đầu vào, nhật ký và hồ sơ nguồn |
| Phân loại và lưu trữ | Phê duyệt phân loại, yêu cầu bảo vệ, vị trí và điều kiện lưu trữ phù hợp | Hồ sơ phân loại, danh mục dữ liệu và cấu hình kiểm soát |
| Sử dụng và truy cập | Phê duyệt nhóm truy cập, mục đích, phạm vi, thời hạn và ngoại lệ | Phiếu yêu cầu, quyết định phê duyệt, danh sách quyền và biên bản rà soát |
| Chia sẻ và chuyển giao | Đánh giá nhu cầu, bên nhận, điều kiện sử dụng, hợp đồng và biện pháp bảo vệ | Thỏa thuận chia sẻ, hồ sơ thẩm định và nhật ký truyền dữ liệu |
| Sao lưu và khôi phục | Xác định nhu cầu phục hồi, mức mất dữ liệu có thể chấp nhận và ưu tiên khôi phục | Chính sách sao lưu, kết quả kiểm thử và phê duyệt mục tiêu khôi phục |
| Lưu giữ và lưu trữ lâu dài | Xác định thời hạn theo nhu cầu và nghĩa vụ; rà soát dữ liệu hết hạn | Lịch lưu giữ, hồ sơ rà soát và danh sách dữ liệu lưu trữ |
| Xóa và tiêu hủy | Phê duyệt việc kết thúc sử dụng và yêu cầu tiêu hủy theo quy trình | Yêu cầu xóa, nhật ký xử lý và xác nhận của đơn vị thực hiện |

Vòng đời có thể lặp lại. Dữ liệu được dùng cho mục đích mới hoặc kết hợp với nguồn khác cần được xem xét lại về phân loại, quyền truy cập, chất lượng, quyền riêng tư và rủi ro.

## 5. Phân biệt data owner với các vai trò liên quan

Các tổ chức thường sử dụng nhiều vai trò để quản trị dữ liệu. Tên gọi và phạm vi có thể khác nhau, vì vậy cần định nghĩa rõ trong mô hình quản trị nội bộ.

| Vai trò | Trách nhiệm chính | Quan hệ với data owner |
|---|---|---|
| **Data owner** | Chịu trách nhiệm giải trình về giá trị, mục đích, phân loại và quyết định nghiệp vụ đối với tập dữ liệu | Xác định yêu cầu và phê duyệt trong phạm vi được giao |
| **Data steward** | Quản lý định nghĩa, metadata, chất lượng, quy tắc và việc thực hiện quy trình quản trị dữ liệu hằng ngày | Hỗ trợ data owner duy trì thông tin và thực hiện tiêu chuẩn dữ liệu |
| **Data custodian** | Quản lý kỹ thuật việc lưu trữ, bảo vệ, sao lưu, khôi phục và cung cấp dữ liệu | Triển khai yêu cầu đã được data owner và chính sách phê duyệt |
| **System owner** | Chịu trách nhiệm về hệ thống, ứng dụng hoặc nền tảng, gồm vận hành và thay đổi hệ thống | Phối hợp bảo đảm hệ thống đáp ứng yêu cầu đối với dữ liệu được lưu hoặc xử lý |
| **Data processor** | Xử lý dữ liệu theo chỉ dẫn và thỏa thuận với bên quyết định mục đích, trong các mô hình pháp lý có vai trò này | Có thể là nhà cung cấp hoặc đơn vị xử lý; vai trò pháp lý cần được xác định riêng |
| **Data controller** | Trong một số khung pháp lý, là chủ thể quyết định mục đích và phương tiện xử lý dữ liệu cá nhân | Không đồng nhất với chức danh data owner nội bộ; pháp nhân hoặc tổ chức mới có thể là chủ thể mang vai trò pháp lý |
| **Information security** | Thiết lập phương pháp, tư vấn kiểm soát, giám sát rủi ro và hỗ trợ ứng phó | Hỗ trợ data owner đánh giá rủi ro và xác định biện pháp bảo vệ |
| **Privacy officer / DPO** | Tư vấn hoặc giám sát nghĩa vụ quyền riêng tư theo mô hình và quy định áp dụng | Phối hợp xác định yêu cầu đối với dữ liệu cá nhân và hoạt động xử lý |

### Ví dụ về ranh giới trách nhiệm

Với dữ liệu khách hàng trong CRM:

- Data owner phía kinh doanh xác định mục đích nghiệp vụ, phân loại, nhóm người dùng được phép và điều kiện chia sẻ.
- Data steward duy trì định nghĩa trường dữ liệu, quy tắc chất lượng, metadata và xử lý yêu cầu cập nhật.
- Data custodian hoặc nhóm nền tảng quản lý cơ sở dữ liệu, sao lưu, phân quyền kỹ thuật và nhật ký.
- System owner quản lý tính sẵn sàng, thay đổi và vận hành ứng dụng CRM.
- Chức năng quyền riêng tư và pháp chế tư vấn về mục đích xử lý, quyền của chủ thể, hợp đồng và nghĩa vụ pháp lý.
- An toàn thông tin đánh giá rủi ro, đề xuất kiểm soát và theo dõi hiệu quả.

Ranh giới này giúp tránh tình trạng người phê duyệt nghiệp vụ phải tự thao tác kỹ thuật, hoặc người quản trị cơ sở dữ liệu tự quyết định mục đích sử dụng dữ liệu.

## 6. Quyền hạn và giới hạn quyết định của data owner

Data owner cần có đủ thẩm quyền để thực hiện trách nhiệm. Nếu chỉ được yêu cầu chịu trách nhiệm nhưng không có quyền phê duyệt, yêu cầu nguồn lực hoặc yêu cầu khắc phục, vai trò sẽ khó hoạt động.

Tùy chính sách, data owner có thể được giao quyền:

- Xác nhận tập dữ liệu thuộc phạm vi và chỉ định data steward.
- Phê duyệt phân loại hoặc đề xuất phân loại theo quy trình.
- Xác nhận mục đích nghiệp vụ và nhóm vai trò cần truy cập.
- Phê duyệt truy cập, chia sẻ hoặc thay đổi sử dụng dữ liệu trong giới hạn đã định.
- Yêu cầu khắc phục vấn đề về chất lượng, quyền truy cập hoặc kiểm soát.
- Đề xuất nguồn lực và biện pháp xử lý rủi ro.
- Phê duyệt rủi ro còn lại trong hạn mức được ủy quyền, nếu mô hình quản trị cho phép.

Một số quyết định cần cấp cao hơn hoặc chức năng chuyên môn phê duyệt. Ví dụ, việc chấp nhận rủi ro vượt khẩu vị, sử dụng dữ liệu cho mục đích mới có tác động lớn, chuyển dữ liệu qua biên giới, xử lý dữ liệu thuộc nhóm được bảo vệ đặc biệt hoặc thông báo sự cố cho cơ quan quản lý có thể nằm ngoài quyền của data owner. Tổ chức phải xác định rõ ngưỡng ủy quyền và tuyến leo thang.

Data owner không tự động có quyền truy cập mọi dữ liệu trong tập mình quản lý. Quyền quản trị và trách nhiệm giải trình khác với quyền xem nội dung dữ liệu. Người này chỉ nên truy cập thông tin cần thiết để thực hiện nhiệm vụ, theo chính sách và nguyên tắc quyền tối thiểu.

## 7. Phối hợp data owner với quản trị rủi ro

Data owner cung cấp góc nhìn nghiệp vụ để đánh giá rủi ro dữ liệu. Một quy trình phối hợp có thể gồm:

1. **Xác định tài sản:** data owner xác nhận tập dữ liệu, mục đích, chủ thể liên quan, hệ thống và phụ thuộc.
2. **Đánh giá tác động:** mô tả hậu quả khi dữ liệu bị lộ, sai lệch, mất hoặc không sẵn sàng; xác định ảnh hưởng đến khách hàng, vận hành, tài chính, pháp lý và uy tín.
3. **Xác định kịch bản:** phối hợp với an toàn thông tin và công nghệ để phân tích mối đe dọa, điểm yếu, đường truy cập và kiểm soát hiện có.
4. **Đánh giá rủi ro:** sử dụng phương pháp của tổ chức để xác định mức rủi ro vốn có và rủi ro còn lại.
5. **Chọn cách xử lý:** cân nhắc tránh, giảm, chia sẻ hoặc chấp nhận rủi ro theo chính sách và thẩm quyền.
6. **Theo dõi:** kiểm tra tiến độ hành động, hiệu quả kiểm soát, ngoại lệ và thay đổi làm phát sinh rủi ro mới.

Ví dụ, nếu dữ liệu nhân viên bị truy cập trái phép, data owner phía nhân sự giúp xác định loại thông tin bị lộ, số lượng người bị ảnh hưởng, tác động đến hoạt động và nhu cầu hỗ trợ nhân viên. An toàn thông tin điều tra nguyên nhân kỹ thuật; quyền riêng tư và pháp chế xác định nghĩa vụ; lãnh đạo phê duyệt quyết định thuộc thẩm quyền. Không một vai trò đơn lẻ nào có đủ thông tin và quyền để thay thế toàn bộ quy trình.

### Gắn trách nhiệm với hồ sơ rủi ro

Mỗi rủi ro liên quan đến dữ liệu nên ghi nhận data owner hoặc người chịu trách nhiệm nghiệp vụ, chủ sở hữu hành động, hạn xử lý, biện pháp hiện có, rủi ro còn lại và cấp phê duyệt. Nếu data owner không có quyền chấp nhận rủi ro, hồ sơ phải chỉ ra người hoặc hội đồng có thẩm quyền.

## 8. Mô hình phân công trách nhiệm mẫu

Bảng RACI giúp làm rõ ai thực hiện, ai chịu trách nhiệm cuối cùng, ai cần được tham vấn và ai cần được thông báo. Trong RACI:

- **R – Responsible:** trực tiếp thực hiện công việc.
- **A – Accountable:** chịu trách nhiệm cuối cùng và phê duyệt kết quả; mỗi hoạt động nên có một đầu mối A rõ ràng.
- **C – Consulted:** được tham vấn trước khi quyết định.
- **I – Informed:** được thông báo về kết quả hoặc tiến độ.

Ma trận dưới đây là ví dụ để tổ chức điều chỉnh theo cơ cấu và chính sách thực tế:

| Hoạt động | Data owner | Data steward | Data custodian / IT | An toàn thông tin | Privacy / Pháp chế |
|---|---|---|---|---|---|
| Xác định mục đích và giá trị dữ liệu | A | R | I | C | C |
| Duy trì định nghĩa và metadata | A | R | C | I | C |
| Đề xuất phân loại dữ liệu | A | R | C | C | C |
| Triển khai lưu trữ, sao lưu và khôi phục | C | I | A/R | C | I |
| Phê duyệt nhu cầu truy cập nghiệp vụ | A | R/C | I | C | C khi cần |
| Cấp và thu hồi quyền kỹ thuật | A/C | I | R | C | I |
| Đánh giá kiểm soát an toàn thông tin | C | I | R | A/R | C |
| Đánh giá mục đích và nghĩa vụ quyền riêng tư | C | I | C | C | A/R |
| Đánh giá tác động nghiệp vụ khi có sự cố | A/R | C | C | R | C |
| Quyết định thông báo pháp lý hoặc chấp nhận rủi ro vượt thẩm quyền | C | I | C | C | R/C; cấp có thẩm quyền phê duyệt |

RACI không thay thế mô tả công việc, quy trình phê duyệt hoặc ma trận ủy quyền. Nếu có nhiều data owner hoặc nhiều đơn vị cùng tham gia, cần xác định rõ ai là A cho từng tập dữ liệu và hoạt động cụ thể.

## 9. Tình huống thực hành: quản trị dữ liệu nhân viên

Một doanh nghiệp sử dụng hệ thống nhân sự để quản lý hồ sơ nhân viên, hợp đồng lao động, thông tin lương, tài khoản ngân hàng, đánh giá hiệu suất và hồ sơ nghỉ phép. Dữ liệu được bộ phận nhân sự nhập, bộ phận tiền lương sử dụng, hệ thống kế toán nhận một phần thông tin, nhà cung cấp phần mềm lưu trữ và nhóm hỗ trợ kỹ thuật có thể truy cập khi xử lý sự cố.

### Xác định data owner và các bên liên quan

Doanh nghiệp chỉ định lãnh đạo nhân sự làm data owner cho hồ sơ nhân viên trong phạm vi nghiệp vụ nhân sự. Người phụ trách tiền lương có thể là data owner riêng cho tập dữ liệu phục vụ tính lương nếu có ranh giới mục đích, thẩm quyền và trách nhiệm rõ ràng. Data steward duy trì định nghĩa và chất lượng; IT hoặc data custodian quản lý hệ thống; nhà cung cấp xử lý dữ liệu theo hợp đồng; chức năng quyền riêng tư và pháp chế tư vấn nghĩa vụ.

### Xác định phân loại và yêu cầu

Hồ sơ nhân viên có thể chứa thông tin định danh và liên hệ; dữ liệu lương và tài khoản ngân hàng có mức nhạy cảm cao hơn trong bối cảnh nghiệp vụ. Data owner phối hợp xác định phân loại theo chính sách, mục đích sử dụng, nhóm truy cập, thời hạn lưu giữ và điều kiện chia sẻ. Người quản lý trực tiếp có thể chỉ cần xem một số thông tin phục vụ quản lý nhóm, không cần xem toàn bộ dữ liệu lương hoặc tài khoản ngân hàng.

### Xử lý yêu cầu truy cập

Một quản lý đề nghị xuất toàn bộ hồ sơ nhân viên của phòng ban để lập báo cáo. Data owner cần xác định mục đích, trường dữ liệu thực sự cần thiết, người nhận, cách bảo vệ tệp và thời gian lưu. Có thể cung cấp báo cáo tổng hợp hoặc dữ liệu đã giảm định danh nếu đáp ứng nhu cầu. Nếu yêu cầu có dữ liệu nhạy cảm hoặc mục đích mới, cần chuyển chức năng quyền riêng tư và pháp chế xem xét trước khi phê duyệt.

### Xử lý sự cố

Nhà cung cấp thông báo tài khoản hỗ trợ có thể đã truy cập trái phép một phần hồ sơ. Data owner giúp xác định loại dữ liệu, nhóm nhân viên, quy trình bị ảnh hưởng và nhu cầu nghiệp vụ. Nhóm ứng phó sự cố bảo toàn bằng chứng và điều tra; IT phối hợp khóa quyền và kiểm tra nhật ký; pháp chế và quyền riêng tư đánh giá nghĩa vụ thông báo; lãnh đạo quyết định các hành động thuộc thẩm quyền. Data owner theo dõi việc khắc phục và xác nhận các yêu cầu nghiệp vụ cần được đáp ứng trước khi hoạt động trở lại bình thường.

### Bằng chứng cần lưu

- Quyết định chỉ định data owner và phạm vi dữ liệu được giao.
- Danh mục tập dữ liệu, mục đích, nguồn, hệ thống và các bên sử dụng.
- Hồ sơ phân loại, yêu cầu xử lý và lịch lưu giữ.
- Danh sách vai trò truy cập, yêu cầu và phê duyệt cấp quyền.
- Biên bản rà soát quyền, xử lý ngoại lệ và thu hồi quyền.
- Hợp đồng, thỏa thuận xử lý dữ liệu và hồ sơ đánh giá nhà cung cấp.
- Nhật ký truy cập, sao lưu, khôi phục, thay đổi và xóa dữ liệu.
- Hồ sơ đánh giá rủi ro, sự cố, quyết định xử lý và hành động khắc phục.

## 10. Đo lường hiệu quả thực hiện vai trò data owner

Tổ chức có thể theo dõi một số chỉ số để đánh giá mức độ bao phủ và hiệu quả quản trị dữ liệu. Chỉ số cần phản ánh chất lượng quyết định và mức giảm rủi ro, không chỉ số lượng tài liệu đã tạo.

| Nhóm theo dõi | Ví dụ chỉ số | Ý nghĩa |
|---|---|---|
| Bao phủ ownership | Tỷ lệ tập dữ liệu trọng yếu có data owner được chỉ định và còn hiệu lực | Cho biết trách nhiệm đã được xác định đến đâu |
| Chất lượng danh mục | Tỷ lệ tập dữ liệu có mục đích, phân loại, hệ thống và luồng chia sẻ được cập nhật | Đánh giá mức độ hiểu biết về dữ liệu |
| Rà soát truy cập | Tỷ lệ đợt rà soát hoàn thành đúng hạn; số quyền không còn cần thiết được thu hồi | Đánh giá khả năng duy trì quyền phù hợp |
| Quản lý vòng đời | Tỷ lệ dữ liệu đến hạn được rà soát, lưu trữ hoặc xóa theo quy trình | Giảm dữ liệu dư thừa và rủi ro lưu giữ không cần thiết |
| Chất lượng dữ liệu | Tỷ lệ bản ghi sai lệch hoặc yêu cầu sửa dữ liệu quá hạn | Theo dõi độ tin cậy của dữ liệu |
| Quản lý rủi ro | Số vấn đề dữ liệu trọng yếu quá hạn; tỷ lệ hành động khắc phục hoàn thành | Đánh giá việc xử lý rủi ro |
| Sự cố và ứng phó | Thời gian xác định data owner và phạm vi dữ liệu bị ảnh hưởng | Đánh giá mức sẵn sàng phối hợp khi có sự cố |

Mỗi chỉ số cần có định nghĩa, mẫu số, nguồn dữ liệu, tần suất, ngưỡng cảnh báo và người chịu trách nhiệm. Ví dụ, tỷ lệ dữ liệu có owner không nên tính cả các tập dữ liệu trùng lặp hoặc không còn được sử dụng mà chưa được phân loại trạng thái. Chất lượng danh mục quan trọng không kém số lượng owner được chỉ định.

## 11. Những sai lầm thường gặp

**Chỉ định data owner theo chức danh mà không xác định phạm vi.** Một người có thể sở hữu trách nhiệm với dữ liệu nhân viên nhưng không mặc nhiên có trách nhiệm với mọi dữ liệu trong hệ thống nhân sự. Cần xác định tập dữ liệu, mục đích và ranh giới cụ thể.

**Nhầm data owner với quản trị viên hệ thống.** Quản trị viên có quyền kỹ thuật nhưng không nhất thiết có thẩm quyền quyết định mục đích, giá trị và mức chấp nhận rủi ro nghiệp vụ của dữ liệu.

**Cho rằng data owner phải tự làm mọi việc.** Data owner chịu trách nhiệm giải trình và quyết định trong phạm vi được giao; data steward, IT, an toàn thông tin và các chức năng chuyên môn thực hiện những phần việc phù hợp.

**Coi data ownership là quyền sở hữu pháp lý tuyệt đối.** Vai trò nội bộ không loại bỏ quyền của chủ thể dữ liệu, nghĩa vụ của pháp nhân hoặc quyền giám sát của cơ quan có thẩm quyền.

**Phê duyệt truy cập một lần rồi không rà soát.** Nhu cầu công việc, vị trí và trách nhiệm của nhân viên thay đổi. Quyền truy cập cần được rà soát định kỳ và thu hồi khi không còn cần thiết.

**Bỏ qua dữ liệu sao chép và dữ liệu do bên thứ ba nắm giữ.** Tệp xuất, bản sao lưu, báo cáo, môi trường thử nghiệm và công cụ hỗ trợ cũng có thể chứa dữ liệu. Danh mục cần phản ánh các luồng và bản sao quan trọng.

**Để data owner chấp nhận rủi ro vượt thẩm quyền.** Mọi quyết định cần tuân thủ ma trận ủy quyền và khẩu vị rủi ro. Rủi ro trọng yếu hoặc vượt ngưỡng phải được chuyển lên cấp có thẩm quyền.

**Không lưu bằng chứng quyết định.** Nếu không có yêu cầu, phê duyệt, nhật ký và kết quả rà soát, tổ chức khó chứng minh dữ liệu được quản trị như thế nào.

## 12. Câu hỏi tự kiểm tra

1. Data owner chịu trách nhiệm về những quyết định nào đối với tập dữ liệu?
2. Vì sao data owner không đồng nghĩa với quản trị viên cơ sở dữ liệu hoặc data custodian?
3. Hãy mô tả trách nhiệm của data owner trong ba giai đoạn: thu thập, sử dụng và tiêu hủy dữ liệu.
4. Một quản lý yêu cầu truy cập toàn bộ hồ sơ nhân viên. Data owner cần xem xét những yếu tố nào trước khi phê duyệt?
5. Khi nhà cung cấp báo cáo sự cố liên quan đến dữ liệu, data owner cần phối hợp với những vai trò nào và cung cấp thông tin gì?
6. Hãy đề xuất ba chỉ số có thể dùng để theo dõi hiệu quả thực hiện vai trò data owner.
7. Trong trường hợp rủi ro còn lại vượt thẩm quyền của data owner, quyết định cần được chuyển đến đâu?

## Kết luận

Data owner là đầu mối chịu trách nhiệm giải trình về giá trị, mục đích, phân loại và các quyết định nghiệp vụ đối với dữ liệu trong phạm vi được giao. Vai trò này kết nối nghiệp vụ với data steward, data custodian, công nghệ, an toàn thông tin, quyền riêng tư và pháp chế để quản lý dữ liệu xuyên suốt vòng đời. Khi phạm vi, thẩm quyền, chủ sở hữu, quy trình phê duyệt và bằng chứng được xác định rõ, tổ chức có thể sử dụng dữ liệu hiệu quả hơn, giảm rủi ro và đưa ra quyết định có thể kiểm tra, giải trình.
