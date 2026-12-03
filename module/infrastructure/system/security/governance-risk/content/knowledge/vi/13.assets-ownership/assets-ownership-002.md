# Asset inventory

## Danh mục tài sản trong quản trị rủi ro an toàn thông tin

**Asset inventory (danh mục tài sản)** là tập hợp hồ sơ có cấu trúc giúp tổ chức nhận diện những tài sản cần được quản lý và bảo vệ, hiểu mục đích sử dụng, giá trị, chủ sở hữu, vị trí, dữ liệu được xử lý và quan hệ phụ thuộc của từng tài sản. Danh mục là một trong những đầu vào quan trọng để xác định phạm vi governance, đánh giá rủi ro, phân công trách nhiệm, lựa chọn kiểm soát và tạo bằng chứng phục vụ quyết định cũng như kiểm toán.

Trong module `SECURITY_GOVERNANCE_RISK`, quản trị rủi ro bắt đầu từ việc hiểu tổ chức đang bảo vệ những gì. Nếu tổ chức không biết dữ liệu khách hàng nằm ở đâu, ứng dụng nào hỗ trợ dịch vụ trọng yếu, tài khoản nào có quyền quản trị hoặc nhà cung cấp nào đang xử lý thông tin, việc đánh giá rủi ro sẽ thiếu cơ sở. Một danh mục tài sản hữu ích giúp trả lời: tài sản là gì, phục vụ mục tiêu nào, ai chịu trách nhiệm, quan trọng đến đâu, được kết nối với thành phần nào và cần được bảo vệ ra sao.

Danh mục tài sản không chỉ là bảng liệt kê thiết bị. Tài sản có thể là thông tin, dữ liệu, dịch vụ, ứng dụng, phần cứng, phần mềm, tài khoản, khóa bí mật, quy trình, con người, cơ sở vật chất hoặc dịch vụ do bên thứ ba cung cấp. Phạm vi chi tiết phụ thuộc mục tiêu quản trị và mức độ rủi ro; điều quan trọng là không bỏ sót thành phần có thể ảnh hưởng đáng kể đến tính bảo mật, toàn vẹn hoặc sẵn sàng của thông tin và dịch vụ.

## 1. Vì sao cần asset inventory?

Một tổ chức có thể sở hữu hàng trăm ứng dụng, nhiều môi trường cloud, hàng nghìn tài khoản và nhiều nhà cung cấp. Các thành phần này thay đổi liên tục khi có dự án mới, tích hợp, chuyển đổi nền tảng, thay đổi nhân sự hoặc kết thúc hợp đồng. Nếu thông tin chỉ nằm trong trí nhớ của từng nhóm, tổ chức khó xác định phạm vi rủi ro và không thể bảo đảm các quyết định được đưa ra dựa trên dữ liệu đầy đủ.

Asset inventory hỗ trợ các mục tiêu sau:

- **Xác định phạm vi:** biết hệ thống, dữ liệu, đơn vị và bên thứ ba nào thuộc chương trình quản trị hoặc một lần đánh giá cụ thể.
- **Phân công trách nhiệm:** xác định asset owner, custodian, technical owner và người vận hành phù hợp.
- **Đánh giá rủi ro:** hiểu giá trị, mức nhạy cảm, tác động nếu tài sản bị lộ, bị sửa đổi hoặc không thể truy cập.
- **Lựa chọn kiểm soát:** áp dụng yêu cầu bảo vệ theo loại tài sản, dữ liệu, môi trường và mức độ quan trọng.
- **Quản lý thay đổi:** phát hiện tài sản mới, thay đổi cấu hình, chuyển giao, di chuyển dữ liệu hoặc ngừng sử dụng.
- **Ứng phó sự cố:** nhanh chóng xác định tài sản, dữ liệu, người phụ trách và các hệ thống liên quan khi có sự cố.
- **Quản lý nhà cung cấp:** nhận diện dịch vụ bên ngoài, dữ liệu được chia sẻ, quyền truy cập và phụ thuộc trọng yếu.
- **Bằng chứng và kiểm toán:** chứng minh tổ chức có cơ chế nhận diện, quản lý và rà soát tài sản.

Ví dụ, khi phát hiện tài khoản cloud bị xâm nhập, nhóm ứng phó cần biết tài khoản đó quản lý tài nguyên nào, dữ liệu nào có thể bị truy cập, dịch vụ nào phụ thuộc và ai có quyền quyết định cô lập. Danh mục được cập nhật tốt giúp rút ngắn thời gian điều tra và giảm nguy cơ bỏ sót tài sản liên quan.

## 2. Tài sản là gì và cần kiểm kê những nhóm nào?

Tài sản trong quản trị an toàn thông tin là bất kỳ thứ gì có giá trị đối với tổ chức hoặc có thể ảnh hưởng đến hoạt động, thông tin và mục tiêu của tổ chức. Một cách phân loại thực tế gồm:

| Nhóm tài sản | Thành phần thường gặp | Ví dụ |
|---|---|---|
| Thông tin và dữ liệu | Dữ liệu nghiệp vụ, dữ liệu cá nhân, hồ sơ, tài liệu, bản ghi, log, metadata và bản sao | Hồ sơ khách hàng, giao dịch, hợp đồng, nhật ký truy cập |
| Dịch vụ và quy trình nghiệp vụ | Dịch vụ tạo giá trị, quy trình xử lý và hoạt động hỗ trợ | Thanh toán, chăm sóc khách hàng, quản lý đơn hàng |
| Ứng dụng và phần mềm | Ứng dụng nội bộ, SaaS, API, phần mềm thương mại, mã nguồn và thành phần phụ thuộc | CRM, cổng khách hàng, hệ thống ERP, thư viện phần mềm |
| Hạ tầng và phần cứng | Máy chủ, máy trạm, thiết bị di động, thiết bị mạng, thiết bị lưu trữ và thiết bị chuyên dụng | Máy chủ Linux, laptop, router, thiết bị IoT |
| Nền tảng và môi trường | Tài khoản cloud, tenant, cluster, máy ảo, container, môi trường phát triển và vận hành | Cloud subscription, Kubernetes cluster, production environment |
| Danh tính và quyền truy cập | Tài khoản người dùng, tài khoản đặc quyền, tài khoản dịch vụ, nhóm quyền, token và chứng thư | Tài khoản quản trị, service account, API token |
| Bí mật và tài sản mật mã | Khóa mã hóa, private key, chứng thư, seed, thông tin xác thực và cấu hình quản lý khóa | Khóa TLS, khóa mã hóa dữ liệu, secret trong vault |
| Nhân sự và tri thức | Vai trò, kỹ năng, tri thức chuyên môn và năng lực phụ thuộc vào cá nhân | Quản trị viên duy nhất hiểu hệ thống cũ, chuyên gia vận hành |
| Nhà cung cấp và dịch vụ bên ngoài | Đơn vị lưu trữ, xử lý, truyền tải, hỗ trợ hoặc vận hành hệ thống | Cloud provider, cổng thanh toán, dịch vụ email |
| Cơ sở vật chất | Văn phòng, trung tâm dữ liệu, phòng máy, nguồn điện, thiết bị làm mát và kiểm soát ra vào | Data center, phòng máy chủ, kho lưu trữ băng từ |

