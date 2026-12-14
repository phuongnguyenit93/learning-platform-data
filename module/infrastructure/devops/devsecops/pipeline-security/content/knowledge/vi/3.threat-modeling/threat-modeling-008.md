# Nguy cơ máy chạy bị chiếm quyền và tồn lưu qua nhiều công việc

Trong `DEVSECOPS_PIPELINE_SECURITY`, runner là nơi lệnh build, test, scan và deploy thực sự được thực thi. Vì runner xử lý mã nguồn, dependency và script có thể chưa được tin cậy, máy chạy cần được xem là một ranh giới bảo mật độc lập. Nếu một job chiếm được quyền kiểm soát host hoặc agent, mã độc có thể tồn tại sau khi job kết thúc và tác động tới những công việc tiếp theo.

**Tồn lưu qua nhiều công việc** xảy ra khi trạng thái do một job để lại tiếp tục ảnh hưởng đến job khác. Trạng thái đó có thể là tiến trình nền, service, scheduled task, file thực thi, thay đổi cấu hình, credential, workspace, cache, image hoặc cấu hình của chính runner agent. Rủi ro đặc biệt nghiêm trọng khi runner dùng chung cho nhiều repository, nhiều nhóm hoặc cả job không tin cậy lẫn job có quyền phát hành.

Mô hình đe dọa cần trả lời ba câu hỏi: job nào có thể tác động tới trạng thái của runner; trạng thái nào còn tồn tại sau khi job kết thúc; và làm sao chứng minh job tiếp theo bắt đầu trong môi trường sạch, đúng mức tin cậy.

## 1. Phạm vi và tài sản cần bảo vệ

Đánh giá runner không chỉ ở container hoặc thư mục làm việc. Phạm vi phải bao gồm host, hệ điều hành, agent, môi trường thực thi, mạng và mọi trạng thái được chia sẻ giữa các lần chạy.

| Tài sản | Thành phần hoặc trạng thái | Tác động nếu bị chiếm quyền hoặc sửa đổi |
|---|---|---|
| Runner host | Máy ảo, máy vật lý, node Kubernetes hoặc máy chạy agent | Kẻ tấn công có thể kiểm soát các job chạy sau, đọc dữ liệu cục bộ hoặc dùng quyền mạng của host. |
| Runner agent | Dịch vụ agent, cấu hình đăng ký, thư mục cài đặt và cơ chế cập nhật | Job giả mạo, nhận việc ngoài dự kiến, can thiệp quá trình thực thi hoặc đánh cắp thông tin đăng ký. |
| Workspace | Thư mục checkout, thư mục tạm, output và file cấu hình | Mã, script hoặc file do job trước để lại được job sau thực thi hoặc đọc lại. |
| Cache và toolchain | Package cache, compiler, plugin, image cache, thư viện và công cụ dùng chung | Dependency hoặc công cụ bị thay thế, khiến build sau tạo artifact sai hoặc thực thi mã ngoài dự kiến. |
| Tiến trình và cấu hình hệ thống | Process nền, service, scheduled task, startup script, user profile và biến môi trường | Mã độc tiếp tục chạy sau job hoặc tự khởi động lại khi runner nhận việc mới. |
| Danh tính và credential | Token, SSH key, cloud credential, registry login, agent token và secret tạm | Quyền bị đánh cắp có thể được sử dụng từ job khác hoặc ngoài pipeline. |
| Mạng và tài nguyên lân cận | Network interface, route, DNS, socket, metadata service và volume gắn kèm | Runner trở thành điểm trung chuyển tới hệ thống nội bộ hoặc tài nguyên của tenant khác. |
| Bằng chứng vận hành | Log agent, log host, audit event, image digest và lịch sử cấp job | Khó xác định thời điểm bị xâm nhập, phạm vi job bị ảnh hưởng và độ tin cậy của artifact. |

