# Đánh giá mức độ phức tạp mà người dùng phải tự xử lý

## 1. Phức tạp đối với developer nghĩa là gì?

**Internal Developer Platform (IDP)** là một sản phẩm nội bộ hỗ trợ lập trình viên **tạo dịch vụ, cấp tài nguyên, triển khai và vận hành ứng dụng** qua những đường đi được chuẩn hóa. IDP có thể cung cấp **service catalog, software template, self-service API, golden path, chính sách bảo vệ và khả năng quan sát**. Tuy nhiên, một nền tảng có nhiều tính năng chưa chắc làm công việc của người dùng đơn giản hơn.

Hãy hình dung nhiệm vụ: “Tạo một HTTP API mới có database và triển khai được lên staging”. Nếu developer phải tự:

- tìm một repository mẫu còn được duy trì;
- chọn giữa nhiều biến thể CI/CD mà không biết biến thể nào được hỗ trợ;
- xác định service account, network policy, quota và secret đúng;
- hỏi ba nhóm để được cấp tài nguyên;
- sao chép cấu hình giám sát từ dịch vụ khác;
- tìm nơi hiển thị lỗi deploy và tự đoán nguyên nhân;
- xác nhận các điều kiện bảo mật mà không có hướng dẫn;

thì tổ chức đang yêu cầu họ **tự kết hợp rất nhiều kiến thức nền tảng** trước khi viết nghiệp vụ. Có thể từng thao tác không khó với platform engineer, nhưng toàn bộ chuỗi khiến developer mất tập trung, chờ đợi và dễ cấu hình lệch chuẩn.

**Độ phức tạp mà người dùng phải tự xử lý** là tổng những quyết định, kiến thức, bước phối hợp, thao tác và trách nhiệm khắc phục cần thiết để người dùng đạt kết quả. Đây là góc nhìn theo **công việc đầu cuối (Jobs-to-be-Done)**, không chỉ là số màn hình hay số dòng lệnh.

Mục tiêu của IDP không phải làm developer không cần hiểu hệ thống. Mục tiêu là **giảm phần phức tạp phát sinh không tạo khác biệt nghiệp vụ, đồng thời giúp developer giữ quyền kiểm soát những quyết định mà họ phải chịu trách nhiệm**.

Sau bài học này, người học có thể:

1. Phân loại độ phức tạp và xác định phần nào nên được nền tảng gánh thay.
2. Đánh giá độ phức tạp theo một công việc cụ thể và theo nhóm người dùng.
3. Thu thập bằng chứng về gánh nặng nhận thức, thao tác, phối hợp và vận hành.
4. Thiết kế thang đánh giá minh bạch, tránh biến điểm số chủ quan thành sự thật tuyệt đối.
5. Ưu tiên cải tiến golden path, service catalog, template, self-service API và guardrail mà vẫn giữ độ an toàn.
6. Đo lại tác động để biết mức phức tạp thực sự giảm hay chỉ chuyển sang đội khác.

## 2. Phân biệt phức tạp cần thiết và phức tạp có thể giảm

Không phải mọi sự phức tạp đều xấu. Hệ thống phân tán, giao dịch dữ liệu và yêu cầu bảo mật có ràng buộc thật. Một số quyết định phải ở lại với người sở hữu dịch vụ. Ngược lại, nhiều bước phát sinh chỉ do thiếu lộ trình, giao diện không nhất quán hoặc ranh giới trách nhiệm không rõ.

| Nhóm phức tạp | Ý nghĩa | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| **Phức tạp vốn có của nghiệp vụ** | Xuất phát từ yêu cầu sản phẩm hoặc domain | Quy tắc nhất quán giao dịch, SLA, đặc tính dữ liệu | Developer và domain owner hiểu, lựa chọn và kiểm chứng |
| **Phức tạp vận hành bắt buộc** | Cần để hệ thống đáng tin, tuân thủ và phục hồi được | Quản lý phân quyền, backup, quota, audit, rollback | Nền tảng thiết kế mặc định an toàn; vẫn hiển thị trách nhiệm quan trọng |
| **Phức tạp phát sinh từ công cụ/quy trình** | Do thiếu tích hợp, chuẩn, thông tin hoặc tự động hóa | Nhập lại service ID ở nhiều form, xin quyền bằng chat, copy cấu hình | Chuẩn hóa, tự động hóa, hợp nhất dữ liệu/hợp đồng và giảm bàn giao |
| **Phức tạp do lựa chọn không cần thiết** | Buộc người dùng quyết định chi tiết mà kết quả gần như tương đương | Phải chọn một trong nhiều pipeline không có khác biệt nghiệp vụ | Cung cấp lựa chọn mặc định và giải thích đường ngoại lệ |
| **Phức tạp do khả năng quan sát kém** | Không biết hệ thống đang làm gì hoặc phải sửa từ đâu | API báo thành công nhưng database chưa dùng được | Trạng thái rõ, thông báo lỗi có hành động, truy vết và xác minh đầu cuối |

Khi áp dụng, phân loại theo **nguyên nhân cụ thể của bước**, không gắn nhãn toàn bộ một công nghệ là “phức tạp không cần thiết”. Kubernetes, IAM hay CI/CD có thể chứa các ràng buộc kỹ thuật có thật; vấn đề là người dùng có phải biết chi tiết nội bộ đó để hoàn thành tác vụ tiêu chuẩn hay không.

### 2.1. Chia sẻ trách nhiệm thay vì che giấu tất cả

Một IDP tốt có thể tự tạo pipeline, dashboard và quyền theo mẫu, nhưng developer vẫn cần hiểu:

- service của mình thuộc đội nào và ai chịu trách nhiệm khi sự cố;
- phụ thuộc dữ liệu nào quan trọng và yêu cầu lưu giữ/khôi phục nào áp dụng;
- thay đổi này có rủi ro gì, cần kiểm tra/rollback ra sao;
- khi nào một workload vượt khỏi phạm vi golden path và phải dùng quy trình ngoại lệ.

Nền tảng có thể **ẩn cách thực thi** nhưng không nên **giấu quyết định tác động đến nghiệp vụ và trách nhiệm**. Ví dụ, tự bật backup theo chính sách là hợp lý; không giải thích yêu cầu khôi phục hoặc giới hạn dữ liệu sẽ tạo cảm giác đơn giản giả tạo.

### 2.2. Ví dụ cùng một kết quả nhưng khác gánh nặng

| Việc cần đạt | Người dùng tự gánh toàn bộ | IDP hỗ trợ phù hợp |
| --- | --- | --- |
| Có service mới | Chọn repo cũ, sửa CI, thêm owner, tự đăng ký catalog | Chọn template theo workload, tạo repo/pipeline/owner và xác minh đầu ra |
| Thêm database staging | Đọc quy trình, xin quota, tìm nhóm duyệt, cấu hình secret, thử kết nối | Gửi yêu cầu theo hợp đồng API, kiểm tra quyền/quota, nhận trạng thái và đường kết nối |
| Deploy an toàn | Tự chọn lệnh, sửa pipeline, đoán bước fail và rollback | Golden path có test/policy, kết quả rõ, liên kết log và hướng rollback |
| Điều tra lỗi | Tìm owner bằng chat, mở nhiều dashboard không có tương quan | Catalog nối owner, runbook, service health, trace và lần deploy gần nhất |

Ở cột thứ ba, platform **vẫn thực thi các kiểm soát**. Phức tạp giảm với developer vì quyết định kỹ thuật lặp lại có hợp đồng và mặc định; không phải vì mọi điều kiện bị loại bỏ.

## 3. Sáu chiều của gánh nặng người dùng

Để đánh giá nhất quán, chia vấn đề theo các chiều dưới đây. Một trở ngại có thể thuộc nhiều chiều nhưng khi tổng hợp phải tránh đếm trùng cùng một hiện tượng.

