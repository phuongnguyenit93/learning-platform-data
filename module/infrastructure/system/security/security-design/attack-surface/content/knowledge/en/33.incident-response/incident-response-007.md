# Containment

## Mục tiêu

Containment là tập hợp hành động giới hạn phạm vi, tốc độ lan rộng và tác động của một sự cố an ninh sau khi có đủ căn cứ để nghi ngờ hoặc xác nhận sự cố. Mục tiêu là giảm khả năng kẻ tấn công tiếp tục truy cập, di chuyển ngang, phá hoại hoặc lấy dữ liệu, đồng thời giữ lại bằng chứng cần thiết để điều tra và khôi phục.

Containment thường diễn ra khi thông tin còn chưa đầy đủ. Một quyết định cô lập quá chậm có thể khiến sự cố lan rộng; một quyết định quá mạnh có thể làm gián đoạn dịch vụ quan trọng hoặc phá hủy bằng chứng. Vì vậy, đội ứng phó cần đánh giá mức độ chắc chắn, phạm vi ảnh hưởng, giá trị tài sản, đường tấn công và tác động kinh doanh trước khi chọn biện pháp. Các hành động cần có người chịu trách nhiệm, thời điểm, phạm vi, tiêu chí thành công và kế hoạch gỡ bỏ.

Sau bài học, người học có thể:

- Phân biệt containment với loại bỏ nguyên nhân và khôi phục hệ thống.
- Xác định phạm vi cần cô lập dựa trên tài sản, danh tính, mạng và luồng dữ liệu.
- Chọn biện pháp ngắn hạn và dài hạn phù hợp với loại sự cố.
- Giữ bằng chứng và khả năng điều tra trong khi giảm tác động.
- Xác minh containment có hiệu quả và theo dõi điều kiện gỡ bỏ.

## 1. Vai trò của containment trong ứng phó sự cố

Một sự cố có thể bắt đầu từ một tài khoản bị chiếm quyền, máy chủ dễ bị khai thác, dependency độc hại, cấu hình cloud sai hoặc dữ liệu bị truy cập trái phép. Nếu chỉ xử lý điểm phát hiện đầu tiên, kẻ tấn công có thể tiếp tục dùng token, phiên đăng nhập, máy chủ trung gian hoặc kết nối khác để duy trì quyền truy cập.

Containment nằm giữa phát hiện/phân tích ban đầu và các hoạt động loại bỏ, khôi phục. Trong thực tế, các giai đoạn có thể chồng lấn: đội ứng phó có thể cần khóa credential ngay khi phát hiện dấu hiệu lạm dụng, đồng thời tiếp tục thu thập dữ liệu để xác định toàn bộ phạm vi.

Phân biệt ba nhóm hoạt động:

- **Containment:** giới hạn khả năng tiếp tục gây hại, ví dụ cô lập workload, thu hồi token hoặc chặn luồng mạng.
- **Eradication:** loại bỏ nguyên nhân và dấu vết duy trì truy cập, ví dụ xóa persistence, thay image bị xâm nhập hoặc vá điểm yếu.
- **Recovery:** đưa dịch vụ trở lại trạng thái hoạt động đáng tin cậy, theo dõi tăng cường và xác nhận kiểm soát đã hoạt động.

Không coi việc chặn một địa chỉ IP hoặc khởi động lại máy chủ là containment hoàn chỉnh nếu tài khoản, token hoặc đường truy cập khác vẫn còn hiệu lực.

## 2. Xác nhận tín hiệu và xác định phạm vi ban đầu

Trước khi thực hiện hành động ảnh hưởng lớn, xác nhận tín hiệu đủ để hành động. Đội ứng phó cần ghi nhận nguồn phát hiện, thời điểm, tài sản liên quan, hành vi quan sát được, mức độ tin cậy và những giả định còn mở. Khi có nguy cơ gây thiệt hại nghiêm trọng, có thể áp dụng biện pháp tạm thời thận trọng trong lúc tiếp tục xác minh.

Khoanh phạm vi theo các câu hỏi:

- Tài sản nào có dấu hiệu bị xâm nhập hoặc bị ảnh hưởng?
- Những tài khoản, role, service principal, API key, token và phiên nào đã được sử dụng?
- Tài sản có kết nối với hệ thống nào, chia sẻ secret nào hoặc có quyền truy cập dữ liệu nào?
- Có dấu hiệu di chuyển ngang, tạo tài khoản mới, thay đổi policy hoặc thiết lập persistence không?
- Dữ liệu nào có thể đã bị xem, sửa, xóa hoặc truyền ra ngoài?
- Cùng một chỉ dấu có xuất hiện trên host, image, repository, tenant hoặc vùng mạng khác không?

Sử dụng inventory tài sản, log định danh, cloud audit, EDR, DNS, proxy, firewall, CI/CD và hệ thống quản lý dữ liệu để tìm mối liên hệ. Ghi rõ phạm vi đã xác nhận, phạm vi nghi ngờ và phạm vi chưa quan sát được. Không suy luận rằng tài sản an toàn chỉ vì chưa có cảnh báo.

## 3. Chọn chiến lược containment

Biện pháp cần tương xứng với rủi ro và tác động. Có thể phân loại thành:

| Chiến lược | Mục đích | Ví dụ |
|---|---|---|
| Ngăn truy cập | Chặn đường vào đang bị lạm dụng | Thu hồi token, khóa tài khoản, chặn endpoint hoặc IP độc hại |
| Cô lập tài sản | Ngăn tài sản tiếp tục giao tiếp với hệ thống khác | Cách ly endpoint, workload, container hoặc subnet |
| Giảm quyền | Hạn chế khả năng hành động của danh tính bị nghi ngờ | Tạm gỡ role, vô hiệu hóa credential hoặc giới hạn scope |
| Bảo vệ dữ liệu | Ngăn truy cập hoặc truyền dữ liệu tiếp tục | Tạm khóa export, giới hạn query, đóng đường chia sẻ |
| Dừng chức năng | Loại bỏ đường tấn công cụ thể | Tắt endpoint, feature hoặc integration bị ảnh hưởng |
| Kiểm soát phát hành | Ngăn mã hoặc artifact nguy hiểm được đưa vào vận hành | Dừng pipeline, thu hồi artifact và chặn deploy |

Biện pháp ngắn hạn có thể ưu tiên tốc độ và khả năng đảo ngược, như chặn một luồng mạng hoặc thu hồi credential. Biện pháp dài hạn có thể cần phân đoạn lại kiến trúc, thay image, di chuyển workload hoặc chuyển đổi nhà cung cấp. Cả hai cần được ghi nhận trong cùng hồ sơ sự cố.

Trước khi cô lập, đánh giá tác động lên dịch vụ trọng yếu, an toàn con người, giao dịch đang xử lý và khả năng duy trì hoạt động. Nếu không thể dừng hoàn toàn, hãy tìm biện pháp giới hạn như chỉ cho phép lưu lượng cần thiết, chuyển sang chế độ chỉ đọc hoặc cô lập theo từng vùng. Khi có nguy cơ đang tiếp diễn nghiêm trọng, người chỉ huy sự cố có thể cần quyết định ưu tiên ngăn thiệt hại và thông báo cho chủ sở hữu dịch vụ ngay sau đó theo quy trình khẩn.

## 4. Containment theo từng lớp tài sản

### Danh tính và phiên truy cập

Khi tài khoản hoặc credential bị nghi ngờ xâm phạm, xác định các credential có thể đã bị lộ và phạm vi quyền của chúng. Thu hồi hoặc xoay vòng mật khẩu, API key, access token, refresh token, certificate và secret liên quan. Vô hiệu hóa phiên đang hoạt động khi cần; kiểm tra service principal, tài khoản máy, khóa SSH và cơ chế federation. Sau khi xoay vòng, cập nhật nơi lưu secret và xác nhận workload hợp lệ đã dùng credential mới.

Chỉ đổi mật khẩu của một người dùng có thể chưa đủ nếu refresh token, session cookie, key hoặc credential được sao chép vẫn còn hiệu lực. Kiểm tra log cấp phát token, thay đổi MFA, đăng ký thiết bị và tạo danh tính mới. Bảo đảm tài khoản khẩn cấp được quản lý và giám sát chặt chẽ.

