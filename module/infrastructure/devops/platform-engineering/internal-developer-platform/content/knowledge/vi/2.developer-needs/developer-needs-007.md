# Chọn trường hợp sử dụng phổ biến có giá trị khi chuẩn hóa

## 1. Vì sao Internal Developer Platform phải lựa chọn trường hợp sử dụng?

Một **Internal Developer Platform (IDP)** được vận hành như **sản phẩm nội bộ** cho developer. Nó có thể cung cấp **service catalog, software template, self-service API, lộ trình chuẩn (golden path), kiểm soát chính sách và khả năng quan sát** để người dùng tạo dịch vụ, cấp tài nguyên, triển khai và vận hành. Nhưng thời gian, ngân sách và năng lực vận hành của đội platform luôn hữu hạn: không thể tự động hóa mọi quy trình cho mọi loại workload cùng lúc.

Giả sử một tổ chức nhận các yêu cầu:

- Tạo HTTP API mới có CI/CD, owner, log và dashboard.
- Cấp database staging cho một service đã đăng ký.
- Deploy phiên bản ứng dụng qua pipeline có rollback.
- Khởi tạo cụm GPU riêng cho một nghiên cứu ngắn hạn.
- Di chuyển một hệ thống di sản với cấu hình network đặc thù.
- Tìm người sở hữu, runbook và lần thay đổi gần đây khi có cảnh báo.

Các yêu cầu đều có thể hợp lệ, nhưng khác nhau về **số đội cần dùng, tần suất, mức đau, khả năng định nghĩa đường đi chung và rủi ro khi chuẩn hóa sai**. Một luồng API mới được lặp lại trên nhiều đội có thể tạo ra lợi ích lớn khi có template dùng lại; một việc di chuyển di sản hiếm và đặc thù có thể vẫn cần chuyên gia điều phối.

**Nhiệm vụ chọn use case** là xác định nhóm công việc có bằng chứng về nhu cầu, có thể hỗ trợ bằng một hợp đồng chuẩn đủ rộng và tạo giá trị ròng khi được dùng nhiều lần. Đây là quyết định về **danh mục năng lực nền tảng**, không chỉ về thứ tự tạo màn hình trên portal.

Sau bài này, người học có thể:

1. Phân biệt **use case, Jobs-to-be-Done, capability, golden path và một yêu cầu công cụ**.
2. Lập danh sách và phân nhóm các tác vụ phù hợp với IDP.
3. Đánh giá tính phổ biến, mức cản trở, khả năng chuẩn hóa, tính an toàn và tổng chi phí vòng đời.
4. Ưu tiên một vài use case khởi đầu mà không bỏ qua trường hợp rủi ro cao hoặc ngoại lệ chính đáng.
5. Thiết kế pilot, tiêu chí hoàn tất đầu cuối, telemetry và quy trình mở rộng/điều chỉnh.

## 2. Xác định đúng đối tượng cần chuẩn hóa

Một yêu cầu từ developer thường được diễn đạt dưới dạng công cụ: “cần thêm template”, “cần portal”, “cần API cấp quyền”, “cần pipeline deploy”. Đó là gợi ý về cách thực hiện, chưa nói rõ **công việc nào cần hoàn thành và thành công nghĩa là gì**.

### 2.1. Năm khái niệm dễ nhầm lẫn

| Khái niệm | Định nghĩa trong bài | Ví dụ |
| --- | --- | --- |
| **Jobs-to-be-Done (JTBD)** | Tiến bộ người dùng muốn đạt khi gặp một tình huống | Khi đội bắt đầu chức năng cần lưu trạng thái, developer muốn có nơi lưu dữ liệu dùng được và an toàn |
| **Use case** | Kịch bản thao tác có tác nhân, điều kiện, đầu ra và nhánh lỗi | Một developer đủ quyền yêu cầu PostgreSQL staging cho service đã có owner |
| **Capability** | Khả năng nền tảng cung cấp có thể tái sử dụng | Cấp tài nguyên theo API có quota, policy, audit và theo dõi trạng thái |
| **Golden path** | Lộ trình được hỗ trợ, thuận tiện, có mặc định và kiểm soát phù hợp | Từ chọn template HTTP API đến service deploy staging, có metrics và owner |
| **Tool/feature** | Phương tiện hoặc chức năng hiện thực capability | Portal form, CLI command, API endpoint, IaC module hoặc engine provisioning |

Một capability có thể hỗ trợ **nhiều use case**. Ví dụ, năng lực quản lý **service identity và ownership** giúp đăng ký service, cấp database, deploy, tìm người trực và thu hồi tài nguyên. Ngược lại, một use case đầu cuối có thể cần **nhiều capability** phối hợp: tạo service mới cần template, catalog, CI/CD, quyền, policy và observability.

Vì vậy, đối tượng ưu tiên nên được mô tả đủ gần **kết quả công việc** để đo được giá trị, nhưng đủ rõ **ranh giới** để có thể triển khai và vận hành.

### 2.2. Công thức mô tả một use case

Một bản mô tả tốt trả lời:

> **Đối với** [nhóm người dùng], **khi** [điều kiện/kích hoạt], **họ cần** [công việc và kết quả], **trong phạm vi** [workload/môi trường/quyền], **với điều kiện** [policy và chất lượng đầu ra].

Ví dụ:

> Đối với developer sở hữu một HTTP API đã đăng ký trong catalog, khi cần bổ sung dữ liệu ở môi trường staging, họ cần yêu cầu database chuẩn và nhận kết nối đã được xác minh trong giới hạn quota, quyền workload và quy định ghi audit.

Đây là một use case có thể thử được. Câu “self-service tất cả database ở mọi môi trường” quá rộng; câu “thêm nút Create Database” quá hẹp vì chỉ mô tả một giao diện.

### 2.3. Phân biệt lặp lại với phù hợp chuẩn hóa

**Phổ biến** có thể chỉ số lượng yêu cầu, số đội gặp hoặc tần suất tái diễn. **Giá trị chuẩn hóa** còn phụ thuộc phần công việc có thể dùng chung, mức độ cản trở được giảm và khả năng duy trì chuẩn trong thời gian dài.

| Tình huống | Phổ biến? | Có thể đáng chuẩn hóa? | Lý do |
| --- | --- | --- | --- |
| Mỗi đội tạo HTTP API với các bước tương tự | Có thể cao | Thường có | Có phần lớn pipeline, metadata và quan sát dùng chung |
| Nhiều ticket hỏi “ai sở hữu service X?” | Có thể cao | Có | Metadata ownership và liên kết catalog phục vụ nhiều tác vụ |
| Mỗi tuần có vài yêu cầu đặc thù dùng GPU | Có thể thấp | Chưa chắc toàn bộ | Độ đa dạng lớn, quota/cost đặc biệt; có thể chuẩn hóa riêng phần kiểm soát và theo dõi |
| Deploy production với điều kiện bảo vệ bắt buộc | Tùy tổ chức | Có thể cần | Tần suất không phải yếu tố duy nhất vì mức độ rủi ro/tuân thủ cao |
| Một lần di chuyển hệ thống di sản | Thấp | Chỉ chuẩn hóa thành phần dùng lại | Phần riêng của migration khó đóng gói thành golden path chung |

“Ít phổ biến” không đồng nghĩa “không quan trọng”. Một use case có rủi ro an toàn nghiêm trọng hoặc là điều kiện tiên quyết cho nhiều luồng khác có thể được ưu tiên riêng, ngoài bảng chấm điểm tần suất.

## 3. Tìm danh sách use case từ công việc thực tế của developer

Đội platform không nên lập danh sách ưu tiên chỉ từ ý tưởng sản phẩm hoặc công nghệ đang muốn triển khai. Cần bắt đầu với **các công việc đã xảy ra**, bao gồm cách người dùng giải quyết hôm nay và những trường hợp bỏ dở.

### 3.1. Nguồn đầu vào nên kết hợp

| Nguồn | Tín hiệu thu được | Lưu ý khi diễn giải |
| --- | --- | --- |
| Phỏng vấn theo sự kiện | JTBD, lý do, điều kiện, workaround và kết quả mong đợi | Lời kể về tần suất/thời gian có thể thiếu chính xác |
| Quan sát tác vụ hoặc shadowing | Bước thật, kiến thức ngầm, chuyển ngữ cảnh, bàn giao | Mẫu nhỏ và hành vi có thể bị ảnh hưởng bởi người quan sát |
| Ticket và kênh hỗ trợ | Yêu cầu lặp, thời gian chờ, nhóm liên quan, lỗi phổ biến | Bỏ sót người không gửi ticket hoặc dùng script riêng |
| Log CI/CD, API và workflow | Luồng phổ biến, lỗi, retry, thời gian hoàn tất và đường bỏ dở | Event thành công không luôn đồng nghĩa job hoàn tất |
| Repository/service inventory | Loại workload, số service, owner, phiên bản template và công cụ sử dụng | Metadata không đúng có thể dẫn tới nhóm sai |
| Khảo sát sau tác vụ | Mức dễ dùng, nỗ lực và trở ngại còn lại | Người phản hồi có thể thiên lệch về hai cực |
| SRE/security review | Rủi ro, lỗi tuân thủ, chi phí trực và ngoại lệ | Cần kết hợp với tác động tới công việc người dùng |

