# Chọn trường hợp sử dụng phổ biến có giá trị khi chuẩn hóa

Một Internal Developer Platform (IDP) có thể hỗ trợ rất nhiều công việc: tạo dịch vụ, cấp môi trường, yêu cầu cơ sở dữ liệu, cấu hình pipeline, triển khai, quản lý secrets và theo dõi vận hành. Tuy nhiên, đội nền tảng thường có nguồn lực giới hạn. Nếu cố gắng tự động hóa mọi yêu cầu cùng lúc, sản phẩm dễ trở thành tập hợp workflow rời rạc, khó duy trì và chưa chắc giải quyết được trở ngại lớn nhất của lập trình viên.

Vì vậy, cần chọn những trường hợp sử dụng (use case) có giá trị rõ ràng và có đủ điểm chung để chuẩn hóa. Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được xem như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Việc lựa chọn use case cần kết nối nhu cầu của người dùng với service catalog, template, self-service API, guardrail, năng lực vận hành và cách đo trải nghiệm nhà phát triển.

## 1. Hiểu đúng trường hợp sử dụng và giá trị chuẩn hóa

### 1.1. Trường hợp sử dụng mô tả một công việc có kết quả cụ thể

Use case mô tả một nhóm người dùng thực hiện một công việc trong một bối cảnh cụ thể để đạt được kết quả xác định. Nó cho biết ai khởi tạo công việc, điều gì kích hoạt nhu cầu, các bước chính, hệ thống hoặc vai trò tham gia, điều kiện hoàn tất và những trường hợp ngoại lệ cần xử lý.

Ví dụ, “xây portal cho lập trình viên” là một ý tưởng giải pháp khá rộng. Một use case cụ thể hơn là:

> Khi một nhóm bắt đầu phát triển dịch vụ HTTP mới, lập trình viên cần khởi tạo repository có cấu hình build, kiểm thử và triển khai được tổ chức hỗ trợ, để nhóm có thể đưa dịch vụ lên môi trường thử nghiệm với các kiểm soát cơ bản đã được áp dụng.

Use case này có thể được hỗ trợ bằng template, service catalog và workflow tự phục vụ. Cách diễn đạt giữ trọng tâm ở công việc và kết quả; nhóm nền tảng có thể đánh giá nhiều cách triển khai trước khi quyết định thiết kế.

### 1.2. Chuẩn hóa là tạo cách làm chung cho phần việc có quy luật

Chuẩn hóa nghĩa là xác định những đầu vào, bước xử lý, quy tắc, kết quả và cách kiểm soát có thể dùng chung cho nhiều lần thực hiện hoặc nhiều nhóm. Nó giúp giảm quyết định phải lặp lại, hạn chế sai khác không cần thiết và tạo ra một quy trình có thể hỗ trợ lâu dài.

Một use case thường có tiềm năng chuẩn hóa khi:

- Công việc xảy ra thường xuyên hoặc ảnh hưởng đến nhiều nhóm.
- Người dùng có mục tiêu và kết quả tương đối giống nhau.
- Các bước chính và dữ liệu đầu vào có thể mô tả rõ.
- Có quy tắc kỹ thuật hoặc chính sách có thể kiểm tra lặp lại.
- Có thể tạo một lộ trình mặc định an toàn mà vẫn cho phép cấu hình trong giới hạn.
- Kết quả có thể quan sát và đo lường.

Chuẩn hóa không có nghĩa mọi dịch vụ phải giống nhau. Phần dùng chung có thể là quy trình cấp tài nguyên, cách quản lý danh tính, metadata, kiểm tra chính sách và cách trả trạng thái. Những tham số phụ thuộc vào loại dịch vụ hoặc môi trường vẫn có thể được cấu hình theo lựa chọn được hỗ trợ.

### 1.3. Phân biệt tần suất với giá trị

Một công việc xuất hiện thường xuyên chưa chắc là use case nên làm đầu tiên. Nếu thao tác chỉ mất vài giây, ít gây lỗi và không tạo thời gian chờ đáng kể, lợi ích tự động hóa có thể thấp. Ngược lại, một yêu cầu xảy ra ít hơn nhưng chặn việc đưa hệ thống trọng yếu vào vận hành hoặc liên quan đến rủi ro bảo mật lớn có thể có mức ưu tiên cao.

