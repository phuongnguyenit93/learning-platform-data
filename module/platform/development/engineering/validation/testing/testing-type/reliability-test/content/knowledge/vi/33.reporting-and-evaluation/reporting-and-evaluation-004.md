# Đối chiếu mục tiêu độ tin cậy, RTO và RPO

## Mục tiêu

Một hệ thống có thể đạt availability SLO trong tháng nhưng vẫn không khôi phục được một hành trình quan trọng trong thời hạn yêu cầu khi một region mất kết nối. Một database có thể phục hồi trong 10 phút nhưng dữ liệu sau restore thiếu các giao dịch đã được xác nhận. Ngược lại, dữ liệu có thể được bảo toàn đầy đủ nhưng ứng dụng mất nhiều giờ mới phục vụ lại. Vì vậy, đánh giá độ tin cậy cần đối chiếu đồng thời mục tiêu SLI/SLO, Recovery Time Objective (RTO) và Recovery Point Objective (RPO) với kết quả kiểm thử thực tế.

SLI mô tả điều được đo; SLO đặt mục tiêu cho SLI trong một cửa sổ thời gian; RTO đặt giới hạn thời gian khôi phục một chức năng sau gián đoạn; RPO đặt giới hạn điểm dữ liệu có thể mất. Các mục tiêu này liên quan nhưng đo những khía cạnh khác nhau. Một kết quả kiểm thử chỉ có ý nghĩa khi định nghĩa, phạm vi, mốc thời gian, nguồn dữ liệu và điều kiện đạt/rớt đã được thống nhất trước khi chạy.

Bài học này thuộc chương **Báo cáo và đánh giá** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách ánh xạ yêu cầu độ tin cậy thành SLI/SLO và mục tiêu RTO/RPO, thiết kế phép đo theo hành trình nghiệp vụ, xác định dependency và consistency boundary, tính kết quả thực tế, đánh giá sai lệch, quản lý bằng chứng và đưa ra kết luận có giới hạn. Mục tiêu là giúp nhóm chứng minh hệ thống đáp ứng mục tiêu đã cam kết bằng dữ liệu có thể truy nguyên, thay vì dựa vào trạng thái xanh của hạ tầng.

## 1. Phân biệt SLI, SLO, RTO và RPO

Bốn khái niệm này cần được ghi riêng trong yêu cầu và báo cáo.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| SLI (Service Level Indicator) | Đo điều gì? | Tỷ lệ request hợp lệ, p99 latency, tỷ lệ journey hoàn tất |
| SLO (Service Level Objective) | Mức mục tiêu là bao nhiêu trong cửa sổ nào? | 99,9% request tốt trong 30 ngày |
| RTO (Recovery Time Objective) | Bao lâu phải khôi phục chức năng sau sự cố? | Journey thanh toán hoạt động lại trong 30 phút |
| RPO (Recovery Point Objective) | Có thể chấp nhận mất dữ liệu tới mức nào? | Không mất giao dịch đã xác nhận; hoặc tối đa 5 phút dữ liệu theo contract |

SLI là đại lượng quan sát. SLO là mục tiêu áp dụng cho SLI. RTO và RPO là mục tiêu phục hồi trong kịch bản gián đoạn cụ thể. Một hệ thống có thể đạt SLO bình thường nhưng không đạt RTO khi disaster xảy ra; cũng có thể đạt RTO nhưng không đạt RPO.

### Ví dụ về kết quả không thể gộp

Giả sử một hệ thống có:
- Success ratio trong cửa sổ 30 ngày: 99,95%.
- RTO mục tiêu cho journey tạo đơn: 20 phút.
- RPO mục tiêu cho đơn đã xác nhận: tối đa 2 phút.
- Kết quả DR test: journey hoạt động lại sau 14 phút.
- RPO thực tế: 4 phút giao dịch có nguy cơ mất theo bằng chứng phục hồi.

Trong ví dụ này, SLO có thể đạt và RTO đạt, nhưng RPO không đạt. Không được kết luận chung rằng “reliability đạt” chỉ dựa trên hai trong ba kết quả.

## 2. Chuyển yêu cầu nghiệp vụ thành mục tiêu đo được

Mục tiêu độ tin cậy nên bắt đầu từ kết quả nghiệp vụ mà người dùng cần, sau đó mới chọn metric kỹ thuật.

