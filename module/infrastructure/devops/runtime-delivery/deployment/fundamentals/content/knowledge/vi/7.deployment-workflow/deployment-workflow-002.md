# Chọn đúng phiên bản gói, cấu hình và môi trường đích

Một lần triển khai chỉ đáng tin cậy khi ba lựa chọn khớp với nhau: **gói phần mềm cần phát hành**, **cấu hình dành cho lần phát hành đó** và **môi trường sẽ nhận gói**. Chọn nhầm image hoặc package có thể đưa mã chưa được kiểm thử vào production. Dùng cấu hình của staging ở production có thể khiến ứng dụng kết nối sai dịch vụ. Chọn nhầm cluster, tài khoản cloud hoặc namespace có thể làm thay đổi chạy ở nơi không mong muốn.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, việc chọn đúng ba thành phần này là một bước kiểm soát xuyên suốt vòng đời triển khai. Pipeline cần xác định artifact đã được build và kiểm chứng, lấy đúng revision cấu hình cho môi trường, xác nhận đích triển khai, rồi ghi lại các định danh để có thể xác minh và khôi phục.

## 1. Ba thành phần của một lần triển khai

### Gói phần mềm (artifact)

Artifact là đầu ra được tạo từ quy trình build và được phân phối để chạy trong môi trường đích. Tùy loại ứng dụng, artifact có thể là:

- Container image lưu trong container registry.
- Gói ứng dụng như JAR, WAR, ZIP hoặc package theo hệ sinh thái.
- Binary hoặc archive được biên dịch cho một hệ điều hành và kiến trúc CPU cụ thể.
- Bundle frontend hoặc static assets.
- Bộ chart, manifest hoặc package triển khai đi kèm ứng dụng.

Artifact cần có danh tính rõ ràng. Với container image, nên ghi lại repository và digest đầy đủ. Với package, có thể dùng checksum, package version và nguồn lưu trữ. Tag như stable hoặc latest hữu ích cho tra cứu nhưng có thể thay đổi; không nên dùng một tag có thể di chuyển làm bằng chứng duy nhất về nội dung đã được phê duyệt.

### Cấu hình (configuration)

Cấu hình điều khiển cách ứng dụng hoạt động trong một môi trường. Ví dụ:

- Endpoint của database, cache, queue và dịch vụ bên ngoài.
- Tên bucket, topic, namespace hoặc tài nguyên mà ứng dụng sử dụng.
- Timeout, retry, giới hạn worker và mức log.
- Feature flag, quy tắc định tuyến và chính sách nghiệp vụ theo môi trường.
- Tham chiếu đến secret và credential cần thiết.

Cấu hình nên được quản lý độc lập với artifact khi cùng một gói cần chạy ở nhiều môi trường. Tuy nhiên, tách biệt không có nghĩa là cấu hình được chọn tùy ý. Mỗi lần phát hành cần ghi lại revision cấu hình cụ thể đã được kiểm tra và phê duyệt.

Secret như password, token và private key cần được cung cấp qua hệ thống quản lý bí mật hoặc cơ chế tương đương. Release record chỉ nên ghi tham chiếu và version ID an toàn, không ghi giá trị secret.

### Môi trường đích (target environment)

Môi trường đích là nơi artifact được cài đặt hoặc chạy. Nó có thể là máy chủ, nhóm VM, Kubernetes cluster, namespace, cloud account, region, datacenter hoặc nền tảng PaaS.

Tên như staging hay production chỉ là nhãn dễ hiểu. Pipeline cần xác định thêm các thuộc tính đủ rõ để tránh triển khai nhầm:

- Nhà cung cấp hoặc nền tảng và tài khoản/project tương ứng.
- Region, cluster, namespace hoặc nhóm máy chủ.
- Service hoặc workload sẽ được cập nhật.
- Phân vùng mạng và các dịch vụ phụ thuộc.
- Quyền triển khai và danh tính pipeline được phép sử dụng.
- Cơ chế rollout và tiêu chí xác minh sau triển khai.

## 2. Chọn artifact đã được kiểm chứng

Một quy trình triển khai tốt nên promote artifact đã được kiểm thử qua các môi trường, thay vì build lại ở mỗi môi trường.

