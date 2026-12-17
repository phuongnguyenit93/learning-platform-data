# Xử lý cập nhật hồi tố, dữ liệu bị xóa và lịch sử thay đổi

Một record mới đến không nhất thiết chỉ ảnh hưởng kỳ mới. Nguồn có thể sửa giá trị có hiệu lực từ tuần trước, xóa một thực thể từ một ngày đã qua hoặc phát lại một phiên bản cũ ở vị trí transport mới. Nếu pipeline chỉ đọc ngày nghiệp vụ mới nhất rồi upsert một row hiện hành, lịch sử và các chỉ tiêu liên quan có thể tiếp tục sai.

Xử lý tăng dần cần biết điều gì được sửa, có hiệu lực trong khoảng nào, hệ thống biết thay đổi lúc nào và những output nào phải được tính lại. Bài này trình bày cách giữ current state, lịch sử và mốc xóa trong warehouse/lakehouse, với SQL, Spark, dbt và thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt thời gian hiệu lực, thời điểm ghi nhận và thứ tự thay đổi nguồn.
- Chọn current overwrite, lịch sử interval hoặc lịch sử hai trục thời gian theo câu hỏi sản phẩm.
- Áp một sửa hồi tố bằng cách chia/đóng các interval đúng phạm vi.
- Xử lý delete, tombstone, nguồn thiếu record và bản cũ phát lại mà không làm mất lịch sử cần thiết.
- Xác định affected keys/periods để tải tăng dần và sửa aggregate đúng.
- Đối soát replay, temporal joins, checkpoint và publication bằng evidence có scope.

Dữ liệu bên dưới là giả định học tập tự chứa. Các bảng là oracle logic, không phải kết quả chạy một hệ thống thật hoặc API bắt buộc của một nền tảng.

## 2. Ba trục thường bị gộp thành một cột thời gian

### 2.1. Thời gian hiệu lực nghiệp vụ

`valid_from`/`valid_to` diễn tả khoảng mà một giá trị được nguồn có thẩm quyền quy định có hiệu lực. Một giá được xác nhận hôm nay có thể áp dụng từ một ngày cũ.

Biên của bài dùng `[valid_from, valid_to)`: start được tính, end không được tính. Không trừ một mili giây để tạo end giả; độ chính xác thời gian của engine có thể khác.

### 2.2. Thời gian hệ thống biết dữ kiện

`known_at` hoặc system/recorded time diễn tả lúc một thay đổi được hệ thống dữ liệu ghi nhận theo định nghĩa đã chọn. Nó trả lời “tại mốc đó ta đang biết lịch sử như thế nào”.

Mốc này không mặc định là thời điểm nghiệp vụ xảy ra, thời điểm source transaction commit hoặc timestamp của mọi bản replay. Cần đặt tên và nguồn timestamp rõ.

Nếu replay cùng một sự kiện đã biết, một lần tiếp nhận mới không tự làm lịch sử “lần đầu biết” bị viết lại. Có thể giữ delivery/replay metadata riêng.

### 2.3. Version/sequence của nguồn

Version hoặc sequence theo key có thể quyết định quyền chỉnh sửa/thứ tự command theo hợp đồng. Nó khác offset transport và khác valid time.

Một command version cao hơn có thể chỉ sửa một interval quá khứ, không thay mọi thời điểm hiện tại/tương lai của entity. Cần hiểu scope của command, không chỉ lấy MAX version rồi dùng giá trị của nó ở mọi ngày.

### 2.4. Hai câu hỏi lịch sử khác nhau

```text
Theo đầy đủ dữ kiện mới nhất, giá có hiệu lực ngày D là gì?
Theo những gì đã biết tại mốc K, giá được hiểu cho ngày D là gì?
```

Hai câu trả lời có thể khác nhau khi có hồi tố mà vẫn đúng theo hợp đồng. Một cột `updated_at` chung không tự trả lời được cả hai.

## 3. Chọn cách giữ lịch sử theo nhu cầu

| Mô hình | Có thể trả lời | Giới hạn cần hiểu |
|---|---|---|
| Current overwrite | Ảnh hiện hành theo quy tắc đã chọn | Không tự giữ các giá trị đã bị thay hoặc cách hiểu cũ |
| Valid-time history | Giá trị có hiệu lực theo từng interval, theo kiến thức hiện tại | Nếu sửa trực tiếp lịch sử, có thể mất cách hiểu trước khi sửa |
| Bitemporal history | Hiệu lực nghiệp vụ và lịch sử hệ thống biết dữ kiện | Cần quản lý hai khoảng thời gian, cardinality và revision đúng |
| Event/command journal | Các thay đổi cùng identity/source version/raw | Query current/history cần logic dựng lại; journal phải đủ phạm vi |
| Snapshot theo kỳ | Ảnh ở các mốc đã chụp | Không tự có mọi thay đổi giữa các mốc hoặc mọi effective time |

Một hệ thống có thể giữ journal/raw, materialized valid-time/bitemporal table và current projection riêng. Chúng là nhiều representation của cùng nguồn, không phải các fact độc lập để cộng chung.

Không phải mọi bảng cần bitemporal. Chọn từ yêu cầu audit/as-of/correction và chi phí. Nhưng nếu sản phẩm phải giải thích số liệu trước/sau hồi tố, không xóa bằng chứng đó bằng một overwrite không có kế hoạch giữ history.

## 4. Tình huống lịch giá có hồi tố và xóa

### 4.1. Hợp đồng tự chứa

Có nguồn SHOP_A, tenant T01, product P1. Price là VND nguyên cho một đơn vị. Valid dates là ngày nghiệp vụ tại offset +07:00; start/end là các biên ngày đã được nguồn xác định.

Nguồn phát các command có version tăng theo P1. Mỗi command chỉ có tác dụng trong valid interval đã khai báo; version là thứ tự quyền sửa lịch, không là lệnh thay giá cho mọi ngày.

Không có nhiều currency, key tái sử dụng, schema lỗi hoặc command mâu thuẫn trong bộ chuẩn. Cùng command/version/nội dung được replay không tạo thay đổi nghiệp vụ mới.

### 4.2. Bốn command

