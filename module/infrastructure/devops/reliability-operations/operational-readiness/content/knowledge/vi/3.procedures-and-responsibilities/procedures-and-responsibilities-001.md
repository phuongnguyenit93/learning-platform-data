# Phân công trách nhiệm giữa phát triển, vận hành, nền tảng, bảo mật và sản phẩm

Một dịch vụ có thể có mã nguồn tốt, hạ tầng đủ năng lực và nhiều dashboard nhưng vẫn chưa sẵn sàng production nếu không ai biết mình phải quyết định điều gì khi có rủi ro hoặc sự cố. Đội phát triển cho rằng đội vận hành sẽ theo dõi; đội vận hành nghĩ đội nền tảng chịu trách nhiệm cảnh báo; đội nền tảng chờ đội phát triển xác định ngưỡng; còn đội sản phẩm chỉ biết ngày phát hành đã được chốt. Khi trách nhiệm không rõ, các khoảng trống thường chỉ lộ ra lúc dịch vụ gặp vấn đề.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, phân công trách nhiệm là một phần của năng lực sẵn sàng vận hành. Quyền sở hữu dịch vụ, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố đều cần người chịu trách nhiệm, người thực hiện và cách phối hợp cụ thể. Mục tiêu là giúp các đội cùng đưa dịch vụ vào production, tiếp nhận vận hành và cải thiện độ tin cậy mà không để quyết định quan trọng bị bỏ ngỏ.

## 1. Vì sao cần phân định trách nhiệm rõ ràng

Vận hành dịch vụ là công việc xuyên suốt nhiều đội. Phát triển hiểu hành vi ứng dụng và thay đổi mã nguồn; vận hành hiểu môi trường production và quy trình trực; nền tảng quản lý các năng lực dùng chung; bảo mật xác định yêu cầu và rủi ro an ninh; sản phẩm hiểu mục tiêu kinh doanh và tác động đến khách hàng. Mỗi góc nhìn cần thiết, nhưng không đội nào có đủ thông tin để tự quyết định mọi việc.

Khi trách nhiệm không được xác định, tổ chức thường gặp các vấn đề sau:

- Không có một người chịu trách nhiệm cuối cùng cho chất lượng vận hành của dịch vụ.
- Tiêu chí SLO được thống nhất nhưng không có đội sở hữu phép đo, dashboard hoặc hành động khi SLO suy giảm.
- Cảnh báo được cấu hình nhưng không gắn với lịch trực hoặc không có người nhận xử lý.
- Runbook mô tả thao tác mà đội trực không có quyền thực hiện hoặc không biết khi nào phải chuyển cấp.
- Thay đổi kiến trúc, quota hoặc nhà cung cấp được phê duyệt mà chưa đánh giá ảnh hưởng đến năng lực và phương án phục hồi.
- Rủi ro bảo mật được phát hiện nhưng không rõ ai sửa, ai đánh giá tác động và ai có thẩm quyền chấp nhận rủi ro còn lại.
- Đội sản phẩm chốt lịch phát hành trong khi các điều kiện vận hành trọng yếu chưa được xác nhận.

Phân công tốt giúp trả lời bốn câu hỏi cho mỗi hoạt động quan trọng: ai chịu trách nhiệm cuối cùng, ai trực tiếp thực hiện, ai cần được tham vấn và ai cần được thông báo. Câu trả lời phải gắn với đầu ra có thể kiểm tra, chẳng hạn một dashboard đã được xác minh, một kết quả kiểm thử tải, một runbook đã diễn tập hoặc một quyết định chấp nhận rủi ro có thời hạn.

## 2. Các vai trò chính trong vòng đời dịch vụ

Tên đội và ranh giới tổ chức có thể khác nhau giữa các công ty. Một tổ chức có thể có SRE, Cloud Engineering, DevSecOps hoặc một đội sản phẩm kỹ thuật riêng. Dù tên gọi khác nhau, cần phân biệt rõ trách nhiệm theo năng lực và quyết định mà mỗi vai trò nắm giữ.

### 2.1. Đội phát triển (Development)

Đội phát triển chịu trách nhiệm về hành vi của ứng dụng mà mình xây dựng và các thay đổi đối với ứng dụng đó. Phạm vi thường bao gồm:

- Thiết kế và triển khai chức năng, xử lý lỗi, tính tương thích và các hành vi khi phụ thuộc bị chậm hoặc không khả dụng.
- Viết kiểm thử phù hợp, kiểm tra migration dữ liệu và đánh giá tác động của thay đổi mã nguồn hoặc cấu hình ứng dụng.
- Bổ sung instrumentation để đo các luồng nghiệp vụ, phát ra log và trace đủ thông tin cho việc điều tra.
- Phối hợp xác định SLI/SLO ở cấp ứng dụng, ngưỡng lỗi, độ trễ và các hành vi suy giảm có kiểm soát.
- Đánh giá năng lực ứng dụng, connection pool, retry, timeout, cache, hàng đợi và giới hạn xử lý.
- Chuẩn bị hướng dẫn triển khai, rollback hoặc roll-forward; viết phần runbook liên quan đến ứng dụng.
- Tham gia trực hoặc hỗ trợ theo mô hình đã thống nhất; chẩn đoán và sửa lỗi ứng dụng khi có sự cố.

