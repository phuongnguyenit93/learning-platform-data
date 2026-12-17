# Lập kế hoạch backfill không làm ảnh hưởng pipeline đang chạy

Backfill thường đọc nhiều dữ liệu cũ, ghi lại partition lịch sử hoặc dựng state theo một phiên bản đúng hơn. Trong lúc đó, pipeline live vẫn có thể cập nhật chính những key/ngày ấy. Nếu một snapshot cũ được ghi đè sau thay đổi mới, backfill có thể phục hồi một số dữ liệu thiếu nhưng đồng thời làm mất update, khôi phục row đã xóa hoặc xóa key vừa được tạo.

Một kế hoạch tốt cần bảo vệ cả tính đúng dữ liệu và mục tiêu vận hành của luồng live. Nó phải nêu scope, baseline/cutoff, cách bắt kịp phần thay đổi mới, quyền ghi, ngân sách tài nguyên và điều kiện công bố. Bài này xây dựng các bước đó cho warehouse/lakehouse, với SQL, Spark, dbt và thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt phạm vi business date, phạm vi input và phạm vi writer của một backfill.
- Chọn chiến lược scope tách biệt, merge có guard hoặc shadow/replay trước cutover.
- Lập baseline nhất quán và catch-up không bỏ update/delete sau baseline.
- Chia chunk, checkpoint và retry mà không sửa tiến độ live.
- Đặt quota/throttle theo tài nguyên và freshness của pipeline đang phục vụ.
- Xác minh cả canonical state, output và khả năng tiếp tục sau khi backfill kết thúc.

Các số liệu và code trong bài là mô hình giả định tự chứa, không phải benchmark hoặc báo cáo một hạ tầng đã chạy thật.

## 2. Định nghĩa “không làm ảnh hưởng” bằng tiêu chí cụ thể

### 2.1. Bảo vệ dữ liệu live

Backfill không được ghi snapshot cũ lên update mới, làm mất key vừa thêm, hồi sinh key đã xóa hoặc làm sai checkpoint/state của luồng live. Retry/backfill phải giữ đúng source identity/version và output semantics.

Một task backfill thành công không tự chứng minh các điều này; cần evidence nguồn, state và output theo cùng phạm vi/cutoff.

### 2.2. Bảo vệ mức phục vụ

Có thể phải dùng chung broker/raw storage, database nguồn, compute, reference API, warehouse hoặc catalog. Chạy một job riêng không tự cô lập tài nguyên.

Đặt mục tiêu freshness/latency, error rate, capacity/retention headroom và ngân sách cạnh tranh có thể quan sát. Không hứa mọi backfill đều không dùng thêm tài nguyên hoặc không bao giờ cần một bước handover ngắn; chọn cơ chế phù hợp với giới hạn đã thống nhất.

### 2.3. Bảo vệ đường phục hồi

Giữ raw/source history, checkpoint, version/delete state, staging và operation evidence đủ cho backfill/catch-up/rollback. Không xóa hoặc rewind checkpoint live để bắt nó làm nhiệm vụ của backfill.

Nếu nguồn không còn đủ dữ kiện để dựng phạm vi yêu cầu, cần nêu giới hạn/recovery alternative, không nhảy latest rồi gọi đó là đã điền lịch sử.

## 3. Ba phạm vi phải tách rõ

| Phạm vi | Ví dụ | Điều dễ bị nhầm |
|---|---|---|
| Business scope | Ngày 01–02/06, một tenant/metric | Không đồng nghĩa source chỉ phát thay đổi trong hai ngày đó |
| Input/cutoff scope | Snapshot C và log sau C tới D | Không tự là event-time filter theo giờ chạy |
| Write/publication scope | Những key/partition/version mà backfill được phép thay | Không tự tách khỏi live chỉ vì đó là dữ liệu cũ |

### 3.1. Ngày lịch sử vẫn có thể được live sửa

Correction hồi tố, late event, delete hoặc đổi business_date có thể chạm partition cũ. Không mặc định live chỉ ghi hôm nay còn backfill chỉ ghi ngày cũ nên chúng không xung đột.

Affected scope cần xét before/after của key, không chỉ ngày mới trong payload. Một key rời phạm vi lịch sử cần bị loại khỏi phạm vi cũ; một key mới đi vào cần được thêm.

### 3.2. Input chưa từng có ở snapshot vẫn cần được bắt

Catch-up không chỉ replay các key đã có trong baseline. Key mới sau cutoff có thể thuộc đúng business scope cần backfill.

Log filter theo danh sách key ban đầu có thể bỏ những insert này. Tương tự, filter chỉ theo new date có thể bỏ việc key rời scope.

### 3.3. Scope tách biệt phải được chứng minh

Nếu có một cơ chế routing/ownership bảo đảm live không ghi phạm vi backfill trong thời gian chuyển, cần giữ evidence và đường xử lý thay đổi bị hoãn. Nếu không có, phải dùng guard hoặc coordination phù hợp.

Một WHERE business_date ở hai query không tự tạo mutual exclusion hoặc một checkpoint độc lập cho từng ngày.

## 4. Chọn chiến lược backfill

### 4.1. Ghi vào scope thực sự tách biệt

Phù hợp khi contract/routing bảo đảm các writer không thể tác động cùng dữ liệu trong khoảng chạy. Vẫn cần kiểm tra nguồn đủ và mục tiêu tài nguyên.

Nếu late changes có thể tới scope đó, phải có cách hoãn/định tuyến/đồng bộ chúng. Không làm mất chúng chỉ để backfill có một khoảng yên tĩnh.

### 4.2. Merge theo source version/authority

Backfill có thể nạp các row còn thiếu hoặc cũ, còn version guard ngăn ảnh cũ ghi đè state mới hơn. Delete/version control và key di chuyển phải được xử lý đúng.

Một snapshot chỉ có row đang tồn tại chưa tự xóa mọi stale target row hợp lệ; absence-delete cần scope/cutoff protocol. Aggregate tuyệt đối tính ở snapshot cũ cũng không được ghi lên aggregate live mới một cách mù quáng.