K1–K4 là nhãn mốc known_at để viết bảng gọn; chúng ánh xạ tới thời điểm cụ thể ở bảng:

| Mốc | Known at, +07:00 | Source version | Command | Valid scope | Giá/trạng thái |
|---|---|---:|---|---|---|
| K1 | 2026-06-01 09:00 | 1 | Thiết lập giá nền | [2026-06-01, mở) | ACTIVE 100000 |
| K2 | 2026-06-12 09:00 | 2 | Đổi giá từ ngày 10 | [2026-06-10, mở) | ACTIVE 120000 |
| K3 | 2026-06-15 09:00 | 3 | Sửa hồi tố một khoảng | [2026-06-05, 2026-06-10) | ACTIVE 110000 |
| K4 | 2026-06-19 09:00 | 4 | Ngừng hiệu lực/xóa logic | [2026-06-18, mở) | DELETED, không có giá active |

“Mở” là không có end theo hợp đồng của ví dụ. K4 là xóa logic có ngày hiệu lực đã được cung cấp; không phải việc đoán ngày xóa từ một row biến mất.

### 4.3. Những điều không được suy thêm

Version 3 mới hơn version 2 nhưng chỉ sửa ngày 05 đến trước ngày 10. Nó không làm giá sau ngày 10 thành 110000. Version 4 ngừng hiệu lực từ ngày 18, không xóa quyền tra cứu giá trước đó.

Ngày biết K2 là 12/06 khác ngày hiệu lực 10/06. Ngày biết K3 là 15/06 khác valid_from 05/06. Đừng thay valid_from bằng ingest date rồi gọi kết quả là lịch sử đã hồi tố.

## 5. Lịch hiệu lực sau từng mốc biết

### 5.1. Sau K1

```text
[06-01, mở): ACTIVE 100000
```

Các ngày rút gọn đều thuộc tháng 06/2026. Trước 06-01, bộ không cung cấp lịch giá; đó là chưa có coverage được biết trong ví dụ, không tự là giá 0.

### 5.2. Sau K2

```text
[06-01, 06-10): ACTIVE 100000
[06-10, mở):    ACTIVE 120000
```

Command có hiệu lực từ ngày 10 chia lịch nền. Một phép lưu history đúng không để cả hai row mở cùng match ngày 12.

### 5.3. Sau K3

```text
[06-01, 06-05): ACTIVE 100000
[06-05, 06-10): ACTIVE 110000
[06-10, mở):    ACTIVE 120000
```

Giá ngày 07 theo kiến thức mới là 110000. Giá ngày 12 vẫn 120000. Sửa một interval quá khứ không tự là upsert current scalar price = 110000.

### 5.4. Sau K4

```text
[06-01, 06-05): ACTIVE 100000
[06-05, 06-10): ACTIVE 110000
[06-10, 06-18): ACTIVE 120000
[06-18, mở):    DELETED, không có active price
```

Ngày 17 còn giá 120000; đúng ngày 18 đã thuộc trạng thái DELETED theo biên nửa mở. NULL price ở row DELETED khác một giá 0 hợp lệ hoặc một ngày chưa có coverage.

### 5.5. Oracle vài phép tra cứu

| Valid date | Knowledge mốc | Kết quả |
|---|---|---|
| 2026-06-07 | K2, sau khi áp version 2 | ACTIVE 100000 |
| 2026-06-07 | K3, sau correction | ACTIVE 110000 |
| 2026-06-12 | K3 | ACTIVE 120000 |
| 2026-06-17 | K4 | ACTIVE 120000 |
| 2026-06-18 | K4 | DELETED, không active price |
| 2026-06-20 | K3 | Theo kiến thức lúc đó vẫn ACTIVE 120000 |
| 2026-06-20 | K4 | DELETED, không active price |

Các câu hỏi dùng cả valid date và knowledge mốc. Không so hai kết quả khác K rồi kết luận pipeline tính không nhất quán.

## 6. Áp correction bằng tách interval đúng phạm vi

### 6.1. Xác định các đoạn giao nhau

Ở K3, correction [06-05, 06-10) giao với row cũ [06-01, 06-10) giá 100000. Nó không giao phần hiệu lực [06-10, mở) giá 120000 vì end là exclusive.

Cần giữ phần ngoài correction: [06-01,06-05) vẫn 100000. Đoạn được sửa thành [06-05,06-10) giá 110000.

### 6.2. Mã giả cho chỉnh lịch hiện tại

```text
Xác minh source/key/command identity, version và valid scope
Kiểm tra duplicate cùng nội dung hoặc conflict cùng command/version
Đọc lịch của key tại baseline/ownership hợp lệ
Tìm các interval giao với valid scope cần sửa
Tách các phần bên trái/bên phải còn phải giữ
Áp nội dung mới đúng vùng có thẩm quyền
Giữ các interval không bị tác động
Kiểm tra overlap/gap/biên và source authority
Commit lịch mới cùng evidence/changed-scope theo giao thức đích
```

Nếu nhiều writer, read-then-write cần transaction/isolation/conditional revision tương ứng. Không giả một đoạn code nối DELETE/INSERT trong hai commit tự là lịch nhất quán.

### 6.3. Với bitemporal, còn phải giữ cách hiểu cũ

Ở K3, row từng thể hiện [06-01,06-10) 100000 được kết thúc system-time tại K3, không cần xóa khỏi mọi lịch sử. Các đoạn mới có system_from = K3 theo mô hình.

Đoạn [06-10,mở) 120000 không bị correction tác động có thể giữ system_from K2 cho tới khi K4 sửa nó. Không cần tạo một lịch sử giả rằng toàn bộ dữ kiện chỉ được biết từ K3.

### 6.4. Không dùng MAX source version làm giá cho mọi ngày

Một current projection theo ngày hôm nay cần lấy segment có hiệu lực tại ngày đó trong lịch đã dựng đúng. Lấy giá của command version 3 là 110000 để thay version 2 cho cả tương lai sẽ sai sau 06-10.

Nếu hệ khác dùng version mang nghĩa ảnh toàn bộ state chứ không là interval-edit command, quy tắc có thể khác. Phải dùng semantics nguồn thực, không áp một cách diễn giải version cho mọi payload.
## 7. Delete không phải một thao tác xóa mọi lịch sử

