# Lập sơ đồ ai có thể đọc, ghi và kích hoạt từng thành phần

Trong module `DEVSECOPS_PIPELINE_SECURITY`, bảo vệ pipeline CI/CD đòi hỏi kiểm soát từ mã nguồn và định nghĩa workflow đến runner, dependency, secret, artifact phát hành và môi trường triển khai. Để biết quyền đã được giới hạn đúng hay chưa, nhóm cần một sơ đồ trả lời được ba câu hỏi cho từng thành phần: **ai có thể đọc, ai có thể ghi hoặc thay đổi, và ai có thể kích hoạt hoạt động trên thành phần đó**.

Sơ đồ quyền giúp phát hiện những đường truy cập gián tiếp mà danh sách vai trò thông thường dễ bỏ sót. Một cộng tác viên có thể không được quyền triển khai production, nhưng nếu họ sửa được workflow được chạy với credential production thì họ có thể tác động đến job triển khai. Một job không được đọc secret trực tiếp nhưng có thể ghi cache mà job phát hành tin cậy sẽ đọc cũng có thể đưa dữ liệu do mình kiểm soát vào quy trình phát hành. Vì vậy, cần lập bản đồ cho cả quyền trực tiếp, quyền kế thừa và đường kích hoạt giữa các thành phần.

## 1. Mục tiêu và phạm vi của sơ đồ quyền

Sơ đồ quyền là mô hình có cấu trúc về các **chủ thể**, **tài nguyên**, **hành động** và **điều kiện** trong pipeline. Nó cho biết một chủ thể có thể làm gì với một tài nguyên, trong ngữ cảnh nào và thông qua đường nào.

| Thành phần của mô hình | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Chủ thể (principal) | Ai hoặc tiến trình nào đang yêu cầu quyền? | Developer, bot cập nhật dependency, workflow job, runner, tài khoản cloud |
| Tài nguyên (resource) | Quyền đang tác động đến thứ gì? | Repository, workflow file, secret, cache, registry, môi trường production |
| Hành động (action) | Chủ thể có thể thực hiện thao tác nào? | Đọc, ghi, sửa, xóa, kích hoạt, phê duyệt, ký, triển khai |
| Điều kiện (condition) | Khi nào quyền có hiệu lực? | Nhánh được bảo vệ, loại sự kiện, môi trường, audience, thời hạn credential |
| Đường truy cập (path) | Quyền được sử dụng trực tiếp hay qua thành phần trung gian? | Người sửa workflow → workflow chạy → job nhận token → registry |
| Bằng chứng (evidence) | Dựa vào đâu để kết luận quyền tồn tại? | Cấu hình ACL, policy, log, cấu hình workflow, kết quả kiểm tra quyền |

Sơ đồ cần bao phủ toàn bộ chuỗi xử lý mã và phát hành, gồm:

- Repository, nhánh, tag, pull request và quy tắc bảo vệ mã nguồn.
- Workflow, reusable workflow, action/plugin và các cơ chế kích hoạt.
- Runner, máy thực thi, workspace, cache và kết nối mạng.
- Registry dependency, image nền, công cụ build và package.
- Secret store, danh tính workload, token và vai trò dịch vụ.
- Artifact, SBOM, provenance, hệ thống ký và registry phát hành.
- Môi trường staging/production, hệ thống phê duyệt và đích triển khai.
- Log, audit trail, hệ thống giám sát và cấu hình quản trị pipeline.

Phạm vi không dừng ở quyền của con người. Mã chạy trong job, bot, workflow được gọi lại, action bên ngoài, runner và danh tính cloud đều có thể là chủ thể có quyền. Một sơ đồ chỉ liệt kê developer và administrator sẽ bỏ qua phần lớn đường truy cập thực tế.

## 2. Phân loại chủ thể và mức độ tin cậy

Trước khi ghi quyền, hãy liệt kê chủ thể có thể tương tác với pipeline. Nên phân biệt danh tính con người với danh tính máy, đồng thời ghi rõ nguồn gốc và mức độ tin cậy của mã mà chủ thể có thể đưa vào.

