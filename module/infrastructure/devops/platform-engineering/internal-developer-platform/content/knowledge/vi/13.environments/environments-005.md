# Tách dữ liệu, cấu hình và bí mật giữa các môi trường

## 1. Vì sao phải tách biệt môi trường?

Một dịch vụ thường đi qua nhiều môi trường trong vòng đời phát triển: local, development, test, staging và production. Mỗi môi trường phục vụ một mục đích khác nhau, có người dùng, dữ liệu, quyền truy cập, mức độ ổn định và yêu cầu vận hành khác nhau. Nếu các môi trường dùng chung dữ liệu, cấu hình hoặc bí mật mà không có ranh giới rõ ràng, một thao tác thử nghiệm có thể ảnh hưởng tới hệ thống thật; credential bị lộ ở development có thể mở đường truy cập production; hoặc một thay đổi cấu hình không được kiểm thử có thể gây lỗi khi phát hành.

Internal Developer Platform (IDP) cần cung cấp cơ chế để lập trình viên tạo và triển khai dịch vụ theo lộ trình chuẩn, đồng thời duy trì sự phân tách phù hợp giữa các môi trường. Việc phân tách không chỉ là tạo namespace hoặc cluster riêng. Nó bao gồm cách quản lý **dữ liệu**, **cấu hình**, **bí mật**, **danh tính**, **quyền**, **mạng**, **tài nguyên** và **quy trình phát hành**.

Mục tiêu là để cùng một dịch vụ có thể được kiểm thử và promotion qua các môi trường với cấu hình đúng cho từng nơi, dữ liệu phù hợp với mục đích sử dụng và bí mật chỉ được cấp cho workload có thẩm quyền. IDP nên biến các nguyên tắc này thành defaults, policy và workflow có thể tái sử dụng.

## 2. Hiểu đúng ba loại thông tin

Trước khi thiết kế ranh giới, cần phân biệt dữ liệu ứng dụng, cấu hình và bí mật. Chúng có vòng đời và yêu cầu bảo vệ khác nhau.

| Loại | Ý nghĩa | Ví dụ | Cách quản lý phù hợp |
|---|---|---|---|
| Dữ liệu (data) | Thông tin ứng dụng tạo, đọc hoặc lưu trữ khi hoạt động | Hồ sơ người dùng, đơn hàng, sự kiện, dữ liệu kiểm thử | Database, object storage, queue; phân loại, kiểm soát truy cập, retention và backup |
| Cấu hình (configuration) | Tham số điều khiển hành vi ứng dụng hoặc hạ tầng | Log level, feature flag, endpoint, timeout, replica count | Config file, environment variables, config service hoặc khai báo hạ tầng có phiên bản |
| Bí mật (secrets) | Giá trị nhạy cảm dùng để xác thực, mã hóa hoặc cấp quyền | Password, API token, private key, certificate private key, database credential | Secret manager, workload identity, cơ chế cấp phát và xoay vòng an toàn |

Một giá trị có thể thay đổi theo môi trường nhưng không nhất thiết là bí mật. Ví dụ, URL của API development khác URL production nhưng thường không cần bảo vệ như password. Ngược lại, một database password là bí mật ngay cả khi chỉ dùng trong development.

Không nên lưu secret trong cùng tệp cấu hình thông thường hoặc commit vào Git. Cũng không nên coi mọi cấu hình là công khai: endpoint nội bộ, thông tin topology hoặc feature flag nhạy cảm vẫn có thể cần quyền truy cập hạn chế. Cách phân loại phải dựa trên tác động nếu giá trị bị lộ hoặc bị sửa.

## 3. Mục đích và mức cô lập của từng môi trường

Môi trường nên có mục đích rõ ràng để xác định dữ liệu, quyền và mức độ kiểm soát phù hợp.

