# Xác định giá trị cung cấp và phạm vi khả năng được cam kết

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) được xây dựng như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để IDP tạo ra giá trị bền vững, nhóm Platform Engineering cần xác định rõ sản phẩm giúp ai hoàn thành công việc gì, những năng lực nào được cung cấp, chất lượng nào được cam kết và giới hạn nào người dùng cần hiểu trước khi sử dụng.

Một IDP không tạo giá trị chỉ vì có portal, catalog hoặc nhiều tích hợp kỹ thuật. Giá trị xuất hiện khi lập trình viên hoàn thành công việc cần thiết với ít thao tác lặp lại hơn, ít phải chờ bàn giao hơn và có thể tuân theo các yêu cầu bảo mật, vận hành của tổ chức. Vì vậy, phạm vi sản phẩm cần được xác định từ nhu cầu của người dùng và kết quả mong muốn, sau đó mới lựa chọn tính năng và công nghệ để cung cấp kết quả đó.

## 1. Giá trị sản phẩm bắt đầu từ công việc của người dùng

Người dùng trực tiếp của IDP thường là lập trình viên, nhưng sản phẩm còn phục vụ các vai trò liên quan như tech lead, đội vận hành dịch vụ, SRE, bảo mật, quản trị hạ tầng và quản lý kỹ thuật. Mỗi vai trò nhìn thấy một phần khác nhau của giá trị.

| Nhóm người dùng | Công việc cần hoàn thành | Giá trị IDP có thể cung cấp |
|---|---|---|
| Lập trình viên | Khởi tạo dịch vụ, có môi trường phát triển, build và triển khai | Tự phục vụ qua template và workflow có hướng dẫn |
| Tech lead | Tạo dịch vụ nhất quán, duy trì ownership và tiêu chuẩn kỹ thuật | Template có phiên bản, metadata rõ ràng và quy tắc dùng chung |
| Đội vận hành dịch vụ | Theo dõi triển khai, cấu hình và phụ thuộc của dịch vụ | Trạng thái tập trung, đường dẫn tài liệu và tích hợp vận hành |
| SRE | Giúp dịch vụ đáp ứng mục tiêu độ tin cậy | Khả năng quan sát, health check, cảnh báo và thực hành vận hành tích hợp |
| Security / Governance | Đảm bảo quyền, dữ liệu và tài nguyên tuân thủ chính sách | Guardrail được thực thi tự động, audit và dấu vết truy cập |
| Nhóm nền tảng | Duy trì năng lực dùng chung và giảm yêu cầu hỗ trợ lặp lại | API, workflow, catalog và dữ liệu đo lường mức sử dụng |

Không nên giả định mọi nhóm có cùng nhu cầu. Lập trình viên muốn hoàn thành tác vụ nhanh; đội bảo mật cần bằng chứng kiểm soát; SRE cần dữ liệu để đánh giá độ tin cậy; nhóm nền tảng cần khả năng vận hành và mở rộng sản phẩm. Một giá trị cung cấp tốt kết nối các nhu cầu này trong cùng một đường đi có thể sử dụng được.

### Mô tả giá trị bằng kết quả

Thay vì mô tả sản phẩm bằng danh sách công nghệ, hãy mô tả kết quả người dùng nhận được. Ví dụ:

- Mô tả theo công nghệ: “Portal tích hợp Kubernetes, Git, CI/CD và Terraform.”
- Mô tả theo giá trị: “Một nhóm có thể khởi tạo dịch vụ API từ template được hỗ trợ, nhận repository và môi trường development, rồi theo dõi trạng thái cấp phát từ một quy trình có kiểm soát.”

Mô tả thứ hai cho biết ai dùng, họ làm gì và kết quả nào được cung cấp. Công nghệ vẫn quan trọng trong thiết kế, nhưng người dùng đánh giá sản phẩm qua khả năng hoàn thành công việc.

Một cách diễn đạt ngắn gọn cho giá trị IDP là:

> IDP giúp các nhóm phát triển tự khởi tạo và đưa dịch vụ vào đường đi chuẩn bằng những thao tác nhất quán, có thể truy vết và đáp ứng các guardrail của tổ chức.

Đây là lời hứa sản phẩm ở mức tổng quát. Khi đưa vào sử dụng, nhóm nền tảng cần cụ thể hóa nó thành những tác vụ được hỗ trợ, điều kiện đầu vào, thời gian xử lý mục tiêu, trách nhiệm và giới hạn rõ ràng.

## 2. Xác định vấn đề và kiểm chứng giá trị

Phạm vi IDP nên xuất phát từ những điểm gây ma sát trong vòng đời phát triển. Một số dấu hiệu thường gặp là lập trình viên phải mở nhiều ticket để tạo tài nguyên, mỗi nhóm tự viết pipeline, cấu hình môi trường khác nhau, không biết ai sở hữu một dịch vụ hoặc mất nhiều thời gian tìm tài liệu vận hành.

Nhóm nền tảng có thể khảo sát quy trình hiện tại bằng cách:

1. Chọn một tác vụ có tần suất cao, chẳng hạn tạo một API service mới hoặc cấp môi trường thử nghiệm.
2. Theo dõi người dùng thực hiện tác vụ từ đầu đến cuối, ghi lại bước thủ công, thời gian chờ, lần bàn giao và lỗi thường gặp.
3. Phỏng vấn người thực hiện và người nhận yêu cầu để hiểu vì sao bước đó tồn tại, ai phê duyệt và ràng buộc nào cần giữ.
4. Đo đường cơ sở, ví dụ thời gian từ lúc gửi yêu cầu đến khi môi trường sẵn sàng, số ticket liên quan và tỷ lệ yêu cầu phải sửa lại.
5. Thử một đường đi chuẩn với một nhóm sử dụng, rồi so sánh kết quả trước và sau.

Không phải mọi bước thủ công đều nên tự động hóa. Một bước phê duyệt có thể cần thiết với môi trường production hoặc tài nguyên nhạy cảm. Giá trị của IDP có thể đến từ việc thu thập đủ thông tin, chuyển yêu cầu đúng người và thể hiện trạng thái rõ ràng, ngay cả khi một số quyết định vẫn cần con người thực hiện.

### Viết giả thuyết giá trị

Một giả thuyết tốt kết nối vấn đề, người dùng, thay đổi dự kiến và phép đo. Ví dụ:

> Nếu cung cấp template dịch vụ API cùng workflow tự tạo repository và namespace development, lập trình viên mới có thể bắt đầu dịch vụ mà không cần mở nhiều ticket. Chúng ta kỳ vọng giảm thời gian khởi tạo trung vị từ vài ngày xuống dưới một giờ, đồng thời giữ tỷ lệ job thành công và tuân thủ policy ở mức mục tiêu.

Các con số trong giả thuyết phải được thay bằng dữ liệu đường cơ sở và mục tiêu phù hợp của tổ chức. Không nên đưa một con số tham khảo thành cam kết trước khi thử nghiệm xác nhận khả năng thực hiện.

## 3. Phân định phạm vi sản phẩm

IDP có thể mở rộng tới nhiều phần của vòng đời phần mềm, nhưng một sản phẩm không thể cam kết mọi loại tác vụ ngay từ đầu. Nhóm nền tảng cần công bố phần nào nằm trong phạm vi, phần nào phụ thuộc hệ thống khác và phần nào chưa được hỗ trợ.

Một cách phân nhóm phạm vi là:

| Nhóm khả năng | Nội dung thường thuộc phạm vi IDP | Ví dụ kết quả người dùng nhận |
|---|---|---|
| Khám phá và metadata | Service catalog, owner, tài liệu, phụ thuộc, vòng đời | Tìm được dịch vụ và người chịu trách nhiệm |
| Khởi tạo | Template, tham số, tạo repository và cấu hình ban đầu | Có repository mới theo cấu trúc được hỗ trợ |
| Self-service resource | Yêu cầu namespace, database, queue hoặc môi trường theo policy | Có tài nguyên được cấp và định danh để sử dụng |
| Build và delivery | Tạo hoặc cấu hình pipeline, registry, deployment workflow | Có quy trình build và phát hành được chuẩn hóa |
| Vận hành | Liên kết dashboard, log, metrics, tracing, runbook và cảnh báo | Có điểm bắt đầu để theo dõi và xử lý dịch vụ |
| Quản trị và bảo vệ | Identity, authorization, quota, policy, audit và phê duyệt | Yêu cầu được kiểm tra và có dấu vết thực thi |
| Đo trải nghiệm | Theo dõi thời gian, tỷ lệ hoàn tất, lỗi và phản hồi | Nhóm nền tảng biết đường đi nào đang tạo giá trị |

Đây là danh mục khả năng có thể xem xét, không phải danh sách bắt buộc phải triển khai toàn bộ. Mỗi tổ chức cần chọn phần phù hợp với vấn đề ưu tiên, hệ thống hiện có, năng lực hỗ trợ và mức độ trưởng thành của nền tảng.

### Phân biệt năng lực nền tảng và trách nhiệm của nhóm sản phẩm

IDP cung cấp cơ chế và đường đi chuẩn để nhóm phát triển sử dụng. Nhóm sở hữu dịch vụ vẫn cần chịu trách nhiệm về logic nghiệp vụ, chất lượng mã, kiểm thử, cấu hình riêng, dữ liệu và kết quả vận hành của dịch vụ. Nền tảng có thể tạo pipeline, dashboard và môi trường, nhưng điều đó không tự động đảm bảo ứng dụng có thiết kế tốt hoặc đạt SLO.

Ví dụ, IDP có thể cấp database từ một cấu hình được phê duyệt, tạo secret reference và đăng ký metadata. Nhóm sản phẩm vẫn phải thiết kế schema, quản lý migration, quyết định chính sách lưu trữ nghiệp vụ và xác định cách khôi phục dữ liệu. Ranh giới này cần được ghi trong mô tả dịch vụ để người dùng không hiểu rằng “self-service” đồng nghĩa với chuyển toàn bộ trách nhiệm sang nhóm nền tảng.

### Công bố phần không thuộc phạm vi

Nêu rõ giới hạn giúp người dùng chọn đúng đường đi và giảm kỳ vọng sai. Tùy tổ chức, những nội dung sau có thể nằm ngoài phạm vi của một phiên bản IDP:

- Hỗ trợ mọi loại workload hoặc mọi cloud provider chưa được tích hợp và kiểm chứng.
- Cho phép người dùng tự cấp quyền quản trị rộng trên cluster hoặc cloud account.
- Tự động thiết kế kiến trúc nghiệp vụ, schema dữ liệu hoặc logic ứng dụng.
- Bảo đảm mọi dịch vụ được tạo ra đều đạt một SLO giống nhau.
- Thay thế hoàn toàn quy trình phê duyệt pháp lý, bảo mật hoặc thay đổi production của tổ chức.
- Vận hành thay cho nhóm sở hữu ứng dụng trong mọi sự cố của ứng dụng đó.

Phần ngoài phạm vi có thể được xem xét trong lộ trình tương lai, nhưng cần có quyết định sản phẩm, nguồn lực và tiêu chí hỗ trợ trước khi được công bố là khả năng được cam kết.

## 4. Biến khả năng thành lời cam kết có thể kiểm chứng

Một tính năng chỉ trở thành khả năng sản phẩm đáng tin cậy khi người dùng biết cách sử dụng, điều kiện áp dụng, kết quả mong đợi và nơi nhận hỗ trợ. Nhóm nền tảng nên mô tả mỗi khả năng như một hợp đồng dịch vụ.

