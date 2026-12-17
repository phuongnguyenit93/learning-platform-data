# Thay đổi phiên bản pipeline mà vẫn quản lý được trạng thái

Một thay đổi code có thể chỉ thêm metric, nhưng cũng có thể đổi key, window, schema state hoặc cách ghi đích. Job mới có thể khởi động được từ checkpoint cũ mà vẫn tạo số liệu sai nếu ý nghĩa state đã đổi. Ngược lại, xóa checkpoint để chạy lại có thể bỏ lịch sử, nhân output hoặc làm side effect xảy ra lần nữa.

Thay phiên bản pipeline cần quản lý cả input, state, output và phạm vi công bố. Mục tiêu không chỉ là deploy thành công mà là xác định version nào đang sở hữu dữ liệu nào, nó có state phù hợp đến cutoff nào và cách quay lại khi có vấn đề. Bài này xây dựng quy trình đó cho streaming vào warehouse/lakehouse, có Spark, dbt và thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt code release, định nghĩa metric, schema/state format và checkpoint lineage.
- Đánh giá tương thích kỹ thuật cùng tương thích ngữ nghĩa của state.
- Chọn tiếp tục tại chỗ, migration có hỗ trợ, dựng lại từ raw hoặc chạy song song.
- Dùng source cutoff và dữ liệu muộn để thiết kế handover không hở phạm vi.
- Phối hợp ownership, output version và checkpoint khi cutover/rollback.
- Xây dựng evidence đủ để duyệt một kế hoạch thay phiên bản và kiểm chứng sau chuyển đổi.

Mọi tên version, số liệu và mã giả là minh họa. Bài không khẳng định một engine cụ thể luôn hỗ trợ thay graph, state migration hoặc reset theo một cú pháp chung.

## 2. Một pipeline có nhiều loại phiên bản

### 2.1. Phiên bản code không là toàn bộ hợp đồng

Một code release nhận diện artifact được triển khai. Nhưng kết quả còn phụ thuộc source scope, schema, reference data, key, window, late policy và sink protocol.

Cùng code nhưng khác cấu hình có thể tạo hai sản phẩm khác nghĩa. Hai code release khác nhau cũng có thể giữ cùng semantics đầu ra nếu chỉ thay nội bộ tương thích đã được kiểm chứng.

### 2.2. Các lớp version cần quản lý

| Lớp | Điều được nhận diện |
|---|---|
| Code artifact/release | Logic thực thi và dependency được đóng gói |
| Input contract/schema | Cách đọc dữ liệu nguồn cùng nghĩa các trường |
| Product/metric definition | Phạm vi, key, time axis, window, phép tính và chính sách dữ liệu |
| Operator graph/state schema | Cấu trúc xử lý và cách biểu diễn state phục hồi |
| Reference/rule version | Dữ kiện/quy tắc dùng cho lookup và biến đổi |
| Checkpoint lineage | Lịch sử tiến độ/state đang tiếp tục theo engine |
| Sink/output schema/protocol | Cách ghi, nhận diện operation, revision và đọc kết quả |
| Publication version | Phiên bản sản phẩm mà consumer đang sử dụng |
| Run/attempt/deployment ID | Lần chạy cụ thể, không tự là một định nghĩa dữ liệu mới |

Không cần mọi field có cùng tên trong mọi công cụ, nhưng cần giữ được quan hệ và ý nghĩa. Đổi run ID không tự tạo state mới hợp lệ; đổi checkpoint directory không tự là một migration.

### 2.3. Identity qua restart và qua rebuild

Một restart hợp lệ có thể tiếp tục cùng lineage theo giao thức engine. Một rebuild có thể cần lineage mới cùng output namespace/version riêng.

Token batch chỉ duy nhất trong một lineage có thể bị tái sử dụng sau reset. Tạo token mới cho cùng input cũng có thể làm sink áp delta lặp nếu không có cơ chế bảo vệ tương ứng.

Versioning phải nối với identity và quyền ghi, không chỉ gắn nhãn vào một file config.

## 3. State là một phần của ý nghĩa xử lý

### 3.1. Những gì có thể nằm trong state

```text
Current value/version/delete-state theo key
Sum/count/aggregate của window đang mở
Dedup identity và thời hạn giữ
Join buffer, lịch sử tham chiếu hoặc snapshot đã chọn
Session boundaries và dữ kiện cần merge
Event-time progress/timer theo cơ chế engine
Pending/quarantine metadata cần tiếp tục
Source positions và commit evidence liên quan
```

Một checkpoint chỉ có offsets trong khi các operator trên cần state sẽ không đủ để tạo lại kết quả tiếp theo.

### 3.2. Tương thích serialization chưa đủ

Code mới đọc được bytes của state cũ không có nghĩa chúng còn cùng nghĩa. Một field tên `total` có thể trước kia là gross, nay là net; một key trước kia theo customer, nay theo order.

Nếu không đổi schema bytes nhưng đổi quy tắc, engine có thể không báo lỗi. Cần đánh giá semantics, không chỉ kiểm tra job có start.

### 3.3. Tương thích output cũng cần được xét

Pipeline v2 có thể dùng state đúng nhưng ghi ảnh aggregate vào một bảng trước kia chứa delta. Consumer tiếp tục SUM sẽ sai.

Đổi window width hoặc trường thời gian mà vẫn ghi dưới cùng metric definition cũ có thể trộn hai sản phẩm. Output key/schema, revision và điều kiện công bố phải đi cùng thay đổi state.

### 3.4. State không tách rời input cutoff

State S tại một cutoff cần tương ứng source positions và rule/reference đã tạo nó. Không ghép state cũ với offset mới hơn chỉ vì sink đã thấy một vài record mới.

Với nhiều partition, cutoff có thể là vector hoặc metadata của checkpoint cut, không phải một timestamp/scalar MAX offset tự suy.

## 4. Phân loại thay đổi trước khi chọn chiến lược