Chủ sở hữu cần được xác định cho cả runner pool, image nền, cấu hình agent, cache, mạng và credential. Nếu các thành phần do nhiều nhóm quản lý, mô hình phải chỉ rõ ai chịu trách nhiệm xác minh trạng thái sạch trước khi cấp job.

## 2. Tác nhân và điều kiện dẫn tới chiếm quyền

Tác nhân có thể là người gửi pull request độc hại, tài khoản repository bị chiếm, maintainer của dependency hoặc action, người có quyền sửa workflow, hay một tiến trình độc hại đã có mặt trên host. Không phải mọi tình huống đều bắt đầu từ lỗ hổng hệ điều hành: một job hợp lệ nhưng xử lý đầu vào không tin cậy với quyền host quá rộng cũng có thể làm runner bị xâm nhập.

Các điều kiện làm tăng nguy cơ gồm:

- Chạy mã từ pull request hoặc fork trên runner có trạng thái dùng chung với job phát hành.
- Chạy job với quyền quản trị host, container đặc quyền, quyền truy cập Docker/container socket hoặc quyền mount thư mục host nhạy cảm.
- Dùng runner dài hạn mà không tái tạo host, làm sạch workspace và kiểm soát tiến trình sau mỗi job.
- Dùng chung runner pool giữa repository hoặc nhóm có mức tin cậy khác nhau.
- Khôi phục cache được ghi bởi job ít tin cậy vào job có quyền cao hơn.
- Lưu token hoặc credential lâu dài trên host, trong profile người dùng, file cấu hình hoặc thư mục agent.
- Cho runner truy cập mạng nội bộ rộng, dịch vụ metadata cloud hoặc endpoint quản trị không cần thiết.
- Không kiểm soát ai được đăng ký runner, thay nhãn, thay image hoặc thay cấu hình runner group.
- Thiếu log host và kiểm tra tính toàn vẹn nên thay đổi trái phép không được phát hiện.

Đặc biệt, nhãn runner như `trusted`, `release` hoặc `production` chỉ là dữ liệu định tuyến nếu nền tảng không gắn chúng với chính sách phân quyền. Không coi nhãn là bằng chứng rằng host sạch hoặc job được phép sử dụng runner đó.

## 3. Mô hình luồng tấn công và tồn lưu

Sơ đồ mô tả một chuỗi điển hình: job ít tin cậy chạy trên runner dùng chung, làm thay đổi trạng thái host hoặc dữ liệu dùng chung; job có quyền cao hơn nhận lại trạng thái đó và tạo ra tác động tới artifact hoặc hệ thống đích.

```mermaid
flowchart TD
    Source[Pull request hoặc dependency chưa tin cậy] --> JobA[Job A chạy trên runner]
    JobA --> Host[Host, agent và workspace dùng chung]
    Host --> Persist[Trạng thái còn lại sau khi job kết thúc]
    Persist --> JobB[Job B được cấp sau đó]
    JobB --> Cred[Credential hoặc quyền của Job B]
    Cred --> Artifact[Artifact hoặc hành động phát hành]
    Artifact --> Target[Registry hoặc hệ thống đích]
    Host -.-> Evidence[Log host và audit evidence]
    JobB -.-> Evidence
```

Các điểm cần kiểm soát nằm giữa Job A và trạng thái runner, giữa trạng thái runner và Job B, và giữa Job B với hệ thống đích. Chỉ kiểm tra exit code của Job A không chứng minh host đã sạch. Chỉ xóa workspace cũng không chứng minh agent, tiến trình, cấu hình hệ thống hoặc cache đã trở về trạng thái tin cậy.

## 4. Các dạng tồn lưu thường gặp

