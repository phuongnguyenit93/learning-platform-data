# Nhận diện bước phá hủy, thay thế hoặc khó đảo ngược

Một lần triển khai có thể gồm nhiều thao tác: cập nhật image, thay cấu hình, thay instance, migration database, chuyển traffic, xóa tài nguyên cũ hoặc thu hồi credential. Một số thao tác có thể đảo ngược bằng cách triển khai lại phiên bản trước. Một số thao tác khác làm mất dữ liệu, thay đổi hợp đồng hoặc tạo tác động bên ngoài nên không thể hoàn tác chỉ bằng một lệnh rollback.

Trước khi phát hành, nhóm cần nhận diện những bước **phá hủy**, **thay thế** hoặc **khó đảo ngược**, xác định phạm vi ảnh hưởng và chuẩn bị cách phục hồi phù hợp. Mục tiêu là phát hiện rủi ro trước khi pipeline thực hiện thao tác, khi vẫn còn thời gian để chia nhỏ thay đổi, kiểm thử, sao lưu hoặc điều chỉnh thứ tự triển khai.

## 1. Phân biệt thao tác có thể đảo ngược và thao tác khó phục hồi

Không phải mọi thay đổi đều có cùng mức độ rủi ro. Có thể phân loại thao tác triển khai theo khả năng đưa hệ thống trở lại trạng thái trước đó:

- **Có thể đảo ngược (reversible):** có thể khôi phục trạng thái trước bằng cách đổi cấu hình, chuyển traffic hoặc triển khai lại artifact cũ mà không mất dữ liệu mới. Ví dụ: chuyển route về phiên bản service trước khi phiên bản mới nhận ghi dữ liệu.
- **Có thể phục hồi nhưng không tự động đảo ngược (recoverable):** cần backup, restore, replay, thao tác bù trừ hoặc quy trình vận hành riêng. Ví dụ: phục hồi bảng từ snapshot, khôi phục object đã xóa hoặc tái xử lý message.
- **Khó hoặc không thể đảo ngược (irreversible):** thông tin đã bị tiết lộ, dữ liệu đã bị xóa không còn bản sao, giao dịch bên ngoài đã hoàn tất hoặc một thay đổi không tương thích đã được nhiều bên sử dụng. Có thể giảm thiệt hại hoặc tạo trạng thái mới, nhưng không thể khôi phục chính xác trạng thái ban đầu.

Khả năng rollback phụ thuộc vào trạng thái thực tế của hệ thống, không chỉ vào việc có giữ image cũ hay không. Nếu ứng dụng phiên bản mới đã ghi dữ liệu theo schema mới, phiên bản cũ có thể không đọc được dữ liệu đó. Nếu email hoặc thanh toán đã được gửi, quay lại image cũ không thể thu hồi tác động đã xảy ra.

Khi đánh giá một thao tác, hãy hỏi: thay đổi ảnh hưởng tới tài nguyên nào, có mất thông tin không, bên nào đã quan sát hoặc sử dụng kết quả, và có cách phục hồi đã được kiểm chứng hay chưa?

## 2. Nhận diện các nhóm thao tác rủi ro cao

Các thao tác phá hủy hoặc khó đảo ngược thường xuất hiện ở nhiều lớp của hệ thống, không chỉ trong database migration.

| Nhóm | Ví dụ thao tác | Rủi ro chính |
|---|---|---|
| Database/schema | DROP TABLE/COLUMN, đổi kiểu dữ liệu mất mát, xóa index đang được dùng | Mất dữ liệu, lỗi tương thích với ứng dụng cũ, khóa hoặc downtime |
| Dữ liệu nghiệp vụ | Xóa bản ghi, ghi đè hàng loạt, chuẩn hóa hoặc chuyển đổi giá trị | Mất lịch sử, sai quan hệ, không thể dựng lại giá trị gốc |
| Storage/file | Xóa bucket, object, volume, snapshot hoặc thay đổi retention | Mất file và backup, gián đoạn truy cập |
| Hạ tầng | Thay VM, cluster, subnet, load balancer, persistent volume hoặc resource có state | Mất địa chỉ, kết nối, trạng thái hoặc dữ liệu gắn với tài nguyên |
| Identity và secret | Thu hồi key, đổi certificate, xóa service account, thay quyền | Workload hoặc consumer chưa cập nhật có thể mất quyền truy cập |
| Network và traffic | Đổi DNS, firewall, route, ingress hoặc endpoint | Traffic bị chuyển sai, cache DNS giữ cấu hình cũ, kết nối gián đoạn |
| Tích hợp bên ngoài | Gửi email/SMS, tạo giao dịch, webhook, phát hành thông báo | Tác động đã xảy ra ở hệ thống khác, không thể thu hồi hoàn toàn |
| Message và job | Xóa queue, purge dead-letter, bỏ checkpoint hoặc chạy lại batch | Mất công việc, xử lý trùng hoặc bỏ sót dữ liệu |

