# Phân biệt tích hợp liên tục, chuyển giao liên tục và triển khai liên tục

CI/CD thường được dùng như một cụm từ chung cho tự động hóa xây dựng và phát hành phần mềm. Tuy nhiên, **Continuous Integration**, **Continuous Delivery** và **Continuous Deployment** mô tả ba mức thực hành khác nhau. Nếu đánh đồng chúng, nhóm có thể thiết kế pipeline thiếu bước kiểm chứng, hiểu nhầm rằng mọi lần build đều phải tự động lên production, hoặc cho rằng có nút bấm triển khai là đã đạt Continuous Delivery.

Ba thực hành có quan hệ kế thừa. Tích hợp liên tục giúp thay đổi mã nguồn được kiểm tra sớm và thường xuyên. Chuyển giao liên tục đưa mọi thay đổi đã đạt chất lượng về trạng thái có thể phát hành. Triển khai liên tục tiến thêm một bước: mọi thay đổi vượt qua các điều kiện tự động sẽ được đưa vào production mà không cần người phê duyệt từng lần phát hành.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, CI/CD kết nối quá trình tạo artifact với cấu hình, môi trường đích, kiểm tra trước triển khai, rollout và xác minh sau phát hành. Mục tiêu là tạo luồng thay đổi có phản hồi nhanh, có thể truy vết và có cơ chế kiểm soát rủi ro phù hợp.

## 1. Tích hợp liên tục (Continuous Integration)

Continuous Integration (CI) là thực hành tích hợp các thay đổi mã nguồn vào nhánh dùng chung thường xuyên, đồng thời tự động build và kiểm thử để phát hiện lỗi tích hợp sớm.

Thay vì giữ một nhánh phát triển riêng trong thời gian dài rồi hợp nhất một khối thay đổi lớn, các thành viên tích hợp những phần nhỏ hơn, thường xuyên hơn. Mỗi thay đổi được kiểm tra bằng pipeline để phát hiện lỗi biên dịch, test thất bại, vi phạm quy tắc chất lượng hoặc vấn đề bảo mật trước khi trở thành một phần của bản phát hành.

Một quy trình CI thường có:

- Quản lý mã nguồn trong Git hoặc hệ thống tương đương.
- Pull request/merge request hoặc cơ chế review trước khi hợp nhất.
- Build tự động khi có commit hoặc pull request.
- Unit test và các kiểm tra nhanh.
- Static analysis, lint và kiểm tra định dạng.
- Kiểm tra dependency, license và lỗ hổng theo chính sách.
- Tạo artifact có thể truy vết đến commit nguồn.
- Báo kết quả về nơi quản lý mã nguồn để quyết định có cho phép merge hay không.

### Mục tiêu của CI

CI tập trung giảm thời gian từ lúc tạo thay đổi đến lúc biết thay đổi đó có tích hợp được hay không. Một pipeline CI tốt giúp:

1. Phát hiện xung đột và lỗi tích hợp khi phạm vi thay đổi còn nhỏ.
2. Giữ nhánh chính ở trạng thái build được.
3. Làm rõ commit nào gây ra lỗi.
4. Giảm chi phí sửa lỗi do phát hiện sớm.
5. Tạo artifact và bằng chứng kiểm thử có thể dùng ở các giai đoạn tiếp theo.

CI không tự động đồng nghĩa với triển khai production. Một nhóm có thể thực hiện CI tốt nhưng vẫn đóng gói và triển khai thủ công; khi đó họ mới tự động hóa được phần tích hợp.

### Thực hành hỗ trợ CI

- Tích hợp thay đổi nhỏ và thường xuyên.
- Giữ nhánh chính luôn build được.
- Dùng nhánh ngắn hạn hoặc trunk-based development.
- Tự động hóa test và làm kết quả đủ nhanh để developer nhận phản hồi.
- Không merge khi các kiểm tra bắt buộc thất bại.
- Xử lý flaky test thay vì bỏ qua liên tục.
- Không để pipeline phụ thuộc vào máy cá nhân hoặc bước thủ công không được ghi nhận.

