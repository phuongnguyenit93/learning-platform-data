# Cửa sổ thay đổi và cách phối hợp nhiều đội

Một thay đổi triển khai có thể chỉ cần vài phút để cập nhật một service, nhưng tác động của nó thường vượt ra ngoài nhóm sở hữu service đó. API mới có thể phụ thuộc vào database migration, gateway routing, secret rotation, consumer của message queue, đội mạng, đội bảo mật hoặc đối tác bên ngoài. Nếu các nhóm thay đổi không đồng bộ, hệ thống có thể rơi vào trạng thái mà từng thành phần riêng lẻ đều đã được cập nhật nhưng toàn bộ luồng nghiệp vụ vẫn không hoạt động.

Cửa sổ thay đổi (change window) tạo khoảng thời gian được thống nhất để thực hiện thay đổi có ảnh hưởng đến môi trường. Phối hợp nhiều đội bảo đảm mọi bên liên quan hiểu phạm vi, thứ tự, trách nhiệm, điều kiện bắt đầu, cách xử lý khi có lỗi và cách xác minh sau khi hoàn tất. Một change window tốt giúp giảm xung đột và bất ngờ, đồng thời vẫn cho phép xử lý khẩn cấp qua quy trình ngoại lệ có kiểm soát.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, quản trị cửa sổ thay đổi kết nối kế hoạch release với dependency giữa các nhóm, readiness review, rollout, rollback và xác minh sau phát hành. Mục tiêu là bảo đảm thay đổi được thực hiện đúng thời điểm, đúng người, đúng thứ tự và có thể truy vết.

## 1. Change window là gì?

Change window là khoảng thời gian đã được thống nhất để thực hiện một thay đổi hoặc nhóm thay đổi trên môi trường có kiểm soát. Window có thể được xác định theo:

- Thời điểm bắt đầu và kết thúc.
- Môi trường, region, cluster hoặc hệ thống bị ảnh hưởng.
- Loại thay đổi được phép.
- Nhóm chịu trách nhiệm và người phê duyệt.
- Điều kiện readiness trước khi bắt đầu.
- Điều kiện dừng, rollback hoặc chuyển sang xử lý incident.
- Khoảng thời gian hậu kiểm sau thay đổi.

Change window không nhất thiết đồng nghĩa với downtime. Nhiều deployment có thể diễn ra trong khi dịch vụ vẫn phục vụ traffic, ví dụ rolling update hoặc canary. Window xác định khi nào nhóm được phép thực hiện thay đổi và khi nào cần phối hợp, không mặc định dịch vụ phải ngừng hoạt động.

### Phân biệt các khoảng thời gian quản trị

| Khái niệm | Ý nghĩa |
| --- | --- |
| Change window | Khoảng thời gian dành cho một thay đổi hoặc nhóm thay đổi đã được thống nhất |
| Maintenance window | Khoảng thời gian dành cho bảo trì; có thể bao gồm downtime hoặc suy giảm dịch vụ dự kiến |
| Deployment window | Khoảng thời gian thực hiện triển khai artifact/cấu hình |
| Freeze period | Khoảng thời gian hạn chế thay đổi để giảm rủi ro, thường trước/sau sự kiện quan trọng |
| Observation window | Khoảng thời gian theo dõi sau thay đổi để xác minh ổn định |
| Blackout period | Khoảng thời gian không được thực hiện một số loại thay đổi theo chính sách |

Các khoảng thời gian có thể chồng lấn nhưng không thay thế nhau. Ví dụ, một release có deployment window 30 phút, sau đó có observation window 60 phút; cả hai nằm trong một change window dài hơn. Maintenance window có thể được dùng nếu cần gián đoạn dịch vụ.

## 2. Vì sao cần cửa sổ thay đổi?

Không phải mọi thay đổi đều cần một quy trình phê duyệt nặng. Tuy nhiên, khi thay đổi có thể ảnh hưởng nhiều hệ thống hoặc nhóm, việc thống nhất thời điểm và trách nhiệm giúp:

- Tránh nhiều đội cùng thay đổi một dependency hoặc tài nguyên.
- Bảo đảm các bước phụ thuộc được thực hiện đúng thứ tự.
- Tránh triển khai trong thời điểm thiếu người trực hoặc không có người có quyền xử lý.
- Phối hợp với batch, đối soát, backup, traffic peak và hoạt động nghiệp vụ.
- Giảm xung đột với freeze, bảo trì hạ tầng hoặc release khác.
- Đảm bảo đối tác và nhóm hỗ trợ biết trước thay đổi có thể ảnh hưởng đến họ.
- Có đủ thời gian xác minh và khôi phục nếu kết quả không đạt.

Một change window cần phản ánh rủi ro và phạm vi thực tế. Một thay đổi tài liệu nội bộ có thể chỉ cần review thông thường; thay đổi gateway dùng chung, database schema hoặc certificate trên nhiều region cần phối hợp rộng hơn.

## 3. Xác định phạm vi và dependency trước khi đặt lịch

Trước khi chọn window, cần biết thay đổi chạm đến thành phần nào và thành phần nào phụ thuộc vào nó.

Ví dụ, triển khai phiên bản orders API mới có thể cần:

- Nhóm ứng dụng cập nhật service.
- Nhóm database thêm column hoặc index.
- Nhóm platform cập nhật workload policy.
- Nhóm networking cập nhật route hoặc gateway.
- Nhóm security cấp quyền workload identity.
- Nhóm data platform cập nhật consumer event.
- Nhóm support chuẩn bị hướng dẫn nếu người dùng bị ảnh hưởng.

Dependency map nên ghi:

| Thành phần/đội | Phụ thuộc hoặc thay đổi | Owner | Thứ tự/điều kiện |
| --- | --- | --- | --- |
| Database | Expand schema trước app mới | Database owner | Hoàn tất và kiểm tra trước rollout |
| Security | Cấp workload identity | Security/platform owner | Credential và policy sẵn sàng |
| Orders API | Deploy artifact mới | Service owner | Chỉ bắt đầu sau các prerequisite |
| Gateway | Cập nhật route/weight | Network owner | Phối hợp với canary |
| Event consumer | Hỗ trợ schema mới | Data owner | Tương thích trước khi producer đổi |
| Support | Chuẩn bị thông báo | Support lead | Sẵn sàng trước production window |

Không chỉ ghi tên nhóm. Cần xác định resource cụ thể, người chịu trách nhiệm, đầu vào, đầu ra và điều kiện hoàn tất của từng phần. Một dependency không có owner hoặc không có lịch xác nhận là rủi ro chưa được giải quyết.

### Phân biệt dependency cứng và mềm

- **Dependency cứng:** bước sau không thể bắt đầu nếu bước trước chưa đạt. Ví dụ, workload cần secret reference tồn tại trước khi khởi động.
- **Dependency mềm:** bước có thể diễn ra song song nhưng cần phối hợp để tránh ảnh hưởng. Ví dụ, nhóm support chuẩn bị thông báo trong khi nhóm kỹ thuật chạy staging.

Đánh dấu rõ hai loại giúp lập lịch hiệu quả và không tạo ra các khoảng chờ không cần thiết.

## 4. Lập lịch nhiều đội trên một lịch thay đổi chung

Khi nhiều nhóm chia sẻ cluster, database, gateway hoặc dịch vụ nền tảng, mỗi nhóm tự chọn thời điểm có thể gây xung đột. Một change calendar chung giúp nhìn thấy:

- Các release đã được đặt lịch.
- Maintenance và blackout period.
- Backup, restore test và batch quan trọng.
- Các thay đổi hạ tầng hoặc bảo mật.
- Freeze theo mùa vụ hoặc sự kiện kinh doanh.
- Các window cần cùng một specialist hoặc operator.
- Khoảng thời gian observation và rollback reserve.

Lịch cần hiển thị timezone rõ ràng. Nếu các nhóm ở nhiều khu vực, nên lưu timestamp chuẩn UTC và hiển thị thêm giờ địa phương cho người tham gia. Không ghi một thời điểm như “10 giờ sáng” mà không nêu timezone.

### Tránh xếp lịch chồng lấn

Hai thay đổi có thể xung đột dù tác động đến hai ứng dụng khác nhau nếu cùng sử dụng:

- Một database cluster hoặc connection pool.
- Một gateway, load balancer hoặc certificate.
- Một Kubernetes node pool hoặc quota.
- Một queue/topic hoặc event schema.
- Một pipeline runner, registry hoặc secret manager.
- Một người phê duyệt hoặc chuyên gia trực duy nhất.

