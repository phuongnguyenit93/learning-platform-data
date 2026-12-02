# Chuẩn bị phương án phục hồi và phiên bản có thể quay lại

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai đưa artifact, cấu hình và các thay đổi liên quan vào môi trường đích, sau đó xác minh dịch vụ hoạt động đúng. Trước khi thay đổi production, đội ngũ cần biết cách đưa dịch vụ về trạng thái an toàn nếu phiên bản mới gây lỗi. Việc này đòi hỏi chuẩn bị sẵn một phiên bản có thể quay lại, kiểm tra khả năng tương thích, bảo vệ dữ liệu và xác định rõ ai được phép thực hiện phục hồi.

Một kế hoạch rollback chỉ ghi “triển khai lại phiên bản trước” là chưa đủ. Phiên bản trước có thể không tương thích với schema database mới, cấu hình đã thay đổi, message đang nằm trong queue hoặc dữ liệu đã được ghi theo định dạng mới. Artifact cũ cũng có thể đã bị xóa khỏi registry hoặc không còn được phép chạy vì lỗ hổng bảo mật. Phục hồi cần được thiết kế như một phần của release, có điều kiện kích hoạt, trình tự thao tác, bằng chứng và bước xác minh.

Bài học này tập trung vào cách chuẩn bị phương án phục hồi trước triển khai, lựa chọn phiên bản ổn định, giữ lại artifact và cấu hình cần thiết, đánh giá tương thích dữ liệu, kiểm tra backup/restore và tổ chức runbook để đội ngũ có thể phản ứng trong thời gian phù hợp.

Sau bài học này, người học có thể:

- Xác định phiên bản ổn định gần nhất và lưu đủ artifact để có thể triển khai lại.
- Phân biệt rollback ứng dụng, cấu hình, hạ tầng, traffic và dữ liệu.
- Đánh giá khả năng tương thích giữa phiên bản cũ với schema và dữ liệu hiện tại.
- Xác định khi nào rollback phù hợp và khi nào cần roll-forward hoặc biện pháp giảm thiểu khác.
- Chuẩn bị backup, restore, RTO, RPO và runbook phục hồi.
- Xác định người chịu trách nhiệm, quyền thực hiện, điều kiện kích hoạt và tiêu chí xác minh sau phục hồi.

## 1. Vì sao phải chuẩn bị phục hồi trước khi triển khai?

Triển khai có thể thất bại ở nhiều lớp. Artifact có thể chứa lỗi; cấu hình có thể trỏ sai dịch vụ; hạ tầng có thể thiếu tài nguyên; migration có thể làm dữ liệu không tương thích; traffic có thể được chuyển quá nhanh; hoặc một dependency bên ngoài có thể không đáp ứng tải mới.

Nếu chỉ bắt đầu nghĩ về rollback sau khi sự cố xảy ra, đội ngũ thường phải tìm lại artifact cũ, xác định cấu hình trước đó, kiểm tra schema, tìm quyền truy cập và viết lại lệnh trong lúc dịch vụ đang bị ảnh hưởng. Những bước này làm tăng thời gian khôi phục và nguy cơ thao tác sai.

Chuẩn bị trước giúp trả lời các câu hỏi quan trọng:

- Phiên bản nào đang được xem là ổn định?
- Artifact đó còn tồn tại và có thể xác minh digest không?
- Phiên bản đó có chạy được với schema, dữ liệu và cấu hình hiện tại không?
- Có thể chuyển traffic về phiên bản cũ bằng cách nào?
- Nếu cần phục hồi dữ liệu, backup nào được dùng và đã thử restore chưa?
- Ai có quyền dừng rollout, rollback hoặc kích hoạt phương án khẩn cấp?
- Điều kiện nào chứng minh dịch vụ đã trở lại trạng thái an toàn?

Một phương án phục hồi tốt làm giảm thời gian ra quyết định. Thay vì phải sáng tạo cách xử lý khi sự cố xảy ra, người trực có thể dựa trên runbook đã được kiểm tra và biết rõ giới hạn của từng hành động.

## 2. Xác định phạm vi cần phục hồi

Không phải sự cố nào cũng yêu cầu quay lại toàn bộ hệ thống. Cần xác định lớp thay đổi gây lỗi và phạm vi có thể bị ảnh hưởng.

