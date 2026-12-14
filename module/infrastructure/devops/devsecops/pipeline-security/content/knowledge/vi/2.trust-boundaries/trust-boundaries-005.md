# Job không đặc quyền và job được phép công bố hoặc triển khai

Trong `DEVSECOPS_PIPELINE_SECURITY`, một pipeline thường có cả job kiểm tra mã nguồn lẫn job đưa phần mềm ra bên ngoài. Hai loại job này xử lý dữ liệu có mức độ tin cậy khác nhau và cần những quyền rất khác nhau. Job kiểm tra có thể phải chạy mã do pull request cung cấp; job công bố hoặc triển khai lại có quyền ghi package, phát hành phiên bản hay thay đổi hệ thống production. Nếu cùng một miền thực thi hoặc cùng một bộ credential phục vụ cả hai mục đích, mã chưa được tin cậy có thể tìm cách sử dụng quyền phát hành.

Thiết kế an toàn tách pipeline thành các miền quyền hạn: **job không đặc quyền** thực hiện công việc có thể tiếp xúc với đầu vào chưa tin cậy bằng quyền tối thiểu; **job đặc quyền** chỉ thực hiện hành động công bố hoặc triển khai sau khi xác minh điều kiện, nguồn gốc và kết quả kiểm tra. Việc tách này cần được thể hiện trong danh tính, token, secret, runner, luồng artifact và chính sách phê duyệt, chứ không chỉ bằng tên job.

## 1. Phân biệt hai nhóm job

| Đặc điểm | Job không đặc quyền | Job được phép công bố hoặc triển khai |
|---|---|---|
| Mục đích | Checkout, build, test, lint, phân tích mã, quét dependency và tạo artifact ứng viên. | Đẩy package/image, ký hoặc phát hành bản dựng, tạo release, cập nhật môi trường hoặc triển khai production. |
| Đầu vào điển hình | Pull request, commit chưa được review, script build, dependency và cấu hình do nhánh phát triển kiểm soát. | Artifact đã xác định bằng digest, kết quả kiểm tra, provenance, metadata commit và quyết định phê duyệt. |
| Quyền cần có | Thường chỉ cần đọc repository và ghi kết quả vào vùng lưu trữ tạm dành cho lần chạy. | Chỉ có quyền ghi vào registry/package hoặc triển khai đúng ứng dụng, tài khoản và môi trường được giao. |
| Secret và credential | Không nhận secret phát hành, credential production hoặc token có quyền ghi rộng. | Nhận credential ngắn hạn, đúng mục đích và chỉ trong thời gian thực hiện hành động đặc quyền. |
| Nơi thực thi | Runner cách ly dành cho mã chưa tin cậy, không có quyền truy cập mạng nội bộ nhạy cảm. | Runner hoặc nhóm thực thi riêng, được quản lý chặt và có đường truy cập giới hạn tới đích triển khai. |
| Điều kiện chạy | Có thể chạy với pull request hoặc nhánh phát triển theo chính sách kiểm tra. | Chỉ chạy từ nguồn đã được chấp nhận, đáp ứng security gate và điều kiện môi trường. |

Không phải mọi job build đều hoàn toàn không đặc quyền. Một số quy trình cần ghi cache hoặc tải dependency từ registry riêng. Khi đó cần liệt kê chính xác quyền phụ trợ cần thiết, giới hạn phạm vi và bảo đảm credential đó không mở ra quyền phát hành. Tương tự, job publish và job deploy có thể là hai bước riêng: quyền đẩy package không tự động bao gồm quyền thay đổi production.

## 2. Vì sao phải tách quyền

Mã trong pull request có thể thay đổi script build, test, plugin, dependency hoặc chính định nghĩa workflow. Khi runner thực thi các nội dung đó, chúng có thể chạy lệnh tùy ý trong phạm vi mà job nhìn thấy. Nếu job có token ghi repository, secret ký release hoặc credential cloud, một thay đổi độc hại có thể đọc hoặc sử dụng các quyền đó.