Lịch nên có thông tin resource và dependency, không chỉ tên ứng dụng. Có thể dùng tag theo cluster, region, database, shared service hoặc change category để tìm xung đột.

## 5. Chọn thời điểm dựa trên rủi ro và hoạt động nghiệp vụ

Thời điểm ít traffic không phải lúc nào cũng là thời điểm tốt nhất. Ban đêm có thể ít người dùng nhưng cũng ít nhân sự hỗ trợ; batch cuối ngày có thể đang chạy; một hệ thống đối tác có thể chỉ xử lý đối soát vào khung giờ đó.

Khi chọn window, cân nhắc:

- Lưu lượng và pattern sử dụng theo giờ/ngày.
- Batch, settlement, backup và job định kỳ.
- Ngày cao điểm, campaign, kỳ chốt sổ hoặc sự kiện kinh doanh.
- Lịch bảo trì của cloud/provider/đối tác.
- Nhân sự có quyền thao tác và người trực escalation.
- Thời gian cần để rollback hoặc roll-forward.
- Thời gian quan sát đủ để phát hiện lỗi.
- Quy định compliance, change policy và cam kết khách hàng.

Không chọn window ngắn hơn thời gian thao tác cộng với thời gian xác minh và phương án khôi phục. Nếu rollout dự kiến 20 phút, hậu kiểm 30 phút và rollback cần 15 phút, kế hoạch phải dành đủ thời gian cho các phần này cùng buffer hợp lý.

## 6. Phân loại thay đổi và mức phê duyệt

Có thể phân loại thay đổi theo mức rủi ro để áp dụng quy trình tương xứng:

| Loại thay đổi | Đặc điểm | Cách quản trị gợi ý |
| --- | --- | --- |
| Standard | Lặp lại, rủi ro thấp, quy trình đã được chuẩn hóa | Pre-approved, lịch thông thường hoặc tự động |
| Normal | Có phạm vi và rủi ro cần đánh giá | Review dependency, readiness và approval |
| High-risk | Ảnh hưởng rộng, dữ liệu hoặc dependency quan trọng | Review liên đội, kế hoạch khôi phục, người chỉ huy |
| Emergency | Cần xử lý ngay để giảm sự cố hoặc rủi ro nghiêm trọng | Approval khẩn cấp, ghi lý do và hậu kiểm bắt buộc |

Tên phân loại có thể khác giữa các tổ chức. Điều quan trọng là tiêu chí phải rõ và nhất quán. Không nên gọi một thay đổi là standard chỉ vì nhóm đã làm nhiều lần nếu tác động hoặc dependency đã thay đổi.

### Phê duyệt theo rủi ro

Phê duyệt nên tập trung vào các câu hỏi:

- Thay đổi giải quyết vấn đề gì?
- Tác động và dependency đã được xác định chưa?
- Test và bằng chứng readiness có đủ không?
- Window có phù hợp với hoạt động nghiệp vụ không?
- Ai thực hiện và ai giám sát?
- Điều kiện dừng và phương án khôi phục là gì?
- Có đủ thời gian và nhân sự cho hậu kiểm không?

Một cuộc họp phê duyệt không thay thế việc chuẩn bị kỹ thuật. Các tài liệu và bằng chứng nên được gửi trước để reviewer có thể đánh giá trước window.

## 7. RACI và quyền quyết định

RACI giúp làm rõ ai thực hiện, ai chịu trách nhiệm cuối cùng, ai cần được tham vấn và ai cần được thông báo.

- **R – Responsible:** trực tiếp thực hiện công việc.
- **A – Accountable:** chịu trách nhiệm cuối cùng và có quyền quyết định.
- **C – Consulted:** cung cấp ý kiến hoặc chuyên môn.
- **I – Informed:** được thông báo về tiến độ và kết quả.

Ví dụ:

| Hoạt động | Service owner | Platform | Database | Security | Incident/change lead |
| --- | --- | --- | --- | --- | --- |
| Chuẩn bị artifact và test | A/R | C | I | C | I |
| Xác nhận schema migration | C | I | A/R | I | I |
| Xác nhận cluster readiness | C | A/R | I | C | I |
| Review identity/policy | C | C | I | A/R | I |
| Điều phối change window | R | C | C | C | A |
| Quyết định dừng/rollback | R | R | C | C | A |
| Xác minh nghiệp vụ | A/R | C | C | I | I |

