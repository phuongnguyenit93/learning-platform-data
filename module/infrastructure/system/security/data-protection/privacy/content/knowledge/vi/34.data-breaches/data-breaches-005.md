# Bảo toàn bằng chứng trong sự cố và vi phạm dữ liệu cá nhân

## 1. Mục tiêu bài học và bối cảnh

Một hệ thống phát hiện tài khoản dịch vụ truy xuất bất thường nhiều hồ sơ khách hàng. Đội vận hành lập tức thay khóa truy cập và khởi động lại ứng dụng. Những hành động đó có thể giúp ngăn thiệt hại tiếp diễn, nhưng cũng có thể khiến các phiên kết nối, log tạm, dữ liệu trong bộ nhớ hoặc thông tin cấu hình tại thời điểm sự cố biến mất. Nếu bằng chứng không được bảo toàn đúng cách, tổ chức khó xác định dữ liệu nào bị truy cập, thời điểm nào, ai chịu trách nhiệm và đã cần thông báo cho những đối tượng nào.

**Bảo toàn bằng chứng (evidence preservation)** là quá trình nhận diện, thu giữ hoặc lưu bản sao phù hợp, bảo vệ tính toàn vẹn, ghi nhận nguồn gốc và quản lý quyền truy cập đối với những thông tin có khả năng giúp xác minh một sự cố. Trong phạm vi **Sự cố và vi phạm dữ liệu**, bằng chứng có thể là log, bản ghi truy cập, sự kiện IAM, cấu hình cloud, trạng thái máy chủ, kết quả truy vấn, bản sao dữ liệu, thông tin hợp đồng chia sẻ và quyết định ứng phó.

Bài học thuộc module **SECURITY_DATA_PROTECTION_PRIVACY**, nơi quyền riêng tư cần được bảo vệ suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư. Vì vậy, **thu thập bằng chứng cũng là một hoạt động xử lý dữ liệu cá nhân**. Việc bảo toàn phải giúp điều tra mà không vô tình tạo thêm một kho chứa dữ liệu nhạy cảm không được kiểm soát.

Sau bài học, người học có thể:

1. Phân biệt **bảo toàn**, **thu thập**, **phân tích** và **trình bày** bằng chứng.
2. Xác định nguồn chứng cứ phù hợp với câu hỏi điều tra và mức độ dễ biến mất.
3. Thiết kế **chuỗi quản lý bằng chứng (chain of custody)**, kiểm tra tính toàn vẹn và lập dòng thời gian.
4. Phối hợp bảo toàn với cô lập sự cố, khôi phục hệ thống và quyền riêng tư của chủ thể dữ liệu.
5. Áp dụng cơ chế bảo vệ, giới hạn truy cập, giữ và xóa bằng chứng theo mục đích và quy định áp dụng.

## 2. Bảo toàn bằng chứng trả lời những câu hỏi nào?

Khi có nghi ngờ dữ liệu bị truy cập hoặc tiết lộ trái phép, cần phân biệt **điều đã biết**, **điều giả định** và **điều có thể xác minh** bằng nguồn chứng cứ cụ thể.

| Câu hỏi điều tra | Nguồn chứng cứ tiềm năng | Điều cần thận trọng |
|---|---|---|
| Sự kiện bắt đầu khi nào? | Log ứng dụng, đăng nhập, API gateway, hệ thống giám sát, thời điểm thay đổi cấu hình | Đồng hồ nguồn có thể lệch; giờ nhận log khác giờ phát sinh |
| Danh tính nào đã hành động? | IAM, session, audit DB, token/service account, xác thực đa yếu tố | Tên tài khoản trong log không luôn xác nhận cá nhân thật đã thao tác |
| Tài nguyên nào bị truy cập? | Object storage access logs, audit query, endpoint request ID, file access | Quyền truy cập được cấp không đồng nghĩa dữ liệu thực sự đã bị đọc |
| Dữ liệu cá nhân thuộc nhóm nào? | Data catalog, schema, phân loại trường, phiên bản dataset, metadata bản xuất | Tránh mở/copy toàn bộ bản rõ nếu metadata đủ xác định phạm vi |
| Có xuất dữ liệu ra ngoài không? | Network flow, API egress, lịch sử tải artifact, webhook, proxy và DLP | Có request thành công chưa chắc phía nhận đã lưu; thiếu log không chứng minh không có sự kiện |
| Có sửa hoặc xóa dữ liệu không? | Audit thay đổi, transaction log, phiên bản object, snapshot, checksum | Bản ghi hiện tại có thể đã khác trạng thái lúc sự cố |
| Biện pháp ứng phó đã tác động gì? | Ticket sự cố, lịch chạy lệnh, thay đổi IAM, lịch deploy, ghi nhận người vận hành | Chính thao tác điều tra và cô lập có thể thay đổi hệ thống |
| Dữ liệu đã được chia sẻ với ai? | Bản ghi phê duyệt, hợp đồng, webhook delivery, log bên nhận, mã artifact | Cần phân biệt bên nhận được định tuyến, đã nhận, đã truy cập và đã xử lý |

**Bằng chứng không tự đưa ra kết luận.** Ví dụ, một log cho thấy xuất file thành công nhưng chưa cho biết tệp đã được ai mở, dữ liệu có bị chuyển tiếp hay không. Điều tra phải diễn đạt mức độ chắc chắn của từng nhận định.

### 2.1. Bốn khái niệm thường bị nhầm lẫn

| Hoạt động | Mục đích | Kết quả mong đợi |
|---|---|---|
| **Bảo toàn** | Ngăn nguồn dữ liệu biến mất, bị ghi đè hoặc bị sửa đổi không kiểm soát | Bản chứng cứ/nguồn được duy trì có kiểm soát |
| **Thu thập** | Lấy bản sao, snapshot hoặc trích xuất thông tin liên quan theo thủ tục được phép | Artifact có nguồn gốc, thời điểm, phương pháp và mã nhận dạng |
| **Phân tích** | Liên kết chứng cứ để kiểm tra giả thuyết về sự cố | Dòng thời gian, phát hiện, giới hạn và kết luận có căn cứ |
| **Báo cáo** | Trình bày phát hiện phù hợp đối tượng sử dụng | Báo cáo kỹ thuật, đánh giá tác động, hồ sơ quyết định và thông báo khi cần |

Một bản sao lưu để vận hành không mặc nhiên là **bằng chứng pháp chứng** phù hợp: có thể thiếu thông tin nguồn gốc, thời điểm, tính toàn vẹn hoặc lịch sử người đã truy cập. Ngược lại, không phải mọi sự cố đều cần tạo ảnh đĩa toàn bộ; phương pháp thu thập phụ thuộc rủi ro, tính biến động và phạm vi được phép.

## 3. Nguyên tắc điều hành khi phát hiện sự cố

