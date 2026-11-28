# Public storage inventory: kiểm kê kho lưu trữ có thể truy cập công khai

Ứng dụng hiện đại thường lưu tệp tải lên, ảnh, tài liệu, bản sao lưu, log, dữ liệu phân tích và artifact triển khai trong các dịch vụ lưu trữ cloud. Một phần dữ liệu cần được phân phối công khai, chẳng hạn ảnh sản phẩm hoặc tệp JavaScript của website. Tuy nhiên, một cấu hình sai có thể khiến tài liệu nội bộ, bản sao lưu, dữ liệu khách hàng hoặc tệp cấu hình bị truy cập ngoài dự kiến.

**Public storage inventory** là danh mục có thể xác minh về các tài sản lưu trữ có khả năng được truy cập từ Internet, đường truy cập công khai dẫn đến chúng và những chính sách quyết định ai có thể đọc, liệt kê, tải lên, sửa hoặc xóa dữ liệu. Trong quản lý attack surface, danh mục này giúp tổ chức biết dữ liệu đang được công bố ở đâu, vì sao cần công bố, ai chịu trách nhiệm và khi nào quyền truy cập cần được rà soát.

Kiểm kê cần bao gồm cả tài sản được chủ động thiết kế để công khai lẫn tài sản có khả năng bị công khai do cấu hình, chính sách, ACL, endpoint, CDN hoặc liên kết chia sẻ. Một URL có thể truy cập được từ Internet chưa đủ để kết luận rằng dữ liệu bên trong cho phép truy cập ẩn danh; cần xác minh đường truy cập và quyền thực tế.

## 1. Public storage và các dạng phơi lộ

Kho lưu trữ công khai có thể là dịch vụ object storage, static website hosting, file share, kho artifact, hệ thống phân phối nội dung hoặc một dịch vụ lưu trữ được đưa ra Internet qua gateway. Các dạng phổ biến gồm:

- **Object storage:** bucket, container hoặc namespace chứa object như ảnh, tài liệu, bản sao lưu và log. Ví dụ về dịch vụ là Amazon S3, Azure Blob Storage và Google Cloud Storage.
- **Static website hosting:** vùng lưu trữ phân phối trực tiếp HTML, CSS, JavaScript, hình ảnh hoặc nội dung tải xuống cho khách truy cập.
- **File storage:** file share hoặc hệ thống NFS/SMB được kết nối qua Internet, VPN, gateway hay mạng đối tác. Cần ghi nhận cả khả năng truy cập mạng và quyền trên từng thư mục/tệp.
- **Backup, snapshot và archive:** bản sao dữ liệu, image máy ảo, snapshot ổ đĩa, bản xuất cơ sở dữ liệu hoặc kho lưu trữ dài hạn. Các tài sản này có thể chứa dữ liệu nhạy cảm dù không được thiết kế để phục vụ người dùng.
- **Storage origin phía sau CDN hoặc ứng dụng:** kho lưu trữ không có tên miền công khai riêng nhưng nội dung có thể được phân phối qua CDN, reverse proxy, API hoặc URL tùy chỉnh.
- **Artifact và package storage:** registry hoặc kho phân phối gói, image, bản build và tài liệu kỹ thuật. Một số artifact cần công khai; những artifact khác chỉ dành cho nhóm phát triển hoặc hệ thống triển khai.

Không phải mọi kho lưu trữ có địa chỉ Internet đều công khai dữ liệu. Cần phân biệt các khái niệm sau:

| Trạng thái | Ý nghĩa | Câu hỏi xác minh |
|---|---|---|
| **Public endpoint** | Dịch vụ có endpoint hoặc đường định tuyến có thể được tiếp cận qua Internet | Endpoint có phản hồi từ Internet và được giới hạn ở nguồn nào? |
| **Public read** | Người không cần danh tính được phép đọc object hoặc tệp | Có thể tải nội dung mà không cần xác thực không? |
| **Public list** | Người không cần danh tính có thể liệt kê tên object, thư mục hoặc nội dung | Có thể xem danh sách hoặc metadata của tài nguyên không? |
| **Public write/upload** | Người không cần danh tính có thể tạo hoặc ghi dữ liệu | Có thể tải tệp lên hoặc ghi đè nội dung không? |
| **Public delete** | Người không cần danh tính có thể xóa dữ liệu | Có thể xóa object hoặc nội dung không? |
| **Authenticated external access** | Người dùng bên ngoài Internet có thể truy cập sau khi xác thực hoặc được cấp quyền | Danh tính nào được chấp nhận, quyền có giới hạn và còn hiệu lực không? |