| Lớp | Ví dụ thay đổi | Hành động phục hồi có thể cần |
|---|---|---|
| Ứng dụng | Binary, container image, package | Triển khai lại artifact ổn định |
| Cấu hình | Timeout, endpoint, feature flag | Khôi phục config revision trước hoặc sửa giá trị |
| Hạ tầng | Replica, network policy, storage class, instance type | Revert IaC hoặc áp dụng cấu hình hạ tầng đã biết tốt |
| Traffic | Route, backend weight, DNS, load balancer | Chuyển traffic về backend ổn định |
| Dữ liệu | Schema, migration, record nghiệp vụ | Restore, migration ngược nếu an toàn hoặc roll-forward |
| Secret và identity | Credential, certificate, IAM binding | Khôi phục tham chiếu hợp lệ, rotate hoặc cấp lại quyền |
| Dependency | Message broker, cache, database, API ngoài | Chuyển endpoint, giảm tải, failover hoặc phục hồi dependency |

Phục hồi ứng dụng không đồng nghĩa với phục hồi dữ liệu. Nếu phiên bản mới chỉ có lỗi hiển thị nhưng dữ liệu vẫn đúng, rollback image có thể đủ. Nếu migration đã xóa hoặc biến đổi dữ liệu, đưa image cũ trở lại có thể khiến lỗi nghiêm trọng hơn.

Một release record nên liên kết các lớp thay đổi với cùng deployment ID để người vận hành biết những gì đã thay đổi trong một lần phát hành. Khi phục hồi, cần đánh giá toàn bộ nhóm thay đổi liên quan thay vì chỉ nhìn phiên bản ứng dụng.

## 3. Xác định phiên bản ổn định có thể quay lại

Phiên bản có thể quay lại (rollback target) là một bản phát hành đã được xác minh có thể phục vụ dịch vụ trong điều kiện tương thích hiện tại. Nó thường là phiên bản gần nhất trước release đang triển khai, nhưng không phải lúc nào cũng là phiên bản có số thứ tự ngay trước đó.

Ví dụ, phiên bản 4.2.0 có thể là bản phát hành gần nhất nhưng đã có lỗi được phát hiện muộn. Nếu 4.1.3 là phiên bản cuối cùng được xác nhận ổn định và tương thích với dữ liệu hiện tại, 4.1.3 có thể là rollback target phù hợp hơn.

Để xác định rollback target, cần kiểm tra:

1. **Trạng thái vận hành:** phiên bản đã chạy ổn định và đạt tiêu chí sức khỏe trong môi trường phù hợp.
2. **Tương thích dữ liệu:** phiên bản có đọc/ghi được schema và dữ liệu hiện tại không?
3. **Tương thích cấu hình:** config revision trước còn hợp lệ với phiên bản đó không?
4. **Tương thích hạ tầng:** runtime, API, network và dependency có còn hỗ trợ phiên bản cũ không?
5. **Bảo mật:** artifact có lỗ hổng nghiêm trọng hoặc đã bị thu hồi không?
6. **Khả năng truy xuất:** image/package còn trong registry, digest và chữ ký còn xác minh được không?
7. **Khả năng vận hành:** runbook, quyền truy cập và dependency cần thiết còn sẵn sàng không?

Không nên mặc định phiên bản cũ luôn an toàn. Một rollback target cần được phê duyệt và kiểm tra trước release, nhất là khi môi trường có thay đổi dữ liệu hoặc chính sách bảo mật.

## 4. Giữ artifact, cấu hình và bằng chứng phát hành

Muốn triển khai lại phiên bản ổn định, đội ngũ phải giữ được chính xác artifact đã phát hành. Tag có thể bị di chuyển hoặc ghi đè; do đó nên lưu digest hoặc checksum cùng release record.

Thông tin tối thiểu cần giữ:

| Thành phần | Bằng chứng cần lưu |
|---|---|
| Artifact | Tên, version, digest/checksum, registry location, chữ ký |
| Source | Repository, commit ID, tag hoặc revision |
| Build | Pipeline run ID, toolchain, dependency lock và provenance |
| Cấu hình | Config revision, tham chiếu secret, feature flag state |
| Hạ tầng | IaC revision, cluster/region, manifest hoặc resource version |
| Traffic | Route revision, backend weights, DNS/load balancer settings |
| Dữ liệu | Migration version, backup reference, schema version |
| Xác minh | Test report, health check, SLI/SLO và kết quả phát hành |
| Quyết định | Người phê duyệt, thời điểm, rollback target và runbook version |