| Thay đổi | Câu hỏi tương thích quan trọng |
|---|---|
| Logging/metric hoặc cấu hình tài nguyên | Engine có cho tiếp tục checkpoint theo cấu hình này, semantics có giữ không? |
| Serializer/state schema | Có cơ chế đọc/migrate chính thức và giữ nghĩa dữ liệu không? |
| Key hoặc namespace | State cũ được ánh xạ sang key mới thế nào; có va chạm/chia/tách không? |
| Window/gap/time field | Membership/timer/late state cũ còn tương ứng không? |
| Filter/logic nghiệp vụ | Phần history đã tính có phải dựng lại không? |
| Join/reference semantics | Lookup current/as-of/snapshot đổi có làm lịch sử khác không? |
| Source scope/partition mapping | Checkpoint còn thuộc đúng lịch sử và miền thứ tự không? |
| Sink/operation identity | Retry từ lineage cũ/mới có tạo duplicate hay overwrite không? |
| Engine/dependency upgrade | Khả năng checkpoint/state/connector được hỗ trợ trong cấu hình nào? |

Bảng là danh sách câu hỏi, không phải quy tắc rằng mọi thay đổi ở một hàng đều tương thích hoặc đều không tương thích. Quyết định cần khả năng công cụ và dữ kiện pipeline thực tế.

## 5. Các chiến lược thay phiên bản

### 5.1. Tiếp tục tại chỗ với state tương thích

Nếu engine hỗ trợ và đã xác minh cả kỹ thuật/ngữ nghĩa, có thể dừng/khôi phục từ checkpoint theo quy trình của nó rồi tiếp tục. Cần biết output ownership, writer cũ và phần request đang bay.

Không coi một test restart thành công là đủ cho thay đổi key/window. Những thay đổi có thể start nhưng vẫn dùng sai state.

### 5.2. Migration state được hỗ trợ

Một số trường hợp có thể dùng API/tool migration để chuyển schema/key/state theo quy tắc có thể đối soát. Phải bảo toàn phạm vi input, state bắt buộc, timer/dedup và sink semantics liên quan.

Không tự sửa file/checkpoint nội bộ nếu không có giao thức được hỗ trợ. Một phép biến đổi vài cột không tự tạo checkpoint hợp lệ của toàn graph.

### 5.3. Dựng lại state từ input/raw

Nếu còn đủ lịch sử và phụ thuộc cần thiết, một version mới có thể replay vào state/output riêng. Cần chọn phạm vi replay đủ cho mọi operator, không chỉ cho một window đang thấy trên UI.

Chi phí bao gồm đọc lại, lookup, state, sink, catch-up và kiểm chứng. Raw còn nhưng reference/rule cần cho lịch sử đã mất có thể làm replay không tái lập được kết quả yêu cầu.

### 5.4. Chạy song song version cũ và mới

Version cũ phục vụ trong khi version mới dựng state, bắt kịp và xuất output riêng để đối chiếu. Input identity có thể giữ nguyên nhưng checkpoint và namespace output phải được quản lý độc lập theo thiết kế.

Không cho cả hai tự ghi đè cùng ảnh current hoặc cùng publication pointer nếu chưa có cơ chế phối hợp. Shadow processing không nên phát lại side effect ngoài như thông báo/tác vụ nghiệp vụ chỉ vì đang thử code mới.

### 5.5. Drain theo cutoff rồi chuyển

Có thể chọn một source cutoff, để version cũ xử lý đủ phạm vi đó, chuẩn bị version mới có state cần thiết rồi chuyển ownership/công bố theo quy trình.

Dừng nhận ở cutoff không làm những event có business time cũ biến mất trong input tương lai. New version vẫn có thể cần xử lý late event ảnh hưởng window trước thời điểm cutover.

Không chia việc chỉ bằng `event_time < giờ deploy` và `event_time >= giờ deploy` nếu nguồn có out-of-order hoặc correction.

## 6. Tình huống đổi window năm phút sang mười phút

### 6.1. Hợp đồng chung và phần thay đổi

Dữ liệu sau là giả định học tập. Có một nguồn SHOP_A, một tenant và một log có positions 1–8 liên tiếp trong giao thức giả. Event là các giao dịch được chấp nhận độc lập, amount VND nguyên có tính cộng cho chỉ tiêu của bài.

Mỗi event có ID duy nhất; không có test, refund, update/delete, nhiều currency hoặc dữ liệu lỗi trong bộ chuẩn. Retry giữ identity và không tạo event logic mới.

Hai định nghĩa cùng dùng event time, key cửa hàng, SUM amount và COUNT event duy nhất. Các window cố định có biên `[start, end)`, anchor tại 10:00 theo offset +07:00.

```text
Definition V1: tumbling 5 phút theo store
Definition V2: tumbling 10 phút theo store
```

Sản phẩm đổi độ dài kỳ, không chỉ đổi tốc độ code. State window/timer và khóa đầu ra của V1 không tự là state của V2.

### 6.2. Input

Mọi timestamp là ngày 15/06/2026 theo offset +07:00:

| Position | Event ID | Store | Event time | Ingested time | Amount, VND |
|---:|---|---|---|---|---:|
| 1 | E1 | S1 | 10:01 | 10:01:02 | 100000 |
| 2 | E2 | S1 | 10:04 | 10:04:02 | 200000 |
| 3 | E3 | S2 | 10:05 | 10:05:01 | 50000 |
| 4 | E4 | S1 | 10:06 | 10:06:02 | 150000 |
| 5 | E5 | S2 | 10:09 | 10:09:01 | 70000 |
| 6 | E6 | S1 | 10:03 | 10:11:00 | 80000 |
| 7 | E7 | S1 | 10:12 | 10:12:02 | 120000 |
| 8 | E8 | S2 | 10:08 | 10:13:00 | 30000 |

E6 và E8 đến lệch thứ tự event time. Trong bộ tham chiếu, chính sách late/correction đã chọn cho phép chúng được phản ánh đúng; không dùng giờ xử lý replay để tự bỏ chúng.

