# Kiểm tra điều kiện đầu vào và các phụ thuộc cần sẵn sàng

Trước khi đưa một phiên bản ứng dụng vào môi trường đích, nhóm triển khai cần xác nhận rằng artifact, cấu hình, quyền truy cập, tài nguyên và các dịch vụ phụ thuộc đều đáp ứng điều kiện vận hành. Một lệnh deploy có thể chạy thành công về mặt kỹ thuật nhưng ứng dụng vẫn không khởi động được, không kết nối được database hoặc không thể phục vụ yêu cầu. Vì vậy, **kiểm tra trước triển khai (pre-deployment checks)** là một cổng kiểm soát quan trọng trong quy trình phát hành.

Với DEVOPS_DEPLOYMENT_FUNDAMENTALS, kiểm tra đầu vào giúp phát hiện lỗi khi phạm vi ảnh hưởng còn nhỏ, tránh bắt đầu rollout trong khi môi trường chưa sẵn sàng và cung cấp bằng chứng để quyết định tiếp tục, trì hoãn hoặc hủy lần triển khai. Các kiểm tra cần gắn với đặc tính của ứng dụng: một worker xử lý batch có phụ thuộc khác với API giao dịch, và một thay đổi chỉ cập nhật nội dung tĩnh có rủi ro khác với migration database.

## 1. Mục tiêu của pre-deployment checks

Một lần triển khai cần đạt ba điều kiện tổng quát:

- **Đầu vào đúng và đáng tin cậy:** artifact đúng phiên bản, có nguồn gốc xác minh được, đã qua các bước build và kiểm thử cần thiết.
- **Môi trường có khả năng tiếp nhận thay đổi:** tài nguyên, quyền, mạng, cấu hình và dịch vụ phụ thuộc đáp ứng các yêu cầu tối thiểu.
- **Thay đổi có thể kiểm soát:** đã đánh giá tương thích, tác động, thời điểm triển khai, giám sát và phương án phục hồi.

Preflight không chứng minh rằng phiên bản mới chắc chắn không có lỗi. Nó loại bỏ những nguyên nhân đã biết có thể khiến triển khai thất bại ngay từ đầu, đồng thời xác nhận các điều kiện để rollout có thể được quan sát và dừng an toàn.

Một quy trình tốt phân biệt **điều kiện bắt buộc** với **điều kiện cảnh báo**. Nếu artifact không tồn tại hoặc pipeline không có quyền triển khai, cần dừng. Nếu một dịch vụ phân tích không thiết yếu đang chậm nhưng ứng dụng có chế độ hoạt động suy giảm được thiết kế rõ ràng, có thể tiếp tục theo chính sách đã phê duyệt. Không nên biến mọi cảnh báo thành blocker hoặc bỏ qua một điều kiện thiết yếu chỉ vì pipeline cần chạy nhanh.

## 2. Kiểm tra artifact và nguồn gốc bản phát hành

Artifact là đơn vị phần mềm sẽ được triển khai, chẳng hạn container image, binary, package hoặc gói ứng dụng. Trước khi triển khai, cần xác nhận:

- Artifact tồn tại trong registry hoặc kho lưu trữ được phép sử dụng.
- Định danh phiên bản hoặc digest khớp với bản phát hành đã được chọn.
- Artifact được tạo từ commit và pipeline run dự kiến.
- Build và các kiểm thử bắt buộc đã hoàn tất thành công.
- Chữ ký, provenance và kết quả kiểm tra thành phần phần mềm đáp ứng policy của tổ chức.
- Artifact có thể được môi trường đích tải xuống và định dạng tương thích với runtime, kiến trúc CPU và nền tảng thực thi.

Với container image, nên triển khai bằng digest đã xác minh khi cần bảo đảm nội dung không thay đổi. Tag như `stable` hoặc `latest` có thể bị di chuyển và do đó không đủ để chứng minh chính xác nội dung sẽ chạy. Nếu quy trình promote artifact từ staging lên production, hãy dùng lại cùng artifact đã kiểm thử thay vì build lại một bản khác.

