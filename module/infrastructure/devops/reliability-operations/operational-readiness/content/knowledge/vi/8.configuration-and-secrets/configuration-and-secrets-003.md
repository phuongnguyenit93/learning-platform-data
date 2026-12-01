# Kiểm tra cấu hình bắt buộc và phát hiện giá trị không hợp lệ

Một dịch vụ có thể khởi động thành công nhưng vẫn hoạt động sai vì một giá trị cấu hình bị thiếu, nhập nhầm hoặc không phù hợp với môi trường. Ví dụ, API có thể trỏ tới endpoint staging trong production, connection pool có kích thước quá lớn, timeout bằng 0, feature flag quan trọng bị bật ngoài dự kiến hoặc chứng chỉ sắp hết hạn. Những lỗi này thường xuất hiện khi triển khai, khi thay đổi môi trường hoặc khi một dependency thay đổi.

**Configuration validation** là quá trình kiểm tra cấu hình có đầy đủ, đúng kiểu dữ liệu, nằm trong giới hạn hợp lệ và nhất quán với yêu cầu vận hành hay không. Với secrets, việc kiểm tra còn phải bảo đảm giá trị được lấy từ nguồn được phép, có quyền truy cập đúng, còn hiệu lực và không bị lộ trong log hoặc báo cáo.

Trong Operational Readiness, nhóm cần chứng minh rằng cấu hình quan trọng đã được xác định, kiểm tra trước khi phát hành, xác minh khi dịch vụ khởi động và có cách phát hiện sai lệch trong quá trình vận hành. Dịch vụ nên từ chối khởi động hoặc từ chối nhận traffic khi một cấu hình thiết yếu không hợp lệ, thay vì tiếp tục chạy trong trạng thái có thể gây lỗi khó chẩn đoán.

## 1. Cấu hình quyết định hành vi của dịch vụ

Cấu hình là tập hợp giá trị điều khiển cách ứng dụng và hạ tầng hoạt động mà không cần thay đổi mã nguồn. Nó có thể đến từ file cấu hình, biến môi trường, tham số dòng lệnh, hệ thống quản lý cấu hình, ConfigMap, secret store, database cấu hình hoặc dịch vụ điều khiển từ xa.

Một cấu hình thường mô tả:

- Endpoint và thông tin kết nối tới dependency.
- Timeout, retry, connection pool và giới hạn concurrency.
- Kích thước tài nguyên, số worker và giới hạn queue.
- Logging, metrics, tracing và alerting.
- Feature flag, chế độ hoạt động và giới hạn nghiệp vụ.
- Chính sách xác thực, quyền truy cập và chứng chỉ.
- Đường dẫn lưu trữ, backup, retention và mã hóa.
- Tham số theo môi trường như region, namespace, tenant hoặc profile.

Không phải mọi giá trị cấu hình đều có mức độ quan trọng như nhau. Một nhãn hiển thị có thể thiếu mà không ảnh hưởng tới hoạt động cốt lõi; một endpoint database hoặc khóa mã hóa sai có thể khiến dịch vụ ngừng hoạt động hoặc làm tổn hại dữ liệu.

Nên phân loại cấu hình theo tác động:

| Loại | Ví dụ | Cách xử lý khi không hợp lệ |
|---|---|---|
| Critical | Database endpoint, signing key reference, identity issuer, encryption mode | Không khởi động hoặc không cho nhận traffic; báo lỗi rõ ràng cho owner |
| Operational | Timeout, pool size, retry limit, queue capacity | Từ chối giá trị ngoài giới hạn; cảnh báo nếu dùng giá trị mặc định không phù hợp |
| Security-sensitive | Secret reference, certificate, IAM role, TLS policy | Kiểm tra quyền và trạng thái; không in giá trị nhạy cảm |
| Optional | Tên hiển thị, nhãn dashboard, mô tả phụ | Dùng default an toàn nếu đã được định nghĩa |
| Dynamic | Feature flag, rate limit, một số ngưỡng vận hành | Kiểm tra khi cập nhật và có khả năng quay về giá trị trước |

Phân loại phải gắn với từng dịch vụ và từng môi trường. Một cấu hình tùy chọn trong môi trường phát triển có thể trở thành bắt buộc trong production.

## 2. Xác định cấu hình bắt buộc

