# Điều kiện xem xét lại

Quyết định chấp nhận rủi ro được đưa ra dựa trên bối cảnh, dữ liệu và các kiểm soát tại thời điểm phê duyệt. Theo thời gian, hệ thống có thể thay đổi, nhà cung cấp có thể phát sinh sự cố, mối đe dọa có thể trở nên nghiêm trọng hơn, hoặc biện pháp bù trừ không còn hoạt động. Một quyết định từng phù hợp vì thế có thể không còn phù hợp với mức phơi nhiễm hiện tại.

**Điều kiện xem xét lại quyết định chấp nhận rủi ro** là những mốc thời gian, dấu hiệu hoặc thay đổi đã được xác định trước, khi xuất hiện thì tổ chức phải đánh giá lại cơ sở, phạm vi, điều kiện và hiệu lực của quyết định acceptance. Việc xem xét lại xác định liệu tổ chức có thể tiếp tục duy trì rủi ro theo quyết định cũ, cần sửa đổi điều kiện, phải trình phê duyệt lại, hay cần chuyển sang phương án xử lý khác.

Trong SECURITY_GOVERNANCE_RISK, các điều kiện xem xét lại giúp bảo đảm rủi ro được chấp nhận tiếp tục phù hợp với khẩu vị, giới hạn, nghĩa vụ và năng lực chịu đựng của tổ chức. Chúng cũng tạo cơ chế để chủ sở hữu rủi ro phát hiện sớm khi cơ sở phê duyệt đã thay đổi, từ đó báo cáo, xử lý và lưu bằng chứng có thể kiểm toán.

## 1. Vì sao quyết định acceptance cần được xem xét lại?

Acceptance không phải là trạng thái cố định. Nó là quyết định có điều kiện, được đưa ra trên cơ sở một kịch bản và một tập giả định cụ thể. Nếu giả định không còn đúng, quyết định cần được đánh giá lại.

Ví dụ, tổ chức chấp nhận tạm thời rủi ro của một máy chủ cũ vì máy chủ được cô lập mạng, không lưu dữ liệu mới và có giám sát tăng cường. Sau đó, một thay đổi kiến trúc khiến máy chủ được kết nối với hệ thống mới. Phạm vi phơi lộ đã thay đổi, nên quyết định cũ không còn phản ánh đúng rủi ro hiện tại.

Việc xem xét lại giúp:

- Phát hiện các giả định đã lỗi thời hoặc không còn đúng.
- Xác định rủi ro có tăng, giảm hoặc thay đổi bản chất.
- Kiểm tra các biện pháp bù trừ còn hoạt động và đủ hiệu quả.
- Bảo đảm quyết định vẫn nằm trong khẩu vị và giới hạn đã phê duyệt.
- Phát hiện điều kiện chấp nhận bị vi phạm hoặc sắp hết hạn.
- Xem xét nghĩa vụ pháp lý, quy định và hợp đồng mới.
- Xác định có cần thay đổi chủ sở hữu, thẩm quyền hoặc nguồn lực.
- Ngăn quyết định tạm thời tiếp tục tồn tại vô thời hạn.
- Cung cấp bằng chứng cho lãnh đạo, kiểm toán và các bên liên quan.

Không phải mọi trigger đều tự động làm quyết định acceptance mất hiệu lực. Trigger là dấu hiệu bắt buộc phải đánh giá; kết quả đánh giá mới xác định nên duy trì, sửa đổi, thu hồi hay thay thế quyết định.

## 2. Hai cơ chế xem xét: định kỳ và theo sự kiện

Tổ chức nên kết hợp rà soát theo lịch với rà soát khi xuất hiện thay đổi quan trọng.

### Rà soát định kỳ

Rà soát định kỳ được thực hiện theo chu kỳ đã quy định trong quyết định, chính sách hoặc quy trình quản trị rủi ro. Mục tiêu là kiểm tra quyết định vẫn còn phù hợp ngay cả khi chưa có sự kiện bất thường rõ ràng.

Chu kỳ có thể phụ thuộc vào:

- Mức rủi ro còn lại và mức độ nhạy cảm của tài sản.
- Thời hạn chấp nhận và tiến độ kế hoạch xử lý.
- Tốc độ thay đổi của công nghệ và môi trường đe dọa.
- Tần suất kiểm thử và khả năng thu thập bằng chứng.
- Yêu cầu pháp lý, quy định, hợp đồng và chính sách nội bộ.
- Mức độ phụ thuộc vào nhà cung cấp hoặc hệ thống bên ngoài.

Tổ chức có thể rà soát hàng tháng, hàng quý, nửa năm hoặc theo chu kỳ khác đã được phê duyệt. Không có một chu kỳ duy nhất phù hợp cho mọi quyết định. Rủi ro cao, thời hạn ngắn hoặc kiểm soát dễ thay đổi thường cần được xem xét thường xuyên hơn.

### Rà soát theo sự kiện

Rà soát theo sự kiện được kích hoạt khi có dấu hiệu cho thấy cơ sở đánh giá hoặc điều kiện acceptance đã thay đổi. Việc này có thể cần thực hiện ngay, không chờ đến kỳ rà soát tiếp theo.

Các sự kiện thường gặp:

- Sự cố hoặc dấu hiệu khai thác mới.
- Thay đổi hệ thống, kiến trúc, cấu hình hoặc luồng dữ liệu.
- Kiểm soát bù trừ thất bại hoặc suy giảm.
- Thay đổi nhà cung cấp, hợp đồng hoặc mức phụ thuộc.
- Thay đổi pháp luật, quy định hoặc nghĩa vụ.
- Rủi ro tăng hoặc vượt ngưỡng KRI.
- Thay đổi khẩu vị, giới hạn hoặc năng lực chịu đựng.
- Quyết định sắp hết hạn hoặc kế hoạch xử lý bị chậm.

### So sánh hai cơ chế