### 3.1. Bảo vệ con người và hạn chế thiệt hại là ưu tiên

Nếu dữ liệu cá nhân đang tiếp tục bị tiết lộ, không nên trì hoãn biện pháp cô lập cần thiết chỉ để có một bản chụp hoàn hảo. Đội ứng phó phải cân đối **ngăn thiệt hại, duy trì dịch vụ và bảo toàn chứng cứ**. Khi khả thi, lấy những bằng chứng dễ mất bằng cách có kiểm soát **trước hoặc song song** với cô lập; ghi lại thời điểm và tác động của mọi quyết định.

Ví dụ:

- Nếu khóa API đang bị lạm dụng, có thể cần **thu hồi ngay**. Trước hoặc ngay sau thu hồi, lưu audit về khóa, phạm vi quyền và các lượt sử dụng liên quan nếu thao tác đó không làm chậm ngăn chặn rủi ro.
- Nếu object storage đang được chia sẻ công khai, cần **đóng quyền truy cập** để ngăn tải tiếp; đồng thời ghi cấu hình trước/sau, access logs và lịch sử object version.
- Nếu workload bị chiếm quyền, phải cân nhắc **cô lập kết nối mạng** và thu trạng thái động bằng người có chuyên môn, thay vì tự ý reboot rồi làm mất bộ nhớ đang chứa dấu vết.
- Nếu có bằng chứng nhạy cảm ở thiết bị người dùng, không yêu cầu nhân viên tự gửi ảnh hoặc bản sao qua email/chat cá nhân.

**Không có một thứ tự thao tác duy nhất cho mọi sự cố.** Phương án cần được người phụ trách ứng phó phê duyệt theo mức độ khẩn cấp, khả năng thu thập và ảnh hưởng tới dữ liệu cá nhân.

### 3.2. Sáu nguyên tắc căn bản

1. **Hợp lệ và có phạm vi:** xác định mục đích điều tra, thẩm quyền thu thập, đối tượng dữ liệu và hệ thống được phép xử lý.
2. **Ít thay đổi nhất có thể:** ưu tiên cách thu thập làm giảm thay đổi nguồn; ghi nhận mọi thao tác không tránh khỏi.
3. **Có thể truy xuất nguồn gốc:** mỗi artifact có mã, nguồn, người thực hiện, thời điểm, phương pháp và lịch sử chuyển giao.
4. **Tính toàn vẹn có thể kiểm tra:** dùng giá trị băm mật mã, quyền ghi hạn chế, lưu trữ chống sửa đổi và cơ chế kiểm tra lại.
5. **Bảo mật và tối thiểu hóa:** giới hạn số người xem; không phát tán tài liệu chứa dữ liệu khách hàng đến các kênh điều tra rộng.
6. **Thời hạn và trách nhiệm:** bảo toàn theo căn cứ được phê duyệt, có quy trình rà soát việc tiếp tục giữ và xóa/giải phóng khi hết nhu cầu.

## 4. Phân công vai trò và thiết lập quyền truy cập

| Vai trò | Trách nhiệm chính | Giới hạn quan trọng |
|---|---|---|
| Incident commander | Chỉ huy xử lý, cân đối cô lập và thu thập, ghi quyết định | Không tự ý mở rộng phạm vi xem dữ liệu cá nhân |
| Nhân sự ứng phó/forensics | Thu thập, tạo manifest, kiểm tra hash, phân tích bằng bản sao | Không thay đổi chứng cứ gốc ngoài quy trình được phép |
| Chủ hệ thống / SRE | Xác định vị trí, TTL log, thao tác snapshot, phục hồi | Ghi lại tác dụng phụ của thay đổi hạ tầng |
| Phụ trách bảo vệ dữ liệu / privacy | Đánh giá phạm vi dữ liệu cá nhân, giảm dữ liệu và quyền chủ thể | Hạn chế việc nhân rộng bản rõ trong hồ sơ sự cố |
| Pháp chế / tuân thủ | Đánh giá nghĩa vụ, căn cứ bảo toàn đặc biệt, thông báo và giữ bằng chứng | Không mặc định mọi sự cố cần giữ dữ liệu vô thời hạn |
| Người quản lý kho chứng cứ | Quản lý mã artifact, quyền xem, lịch sử chuyển giao và xóa | Tách quyền quản trị kho khỏi quyền tùy ý đọc dữ liệu |
| Bên cung cấp dịch vụ / đối tác | Cung cấp chứng cứ theo hợp đồng và quyền hợp lệ | Xác minh phạm vi, thời hạn và tính tin cậy của bản trích xuất |

Ở tổ chức nhỏ, một người có thể kiêm nhiệm nhiều vai trò, nhưng phải ghi nhận rõ **ai quyết định**, **ai thu thập**, **ai xác minh**, **ai có quyền truy cập**. Với dữ liệu trẻ em, tài chính hoặc định danh chính thức, cần hạn chế chặt hơn các bản gốc chứa dữ liệu có nguy cơ cao.

## 5. Quy trình bảo toàn bằng chứng từ lúc phát hiện

~~~mermaid
flowchart TD
    A[Phát hiện dấu hiệu sự cố] --> B[Phân loại mức độ khẩn cấp và rủi ro dữ liệu]
    B --> C[Chỉ định người phụ trách và phạm vi được phép]
    C --> D[Nhận diện nguồn chứng cứ, TTL và nguy cơ mất]
    D --> E{Cần cô lập ngay để giảm thiệt hại?}
    E -->|Có| F[Cô lập theo runbook và ghi thay đổi]
    E -->|Có thể thu trước an toàn| G[Thu bằng chứng dễ biến mất]
    F --> G
    G --> H[Thu bản sao, snapshot, log và metadata]
    H --> I[Hash, manifest, chain of custody]
    I --> J[Kho chứng cứ mã hóa, quyền hạn chế]
    J --> K[Phân tích trên bản sao, đối chiếu nhiều nguồn]
    K --> L[Đánh giá tác động, quyết định và báo cáo]
    L --> M[Rà soát hạn giữ, giải phóng hoặc xóa hợp lệ]
~~~

### 5.1. Từ chỉ báo ban đầu đến phạm vi bảo toàn

Tạo **incident_id** duy nhất và ghi nhận:

- Thời điểm phát hiện, người hoặc hệ thống phát hiện, loại chỉ báo và mức độ tin cậy.
- Hệ thống, tenant, khu vực lưu trữ, ứng dụng và tài khoản có thể liên quan.
- Câu hỏi điều tra ưu tiên; bằng chứng nào cần trả lời từng câu hỏi.
- Hệ thống có dữ liệu cá nhân và phân loại nhạy cảm tương ứng.
- Các cơ chế lưu log, rotation, hết hạn, xóa tự động và khả năng snapshot.
- Người có thẩm quyền ra quyết định cô lập, thu thập và chia sẻ nội bộ/bên ngoài.

