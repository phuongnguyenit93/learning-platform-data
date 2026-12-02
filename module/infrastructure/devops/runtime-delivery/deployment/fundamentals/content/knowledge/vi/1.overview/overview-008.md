# Khả năng tái lập, truy vết và phục hồi của một quy trình triển khai

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, người học đi qua toàn bộ vòng đời triển khai ứng dụng: từ artifact, cấu hình và môi trường đích đến kiểm tra sức khỏe, điều phối lưu lượng và xác minh sau phát hành. Module cũng giúp lựa chọn chiến lược rollout, xử lý thay đổi dữ liệu, tự động hóa CI/CD và hoàn tác an toàn khi triển khai gặp lỗi. Bài học này kết nối các hoạt động đó thành một quy trình có thể **tái lập**, **truy vết** và **phục hồi**.

Một lần triển khai thành công chưa đủ để chứng minh quy trình đáng tin cậy. Đội ngũ còn phải trả lời được ba câu hỏi:

- **Có thể tái lập không?** Nếu triển khai lại cùng một bản phát hành với cùng đầu vào đã kiểm soát, hệ thống có đạt trạng thái mong đợi mà không phụ thuộc vào thao tác thủ công hoặc trạng thái ẩn hay không?
- **Có thể truy vết không?** Khi một phiên bản gây lỗi, có thể xác định chính xác mã nguồn, lần build, artifact, cấu hình, người phê duyệt, môi trường, thời điểm và các bước rollout đã tạo ra trạng thái đang chạy hay không?
- **Có thể phục hồi không?** Khi phát hiện sự cố, đội ngũ có thể đưa dịch vụ về trạng thái an toàn trong thời gian chấp nhận được, đồng thời bảo toàn tính nhất quán của dữ liệu hay không?

Ba khả năng này phụ thuộc lẫn nhau. Tái lập tạo ra đầu vào triển khai rõ ràng; truy vết giúp tìm đúng thay đổi và phạm vi ảnh hưởng; phục hồi sử dụng thông tin đó để chọn và xác minh hành động khắc phục. Nếu thiếu một trong ba, quy trình triển khai sẽ khó kiểm soát khi có sự cố.

## 1. Quy trình triển khai đáng tin cậy cần những thuộc tính nào?

Triển khai là quá trình đưa một phiên bản ứng dụng và các thay đổi liên quan vào môi trường đích. Một quy trình tốt cần kiểm soát ít nhất các thành phần sau:

| Thành phần | Câu hỏi cần trả lời | Bằng chứng nên lưu |
|---|---|---|
| Mã nguồn | Phiên bản nào được phát hành? | Commit ID, nhánh hoặc tag, trạng thái kiểm tra |
| Build | Artifact được tạo bằng công cụ và phụ thuộc nào? | CI run ID, phiên bản compiler, dependency lock, build provenance |
| Artifact | Chính xác gói nào đang được triển khai? | Tên, phiên bản, digest/checksum, chữ ký nếu có |
| Cấu hình | Giá trị cấu hình nào áp dụng cho môi trường? | Phiên bản cấu hình, tham chiếu secret, thay đổi đã phê duyệt |
| Hạ tầng | Ứng dụng chạy trên nền tảng nào? | Phiên bản manifest/IaC, cluster hoặc region, tài nguyên đích |
| Rollout | Bản phát hành được đưa vào lưu lượng ra sao? | Chiến lược, tỷ lệ traffic, từng bước và thời điểm |
| Xác minh | Điều kiện nào chứng minh bản phát hành hoạt động tốt? | Health check, smoke test, metric, log và kết quả kiểm tra |
| Phục hồi | Có thể trở lại trạng thái an toàn bằng cách nào? | Phiên bản trước, kế hoạch rollback/roll-forward, trạng thái dữ liệu |

Các thuộc tính này phải được xác định trước khi phát hành. Nếu chỉ bổ sung log sau khi sự cố xảy ra, nhiều thông tin quan trọng như digest của image cũ, cấu hình trước đó hoặc tỷ lệ traffic tại thời điểm lỗi có thể đã mất.

### 1.1. Tái lập không đồng nghĩa với chạy lại một lệnh

Chạy lại cùng một lệnh triển khai không bảo đảm tạo ra cùng kết quả. Kết quả có thể khác nếu:

- Tag artifact trỏ đến nội dung mới vì artifact bị ghi đè.
- Dependency hoặc image nền được lấy theo tag động như **latest**.
- Cấu hình được sửa trực tiếp trên máy chủ hoặc trong giao diện quản trị.
- Secret, biến môi trường hoặc tham số runtime thay đổi mà không có phiên bản.
- Hạ tầng đã bị chỉnh sửa ngoài quy trình Infrastructure as Code.
- Script triển khai phụ thuộc vào thư mục hiện tại, trạng thái máy hoặc dữ liệu tạm.
- Retry một bước tạo ra tài nguyên trùng lặp hoặc áp dụng thay đổi hai lần.

