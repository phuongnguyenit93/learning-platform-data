# Quản lý cửa sổ thay đổi và phối hợp các nhóm liên quan

Một thay đổi production thường tác động tới nhiều thành phần và nhiều nhóm: ứng dụng, database, network, security, nền tảng cloud, nhà cung cấp, support desk và khách hàng. Một nhóm có thể sẵn sàng triển khai nhưng dependency owner chưa hoàn tất thay đổi; một nhóm khác có thể đang chạy migration trên cùng database; hoặc cửa sổ bảo trì kết thúc trước khi observation và rollback có thể hoàn tất. Nếu chỉ quản lý lịch của từng nhóm riêng lẻ, các thay đổi có thể xung đột, kéo dài downtime hoặc làm mất khả năng phục hồi.

**Change window** là khoảng thời gian được tổ chức cho phép thực hiện một thay đổi đã được đánh giá và phê duyệt. **Maintenance window** là khoảng thời gian dành cho hoạt động bảo trì, có thể bao gồm downtime hoặc suy giảm dịch vụ đã thông báo. Hai cửa sổ có thể trùng nhau nhưng không đồng nghĩa: một thay đổi không gây downtime vẫn cần change window; một maintenance window có thể chứa nhiều change liên quan theo kế hoạch.

Quản lý cửa sổ thay đổi cần kết hợp lịch tập trung, đánh giá rủi ro, dependency mapping, phê duyệt, thông báo, thứ tự thực hiện, điều kiện go/no-go, thời gian xác minh và phương án rollback. Mục tiêu là bảo đảm mọi nhóm biết khi nào cần hành động, ai sở hữu từng bước, điều kiện nào cho phép tiếp tục và cách phối hợp nếu kế hoạch thay đổi.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh quy trình change có thể phối hợp các nhóm nội bộ và bên ngoài, tránh xung đột lịch, bảo vệ thời gian quan sát sau thay đổi và bàn giao trách nhiệm rõ ràng.

## 1. Phân biệt change window, maintenance window và deployment window

Các thuật ngữ cần được định nghĩa thống nhất trong service catalog và change policy:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Change window | Khoảng thời gian được phép thực hiện thay đổi production | Thứ Ba 22:00–23:30 theo giờ Việt Nam |
| Maintenance window | Khoảng thời gian dành cho bảo trì, có thể có ảnh hưởng người dùng | 23:00–01:00 để nâng cấp network appliance |
| Deployment window | Khoảng thời gian triển khai phiên bản hoặc artifact | 22:00–22:30 để rollout ứng dụng |
| Freeze period | Giai đoạn hạn chế hoặc cấm thay đổi thông thường | Tuần chốt sổ hoặc mùa mua sắm cao điểm |
| Observation window | Khoảng thời gian theo dõi sau thay đổi trước khi đóng change | 30–60 phút sau khi chuyển traffic |
| Rollback window | Khoảng thời gian còn có thể quay về trạng thái trước theo phương án đã kiểm chứng | Trước khi ghi dữ liệu theo schema mới không tương thích |

Một deployment window có thể nằm trong change window; observation window cần nằm sau phần triển khai nhưng vẫn có người chịu trách nhiệm. Rollback window không nhất thiết bằng maintenance window và có thể kết thúc sớm hơn nếu đã vượt qua rollback boundary.

Không nên ghi “bảo trì 2 giờ” nếu chỉ 30 phút đầu dành cho thay đổi còn 90 phút còn lại là quan sát và dự phòng. Lịch cần thể hiện các mốc này để nhóm khác không đặt thêm thay đổi vào khoảng thời gian đang dùng để xác minh.

## 2. Xác định mục tiêu và phạm vi của cửa sổ

Mỗi change window cần có mục tiêu cụ thể. Trước khi đặt lịch, xác định:

- Dịch vụ, môi trường, region và tài nguyên bị tác động.
- Thay đổi dự kiến và lý do nghiệp vụ/kỹ thuật.
- Khách hàng, tenant hoặc luồng nghiệp vụ có thể bị ảnh hưởng.
- Mức downtime hoặc suy giảm có thể xảy ra.
- Nhóm thực hiện, nhóm phụ thuộc và người phê duyệt.
- Thời lượng triển khai, xác minh và rollback dự kiến.
- Các điều kiện cần có trước khi bắt đầu.
- Điều kiện dừng hoặc hủy cửa sổ.
- Kết quả cần đạt và bằng chứng cần lưu.