| Dạng tồn lưu | Ví dụ trạng thái có thể còn lại | Cách ảnh hưởng tới job sau | Kiểm soát cần xem xét |
|---|---|---|---|
| Workspace và thư mục tạm | Script, file cấu hình, binary, symlink hoặc output cũ | Job sau đọc hoặc thực thi file ngoài dự kiến; file có thể bị nhầm là output mới. | Workspace riêng theo job; xóa an toàn; kiểm tra ownership và đường dẫn; tốt nhất hủy môi trường sau job. |
| Tiến trình nền | Process hoặc child process không kết thúc cùng job | Tiến trình tiếp tục quan sát file, biến môi trường hoặc giao tiếp qua mạng. | Giám sát process theo job; kết thúc toàn bộ process tree; dùng VM/container lifecycle độc lập và hủy host khi hoàn tất. |
| Service và cơ chế tự khởi động | Service, scheduled task, cron, startup item hoặc profile hook | Mã được chạy lại khi agent khởi động hoặc khi runner nhận job mới. | Quyền host hạn chế; giám sát thay đổi cấu hình; image bất biến; tái tạo host từ image đã xác minh. |
| Toolchain và package cache | Compiler, plugin, package cache, executable hoặc cấu hình build bị thay | Build sau tải hoặc thực thi nội dung đã bị thay đổi. | Cache theo miền tin cậy; kiểm tra digest và nguồn; không cho job không tin cậy ghi cache mà job release tin cậy dùng. |
| Container và image cache | Image local, layer, volume, container còn chạy hoặc runtime config | Job sau dùng image/volume bị thay hoặc container cũ vẫn có quyền trên host. | Hủy container và volume theo job; image theo digest; tránh socket host và chế độ privileged; tái tạo node. |
| Credential và profile | Token, SSH key, cloud config, registry login hoặc credential helper | Job sau hoặc tiến trình nền sử dụng credential có quyền cao hơn. | Credential ngắn hạn; cấp theo job; không ghi vào disk dùng chung; thu hồi sau khi dùng; kiểm tra log truy cập. |
| Cấu hình agent | Runner registration, hook, plugin, binary hoặc file cấu hình agent | Job mới được nhận hoặc thực thi qua agent đã bị can thiệp. | Quản lý registration chặt; xác minh agent binary và image; cập nhật từ nguồn tin cậy; tái đăng ký khi tái tạo host. |

Một số dạng tồn lưu có thể là kết quả vận hành bình thường, ví dụ cache compiler hoặc package đã tải. Điều quan trọng là xác định ai có quyền ghi, ai có quyền đọc, nội dung được xác minh thế nào và miền tin cậy nào được phép dùng lại. Cache không phải là dữ liệu đáng tin chỉ vì nó nằm trong hệ thống CI.

## 5. Các kịch bản đe dọa

### Kịch bản A: job không tin cậy để lại trạng thái trên runner dài hạn

Một runner self-hosted được dùng cho cả pull request và job release. Job pull request chạy script từ nhánh chưa review. Do runner không bị hủy sau job, trạng thái trên host hoặc thư mục dùng chung có thể tiếp tục ảnh hưởng tới job kế tiếp. Nếu job tiếp theo có quyền publish hoặc deploy, phạm vi tác động vượt xa repository ban đầu.

Mô hình cần xác định liệu job pull request có thể ghi vào workspace dùng chung, tạo process tồn tại lâu, thay đổi cấu hình host hoặc tiếp cận credential agent hay không. Kiểm soát ưu tiên là không xếp job không tin cậy và job đặc quyền trên cùng miền thực thi. Dùng runner dùng một lần cho job không tin cậy và runner riêng cho phát hành; nếu buộc phải dùng runner dài hạn, cần phân tách host/pool và có cơ chế tái tạo, xác minh trạng thái trước khi nhận job.

### Kịch bản B: cache được chuyển từ miền ít tin cậy sang miền phát hành

Job build pull request ghi cache package hoặc cache công cụ. Job release sau đó khôi phục cache đó để tiết kiệm thời gian. Nếu cache có thể chứa nội dung bị thay đổi, job release có thể sử dụng công cụ hoặc dependency không đúng nguồn.

