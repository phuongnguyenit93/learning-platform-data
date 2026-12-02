# Nền tảng thực thi

## Triển khai trên nền tảng ứng dụng được quản lý

Nền tảng ứng dụng được quản lý cung cấp môi trường chạy ứng dụng dưới dạng một dịch vụ. Đội ngũ phát triển đưa mã nguồn hoặc artifact lên nền tảng, khai báo cấu hình và các tài nguyên mà ứng dụng cần; nhà cung cấp nền tảng quản lý phần lớn công việc vận hành bên dưới như máy chủ, hệ điều hành, runtime được hỗ trợ, cân bằng tải và một số cơ chế mở rộng, giám sát hoặc cập nhật. Mô hình này thường được gọi là Platform as a Service (PaaS), dù ranh giới dịch vụ cụ thể khác nhau giữa các sản phẩm.

Các nền tảng như Azure App Service, Google App Engine, AWS Elastic Beanstalk và Heroku là những ví dụ quen thuộc của hướng tiếp cận này. Chúng giúp đội ngũ tập trung vào vòng đời ứng dụng thay vì tự quản lý từng máy chủ. Tuy nhiên, “được quản lý” không có nghĩa là mọi trách nhiệm vận hành đã được chuyển cho nhà cung cấp. Đội ngũ ứng dụng vẫn phải chọn artifact đúng, cấu hình môi trường an toàn, thiết kế ứng dụng phù hợp với runtime, quản lý dữ liệu và xác minh phiên bản sau khi triển khai.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nền tảng ứng dụng được quản lý là một lựa chọn về môi trường thực thi. Lựa chọn này ảnh hưởng đến cách đóng gói artifact, truyền cấu hình, kiểm soát traffic, mở rộng, quan sát và khôi phục ứng dụng khi phát hành gặp lỗi.

### 1. Nền tảng ứng dụng được quản lý cung cấp những gì?

Một nền tảng ứng dụng được quản lý thường cung cấp một hoặc nhiều lớp chức năng sau:

- **Môi trường chạy:** runtime hoặc phiên bản ngôn ngữ được hỗ trợ, thư viện hệ thống phổ biến, web server hoặc môi trường chạy container.
- **Tiếp nhận artifact:** nhận mã nguồn, gói đã build hoặc container image từ máy phát triển, pipeline CI/CD hay registry.
- **Cấu hình ứng dụng:** lưu các thiết lập theo môi trường như biến môi trường, tham chiếu secret, cổng lắng nghe, cấu hình runtime và kết nối đến dịch vụ phụ trợ.
- **Phân phối request:** cung cấp endpoint, TLS, routing hoặc tích hợp với load balancer để đưa request đến các instance đang hoạt động.
- **Quản lý instance:** khởi động, dừng, thay thế instance và có thể mở rộng số lượng instance theo cấu hình hoặc tải.
- **Triển khai phiên bản:** hỗ trợ slot, revision, release hoặc cơ chế chuyển traffic giữa phiên bản cũ và mới; mức hỗ trợ phụ thuộc sản phẩm.
- **Quan sát và vận hành:** cung cấp log, trạng thái triển khai, health check, metric cơ bản, cảnh báo hoặc tích hợp với hệ thống giám sát bên ngoài.

Không phải nền tảng nào cũng có đầy đủ các chức năng trên hoặc cung cấp chúng theo cùng một cách. Một số nền tảng quản lý cả quá trình build từ mã nguồn; một số chỉ nhận artifact đã được build ở bên ngoài. Một số có thể tự động tăng số instance, trong khi nền tảng khác yêu cầu khai báo giới hạn và quy tắc scaling. Trước khi thiết kế quy trình, cần xác định rõ tính năng nào thuộc dịch vụ, tính năng nào cần cấu hình thêm và tính năng nào phải được cung cấp bởi một dịch vụ khác.

### 2. Phân chia trách nhiệm giữa nhà cung cấp và đội ngũ ứng dụng

Nền tảng quản lý một phần hạ tầng và môi trường chạy, nhưng đội ngũ phát triển vẫn sở hữu hành vi của ứng dụng và dữ liệu mà ứng dụng xử lý.

