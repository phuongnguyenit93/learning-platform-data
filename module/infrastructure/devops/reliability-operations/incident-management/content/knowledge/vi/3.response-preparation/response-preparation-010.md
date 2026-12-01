# Kiểm tra năng lực rollback, chuyển lưu lượng và khôi phục dữ liệu

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Một hệ thống có thể triển khai tự động trong vài phút, có nút “Rollback” và có backup hằng đêm nhưng vẫn **không thể phục hồi an toàn khi incident xảy ra**. Ví dụ: phiên bản cũ không đọc được dữ liệu do migration vừa áp dụng; chuyển lưu lượng sang vùng dự phòng nhưng vùng đó chưa có dữ liệu đơn hàng mới; khôi phục database từ bản sao lưu thành công về mặt kỹ thuật nhưng tạo ra giao dịch thanh toán bị thu tiền mà không có đơn tương ứng.

Vì vậy, trong giai đoạn **chuẩn bị ứng phó**, cần **kiểm tra năng lực thực tế**, không chỉ kiểm kê công cụ. Ba nhóm năng lực quan trọng là:

1. **Rollback:** Quay về trạng thái ứng dụng, cấu hình hoặc tính năng đã biết là hoạt động tốt, trong phạm vi tương thích và an toàn.
2. **Chuyển lưu lượng (traffic shift/failover):** Điều hướng yêu cầu hoặc công việc sang vùng, cụm, phiên bản hoặc nhà cung cấp khác mà không tạo quá tải hay mất tính đúng đắn.
3. **Khôi phục dữ liệu (data recovery):** Phục hồi trạng thái dữ liệu đáng tin cậy từ backup, snapshot, log giao dịch hoặc cơ chế khác, rồi **xác minh tính đầy đủ và nhất quán của kết quả nghiệp vụ**.

Đây là những phương án **giảm thiểu và khôi phục** trong DEVOPS_INCIDENT_MANAGEMENT, không phải thao tác có thể sử dụng vô điều kiện. Chúng phải gắn với phát hiện ảnh hưởng, phân cấp severity, Incident Command, quyền phê duyệt, truyền thông trong tình huống khẩn, xác nhận phục hồi, và postmortem không đổ lỗi.

**Mục tiêu học tập:** Sau bài, người học có thể:

- Phân biệt rollback ứng dụng/cấu hình với khôi phục dữ liệu và failover, xác định giới hạn của từng phương án.
- Đặt mục tiêu RTO/RPO theo kịch bản và thiết kế phép đo **thời gian thực tế** cùng **mất mát dữ liệu thực tế**.
- Đánh giá tương thích phiên bản, schema migration, message/event format, idempotency và các thay đổi không thể đảo ngược trước rollback.
- Kiểm thử chuyển lưu lượng theo tỷ lệ, năng lực vùng đích, health check, session, cache, queue và điều kiện chỉ có một phía được ghi dữ liệu.
- Chứng minh bản backup có thể **restore**, mã hóa/khóa giải mã vẫn truy cập được, dữ liệu đầy đủ và có thể đối soát nghiệp vụ.
- Thiết kế diễn tập an toàn với tiền điều kiện, thẩm quyền, stop conditions, bằng chứng, rollback của bài test và hành động cải tiến.
- Quyết định khi nào có thể tuyên bố mitigated, recovered hay còn xử lý dữ liệu tồn đọng.

## 1. Không đánh đồng “có phương án” với “phương án đã được chứng minh”

| Khả năng được quảng bá | Bằng chứng chưa đủ | Phép kiểm tra cần có |
| --- | --- | --- |
| **Có rollback** | Nút rollback tồn tại trong CI/CD | Phiên bản đích tương thích schema và dữ liệu; rollback đúng phạm vi, đo được kết quả |
| **Có vùng dự phòng** | Region B có cluster và load balancer | Region B phục vụ lưu lượng thực tế mô phỏng, đủ công suất và dữ liệu; có thể chuyển về |
| **Có backup** | Job backup báo Success | Bản sao đọc được, giải mã được, restore được trên môi trường cô lập và vượt phép kiểm tra tính đúng đắn |
| **Có replication** | Replica báo healthy | Biết độ trễ, khả năng mất dữ liệu, cách chọn một writer, cách tránh split-brain |
| **Có runbook** | Tài liệu mô tả vài bước | Người trực đúng quyền hoàn thành bài thử theo runbook; có điểm dừng và phê duyệt |
| **Có monitoring** | Dashboard hiển thị màu xanh | Dữ liệu còn mới, đo đúng hành trình người dùng, phát hiện backlog và lỗi dữ liệu |
| **Có người trực** | Lịch on-call có tên | Người thực sự nhận page, đủ quyền, có đường điều phối dự phòng |

Một kết quả **PASS** chỉ hợp lệ cho **kịch bản, thời điểm, vùng, phiên bản và giới hạn** đã được thử. Không kết luận “DR đã kiểm thử” khi mới thử mở console hoặc restore một bản backup nhỏ trên máy cá nhân.

### 1.1. Ba trục đánh giá một phương án khôi phục

1. **Thực thi được:** Có công cụ, kết nối, danh tính, quyền, dữ liệu và người chịu trách nhiệm.
2. **An toàn và đúng:** Không làm mất giao dịch ngoài giới hạn được chấp nhận, không tạo writer thứ hai, không lặp thanh toán, không làm lộ dữ liệu.
3. **Tạo được kết quả người dùng:** Hành trình đăng nhập, tạo đơn, thanh toán, đặt lịch hoặc báo cáo thực sự hoàn tất đúng; không chỉ một container Running.

Khả năng vận hành tốt phải đạt cả ba, có thể với **phạm vi giới hạn** đã ghi rõ. Một phương án nhanh nhưng có nguy cơ mất dữ liệu không được xem là tốt chỉ vì đáp ứng tiêu chí thời gian.

## 2. Chọn kịch bản theo hành trình người dùng và hậu quả

Trước khi thử rollback hay chuyển vùng, cần nêu rõ **dịch vụ nào, người dùng nào, trạng thái dữ liệu nào và rủi ro nào**. Cùng một biện pháp kỹ thuật có thể an toàn với dịch vụ đọc thông tin nhưng nguy hiểm với thanh toán hoặc đặt lịch.

| Kịch bản | Ảnh hưởng dự kiến | Phương án cần đánh giá | Rủi ro nổi bật |
| --- | --- | --- | --- |
| Bản phát hành mới gây 5xx | Người dùng không hoàn tất yêu cầu | Rollback ứng dụng, tắt flag, canary | Schema/contract không còn tương thích |
| Sai cấu hình routing | Một phân đoạn traffic timeout | Rollback config hoặc chuyển traffic | Lộ sai endpoint, trùng request, cache sai |
| Region mất khả năng phục vụ | Nhiều hành trình ngừng | Chuyển vùng, giảm chức năng, điều phối vendor | Dữ liệu trễ, công suất, split-brain |
| Database bị xóa/sửa nhầm | Bản ghi nghiệp vụ không đúng | PITR/restore cô lập/đối soát | Mất cập nhật sau thời điểm khôi phục |
| Queue bị replay hoặc consumer lỗi | Trễ hoặc lặp xử lý | Dừng/replay có kiểm soát, xử lý DLQ | Xử lý trùng, sai thứ tự, tác động downstream |
| Payment provider suy giảm | Giao dịch trạng thái chưa rõ | Chuyển provider có điều kiện, degrade | Thu tiền trùng, mất thông tin idempotency |
| IAM/control plane bị lỗi | Không thao tác khôi phục được | Quy trình quyền khẩn, đường điều phối khác | Bỏ kiểm soát hoặc không có audit |

**Không chọn biện pháp chỉ theo nhãn alert.** Khi queue trễ nhưng hành trình chính chưa bị ảnh hưởng, có thể cần theo dõi thay vì failover toàn hệ thống. Khi có bằng chứng một khoản thanh toán bị trừ nhưng đơn chưa tạo, phải ưu tiên toàn vẹn dữ liệu dù tỷ lệ 5xx thấp.

### 2.1. Hồ sơ kịch bản tối thiểu

- **Scenario ID** và tiêu đề theo thất bại giả định, ví dụ “checkout rollout lỗi sau migration”.
- **Hành trình/sản phẩm** và các vùng, tenant, nhóm người dùng chịu tác động.
- **RTO, RPO, SLO** và hạn nghiệp vụ đã được phê duyệt cho kịch bản, nếu có.
- **Sơ đồ phụ thuộc**: dữ liệu, payment, identity, DNS, network, traffic gateway, queue, IAM.
- **Chủ sở hữu và tuyến trực**: người đề xuất, thực hiện, phê duyệt, quan sát, IC, Communications.
- **Giả định kiểm thử**, những điều không được phép làm và giới hạn môi trường.
- **Bằng chứng nghiệm thu**: thời gian phục hồi, mất dữ liệu, kết quả end-to-end và backlog.

Đừng sử dụng “region A lỗi” mà không nói rõ đó là **AZ mất kết nối, load balancer lỗi, database primary lỗi hay cả control plane lỗi**. Các trường hợp này có đường khôi phục khác nhau.

## 3. RTO, RPO và bằng chứng phục hồi

### 3.1. Các mục tiêu không nên bị hiểu sai