Các quyền đọc, liệt kê, ghi và xóa có tác động khác nhau. Một bucket cho phép tải ảnh công khai nhưng không cho liệt kê có thể là thiết kế hợp lệ. Một kho cho phép ghi công khai có thể bị lạm dụng để lưu nội dung trái phép, thay thế tệp được phân phối hoặc tiêu tốn chi phí. Vì vậy, trạng thái “public” cần được mô tả theo quyền cụ thể, phạm vi tài nguyên và điều kiện truy cập.

## 2. Phạm vi kiểm kê: tìm đúng các loại tài sản

Một danh mục chỉ gồm bucket đang được nhóm cloud quản lý có thể bỏ sót đường phơi lộ ở CDN, file share, snapshot hoặc kho do nhóm sản phẩm tự tạo. Hãy xác định phạm vi theo cả loại tài sản và đường truy cập.

### 2.1. Tài sản lưu trữ cần tìm

Tùy kiến trúc, danh mục có thể bao gồm:

- Bucket, container, object namespace và static website endpoint.
- File share, volume, NFS/SMB gateway và dịch vụ truyền tệp.
- Snapshot, backup, bản xuất dữ liệu, archive và bản sao giữa các tài khoản hoặc vùng cloud.
- Kho log, telemetry, dữ liệu phân tích và data lake.
- Kho artifact, package, container image và tệp build.
- Kho do nhóm ứng dụng, nhóm dữ liệu, nhà cung cấp hoặc tài khoản cloud khác sở hữu nhưng có liên quan đến dịch vụ.

Ghi nhận tài sản ở cấp phù hợp để quản lý. Với object storage, một bucket có thể chứa nhiều nhóm dữ liệu có phân loại và yêu cầu truy cập khác nhau. Khi cần, hãy bổ sung danh mục prefix, thư mục hoặc tập dữ liệu quan trọng để không gộp quyền và độ nhạy cảm của mọi object thành một nhãn chung.

### 2.2. Đường truy cập cần kiểm tra

Không chỉ kiểm tra endpoint mặc định của dịch vụ lưu trữ. Một tài sản có thể được truy cập qua:

- Endpoint công khai của nhà cung cấp cloud.
- Tên miền tùy chỉnh, static website endpoint hoặc URL được nhúng trong website.
- CDN, reverse proxy, API gateway hoặc ứng dụng trung gian.
- URL ký số có thời hạn (pre-signed URL hoặc signed URL) được phát hành cho người dùng.
- Cơ chế chia sẻ tệp hoặc liên kết có token.
- Kết nối qua VPN, peering, private endpoint hoặc gateway của đối tác.

URL ký số có thể cho phép người nhận truy cập trong một khoảng thời gian mà không cần đăng nhập lại bằng tài khoản của tổ chức. Đây là quyền truy cập có điều kiện, không đồng nghĩa với quyền đọc ẩn danh vĩnh viễn. Tuy vậy, URL bị lộ có thể bị sử dụng cho đến khi hết hạn hoặc bị thu hồi nếu dịch vụ hỗ trợ thu hồi. Vì vậy, cần ghi nhận thời hạn, phạm vi quyền, cách phát hành và nơi liên kết được lưu hoặc chia sẻ.

CDN cũng tạo ra một lớp truy cập cần kiểm tra riêng. Origin có thể bị giới hạn truy cập trong khi CDN phân phối nội dung công khai theo thiết kế; ngược lại, origin có thể vẫn truy cập trực tiếp nếu chính sách mạng hoặc xác thực chưa giới hạn đúng. Bản đồ phải thể hiện cả CDN lẫn origin và mối liên hệ giữa chúng.

## 3. Nguồn dữ liệu để phát hiện kho lưu trữ

Không nên dựa vào một nguồn duy nhất. Kết hợp nguồn quản lý cấu hình, dữ liệu cloud, hệ thống phát triển và bằng chứng truy cập để giảm tài sản bị bỏ sót.