Ví dụ yêu cầu “người dùng có thể đặt đơn trong sự cố vùng” cần được chuyển thành:
- Journey nào được xem là đặt đơn hoàn tất?
- Thành phần nào bắt buộc cho journey?
- Success được xác nhận ở đâu?
- Request nào nằm trong mẫu số?
- Latency được đo từ thời điểm nào đến thời điểm nào?
- RTO bắt đầu từ impact, fault hay detection?
- RPO áp dụng cho đơn được nhận, đơn được xác nhận hay mọi event?
- Các bước bất đồng bộ nào được phép hoàn tất sau?
- Điều kiện nào khiến bài thử phải dừng?

### Mẫu chuỗi truy nguyên

~~~text
Yêu cầu nghiệp vụ
       |
       v
Journey và trạng thái cuối hợp lệ
       |
       v
SLI + định nghĩa good/bad event
       |
       v
SLO + cửa sổ + error budget
       |
       +----------------------+
       |                      |
       v                      v
RTO target                RPO target
       |                      |
       v                      v
Mốc bắt đầu/kết thúc      Điểm dữ liệu phục hồi
       |                      |
       +----------+-----------+
                  |
                  v
Scenario kiểm thử + evidence
                  |
                  v
Actual result / gap / decision
~~~

Mỗi mục tiêu cần có owner, nguồn dữ liệu, cách tính, phạm vi, phiên bản định nghĩa và cách xử lý dữ liệu thiếu.

## 3. Xác định SLI phù hợp với reliability test

SLI nên phản ánh chất lượng dịch vụ theo góc nhìn người dùng hoặc consumer. Metric hạ tầng hữu ích để chẩn đoán nhưng không tự thay thế SLI.

### Các nhóm SLI thường dùng

| Nhóm | SLI ví dụ | Ý nghĩa |
|---|---|---|
| Availability | Tỷ lệ logical request thành công | Dịch vụ có thực hiện được chức năng không? |
| Latency | p50/p95/p99 theo operation | Người dùng phải chờ bao lâu? |
| Correctness | Tỷ lệ kết quả thỏa invariant | Kết quả có đúng không? |
| Durability | Tỷ lệ acknowledged transaction còn tồn tại sau recovery | Dữ liệu đã cam kết có được giữ không? |
| Freshness | Độ trễ dữ liệu replica/read model | Dữ liệu đọc có đủ mới không? |
| Completion | Tỷ lệ workflow hoàn tất trong deadline | Công việc bất đồng bộ có hoàn tất không? |
| Recovery | Thời gian journey trở lại trạng thái đạt | Khôi phục có nằm trong mục tiêu không? |

CPU, memory, disk và replica count thường là diagnostic indicators. Chúng giải thích vì sao SLI xấu nhưng không nhất thiết là SLI trực tiếp. Ví dụ CPU thấp không chứng minh availability cao nếu consumer bị block và queue không được xử lý.

### Định nghĩa good event và bad event

Với success ratio:

\[
SLI_{\mathrm{success}} =
\frac{\text{Số logical operation hoàn tất hợp lệ}}
{\text{Tổng logical operation đủ điều kiện}}
\]

Cần xác định:
- Logical operation hay network attempt được đếm?
- Retry có được tính là một request mới không?
- Timeout nhưng operation đã commit được phân loại thế nào?
- Request bị từ chối trước khi nhận trách nhiệm có nằm trong mẫu số không?
- Operation có side effect trùng được tính là success không?
- Operation chưa xác định kết quả có phải bad event không?

Nếu mỗi retry được đếm như một operation độc lập, success ratio có thể bị méo. Với workflow bất đồng bộ, cần theo dõi trạng thái cuối theo logical operation ID.

## 4. Định nghĩa SLO đầy đủ

Một SLO không chỉ là con số phần trăm. Nó cần có:
- SLI và công thức.
- Good/bad event definition.
- Eligibility rules.
- Measurement window.
- Aggregation method.
- Exclusions có lý do.
- Data source và query version.
- Owner.
- Target và policy khi vi phạm.

Ví dụ SLO:

~~~text
Tên: Checkout journey success
SLI: verified checkout journeys / eligible checkout journeys
Target: >= 99.9%
Window: rolling 30 days
Latency companion: p99 <= 2.0 s
Source: synthetic + production journey telemetry
Exclusions: test traffic theo namespace đã khai báo
Owner: Checkout service team
~~~