Không phải mọi tổ chức đều cần lưu mọi nhóm trong cùng một công cụ. Tuy nhiên, tài sản có ảnh hưởng đến dữ liệu hoặc dịch vụ trong phạm vi cần được nhận diện và liên kết đủ rõ. Ví dụ, nếu nhà cung cấp quản lý một thành phần quan trọng, hồ sơ tài sản nên ghi nhận nhà cung cấp và dịch vụ liên quan, ngay cả khi tổ chức không trực tiếp sở hữu phần cứng.

### Tài sản chính và tài sản hỗ trợ

Có thể phân biệt **tài sản chính (primary assets)** và **tài sản hỗ trợ (supporting assets)** để hiểu mối quan hệ giữa giá trị nghiệp vụ và thành phần kỹ thuật.

- Tài sản chính thường là thông tin, dữ liệu hoặc quy trình nghiệp vụ mà tổ chức cần bảo vệ.
- Tài sản hỗ trợ là hệ thống, ứng dụng, hạ tầng, con người, địa điểm hoặc dịch vụ cần thiết để lưu trữ, xử lý, truyền tải hoặc bảo vệ tài sản chính.

Ví dụ, dữ liệu giao dịch là tài sản chính; ứng dụng thanh toán, cơ sở dữ liệu, tài khoản cloud, hệ thống định danh, đường truyền và nhà cung cấp trung tâm dữ liệu là các tài sản hỗ trợ. Phân biệt này giúp đánh giá tác động từ dữ liệu và hoạt động kinh doanh xuống các thành phần kỹ thuật, đồng thời xác định phụ thuộc có thể tạo rủi ro lan truyền.

## 3. Phân biệt asset inventory với CMDB và data inventory

Các hệ thống quản lý tài sản có thể dùng chung dữ liệu nhưng phục vụ mục đích khác nhau. Không nên mặc định một công cụ duy nhất đã bao phủ mọi loại tài sản.

| Hồ sơ hoặc hệ thống | Trọng tâm | Ví dụ trường thông tin |
|---|---|---|
| **Asset inventory** | Nhận diện tài sản có giá trị, owner, phân loại, mức quan trọng và yêu cầu bảo vệ | Asset ID, loại tài sản, owner, phân loại dữ liệu, criticality, trạng thái |
| **CMDB (Configuration Management Database)** | Cấu hình và quan hệ giữa các configuration item phục vụ quản lý dịch vụ CNTT | CI ID, phiên bản, cấu hình, môi trường, quan hệ phụ thuộc, trạng thái thay đổi |
| **Data inventory / data catalog** | Tập dữ liệu, nguồn, mục đích xử lý, luồng, vị trí, chủ thể dữ liệu và thời hạn lưu giữ | Data set, data owner, classification, processing purpose, location, retention |
| **Software inventory / SBOM** | Phần mềm, phiên bản và thành phần phụ thuộc | Package, version, vendor, license, dependency, vulnerability |
| **Identity inventory** | Danh tính, tài khoản, quyền và vòng đời truy cập | Account ID, identity owner, privilege, status, last review |
| **Vendor inventory** | Nhà cung cấp, dịch vụ, hợp đồng và mức độ trọng yếu | Vendor ID, service, data access, contract owner, risk tier |

Asset inventory có thể liên kết đến CMDB, data catalog, hệ thống IAM, nền tảng cloud và hồ sơ nhà cung cấp thông qua mã định danh hoặc quan hệ tham chiếu. Cách này giúp tránh sao chép cùng một dữ liệu ở nhiều nơi và giảm mâu thuẫn. Tuy nhiên, tổ chức cần xác định nguồn dữ liệu có thẩm quyền cho từng trường. CMDB có thể là nguồn tốt cho cấu hình máy chủ, trong khi chủ sở hữu nghiệp vụ mới là nguồn phù hợp để xác nhận giá trị và tác động của dịch vụ.

## 4. Định danh và cấu trúc bản ghi tài sản

Mỗi tài sản cần có định danh ổn định để có thể liên kết với rủi ro, kiểm soát, sự cố, thay đổi và bằng chứng. Tên hiển thị có thể thay đổi; mã định danh nên được quản lý theo quy tắc nhất quán và không tái sử dụng tùy tiện.

Một bản ghi tài sản có thể gồm các trường sau:

| Trường | Mục đích |
|---|---|
| Asset ID | Mã duy nhất dùng để tham chiếu tài sản |
| Tên tài sản | Tên dễ hiểu và có thể tìm kiếm |
| Loại tài sản | Dữ liệu, ứng dụng, hạ tầng, danh tính, dịch vụ hoặc nhóm khác |
| Mô tả và mục đích | Tài sản làm gì, hỗ trợ quy trình hoặc dịch vụ nào |
| Asset owner | Người chịu trách nhiệm về giá trị, mục đích và rủi ro của tài sản |
| Technical owner / custodian | Người hoặc nhóm quản lý kỹ thuật và duy trì tài sản |
| Đơn vị sử dụng | Bộ phận nghiệp vụ hoặc nhóm phụ thuộc vào tài sản |
| Phân loại dữ liệu | Mức nhạy cảm và loại thông tin được xử lý |
| Mức độ quan trọng | Tác động đến bảo mật, toàn vẹn, sẵn sàng và hoạt động |
| Vị trí và môi trường | Địa điểm, vùng cloud, tenant, production, test hoặc nơi lưu trữ |
| Quan hệ phụ thuộc | Hệ thống, dữ liệu, dịch vụ, nhà cung cấp và tài sản liên quan |
| Kết nối và giao diện | API, network path, luồng dữ liệu hoặc phương thức truy cập |
| Yêu cầu bảo vệ | Kiểm soát, sao lưu, phục hồi, giám sát và quyền truy cập cần thiết |
| Trạng thái vòng đời | Đề xuất, phát triển, vận hành, tạm ngừng, ngừng sử dụng hoặc lưu trữ |
| Nguồn dữ liệu | Hệ thống hoặc người cung cấp thông tin |
| Ngày xác minh | Thời điểm gần nhất thông tin được xác nhận |
| Người cập nhật | Người chịu trách nhiệm cập nhật hoặc xác nhận bản ghi |

Không phải tài sản nào cũng cần mọi trường. Một hồ sơ thiết bị có thể cần serial number, hostname, địa chỉ mạng và vị trí; một tập dữ liệu cần nguồn, mục đích xử lý, chủ sở hữu, phân loại, vị trí và thời hạn lưu; một nhà cung cấp cần dịch vụ, hợp đồng, dữ liệu truy cập và đầu mối quản lý. Tổ chức nên định nghĩa bộ trường tối thiểu chung và trường bổ sung theo loại tài sản.