### 4.3. Shadow/staging rồi replay/cutover

Dựng candidate trong namespace/version riêng từ một baseline, replay changes sau baseline tới một cutoff kiểm chứng, rồi chuyển ownership/publication bằng cơ chế hỗ trợ.

Cách này giúp đối soát trước khi đích đang phục vụ được thay. Nó có chi phí lưu/compute và cần phương án handover để thay đổi tới sau cutoff không rơi vào khoảng hở.

### 4.4. Không có một lựa chọn đúng cho mọi pipeline

Cần xét source snapshot/log guarantees, row/partition semantics, stateful engine, atomicity sink, freshness và tài nguyên. Một hệ có row-version merge mạnh có thể dùng đường khác với một hệ chỉ replace partition theo snapshot đầy đủ.

Kế hoạch phải nói rõ khả năng thực tế đang dựa vào. Tên chiến lược hoặc một bảng staging không tự bảo đảm không ảnh hưởng live.

## 5. Tình huống backfill hai ngày với live đang đổi dữ liệu

### 5.1. Sản phẩm và baseline nguồn

Có nguồn SHOP_A, tenant T01. Sản phẩm là current active orders cùng tổng amount VND nguyên theo business_date tại cutoff đã công bố. Mỗi key có source version; upsert là ảnh thay thế; delete giữ mốc version và không là hoàn tiền.

Backfill scope là `[2026-06-01, 2026-06-03)`, gồm hai ngày 01 và 02/06. Input có một log giả với source positions; chúng chỉ là vị trí minh họa, không phải số Kafka/LSN cần ép hệ thống thật tạo ra.

Snapshot nguồn nhất quán tại cutoff C có:

| Order | Version | Business date | Amount, VND |
|---|---:|---|---:|
| A1 | 1 | 2026-06-01 | 100000 |
| A2 | 1 | 2026-06-01 | 150000 |
| A3 | 2 | 2026-06-02 | 200000 |
| A4 | 1 | 2026-06-02 | 50000 |

C tương ứng next source position 501 trong giao thức giả; snapshot đã bao phủ phần trước mốc đó bằng cơ chế nguồn được giả định hỗ trợ. Bốn order không có nghĩa log trước C chỉ có bốn record.

Không có currency khác, schema lỗi hoặc source conflict trong bộ chuẩn. Cách lấy snapshot và log phải có quan hệ bao phủ đúng; không tự tạo C bằng SELECT current rows rồi lấy head log tùy thời điểm.

### 5.2. Đích lịch sử hiện bị thiếu/cũ

Giả sử đích trước backfill đang có A2 v1 150000 ở ngày 01, A3 v1 180000 và A4 v1 50000 ở ngày 02. A1 bị thiếu, A3 chưa có version 2.

| Ngày | Đích đang có | Amount | Count |
|---|---|---:|---:|
| 2026-06-01 | A2 | 150000 | 1 |
| 2026-06-02 | A3 cũ, A4 | 230000 | 2 |

Tổng đích là 380000/count 3. Snapshot C đúng phải cho ngày 01 là 250000/count 2, ngày 02 là 250000/count 2, tổng 500000/count 4.

Đây là lý do cần sửa dữ liệu lịch sử. Không lấy đích đang sai làm baseline nguồn có thẩm quyền cho mọi candidate.

### 5.3. Live changes sau C

Trong lúc backfill dựng snapshot C, source tiếp tục có:

| Position | Order | Version | Operation | Business date | Amount, VND |
|---:|---|---:|---|---|---:|
| 501 | A2 | 2 | UPSERT | 2026-06-01 | 170000 |
| 502 | A4 | 2 | DELETE | Ngày cũ 2026-06-02 | Trống |
| 503 | A5 | 1 | UPSERT | 2026-06-02 | 80000 |
| 504 | A3 | 3 | UPSERT | Ngày mới 2026-06-01 | 220000 |

A3 chuyển ngày 02 sang ngày 01. A5 chưa tồn tại ở snapshot C. Delete A4 cần được giữ bằng source version/control phù hợp.

Gọi D là cutoff sau 504, next = 505. C/D là input boundaries, không phải ngày nghiệp vụ 01/02 hay thời gian chạy backfill.

## 6. Dựng candidate C rồi bắt kịp D

### 6.1. Candidate tại C

Trong namespace backfill riêng, snapshot C dựng active state A1/A2/A3/A4 đúng. Aggregate là 250000 cho mỗi ngày, tổng 500000/count 4.

Không publish candidate này sau khi live đã tiến tới D chỉ vì nó đầy đủ theo C. Nó còn thiếu changes 501–504.

### 6.2. Replay changes sau baseline

Đọc phạm vi `[501,505)` theo giao thức giả, không bỏ 501 và không chạy lại input mới từ một date filter không tương ứng.

| Sau bước | Ngày 01 amount/count | Ngày 02 amount/count | Tổng amount/count |
|---|---|---|---|
| Snapshot C | 250000 / 2 | 250000 / 2 | 500000 / 4 |
| 501: A2 lên 170000 | 270000 / 2 | 250000 / 2 | 520000 / 4 |
| 502: A4 DELETE v2 | 270000 / 2 | 200000 / 1 | 470000 / 3 |
| 503: thêm A5 80000 | 270000 / 2 | 280000 / 2 | 550000 / 4 |
| 504: A3 chuyển ngày, lên 220000 | 490000 / 3 | 80000 / 1 | 570000 / 4 |

Kết quả cuối candidate tại D:

```text
A1 v1 100000, ngày 01
A2 v2 170000, ngày 01
A3 v3 220000, ngày 01
A5 v1 80000, ngày 02
A4 DELETE v2, không ACTIVE
```

### 6.3. Vì sao snapshot C không được overwrite sau live D

Ảnh C có thể phục hồi A1 bị thiếu nhưng đồng thời hạ A2/A3, đưa A4 trở lại và làm mất A5 nếu overwrite toàn scope. Tổng 500000 tại C không là expected 570000 tại D.