Trước khi viết rule kiểm tra, cần biết dịch vụ cần những giá trị nào để thực hiện chức năng và vận hành an toàn. Có thể bắt đầu từ sơ đồ kiến trúc, danh sách dependency, SLO, runbook, yêu cầu bảo mật và quy trình triển khai.

Với mỗi cấu hình, hãy xác định:

1. Tên và mục đích của giá trị.
2. Thành phần hoặc chức năng sử dụng giá trị đó.
3. Môi trường nào cần giá trị.
4. Giá trị có bắt buộc hay có default.
5. Kiểu dữ liệu, định dạng, miền giá trị và đơn vị.
6. Quan hệ với các cấu hình khác.
7. Nguồn cung cấp và thứ tự ưu tiên.
8. Owner chịu trách nhiệm thay đổi.
9. Hành vi khi giá trị thiếu hoặc không hợp lệ.
10. Cách kiểm tra mà không làm lộ secret.

Một bảng inventory có thể dùng làm điểm bắt đầu:

| Key | Mục đích | Bắt buộc ở production | Kiểu / giới hạn | Nguồn |
|---|---|---|---|---|
| SERVICE_BASE_URL | Địa chỉ public của dịch vụ | Có | URL HTTPS hợp lệ | Environment config |
| DATABASE_URL | Kết nối database | Có | URI đúng scheme và host | Secret/config store |
| REQUEST_TIMEOUT_MS | Timeout cho request | Có | Số nguyên dương trong khoảng đã duyệt | Config file / environment |
| DB_POOL_MAX | Số kết nối tối đa | Có | Số nguyên theo capacity model | Config file |
| OTEL_EXPORTER_ENDPOINT | Endpoint telemetry | Theo nền tảng | URL đúng định dạng | Environment config |
| PAYMENT_FEATURE_ENABLED | Bật luồng thanh toán | Theo rollout | Boolean | Feature flag service |
| DATABASE_PASSWORD | Mật khẩu database | Có nếu dùng password auth | Secret reference, không lưu giá trị trong inventory | Secret manager |

Các tên key và giới hạn trong bảng là ví dụ. Nhóm cần xác định giá trị thực tế dựa trên kiến trúc và capacity của dịch vụ. Inventory nên lưu mô tả, rule và nguồn, không lưu nội dung secret.

## 3. Xây dựng schema và quy tắc kiểm tra

Kiểm tra cấu hình cần nhiều lớp. Chỉ kiểm tra một key có tồn tại hay không sẽ bỏ sót các giá trị sai kiểu, sai định dạng hoặc không thể dùng được.

### Kiểm tra sự hiện diện

Xác nhận key bắt buộc đã được cung cấp. Cần phân biệt:

- Không có key.
- Có key nhưng giá trị rỗng.
- Giá trị chỉ chứa khoảng trắng.
- Giá trị có mặt nhưng là placeholder như CHANGE_ME, TODO hoặc example.invalid.
- Giá trị được khai báo nhưng nguồn cung cấp không thể truy cập.

Một chuỗi rỗng không nên được xem là cấu hình hợp lệ chỉ vì biến môi trường đã tồn tại. Với cấu hình critical, placeholder phải bị từ chối trước khi dịch vụ nhận traffic.

### Kiểm tra kiểu dữ liệu

Giá trị cấu hình thường được truyền dưới dạng chuỗi, do đó cần chuyển đổi và xác thực rõ ràng. Boolean chỉ nên chấp nhận tập giá trị đã quy định. Số nguyên không được nhận chuỗi có ký tự thừa. Duration cần có đơn vị rõ ràng.

Ví dụ, timeout 5000 có thể được hiểu là millisecond hoặc second nếu tài liệu không nói rõ. Nên đặt tên key có đơn vị hoặc dùng kiểu duration có định dạng thống nhất.

### Kiểm tra miền giá trị

Giá trị đúng kiểu vẫn có thể nguy hiểm nếu nằm ngoài giới hạn. Timeout âm, pool size bằng 0, retry count quá cao hoặc queue không có giới hạn có thể gây lỗi hoặc cạn tài nguyên.

Quy tắc nên xác định:

- Min/max hoặc khoảng giá trị cho phép.
- Tập giá trị hợp lệ (enum).
- Độ dài tối thiểu/tối đa.
- Định dạng và pattern.
- Đơn vị và cách làm tròn.
- Giới hạn riêng theo môi trường hoặc tier dịch vụ.