**Phạm vi ban đầu có thể cần mở rộng** khi phát hiện mới, nhưng mỗi lần mở rộng phải có lý do và ghi nhận; không lấy việc điều tra làm lý do sao chép toàn bộ dữ liệu khách hàng không liên quan.

### 5.2. Thứ tự ưu tiên theo tính dễ biến mất

| Loại nguồn | Nguy cơ mất | Hành động xem xét |
|---|---|---|
| Bộ nhớ RAM, tiến trình và kết nối đang mở | Có thể mất khi reboot, dừng process, autoscale | Chuyên gia thu trạng thái động có kiểm soát nếu cần thiết và khả thi |
| Container/pod/VM ngắn hạn | Có thể bị thay thế bởi orchestrator hoặc autoscaler | Ghi ID, cấu hình, deployment, sự kiện và snapshot phù hợp trước khi mất |
| Log tạm, queue, cache, buffer | TTL ngắn, ghi đè, retry hoặc drain | Lưu ngay bản trích xuất theo phạm vi; ghi tốc độ và điều kiện xoay vòng |
| Session/token, IAM events | Có thể thay sau thu hồi hoặc rotation | Lưu lịch sử quyền, audit và thời điểm thu hồi; không sao chép token sống vào báo cáo |
| Cloud audit/flow logs | Độ trễ ingest, cửa sổ giữ dữ liệu theo dịch vụ | Bảo toàn nguồn sự kiện và xác minh khoảng thời gian còn truy xuất được |
| Database, object storage, bản xuất | Có thể bị thay đổi hoặc xóa bởi job | Snapshot/version, export metadata, log truy cập và cấu hình liên quan |
| Backup, chứng từ, ticket, lịch triển khai | Có thể lưu lâu hơn nhưng vẫn bị ghi đè theo lịch | Xác nhận chính sách giữ, phạm vi và tính liên kết tới sự cố |

Không coi bảng thứ tự này là hướng dẫn tự ý trích xuất bộ nhớ máy đang hoạt động. Thu bộ nhớ và xử lý dữ liệu nhạy cảm cần đội có năng lực, quyền được cấp và thủ tục đã được đánh giá.

## 6. Thu thập các nhóm chứng cứ đúng cách

### 6.1. Log ứng dụng, API và xác thực

Ưu tiên các thuộc tính có ích để dựng lại sự kiện: **event_id, request_id, actor/service reference, tenant, thời điểm UTC, action, resource_id, decision, status, số bản ghi và mã export** khi sẵn có. Tránh lấy toàn bộ request/response body chứa thông tin cá nhân trừ khi thật sự cần thiết và được phê duyệt.

Các bước kiểm tra:

1. Xác định log được tạo ở đâu, ai quản trị và giữ được bao lâu.
2. Ghi nhận truy vấn trích xuất: khoảng thời gian, nguồn, điều kiện lọc, định dạng và người thực hiện.
3. Xuất dữ liệu theo cơ chế đáng tin cậy, tránh chỉnh sửa nội dung khi tải; nếu hệ thống hỗ trợ, giữ bản gốc cùng metadata.
4. Tính hash của artifact sau khi thu; ghi lại số sự kiện, dải thời gian và các khoảng trống trong coverage.
5. Đối chiếu với nguồn khác: gateway, WAF, IAM, DB, storage, SIEM, hệ thống nhận sự kiện.

Thiếu log ở thời điểm T có thể do collector ngừng hoạt động hoặc log hết hạn; phải ghi đó là **khoảng trống bằng chứng**, không suy thành “không có truy cập”.

### 6.2. Database và dữ liệu lưu trữ

Cần phân biệt **bản ghi bị ảnh hưởng** với **toàn bộ cơ sở dữ liệu**. Khi chỉ cần xác định một truy vấn đã truy cập những hàng nào, audit query, transaction metadata hoặc bản ghi chính sách phân quyền có thể trả lời mà không phải sao chép mọi dữ liệu.

Nếu cần snapshot hoặc bản sao:

- Ghi **nguồn, mốc thời gian, loại snapshot, tính nhất quán, phạm vi** và ảnh hưởng hoạt động.
- Giữ thông tin phiên bản schema, log giao dịch và quyền truy cập có liên quan.
- Tránh chạy truy vấn phân tích thay đổi bản gốc; phân tích trên bản sao chỉ đọc hoặc môi trường điều tra được kiểm soát.
- Xác định vị trí khóa mã hóa, quyền khôi phục và cách bảo vệ snapshot. Bản snapshot mã hóa không có nghĩa tự động vô danh.
- Ghi nhận nếu snapshot chỉ đại diện cho một thời điểm và **không chứng minh mọi trạng thái trước đó**.

Với object storage, cân nhắc lịch sử version, sự kiện tải/đọc, quyền bucket, ACL, policy, public access, lịch sử tạo signed URL và trạng thái lifecycle. Thao tác tắt chia sẻ công khai có thể làm thay đổi cấu hình cần điều tra; hãy ghi cấu hình trước/sau khi khả thi.

### 6.3. Cloud, container, microservices và SaaS

Một sự cố microservice có thể trải qua nhiều bản deploy, phiên pod và service account khác nhau. Chứng cứ hữu ích có thể gồm:

- Cloud audit về **ai thay đổi IAM**, tạo token/khóa, đổi policy hoặc truy cập resource.
- Container image digest, deployment version, runtime parameters không chứa bí mật, danh sách pod/instance và restart count.
- Kubernetes events, API audit, cấu hình namespace và quyền service account.
- API gateway, service mesh, network flow, DNS/proxy metadata và trace ID liên kết các service.
- Sự kiện tạo/xóa artifact, storage access logs, webhook delivery và nhiệm vụ xuất dữ liệu.
- Nhật ký từ nhà cung cấp SaaS, giới hạn retention, phiên bản export và sự xác nhận của bên cung cấp.

**Chứng cứ của nhà cung cấp** cần có tên nguồn, người tạo trích xuất, thời điểm, cách lấy, định dạng và giới hạn độ bao phủ. Không mặc định mọi hệ thống SaaS cho phép forensic image hoặc cung cấp mọi sự kiện ở độ chi tiết như hạ tầng tự quản.

### 6.4. Thiết bị và bộ nhớ biến động

Bộ nhớ có thể chứa khóa, token, dữ liệu cá nhân bản rõ và thông tin phiên. Rủi ro quyền riêng tư của bản chụp bộ nhớ thường cao hơn nhiều log đã tối thiểu hóa. Chỉ thu khi cần để trả lời giả thuyết quan trọng, bởi nhân sự được phân quyền và theo quy trình phù hợp.

