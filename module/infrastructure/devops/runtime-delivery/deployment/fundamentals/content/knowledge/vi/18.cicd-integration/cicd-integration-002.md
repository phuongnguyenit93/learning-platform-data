# Gắn giai đoạn triển khai với gói đã qua kiểm tra

Một pipeline CI/CD đáng tin cậy cần bảo đảm gói được đưa vào production chính là gói đã được build, kiểm tra và phê duyệt ở các giai đoạn trước. Nếu pipeline build lại ở mỗi môi trường, artifact production có thể khác artifact đã chạy qua test hoặc staging dù cùng một commit nguồn. Khác biệt về dependency, image nền, thời điểm build hoặc tham số đóng gói có thể tạo ra lỗi khó truy nguyên.

Vì vậy, một nguyên tắc quan trọng là **build một lần, kiểm tra và promote cùng một artifact qua các môi trường**. Mỗi giai đoạn triển khai nhận một định danh artifact bất biến cùng bằng chứng kiểm thử tương ứng; môi trường cung cấp cấu hình và secrets riêng. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, cách tích hợp này liên kết hoạt động CI với quyết định CD, giúp kiểm soát chính xác nội dung phát hành và truy vết được vì sao một gói được phép đi tiếp.

## 1. CI tạo gói có thể phát hành, CD triển khai gói đó

Continuous Integration (CI) tự động tích hợp thay đổi mã nguồn và kiểm tra chúng. Continuous Delivery/Deployment (CD) điều phối việc đưa gói đã đủ điều kiện đến các môi trường đích.

Một luồng tổng quát gồm:

1. Nhận thay đổi từ repository và xác định commit nguồn.
2. Build ứng dụng cùng dependency theo quy trình được kiểm soát.
3. Chạy kiểm thử và kiểm tra chất lượng cần thiết.
4. Đóng gói artifact, tạo định danh bất biến và publish vào registry.
5. Gắn bằng chứng build, test, scan và provenance với artifact.
6. Xác minh artifact trước khi triển khai vào môi trường đầu tiên.
7. Promote cùng artifact qua test, staging và production theo các cổng kiểm soát.
8. Xác minh sau triển khai và ghi nhận kết quả release.

```mermaid
flowchart TD
    A[Source commit] --> B[Build once]
    B --> C[Unit and integration tests]
    C --> D[Package and publish immutable artifact]
    D --> E[Attach test and provenance evidence]
    E --> F[Verify artifact identity]
    F --> G[Deploy to test]
    G --> H[Test deployed package]
    H --> I{Quality gate passes?}
    I -- No --> X[Stop and report]
    I -- Yes --> J[Promote same artifact to staging]
    J --> K[Staging verification and approval]
    K --> L[Promote same artifact to production]
    L --> M[Post-deployment verification]
```

CI và CD có thể chạy trong cùng một hệ thống pipeline hoặc qua nhiều hệ thống tích hợp. Dù kiến trúc nào được dùng, ranh giới bàn giao cần rõ: CI cung cấp artifact và bằng chứng; CD xác minh chúng rồi triển khai đúng artifact đến đích được chọn.

## 2. Vì sao cần build một lần và promote cùng artifact?

Nếu mỗi môi trường tự build lại, cùng một commit có thể tạo ra các gói khác nhau do:

- Dependency chưa được khóa phiên bản hoặc registry trả về nội dung khác.
- Image nền, compiler, SDK hoặc build tool đã thay đổi.
- Thời điểm build làm thay đổi metadata, timestamp hoặc nội dung đóng gói.
- Build script nhận biến môi trường khác nhau và tạo nội dung khác.
- Runner hoặc môi trường build có khác biệt về kiến trúc và hệ điều hành.

Khi build một lần, pipeline kiểm tra một artifact cụ thể rồi chuyển chính artifact đó qua các môi trường. Staging và production có thể dùng endpoint, secret và cấu hình khác nhau, nhưng nội dung phần mềm cần triển khai vẫn giữ nguyên.

Điều này tạo ra một chuỗi bằng chứng dễ kiểm tra: commit nguồn → pipeline build → artifact digest → kết quả kiểm thử → các lần triển khai. Nếu production có lỗi, nhóm có thể xác định chính xác gói nào đang chạy và so sánh nó với gói đã được kiểm tra.

Build một lần không có nghĩa cấu hình môi trường phải giống nhau. Cấu hình runtime, secret reference, số replica, routing và giới hạn tài nguyên được cung cấp riêng cho từng môi trường, miễn là chúng không làm thay đổi nội dung artifact đã kiểm tra.