Giá trị cần được nhìn từ nhiều phía: thời gian và công sức người dùng tiết kiệm được, số nhóm hưởng lợi, mức giảm lỗi và rủi ro, khả năng tái sử dụng của năng lực nền tảng, chi phí duy trì và ảnh hưởng đến hoạt động vận hành.

## 2. Lập danh mục use case từ công việc thực tế

Trước khi chấm điểm, hãy lập danh sách những công việc mà các nhóm đang thực hiện. Nguồn thông tin có thể đến từ phỏng vấn, quan sát quy trình, ticket, lịch sử pipeline, yêu cầu cấp quyền, dữ liệu sử dụng công cụ và trao đổi với đội vận hành.

### 2.1. Khảo sát theo vòng đời dịch vụ

Có thể dùng vòng đời dịch vụ làm khung để không bỏ sót công việc quan trọng:

| Giai đoạn | Ví dụ use case | Câu hỏi khám phá |
|---|---|---|
| Khám phá | Tìm dịch vụ, thư viện, template và nhóm sở hữu | Người dùng có tìm được thành phần phù hợp và biết ai hỗ trợ không? |
| Khởi tạo | Tạo repository và cấu hình dịch vụ mới | Nhóm phải tự ghép những thành phần nào trước khi viết tính năng? |
| Cấp tài nguyên | Yêu cầu namespace, database, queue hoặc môi trường | Công việc nào phải chờ ticket hoặc nhập lại thông tin? |
| Phát triển và kiểm tra | Chạy build, test, kiểm tra chất lượng và bảo mật | Các bước nào đang khác nhau giữa các nhóm dù yêu cầu tương tự? |
| Triển khai | Phát hành lên môi trường thử nghiệm hoặc production | Bước nào thường gây chờ, làm lại hoặc khó xác định trạng thái? |
| Vận hành | Tìm dashboard, log, trace, cảnh báo và runbook | Khi dịch vụ có vấn đề, người trực cần tìm thông tin ở đâu? |
| Thay đổi vòng đời | Nâng cấp runtime, đổi cấu hình, chuyển ownership hoặc ngừng dịch vụ | Có công việc định kỳ nào dễ bị quên hoặc thiếu bằng chứng hoàn tất? |

Danh mục này là khung gợi ý, không phải danh sách tính năng bắt buộc. Mỗi tổ chức cần bổ sung những use case đặc thù của sản phẩm, kiến trúc, yêu cầu quản trị và cách vận hành của mình.

### 2.2. Ghi lại công việc cùng bằng chứng

Với mỗi ứng viên, ghi tối thiểu:

- Nhóm người dùng và vai trò trực tiếp thực hiện.
- Sự kiện hoặc nhu cầu kích hoạt công việc.
- Kết quả mà người dùng cần đạt và tiêu chí hoàn tất.
- Các bước hiện tại, hệ thống tham gia và điểm bàn giao.
- Tần suất, số nhóm hoặc dịch vụ bị ảnh hưởng.
- Thời gian xử lý, thời gian chờ và số lần làm lại nếu có dữ liệu.
- Lỗi thường gặp, rủi ro và yêu cầu kiểm soát.
- Các biến thể giữa nhóm, loại dịch vụ hoặc môi trường.
- Nguồn bằng chứng và mức độ tin cậy của nhận định.

Phân biệt dữ liệu quan sát được với giả thuyết. Ví dụ, “mỗi yêu cầu mất ba ngày” cần được làm rõ: đó là trung vị hay trường hợp dài nhất, thời gian được đo từ lúc nào đến lúc nào, có bao nhiêu yêu cầu trong mẫu và phần lớn thời gian nằm ở bước nào.

### 2.3. Tách một công việc lớn thành use case có thể đánh giá

“Đưa dịch vụ lên production” có thể bao gồm nhiều công việc với người dùng, chính sách và rủi ro khác nhau: tạo pipeline, xin quyền phát hành, kiểm tra artifact, phê duyệt thay đổi, triển khai và xác nhận sức khỏe. Nếu gom tất cả thành một mục, khó xác định phần nào có thể chuẩn hóa và phần nào cần quyết định chuyên môn.

