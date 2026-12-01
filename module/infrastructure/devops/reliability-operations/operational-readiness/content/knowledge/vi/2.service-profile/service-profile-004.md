# Xác định mức quan trọng và tác động khi dịch vụ gián đoạn

Trước khi đưa một dịch vụ vào production, đội phát triển và vận hành cần hiểu dịch vụ đó quan trọng đến đâu, ai phụ thuộc vào nó và điều gì sẽ xảy ra nếu dịch vụ ngừng hoạt động. Một API phục vụ thanh toán trực tiếp có thể làm giao dịch của khách hàng dừng ngay khi gặp lỗi. Một dịch vụ tổng hợp báo cáo nội bộ có thể vẫn cho phép nhân viên làm việc bằng dữ liệu cũ trong vài giờ. Cả hai đều cần được vận hành có trách nhiệm, nhưng mức độ khẩn cấp, cách ứng phó và nguồn lực phục hồi không giống nhau.

**Mức quan trọng của dịch vụ (service criticality)** thể hiện mức độ thiết yếu của dịch vụ đối với người dùng, quy trình kinh doanh và các dịch vụ khác. **Tác động khi gián đoạn (service disruption impact)** mô tả hậu quả cụ thể khi dịch vụ không hoạt động hoặc suy giảm, xét theo phạm vi ảnh hưởng và thời gian kéo dài. Đánh giá hai yếu tố này giúp tổ chức xác định thứ tự ưu tiên, yêu cầu hỗ trợ, mục tiêu phục hồi và mức kiểm soát cần có trước khi triển khai.

Trong module DevOps Reliability Operations, hồ sơ dịch vụ là đầu vào để đánh giá mức sẵn sàng vận hành. Hồ sơ cần cho biết dịch vụ làm gì, ai sở hữu, ai sử dụng, các phụ thuộc quan trọng, mức độ ảnh hưởng khi lỗi và yêu cầu phục hồi. Những thông tin này giúp Operational Readiness Review (ORR) tập trung vào rủi ro thực tế và đưa ra quyết định triển khai, bàn giao phù hợp.

## 1. Hồ sơ dịch vụ và mức quan trọng

**Hồ sơ dịch vụ (service profile)** là bản ghi có cấu trúc mô tả một dịch vụ từ góc nhìn kinh doanh và vận hành. Nó giúp các đội có cùng cách hiểu về phạm vi dịch vụ, trách nhiệm, người dùng, phụ thuộc và yêu cầu hỗ trợ. Hồ sơ nên được lưu ở nơi các đội phát triển, SRE, vận hành, bảo mật và hỗ trợ có thể truy cập, đồng thời có người chịu trách nhiệm cập nhật.

Một hồ sơ cơ bản thường có các nhóm thông tin sau:

| Nhóm thông tin | Nội dung cần ghi nhận | Vì sao cần |
|---|---|---|
| Nhận diện dịch vụ | Tên, mô tả, mã định danh, môi trường và phạm vi chức năng | Tránh nhầm lẫn giữa các dịch vụ hoặc thành phần có tên gần giống |
| Mục đích kinh doanh | Quy trình hoặc kết quả kinh doanh mà dịch vụ hỗ trợ | Hiểu điều gì bị ảnh hưởng nếu dịch vụ không hoạt động |
| Người dùng và bên phụ thuộc | Khách hàng, nhân viên, hệ thống gọi API, đội hỗ trợ và đối tác | Xác định phạm vi ảnh hưởng trực tiếp và gián tiếp |
| Quyền sở hữu | Đội owner, người liên hệ, lịch trực, tuyến escalation | Biết ai chịu trách nhiệm khi chất lượng dịch vụ suy giảm |
| Ranh giới dịch vụ | Chức năng thuộc dịch vụ, chức năng do hệ thống khác cung cấp, API và luồng dữ liệu | Đánh giá đúng phạm vi lỗi và trách nhiệm giữa các đội |
| Phụ thuộc | Database, message broker, identity provider, nhà cung cấp bên ngoài, nền tảng dùng chung | Nhận diện điểm lỗi có thể lan truyền |
| Dữ liệu | Loại dữ liệu, mức nhạy cảm, yêu cầu toàn vẹn, lưu giữ và khôi phục | Xác định hậu quả của mất dữ liệu, sai dữ liệu hoặc lộ dữ liệu |
| Mức quan trọng và tác động | Cấp độ criticality, kịch bản gián đoạn, phạm vi và mức độ nghiêm trọng | Ưu tiên ứng phó và đầu tư độ tin cậy |
| Mục tiêu phục hồi | RTO, RPO, thời gian chịu gián đoạn tối đa và phương án phục hồi | Chuyển nhu cầu kinh doanh thành yêu cầu kỹ thuật có thể kiểm chứng |
| Hỗ trợ và vận hành | SLI/SLO, dashboard, cảnh báo, runbook, backup, rollback và DR | Xác nhận dịch vụ có thể được theo dõi và hỗ trợ trong thực tế |

