# Mô phỏng dừng sau khi ghi đích nhưng trước khi lưu offset và đối chiếu kết quả phát lại

Một consumer có thể ghi dữ liệu đích thành công rồi dừng trước khi lưu vị trí đọc tiếp. Khi khởi động lại, nó đọc lại những record đã có hiệu lực. Bài thực hành này kiểm tra liệu đường áp dụng có giữ đúng trạng thái, version xóa và tổng amount qua khoảng lỗi đó hay không.

Dữ liệu và các mốc mong đợi lấy từ tình huống `phat-lai-cdc` — “Khôi phục đơn hàng ở ranh giới snapshot và log”. Đây là bản ghi mô phỏng sau chuyển đổi, không phải định dạng message Debezium nguyên bản. Khi chạy cùng Debezium/Kafka thật, người học cần lưu message thật và mapping trường; các kết quả dưới là oracle của bộ dữ liệu, không là báo cáo một lần chạy hạ tầng đã được thực hiện sẵn.

## 1. Mục tiêu và sản phẩm bài nộp

Bạn sẽ thực hiện ba đường chạy riêng:

1. Chạy liên tục từ snapshot qua toàn bộ log.
2. Chạy tới điểm dừng cố ý sau khi đích đã ghi nhưng offset còn cũ, rồi khởi động lại.
3. Dựng lại từ snapshot ban đầu vào một đích thử độc lập và chạy lại cùng dữ liệu.

Cần nộp bảng sau từng dòng với state khóa, quyết định áp/bỏ qua, lý do và vị trí đọc tiếp theo partition; thêm bằng chứng vị trí đã lưu bền vững tại điểm lỗi. Đối chiếu final state, version xóa, total và checkpoint giữa ba đường chạy.

Không chỉ nộp một dòng “tổng cuối 130”. Tổng khớp chưa chứng minh record nào đã được xử lý, O1 có bị sống lại tạm thời hay checkpoint có đúng ranh giới.

## 2. Dữ kiện nguyên vẹn của tình huống

### 2.1. Snapshot ban đầu

```csv
order_id,version,amount
O1,2,100
O2,1,60
```

State ban đầu có O1 v2 amount 100 và O2 v1 amount 60, tổng 160. Đề không cho đơn vị tiền tệ; mọi tổng trong bài dùng đúng đơn vị amount của bộ dữ liệu, không tự ghi VND/USD hoặc quy đổi.

### 2.2. Log mô phỏng

Đọc đúng thứ tự dòng:

```csv
partition,offset,order_id,version,op,amount
0,10,O1,2,upsert,100
1,20,O2,2,upsert,75
0,11,O1,3,upsert,120
1,21,O3,1,upsert,40
0,12,O1,4,delete,
0,13,O1,,tombstone,
0,14,O1,3,upsert,120
1,22,O2,3,upsert,90
```

Không đổi thứ tự để làm phép tổng dễ hơn. Offset chỉ so sánh trong cùng partition. Cột version tăng theo từng order, độc lập với offset; upsert mang giá trị thay thế.

Dòng P0/14 có offset cao hơn dòng delete P0/12 nhưng version 3 thấp hơn version xóa 4. Nó mô phỏng dữ liệu cũ được phát lại vào một vị trí transport mới hơn.

### 2.3. Các mốc bắt buộc

| Mốc của đề | State/tổng mong đợi | Vị trí liên quan |
|---|---|---|
| Sau ba dòng đầu | O1 = 120, O2 = 75; tổng 195 | Lưu next P0 = 12, P1 = 21 |
| Ghi thêm O3 và xóa O1, rồi dừng | Active còn O2/O3; tổng 115 | Vị trí đã lưu vẫn 12/21 |
| Khởi động lại | Đọc lại từ 12/21, giữ O1 delete version 4 | Tombstone không xóa mốc version |
| Kết thúc | O2 v3 = 90; O3 v1 = 40; tổng 130 | Next P0 = 15, P1 = 23 |

Nếu 15/23 cũng là hai vị trí cuối log theo quy ước next của lần thử, lag còn lại từng partition bằng 0. Không từ điều kiện mô phỏng này suy số offset cuối thực tế của một topic khác.

## 3. Hợp đồng state và quyết định áp dụng

### 3.1. So sánh theo khóa

Với upsert/delete có version nghiệp vụ hợp lệ:

```text
Chưa có key → khởi tạo trạng thái theo operation hợp lệ
Incoming version lớn hơn version đã biết → áp thay đổi mới
Incoming version nhỏ hơn version đã biết → bỏ hiệu ứng cũ
Incoming version bằng version đã biết:
  cùng operation/nội dung có nghĩa → bỏ hiệu ứng lặp
  nội dung hoặc operation mâu thuẫn → báo conflict theo hợp đồng
```

Không lấy Kafka offset hoặc thời điểm nhận để thay version nghiệp vụ. Đừng chỉ kiểm tra order_id đã tồn tại rồi bỏ mọi thay đổi tiếp theo.

### 3.2. Upsert là thay thế

O2 từ amount 60 lên 75 nghĩa state mới là 75, không là 135. O1 từ 100 lên 120 nghĩa state mới là 120, không là 220.

Tổng active nên được suy từ state hiện hành hoặc được duy trì bằng một giao thức delta/idempotency tương đương đã kiểm chứng. Cộng amount của mọi message không tạo chỉ tiêu của bài.

### 3.3. Delete giữ mốc phiên bản

Sau delete O1 v4, O1 không nằm trong tập active. Nơi kiểm soát phiên bản vẫn phải biết O1 đã ở trạng thái xóa version 4.

Nếu chỉ xóa row active rồi quên version, upsert O1 v3 ở P0/14 có thể được coi là một key mới và khôi phục sai đơn hàng. Dữ liệu không có row active không đồng nghĩa chưa từng có key đó.

### 3.4. Tombstone đi đường riêng

Dòng tombstone có value thông điệp rỗng, version/amount để trống theo đề. Nó không là upsert version 0, không là delete nghiệp vụ mới có version tự đoán và không được reset mốc xóa 4.

Sau khi xử lý đúng tombstone, tiến độ transport có thể tiến theo hợp đồng consumer. State O1 vẫn DELETED v4; không sửa fingerprint/version của key thành payload rỗng.

### 3.5. Cùng version phải so phần nội dung có nghĩa