| Thuật ngữ | Ý nghĩa dùng khi thiết kế | Ví dụ minh họa |
| --- | --- | --- |
| **RTO (Recovery Time Objective)** | Mục tiêu giới hạn thời gian cần khôi phục dịch vụ/chức năng sau gián đoạn theo kịch bản | Khôi phục hành trình đặt đơn trong mục tiêu 45 phút |
| **RPO (Recovery Point Objective)** | Mức mất dữ liệu tối đa chấp nhận được, thể hiện bằng khoảng cách thời gian của điểm phục hồi so với thời điểm sự cố | Chấp nhận điểm phục hồi cách thời điểm lỗi tối đa 5 phút với dữ liệu cho phép |
| **SLO / SLI** | Mục tiêu và chỉ số đo mức phục vụ người dùng; không đồng nhất RTO/RPO | Tỷ lệ đặt đơn hợp lệ hoàn tất, p95 latency |
| **Actual recovery time** | Thời gian quan sát được từ mốc đo đã định tới lúc đạt tiêu chí phục hồi | Từ first impact đến recovered_at theo bằng chứng |
| **Actual data loss** | Phần dữ liệu/ghi nhận nghiệp vụ thực sự thiếu hoặc không thể khôi phục | Số giao dịch cần đối soát, bản ghi bị mất hoặc sai |
| **MTTR** | Trung bình thời gian sửa/khôi phục theo định nghĩa tổ chức; không phải giới hạn cam kết cho từng incident | Thống kê trên tập sự cố có phương pháp đo rõ |

**RPO không phải thời lượng restore.** Một backup từ 01:00 có thể restore xong lúc 01:15 nhưng vẫn mất cập nhật từ 01:00 tới lúc xảy ra lỗi nếu không có log bổ sung. **RTO không được tính chỉ từ lúc kỹ sư nhấn nút restore** nếu người dùng đã bị gián đoạn từ trước.

### 3.2. Ví dụ đo thời gian có cùng mốc

Giả sử:

- 09:00: Dấu hiệu tác động người dùng đầu tiên theo telemetry.
- 09:04: Alert được nhận.
- 09:08: Incident được tuyên bố, IC điều phối.
- 09:12: Quyết định chọn phương án rollback.
- 09:17: Hoàn tất lệnh rollback.
- 09:23: Hành trình người dùng trở lại mức đạt yêu cầu và ổn định theo cửa sổ đã định.
- 09:35: Đối soát dữ liệu tồn, xác nhận không còn tác động chưa kiểm soát.

Theo định nghĩa của bài tập, **thời gian từ first impact đến phục hồi chức năng ở 09:23 là 23 phút**, không phải 5 phút thực hiện lệnh. Nếu điều kiện recovered đòi hỏi hoàn tất đối soát ở 09:35, mốc recovered phải căn cứ chính sách và phạm vi đó; không tự bỏ qua phần dữ liệu.

### 3.3. Đánh giá RPO bằng dữ liệu thực

Ví dụ dữ liệu doanh nghiệp được ghi liên tục:

1. Ghi **recovery point** thực có thể restore (backup, snapshot, log position).
2. Xác định **thời điểm dữ liệu mới nhất tồn tại** trong bản phục hồi.
3. Đối chiếu các giao dịch **đã được hệ thống chấp nhận/commit** nhưng chưa xuất hiện ở điểm phục hồi.
4. Tính độ lệch thời gian và số bản ghi có ý nghĩa nghiệp vụ.
5. Kiểm tra dữ liệu có thể **replay hoặc đối soát** từ nguồn chuẩn khác, không mặc định mọi bản ghi thiếu là mất vĩnh viễn.

Không kết luận “RPO=0” chỉ vì có replica đồng bộ: cần chứng minh **cơ chế commit, failover, fencing và dữ liệu thực tế** trong kịch bản được thử. Với giao dịch tài chính hoặc dữ liệu nhạy cảm, các tiêu chí mất dữ liệu có thể nghiêm ngặt hơn và do owner nghiệp vụ/tuân thủ quyết định.

## 4. Tiền điều kiện chung trước mọi bài thử khôi phục

Một bài test tốt bắt đầu bằng việc bảo đảm **có thể dừng**, **không chạm nhầm production**, và **biết điều cần đo**.

### 4.1. Phân công vai trò

| Vai trò | Trách nhiệm trong bài thử |
| --- | --- |
| **Exercise Controller / Test Lead** | Quản lý phạm vi, inject, điều kiện dừng, giữ quyền kết thúc diễn tập |
| **Service Owner / Technical Lead** | Xác định trạng thái hệ thống, phương án, rủi ro kỹ thuật và phép kiểm chứng |
| **Data Owner / Database Lead** | Phê duyệt kế hoạch dữ liệu, replication, restore, đối soát, giới hạn mất mát |
| **Traffic / Platform Owner** | Kiểm tra routing, công suất đích, DNS, LB/service mesh và khả năng failback |
| **IAM/Security** | Quyền JIT/break-glass, audit, bảo vệ dữ liệu thử và quyền truy cập |
| **Incident Commander** | Trong game day có điều phối, duy trì nhận thức chung và xử lý quyết định liên đội |
| **Communications Lead** | Thông tin rõ đây là diễn tập; nếu có ảnh hưởng thật, theo quy trình incident |
| **Scribe / Observer** | Ghi thời gian, quyết định, log, bằng chứng, điểm bị chặn và kết quả |

Không phải mọi bài test nhỏ đều cần đủ tám người. Tuy nhiên khi có quyền root, thay đổi routing production hoặc dữ liệu thật, **phê duyệt và giám sát phù hợp** phải được định nghĩa trước.

### 4.2. Danh sách tiền điều kiện

- [ ] Có **test ID, môi trường, region/cluster/tài nguyên đích**, mốc thời gian và giới hạn lưu lượng.
- [ ] Có người **phê duyệt bài test**, owner chính, người giám sát và người có quyền dừng.
- [ ] Có **baseline** về journey SLI, error rate, latency, số request, lag và trạng thái dữ liệu.
- [ ] Công cụ đo đủ mới, có **đường giám sát độc lập** nếu nguồn chính có thể lỗi.
- [ ] Xác định thay đổi gần đây, schema/version, session, cache và phụ thuộc bên ngoài.
- [ ] Đã kiểm tra công suất, quota, network, khóa mã hóa và quyền JIT khi bài test cần.
- [ ] Có **giới hạn blast radius**, phương án hoàn tác và điều kiện không thể hoàn tác.
- [ ] Có dữ liệu thử an toàn, giao dịch tổng hợp không làm phát sinh tiền thật hoặc thông báo ngoài ý muốn.
- [ ] Không có major incident production đang diễn ra khiến bài test tranh chấp nguồn lực.
- [ ] Có kênh điều phối, timeline và cách đánh dấu thông tin **EXERCISE/TEST** để tránh báo động giả.

Nếu thiếu một điều kiện quan trọng, **hoãn hoặc thu hẹp phép thử**, không “đánh dấu hoàn thành” bằng giải thích miệng.

## 5. Các loại rollback và điều cần chứng minh

**Rollback** không phải một phép toán chung cho mọi trạng thái. Quay lại image ứng dụng, đảo feature flag và restore database giải quyết những lớp khác nhau.

| Loại rollback | Phạm vi thay đổi | Tiền điều kiện và rủi ro |
| --- | --- | --- |
| **Application binary/deployment** | Trả code/container về phiên bản trước | Schema, API contract, event format, phiên đăng nhập và trạng thái mới phải tương thích |
| **Configuration** | Trả config routing, timeout, feature setting về bản trước | Config cũ còn hợp lệ với phụ thuộc hiện tại; phiên bản và secrets được xử lý đúng |
| **Feature flag** | Tắt/giảm phạm vi một chức năng mới | Có đường fallback, không bỏ bước bắt buộc; tác động dữ liệu đã tạo phải được quản lý |
| **Infrastructure configuration** | Trả cấu hình gateway, autoscaler, network hoặc tài nguyên về trạng thái trước | Thay đổi có thể ảnh hưởng rộng; cần scope, dependency và rollback chain |
| **Database schema/data** | Đảo migration hoặc phục hồi dữ liệu | Nhiều thao tác không thể đảo an toàn; có thể cần forward fix, PITR và đối soát |
| **Traffic routing** | Đưa traffic từ phiên bản/vùng mới về nơi cũ | Session, dữ liệu, công suất, cache và tính nhất quán phải được bảo đảm |

**Rollback application không rollback dữ liệu.** Một phiên bản code cũ có thể chạy được nhưng đọc sai cột mới, sự kiện mới hoặc trạng thái giao dịch đã được commit; khi đó cần phương án tương thích hoặc sửa tiến (forward fix).

### 5.1. Các thông số cần ghi trước bài rollback

1. **Current release** và **target known-good release**, link artifact được ký/xác minh phù hợp.
2. **Thay đổi schema/contract** từ target đến current: bảng, cột, enum, event payload, API.
3. **Migration đã chạy** và liệu có thay đổi phá hủy hay đã ghi dữ liệu theo format mới.
4. **Traffic/cohort** bị ảnh hưởng và khả năng giảm phạm vi bằng canary/feature flag.
5. **Thời gian thực thi dự kiến** và điều kiện quan sát sau thay đổi.
6. **Phương án dừng/hoàn tác hoặc forward fix** nếu rollback không an toàn.
7. **Người có quyền và phê duyệt** theo environment/rủi ro.
8. **Cách xác minh** bằng hành trình người dùng và dữ liệu downstream.

Mỗi dòng phải có nguồn thật (repository, deployment history, migration log, data owner). Không sử dụng “phiên bản cũ chạy ổn tuần trước” làm chứng cứ đủ để rollback hôm nay.

## 6. Kiểm thử rollback ứng dụng và cấu hình

### 6.1. Lộ trình kiểm thử tăng dần

1. **Static review:** Kiểm tra version, changelog, migration, manifests và danh sách feature flags.
2. **Dry-run/preview nếu nền tảng hỗ trợ:** Xác minh chính xác tài nguyên sẽ thay đổi, không nhầm cluster/account.
3. **Sandbox hoặc staging tương đồng:** Triển khai phiên bản hiện tại, mô phỏng dữ liệu/cấu hình cần thiết rồi rollback.
4. **Canary trong phạm vi được duyệt:** Chuyển một tỷ lệ nhỏ traffic thử an toàn sang phiên bản đích khi phù hợp.
5. **Verification:** Kiểm tra chức năng, dependency, SLI, log, số liệu theo cohort và tính đúng đắn dữ liệu.
6. **Đánh giá mở rộng hoặc dừng:** Dựa trên tiêu chí đã chấp thuận, không chỉ “không thấy alert”.
7. **Cleanup và record:** Khôi phục cấu hình test, lưu deployment/change ID, quyền và bằng chứng.