| Môi trường | Mục đích | Dữ liệu phù hợp | Mức kiểm soát điển hình |
|---|---|---|---|
| Local | Phát triển và thử nghiệm trên máy cá nhân | Dữ liệu giả lập hoặc bộ dữ liệu nhỏ đã được làm sạch | Credential local riêng, không truy cập production mặc định |
| Development | Tích hợp thay đổi thường xuyên | Synthetic data hoặc dữ liệu đã khử định danh | Quyền linh hoạt trong giới hạn, tài nguyên có quota và vòng đời ngắn |
| Test/QA | Kiểm thử chức năng, tích hợp và hồi quy | Bộ dữ liệu kiểm thử được quản lý và có thể tái tạo | Dữ liệu ổn định, test identity riêng, reset theo quy trình |
| Staging | Kiểm tra gần với điều kiện production | Dữ liệu tổng hợp hoặc bản sao đã xử lý theo chính sách | Cấu hình, topology và kiểm soát phát hành gần production |
| Production | Phục vụ người dùng và hệ thống thật | Dữ liệu thật theo phân loại và retention | Quyền chặt chẽ, audit, backup, monitoring và quy trình thay đổi |

Không có một mức cô lập duy nhất phù hợp cho mọi tổ chức. Development và test có thể dùng chung cluster nhưng cần namespace, network policy, quota và identity riêng. Workload có dữ liệu nhạy cảm hoặc yêu cầu tuân thủ cao có thể cần account, project, cluster, network hoặc tài khoản cloud riêng. Mức cô lập phải dựa trên threat model, phân loại dữ liệu, tác động sự cố và khả năng vận hành.

Điều quan trọng là ranh giới phải được thực thi ở nhiều lớp. Chỉ đặt tên namespace là `production` không tự tạo ra bảo vệ nếu credential, network policy hoặc quyền của workload vẫn dùng chung với development.

## 4. Quản lý cấu hình theo môi trường

Cấu hình mô tả cách ứng dụng hoặc tài nguyên hoạt động trong một môi trường cụ thể. Một nguyên tắc hữu ích là giữ cấu trúc cấu hình nhất quán giữa các môi trường, chỉ thay đổi những giá trị thực sự phụ thuộc vào môi trường hoặc mục đích sử dụng.

Ví dụ, cùng một dịch vụ có thể dùng cùng tên biến cấu hình nhưng nhận giá trị khác nhau:

| Khóa cấu hình | Development | Production |
|---|---|---|
| `APP_ENV` | `development` | `production` |
| `LOG_LEVEL` | `debug` | `info` hoặc mức đã được phê duyệt |
| `PUBLIC_API_URL` | Endpoint development | Endpoint production |
| `DATABASE_NAME` | Database development riêng | Database production riêng |
| `REQUEST_TIMEOUT_MS` | Giá trị phù hợp cho kiểm thử | Giá trị đã được kiểm thử theo SLO |
| `FEATURE_X_ENABLED` | Có thể bật để thử nghiệm | Theo quyết định phát hành và rollout |

### 4.1. Tách cấu hình chung và cấu hình riêng

Có thể tổ chức cấu hình thành:

- **Cấu hình mặc định dùng chung:** các giá trị không phụ thuộc môi trường và không nhạy cảm.
- **Cấu hình theo môi trường:** endpoint, tên tài nguyên, mức log hoặc giới hạn được định nghĩa riêng.
- **Cấu hình theo workload:** giá trị phụ thuộc loại dịch vụ hoặc profile tài nguyên.
- **Cấu hình runtime:** giá trị được nền tảng cung cấp khi triển khai, chẳng hạn service discovery address hoặc resource reference.

Không nên sao chép toàn bộ tệp cấu hình cho từng môi trường nếu phần lớn giá trị giống nhau. Việc sao chép dễ tạo drift: một bản sửa ở staging bị quên ở production hoặc hai môi trường dần dùng cấu trúc khác nhau. Hãy dùng base config kết hợp overlay hoặc tham chiếu tới cấu hình được quản lý theo môi trường.

### 4.2. Ví dụ cấu hình có base và overlay

```yaml
# config/base.yaml
service:
  name: order-status-api
  requestTimeoutMs: 3000
  telemetry:
    structuredLogging: true
    tracing: true
```