Ví dụ trên minh họa cấu trúc. Target thực tế cần dựa trên yêu cầu nghiệp vụ và năng lực hệ thống.

### Không trộn SLO với RTO

SLO thường đánh giá chất lượng trong cửa sổ dài, còn RTO đánh giá thời gian khôi phục trong một sự cố. Có thể đo một SLI liên tục trong DR test, nhưng phải ghi riêng:
- SLI trong giai đoạn trước fault.
- SLI trong thời gian degraded.
- Thời điểm SLI trở lại target.
- Thời gian giữ trạng thái đạt.
- RTO theo định nghĩa đã chọn.

Một service có thể có downtime ngắn nhưng tạo một lượng lớn bad event trong cửa sổ đo; hoặc có RTO đạt nhưng SLO dài hạn vẫn bị ảnh hưởng bởi các sự cố lặp lại.

## 5. Error budget và mức suy giảm trong thí nghiệm

Nếu SLO là 99,9% success trong một cửa sổ, phần bad event được phép theo định nghĩa tương ứng là error budget. Error budget giúp diễn giải tác động của fault và quyết định có nên tiếp tục thay đổi.

Tuy nhiên, error budget không phải giấy phép gây mất dữ liệu hoặc vi phạm invariant. Các giới hạn an toàn, durability và correctness có thể là hard constraints độc lập.

### Cần phân biệt

- **SLO allowance:** mức bad event được chấp nhận trong cửa sổ SLO.
- **Experiment stop condition:** ngưỡng dừng để bảo vệ môi trường hoặc người dùng.
- **RTO deadline:** thời hạn khôi phục chức năng.
- **RPO limit:** mức dữ liệu mất tối đa cho phép.
- **Data correctness invariant:** điều kiện không được vi phạm, có thể yêu cầu zero tolerance.

Một bài thử có thể được phép làm latency tăng trong một cửa sổ staging nhưng không được phép tạo duplicate payment hoặc mất acknowledged transaction. Viết rõ giới hạn nào là mục tiêu, giới hạn nào là hard stop.

## 6. Đặt RTO theo hành trình nghiệp vụ

RTO phải được định nghĩa cho một chức năng hoặc journey có kết quả cuối rõ ràng. Thời điểm container khởi động, database mở cổng hoặc DNS cập nhật không tự chứng minh business recovery.

### Xác định điểm bắt đầu

Có thể đo từ:
- Thời điểm fault thực sự bắt đầu.
- Thời điểm journey đầu tiên bị ảnh hưởng.
- Thời điểm monitoring phát hiện.
- Thời điểm incident được tuyên bố.

Chọn một định nghĩa chính thức theo hợp đồng và lưu các mốc còn lại để phân tích. Không thay mốc bắt đầu sau khi thấy kết quả.

### Xác định điểm kết thúc

Một journey được xem là phục hồi khi các điều kiện bắt buộc đều đạt, ví dụ:
- Synthetic operation mới hoàn tất từ đầu tới cuối.
- Kết quả được lưu bền vững.
- Các dependency bắt buộc trả kết quả đúng.
- Read-after-write hoặc truy vấn có thẩm quyền xác nhận trạng thái.
- SLI liên quan nằm trong target.
- Trạng thái đạt được duy trì đủ lâu theo settling window.

Khi đó:

\[
RTO_{\mathrm{actual}} = T_{\mathrm{business\ recovery}} - T_{\mathrm{impact}}
\]

Nếu hợp đồng đo từ thời điểm disaster declaration, thay mốc tương ứng và ghi rõ. Không so sánh hai kết quả dùng định nghĩa khác nhau.

### Technical recovery và business recovery

Báo riêng:
- Infrastructure recovery.
- Component/service recovery.
- Traffic restoration.
- Business journey recovery.
- Full workflow completion.
- Reconciliation completion.

Một số bước bất đồng bộ có thể hoàn tất sau RTO của synchronous journey nếu hợp đồng cho phép. Khi đó phải có deadline riêng cho async workflow và không gọi toàn bộ business process hoàn tất quá sớm.

## 7. Đo RPO bằng dữ liệu và transaction thực tế

RPO là giới hạn điểm phục hồi. Muốn kiểm chứng, cần biết dữ liệu nào đã được gửi, được xác nhận, được commit và tồn tại sau recovery.

### Transaction manifest

