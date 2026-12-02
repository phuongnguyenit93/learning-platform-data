# Attack surface incident

Một sự cố liên quan đến bề mặt tấn công có thể bắt đầu từ một cổng quản trị vô tình mở ra Internet, một API thiếu kiểm tra quyền, một kho lưu trữ đám mây chuyển sang chế độ công khai, hoặc một thông tin xác thực bị lộ trong hệ thống CI/CD. Điểm chung là một tài sản, điểm vào, danh tính, luồng dữ liệu hoặc ranh giới tin cậy đã tạo điều kiện cho truy cập trái phép, làm lộ dữ liệu, gián đoạn dịch vụ hay mở rộng quyền kiểm soát.

Ứng phó hiệu quả đòi hỏi nhóm xử lý phải nhanh chóng xác định điều gì đang bị phơi lộ, đường truy cập nào có thể đã bị sử dụng, dữ liệu và hệ thống nào chịu ảnh hưởng, sau đó giảm khả năng tiếp tục bị khai thác. Việc xử lý cần dựa trên bằng chứng, phối hợp với chủ sở hữu tài sản và kiểm tra lại toàn bộ đường tấn công sau khi khắc phục.

Sau bài học này, người học có thể:

- Nhận diện sự kiện có khả năng trở thành sự cố bề mặt tấn công và xác định phạm vi ban đầu.
- Phân loại mức độ nghiêm trọng dựa trên mức phơi lộ, khả năng khai thác, độ nhạy cảm của tài sản và tác động.
- Tổ chức điều phối, thu thập bằng chứng và dựng dòng thời gian mà không làm mất dữ liệu quan trọng.
- Chọn biện pháp khoanh vùng phù hợp để chặn đường truy cập nguy hiểm với tác động vận hành có kiểm soát.
- Loại bỏ nguyên nhân gốc, phục hồi dịch vụ an toàn và xác minh bề mặt tấn công sau sự cố.

## 1. Hiểu đúng về sự cố bề mặt tấn công

**Sự kiện bảo mật** là một quan sát có ý nghĩa đối với an ninh, chẳng hạn một dịch vụ mới xuất hiện trên Internet hoặc một tài khoản đăng nhập từ vị trí bất thường. **Sự cố bảo mật** là sự kiện hoặc chuỗi sự kiện đã gây ra, hoặc có khả năng cao gây ra, ảnh hưởng đến tính bí mật, toàn vẹn hay sẵn sàng của hệ thống và dữ liệu, hoặc vi phạm chính sách bảo mật cần được xử lý theo quy trình ứng phó.

Một phát hiện về tài sản phơi lộ chưa tự động chứng minh rằng kẻ tấn công đã truy cập thành công. Tuy nhiên, nếu tài sản có dữ liệu nhạy cảm, quyền truy cập rộng hoặc nằm trên đường dẫn tới hệ thống quan trọng, nhóm ứng phó cần đánh giá ngay và có thể mở hồ sơ sự cố để kiểm soát rủi ro trong khi xác minh.

Sự cố bề mặt tấn công thường liên quan đến một hay nhiều nhóm sau:

| Nhóm bề mặt | Dấu hiệu có thể gặp | Tác động cần đánh giá |
|---|---|---|
| Ứng dụng và API | Endpoint quản trị công khai, API thiếu xác thực hoặc kiểm tra quyền đối tượng, giao diện debug còn bật | Truy cập trái phép, thay đổi dữ liệu, chiếm quyền tài khoản hoặc dịch vụ |
| Mạng và hạ tầng | Cổng quản trị mở rộng ngoài dự kiến, máy chủ thử nghiệm lộ ra Internet, quy tắc tường lửa bị nới rộng | Xâm nhập máy chủ, di chuyển ngang, gián đoạn dịch vụ |
| Cloud và lưu trữ | Bucket, snapshot, cơ sở dữ liệu hoặc dashboard bị đặt công khai | Lộ dữ liệu, tải xuống trái phép, sửa hoặc xóa dữ liệu |
| Danh tính và bí mật | Token, khóa API, mật khẩu hoặc chứng thư bị lộ; tài khoản có quyền quá rộng | Chiếm tài khoản, truy cập tài nguyên khác, duy trì quyền truy cập |
| DNS và chứng thư | Subdomain trỏ tới tài nguyên không còn được kiểm soát, bản ghi DNS bất thường, chứng thư phát hành ngoài quy trình | Chiếm subdomain, giả mạo dịch vụ, đánh cắp thông tin đăng nhập |
| Chuỗi cung ứng và CI/CD | Runner, artifact, registry hoặc tài khoản nhà cung cấp bị xâm phạm | Phát tán mã độc, thay đổi bản dựng, truy cập vào nhiều môi trường |

Phạm vi ứng phó không dừng ở máy chủ hoặc endpoint đầu tiên. Một khóa API bị lộ có thể mở đường từ kho mã nguồn tới pipeline, từ pipeline tới cloud, rồi tới cơ sở dữ liệu. Nhóm cần theo dõi cả quan hệ phụ thuộc, quyền mà danh tính sở hữu và luồng dữ liệu mà tài sản có thể truy cập.

## 2. Nguyên tắc xử lý