Count C và D cùng bằng bốn nên count đơn lẻ cũng không phát hiện tất cả khác biệt. Cần tập key/version/date/delete cùng cutoff.

### 6.4. Live tự tiếp tục vẫn chưa chắc sửa dữ liệu thiếu

Nếu chỉ áp bốn live changes vào đích cũ của tình huống mà không backfill, A1 vẫn thiếu vì không có change mới cho nó. Đích có thể kết thúc ở 470000/count 3, trong khi nguồn đúng tại D là 570000/count 4.

Backfill cần sửa thiếu hụt cũ và giữ changes mới. Chỉ làm một trong hai không đạt mục tiêu.
## 7. Handover để changes sau cutoff không bị bỏ

### 7.1. Thiết lập một ranh giới có evidence

Chọn một cutoff mà candidate có thể đạt và được kiểm chứng, ví dụ D. Xác định writer hiện tại đã áp tới đâu, request đang bay nào còn có thể ghi scope và cơ chế nào ngăn write cũ sau chuyển giao.

Nếu live đã tiến xa hơn D trước khi drain/fence, phải mở rộng candidate tới cutoff handover thực tế hoặc dùng protocol khác bảo toàn phần mới. Không hạ checkpoint live về D để làm kế hoạch trên giấy khớp.

### 7.2. Capture vẫn tiếp tục trong lúc chuyển quyền ghi

Có thể cần một khoảng handover ngắn cho affected scope: giữ các changes sau barrier ở nơi bền vững, drain/fence writer cũ, hoàn tất candidate tại barrier, chuyển output/state ownership rồi đọc tiếp phần sau.

Trong mô hình D, changes từ 505 trở đi phải còn đủ và được xử lý bởi owner có state đúng sau D. Không bỏ chúng hoặc lọc theo event/business date mới để tránh đụng partition lịch sử.

Cơ chế này phải được engine/sink/routing thực tế hỗ trợ. Một job không thể dừng riêng từng business date chỉ vì output partition theo ngày; có thể cần buffer/routing bổ sung, một handover ngắn trong SLO hoặc một chiến lược khác.

### 7.3. Chuyển cả state mà live sẽ tiếp tục dùng

Nếu chỉ sửa bảng tổng ngày thành 490000/80000 nhưng canonical state live vẫn thiếu A1, một lần tính lại sau đó có thể làm mất 100000 lần nữa.

Cần sửa/nhận state canonical tương ứng D hoặc bảo đảm live đọc đúng primary state đã sửa. Nếu engine giữ aggregate/dedup/join state riêng, checkpoint/state đó cũng cần migration/rebuild phù hợp; không chỉ đổi alias của bảng đích.

Một thiết kế đọc state bền vững ở sink khác một engine giữ state riêng. Kế hoạch phải chọn đường được hỗ trợ cho kiến trúc thật, không suy cùng một thủ tục dùng được cho mọi job.

### 7.4. Publication theo version/cutoff

Candidate có thể được ghi vào output version/staging riêng rồi công bố khi đủ scope. Reader phải tuân thủ manifest/version đó để không đọc ngày 01 mới lẫn ngày 02 cũ ngoài contract.

Backfill có thể chỉ sửa scope lịch sử trong khi ngoài scope live còn tiến. Nếu sản phẩm yêu cầu một snapshot nhất quán toàn dataset, cần coordination rộng hơn; không mặc định một pointer scope nhỏ tạo ra cutoff chung cho mọi dữ liệu.

### 7.5. Không cho writer cũ tiếp tục ghi đè

Ownership, generation/fencing, conditional output revision hoặc transaction protocol cần ngăn request/callback cũ thay dữ liệu đã công bố mới. Dừng process điều phối chưa tự hủy mọi request ngoài đang bay.

Nếu rollback, giữ rõ phiên bản nào có dữ liệu tới cutoff nào và state nào owner sẽ đọc tiếp. Trỏ lại một bảng cũ không tự hoàn tác update/delete hoặc side effect đã xảy ra.

## 8. Chia chunk có thể kiểm chứng và tiếp tục

### 8.1. Chunk theo scope ổn định tại baseline

Có thể chia theo ngày và key range/hash bucket, source partition hoặc file manifest đã đóng. Chunk phải có predicate/range rõ để coverage hợp lại đúng scope, không hở hoặc chồng ngoài ý định.

Trong snapshot C, business date/key của từng row phải được đọc theo cùng snapshot semantics. Thay đổi sau C được xử lý bằng change stream/catch-up, không trộn vào các chunk như một snapshot không còn nhất quán.

### 8.2. Pagination không tự tạo snapshot

OFFSET trên một bảng đang đổi có thể bị dịch vị trí khi chèn/xóa. Keyset pagination giúp định vị theo key nhưng vẫn cần snapshot/source protocol đủ để bảo đảm coverage khi dữ liệu thay đổi.

Nếu snapshot token hết hạn giữa chừng, không đọc phần còn lại từ current source rồi gọi toàn bộ staging là C. Cần recovery/restart baseline theo khả năng nguồn với metadata và scope mới phù hợp.

### 8.3. Manifest của một chunk

Một chunk có thể giữ:

```text
Backfill run và snapshot/cutoff identity
Source/tenant/table/query scope
Range/partition/bucket và quy tắc biên
Rule/schema/reference versions
Attempt/operation identity ổn định cho retry
Trạng thái planned/reading/staged/validated/committed theo giao thức
Input/output counts, key checks, totals phù hợp
Artifact/commit references và lỗi/pending
Checkpoint/cursor đọc tiếp được xác nhận
```

Không phải mọi engine dùng những trạng thái này, nhưng phải phân biệt “có file” với “chunk đã đủ và được xác nhận”. Một chunk rỗng cũng cần evidence đã đọc đủ scope, không suy từ việc không thấy output.

### 8.4. Không cộng trùng các partial aggregate

Nếu các chunk disjoint theo grain, SUM/COUNT components có thể gộp theo tính chất metric. Distinct/median/session hoặc overlapping scopes cần state/thuật toán khác.

