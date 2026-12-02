# Asset lifecycle

Asset lifecycle (vòng đời tài sản) là quá trình quản lý một tài sản từ khi được đề xuất, tạo lập, đưa vào sử dụng, thay đổi, ngừng cung cấp cho đến khi được thu hồi hoặc xử lý hoàn tất. Trong quản trị attack surface, vòng đời này giúp tổ chức biết tài sản nào đang tồn tại, ai chịu trách nhiệm, tài sản có thể được truy cập từ đâu, kết nối với hệ thống nào và khi nào cần thay đổi hoặc loại bỏ các điểm truy cập.

Tài sản cần quản lý không chỉ là máy chủ hay thiết bị mạng. Phạm vi còn bao gồm ứng dụng, API, tài khoản cloud, workload, container, cơ sở dữ liệu, bucket, domain, chứng chỉ, danh tính dịch vụ, pipeline CI/CD, tích hợp SaaS và tài nguyên của nhà cung cấp có ảnh hưởng tới hệ thống. Mỗi loại tài sản có vòng đời riêng, nhưng đều cần định danh, chủ sở hữu, trạng thái, bằng chứng và quy trình kết thúc rõ ràng.

Nếu chỉ ghi nhận tài sản lúc triển khai, tổ chức dễ bỏ sót thay đổi phát sinh trong vận hành hoặc các thành phần còn tồn tại sau khi dịch vụ đã ngừng. Quản lý vòng đời giúp duy trì kiểm kê đáng tin cậy, giảm tài sản mồ côi và bảo đảm các quyền, kết nối, dữ liệu cùng điểm vào được xử lý đúng lúc.

## 1. Vì sao vòng đời tài sản quan trọng với bảo mật?

Attack surface thay đổi theo từng giai đoạn của tài sản. Một tài nguyên mới có thể tạo ra điểm vào; một thay đổi cấu hình có thể mở rộng phạm vi truy cập; một lần chuyển giao có thể làm mất chủ sở hữu; và một dịch vụ đã ngừng vẫn có thể để lại endpoint, DNS, secret hoặc bản sao dữ liệu.

Quản lý vòng đời hỗ trợ các mục tiêu sau:

- **Nhìn thấy tài sản đang tồn tại:** đối chiếu tài sản đã khai báo với tài sản thực tế trên cloud, mạng, ứng dụng và dịch vụ bên ngoài.
- **Gắn trách nhiệm:** xác định người hoặc nhóm chịu trách nhiệm cho mục đích, cấu hình, dữ liệu và xử lý phát hiện bảo mật.
- **Kiểm soát trước khi đưa vào sử dụng:** đánh giá exposure, danh tính, quyền, dữ liệu và phụ thuộc trước khi mở điểm truy cập.
- **Theo dõi thay đổi:** nhận biết khi chủ sở hữu, vị trí, cấu hình, phiên bản hoặc quan hệ tin cậy thay đổi.
- **Thu hồi có xác minh:** loại bỏ điểm truy cập và quyền không còn cần thiết, xử lý dữ liệu theo chính sách và giữ bằng chứng hoàn tất.
- **Giảm rủi ro tài sản mồ côi:** tìm ra tài nguyên không còn người chịu trách nhiệm nhưng vẫn hoạt động hoặc vẫn có quyền truy cập.

Một tài sản được gắn trạng thái “đã ngừng” trong danh mục chưa chắc đã biến mất khỏi attack surface. Trạng thái nghiệp vụ và trạng thái kỹ thuật phải được đối chiếu. Ví dụ, một API có thể đã được thay thế nhưng backend cũ vẫn truy cập trực tiếp; một máy ảo đã tắt nhưng ổ đĩa và snapshot còn lưu dữ liệu; một nhân viên đã rời nhóm nhưng tài khoản dịch vụ do họ tạo vẫn hoạt động.

## 2. Phạm vi và định danh tài sản

Trước khi quản lý vòng đời, tổ chức cần thống nhất thế nào là một tài sản và mức chi tiết cần kiểm kê. Nếu chỉ ghi nhận một dịch vụ lớn, các endpoint, danh tính và kho dữ liệu bên trong có thể bị che khuất. Nếu tách mọi instance tạm thời thành hồ sơ thủ công, danh mục lại khó duy trì.

Có thể quản lý theo nhiều cấp liên kết:

| Cấp tài sản | Ví dụ | Điều cần theo dõi |
|---|---|---|
| Dịch vụ hoặc sản phẩm | Nền tảng đơn hàng | Mục đích, mức độ quan trọng, business owner và nhóm vận hành |
| Giao diện hoặc thành phần | API, web app, webhook, worker | Điểm vào, phiên bản, exposure, xác thực và phụ thuộc |
| Tài nguyên triển khai | VM, container, serverless function, cluster | Tài khoản cloud, vùng, cấu hình, image, trạng thái và thời hạn |
| Dữ liệu | Database, bucket, queue, snapshot | Chủ sở hữu dữ liệu, phân loại, luồng truy cập, lưu giữ và xóa |
| Danh tính và credential | User, service account, role, certificate | Chủ thể, quyền, mục đích, thời hạn và cách thu hồi |
| Hạ tầng và định tuyến | DNS, IP, load balancer, firewall, ingress | Phạm vi truy cập, tuyến kết nối, rule và phụ thuộc |
| Tài sản bên ngoài | SaaS, API đối tác, dịch vụ quản lý | Nhà cung cấp, dữ liệu chia sẻ, quyền tích hợp và điều khoản kết thúc |

Mỗi tài sản cần một định danh ổn định trong phạm vi quản lý. Tên hiển thị hoặc địa chỉ IP có thể thay đổi, vì vậy không nên dùng chúng làm định danh duy nhất. Có thể kết hợp ID từ nền tảng, tài khoản hoặc tenant, loại tài nguyên và quan hệ với dịch vụ để đối chiếu qua các lần phát hiện.

Cần phân biệt tài sản logic với instance vật lý hoặc tài nguyên triển khai. Ví dụ, dịch vụ API là một tài sản logic có thể được triển khai thành nhiều pod thay đổi liên tục. Catalog có thể giữ hồ sơ dịch vụ ổn định và liên kết đến các instance do nền tảng tự phát hiện. Cách này vừa duy trì trách nhiệm ở cấp dịch vụ, vừa giữ khả năng truy vết tài nguyên cụ thể.

## 3. Các giai đoạn của asset lifecycle

Một mô hình tham khảo gồm tám giai đoạn. Tổ chức có thể gộp hoặc tách bước tùy quy trình, nhưng cần bảo đảm mỗi lần chuyển trạng thái đều có người chịu trách nhiệm và bằng chứng.

| Giai đoạn | Hoạt động chính | Câu hỏi bảo mật |
|---|---|---|
| 1. Đề xuất | Nêu nhu cầu, mục đích, người dùng và dữ liệu | Tài sản có cần thiết? Ai sở hữu? |
| 2. Thiết kế và phê duyệt | Chọn kiến trúc, phân loại, exposure và kiểm soát | Ranh giới tin cậy và rủi ro đã được đánh giá chưa? |
| 3. Tạo lập và đăng ký | Cấp phát, cấu hình, gán định danh và ghi vào catalog | Tài nguyên có đúng phạm vi và cấu hình chuẩn không? |
| 4. Xác minh và đưa vào sử dụng | Kiểm tra kiểm soát, owner, logging và điểm truy cập | Có thể truy cập đúng đối tượng và theo quyền dự kiến không? |
| 5. Vận hành | Giám sát, vá lỗi, rà soát quyền và cập nhật hồ sơ | Trạng thái thực tế có còn phù hợp không? |
| 6. Thay đổi hoặc chuyển giao | Sửa cấu hình, nâng cấp, đổi owner hoặc phụ thuộc | Thay đổi ảnh hưởng đến attack path nào? |
| 7. Ngừng cung cấp | Thông báo, di chuyển consumer, đóng điểm vào | Ai còn phụ thuộc? Dữ liệu nào cần lưu giữ? |
| 8. Thu hồi và xử lý cuối vòng đời | Xóa hoặc lưu trữ theo chính sách, thu hồi quyền và xác minh | Có còn endpoint, credential, bản sao hoặc tích hợp nào không? |

### 3.1. Đề xuất tài sản

Mọi tài sản mới nên bắt đầu bằng một yêu cầu có mục đích và chủ sở hữu. Yêu cầu tối thiểu cần nêu:

- Nhu cầu nghiệp vụ và lý do cần tạo tài sản.
- Business owner và technical owner dự kiến.
- Môi trường, phạm vi người dùng và vị trí triển khai.
- Loại dữ liệu được xử lý hoặc lưu trữ.
- Các hệ thống, nhà cung cấp và danh tính cần kết nối.
- Thời gian dự kiến sử dụng; với tài nguyên tạm thời cần có thời điểm hết hạn.
- Mức độ quan trọng và hậu quả nếu tài sản bị gián đoạn hoặc bị truy cập trái phép.

Đề xuất không nhất thiết phải tạo một quy trình phê duyệt nặng cho mọi tài nguyên. Mức kiểm soát có thể dựa trên rủi ro, nhưng tài sản có exposure công khai, dữ liệu nhạy cảm, quyền đặc biệt hoặc kết nối tới hệ thống trọng yếu cần được xem xét kỹ hơn.

### 3.2. Thiết kế và phê duyệt

Trong giai đoạn thiết kế, xác định cách tài sản tương tác với người dùng, mạng, danh tính và dữ liệu. Cần làm rõ:

- Điểm truy cập nào sẽ được mở và đối tượng nào được phép truy cập.
- Cơ chế xác thực, phân quyền và quản lý credential.
- Ranh giới mạng và luồng dữ liệu vào, ra.
- Phụ thuộc vào dịch vụ nội bộ, SaaS hoặc nhà cung cấp.
- Phân loại dữ liệu, mã hóa, sao lưu, lưu giữ và xóa.
- Logging, giám sát, cảnh báo và khả năng điều tra.
- Yêu cầu vá lỗi, cập nhật, backup và khôi phục.
- Điều kiện ngừng sử dụng và cách thu hồi tài nguyên.

Với thay đổi có tác động đáng kể, cần cập nhật threat model hoặc đánh giá đường tấn công. Một tài sản không chỉ được xem xét độc lập; cần biết nếu nó bị chiếm quyền thì có thể tiếp cận hệ thống nào tiếp theo.

### 3.3. Tạo lập và đăng ký

Khi cấp phát tài sản, hệ thống nên tạo định danh và gắn metadata ngay từ đầu. Với cloud và container, có thể dùng tag hoặc label bắt buộc như service, owner, environment, data classification, cost center, creation source và expiration date.

Cần kiểm tra cấu hình thực tế so với mẫu chuẩn: network exposure, encryption, identity binding, logging, backup, secret handling và phiên bản phần mềm. Nếu tài sản được tạo bằng IaC hoặc pipeline, thông tin nguồn triển khai và phiên bản cấu hình nên được liên kết vào hồ sơ.

Tài sản chỉ xuất hiện trong catalog sau khi triển khai là chưa đủ. Cần có cơ chế đối chiếu tài nguyên đang chạy để phát hiện trường hợp cấp phát ngoài quy trình hoặc metadata bị thiếu.

### 3.4. Xác minh và đưa vào sử dụng

Trước khi mở cho người dùng hoặc kết nối vào môi trường production, xác minh các điều kiện bảo mật đã được đáp ứng. Ví dụ:

- Điểm truy cập chỉ mở cho nguồn cần thiết.
- Xác thực và phân quyền hoạt động đúng với các vai trò dự kiến.
- Danh tính dịch vụ chỉ có quyền tối thiểu cần thiết.
- Luồng dữ liệu và dependency khớp thiết kế.
- Secret không bị nhúng trong mã nguồn, image hoặc log.
- Logging và cảnh báo có thể phát hiện hoạt động quan trọng.
- Owner và kênh liên hệ đã được ghi nhận.
- Tài sản tạm thời có thời hạn và cơ chế tự động thu hồi.

Kết quả xác minh nên lưu bằng chứng như kết quả kiểm tra cấu hình, phiên bản triển khai, phê duyệt hoặc liên kết tới báo cáo kiểm thử. Khi một kiểm soát chưa đạt, cần ghi nhận ngoại lệ, người chấp nhận rủi ro và thời hạn xử lý.

### 3.5. Vận hành và rà soát định kỳ

Trong giai đoạn vận hành, tài sản có thể thay đổi do cập nhật phần mềm, autoscaling, điều chỉnh quyền, thay đổi nhà cung cấp hoặc sự cố. Hồ sơ phải được cập nhật từ cả quy trình thay đổi lẫn nguồn dữ liệu thực tế.

