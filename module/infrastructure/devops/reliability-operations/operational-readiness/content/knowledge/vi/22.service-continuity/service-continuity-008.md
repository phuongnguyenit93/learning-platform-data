# Đo RTO, RPO thực tế và ghi nhận khoảng thiếu

Khi một dịch vụ bị gián đoạn, câu hỏi quan trọng không chỉ là hệ thống đã hoạt động trở lại hay chưa. Nhóm cần biết mất bao lâu để khôi phục dịch vụ ở mức nghiệp vụ chấp nhận được, dữ liệu được phục hồi đến thời điểm nào, những giao dịch nào có thể bị mất hoặc phải phát lại, và kết quả có đáp ứng cam kết liên tục dịch vụ hay không. Một kế hoạch ghi RTO là 2 giờ và RPO là 15 phút không chứng minh rằng hệ thống có thể đạt được các mục tiêu đó. Chỉ số cần được đo qua sự cố thật hoặc bài kiểm thử phục hồi có phạm vi, mốc thời gian và bằng chứng rõ ràng.

**Recovery Time Objective (RTO)** là khoảng thời gian mục tiêu tối đa để khôi phục một dịch vụ, hệ thống hoặc quy trình nghiệp vụ về mức hoạt động đã thỏa thuận sau khi xảy ra gián đoạn. **Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa có thể chấp nhận, biểu thị bằng khoảng thời gian dữ liệu mà tổ chức có thể phải tái tạo sau sự cố. RTO nói về thời gian khôi phục; RPO nói về điểm dữ liệu có thể phục hồi.

**Actual RTO** là thời gian thực tế đã trôi qua từ mốc bắt đầu gián đoạn được định nghĩa đến khi dịch vụ đạt tiêu chí khôi phục đã thống nhất. **Actual RPO** là khoảng cách dữ liệu thực tế giữa thời điểm gián đoạn và điểm dữ liệu nhất quán mới nhất có thể phục hồi, được xác minh bằng log, sequence hoặc đối soát nghiệp vụ. Cần phân biệt actual RPO với tuổi của bản backup gần nhất: một bản backup cũ không nhất thiết có nghĩa toàn bộ dữ liệu sau thời điểm đó đã mất nếu có transaction log, replication hoặc nguồn dữ liệu khác; ngược lại, một replica có timestamp mới chưa chắc chứa dữ liệu đã commit nhất quán.

Trong Operational Readiness Review (ORR), nhóm cần đưa ra bằng chứng cho thấy mục tiêu RTO/RPO được phê duyệt bởi business owner, kiến trúc có khả năng đáp ứng, quy trình khôi phục đã được thử, actual RTO/RPO được đo theo ranh giới rõ ràng và mọi khoảng thiếu đều có owner cùng kế hoạch xử lý. Một con số trong tài liệu thiết kế không đủ để chứng minh năng lực phục hồi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc đo RTO/RPO là một phần của đánh giá liên tục dịch vụ. Nó liên kết phân tích tác động nghiệp vụ, backup/restore, replication, failover, dependency, vận hành và quyết định có thể đưa dịch vụ vào production ở mức rủi ro nào.

## 1. Phân biệt RTO, RPO và các mốc liên tục dịch vụ

Các khái niệm có liên quan nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Cách hiểu |
|---|---|---|
| RTO | Dịch vụ phải được khôi phục trong bao lâu? | Mục tiêu thời gian khôi phục sau gián đoạn |
| Actual RTO | Thực tế mất bao lâu? | Thời gian đo được từ mốc bắt đầu đến tiêu chí khôi phục |
| RPO | Có thể chấp nhận mất dữ liệu của bao lâu? | Giới hạn điểm phục hồi dữ liệu |
| Actual RPO | Thực tế có thể mất dữ liệu của bao lâu? | Khoảng cách đến điểm dữ liệu nhất quán cuối cùng được phục hồi |
| MTPD/MAO | Nghiệp vụ có thể chịu gián đoạn tối đa bao lâu? | Giới hạn chịu đựng trước khi tác động trở nên không chấp nhận được |
| WRT | Sau khi hệ thống chạy lại, cần bao lâu để xử lý tồn đọng và ổn định nghiệp vụ? | Work Recovery Time |
| RTA | Thời gian phục hồi thực tế | Thuật ngữ tổ chức có thể dùng để chỉ actual recovery time; phải định nghĩa rõ |
| MBCO | Mức hoạt động tối thiểu cần duy trì | Minimum Business Continuity Objective |
| Service restoration level | Khôi phục đến mức chức năng nào? | Có thể là read-only, degraded hoặc full service |

RTO thường phải nhỏ hơn MTPD/MAO để còn thời gian cho kiểm tra, xử lý tồn đọng và phục hồi quy trình nghiệp vụ. Nếu tổ chức dùng RTO cho thời điểm kỹ thuật sẵn sàng và WRT cho thời gian khôi phục nghiệp vụ, cần ghi riêng cả hai. Không cộng hoặc bỏ WRT tùy ý để làm số liệu đẹp hơn.

### Ví dụ

Một dịch vụ xử lý đơn hàng có:
- MTPD: 6 giờ.
- RTO: 2 giờ để khôi phục khả năng nhận và xử lý đơn ở mức tối thiểu.
- WRT: 1 giờ để đối soát hàng đợi, xác minh đơn và xử lý tồn đọng.
- RPO: 10 phút cho dữ liệu đơn hàng đã xác nhận.

Nếu actual RTO là 2 giờ 40 phút, dịch vụ đã vượt mục tiêu RTO 40 phút. Nếu WRT mất thêm 1 giờ 20 phút, nghiệp vụ hoàn tất phục hồi sau 4 giờ, vẫn nằm trong MTPD 6 giờ nhưng đã vi phạm mục tiêu kỹ thuật 2 giờ. Không được báo "đạt RTO" chỉ vì toàn bộ nghiệp vụ phục hồi trước MTPD.

## 2. Mốc bắt đầu đo actual RTO

Ranh giới bắt đầu phải được định nghĩa trước để các lần đo có thể so sánh.

Một số mốc có thể được dùng:
- T_impact: thời điểm dịch vụ bắt đầu không đáp ứng tiêu chí phục vụ.
- T_detected: thời điểm monitoring hoặc người dùng phát hiện.
- T_declared: thời điểm incident/disaster được tuyên bố.
- T_recovery_started: thời điểm nhóm bắt đầu hành động phục hồi.
- T_service_restored: thời điểm dịch vụ đạt tiêu chí khôi phục.
- T_business_validated: thời điểm business owner xác nhận quy trình nghiệp vụ có thể tiếp tục.

Đối với đo lường khả năng chịu gián đoạn của dịch vụ, actual RTO thường nên tính từ thời điểm tác động bắt đầu (T_impact) đến thời điểm đạt mức khôi phục đã định. Nếu policy định nghĩa mốc khác, phải ghi rõ và giữ nhất quán. Không tự lấy T_declared làm điểm bắt đầu nếu việc phát hiện hoặc tuyên bố bị chậm, vì cách đó che khuất thời gian dịch vụ đã bị gián đoạn.

Ví dụ:
- Dịch vụ bắt đầu lỗi lúc 09:00.
- Monitoring phát hiện lúc 09:04.
- Incident được tuyên bố lúc 09:12.
- Nhóm bắt đầu restore lúc 09:20.
- Service đạt tiêu chí khôi phục lúc 11:05.

