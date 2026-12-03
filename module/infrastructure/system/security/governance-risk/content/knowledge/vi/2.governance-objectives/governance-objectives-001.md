# Bảo vệ mục tiêu kinh doanh

Quản trị an toàn thông tin có ý nghĩa khi giúp tổ chức đạt được mục tiêu kinh doanh trong điều kiện rủi ro được nhận diện và kiểm soát phù hợp. Một hệ thống có nhiều công cụ bảo mật vẫn có thể thất bại về quản trị nếu các biện pháp đó không bảo vệ dịch vụ quan trọng, không phù hợp với mức chấp nhận rủi ro hoặc không có người chịu trách nhiệm. Ngược lại, một quyết định quản trị tốt bắt đầu từ việc hiểu tổ chức cần tạo ra giá trị gì, điều gì có thể làm gián đoạn giá trị đó và mức tổn thất nào tổ chức có thể chấp nhận.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Việc bảo vệ mục tiêu kinh doanh là điểm nối các hoạt động này: tài sản được ưu tiên theo vai trò đối với hoạt động; rủi ro được đánh giá theo hậu quả kinh doanh; biện pháp được chọn theo mức rủi ro và nguồn lực; trách nhiệm cùng bằng chứng được xác định để lãnh đạo có thể ra quyết định và kiểm toán có thể kiểm tra.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa mục tiêu kinh doanh, mục tiêu an toàn thông tin và quản trị rủi ro.
- Xác định hoạt động, dịch vụ, thông tin và bên liên quan cần được bảo vệ để duy trì kết quả kinh doanh.
- Chuyển một mục tiêu kinh doanh thành các mục tiêu an toàn thông tin có thể theo dõi.
- Phân tích một tình huống rủi ro theo tác động đến doanh thu, vận hành, khách hàng, nghĩa vụ pháp lý và uy tín.
- Xác định trách nhiệm ra quyết định, thực thi kiểm soát và cung cấp bằng chứng.

## 1. Mục tiêu kinh doanh là điểm xuất phát của governance

Mục tiêu kinh doanh mô tả kết quả mà tổ chức muốn đạt được. Tùy loại hình tổ chức, mục tiêu có thể là tăng doanh thu, duy trì dịch vụ liên tục, giao sản phẩm đúng hạn, bảo vệ dữ liệu khách hàng, bảo đảm an toàn cho con người, giữ bí mật sở hữu trí tuệ, mở rộng thị trường hoặc đáp ứng nghĩa vụ pháp lý và hợp đồng.

Mục tiêu thường được diễn đạt ở cấp chiến lược, chẳng hạn “mở rộng dịch vụ số”, “tăng mức độ tin cậy của khách hàng” hoặc “duy trì hoạt động trong mùa cao điểm”. Để quản trị an toàn thông tin, cần làm rõ mục tiêu đó có ý nghĩa gì trong hoạt động hằng ngày. Ví dụ, “mở rộng dịch vụ số” có thể phụ thuộc vào khả năng đăng nhập ổn định, xử lý giao dịch chính xác, bảo vệ dữ liệu cá nhân, tích hợp an toàn với đối tác và khôi phục dịch vụ khi có sự cố.

Quản trị (governance) thiết lập định hướng, quyền ra quyết định, trách nhiệm giải trình và cơ chế giám sát. Trong phạm vi an toàn thông tin, governance giúp tổ chức quyết định:

1. Kết quả kinh doanh nào cần được ưu tiên bảo vệ.
2. Rủi ro nào có thể ảnh hưởng đến kết quả đó và mức rủi ro nào có thể chấp nhận.
3. Ai sở hữu rủi ro, ai phê duyệt cách xử lý và ai vận hành biện pháp kiểm soát.
4. Cần bằng chứng nào để biết biện pháp đang hoạt động và quyết định có còn phù hợp hay không.

