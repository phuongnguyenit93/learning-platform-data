# Chọn kịch bản gián đoạn lớn cần có phương án duy trì dịch vụ

Không thể chuẩn bị một kế hoạch duy trì dịch vụ cho mọi sự cố có thể tưởng tượng. Một dịch vụ có thể gặp lỗi ứng dụng, mất database, gián đoạn cloud region, mất kết nối mạng, sai cấu hình, thiếu nhân sự chủ chốt hoặc sự cố tại nhà cung cấp. Mỗi kịch bản có xác suất, phạm vi ảnh hưởng, thời gian kéo dài và cách phục hồi khác nhau. Nếu chọn sai kịch bản để chuẩn bị, tổ chức có thể đầu tư nhiều vào một tình huống ít tác động nhưng bỏ qua một điểm lỗi có thể làm ngừng luồng kinh doanh cốt lõi.

**Business Continuity (BC)** là khả năng tiếp tục cung cấp các sản phẩm hoặc dịch vụ ở mức đã xác định khi xảy ra gián đoạn. **Disaster Recovery (DR)** tập trung vào khôi phục hệ thống, dữ liệu và hạ tầng sau thảm họa hoặc sự cố nghiêm trọng. Kế hoạch liên tục dịch vụ cần kết hợp góc nhìn nghiệp vụ với phụ thuộc kỹ thuật: xác định dịch vụ nào phải tiếp tục, trong điều kiện nào, trong bao lâu và bằng nguồn lực nào.

Việc chọn kịch bản cần dựa trên Business Impact Analysis (BIA), đánh giá rủi ro, bản đồ dependency, mục tiêu RTO/RPO, nghĩa vụ hợp đồng và khả năng thực tế của đội vận hành. Kết quả phải là một danh sách kịch bản được ưu tiên, có lý do, chủ sở hữu, phương án duy trì, trigger kích hoạt và bằng chứng diễn tập. Trong Operational Readiness Review (ORR), nhóm cần chứng minh những gián đoạn có tác động lớn nhất đã được nhận diện và có phương án khả thi.

## 1. Phân biệt sự cố thông thường và gián đoạn lớn

Không phải mọi alert hoặc incident đều cần kích hoạt business continuity plan. Một lỗi đơn lẻ có thể được xử lý bằng runbook vận hành thông thường. Một gián đoạn lớn thường có một hoặc nhiều đặc điểm:

- Một dịch vụ hoặc luồng nghiệp vụ quan trọng không thể đáp ứng mục tiêu tối thiểu.
- Thời gian khôi phục dự kiến vượt quá ngưỡng tổ chức chấp nhận.
- Nhiều thành phần hoặc khu vực cùng bị ảnh hưởng.
- Nguồn lực vận hành bình thường không đủ để xử lý.
- Phương án phục hồi tiêu chuẩn không khả dụng.
- Có nguy cơ mất dữ liệu, vi phạm nghĩa vụ hoặc ảnh hưởng tới an toàn.
- Cần chuyển sang địa điểm, nhà cung cấp, nền tảng hoặc quy trình thay thế.

Ví dụ, một pod bị restart và tự phục hồi trong vài phút thường là incident vận hành thông thường. Mất toàn bộ region khiến API, database và message broker không thể phục vụ trong nhiều giờ có thể là kịch bản DR. Mất quyền truy cập vào tài khoản cloud do sự cố danh tính có thể cần phương án continuity riêng ngay cả khi hạ tầng vẫn đang chạy.

Ngưỡng phân loại phải được định nghĩa theo tác động và mục tiêu dịch vụ, không chỉ dựa vào tên severity. P1 có thể kích hoạt incident command nhưng chưa chắc cần chuyển sang DR. Ngược lại, một sự cố đang được xử lý ở mức P2 có thể cần kích hoạt continuity nếu dự báo thời gian phục hồi vượt RTO.

## 2. Bắt đầu từ dịch vụ và hoạt động nghiệp vụ quan trọng

Chọn kịch bản bằng cách bắt đầu từ điều tổ chức cần duy trì, sau đó truy ngược tới hệ thống hỗ trợ. Không nên bắt đầu bằng danh sách công nghệ rồi chỉ hỏi “nếu database hỏng thì sao?”.

Với mỗi dịch vụ hoặc hoạt động nghiệp vụ, xác định:

- Người dùng, khách hàng hoặc đơn vị nội bộ phụ thuộc.
- Chức năng và giao dịch quan trọng nhất.
- Thời gian có thể chấp nhận khi chức năng không khả dụng.
- Mức dữ liệu có thể mất hoặc phải nhập lại.
- Khối lượng công việc tối thiểu cần duy trì.
- Thời điểm tải cao, batch, settlement hoặc kỳ chốt sổ.
- Quy trình thủ công hoặc kênh thay thế có thể sử dụng.
- Hậu quả nếu dịch vụ dừng trong một giờ, một ngày hoặc lâu hơn.