| Nhóm chủ thể | Ví dụ | Quyền thường cần xem xét |
|---|---|---|
| Người phát triển | Maintainer, developer, reviewer | Đọc mã, tạo nhánh, mở pull request, review, hợp nhất |
| Người quản trị | Repository admin, CI admin, cloud admin | Sửa policy, quản lý runner, secret, role và môi trường |
| Người đóng góp bên ngoài | Contributor từ fork, nhà thầu | Gửi thay đổi, cung cấp dữ liệu đầu vào cho workflow |
| Bot và dịch vụ tự động | Bot cập nhật package, bot release | Mở pull request, tạo tag, cập nhật metadata hoặc phát hành |
| Workflow/job | Job test, build, publish, deploy | Đọc source, chạy lệnh, yêu cầu token, ghi artifact, triển khai |
| Thành phần thực thi | Runner, action, plugin, script | Thực thi mã, đọc workspace, gọi API hoặc truy cập mạng |
| Danh tính nền tảng | OIDC workload identity, service account, cloud role | Truy cập registry, secret store hoặc môi trường đích |
| Dịch vụ bên ngoài | Package registry, artifact registry, hệ thống ký | Cấp dữ liệu, nhận dữ liệu, xác minh hoặc ký artifact |

Không đồng nhất người kích hoạt workflow với danh tính mà job sử dụng. Người mở pull request có thể là tác nhân kích hoạt, trong khi job chạy bằng token do nền tảng cấp. Một workflow có thể dùng tiếp danh tính workload để truy cập cloud. Sơ đồ cần ghi riêng từng danh tính và mối liên hệ giữa chúng.

Mức tin cậy cũng phải gắn với ngữ cảnh. Một contributor có thể đáng tin cậy trong việc gửi đề xuất mã nhưng nội dung pull request vẫn cần được xem là đầu vào chưa được kiểm chứng. Một bot nội bộ có thể được quản lý bởi nhóm nền tảng, nhưng token của bot vẫn có thể bị lạm dụng nếu quyền ghi quá rộng. Đánh giá quyền phải dựa trên khả năng thực tế và điều kiện xác minh, không dựa đơn thuần vào tên chủ thể.

## 3. Chuẩn hóa hành động: đọc, ghi và kích hoạt

Ba nhóm hành động trong đề bài là điểm khởi đầu. Khi lập bản đồ thực tế, nên mở rộng chúng thành các quyền cụ thể để tránh bỏ sót quyền có tác động lớn.

| Nhóm | Hành động cần ghi nhận | Ví dụ trong pipeline |
|---|---|---|
| Đọc | Xem nội dung, tải xuống, liệt kê, truy vấn metadata | Đọc source, tải dependency, lấy artifact, đọc log |
| Ghi | Tạo, sửa, ghi đè, gắn tag, tải lên | Sửa workflow, ghi cache, publish image, cập nhật manifest |
| Xóa | Xóa nhánh, tag, artifact, secret hoặc log | Xóa release, xóa image, xóa bản ghi kiểm toán |
| Kích hoạt | Khởi chạy workflow, job hoặc triển khai | Mở pull request, push tag, gọi API dispatch, nhấn nút chạy |
| Phê duyệt | Cho phép vượt qua điều kiện kiểm soát | Approve deployment, chấp thuận ngoại lệ security gate |
| Thực thi | Chạy script, action hoặc công cụ | Thực thi build script, test, migration hoặc deploy command |
| Cấp/đổi danh tính | Nhận token, assume role, trao đổi credential | Lấy OIDC token, assume cloud role, yêu cầu registry credential |
| Ký/xác nhận | Tạo chữ ký hoặc attestation | Ký artifact, ký provenance, xác nhận nguồn gốc build |
| Quản trị | Thay đổi policy hoặc cấp quyền cho chủ thể khác | Thêm người vào nhóm admin, sửa branch protection, đổi trust policy |

