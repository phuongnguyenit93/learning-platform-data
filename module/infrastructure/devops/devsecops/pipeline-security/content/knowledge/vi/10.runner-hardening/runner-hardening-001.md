# Máy chạy được quản lý và máy chạy tự quản có trách nhiệm bảo vệ khác nhau

## Mục tiêu và phạm vi

Runner là nơi pipeline CI/CD thực thi mã nguồn, script build, action, plugin, công cụ kiểm thử và các bước đóng gói. Vì runner xử lý cả mã do pull request đề xuất lẫn credential dùng để truy cập hệ thống, mức độ bảo vệ của máy chạy ảnh hưởng trực tiếp tới bí mật, tính toàn vẹn và khả năng phát hành phần mềm.

Tổ chức có thể dùng **managed runner** do nhà cung cấp nền tảng CI vận hành, hoặc **self-hosted runner** do chính tổ chức triển khai và quản lý. Hai mô hình có cách phân chia trách nhiệm khác nhau. Với managed runner, nhà cung cấp thường chịu trách nhiệm cho phần hạ tầng và vòng đời máy nền theo hợp đồng dịch vụ; khách hàng vẫn chịu trách nhiệm về workflow, quyền job, secret, dữ liệu và lựa chọn runner. Với self-hosted runner, tổ chức phải quản lý thêm hệ điều hành, image, runtime, mạng, danh tính máy, cập nhật, cô lập, giám sát và xử lý sự cố.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào việc hiểu và vận hành ranh giới trách nhiệm giữa hai loại runner. Mục tiêu là chọn mô hình phù hợp với mức tin cậy và yêu cầu vận hành, đồng thời bảo đảm mỗi runner pool có chính sách phù hợp với loại mã được thực thi và quyền mà job được nhận.

Sau khi học, người học có thể:

- Phân biệt managed runner và self-hosted runner theo trách nhiệm bảo vệ thực tế.
- Xác định ranh giới trách nhiệm giữa nhà cung cấp CI, đội nền tảng và nhóm ứng dụng.
- Đánh giá rủi ro khi chạy mã không tin cậy trên runner có quyền truy cập nội bộ.
- Thiết kế runner pool theo mức tin cậy, quyền truy cập và loại workload.
- Bảo vệ vòng đời runner, image, hệ điều hành, runtime, mạng và danh tính máy.
- Kiểm soát secret, token, workspace, cache và dữ liệu còn sót lại sau job.
- Xây dựng giám sát, audit, kiểm thử và quy trình ứng phó sự cố cho từng mô hình.
- Chọn mô hình runner dựa trên yêu cầu bảo mật, chi phí, khả năng kiểm soát và năng lực vận hành.

## 1. Runner là ranh giới thực thi của pipeline

### 1.1. Runner thực sự làm gì?

Runner nhận job từ bộ điều phối CI và thực thi các bước đã khai báo. Trong quá trình đó, nó có thể:

- Checkout mã nguồn và tải dependency.
- Chạy script, compiler, test framework và action.
- Truy cập secret được cấp cho job.
- Gọi API, registry hoặc dịch vụ cloud.
- Tạo artifact, image, SBOM và metadata.
- Gửi log, kết quả kiểm tra và trạng thái về nền tảng CI.
- Sử dụng workspace, cache, container runtime và tài nguyên máy.

Một runner vì vậy không chỉ là máy tính thực hiện build. Nó là môi trường có thể xử lý dữ liệu nhạy cảm và thực thi mã từ nhiều nguồn. Nếu runner bị chiếm quyền, tác nhân có thể đọc credential đang khả dụng, sửa artifact, can thiệp job tiếp theo hoặc dùng kết nối mạng của máy để truy cập hệ thống khác.

### 1.2. Job có thể chứa mã không đáng tin

Mã được thực thi trên runner có thể đến từ:

- Pull request của thành viên nội bộ.
- Pull request từ fork hoặc contributor bên ngoài.
- Script build được sửa trong cùng pull request.
- Dependency có script cài đặt.
- Action hoặc plugin bên thứ ba.
- Container image và tool được tải khi job chạy.
- Tệp cấu hình do người dùng hoặc hệ thống bên ngoài tạo.

Không nên đánh giá độ tin cậy chỉ theo việc repository thuộc tổ chức. Một pull request chưa review có thể thay đổi workflow, build script hoặc dependency. Một package đã được phê duyệt cũng có thể bị xâm phạm ở upstream.

Mỗi job cần có trust level được xác định từ nguồn mã, trạng thái review, danh tính caller, loại sự kiện và quyền được cấp. Runner pool phải phù hợp với trust level đó.

### 1.3. Những tài sản runner có thể làm lộ hoặc tác động

| Tài sản | Ví dụ | Tác động khi runner bị xâm phạm |
|---|---|---|
| Credential | Job token, cloud token, SSH key | Truy cập repository, cloud hoặc registry |
| Workspace | Source tree, file cấu hình, artifact tạm | Đọc hoặc sửa dữ liệu build |
| Cache | Dependency cache, build cache | Đầu độc dữ liệu được job khác sử dụng |
| Process và runtime | Docker daemon, container runtime, agent | Thoát khỏi vùng cô lập hoặc điều khiển host |
| Network access | Private endpoint, internal API | Di chuyển ngang sang hệ thống khác |
| Machine identity | Instance role, service account | Sử dụng quyền của runner |
| Artifact | Binary, image, package | Thay đổi nội dung trước publish |
| Log và telemetry | Command output, test report | Làm lộ dữ liệu hoặc che giấu hoạt động |

### 1.4. Runner là một phần của chuỗi nguồn gốc bản dựng

Provenance của artifact thường cần xác định builder nào đã thực thi quy trình. Nếu runner image, workflow hoặc danh tính máy không được quản lý, việc chứng minh nguồn gốc artifact sẽ yếu đi.

Cần có khả năng liên kết:

- Repository và commit.
- Workflow và phiên bản workflow.
- Job/run ID.
- Runner pool và image/version.
- Builder identity.
- Dependency và công cụ build.
- Artifact digest.
- Attestation hoặc metadata được ký.

Một artifact có chữ ký không tự chứng minh runner an toàn. Chính sách xác minh cần đánh giá builder identity và môi trường build có thuộc phạm vi tin cậy hay không.