Một dịch vụ có nhiều chức năng với mức độ quan trọng khác nhau. Ví dụ, nền tảng thương mại điện tử có thể cần duy trì đăng nhập, xem sản phẩm và đặt hàng; báo cáo phân tích hoặc chức năng đề xuất có thể tạm ngừng. Kế hoạch continuity nên chỉ rõ mức dịch vụ tối thiểu (minimum service level) thay vì giả định mọi chức năng phải hoạt động đầy đủ.

## 3. Sử dụng Business Impact Analysis

BIA đánh giá hậu quả của việc gián đoạn hoạt động theo thời gian và giúp xác định ưu tiên phục hồi. BIA nên được thực hiện cùng business owner, service owner, vận hành, security, data owner và các nhóm liên quan.

Một BIA cơ bản xem xét:

1. Hoạt động hoặc dịch vụ nào bị gián đoạn.
2. Nhóm khách hàng và quy trình nghiệp vụ bị ảnh hưởng.
3. Tác động tài chính, pháp lý, hợp đồng, danh tiếng và an toàn.
4. Thời điểm tác động bắt đầu trở nên nghiêm trọng.
5. Thời gian tối đa có thể chấp nhận gián đoạn.
6. Dữ liệu hoặc giao dịch có thể mất và khả năng tái tạo.
7. Phụ thuộc cần phục hồi trước hoặc cùng thời điểm.
8. Nguồn lực và workaround cần thiết.

Tác động có thể thay đổi theo thời gian. Một hệ thống báo cáo có thể chấp nhận gián đoạn vài giờ nhưng không thể bỏ lỡ kỳ báo cáo cuối tháng. Một hệ thống thanh toán có thể chịu tải thấp vào ban đêm nhưng không thể dừng trong giờ cao điểm. Vì vậy, BIA cần ghi rõ cửa sổ thời gian và điều kiện kinh doanh, không chỉ một nhãn Critical/High.

### Ví dụ ma trận tác động theo thời gian

| Thời gian gián đoạn | Tác động cần xem xét |
|---|---|
| 0–30 phút | Giao dịch bị chậm, hàng đợi tăng, người dùng có thể thử lại |
| 30 phút–2 giờ | Khách hàng bắt đầu chuyển sang kênh khác, SLA hoặc SLO có thể bị đe dọa |
| 2–8 giờ | Quy trình vận hành thủ công quá tải, giao dịch tồn đọng và chi phí tăng |
| 8–24 giờ | Có thể lỡ chu kỳ kinh doanh, settlement hoặc nghĩa vụ báo cáo |
| Trên 24 giờ | Có thể phát sinh hậu quả hợp đồng, pháp lý, tài chính hoặc mất khách hàng |

Khoảng thời gian trong bảng chỉ để minh họa. Business owner phải xác định ngưỡng dựa trên hoạt động thực tế và yêu cầu đã cam kết.

## 4. Xác định RTO, RPO và mức dịch vụ tối thiểu

Các mục tiêu phục hồi là đầu vào quan trọng để đánh giá kịch bản:

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục một hoạt động hoặc dịch vụ sau gián đoạn.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu.
- **MBCO (Minimum Business Continuity Objective):** mức hoạt động tối thiểu cần duy trì trong thời gian gián đoạn.
- **MTPD/MAO (Maximum Tolerable Period of Disruption / Maximum Acceptable Outage):** khoảng thời gian gián đoạn tối đa tổ chức có thể chịu trước khi hậu quả trở nên không chấp nhận được.

RTO không nên lớn hơn MTPD. Nếu RTO bằng hoặc gần MTPD, kế hoạch có rất ít dư địa cho việc phát hiện, kích hoạt và phục hồi. Cần dành thời gian cho quyết định, chuyển đổi, xác minh và xử lý backlog.

RPO phải phù hợp với khả năng bảo vệ dữ liệu. Nếu nghiệp vụ không thể chấp nhận mất giao dịch đã xác nhận, backup hằng ngày có thể không đáp ứng; cần replication, transaction log shipping hoặc cơ chế ghi nhận khác.

| Mục tiêu | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| RTO | Bao lâu phải khôi phục? | BIA, hợp đồng, kết quả DR test |
| RPO | Có thể mất tối đa bao nhiêu dữ liệu? | Backup/replication design và restore test |
| MBCO | Chức năng tối thiểu nào phải tiếp tục? | Business process map và degraded-mode test |
| MTPD/MAO | Gián đoạn bao lâu thì không thể chấp nhận? | Business impact assessment |

Không gán một RTO/RPO chung cho mọi thành phần. Mục tiêu của dịch vụ cần được phân rã tới database, identity, network, queue, storage, DNS và các dependency thiết yếu. Nếu một dependency có RTO dài hơn dịch vụ, đó có thể là khoảng trống continuity.

## 5. Lập danh mục gián đoạn và failure scenario

Sau BIA, lập danh sách tình huống có thể làm dịch vụ không đạt MBCO hoặc vượt RTO/RPO. Nên mô tả kịch bản dưới dạng chuỗi nguyên nhân và tác động, không chỉ một nhãn chung như “cloud outage”.

Một kịch bản tốt nêu:

- Tác nhân hoặc sự kiện khởi phát.
- Thành phần và phạm vi bị ảnh hưởng.
- Failure mode và cách lỗi lan truyền.
- Chức năng nghiệp vụ bị suy giảm.
- Thời lượng hoặc điều kiện kéo dài.
- Các biện pháp phòng ngừa hiện có.
- Khả năng phát hiện và thời gian phát hiện.
- Phương án continuity hoặc workaround.
- Điều kiện kích hoạt và tiêu chí kết thúc.

Ví dụ cụ thể hơn:

> Region chính mất kết nối tới control plane và database writer trong thời gian dự kiến vượt RTO. API đặt hàng không thể ghi giao dịch mới; read replica tại region dự phòng có độ trễ 30 giây. Nhóm cần xác minh tính nhất quán, fencing writer cũ và capacity region dự phòng trước khi chuyển traffic.

Mô tả này cho thấy vấn đề cần giải quyết: không chỉ là “region outage” mà còn là trạng thái dữ liệu, quyền ghi và khả năng tiếp nhận tải.

## 6. Các nhóm kịch bản gián đoạn lớn thường gặp

Không phải tổ chức nào cũng cần chuẩn bị tất cả kịch bản dưới đây. Danh sách dùng để rà soát tính đầy đủ; cần chọn những tình huống có tác động và mức rủi ro phù hợp.

### 6.1. Mất region hoặc zone

Nguyên nhân có thể là sự cố cloud region, lỗi mạng diện rộng, mất điện, lỗi control plane hoặc sự cố tại facility.

Cần xem xét:

- Workload, database và storage có bản sao ở vùng khác không?
- DNS, routing, identity và secret có hoạt động ở vùng dự phòng không?
- Có đủ quota và capacity để tiếp nhận tải không?
- Replication lag và consistency ra sao?
- Ai có quyền promote writer và fencing vùng cũ?
- Failback được thực hiện khi nào và bằng cách nào?

### 6.2. Mất database hoặc hỏng dữ liệu

Kịch bản có thể gồm database unavailable, corruption, xóa nhầm, lỗi schema hoặc replication sai.

Cần xem xét backup độc lập, point-in-time recovery, transaction log, kiểm tra integrity, thứ tự khôi phục và khả năng replay. Nếu backup nằm cùng account hoặc region bị xâm phạm, backup có thể không còn đáng tin cậy.

### 6.3. Gián đoạn network, DNS hoặc identity

Mất DNS, certificate, identity provider, routing hoặc kết nối private network có thể làm nhiều service không truy cập được dù compute vẫn hoạt động.

Cần xem xét đường truy cập quản trị khẩn cấp, DNS TTL, certificate renewal, break-glass identity, dependency cache và cách xác minh quyền truy cập.

### 6.4. Sự cố cyber hoặc credential compromise

Ransomware, token bị lộ, quyền quản trị bị chiếm hoặc mã độc có thể khiến tổ chức phải cô lập hệ thống, thu hồi credential và phục hồi từ bản sao sạch.

Cần xem xét evidence preservation, incident command, clean recovery environment, key rotation, access revocation và điều kiện tin cậy trước khi kết nối lại.

### 6.5. Nhà cung cấp hoặc dependency trọng yếu ngừng hoạt động

Ví dụ payment gateway, SaaS identity, cloud storage, CDN, email provider hoặc dịch vụ dữ liệu ngoài.

Cần xem xét SLA/support hours của provider, workaround, fallback, queueing, data reconciliation và nguy cơ phụ thuộc một nhà cung cấp duy nhất.

### 6.6. Mất nhân sự hoặc địa điểm vận hành

Sự cố tại văn phòng, mất kết nối của đội trực, thiếu người có quyền hoặc specialist không sẵn sàng có thể làm chậm phục hồi dù hạ tầng vẫn chạy.

Cần xem xét backup roster, quyền truy cập từ xa, tài liệu runbook, phân quyền thay thế, vendor support và handover giữa các khu vực.

### 6.7. Hỏng release hoặc thay đổi cấu hình diện rộng

Một bản phát hành hoặc config sai có thể ảnh hưởng nhiều region, tenant hoặc schema. Cần có canary, dừng rollout, rollback/roll-forward, compatibility plan và khả năng đóng băng thay đổi.

### 6.8. Mất điện, facility hoặc hạ tầng vật lý

Với hệ thống tự quản lý hoặc hybrid, cần xem xét UPS, generator, cooling, connectivity, hardware replacement, spare capacity và quyền truy cập địa điểm.

### 6.9. Mất năng lực capacity hoặc storage

Traffic spike, backlog, quota cạn, disk đầy hoặc chi phí vượt giới hạn có thể làm dịch vụ ngừng hoạt động. Cần có load shedding, admission control, capacity reserve, retention và phương án tăng quota.

## 7. Phân tích nguyên nhân, failure mode và dependency

Một sự kiện có thể tạo nhiều failure mode. Ví dụ mất một region có thể kéo theo:

- API không thể kết nối database.
- Identity endpoint ở region đó không cấp token.
- Queue không thể nhận message mới.
- DNS record vẫn trỏ tới endpoint cũ.
- Monitoring đặt cùng region không gửi được alert.
- Automation DR không có quyền truy cập account dự phòng.

Do đó, cần dùng dependency map và failure mode analysis để xem cả nguyên nhân trực tiếp lẫn tác động dây chuyền.

Với mỗi thành phần, hỏi:

- Nó cung cấp chức năng gì cho dịch vụ?
- Nếu nó mất, chức năng nào bị ảnh hưởng?
- Có redundancy thực sự hay chỉ có nhiều instance trong cùng failure domain?
- Failover có tự động hay cần quyết định thủ công?
- Thành phần dự phòng có phụ thuộc cùng identity, network hoặc control plane không?
- Có thể phục hồi độc lập nếu account chính bị xâm phạm không?

Không coi hai replica trong cùng availability zone là phương án chống mất zone. Không coi backup trong cùng account là phương án chống chiếm quyền account nếu actor có thể xóa cả backup.

## 8. Chọn kịch bản theo xác suất và tác động

Không thể loại bỏ mọi rủi ro. Cần ưu tiên theo khả năng xảy ra và hậu quả, đồng thời lưu ý các kịch bản ít xảy ra nhưng có tác động rất lớn.

Một ma trận tham khảo:

| Khả năng | Tác động thấp | Tác động trung bình | Tác động cao | Tác động nghiêm trọng |
|---|---|---|---|---|
| Hiếm | Theo dõi | Theo dõi | Chuẩn bị phương án | Phân tích sâu và diễn tập |
| Có thể | Theo dõi | Giảm thiểu | Chuẩn bị và kiểm thử | Ưu tiên cao |
| Thường gặp | Kiểm soát vận hành | Ưu tiên xử lý | Ưu tiên cao | Kế hoạch bắt buộc |
| Rất thường gặp | Tự động hóa | Ưu tiên cao | Kế hoạch bắt buộc | Kế hoạch và giám sát liên tục |

Ma trận không thay thế đánh giá chuyên môn. Nếu tác động có thể gây thương tích, mất dữ liệu không thể khôi phục, vi phạm pháp lý hoặc ngừng hoạt động cốt lõi, tổ chức có thể yêu cầu phương án ngay cả khi xác suất thấp.

Nên đánh giá thêm:

- Tốc độ sự cố có thể lan rộng.
- Khả năng phát hiện trước khi tác động nghiêm trọng.
- Mức độ bất định về thời gian phục hồi.
- Sự phụ thuộc vào cùng một failure domain.
- Khả năng xảy ra đồng thời nhiều sự cố.
- Mức độ hiệu quả của kiểm soát hiện tại.

## 9. Tránh bỏ sót rủi ro do giả định sai

Các kế hoạch continuity thường thất bại vì giả định một khả năng chưa được chứng minh:

- “Region dự phòng luôn sẵn sàng” nhưng chưa kiểm tra quota hoặc credential.
- “Backup có thể restore” nhưng chưa từng thử restore dữ liệu thực.
- “DNS sẽ chuyển nhanh” nhưng TTL, resolver cache hoặc certificate chưa được kiểm tra.
- “Nhà cung cấp sẽ phản hồi ngay” nhưng hợp đồng chỉ có hỗ trợ giờ hành chính.
- “Có người biết cách chạy lệnh” nhưng người đó không nằm trong rotation.
- “Failover tự động” nhưng cả hai vùng có thể cùng trở thành writer.
- “Có thể replay queue” nhưng event retention không đủ dài.

Mỗi giả định quan trọng cần có owner và cách kiểm chứng. Nếu chưa có bằng chứng, ghi là assumption hoặc gap, không ghi như một capability đã sẵn sàng.

## 10. Đánh giá khả năng duy trì dịch vụ ở mức tối thiểu

Sau khi xác định kịch bản, cần quyết định chức năng nào tiếp tục, chức năng nào có thể tạm dừng.

Ví dụ với một nền tảng thương mại điện tử:

| Chức năng | Mức ưu tiên khi gián đoạn | Phương án có thể xem xét |
|---|---|---|
| Đăng nhập và xác thực | Cao | Identity dự phòng hoặc session policy có kiểm soát |
| Xem sản phẩm | Trung bình/cao | Cache read-only với giới hạn freshness |
| Tạo đơn hàng | Cao | Giữ luồng ghi nếu database nhất quán; nếu không, thông báo tạm ngừng rõ ràng |
| Thanh toán | Rất cao | Chỉ tiếp tục nếu trạng thái giao dịch có thể xác minh và idempotency được bảo đảm |
| Đề xuất sản phẩm | Thấp | Tắt chức năng hoặc dùng kết quả cache |
| Báo cáo nội bộ | Thấp/trung bình | Trì hoãn batch và chạy bù sau phục hồi |

MBCO phải do business owner xác nhận. Kỹ thuật không nên tự quyết định bỏ qua một chức năng mà khách hàng hoặc hợp đồng coi là thiết yếu.

