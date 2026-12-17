# Thực hiện resnapshot, tái đồng bộ và sửa sai dữ liệu đích

Một bảng đích có thể vẫn cập nhật đều nhưng đã thiếu một nhóm khóa từ sự cố cũ. Reset checkpoint rồi chạy lại connector không tự sửa phần thiếu, và có thể gây cộng trùng hoặc ghi lùi dữ liệu. Khi lịch sử nguồn đã hết hạn, replay từ vị trí cũ còn có thể không khả thi.

Resnapshot và tái đồng bộ cần bắt đầu từ chẩn đoán, phạm vi và bằng chứng, sau đó dựng trạng thái ứng viên, nối với thay đổi mới và công bố có kiểm soát. Trong Data Engineering, quy trình này áp dụng cho kho dữ liệu hoặc lakehouse, pipeline theo lô hoặc thời gian thực. Spark, dbt, bộ điều phối, kiểm tra chất lượng, lineage và DataOps cần cùng giữ các mốc nguồn/đích và phiên bản logic để việc sửa có thể kiểm chứng.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt replay, resnapshot, reconciliation và tính lại logic.
- Chọn sửa theo khóa/phạm vi hoặc dựng lại khi có căn cứ.
- Lập kế hoạch nối snapshot nhất quán với CDC đang tiếp tục phát sinh.
- Phát hiện dữ liệu thiếu, thừa, sai phiên bản và sai giá trị ở cùng ranh giới.
- Công bố thế hệ mới mà không làm dữ liệu lùi hoặc xóa nhầm thay đổi mới.
- Nêu những thông tin không thể phục hồi khi nguồn lịch sử đã mất.

## 2. Phân biệt các hoạt động

| Hoạt động | Mục tiêu | Đầu vào cần có | Giới hạn chính |
|---|---|---|---|
| Replay | Đọc lại phạm vi thay đổi đã có | Log/raw/audit đủ và đọc được | Không dùng được dữ liệu đã hết hạn hoặc thiếu metadata cần thiết |
| Resnapshot | Lấy lại trạng thái nguồn tại một ranh giới được xác định | Snapshot/export nhất quán theo scope | Không tự tái tạo mọi thay đổi lịch sử đã mất |
| Reconciliation — đối soát/điều hòa | So nguồn và đích để tìm/sửa lệch | Tham chiếu cùng phạm vi, mốc và grain | Không tự có snapshot hay thứ tự nếu nguồn không cung cấp |
| Recompute | Tính lại đầu ra với logic/phiên bản được chọn | Dữ liệu đầu vào, logic và phụ thuộc phù hợp | Đổi logic có thể chủ đích đổi kết quả, khác sửa capture |
| Rebootstrap | Thiết lập lại một thế hệ đồng bộ từ nền mới | Snapshot, handoff và trạng thái vận hành mới | Cần kế hoạch cutover, quyền, phục hồi và downstream |

Một lần sửa có thể kết hợp nhiều hoạt động. Ví dụ resnapshot các đơn, replay phần CDC sau snapshot, rồi recompute tổng hợp downstream.

Không dùng từ “chạy lại” mà không nói đầu vào, logic và ý định. Tái hiện một báo cáo cũ và tạo báo cáo đã điều chỉnh theo thông tin hiện tại là hai mục tiêu khác nhau.

## 3. Chẩn đoán trước khi sửa

### 3.1. Dấu hiệu cần điều tra

- Đối soát thiếu/thừa khóa, đúng số dòng nhưng sai thành viên.
- Bảng có phiên bản cũ hơn nguồn tại cùng mốc.
- Hard delete không được phản ánh.
- Giao dịch nguồn chỉ có một phần ở đích.
- Cùng event/version có payload xung đột.
- Connector không đọc tiếp được do vị trí nguồn hết hạn.
- Thay schema, đơn vị hoặc mapping khiến giá trị sai dù capture đủ.
- Bản snapshot ban đầu không được nối đúng với thay đổi.

Cần phân biệt capture, parse, áp trạng thái, công bố và downstream. Nếu lỗi nằm ở mapping amount, resnapshot cùng dữ liệu qua mapping sai sẽ tạo lại cùng lỗi.