### Kiểm tra định dạng

URL cần có scheme và host hợp lệ. Email, hostname, CIDR, cron expression, certificate path và tên namespace cần được xác thực theo định dạng phù hợp. Không nên chỉ kiểm tra bằng một biểu thức chính quy quá rộng nếu thư viện chuẩn có parser đáng tin cậy.

### Kiểm tra quan hệ giữa nhiều giá trị

Một số cấu hình chỉ hợp lệ khi xét cùng nhau:

- Min replicas không được lớn hơn max replicas.
- Connection pool của các worker không được vượt giới hạn database đã phân bổ.
- Read timeout phải phù hợp với timeout của gateway và ngân sách thời gian toàn hành trình.
- Retry count và backoff phải nằm trong ngân sách request tổng.
- Nếu TLS bắt buộc, endpoint phải dùng HTTPS và certificate validation không được tắt.
- Nếu feature flag bật, dependency và quyền cần thiết cho tính năng phải sẵn sàng.
- Nếu backup được bật, retention và quyền restore cũng phải được cấu hình.

### Kiểm tra theo môi trường

Một cấu hình có thể hợp lệ ở development nhưng không hợp lệ ở production. Ví dụ, endpoint localhost, chế độ debug, fake identity provider hoặc quyền truy cập rộng có thể được chấp nhận khi phát triển nhưng phải bị cấm ở production.

Schema nên hỗ trợ rule theo environment hoặc profile. Tránh dùng một tập rule quá lỏng cho tất cả môi trường chỉ để giảm công sức quản lý.

## 4. Quy trình kiểm tra cấu hình

Một quy trình tổng quát có thể đi theo các bước:

~~~mermaid
flowchart TD
    A[Load configuration sources] --> B[Resolve precedence]
    B --> C[Validate presence and types]
    C --> D[Validate ranges and relationships]
    D --> E[Resolve secret references]
    E --> F[Check access and usability]
    F --> G{All critical checks pass?}
    G -->|Yes| H[Start service / accept traffic]
    G -->|No| I[Fail fast and report safe error]
    I --> J[Owner investigates and corrects]
    J --> A
~~~

Quy trình cần có kết quả rõ ràng cho từng bước. Nếu secret manager không truy cập được, không nên giả định secret hợp lệ chỉ vì reference có tồn tại. Nếu schema validation thất bại, báo lỗi cần chỉ ra key và rule bị vi phạm mà không hiển thị giá trị nhạy cảm.

## 5. Chọn thời điểm kiểm tra

Không nên dồn mọi kiểm tra vào thời điểm ứng dụng khởi động. Một số lỗi cần được phát hiện trước khi deploy; một số khác chỉ có thể kiểm tra khi runtime đã truy cập dependency.

| Thời điểm | Nội dung kiểm tra | Mục đích |
|---|---|---|
| Pull request / CI | Schema, kiểu, range, policy, placeholder và secret scanning | Chặn cấu hình sai trước khi merge |
| Build/package | Kiểm tra artifact và cấu hình mặc định | Đảm bảo gói phát hành có metadata đúng |
| Pre-deployment | Render manifest, resolve biến, policy và plan | Phát hiện sai lệch trước khi thay đổi môi trường |
| Startup | Key bắt buộc, type, range, quan hệ và secret reference | Fail fast trước khi nhận traffic |
| Readiness check | Dependency thiết yếu, credential và khả năng phục vụ | Chỉ đưa instance vào load balancer khi sẵn sàng |
| Runtime | Thay đổi dynamic config, certificate expiry, secret rotation | Phát hiện giá trị hết hiệu lực hoặc thay đổi bất thường |
| Scheduled review | Baseline, quyền, nguồn cấu hình và ngoại lệ | Duy trì tính đúng đắn trong vòng đời dịch vụ |

Kiểm tra CI không thể chứng minh runtime sẽ truy cập được secret manager hoặc database. Ngược lại, chỉ kiểm tra startup có thể khiến lỗi cấu hình được phát hiện quá muộn, sau khi rollout đã bắt đầu. Các lớp kiểm tra cần bổ sung cho nhau.

## 6. Fail fast với cấu hình critical

Khi cấu hình bắt buộc không hợp lệ, dịch vụ nên dừng khởi động hoặc không được đánh dấu readiness thành công. Đây là cách tránh một instance có vẻ khỏe mạnh nhưng không thể thực hiện chức năng quan trọng.

