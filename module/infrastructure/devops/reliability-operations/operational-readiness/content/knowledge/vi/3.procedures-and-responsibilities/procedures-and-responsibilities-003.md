# Chọn phạm vi đánh giá theo dịch vụ mới, thay đổi lớn hoặc chuyển giao

Operational Readiness Review (ORR) giúp tổ chức quyết định một dịch vụ hoặc thay đổi đã sẵn sàng để đi vào production và được vận hành an toàn hay chưa. Trước khi thu thập bằng chứng, nhóm cần xác định **phần nào của dịch vụ phải được đánh giá, đánh giá sâu đến đâu và những nhóm nào phải tham gia**. Nếu phạm vi quá hẹp, các rủi ro ở phụ thuộc, dữ liệu hoặc quy trình trực vận hành có thể bị bỏ sót. Nếu phạm vi quá rộng, buổi rà soát dễ biến thành kiểm tra mọi thứ mà không tập trung vào rủi ro thực sự của lần triển khai.

Phạm vi ORR phụ thuộc vào lý do tổ chức thực hiện đánh giá. Một dịch vụ mới cần được xem xét từ đầu đến cuối; một thay đổi lớn cần đánh giá tác động lên các thành phần và kiểm soát liên quan; một lần chuyển giao cần chứng minh đội tiếp nhận có thể tự vận hành dịch vụ. Cả ba trường hợp đều phải xem xét rủi ro đối với người dùng, độ tin cậy, bảo mật và khả năng ứng phó sự cố. Khác biệt nằm ở điểm xuất phát, bằng chứng cần cập nhật và độ sâu cần thiết.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, nội dung này đặt việc chọn phạm vi vào bối cảnh đánh giá mức sẵn sàng vận hành trước production: quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố phải được xem xét theo đúng phần dịch vụ chịu tác động.

## 1. Phạm vi ORR quyết định điều gì?

Phạm vi đánh giá là thỏa thuận có thể kiểm chứng về:

- **Đối tượng:** dịch vụ, luồng nghiệp vụ, workload, môi trường, thành phần và phụ thuộc nằm trong lần đánh giá.
- **Miền vận hành:** những khía cạnh cần xem xét, chẳng hạn quyền sở hữu, độ tin cậy, năng lực, quan sát, ứng phó sự cố, bảo mật, dữ liệu và phục hồi.
- **Độ sâu:** kiểm tra toàn diện, kiểm tra theo tác động, xem lại bằng chứng hiện có hay thực hành/diễn tập trực tiếp.
- **Ranh giới:** phần nào do nhóm dịch vụ sở hữu, phần nào do nhóm nền tảng hoặc nhà cung cấp vận hành, và giao diện trách nhiệm giữa các bên.
- **Bằng chứng và người xác nhận:** tài liệu, dashboard, kết quả thử nghiệm, runbook, lịch trực và nhóm chịu trách nhiệm cung cấp hoặc xác nhận.
- **Điều kiện quyết định:** tiêu chí chấp nhận, rủi ro còn lại, người có thẩm quyền chấp nhận và các điều kiện phải hoàn tất trước khi triển khai hoặc bàn giao.

Phạm vi phải bám vào một dịch vụ và một quyết định cụ thể. Câu “đánh giá hệ thống” quá mơ hồ; câu “đánh giá luồng thanh toán trực tuyến, worker đối soát, database lưu giao dịch và các kiểm soát phục hồi liên quan trước khi chuyển nhóm trực” có thể được kiểm tra và phân công.

Phạm vi cũng không phải danh sách các hạng mục đã hoàn tất. Nó mô tả những gì sẽ được kiểm tra. Kết quả từng hạng mục, bằng chứng và quyết định được ghi nhận sau khi thực hiện đánh giá.

## 2. Nhận diện lý do thực hiện đánh giá

### 2.1. Dịch vụ mới

Một dịch vụ mới chưa có lịch sử vận hành production đủ tin cậy để dựa vào. Vì vậy, ORR cần thiết lập đường cơ sở vận hành cho toàn bộ luồng dịch vụ và các thành phần quan trọng trước lần phát hành đầu tiên.

Phạm vi thường bao gồm:

- Mục tiêu dịch vụ, người dùng, luồng nghiệp vụ quan trọng và mức độ ảnh hưởng nếu gián đoạn.
- Sơ đồ kiến trúc, workload, luồng dữ liệu, giao diện và phụ thuộc nội bộ hoặc bên ngoài.
- Chủ sở hữu dịch vụ, nhóm vận hành từng lớp, lịch trực, kênh liên hệ và cơ chế chuyển cấp.
- SLI/SLO, cách đo, nguồn telemetry, dashboard, cảnh báo và người nhận cảnh báo.
- Năng lực, tải dự kiến, giới hạn tài nguyên, hành vi khi quá tải và phương án mở rộng.
- Quy trình triển khai, thay đổi cấu hình, rollback và kiểm soát phát hành.
- Runbook cho các tình huống quan trọng, ứng phó sự cố, truyền thông và khôi phục.
- Bảo mật, quyền truy cập, quản lý secret, dữ liệu, backup, restore và yêu cầu tuân thủ có liên quan.
- Phụ thuộc dùng chung, nhà cung cấp, kênh hỗ trợ và cách dịch vụ phản ứng khi phụ thuộc lỗi.