Đội phát triển không thể chuyển toàn bộ trách nhiệm vận hành cho đội trực sau khi merge mã nguồn. Người xây dựng ứng dụng cần cung cấp kiến thức, công cụ và hỗ trợ kỹ thuật để dịch vụ có thể được vận hành. Nếu tổ chức áp dụng mô hình “you build it, you run it”, mức tham gia trực tiếp của đội phát triển sẽ cao hơn; dù vậy, mô hình này vẫn cần phối hợp với các đội vận hành, nền tảng và bảo mật.

### 2.2. Đội vận hành (Operations)

Đội vận hành chịu trách nhiệm về khả năng tiếp nhận, theo dõi và điều phối hoạt động production theo mô hình hỗ trợ đã thống nhất. Vai trò này thường bao gồm:

- Quản lý quy trình trực, tiếp nhận cảnh báo, phân loại mức độ nghiêm trọng và chuyển cấp.
- Theo dõi sức khỏe dịch vụ, SLI/SLO, dashboard, xu hướng lỗi và các tín hiệu có thể ảnh hưởng đến người dùng.
- Xây dựng hoặc phối hợp xây dựng runbook, quy trình thay đổi, kế hoạch bảo trì và phương án khôi phục.
- Điều phối sự cố production, duy trì timeline, tập hợp đúng chuyên gia và cập nhật trạng thái vận hành.
- Xác nhận đội trực có quyền truy cập, kênh liên lạc và thông tin cần thiết để xử lý tình huống.
- Tổ chức Operational Readiness Review (ORR), kiểm tra bằng chứng và xác nhận các điều kiện tiếp nhận vận hành.
- Theo dõi các hành động sau sự cố, các ngoại lệ readiness và thời hạn xử lý.

Đội vận hành không nên bị coi là người sở hữu mọi lỗi production. Khi lỗi nằm trong logic ứng dụng, đội phát triển phải tham gia chẩn đoán và sửa chữa; khi lỗi nằm ở hạ tầng dùng chung, đội nền tảng cần chịu trách nhiệm kỹ thuật. Đội vận hành thường điều phối phản ứng và bảo đảm sự cố được xử lý theo quy trình.

### 2.3. Đội nền tảng (Platform)

Đội nền tảng cung cấp và vận hành các năng lực dùng chung mà nhiều dịch vụ phụ thuộc. Tùy tổ chức, phạm vi có thể gồm:

- Hạ tầng tính toán, container, cluster, mạng, lưu trữ, DNS và cân bằng tải.
- Nền tảng CI/CD, registry, cơ chế triển khai, quản lý cấu hình và các mẫu triển khai tiêu chuẩn.
- Nền tảng quan sát như metrics, logs, traces, dashboard, alert routing và lưu trữ telemetry.
- Quản lý quota, giới hạn tài nguyên, autoscaling, khả năng mở rộng và độ sẵn sàng của nền tảng.
- Các năng lực dùng chung về backup, khôi phục, secret management hoặc identity integration theo ranh giới đã thống nhất.
- Guardrail, mẫu cấu hình, tự động hóa và tài liệu giúp đội dịch vụ sử dụng nền tảng an toàn.

Đội nền tảng phải công bố ranh giới hỗ trợ, giới hạn dịch vụ, quy trình yêu cầu thay đổi và kênh xử lý sự cố nền tảng. Đội phát triển vẫn chịu trách nhiệm về cách ứng dụng sử dụng tài nguyên; đội vận hành vẫn chịu trách nhiệm điều phối dịch vụ production. Việc một dịch vụ chạy trên Kubernetes hoặc cloud không có nghĩa đội nền tảng tự động sở hữu mọi cấu hình và mọi sự cố của dịch vụ đó.

### 2.4. Đội bảo mật (Security)

Đội bảo mật giúp tổ chức xác định, đánh giá và kiểm soát rủi ro an ninh trong thiết kế và vận hành. Trách nhiệm thường bao gồm:

- Xác định chính sách, tiêu chuẩn bảo mật, yêu cầu tuân thủ và tiêu chí kiểm soát áp dụng cho dịch vụ.
- Hỗ trợ threat modeling, phân loại dữ liệu, đánh giá bề mặt tấn công và rủi ro từ phụ thuộc bên ngoài.
- Hướng dẫn quản lý danh tính, quyền tối thiểu, secret, mã hóa, audit log và bảo vệ dữ liệu.
- Xây dựng hoặc điều phối quy trình phát hiện, phân loại và xử lý sự cố an ninh.
- Đánh giá lỗ hổng, kết quả quét, ngoại lệ bảo mật và biện pháp giảm thiểu.
- Tham vấn về yêu cầu bảo mật trong ORR và xác nhận các kiểm soát thuộc phạm vi chuyên môn của mình.

Bảo mật không thể là đội duy nhất chịu trách nhiệm bảo vệ hệ thống. Đội phát triển phải sửa lỗ hổng trong mã nguồn; đội nền tảng phải bảo vệ hạ tầng và nền tảng; đội vận hành phải kiểm soát quyền truy cập production và xử lý cảnh báo; đội sản phẩm hoặc chủ sở hữu rủi ro phải tham gia quyết định khi một rủi ro kinh doanh còn tồn tại. Security đưa ra đánh giá chuyên môn và khuyến nghị; thẩm quyền chấp nhận rủi ro phải được quy định rõ trong tổ chức.

