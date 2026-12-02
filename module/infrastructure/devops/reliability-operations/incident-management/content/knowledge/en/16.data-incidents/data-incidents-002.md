# Đánh giá phạm vi ghi sai và bảo vệ phần dữ liệu chưa bị ảnh hưởng

Một bản phát hành mới tính sai giá đơn hàng, một tác vụ `UPDATE` thiếu điều kiện tenant hoặc một consumer xử lý lại sự kiện cũ có thể ghi đè dữ liệu vốn đang đúng. Trong những phút đầu của incident, mối nguy không chỉ là **bao nhiêu bản ghi đã bị thay đổi sai** mà còn là **đường ghi có tiếp tục hoạt động không**, **bản sai đã lan đến đâu** và **cách tránh làm hỏng những bản ghi chưa bị ảnh hưởng khi sửa chữa**. Một câu lệnh “sửa hết” được chạy quá sớm có thể biến sự cố cục bộ thành sai dữ liệu diện rộng.

Bài học thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài kết nối việc phát hiện bất thường, phân cấp mức độ nghiêm trọng, tổ chức Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm là quy trình **đo phạm vi ghi sai, dựng ranh giới vùng an toàn, bảo toàn bằng chứng và phục hồi có kiểm soát**.

> **Nguyên tắc:** Trước khi sửa một dữ liệu sai, cần xác định **đường ghi gây sai, các tập có thể bị chạm đến, nguồn sự thật để khôi phục, và các tập phải được bảo vệ khỏi mọi thao tác sửa**. “Chưa thấy sai” chưa đồng nghĩa “đã xác minh sạch”; “đã dừng writer” chưa đồng nghĩa dữ liệu đã đúng; “đã rollback code” không tự hoàn tác các ghi đã commit.

Ví dụ kỹ thuật, SQL, mã giả, mốc giờ và nhãn `SEV1–SEV4` trong bài là **minh họa đào tạo**. Không chạy lệnh sửa dữ liệu, restore, replay hoặc thay đổi quyền trên production chỉ từ ví dụ; cần tuân thủ thẩm quyền, data contract, bảo mật, backup và runbook được phê duyệt của tổ chức.

## 1. Xác định thế nào là “ghi sai”

### 1.1. Ghi sai khác mất dữ liệu, mất khả dụng và dữ liệu chậm

| Loại hậu quả | Biểu hiện | Câu hỏi để phân biệt |
|---|---|---|
| **Ghi sai (incorrect write / corruption)** | Bản ghi tồn tại nhưng giá trị, quan hệ, tenant, trạng thái hoặc phiên bản không đúng | Ghi nào vi phạm bất biến? Giá trị đúng có thể kiểm chứng từ đâu? |
| **Mất dữ liệu (loss)** | Dữ liệu lẽ ra đã được lưu bền vững không còn hoặc không thể phục hồi đầy đủ | Ghi đã được ACK/commit chưa? Có bản tốt, WAL, backup hay log replay không? |
| **Mất khả dụng** | Không đọc/ghi được trong thời hạn cần thiết | Dữ liệu còn nguyên nhưng đường truy cập không hoạt động? |
| **Dữ liệu chậm/cũ** | Consumer không thấy thay đổi mới đúng hạn | Source vẫn đúng nhưng replica, cache, index hoặc pipeline cập nhật muộn? |

Một lần ghi sai có thể đồng thời **ghi đè phiên bản đúng**, gây mất thông tin lịch sử và tiếp tục lan qua downstream. Vì vậy, phải đánh giá nhiều chiều, không ép incident vào đúng một nhãn.

### 1.2. Những hình thức ghi sai thường gặp

- **Sai giá trị:** số tiền, đơn vị, giá, số lượng, trạng thái nghiệp vụ hoặc quyền truy cập bị ghi sai.
- **Sai đối tượng/tenant:** `WHERE` thiếu tenant hoặc mapping ID nhầm khiến bản ghi của khách hàng khác bị sửa.
- **Ghi đè bằng phiên bản cũ:** event đến trễ làm trạng thái mới quay về quá khứ.
- **Ghi trùng:** retry/replay thiếu idempotency tạo hai khoản thu, hai hóa đơn hay hai bản ghi cho một hành động.
- **Ghi thiếu thành phần:** cập nhật header nhưng các dòng con hoặc outbox event không nhất quán.
- **Sai schema/đơn vị:** migration đổi cents sang đơn vị tiền mà không quy đổi chính xác.
- **Ghi vào bản sao/projection không đúng:** source vẫn đúng, search index hoặc analytics bị sai.
- **Ghi sai quyền hoặc dữ liệu nhạy cảm:** đối tượng thuộc tenant B bị đặt tenant_id A, có thể vừa là corruption vừa là sự cố bảo mật.

Đừng chỉ đếm số câu lệnh `UPDATE`: một câu lệnh có thể thay đổi nhiều hàng, một giao dịch có nhiều bảng, một event có thể fan-out đến nhiều hệ thống, và một hàng có thể bị ghi sai nhiều lần.

### 1.3. Bất biến nghiệp vụ là tiêu chuẩn đánh giá

Để xác định bản ghi sai, cần **quy tắc đúng do chủ nghiệp vụ hoặc chủ dữ liệu xác nhận**. Ví dụ:

- `order_total_cents` bằng tổng chi tiết **sau khi áp chính xác** thuế, phí, coupon và quy tắc làm tròn.
- Một `payment_intent_id` có số lần thu tiền cuối cùng phù hợp với cơ chế idempotency.
- Mỗi bản ghi có `tenant_id` đúng với tổ chức sở hữu và quyền được phép.
- Một entity chỉ chuyển trạng thái theo sơ đồ hợp lệ, kể cả sự kiện bù trừ.
- `source_version` hoặc `event_sequence` phải tuân thủ thứ tự được định nghĩa cho entity.
- Số dư và ledger entries đối chiếu theo mô hình sổ cái thực tế của hệ thống.

Không tự coi một giá trị “bất thường” là sai nếu nghiệp vụ cho phép ngoại lệ. Ví dụ số dư âm hoặc hoàn tiền có thể hợp lệ; kiểm tra cần bao gồm phiên bản quy tắc kinh doanh đang áp dụng tại thời điểm ghi.

## 2. Dựng mô hình đường ghi để tìm được ranh giới ảnh hưởng

### 2.1. Từ command tới nơi dữ liệu được sử dụng

```mermaid
flowchart LR
    U["Người dùng / batch / API client"] --> G["Gateway / Command"]
    G --> W["Writer / Service"]
    W --> DB["Transaction DB - nguồn chuẩn"]
    DB --> OUT["Outbox / CDC"]
    OUT --> BUS["Queue / Stream"]
    BUS --> CON["Consumer / ETL"]
    CON --> IDX["Search / Warehouse"]
    DB --> REPL["Read replica / Cache"]
    IDX --> USE["Dashboard / downstream"]
    REPL --> USE
    W --> EXT["Hệ thống đối tác"]
```

Một lần ghi sai có thể thuộc các tầng khác nhau:

1. **Trước commit:** command bị tính sai nhưng transaction chưa commit; chưa thể gọi là dữ liệu source đã hỏng.
2. **Đã commit ở nguồn:** dữ liệu chính bị thay đổi, có thể phải sửa theo transaction ID và nghiệp vụ.
3. **Đã tạo outbox/event:** bản sai có thể đang trong stream, DLQ, retry hoặc queue chưa xử lý.
4. **Đã nhân bản/projection:** read replica, cache, index, báo cáo có thể chứa sai lệch.
5. **Đã gây hiệu ứng bên ngoài:** email đã gửi, thanh toán đã thu, đối tác đã nhận file; rollback database không tự đảo ngược các hành động này.

Cần phân biệt **write path**, **data propagation path** và **business side effects**. Sửa giá trị trong primary mà bỏ qua downstream và đối tác có thể khiến người dùng tiếp tục thấy kết quả sai.

### 2.2. Định danh đơn vị kiểm tra

