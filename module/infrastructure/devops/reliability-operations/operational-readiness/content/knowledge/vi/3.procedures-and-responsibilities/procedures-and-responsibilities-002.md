# Xác định người đề xuất, người đánh giá và người quyết định đưa vào vận hành

Một dịch vụ chỉ nên được đưa vào production khi tổ chức biết ai chịu trách nhiệm đề xuất triển khai, ai kiểm tra bằng chứng sẵn sàng và ai có thẩm quyền quyết định chấp nhận rủi ro còn lại. Ba vai trò này tạo thành cơ chế kiểm soát cốt lõi của Operational Readiness Review (ORR). Nếu không phân định rõ, nhóm phát triển có thể tự xác nhận rằng dịch vụ đã sẵn sàng, nhóm vận hành có thể nhận bàn giao mà chưa có quyền từ chối, hoặc cuộc họp kết thúc mà không ai chịu trách nhiệm cho quyết định cuối cùng.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, việc xác định vai trò gắn trực tiếp với mục tiêu đánh giá mức sẵn sàng vận hành trước production: từ quyền sở hữu, SLI/SLO, năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Người đề xuất chuẩn bị hồ sơ và yêu cầu quyết định; người đánh giá kiểm tra bằng chứng theo chuyên môn; người quyết định cân nhắc kết quả, mức ảnh hưởng và thẩm quyền chấp nhận rủi ro để đưa ra kết luận triển khai. Sau quyết định, một người hoặc nhóm tiếp nhận vận hành phải nhận rõ trách nhiệm duy trì dịch vụ.

## 1. Vì sao cần tách ba vai trò?

ORR là một quyết định quản trị rủi ro dựa trên bằng chứng. Tài liệu có thể đầy đủ về hình thức nhưng vẫn thiếu cảnh báo có thể hành động, thiếu người trực, chưa thử khôi phục hoặc chưa biết hệ thống phụ thuộc sẽ phản ứng thế nào khi lỗi. Người tạo ra dịch vụ thường hiểu rõ thiết kế và tiến độ phát triển, nhưng có thể chưa nhìn thấy đầy đủ tác động lên vận hành, hỗ trợ khách hàng, bảo mật hoặc các hệ thống liên quan.

Ba vai trò chính có mục tiêu khác nhau:

- **Người đề xuất (proposer):** Trình bày dịch vụ, phạm vi triển khai, bằng chứng đã thu thập, các khoảng trống còn lại và phương án triển khai được đề nghị.
- **Người đánh giá (evaluator/reviewer):** Kiểm tra bằng chứng độc lập theo phạm vi chuyên môn, đặt câu hỏi, xác định rủi ro và ghi nhận điều kiện hoặc điểm chưa đạt.
- **Người quyết định (decision maker):** Có thẩm quyền đưa ra kết luận go/no-go trong phạm vi được giao, bảo đảm các rủi ro được xử lý hoặc được chấp nhận đúng thẩm quyền và chịu trách nhiệm về quyết định.

Tách vai trò giúp tránh ba nhầm lẫn phổ biến. Thứ nhất, hoàn thành công việc phát triển không đồng nghĩa đã chứng minh dịch vụ sẵn sàng vận hành. Thứ hai, người đánh giá đưa ra nhận định chuyên môn nhưng không mặc nhiên sở hữu quyết định triển khai. Thứ ba, người quyết định không thể chuyển trách nhiệm bằng cách nói rằng “các nhóm đã đồng ý trong cuộc họp”; kết luận và người chịu trách nhiệm phải được ghi nhận rõ.

Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò nếu chính sách tổ chức cho phép và rủi ro thấp. Tuy nhiên, với dịch vụ quan trọng, dữ liệu nhạy cảm hoặc thay đổi có ảnh hưởng lớn, nên có đánh giá độc lập và tách quyền phê duyệt khỏi người trực tiếp thực hiện thay đổi. Nếu một vai trò được kiêm nhiệm, hồ sơ phải ghi rõ ai đang đảm nhiệm từng trách nhiệm và vì sao cách phân công đó phù hợp.

## 2. Người đề xuất: chuẩn bị hồ sơ và yêu cầu quyết định

Người đề xuất thường là service owner, technical lead, delivery lead hoặc người được giao điều phối phát hành. Vai trò này có trách nhiệm đưa ra một đề xuất có thể kiểm tra, không chỉ thông báo rằng đội dự án đã hoàn thành.

Người đề xuất cần:

1. Xác định dịch vụ, phiên bản, môi trường, phạm vi thay đổi và thời điểm dự kiến đưa vào production.
2. Mô tả hành trình nghiệp vụ quan trọng, nhóm người dùng và các hệ thống phụ thuộc.
3. Chỉ định chủ sở hữu nghiệp vụ, chủ sở hữu kỹ thuật, nhóm vận hành tiếp nhận và đầu mối escalation.
4. Thu thập bằng chứng về SLI/SLO, dashboard, cảnh báo, capacity, kiểm thử, bảo mật, backup/restore, runbook, rollback và ứng phó sự cố.
5. Đánh dấu từng tiêu chí là đã đạt, chưa đạt, không áp dụng hoặc cần ngoại lệ; kèm liên kết bằng chứng và thời điểm kiểm tra.
6. Khai báo rủi ro còn lại, giả định, phụ thuộc chưa xác nhận và tác động nếu triển khai.
7. Đề xuất một kết luận cụ thể: go, conditional go, no-go hoặc defer; giải thích điều kiện và biện pháp giảm thiểu nếu có.
8. Bảo đảm các nhóm cần tham gia đã nhận tài liệu đủ sớm và có thời gian đánh giá.

