# Bảo mật pipeline CI/CD là gì và vì sao cần bảo vệ riêng

Pipeline CI/CD tự động biến thay đổi trong mã nguồn thành phần mềm được kiểm thử, đóng gói và triển khai. Vì pipeline có thể đọc mã riêng tư, tải dependency, sử dụng thông tin xác thực, tạo artifact và thay đổi môi trường chạy thật, bản thân pipeline là một phần quan trọng của bề mặt tấn công. Kẻ tấn công chiếm được pipeline có thể làm sai lệch kết quả kiểm thử, đánh cắp bí mật, thay thế gói phát hành hoặc triển khai mã độc dù mã nguồn ứng dụng vẫn vượt qua các bước kiểm tra thông thường.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, bảo mật pipeline bao phủ toàn bộ chuỗi từ kho mã và định nghĩa workflow đến bộ chạy (runner), dependency, secret, artifact phát hành và thao tác triển khai. Mục tiêu là thiết lập ranh giới tin cậy rõ ràng, cấp quyền tối thiểu, chứng minh artifact được tạo từ nguồn và quy trình được phép, áp dụng security gate có thể kiểm chứng, đồng thời lưu dấu vết đầy đủ cho mỗi lần phát hành.

## 1. Pipeline CI/CD là gì?

CI (Continuous Integration) tự động tích hợp thay đổi mã nguồn và thực hiện các bước như biên dịch, kiểm thử, phân tích mã, kiểm tra dependency và đóng gói. CD (Continuous Delivery hoặc Continuous Deployment) đưa kết quả đã được kiểm chứng đến môi trường thử nghiệm hoặc sản xuất. Pipeline là tập hợp workflow, job, step, runner, tài khoản dịch vụ, chính sách và kết nối mà hệ thống CI/CD sử dụng để thực hiện chuỗi công việc đó.

Một pipeline điển hình có thể gồm:

1. Nhận sự kiện từ push, pull request, tag hoặc thao tác phát hành.
2. Lấy mã nguồn và cấu hình tại một revision xác định.
3. Cài đặt dependency, biên dịch và chạy kiểm thử.
4. Thực hiện các kiểm tra bảo mật và chính sách.
5. Tạo artifact, SBOM và thông tin nguồn gốc bản dựng.
6. Đưa artifact vào registry hoặc kho phát hành.
7. Xác minh điều kiện phát hành, cấp danh tính triển khai và triển khai đến môi trường đích.
8. Ghi nhận kết quả, người phê duyệt, phiên bản đã triển khai và khả năng rollback.

Pipeline không chỉ là một tệp YAML. Nó còn gồm quyền của tài khoản chạy workflow, mã của action hoặc plugin, máy chạy job, cache, registry, secret store, network route và quyền trên môi trường đích. Bảo mật chỉ một phần, chẳng hạn bật quét lỗ hổng cho mã nguồn, sẽ để lại các đường tấn công khác.

## 2. Vì sao pipeline cần được bảo vệ riêng?

**Pipeline có quyền thực thi và quyền truy cập đáng kể.** Runner thường thực thi lệnh shell, script build và công cụ do dự án hoặc dependency cung cấp. Một job có thể được cấp token đọc repository, ghi package, tạo release hoặc triển khai. Nếu mã không đáng tin cậy chạy trong job có quyền rộng, kẻ tấn công có thể sử dụng chính quyền hợp lệ của hệ thống CI/CD.

**Pipeline là đường đi từ thay đổi đến môi trường thật.** Một thay đổi độc hại trong workflow, action, script build hoặc dependency có thể tác động đến nhiều bản phát hành. Hệ thống triển khai tự động làm tăng tốc độ phát hành, nhưng cũng có thể tự động hóa việc phát tán một artifact đã bị can thiệp.

**Nguồn đầu vào có mức độ tin cậy khác nhau.** Pull request từ fork, contributor mới, branch được bảo vệ, action bên thứ ba, package từ registry công cộng và artifact nội bộ không thể được xem là cùng một mức tin cậy. Nếu pipeline không phân biệt chúng, một đầu vào không đáng tin có thể tiếp cận secret hoặc quyền triển khai.