| Đơn vị | Tác dụng khi khoanh phạm vi | Sai lệch thường gặp |
|---|---|---|
| `entity_id`, `order_id`, `document_id` | Đếm bản thể nghiệp vụ riêng biệt bị ghi sai | Một entity bị sửa nhiều lần và đếm trùng |
| `transaction_id` / commit identifier | Liên hệ ghi đã commit và tập hàng đổi | Một transaction có nhiều bản ghi/bảng |
| `tenant_id` / customer ID | Kiểm tra ranh giới tổ chức, quyền và thông báo | Tenant có nhiều vùng; một khách hàng có nhiều tenant |
| `writer_version` / deploy ID / feature flag | Gắn ghi sai với một phiên bản code hoặc cấu hình | Có nhiều writer chạy song song, job cũ còn hoạt động |
| `event_id` / partition / offset | Truy nguồn fan-out, replay và duplicate | Offset không so sánh xuyên partition |
| `commit_time` / LSN / SCN | Xác định khoảng thay đổi bền vững | Đồng hồ ứng dụng có thể lệch, timestamp không đồng nghĩa thứ tự commit |
| `region` / shard / partition | Khoanh phạm vi hạ tầng và chủ sở hữu | Dữ liệu một tenant có thể trải qua nhiều shard |
| `request_id` / `trace_id` | Liên hệ request ban đầu với writer và side effects | Retry sinh nhiều request cho cùng ý định |

**Điều kiện cần:** có một cách ánh xạ từ kết quả nghiệp vụ sai về writer, transaction và hệ thống tiêu thụ. Không có cách ánh xạ thì cần báo **phạm vi ước lượng, độ tin cậy và phần chưa quan sát**, không công bố con số duy nhất mang vẻ chính xác giả.

## 3. Phân biệt các tập bị ảnh hưởng và phần dữ liệu cần bảo vệ

### 3.1. Bốn tập vận hành

| Tập | Định nghĩa | Hành động |
|---|---|---|
| **Confirmed corrupted — đã xác nhận sai** | Có chứng cứ vi phạm bất biến hoặc sai so với nguồn đúng trên tập ID xác định | Cô lập, đối soát, lập phương án sửa với phê duyệt |
| **Potentially affected — nằm trong phạm vi nguy cơ** | Đã đi qua writer/version/partition/cửa sổ nguy hiểm nhưng chưa kiểm tra từng bản ghi | Ngăn lan, ưu tiên kiểm tra; không sửa hàng loạt theo giả định |
| **Verified unaffected — đã xác minh không sai** | Kiểm tra đủ tin cậy cho phạm vi, phiên bản và bất biến đã công bố | Bảo vệ khỏi restore/replay rộng; tiếp tục giám sát nguồn ghi mới |
| **Unknown — chưa thể xác định** | Thiếu audit, commit log, mapping hoặc telemetry đáng tin | Ghi rõ không chắc chắn, giao owner và mốc thu hẹp |

Tập `verified unaffected` phải có **phạm vi và điều kiện kiểm tra**. Ví dụ “bản ghi của tenant B chưa bị writer version v17 chạm đến trong cửa sổ 09:00–09:15, theo commit audit đầy đủ” là kết luận hẹp có căn cứ; **không** tương đương “tenant B luôn an toàn trên mọi hệ thống”.

### 3.2. Không coi phần bù của tập sai là tập sạch

Giả sử có 100.000 order; đã phát hiện 200 order sai. Không thể kết luận 99.800 order còn lại “an toàn” nếu chỉ kiểm tra những order khách hàng đã báo. Phải xem:

- Tổng tập **có khả năng đi qua đường ghi nguy hiểm** là bao nhiêu?
- Các order chưa bị chạm đến có **bằng chứng loại trừ theo transaction log hoặc routing** không?
- Độ bao phủ audit, CDC, replica, shard và thời điểm có liên tục không?
- Có writer hoặc batch **khác cùng dùng logic sai** mà chưa nhận diện không?
- Có tác động **thứ cấp** từ việc một bản sai ảnh hưởng các đơn khác?

Tập chắc chắn sạch thường nhỏ hơn tập “chưa thấy lỗi”. Dùng `verified unaffected` như một tuyên bố có điều kiện, không phải tập mặc định của tất cả ID ngoài danh sách đã hỏng.

### 3.3. Hai mục tiêu cần giữ đồng thời

**Thu hẹp phạm vi nghi ngờ đủ nhanh** giúp giảm gián đoạn không cần thiết; **bảo vệ dữ liệu chưa bị sai** giúp tránh ghi đè hoặc sửa nhầm. Chỉ đạt mục tiêu thứ hai bằng cách:

- Đóng băng **các luồng ghi nguy hiểm** có điều kiện thay vì xóa/khóa toàn hệ thống nếu chưa cần thiết.
- Không restore cả database khi chỉ một tập ID cần phục hồi và có phương pháp sửa chọn lọc an toàn.
- Không replay một dải event vào consumer đang khỏe nếu chưa xác minh idempotency và ordering.
- Không dùng dữ liệu từ **bản sai làm “nguồn đúng”** cho các bản còn sạch.
- Bảo vệ snapshot/backup/log trước khi backfill hoặc remediation; không sửa trực tiếp bản chứng cứ.

## 4. Xác định thời điểm bắt đầu, kết thúc và “cửa sổ ghi sai”

### 4.1. Bốn thời điểm cần phân biệt

- `fault_introduced_at`: cấu hình/code/job nguy hiểm được đưa vào.
- `first_bad_commit_at`: commit sai đầu tiên đã xác minh.
- `last_bad_commit_at`: commit sai cuối cùng đã xác minh.
- `containment_verified_at`: thời điểm có bằng chứng đường gây ghi sai không còn tạo thêm ghi mới.

Không lấy thời điểm deployment làm first bad commit một cách mặc định: có thể feature flag chỉ bật cho một tenant sau đó, hoặc job đầu tiên chạy 30 phút sau. Không lấy thời điểm rollback làm last bad commit khi còn request in-flight, worker cũ, batch hoặc retry.

### 4.2. Xác định mốc bằng nhiều nguồn

| Nguồn | Hữu ích để biết | Giới hạn |
|---|---|---|
| Deploy log, feature flag audit | Phiên bản/config nào có hiệu lực, tenant nào được bật | Không tự chứng minh bản ghi đã commit |
| Transaction / database audit / CDC | Giao dịch và ID thực sự bị thay đổi, thứ tự commit, row before/after nếu có | Retention, quyền log, schema và độ bao phủ |
| Application trace | Endpoint, request, writer version, tenant, correlation | Có thể lấy mẫu, mất dữ liệu khi lỗi |
| Job scheduler / queue | Batch nào chạy, offset/checkpoint, retry, công việc chờ | Offset xuyên partition không có thứ tự tổng |
| Business reconciliation | Bất biến nào sai và đối tượng chịu hậu quả | Có thể chỉ phát hiện muộn, tốn thời gian |
| Backup / snapshot / WAL | Ứng viên bản tốt trước lỗi và đường phục hồi | Backup có thể đã chứa ghi sai hoặc thiếu cập nhật mới |

Cần dùng thứ tự commit hoặc transaction identity đáng tin khi đồng hồ ứng dụng lệch. Một marker log theo timestamp không chứng minh hàng được commit đúng thời điểm đó; ghi giả định và sai số cửa sổ.

### 4.3. Cửa sổ nguy cơ thường rộng hơn cửa sổ đã xác nhận

Ví dụ:

| Mốc | Thời điểm giả định | Ý nghĩa |
|---|---|---|
| Bật v17 cho một nhóm | 09:00 | Có nguy cơ từ khi writer version mới bắt đầu nhận ghi |
| Giao dịch sai đầu tiên đã thấy | 09:07 | Bằng chứng tối thiểu về ảnh hưởng |
| Cảnh báo bất biến | 09:13 | Nhóm bắt đầu điều tra |
| Dừng rollout | 09:15 | Chưa đủ chứng minh worker cũ dừng |
| Đã xác minh không còn writer v17 commit | 09:21 | Mốc containment đã được kiểm tra |

Có thể xác định **cửa sổ nghi ngờ 09:00–09:21**, trong khi **cửa sổ confirmed** theo log bắt đầu 09:07. Không làm tròn thành “incident chỉ kéo dài 6 phút từ 09:07 đến 09:13”. Nếu không kiểm tra được request đang chạy hoặc job nền, để mốc kết thúc là **chưa chắc chắn** và tiếp tục quan sát.

## 5. Đo blast radius theo không gian dữ liệu và đường ghi

### 5.1. Cần đo đủ sáu chiều

| Chiều | Cách phân tổ | Câu hỏi |
|---|---|---|
| **Writer và phiên bản** | Service, deployment, feature flag, job name, config hash | Writer nào có bug? Bao nhiêu phiên bản còn hoạt động? |
| **Thời gian** | Khoảng commit, batch run, event offsets | Từ khi nào đến khi nào và có thể có dữ liệu đến muộn? |
| **Dữ liệu** | Bảng, entity type, key range, object prefix, schema | Những bản ghi nào thực sự bị thay đổi và những trường nào sai? |
| **Địa điểm/partition** | Shard, region, replica, partition, queue | Có một nhóm không được log hoặc nhận phiên bản khác không? |
| **Khách hàng/nghiệp vụ** | Tenant, customer, product line, workflow | Bao nhiêu tổ chức và hành trình có hậu quả, có hạn nghiệp vụ nào? |
| **Downstream/side effect** | Index, cache, warehouse, notification, ledger, bên thứ ba | Bản sai đã phát tán đến đâu và có tác động không đảo ngược không? |