Nếu mốc bắt đầu là T_impact, actual RTO là 2 giờ 05 phút. Nếu tính từ lúc tuyên bố incident, kết quả chỉ là 1 giờ 53 phút và bỏ qua 12 phút tác động trước khi tuyên bố. Hồ sơ cần giữ đủ mọi mốc để phân tích detection và mobilization riêng.

### Xác định thời điểm gián đoạn

Với sự cố đột ngột, mốc có thể dựa trên telemetry, health check, transaction failure hoặc user impact. Với sự cố tiến triển từ từ, cần quy tắc xác định lúc dịch vụ vượt ngưỡng không chấp nhận được. Với disaster test, mốc bắt đầu là thời điểm inject/failover được kích hoạt theo kịch bản, không phải lúc người quan sát bắt đầu ghi chép.

Không thay đổi mốc bắt đầu sau sự cố chỉ để kết quả phù hợp mục tiêu. Nếu có nhiều cách diễn giải, lưu cả timestamp gốc, phương pháp xác định và độ không chắc chắn.

## 3. Xác định tiêu chí dịch vụ được khôi phục

"Server up" hoặc "process running" không đồng nghĩa dịch vụ đã được khôi phục. Tiêu chí kết thúc actual RTO cần phản ánh mức dịch vụ đã cam kết.

Có thể yêu cầu:
- Endpoint quan trọng trả lời health check.
- Luồng đăng nhập và xác thực hoạt động.
- Người dùng thực hiện được giao dịch quan trọng.
- Database chấp nhận read/write theo mức dịch vụ yêu cầu.
- Queue và worker xử lý được backlog trong giới hạn.
- Dữ liệu nhất quán và không có corruption chưa xử lý.
- Dependency bắt buộc kết nối được.
- Traffic đã chuyển sang site/region phục hồi.
- Monitoring, alerting và audit log hoạt động.
- Error rate, latency và throughput nằm trong ngưỡng chấp nhận.
- Business owner xác nhận quy trình tối thiểu hoạt động.

### Các mức khôi phục

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Infrastructure available | Hạ tầng đã khởi động | VM/node/database process chạy |
| Technical service restored | Endpoint và dependency kỹ thuật hoạt động | API trả lời và kết nối database thành công |
| Minimum service restored | Chức năng nghiệp vụ tối thiểu có thể sử dụng | Đọc đơn hàng và tạo đơn mới |
| Full service restored | Toàn bộ chức năng quan trọng hoạt động | Thanh toán, báo cáo, tích hợp và batch trở lại |
| Business stabilized | Tồn đọng đã xử lý và hoạt động ổn định | Queue được drain, đối soát hoàn tất |

Tổ chức cần chọn một mức làm RTO completion criterion cho từng service/tier. Có thể báo thêm thời gian đạt full service và business stabilized. Nếu chỉ đo đến khi infrastructure available, phải gọi đúng tên metric, không trình bày nó như actual RTO của nghiệp vụ.

## 4. Xác định điểm bắt đầu và điểm kết thúc cho actual RPO

RPO là mục tiêu về dữ liệu, vì vậy phải xác định:
- Dữ liệu nào nằm trong phạm vi.
- Thao tác nào được xem là đã commit.
- Mốc thời gian hoặc sequence nào được phục hồi.
- Dữ liệu phải nhất quán giữa những hệ thống nào.
- Nguồn bằng chứng nào chứng minh điểm phục hồi.
- Cách xử lý giao dịch đang in-flight khi xảy ra sự cố.

Giả sử sự cố làm dừng hệ thống lúc 10:00. Sau phục hồi, nhóm xác minh dữ liệu nhất quán mới nhất tương ứng với 09:52. Actual RPO theo thời gian là 8 phút. Nếu RPO target là 5 phút, khoảng thiếu là 3 phút.

Công thức tham khảo:

\[
\text{Actual RPO} = T_{\text{disruption}} - T_{\text{latest consistent recoverable point}}
\]

Công thức chỉ có ý nghĩa khi hai mốc dùng cùng một trục thời gian và điểm phục hồi đã được xác minh. Với hệ thống event-sourced hoặc transaction log, sequence/offset cuối cùng có thể chính xác hơn timestamp. Với nhiều database hoặc service, phải kiểm tra tính nhất quán xuyên hệ thống thay vì chỉ nhìn một timestamp.

### Vì sao backup timestamp không đủ?

- Backup có thể được tạo lúc 09:00 nhưng transaction log cho phép phục hồi đến 09:58.
- Snapshot có thể mang timestamp 09:59 nhưng chưa bao gồm transaction đã được xác nhận với người dùng.
- Replica có thể nhận dữ liệu mới nhưng chưa đảm bảo commit đồng bộ với các bảng liên quan.
- Một hệ thống có thể phục hồi đến 09:58 trong khi ledger hoặc payment provider đã ghi nhận giao dịch đến 10:00.
- Dữ liệu có thể có mặt nhưng không thể giải mã do thiếu key hoặc metadata.

Actual RPO phải dựa trên dữ liệu có thể sử dụng và đối soát được, không chỉ dựa trên timestamp của file hoặc replica.

## 5. Định nghĩa actual RPO theo dữ liệu nghiệp vụ

Với mỗi loại dữ liệu, cần xác định thế nào là "được bảo toàn":
- Đã nhận request hay đã commit transaction?
- Đã ghi database hay đã phát event?
- Đã trả success cho client hay đang chờ downstream?
- Đã ghi vào ledger hay mới có trong cache?
- Có cần bảo toàn thứ tự event?
- Có thể tái tạo từ hệ thống nguồn hoặc event log không?

Ví dụ, API trả HTTP 200 sau khi ghi vào primary database. Nếu RPO được cam kết cho giao dịch đã xác nhận, điểm phục hồi phải bao gồm mọi giao dịch đã được xác nhận thành công, hoặc phải có cơ chế replay/đối soát để khôi phục chúng. Không thể gọi dữ liệu mất là "chưa commit" nếu khách hàng đã nhận xác nhận.

### Transaction ledger và sequence

Đối với dữ liệu giao dịch, có thể ghi:
- Transaction ID cuối cùng được xác nhận trước sự cố.
- Commit timestamp hoặc database log sequence number.
- Event offset/partition.
- Replication acknowledgment.
- Checkpoint cuối cùng.
- Transaction cuối cùng được phục hồi.
- Transaction cuối cùng được replay và xác minh.

Nếu dữ liệu đã được xác nhận nhưng không xuất hiện sau restore, cần lập danh sách transaction bị thiếu và xác định khả năng replay từ source of truth. Nếu replay thành công và tạo trạng thái tương đương, tổ chức có thể ghi nhận "không mất dữ liệu cuối cùng" nhưng vẫn phải ghi thời gian phục hồi và khoảng trễ replay; không che giấu gap ban đầu.

## 6. Phân biệt RPO theo thời gian với số lượng dữ liệu bị mất

RPO thường được diễn đạt bằng thời gian, nhưng người dùng nghiệp vụ có thể cần biết số bản ghi hoặc giao dịch bị ảnh hưởng.

Nên ghi cả:
- Temporal data gap: khoảng thời gian giữa sự cố và điểm phục hồi.
- Missing committed records: số giao dịch đã xác nhận nhưng không có trong recovered state.
- Replayed records: số giao dịch được tái tạo.
- Duplicate/reconciliation findings: bản ghi trùng hoặc lệch cần xử lý.
- Irrecoverable loss: dữ liệu không thể khôi phục từ bất kỳ nguồn hợp lệ nào.
- Business impact: khách hàng, đơn hàng, số dư hoặc báo cáo bị ảnh hưởng.