Các bảng kết quả dưới là ảnh aggregate theo input prefix đã xác nhận. Chúng không tự khẳng định các window live đã FINAL; finality còn theo event-time progress và chính sách công cụ.

### 6.3. Hai source cutoff

```text
Cutoff C: đã bao phủ positions 1–6, next = 7
Cutoff D: đã bao phủ positions 1–8, next = 9
```

Cutoff là phạm vi input, không phải event-time cutoff. C đã có E6 event time 10:03 dù nó tới lúc 10:11; sau C vẫn có E8 ảnh hưởng kỳ trước 10:10.
## 7. Kết quả tham chiếu ở cùng cutoff

### 7.1. Tại cutoff C

V1 năm phút:

| Store | Window V1 | Count | Amount, VND |
|---|---|---:|---:|
| S1 | [10:00, 10:05) | 3 | 380000 |
| S1 | [10:05, 10:10) | 1 | 150000 |
| S2 | [10:05, 10:10) | 2 | 120000 |

V2 mười phút:

| Store | Window V2 | Count | Amount, VND |
|---|---|---:|---:|
| S1 | [10:00, 10:10) | 4 | 530000 |
| S2 | [10:00, 10:10) | 2 | 120000 |

Tổng trên các kỳ không chồng của mỗi definition là 650000 VND, count sáu. Nhưng số dòng và giá trị mỗi window khác nhau vì định nghĩa sản phẩm đổi.

S1 của V2 có `100000 + 200000 + 150000 + 80000 = 530000`. Nếu bỏ E6 vì event time cũ hoặc vì nó tới sau giờ dự kiến, số này sẽ thiếu 80000.

### 7.2. Tại cutoff D

Sau E7 và E8, V2 có:

| Store | Window V2 | Count | Amount, VND |
|---|---|---:|---:|
| S1 | [10:00, 10:10) | 4 | 530000 |
| S2 | [10:00, 10:10) | 3 | 150000 |
| S1 | [10:10, 10:20) | 1 | 120000 |

Tổng là 800000 VND, count tám. E8 ở position 8 nhưng event time 10:08 sửa window đầu của S2, từ 120000/count 2 lên 150000/count 3.

V1 tương ứng có S1 380000 ở kỳ 10:00–10:05, S1 150000 và S2 150000 ở kỳ 10:05–10:10, cùng S1 120000 ở kỳ 10:10–10:15.

Một cutoff mới không chỉ thêm window mới. Dữ liệu đến muộn có thể sửa window trước mốc event time đang hiển thị.

### 7.3. So sánh đúng nghĩa giữa V1 và V2

Không yêu cầu từng dòng V1 bằng từng dòng V2. Với SUM/COUNT và lưới căn chỉnh của bộ này, có thể cộng hai kỳ V1 liền nhau theo store để đối chiếu một kỳ V2, khi cùng input prefix và cùng chính sách nhận event.

Ở C: S1 `380000 + 150000 = 530000`; S2 có 120000. Ở D: S2 thành 150000. Đây là oracle theo định nghĩa, không phải bằng chứng mọi phép aggregate đều có thể migrate bằng cộng scalar.

Với distinct, quantile, session hoặc join state, cần dữ kiện/thuật toán phù hợp. Trung bình cũng cần SUM/COUNT tương ứng, không tự lấy trung bình các trung bình.

## 8. Vì sao không đổi width rồi dùng nguyên checkpoint cũ

### 8.1. State có key và timer theo definition cũ

V1 giữ aggregate theo store và window năm phút. V2 cần nhóm mười phút; start/end, timer/finality và cách quản lý late event có thể khác.

Đổi một tham số mà vẫn đọc state V1 như V2 có thể làm các nhóm cũ mang nhãn mới sai, bỏ đóng góp hoặc cộng lặp. Việc engine chấp nhận cấu hình không tự chứng minh migration đúng.

### 8.2. Scalar output không chứa mọi state cần

Ngay khi đã có SUM/COUNT, pipeline còn có thể giữ dedup IDs, phần pending, timestamp progress và sink commit metadata. Những phần đó cần được xử lý cùng khi tiếp tục.

Nếu một window V1 đã bị dọn state theo chính sách ở một hệ thống thực, state còn lại cũng có thể thiếu phần cần cho V2. Bộ dữ liệu không giả định state nào đã bị dọn; đây là điều phải kiểm tra trong kế hoạch thật.

### 8.3. Migration có thể khả thi nhưng phải có điều kiện

Nếu engine có hỗ trợ chuyển state, các nhóm V1 còn đủ, aggregate merge được, anchor/key/filter/late semantics tương thích và metadata khác được bảo toàn, có thể thiết kế migration.

Nhưng cần một mapping có thể kiểm chứng và quy trình checkpoint hợp lệ. Không suy “hai số cộng được” thành “toàn bộ checkpoint chỉ cần đổi window_end”.

### 8.4. Ví dụ chọn rebuild để tách rõ ranh giới

Trong tình huống học tập này, chọn dựng V2 từ raw vào checkpoint/output riêng. V1 tiếp tục phục vụ; V2 được đối chiếu tại các cutoff trước khi chuyển publication.

Đây là lựa chọn của ví dụ để quản lý sự thay đổi definition. Không khẳng định rebuild luôn rẻ nhất hoặc mọi thay đổi phải chạy hai version.

## 9. Kế hoạch dựng V2 trong namespace riêng

### 9.1. Bước chuẩn bị hợp đồng

Ghi rõ V2 dùng window mười phút, cùng event time/key/amount unit/dedup semantics và chính sách phản ánh late event của bộ. Output key có definition version:

```text
(definition_version, tenant/scope, store, window_start, window_end)
```

Checkpoint của V2 thuộc lineage mới được engine quản lý. V1/V2 có nơi ghi riêng hoặc namespace phân biệt đủ để không ghi đè cùng ảnh aggregate.

Không dùng một bảng append gồm cả V1/V2 rồi để consumer SUM mọi dòng như các kỳ không chồng cùng nghĩa.

