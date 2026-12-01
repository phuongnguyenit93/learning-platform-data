# Kích hoạt phương án liên tục kinh doanh hoặc khôi phục thảm họa khi cần

Một vùng cloud chính bị mất kết nối diện rộng. Các dịch vụ đăng nhập, checkout, order và notification cùng suy giảm. Nhóm ứng phó đang khôi phục một số thành phần, nhưng chưa có ước lượng đáng tin về thời điểm toàn bộ khu vực hoạt động trở lại. Một số nhân viên vẫn truy cập được hệ thống từ văn phòng dự phòng; nhà cung cấp thanh toán có thể tiếp tục xử lý một phần giao dịch qua tuyến khác; dữ liệu ở replica chưa được xác minh đầy đủ. Business Owner muốn chuyển ngay toàn bộ hoạt động sang địa điểm dự phòng. Technical Lead cảnh báo failover có thể gây mất writes hoặc tạo hai nguồn ghi. Support cần hướng dẫn khách hàng; bộ phận vận hành cần biết có thể tiếp nhận đơn thủ công hay không.

Trong tình huống này, Incident Response vẫn cần phát hiện, phân cấp, chỉ huy, điều tra và giảm thiểu sự cố. Nhưng nếu gián đoạn có nguy cơ vượt quá khả năng chịu đựng của hoạt động kinh doanh, tổ chức còn phải cân nhắc **kích hoạt Business Continuity Plan (BCP)** hoặc **Disaster Recovery (DR) plan**. Hai kế hoạch này liên quan chặt chẽ nhưng có mục tiêu khác nhau: BCP giúp duy trì các hoạt động nghiệp vụ ưu tiên trong thời gian gián đoạn; DR tập trung khôi phục công nghệ, dữ liệu và hạ tầng để đưa dịch vụ trở lại trạng thái mục tiêu.

**Kích hoạt BCP/DR là một quyết định quản trị có phạm vi và thẩm quyền rõ**, không phải phản xạ tự động mỗi khi một alert đỏ hoặc incident được gắn SEV-1. Quyết định phải dựa trên tác động thực tế, dự báo thời gian gián đoạn, mục tiêu phục hồi, mức sẵn sàng của phương án thay thế, rủi ro dữ liệu và khả năng phối hợp. Kích hoạt quá muộn khiến tổ chức vượt quá thời gian chịu đựng; kích hoạt quá sớm hoặc sai kế hoạch có thể làm gián đoạn kép, phát sinh chi phí, tạo dữ liệu phân kỳ và khiến khách hàng nhận thông tin mâu thuẫn.

Bài học thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **nhận biết khi nào cần chuyển từ ứng phó sự cố thông thường sang chế độ liên tục kinh doanh/khôi phục thảm họa, tổ chức quyền chỉ huy, kích hoạt đúng phạm vi, duy trì hoạt động ưu tiên và khôi phục có kiểm soát**.

> **Nguyên tắc:** BCP/DR được kích hoạt khi tác động hoặc dự báo gián đoạn đe dọa mục tiêu phục hồi và giới hạn chịu đựng đã được tổ chức xác định. Trước khi chuyển hoạt động hoặc dữ liệu sang phương án dự phòng, phải xác định người có thẩm quyền, phạm vi, điều kiện dữ liệu, dependency, cách xác minh và kế hoạch quay lại. **Kích hoạt kế hoạch không đồng nghĩa tự động failover mọi hệ thống.**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Incident Response, Business Continuity, Disaster Recovery và Crisis Management; hiểu cách chúng phối hợp trong một sự cố lớn.
2. Giải thích Business Impact Analysis (BIA), Maximum Tolerable Period of Disruption (MTPD), Recovery Time Objective (RTO), Recovery Point Objective (RPO) và các giới hạn của từng chỉ số.
3. Xác định các trigger để đề xuất/kích hoạt BCP hoặc DR theo mức tác động, thời gian gián đoạn, dự báo phục hồi, dependency và năng lực phương án thay thế.
4. Phân biệt quyền tuyên bố major incident, quyền kích hoạt BCP, quyền kích hoạt DR và quyền phê duyệt thao tác kỹ thuật rủi ro cao.
5. Lập bản đồ quy trình kinh doanh ưu tiên, nhân sự, địa điểm, công nghệ, dữ liệu, nhà cung cấp và các dependency thiết yếu.
6. Chọn phương án duy trì nghiệp vụ: workaround thủ công, xử lý giảm cấp, chuyển kênh, địa điểm dự phòng, cloud/region failover hoặc phục hồi từ backup.
7. Thiết kế trình tự khôi phục theo dependency và criticality, không phục hồi từng service tách rời khỏi quy trình kinh doanh.
8. Kiểm soát các rủi ro split-brain, replication lag, data loss, replay, reconciliation và failback.
9. Tổ chức truyền thông cho nhân viên, khách hàng, lãnh đạo, nhà cung cấp và cơ quan liên quan theo đúng quyền.
10. Thực hành kích hoạt và bàn giao BCP/DR qua tình huống, bài tập, runbook và checklist; đưa kết quả diễn tập vào cải tiến liên tục.

## 2. Phân biệt Incident Response, BCP, DR và Crisis Management

Các khái niệm thường được dùng thay thế nhau trong hội thoại, nhưng mục tiêu và người chịu trách nhiệm khác nhau. Một sự cố có thể đồng thời kích hoạt nhiều cơ chế; không cần đợi Incident Response kết thúc mới bắt đầu BCP hoặc DR.

| Cơ chế | Câu hỏi trung tâm | Trọng tâm | Đầu ra |
| --- | --- | --- | --- |
| **Incident Response** | Điều gì đang xảy ra, làm sao ngăn tác động và khôi phục dịch vụ? | Phát hiện, phân cấp, Incident Command, điều tra, giảm thiểu, xác minh | Incident record, actions, recovery verification, postmortem |
| **Business Continuity (BCP)** | Trong lúc hoạt động bình thường bị gián đoạn, nghiệp vụ ưu tiên tiếp tục bằng cách nào? | Con người, quy trình, địa điểm, nhà cung cấp, kênh thay thế, workaround | Hoạt động tối thiểu chấp nhận được, business service continuity |
| **Disaster Recovery (DR)** | Làm sao khôi phục hạ tầng, ứng dụng, dữ liệu và nền tảng sau gián đoạn lớn? | Backup/restore, alternate site/region, replication, rebuild, failover/failback | Công nghệ và dữ liệu được khôi phục, kiểm chứng và bàn giao |
| **Crisis Management** | Tổ chức quản lý tác động chiến lược, con người, nghĩa vụ và uy tín ra sao? | Lãnh đạo, quyết định chiến lược, pháp lý, stakeholder, truyền thông | Crisis decisions, executive direction, external commitments |

### 2.1. Một ví dụ để thấy ranh giới

Giả sử hệ thống quản lý đơn hàng ngừng hoạt động trong hai giờ:

- **Incident Response** huy động on-call, xác định lỗi database, giảm thiểu và khôi phục API.
- **BCP** cho phép bộ phận vận hành tiếp nhận yêu cầu qua một quy trình dự phòng được phê duyệt, giới hạn loại đơn và ghi nhận để đối soát sau.
- **DR** khôi phục database/ứng dụng ở môi trường dự phòng nếu môi trường chính không thể phục hồi trong mục tiêu.
- **Crisis Management** đánh giá nghĩa vụ với khách hàng/đối tác, quyết định mức ưu tiên tổ chức, điều phối lãnh đạo và thông điệp công khai nếu sự cố đủ lớn.

Các cơ chế có thể hoạt động đồng thời. BCP không phải chỉ là “dùng Excel”; DR không phải chỉ là “đổi DNS”; Crisis Management không thay thế Incident Command kỹ thuật.

### 2.2. BCP không chỉ là công nghệ

Một tổ chức có thể có hạ tầng dự phòng hoàn chỉnh nhưng không có nhân viên được đào tạo, quyền truy cập, hợp đồng nhà cung cấp, điện, mạng, thiết bị hoặc quy trình phê duyệt tại địa điểm thay thế. Khi đó DR kỹ thuật có thể thành công nhưng business process vẫn không hoạt động.

BCP cần xem xét:

- Nhân sự và người thay thế cho vai trò trọng yếu.
- Địa điểm làm việc, thiết bị, kết nối và khả năng truy cập.
- Quy trình thủ công/giảm cấp và kiểm soát lỗi.
- Nhà cung cấp, đối tác, kênh hỗ trợ và giới hạn hợp đồng.
- Dữ liệu tối thiểu cần có để tiếp tục hoạt động an toàn.
- Phương thức tiếp nhận, lưu vết, phê duyệt và đối soát công việc thủ công.
- Điều kiện chuyển về quy trình bình thường và giải quyết backlog.

### 2.3. DR không tự giải quyết continuity

Một hệ thống được khôi phục ở region B chưa chắc nghiệp vụ có thể tiếp tục: dữ liệu có thể thiếu, payment provider không cho phép xử lý từ region đó, nhân viên không có quyền truy cập, hoặc các dịch vụ downstream chưa sẵn sàng. DR cần kết thúc bằng **business validation**, không chỉ technical healthcheck.

## 3. BIA và các mục tiêu phục hồi: MTPD, RTO, RPO

### 3.1. Business Impact Analysis (BIA)

BIA xác định quy trình nào quan trọng, tác động của gián đoạn tăng theo thời gian ra sao, dependency nào cần thiết và mục tiêu phục hồi nào được chấp nhận. BIA được thực hiện trước sự cố với Business Owners, Risk/Continuity, IT, Data, Security và các bên liên quan; trong incident, IC sử dụng kết quả đã được phê duyệt và xác minh xem giả định còn đúng không.

Một BIA hữu ích ghi:

- Quy trình nghiệp vụ và dịch vụ người dùng hỗ trợ.
- Thời điểm/chu kỳ mà quy trình quan trọng nhất.
- Hậu quả theo từng khoảng gián đoạn: khách hàng, tài chính, vận hành, pháp lý, bảo mật, uy tín.
- Nhân sự, hệ thống, dữ liệu, địa điểm và nhà cung cấp cần thiết.
- Workaround có thể sử dụng, thời gian tối đa và giới hạn.
- Mục tiêu phục hồi và người có quyền chấp nhận ngoại lệ.

Không chỉ xếp hạng theo doanh thu. Một quy trình ít giao dịch nhưng liên quan an toàn, quyền truy cập hoặc nghĩa vụ bắt buộc có thể có criticality cao.

### 3.2. MTPD — Maximum Tolerable Period of Disruption

**MTPD** là khoảng thời gian tối đa mà tổ chức có thể chịu gián đoạn một hoạt động trước khi hậu quả trở nên không thể chấp nhận theo BIA. MTPD là giới hạn chịu đựng của nghiệp vụ, không phải lời hứa kỹ thuật sẽ khôi phục đúng thời điểm đó.

Ví dụ giả định:

- Login cho một số chức năng có thể chịu workaround trong 4 giờ.
- Settlement có cutoff cuối ngày và có giới hạn thời gian đối soát khác.
- Hệ thống cảnh báo an toàn có thể có MTPD rất ngắn do hậu quả nếu thông tin không đến đúng lúc.

Các con số thực tế phải do tổ chức đánh giá và phê duyệt; không lấy ví dụ trong bài làm chuẩn.

### 3.3. RTO — Recovery Time Objective