## 2. Phân biệt managed runner và self-hosted runner

### 2.1. Managed runner

Managed runner là máy hoặc môi trường thực thi do nhà cung cấp nền tảng CI cung cấp và vận hành. Tổ chức gửi job tới loại runner hoặc pool được nhà cung cấp hỗ trợ; nhà cung cấp quản lý một phần hoặc phần lớn hạ tầng máy nền.

Tùy dịch vụ và cấu hình, nhà cung cấp có thể chịu trách nhiệm:

- Cung cấp compute và lớp ảo hóa.
- Khởi tạo và hủy máy thực thi.
- Duy trì image runner chuẩn.
- Cập nhật một phần hệ điều hành và công cụ nền.
- Quản lý dịch vụ điều phối runner.
- Cô lập workload giữa khách hàng theo cam kết dịch vụ.
- Theo dõi tính sẵn sàng của nền tảng.

Phạm vi cụ thể khác nhau giữa nhà cung cấp, loại runner, runner tiêu chuẩn và runner chuyên dụng. Không mặc định rằng mọi managed runner đều dùng máy mới cho mỗi job, có cùng mức cô lập hoặc tự động cập nhật mọi công cụ.

Tổ chức vẫn phải quản lý:

- Workflow và mã được thực thi.
- Quyền job và token.
- Secret được cấp.
- Action, plugin, dependency và container image.
- Runner selection và trust policy.
- Artifact, cache và dữ liệu đầu ra.
- Điều kiện truy cập môi trường và deployment.
- Các cấu hình tùy chỉnh mà nền tảng cho phép.

Managed không có nghĩa là mọi rủi ro của job được nhà cung cấp xử lý.

### 2.2. Self-hosted runner

Self-hosted runner là máy hoặc môi trường thực thi do tổ chức triển khai và chịu trách nhiệm vận hành. Nó có thể chạy trên máy vật lý, VM, container, Kubernetes hoặc nền tảng compute khác.

Tổ chức thường chịu trách nhiệm cho:

- Cấp phát và hủy máy.
- Hệ điều hành, kernel, runtime và package.
- Runner agent và phiên bản tương thích.
- Image nền và quy trình cập nhật.
- Mạng, firewall, proxy, DNS và egress.
- Machine identity, service account và quyền cloud.
- Cô lập job, workspace, volume và cache.
- Chống malware, giám sát host và lưu audit.
- Scaling, capacity, cleanup và phục hồi.
- Incident response ở host và hạ tầng liên quan.

Nhà cung cấp nền tảng CI vẫn có thể quản lý bộ điều phối, API và giao thức kết nối, nhưng tổ chức quản lý máy thực thi phải chịu trách nhiệm với cấu hình và vận hành máy đó.

### 2.3. Bảng phân chia trách nhiệm

| Lớp | Managed runner | Self-hosted runner |
|---|---|---|
| Compute/host provisioning | Thường do nhà cung cấp | Tổ chức |
| Hypervisor và hạ tầng nền | Theo cam kết nhà cung cấp | Tổ chức hoặc nhà cung cấp hạ tầng mà tổ chức thuê |
| OS và base image | Tùy dịch vụ; cần xác minh phạm vi cập nhật | Tổ chức |
| Runner agent | Thường do nền tảng quản lý hoặc cung cấp cơ chế cập nhật | Tổ chức theo dõi và cập nhật |
| Workflow và script | Tổ chức | Tổ chức |
| Job permissions và token | Tổ chức cấu hình | Tổ chức cấu hình |
| Secret và credential | Tổ chức quản lý quyền cấp | Tổ chức quản lý quyền cấp |
| Action và dependency | Tổ chức chọn và pin | Tổ chức chọn và pin |
| Network egress | Theo khả năng cấu hình của dịch vụ | Tổ chức thiết kế và vận hành |
| Workspace và cleanup | Tùy cơ chế runner của nhà cung cấp | Tổ chức |
| Isolation giữa job | Xác minh theo cam kết và loại runner | Tổ chức thiết kế, kiểm thử |
| Monitoring host | Phụ thuộc telemetry nhà cung cấp | Tổ chức |
| Incident response | Chia sẻ theo phạm vi nền tảng và job | Tổ chức xử lý host, job và mạng |
| Audit và compliance evidence | Kết hợp báo cáo nhà cung cấp và cấu hình khách hàng | Tổ chức thu thập, bổ sung bằng chứng nhà cung cấp hạ tầng nếu có |

Bảng này là mô hình trách nhiệm chung. Hợp đồng dịch vụ, tài liệu bảo mật và cấu hình cụ thể là nguồn xác định ranh giới thực tế.

### 2.4. Managed runner vẫn cần cấu hình an toàn

Ngay cả khi nhà cung cấp quản lý host, một workflow có thể:

- Cấp token quyền ghi cho job kiểm thử.
- Chạy action không được pin.
- Đưa secret production vào pull request.
- Tải script từ URL không xác minh.
- Upload artifact không kiểm tra digest.
- Dùng cache chung giữa job khác mức tin cậy.
- Chọn runner có quyền truy cập mạng riêng nếu dịch vụ hỗ trợ.

Nhà cung cấp không thể thay tổ chức quyết định các quyền và hành vi nghiệp vụ này. Bảo mật managed runner vẫn bắt đầu từ workflow, identity, secret và artifact policy.

### 2.5. Self-hosted runner không mặc nhiên an toàn hơn

Self-hosted runner có thể giúp dùng private network, công cụ nội bộ hoặc cấu hình phần cứng đặc biệt. Tuy nhiên, quyền kiểm soát cao hơn cũng đi kèm trách nhiệm lớn hơn.

Nếu runner dùng chung lâu dài, có quyền mạng rộng, giữ credential trên host và chạy cả pull request không tin cậy, nó có thể tạo ra rủi ro lớn hơn managed runner có cơ chế hủy sau job.

Chỉ chọn self-hosted khi tổ chức có năng lực vận hành các kiểm soát cần thiết và có lý do rõ ràng như yêu cầu mạng, phần cứng, tuân thủ, dữ liệu hoặc tích hợp nội bộ.

## 3. Xác định ranh giới trách nhiệm và trust model

### 3.1. Lập sơ đồ các bên

Với managed runner, sơ đồ trách nhiệm thường gồm:

- Nhà cung cấp CI: nền tảng điều phối và phần hạ tầng máy chạy theo dịch vụ.
- Tổ chức: cấu hình runner pool, workflow, quyền và secret.
- Nhóm ứng dụng: mã nguồn, dependency và logic build.
- Nhóm bảo mật: tiêu chuẩn, threat model và kiểm tra.
- Nhóm phát hành: artifact, approval và deployment.

Với self-hosted runner, bổ sung:

- Đội compute/cloud: VM, network, image và machine identity.
- Đội endpoint/platform: OS, agent, EDR và patch.
- Đội runner operations: đăng ký, scaling, cleanup và pool assignment.
- Đội mạng: firewall, proxy, DNS và egress policy.

Một người hoặc nhóm có thể đảm nhiệm nhiều vai trò, nhưng trách nhiệm cần được ghi rõ để không có lớp nào bị bỏ trống.

### 3.2. Xác định trust boundary

Các ranh giới quan trọng gồm:

1. Từ nền tảng CI tới máy runner.
2. Từ workflow điều phối tới job thực thi.
3. Từ mã pull request tới môi trường có secret.
4. Giữa job không tin cậy và job phát hành.
5. Giữa container và host.
6. Giữa runner và mạng nội bộ.
7. Giữa runner và cloud metadata/service identity.
8. Giữa workspace/cache của các job.
9. Từ build environment tới artifact registry.
10. Từ artifact registry tới môi trường triển khai.

Với mỗi ranh giới, xác định dữ liệu đi qua, principal, credential, policy và bằng chứng. Không coi container boundary là ranh giới bảo mật đủ mạnh nếu container có thể truy cập host socket, volume nhạy cảm hoặc credential host.

### 3.3. Phân loại workload theo mức tin cậy

Có thể chia job thành các nhóm:

| Nhóm workload | Nguồn mã | Quyền phù hợp | Runner phù hợp |
|---|---|---|---|
| Pull request bên ngoài | Chưa được review đầy đủ | Không có secret phát hành, quyền đọc tối thiểu | Pool cô lập, không có mạng nội bộ |
| Pull request nội bộ | Có tác giả nội bộ nhưng thay đổi chưa merge | Quyền hạn chế, không tự nhận quyền production | Pool riêng theo chính sách |
| Build nhánh được bảo vệ | Commit đã review | Quyền build và ghi artifact thử nghiệm có giới hạn | Pool build tin cậy |
| Publish/release | Nguồn và artifact đã được kiểm tra | Quyền ghi registry giới hạn | Pool phát hành riêng |
| Signing | Artifact/provenance hợp lệ | Capability ký hẹp | Dịch vụ hoặc runner ký được cô lập |
| Production deploy | Artifact đã xác minh và có approval | Quyền deploy đúng environment | Pool hoặc workload identity chuyên biệt |

Không chạy job mức tin cậy thấp trên runner có quyền cao chỉ vì runner đang rảnh. Runner selection là một quyết định bảo mật.

### 3.4. Xác định điều kiện chuyển mức tin cậy

Một commit hoặc artifact chỉ nên được chuyển sang vùng tin cậy cao hơn khi có bằng chứng:

- Review bắt buộc đã hoàn tất.
- Required checks thành công.
- Workflow và dependency được pin.
- Security gate đạt.
- Artifact digest và provenance hợp lệ.
- Approval theo environment đã được cấp.
- Principal có quyền thực hiện hành động tiếp theo.

Không dùng nhãn branch, tên tag hoặc tên workflow tự khai làm bằng chứng duy nhất. Xác minh metadata từ nền tảng và policy ở phía dịch vụ đích.

## 4. Trách nhiệm bảo vệ managed runner

### 4.1. Xác minh phạm vi dịch vụ

Trước khi dùng managed runner, tìm hiểu:

- Job chạy trong VM, container hay môi trường chia sẻ nào?
- Mỗi job có máy mới hay runner được tái sử dụng?
- Workspace và cache có được cô lập giữa job không?
- Máy có bị hủy sau job không?
- OS và image được cập nhật theo lịch nào?
- Ai quản lý runner agent?
- Có hỗ trợ runner chuyên dụng hoặc network isolation không?
- Dữ liệu job và log được lưu ở đâu, trong bao lâu?
- Nhà cung cấp cung cấp audit hoặc bằng chứng bảo mật nào?
- Cơ chế thông báo và ứng phó sự cố của nhà cung cấp là gì?

Không suy luận từ nhãn “hosted”, “managed” hoặc “ephemeral”. Yêu cầu tài liệu của đúng dịch vụ và loại runner đang dùng.

### 4.2. Cấu hình job và permission

Tổ chức cần:

- Đặt permission mặc định ở mức tối thiểu.
- Cấp permission riêng theo job.
- Không cấp secret cho job không cần.
- Tách workflow kiểm thử và workflow phát hành.
- Pin action và workflow dùng chung vào ref bất biến.
- Xác thực artifact trước khi publish hoặc deploy.
- Giới hạn matrix, concurrency, timeout và retry.
- Không đưa dữ liệu pull request không tin cậy trực tiếp vào lệnh shell.
- Review các thay đổi workflow có thể làm tăng quyền.

Managed runner không tự sửa một workflow quá quyền. Cấu hình CI vẫn là trách nhiệm của chủ sở hữu repository và nền tảng nội bộ.

### 4.3. Runner image và toolchain

Nếu nhà cung cấp cung cấp image chuẩn:

- Theo dõi thông báo cập nhật image.
- Xác định tool version có thể thay đổi giữa các lần chạy.
- Pin version công cụ quan trọng khi cần tái lập.
- Kiểm tra dependency và image nguồn ngoài.
- Tránh cài công cụ từ URL không xác minh.
- Lưu toolchain metadata cho build quan trọng.
- Kiểm tra thay đổi image trước khi rollout nếu dịch vụ hỗ trợ.

Nếu dùng custom image hoặc managed runner chuyên dụng có cấu hình tùy chỉnh, xác định phần nào nhà cung cấp quản lý và phần nào tổ chức phải cập nhật.

### 4.4. Network và private resource

Một số managed runner có thể hỗ trợ private networking, IP range, runner group hoặc cấu hình egress. Nếu bật khả năng truy cập nội bộ:

- Giới hạn repository và workflow được sử dụng pool.
- Chỉ mở kết nối tới endpoint cần thiết.
- Không cho job từ fork truy cập private network.
- Kiểm tra DNS, proxy và endpoint metadata.
- Dùng identity riêng cho dịch vụ đích.
- Ghi audit các kết nối hoặc API call nhạy cảm.
- Đánh giá khả năng di chuyển ngang nếu job bị xâm phạm.

Không đưa runner có đường mạng nội bộ vào pool chung cho mọi repository.

### 4.5. Bằng chứng từ nhà cung cấp và bằng chứng của khách hàng

Bằng chứng managed runner có thể gồm:

- Tài liệu kiến trúc và isolation.
- Báo cáo kiểm toán hoặc chứng nhận dịch vụ.
- Cam kết cập nhật và vá lỗi.
- SLA và quy trình incident notification.
- Cấu hình runner group và access policy.
- Workflow permission và secret scope.
- Log run, artifact digest và provenance.

Báo cáo nhà cung cấp không thay thế bằng chứng cấu hình phía khách hàng. Cần ghép cả hai để chứng minh môi trường build nằm trong phạm vi kiểm soát.

## 5. Trách nhiệm bảo vệ self-hosted runner

### 5.1. Cấp phát từ image chuẩn

Tạo image nền có kiểm soát thay vì cài thủ công từng runner:

- Dùng OS image còn được hỗ trợ.
- Cập nhật security patch trước khi phát hành image.
- Cài runner agent từ nguồn xác minh.
- Cài toolchain cần thiết và pin version.
- Loại bỏ package, service và port không cần.
- Tắt tài khoản mặc định hoặc quyền không sử dụng.
- Cấu hình logging, time sync và endpoint bảo mật.
- Quét image và lưu build metadata.
- Ký hoặc ghi digest cho image nội bộ nếu quy trình hỗ trợ.

Image phải có owner, version, ngày build, nguồn package và lịch cập nhật. Không dùng image tự tạo không có nguồn gốc hoặc đã quá thời hạn hỗ trợ.

### 5.2. Quản lý OS và runner agent

Đội vận hành cần:

- Theo dõi lỗ hổng OS, kernel, runtime và runner agent.
- Có SLA vá lỗi theo mức nghiêm trọng.
- Tự động hóa cập nhật và tái tạo máy.
- Kiểm tra tương thích sau khi nâng cấp agent.
- Thu hồi runner cũ hoặc agent bị lỗi thời.
- Hạn chế quyền quản trị và đăng nhập tương tác.
- Dùng endpoint protection phù hợp với workload.
- Đồng bộ thời gian để audit có thể đối chiếu.

Không để runner tồn tại vô thời hạn mà không có lịch cập nhật. Máy lâu ngày có thể tích lũy package cũ, credential, file tạm và cấu hình drift.

### 5.3. Cô lập theo job và mức tin cậy

Ưu tiên runner dùng một lần cho job không tin cậy hoặc job có quyền cao. Khi cần runner persistent, phải có biện pháp cô lập và cleanup mạnh.

Các yêu cầu:

- Không chia sẻ host giữa job không tin cậy và job phát hành.
- Không mount Docker socket hoặc host path nhạy cảm cho job không cần.
- Không dùng chung workspace và credential.
- Phân tách cache theo repository và trust level.
- Hủy container/process sau job.
- Xóa workspace và dữ liệu tạm.
- Thu hồi token và credential.
- Hủy VM/runner khi job hoàn tất nếu mô hình cho phép.

Container riêng trên cùng host không nhất thiết tương đương VM riêng. Nếu workload không tin cậy có thể điều khiển container runtime hoặc khai thác kernel, ranh giới container có thể bị vượt qua.

### 5.4. Tài khoản hệ điều hành và quyền host

Runner agent không nên chạy với quyền quản trị nếu không cần. Kiểm tra:

- User chạy runner.
- Quyền sudo hoặc administrator.
- Quyền truy cập Docker/container runtime.
- Quyền đọc file credential của host.
- Quyền truy cập service và process khác.
- Quyền thay đổi agent hoặc cấu hình runner.
- Khả năng đăng nhập tương tác.
- Cách quản lý SSH và remote administration.

Tách tài khoản vận hành host khỏi danh tính job. Job không nên có khả năng sửa runner agent, thay cấu hình service hoặc đọc private key dùng để đăng ký runner.

### 5.5. Runner registration và token

Runner registration token hoặc credential kết nối nền tảng CI có thể cho phép đăng ký runner vào tổ chức hoặc repository. Bảo vệ:

- Chỉ automation được phê duyệt mới có quyền đăng ký.
- Token đăng ký có thời hạn ngắn nếu nền tảng hỗ trợ.
- Không hardcode token trong image.
- Không ghi token vào log hoặc metadata.
- Thu hồi registration khi runner bị xâm phạm.
- Xác minh runner mới thuộc đúng pool và group.
- Không cho job thông thường quản lý registration hoặc runner labels.
- Theo dõi runner lạ hoặc runner được đăng ký ngoài quy trình.

Nếu runner bị xâm phạm, chỉ xóa máy khỏi inventory chưa đủ. Cần vô hiệu hóa credential registration và kiểm tra token hoặc quyền khác mà host có thể đã truy cập.

### 5.6. Network egress và private access

Self-hosted runner thường có khả năng truy cập mạng nội bộ, vì vậy cần thiết kế egress có chủ đích:

- Chỉ cho phép endpoint cần thiết.
- Dùng proxy hoặc egress gateway để tập trung policy và audit.
- Tách subnet hoặc security group theo runner pool.
- Hạn chế truy cập vào control plane, metadata endpoint và management network.
- Không cho job không tin cậy truy cập production database hoặc secret service.
- Dùng private endpoint và identity thay cho credential tĩnh khi phù hợp.
- Giới hạn inbound management access.
- Ghi log DNS, proxy và network flow theo chính sách.

Allowlist cần được duy trì theo dependency thực tế. Không mở toàn bộ Internet hoặc toàn bộ mạng nội bộ chỉ để tránh lỗi tải package.

### 5.7. Cloud metadata và machine identity

Nếu runner chạy trên cloud VM, host có thể có machine identity hoặc endpoint metadata. Job không được tự động kế thừa quyền của máy.

