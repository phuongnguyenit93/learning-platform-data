# Giới hạn của hoàn tác commit khi dữ liệu hoặc tác dụng phụ đã thay đổi

Trong mô hình GitOps, Git lưu trạng thái mong muốn của hệ thống và một controller trên nền tảng đích liên tục đối chiếu trạng thái thực tế với trạng thái được khai báo. Khi một commit làm thay đổi manifest, cấu hình hoặc phiên bản ứng dụng, controller sẽ áp dụng thay đổi đó. Nếu phát hiện lỗi, đội ngũ thường tạo một commit revert để đưa khai báo về trạng thái trước.

Cách này khôi phục được lịch sử cấu hình trong Git và có thể khiến controller đưa một số tài nguyên runtime về cấu hình cũ. Nhưng **revert commit không phải là thao tác hoàn tác toàn bộ những gì đã xảy ra trong hệ thống**. Database có thể đã được migration, message có thể đã được tiêu thụ, email đã gửi, thanh toán đã capture hoặc tài nguyên bên ngoài đã bị xóa. Những tác động này không tự biến mất khi manifest quay lại phiên bản cũ.

Để phục hồi an toàn, cần phân biệt trạng thái khai báo, trạng thái runtime, dữ liệu bền vững và tác dụng phụ ngoài hệ thống. Quyết định revert hay forward-fix phải dựa trên trạng thái thực tế và khả năng tương thích của các thành phần, sau đó được xác minh bằng kiểm tra kỹ thuật và nghiệp vụ.

## 1. Git revert thay đổi lịch sử mong muốn như thế nào?

Git revert tạo một commit mới đảo ngược phần thay đổi của commit trước đó. Lịch sử vẫn được giữ nguyên: commit ban đầu vẫn tồn tại, commit revert ghi nhận thay đổi ngược lại. Đây là cách phù hợp với nhánh dùng chung vì không viết lại lịch sử đã được chia sẻ.

Ví dụ:

~~~bash
git log --oneline
git switch -c recovery/revert-release
git revert <commit-sha>
git push -u origin recovery/revert-release
~~~

Trong GitOps, sau khi commit revert được merge vào nhánh được theo dõi, controller nhận thấy desired state đã thay đổi và bắt đầu reconcile. Tùy cấu hình, controller có thể cập nhật Deployment, ConfigMap, policy hoặc các resource khác để phản ánh nội dung mới trong Git.

Cần phân biệt ba hành động:

- **Git revert:** tạo commit mới để đảo ngược thay đổi trong repository.
- **Runtime rollback:** đưa workload hoặc tài nguyên đang chạy về một revision trước đó bằng cơ chế của nền tảng.
- **Data recovery hoặc compensation:** phục hồi dữ liệu hoặc tạo hành động nghiệp vụ bù trừ cho tác động đã xảy ra.

Ba hành động có thể được phối hợp, nhưng không thay thế nhau. Một commit revert chỉ thay đổi desired state. Nó không tự chạy ngược mọi migration, thu hồi mọi message đã phát hoặc khôi phục dữ liệu đã xóa.

## 2. GitOps controller chỉ reconcile những gì được mô tả

GitOps controller thường đọc repository, render manifest hoặc chart, rồi so sánh với trạng thái tài nguyên trên nền tảng đích. Khi có khác biệt, controller áp dụng thay đổi theo policy đã cấu hình.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Commit được merge vào Git"] --> B["GitOps controller phát hiện revision"]
    B --> C["Render desired state"]
    C --> D["So sánh với observed state"]
    D --> E["Áp dụng thay đổi lên nền tảng"]
    E --> F["Runtime và controller hội tụ"]
    F --> G["Health và application verification"]
    G --> H{"Đạt yêu cầu?"}
    H -- "Không" --> I["Điều tra: revert hay forward-fix"]
    H -- "Có" --> J["Theo dõi release"]
    I --> K["Commit thay đổi phục hồi"]
    K --> B
~~~

Controller có thể quản lý Deployment, Service, Ingress, ConfigMap, policy, job hoặc tài nguyên cloud tùy công cụ và provider. Nó không tự hiểu toàn bộ ý nghĩa nghiệp vụ của dữ liệu trong database hoặc hành động đã được thực hiện ở một hệ thống ngoài.

