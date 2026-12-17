# Thử dừng tác vụ giữa hai bản ghi và xác minh lần chạy sau tiếp tục mà không nhân đôi thay đổi

## 1. Vấn đề: tác vụ đã làm một nửa không được làm gấp đôi

Giả sử ứng dụng di động **FieldNotes** tải một lô thay đổi rồi cập nhật dữ liệu ngoại tuyến. Một worker có bốn bản ghi cần xử lý. Nó ghi xong bản ghi thứ hai, nhưng hệ điều hành yêu cầu dừng trước khi worker bắt đầu bản ghi thứ ba. Khi có điều kiện, ứng dụng khởi chạy lại cùng công việc.

Có ba kiểu lỗi phổ biến:

1. **Bỏ sót:** worker lưu vị trí tiếp tục là bản ghi thứ ba dù bản ghi thứ hai chưa thật sự được commit.
2. **Nhân đôi:** worker xử lý lại bản ghi thứ hai và cộng thay đổi thêm lần nữa vì đã commit hiệu ứng nhưng chưa lưu checkpoint.
3. **Báo thành công giả:** hệ điều hành đã dừng tác vụ sau hai bản ghi, nhưng UI vẫn nói toàn bộ bốn bản ghi đã được áp dụng.

Chủ đề của bài không phải chỉ là “chạy Worker” mà là **chứng minh tính đúng khi tác vụ bị ngắt ngay giữa hai bản ghi**, sau đó **chạy lại mà hiệu ứng nghiệp vụ không nhân đôi**.

Bài thuộc chương **Tác vụ nền** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và công việc nền. Từ ngữ **background** ở đây bao gồm WorkManager trên Android và các task được iOS điều phối; còn nguyên tắc transaction, idempotency và checkpoint là logic có thể chia sẻ giữa nền tảng. Không có SPECIAL_NOTE hay bộ dữ liệu thực hành bắt buộc riêng được cung cấp cho bài này.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt **tác vụ chạy lại** với **hiệu ứng thay đổi được áp dụng một lần**.
- Dựng một fixture gồm bốn bản ghi và **dừng xác định sau commit bản ghi thứ hai**.
- Giải thích tại sao **checkpoint và thay đổi dữ liệu phải nhất quán trong một transaction**.
- Dùng **operation ID ổn định, unique constraint, transaction và revalidate** để ngăn double-apply.
- Xử lý các vị trí ngắt khó: trước transaction, giữa transaction, sau commit nhưng trước checkpoint/ACK, sau thao tác server.
- Kiểm bằng **fake scheduler/gate** thay vì chờ thời gian ngẫu nhiên.
- Liên hệ Android **CoroutineWorker/WorkManager stop-cancellation**, iOS **BGProcessingTask expiration**, local database và server idempotency.
- Viết acceptance tests chứng minh cả **không thiếu, không trùng, không lẫn dữ liệu tài khoản**.

**Phạm vi:** tất cả record, delta, số điểm và giờ trong bài là dữ liệu giả lập, không phải đo lường hay dữ liệu người dùng. Mã Kotlin/Swift/SQL là ví dụ kiến trúc; việc build, Content QA và thiết bị thực thuộc bước kiểm tra sau.

## 2. Bộ dữ liệu chuẩn: bốn thay đổi có ID bền vững

Trong ví dụ, FieldNotes giữ một **tổng điểm kiểm tra** giả định, ban đầu là **100 điểm**. Một lô **BATCH-42** gồm bốn phép điều chỉnh; mỗi phép có **change_id riêng**, áp dụng vào cùng tổng.

~~~csv
batch_id,change_id,record_id,sequence,delta_points
BATCH-42,C01,R01,0,5
BATCH-42,C02,R02,1,3
BATCH-42,C03,R03,2,7
BATCH-42,C04,R04,3,2
~~~

**Quy ước sequence bắt đầu từ 0**. Một record được xử lý đúng khi hiệu ứng delta của nó đã được commit cùng sổ ghi nhận **change_id đã áp dụng**; nhận message hoặc bắt đầu transaction chưa tính là hoàn tất.

| Bước đã commit | Change cuối | Điểm tăng từ bước đó | Tổng điểm đúng | Checkpoint next_index | Số change đã áp dụng |
|---|---|---:|---:|---:|---:|
| Ban đầu | Chưa có | 0 | **100** | **0** | 0 |
| 1 | C01 | +5 | **105** | **1** | 1 |
| 2 | C02 | +3 | **108** | **2** | 2 |
| 3 | C03 | +7 | **115** | **3** | 3 |
| 4 | C04 | +2 | **117** | **4** | 4 |

### 2.1. Điểm dừng chính xác

**Điểm dừng của bài** là **sau khi transaction áp dụng C02 đã commit** và **trước khi bắt đầu transaction C03**. Lần đầu có thể đã *nhận* yêu cầu dừng ngay tại ranh giới này. Tại thời điểm dừng:

~~~text
batch_id = BATCH-42
committed_change_ids = { C01, C02 }
score_total = 108
next_index = 2
batch_state = INTERRUPTED / ELIGIBLE_TO_RESUME
not_yet_applied = { C03, C04 }
~~~

Khi được thực thi tiếp, worker bắt đầu từ sequence 2 hoặc quét lại toàn lô rồi bỏ qua các change đã có trong sổ. Kết quả cuối **phải là 117**, với đúng **4 change duy nhất**, dù worker được khởi chạy lại một hay nhiều lần.

### 2.2. Kết quả sai dễ nhận diện

| Cách triển khai sai | Hậu quả trên fixture |
|---|---|
| Chạy lại từ đầu, cộng C01 và C02 thêm lần nữa | **125** = 108 + 5 + 3 + 7 + 2. |
| Sau commit C02 nhưng checkpoint vẫn 1, replay C02 không kiểm ledger | **120** = 108 + 3 + 7 + 2. |
| Checkpoint ghi 3 khi C03 chưa commit | C03 bị bỏ, tổng **110** = 108 + 2. |
| Dừng sau C02 và báo completed | Tổng còn **108**, thiếu hai change nhưng UI báo thành công. |
| Áp đúng C01–C04 mỗi ID một lần | **117** = 100 + 5 + 3 + 7 + 2. |

**Không cộng số từ các tình huống lỗi độc lập vào kết quả chuẩn.** Các hàng trên là những mô phỏng lỗi khác nhau để test, không phải sự kiện nối tiếp.

## 3. Phân biệt ba loại “một lần”

**Một lần chạy worker** không có nghĩa **một lần delivery**, và không tự chứng minh **một lần hiệu ứng**.

| Khái niệm | Ý nghĩa | Có thể lặp? |
|---|---|---|
| **Execution attempt** | Một lần OS khởi động worker/handler | **Có**, OS có thể dừng và chạy lại. |
| **Delivery** | Một record xuất hiện trong một page, queue hoặc request | **Có**, nguồn có thể giao lại hoặc client đọc lại. |
| **Business effect** | Cộng delta vào score, tạo invoice, ghi receipt, upload report | **Không được nhân đôi** nếu contract yêu cầu idempotent. |

Do đó, mục tiêu thực tế thường là **at-least-once execution/delivery + idempotent effects**, không phải “OS bảo đảm thực thi đúng một lần”. Trong hệ thống phân tán, nếu side effect nằm ở server, cần hợp đồng idempotency hoặc reconciliation phía server; không có một transaction SQLite đơn lẻ có thể bao trùm cả remote API.

### 3.1. Hai bộ bảo vệ độc lập

1. **Checkpoint/cursor** giúp công việc **tiếp tục hiệu quả** từ bản ghi chưa hoàn tất.
2. **Sổ applied changes với unique key** giúp công việc **an toàn khi replay**, ngay cả nếu checkpoint bị chậm hoặc worker quay về đầu.

**Chỉ dùng checkpoint là chưa đủ**, vì có thể crash sau khi cập nhật dữ liệu nhưng trước khi lưu con trỏ. **Chỉ dùng ledger nhưng không lưu tiến độ** có thể đúng kết quả nhưng phải quét toàn bộ lô lớn mỗi lần. Phối hợp cả hai với transaction và một stable manifest tạo ra kết quả vừa đúng vừa dễ phục hồi.

### 3.2. “Một ID” phải đại diện cho một mutation ổn định

Khóa **(profile_id, batch_id, change_id)** phải không đổi qua các lần retry. Nếu C02 được đọc lại nhưng payload delta đổi từ **+3** thành **+30**, không được âm thầm coi đó là cùng mutation rồi bỏ qua hoặc áp thêm. Cần **payload hash/version** và quy tắc update/compensation riêng, vì hai payload khác nhau không phải bản giao lặp tương đương.

## 4. Quy tắc bất biến cần kiểm sau mọi lần ngắt

Với bài này, định nghĩa các invariant:

1. **Đã commit thì có bằng chứng:** mỗi change đã áp dụng xuất hiện đúng một lần trong applied ledger.
2. **Hiệu ứng và ledger nguyên tử:** không thể có score đã tăng nhưng ledger chưa ghi, hoặc ngược lại, sau một transaction hoàn tất.
3. **Checkpoint không vượt quá công việc đã commit:** nếu next_index=2, C01 và C02 đã được xác nhận áp dụng.
4. **Cùng operation ID + payload hash không tăng score lần nữa** khi replay.
5. **Mọi thay đổi thuộc đúng profile và batch**, không lấy callback của người dùng A ghi vào dữ liệu của B.
6. **Chỉ COMPLETED nếu bốn ID đã được xác minh** và checkpoint đã đạt 4 theo manifest chuẩn.
7. **Sau khi bị yêu cầu dừng, không bắt đầu record mới**; nếu một transaction đang diễn ra, hoặc nó hoàn tất nguyên tử hoặc được rollback.
8. **Phục hồi sau process death không đòi dữ liệu RAM của worker cũ**; state tối thiểu đã được lưu bền vững.

### 4.1. Không tính transaction bắt đầu là thay đổi đã áp dụng

Nếu C02 đang trong transaction, một lệnh STOP có thể đến trước COMMIT. Cần để transaction **rollback** khi operation bị hủy hoặc bảo đảm commit nguyên tử theo contract database. Không cập nhật checkpoint sang 2 trong một luồng độc lập trong khi transaction C02 có thể chưa commit.

### 4.2. Không giả quá trình ngắt luôn “lịch sự”

Thiết bị có thể hết pin hoặc process bị kill mà không có cơ hội gọi hàm stop. Hệ thống đúng phải phục hồi dựa trên **transaction bền vững**, không đặt toàn bộ tính đúng vào callback **onStopped/expirationHandler** vốn chỉ là cơ hội cleanup tốt nhất.

## 5. Timeline dừng giữa C02 và C03

~~~mermaid
sequenceDiagram
    autonumber
    participant OS as Scheduler / OS
    participant W1 as Worker lần 1
    participant DB as Local DB
    participant W2 as Worker lần 2
    OS->>W1: Start(BATCH-42)
    W1->>DB: Transaction C01 (ledger + delta + next=1)
    DB-->>W1: COMMIT, score=105
    W1->>DB: Transaction C02 (ledger + delta + next=2)
    DB-->>W1: COMMIT, score=108
    OS->>W1: Stop / cancel trước C03
    W1-->>OS: Ngừng mở transaction mới
    Note over DB: Bền vững: ledger C01,C02; next=2
    OS->>W2: Run again khi phù hợp
    W2->>DB: Read checkpoint/manifest
    DB-->>W2: next=2
    W2->>DB: Transaction C03 (+7; next=3)
    DB-->>W2: COMMIT, score=115
    W2->>DB: Transaction C04 (+2; next=4)
    DB-->>W2: COMMIT, score=117
    W2->>DB: Verify ledger=4, mark COMPLETED
    W2-->>OS: Completed
~~~

**Bản ghi nào đã commit trong lần chạy thứ nhất được giữ nguyên**. WorkManager/BGTaskScheduler có thể chọn thời điểm khởi động lần sau, nhưng không được quyết định lại semantics của mutation dựa trên số lần chạy.

## 6. Biểu diễn trạng thái: batch khác record

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Running: Scheduler bắt đầu
    Running --> Pausing: Stop / expiration
    Pausing --> Interrupted: Không mở record mới
    Running --> Interrupted: Process chết bất ngờ
    Interrupted --> Running: OS/app cho phép chạy lại
    Running --> Completed: next=4, ledger=4, state commit
    Running --> NeedsReview: ID trùng nhưng payload khác
    Running --> FailedPermanent: Manifest hoặc permission sai
    Pending --> Cancelled: User hủy
    Running --> Cancelled: Hủy nghiệp vụ có kiểm soát
    Completed --> [*]
    NeedsReview --> [*]
    FailedPermanent --> [*]
    Cancelled --> [*]
~~~

**Trạng thái của batch** là PENDING/RUNNING/INTERRUPTED/COMPLETED/NEEDS_REVIEW; **trạng thái của từng change** được xác minh bằng ledger. Không tạo cột **isCompleted=true** trong RAM rồi tin nó tồn tại sau process death.

### 6.1. Stop của OS khác Cancel của người dùng

- **OS stop/expiration:** có thể cho phép worker tự chạy lại khi điều kiện/permission phù hợp, dùng checkpoint.
- **User chọn Tạm dừng:** giữ batch PAUSED_BY_USER và **không tự resume** trái ý định; user bấm Tiếp tục mới enqueue lại.
- **User chọn Hủy hoàn toàn:** chính sách nghiệp vụ phải quyết định giữ nguyên các hiệu ứng đã commit, bù trừ hay xóa kết quả theo quy tắc. Không giả “hủy” sẽ rollback hai transaction đã COMMIT.

### 6.2. Bất biến của màn hình

Khi dừng sau C02, UI đúng là **“Đã xử lý 2/4, chờ tiếp tục; tổng đã xác nhận 108 điểm”**. Khi chạy lại xong, UI mới được hiển thị **“Hoàn tất 4/4; tổng 117 điểm”**. Không suy số phần tử đã áp dụng từ một bộ đếm callback không lưu bền vững.

## 7. Thiết kế kho lưu trữ để có thể phục hồi sau khi process chết

Chỉ cần lưu ba loại dữ liệu logic:

- **aggregate_score:** trạng thái nghiệp vụ được thay đổi, khởi đầu 100.
- **applied_changes:** ledger xác định change nào đã được áp dụng.
- **batch_progress:** manifest và checkpoint để biết lần chạy kế tiếp nên đọc từ đâu.

~~~sql
CREATE TABLE aggregate_score (
    profile_id TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    total_points INTEGER NOT NULL,
    PRIMARY KEY (profile_id, batch_id)
);

CREATE TABLE batch_progress (
    profile_id TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    manifest_hash TEXT NOT NULL,
    next_index INTEGER NOT NULL DEFAULT 0,
    batch_state TEXT NOT NULL DEFAULT 'PENDING',
    PRIMARY KEY (profile_id, batch_id),
    CHECK (next_index >= 0),
    CHECK (batch_state IN (
        'PENDING', 'RUNNING', 'INTERRUPTED',
        'PAUSED_BY_USER', 'COMPLETED',
        'NEEDS_REVIEW', 'FAILED_PERMANENT', 'CANCELLED'
    ))
);

CREATE TABLE applied_changes (
    profile_id TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    change_id TEXT NOT NULL,
    sequence_index INTEGER NOT NULL,
    payload_hash TEXT NOT NULL,
    delta_points INTEGER NOT NULL,
    PRIMARY KEY (profile_id, batch_id, change_id),
    UNIQUE (profile_id, batch_id, sequence_index)
);

CREATE INDEX idx_changes_by_batch
    ON applied_changes(profile_id, batch_id, sequence_index);
~~~