Không đưa giá trị secret vào release record. Chỉ lưu tham chiếu và version của secret hoặc credential provider.

Một manifest phục hồi có thể có dạng:

~~~yaml
recovery:
  service: orders-api
  current_release:
    version: "4.2.0"
    image: registry.example/orders-api
    digest: "sha256:current..."
    config_revision: "orders-prod-118"
  rollback_target:
    version: "4.1.3"
    image: registry.example/orders-api
    digest: "sha256:known-good..."
    config_revision: "orders-prod-113"
  compatibility:
    schema_min: 17
    schema_max: 19
    current_schema: 18
    rollback_supported: true
  data_recovery:
    backup_reference: "orders-prod-backup-2026-12-02T08"
    restore_tested_at: "2026-11-28"
  runbook: "orders-api-production-recovery-v5"
~~~

Đây là ví dụ minh họa. Các trường cụ thể cần phản ánh hệ thống thực tế. Giá trị rollback_supported chỉ nên là true khi tương thích đã được kiểm tra, không phải chỉ vì artifact cũ còn tồn tại.

Với container image, nên triển khai bằng digest. Với package hoặc binary, dùng checksum và chữ ký tương ứng. Artifact cần được giữ trong thời gian phù hợp với chính sách retention, thời gian phát hiện lỗi và yêu cầu audit.

## 5. Đánh giá tương thích giữa phiên bản ứng dụng và dữ liệu

Đây là một trong những điều kiện quan trọng nhất khi chuẩn bị rollback. Phiên bản ứng dụng cũ có thể không hiểu schema mới hoặc không xử lý được dữ liệu mà phiên bản mới đã ghi.

Có ba nhóm thay đổi schema thường gặp:

- **Tương thích ngược:** thêm trường nullable hoặc thêm bảng mà phiên bản cũ có thể bỏ qua.
- **Không tương thích:** đổi tên cột, xóa trường, đổi kiểu dữ liệu hoặc thay đổi ý nghĩa dữ liệu mà phiên bản cũ vẫn cần.
- **Biến đổi dữ liệu:** chuyển định dạng hoặc cập nhật record theo logic mới; ngay cả khi schema không đổi, phiên bản cũ có thể diễn giải sai dữ liệu.

Trước release, cần xác định phiên bản cũ và mới có thể cùng tồn tại trong giai đoạn rollout hay không. Với rolling deployment, hai phiên bản có thể chạy đồng thời trong vài phút hoặc lâu hơn. Schema và API nội bộ cần hỗ trợ giai đoạn chuyển tiếp đó.

### 5.1. Expand-contract để giữ khả năng quay lại

Mẫu expand-contract giúp thay đổi schema theo nhiều bước:

1. **Expand:** thêm cấu trúc mới mà không xóa cấu trúc cũ.
2. **Deploy compatible code:** triển khai ứng dụng có thể đọc/ghi theo cách tương thích với cả cấu trúc cũ và mới.
3. **Migrate data:** chuyển đổi hoặc backfill dữ liệu có kiểm soát.
4. **Verify:** kiểm tra tính toàn vẹn và xác nhận không còn phiên bản cũ phụ thuộc vào cấu trúc cũ.
5. **Contract:** chỉ ở một release sau mới loại bỏ cấu trúc cũ.

Ví dụ, cần đổi customer_name thành display_name. Không nên xóa cột cũ ngay trong release đầu tiên. Có thể thêm display_name, cập nhật ứng dụng để đọc cột mới và tạm thời ghi cả hai cột, backfill dữ liệu, xác minh, sau đó mới xóa customer_name khi không còn phiên bản cũ nào cần nó.

### 5.2. Migration ngược không phải lúc nào cũng an toàn

Một migration có thể không có phép đảo ngược chính xác. Ví dụ, khi gộp hai trường thành một, thông tin ban đầu có thể không còn đủ để tách lại. Khi xóa dữ liệu hoặc chuẩn hóa theo cách mất thông tin, rollback schema không thể tái tạo dữ liệu cũ.

Trong trường hợp này, có thể cần:

- Roll-forward bằng migration sửa tiếp.
- Dùng bảng hoặc cột tương thích tạm thời.
- Khôi phục dữ liệu từ backup hoặc point-in-time recovery.
- Chạy tác vụ đối soát hoặc sửa dữ liệu nghiệp vụ.
- Tạm dừng một chức năng bằng feature flag trong khi giữ nguyên phần còn lại.