- Dùng role riêng cho runner pool.
- Giới hạn resource và action của role.
- Tách identity build, publish và deploy.
- Chặn job không tin cậy truy cập metadata endpoint nếu không cần.
- Không để runner có quyền quản trị toàn project/account.
- Dùng workload identity riêng cho job khi nền tảng hỗ trợ.
- Theo dõi API call của machine identity.
- Thu hồi role hoặc instance identity khi runner bị xâm phạm.

Không giả định container đã ngăn được truy cập metadata hoặc credential host. Kiểm tra cấu hình mạng và runtime thực tế.

## 6. Chọn runner pool và điều khiển việc phân bổ job

### 6.1. Runner label không phải ranh giới bảo mật duy nhất

Label giúp bộ điều phối chọn runner phù hợp, nhưng tên label không tự chứng minh job được phép chạy trên pool đó. Nếu workflow không tin cậy có thể yêu cầu label của runner phát hành, job có thể được phân bổ vào môi trường có quyền cao.

Kết hợp:

- Runner group hoặc access policy.
- Repository allowlist.
- Workflow/ref restrictions nếu nền tảng hỗ trợ.
- Quyền quản lý runner tách biệt.
- Review các thay đổi runner label.
- Policy ở phía service đích.
- Phân tách credential và network.

Không cho repository tùy ý đăng ký hoặc gắn label vào runner pool production.

### 6.2. Thiết kế pool theo trust level

Ví dụ:

| Pool | Workload | Quyền và mạng |
|---|---|---|
| Untrusted PR | Pull request từ fork | Không secret, không private network, runner dùng một lần |
| Internal validation | PR nội bộ chưa merge | Quyền hạn chế, không credential production |
| Trusted build | Commit đã review | Đọc dependency và ghi artifact thử nghiệm |
| Release | Workflow phát hành được bảo vệ | Ghi registry có scope, approval |
| Signing | Artifact đã qua policy | Quyền ký hẹp, không chạy mã tùy ý |
| Production deploy | Deploy đã được phê duyệt | Quyền deploy đúng environment và resource |

Tách pool theo trust level, không chỉ theo CPU hoặc hệ điều hành. Hai job cùng cần Linux có thể có yêu cầu bảo mật hoàn toàn khác nhau.

### 6.3. Tách quyền quản trị runner khỏi quyền sử dụng

Người có quyền sử dụng runner không nhất thiết được phép:

- Tạo hoặc xóa runner.
- Thay đổi runner group.
- Sửa label.
- Thay image.
- Cấp network access.
- Đọc registration token.
- Thay đổi machine identity.

Phân quyền quản trị và sử dụng để giảm nguy cơ một repository hoặc workflow có thể tự mở rộng môi trường thực thi.

### 6.4. Capacity và an toàn khi scale

Auto-scaling runner cần giới hạn:

- Số instance tối đa.
- Tổng CPU, bộ nhớ và chi phí.
- Số job đồng thời theo pool.
- Thời gian chờ và timeout.
- Quyền tạo VM hoặc node.
- Image được phép sử dụng.
- Network policy của instance mới.
- Cleanup khi scale-in.

Không để dữ liệu từ pull request quyết định tùy ý kích thước máy, số lượng instance hoặc loại runner có quyền cao. Fan-out và scale cần được giới hạn ở cả workflow lẫn hạ tầng.

## 7. Secret, workspace, cache và artifact trên runner

### 7.1. Secret chỉ cấp cho job cần dùng

Runner có thể nhìn thấy secret thông qua environment, file hoặc credential helper. Vì vậy:

- Không cấp secret ở cấp workflow nếu chỉ một job cần.
- Không truyền secret cho action không tin cậy.
- Không cấp production credential cho pull request workflow.
- Dùng token ngắn hạn và audience cụ thể.
- Không ghi secret vào output hoặc artifact.
- Không để process nền giữ credential sau job.
- Thu hồi token khi kết thúc nếu có thể.
- Tách job đọc dependency, publish, sign và deploy.

Masking log là lớp giảm rủi ro, không phải biện pháp thay thế giới hạn quyền.

### 7.2. Workspace và file tạm

Workspace có thể chứa source, config, token file và artifact tạm. Trên runner persistent, dữ liệu từ job trước có thể tồn tại khi job tiếp theo bắt đầu.

- Dùng workspace riêng theo job.
- Xóa dữ liệu sau job.
- Không mount thư mục nhạy cảm chung.
- Hạn chế quyền đọc file theo user.
- Xóa credential file trong cleanup.
- Kiểm tra process và container còn sót.
- Hủy VM nếu không thể chứng minh cleanup đầy đủ.
- Không lưu dữ liệu nhạy cảm vào thư mục cache.

Cleanup cần được kiểm tra ngay cả khi job thất bại, bị cancel hoặc runner mất kết nối.

### 7.3. Cache poisoning và cross-job contamination

Cache có thể được ghi bởi một job và sử dụng bởi job khác. Nếu mức tin cậy không được phân tách, job không tin cậy có thể đầu độc dependency hoặc build output mà job phát hành tin cậy sử dụng.

- Tách cache key theo repository, branch và trust level.
- Không dùng cache do fork ghi trong workflow phát hành.
- Xác minh checksum/digest của dependency và artifact.
- Giới hạn cache size và retention.
- Không cache secret hoặc credential.
- Hạn chế quyền ghi cache ở job không tin cậy.
- Kiểm tra nguồn cache khi restore.
- Có cách vô hiệu hóa cache khi nghi ngờ bị đầu độc.

Cache hit không chứng minh nội dung đáng tin. Với artifact quan trọng, xác minh digest và provenance độc lập.

### 7.4. Artifact phải được xác minh trước khi tiêu thụ

Runner có thể tạo hoặc tải artifact. Trước khi bước sau sử dụng:

- Xác minh digest.
- Kiểm tra repository và commit nguồn.
- Xác minh builder và workflow.
- Kiểm tra attestation/provenance.
- Kiểm tra policy scan và approval.
- Không tin tên file hoặc tag thay cho định danh nội dung.
- Ghi nhận artifact được tạo và tiêu thụ ở job nào.

