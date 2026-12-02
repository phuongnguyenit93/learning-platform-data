# Xác định giá trị cung cấp và phạm vi khả năng được cam kết

> **Chương:** Sản phẩm nền tảng  
> **Phạm vi:** Internal Developer Platform (IDP) trong Platform Engineering.  
> **Trọng tâm:** Định nghĩa giá trị mà nhóm phát triển nhận được, chọn phạm vi dịch vụ của IDP và biến mỗi khả năng thành cam kết rõ ràng, có thể kiểm chứng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị cung cấp (value proposition)**, **khả năng nền tảng (platform capability)** và **cam kết cung cấp dịch vụ (service commitment)**.
2. Chọn nhóm người dùng, công việc ưu tiên và kết quả mong đợi thay vì bắt đầu từ danh sách công nghệ.
3. Xác định ranh giới **được hỗ trợ theo chuẩn**, **được hỗ trợ có điều kiện** và **chưa hỗ trợ** cho golden path, catalog, template, self-service API và quy trình triển khai.
4. Viết một bản mô tả khả năng IDP có đầu vào, đầu ra, giới hạn, trách nhiệm, kỳ vọng thời gian, chính sách và cơ chế hỗ trợ.
5. Thiết lập chỉ số và cách nghiệm thu để kiểm tra liệu lời hứa sản phẩm có được thực hiện trong thực tế.
6. Quản lý ngoại lệ, thay đổi phiên bản, suy giảm chất lượng và vòng đời của những cam kết đã công bố.

## 1. Vì sao IDP cần tuyên bố giá trị và phạm vi rõ ràng?

Một Internal Developer Platform (IDP) có thể cung cấp service catalog, software template, API tự cấp tài nguyên, pipeline triển khai, chính sách bảo vệ và công cụ quan sát. Tuy nhiên, những thành phần này chỉ có ý nghĩa nếu giúp lập trình viên hoàn thành công việc nhanh hơn, ít sai sót hơn và chủ động hơn.

Hãy xét hai cách giới thiệu IDP:

- “Chúng tôi cung cấp portal, Kubernetes, GitOps, Terraform, service catalog và hơn 20 template.”
- “Với dịch vụ HTTP container hóa thuộc phạm vi hỗ trợ, nhóm phát triển có thể tự tạo repository, cấp môi trường phát triển và triển khai bản đầu tiên theo một quy trình thống nhất; thông tin owner, kiểm soát quyền và hướng dẫn vận hành được thiết lập ngay từ đầu.”

Thông điệp thứ hai hữu ích hơn vì chỉ ra **người dùng**, **công việc**, **kết quả** và **điều kiện áp dụng**. Người dùng có thể đối chiếu lời hứa đó với trải nghiệm thực tế; nhóm nền tảng có thể lập kế hoạch, đo lường và hỗ trợ đúng phạm vi.

Một IDP vận hành như sản phẩm nội bộ cần trả lời nhất quán ba câu hỏi:

| Câu hỏi | Nội dung cần xác định | Ví dụ với dịch vụ HTTP |
| --- | --- | --- |
| **Chúng tôi tạo giá trị gì?** | Thay đổi mong muốn trong trải nghiệm và kết quả công việc | Giảm chờ đợi khi tạo và triển khai dịch vụ |
| **Chúng tôi cung cấp khả năng gì?** | Hành động cụ thể nền tảng hỗ trợ người dùng thực hiện | Template, API cấp namespace, pipeline, catalog |
| **Chúng tôi cam kết đến đâu?** | Đối tượng, điều kiện, giới hạn, trách nhiệm và mức phục vụ | Chỉ hỗ trợ một số runtime, môi trường, quota và chính sách đã công bố |

Không phân định rõ ba lớp sẽ tạo **khoảng cách kỳ vọng**: người dùng tưởng rằng “self-service database” nghĩa là được cấp mọi loại cơ sở dữ liệu trên mọi môi trường, trong khi nhóm nền tảng chỉ triển khai được PostgreSQL cho môi trường phát triển. Khoảng cách ấy làm tăng yêu cầu hỗ trợ, tạo giải pháp đi đường vòng và làm giảm niềm tin vào IDP.

### 1.1. Phân biệt sản phẩm, khả năng, tính năng và công cụ

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **IDP như sản phẩm** | Trải nghiệm tổng thể nhằm giúp nhóm phát triển đạt kết quả | “Từ ý tưởng đến dịch vụ có thể triển khai và vận hành” |
| **Khả năng (capability)** | Việc người dùng có thể làm nhờ nền tảng | “Tạo dịch vụ HTTP theo chuẩn” |
| **Tính năng (feature)** | Cơ chế cụ thể cung cấp khả năng | Form khởi tạo, template, endpoint cấp tài nguyên |
| **Công cụ (tool)** | Thành phần thực thi phía sau | Git, CI/CD engine, IaC, orchestrator, registry |
| **Cam kết (commitment)** | Điều người dùng được quyền kỳ vọng khi đáp ứng điều kiện sử dụng | “Yêu cầu hợp lệ có trạng thái rõ ràng; lỗi trả về hướng xử lý; có owner hỗ trợ” |

Có công cụ không đồng nghĩa có khả năng sử dụng hoàn chỉnh. Có khả năng chạy được một lần không đồng nghĩa đã có cam kết dịch vụ đủ tin cậy để các nhóm ứng dụng phụ thuộc lâu dài.

## 2. Bắt đầu từ người dùng và kết quả họ cần

Giá trị của IDP phụ thuộc vào **ngữ cảnh người dùng**. Kỹ sư mới vào tổ chức cần khởi tạo dịch vụ với hướng dẫn rõ ràng; nhóm ứng dụng đã trưởng thành có thể muốn API để tự động hóa; SRE cần khả năng truy vết ownership và vận hành; nhóm bảo mật muốn chính sách được thực thi nhất quán.

Để tìm đúng nhu cầu, hãy đặt những câu hỏi sau:

1. **Ai là người sử dụng trực tiếp?** Nhóm, vai trò, kinh nghiệm, công cụ và loại workload.
2. **Công việc nào họ cần hoàn thành?** Tạo dịch vụ, xin tài nguyên, triển khai, tìm owner, xử lý sự cố hay ngừng dịch vụ.
3. **Việc gì đang gây cản trở?** Chờ người khác, chuyển qua nhiều công cụ, lặp lại cấu hình, thiếu thông tin hoặc sợ vi phạm chính sách.
4. **Kết quả nào chứng minh đã cải thiện?** Hoàn tất nhiệm vụ, giảm thời gian chờ, ít sai cấu hình, tự xử lý lỗi.
5. **Có điều kiện không thể bỏ qua nào?** Quyền hạn, phân loại dữ liệu, yêu cầu vận hành, quota, ngân sách, quy trình phê duyệt.