```yaml
# config/development.yaml
environment: development
service:
  logLevel: debug
database:
  endpointRef: database/order-status-development
features:
  newCheckoutFlow: true
```

```yaml
# config/production.yaml
environment: production
service:
  logLevel: info
database:
  endpointRef: database/order-status-production
features:
  newCheckoutFlow: false
```

Các tệp trên chỉ minh họa cách tổ chức. Pipeline hoặc config loader cần xác định rõ thứ tự merge, schema, giá trị bắt buộc và cách xử lý khi thiếu khóa. Không để một overlay production âm thầm kế thừa giá trị development nếu giá trị đó có thể dẫn tới kết nối nhầm hệ thống.

### 4.3. Kiểm tra cấu hình trước khi triển khai

CI/CD nên kiểm tra schema và các quy tắc theo môi trường trước khi promotion. Ví dụ: `APP_ENV` phải khớp môi trường đích; production không được trỏ tới database development; debug logging không được bật nếu policy cấm; endpoint phải thuộc danh sách được phép. Kiểm tra cần chạy phía server hoặc trong pipeline đáng tin cậy, không chỉ dựa vào form.

## 5. Quản lý secrets riêng cho từng môi trường

Secrets là một trong những ranh giới quan trọng nhất. Credential development không nên có quyền truy cập production; credential của một dịch vụ không nên mặc nhiên dùng được bởi dịch vụ khác.

### 5.1. Không commit secret vào repository

Không đưa password, token, private key hoặc credential thật vào:

- Mã nguồn hoặc tệp `.env` được commit.
- README, ví dụ cấu hình hoặc tệp template.
- Pipeline YAML dưới dạng literal.
- Docker image layer hoặc build argument có thể bị lưu lại.
- Log, trace, metric label hoặc thông báo lỗi.

Repository có thể chứa tên biến hoặc secret reference, ví dụ `DATABASE_PASSWORD` hoặc `secretRef: order-status-db-credentials`, nhưng giá trị thật phải được cấp từ secret manager hoặc workload identity khi runtime cần.

### 5.2. Phân vùng secrets theo môi trường và workload

Một cách tổ chức là tách path, namespace hoặc vault theo môi trường và dịch vụ:

```text
secret-store/
  development/
    order-status-api/
      database-credential
  staging/
    order-status-api/
      database-credential
  production/
    order-status-api/
      database-credential
```

Đây là cấu trúc minh họa. Hệ thống thực tế có thể dùng vault, cloud secret manager hoặc secret store tích hợp với orchestrator. Cần đảm bảo quyền truy cập được giới hạn theo workload identity, môi trường và secret cụ thể; phân tách đường dẫn mà không phân tách policy vẫn chưa đủ.

### 5.3. Ưu tiên workload identity và credential ngắn hạn

Nếu nền tảng hỗ trợ, workload nên xác thực bằng identity được cấp khi chạy và nhận credential ngắn hạn thay vì lưu password dài hạn trong cấu hình. Điều này giảm rủi ro credential bị sao chép hoặc quên xoay vòng.

Khi vẫn cần secret tĩnh, phải có owner, thời hạn, quy trình xoay vòng và khả năng thu hồi. Xoay vòng cần được phối hợp với ứng dụng để tránh gián đoạn; không chỉ đổi giá trị ở secret manager mà quên cập nhật consumer.

### 5.4. Build-time và runtime secrets

Phân biệt secret cần cho quá trình build với secret cần khi ứng dụng chạy. Build secret chỉ được cấp cho bước cần dùng, không để lại trong image hoặc artifact. Runtime secret được cấp khi workload khởi chạy và giới hạn theo service identity. Không truyền secret production vào pipeline build thông thường nếu pipeline không cần quyền đó.

## 6. Tách dữ liệu giữa các môi trường

Dữ liệu production thường chứa thông tin thật và có thể nhạy cảm. Không nên sao chép trực tiếp dữ liệu này sang development hoặc test chỉ để tạo môi trường giống production.