**Một lần xâm nhập có thể ảnh hưởng nhiều hệ thống.** Runner dùng chung, credential dài hạn hoặc token có quyền trên nhiều repository tạo ra phạm vi ảnh hưởng lớn. Kẻ tấn công có thể di chuyển từ một job sang registry, kho artifact hoặc môi trường triển khai khác.

Ví dụ, một pull request sửa workflow để chạy script do người gửi kiểm soát. Nếu workflow cấp token ghi repository và đưa secret vào môi trường của job, script có thể lấy token hoặc secret. Với các quyền đó, kẻ tấn công có thể thay đổi workflow, phát hành package hoặc làm sai lệch artifact. Vì vậy, kiểm tra bảo mật ứng dụng cần đi cùng kiểm soát sự kiện kích hoạt, quyền job, runner, danh tính và quá trình phát hành.

## 3. Nhận diện ranh giới tin cậy

Ranh giới tin cậy là điểm dữ liệu, mã hoặc quyền đi từ một thành phần có mức độ tin cậy này sang thành phần khác. Mỗi lần vượt ranh giới cần có kiểm soát xác thực, kiểm tra tính toàn vẹn và giới hạn quyền phù hợp.

~~~mermaid
flowchart LR
    A["Developer / Pull request"] --> B["Source repository<br/>Branch và workflow policy"]
    B --> C["CI/CD control plane<br/>Event và job permissions"]
    C --> D["Isolated runner<br/>Build và test"]
    E["Dependency registry"] --> D
    D --> F["Artifact registry<br/>Digest và attestation"]
    F --> G["Release policy gate"]
    G --> H["Deployment identity"]
    H --> I["Environment<br/>Staging / Production"]
    C --> J["Audit log"]
    D --> J
    G --> J
    H --> J
~~~

Các ranh giới quan trọng gồm:

- **Người đóng góp đến kho mã:** ai được tạo branch, sửa workflow, phê duyệt và merge? Pull request từ fork có thể chứa mã hoặc cấu hình chưa được tin cậy.
- **Kho mã đến control plane:** sự kiện nào được phép kích hoạt workflow? Workflow nào được phép chạy khi có pull request, tag hoặc release?
- **Control plane đến runner:** job được cấp token, secret, quyền hệ điều hành và network nào? Runner có bị job trước để lại dữ liệu hay credential không?
- **Runner đến nguồn dependency:** dependency và action đến từ đâu, có phiên bản cố định và kiểm tra tính toàn vẹn không?
- **Runner đến kho artifact:** artifact có digest ổn định, quyền ghi giới hạn và thông tin nguồn gốc không?
- **Release gate đến môi trường đích:** ai hoặc workload identity nào được triển khai? Artifact có đúng là artifact đã qua kiểm tra không?

Với mỗi ranh giới, cần trả lời ba câu hỏi: đầu vào đến từ ai hoặc hệ thống nào; quyền nào được phép đi qua; và bằng chứng nào xác nhận đầu vào hoặc hành động hợp lệ.

## 4. Những thành phần cần bảo vệ

| Thành phần | Rủi ro thường gặp | Kiểm soát nên có |
|---|---|---|
| Kho mã và nhánh | Thay đổi workflow hoặc script build trái phép; merge mã chưa được xem xét | Branch protection, review bắt buộc, CODEOWNERS cho workflow và script nhạy cảm, hạn chế quyền bypass |
| Sự kiện và workflow | Pull request không đáng tin chạy trong ngữ cảnh có secret hoặc token ghi | Tách luồng kiểm tra mã không tin cậy khỏi luồng phát hành; quyền token theo job; rà soát điều kiện trigger |
| Action và plugin | Action bị thay đổi hoặc bị chiếm quyền; phụ thuộc vào tag có thể di chuyển | Pin action bên thứ ba bằng commit SHA đầy đủ, kiểm tra nguồn và phiên bản, giới hạn action được phép |
| Runner | Job độc hại đọc dữ liệu còn sót lại, lấy credential hoặc truy cập hệ thống nội bộ | Runner dùng một lần hoặc môi trường sạch cho mỗi job, cô lập workload, vá hệ điều hành, giới hạn network và quyền hệ thống |
| Dependency | Package giả mạo, phiên bản bị thay thế, dependency dễ tổn thương | Lockfile, checksum, registry đáng tin, dependency review, quét lỗ hổng và kiểm soát nguồn package |
| Secret và danh tính | Lộ token dài hạn, dùng chung credential, quyền vượt nhu cầu | Secret scope hẹp, credential ngắn hạn, OIDC hoặc workload identity, xoay vòng và thu hồi |
| Artifact | Thay thế gói sau khi build, không biết artifact đến từ commit nào | Digest bất biến, quyền ghi/đọc tách biệt, SBOM, chữ ký và provenance được xác minh |
| Triển khai | Deploy nhầm artifact hoặc sai môi trường; không xác định được người thực hiện | Environment protection, phê duyệt khi cần, danh tính riêng cho deploy, policy gate và audit log |