### 7.1. Xóa logic có hiệu lực

K4 quy định P1 ngừng active từ 06-18. Lịch active trước đó vẫn có nghĩa cho các truy vấn ngày 03, 07 hoặc 17. Chỉ giữ một row `P1 deleted` mà không có history sẽ không trả lời được các câu hỏi đó.

Một current projection tại ngày 20 có thể không có active P1, trong khi history table vẫn có các đoạn và command journal vẫn giữ mốc version 4. Count của những representation này không cần bằng nhau.

### 7.2. Xóa vật lý ở nguồn cần được diễn giải

CDC có thể cung cấp operation delete/key và dữ kiện liên quan. Một polling query chỉ lấy các row hiện còn có thể không thấy key đã bị xóa.

Nếu dùng so sánh snapshot để phát hiện missing key, cần snapshot đầy đủ đúng scope/cutoff. Vắng trong delta hoặc một extract lỗi không tự là bằng chứng delete.

Một lần phát hiện key không còn ở ngày 19 không tự chứng minh ngày hiệu lực xóa là 18. Bộ chuẩn đã cung cấp ngày 18; nguồn thực thiếu dữ kiện đó phải có policy/thẩm quyền giải quyết, không tự backdate theo suy đoán.

### 7.3. Delete marker/tombstone và version control

Transport có thể có marker rỗng theo giao thức. Marker đó không tự xóa business version control hoặc lịch sử được sản phẩm cần giữ.

Nếu xóa hết mốc version khi row active mất, một payload cũ có thể làm P1 active lại sai. Giữ identity/lifecycle/version và delete evidence đủ cho phạm vi replay/restore đã được cam kết.

### 7.4. Key được tạo lại là một trường hợp hợp đồng riêng

Nếu nguồn cho phép tái sử dụng cùng mã cho một vòng đời mới hoặc reset version sau restore, cần generation/lifecycle identity và bootstrap tương ứng. Không tự coi mọi version thấp sau delete là entity mới hợp lệ.

Ngược lại, một rule cấm mọi tái tạo chỉ từ key string có thể chặn một nghiệp vụ được nguồn cho phép. Quyết định cần thuộc contract, không phải một if mặc định không có namespace.

### 7.5. Chính sách xóa vật lý dữ liệu lịch sử

Một yêu cầu dọn/xóa vật lý theo chính sách dữ liệu là một workflow khác với business delete có hiệu lực. Phải xác định scope, owner, derivative/caches/backups liên quan và cách giữ evidence phù hợp mục tiêu được phép.

Không suy K4 buộc xóa mọi fact trước đó, cũng không khẳng định history luôn phải giữ vô hạn. Bài dùng retention/historical model theo nhu cầu đã nêu; lifecycle thực phải được quản trị riêng.

## 8. Biểu diễn bitemporal có thể đối soát

### 8.1. Hai cặp interval

Bảng có thể có:

```text
valid_from, valid_to       → hiệu lực nghiệp vụ
system_from, system_to     → thời gian kiến thức/phiên bản hệ thống
is_deleted, price_vnd      → trạng thái và giá nếu ACTIVE
source_value_origin       → nguồn dữ kiện tạo giá/trạng thái
materialization_revision  → thay đổi nào tạo representation interval này
```

`system_to` mở nghĩa row còn thuộc cách hiểu hiện tại của hệ thống. Nó không tự nghĩa giá đang active ở ngày hôm nay; phải xét valid interval và is_deleted.

### 8.2. Bảng lịch sử tham chiếu sau K4

Giá VND ở đây viết đầy đủ; các ngày valid rút gọn thuộc 06/2026. K1–K4 là những timestamp known_at đã định nghĩa ở phần dữ kiện.

| Row | Valid interval | Price/status | System interval | Nguồn giá/trạng thái |
|---|---|---|---|---|
| H1 | [06-01, mở) | ACTIVE 100000 | [K1, K2) | Command v1 |
| H2 | [06-01, 06-10) | ACTIVE 100000 | [K2, K3) | Giá từ v1, lịch được tách khi biết v2 |
| H3 | [06-10, mở) | ACTIVE 120000 | [K2, K4) | Command v2 |
| H4 | [06-01, 06-05) | ACTIVE 100000 | [K3, mở) | Giá từ v1, lịch được tách khi biết v3 |
| H5 | [06-05, 06-10) | ACTIVE 110000 | [K3, mở) | Command v3 |
| H6 | [06-10, 06-18) | ACTIVE 120000 | [K4, mở) | Giá từ v2, lịch được tách khi biết v4 |
| H7 | [06-18, mở) | DELETED, price NULL | [K4, mở) | Command v4 |

Có bảy row lịch sử của representation này. Tại knowledge K4, bốn row có system interval còn mở là H4–H7; ba đoạn active có giá và một đoạn DELETED.

Row H4 được tạo ở revision khi biết v3 nhưng giá trị 100000 có nguồn từ v1. Không trộn version của lần vật hóa với source authority của giá trị.

### 8.3. Query theo cả valid time và knowledge time

SQL logic, với cách bind parameter phù hợp engine:

```sql
SELECT
    product_id,
    price_vnd,
    is_deleted,
    source_value_origin
FROM price_history
WHERE source_system = 'SHOP_A'
  AND tenant_id = 'T01'
  AND product_id = 'P1'
  AND valid_from <= :valid_date
  AND (valid_to IS NULL OR :valid_date < valid_to)
  AND system_from <= :knowledge_at
  AND (system_to IS NULL OR :knowledge_at < system_to);
```

Giữ cả row DELETED trong kết quả trạng thái để phân biệt “đã biết không active” với “không có coverage”. Nếu chỉ lọc active rồi không thấy row, cần một đường metadata khác để giữ được sự phân biệt đó.

### 8.4. Hai loại overlap cần kiểm tra

Trong một knowledge slice đã chọn, cùng key và valid instant không được có hai trạng thái có thẩm quyền mâu thuẫn. Ở các knowledge intervals khác nhau, việc cùng valid date có giá khác là mục đích của bitemporal, không tự là duplicate.