Hãy chia theo kết quả có thể nhận biết và ranh giới trách nhiệm. Một use case đủ cụ thể để người dùng có thể kể lại lần gần nhất họ thực hiện nó, còn nhóm nền tảng có thể mô tả đầu vào, đầu ra và điều kiện hoàn tất.

## 3. Đánh giá tiềm năng chuẩn hóa

Sau khi có danh mục, hãy xem mức độ giống nhau giữa các lần thực hiện. Sự giống nhau quan trọng hơn số lượng công cụ mà use case đang sử dụng.

### 3.1. So sánh đầu vào, quy trình và kết quả

Với mỗi use case, hãy đối chiếu:

| Thành phần | Dấu hiệu thuận lợi cho chuẩn hóa | Dấu hiệu cần xem xét thêm |
|---|---|---|
| Đầu vào | Có tập trường thông tin ổn định, xác định được nguồn dữ liệu | Mỗi nhóm cung cấp dữ liệu hoàn toàn khác nhau hoặc chưa có định nghĩa chung |
| Các bước | Có luồng chính lặp lại và thứ tự xử lý tương đối ổn định | Luồng thay đổi lớn theo từng dịch vụ hoặc phụ thuộc nhiều quyết định tùy tình huống |
| Quy tắc | Có thể diễn đạt thành chính sách hoặc kiểm tra tự động | Quyết định phụ thuộc đánh giá chuyên môn và bối cảnh chưa thể mô hình hóa |
| Kết quả | Có đầu ra rõ ràng, tiêu chí hoàn tất thống nhất | Khái niệm “hoàn tất” khác nhau giữa các bên hoặc chưa được xác định |
| Ngoại lệ | Số lượng ngoại lệ có thể quản lý, có đường xử lý riêng | Ngoại lệ chiếm phần lớn trường hợp hoặc chưa có người chịu trách nhiệm |
| Vận hành | Có thể theo dõi, thử lại và khôi phục bằng cơ chế chung | Thất bại có tác động khó dự đoán hoặc đòi hỏi thao tác thủ công đặc thù |

Không cần mọi trường hợp phải giống nhau tuyệt đối. Hãy xác định phần cốt lõi có thể dùng chung, các tham số được phép thay đổi và những điều kiện cần chuyển sang quy trình ngoại lệ.

### 3.2. Tìm phần dùng chung giữa các nhóm

Ví dụ, nhóm phát triển API, nhóm xử lý dữ liệu và nhóm xây dựng worker nền có thể dùng runtime khác nhau. Tuy nhiên, họ vẫn có thể chia sẻ một số bước:

- Khai báo tên dịch vụ, nhóm sở hữu và môi trường.
- Tạo repository và gắn metadata vào service catalog.
- Kiểm tra quyền, nhãn chi phí và chính sách bảo mật.
- Cấp một số loại tài nguyên theo yêu cầu đã xác thực.
- Đưa thông tin vận hành và tài liệu vào catalog.

Phần khác nhau có thể nằm ở cấu hình runtime, tài nguyên chuyên biệt, cách kiểm thử hoặc chiến lược phát hành. Nền tảng nên chuẩn hóa những phần có lợi ích chung và giữ điểm mở rộng rõ ràng cho phần đặc thù.

### 3.3. Nhận diện rủi ro khi chuẩn hóa quá mức

Chuẩn hóa không phù hợp có thể tạo ra một golden path cứng nhắc, khiến nhóm phải tìm cách lách quy trình hoặc duy trì bản sao riêng. Trước khi đưa use case vào lộ trình chuẩn, hãy hỏi:

- Quy trình chung có làm mất yêu cầu đặc thù quan trọng không?
- Các mặc định có phù hợp với nhiều nhóm và loại dịch vụ không?
- Người dùng có thể hiểu và cấu hình các lựa chọn hợp lệ không?
- Khi cần ngoại lệ, ai phê duyệt và ai chịu trách nhiệm duy trì?
- Nền tảng có thể hỗ trợ nhiều phiên bản mà không tạo gánh nặng quá lớn không?

Nếu câu trả lời chưa rõ, có thể thử nghiệm với một nhóm hoặc một loại dịch vụ trước, thay vì áp dụng trên toàn tổ chức.