Với upsert, amount là một phần nội dung cần đối chiếu. Với delete của bộ này, amount trống không được chuyển thành 0 để giả tạo nội dung.

Fingerprint/canonical payload, nếu dùng, cần bao gồm operation và dữ kiện nghiệp vụ thích hợp, loại metadata delivery được phép khác qua retry. Hai task cùng đọc rồi cùng ghi cũng cần cơ chế phối hợp đúng; một phép so sánh local chưa tự an toàn khi chạy song song.

## 4. Thiết kế đích thử có thể giữ version xóa

### 4.1. Hai cách biểu diễn hợp lệ

Có thể dùng một bảng canonical state với cờ xóa và một view active, hoặc bảng active riêng cùng bảng version control. Nếu chọn hai bảng, thao tác active và mốc version cần commit nhất quán trong phạm vi đích hỗ trợ.

Bài cần nhìn rõ hai khái niệm:

```text
Active state: những đơn hiện được tính amount
Version control: version/operation cuối đã biết của mọi key cần bảo vệ
```

Sau điểm lỗi, active có hai row O2/O3. Version control vẫn biết ba key, gồm O1 DELETED v4.

### 4.2. Schema minh họa cho một state table

SQL sau là thiết kế đích thử quan hệ, không là yêu cầu mọi lakehouse phải có cùng DDL:

```sql
CREATE TABLE lab_order_state (
    run_id text NOT NULL,
    order_id text NOT NULL,
    last_version bigint NOT NULL,
    is_deleted boolean NOT NULL,
    amount bigint,
    last_operation text NOT NULL,
    PRIMARY KEY (run_id, order_id),
    CHECK (
        (is_deleted AND amount IS NULL)
        OR
        (NOT is_deleted AND amount IS NOT NULL)
    )
);

CREATE TABLE lab_read_checkpoint (
    run_id text NOT NULL,
    partition_id integer NOT NULL,
    next_offset bigint NOT NULL,
    PRIMARY KEY (run_id, partition_id)
);
```

Đây là schema minh họa cho một namespace lab mới đã chuẩn bị. Không chạy tạo/xóa vào bảng có dữ liệu cần bảo toàn; dùng run_id/namespace riêng cho từng đường chạy theo kế hoạch môi trường thử.

Với bảng canonical này, query active phải lọc is_deleted = false. Không cộng amount hoặc đếm mọi row version control như các đơn đang hoạt động.

### 4.3. Ghi state phải đủ bền vững trước failpoint

Một quyết định upsert/delete cần cập nhật amount/cờ xóa/version nhất quán theo cơ chế sink. Không ghi version 4 trước ở một commit rồi xóa active sau ở commit khác mà không có giao thức giải thích khoảng lỗi.

Nếu dữ liệu chỉ ở RAM hoặc request write mới được gửi, chưa đủ gọi là “đã ghi đích” của bài. Cần xác nhận commit hoặc evidence authoritative tương ứng.

### 4.4. Checkpoint được tách để tạo đúng khoảng lỗi

Trong bài thử, state write và lưu vị trí là hai ranh giới riêng. Cố ý giữ checkpoint ở sau dòng ba, ghi dữ liệu dòng bốn/năm rồi dừng trước cập nhật checkpoint.

Đây là lịch lỗi để kiểm tra đường chịu replay, không phải lý do phá một giao thức atomic/checkpoint mà engine đang hỗ trợ. Nếu dùng engine tích hợp, phải chọn cơ chế fault injection và quan sát đúng ranh giới của nó.

## 5. Vị trí đã đọc và vị trí đã lưu

### 5.1. Next offset của bài

Trước đoạn log, bộ đọc mô phỏng bắt đầu tại P0 = 10, P1 = 20. Đó là phạm vi khởi đầu của fixture, không khẳng định lịch sử trước đó của một Kafka cluster thật đã được xử lý.

Sau khi hoàn tất record offset x trong partition của bộ này, vị trí đọc tiếp là x + 1. Phép cộng chỉ áp dụng cho các vị trí mô phỏng đã cho; không tự mở rộng sang token nguồn khác.

### 5.2. Hai vector cần ghi riêng

```text
candidate/read-next: vị trí tiếp tục ứng dụng đã đi tới trong lần chạy
persisted-next: vị trí đã lưu bền vững để restart sử dụng
```

Sau ba dòng đầu, cả hai là `{P0:12, P1:21}` khi checkpoint đã được xác nhận. Sau dòng bốn/năm, candidate tới `{P0:13, P1:22}` nhưng persisted vẫn `{P0:12, P1:21}` theo điểm dừng của đề.

Không chỉ chụp số mới nhất trong bộ nhớ rồi gọi đó là offset đã commit. Nếu cleanup/close tự lưu candidate, lần thử không còn tạo đúng khoảng lỗi cần kiểm tra.

### 5.3. Kafka thật và fixture phải có mapping

Các offset CSV là dữ kiện mô phỏng sau chuyển đổi. Khi chạy bằng adapter fixture, nó có thể dùng đúng vector đó để chọn dòng còn phải đọc, giữ thứ tự CSV.

Nếu đưa dữ liệu qua topic Kafka thật, ghi actual topic/partition/offset và mapping tới dòng fixture. Chỉ seek trực tiếp 12/21 nếu topic thử thực sự đã được chuẩn bị có đúng ý nghĩa tại hai mốc đó. Không sửa message/artifact để giả rằng Kafka tự tạo đúng số của đề.

Nếu chưa có mapping phù hợp, chưa được khẳng định consumer thật đã restart đúng checkpoint mô phỏng. Bảng oracle vẫn dùng nguyên số được giao để đối chiếu logic.

### 5.4. Không có offset chung cho hai partition

MAX của 15 và 23 không biểu diễn tiến độ toàn nguồn. State version của O1 cũng không so với offset O2 để phân xử mới/cũ.

Giữ vector và namespace ở checkpoint, log và bài nộp. Khi đọc lại, lọc mỗi dòng theo vị trí của partition tương ứng rồi giữ lịch thứ tự dòng của fixture.
## 6. Đề thực hành và trình tự chạy

### 6.1. Ba namespace đích độc lập

Chuẩn bị ba run_id hoặc namespace tương đương, ví dụ `continuous-001`, `crash-replay-001`, `rebuild-001`. Mỗi đường chạy có state/checkpoint riêng; không để ledger hoặc snapshot khởi tạo của đường này tác động đường khác.

