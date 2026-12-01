# Xác định nhu cầu khác nhau của dịch vụ mới và ứng dụng đang vận hành

## 1. Hai bối cảnh sử dụng, hai loại kết quả mà developer cần

Một **Internal Developer Platform (IDP)** được thiết kế như một **sản phẩm nội bộ** giúp lập trình viên tạo dịch vụ, cấp tài nguyên, triển khai và vận hành thông qua những lộ trình được hỗ trợ (*golden paths*). Những năng lực phổ biến gồm **service catalog, software template, self-service API, kiểm tra chính sách, quản lý vòng đời dịch vụ, CI/CD và observability**.

Tuy nhiên, developer đang **tạo một dịch vụ hoàn toàn mới** và developer đang **chăm sóc một ứng dụng đã chạy production nhiều năm** không bắt đầu từ cùng điều kiện:

- Với dịch vụ mới (*greenfield*), người dùng muốn **có một điểm xuất phát đúng chuẩn, ra kết quả lần đầu sớm và tránh phải tự lắp cấu hình hạ tầng**.
- Với ứng dụng hiện hữu (*brownfield*), người dùng muốn **cải thiện cách triển khai và vận hành mà không làm gián đoạn dịch vụ, mất dữ liệu, phá vỡ hợp đồng hay đánh mất kiến thức đang có**.

Cùng một nút “Create Service” có thể rất có giá trị cho người bắt đầu từ đầu, nhưng gần như không giúp đội đang phải cập nhật pipeline của một hệ thống có database production, nhiều consumer và cấu hình thủ công tích lũy. Nếu buộc đội brownfield tạo lại repository bằng template mới, nền tảng có thể gây ra đúng loại rủi ro mà người dùng cần tránh.

**Nguyên tắc cốt lõi:** IDP phải hỗ trợ **những công việc khác nhau trong vòng đời dịch vụ**, không đồng nhất “onboard vào nền tảng” với “tạo dịch vụ mới”. Hai bối cảnh có thể dùng chung catalog, identity, API và guardrail, nhưng cần **điểm vào, hành trình, tiêu chí hoàn tất và quản lý rủi ro khác nhau**.

Mục tiêu học tập:

1. Phân biệt greenfield, brownfield và các tình huống chuyển tiếp giữa hai nhóm.
2. Mô tả Jobs-to-be-Done (JTBD), bối cảnh và kết quả của từng nhóm developer.
3. Thu thập bằng chứng về điểm nghẽn, tương thích, phụ thuộc và nợ vận hành.
4. Thiết kế cách dùng chung năng lực nền tảng nhưng có lộ trình **create** và **adopt/modernize** khác nhau.
5. Chọn cách áp dụng golden path và chính sách bảo vệ theo mức độ rủi ro.
6. Đo riêng tốc độ khởi tạo với chất lượng tiếp nhận/nâng cấp ứng dụng hiện hữu mà không đánh đổi độ tin cậy.

## 2. Định nghĩa đúng greenfield, brownfield và những trường hợp ở giữa

### 2.1. Dịch vụ mới (greenfield)

**Greenfield** trong bài này là công việc khởi tạo một đơn vị dịch vụ mà tổ chức **chưa có ứng dụng tương ứng phải giữ tính tương thích hoặc vận hành liên tục**. Người dùng có thể áp dụng template, pipeline, naming, metadata, bảo mật và observability chuẩn ngay từ đầu.

Ví dụ: một đội phát triển dịch vụ nhận thông báo mới, chưa có consumer production, chưa có dữ liệu lịch sử và cần một HTTP API để chạy staging. Điều đó tạo cơ hội đặt sẵn owner, workload identity, CI/CD, test, log/metrics và quota theo profile hỗ trợ.

Greenfield **không đồng nghĩa rủi ro bằng không**: service mới có thể xử lý thông tin nhạy cảm, tích hợp hệ thống production hoặc trở thành workload có SLA nghiêm ngặt ngay khi ra mắt. Mức kiểm soát phụ thuộc loại dữ liệu, quyền và tác động, không chỉ “mới” hay “cũ”.

### 2.2. Ứng dụng đang vận hành (brownfield)

**Brownfield** là công việc thay đổi hoặc tiếp nhận **ứng dụng/hệ thống đã tồn tại**, có trạng thái, người dùng, dữ liệu, consumer, lịch sử cấu hình hoặc trách nhiệm vận hành phải được bảo toàn. Các hoạt động có thể là:

- Đưa một service đang chạy vào service catalog mà không đổi nơi deploy.
- Bổ sung CI/CD và policy check cho ứng dụng đang deploy bằng script cũ.
- Cải thiện quyền workload, secrets, logging hoặc alerting theo từng đợt.
- Chuẩn hóa luồng cấp tài nguyên và thu hồi tài nguyên đang dùng.
- Nâng runtime, thư viện, database engine hoặc nền tảng chạy.
- Chuyển workload sang hạ tầng mới theo phương án có kiểm soát.
- Giảm số thao tác thủ công và độ lệ thuộc vào chuyên gia lâu năm.

**Không phải mọi brownfield đều là “legacy” hoặc cần viết lại.** Một service xây năm trước trên framework đang hỗ trợ cũng là brownfield nếu đã có deployment, dữ liệu và consumer cần giữ ổn định. Ngược lại, một sản phẩm mới được phát triển trên repository sao chép từ hệ thống cũ có thể mang các ràng buộc brownfield từ ngày đầu.

### 2.3. Các tình huống lai

| Tình huống | Tính chất | Cách nhìn phù hợp |
| --- | --- | --- |
| Tạo microservice mới, chưa có production consumer | Greenfield điển hình | Tạo bằng golden path từ đầu |
| Tạo service mới nhưng thay thế API cũ | Greenfield về mã nguồn, brownfield về hợp đồng và dữ liệu | Phải quản lý tương thích, chuyển traffic và rollback |
| Tiếp nhận repository có sẵn vào catalog | Brownfield, không nhất thiết di chuyển workload | Dùng lộ trình *register/adopt* |
| Thêm database mới cho service production hiện hữu | Tài nguyên mới trong bối cảnh brownfield | Bảo đảm quyền, migration dữ liệu và an toàn deploy |
| Tách một module từ monolith đang chạy | Brownfield với một phần greenfield | Duy trì tính nhất quán và hợp đồng giữa hệ thống |
| Tạo service mới từ template nhưng có dữ liệu nhạy cảm | Greenfield nhưng rủi ro cao | Mặc định và phê duyệt theo yêu cầu bảo vệ |
| Nâng cấp template cho các service được sinh từ template cũ | Brownfield vòng đời | Không mặc định rằng thay template sẽ tự cập nhật các repo đã tạo |

Thay vì hỏi “service này thuộc loại cũ hay mới?”, hãy hỏi **có trạng thái, phụ thuộc, hợp đồng hoặc vận hành hiện hữu nào không được phép phá vỡ**.

## 3. So sánh hai Jobs-to-be-Done đầu cuối

### 3.1. JTBD cho dịch vụ mới

> **Khi** tôi bắt đầu một HTTP API mới cho nhóm, **tôi muốn** tạo repository và triển khai được service trên staging theo chuẩn, **để** bắt đầu viết tính năng mà không phải tự thiết kế pipeline, identity, log và cấu hình an toàn từ đầu.

**Bắt đầu:** developer đã có nhu cầu nghiệp vụ và muốn khởi tạo service thuộc loại workload được hỗ trợ.

**Kết thúc có ý nghĩa:** service deploy được vào môi trường mục tiêu, có owner, test/policy đạt yêu cầu, người dùng tìm được endpoint, logs/metrics và bước tiếp theo. Tạo repository thành công **chưa đủ**.

### 3.2. JTBD cho ứng dụng đang vận hành

> **Khi** tôi tiếp nhận hoặc cải tiến một service production đang có consumer và dữ liệu, **tôi muốn** áp dụng các khả năng chuẩn của platform từng bước, **để** giảm công sức deploy và xử lý sự cố mà vẫn bảo toàn hành vi, quyền, dữ liệu, khả năng phục hồi và cam kết dịch vụ hiện tại.

**Bắt đầu:** service đang tồn tại, có owner, hoặc đang thiếu owner/metadata rõ; có đường deploy và cách vận hành hiện hành cần khảo sát.

**Kết thúc có ý nghĩa:** capability được chọn đã hoạt động thật trên hệ thống hiện hữu, rủi ro được kiểm soát, các tiêu chí tương thích và vận hành đạt yêu cầu; có bằng chứng xác minh, owner chịu trách nhiệm và đường quay lui nếu thay đổi chưa ổn.

Không nhất thiết kết thúc brownfield bằng “đã chuyển toàn bộ sang platform mới”. Với phạm vi thí điểm là đăng ký catalog, kết quả hoàn tất có thể chỉ là **metadata ownership chính xác, các liên kết vận hành hợp lệ và không làm gián đoạn deployment hiện tại**.

### 3.3. Bảng so sánh từ góc nhìn người dùng

| Khía cạnh | Dịch vụ mới (greenfield) | Ứng dụng đang vận hành (brownfield) |
| --- | --- | --- |
| Mục tiêu hàng đầu | Ra dịch vụ đầu tiên đúng chuẩn và nhanh | Cải thiện liên tục mà không phá những gì đang chạy |
| Điểm bắt đầu | Chọn loại workload, owner, template | Khảo sát repository, runtime, pipeline, dữ liệu, owner, phụ thuộc |
| Câu hỏi quan trọng | “Tôi nên bắt đầu ở đâu và chọn mẫu nào?” | “Cái gì đang chạy, ai dùng, sẽ bị ảnh hưởng nếu đổi?” |
| Cấu hình | Có thể áp mặc định nhất quán | Có drift, ngoại lệ, tham số cũ và ràng buộc tương thích |
| Tài nguyên | Tạo mới, quota và quyền theo profile | Phát hiện, nhập metadata, đối soát và thay đổi tài nguyên có sẵn |
| Dữ liệu | Có thể chưa có dữ liệu thật | Có dữ liệu, schema, backup, thời hạn lưu và khôi phục |
| Consumer | Chưa có hoặc đang thử nghiệm | Có client, batch, job và tích hợp có thể không được ghi đủ |
| Triển khai | Time to first deploy | Change risk, rollout, rollback, release continuity |
| Bảo mật | Áp chính sách ngay từ đầu | Giảm drift và quyền quá rộng mà không làm gián đoạn |
| Vận hành | Thiết lập owner, alert, runbook từ đầu | Kế thừa và cải thiện alert/runbook, SLO, lịch trực |
| Lỗi quan trọng | Khởi tạo thất bại, thiếu quyền, template sai | Regression, downtime, mất dữ liệu, mất khả năng rollback |
| Tiêu chí thành công | Service dùng được, đủ metadata/telemetry | Chuyển đổi an toàn, vận hành tốt hơn, không vi phạm cam kết |
| Kênh truy cập | Portal/template, CLI, API | Import/discovery, audit, diff, workflow thay đổi, API/CLI |
| Người liên quan | Developer, platform, security, tech lead | Thêm SRE, database owner, consumer, change approver, business owner |

