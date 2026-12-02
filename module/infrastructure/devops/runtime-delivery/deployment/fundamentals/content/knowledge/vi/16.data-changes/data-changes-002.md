# Mô hình mở rộng, chuyển đổi và thu gọn (expand-contract)

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, một lần triển khai có thể thay đổi cả mã ứng dụng lẫn cấu trúc và cách lưu dữ liệu. Ứng dụng mới có thể cần thêm cột, đổi định dạng, tách bảng hoặc chuyển dữ liệu sang mô hình khác. Những thay đổi này cần được phối hợp với quá trình rollout vì trong một khoảng thời gian, nhiều phiên bản ứng dụng có thể cùng chạy và cùng truy cập một database.

Mô hình **expand-contract** chia thay đổi dữ liệu thành các giai đoạn tương thích. Đầu tiên, hệ thống mở rộng schema theo cách vẫn cho phép phiên bản cũ hoạt động. Tiếp theo, ứng dụng chuyển dần sang cấu trúc mới và dữ liệu được backfill, kiểm tra. Cuối cùng, khi không còn thành phần nào phụ thuộc cấu trúc cũ, nhóm mới thu gọn schema bằng cách xóa phần không còn sử dụng.

Cách tiếp cận này giúp tránh yêu cầu mọi instance ứng dụng và database phải thay đổi đồng thời. Nó đặc biệt hữu ích với rolling deployment, canary, blue-green và các hệ thống có nhiều service hoặc worker cùng dùng một schema.

Sau bài học này, người học có thể:

- Giải thích vì sao thay đổi schema cần tương thích với nhiều phiên bản ứng dụng.
- Phân biệt các giai đoạn expand, chuyển đổi dữ liệu, cutover và contract.
- Thiết kế dual-read hoặc dual-write có kiểm soát trong giai đoạn chuyển tiếp.
- Backfill dữ liệu theo lô với khả năng retry và tiếp tục từ checkpoint.
- Xác minh tính đầy đủ, nhất quán và khả năng đọc dữ liệu mới trước cutover.
- Lập kế hoạch rollback hoặc roll-forward, xử lý lock và migration trong pipeline triển khai.

## 1. Thay đổi dữ liệu là một phần của release

Một thay đổi ứng dụng thường đi kèm thay đổi dữ liệu. Ví dụ, phiên bản mới cần thêm trường trạng thái thanh toán, đổi tên cột khách hàng, chuẩn hóa địa chỉ hoặc tách dữ liệu lớn sang bảng riêng. Nếu schema thay đổi không tương thích, phiên bản cũ có thể lỗi ngay cả khi artifact cũ vẫn chạy bình thường.

Trong rolling deployment, phiên bản cũ và mới thường cùng tồn tại trong một khoảng thời gian. Worker nền, cron job, consumer và các service khác cũng có thể truy cập cùng database. Do đó, schema tại thời điểm chuyển tiếp cần hỗ trợ tất cả phiên bản còn hoạt động.

| Thành phần | Có thể cùng tồn tại trong giai đoạn rollout | Điều cần bảo đảm |
|---|---|---|
| Ứng dụng phiên bản cũ | Có | Vẫn đọc/ghi được schema sau bước expand |
| Ứng dụng phiên bản mới | Có | Hoạt động được khi dữ liệu mới chưa backfill xong |
| Worker nền cũ | Có | Không ghi đè hoặc diễn giải sai dữ liệu mới |
| Worker nền mới | Có | Có thể xử lý cả record cũ và record đã chuyển đổi |
| Migration job | Có thể chạy song song với ứng dụng | Có checkpoint, giới hạn tải và khả năng retry |
| Consumer hoặc service phụ thuộc | Có | Hợp đồng dữ liệu không bị phá vỡ trong chuyển tiếp |

Vì vậy, migration không nên được xem là một lệnh SQL độc lập chạy trước hoặc sau deployment. Nó là một phần của kế hoạch release, cần xác định thứ tự, tương thích, cách quan sát và cách phục hồi.

## 2. Nguyên tắc expand-contract

Expand-contract chia một thay đổi phá vỡ tương thích thành nhiều thay đổi nhỏ, mỗi thay đổi vẫn giữ hệ thống hoạt động.

