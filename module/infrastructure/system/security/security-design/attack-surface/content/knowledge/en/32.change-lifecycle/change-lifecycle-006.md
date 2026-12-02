# New cloud resource review

## Mục tiêu bài học

Mỗi tài nguyên cloud mới có thể tạo thêm một điểm vào, một danh tính, một luồng dữ liệu hoặc một đường kết nối tới hệ thống hiện hữu. Một bucket lưu trữ được mở công khai, một cơ sở dữ liệu có địa chỉ Internet, một service account có quyền quá rộng hoặc một cổng quản trị mới đều có thể làm tăng bề mặt tấn công ngay khi được tạo.

Sau bài học, người học có thể:

- Xác định thời điểm và nguồn phát sinh yêu cầu tạo tài nguyên cloud mới.
- Thu thập thông tin cần thiết để đánh giá tài sản, dữ liệu, danh tính, mạng và khả năng quan sát.
- Thực hiện rà soát trước triển khai và xác minh lại sau triển khai.
- Phát hiện cấu hình làm tăng bề mặt tấn công, xử lý ngoại lệ và theo dõi thay đổi cấu hình theo vòng đời tài nguyên.

## 1. Vì sao cần rà soát tài nguyên cloud mới?

Cloud cho phép tạo máy ảo, mạng, cơ sở dữ liệu, kho lưu trữ, hàm serverless, hàng đợi, cụm container và dịch vụ quản lý chỉ bằng một thay đổi cấu hình hoặc một lời gọi API. Tốc độ này giúp đội phát triển triển khai nhanh, nhưng cũng khiến tài nguyên có thể xuất hiện trước khi đội bảo mật biết đến.

Một tài nguyên mới không chỉ là một đối tượng trong tài khoản cloud. Nó có thể:

- Mở thêm điểm truy cập từ Internet hoặc từ mạng nội bộ.
- Tạo danh tính máy, role, key hoặc token có quyền gọi các dịch vụ khác.
- Lưu trữ dữ liệu nhạy cảm hoặc nhận dữ liệu từ hệ thống khác.
- Tạo kết nối giữa các vùng mạng, tài khoản, project hoặc môi trường.
- Làm phát sinh endpoint quản trị, API, cổng mạng và dịch vụ dùng chung.
- Tạo thêm log, bản sao, snapshot hoặc bản sao lưu cần được bảo vệ.

Rà soát tài nguyên cloud mới là hoạt động kiểm tra có kiểm soát trước và sau khi tạo tài nguyên để xác nhận mục đích, chủ sở hữu, phạm vi truy cập, cấu hình bảo mật và cách giám sát. Mục tiêu là phát hiện sớm cấu hình nguy hiểm khi chi phí sửa đổi còn thấp, đồng thời giữ cho danh mục tài sản và sơ đồ bề mặt tấn công luôn chính xác.

Rà soát cần áp dụng cho cả tài nguyên được tạo bằng Infrastructure as Code (IaC), pipeline CI/CD, API, giao diện quản trị và thao tác thủ công. Nếu chỉ theo dõi pipeline, tài nguyên tạo trực tiếp trên console có thể bị bỏ sót.

## 2. Xác định tài nguyên nào cần được rà soát

Một sự kiện tạo mới có thể đến từ nhiều nguồn: yêu cầu thay đổi, pull request IaC, pipeline triển khai, sự kiện audit của cloud provider, hệ thống quản lý cấu hình hoặc phát hiện từ công cụ kiểm kê. Nên kết hợp nguồn khai báo trước triển khai với nguồn sự kiện thực tế sau triển khai.

Các nhóm tài nguyên thường cần rà soát gồm:

| Nhóm tài nguyên | Ví dụ | Bề mặt tấn công cần chú ý |
|---|---|---|
| Tính toán | Máy ảo, node pool, container service, serverless function | Hệ điều hành và runtime, cổng mở, quyền của workload, metadata service, khả năng truy cập Internet |
| Mạng | VPC/VNet, subnet, route, firewall rule, load balancer, public IP | Đường vào và đường đi ra, phân đoạn mạng, định tuyến giữa môi trường, cổng quản trị, địa chỉ công khai |
| Lưu trữ | Object storage, file share, volume, snapshot, backup | Quyền công khai, quyền chia sẻ, mã hóa, lưu giữ, truy cập liên tài khoản và dữ liệu nhạy cảm |
| Dữ liệu | Cơ sở dữ liệu, data warehouse, cache, search service | Endpoint, xác thực, quyền đọc ghi, mã hóa, sao lưu, truy cập từ workload và quản trị viên |
| Danh tính | User, group, role, service account, workload identity, access key | Quyền quá rộng, trust policy, quyền giả mạo role, credential dài hạn và khả năng leo thang đặc quyền |
| Tích hợp và điều phối | Queue, topic, event bus, API gateway, workflow | Ai được gửi hoặc nhận thông điệp, xác thực giữa dịch vụ, dữ liệu trong payload, endpoint và quyền kích hoạt |
| Bảo mật và quản trị | KMS key, secret store, logging workspace, security service | Quyền sử dụng khóa, quyền đọc secret, phạm vi log, khả năng sửa hoặc xóa bằng chứng |

Không phải mọi thay đổi đều có cùng mức rủi ro. Tạo một subnet riêng cho môi trường thử nghiệm có thể cần mức rà soát khác với tạo một database chứa dữ liệu khách hàng và mở kết nối từ Internet. Tuy vậy, mọi tài nguyên mới vẫn cần được nhận diện, gắn chủ sở hữu và ghi vào danh mục tài sản.

## 3. Thu thập ngữ cảnh trước khi đánh giá

Không thể đánh giá một tài nguyên chỉ từ tên hoặc loại dịch vụ. Người rà soát cần hiểu vai trò của tài nguyên trong kiến trúc và dữ liệu mà nó xử lý. Hồ sơ yêu cầu nên có các thông tin sau:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Định danh và vị trí | Tài nguyên nằm trong tổ chức, cloud account, subscription hoặc project nào? Ở region và môi trường nào? |
| Mục đích | Tài nguyên phục vụ dịch vụ, quy trình hoặc workload nào? Vì sao cần tạo mới? |
| Chủ sở hữu | Đội nào chịu trách nhiệm kỹ thuật, vận hành và xử lý sự cố? Ai là người phê duyệt nghiệp vụ? |
| Phân loại dữ liệu | Tài nguyên lưu, xử lý hoặc truyền dữ liệu công khai, nội bộ, nhạy cảm hay dữ liệu được quản lý theo yêu cầu pháp lý nào? |
| Kết nối | Nguồn nào được kết nối tới tài nguyên? Tài nguyên cần gọi tới đích nào? Có đường truy cập từ Internet không? |
| Danh tính | Workload hoặc người dùng nào cần truy cập? Quyền tối thiểu là gì? Credential được cấp và luân chuyển ra sao? |
| Vòng đời | Khi nào tài nguyên được tạo, thay đổi, rà soát lại và ngừng sử dụng? Có tự động mở rộng hoặc tạo bản sao không? |

Nếu thiếu chủ sở hữu, mục đích hoặc phân loại dữ liệu, người rà soát không thể xác định đầy đủ tác động. Yêu cầu cần được bổ sung trước khi đưa tài nguyên vào môi trường có dữ liệu hoặc kết nối quan trọng. Với tài nguyên thử nghiệm tạm thời, vẫn cần chủ sở hữu và thời hạn xóa.

## 4. Các vùng cần kiểm tra

### 4.1. Danh tính và quyền truy cập

Kiểm tra danh tính con người và danh tính workload. Xác định ai có thể tạo, đọc, sửa, xóa hoặc chia sẻ tài nguyên; role nào được gắn vào workload; trust policy cho phép ai đảm nhận role; và quyền nào cho phép tạo thêm danh tính hoặc cấp quyền mới.