Hai nhóm có thể dùng **cùng capability identity, catalog, policy và observability**; khác nhau chủ yếu ở ranh giới, cách tiếp nhận, thứ tự thay đổi và bằng chứng hoàn tất.

## 4. Các nhu cầu đặc trưng khi tạo dịch vụ mới

Greenfield nên được thiết kế theo nguyên tắc **mặc định tốt, lựa chọn đúng vai trò và thời gian đến kết quả đầu tiên ngắn**.

### 4.1. Khám phá đường đi được hỗ trợ

Developer cần biết:

- Nên dùng template nào cho HTTP API, worker, batch hoặc event consumer?
- Workload, runtime, phiên bản và môi trường nào đang được hỗ trợ?
- Ai sở hữu template, khi lỗi thì hỏi ai, điều kiện thay đổi version là gì?
- Sẽ được tạo ra những tài nguyên và giới hạn quota nào?
- Có ví dụ, tài liệu và bước tiếp theo phù hợp mức kinh nghiệm không?

Một portal đẹp nhưng không cho biết template nào còn được bảo trì vẫn gây khó. Catalog và mô tả template cần giúp chọn **đường phù hợp**, không chỉ liệt kê tên công cụ.

### 4.2. Khởi tạo có mặc định an toàn

Với workload tiêu chuẩn, những thành phần có thể tạo/kiểm tra theo mặc định:

| Thành phần | Mục đích |
| --- | --- |
| Repository và cấu trúc code | Có điểm bắt đầu đã kiểm thử, không phải copy repo cũ mơ hồ |
| Service ID và owner | Có danh tính nhất quán để quản trị vòng đời |
| Pipeline CI | Build, test, kiểm tra an toàn và metadata |
| Cấu hình triển khai | Đường deploy staging có điều kiện và trạng thái rõ |
| Workload identity và secret reference | Tránh cấp quyền tùy tiện hoặc ghi secret vào mã nguồn |
| Log, metrics, tracing tối thiểu | Có thể quan sát sau khi deploy |
| Runbook khởi đầu | Biết cách kiểm tra kết quả, phục hồi lỗi phổ biến và liên hệ hỗ trợ |
| Quota/profile | Người dùng chọn nhu cầu có ý nghĩa, không tự điền hàng chục tham số hạ tầng |

Nên dùng **tùy chọn nâng cao trong giới hạn** cho những quyết định có ý nghĩa như workload type, môi trường, profile tài nguyên. Không làm đơn giản bằng cách cấp quyền rộng hoặc bỏ kiểm tra policy.

### 4.3. Self-service cho người mới và người làm lặp lại

Người mới có thể cần wizard giải thích rõ các bước. Developer quen thuộc có thể muốn gọi API/CLI từ terminal hoặc pipeline. Hai kênh nên dùng **cùng hợp đồng provisioning, chính sách và trạng thái**, tránh trường hợp portal cho phép nhưng CLI bị từ chối hoặc ngược lại.

Self-service thực sự nghĩa là người dùng **đạt kết quả dùng được** mà không phải chờ hỗ trợ thủ công ngoài quy trình đã định nghĩa. HTTP **202 Accepted**, nút hiển thị “Success” hoặc repo đã tạo không phải bằng chứng đầy đủ cho kết quả đầu cuối.

### 4.4. Chống tạo ra nợ brownfield ngay từ đầu

Một dịch vụ mới sẽ trở thành hệ thống đang vận hành sau khi được sử dụng. Vì vậy golden path ban đầu phải đặt nền cho:

- Cập nhật owner khi nhân sự/đội thay đổi.
- Quản lý phiên bản template, runtime và chính sách.
- Thay đổi tài nguyên/quota và thu hồi khi ngừng sử dụng.
- Xem deployment history, rollback và đường điều tra sự cố.
- Tương thích với service catalog và telemetry trong suốt vòng đời.

Nếu template tạo mã nguồn nhanh nhưng không có khả năng nâng cấp hoặc quản trị ownership, nền tảng đang **tạo thêm brownfield khó bảo trì** mỗi lần người dùng bấm Create.

## 5. Những nhu cầu đặc trưng của ứng dụng đang vận hành

Điểm xuất phát của brownfield là **hệ thống có thật cần được bảo toàn**, không phải một trang trống. Trước khi đề xuất áp dụng tiêu chuẩn mới, cần hiểu bản đồ hiện trạng và những phần không thể thay đổi tùy tiện.

### 5.1. Khám phá tài sản và trách nhiệm hiện có

Các câu hỏi đầu tiên:

1. Service đang chạy ở cluster/VM/platform nào, thuộc những môi trường nào?
2. Repository, build, artifact registry, pipeline, manifest/IaC và cách deploy hiện tại nằm ở đâu?
3. Đội nào đang sở hữu, ai trực/on-call, ai duyệt thay đổi production?
4. Dữ liệu lưu tại đâu, ai sở hữu schema, chính sách backup/retention và khả năng phục hồi là gì?
5. Consumer, API contract, cron/job và tích hợp bên ngoài nào phụ thuộc dịch vụ?
6. Có cấu hình hoặc secrets nào đang được quản lý thủ công không?
7. SLO, runbook, dashboard, alert và lịch sử sự cố có ở đâu; chúng có đáng tin không?
8. Những thay đổi nào từng gây lỗi hoặc cần rollback?

Không coi “không có thông tin trong catalog” là “không có service”. Nguồn thực có thể phân tán; cần cơ chế **discovery/import và đối soát** với người chịu trách nhiệm.

### 5.2. Giữ tính tương thích và giới hạn phạm vi ảnh hưởng

Brownfield quan tâm đặc biệt đến:

- **API compatibility:** endpoint, schema, auth, error semantics và client cũ.
- **Data compatibility:** schema migration, dữ liệu lịch sử, backup, restore, tính nhất quán.
- **Runtime compatibility:** version, thư viện, container image, hệ điều hành, framework.
- **Deployment continuity:** job lịch trình, rollout, điều kiện sẵn sàng, rollback và cửa sổ thay đổi.
- **Network/identity:** DNS, certificate, firewall, service account, secret rotation.
- **Operational contracts:** SLO, alerting, incident response, backup/restore, capacity.

Mọi thay đổi có thể có *blast radius* lớn hơn phạm vi repository đang sửa. Chẳng hạn chuyển một service sang container chuẩn có thể đồng thời đổi IP, identity, đường kết nối database và log format. Đội platform phải giúp người dùng xác định và kiểm chứng tác động, không chỉ tạo manifest mới.

### 5.3. Áp dụng dần thay vì “đập đi xây lại”

Một hành trình brownfield có thể chia thành các mức độc lập:

1. **Khám phá:** biết service nào đang chạy, nguồn dữ liệu và owner thực.
2. **Đăng ký:** đưa metadata đáng tin vào catalog, không đổi runtime.
3. **Quan sát:** liên kết đúng dashboard, runbook, deployment history, alert và người trực.
4. **Kiểm soát:** kiểm tra chính sách, inventory quyền/quota và đánh giá drift.
5. **Chuẩn hóa workflow:** đưa một số bước CI/CD hoặc provisioning lặp lại vào API/pipeline chung.
6. **Hiện đại hóa khi có lý do:** nâng runtime, di chuyển hạ tầng hoặc thay chiến lược deploy theo kế hoạch kiểm chứng và quay lui.

Không phải mọi service cần hoàn tất cả sáu mức trong một quý. Kết quả của mỗi mức nên là **capability đang dùng được và đã xác minh**, thay vì một nhãn “migrated” chung chung.

### 5.4. Giá trị của đường “adopt existing”

Một IDP hữu ích cho brownfield nên cho phép:

- Đăng ký service đang có bằng service ID/owner, xác nhận không trùng định danh.
- Đọc hoặc liên kết repository, pipeline, runtime, môi trường và liên hệ vận hành hiện tại.
- Xem **diff** giữa hiện trạng và tiêu chuẩn mong muốn thay vì áp cấu hình mới mù quáng.
- Chọn cải tiến theo mức độ an toàn, có dry run/plan khi phù hợp.
- Xác định việc nào có thể tự phục vụ và việc nào cần phê duyệt hay chủ sở hữu phụ thuộc.
- Theo dõi tiến độ, lỗi, trạng thái tạm dừng và bằng chứng xác minh.
- Giữ cách triển khai đang chạy trong khi tiếp nhận các phần không gây gián đoạn.

Điểm này phân biệt **“tạo service từ template”** với **“đưa service có sẵn vào hệ sinh thái IDP”**. Cả hai đều quan trọng, nhưng không thể giả định template sinh ra hôm nay tự cập nhật mọi ứng dụng từng tồn tại.

## 6. Phân nhóm theo rủi ro và khả năng áp dụng, không chỉ theo tuổi ứng dụng

Không nên định nghĩa hai lộ trình cứng rồi áp cho tất cả service. Một brownfield không có dữ liệu thật trên staging có thể đổi pipeline tương đối dễ; một service greenfield xử lý thanh toán có thể cần nhiều kiểm soát hơn.