### 6.1. Dùng dữ liệu tổng hợp hoặc dữ liệu giả lập

Synthetic data được tạo để mô phỏng cấu trúc và phân bố cần thiết mà không sử dụng bản ghi cá nhân thật. Dữ liệu giả lập phù hợp cho unit test, integration test và phần lớn công việc phát triển. Bộ dữ liệu cần có tính đại diện cho trường hợp biên, quan hệ dữ liệu và khối lượng dự kiến.

### 6.2. Khử định danh hoặc che dữ liệu khi cần bản sao

Một số bài kiểm thử cần dữ liệu gần với thực tế. Khi đó, tổ chức cần quy trình được phê duyệt để masking, tokenization hoặc de-identification trước khi đưa dữ liệu sang môi trường phi production. Cần xem xét cả dữ liệu gián tiếp có thể nhận diện cá nhân khi kết hợp nhiều trường; chỉ xóa tên hoặc email có thể chưa đủ.

Quy trình tạo bản sao cần xác định:

- Ai được phép yêu cầu và phê duyệt.
- Trường dữ liệu nào phải loại bỏ, làm mờ hoặc thay thế.
- Cách kiểm tra kết quả khử định danh.
- Nơi lưu bản sao, quyền truy cập và thời hạn giữ.
- Cách xóa dữ liệu sau khi mục đích kiểm thử kết thúc.
- Cách ngăn dữ liệu được sao chép tiếp sang môi trường khác.

### 6.3. Tách database, bucket và message broker

Mỗi môi trường nên có data store hoặc logical boundary riêng. Không dùng chung database production với development chỉ vì ứng dụng có thể phân biệt bằng schema hoặc tên bảng. Với queue và topic, cần namespace, credential và policy riêng để message thử nghiệm không đi vào consumer production.

Nếu dùng chung hạ tầng vật lý, cần kiểm soát bằng database/schema boundary, tenant isolation, network policy, identity và quota đủ mạnh. Với yêu cầu bảo mật cao, tách account hoặc instance riêng có thể phù hợp hơn.

### 6.4. Ngăn dữ liệu phi production ghi ngược vào production

Một ứng dụng development không nên có credential ghi vào production. Pipeline và network policy cần ngăn đường kết nối này. Các thao tác import/export dữ liệu qua môi trường phải được kiểm soát, audit và giới hạn theo quy trình.

## 7. Tách danh tính, quyền và mạng

Phân tách dữ liệu, cấu hình và secrets sẽ không hiệu quả nếu danh tính và network vẫn dùng chung quá rộng.

### 7.1. Identity riêng theo workload và môi trường

Mỗi workload nên có service identity riêng, có thể phân biệt theo service và environment. Ví dụ, `order-status-api-development` chỉ được đọc database development; `order-status-api-production` chỉ được đọc database production theo quyền đã cấp.

Không dùng một service account chung cho tất cả dịch vụ hoặc tất cả môi trường. Quyền cần theo nguyên tắc least privilege, có owner và được rà soát định kỳ. Khi workload bị xóa hoặc chuyển owner, identity và binding cũ phải được thu hồi.

### 7.2. Network boundary

Network policy nên giới hạn luồng truy cập theo môi trường và dependency. Development không nên có route mặc định tới database production. Production database chỉ nhận kết nối từ workload identity hoặc network segment được cho phép. Luồng outbound cũng cần được xem xét để giảm nguy cơ exfiltration.

### 7.3. Tách quyền con người và quyền máy

Quyền của lập trình viên đăng nhập vào portal khác với quyền của workload khi chạy. Một developer có thể được phép yêu cầu cấp database nhưng ứng dụng chỉ nhận credential đọc/ghi vào database của chính nó. Người phê duyệt production không nhất thiết có quyền đọc secret production.

## 8. Promotion artifact giữa các môi trường

Để giảm khác biệt giữa staging và production, nên build artifact một lần rồi promotion cùng artifact qua các môi trường. Cấu hình và secret được cung cấp riêng tại thời điểm triển khai.