Ưu tiên quyền tối thiểu theo tác vụ và tài nguyên. Tránh gắn role quản trị toàn tài khoản cho workload chỉ cần đọc một vùng lưu trữ. Không nhúng access key dài hạn vào image, mã nguồn hoặc biến môi trường không được bảo vệ. Với workload identity, kiểm tra điều kiện ràng buộc theo service account, namespace, project hoặc audience để danh tính không bị workload khác sử dụng.

### 4.2. Mạng và khả năng tiếp cận

Xác định tài nguyên có public IP, public endpoint hoặc load balancer hướng Internet hay không. Kiểm tra firewall rule, security group, network ACL, route table, peering, private endpoint và kết nối VPN. Với cổng quản trị, chỉ cho phép nguồn quản trị đã xác định và có cơ chế xác thực phù hợp.

Kiểm tra cả chiều vào và chiều ra. Một workload không có public IP vẫn có thể truy cập dịch vụ nhạy cảm qua route nội bộ hoặc có thể gửi dữ liệu ra ngoài qua egress rộng. Đánh giá luồng giữa production và development, giữa các tài khoản và giữa các region. Không dùng nhãn “private subnet” làm bằng chứng duy nhất rằng tài nguyên không thể bị tiếp cận.

### 4.3. Dữ liệu và lưu trữ

Xác định dữ liệu được ghi vào tài nguyên, nguồn dữ liệu, người tiêu thụ và thời gian lưu giữ. Kiểm tra quyền truy cập công khai, quyền chia sẻ liên tài khoản, mã hóa khi truyền và khi lưu, quản lý khóa, snapshot, backup và bản sao dữ liệu.

Với object storage, cần kiểm tra public access block, bucket policy, access point, ACL còn hiệu lực và quyền từ danh tính khác. Với database, kiểm tra endpoint, cơ chế xác thực, quyền theo schema hoặc bảng, mã hóa, sao lưu và khả năng khôi phục. Với log hoặc queue, kiểm tra dữ liệu nhạy cảm có thể xuất hiện trong nội dung thông điệp hoặc trường log hay không.

### 4.4. Cấu hình nền và chuỗi triển khai

Kiểm tra image, phiên bản runtime, cấu hình mã hóa, chế độ debug, cổng mặc định, tài khoản quản trị, chính sách cập nhật và thành phần mở rộng. Với container hoặc serverless, kiểm tra quyền thực thi, package phụ thuộc, biến cấu hình và secret được tham chiếu.

Đối chiếu thay đổi IaC với baseline và policy-as-code của tổ chức. Xác định cấu hình nào được tạo từ module dùng chung, cấu hình nào bị ghi đè và ai có thể sửa sau khi triển khai. Một module đã được phê duyệt vẫn có thể tạo cấu hình không an toàn nếu tham số đầu vào cho phép mở quyền quá rộng.

### 4.5. Log, giám sát và khả năng ứng phó

Xác nhận sự kiện quản trị và truy cập cần thiết được ghi lại, log được gửi tới nơi tập trung và quyền xóa hoặc sửa log được giới hạn. Kiểm tra cảnh báo cho các sự kiện như mở quyền công khai, thay đổi firewall, cấp role đặc quyền, tắt mã hóa hoặc ngừng thu thập log.

Đảm bảo đội vận hành biết tài nguyên mới tồn tại và có hướng dẫn xử lý sự cố. Tài nguyên quan trọng cần có chủ sở hữu trực, quy trình sao lưu và khôi phục, cùng cách cô lập khi phát hiện xâm nhập.

## 5. Quy trình rà soát trước và sau triển khai

Một quy trình thực tế có thể gồm các bước sau:

1. **Nhận yêu cầu hoặc sự kiện tạo mới.** Thu thập thay đổi IaC, thông tin yêu cầu, người khởi tạo, tài khoản cloud, loại tài nguyên và thời điểm dự kiến.
2. **Đối chiếu kiến trúc và danh mục tài sản.** Xác định dịch vụ liên quan, dữ liệu, môi trường, chủ sở hữu và các phụ thuộc mới.
3. **Đánh giá bề mặt tấn công.** Kiểm tra danh tính, mạng, dữ liệu, cấu hình nền, quyền quản trị và luồng kết nối.
4. **Áp dụng kiểm soát tự động.** Chạy kiểm tra IaC, policy-as-code, secret scanning và quy tắc baseline. Chuyển phát hiện nghiêm trọng tới người có trách nhiệm.
5. **Quyết định triển khai.** Cho phép khi các điều kiện bắt buộc đạt; yêu cầu sửa cấu hình khi có lỗi; hoặc xử lý ngoại lệ có chủ sở hữu, phạm vi và thời hạn.
6. **Xác minh trạng thái thực tế.** Sau khi tạo, đọc cấu hình từ cloud control plane và so sánh với thay đổi đã duyệt. Xác nhận không có khác biệt ngoài dự kiến.
7. **Ghi nhận và giám sát.** Cập nhật inventory, sơ đồ luồng dữ liệu, chủ sở hữu, cảnh báo và lịch rà soát. Theo dõi drift trong suốt vòng đời.

Luồng quyết định có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Nhận yêu cầu hoặc sự kiện tạo tài nguyên] --> B[Thu thập metadata và thay đổi cấu hình]
    B --> C[Đánh giá tài sản, dữ liệu, danh tính và mạng]
    C --> D{Đạt baseline và chính sách?}
    D -->|Có| E[Cho phép triển khai]
    D -->|Không| F[Sửa cấu hình hoặc lập ngoại lệ]
    F --> G{Ngoại lệ được phê duyệt?}
    G -->|Không| H[Tạm dừng hoặc từ chối triển khai]
    G -->|Có| E
    E --> I[Xác minh cấu hình thực tế]
    I --> J[Cập nhật inventory và giám sát drift]