**Giải thích:** đây là schema học tập SQLite, chưa chứa mã hóa dữ liệu, khóa ngoại, migration, timestamp, lease/ownership, audit và chính sách retention hoàn chỉnh. Trong một ứng dụng triển khai thật, cần thêm ràng buộc khóa ngoại và quản lý dữ liệu khi account logout/xóa.

### 7.1. Khởi tạo batch chuẩn

~~~sql
-- Ví dụ: transaction setup riêng, chỉ chạy một lần cho batch.
BEGIN IMMEDIATE;
INSERT INTO aggregate_score(profile_id, batch_id, total_points)
VALUES ('USER-A', 'BATCH-42', 100);
INSERT INTO batch_progress(
    profile_id, batch_id, manifest_hash, next_index, batch_state
)
VALUES ('USER-A', 'BATCH-42', 'HASH-OF-CANONICAL-MANIFEST', 0, 'PENDING');
COMMIT;
~~~

**HASH-OF-CANONICAL-MANIFEST là placeholder**, không phải giá trị SHA thật. Trong code thực, tính hash từ danh sách bất biến gồm thứ tự, ID, payload và contract version. Không lấy hash chỉ từ tên batch để suy manifest không đổi.

### 7.2. Phải lưu đầu vào hoặc nguồn có thể đọc lại

Nếu bốn change chỉ nằm trong List Kotlin/Swift ở RAM, khôi phục sau process death có thể không biết cần chạy C03/C04 gì. Lưu **manifest/payload trong local database hoặc file bền**, hay có nguồn remote đáng tin có thể truy vấn lại theo batch version. Khi đọc lại phải so manifest hash và identity; nếu nguồn thay đổi payload, không được âm thầm áp checkpoint cũ trên dữ liệu mới.

### 7.3. Scope của identity

**Change ID chỉ có nghĩa trong namespace của nó.** Khóa có profile_id và batch_id ngăn việc C01 của một batch khác bị nhầm là đã xử lý. Nếu change_id được hệ thống nguồn cam kết unique toàn cục, có thể thiết kế khóa khác; phải chứng minh chứ không suy từ chuỗi tên.

## 8. Một transaction cho một bản ghi: ghi cả effect, ledger và progress

Giả sử đang áp dụng **C02 ở sequence=1**, checkpoint trước đó là **1**, tổng điểm **105**. Một transaction lý tưởng thực hiện:

~~~text
BEGIN TRANSACTION
  Verify profile, batch, manifest and current checkpoint
  Verify no conflicting payload for same change_id
  INSERT applied_changes C02 if absent
  IF C02 newly inserted:
      UPDATE aggregate_score: total_points += 3
  Advance checkpoint 1 -> 2 if expected index matches
COMMIT
~~~

Sau COMMIT, ba trạng thái **C02 trong ledger**, **total=108** và **next_index=2** cùng bền vững. Nếu process chết trước COMMIT và database rollback, cả ba không đổi. **Không có trạng thái hợp lệ trung gian** như score=108 nhưng ledger không có C02.

### 8.1. Vì sao update counter phải có điều kiện insert thành công?

~~~text
Wrong:
    INSERT OR IGNORE INTO applied_changes(...C02...)
    UPDATE aggregate_score SET total_points = total_points + 3

Correct:
    inserted = INSERT OR IGNORE INTO applied_changes(...C02...)
    IF inserted:
        UPDATE aggregate_score SET total_points = total_points + 3
~~~

**INSERT OR IGNORE có thể bỏ qua bản ghi đã tồn tại.** Nếu vẫn luôn cộng, lần replay sẽ nhân đôi thay đổi dù ledger chỉ còn một hàng. Cần đọc/kiểm **payload hash** của ID trùng trước khi bỏ qua; xung đột ID nhưng payload khác là lỗi contract cần xử lý rõ.

### 8.2. Tại sao không commit từng câu lệnh riêng?

Nếu chạy **UPDATE total** rồi commit, sau đó mới INSERT ledger trong transaction khác, crash giữa hai phần để lại score đã tăng nhưng không có dấu vết C02. Nếu chạy ledger trước rồi score sau, crash giữa hai phần tạo tình trạng C02 “đã làm” nhưng tổng chưa tăng. **Đồng nhất ranh giới transaction** là cách ngăn hai trạng thái bất nhất này trong local database.

### 8.3. Cursor và ledger vẫn đều cần thiết

Trong cùng transaction, cập nhật **next_index** từ 1 lên 2 sau khi xác minh mutation. Nếu chạy lại từ checkpoint 2, worker chỉ cần C03/C04. Nếu worker vì lỗi hoặc dữ liệu nạp lại từ đầu, ledger ngăn áp lại C01/C02. Đây là hai hàng phòng thủ cho hai loại sai khác nhau.

## 9. Crash matrix: mọi điểm ngắt phải có kỳ vọng rõ

| Điểm ngắt của C02 | Dấu vết bền vững dự kiến | Khi chạy lại phải làm gì? |
|---|---|---|
| **A. Trước BEGIN** | Sau C01: score 105, next=1, ledger C01 | Áp C02 một lần rồi C03/C04. |
| **B. Sau INSERT C02 nhưng trước COMMIT** | Transaction rollback; vẫn score 105, next=1, ledger C01 | Áp lại C02 bình thường. |
| **C. Sau UPDATE total nhưng trước COMMIT** | Transaction rollback; vẫn score 105, next=1, ledger C01 | Áp lại C02 bình thường. |
| **D. Sau UPDATE checkpoint nhưng trước COMMIT** | Transaction rollback; vẫn score 105, next=1, ledger C01 | Áp lại C02 bình thường. |
| **E. Ngay sau COMMIT C02, trước C03** | Score 108, next=2, ledger C01/C02 | Chỉ cần C03/C04; cuối 117. |
| **F. Sau COMMIT C02, trước WorkInfo/result** | Giống E; scheduler chưa biết kết quả | Chạy lại an toàn; không lặp C02. |
| **G. Replay cả batch sau E** | Bắt đầu từ C01/C02 đã có ledger | Skip duplicate có kiểm payload; cuối 117. |
| **H. C03 đang commit, OS gửi stop** | C03 **hoặc** commit nguyên tử **hoặc** rollback; không nửa chừng | Đọc DB để biết next=2 hay 3, tiếp tục đúng. |

### 9.1. Định nghĩa “dừng giữa hai bản ghi” theo transaction

Bài kiểm thử chính dùng điểm **E**, không bấm Stop một cách may rủi trong lúc C02 vẫn thực thi. Test phải có **rào chắn sau COMMIT C02** để tạo một state bền vững, rồi **không cho C03 bắt đầu**. Các ca A–D và H là fault-injection bổ sung, không thay điểm dừng chính.

### 9.2. Crash thật khác exception thông thường

Ném exception trong ứng dụng có thể chạy cleanup, transaction wrapper tự rollback, nhưng **process bị kill** không gọi finally. Để chứng minh crash recovery, cần đóng/mở lại database file và khôi phục một runner mới trong integration test; unit fake chỉ chứng minh thuật toán chuyển trạng thái.

## 10. Stable manifest: tránh đổi thứ tự rồi tiếp tục sai bản ghi

Nếu lần đầu thứ tự là **C01,C02,C03,C04**, checkpoint=2 có nghĩa **C03 tiếp theo**. Nếu lần chạy sau API trả **C03,C01,C04,C02** nhưng worker chỉ lấy phần tử thứ 3, nó sẽ chọn C04 trước C03; ở một số domain, việc đổi thứ tự có thể phá tính đúng.

### 10.1. Hai chiến lược có thể chọn

| Chiến lược | Ưu điểm | Điều kiện |
|---|---|---|
| **Manifest bất biến + cursor** | Tiếp tục nhanh từ next_index | Danh sách và thứ tự record không đổi trong batch version. |
| **Quét lại unique changes + ledger** | Không phụ thuộc index để chống trùng | Biết đủ tập change ID/payload, có quy tắc thứ tự nếu có dependency. |

Với fixture BATCH-42, chọn **manifest bất biến theo sequence** và giữ ledger làm lớp chống trùng. Nếu server cung cấp version mới, tạo **batch_id/manifest version mới hoặc reconciliation flow**, không tự thay nội dung BATCH-42 rồi giữ next_index cũ.

### 10.2. Conflict không được biến thành duplicate vô hại

Nếu local ledger lưu **C02 delta=3** nhưng nguồn gửi **C02 delta=30** với cùng ID, cần báo **NEEDS_REVIEW / PAYLOAD_CONFLICT**. Nếu sửa nghiệp vụ hợp lệ, provider phải cung cấp **versioned change mới** hoặc đường update/compensation rõ. Bỏ qua xung đột sẽ che dữ liệu sai; cộng thêm 30 sẽ gây double effect.

### 10.3. Chống tài nguyên lạ

Tất cả đầu vào cần kiểm ID không rỗng, delta trong khoảng hợp lệ, số nguyên không overflow, sequence liên tục/duy nhất, signature/source nếu có và owner phù hợp. Một transaction rollback khi dữ liệu sai giúp không để batch nửa đúng/nửa sai được đánh dấu COMPLETED.

## 11. Kotlin: mô hình một thay đổi và contract của repository

Tách phần **tạo hiệu ứng đúng một lần** khỏi WorkManager. Worker chỉ gọi domain service; tất cả mutation có ý nghĩa nằm trong một **durable repository**.

~~~kotlin
data class ChangeRecord(
    val batchId: String,
    val changeId: String,
    val reportId: String,
    val sequenceIndex: Int,
    val deltaPoints: Long,
    val payloadHash: String
)

data class BatchSnapshot(
    val profileId: String,
    val batchId: String,
    val manifestHash: String,
    val nextIndex: Int,
    val totalPoints: Long,
    val batchState: String
)

enum class ApplyEffect {
    APPLIED_NEW,
    ALREADY_APPLIED_SAME_PAYLOAD
}

interface DurableChangeStore {
    suspend fun load(
        profileId: String, batchId: String
    ): BatchSnapshot

    // Ba phép ghi effect + ledger + checkpoint
    // phải nằm trong MỘT local DB transaction.
    suspend fun applyExactlyOnce(
        profileId: String,
        batchId: String,
        expectedManifestHash: String,
        change: ChangeRecord
    ): ApplyEffect

    suspend fun verifyAndMarkComplete(
        profileId: String,
        batchId: String,
        manifest: List<ChangeRecord>,
        manifestHash: String
    ): Boolean
}
~~~

**Payload hash** phải dựa trên biểu diễn canonical bao gồm changeId, reportId, sequence, delta và version theo contract. Để test, có thể dùng các chuỗi hằng **H-C01..H-C04** với điều kiện fake kiểm chính xác; trong ứng dụng thật không dùng chuỗi tùy ý làm hash bảo mật.

### 11.1. Tại sao repository không nhận nguyên một Worker?

Repository nên chạy được từ **unit test, WorkManager, foreground sync và iOS adapter** với cùng semantics. Nếu logic dedupe sống bên trong Worker, lần import qua UI có thể chạy một quy tắc khác, dẫn đến double effects khi cùng job có nhiều đường kích hoạt.

### 11.2. Không dùng counter trong RAM làm nguồn sự thật

Một biến Kotlin **var processed=2** chỉ sống trong process và có thể còn bị cập nhật sau callback đến muộn. **nextIndex=2 trong database transaction** mới là chứng cứ bền vững. UI quan sát database snapshot thay vì phụ thuộc một singleton Worker.

## 12. Room/SQLite: ví dụ ranh giới transaction có kiểm tra trùng

Một DAO trong ứng dụng thực cần có các thao tác:

~~~text
dao.readBatchProgress(profile, batch)
dao.readAppliedHash(profile, batch, change)
dao.insertAppliedIgnoreConflict(appliedRow) -> rowId hoặc -1
dao.readScore(profile, batch)
dao.setScore(profile, batch, newScore) -> affectedRows
dao.advanceIfExpected(profile, batch, expectedIndex, newIndex)
dao.readAllAppliedIdsAndHashes(profile, batch)
dao.markCompleteIfExpected(profile, batch, totalCount)
~~~

Các phương thức DAO ở trên là **hợp đồng trừu tượng cần triển khai bằng @Dao/@Query/@Insert với tên cột từ schema mục 7**, không phải API sẵn có của Room. Phần Kotlin dưới minh họa lớp nối với **RoomDatabase.withTransaction**:

~~~kotlin
import androidx.room.withTransaction

class TransactionalChangeStore(
    private val database: FieldNotesDatabase,
    private val dao: AppliedChangeDao
) {
    suspend fun applyExactlyOnce(
        profileId: String,
        batchId: String,
        manifestHash: String,
        item: ChangeRecord
    ): ApplyEffect = database.withTransaction {
        val progress = requireNotNull(
            dao.readBatchProgress(profileId, batchId)
        )
        check(progress.manifestHash == manifestHash) {
            "MANIFEST_CHANGED"
        }
        check(progress.batchState != "CANCELLED") {
            "BATCH_CANCELLED"
        }
        check(item.batchId == batchId)
        check(item.sequenceIndex >= 0)
        check(item.sequenceIndex <= progress.nextIndex) {
            "OUT_OF_ORDER_OR_MISSING_PRIOR_CHANGE"
        }

        val knownHash = dao.readAppliedHash(
            profileId, batchId, item.changeId
        )
        if (knownHash != null && knownHash != item.payloadHash) {
            error("SAME_CHANGE_ID_DIFFERENT_PAYLOAD")
        }

        var result = ApplyEffect.ALREADY_APPLIED_SAME_PAYLOAD
        if (knownHash == null) {
            check(item.sequenceIndex == progress.nextIndex) {
                "NEW_CHANGE_MUST_MATCH_NEXT_INDEX"
            }
            val insertedId = dao.insertAppliedIgnoreConflict(
                profileId, batchId, item
            )
            if (insertedId != -1L) {
                val current = dao.readScore(profileId, batchId)
                val updated = Math.addExact(
                    current, item.deltaPoints
                )
                check(
                    dao.setScore(profileId, batchId, updated) == 1
                )
                result = ApplyEffect.APPLIED_NEW
            } else {
                val hashAfterConflict = dao.readAppliedHash(
                    profileId, batchId, item.changeId
                )
                check(hashAfterConflict == item.payloadHash) {
                    "DUPLICATE_KEY_OR_INDEX_CONFLICT"
                }
            }
        }

        // Chỉ tăng cursor khi đúng index chờ tiếp theo.
        if (progress.nextIndex == item.sequenceIndex) {
            check(
                dao.advanceIfExpected(
                    profileId, batchId,
                    item.sequenceIndex, item.sequenceIndex + 1
                ) == 1
            )
        }
        result
    }
}
~~~

**Cảnh báo quan trọng:** ví dụ sử dụng hai lớp DAO/Database giả định chưa khai báo ở đây, nhằm làm nổi bật transaction. Điều kiện **new change phải đúng nextIndex**, còn record replay với cùng payload hash không được tăng score lần nữa. Trong sản phẩm cần triển khai DAO thật và kiểm concurrency/manifest đúng; **đây không phải đoạn code có thể copy nguyên để build**.

### 12.1. Kiểm tra thêm khi ledger và checkpoint bất nhất

Nếu checkpoint=2 nhưng C01 không có ledger, đây là trạng thái bị hỏng/cấu trúc cũ không đúng, **không được giả đây là replay vô hại**. Báo **NEEDS_REVIEW**, đối chiếu với nguồn và khôi phục từ snapshot có chứng cứ; đừng tự trừ checkpoint rồi cộng lại delta bất kỳ.

### 12.2. Transaction cần giữ đủ ngắn

**Không gọi HTTP, không đợi user và không sleep bên trong Room.withTransaction.** Chỉ validate, insert ledger, thay score và advance cursor trên local DB. Một transaction lâu giữ lock làm giảm hiệu năng/khả năng phản hồi UI; dữ liệu nguồn nên được tải/stage **trước** và commit từng record với logic đồng bộ.