Với thiết bị nhân viên hoặc khách hàng, phải đánh giá **quyền sở hữu, quyền kiểm tra, quy định lao động, sự đồng ý/căn cứ xử lý và phạm vi dữ liệu riêng tư**. Không dùng quyền quản trị hệ thống như căn cứ tự động sao chép toàn bộ dữ liệu cá nhân trên thiết bị. Khi cần chuyển thiết bị cho chuyên gia, ghi người bàn giao, tình trạng, niêm phong và thời điểm.

## 7. Tính toàn vẹn: hash, kiểm soát sửa đổi và nguồn gốc

**Hash mật mã**, ví dụ SHA-256, tạo giá trị đại diện cho chuỗi byte của artifact. Hai bản sao có cùng hash giúp kiểm tra việc byte có thay đổi không, trong điều kiện thuật toán được sử dụng đúng và đáng tin cậy. Tuy nhiên:

- Hash **không chứng minh nội dung ban đầu là đúng**, không khẳng định ai đã tạo nội dung và không chứng minh mốc thời gian có thật.
- Nếu nguồn bị đối tượng tấn công kiểm soát trước khi thu, artifact có thể đã bị sửa **trước lúc tính hash**.
- Nếu công cụ export tự thay định dạng, sắp xếp, nén hoặc chuẩn hóa, hash của file thu được chỉ xác nhận **bản thu đó**, không phải từng byte của hệ thống nguồn.
- Hash là biện pháp kiểm chứng toàn vẹn, **không thay thế mã hóa** để bảo mật dữ liệu cá nhân.

### 7.1. Quy trình xác minh cơ bản

1. Gán **evidence_id** và ghi rõ nguồn, phương pháp thu, thời điểm và người thực hiện.
2. Tính SHA-256 ngay khi nhận artifact vào vùng thu thập kiểm soát; lưu trong manifest.
3. Đưa artifact vào kho chứng cứ có mã hóa, quyền hạn chế, theo dõi truy cập và cơ chế chống sửa/xóa trái phép.
4. Khi tạo bản sao để phân tích, tính lại hash ở bản sao và đối chiếu với giá trị đã ghi; nếu thay đổi, ghi kết quả bất thường và điều tra nguyên nhân.
5. Không phân tích trực tiếp trên bản gốc nếu có thể tránh; mọi sản phẩm phân tích mới được gắn mã artifact dẫn xuất và nguồn gốc liên kết.

Ví dụ lệnh **đọc hash** trên Windows PowerShell với file minh họa đã được thu thập hợp lệ:

~~~powershell
Get-FileHash -LiteralPath "C:\Evidence\incident-demo\api-audit-copy.jsonl" -Algorithm SHA256
~~~

Lệnh này chỉ tính hash của file tại đường dẫn. Nó **không tạo chain of custody**, không tự xác minh nguồn và không bảo đảm artifact chưa bị chỉnh sửa trước thời điểm thu. Không đưa đường dẫn có thông tin cá nhân, token hoặc nội dung bản ghi vào báo cáo công khai.

### 7.2. Lưu trữ chống sửa đổi và xác thực thời điểm

Một số kho hỗ trợ **object lock, WORM, versioning, append-only log hoặc lưu trữ có xác thực chữ ký**. Chúng có thể giúp phát hiện hoặc hạn chế sửa đổi sau khi thu thập, nhưng vẫn cần:

- Phân tách người thu thập, người phân tích và người quản trị chính sách lưu.
- Kiểm soát quyền đổi retention, xóa object, thu hồi khóa và quản trị IAM.
- Theo dõi thao tác đọc, ghi, sao chép và thay đổi quyền trên kho chứng cứ.
- Ghi nhận lệch đồng hồ hoặc độ trễ giữa nguồn, collector và kho.
- Kiểm tra định kỳ khả năng khôi phục và đọc artifact trong phạm vi thời hạn được phép.

Không tuyên bố chứng cứ “bất biến” chỉ vì đã chuyển vào một bucket khác; cần xem chính sách bảo vệ **thực sự được áp dụng** và quyền quản trị của bucket đó.

## 8. Chain of custody: chuỗi quản lý và chuyển giao bằng chứng

**Chain of custody** là hồ sơ liên tục cho thấy artifact được tạo hoặc thu khi nào, do ai quản lý, được chuyển cho ai, vì mục đích gì, tại đâu, có thay đổi gì và tình trạng ra sao. Với bằng chứng số, chain of custody kết hợp:

- **Định danh:** incident_id, evidence_id, loại artifact, nguồn và quan hệ với sự cố.
- **Nguồn gốc:** host/service, tài khoản thực hiện, phương pháp thu, phiên bản công cụ nếu liên quan.
- **Thời điểm:** thời gian xảy ra tại nguồn, thời gian thu, thời gian nhận vào kho; múi giờ/UTC rõ ràng.
- **Toàn vẹn:** hash, kích thước, định dạng, chính sách lưu/niêm phong.
- **Lịch sử chuyển giao:** người giao, người nhận, hành động, thời điểm, lý do và quyền phê duyệt.
- **Tác động:** chuyển đổi định dạng, giải nén, tạo bản sao làm việc, redaction hoặc trích xuất phụ.

### 8.1. Ví dụ bảng chain of custody

Các dòng dưới đây là **minh họa hoàn toàn giả định**.

| Thời điểm UTC | Evidence ID | Người/vai trò | Hành động | Bản gốc và tính toàn vẹn | Mục đích |
|---|---|---|---|---|---|
| 2026-11-30 03:05 | EV-005 | SRE được ủy quyền | Xuất audit theo khoảng thời gian, gán export job | Ghi nguồn collector và truy vấn trích xuất | Bảo toàn log dễ hết hạn |
| 2026-11-30 03:08 | EV-005 | Người thu thập | Tính SHA-256 và ghi manifest | Hash gốc được ghi trong kho kiểm soát | Xác minh bản thu ban đầu |
| 2026-11-30 03:11 | EV-005 | Quản lý kho chứng cứ | Nhập artifact vào vùng lưu mã hóa | Kiểm tra hash nhập kho khớp | Bảo vệ bản sao gốc |
| 2026-11-30 03:40 | EV-005-COPY1 | Chuyên viên điều tra | Tạo bản sao phân tích | Hash bản sao khớp hash gốc | Phân tích không sửa bản gốc |
| 2026-11-30 04:15 | EV-005-REPORT | Người phân tích | Tạo timeline đã loại bỏ dữ liệu không cần thiết | Ghi nguồn dẫn xuất EV-005-COPY1 | Cung cấp phát hiện cho nhóm sự cố |

Không nên ghi trực tiếp số điện thoại, số định danh hoặc nội dung email khách hàng trong bảng chain of custody. Dùng tham chiếu artifact và hệ thống phân quyền khi cần xem chi tiết. Nếu nội dung được làm mờ/redact, phải **giữ rõ quan hệ** giữa bản gốc được bảo vệ và bản báo cáo đã giảm dữ liệu.