### 2.5. Đội sản phẩm (Product)

Đội sản phẩm chịu trách nhiệm về mục tiêu, giá trị và tác động kinh doanh của dịch vụ. Vai trò này thường gồm:

- Xác định người dùng, hành trình nghiệp vụ quan trọng, phạm vi tính năng và mức độ ảnh hưởng nếu dịch vụ suy giảm.
- Cùng các đội kỹ thuật thống nhất chất lượng dịch vụ người dùng cần nhận được, chẳng hạn tỷ lệ giao dịch thành công hoặc độ trễ chấp nhận được.
- Ưu tiên công việc giữa tính năng, độ tin cậy, bảo mật, năng lực và nợ kỹ thuật.
- Xác định thời điểm phát hành, phạm vi rollout, nhóm người dùng bị ảnh hưởng và tiêu chí kinh doanh để tiếp tục hoặc dừng phát hành.
- Phối hợp truyền thông cho khách hàng và các bên liên quan khi có gián đoạn dịch vụ.
- Tham gia đánh giá tác động và chấp nhận các rủi ro kinh doanh trong phạm vi thẩm quyền được giao.

Đội sản phẩm không nên tự quyết định bỏ qua một kiểm soát kỹ thuật hoặc bảo mật bắt buộc chỉ để giữ ngày phát hành. Product có thể quyết định giá trị kinh doanh và mức tác động được chấp nhận; các đội chuyên môn vẫn phải xác nhận các điều kiện an toàn thuộc phạm vi của mình. Nếu tiêu chí bắt buộc chưa đạt, cần chuyển cấp theo cơ chế quản trị rủi ro đã thống nhất.

### 2.6. Chủ sở hữu dịch vụ (Service Owner)

Ngoài các đội chức năng, mỗi dịch vụ cần có một chủ sở hữu được chỉ định bằng tên hoặc vai trò rõ ràng. Service Owner chịu trách nhiệm bảo đảm có người phụ trách cho các quyết định xuyên suốt vòng đời dịch vụ, duy trì hồ sơ sở hữu và phối hợp xử lý các khoảng trống giữa các đội.

Service Owner có thể thuộc đội phát triển, vận hành hoặc một đơn vị chịu trách nhiệm sản phẩm kỹ thuật; vị trí cụ thể tùy mô hình tổ chức. Điều quan trọng là phải chỉ rõ người này có quyền điều phối những việc gì, ai là người thay thế và khi nào cần chuyển cấp. Service Owner không thay thế chuyên môn của các đội chức năng và không mặc nhiên có quyền chấp nhận mọi loại rủi ro.

## 3. Dùng RACI để làm rõ ai quyết định và ai thực hiện

RACI là một cách biểu diễn trách nhiệm theo từng hoạt động hoặc quyết định:

| Ký hiệu | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **R – Responsible** | Người hoặc đội trực tiếp thực hiện công việc và tạo đầu ra | Ai làm việc này? |
| **A – Accountable** | Người hoặc đội chịu trách nhiệm cuối cùng về kết quả và quyết định trong phạm vi hoạt động | Ai bảo đảm việc này hoàn tất và chịu trách nhiệm nếu không đạt? |
| **C – Consulted** | Bên cần được tham vấn trước khi quyết định hoặc thực hiện | Ai cung cấp chuyên môn hoặc ý kiến có ảnh hưởng? |
| **I – Informed** | Bên cần được thông báo về kết quả hoặc thay đổi | Ai cần biết việc đã xảy ra? |

Thông thường, mỗi hoạt động nên có một A rõ ràng để tránh tình trạng nhiều đội cùng nghĩ đội khác sẽ quyết định. Có thể có nhiều R nếu công việc cần phối hợp. A cũng có thể đồng thời là R trong một nhóm nhỏ. Một ô C hoặc I phải có mục đích cụ thể; nếu đưa mọi đội vào mọi dòng, ma trận sẽ khó sử dụng.

RACI là công cụ làm rõ trách nhiệm, không phải cơ chế thay thế quy trình phê duyệt, quyền truy cập hay tiêu chí kỹ thuật. Với một quyết định phát hành, có thể tồn tại nhiều cổng xác nhận độc lập: vận hành xác nhận readiness, bảo mật xác nhận kiểm soát thuộc phạm vi bảo mật, còn sản phẩm quyết định thời điểm và tác động kinh doanh. Không nên gộp các quyền quyết định khác nhau thành một chữ A chung rồi suy ra một đội có thể bỏ qua ý kiến chuyên môn của đội khác.

### Ma trận RACI tham khảo

Bảng dưới đây là ví dụ cho một dịch vụ có đội phát triển, vận hành, nền tảng, bảo mật và sản phẩm riêng. Tổ chức cần điều chỉnh theo mô hình trực, mức độ quan trọng và quyền hạn thực tế. Mỗi dòng chỉ có một A để chỉ rõ đầu mối chịu trách nhiệm cuối cùng cho hoạt động đó.