Đánh giá toàn diện không có nghĩa mọi thành phần dùng chung đều phải được kiểm tra lại từ đầu. Nếu nền tảng đã có bằng chứng vận hành còn hiệu lực, ORR có thể tham chiếu bằng chứng đó, đồng thời kiểm tra tích hợp, cấu hình, giới hạn và trách nhiệm của dịch vụ mới trên nền tảng. Nhóm vẫn phải xác nhận bằng chứng phù hợp với môi trường, phiên bản và mức độ quan trọng của dịch vụ.

### 2.2. Thay đổi lớn

Một thay đổi lớn làm thay đổi đáng kể rủi ro vận hành, hành vi dịch vụ hoặc các giả định mà lần ORR trước đã dựa vào. Ví dụ gồm thay đổi kiến trúc, chuyển database, thêm vùng triển khai, đổi nhà cung cấp quan trọng, thay đổi luồng xác thực, tăng tải dự kiến đáng kể hoặc thay đổi cách trực vận hành.

Phạm vi nên bắt đầu từ **đường cơ sở hiện tại và phần thay đổi**, sau đó mở rộng đến các thành phần chịu ảnh hưởng trực tiếp hoặc gián tiếp. Không chỉ xem xét các dòng mã được sửa. Một thay đổi ở database có thể ảnh hưởng đến độ trễ API, worker, backup, restore, phân quyền, dashboard, cảnh báo và runbook.

Các câu hỏi để xác định thay đổi có cần ORR lớn hơn quy trình change thông thường:

- Có thay đổi luồng nghiệp vụ quan trọng hoặc hành vi mà người dùng nhìn thấy không?
- Có thay đổi kiến trúc, giao thức, dữ liệu, schema, nơi lưu trữ hoặc ranh giới tin cậy không?
- Có thêm, bỏ hoặc thay đổi phụ thuộc quan trọng hay nhà cung cấp không?
- Có thay đổi SLI/SLO, cách đo, ngân sách lỗi, mục tiêu phục hồi hoặc giả định về độ sẵn sàng không?
- Có thay đổi đáng kể về lưu lượng, mô hình tải, dung lượng, vùng triển khai hoặc khả năng mở rộng không?
- Có thay đổi quyền truy cập, danh tính, secret, mã hóa, bề mặt tấn công hoặc yêu cầu bảo mật không?
- Có thay đổi cách phát hành, rollback, failover, backup/restore hoặc ứng phó sự cố không?
- Có thay đổi nhóm sở hữu, lịch trực, công cụ hoặc trách nhiệm hỗ trợ không?

Nếu câu trả lời cho một câu hỏi cho thấy rủi ro có thể thay đổi, đưa miền liên quan vào phạm vi. Nếu chưa biết tác động đến đâu, phải mở rộng phạm vi để xác minh thay vì mặc định rằng phần không được sửa là an toàn.

### 2.3. Chuyển giao vận hành

Chuyển giao xảy ra khi quyền vận hành được chuyển từ nhóm xây dựng sang nhóm trực, từ một nhóm dịch vụ sang nhóm khác, hoặc từ nhà cung cấp này sang nhà cung cấp khác. Phần mềm có thể không thay đổi, nhưng rủi ro vẫn tăng nếu nhóm tiếp nhận thiếu kiến thức, quyền truy cập, công cụ, lịch trực hoặc khả năng thực hiện thao tác phục hồi.

Phạm vi chuyển giao tập trung vào khả năng tiếp nhận và duy trì vận hành:

- Ranh giới trách nhiệm trước và sau chuyển giao; owner cuối cùng và người có quyền quyết định.
- Kiến trúc, dependency map, luồng quan trọng, giới hạn đã biết và các giả định vận hành.
- Quyền truy cập production, quy trình cấp quyền, phê duyệt và xoay vòng secret.
- Dashboard, alert rule, định tuyến cảnh báo, lịch trực và tuyến chuyển cấp.
- Runbook, hướng dẫn triển khai, rollback, xử lý sự cố, backup/restore và failover.
- SLI/SLO hiện tại, lịch sử sự cố, xu hướng lỗi, tải, dung lượng và các rủi ro đang mở.
- Danh sách công việc tồn đọng, thay đổi đang diễn ra, vấn đề đã biết và cam kết với bên thứ ba.
- Đào tạo, shadowing, diễn tập và bằng chứng nhóm tiếp nhận tự thực hiện được các thao tác thiết yếu.

Một buổi trình bày tài liệu không chứng minh nhóm đã sẵn sàng nhận trực. Cần kiểm tra khả năng thực hiện bằng thao tác có kiểm soát, diễn tập tình huống hoặc shadow/reverse-shadow phù hợp. Nhóm tiếp nhận phải biết khi nào tự xử lý, khi nào chuyển cấp và ai có thẩm quyền quyết định.