### 8.2. Những điểm dễ làm đứt chuỗi quản lý

- Người thu gửi file cho đồng nghiệp qua ứng dụng chat cá nhân, không ghi nhận người nhận và bản sao phát sinh.
- File được chỉnh bằng trình soạn thảo trước khi tính hash rồi coi bản sau chỉnh sửa là bản gốc.
- Người phân tích ghi chú trực tiếp vào file gốc hoặc đổi tên file mà không ghi nhận.
- Nhiều đội cùng trích xuất nhưng không thống nhất evidence_id và truy vấn, khiến kết quả không so sánh được.
- Kho có khả năng xóa hoặc thay bản gốc mà không có audit.
- Không ghi lại thời điểm log được lấy, độ trễ collector hoặc phiên bản schema và múi giờ.

## 9. Lập dòng thời gian và xử lý sai lệch đồng hồ

Một sự kiện có thể được ghi qua bốn thời điểm:

1. **Event time:** hệ thống nguồn cho rằng hành động xảy ra lúc nào.
2. **Ingestion time:** collector nhận được log lúc nào.
3. **Acquisition time:** điều tra viên thu artifact lúc nào.
4. **Analysis time:** dữ liệu được phân tích và đưa vào timeline lúc nào.

Các thời điểm này không thể thay thế cho nhau. Ví dụ, collector có thể nhận log trễ 8 phút; ghi “truy cập xảy ra vào lúc nhận log” sẽ làm sai thứ tự sự kiện.

### 9.1. Quy trình dựng timeline

| Bước | Thao tác | Kết quả cần ghi |
|---|---|---|
| Chuẩn hóa | Chuyển hiển thị mốc thời gian sang UTC, giữ giá trị gốc và múi giờ nguồn | Không làm mất timestamp gốc |
| Đánh giá độ tin cậy | Xác định đồng bộ NTP, độ lệch clock hoặc độ trễ queue | Khoảng bất định nếu không biết chính xác |
| Liên kết | Ghép request_id, trace_id, actor, tenant, resource và export_id | Đường dẫn các hoạt động giữa service |
| Đối chiếu | So sánh IAM, DB, gateway, storage và audit phản ứng | Tìm sự kiện mâu thuẫn hoặc khoảng trống |
| Phân loại | Gắn sự kiện “đã xác minh”, “có dấu hiệu”, “chưa đủ bằng chứng” | Không đánh đồng suy luận với chứng cứ trực tiếp |
| Lưu dẫn chứng | Gắn từng dòng timeline với evidence_id và vị trí trong bản sao làm việc | Có thể kiểm chứng lại kết luận |

Một dòng timeline nên dẫn về artifact, phiên bản và bộ lọc truy vấn; không dán toàn bộ dữ liệu cá nhân thô vào báo cáo để minh họa.

## 10. Privacy by Design khi thu thập và xử lý chứng cứ

Việc điều tra lộ dữ liệu có thể chính nó tạo ra rủi ro lộ thêm dữ liệu. Chẳng hạn để xác minh một API đã xuất bao nhiêu hồ sơ, đội điều tra không cần mặc định lưu toàn bộ danh sách bản rõ gồm họ tên, số tài khoản, số căn cước và bệnh án.

### 10.1. Tối thiểu hóa theo câu hỏi điều tra

| Câu hỏi | Bằng chứng ưu tiên | Chỉ mở rộng khi nào? |
|---|---|---|
| Có bao nhiêu bản ghi bị truy cập? | Audit truy vấn, metadata export, số bản ghi, phạm vi dataset | Khi log không đủ để phân biệt các nhóm chủ thể |
| Dữ liệu nhạy cảm nào có mặt trong bản xuất? | Schema/data catalog, nhãn phân loại, phiên bản field mapping | Khi cần xác minh field thực tế được xuất, có phê duyệt và môi trường cách ly |
| Ai đã tải dữ liệu? | IAM/session, storage access event, request trace | Khi danh tính log không đủ và cần dữ liệu bổ sung được phép |
| Dữ liệu đã bị chỉnh sửa chưa? | Transaction log, object version, hash của artifact | Khi cần đối chiếu bản ghi cụ thể trên bản sao có kiểm soát |
| Có ảnh hưởng trẻ em không? | Nhóm hồ sơ, nhãn dataset, số lượng và quan hệ thuộc tính | Khi cần xác định đối tượng theo nghĩa vụ xử lý, giữ danh sách tách biệt và giới hạn quyền |

**Giữ bản gốc phục vụ điều tra không có nghĩa mọi người đều được xem bản gốc.** Có thể có kho chứng cứ hạn chế và bản báo cáo đã tổng hợp, che hoặc trích lục tối thiểu để các nhóm khác ra quyết định. Khi tạo bản dẫn xuất, ghi rõ quy trình và sự liên kết với artifact gốc.

### 10.2. Kiểm soát quyền và môi trường phân tích

- Mã hóa bằng cơ chế phù hợp khi truyền và lưu; kiểm soát khóa độc lập với tài khoản phân tích.
- Phân quyền theo vai trò và nhiệm vụ cụ thể; nếu cần đọc bản rõ, dùng quyền **just-in-time** hoặc phê duyệt theo rủi ro.
- Tránh sao chép chứng cứ sang laptop cá nhân, kho test công khai hoặc dịch vụ AI/analytics chưa được phê duyệt.
- Tắt hoặc hạn chế khả năng tự động đồng bộ, lập chỉ mục tìm kiếm và chụp log payload trong môi trường phân tích.
- Ghi audit cho lượt truy cập bản chứng cứ, chia sẻ, trích xuất, tạo bản sao và xóa.
- Kiểm soát nơi đặt kho dữ liệu và chuyển dữ liệu qua biên giới nếu luật, hợp đồng hoặc chính sách áp dụng có yêu cầu.
- Với trẻ em, dữ liệu sức khỏe, tài chính và định danh chính thức, hạn chế việc cung cấp danh sách bản rõ cho người không tham gia xử lý trực tiếp.

### 10.3. Bảo toàn chứng cứ và quyền được xóa

Quyền xóa dữ liệu không phải luôn dẫn đến việc xóa tức thời mọi chứng cứ đang được giữ hợp lệ phục vụ điều tra, nghĩa vụ pháp lý hoặc giải quyết tranh chấp. Ngược lại, không thể viện dẫn “có sự cố” để giữ tất cả dữ liệu cá nhân vô thời hạn.

Cần có quyết định cụ thể về:

1. **Căn cứ và phạm vi bảo toàn:** artifact nào cần giữ và để làm gì.
2. **Thời hạn:** thời điểm rà soát lại sự cần thiết, ai phê duyệt gia hạn hoặc chấm dứt giữ.
3. **Quyền truy cập:** nhóm điều tra, privacy, pháp chế và các chủ thể có thẩm quyền liên quan.
4. **Xử lý yêu cầu chủ thể:** cách xác minh, trả lời và thực hiện quyền khi chứng cứ có dữ liệu của họ.
5. **Kết thúc:** dọn bản sao làm việc, đường tải tạm, log phụ, bản gửi đối tác và xử lý bản gốc theo chính sách.

Nếu có yêu cầu **legal hold** hay nghĩa vụ giữ chứng cứ cụ thể, cần ghi căn cứ, người quyết định, phạm vi và mốc rà soát. Chính sách retention bình thường, quy trình xóa và cơ chế legal hold phải được điều phối để tránh xóa nhầm hoặc giữ quá mức.

## 11. Mẫu manifest và hồ sơ chứng cứ

Manifest là bảng mô tả các artifact, giúp kiểm tra tính toàn vẹn và tìm đúng bản chứng cứ khi đánh giá lại. Mẫu YAML sau là **giả định**, không chứa dữ liệu cá nhân thật hoặc hash hoạt động:

~~~yaml
incident_id: INC-DEMO-2026-011
evidence_id: EV-005
title: API access audit for suspicious export window
source:
  system: api-gateway-test
  tenant_scope: tenant_demo
  source_ref: log_stream_demo_08
  time_from_utc: "2026-11-30T02:45:00Z"
  time_to_utc: "2026-11-30T03:10:00Z"
acquisition:
  acquired_at_utc: "2026-11-30T03:12:00Z"
  acquired_by: responder_demo_04
  method: approved_log_export
  query_ref: query_record_demo_13
artifact:
  storage_ref: evidence-vault/INC-DEMO-2026-011/EV-005
  format: jsonl
  byte_count: 204800
  sha256: "<64-ky-tu-hex-cua-hash-thuc-te>"
classification: restricted_incident_evidence
purpose: investigate_possible_personal_data_export
retention:
  policy_ref: incident_evidence_policy
  review_due: "2027-01-15"
  legal_hold_ref: null
integrity_verification:
  result: pending
  verified_at_utc: null
related_artifacts: []
~~~

Trong hệ thống thật, giá trị hash cần được máy tính tạo từ artifact thực tế; không điền chuỗi ví dụ rồi coi là đã xác minh. Manifest cũng là dữ liệu nhạy cảm nếu các định danh có thể dẫn tới hồ sơ người dùng, vì vậy phải phân quyền và ghi audit truy cập. Khi một artifact bị nén, giải nén, giải mã hoặc redaction, có thể cần **artifact dẫn xuất với hash và chuỗi quan hệ riêng**.

### 11.1. Phiếu bàn giao tối thiểu

Mỗi lần di chuyển hoặc cấp bản sao nên ghi:

~~~text
Incident: INC-DEMO-2026-011
Evidence: EV-005 -> EV-005-COPY1
Action: Create read-only analysis copy
From custodian: evidence_manager_demo
To recipient: analyst_demo_02
Authorized purpose: Correlate export activity with IAM audit
Transfer time (UTC): 2026-11-30T03:40:00Z
Integrity check: SHA-256 matched documented source digest
Storage location: approved_analysis_vault
Access expiry / review: 2026-12-07
Notes: No raw customer records copied into the case ticket
~~~

Đây là mô hình dữ liệu nhật ký giao nhận. Trong thực tế cần phương thức xác thực người giao/nhận, quyền phê duyệt và cơ chế lưu bản ghi chống chỉnh sửa; một phiếu văn bản đơn lẻ chưa bảo đảm chứng cứ được quản lý đầy đủ.

## 12. Những lỗi phổ biến khi bảo toàn chứng cứ

| Lỗi | Hậu quả | Phương án cải thiện |
|---|---|---|
| Reboot, redeploy hoặc xóa pod không ghi nhận | Mất dữ liệu biến động và không khôi phục được trạng thái | Có runbook, quyết định cô lập và cách thu trước/sau phù hợp |
| Để log xoay vòng hết hạn rồi mới lấy | Mất dấu vết truy cập quan trọng | Kiểm kê TTL, alert và quyền bảo toàn nhanh |
| Sao chép toàn bộ DB “cho chắc” | Tạo thêm kho dữ liệu cá nhân có rủi ro cao | Lựa chọn phạm vi theo câu hỏi, mã hóa và hạn quyền |
| Trích xuất log rồi lọc thủ công đè file gốc | Không còn bản thu nguyên vẹn | Giữ bản gốc kiểm soát, làm việc trên bản dẫn xuất |
| Chỉ tính hash sau khi phân tích | Không biết file đã đổi trong quá trình xử lý hay chưa | Tính hash ngay khi thu, xác minh khi bàn giao |
| Nghĩ hash chứng minh file chưa từng bị sửa | Kết luận sai về nguồn gốc và thời gian | Kết hợp audit nguồn, thời điểm, quyền và nhiều nguồn độc lập |
| Lưu file trong ticket/chat nhóm | Lan truyền số định danh, dữ liệu tài chính hoặc thông tin trẻ | Chỉ gửi tham chiếu; kho hạn quyền và bản đã che |
| Bỏ qua cloud/SaaS audit vì chỉ tập trung máy chủ | Mất dấu vết IAM, bucket, API và bên thứ ba | Bản đồ nguồn chứng cứ xuyên các biên hệ thống |
| Dùng timestamp theo múi giờ khác mà không ghi | Dựng sai thứ tự sự kiện | Giữ timestamp gốc, chuẩn hóa UTC và ghi độ bất định |
| Đánh đồng download link với bằng chứng tải thành công | Đánh giá sai mức độ lộ dữ liệu | Phân biệt REQUESTED, ISSUED, DOWNLOADED, TRANSFERRED |
| Cho phép mọi thành viên điều tra đọc bản gốc | Tăng nguy cơ lộ dữ liệu lần hai | Chỉ cấp quyền theo mục đích, kiểm toán và bản tổng hợp |
| Giữ chứng cứ vô hạn | Xung đột nguyên tắc giới hạn lưu và quyền chủ thể | Review retention, legal hold cụ thể, dọn có bằng chứng |

## 13. Tình huống thực hành: nghi ngờ xuất dữ liệu khách hàng

### 13.1. Tình huống

Một dịch vụ chăm sóc khách hàng phát hiện **tài khoản tích hợp** gọi API xuất danh sách liên hệ vào thời điểm bất thường. File có thể chứa tên, email và số điện thoại khách hàng. Gateway ghi nhiều request thành công, object storage có artifact được tạo và hệ thống IAM vừa ghi thay đổi quyền của service account.