### 2.1. Viết nhu cầu bằng Jobs to Be Done

Cấu trúc đơn giản:

> **Khi** [tình huống], **tôi muốn** [thực hiện công việc], **để** [đạt kết quả].

Ví dụ:

> Khi nhóm cần phát triển một microservice mới, tôi muốn chọn một template đã được phê duyệt, cấp môi trường và triển khai bản thử đầu tiên mà không phải phối hợp thủ công với nhiều nhóm, để có thể bắt đầu thực hiện chức năng nghiệp vụ với cấu hình vận hành nhất quán.

Từ công việc này có thể tách hai loại yêu cầu:

- **Giá trị đối với người dùng:** nhanh bắt đầu, tự chủ, ít bước thủ công, dễ sửa lỗi.
- **Điều kiện tổ chức:** mỗi dịch vụ phải có owner, nguồn mã, cấu hình quyền phù hợp, audit trail, cách xem log và chính sách chi phí.

Không nên mặc định những yếu tố tổ chức là thứ người dùng chủ động tìm kiếm. IDP cần làm chúng xuất hiện trong hành trình một cách rõ ràng và hợp lý, để đạt cả trải nghiệm lẫn yêu cầu quản trị.

### 2.2. Chuyển nhu cầu thành tuyên bố giá trị

Có thể dùng mẫu:

> **Dành cho** [nhóm đủ điều kiện], **khi** [công việc], **IDP cung cấp** [khả năng và trải nghiệm], **giúp** [kết quả], **trong phạm vi** [điều kiện / giới hạn]; **thành công được đo bằng** [chỉ số].

Ví dụ mang tính minh họa:

> Dành cho các nhóm tạo dịch vụ HTTP container hóa trên môi trường phát triển tiêu chuẩn, IDP cung cấp luồng tạo dịch vụ và triển khai tự phục vụ qua template và API; giúp giảm thời gian từ yêu cầu đến bản triển khai đầu tiên và giảm số ticket provisioning. Phạm vi ban đầu chỉ gồm runtime đã công bố, namespace dùng chung và mức tài nguyên dưới quota của nhóm.

Tuyên bố này có thể được kiểm thử ngay: nhóm đủ điều kiện có thực sự hoàn tất luồng không, cần hỗ trợ ở bước nào và những bước nào nằm ngoài lời hứa?

## 3. Kết nối lời hứa giá trị với khả năng cụ thể

Đừng lập roadmap dựa hoàn toàn vào số lượng tích hợp. Hãy liên kết từ kết quả của người dùng đến năng lực cần cung cấp và bằng chứng đo được.

~~~mermaid
flowchart TD
    A["Nỗi đau: tạo dịch vụ phải chờ nhiều nhóm"] --> B["Giá trị: tự hoàn tất và có cấu hình chuẩn"]
    B --> C["Khả năng: khởi tạo dịch vụ theo golden path"]
    C --> D["Template + cấp tài nguyên + CI/CD + catalog"]
    D --> E["Hành trình triển khai thử thành công"]
    E --> F["Đo thời gian, tỷ lệ hoàn tất, hỗ trợ và lỗi"]
    F --> G["Điều chỉnh phạm vi / cam kết"]
    G --> C
~~~

Một nhóm nền tảng có thể sắp xếp danh mục giá trị như sau:

| Giá trị với người dùng | Khả năng IDP | Giao diện sử dụng | Bằng chứng giá trị |
| --- | --- | --- | --- |
| Biết hệ thống nào tồn tại và ai chịu trách nhiệm | Service discovery | Service catalog / API | Tìm được owner và runbook đúng |
| Bắt đầu dịch vụ mới nhất quán | Service scaffolding | Software template / CLI | Tạo và chạy thành công dịch vụ mẫu |
| Không chờ ticket cho tài nguyên phổ biến | Resource self-service | Portal / API / workflow | Provisioning hợp lệ hoàn tất không cần can thiệp |
| Triển khai an toàn và có thể lặp lại | Deployment golden path | CI/CD, GitOps, hướng dẫn | Bản triển khai thành công, biết rollback |
| Thực hiện chính sách mà ít thao tác hơn | Built-in guardrails | Policy check, IAM, quota | Các vi phạm bị phát hiện và hướng sửa rõ ràng |
| Có thể vận hành sau khi triển khai | Observability & operations | Dashboard, alert, catalog, runbook | Xác định được tình trạng, owner và quy trình khắc phục |

Một khả năng có thể xuất hiện qua portal, CLI và API. Phạm vi, chính sách và ngữ nghĩa kết quả phải nhất quán trên các bề mặt này; nếu CLI cấp được tài nguyên bị portal cấm, ranh giới sản phẩm bị phá vỡ.

## 4. Định nghĩa phạm vi: IDP hỗ trợ điều gì?

**Phạm vi** là tập hợp các điều kiện mà trong đó nền tảng chấp nhận chịu trách nhiệm cung cấp khả năng đã công bố. Phạm vi được xác định theo nhiều chiều, không chỉ theo tên tính năng:

- **Người sử dụng:** nhóm, tổ chức, vai trò, quyền và mức onboarding.
- **Workload:** dịch vụ HTTP, worker, batch job, data pipeline; runtime và quy mô.
- **Môi trường:** phát triển, kiểm thử, staging, production; region và cloud account.
- **Loại tài nguyên:** cơ sở dữ liệu, message queue, namespace, secret, storage; phiên bản và cấu hình được phép.
- **Phân loại dữ liệu:** dữ liệu thử, dữ liệu nội bộ, dữ liệu nhạy cảm hoặc có yêu cầu tuân thủ riêng.
- **Hạn mức:** CPU, bộ nhớ, lưu trữ, kết nối, số lượng tài nguyên, ngân sách.
- **Vòng đời:** tạo mới, cập nhật, sao lưu, khôi phục, giám sát, chuyển owner, xóa bỏ.
- **Hình thức hỗ trợ:** tự phục vụ hoàn toàn, hỗ trợ có phê duyệt, hoặc xử lý theo yêu cầu riêng.

Chỉ công bố “Có self-service PostgreSQL” mà không nêu môi trường, phiên bản và trách nhiệm sao lưu là chưa đủ để người dùng quyết định sử dụng.

### 4.1. Phân tầng lời hứa theo mức hỗ trợ

