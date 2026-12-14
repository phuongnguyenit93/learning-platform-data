# Các tài sản cần bảo vệ: mã nguồn, bí mật, máy chạy và artifact

Trong module **DEVSECOPS_PIPELINE_SECURITY**, bảo vệ pipeline CI/CD bắt đầu bằng việc nhận diện đúng tài sản và hiểu chúng liên kết với nhau như thế nào. Một pipeline có thể kiểm tra mã nguồn rất tốt nhưng vẫn bị chiếm quyền nếu workflow có đặc quyền quá rộng, runner dùng chung bị lưu lại mã độc, dependency bị thay thế hoặc artifact phát hành không được xác minh nguồn gốc.

Pipeline CI/CD là một chuỗi xử lý có quyền đọc, biến đổi và chuyển giao mã. Ở từng bước, hệ thống có thể tiếp cận repository, token, khóa ký, registry, môi trường triển khai và dữ liệu nội bộ. Vì vậy, phạm vi bảo vệ phải bao gồm cả dữ liệu đầu vào, định nghĩa quy trình, môi trường thực thi, danh tính máy, đầu ra và bằng chứng kiểm toán.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập danh mục tài sản quan trọng trong pipeline CI/CD và xác định tác động khi từng tài sản bị lộ, bị sửa hoặc không sẵn sàng.
- Nhận diện ranh giới tin cậy giữa mã chưa được xem xét, hệ thống điều phối, runner, nguồn dependency, kho artifact và môi trường triển khai.
- Chọn biện pháp bảo vệ phù hợp với mã nguồn, workflow, runner, dependency, secret và artifact.
- Giải thích vì sao quyền tối thiểu, artifact bất biến, xác minh provenance và nhật ký triển khai phải được áp dụng xuyên suốt pipeline.

## 1. Nhìn pipeline như một chuỗi tài sản có liên kết

Một tài sản là bất kỳ dữ liệu, danh tính, thành phần hoặc môi trường nào có giá trị đối với việc xây dựng và phát hành phần mềm. Ngoài mã nguồn và binary, tài sản còn có workflow, runner, cache, token, cấu hình triển khai, chữ ký, SBOM và nhật ký. Các tài sản trung gian cũng cần được bảo vệ: một cache bị đầu độc hoặc một token tạm thời bị đánh cắp có thể làm sai lệch toàn bộ kết quả cuối cùng.

Khi phân loại tài sản, hãy xem xét bốn thuộc tính:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ tác động khi bị xâm phạm |
|---|---|---|
| Bí mật (confidentiality) | Ai được phép đọc tài sản? | Token triển khai hoặc mã nguồn riêng tư bị lộ. |
| Toàn vẹn (integrity) | Ai được phép thay đổi và làm sao phát hiện thay đổi trái phép? | Workflow bị sửa để bỏ qua kiểm tra hoặc binary bị thay thế. |
| Sẵn sàng (availability) | Tài sản có sẵn khi pipeline cần không? | Registry, runner hoặc hệ thống ký bị gián đoạn khiến phát hành dừng lại. |
| Tính xác thực và nguồn gốc (authenticity/provenance) | Có chứng minh được ai tạo ra đầu ra, từ nguồn nào và bằng quy trình nào không? | Artifact không thể liên hệ đáng tin cậy với commit, workflow và builder đã được phê duyệt. |

Trong CI/CD, tính toàn vẹn và nguồn gốc thường có ảnh hưởng trực tiếp đến độ tin cậy của bản phát hành. Tuy nhiên, không thể xem nhẹ tính bí mật: kẻ tấn công có thể dùng một secret bị lộ để vượt qua các kiểm soát toàn vẹn ở giai đoạn triển khai.

### Danh mục tài sản điển hình