Một số cách cấu hình thường tạo ra đường leo thang đặc quyền:

- Cấp token có quyền ghi cho toàn bộ workflow trong khi chỉ một job cần quyền đó.
- Đưa secret vào biến môi trường chung, để mọi bước hoặc mọi job có thể đọc.
- Chạy pull request từ fork trên runner có kết nối tới mạng nội bộ hoặc dùng chung runner với job deploy.
- Cho job đặc quyền checkout lại nhánh hoặc commit chưa được review rồi thực thi script trong đó.
- Chấp nhận artifact từ job không tin cậy nhưng không xác minh nguồn tạo, digest và nội dung trước khi phát hành.
- Dùng cache, workspace hoặc thư mục dùng chung cho cả job ít tin cậy và job phát hành.
- Tin vào tên nhánh, tên workflow hay một output do job trước cung cấp mà không kiểm tra điều kiện ở phía job đặc quyền.

Nguyên tắc quan trọng là quyền phải được cấp tại đúng nơi cần dùng và dữ liệu phải được kiểm chứng khi đi qua ranh giới. Quan hệ `needs`, `depends_on` hoặc thứ tự chạy chỉ mô tả phụ thuộc công việc; tự nó không chứng minh artifact an toàn và không cấp tính toàn vẹn cho dữ liệu đầu ra.

## 3. Thiết kế ranh giới giữa các job

Một pipeline có thể chia thành ba lớp. Lớp kiểm tra xử lý mã và đầu vào chưa tin cậy. Lớp xác nhận quyết định một bản dựng có đủ điều kiện phát hành hay không. Lớp hành động đặc quyền công bố hoặc triển khai đúng artifact đã được chấp nhận.

```mermaid
flowchart LR
    Source[Pull request / commit] --> Verify[Job không đặc quyền<br/>Build, test, scan]
    Verify -->|Artifact ứng viên + metadata| Store[(Kho artifact)]
    Verify --> Gate[Security gate<br/>Kiểm tra kết quả]
    Store --> Check[Job xác nhận<br/>Kiểm digest và provenance]
    Gate --> Check
    Check -->|Đạt chính sách| Approval[Phê duyệt / điều kiện môi trường]
    Approval --> Publish[Job publish<br/>Quyền ghi registry]
    Publish -->|Artifact bất biến| Release[(Registry / release store)]
    Release --> Deploy[Job deploy<br/>Danh tính theo môi trường]
    Deploy --> Target[Hệ thống đích]
    Verify -.-> Audit[Log và bằng chứng]
    Check -.-> Audit
    Publish -.-> Audit
    Deploy -.-> Audit
```

Các lớp có thể được triển khai thành job, workflow hoặc hệ thống riêng tùy khả năng của nền tảng. Dù lựa chọn cách nào, cần giữ được các thuộc tính sau:

1. **Đầu vào không tin cậy không được nhận quyền phát hành.** Job xử lý pull request không có secret ký, token ghi package hay credential triển khai.
2. **Đầu ra được chuyển giao dưới dạng dữ liệu có định danh.** Artifact được lưu theo mã lần chạy và digest; job sau tải đúng đối tượng đó thay vì tự chọn một tag có thể thay đổi.
3. **Job đặc quyền tự kiểm tra điều kiện.** Nó xác minh nguồn sự kiện, repository, commit, ref, trạng thái gate, artifact và môi trường ngay trước khi sử dụng credential.
4. **Môi trường thực thi được tách biệt.** Job không tin cậy và job đặc quyền không dùng chung workspace, credential hay máy runner còn trạng thái từ lần chạy trước.
5. **Mỗi quyền có phạm vi riêng.** Quyền đọc mã, ghi artifact, publish package và deploy production được cấp độc lập, có thể thu hồi và có thời hạn phù hợp.

### Job kiểm tra và tạo artifact ứng viên