| Chiều phân nhóm | Những câu hỏi cần trả lời | Ảnh hưởng tới thiết kế |
| --- | --- | --- |
| **Dữ liệu/trạng thái** | Stateless hay stateful? Có dữ liệu cần bảo toàn, cơ chế restore? | Migration, backup, rollback, schema compatibility |
| **Độ quan trọng** | RTO/RPO, SLO, tác động tài chính/khách hàng? | Change windows, approval, canary và theo dõi rủi ro |
| **Mức tương thích** | Bao nhiêu consumer, hợp đồng có version, phụ thuộc nào khó thay? | Contract testing, dual-run, chuyển dần traffic |
| **Mức drift** | Cấu hình, identity, runtime, tài nguyên lệch chuẩn tới đâu? | Thứ tự remediation, ngoại lệ, mức tự động hóa |
| **Cách deploy hiện hành** | Thủ công, script, CI/CD, GitOps? | Chiến lược tiếp nhận từng bước |
| **Ownership** | Owner/runbook đầy đủ hay người hiểu hệ thống đã chuyển đội? | Khám phá, ghi nhận tri thức, quy trình xác minh |
| **Môi trường** | Dev/staging/production có tương đương không? | Pilot/simulation và khả năng xác minh |
| **Vòng đời** | Mới tạo, hoạt động ổn định, dự định ngừng, cần migration? | Đầu tư chuẩn hóa hay xây đường sunset |
| **Quy mô** | Lưu lượng, batch window, quota và giới hạn tài nguyên? | Capacity planning và cấu hình profile |

Một số ví dụ:

| Trường hợp | Phân loại hữu ích | Hướng bắt đầu |
| --- | --- | --- |
| HTTP API mới, stateless, staging | Greenfield tiêu chuẩn, rủi ro tương đối thấp | Template + golden path tạo service |
| API production chạy nhiều năm, nhiều client | Brownfield có ràng buộc compatibility | Inventory, contract tests, rollout theo giai đoạn |
| Monolith có database giao dịch | Brownfield stateful, rủi ro dữ liệu | Khảo sát phụ thuộc, backup/restore, migration plan |
| Service vừa tạo nhưng đã có traffic và dữ liệu | Hệ thống đang vận hành dù tuổi còn mới | Quản lý thay đổi như brownfield |
| Job batch cũ ít chạy, sắp ngừng | Brownfield gần cuối vòng đời | Chuẩn hóa metadata/audit, ưu tiên kế hoạch ngừng thay vì migration toàn diện |

**Đánh giá rủi ro thực của thay đổi quan trọng hơn nhãn greenfield/brownfield.**

## 7. Nghiên cứu người dùng trong hai bối cảnh

Để thiết kế IDP đúng, không chỉ hỏi developer có thích portal hoặc tool mới. Cần thu thập **một nhiệm vụ đầu cuối gần đây** ở từng bối cảnh và đối chiếu với dữ liệu thực.

### 7.1. Câu hỏi dành cho người tạo service mới

1. Lần gần nhất bạn cần một service mới là khi nào? Bạn phải đạt kết quả gì?
2. Bạn chọn template, runtime và môi trường dựa trên thông tin nào?
3. Quyết định cấu hình nào bạn phải hỏi người khác hoặc copy từ repo cũ?
4. Bạn dùng portal, CLI, API hay ticket? Vì sao?
5. Bước nào khiến bạn chờ, sửa lại hoặc bỏ golden path?
6. Bạn biết service đã triển khai thành công, có log và owner đúng bằng cách nào?
7. Sau lần đầu deploy, bạn có phải tự làm thêm việc vận hành nào không có trong mẫu?

### 7.2. Câu hỏi dành cho người sở hữu ứng dụng đang chạy

1. Ai là owner và những nhóm/consumer nào phụ thuộc dịch vụ hiện tại?
2. Lần gần nhất bạn thay pipeline, secret, runtime, quota hoặc policy là khi nào?
3. Bạn lo điều gì nhất khi nhận đề nghị chuyển sang một lộ trình chuẩn?
4. Những cấu hình không được phép thay đổi, dữ liệu phải giữ và hợp đồng client nào đang tồn tại?
5. Có cách thử tương đương production mà không ảnh hưởng người dùng thật không?
6. Nếu thay đổi thất bại, bạn biết rollback như thế nào và ai chịu trách nhiệm?
7. Những thao tác thủ công nào lặp lại và có thể chuẩn hóa mà không phải di chuyển service?
8. Điều gì khiến một thay đổi đáng làm: giảm thời gian deploy, ít sự cố, dễ tìm owner, nâng runtime hay yêu cầu bảo mật?

### 7.3. Phải hỏi cả người chịu rủi ro

Không chỉ có developer. Với brownfield production, thường cần phỏng vấn **SRE/on-call, DBA hoặc owner dữ liệu, security, nhóm sở hữu API/consumer, tech lead và người phê duyệt thay đổi**. Họ có thể chỉ ra tác động vô hình với người làm giao diện, như job chạy đêm, rollback không thể đảo schema hoặc alerting liên kết với runtime cũ.

Một yêu cầu “tự deploy nhanh” hợp lý cho staging có thể không thể áp dụng y nguyên lên một dịch vụ production có điều kiện thay đổi bắt buộc. Phỏng vấn nhiều vai trò nhằm **xác định hợp đồng và kiểm soát đúng mức**, không nhằm thêm phê duyệt không cần thiết.

### 7.4. Đối chiếu với hành vi thực tế

| Nguồn | Dịch vụ mới | Ứng dụng đang vận hành |
| --- | --- | --- |
| Quan sát | Chọn template, điền input, chạy pipeline, tìm endpoint | Kiểm tra diff, tìm owner, rollout, điều tra lỗi/rollback |
| Ticket | Thiếu quyền tạo repo, chọn sai template, lỗi CI đầu tiên | Hỗ trợ change, cấp quyền cũ, cấu hình drift, runtime upgrade |
| Event telemetry | Bắt đầu tạo, chọn mẫu, deploy verified, first-pass success | Assessed, plan approved, migration step, validation, rollback |
| Repository/CI | Version template, cấu hình tạo ban đầu | Pipeline hiện hữu, build scripts, lockfile, drift và compatibility |
| Catalog/observability | Owner và telemetry mặc định sau tạo | Owner accuracy, liên kết runbook, alert/SLO và incident history |
| Phản hồi sau tác vụ | Mức dễ bắt đầu và thời gian tới kết quả | Niềm tin vào thay đổi, độ rõ rủi ro và cách phục hồi |

Khi dữ liệu mâu thuẫn, kiểm tra phạm vi: sự kiện **repository_created** đo được một phần greenfield nhưng không đo deploy; **migration_completed** có thể được phát khi kế hoạch áp dụng xong nhưng consumer chưa được kiểm thử. Mọi metric phải gắn với kết quả mà người dùng thật sự cần.

## 8. Hai hành trình người dùng không nên bị ép thành một workflow

Một cách để nhận ra sự khác nhau là vẽ **hai hành trình** và đánh dấu các điểm chung. Chúng có thể gặp nhau ở catalog, policy và vận hành, nhưng **thứ tự ra quyết định** rất khác.

### 8.1. Hành trình greenfield: từ ý tưởng đến lần deploy đầu

~~~mermaid
flowchart TD
    A[Developer cần service mới] --> B[Khám phá loại workload và template được hỗ trợ]
    B --> C[Chọn owner, môi trường, profile hợp lệ]
    C --> D{Identity và quota hợp lệ?}
    D -->|Chưa| E[Trả lý do và hướng sửa / xin quyền]
    E --> C
    D -->|Có| F[Tạo repo, CI/CD và metadata catalog]
    F --> G[Kiểm tra build, test, policy]
    G --> H{Đạt điều kiện?}
    H -->|Chưa| I[Thông báo lỗi có ngữ cảnh và cách khắc phục]
    I --> G
    H -->|Có| J[Deploy môi trường mục tiêu]
    J --> K[Xác minh endpoint, owner, log và metrics]
    K --> L[Hoàn tất công việc, bàn giao hướng dẫn vận hành]
~~~

**Nút thắt thường thấy:** khó chọn template, thiếu quyền tạo repository, bắt lỗi quá muộn, dịch vụ đã tạo nhưng không tìm được endpoint hoặc dashboard. Phần lớn các vấn đề này có thể cải thiện bằng **mặc định, khả năng khám phá, validation và phản hồi liền mạch**.

### 8.2. Hành trình brownfield: từ kiểm kê đến thay đổi an toàn

~~~mermaid
flowchart TD
    A[Owner muốn áp dụng năng lực IDP cho ứng dụng hiện hữu] --> B[Khám phá service, repo, runtime, dữ liệu và phụ thuộc]
    B --> C[Xác nhận owner và đường vận hành hiện tại]
    C --> D[Đánh giá drift, policy và blast radius]
    D --> E{Mức thay đổi nào an toàn ở hiện trạng?}
    E -->|Chỉ metadata| F[Đăng ký catalog và liên kết vận hành không đổi runtime]
    E -->|Cần đổi workflow / runtime| G[Tạo plan, diff, tiêu chí tương thích và rollback]
    G --> H[Kiểm tra quyền, phê duyệt phù hợp và rehearsal]
    H --> I[Triển khai từng giai đoạn / canary / cutover theo trường hợp]
    I --> J{Đạt xác minh hành vi và SLO?}
    J -->|Không| K[Dừng, điều tra và rollback / forward-fix có kiểm soát]
    K --> G
    J -->|Có| L[Chốt owner, runbook, monitoring và trạng thái adopt]
    F --> L
~~~

Sơ đồ không có nghĩa mọi ứng dụng hiện hữu bắt buộc phải migrate runtime. **Đăng ký catalog và xác minh owner** có thể là một thay đổi độc lập, an toàn hơn việc thay pipeline hoặc cluster trong cùng đợt.

### 8.3. Điểm giao nhau và điểm không thể dùng chung

| Phần workflow | Có thể dùng chung? | Lý do |
| --- | --- | --- |
| Service ID và owner | Có | Cả hai cần ownership, tra cứu và audit |
| Policy decision và quyền tối thiểu | Có lõi chung | Rule áp dụng theo bối cảnh/rủi ro/môi trường khác |
| Theo dõi trạng thái yêu cầu | Có | Cần request ID, owner và nguyên nhân thất bại |
| Catalog và dashboard liên kết | Có | Greenfield tạo mới; brownfield import/đối soát |
| Template tạo repository | Chủ yếu greenfield | Không nên tạo lại repo đang phục vụ consumer |
| Khám phá phụ thuộc và kiểm tra compatibility | Chủ yếu brownfield | Phải giữ trạng thái và hợp đồng đang chạy |
| Deployment/verification engine | Có thể dùng chung sau khi chuẩn hóa | Brownfield thường cần cutover, rollback và rehearsal riêng |
| Workflow ngừng service/thu hồi | Có thể dùng chung theo vòng đời | Phải cân nhắc dữ liệu/retention và consumer hiện hữu |