Ví dụ, pipeline tạo image cho dịch vụ orders API từ một commit xác định:

~~~text
registry.example.com/orders-api@sha256:4d3f...full-digest
~~~

Sau khi image vượt qua kiểm thử và quét bảo mật, cùng digest đó được triển khai ở staging. Nếu staging đạt yêu cầu và release được phê duyệt, production sử dụng chính digest đã kiểm thử.

Điều này giúp tránh sai khác do:

- Dependency được cập nhật giữa hai lần build.
- Image nền hoặc toolchain thay đổi.
- Thời điểm build khác nhau tạo ra package khác nhau.
- Pipeline production lấy một tag đã bị chuyển sang image mới.
- Một artifact được build bằng tham số hoặc nguồn đầu vào khác với artifact đã kiểm thử.

Release record nên lưu tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| Service | Dịch vụ hoặc ứng dụng được triển khai |
| Source revision | Commit hoặc phiên bản mã nguồn |
| Artifact reference | Repository và digest hoặc checksum |
| Build run | Mã lần chạy pipeline tạo artifact |
| Verification | Kết quả test, scan và phê duyệt |
| Artifact provenance | Builder, nguồn đầu vào và thông tin tạo gói nếu có |

Không nên chọn artifact chỉ dựa trên tên file hoặc thời điểm tải lên. Cần đối chiếu nó với release record và trạng thái kiểm chứng.

## 3. Chọn đúng revision cấu hình

Cùng một artifact có thể cần cấu hình khác nhau ở từng môi trường, nhưng mỗi môi trường phải dùng một revision có thể truy vết.

Ví dụ, dịch vụ orders API có thể dùng:

| Thuộc tính | Staging | Production |
| --- | --- | --- |
| Database endpoint | orders-staging-db | orders-prod-db |
| Queue | orders-staging | orders-prod |
| Log level | debug hoặc info có kiểm soát | info hoặc warn |
| External payment endpoint | sandbox endpoint | production endpoint |
| Secret reference | staging/orders-api/db | production/orders-api/db |
| Resource limit | Theo tải kiểm thử | Theo capacity và SLO production |

Các giá trị trong bảng là minh họa. Điểm quan trọng là cấu hình phải được ánh xạ rõ theo môi trường và không mang nhầm endpoint hoặc secret giữa các môi trường.

### Quản lý revision

Cấu hình có thể được lưu trong Git, config repository hoặc hệ thống quản lý cấu hình. Khi triển khai, nên pin commit SHA hoặc version ID cụ thể. Tên nhánh như main là tham chiếu có thể tiến lên commit khác nên không đủ để mô tả chính xác revision đã áp dụng.

Nếu cấu hình được đóng gói thành bundle, lưu bundle version hoặc digest. Nếu bundle chứa secret, không ghi giá trị secret hoặc hash công khai của secret vào release metadata. Thay vào đó, ghi tham chiếu và version ID do secret manager cấp.

### Kiểm tra cấu hình trước khi áp dụng

Pipeline nên kiểm tra:

- Cấu trúc và schema cấu hình có hợp lệ không.
- Các trường bắt buộc có mặt và đúng kiểu dữ liệu không.
- Endpoint có thuộc môi trường đích không.
- Giá trị timeout, retry và resource limit có nằm trong giới hạn cho phép không.
- Secret reference có tồn tại và pipeline/workload có quyền lấy không.
- Cấu hình có chứa giá trị nhạy cảm bị đưa nhầm vào Git hoặc log không.
- Các thay đổi có nằm trong phạm vi đã được phê duyệt không.

Kiểm tra schema giúp phát hiện cấu hình sai định dạng, nhưng không đủ để chứng minh endpoint có thể kết nối hoặc credential có hiệu lực. Cần có kiểm tra tích hợp và xác minh runtime phù hợp.

## 4. Xác định môi trường đích một cách rõ ràng

Triển khai nhầm môi trường thường xảy ra khi pipeline dùng giá trị mặc định, biến môi trường không rõ nguồn hoặc thông tin xác thực được tái sử dụng giữa nhiều tài khoản.

Mỗi target environment nên được mô tả bằng một định danh có cấu trúc, ví dụ:

~~~yaml
target:
  platform: kubernetes
  cloudAccount: production-account
  region: ap-southeast-1
  cluster: prod-cluster-a
  namespace: orders
  workload: orders-api
~~~

Đây là metadata định tuyến triển khai, không phải secret. Thông tin xác thực để truy cập cluster hoặc cloud account cần được cấp riêng qua identity federation, workload identity hoặc cơ chế credential ngắn hạn phù hợp.

### Tách biệt môi trường

Các môi trường nên có ranh giới phù hợp với mức độ rủi ro:

- Development có thể dùng tài nguyên dùng chung và dữ liệu thử nghiệm.
- Test hoặc integration dùng để kiểm tra tương tác giữa các thành phần.
- Staging mô phỏng production ở những khía cạnh quan trọng như cấu hình, mạng, dependency và quy mô tải.
- Production phục vụ người dùng thật và cần kiểm soát quyền, thay đổi, dữ liệu và khả năng khôi phục nghiêm ngặt hơn.

Không phải hệ thống nào cũng cần đúng bốn môi trường, nhưng cần xác định mục đích và ranh giới của từng môi trường. Staging không thể được xem là bản sao production nếu thiếu các dịch vụ phụ thuộc quan trọng hoặc khác biệt lớn về quyền, schema và cấu hình.

### Kiểm soát quyền theo đích

Pipeline nên dùng danh tính riêng cho từng môi trường hoặc cơ chế cấp quyền có điều kiện. Ví dụ, pipeline có thể tự triển khai development và staging, trong khi production yêu cầu release đã được phê duyệt và danh tính pipeline được cấp quyền giới hạn.

Không nên lưu một credential quản trị có quyền truy cập mọi môi trường trong biến CI/CD dùng chung. Nếu credential bị lộ, phạm vi ảnh hưởng sẽ lớn hơn. Dùng quyền tối thiểu, credential ngắn hạn và audit giúp giới hạn rủi ro.

## 5. Tương thích giữa artifact, cấu hình và môi trường

Ba thành phần cần tương thích với nhau. Một artifact đúng phiên bản vẫn có thể không chạy nếu môi trường thiếu runtime, cấu hình tham chiếu sai dịch vụ hoặc schema dữ liệu không phù hợp.

| Khía cạnh | Câu hỏi cần kiểm tra |
| --- | --- |
| Runtime | Môi trường có đúng phiên bản runtime, hệ điều hành và thư viện nền không? |
| Kiến trúc | Artifact có tương thích với CPU architecture của node hoặc máy đích không? |
| API và dependency | Dịch vụ phụ thuộc có phiên bản API và giao thức tương thích không? |
| Cấu hình | Schema, endpoint, timeout và feature flag có phù hợp môi trường không? |
| Secret | Tham chiếu secret có đúng môi trường, đúng version và có quyền truy cập không? |
| Dữ liệu | Schema database và migration có tương thích với phiên bản ứng dụng không? |
| Tài nguyên | CPU, bộ nhớ, storage, connection pool và quota có đáp ứng không? |
| Mạng | DNS, route, firewall, service discovery và TLS có hoạt động không? |
| Chính sách | Artifact có đáp ứng yêu cầu scan, chữ ký, provenance và phê duyệt không? |

Nên biểu diễn các ràng buộc tương thích thành kiểm tra tự động khi có thể. Ví dụ, pipeline có thể từ chối triển khai nếu image yêu cầu kiến trúc ARM64 nhưng node pool chỉ có AMD64, hoặc nếu config revision tham chiếu secret thuộc staging trong khi target là production.

## 6. Tạo release manifest cho một lần triển khai

Release manifest là bản ghi có cấu trúc mô tả những gì sẽ được triển khai. Nó liên kết artifact, cấu hình, môi trường đích và các thông tin kiểm chứng.

Ví dụ:

~~~yaml
release:
  id: orders-api-prod-2026-12-02-021
  service: orders-api
  sourceRevision: a91c72e...commit
  artifact:
    image: registry.example.com/orders-api
    digest: sha256:4d3f...full-digest
  configuration:
    repository: platform-config
    path: environments/production/orders-api
    revision: 8f31a2c...commit
    schemaVersion: "3"
  target:
    platform: kubernetes
    account: production-account
    region: ap-southeast-1
    cluster: prod-cluster-a
    namespace: orders
    workload: orders-api
  verification:
    testsPassed: true
    securityScanPassed: true
    approvalId: change-5821