Luồng tham khảo:

1. Pull request được kiểm tra và merge theo quy tắc source control.
2. CI build artifact bất biến, gắn commit SHA hoặc version và lưu vào registry.
3. Artifact được triển khai vào development và kiểm tra chức năng.
4. Cùng artifact được promotion sang test hoặc staging; môi trường nhận config và secret riêng.
5. Các kiểm tra chất lượng, policy, smoke test và phê duyệt được thực hiện theo yêu cầu.
6. Cùng artifact được promotion tới production qua pipeline có quyền hạn chế.
7. Sau triển khai, hệ thống xác minh rollout, health và telemetry.

```mermaid
flowchart LR
    A[Source commit] --> B[Build once]
    B --> C[Immutable artifact]
    C --> D[Deploy development]
    D --> E[Test and verify]
    E --> F[Promote same artifact to staging]
    F --> G[Policy checks and approval]
    G --> H[Promote same artifact to production]
    H --> I[Health and observability checks]
    D -.-> J[Development config and secrets]
    F -.-> K[Staging config and secrets]
    H -.-> L[Production config and secrets]
```

Promotion cùng artifact giúp giảm rủi ro “works in staging, fails in production” do build khác nhau. Tuy nhiên, cấu hình môi trường vẫn có thể tạo khác biệt về hành vi; vì vậy cần validate schema và các giá trị quan trọng trước khi deploy.

## 9. Tự động hóa ranh giới môi trường trong IDP

IDP có thể cung cấp một số capability dùng chung để người dùng không phải tự cấu hình từng ranh giới:

- **Environment catalog:** công bố loại môi trường, mục đích, owner, quota và mức hỗ trợ.
- **Provisioning workflow:** tạo namespace, database, bucket, queue, network và policy theo profile.
- **Configuration management:** phân phối cấu hình theo môi trường, validate và ghi nhận phiên bản.
- **Secrets integration:** tạo secret reference, cấp quyền theo workload identity và hỗ trợ rotation.
- **Identity and access:** liên kết user/group với vai trò môi trường, tách quyền người và quyền workload.
- **Deployment workflow:** promotion artifact, kiểm tra policy và phê duyệt theo môi trường.
- **Reconciliation:** phát hiện drift và duy trì cấu hình mong muốn.
- **Lifecycle management:** expiration, cleanup, backup, restore và retirement.

Một yêu cầu tạo môi trường nên khai báo ý định như loại workload, owner, data classification và resource profile. Nền tảng suy ra subnet, storage class, encryption, backup policy và secret binding phù hợp. Người dùng cần thấy các lựa chọn, giới hạn và tác động quan trọng dù không phải trực tiếp chỉnh mọi thuộc tính hạ tầng.

## 10. Ví dụ xuyên suốt: cùng một API qua development, staging và production

Nhóm Commerce phát triển `order-status-api`. Họ cần ba môi trường với cùng một artifact nhưng dữ liệu, cấu hình và bí mật được tách biệt.

**Development:** IDP cấp namespace và database development riêng. Nhóm dùng dữ liệu tổng hợp, log level `debug` trong giới hạn, và workload identity chỉ truy cập database development. Developer có thể triển khai thường xuyên qua pipeline tự động.

**Staging:** cùng artifact được promotion tới staging. Dữ liệu là synthetic hoặc bản sao đã xử lý theo quy trình. Cấu hình mô phỏng production, gồm timeout, resource profile và network path cần kiểm thử. Secret staging có credential riêng và không dùng lại credential production.