Kế hoạch phải nói rõ thao tác nào có thể đảo ngược, thao tác nào chỉ có thể sửa tiến lên và thao tác nào cần phục hồi dữ liệu.

## 6. Backup, restore và mục tiêu RTO/RPO

Backup chỉ có giá trị khi có thể khôi phục và dữ liệu sau restore đáp ứng yêu cầu. Một file backup tồn tại không chứng minh rằng đội ngũ có thể dùng nó trong sự cố.

Hai mục tiêu thường được dùng:

- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu tối đa để khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

Ví dụ, một dịch vụ có RTO 30 phút và RPO 5 phút cần có phương án đưa dịch vụ hoạt động lại trong khoảng 30 phút và giới hạn lượng dữ liệu mất tương đương không quá 5 phút theo định nghĩa nghiệp vụ. Mục tiêu thực tế phụ thuộc vào hệ thống, backup frequency, transaction log, replication và quy trình restore.

| Phương pháp | Mục đích | Điểm cần kiểm tra |
|---|---|---|
| Snapshot | Chụp trạng thái storage/database tại một thời điểm | Tính nhất quán và thời điểm chụp |
| Full backup | Lưu toàn bộ dữ liệu theo chu kỳ | Thời gian restore và dung lượng |
| Incremental backup | Lưu phần thay đổi kể từ lần backup trước | Chuỗi phụ thuộc và thứ tự restore |
| Transaction log backup | Hỗ trợ phục hồi đến thời điểm cụ thể | Tính liên tục của log và khả năng replay |
| Replication | Duy trì bản sao ở hệ thống khác | Replication lag và nguy cơ sao chép cả lỗi logic |
| Point-in-time recovery | Phục hồi về một thời điểm xác định | Xác định mốc trước khi dữ liệu bị hỏng |

Replication không thay thế backup. Nếu một thao tác xóa nhầm hoặc ghi dữ liệu sai được replicate, bản sao có thể nhận cùng thay đổi đó. Cần kết hợp backup bất biến, kiểm soát quyền xóa và diễn tập restore.

Trước release có thay đổi dữ liệu rủi ro cao, cần xác nhận backup gần nhất, phạm vi dữ liệu, khả năng truy cập backup, thời gian restore dự kiến và người chịu trách nhiệm. Với hệ thống quan trọng, nên có restore test định kỳ trong môi trường cách ly.

## 7. Chọn rollback, roll-forward hay biện pháp giảm thiểu

Rollback là đưa hệ thống về phiên bản hoặc cấu hình trước đó. Roll-forward là triển khai một thay đổi mới để sửa lỗi trong phiên bản hiện tại. Biện pháp giảm thiểu có thể gồm tắt feature flag, giảm traffic, chuyển backend hoặc tạm dừng một luồng nghiệp vụ.

| Tình huống | Hành động thường phù hợp | Điều kiện |
|---|---|---|
| Lỗi ứng dụng mới, schema vẫn tương thích | Rollback artifact | Phiên bản cũ đọc/ghi được dữ liệu hiện tại |
| Cấu hình mới gây lỗi | Khôi phục config revision hoặc sửa giá trị | Cấu hình cũ vẫn phù hợp với runtime hiện tại |
| Một tính năng mới gây lỗi độc lập | Tắt feature flag hoặc giảm phạm vi | Có thể vô hiệu hóa mà không làm hỏng luồng khác |
| Migration phá hủy đã chạy | Đánh giá roll-forward hoặc phục hồi dữ liệu | Rollback code đơn thuần có thể không an toàn |
| Phiên bản cũ có lỗ hổng nghiêm trọng | Roll-forward hoặc deploy bản vá | Không đưa hệ thống về artifact đã bị thu hồi |
| Hạ tầng mới không ổn định | Revert IaC hoặc chuyển traffic sang môi trường ổn định | Tài nguyên cũ vẫn tồn tại và dữ liệu đồng bộ |
| Dependency bên ngoài lỗi | Failover, circuit breaker hoặc giảm tải | Dependency dự phòng đã được kiểm tra |

Quyết định phải dựa trên nguyên nhân, phạm vi ảnh hưởng, khả năng tương thích và mức độ khẩn cấp. Không nên tự động rollback chỉ vì một chỉ số dao động ngắn nếu chưa đủ bằng chứng; cũng không nên tiếp tục rollout khi có tín hiệu lỗi nghiêm trọng.