| Chiều | Người dùng thực sự phải làm gì? | Tín hiệu phức tạp | Năng lực IDP có thể giảm |
| --- | --- | --- | --- |
| **1. Hiểu và tìm thông tin** | Học quy ước, tìm tài liệu, hiểu lựa chọn | Không biết bắt đầu, dùng tài liệu cũ, hỏi lại nhiều lần | Service catalog, tài liệu có owner, tìm kiếm theo ngữ cảnh |
| **2. Quyết định và cấu hình** | Chọn công nghệ/phiên bản/quyền/giới hạn | Quá nhiều tùy chọn, cấu hình copy/paste, sai mặc định | Template, profile chuẩn, policy validation |
| **3. Thao tác và chuyển ngữ cảnh** | Đi qua nhiều UI/CLI/script, nhập dữ liệu lặp | Nhiều bước thủ công, khó tự động hóa, mất trạng thái | Self-service API, CLI, portal theo job, đồng bộ metadata |
| **4. Phối hợp và chờ đợi** | Tìm người duyệt, giải thích lại nhu cầu, theo dõi ticket | Nhiều lần handoff, không biết owner hoặc tiến độ | Workflow trạng thái rõ, xét duyệt tự động có điều kiện |
| **5. Chẩn đoán và phục hồi** | Đọc lỗi, tìm log, retry hoặc rollback | Lỗi khó hiểu, không có correlation ID, phải nhờ chuyên gia | Observability, runbook, lỗi có hướng sửa, retry an toàn |
| **6. Vận hành và tuân thủ** | Tự nhớ policy, quota, on-call, backup, vòng đời | Thiếu guardrail, cấu hình không đồng đều, chi phí phục hồi cao | Policy as code, metadata owner, scorecard, vận hành chuẩn |

**Độ phức tạp nhận thức (cognitive load)** đặc biệt quan trọng ở chiều 1, 2 và 5. Nó thể hiện lượng kiến thức và quyết định mà developer phải giữ trong đầu để hoàn thành công việc, không đồng nhất với số lần click hoặc thời gian xử lý.

### 3.1. Phức tạp nhận thức: “Phải biết những gì trước khi làm được?”

Đối với một nhiệm vụ tiêu chuẩn như tạo API mới, có thể hỏi:

- Có bao nhiêu quyết định **không xuất phát từ nghiệp vụ** mà người dùng phải tự đưa ra?
- Họ phải hiểu bao nhiêu hệ thống để biết bước tiếp theo?
- Họ có thể dự đoán hậu quả của lựa chọn template hay profile không?
- Thông tin chỉ tồn tại trong trí nhớ của chuyên gia hay có tài liệu, contract và trạng thái đáng tin?
- Khi lỡ chọn sai, người dùng có biết cách quay lại hoặc sửa không?

Ví dụ một form tạo service có 40 trường, trong đó 30 trường là thông số hạ tầng có thể dùng mặc định theo profile chuẩn, có thể gây gánh nặng hơn form 5 trường vẫn cho truy cập cấu hình nâng cao khi cần. Tuy nhiên, **ít trường không tự động có nghĩa tốt hơn**: nếu che những cấu hình chi phối chi phí, bảo mật hoặc tính sẵn sàng, người dùng sẽ khó dự đoán kết quả.

### 3.2. Phức tạp thao tác: “Phải đi qua bao nhiêu bước vô ích?”

Các quan sát hữu ích:

- Số lần nhập lại cùng dữ liệu như service ID, môi trường, owner.
- Số công cụ hoặc kênh phải chuyển qua cho một job.
- Số lệnh/thao tác có thể lặp lại và chuẩn hóa.
- Số lần phải chạy lại một bước do trạng thái không rõ.
- Số lần tách quy trình sang script hoặc tin nhắn riêng.

Lưu ý: **đếm bước chỉ là chỉ số chẩn đoán**. Một bước kiểm tra quyền có giá trị an toàn không nên bị coi là phí phạm chỉ vì làm tăng số bước; mục tiêu là giảm thao tác không tạo giá trị và phản hồi chậm.

### 3.3. Phức tạp phối hợp: “Ai cần can thiệp để tôi tiếp tục?”

Một nhiệm vụ có thể ít thao tác nhưng chờ nhiều ngày vì ba lần bàn giao. Cần ghi **người gửi, người nhận, điều kiện nhận, mốc giao/nhận/bắt đầu xử lý, lý do bị trả lại** và đường liên hệ khi yêu cầu bị chặn.

Nếu developer phải tìm đúng platform engineer qua chat riêng, đó là phụ thuộc vào tri thức của một người. Nếu cả yêu cầu tiêu chuẩn cũng cần xét duyệt thủ công, cần xác định đây là ràng buộc có chủ ý hay một bước có thể chuyển thành policy kiểm tra tự động.

### 3.4. Phức tạp khi lỗi: “Tôi có tự tìm được đường hồi phục?”

Một luồng đơn giản khi mọi thứ thành công nhưng khó xử lý khi lỗi **không phải trải nghiệm tự phục vụ đáng tin**. Đặc biệt xem:

- Thông báo có nêu **bước lỗi, đối tượng bị ảnh hưởng, điều kiện bị vi phạm**?
- Có phân biệt lỗi người dùng tự sửa được với lỗi hạ tầng cần owner khác?
- Có correlation ID để người hỗ trợ điều tra không?
- Có retry idempotent, rollback hoặc cách dừng an toàn không?
- Khi kết quả không chắc chắn (ví dụ timeout), có thể biết tài nguyên đã được tạo hay chưa để tránh cấp trùng không?

Khả năng phục hồi và điều tra nên được đưa vào đánh giá độ phức tạp, vì chúng thường tạo gánh nặng lớn hơn một luồng thành công hiếm khi xảy ra lỗi.

## 4. Khoanh đúng công việc cần đánh giá

Đánh giá cần gắn với **một job cụ thể**, không dùng cảm nhận chung “nền tảng hơi khó”. Một bản mô tả cơ bản:

| Thành phần | Ví dụ “tạo API có database trên staging” |
| --- | --- |
| Nhóm mục tiêu | Developer sở hữu ứng dụng; phân biệt người mới và người có kinh nghiệm |
| Tình huống bắt đầu | Đội có yêu cầu nghiệp vụ cần một API lưu trạng thái |
| Kết quả cuối | API chạy trên staging, database kết nối được, owner và observability hợp lệ |
| Điều kiện bắt buộc | Test/policy đạt yêu cầu, quota phù hợp, secret không lộ, audit đầy đủ |
| Hệ thống người dùng gặp | Template, repository, pipeline, resource API, IAM, catalog, dashboard |
| Trường hợp ngoại lệ | Workload cần thông số đặc thù hoặc môi trường production có kiểm soát riêng |
| Phạm vi quan sát | Từ lúc bắt đầu tác vụ đến khi kết quả đã được xác minh; gồm cả lỗi và bỏ dở |

Không đánh giá độ phức tạp chỉ đến mốc “repository created” nếu người dùng còn phải tự kết nối database và deploy. Cũng không gộp các workload có độ rủi ro rất khác vào một số điểm rồi coi đó là đánh giá của toàn công ty.

### 4.1. Một nhiệm vụ có nhiều nhóm người dùng

Cùng tác vụ cấp database, developer muốn có kết nối nhanh và rõ trạng thái; SRE cần khả năng giám sát, phục hồi, thu hồi; security cần quyền tối thiểu và dấu vết; platform engineer cần API có thể vận hành. Việc giảm độ phức tạp cho developer không nên đơn giản **đẩy mọi bước kiểm tra thủ công sang đội SRE hoặc security**.

Đơn vị phân tích nên có cả **trải nghiệm của người dùng chính** lẫn **chi phí và trách nhiệm của các nhóm liên quan**. Một số việc sẽ được hấp thụ bởi nền tảng như công việc tự động; cần tính chi phí xây, vận hành, sửa lỗi và quản trị chúng khi so sánh giải pháp.

## 5. Dựng bản đồ các quyết định và phụ thuộc của hành trình

User journey thông thường ghi bước thao tác và thời gian. Để đánh giá độ phức tạp, bổ sung ba thông tin: **quyết định nào người dùng phải tự đưa ra, họ cần biết gì để quyết định và khi sai thì hậu quả gì**.

~~~mermaid
flowchart TD
    A[Bắt đầu: tạo HTTP API có database] --> B[Chọn template và cấu hình service]
    B --> C{Đã biết owner, profile, policy?}
    C -->|Chưa| D[Tìm tài liệu / hỏi chuyên gia]
    D --> B
    C -->|Rồi| E[Tạo repository và pipeline]
    E --> F[Đăng ký service / xin quyền và tài nguyên]
    F --> G{Yêu cầu được chấp nhận?}
    G -->|Thiếu dữ liệu| H[Sửa form / bổ sung thông tin]
    H --> F
    G -->|Đủ điều kiện| I[Cấp phát và kết nối]
    I --> J[Deploy và kiểm tra]
    J --> K{Hoàn tất đúng policy?}
    K -->|Lỗi| L[Đọc log / tìm owner / khắc phục]
    L --> J
    K -->|Có| M[API và database dùng được, có telemetry]
~~~

Một buổi nghiên cứu nên đi theo cả nhánh thường, nhánh thiếu thông tin, nhánh lỗi và các thao tác ngoài hệ thống. Nếu chỉ trình diễn “happy path” với tài khoản có đủ quyền của platform engineer, độ phức tạp đối với developer thực tế dễ bị đánh giá thấp.