**Không coi một yêu cầu có nhiều lượt nhắn là nhu cầu nhiều đội.** Một lỗi lặp của một nhóm có thể tạo nhiều ticket; trong khi các nhóm khác âm thầm dùng workaround. Dedupe theo **một trường hợp công việc (case)** và phân nhóm trước khi đếm.

### 3.2. Bản đồ cơ hội theo vòng đời dịch vụ

Nhóm use case theo kết quả cần đạt giúp tránh chỉ tập trung khởi tạo mà bỏ quên vận hành:

| Giai đoạn | Một số use case để khám phá |
| --- | --- |
| **Khám phá** | Tìm service, owner, template được hỗ trợ, tiêu chuẩn kỹ thuật và runbook |
| **Khởi tạo** | Tạo service, repository, pipeline, metadata ownership, môi trường thử nghiệm |
| **Cấp tài nguyên** | Xin database, queue, secret, cache, storage, quyền workload |
| **Phát triển/kiểm thử** | Chạy môi trường tạm, kiểm tra policy, tích hợp phụ thuộc, xem lỗi build |
| **Triển khai** | Phát hành staging/production, xem rollout, kiểm tra, rollback |
| **Vận hành** | Điều tra cảnh báo, tra cứu người trực, quan sát metrics/logs, xem thay đổi gần nhất |
| **Nâng cấp** | Chuyển version template/runtime, thay đổi cấu hình, theo dõi tương thích |
| **Ngừng sử dụng** | Thu hồi quyền/tài nguyên, đóng catalog entry, xử lý dữ liệu còn lưu và audit |

Một use case có thể nằm ở nhiều giai đoạn; nên xác định **job chủ yếu** và liên kết các phần phụ thuộc để tránh lập backlog trùng.

### 3.3. Ghi danh sách ứng viên theo mẫu nhất quán

~~~yaml
use_case_id: provision-staging-postgres
user_segment: "Developer sở hữu service"
trigger: "Service cần lưu dữ liệu ở môi trường staging"
job: "Có PostgreSQL được cấp quyền, kết nối và giám sát"
scope:
  workloads: ["http-api", "worker"]
  environments: ["staging"]
  eligible_profiles: ["small-standard"]
current_path:
  - "Tìm hướng dẫn và gửi ticket"
  - "Chờ kiểm tra quyền/quota"
  - "Nhận tài nguyên và tự kiểm thử kết nối"
common_variants:
  - "Tạo mới"
  - "Thay đổi quota trong giới hạn được phép"
outcomes_to_measure:
  - "Thời gian đến kết nối được xác minh"
  - "Tỷ lệ tự phục vụ hoàn tất"
guardrails:
  - "Quyền tối thiểu theo service identity"
  - "Quota, audit và owner đầy đủ"
unknowns:
  - "Bao nhiêu yêu cầu thật sự trong profile chuẩn?"
  - "Phần chờ lớn nhất nằm ở xét quyền hay capacity?"
decision: "Cần thêm bằng chứng để ưu tiên"
~~~

Đây là **mẫu hồ sơ khám phá minh họa**, không phải cấu trúc cấu hình chính thức của một sản phẩm IDP. Để so sánh được, tất cả ứng viên cần có ít nhất **user, job, outcome, điều kiện áp dụng, hiện trạng, rủi ro và điều chưa biết**.

## 4. Phân nhóm để không chuẩn hóa nhầm một nhu cầu hiếm thành mặc định

Một nhu cầu có thể phổ biến khi nhìn tổng số, nhưng thực ra gồm nhiều nhánh kỹ thuật khác nhau. Ví dụ “tạo dịch vụ” có thể là HTTP API, event consumer, tác vụ batch, streaming pipeline hoặc dịch vụ ML. Một template chung cho tất cả dễ biến thành form hàng chục tham số, nhiều nhánh điều kiện và khó vận hành.

### 4.1. Các chiều phân nhóm có tác dụng

| Trục | Ví dụ | Ý nghĩa đối với thiết kế |
| --- | --- | --- |
| Loại workload | HTTP API, worker, batch, event-driven | Template, probes, scaling và pipeline khác nhau |
| Môi trường | Sandbox, staging, production | Policy, giới hạn quyền, kiểm toán và cách rollback khác nhau |
| Mức dữ liệu/rủi ro | Dữ liệu thử nghiệm, dữ liệu nhạy cảm | Secret, encryption, retention, approval khác |
| Tần suất trải nghiệm | Người mới dùng lần đầu, CLI lặp lại, automation | Kênh truy cập và mức hướng dẫn khác nhau |
| Quy mô/quota | Profile nhỏ, workload lớn, yêu cầu đặc thù | Đường chuẩn hay phê duyệt ngoại lệ |
| Vòng đời | Tạo mới, thay đổi, nâng cấp, ngừng | Hợp đồng đầu vào/đầu ra và cách xác minh khác |
| Mức quyền tự chủ | Team tự quản hay phụ thuộc platform | Self-service, trách nhiệm và đường hỗ trợ |

Phân nhóm chỉ có giá trị khi **làm thay đổi điều kiện áp dụng, rào chắn hoặc cách hoàn tất**. Không cần tạo một golden path riêng cho mọi tổ hợp nếu phần lớn hành trình giống nhau.

### 4.2. Phát hiện phần lõi chung và biến thể hợp lệ

Xét use case “cấp database”:

- **Lõi chung có thể chuẩn hóa:** service identity, owner, yêu cầu tài nguyên, kiểm tra quyền/quota, trạng thái yêu cầu, audit, kết quả xác minh, thu hồi.
- **Tham số trong giới hạn chuẩn:** staging/production, profile kích thước, thời hạn, mức backup trong các lựa chọn hỗ trợ.
- **Biến thể cần hướng xử lý riêng:** phục hồi dữ liệu production, yêu cầu độ trễ bất thường, công nghệ database không được hỗ trợ, đa vùng hoặc loại dữ liệu cần kiểm soát bổ sung.

Lõi chung có thể trở thành **capability** phục vụ nhiều lộ trình. Golden path có thể chỉ bao phủ một phần, ví dụ PostgreSQL staging profile nhỏ. Những trường hợp khác không nhất thiết phải bị từ chối không giải thích; có thể đi qua quy trình ngoại lệ với owner và trạng thái rõ.

### 4.3. Khi nào một use case quá rộng?

Các dấu hiệu nên chia nhỏ:

1. Phải đưa vào quá nhiều trường cấu hình mà phần lớn người dùng không hiểu hoặc không cần.
2. Không thể viết một tiêu chí hoàn tất chung có ý nghĩa.
3. Những nhóm workload có các chính sách mâu thuẫn nhau.
4. Mỗi case đều cần trao đổi riêng và chuyên gia trực tiếp thực thi.
5. Khó xác định nhóm đủ điều kiện để đo tỷ lệ sử dụng và thành công.
6. Chi phí duy trì điều kiện rẽ nhánh lớn hơn lợi ích từ tính nhất quán.

Chia nhỏ ở **ranh giới có ý nghĩa với người dùng**. Thay vì một use case “cấp mọi loại hạ tầng”, chọn “cấp PostgreSQL staging cho service đủ điều kiện” rồi mở rộng dựa trên kết quả pilot.

## 5. Các tiêu chí quyết định giá trị khi chuẩn hóa

Một ứng viên nên được đánh giá qua nhiều góc nhìn. **Tần suất chỉ là một phần**; mức cản trở và khả năng tái sử dụng quyết định công việc chuẩn hóa có thực sự tạo giá trị.

| Tiêu chí | Câu hỏi khám phá | Bằng chứng tốt |
| --- | --- | --- |
| **Độ phổ biến và phạm vi** | Bao nhiêu đội/loại service gặp, mỗi khoảng thời gian có bao nhiêu case? | Case được dedupe, số service đủ điều kiện, phân nhóm theo workload |
| **Mức cản trở hiện tại** | Có phải chờ người, chuyển ngữ cảnh, sửa lỗi, bỏ dở? | Lead time P50/P90, handoff, retry, quan sát hành trình |
| **Giá trị kết quả** | Giải quyết sẽ tăng khả năng giao hàng, độ tin cậy hoặc khả năng tự chủ thế nào? | Outcome người dùng, thời gian đến kết quả, ticket hỗ trợ |
| **Phần lõi tái sử dụng** | Bao nhiêu bước/quy tắc giống nhau giữa các nhóm? | So sánh hành trình, yêu cầu kỹ thuật và policy |
| **Tính khả thi** | Dữ liệu owner, API phụ thuộc, IAM, capacity, CI/CD đủ ổn định không? | Kiểm tra tích hợp, contract, thử nghiệm kỹ thuật |
| **Mức rủi ro khi tự động hóa** | Trường hợp sai có gây mất dữ liệu, cấp quyền rộng, vượt quota? | Threat model, policy, audit, lịch sử sự cố |
| **Chi phí vòng đời** | Xây, nâng cấp, on-call, hỗ trợ, migration và dừng sử dụng tốn gì? | Estimate có nguồn, owner vận hành, dependency map |
| **Độ tự tin bằng chứng** | Phát hiện có được xác nhận từ nhiều nguồn, trên nhóm có liên quan không? | Phỏng vấn, quan sát, log, ticket, số lượng mẫu và giới hạn |
| **Giá trị chiến lược/phụ thuộc** | Capability này có mở đường cho nhiều use case sau không? | Sơ đồ phụ thuộc catalog, identity, policy và API |