**Không chạy rollback toàn bộ production để “thử xem có được không”** khi chưa có phạm vi và phê duyệt. Kịch bản kỹ thuật phải chọn mức thử có rủi ro phù hợp.

### 6.2. Kiểm tra trường hợp schema và dữ liệu đã tiến về phía trước

Giả sử:

- Phiên bản **v1** ghi trạng thái thanh toán thành ba giá trị: PENDING, PAID, FAILED.
- Phiên bản **v2** mở rộng thêm REQUIRES_RECONCILIATION và dùng một cột dữ liệu mới.
- Migration đã cập nhật dữ liệu đang có; v2 bắt đầu ghi giá trị mới.

Rollback code v2 → v1 có thể khiến v1 **không xử lý được trạng thái mới**, dù image v1 đã từng hoạt động tốt. Kiểm thử phải xác nhận **backward/forward compatibility**, đặc biệt với:

| Thành phần | Câu hỏi cần kiểm chứng |
| --- | --- |
| Database schema | Phiên bản cũ có đọc/ghi được sau migration không? |
| Enum/field value | Có giá trị mới mà code cũ không nhận diện không? |
| API contract | Client/consumer mới có gọi endpoint hoặc format cũ được không? |
| Event schema | Consumer cũ có xử lý message mới mà không mất dữ liệu không? |
| Cache/session | Phiên và cache do v2 tạo có dùng được với v1 không? |
| Background job | Job của v2 có còn chạy sau rollback làm sai trạng thái không? |
| Feature flag | Tắt flag có trả kết quả người dùng về hành trình hợp lệ không? |

### 6.3. Mẫu expand–migrate–contract

Để giảm rủi ro rollback, có thể thực hiện thay đổi dữ liệu theo giai đoạn:

1. **Expand:** Bổ sung schema/API tương thích, chưa bỏ cấu trúc cũ.
2. **Migrate/backfill:** Chuyển dữ liệu có kiểm soát, đo đúng đắn và xử lý lỗi từng phần.
3. **Switch:** Chuyển code/traffic sang đường mới, có cách quay lại phù hợp.
4. **Contract:** Chỉ xóa trường/đường cũ sau khi không còn consumer cần và cửa sổ rollback đã được quản lý.

Đây là **chiến lược thiết kế tương thích**, không chứng minh mọi migration đều đảo được. Các thao tác như xóa cột, đổi nghĩa dữ liệu hoặc chuyển đổi mất thông tin có thể yêu cầu **forward fix hoặc restore/đối soát**, không có lệnh rollback đơn giản.

### 6.4. Tiêu chí PASS cho một bài rollback

Một bài test rollback **PASS** khi:

- Đúng version/tài nguyên/phạm vi được chọn;
- người được ủy quyền thực hiện và có audit;
- hành trình quan trọng trở lại mức đạt yêu cầu theo cửa sổ quan sát đã định;
- không sinh lỗi dữ liệu mới, không làm hỏng consumer/queue/contract;
- có thể giải thích trạng thái cuối của release, config và traffic;
- các hành động tồn đọng có owner.

Nếu chỉ rollback được binary nhưng không thể chứng minh hành trình thanh toán hoàn tất đúng, kết quả là **PASS WITH LIMITATIONS** hoặc **FAIL** tùy tiêu chí bài test, không phải PASS mặc định.

## 7. Ví dụ runbook rollback an toàn

Đoạn mẫu dưới đây minh họa **logic quyết định**, không phải script thực thi cho một nền tảng cụ thể.

~~~yaml
runbook_id: rb-checkout-release-rollback
service_id: checkout-api
environment: production
owner_team: commerce-reliability
trigger:
  - verified_checkout_journey_degradation
  - credible_correlation_with_recent_release

preconditions:
  - identify_current_and_target_release
  - confirm_schema_and_event_compatibility
  - confirm_no_data_loss_or_duplicate_payment_risk
  - verified_observability_for_affected_cohorts
  - authorized_operator_and_required_approval

scope:
  first_stage: approved_canary_or_limited_cohort
  target_region: explicitly_selected
  forbidden_default: all_regions

stop_conditions:
  - unexpected_data_corruption
  - rising_error_rate_outside_test_scope
  - loss_of_reliable_verification_signals
  - inability_to_recover_or_observe_target_state

verification:
  - valid_checkout_success_ratio
  - p95_checkout_latency
  - payment_order_consistency
  - queue_age_and_dead_letter_count
  - affected_region_and_payment_method_coverage

audit:
  require_incident_or_change_id: true
  record_actor_approver_timestamp: true
  record_previous_and_target_versions: true
  require_post_action_summary: true
~~~

**Đây là YAML minh họa để soạn và review runbook**, không phải schema có thể chạy trực tiếp. Trong hệ thống thật, mọi thao tác phải liên kết tới **công cụ deploy có quản lý phiên bản, quyền và quy trình phê duyệt**; không gắn mật khẩu hoặc khóa vào YAML.

## 8. Chuyển lưu lượng: Từ route tới kết quả người dùng

Traffic shift không chỉ là chuyển 100% request sang một địa chỉ khác. Hệ thống có thể dùng:

- **Load balancer hoặc gateway weights:** Điều chỉnh tỷ lệ sang backend/vùng khác.
- **Service mesh/canary routing:** Chuyển traffic theo header, cohort, version hoặc trọng số.
- **DNS routing:** Thay đổi câu trả lời hoặc bản ghi, chịu ảnh hưởng TTL, resolver cache và kết nối tồn tại.
- **Global traffic management:** Điều phối vùng dựa trên health/routing rule và khả năng vùng đích.
- **Queue/consumer routing:** Chuyển nơi xử lý công việc bất đồng bộ, cần quản lý thứ tự/idempotency.
- **Provider switching:** Chuyển tích hợp ngoài tổ chức, như payment vendor hoặc dịch vụ gửi thông báo.

Mỗi phương án có **độ trễ hội tụ, rủi ro trạng thái và tiêu chí khôi phục riêng**. Chuyển DNS không bảo đảm mọi client ngay lập tức chuyển vùng; đổi LB weight cũng không bảo đảm connection/session tồn tại đã rời backend cũ.

### 8.1. Kiểm tra những thành phần dễ bị bỏ sót

| Thành phần | Câu hỏi trước khi chuyển traffic | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| **Capacity/quota** | Vùng đích đủ tài nguyên ở lưu lượng tăng dần và peak dự kiến không? | Chuyển lỗi từ nơi cũ sang nơi mới |
| **Session affinity** | Người dùng có session ở vùng cũ; có thể chuyển được không? | Đăng xuất, mất trạng thái giỏ hàng |
| **DNS/cache/connection** | TTL và thời gian tồn tại kết nối có khiến lưu lượng chảy hai bên lâu? | Người dùng nhận kết quả không nhất quán |
| **Dữ liệu và replication** | Vùng đích đọc/ghi dữ liệu nào, lag bao nhiêu, có writer duy nhất? | Mất/nhân bản giao dịch, split-brain |
| **Queue/consumer** | Cả hai vùng có cùng đọc hàng đợi; event có thể xử lý trùng? | Email, đơn hàng, công việc nền lặp |
| **Secrets/certificates** | Khóa, certificate, IAM và KMS cần thiết đã sẵn sàng? | Backend đích chạy nhưng không xử lý giao dịch |
| **Phụ thuộc vendor** | Vendor cho phép vùng đích, endpoint/callback có đúng không? | Tích hợp ngoài lỗi dù backend khỏe |
| **Telemetry** | Có metric theo phiên bản/vùng và nguồn đo người dùng độc lập? | Không biết cần tiếp tục hay dừng |
| **Failback** | Khi nào có thể đưa traffic về, dữ liệu có cần đồng bộ lại không? | Lặp sự cố hoặc tạo hai nguồn dữ liệu |

### 8.2. Phân biệt active–passive và active–active

**Active–passive:** Vùng B có thể nhận traffic sau khi kiểm tra năng lực và quyền ghi. Rủi ro chính là **độ mới của dữ liệu, thời gian khởi động và xác nhận vùng A không còn ghi**.

**Active–active:** Hai vùng cùng phục vụ theo thiết kế; cần cơ chế xử lý dữ liệu xuyên vùng, conflict resolution và idempotency được chứng minh. Không thể chỉ “bật hai vùng” để biến hệ thống một-writer thành active–active.

Trong cả hai, cần xác định **source of truth, điểm commit và quyền ghi hợp lệ** trước khi chuyển công việc thay đổi dữ liệu.

## 9. Thử chuyển lưu lượng tăng dần có giới hạn an toàn

### 9.1. Chiến lược thử theo tỷ lệ

Trong một môi trường giả định đã phê duyệt, có thể chuyển traffic theo từng mức **1% → 5% → 20% → 50% → 100%**. Những tỷ lệ này chỉ là **ví dụ về kỷ luật tăng dần**, không phải quy tắc chuẩn; một số loại dữ liệu hoặc kiến trúc không cho phép pha trộn vùng theo cách này.

Ở mỗi mức:

1. Kiểm tra **tỷ lệ yêu cầu hợp lệ hoàn tất, p95/p99 latency, lỗi, saturation, kết quả nghiệp vụ**.
2. So sánh theo **source/destination, cohort, payment method, tenant/region**.
3. Theo dõi **CPU, kết nối, DB pool, quota, queue age, cache miss và giới hạn vendor**.
4. Kiểm tra hiệu lực routing trên request thật hoặc giao dịch thử an toàn, không chỉ nhìn cấu hình.
5. Ghi khoảng quan sát; nếu lỗi tăng vượt ngưỡng, **dừng mở rộng**.
6. Kiểm tra khả năng quay về trạng thái trước khi đi bước tiếp theo.