## 3. Định danh artifact bất biến

Mỗi gói phát hành cần có định danh đủ chính xác để CD không vô tình tải một nội dung khác. Tag dễ đọc như `4.2.0` hữu ích cho con người, nhưng nếu registry cho phép ghi đè tag thì tag không bảo đảm nội dung bất biến.

Với container image, có thể tham chiếu bằng digest:

```text
registry.example.com/orders-api@sha256:0123456789abcdef...
```

Với package hoặc binary, dùng checksum hoặc content hash tương ứng. Pipeline nên lấy digest/checksum do registry hoặc công cụ đóng gói trả về và lưu vào release metadata. Không tự tạo giá trị giả hoặc suy ra digest từ tên tag.

Các nguyên tắc cần áp dụng:

- Artifact phát hành không bị ghi đè sau khi publish.
- Tag release quan trọng được bảo vệ theo policy của registry.
- Deployment manifest tham chiếu digest/checksum đã xác minh.
- Mỗi lần build có build ID, source commit và thời điểm tạo.
- Retry hoặc promote dùng lại cùng định danh artifact đã được phê duyệt.
- Artifact cũ được giữ trong thời hạn cần thiết cho rollback và điều tra.

Nếu phải sửa lỗi sau khi package đã publish, hãy tạo một build và artifact mới với định danh mới. Không thay nội dung dưới cùng một digest hoặc tag release đã được các môi trường trước sử dụng.

## 4. Gắn bằng chứng kiểm thử với đúng artifact

Một pipeline không nên chỉ ghi nhận rằng “build xanh” rồi cho phép deploy. Cần biết chính xác artifact nào đã được kiểm tra, kiểm tra ở đâu, bằng phiên bản công cụ nào và kết quả có còn hợp lệ không.

Bằng chứng thường gồm:

| Bằng chứng | Câu hỏi được trả lời |
|---|---|
| Build record | Artifact được tạo từ commit và pipeline run nào? |
| Unit/integration test results | Những kiểm thử nào đã chạy và kết quả ra sao? |
| Package/deployment test | Gói thực tế có thể được cài đặt và khởi chạy không? |
| Security scan | Có lỗ hổng hoặc policy violation nào cần xử lý không? |
| SBOM | Artifact chứa những thành phần phần mềm nào? |
| Signature/provenance | Nguồn gốc và tính toàn vẹn của artifact có xác minh được không? |
| Compatibility evidence | Artifact có tương thích với schema, API và consumer được hỗ trợ không? |
| Environment verification | Gói đã hoạt động trong môi trường kiểm tra với cấu hình nào? |

Bằng chứng cần liên kết với digest hoặc định danh nội dung của artifact. Kết quả scan của digest A không tự động chứng minh digest B an toàn, kể cả khi hai artifact có cùng tag hoặc commit. Khi policy yêu cầu kiểm tra lại do lỗ hổng mới hoặc thay đổi rủi ro, pipeline cần chạy lại bước đánh giá phù hợp trên artifact đã lưu.

## 5. Release metadata và manifest bàn giao

Release metadata là bản ghi mô tả artifact và điều kiện để nó được promote. Metadata giúp các giai đoạn CD dùng chung một nguồn sự thật thay vì truyền các chuỗi phiên bản rời rạc qua biến pipeline.

Một manifest minh họa:

```yaml
release:
  id: orders-api-4.2.0
  source:
    repository: platform/orders-api
    commit: 4f8a2c1
  artifact:
    uri: registry.example.com/orders-api
    digest: sha256:0123456789abcdef...
  build:
    run_id: build-1842
    status: passed
  evidence:
    unit_tests: passed
    integration_tests: passed
    security_scan: passed
    sbom: available
    provenance: verified
  promotion:
    eligible_for_staging: true
    eligible_for_production: false
```

Các giá trị trên chỉ minh họa cấu trúc, không phải schema bắt buộc của một công cụ cụ thể. Trạng thái `eligible_for_production` chỉ nên được cập nhật khi các cổng kiểm soát bổ sung, chẳng hạn staging verification và approval, đã hoàn tất. Không nên coi một boolean do người dùng nhập là bằng chứng thay cho kết quả được hệ thống kiểm tra.

Manifest có thể được lưu cùng artifact hoặc trong hệ thống release management. Cần bảo vệ tính toàn vẹn, ghi lịch sử thay đổi và liên kết metadata với digest để tránh việc thay đổi release record mà không có audit trail.