| Khu vực | Nền tảng thường quản lý | Đội ngũ ứng dụng vẫn chịu trách nhiệm |
|---|---|---|
| Máy chủ và hệ điều hành | Máy chủ vật lý hoặc máy ảo, hệ điều hành nền và một phần bản vá | Chọn cấu hình tài nguyên, hiểu giới hạn dịch vụ và kiểm tra tương thích của ứng dụng |
| Runtime | Cung cấp runtime được hỗ trợ và một phần cập nhật nền | Chọn phiên bản phù hợp, khai báo dependency, kiểm thử khi runtime thay đổi |
| Triển khai | Tiếp nhận artifact, khởi tạo instance và cung cấp cơ chế release | Chọn artifact, cấu hình đúng môi trường, đặt điều kiện rollout và xác minh kết quả |
| Mạng và TLS | Có thể cung cấp endpoint, routing, chứng chỉ hoặc tích hợp mạng | Thiết lập quyền truy cập, hostname, chính sách kết nối và xác minh luồng request |
| Mở rộng | Có thể điều chỉnh instance theo chính sách hoặc tải | Khai báo giới hạn, kiểm thử khả năng mở rộng và bảo đảm ứng dụng xử lý đồng thời đúng |
| Dữ liệu | Có thể tích hợp dịch vụ cơ sở dữ liệu hoặc lưu trữ riêng | Thiết kế schema, migration, backup, quyền dữ liệu và tính tương thích khi rollback |
| Bảo mật | Bảo vệ lớp hạ tầng thuộc phạm vi dịch vụ | Bảo vệ mã, dependency, secret, danh tính ứng dụng, dữ liệu và cấu hình truy cập |
| Quan sát | Cung cấp trạng thái nền tảng và một số log/metric | Ghi log hữu ích, phát metric nghiệp vụ, theo dõi lỗi và xác định ứng dụng có khỏe hay không |

Đây là mô hình trách nhiệm điển hình, không phải cam kết giống nhau cho mọi nhà cung cấp. Ranh giới cần được kiểm tra trong tài liệu dịch vụ, gói dịch vụ và cấu hình thực tế. Ví dụ, nền tảng có thể vá hệ điều hành nhưng không tự nâng cấp phiên bản framework của ứng dụng. Nền tảng có thể báo instance đang chạy nhưng không biết một giao dịch nghiệp vụ có hoàn tất đúng hay không.

### 3. Chọn cách đưa ứng dụng lên nền tảng

Nền tảng ứng dụng được quản lý thường hỗ trợ một số kiểu đầu vào. Cách chọn ảnh hưởng đến khả năng tái lập build, quyền kiểm soát runtime và độ phức tạp vận hành.

| Kiểu triển khai | Đầu vào | Khi phù hợp | Điểm cần kiểm soát |
|---|---|---|---|
| Triển khai từ mã nguồn | Repository hoặc gói mã nguồn | Ứng dụng theo runtime và quy ước build mà nền tảng hỗ trợ | Build có thể phụ thuộc môi trường của nền tảng; cần cố định dependency và lưu kết quả build |
| Triển khai gói đã build | Package, binary hoặc archive | Muốn pipeline CI tạo artifact và chuyển nguyên artifact qua các môi trường | Xác định rõ runtime tương thích, cấu trúc thư mục, entry point và phiên bản artifact |
| Triển khai container image | Image đã đóng gói runtime và ứng dụng | Cần môi trường nhất quán hơn hoặc cần kiểm soát dependency ở cấp container | Quản lý image base, lỗ hổng, registry, digest và tài nguyên container |

**Triển khai từ mã nguồn** có thể đơn giản cho ứng dụng nhỏ vì nền tảng tự thực hiện một phần build. Tuy nhiên, cần biết nền tảng chọn build tool, phiên bản runtime và biến môi trường build như thế nào. Nếu build trên nền tảng khác với build trong CI, kết quả có thể khác nhau.

**Triển khai gói đã build** giúp pipeline tạo artifact một lần rồi promotion cùng artifact đó qua staging và production. Đây là cách hữu ích để bảo đảm phiên bản đã kiểm thử chính là phiên bản được phát hành. Gói cần có định danh rõ ràng, được lưu ở nơi có kiểm soát quyền truy cập và không chứa secret của từng môi trường.