Cache cần được phân vùng theo repository, nhánh và mức tin cậy. Không cho phép job không tin cậy ghi vào cache mà job phát hành tin cậy đọc. Với cache dùng chung bắt buộc, xác minh nội dung bằng digest, nguồn và chính sách; có thể bỏ qua cache trong job phát hành nếu không chứng minh được tính toàn vẹn. Cache miss thường an toàn hơn việc dùng lại dữ liệu không xác định nguồn gốc.

### Kịch bản C: runner có quyền host quá rộng

Một job cần build container được cấp quyền truy cập socket của container engine hoặc chạy container ở chế độ đặc quyền. Khi đó, ranh giới giữa container và host có thể không còn đủ mạnh để bảo vệ host. Nếu job xử lý mã không tin cậy, kẻ tấn công có thể tìm cách tác động tới host hoặc tài nguyên gắn vào host.

Phải đánh giá quyền thực tế của container runtime, volume mount, capability, user namespace và network. Ưu tiên builder không cần quyền host rộng, sandbox hoặc VM riêng cho job. Không cấp socket container engine, host filesystem hay quyền quản trị chỉ vì một script build yêu cầu; mọi ngoại lệ cần có chủ sở hữu và phạm vi rõ ràng.

### Kịch bản D: credential còn tồn tại sau job

Runner đăng nhập registry hoặc cloud bằng credential được lưu trong profile người dùng hay file cấu hình trên disk. Job kết thúc nhưng credential vẫn tồn tại, khiến tiến trình còn lại hoặc job sau có thể đọc lại. Credential có thể bị sử dụng ngoài thời gian và mục đích ban đầu.

Ưu tiên danh tính liên kết và token ngắn hạn được cấp theo job. Tránh lưu credential trong image nền hoặc thư mục dùng chung. Sau hành động, thu hồi hoặc để credential hết hạn; đồng thời kiểm tra log xác thực để phát hiện việc sử dụng ngoài cửa sổ dự kiến. Nếu runner có dấu hiệu bị chiếm quyền, phải coi mọi credential từng hiện diện trên host trong khoảng nghi vấn là có nguy cơ.

### Kịch bản E: agent hoặc image runner bị thay đổi

Một runner image hoặc agent binary bị cập nhật ngoài quy trình quản lý. Các job tiếp theo vẫn được điều phối bình thường nhưng thực thi trên nền tảng không còn đúng trạng thái đã phê duyệt. Vì vậy, kiểm soát chỉ ở mức repository không phát hiện được thay đổi này.

Quản lý image runner như một thành phần phát hành: tạo từ nguồn có kiểm soát, quét và ký hoặc ghi nhận digest, phê duyệt phiên bản, triển khai theo nhóm và lưu lịch sử. Agent cần cập nhật từ nguồn chính thức, có kiểm soát tính toàn vẹn và quyền cài đặt hạn chế. Thay đổi cấu hình runner phải tạo audit event và được đối chiếu với cấu hình chuẩn.

## 6. Phân tích rủi ro theo STRIDE

| Nhóm | Biểu hiện trên runner | Câu hỏi đánh giá |
|---|---|---|
| Spoofing – giả mạo | Agent hoặc runner đăng ký giả, job chạy dưới danh tính không đúng hoặc metadata runner bị giả. | Hệ thống xác thực runner và ràng buộc danh tính với pool/repository thế nào? |
| Tampering – sửa đổi | Workspace, toolchain, image, cache, agent hoặc cấu hình host bị thay đổi. | Trạng thái nào được kiểm tra trước và sau job? Có thể xác minh bằng digest hoặc image chuẩn không? |
| Repudiation – chối bỏ | Không xác định được job nào tạo thay đổi hoặc runner nào đã thực thi. | Log có liên kết run ID, runner ID, host identity, commit và artifact không? |
| Information disclosure – lộ thông tin | Job sau đọc credential hoặc dữ liệu còn lại từ job trước. | Credential có tồn tại qua job không? Workspace, disk và log có chứa dữ liệu nhạy cảm không? |
| Denial of service – từ chối dịch vụ | Process tồn lưu, workload quá tải hoặc cấu hình làm agent không nhận job. | Có giới hạn tài nguyên, watchdog, health check và cơ chế loại runner khỏi pool không? |
| Elevation of privilege – leo thang đặc quyền | Job ít tin cậy tác động host, agent hoặc credential của job có quyền cao. | Job có quyền host nào? Ranh giới container/VM có thực sự cô lập không? |