Vì vậy, một mục tiêu an toàn thông tin không nên chỉ dừng ở câu “triển khai hệ thống chống mã độc”. Cần chỉ ra hệ thống đó bảo vệ hoạt động nào, giảm loại rủi ro nào, ai chịu trách nhiệm và kết quả được đo bằng cách nào.

### Phân biệt ba lớp mục tiêu

| Lớp mục tiêu | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Mục tiêu kinh doanh | Tổ chức cần đạt kết quả gì? | Hoàn tất đơn hàng trực tuyến chính xác và đúng thời hạn. |
| Mục tiêu an toàn thông tin | Điều kiện an toàn nào phải được duy trì để đạt kết quả đó? | Dữ liệu đơn hàng phải chính xác, chỉ người có thẩm quyền được truy cập và dịch vụ phải sẵn sàng. |
| Mục tiêu kiểm soát | Cần thực hiện điều gì để duy trì điều kiện an toàn? | Phân quyền theo vai trò, ghi nhật ký thay đổi, giám sát dịch vụ và kiểm thử khôi phục. |

Ba lớp có quan hệ nhân quả. Nếu mục tiêu kiểm soát không hỗ trợ mục tiêu an toàn thông tin, hoặc mục tiêu an toàn thông tin không gắn với kết quả kinh doanh, tổ chức có thể đầu tư vào hoạt động ít giá trị trong khi rủi ro trọng yếu vẫn tồn tại.

## 2. Những giá trị kinh doanh cần được bảo vệ

An toàn thông tin thường được giải thích qua tính bí mật, tính toàn vẹn và tính sẵn sàng. Đây là các thuộc tính nền tảng, nhưng khi đưa vào governance, cần diễn giải chúng thành hậu quả và kết quả mà lãnh đạo, chủ quy trình và khách hàng có thể hiểu.

- **Tính bí mật (confidentiality):** thông tin chỉ được tiết lộ cho người, hệ thống hoặc bên được phép. Vi phạm có thể làm lộ dữ liệu khách hàng, bí mật kinh doanh, thông tin nhân sự hoặc kế hoạch sản phẩm.
- **Tính toàn vẹn (integrity):** thông tin và giao dịch không bị sửa đổi, xóa hoặc tạo giả trái phép. Sai lệch dữ liệu có thể dẫn đến thanh toán sai, giao hàng sai, báo cáo tài chính không đáng tin cậy hoặc quyết định quản lý sai.
- **Tính sẵn sàng (availability):** dịch vụ và thông tin có thể được sử dụng khi hoạt động cần đến. Gián đoạn có thể làm mất doanh thu, chậm quy trình, vi phạm cam kết dịch vụ hoặc ảnh hưởng đến an toàn con người.
- **Tính xác thực và khả năng truy vết:** tổ chức có thể xác minh danh tính, nguồn gốc hành động và lịch sử thay đổi. Thiếu các thuộc tính này làm tăng nguy cơ giả mạo, khó điều tra và khó quy trách nhiệm.
- **Quyền riêng tư và tuân thủ:** dữ liệu được thu thập, sử dụng, lưu trữ và chia sẻ theo mục đích, căn cứ và nghĩa vụ áp dụng. Vi phạm có thể kéo theo khiếu nại, chế tài, chi phí khắc phục và mất niềm tin.
- **Khả năng phục hồi:** tổ chức có thể phát hiện, ứng phó và khôi phục sau sự cố trong giới hạn tác động đã xác định. Khả năng phục hồi giúp duy trì những hoạt động thiết yếu ngay cả khi một thành phần bị lỗi hoặc bị tấn công.

