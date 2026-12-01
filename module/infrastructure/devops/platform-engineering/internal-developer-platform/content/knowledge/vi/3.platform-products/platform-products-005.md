# Chọn lớp tích hợp tối thiểu đủ phục vụ thay vì tự xây lại mọi hệ thống

## 1. Bài toán lựa chọn khi xây Internal Developer Platform

Một Internal Developer Platform (IDP) cần kết nối nhiều hệ thống đã tồn tại trong tổ chức: quản lý mã nguồn, CI/CD, registry artifact, hạ tầng cloud hoặc data center, quản lý secrets, định danh, policy và observability. Mỗi hệ thống thường có giao diện, API, mô hình quyền và cách biểu diễn trạng thái riêng.

Đội nền tảng đứng trước hai rủi ro. Nếu chỉ đặt các liên kết đến công cụ hiện có, lập trình viên vẫn phải tự điều phối nhiều bước, nhập lại thông tin và tự tìm trạng thái. Nếu xây lại mọi chức năng trong một nền tảng mới, đội ngũ sẽ phải duy trì một lượng lớn phần mềm trùng lặp, trong khi các hệ thống chuyên dụng vẫn tiếp tục tồn tại.

Hướng tiếp cận phù hợp là xây dựng **lớp tích hợp tối thiểu**: tập hợp những API, workflow, metadata, policy và trải nghiệm cần thiết để kết nối các hệ thống hiện có thành một hành trình thống nhất cho lập trình viên. IDP sở hữu trải nghiệm và quy trình tự phục vụ; các hệ thống chuyên dụng tiếp tục thực hiện những chức năng mà chúng đã đảm nhiệm tốt.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, IDP được xem như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Vì vậy, mục tiêu của lớp tích hợp là giảm ma sát trong công việc, thực thi các quy tắc dùng chung và cung cấp trạng thái rõ ràng. Nó không phải một dự án thay thế toàn bộ công cụ của tổ chức.

## 2. Lớp tích hợp tối thiểu là gì?

Lớp tích hợp tối thiểu là phần năng lực mà IDP cần tự cung cấp để người dùng hoàn thành một công việc đầu cuối qua một điểm vào và một quy trình có thể hiểu được. Nó thường gồm:

- Một **điểm vào thống nhất** qua portal, CLI hoặc API để khám phá và gửi yêu cầu.
- Một **mô hình metadata chung** cho dịch vụ, owner, môi trường, dependency và trạng thái.
- Một **lớp điều phối workflow** để gọi các hệ thống hiện có theo đúng thứ tự và điều kiện.
- Các **adapter hoặc connector** để chuyển yêu cầu và phản hồi giữa IDP với API của hệ thống chuyên dụng.
- Một **lớp kiểm tra quyền và policy** để xác thực hành động, áp dụng guardrails và yêu cầu phê duyệt khi cần.
- Một **cơ chế trạng thái và quan sát** để người dùng biết yêu cầu đang ở đâu, lỗi nào xảy ra và cần làm gì tiếp theo.

Tùy nhu cầu, lớp này có thể nhỏ hơn hoặc lớn hơn. Một lộ trình đơn giản có thể chỉ cần template, source control API và CI/CD API. Một lộ trình cấp database còn cần provisioning, secrets, network policy, quota và cơ chế thu hồi. “Tối thiểu” nghĩa là đủ để giải quyết công việc đã chọn với chất lượng chấp nhận được, không phải cố giảm số thành phần bằng mọi giá.

## 3. Phân biệt trải nghiệm IDP với hệ thống chuyên dụng

IDP nên xác định rõ phần nào chịu trách nhiệm cho trải nghiệm và quy trình, phần nào là hệ thống thực thi chuyên dụng. Ví dụ:

| Năng lực | Vai trò của IDP | Hệ thống chuyên dụng thường đảm nhiệm |
|---|---|---|
| Khám phá dịch vụ | Catalog, mô tả, owner, lộ trình và dependency | Nguồn dữ liệu chi tiết hoặc hệ thống quản lý service hiện có |
| Tạo repository | Thu thập metadata, chọn template, điều phối khởi tạo | Git hosting, quyền repository và source control |
| Build và release | Khởi chạy workflow, hiển thị trạng thái, liên kết kết quả | CI/CD runner, artifact registry, release engine |
| Cấp phát tài nguyên | Cung cấp lựa chọn self-service, xác thực, quota và theo dõi | Cloud API, Kubernetes, Infrastructure as Code hoặc hệ thống cấp phát nội bộ |
| Secrets | Xác định nhu cầu và cấp tham chiếu theo policy | Secret manager, mã hóa, lưu trữ và xoay vòng bí mật |
| Định danh và quyền | Áp dụng ngữ cảnh người dùng và policy của IDP | Identity provider, directory và hệ thống quản lý quyền |
| Bảo mật và tuân thủ | Kết nối kết quả kiểm tra với workflow và giải thích trạng thái | Scanner, policy engine chuyên dụng, hệ thống kiểm toán |
| Observability | Liên kết dịch vụ với dashboard, cảnh báo và runbook | Nền tảng log, metric, trace và alerting |

Đội nền tảng không cần sở hữu toàn bộ chức năng bên phải. Tuy nhiên, IDP cần cung cấp một hợp đồng tích hợp ổn định để người dùng không phải hiểu API riêng của từng nhà cung cấp trong mỗi workflow.

## 4. Xác định phần nào nên tự xây, mua hoặc tích hợp

Không có quy tắc rằng mọi thứ phải tự xây hoặc mọi thứ đều nên mua. Hãy đánh giá từng năng lực theo mức độ tạo khác biệt cho trải nghiệm nội bộ, độ phức tạp kỹ thuật, rủi ro vận hành và khả năng tận dụng hệ thống sẵn có.

| Lựa chọn | Phù hợp khi | Ví dụ |
|---|---|---|
| **Tự xây (build)** | Năng lực tạo khác biệt cho quy trình nội bộ, cần kiểm soát chặt hoặc chưa có giải pháp phù hợp | Mô hình metadata dịch vụ, workflow đặc thù, quy tắc phân loại và điều phối theo tổ chức |
| **Mua hoặc dùng sản phẩm có sẵn (buy/adopt)** | Chức năng phổ biến, phức tạp để tự vận hành và có sản phẩm đáp ứng yêu cầu | Identity provider, secret manager, hệ thống log/metric, source control hoặc CI/CD |
| **Tích hợp và mở rộng (integrate/extend)** | Đã có hệ thống phù hợp nhưng trải nghiệm còn rời rạc | Adapter gọi API CI/CD, đồng bộ trạng thái deployment, plugin catalog hoặc workflow provisioning |

Trước khi quyết định, hãy hỏi:

1. Đây có phải năng lực cốt lõi tạo nên trải nghiệm IDP mà tổ chức muốn kiểm soát không?
2. Đã có hệ thống nào cung cấp chức năng này với độ tin cậy và hỗ trợ phù hợp chưa?
3. Hệ thống hiện tại có API, event, quyền và hợp đồng đủ ổn định để tích hợp không?
4. Chi phí tự xây gồm cả phát triển, trực vận hành, nâng cấp, bảo mật và hỗ trợ là bao nhiêu?
5. Nếu thay nhà cung cấp hoặc công nghệ phía sau, phần nào của IDP sẽ phải thay đổi?
6. Năng lực đó có thể được thử nghiệm với một lộ trình hẹp trước khi mở rộng không?

Ví dụ, nếu tổ chức đã có CI/CD ổn định, xây một bộ thực thi pipeline mới chỉ để có giao diện riêng thường tạo thêm gánh nặng. IDP có thể cung cấp form khởi tạo, gọi API của CI/CD để chạy pipeline, chuẩn hóa metadata và trình bày trạng thái theo dịch vụ. Nếu hệ thống CI/CD thiếu một API quan trọng, đội nền tảng có thể bổ sung adapter hoặc đề xuất cải tiến tại hệ thống nguồn.

## 5. Các lớp thường có trong kiến trúc tích hợp

Một kiến trúc tham chiếu có thể chia thành các lớp logic sau. Đây là cách phân chia trách nhiệm; trong triển khai thực tế, nhiều lớp có thể nằm trong cùng một dịch vụ hoặc được cung cấp bởi sản phẩm khác nhau.

### 5.1. Kênh tương tác

Portal, CLI và API là các điểm vào cho người dùng và hệ thống tự động. Chúng nên cung cấp cùng một ngữ nghĩa nghiệp vụ để người dùng có thể chọn giao diện phù hợp mà không gặp hành vi khác nhau.

