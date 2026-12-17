# Lựa chọn append, merge, upsert hoặc thay thế partition

Một lần tải tăng dần không chỉ cần tìm dữ liệu thay đổi. Nó còn phải ghi đích theo đúng nghĩa của thay đổi đó. Append một ảnh đơn hàng mới có thể giữ cả ảnh cũ; upsert không xử lý delete có thể để bản ghi đã xóa sống mãi; thay cả partition bằng một batch delta có thể xóa nhầm những khóa không thay đổi.

Lựa chọn cơ chế ghi cần dựa trên grain, identity, loại input, tính đầy đủ của phạm vi và đường phục hồi. Bài này so sánh append, upsert, MERGE và partition replacement trong warehouse/lakehouse, với SQL, Spark, dbt và vận hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt hành vi ghi với tên lệnh/API của nền tảng.
- Chọn append cho dữ liệu bất biến hoặc upsert/merge cho state thay đổi.
- Xử lý version, duplicate, delete và bản cũ phát lại.
- Xác định khi nào một snapshot đủ để thay partition.
- Tính affected scope khi bản ghi đổi partition key.
- Thiết kế retry, ownership, checkpoint và công bố để dữ liệu không mất hoặc nhân sau sự cố.

Các con số và code trong bài là minh họa logic, không là benchmark hay bảo đảm mặc định của một engine. Cú pháp ghi cụ thể và phạm vi atomicity phải được xác minh ở nền tảng triển khai.

## 2. Xác định dữ liệu muốn giữ trước khi chọn cách ghi

### 2.1. Raw/history khác current state

Một bảng raw có thể cần giữ mọi delivery để điều tra. Event history chuẩn hóa có thể giữ mỗi event logic một lần. Current state chỉ cần ảnh mới nhất có thẩm quyền của từng entity theo hợp đồng.

Cùng input có thể được append vào raw và dùng upsert ở current table. Đây là hai mục đích khác nhau, không phải một cơ chế đúng còn cơ chế kia sai cho mọi trường hợp.

### 2.2. Delta khác snapshot đầy đủ

Delta nói những key/field/operation nào thay đổi trong phạm vi thu thập. Key không xuất hiện trong delta thường chỉ nghĩa không có thay đổi được đưa vào batch, không tự nghĩa nó đã bị xóa.

Snapshot đầy đủ của một phạm vi có thể dùng sự vắng mặt làm bằng chứng xóa nếu hợp đồng nguồn, cutoff và coverage thực sự bảo đảm điều đó. Phải ghi phạm vi đầy đủ là toàn bảng hay một tập partition cụ thể.

### 2.3. Key phải độc lập với thuộc tính có thể đổi

Nếu entity được nhận diện bằng order_id trong source/tenant, ngày nghiệp vụ có thể là thuộc tính dùng partition vật lý nhưng không tự là một phần business identity.

Upsert theo `(order_id, business_date)` trong khi date có thể đổi có thể tạo hai ảnh của cùng entity. Cần tách business key, version và storage partitioning.

### 2.4. Input có đủ thứ tự/thẩm quyền không

Source version theo key có thể quyết định ảnh mới hơn. Timestamp/offset mới hơn không tự thay version nếu nguồn có replay, clock skew hoặc correction hồi tố.

Nếu input không có một quy tắc chọn trạng thái có thẩm quyền, tên lệnh MERGE không tự giải quyết conflict. Cần hợp đồng nguồn hoặc cơ chế phân xử được xác nhận.

## 3. Bốn lựa chọn có phạm vi khác nhau

| Lựa chọn | Hành vi chính | Điều kiện/câu hỏi trọng tâm |
|---|---|---|
| Append | Thêm row/record mới vào representation đang giữ | Row có thực sự là phát sinh mới; retry được nhận diện thế nào? |
| Upsert | Chèn key mới hoặc cập nhật key hiện có theo quy tắc | Business key/version đúng; delete và bản cũ xử lý ra sao? |
| MERGE | Lệnh/giao thức match nguồn–đích để thực hiện các nhánh ghi được hỗ trợ | Match condition, uniqueness, action và scope có đúng nghĩa không? |
| Thay partition | Thay nội dung một phạm vi partition bằng tập mới | Tập mới có đầy đủ mọi key cần giữ và công bố có atomic không? |

Upsert là một semantics; MERGE có thể là một cách hiện thực upsert cùng delete hoặc hành vi khác. Không coi chúng là hai sản phẩm hoàn toàn loại trừ nhau.

Một MERGE chứa phép cộng delta không tự idempotent. Một overwrite không tự là một full refresh đúng. Đọc điều kiện và phạm vi thực thi, không quyết định từ tên hàm.

## 4. Bộ dữ liệu có cập nhật, xóa và chuyển partition

### 4.1. Hợp đồng của tình huống

Có nguồn SHOP_A, tenant T01. Current state có một key entity theo source/tenant/order_id. Version tăng theo từng order; UPSERT mang ảnh đủ các trường của projection, DELETE loại khỏi tập ACTIVE và giữ mốc xóa.

Amount là VND nguyên. DELETE không diễn tả hoàn tiền; bài chỉ tính giá trị ACTIVE hiện hành. Không có currency khác, schema lỗi hoặc giao dịch nguyên tử liên order trong bộ chuẩn.

Storage partition của bảng active minh họa dùng business_date. Business date có thể đổi mà order_id vẫn là cùng entity.

### 4.2. Current state trước batch

| Order | Version | Business date | Amount, VND | Status |
|---|---:|---|---:|---|
| K1 | 1 | 2026-06-15 | 100000 | ACTIVE |
| K2 | 1 | 2026-06-15 | 200000 | ACTIVE |
| K3 | 1 | 2026-06-16 | 50000 | ACTIVE |
| K5 | 1 | 2026-06-15 | 80000 | ACTIVE |
| K6 | 1 | 2026-06-16 | 40000 | ACTIVE |

Có năm key ACTIVE, tổng 470000 VND. Ngày 15 có 380000/count 3; ngày 16 có 90000/count 2.

