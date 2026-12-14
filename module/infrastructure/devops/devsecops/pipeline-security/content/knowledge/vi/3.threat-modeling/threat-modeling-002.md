# Liệt kê điểm tiếp nhận đầu vào và nơi thực thi mã

Muốn xây dựng mô hình đe dọa cho pipeline CI/CD, trước hết cần biết dữ liệu, sự kiện và danh tính đi vào hệ thống ở đâu, sau đó xác định thành phần nào xử lý chúng và thành phần nào thực thi mã hoặc lệnh. Một pipeline có thể được mô tả bằng vài bước như kiểm tra mã, build và deploy, nhưng phía sau mỗi bước là nhiều điểm tiếp nhận và nhiều môi trường thực thi: webhook, workflow, runner, action/plugin, package manager, container build, cache, artifact registry và hệ thống triển khai.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, việc lập danh sách này giúp xác định ranh giới tin cậy từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Danh sách cần cho biết đầu vào đến từ đâu, ai kiểm soát nó, nó được diễn giải ở đâu, chạy dưới danh tính nào và có thể tác động đến tài nguyên nào. Nếu thiếu một mắt xích, nhóm có thể bỏ sót đường thực thi mã không đáng tin hoặc cấp quyền quá rộng cho một thành phần trong chuỗi.

## 1. Phân biệt điểm tiếp nhận đầu vào và nơi thực thi mã

**Điểm tiếp nhận đầu vào (input entry point)** là nơi một sự kiện, dữ liệu, cấu hình, artifact hoặc yêu cầu có thể đi vào pipeline và ảnh hưởng đến cách pipeline hoạt động. Đầu vào có thể do người dùng tạo, đến từ repository, được gửi bởi dịch vụ bên ngoài hoặc được lấy từ hệ thống phụ thuộc. Một điểm tiếp nhận không nhất thiết trực tiếp chạy mã; ví dụ, nút khởi chạy workflow thủ công có thể nhận tham số, sau đó chuyển tham số đó cho một bước shell thực thi.

**Nơi thực thi mã (code execution location)** là thành phần có khả năng diễn giải hoặc chạy mã, lệnh, script, plugin hay cấu hình có hành vi thực thi. Ví dụ gồm shell trên runner, action/plugin, script kiểm thử, hook cài đặt package, lệnh `RUN` trong Dockerfile, công cụ IaC và lệnh triển khai từ xa. Một số nơi thực thi là môi trường riêng; một số khác chạy cùng quyền, filesystem hoặc network namespace với job chính.

Hai khái niệm liên kết với nhau qua một đường đi dữ liệu và quyền hạn:

1. Một nguồn tạo ra đầu vào, chẳng hạn pull request, webhook, tham số chạy thủ công hoặc package.
2. Thành phần điều phối tiếp nhận và diễn giải đầu vào, chọn workflow, job, runner hoặc dependency.
3. Một hoặc nhiều môi trường thực thi chạy mã dựa trên đầu vào đó.
4. Mã thực thi đọc secret, ghi cache, tạo artifact, gọi dịch vụ ngoài hoặc yêu cầu triển khai.
5. Kết quả đi qua một ranh giới tin cậy khác để đến registry, môi trường staging hoặc production.

Khi lập mô hình, hãy ghi nhận cả điểm tiếp nhận trực tiếp và điểm tiếp nhận gián tiếp. Một workflow có thể không nhận mã lạ trực tiếp, nhưng vẫn tải action bên thứ ba, cài package có lifecycle script hoặc giải nén artifact do job khác tạo. Những nguồn này đều có thể đưa nội dung có khả năng thực thi vào runner.

## 2. Xác định phạm vi và các thành phần cần kiểm kê

Với mỗi pipeline, xác định repository, workflow, môi trường, loại runner và mục tiêu phát hành đang được khảo sát. Tập hợp cấu hình liên quan như định nghĩa workflow, script build/test/deploy, file khóa dependency, Dockerfile, manifest triển khai, cấu hình runner, danh sách action/plugin, quyền token, chính sách secret và thiết lập artifact/cache. Thu thập từ các file và hệ thống đang được quản lý; không dựa riêng vào sơ đồ kiến trúc đã cũ.

Phạm vi kiểm kê thường bao gồm:

- **Nguồn mã và cấu hình:** repository, nhánh, tag, pull request, workflow YAML, script shell, Makefile, file build, Dockerfile, IaC và file cấu hình môi trường.
- **Bề mặt điều khiển:** webhook, API, trigger theo lịch, nút chạy thủ công, quy tắc branch/tag, reusable workflow, chính sách phê duyệt và quyền sửa cấu hình.
- **Nguồn phụ thuộc:** package registry, container registry, action/plugin, module IaC, image nền, script tải từ Internet và mirror nội bộ.
- **Hạ tầng thực thi:** runner do dịch vụ CI quản lý, self-hosted runner, VM, container, Kubernetes pod, build service, máy build chuyên dụng và agent triển khai.
- **Dữ liệu và quyền:** secret, token, workload identity, khóa ký, biến môi trường, cache, artifact, log, credential registry và quyền truy cập môi trường đích.
- **Đích đầu ra:** artifact registry, kho package, image registry, hệ thống phát hành, cluster, máy chủ, cloud API và dịch vụ nhận lệnh triển khai.

Không phải mọi thành phần trong danh sách đều là điểm xâm nhập độc lập. Mục tiêu là nhận diện nơi dữ liệu hoặc quyền có thể đi vào, thay đổi, được diễn giải hoặc được sử dụng để tạo ảnh hưởng.

## 3. Liệt kê các điểm tiếp nhận đầu vào

Bảng dưới đây là danh mục khởi đầu. Khi áp dụng vào một hệ thống cụ thể, hãy ghi rõ endpoint, repository, workflow, chủ sở hữu, cơ chế xác thực và loại dữ liệu thực tế.

| Điểm tiếp nhận | Đầu vào có thể kiểm soát hoặc tác động | Câu hỏi cần đặt ra |
|---|---|---|
| Push, pull request, fork và merge | Mã nguồn, tên nhánh, metadata commit, tiêu đề/mô tả PR, file workflow và script do người đóng góp sửa. | Ai có thể tạo thay đổi? Mã từ fork có chạy với secret hoặc token ghi không? Điều kiện phê duyệt có được kiểm tra trước job đặc quyền không? |
| Tag, release và trigger theo lịch | Tên tag, revision, metadata release, thời điểm chạy và workflow được chọn. | Ai có thể tạo hoặc di chuyển tag? Tag có trỏ đến revision đã review không? Trigger định kỳ có dùng cấu hình hiện hành và quyền nào? |
| Webhook và API của hệ thống CI | Payload sự kiện, danh tính tích hợp, tham số gọi API và chỉ thị khởi chạy. | Chữ ký hoặc cơ chế xác thực có được kiểm tra không? Có chống phát lại, giới hạn tần suất và phân quyền theo repository không? |
| Chạy workflow thủ công | Tham số do người vận hành nhập, môi trường đích, revision, tên artifact và tùy chọn build. | Đầu vào có được kiểm tra kiểu, phạm vi và giá trị cho phép không? Người khởi chạy có quyền chọn production hoặc bỏ qua gate không? |
| Workflow dùng lại và template | Tham số truyền vào, workflow tham chiếu, phiên bản template và quyền kế thừa. | Workflow được tham chiếu có được pin vào revision bất biến không? Caller có vô tình cấp secret hoặc quyền rộng cho workflow được dùng lại không? |
| Action, plugin và extension | Mã bên thứ ba, phiên bản action, cấu hình đầu vào, token và dữ liệu từ job. | Nhà cung cấp và nguồn phát hành có đáng tin? Phiên bản có bất biến không? Thành phần có thể đọc biến môi trường, filesystem hoặc token nào? |
| Package, module và image | Dependency trực tiếp/gián tiếp, metadata package, image nền, tag, digest và script cài đặt. | Nguồn tải có được cho phép? Có lockfile, checksum/digest và xác minh chữ ký khi hỗ trợ không? Có hook nào chạy trong lúc cài đặt hoặc build không? |
| Secret và danh tính workload | Secret được inject, token OIDC, credential cloud, khóa ký và quyền dịch vụ. | Danh tính nào yêu cầu credential? Credential sống bao lâu, có phạm vi gì và được cấp ở job nào? Có thể dùng mã không đáng tin để đọc hoặc sử dụng chúng không? |
| Runner và hệ thống điều khiển runner | Nhãn runner, image runner, script bootstrap, cấu hình mạng, đăng ký runner và lệnh quản trị. | Ai có quyền đăng ký, thay đổi hoặc điều phối runner? Runner có nhận job từ repository/nhóm tin cậy khác nhau không? |
| Cache và artifact | Cache key, dữ liệu cache được khôi phục, file artifact, manifest, digest và metadata build. | Ai có thể ghi và đọc? Nguồn tạo có được xác định không? Có thể thay thế hoặc đầu độc cache/artifact dùng ở bước đặc quyền không? |
| Phê duyệt và yêu cầu triển khai | Người phê duyệt, môi trường đích, tham số release, lệnh rollback và tham chiếu artifact. | Người yêu cầu và người phê duyệt có được tách biệt khi cần không? Có thể đổi artifact sau khi duyệt không? Quyền triển khai có giới hạn đúng môi trường không? |