Thông báo lỗi cần đủ cụ thể để người vận hành sửa:

- Tên key hoặc nhóm cấu hình bị lỗi.
- Môi trường và thành phần đang khởi động.
- Rule bị vi phạm, ví dụ thiếu key, sai kiểu hoặc ngoài giới hạn.
- Nguồn cấu hình được dùng nếu thông tin đó an toàn.
- Hướng dẫn tới tài liệu hoặc runbook liên quan.

Không đưa password, token, private key, connection string có credential hoặc giá trị bí mật vào exception, startup log, crash report hay telemetry.

Không phải cấu hình nào cũng cần làm ứng dụng dừng. Một nhãn dashboard thiếu có thể dùng default; một endpoint telemetry phụ có thể làm dịch vụ tiếp tục hoạt động nhưng phát cảnh báo. Quyết định fail fast hay degrade cần dựa trên mức độ quan trọng và hành vi an toàn đã thiết kế.

Phân biệt:

- **Liveness:** tiến trình còn sống và có thể tiếp tục chạy.
- **Readiness:** instance đã hoàn tất khởi tạo và có thể nhận traffic.
- **Dependency health:** dependency đang ở trạng thái nào và có ảnh hưởng tới chức năng nào.

Không nên để readiness phụ thuộc vào mọi dependency tùy chọn, vì điều đó có thể làm toàn bộ instance bị loại khỏi traffic khi một chức năng phụ gặp lỗi. Ngược lại, dependency critical cho luồng chính cần được xử lý theo chính sách đã thống nhất.

## 7. Quản lý thứ tự ưu tiên của nguồn cấu hình

Một ứng dụng có thể nhận cùng một key từ nhiều nguồn: default trong ứng dụng, file cấu hình, biến môi trường, tham số khởi chạy, secret manager hoặc remote config. Nếu không định nghĩa thứ tự ưu tiên, nhóm có thể sửa một nơi nhưng runtime vẫn dùng giá trị ở nơi khác.

Hãy lập bảng precedence rõ ràng, ví dụ:

| Ưu tiên | Nguồn | Cách sử dụng |
|---|---|---|
| 1 | Runtime override được phê duyệt | Dùng cho thay đổi tạm thời có kiểm soát |
| 2 | Environment-specific configuration | Cấu hình riêng của môi trường |
| 3 | Secret/config manager | Cung cấp secret hoặc tham số tập trung |
| 4 | Application defaults | Chỉ dùng cho giá trị an toàn, không nhạy cảm |

Đây chỉ là một thứ tự minh họa. Một nền tảng có thể áp dụng precedence khác, nhưng phải được ghi rõ và kiểm tra trong pipeline. Không nên để default chứa endpoint production, credential mẫu hoặc quyền truy cập rộng.

Với mỗi lần khởi động, có thể ghi metadata an toàn như tên nguồn, version cấu hình, commit hoặc revision. Không ghi giá trị bí mật. Metadata giúp xác định instance nào đang dùng cấu hình cũ sau một lần rollout.

## 8. Quản lý cấu hình theo môi trường

Development, test, staging và production thường có endpoint, quota, tài nguyên và quyền khác nhau. Cấu trúc cấu hình nên nhất quán để tránh mỗi môi trường phát triển thành một hệ thống riêng.

Nên dùng:

- Một schema chung và các overlay hoặc biến theo môi trường.
- Tên key thống nhất giữa các môi trường.
- Giá trị default an toàn và rõ ràng.
- Kiểm tra policy riêng cho production.
- Cùng cách render và validate cấu hình trong CI.
- Version hoặc revision để biết môi trường đang áp dụng cấu hình nào.

Không nên sao chép toàn bộ file production thành một file riêng rồi chỉnh thủ công. Cách đó dễ tạo sai lệch không được kiểm soát. Thay vào đó, giữ phần chung trong template và chỉ khai báo những khác biệt cần thiết.

Production cần các kiểm tra chặt hơn, ví dụ:

- Không cho phép debug mode hoặc sample credential.
- Bắt buộc TLS cho kết nối nhạy cảm.
- Không cho phép endpoint localhost hoặc host test.
- Không cho phép wildcard origin hoặc quyền IAM quá rộng nếu policy không chấp nhận.
- Bắt buộc cấu hình backup, retention và telemetry cho dữ liệu hoặc dịch vụ quan trọng.