### 4.3. Batch delta theo thứ tự dòng

| Dòng | Order | Version | Operation | Business date trong dữ kiện | Amount, VND |
|---|---|---:|---|---|---:|
| B1 | K1 | 2 | UPSERT | 2026-06-15 | 120000 |
| B2 | K2 | 2 | DELETE | 2026-06-15, vị trí cũ cần loại | Trống |
| B3 | K4 | 1 | UPSERT | 2026-06-16 | 70000 |
| B4 | K3 | 2 | UPSERT | 2026-06-15, ngày mới | 60000 |
| B5 | K1 | 2 | UPSERT | 2026-06-15 | 120000 |
| B6 | K2 | 1 | UPSERT | 2026-06-15 | 200000 |

B5 lặp cùng K1 v2/nội dung. B6 là bản cũ K2 v1 đến sau delete v2; nó không được làm K2 ACTIVE lại. K5/K6 không có trong delta vì không đổi, không phải vì bị xóa.

Date ở DELETE là dữ kiện vị trí cũ của bài, không phải một row active mới. Nếu nguồn thực không đưa old partition, có thể cần lookup state đích/metadata phù hợp để xác định affected scope.

### 4.4. Kết quả current đúng

| Order | Version cuối | Business date | Amount, VND | Tính vào ACTIVE? |
|---|---:|---|---:|---|
| K1 | 2 | 2026-06-15 | 120000 | Có |
| K2 | 2 | Vị trí cũ 2026-06-15 được kiểm soát | Không có amount active | Không, giữ DELETE v2 |
| K3 | 2 | 2026-06-15 | 60000 | Có |
| K4 | 1 | 2026-06-16 | 70000 | Có |
| K5 | 1 | 2026-06-15 | 80000 | Có |
| K6 | 1 | 2026-06-16 | 40000 | Có |

Active còn năm key K1/K3/K4/K5/K6, tổng 370000 VND. Canonical version control có thể biết sáu key, trong đó K2 đã xóa.

Theo partition: ngày 15 là `120000 + 60000 + 80000 = 260000`, count 3; ngày 16 là `70000 + 40000 = 110000`, count 2.

### 4.5. Net change để đối soát

```text
K1: +20000
K2: -200000 khỏi ACTIVE
K4: +70000
K3: +10000 và chuyển ngày, không tạo entity thứ hai
K5/K6: không đổi
Net amount = -100000
470000 - 100000 = 370000 VND
```

Đây là phép kiểm tra tổng state, không phải chỉ thị phải ghi đích bằng một phép cộng delta duy nhất. Cơ chế ghi vẫn cần giữ key/version/date/delete đúng.

## 5. Chuẩn bị staging trước khi ghi

### 5.1. Giữ raw và phân loại operation

Giữ input gốc cùng source/batch/delivery metadata phù hợp. Chuẩn hóa key, version, operation, business date và amount theo hợp đồng.

DELETE amount trống không được chuyển thành UPSERT amount 0. Bản cũ mới được nhận không tự là version mới. Một operation chưa hiểu cần pending/conflict/error policy, không được bỏ ngầm.

### 5.2. Tạo một quyết định hiệu lực cho mỗi key

Trong batch, K1 có hai bản cùng v2/nội dung nên chỉ một hiệu ứng. K2 có v2 DELETE và v1 UPSERT nên v2 quyết định state mới nếu phù hợp với version đã biết ở đích.

Sau đối chiếu với baseline, các effective changes là:

```text
K1 v2 UPSERT 120000 ngày 15
K2 v2 DELETE
K3 v2 UPSERT 60000 ngày 15
K4 v1 UPSERT 70000 ngày 16
```

K5/K6 không là effective changes và phải còn nếu đích là current state.

### 5.3. Không dùng ROW_NUMBER để che conflict

Nếu có hai record cùng key/version nhưng amount/date/operation khác nhau, chọn một row bất kỳ theo timestamp/row order có thể giấu lỗi nguồn. Cần conflict detection trước khi giảm còn một row/key.

ROW_NUMBER hoặc MAX version có thể là thành phần kỹ thuật sau khi quy tắc conflict đã rõ. Chúng không tự tạo quyền quyết định rằng payload nào đúng.

### 5.4. So cả version đích

Một source row cao nhất trong batch vẫn có thể thấp hơn version đang ở sink do backfill/replay. Effective changes phải tôn trọng version control đích hoặc một cutoff/snapshot protocol tương ứng.

Nếu target đã giữ K2 DELETE v2, batch chỉ có K2 UPSERT v1 thì không được xóa mốc rồi coi đó là key mới. Giữ delete-state đủ cho phạm vi replay được hỗ trợ.

## 6. Khi append là lựa chọn phù hợp

### 6.1. Dữ liệu bất biến hoặc raw/history

Append có thể phù hợp cho raw deliveries, event history đã có identity hoặc fact phát sinh độc lập không được cập nhật tại chỗ. Cần phân biệt record mới với retry/replay.

Với input state changes của bài, có thể append batch vào log/raw rồi dựng current state bằng logic version riêng. Không đọc mọi ảnh append như một tập order hiện hành.

### 6.2. Append không tự xử lý current update/delete

Nếu append cả sáu dòng delta vào năm row baseline rồi SUM amount như current, có thể thấy 1040000 VND khi bỏ qua amount trống của delete. Số đó chứa ảnh cũ, ảnh mới, duplicate và stale; nó không là tổng ACTIVE 370000.

Ngay nếu đã giảm batch về các upsert hiệu lực K1/K3/K4 rồi chỉ append ba row, baseline cũ vẫn còn K1/K2/K3. Tập đó chưa loại bản cũ hoặc delete K2.

### 6.3. Retry của append cần identity

Một lần append có thể commit nhưng tiến trình chết trước khi lưu progress. Retry cần event/output/operation identity và cơ chế sink phù hợp nếu yêu cầu không có bản sao ngoài hợp đồng.

Chỉ đặt một cột ID không tự ngăn hai writer cùng append. Nếu raw chủ ý giữ mọi delivery, count raw có thể tăng; bảng business duy nhất cần semantics khác.

