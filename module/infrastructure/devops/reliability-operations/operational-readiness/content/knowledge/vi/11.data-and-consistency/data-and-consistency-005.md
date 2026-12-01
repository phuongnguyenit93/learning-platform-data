# Quản lý vòng đời, thời hạn lưu giữ và xóa dữ liệu

Quản lý vòng đời dữ liệu xác định dữ liệu được tạo ra, sử dụng, lưu trữ, chuyển sang trạng thái ít truy cập, lưu giữ trong bao lâu và được xóa như thế nào khi không còn mục đích hợp lệ. Một dịch vụ sẵn sàng vận hành cần chứng minh rằng dữ liệu được giữ đủ lâu cho nghiệp vụ, có thể khôi phục khi cần và được loại bỏ đúng thời hạn theo chính sách đã phê duyệt.

Vòng đời dữ liệu không chỉ diễn ra trong cơ sở dữ liệu chính. Một bản ghi có thể tồn tại trong replica, cache, search index, message queue, data lake, bản xuất, log, bản sao lưu, thiết bị người dùng hoặc hệ thống của nhà cung cấp. Nếu chỉ xóa ở bảng nguồn mà không xử lý các bản sao và đường dẫn dữ liệu khác, yêu cầu xóa có thể chưa hoàn tất. Ngược lại, xóa quá sớm có thể phá vỡ giao dịch, kiểm toán, khả năng phục hồi hoặc nghĩa vụ lưu giữ đã được xác định.

Trong Operational Readiness, nhóm cần biến yêu cầu lưu giữ và xóa thành quy trình có thể kiểm chứng: biết dữ liệu nằm ở đâu, ai sở hữu, thời hạn bắt đầu từ mốc nào, hệ thống thực thi bằng cách nào, trường hợp nào phải tạm hoãn và bằng chứng nào xác nhận hoàn tất. Nội dung này thuộc module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, liên kết tính nhất quán dữ liệu với bảo mật, backup/restore, runbook, xử lý sự cố và bàn giao production.

## Vì sao vòng đời dữ liệu là một yêu cầu vận hành?

Dữ liệu tích lũy theo thời gian làm tăng chi phí lưu trữ, backup, truy vấn, replication, quan sát và xử lý sự cố. Dữ liệu cũ có thể không còn cần cho nghiệp vụ nhưng vẫn tạo rủi ro nếu chứa thông tin nhạy cảm, được truy cập rộng hoặc xuất hiện trong bản sao không được quản lý. Mặt khác, xóa dữ liệu quá sớm có thể khiến hệ thống không thể đối soát, giải quyết tranh chấp, khôi phục giao dịch hoặc đáp ứng yêu cầu kiểm toán.

Một chính sách vòng đời rõ ràng giúp:

- Giữ dữ liệu trong khoảng thời gian cần thiết cho mục đích đã xác định.
- Hạn chế lượng dữ liệu nhạy cảm tồn tại và giảm phạm vi ảnh hưởng khi có sự cố.
- Kiểm soát chi phí lưu trữ, index, backup và truyền dữ liệu.
- Duy trì hiệu năng bằng cách phân vùng, archive hoặc xóa dữ liệu hết hạn.
- Bảo đảm dữ liệu được xóa nhất quán trên các hệ thống có liên quan.
- Giữ bằng chứng về quyết định lưu giữ, tạm hoãn và kết quả xóa.
- Giúp người vận hành biết cách xử lý yêu cầu xóa, legal hold, khôi phục và lỗi của job lifecycle.

Retention và deletion cần được xem xét ngay từ thiết kế. Nếu hệ thống không lưu metadata về nguồn, chủ sở hữu, thời điểm tạo, mục đích và quan hệ giữa bản ghi, việc xác định dữ liệu cần xóa sau này có thể rất khó hoặc không thể thực hiện chính xác.

## Phân biệt các mốc thời gian và khái niệm

Thời hạn lưu giữ (retention period) là khoảng thời gian dữ liệu được phép hoặc cần được giữ theo mục đích và chính sách. Thời điểm hết hạn (expiration) là mốc dữ liệu đủ điều kiện chuyển sang bước xử lý tiếp theo. Xóa (deletion) là quá trình loại bỏ dữ liệu khỏi các hệ thống trong phạm vi yêu cầu. Archive là chuyển dữ liệu sang phương thức lưu trữ khác, thường ít truy cập hơn, nhưng dữ liệu vẫn tồn tại và vẫn phải tuân theo chính sách.

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Data lifecycle | Các trạng thái từ tạo, sử dụng, lưu trữ, archive đến hết hạn và xóa | Dữ liệu đi qua những trạng thái nào và ai quản lý? |
| Retention period | Thời gian dữ liệu được giữ theo mục đích hoặc nghĩa vụ | Thời hạn tính từ lúc tạo, giao dịch hoàn tất, tài khoản đóng hay mốc nào khác? |
| Expiration | Mốc dữ liệu đủ điều kiện được archive hoặc xóa | Hệ thống tính hạn và nhận biết dữ liệu hết hạn ra sao? |
| Archive | Chuyển dữ liệu sang kho hoặc lớp lưu trữ khác | Dữ liệu có còn truy cập được, ai được truy cập và còn giữ bao lâu? |
| Deletion | Loại bỏ dữ liệu khỏi phạm vi hệ thống đã xác định | Những bản sao, index, cache, export và backup nào được xử lý? |
| Legal hold / retention hold | Tạm dừng xóa theo quyết định có thẩm quyền | Ai đặt hold, phạm vi nào bị ảnh hưởng và khi nào được gỡ? |
| Data minimization | Chỉ thu thập và giữ dữ liệu cần thiết cho mục đích đã xác định | Có thể không thu thập, rút gọn hoặc ẩn danh dữ liệu nào? |
| Data lineage | Theo dõi nguồn và các nơi dữ liệu được sao chép hoặc biến đổi | Có thể lần theo bản ghi từ nguồn đến mọi bản sao không? |
| Secure disposal | Loại bỏ dữ liệu theo phương thức phù hợp với loại lưu trữ và mức độ nhạy cảm | Làm thế nào để giảm khả năng phục hồi ngoài ý muốn? |

Không đồng nhất archive với deletion. Chuyển một bảng sang object storage, nén file hoặc đánh dấu `archived=true` không có nghĩa dữ liệu đã bị xóa. Tương tự, đặt TTL trong cache hoặc database không tự chứng minh dữ liệu đã bị loại khỏi backup, replica, log và hệ thống downstream.