Phạm vi **người dùng bị tác động** có thể khác phạm vi **bản ghi sai**. Một bản ghi giá sai được dùng tính hàng nghìn hóa đơn; ngược lại 10.000 bản ghi sai trong một staging projection chưa được dùng có thể chưa tác động người dùng. Báo cáo hai phạm vi riêng.

### 5.2. Đếm khóa duy nhất và lần ghi

Cần phân biệt:

- `bad_write_operations`: số lần thao tác ghi bị nghi hoặc xác nhận sai.
- `affected_entities_unique`: số entity duy nhất từng bị ghi sai trong cửa sổ.
- `affected_fields`: trường dữ liệu bị sai, không chỉ hàng.
- `confirmed_business_outcomes`: giao dịch, thông báo, kết quả nghiệp vụ đã bị tác động.
- `potential_entities`: tập entity mà writer lỗi **có thể** đã chạm đến.
- `downstream_exposures`: số consumer hoặc đường phụ thuộc đã nhận bản sai.

Giả sử 300 thao tác sai chạm 120 order khác nhau, trong đó 20 order có 2 lần ghi và phần còn lại có các lần ghi khác. **Không lấy 300 làm 300 khách hàng hay 300 đơn riêng biệt.** Phải khử trùng theo định danh đúng và tránh cộng count distinct giữa các shard hoặc tenant khi entity có thể di chuyển.

### 5.3. “Đã ảnh hưởng tới một tenant” vẫn có thể rất nghiêm trọng

Một tenant có thể bị ghi sai bảng định giá được dùng cho toàn bộ giao dịch trong ngày, trong khi tất cả tenant khác chưa thấy sai. Severity cần dựa trên hậu quả và tính đảo ngược, không chỉ số tenant. Nếu nghi sai quyền/ghi nhầm tenant, cần phối hợp với nhóm security/privacy, phân biệt **dữ liệu sai vị trí** và **bằng chứng người ngoài thực sự đã đọc**.

### 5.4. Gắn mức độ tin cậy cho phép ước lượng

- **Cao:** có commit audit đủ độ bao phủ, ID nguồn và phép kiểm tra bất biến đối chiếu độc lập.
- **Trung bình:** có danh sách writer/tenant/time nhưng log lấy mẫu hoặc chưa xác minh một vài đường phụ thuộc.
- **Thấp:** chỉ thấy phản ánh, metric tổng hợp, mất log hoặc chưa rõ job nào thực thi.

Không sử dụng “0 bản ghi sai” khi nguồn kiểm chứng không truy cập được hoặc chỉ đo một vùng. Báo “**chưa có kết quả kiểm tra**” và chọn hành động khống chế phù hợp hậu quả.

## 6. Xác lập ranh giới bảo vệ dữ liệu chưa bị sai

### 6.1. Ranh giới logic và ranh giới vật lý

Các lớp bảo vệ minh họa:

- **Theo tenant:** chặn writer lỗi cho tenant thuộc tập nguy cơ; giữ hoạt động bình thường ở tenant đã xác minh không đi qua đường nguy hiểm, nếu routing và cô lập đáng tin.
- **Theo entity/key:** chỉ tạm dừng ghi tới những khóa/tập đối tượng bị nguy hiểm; cần tránh làm mất phụ thuộc giao dịch.
- **Theo bảng hoặc schema:** dùng quyền viết hạn chế hoặc feature flag để cô lập đường lỗi; chú ý trigger, stored procedure và batch khác.
- **Theo partition/shard:** tách writer/consumer hoặc giữ checkpoint theo khu vực, tránh replay vào partition sạch.
- **Theo phiên bản writer:** dừng rollout, vô hiệu feature flag, thu hồi quyền write của code lỗi khi được phép, nhưng không làm mất quyền của writer an toàn.
- **Theo outbound flow:** dừng publish bản sai đến search/report/đối tác; cân nhắc backlog và nghĩa vụ cập nhật.

**Ranh giới tốt** là ranh giới có thể **chứng minh được** writer nguy hiểm không vượt qua, đồng thời duy trì các luồng lành mạnh. Nếu không chứng minh được độ cô lập, cách an toàn có thể là ngừng ghi rộng hơn trong thời gian ngắn, nhưng phải do người có thẩm quyền đánh giá trade-off về availability và nghiệp vụ.

### 6.2. Ví dụ: khóa vùng nguy hiểm nhưng vẫn cho ghi sạch

Giả sử bug chỉ chạy trong worker batch `price-recalc-v17` cho tenant có feature flag `new_pricing=true`. Một phương án khả thi nếu hạ tầng hỗ trợ có thể là:

1. Dừng cấp mới công việc cho worker v17 và xác nhận **không còn phiên v17 đang ghi**, kể cả in-flight/retry.
2. Vô hiệu feature flag hoặc chuyển tenant nguy cơ về đường tính đã xác minh đúng, nhưng **không bật ghi lại trước khi kiểm chứng invariant**.
3. Giữ writer version lành mạnh phục vụ những tenant **đã chứng minh không thuộc tập nguy cơ**.
4. Chặn đường phát event dữ liệu giá sai tới downstream nếu có thể phân biệt theo version và event ID.
5. Gắn nhãn quarantine cho các order hoặc price records đang điều tra, không xóa chúng khỏi nguồn.
6. Theo dõi commit log cho các ghi mới và xác nhận đường lỗi không tái xuất hiện.

Đây là **mẫu ra quyết định**, không phải một lệnh triển khai sẵn. Nếu dữ liệu dùng chung không hỗ trợ cô lập tenant, “chỉ chặn tenant A” có thể không đủ vì event hoặc bảng nguồn vẫn ảnh hưởng tenant B.

### 6.3. Những hành động tưởng an toàn nhưng có thể làm sai thêm

| Hành động vội | Nguy cơ với phần dữ liệu chưa sai | Kiểm soát cần có |
|---|---|---|
| Restore cả database về snapshot trước incident | Ghi đè ghi hợp lệ của các tenant/khóa khác sau snapshot | PITR/restore cô lập, selective merge, đối chiếu changed IDs |
| Replay tất cả event kể từ 00:00 | Duplicate hoặc ghi đè phiên bản mới, phá partition sạch | Idempotency, ordering, scope và dry-run |
| Chạy `UPDATE` không khóa danh sách ID | Sửa cả hàng sạch hoặc cập nhật nhầm tenant | Định danh chính xác, precondition/version, review và backup |
| Rebuild mọi index bằng source đã hỏng | Phát tán bản sai sang nhiều consumer hơn | Xác minh nguồn đúng và tập sạch trước khi rebuild |
| Dùng data warehouse làm nguồn khôi phục mặc định | Warehouse có thể stale, đã biến đổi hoặc chứa lỗi | Data contract, lineage và đối chiếu với nguồn độc lập |
| Xóa DLQ/backlog để metric “xanh” | Mất bằng chứng và dữ liệu cần xử lý, che sai dữ liệu | Giữ message/offset, đánh giá replay theo kế hoạch |
| Thu hồi mọi quyền write toàn hệ thống | Làm mất availability các nghiệp vụ sạch và gây timeout/queue | Cân nhắc containment theo scope, fallback và quyền phê duyệt |

### 6.4. Không nhầm “không sửa” với “không cần theo dõi”

Phần đã xác minh sạch vẫn có nguy cơ bị ảnh hưởng nếu **writer còn sống**, downstream nhận bản sai muộn, hoặc remediation dùng nguồn sai. Cần theo dõi những bất biến trọng yếu và phiên bản writer, giữ khả năng **tái escalation** khi ranh giới containment không còn hợp lệ.

## 7. Bảo toàn chứng cứ và tạo điểm khôi phục đáng tin cậy

### 7.1. Điều cần lưu trước khi sửa

Ghi và bảo vệ, theo quyền hạn:

- Timeline deploy/feature flag/job/rollout, người thực hiện và thời điểm.
- Transaction IDs, commit markers, audit, WAL/CDC, event IDs, offsets và watermark.
- Dữ liệu **before/after** khi hệ thống có nguồn chứng cứ hợp lệ.
- Snapshot/backup ứng viên; mốc thời gian, retention và tính toàn vẹn.
- Danh sách entity đã xác nhận sai, tập có nguy cơ, tập đã được kiểm tra sạch.
- Bản đồ lineage và consumer đã nhận/đang giữ event sai.
- Cấu hình writer/permissions và các quyết định containment.
- Kết quả truy vấn đối soát, phương pháp và giới hạn lấy mẫu.