**Ưu tiên giảm nguy cơ đang diễn ra.** Nếu một điểm vào đang cho phép truy cập trái phép hoặc dữ liệu nhạy cảm đang bị phơi lộ, hãy giảm khả năng truy cập ngay khi đã hiểu đủ tác động của biện pháp. Không chờ hoàn tất mọi phân tích mới thực hiện hành động bảo vệ cần thiết.

**Bảo toàn bằng chứng có thể có.** Thu thập log, cấu hình, trạng thái tài nguyên và thông tin thời gian trước khi thay đổi nếu điều đó không làm kéo dài nguy cơ nghiêm trọng. Khi phải hành động ngay, ghi lại ai đã làm gì, vào lúc nào, vì sao và trạng thái trước/sau nếu có thể.

**Khoanh vùng theo đường tấn công.** Một biện pháp chỉ chặn được một địa chỉ IP có thể không đủ nếu kẻ tấn công còn token hợp lệ, một endpoint khác hoặc quyền truy cập từ mạng nội bộ. Xác định các đường vào và đường di chuyển liên quan trước khi kết luận đã cô lập được sự cố.

**Giảm thiểu tác động ngoài dự kiến.** Chọn biện pháp có phạm vi nhỏ nhất nhưng đủ hiệu quả. Nếu cần tắt một dịch vụ dùng chung, phải đánh giá phụ thuộc, thông báo chủ sở hữu và chuẩn bị phương án vận hành phù hợp.

**Xác minh bằng quan sát độc lập.** Sau khi đóng điểm phơi lộ, kiểm tra lại từ góc nhìn bên ngoài và từ hệ thống giám sát nội bộ. Một thay đổi cấu hình báo thành công chưa đủ chứng minh endpoint đã không còn truy cập được.

**Ghi nhận quyết định và mức độ chắc chắn.** Tách rõ dữ kiện đã xác nhận, giả thuyết đang kiểm tra và phần chưa biết. Tránh tuyên bố có xâm nhập hoặc không có xâm nhập khi bằng chứng chưa đủ.

## 3. Phát hiện và xác nhận tín hiệu

Sự cố có thể được phát hiện qua nhiều nguồn. Không nguồn nào bao quát toàn bộ bề mặt tấn công, vì vậy cần đối chiếu dữ liệu giữa kiểm kê tài sản, giám sát hạ tầng, danh tính, ứng dụng và nhà cung cấp.

| Nguồn phát hiện | Ví dụ tín hiệu | Cách xác minh ban đầu |
|---|---|---|
| Kiểm kê tài sản và ASM/EASM | Hostname, IP, cổng hoặc chứng thư mới xuất hiện | Đối chiếu chủ sở hữu, môi trường, thay đổi triển khai và thời điểm phát hiện |
| CSPM/CIEM và nhật ký cloud | Tài nguyên chuyển sang công khai, chính sách IAM được nới rộng | Xem lịch sử cấu hình, principal thực hiện thay đổi và tài nguyên chịu ảnh hưởng |
| WAF, API gateway và access log | Lưu lượng tăng đột biến, nhiều lỗi xác thực, truy cập endpoint quản trị | Kiểm tra đường dẫn, mã phản hồi, danh tính, nguồn truy cập và chuỗi yêu cầu |
| IdP và hệ thống quản lý bí mật | Đăng nhập bất thường, token mới, khóa bị truy cập hoặc thu hồi | Kiểm tra phiên, thiết bị, ứng dụng OAuth, quyền và hoạt động sau xác thực |
| EDR, máy chủ và mạng | Tiến trình lạ, kết nối ra ngoài bất thường, truy cập giữa các phân đoạn | Liên kết thời gian, máy nguồn, máy đích, tiến trình và tài khoản liên quan |
| DNS, CT log và quản lý chứng thư | Subdomain hoặc chứng thư mới không có trong thay đổi được duyệt | Xác minh quyền kiểm soát DNS, tài nguyên đích và quy trình cấp chứng thư |
| CI/CD và nhà cung cấp | Thay đổi pipeline, runner hoặc artifact không được phê duyệt | Kiểm tra commit, tài khoản, job, log thực thi và nguồn artifact |
| Người dùng hoặc bên thứ ba báo cáo | Khách hàng nhìn thấy dữ liệu, nhà nghiên cứu báo endpoint mở | Ghi nhận URL, thời gian, bằng chứng được cung cấp và cách tái hiện an toàn |

Một tín hiệu cần được đối chiếu ít nhất với bốn câu hỏi: tài sản có thật và thuộc ai; trạng thái quan sát có nằm trong thay đổi được phê duyệt không; mức phơi lộ có cho phép truy cập từ vùng không tin cậy không; và có bằng chứng về truy cập hoặc hành động đáng ngờ hay chưa. Nếu chưa đủ dữ liệu, ghi rõ khoảng trống và người chịu trách nhiệm xác minh.

Không tự ý kiểm thử xâm nhập trên tài sản của khách hàng, nhà cung cấp hoặc bên thứ ba khi chưa có phạm vi và cho phép rõ ràng. Với tín hiệu cần tái hiện, dùng phương pháp ít tác động, dữ liệu thử nghiệm và môi trường được phép.