Một hợp đồng khả năng tối thiểu nên có các phần sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tên và mục đích | Khả năng này giải quyết công việc nào? |
| Người dùng và quyền | Ai có thể sử dụng, ai phê duyệt và cần vai trò nào? |
| Điều kiện đầu vào | Cần team, owner, môi trường, quota hoặc metadata gì? |
| Phạm vi hỗ trợ | Loại dịch vụ, provider, region, runtime và phiên bản nào được hỗ trợ? |
| Kết quả | Tài nguyên, repository, pipeline hoặc metadata nào sẽ được tạo hay cập nhật? |
| Thời gian xử lý | Yêu cầu thường hoàn tất trong khoảng nào và điều gì có thể làm chậm? |
| Chất lượng dịch vụ | Mục tiêu khả dụng, độ trễ API hoặc thời gian hoàn tất là gì? |
| Bảo mật và audit | Chính sách nào được kiểm tra, sự kiện nào được ghi lại? |
| Giới hạn và chi phí | Quota, hạn mức, chi phí phát sinh và ngoại lệ nào áp dụng? |
| Hỗ trợ và ownership | Nhóm nào vận hành, nhận ticket và xử lý sự cố? |
| Thay đổi và ngừng hỗ trợ | Cách thông báo phiên bản mới, migration và deprecation ra sao? |

Không phải mọi khả năng đều cần cam kết cùng mức chất lượng. Ví dụ, API tiếp nhận yêu cầu có thể có SLO về khả dụng và độ trễ riêng; workflow cấp database có thể có mục tiêu thời gian hoàn tất cùng điều kiện phụ thuộc provider. Cần ghi rõ cách đo và cửa sổ thời gian để người dùng hiểu cam kết có ý nghĩa gì.

### Ví dụ hợp đồng cho khả năng tạo dịch vụ

Giả sử IDP cung cấp khả năng “Tạo dịch vụ API từ template chuẩn”. Một mô tả sản phẩm có thể như sau:

| Thuộc tính | Cam kết minh họa |
|---|---|
| Người dùng | Thành viên của team đã được đăng ký trong hệ thống danh tính |
| Đầu vào | Tên dịch vụ hợp lệ, owner, template version và môi trường khởi tạo |
| Phạm vi hỗ trợ | Template API đã được công bố trong service catalog; môi trường development |
| Kết quả | Repository, cấu hình build ban đầu, namespace development và catalog entry |
| Theo dõi | Mã job, trạng thái từng bước và liên kết kết quả |
| Kiểm soát | Kiểm tra quyền, naming convention, quota và policy trước khi cấp tài nguyên |
| Hỗ trợ | Nhóm nền tảng xử lý lỗi workflow và tích hợp; team sở hữu xử lý mã nguồn và cấu hình ứng dụng |
| Giới hạn | Không bao gồm cấp quyền production hoặc tự động thiết kế dữ liệu nghiệp vụ |

Các giá trị cụ thể về thời gian hoàn tất, khả dụng và hỗ trợ cần được xác lập từ năng lực vận hành đã kiểm chứng. Bảng trên mô tả cấu trúc của cam kết, không phải SLA mặc định.

## 5. Chọn mức độ trưởng thành và mức hỗ trợ

Không nên giới thiệu một khả năng mới với cùng mức cam kết như một dịch vụ đã vận hành ổn định. Nhóm nền tảng có thể công bố mức độ trưởng thành để người dùng hiểu độ phù hợp và rủi ro khi sử dụng.

| Mức | Ý nghĩa | Cách công bố |
|---|---|---|
| Thử nghiệm | Đang kiểm chứng nhu cầu hoặc kỹ thuật; có thể thay đổi nhanh | Nêu rõ giới hạn, nhóm dùng thử và cách gửi phản hồi |
| Preview | Đã có thể sử dụng trong phạm vi xác định nhưng còn giới hạn | Công bố điều kiện, rủi ro đã biết và hỗ trợ ở mức phù hợp |
| Được hỗ trợ | Đã có owner, tài liệu, quy trình vận hành và mục tiêu chất lượng | Đưa vào catalog chính thức và công bố kênh hỗ trợ |
| Ngừng phát triển / deprecation | Không khuyến nghị cho dịch vụ mới và có kế hoạch thay thế | Công bố thời điểm, phương án migration và hạn cuối hỗ trợ |