```

Rà soát trước triển khai giúp chặn lỗi trước khi tạo tài nguyên. Rà soát sau triển khai xác nhận trạng thái thực tế, vì cấu hình có thể khác do tham số runtime, quyền kế thừa, mặc định của dịch vụ hoặc thay đổi được thực hiện ngoài pipeline.

## 6. Ưu tiên theo mức độ rủi ro

Khi số lượng yêu cầu lớn, hãy ưu tiên theo khả năng tài nguyên tạo ra đường tấn công và tác động tới hệ thống. Có thể xem xét các yếu tố:

- **Mức phơi bày:** public endpoint, public IP, kết nối từ mạng không tin cậy hoặc khả năng chia sẻ liên tài khoản.
- **Độ nhạy của dữ liệu:** dữ liệu khách hàng, thông tin xác thực, dữ liệu tài chính hoặc dữ liệu có yêu cầu bảo vệ đặc biệt.
- **Quyền của danh tính:** role quản trị, quyền tạo role, quyền đọc secret, quyền sửa policy hoặc quyền truy cập nhiều tài khoản.
- **Mức quan trọng của dịch vụ:** ảnh hưởng đến xác thực, thanh toán, lưu trữ dữ liệu cốt lõi hoặc hoạt động sản xuất.
- **Khả năng quan sát:** có log, cảnh báo và chủ sở hữu trực hay không.
- **Khả năng lan truyền:** tài nguyên có thể kết nối sang nhiều workload, vùng mạng hoặc môi trường khác hay không.

Ví dụ, một bucket chứa dữ liệu công khai trong môi trường thử nghiệm có thể có mức rủi ro thấp nếu được cấu hình đúng. Một bucket chứa bản sao dữ liệu khách hàng và có policy cho phép mọi principal đọc sẽ cần được xử lý ngay. Mức ưu tiên cần dựa trên cấu hình và ngữ cảnh thực tế, không chỉ dựa trên tên dịch vụ.

## 7. Ví dụ thực tế: tạo cơ sở dữ liệu mới

Một đội sản phẩm yêu cầu tạo database managed mới để lưu thông tin đơn hàng. Database nằm trong production và được ứng dụng backend truy cập. Người yêu cầu đề xuất bật public endpoint để thuận tiện cho việc kiểm thử từ máy cá nhân.

Người rà soát xác định dữ liệu đơn hàng có thông tin khách hàng và database chỉ cần được truy cập từ backend trong mạng ứng dụng. Phương án được điều chỉnh như sau:

1. Database đặt trong private subnet và tắt public endpoint.
2. Security group chỉ cho phép kết nối từ security group của backend trên cổng database cần thiết.
3. Ứng dụng dùng danh tính workload riêng, chỉ có quyền cần thiết trên database; không dùng tài khoản quản trị cho truy vấn thông thường.
4. Bật mã hóa khi lưu và khi truyền; khóa mã hóa do dịch vụ quản lý khóa kiểm soát với quyền sử dụng giới hạn.
5. Bật audit log phù hợp, chuyển log tới vùng lưu trữ tập trung và cảnh báo thay đổi cấu hình truy cập.
6. Thiết lập backup, thời gian lưu giữ và kiểm tra khả năng khôi phục theo yêu cầu dịch vụ.

Sau khi triển khai, đội rà soát đọc lại cấu hình database, security group và danh tính từ control plane. Họ kiểm tra kết nối từ backend được phép, thử kết nối từ một nguồn không được phép, xác nhận public endpoint không hoạt động và kiểm tra log được gửi tới nơi tập trung. Kết quả được liên kết với yêu cầu thay đổi và hồ sơ tài sản.

Nếu đội sản phẩm vẫn cần truy cập để kiểm thử, họ có thể dùng VPN hoặc môi trường phát triển riêng với dữ liệu phù hợp. Việc mở database production ra Internet không được xem là giải pháp mặc định cho sự thuận tiện.

## 8. Xử lý ngoại lệ và cấu hình không đạt

Không phải mọi yêu cầu đều có thể đáp ứng ngay baseline. Một dịch vụ cũ có thể cần cổng đặc biệt hoặc một tích hợp đối tác có thể yêu cầu kết nối từ dải địa chỉ cụ thể. Khi đó, hồ sơ ngoại lệ cần nêu:

- Tài nguyên, tài khoản, môi trường và cấu hình cụ thể được ngoại lệ.
- Lý do nghiệp vụ và lý do kỹ thuật khiến yêu cầu baseline chưa thể đáp ứng.
- Đường tấn công hoặc tác động có thể phát sinh.
- Biện pháp giảm thiểu bổ sung, phạm vi và cách kiểm thử.
- Chủ sở hữu tài nguyên, người phê duyệt rủi ro và ngày hết hạn.
- Điều kiện đóng ngoại lệ và kế hoạch chuyển về baseline.

Ngoại lệ cần được giới hạn theo tài nguyên, cổng, nguồn, đích và thời gian. Tránh tạo ngoại lệ rộng cho toàn bộ tài khoản hoặc project khi chỉ một workload cần quyền đặc biệt. Khi hết hạn, hệ thống phải nhắc người phụ trách rà soát, gia hạn có phê duyệt hoặc tự động thu hồi nếu quy trình cho phép.

Nếu cấu hình tạo ra rủi ro nghiêm trọng, chẳng hạn database chứa dữ liệu nhạy cảm có thể truy cập công khai, cần tạm dừng triển khai hoặc cô lập tài nguyên cho tới khi vấn đề được xử lý. Quyết định tiếp tục phải do người có thẩm quyền chấp nhận rủi ro theo quy trình của tổ chức.

## 9. Theo dõi drift và vòng đời tài nguyên

Rà soát lúc tạo mới chỉ là điểm bắt đầu. Cấu hình có thể thay đổi khi đội vận hành thêm rule, mở rộng workload, thay role, bật tích hợp, khôi phục backup hoặc di chuyển region. Đây là **configuration drift**: trạng thái thực tế khác với trạng thái đã duyệt hoặc baseline mong đợi.

Để phát hiện drift:

- Lưu cấu hình mong đợi trong IaC hoặc hệ thống quản lý cấu hình có kiểm soát phiên bản.
- Thu thập sự kiện thay đổi từ cloud audit log và liên kết với người hoặc workload khởi tạo.
- Định kỳ đối chiếu trạng thái thực tế với baseline, policy và inventory.
- Cảnh báo thay đổi có thể mở rộng quyền, công khai endpoint, tắt mã hóa hoặc làm mất log.
- Gắn phát hiện drift với chủ sở hữu và thời hạn xử lý; xác minh lại sau khi sửa.

Khi tài nguyên không còn cần thiết, cần thu hồi quyền và credential liên quan, xóa hoặc lưu trữ dữ liệu theo chính sách, xử lý snapshot và backup, gỡ DNS hoặc route, thu hồi public IP và cập nhật inventory. Một tài nguyên đã dừng workload nhưng vẫn còn endpoint, key hoặc bản sao dữ liệu có thể tiếp tục tạo rủi ro.

## 10. Hồ sơ rà soát minh họa

Mẫu dưới đây cho thấy các trường thông tin nên lưu. Tên trường và trạng thái cần điều chỉnh theo hệ thống quản lý thay đổi của tổ chức.

```yaml
change_id: CHG-2026-0318
resource_id: orders-db-prod
resource_type: managed_database
cloud_scope:
  account: production-account
  region: ap-southeast-1
  environment: production