~~~

Các digest, commit và ID trong ví dụ chỉ minh họa. Release manifest thực tế cần dùng định danh đầy đủ. Nếu cần lưu secret, chỉ lưu tham chiếu và version ID được phép; không lưu giá trị bí mật.

Release manifest giúp pipeline có một đầu vào rõ ràng thay vì tự kết hợp các tag, biến môi trường và tên môi trường tại nhiều bước. Tuy nhiên, manifest cần được kiểm tra trước khi sử dụng:

- Artifact có tồn tại và đúng digest không?
- Config revision có tồn tại, được phê duyệt và phù hợp target không?
- Target có khớp tài khoản, cluster, namespace và workload dự kiến không?
- Danh tính pipeline có quyền triển khai vào target đó không?
- Các điều kiện kiểm thử, scan và approval có đạt không?

## 7. Quy trình chọn và triển khai theo từng bước

Một quy trình thực tế có thể tổ chức thành các giai đoạn sau:

1. **Xác định yêu cầu phát hành:** chọn service, phạm vi thay đổi, môi trường và thời điểm triển khai.
2. **Chọn artifact:** lấy image hoặc package đã được build, kiểm thử và định danh bằng digest hoặc checksum.
3. **Chọn cấu hình:** lấy revision phù hợp với môi trường đích; kiểm tra schema, endpoint, secret reference và giới hạn tài nguyên.
4. **Chọn target:** xác định platform, account/project, region, cluster, namespace hoặc nhóm máy chủ.
5. **Kiểm tra tương thích:** xác minh runtime, kiến trúc, dependency, dữ liệu, mạng và chính sách.
6. **Tạo release manifest:** liên kết artifact, config revision, target và thông tin phê duyệt.
7. **Kiểm tra trước triển khai:** thực hiện policy check, xác thực quyền, kiểm tra sức khỏe của môi trường và dung lượng.
8. **Thực hiện rollout:** áp dụng chiến lược phù hợp với mức độ rủi ro và năng lực dự phòng.
9. **Xác minh sau triển khai:** kiểm tra workload, health check, giao dịch nghiệp vụ và các chỉ số vận hành.
10. **Ghi nhận kết quả:** lưu release record, trạng thái rollout, revision thực tế và quyết định tiếp tục hoặc khôi phục.

~~~mermaid
flowchart TD
    A["Yêu cầu phát hành"] --> B["Chọn artifact đã kiểm chứng"]
    B --> C["Chọn config revision"]
    C --> D["Chọn target environment"]
    D --> E["Kiểm tra tương thích và quyền"]
    E --> F{"Các điều kiện đạt?"}
    F -- "Không" --> G["Dừng và xử lý sai lệch"]
    F -- "Có" --> H["Tạo release manifest"]
    H --> I["Triển khai theo rollout"]
    I --> J["Kiểm tra sức khỏe và nghiệp vụ"]
    J --> K{"Kết quả đạt?"}
    K -- "Không" --> L["Dừng rollout / khôi phục"]
    K -- "Có" --> M["Ghi release record"]
~~~

## 8. Ví dụ: chọn gói và cấu hình cho orders API

Một nhóm phát triển chuẩn bị phát hành orders API phiên bản mới. Pipeline đã tạo image từ commit A, đẩy image lên registry và ghi nhận digest D. Image đã vượt qua unit test, integration test và quét lỗ hổng.

Nhóm vận hành cần triển khai lên staging trước:

- Artifact: image digest D đã được kiểm thử.
- Configuration: revision S chứa endpoint database staging, queue staging và tham chiếu secret staging.
- Target: cluster staging, namespace orders và workload orders-api.

Sau khi staging đạt smoke test và kiểm tra tải, release được phê duyệt để đưa lên production. Pipeline tạo manifest mới cho production:

- Artifact vẫn là digest D.
- Configuration đổi sang revision P đã được review, chứa endpoint production và secret reference production.
- Target đổi sang production account, production cluster và namespace orders.
- Approval ID liên kết với change request đã được phê duyệt.