Rollback target cần là phiên bản đã biết tốt, được phép chạy và tương thích với trạng thái hiện tại. Nếu phiên bản cũ có lỗ hổng hoặc đã bị thu hồi, lựa chọn đúng thường là roll-forward đến bản sửa đã được kiểm tra.

## 8. Chuẩn bị traffic và chiến lược rollout để phục hồi

Phương án phục hồi cần xác định cách chuyển traffic, vì đưa artifact cũ lên chưa chắc làm người dùng tự động đi đến phiên bản đó.

| Chiến lược | Cách hỗ trợ phục hồi | Điều cần chuẩn bị |
|---|---|---|
| Rolling | Dừng rollout giữa chừng và thay lại các instance đã cập nhật | Khả năng chạy song song hai phiên bản, drain và readiness |
| Blue-green | Chuyển traffic về môi trường blue đã giữ lại | Môi trường cũ còn sống, dữ liệu và session tương thích |
| Canary | Đưa tỷ lệ traffic về 0% cho phiên bản lỗi | Route revision, metric phân tách theo phiên bản và tiêu chí dừng |
| Recreate | Dừng phiên bản mới rồi khởi chạy phiên bản ổn định | Downtime chấp nhận được và artifact cũ sẵn sàng |
| Feature flag | Tắt chức năng gây lỗi mà không thay toàn bộ artifact | Flag có thể đổi nhanh, có audit và không phụ thuộc vào code lỗi |

Với blue-green, giữ môi trường cũ trong một khoảng thời gian sau khi chuyển traffic có thể giúp phục hồi nhanh. Tuy nhiên, không nên xóa môi trường cũ trước khi hoàn tất thời gian xác minh và chắc chắn dữ liệu dùng chung tương thích.

Với canary, nên xác định trước ngưỡng dừng, thời gian quan sát và tỷ lệ traffic tối đa. Khi có lỗi, control plane cần dừng tăng traffic, cập nhật route và xác minh data plane đã áp dụng cấu hình mới. Cần lưu ý kết nối dài hạn, session affinity và cache DNS có thể khiến traffic thực tế không đổi ngay lập tức.

## 9. Xác định điều kiện kích hoạt phục hồi

Một runbook cần nêu rõ điều kiện nào khiến đội ngũ dừng rollout hoặc kích hoạt phương án phục hồi. Điều kiện nên dựa trên tín hiệu có thể đo lường và ngưỡng phù hợp với SLO.

Ví dụ về tín hiệu:

- Error rate tăng vượt ngưỡng trong cửa sổ quan sát.
- Latency p95 hoặc p99 vượt SLO liên tục.
- Tỷ lệ giao dịch thành công giảm đáng kể.
- Health check hoặc readiness thất bại ở nhiều instance.
- Database connection pool cạn hoặc queue backlog tăng bất thường.
- Dữ liệu sai lệch, mất giao dịch hoặc vi phạm invariant nghiệp vụ.
- Security alert cho thấy credential hoặc artifact bị xâm phạm.
- Một dependency quan trọng không đáp ứng và không có failover khả dụng.

Cần phân biệt tín hiệu tạm thời với lỗi có tính hệ thống. Ngưỡng nên xét thời gian, số lượng request tối thiểu và baseline. Với lỗi dữ liệu hoặc bảo mật có tác động nghiêm trọng, không nhất thiết phải chờ đủ cửa sổ quan sát mới dừng rollout.

Một quyết định phục hồi có thể theo luồng:

~~~mermaid
flowchart TD
    A["Bắt đầu rollout"] --> B["Theo dõi health, SLI và nghiệp vụ"]
    B --> C{"Có tín hiệu lỗi vượt ngưỡng?"}
    C -->|Không| D{"Đã đủ thời gian quan sát?"}
    D -->|Không| B
    D -->|Có| E["Tiếp tục rollout theo kế hoạch"]
    C -->|Có| F["Dừng mở rộng traffic"]
    F --> G["Xác định phạm vi và lớp thay đổi"]
    G --> H{"Phiên bản ổn định tương thích?"}
    H -->|Có| I["Rollback artifact/config/traffic"]
    H -->|Không| J{"Có thể giảm thiểu bằng flag hoặc traffic?"}
    J -->|Có| K["Tắt tính năng hoặc chuyển traffic"]
    J -->|Không| L["Đánh giá roll-forward hoặc phục hồi dữ liệu"]
    I --> M["Xác minh dịch vụ và dữ liệu"]
    K --> M
    L --> M
    M --> N{"Đạt tiêu chí phục hồi?"}
    N -->|Có| O["Ghi nhận và kết thúc phục hồi"]
    N -->|Không| P["Tiếp tục incident response"]
