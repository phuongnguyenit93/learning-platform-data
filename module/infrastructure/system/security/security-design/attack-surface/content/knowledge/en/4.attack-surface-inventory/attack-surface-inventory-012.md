# Unknown asset

Trong quá trình quản lý bề mặt tấn công, tổ chức có thể phát hiện một hostname, địa chỉ IP, dịch vụ cloud, API, kho lưu trữ, repository hoặc danh tính mà chưa xác định được mục đích và người chịu trách nhiệm. Những thành phần này được gọi là **unknown asset** (tài sản chưa xác định). Chúng có thể là tài sản hợp lệ vừa được tạo, hệ thống cũ bị bỏ quên, dịch vụ do nhà cung cấp vận hành, tài nguyên thử nghiệm, bản sao dữ liệu hoặc một thành phần xuất hiện ngoài quy trình quản lý.

Unknown asset là một khoảng trống trong khả năng quan sát và quản trị. Chỉ nhìn thấy một địa chỉ IP hoặc tên miền chưa đủ để kết luận tài sản thuộc tổ chức, đang hoạt động, chứa dữ liệu nhạy cảm hay có thể bị khai thác. Ngược lại, việc chưa có bản ghi trong CMDB cũng không chứng minh tài sản vô hại hoặc có thể bỏ qua. Cần xác minh bằng nhiều nguồn, gắn tài sản với chủ sở hữu, xác định đường truy cập và quyết định cách xử lý dựa trên bằng chứng.

Bài học này trình bày cách phát hiện, xác minh, phân loại và xử lý unknown asset trong attack surface inventory. Trọng tâm là tạo một quy trình có thể truy vết, tránh nhầm lẫn giữa tài sản chưa biết với tài sản trái phép, đồng thời ưu tiên các trường hợp có mức phơi bày và tác động cao.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích unknown asset và phân biệt nó với tài sản mồ côi, tài sản trái phép và tài sản chưa được đăng ký.
- Nhận diện nguồn phát hiện tài sản từ cloud, DNS, mạng, danh tính, ứng dụng, endpoint, repository và nhà cung cấp.
- Xác minh định danh, quyền sở hữu, mục đích, môi trường, dữ liệu và quan hệ phụ thuộc của tài sản.
- Ghi nhận mức độ tin cậy của bằng chứng và trạng thái điều tra.
- Ưu tiên xử lý theo mức phơi bày, độ nhạy cảm, quyền truy cập và tác động.
- Chọn hành động phù hợp: đăng ký, gán chủ sở hữu, giới hạn truy cập, chuyển giao, theo dõi hoặc ngừng tài sản theo quy trình được duyệt.
- Duy trì inventory để giảm số tài sản chưa rõ và phát hiện sớm tài sản mới.

## 1. Unknown asset là gì?

**Unknown asset** là một thành phần có dấu hiệu tồn tại hoặc đang được sử dụng trong môi trường công nghệ nhưng thông tin quản lý hiện có chưa đủ để xác định đầy đủ danh tính, mục đích, chủ sở hữu, trạng thái hoặc mức độ rủi ro của nó.

Một tài sản có thể được xem là unknown khi thiếu một hay nhiều thông tin quan trọng:

- Không biết tài sản phục vụ ứng dụng hoặc quy trình nghiệp vụ nào.
- Không xác định được chủ sở hữu hoặc nhóm vận hành.
- Chưa biết tài sản thuộc môi trường production, staging, development hay sandbox.
- Chưa xác minh tổ chức có quyền quản lý hoặc kiểm tra tài sản hay không.
- Không rõ loại dữ liệu được lưu trữ hoặc truyền qua tài sản.
- Không biết những danh tính, endpoint hoặc hệ thống nào có thể truy cập.
- Không có thông tin về trạng thái vòng đời hoặc thời điểm rà soát gần nhất.

Unknown là trạng thái hiểu biết của tổ chức tại một thời điểm. Nó không phải kết luận rằng tài sản chắc chắn nguy hiểm, bị xâm nhập hay vi phạm chính sách. Sau khi điều tra, tài sản có thể được xác nhận là hợp lệ và được bổ sung vào inventory; được xác định là tài sản mồ côi cần chuyển giao; hoặc được chuyển sang quy trình xử lý vi phạm hay sự cố nếu có bằng chứng tương ứng.

Ví dụ, công cụ cloud discovery phát hiện một bucket có tên chứa từ “backup” trong tài khoản của tổ chức. Inventory không có bản ghi tương ứng, chưa rõ ai tạo bucket và bucket có thể chứa dữ liệu cũ. Tài sản này cần được ghi nhận là unknown, xác minh tài khoản, chủ sở hữu, policy truy cập, dữ liệu và phụ thuộc trước khi quyết định giữ hay ngừng.

## 2. Phân biệt unknown asset với các trạng thái gần giống

Các thuật ngữ có thể được dùng khác nhau giữa các tổ chức. Để vận hành nhất quán, cần quy định trạng thái và điều kiện chuyển đổi rõ ràng.