## 2. Chuyển giao liên tục (Continuous Delivery)

Continuous Delivery là thực hành duy trì phần mềm ở trạng thái **có thể phát hành bất cứ lúc nào**. Mỗi thay đổi sau khi qua pipeline tự động được build, kiểm tra, đóng gói và đưa qua các môi trường cần thiết để nhóm có thể phát hành với một quyết định có chủ đích.

Điểm cốt lõi là quy trình đưa phần mềm đến trạng thái releasable đã được tự động hóa và lặp lại được. Việc triển khai production có thể cần một bước phê duyệt hoặc quyết định kinh doanh của con người.

Một pipeline Continuous Delivery thường:

- Build artifact một lần từ source revision đã xác định.
- Chạy test, scan và policy check.
- Lưu artifact bất biến cùng digest, provenance và kết quả kiểm tra.
- Deploy artifact đó vào môi trường thử nghiệm/staging.
- Chạy kiểm tra tích hợp, smoke test và xác minh cấu hình.
- Chuẩn bị release manifest và bằng chứng.
- Chờ phê duyệt hoặc điều kiện phát hành production nếu chính sách yêu cầu.
- Có thể triển khai production bằng một hành động được kiểm soát, có audit và khả năng khôi phục.

### “Có thể phát hành” quan trọng hơn “đã phát hành”

Trong Continuous Delivery, mọi thay đổi đạt chuẩn đều có thể được phát hành mà không cần thêm công việc kỹ thuật thủ công để đóng gói lại. Nhóm vẫn có thể chọn thời điểm phát hành dựa trên lịch kinh doanh, hỗ trợ khách hàng, mức độ rủi ro hoặc phối hợp với các hệ thống khác.

Ví dụ, một phiên bản orders API đã qua test và staging. Artifact có digest cố định, config production đã được kiểm tra, release manifest đã sẵn sàng. Nhóm có thể chờ cửa sổ thay đổi đã phê duyệt rồi triển khai production. Phần chờ quyết định này không làm mất tính Continuous Delivery nếu phần còn lại của quy trình đã tự động và phần mềm luôn ở trạng thái có thể phát hành.

## 3. Triển khai liên tục (Continuous Deployment)

Continuous Deployment là thực hành tự động đưa mọi thay đổi vượt qua toàn bộ pipeline và các policy gate vào production mà không cần người phê duyệt từng lần triển khai.

Đây là mức tự động hóa cao hơn Continuous Delivery. Khi một commit được tích hợp, pipeline build, kiểm thử, đánh giá rủi ro và triển khai theo các bước đã định. Nếu tất cả điều kiện đạt, thay đổi được đưa vào production tự động. Nếu một điều kiện thất bại, pipeline dừng hoặc thực hiện xử lý đã thiết kế.

Continuous Deployment không có nghĩa là bỏ kiểm soát. Nó chuyển kiểm soát từ thao tác phê duyệt thủ công cho từng release sang các kiểm tra tự động, policy, quan sát và cơ chế phục hồi được thiết kế trước.

Một tổ chức chỉ nên áp dụng Continuous Deployment khi có đủ năng lực:

- Test tự động đáng tin cậy và phản hồi đủ nhanh.
- Artifact bất biến, có nguồn gốc và được kiểm tra.
- Môi trường cùng cấu hình được quản lý nhất quán.
- Health check, metric, log và trace đủ để phát hiện lỗi.
- Rollout có giới hạn, ví dụ canary hoặc progressive delivery.
- Có cơ chế dừng, rollback hoặc roll-forward đã kiểm thử.
- Database migration và thay đổi hợp đồng tương thích với phiên bản đang chạy.
- Quyền triển khai, secret và pipeline identity được bảo vệ.
- Có cảnh báo và người chịu trách nhiệm phản ứng khi hệ thống bất thường.

### Không phải mọi thay đổi đều phải bật tính năng ngay

Continuous Deployment nói về việc tự động triển khai code đã đạt điều kiện. Việc tính năng có hiển thị hoặc được sử dụng bởi toàn bộ người dùng hay không có thể được điều khiển riêng bằng feature flag, targeting hoặc progressive delivery.