## 4. Kích hoạt và điều phối ứng phó

Khi phát hiện dấu hiệu có thể gây ảnh hưởng đáng kể, người tiếp nhận cần mở kênh xử lý theo quy trình tổ chức, ghi thời điểm phát hiện và chỉ định người điều phối. Một sự cố có thể cần nhiều nhóm cùng tham gia: an ninh, vận hành, phát triển, cloud, quản lý danh tính, pháp chế, quyền riêng tư, truyền thông và chủ sở hữu nghiệp vụ.

Vai trò cần được xác định rõ, dù một người có thể kiêm nhiều vai trò trong nhóm nhỏ:

- **Incident commander:** quyết định ưu tiên, phân công, quản lý nhịp cập nhật và ghi lại quyết định quan trọng.
- **Nhóm điều tra:** xác minh tín hiệu, dựng phạm vi, phân tích log và bảo toàn bằng chứng.
- **Nhóm kỹ thuật xử lý:** thực hiện chặn truy cập, thay đổi cấu hình, vá lỗi, thu hồi thông tin xác thực và phục hồi.
- **Chủ sở hữu tài sản hoặc dịch vụ:** giải thích kiến trúc, phụ thuộc, mức quan trọng nghiệp vụ và tác động khi cô lập.
- **Đầu mối thông tin:** phối hợp thông báo nội bộ, khách hàng, đối tác hoặc cơ quan có thẩm quyền theo chính sách và nghĩa vụ áp dụng.

Ở giai đoạn đầu, nhóm cần thống nhất một hồ sơ sự cố duy nhất, múi giờ dùng cho dòng thời gian, kênh liên lạc được kiểm soát và người có quyền phê duyệt thay đổi khẩn cấp. Tránh để nhiều nhóm thực hiện các hành động không đồng bộ trên cùng tài sản.

### Các mốc hành động ban đầu

| Giai đoạn | Việc cần thực hiện | Kết quả cần có |
|---|---|---|
| 0–15 phút | Ghi nhận tín hiệu, xác định tài sản sơ bộ, đánh giá nguy cơ đang diễn ra, kích hoạt đầu mối ứng phó | Mã sự cố, người điều phối, mô tả ngắn và hành động khẩn cấp được thống nhất |
| 15–60 phút | Xác minh chủ sở hữu, điểm vào, danh tính, dữ liệu liên quan; bảo toàn log quan trọng; chọn biện pháp khoanh vùng | Phạm vi ban đầu, mức độ nghiêm trọng tạm thời, danh sách hành động và người phụ trách |
| 1–4 giờ | Mở rộng tìm kiếm sang tài sản phụ thuộc, kiểm tra hoạt động trước/sau thời điểm phát hiện, xác nhận hiệu quả khoanh vùng | Dòng thời gian sơ bộ, giả thuyết nguyên nhân, phạm vi ảnh hưởng đã biết và chưa biết |
| Sau 4 giờ | Loại bỏ nguyên nhân, phục hồi có kiểm soát, theo dõi dấu hiệu tái diễn và chuẩn bị cập nhật cho bên liên quan | Kế hoạch khôi phục, tiêu chí đóng sự cố và lịch rà soát tiếp theo |

Đây là mốc tham khảo để tổ chức công việc. Mức ưu tiên và thời hạn thực tế phải theo quy trình ứng phó, cam kết dịch vụ và yêu cầu pháp lý của tổ chức.

## 5. Đánh giá mức độ nghiêm trọng

Không nên xếp mức độ chỉ dựa vào việc tài sản có truy cập Internet hay không. Hãy kết hợp mức phơi lộ, khả năng khai thác, quyền mà điểm vào cung cấp, độ nhạy cảm dữ liệu, tầm quan trọng nghiệp vụ, dấu hiệu khai thác thực tế và khả năng lan sang tài sản khác.

| Mức tham khảo | Điều kiện điển hình | Hướng xử lý |
|---|---|---|
| Nghiêm trọng | Có bằng chứng truy cập trái phép vào dữ liệu nhạy cảm hoặc hệ thống trọng yếu; quyền quản trị hoặc khóa cloud bị chiếm; khai thác đang diễn ra trên diện rộng | Kích hoạt chỉ huy sự cố, ưu tiên khoanh vùng ngay, huy động chủ sở hữu hệ thống và các đầu mối cần thiết |
| Cao | Điểm vào công khai có lỗ hổng dễ khai thác; thông tin xác thực có quyền đáng kể bị lộ; có dấu hiệu dò quét hoặc truy cập đáng ngờ nhưng tác động chưa xác định | Xử lý khẩn, giới hạn truy cập, bảo toàn bằng chứng và mở rộng điều tra sang các tài sản phụ thuộc |
| Trung bình | Tài sản không nên công khai nhưng chưa thấy dữ liệu nhạy cảm hoặc quyền truy cập đáng kể; có cấu hình sai với điều kiện khai thác hạn chế | Giao chủ sở hữu khắc phục theo thời hạn nội bộ, theo dõi và kiểm tra lại phạm vi |
| Thấp | Phát hiện sai lệch nhỏ, tài sản đã được kiểm soát hoặc không có đường truy cập thực tế; chưa có dấu hiệu ảnh hưởng | Ghi nhận, xác minh, sửa dữ liệu kiểm kê hoặc xử lý theo quy trình thay đổi thông thường |

