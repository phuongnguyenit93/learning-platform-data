# Từ tạo mới đến cập nhật, thay thế và gỡ bỏ

Một dịch vụ trong môi trường production có vòng đời dài hơn một lần triển khai. Ban đầu, đội phát triển tạo tài nguyên chạy, cấu hình mạng và quyền truy cập, đưa artifact lên môi trường đích rồi xác minh dịch vụ có thể phục vụ người dùng. Sau đó, dịch vụ liên tục nhận bản cập nhật, thay đổi cấu hình hoặc hạ tầng, có thể phải thay thế một thành phần đang chạy và cuối cùng được ngừng sử dụng, tháo gỡ an toàn.

Quản lý đầy đủ vòng đời này là một phần cốt lõi của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. Mỗi thay đổi cần được liên kết với artifact, cấu hình, môi trường đích, trạng thái sức khỏe, chính sách lưu lượng và bằng chứng xác minh sau phát hành. Mục tiêu là đưa hệ thống từ trạng thái hiện tại đến trạng thái mong muốn theo cách có thể lặp lại, quan sát và khôi phục khi cần.

## 1. Vòng đời của một dịch vụ triển khai

Vòng đời triển khai mô tả các trạng thái mà một dịch vụ và những tài nguyên hỗ trợ nó đi qua. Một vòng đời điển hình gồm:

1. **Chuẩn bị:** xác định nhu cầu, chủ sở hữu, hợp đồng dịch vụ, phụ thuộc, yêu cầu bảo mật và mục tiêu vận hành.
2. **Tạo mới:** cấp tài nguyên, danh tính, mạng, lưu trữ và môi trường chạy.
3. **Cấu hình:** đưa cấu hình môi trường, secret, chính sách truy cập và tham số vận hành vào đúng nơi.
4. **Triển khai:** cài đặt artifact, khởi động tiến trình hoặc workload và kết nối các dependency.
5. **Xác minh, đưa vào phục vụ:** kiểm tra sức khỏe, chạy smoke test và mở traffic theo chính sách.
6. **Vận hành:** theo dõi, sao lưu, vá lỗi, mở rộng và xử lý sự cố.
7. **Cập nhật hoặc thay thế:** thay đổi artifact, cấu hình hoặc tài nguyên, đồng thời duy trì tính tương thích và khả năng phục hồi.
8. **Gỡ bỏ:** ngừng nhận traffic, xử lý dữ liệu, thu hồi quyền và tài nguyên, lưu bằng chứng cần thiết.

Các giai đoạn có thể lặp lại. Một dịch vụ đã vận hành nhiều năm có thể trải qua hàng chục lần cập nhật và thay thế trước khi bị gỡ bỏ.

~~~mermaid
flowchart TD
    A[Chuẩn bị yêu cầu và thiết kế] --> B[Tạo tài nguyên]
    B --> C[Cấu hình môi trường]
    C --> D[Triển khai artifact]
    D --> E[Health check và smoke test]
    E --> F{Đạt điều kiện phục vụ?}
    F -->|Chưa đạt| G[Điều tra hoặc rollback]
    G --> D
    F -->|Đạt| H[Vận hành và quan sát]
    H --> I{Có thay đổi?}
    I -->|Cập nhật| J[Update]
    I -->|Thay tài nguyên| K[Replace]
    J --> E
    K --> E
    I -->|Ngừng dịch vụ| L[Decommission]
    L --> M[Thu hồi tài nguyên và xác minh]
~~~

Cần phân biệt vòng đời dịch vụ với vòng đời của một phiên bản ứng dụng. Dịch vụ có thể tồn tại lâu dài trong khi artifact được thay đổi nhiều lần. Một lần cập nhật image không nhất thiết tạo dịch vụ mới; ngược lại, thay một cơ sở dữ liệu, subnet hoặc cụm máy có thể là thay đổi lớn dù mã ứng dụng không đổi.

## 2. Xác định trạng thái mong muốn trước khi tạo mới

Trước khi cấp tài nguyên, nhóm triển khai cần mô tả rõ dịch vụ phải làm gì và điều kiện nào chứng minh dịch vụ đã sẵn sàng. Nếu chỉ bắt đầu bằng việc tạo một máy ảo hoặc một container, nhóm có thể bỏ sót các yếu tố khiến dịch vụ không thể vận hành an toàn.

### Những câu hỏi cần trả lời