Một thao tác tưởng như đơn giản có thể có tác động lớn theo ngữ cảnh. Ví dụ, thay DNS record có thể đảo lại ở DNS provider nhưng client và resolver vẫn giữ cache cũ. Xóa một service account có thể khôi phục bằng cách tạo tài khoản mới, nhưng các token, binding và audit identity trước đó không tự trở lại.

## 3. Xác định phạm vi ảnh hưởng và phụ thuộc

Trước khi chạy một thao tác rủi ro cao, cần biết nó ảnh hưởng tới thành phần nào và thành phần nào đang phụ thuộc vào nó. Bản đồ phụ thuộc nên bao gồm ứng dụng, database, queue, storage, secret, network, dịch vụ bên ngoài và người dùng chịu tác động.

Các câu hỏi cần trả lời:

- **Đối tượng bị thay đổi:** tài nguyên, bảng, cột, key, endpoint hoặc nhóm instance nào sẽ bị tác động?
- **Phạm vi:** một instance, một tenant, một vùng, toàn bộ cluster hay toàn bộ khách hàng?
- **Consumer:** phiên bản ứng dụng cũ, worker, báo cáo, job định kỳ hoặc hệ thống bên ngoài nào còn sử dụng đối tượng đó?
- **Dữ liệu:** thao tác có xóa, ghi đè, chuyển kiểu, đổi định danh hoặc thay đổi thứ tự xử lý không?
- **Thời gian ảnh hưởng:** có downtime, read-only window, backlog hoặc giai đoạn hệ thống chạy hỗn hợp không?
- **Tác động dây chuyền:** nếu thao tác thất bại giữa chừng, các bước tiếp theo có thể tiếp tục với trạng thái không nhất quán không?

Không nên đánh giá rủi ro chỉ theo số dòng lệnh hoặc số tài nguyên. Một thay đổi một dòng có thể thu hồi quyền truy cập của toàn bộ service; một migration dài có thể chỉ thêm một cột nullable và không ảnh hưởng phiên bản cũ. Hãy đánh giá tác động thực tế và khả năng tương thích.

## 4. Database migration và thay đổi dữ liệu

Database là nơi thường có các thao tác khó đảo ngược vì schema và dữ liệu được nhiều phiên bản ứng dụng sử dụng. Những thay đổi cần xem xét kỹ gồm xóa bảng/cột, đổi kiểu dữ liệu, thay khóa chính, đổi encoding, hợp nhất bản ghi, xóa dữ liệu cũ hoặc thay đổi constraint.

Ví dụ, nếu phiên bản `2.4` vẫn đọc cột `customer_name`, việc xóa cột ngay trong cùng đợt triển khai `2.5` có thể làm phiên bản cũ lỗi khi rollback hoặc khi một replica cũ còn nhận traffic. Một cách an toàn hơn là dùng mô hình expand-and-contract:

1. **Expand:** thêm cột hoặc cấu trúc mới theo cách tương thích với ứng dụng hiện tại.
2. **Dual compatibility:** triển khai ứng dụng có thể đọc/ghi theo cách hỗ trợ cả cấu trúc cũ và mới trong giai đoạn chuyển tiếp.
3. **Backfill:** chuyển dữ liệu theo batch có checkpoint, giới hạn tải và kiểm tra số lượng/kết quả.
4. **Switch:** chuyển ứng dụng sang cấu trúc mới sau khi dữ liệu đã được xác minh.
5. **Observe:** theo dõi truy vấn, lỗi và consumer còn dùng cấu trúc cũ.
6. **Contract:** chỉ xóa cấu trúc cũ sau khi chắc chắn không còn consumer phụ thuộc và thời gian rollback cần thiết đã qua.

Ví dụ trình tự:

```mermaid
flowchart TD
    A[Schema cu va app cu] --> B[Expand: them cot moi]
    B --> C[Deploy app tuong thich ca hai schema]
    C --> D[Backfill va validate du lieu]
    D --> E[Chuyen doc/ghi sang cot moi]
    E --> F[Theo doi consumer va rollback window]
    F --> G[Contract: xoa cot cu]
```

Migration dữ liệu cần xác định khả năng chạy lại, checkpoint, batch size, thời gian khóa, dung lượng tạm và cách xử lý bản ghi lỗi. Với chuyển đổi mất mát, cần giữ dữ liệu nguồn hoặc bản snapshot có thể phục hồi trước khi ghi đè. Một script migration chạy thành công không đủ; cần kiểm tra invariant nghiệp vụ, số lượng bản ghi và tính nhất quán giữa các bảng.

Không nên mặc định mọi migration đều có thể rollback bằng migration ngược. Migration đảo ngược có thể không khôi phục được giá trị đã bị làm tròn, cắt ngắn, gộp hoặc xóa. Trong trường hợp đó, chiến lược phục hồi có thể là restore, replay hoặc triển khai một bản sửa tiến về phía trước (roll-forward).

## 5. Xóa hoặc thay thế tài nguyên hạ tầng

Infrastructure as Code có thể lập kế hoạch tạo, cập nhật hoặc xóa tài nguyên. Các thay đổi thay thế tài nguyên (replacement) cần được nhận diện trước vì công cụ có thể phải hủy tài nguyên cũ rồi tạo tài nguyên mới khi một thuộc tính không thể cập nhật tại chỗ.

Trước khi áp dụng plan, hãy xem xét:

- Tài nguyên nào được tạo mới, cập nhật tại chỗ hoặc destroy/recreate?
- Resource có lưu state hay dữ liệu bền vững không, ví dụ persistent volume, database instance, object bucket hoặc encryption key?
- Địa chỉ IP, DNS name, endpoint, certificate hoặc identity có thay đổi không?
- Tài nguyên mới có sẵn sàng trước khi tài nguyên cũ bị xóa không?
- Có thể chạy song song hai phiên bản tài nguyên trong giai đoạn chuyển tiếp không?
- Có phụ thuộc ngầm nào không được thể hiện trong IaC plan?

Với resource có state, cần xác minh backup và restore trước khi thay thế. Với resource stateless, có thể dùng mô hình tạo mới, kiểm tra, chuyển traffic rồi mới xóa cũ. Không nên xác nhận một plan chỉ dựa vào tổng số resource thay đổi; cần xem từng hành động destroy/replace và lý do nó xảy ra.

Nếu công cụ IaC cung cấp plan hoặc preview, hãy lưu kết quả đã review và áp dụng đúng plan đó trong cửa sổ triển khai. Nếu state hoặc đầu vào thay đổi sau khi review, cần tạo và kiểm tra plan mới trước khi apply.

## 6. Thay key, certificate và quyền truy cập

Key và certificate có thể được thay thế, xoay vòng hoặc thu hồi trong quá trình triển khai. Đây là thao tác bảo mật cần thiết nhưng có thể làm gián đoạn dịch vụ nếu consumer chưa nhận giá trị mới.

Một quy trình rotation an toàn thường có các bước:

1. Tạo key/certificate mới và lưu trong secret manager hoặc hệ thống PKI.
2. Phân phối giá trị mới tới workload và consumer cần sử dụng.
3. Cho phép giai đoạn chuyển tiếp mà cả giá trị cũ và mới đều hợp lệ nếu giao thức hỗ trợ.
4. Xác minh tất cả consumer đã dùng key mới và không còn request cần key cũ.
5. Thu hồi key cũ, kiểm tra log xác thực và chuẩn bị xử lý nếu có consumer bị bỏ sót.

Nếu nghi ngờ key đã bị lộ, ưu tiên containment và thu hồi theo quy trình ứng phó sự cố; yêu cầu tương thích có thể phải cân nhắc khác với rotation định kỳ. Tuy nhiên, cần ghi nhận consumer bị ảnh hưởng và cách khôi phục quyền truy cập hợp lệ.

Việc xóa identity hoặc thay role cũng cần rà soát workload, pipeline, job định kỳ và công cụ vận hành đang dùng identity đó. Tạo identity mới không tự cập nhật các binding, policy, token cache hoặc cấu hình ở consumer.

## 7. DNS, network và chuyển traffic