Ví dụ, Git khai báo image mới và migration job. Controller có thể tạo job, nhưng nếu job đã cập nhật hàng triệu bản ghi rồi mới thất bại, việc revert manifest chỉ thay đổi trạng thái khai báo của job và ứng dụng. Nó không tự khôi phục các bản ghi đã được cập nhật.

Tương tự, nếu GitOps quản lý một resource có tác dụng tạo cloud load balancer, controller có thể tạo hoặc xóa resource theo manifest. Việc resource được tạo lại sau revert không bảo đảm địa chỉ IP, trạng thái kết nối, dữ liệu hoặc cấu hình bên ngoài trở lại giống hệt trước đó.

## 3. Bốn lớp trạng thái cần xem xét khi phục hồi

Trước khi revert, hãy phân loại thay đổi theo bốn lớp:

| Lớp | Ví dụ | Revert commit có thể làm gì? |
|---|---|---|
| Desired state | Manifest, Helm values, image reference, policy | Đưa khai báo trong Git về trạng thái trước |
| Runtime state | Replica, Pod, Service, route, cấu hình đang nạp | Yêu cầu controller hội tụ về cấu hình cũ |
| Persistent data | Database row, schema, object, volume, queue offset | Không tự đảo ngược dữ liệu đã ghi |
| External side effects | Payment, email, webhook, message, API call | Không thu hồi hành động đã được hệ thống ngoài chấp nhận |

Các lớp có liên quan nhưng có vòng đời khác nhau. Ví dụ, revert Deployment image có thể khởi chạy binary cũ, nhưng binary cũ có thể không đọc được schema mới. Revert manifest của một Job có thể xóa hoặc ngừng Job, nhưng không đảo ngược các batch đã commit.

Một kế hoạch phục hồi phải nêu rõ mỗi lớp sẽ được xử lý thế nào. Nếu chỉ có kế hoạch đưa Git về commit trước, chưa đủ cơ sở để kết luận hệ thống đã được phục hồi.

## 4. Vì sao database migration không tự đảo ngược theo Git?

Migration thường tạo ra thay đổi bền vững. Ví dụ:

- Thêm cột hoặc bảng.
- Backfill dữ liệu.
- Đổi kiểu hoặc chuẩn hóa giá trị.
- Thêm constraint.
- Xóa cột hoặc bảng.
- Chuyển dữ liệu sang cấu trúc mới.
- Ghi trạng thái hoặc ledger mới.

Git có thể lưu file migration, nhưng database đã chạy migration có lịch sử riêng. Nếu commit chứa migration bị revert khỏi repository, điều đó không làm database tự chạy migration ngược. Migration framework thường ghi nhận version đã áp dụng trong schema history hoặc ledger.

Không nên giả định việc xóa file migration khỏi Git làm thay đổi lịch sử migration trong database. Nếu migration đã chạy ở staging hoặc production, việc xóa hay sửa file đã áp dụng còn có thể làm checksum hoặc lịch sử giữa các môi trường không nhất quán.

Một số DDL có thể được rollback trong transaction nếu database hỗ trợ và thao tác chưa commit. Nhưng nhiều thao tác DDL có semantics riêng; backfill, external call hoặc dữ liệu đã được ứng dụng ghi sau migration thường không thể đảo ngược chỉ bằng transaction ban đầu.

Vì vậy, migration cần có kế hoạch riêng: tương thích ngược, checkpoint, kiểm tra dữ liệu, phương án forward migration và khi cần thì backup/restore đã được diễn tập.

## 5. Expand-and-contract giảm nhu cầu rollback schema

Khi thay đổi schema, chiến lược expand-and-contract tạo một cửa sổ tương thích giữa phiên bản cũ và mới:

1. **Expand:** thêm cấu trúc mới mà code hiện tại vẫn hoạt động được.
2. **Deploy compatibility code:** ứng dụng hiểu được cấu trúc cũ và mới.
3. **Backfill:** chuyển dữ liệu theo batch, có checkpoint và đối soát.
4. **Switch:** chuyển đường đọc/ghi sang cấu trúc mới.
5. **Verify:** xác nhận tất cả service, worker và job đã chuyển.
6. **Contract:** loại bỏ cấu trúc cũ trong một lần thay đổi sau.