## 4. Chấm điểm giá trị của use case

Tiềm năng chuẩn hóa chỉ là một phần của quyết định. Một use case có quy trình rất ổn định nhưng hầu như không ai cần có thể không đáng đầu tư. Ngược lại, một nhu cầu có tác động cao nhưng quá nhiều biến thể có thể cần được chia nhỏ trước.

### 4.1. Các tiêu chí đánh giá

Có thể dùng thang điểm từ 1 đến 5 cho các tiêu chí sau. Điểm cao biểu thị mức thuận lợi hoặc giá trị cao hơn; cần thống nhất định nghĩa trước khi chấm.

| Tiêu chí | Điểm cao khi... | Cần tránh hiểu nhầm |
|---|---|---|
| Tần suất | Công việc xảy ra thường xuyên hoặc gắn với mỗi lần tạo/phát hành dịch vụ | Tần suất cao không tự động đồng nghĩa giá trị cao |
| Mức độ đau | Người dùng mất nhiều thời gian, gặp lỗi, chờ lâu hoặc phải làm lại | Cần có bằng chứng từ người thực hiện và dữ liệu quy trình |
| Phạm vi hưởng lợi | Nhiều nhóm, dịch vụ hoặc vai trò cùng gặp vấn đề | Không đếm trùng người dùng hoặc dịch vụ trong cùng một nhóm |
| Tác động tổ chức | Cải thiện lead time, độ tin cậy, bảo mật, chi phí hoặc khả năng kiểm soát | Phân biệt lợi ích đo được với kỳ vọng chưa kiểm chứng |
| Tiềm năng chuẩn hóa | Đầu vào, luồng chính, quy tắc và kết quả có nhiều điểm chung | Không chấm cao chỉ vì giải pháp có thể viết thành script |
| Khả năng thực hiện | Có hệ thống tích hợp, dữ liệu, chủ sở hữu và năng lực triển khai phù hợp | Điểm cao không có nghĩa bỏ qua rủi ro kỹ thuật hoặc bảo mật |

Ngoài điểm số, ghi riêng mức độ nghiêm trọng của rủi ro, nghĩa vụ tuân thủ và phụ thuộc bắt buộc. Một kiểm soát bảo mật bắt buộc không nên bị loại khỏi kế hoạch chỉ vì tần suất thấp.

### 4.2. Dùng trọng số khi cần so sánh

Một mô hình minh họa có thể ưu tiên mức độ đau, phạm vi hưởng lợi và tiềm năng chuẩn hóa:

\[
S = 0.20F + 0.25P + 0.15R + 0.15I + 0.20N + 0.05E
\]

Trong đó:

- \(F\): tần suất.
- \(P\): mức độ đau hoặc trở ngại.
- \(R\): phạm vi hưởng lợi.
- \(I\): tác động đối với tổ chức.
- \(N\): tiềm năng chuẩn hóa.
- \(E\): khả năng thực hiện.

Mỗi tiêu chí được chấm từ 1 đến 5. Trọng số chỉ là ví dụ để tạo cuộc thảo luận minh bạch; tổ chức cần điều chỉnh theo mục tiêu sản phẩm và kiểm tra xem kết quả có phản ánh đúng ưu tiên thực tế hay không. Không dùng điểm tổng để thay thế quyết định về rủi ro, nghĩa vụ tuân thủ hoặc tính khả thi bắt buộc.

### 4.3. Ví dụ so sánh một số ứng viên

Giả sử một tổ chức đang xem xét ba use case. Điểm dưới đây chỉ nhằm minh họa cách so sánh, không phải số liệu của một tổ chức thực tế.

| Use case | Tần suất | Mức độ đau | Phạm vi | Tác động | Chuẩn hóa | Khả thi | Điểm minh họa |
|---|---:|---:|---:|---:|---:|---:|---:|
| Khởi tạo dịch vụ HTTP mới | 5 | 4 | 5 | 4 | 5 | 4 | 4,55 |
| Yêu cầu môi trường thử nghiệm | 4 | 5 | 4 | 4 | 4 | 3 | 4,20 |
| Thay đổi kiến trúc dữ liệu đặc thù | 2 | 4 | 2 | 4 | 2 | 2 | 2,80 |