Không chạy uniqueness chỉ theo key/valid_from mà bỏ system interval, hoặc query valid time nhưng quên knowledge filter rồi cộng mọi phiên bản lịch sử.

### 8.5. Tên `is_current` dễ gây mơ hồ

Nó có thể được hiểu là row còn mở system-time, segment active ở ngày hiện tại hoặc source version mới nhất. Ba nghĩa khác nhau trong bộ này.

Dùng field/predicate có nghĩa rõ như system_to mở, valid interval chứa ngày D và is_deleted = false theo contract. Một cờ tiện lợi cần được định nghĩa và kiểm chứng, không tự thay hai trục thời gian.

## 9. Thu thập tăng dần phải bắt được thay đổi hồi tố

### 9.1. Không chỉ lọc ngày hiệu lực mới

K3 được biết ngày 15 nhưng valid_from là ngày 05. Một extract chỉ lấy `valid_from` sau ngày hiệu lực lớn nhất đã đọc có thể bỏ command này.

Một rule chỉ chọn valid_from từ 06-08 trở đi cũng sẽ bỏ K3, dù nó là dữ kiện mới được ghi nhận. Lookback có thể là chiến lược hữu hạn có điều kiện, không phải bảo đảm cho mọi hồi tố tùy ý.

### 9.2. Dựa vào cơ chế change capture có hợp đồng

Có thể dùng log/CDC, source change sequence, modified_at có bảo đảm hoặc snapshot diff đầy đủ theo scope. Cần xác minh delete, timestamp tie, transaction/cutoff và lịch sử còn replay được.

Không mặc định mọi source updated_at đều được cập nhật cho mọi sửa hồi tố hoặc đều có độ phân giải/ordering đủ. Một field tên updated_at chưa tự tạo giao thức tải tăng dần đúng.

### 9.3. Source position khác effective date

Checkpoint input tiến theo nguồn/partition/sequence được hỗ trợ; affected business scope có thể ở nhiều ngày cũ. Cần lưu cả hai loại metadata.

Source offset lớn nhất không tự là ngày lịch sử đã được sửa đầy đủ. Trong nhiều partition, giữ vector/phạm vi đúng; không dùng MAX token khác namespace để xác định đầy đủ toàn nguồn.

### 9.4. Known time cần đúng chủ thể

Source commit time và thời điểm warehouse lần đầu biết event có thể khác. Nếu phải trả lời “nguồn biết khi nào” và “báo cáo của ta biết khi nào”, cần field và định nghĩa riêng.

Khi replay, giữ known-time gốc đã được xác nhận cho lịch sử kiến thức đang mô hình hóa, cùng delivery/materialized_at mới khi cần. Không tự đổi quá khứ hệ thống bằng một timestamp lấy tùy nơi cho đẹp.

## 10. Xác định affected keys và periods

### 10.1. Scope của correction K3

Valid range sửa là [06-05,06-10), key P1. Nếu fact/aggregate theo ngày hiệu lực, các ngày 05 tới 09 có thể bị ảnh hưởng; đúng ngày 10 không thuộc correction.

Nếu history table partition theo valid_from, việc đóng/tách row cũ từ 06-01 cũng có thể chạm partition lưu row đó. Input ingest partition ngày 15, history-storage scope và business-output scope không tự giống nhau.

### 10.2. Giữ before/after hoặc baseline đủ để tìm scope

Để biết những đoạn nào bị thay và output nào cần thu hồi, có thể cần lịch baseline, before metadata và command journal. Chỉ nhìn row mới valid_from 05 không tự biết mọi row cũ phải đóng/split.

Lấy scope từ một snapshot nhất quán và ownership hợp lệ. Nếu writer khác sửa lịch giữa lúc tính scope và lúc ghi, cần transaction/conditional revision hoặc cơ chế tương ứng.

### 10.3. Không rebuild toàn bộ khi có affected scope đủ

Có thể chỉ tính lại các key/interval/partition chịu tác động nếu đã chứng minh đủ coverage và dependency. Một aggregate tháng có thể cần recompute/điều chỉnh tháng đó dù command chỉ sửa vài ngày.

Tối ưu phải giữ đủ scope, không chỉ dùng ngày ingest hoặc ngày mới nhất. Nếu không có metadata đủ để thu hẹp an toàn, có thể cần một rebuild rộng hơn có kiểm chứng.

### 10.4. Cập nhật downstream phải thu hồi đóng góp cũ

Nếu một giá được sửa, output hiện hành phải thay đóng góp cũ bằng đóng góp mới hoặc dùng một changelog/delta có identity. Append một ảnh tổng mới rồi SUM cùng ảnh cũ sẽ nhân số.

Nếu dùng delta, replay cần không áp delta nhiều lần. Một MERGE có biểu thức cộng cũng chưa tự idempotent nếu thiếu operation/version/commit guard thích hợp.

## 11. Temporal join và giá trị tham chiếu bị restate

### 11.1. Factset độc lập được khai báo rõ

Có ba fact về số lượng đã sẵn sàng tại K2 trong ví dụ phụ, tất cả product P1. Metric minh họa là “giá trị tham chiếu theo lịch giá được chọn”, không phải hóa đơn hay doanh thu được tự sửa.

| Fact | Business date | Quantity |
|---|---|---:|
| F1 | 2026-06-03 | 2 |
| F2 | 2026-06-07 | 3 |
| F3 | 2026-06-11 | 1 |

Theo contract metric giả định, cùng factset được restate bằng lịch giá mới nhất cần dùng. Một hệ thống có hóa đơn/giá chốt thực tế có thể cần giữ amount đã ghi nhận và rule correction khác; không áp metric tham chiếu này vào đó bằng suy đoán.

### 11.2. Đối chiếu trước và sau K3

| Fact | Giá theo K2 | Giá trị theo K2 | Giá theo K3 | Giá trị theo K3 |
|---|---:|---:|---:|---:|
| F1 | 100000 | 200000 | 100000 | 200000 |
| F2 | 100000 | 300000 | 110000 | 330000 |
| F3 | 120000 | 120000 | 120000 | 120000 |
| Tổng | — | 620000 | — | 650000 |

