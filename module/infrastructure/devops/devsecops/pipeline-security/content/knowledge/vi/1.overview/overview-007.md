# Nguyên tắc quyền tối thiểu và giảm phạm vi ảnh hưởng

Trong module `DEVSECOPS_PIPELINE_SECURITY`, bảo vệ pipeline CI/CD có nghĩa là kiểm soát quyền truy cập và ranh giới tin cậy xuyên suốt từ mã nguồn, định nghĩa workflow, runner, dependency, secret đến artifact và môi trường triển khai. Mỗi bước chỉ nên có quyền cần thiết để hoàn thành đúng nhiệm vụ, trong đúng phạm vi tài nguyên và trong khoảng thời gian ngắn nhất có thể. Khi một bước bị xâm nhập hoặc cấu hình sai, quyền của bước đó phải đủ hẹp để giới hạn thiệt hại.

Hai nguyên tắc này gắn chặt với nhau:

- **Quyền tối thiểu (least privilege):** một danh tính chỉ được phép thực hiện những hành động cần thiết trên những tài nguyên đã xác định. Mặc định từ chối; quyền được cấp rõ ràng, có điều kiện và có thời hạn.
- **Giảm phạm vi ảnh hưởng (blast-radius reduction):** giới hạn những hệ thống, dữ liệu, tài khoản và môi trường mà một sự cố có thể tác động. Tách biệt danh tính, job, runner, secret, artifact và môi trường để sự cố ở một vùng không tự động lan sang vùng khác.

Ví dụ, job chạy unit test từ một pull request chỉ cần đọc mã nguồn và chạy kiểm thử. Job đó không cần quyền phát hành package, truy cập secret production hay triển khai lên cụm production. Nếu mã kiểm thử bị thay đổi để đánh cắp token, một token chỉ có quyền đọc repository sẽ giới hạn đáng kể hậu quả.

## 1. Mô hình quyền trong pipeline

Quyền của một bước CI/CD nên được xác định theo năm câu hỏi:

1. **Ai?** Danh tính nào thực hiện hành động: người dùng, workflow, job, runner, service account hay workload identity?
2. **Làm gì?** Hành động nào được phép: đọc mã, tải dependency, tạo artifact, ký bản dựng, phát hành package hay triển khai?
3. **Trên tài nguyên nào?** Repository, branch, registry, artifact, namespace, cloud project hay môi trường cụ thể nào?
4. **Trong điều kiện nào?** Chỉ từ branch đã bảo vệ, workflow đã phê duyệt, tag phát hành hợp lệ, môi trường có approval hay nguồn sự kiện đáng tin cậy?
5. **Trong bao lâu?** Token tồn tại bao lâu, quyền được thu hồi khi nào và phiên làm việc có bị hủy sau khi job kết thúc không?

Không nên gộp các câu trả lời này thành một token dùng chung cho toàn bộ pipeline. Một workflow có thể chạy nhiều job với mức tin cậy khác nhau; mỗi job cần danh tính và quyền riêng. Ví dụ, job kiểm thử không được kế thừa quyền ghi registry chỉ vì job build phía sau cần quyền đó.

```mermaid
flowchart LR
    A[Pull request / mã nguồn] --> B[Kiểm tra và test<br/>quyền đọc]
    B --> C[Build từ branch tin cậy<br/>quyền tạo artifact]
    C --> D[Artifact bất biến<br/>digest + provenance]
    D --> E[Security gate và phê duyệt]
    E --> F[Deploy job<br/>danh tính ngắn hạn]
    F --> G[Môi trường đích]
    style A fill:#fff4e5,stroke:#b7791f,color:#332
    style B fill:#e8f1ff,stroke:#4776b8,color:#123
    style C fill:#e8f1ff,stroke:#4776b8,color:#123
    style D fill:#e9f7ef,stroke:#39845a,color:#132
    style E fill:#f4edff,stroke:#8060aa,color:#213
    style F fill:#fce8e8,stroke:#b65a5a,color:#321
    style G fill:#fce8e8,stroke:#b65a5a,color:#321
```