- **Mục đích và chủ sở hữu:** dịch vụ phục vụ năng lực nghiệp vụ nào? Nhóm nào chịu trách nhiệm vận hành và xử lý cảnh báo?
- **Giao diện:** client gọi qua HTTP, gRPC, message queue hay giao thức khác? Hợp đồng API và timeout là gì?
- **Môi trường:** dịch vụ chạy ở development, staging hay production? Có yêu cầu vùng địa lý hoặc phân tách mạng không?
- **Tải và khả năng mở rộng:** lưu lượng dự kiến, mức tăng trưởng, giới hạn CPU/bộ nhớ, số kết nối và dung lượng dữ liệu là bao nhiêu?
- **Tính sẵn sàng:** SLO, thời gian phục hồi, điểm khôi phục dữ liệu và hành vi khi dependency không sẵn sàng là gì?
- **Bảo mật:** danh tính workload, quyền truy cập, secret, mã hóa và luồng dữ liệu nhạy cảm được quản lý ra sao?
- **Dữ liệu:** dữ liệu nằm ở đâu, ai sở hữu, cần sao lưu bao lâu và khi dịch vụ ngừng hoạt động thì phải giữ hay xóa dữ liệu?
- **Quan sát:** log, metric, trace, dashboard và cảnh báo nào cần có trước khi mở traffic?

Các câu trả lời này tạo thành yêu cầu triển khai. Chúng nên được thể hiện trong cấu hình có thể kiểm tra hoặc tài liệu vận hành để các môi trường không phụ thuộc vào trí nhớ của một cá nhân.

### Mô tả trạng thái mong muốn

Infrastructure as Code (IaC) và cấu hình khai báo cho phép mô tả trạng thái đích: số replica, image, cổng, tài nguyên, health check, chính sách mạng và các dependency. Công cụ triển khai so sánh trạng thái thực tế với trạng thái khai báo rồi tạo kế hoạch thay đổi.

Ví dụ YAML dưới đây chỉ minh họa cấu trúc mong muốn, không phải manifest có thể áp dụng nguyên trạng cho một nền tảng cụ thể:

~~~yaml
service:
  name: orders-api
  owner: commerce-platform
  environment: production
  release:
    image: registry.example/orders-api
    digest: sha256:0123456789abcdef
  replicas:
    min: 3
    max: 10
  resources:
    cpu: "1"
    memory: "1Gi"
  health:
    readiness: /health/ready
    liveness: /health/live
  traffic:
    exposure: internal
  dependencies:
    - orders-database
    - message-broker
~~~

Một cấu hình khai báo tốt tách những giá trị có thể commit vào repository khỏi secret. Nó cũng ghi nhận owner, môi trường và dependency để công cụ tự động hóa có thể phát hiện tài nguyên không còn được quản lý.

## 3. Tạo mới dịch vụ và tài nguyên triển khai

Tạo mới không chỉ là khởi động ứng dụng. Một dịch vụ có thể cần nhiều lớp tài nguyên trước khi nhận request đầu tiên.

### 3.1. Chuẩn bị artifact

Pipeline CI lấy mã nguồn, cài dependency, biên dịch và đóng gói artifact. Artifact có thể là container image, package, binary hoặc bundle tĩnh. Trước khi triển khai cần chạy các kiểm tra phù hợp như unit test, integration test, kiểm tra lỗ hổng dependency và xác minh cấu hình đóng gói.

Mỗi artifact nên có định danh bất biến, chẳng hạn digest của container image. Tag như 1.4.0 giúp con người nhận diện release; digest giúp hệ thống triển khai đúng nội dung đã được kiểm tra. Không nên build lại cùng một tag với nội dung khác nhau giữa staging và production.

### 3.2. Cấp tài nguyên nền

Tùy kiến trúc, dịch vụ có thể cần:

- Compute: máy ảo, node, container, serverless function hoặc task.
- Network: subnet, route, firewall rule, load balancer và DNS.
- Storage: volume, object storage, database hoặc message broker.
- Identity: service account, role, certificate và quyền truy cập.
- Observability: log destination, metric collector, trace exporter và alert rule.

Tạo tài nguyên theo thứ tự phụ thuộc. Ví dụ, workload cần có network và identity trước khi truy cập database; load balancer cần có backend hợp lệ trước khi nhận traffic. IaC giúp lưu lịch sử thay đổi và tái tạo môi trường, nhưng vẫn cần review plan trước khi apply vì một thay đổi nhỏ trong khai báo có thể dẫn đến thay thế hoặc xóa tài nguyên.

### 3.3. Cấu hình môi trường