Nếu runner bị xâm phạm trong lúc build, chữ ký được tạo bởi cùng runner không tự giải quyết vấn đề. Tách dịch vụ ký và yêu cầu attestation được xác minh theo builder identity và policy.

## 8. Hardening hệ điều hành, runtime và công cụ

### 8.1. Giảm bề mặt tấn công

Trên self-hosted runner:

- Chỉ cài package và service cần thiết.
- Tắt cổng và dịch vụ không sử dụng.
- Hạn chế quyền root/administrator.
- Bật bảo vệ host theo baseline tổ chức.
- Dùng filesystem permission phù hợp.
- Cấu hình time synchronization.
- Bảo vệ runner agent và file cấu hình.
- Không cho job sửa image hoặc policy chuẩn.
- Kiểm soát công cụ được tải trong lúc chạy.

Managed runner cũng cần kiểm tra danh sách tool có sẵn và tránh dựa vào công cụ không được pin hoặc không còn hỗ trợ.

### 8.2. Quản lý toolchain

Compiler, runtime, package manager, scanner và container tool đều có thể chứa lỗ hổng hoặc thay đổi hành vi.

- Pin version khi cần build tái lập.
- Dùng nguồn tải được phê duyệt.
- Xác minh checksum hoặc signature khi có.
- Theo dõi CVE và vòng đời hỗ trợ.
- Loại bỏ tool cũ không còn cần.
- Lưu version metadata trong build record.
- Kiểm thử image sau cập nhật.
- Không để mỗi job tự cài công cụ từ nguồn tùy ý với quyền host.

Nếu cần tool mới, thêm vào image qua quy trình review thay vì tải một binary không xác minh trong bước deploy.

### 8.3. Endpoint protection và host telemetry

Với self-hosted runner, áp dụng endpoint protection hoặc cơ chế giám sát phù hợp với loại workload. Cần quan sát:

- Process lạ hoặc tiến trình chạy nền kéo dài.
- Thay đổi runner agent và service.
- Truy cập file credential.
- Network connection bất thường.
- Thay đổi user, group và quyền.
- Cài package ngoài baseline.
- Tạo file trong thư mục nhạy cảm.
- Runner registration hoặc label thay đổi.

Công cụ bảo vệ không nên làm lộ secret trong telemetry. Cần cấu hình thu thập metadata tối thiểu, quyền truy cập log và retention.

### 8.4. Patch management

Xác định:

- Ai theo dõi advisory của OS, runtime và runner agent.
- SLA vá theo mức độ nghiêm trọng.
- Cách kiểm tra bản cập nhật.
- Cách phát hành image mới.
- Cách thay thế runner cũ.
- Cách xử lý lỗ hổng cần vá khẩn cấp.
- Bằng chứng xác nhận fleet đã được cập nhật.

Với runner dùng một lần, tái tạo từ image mới thường dễ kiểm soát hơn vá thủ công từng máy. Với runner persistent, cần theo dõi drift và có kế hoạch thay thế định kỳ.

## 9. Giám sát, audit và bằng chứng vận hành

### 9.1. Metadata cần thu thập

Mỗi job nên có khả năng truy vết:

- Runner ID và pool/group.
- Runner image/version.
- OS và runner agent version.
- Repository, commit và workflow.
- Job/run ID và event type.
- Principal hoặc workload identity.
- Quyền token và environment được cấp.
- Artifact digest và provenance.
- Thời điểm bắt đầu/kết thúc và trạng thái cleanup.
- Policy decision và approval liên quan.

Không ghi token hoặc secret value. Dùng identifier, fingerprint hoặc secret version ID.

### 9.2. Metric vận hành

Theo dõi:

| Nhóm | Metric |
|---|---|
| Fleet | Số runner online/offline, tuổi runner, image version |
| Capacity | Queue time, concurrency, CPU, memory, disk |
| Reliability | Job failure, timeout, cancellation, provisioning failure |
| Security | Runner registration bất thường, patch lag, policy deny |
| Network | Egress, DNS, proxy deny, private endpoint access |
| Cleanup | Runner bị tái sử dụng, file/process còn sót |
| Artifact | Digest mismatch, provenance failure, upload error |
| Cost | Chi phí theo pool, repository và loại workload |

Cảnh báo cần có owner và runbook. Ví dụ, runner production pool chạy image quá hạn cần được xử lý theo policy; không chỉ gửi cảnh báo chung.

### 9.3. Bằng chứng cho managed runner

Bằng chứng có thể gồm:

- Tài liệu phạm vi trách nhiệm của nhà cung cấp.
- Cam kết isolation và lifecycle của đúng runner type.
- Báo cáo audit dịch vụ.
- Cấu hình runner access/group.
- Workflow permission và secret policy.
- Log run và artifact provenance.
- Audit event của runner selection và deployment.

### 9.4. Bằng chứng cho self-hosted runner

Bổ sung:

- Image build record và digest.
- OS/agent inventory.
- Patch compliance.
- Host configuration baseline.
- Firewall, proxy và egress policy.
- Machine identity và role binding.
- Endpoint protection status.
- Runner registration audit.
- Cleanup/ephemeral lifecycle evidence.
- Host incident log và recovery record.

Bằng chứng cần gắn với runner pool và khoảng thời gian cụ thể. Một báo cáo fleet chung không chứng minh một runner cụ thể đã chạy job bằng image nào.

## 10. Kiểm chứng hardening

### 10.1. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Job không tin cậy chạy trên pool phát hành | Runner group và trust policy | Thử chọn pool phát hành từ workflow không được phép | Job không được phân bổ |
| Runner giữ dữ liệu giữa job | Ephemeral runner hoặc cleanup | Chạy job sau kiểm tra file/process còn sót | Không truy cập được dữ liệu job trước |
| Container truy cập host socket | Không mount socket hoặc giới hạn runtime | Kiểm tra mount và quyền container | Job không điều khiển host runtime ngoài policy |
| Runner có quyền cloud quá rộng | Machine identity tối thiểu | Thử API ngoài scope trong sandbox | Request bị từ chối |
| Runner truy cập mạng nội bộ không cần | Egress allowlist và pool separation | Thử kết nối endpoint ngoài danh sách | Kết nối bị chặn và có log |
| Cache bị đầu độc | Tách cache theo trust level và digest | Đưa cache thử không hợp lệ vào luồng tin cậy | Restore bị từ chối |
| Runner agent/image lỗi thời | Patch SLA và image lifecycle | Kiểm tra fleet inventory | Runner quá hạn được thay thế hoặc cô lập |
| Secret còn trên host sau job | Cleanup và runner disposal | Kiểm tra secret file/process sau job | Không còn credential khả dụng |
| Artifact bị thay đổi trên runner | Digest và provenance | So sánh digest trước/sau bước tiêu thụ | Sai lệch bị từ chối |
| Runner đăng ký trái phép | Registration token hạn chế và audit | Mô phỏng đăng ký ngoài quy trình | Runner không được chấp nhận |