Đối với thanh toán, đặt lịch và dữ liệu có trạng thái, việc chuyển dần chỉ được thực hiện sau khi chứng minh **mỗi request/transaction được xử lý đúng một cách logic** hoặc được thiết kế chống trùng an toàn. Không mặc nhiên bật gửi song song giao dịch thật tới hai provider để thử.

### 9.2. Phân biệt các dạng lưu lượng thử

| Kiểu | Dùng khi | Cảnh báo |
| --- | --- | --- |
| **Synthetic request** | Kiểm tra hành trình an toàn đã chuẩn bị | Tránh giao dịch tiền thật/thông báo thật; cần dữ liệu thử phù hợp |
| **Canary traffic** | Thử một cohort được phê duyệt có khả năng đo riêng | Chỉ thích hợp khi tương thích dữ liệu/contract |
| **Mirrored/shadow traffic** | So sánh xử lý theo một tuyến không gây tác dụng phụ | Không mirror lệnh ghi thanh toán/đơn hàng tới hệ thống có thể commit thật |
| **Failover rehearsal** | Chuyển có kiểm soát sau khi xác nhận fencing/capacity | Cần điều kiện ngăn ghi kép, kiểm tra lag và failback |
| **Load/capacity test** | Xác minh vùng đích chịu tải | Không tạo tải production vượt giới hạn hoặc làm cạn quota |

**Shadow traffic** chỉ an toàn khi tuyến bóng không tạo tác dụng phụ hoặc có cách cô lập/chặn ghi được kiểm chứng. “Chỉ là traffic thử” không đủ để chứng minh một thanh toán sẽ không bị thu tiền hai lần.

### 9.3. Một cây quyết định traffic shift

~~~mermaid
flowchart TD
    A["Có đề xuất chuyển lưu lượng"] --> B{"Dữ liệu đích đủ mới và có write ownership rõ?"}
    B -->|"Không / chưa biết"| C["Dừng; gọi Data Owner, kiểm tra lag/fencing"]
    B -->|"Có"| D{"Công suất, quyền và phụ thuộc đích đã xác minh?"}
    D -->|"Chưa"| E["Không mở rộng; xử lý thiếu hụt trước"]
    D -->|"Có"| F["Chuyển phạm vi nhỏ được duyệt"]
    F --> G{"SLI người dùng, dữ liệu và saturation đạt?"}
    G -->|"Không"| H["Dừng, giảm về mức trước nếu an toàn; đánh giá lại"]
    G -->|"Có"| I["Theo dõi khoảng đủ đại diện, tăng dần nếu được phép"]
    I --> J{"Đã đạt mục tiêu phục hồi và vẫn an toàn?"}
    J -->|"Chưa"| H
    J -->|"Có"| K["Ghi trạng thái mới, kế hoạch failback và xác nhận recovery"]
~~~

**Chỉ một phía có quyền ghi** là yêu cầu thông thường của kiến trúc một-writer. Nếu hệ thống chủ đích dùng nhiều writer, cây quyết định phải được thay bằng runbook dành riêng cho mô hình nhất quán của nó.

## 10. Fencing, replication và phòng tránh split-brain

### 10.1. Vì sao failover không chỉ là đổi địa chỉ?

Giả sử database primary ở Region A mất liên lạc với Region B. Region B không thể chắc A đã ngừng ghi, trong khi DNS hoặc các client cũ vẫn có thể kết nối A. Nếu nâng B thành primary mà không **fencing** A, có thể xuất hiện **hai writer** với những cập nhật khác nhau.

**Fencing** là cơ chế ngăn node/primary cũ tiếp tục thực hiện ghi hợp lệ hoặc ngăn các client ghi vào nó theo thiết kế hệ thống. Cách thực hiện phụ thuộc công nghệ: quorum/consensus, lease/epoch, STONITH, kiểm soát truy cập ghi hoặc công cụ failover hỗ trợ. Không dùng một lệnh chung cho mọi loại database.

### 10.2. Những dữ kiện cần xác minh trước khi chuyển

- **Replication mode:** Đồng bộ, bất đồng bộ, logical/physical, multi-region hoặc custom.
- **Replication lag / replay position:** Điểm log áp dụng cuối ở vùng đích; có gap chưa được xử lý không?
- **Write ownership:** Ai cấp quyền ghi, có cơ chế xác định primary và fencing khi mạng phân vùng?
- **Quorum/consensus:** Điều gì xảy ra khi hai phía mất liên lạc, có tình huống không đủ quorum?
- **Pending transactions:** Giao dịch đã ACK ở phía ứng dụng có được commit bền vững ở đích?
- **Connection drain:** Client đang giữ session tới vùng cũ sẽ bị cắt, retry hay chuyển như thế nào?
- **Failback path:** Khi vùng A trở lại, làm sao đối soát/đồng bộ trước khi cho ghi trở lại?

**Không dùng lag=0 tại một thời điểm làm bảo đảm mất dữ liệu bằng 0** nếu chưa hiểu commit semantics. Khi không chứng minh được ownership và dữ liệu, an toàn hơn có thể là tạm dừng ghi, phục vụ read-only hoặc suy giảm một chức năng theo chính sách.

### 10.3. Dấu hiệu dừng ngay bài failover

- Không xác định được writer hợp lệ hoặc có dấu hiệu hai vùng cùng ghi.
- Replication lag vượt giới hạn hoặc không đo được tính nhất quán dữ liệu.
- Vùng đích có error rate/capacity xấu hơn sau chuyển.
- Khóa mã hóa, secrets hoặc quyền dữ liệu không hoạt động ở vùng mới.
- Kênh quan sát mất hoặc bằng chứng sau chuyển không còn tin cậy.
- Có dữ liệu người dùng sai, thanh toán trùng hoặc sự kiện bị replay không kiểm soát.

Khi chạm điều kiện dừng, **IC và owner dữ liệu** phải đánh giá lại. Không tự trả traffic về vùng cũ nếu việc đó cũng tạo writer thứ hai; cần một **kế hoạch failback an toàn riêng**.

## 11. Backup, snapshot, replication và PITR khác nhau

Một số cơ chế giúp giảm RPO hoặc tăng tốc recovery, nhưng chúng **không thay thế lẫn nhau**.

| Cơ chế | Điểm mạnh | Giới hạn cần kiểm thử |
| --- | --- | --- |
| **Full backup** | Có thể xây lại dữ liệu từ một bản sao độc lập | Thời gian restore lớn; dữ liệu mới sau backup có thể thiếu |
| **Incremental/differential backup** | Giảm khối lượng sao lưu giữa các lần full | Phụ thuộc chuỗi backup, cần chứng minh tất cả phần còn dùng được |
| **Snapshot** | Khôi phục trạng thái volume/storage nhanh trong điều kiện phù hợp | Có thể crash-consistent chứ chưa application-consistent; cần phối hợp nhiều volume |
| **WAL/binlog/transaction log** | Hỗ trợ phát lại tới điểm mong muốn (PITR) nếu chain hợp lệ | Log thiếu hoặc bị hỏng làm không đạt được điểm phục hồi |
| **Continuous replication** | Giữ bản sao nóng và giảm thời gian chuyển vùng | Có thể sao chép **cả dữ liệu sai/xóa nhầm**, không thay backup tách biệt |
| **Immutable/offline backup** | Giảm rủi ro sửa/xóa trái phép theo thiết kế | Vẫn cần khóa giải mã, danh tính, retention và thử restore |
| **Export logic** | Hữu ích để di chuyển/khôi phục một phần dữ liệu | Khả năng khôi phục quan hệ, schema và thứ tự có thể phức tạp |

**Replication không phải backup.** Một câu lệnh xóa nhầm có thể được replica sao chép rất nhanh; khi đó cả hai vùng cùng mất dữ liệu. Khả năng khôi phục trước lỗi cần bản backup/log có thời gian lưu và quyền bảo vệ phù hợp.

### 11.1. Các điều kiện phải kiểm tra cho bản sao lưu

1. **Backup coverage:** Cơ sở dữ liệu, object storage, metadata, secrets references, cấu hình và log cần khôi phục có được bao gồm?
2. **Consistency:** Bản sao nhất quán ở mức storage, database, hay toàn bộ hành trình nhiều hệ thống?
3. **Recoverability:** Có thể restore hoàn chỉnh, định dạng/phiên bản engine còn hỗ trợ không?
4. **Isolation:** Backup có thể bị xóa/sửa bởi cùng quyền với production hay nằm trong failure domain riêng?
5. **Retention:** Có đủ mốc thời gian để quay lại trước một lỗi phát hiện muộn?
6. **Encryption and keys:** Khóa còn sử dụng được khi một vùng, IdP hoặc KMS suy giảm không?
7. **Chain integrity:** Full, incremental và transaction log liên tục, không thiếu đoạn?
8. **Access and audit:** Ai có quyền đọc/phục hồi dữ liệu, ghi lại thao tác và thu hồi quyền?
9. **Restore destination:** Có tài nguyên/công suất/chi phí để phục hồi trong môi trường cô lập?
10. **Business validation:** Có nguồn độc lập để đối soát số lượng, trạng thái, giao dịch và quan hệ dữ liệu?

Không xem một checksum file backup là bằng chứng đủ rằng hệ thống sau restore có thể chạy hành trình người dùng đúng.

## 12. Khôi phục dữ liệu theo điểm thời gian (PITR)

### 12.1. Nguyên lý

PITR (point-in-time recovery) thường kết hợp một bản backup nền với transaction log để phục hồi database **đến một mốc đã chọn**. Trong bài toán xóa nhầm dữ liệu lúc 10:15, một điểm ngay trước thao tác sai có thể là mục tiêu, nhưng điều này phụ thuộc khả năng log và cách các giao dịch được commit.

**Vấn đề:** Phục hồi toàn bộ database về trước 10:15 có thể **loại bỏ cả những giao dịch hợp lệ** được ghi sau đó. Vì vậy, với lỗi logic trên một bảng, tổ chức có thể ưu tiên restore **vào môi trường cô lập**, trích xuất và đối soát dữ liệu cần sửa, thay vì ghi đè production ngay lập tức.