Thay đổi DNS, firewall, route, load balancer hoặc ingress có thể làm traffic chuyển sang endpoint mới hoặc bị chặn. Một số thay đổi có thể đảo lại trong control plane, nhưng cache và kết nối đang mở khiến quá trình phục hồi không tức thời.

Trước khi thay đổi, cần:

- Xác định record, route, port, source/destination và policy cụ thể bị tác động.
- Kiểm tra TTL và hành vi cache của resolver/client; giảm TTL trước thay đổi nếu có kế hoạch và đủ thời gian để giá trị cũ hết hạn.
- Xác minh endpoint mới đã sẵn sàng, có chứng chỉ hợp lệ và có khả năng xử lý lưu lượng dự kiến.
- Chuẩn bị đường quay lại và kiểm tra quyền truy cập ở cả endpoint cũ lẫn mới trong giai đoạn chuyển tiếp.
- Theo dõi lỗi kết nối, timeout, latency, tỷ lệ request theo endpoint và trạng thái health check.

Với chuyển traffic, có thể bắt đầu bằng tỷ lệ nhỏ hoặc nhóm người dùng giới hạn, sau đó tăng dần khi các tiêu chí đạt. Nếu phải chuyển ngược, cần tính tới session, cache, kết nối dài hạn và request đang xử lý. Không nên giả định đổi DNS hoặc route là mọi client sẽ lập tức dùng đích mới.

## 8. Tác động bên ngoài và thao tác không thể thu hồi

Một số thao tác tạo ra tác động bên ngoài hệ thống triển khai: gửi email/SMS, phát hành webhook, thu tiền, hoàn tiền, tạo tài khoản ở nhà cung cấp, công bố dữ liệu hoặc gửi thông báo tới người dùng. Khi tác động đã xảy ra, rollback phần mềm không thể làm như chưa từng xảy ra.

Trước khi bật luồng này trong production, hãy xác định:

- Có thể dùng sandbox, dry-run hoặc chế độ chỉ kiểm tra để xác minh không?
- Có idempotency key hoặc cơ chế chống gửi trùng không?
- Có giới hạn số lượng, giá trị giao dịch, tenant hoặc nhóm người nhận trong đợt đầu không?
- Có bước xác nhận thủ công hoặc release gate trước thao tác có tác động lớn không?
- Nếu thao tác thực hiện một phần, làm thế nào để xác định đối tượng đã xử lý và phần còn lại?
- Có quy trình bù trừ như hoàn tiền, hủy đơn, gửi thông báo đính chính hoặc thu hồi quyền không?

Ví dụ, job phát hành hóa đơn có thể đã gửi một phần hóa đơn tới khách hàng trước khi thất bại. Chạy lại toàn bộ job có thể gửi trùng. Job cần lưu execution ID, idempotency key, checkpoint và trạng thái từng đối tượng để tiếp tục phần chưa xử lý hoặc thực hiện quy trình bù trừ.

Với thao tác không thể thu hồi, cần có người chịu trách nhiệm, điều kiện kích hoạt rõ ràng và bằng chứng xác nhận trước/sau. Nếu không thể kiểm thử tác động thật, hãy giới hạn phạm vi ban đầu và theo dõi kết quả ngay khi thực hiện.

## 9. Backup, restore và phương án phục hồi phải được kiểm chứng

Backup chỉ hữu ích khi có thể phục hồi trong thời gian và phạm vi yêu cầu. Trước một thao tác xóa hoặc chuyển đổi dữ liệu, cần xác định backup nào bao phủ dữ liệu, thời điểm tạo, tính nhất quán, nơi lưu, quyền truy cập và thời gian lưu giữ.

Các điểm cần xác minh:

- Backup hoàn tất và có thể đọc; checksum hoặc cơ chế kiểm tra tính toàn vẹn đạt.
- Có thể restore vào môi trường cô lập mà không ghi đè production.
- Dữ liệu được phục hồi đạt invariant và có thể được ứng dụng đọc.
- Thời gian restore phù hợp với RTO và điểm phục hồi phù hợp với RPO.
- Credential, endpoint và quyền sau restore được xử lý để không gửi tác động thật hoặc kết nối nhầm môi trường.
- Người thực hiện biết cách dừng, xác minh và tiếp tục quy trình phục hồi.

Với một số thao tác, snapshot có thể không đủ nếu dữ liệu tiếp tục thay đổi sau thời điểm snapshot. Cần xem xét write freeze, transaction log, replication lag hoặc cơ chế capture changes để bảo đảm phục hồi tới điểm mong muốn.