Nếu chuyển giao đi kèm thay đổi kỹ thuật, hãy kết hợp phạm vi chuyển giao với đánh giá tác động của thay đổi. Hai lý do này có thể cùng tồn tại trong một ORR.

## 3. Chọn độ sâu theo loại đánh giá

Không phải mọi hạng mục đều cần cùng một mức kiểm tra. Có thể chọn một trong các mức sau cho từng miền vận hành:

| Mức đánh giá | Cách thực hiện | Khi phù hợp |
|---|---|---|
| Đánh giá đầy đủ | Kiểm tra thiết kế, cấu hình, bằng chứng thực thi và khả năng vận hành; thử nghiệm hoặc diễn tập khi cần | Dịch vụ mới, miền rủi ro mới, bằng chứng cũ không còn hiệu lực |
| Đánh giá theo tác động | Lần theo thay đổi đến thành phần, phụ thuộc và kiểm soát bị ảnh hưởng; kiểm tra các giao diện với phần còn lại | Thay đổi lớn có ranh giới và tác động đã xác định |
| Xác nhận bằng chứng hiện có | Kiểm tra nguồn, chủ sở hữu, phiên bản, môi trường, ngày cập nhật và điều kiện áp dụng của bằng chứng trước | Thành phần dùng chung hoặc miền không thay đổi, bằng chứng vẫn còn hiệu lực |
| Kiểm chứng khả năng thực hiện | Thực hiện thao tác, diễn tập, kiểm tra định tuyến cảnh báo hoặc mô phỏng bàn giao | Năng lực trực vận hành, phục hồi, rollback và xử lý sự cố |

Mức đánh giá cần được chọn theo rủi ro và độ tin cậy của bằng chứng. Một tài liệu được cập nhật gần đây vẫn có thể không đủ nếu chưa từng kiểm chứng thao tác. Ngược lại, không cần lặp lại một bài kiểm tra nền tảng nếu có bằng chứng được quản lý tốt, phù hợp với phạm vi và có thể truy xuất.

## 4. Các chiều cần xét khi khoanh vùng

Để không bỏ sót tác động, hãy rà soát phạm vi theo nhiều chiều thay vì chỉ theo tên thành phần.

| Chiều phạm vi | Nội dung cần xác định | Ví dụ câu hỏi |
|---|---|---|
| Luồng nghiệp vụ | Luồng quan trọng, giao dịch và trải nghiệm người dùng | Luồng đăng nhập, thanh toán hoặc tạo đơn nào có thể bị ảnh hưởng? |
| Thành phần kỹ thuật | API, worker, scheduler, database, queue, gateway và cấu hình | Những workload nào trực tiếp tham gia vào luồng? |
| Phụ thuộc | Thành phần upstream, downstream, dịch vụ dùng chung và nhà cung cấp | Nếu phụ thuộc chậm hoặc lỗi, tác động lan đến đâu? |
| Môi trường và vùng | Production, staging tương đồng, cluster, vùng địa lý và failover site | Có khác biệt cấu hình hoặc khả năng phục hồi giữa các vùng không? |
| Vòng đời vận hành | Build, release, deploy, observe, incident, recover và retire | Nhóm nào thực hiện từng hoạt động và có bằng chứng gì? |
| Dữ liệu | Nguồn dữ liệu, luồng dữ liệu, lưu giữ, backup, restore và tính nhất quán | Có thay đổi schema, quyền truy cập hoặc RPO/RTO không? |
| Rủi ro và tác động | Mức độ nghiêm trọng, phạm vi ảnh hưởng, khả năng phát hiện và phục hồi | Sự cố có thể làm mất dữ liệu, gián đoạn giao dịch hoặc vi phạm cam kết không? |
| Con người và trách nhiệm | Owner, nhóm trực, nhóm hỗ trợ, người phê duyệt và nhà cung cấp | Ai nhận cảnh báo và ai có quyền hành động? |
| Bằng chứng | Tính mới, nguồn, môi trường, phiên bản và người xác nhận | Bằng chứng có đúng với phiên bản sắp triển khai không? |

Phạm vi có thể bao gồm một thành phần nằm ngoài quyền sở hữu của nhóm dịch vụ nếu thành phần đó tạo ra rủi ro đáng kể. Trong trường hợp này, nhóm dịch vụ cần xác nhận giao diện vận hành, bằng chứng từ chủ sở hữu thành phần và cách phối hợp khi xảy ra sự cố.

## 5. Quy trình chọn và xác nhận phạm vi

### Bước 1: Ghi rõ sự kiện kích hoạt ORR

Xác định đây là dịch vụ mới, thay đổi lớn, chuyển giao hay kết hợp nhiều lý do. Ghi tên dịch vụ, phiên bản hoặc mốc phát hành, môi trường, thời điểm dự kiến và quyết định cần đưa ra. Với thay đổi lớn, liên kết đến mô tả thay đổi và đường cơ sở trước thay đổi.

### Bước 2: Xác định mức độ quan trọng của dịch vụ

