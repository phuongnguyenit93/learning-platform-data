# Phân biệt quay lại cấu hình cũ, sửa tiếp và khôi phục dữ liệu

Khi một lần triển khai Infrastructure as Code (IaC) gây lỗi, nhóm vận hành thường phải chọn giữa quay lại cấu hình trước đó, sửa tiếp trên trạng thái hiện tại hoặc khôi phục dữ liệu từ backup. Ba cách này có thể cùng xuất hiện trong một sự cố, nhưng giải quyết những vấn đề khác nhau. Chọn sai cách có thể làm gián đoạn lâu hơn, ghi đè dữ liệu mới, tạo drift giữa mã và hạ tầng hoặc khiến Terraform state không còn phản ánh tài nguyên thật.

**Rollback cấu hình** đưa mã hoặc cấu hình hạ tầng về một phiên bản trước. **Roll-forward** giữ trạng thái hiện tại và triển khai một thay đổi sửa lỗi tiếp theo. **Data restore** phục hồi dữ liệu từ snapshot, backup hoặc point-in-time recovery (PITR) về một thời điểm đã chọn. Khôi phục Terraform state là một thao tác khác nữa: nó phục hồi metadata quản lý, không tự khôi phục resource hay dữ liệu ứng dụng.

Quyết định phục hồi cần bắt đầu bằng việc xác định điều gì đã hỏng và trạng thái nào cần được giữ. Mã nguồn, cấu hình hạ tầng, Terraform state và dữ liệu ứng dụng có vòng đời khác nhau. Một ứng dụng có thể cần rollback binary nhưng vẫn phải giữ database đã migrate; một database có thể cần PITR trong khi hạ tầng mới vẫn được giữ; hoặc một lỗi IAM có thể chỉ cần roll-forward policy mà không cần khôi phục dữ liệu.

## Phân biệt bốn đối tượng cần phục hồi

Trong một sự cố IaC, cần tách riêng bốn lớp:

| Đối tượng | Nội dung | Cách phục hồi thường gặp |
| --- | --- | --- |
| Mã và cấu hình khai báo | Git commit, Terraform module, provider constraint, biến và policy | Revert commit, chọn release trước hoặc tạo commit sửa tiếp |
| Hạ tầng thực tế | VM, network, database instance, IAM, storage, load balancer và cấu hình cloud | Apply cấu hình cũ, roll-forward, chuyển traffic hoặc thay đổi resource có kiểm soát |
| Terraform state | Binding giữa resource address và remote object, metadata provider và trạng thái quản lý | Dùng backend versioning/backup và quy trình state recovery có kiểm chứng |
| Dữ liệu ứng dụng | Database rows, object, file, queue, event và transaction | PITR, snapshot restore, backup restore, replication hoặc phục hồi logic |

Một thao tác ở lớp này không tự sửa lớp còn lại. Revert Git không tự đưa hạ tầng về trạng thái cũ nếu chưa có plan/apply. Khôi phục state không đưa VM hoặc database về cấu hình trước. Restore database không tự rollback Terraform resource. Cần ghi rõ lớp nào đang gặp sự cố và lớp nào là nguồn dữ liệu có thẩm quyền.

## Ba chiến lược phục hồi

### Rollback cấu hình

Rollback cấu hình đưa mã hoặc desired state về một phiên bản đã biết là ổn định. Với IaC, nhóm có thể revert commit gây lỗi hoặc chọn release trước, sau đó tạo plan mới và review các hành động mà Terraform dự kiến thực hiện.

Rollback phù hợp khi:

- Lỗi xuất phát từ thay đổi cấu hình mới.
- Cấu hình trước vẫn tương thích với trạng thái dữ liệu hiện tại.
- Các thao tác trước đó có thể đảo ngược an toàn.
- Hạ tầng chưa trải qua thay đổi không tương thích hoặc mất dữ liệu.
- Plan rollback không đề xuất destroy/replace ngoài dự kiến.

Rollback có thể không phù hợp khi migration dữ liệu đã thay đổi schema, resource đã bị thay thế, API hoặc provider không hỗ trợ hạ cấp, hoặc trạng thái mới đã được các hệ thống khác sử dụng. Revert commit chỉ thay đổi mã nguồn; nó không bảo đảm hành động apply ngược là an toàn.

### Roll-forward

Roll-forward giữ trạng thái hiện tại và triển khai một thay đổi mới để sửa lỗi. Ví dụ, nếu cấu hình mới đã tạo database parameter group và ứng dụng đã bắt đầu dùng tính năng mới, nhóm có thể sửa parameter hoặc phát hành một commit tương thích thay vì quay lại toàn bộ stack.

Roll-forward phù hợp khi:

- Trạng thái hiện tại đã được các thành phần khác sử dụng.
- Thay đổi trước khó đảo ngược hoặc rollback tạo thêm rủi ro.
- Database schema hoặc dữ liệu đã tiến về phía trước.
- Có thể sửa lỗi bằng một thay đổi nhỏ, có thể kiểm thử và giới hạn phạm vi.
- Hạ tầng vẫn hoạt động đủ để triển khai bản sửa.

Roll-forward không có nghĩa tiếp tục triển khai bất chấp rủi ro. Nếu lỗi đang gây mất dữ liệu hoặc mở rộng quyền truy cập, trước tiên cần containment: dừng job, cô lập resource, chặn traffic hoặc thu hồi quyền nguy hiểm. Sau đó mới triển khai bản sửa đã được đánh giá.

### Khôi phục dữ liệu

Data restore đưa dữ liệu về một bản backup hoặc thời điểm đã chọn. Các phương pháp thường gặp gồm snapshot restore, full/incremental backup, transaction log replay, PITR, object version restore và queue replay.

Restore phù hợp khi dữ liệu đã bị xóa, ghi đè, hỏng hoặc biến đổi không thể sửa bằng migration ngược. Trước khi restore, phải xác định phạm vi dữ liệu bị ảnh hưởng, thời điểm dữ liệu còn tốt, RPO, phụ thuộc giữa các hệ thống và cách xử lý dữ liệu được tạo sau thời điểm backup.

Restore có thể làm mất các transaction hợp lệ phát sinh sau thời điểm khôi phục. Với database production, đôi khi cần restore sang instance mới, kiểm tra dữ liệu rồi chuyển ứng dụng sang endpoint mới thay vì ghi đè trực tiếp lên database đang chạy.

## So sánh nhanh để chọn hướng phục hồi

| Tình huống | Hướng ưu tiên để đánh giá | Lý do và điều kiện |
| --- | --- | --- |
| Sai giá trị cấu hình, chưa có thay đổi dữ liệu | Rollback cấu hình hoặc roll-forward nhỏ | Chọn phương án có plan an toàn và thời gian phục hồi ngắn hơn |
| Mã ứng dụng mới lỗi nhưng schema vẫn tương thích ngược | Rollback application release | Giữ hạ tầng và dữ liệu nếu chúng vẫn đúng |
| Migration đã mở rộng schema, ứng dụng cũ vẫn tương thích | Rollback ứng dụng, giữ schema mới | Không cần đảo migration nếu schema mới vẫn tương thích |
| Migration đã xóa/biến đổi dữ liệu không thể đảo | Roll-forward hoặc data restore có chọn lọc | Rollback code không phục hồi dữ liệu đã mất |
| Database bị xóa hoặc corruption | Data restore/PITR | Cần phục hồi nội dung dữ liệu và kiểm tra tính nhất quán |
| IAM policy bị thu hẹp làm dịch vụ mất quyền | Roll-forward policy sửa lỗi hoặc rollback policy có kiểm soát | Xác minh quyền cần thiết và tránh mở rộng quá mức |
| Terraform state bị hỏng nhưng resource còn nguyên | State recovery hoặc import/reconciliation | Không restore database hay destroy resource để sửa metadata |
| Resource bị thay thế ngoài dự kiến | Đánh giá cấu hình, dữ liệu và khả năng chuyển traffic | Có thể cần restore dữ liệu hoặc roll-forward trên resource mới |
| Secret bị lộ | Rotate/revoke credential và sửa nguồn cấu hình | Khôi phục secret cũ có thể tái sử dụng credential đã bị lộ |

Đây là hướng đánh giá ban đầu, không phải quy tắc tự động. Mỗi quyết định cần dựa trên bằng chứng về trạng thái thật, tác động tới người dùng và khả năng đảo ngược.

## Đánh giá trước khi quyết định

### Xác định tác động và phạm vi

Trước khi chọn rollback, roll-forward hay restore, trả lời:

- Dịch vụ nào bị ảnh hưởng và người dùng đang gặp vấn đề gì?
- Sự cố bắt đầu sau commit, plan, apply hoặc migration nào?
- Resource nào đã thay đổi thật và resource nào chỉ xuất hiện trong plan?
- Có thao tác nào đang chạy hoặc pipeline nào còn retry không?
- Dữ liệu có bị mất, ghi đè hoặc biến đổi không?
- Có resource stateful nào đã bị replace/destroy không?
- Hệ thống phụ thuộc có tiếp tục ghi dữ liệu trong lúc phục hồi không?
- Có thể cô lập tác động mà không cần khôi phục toàn bộ stack không?

Ghi nhận thời gian theo UTC và liên kết commit SHA, deployment ID, plan hash, pipeline run, cloud audit event, resource ID và database operation ID nếu có. Tránh kết luận nguyên nhân chỉ vì hai sự kiện xảy ra gần nhau.

### Xác định RTO và RPO