| Hoạt động | Sản phẩm | Phát triển | Vận hành | Nền tảng | Bảo mật |
|---|---:|---:|---:|---:|---:|
| Xác định mục tiêu kinh doanh và hành trình người dùng | A/R | C | C | I | C |
| Thiết kế và hành vi của ứng dụng | C | A/R | C | C | C |
| Vận hành nền tảng dùng chung | I | C | C | A/R | C |
| Xác định yêu cầu và đánh giá rủi ro bảo mật | C | R | C | R | A |
| Triển khai kiểm soát bảo mật trong mã nguồn | I | A/R | C | R | C |
| Xác định cách đo SLI/SLO và ngưỡng cảnh báo | C | R | A | R | I |
| Kiểm thử tải và hành vi suy giảm của ứng dụng | C | A/R | C | R | I |
| Quản lý quota và năng lực nền tảng | I | C | C | A/R | C |
| Cấu hình cảnh báo, runbook và lịch trực | I | R | A | R | C |
| Xác nhận readiness vận hành và tiếp nhận bàn giao | I | R | A | R | C |
| Quyết định thời điểm phát hành và tác động kinh doanh | A | C | C | I | C |
| Điều phối triển khai production và rollback | I | R | A | R | C |
| Điều phối sự cố dịch vụ | I | R | A | R | C |
| Điều tra và ứng phó sự cố an ninh | C | R | R | R | A |
| Truyền thông tác động đến khách hàng | A | C | R | I | C |
| Khắc phục lỗi trong ứng dụng | I | A/R | C | C | C |
| Khắc phục lỗi của nền tảng dùng chung | I | C | C | A/R | C |

Ví dụ, ở dòng “Xác nhận readiness vận hành và tiếp nhận bàn giao”, đội vận hành là A vì chịu trách nhiệm xác nhận khả năng hỗ trợ production. Đội phát triển và nền tảng là R đối với các bằng chứng thuộc hệ thống của họ; bảo mật được tham vấn về các kiểm soát an ninh. Việc vận hành là A không có nghĩa đội này phải tự sửa mọi thiếu sót kỹ thuật.

Ở dòng “Quyết định thời điểm phát hành và tác động kinh doanh”, Product là A cho quyết định kinh doanh. Quyết định này vẫn phụ thuộc vào các cổng bắt buộc về readiness và bảo mật. Nếu một cổng chưa đạt, tổ chức phải dùng quy trình ngoại lệ hoặc chuyển cấp được phê duyệt; một lịch phát hành không tự tạo ra quyền bỏ qua kiểm soát.

### Cách xây dựng ma trận phù hợp

1. Liệt kê các hoạt động và quyết định thực sự quan trọng trong vòng đời dịch vụ, từ thiết kế đến xử lý sự cố và cải tiến.
2. Viết đầu ra cần có cho từng hoạt động, chẳng hạn kết quả kiểm thử tải, dashboard SLO, biên bản ORR hoặc quyết định chấp nhận rủi ro.
3. Chỉ định một A có đủ thẩm quyền và khả năng điều phối. Nếu không tìm được A, đó là khoảng trống cần giải quyết trước khi dịch vụ phụ thuộc vào hoạt động đó.
4. Chỉ định R có năng lực và thời gian thực hiện. Một đội được ghi R nhưng không có quyền truy cập hoặc nguồn lực thì ma trận chỉ tồn tại trên giấy.
5. Xác định bên C và I theo nhu cầu thực tế; thống nhất thời điểm tham vấn và cách thông báo.
6. Xác nhận ma trận với các đội liên quan, đưa vào tài liệu dịch vụ và rà soát khi thay đổi cơ cấu, phụ thuộc hoặc mô hình hỗ trợ.

RACI nên được viết ở mức đủ cụ thể để người đọc biết phải làm gì. “Vận hành chịu trách nhiệm giám sát” quá rộng; “đội vận hành duy trì dashboard SLO, kiểm tra đường chuyển cảnh báo đến lịch trực và điều phối xử lý khi ngưỡng vi phạm” có đầu ra rõ hơn.

## 4. Phối hợp trách nhiệm theo vòng đời dịch vụ

RACI chỉ hữu ích khi được áp dụng vào các điểm phối hợp thực tế. Có thể tổ chức công việc theo các giai đoạn sau.

### 4.1. Khởi tạo và xác định phạm vi

Product mô tả mục tiêu, hành trình người dùng, mức độ quan trọng và tác động nếu dịch vụ gián đoạn. Service Owner xác định các đội tham gia, ranh giới dịch vụ và các phụ thuộc chính. Development đề xuất kiến trúc và hành vi ứng dụng; Platform xác định khả năng nền tảng; Security xác định yêu cầu bảo mật ban đầu; Operations góp ý về khả năng hỗ trợ và mô hình trực.

Đầu ra của giai đoạn này nên gồm chủ sở hữu dịch vụ, phạm vi production dự kiến, danh sách phụ thuộc, mức độ quan trọng, yêu cầu chất lượng dịch vụ và các rủi ro cần làm rõ. Nếu chưa biết đội nào sở hữu một phụ thuộc quan trọng, cần giải quyết trước khi phụ thuộc đó trở thành điểm nghẽn trong readiness review.

### 4.2. Thiết kế và xây dựng

Development sở hữu thiết kế và chất lượng ứng dụng. Platform cung cấp mẫu triển khai, giới hạn tài nguyên và năng lực dùng chung. Security tham gia từ sớm để xem xét threat model, luồng dữ liệu, quyền và secret. Operations xác định cách dịch vụ sẽ được giám sát, trực và hỗ trợ. Product xác nhận các luồng nghiệp vụ ưu tiên và mức chất lượng người dùng cần nhận được.