Làm rõ người dùng và quy trình nghiệp vụ phụ thuộc vào dịch vụ, thời gian gián đoạn có thể chấp nhận, hậu quả khi mất hoặc sai dữ liệu, thời điểm tải cao và cam kết dịch vụ. Sử dụng phân loại quan trọng hoặc business impact analysis hiện có nếu chúng còn phù hợp. Mức độ quan trọng quyết định độ sâu kiểm tra, mức bằng chứng cần có và ai phải tham gia quyết định.

### Bước 3: Vẽ ranh giới và luồng phụ thuộc

Lần theo các luồng quan trọng từ điểm vào đến kết quả cuối cùng. Đánh dấu workload, kho dữ liệu, queue, nền tảng, dịch vụ dùng chung, nhà cung cấp và cơ chế dự phòng. Ghi owner cho từng phần và phân biệt thành phần thay đổi với thành phần chỉ bị ảnh hưởng.

Với luồng bất đồng bộ, phải theo dõi cả producer, broker, consumer, retry, dead-letter queue và cơ chế phát lại. Với luồng dữ liệu, phải theo dõi cả nơi ghi, nơi đọc, backup và quy trình khôi phục.

### Bước 4: Phân tích tác động của trigger

So sánh trạng thái hiện tại với trạng thái sau thay đổi hoặc sau chuyển giao. Với mỗi thay đổi, xác định:

- Thành phần được sửa, thêm, bỏ hoặc chuyển quyền sở hữu.
- Luồng nghiệp vụ và SLI/SLO có thể thay đổi.
- Phụ thuộc trực tiếp và gián tiếp có thể bị ảnh hưởng.
- Cấu hình, quyền truy cập, dữ liệu và ranh giới bảo mật liên quan.
- Cảnh báo, dashboard, runbook, lịch trực và quy trình phục hồi cần cập nhật.
- Giả định hoặc bằng chứng cũ có thể mất hiệu lực.

Không dừng ở câu hỏi “có thay đổi mã nguồn không?”. Thay đổi DNS, chứng chỉ, secret, network policy, lịch job hoặc tuyến cảnh báo cũng có thể làm thay đổi readiness.

### Bước 5: Chọn miền và độ sâu đánh giá

Đối chiếu trigger và phân tích tác động với các miền vận hành: ownership, kiến trúc, độ tin cậy, SLI/SLO, năng lực, observability, alerting, incident response, runbook, security, data protection, recovery, release và third-party dependency. Với từng miền, ghi mức đánh giá, lý do đưa vào hoặc tham chiếu bằng chứng hiện có.

Các kiểm soát xuyên suốt như quyền sở hữu, định tuyến cảnh báo, bảo mật và khả năng khôi phục vẫn cần được xác nhận khi thay đổi kỹ thuật có thể ảnh hưởng đến chúng. Không được loại một miền chỉ vì không có file mã nguồn thuộc miền đó trong change set.

### Bước 6: Chốt bằng chứng và người tham gia

Mỗi mục trong phạm vi phải có người cung cấp bằng chứng, người xác nhận và tiêu chí chấp nhận. Mời các nhóm sở hữu thành phần, nhóm trực, nền tảng, dữ liệu, bảo mật và nhà cung cấp khi nội dung liên quan đến họ. Xác định người điều phối ORR và người có thẩm quyền quyết định triển khai hoặc chấp nhận rủi ro.

### Bước 7: Ghi giả định, loại trừ và rủi ro còn lại

Nếu loại một miền hoặc thành phần khỏi phạm vi, ghi lý do, bằng chứng chứng minh không có tác động, owner xác nhận và thời điểm đánh giá lại. Ghi rõ các giả định như lưu lượng không vượt ngưỡng, nền tảng giữ nguyên phiên bản hoặc nhà cung cấp duy trì SLA.

Một mục chưa thể xác minh không nên được ghi thành “không áp dụng”. Hãy đánh dấu là chưa rõ, yêu cầu bổ sung thông tin hoặc mở rộng phạm vi. Mọi rủi ro được chấp nhận phải có người chịu trách nhiệm, biện pháp giảm thiểu và thời hạn hoặc điều kiện xem xét lại.

### Bước 8: Xác nhận phạm vi và quản lý thay đổi phạm vi

Service owner, change owner và các nhóm sở hữu liên quan xác nhận phạm vi trước khi bắt đầu đánh giá. Nếu phát hiện phụ thuộc mới, tác động rộng hơn hoặc bằng chứng không còn hợp lệ, cập nhật phạm vi và thông báo cho người tham gia. Không tiếp tục dùng kết luận của phạm vi cũ khi cơ sở đánh giá đã thay đổi.

## 6. Ma trận định hướng theo ba tình huống

Bảng sau là điểm bắt đầu để chọn phạm vi. Mức độ cụ thể vẫn phải dựa trên kiến trúc và rủi ro thực tế của dịch vụ.