| Trạng thái | Ý nghĩa | Ví dụ | Hướng xử lý |
|---|---|---|---|
| Unknown asset | Chưa đủ thông tin để xác định tài sản hoặc trách nhiệm | Hostname mới xuất hiện, chưa rõ ứng dụng | Xác minh danh tính, nguồn và chủ sở hữu |
| Unregistered asset | Đã biết tài sản nhưng chưa có trong inventory chính thức | Máy chủ dự án đã vận hành nhưng thiếu bản ghi | Đăng ký và bổ sung metadata |
| Orphaned asset | Tài sản từng có chủ sở hữu nhưng hiện không còn đầu mối chịu trách nhiệm | Repository của nhóm đã giải thể | Chỉ định Owner tạm thời, chuyển giao hoặc ngừng |
| Unauthorized asset | Có bằng chứng tài sản được tạo hoặc sử dụng trái quy trình hoặc không có phê duyệt cần thiết | Dịch vụ cloud cá nhân lưu dữ liệu công ty trái chính sách | Chuyển tới quy trình quản trị hoặc xử lý vi phạm |
| Shadow IT | Công nghệ hoặc dịch vụ được sử dụng ngoài quy trình quản lý CNTT đã thiết lập | Nhóm tự đăng ký SaaS để lưu tài liệu | Xác minh dữ liệu, quyền, hợp đồng và quyết định quản lý |
| False positive | Dấu hiệu phát hiện không tương ứng với tài sản độc lập hoặc không thuộc phạm vi theo tiêu chí đã xác định | IP dùng chung của CDN bị nhận nhầm là máy chủ riêng | Lưu bằng chứng loại trừ và đóng cảnh báo |

Một tài sản có thể mang nhiều thuộc tính. Ví dụ, một dịch vụ SaaS chưa được khai báo có thể vừa là unknown vừa có dấu hiệu shadow IT. Sau khi xác minh, trạng thái unknown có thể được đóng, trong khi trạng thái shadow IT tiếp tục được xử lý theo quy trình quản trị.

Không nên dùng trạng thái “unauthorized” chỉ vì tài sản chưa có trong CMDB. Kết luận đó cần bằng chứng về quyền sở hữu, chính sách áp dụng và cách tài sản được tạo hoặc sử dụng.

## 3. Vì sao unknown asset tạo ra rủi ro?

Tài sản chưa rõ làm giảm khả năng kiểm soát bề mặt tấn công vì tổ chức chưa biết ai cần bảo vệ, ai có thể truy cập và hành động nào cần thực hiện.

### 3.1. Điểm truy cập không được quản lý

Một API, trang quản trị hoặc dịch vụ từ xa có thể tiếp tục hoạt động sau khi dự án kết thúc. Nếu không có Owner, endpoint có thể không được vá lỗi, không có giám sát và không được đưa vào quy trình rà soát quyền.

### 3.2. Dữ liệu không rõ nơi lưu

Bucket, database, backup hoặc SaaS chưa được ghi nhận có thể lưu bản sao dữ liệu nhạy cảm. Nếu tổ chức không biết vị trí và chủ sở hữu, các yêu cầu về quyền truy cập, lưu trữ, mã hóa và xóa dữ liệu khó được thực hiện đầy đủ.

### 3.3. Danh tính và quyền không có người bảo trợ

Service account, API key hoặc role cloud có thể tồn tại sau khi workload ban đầu đã bị gỡ bỏ. Credential đó có thể giữ quyền truy cập tài nguyên khác mà không có nhóm rà soát.

### 3.4. Phụ thuộc và đường tấn công bị bỏ sót

Một tài sản chưa rõ có thể là mắt xích trong luồng dữ liệu hoặc pipeline. Ví dụ, một runner CI/CD cũ có quyền triển khai workload hoặc đọc secret. Nếu chỉ inventory ứng dụng production, đường truy cập gián tiếp này có thể không được nhận diện.

### 3.5. Khó điều phối sự cố

Khi có cảnh báo, nhóm vận hành có thể không biết ai xác nhận tác động nghiệp vụ hoặc có quyền tắt dịch vụ. Thời gian tìm chủ sở hữu làm chậm việc đánh giá và xử lý.

Mức độ ưu tiên cần dựa trên bằng chứng. Một hostname chưa rõ nhưng không hoạt động và không có quan hệ với dữ liệu quan trọng có thể được điều tra theo lịch thông thường. Một tài nguyên cloud công khai có dấu hiệu chứa dữ liệu nhạy cảm cần được chuyển xử lý khẩn cấp theo quy trình của tổ chức.

## 4. Nguồn phát hiện unknown asset

Không có một nguồn duy nhất phản ánh đầy đủ toàn bộ tài sản. Nên kết hợp dữ liệu từ nhiều lớp và đối chiếu bằng định danh ổn định.

| Nguồn | Dấu hiệu có thể phát hiện | Điểm cần lưu ý |
|---|---|---|
| Cloud inventory và API quản trị | Account, project, VM, bucket, database, cluster, snapshot, role | Kiểm tra đủ tài khoản, vùng và subscription được quản lý |
| DNS và certificate inventory | Hostname, record, chứng thư, subdomain mới hoặc cũ | Một hostname có thể trỏ tới CDN hoặc dịch vụ dùng chung |
| Network discovery và flow logs | IP, port, giao thức, kết nối east-west và egress | Chỉ thực hiện discovery chủ động trong phạm vi được phê duyệt |
| EDR và endpoint management | Máy trạm, máy chủ, agent, thiết bị không có bản ghi | Thiết bị tắt hoặc ngoài mạng có thể không xuất hiện |
| IAM và identity provider | User, service account, role, API key, workload identity | Danh tính có thể tồn tại dù tài sản ứng dụng đã bị xóa |
| API gateway và service mesh | API, route, service, client và lưu lượng | Có thể bỏ sót endpoint không đi qua gateway đã kiểm kê |
| Repository và CI/CD | Repository, runner, pipeline, artifact, package | Cần liên kết tới ứng dụng và nhóm duy trì |
| CMDB và service catalog | Bản ghi hiện có, Owner, môi trường, quan hệ dịch vụ | Dữ liệu có thể cũ hoặc thiếu tài sản tạo tự động |
| Log, SIEM và APM | Tên host, user agent, service, kết nối và hành vi mới | Dữ liệu log cần được bảo vệ và kiểm soát truy cập |
| Procurement và hợp đồng | SaaS, nhà cung cấp, dịch vụ thuê ngoài | Dịch vụ có thể được thanh toán qua nhiều đơn vị |
| Bộ phận nghiệp vụ | Công cụ, thiết bị hoặc dịch vụ được dùng trong quy trình | Cần xác minh bằng chứng và chủ sở hữu thực tế |