Correction tăng metric tham chiếu 30000, chỉ do F2 nằm trong [06-05,06-10). K4 ngừng từ ngày 18 không làm ba fact trước ngày 18 mất khả năng tra giá; tổng theo lịch mới nhất vẫn 650000 cho factset này.

### 11.3. Đừng xóa fact vì reference hiện tại bị xóa

Một fact ngày 03 không biến mất chỉ vì P1 inactive từ ngày 18. Temporal join phải dùng ngày fact cùng knowledge scope theo metric contract, không chỉ lookup current active row.

Một fact sau ngày 18 không có active reference price ở lịch K4; cần trạng thái lookup/metric phù hợp. Không tự coi fact nguồn bị hủy hoặc gán price 0 nếu nguồn/nghiệp vụ chưa nói vậy.

### 11.4. Cardinality của temporal join

Một fact tại một valid date/knowledge slice cần match đúng trạng thái theo contract: không có coverage, một ACTIVE value, một DELETED state hoặc nhiều match do lỗi overlap. Đừng gộp các trạng thái đó bằng COALESCE price = 0.

Nếu lỗi để hai segment ACTIVE giá 100000 và 110000 cùng tồn tại cho [06-05,06-10), F2 có thể match hai row, đóng góp 300000 + 330000. Khi các phần khác giữ đúng, tổng thành 950000 thay vì 650000.

Tổng count fact gốc vẫn là ba không chứng minh join không nhân. Kiểm tra match count/key/interval sau join trước khi aggregate.

## 12. Replay, command cũ và dữ kiện chưa từng được nhận

### 12.1. Replay command đã biết

Nếu command v2 được giao lại sau K4 cùng nội dung, không được mở lại segment sau ngày 18 hoặc tạo một lần thay đổi nghiệp vụ mới. Journal/command identity và source authority cần nhận diện lần lặp.

Giữ raw/attempt metadata nếu cần, nhưng không viết lại known_at lần đầu thành thời điểm retry chỉ vì cùng command được xử lý lại.

### 12.2. Command cũ nhưng chưa từng nhận có thể cần cho history

Với payload interval-edit, chỉ giữ MAX version theo key rồi bỏ mọi command thấp hơn chưa biết có thể làm thiếu lịch sử hoặc một khoảng valid không chồng. Cần journal/reconciliation và thuật toán dựng lịch theo authority/scope phù hợp.

Đồng thời không để một command cũ ghi đè đoạn đã bị command mới hơn sửa/xóa. Có thể phải rebuild lịch của key từ tập command đã nhận và source order theo hợp đồng, thay vì apply cũ như current scalar.

Bộ chuẩn có version 1–4 theo thứ tự; trường hợp out-of-order command là một ca nghiệm thu riêng, không được tự đổi lịch dữ kiện chính.

### 12.3. Cùng identity/version khác payload là conflict

Nếu cùng command/version nhưng khác valid range, price hoặc operation có nghĩa, cần điều tra theo contract. Không chọn bản nhận sau hoặc tự tăng version trong consumer.

Một rule/parser version mới cũng không tự làm source command trở thành nghiệp vụ mới. Nếu re-materialize history, quản lý output/rule version và publication scope riêng.

### 12.4. Recovery cần state và evidence đồng bộ

Sink history có thể đã commit nhưng checkpoint còn cũ; replay phải không tạo thêm hiệu ứng/đóng interval nhiều lần sai. Nếu checkpoint đã tiến nhưng history restore về trước, phần sửa có thể không tự trở lại.

Phối hợp source/raw/journal, timeline state, operation ledger, checkpoint và output version. Dùng protocol engine/sink được hỗ trợ; không sửa một timestamp hoặc offset trong file state để ghép các mốc không tương thích.
## 13. Giao thức ghi và công bố correction

### 13.1. Chuẩn bị candidate trước khi thay lịch

Một quy trình logic có thể gồm:

```text
Nhận/giữ raw command và identity nguồn
Xác định valid scope cùng known-time có evidence
Đối chiếu duplicate/conflict và quyền sửa theo source contract
Đọc baseline timeline/revision nhất quán của key
Dựng candidate interval và affected-output metadata
Kiểm tra temporal invariants và oracle cần thiết
Commit history/control/operation evidence theo phạm vi sink hỗ trợ
Lưu apply progress khi hiệu ứng được bảo vệ đủ
Tính lại affected downstream hoặc giữ durable intent để thực hiện
Công bố output version theo điều kiện đầy đủ của sản phẩm
```

Nếu capture có thể tiếp tục sau raw durable, giữ capture progress riêng với apply/publication. Một command đã thấy trong journal chưa tự là history đã được cập nhật.

### 13.2. Đóng row cũ và mở row mới cần nhất quán

Tại K3, nếu đóng H2 rồi crash trước khi tạo H4/H5, query knowledge hiện tại có thể thiếu interval. Nếu tạo H4/H5 trước mà H2 vẫn mở, query có thể overlap.

Dùng transaction phù hợp hoặc staging/version publication mà reader tuân thủ. Không giả hai lệnh DELETE/INSERT hoặc UPDATE/INSERT độc lập luôn được nhìn như một thao tác atomic.

Với bitemporal, thao tác thường là kết thúc system interval của representation cũ và ghi representation mới theo thiết kế, không xóa sạch mọi evidence trước đó.

### 13.3. Correction intent và nhiều đích

History table có thể commit trước aggregate/report/index. Có thể cần durable intent/affected-scope metadata và tiến độ riêng của từng đích để hoàn tất phần còn lại.

Một checkpoint có thể khẳng định primary history cùng intent đủ bền vững, nhưng sản phẩm cần aggregate vẫn pending tới khi được cập nhật/công bố. Không dùng history commit làm cờ mọi output đã READY.

### 13.4. Phạm vi mở không nghĩa tính lại vô hạn

K4 có valid range tới tương lai mở. Với dữ liệu đã materialize, xác định key/periods/facts đang tồn tại và horizon sản phẩm đã cam kết; fact mới về sau lookup lịch đã sửa theo contract.

Không tạo một kế hoạch quét mọi ngày tương lai không giới hạn. Cũng không chỉ sửa ngày ingest 19 rồi bỏ các output từ ngày hiệu lực 18 trở đi trong scope đã có.

