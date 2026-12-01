# Mô hình hóa môi trường phát triển, kiểm thử, tiền sản xuất và sản xuất

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một phần quan trọng của trải nghiệm này là cung cấp môi trường phù hợp cho từng giai đoạn của vòng đời phần mềm. Môi trường phát triển, kiểm thử, staging hoặc tiền sản xuất và production cần có mục đích, cấu hình, dữ liệu, quyền truy cập và mức kiểm soát được mô tả rõ.

Mô hình hóa môi trường không chỉ là tạo nhiều cluster hoặc đặt tên `dev`, `test`, `staging`, `prod`. Nhóm nền tảng cần xác định môi trường dùng để kiểm chứng điều gì, ai được sử dụng, tài nguyên được cô lập đến đâu, cấu hình nào khác nhau, dữ liệu nào được phép xuất hiện và artifact được chuyển qua các môi trường như thế nào. Một mô hình tốt giúp nhóm phát triển tự phục vụ mà vẫn giữ được khả năng tái lập, kiểm soát rủi ro và truy vết thay đổi.

## 1. Môi trường là gì trong IDP?

Môi trường (environment) là một phạm vi thực thi có cấu hình và quy tắc quản trị xác định, nơi một phiên bản phần mềm cùng các phụ thuộc của nó được triển khai và kiểm chứng. Môi trường có thể bao gồm:

- Compute: máy ảo, container, Kubernetes namespace hoặc serverless runtime.
- Network: subnet, ingress, egress, DNS, firewall và service connectivity.
- Data services: database, cache, queue, object storage và search.
- Identity và secrets: service account, workload identity, role, secret reference và certificate.
- Configuration: biến cấu hình, feature flags, endpoint và tham số runtime.
- Delivery: pipeline, deployment controller, artifact registry và release policy.
- Observability: log, metrics, tracing, dashboard, alert và runbook.
- Ownership: team, service, cost center, lifecycle và kênh hỗ trợ.

Trong IDP, môi trường nên là một đối tượng có định danh và metadata trong mô hình tài nguyên. Người dùng có thể yêu cầu tạo hoặc cập nhật môi trường thông qua portal, CLI hay API; workflow thực hiện các bước cấp phát; catalog ghi nhận môi trường, service và quan hệ liên quan.

### Phân biệt loại môi trường và instance môi trường

**Loại môi trường** mô tả mục đích và profile kiểm soát, ví dụ `development`, `test`, `staging` hoặc `production`. **Instance môi trường** là một môi trường cụ thể thuộc một team hoặc service, ví dụ `orders-api-staging` hoặc `team-commerce-dev`.

Phân biệt hai khái niệm này giúp tái sử dụng policy và template. Một profile `staging` có thể quy định network private, dữ liệu tổng hợp, logging đầy đủ và kiểm tra release; mỗi service có thể có một instance staging riêng. Profile xác định các nguyên tắc chung, còn instance lưu định danh, tài nguyên, owner và trạng thái cụ thể.

## 2. Mục đích của từng môi trường

Các tên và ranh giới môi trường có thể khác nhau giữa tổ chức. Điều quan trọng là mỗi môi trường phải có mục đích kiểm chứng và mức kiểm soát được công bố. Một mô hình thường gặp gồm:

| Môi trường | Mục đích chính | Người dùng thường gặp | Đặc điểm thường thấy |
|---|---|---|---|
| Development (dev) | Phát triển tính năng và thử nghiệm nhanh | Lập trình viên, nhóm phát triển | Cấp phát nhanh, dữ liệu giả lập hoặc tổng hợp, chi phí giới hạn, có thể dùng môi trường tạm |
| Test / QA | Kiểm thử chức năng, tích hợp, hồi quy và chất lượng | QA, developer, automation | Cấu hình kiểm thử ổn định, dữ liệu có thể tái tạo, kết quả test có thể truy vết |
| Staging | Kiểm chứng ứng dụng trong cấu hình gần production | Developer, QA, SRE, release owner | Tương đồng có chủ đích về runtime, network và delivery; dữ liệu được kiểm soát |
| Pre-production (pre-prod) | Diễn tập phát hành hoặc kiểm tra cuối trước production khi tổ chức cần một cổng riêng | Release manager, SRE, owner | Quy trình và kiểm soát gần production; có thể dùng cho rehearsal, migration hoặc performance test |
| Production (prod) | Phục vụ người dùng và xử lý workload thực | Người dùng cuối; nhóm vận hành theo quyền | Kiểm soát truy cập chặt, giám sát, backup, change management và yêu cầu độ tin cậy cao |