### 12.2. Các câu hỏi quyết định

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Lỗi bắt đầu lúc nào, bằng chứng có độ tin cậy nào? | Chọn điểm phục hồi sai có thể đưa dữ liệu lỗi trở lại |
| Log có đầy đủ từ base backup tới recovery point? | Thiếu chain sẽ không phục hồi đúng mốc |
| Database có nhiều shard/cluster hoặc hệ thống ngoài? | Phục hồi từng nơi có thể lệch trạng thái giao dịch |
| Có giao dịch hợp lệ sau điểm phục hồi? | Cần phương án bảo tồn/replay/đối soát các ghi hợp lệ |
| Có dữ liệu thanh toán, phiếu đặt lịch, báo cáo pháp lý? | Không được tùy tiện coi mất dữ liệu trong RPO là chấp nhận được |
| Có quyền, khóa giải mã và nơi restore? | Backup không dùng được nếu không thể truy cập/giải mã |
| Có thể kiểm thử trên bản cô lập? | Giảm nguy cơ làm hỏng production trong khi điều tra |

**RPO là mục tiêu thiết kế**, không phải giấy phép tự động chấp nhận mất dữ liệu nhạy cảm. Việc chấp nhận mất/cập nhật lại dữ liệu nào cần có **thẩm quyền nghiệp vụ, kỹ thuật và các nghĩa vụ áp dụng**.

## 13. Quy trình kiểm thử restore trong môi trường cô lập

### 13.1. Trình tự từ chuẩn bị tới nghiệm thu

~~~mermaid
flowchart TD
    A["Chọn kịch bản mất/sai dữ liệu và recovery point"] --> B["Xác nhận owner, approval, backup chain, keys và nơi cô lập"]
    B --> C{"Nguồn backup/log đầy đủ và an toàn?"}
    C -->|"Không"| D["Đánh dấu BLOCKED/FAIL; sửa nguồn hoặc phương án"]
    C -->|"Có"| E["Restore vào môi trường cô lập, ghi thời gian bắt đầu"]
    E --> F["Kiểm tra engine/schema/index và dữ liệu có thể đọc"]
    F --> G["Đối soát bản ghi, transaction, quan hệ và dữ liệu downstream"]
    G --> H{"Đạt mức đúng đắn và điểm phục hồi yêu cầu?"}
    H -->|"Không"| I["Phân tích gap, giữ bằng chứng, không ghi đè production"]
    H -->|"Có"| J["Kiểm tra hành trình giả lập & báo cáo RTO/RPO quan sát được"]
    J --> K["Thu hồi quyền, dọn môi trường test, cải tiến runbook"]
~~~

**Không phải mục tiêu của bài test:** Dùng quyền cao nhất ghi đè production chỉ để biết backup restore được hay không. Bắt đầu ở nơi **cô lập và có dữ liệu thử/anonymized** nếu phù hợp, với bản sao có độ tương đồng đã được đánh giá.

### 13.2. Các bước kỹ thuật cần ghi bằng chứng

1. **Chọn restore point:** Nêu backup ID, thời điểm, transaction log position và nguyên nhân chọn mốc.
2. **Xác minh tính sẵn sàng:** File/volume tồn tại, checksum/manifest hợp lệ, khóa giải mã và quyền truy cập vẫn dùng được.
3. **Cấp nơi thử:** Kết nối tới mạng thử có giới hạn, đủ storage/CPU/IOPS, chặn gửi webhook/email/thanh toán thật.
4. **Bắt đầu đo thời gian:** Tách thời gian chuẩn bị, copy, restore, replay log, rebuild index và application verification.
5. **Kiểm tra engine/schema:** Version, extension, collation, index, permissions và đường kết nối ứng dụng.
6. **Đối soát tính đúng đắn:** Đếm bản ghi/khóa/quan hệ, mẫu giao dịch, ledger, version/sequence và những invariants nghiệp vụ.
7. **Kiểm tra hậu quả liên hệ thống:** Order–Payment–Inventory hoặc Appointment–Slot–Payment có nhất quán không?
8. **Chạy hành trình end-to-end an toàn:** Không phát thông báo hay charge thật; kiểm tra những luồng được xác định trong tiêu chí.
9. **Ghi RTO/RPO thực tế:** Thời gian tới lúc usable, điểm dữ liệu mới nhất, khoảng trống và các bước phải làm thủ công.
10. **Kết thúc:** Đóng phiên đặc quyền, thu hồi quyền thử, xử lý dữ liệu thử nhạy cảm theo chính sách và lưu evidence.

### 13.3. Invariants: tiêu chí đúng đắn quan trọng hơn số row

Một bảng có đủ 10.000 dòng vẫn có thể sai nếu mỗi đơn hàng trỏ tới payment transaction khác hoặc inventory bị giữ gấp đôi.

| Miền nghiệp vụ | Invariant minh họa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Đặt đơn** | Mỗi đơn có trạng thái và định danh duy nhất theo nghiệp vụ | Bản ghi thiếu, trùng mã đơn, trạng thái không thể xử lý |
| **Thanh toán** | Mỗi yêu cầu thanh toán có khóa idempotency và trạng thái được đối soát | Cùng ý định mua bị thu hai lần hoặc captured nhưng không có đơn |
| **Đặt lịch** | Một slot không được phân bổ vượt năng lực/điều kiện đã cam kết | Hai lịch confirmed cùng chiếm một slot không cho phép |
| **Sổ cái/ledger** | Tổng ghi nợ/ghi có hoặc quan hệ cân bằng theo thiết kế | Lệch tổng, thiếu bút toán, thay đổi không có audit |
| **Event pipeline** | Sự kiện hoàn tất được xử lý với thứ tự/idempotency phù hợp | Replay tạo nhiều thông báo hoặc ghi trùng |
| **Quyền truy cập** | Không mở rộng quyền hoặc lộ secret từ bản restore | Tài khoản/khóa cũ còn hiệu lực ngoài ý muốn |

Invariants phải được **owner dữ liệu/nghiệp vụ xác nhận**, không chỉ do operator tự đặt theo các cột hiện có.

## 14. Khôi phục dữ liệu sau lỗi logic và rủi ro bên ngoài

### 14.1. Lỗi logic, mất hạ tầng và dữ liệu không đáng tin

- **Hỏng thiết bị/mất vùng:** Có thể cần failover tới replica hoặc restore backup phù hợp.
- **Xóa/sửa nhầm:** Replication có thể đã sao chép lỗi; cần recovery point và phương án đối soát bản ghi hợp lệ.
- **Dữ liệu bị ghi sai nhiều hệ thống:** Cần tìm ranh giới giao dịch và các sự kiện downstream, không chỉ restore một DB.
- **Nghi xâm nhập/ransomware:** Phối hợp đội Security theo chính sách, kiểm tra bản backup sạch và độ tin cậy chứng cứ trước khi đưa hệ thống trở lại; không sao chép mã độc hoặc cấu hình độc hại vào production.
- **Mất khóa mã hóa hoặc quyền:** File backup tồn tại nhưng không giải mã/restore được; cần kiểm thử custody/khả năng truy cập.

### 14.2. “Restore thành công” có thể tạo lỗi mới

Giả sử Payment Provider đã chấp thuận thanh toán ở 10:16, Order Database bị restore về 10:14. Nếu người dùng thử lại lúc 10:20, hệ thống có thể thiếu record ban đầu và tạo thanh toán khác.

Quy trình phục hồi đúng phải:

1. **Khoanh vùng** các giao dịch xảy ra sau recovery point.
2. **Bảo toàn nguồn chứng cứ ngoài DB** (payment reference, gateway ledger, event log, thông tin đối tác theo quyền).
3. **Đối soát trạng thái** và các idempotency keys; xác định giao dịch hợp lệ/đang chờ/không chắc.
4. **Phê duyệt** phương án ghi bù, hoàn tiền, phát lại event hoặc liên hệ khách theo chính sách.
5. **Tránh retry mù** hoặc tự chạy lại hàng loạt lệnh có tác dụng phụ.
6. **Đo lại kết quả người dùng** và giao việc tồn với owner/hạn.

Một số công việc đối soát có thể kéo dài sau khi chức năng giao dịch mới hoạt động. Phải phân biệt **mitigated**, **recovered** và **closed** theo mức ảnh hưởng thực tế, không che giấu hậu quả còn tồn.

## 15. Phụ thuộc qua lại giữa rollback, traffic shift và restore

Ba phương án không độc lập. Một động tác có thể làm phương án khác không còn an toàn.

| Thao tác ban đầu | Hệ quả có thể ảnh hưởng phương án tiếp |
| --- | --- |
| Rollback ứng dụng nhưng DB vẫn schema mới | Phiên bản cũ có thể đọc sai dữ liệu hoặc ghi event format cũ |
| Chuyển traffic sang region B | Client còn giữ kết nối A; cần xử lý session và write ownership |
| Nâng B thành database primary | Không tự động được chuyển lại A; A có thể chứa dữ liệu divergent |
| Restore B về điểm thời gian cũ | Giao dịch mới của A hoặc provider bên ngoài có thể không có ở B |
| Replay queue sau restore | Consumer có thể tạo đơn/email/webhook trùng |
| Tắt feature flag | Dữ liệu đã phát sinh bởi tính năng mới vẫn còn |
| Thay provider thanh toán | Giao dịch pending tại provider cũ vẫn cần đối soát và idempotency |

### 15.1. Sơ đồ điều phối tổng thể