Nếu artifact bị thu hồi, bị đánh dấu có lỗ hổng nghiêm trọng hoặc không còn được phê duyệt, preflight phải từ chối triển khai. Việc kiểm tra này cần đối chiếu trạng thái artifact tại thời điểm triển khai, vì kết quả scan trước đây có thể đã cũ khi một lỗ hổng mới được công bố.

## 3. Kiểm tra cấu hình và secrets

Artifact thường được dùng ở nhiều môi trường, trong khi cấu hình thay đổi theo đích triển khai. Trước rollout, cần xác nhận cấu hình được chọn đúng môi trường và đủ các trường bắt buộc.

Các nhóm cấu hình thường cần kiểm tra:

**Địa chỉ dịch vụ phụ thuộc:** hostname, port, endpoint database, queue, cache, API nội bộ và dịch vụ bên ngoài. Cần kiểm tra giá trị trỏ đúng môi trường, không để staging gọi nhầm production hoặc ngược lại.

**Tham số runtime:** port lắng nghe, giới hạn CPU/bộ nhớ, số worker, timeout, retry, connection pool, đường dẫn lưu trữ và feature flag. Giá trị cần nằm trong miền hợp lệ và phù hợp với quota của môi trường.

**Secrets và chứng thư:** token, mật khẩu, certificate, private key và thông tin xác thực. Cần xác nhận secret tồn tại, còn hiệu lực, đúng scope và workload có quyền lấy secret. Không in giá trị bí mật vào log preflight.

**Cấu hình mạng và bảo mật:** ingress/egress, policy, TLS, CORS, firewall rule, service account và quyền truy cập. Một cấu hình cú pháp hợp lệ vẫn có thể gây lỗi nếu quyền hoặc đường mạng không cho phép ứng dụng hoạt động.

Nên kiểm tra cấu hình bằng schema hoặc validation rule trước khi áp dụng. Với cấu hình quan trọng, cần lưu revision hoặc checksum để biết chính xác bản nào được dùng trong lần triển khai. Secret nên được tham chiếu qua secret manager và nạp ở thời điểm chạy; không nhúng bí mật vào artifact.

## 4. Xác minh đúng môi trường đích và quyền triển khai

Triển khai nhầm môi trường là lỗi có thể gây hậu quả lớn dù artifact hoàn toàn hợp lệ. Trước khi thay đổi tài nguyên, pipeline cần xác minh đích triển khai bằng các định danh có thể kiểm tra, ví dụ account/subscription/project ID, cluster ID, namespace, region và environment label.

Không nên chỉ dựa vào tên hiển thị như `prod` hoặc `staging`, vì tên có thể trùng hoặc bị cấu hình sai. Pipeline nên so sánh đích thực tế với đích được khai báo trong release request và từ chối nếu không khớp.

Đồng thời, cần kiểm tra danh tính thực thi:

- Credential hoặc workload identity còn hiệu lực và được cấp cho đúng môi trường.
- Role có đủ quyền cần thiết cho thao tác triển khai nhưng không có quyền vượt phạm vi.
- Quyền đọc artifact, cấu hình và secrets được cấp đúng cho job.
- Các bước production approval hoặc change window đã hoàn tất nếu policy yêu cầu.
- Audit log có thể ghi nhận người yêu cầu, người phê duyệt, pipeline run và tài nguyên bị thay đổi.

Nên dùng credential ngắn hạn thay cho khóa dài hạn. Nếu token hết hạn trong lúc rollout, pipeline cần xử lý lỗi rõ ràng và không để trạng thái triển khai dở dang mà không có thông tin phục hồi.

## 5. Kiểm tra năng lực và tình trạng của môi trường

Môi trường đích phải có đủ năng lực để tiếp nhận phiên bản mới. Một deployment có thể cần tài nguyên tạm thời lớn hơn bình thường vì phiên bản cũ và mới cùng chạy trong rolling hoặc blue-green rollout.

Những điều kiện thường cần xác minh:

- CPU, bộ nhớ, dung lượng đĩa, inode và quota còn đủ cho rollout cùng mức tải dự kiến.
- Node hoặc worker có trạng thái phù hợp; scheduler có thể đặt workload vào tài nguyên đáp ứng yêu cầu.
- Registry, storage, network, DNS và dịch vụ điều khiển nền tảng có thể truy cập.
- Không có rollout khác đang thay đổi cùng tài nguyên hoặc gây xung đột.
- Health của nền tảng và workload hiện tại đang ở mức cho phép bắt đầu thay đổi.
- Có đủ capacity để duy trì mức phục vụ tối thiểu trong thời gian thay thế instance.

Ví dụ, một deployment cần ba bản sao mới và policy cho phép tối đa một bản unavailable. Nếu cụm hiện tại đã thiếu node hoặc gần chạm giới hạn bộ nhớ, việc bắt đầu rollout có thể làm số bản sẵn sàng giảm sâu hơn. Khi đó, cần khôi phục capacity hoặc điều chỉnh kế hoạch trước khi triển khai.

Không nên chỉ kiểm tra capacity tức thời. Cần tính đến tải đỉnh, tài nguyên tạm thời khi chạy song song, dung lượng log, image cache, volume và giới hạn kết nối của database. Các phép đo nên dựa trên số liệu quan sát được và biên an toàn đã xác định.

## 6. Kiểm tra các phụ thuộc cần sẵn sàng

Ứng dụng hiếm khi hoạt động độc lập. Nó có thể phụ thuộc vào database, cache, message broker, object storage, DNS, identity provider, dịch vụ thanh toán, API nội bộ hoặc hệ thống bên ngoài. Trước triển khai, cần phân loại phụ thuộc theo mức độ thiết yếu.

**Phụ thuộc bắt buộc (hard dependency):** nếu không truy cập được, ứng dụng không thể khởi động hoặc không thể thực hiện chức năng chính. Ví dụ, một API giao dịch cần kết nối database để đọc và ghi đơn hàng.

**Phụ thuộc tùy chọn (soft dependency):** nếu không sẵn sàng, ứng dụng vẫn có thể phục vụ chức năng cốt lõi nhưng một số tính năng bị suy giảm. Ví dụ, dịch vụ đề xuất sản phẩm có thể tạm ngừng trong khi đặt hàng vẫn hoạt động.

**Phụ thuộc theo thời điểm (runtime dependency):** không cần trong lúc khởi động nhưng cần khi xử lý một loại request hoặc tác vụ nhất định. Ví dụ, worker chỉ cần truy cập object storage khi nhận job xử lý tệp.

Đối với từng phụ thuộc, xác định:

- Endpoint và danh tính kết nối có đúng với môi trường không?
- DNS có phân giải đúng, route và firewall có cho phép kết nối không?
- TLS certificate còn hiệu lực và trust chain có hợp lệ không?
- Credential có quyền thực hiện thao tác cần thiết không?
- Health hoặc readiness của dịch vụ có đáp ứng tiêu chí không?
- Timeout, retry và connection pool có phù hợp với giới hạn của phụ thuộc không?
- Có quota, rate limit, maintenance window hoặc thay đổi đang diễn ra ở phía dịch vụ không?

Một phép kiểm tra TCP thành công chỉ chứng minh có thể mở kết nối ở mức mạng; nó không chứng minh database cho phép truy vấn hoặc API trả về dữ liệu hợp lệ. Khi cần, preflight nên thực hiện health endpoint hoặc truy vấn nhẹ, chỉ đọc, có giới hạn thời gian và không gây tác dụng phụ. Không chạy thao tác ghi dữ liệu thật chỉ để kiểm tra kết nối.

### Xác định mức sẵn sàng phù hợp

Không phải mọi phụ thuộc đều cần đạt cùng một tiêu chí trước rollout. Database chính có thể là điều kiện bắt buộc; hệ thống báo cáo không đồng bộ có thể chỉ cần được giám sát. Với phụ thuộc tùy chọn, ứng dụng cần có hành vi degraded mode đã thiết kế và kiểm thử, thay vì giả định mọi lỗi đều có thể bỏ qua.

Nếu phụ thuộc chưa sẵn sàng, nhóm cần quyết định dừng triển khai, chờ trong một khoảng thời gian có giới hạn hoặc tiếp tục với chế độ suy giảm đã được phê duyệt. Tránh retry vô hạn vì có thể làm tăng tải lên dịch vụ đang gặp sự cố.