## 11. Xây dựng chiến lược continuity cho từng kịch bản

Sau khi ưu tiên, xác định chiến lược phù hợp:

- **Redundancy:** duy trì thành phần dự phòng ở failure domain khác.
- **Failover:** chuyển workload hoặc traffic sang thành phần thay thế.
- **Backup and restore:** phục hồi dữ liệu/hệ thống từ bản sao.
- **Degraded operation:** tiếp tục một tập chức năng tối thiểu.
- **Manual workaround:** chuyển một phần quy trình sang thao tác thủ công có kiểm soát.
- **Alternative provider/site:** sử dụng nhà cung cấp hoặc địa điểm khác.
- **Queue and replay:** giữ công việc để xử lý lại sau khi dependency phục hồi.
- **Isolation:** cô lập thành phần bị xâm phạm hoặc gây lỗi.

Mỗi chiến lược có chi phí và giới hạn. Active-active có thể giảm thời gian failover nhưng tăng độ phức tạp consistency và vận hành. Backup/restore có thể rẻ hơn nhưng cần thời gian khôi phục dài và phải kiểm tra dữ liệu. Manual workaround có thể duy trì một phần hoạt động nhưng không phù hợp cho khối lượng lớn hoặc dữ liệu nhạy cảm.

Không chọn chiến lược chỉ dựa trên công nghệ sẵn có. So sánh chi phí triển khai, chi phí vận hành, năng lực nhân sự, RTO/RPO, rủi ro và kết quả diễn tập.

## 12. Kiểm tra RTO/RPO có khả thi với chiến lược

RTO thực tế không chỉ là thời gian chạy lệnh failover. Cần tính:

1. Thời gian phát hiện và xác nhận sự cố.
2. Thời gian quyết định kích hoạt continuity/DR.
3. Thời gian chuẩn bị hạ tầng hoặc môi trường sạch.
4. Thời gian khôi phục dữ liệu và cấu hình.
5. Thời gian chuyển traffic hoặc người dùng.
6. Thời gian kiểm tra tính toàn vẹn và business flow.
7. Thời gian xử lý backlog và giao dịch tồn đọng.

RPO thực tế cần tính độ trễ replication, thời điểm backup, transaction log cuối cùng, khả năng xác định commit và các dữ liệu nằm ngoài database chính.

Ví dụ, database có thể restore trong 45 phút nhưng DNS, certificate, secret và application warm-up cần thêm 40 phút. Nếu RTO là 60 phút, thiết kế hiện tại không đáp ứng dù thời gian restore database có vẻ tốt.

Kết quả diễn tập phải ghi thời gian thực tế, không chỉ thời gian ước tính trong tài liệu. Nếu mục tiêu không đạt, cần điều chỉnh kiến trúc, quy trình hoặc cam kết.

## 13. Kịch bản cần xử lý đồng thời hoặc theo chuỗi

Một số gián đoạn có thể xảy ra đồng thời hoặc gây ra nhau:

- Region outage đi kèm mất identity/control plane.
- Ransomware làm hỏng cả production và backup đang online.
- Provider outage làm tăng retry, khiến queue và database nội bộ quá tải.
- Mất network khiến worker không nhận heartbeat nhưng vẫn tiếp tục ghi.
- Release lỗi trong lúc một region đang ở chế độ failover.

Không nên chỉ diễn tập từng thành phần riêng nếu failure mode thực tế có tương tác. Cần chọn một số kịch bản kết hợp có tác động lớn để kiểm tra dependency và quyền điều khiển.

Tuy nhiên, không nên tạo kịch bản quá phức tạp đến mức không thể xác định mục tiêu học tập. Mỗi bài diễn tập nên có giả định, phạm vi, điều kiện dừng và tiêu chí thành công rõ ràng.

## 14. Xác định trigger kích hoạt kế hoạch

Kịch bản phải có trigger hoặc điều kiện để người vận hành biết khi nào chuyển từ incident handling thông thường sang continuity/DR.

Trigger có thể dựa trên:

- Dự báo thời gian phục hồi vượt RTO.
- Một failure domain không thể phục hồi trong thời gian cho phép.
- Dữ liệu hoặc backup có nguy cơ bị phá hủy tiếp.
- Nhiều dịch vụ quan trọng cùng mất khả năng phục vụ.
- Provider xác nhận outage diện rộng với ETA vượt ngưỡng.
- Mất quyền truy cập hoặc control plane khiến vận hành bình thường không thể tiếp tục.
- Phải chuyển sang địa điểm, region hoặc quy trình thay thế.

Không nên chỉ dùng một alert tự động để kích hoạt failover phá hủy hoặc promote writer nếu chưa có cơ chế xác nhận trạng thái. Trigger tự động có thể mở quy trình, thông báo người quyết định hoặc chạy hành động an toàn đã được phê duyệt; thao tác có nguy cơ split-brain cần guardrail riêng.

Kế hoạch cần chỉ rõ ai có quyền kích hoạt, ai được phép dừng hoặc hủy, cách thông báo và cách ghi lại quyết định.