| Trạng thái khả năng | Ý nghĩa với người dùng | Nghĩa vụ của nhóm nền tảng |
| --- | --- | --- |
| **Được hỗ trợ chuẩn (standard / golden path)** | Người dùng đủ điều kiện có thể thực hiện qua luồng đã công bố | Cung cấp hướng dẫn, automation, policy, telemetry, kênh hỗ trợ và mục tiêu chất lượng |
| **Được hỗ trợ có điều kiện (assisted / exception)** | Có thể thực hiện khi được xét duyệt hoặc có người phối hợp | Công bố điều kiện xét duyệt, người quyết định, thời gian phản hồi kỳ vọng và trách nhiệm đặc biệt |
| **Thử nghiệm (preview / beta)** | Có thể dùng để đánh giá nhưng phạm vi và độ ổn định còn hạn chế | Công bố hạn chế, khả năng thay đổi và cách gửi phản hồi; không ngầm hứa chuẩn production |
| **Chưa được hỗ trợ (out of scope)** | Không có cam kết cung cấp hoặc vận hành qua IDP | Giải thích giới hạn và đường đề xuất nhu cầu hoặc tích hợp ngoài khi phù hợp |

Không nên trình bày “chưa hỗ trợ” như lỗi của người dùng. Một ngoại lệ chính đáng có thể trở thành tín hiệu để mở rộng sản phẩm sau khi xác nhận nhu cầu, rủi ro và chi phí.

### 4.2. Ví dụ ma trận phạm vi cho Golden Path HTTP

**Tình huống giả định:** Nhóm nền tảng triển khai golden path đầu tiên cho dịch vụ HTTP.

| Chiều | Hỗ trợ chuẩn | Có điều kiện | Chưa hỗ trợ trong bản đầu |
| --- | --- | --- | --- |
| Runtime | Java 21, Node.js 22 | Runtime khác sau đánh giá | Runtime không có image hoặc quy trình kiểm thử phù hợp |
| Môi trường | Dev, test | Staging sau kiểm tra | Production trong pilot |
| Workload | HTTP stateless container | Worker nền khi template sẵn có | Stateful workload đặc thù |
| Tài nguyên | Namespace, cấu hình log, resource quota tiêu chuẩn | Tăng quota khi có phê duyệt | Database chuyên biệt chưa tích hợp |
| Dữ liệu | Dữ liệu phát triển không nhạy cảm | Dữ liệu nội bộ có kiểm soát bổ sung | Dữ liệu thuộc nhóm yêu cầu cách ly đặc biệt |
| Hình thức dùng | Portal và API cùng policy | Tùy biến template có review | Tự ý sửa policy của nền tảng |

Các phiên bản, giới hạn và phạm vi trong bảng chỉ để minh họa cách công bố sản phẩm. Một tổ chức phải chọn chúng theo hạ tầng và quy định thực tế, không sao chép mặc định.

### 4.3. Tránh các lời hứa mơ hồ

Các câu như “triển khai nhanh”, “sẵn sàng production”, “an toàn theo chuẩn”, “hỗ trợ 24/7” có thể gây hiểu lầm nếu thiếu tiêu chí. Hãy thay bằng mô tả có thể quan sát:

- “Tự tạo dịch vụ” → **Công việc hoàn thành khi** repository, pipeline, catalog entry và lần deploy thử thành công.
- “Triển khai an toàn” → **Kiểm soát cụ thể** gồm kiểm tra quyền, secret không xuất hiện trong log, policy về image và quota, đường rollback.
- “Hỗ trợ nhanh” → **Kênh, phạm vi giờ hỗ trợ, quy tắc ưu tiên và kỳ vọng phản hồi** theo mức ảnh hưởng.
- “Có backup” → **Dữ liệu nào được sao lưu, tần suất, thời gian lưu, quyền khôi phục, RPO/RTO nếu được cam kết**.
- “Có khả năng tự phục vụ” → **Tác vụ nào và loại yêu cầu nào tự động hoàn toàn**, tác vụ nào vẫn cần phê duyệt.

## 5. Biến mỗi khả năng thành một bản cam kết sản phẩm

Đối với các năng lực IDP có người dùng phụ thuộc thường xuyên, nên có **capability contract** (hợp đồng kỳ vọng của khả năng). Đây có thể là trang tài liệu, phần metadata trong catalog hoặc manifest do nhóm nền tảng quản lý. Nó mô tả những gì người dùng được mong đợi, thay vì chỉ liệt kê nút bấm và endpoint.

Một bản cam kết nên chứa:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| **Tên, mục đích, owner** | Khả năng giải quyết công việc gì và nhóm nào chịu trách nhiệm? |
| **Đối tượng và điều kiện sử dụng** | Ai được dùng, cần tài khoản/quyền/điều kiện nào? |
| **Đầu vào bắt buộc** | Tham số, metadata, quota, phân loại dữ liệu, nguồn cấu hình từ đâu? |
| **Đầu ra và tiêu chí hoàn tất** | Người dùng nhận được tài nguyên/trạng thái gì; biết thành công bằng cách nào? |
| **Phạm vi hỗ trợ / ngoài phạm vi** | Loại workload, môi trường, region, phiên bản, giới hạn nào được cam kết? |
| **Hành vi lỗi và thử lại** | Có mã lỗi, trạng thái, cách khắc phục, xử lý yêu cầu trùng và rollback không? |
| **Chính sách và trách nhiệm** | Policy, phê duyệt, audit, owner tài nguyên và nghĩa vụ của người dùng? |
| **Mức phục vụ** | SLI/SLO phù hợp, cửa sổ đo, thời gian hỗ trợ, kênh escalation? |
| **Vòng đời và tương thích** | Version, lịch thay đổi, migration, deprecation và thu hồi tài nguyên ra sao? |
| **Chi phí / hạn mức** | Giới hạn sử dụng, nhãn phân bổ, ngân sách, ai trả chi phí phát sinh? |

Điểm quan trọng là **định nghĩa hoàn tất**. Ví dụ, API trả HTTP 202 chỉ có nghĩa yêu cầu đã được chấp nhận xử lý; chưa chứng minh namespace hoặc database đã sẵn sàng sử dụng. Hợp đồng cần nêu cách theo dõi tác vụ bất đồng bộ và trạng thái nào mới là hoàn tất.

### 5.1. Ví dụ: “PostgreSQL tự phục vụ cho môi trường dev/test”

**Đề xuất giá trị:** Nhóm ứng dụng có thể tự cấp một PostgreSQL dùng cho phát triển hoặc kiểm thử, với cấu hình nhất quán, owner và giới hạn chi phí rõ ràng.

**Bản mô tả năng lực mẫu:**

| Mục | Cam kết minh họa |
| --- | --- |
| Người dùng | Nhóm ứng dụng đã có workspace và quyền yêu cầu resource |
| Phạm vi | PostgreSQL phiên bản được công bố, môi trường dev/test trong region được hỗ trợ |
| Điều kiện | Tài nguyên có owner, nhãn dự án, ngân sách và quota khả dụng |
| Đầu vào | Tên, environment, dung lượng, kích thước instance, owner, thời hạn sử dụng |
| Đầu ra | Resource ID, endpoint nội bộ, secret reference, trạng thái ready, dashboard sử dụng |
| Thành công | Trạng thái READY, kiểm tra kết nối từ workload được phép thành công |
| Không bao gồm | Production SLA, HA liên vùng, khôi phục theo RPO/RTO riêng, database engine khác |
| An toàn | IAM theo vai trò, network policy, mã hóa phù hợp, audit, không hiển thị password trong phản hồi thường |
| Vận hành | Hiện trạng thái và lỗi, có quy trình hỗ trợ, gia hạn và xóa tài nguyên |
| Chi phí | Có quota và nhãn chi phí; tài nguyên quá hạn được thông báo trước khi thu hồi |