## 9. Phân biệt configuration và secret

Configuration mô tả hành vi và tham số của dịch vụ. Secret là dữ liệu nhạy cảm dùng để xác thực, ký, mã hóa hoặc cấp quyền.

| Configuration thông thường | Secret |
|---|---|
| Timeout, retry count, pool size | Database password |
| Public service endpoint | API token hoặc OAuth client secret |
| Log level và feature flag | Private key và signing key |
| Replica min/max | Credential của service account |
| Tên region hoặc namespace | Encryption key hoặc recovery key |
| Certificate expiry metadata | Private certificate material |

Một số thông tin cần phân loại theo ngữ cảnh. Public certificate hoặc key identifier có thể không phải secret, trong khi private key luôn cần được bảo vệ. Connection string có thể chứa username/password và do đó phải được xử lý như secret.

Không nên đặt secret trực tiếp trong source code, Docker image, manifest Git, file log, ticket, ảnh chụp màn hình hoặc tài liệu hướng dẫn. Thay vào đó, ứng dụng nhận reference tới secret store hoặc cơ chế injection được kiểm soát.

## 10. Vòng đời của secret

Secret cần được quản lý xuyên suốt vòng đời:

1. **Create:** tạo qua hệ thống được phê duyệt, dùng độ mạnh và thuật toán phù hợp.
2. **Store:** lưu trong secret manager hoặc kho bảo vệ có mã hóa và kiểm soát truy cập.
3. **Grant access:** cấp quyền tối thiểu cho workload hoặc vai trò cần dùng.
4. **Retrieve:** lấy secret qua danh tính workload hoặc cơ chế injection được kiểm soát.
5. **Use:** sử dụng trong bộ nhớ hoặc kênh an toàn, hạn chế ghi ra đĩa và log.
6. **Rotate:** thay secret theo chu kỳ hoặc khi có sự kiện yêu cầu.
7. **Revoke:** thu hồi credential cũ sau khi xác nhận consumer đã chuyển đổi.
8. **Audit and retire:** lưu dấu vết truy cập, xóa bản sao không còn cần và xác nhận không còn consumer sử dụng.

Secret manager thường cung cấp mã hóa, access policy, audit log và version. Tuy nhiên, việc dùng secret manager không tự động làm hệ thống an toàn nếu workload có quyền đọc toàn bộ secrets hoặc secret bị ghi ra log sau khi lấy.

### Quyền truy cập và danh tính workload

Ưu tiên danh tính workload hoặc cơ chế cấp credential ngắn hạn thay vì chia sẻ một mật khẩu tĩnh giữa nhiều dịch vụ. Nếu một service account bị lộ, quyền và phạm vi ảnh hưởng cần được giới hạn.

Mỗi secret nên có:

- Owner chịu trách nhiệm.
- Danh sách workload hoặc role được phép truy cập.
- Mục đích và môi trường sử dụng.
- Version và thời điểm tạo.
- Chính sách rotation hoặc expiration.
- Cách thu hồi và xác minh sau thu hồi.

Không nên dùng cùng một secret cho development, staging và production. Tách biệt môi trường giúp giới hạn tác động khi một credential bị lộ.

## 11. Rotation và xử lý secret hết hạn

Rotation thay credential cũ bằng credential mới. Quy trình cần bảo đảm consumer chuyển đổi mà không tạo khoảng thời gian mất kết nối ngoài dự kiến.

Một cách rotation có kiểm soát:

1. Tạo secret mới trong secret manager.
2. Cấp quyền cho workload hoặc consumer cần chuyển đổi.
3. Cập nhật reference hoặc phát hành revision cấu hình mới.
4. Xác minh consumer đã đọc và sử dụng version mới.
5. Theo dõi lỗi xác thực và kết nối trong thời gian chuyển tiếp.
6. Thu hồi secret cũ khi không còn consumer sử dụng.
7. Ghi nhận kết quả và cập nhật lịch rotation.

Nếu hệ thống chỉ cho phép một credential hoạt động tại một thời điểm, cần có kế hoạch phối hợp giữa bên cấp credential và consumer. Nếu có thể, dùng giai đoạn overlap với hai credential hợp lệ để giảm rủi ro cutover.