Chỉ dùng những tài nguyên thử đã được cấp. Không cần xóa một bảng dùng chung để tạo mỗi ca; có thể dùng phạm vi run_id đã định nghĩa. Bài nộp ghi rõ nơi lưu từng namespace và evidence.

### 6.2. Các bước phải thực hiện

```text
A. Chạy liên tục:
   nạp snapshot ban đầu, khởi tạo next 10/20
   đọc tám dòng theo đúng thứ tự
   áp state và lưu checkpoint theo chính sách đã ghi
   chụp final state/version control/checkpoint

B. Chạy có lỗi:
   nạp snapshot vào namespace mới, next 10/20
   xử lý ba dòng đầu, xác nhận state 195 và persisted next 12/21
   ghi O3 và delete O1 vào đích, chưa lưu next mới
   xác nhận state active 115, O1 delete v4, persisted vẫn 12/21
   dừng bộ xử lý ở đúng khoảng này
   khởi động lại không seed đè state, đọc checkpoint đã lưu thật
   phát lại phần còn lại và chụp kết quả

C. Dựng lại:
   vào namespace thứ ba, nạp lại đúng snapshot ban đầu
   chạy cùng tám dòng theo thứ tự
   đối chiếu với A/B
```

Không đánh dấu B đã đạt nếu thực tế persisted next đã là 13/22 tại lúc dừng. Đó là một lịch dừng khác, dù final total có thể vẫn bằng 130.

### 6.3. Tách phần đề với oracle

Trước khi xem các bảng ở phần sau, tự điền bảng cho từng dòng. Cần ghi state active và mốc version đã xóa, không chỉ số tổng.

Những bảng dưới là gợi ý tự đối chiếu của fixture. Kết quả chạy thực cần có timestamp/run/evidence riêng, không chép bảng expected thành bảng observed.

## 7. Oracle cho lần chạy liên tục

### 7.1. Quy ước hiển thị

`v2:100` nghĩa key ACTIVE version 2, amount 100. `XÓA v4` nghĩa không có trong tập active nhưng version control còn mốc xóa 4. Dấu `—` nghĩa chưa có key trong baseline/log đã xử lý.

Trong đường liên tục minh họa, có thể lưu checkpoint sau mỗi dòng khi state/việc xử lý record đã đủ bền vững theo hợp đồng. Cột next là vị trí đủ điều kiện tiếp tục sau dòng đó; nếu implementation chọn lưu theo batch, phải ghi thêm persisted vector thực thay vì mặc định chúng luôn bằng nhau.

### 7.2. Bảng từng dòng

| Sau dòng | Quyết định và lý do | O1 | O2 | O3 | Tổng active | Next P0 | Next P1 |
|---|---|---|---|---|---:|---:|---:|
| Snapshot | Khởi tạo baseline đúng dữ kiện | v2:100 | v1:60 | — | 160 | 10 | 20 |
| 1: P0/10 | Bỏ hiệu ứng lặp: O1 cùng v2, cùng 100 | v2:100 | v1:60 | — | 160 | 11 | 20 |
| 2: P1/20 | Thay O2 bằng v2:75, mới hơn v1 | v2:100 | v2:75 | — | 175 | 11 | 21 |
| 3: P0/11 | Thay O1 bằng v3:120, mới hơn v2 | v3:120 | v2:75 | — | 195 | 12 | 21 |
| 4: P1/21 | Thêm O3 v1:40, key mới | v3:120 | v2:75 | v1:40 | 235 | 12 | 22 |
| 5: P0/12 | Xóa active O1, giữ delete version 4 | XÓA v4 | v2:75 | v1:40 | 115 | 13 | 22 |
| 6: P0/13 | Xử lý tombstone, không đổi state/version xóa | XÓA v4 | v2:75 | v1:40 | 115 | 14 | 22 |
| 7: P0/14 | Bỏ bản cũ: upsert v3 thấp hơn delete v4 | XÓA v4 | v2:75 | v1:40 | 115 | 15 | 22 |
| 8: P1/22 | Thay O2 bằng v3:90, mới hơn v2 | XÓA v4 | v3:90 | v1:40 | 130 | 15 | 23 |

### 7.3. Các mốc đối soát

Sau ba dòng: `120 + 75 = 195`. Sau dòng bốn: `120 + 75 + 40 = 235`. Sau dòng năm: `75 + 40 = 115`. Sau dòng cuối: `90 + 40 = 130`.

O1 không được quay lại tập active ở dòng bảy. Không chỉ kiểm tra cuối mới biết điều đó; chụp state ngay sau dòng bảy để phát hiện một hệ thống đã sống lại tạm thời rồi bị thao tác khác che đi.

Trong bộ này không có thao tác sau dòng bảy xóa lại O1, nên nếu nó sống lại với amount 120 thì total cuối còn sai rõ thành 250.

## 8. Tạo điểm dừng sau ghi đích, trước lưu vị trí

### 8.1. Xác nhận checkpoint A sau dòng ba

Trong namespace `crash-replay-001`, xử lý tới dòng ba và xác nhận từ nơi lưu bền vững:

```text
Active:
  O1 v3 amount 120
  O2 v2 amount 75
Total = 195
Persisted next:
  P0 = 12
  P1 = 21
```

Gọi vector này là checkpoint A để diễn giải. Tên A không phải field hay format bắt buộc của Kafka Connect/engine.

Chụp cả state và checkpoint cùng scope. Không dùng một biến in-memory đã được gán 12/21 làm bằng chứng rằng storage đã xác nhận commit.

### 8.2. Giữ checkpoint A trong khi ghi hai dòng tiếp

Tạm thời không lưu next mới cho đoạn fault injection. Ghi O3 ở P1/21 và xóa O1 v4 ở P0/12 theo các transaction/commit dữ liệu được hỗ trợ.

| Sau thao tác | Active state | Version control O1 | Tổng | Candidate next | Persisted next |
|---|---|---|---:|---|---|
| Đã lưu A | O1 120; O2 75 | ACTIVE v3 | 195 | P0 12 / P1 21 | P0 12 / P1 21 |
| Đã ghi O3 | O1 120; O2 75; O3 40 | ACTIVE v3 | 235 | P0 12 / P1 22 | P0 12 / P1 21 |
| Đã xóa O1 | O2 75; O3 40 | DELETED v4 | 115 | P0 13 / P1 22 | P0 12 / P1 21 |