| Miền vận hành | Dịch vụ mới | Thay đổi lớn | Chuyển giao |
|---|---|---|---|
| Hồ sơ dịch vụ và ownership | Thiết lập đầy đủ owner, trách nhiệm và kênh hỗ trợ | Xác nhận owner và trách nhiệm có thay đổi hay không | Xác nhận quyền sở hữu mới, đầu mối trực và quyền quyết định |
| Kiến trúc và phụ thuộc | Kiểm tra toàn bộ luồng và phụ thuộc quan trọng | Kiểm tra thành phần thay đổi và vùng tác động | Bảo đảm nhóm nhận hiểu sơ đồ, luồng và phụ thuộc |
| SLI/SLO và độ tin cậy | Thiết lập SLI/SLO, nguồn đo và giả định | Đánh giá chỉ số, ngân sách lỗi và mục tiêu phục hồi bị ảnh hưởng | Bàn giao mục tiêu, xu hướng, cảnh báo và lịch sử vi phạm |
| Năng lực và hiệu năng | Đánh giá tải dự kiến, giới hạn và hành vi quá tải | Đánh giá lại phần tải, tài nguyên hoặc đường đi thay đổi | Bàn giao baseline, ngưỡng, dự báo và quy trình mở rộng |
| Observability và cảnh báo | Xác minh telemetry, dashboard và alert routing | Kiểm tra tín hiệu, ngưỡng và tuyến cảnh báo bị ảnh hưởng | Kiểm tra nhóm mới nhận được cảnh báo và biết cách xử lý |
| Runbook và ứng phó sự cố | Xây dựng và diễn tập các tình huống quan trọng | Cập nhật runbook theo failure mode mới | Kiểm tra nhóm tiếp nhận có thể thực hiện và chuyển cấp |
| Bảo mật và quyền truy cập | Xem xét đầy đủ các kiểm soát áp dụng | Đánh giá thay đổi danh tính, quyền, secret và ranh giới tin cậy | Thu hồi quyền cũ, cấp quyền mới và xác nhận quy trình truy cập |
| Dữ liệu và phục hồi | Xác nhận backup, restore, RPO/RTO và vòng đời dữ liệu | Kiểm tra ảnh hưởng đến dữ liệu, backup và khả năng phục hồi | Bàn giao quy trình, quyền, bằng chứng restore và trách nhiệm dữ liệu |
| Release và rollback | Xác minh pipeline, phát hành và rollback | Đánh giá chiến lược triển khai, tương thích và rollback mới | Bàn giao quyền phát hành, rollback và quy trình thay đổi |
| Nhà cung cấp và hỗ trợ | Xác định hợp đồng, SLA và đầu mối | Đánh giá nhà cung cấp hoặc tích hợp bị thay đổi | Chuyển thông tin liên hệ, ticket mở và cam kết hỗ trợ |

“Kiểm tra đầy đủ” ở cột dịch vụ mới có thể dùng bằng chứng nền tảng đã được xác nhận. “Kiểm tra theo tác động” ở cột thay đổi lớn phải bao gồm các giao diện và kiểm soát xuyên suốt có liên quan. “Bàn giao” ở cột chuyển giao phải chứng minh nhóm mới có thể hành động, không chỉ đã nhận tài liệu.

## 7. Xác định độ sâu từ mức rủi ro

Khi có nhiều thay đổi hoặc phụ thuộc, có thể dùng các câu hỏi định tính sau để chọn độ sâu. Đây là cách hỗ trợ phán đoán, không phải điểm số tự động thay cho quyết định ORR.

| Yếu tố | Rủi ro cao khi | Hướng đánh giá |
|---|---|---|
| Mức ảnh hưởng | Lỗi có thể gây mất dữ liệu, gián đoạn luồng trọng yếu hoặc ảnh hưởng nhiều khách hàng | Kiểm tra sâu thiết kế, kiểm soát và kịch bản lỗi |
| Phạm vi lan truyền | Thành phần dùng chung hoặc phụ thuộc nhiều dịch vụ | Mở rộng đến các bên liên quan và xác minh ranh giới trách nhiệm |
| Tính mới | Công nghệ, nhà cung cấp hoặc mô hình vận hành chưa có kinh nghiệm | Yêu cầu bằng chứng thực thi và thử nghiệm phù hợp |
| Khả năng đảo ngược | Rollback khó, migration không đảo ngược hoặc có thể mất dữ liệu | Kiểm tra kế hoạch phục hồi, điểm dừng và quyết định go/no-go |
| Khả năng quan sát | Không có tín hiệu đủ tin cậy để phát hiện hoặc khoanh vùng lỗi | Bổ sung telemetry, alert và kiểm chứng định tuyến |
| Độ không chắc chắn | Chưa rõ dependency, owner, tải hoặc tác động | Mở rộng phạm vi và yêu cầu xác minh trước khi kết luận |
| Khả năng vận hành | Nhóm trực thiếu quyền, kỹ năng hoặc runbook | Diễn tập, đào tạo hoặc trì hoãn bàn giao cho đến khi khắc phục |

Nếu nhiều yếu tố rủi ro cao cùng xuất hiện, cần xem xét đánh giá đầy đủ cho miền liên quan dù thay đổi được gọi là “nhỏ”. Ngược lại, chỉ được thu hẹp phạm vi khi có bằng chứng rõ rằng phần bị loại không chịu tác động và rủi ro còn lại đã được người có thẩm quyền chấp nhận.