Retry append một chunk aggregate lần nữa có thể nhân tổng. Giữ operation/key/revision và semantics ảnh/delta rõ; không coi mỗi lần thử là một đóng góp mới.

### 8.5. Kích thước chunk là quyết định vận hành

Chunk nhỏ giúp pause/retry có phạm vi nhỏ nhưng tăng metadata/commit overhead. Chunk lớn có thể đọc/ghi hiệu quả hơn nhưng giữ nhiều in-flight và retry đắt hơn.

Chọn từ chi phí, giới hạn nguồn/sink, thời hạn snapshot, mục tiêu phục hồi và live headroom. Đo trên môi trường tương ứng; không có một số row/chunk tối ưu chung cho mọi dataset.

## 9. Ngân sách tài nguyên và mô hình thời gian

### 9.1. Mô hình công việc độc lập

Kịch bản số dưới tách biệt với bốn order của ví dụ dữ liệu. Nó chỉ minh họa capacity planning, không là số đo hạ tầng:

```text
Ngân sách bền vững của một tài nguyên chung: 10000 work units/giây
Dành cho live, gồm burst/headroom đã chọn: 6000 units/giây
Dành cho maintenance/overhead đã dự kiến: 1500 units/giây
Backfill tối đa trong phase bulk: 2500 units/giây
```

Work unit là đơn vị chi phí đã được mô hình hóa đồng nhất trong phép tính, không tự là một record/byte thực. Nguồn đọc, network, storage khác và request quota vẫn cần ngân sách riêng.

Tổng ngân sách là 10000, nhưng biến động thật có thể làm năng lực giảm. Cần quan sát và cho phép giảm/nhường backfill khi live cần, không coi allocation như một bảo đảm mọi lúc.

### 9.2. Phase đọc/ghi baseline

Giả sử bulk backfill cần 30000000 work units, chạy đều 2500 units/giây, không retry hoặc chi phí khác:

```text
T_bulk = 30000000 / 2500 = 12000 giây = 3 giờ 20 phút
```

Trong phase này, changes mới thuộc scope tích lũy 500 units/giây và chưa được catch-up. Backlog changes là:

```text
500 × 12000 = 6000000 units
```

Đường lưu changes cần đủ cho phần tồn đọng này và điều kiện thực tế khác. Không chuyển số units này thành GiB khi chưa có quan hệ byte/chi phí được xác nhận.

### 9.3. Phase catch-up khi nguồn vẫn phát

Giả sử replay xử lý 2000 units/giây, còn source mới tiếp tục 500. Năng lực thu hẹp là 1500, nên:

```text
T_catch_up = 6000000 / (2000 - 500)
           = 4000 giây = 1 giờ 6 phút 40 giây
```

Tổng hai phase lý tưởng là 16000 giây, tức 4 giờ 26 phút 40 giây, chưa tính validation, handover và overhead bị loại khỏi mô hình.

Chia 6000000/2000 chỉ cho thời gian xử lý backlog nếu không còn input mới; không phải đáp án bắt kịp trong kịch bản này.

### 9.4. Nếu replay không nhanh hơn source

Khi replay capacity bằng incoming change rate, backlog không giảm trong mô hình; nhỏ hơn thì backlog còn tăng. Tăng retention chỉ kéo dài vùng đệm, không tạo năng lực bắt kịp.

Cần thay ngân sách/năng lực, giảm công việc hợp lệ theo scope được xác nhận hoặc đổi kế hoạch. Không bỏ changes sau C để làm candidate có vẻ đã đủ.

### 9.5. Tín hiệu bảo vệ live

Theo dõi freshness/latency, sink commit/error, queue/in-flight, nguồn/broker/disk/network, quota và retention. Giảm tốc hoặc pause backfill theo policy nếu live suy giảm hoặc headroom tới giới hạn.

Không scale mọi worker theo backfill backlog mà bỏ ngân sách sink dùng chung. Nhiều task hơn có thể chỉ tăng request và contention.

Nếu metric bắt buộc bị cũ/thiếu, không mặc định live đang khỏe để tăng tốc. Áp chính sách quan sát/giới hạn được chọn và ghi lại độ tin cậy.

## 10. Checkpoint riêng và tiến độ đầy đủ

### 10.1. Không mượn cursor live

Backfill cần manifest/checkpoint/read position riêng theo chiến lược. Sửa offset live để đọc lại lịch sử có thể làm job phục vụ mất tiến độ hoặc tạo replay ngoài dự kiến.

Nếu dùng broker model có consumer group chia việc, một group/subscription mới có mục đích riêng khác với việc thêm thành viên vào group live. Cần hiểu cơ chế thực tế, không chỉ đổi tên process.

Group/checkpoint riêng không tự cô lập tài nguyên hoặc ngăn hai writer ghi cùng đích. Đó là những vấn đề phải xử lý riêng.

### 10.2. Những mốc cần quan sát

```text
Baseline scope/cutoff đã đọc đủ tới đâu
Chunk nào staged/validated/committed, chunk nào còn thiếu
Change capture head và phần còn đọc lại được
Catch-up applied frontier/vector
Candidate state/output revision đã commit
Live writer applied/committed scope hiện tại
Publication/handover cutoff và phần đang buffer
```

Đừng dùng MAX business_date đã có output để gọi là backfill xong. Có thể còn một chunk cũ, một partition hoặc một key bị lỗi.

### 10.3. Cursor phải đi cùng state/output tương ứng

Candidate tại C không được gắn next 505 chỉ vì source head đã tới D. Phải có state/output phản ánh 501–504 hoặc một durable intent/recovery protocol đủ bảo vệ phần chưa làm.

Nếu engine stateful, checkpoint còn operator state, dedup/join buffers và commit metadata theo cơ chế của nó. Không ghép offset mới với state cũ để tránh replay.

### 10.4. Resume sau pause/failure

Load checkpoint đã được xác nhận, kiểm tra identity/snapshot/rule compatibility và verify các chunk/operation đã commit. Tiếp tục phần chưa đủ bằng đường chịu retry.