Certificate cũng cần được theo dõi ngày hết hạn, chain, hostname và khả năng gia hạn. Một chứng chỉ hợp lệ về ngày tháng nhưng không khớp hostname hoặc thiếu intermediate certificate vẫn có thể khiến kết nối TLS thất bại.

Không nên ghi giá trị secret cũ hoặc mới vào log để chứng minh rotation. Có thể ghi version, fingerprint không nhạy cảm, thời điểm và trạng thái xác minh.

## 12. Kiểm tra secret mà không làm lộ giá trị

Kiểm tra secret nên xác nhận khả năng sử dụng và quyền truy cập, không in nội dung bí mật.

Có thể kiểm tra:

- Reference tồn tại và trỏ tới đúng secret/version.
- Workload identity có quyền đọc đúng secret cần thiết.
- Secret chưa hết hạn hoặc bị thu hồi.
- Certificate còn hiệu lực, đúng hostname và có chain phù hợp.
- Credential có thể xác thực với dependency bằng một phép thử tối thiểu.
- Rotation mới đã được consumer sử dụng.
- Audit log ghi nhận truy cập từ workload mong đợi.

Thông báo nên có dạng “không đọc được secret reference payment-db/production” hoặc “credential version hiện tại không xác thực được với database”. Không hiển thị password, token hoặc nội dung certificate private key.

Tránh dùng checksum đơn giản của secret trong log để so sánh nếu secret có entropy thấp hoặc có thể bị đoán. Nếu cần đối chiếu version, dùng version ID hoặc fingerprint được thiết kế cho mục đích đó và không tiết lộ nội dung.

## 13. Kiểm soát secret trong CI/CD

CI/CD là một nơi dễ vô tình làm lộ secret vì pipeline thường có quyền truy cập repository, artifact, runner và môi trường triển khai.

Các kiểm soát nên có:

- Secret scanning trên commit và pull request.
- Chặn secret bị đưa vào repository hoặc artifact.
- Dùng secret injection ở runtime hoặc short-lived credentials.
- Giới hạn job nào có quyền truy cập secret và environment nào được phép.
- Không in environment variables hoặc toàn bộ cấu hình khi debug pipeline.
- Mask giá trị nhạy cảm trong log, đồng thời không dựa hoàn toàn vào masking nếu script có thể biến đổi giá trị.
- Dùng runner đáng tin cậy và kiểm soát quyền truy cập artifact.
- Audit ai đã thay đổi secret reference và pipeline nào đã sử dụng.
- Thu hồi credential khi phát hiện lộ hoặc runner bị xâm nhập.

Không nên đưa secret vào build argument hoặc layer của container image vì giá trị có thể tồn tại trong image history hoặc cache. Image nên chứa ứng dụng và metadata không nhạy cảm; secret được cung cấp lúc triển khai hoặc runtime.

## 14. Dynamic configuration và feature flags

Một số cấu hình được thay đổi khi dịch vụ đang chạy, chẳng hạn rate limit, feature flag, ngưỡng cảnh báo hoặc tỷ lệ rollout. Dynamic configuration giúp phản ứng nhanh nhưng cũng tạo thêm rủi ro nếu giá trị không được kiểm tra.

Mỗi thay đổi dynamic config nên:

- Có schema và rule validation giống cấu hình lúc khởi động.
- Có version hoặc revision để truy vết.
- Có owner và quyền thay đổi.
- Được kiểm tra trước khi phát tới instance.
- Có phạm vi rollout hoặc khả năng canary.
- Có thời gian hiệu lực và cơ chế rollback.
- Ghi nhận kết quả áp dụng của từng instance.

Nếu một instance không thể áp dụng cấu hình mới, cần xác định giữ giá trị cũ hay ngừng nhận traffic. Với cấu hình critical, không nên để các instance dùng những giá trị khác nhau mà không có hiển thị và kiểm soát.

Feature flag cần có owner, mục đích, trạng thái mặc định, điều kiện bật và ngày review. Flag tạm thời cần được dọn khi rollout kết thúc. Một flag bật nhầm trong production có thể làm lộ chức năng chưa sẵn sàng hoặc thay đổi hành vi của luồng nghiệp vụ.

## 15. Phát hiện cấu hình sai lệch trong runtime

Sau khi startup validation thành công, cấu hình vẫn có thể trở nên không hợp lệ do secret hết hạn, certificate gần hết hạn, remote config thay đổi hoặc dependency đổi endpoint.