<box>
  <title>Chuỗi chuyển đổi</title>
</box>

~~~mermaid
flowchart LR
    A["Schema cũ"] --> B["Expand: thêm cấu trúc mới"]
    B --> C["Ứng dụng tương thích cả cũ và mới"]
    C --> D["Backfill và xác minh dữ liệu"]
    D --> E["Cutover: đọc/ghi theo cấu trúc mới"]
    E --> F["Contract: xóa cấu trúc cũ"]
    F --> G["Schema mới hoàn chỉnh"]
~~~

Các giai đoạn chính:

1. **Expand:** thêm cột, bảng, index hoặc cấu trúc mới theo cách không làm phiên bản hiện tại ngừng hoạt động.
2. **Compatibility release:** triển khai ứng dụng có thể làm việc với cả schema cũ và schema mới.
3. **Data migration:** backfill hoặc chuyển đổi dữ liệu hiện có theo từng lô.
4. **Validation:** xác minh dữ liệu mới đầy đủ và đúng trước khi chuyển luồng đọc.
5. **Cutover:** chuyển ứng dụng sang đọc/ghi cấu trúc mới, theo dõi kết quả.
6. **Contract:** chỉ sau khi không còn consumer phụ thuộc cấu trúc cũ, mới xóa cột, bảng hoặc logic cũ.

Không phải thay đổi nào cũng cần dual-write hoặc backfill. Nếu chỉ thêm một cột nullable và không cần chuyển dữ liệu hiện có, quy trình có thể ngắn hơn. Tuy nhiên, nguyên tắc tương thích trong thời gian rollout vẫn cần được giữ.

## 3. Ma trận tương thích giữa phiên bản và schema

Trước khi viết migration, cần lập ma trận cho biết mỗi phiên bản ứng dụng có thể làm việc với từng trạng thái schema nào.

| Phiên bản ứng dụng | Schema cũ | Schema đã expand | Schema đã contract |
|---|---|---|---|
| V1 hiện tại | Hỗ trợ | Phải tiếp tục hỗ trợ | Không còn được phép chạy |
| V2 tương thích | Có thể hỗ trợ | Hỗ trợ | Có thể hỗ trợ |
| V3 sau cutover | Không nhất thiết | Hỗ trợ | Hỗ trợ |
| Worker hoặc consumer cũ | Hỗ trợ | Phải được kiểm tra | Không còn được phép chạy |

Ma trận thực tế phụ thuộc loại thay đổi. Với việc thêm cột mới, V1 thường vẫn hoạt động nếu cột mới nullable hoặc có default phù hợp. Với việc xóa cột cũ, V1 sẽ không hoạt động nếu còn truy cập cột đó. Vì vậy, contract chỉ được thực hiện khi đã xác nhận không còn instance, job, consumer hoặc công cụ vận hành nào cần schema cũ.

Một câu hỏi quan trọng là: nếu rollout bị dừng giữa chừng, trạng thái database hiện tại có còn tương thích với phiên bản đang chạy không? Nếu câu trả lời là không, kế hoạch cần thay đổi trước khi phát hành.

## 4. Giai đoạn Expand: thêm cấu trúc theo hướng tương thích

Expand tạo ra cấu trúc mới nhưng giữ nguyên cấu trúc cũ. Mục tiêu là schema có thể phục vụ cả ứng dụng hiện tại và phiên bản tương thích tiếp theo.

Các thao tác thường gặp:

- Thêm cột nullable.
- Thêm bảng mới mà chưa xóa bảng cũ.
- Thêm index theo cách online hoặc concurrent nếu database hỗ trợ.
- Thêm enum value hoặc trạng thái mới mà consumer cũ có thể bỏ qua.
- Thêm view hoặc compatibility layer.
- Thêm constraint trước ở chế độ kiểm tra hoặc xác minh dữ liệu, sau đó mới enforce.

Ví dụ, bảng orders đang có cột customer_name. Phiên bản mới muốn dùng display_name. Giai đoạn expand thêm cột display_name và giữ customer_name:

~~~sql
ALTER TABLE orders
ADD COLUMN display_name VARCHAR(200);
~~~