Nếu state/offset/sink lệch, dùng procedure recovery của engine/sink. Không đọc trạng thái một file rồi tự xóa token/marker nội bộ để làm job RUNNING.

## 11. Retry và commit chưa rõ

### 11.1. Cùng chunk/candidate không tạo đóng góp mới

Retry cần cùng operation/input scope tương ứng và sink semantics phù hợp. Nếu output đã commit mà checkpoint chưa, có thể đối chiếu ledger/commit metadata hoặc apply idempotent để không nhân row/delta.

Cùng token nhưng khác snapshot/rule/output intent là conflict cần điều tra. Tạo token random mới để vượt conflict có thể biến một lỗi thành duplicate hoặc overwrite sai.

### 11.2. Timeout không là bằng chứng chưa ghi

Một write/commit timeout có thể để đích đã thay đổi. Cần query authoritative hoặc giao thức recovery được hỗ trợ trước khi append/replace lại như mới.

Trong khi kết quả chưa rõ, giữ trạng thái pending/unknown và ownership đúng. Không advance apply/publication chỉ vì request đã được gửi.

### 11.3. Snapshot/cutoff mới cần được nhận diện

Nếu phải bắt đầu baseline mới C', không tự dùng các chunk C chưa được chuyển đổi theo giao thức như thể chúng thuộc cùng snapshot. Có thể cần staging/lineage mới hoặc reconciliation có chứng minh.

Tên file/chunk giống không làm dữ liệu cùng cutoff. Giữ evidence scope và fingerprint/reference phù hợp cho mỗi operation.

### 11.4. Rollback giữ cả dữ liệu và state

Nếu publication mới lỗi, cần biết phiên bản cũ đủ tới cutoff nào và live sẽ tiếp tục từ state nào. Một output cũ có thể không chứa changes đã xảy ra sau nó.

Giữ raw/change log, state/ledger và candidate versions theo khoảng rollback được chọn. Không tự drop staging/checkpoint ngay khi một lần write trả success.

## 12. Baseline nguồn và phạm vi catch-up

### 12.1. Snapshot C phải nối được với log

Cần một source/connector protocol bảo đảm snapshot và log sau C bao phủ các thay đổi cần thiết. Tự SELECT nhiều trang current rows rồi lấy offset head sau cùng có thể bỏ hoặc trộn changes ở giữa.

Nếu dùng raw/landing đã có manifest đóng, xác nhận completeness và cách nó nối tới source positions/corrections. Một folder có nhiều file không tự là một snapshot đầy đủ.

### 12.2. Không chỉ bắt các key đã có ở C

A5 mới ở position 503 phải vào candidate ngày 02. Nếu catch-up chỉ lọc A1–A4, kết quả sau các change khác sẽ thiếu 80000, chỉ còn 490000 thay vì 570000.

Scope catch-up phải bao phủ inserts và row moves đi vào/ra business scope theo contract, không chỉ danh sách initial keys.

### 12.3. Old/new partition đều quan trọng

A3 rời ngày 02 và vào ngày 01; candidate phải loại đóng góp 200000 ở ngày 02 rồi thêm 220000 ở ngày 01. Giữ cùng business key, không tạo A3 thứ hai theo ngày mới.

Trong nguồn thực, một key có thể đi ra khỏi khoảng backfill hoặc từ ngoài đi vào. Điều kiện chọn changes cần biết before/after hoặc baseline/metadata đủ, không chỉ ngày mới.

### 12.4. Source hiện tại không tự là lịch sử đầy đủ

Một current snapshot có thể đủ dựng current state ở cutoff nhưng không tự phục hồi mọi intermediate event/history. Nếu mục tiêu backfill là lịch sử SCD/event/audit, nguồn cần giữ đúng dữ kiện đó.

Nêu rõ output cần sửa là current cohort aggregate, history hay fact bất biến. Không dùng một snapshot tiện có để khẳng định đã tái tạo mọi điều nguồn không còn cung cấp.
## 13. Canonical state, aggregate và lựa chọn row merge

### 13.1. Không chỉ sửa bảng báo cáo

Sản phẩm có thể có current state và aggregate ngày. Nếu backfill chỉ thay aggregate đúng mà state nền vẫn thiếu A1, một job tổng hợp tiếp theo có thể xuất lại số sai.

Xác định state nào live đọc: bảng bền vững, state engine, cache hay kết hợp. Candidate/handover phải cập nhật hoặc rebuild đúng phần đó, cùng progress và output commit metadata.

Không tự lấy checkpoint live ở D rồi gắn với state dựng ở C, hoặc ngược lại. Source positions và operator state phải cùng giải thích một phạm vi input.

### 13.2. Row-version merge là một phương án khác có điều kiện

Trong riêng bộ dữ liệu, giả sử live đã áp tới D vào đích cũ và còn thiếu A1, nên target là 470000. Nếu sink giữ đầy đủ version/delete control và cho phép merge nhất quán, nạp các row snapshot C với guard có thể cho:

| Row từ C | Target live D | Quyết định có guard |
|---|---|---|
| A1 v1 100000 | Chưa có | Insert để sửa key thiếu |
| A2 v1 150000 | A2 v2 170000 | Không hạ version |
| A3 v2 200000 ngày 02 | A3 v3 220000 ngày 01 | Không hạ/chuyển ngược ngày |
| A4 v1 50000 | DELETE v2 | Không làm ACTIVE lại |
| A5 không có trong C | A5 v1 80000 | Không xóa chỉ vì vắng trong snapshot cũ |

Thêm A1 giúp target thành 570000 trong tình huống này, vẫn giữ các changes live. Đường đó cần xử lý aggregate/state consumer phù hợp; không được kèm overwrite aggregate tuyệt đối 250000/250000 từ C.

### 13.3. Điều kiện không được bỏ qua

Nếu mốc delete A4 v2 đã mất, row A4 v1 của C có thể bị coi là mới và sống lại. Nếu không có source authority/version rõ, một snapshot cũ có thể không phân xử được với target mới.