## 8. Vai trò và trách nhiệm khi chốt phạm vi

Chọn phạm vi là công việc phối hợp. Một người điều phối có thể tổng hợp, nhưng không thể tự xác nhận thay cho owner của từng miền.

| Vai trò | Trách nhiệm khi xác định phạm vi |
|---|---|
| Service owner | Chịu trách nhiệm về ranh giới dịch vụ, mức độ quan trọng, rủi ro tổng thể và xác nhận phạm vi dịch vụ |
| Change owner hoặc delivery lead | Mô tả thay đổi, phiên bản, kế hoạch phát hành, tác động dự kiến và các giả định |
| Nhóm vận hành/on-call | Xác nhận khả năng trực, cảnh báo, runbook, quyền truy cập và cách xử lý thực tế |
| Nhóm nền tảng | Xác nhận thành phần hạ tầng dùng chung, bằng chứng nền tảng và các giao diện vận hành |
| Nhóm dữ liệu | Xác nhận dữ liệu, schema, backup, restore, tính nhất quán và quyền truy cập dữ liệu |
| Nhóm bảo mật | Xác nhận ranh giới tin cậy, danh tính, quyền, secret và kiểm soát bảo mật liên quan |
| Chủ sở hữu nhà cung cấp | Cung cấp hợp đồng, SLA, kênh hỗ trợ và bằng chứng của phụ thuộc bên ngoài |
| ORR facilitator/chair | Điều phối phạm vi, ghi nhận bất đồng, kiểm tra tính đầy đủ và đưa vấn đề đến đúng người quyết định |
| Người có thẩm quyền chấp nhận rủi ro | Quyết định đối với rủi ro còn lại theo quyền hạn của tổ chức |

Có thể dùng RACI cho các hoạt động chốt phạm vi. Ví dụ:

| Hoạt động | Service owner | Change owner | Ops/on-call | Nhóm chuyên trách | ORR chair |
|---|---:|---:|---:|---:|---:|
| Mô tả trigger và thay đổi | A | R | C | C | I |
| Xác định luồng và ranh giới dịch vụ | A/R | C | C | C | I |
| Phân tích tác động kỹ thuật | A | R | C | R/C | C |
| Xác định miền vận hành cần kiểm tra | A | R | R/C | R/C | C |
| Xác nhận bằng chứng thuộc miền | A | C | R | R | I |
| Chốt phạm vi và ghi nhận bất đồng | A | C | C | C | R |

Ma trận thực tế có thể khác theo cơ cấu tổ chức. Điều quan trọng là mỗi quyết định có một người chịu trách nhiệm cuối cùng, người thực hiện và các bên cần tham vấn. Người chấp nhận rủi ro phải có thẩm quyền phù hợp với mức độ ảnh hưởng.

## 9. Ví dụ: thay đổi lớn khi chuyển database

Một dịch vụ đặt hàng đang chạy với database tự quản lý trên máy ảo. Nhóm dự định chuyển sang database được quản lý để tăng khả năng sẵn sàng và giảm công việc bảo trì. Change set chủ yếu gồm cấu hình kết nối và quy trình migration, nhưng tác động vận hành rộng hơn phần mã nguồn.

Phạm vi ORR cần bao gồm:

- **Ứng dụng:** connection pool, timeout, retry, xử lý lỗi kết nối, hành vi khi database failover và tương thích driver.
- **Dữ liệu:** migration, tính toàn vẹn, đồng bộ dữ liệu, kế hoạch cutover, kiểm tra sau chuyển đổi và khả năng quay lại.
- **Khả năng phục hồi:** backup, point-in-time recovery nếu áp dụng, restore test, RPO/RTO và quyền thực hiện khôi phục.
- **Năng lực:** giới hạn kết nối, CPU, storage, IOPS, tăng trưởng dữ liệu và hành vi khi đạt quota.
- **Quan sát:** metric database, độ trễ truy vấn, connection saturation, lỗi ứng dụng và cảnh báo được định tuyến.
- **Bảo mật:** network access, identity, secret, mã hóa và audit log.
- **Vận hành:** owner database mới, kênh hỗ trợ nhà cung cấp, runbook failover, lịch trực và trách nhiệm trong sự cố.
- **Phát hành:** thứ tự migration, thời điểm cutover, tiêu chí dừng, rollback hoặc phương án khôi phục nếu không thể đảo ngược.

Các phần khác của dịch vụ như giao diện người dùng có thể được tham chiếu từ ORR trước nếu không bị ảnh hưởng và bằng chứng vẫn còn hiệu lực. Tuy nhiên, nhóm vẫn phải kiểm tra luồng đặt hàng đầu cuối sau cutover để xác nhận SLI/SLO và hành vi nghiệp vụ. Phạm vi được mở rộng khi phát hiện truy vấn từ worker, báo cáo hoặc tác vụ đối soát cũng dùng database cũ.

Ví dụ này cho thấy tên thay đổi không đủ để xác định phạm vi. Phải lần theo dependency và failure mode để biết các miền nào cần kiểm tra.