Ví dụ, code checkout-v2 có thể được triển khai tự động lên production nhưng feature flag vẫn OFF. Nhóm có thể bật cho nội bộ, sau đó mở rộng dần theo guardrail. Như vậy, deployment tự động không buộc release tính năng đến tất cả người dùng cùng thời điểm.

## 4. So sánh ba thực hành

| Khía cạnh | Continuous Integration | Continuous Delivery | Continuous Deployment |
| --- | --- | --- | --- |
| Trọng tâm | Tích hợp thay đổi thường xuyên | Luôn giữ phần mềm có thể phát hành | Tự động triển khai thay đổi đạt chuẩn vào production |
| Build và test tự động | Có | Có | Có |
| Artifact có thể truy vết | Nên có | Bắt buộc trong quy trình đáng tin cậy | Bắt buộc trong quy trình đáng tin cậy |
| Deploy môi trường thử nghiệm | Có thể có | Thường được tự động hóa | Được tự động hóa |
| Production release | Có thể chưa tự động | Có thể cần phê duyệt hoặc quyết định thủ công | Tự động khi mọi gate đạt |
| Con người quyết định từng lần production | Có thể | Có thể | Không cần cho từng thay đổi thường lệ |
| Yêu cầu về kiểm thử và quan sát | Phát hiện lỗi tích hợp sớm | Chứng minh artifact sẵn sàng phát hành | Phát hiện và xử lý lỗi production tự động/nhanh |
| Mức độ tự động hóa | Tập trung vào source integration | Từ commit đến trạng thái releasable | Từ commit qua production deployment |

Có thể nhớ:

- CI trả lời: **Thay đổi này có tích hợp và build/test được không?**
- Continuous Delivery trả lời: **Thay đổi này đã sẵn sàng để phát hành chưa?**
- Continuous Deployment trả lời: **Thay đổi này đã đạt điều kiện để tự động lên production chưa?**

## 5. Một pipeline có thể hỗ trợ cả ba mức thực hành

Ba thực hành không nhất thiết cần ba hệ thống pipeline riêng. Chúng có thể dùng chung một luồng kỹ thuật, nhưng khác nhau ở điểm kết thúc và cách xử lý quyết định production.

~~~mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Build và unit test"]
    B --> C["Static analysis và security checks"]
    C --> D["Tạo artifact bất biến"]
    D --> E["Integration / contract tests"]
    E --> F["Deploy test / staging"]
    F --> G["Smoke test và kiểm tra môi trường"]
    G --> H["Release candidate sẵn sàng"]
    H --> I{"Chính sách phát hành"}
    I -- "Continuous Delivery" --> J["Chờ approval / release decision"]
    J --> K["Deploy production"]
    I -- "Continuous Deployment" --> K
    K --> L["Post-deployment verification"]
    L --> M{"Guardrail đạt?"}
    M -- "Có" --> N["Hoàn tất release"]
    M -- "Không" --> O["Dừng rollout / rollback / roll-forward"]
~~~

Ở mức CI, pipeline có thể dừng sau khi build và các test tích hợp cần thiết đạt. Ở mức Continuous Delivery, pipeline tiếp tục đưa artifact qua staging và giữ trạng thái sẵn sàng chờ quyết định release. Ở mức Continuous Deployment, production deployment được kích hoạt tự động khi mọi điều kiện bắt buộc đạt.

Không nên hiểu sơ đồ là mọi hệ thống phải có đúng từng stage như nhau. Các bước phụ thuộc loại ứng dụng, rủi ro và kiến trúc. Điều quan trọng là xác định rõ điều kiện đầu vào, đầu ra và trách nhiệm của từng gate.

## 6. Build once, promote the same artifact

Một nguyên tắc quan trọng của Continuous Delivery và Continuous Deployment là build artifact một lần từ source revision đã xác định, sau đó promote cùng artifact qua các môi trường.

Ví dụ:

~~~text
Source commit: a91c72e...
Artifact: registry.example.com/orders-api
Digest: sha256:4d3f...full-digest

Development  -> digest sha256:4d3f...
Staging      -> digest sha256:4d3f...
Production   -> digest sha256:4d3f...
~~~

Nếu build lại riêng cho production, dependency, toolchain, thời điểm build hoặc build argument có thể thay đổi. Khi đó artifact production không còn chính xác là artifact đã được kiểm thử ở staging.

Artifact cần có:

- Digest hoặc checksum bất biến.
- Source commit và build run ID.
- Builder/toolchain và dependency metadata.
- Test report và security scan result.
- SBOM hoặc thông tin thành phần khi chính sách yêu cầu.
- Chữ ký hoặc provenance nếu hệ thống hỗ trợ.

Cấu hình thường thay đổi theo môi trường, nhưng cần được version hóa và gắn với release record. Secret được cung cấp qua hệ thống quản lý bí mật; không nhúng secret vào image hoặc artifact.

## 7. Quality gate trong CI/CD

Quality gate là điều kiện mà thay đổi phải đạt trước khi được đi tiếp. Gate nên được xác định theo rủi ro và mục đích của bước, không chỉ là một danh sách kiểm tra hình thức.

### Gate ở giai đoạn source

- Code review hoặc policy merge.
- Unit test.
- Lint và static analysis.
- Kiểm tra dependency và license.
- Phát hiện secret bị commit nhầm.
- Kiểm tra quy tắc kiến trúc hoặc coding standard.

### Gate ở giai đoạn artifact

- Build thành công và artifact được lưu bền vững.
- Digest được ghi nhận.
- Scan image/package và đánh giá lỗ hổng theo policy.
- Kiểm tra chữ ký, provenance hoặc nguồn build.
- Artifact được liên kết với source commit và pipeline run.

### Gate ở giai đoạn môi trường

- Schema cấu hình hợp lệ và đúng target.
- Secret reference tồn tại và workload có quyền truy cập.
- Runtime, kiến trúc, dependency và resource limit tương thích.
- Integration test và contract test đạt.
- Database migration có thứ tự và khả năng tương thích phù hợp.

### Gate sau triển khai

- Workload đạt readiness và rollout hoàn tất.
- Health endpoint phản hồi đúng.
- Smoke test qua đường truy cập thực đạt.
- Error rate, latency và các chỉ số nghiệp vụ nằm trong ngưỡng.
- Release ID thực tế khớp artifact và config đã phê duyệt.

Gate nên trả kết quả có cấu trúc, có thể truy vết và giải thích được. Nếu một gate không thể chạy do hệ thống kiểm tra không sẵn sàng, cần quy định rõ đó là Blocked hay được phép tiếp tục theo chính sách; không tự động coi “không kiểm tra được” là “đạt”.

## 8. Continuous Delivery và phê duyệt production

Phê duyệt thủ công có thể là một phần hợp lý của Continuous Delivery. Nó thường cần thiết khi:

- Release có tác động nghiệp vụ hoặc pháp lý lớn.
- Cần phối hợp thời gian với khách hàng hoặc đối tác.
- Thay đổi ảnh hưởng dữ liệu hoặc schema khó đảo ngược.
- Có cửa sổ bảo trì hoặc hạn chế vận hành.
- Chính sách tổ chức yêu cầu separation of duties.

Điều quan trọng là tự động hóa phần kỹ thuật trước và sau điểm phê duyệt. Người phê duyệt nên xem release manifest, artifact digest, test result, scan result, config revision, target và rollback plan thay vì tự chạy lại các lệnh build/deploy.

Approval record cần lưu:

- Release ID và artifact digest.
- Môi trường, phạm vi và thời điểm dự kiến.
- Người hoặc nhóm phê duyệt.
- Lý do và change/ticket ID.
- Thời điểm quyết định và trạng thái.
- Điều kiện hoặc giới hạn được phê duyệt.

Nếu artifact, config hoặc target thay đổi sau phê duyệt, cần đánh giá lại. Approval cho một digest không nên được dùng cho một artifact khác.

