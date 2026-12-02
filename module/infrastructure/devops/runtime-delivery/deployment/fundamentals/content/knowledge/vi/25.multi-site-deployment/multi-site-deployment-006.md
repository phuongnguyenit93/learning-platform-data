# Phân biệt cập nhật phiên bản với chuyển sang địa điểm dự phòng

Một hệ thống triển khai tại nhiều địa điểm có thể thay đổi theo hai hướng độc lập. Nhóm phát hành có thể cập nhật phiên bản ứng dụng đang chạy; nhóm vận hành cũng có thể chuyển dịch vụ từ site chính sang site dự phòng khi site hiện tại không còn khả năng phục vụ. Hai thao tác đôi khi diễn ra gần nhau, nhưng giải quyết hai vấn đề khác nhau.

**Cập nhật phiên bản (version deployment)** thay đổi phần mềm, cấu hình hoặc schema đang chạy. **Chuyển sang địa điểm dự phòng (site failover)** thay đổi nơi tiếp nhận traffic hoặc nơi giữ vai trò phục vụ chính. Failover không mặc nhiên nâng cấp phần mềm; deployment cũng không mặc nhiên chuyển dịch vụ sang site khác. Nếu nhầm hai khái niệm, nhóm có thể vô tình vừa thay đổi code vừa thay đổi topology trong lúc sự cố, khiến nguyên nhân và phạm vi tác động khó xác định.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cần quản lý riêng trạng thái phiên bản và trạng thái địa điểm. Mỗi site phải biết artifact nào đang chạy, dữ liệu đã đồng bộ đến đâu, site nào đang nhận traffic và điều kiện nào cho phép chuyển vai trò. Khi cần kết hợp deployment với failover, thứ tự thao tác phải dựa trên tương thích phần mềm, trạng thái dữ liệu, capacity và mục tiêu RTO/RPO.

## 1. Hai trục thay đổi khác nhau

Version deployment và site failover có thể được xem là hai trục độc lập:

- **Trục phiên bản:** revision nào của ứng dụng, cấu hình và schema đang chạy?
- **Trục địa điểm:** site hoặc region nào đang phục vụ traffic và có quyền ghi dữ liệu?

Một deployment có thể thay đổi phiên bản tại site hiện tại mà không đổi nơi phục vụ. Một failover có thể chuyển traffic sang site dự phòng đang chạy cùng phiên bản đã được đồng bộ. Trong một số kịch bản, failover có thể được theo sau bởi deployment để sửa lỗi, nhưng đó là hai quyết định và hai thay đổi riêng.

| Khía cạnh | Cập nhật phiên bản | Chuyển sang site dự phòng |
|---|---|---|
| Mục tiêu | Đưa code/config/schema mới vào vận hành | Duy trì dịch vụ khi site hiện tại không thể phục vụ |
| Thay đổi chính | Artifact, cấu hình, migration, feature flag | Traffic routing, vai trò site, quyền ghi và trạng thái replication |
| Trigger | Release đã được phê duyệt | Site lỗi, mất kết nối, bảo trì hoặc diễn tập DR |
| Thành công khi | Phiên bản mới đạt health check và SLO | Site đích phục vụ đúng và dữ liệu đáp ứng yêu cầu |
| Rủi ro chính | Regression, incompatibility, migration lỗi | Data loss, split brain, routing sai, capacity thiếu |
| Bằng chứng cần có | Digest, revision, rollout status | Site role, replication lag, fencing, traffic và data consistency |

Cả hai đều cần runbook, quan sát và kế hoạch phục hồi. Nhưng tiêu chí pass/fail phải phù hợp với mục tiêu riêng của từng thao tác.

## 2. Deployment không phải failover

Deployment thường thực hiện các bước như lấy artifact, kiểm tra provenance, áp dụng cấu hình, chạy migration tương thích, tạo instance mới, kiểm tra readiness và chuyển traffic sang revision mới.

Failover thường thực hiện các bước như xác định site chính không còn an toàn hoặc không sẵn sàng, ngăn site cũ tiếp tục ghi, xác minh trạng thái dữ liệu ở site dự phòng, nâng quyền phục vụ cho site đích và chuyển traffic.

Một deployment thành công tại site chính không chứng minh site dự phòng có thể phục vụ. Site dự phòng có thể thiếu secret, cấu hình, capacity, chứng thư, dữ liệu mới nhất hoặc dependency cần thiết.

Tương tự, failover thành công không chứng minh phiên bản phần mềm đã được nâng cấp. Site dự phòng có thể đang chạy phiên bản cũ hơn, miễn là phiên bản đó tương thích với dữ liệu và yêu cầu phục vụ tại thời điểm chuyển đổi.