Các tín hiệu nên theo dõi:

- Config revision đang được mỗi instance sử dụng.
- Thời điểm cấu hình được tải và lần cập nhật gần nhất.
- Số lần reload thất bại.
- Secret version và thời hạn hiệu lực, không phải nội dung secret.
- Certificate expiry và lỗi handshake.
- Lỗi xác thực tới dependency.
- Giá trị runtime vượt giới hạn đã định nghĩa.
- Số instance đang dùng revision cũ hoặc không đồng nhất.

Không nên tạo metric label chứa secret, token, user ID nhạy cảm hoặc toàn bộ config value. Dùng tên key, revision, nguồn và trạng thái kiểm tra đã được làm sạch.

Nếu cấu hình thay đổi nhưng không thể áp dụng an toàn, hệ thống cần có chính sách rõ: giữ revision cũ, quay về version trước hoặc đánh dấu instance không ready. Tránh cập nhật một phần các key liên quan khiến cấu hình rơi vào trạng thái không nhất quán.

## 16. Ví dụ: cấu hình database production không hợp lệ

Một dịch vụ sử dụng database để lưu giao dịch. Trong file cấu hình production, database URL được cung cấp đúng nhưng pool maximum đặt thành 500, trong khi database chỉ phân bổ 100 connection cho dịch vụ. Retry count cũng đặt quá cao và timeout không có đơn vị thống nhất.

Ứng dụng có thể khởi động thành công vì parser chỉ kiểm tra biến tồn tại. Khi traffic tăng, nhiều instance cùng mở connection, database cạn giới hạn và request timeout. Retry tiếp tục làm tăng tải, khiến sự cố lan rộng.

Một bộ validation tốt cần:

1. Kiểm tra database URL có scheme, host và database name hợp lệ.
2. Xác nhận credential được lấy từ secret manager và workload có quyền đọc.
3. Kiểm tra pool maximum theo số instance và quota tổng được cấp.
4. Kiểm tra timeout có đơn vị, nằm trong khoảng cho phép và phù hợp với ngân sách request.
5. Giới hạn retry và backoff để tránh retry storm.
6. Kiểm tra kết nối tối thiểu trước khi instance được đánh dấu ready.
7. Theo dõi connection usage, timeout và lỗi xác thực sau triển khai.

Nếu validation phát hiện tổng pool có thể vượt quota, pipeline hoặc startup phải từ chối cấu hình với thông báo chỉ rõ key và giới hạn. Không cần hiển thị connection string hoặc password trong lỗi.

## 17. Ví dụ: secret rotation không hoàn tất

Một dịch vụ dùng credential để gọi Payment API. Nhóm tạo credential mới và cập nhật secret manager, nhưng một số instance vẫn giữ giá trị cũ trong cache. Sau khi credential cũ bị thu hồi, các instance đó bắt đầu trả lỗi xác thực.

Để phát hiện sớm, cần theo dõi version secret mà mỗi instance đang sử dụng, kết quả refresh và tỷ lệ lỗi xác thực. Quy trình rotation cần xác minh tất cả instance đã chuyển sang version mới trước khi thu hồi credential cũ.

Nếu một nhóm instance không cập nhật được, cần xác định chúng có thể tiếp tục dùng credential cũ trong thời gian overlap hay phải bị loại khỏi traffic. Runbook phải chỉ rõ cách kiểm tra version, làm mới secret an toàn và xác nhận dịch vụ phục hồi mà không in secret ra log.

## 18. Đưa configuration validation vào Operational Readiness Review

ORR cần xác nhận cấu hình quan trọng đã có schema, nguồn cung cấp, rule validation, owner và cách phát hiện lỗi trong runtime.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Inventory | Đã liệt kê cấu hình bắt buộc và optional chưa? | Configuration catalog, mô tả key và owner |
| Schema | Có kiểm tra presence, type, range, format và quan hệ không? | Schema, validation rule, CI result |
| Environment | Cấu hình production có policy riêng và nguồn chuẩn không? | Environment overlay, rendered config, policy report |
| Precedence | Có biết runtime lấy giá trị từ nguồn nào không? | Precedence document, config revision metadata |
| Startup | Giá trị critical sai có chặn readiness không? | Startup validation result, negative test |
| Dependency | Có xác minh cấu hình kết nối và khả năng truy cập dependency không? | Connection check, health/readiness evidence |
| Secrets | Secret được lưu, cấp quyền, rotate và revoke như thế nào? | Secret manager policy, access audit, rotation record |
| Exposure | Secret có bị đưa vào source, image, artifact, log hoặc ticket không? | Secret scan, pipeline review, log inspection |
| Runtime | Có phát hiện config revision cũ, reload lỗi và certificate expiry không? | Dashboard, alert rule, runtime status |
| Recovery | Có thể quay lại config/secret version trước an toàn không? | Rollback procedure, rotation runbook, test evidence |