## 6. Các giai đoạn CD và điều kiện promote

Mỗi môi trường đóng vai trò xác minh một nhóm điều kiện. Pipeline cần định nghĩa rõ điều gì phải đạt trước khi artifact được đi tiếp.

### Giai đoạn kiểm tra sau build

Trước khi deploy, xác minh artifact đã publish, digest đúng, chữ ký hợp lệ và các kiểm thử bắt buộc đã thành công. Nếu package không thể tải, sai kiến trúc hoặc thiếu file cần thiết, dừng trước khi thay đổi môi trường.

### Giai đoạn test/integration

Triển khai artifact vào môi trường kiểm thử và kiểm tra chính gói đã publish. Chạy smoke test, integration test, contract test hoặc kiểm tra migration phù hợp. Kiểm thử package sau khi đóng gói có thể phát hiện lỗi mà unit test không thấy, chẳng hạn sai entrypoint, thiếu file hoặc cấu hình runtime không hợp lệ.

### Giai đoạn staging

Promote cùng digest sang staging với cấu hình staging. Xác minh startup, readiness, kết nối dependency, luồng nghiệp vụ quan trọng, hiệu năng và hành vi rollout. Staging nên gần production ở các thuộc tính quan trọng, nhưng dùng dữ liệu và credential được cách ly.

### Giai đoạn production

Trước khi deploy, xác minh lại digest, target ID, cấu hình, capacity, approval và change window nếu cần. Thực hiện rollout theo chiến lược đã chọn, theo dõi health và traffic. Chỉ đánh dấu release hoàn tất khi post-deployment verification đạt điều kiện.

Không phải mọi dự án đều cần một môi trường riêng cho từng bước. Tuy nhiên, bằng chứng bắt buộc và tiêu chí promote phải được xác định theo rủi ro của dịch vụ.

## 7. Tách artifact khỏi cấu hình môi trường

Artifact chứa nội dung ứng dụng và dependency cần thiết để chạy. Cấu hình môi trường mô tả cách ứng dụng kết nối và hoạt động tại một đích cụ thể.

Ví dụ, cùng image `orders-api@sha256:...` có thể được triển khai với:

- Endpoint database staging hoặc production.
- Số replica, CPU/memory request và limit khác nhau.
- Feature flag và routing policy theo môi trường.
- Secret reference từ secret manager tương ứng.
- Timeout, connection pool và giới hạn concurrency phù hợp với capacity.

Không đóng gói password, token hoặc private key vào artifact. Pipeline nên lấy secret bằng danh tính có quyền tối thiểu và chỉ ở bước cần sử dụng. Giá trị nhạy cảm không được ghi vào release manifest hoặc log.

Nếu cấu hình được đóng gói riêng thành một artifact, nó cũng cần version và integrity check. Release record nên ghi rõ phiên bản cấu hình đã áp dụng cùng artifact ứng dụng để có thể tái dựng deployment.

## 8. Cổng chất lượng và điều kiện dừng

Quality gate là điều kiện pipeline phải kiểm tra trước khi cho phép chuyển sang giai đoạn tiếp theo. Gate nên được định nghĩa thành kết quả có thể kiểm tra tự động và gắn với artifact, môi trường hoặc deployment plan cụ thể.

Ví dụ các gate:

- Build và kiểm thử bắt buộc thành công.
- Artifact digest khớp release metadata.
- Chữ ký và provenance xác minh được.
- Security scan không có vi phạm vượt ngưỡng policy.
- Package cài đặt và khởi động được trong môi trường test.
- API contract và schema migration tương thích với phiên bản được hỗ trợ.
- Staging smoke test và chỉ số hiệu năng đạt ngưỡng.
- Production target, capacity, cấu hình và approval hợp lệ.
- Post-deployment health và chỉ số nghiệp vụ nằm trong guardrail.

Gate cần phân biệt blocker với warning. Ví dụ, digest không khớp là blocker; một cảnh báo hiệu năng nhỏ có thể được xử lý theo policy đã phê duyệt. Không nên cho phép người chạy bỏ qua gate quan trọng bằng cách thay biến pipeline nếu không có quyền và audit trail tương ứng.

Khi gate thất bại, pipeline cần dừng promotion, ghi rõ điều kiện không đạt, artifact và stage liên quan. Không tự động build một artifact khác rồi tiếp tục các stage còn lại dưới cùng release ID.