### 4.1. Bảo vệ kho mã và định nghĩa workflow

Workflow là mã có khả năng thực thi. Người có thể sửa workflow thường có thể thay đổi cách kiểm thử, cách lấy secret, nơi tải dependency hoặc nơi gửi artifact. Vì vậy, các tệp workflow, script build, Dockerfile, manifest triển khai và cấu hình runner cần được xem là tài sản nhạy cảm.

Áp dụng branch protection cho nhánh phát hành; yêu cầu review độc lập đối với thay đổi workflow và cấu hình bảo mật; dùng CODEOWNERS để chuyển các thay đổi nhạy cảm đến đúng người chịu trách nhiệm. Giới hạn quyền quản trị và quyền bỏ qua quy tắc bảo vệ. Với tag phát hành, kiểm soát ai có thể tạo, sửa hoặc xóa tag theo khả năng của nền tảng.

Phải phân biệt rõ workflow xử lý mã chưa tin cậy với workflow phát hành. Pull request từ fork thường không nên nhận secret hoặc token có quyền ghi. Trên GitHub Actions, cần đặc biệt thận trọng với sự kiện **pull_request_target**: sự kiện này chạy trong ngữ cảnh của repository đích; nếu workflow sau đó checkout và thực thi mã từ pull request, mã chưa tin cậy có thể chạy trong môi trường có quyền cao. Không chạy script hoặc binary từ pull request trong job giữ secret hay token đặc quyền.

Không ghép trực tiếp dữ liệu do người dùng kiểm soát vào câu lệnh shell. Hãy truyền dữ liệu qua input đã kiểm tra hoặc biến môi trường theo cách an toàn, kiểm tra định dạng và tránh để dữ liệu đó trở thành một phần của cú pháp lệnh.

### 4.2. Cô lập và giảm quyền của runner

Runner là nơi mã được thực thi, nên cần giả định rằng bất kỳ job nào chạy mã chưa tin cậy đều có thể cố đọc file, tiến trình, biến môi trường và kết nối mạng mà job đó truy cập được.

- Ưu tiên runner ephemeral: tạo runner cho job rồi hủy hoặc tái tạo từ image sạch sau khi job kết thúc.
- Không dùng chung runner có trạng thái giữa pull request công khai và job phát hành có secret.
- Với self-hosted runner, tách nhóm theo mức độ tin cậy, repository và môi trường; không cấp quyền truy cập mạng nội bộ rộng nếu job không cần.
- Tránh chạy job bằng tài khoản quản trị, bật chế độ privileged hoặc mount Docker socket nếu không có nhu cầu đã được đánh giá.
- Xóa workspace, cache và dữ liệu tạm có thể chứa credential; cập nhật runner và công cụ build thường xuyên.
- Giới hạn outbound network đến các registry, dịch vụ và endpoint cần thiết khi kiến trúc cho phép.

Runner dùng chung lâu dài làm tăng nguy cơ dữ liệu tồn dư và tấn công ngang giữa các job. Nếu chưa thể chuyển sang runner dùng một lần, cần tách nhóm runner, làm sạch có kiểm chứng, hạn chế quyền hệ điều hành và không chạy workload không tin cậy trên cùng nhóm với workload phát hành.