~~~

Điều kiện dừng và người có quyền quyết định cần được thống nhất trước khi phát hành. Trong một số hệ thống, automation có thể tự động dừng canary; thao tác rollback dữ liệu hoặc thay đổi có tác động lớn vẫn có thể cần người phê duyệt.

## 10. Runbook phục hồi cần có những gì?

Runbook là hướng dẫn thao tác có thể thực hiện trong sự cố. Nó cần đủ cụ thể để người trực không phải tự đoán lệnh, target hoặc thứ tự bước.

Một runbook nên bao gồm:

1. **Phạm vi:** service, môi trường, region và các dependency liên quan.
2. **Điều kiện kích hoạt:** ngưỡng metric, lỗi nghiệp vụ, cảnh báo bảo mật hoặc quyết định incident commander.
3. **Rollback target:** version, artifact digest, config revision và release record.
4. **Kiểm tra trước thao tác:** schema hiện tại, migration đã chạy, traffic, backup và dependency.
5. **Quyền thực hiện:** vai trò được phép dừng rollout, đổi traffic, rollback hoặc restore.
6. **Các bước thao tác:** lệnh hoặc hành động cụ thể theo nền tảng, có thứ tự và điều kiện dừng.
7. **Bước xác minh:** readiness, smoke test, metric, luồng nghiệp vụ và tính nhất quán dữ liệu.
8. **Phương án nếu thất bại:** roll-forward, failover, restore hoặc escalation.
9. **Thông tin liên hệ:** owner, on-call, database owner, platform và security.
10. **Bằng chứng:** nơi ghi log, event, thời điểm và người thực hiện.

Không nên viết runbook chỉ với câu “rollback về bản trước”. Cần chỉ rõ bản trước là digest nào, cấu hình nào đi cùng, có cần chuyển traffic không, migration nào đã chạy và tiêu chí nào xác nhận hoàn tất.

Ví dụ cấu trúc runbook:

~~~text
Service: orders-api
Environment: production
Trigger: error rate > agreed threshold for the observation window
Known-good release: 4.1.3
Artifact digest: sha256:known-good...
Config revision: orders-prod-113

Pre-check:
- Confirm current release and schema version.
- Confirm known-good artifact is available and signature is valid.
- Confirm rollback compatibility and traffic target.
- Check whether any destructive migration has run.

Actions:
- Pause rollout.
- Reduce traffic to the new version.
- Deploy the approved known-good digest.
- Apply the compatible config revision.
- Wait for readiness and drain old connections.

Verification:
- Run smoke tests.
- Check error rate and latency.
- Verify critical business transactions.
- Check data integrity and queue backlog.

Escalation:
- If schema is incompatible, stop code rollback and contact database owner.
- If data integrity is uncertain, preserve evidence and invoke data recovery procedure.
~~~

Đây là mẫu minh họa, không phải lệnh có thể chạy trực tiếp. Runbook thực tế cần được kiểm tra trên nền tảng và service tương ứng.

## 11. Phân biệt phục hồi ứng dụng và phục hồi dữ liệu

Phục hồi ứng dụng thường nhanh hơn phục hồi dữ liệu. Đưa image cũ lên có thể mất vài phút; restore database có thể mất lâu hơn và làm mất các giao dịch phát sinh sau thời điểm backup.

Trước khi chọn phương án, cần phân loại dữ liệu:

- **Dữ liệu không trạng thái hoặc có thể tái tạo:** cache, file build hoặc dữ liệu tạm có thể tạo lại.
- **Dữ liệu trạng thái có thể replay:** event hoặc message có log và offset đủ để phát lại.
- **Dữ liệu nghiệp vụ quan trọng:** đơn hàng, thanh toán, tài khoản và giao dịch cần bảo toàn.
- **Dữ liệu cấu hình:** schema version, feature flag, policy và trạng thái migration.
- **Dữ liệu dẫn xuất:** index, materialized view hoặc cache có thể xây dựng lại từ nguồn chuẩn.