| Tiêu chí | Rà soát định kỳ | Rà soát theo sự kiện |
|---|---|---|
| Thời điểm | Theo lịch được xác định trước | Khi trigger xuất hiện |
| Mục tiêu | Xác nhận quyết định còn phù hợp | Đánh giá tác động của thay đổi cụ thể |
| Đầu vào | KRI, bằng chứng kiểm soát, tiến độ và bối cảnh hiện tại | Sự kiện, thay đổi, cảnh báo hoặc thông tin mới |
| Mức độ khẩn cấp | Theo chu kỳ và mức rủi ro | Phụ thuộc tác động và thời hạn của trigger |
| Kết quả | Duy trì, sửa đổi, gia hạn, thu hồi hoặc chuyển phương án | Có thể yêu cầu hành động ngay và phê duyệt lại |

Rà soát định kỳ không thay thế rà soát theo sự kiện. Một quyết định được kiểm tra tháng trước vẫn cần được đánh giá lại khi phát hiện sự cố nghiêm trọng hôm nay.

## 3. Các nhóm điều kiện kích hoạt xem xét lại

Tổ chức nên định nghĩa trigger theo nhóm để chủ sở hữu rủi ro biết điều gì cần theo dõi và báo cáo.

### 3.1. Thay đổi về mối đe dọa và điểm yếu

Các dấu hiệu cho thấy kịch bản rủi ro có thể trở nên dễ xảy ra hơn:

- Xuất hiện lỗ hổng nghiêm trọng trong thành phần thuộc phạm vi.
- Có mã khai thác hoặc chiến dịch tấn công nhắm vào công nghệ tổ chức đang sử dụng.
- Phát hiện hành vi dò quét, truy cập trái phép hoặc dấu hiệu xâm nhập.
- Tài khoản, khóa, chứng thư hoặc thông tin xác thực bị lộ.
- Mối đe dọa chuyển từ lý thuyết sang đang được khai thác thực tế.
- Một điểm yếu mới được phát hiện trong chuỗi phụ thuộc.
- Mô hình tấn công thay đổi khiến giả định ban đầu không còn phù hợp.

Ví dụ: acceptance được phê duyệt với giả định rằng một giao diện quản trị không thể truy cập từ Internet. Kết quả rà soát mới phát hiện cấu hình mạng đã mở giao diện đó. Đây là trigger cần đánh giá lại ngay.

### 3.2. Sự cố, near miss và phát hiện kiểm toán

Các sự kiện có thể cho thấy rủi ro đã hiện thực hóa hoặc kiểm soát không hiệu quả:

- Sự cố an toàn thông tin xảy ra trên tài sản thuộc phạm vi hoặc hệ thống tương tự.
- Có near miss, tức tình huống suýt gây sự cố nhưng được ngăn chặn trước khi tạo hậu quả.
- Kiểm thử xâm nhập phát hiện khả năng khai thác mà đánh giá trước chưa ghi nhận.
- Kiểm toán phát hiện kiểm soát không được vận hành hoặc bằng chứng không đáng tin cậy.
- Khiếu nại của khách hàng hoặc thông tin từ đối tác cho thấy tác động chưa được đánh giá.
- Phát hiện nội bộ cho thấy phạm vi ảnh hưởng lớn hơn giả định.

Sự cố trên hệ thống khác cũng có thể là trigger nếu hệ thống đó dùng cùng công nghệ, nhà cung cấp, cấu hình hoặc mô hình vận hành. Cần đánh giá mức độ tương đồng trước khi kết luận.

### 3.3. Thay đổi tài sản, hệ thống và kiến trúc

Các thay đổi có thể làm thay đổi phạm vi hoặc mức phơi lộ:

- Hệ thống được kết nối với mạng, ứng dụng hoặc môi trường mới.
- Chuyển đổi lên cloud, thay đổi vùng lưu trữ hoặc kiến trúc triển khai.
- Tích hợp API, thêm chức năng hoặc thay đổi luồng dữ liệu.
- Mở rộng số lượng người dùng, khách hàng hoặc tài khoản đặc quyền.
- Tăng loại dữ liệu, độ nhạy cảm hoặc khối lượng dữ liệu xử lý.
- Thay đổi cấu hình bảo mật, phân đoạn mạng hoặc cơ chế xác thực.
- Tài sản hết hỗ trợ, hết vòng đời hoặc thay đổi chủ sở hữu.
- Mở rộng phạm vi sử dụng ngoài mục đích được phê duyệt.

Một thay đổi nhỏ về kỹ thuật có thể tạo ảnh hưởng lớn nếu nó làm mất giả định quan trọng trong quyết định acceptance.

### 3.4. Thay đổi kiểm soát và biện pháp bù trừ

Acceptance thường dựa vào các kiểm soát để giữ rủi ro trong giới hạn. Cần xem xét lại khi:

- Kiểm soát bù trừ bị tắt, lỗi hoặc mất khả năng vận hành.
- Phạm vi bao phủ của EDR, MFA, DLP, SIEM hoặc công cụ giám sát giảm.
- Quy trình rà soát quyền hoặc vá lỗi bị bỏ lỡ.
- Kết quả kiểm thử cho thấy kiểm soát không phát hiện hoặc ngăn được hành vi dự kiến.
- Nhân sự vận hành hoặc người trực cảnh báo không còn được bố trí.
- Log không được thu thập, lưu giữ hoặc bảo vệ như cam kết.
- Quyền truy cập khẩn cấp không được thu hồi đúng hạn.
- Kiểm soát phụ thuộc vào một nhà cung cấp hoặc hệ thống đang gặp sự cố.

Nếu điều kiện phê duyệt yêu cầu một kiểm soát phải hoạt động liên tục, việc kiểm soát đó mất hiệu lực có thể cần kích hoạt hành động khẩn cấp trước khi hoàn tất đánh giá lại.

### 3.5. Thay đổi nhà cung cấp và chuỗi cung ứng

Các trigger gồm:

- Thay nhà cung cấp hoặc nhà thầu phụ.
- Nhà cung cấp thay đổi địa điểm xử lý, lưu trữ hoặc truy cập dữ liệu.
- Thay đổi điều khoản hợp đồng, SLA hoặc quyền kiểm toán.
- Nhà cung cấp thông báo sự cố, lỗ hổng hoặc vi phạm bảo mật.
- Nhà cung cấp mất chứng nhận hoặc không đáp ứng cam kết kiểm soát.
- Mức phụ thuộc tăng hoặc phương án thay thế không còn khả thi.
- Không nhận được bằng chứng giám sát hoặc thông báo đúng hạn.

Acceptance của tổ chức không thể dựa vào giả định rằng nhà cung cấp sẽ duy trì kiểm soát nếu hợp đồng, bằng chứng hoặc năng lực thực tế đã thay đổi.

### 3.6. Thay đổi pháp luật, quy định và hợp đồng

Rà soát lại khi:

- Có quy định mới hoặc sửa đổi ảnh hưởng đến hoạt động.
- Cơ quan có thẩm quyền ban hành hướng dẫn hoặc yêu cầu áp dụng.
- Hợp đồng mới đặt ra yêu cầu bảo mật, thời hạn thông báo hoặc quyền kiểm tra khác.
- Thay đổi vai trò xử lý dữ liệu hoặc phạm vi chuyển dữ liệu.
- Điều kiện cấp phép hoặc tiêu chuẩn ngành thay đổi.
- Có khiếu nại, tranh chấp hoặc yêu cầu chính thức.
- Chính sách nội bộ hoặc cam kết với khách hàng được cập nhật.

Pháp chế và tuân thủ cần xác định nghĩa vụ thực tế, ngày có hiệu lực và thời điểm tổ chức phải đáp ứng. Không nên chờ đến kỳ rà soát nếu thời hạn tuân thủ ngắn hơn chu kỳ đó.

### 3.7. Thay đổi khẩu vị, giới hạn và năng lực chịu đựng

Acceptance có thể không còn phù hợp khi:

- Lãnh đạo thay đổi khẩu vị rủi ro hoặc mức dung sai.
- Giới hạn hoạt động được điều chỉnh.
- Tổ chức mất nguồn lực hoặc năng lực phục hồi.
- Tác động tổng hợp của các rủi ro khác tăng lên.
- Một dịch vụ trở thành dịch vụ trọng yếu.
- Tổ chức mở rộng thị trường hoặc thay đổi chiến lược.
- Mức tập trung vào nhà cung cấp, công nghệ hoặc khu vực tăng.

Một rủi ro riêng lẻ có thể không thay đổi, nhưng tổng mức phơi nhiễm của tổ chức có thể đã tăng đến mức cần xem xét lại.

### 3.8. Trigger từ điều kiện của chính quyết định

Đây là các trigger được ghi trực tiếp trong hồ sơ acceptance:

- Đến ngày hết hạn hoặc ngày rà soát.
- Không hoàn thành mốc xử lý theo kế hoạch.
- KRI vượt ngưỡng cảnh báo hoặc giới hạn.
- Biện pháp bù trừ không còn được duy trì.
- Phạm vi sử dụng vượt phạm vi được chấp nhận.
- Chủ sở hữu rủi ro hoặc người phê duyệt thay đổi.
- Điều kiện tiên quyết không còn đúng.
- Sự kiện chấm dứt hoặc điều kiện thu hồi được kích hoạt.

Những trigger này cần được gắn với người nhận cảnh báo và hành động cụ thể ngay từ lúc phê duyệt.

## 4. Phân loại mức độ khẩn cấp của trigger

Không phải mọi thay đổi đều cần cùng tốc độ phản ứng. Tổ chức có thể phân loại trigger theo mức độ ảnh hưởng, khả năng rủi ro tăng và thời hạn phải hành động.

| Mức | Tình huống minh họa | Hành động ban đầu |
|---|---|---|
| Khẩn cấp | Có dấu hiệu khai thác, sự cố đang diễn ra, kiểm soát thiết yếu mất hiệu lực hoặc điều kiện acceptance trọng yếu bị vi phạm | Thông báo ngay, áp dụng biện pháp hạn chế, kích hoạt ứng phó và chuyển cấp |
| Cao | Lỗ hổng nghiêm trọng, thay đổi phạm vi lớn, nghĩa vụ mới có thời hạn gần hoặc KRI vượt giới hạn | Đánh giá ưu tiên, xác định biện pháp tạm thời và trình quyết định theo thời hạn ngắn |
| Trung bình | Thay đổi nhà cung cấp, kiểm soát suy giảm một phần hoặc xu hướng KRI tăng | Đánh giá trong chu kỳ ưu tiên, giao chủ sở hữu và thời hạn |
| Theo lịch | Đến ngày rà soát định kỳ hoặc đến mốc kế hoạch | Thực hiện rà soát theo quy trình và cập nhật hồ sơ |

Mức phân loại và thời hạn phản hồi cụ thể phải được tổ chức phê duyệt. Nếu có nguy cơ gây hại tức thời hoặc nghĩa vụ thông báo có thời hạn ngắn, cần ưu tiên hành động phù hợp ngay cả khi mức trigger chưa được phân loại trước.

### Phân biệt trigger với kết luận

Một cảnh báo về lỗ hổng không tự động chứng minh hệ thống đã bị xâm nhập. Một thay đổi hợp đồng không tự động làm acceptance sai. Trigger yêu cầu tổ chức xác minh và đánh giá tác động. Trong lúc xác minh, có thể cần áp dụng biện pháp tạm thời để tránh rủi ro vượt khỏi giới hạn.

## 5. Xác định điều kiện xem xét lại ngay từ khi phê duyệt

Để tránh phụ thuộc vào trí nhớ hoặc cách hiểu cá nhân, hồ sơ acceptance cần ghi rõ trigger ngay từ đầu.

### Thành phần của một trigger có thể vận hành

Mỗi trigger nên mô tả:

- **Sự kiện:** điều gì cần xảy ra hoặc thay đổi?
- **Phạm vi:** tài sản, dịch vụ, dữ liệu hoặc kiểm soát nào liên quan?
- **Nguồn phát hiện:** hệ thống, báo cáo, kiểm toán, nhà cung cấp hoặc người chịu trách nhiệm nào cung cấp thông tin?
- **Ngưỡng:** mức nào làm trigger được kích hoạt?
- **Chủ sở hữu:** ai theo dõi và xác minh?
- **Thời hạn phản hồi:** cần thông báo hoặc đánh giá trong bao lâu?
- **Hành động ban đầu:** có cần hạn chế truy cập, tăng giám sát hoặc dừng thay đổi không?
- **Tuyến chuyển cấp:** ai phải nhận thông tin và ai có quyền quyết định?
- **Bằng chứng:** cần lưu dữ liệu hoặc hồ sơ nào?

### Ví dụ định nghĩa trigger

| Trigger | Nguồn phát hiện | Hành động ban đầu | Chủ sở hữu |
|---|---|---|---|
| Phát hiện lỗ hổng nghiêm trọng trên máy chủ được chấp nhận | Quản lý lỗ hổng và thông báo nhà cung cấp | Xác minh khả năng ảnh hưởng, áp dụng biện pháp bù trừ và chuyển cấp | Chủ sở hữu hệ thống |
| Tài khoản đặc quyền không còn MFA | IAM/PAM và báo cáo kiểm soát | Hạn chế hoặc thu hồi quyền theo quy trình, đánh giá rủi ro | ATTT và vận hành |
| KRI vượt ngưỡng trong hai kỳ liên tiếp | Dashboard quản trị rủi ro | Mở đánh giá lại và trình chủ sở hữu rủi ro | Chủ sở hữu rủi ro |
| Nhà cung cấp thông báo sự cố ảnh hưởng dữ liệu | Kênh thông báo nhà cung cấp | Kích hoạt quy trình sự cố và rà soát nghĩa vụ | Quản lý nhà cung cấp |
| Đến ngày hết hạn acceptance | Hệ thống theo dõi quyết định | Đánh giá lại và trình gia hạn hoặc đóng trước hạn | Chủ sở hữu rủi ro |

Các ngưỡng trong ví dụ cần được điều chỉnh theo bối cảnh và quy chế nội bộ. Không nên sử dụng một số ngày, số lần hoặc mức độ chung cho mọi loại rủi ro.

## 6. Quy trình xem xét lại quyết định acceptance

Khi trigger xuất hiện, tổ chức cần có quy trình để xác định điều gì đã thay đổi và quyết định tiếp theo.

### Bước 1: Ghi nhận trigger

Tạo bản ghi về sự kiện, thời điểm, nguồn phát hiện, người báo cáo, phạm vi ban đầu và quyết định acceptance liên quan. Nếu có nhiều quyết định cùng phụ thuộc vào một tài sản hoặc nhà cung cấp, cần liên kết các hồ sơ.

### Bước 2: Phân loại mức khẩn cấp

Xác định sự kiện có đang diễn ra, có khả năng gây tác động ngay, làm mất kiểm soát thiết yếu hoặc kích hoạt nghĩa vụ có thời hạn hay không. Chuyển cấp và áp dụng biện pháp khẩn cấp theo quy trình nếu cần.

### Bước 3: Xác minh thông tin

Kiểm tra bằng chứng, loại bỏ cảnh báo sai và xác định điều đã biết, chưa biết. Ghi lại giả định, giới hạn dữ liệu và mức độ tin cậy. Không trì hoãn biện pháp bảo vệ cần thiết chỉ vì chưa có kết luận điều tra cuối cùng.

### Bước 4: So sánh với cơ sở phê duyệt ban đầu

Rà soát kịch bản, phạm vi, giả định, mức rủi ro, kiểm soát bù trừ, khẩu vị, điều kiện và thời hạn trong quyết định cũ. Xác định chính xác phần nào đã thay đổi.

### Bước 5: Đánh giá lại rủi ro

Đánh giá lại khả năng xảy ra, tác động, hiệu quả kiểm soát và rủi ro còn lại theo phương pháp hiện hành. Nếu trigger làm thay đổi phạm vi, cần cập nhật tài sản, dữ liệu, nhà cung cấp và bên liên quan.

### Bước 6: Rà soát nghĩa vụ và khẩu vị

Xác định thay đổi có ảnh hưởng đến pháp luật, quy định, hợp đồng, chính sách, khẩu vị, giới hạn hoặc năng lực chịu đựng không. Tham vấn pháp chế, tuân thủ, quyền riêng tư hoặc chức năng chuyên môn khi cần.

### Bước 7: Đề xuất kết quả

Chủ sở hữu rủi ro có thể đề xuất:

- Duy trì acceptance với căn cứ và điều kiện hiện tại.
- Duy trì nhưng sửa đổi biện pháp bù trừ, phạm vi hoặc tần suất giám sát.
- Rút ngắn thời hạn hoặc bổ sung mốc xử lý.
- Trình phê duyệt lại do mức rủi ro hoặc thẩm quyền thay đổi.
- Thu hồi acceptance và chuyển sang giảm thiểu, tránh hoặc chia sẻ/chuyển giao.
- Tạm dừng hoạt động trong khi xử lý nếu rủi ro không còn phù hợp.

### Bước 8: Phê duyệt theo thẩm quyền

Trình người có quyền quyết định với hồ sơ cập nhật, lý do, phương án, điều kiện và ý kiến tham vấn. Nếu quyết định cũ đã hết hạn hoặc trigger làm điều kiện chấp nhận mất hiệu lực, không được tiếp tục viện dẫn quyết định cũ như phê duyệt hiện hành.

### Bước 9: Cập nhật hồ sơ và truyền đạt

Ghi nhận kết quả, người phê duyệt, ngày hiệu lực, phạm vi, điều kiện, thời hạn và các hành động. Thông báo cho các đơn vị vận hành, chủ sở hữu kiểm soát, nhà cung cấp hoặc bên liên quan theo phạm vi cần thiết.

### Bước 10: Theo dõi việc thực hiện

Kiểm tra hành động tạm thời và điều kiện mới đã được thực hiện. Theo dõi KRI, thời hạn và các trigger tiếp theo. Nếu hành động không hoàn thành, chuyển cấp và đánh giá lại theo quy trình.