Phạm vi phải đủ chính xác để tránh ảnh hưởng nhầm. Ví dụ, “nâng cấp database” chưa đủ; cần nêu cluster, database, schema, vùng, replica, phiên bản và các service client liên quan.

Nếu thay đổi có thể tác động nhiều dịch vụ, cần xác định một Change Owner chịu trách nhiệm điều phối tổng thể. Các nhóm chuyên môn vẫn giữ ownership kỹ thuật đối với phần việc của họ.

## 3. Chọn thời điểm dựa trên tải và rủi ro nghiệp vụ

Thời điểm ít request không phải lúc nào cũng là thời điểm tốt nhất. Một số batch, settlement, backup hoặc đồng bộ dữ liệu chạy ban đêm; thay đổi lúc đó có thể gây xung đột hoặc làm mất cơ hội phục hồi.

Khi chọn cửa sổ, xem xét:

- Lưu lượng và business transaction theo giờ/ngày.
- Thời điểm batch, ETL, settlement, reconciliation và backup.
- Giờ làm việc và support hours của khách hàng.
- On-call coverage và khả năng gọi specialist.
- Lịch thay đổi của dependency và nhà cung cấp.
- Ngày lễ, cuối tuần, kỳ chốt sổ và mùa cao điểm.
- Múi giờ của các nhóm tham gia.
- Thời gian provider support có thể phản hồi.
- Khả năng hoàn tất cả triển khai, quan sát và rollback trong lịch.

Không chọn một cửa sổ chỉ vì người thực hiện thuận tiện. Với dịch vụ critical, cần cân bằng mức tải thấp, khả năng hỗ trợ và tác động tới khách hàng.

## 4. Đánh giá rủi ro trước khi đặt lịch

Rủi ro change phụ thuộc vào mức độ tác động, độ phức tạp, khả năng phát hiện lỗi và khả năng quay lại.

Các yếu tố cần đánh giá:

- Phạm vi ảnh hưởng và số lượng khách hàng.
- Mức độ quan trọng của chức năng.
- Thay đổi có phá vỡ tương thích API, schema hoặc event không.
- Có migration dữ liệu hoặc thao tác không thể đảo ngược không.
- Có thay đổi network, DNS, identity, certificate hoặc security policy không.
- Dependency nào cần phối hợp.
- Khả năng rollback và thời gian phục hồi.
- Bằng chứng test, canary, rehearsal và backup.
- Lịch sử lỗi của thay đổi tương tự.
- Năng lực và mức sẵn sàng của nhóm thực hiện.

Một ma trận tham khảo:

| Mức rủi ro | Đặc điểm | Kiểm soát lịch và phê duyệt |
|---|---|---|
| Thấp | Phạm vi nhỏ, dễ đảo ngược, không ảnh hưởng luồng cốt lõi | Change chuẩn hoặc phê duyệt đơn giản theo policy |
| Trung bình | Ảnh hưởng một service hoặc dependency, có rollback rõ | Change Owner review và nhóm liên quan xác nhận |
| Cao | Ảnh hưởng nhiều service, dữ liệu hoặc khách hàng | Change Advisory/approver, hold point và on-call coverage |
| Rất cao | Thao tác phá hủy, rủi ro dữ liệu/bảo mật hoặc rollback khó | Phê duyệt cấp phù hợp, rehearsal và go/no-go độc lập |

Phân loại phải dựa trên policy của tổ chức. Một thay đổi lặp lại nhiều lần không tự động trở thành rủi ro thấp nếu phạm vi hoặc điều kiện thực hiện đã thay đổi.

## 5. Phân loại standard, normal và emergency change

Nhiều tổ chức dùng ba nhóm change:

- **Standard change:** thao tác lặp lại, rủi ro thấp, quy trình đã được phê duyệt trước và có điều kiện rõ.
- **Normal change:** cần đánh giá, lập lịch và phê duyệt theo quy trình thông thường.
- **Emergency change:** cần thực hiện nhanh để xử lý incident hoặc ngăn tác động nghiêm trọng.