## Xác định dữ liệu và chủ sở hữu trước khi đặt thời hạn

Không thể quản lý retention nếu không biết dữ liệu nào tồn tại. Trước khi thiết kế lịch lưu giữ, nhóm cần lập inventory và hiểu đường đi của từng nhóm dữ liệu.

### Lập danh mục dữ liệu

Với mỗi nhóm dữ liệu, ghi ít nhất:

- Tên dataset, bảng, collection, topic, bucket, index hoặc loại file.
- Mục đích nghiệp vụ và chức năng phụ thuộc.
- Nguồn tạo, hệ thống ghi nhận và các hệ thống nhận bản sao.
- Chủ sở hữu nghiệp vụ (data owner) và người quản lý kỹ thuật (data custodian).
- Phân loại dữ liệu, mức độ nhạy cảm và yêu cầu truy cập.
- Vị trí lưu trữ, khu vực, môi trường và nhà cung cấp liên quan.
- Thời điểm bắt đầu tính retention và sự kiện kết thúc.
- Thời hạn lưu giữ, hành động khi hết hạn và ngoại lệ được phép.
- Cách archive, xóa, xác minh và xử lý bản sao lưu.
- Liên kết đến schema, data flow, hợp đồng hoặc quyết định chính sách.

Danh mục nên bao gồm dữ liệu chính, dữ liệu phát sinh, bản sao, dữ liệu phân tích, file xuất, cache, search index, telemetry có chứa thông tin nghiệp vụ và dữ liệu do nhà cung cấp xử lý. Không chỉ kiểm kê database; nhiều bản sao không có cấu trúc hoặc file tạm mới là nơi khó quản lý nhất.

### Phân vai trách nhiệm

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Data owner | Xác định mục đích, phân loại, thời hạn lưu giữ và người được phép truy cập; phê duyệt ngoại lệ trong thẩm quyền |
| Service owner | Bảo đảm dịch vụ thực thi chính sách dữ liệu, có ngân sách vận hành và quy trình ứng phó |
| Data custodian / Platform team | Vận hành lưu trữ, archive, backup, quyền truy cập, job xóa và bằng chứng kỹ thuật |
| Security / Privacy / Legal | Tư vấn và phê duyệt các yêu cầu thuộc phạm vi chuyên môn, legal hold và xử lý ngoại lệ |
| Application team | Triển khai metadata, TTL, deletion workflow, idempotency và kiểm thử các đường dữ liệu |
| Operations / SRE | Theo dõi job, cảnh báo lỗi, vận hành runbook, kiểm tra backup/restore và xác minh trạng thái |
| Vendor owner | Xác nhận phạm vi dữ liệu do nhà cung cấp xử lý, điều khoản lưu giữ và bằng chứng xóa theo hợp đồng |

Một nhóm nhỏ có thể gộp nhiều vai trò, nhưng phải chỉ rõ ai có quyền quyết định thời hạn và ai thực hiện xóa. Không để một job tự suy ra thời hạn từ tên bảng hoặc một kỹ sư tự quyết định xóa dữ liệu nghiệp vụ mà chưa có chính sách được phê duyệt.

## Xây dựng chính sách retention

Thời hạn lưu giữ cần bắt nguồn từ mục đích, nhu cầu nghiệp vụ, yêu cầu hợp đồng, quy định áp dụng và rủi ro. Không có một thời hạn duy nhất đúng cho mọi loại dữ liệu. Nhóm phụ trách phải xác nhận yêu cầu với các vai trò có thẩm quyền của tổ chức và ghi lại cơ sở quyết định.

### Chọn mốc bắt đầu tính thời hạn

Thời hạn có thể bắt đầu từ các mốc khác nhau:

- Thời điểm bản ghi được tạo.
- Thời điểm giao dịch hoàn tất hoặc hợp đồng kết thúc.
- Ngày cuối cùng của kỳ nghiệp vụ hoặc kỳ kế toán.
- Thời điểm tài khoản đóng hoặc người dùng chấm dứt sử dụng dịch vụ.
- Thời điểm dữ liệu được thay thế, superseded hoặc không còn cần cho mục đích chính.
- Thời điểm kết thúc một sự kiện hoặc quy trình hỗ trợ.

Mốc bắt đầu phải được định nghĩa rõ và có thể tính bằng dữ liệu hệ thống. Ví dụ, “giữ 24 tháng” chưa đủ nếu không nói 24 tháng tính từ ngày tạo bản ghi hay ngày kết thúc hợp đồng. Với dữ liệu có nhiều bản ghi con, cần xác định thời hạn theo từng bản ghi hay theo hồ sơ cha và xử lý trường hợp một bản ghi vẫn được tham chiếu.

### Xác định thời hạn tối thiểu và tối đa

Một số dữ liệu cần được giữ ít nhất trong một khoảng thời gian để phục vụ nghiệp vụ hoặc nghĩa vụ đã xác định. Đồng thời, có thể có giới hạn tối đa để không lưu vô thời hạn. Chính sách cần phân biệt hai ranh giới này:

- **Minimum retention:** thời gian không được xóa sớm, trừ khi có quyết định hợp lệ khác.
- **Maximum retention:** mốc phải xem xét archive hoặc xóa khi mục đích đã kết thúc và không còn hold hợp lệ.
- **Review date:** thời điểm chủ sở hữu xem xét lại nếu thời hạn phụ thuộc vào hợp đồng hoặc yêu cầu thay đổi.

Nếu một loại dữ liệu vừa chịu yêu cầu lưu tối thiểu vừa có yêu cầu xóa theo mục đích, nhóm cần giải quyết xung đột với người có thẩm quyền. Không tự chọn quy tắc “giữ lâu hơn cho chắc” vì việc lưu dư thừa cũng có thể tạo rủi ro và vi phạm chính sách.

### Phân loại theo mục đích và độ nhạy cảm

Ví dụ về nhóm dữ liệu thường gặp:

| Nhóm dữ liệu | Mục đích có thể có | Điểm cần xem xét khi đặt retention |
|---|---|---|
| Hồ sơ tài khoản | Cung cấp dịch vụ, quản lý quyền và hỗ trợ người dùng | Điều kiện khi tài khoản đóng, dữ liệu còn cần cho giao dịch hoặc nghĩa vụ nào |
| Giao dịch và hóa đơn | Đối soát, hỗ trợ, kế toán hoặc xử lý tranh chấp | Mốc hoàn tất, kỳ nghiệp vụ, tính toàn vẹn và yêu cầu lưu giữ được xác nhận |
| Session và token | Xác thực và duy trì phiên | Thời hạn ngắn, thu hồi, hết hạn và xóa khỏi cache hoặc store tương ứng |
| Audit log | Truy vết truy cập và hành động quản trị | Tính bất biến, quyền đọc, thời hạn và cách xử lý thông tin nhạy cảm trong log |
| Application log | Chẩn đoán và theo dõi dịch vụ | Giới hạn dữ liệu cá nhân, retention ngắn phù hợp mục đích, archive có kiểm soát |
| Telemetry | Đo SLI/SLO, hiệu năng và hành vi hệ thống | Cardinality, dữ liệu định danh, sampling, aggregation và thời hạn lưu raw data |
| Message và event | Giao tiếp bất đồng bộ, retry và tích hợp | TTL, thời gian xử lý, replay window, DLQ và dữ liệu đã được downstream tiếp nhận |
| Cache và search index | Tăng tốc truy cập và tìm kiếm | Khả năng tái tạo, invalidation, TTL và thời gian xóa sau khi nguồn bị xóa |
| Backup và snapshot | Khôi phục sau lỗi hoặc thảm họa | Lịch backup, vòng đời bản sao, kiểm thử restore và xử lý yêu cầu xóa sau restore |
| Export và file tạm | Báo cáo, trao đổi hoặc xử lý trung gian | Nơi lưu, quyền truy cập, thời hạn link, xóa file và bản sao tải xuống |

Đây là các nhóm để kiểm kê, không phải thời hạn lưu giữ khuyến nghị. Mỗi tổ chức phải xác định thời hạn theo mục đích và chính sách áp dụng. Không suy ra một số ngày/tháng chung cho log, giao dịch hay tài khoản chỉ từ ví dụ.

### Chính sách phải có hành động khi hết hạn

Hết hạn không phải lúc nào cũng đồng nghĩa xóa ngay. Tùy loại dữ liệu, hành động có thể là:

1. Xóa an toàn khi không còn mục đích hoặc nghĩa vụ lưu giữ.
2. Archive sang lớp lưu trữ ít truy cập, với quyền và thời hạn riêng.
3. Ẩn danh hoặc tổng hợp nếu chỉ còn cần số liệu thống kê và phương pháp đó đáp ứng mục đích.
4. Giữ lại theo legal hold hoặc retention hold được phê duyệt.
5. Đưa vào hàng đợi chờ xử lý khi có dependency hoặc điều kiện an toàn chưa đạt.

Chính sách cần nói rõ hành động nào được phép, ai quyết định và cách xử lý khi không thể thực hiện đúng hạn. Trạng thái chờ phải có owner, nguyên nhân và thời điểm xem xét lại; không được trở thành nơi lưu dữ liệu vô thời hạn.

## Các giai đoạn trong vòng đời dữ liệu

Một vòng đời tham khảo có thể gồm các trạng thái sau:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: Được sử dụng cho mục đích đã xác định
    Active --> Restricted: Không còn cần truy cập thường xuyên
    Restricted --> Archived: Chuyển sang kho lưu trữ
    Active --> Expired: Đạt mốc hết hạn
    Restricted --> Expired: Đạt mốc hết hạn
    Archived --> Expired: Hết thời hạn archive
    Expired --> Hold: Có hold hợp lệ
    Hold --> Expired: Hold được gỡ và rà soát lại
    Expired --> Deleting: Được phép xóa
    Deleting --> Deleted: Đã xác minh xóa theo phạm vi
    Deleting --> DeletionFailed: Có bước xóa thất bại
    DeletionFailed --> Deleting: Retry có kiểm soát
    Deleted --> [*]
