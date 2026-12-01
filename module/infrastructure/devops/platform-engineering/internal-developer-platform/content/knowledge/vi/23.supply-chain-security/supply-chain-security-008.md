# Xử lý artifact hoặc template bị xác định không còn đáng tin cậy

Artifact và template là đầu vào quan trọng của quy trình phát triển và phân phối phần mềm. Artifact có thể là container image, package, binary, Helm chart hoặc bundle triển khai. Template có thể tạo repository, pipeline, cấu hình hạ tầng, policy và mã nguồn khởi đầu cho một dịch vụ. Nếu một artifact bị phát hiện có mã độc, lỗ hổng nghiêm trọng, nguồn gốc không xác minh được hoặc bị ký bằng khóa đã xâm phạm, các workload sử dụng nó có thể bị ảnh hưởng. Nếu template bị sửa trái phép, nhiều dịch vụ được tạo từ template đó có thể kế thừa cấu hình nguy hiểm.

Internal Developer Platform (IDP) cần có quy trình phản ứng để nhanh chóng ngăn artifact hoặc template không còn đáng tin cậy được sử dụng tiếp, xác định phạm vi ảnh hưởng và thay thế bằng đầu vào đã được xác minh. Việc xử lý phải bao gồm registry, catalog, pipeline, cache, môi trường đang chạy và các nhóm đã sử dụng nội dung đó.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, quy trình này là một phần của quản trị chuỗi cung ứng phần mềm. Nền tảng cần phân biệt phát hiện rủi ro với kết luận xâm phạm, lưu bằng chứng, thu hồi trust phù hợp, tìm consumer theo digest hoặc template version và xác minh quá trình khôi phục. Bài học này tập trung vào cách xử lý artifact hoặc template bị xác định không còn đáng tin cậy mà vẫn giữ được khả năng truy vết và kiểm soát thay đổi.

## 1. Khi nào một artifact hoặc template không còn đáng tin cậy?

Một đầu vào không còn đáng tin cậy khi tổ chức không thể tiếp tục dựa vào nguồn gốc, tính toàn vẹn hoặc mức độ an toàn của nó theo policy đã công bố. Nguyên nhân có thể là lỗi bảo mật, dấu hiệu bị can thiệp, lỗi quy trình phát hành hoặc trust root đã bị xâm phạm.

Các tình huống thường gặp:

- **Lỗ hổng nghiêm trọng:** artifact chứa dependency có lỗ hổng đang bị khai thác hoặc vượt ngưỡng policy.
- **Mã độc hoặc hành vi bất thường:** scanner, sandbox hoặc điều tra phát hiện payload đáng ngờ.
- **Digest không khớp:** nội dung tải về không trùng digest đã được ghi nhận trong release record.
- **Chữ ký không hợp lệ:** chữ ký sai, không xác minh được chain hoặc signer không còn được tin cậy.
- **Provenance thiếu hoặc sai:** không xác minh được builder, source commit hoặc workflow tạo artifact.
- **Signing key bị xâm phạm:** khóa ký hoặc identity ký có thể đã bị kẻ tấn công sử dụng.
- **Build pipeline bị xâm nhập:** pipeline hoặc runner đã bị sửa để tạo artifact không theo quy trình.
- **Template bị sửa trái phép:** template, action, script hoặc module hạ tầng bị thay đổi ngoài review.
- **Credential bị nhúng:** artifact hoặc template chứa token, private key, mật khẩu hoặc secret đã lộ.
- **Nguồn cung bị thu hồi:** upstream publisher, package hoặc base image bị đánh dấu độc hại hoặc không còn được hỗ trợ.
- **Trust policy thay đổi:** một builder, issuer, certificate authority hoặc nguồn artifact không còn đáp ứng yêu cầu tổ chức.

Không phải mọi cảnh báo đều chứng minh đã có xâm nhập. Tuy nhiên, khi policy không còn cho phép sử dụng đầu vào đó, cần ngăn việc tiêu thụ mới trong lúc xác minh. Trạng thái xử lý nên thể hiện rõ mức độ chắc chắn và lý do.

## 2. Phân biệt artifact, template và các thành phần liên quan

Artifact và template có cách lan truyền và cách khắc phục khác nhau.

| Đối tượng | Ví dụ | Tác động chính | Cách xử lý trọng tâm |
|---|---|---|---|
| Artifact | Container image, package, binary, chart | Workload hoặc build consumer tải và chạy nội dung | Quarantine theo digest/version, tìm deployment và thay thế |
| Template | Repository scaffold, service template, IaC module | Repository hoặc dịch vụ mới có thể kế thừa mã/cấu hình nguy hiểm | Ngừng tạo mới từ version bị ảnh hưởng, tìm consumer đã sinh ra |
| Build pipeline | CI workflow, reusable action, build image | Artifact mới có thể bị tạo sai hoặc bị can thiệp | Cô lập pipeline/runner, thu hồi credential, kiểm tra build output |
| Signing identity | Signing key, certificate, workload identity | Artifact giả có thể được ký như thể đáng tin | Thu hồi trust, rotate key, xác định khoảng thời gian bị ảnh hưởng |
| Registry/cache | Repository, mirror, package cache | Bản sao không đáng tin tiếp tục được phân phối | Chặn pull, đánh dấu quarantine và đồng bộ trạng thái thu hồi |
| Provenance/SBOM | Build attestation, component inventory | Bằng chứng có thể sai hoặc không đầy đủ | Giữ bằng chứng cũ, tạo lại từ nguồn đã xác minh |