Actual RPO bằng 5 phút không có nghĩa luôn mất đúng 5 phút dữ liệu. Trong 5 phút đó có thể không có giao dịch nào; hoặc có hàng nghìn giao dịch. Vì vậy cần đo temporal gap và đối soát dữ liệu thực tế.

## 7. Chọn RTO/RPO theo business impact

Không chọn RTO/RPO chỉ theo khả năng của công nghệ hoặc một giá trị mặc định cho toàn module. Business Impact Analysis (BIA) xác định quy trình nào quan trọng, tác động tăng theo thời gian ra sao và mức gián đoạn tối đa có thể chịu.

Cần xem xét:
- Doanh thu và giao dịch bị mất.
- Tác động đến khách hàng và người dùng.
- Nghĩa vụ hợp đồng và regulator.
- Tác động an toàn hoặc vận hành vật lý.
- Tính toàn vẹn dữ liệu và đối soát.
- Dependency với đối tác hoặc hệ thống khác.
- Thời gian cao điểm, ngày chốt sổ và kỳ nghiệp vụ.
- Khả năng workaround thủ công.
- Nguồn lực và chi phí phục hồi.
- Tác động tích lũy nếu nhiều dịch vụ cùng gián đoạn.

RTO/RPO phải được business owner chấp thuận. Service owner và platform team đánh giá tính khả thi, chi phí và bằng chứng. Nếu mục tiêu không thể đạt với kiến trúc hiện tại, cần thay đổi thiết kế hoặc ghi nhận khoảng thiếu trước go-live.

### Không dùng cùng mục tiêu cho mọi thành phần

Một ứng dụng có thể có:
- API đặt hàng: RTO 30 phút, RPO 5 phút.
- Báo cáo lịch sử: RTO 8 giờ, RPO 24 giờ.
- Search index: RTO 2 giờ, RPO 1 giờ nếu có thể rebuild từ nguồn dữ liệu chuẩn.
- Audit ledger: RTO 1 giờ, RPO gần bằng 0 theo yêu cầu nghiệp vụ.

Các con số trên chỉ là ví dụ. Phải dựa vào BIA và cam kết thực tế. Nếu các thành phần có dependency, RTO toàn dịch vụ có thể bị chi phối bởi thành phần phục hồi chậm nhất hoặc bởi thứ tự phục hồi.

## 8. RTO/RPO theo service tier và data tier

Phân tầng giúp đầu tư khả năng phục hồi đúng mức.

Ví dụ:

| Tier | Mức quan trọng | Ví dụ yêu cầu |
|---|---|---|
| Tier 0 | Hệ thống nền tảng thiết yếu | Phục hồi nhanh, dữ liệu nhất quán nghiêm ngặt |
| Tier 1 | Quy trình nghiệp vụ trọng yếu | RTO/RPO thấp, DR đã diễn tập |
| Tier 2 | Dịch vụ quan trọng nhưng có workaround | RTO/RPO trung bình, backup/restore đã kiểm thử |
| Tier 3 | Dịch vụ hỗ trợ hoặc ít cấp thiết | Có thể chấp nhận phục hồi chậm hơn |

Tên tier và ngưỡng do tổ chức định nghĩa. Không mặc định Tier 0 phải có cùng con số ở mọi doanh nghiệp.

Data tier cũng cần riêng:
- Transactional/ledger data.
- Customer profile.
- Configuration and secrets.
- Audit logs.
- Analytics/warehouse.
- Search/cache/index.
- Static assets.

Một cache có thể được tái tạo; ledger có thể không. RPO cho cache không nên được dùng làm đại diện cho RPO của dữ liệu giao dịch.

## 9. Dependency ảnh hưởng đến RTO/RPO

Một service có thể phụ thuộc database, identity provider, DNS, KMS, queue, object storage, network, external API và đội vận hành. Khôi phục ứng dụng nhanh nhưng dependency chưa sẵn sàng thì service chưa thể phục hồi.

Vẽ recovery dependency map:
- Thành phần cần phục hồi trước.
- Data source và backup source.
- Key management và certificate.
- Network route, DNS và identity.
- Queue, stream và consumer.
- External provider.
- Monitoring và incident communication.
- Người có quyền thực hiện failover hoặc restore.

### Ví dụ dependency sequence

~~~mermaid
flowchart TD
    A[Declare recovery event] --> B[Restore network and identity]
    B --> C[Restore KMS and secrets access]
    C --> D[Recover database and transaction logs]
    D --> E[Recover queue and object storage]
    E --> F[Start application and workers]
    F --> G[Validate data and dependencies]
    G --> H[Shift traffic]
    H --> I[Observe and stabilize]
~~~

Đây là ví dụ thứ tự; kiến trúc thực tế có thể khác. Cần kiểm tra dependency vòng, ví dụ restore database cần secret từ KMS trong khi KMS lại phụ thuộc identity service. Nếu các thành phần phục hồi lẫn nhau, cần quy trình bootstrap riêng.

## 10. Tách actual RTO thành các giai đoạn để tìm nguyên nhân

Tổng actual RTO cho biết kết quả, nhưng chưa giải thích thời gian bị tiêu tốn ở đâu. Ghi các stage:

| Giai đoạn | Mốc bắt đầu/kết thúc | Điều cần đo |
|---|---|---|
| Detection | T_impact đến T_detected | Thời gian phát hiện |
| Declaration | T_detected đến T_declared | Thời gian phân loại và tuyên bố |
| Mobilization | T_declared đến recovery team ready | Thời gian tập hợp người, quyền và bridge |
| Decision | Recovery team ready đến phương án được chọn | Thời gian đánh giá và phê duyệt |
| Infrastructure recovery | Bắt đầu restore đến hạ tầng sẵn sàng | Compute, network, storage |
| Data recovery | Bắt đầu data restore đến điểm dữ liệu được xác minh | Restore, replay, replication |
| Application recovery | Start application đến health checks đạt | Config, dependency, workers |
| Validation | Technical recovery đến service/business validation | Integrity, smoke test, transaction test |
| Traffic restoration | Validation đến traffic cutover | DNS, routing, load balancer |
| Stabilization | Traffic cutover đến ổn định | Backlog, latency, error rate |

Các stage có thể chạy song song. Nếu cộng tất cả duration có thể vượt actual RTO; cần lưu start/end và quan hệ phụ thuộc, sau đó xác định critical path. Tổng actual RTO là thời gian trên critical path từ mốc bắt đầu đến tiêu chí kết thúc, không phải tổng số giờ công của tất cả nhóm.

### Ví dụ phân tích

Nếu actual RTO là 150 phút:
- Detection: 5 phút.
- Declaration/mobilization: 25 phút.
- Decision/approval: 20 phút.
- Infrastructure/data recovery critical path: 65 phút.
- Application validation: 20 phút.
- Traffic cutover và stabilization: 15 phút.

Tổng theo các giai đoạn tuần tự là 150 phút. Nếu database restore và network preparation chạy song song, cần dùng timeline để tránh cộng thời gian hai nhánh. Khoảng thiếu so với RTO target 120 phút là 30 phút; phân tích stage cho thấy có thể giảm thời gian ở mobilization, approval hoặc restore.

## 11. Công thức đo actual RTO và gap

Khi đã thống nhất mốc bắt đầu và kết thúc:

\[
\text{Actual RTO} = T_{\text{service restored}} - T_{\text{impact}}
\]