### 5.1. Bảng “ai phải biết và làm điều gì”

| Bước | Kiến thức developer phải tự có | Quyết định cần đưa ra | Phụ thuộc/bàn giao | Dấu hiệu có thể giảm phức tạp |
| --- | --- | --- | --- | --- |
| Chọn mẫu | Tên template, version hỗ trợ, yêu cầu workload | Mẫu nào phù hợp API? | Chủ sở hữu template | Catalog mô tả phạm vi và mặc định rõ ràng |
| Cấu hình | Quy ước CI, naming, owner, telemetry | Các tham số nền tảng | Repository/pipeline | Profile chuẩn và validator |
| Cấp database | IAM, quota, network, secret, môi trường | Profile tài nguyên và quyền hợp lệ | Platform, security, provisioning | Self-service API có policy và trạng thái |
| Deploy | Pipeline, môi trường, đường kiểm tra | Chọn bản phát hành và cách xác minh | CI/CD, SRE | Golden path với phản hồi và rollback |
| Khi lỗi | Ý nghĩa mã lỗi, log và nhóm chịu trách nhiệm | Retry, sửa config hay escalation? | Owner hệ thống liên quan | Lỗi rõ ngữ cảnh, runbook, correlation ID |
| Sau deploy | Cảnh báo, backup, quota, owner | Điều kiện vận hành dịch vụ | On-call, security | Dashboard, guardrail và hướng dẫn được liên kết |

### 5.2. Phân biệt thiếu kiến thức với thiếu quyền và thiếu năng lực

Ba hành vi có thể trông giống nhau nhưng cần giải pháp khác nhau:

1. Người dùng **không biết** thao tác: cải thiện discoverability, thông tin, template, hướng dẫn.
2. Người dùng **biết nhưng không được phép**: kiểm tra IAM và policy, đưa ra đường yêu cầu quyền hoặc xét duyệt có trạng thái.
3. Người dùng **được phép nhưng hệ thống không hỗ trợ**: bổ sung năng lực hoặc capacity, điều chỉnh hợp đồng API.

Nếu tất cả được ghi chung là “developer chưa biết dùng”, nhóm platform có thể tăng tài liệu trong khi vấn đề thực nằm ở quyền hoặc lỗi engine.

## 6. Đo độ phức tạp bằng quan sát, phỏng vấn và dữ liệu sử dụng

Không có một phép đo duy nhất cho “phức tạp”. Đội platform cần kết hợp **sự kiện người dùng**, **hành vi thực tế** và **cảm nhận về nỗ lực**. Các nguồn có thể bổ sung hoặc mâu thuẫn nhau; sự mâu thuẫn thường giúp tìm phần công việc chưa được nhìn thấy.

### 6.1. Phỏng vấn một tình huống cụ thể

Đặt câu hỏi dựa trên **lần gần nhất người dùng làm công việc**, tránh chỉ hỏi “bạn có thấy khó không?”:

1. Khi bắt đầu, bạn muốn đạt kết quả gì và biết thế nào là hoàn thành?
2. Bạn phải hiểu những khái niệm/hệ thống nào mà trước đó chưa quen?
3. Có quyết định cấu hình nào bạn phải tra cứu hoặc hỏi người khác không?
4. Tài liệu nào bạn dùng? Điều gì khiến bạn nghi ngờ câu trả lời tìm được?
5. Bước nào bạn thực hiện lặp lại, copy từ nơi khác hoặc tự viết script?
6. Những lúc nào bạn phải chờ quyền, câu trả lời hoặc một hệ thống khác?
7. Khi gặp lỗi, bạn biết nên tự sửa hay liên hệ ai như thế nào?
8. Bạn có bỏ qua golden path để dùng cách riêng không? Tại sao?
9. Nếu lần sau làm lại, quyết định nào bạn muốn nền tảng chuẩn hóa giúp?
10. Có quyết định nào bạn **muốn tự kiểm soát** vì liên quan đến đặc tính dịch vụ?

Hai câu cuối quan trọng: nghiên cứu không chỉ tìm thứ để tự động hóa, mà còn xác định phần nào phải giữ **khả năng giải thích và kiểm soát** cho developer.

### 6.2. Quan sát tác vụ trong bối cảnh thực

Người nghiên cứu giao **mục tiêu công việc**, chẳng hạn “tạo API có kết nối database và chạy trên staging”, thay vì chỉ dẫn “mở trang X, bấm nút Y”. Trong lúc quan sát:

- Ghi thời điểm, bước, công cụ, trạng thái hệ thống và số lần chuyển ngữ cảnh.
- Ghi các thuật ngữ hoặc lựa chọn khiến người dùng dừng lại.
- Ghi tài liệu được mở, câu hỏi được đặt và lần trợ giúp từ người khác.
- Ghi lỗi, số lần retry, cách khắc phục, tác vụ bỏ dở hoặc chuyển sang script riêng.
- Đánh dấu các lần người điều phối giúp đỡ; không tính là “hoàn tất độc lập”.
- Sau khi kết thúc, hỏi vì sao người dùng chọn các cách mà khi quan sát chưa rõ.

Khi cần, yêu cầu người tham gia *nghĩ thành tiếng* (*think-aloud*). Tuy nhiên, việc vừa nói vừa làm có thể ảnh hưởng tốc độ; không dùng thời gian từ buổi think-aloud như số đo hiệu năng tự nhiên mà không ghi rõ điều kiện.

### 6.3. Telemetry để định lượng quy mô

Những sự kiện nền tảng có thể ghi để hỗ trợ phân tích:

| Sự kiện/trường | Tín hiệu độ phức tạp | Điều cần cẩn trọng |
| --- | --- | --- |
| Bắt đầu/kết thúc job theo **case_id** | Thời gian để đạt kết quả đầu cuối | Kết thúc phải có ý nghĩa dùng được |
| Lựa chọn template/profile | Người dùng gặp nhiều quyết định ở bước nào | Chọn lại có thể do đổi yêu cầu hợp lệ |
| Validation failed và **reason_code** | Lỗi dữ liệu, quyền, policy khó hiểu | Một lần API lỗi không đồng nhất một job thất bại |
| Số lần retry hoặc reopen | Rework và thiếu phản hồi | Phân biệt tự phục hồi hợp lệ với thử mò |
| Chuyển nhóm, trạng thái chờ | Phụ thuộc con người và hệ thống | Chờ có chủ ý do chính sách khác chờ vô ích |
| Lượt truy cập tài liệu/runbook từ context | Nơi người dùng tìm trợ giúp | Nhiều lượt xem không mặc nhiên là khó |
| Case cần hỗ trợ/ticket | Công việc chưa tự phục vụ trọn vẹn | Người bỏ cuộc có thể không tạo ticket |
| Golden path được chọn hoặc bỏ qua | Mức phù hợp và khả năng tiếp cận | So sánh theo nhóm **đủ điều kiện** |
| Hoàn tất với/không hỗ trợ | Mức tự chủ | Cần định nghĩa can thiệp thủ công nhất quán |

Một hợp đồng sự kiện **minh họa**:

~~~json
{
  "event_id": "evt-9021",
  "occurred_at": "2026-11-18T08:30:00Z",
  "case_id": "create-api-452",
  "event_type": "provisioning_blocked",
  "stage": "resource_provisioning",
  "state": "blocked",
  "reason_code": "MISSING_SERVICE_OWNER",
  "service_id": "inventory-api",
  "environment": "staging",
  "entry_channel": "cli",
  "workload_type": "http-api",
  "schema_version": 1
}
~~~

Đây không phải schema API có sẵn. Event ghi **lý do và ngữ cảnh đủ để chẩn đoán**, không ghi mật khẩu, token, secret, nội dung mã nguồn hoặc dữ liệu khách hàng. Một **case_id** có thể đi qua nhiều request và có nhiều **attempt_id** khi retry, vì vậy phải nối được cả hành trình.

### 6.4. Phép đo tự báo cáo về gánh nặng

Sau một tác vụ, có thể hỏi người dùng đánh giá trên thang 1–5, kèm mô tả từng mức:

| Câu hỏi | Mục đích |
| --- | --- |
| “Bạn cần ghi nhớ/tra cứu bao nhiêu quy ước ngoài nghiệp vụ?” | Gánh nặng kiến thức |
| “Bạn có biết bước tiếp theo và điều kiện hoàn tất không?” | Mức rõ ràng của hành trình |
| “Có bao nhiêu quyết định bạn không chắc vì sao cần đưa ra?” | Mức mơ hồ của lựa chọn |
| “Khi lỗi xảy ra, bạn có tự xác định cách xử lý không?” | Khả năng chẩn đoán và tự chủ |
| “Bạn cần người khác can thiệp đến mức nào?” | Phụ thuộc phối hợp |
| “Bạn tin cấu hình cuối cùng tuân thủ chuẩn đến mức nào?” | Mức tin tưởng và hiểu guardrail |