### Endpoint, máy chủ và workload

Đưa host nghi bị xâm nhập vào chế độ cô lập của EDR hoặc giới hạn giao tiếp bằng network policy. Nếu cần điều tra pháp chứng, phối hợp với người xử lý để bảo toàn bộ nhớ, log và trạng thái tiến trình trước khi tắt nguồn. Tránh xóa file hoặc rebuild ngay khi chưa xác định yêu cầu thu thập bằng chứng. Với container hoặc workload cloud, ghi lại image digest, instance ID, metadata, volume và liên kết mạng trước khi thay thế.

Nếu cần duy trì dịch vụ, có thể chuyển traffic sang instance sạch đã được xác minh và cô lập instance nghi ngờ. Không đưa bản sao của workload bị nghi xâm nhập trở lại pool chỉ vì health check thành công.

### Mạng và dịch vụ bên ngoài

Chặn hoặc giới hạn luồng tới hạ tầng điều khiển bị xác định, tách phân đoạn bị ảnh hưởng và kiểm tra đường egress. Chặn theo chỉ dấu cụ thể và có kiểm soát để tránh làm gián đoạn dịch vụ hợp lệ dùng chung hạ tầng. Nếu nghi ngờ DNS, proxy hoặc gateway bị lạm dụng, kiểm tra cấu hình và log trước khi thay đổi. Với đối tác hoặc SaaS, thu hồi quyền tích hợp, khóa webhook hoặc giới hạn API key theo phạm vi bị ảnh hưởng.

### Ứng dụng, API và dữ liệu

Tắt endpoint hoặc chức năng bị khai thác, giới hạn quyền truy vấn và tạm dừng luồng export khi có nguy cơ rò rỉ dữ liệu. Xác định các request, user, object và bản ghi có liên quan. Bảo toàn audit log và metadata truy cập. Nếu cần chuyển ứng dụng sang chế độ chỉ đọc, kiểm tra các tiến trình nền, queue và tích hợp có thể tiếp tục ghi dữ liệu.

### Chuỗi cung ứng và pipeline

Khi nghi ngờ mã hoặc dependency độc hại, dừng pipeline và phát hành liên quan; cách ly runner có dấu hiệu bị xâm nhập; thu hồi token build/deploy; chặn artifact theo digest; kiểm tra cache, registry và package đã phân phối. Xác định những artifact đã được triển khai từ nguồn bị ảnh hưởng. Không chỉ xóa dependency khỏi repository nếu image hoặc release bundle cũ vẫn đang chạy.

## 5. Bảo toàn bằng chứng trong khi containment

Containment không nên làm mất khả năng xác định nguyên nhân và phạm vi. Trước hoặc trong khi thực hiện hành động, ghi lại:

- Thời điểm phát hiện, thời điểm ra quyết định và người thực hiện.
- Tài sản, danh tính, địa chỉ, token hoặc artifact bị tác động.
- Trạng thái trước thay đổi: cấu hình, process, kết nối, image digest và phiên truy cập.
- Log, alert, snapshot, dữ liệu bộ nhớ hoặc bằng chứng khác đã thu thập.
- Lệnh hoặc thao tác đã thực hiện, kết quả và lỗi phát sinh.
- Tác động lên dịch vụ và thông báo đã gửi cho chủ sở hữu.

Giữ bản gốc hoặc bản sao có kiểm soát, ghi nguồn và thời điểm thu thập, hạn chế quyền truy cập và bảo đảm tính toàn vẹn theo quy trình pháp chứng của tổ chức. Không gửi secret hoặc dữ liệu nhạy cảm vào kênh trao đổi không được phê duyệt. Nếu cần thu hồi credential ngay, hãy ghi nhận định danh và bằng chứng có thể bảo toàn trước khi thu hồi, nhưng không trì hoãn hành động cấp thiết chỉ để hoàn tất hồ sơ.

## 6. Điều phối, phê duyệt và truyền thông

Chỉ định người chỉ huy sự cố hoặc người điều phối containment. Vai trò này giữ danh sách hành động, ưu tiên, trạng thái, chủ sở hữu và quyết định cần phê duyệt. Mỗi hành động phải có phạm vi cụ thể, người thực hiện, người xác minh và tiêu chí hoàn tất.