### 3.2. Giữ bằng chứng trước thao tác

Ghi nguồn/namespace, phạm vi nghi ngờ, thời điểm phát hiện, snapshot/position nguồn, target snapshot, checkpoint, phiên bản mã/schema và chênh đối soát. Có thể giữ bản tham chiếu hoặc snapshot đích cũ trong thời hạn được phép.

Không cần dừng mọi luồng mặc định. Có thể tiếp tục capture bền trong khi chặn một đầu ra không đủ điều kiện công bố, nếu kiến trúc hỗ trợ và giới hạn được theo dõi. Mục tiêu là không mất thêm bằng chứng hoặc thay đổi mới.

### 3.3. Một số dư lệch không xác định được nguyên nhân duy nhất

Thiếu amount 10 có thể là thiếu một dòng 10, thừa một dòng -10, sai tiền ở một khóa hoặc hai chênh lệch bù nhau. Cần so khóa, phiên bản, loại thao tác và giá trị cùng phạm vi.

`MAX(timestamp)` mới không chứng minh không còn khoảng thiếu. Job xanh cũng không chứng minh đích đủ lịch sử.

## 4. Chọn phạm vi sửa có cơ sở

| Phạm vi | Khi có thể phù hợp | Điều cần bảo vệ |
|---|---|---|
| Một tập khóa | Biết chính xác khóa sai và nguồn trả được trạng thái đúng | Khóa bị đổi/xóa, phiên bản, quan hệ và downstream |
| Một khoảng/partition nghiệp vụ | Lỗi tập trung ở một phạm vi và đủ dữ kiện tái tính | Dòng chuyển ra/vào phạm vi, múi giờ và dữ liệu muộn |
| Một bảng | Lệch rộng hoặc không tin mô hình trạng thái bảng | Snapshot nhất quán, delete và tải nguồn |
| Một nhóm bảng | Bất biến/quan hệ liên bảng bị ảnh hưởng | Ranh giới nguồn và công bố nhiều bảng |
| Một thế hệ toàn bộ capture | Checkpoint/handoff hoặc state không còn đáng tin | Đủ lịch sử/nền mới, cutover, dữ liệu cũ và quyền |

Sửa ít nhất không đồng nghĩa luôn tốt nhất: nếu không biết phần nào đã mất, vá những khóa hiện quan sát được có thể bỏ lỗi khác. Dựng lại toàn bộ cũng không mặc định an toàn hơn vì tạo tải, thời gian và rủi ro chuyển giao.

Chọn theo bằng chứng, mức phục vụ, khả năng nguồn và năng lực kiểm chứng. Ghi giả định và điều kiện xem lại khi còn chưa chắc.

## 5. Điều gì còn phục hồi được khi log đã mất?

### 5.1. Trạng thái hiện tại khác lịch sử sự kiện

Một snapshot hiện tại có thể giúp xây lại bảng đơn mới nhất. Nó không tự cho biết mọi phiên bản trung gian đã xảy ra, thời điểm xóa trước đây hoặc trạng thái từng được công bố.

Nếu log chỉ giữ 7 ngày nhưng cần dựng lại mọi thay đổi 90 ngày, snapshot hôm nay không thay thế 83 ngày thiếu. Có thể dùng raw/audit/lịch sử khác nếu chúng còn đủ schema, thứ tự và quyền; nếu không, phải nêu giới hạn.

### 5.2. Dữ liệu tham chiếu và logic cũng là đầu vào

Giữ payload nhưng chỉ còn bảng tỷ giá/phân loại hiện tại có thể không tái hiện kết quả quá khứ. Cần xác định mục tiêu dùng thuộc tính hiện tại hay tại thời điểm sự kiện và giữ phiên bản phù hợp.

Đổi kiểu đích rộng hơn không khôi phục chữ số đã bị làm tròn ở lớp trước. Resnapshot có thể lấy lại giá trị đúng nếu nguồn còn chính xác, nhưng không tạo lại những phiên bản nguồn đã ghi đè.

### 5.3. Dữ liệu đã kết thúc vòng đời