### 12.3. SQL của score cần tránh overflow

Với delta từ nguồn không đáng tin, dùng **Math.addExact** trên Long và transaction rollback nếu overflow, không ép một tổng vượt giới hạn thành âm. Với phép trừ/bù trừ, áp contract tương tự cho số âm; không mặc định mỗi delta luôn dương trong dữ liệu sản xuất.

## 13. Không chèn bản ghi đã có vào score lần thứ hai

Với C02 có payload hash không đổi:

~~~text
Lần đầu:
  knownHash(C02) == null
  INSERT applied C02 -> success
  score 105 + 3 -> 108
  next 1 -> 2
  COMMIT

Replay C02 từ một lần chạy sau:
  knownHash(C02) == H-C02
  không INSERT mới, không tăng score
  next vẫn >= 2
  COMMIT/skip
~~~

Nếu thay C02 từ delta +3 sang +30 nhưng giữ **changeID=C02**, hash phải khác và repository từ chối. Việc dùng **INSERT OR REPLACE** không phù hợp cho ledger này: REPLACE có thể xóa hàng cũ rồi thêm hàng mới, che xung đột và phá bằng chứng đã áp dụng một lần.

### 13.1. Không coi cùng recordID là cùng change

Một báo cáo R02 có thể có **hai thay đổi hợp lệ ở hai thời điểm**, ví dụ **C02 v1 +3** rồi **C05 v2 -1**. Khử trùng theo **record_id=R02** sẽ bỏ nhầm thay đổi thứ hai. Cần identity **change_id + version/namespace** ổn định cho mỗi mutation, không phải khóa bản ghi đích.

### 13.2. Không tự tăng progress cho duplicate chưa xác minh

Khi checkpoint đã vượt 2 và C02 replay, có thể skip. Khi checkpoint vẫn là 1 nhưng C02 có ledger, đây có thể là trạng thái phục hồi từ hệ cũ không atomic; chỉ sửa checkpoint sau khi xác minh ledger, dữ liệu score và manifest có căn cứ. Với kiến trúc mới, việc mismatch đó phải được phát hiện trong consistency checker chứ không im lặng.

## 14. Bộ điều phối: dừng đúng tại ranh giới giữa record

Một runner thuần không biết WorkManager hay BGTaskScheduler. Nó nhận **danh sách chuẩn**, database store, cờ dừng và hook dùng **chỉ trong test**:

~~~kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

data class BatchRunOutcome(
    val appliedOrSkipped: Int,
    val completed: Boolean
)

class BatchApplyRunner(
    private val store: DurableChangeStore
) {
    suspend fun run(
        profileId: String,
        batchId: String,
        manifestHash: String,
        changes: List<ChangeRecord>,
        shouldStop: () -> Boolean,
        afterCommitForTest: suspend (String) -> Unit = {}
    ): BatchRunOutcome {
        val snap = store.load(profileId, batchId)
        check(snap.manifestHash == manifestHash)
        check(snap.nextIndex in 0..changes.size)
        var seen = 0

        for (index in snap.nextIndex until changes.size) {
            currentCoroutineContext().ensureActive()
            if (shouldStop()) {
                return BatchRunOutcome(seen, completed = false)
            }

            val item = changes[index]
            check(item.batchId == batchId)
            check(item.sequenceIndex == index)
            store.applyExactlyOnce(
                profileId, batchId, manifestHash, item
            )
            seen += 1

            // TEST HOOK. Đã ra ngoài transaction của record này.
            afterCommitForTest(item.changeId)
        }
        currentCoroutineContext().ensureActive()
        if (shouldStop()) {
            return BatchRunOutcome(seen, completed = false)
        }
        return BatchRunOutcome(
            seen,
            store.verifyAndMarkComplete(
                profileId, batchId, changes, manifestHash
            )
        )
    }
}
~~~

**Điểm chủ chốt:** runner kiểm cancellation **trước khi mở transaction kế tiếp**, không cần đoán thời điểm OS gửi callback. Hook sau commit chỉ được dùng để **dừng/gây lỗi kiểm thử tại biên C02/C03**, không tự lưu checkpoint lần nữa hay đưa code có tác dụng phụ vào production.

### 14.1. Dừng cooperative không chứng minh worker ngừng tức thì

Stop signal có thể đến trong lúc transaction C02 đã bắt đầu. Khi đó transaction phải **commit nguyên tử hoặc rollback**; nếu đã commit, nextIndex=2. Không cần cố rollback một transaction đã commit hoặc trừ delta để hoàn tác theo trạng thái stop. Nếu nghiệp vụ yêu cầu rollback cả batch, cần kiến trúc **batch transaction/compensating actions** khác, không phải partial processing của bài.

### 14.2. Verify completion phải truy nguyên đủ bốn ID

Hàm verifyAndMarkComplete không được chỉ kiểm **next_index == 4**. Nó phải đối chiếu manifest hash, **đúng C01,C02,C03,C04**, mỗi payload hash đúng, count 4 và owner/profile hợp lệ; sau đó mới commit **COMPLETED**. Nếu điểm số 117 nhưng ledger chỉ có 3 ID do dữ liệu hỏng, không báo thành công.

## 15. Android: WorkManager có thể dừng Worker vì nhiều lý do

Android WorkManager có thể dừng công việc khi:

- User/app gọi **cancelWorkById/cancelUniqueWork**.
- Unique work bị thay theo **ExistingWorkPolicy.REPLACE**.
- Constraints không còn hợp lệ, ví dụ mất mạng.
- OS yêu cầu dừng hoặc job vượt ngân sách thời gian thực thi.
- Process bị hệ thống kết thúc đột ngột.

Đối với **CoroutineWorker**, kiểm **isStopped** và coroutine cancellation tại ranh giới an toàn giữa records. Theo [tài liệu Android về quản lý WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work), sau khi Worker nhận tín hiệu stop, **WorkManager bỏ qua Result worker trả về**; không được đặt tính đúng của dữ liệu lên một câu **return Result.retry()** sau stop.

### 15.1. Hành vi của Android Worker

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

// Repository/manifest được cung cấp qua WorkerFactory/DI.
interface BatchJobDependencies {
    suspend fun loadManifest(batchId: String): List<ChangeRecord>
    suspend fun manifestHash(batchId: String): String
    fun runner(): BatchApplyRunner
    suspend fun isEligibleForResume(
        profileId: String, batchId: String
    ): Boolean
}

class ResumeBatchWorker(
    context: Context,
    params: WorkerParameters,
    private val jobs: BatchJobDependencies
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val profile = inputData.getString("profile_id")
            ?: return Result.failure()
        val batch = inputData.getString("batch_id")
            ?: return Result.failure()

        return try {
            if (!jobs.isEligibleForResume(profile, batch)) {
                return Result.failure()
            }
            val manifest = jobs.loadManifest(batch)
            val hash = jobs.manifestHash(batch)
            val outcome = jobs.runner().run(
                profileId = profile,
                batchId = batch,
                manifestHash = hash,
                changes = manifest,
                shouldStop = { isStopped }
            )
            if (outcome.completed) {
                Result.success()
            } else {
                // Nếu chưa bị WorkManager stop mà vẫn chưa hoàn tất,
                // cần một bước retry/reschedule theo policy.
                Result.retry()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            Result.retry()
        } catch (_: IllegalStateException) {
            Result.failure()
        }
    }
}
~~~

**Snippet minh họa đường điều phối**, chưa là Worker chạy được ngay: constructor có dependencies cần **WorkerFactory/Hilt** phù hợp; app phải kiểm account/session hiện hành tại commit trong repository và phân loại lỗi cụ thể thay vì gom mọi IllegalStateException thành lỗi vĩnh viễn. Với retry production phải có **backoff, quota và retry budget**, không retry IOException vô hạn.

### 15.2. Không gọi onStopped để commit một bản ghi còn dang dở

Việc override **onStopped** có thể dùng để giải phóng resource nhanh, nhưng nó **không phải** nơi cố ghi xong hàng loạt bản ghi hoặc mở transaction mới. Nếu C02 đã commit cùng ledger/checkpoint, dữ liệu an toàn; nếu chưa, transaction rollback. Cơ chế phục hồi dựa trên DB, không trông đợi callback stop sẽ luôn chạy trước khi process bị kill.

### 15.3. WorkManager result không phải cờ nghiệp vụ

**Result.success()** là trạng thái thực thi của lần Worker theo hợp đồng WorkManager. Trong khi đó batch **COMPLETED** phải được ghi vào database sau khi xác minh cả manifest. Một process có thể chết sau DB COMMIT but trước khi WorkManager lưu trạng thái result; lần sau đọc DB thấy batch đã hoàn tất và trả success theo guard **idempotent**, không chạy lại mutation.

### 15.4. OS stop khác yêu cầu User Cancel

Nếu user chọn **Tạm dừng**, repository ghi trạng thái **PAUSED_BY_USER** và điều phối không tự retry ngay khi WorkManager bị cancel. Nếu OS chỉ preempt, batch vẫn **ELIGIBLE_TO_RESUME** và WorkManager hoặc app có thể điều phối lại theo policy. Không dùng cùng một nhánh retry vô hạn cho cả hai hành động.