Tên các mức có thể khác nhau giữa tổ chức. Điều cần giữ nhất quán là tiêu chí chuyển mức. Một khả năng nên được xem là “được hỗ trợ” khi có owner rõ ràng, quy trình triển khai và phục hồi, tài liệu cập nhật, kiểm soát bảo mật, telemetry và cơ chế xử lý sự cố.

### Không cam kết vượt quá phần mình kiểm soát

IDP thường phụ thuộc source control, cloud provider, Kubernetes, hệ thống CI/CD, DNS hoặc secret manager. Nếu một provider gặp sự cố, workflow của IDP có thể bị ảnh hưởng. Cam kết cần phân biệt phần do nhóm nền tảng trực tiếp kiểm soát với phần phụ thuộc nhà cung cấp hoặc nhóm khác.

Ví dụ, nhóm nền tảng có thể cam kết API tiếp nhận yêu cầu đạt một mục tiêu khả dụng, trong khi thời gian cấp database phụ thuộc vào dịch vụ cloud và quota tài khoản. Khi công bố thời gian hoàn tất, cần chỉ rõ phép đo bắt đầu và kết thúc ở đâu, có tính thời gian chờ phê duyệt hay không và các trường hợp tạm dừng được xử lý thế nào.

## 6. Ưu tiên phạm vi theo giá trị và chi phí vận hành

Danh sách yêu cầu từ người dùng thường dài hơn năng lực của nhóm nền tảng. Việc ưu tiên cần xét đến mức độ đau của vấn đề, số người được hưởng lợi, tần suất tác vụ, mức giảm thời gian hoặc lỗi, độ rủi ro, chi phí xây dựng và chi phí duy trì.

Một ma trận đơn giản có thể hỗ trợ thảo luận:

| Tiêu chí | Câu hỏi gợi ý |
|---|---|
| Tác động | Khả năng này giảm bao nhiêu thời gian, lần bàn giao hoặc lỗi? |
| Phạm vi người dùng | Bao nhiêu team và loại dịch vụ có thể sử dụng? |
| Tần suất | Công việc xảy ra hằng ngày, hằng tuần hay chỉ vài lần mỗi năm? |
| Mức cấp thiết | Có đang chặn phát triển, release hoặc yêu cầu tuân thủ không? |
| Khả năng tái sử dụng | Có tạo ra một năng lực dùng chung hay chỉ giải quyết một trường hợp riêng? |
| Chi phí vòng đời | Ai xây dựng, nâng cấp, trực vận hành, xử lý lỗi và hỗ trợ người dùng? |
| Rủi ro | Tự động hóa có thể cấp sai quyền, tạo tài nguyên tốn kém hoặc gây ảnh hưởng production không? |
| Độ sẵn sàng phụ thuộc | API, provider, dữ liệu catalog và quy trình phê duyệt đã sẵn sàng chưa? |

Có thể dùng mô hình điểm để so sánh sơ bộ, nhưng điểm số không thay thế trao đổi với người dùng và đánh giá rủi ro. Một tính năng có nhiều người yêu cầu vẫn có thể không nên triển khai nếu chi phí vận hành quá lớn hoặc chưa có cơ chế bảo vệ phù hợp.

### Bắt đầu từ một lát cắt có giá trị

Thay vì cố xây dựng một cổng thông tin bao phủ mọi hệ thống, nhóm có thể chọn một đường đi có đầu cuối rõ ràng, ví dụ tạo dịch vụ API trong môi trường development. Đường đi này có thể gồm catalog, template, repository, pipeline cơ bản, namespace, policy và liên kết quan sát.

Khi đường đi hoạt động ổn định, nhóm có thể mở rộng sang database, staging, deployment production hoặc nhiều loại workload. Mỗi mở rộng cần trả lời được: người dùng nào cần, vấn đề nào được giải quyết, điều kiện hỗ trợ nào thay đổi và ai chịu trách nhiệm vận hành.