~~~mermaid
flowchart TD
    A["Phát hiện và xác minh tác động người dùng"] --> B["Tuyên bố incident / IC theo chính sách"]
    B --> C{"Nguồn sự cố chính cần giảm tác động gì?"}
    C -->|"Release/config"| D["Đánh giá rollback + schema/contract compatibility"]
    C -->|"Region/traffic"| E["Đánh giá capacity, routing, replication và fencing"]
    C -->|"Mất/sai dữ liệu"| F["Đánh giá backup, PITR, source of truth và reconciliation"]
    D --> G["Phê duyệt theo rủi ro; xác định stop conditions"]
    E --> G
    F --> G
    G --> H["Thực hiện phạm vi kiểm soát; ghi quyết định và change ID"]
    H --> I["Đo SLI hành trình, dữ liệu, queue và mọi nhóm bị ảnh hưởng"]
    I --> J{"Đủ bằng chứng phục hồi và ổn định?"}
    J -->|"Không"| K["Dừng/mở rộng điều tra, chuyển cấp, đánh giá phương án khác"]
    K --> C
    J -->|"Có"| L["Cập nhật trạng thái, xử lý tồn, thu hồi quyền và postmortem"]
~~~

Quy trình **không bắt buộc điều tra xong root cause trước khi giảm thiểu**. Nhưng phải hiểu đủ rủi ro của biện pháp, có đúng quyền và theo dõi được tác động. IC giữ thứ tự quyết định; Technical Lead và owner dữ liệu chịu trách nhiệm đánh giá an toàn chuyên môn.

## 16. Thiết kế ma trận kiểm thử năng lực phục hồi

Một ma trận nên bao phủ **các kịch bản có hậu quả lớn**, không chỉ các thao tác dễ demo.

| Test ID | Lỗi giả định | Năng lực thử | Điều kiện PASS chủ yếu |
| --- | --- | --- | --- |
| **RB-01** | Deployment mới gây 5xx | Rollback ứng dụng | Code cũ tương thích dữ liệu/schema, SLI người dùng hồi phục, không sinh lỗi mới |
| **RB-02** | Config routing sai | Rollback config | Chọn đúng scope, đo trước/sau, không ảnh hưởng vùng không liên quan |
| **RB-03** | Feature flag gây lỗi | Tắt flag/giảm chức năng | Fallback đúng nghiệp vụ và dữ liệu đã sinh vẫn được xử lý |
| **TR-01** | Vùng A suy giảm | Chuyển traffic có giới hạn | Region B đủ capacity, routing có hiệu lực, latency/error đạt |
| **TR-02** | Primary DB A không khả dụng | Failover writer | Fencing, lag và dữ liệu được kiểm chứng; không split-brain |
| **TR-03** | Vùng A hồi phục | Failback | Dữ liệu đã đồng bộ, có một writer, chuyển về không gây tái phát |
| **DR-01** | Mất storage/DB | Restore từ backup | Dữ liệu đọc được, ứng dụng chạy đúng, thời gian/điểm phục hồi được đo |
| **DR-02** | Xóa nhầm logic | PITR tới trước lỗi trong môi trường cô lập | Khôi phục được dữ liệu cần, không bỏ qua ghi hợp lệ sau điểm phục hồi |
| **DR-03** | Log/backup chain thiếu | Thử khôi phục khi mất một đoạn | Hệ thống phát hiện gap và báo FAIL, không tuyên bố RPO chưa có chứng cứ |
| **DR-04** | Queue/event đã replay sau restore | Khôi phục tính đúng đắn liên hệ thống | Không lặp tác dụng phụ; DLQ/pending có kế hoạch và owner |
| **OPS-01** | SSO/PAM lỗi khi cần rollback | Đường truy cập khẩn | Người có quyền và audit phù hợp; không dùng secret chung |
| **OPS-02** | Metrics/tracker lỗi | Xác nhận và ghi bằng chứng dự phòng | Dữ liệu đủ tin, timeline không mất, biết giới hạn quan sát |

### 16.1. Trạng thái kết quả

- **PASS:** Đạt đủ tiêu chí trong kịch bản và phạm vi đã thử, có evidence.
- **PASS WITH LIMITATIONS:** Đạt một phần mục tiêu, có giới hạn và rủi ro được ghi rõ.
- **FAIL:** Không đạt điều kiện an toàn hoặc khôi phục theo mục tiêu.
- **BLOCKED:** Không thể tiến hành vì thiếu điều kiện, approval, quyền, môi trường hoặc vendor; có owner xử lý.
- **NOT TESTED:** Chưa thử; không được tính là PASS.

Đánh dấu **FAIL** khi bài test cho thấy không thể tránh split-brain hoặc chứng minh backup chain thiếu, ngay cả khi bài test đã thực hiện “đúng kịch bản”. Mục tiêu là biết năng lực thật, không đạt chỉ tiêu tỷ lệ PASS bằng mọi giá.

## 17. Ví dụ kế hoạch game day có cấu trúc

Mẫu YAML sau là **tài liệu thiết kế**, không phải lệnh tự động thay đổi production.

~~~yaml
exercise_id: checkout-recovery-readiness-001
title: Kiem tra rollback, traffic shift va data recovery
version: "example-1.0"
owner_team: reliability-operations
approvers:
  - commerce-reliability
  - payments-owner
  - data-platform-owner
  - security-iam

scenario:
  user_journey: paid-checkout
  environment: controlled-test
  region_primary: region-a
  region_secondary: region-b
  hypothesized_failure: release_regression_and_replica_lag

goals:
  rto_target_minutes: 45
  rpo_target_minutes: 5
  accept_only_verified_business_outcomes: true
  # Hai gia tri RTO/RPO chi la muc tieu gia dinh cho bai tap.

prerequisites:
  - approved_test_scope
  - service_dependency_map_verified
  - target_release_and_schema_compatibility_reviewed
  - backup_chain_and_kms_access_verified
  - oncall_and_incident_command_routes_confirmed
  - independent_telemetry_and_reconciliation_available

phases:
  - id: baseline
    objective: capture_current_user_sli_and_data_state
  - id: application_rollback
    objective: test_scoped_rollback_without_data_incompatibility
  - id: traffic_shift
    objective: validate_capacity_routing_and_single_writer
  - id: isolated_restore
    objective: restore_data_and_verify_business_invariants
  - id: end_to_end_verification
    objective: check_user_journey_backlog_and_consistency
  - id: cleanup
    objective: revert_test_changes_revoke_access_and_record_findings

safety:
  allow_production_data_mutation: false
  allow_real_payment_charges: false
  allow_unapproved_external_notifications: false
  require_test_marker: true
  stop_if:
    - unplanned_customer_impact
    - suspected_duplicate_payment
    - unexpected_data_loss_or_corruption
    - cannot_confirm_single_writer
    - loss_of_reliable_observability
    - scope_or_access_violation

evidence:
  - baseline_and_post_change_sli
  - replication_positions_and_restore_point
  - capacity_and_error_rate_by_region
  - order_payment_consistency_checks
  - backup_restore_log_and_elapsed_time
  - role_approval_change_and_audit_references
  - cleanup_and_privileged_access_revocation

result:
  status: NOT_TESTED
  observed_rto_minutes: null
  observed_rpo_minutes: null
  unexpected_effects: []
  evidence_refs: []
  follow_up_actions: []
~~~

Khi áp dụng, cần phân biệt **mục tiêu 45 phút/5 phút** với **kết quả thực tế đo được**. Test ở môi trường cô lập không chứng minh khả năng phục vụ toàn bộ tải peak production; cần ghi giới hạn và có bài kiểm tra capacity riêng.

## 18. Tình huống tổng hợp: lỗi thanh toán sau deploy và rủi ro chuyển vùng

### 18.1. Bối cảnh

Hệ thống bán vé gồm **Booking API**, **Payment Adapter**, **Ticket Issuer**, **Order Database**, **Event Bus** và **Notification Worker**. Region A là vùng chính, Region B là vùng dự phòng có replication bất đồng bộ. Một bản phát hành mới cho Booking API bổ sung trạng thái giao dịch WAITING_FOR_ISSUANCE và thay event format. Từ 09:05:

- Tỷ lệ hoàn tất “**đặt vé và nhận mã vé hợp lệ**” giảm từ khoảng 98% còn 73%.
- Payment provider vẫn có giao dịch được chấp thuận; Ticket Issuer có event queue trễ.
- Region A có lỗi kết nối database từng đợt; replica ở B có lag dao động.
- Một kỹ sư đề xuất rollback code; người khác đề xuất chuyển toàn bộ traffic sang B.
- Chưa xác minh dữ liệu/format do phiên bản mới ghi có tương thích với code cũ không.

**Mục tiêu khôi phục:** Người mua hợp lệ nhận được vé có hiệu lực, không bị thu tiền trùng, slot/vé không phát hành hai lần, giao dịch pending có hướng xử lý.

### 18.2. Các quyết định cần phối hợp

| Mốc minh họa | Quyết định | Vì sao cần bằng chứng |
| --- | --- | --- |
| **09:06** | Tuyên bố incident tạm thời, gọi Booking/Payments/Data/Ticket Issuer | Có ảnh hưởng người dùng và nguy cơ giao dịch trạng thái chưa rõ |
| **09:09** | IC tách workstream code/DB/event, ghi giả thuyết | Không kết luận từ hai lỗi xảy ra cùng thời điểm |
| **09:12** | Technical Lead đề xuất rollback | Phải kiểm tra code cũ có đọc WAITING_FOR_ISSUANCE và event mới không |
| **09:15** | Data Owner kiểm tra replication lag, writer ownership, transaction checkpoint | Không chuyển B thành primary khi có nguy cơ thiếu ghi hoặc split-brain |
| **09:18** | Đánh giá giảm chức năng an toàn hoặc canary có phạm vi | Có thể giảm tác động mà không làm sai trạng thái vé/tiền |
| **09:25** | Một biện pháp được phép làm cải thiện giao dịch mới | Chưa đủ cơ sở tuyên bố mọi giao dịch trước đó đã recovered |
| **09:40** | Đối soát vé, payment reference, event và backlog | Phải chứng minh kết quả nghiệp vụ, không chỉ HTTP 202 |
| **Sau incident** | Cập nhật runbook, contract tests, failover drills, log evidence | Học từ nguyên nhân hệ thống, không đổ lỗi cá nhân |