## 10. Ví dụ: chuyển giao dịch vụ sang nhóm trực mới

Một nhóm phát triển đã vận hành dịch vụ trong giai đoạn đầu. Tổ chức chuyển nhiệm vụ trực production sang nhóm SRE. Không có thay đổi mã nguồn trong đợt chuyển giao.

Phạm vi cần tập trung vào các bằng chứng và thao tác mà nhóm SRE sẽ sử dụng:

1. Nhóm SRE truy cập được production, dashboard, log, trace, hệ thống ticket và công cụ triển khai theo quyền đã phê duyệt.
2. Cảnh báo quan trọng đến đúng lịch trực; nhóm SRE biết phân loại, xác nhận và chuyển cấp.
3. Runbook mô tả triệu chứng, bước kiểm tra, hành động an toàn, điều kiện rollback và tuyến escalation.
4. Nhóm SRE hiểu SLI/SLO, mức độ nghiêm trọng, các lỗi thường gặp và lịch sử sự cố.
5. Nhóm SRE thực hiện được một tình huống diễn tập như worker bị dừng, backlog tăng hoặc dependency timeout.
6. Owner của dữ liệu, nền tảng và nhà cung cấp được xác định; các ticket mở và rủi ro chưa giải quyết được bàn giao.
7. Quyền và trách nhiệm của nhóm cũ được điều chỉnh sau khi nhóm mới xác nhận khả năng tiếp nhận.

Nếu diễn tập cho thấy nhóm mới không thể khôi phục worker hoặc không biết gọi ai khi database lỗi, việc bàn giao chưa hoàn tất dù tài liệu đã được gửi. ORR phải ghi khoảng trống, người xử lý và điều kiện để chuyển quyền trực.

## 11. Hồ sơ phạm vi và khả năng truy vết

Kết quả chọn phạm vi nên được lưu trong một Scope Charter hoặc phần tương đương của hồ sơ ORR. Một bản ghi tối thiểu cần có:

| Trường | Nội dung |
|---|---|
| Service và trigger | Tên dịch vụ, dịch vụ mới/thay đổi lớn/chuyển giao, phiên bản và mốc quyết định |
| Mục tiêu đánh giá | Quyết định mà ORR cần hỗ trợ |
| Mức độ quan trọng | Luồng trọng yếu, tác động nghiệp vụ và yêu cầu phục hồi |
| Ranh giới | Thành phần, workload, môi trường, vùng, phụ thuộc và nhóm liên quan |
| Miền đánh giá | Miền vận hành và mức độ kiểm tra được chọn |
| Cơ sở chọn phạm vi | Thay đổi, dependency map, phân tích rủi ro và giả định |
| Ngoại lệ | Thành phần/miền không đánh giá, lý do, bằng chứng và người xác nhận |
| Bằng chứng | Liên kết, phiên bản, môi trường, ngày cập nhật và người cung cấp |
| Trách nhiệm | Service owner, change owner, người thực hiện, người xác nhận và người quyết định |
| Rủi ro còn lại | Mức ảnh hưởng, biện pháp giảm thiểu, owner và hạn xử lý |
| Phê duyệt phạm vi | Người xác nhận, thời điểm và lịch sử thay đổi phạm vi |

Mỗi mục trong scope nên truy vết được đến một bằng chứng và một kết quả: đạt, không đạt, chưa xác minh, không áp dụng có lý do hoặc rủi ro được chấp nhận. Điều này giúp người ra quyết định hiểu chính xác phần nào đã được kiểm tra.

### Mẫu phát biểu phạm vi

**Dịch vụ mới**

> ORR đánh giá toàn bộ luồng [tên luồng] của dịch vụ [tên dịch vụ] trên môi trường [môi trường] trước lần triển khai production đầu tiên. Phạm vi gồm [workload], [dữ liệu], [phụ thuộc] và các miền ownership, SLI/SLO, năng lực, quan sát, cảnh báo, runbook, bảo mật và phục hồi. Bằng chứng nền tảng dùng chung được tham chiếu khi còn hiệu lực; nhóm dịch vụ xác nhận cấu hình và tích hợp của mình.

**Thay đổi lớn**

> ORR đánh giá thay đổi [mô tả] từ baseline [phiên bản/trạng thái trước] sang [trạng thái dự kiến]. Phạm vi gồm các thành phần [danh sách], các luồng [danh sách], phụ thuộc liên quan và các kiểm soát bị ảnh hưởng: [miền]. Những miền được tham chiếu từ đánh giá trước phải có bằng chứng còn hiệu lực và xác nhận không chịu tác động. Các tác động chưa rõ được giữ trong phạm vi cho đến khi xác minh.

**Chuyển giao**

> ORR xác minh khả năng tiếp nhận vận hành dịch vụ [tên dịch vụ] từ [nhóm hiện tại] sang [nhóm tiếp nhận] kể từ [mốc]. Phạm vi gồm quyền sở hữu, quyền truy cập, lịch trực, định tuyến cảnh báo, dashboard, runbook, SLI/SLO, quy trình triển khai và phục hồi, phụ thuộc, rủi ro mở và diễn tập các thao tác thiết yếu. Chuyển giao chỉ được xác nhận khi nhóm tiếp nhận chứng minh khả năng thực hiện và các quyền quyết định đã rõ.