Hai thao tác dữ liệu phải thực sự được sink xác nhận bền vững. Không đặt failpoint trước khi write hoàn tất rồi gọi đó là lỗi sau ghi đích.

### 8.3. Failpoint chính xác

Mã giả:

```text
xử lý dòng 4 và xác nhận state sink
xử lý dòng 5 và xác nhận active/version-control sink
xác minh persisted checkpoint vẫn là A
phát tín hiệu FAILPOINT_REACHED với evidence của run
kết thúc lần xử lý trước bất kỳ thao tác lưu candidate next nào
```

Thực hiện bằng cơ chế lỗi chủ động của bộ chạy thử hoặc dừng đúng process thử thuộc phạm vi của mình. Không dừng broker/database/worker dùng chung chỉ để tạo lỗi consumer của bài.

Lưu ý nhánh finally/close hoặc bộ tự lưu tiến độ có thể commit candidate. Cấu hình/hook dừng phải được kiểm tra theo công cụ thực tế để không vô tình làm persisted thành 13/22. Không sửa lại checkpoint về 12/21 sau khi dừng rồi tuyên bố đó là khoảng lỗi đã xảy ra.

### 8.4. Bằng chứng tại điểm dừng

Dùng một phiên đọc/quan sát phù hợp để lưu active rows, state version control, persisted checkpoint và log failpoint. Ghi timestamp, run ID, nguồn config và dấu commit/evidence cần thiết.

Bộ nhớ cũ có thể mất khi process dừng; state cần cho restart phải còn ở nơi bền vững. Nếu O1 delete version 4 chỉ được giữ trong một dictionary RAM, thử nghiệm chưa bảo vệ được điều kiện đề yêu cầu.

## 9. Khởi động lại từ checkpoint A

### 9.1. Không nạp lại snapshot vào đích đang phục hồi

Restart dùng state sink đang có tổng 115 cùng version control O1 v4 và load persisted next 12/21. Không chạy seed code ghi O1 v2/O2 v1 đè lên state hiện tại.

Snapshot ban đầu chỉ dùng để dựng namespace độc lập của ca C. Coi restart như bootstrap lần đầu là một lỗi có thể làm state sai ngay trước khi replay.

### 9.2. Chọn đúng các dòng được đọc lại

Từ vector A, giữ thứ tự dòng fixture và chọn record có offset từ next của partition tương ứng. Chuỗi còn phải đọc là:

```text
P1/21: O3 v1 upsert 40       ← đã áp trước khi dừng
P0/12: O1 v4 delete          ← đã áp trước khi dừng
P0/13: O1 tombstone
P0/14: O1 v3 upsert 120
P1/22: O2 v3 upsert 90
```

Hai dòng đầu của lượt restart là giao lại record đã có hiệu lực, không phải hai phát sinh mới. P0/14 lại là một record ở vị trí mới chứa version nghiệp vụ cũ; chỉ dedup theo transport position không đủ chặn nó.

### 9.3. Oracle cho lượt phát lại

Bảng dưới chọn lưu checkpoint sau mỗi record đã được xử lý đúng trong lượt restart để dễ quan sát. Nếu implementation có nhịp commit khác, phải giữ next đủ điều kiện và persisted thực riêng, final vector vẫn phải đạt yêu cầu.

| Sau lượt | Quyết định và lý do | O1 | O2 | O3 | Tổng active | Next P0 | Next P1 |
|---|---|---|---|---|---:|---:|---:|
| Vừa load A | State sink đã có từ lần trước; không seed lại | XÓA v4 | v2:75 | v1:40 | 115 | 12 | 21 |
| Replay P1/21 | Bỏ hiệu ứng lặp O3 cùng v1/40 | XÓA v4 | v2:75 | v1:40 | 115 | 12 | 22 |
| Replay P0/12 | Bỏ delete lặp cùng v4/trạng thái xóa | XÓA v4 | v2:75 | v1:40 | 115 | 13 | 22 |
| P0/13 | Xử lý tombstone, giữ DELETED v4 | XÓA v4 | v2:75 | v1:40 | 115 | 14 | 22 |
| P0/14 | Bỏ upsert v3 vì thấp hơn v4 | XÓA v4 | v2:75 | v1:40 | 115 | 15 | 22 |
| P1/22 | Áp O2 v3:90 thay 75 | XÓA v4 | v3:90 | v1:40 | 130 | 15 | 23 |

### 9.4. Không có hiệu ứng nghiệp vụ mới ở các dòng bỏ qua

Replay O3 không tạo O3 thứ hai hoặc cộng thêm 40. Replay delete không trừ amount của O1 thêm lần nữa. Tombstone không xóa version control. Upsert v3 không khôi phục O1.

Tổng chỉ đổi từ 115 lên 130 khi O2 thay 75 bằng 90. Đó là chênh 15 của trạng thái hiện hành, không phải cộng thêm nguyên 90 vào tổng cũ.

### 9.5. Checkpoint có thể tiến khi record không đổi state

Một record duplicate, stale hoặc tombstone hợp lệ vẫn cần được phân loại và hoàn tất theo hợp đồng. Không giữ consumer lặp mãi ở P0/14 chỉ vì state không đổi.

Ngược lại, record conflict chưa giải quyết không được âm thầm gọi là stale để tiến business checkpoint. Bộ chuẩn không có conflict; các ca lỗi riêng phải giữ trạng thái chưa hoàn tất đúng nghĩa.

## 10. Dựng lại từ snapshot ban đầu

### 10.1. Một namespace mới, không kế thừa state đã phục hồi

Trong `rebuild-001`, nạp đúng O1 v2 100 và O2 v1 60, không có O3, chưa có delete version 4. Khởi tạo vector đọc của fixture 10/20.

Chạy lại tám dòng liên tục theo cùng quy tắc. Đừng copy active O2/O3 từ ca B rồi gọi đó là rebuild từ snapshot; nó bỏ qua chính điều cần đối chiếu.

### 10.2. Kỳ vọng cuối của ba đường chạy