## 15. Xác định phụ thuộc và thứ tự phục hồi

Thứ tự phục hồi cần dựa trên dependency graph. Một dịch vụ có thể không hoạt động dù application đã khởi động nếu identity, DNS, secret, database hoặc message broker chưa sẵn sàng.

Ví dụ thứ tự tham khảo:

1. Khả năng quản trị và quyền truy cập khẩn cấp.
2. Network, DNS, routing và certificate.
3. Identity, secret management và key services.
4. Storage, database và message broker.
5. Platform/runtime và service discovery.
6. Ứng dụng nền tảng và API cốt lõi.
7. Worker, integration và batch.
8. Customer-facing workflow và traffic.
9. Reconciliation, backlog và báo cáo.

Thứ tự thực tế phụ thuộc kiến trúc. Một số hệ thống cần identity trước network policy; một số nền tảng có dependency vòng. Cần ghi rõ dependency graph và kiểm thử quy trình phục hồi từ trạng thái mất hoàn toàn, không chỉ restart từng service.

## 16. Xem xét năng lực và nguồn lực cần thiết

Một kế hoạch chỉ khả thi nếu có đủ nguồn lực:

- Người có quyền quyết định và người thực hiện.
- Kỹ năng database, network, security, cloud và ứng dụng.
- Tài khoản break-glass và thiết bị truy cập.
- Hạ tầng, quota, license và capacity dự phòng.
- Backup, key, certificate và cấu hình.
- Hợp đồng vendor và kênh escalation.
- Địa điểm hoặc phương tiện làm việc thay thế.
- Runbook, contact tree và thông tin liên lạc ngoài hệ thống chính.

Nếu incident làm mất SSO hoặc email nội bộ, nhóm vẫn cần cách liên hệ và truy cập khẩn cấp. Nếu DR region dùng cùng identity provider hoặc cùng account với production, một sự cố identity có thể làm cả hai không thể quản trị.

Nguồn lực cần được kiểm tra định kỳ. Tài khoản break-glass không được thử, certificate hết hạn hoặc vendor contact lỗi thời đều làm giảm khả năng thực thi kế hoạch.

## 17. Tách kịch bản theo phạm vi và mức độ chi tiết

Không nên tạo một tài liệu khổng lồ bao gồm mọi failure mode. Có thể tổ chức theo ba tầng:

- **Scenario family:** nhóm tình huống như region outage, data corruption, cyber incident hoặc provider outage.
- **Specific scenario:** tình huống có phạm vi, trigger và mục tiêu cụ thể.
- **Runbook/playbook:** các bước thực hiện, kiểm tra, quyết định và phục hồi.

Ví dụ:

| Scenario family | Specific scenario | Playbook |
|---|---|---|
| Infrastructure | Mất primary region | Regional failover |
| Data | Database corruption | Point-in-time restore và reconciliation |
| Cyber | Credential cloud bị chiếm | Break-glass, revoke, clean recovery |
| Provider | Payment gateway outage | Queue pending transaction và provider escalation |
| Workforce | Không có primary on-call | Backup rotation và incident handover |

Mỗi kịch bản cần liên kết tới các runbook liên quan và owner. Khi playbook thay đổi, scenario register phải được cập nhật để không trỏ tới hướng dẫn lỗi thời.

## 18. Chấm điểm và ưu tiên kịch bản

Có thể dùng scoring model để so sánh các kịch bản. Một mô hình tham khảo:

| Tiêu chí | Câu hỏi |
|---|---|
| Business impact | Tác động tài chính, khách hàng, pháp lý và hoạt động lớn đến đâu? |
| Likelihood | Kịch bản có thể xảy ra với tần suất nào? |
| Recovery gap | Năng lực hiện tại có đạt RTO/RPO/MBCO không? |
| Blast radius | Có bao nhiêu service, region, tenant hoặc dependency bị ảnh hưởng? |
| Detectability | Có dễ phát hiện sớm không? |
| Dependency concentration | Có phụ thuộc một account, provider, region hoặc team duy nhất không? |
| Control effectiveness | Biện pháp hiện có đã được kiểm thử và chứng minh chưa? |
| Uncertainty | Mức độ chưa biết về trạng thái và thời gian phục hồi ra sao? |

Có thể chấm mỗi tiêu chí theo thang điểm và áp trọng số do tổ chức thống nhất. Không nên coi tổng điểm là quyết định tự động. Kịch bản có tác động pháp lý hoặc an toàn nghiêm trọng có thể cần ưu tiên dù điểm xác suất thấp.

Kết quả cần phân nhóm:

- **Must plan:** cần phương án và diễn tập trước khi production hoặc trước mốc kinh doanh quan trọng.
- **Plan next:** có owner, thời hạn và biện pháp giảm thiểu tạm thời.
- **Monitor/accept:** rủi ro được chấp nhận có thời hạn và người phê duyệt.
- **Out of scope with rationale:** loại khỏi phạm vi với lý do và điều kiện review lại.

Không để kịch bản có điểm thấp tự động biến mất khỏi risk register nếu tác động tiềm tàng rất lớn.