Không phải tổ chức nào cũng cần cả staging lẫn pre-production. Nhiều nơi dùng staging như môi trường kiểm chứng cuối cùng trước production. Nếu tách hai môi trường, cần nêu rõ pre-production kiểm chứng thêm điều gì, chẳng hạn diễn tập migration, kiểm tra quy trình release hoặc rehearsal khôi phục. Tạo thêm một môi trường mà không có mục đích riêng sẽ làm tăng chi phí và thời gian bảo trì.

### Development

Development tối ưu cho tốc độ phản hồi. Lập trình viên cần có thể tạo dịch vụ, chạy thử, thay đổi cấu hình và dọn dẹp tài nguyên nhanh. Môi trường có thể là local, shared development hoặc ephemeral environment theo nhánh/PR.

Development vẫn cần guardrail: quota, giới hạn chi phí, identity phù hợp, không dùng secret production và không truy cập dữ liệu nhạy cảm nếu không có cơ sở được phê duyệt. Tự do thử nghiệm không đồng nghĩa với quyền quản trị không giới hạn.

### Test / QA

Test tập trung vào tính đúng đắn và tương tác giữa các thành phần. Dữ liệu kiểm thử nên có thể tái tạo, bộ test có phiên bản và kết quả được liên kết với commit hoặc artifact. Khi cần kiểm thử tích hợp, môi trường phải có các phụ thuộc tương ứng hoặc test double được xác định rõ.

Test có thể cần nhiều profile: unit/integration test nhẹ trong pipeline, end-to-end test trên môi trường chia sẻ và performance test trong môi trường được cấp riêng. Không nên để một test phá hỏng dữ liệu hoặc tài nguyên mà team khác đang dùng.

### Staging

Staging dùng để kiểm chứng ứng dụng và quy trình triển khai trong điều kiện gần production. Những khác biệt quan trọng như runtime, network path, identity, storage class hoặc cấu hình proxy cần được hiểu và ghi nhận. Staging không nhất thiết phải có cùng quy mô hoặc dữ liệu thật như production, nhưng khác biệt phải được đánh giá để tránh kết quả kiểm thử gây hiểu nhầm.

### Pre-production

Pre-production là lựa chọn khi cần một bước diễn tập cuối với kiểm soát tương tự production. Có thể dùng để kiểm tra migration, cutover, rollback, capacity hoặc runbook. Nếu staging đã đáp ứng các mục tiêu này, việc thêm pre-production có thể không đem lại giá trị tương xứng.

### Production

Production phục vụ người dùng thật và có tác động trực tiếp đến hoạt động của tổ chức. Mọi thay đổi cần tuân theo quy trình release, quyền truy cập, giám sát, backup, bảo vệ dữ liệu và ứng phó sự cố. IDP có thể tự động hóa quy trình production, nhưng cần giữ các checkpoint, approval và audit mà tổ chức yêu cầu.

## 3. Luồng promotion giữa các môi trường

Một luồng phổ biến là đưa thay đổi từ development qua test, staging hoặc pre-production rồi tới production. Đây là luồng promotion, trong đó artifact đã được build và xác minh được chuyển tới môi trường tiếp theo.

```mermaid
flowchart LR
    DEV["Development<br/>Tạo và thử tính năng"] --> TEST["Test / QA<br/>Kiểm thử tự động"]
    TEST --> STAGE["Staging<br/>Kiểm chứng gần production"]
    STAGE --> PRE["Pre-production<br/>Rehearsal nếu cần"]
    PRE --> PROD["Production<br/>Phục vụ người dùng"]
    TEST -. "lỗi cần sửa" .-> DEV
    STAGE -. "không đạt" .-> DEV
    PRE -. "không đạt" .-> DEV
```