### 6.4. History và current có thể cùng tồn tại

Giữ log/history để audit/rebuild, đồng thời có current projection phục vụ tra cứu. Chúng là hai representation của cùng nguồn, không cộng amount giữa hai bảng thành một chỉ tiêu mới.

Retention/history completeness và state/delete protection cần được thiết kế cho từng mục đích. Append một phần delta cũng chưa tự là full history của nguồn.
## 7. Upsert theo business key và version

### 7.1. Hành vi cần đạt

Upsert chèn K4 mới và cập nhật K1/K3 hiện có. K3 vẫn là một order dù ngày chuyển từ 16 sang 15. K2 cần đường delete/version-control riêng hoặc được biểu diễn trong canonical state có cờ xóa.

Một triển khai chỉ hỗ trợ insert/update không tự đáp ứng toàn bộ batch có delete. Phải chọn thêm cơ chế loại active và bảo vệ mốc xóa hoặc thu hẹp hợp đồng đầu vào một cách rõ ràng.

### 7.2. Áp ảnh thay thế, không cộng ảnh mới

K1 phải thành amount 120000, không phải 100000 + 120000. K3 phải thành 60000, không phải 50000 + 60000.

Nếu phép tính là delta nghiệp vụ thật, cần hợp đồng khác cùng operation identity để chống replay. Không tự biến mọi amount incoming thành delta chỉ vì đang tải tăng dần.

### 7.3. Delete và stale replay

Sau K2 DELETE v2, bản K2 v1 ở B6 không được ACTIVE lại. Nếu row active đã bị xóa vật lý, nơi kiểm soát version vẫn phải giữ dữ kiện cần để phân xử.

Một upsert theo key nhưng không có version/cutoff guard có thể lấy bản tới sau làm thắng, trái kỳ vọng bộ này. Thời điểm nhận và thứ tự dòng không thay source authority.

### 7.4. Partial update cần semantics khác ảnh đầy đủ

Bộ chuẩn dùng ảnh đủ cho projection. Nếu nguồn chỉ gửi patch, field không xuất hiện không tự là NULL/xóa. Cần quy tắc áp patch, thứ tự và dependency để không mất thuộc tính không đổi.

Upsert một patch như một row đầy đủ có thể làm amount/date hoặc field khác bị null ngoài ý muốn. Thiết kế phải ghi rõ loại payload, không suy từ tên operation.

## 8. MERGE là công cụ hiện thực, không là lời hứa tự động

### 8.1. Match theo identity đúng

Match condition cần dùng source/tenant/order_id của bộ. Không thêm business_date vào identity nếu date có thể đổi và source vẫn coi đó là cùng order.

Nếu thêm date, K3 mới ngày 15 có thể không match K3 cũ ngày 16, dẫn tới insert ảnh mới mà giữ ảnh cũ. Một lệnh chạy thành công vẫn có thể tạo hai active rows cho cùng key.

### 8.2. Pseudo-SQL cho canonical state

Ví dụ sau diễn tả các nhánh của một target giữ cả row đã xóa. Cần điều chỉnh cú pháp/type/transaction theo engine, không coi là script đã chạy:

```sql
MERGE INTO order_state AS t
USING stage_effective AS s
ON  t.source_system = s.source_system
AND t.tenant_id = s.tenant_id
AND t.order_id = s.order_id

WHEN MATCHED
 AND s.version > t.last_version
 AND s.op = 'UPSERT'
THEN UPDATE SET
    last_version = s.version,
    business_date = s.business_date,
    amount_vnd = s.amount_vnd,
    is_deleted = false

WHEN MATCHED
 AND s.version > t.last_version
 AND s.op = 'DELETE'
THEN UPDATE SET
    last_version = s.version,
    amount_vnd = NULL,
    is_deleted = true

WHEN NOT MATCHED
 AND s.op = 'UPSERT'
THEN INSERT (
    source_system, tenant_id, order_id,
    last_version, business_date, amount_vnd, is_deleted
)
VALUES (
    s.source_system, s.tenant_id, s.order_id,
    s.version, s.business_date, s.amount_vnd, false
)

WHEN NOT MATCHED
 AND s.op = 'DELETE'
THEN INSERT (
    source_system, tenant_id, order_id,
    last_version, business_date, amount_vnd, is_deleted
)
VALUES (
    s.source_system, s.tenant_id, s.order_id,
    s.version, s.business_date, NULL, true
);
```

Trong nhánh matched delete, date cũ có thể còn trong row control; active reader phải lọc is_deleted. Nhánh delete key chưa active giữ mốc version thay vì coi không có row nghĩa là không cần bảo vệ.

Nếu old date chưa biết cho một delete key mới, cần schema/control design cho phép giữ identity/version mà không phát minh một active partition date. Không đưa row control đó vào tổng active.

### 8.3. Cùng version phải được kiểm tra trước/cùng giao thức ghi

Pseudo-SQL chỉ cập nhật version lớn hơn; nó chưa tự báo mọi conflict cùng version. Cần đối chiếu cùng key/version mà khác operation/date/amount có nghĩa, giữa batch và cả target, theo một cơ chế nhất quán.

Nếu precheck chạy rồi có writer khác thay target, kết quả kiểm tra có thể cũ. Ownership/isolation/conditional write phải phù hợp, không chỉ kiểm tra một lần rồi ghi vô điều kiện.

### 8.4. Source cần một quyết định/key cho phạm vi MERGE

Nhiều record source cùng match một target có thể bị engine từ chối hoặc tạo hành vi ngoài ý định tùy công cụ. Staging phải bảo đảm rule giảm version/conflict rõ, không dựa vào thứ tự engine tình cờ chọn.

B5 duplicate và B6 stale trong batch là dữ kiện để kiểm chứng bước này. Không xóa chúng khỏi raw trước khi đã ghi lý do/mapping nếu cần audit.

### 8.5. Không dùng absence của delta để xóa target