Hồ sơ không phải một danh sách tài sản kỹ thuật đơn thuần. Ví dụ, ghi “PostgreSQL, Kubernetes, Redis” cho biết một số công nghệ được sử dụng, nhưng chưa giải thích những thành phần đó phục vụ luồng nghiệp vụ nào, mất chúng sẽ gây hậu quả gì và đội nào có thể khôi phục.

### Phân biệt mức quan trọng và mức độ ảnh hưởng

Hai khái niệm liên quan nhưng trả lời các câu hỏi khác nhau:

- **Mức quan trọng** trả lời: dịch vụ thiết yếu đến đâu đối với hoạt động của tổ chức và các bên phụ thuộc?
- **Tác động gián đoạn** trả lời: trong một tình huống lỗi cụ thể, ai bị ảnh hưởng, điều gì không thực hiện được và hậu quả nghiêm trọng đến mức nào?

Một dịch vụ có mức quan trọng cao thường có khả năng tạo ra tác động lớn khi ngừng hoạt động. Tuy nhiên, tác động thực tế còn phụ thuộc vào thời điểm, thời lượng, phạm vi lỗi và phương án thay thế. Một dịch vụ quan trọng có thể chỉ suy giảm nhẹ nếu có chế độ dự phòng hoạt động tốt; một dịch vụ ít được chú ý có thể gây tác động lớn nếu nó là phụ thuộc dùng chung của nhiều hệ thống.

Cần đánh giá dịch vụ theo chức năng mà người dùng nhận được, thay vì chỉ nhìn vào tên ứng dụng, kích thước hệ thống hoặc mức tiêu thụ tài nguyên. Một thành phần nhỏ nằm trên đường đi của mọi giao dịch có thể quan trọng hơn một cụm máy chủ lớn chỉ chạy tác vụ theo lô vào ban đêm.

## 2. Xác định dịch vụ hỗ trợ quy trình nào và ai phụ thuộc vào nó

Bước đầu tiên là hiểu dịch vụ tạo ra giá trị gì. Đội sở hữu nên mô tả dịch vụ bằng ngôn ngữ nghiệp vụ: người dùng thực hiện công việc gì, kết quả nào cần được tạo ra và dịch vụ tham gia ở bước nào.

Thay vì mô tả chung chung “dịch vụ xử lý request”, có thể mô tả “dịch vụ xác thực người dùng trước khi họ truy cập tài khoản và thực hiện giao dịch”. Cách mô tả này làm rõ rằng gián đoạn không chỉ ảnh hưởng đến một API mà có thể chặn nhiều hành trình của khách hàng.

### Xác định người dùng và bên phụ thuộc

Người dùng của dịch vụ có thể là con người hoặc hệ thống khác. Cần xem xét ít nhất:

- Khách hàng bên ngoài và các nhóm người dùng nội bộ.
- Ứng dụng web, ứng dụng di động, API gateway hoặc dịch vụ gọi trực tiếp.
- Các quy trình nghiệp vụ dựa vào kết quả của dịch vụ.
- Đối tác, nhà cung cấp và hệ thống tích hợp.
- Đội hỗ trợ khách hàng, tài chính, vận hành hoặc tuân thủ cần dữ liệu từ dịch vụ.

Không nên chỉ đếm số lượng người dùng trực tiếp. Một API nội bộ có ít caller vẫn có thể ảnh hưởng đến hàng triệu khách hàng nếu caller đó là hệ thống xử lý đơn hàng. Cần truy ngược từ dịch vụ đến các hành trình và kết quả cuối cùng.

### Lập bản đồ phụ thuộc

Phụ thuộc thường có nhiều lớp:

1. **Phụ thuộc kỹ thuật trực tiếp:** database, cache, queue, object storage, DNS, identity provider và nền tảng mạng.
2. **Phụ thuộc nghiệp vụ:** dịch vụ khác cần dữ liệu hoặc quyết định do dịch vụ đang xét cung cấp.
3. **Phụ thuộc tổ chức:** đội vận hành nền tảng, đội quản lý nhà cung cấp, người phê duyệt thay đổi hoặc nhóm hỗ trợ ngoài giờ.
4. **Phụ thuộc dữ liệu:** nguồn dữ liệu đầu vào, pipeline đồng bộ, hệ thống lưu trữ và nơi tiêu thụ dữ liệu.

Một sơ đồ phụ thuộc cần thể hiện chiều gọi, dữ liệu được trao đổi, mức độ quan trọng và phương án khi phụ thuộc không sẵn sàng. Cần phân biệt phụ thuộc bắt buộc với phụ thuộc có thể suy giảm chức năng. Nếu một dịch vụ có thể chuyển sang chế độ read-only khi hệ thống ghi bị lỗi, tác động có thể khác đáng kể so với trường hợp mọi request đều thất bại.

Ví dụ:

~~~mermaid
flowchart LR
    U["Khách hàng"] --> APP["Ứng dụng bán hàng"]
    APP --> PAY["API thanh toán"]
    PAY --> IDP["Dịch vụ định danh"]
    PAY --> PSP["Nhà cung cấp thanh toán"]
    PAY --> DB["Cơ sở dữ liệu giao dịch"]
    PAY --> MQ["Hàng đợi sự kiện"]
    MQ --> ORD["Dịch vụ đơn hàng"]
~~~

Nếu API thanh toán bị gián đoạn, khách hàng có thể không hoàn tất giao dịch. Nếu hàng đợi sự kiện chậm nhưng API vẫn nhận yêu cầu, giao dịch có thể đã được ghi nhận nhưng trạng thái đơn hàng cập nhật trễ. Hai tình huống này cần cách phát hiện, thông báo và phục hồi khác nhau. Sơ đồ giúp nhận diện mối liên hệ, nhưng vẫn cần xác minh bằng luồng xử lý thực tế và kiểm thử lỗi.

## 3. Đánh giá tác động theo nhiều chiều

Không có một chỉ số duy nhất thể hiện đầy đủ tác động của sự cố. Đội đánh giá nên xem xét các chiều sau và ghi rõ bằng chứng hoặc giả định cho từng nhận định.

| Chiều tác động | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Khách hàng và người dùng | Ai không thể hoàn thành công việc? Có bao nhiêu người bị ảnh hưởng? | Người dùng không đăng nhập hoặc không thể đặt hàng |
| Doanh thu và tài chính | Có giao dịch bị mất, trì hoãn, hoàn tiền hoặc phát sinh chi phí không? | Thanh toán thất bại, đơn hàng không được ghi nhận |
| Hoạt động nội bộ | Đội nào không thể làm việc? Có quy trình thủ công thay thế không? | Nhân viên kho không nhận được danh sách đơn mới |
| Dữ liệu | Có nguy cơ mất, sai lệch, trùng lặp hoặc không nhất quán dữ liệu không? | Trạng thái thanh toán khác trạng thái đơn hàng |
| Pháp lý và tuân thủ | Có vi phạm thời hạn, nghĩa vụ báo cáo, lưu trữ hoặc bảo vệ dữ liệu không? | Không thể truy xuất hồ sơ cần thiết khi kiểm toán |
| An toàn và sức khỏe | Sự cố có thể gây nguy hiểm cho con người hoặc làm gián đoạn dịch vụ thiết yếu không? | Hệ thống giám sát thiết bị không gửi cảnh báo |
| Danh tiếng và niềm tin | Người dùng có mất niềm tin hoặc chuyển sang dịch vụ khác không? | Nhiều lần gián đoạn trong thời điểm giao dịch cao điểm |
| Hệ thống và phụ thuộc | Lỗi có lan sang dịch vụ khác hoặc làm cạn tài nguyên dùng chung không? | Retry đồng loạt gây quá tải database và API phụ thuộc |

Không phải dịch vụ nào cũng có tác động ở mọi chiều. Hãy ghi “không áp dụng” khi phù hợp và nêu lý do, thay vì bỏ trống khiến người đọc không biết khía cạnh đó đã được xem xét hay chưa.

### Đánh giá phạm vi ảnh hưởng

Phạm vi ảnh hưởng mô tả phần nào của dịch vụ hoặc nhóm người dùng bị tác động. Có thể phân biệt:

- **Toàn bộ dịch vụ:** mọi request hoặc mọi người dùng đều bị ảnh hưởng.
- **Một phần chức năng:** chỉ một API, tính năng hoặc hành trình bị lỗi.
- **Một nhóm người dùng:** ví dụ một khu vực, tenant, phiên bản ứng dụng hoặc nhóm khách hàng.
- **Một mức chất lượng:** dịch vụ vẫn phản hồi nhưng chậm, dữ liệu cũ hoặc tỷ lệ lỗi tăng.
- **Một nhóm phụ thuộc:** một số hệ thống gọi dịch vụ bị lỗi trong khi các hệ thống khác vẫn hoạt động.

Cần ghi cả tỷ lệ người dùng bị ảnh hưởng và mức độ quan trọng của nhóm đó. Một lỗi chỉ tác động đến một tỷ lệ nhỏ nhưng chặn hoàn toàn giao dịch của nhóm khách hàng doanh nghiệp lớn có thể nghiêm trọng hơn một lỗi nhẹ ảnh hưởng đến nhiều người dùng.

### Đánh giá theo thời gian

Tác động thường tăng theo thời gian gián đoạn. Một báo cáo nội bộ có thể chấp nhận trễ 30 phút nhưng không thể chấp nhận dữ liệu sai trong kỳ chốt sổ. Một dịch vụ đăng nhập có thể gây ảnh hưởng ngay khi ngừng hoạt động vì chặn mọi hành trình tiếp theo.