Thông báo cho chủ sở hữu dịch vụ, đội vận hành, bảo mật, pháp chế, quyền riêng tư hoặc quản lý quan hệ khách hàng khi phù hợp với tính chất sự cố và chính sách. Thông tin nên nêu điều đã biết, điều chưa xác nhận, tác động hiện tại, hành động đang diễn ra và thời điểm cập nhật tiếp theo. Tránh suy đoán nguyên nhân hoặc phạm vi khi chưa có bằng chứng.

Đối với hành động có thể làm gián đoạn lớn, xác định người có thẩm quyền quyết định và phương án thay thế. Trong tình huống khẩn cấp, runbook cần cho phép hành động nhanh trong phạm vi đã được ủy quyền, đồng thời yêu cầu ghi nhận và rà soát sau hành động. Không để nhiều nhóm thực hiện các thay đổi xung đột mà không có điều phối chung.

## 7. Kiểm tra hiệu quả containment

Sau mỗi hành động, xác minh mục tiêu đã đạt. Ví dụ:

| Hành động | Cách xác minh |
|---|---|
| Thu hồi token | Token cũ không còn được chấp nhận; phiên liên quan đã bị vô hiệu hóa |
| Khóa tài khoản | Đăng nhập mới và phiên hiện tại bị từ chối; không còn credential thay thế chưa xử lý |
| Cô lập host | Host không thể giao tiếp ngoài kênh điều tra được cho phép |
| Chặn luồng mạng | Kiểm tra từ nguồn liên quan xác nhận kết nối bị chặn; luồng hợp lệ vẫn hoạt động |
| Dừng pipeline | Không có job hoặc runner tiếp tục phát hành artifact từ nguồn bị ảnh hưởng |
| Tắt endpoint | Request bị ảnh hưởng không còn được phục vụ; các chức năng an toàn khác được kiểm tra |
| Giới hạn dữ liệu | Quyền export/truy vấn bị thu hẹp và audit log ghi nhận quyết định |

Tiếp tục theo dõi để phát hiện kẻ tấn công đổi hạ tầng, credential hoặc đường truy cập. Nếu xuất hiện hoạt động mới, mở rộng phạm vi containment và cập nhật giả thuyết điều tra. Không tuyên bố containment hoàn tất chỉ vì một chỉ dấu không còn xuất hiện trong một nguồn log.

## 8. Điều kiện gỡ bỏ containment và chuyển sang khôi phục

Gỡ bỏ cô lập chỉ khi có bằng chứng rằng nguy cơ đã được kiểm soát và tài sản đủ điều kiện quay lại vận hành. Trước khi mở lại kết nối hoặc bật chức năng, xác nhận:

- Phạm vi sự cố đã được xác định ở mức đủ để quyết định.
- Nguyên nhân hoặc đường truy cập bị lạm dụng đã được loại bỏ hoặc kiểm soát.
- Credential và phiên bị ảnh hưởng đã được thu hồi hoặc xoay vòng.
- Workload, image hoặc ứng dụng được dựng lại từ nguồn đáng tin cậy và đã được kiểm tra.
- Quyền, network policy, logging và cấu hình bảo vệ đã được xác minh.
- Có người chịu trách nhiệm theo dõi tăng cường và tiêu chí quay lại containment.

Gỡ bỏ theo từng bước, ưu tiên vùng ít rủi ro hoặc canary. Giữ khả năng tái cô lập nhanh nếu tín hiệu bất thường quay lại. Lưu lại lý do, bằng chứng, người phê duyệt và thời điểm gỡ từng biện pháp.

## 9. Ví dụ: workload cloud bị chiếm quyền

Hệ thống giám sát phát hiện một workload cloud tạo kết nối ra endpoint lạ và sử dụng service account để đọc object storage vượt hành vi thông thường. Đội ứng phó xác nhận workload đang chạy trong production và có quyền truy cập dữ liệu của nhiều khách hàng.