purpose: "Lưu trữ dữ liệu đơn hàng"
data_classification: "Confidential"
owner: "Orders platform team"
review:
  identity: "Workload identity riêng, quyền truy cập theo database"
  network: "Private endpoint; chỉ backend security group được phép"
  data_protection: "Mã hóa khi lưu và truyền; backup được bật"
  logging: "Audit log gửi tới logging workspace tập trung"
  validation: "Đã thử kết nối được phép và kết nối bị từ chối"
decision: "Approved"
reviewer: "Cloud security"
evidence:
  - "iac-review-0318"
  - "runtime-config-check-0318"
  - "connectivity-test-0318"
next_review: "2027-02-28"
```

Không đưa mật khẩu, token, private key hoặc dữ liệu khách hàng vào hồ sơ. Dùng định danh tài nguyên và liên kết tới hệ thống bằng chứng có kiểm soát quyền truy cập. Cần giữ lại phiên bản cấu hình hoặc mã thay đổi đã được duyệt để có thể tái dựng quyết định khi điều tra sự cố.

## 11. Checklist rà soát

Trước khi cho phép tài nguyên mới đi vào vận hành, hãy xác nhận:

- [ ] Có yêu cầu hoặc sự kiện tạo mới được ghi nhận và truy vết được người khởi tạo.
- [ ] Tài nguyên có định danh, mục đích, cloud scope, môi trường và chủ sở hữu.
- [ ] Dữ liệu được phân loại; nguồn, đích và luồng dữ liệu đã được xác định.
- [ ] Danh tính người dùng và workload có quyền tối thiểu; trust policy và credential được kiểm tra.
- [ ] Public endpoint, public IP, firewall rule, route và egress đã được rà soát.
- [ ] Quyền truy cập dữ liệu, mã hóa, khóa, snapshot và backup phù hợp.
- [ ] Image, runtime, secret, cấu hình nền và thay đổi IaC đáp ứng baseline.
- [ ] Audit log, cảnh báo và quy trình ứng phó đã hoạt động.
- [ ] Kiểm tra sau triển khai xác nhận trạng thái thực tế khớp với cấu hình đã duyệt.
- [ ] Ngoại lệ có phạm vi, biện pháp giảm thiểu, người phê duyệt và ngày hết hạn.
- [ ] Inventory, sơ đồ kết nối và lịch rà soát được cập nhật.
- [ ] Có cơ chế phát hiện drift và quy trình thu hồi tài nguyên khi hết vòng đời.

## 12. Kết luận

Rà soát tài nguyên cloud mới giúp tổ chức kiểm soát các điểm vào, danh tính, luồng dữ liệu và kết nối phát sinh khi hạ tầng thay đổi. Một quy trình tốt kết hợp kiểm tra trước triển khai, xác minh cấu hình thực tế sau triển khai và giám sát drift trong suốt vòng đời. Mỗi tài nguyên cần có mục đích, chủ sở hữu, phạm vi truy cập, biện pháp bảo vệ và bằng chứng kiểm tra để bề mặt tấn công luôn được nhận diện và quản lý.