Với trọng số ở trên, khởi tạo dịch vụ HTTP có điểm minh họa cao vì công việc phổ biến, nhiều nhóm hưởng lợi và có quy trình nền tương đối giống nhau. Yêu cầu môi trường thử nghiệm cũng đáng ưu tiên vì thời gian chờ và mức độ đau cao, dù khả năng thực hiện phụ thuộc vào tích hợp cấp phát và chính sách môi trường. Thay đổi kiến trúc dữ liệu đặc thù có thể cần quy trình tư vấn chuyên môn thay vì một golden path tự phục vụ chung.

Điểm số giúp so sánh có cấu trúc. Trước khi quyết định, nhóm cần xác minh dữ liệu đầu vào, kiểm tra rủi ro và trao đổi với người dùng đại diện.

## 5. Các nhóm use case thường có giá trị khi chuẩn hóa

Những nhóm dưới đây thường là nơi có thể tìm thấy công việc lặp lại trong nhiều tổ chức. Chúng là ứng viên để khảo sát, không phải danh sách cần triển khai đồng loạt.

### 5.1. Khởi tạo dịch vụ mới

**Người dùng:** lập trình viên và tech lead.

**Kết quả:** có repository và dịch vụ ban đầu với cấu hình build, test, metadata và pipeline cơ bản.

**Năng lực IDP:** service catalog, template, golden path và workflow tạo repository.

**Giá trị chuẩn hóa:** nhiều dịch vụ mới cần cùng một tập bước ban đầu; template giúp giảm sao chép thủ công và giữ cấu hình nền nhất quán.

**Ngoại lệ cần quản lý:** loại runtime đặc thù, yêu cầu kiến trúc khác biệt hoặc dịch vụ có mức độ quan trọng cao.

### 5.2. Cấp môi trường và tài nguyên phát triển

**Người dùng:** lập trình viên, đội nền tảng và đội cloud.

**Kết quả:** có môi trường hoặc tài nguyên phù hợp để phát triển và kiểm thử.

**Năng lực IDP:** self-service API, workflow điều phối, resource catalog, hạn mức và policy-as-code.

**Giá trị chuẩn hóa:** yêu cầu phổ biến có thể được kiểm tra quyền, hạn mức, nhãn chi phí và cấu hình mặc định tự động.

**Ngoại lệ cần quản lý:** tài nguyên nhạy cảm, vượt hạn mức, yêu cầu mạng đặc biệt hoặc môi trường production.

### 5.3. Tạo và quản lý thành phần dùng chung

**Người dùng:** lập trình viên và nhóm sở hữu nền tảng dữ liệu hoặc middleware.

**Kết quả:** có database, queue, cache hoặc thành phần dùng chung đã được cấu hình theo tiêu chuẩn.

**Năng lực IDP:** catalog tài nguyên, API cấp phát, template cấu hình, quản lý quyền và thông tin vòng đời.

**Giá trị chuẩn hóa:** nhiều nhóm cần cùng loại dịch vụ hạ tầng và có thể dùng chung quy tắc cấp phát, backup, mã hóa, tagging và ownership.

**Ngoại lệ cần quản lý:** yêu cầu dung lượng, hiệu năng, vùng dữ liệu hoặc cấu hình bảo vệ đặc biệt.

### 5.4. Thiết lập pipeline và quy trình phát hành

**Người dùng:** lập trình viên, tech lead và đội vận hành.

**Kết quả:** dịch vụ có pipeline kiểm tra, đóng gói và triển khai phù hợp với loại ứng dụng.

**Năng lực IDP:** template pipeline, thư viện workflow, tích hợp hệ thống CI/CD và policy checks.

**Giá trị chuẩn hóa:** các bước kiểm tra mã nguồn, artifact, bảo mật và triển khai có thể được tái sử dụng.

**Ngoại lệ cần quản lý:** chiến lược phát hành riêng, hệ thống cũ hoặc yêu cầu phê duyệt theo mức độ rủi ro.

### 5.5. Thiết lập khả năng quan sát và hỗ trợ vận hành

**Người dùng:** lập trình viên và SRE.