Nếu release có lỗi trong giai đoạn expand, có thể revert code hoặc cấu hình mà vẫn giữ schema mở rộng vì schema đó còn tương thích. Nếu đã contract và xóa cột cũ, rollback ứng dụng về phiên bản trước có thể không còn an toàn.

Không nên chạy migration phá vỡ cùng một commit với việc chuyển toàn bộ application traffic nếu chưa có cách duy trì tương thích. Tách migration thành các bước giúp có lựa chọn phục hồi rõ ràng hơn.

## 6. Backfill và dữ liệu đã chuyển đổi

Backfill có thể cập nhật một phần hoặc toàn bộ dữ liệu trước khi release gặp lỗi. Revert commit không đưa các giá trị đã chuyển đổi trở lại dạng cũ.

Ví dụ, một migration chuyển cột giá từ số nguyên biểu diễn đồng sang cấu trúc decimal có scale. Nếu job đã xử lý 70% bản ghi rồi thất bại, trạng thái database có thể gồm bản ghi cũ và mới. Revert manifest của job chỉ dừng hoặc thay đổi cấu hình job; nó không xác định bản ghi nào đã được chuyển và bản ghi nào cần phục hồi.

Backfill nên có:

- Checkpoint hoặc partition progress.
- Quy tắc cập nhật idempotent.
- Version hoặc marker cho dữ liệu đã chuyển.
- Batch size và throttling.
- Cách tiếp tục sau crash.
- Đối soát số lượng và giá trị trước/sau.
- Kế hoạch xử lý bản ghi đã thay đổi đồng thời bởi ứng dụng.

Nếu backfill có thể chạy lại an toàn, có thể tiếp tục hoặc chạy lại các batch chưa hoàn tất. Nếu cần đảo ngược dữ liệu, phải có logic migration ngược hoặc bản sao dữ liệu trước chuyển đổi. Không tự suy ra giá trị cũ từ giá trị mới nếu phép biến đổi mất thông tin.

## 7. Side effect ngoài database không thể được thu hồi bằng commit

Ứng dụng có thể thực hiện hành động ngoài database trong lúc phiên bản mới hoạt động:

| Tác dụng phụ | Điều đã xảy ra | Cách xử lý có thể cần |
|---|---|---|
| Thanh toán được capture | Provider đã xử lý giao dịch | Tra cứu giao dịch, void/refund theo quy trình |
| Email/SMS đã gửi | Nhà cung cấp đã chuyển thông điệp | Xác định người nhận và gửi đính chính nếu cần |
| Webhook đã gửi | Bên nhận có thể đã thực thi | Gửi event bù hoặc phối hợp bên nhận |
| Message đã publish | Consumer có thể đã xử lý | Deduplicate, correction event hoặc reconciliation |
| Tài khoản/quyền đã đổi | Hệ thống identity đã áp dụng trạng thái | Khôi phục policy và kiểm tra hoạt động trong thời gian ảnh hưởng |
| Object đã xóa | Storage đã xóa dữ liệu hoặc version | Restore từ versioning/backup nếu có |
| Cloud resource đã tạo | Provider đã cấp tài nguyên | Xác định resource cần giữ, cập nhật hoặc hủy |

Revert code hoặc manifest chỉ có thể ngăn các lần thực thi tương lai nếu nhánh code cũ không còn gọi hành động đó. Nó không gửi lệnh hoàn tiền, thu hồi email hoặc yêu cầu bên nhận webhook quên hành động đã thực hiện.

Với mỗi side effect, cần phân biệt trạng thái requested, accepted, completed và reconciled. Nếu request đến provider timeout, kết quả có thể chưa xác định; hãy tra cứu bằng transaction reference trước khi gửi lại hoặc bù trừ.

## 8. Compensating action khác với undo

Một hành động bù trừ (compensating action) là một hành động nghiệp vụ mới nhằm sửa hoặc giảm tác động của hành động trước. Nó không xóa lịch sử đã xảy ra.

Ví dụ:

- Đơn hàng đã tính phí sai có thể cần ghi credit hoặc điều chỉnh phí.
- Khoản thanh toán đã capture có thể cần refund.
- Quyền truy cập đã cấp nhầm có thể cần thu hồi và kiểm tra audit.
- Message đã kích hoạt quy trình downstream có thể cần phát correction event.
- Một subscription đã tạo có thể cần hủy theo API của nhà cung cấp.

Hành động bù trừ cần có định danh riêng, liên kết đến thao tác gốc và idempotency để có thể retry an toàn. Nếu refund đã thành công nhưng response bị mất, lần chạy lại không được tạo một refund thứ hai.

Với quy trình nhiều dịch vụ, saga hoặc workflow compensation có thể quản lý chuỗi hành động bù. Không phải mọi side effect đều có compensation hoàn hảo: email đã đọc không thể thu hồi; webhook có thể đã gây hành động không thể đảo ngược. Khi đó, cần xác định tác động còn lại và xử lý bằng quy trình nghiệp vụ hoặc thông báo.

## 9. Resource pruning và giới hạn khi tạo lại tài nguyên

GitOps controller có thể được cấu hình prune để xóa tài nguyên không còn trong desired state. Nếu commit loại bỏ một resource khỏi manifest, controller có thể xóa resource trên nền tảng. Revert commit có thể khiến controller tạo lại resource, nhưng việc tạo lại không nhất thiết khôi phục trạng thái trước đó.

Ví dụ:

- Xóa PVC có thể dẫn đến mất hoặc tách volume tùy reclaim policy và storage provider.
- Xóa database instance rồi tạo lại có thể tạo database rỗng thay vì dữ liệu cũ.
- Xóa LoadBalancer có thể làm thay đổi địa chỉ IP hoặc DNS target.
- Xóa Secret rồi tạo lại với giá trị khác có thể làm client mất khả năng xác thực.
- Xóa resource có finalizer có thể bắt đầu quy trình cleanup bất đồng bộ.

Trước khi bật prune hoặc xóa resource stateful, cần hiểu owner reference, finalizer, retention policy, reclaim policy, backup và hành vi của provider. Với dữ liệu quan trọng, cần xác minh backup/restore trước khi cho phép hành động xóa tự động.

Revert manifest chỉ yêu cầu resource tồn tại lại theo khai báo. Nó không bảo đảm resource mới giống hệt instance đã bị xóa, đặc biệt với ID, IP, volume, credential hoặc dữ liệu do provider quản lý.

## 10. Git revert có thể khiến phiên bản cũ không tương thích dữ liệu mới

Một tình huống nguy hiểm là ứng dụng mới đã ghi dữ liệu theo schema hoặc semantics mới. Revert commit đưa image về binary cũ, nhưng dữ liệu không quay lại.

Ví dụ, phiên bản mới ghi trường trạng thái theo enum mới. Phiên bản cũ chỉ hiểu các giá trị cũ. Sau revert, binary cũ đọc record mới và lỗi hoặc diễn giải sai.

Trước khi rollback application, cần kiểm tra:

- Schema hiện tại có còn tương thích với binary cũ không?
- Dữ liệu đã ghi có chứa giá trị hoặc cấu trúc mới không?
- Message mới đã được phát và còn trong queue hoặc event store không?
- Consumer cũ có thể xử lý message mới không?
- Config và secret đã thay đổi có còn phù hợp với binary cũ không?
- Side effect đã xảy ra có yêu cầu đối soát không?

Nếu dữ liệu đã thay đổi theo hướng không tương thích, forward-fix thường an toàn hơn rollback binary. Có thể giữ schema mới, sửa code mới để xử lý đúng hoặc bổ sung adapter tương thích, thay vì ép hệ thống quay về một phiên bản không hiểu dữ liệu hiện tại.

## 11. Chọn revert, runtime rollback hay forward-fix

Không phải mọi sự cố đều nên revert commit. Hãy chọn hành động theo loại thay đổi và trạng thái đã áp dụng.