**Recovery Time Objective (RTO)** là thời gian mục tiêu để khôi phục dịch vụ về mức chấp nhận được. **Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

Ví dụ:

- RTO 30 phút: dịch vụ cần hoạt động trở lại trong khoảng thời gian này.
- RPO 5 phút: tổ chức chấp nhận mất tối đa khoảng 5 phút dữ liệu, nếu chính sách và hệ thống backup thực sự đáp ứng.

Rollback cấu hình có thể nhanh nhưng không giải quyết RPO nếu dữ liệu đã hỏng. PITR có thể đáp ứng RPO nhưng mất nhiều thời gian hơn RTO nếu database lớn hoặc cần xác minh. Cần chọn phương án đáp ứng cả mục tiêu phục hồi dịch vụ và dữ liệu, hoặc ghi nhận rõ khi không thể đạt.

### Xác định khả năng đảo ngược

Đánh giá từng thay đổi theo các câu hỏi:

- Có thể đưa thuộc tính về giá trị cũ bằng API/provider không?
- Resource có bị replace hoặc cấp ID mới không?
- Có dữ liệu được ghi theo schema hoặc định dạng mới không?
- Credential cũ còn hiệu lực và an toàn để dùng không?
- DNS, endpoint, certificate hoặc client có cache giá trị cũ không?
- Có thay đổi bên ngoài IaC xảy ra sau deployment không?
- Rollback có làm mất bản vá bảo mật hoặc tái mở lỗ hổng không?

Một thay đổi cấu hình có thể nhìn như đảo ngược được nhưng có tác dụng phụ không thể đảo ngược. Ví dụ giảm retention log có thể đã xóa dữ liệu cũ; đổi encryption key có thể khiến backup cũ không đọc được nếu khóa không còn; hạ cấp database engine có thể không hỗ trợ định dạng dữ liệu mới.

## Rollback cấu hình IaC an toàn

### Revert mã không đồng nghĩa rollback hạ tầng

Với Git, `git revert` tạo commit mới đảo nội dung của commit trước. Nó không xóa lịch sử và không tự thực thi thay đổi trên cloud.

```bash
git revert <commit-sha>
git push origin <recovery-branch>
```

Sau khi tạo commit rollback, cần chạy kiểm tra, tạo Terraform plan mới và review. Plan mới có thể đề xuất update, replace hoặc destroy tùy provider, resource và trạng thái thực tế. Không apply chỉ vì commit đã được revert.

Không dùng `git reset --hard` để xóa lịch sử đã chia sẻ hoặc làm biến mất dấu vết sự cố. Trong môi trường cộng tác, revert thường giữ được audit trail và dễ review hơn.

### Review plan rollback

Trước khi apply, kiểm tra:

- Account/project, region, backend, state key và workspace có đúng không.
- Plan có destroy hoặc replace resource stateful không.
- Có resource nào được tạo sau commit lỗi và đang được ứng dụng sử dụng không.
- Có thay đổi IAM, network, DNS hoặc encryption ảnh hưởng tới recovery không.
- Có thay đổi nào ngoài phạm vi incident xuất hiện trong plan không.
- Provider/module version và biến đầu vào có phù hợp với cấu hình cũ không.
- Plan có được tạo từ state mới nhất và còn hợp lệ không.

Nếu plan chứa hành động ngoài dự kiến, dừng và phân tích trước khi apply. Có thể cần sửa HCL để phản ánh trạng thái hiện tại thay vì cố đưa toàn bộ môi trường về snapshot cũ.

### Không áp dụng lại saved plan cũ một cách máy móc

Saved plan được tạo từ một trạng thái state và hạ tầng cụ thể. Sau khi có thay đổi hoặc sự cố, plan có thể stale. Hãy tạo plan mới từ cấu hình đã chọn và trạng thái hiện tại, sau đó review và phê duyệt lại. Không bỏ qua lỗi stale chỉ để hoàn tất rollback nhanh.

### Rollback theo phạm vi nhỏ

Nếu chỉ một module hoặc một resource gây lỗi, cân nhắc rollback phần đó thay vì revert toàn bộ release. Tuy nhiên, phải kiểm tra dependency graph và các output mà module khác đang dùng. Một module network có thể ảnh hưởng nhiều workload; một thay đổi IAM chung có thể ảnh hưởng toàn bộ dịch vụ.

Phạm vi nhỏ giúp giảm blast radius, nhưng chỉ an toàn nếu ranh giới ownership và dependency đã rõ. Không tách plan bằng cách bỏ qua resource liên quan chỉ để làm diff ngắn hơn.

## Roll-forward có kiểm soát

### Khi nào sửa tiếp an toàn hơn quay lại?

Roll-forward thường là lựa chọn tốt khi hệ thống đã tiến tới trạng thái mới và việc quay lại sẽ tạo thêm chuyển đổi rủi ro. Ví dụ:

- Database đã thêm cột mới và dữ liệu mới bắt đầu được ghi.
- Resource mới đã nhận traffic hoặc được workload khác tham chiếu.
- Provider đã cập nhật API hoặc schema khiến cấu hình cũ không còn tương thích.
- Một security fix đã được áp dụng và không nên tái mở lỗ hổng.
- Thay đổi đã lan sang nhiều môi trường hoặc hệ thống phụ thuộc.

### Thiết kế bản sửa nhỏ và có thể kiểm chứng

Một roll-forward tốt nên:

1. Xác định nguyên nhân gốc hoặc điều kiện kích hoạt lỗi.
2. Giới hạn thay đổi vào phần cần sửa.
3. Giữ nguyên dữ liệu và resource đang hoạt động nếu có thể.
4. Kiểm thử trên môi trường tương đương hoặc canary.
5. Chạy plan/policy/test và review tác động.
6. Triển khai theo từng đợt, theo dõi health metric.
7. Có tiêu chí dừng nếu lỗi hoặc tác động tăng.
8. Ghi nhận trạng thái mong muốn mới và cập nhật runbook.

Không nên dùng roll-forward để che việc thiếu hiểu biết về trạng thái. Nếu chưa biết resource nào đã thay đổi hoặc dữ liệu có bị hỏng không, cần điều tra trước khi tiếp tục ghi.

### Ví dụ sửa IAM policy

Giả sử một commit thu hẹp IAM policy khiến workload không đọc được một object prefix cần thiết. Có hai lựa chọn:

- Rollback policy về phiên bản trước, nếu phiên bản đó vẫn đáp ứng yêu cầu bảo mật và không cấp quyền quá rộng.
- Roll-forward bằng cách thêm đúng action/resource bị thiếu, giữ nguyên các giới hạn bảo mật khác.

Chọn phương án dựa trên log access denied, policy evaluation và quyền thực tế cần thiết. Không khôi phục wildcard `*` chỉ để dịch vụ hoạt động trở lại nếu có thể cấp quyền hẹp hơn.

## Khôi phục dữ liệu đúng thời điểm

### Chọn loại backup phù hợp

| Phương pháp | Đặc điểm | Tình huống phù hợp |
| --- | --- | --- |
| Full backup | Bản sao đầy đủ tại một thời điểm | Phục hồi toàn bộ khi backup và dung lượng phù hợp |
| Incremental/differential backup | Lưu phần thay đổi sau một mốc backup | Giảm thời gian/chi phí backup; cần chuỗi backup nhất quán |
| Snapshot | Ảnh trạng thái volume/database/storage tại thời điểm chụp | Phục hồi nhanh resource hoặc tạo bản sao để kiểm tra |
| Point-in-time recovery | Phục hồi tới một thời điểm dựa trên backup và log giao dịch | Khôi phục tới ngay trước thao tác gây hỏng nếu dịch vụ hỗ trợ |
| Object versioning | Giữ nhiều phiên bản object | Khôi phục object bị ghi đè/xóa |
| Replication/failover | Chuyển sang bản sao ở vùng/hệ thống khác | Phục hồi tính sẵn sàng; cần kiểm tra dữ liệu đã replicate lỗi hay chưa |
| Logical export/import | Khôi phục chọn lọc schema, bảng hoặc bản ghi | Sửa lỗi phạm vi hẹp và cần kiểm soát dữ liệu |

Replication không phải backup độc lập. Nếu một lệnh xóa hoặc mã hóa sai được replicate ngay, bản sao có thể mang theo lỗi. Cần backup có retention và khả năng khôi phục độc lập.

### Chọn recovery point

Chọn thời điểm dữ liệu cuối cùng còn tốt, không chỉ là backup gần nhất. Xem xét:

- Thời điểm sự cố bắt đầu và thời điểm được phát hiện.
- Thời điểm dữ liệu bị ghi sai hoặc xóa.
- Log giao dịch còn lưu đến đâu.
- Các transaction hợp lệ phát sinh sau mốc khôi phục.
- Các hệ thống khác đã nhận hoặc phát ra dữ liệu liên quan.
- Khóa mã hóa và quyền truy cập cần để đọc backup.

Nếu lỗi bắt đầu lúc 10:00 nhưng được phát hiện lúc 14:00, backup lúc 12:00 có thể đã chứa dữ liệu hỏng. Cần tìm mốc trước khi corruption xảy ra và đánh giá khoảng dữ liệu sẽ mất.

### Restore sang môi trường riêng trước khi cutover

Với dữ liệu quan trọng, cách an toàn thường là restore vào instance hoặc namespace riêng:

1. Tạo target phục hồi tách biệt với production hiện tại.
2. Restore backup/PITR về recovery point đã chọn.
3. Kiểm tra schema, số lượng bản ghi, constraint và tính toàn vẹn.
4. Chạy truy vấn nghiệp vụ và kiểm tra dữ liệu mẫu.
5. Xác định dữ liệu hợp lệ phát sinh sau recovery point có cần replay hay không.
6. Dừng hoặc chuyển luồng ghi theo kế hoạch cutover.
7. Chuyển ứng dụng sang target phục hồi sau khi được phê duyệt.
8. Theo dõi lỗi, độ trễ và dữ liệu phát sinh sau cutover.

Restore trực tiếp lên production có thể phù hợp trong một số dịch vụ managed có quy trình PITR riêng, nhưng phải hiểu rõ liệu thao tác tạo instance mới, ghi đè hay thay đổi endpoint. Không giả định nút Restore chỉ thay đổi dữ liệu mà không tác động hạ tầng.

### Tính nhất quán giữa nhiều hệ thống

Một ứng dụng có thể dùng database, object storage, queue và search index. Khôi phục riêng database có thể tạo trạng thái không nhất quán nếu object hoặc event tương ứng vẫn ở thời điểm mới hơn.

Cần xác định:

- Dữ liệu nào là nguồn sự thật.
- Có thể rebuild search index hoặc cache từ database không.
- Queue có thể purge/replay an toàn không.
- Object storage có versioning hoặc timestamp để chọn cùng recovery point không.
- Có transaction ID hoặc event ID để phát hiện dữ liệu đã xử lý không.
- Có cần tạm dừng consumer/producer trong thời gian restore không.

Không khôi phục từng hệ thống theo thời điểm tùy ý nếu chúng phụ thuộc transaction hoặc event chung. Hãy xác định một recovery plan đồng bộ hoặc quy trình reconciliation sau restore.

## Database migration: lý do rollback code có thể nguy hiểm

### Expand-and-contract

Một migration an toàn thường tách thành nhiều giai đoạn:

1. **Expand:** thêm cột/bảng/index mới mà ứng dụng cũ vẫn hoạt động được.
2. **Deploy tương thích:** ứng dụng mới đọc/ghi theo cách tương thích với cả schema cũ và mới.
3. **Migrate dữ liệu:** backfill hoặc chuyển dữ liệu theo lô, có checkpoint và kiểm tra.
4. **Switch:** chuyển hoàn toàn traffic và thao tác sang schema mới.
5. **Contract:** chỉ xóa cột/bảng cũ sau khi không còn ứng dụng nào sử dụng.

Với cách này, rollback application version có thể vẫn an toàn trong giai đoạn expand vì schema mới còn tương thích với ứng dụng cũ. Sau bước contract, rollback ứng dụng cũ có thể không còn hoạt động.

### Migration phá hủy hoặc không đảo ngược

Các thao tác như drop column, đổi kiểu dữ liệu mất thông tin, chuẩn hóa giá trị không thể đảo, hoặc xóa bản ghi có thể không có migration ngược đáng tin cậy.

Trong trường hợp này:

- Ưu tiên roll-forward nếu có thể sửa dữ liệu hoặc code mà không mất thêm thông tin.
- Nếu dữ liệu đã mất/hỏng, đánh giá PITR hoặc restore có chọn lọc.
- Không chạy migration down chỉ vì ứng dụng mới lỗi.
- Lưu backup và xác minh restore trước migration có rủi ro cao.
- Ghi rõ điểm không thể quay lại trong change plan và approval.

### Ví dụ

Ứng dụng phiên bản mới chuyển trường `full_name` thành `given_name` và `family_name`. Nếu migration chỉ thêm hai cột mới, backfill và vẫn giữ `full_name`, có thể rollback ứng dụng trong khi giữ schema mới. Nếu migration đã xóa `full_name` và ứng dụng cũ vẫn cần trường đó, rollback code sẽ thất bại. Nhóm cần roll-forward adapter hoặc phục hồi schema/dữ liệu phù hợp.

## Terraform state: phục hồi metadata quản lý riêng biệt

### State backup không phải infrastructure backup

Terraform state lưu mapping và metadata cần để quản lý resource. Backend có versioning hoặc backup giúp khôi phục state nếu file bị hỏng hoặc thao tác ghi sai. Tuy nhiên, khôi phục state không đưa cloud resource về giá trị cũ và không phục hồi dữ liệu database.

Ngược lại, restore snapshot database không sửa Terraform state nếu state đã mất binding hoặc ghi nhận resource ID cũ. Cần phối hợp đúng lớp phục hồi.

### Khi nào cần phục hồi state?

- State file bị ghi đè hoặc hỏng.
- Một thao tác state command làm mất binding ngoài dự kiến.
- Backend migration thất bại và state mới không đầy đủ.
- Một thao tác apply hoặc tool khác ghi metadata không đúng.
- State lineage/serial hoặc version bị thay đổi không như dự kiến.