| Đường chạy | Active cuối | Version control O1 | Tổng | Active count | Next P0/P1 |
|---|---|---|---:|---:|---|
| Liên tục | O2 v3:90; O3 v1:40 | DELETED v4 | 130 | 2 | 15 / 23 |
| Dừng rồi phát lại | O2 v3:90; O3 v1:40 | DELETED v4 | 130 | 2 | 15 / 23 |
| Rebuild từ snapshot | O2 v3:90; O3 v1:40 | DELETED v4 | 130 | 2 | 15 / 23 |

Đây là ba ca độc lập. Không cộng ba tổng 130 thành một tổng nghiệp vụ 390, không trộn output giữa các run để che một ca thiếu dữ liệu.

### 10.3. Count delivery có thể khác mà state phải hội tụ

Nếu không có retry ngoài lịch đã nêu, ca liên tục đọc tám record fixture; ca có lỗi đọc năm record trước dừng rồi năm record sau restart, tổng mười delivery do hai record được đọc lại. Ca rebuild đọc tám record vào namespace riêng.

Đó là số lần giao/đọc của mô hình, không phải số đơn hàng. Cả ba ca có hai đơn active cuối; raw/attempt logs không cần có cùng số dòng để chứng minh hội tụ đúng.

Đề không cung cấp event ID nghiệp vụ riêng cho mọi dòng, nên không tự gọi tám transport record là tám sự kiện nghiệp vụ duy nhất. Giữ source/version/operation và identity transport trong evidence theo vai trò của chúng.

## 11. Mã giả cho đường áp chịu replay

### 11.1. Xử lý một record

```text
Lưu/giữ evidence raw và transport identity theo hợp đồng
Nếu tombstone:
  xác minh key và record null-value hợp lệ
  không xóa/reset business version control
  ghi decision TOMBSTONE_HANDLED nếu cần
  đánh dấu record xử lý xong ở frontier transport
Ngược lại:
  kiểm tra operation, order_id, version và payload cần thiết
  mở giao dịch/conditional write sink phù hợp
  đọc state/version của đúng key với cơ chế phối hợp cần thiết
  nếu incoming version thấp hơn: không đổi business state
  nếu bằng nhau và cùng nội dung có nghĩa: không đổi business state
  nếu bằng nhau nhưng mâu thuẫn: giữ conflict, không giả thành thành công
  nếu mới hơn:
    upsert: thay amount/state và version
    delete: loại active, giữ delete version
  commit sink và xác nhận kết quả
  đánh dấu record xử lý xong

Chỉ sau điều kiện hoàn tất mới đề xuất next offset của partition
Lưu checkpoint theo nhịp đã chọn, trừ failpoint thử nghiệm được mô tả rõ
```

Đây là logic độc lập API, không phải code đã chạy. Với writer song song, read-then-write cần transaction/isolation/conditional version thích hợp; không chỉ thêm một if local rồi coi đã an toàn.

### 11.2. Commit chưa rõ cần được giải quyết

Bộ chuẩn giả định có xác nhận sink trước failpoint. Trong môi trường thật, timeout write có thể để kết quả chưa rõ: cần query/ledger hoặc đường apply idempotent theo khả năng đích.

Không cố tình gây crash khi chưa biết sink đã commit rồi dùng trạng thái cuối để suy ngược điểm lỗi. Ghi loại failure thực tế và evidence đúng với nó.

### 11.3. Giữ riêng state engine nếu có

Nếu engine còn state aggregate/dedup/join ngoài sink, recovery phải khôi phục nó tới phạm vi input tương ứng. Thấy sink đã có dữ liệu không cho phép chỉ advance source offset mà giữ state engine cũ.

Trong mô hình state table của bài, version/current state bền vững được đọc lại từ sink. Một triển khai Spark hoặc engine khác phải có giao thức checkpoint/sink tương thích, không được suy mọi state đều nằm trong bảng minh họa.

## 12. Các lỗi đối chứng nên phát hiện

### 12.1. Xóa mốc version khi gặp tombstone

Nếu P0/13 làm mất O1 DELETED v4, P0/14 v3 có thể được coi là key mới và khôi phục O1 amount 120. Khi đó tổng ngay sau dòng bảy thành 235 và tổng cuối thành 250 thay vì 130.

Đây là kết quả lỗi từ chính dữ kiện của bộ, không phải một biến thể đầu vào mới. Kiểm tra state sau tombstone và sau stale upsert để thấy nguyên nhân.

### 12.2. Dùng offset mới hơn để thắng business version

P0/14 mới hơn P0/12 về transport, nhưng version 3 cũ hơn version 4 về order. Nếu chọn record nhận sau hoặc offset lớn nhất làm current state, O1 có thể sống lại sai.

Thứ tự log và thứ tự phiên bản có vai trò khác nhau. Dòng phát lại cũ ở vị trí mới là ca bắt buộc của bài, không phải dữ liệu được phép bỏ khỏi fixture.

### 12.3. Append/cộng lại khi replay O3

O3 cùng v1/40 đã có trong sink tại crash. Nếu restart append thêm một row active hoặc cộng 40 vào tổng, kết quả sẽ vượt kỳ vọng dù checkpoint cuối có thể là 15/23.

Nếu duy trì summary bằng delta, delete lặp cũng không được trừ amount lần nữa. Tính idempotent của current row không tự chứng minh summary delta chịu replay.

### 12.4. Seed snapshot khi restart

Code khởi động luôn upsert O1 v2/O2 v1 vào một run đã tồn tại có thể hạ state và làm mất delete version. Tách bootstrap ban đầu với recover run hiện có.

Rebuild từ snapshot là một ca độc lập có output riêng, không phải thao tác recovery ghi đè trực tiếp lên đích đang chứa kết quả trước crash.

### 12.5. Biến thể conflict riêng

Để kiểm tra rule báo conflict, có thể tạo một ca độc lập trong đó state đã có O2 v2 amount 75 nhưng nhận cùng version với amount 76. Đó là dữ liệu khác ở cùng version, không là update mới hợp lệ hoặc duplicate cùng nội dung.

Không sửa dòng của bộ chuẩn rồi cộng kết quả biến thể vào ba đường chạy chính. Ghi input/expected riêng và kiểm tra chính sách pending/quarantine/cảnh báo tương ứng.
## 13. Thu bằng chứng thật của lần chạy thử

### 13.1. Bộ artifact tối thiểu