RACI chỉ là ví dụ; mỗi thay đổi cần xác định role thực tế. Tránh có nhiều người cùng được ghi là A cho một quyết định duy nhất, vì khi có bất đồng sẽ không rõ ai có quyền chốt.

## 8. Readiness review trước change window

Readiness review xác nhận các điều kiện cần thiết đã sẵn sàng trước khi bắt đầu. Đây là bước kiểm tra bằng chứng, không phải thủ tục đánh dấu checkbox cho đủ.

### Nội dung kỹ thuật

- Artifact digest, source revision và release manifest đã được xác minh.
- Test, scan và policy gate đạt theo yêu cầu.
- Config revision và secret reference đúng môi trường.
- Database migration có thứ tự, tương thích và được kiểm tra.
- Dependency và endpoint bên ngoài sẵn sàng.
- Capacity, quota và health của nền tảng đủ cho rollout.
- Monitoring, dashboard và alert đã có.
- Smoke test và post-deployment verification đã chuẩn bị.

### Nội dung vận hành

- Owner của từng bước đã xác nhận tham gia.
- Change record và approval còn hiệu lực.
- Change calendar không có xung đột chưa giải quyết.
- Kênh liên lạc và escalation được thống nhất.
- Runbook, rollback/roll-forward plan có thể truy cập.
- Nhân sự có quyền thực hiện và quan sát đã sẵn sàng.
- Window có đủ thời gian cho triển khai, hậu kiểm và khôi phục.

Nếu một điều kiện bắt buộc chưa đạt, quyết định có thể là postpone, giảm phạm vi hoặc chấp nhận ngoại lệ có thẩm quyền. Không nên âm thầm bỏ qua prerequisite rồi tiếp tục như thể readiness đã đạt.

## 9. Lập thứ tự thay đổi và các điểm đồng bộ

Khi nhiều đội thực hiện, cần chỉ rõ thứ tự và điều kiện chuyển bước. Một trình tự ví dụ:

1. Xác nhận database backup/recovery point nếu thay đổi dữ liệu yêu cầu.
2. Expand schema để phiên bản cũ vẫn tương thích.
3. Cấp quyền và secret reference.
4. Deploy workload mới ở canary hoặc staging.
5. Xác minh health, contract và nghiệp vụ.
6. Cập nhật gateway/traffic theo kế hoạch.
7. Mở rộng rollout.
8. Chuyển consumer hoặc producer theo thứ tự tương thích.
9. Xác minh toàn bộ luồng và ghi release record.
10. Kết thúc window và bắt đầu observation window.

Thứ tự thực tế phụ thuộc kiến trúc. Với một số thay đổi, gateway route phải được chuẩn bị trước workload; với thay đổi khác, workload cần sẵn sàng trước khi traffic được chuyển. Dependency map cần làm rõ điều đó.

~~~mermaid
flowchart TD
    A["Đề xuất change và xác định phạm vi"] --> B["Lập dependency map và owner"]
    B --> C["Đặt lịch trên change calendar"]
    C --> D["Readiness review"]
    D --> E{"Prerequisite và approval đạt?"}
    E -- "Không" --> F["Postpone hoặc giảm phạm vi"]
    E -- "Có" --> G["Mở change window và điều phối các đội"]
    G --> H["Thực hiện theo thứ tự và handoff"]
    H --> I["Theo dõi guardrail và xác minh"]
    I --> J{"Kết quả đạt?"}
    J -- "Có" --> K["Đóng change và observation"]
    J -- "Không" --> L["Hold / rollback / roll-forward"]
    L --> I
~~~

### Điểm đồng bộ (handoff)

Mỗi handoff giữa đội cần xác nhận:

- Bước trước đã đạt điều kiện nào?
- Bằng chứng nằm ở đâu?
- Tài nguyên hoặc quyền nào đã được thay đổi?
- Bước tiếp theo được phép bắt đầu khi nào?
- Ai nhận trách nhiệm ở giai đoạn kế tiếp?

Không dùng câu “đã xong” nếu không nêu bước nào, môi trường nào và bằng chứng gì. Handoff rõ giúp tránh nhóm sau bắt đầu dựa trên giả định sai.

## 10. Freeze period và ngoại lệ khẩn cấp