Luồng này là mô hình tham khảo, không phải quy trình bắt buộc cho mọi thay đổi. Hotfix, thay đổi cấu hình hoặc tài nguyên có thể có đường đi khác, nhưng vẫn cần policy xác định điều kiện, kiểm tra và dấu vết thực thi.

### Build once, promote the same artifact

Một nguyên tắc hữu ích là build artifact một lần từ source revision đã xác định, sau đó promote cùng artifact qua các môi trường. Không nên build lại image riêng cho staging và production từ cùng một tag có thể thay đổi, vì hai môi trường có thể chạy các nội dung khác nhau dù tên version giống nhau.

Artifact nên được định danh bất biến, ví dụ bằng digest của container image hoặc checksum của package. Mỗi lần promotion cần ghi nhận:

- Source commit hoặc source revision.
- Artifact ID và digest.
- Pipeline run và kết quả kiểm tra.
- Môi trường đích và phiên bản cấu hình.
- Người hoặc hệ thống khởi tạo promotion.
- Approval và policy decision nếu có.
- Thời điểm triển khai và kết quả xác minh.

Điều này giúp truy vết chính xác artifact nào đang chạy ở từng môi trường và hỗ trợ điều tra khi có lỗi.

### Cấu hình khác nhau, artifact không đổi

Mỗi môi trường có thể cần endpoint, replica count, resource profile, feature flag hoặc mức logging khác nhau. Những khác biệt đó nên được quản lý như cấu hình môi trường có phiên bản, không nên sửa nội dung artifact sau khi build.

Secret được tham chiếu qua secret manager hoặc workload identity; không nhúng secret vào image hoặc artifact. Cấu hình có ảnh hưởng đến hành vi cần được review và ghi nhận để có thể tái tạo deployment.

## 4. Tính tương đồng và khác biệt giữa các môi trường

Staging và production thường cần tương đồng ở những yếu tố có thể làm thay đổi hành vi ứng dụng. Tuy nhiên, sao chép toàn bộ production sang mọi môi trường thường không khả thi và có thể làm tăng chi phí, rủi ro dữ liệu hoặc độ phức tạp vận hành.

### Những yếu tố nên tương đồng

- Runtime, framework và phiên bản nền tảng.
- Container base image và cơ chế khởi chạy.
- Cách quản lý identity và secret reference.
- Network path, DNS, TLS và proxy ở những điểm ảnh hưởng đến ứng dụng.
- Database engine/version và cách kết nối nếu đây là yếu tố tương thích.
- Cơ chế triển khai, health check và rollback.
- Logging, metrics, tracing và cách thu thập telemetry.
- Policy quan trọng như encryption, network boundary và image verification.

### Những yếu tố có thể khác nhau

- Quy mô compute và số replica.
- Dung lượng dữ liệu và thời gian lưu trữ.
- Mức độ dự phòng hoặc số vùng triển khai.
- Tải và số lượng người dùng mô phỏng.
- Endpoint của dịch vụ phụ thuộc.
- Quyền truy cập và mức approval.
- Mức chi tiết telemetry hoặc sampling, nếu không làm mất tín hiệu cần kiểm chứng.

Những khác biệt này phải được công bố và đánh giá theo mục tiêu test. Ví dụ, staging có thể ít replica hơn production; điều đó phù hợp để kiểm tra chức năng nhưng không đủ để xác nhận khả năng chịu tải hoặc failover đa vùng.

### Environment parity có mục đích

Environment parity không có nghĩa mọi môi trường phải giống hệt nhau. Nó có nghĩa những khác biệt có thể ảnh hưởng đến kết quả cần được giảm thiểu, đo lường hoặc kiểm tra riêng. Nhóm cần xác định mục tiêu kiểm chứng trước khi quyết định mức tương đồng.

Một bài kiểm tra tương thích database có thể cần cùng engine version nhưng không cần cùng dung lượng production. Một bài performance test có thể cần profile compute gần production nhưng dùng dữ liệu tổng hợp. Một bài kiểm tra quyền có thể cần identity và policy giống production dù chạy trên tài nguyên nhỏ hơn.