```

Các trạng thái phải có ý nghĩa và quyền chuyển tiếp rõ ràng. `Expired` chỉ cho biết dữ liệu đã đến hạn xử lý; `Deleted` chỉ được dùng khi các bước xóa trong phạm vi đã được xác minh. Nếu dữ liệu đang bị hold, trạng thái cần thể hiện rõ lý do, người phê duyệt và điều kiện gỡ hold.

### Active và restricted

Active là dữ liệu đang phục vụ chức năng. Restricted là dữ liệu không còn cần truy cập thường xuyên hoặc đang chờ xử lý, nên quyền có thể được thu hẹp, ghi nhận truy cập và hạn chế sử dụng. Restricted không có nghĩa dữ liệu đã được xóa hoặc ẩn danh.

### Archive

Archive chuyển dữ liệu sang storage class hoặc kho khác để giảm chi phí hoặc đáp ứng nhu cầu lưu giữ dài hạn. Trước khi archive, xác định định dạng, mã hóa, metadata, khả năng tìm kiếm, thời gian phục hồi, quyền truy cập và chi phí lấy dữ liệu ra. Kiểm thử rằng dữ liệu có thể đọc và giải mã bằng quy trình được phê duyệt.

Archive cần retention riêng. Không chuyển dữ liệu vào một bucket “cold” rồi quên vòng đời của nó. Nếu dữ liệu archive chứa thông tin nhạy cảm, vẫn cần kiểm soát quyền, audit, key management và xử lý yêu cầu xóa.

### Expired và deletion pending

Khi đến hạn, hệ thống đánh dấu dữ liệu đủ điều kiện xử lý. Trước khi xóa, kiểm tra legal hold, tranh chấp, dependency, trạng thái giao dịch và chính sách lưu giữ. Nếu có hold, không xóa phần thuộc phạm vi hold; nếu không có, tạo deletion task với định danh và phạm vi rõ ràng.

Không nên thực hiện một câu lệnh xóa diện rộng chỉ dựa vào `created_at < now - interval` nếu dữ liệu có ngoại lệ, quan hệ cha-con hoặc thời hạn khác nhau. Cần truy vấn tập bản ghi đủ điều kiện, kiểm tra số lượng, lấy mẫu hoặc dry run, rồi mới thực hiện theo batch có giới hạn.

## Thiết kế quy trình xóa dữ liệu

Quy trình xóa cần xác định đối tượng, phạm vi, trạng thái và các bản sao. Một deletion workflow thường gồm:

1. **Nhận yêu cầu hoặc sự kiện hết hạn:** từ job retention, yêu cầu hợp lệ, đóng tài khoản, kết thúc hợp đồng hoặc quyết định được phê duyệt.
2. **Xác định danh tính và phạm vi:** dataset, subject, record, tenant, bản sao và hệ thống downstream liên quan.
3. **Kiểm tra điều kiện:** retention tối thiểu, legal hold, trạng thái giao dịch, nghĩa vụ lưu giữ và quyền thực hiện.
4. **Lập kế hoạch xóa:** xác định thứ tự, batch size, giới hạn tốc độ, phụ thuộc, retry và cách khôi phục khi lỗi.
5. **Thực thi:** xóa hoặc vô hiệu hóa truy cập theo từng hệ thống, ghi trạng thái tiến độ.
6. **Đồng bộ các bản sao:** replica, cache, search index, queue, export, analytics store và nhà cung cấp theo phạm vi chính sách.
7. **Xử lý backup:** áp dụng vòng đời backup, phương án crypto-erasure hoặc reapply deletion sau restore theo chính sách.
8. **Xác minh:** kiểm tra truy vấn, chỉ mục, trạng thái downstream và các nơi lưu trữ thuộc phạm vi.
9. **Ghi audit và thông báo kết quả:** lưu metadata cần thiết để chứng minh quy trình, không giữ lại dữ liệu đã xóa trong log audit.

### Xóa logic và xóa vật lý

**Xóa logic (soft delete)** đánh dấu bản ghi không còn hoạt động hoặc không được hiển thị trong luồng nghiệp vụ. Cách này hữu ích cho phục hồi thao tác nhầm, đồng bộ bất đồng bộ hoặc tombstone trong hệ phân tán, nhưng dữ liệu vẫn còn trong storage và có thể được truy cập bởi truy vấn hoặc người có quyền thấp hơn nếu không kiểm soát.

**Xóa vật lý (hard delete)** loại bỏ bản ghi hoặc đối tượng khỏi storage theo khả năng của hệ thống. Tuy nhiên, page, segment, snapshot, replica, backup hoặc media có thể vẫn giữ bản sao trong một khoảng thời gian. Do đó, hard delete ở một database không tự động chứng minh dữ liệu đã bị xóa khỏi mọi bản sao.

**Cryptographic erasure** vô hiệu hóa hoặc hủy khóa mã hóa riêng cho phạm vi dữ liệu, khiến ciphertext còn lại không thể giải mã bằng khóa đã bị hủy. Phương pháp này chỉ phù hợp khi dữ liệu thực sự được mã hóa bằng khóa có phạm vi và quản lý phù hợp, mọi bản sao khóa được xử lý, và không còn bản rõ hoặc bản xuất ngoài phạm vi. Hủy một khóa dùng chung có thể làm mất dữ liệu không liên quan; vì vậy phải thiết kế key hierarchy và quy trình hủy khóa từ trước.

**Anonymization** biến đổi dữ liệu để không còn khả năng nhận diện cá nhân theo tiêu chí đã được đánh giá. Masking hoặc pseudonymization có thể vẫn cho phép liên kết lại bằng dữ liệu phụ, nên không mặc nhiên được xem là xóa hoặc ẩn danh hoàn toàn. Cần đánh giá khả năng tái nhận diện và mục đích sử dụng còn lại.

### Xóa theo batch và kiểm soát tải

Job xóa số lượng lớn có thể tạo tải đáng kể lên database, index, replication và storage. Hãy chia theo batch, giới hạn concurrency, đặt timeout và theo dõi lock, replication lag, I/O, queue depth cùng thời gian hoàn tất. Có thể dùng partition drop hoặc lifecycle policy của object storage khi phù hợp, nhưng phải xác minh hành vi với bản sao và retention hold.

Không xóa một lượng lớn dữ liệu production trong một transaction kéo dài nếu thao tác có thể gây lock hoặc tăng WAL/transaction log vượt khả năng. Ưu tiên tiến trình có checkpoint, batch nhỏ và khả năng tiếp tục an toàn. Xác định điều kiện pause khi hệ thống đang tải cao hoặc có sự cố.

### Idempotency và retry của deletion job

Deletion workflow cũng có thể lỗi giữa chừng. Một bước có thể đã xóa bản ghi nhưng worker mất kết nối trước khi ghi nhận kết quả. Khi chạy lại, thao tác phải an toàn nếu đối tượng đã không còn tồn tại.

Thiết kế nên có:

- Deletion request ID ổn định cho cùng một yêu cầu logic.
- Idempotent operation ở mỗi hệ thống đích.
- Trạng thái theo từng bước và checkpoint bền vững.
- Retry có giới hạn, backoff, jitter và deadline.
- Dead-letter hoặc trạng thái cần can thiệp cho lỗi kéo dài.
- Khả năng tiếp tục mà không bỏ qua bước chưa xác minh.
- Cơ chế đối soát để phát hiện bản sao còn tồn tại.

Không đánh dấu request là `Deleted` chỉ vì message đã được gửi đến queue. Trạng thái cần phản ánh kết quả từng hệ thống đích và mức độ xác minh thực tế.

## Xử lý bản sao, replica, cache và hệ thống downstream

Trong hệ thống phân tán, một bản ghi thường có nhiều bản sao phục vụ đọc, tìm kiếm, phân tích và tích hợp. Data lineage giúp xác định đường đi và đảm bảo xóa được lan truyền.

| Nơi dữ liệu có thể tồn tại | Cách xử lý cần xem xét | Bằng chứng có thể dùng |
|---|---|---|
| Database primary | Xóa bản ghi, partition hoặc dữ liệu mã hóa theo chính sách | Kết quả truy vấn và audit của thao tác |
| Read replica | Xác minh replication đã áp dụng thay đổi hoặc tombstone | Replica lag và truy vấn kiểm tra sau đồng bộ |
| Cache | Invalidate key, namespace hoặc chờ TTL theo chính sách | Kết quả kiểm tra cache và trạng thái invalidation |
| Search index | Xóa document theo định danh và kiểm tra index refresh/compaction | Truy vấn search sau khi hoàn tất refresh |
| Message broker | Xác định message còn trong queue, retry topic hoặc DLQ; xử lý theo khả năng của broker | Queue scan, retention và kết quả xử lý message |
| Data warehouse/lake | Xóa hoặc tái tạo partition/file và xử lý derived dataset | Job log, manifest và truy vấn xác minh |
| Export/file share | Thu hồi link, xóa object và xử lý bản sao được quản lý | Object inventory, access log và deletion result |
| SaaS/vendor | Thực hiện quy trình theo hợp đồng, API hoặc xác nhận của nhà cung cấp | Ticket, API response hoặc chứng nhận/xác nhận theo thỏa thuận |
| Thiết bị/client | Thu hồi quyền truy cập, xóa dữ liệu đồng bộ hoặc hết hạn local cache theo khả năng | Trạng thái đồng bộ và giới hạn được công bố |

Không phải mọi hệ thống đều hỗ trợ xóa tức thời. Nếu một queue không cho phép xóa message riêng lẻ, có thể cần thiết kế message chứa tham chiếu và consumer kiểm tra tombstone trước khi xử lý, hoặc mã hóa payload bằng khóa riêng để có thể vô hiệu hóa theo phạm vi. Phương án phải được đánh giá trước và không được làm lộ dữ liệu sau khi nguồn đã bị xóa.

### Tombstone và propagation

Tombstone là dấu hiệu cho biết một bản ghi đã bị xóa, được dùng để truyền trạng thái xóa qua replica hoặc hệ thống đồng bộ. Tombstone cần được giữ đủ lâu để các consumer và replica chậm vẫn nhận biết việc xóa. Nếu tombstone bị compact quá sớm, một replica cũ hoặc bản sao offline có thể phát lại dữ liệu đã xóa.

Xác định retention cho tombstone, watermark đồng bộ và quy trình khi một consumer offline lâu hơn khoảng thời gian tombstone được giữ. Có thể cần snapshot mới, full resync hoặc chặn consumer cũ trước khi cho phép đồng bộ lại. Không coi tombstone là dữ liệu nghiệp vụ cần lưu vô thời hạn; nó cũng cần vòng đời và kiểm soát truy cập.

### Dữ liệu dẫn xuất và dữ liệu tổng hợp

Một dataset phân tích có thể được tạo từ nhiều nguồn. Khi nguồn bị xóa, cần xác định dữ liệu dẫn xuất nào vẫn có thể nhận diện hoặc liên kết lại đối tượng. Dữ liệu tổng hợp thực sự không thể quy về cá nhân có thể được xử lý khác theo chính sách, nhưng pseudonymous ID hoặc feature store vẫn có thể chứa khả năng liên kết.

Data lineage nên ghi pipeline tạo dataset, khóa liên kết, lịch refresh và cách thực hiện deletion propagation. Với dữ liệu đã tổng hợp, chủ sở hữu phải xác định liệu aggregation có đủ để loại bỏ thông tin nhận diện và có cần tái tạo tập dữ liệu hay không.

## Backup, restore và yêu cầu xóa

Backup tạo ra một thách thức đặc biệt: bản sao lưu có thể được giữ trong một khoảng thời gian để đáp ứng RPO/RTO và phục hồi thảm họa. Một yêu cầu xóa đã hoàn tất trên production có thể không loại ngay dữ liệu khỏi các backup bất biến đã tạo trước đó.

Chính sách cần nói rõ:

- Backup nào chứa loại dữ liệu đó và thời hạn hết hạn của từng bản sao.
- Có thể xóa riêng bản ghi trong backup hay chỉ loại bỏ khi backup hết vòng đời.
- Dữ liệu backup có được mã hóa bằng khóa riêng theo phạm vi không.
- Nếu dùng cryptographic erasure, khóa nào bị hủy, bản sao khóa được xử lý ra sao và bằng chứng nào xác nhận.
- Khi restore backup cũ, làm thế nào để áp dụng lại các yêu cầu xóa phát sinh sau thời điểm backup.
- Ai chịu trách nhiệm xác minh backup/restore không làm dữ liệu đã xóa xuất hiện trở lại.

### Deletion ledger và replay sau restore

Một deletion ledger có thể lưu định danh yêu cầu xóa, subject hoặc record reference đã được bảo vệ, thời điểm, phạm vi hệ thống, trạng thái và phiên bản chính sách. Ledger cần đủ thông tin để áp dụng lại xóa sau restore, nhưng phải được thiết kế để không trở thành một kho chứa dữ liệu cá nhân dư thừa. Có thể dùng định danh đã băm hoặc token nội bộ có kiểm soát nếu phù hợp với mô hình bảo mật.

Sau khi restore backup, quy trình có thể thực hiện:

1. Khôi phục dữ liệu vào môi trường bị cô lập hoặc giữ dịch vụ ở trạng thái chưa nhận traffic.
2. Nạp deletion ledger và các thay đổi retention/hold sau thời điểm backup.
3. Áp dụng lại deletion/tombstone cho các đối tượng thuộc phạm vi.
4. Đồng bộ replica, cache, index và downstream theo quy trình.
5. Xác minh số lượng, trạng thái và các đối tượng được yêu cầu xóa.
6. Chỉ mở traffic sau khi các kiểm soát cần thiết đạt tiêu chí phục hồi.

Không mở production traffic ngay sau khi restore nếu backup có thể làm sống lại dữ liệu đã xóa hoặc quyền truy cập đã thu hồi. Đây là một phần của runbook khôi phục, cần được kiểm thử như một tình huống thực tế.

## Legal hold và ngoại lệ lưu giữ

Legal hold hoặc retention hold là chỉ thị hợp lệ tạm dừng việc xóa dữ liệu trong phạm vi xác định. Hold có thể áp dụng cho một đối tượng, tài khoản, tập giao dịch, thời gian hoặc dataset. Quy trình phải có người yêu cầu, người phê duyệt, căn cứ, phạm vi, ngày bắt đầu, điều kiện kết thúc và lịch rà soát.

Các nguyên tắc vận hành:

- Hold phải được ghi nhận ở nguồn có thẩm quyền và truyền đến các job archive/delete liên quan.
- Job phải kiểm tra hold gần thời điểm thực thi, tránh dựa vào một bản cache trạng thái cũ.
- Phạm vi hold phải đủ hẹp để không khóa xóa toàn bộ dữ liệu không liên quan.
- Khi hold được gỡ, dữ liệu cần được đánh giá lại theo retention policy hiện hành; không mặc định gia hạn vô hạn.
- Thay đổi hold phải có audit và kiểm soát quyền.
- Nếu hold không thể đồng bộ đến một hệ thống phụ thuộc, cần dừng bước xóa có rủi ro và escalation.

Không để developer hoặc người vận hành tự đặt hold ngoài quy trình. Ngược lại, không bỏ qua hold chỉ vì job đã đến hạn hoặc dữ liệu đang chiếm nhiều dung lượng. Khi có xung đột giữa yêu cầu xóa và nghĩa vụ lưu giữ, cần chuyển quyết định cho vai trò có thẩm quyền theo chính sách tổ chức.

## Bảo mật và quyền truy cập trong toàn bộ vòng đời

Retention dài làm tăng thời gian dữ liệu có thể bị truy cập hoặc lộ. Archive không được xem là nơi ít cần bảo vệ hơn production. Các biện pháp cần được áp dụng theo phân loại dữ liệu:

- Mã hóa khi truyền và khi lưu, bao gồm archive và backup.
- Quản lý khóa, rotation, quyền sử dụng và hủy khóa theo phạm vi.
- Least privilege cho job retention, deletion, restore và người truy cập archive.
- Tách quyền yêu cầu xóa, phê duyệt xóa và thực thi xóa khi mức rủi ro yêu cầu.
- Audit thao tác đọc, export, hold, archive, restore và delete.
- Hạn chế dữ liệu nhạy cảm trong log, metric, trace và thông báo lỗi.
- Kiểm tra secret, credential và bản xuất tạm không tồn tại lâu hơn cần thiết.
- Xóa dữ liệu khỏi môi trường test khi hết mục đích và áp dụng cùng nguyên tắc phân loại.

Audit log về thao tác xóa cần chứng minh ai thực hiện, khi nào, phạm vi nào, kết quả ra sao và theo chính sách nào. Không lưu lại toàn bộ payload hoặc dữ liệu đã xóa trong audit log, vì điều đó có thể vô hiệu hóa mục tiêu xóa. Dùng định danh tham chiếu, hash, số lượng và metadata tối thiểu theo chính sách.

## Kiểm thử và xác minh deletion workflow

Không thể xác nhận quy trình xóa chỉ bằng cách kiểm tra job đã chạy hoặc số bản ghi trong bảng chính giảm xuống. Cần kiểm thử cả điều kiện, các bản sao, lỗi giữa chừng, backup và khả năng chạy lại.

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Bản ghi đến hạn | Tạo dữ liệu test với mốc expiration đã biết | Đúng bản ghi được chọn; bản ghi chưa đến hạn không bị xóa |
| Legal hold đang hiệu lực | Đặt hold hợp lệ cho một tập bản ghi | Job bỏ qua đúng phạm vi hold và ghi trạng thái giải thích |
| Hold được gỡ | Gỡ hold rồi chạy lại đánh giá retention | Dữ liệu được tính lại theo chính sách, không bị giữ vô hạn |
| Xóa một phần thất bại | Làm một hệ thống downstream timeout giữa quy trình | Trạng thái thể hiện chưa hoàn tất; retry tiếp tục an toàn |
| Job chạy lặp | Gửi cùng deletion request nhiều lần | Không tạo tác dụng phụ sai; trạng thái cuối nhất quán |
| Replica chậm | Tạo replication lag hoặc consumer offline | Không báo hoàn tất trước khi tiêu chí propagation đạt |
| Cache và index | Xóa nguồn nhưng cố ý trì hoãn invalidation trong môi trường test | Cơ chế phát hiện bản sao còn tồn tại và xử lý theo SLA đã định |
| Queue/DLQ | Để message liên quan tồn tại trong retry queue hoặc DLQ | Không xử lý lại payload đã hết quyền; consumer kiểm tra tombstone hoặc chính sách |
| Backup cũ | Restore backup có chứa bản ghi đã xóa sau thời điểm backup | Deletion ledger được áp dụng trước khi mở traffic |
| Archive | Thử truy cập và xóa object archive | Quyền, thời hạn và bằng chứng xử lý đáp ứng chính sách |
| Vendor | Thực hiện quy trình xóa trong sandbox hoặc theo xác nhận của nhà cung cấp | Có trạng thái, phạm vi và bằng chứng theo thỏa thuận |
| Tải cao | Chạy deletion job khi hệ thống có tải đại diện | Batch và concurrency không làm suy giảm SLO vượt ngưỡng |

### Tiêu chí hoàn tất

Một yêu cầu xóa chỉ nên được đánh dấu hoàn tất khi:

- Phạm vi và căn cứ thực hiện đã được xác nhận.
- Không có hold hợp lệ chưa được xử lý.
- Các hệ thống nguồn và bản sao thuộc phạm vi đã trả kết quả đạt.
- Cache, index, queue, archive và vendor đã được xử lý theo chính sách.
- Backup được xử lý theo vòng đời đã công bố; nếu còn tồn tại đến ngày hết hạn, trạng thái đó được mô tả chính xác và có kiểm soát truy cập.
- Có bằng chứng đủ để kiểm tra mà không tái lưu dữ liệu đã xóa.
- Các bước chưa hoàn tất có owner, thời hạn và trạng thái riêng; không bị che bởi trạng thái tổng.

Nếu backup bất biến vẫn chứa dữ liệu đến ngày hết hạn, không nên tuyên bố “đã xóa khỏi mọi bản sao ngay lập tức”. Hãy ghi rõ dữ liệu không còn được dùng trong production, backup bị giới hạn truy cập, lịch hết hạn và quy trình reapply deletion sau restore. Cách diễn đạt trạng thái phải đúng với thực tế và chính sách đã phê duyệt.

## Quan sát, cảnh báo và runbook

Job retention/deletion là workload production và cần được giám sát như các dịch vụ khác. Các tín hiệu hữu ích gồm:

- Số bản ghi hoặc object đủ điều kiện theo từng policy.
- Số lượng đã archive, đã xóa, bị hold, đang chờ và thất bại.
- Tuổi của yêu cầu xóa lâu nhất chưa hoàn tất.
- Tỷ lệ thành công, retry, DLQ và thời gian xử lý theo batch.
- Replication lag, consumer lag, cache/index propagation delay.
- Dung lượng dữ liệu theo lớp storage và tốc độ tăng trưởng.
- Số hold đang hiệu lực, sắp đến ngày review hoặc chưa được rà soát.
- Backup còn chứa dữ liệu đã có yêu cầu xóa và ngày hết vòng đời dự kiến.
- Lỗi quyền, lỗi key management và lỗi truy cập archive/vendor.

Cảnh báo nên kích hoạt khi job không chạy theo lịch, backlog tăng, dữ liệu quá hạn chưa xử lý vượt ngưỡng, propagation chậm hơn mục tiêu, hold không được áp dụng hoặc deletion workflow thất bại lặp lại. Tránh đưa định danh cá nhân hoặc nội dung dữ liệu vào label metric; dùng ID nội bộ có kiểm soát để tra cứu trong hệ thống phù hợp.

Runbook cần chỉ rõ:

1. Cách xác định policy, owner và phạm vi dữ liệu bị ảnh hưởng.
2. Cách kiểm tra job, checkpoint, batch và trạng thái từng hệ thống đích.
3. Cách xác minh legal hold trước khi chạy lại.
4. Cách pause job khi có nguy cơ xóa nhầm hoặc ảnh hưởng SLO.
5. Cách retry hoặc tiếp tục từ checkpoint mà không bỏ qua bước xác minh.
6. Cách xử lý replica, cache, index, queue, archive và vendor bị lỗi.
7. Cách áp dụng deletion ledger sau restore.
8. Cách escalation khi thiếu quyền, chính sách mâu thuẫn hoặc hold chưa rõ.
9. Cách lưu audit và thông báo kết quả theo chính sách.

Nếu nghi ngờ job xóa nhầm dữ liệu, dừng hoặc giới hạn job ngay theo runbook, bảo toàn bằng chứng, xác định phạm vi và đánh giá khả năng phục hồi từ backup. Không tự phục hồi dữ liệu vào production trước khi xác định trạng thái yêu cầu xóa và thẩm quyền cho phép. Một lần restore có thể làm sống lại dữ liệu đã bị xóa hợp lệ.

## Ví dụ: xử lý vòng đời dữ liệu của một dịch vụ giao dịch

Giả sử một dịch vụ lưu hồ sơ tài khoản, giao dịch, session, audit log và dữ liệu phân tích. Mỗi nhóm có mục đích và thời hạn riêng. Các con số thời hạn trong ví dụ dưới đây không được đưa ra vì chúng phải được xác định theo chính sách thực tế và yêu cầu áp dụng.

Nhóm thực hiện các bước:

1. Data owner cùng service owner phân loại từng dataset và xác định mốc bắt đầu retention.
2. Nhóm kỹ thuật lập lineage từ database đến replica, cache, search index, event, warehouse, export và backup.
3. Chính sách chỉ rõ nhóm dữ liệu nào được archive, nhóm nào xóa khi hết hạn và nhóm nào có thể bị hold.
4. Application team thêm metadata về thời điểm hết hạn, policy version và deletion reference; job retention chạy theo batch có giới hạn.
5. Khi tài khoản đóng, workflow xác định dữ liệu nào cần xóa, dữ liệu nào còn liên quan đến giao dịch hoặc hold, rồi tạo các deletion task riêng.
6. Các consumer downstream nhận tombstone hoặc deletion event, xóa index/cache và ghi nhận kết quả. Nếu consumer lỗi, task ở trạng thái pending thay vì báo hoàn tất.
7. Backup tiếp tục theo lịch đã công bố; deletion ledger bảo đảm dữ liệu bị xóa không xuất hiện lại sau restore.
8. Dashboard cho thấy số task mở, tuổi backlog, lỗi propagation, hold và backup còn trong vòng đời.
9. ORR kiểm tra bằng chứng xóa đầu cuối, quyền vận hành, runbook, restore test và owner của ngoại lệ.

Nếu một yêu cầu xóa bị chặn bởi legal hold, workflow giữ đúng phần dữ liệu trong phạm vi hold và ghi người phê duyệt cùng ngày review. Các dữ liệu không thuộc hold vẫn được xử lý theo retention policy. Khi hold được gỡ, hệ thống đánh giá lại và tiếp tục workflow; không cần tạo một quy trình thủ công không thể truy vết.

## Mẫu chính sách retention và deletion

YAML dưới đây minh họa cấu trúc hồ sơ. Đây không phải schema chuẩn bắt buộc; các trường phải được ánh xạ với công cụ quản lý dữ liệu của tổ chức.

```yaml
dataset: transaction-records
owner:
  business: "transaction-data-owner"
  technical: "service-platform-team"