| Tình huống | Hướng xử lý thường phù hợp | Điều cần xác minh |
|---|---|---|
| Manifest sai, chưa tạo side effect | Revert commit hoặc sửa manifest | Controller đã áp dụng gì? |
| Image mới lỗi, schema vẫn tương thích | Revert image reference hoặc runtime rollback theo quy trình | Binary cũ đọc được dữ liệu hiện tại không? |
| Config mới sai, code tương thích | Revert config commit | Secret/config revision và propagation |
| Migration additive đã hoàn tất | Có thể revert application code, giữ schema mở rộng | Schema mới có tương thích code cũ không? |
| Migration phá vỡ đã chạy | Forward-fix hoặc migration bù có kiểm soát | Dữ liệu đã chuyển và code đang chạy |
| Dữ liệu đã bị xóa | Restore/point-in-time recovery nếu phù hợp | RPO, giao dịch sau backup và tác động phục hồi |
| Payment/email/webhook đã xảy ra | Reconciliation và compensating action | Trạng thái thực tế tại provider/bên nhận |
| Resource stateful bị prune | Restore hoặc tái tạo theo kế hoạch dữ liệu | Volume, backup, identity và retention |

Một quyết định phục hồi nên ghi rõ: thay đổi nào được revert trong Git, runtime nào được chuyển, dữ liệu nào cần giữ, side effect nào cần bù và tiêu chí nào xác nhận sự cố đã được kiểm soát.

## 12. Quy trình phục hồi GitOps an toàn

Khi phát hiện lỗi sau một commit, có thể thực hiện theo trình tự:

1. **Dừng mở rộng tác động:** tạm dừng promotion hoặc rollout tiếp theo; dùng kill switch nếu có và phù hợp.
2. **Xác định revision:** ghi commit SHA, artifact digest, config revision, thời điểm sync và các resource đã thay đổi.
3. **Đọc trạng thái nền tảng:** kiểm tra controller condition, operation, Pod, Job, event và resource thực tế.
4. **Phân loại thay đổi:** tách desired state, runtime, persistent data và external side effects.
5. **Đánh giá tương thích:** xác định binary cũ có đọc được schema, message và config hiện tại không.
6. **Chọn hướng phục hồi:** revert commit, runtime rollback, forward-fix, data restore hoặc compensation.
7. **Thực hiện qua nguồn quản lý:** với resource do GitOps quản lý, thay đổi desired state qua repository và quy trình được kiểm soát.
8. **Theo dõi reconciliation:** xác nhận controller đã xử lý đúng revision và không còn drift ngoài dự kiến.
9. **Đối soát dữ liệu và side effect:** tra cứu giao dịch, message, record và tài nguyên bên ngoài.
10. **Xác minh runtime:** readiness, smoke test, business journey và metric.
11. **Ghi nhận kết quả:** lưu quyết định, người thực hiện, bằng chứng và tác động còn lại.

Nếu cần thao tác khẩn cấp trực tiếp trên cluster, phải hiểu GitOps controller có thể ghi đè thay đổi thủ công trong lần reconcile tiếp theo. Sau khi giảm tác động, hãy đưa trạng thái mong muốn vào Git hoặc cơ chế quản lý chuẩn để tránh drift kéo dài.

## 13. Tránh vòng lặp reconcile và xung đột giữa thao tác thủ công với Git

Trong GitOps, thay đổi thủ công trên cluster có thể bị controller phát hiện là drift và đưa về desired state trong Git. Điều này có thể gây xung đột nếu người vận hành đang cố phục hồi bằng lệnh trực tiếp.

Ví dụ, người vận hành scale Deployment thủ công để giảm tải, nhưng Git vẫn khai báo replica cao hơn. Controller có thể scale trở lại. Tương tự, sửa ConfigMap trực tiếp có thể bị ghi đè bởi lần sync tiếp theo.

Trong sự cố, cần quy định:

- Có tạm suspend reconciliation cho resource hoặc application không?
- Ai được phép thực hiện emergency override?
- Thay đổi trực tiếp nào chỉ là tạm thời?
- Khi nào phải cập nhật Git để ghi nhận trạng thái phục hồi?
- Làm thế nào để bật lại reconciliation và xác minh desired/observed state?
- Có cần giữ audit của thao tác thủ công không?