Một nhánh kiểu “target không có trong source thì delete”, nếu nền tảng hỗ trợ, chỉ đúng khi source đầy đủ trong một scope được xác nhận. Stage delta không có K5/K6 không có nghĩa chúng bị xóa.

Ngay khi giới hạn target vào hai ngày 15/16, source vẫn chỉ có changes của K1/K2/K3/K4. Giới hạn partition làm nhỏ phạm vi tác động nhưng chưa làm stage thành full snapshot.

## 9. Thay partition bằng snapshot đầy đủ

### 9.1. Điều kiện cốt lõi

Partition replacement phù hợp khi có một tập mới đầy đủ cho phạm vi partition và một cách commit/công bố đúng. Nó có thể đơn giản hóa việc thay nhiều row, delete hoặc correction theo kỳ, tùy nền tảng và workload.

Tập mới phải chứa cả key không thay đổi còn cần giữ. Những key vắng chỉ được hiểu theo hợp đồng snapshot/cutoff, không theo việc writer không nhận chúng trong delta.

### 9.2. Candidate đầy đủ của bộ chuẩn

Cho active representation, hai partition mới phải là:

```text
2026-06-15:
  K1 v2 120000
  K3 v2 60000
  K5 v1 80000

2026-06-16:
  K4 v1 70000
  K6 v1 40000
```

K2 không có trong active candidate vì đã xóa. Mốc DELETE v2 của nó vẫn phải được giữ trong version-control representation phù hợp, hoặc trong canonical staging có row control; không mất mốc chỉ vì active snapshot không chứa K2.

### 9.3. Cách tạo candidate khi input chỉ là delta

Có thể cần đọc baseline ở một mốc nhất quán, xác định effective changes theo version, áp chúng để dựng ảnh mới đầy đủ của affected partitions, rồi kiểm chứng và replace/công bố.

Mã giả:

```text
Chọn baseline/snapshot target và ownership hợp lệ
Đối chiếu batch với version control để có effective changes
Xác định old và new affected partitions
Giữ các baseline rows trong scope không bị thay bởi effective changes
Thêm các upsert ảnh mới hợp lệ; loại active rows có delete hợp lệ
Giữ/update delete-version evidence theo giao thức
Kiểm tra candidate đầy đủ, unique key và totals
Commit/công bố replacement theo phạm vi được hỗ trợ
```

Một anti-join theo changed keys chỉ đúng sau khi đã xác định thay đổi có hiệu lực. Không remove target v3 vì batch chỉ có incoming v1 rồi insert lại bản cũ.

### 9.4. Delta-only overwrite làm mất dữ liệu

Nếu dùng chỉ ba upsert hiệu lực K1/K3/K4 làm toàn nội dung hai partition, ngày 15 còn 180000, ngày 16 còn 70000, tổng 250000.

Thiếu K5 80000 và K6 40000, tổng mất 120000 so với expected 370000. Batch đã được dedup/version-filter đúng vẫn chưa đủ để overwrite partition: vấn đề là completeness của scope.

### 9.5. Empty partition cần được biểu diễn rõ

Nếu mọi active row của một partition bị xóa/chuyển đi, candidate có thể không có row nào cho partition đó. Một writer chỉ nhìn “những partition có row mới” có thể không biết cần xóa partition cũ.

Cần explicit affected-scope/manifest hoặc cơ chế được hỗ trợ để diễn tả replacement rỗng. Không suy việc không có file/row output tự làm dữ liệu cũ biến mất.

## 10. Bản ghi đổi partition key

### 10.1. Union phạm vi cũ và mới

K3 trước batch ở ngày 16, sau batch ở ngày 15. Affected scope từ thay đổi này gồm cả hai ngày, dù ảnh mới chỉ mang ngày 15.

Có thể lấy old partition từ before image, change metadata hoặc lookup target nhất quán theo key. Thiếu dữ kiện phải được giải quyết trong kế hoạch đọc/ghi; không tự giả old date bằng new date.

### 10.2. Không chỉ chèn ở ngày mới

Nếu K3 mới được ghi vào partition ngày 15 nhưng bản K3 v1 ở ngày 16 còn active, entity bị đếm hai lần. Unique key cần được kiểm tra ở scope business, không chỉ uniqueness trong từng partition vật lý.

Ngược lại, remove bản cũ trước khi ảnh mới được bảo vệ có thể làm K3 tạm mất khỏi sản phẩm. Cần transaction hoặc publication version phù hợp nếu reader không được thấy trạng thái trung gian.

### 10.3. Hai partition ghi riêng có thể cho trạng thái trộn

Trong bộ chuẩn, nếu reader thấy ngày 15 mới trước khi ngày 16 được thay, tổng có thể là `260000 + 90000 = 350000`, gồm ảnh cũ của ngày 16. Nếu thấy ngày 16 mới trước, tổng có thể là `380000 + 110000 = 490000`.

Cả hai không phải snapshot trước batch 470000 hoặc sau batch 370000. Đây là rủi ro nếu hai ghi độc lập được reader nhìn thấy giữa chừng; một nền tảng có commit atomic bao phủ đúng phạm vi có thể ngăn trạng thái đó theo bảo đảm của nó.

Nếu không có atomic scope cần thiết, staging/manifest/product version chỉ được công bố khi đủ tập là một hướng phải thiết kế cùng reader. Không chỉ đặt một file marker mà reader vẫn đọc dữ liệu đang ghi.

### 10.4. Partition pruning không được loại mất match cần thiết

Có thể dùng affected partitions để giảm scan theo khả năng engine. Nhưng chỉ dùng range ngày mới có thể bỏ target cũ ở ngoài range khi key di chuyển hoặc correction hồi tố.

Tối ưu match/pruning phải bảo toàn tập target có thể bị ảnh hưởng. Business identity vẫn là key hợp đồng, không phải cột dễ prune nhất.

## 11. Idempotency, retry và checkpoint

### 11.1. Thử lại cùng batch phải có nghĩa rõ

Nếu sink đã commit nhưng progress còn cũ, batch có thể chạy lại. Với current state của bộ, version/delete guard phải giữ kết quả 370000, không nhân K4 hoặc làm K2 sống lại.