## 5. Cô lập môi trường và phạm vi chia sẻ

Mức độ cô lập quyết định một team có thể ảnh hưởng tới team khác hay không. Cô lập có thể được áp dụng ở nhiều lớp:

- **Account/project/subscription:** tách ranh giới quản trị cloud.
- **Cluster:** tách control plane hoặc phạm vi vận hành Kubernetes.
- **Namespace:** phân vùng workload, quota và policy trong cùng cluster.
- **Network:** subnet, security group, network policy và routing.
- **Identity:** role, service account và workload identity riêng.
- **Data:** database/schema/bucket riêng, quyền truy cập và encryption.
- **Pipeline và secret:** tách quyền, credential và biến môi trường.

Không phải môi trường nào cũng cần một cluster riêng. Namespace có thể đủ cho workload development có rủi ro thấp nếu network, RBAC, quota và admission policy được cấu hình đúng. Production hoặc workload có yêu cầu cách ly cao có thể cần account, cluster hoặc network boundary riêng.

### Môi trường dùng chung và môi trường riêng

| Mô hình | Ưu điểm | Rủi ro / giới hạn | Phù hợp khi |
|---|---|---|---|
| Shared environment | Tiết kiệm tài nguyên, dễ quản lý tập trung | Test có thể va chạm dữ liệu, quota hoặc lịch triển khai | Dev/test có mức rủi ro thấp và có quy tắc chia sẻ |
| Per-team environment | Team tự chủ và ít ảnh hưởng chéo | Tốn tài nguyên và cần quản lý vòng đời | Team có nhu cầu phát triển liên tục |
| Per-service environment | Cô lập cấu hình và dependency của từng service | Số lượng môi trường tăng nhanh | Service có yêu cầu độc lập hoặc criticality khác nhau |
| Ephemeral environment | Tạo theo nhu cầu, tự thu hồi sau khi dùng | Cần quản lý TTL, chi phí và dữ liệu | Review app, feature branch và kiểm thử ngắn hạn |

### Tránh chia sẻ trạng thái không an toàn

Nếu nhiều test cùng dùng một database hoặc queue, chúng có thể ghi đè dữ liệu và gây lỗi khó tái hiện. Có thể cô lập bằng database/schema riêng, tenant ID, queue prefix hoặc dataset riêng. Cần kiểm tra rằng isolation thực sự được enforce ở lớp dữ liệu, không chỉ dựa vào tên resource.

## 6. Quản lý cấu hình theo môi trường

Cấu hình cần được tách khỏi artifact và quản lý theo nguồn có thẩm quyền. Một mô hình thường dùng gồm:

- Cấu hình chung cho mọi môi trường.
- Overlay hoặc profile riêng cho từng môi trường.
- Secret reference và identity binding.
- Policy kiểm tra giá trị hợp lệ.
- Version và lịch sử thay đổi.

Ví dụ cấu hình khai báo:

```yaml
service: orders-api
environmentProfiles:
  development:
    replicas: 1
    logLevel: debug
    databaseRef: orders-db-dev
    publicIngress: false
  staging:
    replicas: 2
    logLevel: info
    databaseRef: orders-db-staging
    publicIngress: false
  production:
    replicas: 4
    logLevel: info
    databaseRef: orders-db-production
    publicIngress: true
    backupPolicy: production-standard
```

Đây là ví dụ minh họa. Cấu hình thật cần xác định schema, giá trị cho phép, nguồn secret và policy cho từng môi trường. Không lưu mật khẩu hoặc token trực tiếp trong file cấu hình; `databaseRef` nên là định danh hoặc tham chiếu tới tài nguyên/secret được quản lý.

### Thay đổi cấu hình cũng là thay đổi cần kiểm soát

Một thay đổi replica, ingress, database endpoint hoặc feature flag có thể làm thay đổi hành vi và chi phí. Cấu hình nên được review, version hóa và liên kết với deployment. Production cần quy tắc approval và audit phù hợp; development có thể cho phép tự phục vụ rộng hơn trong quota.