Mỗi giao dịch thử nên có:
- Logical transaction ID.
- Journey ID.
- Thời điểm gửi.
- Thời điểm caller nhận success.
- Thời điểm commit/durable acknowledgement nếu có.
- Sequence hoặc log position.
- Event ID và dependency references.
- Trạng thái trước sự cố.
- Trạng thái sau restore/failover.

Manifest cần được lưu độc lập với datastore đang được thử để tránh mất cả dữ liệu kiểm chứng cùng với hệ thống.

### Công thức theo điểm phục hồi

Với timeline có thể so sánh:

\[
RPO_{\mathrm{actual}} = T_{\mathrm{incident}} - T_{\mathrm{latest\ recoverable\ point}}
\]

Công thức này là phép đo thời gian gần đúng. Với dữ liệu giao dịch, phải bổ sung đối soát ID và sequence:
- Có acknowledged write nào biến mất?
- Transaction cuối cùng nào có thể phục hồi?
- Có khoảng sequence bị thiếu không?
- Có transaction duplicate hoặc partial không?
- Các datastore trong cùng journey có nhất quán không?

Nếu clock skew đáng kể, dùng log sequence, commit index, transaction ID hoặc watermark thay cho timestamp đơn thuần.

### RPO bằng zero

RPO bằng zero chỉ có ý nghĩa trong một phạm vi durability được định nghĩa. Cần nêu:
- Loại lỗi nào được bao phủ.
- Mức replication/quorum nào cần xác nhận trước success.
- External dependency có nằm trong phạm vi không.
- Backup/restore và failover có cùng semantics không.
- Transaction chưa nhận response được phân loại ra sao.

Không tuyên bố RPO zero chỉ vì replication lag hiển thị bằng zero tại một thời điểm.

## 8. Xác định dependency và critical path

RTO end-to-end phụ thuộc vào nhiều thành phần. Một journey có thể đi qua API gateway, identity, service nghiệp vụ, database, broker, consumer và external provider.

### Dependency map

Với mỗi journey, ghi:
- Thành phần bắt buộc để bắt đầu.
- Thành phần bắt buộc để hoàn tất.
- Dependency có thể degraded hoặc bypass.
- Nguồn dữ liệu có thẩm quyền.
- Replication/backup mode.
- Cơ chế failover.
- Thời gian startup/catch-up.
- Owner và runbook.
- RTO/RPO mục tiêu thành phần.

Không cộng máy móc RTO của từng dependency. Một số bước phục hồi chạy song song; một số nằm trên critical path. Đo timeline thực tế và xác định bước nào chặn business recovery.

### Dependency ngoài quyền kiểm soát

Nếu journey phụ thuộc payment provider, identity provider hoặc dịch vụ SaaS, cần phân biệt:
- Recovery do đội sở hữu hệ thống kiểm soát.
- Recovery do provider kiểm soát.
- Degraded mode được chấp nhận.
- Hành động bù trừ hoặc retry sau khi provider phục hồi.

Báo cáo cần nêu rõ giới hạn thử nghiệm và không gán kết quả của provider cho hệ thống nội bộ nếu không có bằng chứng.

## 9. Đối chiếu consistency xuyên nhiều datastore

Một journey có thể cập nhật nhiều hệ thống. Database order có thể được phục hồi nhưng payment provider đã xử lý giao dịch ở trạng thái khác; event broker có thể giữ message chưa được consumer xử lý; read model có thể trễ.

### Invariant ví dụ

- Đơn đã xác nhận thanh toán phải có payment reference.
- Một logical order không tạo nhiều payment effect ngoài policy.
- Reservation không vượt lượng hàng khả dụng.
- Event đã ACK phải có business effect bền vững theo semantics.
- Tổng debit/credit phải cân bằng.
- Version của aggregate không được lùi.
- Workflow cuối cùng phải là completed, rejected hoặc compensated; không được treo vô thời hạn.

### Quy trình reconciliation

1. Thu thập manifest các logical transaction.
2. Tra cứu trạng thái order và payment.
3. Tra cứu reservation/inventory.
4. Kiểm tra event ID, offset và consumer state.
5. Phân loại committed, pending, rejected, compensated, duplicate hoặc unresolved.
6. So sánh version/sequence và invariant.
7. Ghi nhận mismatch và owner xử lý.
8. Chỉ công nhận consistency recovery khi mọi mismatch bắt buộc đã được giải quyết hoặc có trạng thái được chấp nhận theo contract.