## 9. Approval phải gắn với artifact và deployment plan

Approval production cần xác nhận một thay đổi cụ thể. Nội dung review tối thiểu nên bao gồm:

- Artifact URI và digest.
- Source commit, build run và bằng chứng kiểm thử.
- Môi trường, account/project, region và cluster đích.
- Service và phạm vi tài nguyên sẽ thay đổi.
- Cấu hình hoặc secret reference được áp dụng.
- Chiến lược rollout, traffic weight và guardrail.
- Migration dữ liệu, rủi ro tương thích và phương án phục hồi.

Nếu digest, target hoặc scope thay đổi sau khi approval, pipeline nên tạo deployment plan mới và yêu cầu review lại theo policy. Approval cho một release không nên tự động áp dụng cho một artifact khác chỉ vì tên phiên bản giống nhau.

Có thể tự động hóa approval ở các môi trường ít rủi ro, nhưng cần giữ nguyên tính truy vết: ai hoặc policy nào cho phép giai đoạn tiếp theo, dựa trên bằng chứng nào và tại thời điểm nào.

## 10. Tích hợp triển khai với pipeline một cách idempotent

Pipeline có thể bị chạy lại do timeout, runner restart hoặc lỗi kết nối. Retry phải tiếp tục cùng release và artifact đã được chọn, không tạo một bản build mới ngoài ý muốn.

Một số nguyên tắc:

- Dùng release ID và artifact digest làm khóa nhận diện nội dung phát hành.
- Lưu trạng thái từng stage: pending, running, succeeded, failed hoặc rolled back.
- Trước khi apply, kiểm tra target và deployment state hiện tại.
- Dùng declarative apply hoặc thao tác upsert khi phù hợp.
- Migration và tác vụ một lần cần migration version, lock hoặc idempotency key.
- Nếu deploy đã thành công nhưng pipeline mất kết nối trước khi ghi kết quả, lần chạy lại phải đọc trạng thái thực tế trước khi thực hiện lại.
- Không chuyển stage khi stage trước chưa có kết quả thành công được xác minh.

Idempotence không có nghĩa mọi thao tác đều có thể lặp mà không kiểm tra. Rotate secret, tạo snapshot, gửi thông báo hoặc thực hiện migration cần cơ chế chống lặp riêng.

## 11. Xử lý thất bại giữa các giai đoạn

Một release có thể thất bại ở bất kỳ stage nào. Pipeline cần phân biệt lỗi build, lỗi kiểm thử, lỗi publish, lỗi deploy và lỗi xác minh sau deploy.

**Build hoặc test thất bại:** không publish artifact đủ điều kiện hoặc không cho phép promotion. Sửa nguồn rồi tạo build mới với release identity mới.

**Publish hoặc integrity check thất bại:** kiểm tra registry, quyền và digest. Không triển khai artifact chưa xác minh.

**Deploy test/staging thất bại:** giữ artifact và log để điều tra; nếu lỗi do cấu hình môi trường, sửa cấu hình và chạy lại stage với cùng artifact sau khi xác minh. Nếu lỗi do nội dung package, tạo artifact mới.

**Production rollout thất bại:** dừng mở rộng, giữ lại deployment record, đánh giá health và dữ liệu. Quyết định rollback hoặc roll-forward theo tính tương thích và trạng thái dữ liệu.

**Pipeline bị gián đoạn:** khôi phục trạng thái stage từ release record và quan sát môi trường thực tế. Không giả định thao tác cuối cùng chưa xảy ra chỉ vì pipeline chưa ghi được kết quả.

Mỗi lần retry cần ghi lại nguyên nhân, stage, attempt và kết quả. Điều này giúp tránh một pipeline lặp vô hạn hoặc che khuất một lỗi có tính hệ thống.

## 12. Gắn kết quả triển khai với release record

Sau mỗi stage, pipeline nên lưu một deployment record gồm:

- Release ID và artifact digest.
- Environment và target ID.
- Stage, thời điểm bắt đầu/kết thúc và trạng thái.
- Deployment plan revision và cấu hình đã áp dụng.
- Người hoặc policy phê duyệt.
- Kết quả readiness, smoke test, health và guardrail.
- Lỗi, retry, rollback hoặc hành động khắc phục.

Release record giúp trả lời các câu hỏi: digest nào đang chạy ở production? Nó đã qua những kiểm thử nào? Ai phê duyệt? Staging đã dùng cùng artifact hay chưa? Nếu cần rollback, artifact trước đó và cấu hình tương ứng là gì?