### 9.2. Chọn phạm vi replay đủ

V2 phải có input cần để dựng các window và state tại cutoff. Trong bộ này, replay positions 1–6 để đạt C. Bắt đầu ngay ở next 7 với state rỗng sẽ thiếu toàn bộ đóng góp trước đó của V2.

Một cách khác chỉ hợp lệ nếu đã có state V2 bootstrap tương đương được tạo và nạp theo hỗ trợ engine. Offset mới không tự thay state thiếu.

Trong hệ thống thật, lookback phải xét mọi operator: window, dedup, join, session, reference history và late/correction. Không lấy riêng width mười phút làm thời hạn replay mặc định cho toàn graph.

### 9.3. Giữ nguyên event identity và quản lý dedup theo mục đích

Replay vào V2 giữ event ID/event time nguồn. Nhưng V2 được phép tạo kết quả của definition mới; không dùng một ledger “event đã xử lý ở V1” để skip toàn bộ input V2.

Output/operation identity phải phân biệt definition/lineage theo hợp đồng. Ngược lại, một side effect nghiệp vụ ngoài như gửi thông báo có thể cần tính duy nhất xuyên version; không được gửi lại chỉ vì output metric đang rebuild.

Phạm vi idempotency của metric recompute khác phạm vi side effect. Cần nêu riêng thay vì thêm version vào mọi ID một cách máy móc.

### 9.4. Đối chiếu tại cùng input prefix

Tạo evidence của V1/V2 tại C bằng cơ chế snapshot/cutoff được hỗ trợ hoặc chạy tham chiếu trên raw prefix có giới hạn. Không so output V1 đã tới D với V2 mới tới C rồi coi chênh S2 là lỗi thuật toán.

Kiểm tra membership, event count, sum theo store/window và source scope. Với bộ này, kỳ V2 S1 phải là 530000/count 4, S2 120000/count 2 tại C.

Nếu production không lưu được snapshot output tại C, cần thiết kế cách giữ evidence hoặc oracle tương ứng. Chụp từng bảng tùy thời điểm không tự tạo một lát cắt nhất quán.

### 9.5. Bắt kịp phần sau cutoff thử nghiệm

Trong lúc dựng V2, V1 có thể tiếp tục chạy. V2 cần tiếp nhận phần mới từ tiến độ phù hợp và bắt kịp một cutoff kiểm chứng mới, ví dụ D.

E8 cho thấy phải tiếp tục nhận event theo source position và cho phép cập nhật window cũ theo chính sách. Một bộ lọc chỉ nhận event time từ 10:10 sau cutover sẽ bỏ E8 và làm S2 thiếu 30000.

Dự báo catch-up bằng năng lực hoàn tất lớn hơn tải mới, đồng thời kiểm tra broker/raw/sink headroom. Hai version dùng checkpoint riêng nhưng vẫn có thể cạnh tranh tài nguyên chung.

## 10. Chuyển phiên bản đang phục vụ

### 10.1. Điều kiện trước cutover

Một version mới cần có evidence phù hợp:

- Checkpoint/state hợp lệ tại cutoff được chọn.
- Input coverage và pending được giải thích theo hợp đồng.
- Output commit/revision đạt cùng phạm vi và dữ liệu khớp oracle.
- Late event/correction/replay cùng sink idempotency đã được xem xét.
- Năng lực live và headroom khi hai version chạy còn phù hợp.
- Consumer/downstream hiểu definition/schema mới.
- Đường rollback hoặc roll-forward có dữ kiện và giới hạn rõ.

Trong bộ này, có thể chọn D làm cutoff handover sau khi V2 đã có ba nhóm và tổng 800000/count 8 như bảng tham chiếu. Đó không tự là cờ FINAL cho mọi window.

### 10.2. Publication pointer hoặc manifest phiên bản

Một thiết kế có thể để consumer đọc theo một publication pointer/manifest chỉ tới definition/output version đã được xác nhận. Việc thay pointer cần cơ chế cập nhật/đọc phù hợp để không trộn các phần khác version ngoài dự kiến.

Cần chỉ rõ định nghĩa V2 là window mười phút, cutoff/revision hiện tại và trạng thái dữ liệu. Không đổi nhãn V1 thành V2 trong khi consumer vẫn đọc bảng năm phút cũ.

Một alias được đổi thành công cũng chưa tự chứng minh mọi downstream cache/model đã chuyển. Theo dõi propagation và phạm vi công bố cần thiết cho sản phẩm.

### 10.3. Ownership khi hai version còn chạy

Writer của V1 chỉ được ghi phạm vi V1; V2 ghi V2; publication được một coordinator/owner hợp lệ quản lý theo thiết kế. Request/callback của lần chạy cũ không được tự giành lại publication mới.

Nếu phải ghi chung một đích, cần version/revision/conditional write hoặc giao thức tương ứng. Chỉ có hai tên job khác nhau không ngăn stale writer ghi đè.

Khi dừng V1, xử lý in-flight, checkpoint và ownership theo engine/sink. Đừng coi process đã gửi lệnh stop là mọi hiệu ứng ngoài đã ngừng.

### 10.4. Input sau cutover thuộc version đang xử lý theo source scope

V2 tiếp tục từ checkpoint/cutoff đúng, ví dụ sau D là next 9 trong giao thức giả. Các event tương lai có business time cũ vẫn được xử lý theo late/correction policy của V2.

Không dùng event-time boundary của màn hình làm điểm tách quyền xử lý input, trừ khi hợp đồng thật chứng minh cách tách đó đủ và đã giữ state lịch sử cần.

## 11. Rollback không chỉ là deploy lại artifact cũ

### 11.1. Những câu hỏi phải trả lời

```text
Version cũ còn checkpoint/state có thể phục hồi không?
Nó đã theo kịp input mới tới đâu hoặc cần replay phạm vi nào?
Source/raw và reference/rule cần thiết còn đủ không?
Output V1 có được giữ đúng và đủ cutoff hiện cần không?
Code cũ có đọc được state đã migrate hay phải dùng lineage cũ riêng?
Side effect nào đã xảy ra ở V2 và không thể tự đảo bằng đổi pointer?
```