Không suspend toàn bộ GitOps controller nếu chỉ một resource gặp lỗi và có cơ chế giới hạn phạm vi. Việc tạm dừng reconcile cần có owner, thời hạn và điều kiện bật lại. Nếu controller tiếp tục chạy, mọi emergency change phải được phối hợp với desired state để tránh bị đảo ngược bất ngờ.

## 14. Backup và point-in-time recovery là một quy trình riêng

Khi dữ liệu đã bị xóa hoặc biến đổi sai, có thể cần restore từ backup hoặc point-in-time recovery (PITR). Đây là thao tác dữ liệu riêng, không phải phần tự động của Git revert.

Trước khi restore, cần đánh giá:

- Backup hoặc transaction log có bao phủ thời điểm cần phục hồi không?
- RPO cho phép mất bao nhiêu dữ liệu?
- Các giao dịch hợp lệ phát sinh sau thời điểm backup sẽ được giữ, replay hay đối soát thế nào?
- Restore ảnh hưởng đến tất cả database hay chỉ một schema/table?
- Ứng dụng có cần dừng ghi trong thời gian restore không?
- Replica, cache, search index và data warehouse có cần đồng bộ lại không?
- Có thể thử restore trên môi trường cô lập trước không?

Restore toàn bộ database có thể xóa các giao dịch hợp lệ phát sinh sau backup. Một lựa chọn là restore vào database tạm, trích xuất phần dữ liệu cần phục hồi rồi hợp nhất có kiểm soát. Phương pháp này phụ thuộc vào tính nhất quán, khóa và quan hệ dữ liệu.

Backup chỉ đáng tin khi đã kiểm thử restore và xác minh dữ liệu. Việc có snapshot không chứng minh có thể khôi phục đúng trong thời gian yêu cầu.

## 15. Ví dụ: revert một release đã chạy migration và phát event

Giả sử commit A thay đổi Orders API, thêm cột mới, backfill một số bản ghi và phát event OrderRepriced. Sau khi canary mở rộng, phát hiện một phần đơn hàng có phí sai.

**Trạng thái đã xảy ra:**

- GitOps đã deploy image mới.
- Migration thêm cột đã hoàn tất.
- Backfill đã cập nhật một phần dữ liệu.
- Một số event đã được publish.
- Consumer Inventory hoặc Billing có thể đã xử lý event.
- Một số đơn hàng đã được khách hàng thanh toán.

Nếu chỉ revert commit A, controller có thể deploy image cũ và manifest cũ. Nhưng cột mới vẫn tồn tại, dữ liệu đã backfill vẫn giữ nguyên, event đã phát vẫn có thể nằm trong queue và thanh toán đã capture không tự được hoàn lại.

Quy trình phù hợp:

1. Dừng mở rộng rollout và tắt nhánh tính phí mới để ngăn tạo thêm sai lệch.
2. Xác định commit, digest, migration version và thời điểm canary.
3. Đối soát đơn hàng, phí, payment provider và event store theo định danh.
4. Kiểm tra binary cũ có tương thích với schema đã expand không.
5. Nếu tương thích, có thể revert image/config trong Git; giữ schema mở rộng.
6. Phân loại event đã phát và consumer đã xử lý; phát correction event hoặc chạy reconciliation nếu cần.
7. Hoàn tiền/điều chỉnh các giao dịch đã xác nhận sai theo quy trình nghiệp vụ.
8. Sửa logic, tạo candidate mới và kiểm thử trên dữ liệu đại diện.
9. Mở lại canary sau khi dữ liệu và side effect đã được kiểm soát.

Ví dụ này cho thấy revert commit có thể giúp đưa runtime về code cũ, nhưng việc phục hồi đầy đủ cần xử lý riêng dữ liệu và các hệ thống ngoài.

## 16. Ghi nhận quyết định và bằng chứng phục hồi

Một recovery record cần giúp người khác hiểu điều gì đã xảy ra, tại sao chọn hành động đó và bằng chứng nào xác nhận hệ thống đã ổn định.

Nên lưu:

- Incident ID và release ID.
- Commit gây thay đổi và commit revert hoặc fix-forward.
- Artifact digest và config revision trước/sau.
- GitOps application, sync status và reconciliation result.
- Resource hoặc workload đã thay đổi.
- Migration version, checksum và dữ liệu đã chuyển.
- Backup/PITR reference nếu sử dụng.
- Danh sách side effect và trạng thái tại hệ thống ngoài.
- Compensating action, idempotency reference và kết quả.
- Smoke test, business verification và metric sau phục hồi.
- Người quyết định, người thực hiện, thời điểm và tác động còn lại.

Không ghi secret, token hoặc payload nhạy cảm vào recovery record. Dùng ID tham chiếu và đường dẫn đến hệ thống có phân quyền.

## 17. Lỗi thường gặp khi dùng Git revert để phục hồi

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Git đã revert nhưng database vẫn ở schema mới | Migration có lịch sử riêng | Kiểm tra migration ledger và schema thực tế |
| Binary cũ crash sau revert | Dữ liệu đã được ghi theo format mới | Kiểm tra data compatibility và chọn forward-fix |
| Resource xuất hiện lại nhưng dữ liệu rỗng | Resource stateful đã bị xóa/prune và tạo lại | Kiểm tra volume, reclaim policy và backup |
| Thanh toán hoặc email vẫn xảy ra sau khi tắt flag | Request/job đã qua điểm tạo side effect | Kiểm tra in-flight work và trạng thái provider |
| Controller liên tục ghi đè emergency fix | Desired state trong Git chưa được cập nhật | Đồng bộ recovery commit và reconciliation |
| Revert commit nhưng lỗi vẫn còn | Side effect hoặc config ngoài Git chưa được xử lý | Đối soát runtime, data và external systems |
| Rollback tạo thêm lỗi | Phiên bản cũ không tương thích schema/message mới | Kiểm tra version matrix và contract |
| Job chạy lại gây dữ liệu trùng | Job hoặc migration không idempotent | Kiểm tra checkpoint, deduplication và execution ID |
| Trạng thái cluster khác với Git lâu dài | Reconciliation bị suspend hoặc lỗi | Kiểm tra sync status, controller events và quyền |

Không đánh dấu incident resolved chỉ vì commit revert đã merge hoặc GitOps báo Synced. Cần xác minh trạng thái runtime, dữ liệu và tác dụng phụ theo phạm vi sự cố.

## 18. Checklist giới hạn của Git revert

Trước khi revert một commit GitOps, hãy xác nhận:

- [ ] Đã xác định commit, artifact digest, config revision và tài nguyên bị ảnh hưởng.
- [ ] Đã đọc sync status và observed state trên nền tảng đích.
- [ ] Đã phân loại thay đổi thành desired state, runtime, persistent data và external side effects.
- [ ] Đã kiểm tra migration ledger và schema thực tế.
- [ ] Binary cũ còn tương thích với dữ liệu và message hiện tại.
- [ ] Backfill có checkpoint và có cách tiếp tục hoặc phục hồi.
- [ ] Payment, email, webhook, message và các side effect đã được đối soát.
- [ ] Resource prune/delete có thể ảnh hưởng volume, identity hoặc dữ liệu.
- [ ] Đã chọn rõ revert, runtime rollback, forward-fix, restore hay compensation.
- [ ] Emergency override được phối hợp với GitOps reconciliation.
- [ ] Backup/PITR đã được đánh giá và có phương án giữ giao dịch hợp lệ.
- [ ] Recovery record lưu commit, revision, dữ liệu và hành động bù trừ.
- [ ] Readiness, smoke test và business verification đạt sau phục hồi.

Git revert là cách tạo một thay đổi mới trong lịch sử để đưa khai báo về trạng thái trước, và GitOps controller có thể dùng commit đó để reconcile tài nguyên runtime. Nhưng dữ liệu đã commit, migration đã chạy, resource stateful đã bị xóa và side effect tại hệ thống ngoài có vòng đời riêng. Phục hồi an toàn đòi hỏi kiểm tra từng lớp, chọn đúng giữa revert và forward-fix, rồi thực hiện restore hoặc compensating action khi cần. Chỉ khi runtime, dữ liệu và kết quả nghiệp vụ đều được xác minh, đội ngũ mới có thể kết luận sự cố đã được xử lý.