## 9. Continuous Deployment và mức độ tin cậy cần có

Khi production deployment diễn ra tự động, hệ thống phải phát hiện lỗi đủ nhanh và giới hạn ảnh hưởng trước khi lỗi lan rộng.

Các cơ chế quan trọng:

- **Progressive rollout:** triển khai theo nhóm hoặc tăng dần tỷ lệ lưu lượng.
- **Health probes:** startup, liveness và readiness phản ánh đúng trạng thái.
- **Automated verification:** smoke test và synthetic transaction an toàn.
- **Observability:** metric, log, trace và release metadata liên kết được với phiên bản.
- **Automated stop:** dừng rollout khi vượt ngưỡng lỗi hoặc latency.
- **Recovery:** rollback hoặc roll-forward theo runbook đã kiểm thử.
- **Backward compatibility:** phiên bản cũ và mới có thể cùng tồn tại trong giai đoạn chuyển đổi.

Tự động triển khai không có nghĩa tự động bỏ qua kiểm soát rủi ro. Những thay đổi có tác động phá hủy hoặc chưa có cách xác minh đủ tin cậy có thể cần quy trình phê duyệt riêng, dù các thay đổi thường lệ được triển khai liên tục.

## 10. Tách deployment khỏi release bằng feature flag

Feature flag cho phép code mới được triển khai nhưng chưa bật cho người dùng. Cơ chế này đặc biệt hữu ích khi muốn tự động deploy mà vẫn phát hành tính năng theo từng giai đoạn.

Ví dụ:

1. CI build và test code checkout-v2.
2. Pipeline tạo artifact và deploy lên production.
3. Feature flag checkout-v2 mặc định OFF.
4. Nhóm bật cho nhân viên nội bộ.
5. Theo dõi lỗi, latency và kết quả thanh toán.
6. Mở rộng dần cho một nhóm người dùng.
7. Nếu guardrail thất bại, tắt flag để dừng hành vi mới.
8. Khi tính năng ổn định, xóa flag và code cũ theo kế hoạch.

Flag không thay thế authorization. Backend vẫn phải kiểm tra quyền trên từng yêu cầu. Tắt flag cũng không tự hoàn tác dữ liệu hoặc side effect đã xảy ra; cần xử lý riêng nếu code mới đã ghi dữ liệu hoặc phát message.

## 11. Quản lý database migration và tương thích phiên bản

Continuous Deployment làm tăng khả năng nhiều phiên bản ứng dụng cùng tồn tại trong rollout. Vì vậy, database schema và message contract cần tương thích với cả phiên bản cũ lẫn mới trong giai đoạn chuyển tiếp.

Một chiến lược phổ biến là expand–migrate–contract:

1. **Expand:** thêm trường hoặc cấu trúc mới theo cách code cũ vẫn hoạt động.
2. **Migrate:** chuyển dữ liệu và consumer sang cấu trúc mới.
3. **Verify:** xác nhận không còn read/write vào cấu trúc cũ.
4. **Contract:** xóa cấu trúc cũ sau khi có bằng chứng và phê duyệt.

Không nên gộp thay đổi schema phá hủy vào cùng một bước deploy ứng dụng nếu phiên bản cũ còn cần schema đó. Pipeline cần tách migration, kiểm tra tương thích và removal theo các bước có thể truy vết.

## 12. Bảo mật pipeline và quyền triển khai

Pipeline có thể truy cập source code, registry, cloud account, cluster và secret. Nếu pipeline identity có quyền quá rộng hoặc credential bị lộ, kẻ tấn công có thể dùng nó để thay đổi production.

Các nguyên tắc cần áp dụng:

- Dùng danh tính riêng cho từng môi trường và nhiệm vụ.
- Ưu tiên credential ngắn hạn hoặc workload identity/federation.
- Giới hạn quyền theo service, namespace, account và action.
- Không lưu secret trong repository, image, log hoặc artifact.
- Tách quyền build khỏi quyền deploy production khi phù hợp.
- Bảo vệ pipeline definition và runner khỏi thay đổi trái phép.
- Kiểm tra nguồn artifact, digest, chữ ký và provenance.
- Ghi audit cho các lần deploy và thay đổi policy.
- Không cho phép pull request không tin cậy truy cập secret production.