Nhu cầu sửa không tự cho phép lấy lại hoặc giữ mọi dữ liệu ngoài chính sách. Quyền, phạm vi mục đích, retention và các yêu cầu xử lý dữ liệu cần được áp dụng cho snapshot ứng viên, staging và log sửa.

Nếu đầu vào bắt buộc không còn hợp lệ hoặc không tồn tại, ghi rõ phần không thể phục hồi và chuyển thành quyết định sản phẩm/phạm vi. Không báo đã resync đầy đủ những gì chưa có bằng chứng.

## 6. Lập kế hoạch resnapshot và handoff

### 6.1. Các điều kiện cần xác định

```text
Phạm vi bảng/khóa và bộ lọc
Schema và phiên bản logic
Ranh giới snapshot nguồn và mối liên hệ với CDC
Những thay đổi mới phải giữ trong khi snapshot chạy
Nơi lưu candidate và ledger tiến độ
Ngân sách nguồn, tài nguyên, retention và thời hạn
Điều kiện đối soát, cutover và quay lại
Các sản phẩm downstream, quyền và chủ sở hữu
```

Không có một thứ tự thủ công “lấy offset rồi query toàn bảng” đúng cho mọi nguồn. Snapshot và position phải được nối theo giao thức nguồn/connector hỗ trợ. Nếu không có, cần phương án khác hoặc nêu mức nhất quán yếu hơn.

### 6.2. Dựng thế hệ ứng viên

```mermaid
flowchart LR
    A[Snapshot nguồn tại ranh giới S] --> C[Candidate generation]
    B[CDC sau S được giữ bền] --> D[Áp thay đổi theo giao thức]
    C --> D
    D --> E[Candidate tại mốc H]
    E --> F[Đối soát khóa, phiên bản và giá trị]
    F --> G[Công bố thế hệ mới]
    G --> I[Làm mới downstream và theo dõi]
    J[Đầu ra đang phục vụ] -. tiếp tục trong phạm vi chính sách .-> G
```

Candidate giúp kiểm tra mà không sửa trực tiếp sản phẩm đang được dùng từng phần. Không bắt buộc luôn sao chép đầy đủ; một phạm vi sửa có thể có ứng viên giới hạn phù hợp nếu hợp đồng cho phép.

### 6.3. Bắt kịp dữ liệu mới

Snapshot lớn mất thời gian; nguồn vẫn có thể insert/update/delete. Cần giữ đủ CDC từ ranh giới phù hợp rồi áp vào candidate đến một mốc H được xác nhận.

Không lấy dòng snapshot cũ ghi đè sau một thay đổi mới mà thiếu version/giao thức. Không bỏ delete phát sinh trong lúc snapshot chạy. Kiểm tra overlap bằng semantics nguồn chứ không chỉ `DISTINCT` trên payload.

### 6.4. Lịch sử nguồn phải đủ cho cả quá trình

Nếu snapshot kéo dài hơn phần log có thể đọc lại, candidate có thể không bắt kịp. Cần retention/buffer đủ, cảnh báo tiến độ và kế hoạch khi không còn lịch sử.

Tài nguyên replay cần vừa xử lý backlog vừa theo kịp thay đổi mới. Throughput lớn hơn tốc độ phát sinh trong một lần thử chưa bảo đảm mọi giờ cao điểm và mọi loại giao dịch.

## 7. Ví dụ xuyên suốt: count đúng nhưng dữ liệu lệch

### 7.1. Snapshot nguồn S100

Cùng namespace và grain một dòng/đơn hiện tại, amount theo đơn vị giả định. Nguồn cung cấp snapshot đầy đủ nhất quán S100, nối được với CDC qua giao thức của fixture:

| Đơn | Version | Amount |
|---|---:|---:|
| O1 | 5 | 120 |
| O2 | 3 | 200 |
| O4 | 1 | 50 |

Có 3 đơn hoạt động, tổng 370. Trong phạm vi snapshot, không có O9.

### 7.2. Đích đang sai tại cùng mốc đối chiếu

| Đơn | Version | Amount |
|---|---:|---:|
| O1 | 4 | 100 |
| O2 | 3 | 200 |
| O9 | 1 | 40 |