Cần xác định rõ **ai vận hành cơ sở dữ liệu**. Nếu IDP chỉ tạo hạ tầng bằng workflow nhưng nhóm database khác chịu trách nhiệm backup và incident, công bố hai đầu mối thay vì ghi mơ hồ “do Platform quản lý”.

### 5.2. Bản manifest có thể sử dụng trong catalog

Ví dụ minh họa; **không phải schema chuẩn của một công cụ IDP cụ thể**:

~~~yaml
apiVersion: platform.example.org/v1
kind: CapabilityOffering
metadata:
  id: postgres-devtest
  title: PostgreSQL self-service - dev/test
  owner: platform-team
spec:
  valueProposition: "Cap PostgreSQL dev/test khong can ticket thu cong"
  audience:
    - application-team
  supportTier: standard
  eligibleEnvironments:
    - dev
    - test
  supportedRegions:
    - region-a
  prerequisites:
    - "Nguoi yeu cau co quyen resource.create"
    - "Du quota va ngan sach"
  inputs:
    - resourceName
    - environment
    - storageGiB
    - owner
    - expiresAt
  outputs:
    - resourceId
    - state
    - endpoint
    - secretReference
  readyCondition: "state=READY and connectivityCheck=PASS"
  exclusions:
    - production
    - cross-region-replication
  limits:
    maxStorageGiB: 100
    requireExpiry: true
  support:
    channel: "#platform-help"
    hours: "business-hours"
    runbook: "https://docs.example.org/platform/postgres-devtest"
  lifecycle:
    version: "1"
    status: generally-available
    deprovisionSupported: true
~~~

Ví dụ dùng nhãn tiếng Anh trong cấu trúc dữ liệu để dễ ánh xạ tới một API giả định; phần giải thích, lựa chọn hạn mức, giờ hỗ trợ và cách thực thi vẫn phải được điều chỉnh theo thực tế.

**Một manifest không tự tạo ra cam kết.** Chỉ công bố khi workflow, tài liệu, chính sách, kênh hỗ trợ và cách đo đã đủ để thực hiện nội dung được khai báo.

## 6. Cam kết vận hành: SLI, SLO, SLA và trách nhiệm

Người dùng cần biết IDP vận hành đáng tin cậy đến đâu. Để diễn đạt chính xác, phân biệt:

- **SLI (Service Level Indicator):** phép đo chất lượng, như tỷ lệ yêu cầu cấp tài nguyên thành công hoặc thời gian xử lý.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho SLI trong một cửa sổ thời gian, ví dụ “95% yêu cầu đủ điều kiện được cấp thành công trong 20 phút, tính theo tháng”.
- **SLA (Service Level Agreement):** thỏa thuận chính thức giữa các bên, thường gắn với nghĩa vụ và quy trình xử lý khi không đáp ứng; không đồng nghĩa với SLO.

Với IDP nội bộ, thường nên bắt đầu từ **SLI và SLO có thể đo**. Chỉ dùng chữ “SLA” nếu tổ chức thực sự có thỏa thuận trách nhiệm tương ứng.

### 6.1. Chọn SLO sát với hành trình, không chỉ với thành phần

Ví dụ minh họa:

| Khả năng | SLI nên đo | SLO giả định | Lưu ý đo lường |
| --- | --- | --- | --- |
| Tìm kiếm catalog | Tỷ lệ truy vấn thành công, độ trễ tìm kiếm | 99,5% truy vấn hợp lệ thành công trong tháng | Thành công kỹ thuật vẫn cần kiểm tra metadata đúng |
| Template khởi tạo | Tỷ lệ run tạo đủ artifact và build mẫu thành công | 97% run đủ điều kiện thành công trong tháng | Phân biệt lỗi platform, template và mã sửa bởi người dùng |
| Cấp namespace | Thời gian từ lúc xác nhận yêu cầu đến trạng thái READY | 95% yêu cầu hợp lệ sẵn sàng trong 15 phút | Bao gồm thời gian chờ phụ thuộc thực tế của workflow |
| Portal/API IDP | Tỷ lệ request hợp lệ được phục vụ | 99,9% trong cửa sổ 30 ngày | Portal khỏe chưa có nghĩa provisioning hoạt động |
| Thông tin tiến trình | Tỷ lệ yêu cầu dài có status có thể tra cứu | 99% request đang xử lý có trạng thái khả dụng | Cần cảnh báo khi trạng thái bị kẹt |

Các mức ở bảng **không phải tiêu chuẩn ngành hoặc lời cam kết bắt buộc**. Mức mục tiêu phải được chọn theo baseline, nhu cầu và chi phí đáng tin cậy của hệ thống.

Nếu đặt SLO 99,9% khả dụng trong 30 ngày, ngân sách lỗi lý thuyết cho SLI đó tương đương khoảng **43,2 phút** không đáp ứng mục tiêu, với cách tính liên tục theo thời gian. Cần định nghĩa rõ phút nào được tính là lỗi; không tự loại các lỗi của hệ thống phụ thuộc chỉ để làm đẹp kết quả.

### 6.2. Cách tránh cam kết vượt quyền kiểm soát

IDP có thể đảm bảo việc **tạo pipeline theo template**, nhưng chưa chắc có quyền cam kết uptime của **dịch vụ ứng dụng** do nhóm khác phát triển. IDP có thể cấp một database do dịch vụ managed của cloud cung cấp, nhưng không mặc nhiên sở hữu mọi điều khoản backup, khôi phục dữ liệu và hỗ trợ liên vùng.

Một ma trận ranh giới trách nhiệm:

| Phần việc | Trách nhiệm mặc định cần công bố | Điều cần làm rõ |
| --- | --- | --- |
| Template và policy khởi tạo | Platform team | Version, lỗi template và cách nâng cấp |
| Mã ứng dụng | Nhóm phát triển | Kiểm thử, logic nghiệp vụ, lỗi runtime |
| Pipeline chung | Platform team hoặc DevEx team | Nền tảng pipeline và cấu hình được hỗ trợ |
| Quyết định phát hành | Nhóm phát triển cùng kiểm soát tổ chức | Ai phê duyệt, ai rollback và khi nào |
| Hạ tầng chạy ứng dụng | Theo mô hình platform/SRE/cloud | SLO hạ tầng khác với SLO ứng dụng |
| Tài nguyên lưu trữ dữ liệu | Theo hợp đồng managed service/database team | Backup, retention, RPO/RTO và trách nhiệm restore |
| Sự cố ảnh hưởng nhiều nhóm | Đầu mối on-call của nền tảng | Nhận diện sự cố, truyền thông và escalation |