\[
\text{RTO Gap} = \text{Actual RTO} - \text{RTO Target}
\]

Diễn giải:
- Gap ≤ 0: đạt hoặc tốt hơn mục tiêu.
- Gap > 0: vượt mục tiêu; cần ghi nhận breach và phân tích nguyên nhân.
- Không đủ timestamp hoặc tiêu chí kết thúc: measurement inconclusive, không tự kết luận pass.

Ví dụ:
- RTO target: 120 phút.
- T_impact: 08:15 UTC.
- T_service_restored: 10:42 UTC.
- Actual RTO: 147 phút.
- RTO gap: +27 phút.

Không làm tròn xuống để biến 147 thành 120. Nếu có sai số timestamp, ghi độ không chắc chắn và dùng cách đánh giá thận trọng.

## 12. Công thức đo actual RPO và gap

Với mốc sự cố và điểm dữ liệu nhất quán cuối cùng:

\[
\text{Actual RPO} = T_{\text{impact}} - T_{\text{latest consistent point}}
\]

\[
\text{RPO Gap} = \text{Actual RPO} - \text{RPO Target}
\]

Ví dụ:
- RPO target: 10 phút.
- T_impact: 14:00 UTC.
- Latest consistent recoverable point: 13:47 UTC.
- Actual RPO: 13 phút.
- RPO gap: +3 phút.

Nếu actual RPO bằng 4 phút và target 10 phút, gap là -6 phút; hệ thống đạt mục tiêu với dư địa 6 phút.

Khi có sequence/offset:
- Ghi sequence cuối cùng đã commit trước sự cố.
- Ghi sequence cuối cùng được phục hồi và xác minh.
- Xác định các sequence bị thiếu hoặc chưa rõ trạng thái.
- Đối chiếu transaction ledger và nguồn phát sinh.
- Chỉ quy đổi ra thời gian khi timestamp/ordering có ý nghĩa và đồng hồ được đồng bộ.

Nếu transaction cuối cùng trước sự cố không được phục hồi nhưng transaction trước đó có timestamp trùng nhau, không thể chỉ dựa trên timestamp để kết luận. Sequence ID và ledger thường cung cấp bằng chứng tốt hơn.

## 13. Ví dụ đo RTO/RPO end-to-end

Giả sử một dịch vụ xử lý thanh toán có mục tiêu:
- RTO: 90 phút.
- RPO: 5 phút.

Sự cố giả lập:
- 02:00:00 UTC: primary region mất kết nối, giao dịch không thể hoàn tất.
- 02:03:00: monitoring phát hiện.
- 02:10:00: incident commander tuyên bố recovery.
- 02:18:00: nhóm DR sẵn sàng.
- 02:25:00: bắt đầu failover database.
- 02:55:00: database replica được promote.
- 03:05:00: application instances khởi động.
- 03:18:00: smoke test đạt.
- 03:27:00: business transaction test và reconciliation đạt.
- 03:32:00: traffic chuyển sang region phục hồi, dịch vụ đạt tiêu chí minimum service.

Actual RTO từ 02:00 đến 03:32 là 92 phút. RTO gap là +2 phút, tức không đạt target 90 phút.

Giả sử điểm dữ liệu nhất quán cuối cùng được xác minh là 01:58:30 UTC. Actual RPO là 1 phút 30 giây, dưới target 5 phút, đạt RPO. Tuy nhiên nhóm vẫn phải đối soát các transaction trong khoảng cuối cùng, xác định có giao dịch nào đã được xác nhận nhưng không có trong recovered state hay không.

Kết quả:
- RTO: fail 2 phút.
- RPO: pass với dư địa 3 phút 30 giây.
- Dữ liệu: cần lưu transaction reconciliation evidence.
- Remediation: giảm thời gian failover hoặc mobilization để có buffer.
- ORR: không được ghi chung "DR test pass"; phải ghi riêng kết quả RTO, RPO và data integrity.

## 14. Đo bằng timestamp đáng tin cậy

Đo lường RTO/RPO phụ thuộc chất lượng timestamp. Đồng hồ lệch có thể tạo kết quả sai, đặc biệt khi so sánh giữa region, database, queue và provider.

Yêu cầu:
- Dùng UTC cho event record và log liên hệ nhiều hệ thống.
- Đồng bộ clock bằng NTP/PTP hoặc dịch vụ thời gian được quản lý.
- Ghi nguồn timestamp và clock domain.
- Lưu độ lệch clock ước tính nếu có.
- Giữ cả wall-clock timestamp và monotonic duration khi phù hợp.
- Tránh tính duration từ đồng hồ máy khác nhau nếu chưa hiệu chỉnh.
- Ghi timezone khi hiển thị cho người vận hành.
- Xử lý daylight saving time khi quy đổi lịch.
- Không sửa timestamp gốc; nếu hiệu chỉnh, lưu cả giá trị gốc và corrected value.

Một log có timestamp 10:00 từ host A và 09:58 từ host B không nhất thiết có nghĩa B xảy ra trước nếu clock skew là 3 phút. Với sequence-based data, lưu thứ tự commit hoặc offset để bổ sung cho timestamp.

## 15. Đo RTO/RPO trong incident thật và trong exercise

Actual RTO/RPO có thể được đo trong:
- Incident production.
- Disaster recovery exercise.
- Backup restore test.
- Database point-in-time recovery test.
- Regional failover test.
- Tabletop kết hợp functional validation.
- Chaos/fault injection có kiểm soát.

Phải phân biệt loại bằng chứng:
- **Production actual:** kết quả phục hồi khi sự cố thật xảy ra.
- **Exercise measured:** kết quả đo trong kịch bản thử.
- **Estimated:** con số dự báo từ thiết kế hoặc phép tính.
- **Unverified:** chưa có phép đo đủ tin cậy.

Không ghi kết quả exercise như production actual. Tuy nhiên exercise là bằng chứng quan trọng về năng lực nếu phạm vi, data volume, dependency và điều kiện thử đại diện cho production.

### Exercise phải phản ánh tải và dữ liệu thực tế

Một restore test với database 2 GB không chứng minh khả năng khôi phục database production 8 TB. Cần ghi:
- Data volume và growth assumption.
- Backup size, log volume và replication lag.
- Số instance/partition/tenant.
- Mức traffic giả lập.
- Dependency có được đưa vào test không.
- Kịch bản mất region hay chỉ restart process.
- Mức độ tự động hóa.
- Có dùng người và quyền thực tế như production không.

## 16. Phân biệt restore time, failover time và service recovery time

Các con số thường bị nhầm:
- Restore time: thời gian khôi phục một thành phần hoặc dữ liệu từ backup.
- Failover time: thời gian chuyển sang hệ thống/replica dự phòng.
- Database recovery time: thời gian database phục hồi và sẵn sàng.
- Application startup time: thời gian ứng dụng khởi động.
- Service recovery time: thời gian toàn dịch vụ đạt tiêu chí đã thống nhất.
- Business recovery time: thời gian quy trình nghiệp vụ trở lại mức yêu cầu, có thể gồm WRT.

Ví dụ, database failover mất 10 phút nhưng service recovery mất 50 phút do DNS, secret, queue và validation. Báo cáo RTO phải dùng service recovery criterion đã thống nhất, đồng thời ghi component timings để tìm điểm nghẽn.

## 17. Kiểm tra RTO có khả thi với kiến trúc hiện tại