Portal phù hợp với khám phá catalog, nhập biểu mẫu và theo dõi yêu cầu. CLI hữu ích cho lập trình viên muốn tích hợp thao tác vào môi trường phát triển. API hỗ trợ tự động hóa và tích hợp với các công cụ khác. Mọi kênh cần dùng cùng cơ chế xác thực, phân quyền và validation.

### 5.2. Mô hình dữ liệu và service catalog

Lớp này lưu hoặc tổng hợp thông tin về service, owner, repository, môi trường, dependency, template, capability và liên kết vận hành. Cần có định danh ổn định, kiểu dữ liệu rõ và quy tắc cập nhật.

Không nhất thiết phải sao chép mọi dữ liệu từ các hệ thống nguồn. Có thể lưu metadata thuộc trách nhiệm IDP và tham chiếu tới dữ liệu chuyên dụng. Nếu dữ liệu được đồng bộ, cần xác định nguồn nào là nguồn có thẩm quyền cho từng trường, tần suất cập nhật và cách xử lý sai lệch.

### 5.3. API facade và adapter

API facade cung cấp hợp đồng ổn định, phù hợp ngữ nghĩa IDP cho portal, CLI và workflow. Adapter chuyển yêu cầu của facade thành lời gọi tới API cụ thể của source control, CI/CD, cloud hoặc hệ thống khác.

Ví dụ, IDP có thể cung cấp thao tác `createEnvironment` với các trường service, environment type, owner và resource profile. Adapter phía sau chuyển yêu cầu thành các thao tác tương ứng trên hệ thống cấp phát, đồng thời chuyển kết quả và mã lỗi về định dạng chung.

Adapter nên xử lý xác thực, timeout, retry có giới hạn, ánh xạ lỗi, phân trang và phiên bản API. Không nên để logic đặc thù của nhà cung cấp lan ra mọi workflow hoặc giao diện.

### 5.4. Workflow và orchestration

Workflow kết hợp nhiều API thành một hành trình. Nó quản lý thứ tự, điều kiện, phê duyệt, trạng thái và khả năng tiếp tục sau lỗi.

Ví dụ tạo dịch vụ mới: xác thực đầu vào → tạo repository → đăng ký catalog → cấp tài nguyên → thiết lập pipeline → kiểm tra policy → triển khai → trả liên kết vận hành. Mỗi bước nên có trạng thái và dấu vết thực thi để có thể xác định yêu cầu đã hoàn tất đến đâu.

### 5.5. Identity, policy và kiểm soát

Lớp kiểm soát xác định ai được yêu cầu hành động nào, trên tài nguyên nào và trong điều kiện nào. IDP cần chuyển danh tính người dùng và ngữ cảnh dịch vụ tới hệ thống phía sau một cách an toàn. Quyền của adapter hoặc service account phải giới hạn theo chức năng cần thực hiện.

Policy có thể kiểm tra owner hợp lệ, quota, vùng triển khai, phân loại dữ liệu, tiêu chuẩn image hoặc yêu cầu phê duyệt. Kết quả kiểm tra nên có lý do cụ thể, đường dẫn khắc phục và thông tin về ngoại lệ được phép.

### 5.6. Trạng thái, sự kiện và observability

Người dùng cần thấy trạng thái xuyên suốt, kể cả khi workflow đang chờ một hệ thống bên ngoài. IDP có thể nhận webhook, event hoặc polling từ các hệ thống nguồn, sau đó chuẩn hóa thành trạng thái yêu cầu và deployment.

Mỗi thao tác nên có correlation ID để nối log từ portal, workflow, adapter và hệ thống nguồn. Cần đo tỷ lệ thành công, độ trễ, timeout, lỗi tích hợp và số lần retry. Các chỉ số này giúp đội nền tảng phân biệt lỗi ứng dụng với lỗi của lớp tích hợp.

```mermaid
flowchart TB
    U[Developer / Service owner] --> UI[Portal / CLI / API]
    UI --> CORE[IDP API facade và service catalog]
    CORE --> AUTH[Identity và policy]
    CORE --> WF[Workflow orchestration]
    WF --> AD[Adapters / Connectors]
    AD --> SCM[Source control]
    AD --> CICD[CI/CD và artifact registry]
    AD --> INFRA[Cloud / Kubernetes / IaC]
    AD --> SEC[Secrets và security tools]
    AD --> OBS[Observability tools]
    SCM --> EVT[Webhook / events / status]
    CICD --> EVT
    INFRA --> EVT
    SEC --> EVT
    OBS --> EVT
    EVT --> CORE
    CORE --> U
```