Vì vậy, tái lập cần kiểm soát đầu vào, ghi lại phiên bản của chúng và làm cho các thao tác có thể lặp lại an toàn. Kết quả runtime vẫn có thể chịu ảnh hưởng của dữ liệu, thời gian, tải và dịch vụ bên ngoài; mục tiêu thực tế là tái tạo được **bản phát hành và trạng thái triển khai đã khai báo**, đồng thời có thể giải thích những khác biệt do môi trường vận hành.

### 1.2. Truy vết phải nối được các mắt xích

Một commit ID riêng lẻ chưa đủ. Khi cần điều tra, đội ngũ phải lần theo chuỗi liên kết từ thay đổi nguồn đến tiến trình đang phục vụ người dùng:

~~~mermaid
flowchart LR
    A["Commit nguồn"] --> B["CI build"]
    B --> C["Artifact + digest"]
    C --> D["Manifest phát hành"]
    D --> E["Cấu hình + môi trường"]
    E --> F["Rollout"]
    F --> G["Runtime"]
    G --> H["Health check và quan sát"]
    H --> I["Quyết định tiếp tục hoặc phục hồi"]
~~~

Mỗi mắt xích cần có định danh ổn định và liên kết đến mắt xích trước đó. Ví dụ, bản ghi rollout phải chỉ ra digest artifact đã dùng, phiên bản cấu hình, môi trường đích và CI run tạo artifact đó. Khi các định danh không khớp, việc truy vết thường phải dựa vào suy đoán.

## 2. Xây dựng khả năng tái lập

### 2.1. Build một lần, promote cùng artifact

Một nguyên tắc quan trọng của CI/CD là **build một lần và promote cùng artifact qua các môi trường**. Pipeline tạo artifact từ một commit đã xác định; sau đó cùng artifact đó được kiểm thử, đưa lên staging và promote lên production. Mỗi môi trường có cấu hình riêng, nhưng không biên dịch lại mã nguồn để tạo một gói khác.

Ví dụ, nếu staging chạy image **registry.example/app:2.4.1** nhưng production được build lại từ cùng tag sau đó, hai môi trường có thể nhận hai nội dung khác nhau. Tag thường là tên dễ đọc và có thể bị di chuyển. Digest như **sha256:...** định danh nội dung cụ thể, nên phù hợp để xác nhận chính xác artifact.

~~~yaml
release:
  service: checkout-api
  version: "2.4.1"
  source:
    repository: example/checkout-api
    commit: "7f3a91c..."
  artifact:
    image: registry.example/checkout-api
    digest: "sha256:8a4d...c21f"
  build:
    pipeline: "checkout-api-ci"
    run_id: "build-1842"
  configuration:
    environment: production
    revision: "checkout-production-57"
  deployment:
    strategy: canary
    initial_traffic_percent: 5
~~~

Đây là ví dụ về manifest phát hành. Các trường cụ thể tùy nền tảng, nhưng manifest nên đủ để nhận diện nguồn, artifact, cấu hình, môi trường và chiến lược rollout. Không đưa giá trị secret trực tiếp vào manifest; chỉ lưu tham chiếu đến secret có quyền truy cập phù hợp.

### 2.2. Cố định và ghi nhận môi trường build

Để build có thể tái lập, cần kiểm soát các đầu vào ảnh hưởng đến kết quả:

- Khóa phiên bản dependency bằng lockfile và kiểm tra lockfile trong CI.
- Cố định phiên bản runtime, compiler, package manager và công cụ build.
- Dùng image nền theo digest thay vì chỉ dựa vào tag có thể thay đổi.
- Ghi nhận tham số build, biến môi trường không nhạy cảm và nguồn artifact.
- Hạn chế tải dependency không được khóa phiên bản trong lúc build.
- Chuẩn hóa các yếu tố không cần thiết như timestamp hoặc thứ tự đóng gói nếu công cụ hỗ trợ.
- Tạo checksum hoặc digest sau build và xác minh lại trước khi triển khai.

Không phải dự án nào cũng tạo được binary giống từng byte qua mọi lần build. Tuy nhiên, pipeline vẫn có thể tạo bằng chứng về nguồn, công cụ, dependency và đầu vào đã dùng. Với các hệ thống yêu cầu bảo đảm cao hơn, có thể bổ sung chữ ký artifact, build provenance và Software Bill of Materials (SBOM) để hỗ trợ kiểm tra nguồn gốc và thành phần phụ thuộc.