| Nguồn | Thông tin có thể thu thập | Giới hạn cần lưu ý |
|---|---|---|
| Cloud asset inventory hoặc API quản lý tài nguyên | Tài khoản, project, bucket, container, region, trạng thái và cấu hình | Có thể thiếu tài khoản không thuộc phạm vi quyền đọc |
| CSPM và công cụ kiểm tra cấu hình cloud | Chính sách public access, ACL, encryption, logging và phát hiện sai cấu hình | Kết quả phụ thuộc phạm vi tích hợp và quy tắc của công cụ |
| Infrastructure as Code (IaC) | Cấu hình dự kiến, module tạo storage, policy và CDN origin | Cấu hình khai báo có thể khác trạng thái đã triển khai |
| Cloud audit log và configuration history | Ai thay đổi policy, ACL, endpoint hoặc quyền truy cập và vào thời điểm nào | Thời gian lưu log và độ bao phủ có thể khác nhau |
| DNS, CDN, load balancer và API gateway | Tên miền, origin, route và đường phân phối nội dung | Một tên miền có thể trỏ đến nhiều dịch vụ hoặc thay đổi theo thời gian |
| Repository và pipeline | Tham chiếu bucket, URL tải tệp, bước upload và cấu hình triển khai | Không nên coi chuỗi URL trong mã là bằng chứng tài sản còn hoạt động |
| CMDB, danh mục ứng dụng và chủ sở hữu | Bối cảnh nghiệp vụ, nhóm chịu trách nhiệm và mức độ quan trọng | Có thể cũ hoặc không ghi nhận tài sản được tạo tự động |
| Log truy cập và flow log | Nguồn truy cập, thời điểm, hành động và khối lượng sử dụng | Không có log không chứng minh rằng tài sản không thể bị truy cập |

Khi phát hiện một tài sản, hãy ghi lại nguồn phát hiện và thời điểm thu thập. Nếu hai nguồn không thống nhất, giữ trạng thái chưa xác minh và giao chủ sở hữu đối chiếu thay vì tự chọn một kết quả làm sự thật.

## 4. Quy trình lập public storage inventory

### Bước 1: Xác định phạm vi và trách nhiệm

Ghi rõ tổ chức, tài khoản cloud, project, subscription, môi trường, region, ứng dụng và nhà cung cấp thuộc phạm vi. Xác định nhóm có quyền quản lý cấu hình và nhóm sở hữu dữ liệu. Nêu rõ tài khoản hoặc vùng chưa thể quan sát để người đọc hiểu giới hạn của danh mục.

Phạm vi có thể bao gồm tài sản do bên thứ ba vận hành nếu nội dung hoặc đường phân phối của chúng phục vụ ứng dụng. Với tài sản của nhà cung cấp, cần ghi rõ người liên hệ, thỏa thuận chia sẻ dữ liệu và bằng chứng mà tổ chức có thể nhận được.

### Bước 2: Thu thập tài sản từ các nguồn được phê duyệt

Lấy danh sách storage từ cloud asset inventory, API quản lý, CSPM, IaC và CMDB. Đối chiếu với cấu hình CDN, DNS, gateway, repository và pipeline để phát hiện các kho không xuất hiện trong danh mục chính. Phân biệt tài sản đang hoạt động, đã ngừng sử dụng, bản sao và tài sản tạm thời.

Việc rà soát endpoint hoặc kiểm tra truy cập chủ động phải giới hạn ở tài sản tổ chức sở hữu hoặc có ủy quyền rõ ràng. Không mở rộng việc quét sang dải địa chỉ hay kho lưu trữ của tổ chức khác chỉ vì chúng có thể được tìm thấy từ Internet.

### Bước 3: Xác định đường truy cập và quyền hiệu lực

Với từng tài sản, kiểm tra endpoint, tên miền, CDN, origin, gateway, URL chia sẻ và cơ chế xác thực. Đọc cấu hình policy, ACL, public access block, network policy và quyền ở cấp object hoặc file khi dịch vụ hỗ trợ.

Ghi riêng các khả năng sau:

- Người dùng ẩn danh có thể đọc object hay không.
- Người dùng ẩn danh có thể liệt kê object, thư mục hoặc metadata hay không.
- Người dùng ẩn danh có thể tải lên, ghi đè hoặc xóa hay không.
- Người dùng đã xác thực từ bên ngoài có thể làm gì và theo vai trò nào.
- URL ký số hoặc liên kết chia sẻ có quyền gì, áp dụng cho tài nguyên nào và hết hạn khi nào.
- Truy cập bị giới hạn theo IP, mạng, danh tính, điều kiện thiết bị hay lớp phân phối nào.

