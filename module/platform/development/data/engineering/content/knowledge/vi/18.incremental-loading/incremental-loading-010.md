# Kiểm soát transaction và công bố dữ liệu khi một lần tải hoàn tất

Một lần nạp có thể ghi xong bảng chi tiết nhưng chưa ghi xong bảng tổng hợp. Nếu người dùng đọc ngay lúc đó, họ thấy dữ liệu từ hai thời điểm khác nhau. Một tình huống khác nguy hiểm hơn là cursor đã tiến, trong khi một phần dữ liệu chưa được ghi bền vững; lần chạy tiếp theo có thể bỏ qua phần đó.

Transaction giúp quản lý những thay đổi nằm trong cùng miền giao dịch. Công bố dữ liệu xác định **phiên bản nào được người đọc sử dụng và khi nào một bộ kết quả được coi là hoàn chỉnh**. Hai cơ chế có thể trùng ở một database đơn giản, nhưng thường phải tách khi pipeline ghi nhiều bảng, nhiều hệ lưu trữ hoặc nhiều artifact lakehouse.

Sau bài học, bạn có thể:

- Xác định ranh giới nguyên tử của một lần nạp và những gì nằm ngoài ranh giới đó.
- Phối hợp stage, kiểm tra, ghi đích, cursor và trạng thái run.
- Chọn một transaction chung hoặc một giao thức công bố theo generation/manifest.
- Thiết kế reader không ghép nhầm các phiên bản của nhiều đầu ra.
- Xử lý retry, commit chưa rõ kết quả, writer cũ và lỗi từng phần.
- Kiểm chứng rằng dữ liệu được công bố khớp phạm vi đầu vào đã xác nhận.

## 1. Định nghĩa “lần tải hoàn tất” trước khi viết lệnh COMMIT

Một câu lệnh ghi thành công chỉ chứng minh điều mà hệ lưu trữ cam kết cho câu lệnh đó. Nó chưa tự chứng minh:

- Mọi record trong phạm vi đều đã được xử lý.
- Hai bảng liên quan đã cùng phản ánh một frontier.
- Các kiểm tra chất lượng đã đạt.
- Cursor và dữ liệu đã nhất quán.
- Replica, cache hoặc báo cáo đã thấy phiên bản mới.
- Một dịch vụ bên ngoài chưa nhận tác động trùng.

Một hợp đồng hoàn tất có thể là:

```text
Với source generation và phạm vi đã chốt:
1. Input cần thiết đã được giữ/đọc đúng phạm vi.
2. Các record bắt buộc có quyết định hợp lệ.
3. Các bảng đầu ra thỏa grain và bất biến liên bảng.
4. Dữ liệu cùng metadata công bố đã bền vững.
5. Reader qua giao diện được hỗ trợ chỉ dùng một bộ kết quả hợp lệ.
6. Tiến độ không bỏ qua phần chưa được bảo vệ bởi giao thức phục hồi.
7. Retry cùng run không tạo thêm tác động nghiệp vụ.
```

Nếu cho phép dữ liệu chưa đủ do exception, phải công bố trạng thái partial và phạm vi ảnh hưởng. Không gọi “đã giữ lỗi trong quarantine” là “mọi dữ liệu nghiệp vụ đã áp dụng”.

### 1.1 Transaction, publication và độ tươi khác nhau

| Khái niệm | Câu hỏi |
| --- | --- |
| Atomicity của transaction | Các thay đổi trong miền giao dịch cùng commit hoặc cùng không có hiệu lực không? |
| Isolation | Reader/writer đồng thời được phép thấy và ảnh hưởng nhau thế nào? |
| Durability | Sau khi xác nhận, dữ liệu được bảo vệ tới mức nào theo cấu hình lưu trữ? |
| Publication | Reader được trỏ tới bộ artifact/phiên bản nào? |
| Freshness | Bộ dữ liệu đang phục vụ phản ánh input mới tới đâu? |
| Completeness | Phạm vi được cam kết đã có đủ quyết định/kết quả chưa? |

Một phiên bản cũ nhưng hoàn chỉnh có thể được tiếp tục phục vụ trong lúc bản mới đang xây. Nó chậm hơn nhưng không tự là dữ liệu hỏng. Một phiên bản mới ghi được một phần có thể rất “fresh” theo timestamp nhưng chưa được phép phục vụ.

### 1.2 Miền giao dịch phải được nêu cụ thể

Trong PostgreSQL, các câu lệnh trong một transaction block có thể được commit hoặc rollback như một nhóm; trạng thái trung gian chưa commit không được reader transaction khác nhìn thấy theo cơ chế được mô tả. Xem [PostgreSQL: transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html).

Nhưng BEGIN ở database A không tự bao gồm:
- Một file được ghi vào object store.
- Một lần save ở database B.
- Một offset được commit qua broker khác.
- Một email, request HTTP hoặc một thông báo bên ngoài.
- Một thao tác có quy tắc riêng như cấp sequence.

Cần liệt kê đúng các tài nguyên tham gia. Không đặt hai lời gọi ghi cạnh nhau trong một hàm rồi suy ra chúng là một transaction.

## 2. Tình huống: công bố tồn kho và tổng kho cùng một phiên bản

Đây là ví dụ học tập độc lập. Đơn vị quantity là **sản phẩm**. Scope cần nạp là kho W1.

Pipeline phục vụ:
1. inventory_state: trạng thái mới nhất theo warehouse_id/product_id, gồm marker xóa.
2. warehouse_totals: tổng quantity và số product đang hoạt động.
3. load_control: tiến độ và generation đang phục vụ cho scope.
4. load_runs: receipt bất biến của các run đã công bố; trạng thái chuẩn bị/lỗi nằm ở run_attempts riêng.

### 2.1 Trạng thái đang phục vụ G7

| Kho | Product | Version | is_deleted | Quantity |
| --- | --- | --- | --- | --- |
| W1 | P1 | 1 | false | 10 |
| W1 | P2 | 1 | false | 5 |

```text
warehouse_totals:
W1 → active_product_count=2, total_quantity=15

load_control:
scope=W1, next_position=100, generation=7

load_runs:
run của G7 đã được công bố và có manifest tương ứng
```

Version là phiên bản nghiệp vụ riêng theo product trong kho. Position là vị trí của feed thay đổi; chúng không cùng trục.

### 2.2 Phạm vi nạp L42

Feed thực hành có một partition, source generation đã chốt. Mốc tiếp tục ban đầu là 100; run xử lý khoảng **[100,104)**.

| Position | Kho | Product | Version | Op | Quantity |
| --- | --- | --- | --- | --- | --- |
| 100 | W1 | P1 | 2 | upsert | 12 |
| 101 | W1 | P2 | 2 | upsert | 7 |
| 102 | W1 | P3 | 1 | upsert | 4 |
| 103 | W1 | P2 | 3 | delete | Trống |

Upsert là giá trị thay thế. Delete tạo marker có version để chặn bản cũ. Cùng version khác nội dung là conflict; fixture không có conflict.

Nguồn và scope được giữ đầy đủ cho bài. Trong môi trường nhiều partition, tiến độ là vector, không phải một số position chung.

### 2.3 Kết quả cần công bố G8

| Kho | Product | Version | is_deleted | Quantity |
| --- | --- | --- | --- | --- |
| W1 | P1 | 2 | false | 12 |
| W1 | P2 | 3 | true | NULL |
| W1 | P3 | 1 | false | 4 |