Freeze period thường được áp dụng trước sự kiện kinh doanh lớn, cuối kỳ tài chính hoặc khi hệ thống đang có incident. Mục tiêu là giảm thay đổi không cần thiết trong khoảng thời gian rủi ro cao.

Freeze cần quy định:

- Phạm vi service, environment và loại thay đổi bị hạn chế.
- Thời điểm bắt đầu/kết thúc.
- Những thay đổi được miễn theo chính sách.
- Người có quyền phê duyệt ngoại lệ.
- Cách ghi nhận và hậu kiểm ngoại lệ.

Không nên dùng freeze để ngăn bản sửa khẩn cấp làm giảm rủi ro bảo mật hoặc khôi phục dịch vụ. Emergency change cần phạm vi nhỏ, approval phù hợp, theo dõi sát và review sau khi thực hiện.

Một ngoại lệ cần ghi lý do, rủi ro nếu không làm, rủi ro khi làm, người chịu trách nhiệm, thời hạn và phương án khôi phục. Sau khi hết khẩn cấp, cập nhật change record và thực hiện review theo quy trình.

## 11. Phối hợp trong khi triển khai

Trong change window, cần có một kênh điều phối chung và trạng thái dễ nhìn:

- Window đang ở bước nào.
- Đội nào đang thực hiện.
- Bước nào đã đạt hoặc đang bị block.
- Traffic và SLI hiện tại.
- Có quyết định hold, continue hay rollback không.
- Thời điểm cập nhật tiếp theo.

Người điều phối nên yêu cầu mỗi đội báo kết quả theo cấu trúc thống nhất: action, target, result, evidence, next step. Điều này giúp nhóm khác hiểu trạng thái mà không cần đọc toàn bộ log kỹ thuật.

### Không thay đổi ngoài kế hoạch mà không thông báo

Nếu phát hiện cần chỉnh thêm config hoặc thay đổi target, dừng tại điểm an toàn và đánh giá tác động. Thay đổi ngoài kế hoạch có thể làm mất hiệu lực approval hoặc rollback plan. Nếu cần bổ sung, ghi vào change record và lấy quyết định từ người có thẩm quyền trước khi tiếp tục, trừ containment khẩn cấp theo incident process.

## 12. Xử lý xung đột và thay đổi phụ thuộc bị trễ

Một đội có thể chưa sẵn sàng dù các đội khác đã chuẩn bị. Khi đó, không nên để các nhóm tự chọn tiếp tục hay chờ mà không có quyết định chung.

Các lựa chọn:

- **Postpone:** dời toàn bộ change window nếu prerequisite cứng chưa đạt.
- **Reduce scope:** chỉ triển khai thành phần độc lập đã đủ điều kiện.
- **Resequence:** đổi thứ tự nếu dependency cho phép và đã đánh giá lại.
- **Feature flag:** deploy code nhưng giữ chức năng mới chưa bật.
- **Decouple:** dùng adapter hoặc compatibility layer để giảm phụ thuộc đồng thời.
- **Emergency exception:** chỉ khi lợi ích và rủi ro đã được người có thẩm quyền đánh giá.

Không nên ép một đội tiếp tục khi họ chưa xác nhận readiness. Nếu dependency là bắt buộc, việc dừng sớm thường ít tốn kém hơn xử lý sự cố do triển khai nửa chừng.

## 13. Rollback plan phải có trách nhiệm liên đội

Rollback thường liên quan nhiều nhóm hơn deployment:

- Service owner khôi phục artifact/config.
- Platform team khôi phục routing hoặc workload policy.
- Database owner đánh giá migration và khả năng tương thích.
- Security xác nhận credential/policy không bị lệch.
- Data/consumer team xử lý message hoặc event đã phát.
- Operations xác minh traffic, health và SLI.

Rollback plan cần chỉ rõ:

- Trigger dừng/rollback.
- Người có quyền ra quyết định.
- Thứ tự hành động.
- Trạng thái trước thay đổi và artifact/config cần khôi phục.
- Side effect cần compensation hoặc reconciliation.
- Điều kiện xác minh sau rollback.
- Cách thông báo cho stakeholder.

Không giả định revert code có thể hoàn tác database migration hoặc giao dịch bên ngoài. Nếu một bước không thể đảo ngược, phải có phương án roll-forward, compensation hoặc manual recovery.