Nếu source full snapshot phát hiện target ghost key từ trước C, chỉ insert/update các row còn trong source cũng chưa tự loại key ấy. Cần scope-sync/delete protocol có cutoff/ownership đủ, hoặc strategy dựng candidate đầy đủ và catch-up thích hợp.

Row merge không thay một kế hoạch cho mọi loại thiếu hụt. Chọn từ semantics cần repair và khả năng engine/sink thật.

### 13.4. Output đã merge không tự cập nhật state engine

Một live engine có thể giữ state riêng không đọc lại các row vừa được backfill ngoài nó. Thay primary table mà không xử lý state đó có thể tạo chênh ở batch tiếp theo.

Có thể cần state migration/rebuild, một đường correction được engine hỗ trợ hoặc kiến trúc tiếp tục dựa trên primary state bền vững đã sửa. Không giả gửi lại input cũ qua một dedup ledger seen-only sẽ luôn khôi phục tác động bị thiếu.

## 14. Các bất biến để duyệt candidate

### 14.1. Tại C

Expected state là A1 v1 100000, A2 v1 150000, A3 v2 200000, A4 v1 50000, cùng dates như nguồn. Hai ngày đều amount 250000/count 2.

Đây là evidence baseline đầy đủ của scope, không phải bằng chứng đã bắt kịp D. Ghi source snapshot/cutoff và config/rule cùng kết quả.

### 14.2. Tại D

Cần kiểm tra từng key:

```text
A1: giữ/khôi phục v1 100000, ngày 01
A2: v2 170000, ngày 01
A3: v3 220000, chỉ ACTIVE ở ngày 01
A4: DELETE v2, không ACTIVE
A5: v1 80000, ngày 02
```

Ngày 01 = 490000/count 3; ngày 02 = 80000/count 1; toàn scope 570000/count 4. Active key set là A1/A2/A3/A5.

### 14.3. Count/tổng không thay key/version

C và D đều có bốn active order nhưng không cùng key set. Snapshot C có A4 còn D có A5; A3 cũng khác version/date.

Một total khớp có thể do lỗi thiếu/thừa bù nhau. Kiểm tra uniqueness xuyên partition, source versions, delete marker, untouched keys và input coverage phù hợp.

### 14.4. Expected và observed cần cùng cutoff

Không so candidate C với live output D rồi coi mọi chênh là lỗi transformation. Không so snapshot nguồn ở D với output chưa bắt kịp D mà bỏ metadata.

Nếu live input tiến trong lúc validation, dùng evidence snapshot/cutoff được hỗ trợ hoặc một bounded prefix/oracle riêng. Một chuỗi query vào nhiều bảng khác thời điểm không tự tạo snapshot chung.

### 14.5. Phạm vi complete/pending

Mọi chunk bắt buộc và changes tới cutoff cần được giải thích. Quarantine, source gap hoặc commit chưa rõ không được bị che bởi MAX date/offset hoặc một row count đủ lớn.

Nếu nguồn còn thiếu, công bố trạng thái/phạm vi tương ứng theo contract, không tự ghi READY cho toàn backfill. Metric sample age/scope coverage cũng là một phần độ tin cậy validation.

## 15. Hồ sơ kế hoạch và runbook thực hiện

### 15.1. Nội dung để người vận hành review được

Một kế hoạch cụ thể nên nêu:

```text
Mục tiêu repair/recompute và định nghĩa output
Business/source/write scope cùng điều kiện completeness
Nguồn baseline C và cách nối log sau C
Strategy: disjoint scope, guarded merge hoặc shadow/catch-up/handover
Checkpoint/lineage/staging/output namespaces và ownership
Chunk manifest và retry/unknown-commit protocol
Ngân sách tài nguyên, live SLO và điều kiện throttle/pause
Oracle/checks ở C và cutoff handover
Cách live nhận state đúng và đọc tiếp changes mới
Publication/downstream propagation
Rollback/roll-forward, retention và cleanup
Owner, evidence và phần giới hạn chưa giải quyết
```

Không chỉ có một danh sách “chạy job, so tổng, đổi bảng”. Các boundary và tác động sau khi job xong phải có đường tiếp tục.

### 15.2. Trước khi chạy khối lượng lớn

Xác minh source history/reference còn đủ, quyền đọc/ghi đúng scope, snapshot lifetime, budget ở mọi tài nguyên dùng chung và khả năng dừng/tiếp tục.

Một lần thử giới hạn có thể giúp đo throughput/latency/commit behavior trong cấu hình tương ứng. Nó không tự là benchmark đủ cho mọi dữ liệu, nên dự báo cần headroom và khả năng điều chỉnh.

Không dùng một thử nhỏ đúng total để bỏ qua delete, row move hoặc data-volume skew mà scope lớn có thể gặp.

### 15.3. Trong bulk và catch-up

Ghi progress theo chunk/frontier, duplicate/conflict, source/raw retention, sink commit, live freshness và in-flight. Kiểm tra các resource bottleneck chuyển sau mỗi điều chỉnh.

Nếu phải pause backfill, giữ checkpoint/manifest hợp lệ và snapshot còn dùng được hoặc quyết định baseline mới theo protocol. Không để pause trở thành một phần đọc từ C và phần đọc từ current source mà không có reconciliation.

Nếu catch-up không thu hẹp backlog, tính lại rate difference và giới hạn dự báo. Không báo gần xong chỉ vì bulk đã đọc 100% snapshot C.

### 15.4. Khi một bước lỗi

Phân biệt source thiếu/gap, record conflict, task retry, sink commit unknown, ownership conflict và metric lỗi. Mỗi loại cần action khác nhau.

Giữ output đang phục vụ theo contract trong lúc candidate chưa đủ. Không ghi thẳng một staging chưa validate vào target để “xem số” hoặc reset live checkpoint để backfill tiếp tục.

Nếu sửa kế hoạch giữa chừng, ghi baseline/scope/config mới và xử lý artifact cũ theo đúng quan hệ. Đừng đổi nhãn cutoff của dữ liệu đã đọc để làm manifest đẹp.