**Triển khai container image** đóng gói ứng dụng cùng các dependency ở lớp user space. Nền tảng vẫn quản lý phần hạ tầng bên dưới, nhưng đội ngũ ứng dụng có thêm trách nhiệm xây dựng image an toàn, cập nhật image base, quét lỗ hổng và dùng định danh bất biến. Khi có thể, hãy triển khai theo image digest thay vì phụ thuộc vào một tag có thể bị ghi đè.

Dù chọn kiểu nào, nên tách quá trình tạo artifact khỏi quá trình áp dụng artifact vào môi trường. Pipeline có thể build và kiểm thử ở một giai đoạn, sau đó triển khai đúng artifact đã được chấp nhận sang các môi trường khác nhau. Cấu hình riêng của môi trường được cung cấp ở thời điểm chạy.

### 4. Chuẩn bị ứng dụng để chạy ổn định trên nền tảng

Nền tảng có thể tạo hoặc thay thế instance bất cứ lúc nào theo chính sách vận hành. Vì vậy, ứng dụng cần tuân thủ các đặc điểm giúp việc khởi động, mở rộng và thay thế instance diễn ra an toàn.

**Lắng nghe trên cổng do môi trường cung cấp.** Một số nền tảng truyền cổng qua biến môi trường hoặc cấu hình dịch vụ. Ứng dụng cần đọc đúng giá trị đó và lắng nghe trên interface phù hợp. Không nên giả định một cổng cố định nếu nền tảng quy định cổng động.

**Giữ trạng thái lâu dài bên ngoài instance.** Instance có thể bị dừng hoặc thay thế. File được ghi vào filesystem cục bộ có thể chỉ tồn tại tạm thời hoặc không được chia sẻ giữa các instance. Upload, session, dữ liệu nghiệp vụ và trạng thái cần tồn tại lâu dài nên được lưu ở database, object storage, cache hoặc dịch vụ phù hợp khác.

**Hỗ trợ nhiều instance chạy đồng thời.** Khi nền tảng mở rộng số instance, nhiều bản sao của ứng dụng có thể xử lý request cùng lúc. Không nên dựa vào bộ nhớ cục bộ của một instance để làm nguồn trạng thái dùng chung. Cần kiểm tra tính an toàn đồng thời, cơ chế session, xử lý tác vụ trùng lặp và giới hạn kết nối đến database.

**Khởi động và dừng có kiểm soát.** Ứng dụng cần hoàn tất khởi tạo trước khi nhận traffic. Khi nhận tín hiệu dừng, ứng dụng nên ngừng nhận request mới, hoàn tất hoặc hủy an toàn công việc đang xử lý trong thời hạn được cấp, đóng kết nối và ghi lại trạng thái cần thiết. Không nên giả định instance luôn có thời gian dừng dài.

**Cung cấp tín hiệu sức khỏe có ý nghĩa.** Health endpoint cần phản ánh khả năng phục vụ request của ứng dụng. Nếu có readiness và liveness riêng, readiness nên cho biết instance đã sẵn sàng nhận traffic; liveness giúp phát hiện tiến trình bị kẹt hoặc không còn hoạt động. Không nên để một kiểm tra quá rộng khiến lỗi tạm thời của dịch vụ phụ trợ làm tất cả instance liên tục khởi động lại.

**Ghi log theo cách nền tảng có thể thu thập.** Nhiều nền tảng thu log từ standard output/error hoặc một agent tích hợp. Log nên có timestamp, mức độ, mã tương quan và thông tin đủ để điều tra. Không ghi mật khẩu, token, khóa truy cập hoặc dữ liệu nhạy cảm vào log.

**Tuân thủ giới hạn runtime.** Cần kiểm tra giới hạn thời gian xử lý request, kích thước request, số kết nối, bộ nhớ, CPU, dung lượng tạm, thời gian khởi động và thời gian chạy tác vụ nền. Các giới hạn này khác nhau theo nền tảng và gói dịch vụ.

### 5. Cấu hình môi trường và quản lý secret