### Quy tắc đặt mã định danh

Mã tài sản nên duy nhất, ổn định và không chứa thông tin nhạy cảm không cần thiết. Có thể dùng UUID hoặc mã nội bộ theo quy tắc đã công bố. Không nên mã hóa quá nhiều thuộc tính vào ID vì loại, đơn vị hoặc vị trí có thể thay đổi theo thời gian.

Nếu một tài sản được thay thế hoặc di chuyển, cần xác định đó là cùng một tài sản được cập nhật hay một tài sản mới có quan hệ kế thừa. Việc này giúp lịch sử rủi ro, sự cố và thay đổi không bị đứt đoạn. Các mã từ hệ thống nguồn nên được lưu dưới dạng external ID để đối chiếu.

## 5. Asset owner và các vai trò liên quan

**Asset owner (chủ sở hữu tài sản)** là người chịu trách nhiệm về mục đích, giá trị, yêu cầu và rủi ro của tài sản trong phạm vi được giao. Asset owner thường hiểu tài sản hỗ trợ mục tiêu nào, ai cần sử dụng, tác động khi tài sản bị gián đoạn hoặc bị lộ và mức bảo vệ cần thiết.

Asset owner không nhất thiết sở hữu thiết bị theo nghĩa pháp lý hoặc trực tiếp vận hành hệ thống. Cần phân biệt các vai trò:

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| **Asset owner** | Chịu trách nhiệm về giá trị, mục đích, phân loại, mức quan trọng và yêu cầu quản trị tài sản | Quản lý nghiệp vụ sở hữu dữ liệu khách hàng |
| **Data owner** | Chịu trách nhiệm về định nghĩa, chất lượng, phân loại, quyền sử dụng và yêu cầu quản lý dữ liệu | Chủ sở hữu dữ liệu giao dịch |
| **System/service owner** | Chịu trách nhiệm về dịch vụ hoặc hệ thống, yêu cầu chức năng, vận hành và mức dịch vụ | Chủ sở hữu ứng dụng CRM |
| **Technical owner** | Chịu trách nhiệm về kiến trúc, cấu hình và quyết định kỹ thuật trong phạm vi | Kiến trúc sư nền tảng hoặc quản lý ứng dụng |
| **Custodian** | Thực hiện các hoạt động bảo quản, lưu trữ, sao lưu, vận hành và bảo vệ theo yêu cầu của owner | Nhóm hạ tầng quản lý máy chủ và bản sao lưu |
| **Control owner** | Chịu trách nhiệm về thiết kế và hiệu quả của một kiểm soát cụ thể | Quản lý IAM sở hữu kiểm soát rà soát quyền |
| **Risk owner** | Chịu trách nhiệm theo dõi rủi ro và quyết định ứng phó/chấp nhận trong thẩm quyền | Lãnh đạo đơn vị chịu trách nhiệm về rủi ro dịch vụ |
| **User** | Sử dụng tài sản theo quyền và mục đích được cấp | Nhân viên chăm sóc khách hàng |

Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng trách nhiệm cần được phân biệt. Asset owner có thể xác định yêu cầu bảo vệ và mức độ quan trọng, trong khi custodian triển khai sao lưu hoặc cấu hình. Control owner chịu trách nhiệm về kiểm soát cụ thể, còn risk owner quyết định cách xử lý rủi ro còn lại. Không nên tự động coi người quản trị kỹ thuật là người có quyền chấp nhận mọi rủi ro của tài sản.

### Trách nhiệm của asset owner

Asset owner thường có trách nhiệm:

- Xác nhận tài sản tồn tại, mục đích sử dụng và đơn vị phụ thuộc.
- Bảo đảm bản ghi có thông tin cần thiết và được rà soát.
- Xác định hoặc phối hợp xác định phân loại và mức độ quan trọng.
- Đề xuất yêu cầu bảo mật, toàn vẹn, sẵn sàng và phục hồi.
- Xác định người được phép truy cập và mục đích sử dụng hợp lệ.
- Phối hợp đánh giá rủi ro, lựa chọn kiểm soát và xử lý ngoại lệ.
- Thông báo thay đổi, chuyển giao hoặc ngừng sử dụng tài sản.
- Cung cấp thông tin và bằng chứng khi có sự cố, kiểm toán hoặc review.

## 6. Phân loại và đánh giá mức độ quan trọng

Danh mục tài sản cần cho biết tài sản quan trọng đến đâu để tổ chức phân bổ mức bảo vệ tương xứng. Có thể xem xét ba thuộc tính cơ bản của an toàn thông tin:

- **Tính bảo mật (confidentiality):** hậu quả nếu tài sản hoặc thông tin bị tiết lộ cho người không được phép.
- **Tính toàn vẹn (integrity):** hậu quả nếu dữ liệu hoặc chức năng bị sửa đổi, phá hủy hoặc xử lý sai.
- **Tính sẵn sàng (availability):** hậu quả nếu tài sản không thể truy cập khi hoạt động cần đến.

Tổ chức có thể dùng thang định tính như thấp, trung bình, cao, rất cao hoặc thang điểm định lượng. Cần định nghĩa tiêu chí cho từng mức, chẳng hạn tác động đến khách hàng, doanh thu, an toàn con người, nghĩa vụ pháp lý, uy tín, thời gian gián đoạn và khả năng phục hồi. Không nên chỉ chọn mức theo cảm nhận mà không ghi căn cứ.

Ví dụ:

| Tài sản | Bảo mật | Toàn vẹn | Sẵn sàng | Lý do minh họa |
|---|---|---|---|---|
| Trang giới thiệu công khai | Thấp | Trung bình | Trung bình | Nội dung công khai nhưng thay đổi trái phép có thể gây hiểu nhầm; gián đoạn có ảnh hưởng hạn chế |
| Hồ sơ khách hàng | Cao | Cao | Cao | Tiết lộ hoặc sửa sai dữ liệu có thể ảnh hưởng quyền riêng tư và hoạt động phục vụ khách hàng |
| Hệ thống thanh toán | Cao | Rất cao | Rất cao | Giao dịch sai hoặc gián đoạn có tác động tài chính và vận hành đáng kể |
| Kho khóa mã hóa | Rất cao | Rất cao | Cao hoặc rất cao tùy dịch vụ | Lộ hoặc sửa khóa có thể ảnh hưởng nhiều hệ thống; mất khả năng truy cập khóa có thể làm gián đoạn dịch vụ |

Mức độ quan trọng tổng thể có thể được xác định theo thuộc tính có tác động cao nhất hoặc theo phương pháp đánh giá đã được tổ chức phê duyệt. Không có một công thức duy nhất phù hợp cho mọi tài sản. Cần ghi rõ cách tổng hợp và lý do để kết quả có thể được giải thích và rà soát.