Các quyết định cần được ghi nhận khi có ảnh hưởng đến vận hành, ví dụ timeout, retry, cache, hàng đợi, cơ chế fallback, schema migration và cách xử lý khi phụ thuộc không khả dụng. Nếu đợi đến sát ngày phát hành mới hỏi đội vận hành về runbook hoặc hỏi đội bảo mật về quyền dữ liệu, chi phí sửa đổi thường cao hơn và lịch phát hành dễ bị ảnh hưởng.

### 4.3. Kiểm thử và chuẩn bị readiness

Development cung cấp kết quả kiểm thử chức năng, tích hợp, lỗi và tải; Platform cung cấp bằng chứng về quota, scaling và độ sẵn sàng của hạ tầng; Security cung cấp kết quả đánh giá kiểm soát và các ngoại lệ còn mở; Operations kiểm tra dashboard, cảnh báo, lịch trực và runbook; Product xác nhận các tiêu chí kinh doanh và phạm vi rollout.

ORR tập hợp các bằng chứng này để đánh giá liệu dịch vụ có thể được triển khai và hỗ trợ an toàn hay không. Mỗi khoảng trống cần có mức độ rủi ro, người chịu trách nhiệm, biện pháp giảm thiểu và hạn xử lý. Đội vận hành điều phối đánh giá readiness nhưng không thay thế chủ sở hữu kỹ thuật của từng bằng chứng.

### 4.4. Phát hành và bàn giao

Trước phát hành, các đội xác nhận phiên bản, cấu hình, kế hoạch rollout, tiêu chí dừng, phương án rollback hoặc roll-forward và người có quyền quyết định. Operations xác nhận điều kiện tiếp nhận vận hành; Development sẵn sàng hỗ trợ hành vi ứng dụng; Platform sẵn sàng hỗ trợ hạ tầng và pipeline; Security xác nhận các kiểm soát bắt buộc; Product quyết định thời điểm và phạm vi phát hành theo các cổng đã thống nhất.

Bàn giao là quá trình chuyển giao thông tin, quyền truy cập, quy trình và trách nhiệm hỗ trợ có xác nhận. Chỉ gửi một liên kết tài liệu hoặc thêm tên đội vào danh sách trực chưa đủ để chứng minh đội nhận đã sẵn sàng. Đội nhận cần xác nhận có thể tìm tài liệu, truy cập công cụ, nhận cảnh báo và thực hiện các bước đã thống nhất.

### 4.5. Vận hành và cải tiến

Operations theo dõi tín hiệu production và điều phối phản ứng. Development sửa lỗi và cải thiện ứng dụng; Platform xử lý vấn đề của nền tảng và cải thiện guardrail; Security theo dõi rủi ro, lỗ hổng và sự kiện an ninh; Product ưu tiên công việc theo tác động người dùng và mục tiêu kinh doanh. Service Owner theo dõi các hành động xuyên đội và bảo đảm các thay đổi quan trọng kích hoạt đánh giá lại readiness.

Kết quả vận hành phải quay trở lại quá trình phát triển. SLO bị vi phạm, cảnh báo nhiễu, runbook khó sử dụng, sự cố phụ thuộc hoặc các lần rollback đều là dữ liệu để cải thiện thiết kế và mô hình hỗ trợ.

```mermaid
flowchart TD
    A[Product xác định mục tiêu và tác động người dùng] --> B[Service Owner tập hợp các đội và phụ thuộc]
    B --> C[Development thiết kế ứng dụng]
    B --> D[Platform xác định năng lực nền tảng]
    B --> E[Security xác định yêu cầu kiểm soát]
    B --> F[Operations xác định mô hình hỗ trợ]
    C --> G[Chuẩn bị bằng chứng readiness]
    D --> G
    E --> G
    F --> G
    G --> H[ORR kiểm tra bằng chứng và khoảng trống]
    H --> I{Các cổng bắt buộc đạt?}
    I -->|Chưa đạt| J[Chỉ định owner, giảm thiểu và xử lý khoảng trống]
    J --> G
    I -->|Đạt hoặc ngoại lệ được phê duyệt| K[Product quyết định phạm vi và thời điểm phát hành]
    K --> L[Operations tiếp nhận và điều phối vận hành]
    L --> M[Theo dõi SLI/SLO, cảnh báo và sự cố]
    M --> N[Phân tích và cải tiến liên đội]
    N --> B
```

## 5. Quyền quyết định, chuyển cấp và chấp nhận rủi ro

Phân công trách nhiệm cần đi cùng quyền quyết định. Không thể giao một đội chịu trách nhiệm cho kết quả nếu đội đó không có quyền thực hiện hoặc không thể yêu cầu hỗ trợ từ đội sở hữu phụ thuộc.