Không phải mục tiêu nào cũng cần ưu tiên mọi thuộc tính như nhau. Với hệ thống thanh toán, tính toàn vẹn và khả năng truy vết có thể đặc biệt quan trọng. Với cổng thông tin công khai, tính sẵn sàng và tính toàn vẹn nội dung có thể là ưu tiên nổi bật. Với kho dữ liệu nghiên cứu, tính bí mật và quyền sở hữu trí tuệ có thể quyết định lợi thế cạnh tranh. Mức ưu tiên phải xuất phát từ phân tích hoạt động và tác động, không dựa trên một danh sách kiểm soát áp dụng giống nhau cho mọi hệ thống.

## 3. Liên kết mục tiêu kinh doanh với yêu cầu an toàn thông tin

Để chuyển mục tiêu thành yêu cầu có thể quản trị, tổ chức cần lần theo chuỗi phụ thuộc từ kết quả kinh doanh đến hoạt động, tài sản, rủi ro và biện pháp. Có thể thực hiện theo sáu bước sau.

### Bước 1: Làm rõ kết quả và tiêu chí thành công

Ghi rõ mục tiêu, phạm vi, thời hạn và cách nhận biết thành công. “Dịch vụ phải ổn định” chưa đủ cụ thể. Một cách diễn đạt hữu ích hơn là: “Khách hàng có thể hoàn tất giao dịch trong giờ hoạt động đã công bố; giao dịch được ghi nhận chính xác; sự cố nghiêm trọng được khôi phục trong thời gian đã được chủ dịch vụ phê duyệt”. Các ngưỡng cụ thể phải được xác định dựa trên nhu cầu và phân tích tác động của tổ chức.

### Bước 2: Xác định hoạt động và dịch vụ phụ thuộc

Hỏi mục tiêu sẽ được thực hiện thông qua quy trình nào, đơn vị nào và nhà cung cấp nào. Một dịch vụ bán hàng trực tuyến có thể phụ thuộc vào xác thực người dùng, cơ sở dữ liệu đơn hàng, cổng thanh toán, dịch vụ phân phối nội dung, mạng, nhân sự hỗ trợ và nhà cung cấp hạ tầng. Sự cố ở một phụ thuộc nhỏ vẫn có thể làm gián đoạn toàn bộ hành trình khách hàng.

### Bước 3: Nhận diện tài sản và chủ sở hữu

Liệt kê thông tin, ứng dụng, thiết bị, hạ tầng, tài khoản, nhân sự, địa điểm và quan hệ với bên thứ ba có vai trò trong hoạt động. Xác định chủ sở hữu nghiệp vụ hoặc người có thẩm quyền quyết định cách sử dụng và mức bảo vệ cần thiết. Giá trị của tài sản được xem xét theo tác động khi tài sản bị mất, lộ, sai lệch hoặc không thể truy cập; không chỉ theo giá mua hay chi phí thay thế.

### Bước 4: Phân tích kịch bản rủi ro và tác động

Mô tả mối đe dọa hoặc sự kiện, điểm yếu có thể bị khai thác, tài sản và hoạt động bị ảnh hưởng, cùng hậu quả đối với mục tiêu. Ví dụ: tài khoản quản trị bị chiếm quyền có thể khiến dữ liệu đơn hàng bị sửa, dịch vụ bị gián đoạn hoặc thông tin khách hàng bị truy cập trái phép. Đánh giá tác động theo các chiều phù hợp như tài chính, vận hành, khách hàng, pháp lý, hợp đồng, an toàn và uy tín.

### Bước 5: Chọn cách xử lý và xác định trách nhiệm

So sánh rủi ro với khẩu vị và ngưỡng chấp nhận rủi ro của tổ chức. Tùy trường hợp, tổ chức có thể tránh hoạt động tạo ra rủi ro, giảm rủi ro bằng kiểm soát, chia sẻ hoặc chuyển giao một phần rủi ro, hoặc chấp nhận rủi ro còn lại theo đúng thẩm quyền. Mỗi quyết định cần có chủ sở hữu, thời hạn, nguồn lực, điều kiện chấp nhận và phương án xử lý khi điều kiện thay đổi.

### Bước 6: Đo lường, giám sát và xem xét lại

