# Kiểm thử replay, lỗi từng phần và kết quả sau phục hồi

Một streaming job khởi động lại thành công chưa chứng minh dữ liệu đã phục hồi đúng. Job có thể đã bỏ qua phần chưa ghi, áp dụng lại một phép cộng, hoặc làm hai đích phản ánh các phạm vi đầu vào khác nhau. Những lỗi này thường xuất hiện ở ranh giới giữa nguồn, state, checkpoint và commit tại đích.

Kiểm thử phục hồi cần trả lời hai câu hỏi độc lập: **hệ thống có tiếp tục tiến lên không, và kết quả sau đó có còn đúng hợp đồng không?** Bài học xây dựng cách kiểm tra bằng tập dữ liệu nhỏ có đáp án rõ, điểm chèn lỗi xác định và bằng chứng đối soát sau phục hồi.

Sau bài học, bạn có thể:

- Phân biệt restart, tiếp tục từ checkpoint, replay vào đích cũ và dựng lại đích mới.
- Xây dựng oracle và các bất biến để đánh giá kết quả sau lỗi.
- Chọn điểm chèn lỗi quanh ghi dữ liệu, commit và xác nhận tiến độ.
- Kiểm tra tình huống commit không rõ kết quả, nhiều sink và writer cũ.
- Lập một biên bản kiểm thử cho thấy phạm vi nào đã được chứng minh và giới hạn nào còn tồn tại.

## 1. Bắt đầu từ định nghĩa “phục hồi đúng”

Một bài kiểm thử cần có điều kiện đạt cụ thể. Ví dụ:

```text
Với phạm vi nguồn đã chốt:
- Mỗi sự kiện hợp lệ đóng góp đúng một lần về mặt nghiệp vụ.
- Không mất sự kiện vì lỗi hoặc vì retry.
- Cùng định danh nhưng khác nội dung được phát hiện.
- Kết quả theo từng khóa khớp đáp án mong đợi.
- Tiến độ công bố không vượt qua phần chưa được xử lý theo hợp đồng.
- Sau khi thành phần lỗi hoạt động lại, hệ thống hoàn tất trong thời hạn đã định.
```

“Log không còn error” không nằm trong danh sách bằng chứng đủ. Một job có thể không lỗi vì đã tự nhảy qua dữ liệu không đọc được.

### 1.1 Bốn công việc dễ bị gọi chung là replay

| Công việc | Điểm xuất phát | Mục tiêu kiểm tra |
| --- | --- | --- |
| Tiếp tục từ checkpoint | State và vị trí nguồn đã lưu | Lỗi không đổi ngữ nghĩa của lần chạy |
| Đọc lại vào đích hiện có | Đích đã chứa một phần hoặc toàn bộ dữ liệu | Retry không gây tác động trùng hoặc làm lùi kết quả |
| Dựng lại từ đầu | Đích hoặc thế hệ kết quả mới | Nguồn lưu giữ đủ để tái tạo kết quả |
| Tính lại bằng logic sửa lỗi | Đầu vào đã chốt, biến đổi mới | Chênh lệch đúng với thay đổi có chủ ý |

Kết quả của công việc cuối có thể khác bản cũ một cách hợp lệ. Không dùng “phải giống bản cũ” để bác bỏ một phép sửa logic đã được định nghĩa.

Một bài kiểm thử phải ghi rõ đang làm loại nào. Xóa checkpoint rồi chạy vào bảng cũ không tự trở thành một quy trình dựng lại an toàn.

### 1.2 Phạm vi của bảo đảm xử lý

Checkpoint của engine, độ bền nguồn và cách commit của sink là những bảo đảm liên quan nhưng khác nhau.

Flink dùng checkpoint để gắn vị trí các nguồn với state toán tử và đọc lại sau lỗi; cơ chế đầy đủ cần nguồn có thể replay và kho state bền vững. Xem [Flink: checkpointing và điều kiện phục hồi](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/fault-tolerance/checkpointing/).