Đích cũng có 3 dòng nhưng tổng 340. Nó thiếu O4, thừa O9 và giữ O1 sai phiên bản/giá trị.

Phân rã chênh nguồn trừ đích:

```text
+20: O1 cần 120 thay 100
+50: thiếu O4
-40: thừa O9
= +30
```

Chỉ sửa tổng amount thêm 30 sẽ không làm tập khóa và phiên bản đúng. Cần sửa cấu trúc trạng thái theo dữ kiện.

### 7.3. CDC sau snapshot

Trong fixture, vị trí 101–103 so được trong cùng phạm vi nguồn và có thứ tự rõ:

| Vị trí | Thay đổi |
|---:|---|
| 101 | O1 v6 update amount 150 |
| 102 | O2 v4 delete |
| 103 | O5 v1 insert amount 70 |

Không có thay đổi khác trong phạm vi bài. Đây là dữ kiện, không phải quy tắc mọi log position đều liên tục.

Candidate từ S100 sau áp 101–103 có:

| Đơn | Version | Trạng thái | Amount hoạt động |
|---|---:|---|---:|
| O1 | 6 | active | 150 |
| O2 | 4 | deleted/tombstone theo thiết kế | — |
| O4 | 1 | active | 50 |
| O5 | 1 | active | 70 |

Có **3 đơn hoạt động**, tổng **270**. Bảng trạng thái có thể có thêm dòng tombstone O2; không được coi count mọi dòng trạng thái là số đơn hoạt động.

### 7.4. Resnapshot hiện tại không cần bịa version xóa cho O9

Candidate mới từ snapshot đầy đủ không tạo O9. Điều đó không tự cung cấp một source delete version cho O9, nên không được bịa version 100 chỉ vì snapshot mang tên S100.

Để một replay cũ không chèn lại O9, cần baseline/tiến độ nguồn hoặc generation và routing được quản lý: các thay đổi đã thuộc phần snapshot bao phủ không được tự áp lại ngoài giao thức như thay đổi mới. Nếu phiên bản vị trí có nhiều partition, baseline phải giữ đủ cấu trúc theo nguồn.

Một bảng trống mới mà cho mọi raw cũ đi vào không có baseline đúng vẫn có thể tái sinh dữ liệu không còn trong snapshot. Thế hệ mới không thay việc xác định phạm vi lịch sử đã được tính vào nền.

## 8. Hai cách sửa nguy hiểm khi nguồn vẫn chạy

### 8.1. Upsert snapshot cũ vào bảng hiện tại

Nếu bảng hiện tại đã áp delete O2 v4 rồi snapshot S100 mang O2 v3 được upsert không guard, O2 có thể sống lại. O1 v6 cũng có thể bị ghi lùi thành v5.

Guard phiên bản và giao thức handoff có thể bảo vệ những trường hợp đó, nhưng phải biết version nguồn có đủ và áp cho cả xóa. Không suy `MERGE` tự hiểu dữ liệu nào mới hơn.

### 8.2. Xóa mọi khóa không có trong snapshot cũ

Tại vị trí 103, O5 là đơn mới hợp lệ nhưng không có trong snapshot S100. Nếu anti-join snapshot S100 với bảng hiện tại rồi xóa mọi khóa không khớp, có thể xóa nhầm O5 cùng với O9.

So vắng mặt chỉ có nghĩa khi cùng mốc và phạm vi. Dùng candidate theo S100 rồi catch up là một hướng rõ hơn cho fixture. In-place reconciliation cũng có thể được thiết kế bằng khóa/phạm vi, snapshot và điều kiện đồng thời đủ, nhưng không chỉ là một lệnh delete không khớp.

### 8.3. Dừng connector không tự tạo snapshot nguồn

Ứng dụng nguồn vẫn có thể ghi trong khi connector dừng. Cần ranh giới nguồn, buffer và thời hạn đọc lại; không xem dừng tiến trình capture là đã khóa trạng thái nghiệp vụ.