## 7. Tương thích dữ liệu và thay đổi schema

Một phiên bản ứng dụng có thể yêu cầu schema mới, index, quyền database hoặc thay đổi dữ liệu. Trước khi rollout, cần xác minh migration đã được xem xét, có thể thực hiện trong thời gian dự kiến và tương thích với phiên bản đang chạy trong giai đoạn chuyển tiếp.

Với triển khai rolling, phiên bản cũ và mới thường cùng hoạt động trong một khoảng thời gian. Vì vậy, schema nên hỗ trợ cả hai phiên bản trong giai đoạn đó. Một cách tiếp cận phổ biến là:

1. **Expand:** thêm cột, bảng hoặc cấu trúc mới theo cách không phá vỡ phiên bản cũ.
2. **Migrate:** chuyển đổi hoặc backfill dữ liệu theo batch có kiểm soát, có thể theo dõi tiến độ.
3. **Switch:** triển khai ứng dụng mới và xác minh đọc/ghi theo cấu trúc mới.
4. **Contract:** chỉ loại bỏ cấu trúc cũ sau khi không còn phiên bản hoặc consumer nào cần dùng.

Preflight cần xác minh migration đã được phê duyệt, quyền thực thi có sẵn, backup/restore đáp ứng mục tiêu, dung lượng và thời gian khóa bảng nằm trong giới hạn. Nếu migration có thể gây khóa hoặc tải lớn, cần đánh giá tác động đến workload hiện tại và lên lịch phù hợp.

Rollback ứng dụng không tự động hoàn tác dữ liệu. Nếu migration không tương thích ngược, nhóm cần phương án roll-forward hoặc phục hồi dữ liệu riêng. Đây là điều kiện cần được làm rõ trước khi bắt đầu thay đổi.

## 8. Kiểm tra chính sách thay đổi và khả năng phục hồi

Trước rollout, xác nhận thay đổi có đúng phạm vi và có đủ điều kiện quản trị:

- Change request hoặc release record xác định rõ artifact, môi trường, thời điểm và người chịu trách nhiệm.
- Các kiểm thử bắt buộc, đánh giá bảo mật và phê duyệt đã hoàn tất.
- Change window, thông báo bảo trì hoặc phối hợp với nhóm phụ thuộc đã được xác nhận nếu cần.
- Có tiêu chí dừng rollout dựa trên health, error rate, latency hoặc chỉ số nghiệp vụ.
- Có phương án rollback hoặc roll-forward cùng điều kiện kích hoạt và người có quyền quyết định.
- Artifact trước đó và cấu hình tương thích vẫn còn khả dụng.
- Backup, snapshot hoặc cơ chế phục hồi dữ liệu phù hợp với loại thay đổi.
- Nhóm trực vận hành biết cách quan sát, liên lạc và xử lý nếu rollout thất bại.

Không phải mọi thay đổi đều cần một quy trình phê duyệt giống nhau. Mức kiểm soát nên tỷ lệ với rủi ro, blast radius, mức độ nhạy cảm của dữ liệu và khả năng đảo ngược.

## 9. Một quy trình preflight có thể tự động hóa

Các kiểm tra nên được tổ chức thành những bước rõ ràng, có kết quả máy đọc được để pipeline quyết định tiếp tục hay dừng.

```mermaid
flowchart TD
    A[Release request] --> B[Verify artifact and provenance]
    B --> C[Validate config and secrets references]
    C --> D[Verify target and identity]
    D --> E[Check capacity and platform health]
    E --> F[Check dependencies and data compatibility]
    F --> G[Verify approvals and recovery plan]
    G --> H{All required gates pass?}
    H -- No --> X[Stop and report blockers]
    H -- Yes --> I[Authorize rollout]
```

Ví dụ một báo cáo preflight có thể ghi nhận trạng thái từng cổng mà không chứa secret:

```yaml
preflight:
  artifact: PASS
  config_validation: PASS
  target_identity: PASS
  capacity: PASS
  database_dependency: PASS
  external_payment_api: WARN
  migration_compatibility: PASS
  approval: PASS
  decision: CONTINUE_WITH_APPROVED_DEGRADED_MODE
```