Không nên dùng cùng một credential ở mọi môi trường. Mỗi môi trường nên có identity và secret scope riêng để sự cố hoặc lộ credential ở development không tự động mở quyền sang production.

## 7. Quản lý dữ liệu giữa các môi trường

Dữ liệu là một trong những khác biệt quan trọng nhất giữa dev/test/staging và production. Dữ liệu production có thể chứa thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu chịu ràng buộc pháp lý. Không nên sao chép dữ liệu production nguyên trạng sang môi trường ít kiểm soát hơn.

Các lựa chọn thường gặp:

- **Synthetic data:** dữ liệu giả lập được tạo theo schema và phân phối phù hợp.
- **Seed data:** tập dữ liệu nhỏ, cố định để tái tạo test case.
- **Masked data:** dữ liệu được biến đổi để giảm khả năng nhận diện cá nhân hoặc thông tin nhạy cảm.
- **Tokenized data:** giá trị nhạy cảm được thay bằng token và chỉ hệ thống được phép mới có thể ánh xạ lại.
- **Sanitized snapshot:** bản sao đã qua kiểm tra, loại bỏ hoặc biến đổi trường nhạy cảm theo quy trình được phê duyệt.

Chọn phương pháp theo mục tiêu kiểm thử và phân loại dữ liệu. Masking không tự động bảo đảm dữ liệu đã vô danh hoàn toàn; cần đánh giá khả năng tái nhận diện và các trường có thể kết hợp với nhau.

### Quy trình tạo và làm mới dữ liệu test

Một quy trình an toàn có thể gồm:

1. Xác định mục đích test và trường dữ liệu thực sự cần.
2. Chọn synthetic data hoặc nguồn dữ liệu được phép sử dụng.
3. Áp dụng masking/tokenization theo policy nếu dữ liệu bắt nguồn từ production.
4. Kiểm tra dữ liệu sau biến đổi và quyền truy cập.
5. Gắn nhãn dataset, phiên bản, nguồn và thời hạn sử dụng.
6. Làm mới hoặc thu hồi dữ liệu theo retention policy.

Không nên đưa production credential hoặc endpoint production vào test chỉ để dữ liệu có vẻ giống thật. Môi trường test cần phụ thuộc và quyền riêng, có thể dùng stub hoặc sandbox cho dịch vụ bên ngoài.

## 8. Ephemeral environments và preview environments

Ephemeral environment là môi trường được tạo trong thời gian ngắn cho một mục đích cụ thể, ví dụ một pull request, feature branch hoặc buổi kiểm thử. Khi mục đích kết thúc, môi trường được thu hồi tự động theo TTL hoặc sự kiện đóng PR.

Một luồng preview environment có thể là:

```mermaid
flowchart TD
    PR["Pull request opened"] --> REQUEST["IDP nhận yêu cầu môi trường tạm"]
    REQUEST --> POLICY["Kiểm tra quota, quyền và TTL"]
    POLICY --> CREATE["Tạo namespace / dependency tạm"]
    CREATE --> DEPLOY["Deploy artifact của PR"]
    DEPLOY --> URL["Trả preview URL và trạng thái"]
    URL --> REVIEW["Review và kiểm thử"]
    REVIEW --> CLOSE["PR merged / closed hoặc TTL hết hạn"]
    CLOSE --> CLEAN["Thu hồi tài nguyên và dữ liệu tạm"]
    CLEAN --> REPORT["Ghi kết quả cleanup và chi phí"]
```

Ephemeral environment giúp review giao diện và tích hợp trong bối cảnh gần thực tế, nhưng cần giới hạn:

- TTL mặc định và khả năng gia hạn có kiểm soát.
- Quota theo team hoặc số lượng PR đồng thời.
- Không cấp quyền production hoặc dùng dữ liệu nhạy cảm.
- Giới hạn tài nguyên và network exposure.
- Tên resource có định danh duy nhất theo PR.
- Cleanup idempotent và có cơ chế phát hiện tài nguyên mồ côi.
- Chi phí dự kiến và cảnh báo khi môi trường tồn tại quá lâu.

Không nên giả định sự kiện đóng PR luôn đến được IDP. Reconciliation định kỳ cần tìm môi trường đã hết hạn hoặc không còn owner và thu hồi theo policy.