## 3. Các trạng thái cần theo dõi riêng

Trong hệ thống nhiều site, một release record chỉ ghi phiên bản không đủ để mô tả trạng thái vận hành. Cần theo dõi tối thiểu:

- **Application revision:** phiên bản code hoặc image digest.
- **Configuration revision:** phiên bản cấu hình được áp dụng tại site.
- **Schema/data level:** mức schema và trạng thái migration.
- **Site role:** primary, active, standby, passive hoặc recovering.
- **Traffic state:** tỷ lệ traffic đang nhận và routing destination.
- **Write authority:** site nào hiện được phép ghi dữ liệu.
- **Replication state:** replication healthy, lagging, paused hoặc rebuilding.
- **Health state:** readiness, dependency health và business health.
- **Release state:** planned, deploying, verified, paused hoặc rolled back.

Các trạng thái này cần được ghi theo site và timestamp. Ví dụ, sau failover, site B có thể là primary với application revision 42, trong khi site A đã bị fencing và đang ở trạng thái recovering. Nếu chỉ nhìn dashboard toàn cầu, người trực có thể không nhận ra site A vẫn còn một worker cũ có quyền ghi.

## 4. Active-active và active-passive

Cách tổ chức site ảnh hưởng quy trình failover.

### Active-passive

Một site chính phục vụ traffic; site dự phòng đồng bộ dữ liệu và giữ capacity để tiếp quản khi cần. Site dự phòng có thể chạy sẵn ứng dụng nhưng không nhận traffic nghiệp vụ hoặc chỉ nhận traffic kiểm tra.

Ưu điểm:

- Vai trò ghi dữ liệu thường rõ ràng hơn.
- Quy trình chuyển đổi có thể tập trung vào một site đích.
- Site dự phòng có thể được giữ cách ly để giảm nguy cơ ghi đồng thời.

Hạn chế:

- Capacity dự phòng có thể chưa đủ nếu không được duy trì.
- Một số thành phần cần thời gian khởi động hoặc mở rộng.
- Replication lag có thể làm dữ liệu ở site dự phòng cũ hơn.
- Diễn tập không thường xuyên khiến runbook dễ lỗi thời.

### Active-active

Nhiều site cùng phục vụ traffic. Dữ liệu có thể được phân vùng theo tenant, shard hoặc đồng bộ đa chiều tùy kiến trúc.

Ưu điểm:

- Traffic đã phân bố ở nhiều site.
- Một site có thể tiếp tục phục vụ một phần người dùng khi site khác lỗi.
- Có thể tận dụng capacity của nhiều địa điểm.

Hạn chế:

- Cần xử lý conflict và consistency.
- Một số transaction cần điều phối xuyên site.
- Failover có thể liên quan đến ownership của shard hoặc tenant.
- Không phải mọi workload đều hỗ trợ ghi đa site an toàn.

Active-active không đồng nghĩa mọi database có thể nhận ghi ở mọi nơi. Cần xác định rõ dữ liệu nào được ghi tại đâu, cách xử lý conflict và điều kiện chuyển ownership.

## 5. Planned failover và unplanned failover

**Planned failover** là chuyển site có chuẩn bị, thường dùng cho bảo trì, kiểm thử DR hoặc di chuyển workload. Có thể giảm hoặc dừng ghi, đợi replication bắt kịp, chuyển write authority và routing theo thứ tự.

**Unplanned failover** xảy ra khi site chính hỏng hoặc không còn đáng tin cậy. Có thể không liên lạc được site cũ, không biết transaction cuối cùng đã commit hay chưa và không thể đợi đồng bộ hoàn tất. Đây là trường hợp khó hơn vì cần cân bằng availability với tính nhất quán dữ liệu.

| Tiêu chí | Planned failover | Unplanned failover |
|---|---|---|
| Chuẩn bị | Có cửa sổ và người trực | Có thể xảy ra bất ngờ |
| Site cũ | Thường có thể drain và dừng ghi có kiểm soát | Có thể mất kết nối hoặc còn chạy biệt lập |
| Replication | Có thể đợi đồng bộ đến điểm mục tiêu | Có thể tồn tại lag hoặc log chưa chuyển |
| Fencing | Có thể thực hiện trước khi chuyển | Phải chứng minh site cũ không thể tiếp tục ghi |
| Routing | Chuyển theo lịch và xác minh | Cần quyết định nhanh nhưng vẫn kiểm soát |
| Rủi ro dữ liệu | Thường thấp hơn nếu quy trình đúng | Có thể mất giao dịch trong replication window |

