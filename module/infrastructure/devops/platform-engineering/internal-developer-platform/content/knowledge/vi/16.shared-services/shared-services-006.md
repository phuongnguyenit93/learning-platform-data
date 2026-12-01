# Quy định sao lưu, giữ dữ liệu và phục hồi theo trách nhiệm vận hành

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để các dịch vụ có thể vận hành đáng tin cậy, nền tảng còn cung cấp hoặc tích hợp những dịch vụ phụ trợ như database, object storage, message broker, registry, secret store, artifact repository, logging và hệ thống cấu hình. Những dịch vụ này có thể được nhiều ứng dụng cùng sử dụng và thường lưu giữ dữ liệu quan trọng.

Sao lưu (backup), giữ dữ liệu (retention) và phục hồi (restore/recovery) cần được quản lý theo trách nhiệm vận hành rõ ràng. Đội nền tảng có thể chịu trách nhiệm về hạ tầng backup và khả năng khôi phục của dịch vụ dùng chung; đội phát triển chịu trách nhiệm xác định dữ liệu ứng dụng, yêu cầu phục hồi và kiểm tra tính đúng đắn sau restore; chủ sở hữu dữ liệu và bộ phận bảo mật/tuân thủ xác định thời hạn lưu giữ, quyền truy cập và yêu cầu xóa dữ liệu. Một bản backup tồn tại chưa đủ chứng minh dịch vụ có thể phục hồi. Cần biết dữ liệu nào được bảo vệ, ai chịu trách nhiệm, khôi phục trong bao lâu và đã kiểm thử đến mức nào.

IDP nên biến các yêu cầu này thành một phần của service catalog, template, self-service workflow và quy trình vận hành. Khi tạo một dịch vụ hoặc yêu cầu tài nguyên, người dùng cần hiểu lựa chọn backup và retention áp dụng; khi xảy ra sự cố, các bên cần biết ai kích hoạt phục hồi, ai thực hiện và ai xác nhận dữ liệu cùng ứng dụng hoạt động đúng.

## 1. Phân biệt backup, retention và recovery

Ba khái niệm có quan hệ nhưng giải quyết những mục tiêu khác nhau:

- **Backup** là việc tạo bản sao dữ liệu hoặc trạng thái cấu hình để có thể khôi phục sau mất mát, hỏng hóc hoặc thay đổi ngoài ý muốn.
- **Retention** là quy định dữ liệu hoặc bản backup được giữ trong bao lâu, ở đâu, với quyền truy cập và điều kiện xóa nào.
- **Recovery** là quá trình đưa dữ liệu, tài nguyên và dịch vụ trở lại trạng thái có thể sử dụng sau sự cố hoặc yêu cầu phục hồi.

Ví dụ, một database dùng chung có backup hằng ngày và log transaction được lưu trong một khoảng thời gian. Chính sách retention quy định bản backup hằng ngày được giữ trong một số ngày, bản theo tháng được giữ lâu hơn và dữ liệu hết hạn phải được xóa theo quy trình. Khi một nhóm vô tình xóa bảng, đội vận hành có thể phục hồi database tới một thời điểm phù hợp, sau đó đội ứng dụng xác minh dữ liệu và kết nối.

Các hoạt động này cần được thiết kế đồng bộ. Backup quá thường xuyên nhưng không kiểm tra restore có thể tạo chi phí mà không bảo đảm khả năng phục hồi. Retention quá ngắn có thể khiến không còn bản sao phù hợp khi phát hiện sự cố muộn. Retention quá dài làm tăng chi phí, bề mặt truy cập dữ liệu và nghĩa vụ bảo vệ. Recovery không có thứ tự hoặc không có người xác nhận có thể đưa hệ thống trở lại trạng thái kỹ thuật nhưng vẫn sai về nghiệp vụ.

## 2. Xác định phạm vi dữ liệu và dịch vụ cần bảo vệ

Trước khi chọn công nghệ backup, cần xác định dịch vụ phụ trợ lưu loại dữ liệu nào và dữ liệu đó quan trọng ra sao. Không phải mọi dữ liệu đều cần cùng tần suất backup, thời gian lưu giữ hoặc quy trình phục hồi.

Các loại dữ liệu thường gặp trong IDP:

| Dữ liệu | Ví dụ | Rủi ro khi mất |
|---|---|---|
| Dữ liệu nghiệp vụ | Bản ghi đơn hàng, thanh toán, hồ sơ | Mất giao dịch hoặc thông tin phục vụ nghiệp vụ |
| Metadata nền tảng | Service catalog, cấu hình môi trường, mapping owner | Mất khả năng khám phá và quản lý tài nguyên |
| Cấu hình hạ tầng | IaC state, manifest, policy, DNS metadata | Khó tái tạo trạng thái triển khai |
| Artifact | Container image, package, build output | Không thể triển khai lại phiên bản cần thiết |
| Secret và key material | Credential, certificate, encryption key | Mất khả năng truy cập hoặc giải mã |
| Telemetry | Log, metric, trace, audit record | Mất bằng chứng điều tra và vận hành |
| Dữ liệu người dùng | Upload, object, file đính kèm | Mất nội dung người dùng đã tạo |
| Queue và event | Message chưa xử lý, event log | Mất hoặc xử lý lặp công việc |

Cần phân biệt dữ liệu có thể tái tạo với dữ liệu không thể tái tạo dễ dàng. Một container image có thể build lại nếu source, dependency và build environment được giữ nguyên; nhưng không nên giả định mọi artifact đều có thể tái tạo sau khi repository hoặc dependency upstream thay đổi. Log có thể được lưu theo retention ngắn hơn dữ liệu nghiệp vụ, nhưng audit log có thể cần thời gian lưu giữ dài hơn theo chính sách.