Append cần event/output identity nếu không muốn delivery lặp thành fact mới. Merge/upsert cần assignment/operation/version rules; replacement cần cùng candidate/cutoff cùng khả năng chống writer cũ.

### 11.2. Cùng tên phương thức không có cùng idempotency

`SET amount = incoming.amount` theo version khác với `SET amount = amount + incoming.delta`. Phép cộng cần bảo vệ số lần áp theo operation identity/version/giao thức phù hợp.

Một overwrite cùng nội dung có thể không đổi ảnh cuối khi không có writer mới hơn. Nhưng overwrite snapshot cũ sau snapshot mới có thể rollback dữ liệu dù mỗi lần ghi riêng đều thành công.

### 11.3. Operation identity và output revision

Giữ source scope/cutoff, batch/lineage theo khả năng engine, rule/schema version và output intent/revision cần để xác minh retry. Cùng token nhưng khác nội dung không được tự coi là duplicate.

Batch ID có thể chỉ duy nhất trong một checkpoint lineage; xóa checkpoint hoặc tạo lineage mới có thể đổi nghĩa token. Source/entity idempotency và recovery plan cần tính cả reset/rebuild.

### 11.4. Không tiến progress trước hiệu ứng được bảo vệ

Staging upload hoặc send write chưa là sink commit. Chỉ advance apply checkpoint khi hiệu ứng theo hợp đồng đủ bền vững, hoặc khi durable intent/staging thật sự bảo vệ đường hoàn tất còn lại và progress được đặt tên đúng ranh giới.

Nếu checkpoint là engine stateful, còn phải khôi phục operator state tương ứng. Thấy target đã có batch không cho phép chỉ skip input rồi ghép offset mới với state cũ.

## 12. Khóa phạm vi và dữ liệu không xuất hiện

### 12.1. Snapshot đầy đủ luôn có scope

Một ảnh đầy đủ ngày 15 không chứng minh gì về key ngày 16. Một snapshot đã lọc region/store cũng không tự đầy đủ cho cả partition chỉ theo ngày.

Lưu scope filter, source cutoff, expected/observed coverage và điều kiện hoàn tất. Absence chỉ được diễn giải như xóa trong phạm vi được nguồn xác nhận đủ.

### 12.2. Target filter không làm source bớt thiếu

Thêm `target.business_date IN (...)` vào một write có thể giới hạn nơi tác động. Nó không thêm K5/K6 bị thiếu khỏi source delta.

Để replace đúng, cần nguồn đầy đủ hoặc candidate được dựng từ baseline nhất quán cùng effective changes. Không lấy một predicate tối ưu chi phí làm bằng chứng completeness.

### 12.3. Late update và correction ảnh hưởng kỳ cũ

Một batch hôm nay có thể sửa business date cũ hoặc di chuyển row giữa các partition. Chỉ đọc/ghi “ngày mới nhất” có thể bỏ thay đổi bắt buộc.

Một lookback window có thể là chiến lược được chấp nhận nếu có giới hạn muộn/đối soát rõ, nhưng không bảo đảm mọi correction tùy ý. Cần affected keys/partitions, CDC metadata hoặc đường rebuild/reconciliation phù hợp.

### 12.4. Không tự suy DELETE từ chất lượng lỗi

Key không parse được, payload lỗi hoặc một file chưa tới không có cùng nghĩa với key đã được nguồn xác nhận xóa. Giữ pending/quarantine và trạng thái chưa đủ thay vì dùng absence để làm target sạch hơn.

Source snapshot thiếu một phần do lỗi kết nối không được dùng như ảnh đầy đủ để overwrite. Cần điều kiện hoàn tất trước bước công bố có tác động lớn.
## 13. Writer song song và thời điểm công bố

### 13.1. Một batch đúng vẫn có thể bị writer khác ghi đè

Hai job có thể đọc cùng baseline, tính hai candidate và commit theo thứ tự khác dự kiến. Writer cũ ghi snapshot muộn có thể làm mất thay đổi của writer mới.

Cần ownership/lease/fencing, optimistic condition, transaction/isolation hoặc protocol sink phù hợp với phạm vi. Một lease ở orchestrator không tự ngăn request ngoài đang bay nếu đích không kiểm tra điều kiện đó.

### 13.2. Row version và output revision bảo vệ hai cấp

Source version theo order giúp ngăn K2 v1 thắng delete v2 hoặc ảnh K3 cũ ghi đè v2. Revision/cutoff của whole partition/product giúp ngăn một snapshot cũ overwrite scope mới.

Một conditional row merge không tự làm hai bảng commit cùng lúc. Một publication version cũng không thay source version nếu input có bản cũ ở vị trí transport mới.

### 13.3. Chia phạm vi writer phải thật sự không xung đột

Chia theo partition có thể hữu ích, nhưng row đổi date chạm cả scope cũ/mới. Hai worker nghĩ mình chỉ sở hữu một ngày có thể cùng tác động cùng entity qua di chuyển.

Xác định ownership theo affected scope/key và giao thức chuyển giao phù hợp. Không coi filter ngày là bằng chứng hai writer không thể chạm cùng business state.

### 13.4. Đích ghi xong khác sản phẩm sẵn sàng

Current data, aggregate, audit hoặc downstream cache có thể có tiến độ khác. Applied batch thành công chưa tự là mọi report đã được công bố cùng cutoff.

Nếu dùng staging/manifest, reader phải chỉ dùng output version đạt điều kiện. Một cờ READY viết riêng không tự ngăn reader đọc một partition cũ lẫn một partition mới nếu kiến trúc không ràng buộc đường đọc.

## 14. Khung lựa chọn chiến lược

### 14.1. Câu hỏi theo thứ tự