Job không đặc quyền có thể chạy trên mọi pull request cần kiểm tra. Nó nên dùng token chỉ đọc, không nhận secret phát hành và chạy trong runner được cách ly. Nếu cần gửi kết quả hoặc artifact lên hệ thống lưu trữ, chỉ cấp quyền ghi vào khu vực tạm dành cho lần chạy đó. Quyền ghi tạm không được cho phép thay thế package chính thức hoặc sửa release đã công bố.

Hãy coi mã nguồn, script, dependency, log, kết quả test và artifact do job này tạo ra là dữ liệu có thể bị thao túng. Một bài test thành công không tự chứng minh mã an toàn; một file có tên `release.zip` cũng không chứng minh nó được tạo từ commit đã duyệt. Job nên ghi nhận metadata cần thiết như repository, commit, ref, workflow, mã lần chạy, phiên bản công cụ và digest artifact.

### Job xác nhận điều kiện phát hành

Job xác nhận kiểm tra các điều kiện trước khi cho phép hành động đặc quyền. Nó cần xác minh artifact đến từ đúng repository và lần chạy dự kiến, commit thuộc ref được phép, các kiểm tra bắt buộc đã hoàn tất và provenance đáp ứng chính sách. Nếu nền tảng cung cấp attestation hoặc chữ ký, cần xác minh chữ ký và các thuộc tính danh tính/nguồn tạo được yêu cầu; sự tồn tại của một file attestation chưa đủ để chấp nhận nó.

Không thực thi script, binary hoặc hook lấy từ artifact chưa tin cậy trong chính job xác nhận có đặc quyền. Khi cần kiểm tra nội dung, dùng bộ phân tích phù hợp trong môi trường cách ly, giới hạn kích thước và kiểu file, tránh giải nén đường dẫn nguy hiểm và không cho dữ liệu kiểm tra điều khiển lệnh shell. Job xác nhận nên phát ra một quyết định có cấu trúc, gắn với digest và mã lần chạy, để job tiếp theo có thể kiểm tra lại.

### Job publish

Job publish chỉ có quyền ghi vào package hoặc repository artifact được chỉ định. Nó nhận đúng artifact đã xác minh, gắn tag phát hành theo quy tắc bất biến nếu nền tảng hỗ trợ và lưu lại digest cuối cùng. Không để job này tự build lại từ nhánh hiện tại nếu mục tiêu là phát hành đúng bản đã kiểm thử; build lại có thể tạo ra nội dung khác do dependency, công cụ hoặc trạng thái môi trường đã thay đổi.

Credential publish nên được cấp ngay trước bước ghi và chỉ có quyền với namespace/package cần thiết. Nếu dùng token nền tảng, đặt quyền ghi tại job publish thay vì cấp ở cấp workflow. Nếu dùng danh tính liên kết với nhà cung cấp cloud hoặc registry, ràng buộc trust policy với repository, workflow, ref và môi trường cụ thể; tránh chấp nhận mọi workload trong cùng tổ chức.

### Job deploy

Job deploy tiêu thụ digest đã được phát hành và triển khai đúng digest đó. Nó có danh tính riêng theo môi trường, ví dụ staging và production có role hoặc service account khác nhau. Quyền nên giới hạn vào namespace, cluster, project hoặc nhóm tài nguyên cần thiết. Job không cần quyền publish package nếu chỉ triển khai, và job publish không cần quyền sửa production.

Trước khi triển khai, kiểm tra lại artifact, chữ ký/provenance, chính sách bảo mật và phê duyệt môi trường. Ghi nhận người yêu cầu, người phê duyệt, danh tính thực thi, digest, phiên bản cấu hình và kết quả. Nếu triển khai thất bại, quy trình rollback cũng cần được giới hạn quyền và ghi log như hành động triển khai thông thường.

## 4. Điều kiện để chuyển từ job không đặc quyền sang job đặc quyền

Ranh giới không nên chỉ dựa vào việc job trước có exit code bằng 0. Một pipeline cần định nghĩa rõ điều kiện chấp nhận và xác minh chúng ở phía job có quyền. Các điều kiện phổ biến gồm:

| Điều kiện | Câu hỏi xác minh | Ví dụ kiểm soát |
|---|---|---|
| Nguồn thay đổi | Commit đến từ repository, nhánh hoặc tag được phép? | Chỉ chấp nhận repository chính thức và ref phát hành được bảo vệ. |
| Review và phê duyệt | Thay đổi đã qua quy trình review bắt buộc? | Required reviewers, CODEOWNERS cho workflow và cấu hình release, phê duyệt môi trường. |
| Security gate | Các kiểm tra bắt buộc đã đạt chính sách? | Test, SAST, dependency scan, secret scan, license/policy check và ngưỡng severity. |
| Artifact | Artifact có đúng digest và đúng lần chạy đã được chấp nhận? | Tải theo digest; đối chiếu run ID, commit và metadata; từ chối tag không xác định. |
| Provenance | Có thể chứng minh ai/tác vụ nào tạo artifact từ nguồn nào? | Xác minh attestation/chữ ký, builder identity, source revision và workflow identity. |
| Môi trường đích | Hành động có đúng môi trường và đúng người yêu cầu? | Environment protection, role riêng, phê duyệt độc lập và policy kiểm tra triển khai. |
| Thời hạn quyền | Credential chỉ tồn tại trong thời gian cần thiết? | Token ngắn hạn, OIDC federation, thu hồi sau job và không lưu credential trong artifact. |

Security gate cần có chính sách rõ ràng cho kết quả không đạt, không xác định hoặc không có dữ liệu. Ví dụ, nếu scanner lỗi hoặc không tạo báo cáo, job đặc quyền không nên hiểu đó là “không có phát hiện”. Có thể cho phép ngoại lệ trong trường hợp có lý do, nhưng ngoại lệ phải gắn với người phê duyệt, phạm vi, thời hạn và bằng chứng kiểm toán.

## 5. Ví dụ cấu trúc workflow

Ví dụ dưới đây là YAML khái niệm để minh họa ranh giới quyền hạn; tên trường và cú pháp cần điều chỉnh theo nền tảng CI/CD thực tế.

```yaml
jobs:
  verify:
    purpose: build-test-scan
    runner: isolated-untrusted
    permissions:
      repository: read
      temporary_artifact: write
    secrets: none
    outputs:
      candidate_digest: "digest của artifact ứng viên"
      source_revision: "commit đã checkout"

  authorize:
    needs: [verify]
    runner: controlled-verification
    permissions:
      repository: read
      release_evidence: read
    checks:
      - protected_source_ref
      - required_security_gates_passed
      - artifact_digest_matches_run
      - provenance_identity_is_accepted
    result: signed_release_decision

  publish:
    needs: [authorize]
    condition: approved_release_decision
    environment: release
    runner: isolated-publisher
    permissions:
      package: write
    credentials: short_lived_publish_identity
    input: verified_artifact_digest

  deploy_production:
    needs: [publish]
    condition: production_approval_and_policy_passed
    environment: production
    runner: isolated-deployer
    permissions:
      target_environment: deploy_only
    credentials: short_lived_production_identity
    input: published_artifact_digest
```

Trong cấu hình thật, không nên tin mù quáng các giá trị `outputs` từ job trước. Job authorize cần lấy metadata từ nguồn có thể kiểm chứng và đối chiếu với lần chạy hiện tại. Job publish/deploy cũng nên kiểm tra lại digest và quyết định được ký hoặc bảo vệ bằng cơ chế tin cậy phù hợp. Nếu nền tảng không hỗ trợ loại quyền nêu trong ví dụ, hãy mô phỏng bằng token riêng, service account, policy của runner và quyền trên registry/đích; không giả định một trường cấu hình khái niệm đã tạo ra ranh giới bảo mật.

## 6. Các mẫu lỗi cần nhận diện

### Dùng một token ghi rộng cho mọi job