### 10.2. Kiểm tra dương và âm

Kiểm tra dương:

- Job hợp lệ được phân bổ vào đúng pool.
- Build có thể tải dependency cần thiết.
- Job release có thể publish đúng namespace.
- Runner được hủy hoặc cleanup đúng lifecycle.
- Artifact có metadata và provenance cần thiết.

Kiểm tra âm:

- Pull request không tin cậy không truy cập được secret.
- Job không được phép không thể chọn pool đặc quyền.
- Job không thể truy cập host credential hoặc Docker socket ngoài policy.
- Runner không thể gọi resource mạng ngoài allowlist.
- Credential hết hạn hoặc bị thu hồi không còn dùng được.
- Cache hoặc artifact sai digest bị từ chối.
- Runner cũ hoặc không đạt baseline không nhận job nhạy cảm.

Thực hiện trong sandbox hoặc pool thử nghiệm, với credential giả và giới hạn tài nguyên. Không tạo thử nghiệm gây ảnh hưởng tới fleet production.

### 10.3. Đánh giá định kỳ

Định kỳ review:

- Ranh giới trách nhiệm của dịch vụ managed.
- Runner pool và repository được phép sử dụng.
- Trust level của job.
- Image, OS, agent và toolchain.
- Quyền machine identity.
- Network egress và private access.
- Secret, cache, workspace và cleanup.
- Audit, alert và incident runbook.
- Bằng chứng provenance và artifact verification.

Review lại ngay khi thay đổi nhà cung cấp, loại runner, network topology, runner image, quyền cloud hoặc cách xử lý pull request.

## 11. Lựa chọn mô hình runner

### 11.1. Khi managed runner phù hợp

Managed runner thường phù hợp khi:

- Workload dùng công cụ phổ biến và không cần truy cập private network.
- Tổ chức muốn giảm gánh nặng quản lý OS và fleet.
- Nhu cầu build thay đổi và cần năng lực mở rộng.
- Có thể đáp ứng yêu cầu dữ liệu và tuân thủ theo dịch vụ.
- Nhà cung cấp cung cấp isolation và audit phù hợp.
- Nhóm nội bộ chưa có năng lực vận hành host ở mức cần thiết.

Trước khi chọn, xác minh lifecycle, isolation, network, image, retention và trách nhiệm của nhà cung cấp.

### 11.2. Khi self-hosted runner phù hợp

Self-hosted runner có thể phù hợp khi:

- Cần truy cập private network hoặc hệ thống nội bộ.
- Cần phần cứng, thiết bị hoặc toolchain chuyên biệt.
- Có yêu cầu về vị trí dữ liệu hoặc cấu hình hạ tầng.
- Cần kiểm soát image và runtime cụ thể.
- Tổ chức có đội vận hành, patch, monitoring và incident response đủ năng lực.

Self-hosted không phải giải pháp mặc định cho mọi job. Nếu lý do duy nhất là “muốn kiểm soát nhiều hơn”, cần đánh giá chi phí và trách nhiệm phát sinh.

### 11.3. Mô hình kết hợp

Nhiều tổ chức dùng managed runner cho kiểm tra thông thường và self-hosted runner cho job cần private network hoặc phần cứng riêng.

Ví dụ:

- Pull request không tin cậy chạy trên managed runner không có secret.
- Unit test và lint chạy trên managed pool.
- Build nội bộ cần private dependency chạy trên self-hosted pool cô lập.
- Publish dùng release identity và pool chuyên biệt.
- Signing dùng dịch vụ ký hoặc workload riêng.
- Production deploy dùng job có approval và quyền ngắn hạn.

Mô hình kết hợp chỉ an toàn nếu ranh giới giữa các pool được thực thi ở quyền, runner group, network, secret và service policy. Không để job không tin cậy có đường chuyển sang self-hosted pool đặc quyền.

### 11.4. Ma trận quyết định

| Tiêu chí | Managed runner | Self-hosted runner |
|---|---|---|
| Vận hành host | Nhà cung cấp chịu phần lớn theo dịch vụ | Tổ chức chịu trách nhiệm |
| Tùy chỉnh môi trường | Theo khả năng dịch vụ | Linh hoạt hơn |
| Private network | Tùy tính năng và cấu hình | Có thể thiết kế trực tiếp |
| Cập nhật OS | Phụ thuộc nhà cung cấp và loại runner | Tổ chức lập kế hoạch |
| Cô lập | Cần xác minh cam kết cụ thể | Tổ chức thiết kế và kiểm chứng |
| Scale | Thường đơn giản hơn theo dịch vụ | Cần xây dựng capacity/automation |
| Audit host | Phụ thuộc dữ liệu nhà cung cấp | Tổ chức thu thập |
| Chi phí vận hành | Ít công việc quản lý host hơn | Tốn năng lực vận hành |
| Phù hợp | Workload phổ thông, ít yêu cầu nội bộ | Workload đặc thù, private access hoặc kiểm soát riêng |

Không có lựa chọn đúng cho mọi pipeline. Quyết định cần dựa trên trust model, loại dữ liệu, quyền, network, tuân thủ và năng lực vận hành.

## 12. Ứng phó sự cố runner

### 12.1. Dấu hiệu cần điều tra

- Runner xuất hiện ngoài inventory.
- Runner agent hoặc image thay đổi không theo release.
- Job chạy trên pool không đúng trust level.
- Có process nền hoặc network connection bất thường.
- Token được sử dụng sau khi job kết thúc.
- Workspace hoặc cache chứa dữ liệu từ job không liên quan.
- Host có dấu hiệu bị khai thác hoặc persistence.
- Artifact digest không khớp.
- Runner truy cập secret hoặc resource ngoài scope.
- Một runner không được hủy sau job dù policy yêu cầu ephemeral.