So sánh mục tiêu với các bước và giới hạn thực tế:
- Backup frequency và restore throughput.
- Transaction log shipping/replication lag.
- Database size và recovery mode.
- Provisioning time cho compute/network.
- KMS/secret/certificate availability.
- DNS TTL và traffic cutover.
- Queue backlog và replay rate.
- Dependency/provider recovery.
- Quyền và thời gian phê duyệt.
- Nhân lực trực và availability.
- Validation, reconciliation và business sign-off.

Ước lượng restore time từ throughput:

\[
\text{Estimated restore duration} \approx
\frac{\text{Data volume}}{\text{Effective restore throughput}}
\]

Đây chỉ là ước lượng ban đầu. Effective throughput có thể giảm do encryption, compression, network contention, IOPS, log replay, index rebuild và workload cạnh tranh. Cần benchmark trên môi trường tương đương và xác nhận bằng test.

Nếu chỉ riêng database restore đã mất 3 giờ trong khi RTO là 1 giờ, cần thay đổi chiến lược phục hồi (replication, warm standby, smaller recovery scope, parallel restore) hoặc điều chỉnh mục tiêu qua business approval. Không thể giải quyết bằng cách đổi tên metric.

## 18. Đánh giá replication và lag cho RPO

Replication có thể đồng bộ hoặc bất đồng bộ. Với asynchronous replication, transaction đã commit ở primary có thể chưa được replica nhận tại thời điểm primary mất. RPO phụ thuộc replication lag và điểm dữ liệu thực sự có thể promote.

Theo dõi:
- Replication lag theo thời gian và theo byte/transaction.
- Last acknowledged commit.
- Last durable log position.
- Replica apply lag.
- Quorum/consensus state.
- Split-brain protection.
- Replication pause hoặc backlog.
- Transaction in-flight.
- Data consistency check sau failover.

Không dùng metric "replica connected" làm bằng chứng RPO. Một replica connected có thể đang lag nhiều giờ. Cần alert khi lag vượt RPO budget và có hành động rõ.

Với synchronous replication, cần hiểu commit acknowledgment semantics và failure mode. Synchronous có thể giảm data loss nhưng tăng latency hoặc ảnh hưởng availability nếu quorum mất. RPO gần 0 phải được kiểm chứng theo kiến trúc và transaction semantics, không được giả định từ tên cấu hình.

## 19. Kiểm tra backup/restore và point-in-time recovery

Backup chỉ có giá trị liên tục dịch vụ khi có thể restore trong mục tiêu và dữ liệu được xác minh.

Kiểm tra:
- Backup schedule và retention.
- Full/incremental/differential strategy.
- Transaction log/WAL/binlog retention.
- Backup encryption và key availability.
- Offsite/immutable copy.
- Catalog và metadata.
- Restore procedure và quyền truy cập.
- Point-in-time recovery.
- Restore throughput.
- Data integrity validation.
- Recovery dependencies.
- Backup job success/failure alerts.

Đo thời gian từ khi bắt đầu restore đến khi dữ liệu có thể sử dụng. Nhưng actual RTO toàn service còn bao gồm phát hiện, quyết định, hạ tầng, application, routing và validation.

Đối với RPO, xác minh point-in-time restore thực sự đến được timestamp/sequence cần thiết. Kiểm tra log gap, transaction commit và consistency giữa database, object store và event stream.

## 20. Tính nhất quán dữ liệu xuyên nhiều thành phần

Một dịch vụ có thể lưu cùng một giao dịch ở nhiều nơi:
- Primary database.
- Event stream.
- Object storage.
- Search index.
- Cache.
- External payment/provider system.
- Analytics pipeline.

Sau restore, các nơi này có thể ở những điểm thời gian khác nhau. Cần xác định source of truth và cách reconciliation.

Ví dụ một đơn hàng được ghi database nhưng event phát ra queue chưa được consumer xử lý. Sau DR, database có đơn hàng nhưng inventory service chưa trừ tồn kho. Service có thể trả lời API nhưng trạng thái nghiệp vụ chưa nhất quán.

Cần:
- Transaction ID hoặc correlation ID xuyên hệ thống.
- Outbox/inbox hoặc event ledger.
- Idempotent replay.
- Sequence/offset checkpoints.
- Reconciliation report.
- Quy tắc xử lý event trùng hoặc thiếu.
- Business validation trước khi tuyên bố full recovery.

Nếu chỉ khôi phục database mà không khôi phục event stream hoặc đối soát side effect, không thể kết luận data recovery hoàn tất.

## 21. Đo actual RPO khi có dữ liệu có thể replay

Nếu dữ liệu bị thiếu trong recovered database nhưng có thể replay từ durable event log hoặc provider, hãy ghi riêng:
- Initial recovery point.
- Replay start/end.
- Number of events replayed.
- Duplicate/invalid events.
- Final consistent point.
- Time to business consistency.
- Irrecoverable records (nếu có).

Có thể có hai thời điểm:
- Data store restored: dữ liệu chính đã phục hồi.
- Business data reconciled: trạng thái cuối cùng nhất quán sau replay.

Actual RPO theo điểm phục hồi ban đầu vẫn cần ghi nhận. Việc replay thành công có thể làm giảm tổn thất cuối cùng, nhưng không xóa thời gian và công sức cần để khôi phục.

## 22. Phân biệt data loss với data unavailability

Dữ liệu có thể còn tồn tại nhưng tạm thời không truy cập được do service, key hoặc network chưa sẵn sàng. Đây là data unavailability. Data loss là dữ liệu không còn trong recovered state và không thể lấy lại từ nguồn hợp lệ, hoặc đã bị mất khỏi trạng thái nghiệp vụ cuối cùng.

Báo cáo cần phân biệt:
- Dữ liệu chưa truy cập được nhưng còn nguyên.
- Dữ liệu đã restore nhưng chưa validate.
- Dữ liệu đã commit nhưng chưa replicate.
- Dữ liệu bị mất khỏi restore point.
- Dữ liệu có thể replay từ event log.
- Dữ liệu không thể khôi phục.
- Dữ liệu trùng hoặc sai thứ tự sau replay.

Không gọi mọi khoảng thời gian giữa backup và incident là data loss thực tế. Hãy dùng "potential data exposure window" cho khoảng có nguy cơ và chỉ ghi actual loss sau khi reconciliation.

## 23. Ghi nhận khoảng thiếu (gap) có thể hành động

Một gap record tốt cần trả lời:
- Mục tiêu nào bị hụt: RTO, RPO, cả hai hay tiêu chí khác?
- Kết quả đo là gì và nguồn bằng chứng nào?
- Mốc bắt đầu/kết thúc được định nghĩa thế nào?
- Sai lệch bao nhiêu?
- Nguyên nhân trực tiếp và nguyên nhân hệ thống?
- Phạm vi service/data/region nào bị ảnh hưởng?
- Có giao dịch hoặc khách hàng bị ảnh hưởng không?
- Kiểm soát nào không hoạt động như thiết kế?
- Hành động khắc phục nào cần thực hiện?
- Owner và due date?
- Cách xác minh khắc phục?
- Khi nào cần chạy lại exercise?

Không ghi "DR chậm" hoặc "RPO chưa tốt" mà không có số đo và evidence. Gap phải có một action owner, không chỉ một team name.

## 24. Phân loại nguyên nhân của RTO gap

Nhóm nguyên nhân thường gặp:

| Nhóm | Ví dụ |
|---|---|
| Detection | Alert chậm, thiếu health signal, incident không được phát hiện |
| Mobilization | Không có người trực, contact sai, bridge không mở được |
| Decision/authority | Chờ phê duyệt failover hoặc thiếu quyền |
| Automation | Script lỗi, bước thủ công nhiều, pipeline không idempotent |
| Infrastructure | Capacity dự phòng thiếu, provisioning chậm |
| Data recovery | Restore throughput thấp, log gap, replica lag |
| Dependency | KMS, DNS, identity hoặc provider chưa sẵn sàng |
| Application | Config sai, startup fail, migration/schema mismatch |
| Validation | Thiếu test nghiệp vụ, reconciliation kéo dài |
| Traffic cutover | DNS cache, routing, certificate hoặc load balancer |
| Stabilization | Backlog lớn, retry storm, latency chưa ổn định |
| Coordination | Nhiều nhóm chờ nhau, runbook không rõ owner |

Đừng chỉ ghi nguyên nhân gần nhất. Ví dụ "database restore mất 70 phút" có thể do backup quá lớn, storage throughput thấp, restore không parallel hoặc test chưa đại diện. Phân tích đến nguyên nhân có thể sửa.

## 25. Phân loại nguyên nhân của RPO gap

| Nhóm | Ví dụ |
|---|---|
| Backup cadence | Backup quá thưa hoặc job bị lỗi |
| Log shipping | WAL/binlog chưa được gửi đủ |
| Replication lag | Replica lag vượt mục tiêu |
| Acknowledgment semantics | Client nhận success trước khi dữ liệu đủ bền vững theo cam kết |
| Consistency | Snapshot không đồng bộ giữa các store |
| Retention | Log/backup đã bị xóa trước thời điểm cần restore |
| Encryption/key | Backup có nhưng thiếu key hoặc metadata |
| Replay | Event log không durable hoặc consumer checkpoint sai |
| Scope | Dataset quan trọng không nằm trong backup policy |
| Monitoring | Không có cảnh báo backup/replication lag |
| Procedure | Restore point không được chọn hoặc xác minh đúng |
| Human error | Promote nhầm replica hoặc ghi đè dữ liệu |

RPO gap có thể xuất hiện dù backup job báo success. Cần kiểm tra điểm dữ liệu có thể restore, không chỉ trạng thái job.

## 26. Root cause, contributing factor và systemic issue

Trong post-incident review, phân biệt:
- Direct cause: sự kiện trực tiếp làm mục tiêu bị hụt.
- Contributing factor: điều kiện làm tình hình xấu hơn.
- Systemic issue: thiếu sót lặp lại trong thiết kế, quy trình hoặc quản trị.

Ví dụ:
- Direct cause: replica lag 18 phút khi primary mất.
- Contributing factor: alert lag threshold đặt ở 30 phút trong khi RPO target 5 phút.
- Systemic issue: RPO target không được chuyển thành SLO/alert và chưa có owner cho replication health.

Remediation cần xử lý systemic issue, không chỉ tăng số lần chạy backup. Có thể cần thay đổi kiến trúc, monitoring, quyền vận hành hoặc quy trình phê duyệt.

## 27. Xác định buffer và headroom

Nếu actual RTO vừa bằng target trong một lần test, hệ thống không có nhiều dư địa cho biến động. Tổ chức nên theo dõi headroom:

\[
\text{RTO Headroom} = \text{RTO Target} - \text{Actual RTO}
\]

\[
\text{RPO Headroom} = \text{RPO Target} - \text{Actual RPO}
\]

Headroom dương là phần dư địa; bằng 0 là sát ngưỡng; âm là gap. Cần kiểm tra nhiều lần, tải và data volume khác nhau. Một lần test tốt không bảo đảm mọi lần đều đạt.

Có thể dùng percentile hoặc worst observed result tùy policy. Với ít mẫu, không nên khẳng định percentile thống kê có ý nghĩa. Ghi số lần test, điều kiện và khoảng tin cậy nếu có phương pháp phù hợp.

## 28. Theo dõi xu hướng qua nhiều lần phục hồi

Một dashboard RTO/RPO nên thể hiện:
- Target và actual theo service/data tier.
- Số lần test và loại test.
- Pass/fail count.
- Actual RTO median, percentile hoặc max theo quy định.
- Actual RPO và data reconciliation results.
- Headroom.
- Gap aging.
- Replication lag và backup freshness.
- Restore throughput.
- Dependency recovery time.
- Tỷ lệ runbook step tự động/thủ công.
- Remediation completion.
- Ngày test tiếp theo.

Không trộn kết quả production incident, full DR exercise và backup restore test thành một chuỗi nếu điều kiện khác nhau. Có thể hiển thị cùng dashboard nhưng phải phân loại.

## 29. Kiểm thử RTO/RPO trong bài tập phục hồi

Một test có thể gồm:
1. Xác định service, data scope và target.
2. Chọn failure scenario.
3. Xác định start marker và recovery criterion.
4. Chuẩn bị dữ liệu và dependency đại diện.
5. Xác nhận backup/replica/key/network.
6. Bắt đầu timer theo mốc đã thống nhất.
7. Thực hiện restore/failover theo runbook.
8. Ghi mọi stage timestamp.
9. Chạy technical và business validation.
10. Ghi recovery point và đối soát dữ liệu.
11. Dừng timer theo tiêu chí đã thống nhất.
12. Tính actual RTO/RPO và gap.
13. Ghi deviation, risk và action.
14. Retest sau khi remediation.

### Phạm vi exercise

- Component restore: kiểm tra một thành phần.
- Service recovery: kiểm tra end-to-end service.
- Regional failover: kiểm tra chuyển vùng.
- Site disaster recovery: kiểm tra phục hồi sau mất site.
- Cyber recovery: kiểm tra khôi phục sau compromise/ransomware.
- Data recovery: kiểm tra point-in-time restore và reconciliation.

Một component restore test không thay thế full service recovery exercise.

## 30. Bảo đảm an toàn khi chạy recovery exercise

Test failover/restore có thể gây ảnh hưởng production nếu không kiểm soát. Cần:
- Phê duyệt phạm vi và cửa sổ.
- Chọn test environment hoặc isolated recovery environment khi phù hợp.
- Xác định blast radius và abort condition.
- Bảo vệ dữ liệu thật và quyền truy cập.
- Có rollback/failback plan.
- Tránh gửi traffic thật sang môi trường thử.
- Có observer độc lập ghi timeline.
- Có incident commander hoặc exercise controller.
- Xác nhận vendor/provider participation.
- Kiểm tra sau test rằng traffic, replication và backup trở về trạng thái bình thường.

Không giả lập outage bằng cách tắt production dependency mà không có change approval và kiểm soát an toàn phù hợp.

## 31. Ghi evidence cho mỗi lần đo

Evidence packet nên có:
- Service ID, environment, region và data scope.
- RTO/RPO target đã được phê duyệt và version.
- Business owner và technical owner.
- Test/incident ID và scenario.
- Start/end criteria.
- Timestamp gốc và nguồn.
- Timeline các stage.
- Backup/replication/restore logs.
- Database sequence, event offset hoặc transaction IDs.
- Data integrity và reconciliation report.
- Health check, synthetic transaction và user validation.
- Traffic cutover evidence.
- Actual RTO/RPO calculation.
- Gap calculation.
- Findings, root cause và contributing factors.
- Remediation owner, ticket và due date.
- Reviewer/approver và quyết định.

Evidence cần có thể truy xuất, bảo vệ khỏi sửa đổi trái phép và không chứa secret. Nếu timestamp hoặc data evidence nhạy cảm, lưu ở kho phù hợp và tham chiếu bằng ID.