**Mục tiêu điều tra:** xác định có hoạt động xuất trái phép hay không; phạm vi dữ liệu cá nhân, thời điểm, tài khoản/cơ chế sử dụng, bằng chứng truyền/tải, khả năng truy cập của đối tác và các hành động khắc phục.

### 13.2. Phương án bảo toàn

**Bước 1 — Đánh giá tức thời:** incident commander xem liệu tài khoản đang tiếp tục xuất dữ liệu. Nếu có, ưu tiên ngừng truy cập theo quyền, đồng thời ghi nhận thời điểm thu hồi token và thay đổi policy. Không gửi token còn hiệu lực qua chat để “lưu bằng chứng”.

**Bước 2 — Giữ nguồn dễ mất:** xác định TTL log gateway, cloud audit, hàng đợi export, metadata của artifact và trạng thái container. Thu bằng phương pháp đã được phê duyệt. Nếu cần thu memory, để đội chuyên môn thực hiện theo phạm vi được phép.

**Bước 3 — Đối chiếu nhiều lớp:** lấy lịch sử role/service account, request ID của các lần export, truy vấn tạo file, cấu hình quyền storage, log cấp URL và sự kiện download/transfer. Ghi rõ sự kiện nào có thể bị thiếu do retention hoặc logging chưa bật.

**Bước 4 — Giảm dữ liệu:** ưu tiên biết tên dataset, schema version, nhãn phân loại, số lượng bản ghi và thời gian xuất. Chỉ xem nội dung bản gốc khi các dữ kiện trên chưa đủ xác định phạm vi; thực hiện trong vault được bảo vệ và hạn chế người đọc.

**Bước 5 — Lập hồ sơ:** gán evidence ID cho từng nguồn, manifest và SHA-256; đưa vào kho chứng cứ có audit. Bản timeline cho quản lý chỉ chứa thông tin tổng hợp và tham chiếu chứng cứ.

**Bước 6 — Kết luận có mức độ chắc chắn:** ví dụ “dịch vụ đã tạo một file chứa trường liên hệ” có thể được xác minh qua metadata và schema; “bên ngoài đã tải và lưu được file” cần chứng cứ tải/truyền và có thể vẫn chưa có xác nhận từ bên nhận. Không gộp hai kết luận.

**Bước 7 — Xử lý tiếp:** phối hợp bảo mật, privacy, pháp chế và chủ dữ liệu đánh giá tác động, nghĩa vụ thông báo phù hợp, kiểm soát đối tác, xử lý bản sao và giữ chứng cứ theo lịch rà soát. Khi kết thúc, dọn bản sao phân tích không còn lý do giữ.

### 13.3. Bộ chứng cứ minh họa

| Evidence ID | Nguồn | Câu hỏi được hỗ trợ | Lưu ý về dữ liệu cá nhân |
|---|---|---|---|
| EV-101 | IAM audit và lịch sử quyền | Ai/cơ chế nào có thể dùng tài khoản tích hợp? | Không đưa khóa/token vào báo cáo |
| EV-102 | API gateway logs | Request nào tạo export, khi nào và với phạm vi nào? | Lọc payload nhạy cảm và giữ log gốc trong vault |
| EV-103 | Export job metadata | Số bản ghi, trường, định dạng, thời gian tạo | Không cần mặc định sao chép nguyên CSV |
| EV-104 | Storage access logs | Artifact có được tải hay chia sẻ ra ngoài? | Tách “tạo URL” với “đã tải” |
| EV-105 | Event queue / webhook | Dữ liệu có được chuyển tiếp sang đối tác? | Giới hạn bản sao payload, không chứa token |
| EV-106 | Incident decision log | Ai phê duyệt thu hồi và khi nào? | Ghi quyết định, không chép dữ liệu khách hàng |

### 13.4. Câu hỏi đánh giá

Giả sử log gateway cho thấy response thành công và một signed URL được phát hành, nhưng storage access logs đã hết hạn. Có thể kết luận dữ liệu đã bị tải xuống không?

**Không thể khẳng định chỉ từ thông tin đó.** Có cơ sở xác định bản xuất và khả năng truy cập đã được tạo; cần thêm nguồn chứng cứ hoặc ghi nhận hạn chế điều tra. Báo cáo phải phân biệt **dữ liệu có nguy cơ bị lộ** và **việc tải/tiết lộ đã xác minh**.

## 14. Chuẩn bị trước khi có sự cố

Khả năng bảo toàn bằng chứng tốt cần được thiết kế từ trước trong vận hành sản phẩm và hạ tầng.

| Hạng mục chuẩn bị | Việc cần làm | Lợi ích khi có sự cố |
|---|---|---|
| Bản đồ luồng dữ liệu | Liệt kê nơi lưu dữ liệu cá nhân, event, API và đối tác | Tìm nhanh nguồn liên quan |
| Inventory log và TTL | Ghi chủ sở hữu log, thời gian giữ, giới hạn truy xuất và rotation | Biết nguồn nào phải bảo toàn khẩn cấp |
| Đồng bộ thời gian | Kiểm tra NTP và cách ghi UTC, lưu độ trễ ingestion | Dựng timeline đáng tin hơn |
| Runbook cô lập | Định nghĩa khi nào revoke, cách ghi thay đổi và người phê duyệt | Giảm rủi ro mất chứng cứ ngoài ý muốn |
| Kho chứng cứ | Mã hóa, phân quyền, audit, chống sửa đổi và backup phù hợp | Bảo vệ artifact ngay sau thu |
| Biểu mẫu manifest | Chuẩn evidence ID, SHA-256, nguồn, thời gian, chain of custody | Không bỏ sót metadata cần thiết |
| Mẫu phối hợp đối tác | Đầu mối và quy trình đề nghị lưu trích xuất từ cloud/SaaS | Giảm mất log do chờ liên hệ |
| Chính sách privacy | Giới hạn bản rõ, legal hold, retention, xử lý quyền chủ thể | Tránh biến điều tra thành sự cố dữ liệu thứ hai |
| Diễn tập | Mô phỏng sự cố, kiểm tra snapshot/export, xác minh hash và xóa bản thử | Phát hiện thiếu năng lực trước sự cố thực |

Không nên mặc định tăng thời hạn log của toàn hệ thống vô hạn. Thiết kế thời hạn phải cân đối **mục đích giám sát, rủi ro, chi phí, quyền riêng tư và yêu cầu pháp lý**; khi có sự cố mới kích hoạt giữ mở rộng trong phạm vi hợp lệ.

## 15. Chỉ số đánh giá khả năng bảo toàn