## 9. Promotion, migration và rollback

Promotion giữa môi trường cần có điều kiện đầu vào và bằng chứng kiểm tra. Một release có thể cần test pass, image scan, approval, thay đổi database tương thích và xác nhận capacity trước khi được promote.

### Promotion theo artifact và cấu hình

Artifact nên giữ nguyên digest qua các môi trường; cấu hình môi trường được cung cấp riêng. Mỗi lần promotion tạo một record gắn artifact, environment, config revision, policy result và người/automation khởi tạo.

Điều này giúp trả lời:

- Artifact nào đang chạy ở staging và production?
- Hai môi trường đang khác nhau ở cấu hình nào?
- Test và security scan nào đã chạy trên artifact này?
- Ai đã phê duyệt promotion production?
- Có thể quay lại artifact hoặc config revision nào?

### Database migration

Database migration cần được xem xét riêng vì thay đổi schema có thể ảnh hưởng phiên bản ứng dụng cũ và mới. Một chiến lược an toàn thường dùng là expand-and-contract:

1. Thêm cấu trúc mới theo cách vẫn tương thích với ứng dụng hiện tại.
2. Triển khai ứng dụng có thể đọc/ghi theo cấu trúc mới trong giai đoạn chuyển tiếp.
3. Chuyển dữ liệu hoặc backfill nếu cần.
4. Xác minh không còn consumer dùng cấu trúc cũ.
5. Loại bỏ cấu trúc cũ trong một release sau.

Không phải migration nào cũng có thể rollback đơn giản. Trước khi production migration, cần xác định backup, restore point, thời gian lock, dung lượng, tác động tới traffic và phương án xử lý nếu migration dừng giữa chừng.

### Rollback ứng dụng và cấu hình

Rollback ứng dụng có thể là deploy lại artifact trước đó. Rollback cấu hình có thể khôi phục config revision cũ. Tuy nhiên, rollback chỉ an toàn khi artifact cũ tương thích với trạng thái dữ liệu và API hiện tại. Vì vậy, cần kiểm thử tương thích ngược và xác định rõ điều kiện rollback trước khi phát hành.

## 10. Quyền truy cập và policy theo môi trường

Môi trường khác nhau cần mức quyền khác nhau. Developer có thể tự triển khai development trong quota; staging có thể cần service owner hoặc pipeline identity; production thường giới hạn quyền trực tiếp và ưu tiên deployment qua pipeline được kiểm soát.

| Hành động | Development | Test / Staging | Production |
|---|---|---|---|
| Tạo tài nguyên | Self-service trong quota | Theo profile và policy | Qua workflow được phê duyệt |
| Thay đổi cấu hình | Linh hoạt trong giới hạn | Review theo mức ảnh hưởng | Approval và audit theo change policy |
| Truy cập dữ liệu | Synthetic hoặc dữ liệu dev | Dataset đã kiểm soát | Theo quyền nghiệp vụ và nguyên tắc tối thiểu |
| Truy cập shell/console | Có thể cấp cho developer theo policy | Giới hạn theo vai trò | Rất hạn chế, có audit và thời hạn |
| Secret | Scope riêng cho dev | Secret riêng cho test | Secret production qua secret manager và identity chuyên biệt |
| Xóa tài nguyên | Có thể tự phục vụ trong quota | Theo owner và retention | Theo change/decommission workflow |

Bảng này là ví dụ; quyền cụ thể phải dựa trên mô hình tổ chức. Không nên dùng tên môi trường làm cơ chế bảo mật duy nhất. Backend cần xác thực principal, resource, action và context; policy phải được thực thi ở API và lớp thực thi.

### Tách biệt identity và secret

Mỗi môi trường nên dùng workload identity hoặc service account riêng. Một service chạy trong development không nên có credential cho database production. Nếu pipeline cần promote artifact, quyền deploy production chỉ nên được cấp cho identity của pipeline hoặc controller theo phạm vi và thời hạn đã định.

Secret cần có scope, rotation và audit riêng. Không tái sử dụng secret giữa môi trường để tiện cấu hình; việc đó làm tăng phạm vi ảnh hưởng khi credential bị lộ.