Artifact nên được giữ độc lập với cấu hình của từng môi trường. Cùng một image có thể chạy ở staging và production với endpoint, giới hạn tài nguyên và feature flag khác nhau.

Cấu hình thường được chia thành:

- **Tham số không bí mật:** endpoint dependency, mức log, timeout, giới hạn retry và feature flag.
- **Secret:** mật khẩu, API token, private key và credential.
- **Chính sách:** quyền truy cập, network policy, resource quota và retention.

Secret nên được lấy từ secret manager hoặc cơ chế cấp phát được kiểm soát, thay vì lưu trực tiếp trong repository hay image. Quyền cần theo nguyên tắc tối thiểu: mỗi workload chỉ được truy cập những tài nguyên nó cần.

### 3.4. Khởi động và kiểm tra

Sau khi tài nguyên và cấu hình sẵn sàng, hệ thống triển khai artifact. Ứng dụng có thể cần chạy migration tương thích, tải cấu hình, kết nối dependency, khởi tạo cache hoặc đăng ký với service discovery.

Không đưa workload vào pool nhận traffic chỉ vì tiến trình đã tồn tại. Cần phân biệt:

- **Startup:** tiến trình đang khởi tạo.
- **Readiness:** tiến trình có thể nhận yêu cầu.
- **Liveness:** tiến trình còn hoạt động và không bị kẹt.
- **Dependency health:** các dịch vụ phụ thuộc có đáp ứng điều kiện cần thiết hay không.

Readiness nên phản ánh khả năng phục vụ request. Liveness nên phát hiện tiến trình bị treo; nếu kiểm tra liveness phụ thuộc vào mọi hệ thống bên ngoài, một sự cố database có thể khiến tất cả instance liên tục khởi động lại và làm tình hình xấu hơn.

Sau health check, chạy smoke test qua đường truy cập gần với client thực tế. Kiểm tra một luồng nghiệp vụ quan trọng, quyền truy cập, phản hồi API và kết nối dữ liệu. Chỉ sau khi các điều kiện đạt mới mở traffic theo chính sách.

## 4. Cập nhật dịch vụ: xác định loại thay đổi trước khi triển khai

Không phải mọi cập nhật đều có cùng mức rủi ro. Một thay đổi image có thể chỉ thay mã ứng dụng; một thay đổi cấu hình có thể làm tăng tải database; một thay đổi hạ tầng có thể thay thế tài nguyên đang giữ dữ liệu.

Phân loại thay đổi giúp chọn cách triển khai và kiểm tra thích hợp:

| Loại thay đổi | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Artifact | Nâng image từ 1.4.0 lên 1.5.0 | Lỗi mã, dependency, hiệu năng |
| Runtime config | Thay timeout, số worker, feature flag | Hành vi mới, tải lên dependency |
| Secret/certificate | Luân chuyển token hoặc chứng thư | Phiên bản cũ và mới có thể cần credential cùng lúc |
| Network/routing | Đổi ingress, DNS hoặc firewall | Mất kết nối, route sai, cache DNS |
| Compute | Đổi CPU, memory, node pool hoặc instance type | Restart, thay thế hoặc thiếu capacity |
| Storage/data | Đổi schema, volume hoặc database | Mất dữ liệu, downtime, rollback khó |
| Identity/policy | Đổi role hoặc quyền truy cập | Workload không thể truy cập dependency |

### Quy trình cập nhật có kiểm soát

1. **Đọc trạng thái hiện tại:** xác định release, cấu hình, tài nguyên, traffic và dependency đang hoạt động.
2. **Đánh giá thay đổi:** xem diff của artifact, IaC và cấu hình; xác định thành phần nào bị restart, tạo mới, thay thế hoặc xóa.
3. **Kiểm tra trước triển khai:** chạy test, validate schema, policy, cấu hình và kế hoạch migration.
4. **Triển khai theo chiến lược phù hợp:** rolling, canary hoặc blue-green tùy mức rủi ro và khả năng duy trì hai phiên bản.
5. **Xác minh từng giai đoạn:** readiness, smoke test, error rate, latency và chỉ số nghiệp vụ.
6. **Hoàn tất hoặc rollback:** chỉ tăng phạm vi khi điều kiện đạt; nếu thất bại thì đưa traffic về trạng thái ổn định và xử lý nguyên nhân.
7. **Đọc lại trạng thái thực tế:** xác nhận release, cấu hình và tài nguyên đã khớp trạng thái mong muốn.