Sơ đồ thể hiện các ranh giới tin cậy cần được thực thi bằng quyền, danh tính và chính sách. Việc chia pipeline thành nhiều job chỉ có ý nghĩa khi quyền thực sự được tách; nếu mọi job đều dùng cùng một credential có quyền quản trị thì ranh giới trên sơ đồ không tạo ra bảo vệ thực tế.

## 2. Thiết kế quyền theo từng giai đoạn

| Giai đoạn | Quyền thường cần | Quyền nên tách hoặc từ chối |
|---|---|---|
| Nhận pull request và kiểm tra mã | Đọc repository, chạy test, đọc cấu hình cần thiết | Secret production, ghi branch bảo vệ, phát hành package, deploy |
| Kiểm tra dependency và bảo mật | Đọc manifest, lockfile, mã nguồn; gửi kết quả về hệ thống scan | Ghi source, quyền quản trị registry, credential deploy |
| Build | Đọc source và dependency; ghi vào vùng lưu artifact của lần chạy | Ghi trực tiếp production, quyền quản trị cloud, secret không liên quan |
| Ký và tạo provenance | Ký đúng artifact của lần build đã xác định | Ký artifact tùy ý, sửa source, thay đổi policy xác minh |
| Phát hành package | Ghi vào đúng package/namespace và phiên bản được phép | Ghi mọi package, xóa package, quản trị toàn registry |
| Triển khai | Truy cập đúng môi trường và tài nguyên đích | Quyền quản trị toàn tài khoản hoặc quyền dùng chung giữa dev và production |

Ma trận này là điểm bắt đầu. Quyền cụ thể còn phụ thuộc nền tảng CI, hệ thống quản lý mã nguồn, registry và cloud. Hãy kiểm tra quyền hiệu lực của token sau khi áp dụng cấu hình; tên quyền trong file workflow không đủ để chứng minh rằng quyền đã bị giới hạn đúng.

### Tách quyền ở cấp workflow và job

- Đặt quyền mặc định ở mức thấp nhất mà nền tảng hỗ trợ. Nếu workflow chỉ cần đọc mã nguồn, khai báo quyền đọc rõ ràng và không bật quyền ghi tổng quát.
- Cấp quyền bổ sung tại đúng job cần dùng. Ví dụ, chỉ job tạo attestation mới được quyền ghi attestation; chỉ job deploy mới được yêu cầu workload identity cho môi trường đích.
- Không truyền token của job trước sang job sau qua output, file artifact, cache hoặc biến môi trường. Job sau nên lấy danh tính riêng theo đúng chính sách của nó.
- Hạn chế quyền của `GITHUB_TOKEN` hoặc token tương đương theo repository, event, branch và hành động. Với nền tảng khác, áp dụng cùng nguyên tắc cho job token, project token và pipeline identity.
- Tách quyền đọc, ghi, xóa, quản trị và phê duyệt. Quyền ghi package không mặc nhiên cần quyền xóa package; quyền triển khai không mặc nhiên cần quyền sửa cấu hình IAM.

### Kiểm soát nguồn kích hoạt workflow

Mức tin cậy của workflow phụ thuộc vào sự kiện kích hoạt. Mã trong pull request, đặc biệt từ fork hoặc contributor chưa được tin cậy, phải được xem là đầu vào không tin cậy. Một thay đổi trong file workflow cũng có thể thay đổi cách token được sử dụng.