### Lập danh mục dữ liệu và dependency

Mỗi dịch vụ phụ trợ nên có hồ sơ mô tả:

- Dữ liệu được lưu và mục đích sử dụng.
- Chủ sở hữu dữ liệu và owner vận hành.
- Hệ thống hoặc ứng dụng tạo, đọc và cập nhật dữ liệu.
- Phân loại dữ liệu và mức độ nhạy cảm.
- Vị trí lưu trữ, region và ranh giới pháp lý nếu áp dụng.
- Cách backup, tần suất và loại bản sao.
- Retention, thời điểm hết hạn và phương thức xóa.
- RPO/RTO mục tiêu và phạm vi được cam kết.
- Quy trình restore, người thực hiện và người xác nhận.
- Liên kết tới runbook, dashboard và bằng chứng kiểm thử.

Service catalog có thể lưu metadata và liên kết tới hồ sơ chi tiết. Không nên ghi nội dung dữ liệu nhạy cảm hoặc secret trực tiếp vào catalog.

## 3. Phân loại mức độ quan trọng và yêu cầu phục hồi

Không phải hệ thống nào cũng cần cùng mức bảo vệ. Có thể phân loại theo tác động khi mất dữ liệu hoặc gián đoạn dịch vụ, kết hợp yêu cầu nghiệp vụ, mức độ quan trọng và nghĩa vụ tuân thủ.

Ví dụ, một registry lưu artifact cho production có thể có yêu cầu availability cao vì nhiều pipeline phụ thuộc. Một môi trường sandbox có thể chấp nhận tái tạo từ đầu và không cần backup dữ liệu tạm. Một secret store hoặc hệ thống quản lý key có thể có yêu cầu phục hồi đặc biệt vì mất key có thể khiến backup của các hệ thống khác không thể giải mã.

Một phân loại tham khảo:

| Mức | Đặc điểm | Hướng bảo vệ |
|---|---|---|
| Critical | Hỗ trợ nghiệp vụ trọng yếu hoặc nhiều dịch vụ production | Backup thường xuyên, bản sao tách biệt, restore test định kỳ, quy trình DR |
| High | Dịch vụ dùng chung có nhiều consumer và ảnh hưởng lớn | Backup theo mục tiêu RPO, giám sát job, kiểm tra restore |
| Standard | Dịch vụ quan trọng nhưng có phương án tái tạo hoặc downtime chấp nhận được | Backup định kỳ, retention phù hợp và runbook |
| Ephemeral | Dữ liệu tạm, có thể tạo lại và không chứa dữ liệu cần giữ | TTL, cleanup và khả năng tái tạo thay cho backup dài hạn |

Mức phân loại phải được xác định theo dữ liệu và tác động, không chỉ theo tên môi trường. Một database development có thể chứa dữ liệu thử nghiệm nhạy cảm; một hệ thống staging có thể chứa bản sao dữ liệu production đã được làm sạch. Cần đánh giá cả nội dung dữ liệu và cách sử dụng.

## 4. Đặt RPO và RTO cho từng dịch vụ

Hai chỉ số thường dùng để xác định mục tiêu phục hồi là RPO và RTO.

- **Recovery Point Objective (RPO):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian. RPO 15 phút nghĩa là tổ chức đặt mục tiêu khôi phục dữ liệu về một thời điểm không cũ hơn khoảng 15 phút trước sự cố.
- **Recovery Time Objective (RTO):** thời gian mục tiêu để khôi phục dịch vụ hoặc khả năng sử dụng sau khi sự cố bắt đầu. RTO 2 giờ nghĩa là mục tiêu đưa dịch vụ trở lại trong khoảng 2 giờ theo cách đo đã thống nhất.

RPO và RTO là mục tiêu cần được kiểm chứng bằng kiến trúc và thử nghiệm. Không nên đặt con số chỉ dựa trên mong muốn. Một database chỉ có snapshot mỗi ngày khó đáp ứng RPO 15 phút nếu không có transaction log hoặc replication phù hợp. Một quy trình restore thủ công kéo dài nhiều giờ khó đáp ứng RTO ngắn nếu chưa tự động hóa và diễn tập.

Ví dụ minh họa:

| Dịch vụ | RPO mục tiêu | RTO mục tiêu | Ghi chú |
|---|---:|---:|---|
| Metadata service catalog | 1 giờ | 4 giờ | Có thể tái tạo một phần từ nguồn khai báo |
| Artifact registry production | 4 giờ | 2 giờ | Cần bảo vệ artifact và metadata manifest |
| Database nghiệp vụ quan trọng | 5 phút | 1 giờ | Cần backup và khả năng point-in-time recovery |
| Sandbox ephemeral | 24 giờ hoặc không cam kết | 1 ngày | Có thể tái tạo theo template |
| Audit store | Theo yêu cầu kiểm toán | Theo quy trình riêng | Cần integrity và retention dài hạn |

Các giá trị trên chỉ là ví dụ. Chủ sở hữu nghiệp vụ, dữ liệu và vận hành cần thống nhất mục tiêu phù hợp. RPO/RTO có thể khác nhau theo từng loại dữ liệu trong cùng một dịch vụ.

### Phân biệt mục tiêu và kết quả thực tế

RPO/RTO cần được đo trong các lần diễn tập hoặc sự cố thực tế. Cần ghi nhận:

- Thời điểm sự cố bắt đầu.
- Thời điểm phát hiện và quyết định phục hồi.
- Thời điểm bắt đầu restore.
- Điểm dữ liệu thực tế được phục hồi.
- Thời điểm hệ thống sẵn sàng kỹ thuật.
- Thời điểm owner xác nhận nghiệp vụ hoạt động.
- Khoảng dữ liệu thực tế bị mất hoặc cần tái nhập.