| Loại quyết định | Đầu mối thường phù hợp | Các bên cần phối hợp |
|---|---|---|
| Phạm vi tính năng, ưu tiên và tác động khách hàng | Product | Development, Operations, Security |
| Thiết kế và hành vi ứng dụng | Development | Platform, Operations, Security, Product |
| Thay đổi nền tảng dùng chung, quota hoặc mạng | Platform | Operations, Development, Security |
| Tiêu chuẩn bảo mật và đánh giá ngoại lệ | Security | Development, Platform, Operations, chủ sở hữu rủi ro |
| Tiếp nhận vận hành, lịch trực và điều phối sự cố dịch vụ | Operations | Development, Platform, Product |
| Chấp nhận tác động kinh doanh còn lại | Người sở hữu rủi ro được tổ chức ủy quyền, thường là Service Owner hoặc Product Owner | Security và các đội kỹ thuật đánh giá, khuyến nghị |
| Dừng hoặc tiếp tục phát hành khi điều kiện bắt buộc chưa đạt | Theo cơ chế go/no-go và escalation của tổ chức | Operations, Security, Development, Platform, Product |

Các đầu mối trong bảng là ví dụ; tổ chức phải ghi rõ người có thẩm quyền thực tế. Đặc biệt, người đánh giá rủi ro không nhất thiết là người được phép chấp nhận rủi ro. Security có thể xác định mức độ nghiêm trọng và đề xuất biện pháp giảm thiểu, trong khi quyết định chấp nhận rủi ro kinh doanh thuộc người có thẩm quyền chịu trách nhiệm về dịch vụ hoặc dữ liệu.

### Quy trình chuyển cấp khi có bất đồng

Khi các đội không thống nhất về mức độ sẵn sàng hoặc cách xử lý, có thể thực hiện theo trình tự:

1. **Mô tả sự kiện và bằng chứng:** nêu rõ tiêu chí nào chưa đạt, dữ liệu nào hỗ trợ nhận định và phạm vi dịch vụ bị ảnh hưởng.
2. **Xác định chủ sở hữu quyết định:** tìm đúng người có thẩm quyền cho loại rủi ro hoặc thay đổi đang xem xét.
3. **Đề xuất phương án:** có thể sửa trước khi phát hành, giảm phạm vi rollout, tắt tính năng, bổ sung giám sát, giới hạn traffic hoặc hoãn phát hành.
4. **Đánh giá rủi ro còn lại:** ghi rõ tác động đến người dùng, dữ liệu, bảo mật, SLO, năng lực và khả năng phục hồi.
5. **Ghi quyết định và thời hạn:** lưu người phê duyệt, điều kiện, biện pháp giảm thiểu, owner, ngày hết hạn và sự kiện buộc phải đánh giá lại.
6. **Theo dõi và đóng hành động:** Service Owner hoặc đầu mối được chỉ định theo dõi đến khi rủi ro được xử lý hoặc quyết định được xem xét lại.

Ngoại lệ readiness không nên tồn tại vô thời hạn. Nếu ngoại lệ hết hạn mà chưa được xử lý hoặc phê duyệt lại, trạng thái readiness cần được xem xét lại theo quy trình của tổ chức. Những kiểm soát bắt buộc theo chính sách hoặc pháp luật phải tuân theo cơ chế phê duyệt tương ứng, không thể được bỏ qua bằng một ghi chú trong biên bản ORR.

## 6. Phối hợp khi xảy ra sự cố: ví dụ dịch vụ checkout tăng độ trễ

Giả sử sau một lần phát hành, độ trễ p99 của dịch vụ checkout tăng mạnh, tỷ lệ giao dịch thành công giảm và cảnh báo SLO được kích hoạt. Các đội cần phối hợp theo vai trò đã thống nhất.

**Operations** nhận cảnh báo, xác định mức độ nghiêm trọng, mở kênh sự cố, chỉ định incident commander theo quy trình và duy trì timeline. Đội này xác định phạm vi ảnh hưởng ban đầu, kiểm tra dashboard và bảo đảm các nhóm liên quan được gọi vào.

**Development** kiểm tra thay đổi gần nhất, trace và log của luồng checkout, xác định liệu phiên bản mới có gây truy vấn chậm, retry quá mức hoặc giữ kết nối lâu hay không. Đội phát triển đề xuất rollback, tắt feature flag hoặc sửa lỗi ứng dụng; hành động cần được phối hợp với incident commander nếu ảnh hưởng đến production.

**Platform** kiểm tra CPU, bộ nhớ, network, connection limit, tình trạng cluster, database service hoặc nền tảng quan sát dùng chung. Nếu nguyên nhân nằm ở quota hoặc hạ tầng, đội nền tảng điều tra và thực hiện biện pháp khắc phục trong phạm vi quyền hạn.

**Security** tham gia nếu có dấu hiệu bất thường liên quan đến tấn công, lạm dụng tài nguyên, truy cập trái phép hoặc rò rỉ dữ liệu. Đội bảo mật hướng dẫn bảo toàn bằng chứng và điều phối quy trình ứng phó an ninh khi cần.

**Product** đánh giá hành trình người dùng bị ảnh hưởng, mức độ ưu tiên nghiệp vụ và thông điệp cần gửi khách hàng. Product phối hợp quyết định có nên tạm tắt một tính năng hoặc giới hạn rollout vì tác động kinh doanh hay không, dựa trên thông tin kỹ thuật và quyền quyết định đã thống nhất.