RACI hoặc bảng phân công trách nhiệm cụ thể có thể cần thiết ở tổ chức lớn. Điều cốt lõi: **người dùng biết ai chịu trách nhiệm cho kết quả nào** và đường xử lý khi có sự cố.

### 6.3. Cam kết hỗ trợ là một phần của sản phẩm

Ngoài chỉ số kỹ thuật, một capability cần nêu:

- Kênh nhận yêu cầu và báo sự cố: portal, ticket, chat hoặc trực on-call.
- Khung giờ: giờ hành chính hay 24/7, áp dụng cho lỗi nào.
- Phân loại mức ảnh hưởng: ngừng toàn bộ golden path khác với lỗi của một người dùng.
- Kỳ vọng phản hồi, cập nhật trạng thái và cơ chế chuyển cấp.
- Hướng tự xử lý, link runbook và lịch bảo trì hoặc thay đổi đã thông báo.

Không nên ghi “24/7” khi nhóm chỉ theo dõi hệ thống tự động nhưng không có người trực nhận sự cố. Hãy tách **khả năng giám sát 24/7** khỏi **cam kết hỗ trợ của con người**.

## 7. Tích hợp guardrail vào phạm vi cam kết

Chính sách bảo vệ (guardrails) giúp người dùng tự phục vụ trong giới hạn được chấp nhận. Chúng cần được thiết kế cùng khả năng nền tảng, không bổ sung sau khi đã cho phép sử dụng.

| Guardrail | Khi nào áp dụng? | Thông tin người dùng cần thấy |
| --- | --- | --- |
| **Authentication / authorization** | Trước khi xem hoặc tạo tài nguyên | Cần quyền nào, cách yêu cầu quyền |
| **Quota / budget** | Khi chọn cấu hình và trước provisioning | Mức tối đa, mức đã dùng, lựa chọn giảm hoặc xin tăng |
| **Policy-as-code** | Khi đánh giá cấu hình hoặc triển khai | Policy bị vi phạm, lý do, ví dụ sửa |
| **Template mặc định an toàn** | Khi tạo dịch vụ | Các cấu hình đã áp dụng và cấu hình được phép đổi |
| **Audit / ownership** | Trong toàn bộ vòng đời | Ai yêu cầu, ai sở hữu, lịch sử thay đổi |
| **Secret management** | Khi tạo và sử dụng credential | Đường tham chiếu secret và quyền truy cập, không lộ secret |
| **Resource lifecycle** | Khi tạo, gia hạn, chuyển owner và xóa | Thời hạn, phụ thuộc, chi phí, hậu quả thu hồi |

### 7.1. Ngoại lệ phải là một quy trình minh bạch

Không phải nhu cầu nào cũng phù hợp golden path. Khi một nhóm cần tài nguyên vượt quota hoặc workload đặc thù, IDP nên có đường ngoại lệ:

~~~mermaid
flowchart TD
    A["Người dùng gửi yêu cầu"] --> B{"Đủ điều kiện / trong quota?"}
    B -->|Có| C["Chạy golden path tự phục vụ"]
    B -->|Không| D["Hiển thị lý do + lựa chọn"]
    D --> E{"Có loại ngoại lệ được đánh giá?"}
    E -->|Có| F["Gửi yêu cầu, owner và lý do"]
    F --> G["Xem xét bảo mật, chi phí, vận hành"]
    G --> H{"Được duyệt?"}
    H -->|Có| I["Cấp quyền / tài nguyên có thời hạn"]
    H -->|Không| J["Giải thích và đề xuất lựa chọn khác"]
    E -->|Chưa| J
    C --> K["Theo dõi trạng thái và kết quả"]
    I --> K
~~~

Ngoại lệ nên có người phê duyệt, lý do, phạm vi, ngày hết hạn hoặc kỳ đánh giá lại, dấu vết kiểm toán và trách nhiệm vận hành. Không mở “bypass toàn bộ policy” chỉ để tăng tỷ lệ self-service.

Nếu các ngoại lệ giống nhau xảy ra thường xuyên, nhóm nền tảng nên xem xét mở rộng phạm vi chuẩn, thay vì duy trì mãi quy trình thủ công.

## 8. Hợp đồng API và hành vi tự phục vụ

Một khả năng chỉ thực sự tự phục vụ nếu người dùng hiểu **cách bắt đầu, theo dõi, xử lý lỗi và hoàn tất**. Điều này đặc biệt quan trọng với tác vụ bất đồng bộ như tạo database hoặc namespace.

### 8.1. Ví dụ luồng cấp tài nguyên

Một API giả định có thể nhận yêu cầu:

~~~http
POST /v1/resource-requests
Idempotency-Key: req-team-a-orders-db-001
Content-Type: application/json

{
  "offeringId": "postgres-devtest",
  "owner": "team-orders",
  "environment": "test",
  "storageGiB": 20,
  "expiresAt": "2027-03-01"
}
~~~

Phản hồi thể hiện **đã nhận yêu cầu**, chưa xác nhận tài nguyên sẵn sàng:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "r-6ac2",
  "state": "PENDING",
  "statusUrl": "/v1/resource-requests/r-6ac2"
}
~~~

Người dùng truy vấn trạng thái và nhận một trong các kết quả: đang chờ, đang cấp tài nguyên, hoàn tất, thất bại hoặc bị từ chối theo policy. Ví dụ khi hoàn tất:

~~~json
{
  "requestId": "r-6ac2",
  "state": "READY",
  "resourceId": "db-orders-test-01",
  "endpoint": "orders-test.db.internal",
  "secretReference": "secret://team-orders/orders-test",
  "owner": "team-orders"
}
~~~

Các đoạn trên minh họa hợp đồng, không mô tả API thực của một sản phẩm cụ thể. Một triển khai cần cân nhắc bảo mật, chuẩn mã lỗi, tình trạng không đồng bộ, thời hạn hiệu lực, quyền đọc phản hồi và ràng buộc truy cập tài nguyên.

### 8.2. Những hành vi cần cam kết nhất quán

**Chống tạo trùng:** Có cơ chế idempotency hoặc định danh yêu cầu thích hợp, đặc biệt khi mạng mất kết nối và người dùng thử lại.

**Theo dõi trạng thái:** Có request ID, trạng thái tiến trình, sự kiện lỗi và đường xem lịch sử. Người dùng không phải hỏi trong chat “database của tôi tạo xong chưa?”.