## 7. Đo giá trị đã cung cấp

Đo lường phải kiểm tra cả việc sử dụng và kết quả. Số lượt truy cập portal hoặc số template được tạo chỉ cho biết hoạt động, chưa chứng minh lập trình viên hoàn thành công việc tốt hơn.

| Nhóm chỉ số | Ví dụ | Cách diễn giải |
|---|---|---|
| Adoption | Số team sử dụng, tỷ lệ dịch vụ mới đi qua golden path | Cho biết mức chấp nhận của người dùng mục tiêu |
| Time to value | Thời gian từ yêu cầu đến khi repository hoặc môi trường sẵn sàng | Cho biết người dùng chờ bao lâu để bắt đầu công việc |
| Self-service completion | Tỷ lệ job hoàn tất không cần can thiệp thủ công | Cho biết quy trình có tự phục vụ được không |
| Reliability | Tỷ lệ job thành công, retry, timeout và thời gian gián đoạn | Cho biết khả năng cung cấp có ổn định không |
| Developer experience | Phản hồi sau tác vụ, mức dễ tìm tài liệu, số lần cần hỏi hỗ trợ | Cho biết trải nghiệm có thực sự thuận tiện không |
| Governance | Tỷ lệ yêu cầu tuân thủ policy, audit completeness và vi phạm | Cho biết guardrail có được thực thi hiệu quả không |
| Cost to serve | Chi phí vận hành trên mỗi yêu cầu hoặc mỗi team được hỗ trợ | Cho biết mô hình cung cấp có bền vững không |

Nên kết hợp dữ liệu định lượng với phỏng vấn và quan sát. Một tỷ lệ job thành công cao nhưng người dùng phải điền quá nhiều trường hoặc không hiểu thông báo lỗi vẫn có thể là trải nghiệm kém. Ngược lại, thời gian cấp phát thấp nhưng tạo ra tài nguyên dư thừa có thể làm tăng chi phí và rủi ro.

### Phân biệt đầu ra, kết quả và tác động

- **Đầu ra:** portal, template, API hoặc workflow được phát hành.
- **Kết quả:** lập trình viên tạo dịch vụ nhanh hơn, giảm số ticket hoặc hoàn tất quy trình tự phục vụ nhiều hơn.
- **Tác động:** thời gian đưa tính năng đến người dùng giảm, chất lượng vận hành cải thiện hoặc nhóm sản phẩm có thêm thời gian tập trung vào logic nghiệp vụ.

Nhóm nền tảng nên theo dõi cả ba mức để tránh tối ưu số lượng tính năng mà không cải thiện kết quả thực tế.

## 8. Quản lý thay đổi và kỳ vọng người dùng

Phạm vi IDP sẽ thay đổi khi công nghệ, nhu cầu và chính sách của tổ chức thay đổi. Một khả năng được hỗ trợ hôm nay có thể cần nâng phiên bản, giới hạn lại hoặc ngừng hỗ trợ. Thay đổi cần được quản lý như thay đổi của sản phẩm có người dùng phụ thuộc.

Nhóm nền tảng nên:

- Công bố owner, phiên bản, trạng thái hỗ trợ và tài liệu cho mỗi khả năng trong catalog.
- Thông báo trước thay đổi ảnh hưởng đến API, template, workflow hoặc policy.
- Cung cấp hướng dẫn migration và khoảng thời gian chuyển tiếp hợp lý.
- Theo dõi mức sử dụng trước khi ngừng một khả năng để xác định nhóm bị ảnh hưởng.
- Ghi nhận lý do thay đổi và kênh hỗ trợ trong giai đoạn chuyển tiếp.
- Không âm thầm thay đổi mặc định có thể làm thay đổi quyền, chi phí hoặc hành vi của dịch vụ đang chạy.