Điều đó chưa chứng minh mọi lệnh ghi database bên ngoài đều chỉ có tác dụng một lần. Trong Kafka, việc phối hợp output và vị trí đọc phụ thuộc miền giao dịch và cách tích hợp với hệ thống đích; giao dịch trong Kafka không tự bao trùm mọi dịch vụ ngoài. Xem [Kafka: delivery semantics](https://kafka.apache.org/44/design/design/).

Vì vậy, thay vì chỉ hỏi “công nghệ có exactly-once không?”, hãy hỏi:

- Chính xác một lần đối với state nào hoặc tác động nào?
- Với connector, chế độ ghi và cấu hình nào?
- Khi mất xác nhận commit thì retry hoạt động ra sao?
- Bảo đảm có còn đúng khi đọc lại bằng một job hoặc checkpoint mới không?

## 2. Tình huống xuyên suốt: điều chỉnh tồn kho theo sự kiện

Một pipeline nhận các biến động tồn kho và xây dựng:

1. Bảng `accepted_movements`: một dòng cho mỗi sự kiện nghiệp vụ được chấp nhận.
2. Bảng `stock_balance`: tổng lượng hiện hành theo SKU.

Giả sử:

- Nguồn là `warehouse-1`, địa điểm `LOC1`.
- Tồn đầu kỳ của SKU A và B đều bằng 0.
- Đơn vị là “sản phẩm”.
- Mỗi event_id nhận diện một biến động bất biến trong phạm vi nguồn.
- Cùng event_id phải có cùng SKU và cùng lượng điều chỉnh chuẩn hóa.
- Bản sao cùng nội dung không tạo biến động mới.
- Trong bài thực hành chính không có sửa event hoặc xóa event.
- Đầu vào có một partition để dễ tính; hệ thống nhiều partition cần vector vị trí.
- Bộ xử lý chính chuẩn hóa dữ liệu; đích bảo vệ việc áp dụng từng sự kiện bằng ledger và giao dịch phù hợp.

Đây là tình huống học tập độc lập, không phải một triển khai đã có trên máy.

### 2.1 Hai schema có cùng ngữ nghĩa chuẩn

Schema v1:

```json
{
  "schema_version": 1,
  "event_id": "M2",
  "sku": "A",
  "delta_units": -3
}
```

Schema v2:

```json
{
  "schema_version": 2,
  "event_id": "M5",
  "sku": "B",
  "movement": {
    "direction": "OUT",
    "quantity": 2
  }
}
```

Quy tắc chuẩn hóa:

```text
v1: normalized_delta = delta_units
v2: IN  -> +quantity
    OUT -> -quantity

quantity của v2 phải là số nguyên không âm.
Đơn vị ở cả hai schema là sản phẩm.
```

Không suy dấu từ tên trường một cách tùy ý. Cần kiểm thử cả nhánh IN và OUT, dữ liệu cũ và mới còn trong phạm vi replay.

### 2.2 Tập giao nhận có thể tính bằng tay

| Offset | Event_id | SKU | Schema | Delta sau chuẩn hóa | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| 0 | M1 | A | v1 | +10 | Sự kiện mới |
| 1 | M2 | A | v1 | -3 | Sự kiện mới |
| 2 | M3 | B | v1 | +8 | Sự kiện mới |
| 3 | M2 | A | v1 | -3 | Bản sao của offset 1 |
| 4 | M4 | A | v2 | +5, IN | Sự kiện mới |
| 5 | M5 | B | v2 | -2, OUT | Sự kiện mới |
| 6 | M6 | A | v2 | -4, OUT | Sự kiện mới |
| 7 | M4 | A | v2 | +5, IN | Bản sao của offset 4 |

Phạm vi nguồn là **[0,8)**. Offset kết thúc 8 là điểm kế tiếp, không phải bản ghi thứ tám đã có offset 8.

Có tám lần giao nhận nhưng chỉ sáu sự kiện logic:

```text
A = +10 -3 +5 -4 = 8
B = +8 -2 = 6
Tổng hai SKU = 14
```

Nếu cộng mọi lần giao nhận, bản sao M2 và M4 làm tổng A thành 10, B vẫn 6. Vì thế kiểm tra bản sao cần nhìn kết quả theo khóa và tập event, không chỉ số record nguồn đã đọc.

### 2.3 Ba batch để đặt điểm chèn lỗi

| Batch | Phạm vi nguồn | Event mới | Tồn A sau batch | Tồn B sau batch | Số event đã chấp nhận |
| --- | --- | --- | --- | --- | --- |
| B0 | [0,3) | M1, M2, M3 | 7 | 8 | 3 |
| B1 | [3,6) | M4, M5; M2 là bản sao | 12 | 6 | 5 |
| B2 | [6,8) | M6; M4 là bản sao | 8 | 6 | 6 |

Các mốc tiến độ kế tiếp sau B0/B1/B2 lần lượt là 3, 6 và 8.

Batch ở đây là cách chia fixture để điều khiển kiểm thử. Một engine thật có thể chia batch khác theo tải và cấu hình. Kết quả nghiệp vụ cuối phải không phụ thuộc cách chia này đối với phép cộng và chống bản sao đã định nghĩa.

### 2.4 Kết quả mong đợi nhiều lớp

| Lớp | Điều cần đúng sau khi hoàn tất [0,8) |
| --- | --- |
| Phạm vi nguồn | Mọi lần giao nhận trong phạm vi đã có quyết định xử lý |
| Tập nghiệp vụ | Đúng M1, M2, M3, M4, M5, M6 |
| Nội dung | Mỗi event có SKU và delta đúng bảng |
| Tính duy nhất | Mỗi event có một dòng logic trong accepted_movements |
| Số dư | A=8, B=6; không có SKU khác |
| Đối soát | Số dư bằng tổng delta của tập accepted |
| Tiến độ | Hoàn tất đến frontier 8 theo giao thức của pipeline |
| Tác động ngoài | Không có thông báo hoặc lệnh ngoài dự kiến do replay |

Audit các lần thử có thể có nhiều dòng hơn sau retry. Không buộc số lần thử bằng sáu; điều cần duy nhất ở đây là tập sự kiện nghiệp vụ và tác động tương ứng.

## 3. Xây oracle độc lập với đường xử lý đang kiểm thử

Oracle là cách xác định đáp án đúng. Nếu chạy cùng một hàm bị lỗi để tạo cả expected và actual, hai bên có thể cùng sai.

Với fixture nhỏ, bảng ở mục 2 được suy ra bằng tay từ hợp đồng. Với dữ liệu lớn, có thể dùng một phép tính hữu hạn độc lập, kiểm tra từng lớp trước khi so sánh.

### 3.1 Một thứ tự đối soát hợp lý

1. Xác nhận phạm vi và nội dung đầu vào đúng fixture/manifest.
2. Xác nhận mapping schema v1/v2 thành delta chuẩn.
3. Xác nhận tập event hợp lệ và các xung đột định danh.
4. Xác nhận mỗi event chỉ đóng góp một lần.
5. So sánh kết quả theo SKU.
6. Kiểm tra tiến độ và trạng thái công bố phù hợp với phạm vi đó.

Đừng bắt đầu bằng “tổng có bằng 14 không?” rồi bỏ qua các bước trước. A=9 và B=5 cũng có tổng 14 nhưng sai cả hai khóa.

### 3.2 Các bất biến quan trọng

**Bất biến nội dung:**

```text
actual accepted event set = expected event set
actual normalized content = expected normalized content
```

**Bất biến sổ cái:**

```text
balance[sku] =
    opening_balance[sku]
  + sum(delta của accepted event thuộc sku)
```

**Bất biến retry:**

```text
Áp dụng lại cùng sự kiện và nội dung
không làm đổi số dư hoặc tạo accepted event mới.
```

**Bất biến tiến độ:**

```text
Frontier công bố hoàn tất không vượt phần
đã được xử lý bền vững theo hợp đồng.
```

Trong một thiết kế idempotent, sink có thể đã áp dụng một số event ở phía trước checkpoint gần nhất. Điều đó không nhất thiết là lỗi, miễn replay phần đó an toàn và tiến độ phục hồi không bỏ sót phần chưa áp dụng.

Không đòi mọi offset và mọi bảng luôn có cùng một số tại mọi thời điểm. Cần đòi đúng quan hệ nhất quán đã thiết kế.

### 3.3 So sánh theo ngữ nghĩa

Khi đối chiếu hai đích:

- Sắp xếp theo khóa ổn định trước khi hiển thị khác biệt.
- Chuẩn hóa timezone, decimal, null và kiểu dữ liệu.
- Tách metadata biến động như run_id, attempted_at khỏi nội dung nghiệp vụ.
- So sánh cả hàng thiếu, hàng thừa và hàng cùng khóa khác giá trị.
- Với phép tính xấp xỉ, định nghĩa sai số cho phép từ trước.

Fixture dùng số nguyên nên không cần sai số số thực. Không thêm một khoảng dung sai chỉ để phép so sánh vượt qua.

Checksum có thể hỗ trợ phát hiện khác biệt lớn, nhưng phải có cách tìm record cụ thể khi lệch. Hash phụ thuộc thứ tự dòng hoặc biểu diễn JSON chưa chuẩn hóa dễ tạo báo động giả.

### 3.4 Dùng baseline nhưng không coi baseline luôn đúng

Chạy không chèn lỗi tạo baseline để so sánh với các lần lỗi. Baseline cũng phải khớp oracle.

Một trình tự:

```text
oracle từ hợp đồng và fixture
        ↓
baseline không lỗi phải khớp oracle
        ↓
mỗi lần chèn lỗi và phục hồi phải khớp oracle
        ↓
so sánh thêm với baseline để tìm khác biệt do lỗi
```

Nếu baseline cộng cả hai bản sao thành A=10, việc mọi lần phục hồi cũng ra A=10 chỉ cho thấy lỗi được tái hiện ổn định.

## 4. Chốt đầu vào và môi trường đủ để replay có ý nghĩa

Một manifest kiểm thử nên chứa:

```yaml
test_case: inventory-recovery-fixture-1
source:
  identity: warehouse-1-test-topic-generation-1
  partition_ranges:
    - partition: 0
      start_inclusive: 0
      end_exclusive: 8
  delivery_records: 8
  expected_logical_events: 6

semantics:
  opening_balance: zero
  event_identity: source_system-and-event_id
  duplicate_policy: same-identity-same-content-no-extra-effect

artifacts:
  input_checksum: "<checksum được tính khi tạo fixture>"
  schema_bundle: inventory-v1-v2
  transform_version: inventory-normalizer-v3
  sink_protocol_version: movement-ledger-v1

expected:
  A: 8
  B: 6
```

Tên artifact là ký hiệu minh họa. Một biên bản thực tế phải trỏ được tới artifact thật, phiên bản engine/connector, cấu hình quan trọng và dữ liệu đích của lần chạy.

### 4.1 Phân biệt state, tiến độ và dữ liệu đích

Trước mỗi ca, ghi nhận:

- Checkpoint có sẵn hay bắt đầu mới.
- Vị trí đọc kế tiếp của nguồn hoặc vector partition.
- State của toán tử tương ứng với phạm vi nào.
- Đích rỗng, đích sau B0 hay đích đã hoàn tất.
- Ledger chống trùng còn giữ những event nào.
- Có writer nào khác đang chạy không.

Core fixture dùng chuẩn hóa rồi áp dụng delta với ledger tại sink. Nó chưa cần một state tổng hợp riêng trong engine. Nếu triển khai thêm state tổng hợp, phải định nghĩa quan hệ giữa state đó với số dư sink; không vừa khôi phục tổng cũ vừa cộng lại cùng delta vào đích đã có.

### 4.2 Bốn biến thể nên được kiểm thử riêng

| Ca | Checkpoint | Đích | Kết quả mong đợi |
| --- | --- | --- | --- |
| Khởi tạo | Mới | Rỗng | A=8, B=6, accepted=6 |
| Phục hồi | Sau B0 | Có thể đã ghi một phần B1 | Hoàn tất đúng, không áp dụng lại phần đã có |
| Replay độc lập | Mới, đọc [0,8) | Đã có đủ kết quả | Kết quả nghiệp vụ giữ nguyên |
| Dựng lại | Mới | Đích/thế hệ mới rỗng | Đích mới khớp oracle, có lineage riêng |

Không sao chép một ledger “đã xử lý” vào một bảng số dư rỗng mà không có quan hệ nhất quán. Khi replay, ledger có thể khiến mọi event bị bỏ qua và đích mới vẫn rỗng.

Ngược lại, giữ số dư đầy đủ nhưng xóa ledger làm mất khả năng nhận diện các phép cộng cũ. Tình huống này cần được kiểm tra như một mất mát trạng thái đích, không coi chỉ là đổi cấu hình.

## 5. Đặt lỗi quanh ranh giới commit

Một lỗi có giá trị kiểm thử khi biết nó xảy ra trước hay sau tác động bền vững. “Tắt job ở thời điểm bất kỳ” có thể hữu ích để khám phá, nhưng thường khó giải thích khi tái hiện.

### 5.1 Sơ đồ một lần xử lý

```mermaid
sequenceDiagram
    participant S as Nguồn
    participant P as Bộ xử lý
    participant D as Sink và ledger
    participant C as Kho tiến độ
    S->>P: B1 [3,6)
    P->>P: Chuẩn hóa và kiểm tra
    P->>D: Áp dụng sự kiện mới
    D->>D: Commit dữ liệu và bằng chứng
    D-->>P: Xác nhận commit
    P->>C: Xác nhận hoàn tất phạm vi
    Note over D,P: Có thể lỗi sau commit nhưng trước xác nhận
    Note over P,C: Có thể lỗi sau ghi đích nhưng trước tiến độ
```

Đây là luồng khái niệm. Thứ tự checkpoint và sink commit của một connector giao dịch có thể khác; cần vẽ đúng giao thức thực tế trước khi đặt failpoint.

### 5.2 Ma trận lỗi cho pipeline ví dụ

| Điểm | Lỗi được tạo | Trạng thái cần xác định | Kiểm tra sau phục hồi |
| --- | --- | --- | --- |
| F1 | Sau đọc B1, trước ghi | Chưa có tác động B1 | B1 được áp dụng đầy đủ |
| F2 | Trước commit giao dịch một event | Event chưa bền vững hoặc giao dịch được rollback | Không có nửa event trong ledger/số dư |
| F3 | Sau commit M4, trước xử lý M5 | M4 đã có, B1 chưa hoàn tất | M4 không cộng lại; M5 vẫn được áp dụng |
| F4 | Sink commit nhưng làm mất phản hồi | Client chưa biết kết quả commit | Retry không làm tăng tác động |
| F5 | Sau ghi hết B1, trước xác nhận tiến độ | Sink có B1, checkpoint có thể vẫn ở 3 | Đọc lại B1 an toàn |
| F6 | Kho checkpoint/tiến độ lỗi | Không được công bố hoàn tất sai | Dừng/retry rồi tiếp tục đúng |
| F7 | Một đích ghi xong, đích khác lỗi | Hai đích có frontier khác nhau | Đối soát và bắt kịp theo hợp đồng |
| F8 | Writer cũ hoạt động lại sau bàn giao | Có cạnh tranh giữa các thế hệ | Writer cũ không làm lùi kết quả |

Không phải mọi hệ thống đều có cùng điểm F3. Nếu B1 nằm trong một giao dịch nguyên tử duy nhất thì không có trạng thái commit riêng M4 nhưng chưa commit M5. Khi đó kiểm tra rollback/commit cả batch. Nếu commit từng event như thiết kế core của bài, F3 là trạng thái hợp lệ cần phục hồi.

### 5.3 Lần theo F3 bằng số liệu

Sau B0:

```text
A=7, B=8
accepted={M1,M2,M3}
next source frontier=3
```

B1 gặp bản sao M2, bỏ qua tác động. M4 commit:

```text
A=12, B=8
accepted={M1,M2,M3,M4}
B1 chưa hoàn tất, frontier vẫn có thể là 3
```

Tiến trình dừng trước M5. Sau restart, nguồn đọc lại B1:

- M2 đã có: không thay đổi.
- M4 đã có: không thay đổi.
- M5 mới: B giảm từ 8 xuống 6.
- Hoàn tất B1 rồi xử lý B2: M6 làm A từ 12 xuống 8, bản sao M4 không có tác động.

Kết quả cuối vẫn A=8, B=6 và accepted=6. Nếu logic chỉ nhớ “đã bắt đầu B1” rồi bỏ qua cả batch khi retry, M5 có thể bị mất.

### 5.4 Timeout sau commit là tình huống khác timeout trước commit

Một client timeout không biết chắc giao dịch đã thất bại. Sink có thể đã commit nhưng phản hồi bị mất trên mạng.

Bài kiểm thử F4 cần tạo đúng trạng thái:

1. Sink xác nhận bằng bằng chứng nội bộ rằng commit đã bền vững.
2. Bộ thử chặn hoặc làm mất phản hồi tới client.
3. Client thấy lỗi hoặc timeout và chạy retry.
4. Kiểm tra cùng event không được áp dụng lại.
5. Đối chiếu dữ liệu bền vững tại sink, không chỉ trạng thái request phía client.

Một mock luôn ném exception **trước** khi ghi chưa kiểm tra được F4. Nó chỉ kiểm tra lỗi chưa có tác động.

## 6. Kiểm tra cơ chế idempotency của sink

Idempotency trong ví dụ có nghĩa áp dụng lại cùng biến động không làm thay đổi tồn lần nữa. Nó không chỉ là “không tạo thêm dòng trong bảng audit”.

### 6.1 Giao thức nguyên tử theo sự kiện

Một cách triển khai khái niệm, nếu sink hỗ trợ giao dịch cần thiết:

```text
apply_movement(event):
    begin transaction

    acquire the required protection for event identity

    existing = lookup accepted event by (source_system, event_id)

    if existing exists:
        if normalized logical content differs:
            rollback and report durable conflict
        else:
            finish as duplicate without changing balance
    else:
        insert accepted event with unique identity
        atomically add event.delta to balance[event.sku]

    commit
```

Cần đồng thời bảo vệ:

- Tính duy nhất của event dưới các task cạnh tranh.
- Việc ledger và số dư cùng commit hoặc cùng không commit.
- Cập nhật số dư cùng SKU không làm mất phép cộng của nhau.
- Nội dung chuẩn hóa được so sánh ổn định.

“Lookup rồi insert” không có ràng buộc hoặc khóa thích hợp có thể bị race. “Đọc balance rồi ghi một số mới” không có bảo vệ cũng có thể làm mất cập nhật, dù mỗi event chỉ có một dòng ledger.

### 6.2 Hai cách sai phải có ca kiểm thử phát hiện

**Ledger commit trước số dư:**

```text
ghi M4 là đã xử lý
→ lỗi trước khi cộng +5
→ retry thấy M4 đã có và bỏ qua
```

Nếu các event khác đúng, cuối cùng A chỉ bằng 3 thay vì 8. Ledger có M4 nhưng số dư thiếu đóng góp của nó.

**Số dư commit trước ledger:**

```text
cộng +5 của M4
→ lỗi trước khi ghi M4 vào ledger
→ retry cộng +5 lần nữa
```

Nếu chỉ lỗi một lần ở điểm đó và các phần còn lại đúng, A có thể thành 13 thay vì 8.

Hai lỗi đối xứng chứng minh vì sao cần kiểm tra quan hệ giữa ledger và dữ liệu, không chỉ từng bảng riêng lẻ.

### 6.3 Batch id không thay thế event id

Spark `foreachBatch` mặc định cung cấp cách ghi at-least-once; ứng dụng có thể dùng batchId để xây cơ chế khử trùng đầu ra phù hợp. Xem [Spark: foreachBatch và bảo đảm ghi](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

Một ledger batch có thể hữu ích nếu dữ liệu và trạng thái commit batch được phối hợp đúng. Tuy nhiên:

- Một event có thể xuất hiện ở hai batch khác nhau như M2 và M4 trong fixture.
- Một lần chạy mới có thể chia batch khác.
- Batch id cần phạm vi query/thế hệ, không phải danh tính toàn cục.
- Ghi “batch xong” trước khi mọi tác động được bảo đảm có thể làm mất dữ liệu.

Vì vậy, kiểm tra riêng retry cùng batch và replay độc lập bằng batch mới. Một cơ chế vượt qua loại thứ nhất chưa chắc vượt qua loại thứ hai.

### 6.4 Kiểm tra xung đột cùng định danh

Tạo biến thể của fixture, có manifest riêng, thêm:

```text
offset 8: event_id=M4, sku=A, normalized_delta=+9
```

M4 đã có delta +5. Đây là xung đột, không phải bản sao hợp lệ.

Kỳ vọng:

- Không tự cộng +9 hoặc thay nội dung M4 đã chấp nhận.
- Có lỗi định danh với raw, nguồn và reason_code.
- Kết quả đã chấp nhận vẫn được giải thích rõ.
- Trạng thái chất lượng cho biết phạm vi này còn xung đột chưa giải quyết.
- Tiến độ chỉ tiếp tục nếu chính sách cho phép sau khi trách nhiệm xử lý lỗi đã được lưu bền vững.

Không giữ oracle “mọi dữ liệu đều hợp lệ, không lỗi” của fixture [0,8) cho biến thể mới [0,9). Mỗi biến thể cần thay manifest và đáp án phần lỗi tương ứng.

## 7. Ghi nhiều đích: phải kiểm tra trạng thái lệch nhau

Giả sử pipeline ghi một bảng sự kiện trong lakehouse và một bảng số dư ở database khác. Không có giao dịch chung giữa hai hệ thống.

```text
ghi accepted_movements ở đích X
→ X commit
→ ghi stock_balance ở đích Y bị lỗi
```

Nếu retry thấy X đã có event rồi bỏ qua mọi việc, Y có thể thiếu mãi. Nếu retry cộng Y vô điều kiện, Y có thể bị trùng khi lỗi xảy ra theo hướng ngược lại.

### 7.1 Chọn hợp đồng phù hợp với kiến trúc

Một số hướng:

- Ghi nguồn fact chuẩn bền vững trước, rồi dựng từng đích bằng pipeline riêng với tiến độ riêng.
- Mỗi sink có idempotency và bằng chứng áp dụng riêng, cùng bộ đối soát giữa các đích.
- Sử dụng cơ chế giao dịch nhiều đích nếu nền tảng thật sự cung cấp đúng phạm vi cần.
- Công bố một manifest chỉ khi các artifact cần thiết đã hoàn tất.

Không coi hai lần gọi `save()` trong cùng một callback là một giao dịch. Cache DataFrame có thể tránh tính lại nhưng không tạo atomic commit giữa các sink.

### 7.2 Điều kiện đạt cho nhiều đích

Đối với hợp đồng nhất quán cuối cùng:

1. Trong lúc Y lỗi, X có thể tiến trước trong phạm vi cho phép.
2. Người dùng hoặc lớp công bố không bị thông báo rằng cả hai đã đồng bộ khi chưa đúng.
3. Sau khi Y trở lại, nó đọc đủ phần còn thiếu và hoàn tất đến frontier đã chốt.
4. Đối soát số liệu, tập event và lineage giữa hai đích.
5. Retry không làm X hoặc Y có tác động nghiệp vụ trùng.

Đối với hợp đồng công bố nguyên tử, người đọc chỉ được thấy một phiên bản hoàn chỉnh hoặc phiên bản cũ. Ca kiểm thử phải đọc qua giao diện công bố thật, không chỉ kiểm tra file staging.

### 7.3 Cần đo cả thời gian lệch

Kết quả cuối đúng sau ba ngày có thể không đáp ứng yêu cầu bắt kịp trong một giờ. Ghi:

- Thời điểm mỗi sink bắt đầu thiếu.
- Frontier của từng sink trong suốt lần thử.
- Thời gian phục hồi và thời gian bắt kịp.
- Khoảng dữ liệu từng được công bố chưa đầy đủ.
- Các tác động ngoài đã phát sinh.

Một lần thử đạt về tính đúng dữ liệu vẫn có thể không đạt mục tiêu dịch vụ.

## 8. Kiểm thử stateful pipeline ngoài fixture cộng tồn

Core fixture kiểm tra giao nhận, schema, idempotency và commit. Để kiểm tra cửa sổ, join hoặc dedup có state, cần thêm dữ kiện về vòng đời state.

### 8.1 Checkpoint phải khớp state và vị trí nguồn

Một checkpoint đúng biểu đạt một trạng thái logic có thể khôi phục. Nếu tự lấy state sau B0 nhưng vị trí nguồn sau B1, các tác động của B1 có thể bị mất. Nếu lấy state sau B1 nhưng đọc lại từ trước B1 rồi cộng tiếp không có cơ chế phù hợp, có thể áp dụng trùng trong state.

Flink mô tả checkpoint như điểm nhất quán gắn state toán tử với vị trí các luồng đầu vào; phục hồi khôi phục state và replay từ điểm tương ứng. Xem [Flink: state persistence](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/).

Một bài kiểm thử không nên tự ghép các file checkpoint không thuộc cùng snapshot rồi coi đó là một trường hợp engine phải xử lý bình thường. Nếu cố tình tạo hỏng/mất checkpoint, kỳ vọng hợp lệ có thể là từ chối phục hồi và chỉ ra cách dựng lại.

### 8.2 Event time và watermark cần timeline riêng

Với một tổng hợp cửa sổ, fixture bổ sung nên có:

```text
T1: nhận các sự kiện trong cửa sổ W
T2: checkpoint khi W còn mở
T3: tiến watermark qua mốc phát kết quả
T4: lỗi quanh ghi kết quả
T5: restore và giao lại phần nguồn theo giao thức
T6: nhận thêm sự kiện muộn theo chính sách
T7: chốt frontier và đối soát kết quả/revision
```

Cần xác định sự kiện muộn có được phép sửa kết quả hay phải đi đường riêng. Nếu chỉ so tập record mà không giữ chính sách thời gian, một batch offline đủ dữ liệu có thể có kết quả khác đường online một cách hợp lệ.

Đừng chờ `sleep(60s)` rồi giả định watermark đã tiến. Kiểm tra telemetry hoặc dùng cơ chế kiểm soát tiến độ của harness/engine.

### 8.3 State đã dọn và nguồn đã hết hạn

Các ca cần tách:

- State còn, input còn: phục hồi thường từ checkpoint.
- State mất, input còn đầy đủ: có thể dựng lại vào đích/thế hệ phù hợp.
- State còn nhưng tail cần đọc đã mất: checkpoint chưa đủ để tiếp tục đầy đủ.
- State và input cần thiết đều thiếu: không có bằng chứng phục hồi trọn vẹn từ những nguồn hiện có.

Điều kiện đạt trong ca mất nguồn là phát hiện và báo phạm vi thiếu, không phải tự reset tới cuối rồi làm job xanh.

Tăng retention hoặc khôi phục một cấu hình cũ không tự tạo lại record đã mất. Bài thử phục hồi cần kiểm chứng nguồn đọc lại thật sự, kể cả schema và quyền truy cập.

### 8.4 Nâng cấp query là một biến số riêng

Spark giới hạn các thay đổi có thể thực hiện khi tiếp tục dùng cùng checkpoint; một số thay đổi nguồn, sink hoặc state không được hỗ trợ hoặc có tác động cần xem xét riêng. Xem [Spark: recovery semantics khi thay query](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

Tách hai lần thử:

- Cùng artifact và cấu hình, chỉ gây lỗi: kiểm tra phục hồi do lỗi.
- Đổi query/serializer/state theo kế hoạch: kiểm tra nâng cấp và chuyển trạng thái.

Nếu thay cả logic lẫn checkpoint lẫn đích trong một ca, khó biết khác biệt đến từ đâu. Khi cần đổi nhiều phần, mô tả rõ trình tự và oracle của từng giai đoạn.

## 9. Dựng harness để lỗi xảy ra đúng nơi cần kiểm tra

Harness là phần điều phối fixture, failpoint, restart và kiểm tra kết quả. Nó cần đơn giản đủ để người khác hiểu ca thử đã làm gì.

### 9.1 Dùng tín hiệu xác định thay cho đoán thời điểm

Mã giả:

```text
prepare isolated source, checkpoint and sink for this test run
load fixture and record manifest
arm failpoint for:
    run_id = R
    phase = AFTER_EVENT_COMMIT
    event_id = M4
    hit_limit = 1

start pipeline
wait until failpoint confirms:
    target event committed
    client or process stopped before the next required step

assert failpoint was actually hit
capture durable sink state and latest successful progress
release the fault
restart with the intended checkpoint and artifacts
wait until target frontier and required outputs are complete
run semantic assertions
save evidence and remove only this test's fault controls
```

Nếu failpoint không được chạm, ca không chứng minh được đường lỗi. Kết quả đúng của một lần chạy không lỗi không được báo thành “recovery test passed”.

Cần giới hạn thời gian chờ để ca thất bại rõ ràng thay vì treo. Giới hạn đó là timeout của bài thử, không phải bằng chứng dữ liệu phải hoàn tất tại thời điểm đó.

### 9.2 Crash khác với graceful shutdown

Dừng có kiểm soát có thể flush, commit hoặc hoàn tất checkpoint. Nó hữu ích để kiểm tra quy trình bảo trì nhưng chưa mô phỏng mất tiến trình đột ngột.

Nên có ca riêng cho:

- Yêu cầu dừng sạch.
- Mất worker sau một điểm commit.
- Mất driver/coordinator.
- Kết nối tới một sink bị gián đoạn trong khi thành phần khác vẫn hoạt động.
- Kho checkpoint không ghi được hoặc checkpoint không hoàn tất.
- Request đã tới sink nhưng phản hồi bị chặn.

Không cần mọi tổ hợp trong mọi lần CI. Chọn những ranh giới có khả năng gây mất hoặc nhân đôi tác động theo giao thức thực tế.

### 9.3 Chỉ thay một nguyên nhân chính trong ca giải thích

Nếu đồng thời đổi schema, xóa checkpoint, đổi batch size và làm sink timeout, một khác biệt cuối có nhiều nguyên nhân khả dĩ.

Một ca có cấu trúc tốt ghi:

```text
Giả thuyết: retry sau commit M4 không làm tăng A lần nữa.
Điểm điều khiển: sau commit M4, trước hoàn tất B1.
Điều giữ cố định: artifact, schema, fixture, đích và chính sách.
Quan sát trung gian: M4 đã có và A=12.
Sau phục hồi: A=8, B=6, accepted={M1..M6}, frontier=8.
```

Sau các ca xác định, có thể bổ sung thử lỗi ngẫu nhiên hoặc nhiều lỗi liên tiếp để khám phá. Lưu seed và trace đủ để rút ra một ca nhỏ tái hiện được.

### 9.4 Cô lập môi trường và xác nhận đã gỡ lỗi

Mỗi run cần nguồn, checkpoint, namespace đích và failpoint có định danh riêng. Tránh dùng lại một checkpoint trong khi nhiều job cùng ghi.

Khi kết thúc, xác nhận:

- Không còn fault rule hoặc proxy đang gây gián đoạn cho run.
- Không còn writer cũ giữ quyền ghi vào scope đang phục vụ.
- Các bằng chứng cần điều tra đã được lưu.
- Chỉ tài nguyên thuộc run mới được dọn theo quy trình môi trường.

Một ca thất bại không nên tự xóa mọi bằng chứng ngay lập tức. Dọn quá sớm làm mất khả năng giải thích trạng thái trước và sau commit.

## 10. Kiểm tra kết quả bằng truy vấn và bằng chứng bền vững

Các đoạn SQL sau minh họa việc đối soát trên bảng hữu hạn. Tên bảng/cột cần được ánh xạ vào dự án thật. Không coi SQL này là kiểm chứng đã được thực thi.

### 10.1 So sánh số dư theo mọi khóa

```sql
WITH expected(sku, quantity) AS (
    VALUES ('A', 8), ('B', 6)
),
actual AS (
    SELECT sku, quantity
    FROM stock_balance
    WHERE test_scope = 'inventory-recovery-fixture-1'
)
SELECT
    e.sku AS expected_sku,
    a.sku AS actual_sku,
    e.quantity AS expected_quantity,
    a.quantity AS actual_quantity
FROM expected e
FULL OUTER JOIN actual a ON e.sku = a.sku
WHERE e.sku IS NULL
   OR a.sku IS NULL
   OR a.quantity IS NULL
   OR e.quantity <> a.quantity;
```

Điều kiện đạt là không có dòng khác biệt. Trước đó cần kiểm tra khóa `test_scope + sku` duy nhất. Nếu actual có hai dòng A cùng quantity 8, một phép so sánh giá trị đơn thuần có thể không phát hiện sai grain.

### 10.2 Tính duy nhất và nội dung sự kiện

```sql
SELECT source_system, event_id, COUNT(*) AS n
FROM accepted_movements
WHERE test_scope = 'inventory-recovery-fixture-1'
GROUP BY source_system, event_id
HAVING COUNT(*) <> 1;
```

Truy vấn này tìm event xuất hiện nhiều lần trong bảng actual, nhưng chưa phát hiện event hoàn toàn thiếu. Cần đối chiếu với tập expected chứa M1–M6 và nội dung:

```text
M1: A, +10
M2: A, -3
M3: B, +8
M4: A, +5
M5: B, -2
M6: A, -4
```

So sánh bằng full outer join theo identity giúp thấy hàng thiếu, hàng thừa và nội dung khác. Chỉ kiểm tra `COUNT(*)=6` không đủ vì một event thiếu và một event thừa có thể bù nhau.

### 10.3 Số dư phải giải thích được từ ledger

```sql
SELECT sku, SUM(normalized_delta) AS expected_from_ledger
FROM accepted_movements
WHERE test_scope = 'inventory-recovery-fixture-1'
GROUP BY sku;
```

Đối chiếu kết quả này với stock_balance. Đây là một lớp kiểm tra bổ sung. Nếu cả ledger lẫn balance cùng thiếu M4, chúng có thể khớp nhau nhưng vẫn sai oracle nguồn. Vì vậy cần cả ba góc nhìn:

```text
fixture/nguồn kỳ vọng
        ↕
accepted event
        ↕
số dư và kết quả phục vụ
```

### 10.4 Xác nhận phạm vi và trạng thái hoàn tất

Không chỉ đọc consumer lag tại một thời điểm. Với ca hữu hạn, xác nhận:

- Phạm vi [0,8) đã được xử lý theo chính sách.
- Frontier mục tiêu 8 đã được xác nhận ở lớp có thẩm quyền của pipeline.
- Không còn tác vụ ghi, giao dịch đang chờ hoặc batch chưa hoàn tất ảnh hưởng đến phạm vi.
- Sink và view phục vụ đã nhìn thấy dữ liệu theo mức nhất quán được yêu cầu.
- Không có lỗi chưa giải quyết làm báo cáo tính đầy đủ trở nên sai.

Ở Spark hoặc Flink, checkpoint của query có thể là nơi quản lý tiến độ có thẩm quyền; không mặc định một consumer-group offset bên ngoài luôn phản ánh đúng tiến độ đó. Dùng API/metadata phù hợp với connector thực tế.

Trong hệ thống nhiều partition, frontier là vector. Không lấy max offset chung để nói mọi partition đã hoàn tất.

### 10.5 Một biên bản bằng chứng tối thiểu

```text
Test case và run_id:
Manifest và checksum đầu vào:
Artifact, schema, policy, engine/connector versions:
Trạng thái ban đầu của checkpoint và sink:
Điểm lỗi đã yêu cầu:
Bằng chứng điểm lỗi đã được chạm:
Commit nào đã bền vững trước khi lỗi:
Tiến độ thành công gần nhất:
Lệnh/quy trình restart và artifact được dùng:
Frontier mục tiêu và frontier đạt được:
Khác biệt event set / content / balances:
Tình trạng sink khác và tác động ngoài:
Thời gian restore, catch-up và kiểm tra:
Kết luận, giới hạn và artifact điều tra:
```

Không cần lưu bí mật kết nối để tái hiện một ca. Định danh cấu hình và tham chiếu môi trường được quản lý phù hợp hơn việc chép token vào biên bản.

## 11. Các thuộc tính replay nên kiểm tra thêm

### 11.1 Thay cách chia batch

Chạy cùng fixture với:

- Một batch [0,8).
- Ba batch như mục 2.
- Các batch nhỏ hơn, gồm batch chỉ có bản sao.

Đối với phép cộng các event bất biến và idempotency đã định nghĩa, kết quả nghiệp vụ phải giống nhau. Nếu chỉ thay batch size mà tồn đổi, có thể logic đang dùng batch_id sai phạm vi hoặc bỏ trùng không đúng.

Số lần thử, số commit và metadata vận hành có thể khác. Không đòi chúng giống tuyệt đối nếu hợp đồng không yêu cầu.

### 11.2 Giao lại sự kiện ở các vị trí khác

Một bản sao giữ event_id và nội dung nhưng có offset giao nhận mới. Kết quả không được đổi.

Đây là ca quan trọng vì chống trùng bằng `topic/partition/offset` chỉ nhận diện một lần giao nhận ở vị trí đó. Khi nguồn xuất lại cùng event sang vị trí khác, định danh nghiệp vụ mới giúp nhận ra cùng biến động.

Nếu cùng event được chuẩn hóa từ schema khác nhưng giữ cùng ý nghĩa, cần quy tắc nội dung chuẩn ổn định. Không tính fingerprint từ nguyên chuỗi JSON nếu khác thứ tự field làm hai nội dung tương đương trông như xung đột.

### 11.3 Đổi thứ tự chỉ khi hợp đồng cho phép

Với fixture cộng tồn và không có kiểm tra theo thứ tự, tập event bất biến có tổng giao hoán. Có thể đổi thứ tự để kiểm tra kết quả cuối vẫn A=8, B=6.

Nhưng nếu nghiệp vụ từ chối xuất kho khi tồn tại thời điểm xử lý không đủ, thứ tự trở thành một phần của quy tắc. Khi đó không thể tùy ý đảo mọi event rồi đòi cùng kết quả.

Tương tự, watermark, join theo thời gian, “lấy bản đầu” hoặc lookup danh mục hiện tại có thể phụ thuộc timeline. Các thử biến đổi đầu vào phải tuân thủ giả định của bài toán.

### 11.4 Lặp lỗi và lỗi trong lúc phục hồi

Sau khi vượt qua một lần lỗi, thử lỗi lần nữa trong đoạn replay:

```text
B0 hoàn tất
→ M4 commit, crash
→ restart, M4 được nhận là duplicate
→ M5 commit, lại mất phản hồi
→ restart và hoàn tất
```

Kết quả vẫn theo oracle. Một cờ “chỉ retry một lần” trong ứng dụng có thể vô tình vượt qua ca lỗi đơn nhưng thất bại ở ca này.

Không kết luận một số lần thử hữu hạn chứng minh đúng với mọi lỗi. Kết hợp kiểm tra giao thức, invariant và các điểm lỗi có chủ đích để tăng độ tin cậy.

### 11.5 Writer cũ và kết quả snapshot

Một pipeline tổng hợp có thể ghi snapshot số dư thay vì áp dụng từng event. Khi đó cần bảo vệ phiên bản và quyền ghi.

Ca thử:

1. Writer mới công bố kết quả thế hệ G2.
2. Request bị chậm của writer G1 tới sink sau đó.
3. Sink phải từ chối hoặc ngăn G1 làm lùi dữ liệu G2.

Upsert theo SKU chỉ bảo vệ số dòng, không tự bảo vệ thứ tự phiên bản. Một snapshot cũ A=12 ghi sau snapshot mới A=8 vẫn có một dòng A nhưng sai giá trị.

Core fixture dùng delta có ledger; ca này kiểm tra một giao thức sink khác. Không áp dụng đồng thời hai giao thức mà chưa định nghĩa cách phối hợp.

## 12. Đo khả năng phục hồi và chọn phạm vi kiểm thử

### 12.1 Tách tính đúng và thời gian phục hồi

Các mốc nên ghi:

```text
t_fault: lỗi bắt đầu
t_detect: hệ thống phát hiện
t_restore: pipeline đã khôi phục và bắt đầu xử lý
t_caught_up: đã tới frontier mục tiêu hoặc độ trễ yêu cầu
t_verified: đối soát và điều kiện công bố đã đạt
```

Job chuyển sang RUNNING ở t_restore chưa có nghĩa dữ liệu đã bắt kịp. Một dịch vụ có thể hoạt động lại nhưng kết quả còn rất cũ.

Nếu nguồn còn đầy đủ và hợp đồng yêu cầu không mất sự kiện hợp lệ, kỳ vọng mất dữ liệu logic sau phục hồi là 0 trong phạm vi đã chốt. Không dùng “checkpoint cách năm phút” để chấp nhận mất năm phút trong khi dữ liệu vẫn có thể replay.

### 12.2 Kiểm tra năng lực bắt kịp

Giả sử backlog tại lúc bắt đầu phục hồi là 1200000 record, nguồn đến 600 record/s và pipeline phục hồi xử lý bền vững 1000 record/s.

```text
T_catch_up ≈ backlog / (processing_rate - arrival_rate)
           = 1200000 / (1000 - 600)
           = 3000 giây
           = 50 phút
```

Mô hình giả định tốc độ ổn định và không có nghẽn cục bộ khác. Đo tốc độ bao gồm ghi sink, xác thực và checkpoint. Nếu một partition nóng xử lý chậm hơn tốc độ đến, tổng cluster tốt vẫn chưa chứng minh bắt kịp.

Khoảng retention/khả năng archive phải bao phủ dữ liệu còn cần trong lúc phát hiện, sửa, restore và catch-up. Kiểm thử cần đọc được record thật từ điểm cũ, không chỉ xem cấu hình retention.

### 12.3 Chọn tầng kiểm thử theo rủi ro

| Tầng | Kiểm tra tốt | Giới hạn |
| --- | --- | --- |
| Kiểm tra hàm/schema | Mapping v1/v2, key, nội dung chuẩn | Chưa chứng minh commit thật |
| Kiểm tra hợp đồng sink | Unique key, giao dịch, retry, xung đột | Chưa gồm toàn bộ source/checkpoint |
| Tích hợp hữu hạn | Fixture, frontier, failpoint quanh commit | Chưa đại diện tải lớn |
| Diễn tập phục hồi có tải | Backpressure, checkpoint, restore, catch-up | Chi phí cao hơn, cần môi trường cô lập |
| Kiểm tra nâng cấp | Artifact/state/schema mới và quyền writer | Phải có oracle thay đổi rõ ràng |

Không cần chạy mọi diễn tập nặng cho mỗi sửa mô tả nhỏ. Nhưng thay đổi giao thức ghi, connector, khóa state, checkpoint hoặc dedup horizon cần các ca liên quan.

Chỉ thêm phép thử có khả năng phân biệt một lỗi thực tế. Một test khẳng định hằng số được trả lại bằng chính hằng số đó không kiểm tra khả năng phục hồi.

## 13. Bài tập

Làm các bài trước khi xem phần gợi ý đáp án.

### Bài 1 — Tính oracle

Dùng fixture ở mục 2.

a. Sau B0, B1 và B2, tồn A/B lần lượt là bao nhiêu?

b. Có bao nhiêu lần giao nhận và bao nhiêu sự kiện logic?

c. Vì sao chỉ kiểm tra tổng hai SKU bằng 14 là chưa đủ?

### Bài 2 — Phục hồi lỗi từng phần

B0 đã hoàn tất. B1 nhận M2 là bản sao, commit M4 rồi dừng trước M5. Tiến độ nguồn gần nhất vẫn là 3.

a. Số dư và accepted set ngay trước crash là gì?

b. Khi đọc lại B1, từng event phải được xử lý thế nào?

c. Kết quả sau B2 là gì?

### Bài 3 — Commit không rõ kết quả

Client timeout khi gửi M5. Sink thực tế đã commit M5 nhưng phản hồi bị mất.

a. Vì sao không thể mặc định giao dịch thất bại?

b. Retry an toàn cần những điều kiện gì?

c. Một mock ném lỗi trước khi gọi sink đã kiểm tra được trường hợp này chưa?

### Bài 4 — Tìm lỗi ledger

Hai triển khai:

- A ghi ledger trước, rồi mới cập nhật balance trong giao dịch khác.
- B cập nhật balance trước, rồi mới ghi ledger trong giao dịch khác.

a. Nêu điểm lỗi khiến A mất tác động M4.

b. Nêu điểm lỗi khiến B áp dụng M4 hai lần.

c. Với một lần lỗi đó và các event khác đúng, A cuối của mỗi triển khai có thể là bao nhiêu?

### Bài 5 — Nhiều sink

Lakehouse đã ghi M4 nhưng database số dư chưa ghi. Retry kiểm tra lakehouse, thấy M4 đã tồn tại rồi bỏ qua toàn bộ M4.

a. Kết luận này sai ở đâu?

b. Đề xuất một thiết kế để database có thể bắt kịp.

c. Trong thời gian hai đích chưa cùng frontier, báo cáo cần phản ánh điều gì?

### Bài 6 — Đánh giá một báo cáo kiểm thử

Biên bản ghi:

```text
Job restart thành công.
Không còn error trong 5 phút.
COUNT(*) của accepted_movements bằng 6.
Tổng quantity của balance bằng 14.
Kết luận: replay và recovery hoàn toàn đúng.
```

Nêu những bằng chứng còn thiếu. Cần phân biệt kết luận trong phạm vi một ca với bảo đảm cho mọi lỗi.

### Bài 7 — Thiết kế ca replay độc lập

Đích đã có A=8, B=6 và ledger đủ M1–M6. Nhóm muốn dùng checkpoint mới và chia batch khác để đọc lại [0,8).

a. Kết quả nghiệp vụ mong đợi là gì?

b. Vì sao chỉ dùng batch_id để chống trùng có thể không đủ?

c. Nếu dựng đích mới rỗng, có nên sao chép nguyên ledger cũ mà không sao chép số dư tương ứng không?

## 14. Gợi ý đáp án

### Bài 1

a. B0: A=7, B=8. B1: A=12, B=6. B2: A=8, B=6.

b. Tám lần giao nhận và sáu sự kiện logic. Offset 3 lặp M2, offset 7 lặp M4.

c. Sai lệch theo khóa có thể bù nhau. Cần so A/B riêng, tập event, nội dung chuẩn hóa, tính duy nhất và quan hệ ledger–balance với nguồn.

### Bài 2

a. A=12, B=8; accepted={M1,M2,M3,M4}. B1 chưa hoàn tất.

b. M2 và M4 được nhận là bản sao cùng nội dung, không đổi số dư. M5 mới được áp dụng -2 cho B. Sau đó B1 đạt A=12, B=6 và tiến độ có thể xác nhận đến 6 theo giao thức.

c. B2 áp dụng M6 -4 cho A; bản sao M4 không đổi kết quả. Cuối cùng A=8, B=6, accepted=6 và frontier mục tiêu 8.

### Bài 3

a. Timeout chỉ cho biết client không nhận xác nhận đúng hạn; commit có thể đã bền vững.

b. Cần định danh ổn định, so sánh nội dung và cơ chế sink bảo đảm cùng event không tác động thêm. Ledger và dữ liệu phải nhất quán theo giao thức thực tế. Bài thử phải quan sát được commit và mất phản hồi.

c. Chưa. Mock đó kiểm tra đường chưa có tác động, không kiểm tra trạng thái đã commit nhưng client không biết.

### Bài 4

a. Lỗi sau ledger M4 commit nhưng trước khi cộng +5. Retry thấy M4 đã xử lý rồi bỏ qua.

b. Lỗi sau cộng +5 nhưng trước ledger M4. Retry chưa thấy M4 nên cộng lần nữa.

c. Triển khai A có thể cho A=3; triển khai B có thể cho A=13, thay vì 8. Đó là lý do đối soát phải nối ledger với số dư và oracle nguồn.

### Bài 5

a. Bằng chứng M4 đã có ở một sink không chứng minh tác động tương ứng đã có ở sink còn lại.

b. Có thể dùng fact chuẩn bền vững rồi materialize database bằng pipeline có tiến độ riêng, hoặc mỗi sink có ledger áp dụng riêng cùng cơ chế đối soát. Nếu cần công bố đồng bộ, thêm giao thức manifest/phiên bản phù hợp.

c. Cần hiển thị hoặc lưu trạng thái chưa đồng bộ, frontier và phạm vi thiếu. Không công bố cả hai đã đầy đủ chỉ vì một đích ghi thành công.

### Bài 6

Còn thiếu ít nhất:

- Manifest/phạm vi đầu vào và artifact/schema/config đã dùng.
- Oracle độc lập và nội dung chuẩn của M1–M6.
- Điểm lỗi cụ thể và bằng chứng nó đã được chạm.
- Commit nào có trước lỗi và checkpoint/frontier tương ứng.
- So sánh tập event, hàng thiếu/thừa, tính duy nhất và nội dung.
- Số dư từng SKU và quan hệ với ledger.
- Tình trạng các sink khác, tác động ngoài và giao dịch đang chờ.
- Tiến độ hoàn tất cùng điều kiện chốt phạm vi.
- Thời gian restore/catch-up và nguồn phục hồi còn đọc được.

Ngay cả khi một ca đầy đủ đạt, kết luận phải giới hạn ở giao thức, cấu hình và điểm lỗi đã kiểm tra; không tuyên bố mọi lỗi đều được chứng minh an toàn.

### Bài 7

a. A=8, B=6 và tập accepted vẫn đúng sáu event. Audit lần thử có thể tăng theo thiết kế, nhưng tác động nghiệp vụ giữ nguyên.

b. Batch mới có thể có định danh hoặc ranh giới khác. Ngoài ra cùng event đã có ở nhiều batch trong fixture. Cần event identity và cách ghi phù hợp với mục tiêu replay độc lập.

c. Không. Ledger sẽ khiến các event bị bỏ qua trong khi số dư mới chưa có. Dựng lại cần một trạng thái đầu nhất quán: thường bắt đầu cả ledger và số dư mới từ rỗng, hoặc phục hồi một snapshot chứa chúng cùng frontier đúng.