Nếu chọn tạm dừng ghi hoặc một cơ chế quiescence được hỗ trợ, phải có phạm vi và kế hoạch được thống nhất. Không thêm gián đoạn toàn hệ thống như một điều kiện mặc định khi kiến trúc đã có giao thức snapshot phù hợp.

## 9. Đối soát candidate tại cùng ranh giới

### 9.1. Kiểm tra tham chiếu trước

Tham chiếu nguồn phải đủ scope, có khóa duy nhất và kiểu/đơn vị rõ. Candidate cũng cần grain và snapshot cố định trong lúc kiểm tra. Count hoặc thống kê ước lượng không tự thành một manifest hoàn tất chính xác.

Nếu nguồn đang ở H105 mà candidate H103, không trực tiếp so dữ liệu hiện tại rồi quy mọi chênh thành lỗi capture. Cần cùng H hoặc điều hòa theo những thay đổi được biết giữa hai mốc.

### 9.2. SQL tìm thiếu, thừa và khác giá trị

Các ví dụ PostgreSQL dùng hai bảng đã được giới hạn cùng scope/mốc. Khóa đầy đủ là `(source_system, tenant_id, order_id)`, các thành phần không null và duy nhất theo hợp đồng.

```sql
-- Khóa kỳ vọng chưa có ở candidate.
SELECT e.source_system, e.tenant_id, e.order_id
FROM expected_at_h AS e
WHERE NOT EXISTS (
    SELECT 1 FROM candidate_at_h AS c
    WHERE c.source_system = e.source_system
      AND c.tenant_id = e.tenant_id
      AND c.order_id = e.order_id
);

-- Khóa ngoài phạm vi kỳ vọng hiện tại.
SELECT c.source_system, c.tenant_id, c.order_id
FROM candidate_at_h AS c
WHERE NOT EXISTS (
    SELECT 1 FROM expected_at_h AS e
    WHERE e.source_system = c.source_system
      AND e.tenant_id = c.tenant_id
      AND e.order_id = c.order_id
);

-- Cùng khóa nhưng khác version hoặc amount.
SELECT
    e.source_system, e.tenant_id, e.order_id,
    e.source_version AS expected_version,
    c.source_version AS candidate_version,
    e.amount AS expected_amount,
    c.amount AS candidate_amount
FROM expected_at_h AS e
JOIN candidate_at_h AS c
  ON c.source_system = e.source_system
 AND c.tenant_id = e.tenant_id
 AND c.order_id = e.order_id
WHERE e.source_version IS DISTINCT FROM c.source_version
   OR e.amount IS DISTINCT FROM c.amount;
```

Nếu đích chuẩn hóa hoặc bỏ source version theo hợp đồng, cần cách đối soát tương đương có nghĩa; không so hai cột không tương ứng chỉ vì cùng tên version. Dữ liệu đã xóa phải được so theo giao diện hoạt động hoặc trạng thái đầy đủ tương ứng ở hai bên.

### 9.3. Tổng theo nhóm và giá trị biên

Bổ sung tổng tiền theo ngày/tenant, số xóa, phiên bản, null, trạng thái và các ranh giới thời gian. Tổng toàn bảng khớp không chứng minh mọi khóa hoặc nhóm đúng.

Nếu dùng hash/checksum logic, ghi cách chuẩn hóa, null, kiểu và phạm vi. Lấy mẫu có thể hỗ trợ điều tra nhưng không chứng minh mọi khóa đầy đủ nếu điều kiện nghiệm thu yêu cầu toàn tập.

## 10. Điều kiện cutover

### 10.1. Không công bố lùi tiến độ ngoài chủ đích

Candidate bắt kịp H103 nhưng đầu ra đang phục vụ đã ở H105 không được tự chuyển về H103 rồi gọi là nâng cấp đồng bộ. Cần chọn mốc chuyển, cho candidate bắt kịp, hoặc một quy trình chấp nhận trạng thái tạm được công bố rõ.

Có thể phối hợp ranh giới ghi/công bố, buffer thay đổi mới và chuyển routing theo giao thức. Không có một lệnh cutover chung cho mọi engine.

### 10.2. Người ghi cũ không được tiếp tục tác động sai