Một token cấp ở cấp workflow có thể được mọi job hoặc bước sử dụng theo cách nền tảng quy định. Nếu job test chạy mã chưa tin cậy, token có thể bị lộ hoặc bị lạm dụng. Cách khắc phục là đặt quyền theo job, mặc định chỉ đọc và chỉ cấp quyền ghi cho job có nhiệm vụ tương ứng. Kiểm tra cả token do nền tảng tự cấp lẫn token lưu trong secret store.

### Job đặc quyền checkout mã pull request

Một workflow được kích hoạt sau khi workflow kiểm tra hoàn tất có thể chạy trong ngữ cảnh quyền cao hơn. Nếu job đó checkout commit do pull request kiểm soát và chạy script từ commit ấy, mã chưa tin cậy đã đi vào miền có secret. Job đặc quyền nên tiêu thụ artifact theo digest, kiểm tra metadata và chỉ lấy mã từ ref đã được chấp nhận khi thực sự cần; tuyệt đối không chạy script từ đầu vào chưa được tin cậy trong môi trường có credential.

### Chỉ dựa vào tag hoặc tên artifact

Tag như `latest`, `stable` hoặc tên file có thể được ghi đè, trỏ nhầm hoặc bị giả mạo. Dùng digest bất biến để xác định nội dung, đối chiếu nguồn tạo và xác minh provenance. Nếu hệ thống chỉ hỗ trợ tag, cần có cơ chế chống ghi đè và xác minh tag ánh xạ tới digest được chấp nhận tại thời điểm triển khai.

### Dùng chung runner hoặc cache giữa các mức tin cậy

Job không tin cậy có thể để lại tiến trình, file, credential hoặc nội dung cache tác động đến job sau. Ưu tiên runner dùng một lần, workspace riêng và cache phân vùng theo nguồn/mức tin cậy. Nếu không thể tách máy, phải chứng minh được việc làm sạch trạng thái và cô lập quyền trước khi nhận job đặc quyền.

### Phê duyệt nhưng không ràng buộc với artifact

Người duyệt có thể đã xem một commit hoặc phiên bản, trong khi job triển khai lấy một artifact khác. Quyết định phê duyệt cần gắn với commit, digest, môi trường và phạm vi thay đổi. Khi bất kỳ thuộc tính nào thay đổi, pipeline phải yêu cầu đánh giá lại theo chính sách.

## 7. Danh sách kiểm tra khi rà soát pipeline

- [ ] Job xử lý pull request và mã chưa review không nhận secret phát hành hoặc credential production.
- [ ] Token có quyền tối thiểu và được khai báo tại đúng job cần sử dụng.
- [ ] Quyền ghi repository, quyền publish và quyền deploy được tách riêng.
- [ ] Runner, workspace, cache và credential được cách ly theo mức độ tin cậy.
- [ ] Artifact được chuyển giao theo digest; metadata gắn với repository, commit và mã lần chạy.
- [ ] Job đặc quyền xác minh provenance, chữ ký và kết quả security gate trước khi hành động.
- [ ] Job đặc quyền không thực thi script hoặc binary chưa tin cậy lấy từ pull request hay artifact đầu vào.
- [ ] Điều kiện nguồn sự kiện, ref, review, phê duyệt và môi trường được kiểm tra ngay trước khi cấp quyền.
- [ ] Credential đặc quyền ngắn hạn, giới hạn tài nguyên và không được lưu trong log hoặc artifact.
- [ ] Log ghi lại quyết định cấp quyền, người phê duyệt, danh tính thực thi, digest và kết quả publish/deploy.
- [ ] Quy trình ngoại lệ, rollback và thu hồi quyền có người chịu trách nhiệm và được kiểm toán.

Khi các điều kiện này được đáp ứng, pipeline có thể xử lý mã chưa tin cậy bằng quyền hạn nhỏ, rồi chuyển một artifact có danh tính và bằng chứng rõ ràng sang công đoạn phát hành. Job publish và deploy chỉ nhận quyền cần thiết tại thời điểm cần dùng, giúp giảm khả năng một thay đổi ở bước build biến thành quyền kiểm soát hệ thống đích.