Một sự cố có thể ảnh hưởng nhiều đối tượng. Ví dụ, nếu reusable CI action bị xâm nhập, các artifact được tạo trong khoảng thời gian liên quan có thể cần đánh giá lại. Nếu signing key bị lộ, mọi artifact ký bằng key đó trong cửa sổ nghi vấn có thể cần xác minh lại dù nội dung chưa có dấu hiệu độc hại.

## 3. Phân loại mức độ và quyết định phản ứng

Phản ứng cần tương xứng với mức độ rủi ro, phạm vi tiêu thụ và độ tin cậy của bằng chứng.

| Mức | Dấu hiệu | Hành động ban đầu |
|---|---|---|
| Informational | Metadata thiếu hoặc policy sắp thay đổi, chưa có bằng chứng rủi ro trực tiếp | Tạm dừng promotion nếu cần, bổ sung bằng chứng và owner review |
| Moderate | Lỗ hổng vượt ngưỡng hoặc provenance không đầy đủ | Chặn sử dụng mới theo policy, xác định consumer và lập kế hoạch thay thế |
| High | Artifact/template có dấu hiệu bị can thiệp, secret bị lộ hoặc nguồn build không còn tin cậy | Quarantine, dừng publish/promotion, thu hồi credential liên quan và điều tra phạm vi |
| Critical | Mã độc đang hoạt động, signing/build identity bị xâm nhập hoặc production workload có nguy cơ trực tiếp | Kích hoạt incident response, chặn phân phối ngay, cô lập thành phần và phối hợp xử lý workload bị ảnh hưởng |

Mức độ cụ thể cần được tổ chức định nghĩa. Cần xét cả mức nghiêm trọng kỹ thuật, khả năng khai thác, dữ liệu được truy cập, số consumer, môi trường và khả năng lan truyền.

### 3.1. Quyết định ngăn sử dụng mới

Khi đã có đủ cơ sở để coi artifact/template không còn đạt policy, cần ngăn các workflow mới chọn nó. Có thể chặn theo digest, package version, template version, builder identity hoặc signing key tùy nguyên nhân.

Không nên chỉ xóa tag `latest` nếu deployment vẫn tham chiếu digest cũ hoặc mirror còn giữ bản sao. Cần có trạng thái thu hồi có thể được registry, cache, pipeline và deployment policy cùng kiểm tra.

### 3.2. Quyết định với workload đang chạy

Chặn pull mới không tự xử lý workload đang chạy. Cần đánh giá khả năng khai thác, mức độ phơi nhiễm và tác động khi dừng. Với rủi ro đang bị khai thác hoặc có mã độc, có thể cần cô lập workload ngay theo incident procedure. Với lỗ hổng chưa có dấu hiệu khai thác, có thể triển khai thay thế theo change plan và SLO.

Không tự động xóa mọi workload chỉ vì digest bị quarantine. Quyết định cần tính đến an toàn dữ liệu, tính liên tục dịch vụ, bằng chứng điều tra và phương án thay thế.

## 4. Quy trình phản ứng tổng thể

Một quy trình có thể chia thành các giai đoạn: phát hiện, ngăn lan truyền, xác định phạm vi, xử lý trust, thay thế, xác minh và khôi phục.

```mermaid
flowchart TD
    A[Phát hiện artifact/template rủi ro] --> B[Xác minh tín hiệu và phân loại mức độ]
    B --> C[Đăng ký incident và lưu bằng chứng]
    C --> D[Quarantine và chặn publish/pull/promotion]
    D --> E[Tìm consumer, deployment và bản sao]
    E --> F[Đánh giá build identity, credential và trust root]
    F --> G[Chọn cô lập, revoke hoặc rotate cần thiết]
    G --> H[Tạo artifact/template thay thế từ nguồn đã xác minh]
    H --> I[Kiểm tra digest, provenance, signature và policy]
    I --> J[Triển khai thay thế theo mức rủi ro]
    J --> K[Xác minh consumer và cập nhật inventory]
    K --> L[Đóng incident, lưu bằng chứng và cải tiến policy]
```

Các giai đoạn có thể chạy song song khi incident nghiêm trọng. Ví dụ, nhóm security có thể điều tra signing key trong khi đội dịch vụ chuẩn bị artifact thay thế. Tuy nhiên, trạng thái quarantine và các quyết định thay đổi production cần được điều phối qua incident owner.

## 5. Phát hiện và xác minh tín hiệu

Nguồn phát hiện có thể gồm vulnerability scanner, malware detection, registry integrity check, signature verification, provenance policy, secret scanning, threat intelligence hoặc báo cáo từ upstream maintainer.

Trước khi thay đổi trạng thái tin cậy, cần ghi nhận:

- Artifact repository, package/version hoặc digest; hoặc template ID/version/commit.
- Nguồn phát hiện, thời điểm và rule/scanner version.
- Bằng chứng như advisory ID, finding ID, signature verification result hoặc suspicious behavior.
- Builder, source commit, pipeline run và signer liên quan.
- Môi trường và consumer đã biết.
- Mức độ tin cậy của tín hiệu và những điều chưa xác định.