Có thể tham khảo phương pháp đánh giá workload như NASA-TLX khi cần đo chi tiết hơn, nhưng phải xác định phù hợp đối tượng và bối cảnh, thực hiện nhất quán, đồng thời không coi điểm tự báo cáo là sự thật duy nhất.

**Không đánh đồng thời gian với phức tạp nhận thức:** một pipeline 20 phút chạy tự động và có trạng thái rõ có thể ít gây gánh nặng hơn 10 phút người dùng phải đoán quyền và xử lý lỗi. Ngược lại, quá nhiều lựa chọn có thể khiến người dùng mất công dù thời gian thao tác không dài.

### 6.5. Tách khối lượng công việc khỏi lỗi kiến trúc

Khi phân tích thời gian, nên tách:

- **Active time:** thời gian người hoặc hệ thống thực sự thực hiện bước.
- **Waiting time:** thời gian bị chặn vì hàng đợi, phê duyệt hoặc phụ thuộc.
- **Rework time:** thời gian sửa hoặc làm lại do bước trước sai/không đủ.
- **Handoff latency:** thời gian giữa lúc bàn giao hợp lệ và lúc bên nhận bắt đầu xử lý.
- **End-to-end lead time:** thời gian trôi từ bắt đầu job tới kết thúc được xác minh.

Trong quy trình có nhiều nhánh song song, không cộng tất cả thời lượng con để suy ra lead time theo lịch; phải dựng timeline hoặc phân tích đường găng. Những metric này là **tín hiệu**, cần đọc cùng loại công việc, thời điểm, điều kiện hạ tầng và mức rủi ro.

## 7. Dùng thang điểm có mô tả rõ để đánh giá

Một thang đơn giản giúp nhiều nhóm trao đổi nhất quán hơn, nhưng **không thể biến cảm nhận thành số đo tuyệt đối**. Nên chấm từng chiều theo quan sát của một job và nhóm người dùng xác định, ghi bằng chứng và mức tin cậy.

### 7.1. Rubric 0–4 cho từng chiều

| Mức | Mô tả chung | Dấu hiệu thường gặp |
| ---: | --- | --- |
| **0 – Hầu như không gánh thêm** | Người dùng làm theo hợp đồng rõ và mặc định phù hợp | Không cần tìm đầu mối, biết ngay khi nào hoàn tất |
| **1 – Nhẹ** | Cần một ít giải thích/điều chỉnh thông thường | Tài liệu rõ, có một vài lựa chọn có hướng dẫn |
| **2 – Vừa** | Cần hiểu một số hệ thống hoặc phối hợp có quy định | Có bước thủ công và kiểm tra nhưng cách xử lý biết trước |
| **3 – Cao** | Cần tri thức chuyên gia, nhiều quyết định hoặc chuyển giao | Thường phải hỏi hỗ trợ, thử lại, dò nhiều nguồn |
| **4 – Rất cao** | Khó tự hoàn thành, phụ thuộc người đặc biệt hoặc lỗi khó phục hồi | Không có đường hỗ trợ rõ, phải dùng workaround hoặc thường bỏ dở |

Chấm riêng sáu chiều: **hiểu thông tin, quyết định/cấu hình, thao tác, phối hợp, chẩn đoán và vận hành/tuân thủ**. Giữ ghi chú bằng chứng để hai người đọc lại biết tại sao một chiều nhận mức 3 thay vì 2.

Không nên chấm dựa vào số lượng công nghệ một người biết. Một chuyên gia Kubernetes có thể hoàn thành task nhanh, nhưng điều đó không chứng minh golden path phù hợp người mới. Rubric đánh giá **gánh nặng do thiết kế quy trình trong bối cảnh một nhóm mục tiêu**, không xếp hạng khả năng cá nhân.

### 7.2. Ví dụ đánh giá một hành trình trước cải tiến

Giả sử nhóm quan sát một số developer lần đầu tạo API với database staging. Các điểm sau là **dữ liệu minh họa**, chưa phản ánh tổ chức thật:

| Chiều | Điểm 0–4 | Bằng chứng cần đối chiếu |
| --- | ---: | --- |
| Hiểu và tìm thông tin | 3 | Người dùng tìm nhiều tài liệu không thống nhất để chọn template |
| Quyết định và cấu hình | 3 | Tự chọn IAM, pipeline và secret pattern thiếu gợi ý |
| Thao tác và chuyển ngữ cảnh | 4 | Di chuyển qua wiki, git, ticket, chat, IaC và CI |
| Phối hợp và chờ đợi | 4 | Phải chuyển yêu cầu nhiều nhóm, chưa có trạng thái thống nhất |
| Chẩn đoán và phục hồi | 3 | Không biết lỗi do quyền hay provisioning, cần chuyên gia |
| Vận hành và tuân thủ | 2 | Có quy định nhưng phải tra cứu để biết đã cấu hình đúng |

Nếu các chiều cùng trọng số trong ví dụ, **điểm tổng bằng 19/24**, hoặc **trung bình khoảng 3,17/4**. Chỉ số này là một **cách hiển thị độ phức tạp trong cuộc thảo luận**, không phải phép đo chuẩn hóa chung của ngành; không nên dùng 3,17 để so sánh các tổ chức khác nhau hoặc làm mục tiêu KPI duy nhất.

### 7.3. Khi cần trọng số

Một nhóm có thể coi thời gian điều tra lỗi production quan trọng hơn độ khó chọn template. Khi đó có thể định nghĩa trọng số trước:

\[
S = \frac{\sum_{i=1}^{n} w_i s_i}{\sum_{i=1}^{n} w_i}
\]

Trong đó **sᵢ** là điểm từng chiều theo rubric và **wᵢ** là trọng số dương được các bên thống nhất. Chỉ tính cho các chiều đã đánh giá hợp lệ. Đi kèm bảng điểm phải có:

1. **Cohort và JTBD** cụ thể.
2. **Phân loại và bằng chứng** cho mỗi điểm.
3. **Nguồn/phương pháp đo** và giới hạn mẫu.
4. **Trọng số** và lý do lựa chọn, nếu có.
5. **Các điều kiện an toàn** mà một điểm thấp không được đánh đổi.

Không tùy tiện thay trọng số giữa trước và sau thay đổi, vì cải thiện điểm số có thể chỉ do thay công thức. Với số ít quan sát, báo **độ không chắc chắn và những trường hợp ngoại lệ** thay vì coi một chữ số thập phân là chính xác.

### 7.4. Ưu tiên những nơi vừa phức tạp vừa gây tác động lớn

Một bước khó nhưng rất hiếm có thể ít ảnh hưởng năng suất tổng thể hơn bước vừa khó vừa xảy ra hàng ngày. Để ưu tiên, cân nhắc:

- **Độ phức tạp hiện tại:** mức rubric và bằng chứng.
- **Tần suất/độ phủ:** bao nhiêu case và nhóm người dùng bị ảnh hưởng.
- **Hậu quả:** thời gian, bỏ dở, lỗi, công sức hỗ trợ, chi phí và rủi ro.
- **Khả năng giảm:** có thể chuẩn hóa, tự động hóa hoặc cải thiện phản hồi không?
- **Chi phí duy trì giải pháp:** platform cần gánh thêm gì khi hấp thụ độ phức tạp?
- **Điều kiện bắt buộc:** policy, bảo mật, tuân thủ và yêu cầu phục hồi.

Có thể dùng ma trận thấp/vừa/cao, hoặc chấm điểm để hỗ trợ workshop. Nhưng **không dùng điểm phức tạp để loại vấn đề an toàn nghiêm trọng** dù hiếm gặp, và không ưu tiên chỉ vì một yêu cầu được phàn nàn nhiều nhất.

## 8. Những phép đo giúp kiểm tra xem gánh nặng đã giảm chưa

Các phép đo nên phản ánh **công việc của người dùng**, không dừng ở mức có tính năng hay thao tác nhanh.