Quyền hiệu lực có thể được hình thành từ nhiều lớp chính sách. Một ACL có vẻ riêng tư không đủ để kết luận tài sản không công khai nếu bucket policy, identity policy, CDN hoặc ứng dụng trung gian vẫn cấp quyền. Cần đánh giá kết quả kết hợp theo mô hình quyền của dịch vụ đang sử dụng.

### Bước 4: Xác minh bằng bằng chứng phù hợp

Đối chiếu cấu hình với hành vi quan sát được trong phạm vi cho phép. Có thể dùng công cụ quản lý cloud, trình kiểm tra chính sách, log truy cập hoặc một yêu cầu kiểm tra không gây thay đổi đến endpoint do tổ chức sở hữu. Ghi nhận danh tính hoặc điều kiện của phép thử, thời điểm, đường truy cập và kết quả.

Không tải xuống hàng loạt nội dung chỉ để chứng minh rằng kho có thể truy cập. Nếu cần xác minh quyền đọc, ưu tiên object thử nghiệm không chứa dữ liệu nhạy cảm hoặc phương pháp kiểm tra quyền do nhà cung cấp hỗ trợ. Không thử tải lên, ghi đè hay xóa trên tài sản production nếu chưa có phê duyệt và kế hoạch kiểm soát tác động.

### Bước 5: Phân loại dữ liệu và mức độ cần công khai

Xác định loại nội dung có trong kho: dữ liệu công khai, dữ liệu nội bộ, dữ liệu cá nhân, dữ liệu tài chính, thông tin xác thực, cấu hình, log, bản sao lưu hoặc dữ liệu thuộc hợp đồng với đối tác. Đối chiếu với chính sách phân loại dữ liệu và mục đích công bố.

Một kho được thiết kế để công khai vẫn cần kiểm tra nội dung. Tệp ảnh sản phẩm có thể phù hợp để phân phối công khai, nhưng cùng bucket có thể vô tình chứa tệp xuất dữ liệu, log hoặc bản sao cấu hình. Khi các nhóm nội dung có yêu cầu khác nhau, nên tách vùng lưu trữ hoặc áp dụng quyền riêng cho từng phạm vi phù hợp.

### Bước 6: Gắn chủ sở hữu và quyết định xử lý

Mỗi phát hiện cần có chủ sở hữu kỹ thuật, chủ sở hữu dữ liệu hoặc người có quyền chấp thuận công bố, lý do nghiệp vụ, quyết định cần giữ công khai hay phải giới hạn, hạn xử lý và trạng thái khắc phục. Không nên đóng phát hiện chỉ vì một nhóm cho biết “bucket này dùng cho website”; cần xác nhận đúng nội dung, quyền và đường phân phối.

### Bước 7: Cập nhật khi tài sản hoặc chính sách thay đổi

Tự động thu thập lại khi tạo hoặc xóa storage, thay đổi ACL/policy, bật static website hosting, thêm CDN origin, phát hành URL chia sẻ hoặc chuyển dữ liệu sang tài khoản khác. Rà soát định kỳ các kho không có chủ sở hữu, không có mục đích rõ ràng, chưa được xác minh hoặc không còn lượt sử dụng hợp lệ.

## 5. Trường dữ liệu tối thiểu cho mỗi bản ghi

Một inventory hữu ích cần cho phép người khác xác định tài sản, hiểu đường truy cập và kiểm tra bằng chứng. Có thể sử dụng các trường sau:

| Trường | Nội dung |
|---|---|
| Asset ID | Định danh duy nhất của bucket, container, file share hoặc kho lưu trữ |
| Tên và loại dịch vụ | Tên tài nguyên, nhà cung cấp, loại storage và chức năng |
| Tài khoản và vị trí | Account/project/subscription, region, môi trường và tenant liên quan |
| Ứng dụng hoặc dịch vụ | Hệ thống sử dụng tài sản và mục đích nghiệp vụ |
| Chủ sở hữu | Nhóm kỹ thuật, chủ sở hữu dữ liệu và người phê duyệt công bố |
| Endpoint và đường truy cập | Endpoint gốc, tên miền, CDN, gateway, origin và URL chia sẻ liên quan |
| Trạng thái phơi lộ | Private, public có chủ đích, public ngoài dự kiến hoặc chưa xác minh |
| Quyền hiệu lực | Read, list, upload/write, overwrite, delete và điều kiện xác thực |
| Phạm vi tài nguyên | Toàn kho, prefix, thư mục, object hoặc tập dữ liệu cụ thể |
| Phân loại dữ liệu | Loại dữ liệu, mức độ nhạy cảm và yêu cầu lưu giữ |
| Kiểm soát | Public access block, policy, ACL, encryption, logging, versioning và kiểm soát mạng |
| Lý do công khai | Nhu cầu nghiệp vụ, đối tượng nhận và thời hạn nếu có |
| Bằng chứng | Nguồn cấu hình, log, kết quả xác minh và ticket phê duyệt |
| Thời điểm | Ngày phát hiện, ngày xác minh gần nhất và ngày rà soát tiếp theo |
| Trạng thái xử lý | Được chấp thuận, cần hạn chế, đang khắc phục, đã đóng hoặc chấp nhận rủi ro |

