# Điểm có thể lấy dữ liệu

Trong một ứng dụng, dữ liệu có thể đi ra qua nhiều nơi: màn hình web, API, tệp tải xuống, truy vấn cơ sở dữ liệu, URL chia sẻ, bản sao lưu, log, công cụ quản trị hoặc dịch vụ bên thứ ba. Mỗi nơi như vậy có thể trở thành một điểm mà người dùng, hệ thống khác hoặc kẻ tấn công dùng để đọc, sao chép, thay đổi hay làm lộ dữ liệu.

Để bảo vệ ứng dụng, cần nhìn toàn bộ những điểm tương tác đó như một phần của **bề mặt tấn công (attack surface)**. Bề mặt tấn công không chỉ là các cổng mạng đang mở. Nó bao gồm tài sản, giao diện, danh tính, quyền truy cập, luồng dữ liệu, cấu hình cloud, mạng, quy trình triển khai và các thành phần trong chuỗi cung ứng phần mềm. Một điểm truy cập có thể được thiết kế có chủ đích, chẳng hạn API dành cho khách hàng; cũng có thể xuất hiện ngoài dự kiến, chẳng hạn bucket lưu trữ công khai, endpoint kiểm thử còn hoạt động hoặc tài khoản dịch vụ có quyền quá rộng.

Bài học này hướng dẫn cách xác định nơi dữ liệu có thể được truy cập, lập bản đồ các điểm vào và đường đi tới dữ liệu, đánh giá ranh giới tin cậy, rồi ưu tiên biện pháp giảm thiểu theo mức độ rủi ro.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mối quan hệ giữa tài sản, bề mặt tấn công, điểm vào, điểm truy cập dữ liệu, ranh giới tin cậy và đường tấn công.
- Lập danh mục tài sản và các giao diện có thể đọc, ghi, xuất hoặc truyền dữ liệu.
- Theo dõi một luồng dữ liệu từ điểm vào tới nơi lưu trữ và các bản sao phát sinh.
- Phát hiện các điểm truy cập ẩn trong cloud, danh tính, mạng, hệ thống quản trị và chuỗi cung ứng.
- Ước lượng mức độ ưu tiên xử lý dựa trên khả năng bị khai thác, độ nhạy cảm của dữ liệu và tác động kinh doanh.
- Đề xuất biện pháp thu hẹp bề mặt tấn công và cách xác minh hiệu quả của chúng.

## 1. Những khái niệm cần phân biệt

**Tài sản (asset)** là thành phần có giá trị cần bảo vệ: dữ liệu khách hàng, thông tin xác thực, ứng dụng, API, máy chủ, tài khoản cloud, khóa mã hóa, pipeline triển khai hoặc dịch vụ của nhà cung cấp.

**Bề mặt tấn công (attack surface)** là tập hợp các điểm, chức năng, cấu hình và quan hệ mà qua đó một tác nhân có thể tương tác với hệ thống hoặc tác động đến tài sản. Bề mặt này thay đổi khi thêm endpoint, cấp quyền mới, mở kết nối mạng, tích hợp nhà cung cấp hoặc thay đổi cách triển khai.

**Điểm vào (entry point)** là nơi một tác nhân bắt đầu tương tác với hệ thống. Ví dụ: trang đăng nhập, API gateway, cổng VPN, webhook, SSH, giao diện quản trị, endpoint của dịch vụ cloud hoặc runner của CI/CD.

**Điểm truy cập dữ liệu (data access point)** là nơi dữ liệu được đọc, ghi, truy vấn, tải xuống, xuất, đồng bộ hoặc chuyển tiếp. Ví dụ: API trả về hồ sơ người dùng, chức năng xuất CSV, URL tải tệp, truy vấn báo cáo, bản sao lưu, log chứa dữ liệu nhạy cảm hoặc quyền đọc object storage.

**Ranh giới tin cậy (trust boundary)** là nơi dữ liệu hoặc yêu cầu đi từ vùng có mức tin cậy này sang vùng có mức tin cậy khác. Ví dụ: từ Internet vào mạng ứng dụng, từ frontend vào backend, từ tenant này sang tenant khác, từ tài khoản người dùng sang tài khoản dịch vụ, hoặc từ hệ thống nội bộ sang nhà cung cấp.

**Đường tấn công (attack path)** là chuỗi bước mà một tác nhân có thể kết hợp để đạt mục tiêu. Một endpoint riêng lẻ có thể ít rủi ro, nhưng khi kết hợp với xác thực yếu, quyền quá rộng và kho lưu trữ công khai, nó có thể tạo thành đường dẫn tới dữ liệu quan trọng.