Một lệnh deploy trả về thành công chỉ chứng minh thao tác điều khiển đã được chấp nhận. Nó chưa chứng minh ứng dụng phục vụ đúng, traffic đi đúng nơi hoặc dữ liệu được xử lý chính xác.

## 5. Thay thế tài nguyên khi không thể cập nhật tại chỗ

Một số tài nguyên có thể cập nhật thuộc tính trực tiếp. Một số khác không hỗ trợ thay đổi tại chỗ hoặc việc sửa tại chỗ có rủi ro cao. Trong trường hợp đó, cần tạo tài nguyên mới, chuyển workload hoặc dữ liệu sang, rồi mới loại bỏ tài nguyên cũ.

Ví dụ:

- Thay máy ảo bằng loại instance có CPU hoặc bộ nhớ lớn hơn.
- Chuyển workload sang node pool mới.
- Thay load balancer hoặc gateway.
- Di chuyển volume hoặc database sang storage class khác.
- Thay certificate authority hoặc hệ thống quản lý secret.
- Chuyển dịch vụ sang cluster hoặc vùng địa lý mới.

### Mẫu quy trình create–migrate–cutover–retire

~~~mermaid
flowchart TD
    A[Đánh giá tài nguyên cũ và phụ thuộc] --> B[Tạo tài nguyên thay thế]
    B --> C[Cấu hình và kiểm tra độc lập]
    C --> D[Đồng bộ dữ liệu hoặc trạng thái]
    D --> E[Kiểm tra tương đương]
    E --> F{Đạt yêu cầu?}
    F -->|Không| G[Giữ tài nguyên cũ, xử lý lỗi]
    G --> C
    F -->|Đạt| H[Chuyển traffic hoặc quyền sở hữu]
    H --> I[Theo dõi sau cutover]
    I --> J{Ổn định?}
    J -->|Không| K[Chuyển lại nếu còn an toàn]
    J -->|Có| L[Drain và retire tài nguyên cũ]
    L --> M[Đọc lại và xác minh cleanup]
~~~

Các bước này tạo khoảng thời gian hai tài nguyên cùng tồn tại. Thời gian chồng lấn cần được tính vào chi phí và kế hoạch capacity. Với tài nguyên stateful, cần xác định cách đồng bộ dữ liệu và thời điểm ngừng ghi ở nguồn để tránh mất hoặc ghi lệch dữ liệu.

### Thay thế tài nguyên stateless

Workload stateless thường dễ thay thế hơn. Có thể tạo nhóm instance mới, triển khai cùng artifact, xác minh readiness rồi chuyển traffic. Sau khi nhóm mới ổn định, drain nhóm cũ.

Dù không giữ dữ liệu nghiệp vụ, nhóm instance cũ vẫn có thể đang giữ request, connection hoặc tác vụ đang chạy. Cần cho chúng hoàn tất theo timeout đã định, hoặc chuyển tác vụ sang cơ chế hàng đợi có thể tiếp tục an toàn.

### Thay thế tài nguyên stateful

Database, volume và message broker thường lưu trạng thái mà không thể tái tạo đơn giản. Quy trình thay thế cần thêm các bước:

1. Kiểm tra backup gần nhất và thử khả năng restore.
2. Tạo tài nguyên đích với dung lượng, phiên bản và chính sách bảo mật phù hợp.
3. Đồng bộ dữ liệu ban đầu; nếu hệ thống vẫn có ghi mới, dùng replication hoặc cơ chế change capture phù hợp.
4. Xác minh số lượng bản ghi, checksum hoặc các invariant nghiệp vụ quan trọng.
5. Chọn thời điểm cutover, giới hạn hoặc tạm dừng ghi trong cửa sổ chuyển đổi nếu cần.
6. Chuyển connection string, endpoint hoặc route đến tài nguyên mới.
7. Theo dõi lỗi, độ trễ và replication lag; giữ nguồn cũ trong cửa sổ phục hồi.
8. Chỉ retire nguồn cũ sau khi xác nhận ứng dụng, job nền và consumer đều đã chuyển.

Không nên giả định có thể rollback bằng cách đổi endpoint nếu dữ liệu đã được ghi vào hệ thống mới theo định dạng mà nguồn cũ không hiểu. Cần xác định rõ chiều đồng bộ, khả năng ghi kép, cách giải quyết xung đột và điểm không thể quay lại.

## 6. Thay đổi dữ liệu theo cách tương thích

Schema database và message thường tồn tại lâu hơn một phiên bản ứng dụng. Khi ứng dụng mới và cũ cùng hoạt động, cả hai có thể đọc hoặc ghi cùng dữ liệu. Một thay đổi phá vỡ tương thích có thể khiến một phiên bản lỗi dù artifact và health check đều bình thường.