### 2.3. Quản lý cấu hình như một phần của bản phát hành

Artifact giống nhau nhưng cấu hình khác nhau có thể tạo hành vi khác nhau. Vì vậy, cần tách cấu hình theo môi trường và quản lý thay đổi cấu hình bằng quy trình có thể truy vết.

Một cấu hình có thể gồm:

- Tham số ứng dụng như timeout, giới hạn kết nối hoặc feature flag.
- Địa chỉ dịch vụ phụ thuộc và endpoint.
- Tài nguyên runtime như CPU, memory và số replica.
- Chính sách mạng, quyền truy cập và cấu hình TLS.
- Tham chiếu đến secret trong hệ thống quản lý bí mật.

Nên lưu phiên bản cấu hình hoặc commit cấu hình cùng bản ghi phát hành. Với secret, chỉ ghi tên secret, phiên bản hoặc định danh tham chiếu; không ghi giá trị bí mật vào log, manifest hay hệ thống theo dõi phát hành. Quyền đọc secret phải được giới hạn theo service và môi trường.

Khi cần tái lập một bản phát hành cũ, đội ngũ phải biết cấu hình nào đã áp dụng lúc đó. Nếu cấu hình chỉ tồn tại dưới dạng giá trị được chỉnh trực tiếp trong production, việc phục hồi chính xác có thể không khả thi.

### 2.4. Quản lý hạ tầng và thao tác triển khai theo trạng thái khai báo

Infrastructure as Code (IaC) giúp mô tả hạ tầng bằng file có phiên bản. Một thay đổi tài nguyên có thể được review, kiểm tra và áp dụng qua pipeline tương tự mã nguồn ứng dụng. Cách này giảm cấu hình lệch giữa các môi trường và tạo lịch sử thay đổi.

Các thao tác triển khai nên có tính **idempotent**: chạy lại cùng một thao tác với cùng đầu vào không tạo thêm tác động ngoài ý muốn. Ví dụ, khai báo mong muốn có ba replica và để controller hội tụ về ba replica thường an toàn hơn việc chạy lệnh “tăng thêm ba replica” mỗi lần pipeline retry.

Để đạt được điều đó:

1. Mô tả trạng thái mong muốn thay vì chuỗi thao tác phụ thuộc trạng thái trước đó.
2. Kiểm tra trạng thái hiện tại trước khi áp dụng thay đổi.
3. Dùng lock hoặc cơ chế tuần tự hóa khi nhiều pipeline có thể triển khai cùng một service.
4. Phân biệt lỗi có thể retry với lỗi cần dừng để điều tra.
5. Ghi nhận kết quả từng bước để retry không lặp lại tác động đã hoàn tất.
6. Phát hiện configuration drift giữa trạng thái thực tế và trạng thái khai báo.

Idempotency không thay thế việc kiểm tra trước và sau thao tác. Một lệnh có thể chạy lặp lại an toàn nhưng vẫn triển khai sai môi trường nếu biến môi trường hoặc target bị cấu hình nhầm.

## 3. Thiết kế khả năng truy vết đầu cuối

### 3.1. Tạo một release record thống nhất

Release record là bản ghi tập hợp thông tin nhận diện một lần phát hành. Có thể lưu dưới dạng YAML/JSON, metadata của hệ thống CI/CD hoặc bản ghi trong hệ thống quản lý release. Điều quan trọng là các hệ thống liên quan dùng chung một release ID hoặc correlation ID.

Một release record hữu ích thường chứa:

| Nhóm thông tin | Trường nên có |
|---|---|
| Nhận diện | Release ID, service, version, môi trường |
| Nguồn | Repository, commit, pull request hoặc change request |
| Build | Pipeline, run ID, thời điểm, kết quả kiểm tra |
| Artifact | Registry, tên artifact, tag, digest, chữ ký nếu có |
| Cấu hình | Config revision, secret reference/version, feature flag revision |
| Phê duyệt | Người hoặc hệ thống phê duyệt, thời điểm, phạm vi |
| Triển khai | Target, strategy, rollout step, tỷ lệ traffic |
| Xác minh | Test result, health status, metric và log reference |
| Kết quả | Thành công, thất bại, bị hủy, rollback hoặc roll-forward |

Thông tin phải được ghi từ nguồn sự thật của từng hệ thống. Không nên nhập lại thủ công commit hoặc digest nếu pipeline có thể lấy trực tiếp từ metadata của build. Việc sao chép bằng tay dễ tạo sai lệch giữa báo cáo và trạng thái thực tế.

### 3.2. Ghi sự kiện theo thời gian