**RTO** là mục tiêu thời gian để khôi phục một dịch vụ/quy trình tới mức hoạt động được xác định sau gián đoạn. RTO phải được định nghĩa cùng phạm vi và mức chức năng: “API trả 200” chưa đủ nếu nghiệp vụ chưa hoàn tất hoặc dữ liệu chưa nhất quán.

RTO thường cần nhỏ hơn MTPD để có thời gian kiểm chứng, xử lý backlog và khôi phục năng lực bình thường. Nếu RTO bằng MTPD, tổ chức có thể không còn khoảng đệm cho các hoạt động sau khôi phục.

### 3.4. RPO — Recovery Point Objective

**RPO** là lượng dữ liệu theo thời gian mà tổ chức chấp nhận có thể mất khi phục hồi. RPO bằng 0 không tự có chỉ vì dùng synchronous replication; vẫn phải xem consistency, acknowledged writes, fencing, external side effects và quy trình xác minh.

RPO cần gắn với nguồn dữ liệu cụ thể:

- Transaction ledger.
- Order records.
- User/session data.
- Queue/event stream.
- Configuration/secret metadata.
- Audit/security evidence.

Một hệ thống có nhiều lớp dữ liệu có thể có RPO khác nhau. Không nên gán một con số RPO duy nhất cho toàn bộ nền tảng nếu các nguồn và cơ chế lưu trữ khác nhau.

### 3.5. Mối quan hệ giữa các mục tiêu

\(RTO < MTPD\)

Đây là quan hệ mục tiêu thường cần có, không phải bảo đảm rằng RTO sẽ luôn đạt. Ngoài thời gian khôi phục công nghệ, tổ chức còn cần thời gian xác minh nghiệp vụ và xử lý backlog.

Có thể mô tả tổng thời gian phục hồi thực tế như:

\(T_{restore} + T_{verify} + T_{backlog} + T_{resume}\)

Trong đó các thành phần có thể chồng lấn một phần tùy quy trình; công thức chỉ nhắc rằng “service up” không đồng nghĩa business đã trở lại bình thường.

### 3.6. Ví dụ BIA/RTO/RPO

| Quy trình | MTPD giả định | RTO mục tiêu giả định | RPO mục tiêu giả định | Mức hoạt động khi continuity |
| --- | --- | --- | --- | --- |
| Login | 4 giờ | 1 giờ | 15 phút cho session/config tùy hệ | Cho phép một phương thức đã được duyệt |
| Checkout | 2 giờ | 45 phút | 0 hoặc ngưỡng rất thấp cho trạng thái giao dịch theo policy | Hạn chế một số payment methods, không xác nhận giao dịch khi chưa có kết quả |
| Order tracking | 12 giờ | 4 giờ | 1 giờ | Read-only snapshot có ghi rõ thời điểm dữ liệu |
| Notification confirmation | 8 giờ | 2 giờ | 30 phút cho message đã nhận | Queue có kiểm soát, ưu tiên message thiết yếu |
| Settlement | Theo cutoff/hợp đồng và BIA | Theo kế hoạch nghiệp vụ | Theo sổ cái và quy định | Có thể giữ batch và đối soát bằng quy trình được duyệt |

Các giá trị đều là **minh họa**, không phải SLA/tiêu chuẩn phổ quát. RPO/RTO phải được thống nhất với Business/Data Owners và thiết kế kỹ thuật tương ứng. Nếu một quy trình cần RPO gần 0 nhưng chỉ có backup hàng ngày, đó là **khoảng cách năng lực** cần được giải quyết trước sự cố.

## 4. Khi nào nên đề xuất hoặc kích hoạt BCP/DR?

### 4.1. Không dùng một trigger đơn lẻ cho mọi tình huống

Một SEV-1 có thể được xử lý trong môi trường chính và không cần BCP/DR. Ngược lại, mất văn phòng, nhân sự, nhà cung cấp hoặc hệ thống liên lạc có thể buộc kích hoạt BCP dù phần lớn API vẫn xanh.

Các tín hiệu cần xem cùng nhau:

- Dịch vụ/quy trình nghiệp vụ trọng yếu đang không hoạt động hoặc suy giảm dưới mức tối thiểu.
- Dự báo thời gian khôi phục có khả năng vượt RTO hoặc tiến gần MTPD.
- Môi trường chính, vùng, facility hoặc nhà cung cấp không còn đáng tin cậy.
- Các workaround thông thường đã hết khả năng hoặc không an toàn.
- Mất dữ liệu/replication/backup khiến phục hồi tại chỗ không đáp ứng RPO.
- Nhân sự, địa điểm, mạng, điện hoặc quyền truy cập cần thiết không thể duy trì.
- Có yêu cầu kích hoạt theo hợp đồng, quy định, bảo hiểm hoặc chính sách nội bộ.
- Một sự kiện có khả năng kéo dài hoặc lan rộng, cần điều phối nguồn lực/communication ở cấp tổ chức.

### 4.2. Bảng trigger tham khảo

| Tín hiệu | BCP | DR | Hành động đầu tiên |
| --- | --- | --- | --- |
| Một service lỗi ngắn, có workaround trong RTO | Có thể chưa cần | Thường chưa cần | Incident Response, theo dõi và đánh giá lại |
| Dịch vụ trọng yếu dự báo vượt RTO nhưng quy trình thủ công còn khả thi | Cân nhắc/kích hoạt phạm vi quy trình | Cân nhắc nếu công nghệ cần phục hồi ở môi trường khác | Gọi Business Continuity Owner và xác định phương án |
| Mất toàn bộ region chính, không có ETA đáng tin | Có thể cần duy trì hoạt động qua kênh khác | Đề xuất DR theo plan | Xác minh target, data, authority và scope |
| Mất địa điểm làm việc/nhân sự chủ chốt | Có thể cần ngay | Có thể không cần nếu IT vẫn khỏe | Kích hoạt site/staff continuity |
| Ransomware hoặc nghi compromise môi trường chính | BCP có thể cần duy trì nghiệp vụ tách biệt | Cyber recovery/DR theo Security authority | Cô lập, bảo toàn evidence, không failover mù sang môi trường bị ảnh hưởng |
| Backup/replica không đạt RPO | BCP có thể cần kéo dài | DR có thể không an toàn cho tới khi Data Owner chốt | Xác định data-loss window và quyết định có thẩm quyền |
| Provider ngừng dịch vụ, có phương án khác đã thử | Duy trì quy trình bằng phương án thay thế | Có thể chuyển provider/region theo kế hoạch | Kiểm tra hợp đồng, capacity, data semantics |

### 4.3. Trigger dựa trên thời gian và dự báo

IC/Continuity Lead có thể theo dõi:

- Thời gian gián đoạn đã trôi qua so với RTO/MTPD.
- Ước lượng phục hồi còn lại và độ tin cậy của ước lượng.
- Thời gian cần để kích hoạt phương án thay thế (mobilization/activation lead time).
- Thời gian cần để chuyển đổi, xác minh và xử lý backlog.
- Thời điểm nghiệp vụ có cutoff hoặc deadline.
- Thời gian còn lại để quyết định trước khi phương án không còn khả thi.

Không chờ tới khi vượt MTPD mới kích hoạt nếu phương án cần nhiều giờ để chuẩn bị. Ngược lại, không kích hoạt chỉ vì đồng hồ đã gần RTO nếu evidence cho thấy phục hồi an toàn tại chỗ sắp đạt và phương án DR sẽ tạo rủi ro lớn hơn.

### 4.4. Phân biệt “đề xuất kích hoạt”, “tuyên bố kích hoạt” và “thực thi”

- **Recommend:** IC/Business/Technical lead đề xuất vì tác động và dự báo.
- **Declare/Invoke:** người có thẩm quyền tuyên bố BCP/DR theo policy, ghi thời điểm, scope và mục tiêu.
- **Mobilize:** gọi nhân sự, nhà cung cấp, địa điểm, quyền và nguồn lực.
- **Execute:** thực hiện các bước trong plan/runbook.
- **Verify:** xác nhận hoạt động nghiệp vụ/công nghệ đạt tiêu chí.
- **Stand down/exit:** chuyển khỏi chế độ continuity/DR theo quyết định có thẩm quyền, bàn giao việc còn lại.

Không gọi một kế hoạch là “đã kích hoạt” khi mới gửi tin nhắn hỏi người trực. Cũng không tự triển khai failover chỉ vì một cuộc gọi đã công bố BCP.

## 5. Quyền chỉ huy và cơ cấu phối hợp khi BCP/DR được kích hoạt

### 5.1. Một Incident Command, nhiều authority theo chuyên môn

Khi major incident kéo theo BCP/DR, cần tránh tạo hai trung tâm ra lệnh production. Incident Commander vẫn giữ điều phối ứng phó kỹ thuật và trạng thái incident trong phạm vi được giao; Business Continuity Lead tổ chức các quy trình nghiệp vụ thay thế; DR Lead điều phối khôi phục công nghệ; Crisis Management Team (CMT) xử lý quyết định chiến lược và nghĩa vụ tổ chức.

| Vai trò | Trách nhiệm | Không tự động có quyền |
| --- | --- | --- |
| **Incident Commander (IC)** | Điều phối incident, ưu tiên, scope, status, actions và escalation | Phê duyệt mọi thay đổi DB, data, legal hoặc security |
| **Business Continuity Lead** | Kích hoạt/điều phối workaround, nhân sự, địa điểm và quy trình nghiệp vụ | Tự chấp nhận rủi ro dữ liệu hoặc thay đổi production |
| **DR Lead** | Điều phối restore/failover/rebuild và kiểm tra kỹ thuật theo plan | Tự chọn source of truth hoặc chấp nhận data loss |
| **Business Process Owner** | Xác định hoạt động tối thiểu, chấp nhận quy trình thay thế theo quyền | Tự miễn nghĩa vụ compliance |
| **Data/DB Owner** | Xác nhận nguồn dữ liệu, RPO, consistency, restore/failover | Tự phát hành thông tin khách hàng |
| **Security/Privacy Lead** | Cô lập, điều tra, bảo toàn chứng cứ và kiểm soát truy cập | Bỏ qua phối hợp availability hoặc nghĩa vụ pháp lý |
| **Crisis Management Team** | Quyết định chiến lược, ưu tiên tổ chức, nghĩa vụ và stakeholder cấp cao | Thay thế thao tác kỹ thuật chuyên môn |
| **Communications Lead** | Tổ chức thông tin nội bộ/bên ngoài theo quyền | Tự đưa cam kết tài chính/pháp lý |
| **Scribe/Coordinator** | Ghi quyết định, mốc, owner, trạng thái BCP/DR và handoff | Chấp thuận thay đổi hoặc tự kích hoạt kế hoạch |

Một tổ chức nhỏ có thể để một người kiêm nhiều vai, nhưng phải ghi rõ **vai nào đang được đảm nhiệm** và quyền nào áp dụng cho quyết định cụ thể.

### 5.2. Mô hình phối hợp

~~~mermaid
flowchart TD
    CMT["Crisis Management Team<br/>chiến lược / nghĩa vụ / stakeholder"] --> IC["Incident Commander<br/>điều phối sự cố"]
    CMT --> BCL["Business Continuity Lead<br/>duy trì quy trình ưu tiên"]
    IC --> TL["Technical Lead"]
    IC --> DR["DR Lead<br/>khôi phục công nghệ"]
    IC --> COM["Communications Lead"]
    IC --> SCR["Scribe / Incident Coordinator"]
    TL --> APP["Service / Platform / Network teams"]
    DR --> DB["Database / Backup / Storage"]
    DR --> INF["Region / Cloud / Infrastructure"]
    BCL --> OPS["Business Process Owners"]
    BCL --> STAFF["Staff / Site / Vendor continuity"]
    DB --> DATA["Data Owner / Reconciliation"]
    IC -. "phối hợp quyền" .-> SEC["Security / Privacy Lead"]
    DR -. "verification" .-> VER["Technical + Business Verification"]