## 32. Mẫu recovery measurement record

Ví dụ YAML dưới đây minh họa cấu trúc. Giá trị là giả định; thay bằng kết quả đã xác minh trong tổ chức.

~~~yaml
recovery_measurement:
  id: DR-TEST-2026-021
  service_id: payment-api
  environment: production-like
  scenario: primary-region-loss
  evidence_type: exercise_measured

targets:
  approved_version: "3"
  rto_minutes: 90
  rpo_minutes: 5
  approved_by: payment-business-owner
  approved_at: "2026-11-15T10:00:00Z"

measurement:
  time_basis: UTC
  start_event: service_impact_injected
  start_at: "2026-12-01T02:00:00Z"
  end_event: minimum_service_validated
  end_at: "2026-12-01T03:32:00Z"
  actual_rto_minutes: 92
  rto_gap_minutes: 2
  rto_result: failed

data_recovery:
  disruption_at: "2026-12-01T02:00:00Z"
  latest_consistent_point: "2026-12-01T01:58:30Z"
  actual_rpo_seconds: 90
  rpo_target_seconds: 300
  rpo_gap_seconds: -210
  rpo_result: passed
  validation:
    transaction_reconciliation: passed
    missing_committed_records: 0
    duplicate_records: 0

timeline:
  - stage: detection
    started_at: "2026-12-01T02:00:00Z"
    completed_at: "2026-12-01T02:03:00Z"
  - stage: mobilization
    started_at: "2026-12-01T02:10:00Z"
    completed_at: "2026-12-01T02:18:00Z"
  - stage: database_failover
    started_at: "2026-12-01T02:25:00Z"
    completed_at: "2026-12-01T02:55:00Z"
  - stage: validation
    started_at: "2026-12-01T03:05:00Z"
    completed_at: "2026-12-01T03:27:00Z"

findings:
  - id: GAP-001
    description: Recovery exceeded approved RTO by 2 minutes
    owner: platform-reliability
    remediation_ticket: REL-4821
    due_date: "2026-12-20"
    retest_required: true

evidence:
  timeline_ref: EVIDENCE-TIMELINE-021
  replication_ref: EVIDENCE-REPL-021
  reconciliation_ref: EVIDENCE-DATA-021
  validation_ref: EVIDENCE-SERVICE-021
~~~

Mẫu cần được điều chỉnh theo schema tổ chức. Không lưu dữ liệu giao dịch hoặc thông tin khách hàng nhạy cảm trực tiếp trong record tổng hợp.

## 33. Runbook khi actual RTO vượt mục tiêu

1. Xác định service, incident/test ID và RTO target version.
2. Xác minh T_impact và recovery completion criterion.
3. Thu thập timeline từ monitoring, incident record, infrastructure và application logs.
4. Tính actual RTO bằng timestamp đã xác minh.
5. So sánh với target và tính gap.
6. Tách thời gian detection, mobilization, decision, restore, validation và cutover.
7. Xác định critical path, stage chậm và dependency.
8. Kiểm tra có bước nào bị chờ quyền, thiếu người, thiếu capacity hoặc thiếu evidence.
9. Ghi direct cause, contributing factor và systemic issue.
10. Mở remediation ticket với owner, deadline và success criteria.
11. Đánh giá cần thay đổi RTO, kiến trúc hoặc service scope không; mọi thay đổi target cần business approval.
12. Lên lịch retest đại diện và cập nhật ORR evidence.

Không thay RTO target sau khi test thất bại để biến kết quả cũ thành pass. Nếu business chấp thuận target mới, lưu version và effective date; báo cáo kết quả cũ theo target đã áp dụng tại thời điểm test.

## 34. Runbook khi actual RPO vượt mục tiêu

1. Xác định thời điểm disruption và data scope.
2. Thu thập backup, log shipping, replication và transaction metadata.
3. Xác định latest consistent recoverable point.
4. So sánh với thời điểm disruption để tính temporal gap.
5. Đối soát transaction ID/sequence đã commit trước sự cố.
6. Phân loại missing, replayable, duplicate và irrecoverable records.
7. Xác định nguồn replay hợp lệ và thứ tự replay.
8. Chạy reconciliation với business/data owner.
9. Tính actual RPO và gap; ghi rõ data loss thực tế nếu có.
10. Xác định nguyên nhân replication/backup/log retention/consistency.
11. Mở remediation với owner và tiêu chí đo lại.
12. Thông báo theo incident communication policy nếu có tác động dữ liệu.
13. Chạy lại point-in-time restore hoặc failover test sau khắc phục.

Không tuyên bố "không mất dữ liệu" chỉ vì database khởi động thành công. Cần bằng chứng transaction completeness và consistency.

## 35. Khi thiếu dữ liệu để tính actual RTO/RPO

Đôi khi incident không có timestamp đủ tin cậy, backup catalog thiếu, replica không ghi lại sequence hoặc reconciliation chưa hoàn tất.

Trong trường hợp đó:
- Đánh dấu kết quả inconclusive hoặc not measurable.
- Ghi trường dữ liệu còn thiếu.
- Ghi nguồn đã tìm và lý do không thể xác minh.
- Ước lượng khoảng dưới/trên nếu có căn cứ, đồng thời đánh dấu estimated.
- Không ghi pass.
- Mở action để cải thiện observability, audit hoặc recovery instrumentation.
- Bổ sung đo lường trong exercise tiếp theo.

Không tự suy ra RPO bằng khoảng cách từ thời điểm backup gần nhất nếu chưa kiểm tra transaction log và nguồn replay. Không tự suy ra RTO từ thời gian ticket mở nếu ticket được tạo trễ hoặc đóng trước khi business validation.

## 36. Các lỗi đo lường thường gặp

**Bắt đầu đồng hồ từ lúc tuyên bố disaster.** Thời gian phát hiện và quyết định trước đó bị bỏ qua. Lưu T_impact và các mốc khác.

**Kết thúc khi VM hoặc database khởi động.** Người dùng vẫn chưa thể giao dịch hoặc dữ liệu chưa nhất quán. Định nghĩa recovery criterion theo service/business.

**Dùng backup age làm actual RPO.** Transaction log hoặc replay có thể thay đổi điểm phục hồi. Xác minh latest consistent point.

**Dùng replica timestamp làm bằng chứng duy nhất.** Replica có thể chưa apply hoặc chưa durable. Kiểm tra commit sequence và consistency.

**Cộng duration của các stage chạy song song.** Kết quả vượt thực tế. Dùng timeline và critical path.

**Không ghi timezone hoặc clock source.** Timestamp giữa hệ thống không thể so sánh. Chuẩn hóa UTC và ghi clock quality.

**Chỉ test một database nhỏ.** Không đại diện production data volume. Ghi scope và test với quy mô phù hợp.

**Không kiểm tra dependency.** Ứng dụng chạy nhưng KMS, DNS, identity hoặc queue chưa sẵn sàng. Thử end-to-end.

**Đánh dấu exercise pass dù thiếu business validation.** Kỹ thuật đã phục hồi nhưng quy trình nghiệp vụ chưa hoạt động. Tách technical và business recovery.

**Thay target sau khi test thất bại.** Lịch sử bị bóp méo. Version hóa target và giữ kết quả theo target cũ.

**Không ghi gap owner.** Cùng lỗi lặp lại ở lần diễn tập sau. Mỗi finding cần action owner, due date và retest.

## 37. Tích hợp RTO/RPO với SLI/SLO và service readiness