### Luồng xem xét lại

~~~text
Trigger xuất hiện
       |
       v
Ghi nhận và phân loại khẩn cấp
       |
       v
Xác minh bằng chứng, phạm vi
       |
       v
So sánh với cơ sở phê duyệt
       |
       v
Đánh giá lại rủi ro và nghĩa vụ
       |
       v
Đề xuất kết quả xử lý
       |
       v
Phê duyệt đúng thẩm quyền
       |
       v
Cập nhật quyết định và truyền đạt
       |
       v
Theo dõi điều kiện mới
~~~

## 7. Các kết quả có thể có sau khi xem xét

Rà soát không nhất thiết dẫn đến thu hồi acceptance. Kết quả phải phản ánh mức rủi ro và bối cảnh sau khi xác minh trigger.

| Kết quả | Khi phù hợp | Việc cần làm |
|---|---|---|
| Duy trì quyết định | Trigger không làm thay đổi đáng kể cơ sở phê duyệt; điều kiện vẫn được đáp ứng | Ghi căn cứ duy trì và ngày rà soát tiếp theo |
| Duy trì có điều kiện mới | Rủi ro tăng nhẹ hoặc cần bổ sung kiểm soát | Cập nhật điều kiện, KRI, chủ sở hữu và thời hạn |
| Sửa đổi phạm vi/thời hạn | Tài sản, dịch vụ hoặc kế hoạch xử lý thay đổi | Đánh giá lại phạm vi và phê duyệt thay đổi |
| Gia hạn | Mục tiêu xử lý chưa hoàn thành nhưng rủi ro vẫn có thể chấp nhận theo quy chế | Nêu lý do, đánh giá mới và xin phê duyệt trước khi hết hạn |
| Phê duyệt lại | Mức rủi ro, khẩu vị, thẩm quyền hoặc điều kiện quan trọng đã thay đổi | Trình cấp có thẩm quyền theo ma trận hiện hành |
| Thu hồi acceptance | Rủi ro vượt giới hạn, điều kiện trọng yếu bị vi phạm hoặc phương án chấp nhận không còn phù hợp | Dừng dựa vào quyết định cũ và triển khai phương án xử lý |
| Chuyển phương án xử lý | Có biện pháp giảm thiểu, tránh hoặc chia sẻ phù hợp hơn | Lập kế hoạch, chủ sở hữu, thời hạn và bằng chứng |
| Đóng quyết định | Hoạt động kết thúc hoặc rủi ro được loại bỏ theo tiêu chí | Lưu bằng chứng đóng và cập nhật sổ rủi ro |

### Duy trì quyết định

Nếu trigger được xác minh nhưng không làm thay đổi mức rủi ro hoặc điều kiện, tổ chức có thể giữ nguyên acceptance. Hồ sơ vẫn cần ghi nhận trigger, bằng chứng, lý do và người xác nhận.

### Sửa đổi điều kiện

Nếu rủi ro tăng nhưng vẫn có thể quản lý, tổ chức có thể bổ sung giám sát, giới hạn phạm vi, yêu cầu kiểm soát hoặc rút ngắn thời hạn. Thay đổi phải được phê duyệt đúng thẩm quyền và thông báo đến người thực hiện.

### Thu hồi quyết định

Nếu rủi ro vượt khẩu vị hoặc năng lực chịu đựng, nghĩa vụ không cho phép duy trì, hoặc kiểm soát bù trừ trọng yếu không còn hiệu lực, tổ chức cần thu hồi acceptance theo quy trình. Việc thu hồi phải đi kèm hành động xử lý như hạn chế truy cập, tạm dừng, thay thế hoặc giảm thiểu.

## 8. Các điều kiện xem xét lại bắt buộc trong hồ sơ acceptance

Một hồ sơ có thể dùng cấu trúc sau để định nghĩa trigger.

| Trường | Nội dung |
|---|---|
| Mã quyết định acceptance | Liên kết đến quyết định gốc |
| Chủ sở hữu rủi ro | Người chịu trách nhiệm theo dõi |
| Ngày phê duyệt | Thời điểm quyết định có hiệu lực |
| Ngày rà soát định kỳ | Mốc đánh giá theo lịch |
| Ngày hết hạn | Mốc quyết định cần hết hiệu lực nếu không gia hạn |
| Trigger theo sự kiện | Các thay đổi và dấu hiệu cần xem xét lại |
| Ngưỡng kích hoạt | Tiêu chí định tính hoặc định lượng |
| Nguồn giám sát | Hệ thống, báo cáo hoặc người cung cấp thông tin |
| Thời hạn thông báo | Khoảng thời gian để báo cáo trigger |
| Mức khẩn cấp | Cách phân loại và ưu tiên phản hồi |
| Hành động tạm thời | Biện pháp bảo vệ khi đang xác minh |
| Người nhận chuyển cấp | Vai trò hoặc cấp quản lý cần thông báo |
| Điều kiện chấm dứt | Sự kiện làm acceptance phải dừng hoặc đánh giá lại ngay |
| Bằng chứng | Log, báo cáo, biên bản và kết quả rà soát |

### Mẫu trigger có thể điền

~~~text
Mã quyết định:
Rủi ro được chấp nhận:
Chủ sở hữu rủi ro:
Ngày phê duyệt / ngày hết hạn:
Ngày rà soát định kỳ:

Trigger:
Mô tả sự kiện:
Phạm vi tài sản/dịch vụ:
Nguồn phát hiện:
Ngưỡng kích hoạt:
Mức khẩn cấp:
Thời hạn thông báo:
Người chịu trách nhiệm xác minh:
Hành động tạm thời:
Người nhận chuyển cấp:
Bằng chứng cần lưu:

Kết quả xem xét:
Quyết định duy trì/sửa đổi/gia hạn/thu hồi:
Người phê duyệt:
Ngày hiệu lực:
Ngày rà soát tiếp theo:
~~~

## 9. Vai trò và trách nhiệm trong việc xem xét lại