Người đề xuất chịu trách nhiệm về tính trung thực và khả năng truy vết của hồ sơ. Nếu dashboard mới được tạo nhưng chưa có dữ liệu, không được mô tả nó như bằng chứng đã chứng minh cảnh báo hoạt động. Nếu runbook chưa được diễn tập, phải ghi rõ mức kiểm chứng hiện tại. Nếu một phụ thuộc chưa có chủ sở hữu xác nhận, hãy nêu đó là khoảng trống và đề xuất cách xử lý.

Người đề xuất không tự quyết định chấp nhận rủi ro ngoài thẩm quyền của mình. Việc nhóm phát triển đồng ý triển khai hoặc chịu trách nhiệm sửa lỗi không thay thế sự chấp thuận của chủ sở hữu nghiệp vụ, người quản lý rủi ro, bảo mật hay người có thẩm quyền thay đổi production.

### Hồ sơ người đề xuất cần nộp

Một gói ORR thường có các thành phần sau:

| Thành phần | Nội dung tối thiểu | Người đề xuất cần chứng minh |
|---|---|---|
| Hồ sơ dịch vụ | Mục đích, người dùng, giá trị, phạm vi và owner | Dịch vụ nào đang được đánh giá và ai chịu trách nhiệm |
| Phạm vi release | Phiên bản, thay đổi, môi trường, lịch triển khai và kế hoạch rollback | Đề xuất quyết định áp dụng cho thay đổi cụ thể nào |
| Kiến trúc và phụ thuộc | Sơ đồ luồng, upstream/downstream, nhà cung cấp và điểm lỗi | Tác động có thể lan đến đâu |
| Độ tin cậy | SLI/SLO, dữ liệu nền, error budget và dashboard | Dịch vụ được đo lường bằng chỉ báo phù hợp |
| Năng lực | Tải dự kiến, kiểm thử tải, giới hạn, scaling và headroom | Hệ thống có khả năng chịu tải theo nhu cầu |
| Quan sát và cảnh báo | Log, metric, trace, ngưỡng, tuyến nhận và hướng dẫn hành động | Nhóm trực có thể phát hiện và phân loại vấn đề |
| Vận hành và sự cố | Runbook, lịch trực, escalation, incident process và liên hệ hỗ trợ | Có người tiếp nhận và cách xử lý khi xảy ra sự cố |
| Khôi phục | Backup, restore, RTO/RPO nếu áp dụng, kiểm thử khôi phục và rollback | Có phương án phục hồi đã được kiểm chứng |
| Bảo mật và dữ liệu | Quyền truy cập, secrets, phân loại dữ liệu, kiểm soát và kết quả rà soát | Rủi ro bảo mật và dữ liệu đã được đánh giá |
| Rủi ro còn lại | Mô tả, mức độ, chủ sở hữu, biện pháp và thời hạn | Người quyết định có đủ thông tin để cân nhắc |

Không phải dịch vụ nào cũng cần mọi bằng chứng với cùng độ sâu. Người đề xuất phải giải thích tiêu chí không áp dụng dựa trên phạm vi và rủi ro thực tế, thay vì để trống hoặc đánh dấu đạt theo mặc định.

## 3. Người đánh giá: kiểm tra bằng chứng theo chuyên môn

Người đánh giá có nhiệm vụ kiểm tra liệu bằng chứng có hỗ trợ kết luận sẵn sàng hay không. Họ cần xem xét cả nội dung lẫn chất lượng bằng chứng: dữ liệu có liên quan đến phiên bản và môi trường sắp triển khai không, phép thử có đại diện cho tải dự kiến không, người trực có thực sự nhận được cảnh báo không và quy trình khôi phục đã được thực hiện hay chỉ mới được viết ra.

Người đánh giá không nhất thiết phải có mặt trong mọi ORR. Thành phần được chọn theo rủi ro, kiến trúc và loại dữ liệu của dịch vụ. Một dịch vụ xử lý thanh toán có thể cần đánh giá bảo mật, dữ liệu, tài chính và khả năng đối soát; một API nội bộ ít ảnh hưởng có thể cần service owner, SRE/operations và đại diện consumer chính.

### Các nhóm đánh giá thường gặp

| Nhóm đánh giá | Phạm vi xem xét | Câu hỏi tiêu biểu |
|---|---|---|
| SRE/Operations | SLI/SLO, dashboard, cảnh báo, trực, runbook, incident response và recovery | Khi dịch vụ suy giảm, người trực nhận biết và hành động như thế nào? |
| Kiến trúc hoặc nền tảng | Ranh giới, phụ thuộc, resilience, giới hạn kỹ thuật và mô hình triển khai | Điểm lỗi đơn, phụ thuộc quan trọng và giới hạn hệ thống đã được xử lý chưa? |
| Bảo mật | Xác thực, phân quyền, secrets, bề mặt tấn công, lỗ hổng và kiểm soát bảo mật | Có rủi ro nào cần chặn phát hành hoặc cần chủ sở hữu rủi ro chấp nhận? |
| Dữ liệu và quyền riêng tư | Phân loại, lưu trữ, truyền, truy cập, lưu giữ, xóa và khôi phục dữ liệu | Dữ liệu được bảo vệ và xử lý đúng yêu cầu chưa? |
| QA/Testing | Kiểm thử chức năng, tích hợp, hồi quy, tải, lỗi và khả năng rollback | Các tình huống quan trọng và tình huống lỗi đã được kiểm chứng chưa? |
| Chủ sở hữu nghiệp vụ | Hành trình người dùng, mức ảnh hưởng, thời điểm quan trọng và phương án dự phòng | Kết quả nghiệp vụ nào có thể bị ảnh hưởng và mức gián đoạn nào chấp nhận được? |
| Support/Service Desk | Kênh tiếp nhận, hướng dẫn hỗ trợ, thông báo và escalation | Khi người dùng báo lỗi, nhóm hỗ trợ biết tra cứu và chuyển tiếp cho ai? |
| Chủ sở hữu consumer/phụ thuộc | Hợp đồng tích hợp, tương thích, lịch thay đổi và cách phối hợp | Các hệ thống liên quan đã sẵn sàng và có đầu mối xử lý chưa? |
| Compliance/Legal hoặc Risk | Nghĩa vụ kiểm soát, kiểm toán, lưu trữ và chấp nhận rủi ro | Có yêu cầu bắt buộc hoặc ngoại lệ nào cần phê duyệt chính thức? |