Không nên gọi một lần chuyển traffic đơn giản là failover hoàn chỉnh nếu write authority, queue, scheduled jobs và các dependency stateful chưa được chuyển hoặc cô lập.

## 6. Disaster recovery, high availability và failover

Các khái niệm có liên quan nhưng không giống nhau:

- **High availability (HA):** thiết kế hệ thống để tiếp tục phục vụ khi một thành phần hoặc site gặp lỗi, thường với thời gian gián đoạn thấp.
- **Disaster recovery (DR):** khả năng phục hồi dịch vụ và dữ liệu sau sự cố lớn, có thể cần khôi phục từ backup hoặc tái tạo hạ tầng.
- **Failover:** hành động chuyển vai trò phục vụ từ thành phần/site đang hoạt động sang thành phần/site khác.
- **Failback:** chuyển dịch vụ trở lại site ban đầu hoặc một site được chọn sau khi sự cố được xử lý.
- **Deployment:** đưa một phiên bản phần mềm hoặc cấu hình mới vào môi trường.

HA có thể dùng failover tự động. DR thường cần runbook rộng hơn, gồm dữ liệu, identity, network, DNS, artifact, secrets và vận hành. Deployment có thể diễn ra trong một môi trường HA/DR nhưng không thay thế các cơ chế đó.

## 7. RTO và RPO chi phối quyết định failover

Hai mục tiêu quan trọng:

- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ về mức chấp nhận được.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường diễn tả bằng khoảng thời gian.

RTO ảnh hưởng cách chuẩn bị site dự phòng: standby đã chạy sẵn, warm pool, automation, DNS/routing và thời gian xác minh. RPO ảnh hưởng cơ chế replication, log shipping, snapshot và quyết định có chấp nhận chuyển sang bản sao chưa đồng bộ hoàn toàn hay không.

Ví dụ, nếu RPO mục tiêu là 5 phút nhưng replication lag đang 20 phút, failover có thể vi phạm mục tiêu dữ liệu. Người có thẩm quyền cần hiểu rõ lượng giao dịch có nguy cơ mất và chấp nhận quyết định theo chính sách. Không được mô tả RPO là lời bảo đảm rằng không bao giờ mất dữ liệu.

RTO cũng phải đo bằng diễn tập từ lúc phát hiện/khai báo sự cố đến khi dịch vụ được xác minh phục vụ, không chỉ thời gian lệnh promote hoàn tất.

## 8. Replication và độ mới của dữ liệu

Site dự phòng chỉ có thể phục vụ dữ liệu mà nó đã nhận được hoặc có khả năng khôi phục. Replication có thể là:

- **Synchronous:** xác nhận ghi phụ thuộc vào việc dữ liệu được ghi bền vững ở nhiều vị trí theo cơ chế triển khai. Có thể giảm mất dữ liệu nhưng tăng latency và phụ thuộc mạng.
- **Asynchronous:** site chính xác nhận ghi trước khi bản sao ở site khác bắt kịp. Giảm độ trễ ghi nhưng có replication lag và khả năng mất các thay đổi gần nhất khi site chính hỏng.
- **Semi-synchronous hoặc quorum-based:** kết hợp điều kiện xác nhận theo một số replica hoặc quorum cụ thể.

Cần theo dõi replication lag, vị trí log đã nhận/đã áp dụng, transaction đang chờ và trạng thái consistency. Chỉ báo lag theo giây có thể chưa đủ; cần biết có transaction nào đang dở dang và liệu site đích có thể replay log đến điểm an toàn không.

Với dữ liệu được phân vùng theo site, phải kiểm tra từng shard hoặc partition. Một chỉ số replication tổng thể khỏe có thể che một partition quan trọng đang tụt lại.

## 9. Fencing và ngăn split brain

Split brain xảy ra khi hai site cùng tin rằng mình là primary và cùng nhận ghi cho một tập dữ liệu cần có một nguồn quyền ghi duy nhất. Điều này có thể tạo conflict, mất cập nhật hoặc phân nhánh dữ liệu khó hợp nhất.

Fencing là cơ chế ngăn site cũ tiếp tục thực hiện thao tác có quyền ghi sau khi vai trò đã được chuyển. Tùy kiến trúc, có thể dùng:

- Lease hoặc distributed lock có thời hạn và cơ chế xác minh epoch.
- Quorum hoặc consensus để xác định primary hợp lệ.
- Thu hồi credential hoặc quyền ghi của site cũ.
- Tắt network path đến database hoặc storage.
- Stop workload hoặc isolate node cũ.
- Storage-level fencing hoặc generation token.