Các bản ghi cần có khả năng truy vấn theo release, service, environment và thời gian. Tránh ghi secrets hoặc dữ liệu cá nhân không cần thiết vào lịch sử pipeline.

## 13. Ví dụ: promote Orders API từ test đến production

Giả sử CI build `orders-api` từ commit `4f8a2c1`, chạy unit test, integration test, security scan và publish image với digest xác định. Pipeline lưu SBOM, provenance và kết quả kiểm thử gắn với digest này.

CD nhận release record, xác minh chữ ký và digest, sau đó deploy image vào test. Smoke test và API contract test chạy trên package đã publish. Khi các gate đạt, pipeline promote cùng digest sang staging; staging sử dụng database và secrets riêng, chạy luồng tạo đơn, cập nhật trạng thái và kiểm tra hiệu năng.

Sau khi staging verification thành công, deployment plan production được tạo với target ID, scope, cấu hình, chiến lược rolling và ngưỡng readiness. Người có thẩm quyền review digest cùng bằng chứng kiểm thử và phê duyệt đúng plan đó. CD triển khai cùng image digest vào production, theo dõi rollout và chạy post-deployment checks.

Nếu production rollout gặp lỗi do cấu hình production sai, nhóm có thể sửa cấu hình rồi chạy lại stage với cùng digest sau khi preflight đạt. Nếu lỗi nằm trong code hoặc dependency đã đóng gói, cần tạo artifact mới, chạy lại các kiểm thử và bắt đầu một release mới. Pipeline không thay nội dung artifact dưới release identity cũ.

## 14. Các lỗi thường gặp khi tích hợp CI/CD

**Build lại ở mỗi môi trường:** artifact production không còn là gói đã được test. Dùng cùng digest qua các stage.

**Chỉ truyền tag có thể ghi đè:** pipeline có thể tải nội dung khác với bản đã phê duyệt. Xác minh digest/checksum.

**Bằng chứng test không gắn với artifact:** kết quả kiểm thử của một build bị dùng nhầm cho build khác. Liên kết evidence với artifact identity.

**Deploy khi stage trước chưa hoàn tất:** pipeline chạy song song hoặc bỏ qua gate khiến gói chưa đủ điều kiện đi tiếp. Quản lý dependency giữa các stage.

**Trộn secret vào package:** cùng artifact không còn an toàn để promote và secret có thể bị lộ. Tách cấu hình nhạy cảm khỏi artifact.

**Approval chung chung:** reviewer không biết digest hoặc scope nào được duyệt. Gắn approval với deployment plan cụ thể.

**Retry tạo release mới ngoài ý muốn:** pipeline build lại hoặc chạy migration lặp. Lưu release state và thiết kế thao tác idempotent.

**Không lưu deployment record:** khó xác định nội dung đang chạy hoặc truy nguyên sự cố. Ghi release ID, digest, target và kết quả mỗi stage.

## 15. Checklist thiết kế pipeline promotion

Trước khi đưa quy trình CI/CD vào sử dụng, hãy xác nhận:

- CI xác định commit nguồn và build artifact theo quy trình có thể tái lập.
- Artifact được publish một lần với digest/checksum bất biến.
- Kết quả test, scan, SBOM, chữ ký và provenance gắn với đúng artifact.
- CD lấy artifact từ release metadata và xác minh identity trước khi deploy.
- Các stage triển khai promote cùng artifact digest, không build lại theo môi trường.
- Cấu hình và secrets được cung cấp riêng theo environment.
- Mỗi stage có quality gate, timeout, điều kiện dừng và kết quả máy đọc được.
- Staging verification kiểm tra package đã publish trong môi trường gần production.
- Approval production gắn với digest, target, scope và plan revision.
- Retry tiếp tục cùng release và kiểm tra trạng thái thực tế trước khi apply lại.
- Rollback/roll-forward có artifact, cấu hình và dữ liệu tương thích.
- Release record lưu bằng chứng, người phê duyệt, target và kết quả triển khai.

Gắn các giai đoạn triển khai với gói đã qua kiểm tra giúp CI/CD tạo thành một chuỗi bàn giao có bằng chứng. Khi artifact được build một lần, định danh bất biến, kiểm tra theo từng gate và promote nguyên vẹn qua các môi trường, nhóm có thể biết chính xác nội dung nào đang chạy, dựa trên kết quả nào để cho phép phát hành và cách truy nguyên khi có sự cố.