Một pipeline an toàn cần xác minh không chỉ code mà cả nguồn chạy pipeline, dependency, artifact và danh tính thực hiện hành động.

## 13. Ví dụ cấu trúc pipeline

Đoạn YAML sau là pseudo-configuration để minh họa các giai đoạn và điều kiện. Cú pháp thực tế phụ thuộc nền tảng CI/CD:

~~~yaml
pipeline:
  trigger:
    on:
      - pull_request
      - merge_to_main

  stages:
    - id: ci
      steps:
        - build
        - unit_tests
        - static_analysis
        - dependency_scan

    - id: package
      dependsOn: ci
      steps:
        - create_immutable_artifact
        - calculate_digest
        - generate_provenance
        - publish_artifact

    - id: verify
      dependsOn: package
      steps:
        - integration_tests
        - contract_tests
        - security_policy

    - id: staging
      dependsOn: verify
      steps:
        - deploy_same_digest
        - verify_configuration
        - smoke_tests

    - id: production
      dependsOn: staging
      gate:
        mode: approval_or_automatic_policy
      steps:
        - deploy_same_digest
        - progressive_rollout
        - post_deployment_verification
~~~

Ở Continuous Delivery, production gate có thể chờ approval. Ở Continuous Deployment, gate quyết định tự động dựa trên policy và kết quả kiểm tra. Cả hai vẫn dùng cùng artifact digest đã được kiểm chứng.

## 14. Ví dụ: cùng một thay đổi qua ba mức thực hành

Một developer thay đổi logic tính phí vận chuyển trong orders API.

### Chỉ có CI

Developer tạo pull request. Pipeline build và chạy unit test. Sau khi review và merge, nhánh chính vẫn build được. Tuy nhiên, việc đóng gói và triển khai staging/production có thể còn thực hiện thủ công.

### Có Continuous Delivery

Sau khi merge, pipeline tự động build artifact bất biến, chạy test và scan, deploy lên staging, chạy smoke test và tạo release manifest. Artifact sẵn sàng để phát hành production. Release operator chờ approval theo change window rồi chọn triển khai cùng digest đã kiểm thử.

### Có Continuous Deployment

Pipeline tự động thực hiện các bước tương tự, sau đó triển khai production khi mọi gate đạt. Canary nhận một phần nhỏ lưu lượng. Hệ thống theo dõi tỷ lệ lỗi, latency và kết quả tính phí. Nếu vượt ngưỡng, pipeline dừng rollout và kích hoạt quy trình khôi phục đã định; nếu đạt, nó mở rộng lưu lượng.

Khác biệt nằm ở mức tự động hóa quyết định production. Chất lượng artifact, khả năng truy vết và xác minh sau triển khai đều cần thiết ở cả hai cách thực hành CD.

## 15. Đo lường hiệu quả CI/CD

Không nên đánh giá CI/CD chỉ bằng số lượng job tự động hoặc số stage trong pipeline. Cần đo tốc độ phản hồi, chất lượng thay đổi và khả năng khôi phục.

Một số chỉ số thường dùng:

- **Deployment frequency:** tần suất triển khai production.
- **Lead time for changes:** thời gian từ lúc thay đổi được commit hoặc chấp nhận đến khi chạy trong production, theo cách định nghĩa nhất quán của tổ chức.
- **Change failure rate:** tỷ lệ triển khai dẫn đến sự cố hoặc cần khắc phục/rollback.
- **Time to restore service:** thời gian khôi phục dịch vụ sau sự cố do thay đổi.
- **Build duration:** thời gian build và kiểm tra.
- **Feedback time:** thời gian developer nhận kết quả pipeline.
- **Flaky test rate:** tỷ lệ test không ổn định, làm giảm độ tin cậy của gate.
- **Pipeline success rate:** tỷ lệ run hoàn tất theo kỳ, cần phân biệt lỗi code với lỗi hạ tầng pipeline.