Incident commander giữ nhịp điều phối, làm rõ người đang xử lý từng nhánh và tránh nhiều đội cùng thực hiện thao tác có thể xung đột. Người điều phối không nhất thiết là người trực tiếp tìm ra nguyên nhân. Sau khi dịch vụ phục hồi, các đội cùng hoàn thiện timeline, phân tích nguyên nhân, xác định hành động khắc phục và cập nhật runbook, cảnh báo hoặc tiêu chí readiness.

Nếu điều tra phát hiện có khả năng dữ liệu bị truy cập trái phép, quy trình ứng phó an ninh cần được kích hoạt song song. Việc khôi phục độ trễ không đồng nghĩa sự cố an ninh đã được đóng; hai luồng công việc có thể có người chịu trách nhiệm, tiêu chí hoàn tất và nghĩa vụ thông báo khác nhau.

## 7. Gắn trách nhiệm với bằng chứng trong Operational Readiness Review

ORR cần kiểm tra cả nội dung kỹ thuật và khả năng phối hợp. Mỗi tiêu chí nên có một owner, người thực hiện và bằng chứng có thể xác minh. Bảng sau là một cấu trúc tham khảo để chuẩn bị buổi review:

| Hạng mục readiness | Owner thường phù hợp | Bằng chứng cần có |
|---|---|---|
| Quyền sở hữu dịch vụ và phụ thuộc | Service Owner | Danh bạ owner, sơ đồ phụ thuộc, ranh giới hỗ trợ và lịch trực |
| SLI/SLO và hành trình quan trọng | Operations cùng Product | Định nghĩa SLI, mục tiêu SLO, dashboard, cửa sổ đo và hành động khi vi phạm |
| Instrumentation ứng dụng | Development | Metrics, logs, traces và kiểm thử xác nhận dữ liệu có ích |
| Năng lực ứng dụng | Development | Kết quả load test, giới hạn, hành vi quá tải và phương án giảm tải |
| Năng lực nền tảng | Platform | Quota, capacity, autoscaling, giới hạn hạ tầng và kết quả kiểm tra failover |
| Cảnh báo và trực | Operations | Alert rule, routing, kết quả thử thông báo, lịch trực và escalation path |
| Runbook | Operations phối hợp Development và Platform | Hướng dẫn theo tình huống, quyền truy cập, kết quả diễn tập và tiêu chí phục hồi |
| Kiểm soát bảo mật | Security cùng Development và Platform | Threat model, kết quả đánh giá, quyền truy cập, secret, audit và ngoại lệ được duyệt |
| Kế hoạch phát hành | Development và Operations | Phiên bản, rollout, tiêu chí dừng, rollback/roll-forward và người ra quyết định |
| Bàn giao hỗ trợ | Operations | Biên bản tiếp nhận, xác nhận của đội nhận, kênh hỗ trợ và danh sách hành động còn mở |
| Tác động và truyền thông | Product | Phạm vi người dùng, kênh cập nhật và tiêu chí kinh doanh khi phải giảm chức năng |

Người đánh giá nên yêu cầu bằng chứng cụ thể thay vì chỉ hỏi “đã làm chưa”. Ví dụ, để xác nhận cảnh báo hoạt động, cần thấy kết quả thử từ rule đến đúng người trực; để xác nhận backup, cần thấy kết quả restore và kiểm tra dữ liệu; để xác nhận runbook, cần biết ai đã thử và thao tác nào còn vướng quyền truy cập.

Các tiêu chí có thể được phân loại thành bắt buộc, cần hoàn tất trước một mốc cụ thể hoặc ngoại lệ được phép chấp nhận. Với mỗi ngoại lệ, biên bản phải ghi rõ ai chịu trách nhiệm, ai chấp nhận, thời hạn và cách giảm thiểu. Đội vận hành điều phối hồ sơ; từng đội vẫn sở hữu tính đúng đắn của bằng chứng do mình cung cấp.

### Checklist bàn giao liên đội

Trước khi tiếp nhận production, Service Owner và các đội liên quan nên xác nhận:

- [ ] Đã chỉ định Service Owner, người thay thế và các owner cho phụ thuộc quan trọng.
- [ ] Đã xác định đội trực, kênh liên lạc, escalation path và phạm vi hỗ trợ ngoài giờ.
- [ ] Đội vận hành truy cập được dashboard, log, trace, công cụ triển khai và runbook cần thiết.
- [ ] SLI/SLO, ngưỡng cảnh báo và người chịu trách nhiệm theo dõi đã được thống nhất.
- [ ] Kết quả kiểm thử tải, giới hạn tài nguyên và hành vi suy giảm đã được xem xét.
- [ ] Các kiểm soát bảo mật bắt buộc đã được xác nhận; ngoại lệ có người phê duyệt và thời hạn.
- [ ] Kế hoạch phát hành, tiêu chí dừng, rollback hoặc phục hồi đã rõ người thực hiện và người quyết định.
- [ ] Runbook và quy trình sự cố đã được thử ở phạm vi phù hợp.
- [ ] Các hành động còn mở có mức độ ưu tiên, owner, hạn hoàn thành và biện pháp giảm thiểu.
- [ ] Đội nhận vận hành xác nhận đã tiếp nhận thông tin, quyền truy cập và trách nhiệm hỗ trợ.

Checklist chỉ là cách nhắc việc. Mỗi dấu chọn cần được hỗ trợ bởi bằng chứng hoặc xác nhận có thể kiểm tra; không dùng việc hoàn thành biểu mẫu làm đại diện cho khả năng vận hành thực tế.