Một row count khớp không đủ chứng minh consistency. Cần ID-level reconciliation và business invariant.

## 10. So sánh mục tiêu với kết quả thực tế

Mỗi chỉ tiêu cần một target, actual, gap, verdict và evidence.

| Chỉ tiêu | Target | Actual | Gap | Verdict |
|---|---:|---:|---:|---|
| Journey success SLI | 99,9% | 99,94% | +0,04 điểm % | Đạt |
| p99 latency | <= 2,0 s | 1,8 s | 0,2 s dưới ngưỡng | Đạt |
| RTO | <= 20 phút | 17 phút | 3 phút dư địa | Đạt |
| RPO | <= 2 phút | 4 phút | Vượt 2 phút | Không đạt |
| Data invariant | 0 violation | 0 | 0 | Đạt |
| Backlog drain | <= 15 phút | 22 phút | Vượt 7 phút | Không đạt nếu là mục tiêu bắt buộc |

Các giá trị chỉ minh họa. Nếu một mục tiêu không được đo, ghi **Not measured** hoặc **Insufficient evidence**, không tự gán Pass.

### Phân loại verdict

- **PASS:** target được đáp ứng và evidence đầy đủ.
- **FAIL:** actual vượt ngưỡng hoặc invariant bị vi phạm.
- **PARTIAL:** một phần journey hoặc một số dependency đạt, phần còn lại chưa đạt.
- **NOT MEASURED:** không có phép đo.
- **INSUFFICIENT EVIDENCE:** có số liệu nhưng thiếu nguồn hoặc khả năng truy nguyên.
- **NOT APPLICABLE:** mục tiêu không áp dụng cho scenario, kèm lý do.

Không dùng một màu xanh tổng hợp để che một chỉ tiêu quan trọng bị fail.

## 11. Chuẩn hóa cửa sổ và điều kiện so sánh

So sánh chỉ có ý nghĩa nếu hai phép đo dùng cùng định nghĩa và điều kiện tương đương.

Ghi:
- Workload profile và request mix.
- Dataset size và key distribution.
- Build/image digest.
- Config version và effective config.
- Topology, region, replica count.
- Dependency version/health.
- Warm-up và steady-state duration.
- Metric scrape interval và aggregation.
- Sampling policy.
- Timezone, clock source và clock offset.
- SLI query/version.

Nếu baseline và fault run khác request mix, không so sánh percentile tổng mà không phân tầng theo route hoặc operation. Nếu histogram bucket thay đổi, ghi rõ và tính lại từ dữ liệu gốc nếu có thể.

### So sánh nhiều lần chạy

Một lần chạy có thể bị ảnh hưởng bởi nhiễu hoặc trạng thái môi trường. Với scenario quan trọng, thực hiện nhiều run có kiểm soát:
- Giữ nguyên target và acceptance criteria.
- Ghi từng run riêng.
- Báo min/median/max hoặc phân vị phù hợp.
- Nêu outlier và lý do điều tra.
- Không chỉ chọn run tốt nhất.
- Không gộp các run có cấu hình khác nhau như một tập đồng nhất.

RTO/RPO thường cần xem cả worst observed result trong tập scenario quan trọng, không chỉ trung bình.

## 12. Đánh giá SLO trong và sau fault

Một DR test có thể tạo ra một giai đoạn bad event. Cần tính tác động theo cùng định nghĩa SLI/SLO và phân biệt test traffic với traffic khác nếu chính sách cho phép.

### Cửa sổ đo

- Pre-fault baseline.
- Fault/impact window.
- Failover/recovery window.
- Settling window.
- Post-recovery steady state.

Báo cáo:
- Success ratio và latency trong từng window.
- Số logical operation bị ảnh hưởng.
- Error budget consumed.
- Thời điểm SLI trở lại target.
- Số lần vượt ngưỡng sau recovery.
- SLI theo dependency/region/route nếu cần.

Nếu SLO là rolling 30 ngày, một bài test ngắn không thể tự chứng minh SLO 30 ngày đạt. Nó cung cấp bằng chứng về hành vi trong scenario được thử. Đánh giá SLO dài hạn cần dữ liệu của toàn bộ cửa sổ quy định.

### Không loại bỏ test traffic tùy tiện