Emergency change không có nghĩa bỏ mọi kiểm soát. Cần có người được ủy quyền, ghi nhận lý do, phạm vi, rủi ro, hành động và review sau khi sự cố ổn định. Nếu không thể có phê duyệt trước theo policy, phải ghi rõ cơ sở sử dụng quyền khẩn cấp và thực hiện retrospective approval/review.

Không phân loại change thành emergency chỉ để né lịch hoặc rút ngắn quy trình phê duyệt.

## 6. Sử dụng lịch thay đổi tập trung

Một lịch tập trung giúp phát hiện xung đột giữa các nhóm và cho phép đánh giá tổng tải thay đổi trên production.

Lịch nên lưu:

- Change ID và tên thay đổi.
- Dịch vụ, môi trường, region và tài nguyên liên quan.
- Change Owner và nhóm thực hiện.
- Nhóm dependency cần tham gia.
- Start/end time và timezone.
- Deployment, maintenance, observation và rollback milestones.
- Mức rủi ro, trạng thái phê duyệt và trạng thái lịch.
- Customer impact và thông báo liên quan.
- Freeze/blackout conflict.
- Link tới change record, runbook và evidence.

Lịch cần có bộ lọc theo service, region, dependency, team, risk và thời gian. Người xem cần phân biệt tentative, requested, approved, scheduled, in progress, completed, cancelled và rescheduled.

Không coi một change là đã được đặt lịch chỉ vì có event trong calendar cá nhân. Lịch tập trung hoặc hệ thống change management mới là nguồn chuẩn theo policy.

## 7. Phát hiện xung đột lịch và thay đổi đồng thời

Hai thay đổi có thể không cùng thời gian nhưng vẫn xung đột nếu một thay đổi còn trong observation window hoặc cùng sử dụng một dependency.

Kiểm tra:

- Cùng service hoặc cluster.
- Cùng database, queue, network path hoặc identity provider.
- Cùng region hoặc failure domain.
- Cùng API contract, schema hoặc event topic.
- Cùng quota hoặc capacity pool.
- Cùng on-call/specialist resource.
- Cùng khách hàng hoặc tenant.
- Các cửa sổ observation/rollback chồng lấn.

Ví dụ, nhóm database chạy migration lúc 22:00 và nhóm ứng dụng rollout lúc 22:15 có thể tạo xung đột dù change window không trùng hoàn toàn. Một thay đổi certificate ở gateway cũng có thể ảnh hưởng nhiều service chưa được ghi trong lịch nếu dependency map không đầy đủ.

Khi có xung đột, Change Owner cần quyết định tuần tự hóa, tách phạm vi, thay đổi thứ tự hoặc reschedule. Không nên để từng nhóm tự giả định thay đổi của mình độc lập.

## 8. Quản lý freeze period và blackout window

Freeze period là khoảng thời gian hạn chế thay đổi do rủi ro nghiệp vụ cao hoặc khả năng hỗ trợ thấp. Blackout window có thể là thời gian cấm thay đổi một thành phần hoặc khu vực cụ thể.

Ví dụ:

- Kỳ chốt sổ tài chính.
- Sự kiện bán hàng hoặc mùa cao điểm.
- Ngày lễ có lưu lượng lớn.
- Giai đoạn chuyển đổi hệ thống.
- Thời gian đội hỗ trợ hoặc vendor không có coverage.
- Giai đoạn audit hoặc kiểm kê dữ liệu.

Freeze không nhất thiết cấm mọi thay đổi. Có thể cho phép standard change, security fix hoặc emergency change theo ngoại lệ đã quy định.

Mỗi freeze period cần:

- Owner và lý do.
- Phạm vi service/team/region.
- Thời điểm bắt đầu và kết thúc theo timezone.
- Loại change bị cấm hoặc được miễn trừ.
- Người có quyền phê duyệt exception.
- Cách thông báo và cập nhật lịch.

Không dùng freeze như một khoảng trống không có quy tắc. Nhóm cần biết rõ ngoại lệ nào được phép và ai chịu trách nhiệm.

## 9. Xác định dependency và thứ tự thực hiện

Một change có thể yêu cầu nhiều nhóm thực hiện theo thứ tự. Ví dụ, nâng cấp ứng dụng cần schema tương thích trước; rotate certificate cần cấp certificate mới, cập nhật trust store và sau đó mới thu hồi certificate cũ.