**Lỗi có thể hành động:** Ví dụ “QUOTA_EXCEEDED: nhóm đang dùng 90/100 GiB, yêu cầu thêm 20 GiB” hữu ích hơn “Internal Error”. Thông báo không tiết lộ secret hoặc chi tiết nhạy cảm.

**Tính nhất quán giữa giao diện:** Portal, CLI và API dùng cùng policy và trạng thái. Sự khác biệt về UX không được tạo đường vượt kiểm soát.

**Thu hồi và vòng đời:** Nếu có khả năng tạo, cần nói rõ việc sửa, nâng cấp, gia hạn, chuyển owner và xóa có được hỗ trợ hay không. Tạo tài nguyên mà không có quy trình thu hồi gây chi phí và rủi ro tích tụ.

**Hệ quả khi thất bại một phần:** Nếu repository đã tạo nhưng database chưa cấp được, người dùng cần biết những phần nào tồn tại, phần nào có thể thử lại và cách dọn dẹp.

## 9. Chọn phạm vi MVP có thể thực hiện trọn vẹn

MVP của IDP nên là một **hành trình hữu ích hoàn chỉnh** cho nhóm người dùng xác định, thay vì nhiều tính năng rời rạc. Một flow tạo dịch vụ chỉ kết thúc khi người dùng thực sự có thể chạy hoặc triển khai thành công theo mục tiêu đã công bố.

Cách quyết định phạm vi:

1. **Chọn JTBD có tần suất hoặc mức đau cao:** ví dụ tạo dịch vụ HTTP mới.
2. **Ghi baseline:** thời gian và số lượt tương tác thủ công hiện tại, lỗi phổ biến, lượng ticket.
3. **Chọn trường hợp đủ điều kiện hẹp:** một loại runtime, một môi trường, một mức quota.
4. **Xác định điều kiện thành công cuối hành trình:** dịch vụ có repository, pipeline, catalog entry và bản deploy thử.
5. **Đưa các ràng buộc bắt buộc vào từ đầu:** quyền, metadata, quota, chính sách và audit.
6. **Phân biệt cam kết hiện tại với roadmap:** chỉ giới thiệu tính năng đã hoạt động và được hỗ trợ.
7. **Chạy pilot và đo lại:** số người hoàn tất, thời gian, lỗi, can thiệp thủ công, chi phí và phản hồi.
8. **Mở rộng từng chiều:** thêm runtime, môi trường hoặc tài nguyên khi bằng chứng và năng lực vận hành cho phép.

Ví dụ bảng quyết định:

| Hạng mục | MVP nên nhận | Để sau / xem xét riêng | Lý do |
| --- | --- | --- | --- |
| Một template HTTP tiêu chuẩn | Có | Các runtime khác | Hạn chế biến thể khi xác thực journey |
| Tạo namespace dev/test | Có | Production và cấu hình chuyên biệt | Kiểm soát rủi ro và chi phí |
| Policy, owner, quota, audit | Có | — | Là điều kiện cung cấp self-service an toàn |
| CI/CD đến deploy thử | Có | Chiến lược progressive delivery nâng cao | Cần kết quả trọn hành trình |
| Tài liệu, trạng thái, lỗi và hỗ trợ | Có | Giao diện tùy biến rộng | Tạo niềm tin và khả năng sử dụng |
| HA liên vùng, backup nâng cao | Chỉ khi thuộc lời hứa MVP | Đánh giá riêng | Không nên ngầm nhận trách nhiệm vượt khả năng |

Cần tránh hai thái cực: định nghĩa MVP quá rộng khiến không có hành trình nào đáng tin, hoặc cắt bỏ các điều kiện tối thiểu về bảo mật/vận hành để tạo một demo chỉ chạy được một lần.

## 10. Đo liệu giá trị đã được thực hiện hay chưa

Chỉ số nên bám theo **lời hứa**, **mức sử dụng trong phạm vi đủ điều kiện** và **sức khỏe vận hành**.

| Điều đã hứa | Chỉ số chính | Chỉ số bổ sung / guardrail |
| --- | --- | --- |
| Tự tạo dịch vụ không chờ ticket | Tỷ lệ hành trình đủ điều kiện hoàn tất self-service | Số lần cần hỗ trợ/100 yêu cầu; tỷ lệ bỏ dở |
| Rút ngắn thời gian bắt đầu | p50/p75/p90 từ yêu cầu đến lần deploy thử đầu tiên | Thời gian ở từng bước, chờ phê duyệt, lỗi thử lại |
| Cấp tài nguyên đáng tin cậy | Tỷ lệ READY trong mục tiêu thời gian | Lỗi provisioning, tài nguyên mồ côi, lượng retry |
| Dễ khám phá và vận hành | Tỷ lệ tìm đúng owner/runbook, phản hồi theo tác vụ | Tỷ lệ metadata thiếu/sai; câu hỏi lặp lại |
| An toàn trong giới hạn | Tỷ lệ yêu cầu tuân thủ policy, số sự cố | Vi phạm bảo mật, vượt quota, chi phí phát sinh |
| Hỗ trợ đúng kỳ vọng | Thời gian phản hồi và xử lý theo mức ảnh hưởng | Số lần escalations, mức hài lòng sau hỗ trợ |

### 10.1. Mẫu số đúng để tránh hiểu sai “adoption”

Giả sử trong tháng có 100 yêu cầu tạo dịch vụ. Trong đó:

- 70 yêu cầu thuộc phạm vi golden path đã công bố.
- 56 trong 70 yêu cầu đủ điều kiện hoàn tất tự phục vụ.
- 14 yêu cầu đủ điều kiện cần can thiệp hoặc thất bại.
- 30 yêu cầu còn lại thuộc runtime/môi trường chưa được hỗ trợ.

Khi đó:

- **Tỷ lệ hoàn tất self-service trong phạm vi đủ điều kiện:** 56 / 70 = **80%**.
- **Tỷ lệ yêu cầu được bao phủ bởi phạm vi hiện tại:** 70 / 100 = **70%**.
- **Tỷ lệ mọi yêu cầu được giải quyết hoàn toàn qua golden path:** 56 / 100 = **56%**.

Chỉ báo cáo 80% sẽ che giấu việc 30% nhu cầu chưa được phục vụ. Chỉ báo cáo 56% có thể che giấu tiến bộ đáng kể trong phạm vi MVP. **Cả ba chỉ số cung cấp những góc nhìn khác nhau** và giúp quyết định nên cải thiện trải nghiệm hiện có hay mở rộng phạm vi.

### 10.2. Phép đo phải phù hợp với điều kiện nghiệm thu

Định nghĩa sự kiện trước khi triển khai telemetry:

- **Start:** người dùng bắt đầu một yêu cầu đủ điều kiện, không phải khi job nội bộ bắt đầu chạy.
- **Success:** kết quả sẵn sàng sử dụng theo contract, không phải chỉ có HTTP 200 hoặc 202.
- **Failure:** yêu cầu không hoàn tất hoặc kết thúc lỗi, có nguyên nhân; tránh tự loại lỗi khó để làm đẹp tỷ lệ.
- **Manual intervention:** có người ngoài người dùng yêu cầu phải thao tác cấp tài nguyên hoặc sửa workflow.
- **Scope eligibility:** được xác định từ thông số và phạm vi hỗ trợ tại thời điểm yêu cầu, có version của offering.

Đo theo cohort người dùng mới/cũ, runtime, môi trường, nhóm và phiên bản. Công bố kích thước mẫu, cửa sổ đo và mức biến động trước khi kết luận.

### 10.3. Không đồng nhất tác động tổ chức với số lượt sử dụng

Số người đăng nhập portal, số API call hoặc số template được tạo là tín hiệu về hoạt động. Chúng không tự chứng minh thời gian đưa tính năng ra thị trường giảm hay mức tải nhận thức của lập trình viên thấp hơn.

Để kiểm tra tác động rộng hơn, có thể kết hợp:

- Phỏng vấn và khảo sát sau một hành trình hoàn tất hoặc thất bại.
- Thời gian đến lần triển khai đầu tiên và các bước phải chuyển công cụ.
- Ticket hỗ trợ lặp lại, số lỗi cấu hình và thời gian chờ thực.
- Các chỉ số phân phối phần mềm khi có cơ sở so sánh; không quy toàn bộ biến động cho IDP vì còn ảnh hưởng từ quy mô nhóm, sản phẩm và kiến trúc.

## 11. Quản lý cam kết khi sản phẩm thay đổi

Mỗi capability có vòng đời. Việc thêm runtime, đổi template hoặc bỏ hỗ trợ một phiên bản có thể ảnh hưởng hàng chục nhóm ứng dụng. Vì vậy, cam kết cần có **chủ sở hữu, phiên bản và cơ chế thay đổi**.

### 11.1. Trạng thái vòng đời nên rõ ràng

| Trạng thái | Kỳ vọng sử dụng | Công việc của platform team |
| --- | --- | --- |
| **Experimental / preview** | Dùng thử có kiểm soát; giao diện có thể thay đổi | Nêu rõ giới hạn, người tham gia pilot, kênh phản hồi |
| **Generally available / supported** | Phù hợp phạm vi được công bố và được hỗ trợ chính thức | Duy trì SLI/SLO, docs, incident, owner và roadmap |
| **Deprecated** | Vẫn hoạt động trong thời gian chuyển đổi, khuyến khích chuyển sang lựa chọn mới | Công bố lý do, hạn chuyển, migration guide và phạm vi hỗ trợ còn lại |
| **Retired / removed** | Không nhận yêu cầu mới; chức năng cũ đã được thu hồi theo kế hoạch | Xác nhận không còn phụ thuộc, dọn tài nguyên và lưu bằng chứng cần thiết |

Đổi trạng thái từ supported sang deprecated mà không có hướng nâng cấp sẽ khiến người dùng rơi vào tình trạng phụ thuộc bị bỏ rơi. Những thay đổi phá vỡ tương thích cần có kế hoạch, phân tích người dùng bị ảnh hưởng và thông báo phù hợp.

### 11.2. Thiết lập quy trình đổi phạm vi

Một thay đổi có trách nhiệm thường diễn ra theo chuỗi:

1. **Đề xuất:** Nêu nhu cầu, phần capability chịu ảnh hưởng, nhóm người dùng và giá trị.
2. **Đánh giá:** Xem ảnh hưởng đến bảo mật, độ tin cậy, chi phí, version, hỗ trợ và trách nhiệm.
3. **Thử nghiệm:** Kiểm tra template/API/workflow trên các trường hợp đã cam kết; thử đường lỗi và rollback.
4. **Cập nhật hợp đồng:** Scope matrix, tài liệu, catalog, quota, SLI/SLO và trạng thái vòng đời.
5. **Thông báo:** Nêu thay đổi và tác động, ngày áp dụng, cách chuyển, kênh hỏi đáp.
6. **Theo dõi sau phát hành:** So sánh hành vi thực với cam kết, incident, ticket và phản hồi.
7. **Điều chỉnh:** Sửa nguyên nhân khi SLO không đạt hoặc lời hứa không còn phù hợp.

Không nên xóa một capability khỏi catalog chỉ vì code phía sau đã bị ngừng chạy; cần tính đến những người còn phụ thuộc và trách nhiệm thu hồi.

## 12. Tình huống thực hành: xác định lời hứa của nền tảng

**Bối cảnh giả định:** Công ty Ánh Dương có 18 nhóm sản phẩm. Mỗi quý có khoảng 60 yêu cầu tạo dịch vụ mới; phần lớn là HTTP service cho môi trường phát triển và kiểm thử. Quy trình hiện tại cần gửi ticket tạo repository, xin namespace, ghép pipeline và hỏi cách gắn dashboard. Nhiều nhóm cho biết họ “không biết yêu cầu nào có thể tự làm”.

Nhóm nền tảng ban đầu viết backlog gồm: “Xây developer portal”, “Tích hợp Terraform”, “Làm 10 template”, “Bổ sung catalog”. Những mục này chưa chỉ rõ người dùng sẽ đạt kết quả gì.

### 12.1. Làm rõ nhu cầu và lời hứa

Nhóm quan sát ba hành trình tạo dịch vụ và xem dữ liệu ticket. Họ phát hiện 70% yêu cầu thuộc một dạng HTTP service phổ biến và trễ chủ yếu do chờ cấp tài nguyên. Họ viết:

> “Các nhóm có quyền tạo dịch vụ HTTP trên dev/test có thể tự tạo repository theo template được hỗ trợ, cấp namespace và deploy bản thử đầu tiên, đồng thời nhận owner, pipeline, dashboard và hướng dẫn vận hành. Yêu cầu ngoài runtime, quota hoặc môi trường được hỗ trợ sẽ có cách xin ngoại lệ rõ ràng.”

Đó là lời hứa có người dùng, điều kiện và kết quả; backlog kỹ thuật được sắp theo khả năng cần để hiện thực lời hứa.

### 12.2. Công bố phạm vi và trách nhiệm

**Giai đoạn pilot giả định:**

| Nội dung | Cam kết được công bố |
| --- | --- |
| Đối tượng | Ba nhóm ứng dụng thí điểm đã onboarding |
| Workload | HTTP stateless với hai runtime được hỗ trợ |
| Môi trường | Dev/test tiêu chuẩn |
| Tác vụ | Tạo repository, metadata, namespace, pipeline, deploy thử, dashboard |
| Giới hạn | Quota theo nhóm; production và workload stateful ngoài phạm vi |
| Thành công | Lần deploy thử thành công, có đường xem log và owner |
| Sự cố nền tảng | Kênh hỗ trợ giờ hành chính, tài liệu tự xử lý và chủ sở hữu rõ |
| Ngoại lệ | Phiếu đánh giá cho quota lớn và workload đặc thù |
| Vòng đời | Template có version, có hướng nâng cấp và thông báo thay đổi |