Các nguồn cần có thông tin thời điểm thu thập, phạm vi bao phủ và giới hạn. Ví dụ, báo cáo cloud chỉ bao gồm hai tài khoản không thể được xem là inventory của toàn bộ tổ chức. Dữ liệu DNS có thể chứa bản ghi cũ, còn network flow logs chỉ phản ánh các kết nối được ghi nhận trong cửa sổ thời gian đã cấu hình.

## 5. Phát hiện theo từng lớp tài sản

### 5.1. Domain, hostname và chứng thư

Dấu hiệu có thể gồm hostname mới, DNS record không có trong service catalog, chứng thư được cấp cho một tên miền chưa rõ, hoặc hostname cũ vẫn phân giải tới dịch vụ đang hoạt động.

Cần xác minh:

- Tên đầy đủ, record type, giá trị đích và thời điểm quan sát.
- Chủ sở hữu domain và đơn vị quản lý DNS.
- Dịch vụ đích là hạ tầng tổ chức, CDN, SaaS hay nhà cung cấp.
- Môi trường và ứng dụng liên quan.
- Tình trạng chứng thư, thời hạn và đầu mối quản lý.
- Tài sản có còn cần thiết hay là endpoint cũ.

Không suy ra quyền sở hữu từ tên miền có chứa thương hiệu hoặc từ việc chứng thư có tên tổ chức. Hãy đối chiếu với hồ sơ domain, hợp đồng, cấu hình và chủ sở hữu có thẩm quyền.

### 5.2. IP, máy chủ và thiết bị mạng

Unknown asset có thể xuất hiện dưới dạng IP mới trong flow logs, máy chủ không có agent quản lý, thiết bị mạng không có bản ghi hoặc dịch vụ lắng nghe ngoài dự kiến.

Cần thu thập địa chỉ, thời điểm, nguồn phát hiện, giao thức, cổng, môi trường suy ra từ bằng chứng và quan hệ mạng. Đối chiếu với DHCP, IPAM, cloud network inventory, CMDB và hồ sơ vận hành.

Một IP công khai có thể được dùng chung bởi nhiều dịch vụ. Một địa chỉ nội bộ có thể được cấp lại cho máy khác. Vì vậy, cần ghi nhận thời điểm quan sát và định danh bổ sung trước khi gộp hoặc loại bỏ bản ghi.

### 5.3. Cloud và tài nguyên lưu trữ

Tìm tài khoản hoặc project chưa được đưa vào inventory, tài nguyên không có tag Owner, bucket không rõ mục đích, snapshot cũ, database ngoài sơ đồ hoặc role liên tài khoản chưa có hồ sơ.

Thông tin xác minh nên gồm:

- Cloud provider, account/subscription/project và region.
- Resource ID và loại tài nguyên.
- Tag, policy, thời điểm tạo và nhật ký thay đổi nếu có.
- Danh tính có quyền truy cập và đường kết nối.
- Loại dữ liệu, dung lượng hoặc nhãn phân loại đã được xác minh.
- Quan hệ với ứng dụng, backup và các tài nguyên khác.

Nếu có dấu hiệu tài nguyên công khai chứa dữ liệu nhạy cảm, hãy chuyển cảnh báo tới nhóm có thẩm quyền để áp dụng quy trình ứng phó. Không tự xóa hoặc thay đổi tài nguyên khi chưa có quyền và kế hoạch bảo toàn bằng chứng.

### 5.4. API, ứng dụng và dịch vụ

Một API có thể được phát hiện từ gateway, log, tài liệu OpenAPI, service mesh, frontend hoặc lưu lượng giữa các dịch vụ. Unknown asset có thể là route cũ, phiên bản API chưa đăng ký, endpoint thử nghiệm hoặc dịch vụ nội bộ không có Owner.

Xác minh chức năng, phương thức, phiên bản, môi trường, danh tính gọi, dữ liệu xử lý, nhóm tiêu thụ và chủ sở hữu mã nguồn. Cần phân biệt endpoint có hoạt động thực tế với route chỉ còn trong tài liệu hoặc cấu hình.

### 5.5. Danh tính và credential

Các dấu hiệu gồm service account không rõ ứng dụng bảo trợ, access key không có Owner, role không được tham chiếu, chứng thư dịch vụ sắp hết hạn hoặc tài khoản có hoạt động sau khi dự án đã kết thúc.

Đối chiếu danh tính với IAM, hệ thống quản lý secret, workload, pipeline, log đăng nhập và hồ sơ cấp quyền. Ghi nhận ai bảo trợ danh tính, tài nguyên được phép truy cập, quyền hiện tại, lần sử dụng gần nhất và thời hạn credential.

Không đưa secret, token hoặc private key vào inventory hay ticket. Chỉ ghi định danh an toàn, vị trí lưu trong hệ thống quản lý bí mật và đầu mối có quyền xử lý.

### 5.6. Repository và chuỗi cung ứng