Sau đổi thế hệ, writer cũ còn chạy có thể ghi tiếp vào bảng mà reader vừa chuyển tới hoặc thay pointer trở lại. Cần kiểm soát quyền ghi, fencing/generation hoặc điều phối phù hợp.

Một lease hết hạn không tự khiến mọi process cũ dừng. Điều kiện commit/routing phải bảo vệ ranh giới thực tế theo thiết kế.

### 10.3. Người đọc cần một phiên bản nhất quán

Một bảng có thể được chuyển bằng giao diện/snapshot được hỗ trợ. Một sản phẩm nhiều bảng cần biết snapshot nào thuộc cùng generation, và reader phải giữ generation đó trong phạm vi công việc cần nhất quán.

Đọc latest riêng từng bảng có thể trộn trước/sau cutover dù từng bảng commit đúng. Một alias/view đổi được không có nghĩa mọi cache, công cụ BI và query dài đã chuyển đồng thời.

### 10.4. Quyền và hợp đồng phải đi cùng

Candidate đúng dữ liệu nhưng thiếu policy hoặc được cấp quyền rộng hơn là chưa đủ điều kiện phục vụ. Kiểm tra chủ sở hữu, quyền, nhãn, cột, view và các consumer bắt buộc sau chuyển.

Không để tạo bảng mới trong quá trình sửa làm mất điều kiện lọc tenant/hạn chế cột. Những điều đó là một phần hợp đồng sản phẩm, không chỉ việc quản trị sau khi xong dữ liệu.

## 11. Sau cutover và khả năng quay lại

Theo dõi độ mới, missing/unexpected keys, xung đột, lỗi reader, query latency và tải nguồn. Có thể giữ thế hệ cũ theo thời hạn được chấp nhận để đối chiếu, không giữ vô hạn ngoài chính sách.

Quay lại con trỏ dữ liệu cũ có thể làm mất các thay đổi mới đã phát sinh sau cutover nếu thế hệ cũ không còn bắt kịp. Cần kế hoạch replay/catch-up hoặc giao thức quay lại đã thiết kế, không chỉ nhớ tên bảng cũ.

Nếu người dùng hoặc ứng dụng đã nhận đầu ra mới, rollback dữ liệu không tự thu hồi các quyết định/tác động họ đã thực hiện. Cần chủ sở hữu sản phẩm quyết định thông báo và phạm vi xử lý khi có chênh đáng kể.

Không dọn snapshot, raw, checkpoint hoặc tệp cũ trước khi biết những reader/consumer và nhu cầu phục hồi còn tham chiếu. Bảng hiện tại đọc tốt không chứng minh mọi lịch sử được cam kết vẫn còn truy cập được.

## 12. Tải nguồn và chi phí sửa

Resnapshot có thể quét nhiều dữ liệu, giữ snapshot lâu và cạnh tranh với ứng dụng. Cần ngân sách kết nối, I/O, thời gian, băng thông và cơ chế giảm tải đã thống nhất.

Có thể tận dụng export/replica theo giao diện được phép nhưng cần xem độ trễ, consistency và vai trò replica. Một replica phục vụ failover không mặc định có toàn tài nguyên dành cho resnapshot.

Dựng candidate có thể làm dữ liệu cũ/mới cùng tồn tại và tăng chi phí lưu, compute, metadata, checkpoint. Ghi rõ số đo theo ranh giới, không chỉ kích thước bảng hoạt động sau khi sửa.

Đọc bù vài khóa có thể ít tốn hơn toàn bảng, nhưng nếu query không có cấu trúc truy cập phù hợp nó vẫn có thể scan rộng. Đo kế hoạch và tác động thực, không dùng số khóa yêu cầu như đại diện trực tiếp cho tải nguồn.

## 13. Phục hồi chính quy trình sửa

Quy trình resync cũng có thể lỗi. Cần các trạng thái bền:

```text
Planned
Snapshot captured theo phạm vi
Candidate built
CDC catch-up at H
Validated at H
Published generation
Downstream refreshed
Old generation retired theo chính sách
```