Các khái niệm này liên quan nhưng không đồng nghĩa. Một điểm vào có thể không trả dữ liệu trực tiếp nhưng cho phép chiếm quyền điều khiển một dịch vụ. Một điểm truy cập dữ liệu có thể nằm sau nhiều lớp xác thực và không lộ ra Internet. Một tài sản có thể có nhiều điểm truy cập, và một điểm truy cập có thể dẫn tới nhiều tài sản.

## 2. Nhìn bề mặt tấn công theo nhiều lớp

Khi kiểm kê, hãy xét ít nhất các lớp sau. Nếu chỉ quét máy chủ và cổng mạng, nhiều đường truy cập quan trọng sẽ bị bỏ sót.

| Lớp | Ví dụ điểm vào hoặc điểm truy cập dữ liệu | Câu hỏi cần đặt ra |
|---|---|---|
| Ứng dụng và giao diện | Web, mobile, trang quản trị, chức năng tìm kiếm, tải tệp, xuất báo cáo | Ai dùng được chức năng? Dữ liệu trả về có đúng phạm vi của người dùng không? |
| API và tích hợp | REST, GraphQL, gRPC, webhook, callback OAuth, API đối tác | Endpoint nào công khai? Có kiểm tra quyền trên từng đối tượng và từng trường dữ liệu không? |
| Danh tính và phiên | Đăng nhập, SSO, token, refresh token, API key, service account | Danh tính nào có thể truy cập? Quyền được cấp ở đâu và hết hạn khi nào? |
| Hạ tầng và mạng | Load balancer, VPN, bastion, SSH, cổng quản trị, service mesh | Thành phần nào có thể kết nối tới thành phần nào? Có đường truy cập trực tiếp ngoài dự kiến không? |
| Cloud và lưu trữ | Object storage, database, snapshot, backup, secret manager, metadata service | Tài nguyên nào có thể truy cập công khai hoặc qua vai trò liên kết? |
| Phát triển và triển khai | Git repository, package registry, CI/CD, build runner, artifact, container image | Ai có thể thay đổi mã hoặc artifact chạy trong môi trường thật? Bí mật được truyền qua đâu? |
| Vận hành và bên thứ ba | Log, APM, hệ thống hỗ trợ, data warehouse, SaaS, nhà cung cấp | Dữ liệu nào được sao chép sang đây? Ai ở bên ngoài có thể đọc hoặc xuất dữ liệu? |

Một điểm thường bị bỏ quên là **đường truy cập nội bộ**. Endpoint chỉ dành cho mạng riêng vẫn có thể bị khai thác nếu một máy chủ, tài khoản hoặc workload bên trong bị xâm nhập. Vì vậy, “không công khai trên Internet” không đồng nghĩa với “không thuộc bề mặt tấn công”.

## 3. Bắt đầu bằng phạm vi và kiểm kê tài sản

Trước khi tìm điểm truy cập, hãy xác định hệ thống đang được khảo sát và mục tiêu bảo vệ.

Phạm vi cần nêu rõ:

- Ứng dụng, môi trường và phiên bản đang xét: production, staging, development hay sandbox.
- Các tenant, khu vực cloud, tài khoản cloud, cụm mạng và miền DNS liên quan.
- Loại dữ liệu cần bảo vệ: dữ liệu cá nhân, hồ sơ tài khoản, dữ liệu thanh toán, bí mật kinh doanh, log vận hành hoặc thông tin xác thực.
- Các hệ thống phụ thuộc: nhà cung cấp định danh, cổng thanh toán, dịch vụ gửi email, kho mã nguồn, hệ thống phân tích và nền tảng hỗ trợ.
- Những gì nằm ngoài phạm vi và lý do loại trừ.

Sau đó lập danh mục tài sản. Mỗi tài sản nên có mã định danh ổn định, chủ sở hữu, môi trường, vị trí, mức độ quan trọng, loại dữ liệu và các phụ thuộc chính. Dùng nhiều nguồn để đối chiếu, chẳng hạn cấu hình hạ tầng dưới dạng mã, danh sách tài nguyên cloud, DNS, API gateway, CMDB, repository, pipeline và tài liệu kiến trúc. Không nên coi một nguồn kiểm kê duy nhất là đầy đủ.

Ví dụ, một dịch vụ “báo cáo khách hàng” có thể gồm frontend, API, hàng đợi xử lý, database, object storage, worker, tài khoản dịch vụ, dashboard nội bộ và bản sao dữ liệu trong data warehouse. Nếu chỉ ghi nhận tên ứng dụng, các tài sản và đường truy cập phía sau sẽ bị bỏ sót.