```text
warehouse_totals:
W1 → active_product_count=2, total_quantity=16

load_control:
scope=W1, next_position=104, generation=8
last_published_run=L42
```

Có bốn record thay đổi, ba hàng state bao gồm marker, hai product hoạt động. Không đòi count input bằng count state hay count active.

### 2.4 Bất biến liên bảng

Với cùng generation/phạm vi:

```text
total_quantity =
    SUM(quantity của inventory_state chưa xóa tại W1)

active_product_count =
    COUNT(product chưa xóa tại W1)

cursor và manifest công bố =
    phạm vi đầu vào đã được bảo đảm bởi giao thức
```

Bảng tổng không được tính bằng cách cộng 12+7+4 rồi trừ tùy ý theo từng lần giao nhận. Nó được dựng từ state cuối hoặc từ cơ chế đóng góp/version có bảo vệ tương đương.

## 3. Điều gì xảy ra khi mỗi câu lệnh tự commit?

Nếu writer cập nhật trực tiếp bảng phục vụ theo từng record, có các trạng thái trung gian:

| Điểm | State active | Tổng thật từ state | warehouse_totals nếu chưa cập nhật |
| --- | --- | --- | --- |
| Trước run | P1=10, P2=5 | 15 | 15 |
| Sau position100 | P1=12, P2=5 | 17 | 15 |
| Sau position101 | P1=12, P2=7 | 19 | 15 |
| Sau position102 | P1=12, P2=7, P3=4 | 23 | 15 |
| Sau position103 | P1=12, P3=4 | 16 | 15 |
| Sau cập nhật totals | P1=12, P3=4 | 16 | 16 |

Một report đọc state sau position102 nhưng totals trước cập nhật có thể thấy 23 và 15. Đó không phải một cặp hợp lệ của G7 hay G8.

### 3.1 Commit cursor trước dữ liệu

Nếu load_control.next_position được đặt 104 ngay khi bắt đầu, rồi writer chết sau position100:

```text
State mới ghi một phần.
Totals vẫn cũ.
Restart bắt đầu tại104.
Các thay đổi101–103 không tự được đọc lại.
```

Tiến độ lớn hơn không tạo ra dữ liệu chưa ghi. Nó có thể làm recovery bỏ qua chính phần cần xử lý.

### 3.2 Dữ liệu commit trước cursor

Nếu dữ liệu/totals đã đạt G8 nhưng cursor còn100, retry có thể đọc lại [100,104). Đây có thể là trạng thái phục hồi hợp lệ khi:
- Sink có version/idempotency.
- Input/manifest được nhận diện.
- Writer cũ không ghi lùi kết quả mới.
- Run có cách xác định phần đã hoàn tất.

Nó vẫn cần được thiết kế, không phải mặc định mọi upsert đều an toàn. Upsert không điều kiện có thể thay marker mới bằng state cũ.

### 3.3 Nhãn SUCCESS không thể che trạng thái trung gian

Nếu scheduler ghi SUCCESS trong một database khác trước khi kết quả đã được công bố, người vận hành có thể tin scope đủ dù chỉ có một bảng xong.

Trạng thái audit cần gắn với bằng chứng. Có thể có nhiều mốc:
- Computation finished.
- Target writes committed.
- Validation passed.
- Publication committed.
- Orchestration reconciled.

Đừng dùng một boolean done cho mọi mốc nếu chúng có failure boundary khác nhau.

## 4. Stage và kiểm tra ngoài vùng phục vụ

Một cách giảm rủi ro là xây candidate trước, kiểm tra rồi chỉ giữ transaction công bố trong thời gian cần thiết.

### 4.1 Stage delta khác stage ảnh cuối

Có hai artifact khác nhau:

```text
stage_changes_L42:
4 thay đổi ở position100–103.

stage_inventory_L42:
3 hàng state cuối của toàn scope W1,
dựng từ base G7 cùng4 thay đổi.

stage_totals_L42:
W1, active_count2, quantity16.
```

Nếu dùng chiến lược replace cả scope W1, stage_inventory phải là **ảnh cuối đầy đủ của W1**, không phải chỉ những record thay đổi.

Fixture tình cờ mọi product cuối đều liên quan batch. Trong dữ liệu thật, một product P9 không đổi vẫn phải có trong ảnh cuối hoặc được giữ bởi chiến lược merge. Không xóa toàn scope rồi insert một batch delta.

### 4.2 Kiểm tra trước công bố

Cần xác nhận:
- Source generation và range [100,104) đúng manifest.
- Đủ bốn record theo fixture, không lỗi decode/filter.
- Key/revision hợp lệ và không conflict.
- State stage có một hàng mỗi warehouse/product.
- P2 giữ delete version3.
- Stage không chứa product/kho ngoài scope.
- Totals được tính từ state stage, khớp active_count2/quantity16.
- Base generation của stage là G7, không phải một bản mutable không nhận diện.
- Schema/code/reference version được ghi đủ.
- Artifact stage đã hoàn chỉnh và bền vững.

Một test pass trên stage không bảo vệ việc stage bị sửa sau kiểm tra. Cần artifact immutable, version/checksum hoặc một cơ chế khóa/commit để cùng nội dung đã kiểm tra được công bố.

### 4.3 Những gì phải kiểm tra lại ở ranh giới commit

Trong lúc stage được tính, writer khác có thể công bố G8 hoặc thay scope. Vì vậy, trước publish phải kiểm tra:
- Generation/C hiện tại còn là base đã chốt không?
- Run có còn quyền công bố không?
- Artifact/version sắp publish có đúng bản đã kiểm tra không?
- Các ràng buộc/totals còn đúng sau thao tác ghi trong miền transaction không?

Nếu base đã đổi, không tự ép một candidate xây từ G7 lên trạng thái G9. Cần rebase/recompute hoặc một giao thức merge đã chứng minh giữ thay đổi của writer khác.

## 5. Phương án A: dữ liệu và tiến độ trong cùng database transaction

Phù hợp khi:
- Các bảng cần đồng bộ cùng nằm trong một database có transaction phù hợp.
- Phạm vi ghi và thời gian giữ khóa chấp nhận được.
- Mọi writer của scope tuân thủ giao thức.
- Reader dùng mức nhìn dữ liệu phù hợp.
- Không coi thao tác ngoài database là đã được rollback chung.

### 5.1 Trình tự công bố

```text
BEGIN
  khóa quyền công bố scope W1
  kiểm tra L42 đã publish chưa
  kiểm tra current generation=7 và cursor=100
  xác nhận stage đúng run/manifest và đầy đủ
  thay/merge state cho W1
  ghi totals phù hợp
  kiểm tra bất biến liên bảng
  ghi publication receipt của L42
  cập nhật control cursor104/generation8
COMMIT
```

Nếu transaction rollback trước commit, reader không thấy một G8 ghi nửa chừng. Với dữ liệu còn ở stage ngoài transaction, stage có thể vẫn tồn tại để retry; đó không phải dữ liệu đang phục vụ.

### 5.2 Khóa scope thay vì tin một cờ đang chạy