### 13.5. Writer cũ và snapshot cũ

Một worker cũ có thể còn request commit khi owner mới đã dựng lịch khác. Cần fencing/conditional revision/isolation hoặc cơ chế tương ứng để không ghi lại timeline cũ.

Version theo source command và revision của materialized output có vai trò khác. Một snapshot lịch cũ overwrite sau lịch mới có thể mất correction dù từng transaction riêng đã thành công.

## 14. Bất biến và phép kiểm tra lịch sử

### 14.1. Kiểm tra interval

Các điều kiện cần theo model:

- Start/end hợp lệ, end hữu hạn lớn hơn start.
- Cùng key tại một knowledge slice không có valid overlap mâu thuẫn.
- Coverage/gap được giải thích theo scope nguồn, không tự điền giá 0.
- Biên nửa mở được giữ nhất quán giữa ghi, query và temporal join.
- System intervals phản ánh đúng thời điểm kiến thức thay, không bị rewrite do retry.
- Delete state và giá ACTIVE không đồng thời có thẩm quyền ở cùng instant.

Có thể có engine hỗ trợ constraint/index temporal riêng, hoặc phải dùng phép kiểm tra/materialization khác. Không khẳng định một cú pháp constraint chung cho mọi warehouse/lakehouse.

### 14.2. Expected coverage tại K4

Lịch kiến thức hiện tại phủ [06-01,mở) bằng bốn đoạn kề nhau:

```text
[01,05) 100000 ACTIVE
[05,10) 110000 ACTIVE
[10,18) 120000 ACTIVE
[18,mở) DELETED
```

Không có gap giữa 05/10/18 và không có double match tại những biên đó. Trước ngày 01 vẫn là ngoài coverage được cung cấp, không phải một đoạn giá đã biết.

### 14.3. Count phụ thuộc grain

Trong representation bitemporal đã chọn: bốn source commands, bảy history rows H1–H7, bốn rows thuộc knowledge slice K4, ba valid segments có giá ACTIVE trong lịch K4.

Tại valid date 20 và knowledge K4, chỉ một trạng thái có thẩm quyền là DELETED, không có active price. Những số count khác nhau này không tự là lỗi mất/thừa.

Không SUM giá của mọi history row hoặc AVG mọi row interval rồi gọi là giá hiện tại. Một metric theo thời gian có thể cần duration weighting/horizon khác được định nghĩa rõ.

### 14.4. Oracle theo cả hai trục

Các test cần có ngày trước/sau correction, đúng valid boundary và knowledge trước/sau thay đổi. Ví dụ ngày 07 ở K2 là 100000 nhưng ở K3 là 110000; ngày 12 ở K3 vẫn 120000.

Đúng K3 theo system interval, H2 đã hết hiệu lực kiến thức và H4/H5 bắt đầu. Tương tự đúng ngày 18 ở K4 là DELETED. Chỉ thử một ngày hiện tại có thể bỏ lỗi quá khứ hoặc boundary.

### 14.5. Kiểm tra temporal join và aggregate

Trên factset F1–F3, tổng tham chiếu tại K2 là 620000; tại K3/K4 là 650000. Match count của mỗi fact cần được phân loại đúng, không chỉ SUM tổng cuối.

Nếu tổng khớp do một lỗi thiếu và một lỗi thừa bù nhau, key/interval lineage vẫn có thể sai. Giữ source command/reference segment liên quan tới từng output nếu cần giải thích.

## 15. Giám sát, retention và điều tra

### 15.1. Theo dõi phần hồi tố theo scope

Các tín hiệu hữu ích gồm command mới/duplicate/conflict, số key/interval bị sửa, khoảng cách giữa valid_from và known_at, affected partitions, pending/unresolved delete và temporal-overlap failures.

Theo dõi input capture, timeline apply và downstream publication riêng. Một log consumer bắt kịp không tự chứng minh lịch giá hoặc aggregate đã được sửa đủ.

### 15.2. Độ muộn nghiệp vụ khác processing latency

K3 có hiệu lực từ ngày 05 nhưng được biết ngày 15 theo dữ kiện. Khoảng hồi tố đó không tự là pipeline chậm mười ngày.

Muốn đo xử lý, cần timestamp nguồn/tiếp nhận/apply/publication có nghĩa và đồng hồ phù hợp. Không lấy valid_from để gọi mọi correction backdated là lỗi replication.

### 15.3. Điều tra theo command và revision

Khi giá lịch sử sai, ghi key, valid date, knowledge cutoff, command set/source authority, rule/reference version, output revision và query semantics. Xác định là source chưa gửi, capture bỏ, apply conflict, temporal join sai hay downstream chưa restate.

Không chỉ sửa một current scalar price cho màn hình đúng mà để interval/history còn mâu thuẫn. Chọn affected scope và repair có evidence.

### 15.4. Retention phải giữ đường rebuild lịch sử

Raw/journal, source positions, checkpoint/state, operation ledger và reference/rule versions có thể cần cùng nhau. Một snapshot hiện tại không tự tái tạo mọi giá trước đây hoặc mọi thời điểm hệ thống từng biết.

Nếu chỉ bắt đầu thu dữ liệu hôm nay từ một current snapshot, không tự bịa lịch sử trước đó. Có thể ghi initial known state cùng giới hạn coverage hoặc cần một nguồn history khác được xác nhận.

Cleanup cần xét audit/replay/restore đã cam kết. Lag 0 một lần không cho biết có thể xóa mọi command/delete marker/historical evidence; giữ vô hạn mọi dữ liệu cũng không thay một policy có owner.

### 15.5. Tối ưu representation có giới hạn

Có thể coalesce các interval kề nhau cùng giá/trạng thái nếu model cho phép và không mất provenance cần thiết. Chỉ cùng price chưa tự đủ nếu boundary/source authority hoặc history of knowledge cần được giữ.

Index/layout/partition theo key hoặc thời gian cần phục vụ query/rebuild thực. Đừng đổi time semantics để giảm số row mà không công bố thay đổi hợp đồng.

### 15.6. Metric thiếu không là lịch sử đã đúng

Nếu không lấy được apply revision, source scope hoặc temporal-check results, thể hiện không biết trạng thái hiện tại. Không thay missing bằng zero conflicts hoặc COMPLETE.