Một bản ghi tài sản hữu ích có thể gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Asset ID | Mã duy nhất để tham chiếu trong sơ đồ và phát hiện |
| Tên và loại | API, database, bucket, workload, tài khoản, repository... |
| Chủ sở hữu | Nhóm chịu trách nhiệm vận hành và xử lý rủi ro |
| Môi trường và vị trí | Production/staging; tài khoản, vùng hoặc cụm tương ứng |
| Dữ liệu | Loại dữ liệu được lưu, xử lý hoặc truyền qua tài sản |
| Mức quan trọng | Tác động nếu tài sản bị lộ, sửa đổi hoặc ngừng hoạt động |
| Quan hệ | Hệ thống gọi tới, hệ thống phụ thuộc và nơi nhận bản sao |
| Điểm truy cập | Endpoint, giao thức, vai trò, cổng quản trị hoặc đường xuất dữ liệu |
| Bằng chứng | Nguồn cấu hình, ngày kiểm tra và người xác minh |

## 4. Xác định nơi dữ liệu có thể được truy cập

Với mỗi tài sản, hãy tìm tất cả cách dữ liệu có thể được đọc hoặc di chuyển. Đừng chỉ hỏi “có endpoint nào trả dữ liệu?”; hãy hỏi thêm “ai có thể gọi endpoint?”, “dữ liệu được lấy bằng quyền nào?” và “sau khi lấy, dữ liệu có thể đi đâu?”.

### 4.1. Ứng dụng và API

Kiểm kê các thao tác đọc và xuất dữ liệu, không chỉ các URL. Ví dụ:

- Xem hồ sơ, lịch sử giao dịch, danh sách thành viên hoặc thông tin cấu hình.
- Tìm kiếm, lọc, phân trang và tải xuống kết quả.
- Xuất CSV, PDF, báo cáo hoặc bản sao dữ liệu.
- Xem trước tệp, tạo liên kết chia sẻ hoặc lấy URL tải tệp.
- API quản trị, endpoint nội bộ, GraphQL query và subscription.
- Webhook hoặc callback có thể gửi dữ liệu tới một đích khác.

Với từng thao tác, ghi nhận phương thức, endpoint, loại danh tính được chấp nhận, dữ liệu trả về, phạm vi đối tượng, giới hạn truy cập và cơ chế ghi log. Kiểm tra quyền ở cấp đối tượng và cấp thuộc tính. Việc người dùng đăng nhập thành công không có nghĩa họ được phép đọc mọi bản ghi hoặc mọi trường.

Ví dụ, API có endpoint xem đơn hàng theo mã. Nếu backend chỉ kiểm tra người gọi đã đăng nhập mà không xác minh đơn hàng thuộc tenant của người gọi, một người dùng có thể thay mã đơn hàng và đọc dữ liệu của người khác. Đây là lỗi kiểm soát truy cập đối tượng, thường được gọi là BOLA/IDOR.

### 4.2. Danh tính và quyền

Một điểm truy cập dữ liệu thường được quyết định bởi danh tính hơn là vị trí mạng. Hãy kiểm kê:

- Tài khoản người dùng, nhóm, vai trò và quyền quản trị.
- Service account, workload identity, managed identity và role được liên kết.
- API key, access token, refresh token, certificate và khóa SSH.
- Quyền giả lập hoặc chuyển vai trò, quyền truy cập chéo tài khoản và quyền hỗ trợ khẩn cấp.
- Cách cấp, gia hạn, thu hồi và xoay vòng thông tin xác thực.

Với mỗi danh tính, xác định tài nguyên có thể truy cập, thao tác được phép, điều kiện truy cập và thời hạn. Tìm quyền đọc rộng như “đọc tất cả bucket”, quyền liệt kê toàn bộ database, quyền giả lập role quản trị hoặc credential không có chủ sở hữu rõ ràng.

### 4.3. Cloud, lưu trữ và bản sao dữ liệu

Dữ liệu thường xuất hiện ở nhiều nơi ngoài database chính:

- Bucket hoặc container chứa tệp tải lên, bản xuất, báo cáo và log.
- Snapshot, backup, bản sao vùng, bản sao phục hồi và image máy ảo.
- Data lake, data warehouse, cache, search index và hàng đợi.
- Secret manager, kho chứng thư và dịch vụ quản lý khóa.
- Tệp tạm, volume gắn vào container và thư mục chia sẻ.

Xác minh chính sách truy cập ở cả hai lớp: quyền của tài nguyên và quyền của danh tính gọi tới tài nguyên. Kiểm tra cấu hình public access, ACL, bucket policy, network policy, encryption, thời hạn lưu trữ và cơ chế tạo URL ký. URL ký có thể trao quyền truy cập trong một khoảng thời gian; cần giới hạn thời hạn, đối tượng, thao tác và cách phân phối URL.