~~~

Sơ đồ là quan hệ phối hợp, không phải cây quyền lực thay thế tổ chức thực tế. Security/Cyber response có thể có command riêng; CMT có thể được gọi khi ảnh hưởng chiến lược vượt ngưỡng. Cần một nguồn thông tin chuẩn cho trạng thái incident, BCP và DR, với các phần hạn chế quyền riêng.

### 5.3. Ai có quyền kích hoạt?

Quyền invoke phải được quy định trước trong BCP/DR governance:

- Vai trò chính (ví dụ Duty Executive, Business Continuity Manager, Crisis Lead).
- Vai trò dự phòng khi người chính không liên lạc được.
- Ngưỡng được ủy quyền cho IC hoặc service owner.
- Cách xác minh tính hợp lệ của declaration.
- Phạm vi có thể kích hoạt: một quy trình, một địa điểm, một region, một business unit hay toàn tổ chức.
- Thời điểm hiệu lực, người chịu trách nhiệm và cách thông báo.
- Cơ chế phê duyệt khẩn, audit và review sau.

Không tự giả định IC được phép tuyên bố disaster. Nếu người có quyền vắng mặt, dùng backup/authority path được phê duyệt; không tạo quyền mới trong war room.

### 5.4. Một declaration tốt phải cụ thể

~~~text
[BCP/DR DECLARATION]
Incident ID:
Plan: BCP / IT DR / Cyber Recovery / Site Continuity
Declared at UTC:
Declared by role:
Authority/policy reference:
Affected business process/service/site/region:
Reason and evidence:
Scope activated:
Objectives and priority:
Plans/teams mobilized:
Data/security constraints:
Business workaround:
Next decision/review at UTC:
Communications owner:
Exit/stand-down authority:
~~~

Declaration ghi rõ **điều gì được kích hoạt**. Ví dụ, kích hoạt BCP cho quy trình tiếp nhận đơn tại một vùng không có nghĩa toàn bộ IT DR đã bắt đầu; kích hoạt DR database không có nghĩa toàn bộ doanh nghiệp chuyển sang địa điểm thay thế.

## 6. Chọn phương án continuity phù hợp

BCP không phải một phương án duy nhất. Có thể duy trì hoạt động qua workaround thủ công, xử lý giảm cấp, alternate channel, nhân sự/địa điểm thay thế, nhà cung cấp dự phòng hoặc kết hợp các cách này.

### 6.1. Các chiến lược phổ biến

| Chiến lược | Mô tả | Lợi ích | Hạn chế/rủi ro |
| --- | --- | --- | --- |
| **Manual workaround** | Quy trình thủ công được phê duyệt khi hệ thống không dùng được | Có thể bắt đầu nhanh, không phụ thuộc toàn bộ IT | Lỗi con người, giới hạn throughput, dữ liệu nhập lại |
| **Degraded service** | Duy trì phần chức năng tối thiểu | Giữ journey quan trọng | Cần nêu rõ chức năng bị tắt, dữ liệu và UX |
| **Alternate channel** | Chuyển sang hotline, chi nhánh, portal hoặc provider khác | Giữ tương tác khách hàng | Capacity, identity, fraud, accessibility, contract |
| **Alternate workspace/site** | Nhân viên làm việc từ địa điểm khác | Ứng phó mất facility hoặc quyền truy cập | Thiết bị, mạng, an toàn, quyền, nhân sự |
| **Cross-trained staff** | Nhân sự dự phòng tiếp nhận vai trò trọng yếu | Giảm phụ thuộc cá nhân | Cần đào tạo, quyền và xác nhận năng lực |
| **Supplier continuity** | Chuyển sang nhà cung cấp đã có thỏa thuận/đã thử | Giảm single point of failure | Capacity, dữ liệu, SLA, legal/geographic limits |
| **IT DR failover/restore** | Khôi phục công nghệ ở vùng/địa điểm khác | Khôi phục năng lực hệ thống | Data loss, split-brain, cost, target readiness |

### 6.2. Manual workaround cần kiểm soát dữ liệu

Ví dụ tiếp nhận đơn qua biểu mẫu dự phòng. Cần xác định:

- Ai được nhận và xác nhận đơn?
- Làm thế nào xác minh người dùng/ủy quyền mà không hạ thấp kiểm soát an toàn?
- Mã định danh duy nhất nào chống nhập trùng?
- Dữ liệu nào được thu thập, lưu ở đâu, ai có quyền?
- Có thông tin thanh toán nhạy cảm nào tuyệt đối không được ghi vào biểu mẫu?
- Hạn mức, thời gian xử lý và cách thông báo trạng thái ra sao?
- Ai nhập lại/đối soát khi hệ thống trở lại?
- Làm sao xử lý bản ghi trùng, thiếu, sai thứ tự hoặc hết hiệu lực?

Một workaround không được tạo thành “spreadsheet chứa toàn bộ thẻ thanh toán/credential”. Dữ liệu nhạy cảm phải tuân theo quy trình bảo mật và quyền truy cập đã được duyệt.

### 6.3. Degraded mode cần xác định mức dịch vụ tối thiểu

Ví dụ checkout tạm tắt một payment method nhưng vẫn cho phép phương thức khác. Phải ghi:

- Chức năng còn hoạt động và đối tượng được phục vụ.
- Những chức năng bị tắt và lý do.
- Tác động tới giá, tồn kho, giao dịch, refund và order status.
- Trạng thái hiển thị cho người dùng.
- Guardrails: rate limits, idempotency, fraud/security checks.
- Người có quyền chấp nhận degraded mode.
- Điều kiện và người xác nhận khôi phục chức năng đầy đủ.

Không dùng degraded mode để bỏ qua authorization, tính đúng dữ liệu hoặc nghĩa vụ bắt buộc.

### 6.4. Chọn phương án theo BIA và khả năng thực thi

Một phương án dự phòng chỉ hữu ích nếu **có thể kích hoạt trong thời gian cần thiết**. Cần xem:

- Mobilization time: gọi người/nhà cung cấp/địa điểm mất bao lâu?
- Capacity: throughput có đáp ứng phần nghiệp vụ tối thiểu không?
- Dependencies: còn phụ thuộc service/identity/network nào đang lỗi?
- Data: dữ liệu có đủ mới, đúng và truy cập được không?
- People: có người được đào tạo, thiết bị và quyền?
- Security/compliance: quy trình thay thế có được phép không?
- Exit: chuyển lại hệ thống chính và đối soát backlog bằng cách nào?

Một plan chưa diễn tập có thể chỉ là tài liệu trên giấy; IC phải ghi nhận mức tin cậy của phương án, không giả định “đã có plan” nghĩa là “chắc chắn chạy được”.



## 7. Chiến lược Disaster Recovery cho công nghệ và dữ liệu

DR strategy phải xuất phát từ RTO/RPO, BIA, kiến trúc và chi phí mà tổ chức chấp nhận. Không có một mẫu hot/warm/cold site tốt nhất cho mọi hệ thống.

### 7.1. Các mô hình môi trường dự phòng

| Mô hình | Đặc điểm | Ưu điểm | Chi phí/giới hạn |
| --- | --- | --- | --- |
| **Backup and restore** | Khôi phục từ backup vào môi trường được chuẩn bị khi cần | Chi phí duy trì thấp hơn, phù hợp hệ ít yêu cầu phục hồi tức thời | RTO dài; phụ thuộc backup integrity, restore throughput và người có kỹ năng |
| **Pilot light** | Một phần nền tảng cốt lõi luôn sẵn, phần còn lại mở rộng khi DR | Giảm thời gian dựng lại so với từ đầu | Cần automation, secrets, quota, config và dependency đã kiểm thử |
| **Warm standby** | Môi trường dự phòng chạy ở công suất thấp hoặc một phần | Có thể tăng tải nhanh hơn, có trạng thái gần sẵn sàng | Tốn chi phí, có thể lệch config/data và thiếu capacity |
| **Hot standby / active-passive** | Môi trường dự phòng gần như sẵn sàng, có replication và đường chuyển đổi | RTO thấp hơn nếu thiết kế tốt | Chi phí cao, replication/fencing/failover phức tạp |
| **Active-active** | Nhiều vùng cùng phục vụ traffic | Khả năng chịu lỗi cao nếu thiết kế đúng | Consistency, routing, conflict resolution và vận hành phức tạp |

Tên gọi có thể khác giữa nhà cung cấp và tổ chức. Điều cần quan tâm là **mức sẵn sàng thực tế, cách dữ liệu được đồng bộ, quyền ghi, dependency và kết quả diễn tập**, không chỉ tên kiến trúc.

### 7.2. Một DR site phải có đủ dependency

Môi trường dự phòng không chỉ là compute. Checklist dependency có thể gồm:

- Network, DNS, certificates, routing và firewall rules.
- Identity, secrets, key management, access control và MFA.
- Database, storage, object store, replication và backup catalogs.
- Message brokers, event streams, scheduler và dead-letter queues.
- Payment provider, fraud services, email/SMS, identity provider và SaaS.
- Observability, alerting, logging, audit và on-call communication.
- CI/CD, artifact registry, infrastructure state, configuration source.
- Licensing, quotas, support contracts và vendor escalation.
- Nhân sự, quyền truy cập, tài liệu, địa điểm và phương tiện liên lạc.

Một region dự phòng có thể hoạt động nhưng không gửi được SMS OTP vì provider/credential/network policy vẫn gắn với region chính. DR design phải mô hình hóa dependency từ user journey đến hệ thống nền.

### 7.3. Không nhầm replication với backup

| Cơ chế | Giúp gì? | Không bảo vệ đầy đủ khỏi |
| --- | --- | --- |
| **Synchronous replication** | Ghi dữ liệu sang nhiều node theo semantics của hệ thống | Logical corruption, lỗi ứng dụng ghi sai, xóa nhầm lan đồng bộ |
| **Asynchronous replication** | Giữ bản sao với độ trễ có thể chấp nhận | Mất phần writes chưa replicate khi failover |
| **Snapshot** | Chụp trạng thái tại một mốc | Writes sau snapshot và một số lỗi logic đã tồn tại trước đó |
| **Backup** | Có bản phục hồi tách khỏi trạng thái vận hành | Backup lỗi, thiếu khóa, không restore được, retention không đủ |
| **Immutable/offline backup** | Giảm khả năng bị sửa/xóa cùng hệ thống production | Không đảm bảo dữ liệu đúng hoặc phục hồi nhanh nếu chưa kiểm thử |
| **Transaction/event log** | Hỗ trợ point-in-time recovery và replay | Side effects ngoài hệ thống, ordering/idempotency sai |

Replication giúp availability/continuity trong một số failure modes; backup giúp khôi phục khỏi các lỗi khác. **Một bản sao đồng bộ của dữ liệu bị mã hóa hoặc xóa nhầm cũng có thể bị hỏng theo.**

### 7.4. Cyber recovery khác với failover thông thường

Nếu nghi ransomware, compromise identity plane, cloud control plane hoặc backup credentials, không tự động chuyển sang DR region có cùng credential, network trust và management plane. Cần:

- Security Incident Lead xác định vùng có thể còn bị compromise.
- Bảo toàn evidence theo policy, tránh phá hủy log và forensic data.
- Xác định trusted recovery environment, identity roots, keys và build artifacts.
- Kiểm tra tính sạch của backup và thời điểm nhiễm.
- Khôi phục theo thứ tự đã được phê duyệt, giữ quyền truy cập tối thiểu.
- Xác minh trước khi nối lại production traffic hoặc trust relationship.

Cyber recovery có thể cần quy trình riêng và authority riêng; BCP có thể dùng workaround tách biệt trong khi môi trường công nghệ được làm sạch.

## 8. Bảo vệ dữ liệu, consistency và RPO trong DR

### 8.1. RPO phải gắn với dữ liệu nghiệp vụ

Trong một nền tảng thương mại, database có thể chứa nhiều loại dữ liệu:

| Dữ liệu | Hậu quả khi mất hoặc lệch | Cần xác minh |
| --- | --- | --- |
| Payment ledger | Sai số dư, thiếu/trùng giao dịch | Provider settlement, acknowledged writes, reconciliation |
| Orders | Đơn mất/trùng, trạng thái sai | Order IDs, inventory reservations, payment state |
| Identity/session | Người dùng bị logout hoặc quyền sai | Token/session validity, revocation, audit |
| Queue/events | Job bị bỏ hoặc chạy lặp | Message IDs, offsets, checkpoints, consumer side effects |
| Notification history | Gửi lại sai hoặc bỏ sót thông báo | Delivery IDs, expiry, deduplication |
| Audit/security logs | Mất khả năng điều tra và chứng minh | Retention, integrity, access/audit trail |
| Configuration/secrets metadata | Hệ thống không thể khởi động hoặc dùng secret sai | Versioned config, secret references, key recovery |

Một RPO đạt ở database chính không đảm bảo queue, object store và audit logs cũng đạt. BIA/DR plan cần nêu **nguồn dữ liệu nào là source of truth** và cách xử lý nếu các nguồn lệch nhau.

### 8.2. Acknowledged write và dữ liệu đang in-flight

Trước khi promote replica hoặc restore:

- Xác định transaction đã được client/provider xác nhận nhưng ledger chưa commit hoặc chưa replicate.
- Xác định writes nào đã commit nhưng response bị timeout; client có thể retry.
- Kiểm tra transaction IDs/idempotency keys và trạng thái capture/authorize/refund.
- Ghi nhận mốc dữ liệu cuối cùng được xác nhận an toàn.
- Xác định cách đối chiếu side effects ngoài hệ thống: payment provider, email, inventory, shipment.
- Quyết định domain owner về phần dữ liệu có thể mất hoặc cần bù; không tự giả định RPO kỹ thuật giải quyết nghĩa vụ nghiệp vụ.

### 8.3. Data reconciliation là một phần của DR

Một quy trình khôi phục dữ liệu thường cần:

1. Xác định source of truth và mốc snapshot/replication/log.
2. Kiểm tra backup/restore integrity và quyền truy cập.
3. Đối chiếu transaction/event counts, checksums hoặc business invariants phù hợp.
4. Xác định khoảng thời gian thiếu hoặc trùng.
5. Reconcile với hệ ngoài theo quyền và quy trình nghiệp vụ.
6. Replay có giới hạn, checkpoint, dedupe/idempotency và audit.
7. Đưa các ngoại lệ vào queue riêng có owner.
8. Business/Data Owner chấp thuận mở lại các hoạt động ghi theo tiêu chí.

Không chỉ so sánh số hàng database. Hai bảng có cùng số row vẫn có thể có trạng thái thanh toán, thứ tự event hoặc số dư sai.

### 8.4. Ví dụ RPO/RTO không đạt

Giả sử BIA yêu cầu RPO 5 phút cho transaction ledger, nhưng replica lag hiện 18 phút và backup gần nhất 30 phút. DR team không được tuyên bố “đạt RPO” chỉ vì có thể khởi động database ở vùng đích. Cần trình bày:

- RPO thực tế đang có căn cứ nào và giới hạn đo?
- Mốc writes có thể bị thiếu?
- Có transaction log hoặc provider records để phục hồi không?
- Ai chấp nhận phần data loss nếu không thể đạt mục tiêu?
- Có thể duy trì nghiệp vụ ở chế độ hạn chế trong khi đối soát?
- Khi nào mới cho phép ghi mới ở source/target?

Nếu không đạt RPO, đó là **rủi ro và quyết định nghiệp vụ cần escalation**, không phải con số có thể che bằng cách đổi nhãn trạng thái.

## 9. Quy trình kích hoạt BCP/DR từ tín hiệu đến declaration

### 9.1. Sáu bước ra quyết định

1. **Assess:** Incident Command xác nhận impact, dịch vụ/quy trình bị ảnh hưởng, severity, phạm vi và confidence.
2. **Forecast:** Technical/DR Lead ước lượng thời gian phục hồi, khả năng tại chỗ, RTO/RPO và mức tin cậy.
3. **Compare:** Business Owner đối chiếu MTPD, workaround, deadline và hậu quả của việc chờ.
4. **Recommend:** IC, Business Continuity Lead hoặc DR Lead đưa đề xuất với scope, options, risks và prerequisites.
5. **Invoke:** Người có thẩm quyền tuyên bố plan, phạm vi, thời điểm, mục tiêu và quyền.
6. **Mobilize/Execute:** Gọi người, nhà cung cấp, site, access và chạy từng workstream theo plan; ghi action/decision IDs.

### 9.2. Decision matrix tham khảo

| Điều kiện | Đề xuất |
| --- | --- |
| Tác động trong RTO, ETA đáng tin, workaround an toàn | Tiếp tục Incident Response; theo dõi trigger BCP/DR |
| Tác động tiến gần RTO, ETA bất định, BCP workaround đã thử | Đề xuất BCP theo phạm vi quy trình bị ảnh hưởng |
| Dự báo vượt RTO, có nguy cơ chạm MTPD, DR target đạt điều kiện | Đề xuất DR; cần domain approvals trước failover/restore |
| Facility/staff/vendor không thể vận hành | Kích hoạt phần BCP tương ứng dù công nghệ có thể còn khỏe |
| Ransomware/compromise nghiêm trọng | Kích hoạt cyber recovery và BCP an toàn; không failover sang vùng chưa tin cậy |
| RPO có nguy cơ không đạt | Escalate Data/Business authority; containment, reconciliation và quyết định chấp nhận rủi ro |
| Phương án thay thế chưa được diễn tập/không có dependency | Không giả định có thể thực hiện; xác minh tính khả thi và lựa chọn khác |

Matrix này hỗ trợ thảo luận; ngưỡng thật phải lấy từ BIA/BCP/DR policy và quyền của tổ chức.

### 9.3. Thông tin tối thiểu trước khi invoke

- Incident ID và tình trạng hiện tại.
- Quy trình nghiệp vụ, dịch vụ, site/region/nhà cung cấp bị ảnh hưởng.
- Bằng chứng và khoảng thời gian UTC; điều đã xác minh/điều chưa biết.
- RTO/MTPD/RPO liên quan và thời gian đã trôi qua.
- Dự báo phục hồi, độ tin cậy và dependency.
- Workaround/alternate site/DR option khả thi.
- Rủi ro dữ liệu, security, legal, customer và operational.
- Người đề xuất, người có quyền declare, scope và mục tiêu.
- Người mobilize, nguồn lực, kênh chỉ huy và mốc review.
- Điều kiện exit/stand-down và người có quyền.

Nếu thông tin chưa đủ, ghi UNKNOWN và người chịu trách nhiệm bổ sung; không bịa ETA hoặc ngưỡng để hoàn tất mẫu.

### 9.4. Kích hoạt từng phần

Có thể kích hoạt BCP cho một quy trình hoặc một vùng, DR cho một nhóm công nghệ, hoặc crisis coordination ở cấp tổ chức. Kích hoạt theo phạm vi giúp tránh chuyển toàn bộ hoạt động không cần thiết.

Ví dụ:
- BCP cho bộ phận Support để xử lý các yêu cầu khách hàng đang tồn.
- DR cho Identity/Session nếu vùng chính không thể phục hồi trong RTO.
- Giữ Checkout ở môi trường chính nếu dữ liệu và provider vẫn an toàn.
- Kích hoạt Crisis Management nếu ảnh hưởng vượt business unit, có nghĩa vụ bên ngoài hoặc cần quyết định cấp lãnh đạo.

Mỗi declaration phải chỉ rõ **phần nào đang được vận hành theo plan nào**; không dùng một nhãn “DR ACTIVE” chung làm mất chi tiết.

## 10. Thực thi DR: trình tự kỹ thuật có kiểm soát

### 10.1. Các giai đoạn phổ biến

| Giai đoạn | Mục tiêu | Câu hỏi kiểm soát |
| --- | --- | --- |
| **Prepare** | Nhân sự, quyền, target, backup, communication và dependency sẵn sàng | Có đúng plan/version? Ai có authority? |
| **Declare** | Xác nhận DR scope và mốc hiệu lực | Ai đã invoke? Service/data nào? |
| **Isolate/Protect** | Ngăn ghi song song, bảo toàn evidence và bảo vệ dữ liệu | Primary cũ đã fenced? Security có yêu cầu cô lập? |
| **Recover infrastructure** | Dựng/kiểm tra network, compute, identity, storage, platform | Dependencies và quota có đủ? |
| **Recover data** | Restore/replicate/replay theo nguồn chuẩn | RPO, consistency, checkpoint đạt chưa? |
| **Recover applications** | Triển khai đúng version/config/secrets | Tương thích schema, endpoint và policy? |
| **Validate** | Kiểm thử kỹ thuật và nghiệp vụ | Journey, transaction, security, monitoring? |
| **Cut over** | Mở traffic/hoạt động theo scope | Có approval, staged plan, stop condition? |
| **Stabilize** | Theo dõi tải, lỗi, queue, side effects | Target capacity, SLO và backlog ổn? |
| **Handoff/stand down** | Chuyển sang vận hành bình thường có giám sát | Owner, risk, cleanup, communication rõ? |

Trình tự chính xác phụ thuộc kiến trúc. Có thể chuẩn bị infrastructure song song với data assessment, nhưng **không cho writes/traffic đi vào target trước khi write authority và consistency được xác nhận**.

### 10.2. Tránh split-brain và hai nguồn ghi

Khi chuyển từ primary sang target, phải xác định rõ:

- Primary cũ đã dừng nhận writes hoặc bị fencing theo cơ chế đáng tin?
- Target được promote có quyền ghi duy nhất chưa?
- DNS, load balancer, clients, connection pools và background workers có tiếp tục gọi endpoint cũ?
- Queue consumers có chạy ở cả hai vùng và tạo side effects trùng?
- Các job định kỳ/scheduler có được khóa hoặc điều phối?
- Audit log cho thấy node nào nhận writes ở từng mốc?
- Có cách dừng và phục hồi nếu target không ổn?

**Không dựa vào việc “đã đổi DNS” để kết luận không còn writer cũ.** DNS/cache/connection pools và service discovery có thể giữ kết nối cũ.

### 10.3. Thứ tự khôi phục theo dependency

Một ví dụ tổng quát (phải điều chỉnh theo kiến trúc):