Một kịch bản tồn lưu thường liên quan đồng thời tới Tampering, Information disclosure và Elevation of privilege. Cần mô tả đường đi cụ thể từ job đầu tiên tới quyền hoặc dữ liệu của job tiếp theo thay vì chỉ ghi một nhãn rủi ro.

## 7. Kiểm soát thiết kế runner và vòng đời job

### Ưu tiên runner dùng một lần

Với job xử lý pull request, fork hoặc mã chưa được review, ưu tiên cấp một môi trường thực thi mới và hủy môi trường sau khi job kết thúc. Mô hình tốt là tạo VM hoặc sandbox từ image đã xác minh, cấp danh tính tối thiểu cho một job, thu thập log cần thiết rồi hủy toàn bộ instance và disk tạm. Việc chỉ tạo container mới trên một host dùng chung không tương đương với việc hủy host: container có thể chia sẻ kernel, runtime, volume, network hoặc socket với máy chủ.

Nếu nền tảng dùng runner pool tự mở rộng, cần xác nhận mỗi instance thực sự được tạo mới, không tái sử dụng disk hoặc volume có trạng thái không được kiểm soát, và registration credential được quản lý đúng vòng đời. Runner chỉ được đưa vào pool sau khi health check và kiểm tra image thành công.

### Phân tách theo mức tin cậy và nhiệm vụ

Tạo pool riêng cho job không tin cậy, build tin cậy, publish và deploy. Không dựa riêng vào label do workflow khai báo để phân tách quyền. Quyền truy cập pool phải được cấu hình ở phía quản trị runner/orchestrator, gắn với repository, tổ chức, môi trường và loại sự kiện. Runner có đường mạng tới production chỉ được nhận job cần đường mạng đó.

Tách runner theo nhiệm vụ giúp giảm phạm vi ảnh hưởng: runner build không cần credential production; runner deploy không cần thực thi script build từ pull request; runner quét mã không cần quyền ghi registry. Nếu có nhu cầu đặc biệt dùng chung host, cần chứng minh được ranh giới người dùng, namespace, kernel, disk, credential và mạng phù hợp với mức rủi ro.

### Làm sạch và tái tạo trạng thái

Với runner dài hạn, phải có quy trình kết thúc job bao gồm kết thúc process tree, xóa workspace và thư mục tạm, thu hồi credential, xóa container/volume, kiểm tra cache và đưa host về cấu hình chuẩn. Tuy nhiên, cleanup script chạy trong cùng host có thể bị vô hiệu hóa khi host đã bị chiếm quyền. Với job có đầu vào không tin cậy hoặc quyền cao, tái tạo từ image sạch đáng tin cậy mạnh hơn việc dựa vào cleanup.

Nếu buộc phải tái sử dụng runner, xác định các trạng thái được phép tồn tại, ai có thể ghi chúng và cách xác minh. Cache chỉ được dùng lại khi phân vùng và kiểm tra nguồn; workspace không được chia sẻ giữa job khác miền tin cậy; credential không được lưu bền; cấu hình host phải được giám sát tính toàn vẹn.

### Giới hạn quyền host và đường mạng

- Chạy agent bằng tài khoản không có quyền quản trị nếu nhiệm vụ cho phép; giới hạn quyền cài đặt phần mềm và thay đổi cấu hình hệ thống.
- Tránh container privileged, host PID/network namespace, hostPath mount rộng và quyền truy cập container socket.
- Chỉ mở outbound tới source control, registry, dịch vụ cần thiết và endpoint quản lý được phê duyệt; chặn truy cập metadata service hoặc mạng nội bộ khi không cần.
- Tách mạng và danh tính của runner theo repository, tenant và môi trường; không dùng chung credential mạng cho mọi job.
- Hạn chế khả năng runner truy cập control plane, hypervisor, dịch vụ quản trị hoặc dữ liệu của runner khác.
- Giới hạn CPU, bộ nhớ, dung lượng disk, thời gian job và số process để giảm nguy cơ từ chối dịch vụ.