## 9. Thiết kế IDP: năng lực chung, điểm vào khác nhau

Thay vì xây **hai nền tảng** hoàn toàn tách biệt, có thể thiết kế những capability chung phục vụ hai đường đi theo chính sách, profile và điều kiện khác nhau.

### 9.1. Kiến trúc khái niệm

~~~mermaid
flowchart TB
    subgraph ENTRY[Trải nghiệm và điểm vào]
      N[Create new service]
      B[Adopt / improve existing service]
      C[Catalog & runbooks]
      D[CLI / API / portal]
    end
    subgraph CORE[Năng lực IDP dùng chung]
      I[Service identity, owner và metadata]
      P[Policy, quota, approval và audit]
      W[Workflow / orchestration và trạng thái]
      O[Observability, events và support]
    end
    subgraph SYSTEMS[Hệ thống đang vận hành]
      G[Git và CI/CD]
      H[Infra, IAM, secrets và provisioning]
      S[Service runtime, database và telemetry]
    end
    N --> I
    B --> I
    C --> I
    D --> W
    N --> W
    B --> W
    I --> P
    W --> P
    W --> O
    W --> G
    W --> H
    W --> S
    O --> S
~~~

Đây là sơ đồ **khái niệm minh họa**, không mặc định một công cụ cụ thể hoặc kiến trúc duy nhất. Điểm cần giữ là **contract của identity, policy, events, ownership và trạng thái** nhất quán khi nhiều giao diện hoặc golden path sử dụng.

### 9.2. Các lựa chọn sản phẩm cần khác nhau

| Khả năng | Với service mới | Với service hiện hữu |
| --- | --- | --- |
| **Service catalog** | Tạo entry và owner khi khởi tạo, đảm bảo không trùng ID | Import, reconcile và xác nhận owner; có thể gắn liên kết đến công cụ cũ |
| **Software template** | Tạo repository, pipeline và cấu hình mặc định | Gợi ý diff/patch có kiểm soát; không ghi đè tùy tiện |
| **Self-service API** | Create/provision theo profile | Discover/import/update với idempotency và kiểm tra thay đổi |
| **Golden path** | Đường từ chọn mẫu đến lần deploy được xác minh | Đường assess → plan → adopt → validate theo giai đoạn |
| **Policy/guardrail** | Mặc định đúng ngay khi tạo | Kiểm tra hiện trạng, ưu tiên remediation và quản lý ngoại lệ |
| **Observability** | Tạo liên kết metrics/logs/tracing từ đầu | Kết nối nguồn đang có, giữ continuity và xác nhận alert |
| **Vận hành nền tảng** | Đảm bảo onboarding nhanh, template/version được duy trì | Đảm bảo migration không gián đoạn, hỗ trợ compatibility, rollback |

### 9.3. Một catalog có thể chứa cả hai nhóm

Catalog không nên chỉ liệt kê service được sinh ra từ template hiện tại. Một hệ thống có owner, consumer và rủi ro cao nhất tổ chức có thể đang dùng repo hoặc pipeline cũ. Nếu bị loại khỏi catalog vì “chưa theo đường chuẩn”, đội on-call sẽ mất một điểm tra cứu quan trọng.

Một mô hình thực tế có thể ghi:

- **Inventory status:** discovered, ownership_verified, catalog_registered.
- **Platform adoption:** not_assessed, partially_adopted, adopted_supported_capabilities.
- **Runtime/deployment profile:** hệ thống nào đang chạy, công nghệ/phiên bản hỗ trợ ra sao.
- **Policy assessment:** compliant, exception_approved, action_required, not_yet_assessed.
- **Operational links:** dashboard, runbook, on-call, incident, deployment history.

Những trạng thái này **không tương đương nhau**. Đăng ký service vào catalog không chứng minh đã chuyển runtime, và trạng thái policy chưa đánh giá **không được hiểu là compliant**.

## 10. Hợp đồng dữ liệu và API cần hỗ trợ cả “create” lẫn “adopt”

Khi developer tự phục vụ qua portal, CLI hoặc automation, một hợp đồng có ý nghĩa hơn là một giao diện đẹp: nó phải cho biết người dùng có quyền làm gì, hệ thống sẽ thay đổi đối tượng nào và bằng chứng hoàn tất ra sao.

### 10.1. Ví dụ cấu hình dịch vụ mới

~~~yaml
# Ví dụ học thuật, không phải schema production.
operation: create_service
service:
  id: notifications-api
  owner_group: messaging-team
  workload_type: http-api
  template: http-api-standard
  template_version: "2.1"
  environment: staging
  profile: small
expectations:
  - "Repository và pipeline có owner"
  - "Test và policy kiểm tra trước deploy"
  - "Endpoint staging được xác minh"
  - "Service xuất hiện trong catalog cùng log/metrics"
~~~

Đầu vào greenfield là **ý định tạo một service mới**. Trước khi thực hiện, IDP cần kiểm tra trùng ID, quyền của người khởi tạo, quota, template được hỗ trợ và điều kiện policy. Sau khi thực hiện, cần trả kết quả có thể xác minh.

### 10.2. Ví dụ cấu hình tiếp nhận service hiện hữu

~~~yaml
# Ví dụ học thuật, không phải schema production.
operation: adopt_existing_service
service:
  id: payments-api
  owner_group: payments-team
  repository_ref: "scm://payments/payments-api"
  environment: production
  runtime_profile: existing-k8s-workload
adoption_scope:
  - register_catalog
  - verify_ownership
  - attach_runbook_and_dashboards
change_controls:
  modify_runtime: false
  modify_network: false
  modify_data: false
  require_owner_acknowledgment: true
verification:
  - "Catalog trỏ đến đúng service đang chạy"
  - "Owner, on-call và runbook được xác nhận"
  - "Không thay deployment hay quyền hiện tại"
~~~

Đầu vào brownfield cần chỉ rõ **tài nguyên tham chiếu hiện tại**, phạm vi thay đổi được phép và điều kiện không được vi phạm. Nếu chưa xác minh ownership hoặc chưa đối soát ID, hệ thống nên chặn thao tác nguy hiểm thay vì tự tạo một bản sao có tên gần giống.

### 10.3. Đừng coi mọi yêu cầu là thao tác đồng bộ

Với công việc dài như provision, assess hoặc migrate, API có thể trả một request ID và **trạng thái trung gian**. Ví dụ:

~~~http
POST /platform/v1/service-adoptions
Content-Type: application/json
Idempotency-Key: adopt-payments-catalog-01

{
  "service_id": "payments-api",
  "scope": ["register_catalog", "verify_ownership"]
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "adoption-127",
  "state": "accepted",
  "status_url": "/platform/v1/requests/adoption-127"
}
~~~

**Accepted** chỉ nói yêu cầu đã được nhận, không xác nhận hoàn tất. Một lần gọi bị timeout có thể đã tạo tài nguyên; cần idempotency, tra cứu trạng thái và cơ chế hòa giải an toàn. API phải áp dụng policy, quyền tối thiểu, audit và ownership cho cả create lẫn adopt, kể cả khi portal không được sử dụng.

### 10.4. Trạng thái quy trình tiếp nhận brownfield

Có thể thiết kế những trạng thái mang nghĩa rõ ràng:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **discovered** | Có bằng chứng service tồn tại nhưng owner/metadata có thể chưa xác minh |
| **ownership_verified** | Người có thẩm quyền xác nhận owner và tài sản tham chiếu |
| **assessed** | Có hiện trạng, phụ thuộc, policy gaps và rủi ro đã ghi |
| **planned** | Có kế hoạch/phạm vi thay đổi, tiêu chí rollback và điều kiện thực hiện |
| **in_progress** | Đang áp dụng những phần được phép; theo dõi tiến độ |
| **validation_pending** | Đã áp dụng bước kỹ thuật nhưng chưa xác minh kết quả cuối |
| **adopted** | Các capability **trong scope** đạt điều kiện nghiệm thu |
| **blocked** | Bị chặn do thiếu quyền, dữ liệu, policy hoặc phụ thuộc; có lý do và owner |
| **rollback_in_progress** | Đang khôi phục theo kế hoạch đã được xác định |
| **failed / cancelled** | Không đạt hoặc dừng; cần giữ audit và trạng thái thực của tài nguyên |

**Adopted phải kèm scope.** Một service được adopt cho mục tiêu catalog vẫn có thể tiếp tục deploy qua pipeline cũ; không nên báo “100% đã lên IDP” nếu người dùng hiểu đó là đã chuẩn hóa toàn bộ deployment và hạ tầng.

## 11. Với brownfield, migration là quyết định riêng, không phải định nghĩa onboarding

Một trong những sai lầm tốn kém là đồng nhất **onboard IDP** với **di chuyển toàn bộ ứng dụng sang cluster, pipeline hoặc runtime mới**. Nhiều giá trị có thể cung cấp trước migration: catalog, owner, runbook, policy visibility, observability links và quy trình yêu cầu tài nguyên có trạng thái.

### 11.1. Tách các mức thay đổi

| Mức can thiệp | Ví dụ | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **Quan sát/đăng ký** | Import service catalog, kiểm tra owner, liên kết dashboard | Dữ liệu sai, quyền xem metadata, ghi đè nguồn dữ liệu chuẩn |
| **Kiểm tra không thay đổi runtime** | Chạy policy scan, tạo scorecard, xem drift | False positive, quyền đọc và thông tin nhạy cảm |
| **Bổ sung khả năng** | Gắn log chuẩn, cảnh báo hoặc CI check mới | Tác động build, alert noise, tương thích plugin |
| **Thay đổi quy trình deploy** | Chuyển sang pipeline được hỗ trợ, còn giữ runtime | Khác biệt artifact, rollback, permission, release window |
| **Thay đổi runtime/infra** | Chuyển cluster, VM/container, network, secrets | Traffic, identity, DNS, capacity, data flow, downtime |
| **Thay đổi dữ liệu/kiến trúc** | Migrate database, tách monolith, đổi event contract | Toàn vẹn dữ liệu, consumer, backward compatibility, recovery |