Nếu test traffic được loại khỏi SLI, cần namespace hoặc label rõ, rule được version hóa và áp dụng nhất quán. Nếu mục tiêu là đánh giá trải nghiệm thật trong một thử nghiệm controlled environment, có thể tính test traffic vào metric riêng. Không thay đổi exclusion sau khi xem kết quả.

## 13. Đo thời gian phục hồi thành phần và hành trình

Để tìm bottleneck, ghi các mốc riêng:
- Fault start.
- User impact start.
- Detection.
- Incident declaration.
- DR decision.
- Fencing/leader change.
- Replica promotion hoặc restore start/end.
- Routing update.
- First valid request.
- First completed journey.
- Stable journey recovery.
- Data catch-up.
- Reconciliation completion.
- Backlog drain.
- Failback completion.

Các mốc có thể chạy song song. Không cộng mọi duration thành RTO nếu chúng chồng lấn. Dùng timeline để xác định critical path tới điểm business recovery.

### Settling window

Một request thành công đơn lẻ có thể chỉ là trạng thái tạm thời. Xác định settling window trước run, ví dụ journey success và latency đạt target liên tục trong một khoảng đã định, không có invariant violation hoặc dependency đang degraded.

Settling window phải phù hợp tần suất traffic, chu kỳ batch và độ trễ replication. Nếu traffic thấp, synthetic probe cần đủ tần suất để tạo bằng chứng.

## 14. Đo backlog và goodput sau phục hồi

Một API có thể nhận request trở lại trong khi queue còn backlog lớn. Nếu bước async là một phần bắt buộc của journey, business recovery chưa hoàn tất.

Theo dõi:
- Queue depth và oldest message age.
- Enqueue rate và verified completion rate.
- Consumer lag và partition skew.
- Retry và dead-letter.
- In-flight operation.
- Goodput theo logical transaction ID.
- Backlog drain time.

Nếu backlog ban đầu là \(Q_0\), tốc độ công việc mới đến là \(\lambda\), và verified completion rate là \(\mu\), khi \(\mu > \lambda\):

\[
T_{\mathrm{drain}} \approx \frac{Q_0}{\mu-\lambda}
\]

Đây là ước lượng khi tốc độ tương đối ổn định. Dùng goodput đã xác minh thay vì attempt throughput; retry có thể làm số attempt tăng mà số logical operation hoàn tất không tăng.

Đặt riêng:
- RTO cho phần synchronous journey.
- Deadline cho async completion.
- Backlog drain objective.
- Reconciliation deadline.

Không tuyên bố workflow hoàn tất nếu bước bắt buộc vẫn nằm trong queue hoặc trạng thái unresolved.

## 15. Thiết kế scenario kiểm thử để đối chiếu mục tiêu

Một scenario cần liên kết target với fault và evidence.

| Scenario | Fault | Mục tiêu chính |
|---|---|---|
| Mất instance | Dừng một node | SLI, routing, thời gian failover |
| Mất zone | Cô lập zone | RTO, quorum, replica availability |
| Mất region | Cô lập region | RTO/RPO end-to-end |
| Database primary failure | Ngăn primary phục vụ | RPO, promotion, transaction durability |
| Broker outage | Ngừng broker/consumer | Event durability và backlog |
| Dependency timeout | Làm dependency chậm hoặc không phản hồi | SLI, retry, circuit breaker |
| Corrupt/restore test data | Khôi phục snapshot thử | RPO, consistency và integrity |
| Network partition | Chặn liên lạc giữa failure domains | Split brain, stale write, convergence |
| External provider outage | Provider sandbox không khả dụng | Unknown transaction và reconciliation |
| Failback | Chuyển về topology ban đầu | Consistency và write ownership |

### Test case mẫu

**ID:** REL-OBJECTIVES-ALIGNMENT-01

**Mục tiêu:** đối chiếu SLI/SLO, RTO và RPO của journey tạo đơn khi mất region chính.

**Tiền điều kiện:**
- Journey và trạng thái cuối được mô tả.
- SLI/SLO, RTO/RPO target được phê duyệt.
- Có synthetic tenant và transaction manifest.
- Có nguồn dữ liệu có thẩm quyền để đối soát.
- Có thể quan sát failover, replication, queue và dependency.
- Stop condition và kill switch sẵn sàng.