### 5.1. Phân biệt false positive và trust failure

Một scanner có thể phát hiện package có CVE nhưng chưa chắc package đang bị khai thác. Một signature verification failure có thể do trust store hết hạn hoặc do key bị thay đổi. Cần điều tra nguyên nhân, nhưng không được bỏ qua policy bắt buộc chỉ vì chưa chứng minh có tấn công.

### 5.2. Giữ trạng thái nguồn gốc

Ghi lại digest, version, provenance, SBOM, signature, build log và registry metadata tại thời điểm phát hiện. Nếu artifact cần được quarantine, vẫn giữ bản sao bằng chứng theo quy trình forensic; không xóa dấu vết trước khi điều tra hoàn tất.

### 5.3. Đánh giá cửa sổ thời gian

Xác định thời điểm đầu tiên có khả năng bị ảnh hưởng và thời điểm cuối cùng artifact/template không đáng tin được phát hành. Với key bị xâm phạm, cửa sổ nghi vấn có thể bắt đầu từ lần sử dụng đáng ngờ đầu tiên hoặc từ thời điểm key không còn được bảo vệ. Cần lưu giả định và cập nhật khi có thêm bằng chứng.

## 6. Quarantine và ngăn phân phối tiếp

Quarantine đánh dấu đối tượng không được sử dụng theo policy thông thường trong khi vẫn giữ lại dữ liệu cần cho điều tra.

Đối với artifact, biện pháp có thể gồm:

- Chặn pull mới theo digest hoặc version.
- Chặn promotion sang staging/production.
- Gỡ tag khỏi kênh phát hành nếu cần nhưng vẫn giữ bản gốc để điều tra.
- Đánh dấu trạng thái `quarantined` trong registry metadata hoặc inventory.
- Chặn các pipeline publish lại cùng digest hoặc version bị cấm.
- Đồng bộ trạng thái quarantine tới mirror và cache.
- Cảnh báo owner và các deployment đang tham chiếu artifact.

Đối với template:

- Ngừng hiển thị version bị ảnh hưởng trong luồng tạo dịch vụ mới.
- Chặn API/CLI tạo repository từ version đó.
- Đánh dấu template version là `quarantined` hoặc `blocked`.
- Giữ nguyên commit và bundle để phục vụ điều tra.
- Xác định các repository đã được sinh ra từ version bị ảnh hưởng.
- Chặn pipeline tái sử dụng action hoặc module bị nghi vấn.

### 6.1. Không nhầm quarantine với xóa

Xóa artifact hoặc template ngay có thể làm mất bằng chứng, gây lỗi khi điều tra và khiến không thể xác định consumer chính xác. Quarantine nên chặn sử dụng nhưng giữ metadata, digest, nội dung và audit theo retention policy. Xóa cuối cùng chỉ thực hiện sau khi incident owner và quy trình lưu giữ cho phép.

### 6.2. Chặn ở nhiều lớp

Chỉ chặn ở portal là chưa đủ vì pipeline hoặc runtime có thể gọi registry/API trực tiếp. Enforcement cần ở registry, admission controller, deployment workflow, template API và các mirror có liên quan. Mỗi lớp phải dùng chung trạng thái thu hồi hoặc nhận được bản cập nhật đủ nhanh.

## 7. Xác định phạm vi ảnh hưởng

Sau khi ngăn sử dụng mới, cần tìm mọi nơi artifact hoặc template đã được dùng. Đây là bước quyết định quy mô remediation.

### 7.1. Với artifact

Tìm theo digest bất biến thay vì chỉ theo tag. Đối chiếu:

- Registry và repository chứa artifact.
- Release manifest và deployment record.
- Cluster, namespace, VM hoặc workload đang chạy digest đó.
- Build khác hoặc package khác phụ thuộc vào artifact.
- Cache, mirror và registry replica.
- Pipeline hoặc golden path đang tham chiếu version bị ảnh hưởng.
- Artifact được promote qua các môi trường.

Nếu chỉ tìm theo tag, có thể bỏ sót deployment dùng digest trực tiếp hoặc tag đã bị di chuyển.

### 7.2. Với template

Tìm các repository được tạo từ template ID/version/commit bị ảnh hưởng. Dùng metadata scaffold, catalog record hoặc audit event để truy vết. Sau đó xác định file hoặc cấu hình nguy hiểm đã được copy vào repository: workflow, action reference, Dockerfile, IaC module, policy, script bootstrap hoặc secret handling.

Template thường chỉ là điểm khởi đầu; sau khi tạo repository, nhóm có thể đã chỉnh sửa nhiều phần. Không nên áp dụng patch hàng loạt một cách mù quáng. Cần phân loại consumer theo mức độ kế thừa và xác minh nội dung thực tế.

### 7.3. Phạm vi gián tiếp

Nếu một build action, base image hoặc package dependency bị ảnh hưởng, artifact downstream có thể cần đánh giá lại dù digest riêng không trùng đối tượng ban đầu. Dùng SBOM, provenance và dependency graph để tìm chuỗi phụ thuộc. Phạm vi cần được xác định theo thời gian và phiên bản thực tế.

### 7.4. Lập bảng consumer

Một bảng điều tra có thể gồm:

| Trường | Mục đích |
|---|---|
| `affected_id` | Digest hoặc template version bị ảnh hưởng |
| `consumer_service` | Dịch vụ sử dụng |
| `consumer_environment` | Development, staging hoặc production |
| `consumer_version` | Phiên bản đang chạy hoặc repository scaffolded |
| `owner_team` | Nhóm chịu trách nhiệm remediation |
| `last_seen_at` | Lần cuối quan sát thấy sử dụng |
| `exposure` | Running, cached, referenced hoặc unused |
| `risk_level` | Mức độ ảnh hưởng đã đánh giá |
| `remediation_status` | Pending, isolated, replaced, verified |

Danh sách này giúp điều phối theo owner và ưu tiên production hoặc consumer có dữ liệu nhạy cảm.

## 8. Thu hồi trust, credential và signing identity

Nếu nguyên nhân liên quan đến signing key, builder, CI runner hoặc workload identity, chỉ quarantine artifact có thể chưa đủ. Cần xác định liệu kẻ tấn công còn có thể tạo artifact mới trông như đáng tin hay không.

Các hành động có thể gồm:

- Revoke hoặc disable signing certificate/key bị xâm phạm.
- Thay trust policy để không chấp nhận signer hoặc issuer bị ảnh hưởng.
- Thu hồi CI token, registry token và cloud credential liên quan.
- Cô lập runner hoặc build worker có dấu hiệu bị xâm nhập.
- Rotate secret đã có khả năng bị đọc trong pipeline.
- Kiểm tra quyền của service account và workload identity.
- Tạo key mới trong KMS/HSM hoặc signing service đã được xác minh.
- Cập nhật trust bundle và policy verification cho consumer.

### 8.1. Đánh giá mọi artifact đã ký trong cửa sổ nghi vấn

Nếu signing key bị xâm phạm, không thể chỉ kiểm tra artifact được báo cáo đầu tiên. Cần xác định toàn bộ artifact đã ký trong khoảng thời gian key có thể bị sử dụng trái phép, đối chiếu build provenance, pipeline run và source commit. Một chữ ký hợp lệ về mặt mật mã không còn đủ để chứng minh nguồn gốc đáng tin khi khóa ký có thể đã bị kẻ tấn công kiểm soát.

### 8.2. Xử lý build pipeline bị xâm nhập

Kiểm tra workflow definition, reusable action, runner image, plugin, dependency và credential mà pipeline có thể truy cập. Cô lập runner đáng ngờ, thu hồi token và đánh giá artifact được tạo từ các run liên quan. Chỉ khôi phục publish sau khi build environment và identity được tái xác minh.

### 8.3. Thay key và tái thiết lập trust

Tạo key mới trong môi trường được bảo vệ, giới hạn signer identity và cập nhật policy. Sau đó ký lại artifact đã được tạo lại từ nguồn sạch. Không ký lại artifact cũ chỉ để làm cho chữ ký mới hợp lệ nếu nội dung và build provenance chưa được xác minh.

## 9. Thay thế artifact bị ảnh hưởng

Artifact thay thế cần được tạo từ source và build environment đã xác minh. Việc đổi tag hoặc copy một bản khác từ registry không bảo đảm artifact mới sạch.

Quy trình đề xuất:

1. Xác minh source commit và dependency được phép.
2. Kiểm tra pipeline, runner, build action và toolchain.
3. Tạo build trong môi trường đã làm sạch hoặc tái tạo từ cấu hình tin cậy.
4. Chạy test, static/dynamic analysis và vulnerability scan theo policy.
5. Tạo SBOM và provenance gắn với digest mới.
6. Ký artifact bằng signing identity đã được xác minh.
7. Publish vào repository được phép với version/digest mới.
8. Xác minh chữ ký, provenance, digest và trạng thái policy độc lập.
9. Promote artifact mới qua môi trường theo change plan.
10. Cập nhật deployment record, catalog và dependency inventory.

### 9.1. Không tái sử dụng tag cũ một cách mơ hồ

Nếu version cũ bị quarantine, nên phát hành version hoặc digest mới và giữ trạng thái cũ để truy vết. Không ghi đè nội dung dưới cùng một release tag nếu điều đó phá vỡ tính bất biến hoặc làm người dùng không biết artifact nào đang được triển khai.

### 9.2. Kiểm tra dependency bắc cầu

Nếu artifact chứa package bị ảnh hưởng, cập nhật dependency trực tiếp hoặc bắc cầu theo phiên bản đã xác minh. Tạo lại SBOM và scan cho artifact downstream. Chỉ thay package bị báo cáo mà không build lại artifact chứa nó có thể không loại bỏ mã dễ bị khai thác.

### 9.3. Promotion có kiểm soát

Dùng digest đã xác minh xuyên suốt staging và production. Approval cần gắn với digest mới, kết quả kiểm tra và change request. Không để một tag mutable tự chuyển sang digest mới mà không tạo release record.

## 10. Xử lý template bị xâm phạm

Template có thể tạo nhiều repository và pipeline. Khi một version không còn đáng tin, cần ngăn việc sử dụng tiếp và điều tra những dự án đã được tạo từ nó.

### 10.1. Ngừng phát hành template

Đánh dấu version bị ảnh hưởng là quarantined/blocked, ngăn portal, CLI và API sử dụng. Giữ metadata về template ID, version, commit, người publish và thời gian được phân phối.

### 10.2. Tìm repository đã được tạo