**Kết quả:** dịch vụ có dashboard, log, trace, cảnh báo, runbook và thông tin liên hệ cần thiết.

**Năng lực IDP:** template observability, metadata catalog, tích hợp monitoring và hướng dẫn vận hành.

**Giá trị chuẩn hóa:** mỗi dịch vụ có thể bắt đầu với bộ tín hiệu và thông tin ownership nhất quán.

**Ngoại lệ cần quản lý:** yêu cầu SLO, lưu trữ dữ liệu quan sát hoặc quy tắc cảnh báo theo đặc thù sản phẩm.

### 5.6. Quản lý quyền và secrets

**Người dùng:** lập trình viên, đội bảo mật và chủ sở hữu hệ thống.

**Kết quả:** danh tính dịch vụ và quyền truy cập được cấp theo vai trò, có thể truy vết và thu hồi.

**Năng lực IDP:** tích hợp identity provider, secrets manager, workflow phê duyệt và audit log.

**Giá trị chuẩn hóa:** các quy tắc xác thực, cấp quyền tối thiểu, luân chuyển bí mật và ghi nhận thay đổi có thể được áp dụng nhất quán.

**Ngoại lệ cần quản lý:** quyền đặc quyền, truy cập dữ liệu nhạy cảm và trường hợp cần phê duyệt bổ sung.

### 5.7. Nâng cấp và kết thúc vòng đời dịch vụ

**Người dùng:** nhóm sở hữu dịch vụ và đội nền tảng.

**Kết quả:** dịch vụ được nâng cấp runtime hoặc ngừng hoạt động an toàn, tài nguyên được xử lý và ownership được cập nhật.

**Năng lực IDP:** catalog, thông báo vòng đời, migration workflow, kiểm tra phụ thuộc và quy trình decommission.

**Giá trị chuẩn hóa:** giảm dịch vụ bị bỏ quên, tài nguyên không còn sử dụng và rủi ro từ phiên bản hết hỗ trợ.

**Ngoại lệ cần quản lý:** hệ thống trọng yếu, dữ liệu phải lưu giữ hoặc phụ thuộc chưa thể di chuyển.

## 6. Chọn use case đầu tiên cho một golden path

Use case đầu tiên nên đủ phổ biến để có người dùng thật, đủ rõ để xây dựng luồng hoàn chỉnh và đủ nhỏ để đội nền tảng có thể vận hành, đo lường và cải tiến.

### 6.1. Xác định phạm vi tối thiểu

Với use case khởi tạo dịch vụ HTTP, phạm vi đầu tiên có thể gồm:

1. Chọn loại dịch vụ và template trong catalog.
2. Nhập tên dịch vụ, nhóm sở hữu và một số tham số cần thiết.
3. Tạo repository từ template đã kiểm tra.
4. Thiết lập pipeline build và test cơ bản.
5. Gắn metadata và liên kết tài liệu vào catalog.
6. Hướng dẫn người dùng triển khai lên môi trường thử nghiệm.

Việc cấp database hoặc triển khai production có thể được bổ sung sau nếu chúng làm tăng đáng kể phụ thuộc, rủi ro hoặc thời gian đưa phiên bản đầu tiên vào sử dụng. Phạm vi tối thiểu vẫn phải có đủ kiểm soát cần thiết cho môi trường mà nó phục vụ.

### 6.2. Định nghĩa hợp đồng của use case

Trước khi triển khai, hãy viết rõ:

| Thành phần | Ví dụ cho use case khởi tạo dịch vụ |
|---|---|
| Người khởi tạo | Lập trình viên thuộc nhóm đã được cấp quyền |
| Điều kiện đầu vào | Tên dịch vụ hợp lệ, nhóm sở hữu, loại runtime được hỗ trợ |
| Kết quả | Repository được tạo, metadata được đăng ký, pipeline cơ bản sẵn sàng |
| Kiểm soát | Quyền tạo repository, quy tắc đặt tên, owner và policy của template |
| Trạng thái | Đang xác thực, đang tạo, thành công hoặc thất bại kèm lý do |
| Trách nhiệm | Đội nền tảng sở hữu template và workflow; nhóm phát triển sở hữu mã nguồn và dịch vụ |
| Ngoại lệ | Tên trùng, runtime chưa hỗ trợ, quyền không đủ hoặc template lỗi thời |
| Chỉ số kết quả | Thời gian đến lần build thành công đầu tiên, tỷ lệ tạo thành công và phản hồi người dùng |