Mốc giờ và tỷ lệ hoàn toàn là **ví dụ học thuật**, không phải SLA. Nếu xuất hiện dữ liệu thanh toán/vé sai lệch lớn, severity và người tham gia chuyên trách phải được điều chỉnh theo chính sách.

### 18.3. Vì sao hai phương án tưởng nhanh lại có thể sai?

**Rollback code ngay:** Nếu phiên bản cũ không nhận event format mới, Ticket Issuer có thể bỏ qua message hoặc xử lý sai. Cần kiểm tra tương thích, có thể chọn **forward fix** hoặc tắt nhánh tính năng với quy tắc xử lý dữ liệu đã tạo.

**Chuyển 100% sang B ngay:** Nếu B chậm replication và A vẫn nhận ghi, dữ liệu vé/tiền ở hai vùng có thể khác nhau. Trước chuyển cần **fencing, kiểm tra lag/commit, công suất, routing hội tụ và điều kiện failback**. Nếu không đáp ứng, có thể tạm ngừng thao tác ghi nhạy cảm trong khi bảo vệ dữ liệu và truyền thông.

**Restore về trước khi lỗi:** Có thể xóa khỏi DB những vé được thanh toán thành công sau recovery point. Cần restore cô lập, đối soát payment provider và lập kế hoạch bù dữ liệu được phê duyệt.

### 18.4. Thông điệp trạng thái đúng mức chắc chắn

> “Từ khoảng 09:05, một phần khách hàng có thể thanh toán thành công nhưng chưa nhận được mã vé hợp lệ. Đội ứng phó đang kiểm tra việc ghi nhận giao dịch và phát hành vé; chưa xác nhận nguyên nhân. Nếu giao dịch đã được chấp thuận nhưng chưa có vé, vui lòng kiểm tra trạng thái qua kênh hỗ trợ trước khi thử thanh toán lại. Chúng tôi sẽ cập nhật theo lịch đã công bố.”

Thông điệp phải được **Communications và vai trò có quyền** kiểm chứng/phê duyệt. Khi biện pháp đã giảm lỗi giao dịch mới, chỉ thông báo **đã cải thiện/đang theo dõi** cho đến khi dữ liệu tồn đọng có kế hoạch và bằng chứng phù hợp.

## 19. Kết thúc phép thử: cleanup và quyền truy cập

Nhiều game day kỹ thuật đạt mục tiêu thay đổi nhưng để lại **traffic weights, feature flags, data snapshots, phiên quyền khẩn hoặc job replay** ở trạng thái chưa được kiểm soát. Bài test chỉ kết thúc đúng khi:

1. **Xác định trạng thái mong muốn cuối:** Ở production, cấu hình nào phải được khôi phục và ai xác nhận?
2. **Đưa routing/config về trạng thái được duyệt:** Không để canary test tiếp nhận traffic thật ngoài kế hoạch.
3. **Ngăn tác dụng phụ của hệ thống thử:** Tắt job/webhook/email/payment có thể tác động bên ngoài; dọn tài nguyên theo quy định.
4. **Bảo vệ hoặc xóa dữ liệu thử đúng chính sách:** Đặc biệt snapshot/backup chứa thông tin nhạy cảm, chứng thực hoặc danh tính.
5. **Thu hồi quyền:** JIT/break-glass hoặc tài khoản vendor được đóng phiên, revoke/rotate khi cần, ghi bằng chứng.
6. **Đối chiếu timeline:** Tập hợp lệnh, phê duyệt, metric, kết quả và điều kiện đã không đạt.
7. **Xác nhận SLI sau diễn tập:** Không tạo degraded state kéo dài ở những hệ thống liên quan.
8. **Tạo action item:** FAIL/BLOCKED/NOT TESTED có owner, hạn và phép kiểm chứng lại.

Một bài thử bị dừng vì điều kiện an toàn không đạt **không phải thất bại của cá nhân**. Đó là tín hiệu tốt để sửa quy trình mà không gây mất dữ liệu thật.

## 20. Báo cáo kết quả kiểm thử và chỉ số readiness

### 20.1. Bằng chứng tối thiểu

| Trường | Cần ghi |
| --- | --- |
| **Test ID/version/time** | Kịch bản, phiên bản tài liệu, thời điểm và timezone |
| **Scope** | Môi trường, region, cohort, dataset, phiên bản ứng dụng |
| **Failure assumption/injection** | Đã thật sự làm hỏng gì hay chỉ tabletop? |
| **Participants/permissions** | Vai trò, owner, approver, người có quyền dừng |
| **Baseline evidence** | SLI, dữ liệu, lag, traffic, capacity trước test |
| **Execution timeline** | Các bước và điểm quyết định theo timestamp, change ID |
| **Result of each phase** | PASS, PASS WITH LIMITATIONS, FAIL, BLOCKED, NOT TESTED |
| **Observed RTO/RPO** | Cách đo, timestamp, recovery point và khoảng trống dữ liệu |
| **Business invariants** | Kết quả đối soát, giao dịch thiếu/trùng, backlog |
| **Stop/rollback/cleanup** | Bằng chứng dừng an toàn, trạng thái cuối, quyền đã thu hồi |
| **Limitations and action items** | Điều chưa chứng minh được, owner, hạn và phép thử lại |

**Không xóa thất bại khỏi báo cáo** để tỷ lệ PASS trông đẹp hơn. Chính các giới hạn chưa kiểm chứng quyết định tổ chức có thể chọn phương án nào khi incident thật.

### 20.2. Những số đo nên theo dõi

- **Recovery capability coverage:** Tỷ lệ dịch vụ/hành trình trọng yếu có kịch bản rollback, shift hoặc restore tương ứng đã được thử.
- **Test pass rate theo kịch bản:** Phân biệt PASS hoàn toàn, PASS có giới hạn và NOT TESTED; không gộp số thử thành số năng lực.
- **Observed recovery time:** Thời gian từ mốc impact/thử tới kết quả người dùng đạt yêu cầu; phân tích thời gian phát hiện, quyết định, thao tác, xác minh.
- **Observed data loss and RPO gap:** Dữ liệu thiếu theo recovery point, mức đối soát và phần không khôi phục được.
- **Time to authorized action:** Thời gian có được quyền và approval đúng phạm vi.
- **Failover convergence:** Mất bao lâu traffic đến vùng đúng, bao nhiêu request còn đi đường cũ.
- **Destination capacity headroom:** Vùng đích có còn công suất đủ an toàn sau chuyển không?
- **Data consistency check pass rate:** Tỷ lệ invariants nghiệp vụ đạt sau restore/failover.
- **Rollback compatibility coverage:** Số nhánh release/schema/event được kiểm chứng so với những nhánh hỗ trợ.
- **Cleanup and access revocation:** Tỷ lệ bài test kết thúc với routing, tài nguyên và quyền đặc biệt ở trạng thái đã xác minh.
- **Action closure with retest:** Tỷ lệ điểm FAIL/BLOCKED có sửa và thử lại, không chỉ đóng ticket.

Các chỉ số phải được giải thích cùng **mức độ rủi ro, loại dịch vụ, khối lượng dữ liệu, môi trường và mức tương đồng production**. Không dùng thời gian thao tác để quy lỗi cá nhân hoặc ép bỏ kiểm soát dữ liệu.

## 21. Tổ chức diễn tập định kỳ và sau thay đổi

### 21.1. Khi nào cần thử lại?

| Thay đổi | Năng lực bị ảnh hưởng | Kiểm tra lại |
| --- | --- | --- |
| Schema migration phá tương thích | Application rollback | Backward/forward compatibility và forward-fix plan |
| Thêm payment method/provider | Traffic/provider shift, đối soát | Idempotency, pending transaction, hành trình theo phương thức |
| Thay DNS/LB/service mesh | Traffic shift | Routing convergence, TTL, connection drain, fallback |
| Mở region hoặc AZ mới | Failover/capacity | Quota, secrets, data lag, network, health, failback |
| Đổi database engine/version | Restore và PITR | Backup compatibility, WAL/binlog, extension, checksum |
| Thay retention/backup storage | Khôi phục dữ liệu | Recovery point, immutability, khóa mã hóa, chain integrity |
| Thay IAM/SSO/PAM/KMS | Quyền thực hiện recovery | Truy cập khẩn, approval, audit, revoke |
| Đổi event schema/queue | Rollback và replay | Consumer compatibility, dedup, thứ tự, backlog |
| Incident cho thấy thao tác không dùng được | Runbook/khả năng khôi phục | Kiểm tra đúng nhánh đã FAIL với người trực thực tế |

Có thể chọn nhịp tabletop hằng quý và diễn tập kỹ thuật định kỳ theo **rủi ro và tốc độ thay đổi**; không có một chu kỳ chung cho mọi hệ thống. Với thay đổi lớn tác động đến dữ liệu hoặc đường failover, cần đưa thử nghiệm phù hợp vào quy trình phát hành trước khi coi phương án phục hồi vẫn hiệu lực.

### 21.2. Từ game day đến postmortem không đổ lỗi

Trong hậu kiểm, hỏi:

- Chúng ta đã giả định sai điều gì về phiên bản cũ, replication, backup chain hoặc công suất?
- Tại sao người trực không thấy nguy cơ trước khi chuyển vùng?
- Dashboard có che mất lag hoặc nhóm người dùng nào không?
- Quy trình phê duyệt/đường truy cập làm chậm phương án nào, có thể cải thiện không?
- Có bước nào yêu cầu trí nhớ của tác giả runbook hoặc phụ thuộc vào một cá nhân duy nhất?
- Những hành động nào cần **thử lại** sau khi sửa, bằng tiêu chí khách quan nào?