Ngoài release record tổng hợp, pipeline nên phát ra sự kiện cho các mốc quan trọng: bắt đầu, kiểm tra trước triển khai, thay đổi tài nguyên, bắt đầu rollout, chuyển tỷ lệ traffic, kiểm tra sức khỏe, hoàn tất hoặc phục hồi. Mỗi sự kiện nên có:

- Timestamp có múi giờ hoặc chuẩn UTC.
- Release ID và deployment ID.
- Service, môi trường và target.
- Actor hoặc service account thực hiện.
- Hành động và trạng thái trước/sau nếu phù hợp.
- Kết quả, lỗi và liên kết đến log chi tiết.

Ví dụ một sự kiện rollout:

~~~json
{
  "event": "deployment.traffic_shifted",
  "timestamp": "2026-12-02T08:15:30Z",
  "release_id": "checkout-api-2.4.1-prod",
  "deployment_id": "deploy-9327",
  "service": "checkout-api",
  "environment": "production",
  "artifact_digest": "sha256:8a4d...c21f",
  "config_revision": "checkout-production-57",
  "traffic_percent": 5,
  "actor": "release-pipeline",
  "result": "success"
}
~~~

Log sự kiện nên có cấu trúc để hệ thống có thể lọc và liên kết. Nội dung log không được chứa mật khẩu, token, private key hoặc dữ liệu cá nhân không cần thiết. Với hành động nhạy cảm, cần bảo vệ quyền ghi và quyền sửa/xóa log; nếu log có thể bị thay đổi mà không để lại dấu vết, độ tin cậy của bằng chứng truy vết sẽ giảm.

### 3.3. Kết nối log, metric, trace và thay đổi phát hành

Khi người dùng báo lỗi, đội vận hành cần xác định lỗi có bắt đầu sau một lần phát hành hay không. Có thể liên kết:

- **Log** để xem sự kiện và lỗi cụ thể.
- **Metric** để nhận diện xu hướng như tỷ lệ lỗi, độ trễ, CPU, memory và số request.
- **Distributed trace** để lần theo một request qua nhiều dịch vụ.
- **Deployment event** để biết thời điểm rollout, thay đổi traffic và phiên bản đang chạy.

Dùng release ID, deployment ID, service name và trace ID nhất quán giúp chuyển từ một biểu đồ lỗi sang đúng lần triển khai liên quan. Timestamp cần được đồng bộ giữa các hệ thống; nếu đồng hồ lệch đáng kể, thứ tự sự kiện có thể bị hiểu sai.

### 3.4. Phân biệt truy vết với giám sát

Giám sát trả lời “dịch vụ hiện đang hoạt động như thế nào?”. Truy vết triển khai trả lời “trạng thái này được tạo ra bởi thay đổi nào và qua những bước nào?”. Hai khả năng bổ sung cho nhau:

- Metric có thể cho thấy tỷ lệ lỗi tăng, nhưng release record giúp xác định phiên bản vừa được rollout.
- Log có thể cho thấy lỗi kết nối cơ sở dữ liệu, nhưng config revision giúp tìm thay đổi timeout hoặc endpoint.
- Trace có thể chỉ ra một dịch vụ phụ thuộc gây chậm, trong khi deployment event cho biết dịch vụ đó vừa thay đổi phiên bản.

Do đó, mỗi lần triển khai phải tạo sự kiện đủ rõ để hệ thống quan sát có thể đánh dấu thời điểm và phiên bản mới.

## 4. Thiết kế khả năng phục hồi

Phục hồi là khả năng đưa hệ thống trở lại trạng thái an toàn sau một thay đổi thất bại. Trạng thái an toàn không nhất thiết là phiên bản cũ nhất; đó là trạng thái đáp ứng yêu cầu về tính đúng đắn, tính sẵn sàng và dữ liệu.

### 4.1. Phân biệt rollback và roll-forward

**Rollback** đưa ứng dụng hoặc cấu hình trở về phiên bản trước đã biết là hoạt động tốt. Cách này phù hợp khi phiên bản mới gây lỗi và phiên bản trước vẫn tương thích với trạng thái dữ liệu hiện tại.

**Roll-forward** sửa lỗi bằng một bản phát hành mới hơn. Cách này phù hợp khi rollback không an toàn, khi thay đổi dữ liệu không thể đảo ngược, hoặc khi bản sửa lỗi nhỏ có thể khôi phục dịch vụ nhanh hơn.

| Tiêu chí | Rollback | Roll-forward |
|---|---|---|
| Hành động | Khôi phục artifact/cấu hình trước | Triển khai bản sửa mới |
| Tốc độ | Có thể nhanh nếu đã chuẩn bị sẵn | Phụ thuộc build, kiểm tra và rollout |
| Điều kiện | Phiên bản cũ tương thích với dữ liệu và hạ tầng hiện tại | Có thể tạo và xác minh bản sửa trong thời gian chấp nhận được |
| Rủi ro | Không tương thích schema, mất thay đổi cấu hình, lỗi tái diễn | Bản sửa mới tiếp tục gây lỗi hoặc mở rộng phạm vi ảnh hưởng |
| Bằng chứng cần có | Digest và config revision trước, cách chuyển traffic | Release record mới, kiểm thử và xác minh sau phát hành |