Mẫu **Expand–Migrate–Contract** giúp tách thay đổi dữ liệu thành các bước nhỏ:

- **Expand:** thêm cấu trúc mới mà mã cũ vẫn hoạt động, chẳng hạn thêm cột nullable hoặc bảng mới.
- **Migrate:** cập nhật ứng dụng để đọc được cả cấu trúc cũ và mới; backfill dữ liệu; chuyển dần thao tác ghi/đọc.
- **Contract:** sau khi xác nhận không còn phiên bản hoặc consumer dùng cấu trúc cũ, mới xóa cột, bảng hoặc trường cũ.

Ví dụ, dịch vụ đang lưu địa chỉ giao hàng trong một trường address. Phiên bản mới muốn tách thành street, city và postal_code. Có thể thêm các trường mới, backfill từ address, triển khai mã có thể đọc cả hai định dạng, sau đó chuyển logic ghi. Chỉ khi tất cả phiên bản và consumer đã chuyển đổi mới xóa trường cũ.

Với message queue, producer mới và consumer cũ có thể cùng tồn tại. Schema message nên có quy tắc tương thích, consumer cần bỏ qua hoặc xử lý an toàn trường chưa biết, và thông điệp đã nằm trong queue cần được tính đến trước khi loại bỏ định dạng cũ.

## 7. Cấu hình, drift và tính nhất quán giữa môi trường

Cấu hình triển khai thay đổi theo thời gian. Một kỹ sư có thể chỉnh tay replica hoặc firewall để xử lý sự cố; nếu thay đổi này không được ghi lại trong nguồn cấu hình chuẩn, lần deploy tiếp theo có thể ghi đè nó hoặc tạo ra hành vi khác giữa các môi trường.

**Configuration drift** là chênh lệch giữa trạng thái thực tế và trạng thái mong muốn được khai báo. Drift có thể xuất hiện do thao tác thủ công, công cụ ngoài pipeline, lỗi tự động hóa hoặc thay đổi không được ghi nhận.

Quy trình quản lý drift nên:

- Lưu cấu hình chuẩn trong repository hoặc hệ thống quản lý có kiểm soát phiên bản.
- Chạy plan/diff trước khi áp dụng thay đổi.
- Xác định rõ thay đổi nào được phép thực hiện khẩn cấp ngoài pipeline.
- Sau xử lý khẩn cấp, cập nhật nguồn cấu hình chuẩn để phản ánh trạng thái đã được phê duyệt.
- Định kỳ phát hiện drift và đánh giá tác động trước khi reconcile.
- Tách cấu hình theo môi trường nhưng giữ cùng cấu trúc và nguyên tắc.

Không tự động “sửa” mọi drift mà chưa đọc diff. Một thay đổi thực tế có thể là biện pháp khắc phục sự cố đang cần thiết; ghi đè nó ngay có thể làm gián đoạn hệ thống. Reconcile cần có review và hiểu rõ hành động create/update/replace/delete mà công cụ dự kiến thực hiện.

## 8. Gỡ bỏ dịch vụ và thu hồi tài nguyên an toàn

Gỡ bỏ là một thay đổi production có rủi ro tương tự tạo mới hoặc cập nhật. Xóa workload quá sớm có thể làm mất dữ liệu, phá vỡ consumer hoặc khiến client tiếp tục gọi endpoint không còn tồn tại.

### 8.1. Xác nhận không còn phụ thuộc

Trước khi gỡ bỏ, kiểm kê:

- Client, ứng dụng và dịch vụ nội bộ đang gọi API.
- Job định kỳ, worker, cron và tác vụ nền.
- Producer/consumer và subscription trên message broker.
- DNS record, route, load balancer và firewall rule.
- Database, volume, object storage và backup.
- Secret, certificate, service account và role.
- Dashboard, alert, log pipeline và quy trình trực vận hành.

Số liệu traffic bằng không trong thời gian ngắn chưa đủ để kết luận dịch vụ không còn người dùng. Có thể có tác vụ hàng tháng, luồng khẩn cấp hoặc client bên ngoài không phát sinh request thường xuyên. Cần kết hợp log, chủ sở hữu và lịch nghiệp vụ để xác minh.

### 8.2. Ngừng nhận công việc mới

Trình tự ngừng phục vụ thường gồm:

1. Thông báo thời điểm ngừng và xác nhận các client đã chuyển sang endpoint thay thế.
2. Ngừng cấp traffic mới hoặc đánh dấu endpoint ở trạng thái retiring.
3. Ngừng nhận job mới và message mới nếu hệ thống hỗ trợ.
4. Drain request, connection và tác vụ đang chạy.
5. Chờ hoặc xử lý message còn tồn, dead-letter queue và lịch chạy tiếp theo.
6. Xác minh không còn workload đang hoạt động hoặc dữ liệu đang được ghi.

Nếu cần duy trì tương thích trong một giai đoạn, có thể giữ endpoint cũ để trả thông báo chuyển hướng hoặc lỗi có hướng dẫn thay vì xóa ngay.

### 8.3. Xử lý dữ liệu và nghĩa vụ lưu giữ

Dữ liệu không nên bị xóa cùng lúc với workload nếu vẫn còn yêu cầu lưu trữ, kiểm toán hoặc khả năng phục hồi. Trước khi xóa cần xác định:

- Dữ liệu nào phải giữ, trong bao lâu và ai có quyền truy cập.
- Backup nào cần giữ và đã thử restore chưa.
- Dữ liệu nào được phép xóa hoặc phải xóa theo chính sách.
- Secret và khóa mã hóa nào cần thu hồi hoặc giữ để giải mã bản lưu trữ.
- Log và bằng chứng phát hành nào cần được giữ để điều tra sau này.

Có thể chuyển database sang chế độ chỉ đọc, archive dữ liệu hoặc tách quyền quản trị trước khi xóa hạ tầng chạy. Việc xóa backup cũng phải theo retention policy, không tùy tiện xóa để tiết kiệm dung lượng.

### 8.4. Thu hồi tài nguyên và quyền truy cập

Sau khi workload đã dừng và dữ liệu được xử lý, thu hồi theo thứ tự phụ thuộc:

- Gỡ route, ingress, load balancer target và DNS record không còn dùng.
- Xóa workload, autoscaling rule, task và compute resource.
- Thu hồi service account, role, token, certificate và secret riêng của dịch vụ.
- Xóa network rule, security group và subnet chỉ khi không còn workload khác sử dụng.
- Xử lý volume, database và object storage theo quyết định lưu trữ dữ liệu.
- Xóa dashboard, alert và log routing không còn cần, hoặc chuyển sang chế độ archive nếu cần lưu bằng chứng.
- Cập nhật service catalog, IaC và tài liệu vận hành.

Không xóa tài nguyên dùng chung chỉ vì một dịch vụ đã ngừng hoạt động. Cần xác minh owner và dependency của từng tài nguyên trước khi thu hồi.

### 8.5. Xác minh sau gỡ bỏ

Sau cleanup, kiểm tra trạng thái thực tế: endpoint đã ngừng nhận traffic, workload không còn chạy, quyền truy cập đã bị thu hồi, tài nguyên riêng đã được xóa hoặc archive đúng chính sách, và không có dependency còn trỏ đến địa chỉ cũ.

Nếu dùng IaC, xóa định nghĩa của tài nguyên trong phạm vi đã xác nhận, xem plan để kiểm tra chính xác những gì sẽ bị destroy, rồi mới apply. Với tài nguyên stateful, dùng cơ chế bảo vệ xóa hoặc bước xác nhận riêng để tránh xóa nhầm. Hoàn tất bằng một bản ghi decommission gồm lý do, thời điểm, owner, dữ liệu được giữ/xóa và kết quả xác minh.

## 9. Tự động hóa vòng đời bằng CI/CD và IaC

CI/CD có thể điều phối từ tạo mới đến gỡ bỏ, nhưng pipeline cần phân biệt các thao tác có tác động khác nhau. Build artifact, cập nhật cấu hình, thay tài nguyên và destroy không nên được coi là cùng một loại hành động.

Một pipeline tham khảo:

| Giai đoạn | Mục đích | Bằng chứng cần lưu |
|---|---|---|
| Validate | Kiểm tra manifest, IaC, policy và dependency | Kết quả lint/validate |
| Plan | Xem trước create/update/replace/delete | Plan và diff |
| Approve | Xác nhận phạm vi thay đổi theo chính sách | Người/role phê duyệt |
| Apply | Tạo hoặc cập nhật tài nguyên | Kết quả apply, resource ID |
| Deploy | Cài artifact và cấu hình | Release ID, image digest |
| Verify | Health check, smoke test, kiểm tra nghiệp vụ | Metric, log, test result |
| Promote | Mở rộng traffic hoặc hoàn tất cutover | Chính sách routing đã đọc lại |
| Reconcile | So sánh actual state với desired state | Drift report |
| Retire | Drain, archive và thu hồi tài nguyên | Danh sách tài nguyên đã retire |