Giữ label metric có scope hợp lý; chi tiết key/command/raw ở log/trace có kiểm soát thay vì một time series cho mọi entity vô hạn.

## 16. SQL, Spark, dbt, lakehouse và DataOps

### 16.1. SQL và temporal schema

Chọn kiểu date/timestamp/offset, precision và end-open semantics phù hợp. Cần query theo đúng hai cặp interval nếu sản phẩm có hai câu hỏi valid/as-known.

Không dùng MAX(updated_at) hoặc MAX(source_version) trong một GROUP BY để thay mọi logic interval. Serializer đọc được không có nghĩa semantics lịch sử đã đúng.

Nếu dialect có tính năng temporal riêng, phải kiểm chứng nó bảo vệ trục nào và có đáp ứng valid-time hồi tố không. Tên tính năng không tự thay model nghiệp vụ.

### 16.2. Spark và state/replay

Engine streaming có source/checkpoint/state và late-data semantics theo connector/chế độ. Một event với valid time cũ vẫn có thể là một thay đổi mới bắt buộc cần xử lý.

Watermark/window cleanup không tự giải quyết mọi correction lịch sử. Có thể cần đường correction/rebuild riêng với input identity, affected scope và sink protocol chịu replay.

Khi sink đã commit nhưng checkpoint còn cũ, khôi phục state cùng phạm vi input, không chỉ skip những command đã thấy ở đích. Writer/operation ownership phải phù hợp nếu có restart/rebalance.

### 16.3. dbt và tải tăng dần

Model incremental cần nhận change scope từ nguồn/journal/metadata phù hợp, không chỉ valid date mới hơn lần chạy trước. K3 là ví dụ valid_from cũ nhưng cần cập nhật mới.

Một snapshot/history model lưu thời điểm quan sát thay đổi không tự đồng nghĩa có đúng business valid_from/valid_to. Nếu cần hai trục, phải thiết kế và giữ dữ kiện tương ứng.

Downstream aggregate hoặc temporal dimension join cần correction propagation. Một model chỉ append ảnh mới hoặc lookup current active dimension có thể giữ số liệu quá khứ sai.

### 16.4. Lakehouse commit và publication

Ghi qua engine/giao thức bảng/catalog tương thích cho update, delete và snapshot. Đóng/mở interval, version control và ledger cần ranh giới nhất quán theo khả năng nền tảng.

Transaction một bảng không tự bao phủ history, fact restatement và summary nhiều bảng. Nếu không có phạm vi atomic đủ, thiết kế staging/version/intent và reader/publication theo contract.

Không sửa/xóa tệp nền hoặc marker nội bộ để ép một lịch sử nhìn đúng trong khi metadata bảng khác nghĩa.

### 16.5. DataOps quản lý quyền sửa lịch sử

Lưu owner dữ kiện nguồn, valid-time semantics, correction/delete policy, journal/checkpoint, rule version và output revision. Một sửa hồi tố có thể cần nhiều dependency được cập nhật, không chỉ bảng vừa nhận input.

Lineage nối output với command/segment/knowledge cutoff giúp giải thích tại sao số hôm qua đổi hôm nay. Change record phải phân biệt correction nguồn, code/rule mới, replay và restore.

Automation có thể phát hiện affected scope và thực hiện rule đã được phép. Không tự backdate, nâng version hoặc xóa history để làm số liệu khớp một kỳ vọng chưa được nguồn xác nhận.

## 17. Tình huống nghiệm thu

Các ca dưới là thiết kế kiểm tra trên môi trường phù hợp, không phải kết quả thực nghiệm đã chạy. Mỗi ca cần input command set, knowledge/cutoff, state đầu, thao tác, expected output và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| K2 có hiệu lực trước ngày biết | valid_from 06-10 không bị thay thành 06-12 |
| K3 sửa khoảng quá khứ | [06-05,06-10) được sửa, các phần ngoài scope còn đúng |
| Đúng boundary 06-05/06-10/06-18 | Không overlap/double match do dùng cả hai đầu inclusive |
| K3 source version cao nhưng chỉ sửa quá khứ | Giá ngày 12 vẫn 120000, không lấy scalar 110000 cho mọi ngày |
| K4 delete có hiệu lực | Active sau 06-18 mất, lịch sử trước đó còn tra được |
| Marker rỗng hoặc old replay sau delete | Không reset authority/delete-state hoặc mở lại tương lai sai |
| Query as-known trước/sau correction | Ngày 07 ở K2 = 100000, ở K3 = 110000 |
| Query chỉ valid time mà bỏ system filter | Kiểm tra phát hiện nhiều lịch sử kiến thức bị trộn |
| Temporal join có hai match | Không publish amount nhân do overlap |
| Fact trước ngày delete | Không bị xóa chỉ vì reference hiện tại inactive |
| Fact ngoài coverage/ở segment deleted | Phân biệt unknown với known inactive, không tự gán price 0 |
| Command cũ chưa từng nhận | Reconcile theo journal/scope, không drop mù theo MAX key version |
| Cùng command/version khác payload | Conflict được giữ, không chọn bản nhận sau tùy ý |
| Sink commit/checkpoint lệch | Replay/restore giữ đúng timeline và known-time history |
| Correction propagation thất bại ở một đích | Pending/publication phản ánh phần chưa restate |
| Nguồn chỉ còn current snapshot | Không tuyên bố đã phục hồi lịch sử chưa có evidence |

Oracle bộ chuẩn tại K4 gồm bốn segment kiến thức hiện tại, ba có giá active và một DELETED. Representation bitemporal có bảy history rows như H1–H7. Factset F1–F3 có giá trị tham chiếu 620000 tại K2 và 650000 tại K3/K4.

Các ca/representation không được cộng lại như nhiều nguồn giao dịch độc lập. Kiểm thử hữu hạn không thay bảo đảm engine/sink hoặc chứng minh mọi lịch lỗi/đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Các trục thời gian

Valid time, known/system time và source version khác nhau thế nào trong K3? Vì sao một command mới có thể sửa kỳ cũ mà không phải pipeline bị chậm từ kỳ đó tới nay?