Người đánh giá phải nêu rõ phạm vi mình đã xem xét. Một reviewer bảo mật không thể thay mặt nhóm vận hành xác nhận runbook; người đánh giá hiệu năng không thể tự xác nhận nghĩa vụ quyền riêng tư. Nhận định chuyên môn chỉ có giá trị trong phạm vi bằng chứng và thẩm quyền của người đưa ra.

### Cách đánh giá chất lượng bằng chứng

Một bằng chứng hữu ích cần trả lời được bốn câu hỏi:

- **Liên quan:** Bằng chứng có đúng dịch vụ, phiên bản, môi trường và hành trình đang được xem xét không?
- **Có thể kiểm tra:** Có liên kết đến dashboard, báo cáo thử nghiệm, ticket, log, biên bản diễn tập hoặc kết quả kiểm soát không?
- **Đủ mới:** Dữ liệu có phản ánh trạng thái hiện tại sau những thay đổi gần nhất không?
- **Đủ sức thuyết phục:** Phương pháp đo hoặc thử nghiệm có phù hợp với rủi ro cần đánh giá không?

Ví dụ, ảnh chụp dashboard tại thời điểm không có lưu lượng không chứng minh rằng hệ thống chịu được tải cao điểm. Tài liệu runbook không chứng minh người trực có quyền truy cập hoặc biết cách thực hiện. Một báo cáo kiểm thử tải của phiên bản cũ không tự động đại diện cho phiên bản chuẩn bị triển khai nếu kiến trúc hoặc cấu hình đã thay đổi.

Người đánh giá nên phân loại phát hiện theo mức độ:

| Mức phát hiện | Ý nghĩa | Cách xử lý đề xuất |
|---|---|---|
| Blocker | Thiếu kiểm soát hoặc bằng chứng khiến triển khai không thể được chấp nhận an toàn theo tiêu chí bắt buộc | Dừng quyết định; yêu cầu khắc phục hoặc ngoại lệ được cấp đúng thẩm quyền nếu chính sách cho phép |
| Major | Rủi ro đáng kể có thể ảnh hưởng hành trình quan trọng hoặc khả năng khôi phục | Cần kế hoạch khắc phục, chủ sở hữu và hạn hoàn thành; thường cần xử lý trước go-live |
| Minor | Khoảng trống có ảnh hưởng giới hạn, có biện pháp kiểm soát tạm thời rõ ràng | Có thể được xem xét cho conditional go nếu người có thẩm quyền chấp nhận |
| Observation | Cơ hội cải thiện hoặc câu hỏi không làm thay đổi kết luận hiện tại | Ghi vào backlog và theo dõi theo quy trình phù hợp |

Tên mức độ có thể khác nhau giữa các tổ chức. Điều quan trọng là tiêu chí phân loại, ảnh hưởng và quyền xử lý phải được thống nhất trước khi họp, tránh việc một reviewer gọi là blocker còn người khác xem đó chỉ là ghi chú.

Người đánh giá cần phân biệt “không có bằng chứng” với “đã chứng minh không có rủi ro”. Nếu chưa chạy thử khôi phục, trạng thái đúng là chưa được kiểm chứng. Nếu chưa biết consumer nào còn gọi API, đó là khoảng trống về phạm vi. Không được suy ra rằng hệ thống an toàn chỉ vì chưa từng ghi nhận sự cố.

## 4. Người quyết định: chịu trách nhiệm cho kết luận go/no-go

Người quyết định là cá nhân hoặc vai trò được tổ chức ủy quyền để cho phép, hoãn hoặc từ chối đưa dịch vụ vào vận hành. Tùy mô hình quản trị, vai trò này có thể là service owner có quyền production, release authority, change manager, người chủ trì hội đồng thay đổi hoặc một accountable executive. Tên chức danh không quan trọng bằng việc thẩm quyền được xác định trước và phù hợp với mức độ rủi ro.

Người quyết định cần:

1. Xác nhận phạm vi quyết định: dịch vụ, phiên bản, môi trường, thay đổi và thời điểm.
2. Xem kết quả đánh giá và kiểm tra xem các nhóm chuyên môn cần thiết đã tham gia.
3. Xác định blocker, rủi ro tồn dư, điều kiện triển khai và biện pháp giảm thiểu.
4. Kiểm tra người chấp nhận từng rủi ro có đúng thẩm quyền và có hiểu tác động hay không.
5. Cân nhắc lợi ích, mức độ khẩn cấp, ảnh hưởng nghiệp vụ và khả năng quay lui.
6. Đưa ra một kết luận rõ ràng, nêu lý do, điều kiện, người chịu trách nhiệm và thời điểm xem xét lại.
7. Bảo đảm nhóm vận hành tiếp nhận có quyền truy cập, lịch trực, tài liệu và đầu mối cần thiết trước khi chuyển giao.