Quyết định phải dựa trên tác động thực tế và khả năng tương thích, không dựa vào thói quen luôn rollback khi có lỗi.

### 4.2. Tách phục hồi ứng dụng khỏi phục hồi dữ liệu

Đưa image ứng dụng về phiên bản cũ không tự động khôi phục dữ liệu. Nếu phiên bản mới đã thay đổi schema, ghi dữ liệu theo định dạng mới hoặc chạy migration phá hủy, ứng dụng cũ có thể không đọc được dữ liệu hiện tại.

Một số nguyên tắc bảo vệ dữ liệu:

- **Backup có thể khôi phục:** kiểm tra định kỳ khả năng restore; một bản backup chưa từng được thử phục hồi chưa phải bằng chứng đủ mạnh.
- **Migration tương thích ngược:** thiết kế để phiên bản ứng dụng cũ và mới có thể cùng hoạt động trong giai đoạn chuyển tiếp.
- **Expand-contract:** mở rộng schema trước, triển khai ứng dụng hỗ trợ cả cấu trúc cũ và mới, chuyển đổi dữ liệu, rồi mới loại bỏ cấu trúc cũ trong một lần phát hành sau.
- **Migration có kiểm soát:** lưu trạng thái migration, kiểm tra điều kiện trước khi chạy và tránh chạy lại thao tác không idempotent.
- **Đối soát dữ liệu:** sau phục hồi, kiểm tra số lượng, ràng buộc, tính toàn vẹn và các nghiệp vụ quan trọng.

Ví dụ, khi đổi cột **customer_name** thành **display_name**, không nên xóa cột cũ trong cùng lần phát hành mà ứng dụng mới bắt đầu ghi cột mới. Có thể thêm cột mới, cho ứng dụng đọc/ghi tương thích cả hai, backfill dữ liệu, xác minh, sau đó mới loại bỏ cột cũ khi không còn phiên bản nào phụ thuộc vào nó.

### 4.3. Chuẩn bị trước điều kiện phục hồi

Kế hoạch phục hồi nên được chuẩn bị và kiểm tra trước khi production gặp sự cố:

1. Lưu digest artifact hiện tại và artifact ổn định trước đó.
2. Lưu config revision và các tham chiếu secret tương ứng.
3. Xác định thứ tự chuyển traffic, scale và kiểm tra sau khi đổi phiên bản.
4. Kiểm tra tính tương thích giữa phiên bản ứng dụng và schema dữ liệu.
5. Xác định người hoặc vai trò có quyền kích hoạt phục hồi.
6. Đặt ngưỡng dừng rollout và điều kiện kích hoạt rollback/roll-forward.
7. Xác định cách khôi phục dữ liệu, backup và mức mất dữ liệu chấp nhận được.
8. Thử diễn tập trong môi trường phù hợp và ghi lại thời gian thực hiện.

Hai chỉ số thường dùng để xác định mục tiêu phục hồi là:

- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

RTO và RPO cần được xác định theo yêu cầu nghiệp vụ. Một dịch vụ có thể phục hồi ứng dụng trong vài phút nhưng vẫn không đạt mục tiêu nếu dữ liệu mới ghi bị mất vượt quá RPO.

### 4.4. Phát hiện lỗi và tự động dừng rollout

Một quy trình phục hồi tốt cần phát hiện vấn đề sớm. Có thể dùng:

- Readiness check để xác định instance có đủ điều kiện nhận traffic.
- Liveness check để phát hiện tiến trình bị treo và cần khởi động lại.
- Startup check để tránh kiểm tra liveness quá sớm khi ứng dụng đang khởi động.
- Smoke test để kiểm tra luồng chức năng quan trọng sau khi triển khai.
- Synthetic monitoring để mô phỏng hành vi người dùng.
- Metric về error rate, latency, saturation và tỷ lệ request thành công.

Không nên chỉ dựa vào việc tiến trình đang chạy hoặc endpoint trả HTTP 200. Một ứng dụng có thể “healthy” ở mức tiến trình nhưng vẫn lỗi nghiệp vụ, không kết nối được dịch vụ phụ thuộc hoặc ghi dữ liệu sai.