## 16. Android: enqueue theo batch, không theo từng record

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun scheduleBatch(
    workManager: WorkManager,
    profileId: String,
    batchId: String
) {
    val request = OneTimeWorkRequestBuilder<ResumeBatchWorker>()
        .setInputData(
            workDataOf(
                "profile_id" to profileId,
                "batch_id" to batchId
            )
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30L, TimeUnit.SECONDS
        )
        .build()

    workManager.enqueueUniqueWork(
        "apply-$profileId-$batchId",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

**Unique Work giúp giảm việc enqueue trùng cùng một batch đang pending/running**, nhưng không thay ledger và transaction vì WorkManager có thể thực thi lại. Khi muốn Resume sau một work đã ở trạng thái **CANCELLED/FAILED**, app cần kiểm trạng thái batch và **enqueue request mới với chính sách rõ**; KEEP không tự biến một work đã cancel thành tiếp tục.

### 16.1. Trigger nhiều lần không được tạo nhiều hiệu ứng

Một tín hiệu network trở lại, user mở app và một notification cùng gọi scheduleBatch có thể tạo nhiều đường đồng bộ. Với một unique work, thường chỉ còn một chain đang active; nếu vẫn có hai runner chạy vì race/process/multi-device, DB uniqueness, transaction, lease hoặc server idempotency phải tiếp tục bảo vệ thay đổi.

### 16.2. Không schedule mỗi record nếu không cần

Nếu bốn change thuộc cùng manifest có thứ tự, một worker đọc/commit từng change làm đơn giản recovery. Bốn work độc lập dễ chạy khác thứ tự khi constraints/quotas khác nhau. Chỉ tách nếu domain chứng minh các change độc lập, có concurrency policy và dependency rõ.

## 17. Fake repository giữ trạng thái qua hai đối tượng runner

Để test logic nhanh, tạo một fake có **Mutex bảo vệ atomic update**, ledger, score và checkpoint. Fake này lưu trạng thái trong RAM **có chủ ý**, để hai runner cùng nhìn một kho giả lập tồn tại qua lần chạy logic; nó **không thay thế test cơ sở dữ liệu file thật sau process death**.

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class FakeDurableChangeStore(
    private val expectedProfile: String = "USER-A",
    private val expectedBatch: String = "BATCH-42",
    private val expectedManifestHash: String = "H-BATCH-42"
) : DurableChangeStore {
    private val mutex = Mutex()
    private val applied = mutableMapOf<String, String>()
    private var total = 100L
    private var next = 0
    private var state = "PENDING"

    private fun validateOwner(profileId: String, batchId: String) {
        check(profileId == expectedProfile)
        check(batchId == expectedBatch)
    }

    override suspend fun load(
        profileId: String,
        batchId: String
    ): BatchSnapshot = mutex.withLock {
        validateOwner(profileId, batchId)
        BatchSnapshot(
            profileId, batchId, expectedManifestHash,
            next, total, state
        )
    }

    override suspend fun applyExactlyOnce(
        profileId: String,
        batchId: String,
        expectedManifestHash: String,
        change: ChangeRecord
    ): ApplyEffect = mutex.withLock {
        validateOwner(profileId, batchId)
        check(expectedManifestHash == this.expectedManifestHash)
        check(change.batchId == batchId)
        val known = applied[change.changeId]
        when {
            known != null -> {
                check(known == change.payloadHash) {
                    "PAYLOAD_CONFLICT"
                }
                ApplyEffect.ALREADY_APPLIED_SAME_PAYLOAD
            }
            else -> {
                check(state != "CANCELLED" && state != "COMPLETED") {
                    "CANNOT_APPLY_NEW_CHANGE_TO_CLOSED_BATCH"
                }
                check(change.sequenceIndex == next) {
                    "OUT_OF_ORDER"
                }
                val updated = Math.addExact(total, change.deltaPoints)
                // Tất cả state thay đổi dưới cùng mutex ở fake.
                total = updated
                applied[change.changeId] = change.payloadHash
                next += 1
                state = "RUNNING"
                ApplyEffect.APPLIED_NEW
            }
        }
    }

    override suspend fun verifyAndMarkComplete(
        profileId: String,
        batchId: String,
        manifest: List<ChangeRecord>,
        manifestHash: String
    ): Boolean = mutex.withLock {
        validateOwner(profileId, batchId)
        check(manifestHash == expectedManifestHash)
        val expected = manifest.associate {
            it.changeId to it.payloadHash
        }
        val canonicalIds = listOf("C01", "C02", "C03", "C04")
        val correctOrder = manifest.size == canonicalIds.size &&
            manifest.indices.all { index ->
                manifest[index].changeId == canonicalIds[index] &&
                manifest[index].sequenceIndex == index
            }
        val valid = next == manifest.size &&
            correctOrder &&
            applied == expected &&
            applied.size == manifest.size
        if (valid) state = "COMPLETED"
        valid
    }
}
~~~

**Giới hạn của fake:** Mutex bảo vệ state trong một process, **không tạo transaction ACID trên ổ đĩa** và không mô phỏng power loss. Test persistence thật ở mục 22 phải dùng Room/SQLite file-backed, đóng database, khởi tạo lại đối tượng và đối chiếu state. Không gọi kết quả fake này là “đã chứng minh crash-safe storage”.

## 18. Kotlin/JUnit: dựng đúng fixture và dừng sau C02

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

fun fieldNotesFixture(): List<ChangeRecord> = listOf(
    ChangeRecord("BATCH-42", "C01", "R01", 0, 5, "H-C01"),
    ChangeRecord("BATCH-42", "C02", "R02", 1, 3, "H-C02"),
    ChangeRecord("BATCH-42", "C03", "R03", 2, 7, "H-C03"),
    ChangeRecord("BATCH-42", "C04", "R04", 3, 2, "H-C04")
)

class BatchBoundaryTest {
    @Test
    fun stopAfterC02ThenResumeWithoutDuplicates() = runTest {
        val sharedStore = FakeDurableChangeStore()
        val manifest = fieldNotesFixture()
        var stopRequested = false

        val attempt1 = BatchApplyRunner(sharedStore).run(
            profileId = "USER-A",
            batchId = "BATCH-42",
            manifestHash = "H-BATCH-42",
            changes = manifest,
            shouldStop = { stopRequested },
            afterCommitForTest = { committedId ->
                if (committedId == "C02") stopRequested = true
            }
        )

        assertFalse(attempt1.completed)
        val afterStop = sharedStore.load("USER-A", "BATCH-42")
        assertEquals(2, afterStop.nextIndex)
        assertEquals(108L, afterStop.totalPoints)
        assertEquals(2, attempt1.appliedOrSkipped)

        // Tạo runner MỚI để mô phỏng attempt kế tiếp.
        stopRequested = false
        val attempt2 = BatchApplyRunner(sharedStore).run(
            profileId = "USER-A",
            batchId = "BATCH-42",
            manifestHash = "H-BATCH-42",
            changes = manifest,
            shouldStop = { stopRequested }
        )

        val final = sharedStore.load("USER-A", "BATCH-42")
        assertTrue(attempt2.completed)
        assertEquals(2, attempt2.appliedOrSkipped)
        assertEquals(4, final.nextIndex)
        assertEquals(117L, final.totalPoints)
        assertEquals("COMPLETED", final.batchState)
    }
}
~~~

**Điểm cần thấy ở test:** stop được kích hoạt **ngay sau khi C02 đã ra khỏi transaction**. Runner kiểm stop khi chuẩn bị C03, vì vậy C03 không bắt đầu ở lần 1. Runner 2 đọc nextIndex=2 từ **cùng store fake** và xử lý nốt C03/C04. Không dùng Thread.sleep hay delay để “hy vọng” OS dừng ở đúng chỗ.

### 18.1. Chạy lại lần thứ ba

Khi một runner mới đọc snapshot **COMPLETED, nextIndex=4**, nó không còn bản ghi nào phải áp dụng. verifyAndMarkComplete có thể kiểm lại và return completed; score vẫn **117**, ledger vẫn 4. Cần test thêm path **replay từ đầu** ở mục 19 để bảo vệ khi checkpoint cố ý bị bỏ qua.

### 18.2. Nên assert ledger chứ không chỉ score

Hai sai lầm có thể tình cờ tạo cùng tổng số: cộng trùng C01 rồi bỏ C04, hoặc sửa delta sai nhưng được bù bởi record khác. Bên cạnh total=117, kiểm **đúng bốn change IDs với đúng hash, sequence và profile**; tổng đúng một mình chưa chứng minh dữ liệu đúng.

## 19. Negative tests: buộc thuật toán sai phải thất bại

### 19.1. Replay cả lô nhưng không được double-apply

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class BatchReplayTest {
    @Test
    fun replayEveryRecordWithoutCursorStillKeepsOneEffect() =
        runTest {
            val db = FakeDurableChangeStore()
            val manifest = fieldNotesFixture()
            for (item in manifest) {
                db.applyExactlyOnce(
                    "USER-A", "BATCH-42", "H-BATCH-42", item
                )
            }
            // Không cần Runner: cố ý replay cả 4 từ đầu.
            for (item in manifest) {
                assertEquals(
                    ApplyEffect.ALREADY_APPLIED_SAME_PAYLOAD,
                    db.applyExactlyOnce(
                        "USER-A", "BATCH-42", "H-BATCH-42", item
                    )
                )
            }
            assertEquals(
                117L,
                db.load("USER-A", "BATCH-42").totalPoints
            )
        }
}
~~~

Nếu implementation bỏ qua ledgers và cộng delta mỗi lần, test sẽ thấy **134** sau hai lượt áp đủ bốn change: lần 1 từ 100 lên 117, lần 2 tăng thêm 17 lên 134. Nếu chỉ chạy C01/C02 lần đầu rồi replay cả bốn, lỗi riêng ở mục 2 là **125**.

### 19.2. Payload conflict phải báo lỗi

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Test

class BatchConflictTest {
    @Test
    fun sameIDWithChangedPayloadIsNotSilentlySkipped() =
        runTest {
            val db = FakeDurableChangeStore()
            val original = fieldNotesFixture()[0]
            db.applyExactlyOnce(
                "USER-A", "BATCH-42", "H-BATCH-42", original
            )

            val changed = original.copy(
                deltaPoints = 500L,
                payloadHash = "H-C01-CHANGED"
            )
            try {
                db.applyExactlyOnce(
                    "USER-A", "BATCH-42", "H-BATCH-42", changed
                )
                fail("Expected payload conflict")
            } catch (_: IllegalStateException) {
                // Đúng: fake đã phát hiện hash khác cùng change ID.
            }
            assertEquals(
                105L,
                db.load("USER-A", "BATCH-42").totalPoints
            )
        }
}
~~~

**Lưu ý về exception test:** một số implementation production có thể ném domain exception **PayloadConflict** thay IllegalStateException; test nên kiểm **mã lỗi và không có side effect**, không khóa chặt một chi tiết của fake.

### 19.3. Thử bỏ anti-duplicate để kiểm độ nhạy của test

Tạm thời viết phiên bản sai **increment score bất kể ledger đã có**. Test replay phải trượt, score tăng thành 134 hoặc 125 theo input. Sau đó khôi phục logic chính xác và xác nhận test xanh. Đây là **negative control**: test thực sự phát hiện double-apply, không chỉ kiểm worker không crash.

## 20. Simulate crash sau COMMIT khác với graceful Stop

Thử **C02 COMMIT hoàn chỉnh, sau đó ném lỗi giả lập** ngay trong hook afterCommitForTest:

~~~text
Runner 1:
    apply(C01) -> COMMIT
    apply(C02) -> COMMIT
    afterCommit(C02) -> throw SimulatedProcessDeath

Runner 2 (đối tượng mới, cùng durable store):
    read next_index=2
    apply(C03) -> COMMIT
    apply(C04) -> COMMIT
    verify COMPLETED

Assertions:
    before second run: score=108, next=2, ledger=C01,C02
    after second run: score=117, next=4, ledger=4 unique
~~~

Một exception ở hook chỉ là **fault injection cho logic**. Để chứng minh dữ liệu thực sự còn sau process death, cần **restart app/process hoặc tái mở DB file trên ổ đĩa**. Dù cả hai test đều có thể cho score=117, chúng chứng minh các tầng khác nhau.

### 20.1. Crash sau COMMIT nhưng trước khi trả Result

Nếu DB đã ghi **batchState=COMPLETED** rồi process chết trước khi WorkManager nhận Result.success, lần tiếp theo phải thấy COMPLETED và **không** chạy lại bốn delta. Đây cũng là idempotency, nhưng nằm ở ranh giới **scheduler result ↔ business transaction**, không phải ranh giới C02/C03.

### 20.2. Không viết dữ liệu chỉ trong finally

Trong một process kill đột ngột, finally có thể không chạy. Những cập nhật phải bền vững như ledger/cursor không được bị trì hoãn tới finally hoặc onDestroy. **COMMIT transaction ngay sau record** là bằng chứng có thể phục hồi.

## 21. iOS: BGProcessingTask expiration và tiếp tục từ dữ liệu bền vững

**BGProcessingTask** được iOS điều phối khi điều kiện phù hợp để xử lý dữ liệu/bảo trì trong background. OS có thể cắt task; app cần một **expirationHandler** để yêu cầu dừng nhanh, và cuối quá trình phải gọi **setTaskCompleted(success:)**. Theo [Apple BGTask expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler), expiration có thể đến trước khi hết khoảng thời gian dự tính; handler nên hủy công việc và cleanup ngắn, không cố áp thêm records mới.

### 21.1. Vùng trách nhiệm của BGTask handler

~~~text
Handler nhận BGProcessingTask
  1. Khôi phục batchID/owner và manifest từ local store
  2. Đăng ký expiration handler để hủy cooperative task
  3. Chạy domain runner từ persisted next_index
  4. Sau mỗi record: local transaction commit effect+ledger+cursor
  5. Khi đủ cả manifest: DB mark COMPLETED
  6. Gọi setTaskCompleted(success:) đúng một lần
Khi expiration:
  - gửi cancellation signal
  - không bắt đầu record mới
  - DB tự rollback transaction chưa hoàn thành
  - task completion báo false nếu chưa đủ record
  - không tự tin hệ thống sẽ schedule lại ngay
~~~

### 21.2. Swift coordinator minh họa ownership

~~~swift
import BackgroundTasks
import Foundation

@MainActor
final class BatchBackgroundController {
    private var currentOperation: Task<Void, Never>?

    func execute(
        systemTask: BGProcessingTask,
        perform: @escaping () async throws -> Bool
    ) {
        let operation = Task { @MainActor in
            do {
                let verifiedComplete = try await perform()
                systemTask.setTaskCompleted(
                    success: verifiedComplete && !Task.isCancelled
                )
            } catch {
                systemTask.setTaskCompleted(success: false)
            }
        }
        currentOperation = operation
        systemTask.expirationHandler = { [weak self] in
            Task { @MainActor [weak self] in
                self?.currentOperation?.cancel()
            }
        }
    }
}
~~~

**Chỉ minh họa cấu trúc:** ứng dụng thật cần đăng ký BGTaskScheduler handler tại app startup, cấu hình **BGTaskSchedulerPermittedIdentifiers**, Background Modes **processing**, owner/manifest injection và đảm bảo lifetime của controller. Cần có **completion-once guard** nếu nhiều đường success/expiry/cancel được kết nối khác nhau; ví dụ trên chỉ báo completion từ một operation closure, expiration chỉ gửi cancel. Nếu process bị kill trước khi callback hoàn tất, local transaction đã commit vẫn là nguồn phục hồi; **setTaskCompleted không phải điểm commit nghiệp vụ**.

### 21.3. Nguồn dữ liệu không thể chỉ là Swift array ở RAM

Trong unit test có thể giữ bốn change trong mảng. Trên iOS production, quá trình được OS kích hoạt lại phải **khôi phục manifest từ storage** bằng batch ID ổn định. Nếu danh sách không tồn tại sau khi app suspend/terminate thì một coordinator mới không biết C03/C04; callback expiration không thể sửa thiếu thiết kế này.

### 21.4. BGTaskScheduler không tự hứa chạy lần tiếp

Sau expiration, cần có chính sách submit request mới khi phù hợp, giữ batch INTERRUPTED/PENDING và hỗ trợ người dùng chủ động tiếp tục khi app foreground. **earliestBeginDate là mốc sớm nhất có thể xem xét**, không cam kết OS chạy ngay. Không để UI hiển thị tiến độ 4/4 khi DB chỉ có 2/4.

## 22. iOS: kiểm thử runner thuần với actor và stop gate

Một **actor fake** giúp kiểm tính bất biến trong test Swift. Giống fake Kotlin, đây là kiểm thử logic **cùng một store in-memory**, không tự chứng minh disk transaction.

~~~swift
import Foundation

struct IOSChange: Sendable {
    let id: String
    let sequence: Int
    let delta: Int64
    let payloadHash: String
}

struct IOSBatchSnapshot: Sendable {
    let score: Int64
    let nextIndex: Int
    let appliedCount: Int
}

actor IOSFakeChangeStore {
    private var score: Int64 = 100
    private var next: Int = 0
    private var ledger: [String: String] = [:]

    func snapshot() -> IOSBatchSnapshot {
        IOSBatchSnapshot(
            score: score,
            nextIndex: next,
            appliedCount: ledger.count
        )
    }

    func apply(_ change: IOSChange) throws {
        if let hash = ledger[change.id] {
            guard hash == change.payloadHash else {
                throw BatchError.payloadConflict
            }
            return
        }
        guard change.sequence == next else {
            throw BatchError.outOfOrder
        }
        let (updated, overflow) = score.addingReportingOverflow(
            change.delta
        )
        guard !overflow else { throw BatchError.overflow }
        score = updated
        ledger[change.id] = change.payloadHash
        next += 1
    }
}

enum BatchError: Error {
    case payloadConflict, outOfOrder, overflow
}

actor IOSStopGate {
    private var stopFlag = false
    func requestStop() { stopFlag = true }
    func clear() { stopFlag = false }
    func isStopped() -> Bool { stopFlag }
}
~~~

### 22.1. Swift runner tách khỏi Core Location và BGTask

~~~swift
struct IOSBatchRunner {
    let store: IOSFakeChangeStore

    func run(
        changes: [IOSChange],
        gate: IOSStopGate,
        afterCommit: @Sendable (String) async -> Void = { _ in }
    ) async throws -> Bool {
        let state = await store.snapshot()
        guard state.nextIndex >= 0,
              state.nextIndex <= changes.count else {
            throw BatchError.outOfOrder
        }
        for index in state.nextIndex..<changes.count {
            try Task.checkCancellation()
            if await gate.isStopped() { return false }

            let item = changes[index]
            guard item.sequence == index else {
                throw BatchError.outOfOrder
            }
            try await store.apply(item)
            await afterCommit(item.id)
        }
        try Task.checkCancellation()
        if await gate.isStopped() { return false }
        let finished = await store.snapshot()
        return finished.nextIndex == changes.count &&
               finished.appliedCount == changes.count
    }
}
~~~

**Runner Swift này là fake/domain example**: muốn đạt production parity với Kotlin cần thêm owner/profile/manifest hash và kiểm payload IDs đầy đủ trước khi báo completed. Việc dừng cooperative diễn ra **trước mỗi lần apply**, và Swift actor đảm bảo phép thay đổi fake không bị interleave trong cùng actor. Actor **không thay SQLite/Core Data transaction qua process death**.

### 22.2. XCTest dừng sau thay đổi thứ hai

~~~swift
import XCTest

final class IOSBatchBoundaryTests: XCTestCase {
    func testResumeAfterSecondRecord() async throws {
        let store = IOSFakeChangeStore()
        let gate = IOSStopGate()
        let changes = [
            IOSChange(id: "C01", sequence: 0, delta: 5,
                      payloadHash: "H-C01"),
            IOSChange(id: "C02", sequence: 1, delta: 3,
                      payloadHash: "H-C02"),
            IOSChange(id: "C03", sequence: 2, delta: 7,
                      payloadHash: "H-C03"),
            IOSChange(id: "C04", sequence: 3, delta: 2,
                      payloadHash: "H-C04")
        ]

        let first = try await IOSBatchRunner(store: store).run(
            changes: changes,
            gate: gate,
            afterCommit: { id in
                if id == "C02" { await gate.requestStop() }
            }
        )
        XCTAssertFalse(first)
        let stopped = await store.snapshot()
        XCTAssertEqual(stopped.score, 108)
        XCTAssertEqual(stopped.nextIndex, 2)
        XCTAssertEqual(stopped.appliedCount, 2)

        await gate.clear()
        let second = try await IOSBatchRunner(store: store).run(
            changes: changes, gate: gate
        )
        XCTAssertTrue(second)
        let finished = await store.snapshot()
        XCTAssertEqual(finished.score, 117)
        XCTAssertEqual(finished.nextIndex, 4)
        XCTAssertEqual(finished.appliedCount, 4)
    }
}
~~~

**Tính xác định:** test không cần cho iOS thật chạy nền hoặc dùng sleep. Nó tạo đúng state sau commit C02, lập một runner thứ hai, tiếp tục C03/C04 và xác minh không double-apply. Cần test persistence thực bằng store file-backed riêng; test này không được diễn giải là “iOS luôn relaunch BGTask sau expiration”.

## 23. Kiểm transaction thực sự bằng database file-backed

Một integration test có giá trị hơn fake ở ranh giới process/persistence:

| Giai đoạn | Hành động kiểm thử | Chứng cứ cần lưu |
|---|---|---|
| **1** | Tạo **database file thật** cho USER-A/BATCH-42, score=100 | file tồn tại, manifest bền vững |
| **2** | Chạy transaction C01 và C02 | score 108, ledger 2, next_index 2 |
| **3** | **Đóng database**, bỏ repository/runner hiện tại | Không còn object cũ được dùng |
| **4** | **Mở lại cùng database file**, tạo runner mới | Đọc được next_index 2 và đúng ledger |
| **5** | Chạy tiếp C03/C04 | score 117, ledger 4, next_index 4 |
| **6** | Đóng/mở lại lần nữa | vẫn 117, không tăng ledger |
| **7** | Cho worker chủ động quét lại C01–C04 | không tăng score, không thêm ledger |

### 23.1. Không dùng in-memory database để chứng minh crash recovery

Room.inMemoryDatabaseBuilder hoặc SQLite in-memory **mất dữ liệu khi đóng**. Nó rất hữu ích cho DAO logic và transaction tests, nhưng test process restart phải dùng **file-backed database có tên kiểm thử cố định** trong một môi trường đã cô lập; mỗi test chuẩn bị/cleanup dữ liệu riêng, không dùng file chứa dữ liệu người dùng thật.

### 23.2. Fault injection trong transaction

Đặt hook ở lớp persistence để **ném exception sau INSERT ledger C02 nhưng trước UPDATE score hoặc checkpoint**. Kiểm Room.withTransaction rollback; sau khi mở lại phải là **score 105, ledger C01, next_index 1**, không phải 108. Tiếp tục C02–C04 đưa về 117.

### 23.3. Test process kill thực

Khi thiết bị/OS cho phép, tạo test app dùng instrumentation/orchestrator hoặc process test riêng, đợi tín hiệu COMMIT C02, **kill process được kiểm soát**, sau đó khởi động lại và đọc file database. Không dùng Force Stop để thay thế cho mọi loại OS kill, vì force-stop có semantics scheduling khác nhau trên Android/iOS.

### 23.4. WAL và sync thiết bị

SQLite có cơ chế journal/WAL và transaction để bảo đảm tính nguyên tử theo contract cấu hình storage; không tự tạo cơ chế ghi hai file “checkpoint.json” và “score.json” rồi hy vọng chúng cùng tồn tại sau mất điện. Cần kiểm cấu hình database và backup/restore/migration, nhất là nếu dữ liệu nằm trên thiết bị mã hóa hoặc storage hạn chế.

## 24. Khi hiệu ứng ở máy chủ: local transaction không đủ để bảo đảm exactly once

Bốn thay đổi ở fixture chính được áp dụng **vào tổng điểm local trong SQLite**. Xét **biến thể độc lập**: mỗi change được gửi đến một server để cập nhật tổng điểm remote. Không được giả một transaction Room có thể COMMIT đồng thời dữ liệu local và dữ liệu server.

### 24.1. Tình huống mất ACK sau C02

~~~text
CLIENT                          SERVER
  |                               |
  |-- apply C02, key K-C02 ------->|
  |                               | TX: insert receipt + add +3
  |                               | COMMIT: total 108
  |<------- ACK C02 --------------| (response bị mất)
  X  process bị kill

Client có thể vẫn lưu checkpoint=1
Lần sau gửi lại C02 với CÙNG K-C02 + CÙNG payload
Server thấy receipt, không cộng lại +3
Server trả receipt cũ
Client transaction: ledger C02 + local acknowledgement + next_index=2
~~~

Nếu server không có dedupe, cùng C02 có thể **bị cộng hai lần**. Một WorkManager unique name, một coroutine scope hoặc một client-side mutex không thể loại rủi ro đó. Đây là nguyên lý **at-least-once delivery nhưng exactly-once effect do server hỗ trợ bằng idempotency**.

### 24.2. Sơ đồ hai transaction tách biệt

~~~mermaid
sequenceDiagram
    participant App as Mobile client
    participant DB as Client DB
    participant API as Server API
    participant SDB as Server DB
    App->>DB: Read C02 pending
    App->>API: POST C02 / key K-C02
    API->>SDB: Atomic receipt insert + delta +3
    SDB-->>API: COMMIT
    API--xApp: ACK lost
    Note over App: Process terminated; local checkpoint remains 1
    App->>DB: Restart read C02 pending
    App->>API: Retry same C02 / K-C02
    API->>SDB: Find matching receipt, no new delta
    SDB-->>API: Existing operation result
    API-->>App: ACK replay
    App->>DB: Transaction ledger C02 + next=2
~~~

### 24.3. Idempotency key phải có định danh và version

Một khóa hợp lý là **namespace + profile_id + batch_id + change_id + payload_version**, hoặc một UUID operation được tạo một lần và lưu bền từ đầu. Không tạo UUID mới trong mỗi retry; như vậy server sẽ thấy hai operation khác nhau. Không tái sử dụng một key cho payload khác mà không báo lỗi.

### 24.4. Khi server chưa hỗ trợ idempotency

Có thể thiết kế **PUT idempotent theo resource/version**, API kiểm **If-Match/ETag/version**, hoặc endpoint **GET operation status** để reconciliation. Nếu không có hợp đồng này, không được hứa đúng một hiệu ứng trong điều kiện ACK lost. Với thanh toán hay tạo đơn hàng, đây là yêu cầu nghiêm trọng phải giải quyết phía backend chứ không che ở UI.

### 24.5. Không cộng lẫn local score và remote score

Trong fixture chính, **score_total=117 của local database** là kết quả bài toán transaction SQLite. Trong biến thể server, score là state của server; local ledger có thể biểu diễn receipt/đã được xác nhận. Hai biến thể **không phải hai delta cần cộng** vào cùng tổng 117.

## 25. Concurrency: hai lần chạy trùng nhau vẫn phải an toàn

Một worker mới có thể khởi chạy trong lúc callback của worker cũ chưa hoàn tất hoặc một màn hình foreground đồng thời yêu cầu resume. Unique Work giảm khả năng queue trùng nhưng không phải khóa tuyệt đối cho mọi process/thread/thiết bị.

| Cạnh tranh | Rủi ro | Hàng rào bảo vệ |
|---|---|---|
| Hai worker cùng đọc next=1 | Cả hai tưởng mình phải áp C02 | Transaction/unique ledger, chỉ một insert mới tăng score. |
| Worker A áp C02, B đọc sau | B thấy checkpoint đã thành 2 | B bỏ C02, tiếp C03 theo policy hoặc không lấy lease. |
| Hai worker cố mark COMPLETED | Event completed phát hai lần | Transaction conditional update, unique completion event hoặc state guard. |
| Foreground sync và WorkManager cùng chạy | Cùng report được upload hai lần | Server idempotency + local claim/lease. |
| User logout giữa hai transaction | Change tiếp theo ghi sang profile mới | Gắn owner vào job, guard trước commit. |

### 25.1. SQLite transactions và unique constraint là nền tảng

Một local DB writer được transaction serialize, kết hợp **PRIMARY KEY(profile,batch,change_id)** và kiểm row insert result, sẽ ngăn hai effects được apply đồng thời cho cùng ID. Nếu chạy song song qua database khác nhau hoặc nhiều thiết bị, cần server coordination/duplicate handling; client SQLite không thể khóa server toàn cục.

### 25.2. Lease là tối ưu hóa, không thay idempotency

Có thể thêm **lease_owner, lease_expires_at** và yêu cầu mỗi worker claim batch trước khi làm, giúp giảm tranh chấp. Tuy nhiên, khi worker chết, lease phải có expiry/recovery; một lease tồn tại mãi sẽ làm job không bao giờ resume. **Ngay cả có lease vẫn phải có unique ledger**, vì lease có thể hết hạn khi worker cũ đang chậm và hai worker cùng chạy.

### 25.3. Không dùng biến global currentAccount để áp dụng change

Nếu job được tạo cho USER-A, mọi DAO operation nhận **profileId=USER-A** từ job snapshot. Không đọc một biến mutable **currentAccount=USER-B** khi callback C03 tới rồi ghi vào database B. Khi logout A, xét retention/permission/cancel policy rõ; không tiếp tục truy cập data A nếu không còn được phép.

## 26. Khi user hủy sau C02: rollback hay giữ kết quả?

**Stop** không tự có nghĩa **Undo**. Trong fixture, C01 và C02 đã commit, tổng đã là 108; khi user bấm Hủy, ứng dụng phải có chính sách:

| Ý định | Điều kiện | Hành vi |
|---|---|---|
| **Tạm dừng** | User muốn tiếp tục sau | Giữ score=108, checkpoint=2; state PAUSED_BY_USER, không auto resume. |
| **Ngừng tự động** | User không muốn worker tiếp tục | Giữ dữ liệu đã xác nhận theo policy; không schedule C03/C04. |
| **Hủy cả batch theo nghiệp vụ** | Product yêu cầu không giữ hiệu ứng nửa lô | Cần transaction bao cả batch từ đầu hoặc **compensating changes** có ID mới, kiểm concurrency. |
| **OS interruption** | OS dừng vì quota/constraints | Giữ score=108 và cho phép retry khi đủ điều kiện. |
| **Logout/xóa dữ liệu** | User rút quyền hoặc yêu cầu xóa | Theo data retention/security policy, không tự suy chỉ là pause. |

### 26.1. Không trừ lại 8 điểm khi thấy Cancel mà không kiểm gì

Nếu sau C02 có thay đổi hợp lệ khác, việc trừ đi **5+3** tùy tiện có thể phá dữ liệu. Một compensation phải là nghiệp vụ riêng có identity và version, cũng được áp **idempotently**. Trong bài, chọn **PAUSED_BY_USER và giữ score đã commit** để tách bài toán tiếp tục đúng khỏi bài toán hoàn tác.

### 26.2. Một stop callback đến muộn không được hủy phiên mới

Nếu lần 1 dừng ở C02, lần 2 đã bắt đầu xử lý C03, callback stop của attempt cũ tới muộn **không được đặt trạng thái batch thành CANCELLED** mà không kiểm attempt/session generation. Guard **batchID + attemptID + owner** tại điểm ghi trạng thái, không chỉ guard data changes.

## 27. Lỗi nào phải retry, lỗi nào cần xem lại?

| Nguyên nhân | State | Hành động |
|---|---|---|
| OS preempt worker sau C02 | INTERRUPTED | Chờ scheduler và resume từ persisted checkpoint. |
| User chọn Pause | PAUSED_BY_USER | Chờ user chọn Resume. |
| SQLite busy tạm thời | RETRY_WAIT nếu policy cho phép | Backoff, không đập database liên tục. |
| Manifest hash đổi giữa hai attempts | NEEDS_REVIEW | Không lấy next_index cũ áp lên manifest mới. |
| Same change ID nhưng payload khác | NEEDS_REVIEW/PAYLOAD_CONFLICT | Đối soát/version, không cộng đôi. |
| Sequence bị thiếu hoặc trùng | FAILED_PERMANENT/NEEDS_REVIEW | Sửa đầu vào/contract. |
| Score cộng vượt Long | FAILED_PERMANENT/INVALID_DATA | Rollback transaction, không wrap số. |
| User logout hoặc không còn quyền | NEEDS_AUTH/CANCELLED theo policy | Không ghi dữ liệu sai owner. |
| Server 429/5xx trong biến thể remote | RETRY_WAIT | Backoff và same idempotency key. |
| Server 400 validation | FAILED_PERMANENT | Không retry vô hạn. |
| Server ACK lost | PENDING_CONFIRMATION | Query receipt/retry với cùng key. |

### 27.1. Retry không chứng minh sẽ được OS chạy đúng giờ

WorkManager và BGTaskScheduler đều chịu lịch OS. Backoff 30 giây là **ngưỡng đề xuất/điều kiện**, không hứa callback ở giây thứ 30. Ghi **lastAttemptAt/nextEligibleAt** riêng để UI hiển thị trạng thái hợp lý; không dùng lịch chạy làm nguồn dữ liệu về thay đổi đã áp dụng.

### 27.2. Ràng buộc mạng chỉ cần nếu thật sự có network

Fixture áp bốn delta local trong Room/SQLite có thể hoàn thành offline. Không tự thêm constraint **NetworkType.CONNECTED** cho task local-only rồi khiến user phải đợi mạng để xử lý dữ liệu đã lưu. Nếu nguồn manifest phải tải remote hoặc cần ACK, tách giai đoạn fetch/remote apply và local apply đúng yêu cầu.

## 28. Observability: đo attempt và committed effect riêng

Một báo cáo tiến độ tối thiểu:

~~~text
batch_id: BATCH-42
profile_scope: USER-A
job_intent: APPLY_LOCAL_CHANGES
manifest_version: v1
attempt_number: 2
next_index: 4
manifest_size: 4
applied_unique_count: 4
batch_state: COMPLETED
last_stop_reason: OS_PREEMPTED (từ attempt 1)
last_verified_total: 117
~~~

Các trường trên là mẫu **test data**, không phải log thật. Trong production giảm nhạy cảm profile IDs, không ghi raw content/delta nếu có dữ liệu sức khỏe/tài chính và không gửi tọa độ/ảnh/tài liệu cá nhân lên telemetry chỉ để debug worker.

### 28.1. Những metric giúp phát hiện lỗi

- **attempt_count:** số lần OS/app khởi động runner; có thể lớn hơn 1.
- **applied_new_count:** số change ID mới được commit.
- **duplicate_delivery_count:** số lần gặp lại cùng ID/payload, phải không làm thay score.
- **checkpoint_lag:** khoảng cách giữa lượng dữ liệu đã staged và lượng đã commit.
- **retry_count_by_reason:** phân biệt quota, mạng, permission, payload conflict.
- **time_to_completion:** thời gian từ PENDING đến COMPLETED nhưng không nhầm với run duration.
- **consistency_violation_count:** next vượt ledger hoặc manifest mismatch, mức độ cảnh báo cao.

### 28.2. Báo cáo phải phân biệt hai runs

~~~text
Attempt 1: started; committed C01, C02; interrupted by injected stop
            durable score=108, next_index=2, unique ledger count=2
Attempt 2: resumed from 2; committed C03, C04; completed
            durable score=117, next_index=4, unique ledger count=4
Replay check: re-read all four; new effects=0; score still 117
~~~

Không dùng **attempt_count=2** để suy có hai bản ghi trùng; đó là số lần thực thi, không phải số mutations.

## 29. UI: hiển thị đúng tình trạng dừng, tiếp tục và hoàn tất

| Batch state | Văn bản gợi ý | Hành động phù hợp |
|---|---|---|
| PENDING | “Có 4 thay đổi đang chờ xử lý.” | Xem chi tiết; bắt đầu khi đủ điều kiện. |
| RUNNING 1/4 | “Đã áp dụng 1/4 thay đổi.” | Hiển thị tiến độ; dừng nếu domain cho phép. |
| INTERRUPTED 2/4 | “Tác vụ tạm dừng; 2 thay đổi đã được lưu an toàn.” | Chờ tự tiếp tục hoặc nút Thử lại. |
| PAUSED_BY_USER 2/4 | “Bạn đã tạm dừng sau 2/4 thay đổi.” | Tiếp tục khi user bấm Resume. |
| NEEDS_REVIEW | “Có thay đổi trùng mã nhưng dữ liệu khác.” | Xem lỗi/đối soát; không tự resume. |
| COMPLETED 4/4 | “Đã áp dụng đủ 4/4 thay đổi, tổng 117 điểm.” | Xem lịch sử, không tiếp tục tự cộng. |
| CANCELLED | “Công việc đã bị hủy; phần đã lưu được giữ/xử lý theo chính sách.” | Khôi phục/hoàn tác nếu sản phẩm hỗ trợ. |

### 29.1. Progress 2/4 chỉ từ transaction đã commit

Không tăng progress lúc bắt đầu C02 rồi giữ 2/4 khi C02 rollback. Nếu transaction C02 chưa commit, expected progress vẫn **1/4, score=105**. UI quan sát DB projection để biết lượng thay đổi thực đã áp dụng.

### 29.2. Cảnh báo tiến độ cũ

Nếu worker bị OS suspend và UI mở lại sau nhiều giờ, marker **Đang chạy** từ cache cũ có thể sai. Dùng trạng thái DB, heartbeat/lease và thông tin scheduler khi có để phân biệt RUNNING thật với **INTERRUPTED/WAITING_TO_RETRY**; không dùng spinner bất tận.

### 29.3. Accessibility

Progress cần TalkBack/VoiceOver đọc được, thông điệp không chỉ dùng màu. Khi job tạm dừng sau C02, nói rõ **“Đã lưu 2 trong 4 thay đổi; sẽ tiếp tục khi có điều kiện”**, không nói mơ hồ “có lỗi” và làm người dùng thử lại bằng một luồng tạo duplicate.

## 30. Ma trận 60 trường hợp kiểm thử chống nhân đôi sau khi ngắt

Mọi case bên dưới là **độc lập**, trừ khi mô tả rõ chuỗi sự kiện trong cùng một case. Mặc định dùng fixture BATCH-42, score=100 và C01–C04 ở mục 2, profile USER-A.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| **T01 — Baseline** | Khởi tạo batch chưa áp dụng | score=100, next=0, ledger=0. |
| **T02 — Apply C01** | Transaction C01 commit | score=105, next=1, ledger chỉ C01. |
| **T03 — Apply C02** | Transaction C02 commit | score=108, next=2, ledger C01,C02. |
| **T04 — Stop boundary** | Stop ngay sau C02 COMMIT, trước C03 BEGIN | C03 chưa được áp dụng; 108, next=2. |
| **T05 — Resume C03** | Runner mới đọc checkpoint 2 | Áp C03 một lần, score=115, next=3. |
| **T06 — Resume C04** | Sau C03, áp C04 | score=117, next=4, ledger=4. |
| **T07 — Mark complete** | Manifest 4 hash hợp lệ, next=4 | State COMPLETED; không báo hoàn tất sớm. |
| **T08 — Third run** | Runner lần ba đọc COMPLETED | Không tăng score/ledger, vẫn 117/4. |
| **T09 — Replay C01** | C01 đã commit được gửi lại | Skip duplicate, score không đổi. |
| **T10 — Replay C02** | C02 đã commit được gửi lại | Skip duplicate, không cộng thêm +3. |
| **T11 — Replay whole batch** | Quét lại C01–C04 từ đầu | Score vẫn 117, ledger 4. |
| **T12 — Replay after two** | Dừng sau C02 rồi chạy cả lô sai cách | Ledger bảo vệ score=117, không 125. |
| **T13 — Naive replay negative control** | Bỏ điều kiện insert ledger | Test phải phát hiện 125 hoặc 134 theo dữ liệu thử. |
| **T14 — C02 old checkpoint** | Score/ledger đã C02 nhưng checkpoint cũ 1 | Recovery/consistency checker phải xác minh, không cộng lại. |
| **T15 — Crash before C02 BEGIN** | C01 đã commit | Restart từ C02, cuối 117. |
| **T16 — Crash after C02 INSERT** | C02 đang trong transaction chưa COMMIT | Rollback toàn bộ C02, score105, next1. |
| **T17 — Crash after C02 UPDATE** | Chưa COMMIT, dù score đã update trong transaction | Rollback toàn bộ C02, score105, next1. |
| **T18 — Crash after checkpoint write** | Transaction C02 chưa COMMIT | Rollback effect/ledger/checkpoint, next1. |
| **T19 — Crash after C02 COMMIT** | Worker chưa trả Result | DB bền vững 108/2, lần sau cuối 117. |
| **T20 — Crash after batch COMPLETED** | DB hoàn tất nhưng scheduler chưa thấy success | Lần sau không áp lại bất kỳ change nào. |
| **T21 — C03 interrupted in transaction** | OS stop khi đang áp C03 | C03 commit trọn hoặc rollback trọn; không nửa record. |
| **T22 — Same ID, same payload** | C02 delivery trùng | Không tăng score, có một ledger C02. |
| **T23 — Same ID, changed payload** | C02 +30 thay C02 +3 | PAYLOAD_CONFLICT, score/ledger cũ không bị sửa bừa. |
| **T24 — Duplicate sequence** | Hai IDs dùng sequence=1 | Reject manifest/unique index, không xác nhận Completed. |
| **T25 — Missing sequence** | C03 biến mất, thứ tự 0,1,3 | Detect manifest mismatch, không skip và báo hoàn tất. |
| **T26 — Reordered input** | Runner mới nhận [C03,C01,C04,C02] | Reject manifest/version hoặc dùng policy quét ledger có thứ tự. |
| **T27 — New batch version** | BATCH-42 thay đổi content/version | Không dùng cursor version cũ áp lên manifest mới. |
| **T28 — Foreign batch ID** | C02 ghi dưới BATCH-99 | Reject, không cập nhật BATCH-42 hoặc 99 tùy tiện. |
| **T29 — Cross-account ID** | C02 của USER-A dùng trong USER-B | Reject hoặc isolate, B không đổi. |
| **T30 — Invalid record ID** | ID rỗng/null hoặc format không hợp | Reject trước commit; no side effect. |
| **T31 — Delta overflow** | total + delta vượt Long | Rollback, không wrap thành số âm. |
| **T32 — Negative delta valid** | Provider có change mới -1 hợp contract | Dùng change ID mới; không gộp thành bản gửi trùng. |
| **T33 — Duplicate record target** | R02 có C02 và C05 hợp lệ | Không dedupe theo record_id; xét change_id/version. |
| **T34 — Two runners race** | A và B cùng đọc checkpoint=1 | Một hiệu ứng C02, không có hai lần cộng +3. |
| **T35 — Lease expiry** | Runner A chết giữ lease | Runner B có thể recover theo policy, ledger vẫn bảo vệ. |
| **T36 — Old callback after resume** | Attempt1 stop callback tới khi Attempt2 active | Không set state hủy/failed của Attempt2. |
| **T37 — User pause after C02** | User chủ động PAUSED_BY_USER | Score108/next2; không auto resume. |
| **T38 — User resume** | User bấm Resume từ pause | Chạy C03/C04, cuối 117. |
| **T39 — User cancel** | User hủy sau C02 | Không tự rollback 8 điểm; theo policy giữ/bù trừ có kiểm. |
| **T40 — OS stop** | WorkManager preempt vì constraints/quota | Worker cooperative; batch cho phép resume. |
| **T41 — WM ignores late Result** | Worker đã nhận stop signal | Không dựa vào Result.retry/Result.success sau stop để commit. |
| **T42 — WM cancellation propagation** | Coroutine bị cancel | Không nuốt CancellationException thành retry vô hạn. |
| **T43 — WM WorkerFactory** | Worker có dependency repository | WorkerFactory tạo instance hợp lệ; không crash constructor. |
| **T44 — WM unique request** | Enqueue cùng batch nhiều lần | Không tạo hiệu ứng trùng; DB vẫn là nguồn sự thật. |
| **T45 — WM work cancelled** | User cancelUniqueWork rồi cần resume | App kiểm batch và enqueue job mới khi user cho phép. |
| **T46 — WM background quota** | OS trì hoãn lần chạy thứ hai | Data vẫn 108/2; UI không hứa giờ chạy cụ thể. |
| **T47 — iOS BG expiration** | Expiration sau C02 COMMIT | Cancel/stop, store 108/2, completion không thành công. |
| **T48 — iOS BG task relaunch** | OS giao lượt mới sau expiration | Khôi phục từ local file DB, cuối 117. |
| **T49 — iOS BGTask completion once** | Success và expiration gần nhau | Báo kết quả OS một lần; DB không nhân đôi. |
| **T50 — iOS force quit** | User force quit app | Không giả OS chắc chắn relaunch/retry ngay. |
| **T51 — Local file-backed reopen** | Đóng DB sau C02 rồi mở lại | Đọc chính xác 108/next2/ledger2. |
| **T52 — File DB reopen after final** | Đóng/mở sau completed | Vẫn 117/next4/ledger4. |
| **T53 — Server ACK lost** | Server áp C02, response mất | Retry cùng key, server chỉ 1 hiệu ứng. |
| **T54 — Server key changed on retry** | Client sinh key mới mỗi lần | Negative test phải cho thấy duplicate risk, không công nhận thiết kế. |
| **T55 — Server payload mismatch** | Same idempotency key, body khác | Server reject/reconcile, không áp delta mới bừa. |
| **T56 — Server crash before receipt commit** | Receipt/effect cùng transaction chưa commit | Cả hai rollback; retry áp một lần. |
| **T57 — Server crash after receipt commit** | Receipt/effect đã commit, ACK chưa đến | Retry trả receipt cũ, không cộng thêm. |
| **T58 — No network for local work** | Batch chỉ dùng local DB, offline | Có thể xử lý, không chờ NetworkType.CONNECTED vô ích. |
| **T59 — Privacy audit** | Batch chứa dữ liệu report nhạy cảm | Log chỉ IDs đã giảm nhạy cảm/reason; không dump payload. |
| **T60 — Cross-platform parity** | Cùng fixture chạy Kotlin/Swift và DB equivalents | Stop sau 2:108; resume sau 4:117; không thêm ledger. |

### 30.1. Nhóm acceptance tối thiểu

Nếu chỉ được chọn một bộ test cốt lõi, lấy **T01–T12, T16–T20, T22–T27, T34, T36–T42, T47–T49, T51–T55, T60**. Đặc biệt T04, T19 và T51 là ba bằng chứng bổ sung cho đúng tên bài: **dừng tại biên hai record, sống qua restart và không nhân đôi hiệu ứng**.

### 30.2. Test không chỉ assert một con số cuối

Một bài đạt cần assert đồng thời:

~~~text
After attempt 1:
  score=108
  next_index=2
  applied_ids={C01,C02}
  manifest_hash unchanged
  batch NOT COMPLETED

After attempt 2:
  score=117
  next_index=4
  applied_ids={C01,C02,C03,C04}
  correct hash per id
  batch COMPLETED

After replay:
  score still 117
  next_index still 4
  applied_ids unchanged
  newly_applied_count=0
~~~

### 30.3. Chia test theo trách nhiệm

| Tầng | Mục tiêu | Cách kiểm |
|---|---|---|
| **Pure domain** | Stop gate, index, totals, duplicate handling | Kotlin/JUnit hoặc Swift/XCTest với fake store. |
| **Local DB integration** | Atomicity của effect+ledger+checkpoint | Room/SQLite file-backed và fault injection. |
| **Scheduler adapter** | WorkManager stop/constraints và iOS expiration handler | TestDriver/adapter mock theo OS. |
| **Device recovery** | Process kill, DB reopen, scheduling limitation | Android/iOS instrumentation/physical device. |
| **Remote integration** | Server receipt/effect idempotency | API/backend test với ACK dropped và concurrent requests. |
| **Security** | Profile isolation, payload hash/version, privacy | Logout/cancel race, audit logs. |

**Không tự đánh dấu test đã chạy chỉ vì ví dụ code xuất hiện trong tài liệu.** STEP 4 viết kiến thức và test design; build, test runner thực và kiểm quy định OS thuộc vòng xác minh sau.

## 31. Kịch bản Gherkin: kiểm thử chạy lại tại biên bản ghi

~~~gherkin
Feature: Tiếp tục batch sau khi bị ngắt mà không nhân đôi thay đổi

  Scenario: Khởi tạo batch có bốn thay đổi
    Given batch BATCH-42 có manifest C01,C02,C03,C04 theo thứ tự
    And tổng điểm ban đầu là 100
    When repository được khởi tạo
    Then next_index bằng 0
    And không có change nào trong applied ledger

  Scenario: Dừng đúng sau commit thứ hai
    Given C01 có delta 5 và C02 có delta 3
    When worker commit C01 rồi C02
    And fake gửi Stop tại biên sau commit C02 trước C03
    Then tổng điểm là 108
    And next_index bằng 2
    And applied ledger đúng C01,C02
    And C03 chưa bắt đầu

  Scenario: Lần chạy sau tiếp tục từ C03
    Given batch đã dừng sau C02 với tổng 108 và next_index 2
    When một worker mới khôi phục batch với cùng manifest
    Then C03 được áp một lần tăng 7 điểm
    And C04 được áp một lần tăng 2 điểm
    And tổng cuối là 117 với đúng bốn change duy nhất

  Scenario: Chạy lại sau hoàn tất không tạo hiệu ứng mới
    Given BATCH-42 đã COMPLETED với score 117 và ledger 4
    When cùng batch được yêu cầu resume thêm lần nữa
    Then total_points vẫn là 117
    And không có change mới nào được commit

  Scenario: Đọc lại cả manifest vẫn không nhân đôi
    Given C01 đến C04 đều đã commit
    When input C01,C02,C03,C04 được phát lại nguyên vẹn
    Then repository ghi nhận delivery trùng
    And score vẫn là 117
    And ledger vẫn có bốn khóa duy nhất

  Scenario: C02 bị ngắt sau INSERT nhưng chưa COMMIT
    Given C01 đã commit với score 105 và next_index 1
    When transaction C02 mới INSERT ledger nhưng bị rollback
    Then score vẫn là 105
    And applied ledger chưa có C02
    And lần chạy sau được phép áp C02 một lần

  Scenario: C02 đã commit nhưng scheduler chưa nhận kết quả
    Given transaction C02 đã COMMIT toàn bộ effect ledger checkpoint
    When process chết trước khi Worker trả Result
    Then file database giữ score 108 và next_index 2
    And worker mới tiếp tục từ C03

  Scenario: Không lấy progress trước transaction commit
    Given transaction C02 mới bắt đầu
    When giao diện yêu cầu hiển thị số change hoàn thành
    Then progress chỉ là 1 trên 4 cho tới lúc C02 COMMIT
    And không dùng một biến callback để suy C02 đã hoàn tất

  Scenario: Một ID được gửi lại với nội dung khác
    Given ledger đã lưu C02 có delta 3 và hash H-C02
    When nguồn gửi C02 có delta 30 và hash khác
    Then repository báo PAYLOAD_CONFLICT
    And tổng cũ không bị tăng thêm 30

  Scenario: Manifest bị đổi thứ tự giữa hai attempts
    Given checkpoint 2 gắn với manifest C01,C02,C03,C04
    When lần sau nguồn trả thứ tự C03,C01,C04,C02
    Then repository không tự lấy phần tử thứ ba làm C03
    And yêu cầu xác thực manifest version hoặc reconciliation

  Scenario: Hai worker cạnh tranh cùng một change
    Given hai worker A và B cùng muốn apply C02
    When cả hai thử ghi theo transaction và unique ledger
    Then chỉ một effect tăng 3 điểm được commit
    And worker còn lại không cộng C02 lần nữa

  Scenario: User tạm dừng khác OS preemption
    Given user chọn Tạm dừng sau C02
    When scheduler có điều kiện chạy lại
    Then không auto resume batch PAUSED_BY_USER
    And score 108 được giữ theo chính sách

  Scenario: OS dừng worker và kết quả trả muộn
    Given WorkManager đã báo stop đối với worker attempt 1
    When worker 1 trả Result.retry sau khi đã bị stop
    Then dữ liệu an toàn không phụ thuộc giá trị Result đó
    And lần tiếp theo đọc checkpoint bền vững từ database

  Scenario: iOS expiration sau commit C02
    Given BGProcessingTask đang xử lý BATCH-42
    And C01 và C02 đã COMMIT
    When iOS gọi expirationHandler trước C03
    Then operation được yêu cầu cancel
    And batch chưa được đánh dấu Completed
    And lần sau đọc next_index 2 để tiếp tục

  Scenario: Mở lại database sau process cũ kết thúc
    Given file database đã lưu 108 và ledger C01,C02
    When repository cũ bị đóng và repository mới mở cùng file
    Then vẫn đọc được next_index 2
    And C03,C04 được áp mà không lặp C01,C02

  Scenario: Server ACK của C02 bị mất
    Given server đã commit effect của C02 theo key K-C02
    And response ACK không tới client
    When worker gửi lại C02 với cùng key và payload
    Then server trả receipt cũ mà không cộng thêm 3 điểm
    And client có thể cập nhật local checkpoint sau khi xác minh

  Scenario: Server nhận cùng key với payload mới
    Given server đã lưu receipt K-C02 với payload gốc
    When client gửi K-C02 với một delta khác
    Then server từ chối xung đột hoặc đưa vào reconciliation
    And không coi đó là một thay đổi C02 mới hợp lệ

  Scenario: Account A đang chạy mà B đăng nhập
    Given job của USER-A đã commit C01,C02
    When USER-A logout và USER-B login
    And callback attempt A tới muộn
    Then repository không ghi change USER-A vào scope USER-B
    And UI của USER-B không hiển thị score của A

  Scenario: Batch completed phải có bốn ledger đúng
    Given score bằng 117 nhưng ledger thiếu C03
    When checker xét điều kiện mark COMPLETED
    Then checker không chuyển batch sang COMPLETED
    And cần khôi phục hoặc xem lại dữ liệu nhất quán

  Scenario: Phân biệt attempt count và effect count
    Given batch đã chạy hai attempts
    And cả bốn change đã được commit duy nhất một lần
    When ứng dụng hiển thị kết quả xử lý
    Then hiển thị 4 trên 4 thay đổi đã áp dụng
    And không suy phải có tám change vì đã chạy hai lần
~~~

### 31.1. Cách hiện thực Given/When/Then xác định

Thay vì **Thread.sleep 1000 rồi gọi cancel**, tạo fake **afterCommitForTest** kích hoạt stop khi thấy **changeId=C02**. Đọc snapshot ngay tại ranh giới xác nhận **score=108/next=2**, rồi mới chạy runner mới. Đối với tình huống rollback bên trong C02, đặt fault injection **nội bộ transaction** và assert không có COMMIT.

### 31.2. Gherkin không thay việc đọc DB

Một UI có thể hiển thị 4/4 nhờ optimistic counter dù database chỉ có ba ledger rows. Acceptance step phải kiểm **trạng thái bền vững** (score, cursor, ledger, state), không chỉ text màn hình. Còn khi test máy chủ, phải assert **số side effects server**, không chỉ số HTTP 200.

## 32. Bài thực hành tổng hợp: dừng giữa hai records, tiếp tục không nhân đôi

### 32.1. Bài toán và dữ liệu xuất phát

Xây **BatchResumeCoordinator** cho ứng dụng **FieldNotes** trên Android hoặc iOS. Nhiệm vụ là áp bốn thay đổi vào một tổng điểm local, đồng thời lưu bằng chứng mỗi thay đổi đã được áp dụng. **Không có PRACTICE_CONTEXT riêng**, nên dữ liệu thực hành của bài được xác định tại đây và chỉ dùng trong học tập.

~~~csv
batch_id,change_id,record_id,sequence,delta_points
BATCH-42,C01,R01,0,5
BATCH-42,C02,R02,1,3
BATCH-42,C03,R03,2,7
BATCH-42,C04,R04,3,2
~~~

**Điều kiện chuẩn:** profile **USER-A**, score ban đầu **100**, checkpoint ban đầu **next_index=0**, manifest không đổi và bốn change không có phụ thuộc ngoài thứ tự này. Các ca P1–P9 **độc lập** nếu không nói rõ nối tiếp trong cùng ca; đặc biệt số liệu của ca lỗi/remote không được cộng vào fixture local chuẩn.

### 32.2. P1 — Phân biệt delivery, commit và checkpoint

Yêu cầu trả lời:

1. Một worker nhận C02 rồi bị kill trước COMMIT có được đánh dấu C02 đã xử lý không?
2. Sau khi C01 COMMIT, total và next_index là bao nhiêu?
3. Sau C02 COMMIT, total và next_index là bao nhiêu?
4. Những bảng nào phải được ghi nguyên tử cho một change?
5. Vì sao một Boolean trong RAM không đủ để kiểm trạng thái?

**Nộp:** bảng ba dòng *chưa chạy / sau C01 / sau C02*, ghi **total, checkpoint và applied IDs**.

### 32.3. P2 — Dừng chính xác giữa C02 và C03

Dùng fake callback:

~~~text
afterCommit(changeId):
    if changeId == C02:
        stopFlag = true

for each remaining change:
    check stop before transaction
    apply transaction
    call afterCommit
~~~

Yêu cầu:

1. Có được để C03 bắt đầu trong attempt1 không?
2. Lần 1 đã COMMIT mấy change?
3. Score, checkpoint, ledger sau attempt1?
4. Lần 2 phải đọc lại dữ liệu từ đâu để resume?
5. Sau attempt2, có mấy applied ledger rows và tổng điểm nào?

**Nộp:** JUnit/XCTest test có hai đối tượng runner, cùng một fake durable store; assert đúng state trước/sau.

### 32.4. P3 — Bốn vị trí crash khác nhau của C02

**Bốn thử nghiệm riêng**, mỗi thử nghiệm bắt đầu từ trạng thái đã commit C01 (score105, next1):

| Thử nghiệm | Điểm ngắt |
|---|---|
| **P3-A** | Trước BEGIN transaction C02 |
| **P3-B** | Sau INSERT ledger C02 nhưng trước UPDATE score/COMMIT |
| **P3-C** | Sau UPDATE score C02 nhưng trước UPDATE checkpoint/COMMIT |
| **P3-D** | Sau COMMIT đầy đủ C02, trước C03 |

Yêu cầu chỉ ra snapshot **sau ngắt**, **record được chạy đầu tiên khi resume** và **total cuối**. Các trường hợp B/C cần dùng transaction rollback; không lấy score chưa commit làm giá trị bền vững.

### 32.5. P4 — Replay từ đầu và các thuật toán sai

**Ba ca độc lập**:

- **P4-A:** chạy đủ C01–C04 **hai lần** bằng một thuật toán chỉ cộng delta, không dùng ledger.
- **P4-B:** chạy C01/C02 rồi chạy lại **từ C01** mà không dedupe.
- **P4-C:** chạy C01/C02, nhưng sau C02 checkpoint còn 1; resume từ C02 mà không dedupe.

Hãy tính score cuối của từng ca, so với **117**, rồi chứng minh cách dùng **unique ledger + transaction** giữ kết quả đúng. Nêu vì sao chỉ kiểm 117 cuối chưa đủ nếu ledger IDs sai.

### 32.6. P5 — Conflict, manifest và thứ tự

**Bốn thử nghiệm độc lập**:

1. C02 đã commit delta +3/hash H-C02; nguồn gửi lại C02 delta +30/hash mới.
2. BATCH-42 sau khi dừng được trả về theo thứ tự C03,C01,C04,C02.
3. Hai change khác ID cùng claim **sequence=1**.
4. R02 nhận thêm **C05 version mới delta -1** theo contract hợp lệ.

Nhiệm vụ: quyết định trường hợp nào **duplicate an toàn**, trường hợp nào **PAYLOAD_CONFLICT/MANIFEST_CHANGED**, và vì sao **record_id** không phải **change_id**.

### 32.7. P6 — Thử mở lại DB thật

Kỹ thuật viên dùng một database file kiểm thử:

1. Tạo BATCH-42/USER-A, score100.
2. Chạy C01/C02 thành công.
3. Close database, bỏ toàn bộ object repository/runner cũ.
4. Mở lại database file cùng tên, kiểm snapshot.
5. Chạy C03/C04, close và reopen tiếp.
6. Cho quét lại cả manifest, kiểm không thêm effect.

**Nộp:** integration test/biên bản quan sát có giá trị **105,108,115,117**, số ledger **1,2,3,4** và next_index tương ứng. Không gọi in-memory DB là kiểm process recovery.

### 32.8. P7 — OS stop, user pause và callback cũ

**Ba ca độc lập**:

- **P7-A Android:** WorkManager đã gửi stop sau C02 vì constraints hoặc OS preemption. Worker vẫn định trả Result.retry sau stop.
- **P7-B iOS:** BGProcessingTask expirationHandler được gọi sau C02 COMMIT.
- **P7-C UI:** user chọn PAUSED_BY_USER sau C02, sau đó một trigger auto-sync đến rồi người dùng mới chọn Resume.

Yêu cầu: mô tả **điều gì OS/scheduler có thể làm**, **điều gì DB vẫn bảo đảm**, **khi nào được chạy lại**. Nhấn mạnh không dựa vào Result sau stop, expiration chỉ là cơ hội cleanup và user pause không được tự động đảo thành resume.

### 32.9. P8 — Remote side effect và ACK bị mất

**Ca độc lập so với score local.** Một server giữ tổng điểm; C01 đã được server áp, sau đó client gửi **C02 với K-C02**, server commit +3 và receipt, nhưng ACK mất. Client chưa ghi local checkpoint C02. Hỏi:

1. Vì sao lần sau client có thể phải gửi lại C02?
2. Để bảo đảm chỉ một effect, server cần lưu dữ liệu gì trong cùng transaction với +3?
3. Nếu retry dùng **K-C02** với cùng payload, server nên phản hồi thế nào?
4. Nếu client sinh key mới ở mỗi retry, có thể xảy ra điều gì?
5. Nếu C02 payload bị sửa trong lúc retry, có được dùng lại K-C02 không?

**Nộp:** sequence diagram gồm client, local DB, API, server receipt và điểm crash.

### 32.10. P9 — Race giữa hai worker và chuyển tài khoản

**Hai ca độc lập:**

- **P9-A:** Worker A và Worker B cùng bắt đầu tại checkpoint=1, đồng thời cố ghi C02.
- **P9-B:** USER-A đang chạy C03, sau đó logout và USER-B login trước khi callback attempt USER-A đến.

Yêu cầu:

1. Những ràng buộc DB nào ngăn hai delta +3 của C02?
2. Lease có thể hỗ trợ gì và vì sao vẫn cần ledger?
3. Phải giữ **originProfileID, batchID, attemptID/sessionGeneration** ở đâu?
4. Có được cập nhật batch hoặc UI B bằng callback A không?
5. Thiết kế fake deterministic cho hai race, không dùng sleep.

### 32.11. Nộp bài và tiêu chí bắt buộc

Một bài thực hành đạt tối thiểu gồm:

1. **Input fixture đúng** C01=+5, C02=+3, C03=+7, C04=+2, initial=100.
2. **Sơ đồ state** gồm PENDING, RUNNING, INTERRUPTED, PAUSED_BY_USER, COMPLETED, NEEDS_REVIEW.
3. **Database design** có aggregate, ledger unique key và progress checkpoint.
4. **Transaction nguyên tử** cho effect+ledger+cursor, không truy cập mạng bên trong transaction.
5. **Test dừng sau COMMIT C02**, assert 108/next2/ledger2.
6. **Test resume** tạo runner mới, assert 117/next4/ledger4.
7. **Test replay cả lô**, assert không có effect mới.
8. **Test rollback**, mở lại DB file và payload conflict.
9. **Test OS interruption và remote idempotency** với expected states rõ.
10. **Báo cáo riêng tư/account isolation** và 12+ mã T01–T60 được người học chọn để nghiệm thu.

## 33. Đáp án tự đối chiếu và giải thích kết quả

### 33.1. Đáp án P1 — Ba trạng thái đầu

| Mốc | Score | Checkpoint | Ledger |
|---|---:|---:|---|
| Ban đầu | **100** | **0** | rỗng |
| C01 COMMIT | **105** | **1** | C01 |
| C02 COMMIT | **108** | **2** | C01, C02 |

C02 chưa COMMIT **không được tính hoàn tất**. Trong một transaction nguyên tử, effect, ledger và checkpoint được commit cùng nhau. Một Boolean trong RAM không sống qua process death và không bảo vệ callback trùng.

### 33.2. Đáp án P2 — Điểm dừng giữa C02 và C03

**Attempt 1:** hai thay đổi C01/C02 được commit, sau đó dừng; **C03 không bắt đầu**, score=108, next_index=2, applied_ids={C01,C02}. **Attempt 2:** runner mới đọc bền vững next_index=2, thực hiện **C03 (+7) → 115**, sau đó **C04 (+2) → 117**. Cuối cùng next_index=4 và ledger có **bốn ID duy nhất**, state COMPLETED.

Nếu unit test chỉ giả một tín hiệu Stop ở thời điểm không xác định và không assert C03 chưa bắt đầu, nó chưa chứng minh ranh giới được giao.

### 33.3. Đáp án P3 — Trước và sau COMMIT

| Điểm ngắt | Snapshot bền vững | Tiếp tục từ change | Cuối khi chạy lại đúng |
|---|---|---|---:|
| A: trước BEGIN C02 | 105/next1/ledger C01 | C02 | **117** |
| B: sau INSERT chưa COMMIT | 105/next1/ledger C01 do rollback | C02 | **117** |
| C: sau UPDATE chưa COMMIT | 105/next1/ledger C01 do rollback | C02 | **117** |
| D: sau COMMIT C02 | 108/next2/ledger C01,C02 | C03 | **117** |

**Không có** trạng thái bền vững hợp lệ là score=108 nhưng next=1 nếu cả hai thao tác thuộc cùng transaction và database vận hành đúng. Nếu trạng thái đó xuất hiện từ dữ liệu cũ, báo inconsistency và reconciliation thay vì cộng C02 thêm lần nữa.

### 33.4. Đáp án P4 — Các phép tính sai

| Ca | Công thức của thuật toán lỗi | Kết quả | Sai lệch so với 117 |
|---|---|---:|---:|
| P4-A: toàn bộ batch hai lần | 100 + 17 + 17 | **134** | +17 |
| P4-B: đã C01/C02, sau đó replay cả bốn | 108 + 5 + 3 + 7 + 2 | **125** | +8 |
| P4-C: C02 commit, checkpoint cũ, replay từ C02 | 108 + 3 + 7 + 2 | **120** | +3 |
| Có ledger/transaction đúng | 100 + 5 + 3 + 7 + 2 | **117** | 0 |

Phần **17** là tổng delta của bốn change, phần **8** là delta của C01+C02, phần **3** là delta C02. Đây là **ba ca lỗi độc lập**, không cộng các sai lệch vào nhau.

### 33.5. Đáp án P5 — Xung đột và manifest

- Cùng **C02** nhưng +30 thay +3: **PAYLOAD_CONFLICT**, không bỏ qua im lặng và không cộng thêm.
- Danh sách đổi thứ tự: **MANIFEST_CHANGED** nếu dùng checkpoint theo sequence; cần xác minh version/quy tắc.
- Hai IDs cùng sequence=1: **INVALID_MANIFEST/DUPLICATE_SEQUENCE**, chưa thể tiếp tục an toàn.
- R02 được sửa hợp lệ bằng C05 version mới: **không phải duplicate C02**; phải xuất hiện trong batch/version mới hoặc một manifest mở rộng có contract rõ, không tự nhét vào BATCH-42 đã hoàn tất.

### 33.6. Đáp án P6 — Mở lại database file

Sau lần đóng/mở đầu tiên, đọc **108/next2/ledger2**; sau C03 đọc **115/next3/ledger3**; sau C04 đọc **117/next4/ledger4**; sau đóng/mở lần nữa và replay, vẫn **117/4/4**. Khi ngắt transaction C02 trước commit, snapshot phải quay về **105/next1/ledger1**.

### 33.7. Đáp án P7 — OS, user, iOS expiration

**Android:** nếu Worker đã bị stop, WorkManager có thể bỏ qua Result trả muộn; quan sát trạng thái durable và đường resume. **iOS:** expiration gửi cancellation, dừng mở record mới và báo task chưa hoàn tất, trong khi DB giữ C01/C02 đã commit. **User PAUSED_BY_USER:** không tự resume khi có network, chỉ tiếp tục khi user chọn. Cả ba trường hợp đều không được thay total 108 bằng 0 hoặc tự áp hai change thêm lần nữa.

### 33.8. Đáp án P8 — Server idempotency

ACK lost khiến client **không biết chắc server đã commit**. Retry dùng **K-C02 + cùng payload**. Server đặt **receipt/idempotency key và hiệu ứng +3 trong cùng transaction**, sau đó trả cùng kết quả nếu nhận lại K-C02. Sinh key mới có thể tạo effect thứ hai; payload đổi dưới cùng key phải bị báo conflict hoặc reconciliation. **Không lấy kết quả score của biến thể server cộng vào local fixture**.

### 33.9. Đáp án P9 — Concurrency và tài khoản

Hai workers cùng áp C02 được bảo vệ bởi **unique key (profile,batch,changeID)**, transaction, kiểm kết quả INSERT và checkpoint conditional update; lease giảm tranh chấp nhưng không phải bằng chứng idempotency. Khi USER-A logout và USER-B login, callback A giữ owner/attempt ban đầu, không ghi dữ liệu hoặc status vào B. Test fake cần chủ động chặn A, cho B login, sau đó mới phát callback A, assert DB/UI B không đổi.

### 33.10. Rubric cho người hướng dẫn

| Trọng số gợi ý | Tiêu chí | Dấu hiệu đạt |
|---:|---|---|
| **20%** | Dừng đúng biên | C02 COMMIT xong, C03 chưa mở transaction; 108/next2. |
| **20%** | Atomicity | Effect+ledger+checkpoint cùng transaction, rollback đúng. |
| **20%** | Resume/idempotency | Runner mới 117/next4/ledger4, replay không cộng trùng. |
| **10%** | Durable persistence | Đóng/mở DB file đúng, phân biệt fake in-memory. |
| **10%** | Nền tảng | WorkManager stop/result và iOS expiration được xử lý đúng. |
| **10%** | Remote boundary | ACK lost với server idempotency, payload conflict. |
| **10%** | Privacy/QA | Owner isolation, deterministic tests, trạng thái UI không giả. |

**Rubric là gợi ý trong bài học**, không phải cấu hình chấm điểm của nền tảng học tập.

## 34. Sai lầm thường gặp khi dừng và tiếp tục batch

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi progress trong RAM | Process chết mất vị trí resume | Lưu next_index bền vững trong DB. |
| Ghi checkpoint trước khi commit mutation | Bỏ qua change chưa được áp dụng | Effect+ledger+checkpoint cùng transaction. |
| Commit delta rồi mới commit ledger | Crash gây double-apply | Ghi cả hai nguyên tử. |
| Commit ledger rồi mới tăng score | Crash gây mất change | Ghi cả hai nguyên tử. |
| Dùng INSERT OR IGNORE nhưng luôn tăng score | Ledger không trùng nhưng score trùng | Chỉ tăng khi insert mới thực sự thành công. |
| Dùng INSERT OR REPLACE cho ledger | Xóa dấu vết cũ, che payload conflict | Dùng unique+IGNORE/check hash rõ. |
| Dedupe theo report_id thay vì change_id | Bỏ thay đổi hợp lệ tiếp theo của cùng report | Stable operation identity theo version. |
| Sinh changeID mới ở mỗi retry | Không phát hiện bản giao lặp | Lưu ID một lần và reuse. |
| Bỏ payload hash | Cùng ID nhưng dữ liệu khác bị bỏ qua | Canonical payload hash + conflict policy. |
| Cursor tăng theo số callback đã nhận | Lượt delivery trùng tạo progress giả | Cursor gắn transaction đã commit. |
| Cursor dùng thứ tự list không cố định | Sau resume nhảy sai change | Immutable manifest/version hoặc ledger scan policy. |
| Chỉ so next=4 là Completed | Có thể thiếu ledger hoặc hash sai | Verify đầy đủ bốn IDs và manifest. |
| Chỉ assert score=117 | Hai lỗi có thể bù nhau | Assert score + checkpoint + ledger + profile. |
| Stop khi C02 vừa bắt đầu | Test không chắc C02 commit hay rollback | Gate **sau COMMIT C02, trước BEGIN C03**. |
| Dùng sleep rồi gửi Stop | Race phụ thuộc CPU/CI/OS | Fake afterCommit gate xác định. |
| Coi exception là process death thật | Không thử persistence qua đóng/mở file | File-backed DB test và device process kill riêng. |
| Dùng Room in-memory để test reboot | Data mất khi đóng DB | File-backed Room/SQLite. |
| Đặt toàn bộ công việc trong một transaction kéo dài | Giữ lock lâu, khó resume từng record | Transaction ngắn cho mỗi change + checkpoint. |
| Gọi mạng trong Room.withTransaction | DB lock bị giữ theo mạng | Stage/network bên ngoài, local transaction ngắn. |
| Bắt CancellationException rồi Result.retry luôn | Chạy code sai sau stop | Re-throw/hủy cooperative, DB state quyết định. |
| Dựa vào Result.retry sau WorkManager stop | WorkManager có thể bỏ qua Result | Persist checkpoint trước stop, đọc lại khi resume. |
| Viết nhiều dữ liệu trong onStopped | Callback có thể không chạy khi process kill | Cleanup nhẹ, transaction lúc xử lý từng record. |
| OS stop và user pause dùng cùng trạng thái | App tự chạy trái ý user | Tách INTERRUPTED và PAUSED_BY_USER. |
| User Cancel tự trừ mọi delta đã commit | Có thể phá dữ liệu đã thay đổi hợp lệ | Compensation có ID riêng hoặc transaction batch khác. |
| Resume xong nhưng callback attempt cũ thay status | Hiển thị lỗi/cancel giả | Attempt/session generation guard. |
| Chỉ dùng WorkManager unique name | Không bảo vệ retry/server effects | Ledger/DB transaction/server idempotency. |
| Lease không có expiration | Job bị treo vĩnh viễn sau crash | Lease timeout/recovery và idempotency. |
| Bỏ unique constraint do đã dùng Mutex | Race giữa process/thiết bị vẫn xảy ra | Unique DB index + atomic transaction. |
| Server receipt và effect commit riêng | Crash server làm replay sai | Atomic server transaction. |
| Sinh server key mới mỗi lần gửi | ACK lost gây double effect | Stable idempotency key và body. |
| Dùng client SQLite transaction bao trùm server | Không có distributed atomicity mặc định | Server idempotency/reconciliation. |
| Nuốt HTTP 400/manifest mismatch bằng retry mãi | Hao pin, job không tiến | FAILED_PERMANENT/NEEDS_REVIEW. |
| Mark Completed lúc bắt đầu C04 | Crash khi C04 chưa commit mà UI báo xong | Commit C04, verify ledger rồi mark. |
| Không kiểm integer overflow | Score wrap hoặc sai số | Checked arithmetic và rollback. |
| Không phân biệt on-device data và server state | Trùng/đếm sai giữa hai nguồn | Ranh giới state rõ, không cộng kết quả hai biến thể. |
| Đọc currentAccount mới trong callback cũ | Data USER-A ghi vào USER-B | OriginProfileID + commit-time guard. |
| Log raw report payload khi worker lỗi | Rò dữ liệu người dùng | Log reason code/IDs giảm nhạy cảm. |
| Quên test WorkManager DI/WorkerFactory | Worker không tạo được khi OS resume | Test factory/DI trên môi trường thật. |
| Quên iOS expirationHandler hoặc setTaskCompleted | Task lỗi/OS hủy khó đoán | Cleanup ngắn, báo completion đúng. |
| Tự hứa OS relaunch theo lịch cố định | UI kỳ vọng sai | Eventual resume, foreground recovery fallback. |

## 35. Checklist trước khi chấp nhận triển khai

### 35.1. Input và định danh

- [ ] Manifest BATCH-42 có đúng **C01/C02/C03/C04** với sequence 0,1,2,3.
- [ ] Baseline **100**, các delta **5,3,7,2**, không sửa dữ liệu chuẩn giữa hai attempts.
- [ ] Có **profile_id + batch_id + change_id** trong khóa duy nhất.
- [ ] Có payload hash/version để từ chối **same ID, different payload**.
- [ ] ID và thứ tự không thay trong cùng manifest; nếu thay có migration/reconciliation.
- [ ] Đã kiểm dữ liệu không âm/tràn số/ngoài phạm vi theo contract.

### 35.2. Transaction và checkpoint

- [ ] Score update, insert ledger và advance cursor nằm trong **một transaction**.
- [ ] Insert trùng **không** tăng total.
- [ ] Checkpoint không tăng trước khi COMMIT mutation tương ứng.
- [ ] Crash trước COMMIT C02 rollback thành **105/next1**.
- [ ] Crash sau COMMIT C02 giữ **108/next2**.
- [ ] Resume từ 2 áp **C03/C04** và thành **117/next4**.
- [ ] Chạy lại toàn batch **không** tạo effect mới.
- [ ] State COMPLETED chỉ khi đúng IDs/hashes và next_index=4.
- [ ] Transaction không đợi network hoặc callback lâu.

### 35.3. Android

- [ ] WorkManager job nhận ID/ref nhỏ, không nhận toàn bộ payload lớn trong Data.
- [ ] CoroutineWorker rethrow CancellationException và kiểm stop/cancellation tại ranh record.
- [ ] Không dựa vào Result sau onStopped để kết luận DB đã COMMIT.
- [ ] WorkRequest được enqueue với unique name/policy phù hợp, có retry/backoff.
- [ ] WorkerFactory/DI tạo đúng repository sau process restart.
- [ ] Constraints chỉ dùng khi công việc thực sự cần tài nguyên đó.
- [ ] WorkManager test coverage cho enqueue/stop và file DB integration cho atomicity.
- [ ] Không giả thao tác cancel WorkManager sẽ tự rollback effects đã commit.

### 35.4. iOS

- [ ] BGTaskScheduler identifiers/background processing capability được cấu hình đúng.
- [ ] Handler khôi phục manifest/checkpoint từ local storage, không dùng mảng RAM cũ.
- [ ] BGTask.expirationHandler gửi cancellation và cleanup **nhanh**.
- [ ] setTaskCompleted(success:) được báo sau khi xác minh kết quả; không gọi success khi mới schedule.
- [ ] Có cách phát hiện/giải quyết race giữa expiration và operation completion.
- [ ] Có đường foreground resume vì OS có thể không giao lần background tiếp theo ngay.
- [ ] Unit fake actor và file-backed DB test phân biệt rõ phạm vi chứng minh.
- [ ] Không giả user force quit tương đương một lần iOS system termination có tự relaunch.

### 35.5. Server, quyền riêng tư và QA

- [ ] Server receipt/idempotency key và business effect nằm trong cùng server transaction.
- [ ] Retry sau ACK lost dùng **cùng operation ID và payload**.
- [ ] Xung đột payload không được coi là duplicate an toàn.
- [ ] User pause/cancel khác OS interruption và có trạng thái UI riêng.
- [ ] Callback attempt USER-A không cập nhật DB/UI USER-B.
- [ ] Khi hết quyền/retention, không để worker tự truy cập dữ liệu cũ trái lựa chọn.
- [ ] Có test deterministic cho stop gate, rollback, replay và concurrently running workers.
- [ ] Có file-backed DB close/reopen, server integration ACK lost và device tests theo OS.
- [ ] Log không chứa raw thông tin nhạy cảm chỉ vì background worker có lỗi.
- [ ] UI chỉ hiển thị **2/4** hoặc **4/4** từ ledger/DB đã xác minh.

## 36. Tài liệu chính thức để kiểm phiên bản API

### 36.1. Android WorkManager và Room

- [Android Developers — Manage Work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): WorkManager stop, onStopped/isStopped và việc Result sau stop có thể bị bỏ qua.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): durable scheduling, work requests và trạng thái.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): work constraints, backoff, retry.
- [Android Developers — CoroutineWorker](https://developer.android.com/reference/kotlin/androidx/work/CoroutineWorker): doWork, coroutine cancellation, WorkManager stop semantics.
- [Android Developers — WorkManager TestDriver](https://developer.android.com/reference/androidx/work/testing/TestDriver): giả lập constraints, delay và stop reason theo version hỗ trợ.
- [Android Developers — Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): kiểm worker và scheduler bằng testing library.
- [Android Developers — Room Transactions](https://developer.android.com/training/data-storage/room/transactions): bảo đảm nhiều thay đổi thuộc một local transaction.
- [Android Developers — Room Insert](https://developer.android.com/reference/androidx/room/Insert): OnConflictStrategy.IGNORE và xử lý duplicate.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, đồng bộ và retry.

### 36.2. Apple iOS

- [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): BGTaskScheduler và các loại tác vụ nền.
- [Apple — BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask): processing task có thể bị ngắt.
- [Apple — BGTask.expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler): handler hủy/cleanup khi OS sắp hết thời gian.
- [Apple — BGTask.setTaskCompleted](https://developer.apple.com/documentation/backgroundtasks/bgtask/settaskcompleted%28success:%29): báo trạng thái kết thúc.
- [Apple — Using background tasks to update your app](https://developer.apple.com/documentation/uikit/using-background-tasks-to-update-your-app): registration, scheduling và completion.
- [Apple — Choosing Background Strategies](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app): lựa chọn execution strategy phù hợp.
- [Apple — Swift Concurrency Task cancellation](https://developer.apple.com/documentation/swift/task/cancel%28%29): cooperative cancellation.
- [Apple — SQLite](https://www.sqlite.org/lang_transaction.html): transaction và atomic commit/rollback.

### 36.3. Bảo mật và độ bền

- [SQLite Atomic Commit](https://www.sqlite.org/atomiccommit.html): nguyên lý atomicity và các trạng thái khi tiến trình/hệ thống ngắt.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): data protection, storage, privacy và security verification.

**Lưu ý:** WorkManager, AndroidX Room, Kotlin coroutine APIs và BGTaskScheduler có phiên bản/target OS khác nhau. Trên Android, WorkManager có thể bị OS stop khi constraints/quota không còn phù hợp; trên iOS, BGProcessingTask không bảo đảm chạy đúng giờ hoặc được relaunch ngay. **Mã học tập chưa được build hay chạy test trong STEP 4**; khi đưa vào sản phẩm phải đối chiếu SDK hiện dùng, thực thi trên thiết bị và kiểm chính sách background phù hợp.

## 37. Kết luận

**Tình huống trọng tâm là dừng ngay sau khi C02 đã COMMIT, trước khi bắt đầu C03.** Với baseline 100, C01=+5 và C02=+3 tạo trạng thái bền vững **score=108, next_index=2, applied={C01,C02}**. Lần chạy tiếp theo chỉ cần áp **C03=+7 và C04=+2** để đạt **117, next_index=4, ledger=4**. Nếu quét lại từ đầu, **stable change ID + payload hash + unique ledger** vẫn phải ngăn cộng C01/C02 lần nữa.

**Tính đúng không đến từ việc WorkManager/iOS giữ một luồng sống mãi**, mà từ việc **ghi effect, ledger và checkpoint nguyên tử**, tái đọc trạng thái bền vững, xử lý cancellation tại ranh giới record và xác minh đầy đủ trước khi đánh dấu COMPLETED. Nếu side effect nằm ở máy chủ, phải bổ sung **server idempotency/receipt/reconciliation** vì local transaction không bao trùm remote ACK. Một bài kiểm thử tốt chứng minh cả **ngắt trước COMMIT → rollback**, **ngắt sau COMMIT → giữ state**, **resume → đủ thay đổi**, **replay → không nhân đôi**, và **owner/session/permission → không ghi nhầm tài khoản**. Đây là nền tảng để ứng dụng Android/iOS xử lý nền an toàn trước mất mạng, quota, suspension, process death và những lần thực thi lại không thể tránh khỏi.