Mức trên chỉ là khung tham khảo. Một endpoint thử nghiệm công khai có thể được xếp mức cao nếu dùng chung danh tính sản xuất; ngược lại, một cổng công khai có thể có mức rủi ro thấp hơn nếu được thiết kế cho truy cập công khai và đã có kiểm soát phù hợp. Khi thông tin còn thiếu, chọn mức tạm thời đủ thận trọng, ghi lý do và cập nhật khi có bằng chứng mới.

## 6. Xác định phạm vi và đường tấn công

Phạm vi ban đầu cần mô tả được **tài sản nào**, **ai có thể truy cập**, **qua điểm vào nào**, **vào khoảng thời gian nào**, **có thể chạm tới dữ liệu hoặc hệ thống nào** và **bằng chứng nào xác nhận điều đó**.

Đối chiếu phát hiện với kiểm kê tài sản và sơ đồ kiến trúc. Thu thập tối thiểu các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Định danh tài sản | Hostname, IP, cloud resource ID, API route hoặc tên dịch vụ nào bị ảnh hưởng? |
| Chủ sở hữu | Nhóm nào chịu trách nhiệm kỹ thuật và nghiệp vụ? Có nhà cung cấp tham gia không? |
| Môi trường | Production, staging, development hay tài nguyên thử nghiệm? Có dùng chung tài khoản hoặc mạng không? |
| Phơi lộ | Internet, mạng đối tác, VPN, mạng nội bộ hay chỉ một nhóm danh tính được phép? |
| Xác thực và quyền | Có cần đăng nhập không? Danh tính nào được chấp nhận? Quyền thực tế là gì? |
| Dữ liệu | Có dữ liệu cá nhân, bí mật kinh doanh, thông tin xác thực hoặc dữ liệu vận hành nhạy cảm không? |
| Phụ thuộc | Tài sản gọi tới hoặc được gọi bởi dịch vụ, kho dữ liệu, pipeline hay tài khoản nào? |
| Thời gian | Phơi lộ bắt đầu khi nào, được phát hiện khi nào và thay đổi gần nhất diễn ra lúc nào? |
| Bằng chứng | Log, cấu hình, cảnh báo, snapshot hoặc báo cáo nào hỗ trợ nhận định? |

Sau đó dựng đường tấn công có thể xảy ra. Ví dụ: endpoint quản trị công khai → thông tin xác thực yếu hoặc bị lộ → quyền trên máy chủ → thông tin xác thực dịch vụ → cơ sở dữ liệu. Mỗi mũi tên phải có cơ sở: quan hệ mạng, quyền IAM, cấu hình, log hoặc kết quả xác minh được phép. Đánh dấu cạnh nào đã được xác nhận và cạnh nào mới là giả thuyết.

Sử dụng truy vấn log và dữ liệu kiểm kê để mở rộng tìm kiếm theo các chiều:

- Cùng tài khoản cloud, subscription, project, VPC/VNet hoặc cụm Kubernetes.
- Cùng chứng thư, hostname, IP, dải mạng, image, runner hoặc repository.
- Cùng danh tính, token, khóa API, ứng dụng OAuth hoặc nhóm quyền.
- Cùng endpoint, mẫu yêu cầu, user-agent, địa chỉ nguồn và khoảng thời gian.
- Cùng tập dữ liệu, hệ thống downstream và dịch vụ có thể truy cập bằng thông tin xác thực liên quan.

Không mặc định mọi tài sản dùng chung một tài khoản đều đã bị xâm phạm. Dùng mối liên hệ đó để xác định nơi cần kiểm tra, rồi kết luận dựa trên log và cấu hình thực tế.

## 7. Bảo toàn bằng chứng và dựng dòng thời gian

Một cuộc điều tra đáng tin cậy cần lưu lại bằng chứng đủ để trả lời điều gì đã xảy ra, khi nào, trên tài sản nào, bằng danh tính nào và hành động nào đã được thực hiện. Nguồn dữ liệu có thể gồm:

- Nhật ký xác thực, quản lý phiên, cấp token và thay đổi quyền.
- Access log của CDN, WAF, load balancer, reverse proxy, API gateway và ứng dụng.
- Audit log của cloud, IAM, storage, network, secret manager và control plane.
- Nhật ký DNS, chứng thư, firewall, VPN, proxy và luồng mạng.
- Log hệ điều hành, container, EDR, CI/CD, registry, repository và công cụ triển khai.
- Bản chụp cấu hình, policy, security group, route, manifest và trạng thái tài nguyên.

Với mỗi bằng chứng, ghi nguồn, người thu thập, thời điểm thu thập, múi giờ, phạm vi thời gian, phương pháp xuất và nơi lưu. Giữ bản gốc ở nơi có quyền truy cập hạn chế; nếu quy trình yêu cầu, tạo mã băm để kiểm tra tính toàn vẹn. Bảo vệ bằng chứng khỏi sửa đổi và chỉ chia sẻ phần cần thiết cho người được phép.