### 5.1. Phổ biến không đơn giản là “nhiều click”

Nên tách ba đại lượng:

- **Tần suất công việc:** số lần một loại job phát sinh trong cửa sổ quan sát.
- **Độ phủ:** số đội, service hoặc nhóm người dùng thực sự gặp công việc.
- **Tỷ lệ đủ điều kiện chuẩn hóa:** phần case thuộc các biến thể mà một golden path chung có thể phục vụ.

Ví dụ một workflow được mở 500 lần có thể chỉ đại diện 25 case do retry và reload; trong khi 100 case cấp database có 90 trường hợp staging theo cùng profile sẽ tạo cơ hội chuẩn hóa rõ hơn. Cần đo **case/job**, phân biệt lần thử (*attempt*) và phiên UI.

### 5.2. Đừng đồng nhất “đau” với “nhiều ticket”

Vấn đề lớn có thể không tạo ticket nếu người dùng đã bỏ cuộc hoặc dùng một script ngoài nền tảng. Đối chiếu:

- Thời gian từ bắt đầu đến **kết quả dùng được**.
- Tỷ lệ hoàn tất, bỏ dở, cần trợ giúp và phải làm lại.
- Mức người dùng phải nhớ quy ước, tự đoán quyền, học công cụ lạ.
- Chi phí phối hợp giữa các đội và tải xử lý sự cố.
- Rủi ro cấu hình sai hoặc thiếu owner/telemetry.

Một use case có volume vừa nhưng chiếm nhiều thời gian điều tra sau sự cố có thể tạo giá trị hơn một tác vụ xuất hiện thường xuyên nhưng đã trơn tru.

### 5.3. Tính chuẩn hóa theo “phần chung”, không theo tên nhiệm vụ

Hai đội cùng yêu cầu “tạo môi trường” chưa chắc có quy trình giống nhau: một đội cần sandbox ngắn hạn, đội khác cần môi trường dữ liệu nhạy cảm. Ngược lại, “tạo HTTP API” và “tạo worker” có thể dùng chung service registration, identity, CI checks, alerting và deployment orchestration.

Hãy đánh giá **bao nhiêu hành động/đầu vào/kiểm soát có hợp đồng thống nhất** và điều gì chỉ khác bằng tham số được kiểm soát. Nếu cần tạo hàng chục ngoại lệ ngay từ MVP, đó có thể là tín hiệu chọn sai ranh giới use case.

## 6. Phương pháp ưu tiên: điều kiện bắt buộc, điểm so sánh và kiểm tra độ nhạy

Nên tách hai quyết định: **một use case có thể hỗ trợ an toàn không**, và **trong những ứng viên khả thi, use case nào tạo giá trị lớn hơn**. Nếu trộn các yêu cầu an toàn vào một điểm trung bình, ứng viên tần suất cao có thể “bù điểm” cho rủi ro không chấp nhận được.

### 6.1. Cổng kiểm tra trước khi chấm điểm

Trước khi xem tần suất, cần hỏi:

1. Có **người dùng, JTBD và ranh giới hoàn tất** đủ rõ để đo không?
2. Có một **hợp đồng đầu vào/đầu ra** có thể áp dụng cho nhóm mục tiêu không?
3. Có thể thực thi **quyền, quota, audit, policy và trách nhiệm owner** phù hợp không?
4. Nếu thất bại giữa chừng, có thể **phát hiện, hỗ trợ và thu hồi/rollback** trong giới hạn rủi ro không?
5. Có **đơn vị sở hữu vận hành** và nguồn lực duy trì template, API hoặc workflow không?
6. Có thể triển khai pilot trong môi trường/case an toàn, với tiêu chí dừng rõ ràng không?

Nếu câu trả lời chưa rõ, ứng viên có thể được đưa vào **hàng đợi khám phá hoặc xây nền tảng tiền đề**. Không đánh dấu là “không có nhu cầu”; cũng không vội tự động hóa production khi hợp đồng bảo vệ chưa xác định.

Một trường hợp rất quan trọng nhưng thiếu khả năng tự phục vụ an toàn có thể cần **giải pháp quy trình và kiểm soát trước**, rồi mới mở rộng automation.

### 6.2. Chấm điểm có trọng số để thảo luận

Đối với các ứng viên qua cổng điều kiện hoặc đã có kế hoạch đóng khoảng trống, có thể dùng mô hình minh họa:

\[
S = 0{,}20F + 0{,}25P + 0{,}20R + 0{,}15V + 0{,}10E + 0{,}10M
\]

Trong đó, mỗi tiêu chí chấm **1–5** (5 là thuận lợi hơn):

| Ký hiệu | Tiêu chí | Điểm 1 | Điểm 5 |
| --- | --- | --- | --- |
| **F** | Tần suất và độ phủ | Ít case, rất ít đội gặp | Nhiều case hợp lệ ở nhiều đội |
| **P** | Mức ma sát hiện tại | Ít chờ, ít lỗi, ít hỗ trợ | Chờ/lỗi/bỏ dở nhiều và có bằng chứng |
| **R** | Khả năng tái sử dụng | Mỗi case rất đặc thù | Phần lõi chung lớn, biến thể nhỏ |
| **V** | Giá trị kết quả | Ít cải thiện outcome | Ảnh hưởng rõ đến tốc độ, độ tin cậy hay tự chủ |
| **E** | Khả thi triển khai | Nhiều phụ thuộc chưa làm rõ | Contract, dữ liệu và tích hợp đã sẵn sàng |
| **M** | Dễ duy trì, vận hành | Chi phí hỗ trợ/vòng đời cao | Có owner, automation và chi phí duy trì hợp lý |

Đây là **rubric nội bộ giả định**, không phải thang chuẩn của ngành. Trọng số phải được thống nhất theo mục tiêu của tổ chức và giữ ổn định khi so sánh. Điểm đánh giá phải đi kèm bằng chứng và độ tự tin; không dùng chữ số thập phân như một sự thật chính xác.

**Ví dụ hoàn toàn giả định** với cùng rubric:

| Use case ứng viên | F | P | R | V | E | M | Điểm S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tìm đúng owner và runbook từ catalog | 5 | 4 | 5 | 4 | 5 | 5 | **4,60** |
| Tạo HTTP API mới trên staging | 5 | 4 | 5 | 5 | 4 | 4 | **4,55** |
| Cấp PostgreSQL staging theo profile chuẩn | 4 | 5 | 4 | 4 | 3 | 3 | **4,05** |
| Di chuyển một ứng dụng di sản đặc thù | 1 | 5 | 2 | 5 | 2 | 1 | **2,90** |

Ví dụ cách tính cho HTTP API:

\[
0{,}20(5) + 0{,}25(4) + 0{,}20(5) + 0{,}15(5) + 0{,}10(4) + 0{,}10(4)
= 4{,}55
\]

Bảng chỉ minh họa cách **trao đổi ưu tiên**. Nó chưa có số liệu thực, chưa xét khả năng một use case phụ thuộc use case khác và **không được dùng để bỏ qua các điều kiện bảo mật**. Trường hợp di chuyển hệ thống di sản có thể bắt buộc phải làm vì mốc ngừng hỗ trợ hoặc rủi ro, nhưng cách thực hiện có thể là dự án riêng thay vì golden path dùng chung.

### 6.3. Kiểm tra độ nhạy và sự khác biệt quan điểm

Nếu chỉ cần đổi một trọng số nhỏ để thứ tự đảo ngược, nên xem các ứng viên là **gần tương đương** rồi quyết định dựa trên phụ thuộc, bằng chứng và cơ hội thử nghiệm. Cần ghi rõ:

- Điểm nào dựa trên dữ liệu đo; điểm nào chỉ là ước lượng.
- Từ góc nhìn developer, SRE, security hay quản lý có điểm khác nhau ra sao.
- Điều gì chưa biết có thể thay đổi quyết định nhiều nhất.
- Use case nào mở khóa năng lực dùng chung cho nhiều bước kế tiếp.
- Điều kiện bắt buộc nào được xử lý độc lập với điểm số.

Một kết quả điểm cao nhưng dữ liệu yếu thường cần **pilot khám phá nhỏ** trước khi cam kết nền tảng dài hạn.

## 7. Xem phụ thuộc và chọn một danh mục use case cân bằng