Với từng bước, xác định:

- Input và output.
- Nhóm chịu trách nhiệm.
- Nhóm cần hỗ trợ hoặc xác nhận.
- Precondition.
- Thời gian dự kiến.
- Trạng thái phải đạt trước bước tiếp theo.
- Hành động nếu bước thất bại.
- Bước nào có thể chạy song song và bước nào phải tuần tự.

Dependency map nên thể hiện cả dependency kỹ thuật lẫn dependency tổ chức. Ví dụ, nhóm network cần quyền change firewall; nhóm security cần xác nhận policy; vendor cần mở maintenance window phía họ.

Không bắt đầu bước phụ thuộc khi prerequisite chưa đạt chỉ vì lịch đã đến giờ.

## 10. Phối hợp vai trò và trách nhiệm

Một change nhiều nhóm cần trách nhiệm rõ để tránh bỏ sót hoặc có nhiều người cùng ra quyết định không thống nhất.

| Vai trò | Trách nhiệm chính |
|---|---|
| Change Owner | Chịu trách nhiệm tổng thể về change record, lịch, phối hợp và trạng thái |
| Technical Lead | Điều phối kỹ thuật, xác nhận trình tự, precondition và kết quả |
| Implementer | Thực hiện bước được giao và ghi bằng chứng |
| Service Owner | Chấp nhận tác động/rủi ro dịch vụ và quyết định theo thẩm quyền |
| Change Approver/CAB | Đánh giá và phê duyệt theo policy |
| Dependency Owner | Xác nhận readiness và thực hiện thay đổi phụ thuộc |
| Release Observer | Theo dõi metric, alert và business flow trong observation window |
| On-call Responder | Tiếp nhận và xử lý sự cố phát sinh |
| Communications Owner | Gửi thông báo cho khách hàng và stakeholder |
| Vendor Coordinator | Quản lý lịch, case và escalation với nhà cung cấp |

Với change lớn, Change Owner và người trực tiếp thực hiện không nên là người duy nhất tự xác nhận mọi điều kiện nếu policy yêu cầu independent review.

## 11. Lập kế hoạch phối hợp trước cửa sổ

Trước ngày thực hiện, tổ chức một buổi coordination hoặc readiness check phù hợp với mức rủi ro.

Agenda có thể gồm:

1. Xác nhận mục tiêu, scope và change ID.
2. Xem lại risk assessment và customer impact.
3. Xác nhận approval và freeze exception nếu có.
4. Kiểm tra lịch của dependency và các change lân cận.
5. Xác nhận owner, implementer, observer và backup.
6. Đi qua trình tự thao tác và thời gian từng bước.
7. Xác nhận precondition, go/no-go và stop conditions.
8. Kiểm tra backup, rollback và recovery path.
9. Xác nhận alert/dashboard và contact route.
10. Kiểm tra thông báo khách hàng, support desk và vendor.
11. Xác định bridge/channel và cadence cập nhật.
12. Xác nhận điều kiện kết thúc và bàn giao.

Buổi họp không thay thế change approval. Mục tiêu là bảo đảm mọi nhóm cùng hiểu kế hoạch đã được phê duyệt và các khoảng trống được phát hiện trước khi bắt đầu.

## 12. Thiết kế timeline trong cửa sổ thay đổi

Timeline nên chia thành các mốc có owner:

| Mốc | Hoạt động | Điều kiện hoàn tất |
|---|---|---|
| T-7 ngày hoặc sớm hơn | Đăng ký change, đánh giá rủi ro, xác định dependency | Change record đầy đủ |
| T-3 ngày | Phê duyệt, xác nhận lịch, thông báo ban đầu | Approval và stakeholder acknowledgement |
| T-1 ngày | Readiness check, kiểm tra backup và quyền | Không còn blocker nghiêm trọng |
| T0 | Mở bridge, xác nhận go/no-go | Các owner có mặt và precondition đạt |
| T+ | Thực hiện từng bước | Output và checkpoint đạt |
| Observation | Theo dõi SLI, business flow và dependency | Tiêu chí ổn định đạt |
| Close/rollback decision | Đóng change hoặc kích hoạt phục hồi | Quyết định và bằng chứng được ghi |
| Handover | Bàn giao rủi ro còn lại và action item | Người nhận xác nhận |