Người chỉ huy sự cố yêu cầu lưu metadata instance, image digest, log cloud audit, kết nối mạng và thông tin phiên trước khi cô lập. Đội cloud giới hạn egress của workload, gỡ quyền đọc rộng khỏi service account và thu hồi token đang hoạt động. Đội vận hành chuyển traffic sang workload sạch được tạo từ image đã xác minh. Đội dữ liệu kiểm tra log truy cập object storage để xác định object bị đọc và giữ bằng chứng.

Sau containment ban đầu, nhóm tìm thấy credential tương tự được dùng bởi một job CI. Phạm vi được mở rộng để kiểm tra runner, pipeline, secret store và artifact đã phát hành. Khi các credential liên quan được xoay vòng, runner bị nghi ngờ được cách ly và image sạch được triển khai, nhóm xác minh không còn truy cập trái phép. Các biện pháp cô lập được gỡ dần theo kế hoạch, trong khi giám sát tăng cường tiếp tục.

Ví dụ cho thấy containment cần bao phủ cả workload, danh tính, dữ liệu và pipeline. Nếu chỉ cô lập instance đầu tiên, credential còn hiệu lực có thể tạo ra một đường tấn công khác.

## 10. Những lỗi thường gặp

- **Chỉ xử lý điểm phát hiện đầu tiên:** bỏ sót token, tài khoản, host hoặc đường truy cập liên quan. Mở rộng điều tra theo quan hệ tài sản và danh tính.
- **Tắt máy ngay mà không đánh giá bằng chứng:** có thể làm mất dữ liệu bộ nhớ hoặc trạng thái cần thiết. Phối hợp thu thập bằng chứng khi tình huống cho phép.
- **Chỉ chặn IP:** kẻ tấn công có thể đổi hạ tầng hoặc dùng credential hợp lệ. Kết hợp kiểm soát danh tính, endpoint, mạng và dữ liệu.
- **Thu hồi một credential nhưng bỏ sót phiên khác:** refresh token, certificate hoặc service account có thể còn hiệu lực. Lập danh sách credential và phiên liên quan.
- **Cô lập quá rộng:** gây gián đoạn không cần thiết. Dùng phạm vi nhỏ nhất có thể mà vẫn ngăn được thiệt hại.
- **Không xác minh sau hành động:** cấu hình có thể không áp dụng hoặc có đường thay thế. Kiểm thử từ nguồn và danh tính liên quan.
- **Gỡ containment quá sớm:** tài sản có thể quay lại trạng thái dễ bị xâm nhập. Đặt tiêu chí rõ và mở lại theo từng bước.
- **Không ghi lại quyết định:** khó điều tra, kiểm toán và rút kinh nghiệm. Duy trì timeline và hồ sơ hành động thống nhất.

## 11. Checklist containment

- [ ] Xác nhận tín hiệu, ghi nguồn và mức độ tin cậy.
- [ ] Xác định tài sản, danh tính, dữ liệu và đường kết nối liên quan.
- [ ] Chọn biện pháp tương xứng với rủi ro và tác động vận hành.
- [ ] Chỉ định người chỉ huy, người thực hiện và người xác minh.
- [ ] Thu thập bằng chứng trước hoặc trong khi thay đổi khi tình huống cho phép.
- [ ] Thu hồi credential, token và phiên có nguy cơ bị lạm dụng.
- [ ] Cô lập host, workload, mạng, chức năng hoặc pipeline theo phạm vi.
- [ ] Xác minh từng hành động và theo dõi dấu hiệu đổi đường truy cập.
- [ ] Ghi lại tác động, quyết định, thông báo và trạng thái hiện tại.
- [ ] Đặt tiêu chí gỡ containment, rollback và giám sát tăng cường.

## Kết luận

Containment giới hạn thiệt hại trong khi đội ứng phó tiếp tục xác định nguyên nhân và phạm vi sự cố. Biện pháp hiệu quả phải bao phủ các đường truy cập và danh tính liên quan, bảo toàn bằng chứng, cân nhắc tác động kinh doanh và được kiểm tra sau khi thực hiện. Chỉ gỡ cô lập khi có căn cứ rằng nguyên nhân đã được kiểm soát và hệ thống có thể quay lại vận hành dưới sự giám sát phù hợp.