### 4.3. Quản lý dependency và action

Mỗi dependency hoặc action được tải vào pipeline đều có thể ảnh hưởng đến kết quả build. Lockfile giúp cố định phiên bản package, nhưng vẫn cần xác minh nguồn và tính toàn vẹn của package. Với action bên thứ ba, pin theo commit SHA đầy đủ giúp tránh việc tag như v4 bị thay đổi để trỏ sang nội dung khác. SHA cần được xem xét và cập nhật có chủ đích khi nâng phiên bản.

Sử dụng registry được phê duyệt, kiểm tra checksum hoặc chữ ký khi hệ sinh thái hỗ trợ, rà soát dependency mới và quét lỗ hổng theo chính sách. Có thể dùng dependency review để phát hiện package mới hoặc phiên bản rủi ro ngay trong pull request. Việc pin phiên bản không thay thế việc cập nhật bảo mật: nhóm vẫn cần quy trình đánh giá và nâng cấp các SHA hoặc phiên bản đã pin.

### 4.4. Bảo vệ secret và danh tính

Secret bao gồm access token, khóa ký, mật khẩu, certificate và thông tin kết nối đến hệ thống khác. Không đưa secret vào repository, image, artifact, log hoặc tham số dòng lệnh có thể bị ghi lại. Cơ chế che secret trong log chỉ là lớp giảm rò rỉ vô tình; nó không ngăn mã độc đọc và gửi secret ra ngoài.

Áp dụng nguyên tắc:

- Chỉ cấp secret cho job thực sự cần, tại đúng repository và đúng environment.
- Không cấp secret cho workflow chạy mã từ fork hoặc nguồn chưa được tin cậy.
- Dùng credential ngắn hạn và định danh workload khi có thể. OIDC federation cho phép CI/CD đổi token định danh lấy quyền tạm thời từ cloud provider hoặc dịch vụ đích, tránh lưu khóa cloud dài hạn trong repository.
- Tách danh tính đọc source, ghi artifact và triển khai. Không dùng một token toàn quyền cho mọi job.
- Xoay vòng và thu hồi credential khi nghi ngờ bị lộ; kiểm tra log truy cập của hệ thống nhận credential.

Quyền ghi OIDC hoặc quyền lấy token cũng là quyền nhạy cảm. Chỉ cấp cho job deploy đã được giới hạn theo repository, branch, workflow và environment; phía dịch vụ nhận token phải xác minh các claim phù hợp trước khi cấp quyền.

## 5. Chứng minh nguồn gốc bản dựng và bảo vệ artifact

Một artifact an toàn cần có bằng chứng trả lời được: artifact nào được triển khai; được tạo từ repository và commit nào; workflow và builder nào tạo ra nó; dependency hoặc vật liệu đầu vào nào đã tham gia; và quá trình tạo có đáp ứng chính sách hay không.

**Build provenance** là dữ liệu mô tả nguồn gốc và quá trình tạo artifact. Tùy nền tảng, provenance có thể được biểu diễn bằng SLSA provenance hoặc một dạng attestation tương thích với in-toto. Một bản provenance hữu ích thường ghi nhận:

- Repository và revision nguồn, thường là commit SHA bất biến.
- Danh tính builder và workflow, bao gồm revision của định nghĩa workflow.
- Tham số build và các vật liệu đầu vào quan trọng, chẳng hạn dependency hoặc image nền.
- Digest của artifact đầu ra.
- Thông tin định danh và chữ ký của bên tạo attestation.

Provenance cần được gắn với digest của artifact. Nếu chỉ ghi tên file hoặc tag có thể thay đổi, bên triển khai không thể chắc chắn mình đang xác minh đúng nội dung. Hệ thống phát hành nên ký attestation bằng danh tính builder đáng tin cậy và lưu artifact cùng bằng chứng trong kho có kiểm soát truy cập.

**SBOM (Software Bill of Materials)** liệt kê thành phần phần mềm có trong sản phẩm, chẳng hạn package và phiên bản. SBOM hỗ trợ kiểm kê và đánh giá ảnh hưởng khi có lỗ hổng trong dependency. SBOM và provenance bổ sung cho nhau: SBOM mô tả sản phẩm chứa gì; provenance mô tả sản phẩm được tạo ra như thế nào và từ đâu.