Nên đặt câu hỏi ở các mốc thời gian phù hợp với dịch vụ:

- Điều gì xảy ra trong vài phút đầu?
- Sau 15 hoặc 30 phút, nhóm người dùng hay quy trình nào bắt đầu bị ảnh hưởng?
- Sau vài giờ, có tồn đọng công việc, giao dịch hoặc dữ liệu không?
- Nếu kéo dài một ngày, có phát sinh hậu quả tài chính, tuân thủ hoặc danh tiếng đáng kể không?
- Có thời điểm cao điểm hoặc thời hạn nghiệp vụ nào làm tác động tăng nhanh không?

Các mốc thời gian phải dựa trên thực tế kinh doanh, không chọn tùy tiện theo một mẫu chung. Cần phân tích cả thời điểm xảy ra sự cố: cùng một giờ gián đoạn có thể ít ảnh hưởng vào ban đêm nhưng rất nghiêm trọng trong giờ giao dịch hoặc thời điểm chốt kỳ.

## 4. Phân loại mức quan trọng của dịch vụ

Phân loại (service tiering) giúp tổ chức áp dụng mức hỗ trợ và đầu tư độ tin cậy phù hợp với hậu quả khi dịch vụ lỗi. Mỗi tổ chức có thể dùng tên tier, số cấp hoặc quy tắc riêng. Điều quan trọng là tiêu chí phải được định nghĩa nhất quán và các đội hiểu cùng một ý nghĩa.

Ví dụ về một mô hình bốn cấp:

| Cấp tham khảo | Đặc điểm | Kỳ vọng vận hành thường gặp |
|---|---|---|
| **Tier 0 – Thiết yếu** | Gián đoạn gây nguy cơ an toàn, vi phạm nghiêm trọng, ngừng quy trình cốt lõi hoặc ảnh hưởng diện rộng tới nhiều dịch vụ trọng yếu | Hỗ trợ liên tục, phát hiện và escalation nhanh, phương án dự phòng và phục hồi được kiểm chứng |
| **Tier 1 – Quan trọng cao** | Gián đoạn ảnh hưởng đáng kể đến khách hàng, doanh thu hoặc hoạt động cốt lõi; thời gian chịu lỗi ngắn | On-call rõ ràng, SLO chặt chẽ, runbook đầy đủ, kiểm thử tải và phục hồi định kỳ |
| **Tier 2 – Quan trọng trung bình** | Có ảnh hưởng đến một số quy trình nhưng có thể trì hoãn hoặc dùng phương án thay thế trong thời gian giới hạn | Hỗ trợ theo lịch phù hợp, cảnh báo và phục hồi theo mức độ ảnh hưởng |
| **Tier 3 – Thông thường** | Gián đoạn có tác động hạn chế, thường có cách làm lại hoặc chấp nhận được độ trễ dài hơn | Có owner, giám sát cơ bản, backup và quy trình khôi phục phù hợp |

Đây chỉ là ví dụ về cách tổ chức các cấp. Không được mặc định Tier 0 luôn là cấp cao nhất ở mọi công ty; có tổ chức dùng Tier 1 cho dịch vụ quan trọng nhất. Tên cấp cần được định nghĩa trong chính sách nội bộ.

### Tiêu chí phân loại

Có thể dùng các tiêu chí sau để xác định cấp:

- Mức độ thiết yếu của quy trình kinh doanh mà dịch vụ hỗ trợ.
- Mức độ nghiêm trọng nếu người dùng không thể hoàn thành công việc.
- Số lượng và loại người dùng bị ảnh hưởng.
- Thời gian tổ chức có thể hoạt động khi thiếu dịch vụ.
- Khả năng có phương án thay thế và thời gian duy trì phương án đó.
- Khả năng lỗi lan sang các dịch vụ khác.
- Mức nhạy cảm và yêu cầu toàn vẹn của dữ liệu.
- Nghĩa vụ pháp lý, hợp đồng, an toàn và cam kết với khách hàng.
- Khả năng phát hiện, cô lập và khôi phục sự cố.

Không nên cộng điểm máy móc rồi coi kết quả là chân lý. Một tác động an toàn hoặc tuân thủ đặc biệt nghiêm trọng có thể cần nâng cấp phân loại dù các tiêu chí khác có điểm thấp. Mọi quy tắc chấm điểm nên đi kèm ngưỡng, trọng số, trường hợp ngoại lệ và người có quyền phê duyệt.

### Ví dụ ma trận đánh giá

Một cách đơn giản là chấm mức độ nghiêm trọng của từng chiều tác động, sau đó xem xét thời gian và phạm vi:

| Mức | Khách hàng / kinh doanh | Hoạt động và dữ liệu | Cách diễn giải |
|---|---|---|---|
| Thấp | Bất tiện nhỏ, ít người bị ảnh hưởng | Có thể trì hoãn hoặc làm lại mà không mất dữ liệu quan trọng | Có thể xử lý theo quy trình hỗ trợ thông thường |
| Trung bình | Một nhóm người dùng hoặc một chức năng bị gián đoạn | Có tồn đọng nhưng có cách xử lý thay thế | Cần owner theo dõi và thời hạn khôi phục rõ |
| Cao | Quy trình quan trọng bị dừng, nhiều khách hàng hoặc doanh thu bị ảnh hưởng | Có nguy cơ mất dữ liệu, sai giao dịch hoặc gián đoạn diện rộng | Cần incident response và escalation ưu tiên |
| Nghiêm trọng | Dịch vụ thiết yếu không thể cung cấp, hậu quả lớn hoặc có rủi ro an toàn / tuân thủ | Khôi phục chậm có thể gây thiệt hại không thể chấp nhận | Cần kích hoạt quy trình khẩn cấp và quyết định ở cấp có thẩm quyền |

Ví dụ, một lỗi khiến 2% request thất bại có thể được xếp mức cao nếu 2% đó đều là giao dịch có giá trị lớn hoặc thuộc một khu vực duy nhất không có phương án thay thế. Ngược lại, tỷ lệ request lỗi cao trong một tác vụ báo cáo có thể có tác động thấp nếu dữ liệu còn nguyên và có thể chạy lại trước hạn nghiệp vụ.

## 5. Liên kết tác động với mục tiêu phục hồi

Đánh giá tác động chỉ có ích khi được chuyển thành yêu cầu phục hồi cụ thể. Hai khái niệm thường được sử dụng là **RTO** và **RPO**.

- **RTO (Recovery Time Objective)** là khoảng thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn. Ví dụ, RTO hai giờ nghĩa là tổ chức đặt mục tiêu đưa dịch vụ trở lại trạng thái có thể sử dụng trong vòng hai giờ kể từ thời điểm gián đoạn theo cách đo đã thống nhất.
- **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu thị bằng khoảng thời gian dữ liệu. Ví dụ, RPO 15 phút nghĩa là phương án phục hồi được thiết kế để giới hạn lượng dữ liệu có thể mất tương đương tối đa 15 phút cập nhật gần nhất.

RTO và RPO phải xuất phát từ nhu cầu kinh doanh và được kiểm chứng bằng kiến trúc, quy trình cùng kết quả diễn tập. Không nên chọn mục tiêu chỉ vì nền tảng hiện tại có thể đáp ứng hoặc vì một con số phổ biến trong ngành.

Một số khái niệm liên quan:

- **MTPD / MTD (Maximum Tolerable Period of Disruption / Maximum Tolerable Downtime):** khoảng thời gian gián đoạn tối đa mà tổ chức có thể chịu trước khi hậu quả trở nên không thể chấp nhận.
- **MAO (Maximum Acceptable Outage):** thời gian ngừng hoạt động tối đa có thể chấp nhận, thường được tổ chức dùng trong phân tích tác động kinh doanh.
- **RTO:** mục tiêu thời gian khôi phục, cần nằm trong giới hạn chịu đựng đã xác định.
- **RPO:** giới hạn mất dữ liệu có thể chấp nhận.

Tên gọi và cách định nghĩa MTPD, MTD, MAO có thể khác nhau giữa các khung quản trị. Tổ chức cần thống nhất thuật ngữ và cách tính. Về nguyên tắc, RTO không nên dài hơn khoảng thời gian gián đoạn tối đa mà quy trình kinh doanh có thể chịu; đồng thời cần có khoảng đệm cho việc phát hiện, ra quyết định và xác nhận phục hồi.

Ví dụ:

| Dịch vụ | Tác động nếu gián đoạn | Yêu cầu phục hồi minh họa |
|---|---|---|
| API thanh toán | Khách hàng không thể hoàn tất giao dịch; doanh thu bị ảnh hưởng trực tiếp | RTO ngắn, RPO rất thấp; cần xác minh giao dịch không bị ghi nhận trùng hoặc mất trạng thái |
| Dịch vụ xác thực | Nhiều ứng dụng không cho người dùng đăng nhập | RTO ngắn; có phương án dự phòng và kiểm soát an toàn khi chuyển đổi |
| Hệ thống báo cáo quản trị | Báo cáo chậm cập nhật nhưng giao dịch gốc vẫn được xử lý | Có thể chấp nhận RTO dài hơn; cần bảo đảm dữ liệu được tái tạo đầy đủ |
| Kho lưu trữ tài liệu nội bộ | Nhân viên khó truy cập tài liệu trong thời gian gián đoạn | RTO/RPO phụ thuộc mức quan trọng của tài liệu và phương án truy cập thay thế |

Các giá trị cụ thể phải do chủ quy trình kinh doanh, owner dịch vụ và các bên liên quan thống nhất. Bảng trên chỉ minh họa mối liên hệ giữa hậu quả và yêu cầu, không phải SLA hay tiêu chuẩn mặc định.