Ngưỡng tự động dừng cần có cửa sổ quan sát và điều kiện đủ tin cậy. Ví dụ, tỷ lệ lỗi tăng trong vài request đơn lẻ có thể là nhiễu; tỷ lệ lỗi tăng liên tục cùng độ trễ p95 vượt ngưỡng trong cửa sổ đã định là tín hiệu mạnh hơn. Ngưỡng cụ thể phải dựa trên baseline và SLO của dịch vụ.

## 5. Kết hợp chiến lược rollout với khả năng phục hồi

Chiến lược rollout quyết định cách phiên bản mới tiếp xúc với người dùng. Nó cũng quyết định mức độ dễ dàng khi dừng hoặc phục hồi.

| Chiến lược | Cách hoạt động | Điểm hỗ trợ phục hồi | Điều cần kiểm soát |
|---|---|---|---|
| Rolling | Thay instance theo từng nhóm | Có thể dừng giữa chừng và giữ instance cũ nếu nền tảng hỗ trợ | Phiên bản cũ/mới phải tương thích khi cùng chạy |
| Blue-green | Chuẩn bị môi trường mới rồi chuyển traffic | Có thể chuyển traffic về môi trường cũ nhanh | Dữ liệu dùng chung, session và thay đổi schema |
| Canary | Chuyển một phần nhỏ traffic trước | Giới hạn phạm vi ảnh hưởng và quan sát trước khi mở rộng | Chọn mẫu traffic, ngưỡng metric và thời gian quan sát |
| Recreate | Dừng phiên bản cũ rồi chạy phiên bản mới | Quy trình đơn giản, dễ hiểu | Có thể gây downtime; cần kế hoạch khôi phục rõ |

Một rollout an toàn thường chia thành các bước:

~~~mermaid
flowchart TD
    A["Kiểm tra đầu vào và quyền triển khai"] --> B["Xác minh artifact, cấu hình, target"]
    B --> C["Triển khai phạm vi nhỏ"]
    C --> D["Health check và smoke test"]
    D --> E{"Metric trong ngưỡng?"}
    E -->|Có| F["Tăng traffic theo từng bước"]
    F --> G{"Xác minh cuối cùng đạt?"}
    G -->|Có| H["Hoàn tất release"]
    G -->|Không| I["Dừng rollout và đánh giá phục hồi"]
    E -->|Không| I
    I --> J["Rollback hoặc roll-forward"]
    J --> K["Kiểm tra dịch vụ và dữ liệu"]
    K --> L["Ghi nhận kết quả, đóng sự cố"]
~~~

Canary và blue-green giảm rủi ro khi chuyển traffic, nhưng không tự bảo đảm rollback an toàn. Nếu migration đã xóa dữ liệu hoặc phiên bản cũ không tương thích schema mới, chuyển traffic về ứng dụng cũ vẫn có thể làm sự cố nghiêm trọng hơn. Vì vậy, rollout phải được phối hợp với kế hoạch thay đổi dữ liệu và tương thích phiên bản.

Feature flag cũng hỗ trợ phục hồi. Khi một chức năng mới gây lỗi nhưng phần còn lại của ứng dụng ổn định, có thể tắt flag để vô hiệu hóa chức năng đó mà không cần rollback toàn bộ artifact. Flag cần có chủ sở hữu, trạng thái được ghi nhận, quy tắc truy vết và thời hạn dọn dẹp để tránh tạo cấu hình khó hiểu.

## 6. Quy trình xử lý một lần triển khai thất bại

Khi có tín hiệu lỗi sau phát hành, đội ngũ nên đi theo một quy trình thống nhất:

### Bước 1: Xác nhận sự cố và giới hạn phạm vi

Kiểm tra metric, log, trace, health check và phản ánh từ người dùng. Xác định service, môi trường, region, nhóm request và thời điểm bắt đầu. So sánh với thời điểm rollout để đánh giá mối liên hệ, nhưng không kết luận nguyên nhân chỉ vì hai sự kiện xảy ra gần nhau.

### Bước 2: Dừng mở rộng phạm vi ảnh hưởng

Tạm dừng rollout hoặc giữ nguyên tỷ lệ canary. Nếu cần, chuyển traffic khỏi instance lỗi hoặc tắt feature flag liên quan. Tránh tiếp tục promote khi chưa hiểu được tín hiệu bất thường.

### Bước 3: Truy vết bản phát hành

Dùng deployment ID hoặc release ID để xác định:

- Artifact digest đang chạy và digest trước đó.
- Commit và CI run tạo artifact.
- Config revision, feature flag và secret reference.
- Migration hoặc thay đổi hạ tầng đã chạy.
- Thời điểm, tỷ lệ traffic và kết quả từng bước rollout.

### Bước 4: Đánh giá khả năng tương thích và chọn phương án