### 3.1. Đầu vào từ mã đóng góp

Pull request và fork là đầu vào quan trọng vì người đóng góp có thể kiểm soát nội dung repository, kể cả script build, test và một số file workflow tùy cấu hình nền tảng. Không được đánh giá mức tin cậy chỉ dựa vào việc pull request xuất hiện trong giao diện nội bộ. Hãy kiểm tra ai sở hữu nhánh nguồn, workflow nào được kích hoạt, quyền token của job và quy tắc cấp secret.

Metadata của pull request cũng là dữ liệu không đáng tin. Tiêu đề, tên nhánh, tên file, thông điệp commit và giá trị do người dùng nhập có thể chứa ký tự đặc biệt. Nếu workflow ghép trực tiếp các giá trị đó vào chuỗi lệnh shell hoặc biểu thức sinh mã, dữ liệu có thể bị diễn giải thành cú pháp thực thi. Cần lần theo cách dữ liệu được truyền đến câu lệnh, không chỉ tìm xem nó có xuất hiện trong workflow hay không.

### 3.2. Đầu vào từ bên thứ ba và hệ thống phụ thuộc

Action/plugin, package, image nền, module IaC và script tải từ mạng đều mở rộng ranh giới tin cậy ra ngoài repository. Một thành phần có thể được cập nhật mà không có thay đổi trong mã ứng dụng. Ghi rõ nguồn, phiên bản/digest, người phê duyệt, quyền được cấp và đường cập nhật của từng thành phần. Chú ý dependency gián tiếp và script chạy tự động khi cài package hoặc khởi tạo công cụ.

### 3.3. Đầu vào từ hệ thống điều khiển

API, webhook, giao diện chạy thủ công và bộ điều phối runner có thể quyết định workflow nào chạy, trên runner nào, với tham số và danh tính nào. Đây là các điểm đầu vào có ảnh hưởng lớn vì chúng có thể thay đổi đường thực thi mà không cần sửa mã nguồn. Kiểm tra xác thực, phân quyền, chống phát lại, giới hạn tần suất, kiểm soát thay đổi và nhật ký quản trị.

## 4. Liệt kê nơi thực thi mã và lệnh

Sau khi xác định nguồn đầu vào, lần theo mọi nơi có thể diễn giải hoặc thực thi nội dung. Không chỉ ghi tên máy runner. Một runner có thể chứa nhiều lớp thực thi, và mỗi lớp có quyền, filesystem, network và mức cô lập khác nhau.