Không thể quyết định roadmap chỉ bằng bảng xếp hạng độc lập. Một số use case tạo ra **năng lực nền tảng chung** giúp các use case khác rẻ hơn và an toàn hơn.

### 7.1. Bản đồ phụ thuộc điển hình

~~~mermaid
flowchart TD
    A[Service identity và owner đáng tin] --> B[Service catalog khả dụng]
    A --> C[Policy và quota gắn với service]
    C --> D[Self-service cấp tài nguyên chuẩn]
    B --> E[Software template có đăng ký owner]
    E --> F[Golden path tạo và deploy HTTP API]
    D --> F
    G[CI/CD và observability có contract] --> F
    B --> H[Tìm owner, runbook khi có sự cố]
    G --> H
    F --> I[Nâng cấp và vận hành service qua vòng đời]
~~~

Đây là sơ đồ **minh họa**; thứ tự kỹ thuật có thể khác tùy hiện trạng tổ chức. Dù vậy, nó cho thấy một cải tiến chất lượng **service identity/owner** có thể vừa giúp catalog vừa giúp cấp tài nguyên và vận hành, còn một form đẹp cho một tác vụ đơn lẻ có thể ít giá trị dùng lại.

### 7.2. Kết hợp các loại công việc trong đợt đầu

Một danh mục khởi đầu có thể cân bằng:

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Nền tảng chung** | Mở đường cho nhiều use case | Service identity, ownership, policy decision, event/status contract |
| **Golden path đầu cuối** | Chứng minh trải nghiệm developer hoàn tất một job phổ biến | Tạo HTTP API tới staging có CI/CD, owner và observability |
| **Self-service lặp lại** | Giảm ticket, chờ và cấu hình trùng | Cấp PostgreSQL staging trong quota/profile |
| **Khả năng vận hành và khám phá** | Giảm chi phí tìm thông tin, xử lý lỗi | Catalog nối owner, runbook, dashboard và deployment history |
| **Lộ trình ngoại lệ** | Tránh biến chuẩn thành đường bắt buộc không phù hợp | Quy trình yêu cầu tài nguyên vượt profile, có owner và trạng thái |

Không cần khởi động đồng thời cả năm dòng. Có thể bắt đầu từ một **vertical slice** hoàn chỉnh để học nhanh, trong khi xác lập mức tối thiểu cho metadata và kiểm soát bắt buộc.

### 7.3. Chọn “điểm vào” theo kết quả người dùng

Một quyết định thường hợp lý là chọn **một loại HTTP API phổ biến trên staging** làm lộ trình đầu tiên nếu:

1. Nhiều đội có nhu cầu và cấu trúc service tương đối giống nhau.
2. Có thể đo từ lúc khởi tạo đến lúc **service deploy và quan sát được**.
3. Template, pipeline, policy, môi trường và người chịu trách nhiệm tương đối sẵn sàng.
4. Pilot có thể giới hạn ở một nhóm đủ quyền, ít rủi ro và có hỗ trợ rõ.
5. Kết quả học được có thể dùng lại cho worker, event consumer hoặc môi trường khác.

Nếu tổ chức ít tạo service mới nhưng thêm phụ thuộc staging hàng trăm lần mỗi tháng, **cấp tài nguyên chuẩn** có thể là điểm vào tốt hơn. Mục tiêu là chọn dựa trên **workload thực và nút thắt đã chứng minh**, không áp dụng công thức cứng cho mọi công ty.

## 8. Định nghĩa ranh giới của golden path đầu tiên

Một use case được chọn phải có **đầu vào, điều kiện đủ, đầu ra, ngoại lệ và trách nhiệm**. Nếu chỉ nói “tạo service nhanh”, đội triển khai có thể tối ưu bước clone repo và bỏ quên lỗi deploy, quyền và observability.

### 8.1. Hợp đồng công việc cho HTTP API staging

| Thành phần | Định nghĩa ví dụ |
| --- | --- |
| Người dùng đủ điều kiện | Developer của đội có quyền tạo service trong tổ chức |
| Workload | HTTP API theo runtime/framework được hỗ trợ trong phiên bản đầu |
| Môi trường | Một môi trường staging chuẩn |
| Đầu vào | Service name/owner, repository location, template/runtime profile, thông số nghiệp vụ cần thiết |
| Tiền điều kiện | Danh tính hợp lệ, quyền tạo repo/service, quota staging khả dụng |
| Đầu ra | Repository, pipeline, service catalog entry, deployment staging có endpoint và tín hiệu quan sát |
| Mặc định | Build/test, policy checks, logging/metrics, secret reference, owner/alert routing theo chuẩn |
| Hoàn tất | Service chạy và được xác minh, có owner, có link log/dashboard; người dùng biết nơi xem kết quả |
| Khi lỗi | Trạng thái theo bước, lỗi có ngữ cảnh, retry hoặc escalation/rollback theo hợp đồng |
| Ngoại lệ | Workload ngoài template, quyền đặc thù hoặc môi trường production theo quy trình khác |
| Ownership | Platform team sở hữu golden path và công cụ chung; service team sở hữu mã và vận hành ứng dụng theo thỏa thuận |

**Đầu ra “repository created” chưa đủ.** Tạo repository nhanh là một thành phần hữu ích, nhưng nếu người dùng còn phải tự điều tra CI, xin quyền deploy và kết nối dashboard, job chưa hoàn tất.

### 8.2. Lộ trình đầu cuối

~~~mermaid
flowchart TD
    A[Chọn workload và golden path phù hợp] --> B[Kiểm tra danh tính, quyền và quota]
    B --> C{Đủ điều kiện tiêu chuẩn?}
    C -->|Không rõ hoặc ngoại lệ| X[Đường hỗ trợ / xét ngoại lệ có owner]
    C -->|Có| D[Khởi tạo repository và service metadata]
    D --> E[Chạy CI, test và policy]
    E --> F{Kiểm tra đạt?}
    F -->|Chưa| Y[Lỗi có hướng sửa và correlation ID]
    Y --> E
    F -->|Có| G[Triển khai staging]
    G --> H[Kiểm tra endpoint, log, metrics và owner]
    H --> I{Đạt tiêu chí hoàn tất?}
    I -->|Chưa| Z[Chẩn đoán / retry hoặc rollback an toàn]
    Z --> G
    I -->|Có| J[Hoàn tất job và hiển thị đường vận hành]
~~~

Các bước được phép bất đồng bộ và có thể thực hiện bằng portal, CLI hoặc API. Người dùng cần thấy **trạng thái của công việc**, thay vì phải đoán hệ thống đang làm gì ở một màn hình không đổi.

### 8.3. Cách xử lý biến thể mà không làm vỡ đường chuẩn

Không nên tạo một template có hàng trăm tham số cho mọi đội. Có thể phân thành:

- **Bộ mặc định:** cấu hình an toàn cho trường hợp chiếm tỷ trọng lớn trong nhóm đủ điều kiện.
- **Tham số hỗ trợ:** biến thể được kiểm thử như profile tài nguyên, môi trường, loại phụ thuộc.
- **Lộ trình mở rộng:** người dùng nâng cao có API/CLI, metadata và ranh giới rõ.
- **Quy trình ngoại lệ:** cần lý do, người duyệt, cách theo dõi và đường trở về chuẩn khi có thể.

Một golden path **thuận tiện để đi theo** thường hiệu quả hơn một quy định ép toàn bộ workload đi qua luồng không đáp ứng nhu cầu.

## 9. Tiêu chí tự phục vụ và khả năng dùng lại của nền tảng

Chuẩn hóa không nhất thiết là mua một sản phẩm mới. Với mỗi use case, quyết định **hợp đồng trải nghiệm** trước, rồi lựa chọn phương tiện thực hiện phù hợp.

### 9.1. Một capability được dùng lại qua nhiều kênh

Ví dụ năng lực “cấp database staging” có thể được cung cấp dưới dạng:

- **Portal form** cho người mới cần khám phá và hướng dẫn.
- **CLI** cho developer thường xuyên làm việc qua terminal.
- **API** cho CI/CD và các công cụ tự động hóa nội bộ.
- **Service catalog link** giúp tìm tài nguyên, owner, trạng thái và tài liệu.

Các kênh dùng chung **kiểm tra danh tính, quota, policy, orchestration và audit**; nếu mỗi kênh áp dụng quy tắc riêng thì cùng một use case sẽ có hành vi không nhất quán.

### 9.2. Ví dụ API bất đồng bộ

Hợp đồng HTTP sau chỉ là **minh họa**, không phải API hiện hữu của tổ chức:

~~~http
POST /platform/v1/resources/databases
Content-Type: application/json
Idempotency-Key: orders-staging-db-001

{
  "service_id": "orders-api",
  "environment": "staging",
  "profile": "small-standard"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-2147",
  "status": "accepted",
  "status_url": "/platform/v1/requests/req-2147"
}
~~~

Phản hồi **202 Accepted** có nghĩa yêu cầu đã được chấp nhận xử lý, **không đồng nghĩa tài nguyên đã sẵn sàng**. Capability cần hợp đồng trạng thái rõ: yêu cầu hợp lệ, đang chờ, đang xử lý, cần phê duyệt, lỗi, bị từ chối, đã cấp phát và **đã xác minh dùng được**. Nó cũng cần:

1. Kiểm tra quyền dựa trên danh tính thực của người dùng/workload.
2. Giới hạn quota và policy theo môi trường, dữ liệu và tài nguyên.
3. Tránh cấp trùng bằng cơ chế idempotency/reconciliation thích hợp.
4. Log, audit và correlation ID để xử lý lỗi xuyên hệ thống.
5. Cách retry an toàn, thu hồi tài nguyên và xử lý kết quả không chắc chắn.
6. Owner và tài liệu vận hành trước khi xem công việc hoàn tất.

Những cơ chế này là phần **nền tảng hấp thụ thay người dùng**. Chúng cần được xây và duy trì để bảo đảm self-service thật sự giảm công sức, không chỉ gửi ticket tự động tới người trực.

### 9.3. Chọn sửa, mở rộng, xây hay mua công cụ

| Phương án | Khi nào nên cân nhắc | Điều cần xác minh |
| --- | --- | --- |
| **Sửa quy trình/tài liệu** | Năng lực có nhưng khó tìm, metadata hoặc hướng dẫn sai | Người dùng có giảm bước hỏi và hoàn tất được không? |
| **Mở rộng hệ thống hiện có** | Đã có API/workflow/pipeline đáp ứng phần lớn use case | Có thể chuẩn hóa contract, policy, telemetry mà không tạo nợ lớn? |
| **Xây capability dùng chung** | Nhiều use case cần hợp đồng nhất quán nhưng chưa có | Có đội sở hữu, khả năng vận hành, retry và nâng cấp? |
| **Áp dụng công cụ mới** | Năng lực cũ thiếu khả năng quan trọng, tích hợp mới có giá trị ròng | Tổng chi phí sở hữu, bảo mật, dữ liệu, vận hành và lối thoát? |
| **Hỗ trợ thủ công có kiểm soát** | Trường hợp hiếm/đặc thù, tự động hóa chưa kinh tế | Có trạng thái, owner, thời gian phản hồi và audit rõ? |

Kết quả ưu tiên use case phải tồn tại **trước** quyết định tên công cụ. Công cụ chỉ có ý nghĩa khi đáp ứng được outcome và điều kiện vận hành đã xác định.

## 10. Đo giá trị thực sau khi chuẩn hóa

Một use case nên được chọn vì **giá trị có thể kiểm chứng**. Các số đo hoạt động như số template được tạo, số plugin được cài hoặc số lượt mở portal là hữu ích để quan sát hệ thống, nhưng không trả lời đầy đủ liệu developer có hoàn thành công việc nhanh, đúng và độc lập hơn.

### 10.1. Chỉ số theo outcome của từng use case

| Use case | Chỉ số kết quả chính | Chỉ số chẩn đoán | Guardrail |
| --- | --- | --- | --- |
| Tạo HTTP API chuẩn | Thời gian đến lần deploy staging **đã xác minh**, tỷ lệ hoàn tất độc lập | Tỷ lệ bỏ dở theo bước, lỗi template, số yêu cầu hỗ trợ | Owner/telemetry đầy đủ, policy CI và quyền đúng |
| Cấp PostgreSQL staging | Thời gian từ yêu cầu đến **kết nối thành công**, tỷ lệ self-service completion | Thời gian chờ duyệt, retry, ticket/case | Quota, quyền, audit, tài nguyên không có owner |
| Tìm owner và runbook | Tỷ lệ tìm đúng owner/runbook, thời gian hoàn thành tác vụ | Lượt tìm lại, phải hỏi chat, metadata sai | Không lộ thông tin vượt quyền, owner được cập nhật |
| Triển khai phiên bản mới | Tỷ lệ deploy đủ điều kiện thành công, thời gian từ yêu cầu phát hành đến bản chạy đúng | Lỗi pipeline, thời gian chờ, rollback | Chính sách phê duyệt, phát hiện lỗi, khả năng khôi phục |
| Nâng cấp template/runtime | Tỷ lệ service đủ điều kiện nâng cấp thành công an toàn | Thời gian phải sửa thủ công, tương thích, lỗi kéo dài | Tính toàn vẹn dữ liệu, khả năng rollback, hỗ trợ version |

**Task completion rate** có thể được định nghĩa:

\[
\text{Completion rate} =
\frac{\text{số case đạt kết quả theo định nghĩa}}
{\text{số case bắt đầu hợp lệ trong cohort và cửa sổ quan sát}}
\]

**Self-service completion rate** có thể được định nghĩa:

\[
\text{Self-service rate} =
\frac{\text{số case đủ điều kiện hoàn tất không cần can thiệp thủ công ngoài quy trình}}
{\text{tổng số case đủ điều kiện self-service}}
\]

Với cả hai, phải công bố rõ **case hợp lệ, điều kiện hoàn tất, loại bỏ/hủy, các trường hợp vẫn đang mở, thời hạn theo dõi và ý nghĩa “không cần trợ giúp”**. Không được tính một API call trả thành công là hoàn tất job nếu người dùng chưa kết nối được tài nguyên.

### 10.2. Đo giá trị trước/sau theo cùng cohort

Trước pilot nên thu baseline với cùng định nghĩa tác vụ:

- **P50/P90 end-to-end lead time** từ bắt đầu đến kết quả dùng được.
- **Completion/abandonment** và tỷ lệ first-pass success.
- **Handoff và waiting time** giữa các nhóm hoặc hệ thống.
- **Số case cần hỗ trợ**, không chỉ số ticket thô.
- **Trải nghiệm sau tác vụ:** hiểu bước tiếp theo, mức nỗ lực, độ tin tưởng.
- **Bảo mật và vận hành:** policy violation, quota, owner, audit, sự cố, tài nguyên mồ côi.

Nếu quy trình có các bước song song, **không cộng mọi thời gian chờ của các nhánh rồi coi là lead time thực**. Cần phân biệt thời gian trôi của cả công việc, thời gian xử lý và các khoảng chờ. Khi so sánh P90, cũng không cộng P90 các bước để ra P90 tổng.

Một thử nghiệm có thể cải thiện thời gian provisioning riêng nhưng làm quá tải khâu xét quyền hoặc đồng bộ secret. Do đó luôn đo **toàn hành trình** và kiểm tra việc nút thắt di chuyển sang phần khác.

### 10.3. Adoption phải tính trên phạm vi đủ điều kiện

Một chỉ số phổ biến:

\[
\text{Golden-path adoption} =
\frac{\text{số use case đủ điều kiện được thực hiện qua golden path}}
{\text{tổng số use case phát sinh thuộc phạm vi golden path}}
\]

Không đưa những job không được hỗ trợ vào mẫu số để kết luận adoption thấp. Cũng không cố tăng adoption bằng cách ép mọi workload dùng cùng template dù không phù hợp. Hãy hỏi những người đủ điều kiện **không chọn** đường chuẩn vì sao: khó khám phá, thiếu quyền, thiếu khả năng, không tin kết quả hay đang có cách làm hiệu quả hơn?

Ngoài adoption, cần **độ phủ chất lượng**: phần service có owner đúng, policy đúng, liên kết vận hành đầy đủ, và tỷ lệ người dùng thành công không cần tìm workaround.

### 10.4. Thu thập event theo một công việc xuyên hệ thống

Một bộ sự kiện cơ bản có thể gồm:

| Event | Ý nghĩa | Chú ý |
| --- | --- | --- |
| job_started | Người dùng bắt đầu use case cụ thể | Cần case ID ổn định, không đếm reload |
| eligible_for_golden_path | Case phù hợp điều kiện hiện tại | Ghi policy/template version dùng để xét |
| path_selected | Người dùng chọn đường chuẩn hoặc khác | Đừng coi không chọn là lỗi mặc định |
| resource_requested | Yêu cầu service/resource được gửi | Tách request ID và case ID |
| waiting / approval_requested | Công việc bị chặn hoặc cần duyệt | Có reason code, owner và timestamp |
| operation_failed | Một bước gặp lỗi | Có stage, code và attempt ID |
| operation_retried | Một bước được thử lại | Không biến retry thành case mới |
| result_verified | Đầu ra sử dụng được đã được kiểm tra | Kiểm tra service endpoint, quyền kết nối, owner, telemetry |
| job_completed | Job đã đạt tất cả điều kiện hoàn tất | Không phát chỉ vì HTTP 202 Accepted |
| job_cancelled / abandoned | Công việc dừng hoặc bỏ dở | Ghi rõ quan sát trực tiếp hay suy luận bằng timeout |

Ví dụ sự kiện **giả định**:

~~~json
{
  "event_id": "evt-7721",
  "event_type": "result_verified",
  "case_id": "create-service-190",
  "occurred_at": "2026-11-18T08:12:00Z",
  "service_id": "catalog-api",
  "workload_type": "http-api",
  "environment": "staging",
  "golden_path_id": "http-api-staging",
  "golden_path_version": "1.1",
  "entry_channel": "cli",
  "outcome": "success",
  "schema_version": 1
}
~~~