Chuẩn hóa thời gian giữa các hệ thống. Nếu đồng hồ của một nguồn lệch, ghi rõ độ lệch thay vì tự sửa timestamp gốc. Dòng thời gian nên phân biệt thời điểm thay đổi cấu hình, thời điểm log ghi nhận truy cập, thời điểm cảnh báo phát ra và thời điểm người xử lý hành động.

Trong tình huống nguy cơ đang diễn ra, việc chặn truy cập có thể quan trọng hơn thu thập đầy đủ trạng thái. Khi đó, ghi nhận lý do phải ưu tiên khoanh vùng và lưu lại bằng chứng còn có thể lấy được sau hành động. Không trì hoãn biện pháp bảo vệ thiết yếu chỉ để hoàn thiện hồ sơ.

## 8. Khoanh vùng và giảm phơi lộ

Khoanh vùng nhằm ngăn sự cố tiếp tục lan rộng hoặc bị khai thác. Chọn hành động theo đường tấn công đã xác định và mức tác động nghiệp vụ.

| Tình huống | Biện pháp khoanh vùng có thể dùng | Điểm cần xác minh |
|---|---|---|
| Endpoint quản trị bị công khai | Giới hạn vào VPN, mạng quản trị hoặc danh tính được duyệt; tạm tắt route nếu cần | Endpoint không còn truy cập từ vùng không tin cậy; luồng quản trị hợp lệ vẫn hoạt động |
| API bị lạm dụng | Chặn route hoặc hành vi cụ thể ở gateway/WAF; giảm quyền token; giới hạn tốc độ | Các route tương đương và phiên đang hoạt động đã được xem xét |
| Kho lưu trữ công khai | Gỡ quyền truy cập công khai, áp dụng policy chặn public access, giới hạn principal | Kiểm tra cả object, snapshot, bản sao, CDN và log tải xuống |
| Bí mật hoặc token bị lộ | Thu hồi token, vô hiệu hóa khóa, chặn phiên và cấp bí mật mới qua quy trình an toàn | Tìm nơi bí mật được sử dụng, quyền mà nó cấp và mọi bản sao còn tồn tại |
| Máy chủ hoặc workload bị xâm nhập | Cô lập mạng, giới hạn egress hoặc đưa workload khỏi cân bằng tải | Giữ log và snapshot cần thiết; kiểm tra workload cùng danh tính dịch vụ |
| Tài khoản cloud bị chiếm | Vô hiệu hóa hoặc giới hạn principal, thu hồi phiên, rà soát quyền và khóa liên quan | Kiểm tra thay đổi IAM, tài nguyên mới, key mới và hoạt động trên tài khoản khác |
| Thành phần nhà cung cấp bị ảnh hưởng | Tạm dừng tích hợp hoặc credential liên quan; áp dụng đường kết nối dự phòng nếu có | Xác định dữ liệu đã chia sẻ, quyền tích hợp và thông báo từ nhà cung cấp |

Một hành động khoanh vùng nên có người thực hiện, người phê duyệt khi cần, thời điểm, phạm vi, lý do, kết quả và kế hoạch hoàn tác. Nếu chặn theo IP hoặc địa lý, cần nhớ rằng nguồn truy cập có thể thay đổi; đây thường chỉ là lớp giảm thiểu tạm thời. Nếu thu hồi khóa, phải kiểm tra cả bản sao trong biến môi trường, secret store, pipeline, máy phát triển và hệ thống đối tác.

Sau mỗi hành động, kiểm tra lại đường truy cập từ góc nhìn của đối tượng không được phép và xác minh dịch vụ hợp lệ còn hoạt động theo yêu cầu. Cập nhật phạm vi sự cố khi biện pháp phát hiện thêm tài sản hoặc phụ thuộc mới.

## 9. Loại bỏ nguyên nhân và điểm bám trụ

Khoanh vùng làm giảm nguy cơ tức thời. Loại bỏ nguyên nhân mới ngăn sự cố tái diễn. Nhóm cần phân biệt lỗi trực tiếp với điều kiện hệ thống đã tạo ra lỗi đó.

Ví dụ, nguyên nhân trực tiếp có thể là một bucket được chuyển sang public. Nguyên nhân hệ thống có thể là pipeline triển khai cho phép policy không an toàn, không có kiểm tra cấu hình trước khi phát hành và không có cảnh báo drift. Chỉ đóng bucket sẽ không giải quyết được điều kiện có thể tạo lại cùng lỗi.

Các việc cần xem xét:

1. Vá hoặc nâng cấp thành phần dễ bị khai thác; vô hiệu hóa tính năng debug, giao diện quản trị hoặc dịch vụ không cần thiết.
2. Sửa cấu hình mạng, DNS, storage, API gateway và cloud policy theo nguyên tắc mặc định từ chối.
3. Thu hồi và thay mới bí mật bị lộ; rà soát lịch sử sử dụng, quyền được cấp và nơi lưu bản sao.
4. Loại bỏ tài khoản, khóa, token, phiên, workload hoặc cơ chế truy cập trái phép; kiểm tra dấu hiệu duy trì quyền truy cập.
5. Thu hẹp IAM, quyền dịch vụ, quyền liên kết giữa môi trường và quyền của nhà cung cấp.
6. Làm sạch image, artifact, runner, pipeline hoặc dependency bị ảnh hưởng; tạo lại từ nguồn đáng tin cậy khi cần.
7. Bổ sung kiểm tra trong quy trình phát triển và triển khai để phát hiện cấu hình sai trước khi đưa ra môi trường thật.
8. Cập nhật kiểm kê tài sản, chủ sở hữu, sơ đồ luồng dữ liệu và quy tắc giám sát liên quan.