Repository, package, image, runner hoặc pipeline không rõ chủ sở hữu có thể chứa mã đang được triển khai hoặc credential có quyền rộng.

Đối chiếu tên repository với service catalog, nhóm sở hữu, lịch sử phát hành, manifest triển khai, registry và pipeline. Một repository không có commit gần đây chưa chắc đã không còn được sử dụng; cần kiểm tra artifact và workload đang tham chiếu tới nó trước khi quyết định ngừng.

### 5.7. SaaS và nhà cung cấp

Unknown asset có thể là ứng dụng SaaS được đăng ký bằng email công ty, tích hợp OAuth, dịch vụ phân tích hoặc nền tảng hỗ trợ không có hồ sơ mua sắm.

Nguồn xác minh có thể gồm procurement, hợp đồng, danh sách ứng dụng được phê duyệt, OAuth app consent, log SSO và xác nhận từ đơn vị nghiệp vụ. Cần ghi nhận dữ liệu được chia sẻ, quyền tích hợp, tài khoản quản trị, điều khoản lưu trữ và trách nhiệm của nhà cung cấp.

## 6. Quy trình xác minh một unknown asset

Điều tra nên tiến hành từ bằng chứng ít tác động tới các bước xác minh sâu hơn đã được cho phép. Mỗi bước cần trả lời một câu hỏi cụ thể và lưu lại nguồn dữ liệu.

### Bước 1: Ghi nhận dấu hiệu phát hiện

Tạo một bản ghi tạm thời với mã phát hiện duy nhất. Ghi nguồn phát hiện, thời điểm, định danh quan sát được, môi trường hoặc vùng liên quan, người hoặc hệ thống tạo phát hiện và lý do cần điều tra.

Không gộp nhiều dấu hiệu vào một bản ghi chỉ vì chúng có tên gần giống. Giữ lại dữ liệu nguồn để có thể đối chiếu sau này.

### Bước 2: Chuẩn hóa định danh

Chuẩn hóa hostname, IP, resource ID, account ID, repository URL hoặc principal ID. Lưu cả giá trị gốc và giá trị chuẩn hóa nếu nguồn có thể thay đổi cách biểu diễn.

Đối với IP động, ghi thời điểm quan sát và nguồn cấp phát. Với tài nguyên cloud, dùng resource ID và account thay vì chỉ dựa vào tên hiển thị. Với danh tính, dùng immutable ID nếu hệ thống cung cấp.

### Bước 3: Đối chiếu các nguồn độc lập

Tìm bản ghi trùng hoặc liên quan trong CMDB, cloud inventory, DNS, IPAM, IAM, service catalog, repository và log. Ghi rõ nguồn nào xác nhận, nguồn nào mâu thuẫn và dữ liệu nào đã cũ.

Nhiều bản ghi cùng sao chép từ một nguồn gốc không được xem là nhiều bằng chứng độc lập. Ví dụ, CMDB và dashboard đều lấy dữ liệu từ cùng một API có thể cùng phản ánh một sai lệch.

### Bước 4: Xác minh quyền sở hữu và phạm vi

Xác định tài sản thuộc tổ chức, nhà cung cấp hay một bên khác. Liên hệ Asset Owner hoặc đơn vị quản lý phù hợp thông qua kênh nội bộ đã được thiết lập.

Nếu chưa xác định được quyền sở hữu hoặc quyền kiểm tra, không thực hiện tương tác chủ động ngoài phạm vi đã được phê duyệt. Việc phát hiện tài sản trong log hoặc DNS không tự cấp quyền quét hay khai thác tài sản đó.

### Bước 5: Xác định mục đích và trạng thái

Hỏi tài sản phục vụ ứng dụng, quy trình hoặc dự án nào; còn hoạt động không; môi trường nào; ai sử dụng; có kế hoạch ngừng không. Xác định trạng thái vòng đời: planned, active, deprecated, retired hoặc unknown.

Nếu tài sản được xác nhận hợp lệ, yêu cầu bổ sung bản ghi inventory và Owner. Nếu là tài sản mồ côi, chuyển tới quy trình chỉ định chủ sở hữu tạm thời và bàn giao. Nếu có dấu hiệu vi phạm chính sách, chuyển cho chức năng có thẩm quyền đánh giá.

### Bước 6: Đánh giá dữ liệu, quyền và phụ thuộc

Xác định loại dữ liệu và mức phân loại đã được xác minh, các danh tính truy cập, quyền mạng, endpoint liên quan và tài sản phụ thuộc. Không truy xuất nội dung dữ liệu nhạy cảm chỉ để nhận diện tài sản nếu không có quyền và nhu cầu rõ ràng.

### Bước 7: Gán trạng thái và mức ưu tiên

Đánh dấu trạng thái điều tra, độ tin cậy của bằng chứng, mức phơi bày, tác động tiềm tàng, người phụ trách và thời hạn rà soát tiếp theo. Nếu chưa đủ bằng chứng, giữ trạng thái chưa xác minh thay vì ép thành kết luận.

### Bước 8: Quyết định và xác minh hành động

Chủ sở hữu hoặc người có thẩm quyền quyết định đăng ký, chuyển giao, giới hạn, ngừng hoặc tiếp tục theo dõi. Sau hành động, kiểm tra bằng chứng thay đổi, cập nhật inventory và đóng bản ghi điều tra khi tiêu chí hoàn tất đã đạt.

## 7. Đánh giá độ tin cậy của bằng chứng

Không phải mọi dấu hiệu đều có giá trị như nhau. Để tránh kết luận vội, hãy ghi nhận nguồn, tính mới và mức độ trực tiếp của bằng chứng.