Việc xem xét lại cần có trách nhiệm rõ ràng từ phát hiện trigger đến phê duyệt kết quả.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Chủ sở hữu rủi ro | Theo dõi trigger, mở rà soát, cập nhật đánh giá và đề xuất kết quả |
| Chủ sở hữu tài sản/dịch vụ | Thông báo thay đổi phạm vi, dữ liệu, cấu hình và hoạt động |
| Chủ sở hữu kiểm soát | Báo cáo kiểm soát suy giảm, cung cấp bằng chứng và khôi phục hiệu lực |
| An toàn thông tin/SOC | Phát hiện sự cố, lỗ hổng, thay đổi mối đe dọa và cung cấp bằng chứng kỹ thuật |
| Quản trị rủi ro | Theo dõi lịch rà soát, kiểm tra khẩu vị, giới hạn, phương pháp và chuyển cấp |
| Pháp chế/tuân thủ | Đánh giá thay đổi nghĩa vụ, thời hạn và ràng buộc pháp lý/hợp đồng |
| Quản lý nhà cung cấp | Theo dõi thông báo, thay đổi dịch vụ và bằng chứng từ bên thứ ba |
| Người phê duyệt | Quyết định duy trì, sửa đổi, gia hạn hoặc thu hồi theo thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập cơ chế trigger, hồ sơ và việc thực hiện điều kiện |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Chủ sở hữu rủi ro | ATTT/SOC | Chủ sở hữu kiểm soát | Quản trị rủi ro | Pháp chế/tuân thủ | Người phê duyệt |
|---|---|---|---|---|---|---|
| Theo dõi trigger | A | R | R | C | C | I |
| Ghi nhận sự kiện | A | R | R | C | C | I |
| Đánh giá lại rủi ro | R | C | C | A/C theo quy chế | C | I |
| Rà soát nghĩa vụ | C | C | I | C | R/A | I |
| Đề xuất kết quả | R | C | C | C | C | I |
| Phê duyệt thay đổi | I | C | C | C | C | A |
| Cập nhật và theo dõi | R | R | R | A/C | C | I |

RACI phải được điều chỉnh theo cơ cấu tổ chức. Người phát hiện trigger có trách nhiệm báo cáo theo quy trình, ngay cả khi họ không phải chủ sở hữu rủi ro.

## 10. Liên kết điều kiện xem xét lại với KRI và giám sát

KRI giúp biến trigger thành dấu hiệu có thể theo dõi. Tuy nhiên, không phải mọi trigger đều có thể đo bằng một con số. Tổ chức có thể kết hợp chỉ số định lượng, điều kiện định tính và sự kiện xác nhận.

### KRI định lượng

Ví dụ:

- Số lượng lỗ hổng nghiêm trọng chưa xử lý.
- Tỷ lệ tài khoản đặc quyền không đáp ứng yêu cầu xác thực.
- Thời gian gián đoạn dịch vụ.
- Số lần cảnh báo vượt ngưỡng.
- Tỷ lệ nguồn log quan trọng ngừng gửi.
- Số ngày chậm so với mốc kế hoạch xử lý.
- Tỷ lệ nhà cung cấp trọng yếu chưa hoàn tất đánh giá.

### Trigger định tính

Ví dụ:

- Cơ quan có thẩm quyền ban hành yêu cầu mới.
- Nhà cung cấp thông báo sự cố ảnh hưởng dữ liệu.
- Ban điều hành thay đổi khẩu vị rủi ro.
- Một dịch vụ được xác định là trọng yếu.
- Xuất hiện phương thức tấn công mới làm thay đổi giả định.

### Thiết kế ngưỡng

Mỗi KRI cần có:

- Định nghĩa và công thức đo.
- Nguồn dữ liệu và người chịu trách nhiệm.
- Tần suất thu thập.
- Ngưỡng cảnh báo và ngưỡng chuyển cấp.
- Hành động khi chạm hoặc vượt ngưỡng.
- Quy tắc xử lý dữ liệu thiếu hoặc không đáng tin cậy.

Không nên đặt ngưỡng chỉ để tạo cảm giác có kiểm soát. Ngưỡng cần liên kết với mức rủi ro, thời gian cần phản ứng và năng lực thực tế của tổ chức.

## 11. Thời hạn phản hồi và quản lý quá hạn

Trigger chỉ có tác dụng nếu thông tin được xử lý kịp thời. Tổ chức cần xác định thời hạn cho từng hoạt động:

- Thời gian ghi nhận trigger sau khi phát hiện.
- Thời gian thông báo chủ sở hữu rủi ro.
- Thời gian xác minh dữ kiện ban đầu.
- Thời gian áp dụng biện pháp tạm thời.
- Thời gian hoàn thành đánh giá lại.
- Thời gian trình và phê duyệt quyết định mới.
- Thời gian hoàn thành điều kiện hoặc hành động khắc phục.

Thời hạn cần dựa trên mức khẩn cấp, loại sự kiện, nghĩa vụ và mức độ tác động. Không dùng một SLA nội bộ để thay thế thời hạn bắt buộc theo pháp luật hoặc hợp đồng.

### Khi quá hạn

Nếu không thể hoàn thành rà soát đúng hạn:

1. Chủ sở hữu phải báo cáo lý do và phần việc còn thiếu.
2. Xác định rủi ro trong thời gian chờ và biện pháp tạm thời.
3. Chuyển cấp nếu quyết định cũ sắp hết hạn hoặc điều kiện đã bị vi phạm.
4. Xin quyết định gia hạn hoặc phương án xử lý theo đúng thẩm quyền.
5. Ghi nhận người phê duyệt, thời hạn mới và điều kiện bổ sung.

Không được mặc định acceptance vẫn có hiệu lực sau ngày hết hạn chỉ vì hồ sơ gia hạn đang được xử lý. Tổ chức cần tuân theo điều kiện đã được phê duyệt và quy chế hiện hành.

## 12. Ví dụ thực tế: xem xét lại acceptance khi thay đổi kiến trúc

Một tổ chức đã chấp nhận rủi ro của hệ thống quản lý hồ sơ cũ trong 90 ngày để chờ chuyển đổi. Quyết định yêu cầu máy chủ được cô lập mạng, không đưa dữ liệu mới vào, giới hạn truy cập quản trị và giám sát log tăng cường.