Một hàng load_control cho W1 có thể được khóa bằng SELECT ... FOR UPDATE. Trong PostgreSQL, kiểu khóa này ngăn các writer/locker xung đột sửa cùng hàng đến khi transaction kết thúc; các reader thông thường không bị khóa hàng này chặn như writer. Xem [PostgreSQL: row-level locks](https://www.postgresql.org/docs/current/explicit-locking.html).

Khóa hàng control chỉ có hiệu lực cho protocol nếu mọi writer của inventory/totals cùng kiểm tra nó. Một script ghi thẳng target bỏ qua control vẫn có thể phá bất biến.

Quyền truy cập nên phân biệt:
- Worker xây stage.
- Thành phần được phép publish.
- Reader chỉ dùng giao diện phục vụ.
- Tác vụ sửa chữa có quy trình riêng.

Không cần khóa toàn kho trong suốt hàng giờ đọc nguồn nếu có thể stage trước. Nhưng candidate được stage từ base cũ phải được kiểm tra lại khi giành quyền publish.

### 5.3 SQL minh họa với điều kiện từ chối rõ ràng

Ví dụ sau dùng PostgreSQL và thay toàn **scope W1** bằng ảnh stage đầy đủ. Đây là minh họa protocol, không phải migration/script đã chạy.

Giả định:
- load_control có key scope_id duy nhất.
- load_runs có run_id duy nhất.
- stage_inventory có key run_id/warehouse_id/product_id duy nhất.
- Các bảng state, totals và publication metadata thuộc cùng transaction.
- Stage L42 bất biến sau kiểm tra và đã được xác thực bằng manifest.
- Mọi writer scope W1 dùng cùng hàng control.

```sql
BEGIN;

DO $publish$
DECLARE
    v_next BIGINT;
    v_generation BIGINT;
    v_count BIGINT;
    v_total NUMERIC;
BEGIN
    SELECT next_position, generation
      INTO STRICT v_next, v_generation
    FROM load_control
    WHERE scope_id = 'W1'
    FOR UPDATE;

    IF EXISTS (SELECT 1 FROM load_runs WHERE run_id = 'L42') THEN
        IF NOT EXISTS (
            SELECT 1 FROM load_runs
            WHERE run_id = 'L42'
              AND scope_id = 'W1'
              AND input_manifest_id = 'M42'
              AND generation = 8
              AND status = 'PUBLISHED'
        ) THEN
            RAISE EXCEPTION 'Run identity/receipt conflict';
        END IF;
        -- Đã publish đúng run: retry không ghi lại dữ liệu/cursor.
        RETURN;
    END IF;

    IF v_next <> 100 OR v_generation <> 7 THEN
        RAISE EXCEPTION 'Base generation/cursor changed';
    END IF;

    IF (SELECT COUNT(*)
        FROM stage_inventory
        WHERE run_id = 'L42' AND warehouse_id = 'W1') <> 3 THEN
        RAISE EXCEPTION 'Unexpected stage row count';
    END IF;

    -- Scope replacement: chỉ hợp lệ với ảnh cuối đầy đủ đã xác minh.
    DELETE FROM inventory_state WHERE warehouse_id = 'W1';

    INSERT INTO inventory_state
        (warehouse_id, product_id, version, is_deleted, quantity)
    SELECT warehouse_id, product_id, version, is_deleted, quantity
    FROM stage_inventory
    WHERE run_id = 'L42' AND warehouse_id = 'W1';

    SELECT COUNT(*), COALESCE(SUM(quantity), 0)
      INTO v_count, v_total
    FROM inventory_state
    WHERE warehouse_id = 'W1' AND is_deleted = FALSE;

    IF v_count <> 2 OR v_total <> 16 THEN
        RAISE EXCEPTION 'Scope invariant failed';
    END IF;

    INSERT INTO warehouse_totals
        (warehouse_id, active_product_count, total_quantity)
    VALUES ('W1', v_count, v_total)
    ON CONFLICT (warehouse_id) DO UPDATE
    SET active_product_count = EXCLUDED.active_product_count,
        total_quantity = EXCLUDED.total_quantity;

    INSERT INTO load_runs
        (run_id, scope_id, input_manifest_id, generation, status)
    VALUES ('L42', 'W1', 'M42', 8, 'PUBLISHED');

    UPDATE load_control
    SET next_position = 104,
        generation = 8,
        last_published_run = 'L42'
    WHERE scope_id = 'W1';
END
$publish$;

COMMIT;
```

Các số 3/2/16 là oracle của fixture, không phải kiểm tra tổng quát cho production. Count/sum không thay kiểm tra đúng key/version/delete. Những kiểm tra nội dung đã nêu ở stage vẫn bắt buộc.

Receipt cùng run_id phải khớp manifest/scope/generation như nhánh kiểm tra. Run identity cần bao phủ thêm code/schema/policy version hoặc trỏ tới run specification bất biến trong manifest. Không sửa receipt đã publish thành một kết quả khác. Mẫu SQL còn giả định các ràng buộc NOT NULL, key và quyền truy cập được triển khai trong schema dự án.

### 5.4 Vì sao DELETE rồi INSERT không tạo cửa sổ rỗng ở đây?

Trong ví dụ, cả hai nằm trong cùng transaction có rollback/visibility phù hợp. Reader không được đọc state trung gian chưa commit. Điều đó khác hai câu DELETE và INSERT chạy autocommit riêng.

Tuy nhiên, strategy scope replacement còn phải xét foreign key, trigger, khóa, dung lượng log và chi phí ghi. Với scope lớn hoặc schema khác, có thể dùng versioned merge, partition replacement hoặc generation table phù hợp. Không suy từ ví dụ nhỏ rằng xóa/insert scope luôn là lựa chọn tối ưu.

Các trigger có tác động ngoài database không tự rollback cùng dữ liệu ngoài. Cần xem chúng như một ranh giới bổ sung.

## 6. Reader cũng phải tuân thủ hợp đồng nhất quán

Transaction ghi đúng không khiến một ứng dụng đọc theo bất kỳ cách nào cũng tạo được một báo cáo đồng nhất.

### 6.1 Hai SELECT có thể thuộc hai phiên bản

Timeline:

```text
Reader SELECT inventory_state → thấy G7.
Writer COMMIT G8.
Reader SELECT warehouse_totals → thấy G8.
```

Writer không công bố nửa transaction. Reader đã ghép hai statement thuộc hai snapshot khác nhau.

Trong PostgreSQL Read Committed, mỗi SELECT có snapshot lúc bắt đầu statement; hai SELECT liên tiếp có thể thấy các commit khác nhau. Cần chọn isolation phù hợp nếu báo cáo nhiều statement phải giữ cùng snapshot. Xem [PostgreSQL: transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Các lựa chọn gồm:

- Đọc các bảng trong một statement có snapshot nhất quán.
- Dùng read-only transaction với isolation thích hợp.
- Đọc bằng một publication generation đã ghim và chọn đúng artifact của generation đó.
- Dùng API trả một bộ kết quả nhất quán theo hợp đồng.

Không mặc định BEGIN ở mức Read Committed làm mọi SELECT trong block cùng nhìn một snapshot.

### 6.2 SQL cho báo cáo nhiều statement

Ví dụ PostgreSQL:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT next_position, generation
FROM load_control
WHERE scope_id = 'W1';

SELECT product_id, version, quantity
FROM inventory_state
WHERE warehouse_id = 'W1'
  AND is_deleted = FALSE
ORDER BY product_id;

SELECT active_product_count, total_quantity
FROM warehouse_totals
WHERE warehouse_id = 'W1';

COMMIT;
```

Với các bảng cùng database và mọi writer tuân thủ protocol, reader nhìn một trạng thái G7 hoặc G8 phù hợp snapshot của transaction. Việc writer commit trong lúc report đang chạy không buộc report phải đổi sang G8 ở giữa.

Không giữ transaction đọc vô thời hạn để tạo một “snapshot vĩnh viễn”. Báo cáo dài cần cân nhắc chi phí MVCC và retention; artifact versioned có thể phù hợp hơn.

### 6.3 Replica và cache là ranh giới khác

Một report đọc inventory từ replica A, totals từ replica B và control từ primary không tự có snapshot chung. Replica lag có thể khác nhau.

Một cache còn giữ totals G7 sau khi database đã commit G8 cũng không được transaction primary tự làm mới.

Các cách xử lý tùy nền tảng:

- Ghim cùng publication generation qua các tầng.
- Đợi replica đạt vị trí cần thiết bằng cơ chế được hỗ trợ.
- Dùng cache key gồm generation.
- Đối soát việc cache đã nhận bản mới.
- Trả generation và frontier trong API.

Nhãn published_at không bắt mọi hệ thống phụ trợ lập tức phản ánh phiên bản đó. Hợp đồng hoàn tất phải nói dữ liệu đã công bố ở lớp nào.

### 6.4 Một cột run_id chưa tạo snapshot

Nếu current table chỉ giữ một hàng mỗi key và worker ghi đè trực tiếp, thêm run_id vào hàng không tự giữ bản cũ cho reader.

Reader lọc run_id=G7 trong lúc G8 đang ghi có thể thấy số hàng G7 ít dần. Muốn ghim generation phải thực sự có phiên bản dữ liệu hoặc snapshot isolation tương ứng, không chỉ gắn nhãn.

## 7. Phương án B: chuẩn bị artifact rồi công bố một manifest

Khi hai đầu ra có transaction độc lập, hoặc pipeline ghi database và object store, cần một giao thức công bố vượt ra ngoài từng lệnh ghi.

Ý tưởng:

```text
Xây các artifact ứng viên ngoài đường đọc phục vụ.
Chốt các snapshot/artifact bất biến.
Kiểm tra cả bộ.
Công bố một manifest trỏ tới đúng các phiên bản.
Reader resolve một manifest và dùng nó xuyên suốt lần đọc.
```

Đây là công bố nguyên tử ở giao diện đọc được thiết kế. Nó không biến tất cả thao tác ghi vật lý thành một distributed transaction.

### 7.1 Manifest G8 của fixture

```yaml
publication:
  dataset_scope: inventory-W1
  generation: 8
  run_id: L42
  replaces_generation: 7
  status: COMPLETE

input:
  source_generation: inventory-feed-g1
  range:
    start_inclusive: 100
    end_exclusive: 104
  manifest_id: M42
  base_publication: inventory-W1-G7

artifacts:
  inventory_state:
    snapshot_reference: "<snapshot state của G8>"
    expected_rows: 3
  warehouse_totals:
    snapshot_reference: "<snapshot totals của G8>"
    expected_rows: 1

validation:
  active_product_count: 2
  total_quantity: 16
  delete_marker:
    product_id: P2
    version: 3
  transform_version: inventory-build-v4
  schema_version: inventory-schema-v2
```

Tên artifact là ký hiệu minh họa, chưa phải tài nguyên đã tạo. Reference thật cần nhận diện đúng nội dung, scope và cách đọc theo phiên bản.

Manifest chỉ trỏ tới hai tên bảng current mutable là chưa đủ. Phải ghim snapshot/table version, generation namespace hoặc artifact có khả năng đọc đúng trạng thái đã kiểm tra.

### 7.2 Điểm nguyên tử là cập nhật con trỏ công bố

Một kho metadata có thể giữ:

```text
scope=inventory-W1
current_generation=7
manifest_reference=G7-manifest
publication_epoch=12
```

Publisher thực hiện thao tác có điều kiện:

```text
Nếu current_generation vẫn là7
và epoch/quyền publish vẫn là12,
thay con trỏ bằng manifest G8 đã kiểm tra,
đồng thời ghi receipt L42 và frontier công bố104.
```

Kho metadata phải cung cấp đúng bảo đảm nguyên tử/conditional update đã chọn. Nếu compare-and-set thất bại, writer khác đã thay base hoặc quyền. Candidate cần được đánh giá lại, không tự overwrite.

Không mô tả một file JSON bị overwrite tùy ý là CAS. Không giả định rename nhiều file/thư mục là nguyên tử trên mọi object store. Dùng API/catalog/database có contract kiểm chứng và reader hỗ trợ protocol đó.

### 7.3 Reader resolve một lần

Reader phù hợp:

```text
manifest = resolve_current_publication(scope)
state = read exact inventory_state snapshot in manifest
totals = read exact warehouse_totals snapshot in manifest
return report with generation and input frontier
```

Nếu reader gọi current pointer trước mỗi bảng, nó vẫn có thể ghép state G7 và totals G8. Ghim manifest/reference suốt request hoặc report.

Nếu một snapshot không đọc được, không tự fallback riêng bảng đó về latest hoặc G7 rồi giữ bảng kia G8. Có thể phục vụ cả bộ G7 theo một quyết định fallback đầy đủ, hoặc báo chưa khả dụng.

### 7.4 Artifact ghi được một phần chưa trở thành bản phục vụ

Giả sử state snapshot G8 đã tạo nhưng totals G8 thất bại:

- G7 vẫn là bản đang phục vụ.
- Candidate state G8 chưa được đưa vào manifest current.
- Retry có thể dùng lại artifact đã xác nhận hoặc dựng lại với identity rõ.
- Chỉ khi cả bộ đạt kiểm tra mới đổi pointer.

Người có quyền đọc trực tiếp candidate/physical latest có thể thấy artifact đang chuẩn bị. Bảo đảm công bố chỉ có nghĩa với giao diện reader được thiết kế. Quyền truy cập và view/API cần hạn chế việc bypass ngoài hợp đồng.

### 7.5 Generation không bắt buộc nhân bản toàn bộ dữ liệu

Snapshot có thể tái sử dụng file không đổi. Manifest bundle có thể chỉ tham chiếu các table snapshot phù hợp.

Nếu dùng bảng versioned theo generation_id, mỗi generation phải là ảnh logic đủ cho scope hoặc có cơ chế kế thừa được đặc tả. Nếu chỉ lưu delta nhưng reader tưởng full snapshot, các product không đổi sẽ biến mất.

Chọn snapshot, copy-on-write, merge-on-read hoặc cách khác theo công cụ. Hợp đồng vẫn phải nói reader dựng toàn trạng thái từ artifact nào.

## 8. Lakehouse: commit bảng và commit bộ dữ liệu

### 8.1 Snapshot commit của một bảng

Iceberg mô tả việc theo dõi tập file qua snapshot và thay tham chiếu metadata bằng thao tác nguyên tử; reader dùng snapshot nhất quán của bảng. Xem [Iceberg: reliability](https://iceberg.apache.org/docs/latest/reliability/).

Delta Lake mô tả quá trình read, stage file, validate conflict rồi commit snapshot phiên bản mới cho bảng trên các hệ lưu trữ được hỗ trợ. Xem [Delta Lake: concurrency control](https://docs.delta.io/concurrency-control/).

Các cơ chế này giải quyết một ranh giới quan trọng: file mới có thể đã ghi trước khi trở thành commit bảng hợp lệ. Reader cần dùng table protocol/metadata phù hợp, không tự list file ứng viên rồi coi đó là tập đã công bố.

### 8.2 Không suy giao dịch nhiều bảng từ bảo đảm một bảng

Một commit nguyên tử ở inventory_state chưa tự bao gồm warehouse_totals, control table và API cache.

Một catalog/nền tảng cụ thể có thể hỗ trợ giao dịch nhiều bảng hoặc một cơ chế publication phù hợp. Nếu muốn dùng, kiểm tra:

- Catalog và phiên bản thật.
- Engine/writer/reader nào hỗ trợ.
- Phạm vi giao dịch nhiều bảng hay một bảng.
- Cursor/receipt bên ngoài được phối hợp thế nào.
- Conflict, rollback và reader pinning hoạt động ra sao.

Bài không khẳng định mọi catalog giống nhau. Khi chưa có giao dịch chung được chứng minh, dùng bundle manifest hoặc chấp nhận nhất quán cuối cùng với metadata rõ.

### 8.3 Một file _SUCCESS không tự tạo atomicity

Loader ghi Parquet vào thư mục đang phục vụ rồi cuối cùng tạo _SUCCESS có các rủi ro:

- Reader list file mà không kiểm tra marker vẫn đọc một phần.
- Marker cũ có thể bị hiểu nhầm là xác nhận run mới.
- Marker không liệt kê artifact/version không chứng minh đúng tập file.
- File đã ghi chưa chắc thuộc table snapshot mà engine truy vấn.

Marker có thể là một phần protocol nếu có scope/manifest và reader tuân thủ. Tên file tự nó không cung cấp giao dịch.

Dùng candidate namespace/version riêng, hoàn tất artifact rồi công bố reference. Không xem folder chứa file mutable là một bảng atomic nếu chưa có cơ chế tương ứng.

### 8.4 Garbage collection phải tôn trọng reader cũ

G7 có thể còn được report đang chạy sử dụng khi G8 được publish. Dọn ngay artifact G7 có thể làm report lỗi giữa chừng.

Retention cần xét:

- Thời gian reader chạy và khả năng pin version.
- Thời hạn rollback.
- Audit/replay.
- Reference của snapshot/catalog.
- Artifact mồ côi sau run lỗi.
- Công cụ dọn file thực tế.

Không xóa file chỉ vì nó không còn nằm trong pointer current; snapshot/reader hợp lệ khác có thể còn tham chiếu.

## 9. Cursor tiếp nhận và cursor công bố

Trong kiến trúc nhiều tầng, các mốc không nhất thiết tiến cùng lúc.

### 9.1 Tách mục đích

```text
C_ingest:
input đã được giữ bền vững đủ để phục hồi.

C_applied:
fact/state đã áp dụng đủ theo hợp đồng.

C_published:
bản người dùng đọc đã phản ánh đủ.
```

Với cùng source/scope và ý nghĩa prefix tương thích, các mốc phải tuân thủ quan hệ của protocol. Một trạng thái có thể hợp lệ là C_ingest=104 nhưng C_published=100 trong lúc G8 đang kiểm tra.

Điều kiện:
- Raw [100,104) bền vững và còn đọc lại.
- G7 được công bố rõ là tới100.
- Retention raw đủ cho downstream phục hồi.
- Backlog/open exception được quản lý.
- Không lấy C_ingest để nói dữ liệu phục vụ đã tới104.

### 9.2 Cursor nguồn ngoài transaction đích

Nếu offset commit nằm ở broker còn kết quả ở database, COMMIT database không bao gồm offset broker.

Một protocol có thể ghi đích/receipt trước, commit offset sau. Crash giữa hai bước tạo replay; sink nhận diện cùng run/event và không tạo tác động trùng. Nếu dùng giao thức connector giao dịch, phải kiểm tra đúng miền bảo đảm.

Một cách khác đưa source frontier vào publication manifest và dùng nó làm nguồn sự thật cho kết quả phục vụ; scheduler đối soát trạng thái phụ trợ sau.

Không commit offset trước vì “có thể tính lại sau” khi chưa bảo đảm input/raw còn đủ để tính lại.

### 9.3 Không nâng frontier qua gap

Run đã đọc tới104 nhưng record102 còn lỗi chưa xử lý thì không tự được công bố business-complete tới104 theo hợp đồng yêu cầu đầy đủ.

Nếu cho phép partial, manifest cần exception scope, policy và quality status. Cursor tiếp nhận có thể đi tiếp theo chính sách, nhưng nó không có cùng ý nghĩa với mọi dữ liệu nghiệp vụ đã áp dụng.

Mốc lớn nhất đã nhìn thấy không luôn là prefix hoàn tất. Với nhiều partition/chunk, kiểm tra coverage trước khi chốt frontier.

### 9.4 Run không có thay đổi vẫn cần bằng chứng

Run [104,110) có thể xác minh không có thay đổi nghiệp vụ. Có thể dùng lại snapshot dữ liệu cũ trong manifest mới và cập nhật frontier/receipt theo protocol.

Không cần viết lại mọi bảng chỉ để có file mới. Nhưng phải có bằng chứng phạm vi rỗng; target row count không đổi không chứng minh nguồn không có thay đổi. “Không có delta” khác “nguồn lỗi nên không đọc được gì”.

## 10. Retry và commit chưa rõ kết quả

### 10.1 Mất phản hồi không chứng minh rollback

Timeline:

```text
Publisher gửi COMMIT.
Kho lưu trữ commit thành công.
Phản hồi bị mất.
Client timeout.
```

Client không được kết luận chắc “chưa ghi”. Cần kiểm tra receipt bằng run_id/manifest identity hoặc dùng retry idempotent được thiết kế.

Với phương án A, receipt L42 và dữ liệu/control cùng commit. Retry khóa scope, kiểm tra receipt khớp rồi kết thúc mà không ghi lại hay lùi C, kể cả scope sau đó đã có G9.

Với phương án B, kiểm tra pointer/history và receipt publication để xác định manifest G8 đã được công bố chưa. Không phát thêm generation tùy ý chỉ vì request trả timeout.

### 10.2 Receipt trùng tên nhưng khác dữ liệu là lỗi

Run_id chỉ có ích khi identity của nó ổn định. L42 phải tham chiếu cùng source scope/range, input manifest, code/schema/policy và output specification.

Nếu một retry dùng cùng L42 nhưng input đã đổi từ M42 sang M99, đó không phải cùng thao tác an toàn. Từ chối hoặc tạo run/generation mới có chủ đích; không overwrite receipt cũ.

### 10.3 Transaction bị abort cần retry đúng phạm vi

Deadlock hoặc serialization failure có thể yêu cầu hủy và chạy lại transaction theo chính sách engine. Đừng chỉ chạy tiếp câu lệnh cuối trong một transaction đã thất bại hoặc dùng các giá trị đọc cũ không còn hợp lệ.

Cần:
- Rollback/đóng transaction bị lỗi đúng cách.
- Kiểm tra receipt nếu trạng thái commit chưa rõ.
- Đọc lại base/control và điều kiện quyền ghi.
- Revalidate/recompute candidate khi giả định đã thay đổi.
- Retry có giới hạn, backoff và cảnh báo nếu không thể hoàn tất.

Không giữ khóa trong lúc chờ người dùng, gọi API chậm hoặc thực hiện toàn bộ scan nguồn nếu không cần. Stage trước giúp rút ngắn miền transaction, nhưng không bỏ bước xác minh base.

### 10.4 Hai publisher cùng bắt đầu từ G7

Giả sử L42 và L43 cùng xây candidate từ G7.

- L42 publish G8 trước.
- L43 tới bước publish thấy base không còn G7.
- L43 phải dừng/rebase hoặc dùng giao thức merge có kiểm chứng.

Nếu L43 chỉ tăng generation lên9 rồi dùng ảnh stage cũ, nó có thể làm mất các thay đổi của L42.

Một lease hết hạn chưa đủ chặn worker cũ nếu sink vẫn nhận request của nó. Fencing token/epoch có hiệu lực khi nơi cập nhật pointer/dữ liệu kiểm tra token hoặc quyền ghi thực sự được rút. Không chỉ lưu token trong log.

### 10.5 Rollback dữ liệu khác rollback tác động ngoài

Một HTTP request hoặc email gửi trong transaction database có thể đã tới bên nhận trước khi transaction rollback. Database không tự “thu hồi” nó.

Có thể ghi một outbox entry cùng transaction, rồi một dispatcher phát sau commit với định danh/idempotency và giao thức của bên nhận. Outbox giảm khoảng lệch dữ liệu–ý định phát, nhưng không tự hứa mọi tác động ngoài xảy ra đúng một lần.

Replay/backfill cần xác định có được phát hành lại tác động ngoài không. Không để một lần tính lại dữ liệu tự gửi lại thông báo ngoài phạm vi bài.

## 11. Kiểm tra chất lượng tại ranh giới công bố

### 11.1 Kiểm tra input, state và tổng riêng

Với L42, cần ít nhất ba oracle:

```text
Input:
đúng4 record thay đổi trong [100,104).

State cuối:
P1 v2/live/12
P2 v3/deleted/NULL
P3 v1/live/4

Totals:
active_product_count=2
total_quantity=16
```

Count3 và sum16 không tự chứng minh marker P2 đúng. Một state khác có cùng count/sum vẫn có thể sai version hoặc key. So từng hàng, rồi kiểm tra aggregate và frontier.

Tương tự, four source positions chỉ xác nhận fixture này. Một log production có thể có khoảng offset không chứa record ứng dụng được đọc; không mặc định end-start luôn là expected row count.

### 11.2 Kiểm tra bất biến trong candidate đã chốt

SQL minh họa để tính lại totals:

```sql
SELECT
    warehouse_id,
    COUNT(*) AS active_product_count,
    COALESCE(SUM(quantity), 0) AS total_quantity
FROM stage_inventory
WHERE run_id = 'L42'
  AND is_deleted = FALSE
GROUP BY warehouse_id;
```

Khi một kho không còn product hoạt động, query GROUP BY có thể không sinh hàng. Để phục vụ tổng0 theo hợp đồng, cần bắt đầu từ danh sách scope kho rồi left join aggregate/COALESCE phù hợp.

Không để totals cũ tồn tại chỉ vì candidate mới không có hàng để update. Scope rỗng là một trường hợp phải thiết kế, không chỉ là một exception hiếm.

### 11.3 Kết quả kiểm tra phải gắn với artifact đúng

Một chứng nhận:

```text
validation_id
run_specification_id
base_publication
input_manifest
state_artifact_version
totals_artifact_version
schema/transform/policy versions
checks và kết quả
known_exceptions
validated_at
```

Nếu artifact thay đổi sau kiểm tra, chứng nhận không còn áp dụng. Publisher cần đối chiếu reference/checksum/version, không chỉ thấy một dòng “tests passed” cho tên run.

Kiểm tra ứng viên khác với kiểm tra sau publication. Cần đọc qua đúng giao diện phục vụ để xác nhận pointer/view/catalog đã trỏ bản dự định và quyền truy cập phù hợp.

### 11.4 Partial publication phải có hợp đồng riêng

Một số hệ thống cho phép công bố phần hợp lệ khi có record lỗi. Nếu chọn:
- Ghi phạm vi/key/range bị loại.
- Lưu lỗi và trách nhiệm xử lý bền vững.
- Nêu số liệu nào chưa đầy đủ.
- Giữ khả năng correction/backfill.
- Phân biệt COMPLETE với PARTIAL.
- Đảm bảo người đọc nhận status cùng generation.

Không để một predicate lọc record lỗi âm thầm đổi tổng rồi manifest vẫn ghi COMPLETE. Cursor vận hành có thể đã tiến theo chính sách, nhưng độ đầy đủ nghiệp vụ còn giới hạn.

Fixture chính không có partial record. Kỳ vọng là công bố đúng G8 đầy đủ theo M42, hoặc tiếp tục phục vụ G7 và báo trạng thái xây G8 chưa đạt.

## 12. Ma trận kiểm thử lỗi và reader

Một bài kiểm tra có giá trị cần biết lỗi xảy ra tại điểm nào. Dùng failpoint có xác nhận, không chỉ dừng theo thời gian ước lượng.

### 12.1 Phương án transaction chung

| Điểm lỗi | Trạng thái được phép ở bản phục vụ | Điều cần kiểm tra |
| --- | --- | --- |
| Stage chưa xong | G7 | Không đổi cursor/publication |
| Stage xong, validation fail | G7 | Không publish; giữ lý do |
| Sau thay state trong transaction, trước totals | G7 sau rollback | Không có state nửa G8 nhìn thấy |
| Sau totals, trước receipt/control | G7 sau rollback | Toàn bộ transaction bị hủy nếu chưa commit |
| Sau ghi receipt/control, trước COMMIT | G7 nếu rollback | Receipt chưa commit không được coi published |
| COMMIT thành công, phản hồi mất | G8 | Retry nhận receipt, không áp dụng lại |
| Sau COMMIT, trước scheduler SUCCESS | G8 | Đối soát metadata, không ghi lại G7 |
| Writer cũ chạy sau G9 | G9 | Từ chối/lọc theo quyền và base |

Mỗi lần thử cần quan sát từ một reader độc lập với transaction writer. Reader cùng session có thể thấy các thay đổi chưa commit của chính nó; điều đó không đại diện cho người dùng bên ngoài.

### 12.2 Phương án manifest nhiều artifact

| Điểm lỗi | Pointer current | Artifact ứng viên |
| --- | --- | --- |
| Chỉ state G8 đã ghi | G7 | State G8 có thể tồn tại ngoài serving |
| Totals G8 ghi lỗi | G7 | Giữ state candidate để điều tra/retry |
| Cả hai artifact hoàn chỉnh, chưa validate | G7 | Chưa được công bố |
| Validation đạt, chưa CAS pointer | G7 | Bộ G8 sẵn sàng |
| CAS thất bại do base đổi | Bản publisher khác | Candidate phải rebase/đánh giá lại |
| CAS thành công, phản hồi mất | G8 | Receipt/metadata chứng minh đã publish |
| Reader giữ manifest G7 khi G8 publish | G8 cho request mới | Request cũ vẫn đọc đúng G7 còn được giữ |
| Snapshot trong G8 không đọc được | G8 nhưng request báo lỗi hoặc fallback cả bộ có kiểm soát | Không trộn từng bảng với latest |

Không dùng trực tiếp “latest” của từng bảng để kiểm tra bảo đảm của manifest rồi kết luận protocol thất bại. Cũng không bỏ qua thực tế người dùng đang đọc latest ngoài protocol: nếu đó là giao diện được hỗ trợ, thiết kế cần đáp ứng hoặc thay đổi giao diện công bố.

### 12.3 Kiểm tra reader tại đúng cửa sổ rủi ro

Với fixture:
1. Reader A ghim G7.
2. Writer xây candidate G8.
3. Reader B liên tục đọc qua giao diện phục vụ trong lúc publish.
4. Sau publish, reader C resolve bản mới.
5. A phải đọc state/totals G7: P1=10,P2=5,total15.
6. C phải đọc G8: P1=12,P3=4,total16, marker P2v3.
7. B không được thấy một bộ state/totals nửa G7/nửa G8 theo hợp đồng đã chọn.

Trong phương án database, một report nhiều statement không dùng snapshot phù hợp có thể trộn hai phiên bản hoàn chỉnh dù writer atomic. Bài thử cần phân biệt lỗi writer với reader chưa tuân thủ hợp đồng.

### 12.4 Kiểm tra replay và empty scope

- Retry L42 với cùng specification: không đổi lại inventory/totals hoặc làm giảm generation hiện tại.
- Dùng L42 với manifest khác: phải conflict.
- Stage chỉ chứa delta nhưng strategy replace full scope: phải bị từ chối bởi kiểm tra nội dung/coverage.
- Run không delta nhưng range đã xác minh: có receipt/frontier đúng và không xóa dữ liệu.
- Kho hết active product: totals được công bố count0/quantity0 theo hợp đồng.
- Generation cũ bị dọn trong khi reader còn dùng: phải được retention/protocol ngăn hoặc xử lý như lỗi cần sửa.

Một test chỉ check current total16 sau mọi thứ đã xong chưa kiểm tra được khả năng không lộ dữ liệu trung gian.

## 13. Rollback, sửa dữ liệu và giữ lịch sử công bố

### 13.1 Rollback trước commit và quay lại sau publish khác nhau

Trước COMMIT, ROLLBACK của transaction có thể hủy các thay đổi trong miền của nó. Sau khi đã công bố và người dùng đã đọc G8, “quay lại G7” là một publication mới hoặc một thao tác con trỏ có audit, không xóa được việc G8 từng được quan sát.

Cần ghi:
- Bản nào bị thay.
- Lý do.
- Ai/quy trình nào có quyền.
- Input frontier và ảnh hưởng tới độ mới.
- Đầu ra phụ thuộc đã đọc bản nào.

Không sửa receipt L42 thành “chưa từng published” chỉ để lịch sử trông gọn.

### 13.2 Không tự lùi cursor tiếp nhận khi rollback báo cáo

Giả sử C_ingest=104 đã có raw đầy đủ; vì lỗi biến đổi, báo cáo phục vụ quay về G7 với C_published=100.

Có thể giữ C_ingest=104 để không mất bằng chứng thu thập, rồi sửa logic/tính lại từ raw. Không đặt mọi cursor về100 nếu chưa phân tích vai trò của chúng.

Nếu chỉ có một cursor trong thiết kế đơn giản, cần quy trình repair/rebuild rõ trước khi lùi nó. Chạy lại source vào đích cũ phải được idempotency/version bảo vệ.

### 13.3 Correction thường nên là generation mới

Nếu phát hiện quantity P1 của G8 sai, có thể tạo G9 từ input/logic đã sửa, kiểm tra và publish theo protocol. G8 vẫn là lịch sử đã phát hành.

Một nền tảng cho rollback snapshot về G7 có thể hữu ích vận hành, nhưng cần xem:
- Thay đổi hợp lệ nào sau G8 sẽ bị lùi.
- Cursor/metadata khác có khớp snapshot không.
- Marker xóa có bị mất không.
- Consumer downstream cần điều chỉnh thế nào.
- Nguồn để dựng bản sửa còn đủ không.

Rollback một bảng state mà không rollback/đổi totals và manifest tương ứng có thể tái tạo chính tình huống không nhất quán ban đầu.

### 13.4 Audit để tìm đúng phiên bản người dùng thấy

Trả hoặc lưu các trường:
- Publication scope/generation.
- Input manifest/frontier.
- Schema/transform/policy version.
- Validation reference.
- Published_at và status.
- Reader pin/reference nếu cần truy vết request.

Không cần đưa mọi chi tiết hạ tầng lên dashboard người dùng. Nhưng một ID phiên bản hoặc trạng thái đủ rõ giúp họ phân biệt báo cáo cũ, đang chờ và đã sửa.

## 14. Vận hành một giao thức công bố

### 14.1 Theo dõi độ trễ theo từng giai đoạn

Các mốc:
- Input cutoff/frontier.
- Stage complete.
- Validation complete.
- Target commit.
- Publication commit.
- Serving visibility.
- Orchestration reconciled.

Một job compute xong nhanh nhưng chờ publication lock lâu cần cách xử lý khác với một reader cache chưa đổi generation.

Các metric hữu ích:
- Tuổi của bản đang phục vụ.
- Khoảng C_ingest−C_published theo cùng trục phù hợp.
- Số candidate chờ validate/publish.
- Số conflict base/CAS.
- Run commit unknown chưa đối soát.
- Open exception và ảnh hưởng nghiệp vụ.
- Thời gian reader cần giữ generation cũ.
- Dung lượng orphan artifact và thời hạn dọn.

Không trừ hai offset của hai nguồn/partition khác nhau để tạo một con số gap tùy ý. Dùng vector hoặc một metric thời gian đã được ánh xạ hợp lệ.

### 14.2 Quyền sở hữu và runbook

Cần biết:
- Ai sở hữu invariant liên bảng.
- Ai có quyền publish/rollback.
- Ai xử lý commit unknown.
- Ai quản lý schema/candidate retention.
- Reader nào được coi là giao diện hỗ trợ.
- Khi nào phục vụ bản cũ, partial hoặc báo chưa khả dụng.

Cảnh báo nên có scope, run_id, base/current generation, frontier và evidence reference. Một thông điệp “load failed” không giúp biết bản phục vụ hiện tại còn nguyên vẹn hay không.

### 14.3 DDL và quyền không nằm ngoài thiết kế

Transaction semantics của DDL, rename, partition swap hoặc truncate khác nhau theo database/warehouse. Không suy rằng một ví dụ PostgreSQL áp dụng nguyên xi cho mọi nền tảng.

Trước khi chọn chiến lược:
- Kiểm tra DDL có implicit commit không.
- Kiểm tra reader/view/cache giữ metadata cũ thế nào.
- Kiểm tra dependency, foreign key, grants và schema evolution.
- Kiểm tra operation có hỗ trợ rollback/isolation đúng yêu cầu không.
- Kiểm tra table format/catalog/engine phối hợp.

Một table swap có thể là công cụ tốt ở nền tảng hỗ trợ; nó vẫn cần scope, receipt và reader contract đúng.

### 14.4 Mẫu biên bản công bố

```text
Scope và run_id:
Input source generation/range/snapshot:
Base publication:
Candidate artifact/snapshot references:
Schema/code/policy versions:
Các check grain, state, totals và exception:
Publication mechanism: transaction / catalog transaction / manifest CAS
Atomic domain:
Tài nguyên nằm ngoài atomic domain:
Reader contract:
Quyền publish/fencing epoch:
Commit/publication receipt:
C_ingest/C_applied/C_published hoặc cursor đơn theo thiết kế:
Trạng thái commit đã biết hay chưa rõ:
Phương án retry/fallback/rollback:
Retention cho candidate và generation cũ:
Kết quả kiểm thử lỗi:
Giới hạn chưa giải quyết:
```

Bài học cung cấp thiết kế, fixture và SQL minh họa. Nó không khẳng định đã triển khai một database, catalog hay job Spark thật.

## 15. Bài tập

Làm trước khi xem phần hướng dẫn đáp án.

### Bài 1 — Trạng thái trước/sau

Dùng fixture W1.

a. G7 có state active và tổng gì?

b. Sau bốn thay đổi, G8 có state/marker và totals gì?

c. Input có4 record nhưng state có3 hàng và active có2 hàng có phải mất dữ liệu không?

d. Bất biến liên bảng nào cần kiểm tra?

### Bài 2 — Lỗi từng phần

Writer autocommit mỗi bước và dừng sau position102, trước delete P2.

a. State active lúc đó là gì?

b. Tổng từ state là bao nhiêu?

c. Nếu warehouse_totals vẫn15, reader có đang nhìn một G8 hoàn chỉnh không?

d. Nếu cursor đã104, tại sao restart có thể bỏ việc cần làm?

### Bài 3 — Transaction và reader

Writer dùng transaction chung đúng. Reader chạy hai SELECT ở Read Committed: đọc state trước commit G8, totals sau commit.

a. Reader có thể thấy những generation nào?

b. Đây có chứng minh transaction writer đã lộ dữ liệu chưa commit không?

c. Nêu hai cách để report đọc một bộ nhất quán.

### Bài 4 — Manifest publication

State snapshot G8 đã hoàn tất nhưng totals G8 chưa xong.

a. Pointer current nên trỏ đâu?

b. Có thể công bố manifest chỉ ghi tên hai bảng latest không?

c. Reader phải resolve pointer bao nhiêu lần cho một report có nhiều bảng?

d. Nếu reader không đọc được totals của manifest đã ghim, có được tự dùng totals latest không?

### Bài 5 — Retry sau mất phản hồi

Client gửi COMMIT L42 rồi timeout. Database đã commit state/totals/control/receipt.

a. Có thể mặc định L42 thất bại không?

b. Retry cần kiểm tra gì?

c. Nếu W1 đã có G9, retry L42 đã publish đúng trước đó có được ghi cursor104/generation8 lại không?

d. Cùng run_id nhưng manifest khác phải xử lý thế nào?

### Bài 6 — Hai publisher và stage delta

a. L42 và L43 cùng xây từ G7; L42 publish G8. L43 có thể đổi số generation thành9 rồi publish ảnh cũ mà không rebase không?

b. Một lease đã hết hạn có tự ngăn request cũ ghi pointer không?

c. Nếu stage chỉ chứa delta, có được DELETE toàn scope rồi INSERT stage không?

d. Nếu warehouse không còn active product, vì sao GROUP BY đơn thuần có thể bỏ sót hàng totals0?

### Bài 7 — Đánh giá thiết kế công bố

Nhóm đề xuất:

```text
- Đầu run lưu cursor tới upper mới.
- Ghi từng bảng bằng save() riêng.
- Chỉ tạo _SUCCESS sau cùng.
- Reader list file và đọc latest của từng bảng.
- Nếu timeout thì chạy INSERT lần nữa.
- Dọn ngay generation cũ sau publish.
- Nếu rollback báo cáo thì lùi mọi cursor.
```

Chỉ ra các rủi ro và đề xuất một protocol có thể kiểm chứng.

## 16. Hướng dẫn đáp án

### Bài 1

a. P1v1=10,P2v1=5; active_count2,total15,cursor100,generation7.

b. P1v2/live12;P2v3/deleted/null;P3v1/live4. Active_count2,total16,cursor104,generation8,receipt L42.

c. Không. Input là change records, state là mỗi product hiện hành gồm marker, active loại deleted. Phải kiểm tra mọi thay đổi được xử lý đúng chứ không ép ba grain có cùng count.

d. Totals bằng sum/count của state chưa xóa trong cùng generation/scope; state, manifest và frontier công bố khớp input đã được bảo đảm.

### Bài 2

a. P1=12,P2=7,P3=4 đều active.

b.23.

c. Không. Đây là trạng thái trung gian, totals15 không khớp state23 và delete chưa áp dụng.

d. Restart từ104 không tự đọc positions101–103 đã bị vượt qua. Cần repair/replay theo protocol; cursor lớn không khôi phục dữ liệu.

### Bài 3

a. State G7 và totals G8 có thể xuất hiện ở hai statement.

b. Không. Mỗi statement có thể thấy một snapshot hoàn chỉnh khác nhau. Reader đã ghép hai thời điểm.

c. Một statement đọc chung; hoặc transaction đọc có isolation/snapshot phù hợp. Một cách khác là ghim manifest generation và đọc đúng snapshot của cả hai bảng.

### Bài 4

a. G7, cho tới khi đủ artifact và validation của G8.

b. Không, nếu latest mutable không ghim đúng các version đã kiểm tra. Cần snapshot/artifact references và giao thức đọc.

c. Resolve một lần cho scope/report rồi giữ manifest/reference xuyên các bước cần nhất quán.

d. Không. Nó có thể trộn generation. Báo lỗi hoặc fallback cả bộ theo một quyết định có kiểm soát, không fallback từng bảng tùy ý.

### Bài 5

a. Không. Timeout không cho biết commit có hay chưa.

b. Receipt bền vững theo run_id, manifest/scope/code specification và generation. Nếu đúng đã publish, hoàn tất đối soát metadata mà không ghi lại tác động.

c. Không. Receipt đúng cho L42 cho phép nhận diện retry lịch sử; không làm lùi state/control của G9.

d. Báo identity/receipt conflict hoặc tạo run mới có chủ đích. Không overwrite receipt cũ.

### Bài 6

a. Không. Candidate xây từ G7 có thể không chứa thay đổi G8. Cần rebase/recompute hoặc giao thức merge đã chứng minh.

b. Không nếu nơi ghi không kiểm tra epoch/token hoặc quyền cũ vẫn có hiệu lực. Fencing phải được thực thi tại ranh giới commit/publication.

c. Không. Các product không đổi có thể bị mất. Scope replacement cần ảnh cuối đầy đủ hoặc một cơ chế kế thừa rõ; delta phù hợp với merge có hợp đồng.

d. Khi không còn hàng active, GROUP BY không sinh một hàng W1. Cần danh sách scope làm driver hoặc thao tác explicit để tạo totals0 theo hợp đồng.

### Bài 7

- Cursor đầu run có thể vượt dữ liệu chưa commit.
- save riêng tạo miền transaction riêng và có thể lộ bộ kết quả lệch.
- _SUCCESS chỉ có nghĩa khi scope/manifest/reader protocol xác định; tên marker không đủ.
- List file/latest từng bảng có thể đọc candidate hoặc trộn snapshot.
- INSERT retry có thể tạo bản trùng; cần receipt/idempotency và xử lý commit unknown.
- Generation cũ có thể còn reader hoặc rollback/audit tham chiếu.
- Cursor có nhiều vai trò; rollback báo cáo không tự yêu cầu lùi C_ingest.

Protocol phù hợp chốt input/base/specification, stage ngoài serving, kiểm tra, dùng transaction chung khi thực sự cùng miền hoặc publish manifest bằng cập nhật nguyên tử có điều kiện. Reader giữ snapshot/generation, receipt nhận diện retry, writer cũ bị fencing và cursor chỉ tiến theo ranh giới đã bảo đảm. Kiểm thử lỗi trước/sau commit và đọc thực tế để chứng minh người dùng chỉ nhận một bộ hợp lệ.