Các hoạt động thường xuyên gồm:

- Theo dõi tài sản mới, tài sản biến mất và thay đổi cấu hình.
- Rà soát exposure, rule mạng, quyền IAM và danh tính không còn sử dụng.
- Quản lý bản vá, phiên bản phần mềm, image và dependency.
- Xoay vòng hoặc thu hồi credential, chứng chỉ và khóa.
- Theo dõi lỗ hổng, cấu hình sai và cảnh báo liên quan.
- Kiểm tra backup, retention, logging và khả năng khôi phục.
- Xác nhận owner và phụ thuộc vẫn còn chính xác.
- Rà soát tài sản theo mức độ quan trọng và chu kỳ đã định.

Tài sản quan trọng hoặc có exposure cao cần được giám sát liên tục và rà soát thường xuyên hơn. Tài nguyên ít rủi ro có thể áp dụng chu kỳ dài hơn, miễn là vẫn có tín hiệu phát hiện thay đổi và điều kiện thu hồi rõ ràng.

## 4. Thay đổi và chuyển giao quyền sở hữu

Thay đổi là một phần bình thường của vòng đời. Một tài sản có thể đổi phiên bản, địa chỉ, vùng cloud, cấu hình, dữ liệu, owner hoặc quan hệ phụ thuộc. Những thay đổi này có thể làm thay đổi attack surface dù tên dịch vụ vẫn giữ nguyên.

Mỗi thay đổi quan trọng cần ghi nhận:

1. Tài sản và thuộc tính bị thay đổi.
2. Trạng thái trước và sau thay đổi.
3. Người hoặc hệ thống khởi tạo thay đổi.
4. Lý do, yêu cầu và phê duyệt liên quan.
5. Hệ thống, danh tính, dữ liệu và ranh giới tin cậy bị ảnh hưởng.
6. Kết quả kiểm tra sau thay đổi.
7. Người chịu trách nhiệm cập nhật hồ sơ.

Khi chuyển giao owner, cần xác nhận bên nhận đã tiếp nhận trách nhiệm vận hành, cảnh báo, lỗ hổng, quyền truy cập, hợp đồng nhà cung cấp và kế hoạch vòng đời. Chỉ sửa tên nhóm trong catalog mà không bàn giao quyền quản trị và kiến thức vận hành sẽ tạo ra khoảng trống trách nhiệm.

Nếu owner rời tổ chức hoặc nhóm giải thể, tài sản cần được gán lại hoặc đưa vào trạng thái chờ xử lý có thời hạn. Tài sản quan trọng không nên tiếp tục hoạt động vô thời hạn trong trạng thái không có người chịu trách nhiệm.

## 5. Trạng thái vòng đời và điều kiện chuyển trạng thái

Một bộ trạng thái rõ ràng giúp công cụ và nhóm vận hành hiểu tài sản đang ở đâu trong vòng đời. Ví dụ:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp thường gặp |
|---|---|---|
| Proposed | Đang được đề xuất | Có mục đích và owner dự kiến |
| Approved | Đã được chấp thuận | Đánh giá và phê duyệt cần thiết hoàn tất |
| Provisioning | Đang tạo lập | Định danh và metadata được gắn |
| Active | Đang phục vụ | Kiểm tra đưa vào sử dụng đạt yêu cầu |
| Suspended | Tạm dừng | Có lý do, owner và thời hạn xem xét |
| Deprecated | Không khuyến khích sử dụng mới | Có kế hoạch thay thế và thông báo consumer |
| Retiring | Đang ngừng và thu hồi | Đã xác định phụ thuộc, dữ liệu và quyền cần xử lý |
| Retired | Đã ngừng cung cấp và xác minh điểm vào | Route, quyền và kết nối hoạt động đã được thu hồi |
| Disposed | Đã xử lý tài nguyên và dữ liệu theo chính sách | Có bằng chứng xóa, lưu trữ hoặc chuyển giao phù hợp |
| Unknown | Chưa xác định được trạng thái hoặc owner | Cần điều tra và giao trách nhiệm |

Không nên chuyển tài sản sang Retired chỉ vì không thấy request trong log gần đây. Cần xác minh với owner, consumer và nguồn kỹ thuật độc lập. Tương tự, Disposed cần có bằng chứng phù hợp với loại tài sản: tài nguyên cloud đã bị xóa, credential đã thu hồi, dữ liệu đã được xử lý theo retention, hoặc thiết bị đã được thanh lý an toàn.