Artifact nên chứa logic và dependency của ứng dụng; cấu hình môi trường được gắn khi triển khai hoặc khi instance khởi động. Cùng một artifact có thể chạy ở development, staging và production nếu mỗi môi trường cung cấp đúng cấu hình và quyền truy cập.

Các giá trị cấu hình thường gồm:

- Tên môi trường và chế độ chạy.
- Endpoint của dịch vụ phụ trợ.
- Giới hạn timeout, concurrency và kích thước pool kết nối.
- Cờ tính năng hoặc mức độ log.
- Tham chiếu đến secret và danh tính được phép truy cập secret đó.

Secret như mật khẩu database, API token và private key cần được lưu trong secret manager hoặc cơ chế bảo vệ tương đương. Nền tảng có thể tích hợp với kho secret của nhà cung cấp hoặc hỗ trợ identity để ứng dụng lấy secret khi chạy. Nên ưu tiên cấp quyền theo danh tính của ứng dụng và giới hạn quyền ở mức cần thiết. Không commit secret vào repository, đóng gói trong artifact, truyền qua tham số dòng lệnh dễ bị ghi log hoặc in ra log khi khởi động.

Ví dụ cấu hình khái niệm:

~~~yaml
application:
  name: orders-api
  runtime: supported-runtime-version
  environment: production
  listen_port: platform-provided
  health_path: /health/ready
  database:
    connection_secret_ref: secret://production/orders/database
  scaling:
    min_instances: 2
    max_instances: 8
~~~

Đây là minh họa các nhóm thiết lập, không phải định dạng cấu hình chuẩn của một nhà cung cấp cụ thể. Tên field, cú pháp tham chiếu secret và cách khai báo scaling phải theo nền tảng thực tế.

Khi thay đổi cấu hình, cần coi đó là một thay đổi có thể ảnh hưởng đến hành vi ứng dụng. Cấu hình sai có thể khiến phiên bản mới không khởi động, kết nối nhầm database hoặc mở quyền truy cập ngoài dự kiến. Nên kiểm tra cấu hình trước khi rollout, phân biệt rõ cấu hình không bí mật và secret, đồng thời lưu lại phiên bản cấu hình để phục vụ điều tra.

### 6. Quy trình triển khai điển hình

Một quy trình triển khai có kiểm soát trên nền tảng ứng dụng được quản lý thường gồm các bước sau:

1. **Tạo artifact:** pipeline lấy mã nguồn đã được chấp nhận, cài dependency, build và chạy test. Artifact được gắn phiên bản hoặc digest, lưu ở registry/repository và đi kèm kết quả kiểm tra.
2. **Chọn môi trường đích:** xác định ứng dụng, region, runtime, tài nguyên, domain, network và các dịch vụ phụ trợ mà môi trường cần sử dụng.
3. **Cung cấp cấu hình:** áp dụng biến môi trường, tham chiếu secret, identity, quyền truy cập và các giới hạn runtime phù hợp. Không đưa secret vào artifact.
4. **Triển khai vào vùng kiểm tra:** đưa artifact lên staging hoặc deployment slot/revision chưa nhận traffic production. Nếu nền tảng hỗ trợ, khởi động instance mới trước khi chuyển traffic.
5. **Kiểm tra khởi động và sức khỏe:** xác minh tiến trình khởi động, readiness, kết nối dịch vụ phụ trợ, log và các smoke test quan trọng.
6. **Chuyển traffic có kiểm soát:** dùng slot swap, revision promotion, traffic splitting hoặc cơ chế routing tương đương. Nếu nền tảng không hỗ trợ, có thể cần một load balancer hoặc gateway bên ngoài.
7. **Theo dõi sau chuyển đổi:** quan sát tỷ lệ lỗi, độ trễ, throughput, mức sử dụng tài nguyên và chỉ số nghiệp vụ. So sánh với baseline trước triển khai.
8. **Xác nhận hoặc khôi phục:** khi tiêu chí đạt, xác nhận phiên bản mới. Nếu tiêu chí thất bại, dừng tăng traffic, chuyển traffic về phiên bản ổn định hoặc triển khai bản sửa lỗi theo kế hoạch.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Mã nguồn đã được chấp nhận"] --> B["CI: build, test và tạo artifact"]
    B --> C["Lưu artifact có định danh"]
    C --> D["Cấu hình môi trường đích"]
    D --> E["Triển khai lên staging hoặc slot mới"]
    E --> F["Startup, readiness và smoke test"]
    F --> G{"Kiểm tra đạt?"}
    G -->|Không| H["Sửa lỗi hoặc loại bỏ phiên bản mới"]
    G -->|Có| I["Chuyển traffic theo từng bước"]
    I --> J["Theo dõi health và chỉ số nghiệp vụ"]
    J --> K{"Đạt ngưỡng ổn định?"}
    K -->|Có| L["Xác nhận phiên bản"]
    K -->|Không| M["Dừng rollout và khôi phục"]
    M --> J