Người quyết định không cần tự thực hiện lại mọi bài kiểm thử. Họ cần bảo đảm bằng chứng đủ tin cậy, các đánh giá quan trọng đã được thực hiện và quyết định nằm trong phạm vi thẩm quyền. Khi một rủi ro vượt quá thẩm quyền, phải chuyển đến người sở hữu rủi ro hoặc cấp phê duyệt cao hơn; không thể hợp thức hóa bằng một câu “đã được đồng ý miệng”.

### Phân biệt quyền quyết định và quyền chấp nhận rủi ro

Một quyết định go-live thường liên quan đến nhiều loại chấp nhận:

- **Chấp nhận vận hành:** Nhóm hoặc manager nhận dịch vụ đồng ý tiếp nhận trực, cảnh báo, runbook và trách nhiệm hỗ trợ.
- **Chấp nhận nghiệp vụ:** Business owner xác nhận tác động đến hành trình, thời gian gián đoạn có thể chịu được và phương án hỗ trợ người dùng.
- **Chấp nhận bảo mật hoặc dữ liệu:** Chủ sở hữu rủi ro được ủy quyền chấp nhận ngoại lệ bảo mật, quyền riêng tư hoặc dữ liệu theo chính sách.
- **Cho phép thay đổi production:** Release/change authority xác nhận thay đổi được thực hiện trong cửa sổ và điều kiện đã duyệt.

Các quyền này có thể nằm ở một người trong tổ chức nhỏ, nhưng thường thuộc những vai trò khác nhau. Người có quyền cho phép thay đổi không mặc nhiên có quyền chấp nhận mọi rủi ro bảo mật hoặc nghiệp vụ. Người quyết định ORR cần xác nhận các phê duyệt bắt buộc đã có trước khi đưa ra kết luận.

Không nên coi một chữ ký chung là thay thế cho mọi phê duyệt chuyên môn. Nếu chính sách yêu cầu security risk owner phê duyệt ngoại lệ, người quyết định release không thể tự bỏ qua yêu cầu đó. Nếu nhóm vận hành chưa đồng ý nhận dịch vụ, cần giải quyết khoảng trống bàn giao hoặc có cơ chế tiếp nhận tạm thời được ủy quyền rõ ràng.

### Trường hợp người quyết định không đồng ý với reviewer

Bất đồng cần được xử lý bằng bằng chứng và thẩm quyền:

1. Reviewer nêu phát hiện, tiêu chí liên quan, bằng chứng và hậu quả có thể xảy ra.
2. Người đề xuất bổ sung bằng chứng hoặc phương án giảm thiểu.
3. Nếu bất đồng vẫn còn, chuyển đến chủ sở hữu rủi ro hoặc cấp có thẩm quyền theo chính sách.
4. Ghi rõ ý kiến khác biệt, quyết định cuối cùng, người chấp nhận rủi ro và lý do.

Người quyết định có thể chọn một phương án khác với khuyến nghị của reviewer nếu họ có thẩm quyền và chính sách cho phép. Tuy nhiên, họ phải ghi lại cơ sở và người chịu trách nhiệm chấp nhận rủi ro. Một kiểm soát bắt buộc theo pháp luật hoặc chính sách nội bộ không thể bị bỏ qua chỉ bằng quyết định của cuộc họp ORR.

## 5. Vai trò liên quan sau khi có quyết định

Ba vai trò chính không bao phủ toàn bộ công việc vận hành. Sau khi go-live, cần có người nhận trách nhiệm duy trì dịch vụ và một số vai trò hỗ trợ theo mô hình tổ chức.

| Vai trò liên quan | Trách nhiệm trước khi triển khai | Trách nhiệm sau khi triển khai |
|---|---|---|
| Service owner | Xác nhận phạm vi, owner, mục tiêu độ tin cậy và hồ sơ ORR | Chịu trách nhiệm vòng đời dịch vụ, rủi ro và cải tiến |
| Business owner | Xác nhận hành trình, mức ảnh hưởng và ưu tiên | Theo dõi kết quả nghiệp vụ, quyết định ưu tiên khi có gián đoạn |
| Operations/SRE owner | Đánh giá khả năng quan sát, cảnh báo, trực, runbook và recovery | Theo dõi sức khỏe, xử lý cảnh báo, điều phối vận hành và phản hồi sự cố |
| Incident commander hoặc incident lead | Kiểm tra mô hình chỉ huy và escalation | Điều phối ứng phó sự cố theo mức độ nghiêm trọng |
| Change/release manager | Xác nhận quy trình thay đổi, cửa sổ và rollback | Theo dõi thực hiện thay đổi, điều phối dừng hoặc quay lui |
| Support/service desk | Xác nhận kênh tiếp nhận và hướng dẫn hỗ trợ | Ghi nhận phản ánh, thông báo và chuyển cấp |
| Consumer/dependency owner | Xác nhận tương thích, kiểm thử tích hợp và đầu mối liên hệ | Phối hợp thay đổi, xử lý lỗi liên hệ thống |
| Risk/security owner | Đánh giá kiểm soát và quyết định ngoại lệ trong phạm vi thẩm quyền | Theo dõi rủi ro, ngoại lệ và biện pháp khắc phục |

Một người có thể đồng thời là service owner và proposer. Tuy vậy, trách nhiệm sau go-live phải được chuyển giao rõ nếu nhóm phát triển không phải nhóm trực vận hành. Việc “đã gửi tài liệu” chưa phải là bàn giao hoàn tất; bên nhận cần xác nhận đã có quyền truy cập, hiểu tuyến cảnh báo, biết cách gọi hỗ trợ và có đủ thông tin để thực hiện nhiệm vụ.

## 6. Dùng ma trận RACI để làm rõ trách nhiệm

RACI là cách biểu diễn ai thực hiện, ai chịu trách nhiệm cuối cùng, ai được tham vấn và ai cần được thông báo:

- **R — Responsible:** Người trực tiếp thực hiện công việc.
- **A — Accountable:** Người chịu trách nhiệm cuối cùng và bảo đảm kết quả; nên có một vai trò A cho mỗi hoạt động quyết định.
- **C — Consulted:** Người được tham vấn trước khi hoàn thành công việc hoặc quyết định.
- **I — Informed:** Người cần được thông báo về kết quả.

Ví dụ ma trận dưới đây dùng các vai trò phổ biến. Tổ chức cần điều chỉnh theo chính sách và cơ cấu thực tế:

| Hoạt động | Proposer / Service team | SRE / Operations | Reviewer chuyên môn | Business owner | Decision maker |
|---|---|---|---|---|---|
| Xác định phạm vi và hồ sơ dịch vụ | R | C | I | C | A |
| Chuẩn bị bằng chứng kỹ thuật | R | C | C | I | I |
| Xác nhận lịch trực và runbook | R | A/R | C | I | I |
| Đánh giá bảo mật và dữ liệu | C | C | A/R | I | I |
| Đánh giá hành trình và tác động nghiệp vụ | C | I | C | A/R | I |
| Tổng hợp phát hiện và rủi ro | R | R | R | C | A |
| Đề xuất phương án go/no-go | R | C | C | C | A |
| Quyết định đưa vào vận hành | I | C | C | C | A/R |
| Chấp nhận rủi ro chuyên môn thuộc thẩm quyền | C | C | R/C | C | Theo risk owner được ủy quyền |
| Xác nhận bàn giao vận hành | R | A/R | C | I | I |
| Theo dõi điều kiện sau go-live | R | A/R | C | C | I |

Ma trận này là ví dụ tham khảo, không phải phân công bắt buộc. Với hoạt động bảo mật, vai trò A thường thuộc security/risk owner theo chính sách; với hoạt động nghiệp vụ, business owner phải chịu trách nhiệm về tiêu chí và tác động. Không nên ép mọi loại trách nhiệm vào một cột decision maker.

Khi dùng RACI, hãy kiểm tra ba điều:

1. Mỗi hoạt động quan trọng có một vai trò A được xác định.
2. Người có vai trò A có đủ thẩm quyền và năng lực để chịu trách nhiệm.
3. Người nhận vai trò R có nguồn lực, quyền truy cập và thời gian để thực hiện.

Nếu có nhiều A cho cùng một quyết định, rất dễ xảy ra tình trạng các bên cùng nghĩ bên kia sẽ quyết định. Nếu không có R, công việc sẽ bị bỏ trống. Nếu một reviewer vừa tạo bằng chứng vừa tự đánh giá mà không có kiểm tra độc lập trong tình huống rủi ro cao, cần ghi nhận và có biện pháp bù đắp.

## 7. Quy trình ORR từ đề xuất đến quyết định

Quy trình dưới đây giúp các vai trò phối hợp theo thứ tự có thể kiểm tra. Tùy quy mô, ORR có thể là cuộc họp chính thức hoặc một quy trình phê duyệt có lưu vết trong hệ thống quản lý thay đổi.

### Bước 1: Xác định phạm vi và người có thẩm quyền

Người đề xuất ghi rõ dịch vụ, phiên bản, thay đổi, môi trường, hành trình bị ảnh hưởng và thời điểm dự kiến. Service owner xác nhận phạm vi. Người điều phối xác định decision maker và các reviewer cần thiết dựa trên mức độ quan trọng, dữ liệu, phụ thuộc và rủi ro.

Trước khi gửi lịch họp, cần biết ai có quyền đưa ra quyết định, ai có quyền chấp nhận từng loại rủi ro và nhóm nào sẽ nhận vận hành. Nếu chưa xác định được các vai trò này, đó là vấn đề quản trị cần giải quyết trước khi ORR.

### Bước 2: Chuẩn bị và nộp bằng chứng

Người đề xuất hoàn thành gói ORR, gắn liên kết đến bằng chứng và đánh dấu trạng thái từng tiêu chí. Mỗi mục chưa đạt cần có mô tả tác động, người phụ trách, kế hoạch khắc phục và hạn dự kiến. Người đề xuất gửi tài liệu trước thời hạn đã thống nhất để reviewer có thể đọc trước.

Không nên chỉ gửi một slide tổng hợp với các ô màu xanh. Reviewer phải truy cập được nguồn dữ liệu hoặc báo cáo gốc đủ để kiểm tra kết luận. Nếu bằng chứng bị giới hạn quyền truy cập, người đề xuất phải sắp xếp quyền phù hợp trước buổi đánh giá.

### Bước 3: Đánh giá trước cuộc họp

Các reviewer kiểm tra phần thuộc chuyên môn, ghi câu hỏi và phát hiện. Có thể giải quyết những lỗi nhỏ ngay trong giai đoạn này. Các phát hiện nghiêm trọng phải được chuyển đến người đề xuất và decision maker trước cuộc họp để tránh đến phút cuối mới xuất hiện rủi ro chưa được xem xét.

Reviewer ghi kết quả theo dạng:

- Tiêu chí hoặc kiểm soát liên quan.
- Bằng chứng đã xem và thời điểm.
- Kết luận: đạt, chưa đạt, chưa đủ bằng chứng hoặc không áp dụng.
- Mức độ ảnh hưởng và lý do.
- Hành động cần thiết, owner và hạn hoàn thành.

### Bước 4: Tổ chức phiên ORR

Người điều phối hoặc decision maker xác nhận mục tiêu và phạm vi, sau đó người đề xuất trình bày dịch vụ, hành trình quan trọng, kết quả tự đánh giá và các rủi ro còn lại. Reviewer trình bày phát hiện theo mức độ và giải thích bằng chứng. Business owner xác nhận tác động nghiệp vụ; nhóm vận hành xác nhận khả năng tiếp nhận.