Đặc biệt, **kích hoạt** không chỉ là quyền nhấn nút chạy workflow. Nó còn bao gồm khả năng tạo sự kiện tự động như push, tạo tag, mở pull request, cập nhật release, gọi workflow khác hoặc gửi sự kiện đến API. Người có quyền kích hoạt có thể kiểm soát thời điểm và một phần dữ liệu đầu vào của job. Nếu job đó có đặc quyền, quyền kích hoạt trở thành một đường tiếp cận gián tiếp đến tài nguyên nhạy cảm.

Quyền ghi cũng cần tách chi tiết. Ghi một artifact mới vào vùng tạm của lần build không tương đương với ghi đè tag production, xóa image cũ hoặc thay đổi cấu hình registry. Tương tự, quyền sửa file ứng dụng không đồng nghĩa với quyền sửa workflow hay policy bảo vệ nhánh.

## 4. Lập danh mục tài nguyên theo từng giai đoạn

Mỗi tài nguyên cần có định danh đủ cụ thể để kiểm tra quyền. Tránh ghi chung chung như “repository” hoặc “cloud”; hãy xác định repository nào, nhánh nào, registry nào, namespace nào và môi trường nào.

| Giai đoạn | Tài nguyên cần đưa vào sơ đồ | Quyền nhạy cảm cần tìm |
|---|---|---|
| Mã nguồn | Repository, nhánh bảo vệ, tag, pull request, CODEOWNERS | Sửa workflow, thay đổi policy, hợp nhất, tạo tag phát hành |
| Điều phối | Workflow file, reusable workflow, action/plugin, secret mapping | Kích hoạt job đặc quyền, thay đổi điều kiện, truyền dữ liệu giữa job |
| Runner | Runner group, máy/VM, workspace, cache, network | Gửi job đến runner tin cậy, đọc file còn sót, ghi cache dùng chung |
| Dependency | Package registry, container registry, lockfile, image nền | Thay package, đổi tag, thêm nguồn tải hoặc công cụ build |
| Secret và danh tính | Secret store, OIDC provider, trust policy, service account | Đọc secret, yêu cầu token, assume role, thay đổi audience/claim policy |
| Build và kiểm tra | Build output, test report, SBOM, scan result | Giả mạo kết quả, bỏ qua gate, thay đầu ra trước khi ký |
| Phát hành | Artifact registry, tag, digest, signing key, attestation | Publish, ghi đè, xóa, ký artifact hoặc sửa provenance |
| Triển khai | Environment, deployment controller, cluster/project, config | Approve, deploy, thay cấu hình, rollback hoặc xóa tài nguyên |
| Kiểm toán | Log store, audit events, policy history | Sửa/xóa log, tắt audit, thay retention hoặc quyền đọc log |

Một tài nguyên có thể có nhiều lớp quyền. Ví dụ, container registry có quyền đăng nhập, đọc image, đẩy image, thay tag, xóa image và quản trị policy. Một tài khoản chỉ cần tải image để triển khai không nên có quyền đẩy hoặc xóa image.

## 5. Tạo ma trận chủ thể – tài nguyên – hành động

Ma trận quyền là cách đơn giản để bắt đầu. Hàng biểu diễn chủ thể, cột biểu diễn tài nguyên; mỗi ô ghi hành động được phép và điều kiện áp dụng. Dùng `R` cho đọc, `W` cho ghi, `T` cho kích hoạt, `A` cho phê duyệt, `X` cho thực thi và `M` cho quản trị. Ký hiệu `—` nghĩa là không có quyền được cấp theo thiết kế.

Ví dụ rút gọn cho một repository có pipeline build và phát hành:

| Chủ thể | Source repository | Workflow | Runner/cache | Secret phát hành | Artifact registry | Production |
|---|---|---|---|---|---|---|
| Contributor từ fork | R/T qua pull request | Không sửa workflow tin cậy | X trên runner cô lập, cache riêng | — | — | — |
| Maintainer | R/W theo nhánh được phép | W qua review bảo vệ | Không truy cập runner trực tiếp | Không đọc mặc định | Quyền theo nhiệm vụ | A nếu thuộc nhóm phê duyệt |
| Job kiểm thử | R | X workflow đã được chấp thuận | X, W cache phân vùng | — | — | — |
| Job phát hành | R | X theo sự kiện release | X trên runner tin cậy | Nhận credential ngắn hạn theo policy | W vào vùng release được phép | — |
| Job triển khai | — hoặc R metadata | X deployment workflow | X trên runner triển khai | Nhận danh tính triển khai riêng | R theo digest | W trong phạm vi ứng dụng/môi trường |
| CI administrator | M theo phạm vi quản trị | M | M runner policy | M cấu hình secret | M policy registry | Không tự động có quyền ứng dụng |

Ma trận này chỉ minh họa cách biểu diễn. Khi áp dụng, thay các ô tổng quát bằng tài nguyên và hành động cụ thể, ví dụ `R: repository/app@main`, `W: registry/app/releases`, `T: workflow/release.yml` hoặc `A: environment/production`. Ghi điều kiện bên cạnh quyền, chẳng hạn chỉ khi tag được ký, nhánh đã được bảo vệ hoặc có phê duyệt độc lập.

Không nên dùng một dấu `RW` duy nhất nếu thao tác đọc và ghi có rủi ro khác nhau. Cũng không nên ghi “admin” mà không nêu phạm vi: quyền quản trị repository, runner, registry và cloud là các quyền khác nhau. Mục tiêu là để reviewer có thể nhìn vào một ô và hiểu chính xác chủ thể có thể làm gì.

## 6. Vẽ đường kích hoạt và quyền gián tiếp

Ma trận cho biết quyền theo từng cặp chủ thể – tài nguyên, nhưng chưa thể hiện đầy đủ cách một quyền dẫn đến quyền khác. Vì vậy, cần bổ sung sơ đồ luồng kích hoạt và đường truy cập gián tiếp.

```mermaid
flowchart TD
    U[Contributor / Maintainer / Bot] -->|Tạo sự kiện| E[Repository event]
    E -->|Kích hoạt| W[Workflow definition]
    W -->|Chọn job và quyền| J[CI job]
    J -->|Thực thi mã| R[Runner]
    R -->|Đọc dependency| P[Package registry]
    J -->|Yêu cầu danh tính| I[OIDC / Service identity]
    I -->|Credential giới hạn| S[Secret hoặc cloud service]
    J -->|Tạo và ghi| A[Artifact registry]
    A -->|Đọc theo digest| D[Deployment job]
    D -->|Sau gate và approval| T[Production environment]
    J -->|Ghi cache| C[Build cache]
    C -->|Được job sau đọc| D
```

Mỗi mũi tên cần có nhãn mô tả hành động, danh tính sử dụng và điều kiện. Ví dụ, “Contributor → Repository event” có thể là quyền mở pull request; “Repository event → Workflow” là điều kiện kích hoạt; “Workflow → CI job” quyết định job và quyền token; “CI job → OIDC” là quyền yêu cầu danh tính; “OIDC → cloud service” là trust policy của nhà cung cấp.

Các đường gián tiếp cần được kiểm tra kỹ:

**Có thể sửa rồi kích hoạt.** Một người có thể sửa script hoặc workflow, sau đó kích hoạt workflow bằng pull request hoặc push. Nếu workflow chạy với quyền cao hơn quyền của người sửa, đường kết hợp này có thể vượt qua ranh giới dự kiến. Cần kiểm tra ai review thay đổi, sự kiện nào chạy workflow và job nào nhận credential.

**Có thể ghi dữ liệu mà job tin cậy sẽ đọc.** Chủ thể không có quyền publish artifact vẫn có thể ghi cache, file trung gian hoặc output được job phát hành sử dụng. Đây là đường đầu độc dữ liệu. Cần phân vùng dữ liệu theo mức tin cậy, xác minh nội dung và tránh dùng chung workspace/cache giữa job không tin cậy và job phát hành.