| Mức bằng chứng | Mô tả | Ví dụ |
|---|---|---|
| Cao | Nguồn có thẩm quyền và định danh khớp trực tiếp | Cloud API trả resource ID trong account đã xác minh; Asset Owner xác nhận |
| Trung bình | Nhiều dấu hiệu nhất quán nhưng còn thiếu xác nhận trực tiếp | DNS, log và service catalog cùng chỉ tới một dịch vụ |
| Thấp | Một dấu hiệu đơn lẻ hoặc có thể bị dùng chung, lỗi thời | Một IP trong log cũ hoặc hostname suy ra từ tên |
| Mâu thuẫn | Các nguồn đáng tin cậy đưa ra thông tin khác nhau | CMDB ghi retired nhưng cloud inventory cho thấy tài nguyên còn chạy |

Có thể dùng các trường sau để đánh giá:

- **Source authority:** nguồn có thẩm quyền đối với loại dữ liệu đang xác minh hay không.
- **Freshness:** dữ liệu được cập nhật lúc nào và có phù hợp với thời điểm phát hiện không.
- **Specificity:** bằng chứng xác định chính xác tài sản hay chỉ là dấu hiệu gần đúng.
- **Independence:** các nguồn có độc lập hay cùng sao chép một nguồn gốc.
- **Consistency:** các trường quan trọng có nhất quán giữa nguồn không.
- **Owner confirmation:** chủ sở hữu hoặc đơn vị quản lý đã xác nhận chưa.

Ví dụ, một bản ghi DNS cũ có thể chỉ ra hostname từng tồn tại. Cloud inventory hiện tại và log vận hành có thể giúp xác minh hostname đó còn hoạt động hay không. Nếu hai nguồn mâu thuẫn, cần ghi nhận thời điểm và điều tra tiếp thay vì tự chọn một nguồn thuận tiện.

## 8. Phân loại mức độ ưu tiên

Không phải unknown asset nào cũng cần xử lý ngay. Ưu tiên cần phản ánh khả năng tiếp cận, dữ liệu, quyền, phạm vi ảnh hưởng và độ tin cậy của phát hiện.

Có thể đánh giá theo các chiều sau:

- **Exposure:** Internet, đối tác, mạng nội bộ, mạng quản trị hoặc cô lập.
- **Data sensitivity:** có dấu hiệu xử lý dữ liệu công khai, nội bộ, bí mật hoặc dữ liệu nhạy cảm.
- **Privilege:** có danh tính quyền rộng, quyền quản trị hoặc khả năng truy cập chéo hệ thống.
- **Business criticality:** mức ảnh hưởng nếu tài sản bị lộ, sửa đổi hoặc ngừng hoạt động.
- **Reachability:** tài sản có đường kết nối tới dữ liệu hoặc hệ thống quan trọng hay không.
- **Evidence confidence:** độ tin cậy của định danh và dấu hiệu rủi ro.
- **Detectability:** có log, cảnh báo và khả năng truy vết hay không.

Bảng dưới đây chỉ là gợi ý sàng lọc. Quy tắc phân loại cuối cùng cần theo hệ thống quản lý rủi ro của tổ chức.

| Tình huống | Ưu tiên gợi ý | Lý do |
|---|---|---|
| Bucket công khai có bằng chứng chứa dữ liệu nhạy cảm | Khẩn cấp | Có khả năng truy cập dữ liệu trực tiếp từ bên ngoài |
| Service account chưa rõ Owner có quyền quản trị nhiều tài khoản cloud | Cao | Quyền rộng và thiếu người bảo trợ làm tăng nguy cơ |
| Hostname public mới xuất hiện, chưa rõ dịch vụ đích | Cao hoặc cần xác minh nhanh | Phơi bày công khai nhưng danh tính chưa rõ |
| Repository cũ được pipeline production tham chiếu | Cao | Có thể tác động tới nguồn mã triển khai |
| Máy chủ nội bộ không có bản ghi, chưa thấy dữ liệu hoặc quyền đặc biệt | Trung bình | Cần xác minh chủ sở hữu và mục đích |
| DNS record cũ không còn phân giải và không có tham chiếu | Thấp hơn sau khi xác minh | Có thể là dấu vết lịch sử, cần bằng chứng trước khi đóng |

Một tài sản chưa rõ chủ sở hữu không nên tự động được chấm điểm rủi ro tối đa. Tuy nhiên, mức độ không chắc chắn có thể làm tăng ưu tiên điều tra khi tài sản phơi bày rộng hoặc có quyền đáng kể. Cần phân biệt mức ưu tiên xác minh với mức độ nghiêm trọng của một lỗ hổng đã được xác nhận.

## 9. Xử lý unknown asset theo kết quả xác minh

Sau điều tra, mỗi tài sản cần có một quyết định và người chịu trách nhiệm.

| Kết quả | Hành động | Điều kiện hoàn tất |
|---|---|---|
| Tài sản hợp lệ, còn hoạt động | Đăng ký vào inventory và gán Owner | Đủ định danh, môi trường, mục đích, Owner và kiểm soát |
| Tài sản hợp lệ nhưng thiếu metadata | Bổ sung bản ghi và quan hệ | Trường bắt buộc đã được xác minh |
| Tài sản mồ côi | Chỉ định Owner tạm thời và lập kế hoạch chuyển giao | Có người tiếp nhận hoặc quyết định ngừng |
| Tài sản không còn cần thiết | Lập kế hoạch decommission | Dữ liệu, quyền, DNS, endpoint và phụ thuộc đã được xử lý |
| Tài sản của nhà cung cấp | Ghi nhận phụ thuộc, Owner nội bộ và ranh giới trách nhiệm | Có xác nhận hợp đồng hoặc đầu mối dịch vụ |
| Dấu hiệu shadow IT hoặc vi phạm chính sách | Chuyển tới bộ phận quản trị, bảo mật hoặc tuân thủ có thẩm quyền | Có quyết định xử lý và hồ sơ liên quan |
| False positive | Ghi bằng chứng loại trừ và điều chỉnh logic phát hiện | Có lý do, nguồn và ngày rà soát |
| Chưa thể xác minh | Giữ trạng thái unknown, chỉ định người theo dõi và thời hạn | Có kế hoạch điều tra tiếp hoặc quyết định cấp quản lý |