Nhóm nền tảng chỉ gắn nhãn “supported” sau khi thử đủ đường thành công, lỗi, rollback và có người chịu trách nhiệm hỗ trợ. Mọi con số SLO phải được xác định từ khả năng đo và vận hành thực tế.

### 12.3. Kiểm chứng bằng hành vi người dùng

Sau pilot, nhóm có thể quan sát:

- Người dùng đủ điều kiện có tự hoàn tất không?
- Người mới có tìm đúng template và biết bước tiếp theo không?
- Có yêu cầu nào bị kẹt ở trạng thái “đang xử lý” không rõ nguyên nhân?
- Người dùng có hiểu giới hạn quota và cách xin ngoại lệ không?
- Những việc nào buộc phải nhắn tin cho platform team dù tài liệu tuyên bố self-service?
- Chi phí và số tài nguyên vô chủ có tăng sau khi giảm rào cản tạo mới không?

Nếu tỷ lệ hoàn tất tốt nhưng đa số nhóm khác cần production hoặc runtime chưa hỗ trợ, roadmap cần xem xét mở rộng **độ bao phủ**. Nếu độ bao phủ cao nhưng tỷ lệ hoàn tất thấp, ưu tiên sửa **độ tin cậy và trải nghiệm** của khả năng hiện có.

## 13. Checklist trước khi công bố một khả năng IDP

Hãy dùng bảng kiểm dưới đây trong buổi review sản phẩm trước khi mở rộng người dùng:

| Câu hỏi kiểm tra | Bằng chứng tối thiểu |
| --- | --- |
| Người dùng và JTBD có cụ thể? | Phân khúc, tình huống, nhu cầu được xác minh |
| Lời hứa có gắn với kết quả? | Kết quả mong đợi và chỉ số theo hành trình |
| Scope có minh bạch? | In-scope/out-of-scope, môi trường, phiên bản, quota |
| Đầu ra có kiểm chứng được? | Ready condition, smoke test hoặc kiểm tra tương ứng |
| Có thể tự xử lý lỗi cơ bản? | Trạng thái, mã lỗi, hướng thử lại, runbook |
| Guardrail được áp dụng nhất quán? | IAM, policy, quota, audit, secret và ownership |
| Có hỗ trợ và escalation? | Owner, kênh, giờ hỗ trợ, mức ưu tiên và hướng xử lý |
| Có đo từ đầu đến cuối? | SLI, cửa sổ đo, mẫu số, telemetry, baseline |
| Có đường ngoại lệ? | Quy trình xem xét và giới hạn trách nhiệm |
| Có vòng đời đầy đủ? | Version, thay đổi, nâng cấp, ngừng hỗ trợ và thu hồi tài nguyên |

Nếu một tiêu chí thiết yếu chưa có, có thể duy trì nhãn preview, thu hẹp phạm vi hoặc bổ sung điều kiện trước khi cam kết hỗ trợ chính thức.

## 14. Bài tập tự áp dụng

Một nhóm nền tảng dự kiến công bố “Self-service tạo database cho tất cả developer”. Thực tế mới tự động tạo được PostgreSQL trên dev, có quota mặc định nhưng chưa có trạng thái yêu cầu, chưa có luồng xóa và người dùng phải nhắn tin cho SRE để nhận mật khẩu.

Hãy thực hiện:

1. Viết lại **tuyên bố giá trị** kèm phân khúc, công việc, kết quả và điều kiện.
2. Liệt kê **phạm vi chuẩn, có điều kiện và ngoài phạm vi**, bao gồm môi trường, loại database, quyền và loại dữ liệu.
3. Xây một **capability contract** với ít nhất tám trường cần công bố.
4. Chỉ ra ba **lỗ hổng giữa lời hứa và khả năng hiện tại**, đề xuất cách xử lý trước khi chuyển sang supported.
5. Đặt hai **chỉ số outcome**, hai **chỉ số vận hành/guardrail** và định nghĩa sự kiện bắt đầu-kết thúc.
6. Mô tả cách xử lý yêu cầu từ nhóm cần production với dữ liệu nhạy cảm, chưa nằm trong scope.

**Gợi ý đáp án:** Thu hẹp lời hứa thành “cấp PostgreSQL dev cho nhóm đã được cấp quyền, trong quota cho phép”. Tạm duy trì preview trong khi bổ sung trạng thái READY/FAILED, secret reference an toàn và khả năng thu hồi; công bố owner hỗ trợ và giới hạn. Đo tỷ lệ yêu cầu hợp lệ hoàn tất không cần SRE và thời gian từ bắt đầu đến khi kiểm tra kết nối thành công; theo dõi policy violation và tài nguyên không có owner. Với production chứa dữ liệu nhạy cảm, cung cấp đường đánh giá riêng thay vì để người dùng vượt policy.

## 15. Ghi nhớ

- **Giá trị cung cấp** trả lời người dùng đạt kết quả gì; **khả năng** trả lời nền tảng giúp họ làm gì; **cam kết** trả lời điều gì chắc chắn được hỗ trợ trong những điều kiện nào.
- Phạm vi của IDP phải rõ theo người dùng, workload, môi trường, tài nguyên, dữ liệu, quota và vòng đời; nên phân biệt standard, assisted, preview và unsupported.
- Một capability được công bố cần có người chịu trách nhiệm, đầu vào, đầu ra, điều kiện thành công, lỗi, policy, hỗ trợ, chỉ số và kế hoạch thay đổi.
- Self-service chỉ đáng tin khi người dùng có thể đi từ **yêu cầu** đến **kết quả sẵn sàng sử dụng**, kể cả quan sát trạng thái, sửa lỗi và thu hồi tài nguyên.
- Đo cả **hiệu quả trong phạm vi** lẫn **độ bao phủ nhu cầu**, cùng các guardrail về bảo mật, vận hành và chi phí.
- Bắt đầu với một hành trình hẹp nhưng hoàn chỉnh, mở rộng cam kết theo năng lực thực và chứng cứ người dùng; không để lộ trình dự kiến bị hiểu là dịch vụ đã sẵn sàng.

**Câu hỏi tự kiểm tra:** Một nhóm quảng bá IDP “hỗ trợ triển khai production” vì portal có nút Deploy, nhưng chưa có rollback, owner trực sự cố và giới hạn thời gian hỗ trợ. Bạn sẽ yêu cầu bổ sung những bằng chứng và ranh giới nào trước khi chấp nhận lời cam kết này?