**Production:** pipeline yêu cầu các kiểm tra và phê duyệt cần thiết. Artifact đã kiểm thử được promotion; IDP cấp config production, workload identity và secret reference có quyền tối thiểu. Database production có backup, encryption, audit và network policy riêng. Chỉ nhóm được ủy quyền mới có quyền thay đổi cấu hình hoặc triển khai.

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Artifact | Version `2.4.1` | Cùng version `2.4.1` | Cùng version `2.4.1` sau promotion |
| Dữ liệu | Synthetic | Synthetic hoặc đã xử lý | Dữ liệu thật theo policy |
| Database | Instance/schema riêng | Instance/schema riêng | Tài nguyên production riêng |
| Config | Endpoint development, log debug có giới hạn | Endpoint staging, cấu hình gần production | Endpoint production, cấu hình được phê duyệt |
| Secrets | Credential development | Credential staging | Credential production riêng, ưu tiên ngắn hạn |
| Identity | Service identity development | Service identity staging | Service identity production |
| Network | Không có đường mặc định tới production | Chỉ luồng được cho phép | Ranh giới chặt và audit |
| Quyền triển khai | Nhóm phát triển theo quyền | Quyền giới hạn hoặc approval | Approval và role được ủy quyền |
| Dữ liệu vận hành | Telemetry phục vụ debug | Telemetry phục vụ xác minh | Telemetry, alerting và audit đầy đủ |

Nếu phát hiện lỗi ở staging, nhóm có thể sửa mã nguồn, tạo artifact mới và chạy lại quy trình. Không nên sửa trực tiếp artifact đang được kiểm thử hoặc chép cấu hình production về staging để “làm cho giống”. Hãy điều chỉnh template, config contract hoặc profile qua quy trình có phiên bản.

## 11. Drift, thay đổi ngoài luồng và khôi phục

Ngay cả khi môi trường được tạo từ template, cấu hình thực tế có thể thay đổi sau đó. Một người có thể chỉnh tay environment variable, thay đổi firewall rule hoặc xoay credential mà không cập nhật khai báo mong muốn. Đây là drift giữa desired state và observed state.

IDP và controller có thể:

- Phát hiện cấu hình hoặc quyền không còn khớp với baseline.
- Xác định nguồn có thẩm quyền cho từng thuộc tính.
- Tự khôi phục thay đổi an toàn theo policy.
- Cảnh báo hoặc yêu cầu phê duyệt khi thay đổi có tác động lớn.
- Ghi lại người thay đổi, thời điểm, giá trị trước/sau và operation liên quan.

Không phải drift nào cũng nên tự động ghi đè. Với secret rotation, database migration hoặc thay đổi có nguy cơ mất dữ liệu, cần quy trình phối hợp và xác minh. Controller phải có giới hạn retry và cơ chế dừng khi phát hiện xung đột.

Backup và restore cũng phải tôn trọng ranh giới môi trường. Bản backup production không nên được restore vào development mà không qua quy trình phê duyệt, khử định danh và kiểm tra quyền. Khi khôi phục, cần xác định nơi lưu, ai được truy cập và cách xử lý secret reference.

## 12. Bảo vệ pipeline và quy trình thay đổi

Pipeline là điểm thực thi các thay đổi giữa môi trường. Cần phân tách quyền và dữ liệu theo stage:

- Pull request pipeline không cần secret production.
- Build job chỉ nhận credential cần để tải dependency và publish artifact.
- Deploy development dùng identity development.
- Deploy staging dùng identity staging.
- Deploy production dùng identity riêng, quyền giới hạn và phê duyệt khi policy yêu cầu.
- Artifact được promotion bằng định danh bất biến; không build lại bằng credential của môi trường đích.
- Mọi thao tác nhạy cảm cần audit và liên kết tới commit, artifact, operation và người phê duyệt.

Không truyền toàn bộ secrets vào mọi job. Chỉ cấp secret ở bước cần dùng, giới hạn thời gian và thu hồi sau khi hoàn tất nếu cơ chế hỗ trợ. Runner production nên được cô lập phù hợp với mức độ rủi ro.

## 13. Đo lường chất lượng phân tách môi trường