Những thứ chứa dữ liệu người dùng, giá trị tài chính hoặc bí mật cần lưu trong **kho có kiểm soát quyền**, không sao chép bản dump lên incident chat công khai.

### 7.2. Snapshot trước khi sửa không chứng minh sạch

Một snapshot tại 09:20, trong khi writer lỗi từ 09:00, có thể đã chứa dữ liệu sai. Nó vẫn hữu ích để:

- Giữ trạng thái hiện tại phục vụ điều tra và rollback phương án sửa;
- Đối chiếu sau remediation xem có vô tình làm đổi dữ liệu sạch không;
- Giữ bằng chứng về bản ghi trong cửa sổ;
- Khôi phục trạng thái trước **thao tác sửa chữa** nếu thao tác đó hỏng.

Để tìm **bản đúng**, cần kiểm tra snapshot/trạng thái **trước first bad commit**, nhưng snapshot sớm có thể thiếu ghi hợp lệ sau đó. Bởi vậy thường phải **phục hồi chọn lọc** và replay các ghi hợp lệ, thay vì đưa toàn bộ production trở về thời điểm cũ.

### 7.3. Chọn nguồn đúng theo thứ tự tin cậy

Không có một thứ tự tuyệt đối cho mọi hệ thống. Nhìn chung nên đánh giá:

1. **Business source of truth** được chủ nghiệp vụ xác nhận và chưa đi qua bug.
2. **Transaction/event log** có commit semantics, thứ tự và retention phù hợp.
3. **Backup/PITR** đã thử restore được, có mốc trước lỗi.
4. **Bản sao độc lập** hoặc nguồn đối chiếu có kiểm chứng và không cùng đường hỏng.
5. **Dữ liệu của đối tác/chứng từ** khi hợp đồng cho phép và đã đối soát.
6. **Projection/warehouse/cache** chỉ dùng khi đã xác minh transformations và freshness.

Nếu các nguồn mâu thuẫn, phải ghi **xung đột và phép kiểm chứng**, không tự chọn bản có timestamp mới nhất. Bản mới nhất có thể chính là bản đã bị writer lỗi ghi đè.

### 7.4. Kiểm soát khả năng ghi đè bằng phiên bản

Ở những hệ thống hỗ trợ, dùng **optimistic concurrency/version precondition**, transaction boundary, khóa nghiệp vụ hoặc các cơ chế tương đương để tránh ghi đè giá trị mới hợp lệ sau khi tạo bản ứng viên sửa. Một bản repair candidate sinh lúc 10:00 có thể trở nên lỗi thời nếu entity đã được thay đổi hợp lệ lúc 10:05.

Không chạy công cụ sửa với giả định “ID tồn tại là đủ”. Cần xác minh **phiên bản hiện tại có đúng là phiên bản cần sửa** và cách giải quyết conflict hợp lệ theo nghiệp vụ.

## 8. Truy vấn đọc dữ liệu để đo sai lệch và giới hạn phạm vi

Những truy vấn dưới đây là **mẫu minh họa PostgreSQL**, không phải câu lệnh đã kiểm chứng với một hệ thống thực. Chỉ dùng trên snapshot/replica phù hợp hoặc nguồn read-only được chủ hệ thống cho phép; giới hạn cửa sổ/tenant/tải và phân quyền. Tránh chạy scan lớn ở primary trong lúc incident chưa ổn định.

### 8.1. Liệt kê khóa đã được writer nguy hiểm thay đổi

Giả định bảng audit **đáng tin cậy và đầy đủ** cho phạm vi cần kiểm tra, có cột `entity_id, tenant_id, writer_version, committed_at, operation_id`:

```sql
WITH candidate_writes AS (
    SELECT
        entity_id,
        tenant_id,
        operation_id,
        committed_at
    FROM order_write_audit
    WHERE committed_at >= :suspect_start
      AND committed_at < :suspect_end
      AND writer_version = :suspect_writer_version
      AND tenant_id = :tenant_id
)
SELECT
    COUNT(*) AS write_operations,
    COUNT(DISTINCT operation_id) AS unique_operations,
    COUNT(DISTINCT entity_id) AS unique_entities,
    MIN(committed_at) AS first_observed_commit,
    MAX(committed_at) AS last_observed_commit
FROM candidate_writes;
```

Kết quả là **candidate affected set**, không phải số entity đã xác nhận sai. Một writer có thể thực hiện cả ghi đúng và ghi sai. Nếu audit bị lấy mẫu hoặc có writer không gắn version, số này có thể thiếu; không gọi là giới hạn trên chắc chắn.

### 8.2. Tìm bản ghi vi phạm bất biến trong phạm vi ứng viên

Giả định bảng `orders` có `subtotal_cents` và `line_items` chứa tổng từng dòng, không có phí/thuế/discount ngoài subtotal. Cửa sổ chỉ minh họa việc khoanh vùng:

```sql
WITH candidate_orders AS (
    SELECT DISTINCT entity_id AS order_id
    FROM order_write_audit
    WHERE committed_at >= :suspect_start
      AND committed_at < :suspect_end
      AND writer_version = :suspect_writer_version
      AND tenant_id = :tenant_id
),
line_totals AS (
    SELECT li.order_id,
           SUM(li.line_total_cents) AS computed_subtotal_cents
    FROM order_line_items AS li
    JOIN candidate_orders AS c ON c.order_id = li.order_id
    GROUP BY li.order_id
)
SELECT o.order_id,
       o.subtotal_cents,
       l.computed_subtotal_cents
FROM candidate_orders AS c
JOIN orders AS o ON o.order_id = c.order_id
LEFT JOIN line_totals AS l ON l.order_id = o.order_id
WHERE o.tenant_id = :tenant_id
  AND (
      l.order_id IS NULL
      OR o.subtotal_cents IS DISTINCT FROM l.computed_subtotal_cents
  )
ORDER BY o.order_id
LIMIT 100;
```

**Giới hạn:** Chỉ kiểm tra một bất biến giả định. Nếu có line item hợp lệ bằng 0, order không có item tạm thời, phí, discount hoặc sửa đổi đồng thời, phép kiểm tra cần được nghiệp vụ điều chỉnh. `LIMIT 100` chỉ giới hạn hàng trả về, **không đo tổng số entity sai**. Không dùng truy vấn này để tự động cập nhật dữ liệu.

### 8.3. Xác minh phần chưa bị writer nguy hiểm chạm đến

Giả định có một danh sách ID cần kiểm tra do chủ dữ liệu xác định sẵn trong tập `review_scope`; không suy ID sạch từ “chưa thấy bug”:

```sql
SELECT
    s.entity_id,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM order_write_audit AS a
            WHERE a.entity_id = s.entity_id
              AND a.writer_version = :suspect_writer_version
              AND a.committed_at >= :suspect_start
              AND a.committed_at < :suspect_end
        ) THEN 'POTENTIALLY_AFFECTED'
        ELSE 'NO_MATCH_IN_AUDIT_WINDOW'
    END AS audit_classification
FROM review_scope AS s
WHERE s.tenant_id = :tenant_id
ORDER BY s.entity_id
LIMIT 100;
```

`NO_MATCH_IN_AUDIT_WINDOW` **không tương đương `VERIFIED_UNAFFECTED`**. Muốn đạt nhãn đã xác minh sạch, phải chứng minh audit phủ đủ writer, region, time, entity mapping và cả tác động thứ cấp, sau đó kiểm tra bất biến tương ứng. Một bug có thể phát sinh từ writer khác hoặc một thao tác ghi xảy ra ngoài cửa sổ ban đầu.

### 8.4. So bản trước/sau để phát hiện sửa nhầm dữ liệu sạch

Sau khi tạo bản repair candidate trong môi trường cô lập, so ID, phiên bản và giá trị với snapshot trước khi sửa. Chỉ báo khác biệt ngoài **allowlist ID/trường được phê duyệt** là dấu hiệu cần dừng hoặc xem lại. So sánh cần chú ý dữ liệu có thay đổi hợp lệ đồng thời; không coi mọi diff là sai nếu source tiếp tục phục vụ ghi hợp lệ.

Bảng đối soát có thể ghi:

| Chỉ số | Cách hiểu |
|---|---|
| Số candidate entities | Tập có nguy cơ theo audit/route |
| Số confirmed corrupted | Tập vi phạm bất biến đã xác nhận |
| Số verified unaffected | Tập sạch theo điều kiện kiểm tra và phạm vi xác định |
| Số unknown | Tập chưa thể kết luận |
| Số entity dự kiến sửa | Đúng danh sách được phê duyệt |
| Số entity thực sự thay đổi khi repair | Phải khớp phạm vi dự kiến hoặc có giải thích |
| Số thay đổi ngoài allowlist | Phải được điều tra; không coi 0 nếu không đủ quan sát |
| Số downstream đã nhận correction | Kiểm tra theo consumer/partition, không chỉ publish thành công |

## 9. Bảo vệ dữ liệu sạch khi phục hồi và replay

### 9.1. Tại sao restore toàn bộ thường nguy hiểm trong corruption cục bộ

Giả sử bug v17 ghi sai 400 order thuộc tenant A lúc 09:00–09:20. Trong cùng thời gian, tenant B và C có 15.000 giao dịch hợp lệ. Nếu restore toàn bộ DB về 08:59:

- 400 order sai có thể quay về bản cũ, nhưng cũng có thể mất ghi hợp lệ sau đó.
- 15.000 giao dịch hợp lệ sau snapshot có nguy cơ biến mất.
- Downstream có thể đã nhận event mới từ các giao dịch đó.
- Kết nối tới đối tác có thể đã phát sinh tác động bên ngoài không thể đảo ngược bằng restore.

Do đó, **snapshot/PITR phù hợp để tạo bản ứng viên đối chiếu**; việc đưa dữ liệu về production cần thiết kế **selective repair/merge** và điều kiện chính xác. Nếu thiệt hại đã phủ rất rộng và data contract cho phép recovery toàn cục, một kế hoạch restore đầy đủ có thể hợp lý, nhưng phải cân nhắc RPO, mất ghi hợp lệ, external side effects và có phê duyệt.

### 9.2. Quy trình repair an toàn theo các cổng

| Cổng | Tiêu chí cần chứng minh | Người liên quan |
|---|---|---|
| **G0 — Containment** | Không còn writer nguy hiểm tạo ghi sai mới; đường retry/batch được kiểm soát | Technical Lead / service owner |
| **G1 — Evidence preservation** | Snapshot, commit log, danh sách candidate và điều kiện kiểm tra được lưu an toàn | Data owner / DBA |
| **G2 — Source validation** | Giá trị nguồn đúng hoặc phương pháp dựng đúng đã được nghiệp vụ kiểm chứng | Data owner / business owner |
| **G3 — Scope freeze** | Danh sách ID/trường/phiên bản cần sửa được phê duyệt; tập không sửa được bảo vệ | IC / data owner |
| **G4 — Dry-run và diff** | Thử trên bản tách biệt; thay đổi ngoài allowlist được kiểm tra | DBA / data engineer |
| **G5 — Controlled execution** | Thao tác có quyền, khả năng ngừng/rollback, giám sát và batch size phù hợp | Người được ủy quyền |
| **G6 — Post-repair verification** | Bất biến đúng, giao dịch nghiệp vụ đúng, downstream nhất quán, phần sạch không đổi sai | Impact lead / business owner |
| **G7 — Stability/handoff** | Writer mới, replay, TTL và backlog ổn định; phần còn lại có owner | IC / responder |

Không tự động cho `UNKNOWN` đi qua như `PASS`. Trong sự cố nguy hiểm, có thể cần hành động khống chế sớm trước khi đủ mọi cổng; nhưng **thao tác sửa dữ liệu không thể đảo ngược** phải theo quyền và phương án được phê duyệt.

### 9.3. Replay, idempotency và version ordering

Nếu lỗi đã đi vào stream, một chiến lược sửa cần phân biệt:

- **Replay lại sự kiện đúng** từ nguồn đã xác minh, không phát lại sự kiện sai như bản đúng.
- **Correction event** hoặc **compensating event** có ý nghĩa nghiệp vụ, thay vì giả vờ giao dịch ban đầu chưa xảy ra.
- **Idempotency key** để consumer không thu tiền/gửi thông báo hai lần.
- **Thứ tự theo entity** hoặc version để event cũ không ghi đè bản mới.
- **Tập consumer phải nhận correction**, bao gồm search, warehouse, cache, downstream đối tác.
- **Khoảng replay** và các partition bắt đầu/kết thúc; giữ checkpoint cũ và chứng cứ.

Một stream báo lag=0 sau khi bỏ qua message lỗi không chứng minh dữ liệu đúng. Tương tự, publish correction thành công không chứng minh mọi consumer đã áp dụng; cần **acknowledgement/đối soát downstream phù hợp**.

### 9.4. Bảo vệ ranh giới clean bằng kiểm chứng trước/sau

Để giảm nguy cơ sửa nhầm dữ liệu sạch:

1. Xây **allowlist các entity IDs, trường và phiên bản** được phép thay đổi; kiểm tra tenant.
2. Tạo **baseline snapshot/checksum/invariant** của các nhóm đã kiểm chứng sạch, trong phạm vi có thể đo và không làm quá tải.
3. Chạy dry-run, ghi **diff dự kiến** và lý do nghiệp vụ từng loại thay đổi.
4. Trong lúc thực thi, dùng precondition phiên bản hoặc cơ chế tương đương; không ghi đè cập nhật mới hợp lệ.
5. So **diff thực tế** với allowlist; nếu có thay đổi bất thường ngoài phạm vi, dừng theo runbook và điều tra.
6. Xác minh ngoài phạm vi entity: views, cache, index, event và external side effects.
7. Tiếp tục quan sát những vùng sạch để bảo đảm writer/consumer không tái gây sai.

Không công bố “toàn bộ dữ liệu không ảnh hưởng” nếu phép kiểm tra chỉ lấy mẫu vài trăm hàng. Kết luận cần nêu **khoảng tin cậy/giới hạn quan sát và tập được bảo vệ**.

## 10. Đánh giá rủi ro lan truyền, dữ liệu nhạy cảm và severity

### 10.1. Ghi sai có thể ảnh hưởng người dùng trước khi bị phát hiện

Một giá sai trong source có thể phát ra:

- Đơn hàng hoặc hóa đơn tài chính;
- Thông báo giá/khuyến mại sai gửi khách hàng;
- Kết quả tính điểm hoặc kiểm soát nghiệp vụ;
- Báo cáo đối soát/kế toán;
- Kết quả xuất khẩu dữ liệu sang đối tác;
- Quyền truy cập sai tenant.

Đo **tập entity sai** và **tập kết quả nghiệp vụ đã tiêu thụ dữ liệu sai** riêng. Một entity sai có thể được nhiều consumer đọc; chỉ số người dùng bị ảnh hưởng phải suy từ outcome thực, không từ số row update.

### 10.2. Một bản ghi sai có thể dẫn đến hậu quả lớn

Đừng định SEV chỉ theo số hàng. Cần xét:

| Tiêu chí | Câu hỏi |
|---|---|
| **Độ rộng thực** | Bao nhiêu entity, tenant, người dùng, nghiệp vụ đã xác nhận chịu hậu quả? |
| **Rủi ro tiềm năng** | Writer còn hoạt động không? Có đường fan-out hoặc batch sắp chạy không? |
| **Tính đúng đắn** | Sai tiền, quyền, trạng thái, dữ liệu trọng yếu hay thông tin phụ? |
| **Khả năng đảo ngược** | Có bản đúng tin cậy, transaction/audit, phương án bù trừ được phép không? |
| **Deadline** | Có thời điểm chốt sổ/gửi báo cáo/thanh toán sắp qua không? |
| **Bảo mật** | Dữ liệu có xuất hiện ngoài tenant/quyền, có nguy cơ lộ thông tin không? |
| **Độ chắc chắn** | Có audit đầy đủ hay nguồn đo đang thiếu/trễ? |

Một tenant duy nhất bị ghi sai cấu hình cho toàn bộ báo cáo tài chính có thể cần escalation cao hơn một tập lớn bản ghi staging chưa được dùng. Ngược lại không tự động SEV1 chỉ vì số liệu “data corruption” xuất hiện mà chưa kiểm tra hậu quả.

### 10.3. Severity khác priority hành động

- **Severity** mô tả hậu quả incident theo policy.
- **Priority** xác định thao tác phải làm sớm nhất để chặn thiệt hại: dừng writer, bảo vệ log, cô lập publish, kiểm tra failover.
- Một bug chưa gây hại diện rộng nhưng job sẽ chạy lại sau 3 phút có thể đòi **P0 dừng job** dù severity hiện tại mô tả tác động còn nhỏ.
- Khi đã chặn nguồn ghi sai nhưng còn dữ liệu hỏng, priority chuyển sang đối soát và sửa có kiểm soát; severity lịch sử không tự biến mất.