**Có thể kích hoạt job có secret.** Người dùng không đọc được secret trực tiếp nhưng có thể khiến workflow chạy mã do họ kiểm soát trong job được cấp secret. Nếu không tách job hoặc giới hạn sự kiện, khả năng kích hoạt trở thành khả năng sử dụng secret gián tiếp.

**Có thể thay đổi tham chiếu artifact.** Một chủ thể có thể không có quyền triển khai nhưng có quyền thay tag mà deployment workflow dùng. Khi đó deployment có thể lấy nội dung khác với artifact đã kiểm thử. Cần triển khai theo digest và bảo vệ quyền thay đổi tag.

**Có thể sửa policy cấp quyền.** Người không có quyền đọc production secret nhưng có thể sửa trust policy, nhóm được phép truy cập hoặc cấu hình môi trường có thể tự tạo đường để nhận credential. Quyền quản trị policy phải được xem như quyền đặc biệt và cần audit độc lập.

## 7. Tính quyền hiệu lực từ cấu hình và quan hệ kế thừa

Quyền hiệu lực là tổng hợp của quyền trực tiếp, quyền kế thừa, quyền do workflow cấp và quyền có thể đạt được thông qua các đường gián tiếp. Khi lập sơ đồ, không chỉ đọc ACL ở một nơi.

Ví dụ, một job có thể nhận quyền từ nhiều lớp:

1. Quyền mặc định của repository hoặc tổ chức.
2. Quyền token mặc định của workflow.
3. Quyền được khai báo hoặc giới hạn riêng ở job.
4. Credential được lưu trong secret store hoặc lấy qua OIDC.
5. Quyền của service account hoặc cloud role sau khi đổi token.
6. Quyền mạng và filesystem của runner.
7. Quyền được kế thừa bởi tiến trình con hoặc action được gọi trong job.

Nếu một lớp cấp quyền rộng hơn lớp còn lại, lớp giới hạn có thể không đủ để thu hẹp toàn bộ quyền. Cần xác minh quy tắc ưu tiên thực tế của nền tảng. Với reusable workflow, hãy kiểm tra quyền của caller, quyền được truyền sang callee, secret được truyền rõ ràng hay kế thừa, và các hành động mà workflow dùng lại thực hiện. Không mặc định rằng workflow được gọi có cùng mức tin cậy với workflow gọi nó.

Đối với OIDC hoặc cơ chế liên kết danh tính, ghi lại đầy đủ các claim được kiểm tra: issuer, subject, audience, repository, ref, workflow, environment và các điều kiện bổ sung mà nền tảng cung cấp. Trust policy quá rộng, chẳng hạn chấp nhận mọi nhánh hoặc mọi workflow trong một tổ chức, có thể khiến một job không phù hợp nhận được vai trò cloud nhạy cảm.

Quyền thực thi cũng là quyền đọc/ghi trên tài nguyên có thể truy cập từ runner. Nếu script chạy dưới tài khoản có thể đọc file chứa credential, script có thể đọc credential dù workflow không có bước “read secret” rõ ràng. Khi mô hình hóa, xem xét quyền của tiến trình thực tế trên filesystem, mạng, socket và metadata service, không chỉ các dòng cấu hình khai báo secret.

## 8. Đánh giá các quyền có tác động cao

Sau khi điền ma trận và sơ đồ, hãy ưu tiên rà soát những quyền có thể thay đổi đường đi của mã hoặc tạo ra bản phát hành.