Trạng thái Unknown cần được xem là một phát hiện cần xử lý, không phải trạng thái lưu trữ lâu dài. Đặt người chịu trách nhiệm và thời hạn xác minh để tránh tài sản không rõ nguồn gốc tồn tại mãi.

## 6. Ngừng cung cấp và thu hồi an toàn

Giai đoạn kết thúc vòng đời thường bị xem nhẹ vì nhóm phát triển tập trung vào dịch vụ thay thế. Tuy nhiên, nhiều rủi ro phát sinh từ tài nguyên còn sót lại sau khi chức năng chính đã dừng.

Một quy trình ngừng cung cấp nên gồm các bước:

1. **Xác nhận quyết định:** owner nghiệp vụ và kỹ thuật xác nhận lý do, thời điểm ngừng, phạm vi và người phê duyệt.
2. **Tìm consumer và phụ thuộc:** kiểm tra log, catalog, hợp đồng tích hợp, webhook, DNS, job và dịch vụ gọi tới tài sản.
3. **Lập kế hoạch chuyển đổi:** thông báo người dùng, chuyển dữ liệu hoặc traffic sang dịch vụ thay thế, xác định ngoại lệ và thời hạn.
4. **Đóng điểm truy cập:** tắt route, listener, endpoint, ingress hoặc quyền truy cập công khai theo kế hoạch.
5. **Thu hồi danh tính và credential:** vô hiệu hóa tài khoản dịch vụ, token, key, certificate, role và quyền liên kết không còn cần.
6. **Xử lý dữ liệu:** lưu giữ, chuyển giao, ẩn danh hoặc xóa theo phân loại dữ liệu, yêu cầu pháp lý và chính sách retention.
7. **Thu hồi hạ tầng và tích hợp:** xóa hoặc giải phóng compute, network rule, DNS record, load balancer, webhook, SaaS connection và tài nguyên liên quan.
8. **Xử lý bản sao:** rà soát snapshot, image, artifact, backup và bản export theo chính sách; không xóa dữ liệu cần giữ để đáp ứng nghĩa vụ lưu trữ.
9. **Xác minh:** kiểm tra endpoint không còn truy cập được, credential không còn hiệu lực và backend không thể bị gọi vòng qua đường cũ.
10. **Đóng hồ sơ:** cập nhật trạng thái, lưu bằng chứng, ghi ngày hoàn tất và người xác minh.

Việc thu hồi phải tính đến phụ thuộc. Nếu đóng API trước khi chuyển consumer, có thể gây gián đoạn nghiệp vụ. Nếu chỉ xóa gateway route mà backend vẫn có public IP hoặc listener riêng, điểm vào vẫn tồn tại. Nếu xóa máy chủ nhưng để lại credential có quyền truy cập database, đường tấn công vẫn chưa được đóng.

Dữ liệu trong backup có thể phải được giữ theo thời hạn pháp lý hoặc chính sách. Trong thời gian lưu giữ, cần kiểm soát quyền truy cập, mã hóa, thời hạn hết hạn và khả năng khôi phục. “Ngừng sử dụng” không đồng nghĩa với xóa ngay mọi bản sao.

## 7. Quản lý tài sản tạm thời và tài sản mồ côi

Cloud, container và pipeline hiện đại tạo ra nhiều tài sản có vòng đời ngắn. Ví dụ: preview environment, ephemeral runner, container, test database, temporary access role và workload xử lý theo lô. Kiểm kê thủ công theo tháng có thể bỏ lỡ chúng.

Với tài sản tạm thời, cần gắn thời hạn ngay khi tạo. Có thể dùng TTL, tag expiration, lease hoặc chính sách tự động dọn dẹp. Trước khi thu hồi, hệ thống cần kiểm tra tài sản có được gia hạn hợp lệ hay có phụ thuộc đang hoạt động không. Gia hạn nên có owner và lý do.

Tài sản mồ côi (orphaned asset) là tài sản không còn owner rõ ràng hoặc không còn gắn với mục đích nghiệp vụ được xác nhận. Một số ví dụ:

- Máy ảo, volume hoặc snapshot không còn liên kết với dịch vụ đang hoạt động.
- Subdomain hoặc chứng chỉ còn tồn tại sau khi ứng dụng bị xóa.
- Tài khoản dịch vụ do nhân viên cũ tạo và vẫn có quyền.
- API phiên bản cũ không còn owner nhưng vẫn có traffic.
- Bucket hoặc database chứa dữ liệu nhưng không còn nhóm chịu trách nhiệm.
- Tích hợp SaaS vẫn giữ token sau khi hợp đồng hoặc dự án kết thúc.
- Runner CI/CD hoặc khóa triển khai cũ vẫn được phép truy cập kho mã hoặc cloud.

Khi phát hiện tài sản mồ côi, cần xác minh mức độ quan trọng, dữ liệu, exposure và quan hệ phụ thuộc. Ưu tiên cao cho tài sản public, chứa dữ liệu nhạy cảm, có quyền đặc biệt hoặc có thể tiếp cận hệ thống trọng yếu. Tài sản không rõ owner không nên bị xóa tự động nếu có nguy cơ làm mất dữ liệu hoặc gián đoạn dịch vụ; cần quy trình xác minh và thời hạn xử lý.

## 8. Vai trò và trách nhiệm trong vòng đời

Quản lý vòng đời cần phối hợp giữa nghiệp vụ, kỹ thuật, bảo mật, dữ liệu và nền tảng. Có thể phân công như sau:

| Vai trò | Trách nhiệm chính |
|---|---|
| Business owner | Xác nhận mục đích, mức độ quan trọng, người dùng và quyết định duy trì hoặc ngừng |
| Technical owner | Duy trì cấu hình, vận hành, cập nhật hồ sơ và khắc phục vấn đề kỹ thuật |
| Data owner | Phân loại dữ liệu, xác định quyền sử dụng, retention và yêu cầu xử lý cuối vòng đời |
| Platform / cloud team | Cấp phát, chuẩn hóa, thu hồi hạ tầng và cung cấp sự kiện tài sản |
| Security team | Xác định yêu cầu kiểm soát, rà soát rủi ro và xác minh các phát hiện quan trọng |
| Procurement / vendor manager | Quản lý hợp đồng, tích hợp, quyền nhà cung cấp và điều kiện kết thúc dịch vụ |
| Asset registry owner | Duy trì taxonomy, định danh, chất lượng dữ liệu và quy trình đối chiếu catalog |

Một người hoặc nhóm có thể đảm nhiệm nhiều vai trò. Điều quan trọng là mỗi quyết định có người chịu trách nhiệm cuối cùng và mỗi phát hiện có nơi tiếp nhận. Với tài sản quan trọng, nên có cả owner chính và kênh dự phòng để tránh phụ thuộc vào một cá nhân.

## 9. Ví dụ: ngừng một API nhưng backend vẫn còn truy cập

Một nhóm phát triển chuyển ứng dụng khách hàng từ API phiên bản v1 sang v2. Tài liệu developer được cập nhật và client mới gọi v2. Nhóm đánh dấu v1 là deprecated rồi xóa route cũ khỏi API gateway. Tuy nhiên, backend v1 vẫn chạy trong cluster, có ingress riêng và service account cũ còn quyền đọc database.

Nếu quy trình chỉ kiểm tra trạng thái gateway, nhóm có thể kết luận API đã ngừng. Quản lý vòng đời đầy đủ sẽ kiểm tra thêm:

- Log và consumer để xác nhận không còn ứng dụng hoặc đối tác dùng v1.
- Ingress và network policy để phát hiện đường truy cập trực tiếp vào backend.
- Service account, token và role gắn với workload v1.
- Database permission và dữ liệu mà backend có thể truy cập.
- DNS, certificate, secret, image và pipeline triển khai cũ.
- Owner chịu trách nhiệm xác nhận việc thu hồi.

Nhóm chuyển các consumer còn lại sang v2, đóng ingress riêng, thu hồi service account và quyền database, xử lý secret, sau đó xác minh backend không còn nhận request từ các đường truy cập cũ. Hồ sơ tài sản được cập nhật thành Retired và lưu bằng chứng kiểm tra.

Ví dụ cho thấy việc ngừng một giao diện cần xử lý toàn bộ quan hệ phụ thuộc và danh tính của nó. Xóa một URL khỏi catalog hoặc gateway không tự động kết thúc vòng đời tài sản.