Hợp đồng giúp các bên hiểu rõ phạm vi và tránh tranh luận muộn về việc một use case đã hoàn tất hay chưa.

### 6.3. Thử nghiệm với nhóm đại diện

Chọn một số nhóm có đặc điểm khác nhau nhưng vẫn thuộc phạm vi hỗ trợ. Quan sát họ thực hiện use case mà không hướng dẫn từng bước ngay từ đầu. Ghi lại nơi họ dừng lại, trường thông tin khó hiểu, lỗi gặp phải và những điểm họ muốn tùy chỉnh.

Thử nghiệm cần kiểm tra cả trường hợp thành công và thất bại: tên dịch vụ không hợp lệ, thiếu quyền, template không còn phiên bản phù hợp hoặc hệ thống phụ thuộc tạm thời không sẵn sàng. Một golden path chỉ hoạt động với người tạo ra nó chưa đủ để xem là dễ dùng.

## 7. Kết nối use case với năng lực IDP

Sau khi chọn use case, xác định năng lực nền tảng nào cần có và thành phần nào có thể tái sử dụng cho use case khác.

| Nhu cầu trong use case | Năng lực nền tảng | Thành phần hoặc cơ chế có thể dùng chung |
|---|---|---|
| Tìm lựa chọn và tài liệu | Service catalog | Metadata schema, ownership, liên kết repository và tài liệu |
| Khởi tạo cấu trúc dịch vụ | Template và golden path | Template engine, phiên bản template, quy tắc đầu vào |
| Gửi yêu cầu tài nguyên | Self-service API | Xác thực, phân quyền, validation, trạng thái và audit |
| Điều phối nhiều bước | Workflow engine | Idempotency, retry, timeout, xử lý lỗi và thông báo |
| Kiểm tra ràng buộc | Guardrail và policy-as-code | Bộ policy dùng chung, thông báo vi phạm, quy trình ngoại lệ |
| Theo dõi kết quả | Observability và product analytics | Event schema, dashboard, chỉ số lead time và tỷ lệ hoàn tất |

Một năng lực dùng chung chỉ nên được xây dựng khi có nhu cầu thực tế và chủ sở hữu rõ ràng. Không cần tạo một hệ thống điều phối phức tạp chỉ để phục vụ một bước hiếm gặp nếu một tích hợp đơn giản đã đáp ứng được yêu cầu.

## 8. Đo lường giá trị sau khi chuẩn hóa

Đo lường phải phản ánh công việc người dùng hoàn thành và chất lượng của quy trình. Chọn một tập chỉ số nhỏ, có định nghĩa rõ và có đường cơ sở trước khi triển khai.

| Mục tiêu | Chỉ số gợi ý | Cách đọc |
|---|---|---|
| Rút ngắn thời gian bắt đầu | Thời gian từ yêu cầu đến lần build hoặc triển khai đầu tiên thành công | So sánh theo cùng loại dịch vụ và điều kiện đầu vào |
| Giảm hàng đợi | Thời gian chờ cấp tài nguyên, quyền và phê duyệt | Tách thời gian xử lý chủ động khỏi thời gian đợi |
| Giảm thao tác thủ công | Số bước cần can thiệp và số lần nhập lại dữ liệu | Kiểm tra xem thao tác được loại bỏ hay chỉ chuyển sang nhóm khác |
| Tăng khả năng tự phục vụ | Tỷ lệ yêu cầu hợp lệ hoàn tất không cần hỗ trợ | Theo dõi cả tỷ lệ thất bại và nguyên nhân |
| Giảm làm lại | Tỷ lệ yêu cầu bị trả về, pipeline lỗi do cấu hình ban đầu | Phân loại lỗi theo template, dữ liệu đầu vào và hệ thống phụ thuộc |
| Giữ chất lượng và kiểm soát | Tỷ lệ tuân thủ policy, sự cố và ngoại lệ | Xác nhận cải thiện tốc độ không làm suy giảm yêu cầu bảo vệ |
| Cải thiện trải nghiệm | Mức độ dễ hoàn thành công việc và phản hồi định tính | Hỏi về công việc cụ thể, không chỉ hỏi mức hài lòng chung |