1. Trusted identity, secrets, network và access controls.
2. Storage/database và nguồn dữ liệu chuẩn.
3. Message broker, queues, event streams và scheduler.
4. Core APIs và service dependencies.
5. Customer-facing journeys và integrations.
6. Monitoring, alerting, audit, support tools và notification.
7. Backlog processing, reconciliation và chức năng thứ yếu.

Một số hệ thống cần observability trước để kiểm chứng; một số cần identity/secret service trước để các bước khác hoạt động. DR plan phải chỉ ra **dependency graph và thứ tự thực tế**, không sao chép danh sách này một cách máy móc.

### 10.4. Verification trước khi mở traffic

- Infrastructure/health: node, storage, network, capacity và error.
- Data: consistency, RPO, reconciliation, write authority, backup/log.
- Security: identity, secrets, access controls, audit, isolation.
- Application: version, config, schema compatibility, dependencies.
- Business journey: login, checkout, order, refund/settlement, notification theo scope.
- Performance: traffic mix, latency, saturation, quotas và queue growth.
- Operations: on-call, dashboards, alerts, vendor support, communication.
- Recovery readiness: stop/backout, source/target status và failback plan.

Một healthcheck xanh không thay thế business validation. Không mở traffic rộng nếu các điều kiện bắt buộc chưa đạt; nếu phải phục vụ một phần, ghi rõ degraded mode và người chấp nhận.

## 11. Chuyển đổi, failback và trở lại hoạt động bình thường

### 11.1. Failover và failback là hai quyết định riêng

Failover chuyển hoạt động sang môi trường thay thế; failback chuyển về môi trường chính hoặc trạng thái mục tiêu lâu dài. Failback thường bị xem nhẹ vì đội nghĩ “sự cố đã hết”, nhưng có thể khó hơn failover:

- Dữ liệu đã phát sinh ở target trong thời gian DR.
- Primary cũ có thể stale hoặc diverged.
- Schema/config/version đã thay đổi.
- Credentials/keys đã rotate.
- Traffic, queues, schedulers và integrations có thể đang chạy ở target.
- Business workaround tạo backlog cần nhập/đối soát.

Không chuyển về chỉ vì site chính “đã online”. Phải có kế hoạch sync, fencing, consistency, cutover window, approvals, monitoring và rollback/fallback.

### 11.2. Điều kiện trước failback

| Điều kiện | Bằng chứng/owner |
| --- | --- |
| Site/region chính đủ an toàn và capacity | Infrastructure/Platform Owner |
| Primary cũ được làm sạch/patch nếu cần | Security/Platform Owner |
| Dữ liệu đã đồng bộ hoặc chênh lệch được xử lý | DB/Data Owner |
| Write authority rõ và fencing kiểm soát | DBA/Storage Owner |
| Config/secrets/certificates nhất quán | Identity/Service Owner |
| Queue/job scheduler không chạy trùng | Messaging/Operations Owner |
| Business process đã đối soát workaround | Business Process Owner |
| Cutover và backout plan được duyệt | DR Lead + approvers |
| Verification và stakeholder update đã sẵn sàng | Verification/Comms |

### 11.3. Trả về hoạt động bình thường không chỉ là DNS cutback

Cần xác nhận:
- Hệ thống mục tiêu đã nhận đúng traffic và phục vụ business journeys.
- Dữ liệu/queue/workaround được nhập và đối soát.
- Các job scheduled không chạy lặp hoặc bỏ sót.
- Các temporary access/exception đã được thu hồi.
- Alerts, monitoring, on-call và support đã về trạng thái vận hành bình thường.
- Vendor/contract/alternate site đã được thông báo kết thúc theo quy trình.
- Rủi ro còn lại, unknowns và postmortem có owner.

### 11.4. BCP stand-down và DR closure có thể khác thời điểm

Business có thể ngừng workaround khi hệ thống phục hồi một phần đủ an toàn; DR vẫn tiếp tục data reconciliation và failback. Ngược lại, DR kỹ thuật có thể hoàn tất nhưng nhân sự vẫn cần BCP để xử lý backlog/khách hàng. Ghi riêng trạng thái từng plan, người có quyền stand-down và các nhiệm vụ còn mở.

## 12. Quản lý nhân sự, nhà cung cấp và địa điểm dự phòng

### 12.1. People continuity

Một kế hoạch công nghệ không thể chạy nếu chỉ một người biết thao tác hoặc có quyền. BCP/DR cần:

- Primary/backup owners cho vai trò trọng yếu.
- Rota/on-call và cơ chế đổi ca.
- Cross-training và runbook có thể dùng trong điều kiện khẩn.
- Quyền truy cập được kiểm tra trước, cấp tạm theo policy khi cần.
- Thiết bị, network, MFA, phương thức liên lạc thay thế.
- Hướng dẫn an toàn nhân viên nếu facility bị ảnh hưởng.
- Quản lý tải công việc, nghỉ/người thay thế khi incident kéo dài.

Không phụ thuộc vào một kỹ sư duy nhất giữ knowledge/credential cá nhân. Không chia sẻ tài khoản để “nhanh hơn”; dùng access path được phê duyệt và audit.

### 12.2. Vendor continuity

Với provider/cloud/SaaS, cần xác định trước:

- Hỗ trợ khẩn cấp và escalation contacts.
- Service/region dependencies và external incident IDs.
- SLA, quota, capacity, data residency và contract limits.
- Backup provider có semantics/format/API tương thích không?
- Cách xác thực, secrets, billing và approval khi chuyển.
- Dữ liệu nào được phép chia sẻ trong incident.
- Điều kiện chuyển lại và cách đối soát.

Vendor “đang investigating” không phải bằng chứng đã có ETA hoặc root cause. Một nhà cung cấp dự phòng chỉ là phương án nếu hợp đồng, capacity và cách vận hành đã được kiểm chứng.

### 12.3. Facility/site continuity

Mất văn phòng hoặc trung tâm vận hành có thể không cần IT DR nhưng cần BCP:

- Nhân viên có thể làm từ xa/địa điểm thay thế an toàn không?
- Thiết bị và mạng có đáp ứng công việc?
- Có phương án liên lạc khi corporate identity/email bị gián đoạn?
- Quy trình giấy/thủ công có được phê duyệt và bảo vệ dữ liệu?
- Có dịch vụ nào phụ thuộc facility như điện, access badge, call center?
- Ai quyết định mở lại facility và thông báo cho nhân viên?

Không yêu cầu nhân viên tới một địa điểm thay thế nếu chưa xác nhận an toàn và khả năng tiếp cận.


## 13. Truyền thông khi BCP/DR được kích hoạt

### 13.1. Một trạng thái chuẩn, nhiều audience

Khi BCP/DR được kích hoạt, số lượng nhóm nhận thông tin tăng lên: nhân viên, lãnh đạo, khách hàng, đối tác, nhà cung cấp, cơ quan quản lý hoặc đơn vị hỗ trợ. Không phải ai cũng cần cùng một mức chi tiết. Cần một **source of truth** cho incident và plan status, cùng các bản cập nhật được điều chỉnh theo người nhận.

| Audience | Cần biết | Không nên tự động chia sẻ |
| --- | --- | --- |
| Incident/DR teams | Scope, dependency, evidence, action, approvals, data status, next checkpoint | Secret/PII ngoài need-to-know |
| Business process owners | Quy trình nào đang dùng workaround, giới hạn, backlog, owner | Raw logs và thông tin hạ tầng không cần thiết |
| Nhân viên | Cách làm việc, địa điểm/kênh thay thế, quy trình, an toàn và hướng dẫn | Tin đồn, ETA không có căn cứ |
| Customer Support | Hành trình bị ảnh hưởng, script/workaround đã duyệt, cách chuyển case | Kết luận root cause chưa xác nhận |
| Khách hàng | Chức năng nào bị ảnh hưởng, cách xử lý an toàn, cập nhật tiếp theo | Chi tiết bảo mật, nội bộ hoặc cam kết chưa duyệt |
| Lãnh đạo/CMT | Tác động, mục tiêu RTO/MTPD, quyết định cần chốt, nghĩa vụ và nguồn lực | Query/log raw không phục vụ quyết định |
| Vendor/partner | Phạm vi dependency, timestamp, request hỗ trợ, phương án phối hợp | Toàn bộ incident doc hoặc dữ liệu khách hàng không được phép |
| Regulator/insurer/legal | Thông tin theo nghĩa vụ và quy trình có thẩm quyền | Ước lượng hoặc kết luận không được xác minh |

### 13.2. Tách bốn trạng thái trong thông điệp

Một thông điệp cần phân biệt:

- **Incident status:** điều gì đang xảy ra với dịch vụ/quy trình.
- **BCP status:** quy trình nghiệp vụ nào đang vận hành theo workaround/alternate channel.
- **DR status:** công nghệ/dữ liệu đang ở giai đoạn prepare, restore, validate, cutover hay stabilize.
- **Business status:** người dùng/nhân viên có thể thực hiện nghiệp vụ nào và giới hạn gì.

Ví dụ: “DR target đã dựng xong” không có nghĩa checkout đã hoạt động; “Support đã chuyển sang quy trình thủ công” không có nghĩa data integrity đã được xác minh; “incident đang monitoring” không có nghĩa BCP có thể stand down.

### 13.3. Mẫu cập nhật nội bộ

~~~text
[CONTINUITY / RECOVERY STATUS]
Incident ID:
Updated at UTC:
Incident mode / severity:
BCP plan and scope:
DR plan and scope:
Affected journeys/processes:
Current user/business impact:
What is verified:
What remains unknown:
Workaround / alternate channel and limits:
Technical recovery stage:
Data/RPO status and reconciliation owner:
Decisions/actions in progress:
People/vendor/site constraints:
Next review / next staff or customer update:
Communications owner and approver:
~~~

### 13.4. Mẫu thông báo nhân viên

> “Từ 10:30 UTC, quy trình tiếp nhận yêu cầu đơn hàng tại khu vực bị ảnh hưởng tạm chuyển sang phương án continuity đã được phê duyệt. Nhân viên sử dụng biểu mẫu và kênh lưu trữ được chỉ định, ghi mã tham chiếu cho mỗi yêu cầu và không thu thập dữ liệu thanh toán nhạy cảm ngoài quy trình. Các yêu cầu đang chờ sẽ được đối soát khi hệ thống chính được xác minh. Quản lý ca cập nhật hướng dẫn tiếp theo qua kênh nội bộ chính thức.”

Thông điệp thực tế cần có đường dẫn và hướng dẫn đã được kiểm tra quyền truy cập; không gửi link chứa thông tin nhạy cảm vào nhóm rộng.

### 13.5. Mẫu thông báo khách hàng

> “Một số chức năng đang bị gián đoạn. Chúng tôi đang duy trì các hoạt động ưu tiên bằng phương án dự phòng và khôi phục hệ thống. Trong thời gian này, một số yêu cầu có thể được xử lý chậm hơn hoặc cần xác minh bổ sung. Vui lòng sử dụng kênh hỗ trợ chính thức để kiểm tra trạng thái; chúng tôi sẽ cập nhật khi có kết quả đã xác minh.”

Không công bố “đã chuyển sang DR site” nếu điều đó không giúp khách hàng; không hứa một thời gian khôi phục hoặc hoàn tiền khi chưa có căn cứ và phê duyệt.

### 13.6. Quản lý thông tin mâu thuẫn