Rủi ro thường tăng khi chạm tới **dữ liệu, traffic và hợp đồng bên ngoài**. Không dùng điểm chấm độ cũ của service làm căn cứ duy nhất; cần threat model/change risk theo thực tế.

### 11.2. Checklist trước một thay đổi có rủi ro

1. **Chủ sở hữu:** ai quyết định scope, ai thực hiện và ai chịu trách nhiệm khi sự cố?
2. **Baseline:** SLO, error rate, traffic, latency, resource use, backup hiện tại là gì?
3. **Tài sản phụ thuộc:** API consumer, jobs, queues, database, external integrations có được biết đủ không?
4. **Kế hoạch kiểm thử:** test compatibility, contract, performance và security phù hợp loại thay đổi.
5. **Khả năng phục hồi:** rollback có thật sự khả thi khi đã thay schema/dữ liệu? Nếu không, forward-fix và backup/restore đã được thử chưa?
6. **Rollout:** canary, blue/green hoặc thay đổi theo lô có phù hợp trạng thái/data consistency không?
7. **Quan sát:** signal nào xác nhận an toàn sau thay đổi? Ai trực và khi nào dừng?
8. **Cửa sổ thay đổi/duyệt:** các điều kiện bắt buộc của môi trường và loại dữ liệu đã được đáp ứng?
9. **Kế hoạch quay lui và liên lạc:** người dùng/consumer biết cách báo lỗi và khôi phục ra sao?
10. **Xác minh sau thay đổi:** kết quả có đạt tiêu chí đầu cuối, không chỉ “job completed”?

**Không hứa rollback một migration dữ liệu là thao tác bấm nút.** Schema change không tương thích hoặc giao dịch đã được ghi sang hệ thống mới có thể khiến rollback phức tạp, cần chiến lược migration có kiểm thử và phục hồi dữ liệu riêng.

### 11.3. Chuẩn hóa phần dùng lại, giữ quyền quyết định phù hợp

IDP có thể chuẩn hóa **assessment schema, event log, mẫu kế hoạch, contract testing, policy decision, liên kết metrics và trạng thái**. Nhưng owner của ứng dụng đang vận hành phải tham gia quyết định chuyển traffic, xử lý dữ liệu và chấp nhận thay đổi rủi ro. Platform tự động hóa công việc chung; nó không thay thế trách nhiệm vận hành và quyết định nghiệp vụ.

## 12. Chính sách bảo vệ: cùng nguyên tắc nhưng cách áp dụng khác

Tính nhất quán của IDP không có nghĩa **một mức kiểm soát giống hệt nhau** cho mọi trường hợp. Nền tảng cần áp dụng các nguyên tắc chung như **quyền tối thiểu, quota, audit, owner, bảo vệ dữ liệu và khả năng phục hồi**, nhưng cách thực thi phụ thuộc môi trường, loại dữ liệu, độ quan trọng và trạng thái hiện tại.

### 12.1. Áp chuẩn từ đầu và xử lý drift

| Lĩnh vực | Với greenfield | Với brownfield |
| --- | --- | --- |
| Identity/IAM | Cấp identity mới theo chuẩn; chặn quyền vượt phạm vi ngay khi tạo | Kiểm kê quyền thực; so sánh với chính sách mục tiêu; cắt giảm theo kế hoạch tránh gián đoạn |
| Secrets | Dùng secret reference và cơ chế cấp phát hợp lệ từ đầu | Phát hiện secret được hardcode hoặc phân tán; lập kế hoạch rotation không làm hỏng kết nối |
| Network | Gán policy/profile mạng theo workload | Phân tích luồng thật, consumer và firewall hiện tại trước thay đổi |
| Resource quota | Kiểm tra profile trước khi cấp | Đối soát mức sử dụng và capacity; không đột ngột hạ quota gây lỗi |
| CI/CD policy | Bổ sung checks theo template ban đầu | Thử checks ở chế độ đánh giá hoặc pilot, sửa false positives và plan chuyển chế độ cưỡng chế |
| Metadata/owner | Bắt buộc owner hợp lệ khi đăng ký | Xác minh owner thực, ghi nguồn và chất lượng dữ liệu trước khi tự động hóa |
| Audit | Ghi nhận tạo mới và các thay đổi từ đầu | Liên kết lịch sử hiện có khi có thể; không giả vờ đã có audit quá khứ |
| Backup/restore | Chọn profile phù hợp và kiểm tra trước khi có dữ liệu quan trọng | Xác minh kế hoạch hiện tại, thử restore và migration theo yêu cầu dữ liệu |

Brownfield thường có khoảng cách giữa **trạng thái mong muốn** và **trạng thái thực tế**. Guardrail nên đưa ra cách xử lý: chặn thay đổi nguy hiểm mới, lập remediation được ưu tiên và theo dõi ngoại lệ có giới hạn. Không nên tự động “đưa tất cả về mặc định” nếu làm hỏng workload đang chạy.

### 12.2. Chọn mức can thiệp dựa trên điều kiện

Một policy engine có thể cho các loại kết quả:

1. **Allow:** thao tác chuẩn được thực hiện theo quyền/quota hiện tại.
2. **Deny with guidance:** từ chối rõ lý do, điều kiện nào phải sửa và đường hỗ trợ hợp lệ.
3. **Approval required:** ngoại lệ hoặc thay đổi có rủi ro cần người có thẩm quyền quyết định.
4. **Assess only:** phát hiện drift hoặc vi phạm tiềm tàng, nhưng chỉ ghi nhận và lập kế hoạch remediation trong giai đoạn an toàn.

Đây là **phân loại thiết kế**, không phải bộ trạng thái bắt buộc của một hệ thống policy cụ thể. Quan trọng là quyết định không bị lẫn với lỗi không rõ nguyên nhân, và mọi thao tác có thể truy vết.

### 12.3. Ví dụ “security shift-left” trong hai bối cảnh

Với một API mới, template có thể tạo sẵn cấu hình secret đúng và chạy policy checks trong CI. Developer gặp lỗi ngay khi chuẩn bị deploy, khi dữ liệu thật chưa xuất hiện và chi phí sửa thấp.

Với một API hiện hữu đang dùng secret trong môi trường cũ, việc xoay tất cả secrets cùng lúc có thể gây lỗi kết nối. Một lộ trình phù hợp là **đo hiện trạng, phân loại tài nguyên, chuẩn bị cơ chế cấp secret mới, thử với một phần workload, theo dõi kết quả rồi chuyển dần**.

Cả hai cùng nhằm **không lộ bí mật, không cấp quá quyền**, nhưng brownfield cần kế hoạch chuyển đổi có thể quan sát và phục hồi.

## 13. Đo trải nghiệm khác nhau theo nhiệm vụ

Nhu cầu khác nhau đòi hỏi **chỉ số outcome khác nhau**. Một dashboard chung chỉ báo “số service trên catalog” sẽ không chỉ ra liệu greenfield có được khởi tạo dễ hơn, hay brownfield có thay đổi an toàn hơn.

### 13.1. Chỉ số cho dịch vụ mới

| Kết quả cần cải thiện | Chỉ số gợi ý | Lưu ý |
| --- | --- | --- |
| Ra dịch vụ đầu tiên nhanh | **Time to first verified deploy** | Từ bắt đầu job đến endpoint/health được xác minh, không chỉ repository created |
| Tự phục vụ | **First-time self-service completion rate** | Đếm case của người đủ điều kiện, tách có/không hỗ trợ thủ công |
| Mặc định đúng chuẩn | Tỷ lệ service có owner, CI/test, policy, log/metrics đầy đủ | Xác minh kết quả thực, không chỉ field trong template |
| Ít phải sửa lại | **First-pass success**, số retry/rework/case | Phân biệt retry nội bộ an toàn và thao tác mò của người dùng |
| Khả năng khám phá | Tỷ lệ chọn đúng template và hoàn tất đường được hỗ trợ | So sánh theo workload và người dùng mới/quen |
| Tải hỗ trợ | Ticket hoặc phút hỗ trợ trên mỗi case | Có thể có người bỏ cuộc mà không tạo ticket |

**Ví dụ minh họa:** 40 job tạo service HTTP API staging hợp lệ đã kết thúc hoặc đến hạn theo dõi; 30 đạt tiêu chí deploy verified. Completion rate = 30/40 = **75%** theo định nghĩa đó. Nếu chỉ đếm 36 repository được tạo thì báo “90% hoàn tất” sẽ gây hiểu sai.

### 13.2. Chỉ số cho ứng dụng đang vận hành

| Kết quả cần cải thiện | Chỉ số gợi ý | Lưu ý |
| --- | --- | --- |
| Biết tài sản và người chịu trách nhiệm | Tỷ lệ service được khám phá, owner và runbook **đã xác minh** | Không coi import metadata chưa kiểm chứng là adopted hoàn toàn |
| Tiếp nhận capability an toàn | Tỷ lệ **eligible services** hoàn tất adoption theo **scope** | Scope catalog-only khác scope đổi pipeline |
| Giảm thời gian thao tác sau khi tiếp nhận | Thời gian deploy/change hoặc xử lý ticket của cùng loại công việc | So sánh cùng cohort và policy |
| Giữ độ tin cậy | Sự cố liên quan thay đổi, regression, rollback, SLO/error budget | Không diễn giải một kỳ không có sự cố như bảo đảm tuyệt đối |
| Xử lý drift | Tỷ lệ policy gaps đã remediation, ngoại lệ có owner/hạn xem xét | Tránh đánh đồng không được đánh giá với compliant |
| Hỗ trợ nâng cấp | Thời gian nâng version an toàn, số service bị chặn vì phụ thuộc | Ghi cả những service không thể di chuyển ngay |
| Quản lý vòng đời | Tài nguyên mồ côi, service sắp ngừng, deprecation đúng hạn | Chống tích lũy nợ vận hành |