Theo dõi cả kết quả kinh doanh lẫn tình trạng rủi ro và hiệu quả kiểm soát. Đánh giá lại khi có thay đổi về quy trình, công nghệ, nhà cung cấp, yêu cầu pháp lý, mô hình đe dọa hoặc mức độ phụ thuộc của hoạt động. Một biện pháp từng phù hợp có thể trở nên không đủ khi dịch vụ mở rộng hoặc dữ liệu được sử dụng cho mục đích mới.

### Ví dụ liên kết mục tiêu, rủi ro và biện pháp

| Mục tiêu kinh doanh | Điều kiện an toàn cần duy trì | Kịch bản rủi ro | Hướng quản trị và kiểm soát |
|---|---|---|---|
| Xử lý đơn hàng trực tuyến liên tục | Dịch vụ sẵn sàng, dữ liệu đơn hàng chính xác | Tấn công từ chối dịch vụ hoặc lỗi hạ tầng làm khách hàng không thể đặt hàng | Xác định mức gián đoạn chấp nhận được; giám sát năng lực; có phương án dự phòng và kiểm thử khôi phục. |
| Bảo vệ niềm tin khách hàng | Dữ liệu cá nhân được truy cập và sử dụng đúng thẩm quyền | Tài khoản nhân viên bị chiếm dụng và dữ liệu bị truy cập trái phép | Phân quyền tối thiểu; xác thực mạnh; rà soát quyền; giám sát truy cập và quy trình ứng phó rò rỉ dữ liệu. |
| Báo cáo doanh thu đáng tin cậy | Giao dịch và dữ liệu tài chính toàn vẹn, có thể truy vết | Người có quyền quá rộng sửa dữ liệu mà không có dấu vết đầy đủ | Tách biệt nhiệm vụ; kiểm soát thay đổi; đối soát; lưu nhật ký và rà soát ngoại lệ. |
| Đưa sản phẩm mới ra thị trường đúng kế hoạch | Mã nguồn, thiết kế và môi trường phát triển được bảo vệ | Mã độc hoặc truy cập trái phép làm lộ bí mật sản phẩm hay trì hoãn phát hành | Quản lý danh tính; bảo vệ kho mã; kiểm tra thành phần; kiểm soát thay đổi và sao lưu. |

## 4. Dùng khẩu vị rủi ro để đặt mức bảo vệ phù hợp

Khẩu vị rủi ro thể hiện loại và mức rủi ro mà tổ chức sẵn sàng theo đuổi hoặc duy trì để đạt mục tiêu. Khẩu vị rủi ro giúp tránh hai thái cực: chấp nhận rủi ro vượt quá khả năng chịu đựng, hoặc áp dụng biện pháp quá tốn kém so với giá trị cần bảo vệ.

Khẩu vị rủi ro cần được diễn giải theo ngữ cảnh. Tổ chức có thể chấp nhận một mức gián đoạn ngắn của một trang nội dung ít quan trọng, nhưng gần như không chấp nhận sai lệch giao dịch thanh toán hoặc truy cập trái phép vào dữ liệu đặc biệt nhạy cảm. Những giới hạn này cần được xác định bởi người có thẩm quyền, dựa trên nghĩa vụ pháp lý, hợp đồng, kỳ vọng khách hàng, năng lực vận hành và tác động đã phân tích.

Ba khái niệm cần phân biệt:

- **Khẩu vị rủi ro (risk appetite):** định hướng chung về mức rủi ro tổ chức sẵn sàng chấp nhận khi theo đuổi mục tiêu.
- **Dung sai hoặc ngưỡng rủi ro (risk tolerance):** giới hạn cụ thể hơn cho một mục tiêu, chỉ số hoặc hoạt động; vượt ngưỡng thường kích hoạt đánh giá hoặc hành động.
- **Rủi ro còn lại (residual risk):** phần rủi ro vẫn tồn tại sau khi đã áp dụng biện pháp xử lý.