Chỉ đổi DNS hoặc load balancer không phải fencing. Site cũ có thể vẫn nhận request từ client cũ, worker, queue consumer hoặc kết nối nội bộ và tiếp tục ghi. Trước khi promote site dự phòng, phải có bằng chứng site cũ không thể ghi đồng thời, hoặc có cơ chế phân giải conflict được thiết kế rõ.

## 10. Routing và DNS không quyết định trạng thái dữ liệu

Traffic routing chỉ điều khiển request đi đến đâu. Nó không tự đồng bộ database, chuyển quyền ghi, di chuyển queue hay dừng background job ở site cũ.

Các cơ chế routing có thể gồm:

- DNS failover hoặc geo routing.
- Global load balancer.
- Anycast hoặc edge routing.
- API gateway và service mesh.
- Tenant/shard routing.
- Static route hoặc client configuration.

Khi chuyển site, cần xét DNS TTL, resolver cache, connection pooling, sticky session, client retry và các route nội bộ. Traffic có thể tiếp tục đến site cũ trong một khoảng thời gian sau khi DNS đổi.

Nên xác minh bằng telemetry tại cả nguồn và đích: request count, active connection, routing decision, site identity và release/site marker. Không kết luận failover xong chỉ vì health check ở hostname công khai trả về thành công.

## 11. Deployment phiên bản tại site dự phòng

Site dự phòng cần chạy phiên bản có thể tương thích với trạng thái dữ liệu và các client hiện tại. Có ba cách tổ chức thường gặp:

1. **Giữ cùng phiên bản:** cả primary và standby chạy cùng artifact digest và cấu hình tương thích. Đây là cách dễ hiểu nhất cho failover, nhưng cần quy trình đồng bộ release.
2. **Standby chạy phiên bản cũ tương thích:** có thể dùng trong cửa sổ nâng cấp nếu backward compatibility được bảo đảm và kiểm thử.
3. **Standby được nâng cấp trước:** nâng cấp site dự phòng, xác minh, rồi mới nâng cấp site chính hoặc chuyển traffic theo kế hoạch. Cách này cần bảo đảm failover sang standby mới không tạo incompatibility với primary cũ hoặc schema dùng chung.

Không để site dự phòng trôi phiên bản quá lâu. Một site chưa từng được nâng cấp có thể không có dependency, certificate hoặc schema tương thích với trạng thái hiện tại. Cần ghi rõ version skew được hỗ trợ và thời hạn tối đa cho phép.

## 12. Version skew trong môi trường nhiều site

Version skew là tình trạng các site hoặc thành phần chạy những phiên bản khác nhau trong cùng một khoảng thời gian. Nó có thể xuất hiện trong phased rollout, failover hoặc quá trình failback.

Cần kiểm tra tương thích giữa:

- Application revision và API contract.
- Producer và consumer của event.
- Schema database và code đang chạy.
- Protocol giữa các service.
- Cache format và serialized object.
- Control plane và data plane.
- Client version và server version.

Nếu site A chạy version mới còn site B chạy version cũ, traffic có thể được chuyển qua lại giữa hai site. Nếu session hoặc dữ liệu được ghi bởi version mới không đọc được ở version cũ, failover sẽ làm lỗi xuất hiện dù site B vẫn khỏe về hạ tầng.

Ưu tiên expand-and-contract và contract compatibility. Giữ schema, event và API tương thích trong toàn bộ cửa sổ mixed-version. Chỉ xóa field, endpoint hoặc format cũ sau khi mọi site, worker và consumer đã chuyển đổi và thời gian rollback đã hết.

## 13. Phân biệt chuyển traffic với chuyển quyền ghi

Một failover có thể gồm nhiều quyền và vai trò khác nhau:

- Nhận traffic đọc.
- Nhận traffic ghi.
- Làm primary database.
- Phát event vào broker.
- Chạy scheduled job.
- Thực hiện batch hoặc settlement.
- Cấp lease cho worker.
- Phục vụ file/object hoặc cache.

Không phải tất cả vai trò cần chuyển cùng thời điểm. Một site có thể nhận traffic đọc trước khi được cấp quyền ghi, hoặc phục vụ API trong khi scheduled job vẫn chỉ chạy tại primary được chọn.

Cần có ma trận ownership theo site và loại workload. Khi chuyển vai trò, xác minh mỗi chức năng có đúng một owner nếu chức năng đó không hỗ trợ chạy song song. Điều này ngăn hai scheduler gửi cùng một thông báo hoặc hai worker cùng thực hiện một side effect.