Dùng scaffold event hoặc catalog metadata để tìm repository đã sinh từ template version đó. Nếu metadata không đầy đủ, có thể cần tìm dấu vết trong file header, commit ban đầu hoặc pipeline configuration. Ghi rõ mức độ chắc chắn khi liên kết consumer.

### 10.3. Phân tích nội dung được kế thừa

Kiểm tra những thành phần có thể ảnh hưởng bảo mật:

- CI workflow và reusable action reference.
- Dockerfile, base image và build script.
- IaC module, provider version và policy.
- Dependency manifest và lockfile.
- IAM role, service account và permission defaults.
- Secret handling, environment variable và credential helper.
- Network policy, deployment manifest và admission configuration.
- Hook hoặc script chạy tự động khi bootstrap.

### 10.4. Khắc phục repository đã tạo

Template mới không tự cập nhật repository cũ. Cần phát hành advisory và migration guide, sau đó tạo patch hoặc pull request cho consumer theo mức ảnh hưởng. Với thay đổi đơn giản, có thể cung cấp script migration đã kiểm thử; với thay đổi quyền hoặc workflow, cần review từng repository.

Nếu template đã sinh ra secret hoặc credential chung, cần revoke/rotate credential đó và tìm các bản sao trong repository, log, artifact hoặc runner. Xóa dòng secret khỏi file hiện tại không đủ nếu secret đã xuất hiện trong lịch sử Git.

### 10.5. Template replacement

Template thay thế cần version mới, owner, changelog, kiểm tra bảo mật và bằng chứng nguồn gốc. Hãy thử tạo một dịch vụ mẫu, chạy pipeline và kiểm tra kết quả trước khi mở lại cho toàn tổ chức.

## 11. Xử lý cache, mirror và bản sao phân phối

Artifact có thể tồn tại ở nhiều nơi ngoài registry gốc: node cache, proxy cache, regional mirror, package manager cache, CI cache hoặc local developer machine.

Kế hoạch thu hồi cần xác định:

- Registry chính và các replica.
- Mirror theo region hoặc cluster.
- Cache của package manager và build tool.
- Container image đã được pull trên node.
- Artifact được lưu trong CI workspace hoặc build cache.
- Bản copy trong release bundle hoặc backup.

### 11.1. Đồng bộ trạng thái thu hồi

Registry và policy engine nên có cơ chế truyền trạng thái quarantine/revoked tới mirror và consumer. Nếu mirror chưa đồng bộ, deployment policy cần kiểm tra trust state ở nguồn có thẩm quyền hoặc từ danh sách thu hồi được cập nhật.

### 11.2. Xử lý cache đã có

Chặn pull mới không xóa artifact đã cache. Tùy mức rủi ro, có thể invalidate cache, xóa bản cache bị ảnh hưởng hoặc chặn runtime sử dụng digest đó. Với workload đang chạy, cần quy trình thay thế/cô lập riêng.

### 11.3. Không xóa cache một cách thiếu kiểm soát

Cache có thể chứa artifact khác không bị ảnh hưởng hoặc là bằng chứng điều tra. Xóa toàn bộ cache có thể gây gián đoạn build và tăng tải registry. Hãy nhắm đúng digest/version, kiểm tra khả năng tái tạo và phối hợp với owner.

## 12. Xử lý workload đang chạy và deployment hiện hữu

Khi artifact không còn đáng tin cậy đã được triển khai, đội dịch vụ cần quyết định cô lập, thay thế hoặc tạm thời chấp nhận rủi ro theo incident policy.

### 12.1. Ưu tiên theo mức độ phơi nhiễm

Đánh giá:

- Workload có đang chạy ở production không?
- Artifact có quyền truy cập dữ liệu hoặc credential nhạy cảm không?
- Lỗ hổng có thể khai thác từ network hoặc input không?
- Có bằng chứng hành vi độc hại hoặc exfiltration không?
- Có bản thay thế đã xác minh không?
- Việc dừng workload có ảnh hưởng tới SLO hoặc an toàn dữ liệu không?

### 12.2. Cô lập khi cần thiết

Với mã độc đang hoạt động hoặc nguy cơ xâm nhập trực tiếp, có thể cần cô lập workload, hạn chế egress, revoke identity hoặc tạm dừng traffic theo incident command. Giữ bằng chứng runtime và log cần thiết trước khi tái tạo nếu quy trình điều tra yêu cầu.

### 12.3. Thay thế theo rollout

Nếu đã có artifact sạch, triển khai bằng digest mới qua canary hoặc từng nhóm. Theo dõi health, error rate, latency, security telemetry và dependency. Chỉ mở rộng khi kiểm tra đạt. Với hệ thống stateful, cần đánh giá migration và compatibility trước khi thay.

### 12.4. Rollback có thể không an toàn

Không quay lại artifact cũ nếu chính artifact đó bị xác định không đáng tin. Rollback trong tình huống này có thể tái đưa mã độc hoặc lỗ hổng vào production. Cần dùng phiên bản khác đã được xác minh hoặc forward fix.

## 13. Bảo toàn bằng chứng và điều tra

Trong incident chuỗi cung ứng, việc sửa hệ thống quá sớm có thể làm mất dấu vết về cách sự cố xảy ra. Cần cân bằng containment với forensic preservation.

Bằng chứng có thể cần giữ:

- Artifact bytes hoặc digest, manifest và metadata registry.
- Signature, certificate chain, provenance và SBOM.
- Source commit, review history và release record.
- CI workflow, runner image, build log và job metadata.
- Registry audit: push, pull, delete, tag mutation và permission change.
- IAM events, token issuance, secret access và key usage.
- Deployment inventory, runtime logs và network telemetry.
- Template version, scaffold event và repository history.
- Thời điểm phát hiện, quyết định quarantine và người thực hiện.

### 13.1. Chain of custody

Ghi rõ ai thu thập bằng chứng, thời điểm, nguồn, digest hoặc checksum, nơi lưu và các lần chuyển giao. Hạn chế quyền truy cập; dùng storage có tính toàn vẹn phù hợp. Không sửa bản gốc dùng cho điều tra; tạo bản làm việc riêng nếu cần phân tích.

### 13.2. Giảm thiểu dữ liệu nhạy cảm

Log hoặc artifact có thể chứa secret, dữ liệu cá nhân hoặc payload nhạy cảm. Bằng chứng cần được mã hóa, giới hạn người truy cập và lưu theo retention. Không sao chép rộng rãi vào ticket hoặc chat. Nếu phát hiện secret, quản lý nó như credential bị lộ và thực hiện revoke/rotate.

### 13.3. Ghi nhận điều chưa biết

Incident record nên phân biệt facts, hypotheses và assumptions. Ví dụ, “artifact được publish bằng identity X” là một sự kiện audit; “identity X bị đánh cắp” có thể chỉ là giả thuyết cho tới khi có thêm bằng chứng.

## 14. Khôi phục trust và cho phép sử dụng lại

Một artifact/template không nên tự động trở lại trạng thái approved chỉ vì đã có version mới. Cần tiêu chí re-admission rõ ràng.

Trước khi khôi phục:

- Nguyên nhân sự cố đã được xác định đủ để kiểm soát.
- Source, dependency, build pipeline và runner đã được xác minh.
- Credential hoặc signing key bị ảnh hưởng đã được revoke/rotate.
- Artifact/template mới có digest/version mới và provenance hợp lệ.
- Signature được tạo bằng trust root đã được tái thiết lập.
- Scan và policy checks đạt ngưỡng tổ chức.
- Deployment và consumer đã được cập nhật hoặc có kế hoạch được duyệt.
- Cache/mirror đã đồng bộ trạng thái mới.
- Owner và security approver đã review theo mức rủi ro.
- Monitoring được tăng cường trong giai đoạn sau khôi phục.

### 14.1. Trạng thái lifecycle gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| `approved` | Được phép sử dụng theo policy |
| `under_review` | Đang xác minh cảnh báo hoặc bằng chứng |
| `quarantined` | Chặn sử dụng thông thường trong khi điều tra/remediation |
| `revoked` | Không còn được tin cậy và không được dùng cho consumer mới |
| `replaced` | Có phiên bản thay thế được xác minh |
| `deprecated` | Không khuyến khích sử dụng mới, nhưng chưa bị kết luận xâm phạm |
| `reinstated` | Được cho phép lại sau khi đáp ứng tiêu chí review |

Không nên gộp `deprecated` với `revoked`. Deprecated thường là quyết định vòng đời hoặc hỗ trợ; revoked là quyết định trust/security. Mỗi trạng thái cần reason code, owner, timestamp và policy version.

## 15. Workflow và API quản lý trạng thái tin cậy

IDP có thể cung cấp workflow hoặc API để cập nhật trust state và điều phối remediation. Các thao tác cần được phân quyền và audit vì chúng ảnh hưởng tới toàn bộ chuỗi phân phối.

Một bản ghi trạng thái có thể gồm:

```yaml
subject:
  kind: container-image
  repository: registry.internal/finance/invoice-api
  digest: sha256:example-digest
trust_status: quarantined
reason_code: PROVENANCE_UNVERIFIED
incident_id: INC-2048
detected_at: "2026-12-01T04:00:00Z"
owner_team: team-finance
blocked_actions:
  - pull
  - promote
  - deploy
evidence_refs:
  - registry-audit-event-123
  - scanner-finding-456
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Không đưa token, password hoặc private key vào trust record.

### 15.1. API và idempotency

API quarantine/revoke cần idempotent. Gọi lặp lại không được tạo trạng thái mâu thuẫn hoặc vô tình mở lại artifact. Thao tác reinstate cần quyền riêng và điều kiện kiểm tra rõ.

### 15.2. Thông báo consumer

Khi một digest hoặc template version bị thu hồi, IDP nên gửi sự kiện tới owner, catalog, deployment controller và policy enforcement point. Sự kiện cần định danh bất biến, reason code, incident reference và thời điểm hiệu lực.

### 15.3. Revalidation trước deploy

Deployment workflow cần kiểm tra trust state ngay trước khi sử dụng artifact, không chỉ lúc pipeline build. Điều này giúp ngăn artifact bị thu hồi sau khi build nhưng trước khi deploy.

## 16. Trách nhiệm phối hợp trong incident

Một incident có thể liên quan nhiều nhóm. Cần xác định rõ ai điều phối và ai chịu trách nhiệm từng lớp.

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Điều phối mức độ, ưu tiên, quyết định và cập nhật trạng thái |
| Security / AppSec | Đánh giá tín hiệu, phạm vi khai thác, trust root và remediation bảo mật |
| Platform team | Quarantine registry/template, cập nhật policy, cache, pipeline và control plane |
| Service owner | Xác định deployment, consumer, tác động nghiệp vụ và thay thế workload |
| CI/CD owner | Điều tra builder, runner, action, credential và provenance |
| Registry owner | Giữ bằng chứng, chặn phân phối, replication và retention |
| Communications owner | Thông báo nhóm bị ảnh hưởng, hướng dẫn hành động và cập nhật tiến độ |

Không phải incident nào cũng cần mọi vai trò. Với sự cố nhỏ, một nhóm có thể kiêm nhiệm; với sự cố diện rộng, cần một người điều phối để tránh nhiều team thực hiện thay đổi xung đột.

## 17. Ví dụ: container image bị phát hiện không đáng tin

Giả sử scanner phát hiện một image `invoice-api` có package độc hại trong digest đã được publish và triển khai lên staging cùng production.

**Phát hiện.** Security ghi nhận finding, digest, package path, thời điểm và mức độ. Incident commander xác định mức độ High vì image có thể thực thi mã trong runtime.

**Containment.** Registry đánh dấu digest là `quarantined`, chặn pull mới và promotion. Deployment policy từ chối sử dụng digest đó. Mirror nhận trạng thái thu hồi. CI publish pipeline tạm dừng cho repository liên quan để điều tra nguồn build.

**Phạm vi.** Platform team tìm digest trong deployment inventory, cluster, cache và release manifest. Service owner xác định workload đang chạy và các dependency. CI owner kiểm tra build run, runner, action và token.

**Trust.** Nếu pipeline credential hoặc signing identity có khả năng bị lộ, thu hồi token, cô lập runner và rotate key theo incident plan. Giữ build log, registry audit và artifact bytes để điều tra.

**Thay thế.** Nhóm build image mới từ commit đã xác minh, cập nhật dependency, chạy test/scan, tạo SBOM và provenance mới, ký bằng identity đã khôi phục. Digest mới được kiểm tra độc lập.

**Triển khai.** Staging được cập nhật trước, sau đó production rollout theo change plan. Theo dõi error rate, runtime telemetry và security signals. Không rollback về digest đã quarantine.

**Đóng incident.** Catalog và deployment inventory ghi digest mới; digest cũ giữ trạng thái revoked/quarantined theo retention; owner xác nhận consumer đã chuyển. Incident lưu bằng chứng, nguyên nhân và action ngăn tái diễn.

## 18. Ví dụ: template tạo pipeline không an toàn

Giả sử template `service-template-3.2` có một CI action tham chiếu tới tag mutable của một repository bên ngoài. Action đó bị thay đổi và có thể đọc token publish của pipeline.

1. Đội nền tảng đánh dấu template version bị quarantine và chặn scaffold mới.
2. CI security kiểm tra commit/template history và các workflow đã sinh ra.
3. Service catalog truy vết repository được tạo từ version 3.2.
4. CI owner xác định pipeline run đã sử dụng action bị ảnh hưởng và credential có thể đã bị truy cập.
5. Thu hồi/rotate token publish, kiểm tra artifact được tạo trong cửa sổ nghi vấn và quarantine nếu cần.
6. Phát hành template version mới dùng action được pin bằng commit SHA hoặc digest, có owner và review.
7. Tạo repository thử nghiệm, kiểm tra workflow và xác minh không còn quyền dư thừa.
8. Cung cấp migration patch cho các repository cũ, yêu cầu owner review và cập nhật.
9. Theo dõi adoption, pipeline failure và các repository còn tham chiếu action cũ.

Việc phát hành template mới không tự sửa những repository đã được tạo. Cần remediation riêng cho consumer hiện hữu và thu hồi mọi credential có thể đã bị lộ.

## 19. Đo lường khả năng phản ứng và khôi phục

Các chỉ số nên đo tốc độ containment, độ bao phủ điều tra và mức hoàn tất remediation.

| Chỉ số | Ý nghĩa |
|---|---|
| Time to quarantine | Thời gian từ xác nhận finding tới khi ngăn sử dụng mới |
| Consumer discovery coverage | Tỷ lệ consumer xác định được theo digest/template version |
| Affected deployment count | Số workload/môi trường đang sử dụng đối tượng bị ảnh hưởng |
| Credential revocation latency | Thời gian từ quyết định tới khi credential mất hiệu lực |
| Remediation completion rate | Tỷ lệ consumer đã thay thế hoặc được xử lý theo quyết định incident |
| Time to verified replacement | Thời gian tới khi artifact/template thay thế đạt policy và được xác minh |
| Cache invalidation coverage | Tỷ lệ mirror/cache đã nhận trạng thái thu hồi hoặc xử lý |
| Reintroduced artifact attempts | Số lần pipeline hoặc deployment cố sử dụng digest/version đã thu hồi |
| Evidence completeness | Tỷ lệ incident có request, finding, artifact identity, owner và action record |
| Reinstatement review time | Thời gian đánh giá để cho phép lại một đối tượng sau remediation |
| Repeat incident rate | Tần suất sự cố tương tự tái diễn |

Phân tích theo loại đối tượng, severity, môi trường và owner. Time to quarantine thấp nhưng consumer discovery coverage thấp có thể cho thấy ngăn phát hành nhanh nhưng chưa biết workload nào đang chạy bản cũ. Remediation completion cao nhưng reintroduced attempts tăng có thể chỉ ra policy enforcement ở một lớp chưa được đồng bộ.

## 20. Những sai lầm thường gặp

**Chỉ xóa tag hoặc version.** Deployment có thể dùng digest, mirror hoặc cache vẫn còn bản sao. Hãy quarantine theo định danh bất biến và đồng bộ policy.

**Xóa bằng chứng quá sớm.** Artifact hoặc template gốc có thể cần cho điều tra. Hãy giữ bản forensic theo retention và quyền truy cập phù hợp.

**Chỉ chặn pull mới.** Workload đang chạy vẫn có thể bị ảnh hưởng. Hãy tìm deployment và đánh giá cô lập/thay thế.

**Chỉ sửa template gốc.** Repository đã được tạo vẫn chứa workflow hoặc script cũ. Hãy truy vết consumer và triển khai migration riêng.

**Tin chữ ký từ key đã xâm phạm.** Signature có thể hợp lệ về mật mã nhưng không còn chứng minh nguồn gốc đáng tin. Hãy đánh giá toàn bộ cửa sổ key bị ảnh hưởng.

**Rebuild trong pipeline chưa được xác minh.** Artifact mới có thể lặp lại cùng sự cố. Hãy kiểm tra runner, action, toolchain và credential trước build.

**Đổi tag để thay artifact.** Tag mutable gây mơ hồ về nội dung đã phê duyệt. Hãy phát hành digest/version mới và giữ release record.

**Rollback về artifact đã bị thu hồi.** Có thể tái đưa mã độc hoặc lỗ hổng vào hệ thống. Hãy chọn phiên bản khác đã xác minh hoặc forward fix.

**Chỉ xử lý registry chính.** Mirror, cache và node đã pull có thể tiếp tục phân phối hoặc chạy bản cũ. Hãy đưa chúng vào phạm vi điều tra.

**Đánh dấu incident hoàn tất khi chỉ mới gửi lệnh revoke.** Backend có thể chưa vô hiệu hóa quyền. Hãy xác minh trạng thái ở hệ thống đích.

## 21. Danh sách kiểm tra xử lý

### Phát hiện và containment

- [ ] Ghi nhận artifact digest hoặc template ID/version/commit cụ thể.
- [ ] Lưu nguồn phát hiện, finding, thời điểm và mức độ tin cậy.
- [ ] Mở incident và xác định incident owner.
- [ ] Quarantine và chặn publish/pull/promotion/scaffold mới phù hợp.
- [ ] Đồng bộ trạng thái tới registry, mirror, cache, portal và deployment policy.
- [ ] Giữ bằng chứng gốc theo quy trình điều tra.

### Phạm vi và trust

- [ ] Tìm consumer theo digest/template version và dependency bắc cầu.
- [ ] Xác định workload đang chạy, cache, mirror và release reference.
- [ ] Kiểm tra builder, runner, workflow, signer và credential liên quan.
- [ ] Thu hồi/rotate key hoặc token khi có khả năng bị xâm phạm.
- [ ] Phân biệt facts, hypotheses và assumptions trong incident record.

### Remediation và recovery

- [ ] Tạo artifact/template mới từ nguồn và build environment đã xác minh.
- [ ] Kiểm tra test, scan, SBOM, provenance, signature và digest.
- [ ] Cập nhật consumer theo rollout/change plan phù hợp.
- [ ] Không rollback về đối tượng đã bị thu hồi.
- [ ] Xác minh deployment, catalog, inventory và cache đã được cập nhật.
- [ ] Xác định tiêu chí và approver trước khi reinstatement.
- [ ] Lưu evidence, action owner và bài học ngăn tái diễn.

## 22. Bài tập áp dụng

Giả sử một container image được triển khai ở staging và production bị phát hiện có dependency độc hại. Lập kế hoạch containment theo digest, xác định cách tìm deployment, mirror và cache, quyết định khi nào cần cô lập workload và mô tả quy trình tạo artifact thay thế. Nêu rõ bằng chứng cần giữ và điều kiện để đóng incident.

Tiếp theo, giả sử một template đã tạo ra 40 repository với CI workflow không an toàn. Thiết kế cách truy vết các repository đó, phân loại mức độ cần remediation, thu hồi credential có khả năng bị lộ và phát hành template mới. Giải thích vì sao việc cập nhật template gốc không tự khắc phục repository đã được tạo.

## Kết luận

Khi artifact hoặc template không còn đáng tin cậy, IDP cần ngăn việc sử dụng mới, xác định consumer và dependency bị ảnh hưởng, thu hồi trust hoặc credential liên quan, tạo đầu vào thay thế từ nguồn đã xác minh và kiểm tra quá trình khôi phục. Quarantine phải giữ được bằng chứng; remediation cần bao gồm workload đang chạy, template consumer, cache và mirror; còn việc cho phép sử dụng lại phải dựa trên tiêu chí có thể kiểm chứng. Một quy trình có owner, audit, trạng thái rõ ràng và enforcement ở nhiều lớp giúp tổ chức hạn chế lan truyền rủi ro và khôi phục chuỗi cung ứng phần mềm một cách có kiểm soát.