Ví dụ, tổ chức có mục tiêu duy trì dịch vụ đặt hàng trong mùa cao điểm. Sau phân tích tác động, chủ dịch vụ và lãnh đạo có thẩm quyền có thể phê duyệt mục tiêu khôi phục trong một khoảng thời gian xác định, cùng giới hạn mất dữ liệu có thể chấp nhận. Các giá trị như thời gian khôi phục (RTO) và điểm khôi phục (RPO) phải được tính từ nhu cầu nghiệp vụ, khả năng kỹ thuật và chi phí; không có một con số phù hợp cho mọi tổ chức. Nếu phương án hiện tại không đáp ứng mục tiêu, khoảng cách đó cần được ghi nhận như rủi ro và đưa ra quyết định xử lý.

Việc chấp nhận rủi ro phải có căn cứ. Người phê duyệt cần hiểu kịch bản, tác động, biện pháp hiện có, rủi ro còn lại, thời hạn chấp nhận và điều kiện xem xét lại. Không nên coi việc một nhóm kỹ thuật chưa có ngân sách hoặc chưa khắc phục được điểm yếu là bằng chứng rằng tổ chức đã chấp nhận rủi ro.

## 5. Đặt mục tiêu đo lường được

Một mục tiêu an toàn thông tin hữu ích cần mô tả kết quả mong muốn, phạm vi, chủ sở hữu, thời hạn và cách đo. Chỉ số nên giúp người ra quyết định nhận biết liệu hoạt động kinh doanh có đang được bảo vệ ở mức đã thống nhất hay không.

Có thể kết hợp ba nhóm chỉ số:

- **Chỉ số kết quả hoặc hiệu suất (KPI):** cho biết dịch vụ hay quy trình đang đạt mục tiêu đến đâu, ví dụ tỷ lệ giao dịch hoàn tất, thời gian gián đoạn hoặc thời gian khôi phục thực tế.
- **Chỉ số rủi ro chính (KRI):** cảnh báo mức phơi nhiễm hoặc xu hướng rủi ro, ví dụ số tài khoản đặc quyền chưa được rà soát, số hệ thống trọng yếu có lỗ hổng nghiêm trọng quá hạn hoặc mức tập trung vào một nhà cung cấp.
- **Chỉ số hiệu quả kiểm soát:** cho biết biện pháp đã thiết kế có được thực hiện và có tác dụng hay không, ví dụ tỷ lệ tài khoản trọng yếu bật xác thực đa yếu tố, tỷ lệ bản sao lưu được kiểm thử khôi phục hoặc tỷ lệ thay đổi có phê duyệt.

Ví dụ minh họa cho một dịch vụ giao dịch:

| Mục tiêu | Chỉ số có thể theo dõi | Cách sử dụng kết quả |
|---|---|---|
| Duy trì dịch vụ theo cam kết | Thời gian sẵn sàng; số phút gián đoạn ngoài kế hoạch | Đối chiếu với cam kết dịch vụ và ngưỡng tác động đã phê duyệt. |
| Khôi phục hoạt động sau sự cố | Thời gian khôi phục thực tế; kết quả diễn tập khôi phục | Xác định phương án dự phòng có đáp ứng RTO/RPO đã thống nhất hay không. |
| Giảm nguy cơ chiếm quyền tài khoản | Tỷ lệ tài khoản trọng yếu dùng xác thực mạnh; số đăng nhập bất thường được điều tra | Ưu tiên xử lý các tài khoản và hành vi có thể gây tác động lớn. |
| Bảo đảm tính toàn vẹn giao dịch | Số sai lệch đối soát; số thay đổi dữ liệu bất thường | Phát hiện lỗi hoặc hành vi có thể làm sai kết quả kinh doanh. |

Chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất đo, người chịu trách nhiệm và ngưỡng hành động. Ví dụ, “100% hệ thống an toàn” không có định nghĩa vận hành rõ ràng và dễ tạo cảm giác an toàn giả. Một chỉ số tốt phải giúp người xem hiểu điều gì đang được đo, giới hạn của phép đo và cần làm gì khi kết quả vượt ngưỡng.

Không nên tối ưu một chỉ số đơn lẻ mà bỏ qua kết quả tổng thể. Chẳng hạn, giảm thời gian vá lỗi có thể là tiến bộ, nhưng nếu thay đổi gây gián đoạn dịch vụ trọng yếu thì mục tiêu kinh doanh vẫn bị ảnh hưởng. Cần xem xét đồng thời hiệu quả kiểm soát, độ ổn định vận hành và tác động đến khách hàng.

## 6. Phân định trách nhiệm để mục tiêu được bảo vệ

Mục tiêu kinh doanh thường đi qua nhiều đơn vị. Nếu không phân định trách nhiệm, các nhóm có thể cho rằng bộ phận an toàn thông tin hoặc công nghệ thông tin chịu toàn bộ trách nhiệm, trong khi quyết định về tác động kinh doanh, mức chấp nhận rủi ro và ưu tiên nguồn lực thuộc về chủ thể khác.

Một mô hình trách nhiệm phổ biến gồm:

| Vai trò | Trách nhiệm chính |
|---|---|
| Hội đồng quản trị hoặc lãnh đạo cấp cao | Phê duyệt định hướng và khẩu vị rủi ro; giám sát rủi ro trọng yếu; bảo đảm có nguồn lực và cơ chế giải trình. |
| Chủ sở hữu mục tiêu hoặc quy trình kinh doanh | Xác định yêu cầu nghiệp vụ; đánh giá tác động; sở hữu rủi ro đối với hoạt động; đề xuất hoặc phê duyệt xử lý trong thẩm quyền. |
| Bộ phận an toàn thông tin và quản trị rủi ro | Xây dựng phương pháp; tư vấn đánh giá; theo dõi hồ sơ rủi ro; hướng dẫn kiểm soát và báo cáo xu hướng. |
| Bộ phận công nghệ thông tin và vận hành | Triển khai, vận hành và bảo trì kiểm soát; giám sát hệ thống; lưu bằng chứng; báo cáo sự cố và điểm yếu. |
| Pháp chế, quyền riêng tư và tuân thủ | Diễn giải nghĩa vụ pháp lý, quy định và hợp đồng; tư vấn yêu cầu cần đáp ứng. |
| Kiểm toán nội bộ hoặc chức năng đảm bảo độc lập | Đánh giá độc lập thiết kế và hiệu quả của governance, quản lý rủi ro và kiểm soát. |

Phân công thực tế có thể khác nhau theo quy mô và cơ cấu tổ chức. Điều quan trọng là phải xác định rõ ai chịu trách nhiệm cuối cùng đối với rủi ro, ai thực hiện công việc, ai được tham vấn và ai cần được thông báo. Người vận hành một kiểm soát có thể không có thẩm quyền chấp nhận rủi ro kinh doanh mà kiểm soát đó chưa xử lý hết.

## 7. Tình huống thực hành: bảo vệ dịch vụ đặt hàng trực tuyến

Một doanh nghiệp bán lẻ đặt mục tiêu tăng doanh số qua kênh trực tuyến và duy trì khả năng xử lý đơn hàng trong các đợt khuyến mại. Dịch vụ bao gồm trang bán hàng, tài khoản khách hàng, cơ sở dữ liệu đơn hàng, tích hợp thanh toán, hệ thống quản lý kho và nhà cung cấp hạ tầng đám mây.

### Xác định điều cần bảo vệ

Mục tiêu kinh doanh là khách hàng có thể tìm sản phẩm, đặt hàng và thanh toán; đơn hàng được ghi nhận chính xác; bộ phận kho nhận được thông tin kịp thời. Các điều kiện an toàn tương ứng gồm:

- Dịch vụ sẵn sàng trong khoảng thời gian kinh doanh đã cam kết.
- Thông tin đơn hàng, giá và trạng thái thanh toán toàn vẹn.
- Dữ liệu cá nhân và thông tin xác thực chỉ được truy cập theo thẩm quyền.
- Hoạt động quản trị và thay đổi quan trọng có thể truy vết.
- Có khả năng khôi phục dữ liệu và dịch vụ khi xảy ra sự cố.

### Phân tích kịch bản

Giả sử tài khoản quản trị của một nhà cung cấp bị lộ. Kẻ tấn công sử dụng tài khoản này để thay đổi cấu hình dịch vụ và truy cập dữ liệu đơn hàng. Hậu quả có thể gồm gián đoạn bán hàng, sai lệch đơn hàng, lộ thông tin khách hàng, chi phí điều tra và khắc phục, khiếu nại, cũng như ảnh hưởng đến uy tín.

Đánh giá không chỉ hỏi “hệ thống có bị tấn công không?” mà cần xác định:

1. Tài khoản đó có quyền gì và có thể tác động đến những dịch vụ nào?
2. Có cơ chế xác thực mạnh, giới hạn quyền và rà soát truy cập không?
3. Thay đổi cấu hình có được ghi nhận, cảnh báo và phê duyệt không?
4. Dữ liệu có bản sao lưu tách biệt và đã kiểm thử khôi phục không?
5. Hợp đồng với nhà cung cấp quy định trách nhiệm thông báo, điều tra và hỗ trợ ứng phó ra sao?
6. Nếu sự cố xảy ra trong giờ cao điểm, tác động tài chính và vận hành có thể đạt mức nào?

### Quyết định quản trị

Chủ sở hữu dịch vụ phối hợp với an toàn thông tin, công nghệ thông tin, pháp chế và nhà cung cấp để xác định phương án. Các biện pháp có thể gồm tài khoản riêng cho từng quản trị viên, xác thực đa yếu tố, quyền tối thiểu, giới hạn truy cập quản trị, ghi nhật ký tập trung, cảnh báo thay đổi bất thường, quy trình phê duyệt thay đổi và kiểm thử khôi phục định kỳ.

Sau khi áp dụng biện pháp, tổ chức đánh giá rủi ro còn lại. Ví dụ, rủi ro từ lỗi cấu hình của nhà cung cấp vẫn có thể tồn tại dù tài khoản đã được bảo vệ. Chủ sở hữu rủi ro cần quyết định có chấp nhận phần rủi ro đó trong giới hạn thẩm quyền hay cần bổ sung kiểm soát, thay đổi kiến trúc hoặc điều chỉnh hợp đồng. Quyết định phải nêu rõ căn cứ, người phê duyệt, thời hạn và điều kiện đánh giá lại.

### Bằng chứng cần lưu

Để chứng minh mục tiêu được quản trị, tổ chức có thể lưu:

- Tài liệu mô tả mục tiêu kinh doanh, phạm vi dịch vụ và các phụ thuộc trọng yếu.
- Hồ sơ phân loại tài sản, chủ sở hữu và đánh giá tác động.
- Hồ sơ rủi ro, phương án xử lý và phê duyệt rủi ro còn lại.
- Danh sách tài khoản đặc quyền, kết quả rà soát quyền và cấu hình xác thực.
- Nhật ký thay đổi, biên bản phê duyệt và kết quả giám sát.
- Kết quả kiểm thử sao lưu, khôi phục và diễn tập ứng phó sự cố.
- Báo cáo chỉ số, sự cố, ngoại lệ và hành động khắc phục.

Bằng chứng cần có nguồn gốc, thời điểm, người chịu trách nhiệm và khả năng truy xuất. Một chính sách được ban hành nhưng không có hồ sơ triển khai hoặc kết quả kiểm tra chưa đủ để chứng minh kiểm soát đang hoạt động hiệu quả.