Đây là ví dụ SQL minh họa. Cách thêm cột, tác động lock và việc có thể dùng default hay không phụ thuộc hệ quản trị database và phiên bản cụ thể. Với bảng lớn, cần kiểm tra thời gian lock, thời gian thực thi DDL và ảnh hưởng đến workload trước production.

Một số nguyên tắc:

1. Thêm cấu trúc mới trước khi ứng dụng mới phụ thuộc vào nó.
2. Tránh xóa hoặc đổi tên cấu trúc cũ trong cùng release với bước expand.
3. Đánh giá tác động lock, index build, replication lag và transaction dài.
4. Chạy migration theo cơ chế có thể quan sát, có timeout và có cách dừng.
5. Xác minh schema sau migration trước khi tiếp tục rollout.

Expand cần được thiết kế để an toàn khi chạy lại hoặc có bảng migration history để xác định thao tác đã hoàn tất. Không chạy một lệnh thêm cột lặp lại mà không kiểm tra trạng thái nếu database không hỗ trợ idempotency cho lệnh đó.

## 5. Triển khai phiên bản ứng dụng tương thích

Sau khi schema mới được mở rộng, triển khai phiên bản ứng dụng có thể làm việc với cả cấu trúc cũ và mới. Đây là compatibility release.

Ví dụ, V2 có thể:

- Đọc display_name nếu giá trị đã có, nếu chưa thì dùng customer_name.
- Ghi cả hai trường trong thời gian chuyển tiếp nếu cần giữ V1 hoạt động.
- Không yêu cầu mọi record phải được backfill ngay lập tức.
- Xử lý record chưa chuyển đổi theo một quy tắc rõ ràng.
- Không xóa hoặc ghi đè dữ liệu cũ trước khi xác minh dữ liệu mới.

Ứng dụng tương thích phải hoạt động đúng trong mọi trạng thái chuyển tiếp được dự kiến. Cần kiểm thử ít nhất:

- V1 chạy với schema sau expand.
- V2 chạy với schema sau expand nhưng dữ liệu chưa backfill.
- V1 và V2 cùng chạy trong rolling deployment.
- V2 đọc record đã backfill và record chưa backfill.
- Worker cũ và mới cùng xử lý dữ liệu nếu có giai đoạn overlap.

Nếu không thể triển khai một phiên bản tương thích với cả hai schema, cần dùng một bước adapter hoặc release trung gian. Không nên chuyển thẳng từ schema cũ sang schema mới trong khi ứng dụng vẫn đang rollout từng phần.

## 6. Dual-write và dual-read trong giai đoạn chuyển tiếp

Khi dữ liệu được chuyển từ trường hoặc bảng cũ sang cấu trúc mới, ứng dụng có thể cần đọc hoặc ghi ở cả hai nơi trong một khoảng thời gian.

**Dual-write** ghi thay đổi vào cả cấu trúc cũ và mới. Nó giúp phiên bản cũ tiếp tục đọc dữ liệu cũ trong khi phiên bản mới dùng dữ liệu mới.

**Dual-read** đọc từ cấu trúc mới trước, sau đó fallback sang cấu trúc cũ khi dữ liệu mới chưa có hoặc chưa hợp lệ.

Ví dụ logic dual-read:

~~~text
if display_name exists and is valid:
    return display_name
else:
    return customer_name
~~~

Ví dụ dual-write trong cùng transaction database:

~~~sql
BEGIN;

UPDATE orders
SET customer_name = :name,
    display_name = :name
WHERE id = :order_id;

COMMIT;
~~~

Cùng một transaction chỉ bảo đảm tính nguyên tử khi hai lần ghi nằm trong cùng hệ quản trị và transaction boundary hỗ trợ. Nếu ghi sang hai database hoặc gọi một dịch vụ ngoài, không thể giả định cả hai thao tác cùng thành công. Khi đó cần transactional outbox, event-driven synchronization, retry và reconciliation.

Dual-write có một số rủi ro:

- Một nhánh ghi thành công còn nhánh kia thất bại nếu không cùng transaction.
- Hai phiên bản ứng dụng có thể ghi giá trị khác nhau vào hai trường.
- Backfill có thể ghi đè dữ liệu mới hơn nếu không có điều kiện.
- Tăng số thao tác ghi và áp lực lên database.
- Khó xác định trường nào là nguồn dữ liệu chuẩn trong thời gian chuyển tiếp.