Nếu đã migrate state phá tương thích, artifact cũ có thể không dùng được state mới. Không suy rollback deployment đồng nghĩa rollback dữ liệu/state.

### 11.2. Giữ V1 còn khả năng bắt kịp

Một lựa chọn là V1 tiếp tục cập nhật output riêng trong một khoảng rollback đã định. Khi cần trở lại definition V1, phải kiểm tra V1 đủ cutoff/freshness chứ không chỉ còn process.

Nếu V1 đã dừng, có thể cần khôi phục checkpoint V1 và catch-up từ raw/source còn đủ. Trong bộ dữ liệu, V1 cần phản ánh E7/E8 sau C để đạt D; output cũ tại C không thay được snapshot V1 ở D.

### 11.3. Khi không có đường rollback an toàn

Có thể cần roll-forward bằng bản sửa phù hợp với state hiện tại, hoặc rebuild một version từ dữ liệu còn đủ. Quyết định phải dựa trên compatibility, thời gian phục hồi và tác động dữ liệu.

Đổi publication về một output stale không tự là rollback đạt yêu cầu. Nếu tạm dùng dữ liệu cũ theo một quyết định sản phẩm, phải phản ánh freshness/scope đúng.

### 11.4. Side effect ngoài không bị hoàn tác bởi publication

Email, API hoặc tác động nghiệp vụ đã được V2 gửi không tự biến mất khi alias trỏ lại V1. Shadow/canary phải kiểm soát những hiệu ứng đó từ trước.

Nếu cần hành động bù, đó là một workflow có identity và thẩm quyền riêng, không phải xóa checkpoint rồi replay ngược.

## 12. Chạy canary và so sánh mà không chia hỏng state

### 12.1. Chọn scope có thể sở hữu độc lập

Canary theo tenant/key scope có thể phù hợp nếu mọi event cần cho state của scope được xử lý đầy đủ ở version đó. Chọn ngẫu nhiên từng message có thể tách một vòng đời, session hoặc chuỗi delta ra hai version.

Nếu aggregate/join phụ thuộc nhiều key/nguồn, phải xét miền state thật, không chỉ một field dễ lọc. Cần cơ chế hợp nhất/công bố phù hợp nếu sản phẩm lấy dữ liệu từ nhiều scope version.

### 12.2. Tách chênh do cutoff với chênh do semantics

So cùng input prefix và cùng reference/rule tương ứng trước khi kết luận. Nếu định nghĩa đổi như V1/V2 của bài, dùng phép đối chiếu đã nêu thay vì yêu cầu dòng bằng nhau.

Giữ reason cho những chênh lệch chủ đích và điều kiện được chấp nhận. Không gắn một ngưỡng sai số tùy ý để che event thiếu hoặc state không đúng.

### 12.3. Shadow có output riêng nhưng vẫn có tải thật

Replay, lookup và ghi shadow có thể dùng chung broker, raw, reference API và sink. Rate/concurrency budget cần bảo vệ version đang phục vụ.

Nếu throttling làm shadow không bao giờ bắt kịp, cần điều chỉnh kế hoạch hoặc năng lực; không báo sẵn sàng chỉ vì nó đang RUNNING.
## 13. Quản lý checkpoint, backup và evidence

### 13.1. Không coi checkpoint là dữ liệu tạm có thể xóa để thử

Checkpoint giữ quan hệ input/state/progress và có thể gắn với operation token ở sink. Xóa nó có thể làm batch ID bắt đầu lại, nguồn được đọc từ phạm vi khác hoặc state dedup/window mất.

Nếu cần lineage mới, ghi rõ cách bootstrap, replay và tách output. Nếu cần tiếp tục lineage cũ, giữ compatibility và procedure engine. Hai lựa chọn không được trộn tùy bước.

### 13.2. Backup phải có phạm vi khôi phục

Một backup state cần biết source cutoff, code/schema/state format, rule/reference và output evidence liên quan. Chỉ có một thư mục copy không tự chứng minh nó được tạo ở checkpoint hoàn tất hoặc đọc được sau upgrade.

Restore backup cũ có thể cần source/raw trước hiện tại và ledger/sink version phù hợp. Tính retention theo đường rollback/rebuild được cam kết, không chỉ theo trạng thái live hiện tại.

### 13.3. Không ghép state V1 với offset V2

Giả sử V2 đã tới D còn V1 state mới tới C. Chọn next 9 của V2 nhưng dùng state V1 tại C sẽ bỏ E7/E8 và còn dùng definition năm phút khác nghĩa.

Ngay với cùng definition, ghép offset mới với state cũ cũng có thể làm aggregate, dedup hoặc join sai. Cần một checkpoint hợp lệ hoặc bootstrap được hỗ trợ chứa đúng quan hệ đó.

### 13.4. Sink restore và checkpoint restore cần khớp

Nếu sink V2 bị restore về output tại C nhưng checkpoint V2 vẫn D, đọc tiếp từ next 9 sẽ không tự tạo lại đóng góp E7/E8 bị mất ở sink.

Kế hoạch phục hồi phải xét checkpoint state, output snapshot/revision, operation ledger, source/raw và publication. Ledger nói “đã làm” trong khi output đã về trước có thể làm replay bị skip sai.

Không dùng một phép reset riêng lẻ để làm số offset giống nhau mà chưa đối soát dữ liệu/intent.

### 13.5. Cleanup sau khoảng rollback

Chỉ dọn V1 checkpoint/output/evidence theo chính sách khi biết rollback/replay nào còn cần và consumer nào còn dùng. Data history hoặc bản source cần để rebuild có thể có vòng đời khác checkpoint live.

Ngược lại, không giữ vô hạn mọi bản sao vì thiếu quyết định. Ghi owner, thời hạn, điều kiện dọn và cách xử lý những dependency còn tồn tại.