Không tự ý xóa tài nguyên hoặc thu hồi quyền chỉ dựa trên tên lạ. Một tài sản tưởng như bỏ quên có thể là thành phần phục hồi thảm họa, dịch vụ kế toán hoặc hệ thống dùng chung. Trước khi thay đổi, cần xác minh phụ thuộc, chủ sở hữu, tác động và kế hoạch phục hồi theo quy trình.

## 10. Quy trình phối hợp và chuyển cấp

Một unknown asset có thể liên quan nhiều nhóm. Cần xác định đầu mối điều phối để tránh việc nhiều nhóm cùng tìm hiểu nhưng không ai chịu trách nhiệm kết luận.

Vai trò thường tham gia:

- **Security / Attack Surface Management:** phát hiện, chuẩn hóa, điều tra ban đầu, đánh giá dấu hiệu rủi ro và theo dõi.
- **Asset Owner:** xác nhận mục đích, quyền sở hữu, mức quan trọng và quyết định nghiệp vụ trong thẩm quyền.
- **Platform / Cloud Operations:** xác minh tài nguyên, cấu hình, account và trạng thái vận hành.
- **Network Operations:** xác minh IPAM, DNS, luồng mạng và thiết bị.
- **IAM:** xác minh principal, role, credential và quyền truy cập.
- **Application / Data Owner:** xác minh chức năng, dữ liệu và phụ thuộc nghiệp vụ.
- **Procurement / Vendor Management:** xác minh hợp đồng và dịch vụ nhà cung cấp.
- **Risk / Compliance:** xử lý trường hợp có dấu hiệu vi phạm chính sách hoặc nghĩa vụ quản lý.

Có thể áp dụng luồng sau:

~~~mermaid
flowchart TD
    A["Nguồn phát hiện ghi nhận dấu hiệu"] --> B["Tạo bản ghi unknown asset"]
    B --> C["Chuẩn hóa định danh và đối chiếu inventory"]
    C --> D{"Đã xác định tài sản?"}
    D -->|Có| E["Xác minh Owner, mục đích và trạng thái"]
    D -->|Chưa| F["Thu thập thêm bằng chứng được phép"]
    F --> G{"Có dấu hiệu rủi ro cao?"}
    G -->|Có| H["Chuyển cấp theo quy trình an ninh"]
    G -->|Không| I["Gán người điều tra và thời hạn"]
    H --> E
    I --> E
    E --> J{"Kết quả xác minh"}
    J -->|Hợp lệ| K["Đăng ký inventory và gán Owner"]
    J -->|Mồ côi| L["Chỉ định Owner tạm thời hoặc chuyển giao"]
    J -->|Không cần thiết| M["Lập kế hoạch ngừng tài sản"]
    J -->|Vi phạm chính sách| N["Chuyển quy trình quản trị phù hợp"]
    J -->|Chưa rõ| O["Giữ unknown và tiếp tục theo dõi"]
    K --> P["Xác minh hành động và đóng bản ghi"]
    L --> P
    M --> P
    N --> P
    O --> Q["Rà soát lại theo thời hạn"]
~~~

Thời hạn chuyển cấp nên dựa trên mức độ phơi bày và tác động. Ví dụ, tài nguyên công khai có dấu hiệu dữ liệu nhạy cảm cần được báo ngay theo quy trình sự cố; hostname nội bộ chưa rõ chủ sở hữu có thể được xử lý theo SLA điều tra thông thường.

## 11. Mẫu bản ghi unknown asset

Bản ghi cần đủ thông tin để người khác tiếp tục điều tra mà không phải bắt đầu lại. Tối thiểu nên có:

| Trường | Nội dung |
|---|---|
| Finding ID | Mã phát hiện duy nhất |
| Observed identifier | Hostname, IP, resource ID, principal ID hoặc repository |
| Asset type | Loại tài sản đang nghi ngờ |
| Discovery source | Nguồn và truy vấn hoặc báo cáo tạo ra dấu hiệu |
| First seen / Last seen | Thời điểm đầu tiên và gần nhất quan sát |
| Scope / environment | Phạm vi tài khoản, mạng hoặc môi trường liên quan |
| Evidence | Dữ liệu quan sát được, tham chiếu log hoặc cấu hình |
| Confidence | Cao, trung bình, thấp hoặc mâu thuẫn |
| Owner status | Confirmed, candidate, unknown hoặc orphaned |
| Exposure | Public, partner, internal, restricted hoặc isolated |
| Data / privilege | Dữ liệu hoặc quyền đã xác minh; ghi rõ phần chưa biết |
| Dependencies | Hệ thống liên quan đã xác minh |
| Priority | Mức ưu tiên điều tra |
| Assigned team | Nhóm chịu trách nhiệm tiếp tục xác minh |
| Decision | Register, transfer, restrict, retire, escalate hoặc monitor |
| Due date / review date | Thời hạn và ngày rà soát tiếp theo |
| Closure evidence | Bằng chứng xác nhận quyết định đã hoàn tất |