## 19. Ví dụ scenario register

Một danh mục kịch bản có thể được quản lý bằng bảng:

| ID | Kịch bản | Tác động chính | Mục tiêu | Ưu tiên |
|---|---|---|---|---|
| SC-01 | Mất primary region | API giao dịch ngừng ghi | RTO 60 phút, RPO 5 phút | Must plan |
| SC-02 | Database corruption | Dữ liệu đơn hàng không tin cậy | RTO 4 giờ, RPO 15 phút | Must plan |
| SC-03 | Payment provider outage | Giao dịch pending tăng | Duy trì trạng thái an toàn và đối soát | Must plan |
| SC-04 | Cloud identity compromise | Mất quyền quản trị và nguy cơ truy cập trái phép | Cô lập, khôi phục quyền tin cậy | Must plan |
| SC-05 | Reporting warehouse outage | Báo cáo nội bộ bị chậm | Khôi phục trong ngày làm việc kế tiếp | Plan next |

Các mục tiêu trong ví dụ là giả định minh họa, không phải khuyến nghị chung. Service Owner và Business Owner cần xác nhận dựa trên BIA, hợp đồng và khả năng kỹ thuật.

## 20. Diễn tập để xác minh kịch bản có thể thực hiện

Một kịch bản chỉ nằm trên giấy chưa chứng minh tổ chức có thể duy trì dịch vụ. Cần kiểm thử theo mức độ rủi ro và khả năng kiểm soát:

- **Tabletop exercise:** thảo luận vai trò, quyết định, liên lạc và trình tự.
- **Walkthrough:** đi qua từng bước runbook, kiểm tra precondition và bằng chứng.
- **Technical simulation:** mô phỏng lỗi trong môi trường test hoặc staging.
- **Game day:** tạo failure có giới hạn để kiểm tra phản ứng và khả năng phục hồi.
- **Failover/restore test:** thực hiện chuyển vùng hoặc khôi phục dữ liệu thật trong phạm vi kiểm soát.

Mỗi bài diễn tập cần có mục tiêu, phạm vi, người điều phối, điều kiện dừng, tiêu chí thành công và kế hoạch xử lý nếu test vượt giới hạn.

Không thử phá hủy production chỉ để chứng minh DR nếu chưa có phê duyệt, guardrail và phương án quay lại. Có thể dùng môi trường đại diện, traffic shadow hoặc chaos experiment có giới hạn.

## 21. Đo kết quả diễn tập và cập nhật kế hoạch

Sau diễn tập, ghi:

- Thời gian phát hiện và xác nhận.
- Thời gian quyết định kích hoạt.
- Thời gian chuyển đổi hoặc khôi phục.
- RPO thực tế và dữ liệu bị thiếu.
- Mức dịch vụ tối thiểu đạt được.
- Các dependency không sẵn sàng.
- Lệnh, quyền hoặc tài khoản không hoạt động.
- Điểm mơ hồ trong runbook.
- Thời gian bàn giao và giao tiếp.
- Kết quả so với RTO/RPO/MBCO.

Mỗi phát hiện cần owner, mức độ, thời hạn và bằng chứng đóng. Nếu test không đạt RTO, cần quyết định giảm thời gian phục hồi, thay đổi kiến trúc, điều chỉnh mục tiêu sau khi được phê duyệt hoặc chấp nhận rủi ro.

Không sửa số liệu diễn tập để làm kế hoạch trông đạt mục tiêu. Kết quả thực tế là đầu vào để cải thiện.

## 22. Quản lý thay đổi làm mất hiệu lực kịch bản

Kịch bản continuity có thể trở nên lỗi thời khi:

- Chuyển cloud provider hoặc region.
- Thêm database, queue hoặc dependency mới.
- Thay đổi identity, network hoặc secret management.
- Thay đổi RTO/RPO hoặc SLA.
- Mở rộng sang tenant, quốc gia hoặc workload mới.
- Thay đổi nhà cung cấp hoặc hợp đồng support.
- Tổ chức lại team, on-call rotation hoặc quyền truy cập.
- Thay đổi quy trình nghiệp vụ và mức dịch vụ tối thiểu.

Mỗi thay đổi quan trọng cần trigger review scenario register và runbook. Không chờ tới kỳ review hằng năm nếu dependency quan trọng vừa thay đổi.

Nên có owner cho từng kịch bản và ngày review kế tiếp. Scenario không có owner thường không được cập nhật khi hệ thống thay đổi.

## 23. Những lỗi thường gặp khi chọn kịch bản