### Phân loại dữ liệu

Đối với tài sản dữ liệu, cần xác định mức nhạy cảm theo chính sách phân loại của tổ chức và nghĩa vụ pháp lý/hợp đồng. Một mô hình minh họa gồm công khai, nội bộ, mật và rất nhạy cảm. Mỗi mức cần có quy tắc xử lý, lưu trữ, chia sẻ, truyền tải, sao lưu và xóa phù hợp.

Một ứng dụng có thể xử lý nhiều loại dữ liệu khác nhau; không nên gán một nhãn chung rồi bỏ qua các tập dữ liệu có mức nhạy cảm cao hơn. Cần ghi nhận dữ liệu chính, bản sao, log, tệp xuất và dữ liệu thử nghiệm có liên quan.

## 7. Quan hệ phụ thuộc và bản đồ tài sản

Giá trị và rủi ro của một tài sản phụ thuộc vào các thành phần khác. Asset inventory cần mô tả quan hệ để tổ chức hiểu tác động lan truyền và xác định phạm vi kiểm soát.

Các quan hệ thường gặp gồm:

- Ứng dụng sử dụng cơ sở dữ liệu hoặc dịch vụ xác thực.
- Dịch vụ nghiệp vụ phụ thuộc vào mạng, DNS, API gateway hoặc nhà cung cấp cloud.
- Tập dữ liệu được sao lưu sang kho lưu trữ hoặc chuyển đến nhà cung cấp phân tích.
- Tài khoản dịch vụ có quyền trên nhiều hệ thống.
- Một nhóm vận hành hoặc cá nhân nắm tri thức duy nhất để duy trì hệ thống cũ.
- Một nhà cung cấp hỗ trợ nhiều dịch vụ trọng yếu.

Ví dụ, cổng khách hàng có thể phụ thuộc vào nhà cung cấp định danh, nền tảng lưu trữ, dịch vụ email, API thanh toán, cơ sở dữ liệu và hệ thống giám sát. Nếu chỉ ghi nhận ứng dụng cổng khách hàng, tổ chức có thể đánh giá thấp rủi ro từ dịch vụ định danh hoặc nhà cung cấp gửi email.

```mermaid
flowchart TD
    U[Khách hàng] --> W[Cổng khách hàng]
    W --> I[Nhà cung cấp định danh]
    W --> D[(Cơ sở dữ liệu khách hàng)]
    W --> P[API thanh toán]
    W --> M[Dịch vụ email]
    D --> B[(Kho sao lưu)]
    W --> L[Nền tảng log và giám sát]
    O[Nhóm vận hành] --> W
    O --> D
```

Sơ đồ là ví dụ đơn giản về quan hệ phụ thuộc, không phải bản đồ kiến trúc đầy đủ. Trong hồ sơ thực tế, cần ghi hướng phụ thuộc, loại dữ liệu hoặc lệnh trao đổi, giao thức, vùng lưu trữ, chủ sở hữu, bên chịu trách nhiệm và cách ứng phó khi một phụ thuộc không khả dụng.

### Vì sao quan hệ phụ thuộc quan trọng?

Quan hệ giúp:

- Xác định tác động dây chuyền khi một tài sản gặp sự cố.
- Ưu tiên bảo vệ thành phần dùng chung hoặc có quyền cao.
- Nhận diện điểm tập trung rủi ro và nhà cung cấp trọng yếu.
- Xác định thứ tự khôi phục và yêu cầu liên tục dịch vụ.
- Đánh giá phạm vi ảnh hưởng khi dữ liệu bị lộ hoặc tài khoản bị xâm nhập.
- Tránh loại trừ nhầm một hệ thống có khả năng ảnh hưởng đến tài sản trong phạm vi.

## 8. Khám phá tài sản và thu thập dữ liệu

Không nên xây dựng danh mục chỉ bằng cách gửi bảng tính cho các đơn vị tự điền. Cách đó có thể bỏ sót tài sản ít được biết đến, tạo bản ghi trùng và nhanh chóng lỗi thời. Tổ chức nên kết hợp nhiều nguồn dữ liệu và xác nhận của chủ sở hữu.

Nguồn khám phá có thể gồm:

| Nguồn | Loại thông tin có thể thu thập | Giới hạn cần lưu ý |
|---|---|---|
| CMDB và IT asset management | Máy chủ, thiết bị, ứng dụng, cấu hình và quan hệ dịch vụ | Có thể thiếu cloud ephemeral, SaaS hoặc tài sản do nhóm tự quản lý |
| Cloud inventory và API quản trị | Subscription, account, resource, storage, network và service | Cần bao phủ mọi tenant, vùng và tài khoản; quyền đọc API có thể giới hạn |
| Endpoint management/EDR | Thiết bị đầu cuối, hostname, phiên bản và trạng thái bảo vệ | Không nhất thiết nhận diện dữ liệu hoặc giá trị nghiệp vụ |
| IAM và directory | Danh tính, tài khoản, nhóm quyền, tài khoản đặc quyền | Có thể bỏ sót tài khoản cục bộ, tài khoản dịch vụ hoặc danh tính bên ngoài |
| Network discovery và DNS | Thiết bị, địa chỉ, hostname, kết nối và dịch vụ đang lắng nghe | Không xác định đầy đủ owner, mục đích hoặc tài sản không kết nối mạng |
| Procurement và hợp đồng | Phần mềm, thiết bị, dịch vụ thuê ngoài và nhà cung cấp | Hợp đồng có thể không phản ánh cấu hình hoặc cách sử dụng hiện tại |
| Data catalog và hệ thống nghiệp vụ | Tập dữ liệu, mục đích xử lý, owner và luồng dữ liệu | Có thể thiếu bản sao, log, tệp xuất hoặc dữ liệu phát sinh ngoài quy trình |
| DevOps/CI/CD và source control | Repository, pipeline, artifact, image và thành phần phần mềm | Cần liên kết với dịch vụ production và môi trường thực tế |
| Xác nhận của đơn vị | Mục đích, mức quan trọng, owner và phụ thuộc | Có thể chủ quan hoặc chậm cập nhật; cần đối chiếu nguồn khác |

Kết quả khám phá tự động cần được chuẩn hóa và xác minh. Hai nguồn có thể ghi cùng một máy chủ bằng hostname khác nhau hoặc một cloud resource có nhiều định danh. Cần quy tắc đối chiếu và hợp nhất để tránh tạo nhiều bản ghi cho một tài sản.

### Shadow IT và tài sản chưa đăng ký

Shadow IT là ứng dụng, dịch vụ hoặc thiết bị được sử dụng ngoài quy trình quản lý chính thức. Tài sản này có thể xuất hiện do nhóm nghiệp vụ tự đăng ký SaaS, nhà phát triển tạo tài khoản cloud riêng hoặc nhân viên dùng công cụ chia sẻ tệp cá nhân.