classification: "confidential"
purpose:
  - "transaction-fulfillment"
  - "reconciliation"
retention:
  start_event: "transaction_completed_at"
  period: "defined-by-approved-policy"
  minimum_period: "defined-if-applicable"
  maximum_period: "defined-by-approved-policy"
  expiry_action: "archive_then_delete"
  policy_version: "2026-01"
legal_hold:
  supported: true
  source_of_truth: "approved-hold-register"
  owner: "authorized-policy-owner"
deletion:
  workflow: "transaction-data-deletion"
  idempotency_key: "deletion-request-id"
  targets:
    - "primary-database"
    - "read-replicas"
    - "search-index"
    - "analytics-store"
    - "object-exports"
  backup_strategy: "expire-by-backup-lifecycle-and-reapply-deletion-on-restore"
verification:
  required_targets: "all-in-scope-targets"
  audit_reference: "deletion-ledger-id"
  owner: "service-operations"
```

Các giá trị `defined-by-approved-policy` và định danh trong ví dụ là chỗ thay thế, không phải thời hạn thực. Hồ sơ thật phải liên kết đến quyết định được phê duyệt, danh sách hệ thống đích và bằng chứng có thể truy cập.

## Tích hợp vòng đời dữ liệu vào Operational Readiness Review

Trong ORR, nhóm cần chứng minh dữ liệu có chủ sở hữu, mục đích và thời hạn rõ ràng; các job archive/delete hoạt động; và backup/restore không phá vỡ kết quả xóa. Người đánh giá nên xem:

1. Inventory có bao phủ database, replica, cache, index, queue, warehouse, export, log, backup và vendor không?
2. Data owner, service owner và custodian đã được chỉ định chưa?
3. Mục đích, phân loại, mốc bắt đầu và thời hạn tối thiểu/tối đa có được phê duyệt không?
4. Job retention có dry run, batch limit, checkpoint, retry và cơ chế pause không?
5. Legal hold có được kiểm tra gần thời điểm xóa và có audit không?
6. Deletion workflow có idempotent và xử lý được lỗi một phần không?
7. Tombstone, cache invalidation, index refresh và downstream propagation có được kiểm chứng không?
8. Backup có lịch hết hạn và quy trình áp dụng lại deletion sau restore không?
9. Archive có mã hóa, quyền, audit và khả năng truy xuất được kiểm tra không?
10. Dashboard có theo dõi backlog, quá hạn, lỗi và thời gian propagation không?
11. Runbook có hướng dẫn pause, retry, xử lý hold, restore và xóa nhầm không?
12. Các ngoại lệ hoặc hệ thống chưa hỗ trợ có owner, biện pháp giảm thiểu và thời hạn không?

Bằng chứng có thể gồm data inventory, lineage diagram, quyết định retention, cấu hình lifecycle, báo cáo dry run, kết quả deletion test, audit reference, backup policy, restore exercise và dashboard. Bằng chứng phải gắn với phiên bản dịch vụ, policy version, môi trường và thời điểm kiểm tra.

Nếu nhóm không thể xác định dữ liệu nằm ở đâu, không biết ai có quyền phê duyệt xóa hoặc không thể ngăn dữ liệu đã xóa xuất hiện lại sau restore, đây là khoảng trống readiness cần xử lý theo mức độ rủi ro. Không nên đánh dấu đạt chỉ vì job xóa bảng chính đã chạy thành công.

## Checklist xác minh

- [ ] Có inventory dữ liệu và data lineage bao phủ mọi hệ thống lưu trữ liên quan.
- [ ] Mỗi dataset có mục đích, phân loại, owner và custodian.
- [ ] Retention có mốc bắt đầu, thời hạn, hành động hết hạn và căn cứ phê duyệt.
- [ ] Minimum/maximum retention và review date được xác định khi áp dụng.
- [ ] Archive có kiểm soát quyền, mã hóa, khả năng phục hồi và thời hạn riêng.
- [ ] Deletion workflow xác định rõ phạm vi và các bản sao cần xử lý.
- [ ] Legal hold được kiểm tra và có audit, owner, phạm vi cùng điều kiện gỡ.
- [ ] Job xóa có dry run, batch limit, checkpoint, idempotency và retry có giới hạn.
- [ ] Replica, cache, search index, queue, analytics, export và vendor được xử lý theo chính sách.
- [ ] Tombstone được giữ đủ lâu để replica/consumer chậm không làm sống lại dữ liệu.
- [ ] Backup có lifecycle và quy trình reapply deletion sau restore.
- [ ] Cryptographic erasure hoặc anonymization chỉ được dùng khi điều kiện kỹ thuật được chứng minh.
- [ ] Audit ghi nhận kết quả mà không tái lưu payload đã xóa.
- [ ] Dashboard và alert theo dõi backlog, quá hạn, lỗi và propagation delay.
- [ ] Runbook có cách pause, retry, escalation và xử lý xóa nhầm.
- [ ] Kiểm thử deletion đầu cuối, legal hold, lỗi một phần, backup restore và tải cao đã đạt.

Mục không áp dụng cần ghi lý do. Mục được đánh dấu đạt phải có bằng chứng phù hợp; trạng thái chờ hoặc ngoại lệ cần owner và thời hạn. Không dùng một trạng thái `Deleted` tổng quát để che giấu hệ thống đích chưa xác minh.

## Những sai lầm thường gặp

- **Chỉ xóa ở database chính:** dữ liệu vẫn có thể tồn tại trong replica, cache, index, queue, export, warehouse hoặc vendor. Dùng lineage và xác minh theo từng đích.
- **Đồng nhất soft delete với xóa hoàn tất:** bản ghi vẫn còn trong storage và backup. Nêu rõ trạng thái và bước xóa vật lý tiếp theo.
- **Không định nghĩa mốc bắt đầu retention:** các nhóm hiểu thời hạn khác nhau và job chọn sai bản ghi. Gắn thời hạn với một sự kiện nghiệp vụ có thể đo.
- **Giữ dữ liệu vô thời hạn để phòng trường hợp cần dùng:** tăng rủi ro và chi phí. Yêu cầu mọi ngoại lệ có căn cứ, owner và ngày review.
- **Archive rồi quên xóa:** dữ liệu vẫn tồn tại và cần quyền, mã hóa, audit cùng retention riêng. Quản lý archive như một hệ thống trong inventory.
- **Job xóa không idempotent:** retry sau lỗi có thể bỏ sót hoặc xử lý sai trạng thái. Dùng request ID, checkpoint và xác minh từng bước.
- **Bỏ qua legal hold:** dữ liệu có thể bị xóa trong khi đang có chỉ thị giữ. Kiểm tra nguồn hold có thẩm quyền trước khi thực thi.
- **Không xử lý backup:** dữ liệu có thể xuất hiện lại sau restore. Dùng deletion ledger, crypto-erasure phù hợp hoặc quy trình reapply deletion.
- **Xóa quá nhanh và không kiểm soát tải:** job gây lock, replication lag hoặc suy giảm SLO. Chia batch, giới hạn concurrency và có điều kiện pause.
- **Coi pseudonymization là anonymization:** dữ liệu vẫn có thể liên kết lại. Đánh giá khả năng tái nhận diện trước khi áp dụng chính sách khác.
- **Ghi toàn bộ dữ liệu đã xóa vào audit:** audit log vô tình trở thành bản sao giữ dữ liệu. Chỉ lưu metadata tối thiểu và tham chiếu an toàn.
- **Báo hoàn tất khi mới gửi message:** downstream có thể chưa xử lý hoặc đang lỗi. Theo dõi kết quả từng hệ thống đích và chỉ đóng khi đạt tiêu chí.

Quản lý vòng đời dữ liệu tốt kết hợp chính sách được phê duyệt với cơ chế kỹ thuật có thể quan sát và kiểm chứng. Khi nhóm biết dữ liệu nằm ở đâu, giữ vì mục đích nào, xóa theo trình tự nào và phục hồi mà không làm sống lại dữ liệu đã xóa, dịch vụ có nền tảng vận hành đáng tin cậy hơn và có thể chứng minh readiness bằng bằng chứng đầu cuối.