Nếu DR Lead báo “database restore complete” nhưng Business Owner chưa xác nhận dữ liệu, status chung phải ghi đúng hai sự kiện: restore job hoàn tất và business validation đang chờ. Communications Lead không tự nâng status thành “dịch vụ đã phục hồi”. Nếu một workaround BCP bị dừng do dữ liệu sai, phải cập nhật ngay tới những nhân viên đang sử dụng quy trình đó, chỉ rõ bước nào dừng và hướng dẫn xử lý các case đã tạo.

## 14. Governance: giữ BCP/DR sẵn sàng trước sự cố

Một plan chỉ hữu ích nếu có owner, được cập nhật và đã thử. BCP/DR governance không nên chỉ là tài liệu được phê duyệt một lần rồi cất đi.

### 14.1. Các thành phần cần được duy trì

| Thành phần | Nội dung | Owner điển hình |
| --- | --- | --- |
| BIA | Quy trình, impact over time, MTPD, RTO/RPO, dependency | Business Continuity/Risk + Process Owners |
| BCP | Workaround, alternate site/channel, staff, supplier, controls | Business Process Owners |
| IT DR plan | Recovery architecture, backup, restore, failover, verification, failback | IT/Platform/DB/DR Owners |
| Cyber recovery plan | Trusted environment, clean restore, identity/key recovery, evidence | Security/Cyber Recovery |
| Contact/authority matrix | Invoke authority, backup, approvers, escalation | Continuity/Incident Management |
| Dependency map | Service, provider, data, people, facility and contracts | Service Catalog/Architecture Owners |
| Runbooks | Step-by-step action, preconditions, stop, verify, rollback | Technical Owners |
| Communication plan | Audience, channel, templates, approvals and correction path | Communications/Legal/Business |
| Exercise records | Scenario, expected results, gaps, owners, due dates | Continuity/DR Program Owner |

### 14.2. Những thay đổi cần cập nhật plan

- Kiến trúc service, region, storage, identity hoặc message broker.
- Provider/contract/SLA, quota, endpoint và contact.
- Nhân sự, rota, vai trò, quyền và backup owners.
- Mục tiêu RTO/RPO/MTPD hoặc business process.
- Data classification, retention, privacy và legal obligations.
- Workaround, manual form, alternate channel và khả năng đối soát.
- Backup technology, encryption keys, restore tooling và recovery automation.
- Các bài diễn tập, lỗi thật, postmortem và action items chưa hoàn tất.

Một change lớn trong production có thể làm **DR plan lỗi thời ngay lập tức** nếu nó thay đổi data schema, replication, secret, dependency hoặc traffic routing.

### 14.3. Quản lý phiên bản và tính sẵn sàng

Plan cần version, owner, ngày review, approval, nơi lưu trữ, phương án truy cập khi corporate identity/email không hoạt động và bản sao phù hợp. Không chỉ lưu mọi thứ trong một wiki phụ thuộc vào chính hệ thống đang bị sự cố. Nhưng bản sao offline/alternate access cũng phải được bảo vệ, phân quyền và cập nhật.

### 14.4. Bằng chứng plan có thể chạy

- Restore test chứng minh backup có thể phục hồi.
- DR exercise chứng minh dependency, identity, routing và application cùng hoạt động.
- BCP exercise chứng minh nhân viên hiểu workaround và kiểm soát dữ liệu.
- Contact test chứng minh người có quyền/backup thực sự liên lạc được.
- Capacity test chứng minh target có thể phục vụ workload được dự kiến.
- Reconciliation drill chứng minh cách nhập lại manual backlog và xử lý duplicate.

Không đánh dấu plan “tested” chỉ vì cuộc họp tabletop đã diễn ra. Ghi rõ **loại test, phạm vi, điều gì được thực hiện thật, giới hạn và action items**.

## 15. Diễn tập và kiểm thử BCP/DR

### 15.1. Các loại exercise

| Loại | Cách thực hiện | Có thể chứng minh | Giới hạn |
| --- | --- | --- | --- |
| **Document review** | Owner đọc lại plan, contact, dependency, version | Tài liệu có owner và cập nhật cơ bản | Không chứng minh khả năng thực thi |
| **Call tree/contact test** | Gọi người/backup theo escalation | Kênh và người liên hệ hoạt động | Không kiểm thử khôi phục công nghệ |
| **Tabletop exercise** | Nhóm thảo luận theo inject, không thay đổi production | Quyết định, authority, communication, handoff | Không chứng minh hệ thống kỹ thuật chạy |
| **Walkthrough** | Đi qua các bước runbook, xác minh quyền và resource | Các bước có thể hiểu và dependency đã biết | Có thể bỏ sót runtime constraints |
| **Component restore test** | Restore một DB/file/service trong môi trường kiểm thử | Backup/restore tooling và thời gian thành phần | Không chứng minh end-to-end BCP |
| **Technical failover test** | Chuyển traffic/dữ liệu theo scope thử nghiệm | Routing, replication, verification và backout | Có rủi ro nếu không cô lập hoặc phê duyệt |
| **Full/partial DR exercise** | Thực hiện phục hồi theo kịch bản, có business validation | Năng lực phối hợp đầu-cuối trong scope | Tốn chi phí, cần kế hoạch và giới hạn rõ |
| **Business continuity exercise** | Vận hành quy trình thủ công/alternate site | Nhân sự, form, control, reconciliation | Không thay thế test IT DR |

### 15.2. Đo kết quả exercise

Không chỉ đo “hoàn thành trong bao lâu”. Cần ghi:

- Thời gian phát hiện, declare, mobilize và bắt đầu workaround.
- RTO/RPO thực tế đạt được theo từng service/data set.
- MTPD và thời gian còn lại tại thời điểm quyết định.
- Số dependency không được nhận diện hoặc không hoạt động.
- Quyền/approval bị thiếu, contact không phản hồi, backup role không có.
- Data consistency/reconciliation và backlog completion.
- Security/privacy controls có được giữ.
- Communication có đúng scope, audience và thời điểm?
- Failback/stand-down có được kiểm thử không?
- Action items có owner, deadline và tiêu chí nghiệm thu?

Nếu test chỉ diễn tập bằng slide, không tuyên bố đã chứng minh RTO thực tế. Nếu chỉ failover một database, không tuyên bố BCP của toàn bộ nghiệp vụ đã được thử.

### 15.3. Một số inject tốt cho tabletop

- Primary cloud region mất kết nối nhưng chưa biết có mất dữ liệu không.
- Backup catalog hoạt động, nhưng encryption key service không truy cập được.
- Người có quyền declare DR đang offline.
- Provider dự phòng hoạt động nhưng quota chỉ đủ một phần tải.
- BCP manual process bắt đầu tạo yêu cầu trùng do hai nhóm cùng nhận.
- Ransomware nghi ảnh hưởng cả primary và backup management plane.
- Staff có thể truy cập hệ thống dự phòng nhưng identity provider vẫn lỗi.
- Restore hoàn tất nhưng ledger/provider reconciliation không khớp.
- Region chính trở lại khi DR target đã nhận writes.
- Customer update được soạn với claim vượt quá evidence.

## 16. Tình huống xuyên suốt: mất region chính trong giờ cao điểm

Tình huống sau **hoàn toàn giả định**, dùng để thực hành phối hợp Incident Response, BCP và DR. Các con số, mốc và điều kiện không phải tiêu chuẩn chung hoặc hướng dẫn trực tiếp cho production.

### 16.1. Bối cảnh

Ngày 01/12/2026, một nền tảng thương mại đang có lưu lượng cao. Một sự cố mạng và control-plane ảnh hưởng region chính. Login, checkout, order processing và notification suy giảm. Database primary còn trả lời một phần; replica ở region dự phòng có lag chưa rõ. Payment provider P hoạt động không ổn định; provider Q có thể nhận traffic hạn chế. Support portal phụ thuộc Identity đang lỗi.

| UTC | Sự kiện | Evidence | Giới hạn |
| --- | --- | --- | --- |
| 09:00 | Region chính mất một số control-plane/network paths | E01 | Chưa biết data plane và tất cả AZ có bị ảnh hưởng không |
| 09:03 | Login synthetic thất bại tại 3 điểm đo | E02 | Cần phân biệt identity và network |
| 09:05 | Checkout timeout tăng, payment traces sampled | E03 | Chưa đủ kết luận provider là root cause |
| 09:07 | Order queue backlog tăng | E04 | Chưa xác định message side effects |
| 09:08 | Replica lag metric báo 12 phút, ingestion có độ trễ | E05 | Chưa biết lag hiện tại chính xác |
| 09:10 | IC declare major incident theo policy giả định | D01 | Incident Response active |
| 09:12 | DR Lead ước lượng restore tại region chính có thể vượt RTO, confidence thấp | E06 | Chưa có ETA chắc chắn |
| 09:14 | Business Owner báo thời gian chịu đựng của checkout gần tới ngưỡng BIA | E07 | Cần xác nhận MTPD/alternate workflow |
| 09:15 | Support có thể dùng kênh hotline độc lập, nhưng chưa có manual order process được xác minh | E08 | BCP workaround chỉ khả thi một phần |

### 16.2. Đánh giá BIA và đề xuất kích hoạt

Giả sử BIA được phê duyệt trước đó nêu:
- Checkout có RTO mục tiêu 45 phút và MTPD 2 giờ.
- Transaction ledger có RPO rất thấp theo policy.
- Login có RTO 1 giờ cho cohort trọng yếu.
- Order tracking có thể dùng read-only snapshot trong thời gian giới hạn.
- Support hotline độc lập có thể nhận yêu cầu nhưng không được thu thập thông tin thanh toán thô.

Tại 09:15, đã có major incident; forecast cho thấy checkout có nguy cơ vượt RTO, nhưng DR target chưa xác minh replica. Business Continuity Lead đề xuất **kích hoạt BCP giới hạn cho Support/customer communication và một số hoạt động tiếp nhận không có side effect tài chính**. DR Lead đề xuất chuẩn bị DR cho vùng, nhưng chưa promote database vì RPO/fencing chưa đạt điều kiện.

Điều này cho thấy **BCP có thể được kích hoạt trước hoặc song song với DR**. Tổ chức có thể duy trì tương tác khách hàng trong lúc công nghệ được kiểm tra.

### 16.3. Cơ cấu chỉ huy

| Vai trò | Owner giả định | Nhiệm vụ |
| --- | --- | --- |
| IC | Duty Incident Commander | Incident status, priorities, command cadence |
| Business Continuity Lead | Continuity Manager | Hotline/workaround, staff instructions, business process |
| DR Lead | Platform/DR Manager | Region recovery, infrastructure and sequence |
| DB/Data Owner | Database + Payments Lead | Replica, source of truth, RPO, reconciliation |
| Business Process Owner | Checkout/Operations Manager | Mức dịch vụ tối thiểu và giới hạn workaround |
| Security Lead | Security Incident Lead | Trust boundary, access, evidence, cyber checks |
| Verification Owner | SRE + Business Verification | Login/checkout/order outcomes |
| Communications Lead | Customer/Staff Communications | Updates and approved message |
| Scribe | Incident Coordinator | Decision/plan/action/evidence log |

IC không tự tuyên bố DR nếu policy giao quyền cho Crisis/Continuity authority; IC cung cấp evidence và recommendation. Business Continuity Lead cũng không tự cho phép ghi giao dịch bằng spreadsheet ngoài kiểm soát.

### 16.4. BCP được kích hoạt trước cho một phần hoạt động

Declaration giả định:

~~~text
[BCP DECLARATION]
Incident: INC-20261201-401
Plan: Customer Support / Intake Continuity
Declared at UTC: 2026-12-01T09:20:00Z
Declared by role: Authorized Continuity Manager
Scope: Support hotline and status communication for affected region
Objectives:
  - Maintain safe customer contact and case tracking
  - Avoid collecting raw payment credentials
  - Do not confirm payment/order outcome without source-of-truth evidence
Workaround:
  - Create unique case reference in approved continuity tool
  - Capture minimum permitted details
  - Escalate transaction status to Payments/Data Owner
Limits:
  - No manual payment capture
  - No duplicate order creation
Next review: 09:40 UTC
Stand-down authority: Business Continuity Manager with Business Owner
~~~

Đây là ví dụ, không phải một hướng dẫn thu thập dữ liệu thực tế. Workaround chỉ được dùng nếu công cụ, quyền, privacy và nhân viên đã được đào tạo.

### 16.5. DR decision vẫn chờ điều kiện dữ liệu

DR Lead trình phương án:

- P01: failover database sang replica.
- P02: restore backup/PITR.
- P03: tiếp tục phục hồi tại region chính.
- P04: duy trì BCP cho Support và degraded service trong khi đánh giá thêm.

Tại thời điểm này:
- Replica lag chưa đủ tin cậy; U01.
- Fencing primary chưa xác nhận; U02.
- Payment provider outcomes và in-flight transactions chưa đối soát; U03.
- DR target capacity chỉ được kiểm tra một phần; U04.

Vì vậy P01 chưa thể được coi là an toàn. IC tiếp tục điều phối incident, DB/Data Owner xác minh nguồn ghi và transaction state; Continuity Lead duy trì workaround đã được phê duyệt. **Không có lý do để kích hoạt DR toàn phần nếu điều kiện dữ liệu chưa đạt chỉ vì BCP đã được invoke.**

### 16.6. Khi nào DR được invoke?

Giả sử 09:45, evidence mới:
- Region chính không có khả năng phục hồi trong thời gian mục tiêu với confidence đủ cho quyết định.
- Fencing primary đã được xác minh theo cơ chế của hệ thống.
- DB/Data Owners xác định replica có khoảng thiếu dữ liệu trong giới hạn policy được phê duyệt, cùng phương án reconciliation.
- Target region capacity và dependencies đã được kiểm tra.
- Người có thẩm quyền chấp nhận kế hoạch phục hồi và rủi ro còn lại.

Lúc này người có quyền declare DR có thể kích hoạt scope cụ thể. DR Lead điều phối các bước theo runbook; IC điều phối incident; Business Continuity Lead tiếp tục BCP cho các hoạt động chưa thể trở lại.

### 16.7. Verify trước cutover

| Kiểm tra | Owner | Bằng chứng cần có |
| --- | --- | --- |
| Fencing/write authority | DB Owner | Audit/leader state; không còn writer cũ |
| Data recovery/RPO | Data Owner | Reconciliation, lag/position, gap và chấp thuận |
| Network/identity/secrets | Platform/Security | Connectivity, access, certs, trusted identity |
| Application compatibility | Service Owners | Version/config/schema/dependencies |
| Capacity/quota | DR/Platform Lead | Target headroom, provider limits |
| User journey | Verification Owner | Login, checkout, order, notification theo scope |
| Business workaround reconciliation | Business Process Owner | Case IDs, duplicate checks, backlog owner |
| Communication | Comms Lead | Message approved and next update |

Cutover chỉ thực hiện sau decision/approval phù hợp; có scope, stop conditions và người xác minh. Nếu một điều kiện bắt buộc không đạt, giữ BCP/degraded mode hoặc đề xuất phương án khác.

### 16.8. Sau cutover: BCP chưa nhất thiết stand down

Giả sử target region đã phục vụ login/checkout; order backlog còn xử lý, Support còn case thủ công và Payments đang reconciliation. Khi đó:

- DR có thể chuyển từ recovery sang stabilize.
- Incident vẫn ở trạng thái monitoring/major mode theo policy.
- BCP Support tiếp tục cho tới khi quy trình thường hoạt động và backlog được nhập/đối soát.
- Communications nêu các journey đã phục hồi trong scope, những công việc còn tồn và mốc cập nhật.
- Failback về region chính là một quyết định riêng sau khi primary được làm sạch, đồng bộ và kiểm chứng.

### 16.9. Kết luận case

- BCP có thể giữ hoạt động ưu tiên trong khi DR chưa thể an toàn.
- RTO/MTPD giúp xác định thời điểm ra quyết định; RPO/data authority có thể ngăn failover vội.
- Declaration cần đúng người, scope và thời điểm.
- DR target cần đủ identity, secrets, network, data, dependencies, capacity và verification.
- Business workaround phải có data controls và reconciliation.
- DR technical success chưa đồng nghĩa BCP có thể stand down hoặc business đã phục hồi toàn bộ.

## 17. Bài tập thực hành và đáp án gợi ý

### 17.1. Bài tập A — chọn giữa BCP và DR

Một region cloud mất kết nối. Checkout thất bại, Support vẫn dùng được hotline. Database replica lag chưa rõ; backup mới nhất có thể cách 25 phút. BIA nêu checkout RTO 1 giờ, MTPD 3 giờ, ledger RPO 5 phút.

**Yêu cầu:**
1. Phân biệt việc nào thuộc Incident Response, BCP, DR và Crisis Management.
2. Có thể kích hoạt BCP Support ngay không? Điều kiện nào cần kiểm tra?
3. Có đủ điều kiện DR database chưa? Vì sao?
4. Ai có quyền declare BCP/DR theo plan cần được gọi?
5. Viết status ngắn cho lãnh đạo và khách hàng, không tuyên bố recovery.

**Đáp án gợi ý:** Incident Response bắt đầu xử lý region và service. BCP Support có thể kích hoạt nếu hotline, tool, privacy và staff được xác minh; không chờ DR database. DR database chưa đủ điều kiện vì RPO 5 phút nhưng replica/backup chưa chứng minh đạt. Cần DB/Data Owner đánh giá source of truth, restore/PITR và transaction gap; người có thẩm quyền continuity/DR declare theo governance. Status nói checkout bị ảnh hưởng, Support channel hoạt động trong phạm vi đã duyệt, dữ liệu giao dịch đang được kiểm tra và mốc cập nhật tiếp.

### 17.2. Bài tập B — backup có đủ không?

Một backup job báo success lúc 02:00 UTC. Lúc 10:00 xảy ra data corruption. Không có restore test gần đây; key management service ở region chính đang lỗi; event log có thể giúp replay.

**Yêu cầu:**
- Nêu lý do không thể tuyên bố backup đã sẵn sàng.
- Liệt kê dependencies để restore.
- Xác định rủi ro nếu replay toàn bộ event log.
- Đề xuất workstream và approvers.
- Viết acceptance criteria trước khi mở ghi.

**Đáp án gợi ý:** Backup success không chứng minh integrity, key availability, restore time hoặc completeness. Cần encryption keys, backup catalog, target storage, network, identity/access, DB engine/version, PITR logs, event ordering và application compatibility. Replay có thể duplicate side effects; cần checkpoint/idempotency/transaction reconciliation. DB/Data Owner phê duyệt nguồn dữ liệu; Security quản lý key/trust; Business Owner chấp nhận data gap; Verification kiểm tra invariants và journey.

### 17.3. Bài tập C — ransomware và DR region

Security nghi primary region và backup management plane cùng bị compromise. Business muốn chuyển sang DR region ngay vì checkout đang dừng.

**Yêu cầu:**
1. Vì sao failover thông thường có thể làm tình hình tệ hơn?
2. Ai giữ quyền đánh giá trusted recovery environment?
3. BCP nào có thể duy trì trong lúc cyber recovery diễn ra?
4. Những evidence/access nào cần bảo toàn?
5. Điều kiện nào cần đạt trước khi nối lại traffic?

**Đáp án gợi ý:** DR region có thể dùng cùng credentials/control plane bị compromise; failover có thể đưa attacker theo hoặc phá evidence. Security/Cyber Recovery authority xác định clean environment, identity roots, keys, backups và containment; IC phối hợp availability, Business Continuity Lead duy trì quy trình thay thế an toàn. Preserve logs/audit theo policy; verify image/config/credentials, data integrity và access trước cutover.

### 17.4. Bài tập D — failback sau khi DR thành công

Region dự phòng phục vụ 100% traffic trong 6 giờ. Region chính vừa hoạt động trở lại. DB replica sync chưa hoàn tất, queue consumers ở cả hai vùng đang chạy.

**Yêu cầu:**
- Có nên failback ngay? Giải thích.
- Nêu các điều kiện về write authority, queue, data, capacity và security.
- Ai approve, ai execute, ai verify?
- Viết stop conditions.
- Nêu việc cần tiếp tục trong BCP/DR khi chưa failback.

**Đáp án gợi ý:** Không failback chỉ vì site chính xanh. Cần sync/reconciliation, fencing, single writer, queue consumer coordination, capacity, secrets/security và cutover/backout plan. DB/Data/Service Owners approve theo quyền; DR Lead điều phối; Action Owner thực hiện; Verification/Business xác nhận. BCP có thể vẫn duy trì Support/backlog; DR tiếp tục stabilize tại target và chuẩn bị failback.

### 17.5. Bài tập E — quyền kích hoạt không rõ

IC đề xuất DR nhưng người có quyền declare không phản hồi. MTPD còn khoảng 40 phút; DR mobilization dự kiến cần 30 phút. Deputy Continuity Manager có thể có authority theo policy nhưng chưa được xác nhận.

**Yêu cầu:**
1. Đường escalation nào cần dùng?
2. Làm sao xác minh deputy authority?
3. Những hoạt động chuẩn bị nào có thể làm trong khi chờ declaration?
4. Có được tự failover vì sắp vượt MTPD không?
5. Cần ghi gì nếu decision owner không phản hồi?

**Đáp án gợi ý:** Dùng authority/backup path đã được phê duyệt, kiểm tra policy/contact register và ghi timestamp/attempt. Có thể chuẩn bị resource, read-only checks, communication drafts và staffing trong phạm vi cho phép; không thực hiện action cần approval khi chưa có quyền. Nếu không thể liên lạc, escalation tới cấp kế tiếp theo governance; ghi cost of delay, options, unknown authority và decision deadline, không tự tạo quyền.

### 17.6. Tiêu chí tự đánh giá

Bài làm đạt khi:
- Phân biệt đúng Incident Response, BCP, DR và Crisis Management.
- Dùng BIA/MTPD/RTO/RPO có scope và giới hạn rõ.
- Nhận diện trigger dựa trên tác động và forecast, không chỉ SEV/alert.
- Có declaration authority và backup path.
- BCP workaround có kiểm soát dữ liệu, người, địa điểm, quyền và reconciliation.
- DR sequence có dependencies, data authority, fencing và verification.
- Không coi backup/replication/DNS change là bảo đảm recovery.
- Có communication theo audience và trạng thái riêng.
- Failback/stand-down là quyết định riêng, có owner và acceptance criteria.
- Exercise/postmortem tạo action items có owner và tiêu chí nghiệm thu.