| Nhóm tài sản | Thành phần cần kiểm kê | Rủi ro chính nếu bị xâm phạm |
|---|---|---|
| Mã nguồn và tham chiếu | Repository, nhánh, commit, tag, pull request, cấu hình repository | Chèn mã độc, sửa lịch sử hoặc phát hành từ một tham chiếu không được duyệt. |
| Định nghĩa pipeline | Tệp workflow, script build/test/deploy, template dùng chung, tham số và điều kiện chạy | Thực thi lệnh trái phép, bỏ qua security gate hoặc gửi dữ liệu ra ngoài. |
| Máy chạy (runner) | Máy ảo, container, image hệ điều hành, workspace, công cụ build, danh tính runner | Mã độc tồn tại giữa các job, đánh cắp token hoặc can thiệp kết quả build. |
| Dependency và toolchain | Thư viện trực tiếp/gián tiếp, action/plugin, base image, compiler, package registry | Dependency giả mạo, mã độc trong quá trình cài đặt hoặc build không tái lập. |
| Secret và danh tính | Token SCM, deploy key, cloud credential, khóa ký, tài khoản dịch vụ, quyền OIDC | Truy cập trái phép vào repository, registry, cloud hoặc môi trường production. |
| Artifact và bằng chứng build | Binary, package, container image, digest, chữ ký, SBOM, provenance, manifest phát hành | Thay thế đầu ra, phát hành artifact không rõ nguồn gốc hoặc không thể điều tra. |
| Môi trường triển khai | Hạ tầng đích, manifest, IaC, cấu hình môi trường, quyền phê duyệt và danh tính deploy | Triển khai sai môi trường, thay đổi cấu hình trái phép hoặc mở rộng quyền truy cập. |
| Dữ liệu vận hành | Log, báo cáo kiểm tra, cache, workspace lưu tạm, lịch sử phê duyệt | Rò rỉ dữ liệu, đầu độc kết quả job hoặc mất bằng chứng kiểm toán. |

Danh mục trên là điểm khởi đầu. Mỗi tổ chức cần bổ sung tên hệ thống, chủ sở hữu, vị trí lưu trữ, phân loại dữ liệu, quyền truy cập và thời hạn lưu giữ cho từng tài sản thực tế.

## 2. Mã nguồn và định nghĩa pipeline

Mã nguồn là đầu vào có ảnh hưởng trực tiếp đến phần mềm được phát hành. Nhánh, commit, tag và pull request xác định phiên bản nào được kiểm tra và đưa vào build. Nếu kẻ tấn công sửa được mã hoặc thay đổi tham chiếu phát hành, các bước kiểm tra phía sau có thể vẫn chạy thành công nhưng tạo ra sản phẩm sai.

Các biện pháp bảo vệ thường cần có:

- Bảo vệ nhánh phát hành và nhánh chính bằng review bắt buộc, kiểm tra tự động bắt buộc và giới hạn quyền push hoặc force-push.
- Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu người có trách nhiệm xem xét thay đổi ở đường dẫn nhạy cảm, nhất là workflow, script release, cấu hình bảo mật và IaC.
- Kiểm soát việc tạo, sửa và xóa tag phát hành. Khi cần mức đảm bảo cao, dùng chữ ký commit hoặc tag và xác minh chữ ký trước khi phát hành.
- Bật quét secret và kiểm tra mã phù hợp với rủi ro của dự án. Khi phát hiện credential đã được commit, phải thu hồi hoặc xoay vòng credential; xóa chuỗi khỏi lịch sử Git không làm credential cũ mất hiệu lực.
- Gắn kết quả kiểm tra với commit cụ thể. Không chỉ dựa vào tên nhánh như `main` hoặc nhãn `latest`, vì nội dung của chúng có thể thay đổi theo thời gian.

Định nghĩa pipeline cũng là mã có đặc quyền. Một thay đổi workflow có thể quyết định lệnh nào được chạy, dữ liệu nào được đưa vào môi trường, secret nào được truy cập và artifact nào được xuất bản. Do đó, cần review workflow như review mã ứng dụng; hạn chế ai có thể sửa workflow dùng chung; kiểm soát phiên bản template; và ghi nhận thay đổi chính sách.

Đặc biệt, không để mã chưa tin cậy từ pull request bên ngoài chạy trong ngữ cảnh có secret hoặc token ghi. Với các sự kiện kích hoạt workflow có quyền cao, phải kiểm tra kỹ nguồn sự kiện, tham số đầu vào và cách workflow checkout hoặc thực thi mã. Không nội suy trực tiếp dữ liệu do người dùng kiểm soát vào câu lệnh shell; hãy truyền dữ liệu qua biến môi trường đã được kiểm tra và xử lý theo cách an toàn.

Một cấu hình quyền tối thiểu có thể bắt đầu từ việc cấp quyền đọc repository ở phạm vi job, sau đó chỉ cấp thêm quyền cần thiết cho đúng job cần dùng. Ví dụ dưới đây dùng cú pháp quyền của GitHub Actions; nền tảng khác cần áp dụng cơ chế tương đương:

```yaml
permissions:
  contents: read

jobs:
  verify:
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
```

`<FULL_COMMIT_SHA>` là chỗ giữ chỗ cần thay bằng SHA commit đầy đủ đã được kiểm tra. Pin action theo SHA giúp tránh việc một tag có thể bị chuyển sang nội dung khác; việc pin vẫn cần quy trình cập nhật và rà soát phiên bản để nhận bản vá bảo mật.

## 3. Runner và môi trường thực thi

Runner là nơi lệnh build, test, scan và deploy thực sự chạy. Runner thường có quyền đọc source, tải dependency, truy cập cache và nhận token từ hệ thống điều phối. Vì vậy, runner cần được xem như một danh tính có đặc quyền và một ranh giới bảo mật độc lập.

Nếu runner bị xâm nhập, mã độc có thể đọc workspace, lấy biến môi trường, sửa output, can thiệp bước tiếp theo hoặc tồn tại để tấn công job chạy sau. Rủi ro tăng mạnh khi nhiều repository hoặc nhiều mức độ tin cậy dùng chung một máy có workspace, credential hay cache tồn tại lâu dài.

Các nguyên tắc kiểm soát quan trọng:

1. **Cách ly theo mức độ tin cậy.** Không chạy pull request từ nguồn không tin cậy trên runner có quyền production hoặc dùng chung với job phát hành. Tách runner theo tổ chức, repository, môi trường và loại workload khi cần.
2. **Ưu tiên runner dùng một lần.** Tạo runner hoặc môi trường thực thi mới cho mỗi job, sau đó hủy hoặc làm sạch có kiểm chứng. Nếu phải dùng runner lâu dài, cần có cơ chế tái tạo image, vá lỗi, kiểm tra cấu hình và xóa trạng thái giữa các job.
3. **Giảm đặc quyền của tiến trình.** Chạy bằng tài khoản không đặc quyền; tránh cấp quyền quản trị, quyền truy cập Docker socket hoặc khả năng sửa host nếu job không cần.
4. **Kiểm soát mạng và dữ liệu nhạy cảm.** Giới hạn kết nối ra ngoài theo nhu cầu; bảo vệ metadata service; tránh để runner truy cập mạng nội bộ rộng hơn mức cần thiết.
5. **Quản lý image và công cụ.** Dùng image nền được duy trì, có phiên bản rõ ràng và được cập nhật định kỳ. Kiểm kê compiler, SDK, plugin và công cụ bảo mật có trong image.
6. **Không xem nhãn runner là ranh giới bảo mật.** Nhãn chỉ giúp định tuyến job. Quyền thực tế phải được giới hạn bằng cách ly, danh tính, chính sách mạng và quyền truy cập tài nguyên.

Runner tự lưu trữ (self-hosted) cần được đánh giá đặc biệt kỹ vì thường nằm gần mạng nội bộ hoặc hệ thống triển khai. Chỉ đưa workload có mức độ tin cậy phù hợp lên runner đó; một pull request chưa được review không nên có cơ hội thực thi mã trên máy có đường truy cập đến production.

## 4. Dependency, action và toolchain

Dependency bao gồm thư viện ứng dụng, thư viện gián tiếp, action/plugin của nền tảng CI, image container, base image, compiler, script cài đặt và công cụ build. Mỗi thành phần được tải hoặc thực thi đều mở rộng chuỗi cung ứng phần mềm.

Các kiểu tấn công thường gặp gồm dependency confusion, package giả mạo, chiếm quyền tài khoản nhà phát hành, typosquatting, phiên bản bị thay thế, script cài đặt độc hại và dependency bắc cầu có lỗ hổng. Một dependency có thể thay đổi hành vi trong lúc cài đặt hoặc chỉ kích hoạt mã độc trong môi trường build.

Để kiểm soát nguồn dependency:

- Duy trì lockfile và pin phiên bản cụ thể; sử dụng checksum hoặc cơ chế xác minh tính toàn vẹn do hệ sinh thái package hỗ trợ.
- Cấu hình registry đáng tin cậy, quy tắc namespace và thứ tự ưu tiên nguồn package để giảm nguy cơ dependency confusion.
- Pin action, plugin và image theo định danh bất biến phù hợp, chẳng hạn commit SHA hoặc digest. Không coi tag có thể thay đổi là bằng chứng nội dung không đổi.
- Quét lỗ hổng và license theo chính sách dự án; đánh giá cả dependency bắc cầu, mức độ khai thác thực tế và khả năng cập nhật.
- Tạo SBOM để ghi lại thành phần có trong artifact. SBOM cần gắn với đúng digest của artifact để người nhận biết nó mô tả bản build nào.
- Xem xét script cài đặt và mã thực thi từ dependency. Tránh tải script từ URL không được kiểm soát rồi thực thi trực tiếp; nếu cần tải, xác minh nguồn và tính toàn vẹn trước khi chạy.

Quét lỗ hổng không chứng minh dependency là an toàn tuyệt đối. Nó chỉ cung cấp một phần bằng chứng tại thời điểm quét. Tính toàn vẹn của nguồn tải, danh tính nhà phát hành, phiên bản, quy trình review và provenance vẫn cần được kiểm soát.

## 5. Secret, token và danh tính máy

Secret là thông tin xác thực cho phép một tiến trình hoặc người dùng thực hiện hành động được bảo vệ. Ví dụ gồm access token, deploy key, mật khẩu dịch vụ, cloud credential, khóa ký và webhook secret. Danh tính máy và quyền được gán cho danh tính đó cũng là tài sản: một token ngắn hạn nhưng có quyền quản trị rộng vẫn tạo ra rủi ro lớn.

Áp dụng các nguyên tắc sau:

- Lưu secret trong secret manager hoặc kho bí mật được nền tảng CI tích hợp. Không commit secret vào repository, Dockerfile, image, file cấu hình, log hoặc artifact.
- Cấp quyền theo từng job và từng môi trường. Job kiểm tra mã thường chỉ cần quyền đọc; job deploy mới cần quyền triển khai; job ký chỉ cần quyền sử dụng khóa ký.
- Ưu tiên danh tính liên kết và credential ngắn hạn, chẳng hạn OIDC để nhận quyền từ cloud provider. Ràng buộc issuer, audience, repository, branch, workflow và environment theo chính sách của nhà cung cấp.
- Không cấp secret production cho job xử lý mã từ fork hoặc pull request chưa được tin cậy. Nếu một job cần secret, hãy xác định rõ ai có thể kích hoạt job và mã nào được phép chạy trong job đó.
- Giới hạn thời gian sống, phạm vi tài nguyên và quyền của token. Thu hồi hoặc xoay vòng credential khi nghi ngờ bị lộ; kiểm tra log truy cập để tìm hành vi bất thường.
- Không dựa riêng vào chức năng che giá trị trong log. Masking có thể thất bại với biến đổi, mã hóa hoặc cách in khác; tránh ghi secret ra stdout, command line, debug trace, cache và file tạm.

Ví dụ, một job build không nên nhận credential có thể ghi vào registry phát hành nếu job chỉ cần biên dịch và chạy test. Job publish có thể được cấp token ghi trong thời gian ngắn, giới hạn ở đúng repository hoặc package. Job deploy production có thể nhận danh tính OIDC chỉ khi chạy từ workflow, nhánh và environment đã được bảo vệ.

## 6. Artifact, chữ ký và provenance

Artifact là đầu ra được tạo ra hoặc chuyển tiếp trong pipeline, chẳng hạn binary, package, container image, file cấu hình đóng gói, SBOM, chữ ký và manifest phát hành. Artifact là thứ cuối cùng có thể được đưa đến người dùng hoặc môi trường production; vì vậy, tính toàn vẹn và nguồn gốc của nó phải được chứng minh.

Một artifact đáng tin cậy cần trả lời được các câu hỏi:

- Artifact có digest nào? Digest có được tính và lưu cùng artifact không?
- Nó được tạo từ repository, commit và workflow phiên bản nào?
- Builder hoặc runner nào thực hiện build, dùng toolchain và dependency nào?
- Những kiểm tra nào đã chạy và kết quả có đáp ứng chính sách phát hành không?
- Artifact có chữ ký hoặc attestation hợp lệ không, và danh tính ký có được phép ký cho nguồn đó không?
- Artifact có bị thay thế giữa lúc build, lưu trữ, promote và deploy không?

Các biện pháp bảo vệ nên bao gồm:

1. Lưu artifact trong registry hoặc kho có kiểm soát quyền đọc/ghi, audit và chính sách retention rõ ràng.
2. Dùng digest bất biến để tham chiếu artifact giữa các giai đoạn. Tên tag như `stable` hoặc `latest` hữu ích cho người dùng nhưng không đủ để xác định nội dung chính xác.
3. Tạo chữ ký và provenance/attestation cho artifact. Bằng chứng nên liên kết digest với source commit, workflow, builder, dependency và kết quả kiểm tra.
4. Xác minh chữ ký, danh tính phát hành và các điều kiện provenance trước khi promote hoặc deploy. Chỉ kiểm tra rằng “có chữ ký” là chưa đủ; phải kiểm tra ai ký, ký cho digest nào và danh tính đó có được chính sách cho phép không.
5. Promote cùng một artifact đã kiểm tra qua các môi trường. Tránh build lại độc lập cho production vì đầu ra có thể khác với bản đã qua kiểm thử.
6. Lưu SBOM và báo cáo kiểm tra gắn với digest tương ứng; khi dependency có lỗ hổng mới, có thể xác định artifact nào bị ảnh hưởng.

Provenance là bằng chứng về cách artifact được tạo ra. Nó hỗ trợ xác minh chuỗi cung ứng, nhưng chất lượng bằng chứng phụ thuộc vào độ tin cậy của builder, hệ thống ký và chính sách xác minh. Nếu runner hoặc khóa ký đã bị chiếm quyền, attestation có thể phản ánh một quy trình bị xâm phạm; vì vậy cần bảo vệ cả nguồn tạo bằng chứng.

## 7. Cache, log và cấu hình triển khai

Cache giúp tăng tốc pipeline nhưng có thể trở thành kênh đầu độc. Nếu job không tin cậy có thể ghi cache mà job phát hành tin cậy đọc lại, dữ liệu do kẻ tấn công kiểm soát có thể ảnh hưởng kết quả build. Hãy tách namespace hoặc cache key theo repository, nhánh và mức độ tin cậy; giới hạn quyền ghi; không đưa secret vào cache; và không dùng cache như nguồn sự thật cho dependency hoặc artifact đã xác minh.

Log và báo cáo kiểm tra có thể chứa tên người dùng, đường dẫn nội bộ, dữ liệu đầu vào hoặc thông tin xác thực vô tình bị in ra. Cần giới hạn người đọc, quy định thời gian lưu, loại bỏ secret trước khi ghi và bảo vệ log khỏi bị sửa hoặc xóa bởi chính job đang được kiểm toán. Không bật debug trace rộng trong môi trường chứa credential nếu không có biện pháp kiểm soát tương ứng.

Cấu hình triển khai cũng là tài sản quan trọng: manifest, Helm chart, Terraform, policy, biến môi trường và cấu hình của từng environment quyết định phần mềm chạy ở đâu và với quyền gì. Bảo vệ chúng bằng review, kiểm soát thay đổi, kiểm tra policy và phân quyền theo môi trường. Không để quyền deploy vào production mặc định xuất hiện trong mọi job.

## 8. Ranh giới tin cậy trong chuỗi CI/CD

Ranh giới tin cậy xuất hiện mỗi khi dữ liệu hoặc quyền chuyển từ một miền kiểm soát sang miền khác. Việc một bước nằm trong cùng một workflow không có nghĩa nó có cùng mức độ tin cậy. Ví dụ, mã từ pull request bên ngoài và mã trên nhánh phát hành cần được xử lý như hai miền khác nhau.

```mermaid
flowchart LR
    PR["Pull request / mã chưa duyệt"] -->|Review và policy| SCM["Repository và workflow đã bảo vệ"]
    SCM -->|Job token giới hạn| CI["Bộ điều phối CI"]
    CI -->|Job được cách ly| RUN["Runner / workspace"]
    DEP["Registry dependency và toolchain"] -->|Pin và xác minh| RUN
    RUN -->|Artifact theo digest| REG["Artifact registry"]
    REG -->|Xác minh chữ ký và provenance| GATE["Security gate phát hành"]
    GATE -->|Approval và danh tính deploy| PROD["Môi trường triển khai"]
    RUN -.->|Log, SBOM, attestation| AUDIT["Kho bằng chứng kiểm toán"]
    GATE -.->|Kết quả gate| AUDIT
    PROD -.->|Kết quả triển khai| AUDIT
```

Ở mỗi mũi tên, cần xác định dữ liệu nào được chuyển, danh tính nào thực hiện, quyền nào được cấp, điều kiện nào phải thỏa mãn và bằng chứng nào được lưu. Một số câu hỏi thực tế:

- Khi pull request được tạo, workflow nào chạy và runner đó có được truy cập secret hoặc mạng nội bộ không?
- Ai có quyền thay đổi workflow, runner image, action dùng chung và policy phát hành?
- Dependency được tải từ registry nào, có khóa phiên bản và xác minh tính toàn vẹn không?
- Artifact được định danh bằng digest nào, ai có quyền ghi đè hoặc xóa nó?
- Trước khi deploy, hệ thống xác minh những thuộc tính nào của chữ ký và provenance?
- Ai phê duyệt production và có thể liên kết phê duyệt với commit, artifact digest và lần triển khai cụ thể không?

Ranh giới phải được thiết kế dựa trên khả năng của đối tượng ở phía ít tin cậy hơn. Không nên giả định rằng mã trong repository luôn an toàn, runner luôn sạch, dependency luôn đúng hoặc artifact luôn giữ nguyên sau khi build.

## 9. Một số kịch bản xâm phạm và cách ngăn chặn

| Kịch bản | Tài sản bị đe dọa | Kiểm soát trọng tâm |
|---|---|---|
| Pull request độc hại chạy lệnh để đọc token | Secret, runner, repository | Cách ly job từ fork, token chỉ đọc, không cấp secret cho mã chưa duyệt. |
| Workflow bị sửa để bỏ qua scan hoặc gửi dữ liệu ra ngoài | Định nghĩa pipeline, secret, artifact | Review workflow theo CODEOWNERS, quyền tối thiểu, kiểm soát thay đổi và audit. |
| Dependency hoặc action bị thay thế | Dependency, toolchain, artifact | Pin định danh bất biến, xác minh checksum/chữ ký, kiểm tra nguồn và cập nhật có review. |
| Runner bị chiếm quyền rồi tấn công job kế tiếp | Runner, secret, artifact | Runner dùng một lần, cách ly workspace, thu hồi token và tái tạo image. |
| Cache từ job không tin cậy được job phát hành sử dụng | Cache, dependency, artifact | Phân vùng cache theo mức độ tin cậy, giới hạn quyền ghi và xác minh đầu vào. |
| Artifact bị thay thế sau khi kiểm tra | Artifact, môi trường production | Tham chiếu bằng digest, registry có audit, chữ ký/provenance và xác minh trước deploy. |
| Credential triển khai bị dùng ngoài workflow hợp lệ | Danh tính, môi trường triển khai | OIDC ngắn hạn, ràng buộc subject/audience, quyền theo environment và phê duyệt. |

Các kiểm soát cần phối hợp. Ví dụ, pin dependency giúp ổn định đầu vào nhưng không bảo vệ được nếu runner bị xâm nhập và sửa binary sau build. Chữ ký artifact giúp phát hiện thay đổi, nhưng chỉ có ý nghĩa khi khóa ký và danh tính ký được bảo vệ. Hãy đánh giá cả chuỗi thay vì xem một công cụ riêng lẻ là giải pháp đầy đủ.

## 10. Đưa tài sản vào security gate và kiểm toán phát hành

Danh mục tài sản chỉ có giá trị khi được chuyển thành điều kiện kiểm soát có thể thực thi. Có thể tổ chức gate theo các giai đoạn sau:

| Giai đoạn | Kiểm tra và quyết định | Bằng chứng nên lưu |
|---|---|---|
| Trước khi merge | Review bắt buộc, kiểm tra quyền thay đổi workflow, secret scan, SAST và policy mã nguồn | Commit/PR, người review, trạng thái kiểm tra, ngoại lệ được phê duyệt. |
| Trước và trong build | Xác minh dependency, lockfile, action/image đã pin; runner đúng pool và cấu hình; quyền job đúng phạm vi | Phiên bản workflow, runner identity/image, danh sách dependency và kết quả scan. |
| Sau build | Tạo digest, SBOM, chữ ký và provenance; đánh giá test và lỗ hổng theo ngưỡng chính sách | Digest artifact, SBOM, attestation, chữ ký, báo cáo kiểm tra. |
| Trước deploy | Xác minh digest, chữ ký, danh tính ký, provenance, policy phát hành và approval của environment | Kết quả xác minh, người phê duyệt, danh tính deploy và mục tiêu triển khai. |
| Sau deploy | Ghi nhận trạng thái, phiên bản thực tế, thay đổi cấu hình và khả năng rollback | Thời điểm, actor, environment, digest đã triển khai, kết quả và liên kết sự cố nếu có. |