Không nên dừng đồng hồ RTO khi database vừa khởi động. Nếu ứng dụng chưa kết nối được, dữ liệu chưa được xác minh hoặc consumer chưa hoạt động, dịch vụ chưa thực sự phục hồi theo định nghĩa end-to-end.

## 5. Phân định trách nhiệm vận hành

Backup và recovery là trách nhiệm chung, nhưng từng vai trò phải có phạm vi rõ ràng. Nếu mọi bên đều nghĩ đội nền tảng chịu trách nhiệm toàn bộ, dữ liệu ứng dụng có thể không được kiểm tra; nếu đội phát triển tự chịu trách nhiệm cả hạ tầng backup, các cơ chế dùng chung có thể không nhất quán.

Một mô hình trách nhiệm tham khảo:

| Hoạt động | Đội nền tảng | Đội phát triển/service owner | Chủ sở hữu dữ liệu | Bảo mật/tuân thủ |
|---|---|---|---|---|
| Cung cấp backup platform | Responsible | Consulted | Informed | Consulted |
| Xác định dữ liệu và dependency ứng dụng | Consulted | Responsible | Accountable/Consulted | Consulted |
| Đặt RPO/RTO | Consulted | Responsible | Accountable cùng nghiệp vụ | Consulted |
| Cấu hình backup cho dịch vụ dùng chung | Responsible | Consulted | Consulted | Consulted |
| Xác định retention và legal hold | Consulted | Consulted | Accountable | Responsible/Consulted theo chính sách |
| Theo dõi backup job | Responsible cho hạ tầng | Responsible cho cấu hình dữ liệu ứng dụng | Informed | Informed |
| Kích hoạt restore | Responsible theo runbook | Responsible xác nhận yêu cầu và tác động | Accountable cho quyết định dữ liệu | Consulted khi cần |
| Xác minh dữ liệu sau restore | Consulted | Responsible về kiểm thử ứng dụng | Accountable về tính đúng đắn dữ liệu | Consulted |
| Kiểm tra tuân thủ và audit | Responsible phần nền tảng | Responsible phần ứng dụng | Consulted | Accountable theo phạm vi |
| Diễn tập phục hồi | Responsible cho nền tảng | Responsible cho ứng dụng | Consulted | Consulted |

RACI thực tế cần được điều chỉnh theo tổ chức. Điều quan trọng là xác định rõ ai quyết định thời điểm restore, ai được phép truy cập bản backup, ai chịu trách nhiệm kiểm tra dữ liệu và ai có quyền xác nhận dịch vụ hoạt động trở lại.

### Mô hình shared responsibility

Với dịch vụ được cung cấp dưới dạng managed service, nhà cung cấp có thể chịu trách nhiệm về backup hạ tầng hoặc snapshot nền tảng. Tuy nhiên, đội sử dụng vẫn có thể phải cấu hình retention, bật point-in-time recovery, kiểm tra restore và bảo vệ dữ liệu ở tầng ứng dụng. Không nên suy luận rằng dịch vụ managed tự động đáp ứng mọi yêu cầu backup.

Hợp đồng dịch vụ cần nói rõ phạm vi nhà cung cấp, đội nền tảng và đội ứng dụng chịu trách nhiệm. Ví dụ, provider bảo vệ storage durability nhưng không bảo đảm khôi phục nhầm dữ liệu đã bị ứng dụng xóa hợp lệ; tổ chức vẫn cần backup hoặc versioning để phục hồi logic deletion.

## 6. Chọn chiến lược backup theo loại dữ liệu

Các hệ thống khác nhau cần phương thức backup khác nhau. Một chiến lược phù hợp có thể kết hợp nhiều phương thức.

### Full backup

Sao chép toàn bộ tập dữ liệu trong một lần. Full backup đơn giản khi restore vì bản sao chứa đầy đủ dữ liệu tại thời điểm chụp, nhưng thường tốn thời gian và dung lượng.

### Incremental backup

Chỉ sao lưu phần thay đổi kể từ lần backup trước. Cách này tiết kiệm dung lượng và thời gian, nhưng restore có thể cần full backup cùng chuỗi incremental liên quan. Cần kiểm tra tính toàn vẹn của chuỗi và khả năng khôi phục khi một bản trung gian bị hỏng.

### Differential backup

Sao lưu phần thay đổi kể từ lần full backup gần nhất. Restore thường cần full backup và bản differential mới nhất, đổi lại kích thước bản sao tăng dần cho tới lần full tiếp theo.

### Snapshot

Chụp trạng thái tại một thời điểm của volume, disk hoặc database theo cơ chế provider. Snapshot có thể nhanh và hiệu quả nhờ copy-on-write hoặc cơ chế tương tự, nhưng không phải lúc nào cũng độc lập khỏi hệ thống gốc. Cần biết snapshot có được sao chép sang account, region hoặc storage domain khác hay không.

### Point-in-time recovery (PITR)

Kết hợp full backup hoặc snapshot với transaction log/WAL/binlog để khôi phục tới một thời điểm trong khoảng lưu giữ. PITR hữu ích khi cần phục hồi trước một thao tác xóa hoặc ghi sai dữ liệu.

### Replication

Duy trì bản sao gần thời gian thực ở một node hoặc vùng khác. Replication giúp availability và giảm thời gian chuyển đổi, nhưng không thay thế backup. Xóa nhầm hoặc mã hóa dữ liệu bởi ransomware có thể được nhân bản sang bản replica.