### 15.5. Sau cutover

Theo dõi một khoảng vận hành phù hợp với rủi ro/late-data policy: changes sau barrier có tiếp tục đúng không, source version/delete có được giữ, aggregate có bị writer cũ ghi lại và live freshness có hồi phục/ổn định không.

Chỉ hoàn tất khi data scope, state, checkpoint, ownership và publication đạt điều kiện. Dọn tài nguyên theo policy và rollback window, không drop evidence ngay sau một response success.

## 16. Spark, dbt, lakehouse và DataOps

### 16.1. Spark và stateful live jobs

Nếu Spark hoặc engine khác giữ source positions/state/sink protocol, kiểm tra cách chạy backfill riêng và cách live tiếp nhận state repair. Một batch job ghi bảng bên ngoài không tự sửa checkpoint/operator state của streaming job.

Đường recovery phải dùng procedure được hỗ trợ. Không copy offset từ backfill sang checkpoint live hoặc xóa state để tránh conflict rồi coi đó là không ảnh hưởng luồng đang chạy.

Input/filter semantics cần bắt late changes/row moves theo hợp đồng, không chỉ event date mới. Nếu engine cần một handover/restart được chuẩn bị, đưa nó vào SLO và kế hoạch thay vì bỏ qua.

### 16.2. dbt và backfill model incremental

Model incremental cần affected scope/keys và strategy đúng với source delta/snapshot. Tên model hoặc lịch chạy riêng không tự cô lập quyền ghi với live.

Nếu current canonical state được sửa, các aggregate/model dependencies phải nhận correction ở kỳ cũ. Lọc business_date mới hơn lần chạy trước có thể bỏ A1 repair hoặc A3 đổi ngày.

Không trộn ảnh aggregate tại C và D vào cùng fact append rồi SUM. Giữ output key/revision/cutoff và thay đóng góp cũ theo semantics model.

### 16.3. Lakehouse commit, snapshot và layout

Dùng engine/giao thức bảng/catalog tương thích cho append/merge/replace/delete. Xác minh phạm vi commit, stale-writer protection và khả năng reader dùng output version nhất quán.

Một table snapshot có thể hỗ trợ evidence/rollback theo khả năng nền tảng, nhưng không tự bao phủ mọi bảng hoặc state engine. Candidate/source snapshot và output snapshot cũng là hai danh tính cần phân biệt.

Backfill có thể tạo nhiều file/commit hoặc kích hoạt maintenance. Tính nguồn lực đó vào budget, không chỉ số row transform; không sửa tệp nền để vượt commit/metadata của bảng.

### 16.4. DataOps và dependency/lineage

Lưu source snapshot/log scope, rule/reference version, checkpoint/lineage, chunk/operation, output revision và consumer/publication scope. Người khác cần giải thích được candidate nào được tạo từ dữ kiện nào.

Quản lý owner cho live, backfill, nguồn, sink và sản phẩm. Cảnh báo live SLO hoặc retention phải có đường tác động được, không chỉ một biểu đồ backfill percent complete.

Automation có thể theo dõi, giảm tốc hoặc chạy bước đã được phép trong phạm vi. Không tự bỏ changes, chuyển latest, xóa state hoặc overwrite scope ngoài kế hoạch để làm backfill kết thúc nhanh.

## 17. Tình huống nghiệm thu kế hoạch

Các ca dưới là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả đã chạy. Mỗi ca cần input/baseline, ownership, lịch thao tác, expected output và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Snapshot C trong lúc live tiếp tục | Baseline/cutoff nối được log, không trộn các thời điểm tùy ý |
| A2 update sau C | Candidate giữ 170000 v2, không bị C hạ lại 150000 |
| A4 delete sau C | Không sống lại từ snapshot v1; delete control còn đủ |
| A5 insert sau C | Catch-up không chỉ lọc initial keys |
| A3 đổi business date | Gỡ đóng góp ngày 02, thêm đúng ngày 01, không duplicate key |
| Target cũ thiếu A1 | Backfill sửa được key không có live event mới |
| Candidate C bị publish muộn | Revision/coordination phát hiện chưa bắt kịp D |
| Changes tới sau barrier | Có đường buffer/ownership/state đúng để xử lý tiếp |
| Sửa aggregate nhưng primary/state cũ | Test batch tiếp theo phát hiện regression, không chỉ check ngay cutover |
| Chunk retry/partial output | Không nhân row/aggregate hoặc coi file tồn tại là complete |
| Snapshot token hết hạn | Không đọc current remainder rồi gọi tất cả là C |
| Sink commit timeout | Unknown outcome được xác minh, retry không ghi trùng/rollback mới |
| Backfill dùng hết tài nguyên | Throttle/pause theo live SLO/budget trước khi mất khả năng phục vụ |
| Capture/log retention thấp | Kế hoạch bảo vệ hoặc dừng/recovery, không bỏ phần changes cần |
| Rollback khi live đã tiến | Không trỏ về output/state stale như thể vẫn cùng cutoff |
| Metric thiếu scope/mẫu cũ | Không đánh zero mismatch/READY giả |

Oracle tại D là A1 100000/A2 170000/A3 220000 ở ngày 01, A5 80000 ở ngày 02, A4 DELETE v2, tổng 570000/count 4. Chỉ đạt 500000 của C hoặc 470000 của live trên target thiếu A1 đều chưa đạt mục tiêu.

Các ca/phase capacity giả định không là số đo của ví dụ dữ liệu; không cộng chúng vào amount hay coi thời gian lý tưởng là deadline thực. Kiểm thử hữu hạn không thay bảo đảm engine/sink hoặc chứng minh mọi lịch lỗi/đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Scope và ảnh hưởng

Business scope, input cutoff và write scope của backfill khác nhau thế nào? Vì sao partition cũ không tự là scope tách biệt với live?

Nếu sản phẩm cần snapshot nhất quán toàn dataset, một publication pointer chỉ cho hai ngày lịch sử có đủ không?

### Bài 2: Baseline C