## 14. Hồ sơ chuyển phiên bản cụ thể

### 14.1. Những thành phần cần review được

Một kế hoạch hữu ích có thể gồm:

```text
Thay đổi hành vi và định nghĩa đầu ra trước/sau
Code/config/schema/reference và state compatibility
Chiến lược tiếp tục/migrate/rebuild đã chọn cùng điều kiện hỗ trợ
Input cutoff/replay scope và nguồn dữ liệu còn đủ
Checkpoint lineage/ownership/output namespace của từng version
Expected results hoặc oracle cùng cách đối chiếu
Cutover/publication và downstream propagation
Rollback/roll-forward cùng thời hạn và giới hạn
Tài nguyên, retention và tiêu chí dừng/cảnh báo
Evidence sau chuyển và tiêu chí cleanup
```

Hồ sơ phải nói thay đổi cuối cùng thực sự được triển khai. Không chỉ liệt kê “deploy, monitor, rollback” mà thiếu cursor/state/output cần có.

### 14.2. Metadata công bố minh họa

Ví dụ logic sau dùng ký hiệu `log-demo` cho log duy nhất trong bộ dữ liệu, không phải format bắt buộc của một catalog:

```json
{
  "pipeline_id": "store-sales",
  "code_artifact": "release-b",
  "definition_version": "sales-10m-v2",
  "checkpoint_lineage": "L2",
  "input_scope": {
    "source": "SHOP_A",
    "log": "log-demo",
    "cutoff_label": "D",
    "next_position": "9"
  },
  "output_namespace": "sales_windows_v2",
  "output_revision": "R_D",
  "event_time_field": "event_at",
  "window_definition": {
    "kind": "TUMBLING",
    "length_seconds": 600,
    "anchor": "2026-06-15T10:00:00+07:00",
    "boundary": "START_INCLUSIVE_END_EXCLUSIVE"
  },
  "state_origin": "REBUILT_FROM_RAW",
  "result_state": "CURRENT_WITH_LATE_UPDATES"
}
```

Các giá trị enum/field là quy ước minh họa. `CURRENT_WITH_LATE_UPDATES` không tự là FINAL; definition/cutoff và late policy cần được consumer hiểu theo hợp đồng.

Output revision phải trỏ tới dữ liệu đã commit đúng phạm vi. Một metadata record không tự tạo snapshot nhất quán nếu reader vẫn đọc các bảng/version khác ngoài thiết kế.

### 14.3. Checkpoint chuyển giao không được chọn từ read position đơn lẻ

Một reader đã fetch tới D có thể còn task/in-flight hoặc output chưa commit. Cutoff handover cần evidence hoàn tất theo ranh giới đã chọn, không chỉ số lớn nhất đã nhận.

Nếu checkpoint đại diện intent bền vững chứ chưa mọi đích đã apply, điều kiện publication phải chờ phần còn lại theo hợp đồng. Không đặt cờ READY chỉ để đánh dấu bước deployment đã chạy xong.

### 14.4. Cutoff nhiều nguồn cần semantics tương ứng

Trong hệ thống nhiều partition/source, giữ vector và checkpoint cut/manifest phù hợp. Không lấy MAX/MIN token của các nguồn khác namespace để tạo cutoff chung.

Nếu sản phẩm cần giao dịch liên nguồn hoặc một mốc nghiệp vụ nhất quán, còn cần điều kiện đầy đủ/transaction/cutoff business tương ứng. Một vector cursor chỉ có ý nghĩa trong bảo đảm của thiết kế, không tự làm mọi nguồn cùng một snapshot database.

## 15. Quan sát trong giai đoạn chuyển đổi

### 15.1. Theo dõi tiến độ của từng version

Giữ riêng source/read/raw/applied/committed/published scope theo definition/lineage và khả năng engine. Nhìn cùng một đồ thị lag tổng có thể che V2 chưa bắt kịp hoặc V1 đang bị shadow tranh tài nguyên.

Theo dõi rate hoàn tất, backlog, oldest pending, checkpoint duration/failure, state size/recovery và sink commit. Chênh input/output cần có semantics vì duplicate, filter hoặc revision có thể làm count khác.

### 15.2. Theo dõi chênh dữ liệu có lý do

Đối chiếu theo cùng cutoff, key, time definition và reference version tương ứng. Ghi các chênh chủ đích của V2 cùng oracle để không lẫn với lỗi.

Với bộ này, V2 có window mười phút nên ít dòng hơn V1 ở cutoff đã nêu. Nhưng count tổng, sum cùng source prefix và membership theo event vẫn phải khớp kỳ vọng.

Không chỉ kiểm tra tổng: một event gán sai store hoặc window có thể làm tổng không đổi. Kiểm tra key/window, event lineage, count và các lát cắt quan trọng.

### 15.3. Theo dõi ownership và hiệu ứng ngoài

Ghi active writer, assignment/generation, deployment/stop, fencing và callback lỗi theo scope. Nếu version cũ vẫn có request đang bay, nó có thể tác động dù process điều phối đã đánh dấu dừng.

Side effect trong shadow cần có chính sách rõ. Một metric đúng không bù được việc gửi cùng thông báo hoặc tạo cùng tác vụ nghiệp vụ lần nữa.

### 15.4. Cảnh báo theo tiêu chí cutover/rollback

Có thể đặt cảnh báo cho V2 không bắt kịp, evidence thiếu/conflict, checkpoint/state không tương thích, sink unknown outcome, output chênh ngoài kỳ vọng, retention thấp hoặc V1 phục vụ bị suy giảm.

Ngưỡng cần gắn với thời gian phản ứng và headroom. Không đợi đến lúc source history dùng cho rebuild đã mất mới báo V2 đang tụt lại.

Metric quá cũ/thiếu scope cần một trạng thái không biết riêng. Không thay missing bằng zero mismatch hoặc lag 0 rồi tiếp tục cutover như đã kiểm tra đủ.