## 11. Quản lý vòng đời và drift môi trường

Môi trường có thể được tạo, cập nhật, tạm dừng, làm mới và ngừng sử dụng. IDP cần ghi nhận owner, mục đích, profile, thời hạn và trạng thái tài nguyên để tránh môi trường mồ côi hoặc cấu hình không còn được hỗ trợ.

Một mô hình vòng đời có thể gồm:

- `REQUESTED`: đã gửi yêu cầu tạo.
- `PROVISIONING`: đang cấp phát tài nguyên.
- `READY`: đạt điều kiện sẵn sàng.
- `DEGRADED`: một phần phụ thuộc hoặc cấu hình không khỏe.
- `SUSPENDED`: tạm dừng theo policy hoặc yêu cầu owner.
- `DECOMMISSIONING`: đang thu hồi tài nguyên.
- `DECOMMISSIONED`: đã thu hồi và lưu metadata lịch sử.

Trạng thái này mô tả vòng đời môi trường, tách biệt với trạng thái deployment hoặc health của từng service. Một môi trường có thể `READY` nhưng một deployment bên trong đang lỗi; catalog cần biểu diễn hai cấp trạng thái riêng.

### Drift detection

Drift xảy ra khi cấu hình thực tế khác cấu hình mong muốn do thay đổi thủ công, automation khác hoặc provider update. Controller có thể so sánh desired/effective state với observed state và quyết định:

- Tự động reconcile với thay đổi an toàn.
- Cảnh báo và yêu cầu owner review.
- Chuyển sang approval khi thay đổi ảnh hưởng production.
- Ghi nhận ngoại lệ có thời hạn nếu thay đổi được chấp thuận.

Không nên ghi đè mọi thay đổi thủ công mà không xét ownership của field và rủi ro. Cần lưu config revision, thời điểm quan sát và audit để giải thích tại sao môi trường bị thay đổi.

### Decommission an toàn

Trước khi thu hồi môi trường, workflow nên xác minh owner, dependency, dữ liệu, backup, retention và consumer còn hoạt động. Với môi trường tạm, cleanup có thể tự động sau TTL; với staging hoặc production, cần quy trình xác nhận riêng. Nếu cleanup thất bại một phần, IDP cần lưu danh sách tài nguyên còn tồn tại và tiếp tục xử lý thay vì đánh dấu đã xóa toàn bộ.

## 12. Mô hình metadata cho môi trường

Một environment entity có thể lưu metadata như sau:

```yaml
apiVersion: platform.example/v1
kind: Environment
metadata:
  name: orders-api-staging
  id: env-73a1
  owner: team-commerce
  service: orders-api
spec:
  type: staging
  profile: standard-staging-v2
  region: region-a
  artifactPolicy: immutable-promotion
  dataProfile: synthetic-or-masked
  accessProfile: team-and-pipeline
  ttl: null
  dependencies:
    - resource: orders-db-staging
    - resource: orders-queue-staging
status:
  phase: Ready
  configRevision: 18
  lastReconciledAt: "2026-12-01T09:30:00Z"
```

Đây là ví dụ mô hình dữ liệu, không phải schema bắt buộc. `type` mô tả mục đích; `profile` tham chiếu cấu hình chuẩn; `dataProfile` cho biết loại dữ liệu; `accessProfile` xác định mô hình truy cập; `dependencies` liên kết tới tài nguyên khác. `status` phản ánh trạng thái môi trường, còn trạng thái deployment của service nên được theo dõi riêng.

Metadata nên có source of truth và owner rõ ràng. Khi owner, profile hoặc dependency thay đổi, IDP cần ghi lịch sử và đồng bộ với service catalog. Với ephemeral environment, cần thêm expiry time và liên kết PR hoặc request tạo môi trường.

## 13. Đo lường chất lượng môi trường

Nhóm nền tảng nên đo cả tốc độ cấp phát, độ tin cậy và chi phí vòng đời.