## 14. Planned failover: quy trình chuyển site có kiểm soát

Một quy trình planned failover điển hình:

1. Phê duyệt change và thông báo cửa sổ chuyển đổi.
2. Xác minh site đích khỏe, đủ capacity và có artifact/config phù hợp.
3. Kiểm tra replication lag, transaction log và trạng thái dữ liệu.
4. Giảm hoặc dừng ghi mới theo maintenance plan nếu cần.
5. Chờ transaction đang chạy hoàn tất hoặc xử lý theo quy tắc.
6. Đồng bộ dữ liệu đến điểm chuyển đổi đã xác định.
7. Fencing hoặc thu hồi write authority ở site cũ.
8. Promote site đích và xác minh write authority.
9. Chuyển routing, queue ownership và scheduled jobs theo thứ tự.
10. Chạy smoke test kỹ thuật và giao dịch nghiệp vụ.
11. Theo dõi SLO, replication, error rate và data consistency.
12. Ghi nhận site role mới và giữ site cũ ở trạng thái standby/recovery.

Thứ tự thực tế phụ thuộc database và nền tảng. Với hệ thống dùng consensus hoặc managed database, thao tác promote có thể được thực hiện bởi dịch vụ điều phối. Runbook cần ghi rõ thao tác nào do nền tảng tự động thực hiện và bằng chứng nào xác nhận đã hoàn tất.

## 15. Unplanned failover: quyết định trong sự cố

Trong sự cố, không phải lúc nào cũng có thể drain site cũ hoặc xác minh trạng thái cuối cùng. Trước khi promote site dự phòng, cần đánh giá:

- Site cũ thực sự mất khả năng phục vụ hay chỉ mất kết nối từ một phía?
- Site cũ còn khả năng ghi vào database hoặc broker không?
- Site đích có dữ liệu đến transaction/log position nào?
- Replication có dừng trước khi nhận đủ log không?
- Có thể fence site cũ từ control plane hoặc storage không?
- RPO cho phép mức mất dữ liệu hiện tại không?
- Site đích có capacity và dependency để nhận traffic không?
- Có nguy cơ hai site cùng hoạt động độc lập không?

Nếu không thể chứng minh site cũ đã bị fence, promote site đích có thể tạo split brain. Cần dùng quy trình fencing đã thiết kế trước; không dựa vào suy đoán rằng site cũ “có vẻ đã chết”.

Nếu dữ liệu site đích chưa bắt kịp, người có thẩm quyền cần quyết định dựa trên RPO và tác động nghiệp vụ. Ghi rõ điểm phục hồi, giao dịch có thể mất và phương án đối soát sau khi site cũ được phục hồi.

## 16. Failback về site ban đầu

Failback là chuyển dịch vụ từ site dự phòng trở lại site ban đầu hoặc site được chọn làm primary dài hạn. Không nên thực hiện chỉ vì site cũ đã online.

Trước failback, cần:

- Xác minh nguyên nhân sự cố tại site cũ đã được khắc phục.
- Rebuild hoặc resync dữ liệu theo hướng đúng.
- Xác nhận site cũ không có dữ liệu phân nhánh cần hợp nhất.
- Đảm bảo chỉ có một write authority.
- Kiểm tra phiên bản và cấu hình tương thích.
- Kiểm thử capacity và dependency.
- Lập cửa sổ chuyển đổi và tiêu chí rollback.
- Thực hiện planned failover ngược theo runbook.

Trong thời gian site dự phòng là primary, dữ liệu mới có thể chỉ tồn tại ở site đó. Không được bật lại site cũ với quyền ghi cũ trước khi đồng bộ và fencing hoàn tất. Failback là một lần chuyển vai trò có kiểm soát, không phải thao tác bật lại máy.

## 17. Khi nào nên deploy trước, failover trước hoặc không kết hợp?

Quyết định phụ thuộc loại sự cố và mục tiêu:

| Tình huống | Hướng xử lý thường cân nhắc | Lý do |
|---|---|---|
| Site chính lỗi hạ tầng, app version vẫn tốt | Failover trước | Mục tiêu là khôi phục nơi phục vụ |
| Release lỗi ở mọi site nhưng hạ tầng khỏe | Rollback/forward-fix phiên bản | Chuyển site không sửa lỗi chung trong code |
| Site chính cần bảo trì có kế hoạch | Planned failover, sau đó bảo trì | Tách thay đổi vai trò khỏi thay đổi phần mềm |
| Standby chạy phiên bản không tương thích | Xác minh/đưa standby về version tương thích trước khi chuyển nếu còn thời gian | Tránh failover sang code không đọc được dữ liệu |
| Lỗi dữ liệu đã replicate sang standby | Dừng ghi, đánh giá phục hồi dữ liệu | Failover có thể mang theo dữ liệu hỏng |
| Control plane chung gặp lỗi | Đánh giá phạm vi control plane và site | Failover có thể không giúp nếu cả hai site phụ thuộc cùng control plane |
| Cần nâng cấp ứng dụng ở nhiều region | Phased deployment theo nhóm | Giới hạn blast radius của thay đổi phần mềm |

Trong incident nghiêm trọng, khôi phục availability có thể ưu tiên hơn nâng cấp phiên bản. Nhưng nếu site dự phòng đang chạy artifact đã biết là lỗi hoặc không tương thích, cần cân nhắc phương án phục hồi khác và nêu rõ rủi ro.

## 18. Không kết hợp hai thay đổi lớn nếu không cần thiết

Nếu cùng lúc đổi application version, schema, traffic routing và primary site, khi có lỗi sẽ khó biết nguyên nhân đến từ đâu. Có thể phát sinh nhiều biến số:

- Code mới có lỗi.
- Site đích có cấu hình khác.
- Replication chưa bắt kịp.
- DNS/routing chưa hội tụ.
- Client giữ session cũ.
- Schema không tương thích.
- Capacity tại site đích không đủ.

Khi có thể, tách deployment và failover thành các thay đổi có checkpoint riêng. Ví dụ: xác minh standby có phiên bản tương thích trước; thực hiện failover; quan sát ổn định; sau đó mới phát hành version mới theo rollout plan. Nếu mục tiêu kinh doanh đòi hỏi kết hợp, cần một runbook tích hợp có dependency, guardrail và rollback cho từng bước.

## 19. Capacity và dependency tại site dự phòng

Một standby chỉ có thể nhận traffic nếu đủ tài nguyên và các dependency cần thiết hoạt động. Kiểm tra:

- CPU, memory, storage và network throughput.
- Số replica hoặc worker có thể khởi chạy.
- Database connection budget.
- Queue broker và consumer capacity.
- Cache size và warm-up.
- DNS, certificate và network path.
- Identity provider và secret manager.
- Rate limit của dịch vụ bên ngoài.
- Object storage và file access.
- Monitoring, logging và tracing.

Một site dự phòng có thể được thiết kế với capacity thấp hơn site chính để tiết kiệm chi phí. Khi failover, cần biết nó có thể phục vụ toàn bộ tải, chỉ một phần tải hay chỉ các chức năng ưu tiên. Nếu không đủ capacity, phải có load shedding, queueing hoặc traffic prioritization.

Diễn tập failover ở tải đại diện để đo thời gian scale up và xác nhận dependency không bị connection storm. Đừng chỉ kiểm tra một endpoint health nhẹ.

## 20. Dữ liệu, queue và side effects khi đổi site

Failover có thể ảnh hưởng nhiều dạng state:

- Database transaction và log.
- Message queue, consumer offset và dead-letter queue.
- Object storage và file metadata.
- Cache và session.
- Scheduled jobs và distributed locks.
- Search index và read model.
- Payment hoặc notification provider.
- Event stream và replication checkpoint.

Một message đã được consumer ở site cũ xử lý nhưng offset chưa replicate có thể được xử lý lại tại site mới. Cần idempotency key, deduplication và reconciliation. Một payment request có thể đã được nhà cung cấp xử lý dù site cũ không nhận được response; không gửi lại mù quáng.

Sau failover, cần đối soát trạng thái nghiệp vụ và xử lý side effect theo quy trình bù trừ. Chuyển traffic không hoàn tác giao dịch đã thực hiện ở hệ thống ngoài.

## 21. Observability cần phân biệt site và version

Dashboard toàn cầu cần cho biết đồng thời site role và application revision. Nên gắn telemetry với:

- Site/region/cell.
- Application version và artifact digest.
- Configuration revision.
- Site role và write authority.
- Deployment ID hoặc failover event ID.
- Traffic share và routing destination.
- Replication lag hoặc log position.
- Dependency và business transaction type.

Khi failover, tạo event rõ ràng gồm thời điểm, site nguồn, site đích, lý do, người hoặc automation khởi tạo và trạng thái dữ liệu. Khi deploy, tạo event riêng với artifact digest và revision.