Ví dụ về một bản ghi minh họa:

| Trường | Giá trị minh họa |
|---|---|
| Asset ID | `STOR-PROD-014` |
| Tài sản | `web-assets-prod` — object storage |
| Ứng dụng | Website bán hàng production |
| Đường truy cập | CDN `static.example.test` → storage origin |
| Quyền hiệu lực | Public read cho prefix `images/`; không cho public list/write/delete |
| Dữ liệu | Ảnh sản phẩm đã được duyệt công khai |
| Chủ sở hữu | Nhóm Web Platform; chủ sở hữu nội dung là nhóm E-commerce |
| Kiểm soát | Origin chỉ nhận kết nối từ CDN; log truy cập được bật |
| Quyết định | Public có chủ đích; rà soát khi thay đổi nội dung hoặc origin |
| Bằng chứng | Cloud policy, cấu hình CDN và kết quả xác minh ngày ghi nhận |

Tên miền và giá trị trong bảng chỉ là dữ liệu ví dụ. Trong inventory thực tế, dùng định danh tài nguyên và bằng chứng từ môi trường của tổ chức.

## 6. Đánh giá rủi ro và ưu tiên phát hiện

Không phải mọi tài sản public đều là sự cố. Một kho ảnh sản phẩm được phê duyệt public read có thể có rủi ro thấp nếu nội dung được kiểm soát và quyền ghi bị giới hạn. Một bản sao lưu chứa dữ liệu khách hàng nhưng cho phép đọc ẩn danh có thể có tác động nghiêm trọng dù endpoint ít được biết đến.

Khi đánh giá, hãy xem xét đồng thời:

- **Độ nhạy cảm của dữ liệu:** nội dung có chứa dữ liệu cá nhân, thông tin xác thực, bí mật kinh doanh, log nội bộ hoặc bản sao lưu không?
- **Quyền bị phơi lộ:** public read, list, write, overwrite và delete tạo ra các tác động khác nhau.
- **Phạm vi tài nguyên:** quyền áp dụng cho một object, một prefix hay toàn bộ kho?
- **Khả năng tiếp cận:** endpoint công khai trực tiếp, qua CDN, qua liên kết chia sẻ hay cần điều kiện bổ sung?
- **Khả năng phát hiện:** dữ liệu có được lập chỉ mục, liên kết có được chia sẻ rộng hoặc endpoint có xuất hiện trong mã nguồn công khai không?
- **Tác động nghiệp vụ:** lộ dữ liệu, sửa nội dung website, phát tán tệp, gián đoạn dịch vụ, vi phạm hợp đồng hoặc chi phí phát sinh.
- **Kiểm soát giảm thiểu:** mã hóa, xác thực, giới hạn mạng, logging, versioning, object lock và quy trình phê duyệt có làm giảm khả năng hoặc tác động không?
- **Độ tin cậy của bằng chứng:** kết quả đến từ cấu hình hiện tại, log gần đây hay tài liệu đã cũ?

Ví dụ, hai kho đều có public read nhưng mức độ rủi ro khác nhau: kho thứ nhất chỉ chứa ảnh đã duyệt; kho thứ hai chứa bản xuất cơ sở dữ liệu và log có token. Ngược lại, public write vào một kho chỉ chứa tệp tạm vẫn có thể gây rủi ro về nội dung độc hại, chi phí và tính toàn vẹn. Mức ưu tiên cần dựa trên dữ liệu, quyền và tác động thực tế thay vì chỉ dựa vào nhãn public.

## 7. Xử lý và giảm phơi lộ