Do đó, phải xác định source of truth, quy tắc đồng bộ, thứ tự ưu tiên và thời điểm dừng dual-write. Không giữ dual-write lâu hơn cần thiết.

## 7. Backfill dữ liệu theo lô

Backfill là quá trình điền hoặc chuyển đổi dữ liệu hiện có từ cấu trúc cũ sang cấu trúc mới. Với bảng lớn, không nên mặc định chạy một transaction khổng lồ vì có thể giữ lock lâu, tạo transaction log lớn, làm tăng replication lag hoặc ảnh hưởng truy vấn production.

Một quy trình backfill an toàn thường:

1. Chọn phạm vi record theo khóa chính hoặc partition.
2. Xử lý một batch có giới hạn.
3. Chỉ cập nhật record chưa chuyển đổi hoặc có version thấp hơn.
4. Commit batch độc lập.
5. Lưu checkpoint sau khi batch thành công.
6. Theo dõi tốc độ, lỗi, lock và replication lag.
7. Tiếp tục từ checkpoint nếu job bị dừng.
8. Chạy lại được mà không tạo sai lệch.

Ví dụ pseudocode:

~~~text
checkpoint = load_checkpoint(job_id)

while has_more_records:
    batch = fetch_records_after(checkpoint, batch_size)

    for record in batch:
        transformed = convert(record.customer_name)

        update orders
           set display_name = transformed
         where id = record.id
           and display_name is null

    commit_batch()
    checkpoint = batch.last_id
    save_checkpoint(job_id, checkpoint)
~~~

Điều kiện cập nhật giúp tránh ghi đè giá trị display_name đã được ứng dụng mới ghi sau khi backfill bắt đầu. Trong thực tế, cần xử lý cạnh tranh giữa writer và backfill cẩn thận hơn, có thể dùng updated_at, row version hoặc quy tắc compare-and-set.

Một số lưu ý:

- Batch size cần đủ nhỏ để giảm lock và transaction duration.
- Có throttle để giới hạn CPU, I/O và replication lag.
- Có thể pause/resume khi tải production tăng.
- Backfill phải idempotent hoặc có checkpoint và deduplication.
- Cần lưu số record đọc, cập nhật, bỏ qua và lỗi.
- Nếu dữ liệu thay đổi liên tục, cần chiến lược bắt kịp thay đổi phát sinh trong lúc backfill.

Backfill không nên chạy âm thầm. Nó là một workload production cần dashboard, alert, owner và giới hạn tài nguyên giống các job quan trọng khác.

## 8. Đồng bộ thay đổi phát sinh trong lúc backfill

Trong khi backfill quét dữ liệu cũ, ứng dụng vẫn có thể tạo hoặc cập nhật record. Nếu không có cơ chế đồng bộ, một record có thể bị backfill bằng giá trị cũ sau khi người dùng vừa cập nhật giá trị mới.

Một số chiến lược:

- **Dual-write:** ứng dụng ghi cả hai cấu trúc trong cùng transaction nếu có thể.
- **Change Data Capture (CDC):** ghi nhận thay đổi phát sinh và áp dụng sang cấu trúc mới.
- **Updated-at/version check:** chỉ backfill khi record chưa thay đổi kể từ lúc đọc.
- **Write pause ngắn:** tạm dừng luồng ghi trong một cửa sổ kiểm soát nếu nghiệp vụ cho phép.
- **Reconciliation pass:** chạy một lượt đối chiếu sau backfill để tìm record thiếu hoặc lệch.

Ví dụ, backfill đọc customer_name của order 100 là “An”. Trong lúc đó người dùng sửa tên thành “Bình” và ứng dụng mới ghi display_name là “Bình”. Nếu backfill sau đó ghi đè display_name thành “An”, dữ liệu mới sẽ bị mất. Điều kiện cập nhật chỉ khi display_name còn null có thể tránh trường hợp này, nhưng không giải quyết mọi mô hình dữ liệu. Nếu giá trị mới có thể là null hợp lệ hoặc cần đồng bộ nhiều thuộc tính, cần version hoặc timestamp đáng tin cậy.