Với brownfield, “số service migrated” có thể là output; **giá trị** phải gắn với khả năng vận hành, bảo mật, giảm thao tác và không phá hợp đồng. Một migration không cần thiết chỉ để tăng tỷ lệ adopted có thể làm xấu kết quả.

### 13.3. Không dùng cùng mẫu số cho hai loại adoption

Nếu tổ chức có 200 service đang chạy và 20 service mới được tạo trong quý, số này không thể trở thành một mẫu số “220 service cần theo golden path” mà không xác định điều kiện áp dụng.

- **Greenfield adoption:** phần **job tạo service mới thuộc loại workload được hỗ trợ** sử dụng golden path phù hợp.
- **Brownfield catalog coverage:** phần **service hiện hữu nằm trong scope kiểm kê** có owner/metadata đã xác minh.
- **Brownfield capability adoption:** phần **service hiện hữu đủ điều kiện cho capability đã chọn** hoàn tất quá trình tiếp nhận và xác minh theo scope.
- **Modernization success:** phần **thay đổi đủ điều kiện** đạt tiêu chí compatibility, độ tin cậy và kết quả vận hành đã thống nhất.

Mỗi chỉ số có **mẫu số, cửa sổ quan sát, trạng thái đang mở, tiêu chí loại trừ và nguồn dữ liệu** khác nhau. Không cộng các tỷ lệ rồi tuyên bố một “mức trưởng thành IDP” chung khi chúng đo những công việc không tương đương.

### 13.4. Gợi ý event telemetry theo đường đi

| Greenfield event | Brownfield event | Trường chung hữu ích |
| --- | --- | --- |
| service_creation_started | service_discovered | case_id, service_id, occurred_at |
| template_selected | ownership_verified | owner_group, source_system |
| repository_created | adoption_assessed | environment, workload_type |
| deployment_started | change_plan_prepared | stage, reason_code |
| deployment_verified | compatibility_verified | attempt_id, outcome |
| service_creation_completed | capability_adoption_completed | policy_version, correlation_id |
| service_creation_abandoned | migration_paused / rolled_back | actor_role (nếu cần), audit ref |

Không nhất thiết mỗi dòng phải tạo một event có tên giống hệt bảng; đây là **gợi ý taxonomy**. Điều cần thiết là **một case có thể nối qua các hệ thống**, phân biệt lần thử lại, ghi lý do và trạng thái theo ngữ nghĩa rõ. Không ghi token, dữ liệu khách hàng hoặc thông tin nhạy cảm không cần cho mục đích đo.

### 13.5. Chỉ số bảo vệ và chi phí dịch chuyển

Tăng tốc greenfield mà khiến nhiều service thiếu owner hoặc không có alert không phải thành công bền vững. Giảm thời gian deploy brownfield nhưng tăng rollback, on-call hoặc lỗi dữ liệu cũng không phải cải thiện.

Với cả hai, cần xem **nỗ lực của developer, platform, SRE và security**, cùng:

- Quyền vượt mức cần thiết và số ngoại lệ không có owner.
- Tài nguyên không được thu hồi, quota/cost bất thường.
- Lỗi pipeline, deploy, service health và khả năng phục hồi.
- Ticket/100 công việc đủ điều kiện, thời gian hỗ trợ thủ công.
- Khả năng xác minh kết quả và tìm thông tin vận hành.

Không dùng telemetry để xếp hạng nhân viên; mục đích là tìm **điểm nghẽn của hệ thống công việc**.

## 14. Hai tình huống minh họa: service mới và service production đang chạy

Toàn bộ tên, điều kiện và số liệu trong phần này là **giả định để học phương pháp**, không phải dữ liệu thực của một công ty.

### 14.1. Trường hợp A: tạo notifications-api mới

Một đội cần HTTP API gửi thông báo nội bộ, chưa có traffic production hay dữ liệu lịch sử. Họ muốn tạo repository, pipeline, service identity và staging deployment để phát triển tính năng.

**Quan sát hiện trạng giả định:**

- Developer đọc ba nguồn tài liệu để biết template được hỗ trợ.
- Họ copy repository cũ, tự thêm CI/policy và dashboard.
- Pipeline đầu tiên lỗi do thiếu quyền workload identity.
- Sau khi tạo repository, họ không biết endpoint staging hoặc người hỗ trợ.

**Nhu cầu:** lộ trình tạo API theo chuẩn từ một điểm vào rõ, có validation sớm, trạng thái và bằng chứng deploy hoàn tất.

**Phương án thử:** software template HTTP API với owner bắt buộc, CI/test/policy mặc định, quyền theo service identity, staging profile, dashboard và đường debug được liên kết trong catalog.

**Tiêu chí thành công:** developer tạo được service triển khai trên staging, biết nơi xem log/metrics và không phải nhờ người khác ngoài quy trình đã định nghĩa. Đo P50/P90 time to first verified deploy, completion và first-pass success trên cùng cohort.

### 14.2. Trường hợp B: tiếp nhận payments-api đang chạy production

Một đội đang vận hành API thanh toán với database production, một số consumer có phiên bản cũ, pipeline tự xây và lịch trực hiện tại. Họ muốn tăng độ rõ ownership, thêm policy check và giảm thao tác deploy thủ công.

**Quan sát hiện trạng giả định:**

- Catalog chưa có service entry chính xác, nhưng ứng dụng vẫn phục vụ traffic.
- CI đang dùng script và một secret reference cũ; deployment có bước phê duyệt thủ công.
- Một số consumer phụ thuộc schema và cách xử lý lỗi hiện tại.
- Dashboard/runbook tồn tại nhưng không được liên kết với repository.

**Nếu áp template tạo mới trực tiếp:** có nguy cơ tạo duplicate service, thay cấu hình network/identity, mất khả năng rollback hoặc thay đổi pipeline khi chưa kiểm tra consumer. Đây là một **chuyển đổi có rủi ro** chứ không phải đơn giản “create service”.

**Phương án thử theo giai đoạn:**

1. Xác minh service ID, owner và phạm vi hạ tầng đang chạy.
2. Import catalog entry, liên kết dashboard, runbook, on-call và deployment history.
3. Đánh giá policy gaps và các thay đổi có thể thực hiện mà không đổi runtime.
4. Đưa policy check vào CI theo lộ trình phù hợp, phân biệt phát hiện drift và chặn thay đổi mới.
5. Thử cải tiến pipeline với service owner, có test compatibility, rehearsal và rollback plan.
6. Chỉ cân nhắc thay runtime/cluster nếu có kết quả kinh doanh/vận hành rõ và đánh giá an toàn đạt yêu cầu.

**Tiêu chí thành công:** service được tiếp nhận vào capability đã chọn, ownership và liên kết vận hành đúng; deployment sau thay đổi có thể xác minh; không tăng vi phạm policy, regression hoặc rủi ro mất dữ liệu.

### 14.3. Bảng quyết định từ hai tình huống

| Câu hỏi | notifications-api (mới) | payments-api (đang vận hành) |
| --- | --- | --- |
| Bắt đầu ở đâu? | Chọn template HTTP API | Khảo sát repository, runtime, dữ liệu và consumer |
| Khi nào hoàn tất? | Deploy staging và telemetry đạt yêu cầu | Scope adoption đạt kiểm chứng và ứng dụng tiếp tục ổn định |
| Rủi ro chính? | Template không phù hợp, cấu hình thiếu, chưa có owner | Regression, dữ liệu, quyền, thay đổi consumer, rollback |
| Năng lực IDP ưu tiên? | Create golden path, catalog registration, CI/policy | Catalog import, assessment, diff, migration workflow |
| Có thể tự động đến đâu? | Phần lớn bước chuẩn trong profile hỗ trợ | Theo scope: tự động đánh giá/metadata, thay đổi runtime có kiểm soát |
| Ai tham gia? | Developer, platform, owner, security phù hợp | Thêm SRE, DBA, consumer và change approver khi cần |
| Đo như thế nào? | First deploy verified, time-to-result, first-pass success | Adoption by scope, compatibility, rollback, SLO, giảm việc thủ công |

### 14.4. Phân tích một yêu cầu lai

Nếu đội muốn tạo **notifications-v2** thay thế API thông báo cũ, đây không còn là greenfield thuần: có client, lịch sử dữ liệu, DNS, queue hoặc hợp đồng sự kiện phải giữ. Dù tạo repo bằng template mới, lộ trình vẫn cần **assessment và kế hoạch chuyển traffic/dữ liệu** như brownfield. Đây là ví dụ rõ rằng nhãn “mới” của mã nguồn không đủ để phân loại rủi ro.

## 15. Đưa phát hiện vào roadmap sản phẩm của IDP

Khi một nền tảng được dùng bởi cả người tạo dịch vụ mới và đội chăm sóc ứng dụng hiện hữu, backlog dễ bị thiên lệch về greenfield vì demo “Create Service” trực quan, dễ trình bày và dễ đo. Brownfield có thể mang **giá trị tổng thể cao hơn** nếu phần lớn hệ thống quan trọng của tổ chức đã hoạt động từ trước.

### 15.1. Phân biệt cơ hội với giải pháp

| Phát hiện từ người dùng | Cơ hội sản phẩm | Giải pháp có thể thử |
| --- | --- | --- |
| Developer mới không biết template được hỗ trợ | Giảm thời gian khám phá và ra service đầu tiên | Mô tả template, validation, lộ trình Create |
| Nhiều service production không tìm được owner | Tăng khả năng tìm tài sản vận hành đáng tin | Catalog import, đối soát owner, liên kết runbook |
| Ứng dụng cũ có policy drift nhưng change risk cao | Giảm rủi ro theo từng bước, không gây downtime | Assessment, report/diff, remediation workflow |
| Mỗi đội deploy theo script riêng | Giảm lỗi và công sức deploy lặp lại | Pipeline chuẩn, adapter cho đường hiện tại, pilot theo loại workload |
| Service mới tạo rất nhanh nhưng khó nâng cấp sau một năm | Giảm nợ vòng đời từ template | Version management, upgrade guidance, lifecycle API |
| Đội brownfield ngại adopt vì sợ bị ép chuyển cluster | Giảm rào cản tiếp nhận những năng lực hữu ích | “Adopt catalog only” với phạm vi không đổi runtime |