## 18. Những lỗi thường gặp khi kích hoạt BCP/DR

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Kích hoạt DR chỉ vì incident gắn SEV-1 | Tốn chi phí, tạo rủi ro chuyển đổi không cần thiết | Dựa trên BIA, forecast, RTO/MTPD và plan readiness |
| Chờ vượt MTPD mới invoke | Không còn đủ thời gian mobilize/restore | Tính lead time và decision deadline |
| Cho rằng BCP chỉ là bảng tính thủ công | Bỏ qua nhân sự, quyền, facility, vendor và reconciliation | BIA và exercise end-to-end |
| Cho rằng DR chỉ là đổi DNS | Bỏ sót data, identity, secrets, queue, capacity | Dependency map và technical/business verification |
| Gộp BCP và DR thành một status | Không rõ quy trình nghiệp vụ/công nghệ nào đang chạy | Ghi riêng plan, scope, owner và exit criteria |
| Không xác minh quyền declare | Chậm hoặc tạo declaration không hợp lệ | Authority matrix, deputy, escalation path |
| Promote replica không fencing | Split-brain và data corruption | Single writer, fencing, DB authority |
| Restore backup mà chưa test | Không khôi phục được hoặc mất writes | Restore tests, PITR, key/backup validation |
| Failover sang vùng cùng trust boundary bị compromise | Attacker hoặc corruption lan sang DR | Cyber recovery, clean environment, trusted identity |
| Manual workaround không có dedupe | Tạo đơn/giao dịch trùng | Unique references, audit, reconciliation owner |
| Dùng spreadsheet thu thập dữ liệu nhạy cảm | Rò rỉ PII/payment data | Approved continuity tool, minimum data, ACL |
| Chỉ kiểm tra healthcheck | Business process vẫn không hoạt động | End-to-end journey và owner validation |
| Không quản lý provider quota | Target outage thứ cấp | Capacity/quota check và staged cutover |
| BCP stand down ngay sau cutover | Backlog/case thủ công không được xử lý | Reconciliation và business acceptance |
| Failback chỉ vì site chính online | Divergent data, queue/job chạy trùng | Separate failback decision và validation |
| Không diễn tập contact/authority | Không ai phản hồi khi thật sự cần | Call-tree exercise và backup owners |
| Chỉ tabletop nhưng tuyên bố RTO đạt | Không có bằng chứng runtime | Phân biệt loại test và scope đã thực hiện |
| Không cập nhật plan sau kiến trúc mới | Dependency/secret/quota lỗi thời | Change governance và review định kỳ |
| Thông báo “đã phục hồi hoàn toàn” quá sớm | Khách hàng dựa vào thông tin sai | Scope, confidence, approvals và correction path |

## 19. Hậu kiểm và cải tiến liên tục

### 19.1. Câu hỏi postmortem không đổ lỗi

- BIA có phản ánh đúng hành trình, nhóm khách hàng, thời điểm và dependency hiện tại?
- RTO/RPO/MTPD có thực tế so với kiến trúc và khả năng nhân sự?
- Trigger invoke có rõ, có đủ lead time và người backup?
- BCP workaround có được nhân viên biết, dùng đúng công cụ và đối soát được?
- DR target có đủ identity, secrets, network, provider, capacity và monitoring?
- Backup có restore-tested và encryption keys có sẵn khi region chính mất?
- Có split-brain/dual writer/queue consumer chạy trùng hoặc data gap không?
- Có nhầm “job complete” với “business restored” không?
- Failback/stand-down có bị bỏ qua vì áp lực kết thúc incident?
- Communications có phân biệt incident, BCP và DR status không?
- Những người có quyền có liên lạc được? Backup authority có rõ?
- Các action items từ lần diễn tập trước có thực sự hoàn tất?

Hậu kiểm đánh giá **hệ thống, kế hoạch, tooling, quyền, dependency, đào tạo và giả định**. Không quy lỗi cho người trực chỉ vì một kế hoạch không thể chạy khi plan chưa được kiểm thử hoặc authority không sẵn sàng.

### 19.2. Action items có tiêu chí nghiệm thu

| Khoảng trống | Cải tiến | Owner vai trò | Acceptance criteria |
| --- | --- | --- | --- |
| BIA thiếu journey/dependency | Cập nhật bản đồ quy trình và impact over time | Business Continuity Owner | Tabletop nhận diện được critical process và fallback |
| RTO không khả thi | Đối chiếu recovery architecture, resource và mobilization | Service/DR Owners | Exercise đo được gap và remediation |
| Backup chưa restore-test | Restore test theo data set và key dependency | Backup/Storage Owner | Có bằng chứng integrity, RPO/RTO thực tế |
| DR target thiếu quota | Capacity reservation/test và vendor escalation | Platform/Cloud Owner | DR test đạt workload scope đã duyệt |
| Authority không rõ | Cập nhật primary/deputy invoke matrix | Continuity Governance | Contact test xác nhận đúng người và quyền |
| Manual workaround thiếu kiểm soát | Bổ sung unique IDs, access, retention và reconciliation | Business Process Owner | Exercise không tạo duplicate/missing records |
| Failback chưa diễn tập | Tạo runbook và controlled exercise | DR Lead + Data Owner | Single writer và consistency được xác minh |
| Cyber recovery dùng chung trust plane | Xác định clean recovery environment và key recovery | Security/Cyber Recovery | Exercise chứng minh access boundary độc lập |
| Comms chưa phân biệt BCP/DR | Template status theo plan/audience | Communications Owner | Tabletop không đưa claim vượt evidence |
| Action sau diễn tập bị tồn | Theo dõi owner, due date, acceptance và retest | Program Owner | Không đóng action khi thiếu bằng chứng |

### 19.3. Chu kỳ cải tiến

1. Review BIA khi business process, contract hoặc customer journey thay đổi.
2. Review BCP/DR khi architecture, provider, region, identity, data hoặc staff thay đổi.
3. Kiểm tra contact/authority và quyền truy cập định kỳ.
4. Thực hiện restore tests, tabletop, component failover và business exercises phù hợp rủi ro.
5. Ghi gap, owner, deadline và tiêu chí nghiệm thu.
6. Retest các action quan trọng và cập nhật plan/version.
7. Dùng incident thật để cải thiện trigger, decision time, communication và recovery order.

## 20. Runbook mẫu và checklist kích hoạt BCP/DR

### 20.1. Runbook “BCP/DR invocation and coordination”

~~~markdown
# Major incident — BCP / DR invocation

## A. Incident and impact
- Incident ID / severity / mode / UTC:
- IC / Technical Lead / Scribe:
- Affected business processes, services, sites, regions:
- Evidence refs, scope, confidence and unknowns:
- Current workaround and limitations:

## B. BIA and objectives
- Process Owner / Business Continuity Lead:
- MTPD / RTO / RPO and scope:
- Time elapsed / estimated recovery time / confidence:
- Business deadline or external obligation:
- People, supplier, facility and data dependencies:

## C. Invoke decision
- Plan: BCP / IT DR / Cyber Recovery / Site Continuity:
- Scope activated:
- Recommend by / declare by / authority reference:
- Decision time UTC:
- Objectives and accepted residual risks:
- Required approvers:
- Mobilization owners and backup contacts:
- Next review / exit authority:

## D. BCP workstreams
| Process | Workaround | Owner | Limits/controls | Data capture | Reconciliation |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

## E. DR workstreams
- Target region/site and capacity:
- Trusted identity/secrets/network:
- Database/backup/replication state:
- Source of truth / write authority / fencing:
- RPO/data gap and approval:
- Restore/failover sequence:
- Stop/backout conditions:
- Technical and business verification:
- Cutover and failback plan:

## F. Communications
- Staff instructions and channel:
- Customer/support message and approval:
- Vendor/partner contact:
- Executive/regulatory/legal communication owner:
- Next update UTC and correction path:

## G. Stand-down and handoff
- BCP exit criteria and authority:
- DR stabilize/failback criteria:
- Backlog/manual case reconciliation:
- Residual risks, unknowns and owners:
- Incoming owner ACK / effective handoff UTC:
- Postmortem and exercise action items:
~~~

Đây là mẫu quản lý, không tự kích hoạt plan hoặc cấp quyền. Điền thông tin theo BIA/BCP/DR policy và runbook đã được tổ chức phê duyệt.

### 20.2. Checklist trước khi invoke

- **Tác động:** Quy trình/người dùng/site/region nào thực sự bị ảnh hưởng?
- **BIA:** MTPD, RTO, RPO có đúng phiên bản và đúng phạm vi?
- **Forecast:** Thời gian phục hồi còn lại và confidence có được ghi?
- **Workaround:** Có phương án BCP đã thử, an toàn, đủ người và đủ quyền?
- **DR target:** Dependency, capacity, identity, secrets, network và vendor sẵn sàng?
- **Data:** Backup/replica có integrity, RPO và source of truth rõ?
- **Authority:** Ai có quyền recommend, declare, execute, approve và stand down?
- **Scope:** Chỉ kích hoạt phần quy trình/service/site cần thiết?
- **People:** Primary/backup, rota, access và phương thức liên lạc đã sẵn?
- **Communication:** Nhân viên/khách hàng/vendor cần thông tin gì, ai duyệt?
- **Stop/exit:** Điều kiện dừng, chuyển plan, failback và stand-down?
- **Evidence:** Incident, declaration, decisions và actions có timestamp/owner?

### 20.3. Checklist trong DR execution

- Không để hai write authorities hoặc hai consumer groups chạy không kiểm soát.
- Fencing/source-of-truth được xác nhận theo cơ chế.
- Backup/restore/replication state được kiểm tra; data gap được ghi.
- Dependency identity, secret, network, provider, broker và scheduler sẵn sàng.
- Thực hiện đúng scope, sequence và approval.
- Stop conditions có người quan sát.
- Verify technical health và business journeys.
- Reconcile transaction, queue và manual workarounds.
- Cập nhật BCP/DR/incident status riêng.
- Bàn giao mọi action/unknown và owner.

### 20.4. Checklist trước stand-down/failback

- Quy trình nghiệp vụ đã đạt tiêu chí hoạt động mục tiêu?
- Service/region target đã ổn trong cửa sổ monitoring phù hợp?
- Data consistency, RPO và reconciliation được owner chấp thuận?
- Không còn dual writer, queue/job duplicate hoặc temporary routing loop?
- Primary site đã được xác minh an toàn, sạch và đủ capacity?
- Failback có decision riêng, plan, stop/backout và approvers?
- Manual backlog, case, transaction và customer commitments có owner?
- Temporary access/exception được thu hồi theo policy?
- Nhân viên, Support, vendor và khách hàng đã nhận update phù hợp?
- Residual risks, postmortem và exercise actions được bàn giao?

**Ghi nhớ:** Incident Response, BCP và DR giải quyết những phần khác nhau của cùng một gián đoạn. Incident Command điều phối sự cố; BCP duy trì các hoạt động nghiệp vụ ưu tiên; DR khôi phục công nghệ và dữ liệu; Crisis Management xử lý quyết định chiến lược và nghĩa vụ tổ chức. Kích hoạt đúng lúc cần BIA, RTO/RPO/MTPD, dự báo, phương án đã thử và người có thẩm quyền. Một DR site chỉ thực sự sẵn sàng khi có dữ liệu đáng tin, identity, secrets, network, dependency, capacity, nhân sự và khả năng kiểm chứng. Một workaround chỉ thực sự hữu ích khi có kiểm soát, audit và reconciliation. Hãy invoke đúng scope, chuyển đổi có điều kiện, xác minh cả kỹ thuật lẫn nghiệp vụ, và coi failback/stand-down là các quyết định riêng. Diễn tập và hậu kiểm biến kế hoạch từ tài liệu thành năng lực có thể sử dụng khi tổ chức cần nhất.