| Phương thức | Ưu điểm | Giới hạn cần xét |
|---|---|---|
| Full | Restore đơn giản, điểm khôi phục độc lập | Tốn thời gian và dung lượng |
| Incremental | Tiết kiệm dung lượng và thời gian backup | Restore phụ thuộc chuỗi bản sao |
| Differential | Restore ít bước hơn incremental | Bản sao lớn dần theo thời gian |
| Snapshot | Tạo nhanh, phù hợp volume và VM | Có thể phụ thuộc provider/storage gốc |
| PITR | Khôi phục tới thời điểm cụ thể | Cần log liên tục và quy trình đồng bộ |
| Replication | Hỗ trợ failover và availability | Có thể nhân bản lỗi hoặc xóa nhầm |

Không nên chọn phương thức chỉ dựa trên chi phí lưu trữ. Cần thử restore với dữ liệu đại diện, đo thời gian và xác nhận kết quả đạt RPO/RTO.

## 7. Bảo đảm backup nhất quán với ứng dụng

Một bản sao được tạo khi ứng dụng đang ghi dữ liệu có thể không nhất quán. Tùy hệ thống, backup cần phối hợp với database engine, filesystem hoặc application quiesce.

Các mức nhất quán thường gặp:

- **Crash-consistent:** tương đương trạng thái sau khi máy bị tắt đột ngột; filesystem hoặc database cần tự phục hồi journal/log khi khởi động.
- **Filesystem-consistent:** đảm bảo filesystem và metadata được flush theo cách phù hợp.
- **Application-consistent:** ứng dụng hoặc database được đưa vào trạng thái phù hợp để snapshot, bảo đảm các cấu trúc dữ liệu liên quan nhất quán hơn.
- **Transaction-consistent:** bản backup phản ánh một ranh giới transaction hợp lệ theo cơ chế của database.

Với database, nên dùng công cụ backup hoặc API được database hỗ trợ, thay vì chỉ sao chép file dữ liệu đang mở. Với nhiều dịch vụ phụ thuộc nhau, có thể cần snapshot phối hợp hoặc lưu checkpoint/event offset để khôi phục nhất quán xuyên hệ thống.

### Backup phân tán và thứ tự dữ liệu

Một hệ thống có database, object storage và message queue có thể cần giữ quan hệ giữa các thành phần. Ví dụ, database lưu metadata của file trong khi object storage giữ nội dung file. Nếu backup hai hệ thống ở các thời điểm quá xa nhau, restore có thể tạo bản ghi trỏ tới object không tồn tại hoặc object không có metadata.

Cần xác định điểm nhất quán chung, chẳng hạn application checkpoint, transaction boundary, event offset hoặc quy trình tạm dừng ghi trong thời gian ngắn. Nếu không thể tạo snapshot nhất quán toàn hệ thống, runbook phải nêu cách xử lý dữ liệu lệch sau restore.

## 8. Bảo vệ bản backup khỏi mất mát và truy cập trái phép

Backup thường tập trung nhiều dữ liệu quan trọng và có thể trở thành mục tiêu tấn công. Nếu tài khoản có quyền xóa production cũng có thể xóa toàn bộ backup, tổ chức có thể mất cả dữ liệu gốc lẫn bản sao trong cùng một sự cố.

Các biện pháp bảo vệ:

- Tách account, project hoặc security boundary lưu backup khỏi môi trường production.
- Dùng danh tính và quyền tối thiểu cho backup/restore.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Quản lý encryption key độc lập, có backup và quy trình phục hồi.
- Bật immutability hoặc retention lock khi phù hợp.
- Bảo vệ bản sao khỏi thao tác xóa hàng loạt.
- Giám sát thay đổi policy, quyền, lifecycle và cấu hình backup.
- Ghi audit cho truy cập, restore, export và purge.
- Kiểm tra checksum hoặc cơ chế integrity của bản sao.
- Có bản sao tách biệt khỏi failure domain chính.

### Quy tắc 3-2-1 và biến thể

Quy tắc 3-2-1 thường được dùng làm nguyên tắc tham khảo: có ít nhất ba bản sao dữ liệu, lưu trên hai loại phương tiện hoặc failure domain khác nhau, và có ít nhất một bản sao ngoài site hoặc vùng chính. Một số tổ chức mở rộng thành 3-2-1-1-0, bổ sung một bản sao offline/immutable và mục tiêu không có lỗi backup chưa được xác minh.

Đây là hướng dẫn thiết kế, không phải công thức bảo đảm an toàn tuyệt đối. Cần xét threat model, chi phí, yêu cầu địa lý, thời gian phục hồi và khả năng quản lý key. Một bản sao khác region nhưng dùng cùng tài khoản quản trị có thể vẫn bị xóa bởi cùng một credential bị xâm phạm.

## 9. Xác định chính sách retention

Retention cần xác định dữ liệu nào được giữ, thời hạn bao lâu, nơi lưu, ai truy cập và cách xóa khi hết hạn. Chính sách phải cân bằng nhu cầu phục hồi, nghiệp vụ, pháp lý, quyền riêng tư và chi phí.

Các chiều cần định nghĩa:

- Loại dữ liệu và mục đích sử dụng.
- Phân loại nhạy cảm và phạm vi người dùng.
- Thời hạn lưu giữ bản backup và dữ liệu gốc.
- Thời điểm bắt đầu tính retention.
- Vị trí lưu trữ và region.
- Quyền truy cập, export và restore.
- Legal hold hoặc yêu cầu tạm dừng xóa.
- Cách xóa an toàn khi hết hạn.
- Bằng chứng hoàn tất xóa và audit.

Có thể dùng các tier tham khảo:

| Tier | Ví dụ dữ liệu | Chính sách gợi ý |
|---|---|---|
| Short-lived | Cache, dữ liệu preview, log debug | TTL ngắn, không backup nếu tái tạo được |
| Operational | Cấu hình dịch vụ, artifact đang hỗ trợ | Giữ đủ để phục hồi các phiên bản còn hoạt động |
| Business | Dữ liệu nghiệp vụ | Theo yêu cầu chủ sở hữu dữ liệu và nghĩa vụ áp dụng |
| Audit/compliance | Audit record, bằng chứng phê duyệt | Theo lịch lưu giữ được phê duyệt, có integrity control |
| Security evidence | Log truy cập, sự kiện bảo mật | Theo yêu cầu điều tra và chính sách bảo mật |

Không nên áp một thời hạn mặc định cho tất cả dữ liệu chỉ vì chúng nằm trong cùng một database hoặc bucket. Có thể cần phân vùng, tag hoặc lifecycle rule theo loại dữ liệu. Cũng cần xác định dữ liệu trong backup có thể chứa bản ghi đã bị xóa ở hệ thống gốc; việc xóa dữ liệu gốc không đồng nghĩa mọi bản backup cũ lập tức biến mất.

### Legal hold và yêu cầu xóa

Khi có legal hold hoặc yêu cầu điều tra, quy trình purge có thể phải tạm dừng với phạm vi được xác định. Khi hold được gỡ, dữ liệu tiếp tục theo retention policy đã phê duyệt.

Với yêu cầu xóa dữ liệu cá nhân hoặc dữ liệu nhạy cảm, cần xác định cách xử lý trên hệ thống gốc, replica, cache, index, export và backup. Có thể backup chỉ được xóa khi hết retention hoặc được xử lý theo cơ chế cryptographic erasure nếu kiến trúc hỗ trợ và chính sách cho phép. Cần có bằng chứng và người chịu trách nhiệm xác nhận.

## 10. Quản lý backup cho dịch vụ phụ trợ dùng chung

Một dịch vụ phụ trợ có thể phục vụ nhiều team hoặc nhiều ứng dụng. Việc backup và restore cần hiểu ranh giới tenant, namespace, database/schema và dữ liệu dùng chung.

Ví dụ, một database cluster dùng chung có nhiều database logic. Một nhóm yêu cầu restore database của mình về thời điểm trước sự cố. Nếu restore toàn bộ cluster tại chỗ, dữ liệu của những nhóm khác có thể bị ghi đè. Phương án an toàn có thể là restore vào một instance tạm, trích xuất database/schema cần thiết rồi nhập có kiểm soát.

Một số nguyên tắc:

- Xác định backup scope theo tenant, database, schema, bucket hoặc volume.
- Phân biệt backup toàn bộ service với backup từng tenant.
- Không cấp quyền restore rộng hơn phạm vi owner được quản lý.
- Thử phục hồi vào môi trường cô lập trước khi ghi đè production.
- Kiểm tra consumer và dependency trước khi chuyển endpoint.
- Ghi nhận owner của dữ liệu và người xác nhận kết quả.
- Có quy trình riêng cho dữ liệu dùng chung không thể tách biệt.

Với shared service, đội nền tảng thường chịu trách nhiệm bảo đảm nền backup hoạt động. Owner ứng dụng cần xác định phạm vi dữ liệu cần phục hồi và xác minh kết quả nghiệp vụ. Chủ sở hữu dữ liệu quyết định tính đúng đắn của dữ liệu được khôi phục.

## 11. Quy trình backup vận hành hằng ngày

Backup cần được vận hành như một dịch vụ có giám sát, không phải một job chạy nền không ai kiểm tra.

Một quy trình cơ bản:

1. Xác định đối tượng và chính sách backup từ catalog hoặc cấu hình dịch vụ.
2. Kiểm tra quyền, dung lượng, encryption key và điều kiện hệ thống.
3. Tạo backup/snapshot hoặc ghi transaction log theo lịch.
4. Ghi metadata: resource ID, thời điểm, loại backup, điểm dữ liệu và retention.
5. Kiểm tra job hoàn tất, checksum hoặc integrity marker.
6. Sao chép bản backup sang failure domain khác nếu chính sách yêu cầu.
7. Áp dụng retention và immutability.
8. Phát cảnh báo khi job thất bại, trễ hoặc dung lượng bất thường.
9. Ghi kết quả vào dashboard và audit store.
10. Chạy restore test theo lịch.

Cần có cảnh báo cho trường hợp không chỉ job thất bại mà còn không có backup mới trong khoảng thời gian cho phép. Một job có thể báo thành công nhưng tạo bản sao rỗng, sai scope hoặc không thể đọc. Vì vậy, kiểm tra cần xác minh metadata và khả năng restore.

### Theo dõi backup freshness

Có thể đo thời gian từ backup thành công gần nhất tới hiện tại. Nếu khoảng cách vượt RPO, cần cảnh báo. Dashboard nên hiển thị:

- Backup gần nhất và thời điểm.
- Backup age.
- Job success/failure và lỗi gần nhất.
- Dung lượng và tốc độ tăng.
- Vị trí bản sao và trạng thái replication.
- Integrity check.
- Restore test gần nhất.
- Retention expiry và trạng thái immutable.

## 12. Quy trình phục hồi khi xảy ra sự cố

Recovery cần được kích hoạt theo quy trình có thẩm quyền. Không phải mọi sự cố đều cần restore; đôi khi failover, rollback ứng dụng hoặc tái tạo hạ tầng là lựa chọn tốt hơn.

Một quy trình tham khảo:

1. **Declare:** xác định sự cố, phạm vi ảnh hưởng và người chỉ huy/incident owner.
2. **Assess:** xác định dữ liệu, dịch vụ và thời điểm cần phục hồi; ước lượng RPO/RTO.
3. **Select recovery point:** chọn backup hoặc thời điểm PITR phù hợp.
4. **Protect current state:** lưu snapshot hiện trạng nếu cần điều tra hoặc rollback.
5. **Restore to isolated target:** phục hồi vào môi trường cô lập hoặc target đã chuẩn bị.
6. **Validate:** kiểm tra integrity, schema, quyền, dữ liệu và dependency.
7. **Application verification:** đội ứng dụng chạy kiểm tra chức năng và nghiệp vụ.
8. **Cut over:** chuyển traffic hoặc endpoint sau khi có xác nhận.
9. **Monitor:** theo dõi lỗi, latency, dữ liệu phát sinh và đồng bộ sau cutover.
10. **Close:** ghi audit, kết quả, RPO/RTO thực tế và bài học.

Không nên restore trực tiếp đè lên production ngay khi chọn được backup. Phục hồi vào môi trường cô lập giúp kiểm tra bản sao, trích xuất phần dữ liệu cần thiết và giảm nguy cơ ghi đè dữ liệu mới hơn.

### Phục hồi toàn bộ và phục hồi có chọn lọc

- **Full service recovery:** khôi phục toàn bộ dịch vụ hoặc datastore khi failure domain bị mất.
- **Point-in-time recovery:** khôi phục tới thời điểm trước lỗi logic.
- **Granular restore:** khôi phục một database, schema, table, object hoặc volume.
- **Cross-region recovery:** khôi phục sang region khác khi region chính không khả dụng.
- **Configuration recovery:** khôi phục IaC state, policy, DNS hoặc metadata để tái tạo dịch vụ.

Lựa chọn phụ thuộc vào phạm vi sự cố và khả năng của công nghệ. Với shared service, granular restore thường cần nhiều kiểm tra để tránh ảnh hưởng tenant khác.

## 13. Phục hồi theo thứ tự dependency

Một ứng dụng phụ thuộc nhiều dịch vụ phụ trợ không thể phục hồi tùy ý. Nếu database chưa sẵn sàng, ứng dụng có thể liên tục lỗi; nếu secret store chưa hoạt động, workload không lấy được credential; nếu DNS hoặc network chưa được khôi phục, các thành phần không thể kết nối.

Một thứ tự tham khảo:

1. Identity, key management và nền tảng truy cập cần thiết.
2. Network, DNS và connectivity.
3. Secret store và certificate service.
4. Storage, database và message broker.
5. Artifact registry và configuration service.
6. Runtime platform, cluster và workload.
7. Ingress, gateway và endpoint.
8. Consumer, scheduled job và tích hợp bên ngoài.
9. Telemetry, alerting và audit pipeline.
10. Kiểm tra end-to-end và chuyển traffic.

Thứ tự thực tế phụ thuộc kiến trúc. Một số dịch vụ có thể phục hồi song song nếu không phụ thuộc nhau. Cần mô hình hóa dependency graph trong service catalog và runbook, đồng thời xác định thành phần nào là nền tảng tối thiểu để phục hồi các thành phần còn lại.

## 14. Kiểm tra dữ liệu và ứng dụng sau restore

Restore hoàn tất về mặt hạ tầng chưa có nghĩa dữ liệu đúng. Cần kiểm tra ở nhiều tầng:

- **Integrity:** checksum, page validation hoặc công cụ kiểm tra native của datastore.
- **Consistency:** constraint, transaction log, referential integrity và schema.
- **Completeness:** dữ liệu trong phạm vi mong đợi có đủ không.
- **Access:** ứng dụng và người dùng có đúng quyền sau restore không.
- **Security:** encryption, key, secret và policy vẫn được áp dụng.
- **Application health:** service khởi động, kết nối dependency và vượt qua health check.
- **Business validation:** owner xác nhận các giao dịch hoặc quy trình nghiệp vụ quan trọng.
- **Reconciliation:** đối chiếu với hệ thống ngoài hoặc event source nếu có dữ liệu phát sinh trong thời gian gián đoạn.

Ví dụ, database có thể restore thành công nhưng queue đã xử lý một phần message trước thời điểm backup. Nếu không đối chiếu event offset và transaction, ứng dụng có thể xử lý trùng hoặc bỏ sót. Runbook cần chỉ rõ cách đồng bộ lại và kiểm tra duplicate.

### Xác nhận trách nhiệm

Đội nền tảng xác nhận resource và dịch vụ phụ trợ đã hoạt động ở mức kỹ thuật. Đội phát triển xác nhận ứng dụng kết nối và các test chức năng đạt. Chủ sở hữu dữ liệu xác nhận tính đầy đủ và hợp lệ của dữ liệu. Incident commander hoặc người được phân quyền quyết định cutover và đóng sự cố.

## 15. Kiểm thử restore và diễn tập phục hồi

Một backup chưa từng được restore thử là một giả định. Có thể thiếu key, thiếu quyền, backup bị hỏng, tài liệu lỗi thời hoặc quy trình thực tế lâu hơn RTO. Vì vậy, restore test phải là một phần của chính sách.

Các mức kiểm thử:

- **Backup verification:** kiểm tra job, metadata, checksum và trạng thái lưu trữ.
- **Sample restore:** phục hồi một phần dữ liệu vào môi trường thử nghiệm.
- **Full restore test:** phục hồi toàn bộ service hoặc datastore vào môi trường cô lập.
- **Application recovery test:** chạy ứng dụng trên dữ liệu đã phục hồi và kiểm tra chức năng.
- **Disaster recovery exercise:** diễn tập mất region, account hoặc failure domain.
- **Tabletop exercise:** các vai trò đi qua quyết định và quy trình trên kịch bản mà không thực hiện thao tác thật.

Lịch kiểm thử cần dựa trên mức độ quan trọng và thay đổi kiến trúc. Dịch vụ critical có thể cần diễn tập thường xuyên hơn dịch vụ có thể tái tạo. Sau mỗi lần test, cần ghi thời gian, điểm phục hồi, lỗi, RPO/RTO thực tế, người tham gia và hành động cải tiến.