Từng đề xuất cần có **bằng chứng, cohort, kết quả mong muốn và ràng buộc**. Không kết luận rằng “mua portal mới” giải quyết được metadata sai hoặc rằng “viết lại service” là cách duy nhất để có CI/CD chuẩn.

### 15.2. Khung ưu tiên hai trục: giá trị và rủi ro thay đổi

Một cách sắp xếp đơn giản:

| | **Rủi ro thay đổi thấp** | **Rủi ro thay đổi cao** |
| --- | --- | --- |
| **Giá trị cao** | Thí điểm sớm, ví dụ catalog owner verification hoặc greenfield staging template chuẩn | Khảo sát sâu, chia giai đoạn, chứng minh recovery trước khi rollout |
| **Giá trị chưa rõ/thấp** | Thử nhỏ nếu chi phí thấp, làm rõ nhu cầu trước khi phát triển lớn | Thường chưa phù hợp tự động hóa rộng; xem kế hoạch riêng, giảm scope hoặc tạm hoãn |

Trong bảng này, **rủi ro** không chỉ là chi phí code: nó gồm compatibility, dữ liệu, quyền, downtime, độ không chắc chắn và khả năng phục hồi. Một use case có rủi ro cao nhưng bắt buộc vì an toàn/tuân thủ **không thể bị loại chỉ do giá trị ngắn hạn khó đo**; nó cần kế hoạch quản lý rủi ro riêng.

### 15.3. Danh mục cân bằng cho vòng đầu

Một portfolio có thể chọn:

1. **Lộ trình greenfield:** tạo một loại HTTP API staging được sử dụng phổ biến, có owner và telemetry.
2. **Lộ trình brownfield nhẹ:** đưa service hiện hữu vào catalog, xác minh owner và liên kết runbook mà không thay runtime.
3. **Capability dùng chung:** service identity, policy validation, trạng thái workflow và event contract.
4. **Điểm thử brownfield sâu hơn:** với một service phù hợp, thử CI/observability hoặc phiên bản runtime mới có plan và khả năng rollback.

Không bắt buộc làm đồng thời tất cả. **Sắp xếp theo phụ thuộc:** nếu chưa có service identity đáng tin, cả tạo service mới lẫn tiếp nhận service hiện hữu đều khó quản trị. Nếu phần lớn tổ chức cần import ownership trước, capability đó có thể được ưu tiên hơn việc mở rộng template cho nhiều runtime.

### 15.4. Phân cấp lộ trình thay vì một mức compliance chung

Một roadmap thực tế có thể định nghĩa các mức hỗ trợ theo capability:

| Cấp áp dụng | Ý nghĩa | Áp dụng thường thấy |
| --- | --- | --- |
| **Discoverable** | Service được biết đến, tìm được owner và vị trí vận hành | Brownfield đầu kỳ |
| **Observable** | Có log/metrics/runbook liên kết và người hỗ trợ rõ | Cả hai |
| **Policy-assessed** | Có kiểm tra và báo cáo điều kiện policy, trạng thái ngoại lệ minh bạch | Brownfield cần lộ trình remediation |
| **Standard workflow** | Một hoặc vài công việc có API/CI/CD chuẩn, kiểm chứng được | Greenfield hoặc brownfield đã sẵn sàng |
| **Lifecycle-supported** | Có upgrade, change, incident, deprecation, retirement có owner | Cả hai ở mức trưởng thành hơn |

Các cấp là **mô hình giải thích**, không phải chứng nhận chính thức. Một service có thể đạt cấp khác nhau theo từng capability; vì vậy cần ghi chính xác **scope và bằng chứng**.

## 16. Kiểm chứng với hai pilot có tiêu chí thành công riêng

Đội platform có thể chạy hai thí điểm nhỏ để tránh suy diễn rằng cùng một hành trình sẽ hiệu quả cho mọi ứng dụng.

### 16.1. Pilot greenfield: tạo API staging

**Nhóm tham gia:** developer lần đầu dùng golden path và developer quen với CLI/API, cùng loại workload được hỗ trợ.

**Phạm vi:** template HTTP API, staging profile, CI/test/policy, owner/catalog và observability mặc định.

**Điều cần theo dõi:**

1. Người dùng có tìm được đường đúng và hiểu đầu vào không?
2. Có thể tự tạo service, deploy và xác minh endpoint không?
3. Bao nhiêu case cần nhờ platform engineer hoặc phải rời đường chuẩn?
4. Template tạo ra cấu hình an toàn và có owner/metrics thực không?
5. Khi lỗi, người dùng có biết bước tiếp theo và có thể tự phục hồi không?

**Tiêu chí đánh giá:** completion rate, first-pass success, P50/P90 thời gian đến verified deploy, support/case và guardrail về ownership, policy, resource quota.

### 16.2. Pilot brownfield: tiếp nhận một service hiện hữu

**Nhóm tham gia:** một hoặc vài service có owner rõ, ứng dụng chưa yêu cầu migration runtime bắt buộc, có người chịu trách nhiệm kiểm chứng.

**Phạm vi đầu:** import metadata/cấu hình được phép đọc, xác minh owner, liên kết runbook/dashboard và đánh giá policy gap. Nếu thí điểm sau này thay pipeline, coi đó là một **thay đổi khác** có plan/rollback riêng.

**Điều cần theo dõi:**

1. Các nguồn có đồng ý về service ID, owner và nơi chạy không?
2. Có liên kết chính xác tới repository, pipeline, logs/metrics và on-call không?
3. Một thao tác adopt có vô tình thay runtime, quyền, DNS hoặc tài nguyên không?
4. Có thể tìm service đúng và xử lý sự cố dựa trên catalog không?
5. Kết quả đã được owner xác nhận hay chỉ là thao tác import tự động?
6. Nếu gặp conflict hoặc thiếu quyền, có trạng thái blocked và đường khắc phục không?

**Tiêu chí đánh giá:** tỷ lệ metadata/owner được xác minh, tỷ lệ hoàn tất theo scope, thời gian tìm đúng runbook, số xung đột import và **không thay đổi ngoài scope**.

### 16.3. So sánh có trách nhiệm

Không lấy thời gian onboarding greenfield 20 phút so trực tiếp với thời gian hiện đại hóa production hai tuần để kết luận nền tảng brownfield kém hơn. Đó là những công việc khác nhau:

- **Greenfield:** đo thời gian/effort đi từ ý định tạo đến lần deploy được xác minh.
- **Brownfield:** đo thời gian/effort và mức an toàn của **một change scope cụ thể** như đăng ký catalog, bổ sung CI check hoặc chuyển runtime.
- **Cả hai:** đo tính tự chủ, hỗ trợ, policy, ownership, độ tin cậy và khả năng nhìn thấy kết quả.

Nếu muốn so sánh mức cải thiện, dùng **baseline riêng trong từng cohort và scope**, không dùng một giá trị trung bình chung.

### 16.4. Quy tắc quyết định sau pilot

| Kết quả quan sát | Hành động hợp lý |
| --- | --- |
| Người mới tạo service nhanh hơn, kiểm soát đúng | Chuẩn hóa đường greenfield và mở rộng theo workload tương đồng |
| Service brownfield import thành công nhưng owner không chính xác | Sửa nguồn ownership và quy trình cập nhật, chưa mở rộng import mù quáng |
| Adoption brownfield gây nhiều conflict và không có rollback đáng tin | Thu hẹp scope, cải thiện diff/validation, kiểm chứng lại trước runtime change |
| Telemetry báo thành công nhưng người dùng vẫn phải hỏi endpoint/runbook | Sửa tiêu chí completion và trải nghiệm kết quả |
| Người dùng bỏ golden path do workload khác biệt hợp lệ | Ghi nhận ngoại lệ, đánh giá thêm profile/đường hỗ trợ |
| Giảm ticket developer nhưng tăng nhiều giờ on-call | Đánh giá lại tổng chi phí vận hành và trách nhiệm hỗ trợ |

Kết quả pilot nên dẫn tới quyết định **giữ, mở rộng, sửa, tạm dừng hoặc bỏ** một phương án cụ thể. Không mặc định phải mở rộng công cụ vì đã đầu tư xây nó.

## 17. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Coi brownfield như một project greenfield | Duplicate service, làm mất cấu hình hoặc thay đổi hệ thống đang chạy | Có đường discover/adopt/assess riêng |
| Xem tuổi ứng dụng là thước đo rủi ro | Bỏ sót service mới nhưng đã có traffic/dữ liệu quan trọng | Đánh giá state, consumer, SLO, blast radius và khả năng restore |
| Buộc migration để được dùng catalog | Những service quan trọng nhất nằm ngoài inventory | Cho phép đăng ký/quan sát mà không đổi runtime |
| Coi “đã có entry catalog” là đã chuẩn hóa tất cả | Báo adoption sai, không thấy khoảng trống CI/observability | Ghi adoption theo capability và scope |
| Tự động áp lại template mới lên repo hiện hữu | Ghi đè cấu hình cần thiết, gây regression | Dùng diff, upgrade plan, version và thử nghiệm |
| Coi HTTP Accepted là hoàn tất | Hệ thống vẫn đang cấp phát hoặc đang chờ xác minh | Phân biệt request state và kết quả cuối |
| Không phân biệt dự án migration và adoption | Roadmap lớn, không có giá trị từng phần | Tách registration, assessment, workflow, runtime change |
| Cắt quyền/quota production đột ngột để đạt compliance | Outage và thiếu khả năng phục hồi | Đánh giá drift, remediation theo giai đoạn, phê duyệt phù hợp |
| Chỉ đo thời gian tạo repo | Bỏ sót deploy, quyền, logging, owner | Đo tới first verified deploy |
| Chỉ đo số service migrated | Khuyến khích thay đổi không cần thiết, che rủi ro | Đo outcome theo scope, tương thích, SLO và support |
| Chỉ hỏi người dùng portal | Không thấy script, CLI và vận hành ngoài nền tảng | Phỏng vấn và đo qua nhiều kênh |
| Không ghi owner khi tiếp nhận service | Không ai có quyền xác minh kết quả và ứng cứu | Xác thực ownership trước thao tác có tác động |
| Không kiểm tra phụ thuộc dữ liệu | Khả năng rollback giả tạo, mất hoặc sai dữ liệu | Contract testing, migration plan, backup/restore rehearsal |
| Bỏ qua vòng đời sau tạo mới | Tích lũy service cũ không nâng cấp được | Thiết kế ownership, versioning, nâng cấp và retirement ngay từ đầu |