Tổ chức có thể phát hiện qua dữ liệu mua sắm, chi phí thanh toán, DNS/proxy, khám phá cloud, hệ thống đăng nhập, khảo sát đơn vị và kiểm tra quyền truy cập. Khi phát hiện, cần đánh giá mục đích, dữ liệu, quyền truy cập, nhà cung cấp và tác động; sau đó đưa vào quản lý chính thức, thay thế hoặc ngừng sử dụng theo quyết định phù hợp.

## 9. Nguồn dữ liệu có thẩm quyền và chất lượng danh mục

Asset inventory chỉ đáng tin khi dữ liệu có nguồn, người chịu trách nhiệm và cơ chế cập nhật. Không nên giả định mọi trường trong một bản ghi đều do cùng một hệ thống quản lý.

Ví dụ về nguồn có thẩm quyền:

- Trạng thái phần cứng và cấu hình thiết bị: hệ thống quản lý thiết bị hoặc CMDB.
- Quyền và trạng thái tài khoản: IAM, directory hoặc hệ thống nguồn của ứng dụng.
- Mục đích nghiệp vụ và giá trị dịch vụ: asset owner hoặc service owner.
- Phân loại dữ liệu và mục đích xử lý: data owner, data catalog hoặc hồ sơ xử lý dữ liệu.
- Thông tin hợp đồng và nhà cung cấp: hệ thống procurement/vendor management.
- Quan hệ triển khai và phụ thuộc kỹ thuật: CMDB, cloud inventory, kiến trúc và pipeline.

Chất lượng dữ liệu có thể được đánh giá qua:

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Đầy đủ | Có bao phủ tài sản thuộc phạm vi và các trường bắt buộc không? |
| Chính xác | Thông tin có phản ánh trạng thái thực tế không? |
| Nhất quán | Cùng một tài sản có mã, loại, trạng thái và owner nhất quán giữa các nguồn không? |
| Kịp thời | Thay đổi có được cập nhật trong thời hạn phù hợp không? |
| Duy nhất | Có bản ghi trùng hoặc ID bị tái sử dụng không? |
| Có thể truy xuất | Có biết nguồn, thời điểm và người xác nhận dữ liệu không? |
| Có thể kiểm chứng | Có bằng chứng hoặc nguồn độc lập để xác minh trường quan trọng không? |

Một bản ghi thiếu owner không nên tự động gán cho nhóm công nghệ chỉ vì nhóm đó vận hành hệ thống. Cần xác định chủ sở hữu nghiệp vụ hoặc cấp quản lý có trách nhiệm. Trong thời gian chưa xác định được, trạng thái cần được đánh dấu rõ, có người tạm thời điều phối và thời hạn xử lý.

## 10. Vòng đời tài sản và cập nhật danh mục

Tài sản thay đổi liên tục. Danh mục cần phản ánh vòng đời từ đề xuất, mua sắm, tạo lập, triển khai, vận hành, thay đổi, chuyển giao đến ngừng sử dụng và hủy bỏ.

### Các giai đoạn vòng đời

1. **Đề xuất hoặc mua sắm:** xác định mục đích, owner, dữ liệu, yêu cầu bảo vệ và nhà cung cấp trước khi cam kết.
2. **Tạo lập hoặc tiếp nhận:** cấp Asset ID, ghi nhận cấu hình, vị trí, môi trường, chủ sở hữu và phụ thuộc.
3. **Phân loại và phê duyệt:** xác định mức quan trọng, phân loại dữ liệu, yêu cầu kiểm soát và phạm vi quản trị.
4. **Triển khai:** liên kết tài sản với baseline, quyền truy cập, giám sát, sao lưu và quy trình vận hành.
5. **Vận hành:** cập nhật trạng thái, owner, cấu hình, phụ thuộc, sự cố và kết quả rà soát.
6. **Thay đổi hoặc chuyển giao:** cập nhật quan hệ, người phụ trách, dữ liệu, vị trí và yêu cầu bảo vệ.
7. **Tạm ngừng:** hạn chế truy cập, bảo vệ dữ liệu và ghi rõ điều kiện tái kích hoạt hoặc ngừng hẳn.
8. **Ngừng sử dụng:** thu hồi quyền, xóa hoặc lưu trữ dữ liệu, hủy bí mật, thu hồi giấy phép và xử lý thiết bị.
9. **Lưu hồ sơ:** giữ thông tin cần thiết về lịch sử, quyết định và bằng chứng theo thời hạn lưu giữ.

```mermaid
flowchart LR
    A[Đề xuất / mua sắm] --> B[Tạo lập và định danh]
    B --> C[Phân loại và phê duyệt]
    C --> D[Triển khai và bảo vệ]
    D --> E[Vận hành và rà soát]
    E --> F[Thay đổi / chuyển giao]
    F --> E
    E --> G[Tạm ngừng]
    G --> H[Ngừng sử dụng và xử lý dữ liệu]
    H --> I[Lưu hồ sơ vòng đời]
```

### Sự kiện cần kích hoạt cập nhật

Danh mục cần được cập nhật khi:

- Tạo hoặc mua mới thiết bị, ứng dụng, dịch vụ cloud hoặc SaaS.
- Thay đổi owner, đơn vị sử dụng, mục đích hoặc mức độ quan trọng.
- Thêm loại dữ liệu, thay đổi phân loại hoặc thay đổi mục đích xử lý.
- Di chuyển hệ thống, dữ liệu hoặc vùng lưu trữ.
- Thêm API, tích hợp, tài khoản dịch vụ hoặc quyền truy cập mới.
- Thay đổi nhà cung cấp, hợp đồng, bên thầu phụ hoặc mô hình trách nhiệm.
- Thay đổi cấu hình, phiên bản hoặc kiến trúc có ảnh hưởng đến rủi ro.
- Tạm ngừng, ngừng sử dụng, xóa dữ liệu hoặc hủy thiết bị.
- Phát hiện tài sản chưa đăng ký hoặc sai lệch trong quá trình kiểm toán/sự cố.

Quy trình quản lý thay đổi, mua sắm, onboarding nhân viên và kết thúc hợp đồng nên có bước xem xét tác động đến asset inventory. Cập nhật danh mục không nên phụ thuộc hoàn toàn vào một chiến dịch kiểm kê định kỳ.

## 11. Quản lý tài sản cloud, SaaS và tài sản động

Môi trường cloud và container tạo ra tài sản có vòng đời ngắn. Máy ảo, container, workload, storage và địa chỉ mạng có thể được tạo hoặc xóa trong vài phút. Một bảng tính cập nhật thủ công khó phản ánh kịp thời trạng thái này.

Với tài sản cloud, cần xem xét:

- Tổ chức, tenant, account, subscription, project và region.
- Resource ID, loại dịch vụ, cấu hình, trạng thái và tag.
- Owner kỹ thuật, owner nghiệp vụ, môi trường và ứng dụng liên quan.
- Dữ liệu được lưu hoặc xử lý và mức phân loại.
- Quyền IAM, role, service identity và quyền liên tài khoản.
- Network exposure, endpoint, public access và quan hệ kết nối.
- Logging, backup, encryption và key management.
- Nhà cung cấp, shared responsibility và hợp đồng.

Tagging có thể hỗ trợ quản lý, ví dụ `owner`, `service`, `environment`, `data-classification`, `cost-center` và `criticality`. Quy tắc tag cần được chuẩn hóa, kiểm tra và tích hợp vào quy trình tạo tài nguyên. Tag tự khai không thay thế xác minh của owner hoặc dữ liệu từ hệ thống quản lý.

Đối với container và workload ngắn hạn, nên liên kết tài sản runtime với image, pipeline, repository, service và owner. Không nhất thiết giữ mỗi container như một hồ sơ thủ công độc lập nếu hệ thống có thể truy xuất lịch sử từ nền tảng orchestration; nhưng cần bảo đảm có thể xác định image, phiên bản, workload và tài sản nghiệp vụ bị ảnh hưởng.

Với SaaS, danh mục cần ghi nhận ứng dụng, đơn vị sử dụng, dữ liệu chia sẻ, phương thức đăng nhập, quyền quản trị, tích hợp, nhà cung cấp, vị trí xử lý và cách xuất/xóa dữ liệu khi kết thúc dịch vụ. SaaS được mua bằng thẻ cá nhân hoặc đăng ký ngoài quy trình có thể tạo rủi ro dữ liệu và hợp đồng mà IT chưa biết.

## 12. Tài sản dữ liệu và vòng đời thông tin

Tài sản dữ liệu cần được quản lý xuyên suốt vòng đời, không chỉ tại cơ sở dữ liệu chính. Dữ liệu có thể xuất hiện trong bản sao lưu, log, tệp tải xuống, email, báo cáo, môi trường thử nghiệm và hệ thống của nhà cung cấp.

Với mỗi tập dữ liệu quan trọng, nên ghi:

- Tên và định danh tập dữ liệu.
- Data owner và đơn vị sử dụng.
- Nguồn tạo hoặc thu thập, mục đích xử lý và căn cứ sử dụng.
- Loại dữ liệu và mức phân loại.
- Hệ thống xử lý, vị trí lưu trữ và vùng địa lý.
- Các bên nhận, nhà cung cấp và luồng chia sẻ.
- Quyền truy cập và vai trò được phép sử dụng.
- Thời hạn lưu giữ, bản sao và yêu cầu xóa.
- Yêu cầu mã hóa, sao lưu, phục hồi và giám sát.
- Nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu của khách hàng.

Khi dữ liệu được sao chép hoặc chuyển đổi, cần xác định bản sao có kế thừa phân loại và yêu cầu bảo vệ không. Việc che hoặc giả danh dữ liệu có thể giảm rủi ro, nhưng không nên mặc định mọi bản dữ liệu đã biến đổi đều không còn khả năng nhận diện. Cần đánh giá kỹ thuật và bối cảnh sử dụng.

Khi ngừng sử dụng hệ thống, tổ chức cần xác định dữ liệu nào phải lưu vì nghĩa vụ, dữ liệu nào được xóa, ai thực hiện, bản sao lưu được xử lý ra sao và nhà cung cấp xác nhận việc xóa như thế nào. Một hệ thống bị tắt nhưng dữ liệu còn tồn tại ở kho sao lưu hoặc dịch vụ bên ngoài vẫn là vấn đề quản trị cần được ghi nhận.

## 13. Quản lý tài sản và rủi ro nhà cung cấp

Nhà cung cấp có thể sở hữu hoặc vận hành tài sản hỗ trợ dịch vụ của tổ chức. Danh mục cần ghi nhận mối quan hệ này để đánh giá rủi ro bên thứ ba và trách nhiệm chia sẻ.

Thông tin hữu ích gồm:

- Tên pháp nhân, dịch vụ và đầu mối liên hệ.
- Chủ sở hữu hợp đồng và chủ sở hữu nghiệp vụ của dịch vụ.
- Hệ thống hoặc dữ liệu mà nhà cung cấp xử lý hoặc có thể truy cập.
- Quyền truy cập từ xa, tài khoản, API và cơ chế xác thực.
- Vị trí lưu trữ/xử lý, bên thầu phụ và luồng dữ liệu.
- Mức độ quan trọng, khả năng thay thế và tác động khi dịch vụ gián đoạn.
- Điều khoản bảo mật, thông báo sự cố, kiểm toán, phục hồi và kết thúc hợp đồng.
- Bằng chứng đánh giá, chứng chỉ, báo cáo và ngoại lệ.

Không nên coi việc thuê ngoài là chuyển toàn bộ rủi ro cho nhà cung cấp. Tổ chức vẫn cần hiểu dữ liệu được chia sẻ, cấu hình thuộc trách nhiệm của mình, quyền truy cập, nghĩa vụ hợp đồng và phương án khi dịch vụ không khả dụng. Danh mục tài sản giúp liên kết nhà cung cấp với ứng dụng, dữ liệu và dịch vụ phụ thuộc.

## 14. Quy trình xây dựng và duy trì asset inventory

Một quy trình thực tế có thể gồm các bước:

1. **Xác định mục tiêu và phạm vi:** chương trình toàn tổ chức, một dịch vụ, một nhóm hệ thống hoặc một lần đánh giá rủi ro.
2. **Xác định taxonomy:** thống nhất loại tài sản, trường dữ liệu, trạng thái và quy tắc định danh.
3. **Chọn nguồn dữ liệu:** xác định hệ thống khám phá, CMDB, cloud inventory, IAM, data catalog, procurement và owner xác nhận.
4. **Khám phá và thu thập:** lấy dữ liệu tự động, khảo sát có cấu trúc và rà soát tài liệu/hợp đồng.
5. **Chuẩn hóa và hợp nhất:** xử lý trùng lặp, chuẩn hóa tên, ID, loại và trạng thái.
6. **Xác định owner:** gán asset owner, technical owner/custodian và đơn vị sử dụng.
7. **Phân loại và đánh giá:** xác định dữ liệu, mức quan trọng, phụ thuộc và yêu cầu bảo vệ.
8. **Xác minh:** đối chiếu với nguồn độc lập và xác nhận của chủ sở hữu.
9. **Liên kết với quản trị rủi ro:** kết nối tài sản với risk register, control inventory, baseline, nhà cung cấp và quy trình sự cố.
10. **Duy trì:** tích hợp với mua sắm, provisioning, quản lý thay đổi, IAM, cloud governance và decommissioning.
11. **Rà soát chất lượng:** theo dõi bản ghi thiếu, stale, trùng, không có owner hoặc không được xác minh.