CDC có thể giúp bắt kịp thay đổi liên tục, nhưng phải kiểm tra thứ tự event, khả năng replay, schema evolution và xử lý duplicate. CDC không tự giải quyết xung đột logic giữa hai writer.

## 9. Xác minh dữ liệu trước khi cutover

Không nên chuyển toàn bộ luồng đọc sang cấu trúc mới chỉ vì backfill job báo hoàn tất. Cần kiểm tra dữ liệu theo cả số lượng và nội dung.

Các kiểm tra thường dùng:

- Số record cần chuyển đổi so với số record đã có giá trị mới.
- Số record còn thiếu hoặc có giá trị không hợp lệ.
- So sánh checksum hoặc hash theo partition.
- So sánh kết quả truy vấn nghiệp vụ giữa cấu trúc cũ và mới.
- Kiểm tra unique constraint, foreign key và quan hệ dữ liệu.
- Kiểm tra các trường hợp biên như null, Unicode, dữ liệu dài hoặc giá trị cũ bất thường.
- Đối chiếu số liệu tổng hợp như tổng tiền, số đơn hàng hoặc số trạng thái theo nhóm.
- Theo dõi CDC lag và xác nhận không còn event chưa áp dụng.

Ví dụ truy vấn đếm record còn thiếu:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE display_name IS NULL;
~~~

Truy vấn này chỉ có ý nghĩa nếu display_name phải có giá trị cho mọi record trong phạm vi. Nếu null hợp lệ, cần lọc theo điều kiện nghiệp vụ phù hợp.

Có thể chạy shadow read: ứng dụng đọc dữ liệu cũ để trả kết quả cho người dùng, đồng thời đọc cấu trúc mới trong nền để so sánh nhưng không dùng kết quả mới cho response. Cần giới hạn tải và tránh để shadow query gây quá tải database.

Cutover chỉ nên bắt đầu khi các tiêu chí dữ liệu đạt, chênh lệch được giải thích và owner dữ liệu chấp thuận.

## 10. Cutover: chuyển sang cấu trúc mới

Cutover là thời điểm ứng dụng chuyển nguồn đọc hoặc ghi chính sang cấu trúc mới. Đây là một bước thay đổi hành vi cần có release gate và khả năng quan sát.

Một trình tự có thể là:

1. Xác nhận backfill và reconciliation hoàn tất.
2. Xác minh không còn record thiếu ngoài phạm vi được chấp nhận.
3. Bật đọc từ cấu trúc mới cho một cohort hoặc một phần traffic.
4. So sánh metric và kết quả nghiệp vụ với đường đọc cũ.
5. Mở rộng dần sang toàn bộ traffic.
6. Chuyển source of truth sang cấu trúc mới nếu thiết kế yêu cầu.
7. Theo dõi trong một khoảng thời gian trước khi contract.

Feature flag có thể điều khiển read path hoặc write path, nhưng phải có fallback và audit. Khi chuyển nguồn đọc, cần biết một số instance có thể còn chạy revision cũ. Nếu một số instance đọc cũ và một số đọc mới, dữ liệu phải nhất quán trong suốt giai đoạn overlap.

Không nên cutover và contract trong cùng một bước nếu chưa có thời gian xác minh. Giữ cấu trúc cũ thêm một thời gian giúp phục hồi ứng dụng dễ hơn, nhưng chỉ khi việc giữ lại không tạo rủi ro dữ liệu hoặc bảo mật.

## 11. Contract: loại bỏ cấu trúc cũ

Contract là giai đoạn thu gọn schema sau khi đã xác minh mọi consumer chuyển sang cấu trúc mới. Các thao tác có thể gồm:

- Xóa cột cũ.
- Xóa bảng hoặc view không còn dùng.
- Xóa index dư thừa.
- Bỏ dual-write và fallback logic.
- Xóa compatibility code.
- Enforce constraint mới.
- Thu hồi quyền hoặc job chỉ phục vụ migration cũ.

Contract thường là bước khó đảo ngược hơn expand. Trước khi thực hiện, cần xác minh:

1. Không còn phiên bản ứng dụng cũ đang chạy.
2. Không còn worker, cron, report hoặc script vận hành truy cập cấu trúc cũ.
3. Không còn consumer ngoài hệ thống phụ thuộc schema cũ.
4. Backfill và reconciliation đã đạt tiêu chí.
5. Source of truth mới đã được xác nhận.
6. Có backup hoặc phương án phục hồi phù hợp.
7. DDL có kế hoạch xử lý lock và thời gian thực thi.

Nếu có consumer không được kiểm soát hoặc chưa xác minh, nên trì hoãn contract. Việc giữ cấu trúc cũ thêm một release có thể ít rủi ro hơn xóa quá sớm.

## 12. Quản lý lock, transaction và tác động production

DDL và backfill có thể ảnh hưởng trực tiếp đến traffic. Một lệnh ALTER TABLE có thể cần lock; tạo index có thể tiêu thụ I/O; transaction dài có thể giữ phiên bản row cũ và làm phình storage; migration lớn có thể tăng replication lag.

Trước khi chạy migration, cần đánh giá:

- Loại lock và thời gian giữ lock của database.
- Kích thước bảng và số lượng record.
- Tác động đến query plan và index.
- Thời gian transaction và lượng transaction log.
- Replication lag và khả năng failover.
- Giới hạn connection và tải nền.
- Cơ chế timeout, cancel và retry.
- Hành vi khi migration bị ngắt giữa chừng.

Không nên giả định mọi DDL đều online hoặc mọi database có cùng semantics. Một số hệ thống hỗ trợ concurrent index creation hoặc online schema change; một số thao tác vẫn có thể khóa bảng hoặc chặn truy vấn. Cần kiểm tra tài liệu của hệ quản trị database và thử trên bản sao dữ liệu có kích thước tương đương.

Migration nên có lịch sử rõ ràng, mã định danh, checksum hoặc version. Một migration đã chạy thành công không nên bị chỉnh sửa trực tiếp trong repository theo cách làm lịch sử triển khai không còn khớp. Thay đổi mới nên được thể hiện bằng migration tiếp theo.

## 13. Rollback và roll-forward trong thay đổi dữ liệu

Không phải migration nào cũng có thể đảo ngược. Việc xóa cột hoặc gộp dữ liệu có thể làm mất thông tin; rollback schema không thể tự khôi phục giá trị đã bị xóa.

| Giai đoạn | Khả năng quay lại | Cách xử lý |
|---|---|---|
| Sau expand, trước khi ứng dụng mới dùng schema | Thường dễ | Có thể giữ schema mở rộng và dừng release |
| Sau compatibility release | Thường có thể rollback code nếu schema vẫn tương thích | Giữ cấu trúc mới và chạy phiên bản cũ đã kiểm tra |
| Trong backfill | Phụ thuộc cách ghi và checkpoint | Pause/resume, sửa job hoặc tiếp tục backfill |
| Sau cutover đọc | Có thể quay lại nếu dữ liệu cũ còn đồng bộ | Chuyển read path về cũ sau khi xác minh |
| Sau khi chỉ ghi cấu trúc mới | Rollback khó hơn nếu cấu trúc cũ không được cập nhật | Roll-forward hoặc đồng bộ dữ liệu ngược có kiểm soát |
| Sau contract/xóa dữ liệu cũ | Thường không thể rollback đơn giản | Restore/PITR hoặc roll-forward theo kế hoạch dữ liệu |

**Rollback** đưa ứng dụng hoặc cấu hình về trạng thái trước. **Roll-forward** áp dụng một migration hoặc phiên bản mới để sửa trạng thái hiện tại. Khi dữ liệu đã thay đổi theo cách không đảo ngược, roll-forward thường an toàn hơn việc cố gắng khôi phục schema cũ mà không có dữ liệu đầy đủ.

Cần tách rollback ứng dụng khỏi rollback dữ liệu. Việc deploy image cũ không tự động đảo ngược migration. Runbook phải nêu rõ schema version hiện tại, migration đã chạy và khả năng tương thích của rollback target.

## 14. Phối hợp expand-contract với CI/CD

Pipeline nên chia migration thành các bước có thể kiểm soát, thay vì gộp mọi thay đổi dữ liệu vào một script chạy không điều kiện.

Một luồng tham khảo:

~~~mermaid
flowchart TD
    A["Review schema change"] --> B["Kiểm tra compatibility và migration plan"]
    B --> C["Deploy expand migration"]
    C --> D["Verify schema"]
    D --> E["Deploy compatibility release"]
    E --> F["Run backfill theo batch"]
    F --> G["Validate và reconcile dữ liệu"]
    G --> H{"Đạt tiêu chí cutover?"}
    H -->|Không| I["Pause, điều tra và sửa"]
    I --> F
    H -->|Có| J["Cutover read/write path"]
    J --> K["Quan sát trong cửa sổ xác minh"]
    K --> L{"Không còn consumer cũ?"}
    L -->|Không| M["Giữ schema cũ và tiếp tục theo dõi"]
    M --> K
    L -->|Có| N["Approval cho contract"]
    N --> O["Contract migration"]
    O --> P["Verify schema cuối"]
~~~

Các cổng kiểm tra có thể gồm:

- Migration review và xác nhận tương thích.
- Dry-run hoặc thử trên bản sao dữ liệu.
- Kiểm tra lock và thời gian thực thi.
- Xác minh expand schema.
- Kiểm thử phiên bản cũ và mới cùng tồn tại.
- Theo dõi backfill throughput, error và lag.
- Xác minh số record, checksum và business invariant.
- Phê duyệt cutover.
- Xác nhận không còn consumer cũ trước contract.
- Phê duyệt contract migration có tác động phá hủy.

Expand và contract có thể là hai release khác nhau, thậm chí cách nhau nhiều ngày hoặc nhiều tuần. Việc tách ra giúp có thời gian quan sát và giảm rủi ro khi cần dừng giữa chừng.

## 15. Ví dụ: đổi customer_name thành display_name trong bảng orders

Giả sử bảng orders có trường customer_name. Một phiên bản mới muốn chuẩn hóa tên hiển thị thành display_name để hỗ trợ thêm quy tắc định dạng.

**Bước 1 — Expand:** thêm display_name nullable, giữ customer_name. Kiểm tra lock và migration trên staging.

**Bước 2 — Compatibility release:** triển khai V2. V2 đọc display_name nếu đã có, nếu chưa thì fallback sang customer_name. Khi ghi order mới, V2 ghi cả hai trường trong cùng transaction database. V1 vẫn hoạt động vì customer_name chưa bị xóa.

**Bước 3 — Backfill:** job chuyển các record cũ theo batch. Job chỉ cập nhật display_name khi record chưa có giá trị mới hơn, ghi checkpoint và có thể chạy lại.

**Bước 4 — Reconciliation:** so sánh số record, kiểm tra dữ liệu bất thường và đối chiếu các trường hợp đã được người dùng cập nhật trong lúc backfill.

**Bước 5 — Cutover:** sau khi dữ liệu đạt tiêu chí, bật read path mới cho một nhóm traffic. Theo dõi kết quả và mở rộng đến toàn bộ instance. V2 tiếp tục giữ fallback trong thời gian xác minh.

**Bước 6 — Stop dual-write:** khi không còn V1 hoặc consumer cũ, chuyển source of truth sang display_name. Giữ customer_name trong thời gian an toàn để có thể phục hồi ứng dụng nếu cần.

**Bước 7 — Contract:** ở một release sau, xác nhận không còn code, report, worker hay script dùng customer_name. Sau khi phê duyệt, xóa cột cũ và loại bỏ fallback logic.