Dữ liệu đo nên nối các hệ thống bằng **case ID / correlation ID** phù hợp, tránh ghi token, secret, payload khách hàng hoặc dữ liệu cá nhân không cần thiết. Báo cáo ưu tiên theo nhóm/cohort để cải thiện sản phẩm, không dùng telemetry thành hệ thống xếp hạng cá nhân.

## 11. Thử nghiệm một vertical slice trước khi mở rộng thành nền tảng lớn

**Vertical slice** là một phần việc đủ nhỏ về phạm vi nhưng đi **trọn đầu đến cuối** của một job. Nó cho phép kiểm chứng cả trải nghiệm, các tích hợp và trách nhiệm vận hành, thay vì triển khai một loạt nền tảng chưa kết nối thành kết quả.

### 11.1. Chọn pilot phù hợp

Với use case “tạo HTTP API trên staging”, phạm vi pilot hợp lý có thể là:

- Một hoặc vài đội đồng ý tham gia, gồm người đã có kinh nghiệm và người mới.
- Một runtime/framework phổ biến trong số service thuộc phạm vi.
- Một template có owner, version và chính sách hỗ trợ.
- Một môi trường staging; production vẫn theo quy trình được hỗ trợ hiện có.
- Một đường CI/CD và observability chuẩn, với policy bắt buộc.
- Luồng lỗi và hướng hỗ trợ đầy đủ cho trường hợp quota/quyền/template sai.

**Không tối ưu chỉ thao tác đầu tiên.** Chạy demo “tạo repo trong 30 giây” không chứng minh developer đưa được service lên staging; pilot phải hoàn tất job đã định nghĩa.

### 11.2. Định nghĩa điều kiện bắt đầu và kết thúc

| Trạng thái | Điều kiện |
| --- | --- |
| Bắt đầu hợp lệ | Developer có một nhu cầu tạo service thực và thuộc cohort pilot |
| Đang xử lý | Đã chọn path, có case ID và pipeline/provisioning đang chạy |
| Bị chặn | Quyền, policy, quota hoặc phụ thuộc chưa đủ; owner và reason code rõ |
| Thành công kỹ thuật một bước | Repository được tạo, pipeline trả thành công hoặc tài nguyên provisioned |
| **Hoàn tất công việc** | Service chạy trên staging, endpoint được xác minh, có owner/observability theo chuẩn |
| Thất bại | Không đạt kết quả và có lý do cùng trạng thái xử lý cuối |
| Đang mở/ngoại lệ | Case chưa thể kết thúc trong cửa sổ quan sát; cần báo cáo riêng |

Trường “thành công kỹ thuật một bước” rất cần để chẩn đoán, nhưng không thay cho trạng thái **hoàn tất công việc**.

### 11.3. Tiêu chí chấp nhận một pilot

Pilot cần chứng minh:

1. Người dùng thuộc cohort có thể tự khởi tạo, kiểm tra và triển khai service đúng phạm vi.
2. Đầu ra có owner, policy, kiểm tra và đường xem log/metrics.
3. Luồng lỗi thông thường có mã lỗi, hướng khắc phục và người hỗ trợ rõ.
4. Người dùng biết trường hợp nào phải chọn đường ngoại lệ.
5. Event thể hiện được hành trình đầu cuối, bao gồm lỗi/retry/handoff.
6. Thời gian, mức tự chủ hoặc tỷ lệ thành công cải thiện so với baseline phù hợp.
7. Gánh nặng hỗ trợ platform/SRE/security và rủi ro không tăng ngoài mức chấp nhận.
8. Capability có đội vận hành, kênh hỗ trợ và kế hoạch nâng cấp.

**Không cần đặt trước một tỷ lệ cải thiện giả tưởng cho mọi tổ chức.** Nhóm pilot nên thống nhất ngưỡng thành công từ baseline và yêu cầu kinh doanh thực tế trước khi can thiệp.

### 11.4. Mở rộng theo bằng chứng, không theo lượng demo

Khi pilot đạt kết quả, có thể mở rộng theo một trục mỗi lần: thêm nhóm sử dụng, thêm workload tương tự, thêm profile tài nguyên hoặc thêm môi trường. Mỗi bước cần kiểm tra:

- Phần lõi của golden path còn giống nhau không?
- Những ngoại lệ mới là nhu cầu hợp lệ hay do contract chưa rõ?
- Policy, quota, khả năng quan sát và trách nhiệm hỗ trợ có thay đổi không?
- Event/mẫu số còn so sánh được với pilot ban đầu không?
- Lưu lượng mới có làm hàng đợi/capacity và chi phí vận hành tăng bất thường không?

Thêm quá nhiều biến thể cùng lúc khiến khó biết điều gì gây cải thiện hoặc thoái hóa trải nghiệm.

## 12. Tình huống xuyên suốt: chọn giữa ba use case

Giả sử tổ chức có một số đội xây HTTP API. Các đội phản hồi rằng tạo service mới lâu, cấp database staging phải gửi ticket, còn khi có sự cố thì khó tìm owner. Đây là **mô hình nghiên cứu giả định**, không có số liệu thực của một công ty.

### 12.1. Discovery trước khi quyết định

Đội platform chọn những nguồn:

- Phỏng vấn developer mới và lâu năm về **lần gần nhất** họ tạo service/cấp database.
- Quan sát một số tác vụ đầu cuối để ghi bước, lần hỏi hỗ trợ và đoạn bỏ dở.
- Dedupe ticket theo case, phân loại lý do và mốc chờ.
- Kiểm tra repository, service inventory, catalog metadata và pipeline events.
- Hỏi SRE/security về policy, owner, sự cố và điều kiện bắt buộc.

Sau đó ghi ba cơ hội:

| Use case | Dấu hiệu cần kiểm tra | Kết quả cần cải thiện |
| --- | --- | --- |
| **A. Tìm owner/runbook** | Nhiều người tìm bằng chat; metadata sai hoặc thiếu | Tìm đúng owner và điểm xử lý nhanh, có thông tin đáng tin |
| **B. Tạo HTTP API staging** | Copy repo/pipeline; không biết bước hoàn tất | Có service deploy và quan sát được, ít hỗ trợ thủ công |
| **C. Cấp database staging chuẩn** | Chờ phê duyệt/cấp phát và tự cấu hình kết nối | Có database kết nối được trong quota/policy, trạng thái rõ |

### 12.2. Không chọn chỉ theo điểm số

Nếu dùng bảng điểm minh họa ở mục 6, A và B có điểm rất gần, C thấp hơn một chút. Nhưng cần xét liên hệ:

- A yêu cầu metadata owner đáng tin; năng lực đó cũng là tiền đề cho B và C.
- B tạo được một trải nghiệm đầu cuối dễ quan sát, đồng thời thử chất lượng template, policy và telemetry.
- C có thể có **tác động giảm ticket cao** nếu phần lớn request thật sự nằm trong profile tiêu chuẩn; nhưng nếu policy/identity chưa ổn định, khả năng tự phục vụ chưa đạt.

Một kế hoạch khả thi có thể là **xây nền tảng ownership/catalog tối thiểu**, **thử B với HTTP API staging**, rồi **thử C cho profile PostgreSQL được xác nhận**. Nếu dữ liệu đo cho thấy C đau và phổ biến vượt trội, thứ tự pilot có thể đảo. Đây là quyết định phụ thuộc **bằng chứng và khả năng triển khai**, không phải quy tắc cho mọi IDP.

### 12.3. Bản thử nghiệm và tiêu chí quan sát

| Thử nghiệm | Thay đổi | Outcome | Guardrail/điều kiện |
| --- | --- | --- | --- |
| Độ tin cậy owner | Tự đăng ký owner trong template và đồng bộ catalog | Tìm owner đúng nhanh hơn, ít hỏi chat | Phân quyền dữ liệu và owner chịu cập nhật |
| HTTP API golden path | Template + CI + policy + deploy + dashboard được liên kết | Thời gian đến verified deploy, self-service completion | Không thiếu owner/telemetry, build/policy checks đầy đủ |
| Provisioning staging | Self-service request theo profile và quota được phê duyệt sẵn | Thời gian đến kết nối dùng được, giảm ticket/case | Không cấp sai quyền, vượt quota, tài nguyên mồ côi |

Để biết tác động, không chỉ đếm số người chọn nút. Xem **cùng cohort**, case mới, case bỏ dở, người không dùng golden path và công việc phải nhờ hỗ trợ. Các thay đổi về policy, capacity và tổ chức xảy ra đồng thời cần được ghi lại khi so sánh.

### 12.4. Khi dữ liệu phản bác kế hoạch ban đầu

Giả sử sau pilot tạo HTTP API:

- Repository tạo nhanh hơn nhưng số case deploy thành công đầu tiên không tăng.
- Quan sát cho thấy developer vẫn chờ quyền staging và thiếu hướng dẫn lỗi.
- Mẫu người mới thường rời golden path vì template không hỗ trợ loại workload thực.