| Chỉ số | Ý nghĩa |
|---|---|
| Environment provisioning time | Thời gian từ yêu cầu đến khi môi trường đạt `READY` |
| Environment availability | Tỷ lệ thời gian môi trường có thể phục vụ mục đích đã định |
| Configuration drift rate | Tỷ lệ môi trường có sai lệch so với cấu hình mục tiêu |
| Environment reuse rate | Mức tái sử dụng môi trường dùng chung thay vì tạo mới |
| Ephemeral cleanup success | Tỷ lệ môi trường tạm được thu hồi đúng hạn |
| Orphan environment count | Số môi trường không có owner hoặc không còn liên kết hợp lệ |
| Cost per environment | Chi phí theo team, service, loại và thời gian tồn tại |
| Promotion success rate | Tỷ lệ promotion hoàn tất qua các checkpoint |
| Environment-related incident rate | Sự cố do khác biệt cấu hình, dữ liệu hoặc quyền giữa môi trường |

Metric cần được phân tích theo loại môi trường. Thời gian cấp phát dev có thể là mục tiêu trải nghiệm; availability của production là mục tiêu độ tin cậy; cleanup success quan trọng với ephemeral environment. Gộp mọi môi trường vào một con số có thể che mất vấn đề ở nhóm quan trọng.

## 14. Những lỗi mô hình hóa thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Tạo nhiều môi trường nhưng không có mục đích khác nhau | Tăng chi phí và công việc vận hành | Xác định mục tiêu kiểm chứng cho từng loại |
| Coi staging phải giống production ở mọi chi tiết | Chi phí cao và khó duy trì | Chọn parity theo yếu tố ảnh hưởng đến kết quả kiểm thử |
| Build lại artifact ở từng môi trường | Nội dung chạy có thể khác nhau dù cùng release | Build once, promote cùng artifact digest |
| Dùng chung secret giữa dev và prod | Mở rộng phạm vi ảnh hưởng khi lộ credential | Tách identity và secret scope |
| Sao chép production data nguyên trạng sang test | Rủi ro riêng tư và tuân thủ | Synthetic, masking hoặc sanitized dataset |
| Không giới hạn ephemeral environment | Tài nguyên và chi phí tồn đọng | TTL, quota, cleanup và orphan reconciliation |
| Dùng chung test data không cô lập | Test ảnh hưởng lẫn nhau và khó tái hiện | Dataset/schema/tenant riêng hoặc reset có kiểm soát |
| Chỉ dựa vào tên `prod` để bảo vệ | Có thể gọi API trực tiếp vượt qua giao diện | Enforce authorization và policy ở backend |
| Xóa môi trường mà không kiểm tra dependency | Mất dữ liệu hoặc làm hỏng consumer | Dependency review, backup và decommission workflow |

## Câu hỏi tự kiểm tra

1. Loại môi trường và instance môi trường khác nhau như thế nào?
2. Mỗi môi trường dev, test, staging, pre-production và production phục vụ mục tiêu kiểm chứng nào?
3. Khi nào tổ chức cần cả staging và pre-production, và khi nào một môi trường là đủ?
4. Vì sao nên build artifact một lần và promote cùng digest qua các môi trường?
5. Những yếu tố nào cần parity và những yếu tố nào có thể khác nhau theo mục đích kiểm thử?
6. Khi nào namespace isolation đủ và khi nào cần account, cluster hoặc network boundary riêng?
7. Dữ liệu nào được phép dùng trong test và quy trình masking/synthetic data cần kiểm chứng gì?
8. Ephemeral environment cần TTL, quota và cleanup như thế nào để tránh tài nguyên mồ côi?
9. Quyền, identity và secret cần khác nhau ra sao giữa development và production?
10. Làm thế nào để phát hiện drift, promotion lỗi và môi trường không còn owner?

Mô hình môi trường rõ ràng giúp IDP cung cấp đúng phạm vi thực thi cho từng giai đoạn phát triển. Khi mục đích, isolation, cấu hình, dữ liệu, quyền và luồng promotion được chuẩn hóa, lập trình viên có thể tự phục vụ nhanh hơn; nhóm nền tảng có thể quản lý chi phí và trạng thái; còn nhóm vận hành có đủ thông tin để bảo vệ production và duy trì độ tin cậy.