| Quyền cần ưu tiên | Vì sao nhạy cảm | Kiểm soát nên có |
|---|---|---|
| Sửa workflow hoặc script build | Có thể thay đổi lệnh và quyền mà job sử dụng | Review bắt buộc, bảo vệ file nhạy cảm, kiểm tra diff |
| Kích hoạt job có credential | Có thể làm mã đầu vào chạy trong ngữ cảnh đặc quyền | Phân loại sự kiện, tách job và giới hạn điều kiện chạy |
| Quản trị runner tin cậy | Có thể thay môi trường thực thi hoặc đọc dữ liệu tồn dư | Giới hạn nhóm quản trị, runner tạm thời, audit thay đổi |
| Đọc secret hoặc yêu cầu danh tính cloud | Có thể truy cập hệ thống bên ngoài CI | Credential ngắn hạn, scope hẹp, trust policy theo claim |
| Ghi cache dùng chung | Có thể đầu độc dữ liệu được job khác tin cậy | Cache riêng theo mức tin cậy và xác minh nội dung |
| Publish hoặc thay tag artifact | Có thể thay đổi nội dung được triển khai | Registry bất biến, quyền ghi giới hạn, triển khai theo digest |
| Ký artifact hoặc provenance | Có thể tạo bằng chứng giả về nguồn gốc | Tách quyền ký, xác minh build identity, bảo vệ khóa |
| Approve hoặc triển khai production | Có thể thay đổi hệ thống đang vận hành | Phê duyệt độc lập, role theo môi trường, audit sau triển khai |
| Sửa policy hoặc xóa audit log | Có thể làm suy yếu kiểm soát và che dấu hành động | Tách vai trò, lưu log bên ngoài phạm vi quản trị pipeline |

Đặc biệt chú ý các chủ thể có thể vừa thay đổi workflow vừa phê duyệt triển khai hoặc quản trị trust policy. Việc một người nắm nhiều quyền không tự động là sai, nhưng cần xem xét khả năng tự đề xuất, tự phê duyệt và tự thực thi một thay đổi nhạy cảm mà không có kiểm soát độc lập.

## 9. Quy trình lập và xác minh sơ đồ quyền

Có thể thực hiện theo quy trình sau cho từng repository hoặc sản phẩm:

1. **Chốt phạm vi:** xác định repository, workflow, runner pool, registry, secret store và môi trường đích nằm trong sơ đồ.
2. **Liệt kê chủ thể:** lấy danh sách người, nhóm, bot, workflow identity, service account và dịch vụ ngoài.
3. **Liệt kê tài nguyên:** ghi định danh cụ thể, chủ sở hữu, môi trường và mức độ nhạy cảm.
4. **Thu thập quyền trực tiếp:** đọc ACL, role, policy, cấu hình workflow, branch protection, environment rule và registry permission.
5. **Ghi hành động:** phân biệt read, write, delete, trigger, approve, execute, assume identity, sign và administer.
6. **Lần theo quyền gián tiếp:** theo dõi đường sửa → kích hoạt → thực thi → nhận credential → ghi artifact → triển khai; kiểm tra cả cache và output giữa job.
7. **Xác minh điều kiện:** kiểm tra nhánh, tag, claim OIDC, runner label, environment và thời hạn credential thực tế.
8. **Đối chiếu log:** xác nhận ai đã dùng quyền, thời điểm, tài nguyên và kết quả; điều tra quyền được cấp nhưng không có lý do nghiệp vụ.
9. **Đánh giá rủi ro và xử lý:** thu hẹp quyền, tách vai trò, thêm phê duyệt, cô lập dữ liệu hoặc bổ sung kiểm chứng.
10. **Gắn chủ sở hữu và lịch rà soát:** chỉ định người chịu trách nhiệm cho từng tài nguyên và cập nhật sơ đồ khi pipeline thay đổi.

Nên kết hợp cấu hình khai báo với bằng chứng vận hành. Cấu hình cho biết quyền dự kiến; log cho biết quyền đã được sử dụng. Kiểm tra thủ công hoặc thử nghiệm quyền trong môi trường an toàn có thể xác nhận các giả định mà tài liệu cấu hình chưa làm rõ. Không thực hiện thử quyền phá hoại trên production chỉ để hoàn thiện sơ đồ.

## 10. Ví dụ hoàn chỉnh: từ pull request đến triển khai

Giả sử repository `payments-api` có workflow kiểm thử, build, phát hành và triển khai. Nhóm cần xác định ai có thể làm thay đổi production.