**Thực hiện:**
1. Chạy baseline với workload đã định nghĩa.
2. Ghi transaction ID, sequence và kết quả được xác nhận.
3. Bắt đầu fault và ghi T_fault/T_impact.
4. Theo dõi SLI, error budget và trạng thái dependency.
5. Thực hiện failover/fencing theo runbook.
6. Chạy synthetic journey liên tục tới khi đạt business recovery.
7. Đối soát transaction manifest với dữ liệu sau recovery.
8. Kiểm tra invariant xuyên order, payment, inventory và event.
9. Đo queue drain, async completion và reconciliation.
10. Tính actual SLI, RTO và RPO theo định nghĩa đã chốt.
11. So sánh target/actual/gap và phân loại verdict.
12. Lưu evidence, limitation và hành động tiếp theo.

**Tiêu chí đạt:**
- Journey SLI đạt mục tiêu trong phạm vi/cửa sổ áp dụng.
- Business RTO không vượt target.
- RPO không vượt giới hạn và không mất acknowledged write ngoài contract.
- Invariant dữ liệu đúng.
- Dependency bắt buộc và async workflow đạt deadline.
- Evidence đầy đủ để tái tính kết quả.
- Mọi limitation hoặc phần không đo được được nêu rõ.

## 16. Cấu trúc evidence cho mỗi mục tiêu

Một evidence record nên liên kết:
- Objective ID.
- SLI/SLO/RTO/RPO definition version.
- Experiment ID và Run ID.
- Scenario/Fault ID.
- Journey ID.
- Service/dependency.
- Build/config/topology.
- Measurement window.
- Query hoặc calculation version.
- Artifact locator.
- Data quality.
- Owner và timestamp.

### Evidence index mẫu

~~~yaml
run_id: REL-OBJECTIVES-ALIGNMENT-01
objectives:
  - objective_id: CHECKOUT-SLO-01
    type: SLO
    target: "success_ratio >= 99.9%"
    actual: "99.94%"
    verdict: PASS
    evidence:
      - synthetic-journey-results
      - sli-query-export
  - objective_id: CHECKOUT-RTO-01
    type: RTO
    target: "<= 20 minutes"
    actual: "17 minutes"
    verdict: PASS
    evidence:
      - incident-timeline
      - business-recovery-probe
  - objective_id: CHECKOUT-RPO-01
    type: RPO
    target: "<= 2 minutes"
    actual: "4 minutes"
    verdict: FAIL
    evidence:
      - transaction-manifest
      - recovered-ledger-export
      - reconciliation-report
~~~

Các giá trị là ví dụ minh họa. Báo cáo thật cần dùng target, actual và artifact thực tế của run.

### Chất lượng evidence

Đánh giá từng nguồn:
- Complete: dữ liệu đủ theo yêu cầu.
- Partial: thiếu một phần nhưng phạm vi thiếu đã biết.
- Unavailable: nguồn không thể dùng.
- Unknown: chưa xác minh được độ đầy đủ.

Không gán PASS nếu query không chạy đủ cửa sổ, trace bị sampling không rõ hoặc transaction manifest không độc lập. Thiếu evidence là một kết quả cần báo cáo, không phải lý do để tự giả định target đã đạt.

## 17. Cách viết kết luận và gap analysis

Kết luận nên tách:
1. Điều đã quan sát.
2. Target tương ứng.
3. Actual và cách tính.
4. Evidence hỗ trợ.
5. Verdict.
6. Giới hạn.
7. Rủi ro còn lại.
8. Hành động, owner và deadline.

### Ví dụ kết luận

- SLI checkout success trong fault window giảm xuống 98,7%, thấp hơn target 99,9%.
- Journey business recovery hoàn tất sau 17 phút, đạt RTO 20 phút.
- RPO thực tế là 4 phút, vượt target 2 phút.
- Reconciliation không phát hiện duplicate payment nhưng xác định ba transaction đã được caller xác nhận không có trong recovered ledger.
- Database failover hoàn tất nhanh; khoảng chậm chính nằm ở replication catch-up và bước đồng bộ trạng thái payment.
- Kết luận: RTO đạt, RPO không đạt; không thể công nhận toàn bộ reliability objective đạt.
- Hành động: điều chỉnh durability acknowledgement, bổ sung transaction reconciliation và chạy lại scenario sau khi thay đổi.

Kết luận phải dựa trên evidence. Không suy ra nguyên nhân duy nhất nếu nhiều thay đổi xảy ra đồng thời hoặc dữ liệu không đủ tách biệt.

## 18. Những sai lầm thường gặp