### 4.4. Vận hành, log và công cụ hỗ trợ

Log, trace, crash dump, ticket hỗ trợ, bản ghi phiên và dashboard có thể chứa dữ liệu mà ứng dụng chính đã bảo vệ. Ví dụ: token trong URL, email, số điện thoại, nội dung request, thông tin khách hàng hoặc truy vấn SQL.

Hãy kiểm tra ai có quyền xem, tìm kiếm, xuất và chia sẻ các dữ liệu này. Xác định thời hạn lưu trữ, cách che dữ liệu nhạy cảm và nơi dữ liệu được chuyển tiếp. Một công cụ quan sát có nhiều người dùng nội bộ hoặc nhà cung cấp truy cập vẫn là một điểm truy cập dữ liệu cần quản lý.

### 4.5. Chuỗi cung ứng và quy trình triển khai

Một tác nhân có thể tiếp cận dữ liệu bằng cách thay đổi phần mềm hoặc môi trường chạy, thay vì gọi trực tiếp API dữ liệu. Vì vậy, hãy xem xét:

- Quyền ghi repository, bảo vệ nhánh và quy trình phê duyệt thay đổi.
- Quyền phát hành package, container image và artifact.
- CI/CD runner, secret được pipeline sử dụng và quyền triển khai.
- Dependency, plugin, action, image nền và nguồn tải mã.
- Quyền truy cập của nhà cung cấp bảo trì hoặc nhóm hỗ trợ.

Nếu một pipeline có thể triển khai mã vào production và workload có quyền đọc database, quyền ghi pipeline có thể trở thành đường gián tiếp tới dữ liệu. Hãy đưa quan hệ này vào sơ đồ đường tấn công.

## 5. Theo dõi luồng dữ liệu và ranh giới tin cậy

Danh mục endpoint cho biết dữ liệu có thể được lấy ở đâu. Sơ đồ luồng dữ liệu cho biết dữ liệu đến đó bằng cách nào, đi qua những thành phần nào và được sao chép ở đâu.

Với mỗi luồng, ghi lại:

1. **Nguồn:** người dùng, hệ thống, thiết bị hoặc nhà cung cấp gửi dữ liệu.
2. **Điểm vào:** giao diện, API, webhook, cổng mạng hoặc hàng đợi tiếp nhận.
3. **Xử lý:** xác thực, kiểm tra quyền, chuẩn hóa, biến đổi, lọc và xử lý nghiệp vụ.
4. **Đích:** database, object storage, cache, search index, data warehouse hoặc dịch vụ bên ngoài.
5. **Danh tính thực thi:** người dùng, service account hoặc workload identity nào thực hiện thao tác.
6. **Bản sao và đầu ra:** log, export, backup, thông báo, báo cáo hoặc dữ liệu gửi sang đối tác.
7. **Ranh giới tin cậy:** nơi dữ liệu đổi miền quản lý, miền mạng, tenant hoặc quyền sở hữu.

Sơ đồ cần thể hiện hướng đi của dữ liệu và các điểm kiểm soát. Một sơ đồ chỉ có hộp tên dịch vụ mà không có mũi tên, danh tính và ranh giới tin cậy sẽ khó dùng để đánh giá rủi ro.

Ví dụ dưới đây minh họa một luồng phổ biến. Đây là mô hình khái niệm; kiến trúc thực tế cần được xác minh theo hệ thống đang khảo sát.

~~~mermaid
flowchart LR
    U["Người dùng"] -->|HTTPS, phiên đăng nhập| W["Web frontend"]
    W -->|Access token, HTTPS| A["API gateway"]
    A -->|Danh tính đã xác thực| S["Dịch vụ nghiệp vụ"]
    S -->|Truy vấn theo tenant| D[("Database")]
    S -->|Tạo URL tải tệp có hạn| O[("Object storage")]
    S -->|Sự kiện đã lọc| Q["Hàng đợi"]
    Q --> P["Worker xử lý"]
    P --> R[("Data warehouse")]
    S --> L["Log và hệ thống quan sát"]
    CI["CI/CD và artifact"] -->|Triển khai| S
    I["Nhà cung cấp định danh"] -->|Token hoặc xác nhận đăng nhập| A
~~~

Trong sơ đồ, mỗi mũi tên cần được hỏi: ai khởi tạo, giao thức nào được dùng, danh tính nào được sử dụng, dữ liệu nào đi qua, có mã hóa không, quyền được kiểm tra ở đâu và hoạt động có được ghi nhận không?