Không nên chỉ thử restore trên cùng storage hoặc cùng account với bản backup nếu mục tiêu là chống mất toàn bộ failure domain. Phải kiểm tra kịch bản tách biệt tương ứng với threat model.

## 16. Bảo vệ secret, certificate và encryption key

Backup dữ liệu đã mã hóa không có ích nếu key dùng để giải mã bị mất. Ngược lại, backup key không được bảo vệ có thể làm lộ toàn bộ dữ liệu.

Cần xác định:

- Key nào mã hóa dữ liệu gốc và bản backup.
- Key management service có failure domain độc lập không.
- Quy trình backup và phục hồi key material.
- Ai được phép sử dụng key trong restore.
- Cách rotation và versioning của key.
- Cách xử lý key bị revoke hoặc compromise.
- Cơ chế dual control hoặc approval cho thao tác nhạy cảm.
- Bằng chứng audit cho việc sử dụng key.

Secret và certificate thường có vòng đời ngắn hơn dữ liệu. Có thể tái cấp certificate sau restore thay vì phục hồi private key cũ, tùy kiến trúc. Tuy nhiên, credential dùng để truy cập datastore hoặc giải mã backup phải có quy trình phục hồi được kiểm thử.

Không đưa secret vào bản manifest backup không được mã hóa hoặc log của restore job. Tài khoản restore nên có quyền tối thiểu và chỉ được cấp trong thời gian cần thiết.

## 17. Quản lý chi phí và vòng đời backup

Backup có thể chiếm dung lượng lớn, đặc biệt khi có nhiều snapshot, bản sao đa vùng và retention dài. Cần tối ưu chi phí nhưng không làm giảm mục tiêu phục hồi đã cam kết.

Các biện pháp:

- Phân loại dữ liệu để chọn tần suất và retention phù hợp.
- Dùng incremental/deduplication khi công nghệ hỗ trợ và đã kiểm thử.
- Chuyển bản sao cũ sang storage tier chi phí thấp hơn.
- Xóa bản sao hết hạn theo lifecycle policy.
- Theo dõi dữ liệu trùng hoặc snapshot không còn owner.
- Giới hạn backup cho dữ liệu ephemeral có thể tái tạo.
- Giữ artifact và cấu hình đủ lâu để hỗ trợ phiên bản còn vận hành.
- Đo chi phí theo service/team để owner hiểu tác động.

Không nên xóa backup chỉ vì dung lượng vượt ngưỡng mà chưa kiểm tra retention và legal hold. Khi thay đổi chính sách chi phí, cần đánh giá tác động tới RPO/RTO và thông báo owner. Bản backup bất biến có thể không xóa được trước thời điểm retention lock kết thúc; chi phí này cần được tính từ lúc thiết kế.

## 18. Tích hợp chính sách backup vào IDP

IDP có thể đưa backup và retention vào các hành trình tự phục vụ thay vì để mỗi nhóm tự tìm hiểu sau khi triển khai.

Một quy trình tạo dịch vụ có thể yêu cầu:

1. Chọn loại dữ liệu và phân loại nhạy cảm.
2. Chọn profile dịch vụ và mức độ quan trọng.
3. Khai báo owner dữ liệu và owner vận hành.
4. Chọn hoặc xác nhận RPO/RTO từ profile được hỗ trợ.
5. Áp dụng backup policy, retention và encryption mặc định.
6. Kiểm tra quyền truy cập bản backup và restore.
7. Đăng ký runbook và dependency vào service catalog.
8. Tạo lịch restore test và thông báo owner.
9. Hiển thị trạng thái backup freshness và restore evidence trên portal.

Template có thể tạo cấu hình backup mặc định, nhưng cần cho phép profile khác nhau theo loại dữ liệu. Không nên cho người dùng tự chọn retention tùy ý nếu lựa chọn đó vi phạm chính sách tổ chức.

Service catalog nên hiển thị tối thiểu:

- Backup policy và thời điểm backup gần nhất.
- RPO/RTO mục tiêu.
- Retention class và ngày hết hạn phù hợp.
- Owner dữ liệu và owner vận hành.
- Restore runbook và lần test gần nhất.
- Trạng thái encryption/immutability theo mức hiển thị được phép.
- Liên kết tới dashboard và quy trình yêu cầu restore.

Thông tin trạng thái phải có nguồn và thời điểm cập nhật. Catalog không nên hiển thị “backup healthy” nếu chỉ biết job đã chạy mà chưa có bằng chứng integrity hoặc restore test theo policy.

## 19. Ví dụ: phục hồi database dùng chung sau khi xóa nhầm dữ liệu

Giả sử database service dùng chung phục vụ `orders-api`, `billing-worker` và một số ứng dụng khác. Một thao tác lỗi xóa nhầm dữ liệu trong schema `orders`. Các schema khác vẫn hoạt động.

Quy trình có thể như sau:

1. Owner `orders-api` báo sự cố và xác định khoảng thời gian dữ liệu bị xóa.
2. Incident owner đánh giá phạm vi, dừng job có thể tiếp tục ghi sai và bảo toàn log.
3. Đội database platform xác định backup gần nhất, transaction log và khả năng PITR.
4. Owner dữ liệu xác nhận điểm phục hồi mong muốn và mức mất dữ liệu chấp nhận được.
5. Đội vận hành restore database hoặc schema vào instance cô lập.
6. Kiểm tra integrity, schema, row count và dữ liệu nghiệp vụ.
7. Đối chiếu event hoặc transaction phát sinh sau điểm backup.
8. Trích xuất phần dữ liệu cần phục hồi và nhập có kiểm soát vào môi trường đích.
9. Đội ứng dụng chạy test và xác nhận các API hoạt động.
10. Owner dữ liệu phê duyệt kết quả; incident owner quyết định kết thúc.
11. Ghi lại RPO/RTO thực tế, nguyên nhân và hành động phòng ngừa.