Cần cảnh báo khi hai site cùng báo primary, site không mong muốn nhận ghi, replication lag vượt ngưỡng, traffic còn đến site đã fence hoặc revision không tương thích xuất hiện trong cùng topology.

## 22. Quy trình deployment nhiều site khi không có sự cố

Một kế hoạch nâng cấp bình thường có thể gồm:

1. Chọn artifact digest và xác minh provenance.
2. Kiểm tra version compatibility giữa các site và consumer.
3. Chuẩn bị schema theo expand-and-contract nếu cần.
4. Xác minh standby đang khỏe và replication ổn định.
5. Deploy đến nhóm canary theo site hoặc cell.
6. Kiểm tra health, business metrics và dependency.
7. Mở rộng theo từng nhóm, giữ capacity và version compatibility.
8. Xác minh tất cả site đã chạy revision mong muốn.
9. Cập nhật release manifest và trạng thái standby.
10. Giữ rollback target trong thời hạn chính sách.

Trong quá trình này, không cần failover chỉ vì một site đã được nâng cấp. Traffic có thể tiếp tục phục vụ tại primary hiện tại trong khi các site khác được cập nhật, miễn là các phiên bản cùng tồn tại tương thích.

## 23. Runbook failover tham khảo

Một runbook cần được tùy chỉnh theo database, orchestrator, network và business process. Cấu trúc tham khảo:

### Trước khi promote

- Xác định site chính và site đích.
- Kiểm tra health và capacity của site đích.
- Xác định replication position và RPO dự kiến.
- Dừng hoặc fence write authority ở site cũ.
- Xác minh không có writer khác đang hoạt động.
- Xác định queue, scheduler và job ownership.

### Khi chuyển vai trò

- Promote database hoặc data service theo cơ chế được hỗ trợ.
- Cấp write authority cho site đích.
- Chuyển queue consumer và scheduled jobs.
- Cập nhật routing và traffic weights.
- Kiểm tra DNS/routing convergence.
- Chạy smoke test và giao dịch kiểm tra có kiểm soát.

### Sau khi chuyển

- Theo dõi latency, errors, capacity và business outcomes.
- Đối soát transaction và message.
- Ghi site role, version, config và replication state.
- Giữ site cũ bị fence ở trạng thái recovery.
- Mở incident follow-up nếu RPO, RTO hoặc data consistency bị vi phạm.

Không dùng checklist chung để thay thế lệnh cụ thể và thứ tự của nền tảng. Mỗi thao tác promote/fence phải có tiêu chí xác minh và cách xử lý nếu lệnh thất bại giữa chừng.

## 24. Ví dụ: failover không đồng nghĩa nâng cấp phiên bản

Giả sử site North đang phục vụ với application version 12. Site South là standby và cũng chạy version 12. Database được replicate bất đồng bộ; replication lag thường dưới một phút. Một sự cố network làm North mất kết nối với phần lớn người dùng nhưng có thể vẫn kết nối được database nội bộ.

Nhóm không nên lập tức bật South và để cả hai site ghi. Quy trình cần:

1. Xác định North mất khả năng phục vụ từ góc nhìn người dùng.
2. Kiểm tra North còn write path hay không.
3. Fence North hoặc xác minh cơ chế quorum đã thu hồi quyền ghi.
4. Đọc replication position tại South và ước lượng dữ liệu có thể mất.
5. Quyết định failover theo RPO và chính sách incident.
6. Promote South thành primary.
7. Chuyển traffic và các worker/scheduler cần thiết sang South.
8. Chạy kiểm tra API và giao dịch nghiệp vụ.
9. Theo dõi South ở version 12 cho đến khi dịch vụ ổn định.
10. Sau khi North được sửa, resync dữ liệu và chuẩn bị failback theo planned procedure.

Version 12 vẫn là phiên bản đang chạy. Nếu nhóm muốn sửa một lỗi phần mềm, đó sẽ là deployment riêng sau khi failover ổn định và tương thích được xác nhận.

## 25. Ví dụ: deployment theo nhóm có standby

Một dịch vụ chạy ở hai region với primary North và standby South. Nhóm muốn nâng version 20 lên version 21.

Kế hoạch có thể là:

1. Xác minh version 21 tương thích với schema hiện tại và version 20.
2. Kiểm tra South có thể tiếp quản trong khi một số site chạy version 21.
3. Deploy version 21 đến một cell canary tại North.
4. Quan sát latency, error, transaction success và replication.
5. Nếu đạt, mở rộng version 21 trong North theo từng batch.
6. Nâng South theo cùng artifact digest, vẫn giữ vai trò standby nếu policy cho phép.
7. Xác minh version skew đã được loại bỏ và failover drill đạt.
8. Cập nhật release manifest cho cả hai site.