Đây là cấu trúc minh họa, không phải schema bắt buộc của một công cụ cụ thể. Trong ví dụ, API thanh toán bên ngoài đang cảnh báo; chỉ được tiếp tục nếu ứng dụng có chế độ suy giảm đã được xác nhận và chính sách release cho phép. Nếu database chính hoặc xác minh đích triển khai thất bại, quyết định phải là STOP.

Các bước preflight nên có timeout, log lý do thất bại và tránh lặp thao tác có tác dụng phụ. Kết quả cần gắn với release ID, artifact digest, environment ID và thời điểm kiểm tra để có thể truy vết. Nếu trạng thái môi trường thay đổi đáng kể sau preflight, một số cổng cần được kiểm tra lại ngay trước khi rollout.

## 10. Ví dụ: chuẩn bị triển khai Orders API

Giả sử nhóm chuẩn bị đưa `orders-api:3.4.0` lên production. Phiên bản này bổ sung trường trạng thái giao hàng và gọi thêm một dịch vụ định tuyến. Trước khi rollout, pipeline xác minh image digest và chữ ký, kiểm tra cấu hình production, lấy secret từ secret manager và xác nhận role triển khai chỉ có quyền trên cluster production.

Tiếp theo, pipeline kiểm tra cluster có đủ capacity cho rolling update, database đang khỏe và migration expand đã hoàn tất. Dịch vụ định tuyến được kiểm tra qua health endpoint; nếu dịch vụ này chưa sẵn sàng, nhóm xác định liệu chức năng đặt hàng có thể chạy ở chế độ không đề xuất tuyến đường hay không. Đồng thời, nhóm xác nhận phiên bản `3.3.x` vẫn tương thích với schema mới trong cửa sổ rollout.

Nếu tất cả điều kiện bắt buộc đạt, pipeline ghi lại preflight result và bắt đầu rollout theo từng nhóm nhỏ. Nếu database không truy cập được hoặc migration chưa hoàn tất, pipeline dừng trước khi thay đổi instance. Nếu chỉ dịch vụ định tuyến tùy chọn gặp cảnh báo, pipeline chỉ tiếp tục khi degraded mode đã được kiểm thử và người phụ trách chấp thuận theo policy.

Sau rollout, health check và metric nghiệp vụ tiếp tục xác minh phiên bản mới. Preflight vì vậy là cổng trước triển khai, còn kiểm tra sau triển khai xác nhận ứng dụng thực sự hoạt động trong môi trường đích.

## 11. Checklist trước khi cho phép rollout

Người phụ trách có thể dùng checklist sau để xác nhận các nhóm điều kiện quan trọng:

- Artifact đúng phiên bản/digest, có nguồn gốc và kết quả kiểm tra hợp lệ.
- Cấu hình đã validate, trỏ đúng endpoint và đúng môi trường.
- Secrets tồn tại, còn hiệu lực và workload có quyền truy cập mà không lộ giá trị.
- Account/project, cluster, namespace và region đã được xác minh.
- Danh tính pipeline có quyền tối thiểu và các phê duyệt bắt buộc đã hoàn tất.
- Capacity, quota, node health và trạng thái rollout hiện tại cho phép tiếp nhận thay đổi.
- Mạng, DNS, TLS và các phụ thuộc bắt buộc sẵn sàng.
- Phụ thuộc tùy chọn có degraded mode rõ ràng nếu được phép tiếp tục khi cảnh báo.
- Migration, backup và tương thích dữ liệu đáp ứng yêu cầu của giai đoạn rollout.
- Có tiêu chí dừng, tín hiệu giám sát, người chịu trách nhiệm và phương án phục hồi.

Kiểm tra điều kiện đầu vào và phụ thuộc giúp quy trình triển khai bắt đầu từ một trạng thái có thể kiểm soát. Khi các cổng được xác định theo mức độ thiết yếu, tự động hóa có giới hạn và lưu lại bằng chứng, nhóm có thể giảm triển khai thất bại do cấu hình hoặc môi trường, đồng thời đưa ra quyết định rõ ràng khi một điều kiện chưa sẵn sàng.