Khi có dấu hiệu máy chủ hoặc workload bị xâm nhập, không chỉ xóa tệp đáng ngờ rồi đưa hệ thống trở lại hoạt động. Cần đánh giá điểm bám trụ, tài khoản và thông tin xác thực liên quan; cân nhắc tái tạo từ image sạch và khôi phục dữ liệu đã xác minh. Phạm vi pháp chứng và xử lý chuyên sâu phải theo quy trình của tổ chức.

## 10. Phục hồi và xác minh

Chỉ phục hồi khi nhóm có cơ sở tin rằng đường truy cập nguy hiểm đã được kiểm soát, nguyên nhân chính đã được xử lý và dữ liệu cần khôi phục có nguồn gốc đáng tin cậy. Thực hiện theo từng giai đoạn để dễ phát hiện dấu hiệu bất thường.

- Khôi phục từ bản sao hoặc image đã được xác minh; kiểm tra tính toàn vẹn và quyền truy cập trước khi đưa vào sử dụng.
- Bật lại dịch vụ theo từng phần, bắt đầu với phạm vi người dùng hoặc lưu lượng hạn chế nếu kiến trúc cho phép.
- Kiểm tra xác thực, phân quyền, phân đoạn mạng, cấu hình public access, secret và các tích hợp phụ thuộc.
- Chạy kiểm thử bảo mật có phạm vi được phê duyệt, bao gồm xác minh rằng điểm vào đã đóng và quyền truy cập không hợp lệ bị từ chối.
- Theo dõi log, cảnh báo, lỗi xác thực, lưu lượng ra ngoài và thay đổi cấu hình với mức chú ý tăng cường.
- Xác nhận chủ sở hữu dịch vụ và nghiệp vụ chấp nhận trạng thái phục hồi; ghi rõ hạn chế hoặc biện pháp tạm thời còn tồn tại.

Tiêu chí đóng sự cố cần cụ thể. Ví dụ: tài sản đã được nhận diện và có chủ sở hữu; đường truy cập không hợp lệ đã bị chặn; thông tin xác thực bị ảnh hưởng đã được thu hồi hoặc thay mới; dữ liệu và hệ thống liên quan đã được đánh giá; log quan trọng đã được lưu; giám sát không còn tín hiệu tái diễn trong khoảng theo dõi được quy định; các thông báo bắt buộc đã được xử lý. Nếu còn câu hỏi chưa giải đáp, ghi thành rủi ro tồn đọng với người phụ trách và hạn xử lý.

## 11. Trao đổi thông tin và hồ sơ sự cố

Thông tin sự cố cần đúng, nhất quán và phù hợp với người nhận. Nhóm kỹ thuật cần chi tiết về tài sản, log, quyền và biện pháp xử lý. Chủ sở hữu nghiệp vụ cần hiểu tác động tới dịch vụ và lựa chọn vận hành. Khách hàng, đối tác hoặc cơ quan có thẩm quyền chỉ nhận thông tin theo quy trình, hợp đồng và nghĩa vụ pháp lý áp dụng.

Mỗi cập nhật nên nêu:

- Điều đã xác nhận và thời điểm xác nhận.
- Tài sản, dịch vụ, nhóm người dùng hoặc loại dữ liệu có thể bị ảnh hưởng.
- Biện pháp đã thực hiện và trạng thái hiện tại.
- Điều còn chưa rõ, cách đang xác minh và thời điểm cập nhật tiếp theo.
- Quyết định cần chủ sở hữu hoặc người có thẩm quyền đưa ra.

Không đưa bí mật, token, dữ liệu cá nhân hoặc log chứa thông tin nhạy cảm vào kênh trao đổi rộng. Không suy đoán danh tính tác nhân hay phạm vi lộ dữ liệu khi chưa có bằng chứng. Ghi lại các quyết định quan trọng và người chịu trách nhiệm để có thể tái dựng quá trình xử lý.

## 12. Tình huống thực hành: kho lưu trữ bị mở công khai

Một cảnh báo CSPM cho biết một bucket lưu trữ thuộc môi trường sản xuất vừa cho phép truy cập công khai. Bucket do một dịch vụ báo cáo sử dụng và có thể chứa tệp xuất dữ liệu. Nhật ký audit cho thấy policy được thay đổi từ một pipeline triển khai; access log ghi nhận một số lượt tải xuống từ địa chỉ chưa từng xuất hiện trong hoạt động bình thường.

### Bước 1: Xác nhận và mở sự cố