Trước khi triển khai, release gate nên xác minh:

1. Chữ ký hoặc attestation hợp lệ và được tạo bởi danh tính builder được tin cậy.
2. Digest nhận được trùng với digest đã được kiểm tra và phê duyệt.
3. Repository, commit, workflow, branch hoặc tag đáp ứng chính sách phát hành.
4. Provenance có đủ thông tin bắt buộc và không chỉ ra builder hoặc nguồn ngoài danh sách cho phép.
5. SBOM và kết quả kiểm tra bảo mật đáp ứng ngưỡng của sản phẩm.

Nên build một lần rồi promote cùng một digest qua staging và production. Nếu mỗi môi trường tự build lại, hai artifact có thể khác nhau dù cùng tên phiên bản; khi đó kết quả kiểm tra ở staging không còn chứng minh được nội dung đã triển khai production. SLSA là một khung thực hành và mức độ bảo đảm cho chuỗi cung ứng phần mềm; việc tạo provenance tự nó không bảo đảm an toàn nếu danh tính builder, nguồn đầu vào hoặc bước xác minh không đáng tin.

## 6. Security gate trong pipeline

Security gate là điểm kiểm soát quyết định một thay đổi, bản build hoặc lần triển khai có được đi tiếp hay không. Gate cần có chủ sở hữu, tiêu chí đo được, hành động khi thất bại và quy trình ngoại lệ rõ ràng.

| Giai đoạn | Kiểm tra tiêu biểu | Điều kiện cho phép đi tiếp |
|---|---|---|
| Pull request | Secret scanning, SAST, dependency review, kiểm tra workflow và policy | Không có vi phạm chặn; thay đổi nhạy cảm đã được review |
| Build | Kiểm tra cấu hình build, dependency, container, IaC và quyền runner | Build chạy trong môi trường được phép; kết quả quét đáp ứng ngưỡng |
| Đóng gói | Tạo SBOM, digest và provenance; ký artifact hoặc attestation | Artifact và bằng chứng được tạo bởi builder được tin cậy |
| Release | Xác minh chữ ký, provenance, nguồn commit, lỗ hổng và giấy phép theo policy | Đúng artifact đã kiểm chứng; mọi yêu cầu bắt buộc đều đạt |
| Deploy | Environment approval, danh tính triển khai, policy môi trường và kiểm tra trạng thái | Actor, artifact, đích triển khai và thời điểm đều được phép |

Không phải phát hiện nào cũng có cùng mức độ nghiêm trọng. Nhóm cần xác định ngưỡng chặn theo rủi ro, ví dụ secret bị lộ, chữ ký không hợp lệ hoặc dependency có lỗ hổng nghiêm trọng có thể phải chặn ngay; cảnh báo rủi ro thấp có thể tạo ticket để xử lý theo thời hạn. Quy tắc phải nhất quán và có thể giải thích.

Ngoại lệ cần có người phê duyệt, lý do, phạm vi, biện pháp giảm thiểu và ngày hết hạn. Không biến cơ chế bỏ qua thành đường đi mặc định. Khi ngoại lệ hết hạn, gate phải đánh giá lại và yêu cầu xử lý hoặc gia hạn có kiểm soát.

Gate cũng phải đáng tin cậy. Nếu job kiểm tra có thể bị sửa cùng pull request mà không có review, hoặc kết quả kiểm tra có thể bị thay bằng artifact giả, gate chỉ tạo cảm giác an toàn. Hãy bảo vệ workflow kiểm tra, lưu kết quả gắn với commit hoặc digest, và tách quyền tạo artifact khỏi quyền phê duyệt triển khai khi mức rủi ro yêu cầu.

## 7. Ví dụ về phân quyền tối thiểu

Ví dụ sau minh họa cách tách quyền kiểm tra mã khỏi quyền triển khai theo cú pháp GitHub Actions. Đây là phần cấu hình minh họa; cần thay placeholder của action bằng commit SHA đầy đủ đã được kiểm tra và điều chỉnh tên environment theo repository thực tế.