| Chỉ số | Cách đo tham khảo | Cần diễn giải thận trọng |
|---|---|---|
| Thời gian xác định nguồn chứng cứ | Từ lúc mở sự cố đến khi có danh sách nguồn/owner ưu tiên | Phụ thuộc độ phức tạp và phạm vi sự cố |
| Tỷ lệ nguồn quan trọng được bảo toàn trước TTL | Số nguồn đã thu hợp lệ / số nguồn có thể và cần thu | Không đếm nguồn không có thẩm quyền thu |
| Tỷ lệ artifact có manifest đầy đủ | Artifact có nguồn, thời điểm, phương pháp, hash và custodian | Manifest đầy đủ không chứng minh nguồn ban đầu không bị sửa |
| Tỷ lệ xác minh hash thành công | Số lần kiểm tra bản sao khớp hash gốc / số lần kiểm tra | Phải ghi cả lỗi và nguyên nhân |
| Thời gian cung cấp timeline sơ bộ | Từ lúc kích hoạt đến khi có timeline với mức độ chắc chắn | Không thúc ép bỏ qua kiểm tra nguồn |
| Số lần truy cập ngoài quyền vào vault | Cảnh báo hoặc từ chối truy cập bất thường | Mục tiêu không chỉ là số thấp mà là phát hiện và xử lý được |
| Tỷ lệ artifact được review retention đúng hạn | Số artifact có quyết định giữ/xóa đúng mốc / tổng artifact đến kỳ | Kiểm tra cả bản sao và dẫn xuất |

Chất lượng của chương trình không nên đánh giá bằng **số byte dữ liệu thu thập được**. Thu thập quá mức có thể làm tăng rủi ro quyền riêng tư và khiến việc phân tích chậm hơn.

## 16. Checklist bảo toàn bằng chứng cho đội ứng phó

- [ ] Đã tạo incident ID, xác định phạm vi, mục đích và thẩm quyền thu thập.
- [ ] Đã chỉ định người điều phối, người thu thập, custodian và đầu mối privacy/pháp chế khi cần.
- [ ] Đã đánh giá rủi ro đang tiếp diễn và quyết định cô lập kịp thời, ghi nhận lý do/tác động.
- [ ] Đã lập danh sách nguồn dễ mất: RAM, container, session, log ngắn hạn, queue, cloud/SaaS audit.
- [ ] Đã biết khoảng thời gian, múi giờ, nguồn log và giới hạn độ bao phủ của từng artifact.
- [ ] Đã lựa chọn phạm vi thu theo câu hỏi điều tra; không sao chép dư bản rõ dữ liệu cá nhân.
- [ ] Mọi artifact được gán evidence ID, người thu, thời điểm, nguồn, công cụ/phương pháp và mã liên kết.
- [ ] Đã tính và ghi SHA-256 sau thu; kiểm tra hash khi tạo bản sao, bàn giao và nhập kho.
- [ ] Kho chứng cứ được mã hóa, giới hạn quyền, theo dõi truy cập và có cơ chế chống thay đổi phù hợp.
- [ ] Phân tích trên bản sao làm việc; bản dẫn xuất có nguồn liên kết và được ghi nhận thay đổi.
- [ ] Chain of custody thể hiện mọi lần bàn giao, cấp bản sao, chuyển định dạng và hủy/xóa.
- [ ] Timeline tách event time, ingest time, acquisition time; đánh dấu lệch giờ và khoảng trống.
- [ ] Báo cáo phân biệt phát hiện có chứng cứ, suy luận và thông tin chưa xác minh.
- [ ] Đã đánh giá nghĩa vụ minh bạch, quyền chủ thể, tác động dữ liệu nhạy cảm và chia sẻ với đối tác theo luật áp dụng.
- [ ] Đã xác định retention, lịch review, cơ sở legal hold nếu có và quy trình dọn bản sao/chứng cứ khi đủ điều kiện.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Có nên trì hoãn thu hồi một API key bị lạm dụng để chắc chắn thu được đầy đủ bộ nhớ và log không?

**Gợi ý:** Không mặc định. Hãy ưu tiên ngăn thiệt hại tiếp diễn và bảo toàn nguồn dễ mất khi khả thi mà không làm chậm xử lý cấp bách; ghi lại quyết định và tác động của việc thu hồi.

**Câu 2.** Nếu một file log đã có SHA-256, điều đó có chứng minh file không bị sửa trước khi điều tra viên tải về không?

**Gợi ý:** Không. Hash xác nhận tính toàn vẹn **từ mốc tính hash**, không xác minh tính xác thực nội dung trước đó. Cần kết hợp nguồn, audit, thời gian và nhiều bằng chứng độc lập.

**Câu 3.** Một nhân viên tải toàn bộ database khách hàng và gửi vào chat nhóm xử lý sự cố “để ai cũng tra cứu được”. Sai ở đâu?

**Gợi ý:** Không đáp ứng tối thiểu hóa, giới hạn mục đích và kiểm soát truy cập; có thể tạo thêm vi phạm dữ liệu. Cần thu theo phạm vi được phép và lưu trong kho chứng cứ có quyền hạn chế.

**Câu 4.** Tại sao cần ghi cả event time và ingestion time?

**Gợi ý:** Log có thể đến trễ, đồng hồ hệ thống có thể sai. Nếu nhầm hai thời điểm, timeline và kết luận về thứ tự hành vi sẽ thiếu tin cậy.

**Câu 5.** Có thể kết luận dữ liệu đã được tải chỉ vì API cấp signed URL thành công không?

**Gợi ý:** Chưa. Cấp URL cho thấy khả năng truy cập; cần bằng chứng từ storage/network/recipient để đánh giá sự kiện tải hoặc truyền đã xảy ra.

**Câu 6.** Sau khi kết thúc sự cố, có thể giữ toàn bộ bằng chứng chứa thông tin trẻ em và số tài khoản vô thời hạn vì “có thể cần lại” không?

**Gợi ý:** Không. Phải có mục đích, căn cứ, thời hạn, quyền truy cập và rà soát định kỳ; giữ theo legal hold cụ thể nếu có, rồi xóa/giải phóng khi hết điều kiện.

## 18. Ghi nhớ

**Bảo toàn bằng chứng** là tạo được chuỗi chứng cứ có nguồn gốc, tính toàn vẹn và lịch sử quản lý rõ ràng để xác định chính xác tác động của một sự cố dữ liệu. Hành động hiệu quả phải kết hợp **cô lập kịp thời**, bảo toàn nguồn dễ biến mất, kiểm tra hash và chain of custody, đối chiếu nhiều nguồn, ghi nhận giới hạn suy luận và bảo vệ kho chứng cứ. Trong một chương trình **Privacy by Design**, bằng chứng chỉ được thu và giữ theo mục đích cần thiết, được phân quyền, bảo vệ, rà soát thời hạn và xóa phù hợp. Nhờ đó tổ chức vừa có cơ sở kỹ thuật để ứng phó và giải trình, vừa hạn chế nguy cơ gây thêm thiệt hại cho chủ thể dữ liệu trong chính quá trình điều tra.