Danh mục nên có một chủ sở hữu quy trình hoặc data steward chịu trách nhiệm về taxonomy và chất lượng dữ liệu. Các asset owner chịu trách nhiệm xác nhận thông tin thuộc tài sản của mình; nhóm nền tảng và công cụ cung cấp dữ liệu kỹ thuật; bộ phận an toàn thông tin và quản trị rủi ro sử dụng dữ liệu để đánh giá và giám sát.

## 15. Ví dụ bản ghi asset inventory

Giả sử tổ chức vận hành dịch vụ cổng khách hàng trên cloud. Một bản ghi tài sản ứng dụng có thể được mô tả như sau:

| Trường | Giá trị minh họa |
|---|---|
| Asset ID | APP-CRM-001 |
| Tên | Cổng quản lý khách hàng |
| Loại | Ứng dụng/dịch vụ nghiệp vụ |
| Mục đích | Đăng ký, cập nhật hồ sơ và gửi yêu cầu hỗ trợ |
| Asset owner | Quản lý đơn vị dịch vụ khách hàng |
| Technical owner | Nhóm nền tảng ứng dụng |
| Custodian | Nhóm cloud operations |
| Dữ liệu | Thông tin định danh, liên hệ, yêu cầu hỗ trợ và tệp đính kèm |
| Phân loại | Mật; một số trường có thể thuộc mức nhạy cảm cao hơn theo chính sách |
| Criticality | Cao, dựa trên tác động đến khách hàng và hoạt động hỗ trợ |
| Môi trường | Production trên cloud; có staging và development liên quan |
| Phụ thuộc | IdP, database, object storage, email service, API gateway, logging |
| Nhà cung cấp | Cloud provider và nhà cung cấp dịch vụ email |
| Kiểm soát chính | IAM/MFA, encryption, logging, backup, vulnerability management |
| Trạng thái | Đang vận hành |
| Nguồn | CMDB, cloud inventory, data catalog và xác nhận service owner |
| Ngày xác minh | Ngày gần nhất owner xác nhận hồ sơ |

Ví dụ này chỉ minh họa cấu trúc. Trong hệ thống thật, các trường như phân loại, mức độ quan trọng, thời hạn lưu giữ và yêu cầu kiểm soát phải dựa trên chính sách, đánh giá tác động và nghĩa vụ áp dụng của tổ chức.

### Liên kết tài sản với rủi ro

Với tài sản APP-CRM-001, tổ chức có thể ghi nhận các kịch bản như:

- Tài khoản quản trị bị chiếm quyền dẫn đến truy cập trái phép dữ liệu khách hàng.
- Nhà cung cấp email bị gián đoạn làm chậm thông báo hỗ trợ.
- Cấu hình object storage sai khiến tệp đính kèm bị truy cập công khai.
- Bản sao dữ liệu trong staging không được bảo vệ như production.
- Khóa truy cập bị lộ qua pipeline hoặc kho mã nguồn.

Mỗi kịch bản cần liên kết đến tài sản liên quan, risk owner, kiểm soát hiện tại, bằng chứng, mức rủi ro và phương án xử lý. Một tài sản có thể có nhiều rủi ro; một rủi ro cũng có thể ảnh hưởng đến nhiều tài sản. Quan hệ nhiều-nhiều này nên được thể hiện bằng mã tham chiếu thay vì chép cùng một hồ sơ rủi ro vào nhiều bản ghi.

## 16. Vai trò và ma trận trách nhiệm khi quản lý danh mục

Quản lý danh mục cần sự phối hợp giữa đơn vị nghiệp vụ và kỹ thuật. Một ma trận RACI tham khảo:

| Hoạt động | Asset owner | Technical owner/custodian | Security/risk function | Data steward/CMDB owner | Procurement/vendor owner |
|---|---|---|---|---|---|
| Xác định mục đích và giá trị | A/R | C | C | I | I |
| Khám phá cấu hình kỹ thuật | C | A/R | C | R | I |
| Phân loại dữ liệu và mức quan trọng | A/R hoặc phối hợp data owner | C | C | R/C | I |
| Gán ID và chuẩn hóa bản ghi | C | R | C | A/R | C |
| Xác nhận quan hệ phụ thuộc | A | R | C | R | C |
| Cập nhật khi thay đổi | A/R cho thông tin nghiệp vụ | R cho thông tin kỹ thuật | C | A/R cho chất lượng dữ liệu | R cho thông tin hợp đồng |
| Rà soát chất lượng danh mục | R cho tài sản thuộc đơn vị | R cho dữ liệu kỹ thuật | C/monitor | A/R | C |
| Ngừng sử dụng và xử lý dữ liệu | A | R | C | R | C |

RACI cần được điều chỉnh theo cơ cấu thực tế. Với dữ liệu cá nhân hoặc dữ liệu có nghĩa vụ đặc biệt, có thể cần vai trò data owner, privacy officer hoặc pháp chế tham gia. Một ma trận chỉ có giá trị khi đi kèm thời hạn cập nhật, nguồn dữ liệu và cơ chế chuyển cấp khi thiếu owner.

## 17. Bằng chứng và kiểm soát chất lượng asset inventory

Danh mục cần để lại dấu vết về nguồn dữ liệu, việc xác nhận và thay đổi. Bằng chứng có thể gồm:

- Quy tắc taxonomy, định danh và trường dữ liệu bắt buộc.
- Kết quả khám phá từ CMDB, cloud, endpoint, IAM và công cụ mạng.
- Hồ sơ xác nhận của asset owner hoặc data owner.
- Hồ sơ mua sắm, hợp đồng, nghiệm thu và chuyển giao.
- Phiếu thay đổi, triển khai, di chuyển và ngừng sử dụng.
- Lịch sử cập nhật bản ghi, người sửa và thời điểm.
- Báo cáo bản ghi thiếu, trùng, stale hoặc không có owner.
- Kết quả đối chiếu giữa các nguồn và biên bản xử lý sai lệch.

Một số chỉ số chất lượng có thể dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản có owner hợp lệ | Đo mức độ rõ ràng về trách nhiệm |
| Tỷ lệ bản ghi đủ trường bắt buộc | Đo tính đầy đủ của dữ liệu |
| Tỷ lệ tài sản được xác minh đúng chu kỳ | Đo mức độ cập nhật và xác nhận |
| Số bản ghi trùng hoặc ID xung đột | Đo chất lượng định danh và hợp nhất |
| Số tài sản phát hiện ngoài danh mục | Đo khả năng bao phủ của quy trình khám phá |
| Tỷ lệ thay đổi được phản ánh trong SLA | Đo mức liên kết với quản lý thay đổi |
| Tỷ lệ tài sản ngừng sử dụng còn quyền hoặc dữ liệu tồn đọng | Đo hiệu quả quy trình decommissioning |