~~~

Tên gọi và thao tác cụ thể phụ thuộc nền tảng. Điểm cốt lõi là phiên bản mới phải được khởi tạo và kiểm tra trước khi nhận toàn bộ traffic; việc chuyển traffic phải có điều kiện dừng; sau chuyển đổi cần quan sát đủ lâu để phát hiện lỗi chỉ xuất hiện dưới tải thực tế.

### 7. Chọn chiến lược rollout phù hợp

Nền tảng được quản lý có thể hỗ trợ một số chiến lược phát hành. Không phải sản phẩm nào cũng cung cấp mọi chiến lược, và mức độ kiểm soát có thể khác nhau.

| Chiến lược | Cách thực hiện | Lợi ích | Rủi ro hoặc điều kiện |
|---|---|---|---|
| Thay thế trực tiếp | Cập nhật ứng dụng tại môi trường hiện tại | Đơn giản, ít thành phần | Có thể gây gián đoạn; rollback phụ thuộc khả năng giữ phiên bản trước |
| Rolling update | Thay instance theo từng nhóm | Giảm nhu cầu tạo môi trường song song | Phiên bản cũ và mới có thể cùng chạy; cần tương thích API và schema |
| Blue-green hoặc slot swap | Chuẩn bị môi trường/slot mới, kiểm tra rồi chuyển traffic | Chuyển đổi nhanh và có điểm quay lại rõ hơn | Cần tài nguyên cho hai phiên bản; phải hiểu cách chia sẻ cấu hình và session |
| Canary hoặc traffic splitting | Chuyển một phần traffic sang phiên bản mới rồi tăng dần | Giới hạn phạm vi ảnh hưởng ban đầu | Cần metric đủ nhạy, traffic đủ đại diện và khả năng định tuyến theo tỷ lệ |
| Revision promotion | Tạo revision mới rồi promote revision đã kiểm tra | Theo dõi rõ phiên bản và hỗ trợ chuyển đổi theo khả năng nền tảng | Hành vi revision, lưu lượng và lưu giữ phiên bản phụ thuộc sản phẩm |

Khi chọn chiến lược, hãy xét thời gian gián đoạn cho phép, khả năng chạy song song hai phiên bản, chi phí tài nguyên, đặc điểm session, khả năng tương thích dữ liệu và mức độ quan sát. Một lần triển khai có thể dùng rolling update cho thay đổi nhỏ, nhưng cần blue-green hoặc canary cho dịch vụ có lượng người dùng lớn hoặc tác động cao. Chiến lược phức tạp chỉ hữu ích khi có tiêu chí đo lường và người chịu trách nhiệm phản ứng.

### 8. Kiểm tra sức khỏe và xác minh sau triển khai

Nền tảng có thể báo deployment hoàn tất hoặc instance ở trạng thái running. Các tín hiệu đó chỉ xác nhận một phần của quá trình. Ứng dụng cần được kiểm tra ở nhiều lớp:

- **Trạng thái tiến trình:** runtime đã khởi động, ứng dụng không liên tục crash và instance được nền tảng ghi nhận là đang hoạt động.
- **Readiness:** ứng dụng có thể nhận request; cấu hình và dependency thiết yếu đã sẵn sàng.
- **Smoke test:** các luồng quan trọng như đăng nhập, đọc dữ liệu hoặc tạo đơn hàng hoạt động ở mức cơ bản.
- **Chỉ số kỹ thuật:** tỷ lệ lỗi, độ trễ p95/p99, throughput, CPU, bộ nhớ, số lần restart và số kết nối đến dịch vụ phụ trợ.
- **Chỉ số nghiệp vụ:** tỷ lệ giao dịch thành công, số tác vụ hoàn tất, số đơn hàng được tạo hoặc các chỉ số đặc thù của sản phẩm.