Khi đó vấn đề không nhất thiết là “chưa có portal đủ đẹp”; đội platform nên ưu tiên **quyền, thông báo lỗi, hợp đồng khả năng áp dụng của template**. Nếu cần, thu hẹp use case và thử lại. Việc chuẩn hóa phải giải được công việc, không chỉ cải thiện màn hình đầu.

## 13. Quản lý chuẩn theo vòng đời sản phẩm, không chỉ trong ngày ra mắt

Một use case ban đầu có thể mang lại giá trị cao nhưng trở thành gánh nặng nếu **template hoặc workflow không ai duy trì**. Chuẩn hóa là cam kết cung cấp khả năng đáng tin theo thời gian, chứ không chỉ tạo công cụ dùng một lần.

### 13.1. Đặt rõ chủ sở hữu và hợp đồng hỗ trợ

| Thành phần | Câu hỏi cần có câu trả lời |
| --- | --- |
| Product owner | Ai xác định nhóm người dùng, phạm vi và ưu tiên của golden path? |
| Engineering owner | Đội nào chịu trách nhiệm template/API/plugin, CI và phiên bản? |
| Support/on-call | Ai xử lý lỗi platform, ai xử lý lỗi ứng dụng và cách chuyển trường hợp? |
| Policy owner | Ai phê duyệt mặc định bảo mật/quota và các ngoại lệ? |
| Compatibility | Runtime/framework/version nào được hỗ trợ và thông báo deprecation thế nào? |
| Observability | Có metrics lỗi, độ trễ, queue, backlog, adoption, outcome và dashboard ở đâu? |
| Change management | Khi policy hoặc template thay đổi, tác động lên service đã tạo được xử lý ra sao? |
| Retirement | Khi một path không còn phù hợp, có cách chuyển dịch và ngừng hỗ trợ minh bạch không? |

Với một **software template**, việc tạo mã nguồn xong không tự đảm bảo mọi service sau này được cập nhật khi template mới ra đời. Cần quyết định mức hỗ trợ nâng cấp và cơ chế báo service nào đang dùng version cũ. Điều này ảnh hưởng tổng chi phí sở hữu và khả năng mở rộng của use case.

### 13.2. Mức dịch vụ và phản hồi khi thất bại

Đừng chỉ định nghĩa thành công khi mọi dependency hoạt động. Hãy quyết định:

- Yêu cầu nào được xử lý đồng bộ và yêu cầu nào có thể chờ bất đồng bộ?
- Khi việc cấp phát kéo dài, người dùng xem tiến độ, lý do và owner ở đâu?
- Khi một service đang tạo dở, tài nguyên nào phải thu hồi và tài nguyên nào được giữ để retry?
- Khi một dependency bên ngoài không sẵn sàng, đâu là đường khôi phục và kênh hỗ trợ?
- Khi dùng golden path không phù hợp, người dùng có lựa chọn hợp lệ nào khác?

Những câu hỏi này quyết định **tính hữu dụng của một capability chuẩn khi rơi vào tình huống thực tế**, không chỉ trong bản demo thuận lợi.

### 13.3. Chính sách và tiêu chuẩn thay đổi theo thời gian

Một golden path cần hỗ trợ các tình huống:

1. Runtime của template hết vòng hỗ trợ.
2. Chính sách bảo mật hoặc tiêu chuẩn observability được nâng cấp.
3. Hạ tầng bổ sung quota hoặc giới hạn cũ không còn phù hợp.
4. Dịch vụ chuyển owner hoặc chuyển tổ chức.
5. Công cụ CI/CD hoặc provisioning được thay thế bên dưới.

Nếu hợp đồng IDP ổn định, người dùng không cần tự chạy theo mọi thay đổi nội bộ. Nhưng platform team phải có **phiên bản, kiểm tra tương thích, thông báo thay đổi và kế hoạch hỗ trợ** để tránh tạo phức tạp dài hạn.

## 14. Những tình huống chưa nên chuẩn hóa toàn bộ

**Chuẩn hóa có giá trị** là tạo đường chung cho phần công việc lặp lại; không phải xóa mọi khác biệt bằng cách cưỡng ép một quy trình.

### 14.1. Dấu hiệu cần giữ một đường riêng hoặc tiếp tục khám phá

| Tình huống | Vì sao chưa nên đóng gói hết | Điều vẫn có thể chuẩn hóa |
| --- | --- | --- |
| Migration một lần với phụ thuộc dữ liệu phức tạp | Mỗi hệ thống có kế hoạch cắt chuyển và khôi phục riêng | Checklist, audit, change record, quyền và giám sát |
| Workload ít gặp, cấu hình liên tục thay đổi | Chưa đủ mẫu để thiết kế profile ổn định | Service identity, owner, quota, status và support |
| Công việc có quyết định nghiệp vụ cao | Không thể thay bằng cấu hình mặc định an toàn cho mọi trường hợp | Khung phê duyệt, tài liệu yêu cầu, kiểm tra cơ bản |
| API/hạ tầng nguồn chưa có hợp đồng ổn định | Tự động hóa có thể tạo sai/lặp tài nguyên | Chuẩn hóa request, idempotency, log và đường thủ công có kiểm soát |
| Yêu cầu production chịu kiểm soát đặc biệt | Loại bỏ review có thể vi phạm chính sách | Kiểm tra sớm, trạng thái phê duyệt, dữ liệu audit |
| Nhiều đội dùng workload cùng tên nhưng semantics khác nhau | Một template nhiều điều kiện khó hiểu và khó duy trì | Tách profile hoặc golden path theo nhóm tương đồng |

Một trường hợp ít gặp nhưng có rủi ro nghiêm trọng vẫn phải có **đường xử lý và trách nhiệm rõ ràng**. Chưa đủ điều kiện self-service không có nghĩa người dùng bị bỏ mặc; có thể cung cấp workflow yêu cầu ngoại lệ và dữ liệu trạng thái minh bạch.

### 14.2. Đừng để tiêu chuẩn hóa gây “đóng băng” đổi mới

Một đội có thể cần công nghệ mới mà golden path hiện tại chưa hỗ trợ. Nếu cổng vào không có ngoại lệ, họ sẽ dùng script/cluster ngoài quan sát. Nên có:

- Quy trình mô tả nhu cầu và bằng chứng vì sao chuẩn hiện tại không phù hợp.
- Tiêu chí đánh giá an toàn, ownership, quota và khả năng vận hành.
- Thời hạn và đầu mối xử lý rõ.
- Cơ chế học từ ngoại lệ để điều chỉnh phạm vi golden path khi đủ phổ biến.

Ngược lại, không nên biến mọi yêu cầu ngoại lệ thành một nhánh cấu hình mới ngay. Nếu không có nhiều người dùng hoặc phần chung đủ ổn định, chi phí duy trì có thể vượt lợi ích.

## 15. Các sai lầm thường gặp khi chọn use case

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Chọn vì công cụ đang được quan tâm | Xây tính năng có demo đẹp nhưng ít giá trị công việc | Bắt đầu từ JTBD, hiện trạng và kết quả có thể đo |
| Đếm page view thay cho case | Đánh giá sai tần suất do reload, retry, bot | Dedupe theo case và phân biệt attempt |
| Chỉ hỏi người dùng portal | Bỏ sót CLI/API, ticket, non-user và workaround | Tuyển mẫu theo công việc và kênh thực tế |
| Ưu tiên hạng mục có điểm cao nhất mà bỏ phụ thuộc | Chọn flow thiếu owner, policy hoặc dữ liệu nền | Vẽ dependency map và kế hoạch đóng khoảng trống |
| Cố chuẩn hóa “mọi loại service” ngay lần đầu | Template quá rộng, nhiều tham số, khó bảo trì | Chọn workload/cohort hẹp nhưng hoàn tất đầu cuối |
| Tối ưu tạo repository mà không đo deploy | Người dùng vẫn phải tự ghép pipeline, quyền và observability | Dùng tiêu chí hoàn tất theo JTBD |
| Xem mọi bước duyệt đều vô ích | Bỏ kiểm soát an toàn bắt buộc | Phân biệt xét duyệt cần thiết với việc thực thi có thể tự động |
| Không có đường ngoại lệ | Developer đi đường vòng, hệ thống mất khả năng quan sát | Có lối hỗ trợ hợp lệ với owner, trạng thái và audit |
| Mỗi kênh tự định nghĩa policy khác nhau | Portal, CLI và API cho kết quả mâu thuẫn | Dùng policy/capability chung và event contract |
| Chỉ đo adoption | Tăng lượng sử dụng nhưng thời gian/lỗi không giảm | Đo completion, lead time, hỗ trợ và guardrail |
| Chỉ tính lợi ích của developer | Chuyển tải thủ công sang SRE/security | Đo tổng nỗ lực, on-call và chi phí vòng đời |
| Không bảo trì golden path sau pilot | Template/version cũ tạo lỗi và rủi ro mới | Giao owner, versioning, telemetry và kế hoạch nâng cấp |
| Đánh đồng use case hiếm với không quan trọng | Bỏ qua yêu cầu độ tin cậy, pháp lý hoặc di sản bắt buộc | Xử lý theo mức rủi ro và đường riêng có kiểm soát |
| Cho điểm ưu tiên với bằng chứng yếu như số liệu chắc chắn | Quyết định phụ thuộc thiên kiến | Ghi mức tin cậy, đối chiếu dữ liệu, thử nghiệm trước khi cam kết |