## 8. Những sai lầm thường gặp

**Bắt đầu từ công cụ thay vì mục tiêu.** Tổ chức mua một sản phẩm bảo mật rồi tìm cách biện minh cho việc sử dụng. Cách làm này dễ bỏ sót rủi ro quan trọng và không chứng minh được giá trị đầu tư. Hãy bắt đầu từ hoạt động cần bảo vệ, kịch bản rủi ro và kết quả mong muốn.

**Đồng nhất tuân thủ với an toàn.** Đạt một yêu cầu kiểm tra hoặc có đủ tài liệu chính sách không đồng nghĩa mọi rủi ro kinh doanh đã được kiểm soát. Tuân thủ là một phần của governance; tổ chức vẫn cần đánh giá bối cảnh, phụ thuộc và rủi ro thực tế.

**Giao toàn bộ trách nhiệm cho bộ phận kỹ thuật.** Nhóm kỹ thuật có thể vận hành kiểm soát nhưng không phải lúc nào cũng hiểu đầy đủ mức độ chấp nhận gián đoạn, tổn thất khách hàng hay nghĩa vụ kinh doanh. Chủ sở hữu nghiệp vụ phải tham gia quyết định.

**Đo số lượng hoạt động thay cho kết quả.** Số lượng bản vá, khóa đào tạo hoặc cảnh báo được xử lý không tự động cho biết mục tiêu kinh doanh được bảo vệ tốt hơn. Cần liên kết chỉ số hoạt động với mức giảm rủi ro và tác động thực tế.

**Chấp nhận rủi ro mà không có thẩm quyền hoặc thời hạn.** Một ngoại lệ kéo dài, không có người chịu trách nhiệm và không có điều kiện xem xét lại sẽ làm suy yếu khả năng giải trình. Mọi quyết định chấp nhận cần đúng cấp phê duyệt và có mốc đánh giá.

**Không cập nhật khi hoạt động thay đổi.** Sáp nhập, chuyển dịch vụ lên đám mây, thay nhà cung cấp, mở rộng thị trường hoặc thay đổi dữ liệu sử dụng đều có thể làm thay đổi tác động và mức rủi ro. Mục tiêu, kiểm soát và hồ sơ rủi ro cần được xem xét lại tương ứng.

## 9. Câu hỏi tự kiểm tra

1. Vì sao mục tiêu “triển khai xác thực đa yếu tố” chưa đủ để mô tả một mục tiêu governance?
2. Một dịch vụ thanh toán có thể bị ảnh hưởng như thế nào nếu tính toàn vẹn dữ liệu không được bảo vệ?
3. Ai nên chịu trách nhiệm chấp nhận rủi ro còn lại có thể làm gián đoạn một quy trình kinh doanh trọng yếu? Vì sao?
4. Hãy nêu một KPI, một KRI và một chỉ số hiệu quả kiểm soát có thể dùng để theo dõi dịch vụ đặt hàng trực tuyến.
5. Khi nhà cung cấp thay đổi kiến trúc dịch vụ, những phần nào trong đánh giá rủi ro và governance cần được xem xét lại?

## Kết luận

Bảo vệ mục tiêu kinh doanh đòi hỏi tổ chức nhìn an toàn thông tin từ góc độ giá trị và hoạt động cần duy trì. Mục tiêu kinh doanh định hướng việc xác định tài sản và phụ thuộc; phân tích tác động giúp nhận diện rủi ro cần ưu tiên; khẩu vị rủi ro định hướng quyết định xử lý; phân công trách nhiệm và chỉ số giúp theo dõi kết quả; bằng chứng hỗ trợ giải trình, kiểm toán và cải tiến. Khi các yếu tố này được liên kết, an toàn thông tin trở thành một phần của quá trình ra quyết định và duy trì hoạt động của tổ chức.