Đặc biệt chú ý các ranh giới:

- Internet sang vùng public hoặc private của cloud.
- Frontend hoặc thiết bị không đáng tin cậy sang backend.
- Tenant này sang tenant khác.
- Người dùng cuối sang vai trò hỗ trợ hoặc quản trị.
- Workload ứng dụng sang database, storage hoặc secret manager.
- Môi trường staging sang production.
- Hệ thống nội bộ sang SaaS hoặc nhà cung cấp bên ngoài.

Ranh giới tin cậy không nhất thiết trùng với ranh giới mạng. Hai dịch vụ nằm trong cùng VPC vẫn có thể có mức quyền và mức tin cậy khác nhau. Ngược lại, hai thành phần ở hai tài khoản cloud khác nhau có thể chia sẻ một danh tính liên kết và do đó tạo thành một đường truy cập chung.

## 6. Ghép các điểm thành đường tấn công

Khi đã có danh mục tài sản, điểm vào và luồng dữ liệu, hãy kiểm tra các chuỗi bước có thể dẫn tới tài sản quan trọng. Bắt đầu từ một điểm có thể tiếp cận và lần theo các quan hệ:

- Điểm vào cho phép tác nhân thực hiện hành động nào?
- Hành động đó tạo hoặc sử dụng danh tính nào?
- Danh tính có thể gọi dịch vụ hay đọc tài nguyên nào?
- Dữ liệu đi qua ranh giới nào?
- Có kiểm soát nào ngăn việc vượt tenant, tăng quyền hoặc xuất dữ liệu không?
- Nếu một thành phần bị chiếm quyền, các thành phần tiếp theo có thể bị ảnh hưởng ra sao?

Ví dụ về một đường truy cập dữ liệu cần kiểm tra:

1. Người dùng đăng nhập vào ứng dụng bằng tài khoản hợp lệ.
2. API nhận mã hồ sơ do client gửi lên.
3. Backend xác thực phiên nhưng không kiểm tra hồ sơ có thuộc tenant của người gọi hay không.
4. API trả về dữ liệu hồ sơ nhạy cảm.
5. Request và response bị ghi nguyên nội dung vào hệ thống log.
6. Nhóm vận hành và nhà cung cấp quan sát có thể tìm kiếm hoặc xuất log.

Trong ví dụ này, có ít nhất hai điểm cần xử lý: kiểm soát quyền trên đối tượng tại API và giới hạn dữ liệu nhạy cảm trong log. Nếu chỉ sửa endpoint mà bỏ qua log, dữ liệu đã bị sao chép vẫn có thể tiếp tục bị truy cập.

Một ví dụ khác bắt đầu từ chuỗi cung ứng: tài khoản có quyền sửa pipeline có thể thay đổi bước triển khai; pipeline sử dụng credential có quyền đọc storage; workload được triển khai có thể truy cập dữ liệu trong bucket. Đường tấn công vì vậy phải thể hiện cả repository, pipeline, credential, workload và storage, thay vì chỉ ghi nhận bucket là tài sản.

## 7. Ưu tiên rủi ro và chọn biện pháp giảm thiểu

Không phải mọi điểm truy cập đều có mức rủi ro như nhau. Ưu tiên dựa trên khả năng bị tiếp cận, mức yếu của kiểm soát, giá trị dữ liệu và tác động nếu bị khai thác.

Có thể dùng thang điểm nội bộ từ 1 đến 5 cho từng yếu tố:

- **Mức phơi bày:** Internet công khai, đối tác, mạng nội bộ hoặc chỉ workload được kiểm soát.
- **Độ nhạy cảm của dữ liệu:** dữ liệu công khai, nội bộ, bí mật hoặc dữ liệu được quản lý đặc biệt.
- **Quyền có thể đạt được:** chỉ đọc một bản ghi, đọc hàng loạt, ghi/sửa dữ liệu hay quyền quản trị.
- **Khả năng khai thác:** kiểm soát thiếu, cấu hình sai, xác thực yếu, credential dài hạn hoặc đường đi dễ kết hợp.
- **Phạm vi tác động:** một người dùng, một tenant, nhiều tenant hoặc toàn bộ hệ thống.
- **Khả năng phát hiện:** có log hữu ích, cảnh báo và khả năng truy vết hay không.

Một cách sàng lọc đơn giản là nhân mức phơi bày, độ nhạy cảm và phạm vi tác động, sau đó dùng khả năng khai thác và khả năng phát hiện để điều chỉnh thứ tự xử lý. Đây là công cụ ưu tiên nội bộ, không phải xác suất toán học hay điểm rủi ro chuẩn dùng chung. Hãy ghi rõ tiêu chí và lý do chấm điểm để các nhóm có thể so sánh nhất quán.