Khi phát hiện quyền truy cập ngoài dự kiến, cần chọn biện pháp phù hợp với dữ liệu và tác động vận hành:

1. **Xác nhận phạm vi:** xác định tài nguyên, đường truy cập, quyền hiệu lực, nội dung liên quan và thời điểm cấu hình thay đổi.
2. **Giảm quyền truy cập:** gỡ quyền public không cần thiết, bật cơ chế chặn public access, giới hạn ACL/policy hoặc yêu cầu xác thực theo thiết kế của dịch vụ.
3. **Bảo vệ nội dung:** di chuyển dữ liệu nhạy cảm sang vùng riêng, thu hồi hoặc thay thế liên kết chia sẻ, xoay vòng secret nếu có bằng chứng chúng bị lộ.
4. **Kiểm soát đường phân phối:** rà soát CDN, cache, custom domain và origin. Khi nội dung nhạy cảm đã được cache hoặc phân phối, cần đánh giá việc purge cache và thời gian lưu bản sao theo khả năng của nền tảng.
5. **Giữ bằng chứng cần thiết:** lưu cấu hình, log, thời điểm phát hiện và thay đổi khắc phục theo quy trình ứng phó của tổ chức.
6. **Xác minh sau khắc phục:** kiểm tra lại quyền hiệu lực qua mọi đường truy cập đã biết và xác nhận luồng nghiệp vụ hợp lệ vẫn hoạt động.
7. **Ngăn tái diễn:** cập nhật IaC, policy mẫu, quy trình review, cảnh báo và hướng dẫn cho nhóm tạo tài nguyên.

Không nên tắt toàn bộ phân phối công khai một cách máy móc nếu ứng dụng cần nội dung đó để hoạt động. Hãy xác định nội dung nào thực sự phải công khai, giới hạn phạm vi và quyền, sau đó kiểm tra cả origin lẫn lớp phân phối. Nếu có dấu hiệu dữ liệu nhạy cảm đã bị truy cập trái phép, xử lý theo quy trình ứng phó sự cố và yêu cầu thông báo phù hợp của tổ chức.

## 8. Ví dụ: phân biệt công khai có chủ đích và phơi lộ ngoài dự kiến

Một nền tảng thương mại điện tử sử dụng ba kho lưu trữ:

| Kho | Nội dung | Trạng thái truy cập | Đánh giá ban đầu |
|---|---|---|---|
| `product-media` | Ảnh sản phẩm đã duyệt | CDN phân phối public read; không public list/write | Có thể chấp nhận nếu đúng chủ sở hữu và nội dung |
| `customer-export` | Bản xuất thông tin khách hàng | Endpoint Internet có public read do policy rộng | Phơi lộ nghiêm trọng, cần hạn chế ngay và đánh giá truy cập |
| `app-backup` | Bản sao lưu ứng dụng | Endpoint dịch vụ tồn tại nhưng yêu cầu danh tính và mạng được phép | Không phải public anonymous theo bằng chứng hiện có; tiếp tục kiểm tra quyền ngoài dự kiến |

Với `product-media`, nhóm chịu trách nhiệm xác nhận prefix chỉ chứa nội dung đã duyệt và quyền public chỉ là đọc. Với `customer-export`, nhóm cần thu hồi quyền công khai, giữ log liên quan, xác định loại dữ liệu và xem xét liệu có truy cập trong thời gian phơi lộ hay không. Với `app-backup`, nhóm ghi lại điều kiện xác thực và mạng để lần rà soát sau có thể phát hiện nếu policy thay đổi.

Ví dụ này cho thấy inventory phải phản ánh trạng thái và mục đích cụ thể của từng tài sản. Chỉ ghi “có bucket public” sẽ không giúp nhóm vận hành phân biệt nội dung được phép phân phối với bản sao dữ liệu bị phơi lộ.

## 9. Theo dõi liên tục và chỉ số quản lý

Public storage inventory nhanh chóng lỗi thời nếu chỉ được tạo một lần. Tài nguyên có thể được tạo tự động bởi pipeline, quyền có thể thay đổi qua policy, URL ký số có thể được phát hành theo yêu cầu và CDN có thể trỏ đến origin mới.

Nên gắn cập nhật inventory với các sự kiện sau:

- Tạo, xóa, đổi tên hoặc chuyển storage giữa tài khoản, project hay region.
- Bật public access, static website hosting, ACL hoặc policy mới.
- Thay đổi CDN origin, custom domain, gateway hoặc cấu hình cache.
- Tạo liên kết chia sẻ, URL ký số hoặc tích hợp truyền tệp mới.
- Đưa dữ liệu mới vào kho, thay đổi phân loại hoặc thay đổi thời hạn lưu giữ.
- Thay đổi chủ sở hữu, nhà cung cấp hoặc trạng thái ứng dụng.

Một số chỉ số hữu ích gồm:

- Tỷ lệ tài sản lưu trữ có chủ sở hữu và phân loại dữ liệu.
- Số kho public read/list/write/delete chưa được phê duyệt.
- Số tài sản public có nội dung hoặc mục đích chưa xác minh.
- Số liên kết chia sẻ hoặc URL ký số còn hiệu lực vượt quá thời hạn chính sách.
- Số tài sản có endpoint hoặc origin chưa được đưa vào inventory.
- Thời gian từ khi phát hiện phơi lộ đến khi xác nhận và khắc phục.
- Tỷ lệ phát hiện được xác minh lại sau khi thay đổi cấu hình.

Chỉ số cần được diễn giải theo quy mô và loại dữ liệu. Số kho public giảm không tự động chứng minh rủi ro giảm nếu quyền public còn lại rộng hơn hoặc chứa dữ liệu nhạy cảm hơn. Nên lưu nguồn, thời điểm và độ tin cậy của từng kết quả để người quản lý hiểu giới hạn của báo cáo.

## 10. Những sai lầm thường gặp

- **Chỉ kiểm kê bucket mà bỏ qua đường phân phối:** CDN, custom domain, signed URL hoặc gateway có thể tạo đường truy cập riêng.
- **Đồng nhất endpoint công khai với dữ liệu public:** endpoint có thể yêu cầu xác thực hoặc bị giới hạn theo mạng; cần kiểm tra quyền hiệu lực.
- **Chỉ kiểm tra quyền đọc:** list, write, overwrite và delete có tác động riêng cần được đánh giá.
- **Chỉ kiểm tra policy cấp kho:** quyền có thể được cấp ở cấp object, prefix, ACL, identity hoặc lớp CDN.
- **Bỏ qua backup và snapshot:** dữ liệu trong bản sao lưu thường có độ nhạy cảm cao và ít được rà soát hơn dữ liệu đang phục vụ ứng dụng.
- **Không phân loại nội dung:** một kho chứa cả tệp công khai và dữ liệu nội bộ có thể khiến việc cấp quyền quá rộng.
- **Tin rằng mã hóa đồng nghĩa với riêng tư:** mã hóa khi lưu trữ không tự ngăn người có quyền đọc hợp lệ hoặc quyền public truy cập nội dung đã được dịch vụ giải mã.
- **Không có chủ sở hữu và thời điểm xác minh:** phát hiện không được xử lý và danh mục mất độ tin cậy.
- **Không kiểm tra sau khắc phục:** policy có thể đã đổi nhưng CDN, liên kết chia sẻ hoặc một đường truy cập khác vẫn còn hiệu lực.

## 11. Tự kiểm tra

1. Một bucket có endpoint Internet nhưng yêu cầu danh tính hợp lệ có nên được ghi vào public storage inventory không? Bạn sẽ mô tả trạng thái phơi lộ như thế nào?
2. Vì sao cần tách public read, public list, public write và public delete khi đánh giá quyền của một kho?
3. Nếu origin storage bị giới hạn nhưng CDN phân phối nội dung công khai, inventory cần ghi nhận những thành phần và bằng chứng nào?
4. Một kho chỉ chứa ảnh công khai nhưng đồng thời có prefix chứa log nội bộ. Bạn sẽ phân loại và thiết kế lại phạm vi quyền ra sao?
5. Sau khi gỡ public policy, cần xác minh những đường truy cập và bằng chứng nào trước khi đóng phát hiện?

Khi trả lời được các câu hỏi này, bạn có thể xây dựng danh mục kho lưu trữ có thể tiếp cận từ Internet, mô tả đúng quyền và điều kiện truy cập, phân biệt công khai có chủ đích với phơi lộ ngoài dự kiến, đồng thời gắn từng phát hiện với dữ liệu, chủ sở hữu và bằng chứng. Đây là một phần quan trọng của việc kiểm kê attack surface trên cloud và chuỗi cung ứng dữ liệu, giúp tổ chức ưu tiên gia cố và theo dõi thay đổi có căn cứ.