### Không nhầm SLO với RTO và RPO

Các mục tiêu này bổ sung cho nhau nhưng có mục đích khác nhau:

- **SLO** mô tả chất lượng dịch vụ cần duy trì trong hoạt động bình thường, ví dụ tỷ lệ request thành công hoặc độ trễ trong một cửa sổ đo.
- **RTO** mô tả thời gian mục tiêu để khôi phục sau khi xảy ra gián đoạn.
- **RPO** mô tả mức dữ liệu có thể phải tái tạo hoặc chấp nhận mất sau phục hồi.

Một dịch vụ có SLO 99,9% không tự động có RTO tương đương một con số cụ thể. SLO được đo trong một cửa sổ thời gian và phản ánh ngân sách lỗi; RTO/RPO phục vụ lập kế hoạch khôi phục từ một sự cố. Cả ba cần nhất quán với mức quan trọng và kỳ vọng của người dùng.

## 6. Quy trình thực hiện đánh giá tác động

Có thể tổ chức đánh giá theo các bước sau:

1. **Xác định phạm vi dịch vụ.** Chọn dịch vụ và phiên bản đang được đánh giá; xác định chức năng, môi trường, ranh giới và owner. Tránh gộp nhiều dịch vụ có mức ảnh hưởng khác nhau thành một hồ sơ không rõ trách nhiệm.
2. **Mô tả quy trình và kết quả cần bảo vệ.** Xác định hành trình người dùng, quy trình kinh doanh, thời hạn nghiệp vụ và đầu ra quan trọng mà dịch vụ cung cấp.
3. **Lập danh sách người dùng và phụ thuộc.** Xác định caller trực tiếp, hệ thống downstream, nhà cung cấp, dữ liệu và nền tảng dùng chung. Kiểm tra cả phụ thuộc kỹ thuật lẫn phụ thuộc tổ chức.
4. **Xây dựng kịch bản gián đoạn.** Xem xét ngừng hoàn toàn, suy giảm một phần, độ trễ cao, dữ liệu sai hoặc mất, phụ thuộc lỗi, quá tải và lỗi vùng triển khai.
5. **Đánh giá tác động theo phạm vi và thời gian.** Với mỗi kịch bản, ghi ai bị ảnh hưởng, chức năng nào không thực hiện được, hậu quả ở các mốc thời gian và khả năng dùng phương án thay thế.
6. **Xác định criticality và mục tiêu phục hồi.** Áp dụng tiêu chí phân loại đã thống nhất; đề xuất RTO, RPO, yêu cầu hỗ trợ và SLO phù hợp.
7. **Xác nhận và phê duyệt.** Owner dịch vụ, đại diện nghiệp vụ và vận hành xác nhận giả định, bằng chứng, cấp độ và các rủi ro còn lại.
8. **Cập nhật hồ sơ và rà soát lại.** Lưu kết quả, ngày đánh giá, người phê duyệt và điều kiện thay đổi cần kích hoạt lần đánh giá tiếp theo.

Luồng công việc:

~~~mermaid
flowchart TD
    A["Xác định dịch vụ và owner"] --> B["Làm rõ quy trình kinh doanh"]
    B --> C["Lập bản đồ người dùng và phụ thuộc"]
    C --> D["Xây dựng kịch bản gián đoạn"]
    D --> E["Đánh giá phạm vi, mức độ và thời gian"]
    E --> F["Phân loại criticality"]
    F --> G["Đề xuất RTO, RPO và yêu cầu vận hành"]
    G --> H{"Owner và nghiệp vụ xác nhận?"}
    H -->|"Có"| I["Cập nhật service profile"]
    H -->|"Chưa"| J["Bổ sung bằng chứng / làm rõ giả định"]
    J --> E
    I --> K["Đưa vào Operational Readiness Review"]
~~~

### Phân biệt sự kiện, giả định và bằng chứng

Kết quả đánh giá cần chỉ ra cơ sở của từng nhận định:

- **Bằng chứng:** dữ liệu đo được, kết quả kiểm thử, hợp đồng, quy trình đã được phê duyệt hoặc xác nhận từ owner.
- **Giả định:** điều chưa được kiểm chứng, ví dụ “nhà cung cấp sẽ phục hồi trong 30 phút” hoặc “đội có thể xử lý thủ công trong một giờ”.
- **Khoảng trống:** thông tin chưa có, người chịu trách nhiệm chưa rõ hoặc phương án chưa được thử.
- **Rủi ro chấp nhận:** hậu quả còn lại đã được người có thẩm quyền hiểu và chấp nhận, kèm điều kiện hoặc thời hạn.

Không được biến giả định thành sự thật trong hồ sơ. Nếu chưa biết số lượng người dùng bị ảnh hưởng, cần ghi rõ dữ liệu chưa có và giao hành động thu thập. Nếu phương án thủ công chưa từng diễn tập, không nên dùng nó làm cơ sở duy nhất để hạ mức criticality.