| Tình huống | Mức ưu tiên gợi ý | Lý do |
|---|---|---|
| Bucket chứa dữ liệu khách hàng cho phép truy cập công khai | Khẩn cấp | Dữ liệu nhạy cảm có thể bị đọc trực tiếp từ bên ngoài |
| API trả dữ liệu theo ID nhưng thiếu kiểm tra quyền sở hữu | Cao | Người dùng hợp lệ có thể đọc dữ liệu ngoài phạm vi |
| Dashboard nội bộ chứa log có token còn hiệu lực | Cao | Log có thể trở thành nguồn credential để truy cập tiếp |
| Endpoint staging không có dữ liệu thật, được cô lập và không có quyền sang production | Trung bình hoặc thấp hơn | Phạm vi tác động thấp hơn, nhưng vẫn cần xác minh cô lập |
| Tài liệu công khai chỉ đọc, không chứa dữ liệu nhạy cảm | Thấp | Tác động bảo mật hạn chế nếu đúng chủ đích |

Sau khi ưu tiên, chọn biện pháp theo nguyên nhân:

**Thu hẹp bề mặt:** loại bỏ endpoint, tài khoản, cổng mạng, bucket, chức năng export hoặc tích hợp không còn cần thiết; tắt dịch vụ mẫu và môi trường cũ; giới hạn nguồn mạng; đóng quyền truy cập mặc định.

**Củng cố xác thực và phân quyền:** áp dụng xác thực mạnh cho thao tác nhạy cảm; dùng quyền tối thiểu; kiểm tra quyền trên từng đối tượng, tenant và trường dữ liệu; giới hạn quyền của service account; ưu tiên credential ngắn hạn và có thể thu hồi.

**Bảo vệ dữ liệu:** phân loại dữ liệu; mã hóa khi truyền và khi lưu; giới hạn URL chia sẻ; che dữ liệu trong log; giảm bản sao; đặt thời hạn lưu trữ; kiểm soát export và tải hàng loạt.

**Củng cố cloud và mạng:** dùng chính sách mặc định từ chối; phân đoạn mạng; hạn chế truy cập control plane; rà soát public access và role liên tài khoản; bảo vệ metadata service; quản lý secret tập trung.

**Bảo vệ chuỗi cung ứng:** giới hạn quyền ghi repository và pipeline; yêu cầu review cho thay đổi nhạy cảm; kiểm soát nguồn artifact; quét dependency và image; tách quyền build khỏi quyền deploy; tránh đưa secret dài hạn vào log hoặc mã nguồn.

**Tăng khả năng phát hiện:** ghi nhận truy cập dữ liệu nhạy cảm, thay đổi quyền, tạo URL chia sẻ, export lớn và truy cập bất thường; tập trung log có kiểm soát; đặt cảnh báo theo hành vi; kiểm tra khả năng truy vết từ sự kiện tới danh tính và tài sản.

## 8. Ví dụ thực hành: rà soát một chức năng tải báo cáo

Giả sử ứng dụng có chức năng tải báo cáo giao dịch dưới dạng CSV. Thay vì chỉ kiểm tra URL tải xuống, hãy lần theo toàn bộ quá trình:

| Bước | Thành phần | Điều cần xác minh |
|---|---|---|
| 1 | Người dùng và phiên đăng nhập | Danh tính đã xác thực, phiên còn hiệu lực và đúng tenant |
| 2 | API yêu cầu báo cáo | Kiểm tra quyền tạo báo cáo và phạm vi dữ liệu |
| 3 | Dịch vụ báo cáo | Truy vấn có giới hạn tenant, thời gian và số lượng bản ghi |
| 4 | Hàng đợi và worker | Danh tính worker có quyền tối thiểu; thông điệp không chứa bí mật không cần thiết |
| 5 | Object storage | Tệp được lưu riêng tư, có thời hạn lưu và quyền đọc giới hạn |
| 6 | URL tải xuống | Chỉ cấp cho đúng người nhận, đúng tệp, thời hạn ngắn và thao tác chỉ đọc |
| 7 | Log và audit | Không ghi nội dung CSV hoặc token; có thể truy vết người tạo và người tải |
| 8 | Dọn dẹp | Tệp tạm và bản sao được xóa theo chính sách |

Một số tình huống cần kiểm thử có phạm vi được phê duyệt:

- Người dùng A thử yêu cầu báo cáo thuộc tenant B.
- Người dùng không có quyền export thử gọi trực tiếp API thay vì dùng giao diện.
- URL tải xuống hết hạn hoặc bị thu hồi vẫn còn sử dụng được hay không.
- Một người dùng có thể tải lại báo cáo của người khác bằng cách thay mã tệp hay không.
- Báo cáo có chứa trường dữ liệu vượt quá nhu cầu nghiệp vụ hay không.
- Log, trace và hệ thống hỗ trợ có lưu nội dung báo cáo hoặc token hay không.
- Worker có thể đọc bucket hoặc database ngoài phạm vi xử lý báo cáo hay không.

Chỉ thực hiện kiểm thử trên môi trường và dữ liệu đã được cho phép. Dùng tài khoản và dữ liệu thử nghiệm để xác minh quyền, ghi lại bằng chứng tối thiểu và tránh xuất dữ liệu thật không cần thiết.

## 9. Mẫu sổ đăng ký điểm truy cập dữ liệu

Có thể dùng bảng sau để theo dõi các điểm truy cập. Mỗi dòng nên đại diện cho một thao tác hoặc một đường truy cập cụ thể; tránh gộp toàn bộ API hoặc toàn bộ bucket vào một dòng nếu chúng có quyền khác nhau.

| Trường | Ví dụ nội dung |
|---|---|
| Access point ID | AP-REPORT-01 |
| Tài sản đích | Dịch vụ báo cáo và bucket báo cáo |
| Điểm vào | API tạo báo cáo |
| Thao tác | Đọc giao dịch trong phạm vi tenant và tạo CSV |
| Tác nhân | Người dùng đã đăng nhập |
| Danh tính thực thi | Người dùng; worker dùng workload identity |
| Dữ liệu | Mã giao dịch, thời gian, số tiền |
| Ranh giới tin cậy | Client → API; worker → object storage |
| Kiểm soát hiện tại | Xác thực, kiểm tra tenant, URL ký có hạn, audit log |
| Phơi bày | API công khai; bucket riêng tư |
| Chủ sở hữu | Nhóm ứng dụng |
| Bằng chứng và ngày rà soát | Test quyền, policy storage, log audit; ngày xác minh |
| Rủi ro và hành động | Ví dụ: giới hạn số bản ghi, rút ngắn thời hạn URL |

Một bản ghi minh họa ở dạng YAML:

~~~yaml
access_point_id: AP-REPORT-01
asset: customer-report-service
entry_point:
  type: https_api
  operation: create_report
actor:
  type: authenticated_user
data:
  classification: confidential
  categories:
    - transaction_id
    - transaction_timestamp
    - amount
destination:
  type: private_object_storage
identity:
  request_identity: end_user
  processing_identity: workload_identity
trust_boundaries:
  - client_to_api
  - worker_to_object_storage
controls:
  - tenant_authorization
  - private_storage
  - short_lived_download_url
  - audit_event
owner: application-team
review:
  status: needs_verification
  evidence: []
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Khi dùng trong dự án thật, hãy thay bằng tên tài sản, danh tính, chủ sở hữu và bằng chứng đã xác minh.

## 10. Duy trì bản đồ bề mặt tấn công

Bề mặt tấn công thay đổi liên tục. Một lần kiểm kê chỉ phản ánh trạng thái tại thời điểm thực hiện. Cần cập nhật khi:

- Thêm hoặc bỏ endpoint, chức năng, domain, cổng mạng hoặc tích hợp.
- Tạo tài khoản cloud, role, service account, bucket, database hoặc workload mới.
- Thay đổi quyền, chính sách truy cập, cấu hình public access hoặc cơ chế xác thực.
- Thêm dependency, package, image, pipeline, runner hoặc nhà cung cấp.
- Di chuyển dữ liệu, tạo bản sao, thay đổi nơi lưu log hoặc backup.
- Thay đổi tenant, mô hình dữ liệu hoặc ranh giới giữa các môi trường.

Nên kết hợp kiểm kê tự động với xác minh của chủ sở hữu. Công cụ có thể phát hiện tài nguyên cloud, DNS, endpoint, dependency và quyền; nhóm vận hành cần xác nhận mục đích, dữ liệu, luồng nghiệp vụ và mức độ cần thiết. Mỗi phát hiện nên có nguồn, thời điểm, người chịu trách nhiệm và trạng thái xử lý.

Các chỉ số có thể theo dõi gồm:

- Tỷ lệ tài sản quan trọng có chủ sở hữu và phân loại dữ liệu.
- Tỷ lệ điểm truy cập dữ liệu có kiểm soát quyền được xác minh.
- Số endpoint, tài khoản và tài nguyên công khai không có lý do nghiệp vụ.
- Số danh tính có quyền rộng hoặc credential không rõ chủ sở hữu.
- Thời gian xử lý phát hiện có mức ưu tiên cao.
- Tỷ lệ thay đổi hạ tầng và pipeline được phản ánh vào bản đồ.
- Tỷ lệ luồng dữ liệu nhạy cảm có log kiểm toán và thời hạn lưu trữ phù hợp.