Với mỗi run, giữ những thông tin tương đương:

```text
Run ID, source/fixture identity và version code/config
Snapshot khởi tạo cùng kết quả theo khóa
Input fixture nguyên vẹn hoặc reference/hash đã xác minh
Mapping tới actual Kafka topic/partition/offset nếu có
Decision trace sau từng dòng/lượt replay
Active state và version control tại các mốc
Persisted checkpoint đọc từ storage và thời điểm quan sát
Failpoint log: điểm nào đã đạt, sink commit nào đã xác nhận
Restart log: checkpoint nào thực sự được load
Final comparison giữa ba namespace
Lỗi/giới hạn và bước nào chưa được quan sát
```

Các tên file/định dạng do môi trường chọn; không cần giả một bộ artifact có sẵn. Ghi expected và observed ở các cột/section khác nhau.

### 13.2. Lưu thông điệp thật khi thực hành Debezium

Bộ CSV đã rút gọn sau chuyển đổi. Nếu nguồn chạy qua Debezium, lưu ít nhất một message thật từ môi trường thử, key/value và metadata, rồi ghi mapping từng cột chuẩn hóa.

Cần phân biệt business version với metadata phiên bản phần mềm, transport offset với source log position, delete payload với tombstone null value. Không dùng một JSON tự viết như record đã thu.

Đặc biệt, delete version 4 là dữ kiện của fixture. Nếu mapping từ hard delete nguồn không cung cấp business version đó, phải có hợp đồng/dữ kiện thẩm quyền để tạo bản ghi chuẩn hóa tương ứng; không tự lấy offset hoặc cộng version trong consumer để hợp thức hóa.

### 13.3. Trace cần đủ để giải thích quyết định

Một dòng decision trace có thể chứa:

```text
run_id, attempt_id
fixture row/partition/offset và transport reference thực khi có
order_id, incoming_version, operation
stored_version/stored_operation trước xử lý
decision và reason
state/version-control sau xử lý
candidate_next_vector
persisted_next_vector hoặc commit evidence liên quan
observed_at và reference artifact
```

Không có incoming version cho tombstone không là lỗi nếu record đúng loại theo đề. Nhưng một upsert thiếu version không được tự đổi thành tombstone hoặc version 0.

### 13.4. Evidence của crash phải chỉ đúng khoảng lỗi

Ảnh active 115 sau khi tiến trình đã restart không đủ chứng minh nó từng dừng trước khi lưu offset. Cần có persisted 12/21 tại lúc dừng, sink state/delete marker đã bền vững và log restart load chính vector đó.

Không chỉ log “sắp commit dữ liệu” rồi ghi crash-after-write. Vị trí failpoint phải sau evidence sink commit, trước thao tác lưu offset mới.

Nếu bộ chạy thật đã tự commit 13/22 khi close, ghi observed đúng và xác định lần thử chưa đạt fault window yêu cầu. Không sửa evidence để expected và observed giống nhau.

## 14. Đối soát state, version control và checkpoint

### 14.1. Query active

Với schema minh họa, đọc active riêng cho từng namespace:

```sql
SELECT order_id, last_version, amount
FROM lab_order_state
WHERE run_id = 'crash-replay-001'
  AND is_deleted = false
ORDER BY order_id;
```

Kỳ vọng cuối là O2 v3 amount 90 và O3 v1 amount 40. Query một run cụ thể; không cộng rows của cả ba run.

### 14.2. Query tổng và count

```sql
SELECT
    COUNT(*) AS active_count,
    COALESCE(SUM(amount), 0) AS active_total
FROM lab_order_state
WHERE run_id = 'crash-replay-001'
  AND is_deleted = false;
```

Kỳ vọng active_count = 2, active_total = 130. COALESCE ở query aggregate chỉ định nghĩa tổng của tập active rỗng, không là phép đổi amount lỗi hoặc tombstone thành dữ kiện tiền bằng 0.

### 14.3. Query version xóa O1

```sql
SELECT
    order_id,
    last_version,
    is_deleted,
    amount,
    last_operation
FROM lab_order_state
WHERE run_id = 'crash-replay-001'
  AND order_id = 'O1';
```

Theo schema đã chọn, kỳ vọng O1 còn row control version 4, is_deleted = true, amount NULL và last_operation thể hiện delete nghiệp vụ. Nó không có trong active query.

Nếu implementation dùng bảng control riêng, query bảng đó theo hợp đồng tương đương. Không kết luận “O1 không có active row” là đủ mà bỏ kiểm tra mốc version.

### 14.4. Query checkpoint thật

```sql
SELECT partition_id, next_offset
FROM lab_read_checkpoint
WHERE run_id = 'crash-replay-001'
ORDER BY partition_id;
```

Tại failpoint, expected 0 → 12 và 1 → 21. Sau khi hoàn tất, expected 0 → 15 và 1 → 23. Phân biệt hai thời điểm, không dùng kết quả cuối để điền ngược evidence tại crash.

### 14.5. So cả canonical state, không chỉ summary

Đối chiếu ba run về active rows, last_version/is_deleted của từng key, last operation có nghĩa, total/count và next vector. Metadata attempt/timestamp có thể khác, nhưng trạng thái nghiệp vụ phải hội tụ như oracle.

Canonical control state cuối có thể có ba row O1/O2/O3 trong schema này, còn active count là hai. Đếm cả row đã xóa rồi gọi là ba đơn active là sai mẫu số.

## 15. Consumer lag và những điều lag không chứng minh

### 15.1. Lag cuối là điều kiện có giả định

Nếu head next của fixture đúng P0 = 15 và P1 = 23, khi persisted next cũng là 15/23 thì khoảng còn lại của từng partition bằng 0.

Chỉ trong bộ mô phỏng có các offset đã cho, có thể diễn giải khoảng vị trí tương ứng record cần đọc. Không đổi chênh offset thành giây trễ hoặc áp cho namespace khác.

### 15.2. Lag tại điểm dừng có cả record đã áp

Nếu dùng head next 15/23 để đối chiếu tại crash, committed/persisted vector 12/21 cho:

```text
P0: còn phạm vi 12, 13, 14 → 3 record trong fixture
P1: còn phạm vi 21, 22     → 2 record trong fixture
Tổng phạm vi có thể đọc lại: 5 record
```