Nếu ứng dụng mới ghi dữ liệu theo định dạng cũ vẫn đọc được, rollback code có thể an toàn. Nếu định dạng đã thay đổi, cần migration tương thích hoặc roll-forward. Nếu dữ liệu đã sai, cần xác định phạm vi record bị ảnh hưởng trước khi restore hoặc chạy correction.

Không nên restore toàn bộ database chỉ để sửa một lỗi ứng dụng nếu có thể sửa tiến lên mà không mất dữ liệu hợp lệ. Point-in-time recovery có thể đưa database về thời điểm trước sự cố, nhưng những giao dịch hợp lệ sau thời điểm đó cũng có thể bị mất. Quyết định phải có sự tham gia của data owner và người chịu trách nhiệm nghiệp vụ.

## 12. Diễn tập phương án phục hồi

Một phương án chỉ được xem là đáng tin khi đã được thử trong điều kiện phù hợp. Đọc runbook hoặc kiểm tra artifact tồn tại không chứng minh rằng rollback sẽ thành công.

Có thể diễn tập theo nhiều mức:

- **Tabletop exercise:** đội ngũ cùng đi qua kịch bản và xác định quyết định, người thực hiện, phụ thuộc và thông tin cần có.
- **Restore test:** khôi phục backup vào môi trường cách ly, kiểm tra thời gian và tính toàn vẹn.
- **Rollback rehearsal:** triển khai phiên bản mới rồi quay lại phiên bản ổn định trong staging.
- **Traffic failback test:** kiểm tra chuyển traffic về backend cũ và drain kết nối.
- **Failure injection:** mô phỏng lỗi readiness, dependency hoặc metric để kiểm tra điều kiện dừng rollout.
- **Game day:** diễn tập incident có phối hợp giữa phát triển, platform, database và security.

Mỗi lần diễn tập nên ghi lại:

- Thời điểm bắt đầu và kết thúc.
- Phiên bản và digest được dùng.
- Các bước runbook có thể thực hiện đúng.
- Thời gian khôi phục thực tế so với RTO.
- Điểm phục hồi dữ liệu thực tế so với RPO.
- Bước nào cần quyền hoặc thông tin chưa được chuẩn bị.
- Lỗi phát hiện và hành động cải thiện.

Nếu rollback rehearsal thất bại, không nên coi phương án đã sẵn sàng chỉ vì đã hoàn thành tài liệu. Cần sửa runbook, cải thiện tương thích hoặc điều chỉnh release gate trước khi áp dụng cho production.

## 13. Ví dụ: rollback Orders API sau thay đổi migration

Giả sử Orders API phiên bản 4.2.0 bổ sung display_name để thay thế dần customer_name. Trong release này, migration thêm cột mới nhưng vẫn giữ cột cũ. Ứng dụng mới đọc display_name khi có dữ liệu và tiếp tục hỗ trợ customer_name trong giai đoạn chuyển tiếp.

Trước khi phát hành, đội ngũ đã:

- Lưu image digest của 4.1.3 và xác minh chữ ký.
- Ghi config revision của 4.1.3.
- Kiểm tra 4.1.3 vẫn đọc/ghi được schema sau bước expand.
- Xác nhận migration không xóa cột cũ.
- Thử rollback 4.2.0 về 4.1.3 trong staging.
- Kiểm tra backup và ghi rõ runbook.

Sau khi canary 10%, error rate của API tăng do một lỗi xử lý null trong 4.2.0. Database schema vẫn tương thích với 4.1.3 và không có migration phá hủy nào chạy.

Đội vận hành dừng rollout, chuyển traffic khỏi 4.2.0, triển khai image digest của 4.1.3 cùng cấu hình đã xác minh, rồi chạy smoke test. Sau khi error rate và latency trở lại baseline, nhóm kiểm tra các giao dịch và queue backlog. Cột display_name được giữ lại vì nó không gây lỗi cho phiên bản cũ; việc contract schema sẽ được thực hiện ở release sau khi đã xác nhận không còn ứng dụng cũ phụ thuộc vào cột customer_name.