~~~yaml
name: ci-and-release

on:
  pull_request:
  push:
    branches: [main]

# Token mặc định chỉ có quyền đọc nội dung repository.
permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
      - name: Run tests and security checks
        run: ./ci/verify.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/request-deployment-identity.sh
      - name: Verify artifact provenance and deploy
        run: ./ci/verify-and-deploy.sh
~~~

Điểm cần chú ý:

- Job verify chỉ cần đọc source để kiểm thử; nó không cần quyền ghi package hay quyền triển khai.
- Job deploy chỉ chạy sau khi verify thành công và chỉ với push lên nhánh phát hành được chỉ định.
- Job deploy dùng environment có thể cấu hình người phê duyệt, branch được phép và quy tắc bảo vệ.
- Quyền **id-token: write** chỉ xuất hiện ở job cần lấy danh tính ngắn hạn. Phía cloud hoặc dịch vụ đích vẫn phải xác minh claim của token trước khi cấp quyền.
- Trong hệ thống thực tế, cần tải đúng artifact đã được build và kiểm tra digest/provenance trước khi deploy. Không để job deploy tự lấy một artifact mới theo tag có thể thay đổi.
- Workflow xử lý pull request không được thực thi mã chưa tin cậy trong job có secret hoặc quyền triển khai. Cần review riêng các trường hợp dùng pull_request_target và các cơ chế trigger tương tự.

## 8. Kiểm toán và truy vết thao tác triển khai

Khi có sự cố, nhóm phải xác định ai hoặc workload nào đã chạy workflow, workflow revision nào được dùng, artifact nào được tạo và digest nào đã đến môi trường. Vì vậy, log cần ghi lại tối thiểu:

- Repository, commit, pull request hoặc tag kích hoạt pipeline.
- Workflow revision, job, runner identity và thời điểm thực thi.
- Phiên bản action, dependency và image nền quan trọng.
- Kết quả các security gate, policy decision và ngoại lệ đã được phê duyệt.
- Artifact name, digest, chữ ký và kết quả xác minh provenance.
- Danh tính deploy, người phê duyệt, environment, đích triển khai và kết quả.

Log phải được bảo vệ khỏi sửa đổi bởi chính job đang được kiểm toán. Có thể gửi log đến hệ thống tập trung với quyền ghi riêng, giới hạn thời gian lưu và đồng bộ thời gian. Không ghi secret hoặc dữ liệu nhạy cảm vào log. Các sự kiện tạo credential, sử dụng token, thay đổi workflow, thay đổi quyền và triển khai production nên có khả năng liên kết để điều tra theo một lần phát hành.

Kiểm toán không chỉ nhằm đáp ứng yêu cầu tuân thủ. Nó giúp trả lời nhanh các câu hỏi vận hành: phiên bản nào đang chạy ở môi trường nào; artifact đó xuất phát từ commit nào; ai đã phê duyệt; gate nào đã được bỏ qua; và cần thu hồi hoặc rollback những gì nếu phát hiện xâm nhập.

## 9. Cách tiếp cận triển khai theo từng bước

1. **Lập bản đồ pipeline:** liệt kê repository, workflow, runner, action, registry, secret, artifact và môi trường đích. Ghi rõ chủ sở hữu và luồng dữ liệu/quyền giữa chúng.
2. **Phân loại mức độ tin cậy:** tách pull request từ fork, branch nội bộ, nhánh phát hành, workflow triển khai và runner theo mức rủi ro.
3. **Giảm quyền:** đặt quyền token tối thiểu ở cấp workflow và job; tách danh tính build, publish và deploy; thay credential dài hạn bằng credential ngắn hạn khi có thể.
4. **Cô lập môi trường thực thi:** ưu tiên runner sạch cho mỗi job; tách workload không tin cậy khỏi runner có quyền truy cập nội bộ hoặc secret.
5. **Kiểm soát đầu vào:** pin action, khóa dependency, xác minh nguồn package và bảo vệ thay đổi workflow.
6. **Tạo bằng chứng phát hành:** sinh SBOM, digest và provenance; ký bằng danh tính builder; lưu bằng chứng cùng artifact.
7. **Xác minh trước triển khai:** yêu cầu release gate kiểm tra digest, chữ ký, nguồn commit, workflow và policy; promote cùng artifact qua các môi trường.
8. **Ghi log và diễn tập ứng phó:** kiểm tra khả năng truy vết một lần deploy; diễn tập thu hồi credential, dừng phát hành, vô hiệu hóa artifact và rollback.