```text
1. Đầu ra cần raw/history, fact bất biến hay current state?
2. Input là event/delta, patch, ảnh theo key hay snapshot scope đầy đủ?
3. Có key, source version và delete semantics đủ không?
4. Row có thể đổi partition key hoặc có correction kỳ cũ không?
5. Nền tảng hỗ trợ atomicity/isolation/commit nào ở phạm vi cần?
6. Retry/restart/reset có giữ identity và nguồn replay đủ không?
7. Chi phí đọc/ghi và mục tiêu freshness có phù hợp không?
8. Consumer sẽ được công bố version/cutoff nào?
```

Không bỏ các câu hỏi semantics để chọn phương thức chỉ từ một benchmark throughput.

### 14.2. Bảng gợi ý theo tình huống

| Tình huống | Hướng để xem xét | Điều phải bổ sung/xác minh |
|---|---|---|
| Raw deliveries/audit vận hành | Append | Identity, retention và cách phân biệt delivery với event |
| Fact bất biến có ID ổn định | Append có chống lặp phù hợp | Duplicate/conflict và reset/replay semantics |
| Sparse state updates theo key | Upsert/MERGE theo version | Delete, uniqueness, conflict và target matching |
| CDC có update/delete | State merge cùng version/delete control | Bản cũ phát lại không phục hồi key đã xóa |
| Full snapshot của vài partition | Partition replacement hoặc scope sync phù hợp | Completeness, explicit empty scope và atomic publication |
| Nhiều thay đổi/correction trong kỳ | Rebuild candidate và thay scope nếu phù hợp | Baseline/cutoff nhất quán, row move, chi phí và replay |
| Source/key/authority chưa rõ | Giữ raw và hoàn thiện contract trước current write | Không có tên lệnh nào tự sửa thiếu semantics |

Đây là khung suy xét, không phải bắt buộc một lựa chọn duy nhất. Một pipeline có thể append raw, merge current và định kỳ reconcile/rebuild một scope có kiểm chứng.

### 14.3. Hybrid phải có trách nhiệm rõ

Nếu luồng live merge còn backfill replace partition, cả hai cần phối hợp quyền ghi/cutoff. Backfill từ ảnh cũ không được overwrite live mới mà không có kế hoạch reconcile.

Mỗi output có checkpoint/identity phù hợp; không dùng một scalar tiến độ chung cho capture, apply và publication nếu chúng có commit riêng.

### 14.4. Chi phí thực phụ thuộc layout và engine

MERGE sparse changes có thể vẫn scan/rewrite nhiều dữ liệu theo cách nền tảng tổ chức bảng. Partition replacement có thể cần đọc/ghi lại mọi row trong scope dù chỉ vài key đổi.

Xem key distribution, pruning, file/layout/index theo khả năng engine, số affected partitions, conflict, transaction size và tác vụ bảo trì. Không khẳng định một chiến lược luôn chỉ tốn tỷ lệ đúng bằng số record thay đổi.

### 14.5. Materialization không làm đổi nghĩa

Chọn một phương thức ghi nhanh hơn chỉ hợp lệ khi nó vẫn đạt contract. Nếu phải thay freshness, scope, approximation hoặc khả năng correction để giảm chi phí, công bố thay đổi đó như một phần sản phẩm.

Một pipeline ghi ít row hơn bằng cách bỏ delete/bản lỗi không phải một tối ưu giữ cùng semantics.

## 15. Đối soát trước và sau ghi

### 15.1. Kiểm tra staging

Với bộ chuẩn, cần giải thích:

```text
Input delta rows: 6
Key có effective changes: 4, gồm K1/K2/K3/K4
B5: duplicate cùng K1 v2/nội dung
B6: stale K2 v1 dưới delete v2
Unchanged keys phải giữ: K5/K6
Affected active partitions: ngày 15 và ngày 16
```

Bản staging một row/key không tự chứng minh snapshot scope đầy đủ. Kiểm tra count/grain và completeness là hai điều riêng.

### 15.2. Kiểm tra current target

Expected active key set là `{K1, K3, K4, K5, K6}`. K3 chỉ có một ảnh active ở ngày 15; K2 không active và control vẫn giữ delete version 2.

Baseline và final đều có năm key ACTIVE, nên count không đổi chưa tự chứng minh đúng. Cần so key set, version, amount, date và delete evidence.

### 15.3. SQL kiểm tra aggregate

Với canonical state có cờ xóa, query logic có thể là:

```sql
SELECT
    business_date,
    COUNT(*) AS active_count,
    SUM(amount_vnd) AS active_amount_vnd
FROM order_state
WHERE source_system = 'SHOP_A'
  AND tenant_id = 'T01'
  AND is_deleted = false
GROUP BY business_date;
```

Expected: ngày 15 count 3/amount 260000; ngày 16 count 2/amount 110000. Tổng active count 5, amount 370000.

Nếu dùng active table riêng, query theo representation tương đương. Không cộng row control đã delete hoặc trộn raw/history vào current aggregate.

### 15.4. Kiểm tra uniqueness xuyên partition

```sql
SELECT
    source_system,
    tenant_id,
    order_id,
    COUNT(*) AS active_rows
FROM order_state
WHERE is_deleted = false
GROUP BY source_system, tenant_id, order_id
HAVING COUNT(*) > 1;
```

Expected không có key active trùng. Kiểm tra chỉ trong từng business_date có thể bỏ sót K3 bị giữ ở cả ngày 15/16.

Canonical version control cũng cần đúng grain và operation/version mới nhất theo hợp đồng. Không dùng MAX(version) ở một nhóm trùng để che hai row active sai.

### 15.5. Invariants và scope evidence

Đối chiếu net amount -100000, untouched K5/K6, partition totals và source/target cutoff. Tổng khớp chưa thay kiểm tra key/date; hai lỗi có thể bù nhau.

Với replacement, giữ manifest affected partitions và bằng chứng candidate đủ, bao gồm trường hợp rỗng. Với merge/upsert, giữ effective-change rules và commit evidence. Với append, giữ record/event identity và cách chống lặp đúng mục đích.

### 15.6. Metadata một lần ghi

Có thể giữ những thông tin sau trong hệ thống vận hành phù hợp:

```text
Pipeline/run/operation identity và checkpoint lineage nếu áp dụng
Source mode: delta hoặc snapshot, scope/cutoff thực tế
Rule/schema/version authority và conflict policy
Target base revision và output revision
Business key cùng partition scheme
Old/new affected partitions
Staging completeness evidence
Expected/observed key counts, sums và pending
Sink commit/unknown status, ownership và publication state
```

Không cần một format duy nhất, nhưng các field phải có nghĩa và nguồn evidence. Đừng điền `snapshot_full = true` chỉ vì staging đã được ghi thành công.

## 16. SQL, Spark, dbt, lakehouse và DataOps

### 16.1. SQL và khả năng write của dialect

Xác minh cú pháp/action, unique constraints, null matching, multi-match behavior, transaction/isolation và scope được hỗ trợ. Không sao chép pseudo-SQL rồi suy mọi engine có cùng semantics.

Match condition và source reduction phải theo contract. Một error về multiple source matches là tín hiệu cần kiểm tra grain/conflict, không chỉ thêm MAX để query chạy.

### 16.2. Spark và checkpoint/sink

Khi dùng Spark hoặc engine batch/streaming khác, hiểu source position, operator state, batch identity và sink commit protocol của chế độ thực tế. Một chức năng ghi append/merge bên trong task không tự bao phủ mọi retry/side effect.

Nếu batch đã commit nhưng checkpoint cũ, recovery cần ngăn hiệu ứng lặp và giữ state engine đúng mốc. Không reset checkpoint hoặc đổi token tùy ý để vượt lỗi.

Partition overwrite theo dữ liệu hiện có cần đặc biệt kiểm tra old partition/empty scope. Tên chế độ “dynamic” không thay bằng chứng snapshot đầy đủ.

### 16.3. dbt và model incremental

Một model incremental cần grain/unique key, source change detection, strategy và delete/correction semantics tương thích với adapter/nền tảng. Tên chiến lược được hỗ trợ khác nhau theo môi trường.

`unique_key` hoặc một điều kiện timestamp không tự nhận diện mọi delete, stale row hoặc chuyển partition. Những gì source không đưa vào delta cũng không tự bị xóa ở target.

Nếu chỉ lọc ngày nghiệp vụ mới hơn lần chạy trước, K3 đổi ngày hoặc correction kỳ cũ có thể bị bỏ. Cần affected keys/partitions/cutoff cùng đường rebuild/reconcile phù hợp.

### 16.4. Lakehouse table protocol

Ghi qua engine/giao thức bảng/catalog tương thích cho append, update, delete và snapshot publication. Một commit bảng có thể có khả năng riêng; không giả mọi định dạng có transaction nhiều bảng hoặc cùng operation ID.

Không sửa/xóa trực tiếp tệp nền để mô phỏng merge/overwrite mà bỏ metadata bảng. Reader cần tuân thủ snapshot/version đúng để không thấy file cũ, duplicate hoặc delete bị bỏ.

Nếu nhiều output tables cùng tạo một sản phẩm, thiết kế cutoff/publication phù hợp. Một partition data mới commit chưa tự làm summary/audit downstream đủ.

### 16.5. DataOps và lifecycle

Lưu source contract, business key/version, partition scheme, write strategy và owner. Khi đổi chiến lược, đánh giá replay, checkpoint, schema/layout và consumer impact, không chỉ thay một flag.

Theo dõi input/effective/stale/duplicate/conflict, affected scope, commit latency/errors, retry, pending, target uniqueness và publication freshness. Metric thiếu phải là không biết, không là zero mismatch.

Retention cần giữ đủ raw, version/delete state và commit evidence cho recovery/restore đã cam kết. Lag 0 không tự cho phép xóa mốc chống bản cũ phát lại.

## 17. Tình huống nghiệm thu

Các ca dưới là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả thực nghiệm đã chạy. Mỗi ca cần input, baseline, scope/rule, lịch thao tác, expected output và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Append cùng record do retry | Raw/business identity được xử lý đúng mục đích, không nhân fact ngoài hợp đồng |
| B5 duplicate | K1 chỉ có hiệu ứng v2 một lần |
| B6 stale sau delete | K2 không ACTIVE lại, mốc delete v2 còn đủ |
| Cùng key/version khác payload | Conflict không bị ROW_NUMBER/MAX chọn tùy ý |
| Upsert ảnh thay thế | K1 = 120000, K3 = 60000, không cộng nguyên ảnh mới vào ảnh cũ |
| Key gồm date sai | Test phát hiện K3 active ở hai partition |
| Delta-only replacement | K5/K6 không bị mất hoặc ca sai được phát hiện qua coverage/key |
| Snapshot đầy đủ scope | Candidate giữ untouched rows và delete đúng phạm vi |
| Partition trở thành rỗng | Explicit scope làm dữ liệu cũ được loại theo contract |
| Hai partition commit không đồng thời | Reader không được công bố trạng thái trộn nếu sản phẩm yêu cầu nhất quán |
| Sink commit rồi checkpoint cũ | Replay giữ final active 370000, không nhân/rollback state |
| Writer snapshot cũ commit muộn | Ownership/revision ngăn overwrite output mới |
| Restore sink/checkpoint lệch mốc | Recovery phối hợp state/ledger/cursor/source đúng phạm vi |
| Correction kỳ cũ | Affected partitions gồm cả old/new, không chỉ ngày mới nhất |
| Source snapshot thiếu một phần | Không overwrite như full scope hoặc đánh READY giả |

Bộ chuẩn cuối có active K1 v2 120000, K3 v2 60000 ngày 15, K4 v1 70000 ngày 16, K5 v1 80000 và K6 v1 40000, tổng 370000/count 5. K2 chỉ còn control DELETE v2, không active.

Các representation raw/history/current và các ca sai không được cộng vào một tổng business. Kiểm thử hữu hạn không thay bảo đảm engine/sink hoặc chứng minh mọi lịch lỗi/đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Chọn theo semantics

Vì sao cùng batch có thể append vào raw nhưng không được đọc toàn bộ append như current state? Upsert và MERGE khác nhau ở cấp khái niệm nào?