## 16. Phối hợp Spark, dbt, lakehouse và DataOps

### 16.1. Spark và compatibility của stateful graph

Khi dùng Spark hoặc engine stateful khác, kiểm tra khả năng khôi phục checkpoint theo đúng connector, operator, schema/key, graph và cấu hình triển khai. Những thay đổi được hỗ trợ có thể phụ thuộc chế độ/phiên bản thực tế.

Không suy một artifact mới start được là migration đúng; cũng không tự chỉnh checkpoint để ép operator mới đọc bytes cũ. Dùng procedure được hỗ trợ hoặc chọn rebuild/version tách phù hợp.

Nếu engine quản lý batch/operation identity, giữ đúng vòng đời lineage và sink protocol. Một reset làm batch ID lặp hoặc mới cần được xem xét về hiệu ứng đích.

### 16.2. Lakehouse và output version

Ghi qua engine/giao thức bảng/catalog tương thích. Output V1/V2 cần namespace, schema/revision và policy rõ để consumer không cộng hai định nghĩa vào một chỉ tiêu.

Một snapshot table có thể giúp giữ evidence theo version nếu công cụ hỗ trợ, nhưng nhiều bảng vẫn cần kế hoạch cutoff/công bố tương ứng. Không sửa tệp nền hoặc metadata nội bộ để ghép một version tưởng là nhất quán.

Live, shadow, backfill và rollback đều cần quyền ghi/scope và xử lý retry. Group/checkpoint riêng không tự ngăn stale writer hoặc conflict ở cùng sink.

### 16.3. dbt và dependency của sản phẩm mới

Các model dbt cần biết input definition/schema mới và cutoff nào đang có. Một model dành cho kỳ năm phút không tự đúng khi trỏ sang kỳ mười phút, nhất là khi SUM/COUNT/AVG hoặc incremental key thay đổi.

Correction/late event như E8 sửa window start cũ; model incremental chỉ chọn window_start mới hơn lần chạy trước có thể bỏ bản sửa. Cần affected scope/commit/revision phù hợp.

Khi chuyển publication, xem dependency, kiểm tra, cache và các consumer còn dùng V1. Một alias upstream đổi không tự cập nhật mọi đầu ra đã materialize.

### 16.4. DataOps giữ lineage và quyết định vận hành

Lưu mapping code/config → definition → checkpoint lineage → output/publication cùng source/reference scope. Khi một con số đổi, có thể biết do input mới, quy tắc mới, state migration hay replay.

Quản lý owner, ngân sách tài nguyên khi chạy song song, retention đủ cho rollback và change record. Evidence phải đủ để một người vận hành khác tiếp tục/rollback theo cùng phạm vi.

Automation có thể kiểm tra tiến độ và thực hiện các bước trong phạm vi được phép. Không dùng điều kiện “job không start” tự xóa checkpoint, tạo group mới hoặc nhảy latest để tránh lỗi compatibility.

## 17. Bộ tình huống nghiệm thu

Các ca dưới là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả đã chạy. Mỗi ca cần version/config đầu, input/state, lịch thao tác, expected output và cách đưa môi trường thử về trạng thái sạch.

| Ca độc lập | Bằng chứng cần chứng minh |
|---|---|
| Thay đổi nội bộ dự kiến tương thích | Checkpoint phục hồi và semantics/output giữ đúng theo phạm vi hỗ trợ |
| State schema đọc được nhưng nghĩa rule đổi | Có đánh giá history/rebuild, không dựa vào parse thành công |
| Đổi key/window/time field | State/timer/output được migrate hoặc rebuild đúng định nghĩa |
| V2 bắt đầu ngay sau C với state rỗng | Bị phát hiện thiếu warm-up/input cần, không coi là bắt kịp |
| E6 đến muộn trước cutoff C | Được tính vào V2 window đầu theo hợp đồng |
| E8 đến sau C nhưng event time trước 10:10 | Sửa đúng window S2, không bị bỏ bởi giờ cutover |
| So V1/V2 khác cutoff | Evidence phân biệt chênh tiến độ với chênh thuật toán |
| Replay cùng input ở V2 | Output definition mới đủ, không bị ledger V1 skip toàn bộ |
| Retry cùng batch/version | Không tạo hiệu ứng đích lặp ngoài hợp đồng |
| Shadow cùng external side effect | Hiệu ứng nghiệp vụ không bị phát lại chỉ vì chạy song song |
| Cutover khi writer V1 còn request đang bay | Ownership/version ngăn ghi đè publication/đích ngoài scope |
| Rollback khi V1 chỉ tới C còn live tới D | Phải catch-up/kiểm chứng, không trỏ về output stale như đã đủ |
| Sink/checkpoint restore lệch mốc | Recovery phối hợp dữ liệu, state, ledger và source phạm vi đúng |
| Raw/reference hết retention | Giới hạn rebuild/rollback được phát hiện và xử lý có owner |
| Metric thiếu/không còn mới | Không tự coi mismatch bằng 0 hoặc V2 đã sẵn sàng |

Bộ chuẩn tại C cần V2 S1 530000/count 4, S2 120000/count 2. Tại D cần S1 530000 và S2 150000 trong kỳ 10:00–10:10, S1 120000 trong kỳ 10:10–10:20, tổng 800000/count 8.

Kiểm tra event/source identity và window membership, không chỉ tổng. Kiểm thử hữu hạn không thay bảo đảm của engine/sink hoặc chứng minh mọi lịch lỗi/đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Các loại version

Vì sao code artifact, product definition, state schema, checkpoint lineage và run ID không nên bị coi là một version duy nhất?

Một thay đổi chỉ đọc được state bytes cũ có đủ chứng minh tương thích không? Nêu một ví dụ thay nghĩa mà schema vẫn có thể giống.

### Bài 2: Tính tại cutoff C

Dùng positions 1–6, tính V1 theo năm phút và V2 theo mười phút cho S1/S2. Tổng event và amount ở C là bao nhiêu?