Trước khi restore, dừng mọi writer của state, xác định backend/key/workspace, lưu bản state hiện tại để điều tra và xác định version backup cần dùng. Kiểm tra serial, lineage và thời điểm backup theo hướng dẫn backend/Terraform.

### Quy trình phục hồi state có kiểm soát

1. Dừng pipeline và automation có thể ghi state.
2. Xác nhận không còn apply đang chạy hoặc lock hợp lệ đang được giữ.
3. Sao lưu state hiện tại và metadata backend.
4. Xác định phiên bản state gần nhất trước sự cố.
5. Đối chiếu resource binding trong backup với inventory và cloud API.
6. Phục hồi theo quy trình backend được hỗ trợ, giữ lock và kiểm soát concurrency.
7. Chạy plan/refresh-only hoặc cơ chế kiểm tra phù hợp để phát hiện khác biệt.
8. Review mọi create/update/replace/destroy trước khi apply.
9. Chỉ mở lại pipeline sau khi xác định state mới là nguồn có thẩm quyền.

Không chỉnh trực tiếp state JSON hoặc dùng `terraform state push` nếu chưa hiểu lineage, serial và nội dung binding. Những thao tác này có thể ghi đè state mới hơn hoặc làm mất resource mapping. Luôn giữ backup trước và tuân theo runbook backend.

### Không khôi phục state cũ rồi apply mù quáng

Giả sử state backup không còn ghi nhận một VM được tạo sau thời điểm backup, nhưng VM đó vẫn tồn tại và đang phục vụ traffic. Nếu khôi phục state cũ rồi chạy apply, Terraform có thể cố tạo VM khác hoặc đề xuất thay đổi không đúng. Cần import/reconcile resource hiện hữu vào state hoặc chọn cách phục hồi phù hợp trước khi apply.

State là bản ghi ownership, không phải bản sao có thể thay thế trực tiếp cho trạng thái cloud hiện tại. Sau khi phục hồi, phải đối chiếu state với tài nguyên thực tế.

## Kết hợp rollback, roll-forward và data restore

Một sự cố phức tạp có thể cần nhiều chiến lược theo thứ tự. Ví dụ:

1. Rollback application release để giảm lỗi người dùng.
2. Giữ database schema mới vì ứng dụng cũ vẫn tương thích.
3. Roll-forward một IAM policy sửa quyền bị thiếu.
4. PITR một bảng dữ liệu bị ghi sai vào instance riêng.
5. Reconcile Terraform state nếu resource database được tạo lại.

Điều quan trọng là lập thứ tự phụ thuộc. Không restore database trong khi ứng dụng vẫn tiếp tục ghi dữ liệu không kiểm soát. Không rollback hạ tầng network nếu database mới đang phụ thuộc endpoint đó. Không khôi phục state cũ trong khi pipeline vẫn apply.

### Ma trận tương thích

Trước cutover, kiểm tra phiên bản ứng dụng và schema:

| Application | Schema cũ | Schema mở rộng | Schema đã contract |
| --- | --- | --- | --- |
| Phiên bản cũ | Thường tương thích | Chỉ tương thích nếu migration expand được thiết kế đúng | Có thể không tương thích |
| Phiên bản mới | Có thể không tương thích nếu yêu cầu field mới | Thường là giai đoạn chuyển tiếp | Tương thích nếu release và migration đồng bộ |

Ma trận thực tế cần bổ sung phiên bản API, message format, cache, worker và consumer. Chỉ rollback application khi các dependency còn tương thích.

## Blue-green, canary và giảm rủi ro rollback

### Blue-green deployment

Blue-green duy trì hai môi trường ứng dụng tương đương. Bản mới được triển khai vào môi trường green, kiểm tra rồi chuyển traffic từ blue sang green. Nếu bản mới lỗi, có thể chuyển traffic về blue nhanh hơn việc tái triển khai toàn bộ hạ tầng.

Blue-green không tự giải quyết tương thích dữ liệu. Nếu green đã ghi schema hoặc dữ liệu mà blue không hiểu, chuyển traffic về blue có thể gây lỗi. Cần dùng migration tương thích ngược, dual-read/write có kiểm soát hoặc chiến lược dữ liệu phù hợp.

### Canary release

Canary đưa một phần nhỏ traffic tới phiên bản mới và theo dõi error rate, latency, saturation và business metric. Nếu vượt ngưỡng, dừng rollout hoặc chuyển traffic về phiên bản ổn định.

Canary giúp phát hiện lỗi trước khi toàn bộ traffic bị ảnh hưởng. Nhưng nếu canary thay đổi shared infrastructure hoặc database schema dùng chung, tác động có thể vượt phần traffic canary. Phải phân biệt phạm vi application với phạm vi hạ tầng chia sẻ.