Chỉ số cần gắn với hành động. Ví dụ, số endpoint công khai giảm không tự chứng minh hệ thống an toàn hơn nếu các endpoint còn lại vẫn trả dữ liệu vượt quyền. Hãy đo cả mức bao phủ kiểm soát và kết quả kiểm thử quyền.

## 11. Những sai lầm thường gặp

**Chỉ quét cổng mạng.** Cách này bỏ sót API, chức năng export, quyền cloud, danh tính liên kết, log và pipeline. Cần kết hợp kiểm kê hạ tầng với phân tích luồng dữ liệu và quyền.

**Chỉ nhìn vào đường truy cập công khai.** Tài khoản nội bộ, workload và nhà cung cấp cũng có thể đọc dữ liệu. Hãy xem xét cả đường truy cập từ bên trong và giữa các hệ thống.

**Coi đăng nhập thành công là đủ.** Xác thực xác định danh tính; phân quyền xác định danh tính đó được làm gì trên tài nguyên nào. Cần kiểm tra quyền ở từng đối tượng và từng thao tác.

**Bỏ qua bản sao dữ liệu.** Export, backup, cache, log và data warehouse có thể có chính sách yếu hơn nơi lưu trữ chính. Theo dõi dữ liệu tới mọi đích và bản sao.

**Không ghi nhận danh tính thực thi.** Một request của người dùng có thể được worker xử lý bằng service account có quyền rộng. Cần phân biệt người khởi tạo, danh tính thực thi và danh tính sở hữu tài nguyên.

**Coi sơ đồ kiến trúc là bằng chứng cấu hình.** Sơ đồ cho biết thiết kế dự kiến; policy, cấu hình đang chạy và kiểm thử mới cho biết trạng thái thực tế. Ghi rõ nguồn và ngày xác minh.

**Không cập nhật sau thay đổi.** Một endpoint mới hoặc quyền mới có thể tạo đường truy cập dữ liệu chưa được rà soát. Đưa kiểm tra bề mặt tấn công vào quy trình thiết kế, review và triển khai.

## 12. Quy trình rà soát có thể áp dụng

Một vòng rà soát cơ bản có thể thực hiện theo trình tự:

1. Chốt hệ thống, môi trường, dữ liệu và phạm vi kiểm tra.
2. Thu thập danh mục tài sản từ cloud, DNS, repository, cấu hình triển khai và chủ sở hữu hệ thống.
3. Liệt kê các điểm vào và thao tác có thể đọc, ghi, xuất hoặc chuyển dữ liệu.
4. Gắn mỗi điểm với tác nhân, danh tính, quyền, giao thức, tài sản đích và dữ liệu liên quan.
5. Vẽ luồng dữ liệu, đánh dấu ranh giới tin cậy, bản sao và hệ thống bên thứ ba.
6. Ghép các điểm thành đường tấn công có thể dẫn tới dữ liệu hoặc quyền quan trọng.
7. Xác minh kiểm soát bằng cấu hình và kiểm thử có phạm vi được phê duyệt.
8. Xếp ưu tiên, chỉ định chủ sở hữu, thời hạn và biện pháp khắc phục.
9. Kiểm tra lại sau khi sửa và cập nhật bản đồ vào quy trình thay đổi.

Kết quả tối thiểu của một vòng rà soát nên gồm danh mục tài sản, danh sách điểm truy cập dữ liệu, sơ đồ luồng và ranh giới tin cậy, các đường tấn công đáng chú ý, bảng rủi ro có chủ sở hữu và bằng chứng xác minh. Những kết quả này giúp nhóm phát triển, bảo mật, hạ tầng và vận hành cùng nhìn vào một mô hình thống nhất.

## Kết luận

Muốn giảm bề mặt tấn công, trước hết phải biết dữ liệu và quyền có thể được tiếp cận từ đâu. Hãy kiểm kê tài sản, tìm mọi điểm vào và điểm đọc/ghi/xuất dữ liệu, theo dõi luồng qua các ranh giới tin cậy, rồi ghép chúng thành những đường tấn công có thể xảy ra. Khi bản đồ được cập nhật cùng thay đổi của ứng dụng, cloud, danh tính, mạng và chuỗi cung ứng, tổ chức có thể ưu tiên đúng nơi cần gia cố, kiểm thử trong phạm vi rõ ràng và phát hiện sớm các đường truy cập mới.