| Nơi thực thi | Hoạt động điển hình | Điều cần ghi nhận |
|---|---|---|
| Bộ điều phối workflow | Phân tích cấu hình, đánh giá điều kiện, chọn job, runner và workflow được gọi. | Ai sửa được workflow? Biểu thức nào dùng dữ liệu bên ngoài? Quyền nào được gán hoặc kế thừa? |
| Shell trên runner | Chạy lệnh `run`, script shell, PowerShell, batch, Makefile hoặc lệnh tùy chỉnh. | Shell nào được dùng, tài khoản chạy, biến môi trường, thư mục làm việc, quyền filesystem và network. |
| Action, plugin hoặc task mở rộng | Thực thi mã của thành phần tích hợp trong ngữ cảnh job. | Mã được tải từ đâu, phiên bản có cố định không, quyền token và dữ liệu job nào có thể truy cập. |
| Container job và service container | Chạy bước build/test trong container, khởi chạy dịch vụ hỗ trợ hoặc thực thi lệnh bên trong image. | Image/digest, user trong container, capability, volume mount, network, socket và quyền điều khiển host. |
| Công cụ build và package manager | Biên dịch, resolve dependency, chạy plugin, hook cài đặt và script sinh mã. | Compiler/toolchain, file cấu hình, plugin, lifecycle hook, nguồn dependency và quyền của tiến trình con. |
| Dockerfile và image build | Thực thi các chỉ thị build, tải image nền, chạy lệnh và đóng gói filesystem. | Dockerfile/context đến từ đâu? Build engine có quyền truy cập socket, secret hoặc cache nào? Image nền có được xác minh không? |
| Kiểm thử và phân tích | Chạy unit/integration test, test fixture, browser automation, scanner và custom rule. | Mã test có thể do pull request sửa không? Test có truy cập mạng, secret, service hoặc dữ liệu thật không? Scanner có plugin/script tùy chỉnh không? |
| Hook và script khởi tạo runner | Cài tool, cấu hình môi trường, tải script bootstrap, khởi động agent và dọn workspace. | Ai kiểm soát image runner và script khởi tạo? Hook chạy với quyền nào? Có dữ liệu từ job trước còn sót không? |
| Khôi phục cache và giải nén artifact | Đọc archive, khôi phục file, symlink hoặc metadata vào workspace; một số bước sau đó thực thi file vừa khôi phục. | Nguồn tạo artifact/cache, kiểm tra digest, quyền ghi, đường dẫn giải nén và nguy cơ ghi đè file quan trọng. |
| Công cụ IaC và triển khai | Chạy Terraform/provider/plugin, Helm hook, script deploy, lệnh cloud hoặc lệnh trên máy đích. | Ai kiểm soát cấu hình và plugin? Credential nào được sử dụng? Có thể tác động tới tài nguyên hoặc môi trường nào? |
| Runtime hoặc hệ thống nhận triển khai | Khởi chạy image, migration, entrypoint, init container, hook hoặc script sau phát hành. | Artifact nào thực sự được chạy? Digest có khớp bản đã duyệt? Danh tính runtime và quyền truy cập ra sao? |

Một số thao tác có vẻ chỉ là xử lý dữ liệu nhưng có thể dẫn tới thực thi mã. Ví dụ: cài dependency có lifecycle script; tải plugin; chạy test do pull request đóng góp; giải nén artifact rồi gọi script bên trong; build image từ Dockerfile không đáng tin; hoặc khôi phục cache chứa công cụ thực thi. Hãy theo dõi luồng đến điểm thực thi cuối cùng thay vì dừng ở bước tải hoặc giải nén.

## 5. Lần theo đường đi từ đầu vào đến tác động

Để không bỏ sót mắt xích, lập một đường đi cụ thể cho từng loại trigger. Một chuỗi tham khảo:

1. **Trigger:** push, pull request, tag, lịch, webhook hoặc thao tác thủ công.
2. **Định nghĩa điều phối:** workflow được chọn, biểu thức điều kiện, reusable workflow, tham số và quyền của job.
3. **Chọn môi trường:** runner group, nhãn runner, image, container và script bootstrap.
4. **Chuẩn bị đầu vào:** checkout mã, tải dependency, khôi phục cache, lấy secret và tải artifact.
5. **Thực thi:** action/plugin, shell, compiler, test, Docker build, scanner hoặc IaC.
6. **Tạo đầu ra:** log, báo cáo, SBOM, artifact, image, chữ ký và provenance.
7. **Phát hành:** ghi registry, phê duyệt, xác minh artifact và triển khai đến môi trường đích.

Với mỗi bước, ghi tối thiểu các thuộc tính sau:

- **Nguồn và chủ thể kiểm soát:** ai hoặc hệ thống nào tạo đầu vào; có thể bị người ngoài hoặc repository khác kiểm soát không?
- **Cách diễn giải:** dữ liệu được parse thành YAML, biểu thức, shell, script, template, lệnh, archive hay cấu hình nào?
- **Danh tính thực thi:** tài khoản OS, runner identity, token CI, service account hoặc cloud role nào đang hoạt động?
- **Quyền và phạm vi:** quyền đọc/ghi repository, secret, filesystem, network, registry và môi trường đích.
- **Ranh giới tin cậy:** đầu vào có đi từ miền không đáng tin sang job hoặc hệ thống có đặc quyền không?
- **Đầu ra và tác động:** file, artifact, token, thay đổi hạ tầng hoặc lệnh từ xa nào có thể được tạo ra?
- **Bằng chứng:** log, workflow revision, runner image, digest, kết quả kiểm tra và audit event nào chứng minh đường đi đó?

### 5.1. Ma trận kiểm kê mẫu

| Trigger/nguồn | Đầu vào không đáng tin | Nơi thực thi | Danh tính/quyền | Ranh giới cần kiểm tra |
|---|---|---|---|---|
| Pull request từ fork | Mã, workflow, test và metadata PR | Runner kiểm tra, shell, package manager, action | Token đọc, không có secret phát hành | Mã đóng góp đi vào runner; dependency đi vào tiến trình test |
| Push lên nhánh được bảo vệ | Revision đã review, file build, lockfile | Runner build, compiler, Docker build | Danh tính build, quyền ghi candidate artifact | Mã đã review đi vào builder; builder ghi registry |
| Chạy thủ công | Revision, tham số, môi trường đích | Workflow, shell và job deploy | Người khởi chạy, workload identity, quyền môi trường | Tham số người dùng đi vào lệnh; artifact được chọn đi vào production |
| Cập nhật dependency | Package, action, image hoặc module mới | Package manager, plugin loader, container builder | Quyền đọc registry và quyền build | Nguồn bên ngoài đi vào môi trường build |
| Triển khai artifact | Digest, manifest, cấu hình và phê duyệt | Công cụ deploy, API cloud, cluster hoặc máy đích | Service account chỉ có quyền triển khai cần thiết | Registry đi vào môi trường chạy; CI credential đi qua ranh giới cloud |

Ma trận này là ví dụ về cấu trúc thông tin, không phải kết luận rằng mọi pipeline đều có cùng trigger hoặc quyền. Hãy thay các dòng mẫu bằng cấu hình thực tế và thêm dòng cho mỗi đường thực thi khác nhau.

## 6. Mô tả ranh giới tin cậy bằng sơ đồ luồng

Sơ đồ dưới đây minh họa một pipeline có job kiểm tra mã đóng góp, job build từ nhánh đã được review và job triển khai. Các đường nét đứt thể hiện đầu vào hoặc quyền cần được kiểm tra tại ranh giới. Trong hệ thống thực tế, có thể có nhiều runner, registry và hệ thống điều phối hơn.

```mermaid
flowchart TD
    A[Pull request / fork] -.-> B[CI control plane]
    C[Protected branch] --> B
    D[Manual dispatch / API] -.-> B
    B --> E[Validation runner]
    E --> F[Shell / tests / package hooks]
    F --> G[Validation results]
    B --> H[Build runner]
    C --> H
    H --> I[Compiler / Docker build]
    I --> J[Artifact + provenance]
    J --> K[Artifact registry]
    L[Approval + deploy request] -.-> M[Deploy job]
    K --> M
    M --> N[Cloud API / cluster / host]
    N --> O[Running release]
```

Khi vẽ sơ đồ cho hệ thống của mình, đánh dấu vùng không đáng tin, vùng điều phối, runner, registry và từng môi trường. Vẽ riêng luồng dữ liệu và luồng quyền nếu chúng đi theo đường khác nhau. Ví dụ, artifact đi từ registry đến job deploy, trong khi credential có thể được cấp từ identity provider trực tiếp cho job đó.

## 7. Những đường thực thi cần kiểm tra kỹ

### Dữ liệu PR đi vào lệnh shell

Một giá trị do người đóng góp kiểm soát có thể được đưa vào biểu thức workflow, chuỗi shell, lệnh sinh file hoặc template. Nếu giá trị được ghép vào cú pháp lệnh, ký tự đặc biệt có thể bị diễn giải như cú pháp thay vì dữ liệu. Kiểm tra mọi điểm lấy dữ liệu từ tên nhánh, tiêu đề PR, tên tag, commit message, tên file và tham số thủ công. Ưu tiên truyền dữ liệu như đối số hoặc biến môi trường được quote đúng cách, xác thực giá trị theo định dạng cho phép và tránh tạo lệnh động từ chuỗi không tin cậy.