Nên định nghĩa trước baseline và ngưỡng chấp nhận. Ví dụ, rollout chỉ được tăng từ 10% lên 50% traffic nếu readiness ổn định, tỷ lệ lỗi không tăng vượt ngưỡng và độ trễ không suy giảm đáng kể trong khoảng quan sát đã thống nhất. Các ngưỡng cụ thể phải dựa trên SLO, đặc điểm tải và dữ liệu vận hành của hệ thống.

Nếu health check chỉ kiểm tra tiến trình mà không kiểm tra khả năng phục vụ, ứng dụng có thể được đánh dấu khỏe dù không kết nối được database. Ngược lại, nếu health check phụ thuộc quá nhiều dịch vụ bên ngoài, sự cố ngắn hạn của một dịch vụ phụ trợ có thể làm nền tảng loại bỏ toàn bộ instance. Thiết kế kiểm tra cần phân biệt khả năng sống của tiến trình và khả năng sẵn sàng phục vụ.

### 9. Thay đổi dữ liệu và khả năng rollback

Một nền tảng có thể giúp chuyển ứng dụng về phiên bản trước, nhưng không tự động khôi phục mọi thay đổi mà phiên bản mới đã thực hiện với dữ liệu. Đây là điểm cần đặc biệt chú ý khi ứng dụng chạy nhiều instance hoặc khi hai phiên bản cùng phục vụ request trong quá trình rollout.

Ví dụ, phiên bản mới thêm cột bắt buộc vào database rồi bắt đầu ghi dữ liệu theo định dạng mới. Nếu ngay sau đó chuyển traffic về phiên bản cũ, phiên bản cũ có thể không đọc được bản ghi mới. Việc đổi lại artifact không giải quyết được sự không tương thích này.

Một quy trình an toàn thường áp dụng cách migration tương thích theo từng giai đoạn:

1. **Mở rộng schema:** thêm cột hoặc bảng mới theo cách phiên bản cũ vẫn hoạt động được.
2. **Triển khai ứng dụng tương thích:** phiên bản mới có thể đọc dữ liệu cũ và mới, đồng thời ghi dữ liệu theo cách đã thống nhất.
3. **Chuyển đổi dữ liệu:** backfill hoặc đồng bộ dữ liệu nếu cần, theo dõi lỗi và tính nhất quán.
4. **Xác minh phiên bản mới:** kiểm tra các luồng đọc/ghi, số liệu và tính toàn vẹn dữ liệu.
5. **Thu hẹp schema:** chỉ loại bỏ cấu trúc cũ sau khi không còn phiên bản nào phụ thuộc và kế hoạch khôi phục đã được đánh giá.

Trước triển khai cần xác định rõ phần nào có thể rollback, phần nào cần roll-forward, cách bảo vệ dữ liệu và ai có quyền quyết định. Backup là một lớp bảo vệ quan trọng nhưng không thay thế migration tương thích, vì khôi phục toàn bộ database có thể làm mất dữ liệu phát sinh sau thời điểm backup.

### 10. Bảo mật, mạng và vận hành liên tục

Nền tảng được quản lý giảm khối lượng vận hành hạ tầng nhưng vẫn cần được cấu hình đúng:

- **Danh tính ứng dụng:** dùng managed identity hoặc cơ chế danh tính tương đương nếu có; cấp quyền tối thiểu cho database, object storage, secret store và API bên ngoài.
- **Mạng:** xác định endpoint công khai và riêng tư, outbound access, firewall, private connectivity và giới hạn nguồn truy cập. Không giả định mọi dịch vụ phụ trợ đều tự động nằm trong mạng an toàn.
- **TLS và domain:** xác minh chứng chỉ, hostname, redirect và chính sách giao thức; theo dõi ngày hết hạn nếu việc gia hạn không được nền tảng tự động xử lý.
- **Dependency và image:** cập nhật thư viện, runtime và image base; quét lỗ hổng, lưu bằng chứng build và giới hạn quyền publish artifact.
- **Quota và chi phí:** theo dõi giới hạn CPU, bộ nhớ, instance, băng thông, số kết nối và chi phí theo mức sử dụng. Autoscaling có thể tăng chi phí nhanh khi tải tăng hoặc khi có traffic bất thường.
- **Thay đổi của nền tảng:** theo dõi thông báo về runtime hết hỗ trợ, thay đổi giới hạn, bảo trì và cập nhật bắt buộc. Nền tảng quản lý lớp dưới nhưng thay đổi của lớp đó vẫn có thể ảnh hưởng ứng dụng.
- **Khả năng phục hồi:** xác định cách khôi phục cấu hình, artifact, dữ liệu và traffic khi region hoặc dịch vụ nền tảng gặp sự cố. Cần phân biệt rollback phiên bản với disaster recovery toàn hệ thống.

### 11. Ví dụ: triển khai API đơn hàng lên nền tảng được quản lý

Giả sử nhóm phát triển cần triển khai phiên bản 2.7.1 của API đơn hàng lên production. Ứng dụng được đóng gói thành container image và chạy trên một nền tảng ứng dụng được quản lý.

**Trước khi triển khai**, pipeline build image, chạy unit test, kiểm tra dependency và quét image. Image được lưu trong registry với digest bất biến. Nhóm vận hành xác nhận nền tảng hỗ trợ runtime cần thiết, có đủ quota, cấu hình network và identity đã được thiết lập.

**Khi triển khai**, pipeline tham chiếu đúng digest, tạo revision hoặc slot mới và gắn cấu hình production. Secret database được lấy qua secret reference hoặc identity được cấp quyền. Phiên bản mới khởi động, kiểm tra readiness và chạy smoke test với dữ liệu kiểm thử an toàn.

**Khi chuyển traffic**, nhóm bắt đầu với một tỷ lệ nhỏ nếu nền tảng hỗ trợ. Hệ thống theo dõi tỷ lệ lỗi, độ trễ và tỷ lệ tạo đơn thành công. Nếu các chỉ số ổn định, traffic được tăng theo các bước đã định. Nếu lỗi vượt ngưỡng, rollout dừng và traffic quay về phiên bản trước; nhóm kiểm tra log, cấu hình, dependency và thay đổi schema để tìm nguyên nhân.

**Sau khi xác nhận**, nhóm lưu lại artifact digest, revision được phát hành, phiên bản cấu hình, thời điểm triển khai, kết quả kiểm tra và người chịu trách nhiệm. Bằng chứng này giúp truy vết khi có sự cố hoặc khi cần tái tạo môi trường.

Ví dụ cho thấy nền tảng giúp quản lý runtime và instance, trong khi đội ngũ vẫn kiểm soát artifact, cấu hình, chiến lược phát hành, dữ liệu và tiêu chí xác minh.

### 12. Khi nào nên chọn nền tảng ứng dụng được quản lý?

Mô hình này phù hợp khi ứng dụng dùng runtime được hỗ trợ, có thể tuân theo cách triển khai mà nền tảng cung cấp và đội ngũ muốn giảm công việc quản lý máy chủ. Nó thường hữu ích cho web app, API, dịch vụ nội bộ hoặc workload có yêu cầu mở rộng và routing tương đối tiêu chuẩn.

Nên cân nhắc mô hình khác hoặc kiểm tra kỹ giới hạn khi ứng dụng cần:

- Quyền kiểm soát sâu đối với hệ điều hành, kernel, network stack hoặc agent đặc thù.
- Driver, phần cứng chuyên dụng hoặc cấu hình máy rất riêng.
- Tác vụ nền kéo dài vượt giới hạn thời gian của nền tảng.
- Mô hình mạng, service mesh hoặc chính sách định tuyến phức tạp mà dịch vụ không hỗ trợ.
- Runtime, thư viện hệ thống hoặc giao thức nằm ngoài danh sách được hỗ trợ.
- Khả năng dự đoán chi phí và hiệu năng mà gói dịch vụ hiện tại không đáp ứng.