Một lệnh tên MERGE hoặc overwrite có tự bảo đảm idempotency/completeness không?

### Bài 2: Tính kết quả chuẩn

Từ baseline và sáu dòng delta, xác định effective change của mỗi key. K5/K6 không có trong batch có nghĩa gì?

Tính current active cuối, delete-state, total/count và totals hai partition. Vì sao count active bằng năm cả trước/sau chưa đủ đối soát?

### Bài 3: Duplicate, stale và conflict

B5 khác B6 về lý do bỏ hiệu ứng thế nào? Nếu thêm một record cùng K1 v2 nhưng amount khác, có được chọn bản nhận sau bằng ROW_NUMBER không?

Vì sao xóa row active K2 mà không giữ version-control có thể làm B6 sai?

### Bài 4: Replacement completeness

Nếu stage chỉ có ba upsert hiệu lực rồi thay hai partition bằng chúng, final total là bao nhiêu và mất những key nào?

Chỉ thêm target filter ngày 15/16 có giải quyết việc source delta thiếu không? Khi nào absence trong source có thể dùng làm bằng chứng xóa?

### Bài 5: Partition move

K3 chuyển ngày 16 sang 15. Affected scope phải có những ngày nào, và vì sao match theo order_id/date có thể để hai row active?

Nếu reader thấy partition ngày 15 mới/ngày 16 cũ, total có thể là bao nhiêu? Nếu ngược lại thì sao? Cần ranh giới commit/publication nào để không lộ trạng thái trộn khi hợp đồng yêu cầu?

### Bài 6: Retry và ownership

Sink đã commit batch, checkpoint còn cũ. Replay cần giữ những invariant nào? Vì sao một ảnh partition cũ overwrite sau ảnh mới vẫn có thể sai dù overwrite cùng một scope là thao tác hợp lệ?

Nếu giữ state engine ngoài sink, có được chỉ skip input đã có ở target mà không dựng lại state tương ứng không?

### Bài 7: Incremental model và bằng chứng

Một model chỉ đọc business_date lớn hơn lần chạy trước có thể bỏ loại thay đổi nào? Cần source mode/cutoff, key/version và affected-scope metadata nào?

Nêu các kiểm tra cần trước khi công bố để phân biệt mất untouched rows, duplicate key xuyên partition, stale resurrection và dữ liệu chưa đủ.

## 19. Gợi ý tự đối chiếu

**Bài 1:** Raw giữ deliveries/evidence; current cần một ảnh có thẩm quyền theo key/version và delete. Append mọi ảnh chưa loại state cũ. Upsert là hành vi insert/update theo key; MERGE là công cụ/lệnh có thể hiện thực nhiều nhánh theo khả năng nền tảng. Tên lệnh không tự nói source đầy đủ, match đúng hoặc retry an toàn; điều kiện và giao thức mới quyết định.

**Bài 2:** K1 v2 upsert 120000, K2 v2 delete, K3 v2 upsert 60000 ngày 15, K4 v1 upsert 70000 ngày 16. K5/K6 không đổi và phải giữ. Final active K1/K3/K4/K5/K6, K2 delete v2; tổng 370000/count 5. Ngày 15 260000/count 3, ngày 16 110000/count 2. Count không đổi có thể che K2 chưa xóa, K4 thiếu hoặc key khác mất/thừa; cần tập key/version/date/amount.

**Bài 3:** B5 là cùng K1 v2/nội dung, duplicate; B6 là K2 v1 cũ hơn delete v2, stale. Cùng key/version khác amount là conflict cần thẩm quyền giải quyết, không chọn tùy ý. Nếu quên mốc xóa, B6 có thể được coi là key mới và ACTIVE lại; transport mới không đồng nghĩa source version mới.

**Bài 4:** Delta-only overwrite còn K1 120000, K3 60000 và K4 70000, tổng 250000. Mất K5 80000/K6 40000, thiếu 120000. Target filter chỉ hạn scope tác động, không thêm source rows bị thiếu. Absence chỉ là bằng chứng xóa trong snapshot thực sự đầy đủ, với scope/cutoff/coverage được xác nhận và protocol phù hợp.

**Bài 5:** Cả ngày 16 cũ và ngày 15 mới bị ảnh hưởng. Date không là business identity của K3 nên thêm nó vào match có thể tạo new row mà giữ old row. Ngày 15 mới/ngày 16 cũ cho 350000; ngày 15 cũ/ngày 16 mới cho 490000, đều là trạng thái trộn của ví dụ. Cần atomic commit đúng phạm vi hoặc staging/manifest/version publication với reader tuân thủ nếu không được phép thấy khoảng đó.

**Bài 6:** Giữ key/version/delete, không cộng ảnh hoặc delta lần nữa, K3 một active row ngày mới, K5/K6 còn, final 370000/count 5 cùng output scope đúng. Snapshot cũ có thể rollback dữ liệu mới nếu thiếu base/revision/ownership guard. State engine cũng phải tới phạm vi input tương ứng; target đã có batch không cho phép ghép offset mới với state cũ.

**Bài 7:** Có thể bỏ update/delete/correction ở kỳ cũ hoặc row đổi partition. Cần biết delta/snapshot scope, cutoff, source/entity identity/version, old/new partition và snapshot completeness/commit evidence. Kiểm tra effective-change/conflict rules, untouched keys, global key uniqueness, delete-state, partition totals/count, source coverage, checkpoint/sink consistency và điều kiện publication; không chỉ SUM cuối hoặc job RUNNING.

## 20. Ghi nhớ

Chọn cách ghi từ nghĩa input và đầu ra: append cho representation cần thêm record, upsert/merge cho state theo key, replacement khi có ảnh đầy đủ của scope. Tên chiến lược không thay hợp đồng identity, version, delete và completeness.

Delta không tự là snapshot; partition key không tự là business key. Giữ old/new affected scope, retry/ownership và evidence công bố để cập nhật tăng dần không làm mất key không đổi hoặc giữ lại ảnh cũ sau khi dữ liệu đã thay.