Pipeline xác minh các điều kiện trước khi triển khai. Nếu config revision P vô tình chứa tham chiếu secret staging hoặc target vẫn là cluster staging, policy check phải dừng phát hành. Nếu mọi điều kiện đạt, workload được rollout theo chiến lược đã chọn. Sau đó, hệ thống xác minh replica mới sẵn sàng, giao dịch tạo đơn hàng thành công, lỗi và độ trễ nằm trong ngưỡng, đồng thời release record lưu lại digest D, revision P và target production thực tế.

Ví dụ này cho thấy cùng một artifact có thể đi qua nhiều môi trường, trong khi cấu hình và target thay đổi theo môi trường. Việc ghi lại chính xác từng thành phần giúp phân biệt lỗi do code, cấu hình hay môi trường.

## 9. Những sai lầm thường gặp

**Dùng tag latest làm phiên bản triển khai:** tag có thể thay đổi giữa lúc kiểm thử và triển khai. Nên pin digest hoặc checksum của artifact đã được phê duyệt.

**Dùng cấu hình mới nhất mà không pin revision:** pipeline có thể lấy cấu hình khác với cấu hình đã review. Nên ghi commit SHA hoặc config version cụ thể.

**Dựa vào tên staging/production để xác định đích:** nhãn có thể bị cấu hình sai hoặc trỏ đến tài khoản khác. Cần xác minh account, region, cluster, namespace và workload.

**Dùng chung credential giữa các môi trường:** credential có phạm vi quá rộng làm tăng ảnh hưởng khi bị lộ. Nên tách quyền và dùng danh tính ngắn hạn theo môi trường.

**Build lại artifact khi promote:** artifact production có thể khác artifact đã kiểm thử. Nên build một lần và promote cùng digest qua các môi trường.

**Cho rằng cấu hình hợp lệ về schema là đủ:** endpoint có thể không truy cập được, secret có thể hết hạn hoặc schema database có thể không tương thích. Cần kiểm tra tích hợp và xác minh runtime.

**Chỉ ghi tên phiên bản vào release record:** tên tag, nhánh hoặc alias có thể di chuyển. Cần ghi digest, commit SHA, config revision và định danh target.

**Không kiểm tra đích trước khi triển khai:** một pipeline chạy với quyền production có thể vô tình cập nhật sai cluster hoặc namespace. Nên hiển thị và xác thực target trong bước kiểm tra trước rollout.

## 10. Checklist chọn đúng ba thành phần

- [ ] Artifact đến từ nguồn build tin cậy và đã qua các bước kiểm thử cần thiết.
- [ ] Artifact được định danh bằng digest hoặc checksum đầy đủ.
- [ ] Tag chỉ đóng vai trò nhãn tra cứu; không được dùng thay danh tính nội dung bất biến.
- [ ] Config revision được pin và phù hợp môi trường đích.
- [ ] Cấu hình không chứa secret value; secret được tham chiếu qua cơ chế chuyên dụng.
- [ ] Target được xác định bằng platform, account, region, cluster, namespace và workload phù hợp.
- [ ] Danh tính pipeline có quyền tối thiểu cho target đã chọn.
- [ ] Runtime, kiến trúc, dependency, network, data schema và resource limit tương thích.
- [ ] Release manifest liên kết artifact, config revision, target và approval.
- [ ] Các policy check trước triển khai đã đạt.
- [ ] Sau rollout, artifact và config thực tế được đối chiếu với release manifest.
- [ ] Release record lưu kết quả xác minh và thông tin cần thiết để điều tra hoặc khôi phục.

## Kết luận

Chọn đúng phiên bản gói, cấu hình và môi trường đích đòi hỏi ba thành phần phải được định danh rõ và kiểm tra cùng nhau. Artifact cần được pin bằng digest hoặc checksum; cấu hình cần revision cụ thể và secret reference an toàn; môi trường đích cần được xác định bằng thông tin nền tảng và workload chính xác. Khi pipeline liên kết chúng trong release manifest, kiểm tra tương thích và xác minh sau rollout, việc triển khai trở nên có thể truy vết, tái lập và khôi phục đáng tin cậy hơn.