### Feature flag

Feature flag có thể tắt chức năng mới mà không cần rollback toàn bộ application hoặc infrastructure. Flag cần owner, trạng thái mặc định, thời hạn và audit. Không để flag khẩn cấp tồn tại vô thời hạn hoặc thay thế kiểm soát IaC cho cấu hình nền.

## Runbook quyết định phục hồi

### Bước 1: containment

- Dừng pipeline hoặc automation đang tạo thêm thay đổi.
- Giới hạn traffic, tắt feature hoặc cô lập resource nếu cần.
- Bảo vệ dữ liệu và ngăn thao tác xóa/ghi đè tiếp tục.
- Không xóa log, plan artifact, state backup hoặc audit evidence.

### Bước 2: xác định trạng thái thật

- Xác định commit, plan, deployment ID và resource bị ảnh hưởng.
- Kiểm tra Terraform state và backend lock.
- Đối chiếu cloud inventory, API state và audit log.
- Xác định database schema, data timestamp và backup/PITR window.
- Xác định hệ thống phụ thuộc, writer và consumer đang hoạt động.

### Bước 3: chọn chiến lược

- Chọn rollback nếu cấu hình cũ tương thích và plan đảo ngược an toàn.
- Chọn roll-forward nếu trạng thái mới đã được sử dụng hoặc rollback rủi ro hơn.
- Chọn data restore nếu nội dung dữ liệu đã mất/hỏng và không thể sửa logic an toàn.
- Chọn state recovery riêng nếu chỉ metadata quản lý bị hỏng.
- Kết hợp nhiều chiến lược khi có dependency rõ ràng.

### Bước 4: phê duyệt và thực hiện

- Ghi phương án, phạm vi, người phê duyệt và tiêu chí thành công.
- Xác minh backup, recovery point, plan hash và target.
- Thực hiện theo từng bước có checkpoint.
- Theo dõi health, error, latency, data integrity và side effect.
- Dừng nếu trạng thái thực tế khác dự kiến.

### Bước 5: xác minh và đóng sự cố

- Kiểm tra ứng dụng và giao dịch nghiệp vụ quan trọng.
- Kiểm tra dữ liệu, schema, count, constraint và consistency.
- Kiểm tra resource, Terraform state, drift và plan sau phục hồi.
- Xác nhận IAM, network, encryption, backup và monitoring.
- Ghi thời gian phục hồi, RTO/RPO thực tế và dữ liệu bị mất nếu có.
- Lưu root cause, quyết định rollback/roll-forward/restore và bài học.

## Ví dụ tình huống: thay đổi database gây lỗi ứng dụng

Giả sử một commit IaC đổi cấu hình database và một release ứng dụng triển khai migration cùng thời điểm. Sau triển khai, ứng dụng trả lỗi khi truy vấn một cột vừa đổi tên.

### Thu thập bằng chứng

- Commit IaC và application release ID.
- Terraform plan/apply log và resource changes.
- Database migration ID, schema version và thời gian chạy.
- Error log, trace và query lỗi.
- Backup/PITR availability và thời điểm dữ liệu còn tốt.
- Tình trạng traffic và transaction đang chạy.

### Đánh giá lựa chọn

- Nếu migration chỉ thêm cột mới và vẫn giữ cột cũ, rollback application release có thể khôi phục nhanh.
- Nếu migration đã xóa cột cũ nhưng dữ liệu còn nguyên, roll-forward adapter hoặc migration tương thích có thể an toàn hơn.
- Nếu migration đã ghi đè dữ liệu không thể tái tạo, cần đánh giá restore/PITR hoặc phục hồi chọn lọc.
- Nếu chỉ Terraform state bị lỗi, xử lý state riêng và không restore database.

### Xác minh sau phục hồi

Kiểm tra query quan trọng, transaction mới, dữ liệu mẫu, replication lag, backup, connection pool, metric và alert. Chạy Terraform plan mới để xác nhận cấu hình database instance khớp desired state. Không apply một plan cũ chỉ vì application đã rollback.

## Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng revert Git tự rollback cloud | Hạ tầng vẫn ở trạng thái mới | Tạo plan mới, review và apply có kiểm soát |
| Rollback code sau migration phá hủy | Ứng dụng cũ không tương thích schema | Dùng roll-forward hoặc restore dữ liệu/schema phù hợp |
| Restore database mà không dừng writer | Dữ liệu mới tiếp tục ghi vào target đang phục hồi | Lập kế hoạch freeze/cutover và reconciliation |
| Dùng replication như backup | Lỗi xóa/ghi sai được replicate | Duy trì backup độc lập và PITR |
| Khôi phục Terraform state để phục hồi VM | State không thay đổi resource thật | Phục hồi resource bằng cơ chế cloud, state bằng cơ chế state |
| Restore state cũ rồi apply ngay | Có thể tạo trùng hoặc thay thế resource đang hoạt động | Đối chiếu state với inventory và reconcile trước |
| Apply saved plan cũ | Plan có thể stale hoặc target đã thay đổi | Tạo plan mới và review lại |
| Chọn recovery point gần nhất mà không kiểm tra | Backup đã chứa dữ liệu hỏng | Xác định thời điểm corruption và kiểm tra dữ liệu |
| Rollback IAM/security fix | Tái mở lỗ hổng hoặc quyền quá rộng | Ưu tiên sửa tiếp quyền tối thiểu |
| Không kiểm thử restore | Phát hiện backup không dùng được trong sự cố | Diễn tập restore và đo RTO/RPO định kỳ |

## Chỉ số phục hồi cần theo dõi

| Chỉ số | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| RTO thực tế | Thời gian từ lúc gián đoạn đến khi dịch vụ phục hồi | So với mục tiêu và tìm điểm nghẽn |
| RPO thực tế | Khoảng dữ liệu bị mất hoặc phải tái tạo | So với chính sách dữ liệu |
| Restore success rate | Tỷ lệ lần restore hoàn tất và qua kiểm chứng | Đánh giá khả năng dùng backup |
| Restore duration | Thời gian restore theo kích thước và loại dữ liệu | Lập kế hoạch capacity và RTO |
| Rollback/roll-forward frequency | Tần suất từng loại phục hồi | Phát hiện chất lượng release và thiết kế migration |
| State recovery incidents | Số lần state phải phục hồi hoặc reconcile | Đánh giá quản lý backend và quyền writer |
| Data integrity findings | Số lỗi consistency sau phục hồi | Đánh giá quy trình kiểm tra dữ liệu |
| Recovery drill coverage | Tỷ lệ hệ thống đã diễn tập | Phát hiện dịch vụ chưa có runbook được kiểm chứng |

Không đánh giá thành công chỉ bằng việc pipeline xanh hoặc endpoint trả HTTP 200. Cần xác minh dữ liệu và giao dịch nghiệp vụ, resource thực tế, state, quyền và các mục tiêu RTO/RPO.

## Checklist chọn phương án phục hồi

- Sự cố nằm ở mã, cấu hình hạ tầng, Terraform state, dữ liệu hay nhiều lớp?
- Đã xác định commit, deployment, plan, resource và thời điểm gây lỗi chưa?
- Có thao tác nào đang chạy hoặc writer nào cần dừng không?
- Rollback cấu hình có tương thích với schema và dữ liệu hiện tại không?
- Roll-forward có thể sửa lỗi với phạm vi nhỏ và kiểm chứng được không?
- Dữ liệu có bị mất/hỏng; recovery point nào còn tốt?
- RTO và RPO mục tiêu là bao nhiêu; phương án có đáp ứng được không?
- Backup có thể restore và khóa mã hóa còn truy cập được không?
- Có cần restore sang môi trường riêng trước khi cutover không?
- Terraform state có khớp resource thực tế sau phục hồi không?
- Plan mới có hành động destroy/replace ngoài dự kiến không?
- Các hệ thống phụ thuộc, queue, object và consumer có nhất quán không?
- Phương án đã có owner, approval, checkpoint và rollback plan chưa?
- Có tiêu chí xác minh dịch vụ và dữ liệu sau phục hồi không?

## Checklist sau phục hồi

- Dịch vụ đã đạt health check và business transaction quan trọng chưa?
- Dữ liệu đã được kiểm tra schema, constraint, count và consistency chưa?
- RTO/RPO thực tế và khoảng dữ liệu bị mất đã được ghi nhận chưa?
- Backup mới đã được tạo sau khi phục hồi chưa?
- Terraform state, backend lock và resource mapping có đúng không?
- Plan mới có phản ánh trạng thái mong muốn mà không có thay đổi ngoài ý muốn không?
- IAM, network, encryption, secret và monitoring có an toàn không?
- Pipeline và automation đã được mở lại theo thứ tự chưa?
- Root cause, quyết định và bằng chứng đã được lưu chưa?
- Runbook, test, backup policy và migration strategy có cần cập nhật không?

Rollback cấu hình, roll-forward và data restore là ba lựa chọn có mục tiêu khác nhau. Quyết định đúng phụ thuộc vào trạng thái thực tế của hạ tầng, tính tương thích của ứng dụng và schema, mức độ toàn vẹn dữ liệu cùng RTO/RPO. Khi tách rõ mã, resource, Terraform state và dữ liệu; xác minh trước mỗi thao tác ghi; rồi kiểm tra kết quả sau phục hồi, nhóm có thể khôi phục dịch vụ mà không vô tình ghi đè trạng thái hợp lệ hoặc làm mất thêm dữ liệu.