## 8. Kiểm soát cache, artifact và credential giữa các job

Cache, artifact và credential là ba luồng thường bị nhầm lẫn khi đánh giá trạng thái giữa job. Chúng cần chính sách riêng:

| Luồng | Quy tắc tin cậy |
|---|---|
| Cache | Phân vùng theo nguồn và mức tin cậy; giới hạn quyền ghi; xác minh digest hoặc bỏ qua cache khi dùng cho phát hành nếu nguồn không rõ. |
| Artifact | Chuyển qua kho artifact có kiểm soát; xác định bằng digest; xác minh repository, commit, workflow, run ID và provenance trước khi publish/deploy. |
| Credential | Cấp theo job bằng danh tính ngắn hạn; không lưu trong cache, workspace hoặc image; thu hồi sau khi dùng và ghi nhận sự kiện cấp quyền. |
| Log và báo cáo | Thu thập ra hệ thống tập trung; che secret; gắn run ID và runner identity; không để job sau sửa được bằng chứng của job trước. |

Không dùng cache làm kênh chuyển giao artifact phát hành. Artifact cần có định danh và bằng chứng nguồn gốc riêng. Cũng không nên chuyển secret qua output hoặc file giữa các job; hãy để bộ điều phối hoặc identity provider cấp credential cho job có quyền khi cần.

## 9. Phát hiện, điều tra và ứng phó

### Dấu hiệu cần giám sát

- Process, service, scheduled task hoặc startup configuration xuất hiện ngoài baseline của runner.
- Runner agent binary, registration, plugin, label hoặc cấu hình thay đổi không có yêu cầu được duyệt.
- Workspace hoặc cache bị sửa bởi danh tính/job không đúng; cache hit bất thường giữa các miền tin cậy.
- Credential được sử dụng sau khi job kết thúc, từ runner khác hoặc ngoài phạm vi mạng dự kiến.
- Runner có kết nối tới endpoint nội bộ, metadata service hoặc địa chỉ không thuộc allowlist.
- Image, toolchain hoặc package digest không khớp với phiên bản đã phê duyệt.
- Job có thời gian chạy, process tree, network egress hoặc quyền truy cập file khác thường.

Log cần liên kết runner ID, host identity, job/run ID, repository, commit, workflow, image digest, thời gian cấp credential, artifact digest và sự kiện quản trị runner. Thu thập log host độc lập với workspace của job để một job bị xâm nhập không thể dễ dàng xóa bằng chứng. Đồng bộ thời gian giữa runner, orchestrator và hệ thống đích để hỗ trợ điều tra.

### Quy trình ứng phó

1. **Cách ly runner.** Ngừng nhận job mới và loại runner khỏi pool; giữ nguyên bằng chứng cần thiết theo quy trình ứng phó.
2. **Chặn credential.** Thu hồi registration token, token cloud, SSH key, registry credential và mọi secret có thể đã xuất hiện trên host trong khoảng nghi vấn.
3. **Xác định phạm vi.** Truy vết các job đã chạy trên host, repository và tenant liên quan, cache/workspace đã chia sẻ, artifact được tạo và môi trường đã triển khai.
4. **Bảo toàn bằng chứng.** Thu thập log agent, host, network, audit event, image/config baseline, job metadata và digest artifact. Không dựa vào workspace bị nghi xâm nhập làm nguồn bằng chứng duy nhất.
5. **Tái tạo runner.** Hủy host/disk có nguy cơ và dựng runner mới từ image đã xác minh. Chỉ đưa trở lại pool sau khi kiểm tra danh tính, cấu hình, mạng và agent.
6. **Đánh giá artifact và hệ thống đích.** Xác minh hoặc thu hồi artifact có nguồn tạo đáng ngờ; kiểm tra deployment trong khoảng thời gian ảnh hưởng và rollback theo quy trình vận hành.
7. **Khắc phục nguyên nhân.** Điều chỉnh pool, quyền, cache, secret và chính sách phân vùng; kiểm chứng bằng thử nghiệm trước khi mở lại công việc đặc quyền.