| Khía cạnh | Chỉ số gợi ý | Cách hiểu đúng |
| --- | --- | --- |
| Kết quả đầu cuối | **Task completion rate** | Số case đạt kết quả / số case đủ điều kiện theo cùng cửa sổ đo |
| Tự chủ | **Self-service completion rate** | Hoàn tất mà không cần can thiệp ngoài quy trình tiêu chuẩn |
| Thời gian | P50/P90 **time to usable result** | Từ bắt đầu đến service/database/deploy dùng được |
| Nhận thức | Tự báo cáo nỗ lực tìm hiểu và độ rõ bước tiếp theo | Kết hợp hành vi, không đọc điểm số đơn lẻ |
| Thao tác | Số chuyển ngữ cảnh, bước nhập trùng, thao tác thủ công | Loại trừ bước bảo vệ cần thiết và so sánh cùng workload |
| Phối hợp | Handoff/case, thời gian chờ xét duyệt, ticket/case | Phân biệt duyệt bắt buộc và chờ không cần thiết |
| Phục hồi | First-pass success, retry/reopen rate, thời gian đến hành động sửa | Không che lỗi bằng retry tự động không giới hạn |
| Vận hành | Tỷ lệ thiếu owner, policy violation, tài nguyên mồ côi | Rào chắn quan trọng khi tối ưu tốc độ |
| Độ tin cậy sản phẩm | Người dùng biết kết quả, lý do lỗi và cách hỗ trợ | Không xem HTTP Accepted là tác vụ hoàn tất |

**Ví dụ:** một thay đổi làm số lần nhập cấu hình giảm từ 18 xuống 5 nhưng tỷ lệ service thiếu cảnh báo tăng. Khi đó gánh nặng thao tác có thể giảm, song **trách nhiệm vận hành bị chuyển hoặc bỏ sót**; không được báo đây là thành công trọn vẹn.

### 8.1. Kiểm soát cách so sánh

So sánh trước/sau với cùng loại workload, môi trường, mức rủi ro, mức kinh nghiệm và định nghĩa điểm kết thúc. Tách các case đang mở, hủy và bỏ dở; không chỉ phân tích những case hoàn tất nhanh. Nếu có thay đổi đồng thời về capacity, chính sách hoặc đội hỗ trợ, ghi rõ để tránh quy toàn bộ biến động cho IDP.

Một golden path phục vụ HTTP API staging không nên bị đánh giá chỉ bằng tỷ lệ dùng trên toàn bộ workload dữ liệu, mobile, GPU hay production có ngoại lệ. Mẫu số adoption phải gồm những công việc **thực sự đủ điều kiện** sử dụng nó.

## 9. Ánh xạ độ phức tạp sang năng lực Internal Developer Platform

Sau khi xác định gánh nặng, câu hỏi tiếp theo không phải “thêm công cụ nào?” mà là **năng lực nền tảng nào có thể loại bỏ một quyết định hoặc thao tác không cần thiết mà vẫn giữ các điều kiện đúng đắn?**

| Gánh nặng đã xác minh | Năng lực/đổi mới khả thi | Mức trách nhiệm developer vẫn giữ |
| --- | --- | --- |
| Không biết service nào đang được hỗ trợ | **Service catalog** có metadata, owner, trạng thái hỗ trợ, runbook | Đảm bảo dịch vụ của mình có owner và thông tin chính xác |
| Phải chọn từ nhiều repo mẫu cũ | **Software template** chuẩn theo loại workload, có version | Chọn loại dịch vụ phù hợp nghiệp vụ, review mã được sinh |
| Tự ghép pipeline, logging, metrics | **Golden path** tạo service đến deploy và quan sát được | Viết test nghiệp vụ, kiểm chứng tính đúng của ứng dụng |
| Xin tài nguyên qua nhiều ticket | **Self-service API** dùng hợp đồng thống nhất và policy | Chọn loại tài nguyên, môi trường, nhu cầu dung lượng hợp lệ |
| Không biết quyền hoặc quota đúng | **Policy as code**, profile có giới hạn và quyền theo workload | Hiểu mục đích truy cập, chịu trách nhiệm với dữ liệu của mình |
| Không rõ trạng thái yêu cầu | Workflow có trạng thái, owner, timeout, hướng xử lý | Theo dõi kết quả và xử lý những yêu cầu thật sự đặc thù |
| Deploy lỗi khó đoán | Log có liên kết, thông báo lỗi hướng hành động, runbook | Phân tích lỗi ứng dụng và quyết định sửa/rollback |
| Nâng cấp/thu hồi tài nguyên bằng tay | Lifecycle automation và catalog inventory | Xác nhận tác động nghiệp vụ, dữ liệu cần giữ và mốc ngừng sử dụng |

Một tính năng chỉ tạo giá trị nếu làm **ít nhất một công việc rõ ràng dễ hoàn tất hơn**. Việc có catalog không tự động giảm phức tạp nếu thông tin lỗi thời; template không giúp nhiều nếu chỉ tạo repository mà các bước còn lại vẫn thủ công.

### 9.1. Golden path: giảm số quyết định mặc định

Golden path là một đường đi đã được hỗ trợ cho lớp công việc thường gặp, có:

1. **Điểm vào có thể khám phá:** ai nên dùng, hỗ trợ workload và môi trường nào.
2. **Mặc định an toàn:** CI, telemetry, owner, quyền, quota, cấu hình vận hành phù hợp.
3. **Hợp đồng đầu vào/đầu ra rõ:** người dùng cung cấp gì và nhận được kết quả gì.
4. **Đường xác minh:** biết khi nào service thực sự có thể chạy và được quan sát.
5. **Phản hồi khi lỗi:** lý do, cách sửa và người chịu trách nhiệm.
6. **Đường mở rộng hợp lệ:** nhóm có nhu cầu đặc thù không bị khóa trong mẫu không phù hợp.

Chẳng hạn thay vì yêu cầu developer chọn giữa năm pipeline, ba phương thức cấp quyền và bốn profile monitoring theo sở thích, golden path HTTP API có thể áp dụng bộ mặc định được hỗ trợ. Developer chỉ chọn thông số gắn với mục tiêu nghiệp vụ như loại workload, môi trường, nhu cầu dung lượng và phụ thuộc.

**Không dùng golden path như công cụ cưỡng ép mọi workload.** Khi đường chuẩn thiếu tính năng thiết yếu, người dùng phải có cách báo nhu cầu, xin ngoại lệ hoặc dùng giao diện nâng cao có kiểm soát. Nếu không, độ phức tạp chỉ dịch thành workaround khó quan sát.

### 9.2. Self-service API: giảm sự phụ thuộc giữa các đội

Một API được thiết kế cho công việc tiêu chuẩn nên:

- Nhận **định danh service/owner**, môi trường và profile tài nguyên có ý nghĩa.
- Kiểm tra **quyền, quota, policy và tính hợp lệ** trước khi cấp phát.
- Trả **mã yêu cầu và trạng thái** thay vì giả vờ rằng tác vụ dài đã hoàn tất tức thì.
- Cho phép theo dõi, retry an toàn, tra cứu kết quả và thu hồi khi thích hợp.
- Ghi **audit** và liên kết tài nguyên về catalog.
- Trả **lỗi có hướng xử lý**; phân biệt người dùng tự sửa được và lỗi hạ tầng.
- Đảm bảo trường hợp tiêu chuẩn đi được qua portal, CLI và automation trên cùng một hợp đồng.

Ví dụ hợp đồng minh họa cho một yêu cầu cấp database:

~~~http
POST /platform/v1/databases
Content-Type: application/json
Idempotency-Key: db-inventory-staging-001

{
  "service_id": "inventory-api",
  "environment": "staging",
  "profile": "small-standard"
}

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "request_id": "req-00481",
  "state": "accepted",
  "status_url": "/platform/v1/requests/req-00481"
}
~~~

Phản hồi **202 Accepted** chỉ chứng minh yêu cầu đã được nhận theo hợp đồng; khi nào database thực sự dùng được phải được xác minh qua trạng thái cuối và điều kiện kết nối. Các đường xử lý lỗi, kiểm soát quyền và phục hồi vẫn cần được xây dựng và vận hành bởi platform team.

### 9.3. Service catalog: giảm gánh nặng khám phá và điều tra

Catalog có giá trị khi người dùng tìm thấy **dịch vụ nào tồn tại, ai sở hữu, đang chạy ở đâu, cần liên hệ ai và tín hiệu vận hành nào đáng tin**. Muốn đạt điều đó cần:

- Nguồn dữ liệu chính thức cho owner, service identity, môi trường và liên kết.
- Quy trình cập nhật khi ownership hoặc vòng đời service thay đổi.
- Người chịu trách nhiệm về độ chính xác metadata.
- Tích hợp với CI/CD, observability và workflow hỗ trợ khi phù hợp.
- Phân quyền hiển thị thông tin theo chính sách nội bộ.

Nếu metadata không được duy trì, thêm một giao diện catalog chỉ khiến thông tin sai **dễ nhìn thấy hơn**, chưa chắc giảm công sức tìm đúng owner.

### 9.4. Policy/guardrail: giảm gánh nặng phải tự nhớ quy định