Không nên coi việc tồn tại file backup là bằng chứng phục hồi. Nếu thao tác có mức độ ảnh hưởng cao, nên thực hiện restore drill hoặc kiểm tra phục hồi gần đây và lưu kết quả trước khi phát hành.

## 10. Dry-run, plan review và kiểm tra trước khi thực thi

Dry-run hoặc preview giúp xem trước tác động mà không thực hiện thay đổi thật, nếu công cụ hỗ trợ. Nó đặc biệt hữu ích với IaC, migration, lệnh xóa hàng loạt và thao tác quản trị dữ liệu.

Một quy trình review có thể gồm:

1. Sinh plan từ đúng commit, artifact, config revision và state dự kiến.
2. Liệt kê thao tác tạo mới, cập nhật, thay thế và xóa.
3. Đánh dấu các thao tác phá hủy hoặc không tương thích.
4. Ước lượng số lượng đối tượng và dữ liệu bị tác động.
5. Chạy trên môi trường thử nghiệm hoặc bản sao phù hợp.
6. Kiểm tra backup/restore, điều kiện dừng và phương án phục hồi.
7. Review bởi owner của dữ liệu hoặc dịch vụ chịu ảnh hưởng khi rủi ro yêu cầu.
8. Áp dụng đúng plan đã review; nếu đầu vào hoặc state thay đổi thì phải review lại.

Dry-run không phải lúc nào cũng mô phỏng được tác động đầy đủ. Nó có thể không phản ánh race condition, hành vi bên thứ ba, cache, traffic thực tế hoặc thay đổi xảy ra sau thời điểm preview. Vì vậy, vẫn cần giới hạn phạm vi, giám sát trong lúc thực hiện và chuẩn bị điều kiện dừng.

## 11. Chọn chiến lược rollout phù hợp với mức độ đảo ngược

Chiến lược rollout nên giảm phạm vi rủi ro và tạo điểm quan sát trước khi mở rộng. Với thao tác có thể đảo ngược, rolling hoặc blue-green có thể giúp chuyển traffic giữa hai nhóm instance. Với migration dữ liệu hoặc thao tác bên ngoài, cần thêm bước tương thích và kiểm soát nghiệp vụ.

Một số cách tiếp cận:

- **Canary:** áp dụng cho một tỷ lệ nhỏ traffic hoặc một nhóm instance trước; quan sát metric và kết quả nghiệp vụ rồi mới tăng dần.
- **Blue-green:** dựng môi trường mới song song, kiểm tra rồi chuyển traffic; giữ môi trường cũ trong khoảng rollback nếu dữ liệu và dependency tương thích.
- **Rolling update:** thay instance theo từng đợt, kiểm tra readiness và giới hạn số instance unavailable.
- **Phased data migration:** chuyển dữ liệu theo batch có checkpoint, đo tải và xác minh sau từng giai đoạn.
- **Feature flag:** phát hành code trước nhưng chỉ bật chức năng sau khi cấu hình, dữ liệu và khả năng quan sát đã sẵn sàng.
- **Roll-forward:** khi dữ liệu hoặc tác động bên ngoài không thể đảo ngược an toàn, triển khai bản sửa tiến về phía trước có kiểm soát thay vì cố khôi phục trạng thái cũ.

Không có chiến lược nào tự bảo đảm an toàn. Blue-green vẫn có thể thất bại nếu cả hai môi trường cùng ghi vào một schema không tương thích; canary vẫn có thể tạo giao dịch thật cho nhóm nhỏ; rolling update vẫn có thể làm hỏng dữ liệu nếu migration không tương thích.

## 12. Ví dụ: thay đổi schema và xóa tài nguyên cũ

Giả sử phiên bản `orders-api:3.0` chuyển từ cột `full_name` sang `first_name` và `last_name`, đồng thời nhóm muốn xóa database index cũ. Đây là thay đổi có rủi ro vì phiên bản trước vẫn có thể chạy trong rollout hoặc cần được dùng khi rollback.

Một kế hoạch an toàn hơn có thể là:

1. Kiểm tra consumer, query, báo cáo và job còn dùng `full_name`.
2. Backup và xác minh khả năng restore database.
3. Thêm hai cột mới mà không xóa cột cũ.
4. Triển khai phiên bản tương thích, ghi dữ liệu mới theo quy tắc đồng bộ.
5. Backfill dữ liệu cũ theo batch và kiểm tra số lượng, giá trị rỗng, độ dài và quan hệ.
6. Chuyển read path sang hai cột mới và theo dõi query/error.
7. Chờ hết rollback window, xác nhận không còn consumer cũ.
8. Xóa cột và index cũ trong một change riêng đã review.