Viết action item với **owner, hạn, bằng chứng và phép thử lại**. Tránh câu “kỹ sư phải cẩn thận hơn”; sửa thiết kế, guardrails, quan sát, tài liệu, quyền và công cụ.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Nhấn rollback mà không kiểm tra schema/event | Code cũ đọc/ghi sai hoặc consumer lỗi | Compatibility tests và expand–migrate–contract |
| Đồng nhất rollback code với rollback dữ liệu | Dữ liệu phiên bản mới vẫn ở trạng thái không tương thích | Kế hoạch data migration/forward fix riêng |
| Chuyển toàn bộ traffic ngay khi region lỗi | Vùng đích quá tải hoặc dữ liệu thiếu | Capacity test, canary khi phù hợp, lag/fencing |
| Coi DNS đổi là tất cả client chuyển tức thời | Client cache và kết nối cũ gây dữ liệu lệch | Đo hội tụ, session, TTL và drain |
| Chuyển DB primary mà không bảo đảm fencing | Split-brain, hai writer | Runbook failover có single-writer/quorum guardrails |
| Dùng replication thay backup | Xóa/sai dữ liệu được nhân bản | Backup độc lập, retention và thử PITR |
| Chỉ nhìn backup job Success | Bản sao thiếu log/keys, không restore được | Restore rehearsal end-to-end |
| Restore production trực tiếp để kiểm tra | Có thể ghi đè dữ liệu hợp lệ | Thử cô lập trước, có approval và kế hoạch đối soát |
| Đo RTO từ lúc bấm nút restore | Bỏ sót phát hiện, quyết định, xác minh | Định nghĩa mốc đo end-to-end rõ |
| Tuyên bố RPO bằng 0 theo tên cấu hình | Thực tế có lag/commit gap | Đối chiếu recovery point với transaction có bằng chứng |
| Replay queue không có idempotency | Gửi thông báo, tạo đơn hoặc thu tiền trùng | Dedup, trạng thái nguồn chuẩn, owner dữ liệu |
| API trả 200 được xem là recovered | Giao dịch/dữ liệu vẫn sai hoặc backlog tồn | SLI kết quả người dùng và invariants |
| Mirror traffic thanh toán thật | Phát sinh side effect kép | Chỉ shadow tuyến được bảo đảm không ghi |
| Chạy diễn tập khi telemetry đang lỗi | Không thể đánh giá hiệu quả, khó dừng | Stop conditions và quan sát độc lập |
| Không kiểm tra failback | Quay về vùng cũ gây tái phát/split-brain | Thiết kế failback riêng, đồng bộ và fencing |
| Không thu hồi quyền/traffic test | Tạo rủi ro dài hạn sau game day | Checklist cleanup, audit và xác nhận cuối |
| Tự đánh dấu PASS cho nhánh chưa thử | Cảm giác an toàn giả | NOT TESTED/BLOCKED và kế hoạch kiểm chứng |

## 23. Bài tập thực hành

**Bối cảnh:** Một hệ thống đặt lịch khám có **Appointment API, Identity, Slot Database, Payment Adapter, Notification Worker và Event Bus**. Region A là vùng chính; Region B là vùng dự phòng. Database nhân bản bất đồng bộ. Một bản phát hành mới thay đổi định dạng event xác nhận lịch và thêm trường trạng thái của slot. Đồng thời doanh nghiệp có backup đầy đủ mỗi đêm và transaction log liên tục nhưng chưa diễn tập PITR trong ba tháng.

Trong một bài giả lập:

- **A — 09:05:** Phiên bản mới tăng lỗi đặt lịch; người trực đề xuất rollback ngay.
- **B — 09:10:** Region A mất kết nối từng đợt; Region B có replication lag nhưng chưa rõ điểm commit cuối.
- **C — 09:14:** Có bằng chứng một số khách hàng đã được chấp thuận thanh toán nhưng chưa có mã lịch.
- **D — 09:20:** Một thao tác sai trước đó đã cập nhật nhầm một tập slot trong database, replica cũng nhận thay đổi.
- **E — 09:30:** Dashboard API bình thường nhưng Notification Worker có backlog và một số người chưa nhận thông báo.

**Yêu cầu:**

1. Viết **bảng chọn biện pháp** rollback/traffic shift/restore/forward fix theo dấu hiệu và rủi ro của A–E. Không mặc định tất cả đều được thực hiện.
2. Xác định phiên bản code, event schema và data migration nào cần kiểm tra trước rollback ở A; nêu tình huống code cũ không tương thích.
3. Thiết kế bài rollback có **phạm vi an toàn, baseline, quyền, stop conditions và phép xác nhận kết quả**.
4. Vẽ sơ đồ dữ liệu và routing giữa hai vùng; xác định cách chứng minh **fencing, single writer, replication lag, capacity và failback** trước khi chuyển traffic ở B.
5. Giải thích vì sao **RPO** và **RTO** khác nhau; viết cách đo cho lần phục hồi giả lập và nguồn evidence cần giữ.
6. Với C, viết **invariants** cho Appointment–Slot–Payment và quy tắc idempotency, tránh thanh toán/đặt lịch trùng.
7. Với D, giải thích vì sao replication không thay backup; lập kế hoạch **restore PITR cô lập**, đối soát cập nhật hợp lệ sau điểm lỗi trước khi sửa dữ liệu thật.
8. Với E, xác định tiêu chí **mitigated/recovered/closed**; phân biệt xác nhận đặt lịch với gửi thông báo hậu xử lý.
9. Viết một **test case YAML** gồm persona, phạm vi, failure assumption, RTO/RPO mục tiêu, steps, pass/fail, approval, stop condition, evidence và cleanup.
10. Thiết kế tabletop/game day: IC, Technical Lead, Data Owner, Traffic Owner, Security và Communications; đưa ít nhất bốn inject và ba action item có owner/hạn/tiêu chí thử lại.

**Gợi ý tự đối chiếu:**

- Rollback code sau migration có thể không an toàn; phải kiểm tra **schema/contract compatibility**, đôi lúc cần forward fix.
- Với region failover, **replication lag và writer ownership** là cổng an toàn quan trọng hơn thao tác đổi routing nhanh.
- Giao dịch thanh toán đã chấp thuận nhưng chưa có mã lịch cần **đối soát theo nguồn chuẩn**, không retry mù.
- Lỗi logic ở Slot Database có thể đã lan tới replica; cần **PITR/backup** chứ không chỉ failover.
- Notification Worker backlog chưa chắc chặn kết quả đặt lịch nếu SMS là hậu xử lý, nhưng là tác động khách hàng cần theo dõi.
- Kết quả PASS phải gắn **môi trường, dữ liệu, thời điểm và bằng chứng**, không suy rộng từ tabletop thành production.

## 24. Checklist nghiệm thu năng lực rollback, chuyển lưu lượng và khôi phục dữ liệu

- [ ] Có **danh sách hành trình trọng yếu, dependency graph, service owner, RTO/RPO** và tiêu chí kết quả người dùng.
- [ ] Mỗi biện pháp có **runbook, quyền và phê duyệt, điều kiện kích hoạt, stop conditions, owner** và đường chuyển cấp.
- [ ] Rollback đã được thử với **đúng phiên bản, config, schema, event, API, session và background job** liên quan.
- [ ] Những migration **không thể đảo hoặc gây mất thông tin** đã có phương án forward fix/restore/đối soát.
- [ ] Biện pháp feature flag hoặc degrade không bỏ bước bắt buộc và không tạo sai lệch dữ liệu.
- [ ] Traffic shift đã kiểm tra **routing convergence, DNS/cache/session, capacity, quota, secrets, health check và vendor**.
- [ ] Với hệ thống có ghi dữ liệu, đã xác minh **replication lag, commit semantics, fencing và writer ownership**.
- [ ] Có kế hoạch **failback an toàn** sau khi vùng chính khôi phục, không chỉ failover một chiều.
- [ ] Backup inventory/chain, encryption keys, retention và nơi restore được kiểm tra đầy đủ.
- [ ] Đã thực hiện **restore rehearsal cô lập** theo kịch bản, có bằng chứng thời gian và điểm phục hồi.
- [ ] Có đối soát **business invariants, giao dịch hợp lệ, event/queue/retry/DLQ và dữ liệu downstream**.
- [ ] **RTO/RPO thực đo** được định nghĩa với mốc rõ; các giới hạn, khoảng trống dữ liệu được ghi trung thực.
- [ ] Test có **môi trường và phạm vi được phê duyệt, baseline, người giám sát, stop conditions và rollback test**.
- [ ] Có nguồn telemetry đủ mới và đáng tin để phát hiện lỗi/hậu quả sau thao tác.
- [ ] Khi SSO/PAM/control plane lỗi, đường truy cập và quyền khẩn theo **policy có kiểm toán**, không chia sẻ chứng thực.
- [ ] Quyết định thay đổi production ghi **người phê duyệt, người thực hiện, timestamp, change ID và kết quả** vào timeline.
- [ ] Communications có mẫu **đang điều tra/giảm thiểu/khôi phục một phần/phục hồi**, không đoán nguyên nhân hay ETA.
- [ ] Điều kiện **mitigated/recovered/closed** tách biệt và dựa trên chức năng người dùng, dữ liệu, backlog, vấn đề tồn.
- [ ] Sau game day, **routing, tài nguyên thử, quyền đặc biệt và dữ liệu test** đã được xử lý/thu hồi đúng chính sách.
- [ ] Có bảng kết quả **PASS/PASS WITH LIMITATIONS/FAIL/BLOCKED/NOT TESTED**, với bằng chứng và giới hạn.
- [ ] Những điểm thiếu có **owner, hạn và phép thử lại**; runbook được cập nhật sau thay đổi/incident theo tinh thần không đổ lỗi.

**Ghi nhớ:** Khả năng khôi phục không nằm ở việc tồn tại một nút rollback, một load balancer đa vùng hay bản backup báo thành công. Nó được chứng minh khi đội ứng phó có thể **chọn đúng phương án trong bối cảnh không chắc chắn, có quyền thực hiện, kiểm soát hậu quả dữ liệu, đo tác động người dùng và xác nhận phục hồi bằng bằng chứng**, kể cả khi cần dừng lại vì một phương án chưa an toàn. Điều đó biến rollback, chuyển lưu lượng và khôi phục dữ liệu thành năng lực Incident Management có thể tin cậy thay vì kỳ vọng trên giấy.