### Trigger xuất hiện

Đội dự án đề xuất kết nối hệ thống cũ với nền tảng báo cáo mới để đồng bộ dữ liệu trong thời gian chuyển đổi. Thay đổi này làm xuất hiện một đường kết nối mới và có thể mở rộng phạm vi truy cập dữ liệu.

### Xác minh và phân loại

Chủ sở hữu hệ thống ghi nhận thay đổi, xác định luồng dữ liệu, tài khoản dịch vụ và quyền truy cập. Quản trị rủi ro liên kết thay đổi với quyết định acceptance hiện hành. ATTT đánh giá đường kết nối, xác thực, mã hóa, phân đoạn và khả năng giám sát. Pháp chế/tuân thủ được tham vấn nếu dữ liệu hoặc nhà cung cấp xử lý thay đổi.

### Đánh giá lại

Giả định “máy chủ được cô lập” không còn đúng. Khả năng xảy ra truy cập trái phép có thể tăng do bề mặt tấn công mở rộng; tác động có thể tăng nếu nền tảng báo cáo truy cập thêm loại dữ liệu. Kiểm soát bù trừ ban đầu chưa được thiết kế cho kết nối mới.

### Các lựa chọn

| Lựa chọn | Đánh giá |
|---|---|
| Giữ nguyên acceptance và kết nối ngay | Không phù hợp vì thay đổi làm sai giả định và chưa có kiểm soát được xác minh |
| Từ chối kết nối | Giữ nguyên phạm vi acceptance cũ, có thể ảnh hưởng tiến độ dự án |
| Thiết kế kết nối có kiểm soát rồi trình phê duyệt lại | Có thể xem xét sau khi đánh giá luồng dữ liệu, tài khoản, giám sát và kiểm thử |
| Thu hồi acceptance và chuyển sang phương án xử lý khác | Cần thiết nếu không thể duy trì rủi ro trong giới hạn |

### Quyết định và theo dõi

Tổ chức tạm hoãn kết nối cho đến khi đánh giá và kiểm thử hoàn tất. Chủ sở hữu rủi ro trình hồ sơ cập nhật, trong đó mô tả phạm vi mới, kiểm soát bổ sung, KRI, thời hạn và cấp phê duyệt. Nếu được chấp thuận, quyết định mới thay thế điều kiện cũ và được theo dõi riêng.

Ví dụ cho thấy trigger có thể xuất hiện từ một thay đổi dự án tưởng như thông thường. Rà soát đúng lúc giúp tổ chức tránh sử dụng một quyết định acceptance cho bối cảnh đã khác.

## 13. Ví dụ thực tế: kiểm soát bù trừ mất hiệu lực

Một quyết định acceptance cho phép duy trì ứng dụng cũ với điều kiện EDR hoạt động trên tất cả máy chủ và log được chuyển về SIEM. Dashboard giám sát phát hiện một máy chủ không gửi telemetry trong nhiều giờ.

Đây là trigger quan trọng vì điều kiện bù trừ về phát hiện có thể đã bị vi phạm. Đội SOC xác minh trạng thái agent, đội vận hành kiểm tra thay đổi gần nhất, chủ sở hữu rủi ro được thông báo và áp dụng biện pháp tạm thời như giới hạn truy cập hoặc cô lập máy chủ nếu cần theo quy trình.

Sau đó, tổ chức đánh giá liệu máy chủ có bị xâm nhập, nguyên nhân telemetry ngừng gửi, thời gian mất giám sát và mức rủi ro trong khoảng trống. Nếu không thể khôi phục kiểm soát nhanh hoặc có dấu hiệu xâm nhập, acceptance có thể phải tạm dừng hoặc thu hồi. Nếu sự cố kỹ thuật được khắc phục, bằng chứng kiểm thử xác nhận giám sát hoạt động trở lại và mức rủi ro không thay đổi đáng kể, tổ chức có thể duy trì quyết định với hồ sơ rà soát cập nhật.

## 14. Quản lý nhiều quyết định acceptance có chung trigger

Một trigger có thể ảnh hưởng đến nhiều quyết định. Ví dụ, nhà cung cấp cloud gặp sự cố có thể ảnh hưởng đến nhiều dịch vụ, hoặc một lỗ hổng trong thư viện dùng chung có thể tác động nhiều ứng dụng.

Tổ chức cần:

- Duy trì liên kết giữa acceptance, tài sản, dịch vụ và nhà cung cấp.
- Xác định các quyết định cùng phụ thuộc vào thành phần bị ảnh hưởng.
- Đánh giá tác động tổng hợp và mức tập trung.
- Thông báo đồng thời cho các chủ sở hữu liên quan.
- Tránh xử lý từng hồ sơ riêng lẻ nếu trigger có tính hệ thống.
- Tổng hợp kết quả lên cấp quản trị để xem xét khẩu vị và giới hạn chung.

Nếu nhiều quyết định cùng dựa trên một kiểm soát hoặc nguồn dữ liệu, việc kiểm soát đó thất bại có thể làm nhiều acceptance mất cơ sở cùng lúc.

## 15. Bằng chứng cần lưu cho mỗi lần xem xét lại

Hồ sơ rà soát cần cho phép người kiểm tra tái dựng được trigger, đánh giá và quyết định.

Các bằng chứng thường gồm:

1. Bản ghi trigger với thời điểm và nguồn phát hiện.
2. Liên kết đến quyết định acceptance và rủi ro liên quan.
3. Bằng chứng xác minh sự kiện hoặc thay đổi.
4. Đánh giá phạm vi và mức độ khẩn cấp.
5. So sánh với giả định, điều kiện và kiểm soát ban đầu.
6. Kết quả đánh giá rủi ro cập nhật.
7. Ý kiến của ATTT, nghiệp vụ, pháp chế, tuân thủ hoặc nhà cung cấp khi cần.
8. Phân tích các phương án và đề xuất.
9. Quyết định duy trì, sửa đổi, gia hạn, thu hồi hoặc chuyển phương án.
10. Người phê duyệt, căn cứ thẩm quyền và ngày hiệu lực.
11. Điều kiện mới, KRI, thời hạn và chủ sở hữu.
12. Bằng chứng truyền đạt và hoàn thành hành động.