Hai câu hỏi “giá ngày 07 theo kiến thức mới” và “giá ngày 07 mà hệ thống biết tại K2” có cùng đáp án không?

### Bài 2: Dựng interval

Viết lịch sau K2, sau K3 và sau K4. Tại K4, ngày 17, đúng ngày 18 và ngày 20 có trạng thái gì?

Vì sao không thể lấy price của command version 3 để overwrite một scalar current dùng cho mọi ngày?

### Bài 3: Bitemporal

Tại K3, những row nào trong bảng H1–H7 có hiệu lực kiến thức và chúng phủ các valid interval nào? Tại K4 có bao nhiêu row system-open, bao nhiêu segment active có giá?

Vì sao H4 có thể được tạo ở revision K3 nhưng price có nguồn từ command v1? `system_to` mở có tự nghĩa ACTIVE hôm nay không?

### Bài 4: Thu thập và affected scope

Một extract chỉ lấy valid_from sau mốc đã tải sẽ bỏ K3 thế nào? Nếu chỉ chọn valid_from từ ngày 08 trở đi thì sao?

Với correction [06-05,06-10), những ngày fact nào có thể bị ảnh hưởng? Vì sao history storage partition và business-output partition có thể khác nhau?

### Bài 5: Temporal join

Tính các giá trị F1/F2/F3 theo lịch K2 và K3. Tổng đổi bao nhiêu, fact nào tạo chênh lệch?

Nếu hai segment 100000 và 110000 cùng active cho khoảng ngày 05–trước 10, F2 và tổng có thể bị nhân thành bao nhiêu? Xóa reference từ ngày 18 có tự xóa ba fact lịch sử không?

### Bài 6: Delete và replay

Nếu command v2 đã biết được giao lại sau K4, có được mở giá 120000 sau ngày 18 không? Tombstone/marker null có nên làm mất mốc delete/version control không?

Vì sao một command version thấp nhưng chưa từng nhận không nhất thiết được bỏ khỏi mọi yêu cầu history như một scalar current state đơn giản?

### Bài 7: Commit và publication

Đóng row lịch cũ và mở row mới ở hai commit độc lập có rủi ro gap/overlap nào? History đã commit nhưng aggregate chưa restate có đủ READY không?

Cần phối hợp source/raw/journal, state, ledger/checkpoint và output version thế nào khi replay hoặc restore? Có được dùng current snapshot hôm nay để tự bịa lịch sử as-known trước ngày bắt đầu thu không?

## 19. Gợi ý tự đối chiếu

**Bài 1:** K3 có valid range 05–trước 10/06, known_at 15/06 09:00 +07:00 và source command version 3. Khoảng hồi tố là semantics nghiệp vụ; processing latency cần timestamp nguồn/tiếp nhận/apply riêng. Ngày 07 ở K2 là 100000, theo K3 mới là 110000; khác knowledge scope nên hai đáp án không mâu thuẫn.

**Bài 2:** K2: [01,10) 100000, [10,mở) 120000. K3: [01,05) 100000, [05,10) 110000, [10,mở) 120000. K4: đoạn cuối active thành [10,18) 120000 và [18,mở) DELETED. Ngày 17 active 120000; đúng ngày 18 và ngày 20 deleted ở K4. Version 3 chỉ có quyền sửa scope quá khứ, không thay đoạn v2 sau ngày 10.

**Bài 3:** Knowledge K3 dùng H4 [01,05), H5 [05,10), H3 [10,mở); H2 system_to = K3 đã kết thúc. K4 dùng H4/H5/H6/H7: bốn row system-open, ba segment active có giá. Lần materialize split và nguồn gốc giá là hai metadata khác nhau. System-open chỉ nói row thuộc cách hiểu hiện tại, còn business-active cần valid date và trạng thái.

**Bài 4:** K3 valid_from 06-05 cũ hơn mốc 06-10 đã thấy nên filter theo valid_from mới có thể bỏ; filter từ 08 cũng không chọn nó. Fact dates 05–09 có thể bị tác động, ngày 10 nằm ngoài correction. History có thể phải đóng/split row valid_from 01; input ingest ở ngày 15; output facts/aggregates có grain partition khác, nên không dùng một ngày cho mọi affected scope.

**Bài 5:** K2: F1 200000, F2 300000, F3 120000, tổng 620000. K3: F1 200000, F2 330000, F3 120000, tổng 650000, tăng 30000 do F2. Hai segment overlap làm F2 thành 300000 + 330000 = 630000 và tổng 950000 trong ca sai đã mô tả. Reference delete từ ngày 18 không xóa lịch giá/fact trước đó; metric/correction semantics cần được giữ riêng.

**Bài 6:** Không. Replay v2 cùng identity/nội dung không tạo quyền mở lại đoạn đã bị v4 ngừng; marker null không reset business delete authority. Với interval-edit history, một command thấp chưa nhận có thể chứa đoạn cần biết hoặc lấp coverage; cần reconcile tập command theo source scope/order/authority, đồng thời không cho nó ghi đè đoạn command mới hơn đã quyết định. Không áp mù rule MAX scalar cho mọi lịch sử.

**Bài 7:** Đóng trước/mở sau có thể lộ gap; mở trước/đóng sau có thể lộ overlap nếu reader thấy giữa chừng. Cần transaction hoặc staging/publication đúng phạm vi. History commit chưa đủ nếu aggregate là phần bắt buộc còn pending. Recovery phải phối hợp input/journal, timeline/known-time state, operation ledger, checkpoint và output cutoff/revision; current snapshot chỉ cho scope/knowledge nó thật sự chứa, không tự tạo evidence lịch sử trước khi thu.

## 20. Ghi nhớ

Cập nhật hồi tố, delete và history cần được hiểu theo key, valid scope, source authority và thời gian hệ thống biết dữ kiện. Một version mới không nhất thiết thay mọi ngày; một key không active hôm nay không làm quá khứ biến mất.

Giữ interval/history và affected-output scope đủ để sửa dữ liệu tăng dần có kiểm chứng. Replay, temporal join và publication phải cùng dùng các ranh giới đó để lịch sử không bị mất, nhân hoặc viết lại bằng những thời điểm không có evidence.