Nếu release 4.2.0 đã xóa customer_name hoặc chuyển dữ liệu theo cách không thể đảo ngược, rollback 4.1.3 có thể không an toàn. Khi đó, đội ngũ cần roll-forward bằng bản sửa tương thích hoặc thực hiện phục hồi dữ liệu theo kế hoạch được data owner phê duyệt.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi “quay lại phiên bản trước” | Không biết artifact và config chính xác | Ghi version, digest, config revision và release ID |
| Giữ tag nhưng không giữ artifact | Không thể lấy lại nội dung cũ | Retention registry và xác minh digest |
| Giả định code rollback sẽ khôi phục database | Phiên bản cũ có thể không đọc được schema mới | Kiểm tra tương thích và expand-contract |
| Không thử restore backup | Phát hiện backup lỗi khi có sự cố | Diễn tập restore định kỳ |
| Restore toàn bộ dữ liệu khi chưa đánh giá | Có thể làm mất giao dịch hợp lệ | Xác định phạm vi, PITR và data owner |
| Rollback về artifact có lỗ hổng đã biết | Đưa rủi ro bảo mật trở lại production | Chọn bản sửa an toàn hoặc roll-forward |
| Không chuẩn bị config cũ | Ứng dụng cũ chạy với cấu hình mới không tương thích | Lưu config revision và kiểm tra theo version |
| Chuyển traffic nhưng không drain connection | Request đang chạy có thể bị cắt | Có chính sách graceful shutdown và connection drain |
| Không có người quyết định | Trì hoãn phục hồi trong incident | Phân vai và quyền từ trước |
| Không kiểm tra sau rollback | Pipeline báo thành công nhưng nghiệp vụ vẫn lỗi | Smoke test, metric và data integrity checks |
| Runbook chỉ tồn tại trên tài liệu | Người trực không thực hiện được trong thực tế | Rehearsal và cập nhật theo kết quả |

## 15. Checklist trước khi bắt đầu deployment

### Phiên bản và artifact

- [ ] Rollback target được xác định và phê duyệt.
- [ ] Artifact cũ còn tồn tại trong registry hoặc kho lưu trữ.
- [ ] Digest/checksum và chữ ký được xác minh.
- [ ] Source commit, build run và provenance có thể truy vết.
- [ ] Artifact không bị thu hồi hoặc có lỗ hổng nghiêm trọng chưa xử lý.

### Cấu hình và hạ tầng

- [ ] Config revision tương thích với rollback target đã được lưu.
- [ ] Secret reference và identity cần thiết còn hợp lệ.
- [ ] Hạ tầng và runtime vẫn hỗ trợ phiên bản cũ.
- [ ] Route, load balancer và traffic policy có thể chuyển về backend ổn định.
- [ ] Có phương án drain connection và xử lý session.

### Dữ liệu

- [ ] Schema hiện tại tương thích với phiên bản rollback.
- [ ] Migration đã được phân loại có thể đảo ngược hay chỉ có thể roll-forward.
- [ ] Backup gần nhất và transaction log có thể truy cập.
- [ ] Restore đã được thử trong khoảng thời gian phù hợp.
- [ ] RTO, RPO và tác động mất dữ liệu đã được xác định.
- [ ] Có owner phê duyệt khi cần restore hoặc correction dữ liệu.

### Quy trình và con người

- [ ] Trigger dừng rollout và điều kiện phục hồi được định nghĩa.
- [ ] Runbook có các bước, target, quyền và tiêu chí xác minh cụ thể.
- [ ] Người có quyền dừng rollout và rollback đã được xác định.
- [ ] Owner của ứng dụng, database, platform và security có thể liên hệ.
- [ ] Phương án đã được diễn tập hoặc có bằng chứng kiểm tra phù hợp.
- [ ] Release record lưu artifact, config, migration, backup reference và runbook version.

## 16. Kết luận

Phương án phục hồi cần được chuẩn bị trước khi triển khai, bắt đầu từ việc xác định phiên bản ổn định, giữ artifact bất biến, lưu cấu hình tương thích và đánh giá thay đổi dữ liệu. Rollback ứng dụng chỉ an toàn khi phiên bản cũ có thể hoạt động với trạng thái hiện tại; nếu không, đội ngũ cần cân nhắc roll-forward, tắt tính năng hoặc phục hồi dữ liệu theo quy trình riêng.

Một kế hoạch đáng tin cậy phải có điều kiện kích hoạt, người chịu trách nhiệm, runbook cụ thể, backup có thể restore, mục tiêu RTO/RPO và tiêu chí xác minh sau phục hồi. Khi các bước này được diễn tập và gắn với release record, đội ngũ có thể phản ứng nhanh hơn, giảm thao tác suy đoán và bảo vệ dữ liệu cũng như tính liên tục của dịch vụ khi triển khai gặp lỗi.