Khi nghi ngờ pipeline bị xâm nhập, cần dừng hoặc hạn chế các luồng phát hành liên quan, thu hồi credential có nguy cơ bị lộ, bảo toàn log và artifact để điều tra, xác định các digest đã được triển khai, sau đó build lại từ nguồn và builder đã được xác minh. Việc khôi phục chỉ hoàn tất khi danh tính, workflow, runner và đường phát hành đã được làm sạch hoặc thay thế.

## 10. Những hiểu lầm thường gặp

- **“Repository riêng tư thì workflow đáng tin.”** Repository riêng tư vẫn có thể nhận dependency, action hoặc pull request không đáng tin; quyền truy cập và ranh giới tin cậy vẫn cần được kiểm soát.
- **“Đã quét mã nguồn là pipeline an toàn.”** Quét mã không ngăn workflow bị sửa, runner bị chiếm, secret bị lấy hoặc artifact bị thay thế.
- **“Secret được che trong log nên không thể bị lộ.”** Mã chạy trong job có thể đọc secret và gửi nó qua network; che log chỉ giảm một kiểu rò rỉ.
- **“Dùng tag phiên bản là đủ cố định action.”** Tag có thể được di chuyển; pin commit SHA đầy đủ và có quy trình cập nhật được review giúp xác định chính xác mã action.
- **“Build lại ở production để chắc chắn.”** Build lại tạo artifact khác với artifact đã kiểm tra ở staging. Nên promote cùng digest và xác minh provenance trước khi deploy.
- **“Có chữ ký nghĩa là artifact an toàn.”** Chữ ký chỉ chứng minh nội dung được ký bởi một danh tính nhất định. Cần xác minh danh tính đó có được tin cậy không, nguồn và workflow có được phép không, và artifact có đáp ứng policy không.

## 11. Danh sách kiểm tra nền tảng

- [ ] Workflow, script build và cấu hình triển khai được bảo vệ bằng review và branch policy.
- [ ] Pull request không tin cậy không nhận secret hoặc token có quyền ghi/triển khai.
- [ ] Quyền token được đặt tối thiểu theo từng job; quyền OIDC chỉ cấp cho job cần dùng.
- [ ] Action và dependency có phiên bản được cố định, nguồn được kiểm tra và có quy trình cập nhật.
- [ ] Runner được cô lập, làm sạch hoặc tái tạo; workload không tin cậy không dùng chung runner đặc quyền.
- [ ] Secret được scope theo job/environment, có cơ chế xoay vòng và thu hồi.
- [ ] Artifact có digest bất biến, SBOM và provenance; chữ ký và nguồn gốc được xác minh trước deploy.
- [ ] Security gate có ngưỡng chặn, chủ sở hữu và ngoại lệ có thời hạn.
- [ ] Production deployment có environment policy, danh tính riêng và audit log.
- [ ] Có thể truy ngược một digest đang chạy đến commit, workflow, builder, người phê duyệt và lần triển khai.

## Kết luận

Bảo mật pipeline CI/CD là bảo vệ toàn bộ con đường đưa thay đổi phần mềm vào môi trường chạy. Một pipeline đáng tin cần kiểm soát nguồn thay đổi và workflow, cô lập runner, giới hạn quyền và secret, quản lý dependency, tạo bằng chứng nguồn gốc artifact, xác minh bằng security gate và kiểm toán từng lần triển khai. Khi các kiểm soát này được thiết kế xuyên suốt, nhóm có thể tự động hóa phát hành mà vẫn biết chính xác mã nào đã được build, bằng quy trình nào, dưới danh tính nào và vì sao artifact đó được phép đi vào môi trường đích.