Nếu South không thể nâng cấp trong cửa sổ đó, phải ghi rõ phiên bản cũ có được hỗ trợ khi failover hay không và thời hạn version skew. Không tuyên bố DR sẵn sàng nếu site dự phòng chạy code không tương thích với schema hoặc dữ liệu mới.

## 26. Các lỗi thường gặp

**Coi đổi DNS là failover hoàn chỉnh:** site cũ có thể vẫn ghi dữ liệu hoặc chạy worker.

**Coi failover là deployment:** chuyển site không sửa regression trong artifact.

**Nâng version và chuyển primary cùng lúc không có checkpoint:** khó xác định nguyên nhân khi sự cố xuất hiện.

**Không fence site cũ:** tạo split brain và ghi dữ liệu phân nhánh.

**Không kiểm tra replication lag:** site đích có thể thiếu giao dịch gần nhất.

**Standby trôi version:** khi cần failover, code hoặc dependency không tương thích.

**Chỉ kiểm tra health endpoint:** không phát hiện lỗi transaction, queue hoặc side effect.

**Không kiểm tra capacity:** site dự phòng hoạt động nhưng không chịu được tải.

**Failback quá sớm:** site cũ chưa resync hoặc chưa xử lý conflict.

**Không chuyển scheduler/consumer:** hai site cùng chạy job hoặc không site nào xử lý.

**Dashboard chỉ hiển thị trạng thái toàn cầu:** không biết site nào đang primary và revision nào đang chạy.

## 27. Checklist trước deployment và failover

Trước deployment nhiều site:

- [ ] Artifact digest và provenance đã được xác minh.
- [ ] Version compatibility giữa site, client, consumer và schema đã được đánh giá.
- [ ] Configuration revision theo site được quản lý.
- [ ] Canary group và guardrail được định nghĩa.
- [ ] Capacity đủ trong quá trình rolling update.
- [ ] Standby đã được kiểm tra và có version tương thích.
- [ ] Rollback target và release manifest được lưu.

Trước failover:

- [ ] Site nguồn và site đích được xác định.
- [ ] Trigger và quyền quyết định failover rõ ràng.
- [ ] Replication state, lag và RPO được đánh giá.
- [ ] Có cơ chế fencing và xác minh write authority.
- [ ] Capacity, dependency và network của site đích đủ.
- [ ] Routing, queue, scheduler và worker ownership có kế hoạch.
- [ ] Smoke test kỹ thuật và nghiệp vụ sẵn sàng.
- [ ] RTO và người trực đã được xác định.

Sau failover:

- [ ] Chỉ site được chỉ định có write authority.
- [ ] Traffic thực tế đi đến site đích.
- [ ] Data consistency và transaction được đối soát.
- [ ] Queue, consumer và scheduled job hoạt động đúng.
- [ ] Site cũ được fence và ở trạng thái recovery.
- [ ] Site role, application version và config revision được ghi nhận.
- [ ] Có kế hoạch resync và failback nếu cần.

Sau failback hoặc hoàn tất release:

- [ ] Không còn split brain hoặc replication divergence.
- [ ] Các site chạy phiên bản và cấu hình được phê duyệt.
- [ ] Capacity và SLO ổn định.
- [ ] Artifact lỗi và trạng thái tạm được quản lý theo retention.
- [ ] Timeline, quyết định và kết quả diễn tập được lưu.
- [ ] Rủi ro còn lại có owner.

## Kết luận

Cập nhật phiên bản thay đổi phần mềm hoặc cấu hình đang chạy; failover thay đổi site hoặc thành phần đang giữ vai trò phục vụ. Hai thao tác có thể phối hợp nhưng không thay thế nhau. Một site dự phòng khỏe về hạ tầng vẫn có thể không tương thích với version hoặc schema hiện tại; một deployment thành công cũng không chứng minh khả năng DR.

Hệ thống nhiều site cần quản lý riêng application revision, configuration revision, site role, traffic state, write authority và replication state. Planned failover cần đồng bộ và chuyển vai trò có kiểm soát; unplanned failover cần đánh giá RPO, fencing và nguy cơ split brain. Sau khi chuyển site, phải xác minh dữ liệu, routing, worker và nghiệp vụ. Khi cần deploy cùng failover, hãy tách checkpoint và ghi rõ thứ tự để giảm số biến thay đổi đồng thời, giữ khả năng điều tra và phục hồi.