**Bước 1 – Nguồn mã:** Contributor từ fork có thể mở pull request và cung cấp nội dung mã. Họ không được sửa trực tiếp nhánh chính. Maintainer có thể review và hợp nhất sau khi các kiểm tra bắt buộc đạt. Workflow file và script phát hành được bảo vệ bằng review của nhóm sở hữu nền tảng.

**Bước 2 – Kích hoạt:** Pull request chạy job kiểm thử không có secret và dùng runner tạm thời. Push vào nhánh chính kích hoạt build tin cậy. Tag phát hành đã được bảo vệ kích hoạt job publish. Workflow triển khai production chỉ được kích hoạt sau khi artifact hợp lệ và có phê duyệt môi trường.

**Bước 3 – Runner và dependency:** Job kiểm thử chạy trong runner dành cho mã chưa tin cậy; job build và publish dùng runner tin cậy riêng. Cache của pull request không được đọc bởi job publish. Dependency được lấy từ lockfile và registry được phê duyệt. Người quản trị runner không đồng thời được tự ý thay đổi chính sách phê duyệt production.

**Bước 4 – Secret và danh tính:** Job kiểm thử không có quyền đọc secret phát hành. Job publish yêu cầu OIDC token với claim giới hạn theo repository, workflow và tag phát hành. Cloud role chỉ cho phép ghi vào vùng registry của ứng dụng. Job deploy dùng danh tính riêng, chỉ đọc artifact và cập nhật tài nguyên production đã định danh.

**Bước 5 – Artifact và triển khai:** Registry chỉ cho phép job publish ghi artifact. Sau khi ký và tạo provenance, artifact được định danh bằng digest. Job deploy đọc đúng digest đó, kiểm tra bằng chứng và security gate, sau đó chờ approver thuộc nhóm được phép. Người approve không có quyền thay đổi artifact hoặc sửa workflow trong cùng quy trình phê duyệt.

Đường truy cập có rủi ro cần ngăn là: Contributor sửa script trong pull request → job có secret chạy script đó → secret được dùng để ghi registry → tag được thay đổi → production triển khai nội dung ngoài dự kiến. Ma trận và sơ đồ cho thấy phải có nhiều kiểm soát: pull request không nhận secret, job publish chỉ chạy từ sự kiện tin cậy, registry chỉ nhận artifact từ danh tính hợp lệ, deployment xác minh digest và phê duyệt độc lập.

## 11. Mẫu ghi nhận quyền cho từng tài nguyên

Để sơ đồ có thể bảo trì, mỗi tài nguyên nên có một bản ghi ngắn với các trường thống nhất. Có thể lưu trong hệ thống quản lý cấu hình hoặc kho tài liệu bảo mật của nhóm.

| Trường | Nội dung cần ghi |
|---|---|
| Resource ID | Định danh đầy đủ, ví dụ `repo/payments-api/workflow/release.yml` |
| Resource owner | Nhóm chịu trách nhiệm và người liên hệ |
| Environment / trust level | Public, internal, build-trusted, release hoặc production |
| Principals | Người, nhóm, bot, job hoặc service identity có liên quan |
| Actions | Read, write, delete, trigger, approve, execute, sign, administer |
| Conditions | Nhánh, tag, event, claim, audience, thời hạn hoặc phê duyệt |
| Access path | Trực tiếp hay qua workflow, runner, token hoặc service khác |
| Evidence | Policy/ACL, cấu hình workflow, log hoặc kết quả xác minh |
| Risk and control | Rủi ro chính, biện pháp giảm thiểu và ngoại lệ hiện có |
| Review | Ngày rà soát, người rà soát và sự kiện cần cập nhật tiếp theo |

Ví dụ một bản ghi ở dạng bảng:

| Resource ID | Principal | Action | Condition | Evidence |
|---|---|---|---|---|
| `registry/payments-api/releases` | `job/publish` | Write | Tag release hợp lệ; provenance đạt | Role binding và log push image |
| `registry/payments-api/releases` | `job/deploy-prod` | Read | Digest nằm trong release đã duyệt | Registry policy và log pull |
| `environment/production` | `group/release-approvers` | Approve | Có release request và security gate đạt | Environment rule và approval audit |
| `environment/production` | `job/deploy-prod` | Deploy | Sau approval; role ngắn hạn | Cloud IAM policy và deployment log |