Có được yêu cầu từng dòng V1 bằng từng dòng V2 không? Vì sao hai kỳ V1 của S1 có thể dùng để đối chiếu một kỳ V2 trong bộ này?

### Bài 3: Event muộn sau handover

Sau C, E7 và E8 tới. E8 thuộc kỳ nào của V2 và làm số liệu nào đổi? Tại D tổng amount/count là bao nhiêu?

Một new version chỉ nhận event_time từ 10:10 sau khi chuyển có thể bỏ event nào, dù source position của nó là sau cutoff C?

### Bài 4: State và replay

V2 bắt đầu từ next 7 với state rỗng để tránh đọc lại “dữ liệu cũ”. Nó có đủ state cho output V2 tại C không?

Nếu muốn bootstrap từ các aggregate V1 thay raw, cần kiểm tra thêm những loại state/semantics nào ngoài phép cộng SUM?

### Bài 5: Identity qua hai version

Nếu dùng ledger đã xử lý E1–E6 ở V1 để skip chúng ở V2, điều gì xảy ra? Có nên cấp event ID nghiệp vụ mới cho mọi input replay để vượt ledger không?

Vì sao metric recompute có thể cần output identity theo definition mới, trong khi một thông báo ngoài vẫn cần tính duy nhất xuyên version?

### Bài 6: Cutover và rollback

Nêu evidence cần có trước khi chọn publication V2 tại D. Nếu sau đó muốn quay lại V1 nhưng V1 mới có output tại C, chỉ đổi alias có đủ yêu cầu dữ liệu hiện tại không?

Artifact V1 có chắc đọc được state đã migrate sang format V2 không? Side effect ngoài có được hoàn tác bằng đổi publication pointer không?

### Bài 7: Restore và downstream

Sink V2 restore về C nhưng checkpoint/state V2 vẫn D, next 9. Đọc tiếp từ 9 có tự khôi phục E7/E8 ở sink không?

Một model dbt chỉ chọn window_start mới hơn lần chạy trước có thể bỏ cập nhật nào của bộ này? Cần giữ metadata phạm vi/phiên bản gì để giải thích dữ liệu sau chuyển?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Các lớp nhận diện artifact, nghĩa sản phẩm, biểu diễn state, lịch sử tiến độ và lần chạy khác nhau. Đổi run không tự đổi định nghĩa hoặc tạo state mới hợp lệ. Đọc bytes được chưa đủ; ví dụ field `total` đổi gross sang net, key customer đổi order, hoặc window width đổi mà state vẫn được gắn nhãn cũ sẽ đổi nghĩa dù parse thành công.

**Bài 2:** V1 có S1 380000/count 3 ở `[10:00,10:05)`, S1 150000/count 1 và S2 120000/count 2 ở `[10:05,10:10)`. V2 có S1 530000/count 4, S2 120000/count 2 ở `[10:00,10:10)`. Tổng 650000, count 6. Không so từng dòng vì definition khác. Trong bộ này SUM/COUNT cộng được, lưới căn chỉnh cùng input/late semantics, nên hai kỳ V1 có thể roll up để đối chiếu; điều đó chưa migrate toàn checkpoint.

**Bài 3:** E8 event time 10:08 vào V2 `[10:00,10:10)` của S2, tăng từ 120000/count 2 thành 150000/count 3. E7 tạo S1 120000 ở `[10:10,10:20)`. D có tổng 800000/count 8. Filter event time từ 10:10 sau cutover bỏ E8 dù position 8 nằm sau C; cần phân quyền/input progress bằng cutoff đúng cùng late policy.

**Bài 4:** Không. State rỗng từ 7 thiếu đóng góp của positions 1–6 cho V2. Cần replay đủ hoặc bootstrap state tương đương theo hỗ trợ engine. Ngoài SUM cần COUNT/aggregate merge semantics, window/key/anchor, completeness, late/finality/timer, dedup, pending, join/reference, source cutoff và sink commit/identity; những gì đã dọn cũng phải được đánh giá.

**Bài 5:** V2 sẽ thiếu dữ liệu vì input cần để dựng definition mới bị coi là đã xong. Giữ event ID gốc và dùng state/output/operation scope phù hợp, không phát minh sự kiện nghiệp vụ mới. Recompute metric theo definition mới có thể chủ ý tạo output version mới; gửi thông báo/tác vụ ngoài lại là side effect có thể không được phép lặp. Chúng cần phạm vi idempotency riêng.

**Bài 6:** Cần checkpoint/state/cutoff hợp lệ, output committed đúng oracle tại D, pending giải thích được, ownership, late/retry semantics, năng lực/retention và downstream hiểu V2, cùng đường rollback/roll-forward. V1 tại C còn thiếu E7/E8 nên không đủ coi là dữ liệu hiện tại D chỉ bằng đổi alias. Code cũ không chắc đọc state V2; phải xác minh compatibility hoặc dùng lineage cũ/catch-up. Publication không tự hoàn tác tác động ngoài đã xảy ra.

**Bài 7:** Không tự khôi phục vì input 7/8 sẽ bị bỏ qua khi tiếp tục từ 9; cần kế hoạch restore/replay phối hợp output/ledger/checkpoint/source scope. Model theo window_start mới có thể bỏ E8 sửa kỳ bắt đầu 10:00 đã tồn tại. Giữ code/config/definition/state lineage, source cutoff, rule/reference version, output revision/publication và evidence migration/replay để giải thích.

## 20. Ghi nhớ

Thay version pipeline là thay quan hệ giữa input, state, output và quyền công bố. Tương thích phải được xét cả kỹ thuật lẫn nghĩa dữ liệu; job start thành công không thay được bằng chứng đó.

Chọn chiến lược có khả năng công cụ hỗ trợ, đối chiếu cùng cutoff và giữ identity/ownership rõ. Dữ liệu muộn, replay và rollback phải tiếp tục được giải thích sau cutover để version mới không bỏ lịch sử hoặc nhân hiệu ứng.