## 16. Bài tập workshop: chọn use case chuẩn hóa đầu tiên

**Bối cảnh giả định:** một tổ chức muốn xây IDP nhưng chỉ có nguồn lực phát triển một golden path và một capability dùng chung trong giai đoạn đầu. Các đội đưa ra yêu cầu khởi tạo service, cấp database, tìm owner và triển khai production theo đặc thù.

### 16.1. Đầu vào workshop

Chuẩn bị bảng ghi các ứng viên sau:

| Ứng viên | Nhóm dùng | Công việc cần đạt | Câu hỏi còn mở |
| --- | --- | --- | --- |
| Tạo HTTP API staging | Developer sở hữu API | Có service chạy được, đạt chuẩn, quan sát được | Bao nhiêu đội dùng cùng runtime/profile? |
| Cấp PostgreSQL staging | Developer tích hợp dữ liệu | Có database kết nối được đúng policy | Tỷ lệ yêu cầu trong profile chuẩn? |
| Tìm owner/runbook | Developer và SRE | Tìm đúng người và tài liệu khi có cảnh báo | Catalog có nguồn ownership đáng tin? |
| Deploy production đặc thù | Service owner/SRE/security | Phát hành an toàn với kiểm soát đúng mức | Nhánh policy và rollback có thống nhất không? |

### 16.2. Các bước thực hành

1. **Định nghĩa JTBD:** viết mỗi ứng viên thành câu “khi…, tôi muốn…, để…”; chỉ rõ kết quả đã xác minh.
2. **Thu thập bằng chứng:** chọn các case gần đây, log, ticket và người tham gia quan sát/phỏng vấn; đừng đặt số giả định thành kết luận.
3. **Phân nhóm:** tách theo workload, staging/production, quyền, quota, profile và loại người dùng; tìm nhóm đủ điều kiện.
4. **Xác định lõi chung:** liệt kê các bước, metadata, policy và tích hợp có thể dùng lại.
5. **Đánh giá cổng bắt buộc:** kiểm tra quyền, quota, audit, owner, lỗi, rollback/thu hồi và trách nhiệm vận hành.
6. **Cho điểm minh bạch:** dùng rubric ở mục 6 hoặc tiêu chí được thống nhất, gắn bằng chứng và độ tin cậy.
7. **Vẽ phụ thuộc:** xét capability nào giúp nhiều use case khác nhau trước khi chốt thứ tự.
8. **Chọn một pilot:** chốt nhóm, môi trường, template/profile, đầu ra và trường hợp ngoại lệ rõ ràng.
9. **Định nghĩa outcome và guardrail:** baseline, thời gian hoàn tất, tự chủ, lỗi, hỗ trợ và policy.
10. **Viết điều kiện mở rộng:** bằng chứng nào cho phép thêm workload/nhóm khác, tình huống nào phải sửa hoặc ngừng pilot.

### 16.3. Mẫu decision record

~~~yaml
decision_id: initial-idp-use-case
context: "Chọn lộ trình chuẩn đầu tiên của IDP"
primary_job: "Tạo HTTP API staging được deploy và quan sát"
target_segment: "Developer của những đội dùng runtime được hỗ trợ"
evidence_summary:
  - "Phỏng vấn và quan sát trường hợp tạo service gần đây"
  - "Pipeline và ticket theo cùng case"
  - "Phân bố loại workload trong service inventory"
assumptions_to_validate:
  - "Có phần lớn cấu hình CI và policy dùng lại được"
  - "Quyền và quota staging có thể kiểm tra tự động"
selected_scope:
  workload: "http-api"
  environment: "staging"
  path: "template -> CI/policy -> deploy -> verification"
prerequisites:
  - "Service ID và owner chính xác"
  - "Policy, CI/CD và observability có owner vận hành"
excluded_for_now:
  - "Workload đặc thù chưa có template"
  - "Production cần quy trình riêng"
success_measures:
  - "Tỷ lệ deploy được xác minh không cần hỗ trợ thủ công"
  - "P50/P90 thời gian đến kết quả dùng được"
guardrails:
  - "Không thiếu owner, audit, kiểm tra policy hoặc telemetry"
  - "Lỗi có trạng thái, người chịu trách nhiệm và cách phục hồi"
review_condition: "Đánh giá sau pilot theo cohort đủ điều kiện"
decision_status: "Đề xuất để kiểm chứng"
~~~

Đây là **mẫu quyết định sản phẩm minh họa**, không phải cấu hình module hay một lệnh triển khai. Trong một workshop thật, nhóm phải bổ sung số liệu, chủ sở hữu, rủi ro và ngưỡng quyết định phù hợp trước khi xác nhận kế hoạch.

### 16.4. Câu hỏi tự kiểm tra

1. Vì sao use case xuất hiện nhiều nhất chưa chắc là use case cần chuẩn hóa đầu tiên?
2. Làm thế nào biết số yêu cầu đại diện cho nhiều job thay vì retry của một số ít người?
3. Ranh giới nào giúp tách một golden path HTTP API staging khả thi khỏi yêu cầu “tạo mọi loại dịch vụ”?
4. Nếu một ứng viên điểm cao nhưng chưa có owner của policy và provisioning, bước nào phải làm trước?
5. Khi nào một use case hiếm vẫn phải được ưu tiên vì an toàn hoặc phụ thuộc chiến lược?
6. Vì sao chỉ đo thời gian tạo repository chưa chứng minh golden path tạo service thành công?
7. Có thể giảm thủ tục cấp database mà vẫn giữ quota, quyền tối thiểu, audit và khả năng thu hồi như thế nào?
8. Nên đo gì để biết chuẩn hóa giảm gánh nặng thực sự, thay vì chuyển ticket sang SRE hoặc security?
9. Khi nào một ngoại lệ lặp lại đủ nhiều để trở thành profile hoặc golden path mới?
10. Những bằng chứng nào đủ để quyết định mở rộng pilot sang production hoặc workload khác?

## 17. Checklist khi chốt danh sách use case cho roadmap IDP

- [ ] Mỗi use case gắn với **người dùng, tình huống, JTBD và kết quả đã xác minh**.
- [ ] Số liệu phổ biến được đo theo **case/job và nhóm đủ điều kiện**, không chỉ API call hoặc page view.
- [ ] Có bằng chứng từ **phỏng vấn, quan sát và dữ liệu sử dụng/hỗ trợ** phù hợp.
- [ ] Phân biệt **phần lõi có thể tái sử dụng**, tham số chuẩn và trường hợp ngoại lệ.
- [ ] Đã đánh giá **độ cản trở, giá trị outcome, độ phủ, rủi ro và khả năng vận hành**.
- [ ] Các yêu cầu bảo mật, quyền, quota, audit, rollback/thu hồi và ownership được kiểm tra như điều kiện bắt buộc.
- [ ] Rubric và trọng số được công bố; **mức tin cậy** của từng đánh giá được nêu rõ.
- [ ] Có bản đồ **phụ thuộc capability** giữa catalog, identity, template, provisioning, CI/CD và policy.
- [ ] Danh mục ưu tiên có một **vertical slice đầu cuối** để thử nghiệm và học.
- [ ] Phạm vi pilot xác định rõ **workload, môi trường, cohort, profile và tiêu chí hoàn tất**.
- [ ] Có **mặc định an toàn, cấu hình được hỗ trợ và đường ngoại lệ minh bạch**.
- [ ] Có baseline và phép đo **completion, lead time, mức tự chủ, lỗi, ticket và guardrail**.
- [ ] Mọi use case được chọn có **owner duy trì, support, observability, versioning và kế hoạch nâng cấp**.
- [ ] Quyết định build/buy/integrate dựa trên **năng lực còn thiếu và giá trị vòng đời**, không chỉ tên công cụ.
- [ ] Có tiêu chí **tiếp tục, điều chỉnh, mở rộng hoặc dừng** khi kết quả pilot không như dự kiến.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chọn use case có giá trị khi chuẩn hóa là bước nối **nhu cầu developer** với thiết kế **service catalog, template, self-service API, golden path, chính sách bảo vệ và vận hành nền tảng**. Một lựa chọn tốt tập trung vào công việc xuất hiện đủ thường xuyên, có phần lõi dùng lại được, đang gây ma sát có bằng chứng và có thể được hỗ trợ an toàn qua toàn vòng đời. Giá trị thực được xác nhận khi developer **hoàn thành công việc nhanh hơn, tự chủ hơn và ít lỗi hơn**, trong khi gánh nặng vận hành và rủi ro của toàn tổ chức vẫn được kiểm soát.