### Dependency và action chạy trong runner

Lệnh cài package có thể kích hoạt script cài đặt; plugin hoặc action có thể chạy mã trong cùng job. Ghi lại các dependency gián tiếp và phiên bản thực tế đã resolve. Pin action/plugin vào revision hoặc digest bất biến khi nền tảng hỗ trợ, giới hạn token, giới hạn network và tách job không cần secret khỏi job có secret.

### Runner dùng chung và runner tự quản lý

Self-hosted runner có thể tồn tại lâu hơn một job, giữ lại workspace, cache, credential hoặc tiến trình nền. Nếu runner nhận job từ nguồn tin cậy khác nhau, một job có thể để lại dữ liệu hoặc thay đổi ảnh hưởng job sau. Kiểm tra quyền đăng ký runner, nhóm runner, nhãn, cơ chế phân phối job, quyền OS, khả năng truy cập network và cách làm sạch. Với job không đáng tin, ưu tiên runner tạm thời được tạo từ image đã kiểm soát và loại bỏ sau khi chạy.

### Cache và artifact đi vào bước đặc quyền

Cache tăng tốc build nhưng nội dung cache có thể bị ghi bởi job khác hoặc nguồn ít tin cậy. Artifact cũng có thể bị thay thế nếu registry cho phép ghi đè hoặc nếu bước triển khai chỉ tham chiếu tag có thể di chuyển. Xác định ai có quyền ghi, key hoặc namespace nào được chia sẻ, cách xác minh digest và việc job đặc quyền có thực thi file từ cache/artifact hay không.

### Job triển khai gọi hệ thống bên ngoài

Lệnh deploy có thể sử dụng cloud CLI, IaC provider, Helm hook, script từ repository hoặc remote command. Ghi nhận credential, API endpoint, môi trường đích, quyền thay đổi tài nguyên và khả năng rollback. Đảm bảo job deploy xác minh đúng artifact đã được build và phê duyệt, đồng thời chỉ nhận quyền cho môi trường cần triển khai.

## 8. Ưu tiên điểm cần xử lý trong mô hình đe dọa

Không phải mọi điểm tiếp nhận đều có mức rủi ro như nhau. Ưu tiên các đường có thể đưa dữ liệu không đáng tin vào nơi thực thi có đặc quyền hoặc có khả năng thay đổi artifact phát hành. Có thể đánh giá theo các yếu tố:

- **Mức độ tiếp xúc:** điểm tiếp nhận có thể được gọi từ Internet, fork, người dùng rộng hay chỉ từ nhóm vận hành hạn chế?
- **Mức kiểm soát của nguồn:** người gửi có thể sửa nội dung, tham số, workflow, dependency hoặc artifact không?
- **Khả năng thực thi:** đầu vào chỉ được lưu trữ/hiển thị hay được diễn giải thành shell, script, plugin, template hoặc cấu hình có tác dụng?
- **Đặc quyền:** tiến trình có thể đọc secret, ghi repository/registry, ký artifact, truy cập cloud hoặc triển khai production không?
- **Phạm vi ảnh hưởng và tồn tại:** tác động giới hạn trong một job hay có thể tồn tại trên runner, cache, artifact hoặc môi trường dùng chung?
- **Khả năng phát hiện và truy vết:** có log đáng tin cậy để liên kết nguồn, revision, danh tính, runner, digest và hành động không?

Một đường đi cần được ưu tiên xem xét khi mã từ nguồn không đáng tin có thể chạy trong runner tự quản lý có quyền rộng, khi action bên thứ ba có thể đọc secret, khi cache/artifact không xác minh được nguồn đi vào job phát hành, hoặc khi tham số thủ công có thể chọn tùy ý môi trường production. Ghi nhận cả kiểm soát hiện có và bằng chứng xác minh; đừng đánh dấu rủi ro đã được xử lý chỉ vì tài liệu nêu một biện pháp dự kiến.

## 9. Quy trình thực hiện kiểm kê