- Với pull request từ fork, không cấp secret và không cấp token ghi. Giữ quyền ở mức đọc tối thiểu, đồng thời giả định mã được kiểm thử có thể cố gửi dữ liệu ra ngoài.
- Yêu cầu review đối với thay đổi trong workflow, script build, script deploy, policy và file cấu hình quyền. Dùng cơ chế bảo vệ branch, CODEOWNERS hoặc quy trình tương đương để chỉ người có trách nhiệm mới phê duyệt các thay đổi nhạy cảm.
- Tránh mẫu workflow có quyền cao được kích hoạt bởi sự kiện pull request nhưng sau đó checkout và thực thi mã do pull request cung cấp. Với GitHub Actions, cần đặc biệt thận trọng khi dùng `pull_request_target`: event này chạy trong ngữ cảnh của repository đích và có thể có quyền hoặc secret cao hơn pull request thông thường.
- Chỉ cho phép job phát hành chạy từ branch hoặc tag đã bảo vệ. Kiểm tra cả repository, ref, event và workflow identity trong điều kiện cấp quyền, thay vì chỉ dựa vào tên branch hiển thị.
- Không ghép dữ liệu do người dùng kiểm soát trực tiếp vào biểu thức hoặc lệnh shell. Đưa dữ liệu vào input an toàn, kiểm tra định dạng và tránh thực thi nội dung đó như mã lệnh.

## 3. Giới hạn quyền và phạm vi của runner

Runner thực thi mã do pipeline lựa chọn, vì vậy runner là một ranh giới bảo mật quan trọng. Nếu một job không tin cậy có thể chiếm runner dùng chung, đọc thư mục làm việc của job khác hoặc lấy credential còn lưu trên máy, việc giới hạn token ở cấp workflow sẽ không đủ.

**Ưu tiên runner dùng một lần hoặc môi trường thực thi tạm thời.** Tạo runner cho job, xóa hoặc tái tạo sau khi job kết thúc. Nếu phải dùng runner tự quản lý, cần xóa workspace, tiến trình, credential, file tạm và trạng thái cache trước khi tái sử dụng; quy trình làm sạch phải được kiểm chứng và không chỉ dựa vào script có thể bị job vừa chạy sửa đổi.

Các biện pháp thực tế:

- Tách runner theo mức tin cậy: job từ fork hoặc pull request không tin cậy không chạy trên runner có quyền truy cập mạng nội bộ, máy chủ quản trị hay credential production.
- Tách nhóm runner theo repository, dự án hoặc môi trường khi cần. Không cho một repository ít tin cậy dùng chung runner với repository có quyền phát hành quan trọng.
- Không gắn Docker socket, host filesystem hoặc thiết bị đặc quyền vào job thông thường. Những quyền này có thể biến quyền trong container thành quyền kiểm soát host.
- Giới hạn network egress và ingress. Chỉ mở kết nối đến source, registry, dịch vụ scan và API cần thiết; theo dõi kết nối đến metadata endpoint, mạng quản trị và địa chỉ không mong đợi.
- Dùng image runner tối giản, được cập nhật và kiểm soát nguồn gốc. Cố định phiên bản công cụ quan trọng; loại bỏ compiler, package manager, credential helper và daemon không cần thiết.
- Không đặt cloud credential, SSH key hoặc registry token dài hạn trong image runner, user profile, biến máy hoặc thư mục dùng chung.
- Phân vùng cache theo repository, branch và mức tin cậy. Không cho job không tin cậy ghi cache mà job phát hành tin cậy sẽ sử dụng mà không xác minh. Cache là dữ liệu có thể bị đầu độc, không phải bằng chứng nguồn gốc.

Nếu chưa thể dùng runner tạm thời, hãy coi khả năng tồn dư giữa các job là rủi ro cần xử lý: giảm quyền của runner, tách pool, giới hạn truy cập mạng và đặt lịch tái tạo máy. Ghi nhận rõ ngoại lệ và chủ sở hữu chịu trách nhiệm.

## 4. Quản lý secret và danh tính ngắn hạn

Secret thường là đường tắt để vượt qua ranh giới giữa CI và production. Một secret có quyền rộng, tồn tại lâu và được đưa vào nhiều job sẽ làm tăng cả xác suất bị lộ lẫn phạm vi thiệt hại.

Áp dụng các nguyên tắc sau:

1. **Không cấp secret cho bước không cần secret.** Test, lint và kiểm tra pull request thường có thể chạy mà không cần credential triển khai hoặc phát hành.
2. **Giới hạn theo môi trường và tài nguyên.** Credential của staging chỉ được truy cập staging; token publish chỉ ghi được vào package cụ thể; service account deploy chỉ thao tác trên namespace hoặc project đã định.
3. **Ưu tiên credential ngắn hạn.** Dùng OIDC hoặc cơ chế workload identity để đổi danh tính của job thành token ngắn hạn. Ràng buộc trust policy theo issuer, audience, repository, branch, environment và workflow identity phù hợp. Không tin cậy mọi token phát ra từ cùng một tổ chức.
4. **Không để secret đi qua artifact hoặc log.** Tránh ghi biến môi trường, tham số xác thực và nội dung file credential ra console. Không đưa secret vào cache, file build, image container hoặc thông tin chẩn đoán.
5. **Kiểm soát việc hiển thị và kế thừa.** Masking log chỉ là lớp hỗ trợ; nó không ngăn mã độc gửi secret qua network hoặc biến đổi giá trị để né che giấu. Giới hạn nơi secret được inject và ai có thể sửa workflow sử dụng secret.
6. **Xoay vòng và thu hồi.** Có chủ sở hữu, thời hạn, nhật ký sử dụng và quy trình thu hồi khi nghi ngờ lộ. Credential dài hạn còn tồn tại phải có lý do, phạm vi hẹp và kế hoạch thay thế.

Ví dụ: thay vì lưu access key cloud trong repository secret rồi cấp cho toàn bộ workflow, cấu hình cloud chỉ tin cậy identity của deploy job trên branch đã bảo vệ và environment `production`. Job test không thỏa điều kiện nên không thể đổi OIDC token thành quyền truy cập production, kể cả khi nó biết endpoint của cloud provider.

## 5. Bảo vệ dependency, action và công cụ build

Dependency và action bên thứ ba chạy trong cùng môi trường với pipeline. Một package bị chiếm quyền hoặc một action độc hại có thể đọc token và secret mà job đang giữ.

- Khóa phiên bản dependency bằng lockfile và kiểm tra lockfile trong review. Với action, plugin và image container quan trọng, ưu tiên tham chiếu bất biến như commit SHA hoặc digest thay vì tag có thể thay đổi.
- Chỉ dùng nguồn package và action đã được phê duyệt. Có thể dùng registry proxy, allowlist namespace và quy trình duyệt package mới để giảm khả năng tải nhầm dependency giả mạo.
- Quét lỗ hổng, license và dependency bất thường; xác định mức nghiêm trọng, khả năng khai thác và mức độ phơi nhiễm của thành phần. Thiết lập security gate theo chính sách có chủ sở hữu, thời hạn xử lý và ngoại lệ được ghi nhận.
- Hạn chế script cài đặt và hook tự động. Một lệnh cài dependency có thể thực thi mã; chạy nó trong job không có secret và quyền ghi nhạy cảm.
- Tách credential tải dependency riêng tư khỏi credential publish. Credential đọc registry chỉ được đọc namespace cần thiết và chỉ xuất hiện trong bước tải package.
- Theo dõi thay đổi đột ngột về phiên bản, nguồn tải, checksum và hành vi của dependency. Khi có dấu hiệu bị xâm nhập, có thể chặn phiên bản hoặc nguồn cụ thể mà không cần cấp quyền quản trị toàn registry cho pipeline.

## 6. Bảo vệ artifact và chứng minh nguồn gốc bản dựng

Artifact là vật mang kết quả từ build sang release và deploy. Nếu pipeline chỉ kiểm tra source nhưng không kiểm tra artifact thực tế được triển khai, kẻ tấn công có thể thay thế artifact sau bước kiểm thử.

Một quy trình đáng tin cậy cần:

- Tạo artifact một lần từ source revision đã xác định, dependency đã khóa và môi trường build được kiểm soát. Ghi lại commit, workflow, builder, thời điểm, dependency và tham số build cần thiết.
- Tính digest (ví dụ SHA-256) và dùng digest để nhận diện artifact xuyên suốt các bước. Tên file hoặc tag có thể bị tái sử dụng nên không đủ để chứng minh artifact không đổi.
- Tạo provenance hoặc attestation được ký, liên kết digest của artifact với source revision và danh tính builder. Chữ ký chỉ có giá trị khi danh tính ký và chính sách tin cậy được kiểm tra.
- Lưu artifact trong kho có kiểm soát truy cập, tính bất biến hoặc cơ chế chống ghi đè. Ghi nhật ký ai tạo, tải, thay thế, xóa và phát hành artifact.
- Xác minh provenance, chữ ký, digest, repository, branch, workflow và builder trước khi deploy. Chính sách xác minh phải từ chối artifact không có nguồn gốc phù hợp hoặc được tạo bởi workflow ngoài danh sách tin cậy.
- Promote cùng một artifact đã kiểm thử từ dev sang staging rồi production. Không build lại riêng cho production nếu việc build lại làm thay đổi nội dung mà không có bước kiểm chứng tương ứng.

SBOM giúp mô tả thành phần của artifact và hỗ trợ đánh giá ảnh hưởng khi dependency có lỗ hổng. SBOM không thay thế provenance: SBOM trả lời artifact chứa gì, còn provenance giúp trả lời artifact được tạo ra như thế nào và bởi ai. Cả hai cần được liên kết với đúng digest.

## 7. Tách biệt và kiểm toán bước triển khai

Deploy là bước có khả năng thay đổi hệ thống đang phục vụ người dùng. Vì vậy, quyền triển khai production cần được cấp riêng, có điều kiện và có thể kiểm toán.

- Dùng environment hoặc cơ chế tương đương để đặt quy tắc bảo vệ: branch/tag được phép, reviewer bắt buộc, cửa sổ triển khai và điều kiện phê duyệt.
- Dùng danh tính riêng cho từng môi trường. Deploy staging không có quyền deploy production; deploy một service không có quyền sửa toàn bộ cluster hoặc cloud account.
- Chỉ job deploy được yêu cầu token truy cập môi trường đích. Cấp token ngay trước thao tác, giới hạn audience và resource, rồi để token hết hạn hoặc thu hồi khi job kết thúc.
- Xác minh digest và provenance của artifact ngay trước khi triển khai. Không chỉ dựa vào việc job build trước đó đã thành công.
- Ghi lại người phê duyệt, workflow run, commit, digest artifact, danh tính deploy, môi trường đích, kết quả và thời điểm. Log phải đủ để truy vết nhưng không chứa secret.
- Có cơ chế rollback dựa trên artifact đã biết và đã xác minh. Rollback cũng phải dùng danh tính có phạm vi phù hợp và được ghi nhận.
- Với thay đổi có rủi ro cao, dùng canary, progressive delivery hoặc health gate để giảm phạm vi tác động nếu bản phát hành có lỗi.

Phê duyệt thủ công không thay thế kiểm soát kỹ thuật. Người phê duyệt cần thấy được thay đổi nào sẽ được phát hành, artifact digest nào sẽ được deploy và kết quả security gate ra sao. Nếu nội dung có thể bị thay đổi sau khi phê duyệt, approval không còn ràng buộc với thứ thực sự được triển khai.

## 8. Ví dụ: phân quyền theo job trong GitHub Actions

Đoạn workflow sau minh họa cách tách job kiểm thử, build và deploy. Đây là khung tham khảo: cần thay các placeholder commit SHA bằng SHA đầy đủ của action đã được kiểm tra, điều chỉnh đường dẫn artifact và xác minh provenance theo công cụ của tổ chức.

```yaml
name: pipeline

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

# Quyền mặc định chỉ đọc source.
permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/test.sh

  build:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/build.sh
      - uses: actions/attest-build-provenance@<FULL_COMMIT_SHA>
        with:
          subject-path: dist/**
      - uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: release-bundle
          path: dist/

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: build
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      actions: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: release-bundle
          path: dist/
      - name: Verify artifact provenance and digest
        run: ./ci/verify-provenance.sh dist/
      - name: Deploy with federated identity
        run: ./ci/deploy.sh dist/
```