Nếu một quyền chưa xác định được chủ sở hữu hoặc bằng chứng, ghi rõ là chưa xác minh. Không tự kết luận “không có quyền” chỉ vì chưa tìm thấy cấu hình. Thiếu dữ liệu là một phát hiện cần xử lý.

## 12. Duy trì sơ đồ khi pipeline thay đổi

Quyền pipeline thay đổi theo người dùng, workflow, công cụ và kiến trúc. Sơ đồ cần được cập nhật khi:

- Thêm repository, workflow, reusable workflow hoặc action mới.
- Thay đổi trigger, điều kiện chạy, quyền token hoặc dữ liệu giữa job.
- Thêm runner group, runner dài hạn, cache hoặc kết nối mạng.
- Thêm registry, dependency source, secret, service account hoặc OIDC trust rule.
- Thay đổi cách ký, lưu artifact, tạo provenance hoặc promote release.
- Thêm môi trường, deployment controller, approver hoặc quyền production.
- Thay đổi vai trò quản trị hoặc cơ chế lưu audit log.

Nên đưa việc rà soát quyền vào quy trình review thay đổi hạ tầng và workflow. Với thay đổi có thể mở rộng quyền, yêu cầu chủ sở hữu tài nguyên xác nhận tác động trước khi hợp nhất. Định kỳ so sánh danh sách quyền được cấu hình với log sử dụng để phát hiện quyền thừa, tài khoản không còn hoạt động và đường truy cập không có chủ sở hữu.

Các ngoại lệ cần có lý do, người chấp thuận, phạm vi, thời hạn hết hiệu lực và bằng chứng kiểm toán. Quyền tạm thời nên tự hết hạn hoặc được rà soát trước khi gia hạn. Khi nhân sự rời nhóm hoặc bot ngừng hoạt động, thu hồi token, role binding, deploy key và quyền quản trị tương ứng.

## 13. Checklist rà soát

- [ ] Đã liệt kê cả con người, bot, workflow/job, runner, action và service identity chưa?
- [ ] Đã định danh cụ thể repository, workflow, runner, cache, secret, registry và môi trường chưa?
- [ ] Đã phân biệt quyền đọc, ghi, xóa, kích hoạt, phê duyệt, thực thi, ký và quản trị chưa?
- [ ] Đã ghi rõ sự kiện nào có thể kích hoạt job có đặc quyền chưa?
- [ ] Đã xác định ai có thể sửa workflow, script build và điều kiện bảo vệ chưa?
- [ ] Đã lần theo đường quyền gián tiếp qua runner, cache, output, token và reusable workflow chưa?
- [ ] Đã kiểm tra quyền hiệu lực sau khi tổng hợp policy tổ chức, repository, workflow, job và cloud role chưa?
- [ ] Đã xác minh trust policy OIDC theo repository, ref, workflow, environment và audience chưa?
- [ ] Đã tách quyền publish artifact khỏi quyền đọc và triển khai artifact chưa?
- [ ] Đã tách quyền phê duyệt khỏi quyền thay đổi artifact hoặc policy chưa?
- [ ] Mỗi quyền nhạy cảm có chủ sở hữu, điều kiện, bằng chứng và lịch rà soát chưa?
- [ ] Log có thể xác định ai đã kích hoạt và sử dụng quyền trên từng tài nguyên không?

Một sơ đồ quyền tốt giúp nhóm truy ngược từ bất kỳ artifact hoặc lần triển khai nào đến chủ thể đã kích hoạt, workflow đã chạy, runner đã thực thi và danh tính đã truy cập tài nguyên. Khi ma trận quyền, đường kích hoạt và bằng chứng kiểm toán được duy trì cùng nhau, nhóm có thể phát hiện quyền vượt mức cần thiết trước khi nó trở thành đường xâm nhập vào pipeline hoặc production.