Các mốc T-7/T-3/T-1 chỉ là ví dụ. Thời gian lead time cần phù hợp độ phức tạp, hợp đồng, chính sách thông báo và quy mô thay đổi.

## 13. Xác định go/no-go trước khi bắt đầu

Không nên đợi đến lúc change window mở mới tìm hiểu điều kiện có thể bắt đầu.

Precondition có thể gồm:

- Approval còn hiệu lực và đúng scope.
- Đúng artifact, version, config và target resource.
- Backup/recovery point đã được xác minh nếu cần.
- Dependency ở trạng thái healthy.
- Capacity và quota đủ.
- Người thực hiện, observer và approver có mặt.
- Monitoring, alert và dashboard hoạt động.
- Không có incident hoặc change xung đột chưa giải quyết.
- Customer communication đã được gửi theo kế hoạch.
- Rollback và escalation route sẵn sàng.

Go/no-go cần được ghi nhận với người quyết định và timestamp. Nếu một precondition quan trọng không đạt, giữ no-go và reschedule hoặc xử lý blocker theo change policy.

## 14. Phối hợp trong khi thực hiện

Trong change window, Change Owner duy trì bức tranh tổng thể; Technical Lead điều phối trình tự; implementer thực hiện và observer kiểm tra kết quả.

Thực hành nên áp dụng:

- Một người điều phối thứ tự và phát lệnh chuyển bước.
- Mỗi bước có người thực hiện và người xác nhận.
- Ghi timestamp bắt đầu/kết thúc và kết quả.
- Không chạy bước tiếp theo khi checkpoint chưa đạt.
- Thông báo khi có sai lệch hoặc chậm hơn timeline.
- Không để nhiều nhóm thay đổi cùng một resource mà không có điều phối.
- Duy trì incident bridge riêng nếu change chuyển thành incident.
- Giữ change log và incident timeline liên kết với nhau.

Nếu có nhiều nhóm thực hiện song song, cần nêu rõ vùng độc lập, thứ tự đồng bộ và điều kiện chờ. Không giả định hai lệnh không xung đột chỉ vì do hai team khác nhau chạy.

## 15. Quản lý thay đổi bị chậm hoặc vượt cửa sổ

Nếu một bước kéo dài hơn dự kiến, cần đánh giá phần thời gian còn lại cho observation và rollback.

Các lựa chọn:

- Tiếp tục nếu còn đủ thời gian và tiêu chí an toàn.
- Dừng ở checkpoint an toàn và reschedule phần còn lại.
- Chuyển sang rollback nếu vượt deadline hoặc rủi ro tăng.
- Escalate nếu trạng thái không rõ hoặc cần thay đổi kế hoạch.

Không kéo dài maintenance window một cách ngầm định. Nếu cần vượt khung đã thông báo, phải đánh giá tác động khách hàng, thông báo cập nhật và xin phê duyệt theo policy.

Runbook cần có deadline cho từng bước và một cutoff time để quyết định không bắt đầu bước mới nếu không còn đủ thời gian phục hồi.

## 16. Kế hoạch rollback và rollback boundary

Rollback plan cần được xây dựng trước khi phê duyệt change:

- Trạng thái cần khôi phục.
- Lệnh hoặc quy trình thực hiện.
- Người có quyền quyết định.
- Thời gian cần thiết.
- Dữ liệu/config cần bảo toàn.
- Dependency và điều kiện tương thích.
- Cách xác minh sau rollback.
- Điều kiện rollback không còn an toàn.

Rollback boundary là mốc sau đó quay về trạng thái cũ có thể không còn khả thi. Ví dụ, sau khi ứng dụng ghi dữ liệu theo schema mới hoặc gửi event không tương thích, rollback binary có thể làm lỗi consumer cũ.

Khi rollback không an toàn, cần có roll-forward hoặc recovery plan. Không hứa “có thể rollback bất cứ lúc nào” nếu chưa kiểm chứng dữ liệu và dependency.

## 17. Observation window và tiêu chí hoàn tất

Change không hoàn tất ngay khi command trả về success. Cần thời gian quan sát để xác nhận hệ thống ổn định.

Theo dõi:

- Availability, error rate và latency.
- Saturation của CPU, memory, connection và storage.
- Queue lag, retry, dead-letter và task failure.
- Database replication, lock wait và query performance.
- Business success rate và dữ liệu đối soát.
- Dependency latency và error response.
- Alert mới và hành vi người dùng.

Tiêu chí hoàn tất cần định lượng hoặc mô tả trạng thái rõ. Ví dụ, error rate nằm trong ngưỡng, business transaction thành công, backlog không tăng, không có data integrity alert và on-call xác nhận.

Nếu observation window chưa hoàn tất, change nên ở trạng thái monitoring/verification thay vì closed. Phải có owner tiếp tục theo dõi sau khi implementer rời bridge.

## 18. Thông báo trước, trong và sau thay đổi

Thông báo cần phù hợp đối tượng:

| Đối tượng | Nội dung cần biết |
|---|---|
| Khách hàng | Thời gian, chức năng bị ảnh hưởng, downtime dự kiến, workaround và cập nhật |
| Service desk/support | Cách nhận diện tác động, câu trả lời chuẩn và escalation |
| On-call | Scope, lịch, alert dự kiến, runbook và rollback authority |
| Dependency owner | Thứ tự, thời điểm cần hỗ trợ và trạng thái prerequisite |
| Security/compliance | Thay đổi quyền, dữ liệu, certificate hoặc control liên quan |
| Vendor | Maintenance schedule, case reference, contact và support window |
| Business owner | Rủi ro, chức năng bị ảnh hưởng và quyết định go/no-go |

Thông báo trước cần tuân thủ SLA/hợp đồng và chính sách nội bộ. Nếu lịch thay đổi, gửi cập nhật mới, không chỉ sửa calendar mà không thông báo người đã nhận lịch cũ.

Sau change, thông báo kết quả, tác động thực tế, trạng thái dịch vụ và action item. Nếu change thất bại hoặc phải rollback, thông tin cần trung thực và nhất quán với incident communication.

## 19. Phối hợp múi giờ và lịch ngày nghỉ

Với nhóm hoặc khách hàng ở nhiều khu vực:

- Ghi giờ theo timezone rõ ràng, ưu tiên UTC trong change record.
- Hiển thị giờ địa phương cho stakeholder.
- Dùng timezone database/IANA để xử lý DST.
- Kiểm tra ngày lễ của từng nhóm và từng thị trường.
- Xác định ai trực khi cửa sổ nằm ngoài giờ làm việc.
- Xác nhận provider support window theo timezone của hợp đồng.

Không dùng cụm “10 PM local time” nếu không nêu local của nhóm nào. Calendar cần lưu timezone và quy đổi chính xác, tránh thay đổi một giờ khi khu vực áp dụng DST.

## 20. Phối hợp với nhà cung cấp và bên thứ ba

Một số thay đổi cần provider thực hiện hoặc hỗ trợ:

- Nâng cấp dịch vụ SaaS.
- Thay đổi firewall/routing của carrier.
- Rotate certificate hoặc key do vendor quản lý.
- Chuyển region hoặc quota.
- Thay đổi endpoint/API contract.
- Bảo trì nền tảng cloud hoặc thiết bị.

Vendor Coordinator cần xác nhận:

- Change ID/case ID phía provider.
- Cửa sổ và timezone của provider.
- Người liên hệ và escalation ngoài giờ.
- Precondition và hành động provider thực hiện.
- Bằng chứng hoàn tất phía provider.
- Cách phối hợp rollback hoặc reschedule.

Không bắt đầu bước phụ thuộc vào provider chỉ dựa trên lịch dự kiến. Cần xác nhận provider đã sẵn sàng và có người trực trong cửa sổ.

## 21. Emergency change và phối hợp khi có incident

Emergency change có thể cần thực hiện ngoài lịch thông thường để giảm tác động hoặc khôi phục dịch vụ. Khi đó:

1. Incident Commander xác định mục tiêu và mức khẩn cấp.
2. Chỉ định Change Owner hoặc người điều phối kỹ thuật.
3. Xác nhận quyền emergency theo policy.
4. Giới hạn phạm vi và chọn hành động ít rủi ro nhất có thể.
5. Thông báo các nhóm bị ảnh hưởng.
6. Ghi lại lệnh, actor, thời điểm và kết quả.
7. Theo dõi SLI và business flow.
8. Thực hiện review/approval bổ sung sau khi ổn định.