- **Chỉ lập kế hoạch cho mất server:** bỏ qua identity, DNS, provider, dữ liệu và nhân sự.
- **Chọn theo công nghệ thay vì nghiệp vụ:** có DR cho database nhưng không biết luồng nào cần khôi phục trước.
- **Gộp mọi thứ vào một kịch bản “disaster”:** thiếu trigger, scope và hành động cụ thể.
- **Đánh giá xác suất mà bỏ qua tác động:** kịch bản hiếm nhưng nghiêm trọng không được chuẩn bị.
- **Không tính dependency chung:** hai vùng dự phòng vẫn phụ thuộc cùng identity hoặc control plane.
- **Đặt RTO/RPO không có bằng chứng:** mục tiêu không phù hợp khả năng restore thực tế.
- **Không xác định MBCO:** đội kỹ thuật không biết chức năng nào phải tiếp tục.
- **Chỉ kiểm thử backup, không restore:** không chứng minh được dữ liệu và ứng dụng có thể hoạt động.
- **Không kiểm tra capacity vùng dự phòng:** failover làm vùng nhận quá tải.
- **Bỏ qua vendor và nhân sự:** không có ai hoặc không có provider hỗ trợ khi cần.
- **Không có trigger kích hoạt:** chậm chuyển sang continuity dù RTO sắp bị vượt.
- **Không review sau thay đổi kiến trúc:** runbook trỏ tới resource hoặc quyền đã lỗi thời.

## 24. Đưa lựa chọn kịch bản vào Operational Readiness Review

ORR cần xác nhận danh mục kịch bản phản ánh rủi ro thực tế của dịch vụ, có ưu tiên và có phương án được kiểm chứng.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Business impact | Hoạt động nào quan trọng và tác động tăng theo thời gian ra sao? | BIA, process map và impact matrix |
| Objectives | RTO, RPO, MBCO và MTPD đã được thống nhất chưa? | Business approval và service objectives |
| Scenario coverage | Các failure domain lớn đã được xem xét chưa? | Scenario register và risk assessment |
| Dependencies | Có điểm lỗi chung giữa primary và recovery environment không? | Dependency map, account/region topology |
| Strategy | Mỗi kịch bản có continuity strategy khả thi không? | BCP/DR strategy và cost/capacity analysis |
| Triggers | Ai kích hoạt và theo điều kiện nào? | Activation criteria, authority matrix và contact tree |
| Recovery order | Thứ tự khôi phục dependency đã rõ chưa? | Recovery sequence và architecture diagram |
| Resources | Nhân sự, quyền, vendor và capacity có sẵn không? | On-call roster, break-glass test và provider contract |
| Evidence | Backup, restore, failover và data integrity đã được thử chưa? | Exercise report và measured RTO/RPO |
| Minimum service | Chức năng nào tiếp tục trong degraded mode? | MBCO, feature policy và business sign-off |
| Governance | Kịch bản có owner, review date và change trigger không? | Scenario register và review history |

Trước buổi review, Service Owner nên chuẩn bị BIA, dependency map, danh sách kịch bản được ưu tiên, RTO/RPO/MBCO, recovery strategy, trigger, contact tree và kết quả diễn tập gần nhất. Với kịch bản Must plan, cần có bằng chứng kỹ thuật hoặc bài diễn tập phù hợp, không chỉ một mô tả trên tài liệu.

Nếu có kịch bản tác động cao chưa được kiểm thử, ORR cần ghi nhận residual risk, biện pháp tạm thời, owner, thời hạn và người có thẩm quyền chấp nhận rủi ro. Không kết luận dịch vụ đã sẵn sàng liên tục chỉ vì có một tài liệu DR.

## 25. Checklist chọn kịch bản gián đoạn lớn

1. Đã xác định dịch vụ và hoạt động nghiệp vụ cần duy trì.
2. BIA mô tả tác động theo thời gian, khách hàng và nghĩa vụ.
3. RTO, RPO, MBCO và MTPD/MAO đã được business owner xác nhận.
4. Scenario register bao phủ các failure domain quan trọng.
5. Mỗi kịch bản có nguyên nhân, phạm vi, failure mode và hậu quả cụ thể.
6. Dependency map bao gồm identity, DNS, network, data, queue, provider và control plane.
7. Đã xem xét sự cố đồng thời và dependency dùng chung.
8. Kịch bản được ưu tiên theo impact, likelihood, recovery gap và uncertainty.
9. Mỗi kịch bản Must plan có continuity strategy và runbook.
10. Trigger, quyền kích hoạt, escalation và communication đã rõ.
11. Recovery order và minimum service level được xác định.
12. Nguồn lực, capacity, credential khẩn cấp và vendor support đã được kiểm tra.
13. RTO/RPO được đo qua restore/failover test phù hợp.
14. Có bài diễn tập và tiêu chí dừng an toàn.
15. Findings có owner, deadline và bằng chứng đóng.
16. Thay đổi kiến trúc, SLA hoặc tổ chức kích hoạt review kịch bản.
17. Residual risk có người chấp nhận và ngày xem xét lại.

Chọn đúng kịch bản gián đoạn lớn giúp tổ chức tập trung nguồn lực vào những tình huống có thể làm dịch vụ vượt giới hạn chịu đựng. Khi lựa chọn bắt đầu từ tác động nghiệp vụ, được kiểm tra qua dependency và RTO/RPO, rồi xác minh bằng diễn tập, kế hoạch liên tục dịch vụ trở thành năng lực có thể thực thi và đo lường trước khi production gặp sự cố.