## 7. Ví dụ: phân tích mức quan trọng của API thanh toán

Giả sử một nền tảng thương mại điện tử chuẩn bị phát hành API thanh toán mới. API nhận yêu cầu thanh toán từ ứng dụng, gọi nhà cung cấp thanh toán, lưu trạng thái giao dịch và phát sự kiện cho dịch vụ đơn hàng.

**Mục đích và phụ thuộc:** API nằm trên hành trình hoàn tất đơn hàng. Người dùng trực tiếp là ứng dụng web và di động; người chịu tác động cuối cùng là khách hàng, đội hỗ trợ và bộ phận tài chính. Các phụ thuộc gồm dịch vụ định danh, nhà cung cấp thanh toán, database giao dịch và message broker.

**Kịch bản gián đoạn và hậu quả:**

| Kịch bản | Tác động tức thời | Tác động nếu kéo dài | Bằng chứng / câu hỏi cần xác minh |
|---|---|---|---|
| API không phản hồi | Khách hàng không hoàn tất thanh toán | Giao dịch và doanh thu bị mất hoặc trì hoãn; yêu cầu hỗ trợ tăng | Tỷ lệ giao dịch thất bại, lưu lượng cao điểm, dashboard |
| Nhà cung cấp thanh toán lỗi | Không xác nhận được trạng thái giao dịch | Có thể tồn tại giao dịch chưa rõ kết quả, phát sinh đối soát thủ công | Timeout, idempotency, truy vấn trạng thái và quy trình đối soát |
| Database giao dịch mất kết nối | Không ghi hoặc đọc được trạng thái thanh toán | Nguy cơ mất tính nhất quán giữa thanh toán và đơn hàng | Kiến trúc HA, backup, thử restore, kiểm thử failover |
| Message broker chậm | Sự kiện đơn hàng bị trễ dù giao dịch đã được xử lý | Tồn đọng tăng, các hệ thống downstream hiển thị trạng thái cũ | Queue depth, dead-letter queue, replay và cảnh báo |
| Một vùng triển khai gặp lỗi | Một phần request thất bại hoặc tăng độ trễ | Khách hàng ở vùng đó chịu ảnh hưởng kéo dài | Phân vùng lưu lượng, failover và kiểm tra dữ liệu giữa vùng |

Từ các dữ kiện này, tổ chức có thể xếp API vào nhóm quan trọng cao hoặc cấp tương đương theo taxonomy nội bộ. Tuy nhiên, cấp chính thức cần được chủ quy trình kinh doanh và owner xác nhận dựa trên quy mô giao dịch, cam kết khách hàng, thời gian chịu gián đoạn và khả năng thay thế.

Đội có thể đề xuất RTO ngắn, RPO rất thấp, giám sát tỷ lệ giao dịch thành công và cảnh báo theo luồng nghiệp vụ. Để chứng minh khả năng đáp ứng, cần thử failover database, kiểm tra hành vi khi nhà cung cấp timeout, xác minh xử lý request lặp và diễn tập đối soát. Nếu các thử nghiệm chưa được thực hiện, hồ sơ phải ghi đó là khoảng trống cần xử lý trước quyết định readiness.

### So sánh với dịch vụ báo cáo

Một dịch vụ tổng hợp báo cáo nội bộ có thể sử dụng cùng database hoặc message broker nhưng không nằm trên đường đi của giao dịch. Nếu báo cáo chậm vài giờ, nhân viên có thể tiếp tục xử lý công việc dựa trên hệ thống giao dịch gốc và chạy lại tác vụ sau khi phục hồi. Dịch vụ này có thể được phân loại thấp hơn API thanh toán, với điều kiện dữ liệu nguồn vẫn an toàn và thời hạn nghiệp vụ cho phép.

Ví dụ này cho thấy mức quan trọng không phụ thuộc đơn thuần vào công nghệ hoặc kích thước hệ thống. Nó phụ thuộc vào chức năng, người dùng, hậu quả và khả năng thay thế.

## 8. Dùng hồ sơ dịch vụ trong Operational Readiness Review

Hồ sơ dịch vụ giúp ORR hiểu mức rủi ro cần quản lý trước khi đưa dịch vụ vào production. Kết quả phân loại criticality nên ảnh hưởng trực tiếp đến chiều sâu đánh giá:

- Dịch vụ thiết yếu cần bằng chứng rõ về on-call, escalation, dự phòng, failover, backup/restore và diễn tập ứng phó.
- Dịch vụ quan trọng cao cần SLI/SLO, cảnh báo theo tác động người dùng, runbook và kế hoạch khôi phục đã được kiểm tra.
- Dịch vụ có thể chấp nhận gián đoạn dài hơn vẫn cần owner, giám sát, backup và quy trình hỗ trợ phù hợp với cam kết.