### Idempotency và quản lý trạng thái

Một thao tác idempotent có thể chạy lại mà không tạo thêm thay đổi ngoài ý muốn khi trạng thái đã đúng. Ví dụ, yêu cầu “đảm bảo có ba replica” nên đưa hệ thống về ba replica, thay vì mỗi lần chạy lại tạo thêm ba replica.

Với IaC, state lưu mối liên hệ giữa khai báo và tài nguyên thực tế. State cần được lưu ở backend phù hợp, có kiểm soát quyền, khóa khi ghi đồng thời và backup. Không chỉnh state bằng tay nếu chưa hiểu ảnh hưởng; một state sai có thể khiến công cụ tạo trùng hoặc xóa nhầm tài nguyên.

Pipeline nên lưu plan, kết quả apply, commit cấu hình, artifact digest và release ID. Nhờ vậy, nhóm vận hành có thể truy lại trạng thái nào đã được yêu cầu và trạng thái nào thực sự được tạo ra.

### Phân biệt rollback và decommission

Rollback đưa hệ thống trở lại một trạng thái vận hành trước đó sau một thay đổi thất bại. Decommission kết thúc vòng đời của dịch vụ hoặc tài nguyên. Hai thao tác có mục đích và điều kiện khác nhau.

Rollback thường cần giữ tài nguyên và dữ liệu để khôi phục hoạt động. Decommission có thể xóa quyền, endpoint và tài nguyên sau khi đã xác nhận không còn phụ thuộc. Nếu đã xóa dữ liệu hoặc thu hồi khóa không thể khôi phục, rollback có thể không còn khả thi. Vì vậy, pipeline gỡ bỏ cần kiểm tra phụ thuộc, dữ liệu và phạm vi destroy kỹ hơn một pipeline deploy thông thường.

## 10. Ví dụ thực tế: vòng đời của dịch vụ thông báo

Giả sử nhóm nền tảng cần tạo dịch vụ notification-api để các ứng dụng nội bộ gửi yêu cầu email và thông báo đẩy.

**Tạo mới:** nhóm xác định owner, API contract, SLO và dependency. Pipeline tạo network rule, service identity, compute pool, secret reference, log/metric và endpoint nội bộ. Image được build một lần, gắn digest và triển khai vào staging trước.

**Đưa vào production:** cấu hình production được cấp từ secret manager. Workload khởi động, readiness check xác nhận kết nối queue và database cần thiết. Smoke test gửi một thông báo thử vào sink kiểm thử. Sau khi đạt, gateway mở traffic cho nhóm client được phép.

**Cập nhật:** bản 1.1.0 bổ sung hỗ trợ một nhà cung cấp gửi thông báo mới. Pipeline kiểm tra dependency, cấu hình credential và giới hạn retry. Canary nhận một phần nhỏ request; metric theo release cho thấy error rate và latency vẫn trong ngưỡng. Traffic được tăng dần rồi hoàn tất phát hành.

**Thay thế:** nhóm cần chuyển message broker sang cụm mới. Cụm mới được tạo, cấu hình quyền và replication; nhóm kiểm tra consumer lag, số message và khả năng xử lý. Sau cửa sổ cutover, producer chuyển sang endpoint mới. Consumer hoàn tất message đang xử lý trên cụm cũ; cụm cũ được giữ trong thời gian xác minh rồi mới retire.

**Gỡ bỏ:** vài tháng sau, chức năng được hợp nhất vào nền tảng messaging chung. Nhóm kiểm kê client, chuyển các client còn lại, ngừng nhận request mới, drain queue, archive log cần giữ và xác nhận không còn subscription. Sau đó thu hồi endpoint, workload, identity và tài nguyên riêng. Database audit được giữ theo retention policy. Kết quả decommission được lưu trong service catalog.

Ví dụ này cho thấy một dịch vụ có thể trải qua nhiều loại thay đổi: tạo workload, cập nhật artifact, thay hạ tầng stateful và cuối cùng gỡ bỏ. Mỗi lần chuyển trạng thái đều cần điều kiện kiểm tra và bằng chứng riêng.

## 11. Những lỗi thường gặp trong quản lý vòng đời