Cuộc họp nên tập trung vào các điểm có thể thay đổi quyết định: blocker, mức độ ảnh hưởng, phương án giảm thiểu, điều kiện triển khai, khả năng rollback và người có quyền chấp nhận rủi ro. Các mục đã đạt có thể được ghi nhận qua hồ sơ đọc trước, không cần trình bày lại toàn bộ.

### Bước 5: Ra quyết định và ghi nhận

Decision maker xem xét kết quả đánh giá, các phê duyệt bắt buộc và rủi ro còn lại. Kết luận phải thuộc một trong các trạng thái đã thống nhất. Nếu conditional go, ghi rõ điều kiện, người chịu trách nhiệm, hạn hoàn thành, bằng chứng xác nhận và điều kiện tự động dừng nếu vi phạm.

Không chấp nhận điều kiện mơ hồ như “theo dõi thêm sau khi lên production” nếu chưa chỉ ra chỉ số, ngưỡng, người trực và hành động khi vượt ngưỡng. Mọi ngoại lệ phải ghi người chấp nhận rủi ro và phạm vi hiệu lực.

### Bước 6: Bàn giao và kiểm tra điều kiện

Trước khi triển khai, nhóm vận hành xác nhận đã nhận tài liệu, quyền truy cập, dashboard, cảnh báo, runbook, lịch trực và đầu mối liên hệ. Release manager xác nhận cửa sổ triển khai, kế hoạch rollback và người có quyền dừng thay đổi. Nếu điều kiện tiên quyết chưa hoàn thành, trạng thái quyết định phải được xem xét lại.

### Bước 7: Theo dõi sau triển khai

Trong giai đoạn theo dõi tăng cường (hypercare), nhóm thực hiện kiểm tra các SLI/SLO, lỗi, latency, capacity, cảnh báo và phản hồi người dùng theo kế hoạch. Nếu điều kiện go-live không còn đúng, người được chỉ định có quyền kích hoạt rollback, giảm lưu lượng hoặc chuyển cấp. Kết thúc hypercare cần có xác nhận bàn giao về mô hình vận hành bình thường.

## 8. Các trạng thái quyết định và điều kiện áp dụng

Tổ chức nên định nghĩa trạng thái quyết định trước khi bắt đầu ORR. Bốn trạng thái thường dùng:

| Trạng thái | Ý nghĩa | Điều kiện điển hình |
|---|---|---|
| GO | Cho phép triển khai trong phạm vi đã nêu | Tiêu chí bắt buộc đạt, reviewer cần thiết đã đánh giá, owner và vận hành sẵn sàng, rủi ro còn lại nằm trong khẩu vị đã duyệt |
| CONDITIONAL GO | Cho phép triển khai với điều kiện giới hạn và có kiểm soát | Không có blocker theo chính sách; điều kiện, owner, hạn, cách kiểm tra và hành động khi vi phạm đã được ghi rõ |
| NO-GO | Không cho phép triển khai | Có blocker, thiếu phê duyệt bắt buộc, chưa có năng lực vận hành hoặc rủi ro vượt thẩm quyền chấp nhận |
| DEFERRED | Chưa thể ra quyết định vì thiếu thông tin hoặc chưa đúng thời điểm | Bằng chứng chưa đầy đủ, reviewer chủ chốt vắng mặt, phạm vi thay đổi chưa rõ hoặc cần đánh giá bổ sung |

CONDITIONAL GO không phải cách đổi tên một NO-GO. Chỉ dùng khi rủi ro có thể được giới hạn bằng biện pháp cụ thể và chính sách cho phép. Ví dụ, có thể triển khai theo từng nhóm người dùng với feature flag, giới hạn lưu lượng và giám sát tăng cường nếu đã chứng minh khả năng tắt nhanh và có người trực. Không nên conditional go khi chưa có người nhận cảnh báo, chưa biết cách rollback, có lỗ hổng nghiêm trọng chưa xử lý hoặc thiếu phê duyệt bắt buộc.

DEFERRED cũng khác NO-GO. Deferred có nghĩa là chưa đủ cơ sở để kết luận; NO-GO là đã có cơ sở để từ chối triển khai ở phạm vi hiện tại. Cả hai đều không cho phép triển khai cho đến khi có quyết định mới hợp lệ.

### Ví dụ tiêu chí có thể chặn triển khai

- Không có service owner hoặc không xác định được nhóm nhận trách nhiệm vận hành.
- Không có người trực hoặc tuyến escalation cho dịch vụ cần hỗ trợ liên tục.
- Hành trình quan trọng không có cách phát hiện lỗi hoặc cảnh báo không đến đúng nhóm.
- Không có phương án rollback/mitigation phù hợp với thay đổi có rủi ro cao.
- Chưa kiểm chứng khôi phục dữ liệu trong khi mất dữ liệu có thể gây hậu quả nghiêm trọng.
- Có rủi ro bảo mật hoặc quyền riêng tư nghiêm trọng chưa được xử lý hay chấp nhận đúng thẩm quyền.
- Năng lực đã biết không đáp ứng tải dự kiến và chưa có giới hạn bảo vệ.
- Consumer quan trọng chưa xác nhận tương thích, có nguy cơ gây gián đoạn diện rộng.

Danh sách này cần được điều chỉnh theo chính sách và bối cảnh. Một tiêu chí không áp dụng phải có lý do và người có thẩm quyền xác nhận; không tự loại bỏ tiêu chí chỉ để đạt trạng thái go.

## 9. Ghi nhận quyết định và theo dõi hành động