## 12. Khi nào cần mở rộng hoặc xem lại phạm vi?

Phạm vi ban đầu là một giả thuyết dựa trên thông tin hiện có. Cần mở rộng hoặc xem lại khi:

- Sơ đồ kiến trúc không khớp với tài nguyên production hoặc phát hiện workload chưa được kiểm kê.
- Một phụ thuộc mới có thể ảnh hưởng đến luồng trọng yếu.
- Thay đổi tác động đến dữ liệu, bảo mật, quyền truy cập hoặc phục hồi nhiều hơn dự kiến.
- Bằng chứng được tham chiếu thuộc phiên bản, môi trường hoặc cấu hình khác.
- Owner không xác nhận ranh giới hoặc không có quyền thực hiện trách nhiệm.
- Cảnh báo, runbook hoặc lịch trực không phản ánh mô hình vận hành sau thay đổi.
- Kết quả thử nghiệm cho thấy failure mode hoặc phạm vi ảnh hưởng mới.
- Mốc phát hành, nội dung thay đổi hoặc nhóm tiếp nhận thay đổi so với scope đã duyệt.

Có thể thu hẹp phạm vi khi đã chứng minh phần bị loại không bị ảnh hưởng, bằng chứng trước đó vẫn hợp lệ và owner chịu trách nhiệm xác nhận. Việc thu hẹp phải được ghi lại cùng lý do và người chấp thuận.

Nếu thay đổi phạm vi làm tăng đáng kể số miền, bằng chứng hoặc nhóm cần tham gia, hãy cập nhật lịch ORR và thời điểm quyết định. Không nên giữ lịch cũ bằng cách bỏ qua phần rủi ro mới phát hiện.

## 13. Những sai lầm thường gặp

**Dùng cùng một checklist cho mọi trigger.** Checklist chung giúp không quên miền vận hành, nhưng độ sâu và bằng chứng cần thiết khác nhau. Hãy bắt đầu từ lý do đánh giá và tác động thực tế.

**Chỉ đánh giá phần code được sửa.** Thay đổi kỹ thuật có thể ảnh hưởng đến dữ liệu, quyền truy cập, năng lực, cảnh báo và khôi phục. Lần theo luồng và dependency để xác định phạm vi.

**Coi chuyển giao là gửi tài liệu.** Người tiếp nhận phải có quyền, kỹ năng, lịch trực, công cụ và khả năng thực hiện thao tác. Kiểm chứng bằng thực hành hoặc diễn tập.

**Loại phần dùng chung khỏi phạm vi mà không có bằng chứng.** Dịch vụ dùng chung có thể được đánh giá ở cấp nền tảng, nhưng nhóm dịch vụ phải xác nhận cấu hình tích hợp, SLA nội bộ và đường chuyển cấp.

**Ghi “không áp dụng” để đóng nhanh hạng mục.** Chỉ dùng khi có lý do và bằng chứng. Nếu chưa biết tác động, ghi chưa xác minh và tiếp tục điều tra.

**Không cập nhật phạm vi khi xuất hiện thông tin mới.** Scope đã duyệt không còn đủ nếu dependency, phiên bản hoặc mô hình vận hành thay đổi. Phải quản lý thay đổi phạm vi như một phần của ORR.

**Không xác định người chấp nhận rủi ro.** Nhóm thực hiện có thể đề xuất biện pháp, nhưng việc chấp nhận rủi ro phải thuộc người có thẩm quyền và được ghi nhận.

## 14. Tiêu chí hoàn tất bước chọn phạm vi

Bước chọn phạm vi hoàn tất khi:

- Lý do ORR và quyết định cần hỗ trợ đã rõ.
- Mức độ quan trọng của dịch vụ và các luồng trọng yếu đã được xác định.
- Ranh giới thành phần, môi trường, vùng và phụ thuộc có thể truy vết.
- Các miền vận hành và độ sâu đánh giá đã được chọn theo trigger và rủi ro.
- Những phần tham chiếu hoặc loại trừ có bằng chứng, lý do và owner xác nhận.
- Người cung cấp bằng chứng, người xác nhận và người có thẩm quyền quyết định đã được xác định.
- Giả định, bất định và rủi ro còn lại được ghi nhận.
- Service owner và các nhóm liên quan đã xác nhận phạm vi; có cơ chế cập nhật nếu thông tin thay đổi.

Phạm vi tốt giúp ORR trả lời một câu hỏi thực tế: với dịch vụ hoặc thay đổi cụ thể này, chúng ta đã kiểm tra đúng những thành phần và năng lực vận hành có thể ảnh hưởng đến production chưa? Khi ranh giới, bằng chứng và trách nhiệm đều rõ, quyết định triển khai hoặc bàn giao có cơ sở để giải thích, kiểm tra và theo dõi sau đó.