Security gate cần có kết quả rõ ràng: đạt, không đạt hoặc được miễn trừ theo một quy trình có người chịu trách nhiệm. Với điều kiện bảo vệ cốt lõi như xác minh chữ ký, digest và danh tính phát hành, mặc định nên từ chối triển khai khi không thể xác minh. Ngoại lệ phải có phạm vi, lý do, người phê duyệt và thời hạn; không biến cảnh báo tạm thời thành bỏ qua vĩnh viễn.

Một bản ghi kiểm toán đủ hữu ích thường liên kết được các dữ liệu sau:

- Repository, ref và commit nguồn.
- Phiên bản workflow hoặc template đã chạy, cùng danh tính người hoặc sự kiện kích hoạt.
- Danh tính runner, image thực thi và phạm vi quyền của job.
- Dependency/toolchain quan trọng hoặc tham chiếu đến SBOM.
- Artifact digest, chữ ký, provenance và kết quả xác minh.
- Kết quả security gate, ngoại lệ, người phê duyệt và environment đích.
- Thời điểm triển khai, danh tính thực hiện, phiên bản thực tế và kết quả cuối cùng.

Nhật ký cần được lưu ở nơi có quyền truy cập giới hạn và khả năng chống sửa đổi phù hợp. Người vận hành pipeline không nên có quyền âm thầm xóa bằng chứng về chính hành động của họ. Cần kiểm tra định kỳ rằng dữ liệu kiểm toán thực sự được tạo, truy vấn được và có thể liên kết từ commit đến artifact rồi đến lần deploy.

## 11. Checklist kiểm kê và bảo vệ tài sản

Khi đánh giá một pipeline hiện có, hãy đi qua checklist sau và lưu kết quả cùng chủ sở hữu của từng hạng mục:

- [ ] Đã liệt kê repository, nhánh/tag phát hành, workflow, script và template dùng chung.
- [ ] Thay đổi mã nguồn và workflow nhạy cảm có review, kiểm tra bắt buộc và quyền sửa được giới hạn.
- [ ] Job từ nguồn chưa tin cậy được cách ly, không nhận secret hoặc quyền ghi vượt nhu cầu.
- [ ] Runner được phân vùng theo mức độ tin cậy; workspace, token và trạng thái job được làm sạch hoặc hủy sau khi chạy.
- [ ] Dependency, action, image và toolchain có nguồn rõ ràng, phiên bản được pin và tính toàn vẹn được xác minh.
- [ ] Secret được lưu tập trung, giới hạn theo job/environment, ưu tiên credential ngắn hạn và có quy trình thu hồi.
- [ ] Artifact được lưu có kiểm soát, định danh bằng digest và gắn với SBOM, chữ ký hoặc provenance phù hợp.
- [ ] Pipeline xác minh artifact và nguồn gốc trước khi promote hoặc deploy; production có quyền và approval riêng.
- [ ] Cache, log, báo cáo và dữ liệu tạm không làm lộ secret hoặc cho phép job ít tin cậy đầu độc job phát hành.
- [ ] Bằng chứng từ source đến lần triển khai có thể truy vết, được bảo vệ và được kiểm tra định kỳ.

Nếu một hạng mục chưa được đáp ứng, hãy ghi rõ tài sản liên quan, đường tấn công có thể xảy ra, chủ sở hữu, biện pháp giảm thiểu và thời hạn xử lý. Ưu tiên xử lý các đường có thể biến mã chưa tin cậy thành quyền truy cập production, làm lộ credential có quyền cao hoặc thay thế artifact đã được phê duyệt.

## Kết luận

Bảo vệ pipeline CI/CD đòi hỏi quản lý đồng thời mã nguồn, workflow, runner, dependency, secret, artifact, môi trường triển khai và bằng chứng vận hành. Với mỗi tài sản, cần xác định chủ sở hữu, ranh giới tin cậy, quyền truy cập, cách xác minh tính toàn vẹn và bằng chứng kiểm toán. Khi các kiểm soát này được nối liền từ commit đến artifact digest và lần triển khai, tổ chức có thể giải thích được phần mềm đến từ đâu, được tạo ra trong điều kiện nào và vì sao được phép phát hành.