### 12.2. Khoanh vùng

Khi nghi ngờ runner bị xâm phạm:

1. Ngừng phân bổ job mới vào runner hoặc pool liên quan.
2. Cô lập network theo runbook.
3. Hủy hoặc cách ly runner tùy yêu cầu bảo toàn bằng chứng.
4. Thu hồi token, registration credential và machine identity có thể bị lộ.
5. Xác định job, repository và artifact đã chạy trên runner.
6. Kiểm tra secret và resource mà job có thể truy cập.
7. Xác minh digest và provenance của artifact liên quan.
8. Kiểm tra runner khác dùng chung image, credential hoặc network.
9. Bảo toàn audit và telemetry theo chính sách.

Không chỉ restart runner rồi tiếp tục sử dụng. Nếu host có thể bị chiếm quyền, tái tạo từ image tin cậy và thu hồi credential là các bước quan trọng.

### 12.3. Khôi phục

- Tạo runner mới từ image đã xác minh.
- Cập nhật và kiểm tra runner agent.
- Khôi phục pool policy và network restriction.
- Cấp credential mới với scope hẹp.
- Chạy test xác nhận isolation và cleanup.
- Xác minh các artifact liên quan trước khi tiếp tục phát hành.
- Theo dõi hoạt động sau khôi phục.
- Ghi nhận nguyên nhân gốc và cải tiến baseline.

Với managed runner, phối hợp nhà cung cấp theo quy trình incident của dịch vụ và thu thập thông tin về phạm vi ảnh hưởng. Tổ chức vẫn cần điều tra workflow, token, secret và artifact phía mình.

## 13. Những sai lầm thường gặp

**Cho rằng managed runner có nghĩa nhà cung cấp chịu mọi trách nhiệm.** Nhà cung cấp không quyết định quyền job, secret, dependency hoặc artifact policy của tổ chức. Xác định rõ phần khách hàng vẫn phải kiểm soát.

**Cho rằng self-hosted luôn an toàn hơn.** Host có thể tồn tại lâu, có mạng nội bộ và credential rộng. Chỉ dùng khi có năng lực vận hành và kiểm soát tương ứng.

**Chạy pull request không tin cậy trên runner có quyền cao.** Mã chưa review có thể truy cập host, secret hoặc mạng nội bộ. Tách pool và không cấp credential nhạy cảm.

**Dùng label làm kiểm soát duy nhất.** Label có thể bị chọn từ workflow. Kết hợp runner group, access policy và giới hạn quản trị.

**Coi container là cô lập hoàn toàn.** Docker socket, host mount, kernel và metadata có thể tạo đường vượt ranh giới. Kiểm tra runtime và quyền host.

**Giữ runner persistent mà không cleanup.** File, process, token và cache có thể tồn tại giữa job. Dùng ephemeral runner hoặc chứng minh cleanup đầy đủ.

**Dùng chung cache giữa mức tin cậy.** Job không tin cậy có thể đầu độc dữ liệu mà job phát hành tiêu thụ. Tách cache và xác minh digest.

**Cấp machine role rộng cho runner.** Một job bị xâm phạm có thể sử dụng quyền host. Giới hạn role và tách identity theo workload.

**Mở toàn bộ mạng nội bộ để build dễ dàng.** Runner trở thành điểm di chuyển ngang. Dùng egress allowlist và pool riêng.

**Không theo dõi image và agent version.** Runner cũ có thể tồn tại sau khi lỗ hổng đã được công bố. Có inventory, patch SLA và quy trình thay thế.

**Không kiểm tra artifact sau khi runner bị nghi ngờ.** Build có thể đã bị sửa trước publish. Xác minh digest, provenance và phạm vi phát hành.

## 14. Danh sách tự kiểm tra

Trước khi đưa runner pool vào sử dụng, hãy xác nhận:

- [ ] Đã xác định runner là managed hay self-hosted và có tài liệu trách nhiệm.
- [ ] Đã biết job chạy trên VM, container hay môi trường dùng chung.
- [ ] Đã xác minh lifecycle, isolation, cleanup và retention.
- [ ] Job được phân loại theo nguồn mã và trust level.
- [ ] Pull request không tin cậy không chạy trên pool có quyền cao.
- [ ] Runner group/access policy giới hạn repository và workflow được phép.
- [ ] Label không phải kiểm soát duy nhất.
- [ ] Job permission và secret scope ở mức tối thiểu.
- [ ] Runner không có machine identity hoặc network access vượt nhu cầu.
- [ ] Self-hosted image có owner, version, digest và quy trình patch.
- [ ] Runner agent, OS và toolchain được cập nhật theo SLA.
- [ ] Host privilege, Docker socket và volume được giới hạn.
- [ ] Network egress và private access có allowlist.
- [ ] Registration token và runner management được bảo vệ.
- [ ] Workspace, process, cache và secret được cleanup sau job.
- [ ] Artifact được xác minh digest và provenance trước publish/deploy.
- [ ] Có telemetry, audit và cảnh báo cho runner bất thường.
- [ ] Đã kiểm tra các trường hợp truy cập ngoài scope trong sandbox.
- [ ] Có runbook cô lập, thu hồi credential và tái tạo runner.
- [ ] Bằng chứng nhà cung cấp và bằng chứng cấu hình khách hàng được lưu theo pool.

## Kết luận

Managed runner và self-hosted runner có ranh giới trách nhiệm khác nhau, nhưng cả hai đều cần được đánh giá theo mã được thực thi, quyền của job, dữ liệu và tài nguyên mà máy có thể truy cập. Managed runner giảm một phần trách nhiệm vận hành host nhưng không thay thế việc quản lý workflow, secret, dependency và artifact. Self-hosted runner đem lại khả năng tùy chỉnh và truy cập nội bộ, đồng thời yêu cầu tổ chức chịu trách nhiệm đầy đủ hơn về image, OS, runtime, network, identity, isolation, patch và monitoring. Khi runner pool được phân tách theo trust level, job chỉ nhận quyền tối thiểu, lifecycle được kiểm chứng và artifact gắn với provenance đáng tin cậy, môi trường thực thi trở thành một phần có thể kiểm toán của chuỗi CI/CD.