Các mã `SEV` và `P` là ví dụ; người có thẩm quyền áp chính sách và ghi rationale cùng thời điểm.

## 11. Incident Command và cách phối hợp an toàn

### 11.1. Phân vai

| Vai trò | Nhiệm vụ trong incident ghi sai |
|---|---|
| **Incident Commander** | Phân loại hậu quả, ưu tiên containment, huy động đúng chuyên gia, ra quyết định theo thẩm quyền, giữ timeline và cadence |
| **Technical Lead / Service Owner** | Chứng minh writer/config nào gây sai, cô lập đường ghi, kiểm tra in-flight, triển khai mitigation kỹ thuật an toàn |
| **Data Owner / DBA** | Xác định source of truth, audit/commit semantics, backup, phạm vi transaction, thiết kế repair/restore và kiểm chứng |
| **Impact Lead** | Đo candidate/confirmed/unknown, phân tổ theo tenant/time/version, hậu quả người dùng và downstream |
| **Business Owner / Finance khi cần** | Xác định bất biến nghiệp vụ, hạn chót, giá trị đúng, quyền phê duyệt bù trừ giao dịch |
| **Security / Privacy khi cần** | Đánh giá ghi sai tenant/quyền, bảo toàn log nhạy cảm, quy trình điều tra và thông báo |
| **Communications / Scribe** | Ghi mốc, quyết định, bản cập nhật đã xác nhận, người nhận và mốc đánh giá kế tiếp |

Với sự cố có nhiều hệ thống cùng bị ảnh hưởng, nên tách **containment workstream**, **scope/reconciliation workstream**, **repair workstream** và **communication workstream**. Tránh nhiều nhóm cùng sửa production một cách độc lập rồi khó xác định thay đổi nào có hiệu lực.

### 11.2. Quy trình quyết định

```mermaid
flowchart TD
    A["Tín hiệu ghi sai hoặc vi phạm bất biến"] --> B["Xác nhận nguồn, ID, tenant và cửa sổ"]
    B --> C["Ghi confirmed / potential / unknown"]
    C --> D{"Writer nguy hiểm còn có thể ghi?"}
    D -->|"Có hoặc chưa rõ"| E["IC yêu cầu khống chế an toàn và bảo toàn chứng cứ"]
    D -->|"Đã kiểm chứng dừng"| F["Dựng ranh giới và tập sạch có căn cứ"]
    E --> F
    F --> G{"Có bản đúng và phạm vi repair được phê duyệt?"}
    G -->|"Chưa"| H["Bổ sung nguồn đối chiếu, snapshot, audit và owner"]
    H --> G
    G -->|"Có"| I["Dry-run selective repair và diff ngoài allowlist"]
    I --> J{"Đủ điều kiện an toàn?"}
    J -->|"Không"| H
    J -->|"Có"| K["Thực thi có kiểm soát, theo dõi và rollback plan"]
    K --> L["Xác minh dữ liệu sai đã sửa và phần sạch không bị đổi"]
    L --> M["Đối soát downstream, user journeys, ổn định và truyền thông"]
    M --> N{"Còn ghi sai mới, data risk hoặc tác động tồn dư?"}
    N -->|"Có"| B
    N -->|"Không / xử lý theo policy"| O["IC quyết định monitoring/resolved, postmortem"]
```

Trong trường hợp cần ngăn tổn hại ngay, containment có thể bắt đầu **song song** với thu thập phạm vi, miễn đúng quyền và biện pháp đã được đánh giá an toàn. Không chờ hoàn tất root cause rồi mới dừng một đường ghi phá hủy đang hoạt động.

### 11.3. Mẫu quyết định ngắn cho IC

> **09:23 ICT — Data incident: giữ trạng thái mitigating**
>
> **Đã xác nhận:** 172 order IDs thuộc tenant A có subtotal sai theo bất biến đã kiểm chứng trong commit audit 09:07–09:18. Các order này có 290 thao tác ghi từ writer v17.
>
> **Tập nguy cơ:** 1.100 order IDs đi qua v17 trong cửa sổ 09:00–09:21; chưa đối soát hết. Các tenant khác chưa có bằng chứng bị sửa nhưng độ bao phủ writer audit đang kiểm tra.
>
> **Containment:** Đã dừng rollout và xác nhận không còn writer v17 commit. Snapshot/audit được bảo vệ; hệ thống đối tác đang kiểm tra event sai đã nhận.
>
> **Hành động:** Data owner xác định bản đúng và xây allowlist, DBA dry-run bản repair cô lập, Impact Lead kiểm tra tenant và downstream, IC xem lại mức độ khi có kết quả.
>
> **Chưa biết:** Những order nào ngoài 172 bị sai không thuộc invariant hiện có; có tác động tiền/đối tác hay không.

Các số chỉ để minh họa. Không gọi 1.100 order “đã hỏng” nếu mới đi qua writer nguy hiểm, và không gọi tất cả order ngoài 1.100 là “đã xác minh sạch” nếu audit chưa bao phủ toàn diện.

## 12. Truyền thông khi phạm vi ghi sai chưa rõ

### 12.1. Cấu trúc thông báo

Bản tin cho stakeholder cần nêu:

1. **Hành trình/tập dữ liệu** đang chịu tác động hoặc có nguy cơ.
2. **Phần đã xác nhận sai**, kèm nguồn, cửa sổ và đơn vị đo.
3. **Phạm vi nghi ngờ/chưa kiểm tra**, tránh nhầm thành số đã hỏng.
4. **Nguồn tạo sai đã được khống chế chưa**, từ mốc nào.
5. **Phần dữ liệu sạch đang được bảo vệ bằng cách nào**, trong phạm vi nào đã xác minh.
6. **Kế hoạch phục hồi và người có quyền duyệt**.
7. **Hậu quả khách hàng/đối tác và mốc cập nhật tiếp theo**.

Ví dụ cập nhật nội bộ:

> “Từ 09:07, một nhóm đơn hàng có thể bị ghi sai tổng tiền bởi worker v17. Đã xác nhận 172 order IDs sai theo bất biến; 1.100 order IDs nằm trong tập cần kiểm tra. Writer v17 đã được dừng và commit mới từ phiên bản này không còn quan sát được trong phạm vi audit hiện tại. Chúng tôi đang bảo vệ snapshot, đối soát bản đúng và kiểm tra các hệ thống downstream trước khi sửa chọn lọc. Chưa có kết luận về phạm vi đầy đủ hoặc hậu quả thanh toán; sẽ cập nhật khi có kiểm chứng tiếp theo.”

Không nói “dữ liệu các khách hàng khác hoàn toàn an toàn” chỉ từ việc họ chưa gửi ticket; cũng không công bố danh sách tenant, bản ghi nhạy cảm hoặc số tiền cụ thể ra kênh rộng không có quyền.

### 12.2. Quy tắc thông báo khi có rủi ro bảo mật hoặc tài chính

- Nếu dữ liệu ghi sai khiến tenant A đọc được dữ liệu của tenant B, kích hoạt quy trình security/privacy theo policy.
- Nếu ghi sai dẫn tới thu tiền trùng hoặc hóa đơn sai, phối hợp chủ tài chính và nghiệp vụ trước khi bù trừ.
- Không suy ra **nghĩa vụ pháp lý hoặc thời hạn thông báo** từ giả định; người có thẩm quyền phải xác nhận.
- Thông báo bên ngoài dùng **tác động người dùng đã được xác minh** và quy trình phê duyệt riêng; không buộc người nhận hiểu mã SEV nội bộ.
- Nếu còn chưa rõ, truyền thông có thể nói “đang xác định phạm vi” và thời điểm cập nhật, thay vì chờ quá lâu để có kết luận hoàn hảo.

## 13. Bảy tình huống thường gặp

### Tình huống A — `UPDATE` thiếu điều kiện tenant

**Tín hiệu:** Sau một thao tác quản trị, nhiều hàng có `discount_rate` giống nhau trong các tenant khác nhau. Audit cho thấy statement đã commit trên bảng dùng chung.

**Phạm vi:** Xác định transaction, tập hàng trước/sau, thời điểm, tenant đã bị chạm. Không suy tất cả hàng có cùng discount là sai; có thể nhiều hàng vốn đã hợp lệ.

**Bảo vệ phần sạch:** Ngăn tiếp tục chạy script, giữ snapshot/audit, lập allowlist các `(tenant_id, entity_id, version)` cần sửa. Không restore toàn bảng về bản cũ vì tenant không liên quan có ghi hợp lệ sau đó.