Không để change record và incident record tách rời. Cần liên kết hai hồ sơ để timeline, quyết định và bằng chứng không mâu thuẫn.

## 22. Mẫu change record

Một change record có thể dùng cấu trúc:

~~~yaml
change:
  id: CHG-2026-042
  title: "Nâng cấp gateway production"
  type: normal
  risk: high
  owner: platform-change-owner
  services:
    - checkout-api
    - payment-adapter
  scope:
    environment: production
    region: ap-southeast
  window:
    start: "2026-12-08T15:00:00Z"
    end: "2026-12-08T17:00:00Z"
    timezone_display: "Asia/Ho_Chi_Minh"
  milestones:
    deployment: "15:00-15:45Z"
    observation: "15:45-16:30Z"
    rollback_cutoff: "16:15Z"
  dependencies:
    - network-team
    - security-team
    - payment-provider
  approvals:
    service_owner: approved
    change_approver: approved
  go_no_go:
    decision_owner: change-owner
    preconditions: "All dependencies healthy; backup and rollback verified"
  communication:
    customer_notice: sent
    support_briefing: complete
~~~

Đây là ví dụ minh họa về nội dung record, không phải schema bắt buộc. Thời gian phải được kiểm tra lại khi áp dụng; owner, resource, timezone và approval cần dùng giá trị thực của tổ chức.

## 23. Quản lý lịch thay đổi và chỉ số vận hành

Một lịch change hiệu quả cần được review định kỳ. Chỉ số có thể theo dõi:

- Số change theo service, team, risk và thời gian.
- Tỷ lệ change thành công.
- Tỷ lệ change gây incident hoặc rollback.
- Tỷ lệ change bị reschedule/cancel.
- Số xung đột được phát hiện trước cửa sổ.
- Thời gian từ request tới approval.
- Tỷ lệ change vượt maintenance window.
- Tỷ lệ thông báo đúng hạn.
- Tỷ lệ observation window hoàn tất có owner.
- Số emergency change và nguyên nhân.
- Tỷ lệ action item sau change được đóng đúng hạn.

Không tối ưu số change thành công bằng cách che giấu incident hoặc hạ severity. Mục tiêu là tăng khả năng dự đoán, giảm xung đột và bảo vệ dịch vụ.

Review lịch nên tìm pattern: một service liên tục có change conflict, một team thường xuyên vượt cửa sổ, vendor hay reschedule hoặc một loại change thường phải rollback. Dùng kết quả để cải thiện capacity, automation và quy trình phê duyệt.

## 24. Bàn giao và đóng change

Trước khi đóng change:

- Xác nhận kết quả thực tế so với mục tiêu.
- Xác nhận observation window hoàn tất.
- Kiểm tra SLI, business metric và dependency.
- Ghi nhận rollback/mitigation nếu có.
- Cập nhật cấu hình, inventory và tài liệu vận hành.
- Bàn giao alert hoặc rủi ro còn lại cho on-call.
- Ghi action item, owner và deadline.
- Gửi thông báo kết quả cho stakeholder.
- Liên kết incident nếu có phát sinh.

Nếu còn rủi ro cần theo dõi, không nên đóng mà không có owner. Có thể chuyển sang trạng thái monitoring hoặc follow-up theo change policy.

## 25. Những lỗi thường gặp

- **Chỉ dùng calendar cá nhân:** các nhóm không nhìn thấy thay đổi xung đột.
- **Không kiểm tra dependency:** change bắt đầu khi prerequisite chưa sẵn sàng.
- **Coi change window là maintenance window:** thông báo downtime không khớp tác động thực tế.
- **Không chừa observation/rollback time:** triển khai xong sát giờ kết thúc và không còn thời gian phục hồi.
- **Không tính batch và backup:** thay đổi xung đột workload nền.
- **Freeze không có ngoại lệ rõ:** emergency fix bị chậm hoặc nhóm tự ý bỏ qua freeze.
- **Nhiều nhóm cùng sửa resource:** không có một người điều phối thứ tự.
- **Không xác định rollback boundary:** quyết định rollback quá muộn.
- **Vendor chưa xác nhận:** nhóm nội bộ chờ trong cửa sổ đã đặt.
- **Thông báo chỉ gửi một lần:** lịch đổi nhưng support desk và khách hàng không biết.
- **Đóng change ngay sau triển khai:** bỏ qua observation window.
- **Emergency change không được review:** thiếu audit và action item sau incident.