Một quyết định ORR cần có dấu vết để người khác hiểu điều gì đã được xem xét, ai tham gia và tại sao dịch vụ được cho phép hoặc từ chối. Biên bản chỉ ghi “đã thống nhất triển khai” là không đủ để truy vết.

### Nội dung tối thiểu của decision record

| Trường | Nội dung |
|---|---|
| Decision ID | Mã định danh duy nhất của quyết định |
| Dịch vụ và phạm vi | Tên dịch vụ, phiên bản, môi trường, thay đổi và hành trình ảnh hưởng |
| Thời điểm | Ngày giờ họp và thời điểm quyết định có hiệu lực |
| Người đề xuất | Tên vai trò/nhóm và người chịu trách nhiệm hồ sơ |
| Người đánh giá | Reviewer, phạm vi chuyên môn và kết quả |
| Người quyết định | Người có thẩm quyền và căn cứ ủy quyền nếu có |
| Người chấp nhận rủi ro | Chủ sở hữu rủi ro, loại rủi ro, phạm vi và thời hạn |
| Kết luận | GO, CONDITIONAL GO, NO-GO hoặc DEFERRED |
| Bằng chứng | Liên kết hồ sơ, dashboard, kết quả thử nghiệm và phê duyệt |
| Điều kiện và ngoại lệ | Nội dung, owner, hạn, cách xác minh và điều kiện hết hiệu lực |
| Hành động còn mở | Mức độ, người phụ trách, hạn và trạng thái |
| Kế hoạch triển khai | Cửa sổ, guardrail, rollback, hypercare và tiêu chí kết thúc |

Ví dụ bản ghi quyết định dạng YAML:

~~~yaml
operational_readiness_decision:
  id: "ORR-ORDER-2026-014"
  service: "Order Processing API"
  release:
    version: "2.4.0"
    environment: "production"
    change: "Bổ sung luồng phát sự kiện trạng thái đơn hàng"
  roles:
    proposer: "Service team lead"
    evaluators:
      - role: "SRE/Operations"
        scope: "SLI/SLO, alerting, runbook, on-call"
        result: "approved_with_conditions"
      - role: "Security reviewer"
        scope: "Service identity and secret handling"
        result: "approved"
    decision_maker: "Production release authority"
    business_owner: "Order business owner"
    operations_receiver: "Application operations team"
  decision:
    status: "CONDITIONAL_GO"
    decided_at: "2026-12-01T10:00:00+07:00"
    rationale: "Phạm vi triển khai giới hạn, có giám sát và rollback đã kiểm chứng"
  conditions:
    - item: "Theo dõi tuổi sự kiện chờ xử lý"
      owner: "Application operations"
      due: "Trước khi kết thúc hypercare"
      evidence: "Dashboard và alert test"
  risk_acceptances:
    - risk: "Tăng độ trễ phát sự kiện trong giai đoạn tăng tải"
      owner: "Service owner"
      expires: "Sau 7 ngày theo dõi"
  rollback:
    trigger: "Tỷ lệ lỗi vượt ngưỡng đã duyệt hoặc hàng đợi tăng liên tục"
    owner: "Release manager"
~~~

Đây là ví dụ minh họa cách tổ chức thông tin, không phải schema bắt buộc. Tên vai trò, trạng thái và thời hạn phải tuân theo hệ thống quản lý thay đổi của tổ chức. Bản ghi thật cần liên kết đến bằng chứng và danh tính người phê duyệt trong hệ thống có kiểm soát truy cập.

### Quản lý điều kiện sau quyết định

Mỗi điều kiện cần có:

- Mô tả có thể kiểm tra và tiêu chí hoàn thành.
- Một owner chịu trách nhiệm chính.
- Hạn hoàn thành và thời điểm cần kiểm tra.
- Nguồn bằng chứng để reviewer hoặc decision maker xác nhận.
- Hành động nếu điều kiện không đạt, bao gồm dừng rollout, rollback hoặc escalation khi phù hợp.

Không đóng một hành động chỉ vì đã có ticket. Ticket phải có bằng chứng cho thấy kiểm soát đã được thực hiện hoặc rủi ro đã được xử lý theo đúng thẩm quyền. Nếu điều kiện thay đổi hoặc hết hạn mà chưa hoàn thành, phải đánh giá lại hiệu lực của quyết định.

## 10. Ví dụ thực tế: quyết định đưa Order Processing API vào production

Giả sử một nhóm chuẩn bị triển khai phiên bản mới của dịch vụ xử lý đơn hàng. Thay đổi bổ sung cơ chế phát sự kiện để hệ thống thực hiện đơn nhận trạng thái đơn hàng. Dịch vụ ảnh hưởng trực tiếp đến hành trình đặt hàng, có phụ thuộc vào cơ sở dữ liệu, broker sự kiện, hệ thống thanh toán và hệ thống thực hiện đơn.

**Người đề xuất:** Service team lead tập hợp hồ sơ, mô tả thay đổi, cung cấp kết quả kiểm thử tải, dashboard, cảnh báo, runbook, kết quả thử rollback và danh sách consumer. Người này khai báo một rủi ro: tuổi sự kiện có thể tăng trong thời điểm tải đột biến.

**Người đánh giá:** SRE kiểm tra metric và cảnh báo hàng đợi; QA xem kết quả kiểm thử tích hợp và retry; security reviewer kiểm tra service identity và quyền truy cập broker; business owner xác nhận ảnh hưởng nếu trạng thái đơn bị chậm; nhóm thực hiện đơn xác nhận consumer tương thích.

**Người quyết định:** Production release authority xem các kết quả, xác nhận không còn blocker và kiểm tra rằng business owner cùng operations receiver đã xác nhận phạm vi trách nhiệm. Người này có thẩm quyền cho phép release nhưng không tự thay thế phê duyệt bảo mật bắt buộc.