Sơ đồ nhấn mạnh rằng IDP điều phối và trình bày kết quả, còn các hệ thống chuyên dụng thực thi công việc tương ứng. Kết nối hai chiều cần được thiết kế rõ: IDP gửi lệnh qua API; hệ thống nguồn trả trạng thái qua webhook, event hoặc truy vấn có kiểm soát.

## 6. Ví dụ: tích hợp quy trình triển khai mà không xây lại CI/CD

Giả sử tổ chức đã có hệ thống CI/CD đang được nhiều nhóm sử dụng. Lập trình viên muốn tạo dịch vụ mới và triển khai lên development thông qua IDP.

1. Lập trình viên chọn template dịch vụ trong catalog và nhập tên, owner, runtime, repository cùng môi trường đích.
2. IDP xác thực người dùng, kiểm tra quyền tạo dịch vụ và xác thực metadata.
3. Workflow gọi source control API để tạo repository từ template, thiết lập quyền và branch protection theo policy.
4. IDP đăng ký service metadata và gọi CI/CD API để tạo hoặc kích hoạt pipeline theo mẫu được hỗ trợ.
5. CI/CD thực hiện build, test, scan và lưu artifact vào registry hiện có.
6. Khi pipeline gửi webhook, adapter cập nhật trạng thái workflow và trang dịch vụ trong catalog.
7. Nếu các kiểm tra đạt, workflow gọi API triển khai để đưa artifact vào môi trường development; các môi trường có rủi ro cao hơn có thể cần phê duyệt.
8. IDP trả trạng thái, liên kết tới build log, artifact, deployment, dashboard và runbook cho service owner.

Trong mô hình này, IDP sở hữu hành trình tạo dịch vụ và trải nghiệm theo dõi. CI/CD vẫn sở hữu runner, cơ chế build và thực thi pipeline. Source control vẫn sở hữu repository và quyền ở cấp mã nguồn. Registry vẫn lưu artifact. Ranh giới này giúp tránh việc hai hệ thống cùng cố quản lý một trạng thái hoặc một cấu hình có thẩm quyền.

## 7. Thiết kế hợp đồng tích hợp bền vững

Lớp tích hợp chỉ hữu ích khi kết nối đủ ổn định để workflow có thể dự đoán và xử lý lỗi. Một số nguyên tắc quan trọng:

### Hợp đồng API rõ ràng

Định nghĩa request, response, lỗi, phiên bản và quyền cho từng thao tác. Dùng thuật ngữ nghiệp vụ của IDP ở API facade, ánh xạ sang thuật ngữ nhà cung cấp trong adapter. Tránh để client phụ thuộc vào cấu trúc nội bộ không ổn định của hệ thống nguồn.

### Idempotency và xử lý yêu cầu lặp

Người dùng hoặc workflow có thể gửi lại yêu cầu khi timeout hoặc mất kết nối. Những thao tác tạo tài nguyên nên hỗ trợ idempotency key hoặc cơ chế tra cứu yêu cầu hiện có để lần gọi lặp không tạo thêm repository, database hay môi trường ngoài ý muốn.

### Timeout, retry và giới hạn tải

Đặt timeout phù hợp với từng API. Retry chỉ áp dụng cho lỗi tạm thời và cần giới hạn số lần, khoảng chờ cùng cơ chế backoff. Với lỗi do đầu vào hoặc policy, không retry tự động. Cần giới hạn đồng thời để một hệ thống nguồn gặp sự cố không làm nghẽn toàn bộ IDP.

### Trạng thái bất đồng bộ

Provisioning và deployment có thể kéo dài nhiều phút. API nên trả mã yêu cầu hoặc operation ID để client truy vấn trạng thái, thay vì giữ một kết nối mở trong toàn bộ thời gian. Webhook hoặc event có thể cập nhật nhanh hơn, nhưng cần xác thực nguồn gửi, xử lý sự kiện trùng và bảo đảm thứ tự hoặc phiên bản trạng thái.

### Bảo mật và quản lý bí mật