Đối với trường hợp chuẩn, nền tảng có thể kiểm tra policy tại lúc yêu cầu, tạo resource hoặc chạy CI. Cách làm này giảm việc developer tự nhớ từng điều kiện và giảm lỗi bị phát hiện muộn.

Nhưng guardrail phải có **giải thích**. Thông báo “policy denied” không đủ; nên nói rõ điều kiện nào không đạt, cách xử lý trong phạm vi được phép và nơi gửi ngoại lệ hợp lệ. Thông báo phải tránh tiết lộ bí mật hoặc thông tin mà người gửi không có quyền xem.

## 10. Chọn ranh giới trừu tượng hóa: ẩn cái gì, để lộ cái gì?

IDP thường tạo một lớp trừu tượng phía trên hệ thống hạ tầng và CI/CD. Trừu tượng tốt không đơn giản là giảm số tham số, mà là **đưa ra khái niệm đúng với công việc developer và giữ được khả năng hiểu kết quả khi cần**.

### 10.1. Phân biệt giao diện theo ý định và giao diện theo hạ tầng

| Giao diện yêu cầu | Người dùng cần biết | Phức tạp nền tảng có thể hấp thụ |
| --- | --- | --- |
| “Tạo HTTP API staging theo chuẩn” | Loại service, owner, thông số nghiệp vụ thiết yếu | Repository, pipeline, chuẩn observability, registration, policy mặc định |
| “Cho service này một database profile nhỏ” | Service, môi trường, quy mô dự kiến, yêu cầu dữ liệu | Engine provisioning, quyền kết nối, quota, secret reference, audit |
| “Triển khai phiên bản này có thể quay lui” | Bản phát hành, môi trường, tiêu chí kiểm tra | Pipeline, kiểm tra, ghi nhận version, hướng rollback, telemetry liên quan |
| “Tìm dịch vụ đang phát cảnh báo” | Tên hoặc tín hiệu nhận diện dịch vụ | Liên kết owner, dashboard, runbook, lịch sử thay đổi |

Giao diện theo **ý định** giúp giảm kiến thức nội bộ phải biết. Tuy nhiên, người dùng nâng cao có thể cần quyền truy cập thông tin triển khai, giới hạn capacity hoặc cấu hình được phép để debug và tối ưu. Không nên khóa hết khả năng quan sát dưới lớp trừu tượng.

### 10.2. Ba mức khả năng điều khiển

Một thiết kế hợp lý thường cung cấp:

1. **Đường mặc định:** đủ cho trường hợp thường, rất ít quyết định, policy được thực thi.
2. **Tùy chỉnh có kiểm soát:** những thông số có giá trị như profile dung lượng, mức SLA, cấu hình autoscaling trong giới hạn.
3. **Ngoại lệ minh bạch:** có owner, lý do, dấu vết phê duyệt và hướng quay lại chuẩn khi có thể.

Các mức không phải ba sản phẩm tách biệt. Chúng có thể chia sẻ service catalog, API và hệ thống trạng thái; UI/CLI cung cấp cách tương tác phù hợp nhóm người dùng.

### 10.3. “Đơn giản” nhưng không được làm hệ thống khó đoán

Các dấu hiệu trừu tượng hóa quá mức:

- Nút deploy trả thành công nhưng không cho biết bản nào được deploy và đã xác minh chưa.
- Công cụ tạo tài nguyên nhưng người dùng không biết profile ảnh hưởng quota hoặc chi phí.
- Một workflow che hết lỗi nội bộ, khiến chỉ platform engineer mới sửa được.
- Template tự động cấp quyền rộng nhưng không thể truy vết owner hoặc lý do.
- Đường chuẩn không có escape hatch và làm người dùng đặc thù tự xây lối ngoài hệ thống.

Vì vậy cần đo cả **khả năng hoàn tất** và **khả năng giải thích, khôi phục, audit** sau khi cải tiến. Gỡ bỏ màn hình cấu hình có thể giảm nỗ lực lần đầu nhưng tăng khó khăn khi nâng cấp hoặc sự cố.

## 11. Ví dụ trước và sau: cấp tài nguyên staging

Đây là **tình huống giả định để minh họa phương pháp**, không phải kết quả thực nghiệm của một tổ chức.

### 11.1. Hành trình trước khi cải tiến

Developer cần database staging cho service mới:

| Bước | Trải nghiệm hiện tại | Phức tạp được quan sát |
| --- | --- | --- |
| Tìm cách xin tài nguyên | Tìm wiki, hỏi đội khác về form đúng | Phải biết nguồn thông tin không rõ owner |
| Điền yêu cầu | Tự điền nhiều tên cluster, network, service account | Quyết định hạ tầng ngoài nghiệp vụ |
| Kiểm tra quyền | Ticket bị trả lại vì service chưa có owner đăng ký | Thiếu validation sớm và dữ liệu liên thông |
| Chờ xử lý | Không biết ticket đang ở security hay platform | Handoff và trạng thái mơ hồ |
| Nhận tài nguyên | Có thông tin cấp phát nhưng kết nối từ workload lỗi | Đầu ra kỹ thuật chưa tương đương kết quả dùng được |
| Khắc phục | Dò log rồi nhắn một người quen để hỏi | Thiếu đường chẩn đoán, owner và runbook |

**Phát biểu nhu cầu:** khi triển khai chức năng cần lưu dữ liệu ở staging, developer muốn có database theo quota và policy để thử kết nối và phát triển mà không phải tự hiểu chi tiết cấp phát và phối hợp thủ công.

### 11.2. Thử nghiệm thay đổi

Đội platform có thể thử:

1. Một **profile chuẩn** cho database staging với thông số tối thiểu và giới hạn rõ ràng.
2. **Service catalog** cung cấp service ID và owner đáng tin, được đồng bộ vào yêu cầu.
3. **Self-service API** kiểm tra quyền/quota trước, tự động cấp phát trường hợp hợp lệ.
4. Một **workflow trạng thái** hiển thị chờ, cần bổ sung, cấp phát, xác minh, lỗi và cách xử lý.
5. **Policy as code và audit** để giữ kiểm soát; lộ trình ngoại lệ cho yêu cầu ngoài chuẩn.
6. **Kiểm tra kết nối cuối** từ môi trường phù hợp, kèm thông tin quan sát tài nguyên.

Nếu cấp phát thực tế bị giới hạn bởi capacity, đội platform phải xử lý năng lực hoặc cơ chế lập lịch; thêm giao diện không làm thời gian chờ biến mất. Cần nhận diện **nguyên nhân** trước khi chọn phạm vi can thiệp.

### 11.3. So sánh kết quả mong đợi

| Chiều | Trước | Sau khi cải tiến cần kiểm chứng |
| --- | --- | --- |
| Kiến thức | Tự hiểu cluster, IAM và đường cấp phát | Chỉ chọn service, môi trường, profile; có hướng dẫn giới hạn |
| Thao tác | Copy dữ liệu qua nhiều form/kênh | Một hợp đồng tự phục vụ, tái sử dụng metadata |
| Phối hợp | Hỏi đúng nhóm và đợi không rõ trạng thái | Trường hợp tiêu chuẩn tự động; ngoại lệ có owner/trạng thái |
| Chẩn đoán | Lỗi kết nối khó phân loại | Mã lỗi và gợi ý rõ, có liên kết dấu vết |
| Hoàn tất | Ticket đóng dù ứng dụng chưa dùng được | Chỉ hoàn tất sau khi đầu ra thỏa điều kiện đã xác minh |
| An toàn | Phụ thuộc người kiểm tra thủ công | Policy/identity/quota/audit áp dụng nhất quán |

Đây là **giả thuyết thiết kế**, không phải số liệu chứng minh đã cải thiện. Đo thử nghiệm trên một cohort staging đủ điều kiện, gồm cả người dùng mới và người có kinh nghiệm, theo cùng định nghĩa thành công và giới hạn rủi ro.

### 11.4. Một profile thể hiện lựa chọn có ý nghĩa

Ví dụ cấu trúc **minh họa**, không phải định dạng chính thức của nền tảng:

~~~yaml
request:
  service_id: inventory-api
  environment: staging
  resource_type: managed-postgres
  profile: small-standard
  needs:
    backup_policy: standard-staging
    data_classification: internal
expectations:
  - "Yêu cầu được xác nhận quyền và quota"
  - "Resource gắn owner trong service catalog"
  - "Thông báo trạng thái và kết quả xác minh kết nối"
  - "Có hướng dẫn lỗi, kiểm soát thu hồi và audit"
~~~

Những cấu hình bảo vệ không bị bỏ qua. Điểm thay đổi là developer mô tả **mục tiêu và giới hạn có ý nghĩa**, còn hệ thống áp dụng cách thực thi chuẩn, có khả năng giải thích và quan sát.