Trong buổi ORR, reviewer SRE phát hiện cảnh báo tuổi hàng đợi đã được tạo nhưng chưa kiểm thử tuyến gửi đến người trực. Người đề xuất bổ sung bằng chứng kiểm thử cảnh báo và xác nhận người trực nhận được thông báo. Nhóm cũng đề xuất triển khai theo từng phần trăm lưu lượng, đặt ngưỡng dừng rollout và giữ khả năng tắt luồng phát sự kiện.

Nếu cảnh báo được kiểm thử thành công, rollback đã được diễn tập và không còn phát hiện blocker, decision maker có thể chọn CONDITIONAL GO với điều kiện theo dõi tuổi hàng đợi trong hypercare, chỉ định operations owner và thời hạn kết thúc. Nếu tuyến cảnh báo vẫn chưa hoạt động hoặc không có người trực nhận trách nhiệm, quyết định phù hợp là NO-GO cho đến khi khoảng trống được khắc phục.

Ví dụ này cho thấy quyết định không chỉ dựa trên số lượng mục đã đánh dấu đạt. Người đề xuất cung cấp thông tin; reviewer xác minh kiểm soát; decision maker cân nhắc rủi ro và thẩm quyền; nhóm vận hành xác nhận có thể nhận trách nhiệm sau triển khai.

## 11. Các sai lầm thường gặp khi phân công vai trò

**Người đề xuất tự đánh giá và tự phê duyệt mọi thứ.** Điều này làm giảm tính độc lập, đặc biệt khi nhóm đang chịu áp lực tiến độ. Hãy bổ sung reviewer từ vận hành, bảo mật hoặc nghiệp vụ theo mức rủi ro và xác định người có thẩm quyền quyết định.

**Có nhiều người tham gia nhưng không có decision maker.** Cuộc họp có thể kết thúc bằng sự đồng thuận chung mà không ai chịu trách nhiệm. Xác định decision maker trước cuộc họp và ghi người này trong decision record.

**Nhầm reviewer với người phê duyệt.** Reviewer đưa ra kết luận chuyên môn trong phạm vi của họ. Decision maker chịu trách nhiệm kết luận triển khai; risk owner phê duyệt ngoại lệ thuộc thẩm quyền của họ.

**Không có người nhận vận hành.** Nhóm phát triển có thể hoàn thành release nhưng không có người nhận cảnh báo hoặc xử lý sự cố. Xác nhận operations receiver, quyền truy cập, lịch trực và quy trình escalation trước khi triển khai.

**Chấp nhận rủi ro bằng lời nói.** Một câu “mọi người đồng ý” không chỉ ra ai có thẩm quyền, rủi ro nào được chấp nhận và chấp nhận đến khi nào. Ghi nhận quyết định, người chịu trách nhiệm, lý do và thời hạn.

**Dùng conditional go để né blocker.** Điều kiện không có owner, hạn, bằng chứng hoặc hành động khi vi phạm không tạo ra kiểm soát thực tế. Chỉ dùng conditional go cho rủi ro có thể giới hạn và được chính sách cho phép.

**Không cập nhật quyết định khi phạm vi thay đổi.** Nếu phiên bản, kiến trúc, dữ liệu, consumer hoặc thời điểm triển khai thay đổi đáng kể, bằng chứng cũ có thể không còn phù hợp. Đánh giá lại phạm vi và quyết định khi giả định ban đầu không còn đúng.

**Không theo dõi điều kiện sau go-live.** Một quyết định có điều kiện chỉ có giá trị khi điều kiện được giám sát và đóng đúng hạn. Gắn mỗi điều kiện với owner, bằng chứng và thời điểm kiểm tra.

## 12. Checklist xác nhận vai trò trước khi kết thúc ORR

Trước khi ghi quyết định cuối cùng, người điều phối có thể xác nhận:

- Người đề xuất đã được chỉ định và chịu trách nhiệm về tính đầy đủ, chính xác của hồ sơ.
- Phạm vi dịch vụ, phiên bản, môi trường và thay đổi được đánh giá đã rõ.
- Các reviewer cần thiết theo rủi ro đã được mời và đã nêu kết quả trong phạm vi chuyên môn.
- Phát hiện blocker, major, minor và observation được ghi rõ, có bằng chứng và owner.
- Business owner đã xác nhận hành trình, tác động và mức độ gián đoạn có thể chấp nhận.
- Operations receiver đã xác nhận khả năng nhận cảnh báo, runbook, lịch trực và escalation.
- Các ngoại lệ bảo mật, dữ liệu hoặc rủi ro khác đã được người có thẩm quyền chấp nhận.
- Decision maker đã được xác định, có thẩm quyền và có mặt hoặc có ủy quyền hợp lệ.
- Kết luận go/no-go cùng lý do, điều kiện, thời hạn và người chịu trách nhiệm đã được ghi lại.
- Kế hoạch triển khai, rollback, hypercare và tiêu chí dừng đã được thống nhất.

Nếu thiếu một vai trò bắt buộc hoặc không xác định được thẩm quyền quyết định, ORR chưa thể kết thúc bằng một quyết định triển khai hợp lệ. Hãy ghi nhận điểm thiếu, chỉ định người xử lý và hoãn quyết định cho đến khi có đủ điều kiện.

Khi người đề xuất, người đánh giá và người quyết định được phân công rõ, ORR trở thành một quy trình có trách nhiệm và có thể kiểm toán. Mỗi kết luận được nối với bằng chứng, mỗi rủi ro có người sở hữu và mỗi điều kiện triển khai có cách xác minh. Nhờ đó, quyết định đưa dịch vụ vào production có thể được giải thích, thực thi và xem xét lại khi bối cảnh vận hành thay đổi.