1. **Chọn một đường phát hành cụ thể.** Bắt đầu từ trigger và artifact cuối cùng; ghi rõ repository, workflow, môi trường và người sở hữu.
2. **Liệt kê mọi trigger và nguồn dữ liệu.** Bao gồm push, pull request/fork, tag, lịch, webhook, API, thao tác thủ công, workflow dùng lại và dependency ngoài.
3. **Đọc workflow cùng các script được gọi.** Lần theo `run`, action/plugin, script tham chiếu, package manager, Dockerfile, IaC, test và lệnh deploy. Theo tiếp các file được sinh hoặc tải về rồi thực thi.
4. **Lập bản đồ môi trường thực thi.** Ghi loại runner, image, user, container, volume, network, cache, workspace và cơ chế dọn dẹp.
5. **Gắn danh tính và quyền cho từng bước.** Ghi token, secret, workload identity, quyền registry, quyền cloud và môi trường có thể truy cập.
6. **Đánh dấu ranh giới và đường dữ liệu.** Xác định đầu vào nào đi từ vùng không đáng tin sang vùng có đặc quyền, nơi dữ liệu được diễn giải và nơi kết quả được sử dụng.
7. **Xác minh bằng cấu hình và bằng chứng vận hành.** Đối chiếu quyền thực tế, log job, runner inventory, audit event, digest và chính sách phê duyệt.
8. **Ghi rủi ro và chủ sở hữu xử lý.** Mỗi phát hiện cần có đường đi cụ thể, điều kiện khai thác, tác động, kiểm soát hiện có, bằng chứng và người chịu trách nhiệm.

Khi kiểm kê được cập nhật, lưu phiên bản workflow và thời điểm khảo sát. Thực hiện lại khi thay đổi runner, action/plugin, quyền token, dependency, trigger, quy trình phát hành hoặc nền tảng CI. Một thay đổi nhỏ trong file workflow có thể mở thêm đường thực thi mới.

## 10. Checklist rà soát

- [ ] Đã liệt kê push, pull request, fork, tag, release, lịch, webhook, API và trigger thủ công.
- [ ] Đã ghi nhận các giá trị đầu vào do người dùng hoặc hệ thống bên ngoài kiểm soát.
- [ ] Đã liệt kê workflow dùng lại, action/plugin, package, image, module và script tải từ bên ngoài.
- [ ] Đã lần theo mọi lệnh shell, script, package hook, test, Dockerfile, IaC và lệnh triển khai.
- [ ] Đã xác định runner, container, user, volume, network, cache và cách làm sạch sau job.
- [ ] Đã gắn danh tính, token, secret và quyền cho từng job hoặc bước có đặc quyền.
- [ ] Đã xác định nơi đầu vào được diễn giải thành lệnh hoặc mã thực thi.
- [ ] Đã đánh dấu ranh giới giữa mã không đáng tin, builder, registry và môi trường triển khai.
- [ ] Đã xác định ai có thể ghi cache/artifact và cách xác minh nội dung trước khi dùng.
- [ ] Đã lưu bằng chứng cho trigger, workflow revision, runner, digest artifact, phê duyệt và hành động triển khai.
- [ ] Đã phân công chủ sở hữu và thời hạn xử lý cho các đường có rủi ro cao.

## 11. Kết quả cần có sau khi kiểm kê

Một bản kiểm kê tốt tạo ra ba sản phẩm liên kết với nhau:

1. **Danh mục điểm tiếp nhận:** tên điểm vào, loại đầu vào, nguồn/chủ thể kiểm soát, cơ chế xác thực và workflow chịu ảnh hưởng.
2. **Danh mục nơi thực thi:** thành phần thực thi, loại mã/lệnh, danh tính, quyền, môi trường, filesystem/network và nguồn nội dung được chạy.
3. **Bản đồ đường đi và ranh giới:** liên kết nguồn đầu vào với nơi thực thi, đầu ra, tài nguyên có thể bị tác động, kiểm soát hiện có và bằng chứng kiểm toán.

Ba sản phẩm này là nền tảng để bước mô hình đe dọa tiếp theo xác định tài sản, tác nhân, đường tấn công và biện pháp giảm thiểu. Khi có thể chỉ ra chính xác đầu vào nào đi đến tiến trình nào, dưới danh tính và quyền nào, nhóm DevSecOps mới có cơ sở để đánh giá rủi ro của toàn bộ pipeline CI/CD.