Mỗi chỉ số cần có định nghĩa, nguồn, phạm vi, tần suất, owner và ngưỡng hành động. Tỷ lệ bản ghi đầy đủ cao không tự chứng minh danh mục bao phủ hết tài sản; cần đối chiếu với nguồn khám phá độc lập và kiểm tra các nhóm tài sản dễ bị bỏ sót.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm kê phần cứng | Bỏ sót dữ liệu, ứng dụng, danh tính, SaaS và nhà cung cấp | Dùng taxonomy bao phủ cả tài sản chính và hỗ trợ |
| Coi CMDB là toàn bộ asset inventory | Thiếu giá trị nghiệp vụ, phân loại dữ liệu và trách nhiệm | Liên kết CMDB với data inventory, IAM, vendor và owner xác nhận |
| Không có asset owner | Không ai chịu trách nhiệm về mục đích và yêu cầu bảo vệ | Gán owner theo trách nhiệm nghiệp vụ và theo dõi bản ghi chưa có owner |
| Dùng tên thay cho định danh ổn định | Khó đối chiếu khi tài sản đổi tên hoặc di chuyển | Cấp ID duy nhất và lưu external ID từ nguồn |
| Chỉ cập nhật bằng khảo sát định kỳ | Danh mục lỗi thời giữa hai kỳ | Tích hợp cập nhật vào mua sắm, thay đổi, IAM và provisioning |
| Không ghi quan hệ phụ thuộc | Đánh giá thấp tác động dây chuyền | Lập bản đồ ứng dụng, dữ liệu, danh tính và nhà cung cấp |
| Không kiểm tra tài sản cloud/SaaS | Bỏ sót tài nguyên động và shadow IT | Khám phá tự động, chuẩn hóa tag và đối chiếu mua sắm/đăng nhập |
| Gộp mọi dữ liệu vào một mức phân loại | Áp dụng bảo vệ không phù hợp với tập dữ liệu nhạy cảm | Phân loại theo tập dữ liệu và mục đích xử lý |
| Đánh dấu tài sản không rõ trạng thái là đã ngừng | Tài khoản hoặc dữ liệu vẫn tồn tại mà không được quản lý | Xác minh thu hồi quyền, xóa dữ liệu và bằng chứng decommissioning |
| Chỉ đo số bản ghi | Không biết dữ liệu có chính xác và bao phủ đủ không | Đo chất lượng, đối chiếu nguồn và kiểm tra tài sản ngoài danh mục |

## 19. Quy trình rà soát asset inventory

Rà soát danh mục nên kết hợp xác nhận của owner và kiểm tra từ nguồn kỹ thuật. Một quy trình có thể gồm:

1. Chốt phạm vi và kỳ rà soát; xác định nhóm tài sản và owner cần xác nhận.
2. Trích xuất danh mục hiện tại cùng thời điểm và nguồn dữ liệu.
3. Đối chiếu với nguồn khám phá độc lập như cloud inventory, endpoint, IAM, DNS, CMDB và procurement.
4. Xác định bản ghi mới, thiếu, trùng, không có owner hoặc có thông tin lỗi thời.
5. Gửi danh sách cho asset owner xác nhận mục đích, mức quan trọng, phân loại và phụ thuộc.
6. Xác minh thay đổi kỹ thuật với technical owner/custodian.
7. Ghi nhận sai lệch, nguyên nhân, người phụ trách và thời hạn cập nhật.
8. Cập nhật bản ghi và lưu dấu vết thay đổi.
9. Đánh giá tác động đến risk register, baseline, quyền truy cập, kế hoạch ứng phó và nhà cung cấp.
10. Báo cáo các khoảng trống còn tồn tại và chuyển cấp nếu tài sản trọng yếu chưa có owner hoặc chưa được quản lý.

```mermaid
flowchart TD
    A[Chốt phạm vi và kỳ rà soát] --> B[Trích xuất asset inventory]
    B --> C[Đối chiếu nguồn khám phá độc lập]
    C --> D[Phát hiện thiếu, trùng và dữ liệu lỗi thời]
    D --> E[Owner xác nhận mục đích, phân loại và phụ thuộc]
    E --> F[Technical owner xác minh cấu hình]
    F --> G[Cập nhật bản ghi và lưu bằng chứng]
    G --> H[Đánh giá tác động đến rủi ro và kiểm soát]
    H --> I[Báo cáo khoảng trống và chuyển cấp]
```

## Tự kiểm tra

Khi xây dựng hoặc rà soát asset inventory, hãy tự hỏi:

- Phạm vi và mục đích kiểm kê đã được xác định chưa?
- Taxonomy có bao gồm dữ liệu, ứng dụng, hạ tầng, danh tính, nhà cung cấp và tài sản hỗ trợ không?
- Mỗi tài sản có ID ổn định và owner phù hợp không?
- Mục đích, phân loại, mức quan trọng và vị trí có được ghi nhận không?
- Các quan hệ phụ thuộc và luồng dữ liệu quan trọng có được mô tả không?
- Nguồn dữ liệu có thẩm quyền và thời điểm cập nhật có rõ không?
- Có phát hiện tài sản cloud, SaaS, shadow IT và tài sản động không?
- Thay đổi và ngừng sử dụng có cập nhật danh mục, thu hồi quyền và xử lý dữ liệu không?
- Bản ghi thiếu, trùng hoặc stale có owner và thời hạn xử lý không?
- Danh mục có liên kết với risk register, control inventory và quy trình sự cố không?

Nếu chưa thể trả lời, cần ghi nhận khoảng trống, người phụ trách xác minh và thời hạn. Không nên coi tài sản chưa được phát hiện là tài sản không tồn tại. Một danh mục đáng tin cần kết hợp dữ liệu tự động, xác nhận của owner và kiểm tra chất lượng định kỳ.

## Kết luận

Asset inventory cung cấp nền tảng thông tin để tổ chức biết mình cần bảo vệ những tài sản nào, ai chịu trách nhiệm, tài sản quan trọng ra sao và chúng phụ thuộc vào đâu. Danh mục cần bao phủ cả dữ liệu, dịch vụ, ứng dụng, hạ tầng, danh tính, bí mật, con người và nhà cung cấp; có định danh ổn định, owner rõ ràng, phân loại phù hợp và quan hệ liên kết có thể truy xuất.

Để danh mục phản ánh thực tế, tổ chức cần kết hợp khám phá tự động với xác nhận của chủ sở hữu, xác định nguồn dữ liệu có thẩm quyền, tích hợp cập nhật vào vòng đời và quản lý thay đổi, đồng thời theo dõi bản ghi thiếu hoặc lỗi thời. Khi asset inventory được liên kết với đánh giá rủi ro, kiểm soát và hồ sơ bằng chứng, tổ chức có cơ sở tốt hơn để ưu tiên nguồn lực, ứng phó sự cố và chứng minh trách nhiệm quản trị.