Nếu có lỗi sau bước 5, nhóm có thể chuyển read path về customer_name nếu dual-write vẫn giữ hai trường đồng bộ. Nếu đã dừng dual-write và chỉ ghi display_name, rollback về V1 có thể không an toàn; cần đồng bộ ngược có kiểm soát hoặc roll-forward. Nếu cột customer_name đã bị xóa, phục hồi cần backup/PITR hoặc một migration mới.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Đổi tên hoặc xóa cột trong cùng release với code mới | Phiên bản cũ lỗi trong rolling deployment | Thêm cấu trúc mới trước, xóa ở contract release |
| Chạy backfill một transaction khổng lồ | Lock lâu, log lớn và ảnh hưởng production | Chia batch, checkpoint và throttle |
| Backfill ghi đè dữ liệu mới | Mất cập nhật phát sinh trong lúc chuyển đổi | Dùng version/timestamp và điều kiện update |
| Không xác định source of truth | Dual-write tạo hai giá trị khác nhau | Định nghĩa quyền ghi và quy tắc đồng bộ |
| Chuyển read path trước khi xác minh | Người dùng nhận dữ liệu thiếu hoặc sai | Validation và shadow read trước cutover |
| Contract quá sớm | Worker hoặc phiên bản cũ không còn hoạt động | Kiểm tra mọi consumer và release cũ |
| Giả định migration có thể rollback | Mất dữ liệu khi thao tác đảo ngược | Phân loại migration và chuẩn bị roll-forward |
| Không theo dõi replication lag | Replica chậm hoặc failover không an toàn | Giám sát lag và giới hạn tốc độ backfill |
| Sửa migration đã chạy | Lịch sử schema giữa môi trường lệch nhau | Tạo migration mới có version |
| Không kiểm thử V1/V2 cùng tồn tại | Lỗi chỉ xuất hiện trong cửa sổ rollout | Compatibility test và staging rehearsal |
| Chạy DDL không đánh giá lock | Request bị block hoặc timeout | Thử nghiệm theo database engine và kích thước thực |
| Không có người phê duyệt contract | Thay đổi phá hủy xảy ra ngoài kiểm soát | Release gate và data owner approval |

## 17. Checklist trước khi thay đổi schema

### Thiết kế và tương thích

- [ ] Xác định schema hiện tại và schema đích.
- [ ] Có ma trận tương thích cho ứng dụng, worker và consumer.
- [ ] Expand không làm phiên bản hiện tại ngừng hoạt động.
- [ ] Xác định source of truth trong giai đoạn dual-read/write.
- [ ] Có kế hoạch xử lý dữ liệu mới phát sinh trong lúc backfill.

### Migration và backfill

- [ ] Migration có version và được review.
- [ ] Đã đánh giá lock, transaction, index và replication lag.
- [ ] Backfill chạy theo batch có throttle và checkpoint.
- [ ] Backfill có thể retry hoặc resume an toàn.
- [ ] Có metric cho số record, lỗi và tiến độ.
- [ ] Có cơ chế tránh ghi đè dữ liệu mới.

### Validation và cutover

- [ ] Đã kiểm tra record thiếu, sai định dạng và business invariant.
- [ ] Có shadow read hoặc so sánh kết quả nếu phù hợp.
- [ ] CDC hoặc cơ chế bắt kịp thay đổi đã đạt độ trễ yêu cầu.
- [ ] Data owner xác nhận tiêu chí cutover.
- [ ] Có release gate để dừng nếu dữ liệu không đạt.

### Contract và phục hồi

- [ ] Không còn ứng dụng, worker, report hoặc script dùng schema cũ.
- [ ] Có thời gian quan sát sau cutover.
- [ ] Contract được tách khỏi expand và có phê duyệt riêng.
- [ ] Biết thao tác nào rollback được và thao tác nào phải roll-forward.
- [ ] Backup/PITR và runbook dữ liệu được xác minh.
- [ ] Release record ghi schema version, migration ID và kết quả xác minh.

## 18. Kết luận

Expand-contract giúp thay đổi schema và dữ liệu qua nhiều release nhỏ mà vẫn duy trì khả năng hoạt động của các phiên bản ứng dụng đang cùng tồn tại. Expand mở cấu trúc mới theo hướng tương thích; compatibility release cho phép ứng dụng làm việc với cả hai dạng; backfill và validation chuyển dữ liệu có kiểm soát; cutover chuyển luồng đọc/ghi; contract chỉ loại bỏ cấu trúc cũ khi không còn consumer phụ thuộc.

Thành công của mô hình phụ thuộc vào ma trận tương thích, source of truth, thứ tự commit, checkpoint, quan sát backfill và điều kiện phê duyệt contract. Khi migration được xem là một phần của kế hoạch release và có phương án roll-forward rõ ràng, đội ngũ có thể thay đổi dữ liệu trong lúc triển khai liên tục mà giảm nguy cơ downtime, mất dữ liệu và rollback không an toàn.