**Khôi phục:** Dựng giá trị đúng theo chính sách/nguồn lịch sử, dry-run diff và kiểm tra mọi thay đổi ngoài allowlist, sau đó đối soát tính toán hóa đơn đã dùng giá sai.

### Tình huống B — Deploy chỉ sai ở canary

**Tín hiệu:** Writer v17 áp công thức thuế sai trên 2% traffic. Hệ thống sắp rollout lên 100%.

**Phạm vi:** Chia theo writer version, feature flag, vùng, tenant, cửa sổ; xác minh canary nào đã commit và có worker cũ đang chạy không.

**Bảo vệ phần sạch:** Dừng rollout và writer v17 an toàn; không hạ dữ liệu của 98% traffic khác về snapshot vì chúng tiếp tục nhận ghi hợp lệ.

**Khôi phục:** Đối soát danh sách giao dịch qua v17, sửa chọn lọc với chủ nghiệp vụ. **Priority dừng rollout** có thể cực cao dù số entity đã sai hiện tại còn nhỏ.

### Tình huống C — Replay event cũ ghi đè trạng thái mới

**Tín hiệu:** Queue lag về 0 sau replay, nhưng một số order từ `PAID` quay lại `CREATED`.

**Phạm vi:** Truy event IDs, partition, offsets, version theo entity, consumer groups và cửa sổ reprocessing. `lag=0` không chứng minh correctness.

**Bảo vệ phần sạch:** Dừng consumer áp event sai hoặc dùng version guard đã kiểm chứng; tránh replay lại tất cả partitions vì có thể làm hỏng entity chưa bị chạm.

**Khôi phục:** Phục hồi trạng thái đúng có chứng cứ, đối chiếu ledger/transaction và phát correction event có idempotency.

### Tình huống D — Restore toàn database có nguy cơ xóa ghi hợp lệ

**Tín hiệu:** Một batch xóa sai 400 product records; backup trước batch có đủ các product này. Trong lúc đó hàng nghìn đơn mới đã commit.

**Phạm vi:** Xác định đúng product IDs bị xóa và các thay đổi hợp lệ sau backup.

**Bảo vệ phần sạch:** Không phục hồi đè toàn primary khi chưa có kế hoạch. Dựng bản ứng viên từ backup riêng, chọn lọc ID, merge có precondition và xác minh quyền.

**Khôi phục:** Kiểm tra product và các đơn phụ thuộc, giá/tồn kho, downstream index; xác minh các giao dịch mới không bị mất.

### Tình huống E — Một bản sai đã lan tới đối tác

**Tín hiệu:** Order total bị tính sai trong source và đã gửi qua outbox cho đối tác thanh toán.

**Phạm vi:** Tách nguồn order sai khỏi message đã gửi, acknowledgment bên thứ ba và khoản tiền thực đã xử lý. Không gọi “đã thu sai” nếu chỉ biết message gửi.

**Bảo vệ phần sạch:** Ngăn gửi tiếp bản sai; không phát lại tất cả đơn giao dịch sạch hay chạy hoàn tiền không có chứng cứ.

**Khôi phục:** Đối soát `payment_intent_id` giữa hai hệ thống, bù trừ được chủ nghiệp vụ phê duyệt, kiểm tra tính nhất quán sau correction.

### Tình huống F — Ghi nhầm tenant có nguy cơ lộ thông tin

**Tín hiệu:** Một tài liệu của tenant B bị gán `tenant_id=A`; user tenant A có thể nhìn thấy link tài liệu.

**Phạm vi:** Xác định bản ghi, bản sao/cached URL, audit, thời gian cấu hình sai, những đường đọc ngoài quyền. Phân biệt khả năng truy cập với bằng chứng thực sự tải dữ liệu.

**Bảo vệ phần sạch:** Thu hẹp đường truy cập sai theo policy, giữ log có quyền hạn; không chạy mass rewrite tenant_id khi chưa có danh sách kiểm chứng.

**Khôi phục:** Chỉnh ownership có phê duyệt, xác minh access control, đánh giá phạm vi phơi nhiễm và thông báo qua security/privacy nếu yêu cầu.

### Tình huống G — Sửa sai một phần nhưng vô tình ghi đè entity mới

**Tín hiệu:** Kỹ sư tạo file repair vào 10:00. Lúc 10:05, người dùng cập nhật hợp lệ một order. Script ở 10:10 dùng giá trị cũ trong file để “sửa” order.

**Phạm vi:** Ngoài tập bug ban đầu còn nguy cơ **lost update** do remediation.

**Bảo vệ phần sạch:** So version hiện tại và version dự kiến, dùng optimistic concurrency/điều kiện trước ghi khi được hệ thống hỗ trợ; nếu không khớp, dừng và đưa vào hàng conflict để nghiệp vụ giải quyết.

**Khôi phục:** Chỉ áp sửa đối với phiên bản đã được chấp thuận, so diff sau sửa và đảm bảo không ghi đè cập nhật hợp lệ.

Bài học từ cả bảy tình huống: **phạm vi sửa chữa phải là tập dữ liệu được chứng minh cần sửa, chứ không phải toàn bộ những gì công cụ có thể truy cập**.

## 14. Mẫu runbook và hồ sơ phạm vi ghi sai

### 14.1. Hồ sơ incident YAML minh họa

Đây là cấu trúc để học cách ghi nhận, **không phải cấu hình production hay chính sách severity có hiệu lực**:

```yaml
incident_id: INC-BAD-WRITES-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating
severity:
  current: "Theo policy"
  provisional: true
  confidence: medium

data_scope:
  system_of_record: orders-db
  suspicious_writer: price-recalc-v17
  suspect_start: "09:00 ICT"
  first_confirmed_bad_commit: "09:07 ICT"
  containment_verified_at: "09:21 ICT"
  candidate_entities_unique: 1100
  confirmed_bad_entities_unique: 172
  verified_unaffected:
    status: partial
    evidence: "Một số tenant ngoài feature flag được đối chiếu audit"
  unknowns:
    - "Tất cả writer có gắn đúng phiên bản không?"
    - "Có các event sai đang nằm trong retry queue không?"
    - "Đối tác nào đã tiêu thụ kết quả sai?"
  affected_dimensions:
    tenants: "Đang đối chiếu"
    regions: "Đang đối chiếu"
    downstream: [search-index, analytics, payment-partner]

containment:
  writer_fenced: true
  in_flight_checked: true
  evidence_preserved: true
  clean_data_write_path: "Duy trì trong phạm vi đã xác minh an toàn"

repair:
  authorized_owner: data-owner
  approved_ids: pending
  good_source_validated: false
  dry_run_complete: false
  expected_diff_reviewed: false
  write_preconditions_defined: false
  production_execution: not_started

verification:
  no_new_bad_commits: pending
  corrected_invariants: pending
  clean_records_unchanged: pending
  downstream_reconciled: pending
  customer_outcomes_restored: pending

incident_command:
  decision_owner: incident-commander
  next_review: "Sau khi có kết quả đối soát và dry-run"
```

Các trạng thái có chủ đích khác nhau: `confirmed_bad_entities_unique` là số đã có bằng chứng, `candidate_entities_unique` là tập nguy cơ, `verified_unaffected` không được suy bằng phép trừ đơn giản. Trong hồ sơ thật, lưu timestamps có timezone, ID chứng cứ và quyền truy cập phù hợp.

### 14.2. Mã giả giúp tránh sửa ra ngoài phạm vi

```text
suspect_scope = derive_from_writer_and_commit_evidence()
confirmed_bad = validate_business_invariants(suspect_scope)
known_good = verify_unaffected_scope_with_coverage()
unknown_scope = record_missing_audit_and_lineage()

if writer_still_active_or_in_flight_unknown:
    execute_authorized_safe_containment()
    verify_no_new_bad_commits()

preserve_immutable_evidence_and_recovery_candidates()

repair_plan = build_repair_plan(
    only_confirmed_bad_entities=confirmed_bad,
    approved_business_source=True,
    allowed_columns_and_versions=True
)
dry_run = simulate_on_isolated_candidate(repair_plan)

if not dry_run.diff_within_approved_allowlist:
    stop_and_escalate()
else:
    request_authorized_execution_review()
    execute_in_controlled_batches_with_version_preconditions()
    verify_corrected_entities_and_unchanged_clean_scope()

reconcile_downstream_and_business_side_effects()
keep_incident_open_or_monitor_per_policy_until_gates_pass()
```

Đây là **mã giả quy trình**, không thể thay review nghiệp vụ, quyền phê duyệt hoặc kiểm tra transaction semantics. Phương pháp sửa phù hợp có thể là **event correction, bù trừ giao dịch hoặc rebuild projection**, không nhất thiết cập nhật trực tiếp hàng dữ liệu.