Không ghi secret vào log, metadata công khai hoặc payload không được bảo vệ. Dùng service identity có quyền tối thiểu, quản lý vòng đời credential và ghi audit cho hành động nhạy cảm. Truyền danh tính người dùng khi cần quyết định quyền theo người yêu cầu; tránh dùng một tài khoản có quyền quản trị rộng cho mọi thao tác.

### Khả năng thay thế và tương thích

Adapter tách logic nhà cung cấp khỏi workflow. Khi đổi công cụ phía sau, đội nền tảng có thể thay adapter và giữ hợp đồng IDP nếu chức năng tương đương. Nếu hành vi hoặc giới hạn thay đổi, cần phiên bản hóa hợp đồng và thông báo tác động.

## 8. Tránh hai cực: tích hợp quá mỏng và xây dựng quá mức

Một lớp tích hợp quá mỏng chỉ tập hợp liên kết đến các công cụ. Người dùng vẫn phải đăng nhập nhiều nơi, hiểu từng mô hình dữ liệu và tự điều phối công việc. Một lớp tích hợp quá lớn lại tái tạo source control, CI/CD, secrets hoặc observability, làm tăng chi phí và tạo thêm điểm lỗi.

| Dấu hiệu | Tích hợp quá mỏng | Xây dựng quá mức |
|---|---|---|
| Trải nghiệm | Nhiều điểm vào, nhập lại thông tin, trạng thái rời rạc | Nhiều chức năng tự xây nhưng khó theo kịp công cụ chuyên dụng |
| Quy trình | Người dùng tự ghép các bước | Quy trình bị khóa vào một cách triển khai phức tạp |
| Dữ liệu | Thiếu metadata và liên kết | Sao chép dữ liệu trùng, khó xác định nguồn có thẩm quyền |
| Vận hành | Không có theo dõi xuyên suốt | Đội nền tảng phải trực và nâng cấp nhiều hệ thống mới |
| Thay đổi | Tùy người dùng tích hợp thủ công | Thay đổi nhà cung cấp gây ảnh hưởng lớn tới nền tảng |

Mục tiêu là mức tích hợp vừa đủ để người dùng hoàn thành một outcome mà không phải tự điều phối hệ thống phía sau. Có thể bắt đầu với một workflow quan trọng, sau đó chỉ mở rộng khi có bằng chứng về nhu cầu mới.

## 9. Lộ trình triển khai theo từng bước

### Bước 1: Chọn một hành trình có giá trị

Chọn công việc lặp lại, có nhiều nhóm gặp phải và có thể đo kết quả, ví dụ tạo repository và triển khai một dịch vụ HTTP vào development. Xác định người dùng, dữ liệu đầu vào, hệ thống nguồn và tiêu chí hoàn tất.

### Bước 2: Kiểm kê hệ thống và hợp đồng hiện có

Liệt kê hệ thống đang sở hữu từng năng lực, API hoặc event có thể dùng, mô hình xác thực, giới hạn, owner và cách nhận hỗ trợ. Ghi rõ dữ liệu nào là nguồn có thẩm quyền để tránh tạo hai nơi cùng sửa một thông tin.

### Bước 3: Thiết kế luồng tối thiểu

Mô tả các bước người dùng nhìn thấy và các thao tác hệ thống phía sau. Chỉ xây những phần còn thiếu để tạo trải nghiệm đầu cuối: có thể là một biểu mẫu, adapter, workflow, metadata hoặc trang trạng thái.

### Bước 4: Thử nghiệm với một nhóm

Triển khai giới hạn cho nhóm đại diện. Theo dõi thời gian hoàn tất, lỗi theo bước, số lần can thiệp thủ công, phản hồi và chi phí vận hành. Thu thập lỗi tích hợp trước khi mở rộng số lượng người dùng.

### Bước 5: Chuẩn hóa và mở rộng

Khi luồng đã ổn định, chuẩn hóa API, policy, tài liệu, quyền, telemetry và quy trình hỗ trợ. Tái sử dụng adapter và workflow cho lộ trình khác khi chúng có cùng hợp đồng và nhu cầu.

### Bước 6: Quản lý vòng đời tích hợp

Theo dõi phiên bản API, thay đổi từ nhà cung cấp, credential, lỗi và mức sử dụng. Có owner, cảnh báo, kế hoạch nâng cấp và phương án khi hệ thống nguồn ngừng hoạt động. Xóa tích hợp không còn giá trị theo quy trình có kiểm soát.