Nhóm ứng phó ghi lại resource ID, tài khoản cloud, chủ sở hữu dịch vụ, thời điểm thay đổi policy và thời điểm cảnh báo. Người điều phối được chỉ định. Nhóm kiểm tra lịch sử triển khai để xác định commit, tài khoản và job đã thực hiện thay đổi. Vì bucket có khả năng chứa dữ liệu sản xuất và đã có lượt tải xuống bất thường, sự cố được đánh giá tạm thời ở mức cao cho tới khi xác định được dữ liệu và tác động.

### Bước 2: Khoanh vùng

Chủ sở hữu cloud áp dụng policy chặn truy cập công khai và giới hạn quyền đọc vào principal dịch vụ được duyệt. Nhóm lưu bản sao policy cũ, audit log và access log trước hoặc đồng thời với thay đổi nếu việc đó không làm chậm hành động bảo vệ. Sau thay đổi, nhóm thử truy cập bằng một danh tính không được phép trong phạm vi kiểm thử đã duyệt để xác nhận truy cập công khai bị từ chối.

### Bước 3: Xác định phạm vi dữ liệu

Nhóm kiểm tra danh sách object, phân loại dữ liệu, log truy cập, khoảng thời gian bucket ở trạng thái công khai và các bản sao được phân phối qua CDN hoặc hệ thống khác. Lượt tải xuống được đối chiếu với thời điểm, object, nguồn truy cập và hoạt động hợp lệ. Nếu log không đủ để xác định nội dung đã được tải, hồ sơ phải ghi rõ giới hạn đó; không kết luận rằng dữ liệu chắc chắn chưa bị truy cập.

### Bước 4: Loại bỏ nguyên nhân

Nhóm phát hiện pipeline có quyền thay đổi policy nhưng thiếu bước kiểm tra ngăn cấu hình public. Họ thu hẹp quyền của pipeline, thêm kiểm tra policy trước triển khai, yêu cầu phê duyệt đối với thay đổi làm tăng phạm vi truy cập và rà soát các bucket cùng mẫu cấu hình. Nếu có bí mật bị lộ trong log pipeline, bí mật đó phải được thu hồi và thay mới.

### Bước 5: Phục hồi và theo dõi

Dịch vụ báo cáo được kiểm tra bằng danh tính dịch vụ hợp lệ. Nhóm theo dõi thay đổi policy, lượt đọc bất thường và cảnh báo public access trong thời gian tăng cường. Hồ sơ sự cố ghi rõ dữ liệu nào đã xác định được, phần nào chưa thể kết luận, hành động khắc phục, người phụ trách và các cải tiến cần hoàn thành.

Tình huống cho thấy một thay đổi cấu hình đơn lẻ có thể là điểm bắt đầu của đường tấn công rộng hơn. Phân tích phải đi từ bucket tới pipeline, danh tính thực hiện thay đổi, quyền của pipeline và các tài nguyên dùng chung cơ chế triển khai.

## 13. Mẫu checklist ứng phó

Có thể dùng checklist dưới đây để bảo đảm các phần chính của sự cố được ghi nhận. Điều chỉnh theo quy trình và công cụ thực tế của tổ chức.

### Tiếp nhận và phân loại

- [ ] Ghi mã sự cố, người phát hiện, thời điểm, nguồn cảnh báo và bằng chứng ban đầu.
- [ ] Xác định tài sản, chủ sở hữu, môi trường và mức phơi lộ.
- [ ] Đánh giá dữ liệu, quyền truy cập, khả năng khai thác và dấu hiệu tác động.
- [ ] Chỉ định người điều phối, nhóm điều tra và nhóm xử lý.
- [ ] Ghi mức độ nghiêm trọng tạm thời cùng lý do và thời điểm đánh giá lại.

### Phạm vi và bằng chứng

- [ ] Đối chiếu kiểm kê tài sản, kiến trúc, luồng dữ liệu và ranh giới tin cậy.
- [ ] Kiểm tra danh tính, phiên, token, khóa, policy và lịch sử thay đổi liên quan.
- [ ] Lưu log, cấu hình và snapshot cần thiết; ghi nguồn, thời gian và người thu thập.
- [ ] Dựng dòng thời gian, phân biệt dữ kiện với giả thuyết.
- [ ] Tìm tài sản phụ thuộc và đường di chuyển có thể có.

### Khoanh vùng và loại bỏ nguyên nhân

- [ ] Chọn biện pháp giảm phơi lộ theo đường tấn công và tác động nghiệp vụ.
- [ ] Ghi người thực hiện, thời điểm, phạm vi và kết quả của từng hành động.
- [ ] Xác minh điểm vào đã bị chặn từ góc nhìn phù hợp.
- [ ] Thu hồi thông tin xác thực và phiên có nguy cơ; kiểm tra nơi bí mật được sử dụng.
- [ ] Vá lỗi, sửa policy, loại bỏ điểm bám trụ và xử lý nguyên nhân hệ thống.
- [ ] Kiểm tra các tài sản khác dùng chung cấu hình, danh tính hoặc pipeline.

### Phục hồi và kết thúc

- [ ] Khôi phục từ nguồn đáng tin cậy và kiểm tra quyền trước khi mở lại dịch vụ.
- [ ] Kiểm thử các đường truy cập hợp lệ và không hợp lệ trong phạm vi được phép.
- [ ] Theo dõi cảnh báo và dấu hiệu tái diễn trong thời gian quy định.
- [ ] Hoàn tất thông báo theo chính sách và nghĩa vụ áp dụng.
- [ ] Ghi rủi ro còn tồn tại, người phụ trách, hạn xử lý và bài học sau sự cố.