P1/21 và P0/12 đã có hiệu lực sink nhưng chưa được checkpoint xác nhận, nên vẫn thuộc khoảng replay. Ba record còn lại chưa được xử lý ở lần đầu; không gọi cả năm là năm thay đổi nghiệp vụ mới.

Candidate/read-next 13/22 có một nghĩa khác với persisted 12/21. Dashboard chỉ nhìn vị trí đã fetch có thể che phần cần replay nếu process mất.

### 15.3. Lag 0 không thay đối soát dữ liệu

Một implementation làm O1 sống lại vẫn có thể đọc hết log và commit 15/23. Lag bằng 0 nhưng active total 250 là kết quả sai.

Ngược lại, source capture có thể lag 0 trong khi apply/model downstream còn pending. Cần ghi ranh giới commit và phạm vi sản phẩm thay vì dùng một cờ RUNNING/lag chung.

### 15.4. Không cộng metric chồng nhau

Committed lag có thể gồm record trong RAM, đang xử lý hoặc đã áp nhưng chưa commit. Queue depth/in-flight là các góc nhìn có thể chồng lên phạm vi này.

Giữ định nghĩa metric và sample age theo scope. Nếu mất metric một partition, không thay nó bằng 0 rồi báo cả vector đã theo kịp.

## 16. Ánh xạ sang Spark, dbt, lakehouse và DataOps

### 16.1. Kafka consumer và quyền sở hữu

Bộ chạy thật phải nêu cơ chế lưu tiến độ, nhịp commit và cách restart dùng checkpoint. Nếu dùng consumer group/assignment, kiểm soát owner cũ còn request ghi đang bay và các callback về muộn.

Trong fixture này, lịch xử lý tuần tự tránh việc một record sau hoàn tất trước record cần thiết. Nếu triển khai song song, checkpoint chỉ được tiến theo frontier an toàn của partition, không dùng MAX record đã hoàn tất để bỏ khoảng pending.

Không thay offset source connector bằng offset consumer áp đích. Chúng là hai scope/state khác nhau.

### 16.2. Spark và state engine

Một engine như Spark có source offsets, state và sink protocol riêng theo connector/chế độ dùng. Không sao chép số 12/21 vào checkpoint file rồi gọi là đã mô phỏng recovery đúng.

Nếu có state dedup/window/join, phải khôi phục state tương ứng phạm vi input. Sink đã đúng không cho phép chỉ skip input mà giữ state engine cũ.

Dùng failpoint/cơ chế kiểm chứng được engine hỗ trợ trong môi trường thử. Mã giả của bài là oracle logic, không là tuyên bố về API hoặc chức năng đã chạy của một phiên bản engine cụ thể.

### 16.3. Lakehouse và ghi đích

Ghi bằng engine/giao thức bảng/catalog tương thích. Current state cần entity key/version/delete-state đúng; append audit/history cần identity và xử lý duplicate tương ứng.

Một MERGE có phép cộng delta không tự idempotent chỉ vì tên lệnh là MERGE. Nếu có summary ngoài current state, kiểm tra replay không cộng O3 hoặc trừ delete lần nữa.

Một bảng commit không tự bao phủ nhiều bảng. Nếu version control/active/summary nằm ở các commit khác nhau, cần giao thức phối hợp hoặc trạng thái/công bố có thể tiếp tục đúng.

### 16.4. dbt và đầu ra sau recovery

Các model dbt cần input đã áp theo scope và biết current/history/revision semantics. Replay một version cũ không được làm output incremental quay lại dữ liệu quá khứ chỉ vì ingested_at mới hơn.

Delete/tombstone không nên bị loại trước khi layer cần chúng hoàn tất cập nhật state. Nếu chỉ giữ active insert/update cho model current, O1 có thể còn sống sai.

Sau recovery, kiểm tra model/publication cần thiết. Consumer đã hết log không tự chứng minh báo cáo hoặc cache downstream đã nhận version đúng.

### 16.5. DataOps và hồ sơ lỗi chủ động

Ghi run/config/mapping, failpoint, checkpoint trước/sau, sink commit evidence và kết quả ba đường chạy. Những dữ kiện này biến một bài “kill rồi chạy lại” thành một phép kiểm tra có thể lặp và review.

Giữ retention của fixture/raw, state version xóa và checkpoint đủ cho các lần replay/restore được lên kế hoạch. Lag 0 một lần không tự nghĩa có thể xóa mọi mốc chống bản cũ phát lại.

Automation có thể thu evidence hoặc chạy ca thử trong phạm vi đã cho. Không tự reset latest, xóa state hoặc drop slot/topic để làm consumer hết lỗi và coi đó là phục hồi an toàn.

## 17. Checklist bài nộp và tiêu chí đạt

| Hạng mục | Bằng chứng cần có |
|---|---|
| Input đúng | Snapshot và tám dòng log giữ nguyên thứ tự, số liệu, blank của tombstone/delete |
| Scope chạy | Ba run/namespace riêng, không dùng state/output của nhau |
| Mapping thực khi có Debezium/Kafka | Raw message thật, trường chuẩn hóa và transport positions được phân biệt |
| Quy tắc áp | So version theo order, cùng version/nội dung bỏ lặp, khác nội dung báo conflict |
| Trace liên tục | Bảng sau từng dòng, final total 130 và next 15/23 |
| Checkpoint A | Sau ba dòng state 195 và persisted 12/21 được xác nhận từ storage |
| Sink trước crash | Active O2 75/O3 40, total 115; O1 DELETED v4 bền vững |
| Fault window | Candidate 13/22 có thể đã tiến nhưng persisted vẫn 12/21, không có close tự commit |
| Restart | Load state hiện có/checkpoint A, không seed đè snapshot |
| Trace replay | Hai record đầu không tạo hiệu ứng mới, tombstone giữ v4, stale v3 không sống lại O1 |
| Rebuild | Khởi đầu lại đúng snapshot trong namespace riêng, đủ trace tám dòng |
| Final comparison | Cả ba có O2 v3 90/O3 v1 40, O1 control v4, total 130/count 2, next 15/23 |
| Lag khi có head phù hợp | Tính riêng partition, không dùng scalar MAX hoặc coi lag 0 là dữ liệu đúng |
| Giới hạn | Expected/observed tách biệt; thiếu evidence được ghi rõ thay vì đánh PASS |