RTO/RPO thường đo năng lực phục hồi trong sự cố lớn, còn availability SLI/SLO đo chất lượng phục vụ theo cửa sổ thời gian. Hai nhóm chỉ số liên quan nhưng không thay thế nhau.

Một dịch vụ có availability 99.95% trong tháng vẫn có thể không đáp ứng RTO trong một disaster test. Một lần DR test đạt RTO không chứng minh availability hằng ngày tốt.

Liên kết:
- RTO/RPO target được business owner phê duyệt.
- Recovery procedure và architecture map đến từng target.
- Alert theo replication lag, backup freshness và recovery readiness.
- Runbook ghi cách khôi phục và cách xác minh.
- Exercise đo actual RTO/RPO.
- Gap remediation được đưa vào reliability backlog.
- ORR xác nhận bằng chứng còn hiệu lực.

Có thể đặt SLI cho replication lag, backup success, restore test success và recovery readiness. Tuy nhiên không coi "backup job success rate" là thay thế RPO; đó chỉ là một tín hiệu hỗ trợ.

## 38. Vai trò và trách nhiệm khi đo phục hồi

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Xác định impact, MTPD, MBCO và phê duyệt RTO/RPO |
| Service owner | Chịu trách nhiệm readiness và kết quả phục hồi end-to-end |
| SRE/platform owner | Thiết kế recovery architecture, đo và cải thiện RTO |
| Data owner/DBA | Xác minh consistency, point-in-time recovery và actual RPO |
| Incident commander | Điều phối incident/exercise và mốc quyết định |
| Recovery lead | Thực hiện restore/failover theo runbook |
| Observability owner | Cung cấp timestamp, telemetry và timeline |
| Security/KMS owner | Đảm bảo key, identity và quyền phục hồi |
| Vendor/provider | Thực hiện phần phục hồi theo shared responsibility |
| Exercise controller/observer | Ghi thời gian, kiểm soát kịch bản và thu thập evidence |
| Risk owner | Đánh giá gap, residual risk và chấp nhận rủi ro theo thẩm quyền |

Người thực hiện recovery không nên là người duy nhất tự xác nhận mọi tiêu chí thành công. Với dịch vụ trọng yếu, cần reviewer hoặc business representative xác minh độc lập.

## 39. Quản lý thay đổi target và kiến trúc

RTO/RPO có thể thay đổi khi business process, data volume, dependency, contract hoặc risk appetite thay đổi. Mỗi lần thay đổi cần:
- Lý do và BIA cập nhật.
- Target cũ/mới và version.
- Business owner phê duyệt.
- Architecture impact assessment.
- Chi phí và capacity.
- Runbook/monitoring update.
- Test plan chứng minh khả thi.
- Effective date.
- Cập nhật ORR và service catalog.

Không hạ mức target chỉ vì nhóm không đạt được. Nếu business process thay đổi và target mới phù hợp hơn, ghi rõ lý do, tác động và approval. Giữ lịch sử để so sánh các lần đo.

## 40. Bằng chứng cần có trong ORR

| Evidence | Điều cần chứng minh |
|---|---|
| BIA/recovery requirement | MTPD, MBCO và RTO/RPO được business phê duyệt |
| Target register | Target theo service/data tier và version |
| Recovery dependency map | Thứ tự, owner và dependency của recovery |
| Backup/replication design | Backup cadence, retention, lag, durability và key |
| Recovery runbook | Các bước restore/failover, quyền và validation |
| Measurement definition | Start/end event, data point và clock basis |
| Exercise report | Scenario, scope, data volume, participant và result |
| Actual RTO timeline | Timestamp và stage durations |
| Actual RPO evidence | Sequence, log position, latest consistent point |
| Data reconciliation | Missing/duplicate/replayed transaction và kết quả |
| Gap register | Gap, cause, owner, due date và retest |
| Monitoring/alerts | Backup freshness, replication lag, restore readiness |
| Vendor evidence | Shared responsibility và recovery commitment |
| Approval records | Business acceptance, risk decision và target change |
| Retest results | Bằng chứng gap đã được khắc phục |

ORR cần đánh giá evidence còn phù hợp với phiên bản hiện tại. Một bài test từ trước khi tăng gấp đôi data volume hoặc đổi KMS không còn đại diện cho kiến trúc hiện tại nếu chưa đánh giá tác động.

## 41. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| RTO/RPO có được business owner phê duyệt không? | Có BIA và target version |
| Mốc bắt đầu actual RTO có rõ không? | Có định nghĩa disruption/impact |
| Tiêu chí kết thúc RTO có phản ánh service không? | Có technical và business validation |
| Actual RPO có định nghĩa điểm dữ liệu nhất quán không? | Có timestamp/sequence và reconciliation |
| Backup/replication có đáp ứng target không? | Có design và test evidence |
| Data scope có đầy đủ không? | Có data tier và dependency mapping |
| Dependency phục hồi có thứ tự không? | Có recovery map và bootstrap path |
| Clock/timestamp có đáng tin cậy không? | UTC, sync source và skew được xem xét |
| Có đo stage và critical path không? | Có timeline end-to-end |
| Có test ở quy mô phù hợp không? | Có data volume/load và scope đại diện |
| Có phân loại production actual và exercise không? | Evidence type rõ ràng |
| Có data integrity/reconciliation không? | Có transaction/sequence validation |
| Gap có owner và deadline không? | Có remediation record và retest |
| Target change có approval/version không? | Có business decision và lịch sử |
| Runbook và alert có hỗ trợ recovery không? | Có owner, trigger, escalation và test |
| ORR có đủ evidence không? | Có target, actual, gap, risk và approval |

Nếu chưa có phép đo tin cậy, kết quả cần được đánh dấu chưa xác minh và đưa vào readiness gap. Không suy đoán đạt RTO/RPO từ cấu hình hoặc tài liệu thiết kế.

## 42. Tiêu chí hoàn tất đo RTO/RPO và ghi nhận khoảng thiếu

Bước đánh giá có thể được xem là hoàn tất khi:

- RTO/RPO target được business owner phê duyệt và có version.
- MTPD/MAO, MBCO và WRT được phân biệt.
- Mốc bắt đầu, mốc kết thúc và service recovery criterion được định nghĩa.
- Actual RTO được tính từ timestamp có nguồn và clock basis rõ.
- Actual RPO dựa trên latest consistent recoverable point, sequence hoặc transaction evidence.
- Backup age, replication lag và data loss thực tế được phân biệt.
- Data integrity và reconciliation được xác minh.
- Dependency và recovery critical path được đo.
- Exercise phản ánh quy mô, dữ liệu và quyền vận hành phù hợp.
- Production actual, exercise measured, estimated và inconclusive được phân loại.
- RTO/RPO gap được tính, giải thích và gắn với nguyên nhân.
- Mỗi gap có owner, remediation, due date và retest criteria.
- Target thay đổi có business approval và giữ lịch sử.
- Dashboard, alert, runbook và ORR tham chiếu cùng một target version.
- Evidence được lưu an toàn, có thể truy xuất và không chứa secret.

Khi nhóm có thể chỉ ra dịch vụ bắt đầu gián đoạn lúc nào, được xem là khôi phục lúc nào, dữ liệu nhất quán mới nhất đến đâu, kết quả thực tế chênh lệch bao nhiêu so với mục tiêu và ai chịu trách nhiệm đóng từng khoảng thiếu, RTO/RPO mới trở thành bằng chứng vận hành có thể dùng để quyết định readiness.