## 14. Đánh giá sau sự cố và cải thiện bề mặt tấn công

Buổi rà soát sau sự cố cần tập trung vào cách hệ thống và quy trình đã vận hành. Mục tiêu là xác định điều kiện cho phép sự cố xảy ra, lý do tín hiệu không được phát hiện sớm hơn, hành động nào giúp giảm tác động và thay đổi nào sẽ ngăn sự cố tương tự.

Các câu hỏi nên được trả lời bằng bằng chứng:

1. Tài sản có được kiểm kê và gắn chủ sở hữu trước sự cố không?
2. Thay đổi nào đã làm mở rộng bề mặt tấn công? Ai hoặc quy trình nào đã cho phép thay đổi?
3. Kiểm soát nào lẽ ra phải ngăn hoặc phát hiện thay đổi đó?
4. Nhóm mất bao lâu để phát hiện, xác nhận, khoanh vùng và phục hồi?
5. Phạm vi điều tra có bỏ sót danh tính, tài sản phụ thuộc hoặc luồng dữ liệu nào không?
6. Bằng chứng có đủ để xác định thời gian phơi lộ và hành động đã xảy ra không?
7. Cải tiến nào cần được đưa vào kiến trúc, pipeline, giám sát, kiểm kê hoặc quy trình thay đổi?

Có thể theo dõi các chỉ số như thời gian từ phát hiện tới xác nhận, thời gian từ xác nhận tới khoanh vùng, thời gian khắc phục điểm phơi lộ, tỷ lệ tài sản có chủ sở hữu, số tài sản tương tự được phát hiện trong rà soát mở rộng và tỷ lệ hành động sau sự cố hoàn thành đúng hạn. Chỉ số cần có định nghĩa thống nhất; không dùng số lượng cảnh báo đơn thuần để đánh giá hiệu quả nếu chưa xét chất lượng và mức rủi ro.

Mỗi hành động cải tiến phải có chủ sở hữu, mức ưu tiên, hạn hoàn thành và cách xác minh. Ví dụ, thay đổi “cải thiện bảo mật cloud” quá rộng để theo dõi; một hành động có thể kiểm chứng hơn là “thêm policy kiểm tra ngăn bucket sản xuất chuyển sang public trong pipeline và tạo cảnh báo khi policy thay đổi”. Sau khi hoàn thành, cần kiểm tra rằng kiểm soát mới hoạt động trong quy trình thực tế.

## 15. Những sai lầm thường gặp

- **Đóng điểm vào rồi kết thúc điều tra:** token hoặc danh tính liên quan có thể vẫn còn hiệu lực và mở đường tới tài sản khác. Hãy rà soát quyền, phiên và quan hệ phụ thuộc.
- **Chỉ xem tài sản đầu tiên:** sự cố có thể lan qua pipeline, tài khoản cloud, mạng dùng chung hoặc nhà cung cấp. Hãy mở rộng phạm vi theo bằng chứng.
- **Xóa tài nguyên quá sớm:** thao tác xóa có thể làm mất log hoặc trạng thái cần điều tra. Hãy cân nhắc lưu bằng chứng trước khi thay đổi, trừ khi nguy cơ đang diễn ra buộc phải hành động ngay.
- **Tin vào trạng thái cấu hình mà không kiểm tra thực tế:** giao diện quản trị báo policy đã sửa chưa chứng minh mọi đường truy cập đã đóng. Hãy xác minh từ góc nhìn phù hợp.
- **Xoay vòng bí mật nhưng bỏ sót bản sao:** bí mật cũ có thể còn trong pipeline, máy phát triển, log hoặc tích hợp bên thứ ba. Hãy lập danh sách nơi sử dụng và xác minh việc thu hồi.
- **Gộp giả thuyết thành sự thật:** một lượt truy cập bất thường không tự chứng minh dữ liệu đã bị lấy cắp. Hãy mô tả mức chắc chắn và giới hạn log.
- **Không cập nhật kiểm kê sau sự cố:** nếu tài sản, chủ sở hữu hoặc luồng dữ liệu vẫn sai, lần ứng phó tiếp theo sẽ chậm và thiếu phạm vi. Hãy cập nhật nguồn dữ liệu vận hành.

## 16. Kết luận

Ứng phó sự cố bề mặt tấn công là quá trình nối liền phát hiện với kiến thức về tài sản, danh tính, điểm vào, luồng dữ liệu và ranh giới tin cậy. Nhóm xử lý cần xác nhận tín hiệu, đánh giá tác động, bảo toàn bằng chứng, khoanh vùng đường truy cập, loại bỏ nguyên nhân, phục hồi có kiểm soát và kiểm tra lại toàn bộ phạm vi liên quan. Kết quả tốt không chỉ là dịch vụ hoạt động trở lại mà còn là bề mặt tấn công được hiểu rõ hơn, các điểm yếu hệ thống được khắc phục và những cải tiến có người chịu trách nhiệm được theo dõi đến khi hoàn tất.