## 10. Đo lường hiệu quả của lớp tích hợp

Đánh giá lớp tích hợp bằng kết quả của người dùng và độ tin cậy của các kết nối. Một số chỉ số hữu ích:

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Trải nghiệm | Thời gian từ yêu cầu đến kết quả; số lần phải chuyển công cụ | Người dùng có hoàn thành công việc thuận tiện hơn không? |
| Tự phục vụ | Tỷ lệ workflow hoàn tất không cần can thiệp; tỷ lệ yêu cầu bị bỏ dở | Lớp tích hợp có thực sự giảm thao tác thủ công không? |
| Chất lượng tích hợp | Tỷ lệ lỗi adapter, timeout, retry và độ trễ API | Các kết nối có ổn định không? |
| Khả năng phục hồi | Thời gian khôi phục workflow; số yêu cầu bị kẹt hoặc tạo trùng | Lỗi tạm thời có được xử lý an toàn không? |
| Vận hành | Số connector cần bảo trì, thời gian nâng cấp, số sự cố do thay đổi API | Chi phí duy trì có hợp lý không? |
| Giá trị nền tảng | Số lộ trình dùng lại capability; mức giảm yêu cầu hỗ trợ | Năng lực có tạo giá trị chung cho nhiều nhóm không? |

Không nên tối ưu số lượng connector hoặc số API tích hợp. Một kết nối chỉ có giá trị khi hỗ trợ outcome cụ thể và có owner duy trì. Cũng cần theo dõi các tác động phụ như tăng độ trễ, phụ thuộc tập trung vào một hệ thống hoặc làm lộ thêm bề mặt bảo mật.

## 11. Những sai lầm thường gặp

- **Tái xây công cụ đã có:** tạo thêm CI/CD, registry hoặc secret manager làm tăng gánh nặng vận hành. Hãy kiểm tra khả năng tích hợp và mở rộng hệ thống hiện có trước.
- **Chỉ tạo một portal tổng hợp liên kết:** người dùng vẫn tự điều phối và nhập lại dữ liệu. Hãy kết nối workflow cho một hành trình thực tế.
- **Tạo một API facade quá chung chung:** mô hình không phản ánh nhu cầu nghiệp vụ, khiến client phải biết chi tiết hệ thống nguồn. Hãy định nghĩa hợp đồng theo thao tác người dùng cần.
- **Không xác định nguồn dữ liệu có thẩm quyền:** metadata bị ghi ở nhiều nơi và nhanh chóng sai lệch. Hãy quy định owner cho từng trường và cơ chế đồng bộ.
- **Dùng credential quyền rộng:** một adapter bị xâm phạm có thể ảnh hưởng nhiều hệ thống. Hãy cấp quyền tối thiểu và tách danh tính theo chức năng.
- **Bỏ qua lỗi bất đồng bộ:** người dùng thấy yêu cầu đang chạy vô thời hạn. Hãy có operation ID, trạng thái, timeout, xử lý retry và hướng khắc phục.
- **Mở rộng trước khi kiểm chứng:** connector lỗi hoặc workflow chưa ổn định sẽ ảnh hưởng nhiều nhóm. Hãy thử nghiệm, đo lường và cải tiến trước khi nhân rộng.

## 12. Kết luận

IDP tạo giá trị bằng cách kết nối các hệ thống chuyên dụng thành trải nghiệm tự phục vụ thống nhất. Lớp tích hợp tối thiểu thường cần điểm vào chung, metadata, API facade và adapter, workflow, identity và policy, cùng trạng thái và observability. Đội nền tảng nên tự xây phần tạo khác biệt cho trải nghiệm và quy trình nội bộ, tận dụng hệ thống sẵn có cho các chức năng chuyên dụng, rồi mở rộng theo bằng chứng.

Khi lựa chọn một thành phần để xây hoặc tích hợp, hãy xác định outcome người dùng cần đạt, nguồn có thẩm quyền, ranh giới trách nhiệm, hợp đồng API, cách xử lý lỗi và chi phí vận hành. Cách tiếp cận này giúp IDP đủ năng lực điều phối công việc đầu cuối mà không phải gánh trách nhiệm xây lại mọi hệ thống trong tổ chức.