Cách này tránh restore toàn bộ database cluster đè lên dữ liệu của những ứng dụng khác. Nếu không thể phục hồi granular, cần đánh giá tác động tới các tenant còn lại và lên kế hoạch đồng bộ dữ liệu trước khi thực hiện.

## 20. Theo dõi hiệu quả backup và recovery

Đội nền tảng cần đo khả năng bảo vệ và phục hồi, không chỉ số lượng backup job.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Coverage | Tỷ lệ dịch vụ/data store có backup policy phù hợp | Dữ liệu quan trọng có được bảo vệ không? |
| Freshness | Tuổi của backup gần nhất so với RPO | Có điểm phục hồi đủ mới không? |
| Success | Tỷ lệ backup job hoàn tất và integrity check đạt | Bản sao có được tạo hợp lệ không? |
| Restore readiness | Tỷ lệ restore test thành công | Có thể dùng backup để phục hồi không? |
| RPO | Khoảng mất dữ liệu thực tế trong restore test/sự cố | Mục tiêu điểm phục hồi có đạt không? |
| RTO | Thời gian tới khi dịch vụ được xác nhận hoạt động | Mục tiêu thời gian phục hồi có đạt không? |
| Retention | Tỷ lệ dữ liệu được giữ/xóa đúng policy | Có tuân thủ vòng đời dữ liệu không? |
| Security | Sự kiện truy cập trái phép hoặc thay đổi backup policy | Bản sao có được bảo vệ không? |
| Cost | Chi phí backup theo service/team và dung lượng tăng | Chi phí có phù hợp với mức bảo vệ không? |
| Operational load | Số sự cố backup, restore và thao tác thủ công | Quy trình có ổn định và dễ vận hành không? |

Nên phân đoạn theo service tier, loại datastore, region và owner. Một tỷ lệ backup thành công cao toàn hệ thống có thể che giấu một database critical không có backup mới trong giới hạn RPO. Dashboard cần làm nổi bật ngoại lệ theo mức độ rủi ro.

## 21. Những sai lầm cần tránh

- **Cho rằng backup thành công đồng nghĩa restore được:** cần kiểm thử phục hồi thực tế.
- **Nhầm replication với backup:** lỗi logic hoặc xóa nhầm có thể lan sang replica.
- **Đặt RPO/RTO mà không kiểm chứng:** mục tiêu có thể vượt khả năng công nghệ và quy trình.
- **Không xác định owner dữ liệu:** không ai quyết định điểm phục hồi hoặc xác nhận dữ liệu.
- **Restore trực tiếp đè production:** có thể ghi mất dữ liệu mới hơn và làm lan rộng sự cố.
- **Không tính dependency:** ứng dụng được khởi động trước database, key hoặc network cần thiết.
- **Lưu backup cùng failure domain và quyền quản trị:** một sự cố có thể phá hủy cả dữ liệu gốc lẫn bản sao.
- **Không bảo vệ encryption key:** backup tồn tại nhưng không thể giải mã.
- **Retention quá dài hoặc quá ngắn:** tăng chi phí hoặc không đáp ứng nhu cầu phục hồi/tuân thủ.
- **Xóa dữ liệu trước khi kiểm tra legal hold:** có thể vi phạm nghĩa vụ lưu giữ.
- **Không kiểm tra tính nhất quán ứng dụng:** dữ liệu kỹ thuật được restore nhưng trạng thái nghiệp vụ sai.
- **Chỉ đo backup job success:** không biết backup có đúng scope, đủ mới và restore được hay không.
- **Không diễn tập:** runbook, quyền và dependency có thể thất bại khi sự cố thật xảy ra.

## 22. Tiêu chí của một chính sách backup, retention và recovery đáng tin cậy

Một chính sách vận hành tốt thường đáp ứng các tiêu chí sau:

- Mỗi dịch vụ phụ trợ có inventory dữ liệu, owner và dependency rõ ràng.
- Dữ liệu được phân loại theo mức độ quan trọng và yêu cầu bảo vệ.
- RPO/RTO được thống nhất, đo lường và kiểm chứng.
- Phương thức backup phù hợp với loại dữ liệu và yêu cầu nhất quán.
- Bản sao được mã hóa, tách failure domain và bảo vệ khỏi xóa trái phép.
- Retention, legal hold, quyền truy cập và quy trình purge được định nghĩa.
- Trách nhiệm giữa platform, service owner, data owner và security rõ ràng.
- Restore có quy trình, thứ tự dependency, kiểm tra dữ liệu và xác nhận nghiệp vụ.
- Backup được kiểm tra integrity và restore test định kỳ.
- Secret, certificate và encryption key có phương án phục hồi riêng.
- Service catalog hiển thị policy, trạng thái và bằng chứng phù hợp.
- Dashboard đo coverage, freshness, restore success, RPO/RTO và chi phí.

Khi backup, retention và recovery được quản lý theo trách nhiệm vận hành, các nhóm biết dữ liệu nào cần bảo vệ, ai chịu trách nhiệm và cách phục hồi khi có sự cố. Đội nền tảng cung cấp cơ chế dùng chung cùng bằng chứng kỹ thuật; đội phát triển và chủ sở hữu dữ liệu xác nhận phạm vi, tính đúng đắn và khả năng sử dụng sau restore; bộ phận bảo mật/tuân thủ bảo đảm dữ liệu được giữ và xóa theo quy định. Nhờ đó, IDP hỗ trợ vòng đời dịch vụ từ khởi tạo tới vận hành và phục hồi với trách nhiệm rõ ràng.