## 14. Observation window và xác minh sau thay đổi

Sau khi các bước deployment hoàn tất, change window cần dành thời gian để xác minh:

- Workload chạy đúng artifact digest.
- Config revision và secret reference đúng.
- Readiness, health và rollout status đạt.
- Traffic đi đúng phiên bản và region.
- Error rate, latency và saturation trong ngưỡng.
- User journey hoặc smoke test an toàn đạt.
- Database, queue và dependency không có backlog/lỗi bất thường.
- Các nhóm liên quan xác nhận chức năng thuộc phạm vi của họ.

Observation window cần phù hợp chu kỳ nghiệp vụ. Một service có batch theo giờ hoặc đối soát cuối ngày có thể cần hậu kiểm dài hơn một API đọc đơn giản. Kết thúc deployment window không đồng nghĩa kết thúc trách nhiệm theo dõi.

## 15. Giao tiếp và thông báo

Thông báo change nên được gửi đủ sớm để các nhóm liên quan chuẩn bị. Nội dung tối thiểu:

- Mục tiêu và phạm vi thay đổi.
- Môi trường, region, service và dependency.
- Change ID, release ID và thời gian theo timezone.
- Tác động dự kiến, downtime nếu có và workaround.
- Các đội tham gia cùng owner.
- Điều kiện bắt đầu, dừng và rollback.
- Kênh điều phối và escalation.
- Thời điểm cập nhật tiếp theo.

Trong khi thực hiện, cập nhật khi chuyển bước, khi có delay, khi phát sinh rủi ro và khi hoàn tất. Sau khi kết thúc, thông báo kết quả, trạng thái dịch vụ và việc còn tồn tại.

Không dùng thông báo “deployment done” nếu mới chỉ hoàn tất apply. Cần phân biệt deployed, rollout healthy, user journey verified và change closed.

## 16. Ví dụ change plan nhiều đội cho orders API

Một release orders API cần thêm field mới vào database, cập nhật workload và thay đổi gateway route.

| Thời gian UTC | Đội | Công việc | Điều kiện bàn giao |
| --- | --- | --- | --- |
| 08:30 | Change lead | Readiness review và mở bridge | Tất cả owner xác nhận |
| 08:40 | Database | Expand schema | Migration thành công, code cũ vẫn tương thích |
| 08:50 | Security/Platform | Xác nhận workload identity và policy | Test identity đạt |
| 09:00 | Service | Deploy canary với digest đã duyệt | Pod Ready, release ID đúng |
| 09:10 | Network | Chuyển 5% traffic | Gateway route và metric xác nhận |
| 09:25 | Service/QA | Smoke và contract test | User journey an toàn đạt |
| 09:40 | Change lead | Quyết định mở rộng | SLI trong guardrail, đủ sample |
| 09:50 | Service/Platform | Mở rộng rollout | Traffic và health ổn định |
| 10:10 | Các owner | Xác minh và cập nhật record | Mỗi nhóm xác nhận phần phụ trách |
| 10:20 | Change lead | Kết thúc window, bắt đầu observation | Follow-up và on-call rõ ràng |

Nếu database migration chưa đạt lúc 08:40, change lead không cho service bắt đầu canary vì đây là prerequisite cứng. Nếu gateway team chậm nhưng route hiện tại vẫn phục vụ được, nhóm có thể giữ workload ở trạng thái đã deploy nhưng chưa mở traffic, nếu kế hoạch đã xác nhận trạng thái đó an toàn.

## 17. Mẫu change record

~~~yaml
change:
  id: CHG-2026-041
  title: "Deploy orders API release 021"
  environment: production
  window:
    start: "2026-12-02T08:30:00Z"
    end: "2026-12-02T10:30:00Z"
    timezoneDisplay: "Asia/Ho_Chi_Minh"
  release:
    id: orders-api-prod-021
    artifactDigest: sha256:4d3f...full-digest
    configRevision: 8f31a2c
  owners:
    changeLead: change-manager
    service: orders-owner
    database: database-owner
    platform: platform-owner
    network: network-owner
  dependencies:
    - id: expand-orders-schema
      owner: database-owner
      requiredBefore: deploy-canary
    - id: workload-identity
      owner: platform-owner
      requiredBefore: deploy-canary
  controls:
    readinessReview: approved
    changeFreezeException: false
    rollbackPlan: runbooks/orders-api-rollback
  verification:
    - rollout-healthy
    - public-route-smoke-test
    - order-read-journey
    - sli-guardrails
  communication:
    bridge: change-CHG-2026-041
    nextUpdate: "2026-12-02T08:45:00Z"