Hồ sơ phải có phiên bản, quyền truy cập, thời hạn lưu giữ và liên kết đến nguồn bằng chứng. Nếu có thông tin nhạy cảm, chỉ chia sẻ theo nhu cầu công việc và quy định bảo mật.

## 16. Chỉ số theo dõi hiệu quả xem xét lại

Tổ chức có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ acceptance được rà soát đúng hạn | Đo mức độ tuân thủ chu kỳ rà soát |
| Số trigger chưa được xử lý | Cho biết khối lượng vấn đề đang tồn đọng |
| Thời gian từ trigger đến ghi nhận | Đánh giá khả năng phát hiện và báo cáo |
| Thời gian từ trigger đến đánh giá lại | Đo tốc độ phản ứng quản trị |
| Tỷ lệ trigger được phân loại đúng mức khẩn cấp | Đánh giá chất lượng điều phối |
| Số acceptance hết hạn nhưng chưa có quyết định mới | Nhận diện rủi ro governance |
| Tỷ lệ hành động sau rà soát hoàn thành đúng hạn | Đo hiệu quả thực hiện |
| Số quyết định bị sửa đổi hoặc thu hồi | Nhận diện mức thay đổi bối cảnh và chất lượng giả định |
| Tỷ lệ hồ sơ có đủ bằng chứng | Đánh giá khả năng truy vết và kiểm toán |
| Số trigger lặp lại do cùng nguyên nhân | Nhận diện vấn đề gốc chưa được giải quyết |

Chỉ số không nên được diễn giải đơn lẻ. Tỷ lệ thu hồi acceptance cao có thể phản ánh giám sát tốt và quyết định kịp thời; nó không nhất thiết có nghĩa quy trình ban đầu thất bại. Ngược lại, không có quyết định nào bị thay đổi cũng không chứng minh rằng trigger được phát hiện đầy đủ.

## 17. Sai lầm thường gặp

- **Chỉ rà soát theo lịch:** bỏ qua sự cố, thay đổi và cảnh báo xuất hiện giữa hai kỳ.
- **Không định nghĩa trigger khi phê duyệt:** người theo dõi không biết sự kiện nào cần chuyển cấp.
- **Xem mọi trigger là lý do thu hồi:** phản ứng quá mức mà không đánh giá tác động thực tế.
- **Xem trigger là thông tin tham khảo:** không mở rà soát hoặc không giao người chịu trách nhiệm.
- **Không phân loại mức khẩn cấp:** xử lý lỗ hổng nghiêm trọng như một thay đổi thông thường.
- **Không liên kết trigger với quyết định:** không xác định acceptance hoặc tài sản nào bị ảnh hưởng.
- **Không kiểm tra giả định ban đầu:** chỉ cập nhật điểm số mà không xác định điều gì đã thay đổi.
- **Không theo dõi ngày hết hạn:** acceptance tiếp tục được sử dụng sau khi hết hiệu lực.
- **Gia hạn tự động:** không đánh giá lại rủi ro hoặc điều kiện.
- **Không lưu bằng chứng:** không thể chứng minh trigger đã được xác minh và xử lý.
- **Chỉ xem xét rủi ro đơn lẻ:** bỏ qua nhiều acceptance cùng phụ thuộc một nhà cung cấp hoặc kiểm soát.
- **Không cập nhật người sở hữu:** cảnh báo gửi đến người đã chuyển vai trò hoặc không còn quyền xử lý.
- **Không theo dõi hành động sau phê duyệt:** quyết định mới được ban hành nhưng điều kiện không được triển khai.

## 18. Danh sách kiểm tra điều kiện xem xét lại

Khi xây dựng hoặc rà soát một quyết định acceptance, có thể kiểm tra:

- Có ngày rà soát định kỳ và ngày hết hạn rõ ràng.
- Có trigger theo sự kiện phù hợp với kịch bản rủi ro.
- Trigger có ngưỡng, nguồn phát hiện và người chịu trách nhiệm.
- Có phân loại mức khẩn cấp và thời hạn phản hồi.
- Có hành động tạm thời khi trigger nghiêm trọng.
- Có tuyến chuyển cấp và thẩm quyền phê duyệt.
- Có cơ chế rà soát khi thay đổi mối đe dọa, tài sản, kiểm soát, nhà cung cấp hoặc nghĩa vụ.
- Có cách xử lý khi KRI vượt ngưỡng hoặc điều kiện bị vi phạm.
- Có quy trình gia hạn, sửa đổi, thu hồi và đóng quyết định.
- Có liên kết đến các acceptance khác cùng phụ thuộc.
- Có hồ sơ bằng chứng và lịch sử quyết định.
- Có chỉ số theo dõi hiệu quả rà soát và xử lý quá hạn.

## 19. Kết luận

Điều kiện xem xét lại giúp bảo đảm quyết định chấp nhận rủi ro vẫn phù hợp khi bối cảnh thay đổi. Tổ chức cần kết hợp rà soát định kỳ với rà soát theo sự kiện, xác định trigger từ mối đe dọa, sự cố, tài sản, kiểm soát, nhà cung cấp, nghĩa vụ, khẩu vị và điều kiện của chính quyết định.

Mỗi trigger cần có nguồn phát hiện, ngưỡng, chủ sở hữu, thời hạn và hành động. Khi trigger xuất hiện, tổ chức phải xác minh, so sánh với cơ sở phê duyệt, đánh giá lại rủi ro và trình kết quả đúng thẩm quyền. Kết quả có thể là duy trì, sửa đổi, gia hạn, thu hồi hoặc chuyển sang phương án xử lý khác. Việc ghi nhận bằng chứng và theo dõi hành động giúp quyết định acceptance luôn có thể giải trình, kiểm tra và cập nhật theo mức rủi ro thực tế.