## 15. Xác minh phục hồi: sửa sai nhưng không phá phần lành

### 15.1. Tiêu chí đủ để tuyên bố đã phục hồi

| Chiều | Bằng chứng cần đạt |
|---|---|
| **Không có ghi sai mới** | Writer nguy hiểm và đường retry/batch đã được khống chế; audit theo dõi commit mới không tái hiện lỗi |
| **Phạm vi đã được giải thích** | Candidate, confirmed, unknown và verified unaffected được phân biệt; phần chưa biết có kết luận hoặc xử lý theo policy |
| **Dữ liệu sai được sửa đúng** | Tất cả entity đã xác nhận sai được đối soát theo invariant và nguồn nghiệp vụ |
| **Dữ liệu sạch không bị hỏng do sửa** | Diff ngoài allowlist được kiểm tra, version conflicts xử lý, không có thay đổi ngoài phạm vi không giải thích |
| **Downstream nhất quán** | Search, cache, warehouse, consumer và bên thứ ba được xác minh theo phạm vi ảnh hưởng |
| **Người dùng thực sự phục hồi** | Hành trình đúng và đủ mới; giao dịch tiền/đối tác xử lý đúng, không chỉ API 200 |
| **Giám sát ổn định** | Qua cửa sổ liên quan, không có sai lệch mới, backlog/TTL và worker an toàn |
| **Hậu quả tồn dư có owner** | Mọi giao dịch, nghĩa vụ hoặc phần điều tra chưa thể đóng đều có quyết định, người phụ trách và thời hạn |

Không tự động hạ severity chỉ vì đã rollback hoặc sửa một số hàng. Một bảng có giá trị đúng nhưng downstream vẫn phát bản cũ thì incident chưa được xác minh phục hồi đầy đủ.

### 15.2. Những bất định cần giữ khi bàn giao

- Không có đủ audit để loại trừ một số tenant.
- Một replica hoặc consumer chưa kết nối để đối chiếu.
- Có ghi hợp lệ đồng thời chưa thể hợp nhất vào bản khôi phục.
- Một số giao dịch bên ngoài chưa có receipt/đối soát.
- Một nhóm người dùng có thể đã sử dụng giá trị sai trước containment.
- Một đường repair có thể phải chạy lại khi dữ liệu mới tới muộn.

Những điều này không nhất thiết buộc duy trì Incident Command khẩn vô hạn. Theo policy, IC có thể chuyển monitoring hoặc lập remediation có kiểm soát, nhưng phải **nêu rõ trạng thái, phạm vi, owner và điều kiện gọi lại**, không giấu dưới nhãn “đã phục hồi”.

## 16. Hậu kiểm không đổ lỗi và diễn tập

### 16.1. Câu hỏi postmortem

- Vì sao writer được phép ghi ra ngoài ranh giới tenant, partition hoặc tập entity dự định?
- Có **kiểm thử data contract/invariant** trước khi rollout, migration hoặc batch chạy thật không?
- Vì sao audit không cho biết tập ID nào đã commit, writer version và thứ tự thay đổi?
- Điều kiện đóng writer có kiểm tra **in-flight, retry và job nền** không?
- Backup/PITR đã từng thử **restore chọn lọc** hay mới kiểm tra backup tồn tại?
- Có thể dùng ranh giới cô lập tốt hơn để giữ khả dụng cho dữ liệu sạch không?
- Tại sao remediation có thể sửa ngoài allowlist hoặc ghi đè version mới hợp lệ?
- Các consumer/downstream có hỗ trợ idempotency, version ordering và correction event không?
- Incident đã báo số bản ghi sai như thế nào khi còn thiếu dữ liệu đo?
- Các vai trò IC, data owner, security và nghiệp vụ có được mời đủ sớm và có quyền quyết định rõ không?

Postmortem tập trung vào **cơ chế hệ thống và điều kiện phối hợp**, không quy lỗi cá nhân. Đầu ra nên có owner, hạn và tiêu chí nghiệm thu: audit versioned writes, dry-run tooling, query guard, tenant isolation, restore rehearsal, lineage, invariants, correction events và cảnh báo sai dữ liệu.

### 16.2. Bốn bài tập tabletop

**Bài tập A — Câu lệnh thiếu tenant.** Một batch chạm 3.000 hàng nhưng chỉ 200 hàng vi phạm invariant. Nhóm cần nêu candidate/confirmed/unknown, cách kiểm tra đã chạm những tenant nào và cách bảo vệ phần còn đúng.

**Bài tập B — Writer đã rollback nhưng retry còn tồn.** Deployment cũ đã tắt nhưng queue còn job với version lỗi. Yêu cầu xác định mốc containment thực, cách kiểm chứng không có bad commit mới và lời gọi SME cần thiết.

**Bài tập C — Restore có nguy cơ mất dữ liệu sạch.** Snapshot trước incident có bản tốt của 50 entity sai nhưng không có 500 giao dịch hợp lệ mới. Nhóm đề xuất restore cô lập, selective merge, precondition và đối soát.

**Bài tập D — Correction lan sang đối tác.** Source đã đúng sau repair nhưng downstream có hóa đơn/notification gửi sai. Nhóm phải kiểm tra side effects, thông báo đúng quyền và không coi source data đã sạch là hoàn tất.

Chấm theo **bằng chứng ranh giới, tốc độ ngăn hại, sự bảo vệ phần sạch, khả năng đảo ngược, quyết định có thẩm quyền và xác minh kết quả nghiệp vụ**, không chỉ việc nói đúng tên một lệnh SQL.

## 17. Checklist ứng cứu ghi sai và bảo vệ dữ liệu sạch

- [ ] Đã mô tả **invariant bị vi phạm**, hành trình và kết quả nghiệp vụ có thể bị tác động.
- [ ] Đã phân biệt **ghi sai đã commit** với request lỗi, event chưa xử lý, dữ liệu thiếu ở projection và giả thuyết chưa chứng minh.
- [ ] Đã tìm **nguồn chuẩn**, commit semantics, writer version, feature flag, job và các đường ghi có thể thực thi.
- [ ] Đã xác định **cửa sổ nghi ngờ, first/last bad commit và mốc containment được xác minh**.
- [ ] Đã đo **tập entity/transaction duy nhất**, tenant, vùng, partition và các downstream consumer.
- [ ] Đã phân loại **confirmed corrupted / potentially affected / verified unaffected / unknown**, nêu độ bao phủ phép kiểm tra.
- [ ] Đã bảo toàn **audit, WAL/CDC, snapshot, ID, timeline và bản before/after** theo quyền hạn.
- [ ] Đã dừng/cô lập **writer nguy hiểm** an toàn và kiểm tra cả in-flight, retry, batch và deployment cũ.
- [ ] Đã cân nhắc **giữ đường ghi lành mạnh** cho tập đã chứng minh không thuộc rủi ro; không mở lại thiếu căn cứ.
- [ ] **Không restore toàn DB, replay toàn stream hoặc UPDATE hàng loạt** khi chưa đánh giá tác động với dữ liệu sạch và có phê duyệt.
- [ ] Nguồn dữ liệu đúng đã được kiểm chứng độc lập; không dùng bản mới nhất một cách mặc định.
- [ ] Repair có **allowlist ID/field/version, precondition, dry-run và diff ngoài phạm vi** được xem xét.
- [ ] Có kế hoạch cho **idempotency, thứ tự event, downstream, cache và hiệu ứng bên thứ ba**.
- [ ] Đã xác minh **các entity sai trở lại đúng** và **các entity sạch không bị sửa nhầm** sau remediation.
- [ ] Đã kiểm tra **hành trình người dùng, dữ liệu và backlog** thay vì chỉ health check.
- [ ] Đã ghi **severity/priority, người phê duyệt, thông tin chưa rõ và mốc đánh giá lại**.
- [ ] Đã truyền thông tách bạch **đã xác nhận sai, tập nguy cơ và tập đã xác minh sạch**.
- [ ] Có postmortem không đổ lỗi và bài diễn tập để tăng khả năng cô lập, điều tra và phục hồi an toàn.

**Ghi nhớ:** Điều khó nhất của một incident ghi sai không chỉ là tìm và sửa các giá trị đã hỏng, mà là **xác định ranh giới đủ tin cậy để không làm hỏng những giá trị vẫn đúng**. Hãy chặn đường ghi nguy hiểm, bảo toàn chứng cứ, tách confirmed/potential/unknown/verified unaffected, đối soát bản chuẩn, sửa chọn lọc có precondition và xác minh cả dữ liệu đã sửa lẫn dữ liệu không được phép thay đổi.