## 26. Đưa change window và phối hợp nhóm vào Operational Readiness Review

ORR cần xác nhận tổ chức có thể lập lịch, phê duyệt, phối hợp, theo dõi và bàn giao thay đổi production một cách nhất quán.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Window definition | Change, maintenance, deployment và observation window được phân biệt chưa? | Change policy và service calendar |
| Risk assessment | Rủi ro, scope và customer impact được đánh giá thế nào? | Risk record và impact assessment |
| Scheduling | Có lịch tập trung và nguồn chuẩn không? | Change calendar và trạng thái workflow |
| Conflict detection | Dependency, workload và change chồng lấn được phát hiện ra sao? | Dependency map và conflict review |
| Freeze/blackout | Có thời gian hạn chế và ngoại lệ được định nghĩa không? | Freeze calendar và exception approval |
| Ownership | Ai điều phối, thực hiện, quan sát và phê duyệt? | RACI, roster và contact tree |
| Readiness | Precondition, go/no-go và rollback đã được xác nhận chưa? | Readiness checklist và rehearsal |
| Coordination | Các nhóm có cùng timeline và bridge không? | Run of show, meeting record và attendance |
| Communication | Khách hàng, support và vendor được thông báo thế nào? | Notice, support brief và vendor case |
| Observation | Ai theo dõi và tiêu chí hoàn tất là gì? | Dashboard, SLI và observation record |
| Closure/handover | Rủi ro và action item được bàn giao ra sao? | Change closure và handover record |
| Governance | Emergency change và metrics được review không? | Emergency review, change report và action log |

Trước buổi review, Service Owner nên chuẩn bị change policy, lịch thay đổi tập trung, ví dụ change nhiều nhóm, risk assessment, RACI, go/no-go checklist, rollback plan, customer notice và kết quả post-change review. Với thay đổi có dependency bên ngoài, cần có xác nhận cửa sổ và contact của vendor.

Nếu chưa có lịch tập trung hoặc không xác định được owner cho observation/rollback, ORR cần ghi nhận khoảng trống và điều kiện hoàn tất trước khi cho phép thay đổi rủi ro cao.

## 27. Checklist quản lý cửa sổ thay đổi

1. Change có mục tiêu, scope, service và resource cụ thể.
2. Change window, maintenance window, deployment, observation và rollback milestones được phân biệt.
3. Thời điểm được chọn theo tải, business calendar, support coverage và vendor availability.
4. Risk assessment và customer impact được hoàn tất.
5. Change được phân loại standard, normal hoặc emergency theo policy.
6. Change calendar là nguồn chuẩn và có trạng thái phê duyệt rõ.
7. Dependency, batch, backup, region và change conflict được kiểm tra.
8. Freeze/blackout period và exception authority được xác định.
9. Change Owner, Technical Lead, implementer, observer, on-call và approver được chỉ định.
10. Trình tự thực hiện, precondition và thời lượng từng bước được ghi.
11. Go/no-go, stop condition và cutoff time được xác định.
12. Rollback boundary và roll-forward/recovery path được đánh giá.
13. Vendor và stakeholder đã xác nhận lịch và contact.
14. Customer/support communication được gửi đúng thời hạn.
15. Có bridge/channel và cadence cập nhật trong change window.
16. Observation window có người sở hữu và tiêu chí hoàn tất.
17. Nếu vượt cửa sổ, có quy trình hold, rollback hoặc reschedule.
18. Emergency change được ghi nhận và review sau incident.
19. Change closure cập nhật inventory, runbook và action item.
20. ORR lưu bằng chứng và residual risk có owner.

Quản lý cửa sổ thay đổi tốt giúp các nhóm thực hiện đúng thứ tự, đúng thời điểm và với mức hỗ trợ cần thiết. Khi lịch tập trung phản ánh dependency thực tế, từng bước có owner và tiêu chí go/no-go, còn observation và rollback được dành đủ thời gian, tổ chức có thể giảm xung đột thay đổi và bảo vệ độ ổn định của dịch vụ production.