Nếu bước backfill lỗi, có thể dừng và tiếp tục từ checkpoint hoặc sửa dữ liệu nguồn. Nếu bước xóa đã chạy, việc quay lại phiên bản cũ có thể không còn an toàn; lúc đó cần restore dữ liệu hoặc triển khai một migration roll-forward phù hợp. Việc tách bước xóa khỏi lần rollout ứng dụng giúp giảm số thay đổi khó đảo ngược xảy ra cùng lúc.

## 13. Checklist trước khi chạy thao tác khó đảo ngược

Trước khi thực hiện, hãy xác nhận các mục phù hợp với loại thay đổi:

- [ ] Đã liệt kê thao tác tạo mới, cập nhật, thay thế và xóa.
- [ ] Đã đánh dấu bước phá hủy, mất dữ liệu hoặc có tác động bên ngoài.
- [ ] Đã xác định phạm vi, owner, consumer và dependency bị ảnh hưởng.
- [ ] Đã kiểm tra tương thích giữa phiên bản ứng dụng hiện tại, phiên bản mới và schema/dữ liệu.
- [ ] Đã chạy dry-run/plan hoặc thử nghiệm trên môi trường đại diện nếu có thể.
- [ ] Đã xác minh backup, restore và mục tiêu RPO/RTO phù hợp.
- [ ] Đã xác định checkpoint, idempotency và cách tiếp tục nếu thao tác dừng giữa chừng.
- [ ] Đã chuẩn bị điều kiện dừng, giới hạn phạm vi và người có quyền quyết định.
- [ ] Đã xác định rollback, restore, compensation hoặc roll-forward phù hợp; không mặc định rollback luôn khả thi.
- [ ] Đã chuẩn bị metric, log, audit và kiểm tra dữ liệu để xác minh sau thao tác.
- [ ] Đã có thông báo và người tiếp nhận vận hành khi thay đổi ảnh hưởng dịch vụ.
- [ ] Đã lưu plan, kết quả review và định danh release/change liên quan.

## 14. Những sai lầm thường gặp

- **Coi mọi thay đổi đều có rollback:** một image cũ không thể khôi phục dữ liệu đã xóa hoặc giao dịch đã gửi.
- **Gộp migration phá hủy vào cùng lần deploy ứng dụng:** khiến rollback code có thể không tương thích với schema mới.
- **Chỉ kiểm tra số lượng tài nguyên trong IaC plan:** bỏ sót một resource stateful bị destroy/recreate.
- **Tin rằng backup chắc chắn phục hồi được:** chưa restore thử thì chưa biết thời gian và tính toàn vẹn thực tế.
- **Chạy lại job sau timeout mà không có idempotency:** có thể tạo giao dịch, message hoặc thông báo trùng.
- **Thu hồi key cũ trước khi consumer chuyển đổi:** gây lỗi xác thực ở workload hoặc đối tác chưa cập nhật.
- **Đổi DNS rồi kết luận traffic đã chuyển:** resolver, client và connection pool có thể còn giữ đích cũ.
- **Xem dry-run là bảo đảm tuyệt đối:** preview không thể mô phỏng mọi trạng thái runtime hoặc tác động của bên thứ ba.
- **Xóa tài nguyên cũ ngay sau chuyển đổi:** mất phương án quay lại khi phát hiện lỗi muộn hoặc job định kỳ chưa chạy.
- **Không ghi nhận trạng thái một phần:** khiến người vận hành không biết dữ liệu hay instance nào đã được cập nhật.

Trước khi phát hành, hãy xem từng bước có thể xóa, thay thế, chuyển đổi hoặc tạo tác động bên ngoài. Ghi rõ phạm vi, phụ thuộc, bằng chứng thử nghiệm, điều kiện dừng và cách phục hồi đã kiểm chứng. Khi không thể quay lại trạng thái cũ, hãy thiết kế quy trình tiến về phía trước hoặc bù trừ nghiệp vụ ngay từ đầu. Điều này giúp nhóm ra quyết định rollout dựa trên tác động thực tế và giữ khả năng kiểm soát khi một bước triển khai gặp lỗi.