API và template cần có phiên bản hoặc quy tắc tương thích phù hợp. Ví dụ, một template `service-api@2` đã được dùng để tạo dịch vụ không nên tự thay đổi nội dung hồi tố chỉ vì nhóm nền tảng phát hành `service-api@3`. Nếu cần nâng cấp dịch vụ hiện có, hãy cung cấp một quy trình migration có thể kiểm tra và có phương án xử lý khi thất bại.

## 9. Ví dụ: xác định phạm vi phiên bản đầu tiên của IDP

Giả sử tổ chức có nhiều nhóm phát triển, mỗi nhóm đang tự tạo repository, pipeline và namespace theo cách riêng. Nhóm nền tảng chọn vấn đề “khởi tạo dịch vụ API mới mất nhiều ngày và thường thiếu metadata owner”.

Một phạm vi phiên bản đầu tiên có thể được xác định như sau:

**Người dùng mục tiêu:** lập trình viên thuộc các team đã có owner và quyền truy cập được đăng ký.

**Công việc được hỗ trợ:** tạo một dịch vụ API mới trong môi trường development từ template được công bố.

**Khả năng được cam kết:**

1. Tìm và chọn template dịch vụ API trong catalog.
2. Kiểm tra tên dịch vụ, team owner và tham số bắt buộc.
3. Tạo repository từ template có phiên bản.
4. Tạo cấu hình build và pipeline cơ bản.
5. Cấp namespace development theo quota và policy.
6. Đăng ký service metadata và trả lại liên kết repository, tài liệu cùng trạng thái job.

**Yêu cầu chất lượng:** job có trạng thái bền vững; yêu cầu có thể truy vết; thao tác gửi lại không tạo tài nguyên trùng; lỗi được phân loại và có hướng dẫn; log không làm lộ secret.

**Giới hạn:** chưa bao gồm database production, cấp quyền quản trị cluster, thiết kế kiến trúc ứng dụng hoặc vận hành thay nhóm sở hữu dịch vụ.

**Chỉ số đánh giá:** thời gian khởi tạo trung vị, tỷ lệ job hoàn tất tự động, tỷ lệ metadata owner hợp lệ, số ticket cần hỗ trợ và phản hồi của các team thử nghiệm.

Phạm vi này đủ để kiểm chứng một giá trị xuyên suốt từ yêu cầu đến kết quả. Khi có dữ liệu sử dụng và vận hành, nhóm có thể quyết định mở rộng sang database, staging hoặc nhiều template khác. Nếu tỷ lệ lỗi tập trung ở bước tạo namespace, nhóm có thể cải thiện adapter và policy trước khi mở rộng thêm chức năng.

## Câu hỏi tự kiểm tra

1. Vì sao mô tả giá trị IDP bằng công việc người dùng hoàn thành hữu ích hơn mô tả bằng danh sách công nghệ?
2. Những vai trò nào sử dụng hoặc chịu ảnh hưởng bởi IDP, và nhu cầu của họ khác nhau ra sao?
3. Một hợp đồng khả năng cần công bố những thông tin nào để người dùng hiểu điều kiện và chất lượng được cam kết?
4. Vì sao cần phân biệt phần do nhóm nền tảng kiểm soát với phần phụ thuộc cloud provider hoặc hệ thống khác?
5. Khi nào một khả năng nên được công bố là thử nghiệm, preview hay được hỗ trợ?
6. Nhóm nền tảng có thể dùng những chỉ số nào để chứng minh IDP giảm ma sát mà vẫn duy trì guardrail?
7. Với ví dụ tạo dịch vụ API, đâu là trách nhiệm của IDP và đâu là trách nhiệm của nhóm sở hữu dịch vụ?

Giá trị và phạm vi của IDP cần được xem xét liên tục dựa trên công việc thực tế của lập trình viên, kết quả vận hành và khả năng hỗ trợ của nhóm nền tảng. Khi lời hứa sản phẩm được diễn đạt rõ, đo được và có owner, người dùng biết điều gì có thể tự phục vụ, nhóm nền tảng biết điều gì phải duy trì và tổ chức có cơ sở để ưu tiên đầu tư tiếp theo.