Xác định phiên bản cũ có thể chạy với schema, dữ liệu, message queue và cấu hình hiện tại hay không. Chọn rollback, roll-forward, tắt feature flag hoặc một biện pháp giảm thiểu khác. Nếu dữ liệu có nguy cơ bị sai hoặc mất, ưu tiên bảo toàn dữ liệu và kích hoạt quy trình xử lý dữ liệu tương ứng.

### Bước 5: Thực hiện phục hồi có kiểm soát

Chỉ người hoặc pipeline có quyền phù hợp mới thực hiện. Ghi lại hành động, artifact/config được chọn, thời điểm và kết quả. Nếu thao tác thất bại giữa chừng, giữ nguyên bằng chứng và xác định trạng thái thực tế trước khi retry.

### Bước 6: Xác minh sau phục hồi

Kiểm tra readiness, smoke test, error rate, latency, saturation, luồng nghiệp vụ và tính nhất quán dữ liệu. Xác nhận traffic đã đi đến phiên bản mong muốn, các instance lỗi đã được xử lý và không còn rollout đang chạy dở.

### Bước 7: Ghi nhận và cải thiện

Lưu timeline, quyết định, tác động, nguyên nhân đã xác minh và các giả thuyết chưa được xác minh. Tạo hành động khắc phục có chủ sở hữu và thời hạn: bổ sung kiểm tra, sửa pipeline, cải thiện quan sát, điều chỉnh migration hoặc diễn tập phục hồi.

## 7. Ví dụ thực tế: canary gây tăng lỗi thanh toán

Giả sử dịch vụ **checkout-api** phát hành phiên bản **2.4.1**. Pipeline đã build image, lưu digest, kiểm thử và tạo release record. Production bắt đầu canary với 5% traffic. Sau vài phút, error rate của luồng thanh toán tăng và độ trễ p95 vượt ngưỡng.

Nhờ release ID, đội vận hành xác định được:

- Canary đang chạy artifact digest của phiên bản **2.4.1**.
- Cấu hình production đã dùng revision **checkout-production-57**.
- Một thay đổi mới điều chỉnh timeout khi gọi dịch vụ thanh toán.
- Phiên bản **2.4.0** vẫn có thể chạy với schema dữ liệu hiện tại.
- Không có migration phá hủy nào được thực hiện trong release này.

Đội vận hành dừng rollout ở 5%, chuyển traffic về phiên bản **2.4.0**, khôi phục config revision trước và chạy smoke test thanh toán. Sau đó, metric trở về baseline và dữ liệu giao dịch được đối soát. Sự cố được ghi lại cùng deployment ID và các mốc thời gian.

Nếu cùng tình huống nhưng phiên bản mới đã thực hiện migration không tương thích, việc chỉ chuyển traffic về **2.4.0** có thể làm ứng dụng cũ lỗi khi đọc dữ liệu. Đội ngũ khi đó phải đánh giá phương án roll-forward hoặc khôi phục dữ liệu theo kế hoạch đã chuẩn bị. Ví dụ này cho thấy khả năng rollback phụ thuộc vào thiết kế thay đổi dữ liệu từ trước khi phát hành.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng tag artifact có thể bị ghi đè | Không xác định được chính xác image đã chạy | Triển khai theo digest, giữ tag để con người dễ đọc |
| Build lại cho từng môi trường | Staging và production có thể chạy nội dung khác nhau | Build một lần, promote cùng artifact |
| Sửa cấu hình trực tiếp trên production | Không tái tạo được trạng thái trước đó | Quản lý config có version, review và readback |
| Chỉ log “deploy thành công” | Không biết artifact, target và bước rollout cụ thể | Ghi release ID, digest, config revision và event |
| Retry script không idempotent | Tạo tài nguyên hoặc migration trùng lặp | Thiết kế thao tác theo trạng thái, có checkpoint |
| Rollback ứng dụng mà bỏ qua schema | Phiên bản cũ không đọc được dữ liệu mới | Thiết kế migration tương thích và expand-contract |
| Chỉ kiểm tra tiến trình đang chạy | Lỗi nghiệp vụ có thể không được phát hiện | Kết hợp health check, smoke test và SLI |
| Không thử restore backup | Phát hiện backup hỏng khi đã có sự cố | Diễn tập restore và đối soát dữ liệu |
| Log chứa secret hoặc dữ liệu nhạy cảm | Tăng nguy cơ lộ thông tin | Redact, giới hạn quyền và đặt chính sách lưu trữ |
| Không ghi lại thao tác phục hồi | Khó điều tra và dễ lặp lại sự cố | Ghi event cho cả rollback, roll-forward và thay đổi traffic |

## 9. Bộ kiểm tra trước và sau phát hành

### Trước khi triển khai