Đội nền tảng cần đánh giá cả khả năng bảo vệ lẫn ma sát mà quy trình tạo ra.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Phân tách dữ liệu | Số sự kiện truy cập chéo môi trường; tỷ lệ test dùng dữ liệu đã được xử lý | Ranh giới dữ liệu có được duy trì không? |
| Secrets | Tỷ lệ credential có owner/rotation; secret leak; credential dùng chung giữa môi trường | Bí mật có được quản lý đúng vòng đời không? |
| Quyền | Quyền vượt mức, binding tồn đọng, truy cập bị từ chối bất thường | Least privilege có được thực thi không? |
| Cấu hình | Drift, lỗi validation, khác biệt ngoài dự kiến giữa môi trường | Config có nhất quán và có thể kiểm soát không? |
| Phát hành | Tỷ lệ promotion thành công, rollback, thời gian từ build tới production | Luồng promotion có đáng tin cậy không? |
| Vận hành | Backup success, restore test, health và alert coverage | Môi trường có thể phục hồi và quan sát được không? |
| Trải nghiệm | Thời gian tạo môi trường, số lần xin hỗ trợ, thời gian chờ phê duyệt | Người dùng có thể tự phục vụ hiệu quả không? |

Chỉ số cần có định nghĩa và phạm vi rõ. Ví dụ, tỷ lệ secret được xoay vòng phải tính theo loại secret có hỗ trợ rotation và chính sách áp dụng; số lần truy cập chéo môi trường cần phân biệt luồng được phép với hành vi vi phạm.

## 14. Những sai lầm thường gặp

- **Chỉ đổi tên namespace giữa các môi trường:** không tạo ra ranh giới thật nếu quyền, network và credential vẫn dùng chung. Hãy thực thi phân tách ở nhiều lớp.
- **Dùng chung database để tiện kiểm thử:** có thể làm dữ liệu thử nghiệm ảnh hưởng production. Hãy dùng data store riêng hoặc boundary đủ mạnh.
- **Sao chép dữ liệu production nguyên trạng:** có thể đưa dữ liệu nhạy cảm vào môi trường ít kiểm soát. Hãy dùng synthetic data hoặc quy trình xử lý được phê duyệt.
- **Commit secret vào Git:** secret có thể tồn tại trong lịch sử commit và bản sao repository. Hãy dùng secret manager và quy trình thu hồi/rotation khi lộ.
- **Dùng cùng credential cho mọi môi trường:** một credential bị lộ có thể mở rộng phạm vi tấn công. Hãy tách identity và secret theo workload/environment.
- **Build lại ở từng môi trường:** artifact có thể khác nhau dù cùng commit. Hãy build một lần và promotion artifact bất biến.
- **Sao chép nguyên tệp cấu hình:** tạo drift và khó biết giá trị nào là nguồn chính. Hãy dùng base, overlay và schema validation.
- **Đưa secret production vào build job:** mở rộng bề mặt lộ bí mật mà không cần thiết. Hãy cấp secret tại runtime hoặc bước cần dùng.
- **Không có quy trình ngoại lệ:** người dùng có thể tìm cách đi vòng khi nhu cầu hợp lệ bị chặn. Hãy có phê duyệt, phạm vi và thời hạn rõ.
- **Tự động sửa mọi drift:** có thể ghi đè thay đổi có chủ đích hoặc gây mất dữ liệu. Hãy phân loại mức rủi ro và nguồn có thẩm quyền.

## 15. Kết luận

Tách dữ liệu, cấu hình và bí mật giữa các môi trường là nền tảng để phát triển và phát hành phần mềm an toàn. Mỗi môi trường cần mục đích, dữ liệu, cấu hình, identity, secrets, network boundary và quyền phù hợp. Cùng một artifact nên được promotion qua các môi trường; cấu hình và bí mật được cung cấp riêng theo môi trường, còn dữ liệu phi production cần được tạo tổng hợp hoặc xử lý theo chính sách.

IDP có thể biến những yêu cầu này thành capability mặc định thông qua environment catalog, provisioning workflow, config management, secret integration, identity/policy và reconciliation. Khi ranh giới được thực thi xuyên suốt từ lúc tạo môi trường đến triển khai và vận hành, lập trình viên có thể tự phục vụ mà vẫn bảo vệ được dữ liệu thật, credential và độ tin cậy của production.