## 12. Nhận diện việc chuyển phức tạp từ developer sang đội khác

Platform engineering thường **hấp thụ phức tạp chung** để nhiều đội không phải giải cùng một vấn đề. Điều này có thể tạo giá trị lớn; nhưng nếu gánh nặng chỉ chuyển sang công việc thủ công của platform/SRE/security thì tổng thể tổ chức chưa chắc tốt hơn.

### 12.1. Ma trận trách nhiệm theo vòng đời

| Việc | Developer/service team | Platform team | SRE/security và các nhóm liên quan |
| --- | --- | --- | --- |
| Chọn workload và yêu cầu nghiệp vụ | Quyết định và kiểm chứng | Cung cấp các profile được hỗ trợ | Tư vấn rủi ro/kịch bản đặc biệt |
| Tạo service | Chọn template và sở hữu mã ứng dụng | Duy trì template, API, đường triển khai | Xác định chuẩn vận hành và kiểm soát |
| Cấp tài nguyên | Nêu nhu cầu và sử dụng đúng phạm vi | Cung cấp tự phục vụ, theo dõi cấp phát, quản lý lifecycle | Định nghĩa policy/quota, phương án phục hồi |
| Triển khai | Quyết định bản release, kiểm chứng hành vi app | Cung cấp pipeline, quyền, telemetry và khả năng rollback | Quy định điều kiện phát hành khi cần |
| Khi lỗi | Điều tra phần ứng dụng, xác định tác động nghiệp vụ | Sở hữu lỗi nền tảng và cung cấp dấu vết | Phối hợp sự cố theo ranh giới đã thống nhất |
| Nâng cấp/ngừng dịch vụ | Đánh giá tác động và yêu cầu lưu dữ liệu | Cung cấp workflow nâng cấp/thu hồi | Giám sát rủi ro và tuân thủ trong vòng đời |

Ma trận này là **ví dụ phân công trách nhiệm**, cần tùy chỉnh theo mô hình tổ chức và hợp đồng dịch vụ thật. Nếu thiếu người chịu trách nhiệm rõ ràng, một golden path có thể giúp khởi tạo nhanh nhưng khiến việc xử lý sự cố trở nên phức tạp hơn.

### 12.2. Ba kiểu chuyển gánh nặng dễ bị che khuất

**Chuyển thành hỗ trợ thủ công:** portal tự tạo ticket và báo “yêu cầu đã gửi”; người dùng thấy ít bước nhưng platform engineer vẫn phải xử lý từng lần. Cần đo **ticket/case, thời gian vận hành thủ công và thời gian đến kết quả dùng được**.

**Chuyển sang vận hành dài hạn:** template sinh rất nhiều service nhưng không có owner, dashboard, cập nhật version hay quy trình thu hồi. Thời gian khởi tạo giảm, nhưng sự cố và chi phí tài nguyên tăng. Cần đo **chất lượng metadata, mức tuân thủ, tài nguyên mồ côi và khối lượng hỗ trợ vòng đời**.

**Chuyển thành rủi ro khó nhìn thấy:** giảm bước phê duyệt mà không thay bằng kiểm tra policy phù hợp. Luồng nhanh hơn, nhưng cấp sai quyền hoặc vượt quota. Cần kiểm tra **quyền tối thiểu, policy violation, audit và khả năng thu hồi**.

### 12.3. Tính đến chi phí nền tảng phải gánh

Để chọn giải pháp, có thể ước lượng:

\[
\text{Giá trị ròng} \approx
\text{công sức các đội sử dụng tiết kiệm được}
-
\text{công sức xây dựng và vận hành thêm}
-
\text{chi phí/rủi ro còn lại}
\]

Đây là **khung tư duy**, không phải công thức tài chính định lượng chuẩn. Khó khăn nhận thức, rủi ro an toàn và công sức phục hồi không luôn quy đổi chính xác ra giờ công; khi so sánh, hãy công bố giả định và dùng cả chỉ số định lượng lẫn định tính.

## 13. Một quy trình đánh giá và ưu tiên thực tế

Đội platform có thể thực hiện một vòng đánh giá độ phức tạp cho **một JTBD cụ thể**:

1. **Chọn công việc và cohort:** ví dụ developer mới tạo HTTP API staging qua golden path.
2. **Định nghĩa bắt đầu/kết thúc:** từ lúc có nhu cầu tạo service đến deploy và observability được xác minh.
3. **Khảo sát hiện trạng:** phỏng vấn theo sự kiện, quan sát một số tác vụ và trích dữ liệu ticket/API/pipeline phù hợp.
4. **Dựng bản đồ quyết định:** ghi người dùng phải hiểu gì, chọn gì, chuyển qua công cụ nào, nhờ ai và phải làm gì khi lỗi.
5. **Chấm rubric có bằng chứng:** sáu chiều, mức 0–4, ghi nguồn và mức tin cậy; không giả vờ chính xác khi mẫu nhỏ.
6. **Phân loại phức tạp:** phần vốn có của nghiệp vụ, kiểm soát bắt buộc và phần do thiết kế/quy trình chưa tốt.
7. **Tìm nguyên nhân:** đối chiếu event, lỗi, tài liệu, quyền và các lần bàn giao; không quy lỗi cho năng lực cá nhân.
8. **Đề xuất nhiều phương án:** sửa tài liệu, chuẩn hóa dữ liệu, mở rộng template/API, bổ sung workflow, thay công cụ nếu có cơ sở.
9. **Thử nhỏ và đo:** baseline, kết quả đầu cuối, phức tạp theo rubric, số lần cần trợ giúp và guardrail.
10. **Quyết định tiếp tục:** mở rộng, điều chỉnh, giữ lộ trình ngoại lệ hoặc dừng phương án; thông báo bằng chứng cho người dùng.

### 13.1. Cách viết một cơ hội sản phẩm

Mẫu minh họa:

~~~yaml
opportunity_id: reduce-staging-db-provisioning-complexity
user_segment: "Developer sở hữu service staging"
job: "Có database kết nối được, đúng quota và policy"
observed_complexity:
  cognitive: "Phải tự xác định IAM và network option"
  coordination: "Nhiều lượt trả ticket vì thiếu owner"
  recovery: "Lỗi kết nối thiếu nguyên nhân rõ"
evidence_to_verify:
  - "Quan sát hành trình cấp database"
  - "Ticket bị trả lại và reason_code"
  - "Thời gian từ bắt đầu đến kết nối được xác minh"
desired_outcome:
  - "Hoàn tất tự phục vụ với ít quyết định ngoài nghiệp vụ"
  - "Lỗi được chẩn đoán và xử lý theo trách nhiệm rõ"
guardrails:
  - "Policy và quota luôn được kiểm tra"
  - "Tài nguyên có owner và audit"
  - "Không tăng resource orphan hoặc cấp sai quyền"
candidate_experiments:
  - "Profile staging chuẩn cùng validation"
  - "Self-service API và trạng thái có hướng sửa"
solution_decision: "Chưa lựa chọn; cần thử nghiệm"
~~~

Không dùng mẫu này làm schema công cụ production khi chưa xác nhận hợp đồng nội bộ. Mục đích của nó là giữ chuỗi liên kết **bằng chứng → nhu cầu → cơ hội → giải pháp → phép đo**.

### 13.2. Điều kiện nghiệm thu sau cải tiến

Với bài toán cấp database staging, tiêu chí có thể là:

- Developer thuộc nhóm mục tiêu có thể gửi yêu cầu bằng các thông tin họ hiểu và được phép quyết định.
- Không phải tự chọn chi tiết IAM/network/quy trình cấp phát khi nằm trong profile tiêu chuẩn.
- Khi bị chặn, trạng thái chỉ rõ nguyên nhân và bước tiếp theo trong phạm vi quyền của họ.
- Khi tài nguyên báo hoàn tất, ứng dụng có thể xác minh kết nối và biết nơi xem tín hiệu vận hành.
- Policy, quota, audit và owner vẫn đúng; khi có ngoại lệ có người chịu trách nhiệm và dấu vết.
- Trên cùng cohort, thời gian đến kết quả, số lần cần trợ giúp và điểm rubric ở các chiều mục tiêu cải thiện.

Một tính năng “tạo được resource” nhưng chưa đạt các điều kiện này có thể mới hoàn tất **một phần công việc**, chưa giảm được phức tạp đầu cuối.