- **Tạo mới thiếu dependency:** workload chạy nhưng không thể truy cập database, DNS, queue hoặc secret manager.
- **Cấu hình khác nhau giữa môi trường:** staging chạy tốt nhưng production lỗi vì endpoint, quyền hoặc feature flag không đồng nhất.
- **Cập nhật trực tiếp không có diff:** một thay đổi nhỏ làm công cụ thay thế hoặc xóa tài nguyên ngoài dự kiến.
- **Thay tài nguyên stateful mà không đồng bộ:** dữ liệu đích thiếu bản ghi hoặc có độ trễ chưa được xử lý khi cutover.
- **Mở traffic trước readiness:** request đến instance đang khởi tạo và tạo lỗi ngẫu nhiên.
- **Không phát hiện configuration drift:** lần deploy tiếp theo ghi đè một thay đổi khẩn cấp đang cần thiết.
- **Gỡ bỏ workload trước khi chuyển dependency:** client, job hoặc consumer tiếp tục gọi endpoint cũ.
- **Xóa dữ liệu cùng lúc với ứng dụng:** mất khả năng phục hồi hoặc vi phạm chính sách lưu giữ.
- **Thu hồi quyền quá sớm:** tác vụ drain, backup hoặc archive không thể hoàn tất.
- **Không đọc lại sau thao tác:** pipeline báo thành công nhưng tài nguyên vẫn tồn tại hoặc route chưa thay đổi như dự kiến.

Các lỗi này thường xuất hiện khi nhóm chỉ theo dõi lệnh deploy mà không quản lý trạng thái đích, dependency và bằng chứng sau thay đổi.

## 12. Checklist theo từng giai đoạn vòng đời

### Tạo mới

- [ ] Có owner, mục đích, hợp đồng dịch vụ và môi trường đích.
- [ ] Dependency, network, identity và quyền truy cập đã được xác định.
- [ ] Artifact có release ID và digest bất biến.
- [ ] Cấu hình được tách khỏi artifact; secret lấy từ nơi quản lý phù hợp.
- [ ] Log, metric, trace, dashboard và cảnh báo đã sẵn sàng.
- [ ] Readiness, liveness và smoke test đạt trước khi mở traffic.

### Cập nhật

- [ ] Đã phân loại thay đổi artifact, config, data, network hay compute.
- [ ] Đã xem diff/plan và xác định tài nguyên bị update, replace hoặc delete.
- [ ] Tương thích API, schema, message và cấu hình được kiểm tra.
- [ ] Có chiến lược rollout, ngưỡng dừng và phương án rollback.
- [ ] Đã theo dõi metric theo release và xác minh sau phát hành.

### Thay thế

- [ ] Đã xác định rõ tài nguyên cũ, tài nguyên mới và dependency.
- [ ] Tài nguyên mới đã được cấu hình và kiểm tra độc lập.
- [ ] Dữ liệu/trạng thái đã đồng bộ và được xác minh.
- [ ] Có kế hoạch cutover, drain và cửa sổ quan sát.
- [ ] Tài nguyên cũ chỉ được retire sau khi xác nhận hệ thống mới ổn định.

### Gỡ bỏ

- [ ] Owner và các client, job, consumer, route còn phụ thuộc đã được xác minh.
- [ ] Traffic và công việc mới đã được ngừng; request/message đang chạy đã được xử lý.
- [ ] Dữ liệu, backup, log và khóa được xử lý theo retention policy.
- [ ] Plan destroy chỉ chứa tài nguyên thuộc phạm vi dịch vụ đã xác nhận.
- [ ] Identity, secret, endpoint và tài nguyên riêng đã được thu hồi đúng thứ tự.
- [ ] Đã đọc lại trạng thái thực tế và lưu hồ sơ decommission.

## Kết luận

Quản lý triển khai là quản lý toàn bộ vòng đời của dịch vụ và tài nguyên hỗ trợ nó. Tạo mới cần bắt đầu từ trạng thái mong muốn và dependency; cập nhật cần phân loại thay đổi, xem trước tác động và xác minh từng giai đoạn; thay thế cần tạo đích mới, đồng bộ dữ liệu, cutover rồi mới retire nguồn cũ; gỡ bỏ cần chuyển client, xử lý dữ liệu, thu hồi quyền và xác minh cleanup.

Khi CI/CD và IaC lưu được trạng thái mong muốn, plan, artifact, kết quả apply và bằng chứng sau phát hành, nhóm vận hành có thể tái tạo môi trường, kiểm soát thay đổi và biết chính xác tài nguyên nào đang tồn tại, vì sao nó tồn tại và khi nào có thể loại bỏ an toàn.