Snapshot C có những key/version/date/amount nào, totals hai ngày và toàn scope bao nhiêu? Đích cũ thiếu/cũ ở đâu và tổng bao nhiêu?

Vì sao không dùng current target đang sai làm nguồn có thẩm quyền cho toàn candidate?

### Bài 3: Catch-up tới D

Tính candidate sau từng change 501–504. Active key set, delete-state, totals/count tại D là gì?

Nếu chỉ replay các key đã có tại C, key nào bị bỏ và total sai có thể còn bao nhiêu? Vì sao A3 phải tác động cả ngày cũ và mới?

### Bài 4: Chiến lược ghi

Vì sao overwrite candidate C sau live D có thể làm mất changes mới dù snapshot C đầy đủ? Count bằng bốn ở cả C/D có đủ chứng minh đúng không?

Trong điều kiện row-version/delete guard của mục 13, merge rows C vào target live D thiếu A1 quyết định từng key thế nào? Aggregate tuyệt đối từ C có được ghi theo luôn không?

### Bài 5: Handover và state

Nêu các việc cần có để candidate D tiếp tục an toàn từ 505. Nếu live đã drain tới cutoff H lớn hơn D, có được rewind live về D để khớp candidate không?

Sửa một bảng daily total mà state engine/primary vẫn thiếu A1 có thể gây lỗi gì về sau?

### Bài 6: Capacity planning

Trong mô hình tài nguyên độc lập, bulk 30000000 units ở 2500/giây tốn bao lâu? Changes mới 500/giây trong phase đó tạo backlog bao nhiêu?

Replay 2000/giây trong khi nguồn vẫn 500 cần bao lâu để bắt kịp, tổng hai phase lý tưởng là bao nhiêu? Nếu replay không lớn hơn incoming thì sao?

### Bài 7: Evidence và recovery

Chunk có output file đã đủ chứng minh complete không? Snapshot C hết hạn giữa chừng có được đọc phần còn lại từ current source rồi giữ tên C không?

Nêu evidence/metric cần để bảo vệ live và kết thúc backfill. Vì sao không sửa checkpoint live hoặc thay missing metric bằng 0 để tạo cảm giác tiến độ đã đủ?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Business scope là hai ngày/key/metric cần sửa; input cutoff là snapshot/log prefix cần bao phủ; write scope là nơi/version writer được phép thay. Late changes, delete và row move có thể vào partition cũ nên không tự disjoint. Một pointer scope nhỏ không tự tạo cùng cutoff cho ngoài scope; yêu cầu toàn dataset cần coordination/phạm vi công bố tương ứng.

**Bài 2:** C có A1 v1 100000/A2 v1 150000 ngày 01, A3 v2 200000/A4 v1 50000 ngày 02. Mỗi ngày 250000/count 2, tổng 500000/count 4. Đích cũ thiếu A1 và A3 còn v1 180000; total 380000/count 3. Dùng nó làm authority sẽ tiếp tục giữ thiếu/cũ thay vì repair theo nguồn đủ.

**Bài 3:** Totals lần lượt 520000, 470000, 550000, 570000; ngày/count theo bảng oracle. D active A1/A2/A3 ở ngày 01 là 490000/count 3; A5 ngày 02 là 80000/count 1; A4 DELETE v2. Lọc initial keys bỏ A5 80000, có thể chỉ còn 490000/count 3. A3 rời ngày 02 và vào ngày 01 nên phải loại ảnh cũ và thêm ảnh mới cùng một business key.

**Bài 4:** C thiếu update/delete/insert/move sau nó, nên overwrite có thể hạ A2/A3, hồi sinh A4 và mất A5. Count bốn không nhận diện key set/version/date sai. Row merge có guard chèn A1 thiếu, bỏ incoming cũ của A2/A3/A4 và giữ A5 không có trong C; target thành 570000 trong tình huống. Aggregate C 250000/250000 vẫn stale và không được ghi mù lên D; state/derived output cần cùng scope/cutoff hợp lệ.

**Bài 5:** Cần ownership/fence/drain, candidate/state/progress đúng D, output commit/checks, đường giữ changes sau D, publication và live owner đọc state đúng rồi tiếp tục. Nếu actual handover H lớn hơn D, mở rộng candidate/reconcile theo protocol, không rewind live để bỏ phần mới. Daily table đúng nhưng primary/engine state cũ có thể bị lần live sau tính lại thành thiếu A1; phải xử lý state mà writer thật dùng.

**Bài 6:** Bulk 12000 giây = 3 giờ 20 phút. Backlog 6000000 units. Khả năng thu hẹp 1500 units/giây nên catch-up 4000 giây = 1 giờ 6 phút 40 giây; tổng 16000 giây = 4 giờ 26 phút 40 giây, chưa overhead/validation/handover. Replay bằng incoming giữ backlog, thấp hơn làm tăng; cần thay năng lực/kế hoạch, không bỏ changes.

**Bài 7:** File tồn tại có thể là partial/orphan, cần scope/cutoff/manifest/validation/commit evidence. Snapshot hết hạn cần procedure baseline/recovery đúng, không trộn current rows dưới nhãn C. Theo dõi live freshness/errors/resources, source/raw retention, chunk/frontier/candidate state, sink unknown/conflict, ownership và publication với sample age. Sửa checkpoint live hoặc thay metric thiếu bằng 0 có thể che dữ liệu chưa làm và phá đường tiếp tục, không chứng minh hoàn tất.

## 20. Ghi nhớ

Backfill an toàn cần vừa sửa phần cũ vừa giữ phần mới. Snapshot đầy đủ tại C vẫn có thể sai khi ghi đè sau changes live tới D; source cutoff, catch-up, ownership và state tiếp tục phải được phối hợp.

Chạy riêng chưa đồng nghĩa cô lập dữ liệu/tài nguyên. Giữ checkpoint/namespace và ngân sách rõ, kiểm chứng candidate trước publication, rồi theo dõi changes sau handover để pipeline live không ghi lùi hoặc mất phần repair vừa thực hiện.