~~~

Đây là cấu trúc minh họa. Các field, định dạng thời gian và trạng thái cần được điều chỉnh theo hệ thống change management của tổ chức. Approval cần gắn với danh tính và bằng chứng; không lưu secret hoặc token trong change record.

## 18. Những sai lầm thường gặp

**Chọn window chỉ dựa trên giờ ít traffic:** có thể trùng batch, thiếu người trực hoặc thời điểm đối tác không hỗ trợ. Xem lịch nghiệp vụ và nhân sự cùng với traffic.

**Không lập dependency map:** một nhóm bắt đầu trước khi prerequisite sẵn sàng. Xác định owner, thứ tự và điều kiện bàn giao.

**Dùng lịch riêng của từng đội:** thay đổi shared resource dễ bị chồng lấn. Dùng change calendar chung và tag resource.

**Không ghi timezone:** các nhóm ở nhiều region có thể hiểu khác thời điểm. Lưu UTC và hiển thị giờ địa phương rõ ràng.

**Phê duyệt mà không review readiness:** approval không thay thế artifact, test, config, dependency và rollback evidence.

**Không dành thời gian hậu kiểm:** triển khai hết window nhưng không có thời gian phát hiện lỗi. Tính cả observation và rollback reserve.

**Có nhiều người cùng quyết định nhưng không có accountable owner:** khi có lỗi, không rõ ai chốt hold hoặc rollback. Dùng RACI và một người chịu trách nhiệm cuối cùng cho quyết định.

**Cho một đội tự ý thay đổi ngoài kế hoạch:** approval và dependency có thể mất hiệu lực. Cập nhật change record và đánh giá lại trước khi tiếp tục.

**Đóng change ngay sau khi apply:** chưa chứng minh workload và luồng người dùng hoạt động. Xác minh health, traffic, SLI và nghiệp vụ.

**Không phối hợp rollback:** các nhóm có thể khôi phục từng phần theo thứ tự sai. Chuẩn bị rollback owner và sequencing từ trước.

## 19. Checklist quản trị change window nhiều đội

- [ ] Change có ID, mục tiêu, phạm vi, môi trường và mức rủi ro.
- [ ] Dependency map xác định resource, owner, prerequisite và handoff.
- [ ] Change calendar chung đã được kiểm tra xung đột.
- [ ] Window có timestamp UTC và timezone hiển thị rõ.
- [ ] Thời điểm phù hợp traffic, batch, freeze và hoạt động nghiệp vụ.
- [ ] Các đội tham gia có owner và RACI rõ ràng.
- [ ] Artifact digest, config revision và release manifest đã sẵn sàng.
- [ ] Readiness review có bằng chứng kỹ thuật và vận hành.
- [ ] Approval còn hiệu lực và gắn với đúng release/target.
- [ ] Thứ tự thay đổi và điểm đồng bộ được ghi rõ.
- [ ] Kênh điều phối, escalation và nhịp cập nhật được thống nhất.
- [ ] Change freeze và quy trình emergency exception được xác định.
- [ ] Rollback/roll-forward plan có owner, trigger và sequencing.
- [ ] Observation window và guardrail sau triển khai được đặt lịch.
- [ ] Kết quả từng đội, evidence và follow-up được ghi vào change record.
- [ ] Change chỉ đóng sau khi rollout và luồng nghiệp vụ được xác minh.

## Kết luận

Cửa sổ thay đổi giúp các đội thống nhất thời điểm và phạm vi thực hiện; dependency map, lịch chung, RACI và readiness review biến sự thống nhất đó thành kế hoạch có thể thực thi. Trong window, một đầu mối điều phối giữ thứ tự, trạng thái và giao tiếp rõ ràng; mọi thay đổi ngoài kế hoạch cần được đánh giá lại. Kế hoạch phải dành đủ thời gian cho rollout, observation và khôi phục. Khi mỗi bước có owner, prerequisite, bằng chứng và điều kiện bàn giao, nhiều đội có thể thay đổi một hệ thống chung mà giảm xung đột và giữ được khả năng truy vết.