Định danh kế hoạch/capture, input snapshot, phạm vi chunk, logic version và target generation phải ổn định qua retry. Không tạo một snapshot nguồn mới rồi âm thầm trộn với những phần của snapshot cũ.

Thử lỗi sau ghi candidate trước công bố, sau công bố trước ACK, trong handoff và khi writer cũ còn hoạt động. Nếu một phần đã commit, retry cần tra hoặc có hiệu ứng idempotent, không cộng lại dữ liệu hoặc làm generation lùi.

Một status done không thay bằng chứng dữ liệu. Cần liên hệ ledger với commit có thẩm quyền và kết quả kiểm tra. Không tự sửa checkpoint để làm trạng thái nhìn hoàn tất khi candidate chưa có hoặc chưa đúng.

## 14. Spark, dbt, lineage và DataOps

Spark có thể đọc snapshot, chuẩn hóa CDC và dựng candidate theo khóa/version. Cần dùng giao thức bảng khi ghi lakehouse, không di chuyển/xóa tệp trực tiếp làm metadata mất tham chiếu.

Các mô hình dbt downstream có thể cần full refresh hoặc nạp bù một phạm vi, tùy materialization và lỗi. Không chạy full refresh mọi mô hình theo thói quen nếu phạm vi độc lập đã được xác định; cũng không chỉ chạy phần ngày mới khi lịch sử đã đổi.

Lineage giúp tìm các bảng, view và sản phẩm chịu ảnh hưởng. Nó không tự suy mọi khoảng ngày của window/trạng thái; cần logic nghiệp vụ để xác định phạm vi recompute.

Bộ điều phối giữ các mốc snapshot/catch-up/công bố, hạn chế đồng thời và chặn các bước không đạt kiểm tra. DataOps giữ kế hoạch, bằng chứng, mã, schema, quyền, cấu hình và runbook có phiên bản. Khi lỗi được sửa, cần kiểm tra nguyên nhân đã được loại bỏ để resync không chỉ làm đích đúng tạm thời.

## 15. Bộ kiểm tra nghiệm thu

| Nhóm | Điều cần chứng minh |
|---|---|
| Snapshot | Đủ scope và consistency đã chọn, có ranh giới với CDC |
| Capture | Thay đổi trong lúc dựng được giữ đủ và đọc lại được |
| State | Khóa/phiên bản/xóa được áp đúng, không ghi lùi |
| Reconciliation | Thiếu/thừa/trùng/xung đột và giá trị được đối chiếu cùng H |
| Retry | Lặp cùng kế hoạch không nhân dữ liệu hoặc quên phần đã lưu |
| Cutover | Không lùi ngoài hợp đồng, writer/reader chuyển đúng giao thức |
| Nhiều bảng | Reader dùng đúng tập snapshot/generation |
| Quyền | Bảng mới và các đường truy cập giữ chính sách |
| Downstream | Tổng hợp/cache/bản xuất cần thiết đã nhận phiên bản đúng |
| Phục hồi | Lỗi giữa các bước có đường tiếp tục/quay lại có kiểm chứng |
| Vòng đời | Dọn cũ không phá khả năng đọc lại/phục hồi còn được cam kết |

Chọn độ sâu theo rủi ro và scope, nhưng không tuyên bố đã thử một khả năng chưa có bằng chứng. Một lần query đúng sau cutover không thay mọi phép kiểm tra handoff hoặc lỗi đồng thời.

## 16. Bài tập phân tích

### 16.1. Đề bài

Dùng S100, đích sai và CDC 101–103 ở phần 7. Các câu hỏi:

1. Tìm khóa thiếu, khóa thừa, phiên bản/giá trị sai tại S100.
2. Tính tổng source/target tại S100 và phân rã chênh lệch.
3. Dựng trạng thái candidate sau áp CDC đến H103; đếm hoạt động và tổng amount.
4. Vì sao upsert snapshot S100 sau CDC có thể làm O2 sống lại?
5. Vì sao xóa mọi khóa hiện tại vắng trong S100 có thể xóa nhầm O5?
6. Có cần tự tạo source delete version cho O9 bằng số 100 không? Làm sao ngăn raw cũ tái chèn nó?
7. Log 90 ngày đã mất, chỉ có snapshot hiện tại. Có thể cam kết tái tạo mọi phiên bản 90 ngày không?
8. Candidate H103, đích đang phục vụ H105. Cần làm rõ gì trước cutover?
9. Nêu ít nhất bốn điểm lỗi cần thử trong quy trình sửa.