**Gộp SLI/SLO với RTO/RPO.** Chúng đo những mục tiêu khác nhau. Báo riêng từng loại.

**Dùng health check làm business recovery.** Endpoint có thể khỏe nhưng journey vẫn thất bại. Chạy synthetic end-to-end.

**Đo RTO từ lúc container Running.** Chọn mốc kết thúc theo chức năng nghiệp vụ đã xác minh.

**Dùng replication lag làm RPO.** Đối soát transaction thực tế sau recovery.

**Chỉ dùng row count.** Một record thiếu và một record trùng có thể bù nhau. Dùng ID-level reconciliation và invariant.

**Bỏ qua dependency.** Một service nội bộ có thể phục hồi nhưng external provider hoặc consumer chưa sẵn sàng. Lập dependency map.

**Không định nghĩa mẫu số SLI.** Retry, rejected request và unresolved operation có thể làm tỷ lệ sai. Viết eligibility rules.

**Đo SLO 30 ngày bằng một test ngắn.** Một run chỉ chứng minh hành vi trong scenario và cửa sổ đó. Dùng dữ liệu đủ cửa sổ để kết luận SLO dài hạn.

**Dùng trung bình RTO để che run xấu.** Báo từng run và phân bố phù hợp; nêu worst observed result.

**Tính RTO bằng cách cộng mọi duration.** Nhiều bước chạy song song. Dùng timeline và critical path.

**Tuyên bố RPO zero chỉ từ metric lag.** Xác minh acknowledged transaction và recovery point.

**Bỏ qua async backlog.** API có thể hoạt động trong khi workflow chưa hoàn tất. Đặt deadline riêng cho completion và reconciliation.

**Gán PASS khi thiếu evidence.** Dùng Not measured hoặc Insufficient evidence.

**Thay đổi target sau khi xem kết quả.** Chốt objective và acceptance criteria trước run.

## 19. Checklist đối chiếu mục tiêu độ tin cậy, RTO và RPO

### Định nghĩa mục tiêu

- [ ] Journey và kết quả nghiệp vụ cuối được xác định.
- [ ] SLI có công thức, good/bad event và eligibility rules.
- [ ] SLO có target, measurement window, exclusions và owner.
- [ ] RTO có mốc bắt đầu/kết thúc rõ.
- [ ] RPO có semantics dữ liệu, transaction identity và recovery point rõ.
- [ ] Hard safety constraints và stop conditions được tách khỏi error budget.
- [ ] Dependency map và critical path được ghi nhận.

### Thiết kế và thực hiện test

- [ ] Workload, dataset, build, config và topology được ghi.
- [ ] Transaction manifest độc lập sẵn sàng.
- [ ] Synthetic journey chạy trước, trong và sau fault.
- [ ] Fault scenario, kill switch và owner được xác định.
- [ ] Detection, failover, traffic restoration và business recovery timestamps được ghi.
- [ ] Replication, backup, queue và async workflow được quan sát.
- [ ] Failback và reconciliation được kiểm tra khi nằm trong scope.

### Đối chiếu kết quả

- [ ] SLI actual được tính đúng cửa sổ và query version.
- [ ] SLO verdict không bị suy ra từ một run ngắn.
- [ ] RTO actual dùng đúng mốc đã định nghĩa.
- [ ] RPO actual được xác minh bằng transaction ID/sequence.
- [ ] Acknowledged write, duplicate, missing và unresolved được phân loại.
- [ ] Invariant xuyên dependency được kiểm tra.
- [ ] Backlog drain và async completion được báo riêng.
- [ ] Target, actual, gap và verdict được trình bày cho từng objective.
- [ ] Evidence quality và limitations được nêu rõ.
- [ ] Hành động khắc phục có owner và thời hạn.

Đối chiếu mục tiêu độ tin cậy, RTO và RPO chỉ có giá trị khi mỗi mục tiêu được định nghĩa độc lập, đo theo hành trình và dữ liệu có thẩm quyền, rồi so sánh với kết quả thực tế trong cùng phạm vi. Khi SLI/SLO phản ánh chất lượng phục vụ, RTO phản ánh thời gian business recovery, RPO phản ánh điểm dữ liệu có thể phục hồi và các invariant xuyên dependency được đối soát, nhóm có thể đưa ra kết luận rõ ràng về mục tiêu nào đạt, mục tiêu nào chưa đạt và bằng chứng nào còn thiếu.