## 14. Sai lầm thường gặp khi đánh giá độ phức tạp

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ đếm click hoặc số màn hình | Che thời gian chờ, rủi ro và khó khăn khi lỗi | Đo cả quyết định, phụ thuộc và hoàn tất đầu cuối |
| Đánh giá bởi platform engineer rất quen hệ thống | Đánh giá thấp rào cản người mới | Quan sát nhóm mục tiêu với quyền thật và kinh nghiệm khác nhau |
| Đồng nhất “ít tùy chọn” với “đơn giản” | Ẩn quyết định quan trọng và gây bất ngờ | Mặc định an toàn, cho phép tùy chỉnh có giải thích |
| Tự động hóa bước duyệt mà bỏ policy | Giảm thời gian nhưng tăng rủi ro | Thực thi quyền/quota/audit bằng guardrail phù hợp |
| Xem chạy pipeline thành công là job hoàn tất | Developer vẫn phải dò endpoint hoặc quyền kết nối | Xác minh kết quả dùng được theo JTBD |
| Chỉ khảo sát đường đi thành công | Bỏ qua phần khó nhất là lỗi và phục hồi | Lấy mẫu retry, failure, abandon và ngoại lệ |
| Dùng một điểm rubric để xếp hạng con người | Gây phản ứng phòng thủ và sai mục đích | Chấm gánh nặng của hệ thống công việc theo cohort |
| Tối ưu lúc tạo, bỏ quên vòng đời | Tăng nợ vận hành và resource orphan | Xem vận hành, nâng cấp, điều tra và ngừng service |
| Dồn việc thủ công sang platform/SRE | Giá trị tổng thể không tăng | Đo tải hỗ trợ và trách nhiệm của các bên |
| Thêm portal để che dữ liệu sai | Người dùng truy cập thông tin lỗi thời nhanh hơn | Sửa nguồn metadata và cơ chế sở hữu |
| Dùng thang điểm không mô tả | Điểm 3 của người này khác điểm 3 người khác | Rubric có tiêu chí, bằng chứng và đánh giá chéo |
| So sánh workload khác nhau | Kết luận nhầm về cải thiện | Phân tích cùng cohort, môi trường, policy và loại job |
| Chỉ đo tốc độ | Tự phục vụ nhanh nhưng không đáng tin | Đo completion, lỗi, confidence và guardrail cùng nhau |

**Một bẫy đặc biệt:** cố loại bỏ mọi chi tiết kỹ thuật khỏi giao diện. Developer đôi khi cần xem tài nguyên thực, trạng thái pipeline, chính sách đang áp và đường debug. Trừu tượng hóa nên **giảm kiến thức phải có trước khi làm**, đồng thời cho phép tìm hiểu chi tiết khi quyết định hoặc sự cố đòi hỏi.

## 15. Bài tập: đánh giá độ phức tạp của một golden path

**Tình huống giả định:** tổ chức có lộ trình tạo HTTP API staging. Một nhóm cho rằng lộ trình đã đơn giản vì form chỉ có năm trường. Một nhóm khác vẫn than phiền phải hỏi hỗ trợ khi thêm database và xử lý lỗi deploy.

### 15.1. Nhiệm vụ

1. Viết JTBD cho một developer lần đầu tạo HTTP API cần database trên staging.
2. Định nghĩa **kết thúc đã xác minh**: service chạy được, database kết nối, owner và telemetry hợp lệ.
3. Liệt kê tất cả bước từ lựa chọn template đến xác minh service, bao gồm ticket, chat, quyền, CI/CD và ngoại lệ.
4. Với mỗi bước, ghi **quyết định**, **kiến thức cần biết**, **công cụ**, **người phụ thuộc**, **loại lỗi** và **điều kiện hoàn tất**.
5. Chọn một số case thật có đủ biến thể thành công, lỗi, người mới và người có kinh nghiệm; quan sát/phỏng vấn theo quyền được cấp.
6. Chấm sáu chiều bằng rubric 0–4, nêu bằng chứng và độ không chắc chắn; không chấm người tham gia.
7. Phân loại mỗi trở ngại thành phức tạp cần thiết hay có thể giảm.
8. Đề xuất **hai cải tiến** khác bản chất, ví dụ cập nhật template/validation và tạo API tự phục vụ có trạng thái.
9. Đặt baseline, outcome, chỉ số hỗ trợ và policy guardrail; xác định cách so sánh sau pilot.
10. Nêu đường ngoại lệ và trách nhiệm vận hành nếu trường hợp không phù hợp golden path.

### 15.2. Bảng làm bài

| Bước | Quyết định developer tự làm | Kiến thức/công cụ cần biết | Điểm đau có bằng chứng | Loại phức tạp | Cải tiến có thể thử |
| --- | --- | --- | --- | --- | --- |
| Chọn template | ... | ... | ... | ... | ... |
| Đăng ký owner | ... | ... | ... | ... | ... |
| Xin database | ... | ... | ... | ... | ... |
| Deploy staging | ... | ... | ... | ... | ... |
| Kiểm thử kết nối | ... | ... | ... | ... | ... |
| Điều tra lỗi | ... | ... | ... | ... | ... |

Các dấu ba chấm là ô cần điền khi nghiên cứu thực tế, **không phải số liệu đã thu thập**.

### 15.3. Câu hỏi thảo luận

1. Nếu một pipeline chạy lâu nhưng hoàn toàn tự động và trạng thái rõ, nó có gây cùng loại phức tạp như phải tự cấu hình IAM không?
2. Vì sao các bước cần thiết cho policy không nên bị coi là “lãng phí” chỉ vì chúng làm thời gian dài hơn?
3. Nếu thời gian tạo repository giảm nhưng thời gian đến deploy được xác minh không giảm, nên điều tra ở đâu?
4. Làm sao biết có thêm portal thực sự giảm gánh nặng nhận thức, thay vì chỉ chuyển cùng quyết định sang form mới?
5. Vì sao phải xem lỗi, retry và thời điểm cần hỗ trợ khi đánh giá self-service?
6. Một API che chi tiết provisioning nhưng không cho biết tài nguyên đã tồn tại sau timeout có phải trừu tượng hóa tốt không?
7. Nên đo gì để biết platform team đã hấp thụ phức tạp bằng tự động hóa, chứ không nhận thêm ticket thủ công?
8. Nhóm nào nên có quyền yêu cầu ngoại lệ và thông tin nào cần được lưu để vận hành an toàn?

## 16. Checklist để đánh giá xong một công việc

- [ ] Nêu rõ **JTBD, nhóm người dùng và bối cảnh** thay vì đánh giá toàn bộ IDP bằng cảm nhận.
- [ ] Định nghĩa **điểm bắt đầu và kết thúc** theo kết quả thật sự dùng được.
- [ ] Đã quan sát cả **đường thành công, lỗi, retry, bỏ dở và ngoại lệ** phù hợp.
- [ ] Có bản đồ các **bước, quyết định, kiến thức, công cụ, bàn giao và người chịu trách nhiệm**.
- [ ] Phân biệt **phức tạp nghiệp vụ, kiểm soát cần thiết và phức tạp phát sinh**.
- [ ] Đã kiểm tra khó khăn do **thiếu hiểu biết, thiếu quyền hay thiếu năng lực nền tảng**.
- [ ] Các chiều độ phức tạp có **rubric, bằng chứng và mức tin cậy**, không dùng để chấm năng lực con người.
- [ ] Có telemetry hoặc dữ liệu hỗ trợ về **lead time, lỗi, retry, handoff và completion** theo case.
- [ ] Có phân tích nhóm người dùng mới/quen, workload, môi trường và policy khác nhau.
- [ ] Năng lực cải tiến được chọn từ **nhu cầu đã xác minh**, không xuất phát chỉ từ tên công cụ.
- [ ] Phương án có **đường mặc định, cấu hình hợp lệ và ngoại lệ có kiểm soát**.
- [ ] Kiểm tra tác động đến **platform, SRE, security, chi phí và vận hành dài hạn**.
- [ ] Phép thử có **baseline, outcome và guardrail** về quyền, quota, audit và owner.
- [ ] Kết quả được đọc cùng giới hạn dữ liệu, cập nhật backlog và phản hồi cho người dùng.

Với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, đánh giá độ phức tạp giúp đội platform xác định **phần công việc nào developer đang phải tự gánh mà tổ chức có thể chuẩn hóa hoặc tự động hóa dùng chung**. Service catalog, template, self-service API, golden path và chính sách bảo vệ có giá trị khi người dùng **ít phải đoán, ít phải phối hợp ngoài luồng, biết cách phục hồi khi lỗi và hoàn thành công việc có thể xác minh**. Sự đơn giản bền vững không làm mất trách nhiệm kỹ thuật và kiểm soát an toàn; nó làm cho các trách nhiệm đó **rõ ràng, nhất quán và dễ thực hiện hơn**.