- [ ] Commit nguồn và trạng thái kiểm tra được xác định.
- [ ] Artifact đã được build, kiểm thử và định danh bằng digest.
- [ ] Dependency, image nền và công cụ build được khóa phiên bản phù hợp.
- [ ] Cấu hình môi trường có revision rõ ràng; secret chỉ được tham chiếu an toàn.
- [ ] Hạ tầng đích và thay đổi IaC đã được review.
- [ ] Release record liên kết được commit, CI run, artifact và config.
- [ ] Tương thích giữa phiên bản ứng dụng và schema dữ liệu đã được đánh giá.
- [ ] Có ngưỡng dừng rollout, kế hoạch rollback/roll-forward và người có quyền thực hiện.
- [ ] Các kiểm tra sau triển khai và tiêu chí phục hồi đã được xác định.

### Trong khi triển khai

- [ ] Pipeline dùng đúng artifact digest và target đã phê duyệt.
- [ ] Các bước rollout được ghi lại với thời gian và trạng thái.
- [ ] Health check, smoke test và metric được theo dõi.
- [ ] Traffic chỉ tăng khi bước xác minh trước đó đạt yêu cầu.
- [ ] Khi có tín hiệu lỗi, rollout được dừng hoặc giới hạn phạm vi.
- [ ] Retry không tạo tác động lặp ngoài ý muốn.

### Sau khi triển khai hoặc phục hồi

- [ ] Phiên bản và cấu hình thực tế khớp release record.
- [ ] Các luồng nghiệp vụ quan trọng hoạt động đúng.
- [ ] Error rate, latency và saturation trở lại ngưỡng chấp nhận.
- [ ] Dữ liệu và migration được đối soát.
- [ ] Không còn rollout hoặc thay đổi dở dang.
- [ ] Kết quả, sự kiện và quyết định được lưu để truy vết.
- [ ] Hành động khắc phục có người phụ trách và thời hạn.

## 10. Đo lường mức độ trưởng thành

Có thể đánh giá quy trình triển khai qua những câu hỏi và chỉ số thực tế:

| Khả năng | Dấu hiệu tốt | Dấu hiệu cần cải thiện |
|---|---|---|
| Tái lập | Có thể triển khai lại đúng digest và config revision đã ghi | Phải tìm file build, hỏi người thao tác hoặc sửa tay |
| Truy vết | Từ một instance có thể lần về release record và commit | Không biết instance đang chạy artifact nào |
| Phục hồi | Có thể thực hiện phương án đã diễn tập trong mục tiêu RTO/RPO | Rollback chỉ tồn tại dưới dạng hướng dẫn chưa kiểm chứng |
| Tự động hóa | Pipeline kiểm tra đầu vào, dừng theo ngưỡng và ghi sự kiện | Quyết định phụ thuộc thao tác thủ công không có audit |
| Tính nhất quán dữ liệu | Migration tương thích, backup được restore thử | Rollback ứng dụng có thể làm dữ liệu không đọc được |

Một số chỉ số vận hành hữu ích gồm:

- **Deployment frequency:** tần suất triển khai.
- **Change failure rate:** tỷ lệ triển khai dẫn đến suy giảm dịch vụ hoặc cần can thiệp khẩn cấp.
- **Time to restore service:** thời gian từ lúc phát hiện sự cố đến khi dịch vụ trở lại trạng thái chấp nhận được.
- **Deployment lead time:** thời gian từ khi thay đổi được chấp nhận đến khi chạy trong môi trường đích.
- **Rollback/roll-forward success rate:** tỷ lệ các lần phục hồi hoàn tất đúng kế hoạch.

Không nên tối ưu một chỉ số riêng lẻ. Tăng tần suất triển khai mà không có khả năng truy vết và phục hồi có thể làm tăng rủi ro. Mục tiêu là giảm thời gian đưa thay đổi an toàn đến người dùng và giảm thời gian khôi phục khi thay đổi gây lỗi.

## 11. Kết luận

Một quy trình triển khai có khả năng tái lập cần xác định rõ mã nguồn, artifact, cấu hình và môi trường; khả năng truy vết cần nối các đầu vào đó với từng bước rollout và trạng thái runtime; khả năng phục hồi cần có phương án đã kiểm chứng cho cả ứng dụng, cấu hình, hạ tầng và dữ liệu.

Khi thiết kế CI/CD, hãy xem release record, sự kiện triển khai, kiểm tra sức khỏe và kế hoạch phục hồi là thành phần của cùng một vòng đời. Mỗi bản phát hành cần để lại đủ bằng chứng để trả lời “đã triển khai điều gì?”, “đang chạy ở đâu?” và “làm thế nào để trở lại trạng thái an toàn?”. Đây là nền tảng để phát hành thường xuyên mà vẫn kiểm soát được rủi ro.