Trước buổi review, Technical Owner nên chuẩn bị danh sách cấu hình critical, schema hoặc rule, kết quả CI, một lần kiểm thử giá trị sai, trạng thái secret access và bằng chứng rotation hoặc rollback phù hợp. Người review cần xác minh rằng báo cáo không làm lộ giá trị bí mật.

Nếu một secret chưa thể rotation hoặc một cấu hình chưa được validate tự động, hãy ghi rõ phạm vi, biện pháp tạm thời, owner và thời hạn xử lý. Một key có mặt không chứng minh rằng giá trị có thể sử dụng hoặc an toàn.

## 19. Những lỗi thường gặp

- **Chỉ kiểm tra key tồn tại:** giá trị có thể rỗng, placeholder hoặc sai định dạng.
- **Dùng default nguy hiểm:** ứng dụng âm thầm dùng endpoint hoặc credential mẫu trong production.
- **Không kiểm tra quan hệ giữa key:** từng giá trị riêng lẻ hợp lệ nhưng kết hợp lại gây cạn tài nguyên.
- **Không phân biệt môi trường:** cấu hình debug hoặc endpoint test lọt vào production.
- **Log toàn bộ configuration khi lỗi:** vô tình làm lộ token, password hoặc connection string.
- **Đưa secret vào image hoặc repository:** giá trị có thể tồn tại trong history, layer và cache.
- **Dùng chung credential giữa nhiều môi trường:** một lần lộ có thể ảnh hưởng nhiều hệ thống.
- **Rotation nhưng không kiểm tra consumer:** credential cũ bị thu hồi khi instance vẫn đang sử dụng.
- **Không theo dõi certificate expiry:** kết nối có thể đồng loạt thất bại khi chứng chỉ hết hạn.
- **Dynamic config không có rollback:** một giá trị sai được phân phối tới toàn bộ instance.
- **Coi scan thất bại là thành công:** thiếu dữ liệu kiểm tra không thể chứng minh cấu hình compliant.

## 20. Checklist kiểm tra cấu hình và secrets trước production

1. Đã lập inventory cấu hình và phân loại critical, operational, security-sensitive, optional, dynamic.
2. Mỗi key có mô tả, kiểu, đơn vị, range, nguồn, môi trường và owner.
3. Có kiểm tra presence, empty value, placeholder, type, format, enum và cross-field constraints.
4. Rule production chặn debug mode, endpoint test, credential mẫu và quyền không được phép.
5. Thứ tự ưu tiên giữa file, environment, runtime override và secret/config manager đã được xác định.
6. CI và pre-deployment kiểm tra schema, policy và rendered configuration.
7. Startup validation fail fast với cấu hình critical sai; readiness phản ánh khả năng nhận traffic.
8. Kiểm tra dependency không làm lộ connection string hoặc credential.
9. Secret được lưu trong hệ thống phù hợp, cấp quyền tối thiểu và tách biệt theo môi trường.
10. Có rotation, expiration, revoke và quy trình xử lý credential bị lộ.
11. Pipeline không in secret, không đóng gói secret vào image và có secret scanning.
12. Dynamic configuration có version, owner, validation, rollout và rollback.
13. Runtime theo dõi revision, reload failure, secret version và certificate expiry.
14. Có bằng chứng kiểm thử cấu hình thiếu, sai kiểu, ngoài range và secret không truy cập được.
15. Service profile và ORR liên kết tới catalog, dashboard, policy và runbook liên quan.

Kiểm tra cấu hình tốt giúp phát hiện lỗi trước khi chúng trở thành sự cố production. Khi từng giá trị có schema, nguồn chuẩn, owner và hành vi khi không hợp lệ, nhóm có thể triển khai nhất quán, bảo vệ secrets và chứng minh dịch vụ đã sẵn sàng vận hành bằng bằng chứng có thể kiểm tra.