ORR cần xem xét liệu các mục tiêu đã đề xuất có khả thi hay không. Nếu hồ sơ ghi RTO 30 phút nhưng phương án restore cần ba giờ và chưa có failover, dịch vụ chưa có bằng chứng đáp ứng mục tiêu. Nếu hồ sơ đánh giá tác động thấp vì có quy trình thủ công nhưng đội chưa xác định người thực hiện hoặc chưa thử quy trình, giả định đó cần được xử lý.

Một mức criticality cao không tự động đồng nghĩa với “Not ready”. Nó cho biết mức kiểm soát và bằng chứng cần có cao hơn. Quyết định readiness phải dựa trên việc dịch vụ có đáp ứng các yêu cầu tương ứng và rủi ro còn lại có được chấp nhận đúng thẩm quyền hay không.

## 9. Mẫu nội dung cho service profile

Có thể dùng cấu trúc sau để bắt đầu hồ sơ. Các giá trị minh họa cần được thay bằng dữ liệu đã xác nhận của dịch vụ thực tế.

~~~yaml
service:
  name: payment-api
  purpose: Xử lý yêu cầu thanh toán cho đơn hàng
  owner_team: commerce-payments
  users:
    - web-store
    - mobile-store
  business_processes:
    - checkout
    - payment-confirmation
  dependencies:
    - identity-service
    - payment-provider
    - transaction-database
    - event-broker

criticality:
  tier: tier-1
  rationale: "Gián đoạn chặn hoàn tất giao dịch của khách hàng"
  impact_dimensions:
    customer: high
    financial: high
    operational: medium
    compliance: "assess-required"

disruption:
  scenarios:
    - api-unavailable
    - payment-provider-timeout
    - transaction-database-unavailable
    - event-delivery-delayed
  maximum_tolerable_disruption: "business-approved"
  recovery:
    rto: "business-approved"
    rpo: "business-approved"

operations:
  support_model: "on-call"
  slo_reference: "documented-separately"
  runbook: "documented"
  last_reviewed: "YYYY-MM-DD"
  approved_by: "service-owner-and-business-owner"
~~~

Đây là mẫu minh họa, không phải schema bắt buộc hoặc cấu hình có thể áp dụng trực tiếp. Không điền cấp độ, RTO/RPO hoặc trạng thái kiểm soát bằng giá trị giả định khi chưa có phê duyệt và bằng chứng. Tổ chức nên chuẩn hóa trường dữ liệu, giá trị enum, cách tham chiếu tài liệu và quy trình cập nhật theo hệ thống quản lý dịch vụ đang sử dụng.

## 10. Khi nào cần đánh giá lại?

Mức quan trọng và tác động có thể thay đổi dù mã nguồn không đổi. Một dịch vụ tăng số lượng khách hàng, trở thành phụ thuộc của nhiều ứng dụng hoặc bắt đầu xử lý dữ liệu nhạy cảm có thể cần cấp criticality cao hơn.

Nên đánh giá lại hồ sơ khi:

- Dịch vụ đảm nhận thêm quy trình nghiệp vụ hoặc chức năng quan trọng.
- Số lượng người dùng, lưu lượng hoặc phạm vi khu vực phục vụ thay đổi đáng kể.
- Thêm, bỏ hoặc thay đổi phụ thuộc kỹ thuật và nhà cung cấp.
- Thay đổi loại dữ liệu, yêu cầu bảo mật, hợp đồng hoặc nghĩa vụ tuân thủ.
- Phương án thay thế, RTO, RPO hoặc mục tiêu SLO thay đổi.
- Có sự cố nghiêm trọng, diễn tập thất bại hoặc phát hiện tác động lớn hơn dự kiến.
- Thay đổi đội sở hữu, mô hình trực hoặc khả năng hỗ trợ.

Hồ sơ nên có ngày đánh giá gần nhất, người xác nhận và thời điểm cần rà soát tiếp theo. Sau mỗi sự cố, so sánh tác động thực tế với kịch bản đã dự báo để điều chỉnh phân loại, mục tiêu phục hồi và kế hoạch vận hành.

## Kết luận

Xác định mức quan trọng và tác động gián đoạn bắt đầu từ việc hiểu dịch vụ hỗ trợ quy trình nào, ai sử dụng, hệ thống nào phụ thuộc và hậu quả sẽ thay đổi ra sao theo phạm vi và thời gian. Hồ sơ dịch vụ cần lưu những thông tin này cùng bằng chứng, giả định, owner và mục tiêu phục hồi để các đội có thể đưa ra quyết định nhất quán.

Khi criticality được xác định đúng, tổ chức có cơ sở ưu tiên nguồn lực, đặt SLO và RTO/RPO phù hợp, chuẩn bị cảnh báo và runbook theo mức rủi ro, đồng thời tổ chức ORR có trọng tâm. Hồ sơ phải được cập nhật khi dịch vụ và hoạt động kinh doanh thay đổi để quyết định triển khai và bàn giao luôn dựa trên bối cảnh hiện tại.