### 11.1. Ví dụ bản ghi dạng YAML

~~~yaml
finding_id: UAS-2026-0042
observed_identifier:
  type: cloud_storage_resource
  value: resource-id-redacted
  account_id: cloud-account-staging
discovery:
  source: cloud_inventory
  first_seen: "2026-11-20T08:15:00+07:00"
  last_seen: "2026-11-21T10:30:00+07:00"
  evidence_reference: SECINV-LOG-0042
asset:
  type: object_storage
  environment: staging
  identity_status: unverified
  owner_status: unknown
  lifecycle_status: unknown
exposure:
  public_access: not_verified
  network_reachability: not_verified
data:
  classification: unknown
  evidence_of_sensitive_data: not_assessed
dependencies: []
assessment:
  confidence: medium
  priority: investigation_required
  reason: resource_has_no_owner_metadata
assignment:
  team: cloud_asset_management
  due_date: "2026-11-25"
decision:
  status: investigating
  action: verify_owner_and_access_policy
  closure_evidence: []
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Không ghi secret, token, nội dung dữ liệu nhạy cảm hoặc thông tin định danh không cần thiết vào bản ghi. Các trường not_verified và unknown thể hiện điều chưa được xác minh, không phải kết luận rằng cấu hình hoặc dữ liệu chắc chắn an toàn.

## 12. Quản lý false positive và trùng lặp

Discovery có thể tạo nhiều bản ghi cho cùng một tài sản hoặc phát hiện những dấu hiệu không đại diện cho tài sản độc lập. Nếu không xử lý, inventory sẽ phình to và làm giảm khả năng ưu tiên.

### 12.1. Nhận diện trùng lặp

Có thể so sánh theo:

- Resource ID hoặc immutable identifier.
- Cloud account, region và loại tài nguyên.
- Hostname chuẩn hóa và thời điểm phân giải.
- IP cùng thông tin cấp phát và khoảng thời gian.
- Principal ID và hệ thống định danh.
- Repository ID, registry và digest của artifact.

Không chỉ dựa vào tên hiển thị. Hai bucket có cùng tên ở hai account khác nhau vẫn là hai tài sản riêng. Một IP có thể được cấp lại cho tài sản khác theo thời gian.

### 12.2. Ghi nhận false positive

Khi xác định dấu hiệu không phải tài sản cần theo dõi, ghi rõ:

- Định danh và nguồn phát hiện ban đầu.
- Bằng chứng loại trừ và nguồn có thẩm quyền.
- Lý do loại trừ, ví dụ IP CDN dùng chung hoặc record lịch sử.
- Phạm vi và thời điểm kết luận có hiệu lực.
- Người xác minh và ngày rà soát.
- Điều kiện khiến phát hiện cần được mở lại.

Không xóa dấu vết điều tra chỉ để làm sạch dashboard. Lưu quyết định loại trừ giúp người khác hiểu vì sao một dấu hiệu không còn được theo dõi và tránh lặp lại cùng một cuộc điều tra.

## 13. Giảm số lượng unknown asset một cách bền vững

Xử lý từng phát hiện là cần thiết, nhưng tổ chức cũng cần giảm nguyên nhân tạo ra tài sản chưa rõ.

**Bắt buộc metadata khi tạo tài sản.** Quy trình cấp cloud resource, domain, repository, API và service account nên yêu cầu Asset ID, Owner, môi trường, mục đích và ngày rà soát.

**Tự động liên kết Owner.** Dùng tag, project, nhóm repository hoặc service catalog để gắn tài sản với đơn vị chịu trách nhiệm. Metadata cần có quy tắc kiểm tra và cập nhật khi chuyển giao.

**Đưa discovery vào quy trình thay đổi.** Khi tạo endpoint, account, role, bucket hoặc pipeline, tự động cập nhật inventory hoặc tạo nhiệm vụ xác minh nếu thiếu trường bắt buộc.

**Đối chiếu nhiều nguồn theo lịch.** So sánh cloud inventory, DNS, IAM, EDR, API gateway và CMDB để phát hiện tài sản mới, biến mất hoặc sai lệch.

**Quản lý tài sản dùng chung và nhà cung cấp.** Ghi rõ ranh giới trách nhiệm, đầu mối nội bộ, hợp đồng và dữ liệu được chia sẻ.

**Đưa decommission vào vòng đời.** Khi ngừng ứng dụng, cần xử lý endpoint, DNS, quyền, backup, repository, service account và dữ liệu còn lại. Việc xóa bản ghi inventory không thay thế quá trình loại bỏ tài sản thực tế.

**Theo dõi SLA điều tra.** Mỗi unknown asset cần người phụ trách, thời hạn và trạng thái. Các trường hợp quá hạn cần được chuyển cấp.

## 14. Chỉ số theo dõi unknown asset

Các chỉ số giúp đánh giá chất lượng inventory và hiệu quả điều tra. Nên đo cả số lượng, tuổi tồn tại, độ phơi bày và chất lượng xác minh.