Các lựa chọn thay thế có thể gồm IaaS khi cần quyền kiểm soát máy chủ nhiều hơn, nền tảng container được quản lý khi cần triển khai container và điều phối workload linh hoạt hơn, hoặc serverless khi mô hình thực thi theo request/event và giới hạn thời gian phù hợp với ứng dụng. Không có lựa chọn nào luôn tốt nhất; cần so sánh mức kiểm soát, công sức vận hành, giới hạn dịch vụ, độ tin cậy và tổng chi phí.

### 13. Danh sách kiểm tra trước khi phát hành

Trước khi đưa phiên bản lên nền tảng ứng dụng được quản lý, nhóm triển khai nên xác nhận:

- Artifact có phiên bản hoặc digest xác định, đã qua build, test và kiểm tra bảo mật cần thiết.
- Runtime và dependency tương thích với phiên bản nền tảng đang dùng.
- Cấu hình môi trường đúng; secret được lưu và truy cập qua cơ chế bảo vệ.
- Identity, network, domain, TLS và quyền truy cập đã được kiểm tra.
- Ứng dụng xử lý được nhiều instance, khởi động và dừng an toàn, không phụ thuộc vào filesystem tạm để lưu trạng thái lâu dài.
- Readiness, smoke test, metric và log đủ để xác minh hoạt động.
- Chiến lược rollout, tỷ lệ traffic, thời gian quan sát và điều kiện dừng đã được thống nhất.
- Migration dữ liệu tương thích với phiên bản cũ và mới; phương án rollback hoặc roll-forward đã được xác định.
- Người theo dõi, người có quyền dừng rollout và kênh xử lý sự cố đã rõ ràng.

### 14. Những nhầm lẫn thường gặp

**Cho rằng nền tảng được quản lý sẽ tự vận hành toàn bộ ứng dụng.** Nền tảng có thể duy trì runtime và instance, nhưng không hiểu logic nghiệp vụ, tính đúng đắn của dữ liệu hay trải nghiệm người dùng. Đội ngũ ứng dụng vẫn cần theo dõi và chịu trách nhiệm với các phần đó.

**Cho rằng instance đang chạy nghĩa là ứng dụng sẵn sàng.** Tiến trình có thể hoạt động nhưng cấu hình sai, database không truy cập được hoặc một endpoint quan trọng trả lỗi. Cần readiness và kiểm tra nghiệp vụ phù hợp.

**Cho rằng autoscaling tự động giải quyết mọi vấn đề về tải.** Mở rộng instance không khắc phục được database bị nghẽn, giới hạn kết nối, khóa tranh chấp hoặc dependency bên ngoài chậm. Cần kiểm thử toàn bộ đường đi của request và đặt giới hạn scaling phù hợp.

**Cho rằng triển khai lại phiên bản cũ sẽ đảo ngược thay đổi dữ liệu.** Artifact có thể được khôi phục nhanh, nhưng schema và dữ liệu đã thay đổi có thể không tương thích. Kế hoạch phát hành phải bao gồm migration và cách khôi phục dữ liệu.

**Cho rằng dùng chung một nền tảng đồng nghĩa các môi trường giống hệt nhau.** Staging và production có thể khác quota, network, identity, dữ liệu và cấu hình. Cần quản lý khác biệt có chủ đích, kiểm tra cấu hình và tránh để kiểm thử thành công chỉ vì staging dễ dãi hơn production.

### Kết luận

Triển khai trên nền tảng ứng dụng được quản lý giúp đội ngũ sử dụng runtime và năng lực vận hành do nhà cung cấp cung cấp, đồng thời tập trung vào artifact, cấu hình và hành vi của ứng dụng. Một quy trình đáng tin cậy vẫn cần cố định artifact, bảo vệ secret, chuẩn bị ứng dụng cho môi trường nhiều instance, chọn chiến lược rollout phù hợp, kiểm tra sức khỏe ở cả mức kỹ thuật và nghiệp vụ, đồng thời xử lý thay đổi dữ liệu trước khi dựa vào rollback. Hiểu rõ ranh giới trách nhiệm và giới hạn của nền tảng giúp chọn đúng mô hình thực thi và phát hành ứng dụng an toàn.