## 10. Chỉ số theo dõi hiệu quả vòng đời

Các chỉ số nên phản ánh mức độ đầy đủ, khả năng kiểm soát và tốc độ xử lý tài sản:

- **Tỷ lệ tài sản có owner hợp lệ:** số tài sản đang hoạt động có owner và kênh liên hệ được xác nhận trên tổng số tài sản đang hoạt động.
- **Độ bao phủ kiểm kê:** tỷ lệ tài sản phát hiện từ nguồn kỹ thuật đã được đối chiếu với catalog.
- **Tỷ lệ metadata đầy đủ:** số tài sản có định danh, môi trường, exposure, phân loại dữ liệu, owner và trạng thái.
- **Thời gian từ tạo đến đăng ký:** khoảng thời gian từ khi tài nguyên xuất hiện đến khi hồ sơ được tạo hoặc đồng bộ.
- **Thời gian xử lý tài sản mồ côi:** từ khi phát hiện đến khi xác minh, gán owner hoặc thu hồi.
- **Tỷ lệ tài sản tạm thời hết hạn đúng hạn:** số tài sản được thu hồi hoặc gia hạn hợp lệ trước hoặc tại thời điểm hết hạn.
- **Tỷ lệ thu hồi có xác minh:** số tài sản ngừng sử dụng có bằng chứng đóng điểm vào, thu hồi quyền và xử lý dữ liệu.
- **Số tài sản tồn dư:** endpoint, credential, DNS, snapshot hoặc tích hợp còn tồn tại sau khi dịch vụ đã được tuyên bố ngừng.
- **Số thay đổi không được ghi nhận:** chênh lệch giữa trạng thái thực tế và catalog hoặc cấu hình đã phê duyệt.

Nên phân tích các chỉ số theo loại tài sản, môi trường, owner và mức độ quan trọng. Một tỷ lệ tốt trên toàn hệ thống có thể che giấu một nhóm tài sản production quan trọng chưa có owner. Cần kiểm tra mẫu hồ sơ và bằng chứng thực tế, không chỉ dựa vào số liệu tổng hợp.

## 11. Checklist quản lý vòng đời tài sản

Khi tạo mới, vận hành, thay đổi hoặc ngừng một tài sản, hãy kiểm tra các câu hỏi sau:

- [ ] Tài sản có định danh ổn định, loại, mục đích và môi trường rõ ràng không?
- [ ] Business owner và technical owner đã được xác nhận chưa?
- [ ] Exposure, danh tính, quyền, dữ liệu và dependency đã được ghi nhận chưa?
- [ ] Có đánh giá rủi ro phù hợp trước khi đưa vào sử dụng không?
- [ ] Cấu hình thực tế có khớp thiết kế và baseline được phê duyệt không?
- [ ] Tài sản có nguồn bằng chứng và thời điểm phát hiện hoặc cập nhật không?
- [ ] Thay đổi về owner, cấu hình, phiên bản và luồng dữ liệu có được ghi lại không?
- [ ] Tài sản tạm thời có TTL hoặc ngày hết hạn và cơ chế thu hồi không?
- [ ] Khi chuyển giao, owner mới đã nhận trách nhiệm và quyền cần thiết chưa?
- [ ] Khi ngừng, consumer và phụ thuộc đã được xác định và xử lý chưa?
- [ ] Endpoint, DNS, credential, role, secret và kết nối liên quan đã được thu hồi chưa?
- [ ] Dữ liệu, snapshot và backup đã được xử lý theo retention và yêu cầu pháp lý chưa?
- [ ] Đã xác minh tài sản không còn tạo điểm truy cập ngoài dự kiến chưa?
- [ ] Catalog đã được cập nhật và bằng chứng hoàn tất đã được lưu chưa?

Quản lý asset lifecycle giúp tổ chức kiểm soát tài sản trong suốt thời gian tồn tại, từ nhu cầu ban đầu đến khi thu hồi hoàn tất. Khi mỗi giai đoạn có owner, trạng thái, kiểm soát và bằng chứng rõ ràng, tổ chức giảm được tài sản mồ côi, phát hiện thay đổi kịp thời và đóng các đường truy cập còn sót lại sau khi dịch vụ ngừng hoạt động.