Không nên tối ưu một chỉ số riêng lẻ. Ví dụ, tăng tỷ lệ tự phục vụ bằng cách bỏ qua phê duyệt có thể làm giảm thời gian xử lý nhưng tăng rủi ro. Mục tiêu là giảm công sức và thời gian không tạo giá trị trong khi vẫn giữ chất lượng, độ tin cậy và kiểm soát cần thiết.

Khi có thể, hãy phân tích phân bố thay vì chỉ dùng trung bình. Trung vị và các phân vị cao giúp nhìn thấy trải nghiệm của phần lớn người dùng và các trường hợp thường bị chờ lâu. Cũng cần theo dõi số lượng mẫu và thay đổi về cơ cấu use case để tránh kết luận sai.

## 9. Những sai lầm khi lựa chọn use case

- **Chọn theo sở thích công nghệ:** một công cụ mới có thể hấp dẫn nhưng không giải quyết vấn đề có tác động lớn. Hãy bắt đầu từ bằng chứng công việc.
- **Chỉ chọn việc dễ tự động hóa:** thao tác dễ viết script chưa chắc là điểm nghẽn quan trọng. Cần so sánh giá trị và chi phí duy trì.
- **Đồng nhất phổ biến với phù hợp:** một quy trình có tần suất cao nhưng biến thể quá lớn có thể cần chia thành nhiều use case hoặc chuẩn hóa từng phần.
- **Chấm điểm mà không có dữ liệu:** điểm số tạo cảm giác chính xác nhưng vẫn chỉ là ý kiến nếu không có định nghĩa và bằng chứng.
- **Bỏ qua nhóm ít người dùng nhưng rủi ro cao:** nhu cầu về quyền, dữ liệu hoặc hệ thống trọng yếu cần được xem xét riêng.
- **Chuẩn hóa quá mức:** một lộ trình cứng nhắc có thể khiến nhóm tạo đường đi ngoài nền tảng. Hãy công bố phạm vi hỗ trợ và cơ chế ngoại lệ.
- **Chỉ đo số lượng tính năng:** số template hoặc workflow được phát hành không chứng minh người dùng hoàn thành công việc tốt hơn.
- **Không tính chi phí vòng đời:** template, policy và workflow đều cần chủ sở hữu, cập nhật, hỗ trợ, quan sát và kế hoạch ngừng sử dụng.

## 10. Checklist trước khi đưa use case vào lộ trình chuẩn

Trước khi cam kết triển khai, hãy xác nhận:

- [ ] Use case mô tả một nhóm người dùng, bối cảnh và kết quả cụ thể.
- [ ] Có bằng chứng về tần suất, thời gian chờ, lỗi hoặc mức độ ảnh hưởng.
- [ ] Đã xác định các bước hiện tại, hệ thống tham gia và điểm bàn giao.
- [ ] Đã so sánh đầu vào, quy trình, quy tắc và kết quả giữa các nhóm.
- [ ] Đã phân biệt phần dùng chung, tham số có thể cấu hình và ngoại lệ.
- [ ] Đã đánh giá giá trị, phạm vi hưởng lợi, rủi ro và chi phí duy trì.
- [ ] Đã xác định năng lực IDP cần dùng và thành phần có thể tái sử dụng.
- [ ] Đã định nghĩa đầu vào, đầu ra, trạng thái, trách nhiệm và điều kiện hoàn tất.
- [ ] Đã có đường cơ sở và chỉ số để đánh giá sau triển khai.
- [ ] Đã chọn nhóm thử nghiệm và cách thu thập phản hồi.
- [ ] Đã xác định chủ sở hữu cho template, workflow, policy và tài liệu.

Một use case đáng chuẩn hóa là công việc có vấn đề đủ lớn, có phần quy trình chung đủ ổn định và có thể đo được kết quả cải thiện. Bắt đầu từ một lộ trình nhỏ, kiểm chứng với người dùng thật rồi mở rộng theo bằng chứng sẽ giúp IDP phát triển quanh những công việc tạo giá trị cho tổ chức và lập trình viên.