Nếu observed không khớp, giữ nguyên bằng chứng và khoanh vùng bước đầu tiên lệch. Không chỉ sửa tổng cuối cho giống oracle; lỗi có thể nằm ở bootstrap, equality/version rule, tombstone, commit hoặc mapping.

Các ca thử là thiết kế cho người học thực hiện ở môi trường của mình. Bài không báo rằng Kafka, Debezium, SQL sink hay engine đã được chạy và đo thật. Kiểm thử hữu hạn cũng không thay bảo đảm nền tảng hoặc chứng minh mọi lịch đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Các tổng trung gian

Từ snapshot, tính tổng sau từng dòng một đến năm. Vì sao sau dòng bốn là 235 rồi sau delete chỉ còn 115?

Cần giữ gì của O1 ngoài việc nó không còn trong active rows?

### Bài 2: Hai vector tại crash

Sau khi ghi O3 và xóa O1, candidate/read-next và persisted-next theo đề là gì? Khi restart phải dùng vector nào và load state sink nào?

Nếu graceful close đã lưu 13/22, ca thử có còn đúng “dừng trước cập nhật vị trí” của đề không?

### Bài 3: Lượt replay

Liệt kê năm record được đọc từ persisted 12/21 theo lịch fixture. Hai record đầu vì sao không đổi total 115?

Dòng nào cuối cùng làm total đổi lên 130 và nó thay amount nào bằng amount nào?

### Bài 4: Tombstone và dữ liệu cũ

P0/13 không có business version. Vì sao không được gán 0 hoặc xóa control state của O1?

Nếu tombstone làm mất mốc v4, P0/14 có thể gây total sau dòng bảy và cuối log sai thành những số nào?

### Bài 5: Offset và version

P0/14 có offset lớn hơn P0/12. Vì sao điều đó không cho upsert O1 v3 thắng delete v4?

Một hệ thống chỉ lưu processed transport positions có đủ bảo vệ bản cũ được phát lại ở một vị trí mới không? Vì sao không so offset của hai partition với nhau?

### Bài 6: Đối chiếu ba đường chạy

Final active rows, control O1, total/count và next vector của ba ca phải như thế nào? Vì sao số delivery đọc trong ca có lỗi có thể là mười thay vì tám mà kết quả vẫn đúng?

Có được cộng các total 130 của ba namespace thành một tổng business không?

### Bài 7: Evidence và completeness

Nếu log chỉ ghi “write request sent” rồi process dừng, có đủ chứng minh failpoint sau sink commit không? Nếu chỉ nộp final total 130 và lag 0, còn thiếu gì?

Với head next 15/23, persisted 12/21 tại crash biểu diễn bao nhiêu record có thể đọc lại? Vì sao số đó gồm cả record đã có hiệu lực?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Các total lần lượt 160, 175, 195, 235, 115. Dòng đầu O1 v2/100 trùng baseline, không thêm amount. O2 thay 60 bằng 75; O1 thay 100 bằng 120; O3 thêm 40; delete loại 120 của O1 khỏi active. Giữ DELETED version 4 ở nơi kiểm soát, không chỉ xóa row active.

**Bài 2:** Candidate là P0 13/P1 22, persisted vẫn P0 12/P1 21. Restart dùng persisted A và state sink hiện có O2 75/O3 40, O1 delete v4, total 115; không seed lại snapshot. Nếu close đã lưu 13/22, đó là một fault window khác; phải ghi observed thật và thử lại trong namespace/phương án phù hợp, không sửa checkpoint hồi tố để giả đúng lịch.

**Bài 3:** P1/21 O3 v1/40; P0/12 O1 delete v4; P0/13 tombstone; P0/14 O1 v3/120; P1/22 O2 v3/90. Hai record đầu trùng state/operation đã bền vững trước crash nên không tạo thêm hiệu ứng. Cuối cùng O2 thay 75 bằng 90 làm tổng tăng 15, từ 115 lên 130.

**Bài 4:** Tombstone là null-value transport theo đề, không là version nghiệp vụ mới hoặc lệnh quên mốc xóa. Nếu mốc 4 mất, v3 ở P0/14 có thể làm O1 active lại 120. Khi đó tổng sau dòng bảy là 235, và sau O2 lên 90 thì tổng cuối 250, sai so với 130.

**Bài 5:** Offset xếp vị trí transport trong partition; version xếp trạng thái của order. Bản cũ có thể được publish ở offset mới, nên v3 vẫn cũ hơn v4. Dedup position không nhận diện được mọi dữ liệu cũ ở một vị trí mới; cần business version/key. Hai partition có namespace offset riêng, không có một phép so toàn cục để phân xử mới/cũ nghiệp vụ.

**Bài 6:** Cả ba cuối có O2 ACTIVE v3/90, O3 ACTIVE v1/40, O1 control DELETED v4, total 130/count 2, next P0 15/P1 23. Ca lỗi đọc năm dòng đầu rồi năm dòng còn lại sau restart, trong đó hai record được giao lại, nên có thể mười delivery mà state vẫn không nhân. Ba ca độc lập, không cộng thành 390 hoặc trộn dữ liệu giữa run.

**Bài 7:** Chưa đủ; request gửi đi không là bằng chứng sink đã commit. Cần commit/state authoritative, version xóa, persisted checkpoint tại crash, restart load A, trace từng dòng và final đối soát cả key/version/count/next. Tại crash có phạm vi replay năm record: P0 12/13/14 và P1 21/22. P0/12, P1/21 đã áp nhưng chưa được checkpoint xác nhận, nên committed lag vẫn gồm chúng. Lag 0 không chứng minh dữ liệu đúng hoặc downstream đã công bố đủ.

## 20. Ghi nhớ

Điểm lỗi của bài là sink đã có hiệu ứng nhưng vị trí đã lưu còn cũ. Phục hồi đúng cần đọc lại từ checkpoint thật và áp theo key/version/operation để duplicate, tombstone và bản cũ không tạo tác động mới.

Với `phat-lai-cdc`, giữ O1 delete version 4 qua tombstone; kết quả cuối chỉ có O2 v3 amount 90 và O3 v1 amount 40, tổng 130, next P0/P1 là 15/23. Đối chiếu cả trace, state control và checkpoint giữa chạy liên tục, phát lại và rebuild để chứng minh hội tụ đúng phạm vi.