Xóa file nghi vấn hoặc khởi động lại agent không đủ để kết luận runner sạch. Nếu không thể chứng minh trạng thái host, hãy coi runner là không đáng tin và tái tạo nó. Phạm vi ứng phó cũng phải tính đến mọi job chạy sau thời điểm runner có thể đã bị xâm nhập.

## 10. Ví dụ vòng đời runner dùng một lần

Đoạn giả mã dưới đây minh họa các bước kiểm soát ở cấp điều phối. Tên lệnh và cú pháp cần thay đổi theo nền tảng CI/CD thực tế.

```text
on_job_requested(job):
    trust_tier = classify(job.repository, job.event, job.ref, job.environment)
    runner_image = approved_image_for(trust_tier)

    runner = create_fresh_runner(
        image_digest=runner_image.digest,
        network_policy=network_policy_for(trust_tier),
        identity=short_lived_identity_for(job),
        single_job=true
    )

    verify_runner_identity_and_health(runner)
    assign_exactly_one_job(runner, job)
    collect_logs_and_artifact_metadata(job, runner)
    revoke_job_credentials(job)
    destroy_runner_and_ephemeral_storage(runner)
    record_destruction_and_job_result(job, runner)
```

Điểm quan trọng là phân loại mức tin cậy và chọn image/policy ở phía điều phối được quản trị. Không để workflow của pull request tự khai báo rằng nó cần runner production. Danh tính ngắn hạn phải gắn với job và phạm vi cần thiết; runner được hủy cùng disk tạm sau khi đã thu thập bằng chứng.

## 11. Danh sách kiểm tra mô hình đe dọa runner

- [ ] Đã liệt kê host, agent, workspace, cache, toolchain, container runtime, credential và mạng của runner.
- [ ] Đã xác định job/repository nào có thể ghi vào trạng thái dùng chung và job nào có thể đọc lại.
- [ ] Job không tin cậy không chạy trên cùng miền thực thi với job publish hoặc deploy.
- [ ] Runner dùng một lần được tạo từ image đã xác minh và bị hủy cùng disk tạm sau job.
- [ ] Runner dài hạn có baseline, giám sát tính toàn vẹn, quyền host hạn chế và quy trình tái tạo.
- [ ] Process, service, container, volume và workspace được kiểm soát theo vòng đời job.
- [ ] Cache được phân vùng theo nguồn/mức tin cậy và không chuyển dữ liệu không xác minh vào job đặc quyền.
- [ ] Credential ngắn hạn, cấp theo job, không lưu trong workspace/cache/image và được thu hồi sau khi dùng.
- [ ] Runner không có quyền mạng, container hoặc host rộng hơn yêu cầu thực tế.
- [ ] Agent, image, registration và cấu hình runner được quản lý, xác minh và ghi audit.
- [ ] Log có thể liên kết host identity, runner ID, job/run ID, commit, credential event và artifact digest.
- [ ] Có quy trình cách ly runner, thu hồi credential, xác minh artifact và tái tạo môi trường sau sự cố.

Mô hình đe dọa runner phải được cập nhật khi thay đổi loại runner, cách dùng cache, container runtime, quyền host, mạng hoặc chính sách chia sẻ giữa repository. Chỉ khi trạng thái của job trước không thể âm thầm ảnh hưởng tới job sau và có bằng chứng xác minh điều đó, runner mới đủ điều kiện phục vụ các công việc có mức tin cậy cao hơn.