| Chỉ số | Cách hiểu | Ý nghĩa |
|---|---|---|
| Unknown asset count | Số tài sản đang ở trạng thái unknown | Quy mô khoảng trống inventory |
| Unknown asset age | Thời gian từ lần đầu phát hiện đến hiện tại | Xác định tài sản tồn đọng lâu |
| High exposure unknown count | Số unknown asset có dấu hiệu phơi bày cao | Hỗ trợ ưu tiên điều tra |
| Owner assignment rate | Tỷ lệ unknown có nhóm hoặc Owner nhận xử lý | Đo khả năng điều phối |
| Verification SLA attainment | Tỷ lệ được xác minh trong thời hạn | Đo tốc độ xử lý |
| Conversion to registered assets | Tỷ lệ tài sản hợp lệ được bổ sung vào inventory | Đo hiệu quả hoàn thiện dữ liệu |
| Orphan resolution rate | Tỷ lệ tài sản mồ côi được chuyển giao hoặc ngừng | Đo chất lượng quản lý vòng đời |
| False-positive rate | Tỷ lệ phát hiện được xác minh là false positive | Đánh giá chất lượng nguồn và quy tắc phát hiện |
| Reopened finding rate | Tỷ lệ bản ghi phải mở lại do kết luận thiếu căn cứ | Đo chất lượng xác minh và đóng phát hiện |

Cần xác định mẫu số, khoảng thời gian và cách tính thống nhất. Ví dụ, số unknown asset giảm có thể do inventory tốt hơn, nhưng cũng có thể do nguồn discovery ngừng thu thập. Vì vậy, nên theo dõi cùng mức bao phủ nguồn, thời điểm đồng bộ và số lượng tài sản mới được phát hiện.

## 15. Sai lầm thường gặp

**Coi mọi tài sản chưa có trong CMDB là trái phép.** CMDB có thể thiếu hoặc cập nhật chậm. Xác minh quyền sở hữu và quy trình tạo tài sản trước khi kết luận.

**Chỉ dùng một nguồn discovery.** Mỗi công cụ có phạm vi bao phủ và giới hạn riêng. Kết hợp cloud, DNS, IAM, network, endpoint và thông tin nghiệp vụ.

**Gộp tài sản theo tên hoặc IP.** Tên có thể trùng và IP có thể được cấp lại. Dùng định danh ổn định, account và thời điểm quan sát.

**Tương tác chủ động khi chưa rõ quyền.** Phát hiện một hostname hoặc IP không tự cấp quyền quét. Xác minh phạm vi và phê duyệt trước khi thực hiện kiểm tra chủ động.

**Đánh dấu unknown là low risk.** Thiếu thông tin không đồng nghĩa tác động thấp. Xem xét mức phơi bày và quyền có thể liên quan để ưu tiên điều tra.

**Đánh dấu mọi unknown là critical.** Điều này làm nhiễu hàng đợi và khiến nhóm bỏ qua cảnh báo thực sự quan trọng. Tách mức ưu tiên điều tra khỏi mức nghiêm trọng đã xác nhận.

**Xóa tài sản mồ côi ngay lập tức.** Tài sản có thể còn phụ thuộc hoặc chứa dữ liệu cần lưu giữ. Xác minh tác động, quyền và kế hoạch decommission.

**Đóng bản ghi không có bằng chứng.** Một lời xác nhận miệng hoặc tên nhóm suy đoán chưa đủ. Ghi nguồn, người xác minh và lý do kết luận.

**Không cập nhật inventory sau điều tra.** Nếu chỉ đóng ticket mà không cập nhật nguồn inventory, cùng một tài sản có thể bị phát hiện lại và tiếp tục tạo nhiễu.

## 16. Quy trình vận hành có thể áp dụng

Một vòng quản lý unknown asset có thể thực hiện theo trình tự:

1. Thu thập dấu hiệu từ các nguồn discovery đã được phê duyệt.
2. Tạo bản ghi tạm thời và lưu nguồn, thời điểm, định danh gốc.
3. Chuẩn hóa định danh và đối chiếu với inventory hiện có.
4. Đánh giá độ tin cậy của bằng chứng và xác định nguồn cần xác minh tiếp.
5. Xác minh quyền sở hữu, mục đích, môi trường và trạng thái vòng đời.
6. Xác định dữ liệu, danh tính, quyền truy cập và phụ thuộc trong phạm vi được phép.
7. Phân loại unknown, unregistered, orphaned, unauthorized hoặc false positive theo bằng chứng.
8. Gán nhóm chịu trách nhiệm, mức ưu tiên và thời hạn.
9. Quyết định đăng ký, chuyển giao, giới hạn, ngừng, chuyển cấp hoặc tiếp tục theo dõi.
10. Xác minh hành động, cập nhật inventory và lưu bằng chứng đóng.
11. Đối chiếu lại theo lịch để phát hiện tài sản mới hoặc tái xuất hiện.

Kết quả của một vòng điều tra nên gồm bản ghi tài sản có định danh, nguồn bằng chứng, trạng thái và độ tin cậy, Owner hoặc nhóm điều tra, đánh giá mức phơi bày, quyết định xử lý và bằng chứng xác nhận. Những thông tin này giúp nhóm bảo mật, hạ tầng, ứng dụng và quản trị tài sản cùng làm việc trên một dữ liệu thống nhất.

## Kết luận

Unknown asset là dấu hiệu cho thấy tổ chức chưa có đủ thông tin để quản lý một thành phần trong bề mặt tấn công. Cần ghi nhận dấu hiệu, chuẩn hóa định danh, đối chiếu nhiều nguồn, xác minh quyền sở hữu và mục đích, đánh giá dữ liệu cùng đường truy cập rồi chọn cách xử lý có người chịu trách nhiệm. Khi quy trình discovery, đăng ký tài sản, chuyển giao và decommission được liên kết với nhau, số tài sản chưa rõ sẽ giảm, inventory phản ánh sát môi trường thực tế hơn và các điểm phơi bày quan trọng được xử lý đúng ưu tiên.