Tăng deployment frequency không phải mục tiêu độc lập. Nếu tần suất tăng nhưng change failure rate và thời gian khôi phục cũng tăng, hệ thống chưa cải thiện toàn diện. Nên xem các chỉ số cùng nhau và phân tích theo dịch vụ, loại thay đổi và môi trường.

## 16. Những sai lầm thường gặp

**Gọi mọi pipeline là CI/CD:** pipeline chỉ build và chạy unit test mới bao phủ một phần CI; chưa chứng minh phần mềm luôn có thể phát hành.

**Đồng nhất Continuous Delivery với Continuous Deployment:** Continuous Delivery có thể chờ quyết định production; Continuous Deployment tự động deploy khi các điều kiện đạt.

**Build lại ở mỗi môi trường:** artifact production có thể khác artifact đã kiểm thử. Nên build một lần và promote cùng digest.

**Coi approval là toàn bộ quy trình phát hành:** approval chỉ là một gate. Build, test, cấu hình, deploy và xác minh vẫn cần được tự động hóa.

**Tự động deploy khi test chưa đáng tin:** flaky test hoặc test thiếu coverage có thể khiến lỗi lọt vào production. Cần cải thiện chất lượng gate trước khi tăng mức tự động.

**Không xác minh sau triển khai:** command deploy thành công không chứng minh người dùng truy cập được đúng phiên bản. Cần health check, smoke test và telemetry.

**Dùng feature flag thay authorization:** ẩn giao diện không bảo vệ API. Backend vẫn cần kiểm tra quyền.

**Không tính đến database compatibility:** phiên bản cũ và mới có thể chạy cùng lúc trong rollout. Migration cần tương thích theo từng giai đoạn.

**Pipeline có quyền production quá rộng:** credential bị lộ có thể gây ảnh hưởng lớn. Dùng least privilege, danh tính riêng và audit.

**Đo thành công chỉ bằng số lần deploy:** cần theo dõi cả lead time, change failure rate và thời gian khôi phục.

## 17. Checklist lựa chọn và triển khai CI/CD

- [ ] Phân biệt rõ mục tiêu CI, Continuous Delivery và Continuous Deployment.
- [ ] Thay đổi mã nguồn được tích hợp thường xuyên và có build/test tự động.
- [ ] Nhánh chính được bảo vệ bằng review và quality gate phù hợp.
- [ ] Artifact có digest, source revision và build provenance.
- [ ] Cùng một artifact được promote qua các môi trường.
- [ ] Cấu hình được version hóa; secret được quản lý riêng.
- [ ] Pipeline kiểm tra compatibility, security và policy trước production.
- [ ] Continuous Delivery có release decision/approval rõ ràng khi cần.
- [ ] Continuous Deployment chỉ tự động lên production khi các gate tự động đủ tin cậy.
- [ ] Rollout có health check, canary/progressive delivery và guardrail.
- [ ] Database migration tương thích với phiên bản cũ/mới đang chạy.
- [ ] Có post-deployment verification và release record.
- [ ] Có rollback hoặc roll-forward plan đã được kiểm thử.
- [ ] Pipeline identity và runner được bảo vệ theo least privilege.
- [ ] Metric phản ánh cả tốc độ, chất lượng và khả năng phục hồi.

## Kết luận

Continuous Integration tập trung tích hợp thay đổi thường xuyên và kiểm tra sớm. Continuous Delivery tự động đưa thay đổi đến trạng thái có thể phát hành, trong khi quyết định production vẫn có thể cần phê duyệt. Continuous Deployment tự động triển khai mọi thay đổi đạt các điều kiện đã định vào production. Cả ba đều cần artifact bất biến, kiểm thử đáng tin cậy, cấu hình có kiểm soát và khả năng truy vết. Khi kết hợp quality gate, progressive rollout, quan sát sau triển khai và cơ chế khôi phục, CI/CD giúp thay đổi phần mềm diễn ra nhanh hơn mà vẫn kiểm soát được rủi ro.