Điểm cần chú ý:

- Pull request chỉ chạy job `test`, job này chỉ đọc source và không nhận secret phát hành.
- `build` chỉ chạy sau khi push lên `main`; quyền `id-token` và `attestations` chỉ xuất hiện ở job tạo provenance.
- `deploy` chỉ chạy sau build, gắn với environment `production` và dùng danh tính liên kết qua OIDC. Cấu hình bảo vệ environment phải yêu cầu approval và giới hạn branch phù hợp.
- Job deploy tải artifact đã tạo, xác minh nguồn gốc và digest rồi mới triển khai. Script xác minh phải kiểm tra policy tin cậy thực tế, không chỉ kiểm tra rằng có file attestation.
- Các action phải được pin vào commit SHA đầy đủ. Placeholder trong ví dụ không phải giá trị hợp lệ để đưa thẳng vào production.

Ví dụ này chưa tự cấu hình toàn bộ trust policy của cloud, runner, network egress, secret store hay bảo vệ branch. Những lớp đó phải được thiết lập ở nền tảng tương ứng và được kiểm tra cùng workflow.

## 9. Những cấu hình làm tăng phạm vi ảnh hưởng

Các dấu hiệu sau thường cho thấy quyền đang rộng hơn mức cần thiết:

| Dấu hiệu | Rủi ro | Hướng xử lý |
|---|---|---|
| Một token quản trị được dùng ở mọi job | Mã độc ở bất kỳ job nào cũng có thể chiếm quyền toàn pipeline | Tạo danh tính riêng, token ngắn hạn và quyền theo job |
| Pull request có thể đọc secret hoặc dùng runner nội bộ | Mã không tin cậy có đường truy cập hệ thống nội bộ | Tách event, runner và quyền; không cấp secret cho PR không tin cậy |
| Action hoặc image dùng tag có thể thay đổi | Nội dung thực thi có thể đổi mà không qua review | Pin commit SHA hoặc digest, cập nhật qua quy trình review |
| Runner tồn tại lâu và dùng chung workspace | Credential, process hoặc file có thể tồn dư giữa job | Dùng runner tạm thời, cô lập pool và làm sạch có kiểm chứng |
| Cache dùng chung giữa job tin cậy và không tin cậy | Cache poisoning có thể làm thay đổi đầu vào build | Phân vùng cache và xác minh dữ liệu trước khi sử dụng |
| Artifact được tải theo tên mà không xác minh digest | Có thể triển khai nhầm hoặc artifact bị thay thế | Ràng buộc bằng digest, provenance và kho bất biến |
| Build lại ở mỗi môi trường | Nội dung phát hành có thể khác nội dung đã kiểm thử | Build một lần, promote cùng artifact đã xác minh |
| Deploy dùng credential dài hạn có quyền quản trị rộng | Secret bị lộ có thể ảnh hưởng nhiều tài nguyên | OIDC/workload identity, scope theo môi trường và resource |
| Approval không gắn với artifact cụ thể | Nội dung triển khai có thể khác nội dung đã duyệt | Hiển thị commit và digest, xác minh lại trước deploy |

Khi xử lý một dấu hiệu, cần kiểm tra cả quyền hiệu lực và đường đi của dữ liệu. Ví dụ, thu hẹp token nhưng vẫn để job ghi cache mà deploy job tin cậy sử dụng có thể giữ nguyên đường tấn công. Tương tự, runner tạm thời vẫn có thể bị khai thác trong thời gian job chạy nếu nó có network access và secret quá rộng.

## 10. Quy trình triển khai nguyên tắc

Có thể áp dụng theo trình tự sau để thay đổi có kiểm soát:

1. **Lập bản đồ danh tính và tài nguyên.** Liệt kê workflow, event, job, runner, token, secret, registry, artifact store và môi trường đích. Ghi rõ chủ sở hữu và quyền hiện tại.
2. **Phân loại mức tin cậy.** Tách mã từ fork, branch chưa bảo vệ, branch đã bảo vệ, tag phát hành và job production. Xác định dữ liệu hoặc hệ thống nào mỗi nhóm được phép tiếp cận.
3. **Thu hẹp quyền mặc định.** Tắt quyền ghi không cần thiết, loại bỏ credential dùng chung, chuyển quyền về đúng job và đúng resource. Kiểm tra các quyền ngầm định của nền tảng.
4. **Tách runner và credential.** Cô lập job không tin cậy, dùng runner tạm thời khi có thể, chuyển credential dài hạn sang workload identity và giới hạn trust condition.
5. **Bảo vệ đầu vào và đầu ra.** Pin action/dependency, kiểm soát cache, tạo digest và provenance, lưu artifact bất biến.
6. **Đặt security gate và điều kiện deploy.** Quy định kết quả scan nào chặn phát hành, cách xử lý ngoại lệ, ai được duyệt và artifact nào được triển khai.
7. **Kiểm thử đường tấn công.** Thử một pull request không tin cậy, một job không có quyền ghi, một artifact sai digest và một identity không đúng branch/environment. Mỗi tình huống phải bị từ chối ở đúng ranh giới.
8. **Theo dõi và rà soát định kỳ.** Đối chiếu quyền đã cấp với quyền thực tế được dùng, rà soát token chưa hết hạn, runner cũ, action chưa pin và ngoại lệ đã quá hạn.

Nên bắt đầu từ những quyền có thể gây thiệt hại lớn nhất: quyền truy cập production, quyền ghi registry, quyền ký artifact và quyền quản trị runner. Sau đó mở rộng sang các job còn lại. Mỗi thay đổi cần có cách kiểm tra rõ ràng để tránh vô tình làm pipeline mất khả năng hoạt động hoặc để lại quyền thừa.

## 11. Kiểm chứng và câu hỏi tự đánh giá

Một thiết kế đạt yêu cầu khi có thể trả lời bằng bằng chứng, không chỉ bằng tuyên bố cấu hình:

- Job kiểm thử từ pull request có thể đọc secret production hoặc ghi vào registry không? Bằng chứng từ quyền hiệu lực và một lần chạy thử là gì?
- Token của từng job có giới hạn theo repository, branch, environment, audience và thời hạn không?
- Một job bị chiếm quyền có thể đọc workspace, credential hoặc cache của job khác không?
- Action, image và dependency quan trọng có được cố định vào phiên bản bất biến và cập nhật qua review không?
- Artifact deploy có digest và provenance liên kết với source revision, workflow và builder đáng tin cậy không?
- Deploy job có kiểm tra lại artifact, yêu cầu phê duyệt và dùng danh tính riêng của môi trường đích không?
- Log có ghi đủ actor, workflow run, commit, digest, approval và kết quả deploy mà không để lộ secret không?
- Ngoại lệ về quyền có chủ sở hữu, lý do, phạm vi, thời hạn và ngày rà soát lại không?

Có thể theo dõi hiệu quả qua các chỉ số như tỷ lệ workflow dùng quyền mặc định tối thiểu, tỷ lệ action được pin bằng SHA, tỷ lệ artifact phát hành có provenance hợp lệ, số credential dài hạn còn tồn tại, số runner dùng chung giữa các mức tin cậy và thời gian thu hồi token khi có sự cố. Chỉ số cần gắn với mục tiêu cải thiện; không nên coi số lượng security gate hoặc số cảnh báo được tạo ra là bằng chứng tự thân về mức an toàn.

Khi phát hiện credential hoặc runner bị xâm nhập, cô lập job/runner, thu hồi danh tính và token liên quan, chặn artifact hoặc phiên bản bị nghi ngờ, rồi truy vết theo workflow run, digest, provenance và log triển khai. Sau khắc phục, cập nhật trust policy và kiểm thử lại ranh giới đã bị vượt qua. Mục tiêu là bảo đảm một sự cố ở một bước không tự động trở thành quyền kiểm soát toàn bộ pipeline và môi trường production.