## 8. Những lỗi thường gặp khi phân công trách nhiệm

**“Tất cả cùng chịu trách nhiệm” nhưng không ai là A.** Khi có vấn đề, các đội chờ nhau quyết định. Hãy chỉ định một đầu mối cuối cùng cho từng hoạt động và nêu rõ các bên thực hiện.

**Giao trách nhiệm mà không giao quyền hoặc nguồn lực.** Đội trực phải chịu trách nhiệm xử lý nhưng không có quyền truy cập; đội phát triển phải sửa lỗi nhưng không có thời gian hỗ trợ; đội nền tảng chịu quota nhưng không được thông báo khi tải tăng. Cần kiểm tra quyền, nguồn lực và đường chuyển cấp cùng lúc với việc phân công.

**Dùng RACI như một bảng tên cố định.** Trách nhiệm thay đổi khi kiến trúc, phụ thuộc, lịch trực hoặc mô hình tổ chức thay đổi. RACI cần được rà soát khi có thay đổi có ảnh hưởng đến vận hành.

**Đưa Operations vào quá muộn.** Nếu đội vận hành chỉ được mời ở buổi ORR cuối cùng, các vấn đề về telemetry, quyền truy cập, lịch trực và runbook có thể đã quá tốn kém để sửa. Hãy tham gia Operations từ giai đoạn thiết kế.

**Xem Security là người chịu trách nhiệm cho toàn bộ bảo mật.** Security có thể đặt tiêu chuẩn và đánh giá rủi ro, nhưng các đội sở hữu hệ thống phải triển khai và duy trì kiểm soát trong phần việc của mình.

**Coi Platform là nơi xử lý mọi vấn đề production.** Platform sở hữu nền tảng dùng chung; đội dịch vụ vẫn sở hữu cách ứng dụng sử dụng nền tảng và hành vi nghiệp vụ của nó.

**Để lịch phát hành quyết định readiness.** Mục tiêu kinh doanh có thể thúc đẩy ưu tiên, nhưng không thay thế bằng chứng về năng lực, khả năng phục hồi, giám sát và kiểm soát bảo mật.

**Bàn giao một chiều.** Đội phát triển gửi tài liệu rồi rời khỏi trách nhiệm hỗ trợ, trong khi đội vận hành chưa xác nhận khả năng tiếp nhận. Bàn giao phải có xác nhận hai chiều và cách gọi hỗ trợ kỹ thuật sau go-live.

**Không đóng vòng phản hồi sau sự cố.** Nếu hành động sau sự cố không có owner và hạn hoàn thành, cùng một khoảng trống về cảnh báo, runbook hoặc quyền truy cập sẽ lặp lại. Hãy theo dõi hành động đến khi được xác minh.

## 9. Ví dụ về thỏa thuận trách nhiệm cho một dịch vụ

Một thỏa thuận trách nhiệm ngắn gọn có thể được lưu cùng hồ sơ dịch vụ. Ví dụ dưới đây minh họa các trường cần xác định; tên đội và người phụ trách phải được thay bằng thông tin thực tế của tổ chức:

```yaml
service: checkout
service_owner: checkout-service-owner
business_owner: checkout-product-owner
teams:
  development:
    responsibility: application_behavior_and_fixes
    support: application_on_call
  operations:
    responsibility: production_acceptance_and_incident_coordination
    support: primary_on_call
  platform:
    responsibility: shared_runtime_and_platform_capacity
    support: platform_on_call
  security:
    responsibility: security_requirements_and_incident_advice
    support: security_escalation
  product:
    responsibility: business_priority_and_customer_impact
    support: business_contact
decisions:
  operational_readiness: operations_owner
  application_release: development_release_owner
  business_go_live: product_owner
  security_exception: authorized_risk_owner
handover:
  runbook: required
  alert_delivery_test: required
  on_call_confirmation: required
  open_actions_need_owner_and_due_date: true
```

Các giá trị như `application_on_call` hay `authorized_risk_owner` là nhãn minh họa, không phải địa chỉ liên lạc hoặc tên người thật. Hồ sơ triển khai thực tế cần chỉ ra nơi tra cứu lịch trực, cách liên hệ và người thay thế. Tránh lưu bí mật hoặc thông tin xác thực trong tài liệu phân công trách nhiệm.

Khi dịch vụ thay đổi nhà cung cấp, kiến trúc, dữ liệu hoặc mô hình hỗ trợ, Service Owner cần xem lại thỏa thuận này. Nếu một đội mới trở thành phụ thuộc vận hành, phải xác định owner, kênh hỗ trợ, trách nhiệm trong sự cố và bằng chứng readiness liên quan trước khi thay đổi được coi là hoàn tất.

Phân công trách nhiệm hiệu quả làm cho quyền sở hữu trở nên cụ thể: mỗi hoạt động có người quyết định, người thực hiện, bằng chứng và đường chuyển cấp. Khi phát triển, vận hành, nền tảng, bảo mật và sản phẩm cùng hiểu ranh giới của mình, ORR có thể đưa ra quyết định dựa trên bằng chứng và việc bàn giao production có thể diễn ra với trách nhiệm hỗ trợ rõ ràng trong suốt vòng đời dịch vụ.