### 16.2. Phần tự đối chiếu

**Câu 1:** Thiếu O4, thừa O9, O1 ở v4 amount 100 thay vì v5 amount 120; O2 khớp dữ kiện. Count mỗi bên cùng 3 không chứng minh đúng.

**Câu 2:** Source 370, target 340. Chênh source trừ target là 30, gồm +20 sửa O1, +50 thêm O4, -40 loại O9 khỏi phạm vi ứng viên.

**Câu 3:** O1 v6 amount 150, O4 v1 amount 50, O5 v1 amount 70 hoạt động; O2 v4 đã xóa. Có 3 đơn hoạt động, tổng 270. Bảng có tombstone có thể có 4 khóa trạng thái, không phải 4 đơn hoạt động.

**Câu 4:** O2 v3 còn ở snapshot cũ, trong khi v4 đã xóa. Ghi đè không version/giao thức đúng có thể tái tạo v3. O1 cũng có thể lùi từ v6 xuống v5.

**Câu 5:** O5 được thêm sau S100 nên vắng trong snapshot đó nhưng hợp lệ ở H103. Sự vắng mặt chỉ dùng làm bằng chứng xóa khi cùng phạm vi và ranh giới được xác nhận.

**Câu 6:** Không bịa version xóa từ tên snapshot. Candidate mới không có O9; baseline/tiến độ hoặc generation phải bảo đảm các thay đổi đã được snapshot bao phủ không bị áp lại như mới. Dùng cấu trúc vị trí đúng nguồn và kiểm soát routing/replay, không chỉ xóa ledger rồi nhận lại mọi raw.

**Câu 7:** Không, trừ khi còn nguồn raw/audit/lịch sử khác đủ thông tin và hợp lệ. Snapshot chỉ có trạng thái tại ranh giới của nó, không tạo lại phiên bản trung gian đã mất. Cần nêu rõ phần phục hồi được và giới hạn.

**Câu 8:** Phải chọn mốc chuyển và yêu cầu độ mới, giữ thay đổi mới, cho candidate bắt kịp hoặc có hợp đồng trạng thái tạm rõ. Xem writer cũ, reader, quyền, cache, nhiều bảng và khả năng quay lại. Không gọi chuyển về H103 là hoàn tất cập nhật khi sản phẩm cần H105 mà không giải thích.

**Câu 9:** Snapshot dở; CDC thiếu đoạn khi handoff; lỗi sau candidate commit trước ledger/ACK; cutover khi writer cũ còn chạy; reader mở nhiều bảng khác thế hệ; hết retention; lỗi policy; dữ liệu nguồn đổi schema giữa quy trình. Mỗi phép thử cần trạng thái và bằng chứng kỳ vọng.

## 17. Câu hỏi tự kiểm tra

- Khi nào replay đủ sửa lỗi, khi nào cần một snapshot nền mới?
- Resnapshot có thể phục hồi trạng thái nhưng không phục hồi lịch sử theo những cách nào?
- Vì sao cả upsert và anti-join delete đều có thể sai khi dùng snapshot cũ lên đích mới?
- Một baseline theo nhiều partition cần giữ thông tin gì để không nhảy qua phần thiếu?
- Tham chiếu generation có giá trị gì nếu reader vẫn mở latest từng bảng riêng?
- Sau sửa, cần thay đổi metric/kiểm tra nào để phát hiện sớm cùng nguyên nhân tái diễn?

Tái đồng bộ đáng tin là một quy trình có phạm vi, ranh giới nguồn và bằng chứng công bố. Khi chẩn đoán đúng nguyên nhân, dựng candidate từ đầu vào đủ, bắt kịp CDC và cutover theo hợp đồng, nhóm có thể sửa trạng thái đích mà vẫn giữ dữ liệu mới, khả năng truy vết và những giới hạn lịch sử được công bố rõ.