Điểm chung của các sai lầm là **đánh giá theo tính năng đã triển khai thay vì kết quả và trách nhiệm của người dùng trong từng bối cảnh**.

## 18. Bài tập thực hành: thiết kế hai đường sử dụng IDP cho cùng tổ chức

### 18.1. Tình huống

Giả định tổ chức có hai nhóm:

- **Đội A** muốn tạo một worker mới xử lý sự kiện, chưa có consumer production. Họ cần repository, test, pipeline, queue, service identity và dashboard staging.
- **Đội B** sở hữu một batch service đang chạy production với database và lịch cron quan trọng. Họ muốn thêm catalog entry, chuẩn hóa cảnh báo và sau đó đánh giá nâng runtime, nhưng không muốn thay lịch chạy hoặc đường kết nối dữ liệu khi chưa kiểm thử.

Đội platform có một service catalog, một số software template, self-service API cấp tài nguyên và một pipeline được hỗ trợ cho staging. Chưa có cơ chế tự động import mọi service cũ một cách đáng tin.

### 18.2. Nhiệm vụ nhóm

1. **Viết hai JTBD:** mỗi nhóm nêu hoàn cảnh, kết quả và ràng buộc không thể phá vỡ.
2. **Chọn scope đầu tiên:** với đội A, golden path worker staging; với đội B, xác minh ownership/catalog và liên kết vận hành trước khi đổi runtime.
3. **Vẽ hành trình thực:** nêu các bước từ lúc bắt đầu tới kết quả đã xác minh, bao gồm lỗi và nơi cần hỗ trợ.
4. **Ghi hợp đồng đầu vào/đầu ra:** service ID, owner, workload, môi trường, quota, phụ thuộc và tiêu chí hoàn tất.
5. **Lập bảng tài sản/phụ thuộc brownfield:** repository, runtime, database, cron, consumer, backup, on-call, SLO và các điều kiện thay đổi.
6. **Phân loại mức rủi ro:** bước nào chỉ đọc, bước nào đổi cấu hình, bước nào đổi traffic/dữ liệu?
7. **Đề xuất hai pilot:** mỗi pilot có outcome riêng, telemetry, chỉ số chính và guardrail.
8. **Thiết kế đường ngoại lệ:** nếu worker chưa có template phù hợp hoặc batch service không thể đổi runtime, người dùng làm gì tiếp?
9. **Nêu điều kiện dừng:** những tín hiệu nào buộc phải tạm dừng pilot hoặc quay lui?
10. **Báo cáo quyết định:** năng lực nào dùng chung, năng lực nào cần lộ trình riêng và vì sao?

### 18.3. Mẫu bảng để điền

| Câu hỏi | Đội A: tạo worker mới | Đội B: batch service đang chạy |
| --- | --- | --- |
| Công việc đầu cuối | ... | ... |
| Điều kiện bắt đầu | ... | ... |
| Trạng thái/tài sản có trước | ... | ... |
| Quyền và người chịu trách nhiệm | ... | ... |
| Dữ liệu hoặc consumer phải bảo toàn | ... | ... |
| Năng lực IDP cần dùng | ... | ... |
| Kết quả được xác minh | ... | ... |
| Điều kiện rollback/khôi phục | ... | ... |
| Mức can thiệp an toàn đầu tiên | ... | ... |
| Chỉ số thành công | ... | ... |
| Guardrail | ... | ... |

Các dấu ba chấm là chỗ điền sau khảo sát thật, không phải dữ liệu của một tổ chức cụ thể.

### 18.4. Bài toán chỉ số minh họa

Giả sử một pilot kéo dài đủ để phân loại trạng thái cuối của những case hợp lệ:

| Nhóm công việc | Case đủ điều kiện | Đạt kết quả cuối được xác minh | Cần hỗ trợ thủ công ngoài quy trình | Có kết quả lỗi/bỏ dở |
| --- | ---: | ---: | ---: | ---: |
| Tạo worker staging (greenfield) | 30 | 24 | 8 | 6 |
| Đăng ký catalog có owner đúng cho batch service (brownfield, scope metadata) | 20 | 18 | 5 | 2 |

Các số **hoàn toàn giả định**. Hai cột “cần hỗ trợ” và “kết quả lỗi/bỏ dở” có thể **giao nhau**: một case được hỗ trợ nhưng vẫn thất bại hoặc được hỗ trợ rồi thành công. Vì vậy không được cộng trực tiếp chúng để trừ khỏi tổng.

Với định nghĩa trên:

- **Completion greenfield:** 24/30 = **80%**.
- **Completion brownfield catalog scope:** 18/20 = **90%**.

Không kết luận brownfield dễ hơn greenfield chỉ vì 90% lớn hơn 80%: hai nhóm thực hiện **hai công việc khác nhau**, có tiêu chí hoàn tất và rủi ro khác nhau. Muốn tính **self-service completion** cần dữ liệu case cụ thể cho thấy trong 24 hoặc 18 case thành công, có bao nhiêu case **không** cần can thiệp thủ công ngoài quy trình. Chỉ biết 8/30 và 5/20 từng cần hỗ trợ là **chưa đủ** để tính chính xác phần giao với nhóm hoàn tất.

### 18.5. Câu hỏi tự kiểm tra

1. Vì sao “onboard một service vào IDP” chưa đủ để xác định cần chạy template tạo mới hay workflow tiếp nhận?
2. Nếu repository vừa tạo có consumer production và schema dữ liệu cũ, những đặc điểm brownfield nào đã xuất hiện?
3. Một service được đăng ký catalog nhưng vẫn deploy bằng pipeline cũ nên báo trạng thái adoption thế nào?
4. Vì sao chỉ số **time to first deploy** phù hợp greenfield hơn một migration production phức tạp?
5. Khi đánh giá policy drift của brownfield, khi nào nên dùng chế độ đánh giá trước thay vì cưỡng chế thay đổi ngay?
6. Nếu tự động hóa API trả trạng thái “success” nhưng consumer gặp regression, tiêu chí hoàn tất đang thiếu gì?
7. Vì sao cần có owner và cách phục hồi riêng cho bước thay đổi dữ liệu?
8. Có thể đem lại giá trị gì cho một service hiện hữu **mà không cần di chuyển runtime**?
9. Nếu catalog chỉ chứa service do template mới sinh, đội on-call có thể bỏ lỡ rủi ro nào?
10. Những capability nào cần dùng chung cho Create và Adopt để người dùng không phải học hai hệ thống độc lập?

## 19. Checklist thiết kế năng lực IDP cho hai bối cảnh

- [ ] Đã xác định **service mới, service hiện hữu hoặc tình huống lai** theo trạng thái và phụ thuộc thực, không chỉ tuổi code.
- [ ] Có **JTBD riêng** và điểm kết thúc được xác minh cho mỗi loại công việc.
- [ ] Có khảo sát **người tạo dịch vụ, người sở hữu production và nhóm chịu rủi ro** phù hợp.
- [ ] Với greenfield, đã xem khả năng khám phá template, input hợp lệ, mặc định an toàn và first verified deploy.
- [ ] Với brownfield, đã kiểm kê **repository, runtime, dữ liệu, consumer, owner, pipeline, policy và observability**.
- [ ] Đã phân biệt **đăng ký catalog, đánh giá drift, áp dụng CI/policy và migration runtime** là các scope riêng.
- [ ] Có lựa chọn **adopt existing** không buộc tạo repo mới hoặc chuyển workload.
- [ ] Có hợp đồng chung cho **service ID, ownership, trạng thái, quyền, quota, audit và event telemetry**.
- [ ] Self-service API/CLI/portal áp dụng kiểm soát nhất quán và giải thích lỗi có hướng khắc phục.
- [ ] Các ranh giới policy của **staging/production, dữ liệu và workload** được xác định theo rủi ro.
- [ ] Với thay đổi brownfield có tác động, đã có **diff/plan, compatibility test, rollback/restore và owner phê duyệt**.
- [ ] Không gọi **repository created, API accepted hoặc import completed** là hoàn tất nếu kết quả người dùng chưa được xác minh.
- [ ] Metric greenfield và brownfield có **mẫu số, cohort, scope và cửa sổ theo dõi riêng**.
- [ ] Có theo dõi **sự cố, regression, policy drift, tải hỗ trợ và chi phí vận hành** sau pilot.
- [ ] Nguồn dữ liệu catalog được xác minh; trạng thái **not assessed** không bị hiểu là compliant.
- [ ] Có **đường ngoại lệ** cho service hoặc workload chưa phù hợp với golden path.
- [ ] Template có owner và kế hoạch nâng cấp, để service mới không trở thành brownfield khó bảo trì.
- [ ] Có kết quả pilot cho từng bối cảnh và điều kiện **mở rộng, điều chỉnh hoặc dừng** rõ ràng.

## 20. Kết luận ứng dụng

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, thiết kế đúng nhu cầu của người dùng đòi hỏi xem xét **toàn bộ vòng đời dịch vụ**, chứ không chỉ lần bấm nút khởi tạo. **Dịch vụ mới** cần điểm bắt đầu dễ khám phá, template đúng, self-service có guardrail và đường đến deploy đầu tiên được xác minh. **Ứng dụng đang vận hành** cần inventory và ownership đáng tin, khả năng dùng những capability IDP hiện có theo từng mức, đánh giá tương thích, quản lý drift, kế hoạch rollout/rollback và bảo vệ dữ liệu, consumer và SLO.

Hai hành trình có thể cùng sử dụng **service catalog, identity, self-service API, policy as code, workflow status, observability và trách nhiệm vận hành nền tảng**, nhưng không nên bị ép thành một thao tác “Create Service”. Một IDP thành công giúp developer mới **bắt đầu đúng chuẩn** và giúp đội sở hữu brownfield **cải tiến an toàn theo từng bước**. Cả hai đều được đánh giá bằng **kết quả công việc dùng được, mức tự chủ và độ tin cậy**, không bằng số công cụ được thêm hoặc số service mang nhãn adopted.
