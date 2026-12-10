# Thiết kế ghi kết quả đồng bộ với trạng thái kiểm tra chất lượng

Một pipeline nhận lô đơn hàng lúc 02:00. Dữ liệu đã được ghi vào bảng kết quả; đến 02:02, bộ kiểm tra phát hiện **một số tiền âm và một số tiền bị thiếu**, chuyển trạng thái lô thành `FAILED`. Trong hai phút đó, báo cáo đã đọc những dòng chưa được kiểm duyệt. Nếu lần chạy kiểm tra bị timeout, một worker khác có thể ghi `PASSED` cho phiên bản cũ, còn worker đầu ghi lại `FAILED` cho cùng lô. Kết quả là **bảng dữ liệu, trạng thái chất lượng và những gì người dùng thực sự thấy không còn đồng bộ**.

Đây là vấn đề trung tâm của bài **“Thiết kế ghi kết quả đồng bộ với trạng thái kiểm tra chất lượng”**, thuộc chương **Kiểm soát theo lô**, module **DATA_QUALITY**. Đích đến là một hợp đồng hệ thống mà trong đó **một kết quả kiểm tra luôn thuộc đúng snapshot đã được đánh giá**, và **chỉ một snapshot đủ điều kiện mới có thể trở thành dữ liệu công bố**. Hệ thống vẫn phải an toàn khi có **retry, job chết giữa chừng, hai worker cùng chạy, lô đến muộn hoặc kiểm tra lại**.

Người học sẽ thực hành một mẫu thiết kế với **PostgreSQL và Java 17**: dữ liệu lô ở lớp staging, manifest phiên bản hóa, kết quả kiểm tra và các rule details, trạng thái công bố tách biệt, **con trỏ phiên bản được công bố (publication pointer)**, transaction nguyên tử và **transactional outbox**. Bộ dữ liệu minh họa gồm ba lô nguồn WEB/STORE/PARTNER; trong đó một lô **PASS**, một lô **FAIL**, một lô **UNKNOWN do chưa chốt nguồn**. Khi dữ liệu PARTNER đến đủ, snapshot mới **PASS** và được công bố mà không thay đổi lịch sử snapshot cũ.

Trong **DATA_QUALITY**, trạng thái kiểm tra không chỉ thể hiện đúng định dạng. Nó là kết quả tổng hợp theo những tiêu chí **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, có giới hạn chứng cứ rõ ràng. **Ghi dữ liệu thành công không đồng nghĩa lô đã đạt chất lượng; kiểm tra PASS cũng không đồng nghĩa dữ liệu đã được công bố.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **trạng thái tiếp nhận/xử lý**, **trạng thái đánh giá chất lượng** và **trạng thái công bố** của một batch.
2. Định nghĩa đúng **grain** của lô: nguồn, tenant, partition nghiệp vụ, cửa sổ thời gian, batch ID, snapshot version, evaluation version và policy version.
3. Thiết kế nguyên tắc **staging bất biến → evaluation có bằng chứng → atomic publish → downstream xác nhận**, ngăn người đọc nhìn thấy dữ liệu chưa đạt.
4. Áp dụng các trạng thái `PASS`, `WARN`, `FAIL`, `UNKNOWN` cùng `NOT_EVALUATED` cho rule phụ thuộc, không biến dữ liệu chưa đủ thành PASS.
5. Ghi **summary và chi tiết rule results trong cùng transaction** để tránh tình trạng có status PASS nhưng thiếu bằng chứng.
6. Ghi **publication pointer, publication state và outbox event** trong cùng transaction; giải thích giới hạn nguyên tử khi kết quả nằm ngoài một database.
7. Chặn việc **worker cũ xuất bản snapshot lỗi thời** bằng version/epoch, optimistic locking, khóa phạm vi và kiểm tra điều kiện trước khi commit.
8. Thiết kế **idempotency** khi chạy lại evaluation hoặc publish; phân biệt retry cùng yêu cầu và yêu cầu khác payload.
9. Viết SQL PostgreSQL tạo dữ liệu, tính chỉ số, lưu kết quả, chặn publish lô FAIL/UNKNOWN và cho người đọc truy vấn qua con trỏ đã phê duyệt.
10. Viết Java 17 mô phỏng state machine, kiểm soát snapshot/version và chính sách gating; không nhầm mô phỏng in-memory với transaction DB thực.
11. Đo các KPI như **quality gate effectiveness, unknown rate, audit/result coverage, stale-write rejection, outbox lag, publish latency** và downstream consistency.
12. Xử lý các ca **late arrival, partial batch, correction sau công bố, re-evaluation, quarantine, restatement và rollback/retraction**.

## 2. Ba nhóm trạng thái phải tách biệt

Một cột `status` duy nhất chứa `RECEIVED/RUNNING/PASS/FAILED/PUBLISHED` có vẻ đơn giản nhưng trộn **tiến độ thực thi**, **kết luận chất lượng** và **quyền hiển thị dữ liệu**.

| Trục | Ví dụ trạng thái | Câu hỏi trả lời |
|---|---|---|
| **Ingestion/processing** | RECEIVED, STAGING, SEALED, EVALUATING, RETRYING, INTERRUPTED | Dữ liệu và job đang ở bước nào? |
| **Quality evaluation** | PASS, WARN, FAIL, UNKNOWN, NOT_EVALUATED ở cấp rule | Bằng chứng hiện có kết luận gì về snapshot? |
| **Publication/delivery** | NOT_PUBLISHED, PUBLISHED, SUPERSEDED, RETRACTED, DELIVERY_PENDING | Snapshot này có đang được người dùng/downstream xem là chính thức? |

Một lô có thể:

- **SEALED + PASS + NOT_PUBLISHED**: đã kiểm tra tốt nhưng job publish chưa chạy.
- **SEALED + FAIL + NOT_PUBLISHED**: có lỗi, không đủ điều kiện công bố.
- **STAGING + UNKNOWN + NOT_PUBLISHED**: chưa đủ nguồn để kết luận.
- **SEALED + PASS + PUBLISHED**: snapshot này là dữ liệu đang được chấp thuận cho scope.
- **SEALED + PASS + SUPERSEDED**: snapshot tốt nhưng đã được thay bằng phiên bản mới.
- **SEALED + PASS + RETRACTED**: từng được công bố nhưng sau đó không còn được phép phục vụ.
- **SEALED + PASS + PUBLISHED nhưng outbox chưa gửi**: kết quả trong DB đã commit, việc giao sang hệ bên ngoài vẫn đang chờ.

**PASS không phải PUBLISHED**, và **PUBLISHED không có nghĩa mọi consumer đã xử lý event**. Cần ghi rõ trạng thái delivery/ack riêng nếu yêu cầu end-to-end.

### 2.1. Bảng trạng thái dễ gây hiểu sai

| Thiết kế chưa an toàn | Vì sao sai | Hướng sửa |
|---|---|---|
| `INSERT result` trước, kiểm tra sau | Reader thấy dữ liệu chưa đạt | Staging không hiển thị; pointer chỉ đổi sau gate |
| Dữ liệu trong DB A, status trong DB B | Không có nguyên tử cross-DB mặc định | Outbox/saga + trạng thái giao nhận |
| `quality_status=PASS` được viết trước check details | Crash tạo PASS không có bằng chứng | Cùng transaction với rule results |
| Gặp exception thì gán `PASS` mặc định | UNKNOWN bị biến thành kết luận tốt | Fail closed: UNKNOWN/NOT_PUBLISHED |
| Đếm batch `PUBLISHED` từ log API | Log phát ra không chứng minh commit | Tra trạng thái committed/pointer |
| Worker retry ghi đè status không kiểm version | Kết quả mới có thể bị kết quả cũ thay | CAS/expected version và immutable evaluations |
| Check trên staging v1 nhưng publish v2 | Không bảo đảm dữ liệu đã kiểm là dữ liệu hiển thị | Gắn snapshot ID/hash + khóa version chính xác |
| Quét trực tiếp mọi dòng trong stage | Lộ lô FAIL/UNKNOWN và đếm trùng snapshots | Serving view chỉ đọc qua active pointer |

## 3. Grain của lô, snapshot và lần đánh giá

Tối thiểu cần phân biệt các khóa:

| Khóa | Ví dụ | Ý nghĩa |
|---|---|---|
| `source_system` | WEB, STORE, PARTNER | Nguồn dữ liệu |
| `business_date` | 2026-12-09 | Partition/ngày nghiệp vụ theo timezone đã chốt |
| `batch_id` | B-A, B-B, B-C | Nhận dạng lô xử lý |
| `snapshot_version` | B-C v1, B-C v2 | Một ảnh input cụ thể, **không được đổi nội dung sau chốt** |
| `snapshot_id/digest` | snap-C-v2 | Chứng minh version đang nói đến đúng byte/manifest |
| `evaluation_version` | 1, 2,... | Lần đánh giá trên snapshot đó |
| `policy_version` | DQ-BATCH-V1 | Bộ quy tắc/ngưỡng dùng lúc kiểm |
| `publish_scope` | (PARTNER, 2026-12-09) | Phạm vi mà một snapshot được công bố là hiện hành |
| `publish_generation/epoch` | 1, 2,... | Thứ tự công bố, chống worker cũ |
| `run_id/request_id` | evaluate-... / publish-... | Idempotency và tracing |

**Snapshot version không nhất thiết bằng publish generation.** Nếu cùng ngày có nhiều `batch_id` khác nhau hoặc chạy lại với policy mới, version của từng batch có thể đều là 1. Vì vậy, ở production thường cần **generation tăng đơn điệu theo publish scope** hoặc **compare-and-swap trên pointer**. Ví dụ SQL sau dùng `snapshot_version` để bảo vệ **một batch duy nhất cho mỗi nguồn/ngày**; phạm vi áp dụng hẹp này được ghi rõ.

### 3.1. Hai thời điểm không được tráo đổi

- **Event time / business date**: lúc giao dịch phát sinh và thuộc partition nào.
- **Ingestion time**: khi row đến hệ thống.
- **Sealed at**: khi snapshot được xác nhận đủ theo manifest/watermark.
- **Evaluated at**: khi bộ kiểm tra chạy và lưu kết quả.
- **Published at**: khi con trỏ serving được commit.
- **Delivered at**: khi downstream consumer xác nhận nhận/xử lý.

Nếu event ngày 09/12 tới lúc 02:30 ngày 10/12, không vì ingest muộn mà tự đẩy nó sang partition nghiệp vụ 10/12. Và không phát hành `FINAL` chỉ vì job đã chạy xong khi manifest nói nguồn còn mở.

## 4. Bất biến quan trọng nhất: người đọc chỉ thấy bản đã được duyệt

Ký hiệu:

- \(S_{b,v}\): staged snapshot v của batch b.
- \(E_{b,v,e}\): đánh giá e của đúng snapshot đó.
- \(P_{s,d}\): con trỏ hiện hành của (source s, business date d).

Một serving contract có thể viết:

\[
P_{s,d}=(b,v,e)
\quad\Longrightarrow\quad
E_{b,v,e}.\mathrm{quality\_status}
\in\mathrm{AllowedStatuses}
\]

và:

\[
\mathrm{snapshot\_id}(E_{b,v,e})
=\mathrm{snapshot\_id}(S_{b,v}).
\]

Trong bài, **AllowedStatuses = {PASS}**. `WARN` chỉ được publish nếu một **risk acceptance policy có owner và approval** chỉ rõ điều kiện. **FAIL hoặc UNKNOWN luôn bị chặn**.

Thêm ràng buộc:

1. Snapshot **bất biến** sau khi được gắn ID/version cho evaluation.
2. Con trỏ không được trỏ tới evaluation **không tồn tại** hoặc chưa hoàn tất.
3. Publication state và pointer phải **tự nhất quán sau COMMIT**.
4. Consumer chỉ đọc thông qua **serving view/pointer**, không quét staging.
5. Nếu source hoặc policy thay đổi, phát hành **evaluation/publish version mới** thay vì âm thầm sửa kết quả đã công bố.
6. Kết quả rule details và aggregate phải nhất quán trên **cùng sample denominator và scope**.
7. Khi policy yêu cầu hard gate, **chỉ một rule trọng yếu FAIL cũng chặn**, không lấy điểm trung bình cao để bỏ qua.

### 4.1. Atomic visibility khác atomic publication toàn internet

Nếu dữ liệu staging, evaluation, publication pointer và outbox đều ở **cùng PostgreSQL database**, một transaction có thể đảm bảo:

> Hoặc pointer và các dấu vết công bố cần thiết đều commit, hoặc tất cả đều rollback.

Độc giả query một **MVCC snapshot** phù hợp thấy trạng thái trước hoặc sau commit, không thấy nửa transaction.

Nhưng khi publish ra Kafka, một data warehouse khác, object storage hay API bên ngoài, **transaction DB không tự bao trùm hệ thống đó**. Khi ấy cần outbox/consumer idempotency, khả năng replay, event ordering và trạng thái delivery riêng. Đừng viết “exactly once trên mọi hệ thống” nếu thực tế chỉ có atomic commit trong một DB.

## 5. Lifecycle gợi ý cho batch controls

~~~mermaid
flowchart TD
    A["Tiếp nhận raw + source manifest"] --> B["STAGING snapshot version"]
    B --> C{"Source đã closed/sealed?"}
    C -- "Chưa" --> U["Quality UNKNOWN / provisional; không publish"]
    C -- "Rồi" --> D["Chạy rule trên snapshot bất biến"]
    D --> E["Atomic write: metrics + check details + quality summary"]
    E --> F{"Quality status"}
    F -- "FAIL" --> G["Quarantine / remediation + new snapshot"]
    F -- "UNKNOWN" --> U
    F -- "WARN" --> H{"Approved risk acceptance?"}
    H -- "Không" --> G
    H -- "Có" --> I["Publish gate"]
    F -- "PASS" --> I
    I --> J["Atomic pointer + publication state + outbox"]
    J --> K["Serving readers see approved snapshot"]
    J --> L["Relay delivers versioned event"]
    L --> M["Consumer inbox/idempotency + ack"]
    G --> N["Backfill/re-evaluate version mới"]
    U --> N
    N --> B
~~~

Điểm thiết kế ở đây là **staging là vùng nhận**, còn **serving là vùng đã được công bố**. Hai vùng không nhất thiết là hai database; quan trọng là **người dùng không có quyền hoặc không có đường query bỏ qua gate**.

### 5.1. Điều kiện chuyển trạng thái

| Từ | Sang | Điều kiện |
|---|---|---|
| RECEIVED | STAGING | Biết source, batch identity, expected scope |
| STAGING | SEALED | Manifest/watermark/row coverage đủ, snapshot được khóa version |
| STAGING | UNKNOWN | Source chưa hoàn tất hoặc thiếu thông tin chốt |
| SEALED | EVALUATING | Snapshot đã chốt, policy rõ |
| EVALUATING | PASS | Mọi hard gate đạt, rule đủ coverage, summary/details đã commit |
| EVALUATING | FAIL | Có hard gate vi phạm xác nhận được |
| EVALUATING | WARN | Không có hard fail, có finding được policy cho cảnh báo |
| EVALUATING | UNKNOWN | Lỗi chạy/thiếu reference/không đủ mẫu; không đánh PASS |
| PASS | PUBLISHED | Transaction publication gate commit, pointer đúng eval |
| PUBLISHED | SUPERSEDED | Snapshot khác được publish hợp lệ cùng scope |
| PUBLISHED | RETRACTED | Sự cố sau công bố và có quyết định rút chính thức |

Thực tế, **trục quality và trục publication** nên nằm ở hai trường hoặc bảng khác nhau thay vì ép thành một cột; bảng trên chỉ mô tả **chuyển biến workflow** để dễ hiểu.

## 6. Ví dụ chính: ba lô, bốn snapshot

Ngày nghiệp vụ là **2026-12-09** theo timezone đã thống nhất. Có ba nguồn:

- **B-A/WEB**: snapshot v1 có 6 dòng, source đã chốt.
- **B-B/STORE**: snapshot v1 có 6 dòng, source đã chốt nhưng amount có lỗi.
- **B-C/PARTNER**: snapshot v1 chỉ có 4/5 dòng vì nguồn chưa chốt; sau đó có snapshot v2 với đủ 5/5 dòng và source đã chốt.

### 6.1. Manifest nguồn

| batch | Source | Snapshot | Expected rows | Expected valid sum (VND) | Source closed? |
|---|---|---|---:|---:|---|
| **B-A** | WEB | **v1** | **6** | **1.100.000** | **Có** |
| **B-B** | STORE | **v1** | **6** | **1.600.000** | **Có** |
| **B-C** | PARTNER | **v1** | **5** | **800.000** | **Chưa** |
| **B-C** | PARTNER | **v2** | **5** | **800.000** | **Có** |

**Expected sum** chỉ có giá trị để đối soát nếu manifest được tạo từ nguồn có thẩm quyền hoặc bằng một cơ chế kiểm soát độc lập. Nếu cả manifest và bảng dữ liệu đều do cùng một phép tính sai tạo ra, hai số có thể khớp nhưng **accuracy vẫn sai**. Trong bài, giả định expected rows và expected sum đã được xác minh cho mục đích batch control.

### 6.2. Các dòng dữ liệu

| Batch/snapshot | Order | amount_vnd |
|---|---|---:|
| B-A/v1 | A101, A102, A103 | 120.000; 180.000; 240.000 |
| B-A/v1 | A104, A105, A106 | 160.000; 300.000; 100.000 |
| B-B/v1 | B201, B202, B203 | 300.000; 400.000; **NULL** |
| B-B/v1 | B204, B205, B206 | 500.000; **−50.000**; 250.000 |
| B-C/v1 | C301, C302, C303, C304 | 200.000; 120.000; 180.000; 160.000 |
| B-C/v2 | C301, C302, C303, C304, C305 | 200.000; 120.000; 180.000; 160.000; 140.000 |

B-C/v1 và B-C/v2 **chứa bốn order giống nhau** vì chúng là **hai phiên bản lịch sử của cùng lô**, không phải hai lô được phép cộng dữ liệu cùng lúc. Nếu cộng tất cả stage rows ở cả hai snapshot, sẽ đếm trùng PARTNER.

### 6.3. Bộ kiểm tra mẫu

Áp dụng policy `DQ-BATCH-V1`:

1. **SOURCE_SEALED**: nguồn đã chốt/manifest có hiệu lực.
2. **ROW_COUNT**: số record trong snapshot khớp expected count.
3. **AMOUNT_REQUIRED**: amount không NULL trên các record thuộc scope.
4. **AMOUNT_POSITIVE**: amount phải >0.
5. **CONTROL_SUM**: khi source đã chốt và amount đều hợp lệ, tổng amount khớp expected sum.
6. **KEY_UNIQUE**: business key của record không trùng trong scope đã định nghĩa.
7. **FRESHNESS**: snapshot hoàn tất trong SLA, nếu có mốc chốt/ingestion được xác minh.

Để bộ SQL ngắn và chạy được, phần demo thực thi bằng câu lệnh bốn kiểm tra chính và `SOURCE_SEALED`, còn **KEY_UNIQUE được cưỡng chế bằng PRIMARY KEY trong staging**. Trong production, cần **capture duplicate ở raw landing**, không để những dòng bị PK từ chối biến mất khỏi hồ sơ chất lượng. **FRESHNESS** được trình bày ở phần giám sát với dữ liệu timestamp/manifest; ví dụ không tự bịa SLA chưa có trong hợp đồng.

### 6.4. Kết quả tính trước

| Batch | Snapshot | Rows | NULL | Amount <=0 | Sum amount dương | Kết luận |
|---|---|---:|---:|---:|---:|---|
| **B-A** | v1 | **6/6** | 0 | 0 | **1.100.000** | **PASS** |
| **B-B** | v1 | **6/6** | **1** | **1** | **1.450.000** | **FAIL** |
| **B-C** | v1 | **4/5** | 0 | 0 | **660.000** | **UNKNOWN** vì source còn mở |
| **B-C** | v2 | **5/5** | 0 | 0 | **800.000** | **PASS** |

Lưu ý với B-B:

\[
\mathrm{sum\_positive}=300000+400000+500000+250000
=\boxed{1450000\text{ VND}}.
\]

Nếu dùng `SUM(amount_vnd)` trên mọi giá trị non-NULL, kết quả sẽ là **1.400.000** vì bao gồm số âm **−50.000**. Ở đây phép **control sum hợp lệ** được xác định là tổng các amount **dương sau validation**; nhưng vì có giá trị thiếu/âm, **không chấm CONTROL_SUM = PASS chỉ dựa vào một tổng**. Quy tắc phụ thuộc phải ghi `NOT_EVALUATED` hoặc `FAIL` theo hợp đồng, chứ không được để số tổng vô tình triệt tiêu lỗi.

Với B-C/v1, **4/5** là thực tế đang thấy, **không phải kết luận một record lỗi vĩnh viễn**: nguồn còn mở. Đưa quality về **UNKNOWN** và không publish. Khi C305 đến, tạo **v2 bất biến** và đánh giá lại.

## 7. Nguyên tắc xử lý FAIL, WARN và UNKNOWN

### 7.1. FAIL cần có bằng chứng

B-B đã được chốt, có một amount NULL và một amount âm; hard gates vi phạm rõ ràng. B-B/v1 phải **FAIL**, lưu chi tiết `record_id/rule_id/reason`, được quarantine/remediate, nhưng **không xuất hiện trong serving**.

### 7.2. UNKNOWN phải được giữ như UNKNOWN

B-C/v1 chưa chốt, nên chất lượng toàn batch **UNKNOWN**, kể cả khi tất cả bốn dòng hiện có đều dương. Không được gán PASS cho 4 dòng rồi xuất bản “80% lô” nếu hợp đồng yêu cầu **toàn bộ batch**. Một trường hợp khác: nguồn hóa đơn tham chiếu không truy vấn được; rule accuracy không thể kết luận, status cũng không thể tự thành PASS.

### 7.3. WARN chỉ được phát hành theo chính sách

Ví dụ source có lệch nhỏ về thời gian nạp nhưng dữ liệu tài chính đã đầy đủ/đối soát, policy có thể cho phép **WARN** và publish sau approval. Nhưng **không có quy tắc universal “WARN luôn được phép publish”**; đặc biệt với thanh toán/tuân thủ, có thể phải chặn.

Bài SQL **chỉ cho phép PASS** để tránh nhập nhằng. Nếu thêm WARN, cần lưu `accepted_by`, `acceptance_reason`, `expires_at`, `risk_scope` và policy version; kiểm soát cả hết hạn và revoke.

## 8. Hai giao dịch nguyên tử khác nhau

Hệ thống nên phân biệt hai mốc commit:

1. **Commit kết quả đánh giá:** ghi `evaluation summary` và **mọi check detail/evidence** cho đúng snapshot, cùng policy/version và sample counts. Nếu một phần lỗi, **không được có kết luận PASS hoàn chỉnh**.
2. **Commit công bố:** kiểm tra quality gate, đổi **active pointer**, đổi **publication state**, ghi **outbox event** trong cùng transaction. Sau commit, reader sẽ thấy **hoặc pointer cũ hoặc pointer mới**, không thấy một phần.

Khi streaming bên ngoài nhận event, đó là **bước delivery khác**. Một bài kiểm tra PASS có thể tồn tại nhiều phút trước khi publish; đó là trạng thái **PASS + NOT_PUBLISHED**, không phải lỗi logic.

### 8.1. Vì sao không bắt buộc gộp hai commit vào một transaction dài?

Không nên mở một transaction DB kéo dài **suốt lúc đọc triệu bản ghi, gọi API nguồn và chạy rule vài giờ**. Nó giữ lock/snapshot quá lâu và tăng rủi ro vận hành.

Cách hợp lý:

1. Ghi và chốt **snapshot staging bất biến**.
2. Tính chất lượng trên snapshot đã chốt; **commit đầy đủ summary/details**.
3. **Giao dịch publish ngắn** đọc evaluation đã commit, kiểm đúng snapshot/policy, cập nhật pointer và outbox.
4. Downstream chỉ truy vấn qua pointer hoặc tiêu thụ event được version hóa.

Ở bước 2→3, phải bảo đảm snapshot và evaluation **không bị sửa lén**, và publish gate **đọc lại state hiện hành**. Nếu policy mới khiến kết quả cũ hết hiệu lực, publish phải chặn hoặc yêu cầu đánh giá lại.

### 8.2. Trường hợp nào nên một transaction duy nhất?

Nếu kết quả nhỏ và batch processing chạy ngay trong một DB, có thể tính rule, ghi rows, check details và đổi pointer **trong một transaction**. Nhưng phải cân nhắc thời gian lock, isolation, số dòng và khả năng rollback. Ví dụ của bài chọn **hai commit ngắn** với bất biến immutable snapshot và **gate ở transaction cuối**.

## 9. Không cho worker cũ publish thay worker mới

Giả sử:

1. Worker W1 đọc B-C v1 khi source còn mở, định tính chất lượng.
2. Worker W2 nhận C305, tạo B-C v2 và công bố PASS.
3. W1 tỉnh lại và cố ghi `PUBLISHED` cho B-C v1.

Nếu chỉ dùng `UPDATE batch SET status = 'PUBLISHED'` mà không có guard, W1 có thể làm serving **lùi về snapshot thiếu dữ liệu**.

Một giải pháp gồm:

- **Quality gate**: v1 UNKNOWN → tuyệt đối không publish.
- **Monotonic publication generation** hoặc `expected pointer version`.
- **Transaction-scoped lock** theo (source, business_date).
- **Compare-and-swap** khi thay active pointer.
- **Unique request key** và kết quả immutable để replay không tạo event mới.
- **Recheck** snapshot/content digest/policy khi commit.
- **Consumer fencing**: event có generation; consumer bỏ qua event đến muộn nếu generation nhỏ hơn đã xử lý.

Trong SQL demo, chỉ có **một `batch_id` cho mỗi (source,day)**, nên `snapshot_version` được dùng để tăng đơn điệu. Nếu có nhiều batch cùng nguồn/ngày, phải sử dụng **publish epoch độc lập** và admission policy, không tự so version của hai batch khác nhau.

## 10. Người đọc và downstream phải dùng cùng “nguồn sự thật”

Một thiết kế sai phổ biến:

~~~text
Job ghi stage_rows ở một transaction.
Job cập nhật status=PASS ở một transaction khác.
BI đọc trực tiếp SELECT * FROM stage_rows.
Kafka consumer nhận "batch completed" trước khi publish commit.
~~~

Người dùng có thể thấy dữ liệu không đúng status và mất khả năng tái lập.

Thiết kế trong bài:

~~~text
Immutable stage_snapshot (b,v)
              │
              ▼
Versioned quality evaluation (b,v,e; policy)
              │
          PASS gate
              │
              ▼
Publication transaction:
  active_pointer(source,day) = (b,v,e)
  publication_state(b,v,e) = PUBLISHED
  outbox event = READY
              │
              ├── Serving view JOIN active_pointer
              │      → chỉ row của bản đã được phê duyệt
              │
              └── Outbox relay + consumer inbox
                     → giao nhận idempotent, có generation
~~~

**Đảm bảo đọc nhất quán**: nếu một dashboard chạy nhiều câu query độc lập ở những thời điểm khác nhau, mỗi câu có thể nhìn thấy **generation khác** sau lúc publish diễn ra; muốn một báo cáo nhất quán nhiều truy vấn, phải **ghim publication generation/snapshot** hoặc dùng transaction đọc với isolation phù hợp.

**Không suy rằng một lần query nhất quán = tất cả biểu đồ đồng thời nhất quán** nếu các biểu đồ chạy trong nhiều connection/transaction khác nhau.
## 11. PostgreSQL: thiết lập batch manifest và staging

Các ví dụ chạy trong **một session PostgreSQL** bằng các `TEMP TABLE`; không thay đổi bảng production. Thứ tự thực hành: tạo manifest/stage → đánh giá → commit summary/detail → tạo publication state/pointer/outbox → publish các snapshot PASS → truy vấn serving.

### 11.1. Manifest theo phiên bản

~~~sql
CREATE TEMP TABLE dq_demo_batch_manifest (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL
        CHECK (snapshot_version >= 1),
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    expected_rows INTEGER NOT NULL
        CHECK (expected_rows >= 0),
    expected_positive_sum_vnd NUMERIC(20,0) NOT NULL
        CHECK (expected_positive_sum_vnd >= 0),
    source_closed BOOLEAN NOT NULL,
    snapshot_id TEXT NOT NULL UNIQUE,
    PRIMARY KEY (batch_id, snapshot_version)
);

INSERT INTO dq_demo_batch_manifest
    (batch_id, snapshot_version, source_system, business_date,
     expected_rows, expected_positive_sum_vnd,
     source_closed, snapshot_id)
VALUES
('B-A',1,'WEB',DATE '2026-12-09',
 6,1100000,TRUE,'snap-A-v1'),
('B-B',1,'STORE',DATE '2026-12-09',
 6,1600000,TRUE,'snap-B-v1'),
('B-C',1,'PARTNER',DATE '2026-12-09',
 5,800000,FALSE,'snap-C-v1'),
('B-C',2,'PARTNER',DATE '2026-12-09',
 5,800000,TRUE,'snap-C-v2');
~~~

Ở đây `snapshot_id` là **mã phiên bản minh họa**, không phải hash thật. Với production, cần snapshot digest/manifest có nguồn gốc, cơ chế sealing, immutable object references và kiểm tra tính toàn vẹn khi commit. Chỉ tự đặt tên `snap-C-v2` không chứng minh nội dung thực sự bất biến.

### 11.2. Dữ liệu staging

~~~sql
CREATE TEMP TABLE dq_demo_batch_stage (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    order_id TEXT NOT NULL,
    amount_vnd BIGINT,
    customer_id TEXT NOT NULL,
    PRIMARY KEY (batch_id, snapshot_version, order_id),
    FOREIGN KEY (batch_id, snapshot_version)
        REFERENCES dq_demo_batch_manifest
            (batch_id, snapshot_version)
);

INSERT INTO dq_demo_batch_stage
    (batch_id,snapshot_version,order_id,
     amount_vnd,customer_id)
VALUES
-- B-A/WEB: sáu giá trị hợp lệ, tổng 1.100.000.
('B-A',1,'A101',120000,'CA'),
('B-A',1,'A102',180000,'CB'),
('B-A',1,'A103',240000,'CC'),
('B-A',1,'A104',160000,'CD'),
('B-A',1,'A105',300000,'CE'),
('B-A',1,'A106',100000,'CF'),

-- B-B/STORE: một amount NULL và một amount âm.
('B-B',1,'B201',300000,'CG'),
('B-B',1,'B202',400000,'CH'),
('B-B',1,'B203',NULL,'CI'),
('B-B',1,'B204',500000,'CJ'),
('B-B',1,'B205',-50000,'CK'),
('B-B',1,'B206',250000,'CL'),

-- B-C/PARTNER v1: mới có bốn record.
('B-C',1,'C301',200000,'CM'),
('B-C',1,'C302',120000,'CN'),
('B-C',1,'C303',180000,'CO'),
('B-C',1,'C304',160000,'CP'),

-- B-C/PARTNER v2: snapshot mới, đã thêm C305.
-- V1 vẫn ở nguyên trong lịch sử.
('B-C',2,'C301',200000,'CM'),
('B-C',2,'C302',120000,'CN'),
('B-C',2,'C303',180000,'CO'),
('B-C',2,'C304',160000,'CP'),
('B-C',2,'C305',140000,'CQ');
~~~

Có **21 staged rows qua bốn snapshot**: 6 + 6 + 4 + 5. Không có nghĩa hệ thống đã nhận 21 đơn phân biệt; hai phiên bản PARTNER chứa **bốn ID trùng theo lịch sử**. Với quyền đọc serving, chỉ một phiên bản của PARTNER sẽ được chọn.

**PRIMARY KEY ngăn trùng order_id trong một staged snapshot.** Nhưng nếu raw landing có hai dòng cùng ID và một dòng bị SQL INSERT từ chối, cần vẫn ghi nhận `duplicate_attempt`/quarantine raw. Một PK không thay thế kiểm soát **độ duy nhất toàn hành trình** nếu dữ liệu bị loại bỏ không có dấu vết.

### 11.3. Bất biến sealed snapshot

Bài **không UPDATE** các hàng trong manifest/stage sau khi tạo evaluation. Khi source PARTNER đến đủ, tạo **v2**, không viết thêm vào v1 rồi giữ tên v1.

Trong production, thực thi bằng phân quyền, immutable snapshot/object version, sealed marker có transaction, checksum/row-count, hoặc table design có trigger phù hợp; chính sách “không UPDATE” chỉ được nêu trong tài liệu nhưng không được cưỡng chế ở DB **chưa đủ** để bảo vệ atomic publish.

## 12. PostgreSQL: profiling theo đúng grain

Tính `received_rows`, `missing`, `nonpositive`, tổng các amount dương. Dùng `COUNT(s.order_id)` trong `LEFT JOIN` thay vì `COUNT(*)` để không vô tình đếm **một hàng NULL giả** khi snapshot trống.

~~~sql
SELECT
    m.batch_id,
    m.snapshot_version,
    m.source_system,
    m.source_closed,
    m.expected_rows,
    COUNT(s.order_id) AS received_rows,
    COUNT(s.order_id) FILTER (
        WHERE s.amount_vnd IS NULL
    ) AS missing_rows,
    COUNT(s.order_id) FILTER (
        WHERE s.amount_vnd <= 0
    ) AS nonpositive_rows,
    COALESCE(
        SUM(s.amount_vnd) FILTER (
            WHERE s.amount_vnd > 0
        ),0
    ) AS positive_sum_vnd,
    m.expected_positive_sum_vnd
FROM dq_demo_batch_manifest AS m
LEFT JOIN dq_demo_batch_stage AS s
  ON s.batch_id = m.batch_id
 AND s.snapshot_version = m.snapshot_version
GROUP BY
    m.batch_id,m.snapshot_version,m.source_system,
    m.source_closed,m.expected_rows,
    m.expected_positive_sum_vnd
ORDER BY m.batch_id,m.snapshot_version;
~~~

Kết quả:

| Batch | v | Closed | Expected/actual | NULL | Nonpositive | Positive sum / expected |
|---|---:|---|---|---:|---:|---|
| B-A | 1 | TRUE | 6 / 6 | 0 | 0 | 1.100.000 / 1.100.000 |
| B-B | 1 | TRUE | 6 / 6 | **1** | **1** | 1.450.000 / 1.600.000 |
| B-C | 1 | FALSE | 5 / 4 | 0 | 0 | 660.000 / 800.000 |
| B-C | 2 | TRUE | 5 / 5 | 0 | 0 | 800.000 / 800.000 |

Ở mức batch, `missing_rows=0` **không đồng nghĩa completeness đủ**: C/v1 có bốn dòng hiện diện đều đủ amount, nhưng còn **thiếu một record dự kiến**. Cần theo dõi **record coverage** và **field completeness** song song.

### 12.1. Vì sao có thể không so control sum khi input invalid?

B-B có amount NULL và âm. Một control sum tính trên những dòng hợp lệ là **1.450.000**, khác expected **1.600.000**. Đây là bằng chứng hỗ trợ, nhưng rule **CONTROL_SUM theo policy** chỉ được chấm sau các điều kiện tiền đề: nguồn chốt, đủ row và mọi amount hợp lệ. Khi thiếu tiền đề, chọn `NOT_EVALUATED` với reason; các rule `AMOUNT_REQUIRED` và `AMOUNT_POSITIVE` vẫn **FAIL**. Điều này tránh tính cùng lỗi đầu vào thành nhiều “lỗi độc lập” khi chấm điểm.

Không vì `CONTROL_SUM=NOT_EVALUATED` mà đánh B-B là UNKNOWN; **hai hard gates đã FAIL rõ ràng** và source đã chốt, nên **overall = FAIL**.

## 13. PostgreSQL: lưu quality summary và check details nguyên tử

Định nghĩa evaluation cho đúng snapshot và policy; không ghi đè kết quả lần đánh giá cũ khi chính sách thay đổi.

### 13.1. Bảng kết quả

~~~sql
CREATE TEMP TABLE dq_demo_quality_evaluation (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL
        CHECK (evaluation_version >= 1),
    evaluated_snapshot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL
        CHECK (evaluation_state IN ('FINAL','PROVISIONAL')),
    quality_status TEXT NOT NULL
        CHECK (quality_status IN ('PASS','WARN','FAIL','UNKNOWN')),
    expected_rows INTEGER NOT NULL,
    received_rows INTEGER NOT NULL,
    missing_rows INTEGER NOT NULL,
    nonpositive_rows INTEGER NOT NULL,
    positive_sum_vnd NUMERIC(20,0) NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    PRIMARY KEY (batch_id,snapshot_version,evaluation_version),
    FOREIGN KEY (batch_id,snapshot_version)
        REFERENCES dq_demo_batch_manifest
            (batch_id,snapshot_version),
    CHECK (
        (evaluation_state = 'PROVISIONAL'
         AND quality_status = 'UNKNOWN')
        OR
        (evaluation_state = 'FINAL'
         AND quality_status IN ('PASS','WARN','FAIL'))
    )
);

CREATE TEMP TABLE dq_demo_quality_check (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    rule_id TEXT NOT NULL,
    outcome TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','UNKNOWN','NOT_EVALUATED'
        )),
    reason_code TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,snapshot_version,evaluation_version,rule_id
    ),
    FOREIGN KEY (
        batch_id,snapshot_version,evaluation_version
    ) REFERENCES dq_demo_quality_evaluation (
        batch_id,snapshot_version,evaluation_version
    )
);
~~~

**Không xem các CHECK của ví dụ là đủ bảo đảm production:** chúng không tự cưỡng chế *số rule bắt buộc* hoặc tổng hợp quality từ mọi detail. Cần **evaluation manifest**, `rule_catalog_version`, ràng buộc/quy trình commit và điều kiện publish xác minh coverage. Phần ví dụ chạy năm rule cho mỗi snapshot để dễ kiểm.

### 13.2. Một transaction cho cả summary và details

~~~sql
BEGIN;

-- 1. Tính profile và lưu quality summary.
WITH prof AS (
    SELECT
        m.batch_id,m.snapshot_version,
        m.snapshot_id,m.source_closed,
        m.expected_rows,m.expected_positive_sum_vnd,
        COUNT(s.order_id)::INTEGER
            AS received_rows,
        COUNT(s.order_id) FILTER (
            WHERE s.amount_vnd IS NULL
        )::INTEGER AS missing_rows,
        COUNT(s.order_id) FILTER (
            WHERE s.amount_vnd <= 0
        )::INTEGER AS nonpositive_rows,
        COALESCE(
            SUM(s.amount_vnd) FILTER (
                WHERE s.amount_vnd > 0
            ),0
        ) AS positive_sum_vnd
    FROM dq_demo_batch_manifest AS m
    LEFT JOIN dq_demo_batch_stage AS s
      ON s.batch_id = m.batch_id
     AND s.snapshot_version = m.snapshot_version
    GROUP BY
        m.batch_id,m.snapshot_version,m.snapshot_id,
        m.source_closed,m.expected_rows,
        m.expected_positive_sum_vnd
)
INSERT INTO dq_demo_quality_evaluation (
    batch_id,snapshot_version,evaluation_version,
    evaluated_snapshot_id,policy_version,
    evaluation_state,quality_status,
    expected_rows,received_rows,missing_rows,
    nonpositive_rows,positive_sum_vnd
)
SELECT
    batch_id,snapshot_version,1,
    snapshot_id,'DQ-BATCH-V1',
    CASE
        WHEN source_closed THEN 'FINAL'
        ELSE 'PROVISIONAL'
    END,
    CASE
        WHEN NOT source_closed THEN 'UNKNOWN'
        WHEN received_rows <> expected_rows
          OR missing_rows > 0
          OR nonpositive_rows > 0
          OR positive_sum_vnd <> expected_positive_sum_vnd
            THEN 'FAIL'
        ELSE 'PASS'
    END,
    expected_rows,received_rows,missing_rows,
    nonpositive_rows,positive_sum_vnd
FROM prof;

-- 2. Trong cùng transaction, lưu từng rule.
INSERT INTO dq_demo_quality_check (
    batch_id,snapshot_version,evaluation_version,
    rule_id,outcome,reason_code
)
SELECT
    e.batch_id,e.snapshot_version,e.evaluation_version,
    r.rule_id,r.outcome,r.reason_code
FROM dq_demo_quality_evaluation AS e
JOIN dq_demo_batch_manifest AS m
  ON m.batch_id=e.batch_id
 AND m.snapshot_version=e.snapshot_version
CROSS JOIN LATERAL (
    VALUES
    (
        'SOURCE_SEALED',
        CASE WHEN m.source_closed
             THEN 'PASS' ELSE 'UNKNOWN' END,
        CASE WHEN m.source_closed
             THEN 'MANIFEST_CLOSED'
             ELSE 'SOURCE_STILL_OPEN' END
    ),
    (
        'ROW_COUNT',
        CASE
            WHEN NOT m.source_closed
                THEN 'NOT_EVALUATED'
            WHEN e.received_rows = e.expected_rows
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'EXPECTED_VS_RECEIVED'
    ),
    (
        'AMOUNT_REQUIRED',
        CASE
            WHEN e.received_rows = 0
                THEN 'NOT_EVALUATED'
            WHEN e.missing_rows = 0
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'NULL_AMOUNT_COUNT'
    ),
    (
        'AMOUNT_POSITIVE',
        CASE
            WHEN e.received_rows = 0
                THEN 'NOT_EVALUATED'
            WHEN e.nonpositive_rows = 0
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'NONPOSITIVE_AMOUNT_COUNT'
    ),
    (
        'CONTROL_SUM',
        CASE
            WHEN NOT m.source_closed
              OR e.received_rows <> e.expected_rows
              OR e.missing_rows > 0
              OR e.nonpositive_rows > 0
                THEN 'NOT_EVALUATED'
            WHEN e.positive_sum_vnd =
                 m.expected_positive_sum_vnd
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'VALID_AMOUNT_SUM_VS_MANIFEST'
    )
) AS r(rule_id,outcome,reason_code);

COMMIT;
~~~

**Đây là một commit cho hai bảng kết quả.** Nếu `INSERT dq_demo_quality_check` bị lỗi, transaction không thể commit một `quality_status=PASS` thiếu check details. Ở production, cần thêm kiểm tra **đủ mọi rule bắt buộc** trước COMMIT, nhất là khi một bước thực thi bị skip hoặc service phụ chết.

**Khi retry** cùng snapshot và `evaluation_version=1`, khóa PK sẽ ngăn tạo evaluation trùng. Một API sản xuất nên đọc lại **kết quả đã commit** nếu request ID/payload trùng, hoặc tạo evaluation version mới có căn cứ; không dùng `ON CONFLICT DO NOTHING` rồi tự công bố PASS khi nội dung input đã đổi.

### 13.3. Kiểm tra kết quả đã commit

~~~sql
SELECT
    batch_id,snapshot_version,
    evaluated_snapshot_id,policy_version,
    evaluation_state,quality_status,
    expected_rows,received_rows,
    missing_rows,nonpositive_rows,
    positive_sum_vnd
FROM dq_demo_quality_evaluation
ORDER BY batch_id,snapshot_version;
~~~

| Batch | v | Eval state | Quality | Received | Missing | Nonpositive | Positive sum |
|---|---:|---|---|---:|---:|---:|---:|
| B-A | 1 | FINAL | **PASS** | 6 | 0 | 0 | **1.100.000** |
| B-B | 1 | FINAL | **FAIL** | 6 | 1 | 1 | **1.450.000** |
| B-C | 1 | PROVISIONAL | **UNKNOWN** | 4 | 0 | 0 | **660.000** |
| B-C | 2 | FINAL | **PASS** | 5 | 0 | 0 | **800.000** |

Kết quả khác nhau **do version input**, không phải vì ta gán trạng thái tùy tiện theo thời gian.

### 13.4. Check details cho B-B và B-C/v1

~~~sql
SELECT batch_id,snapshot_version,
       rule_id,outcome,reason_code
FROM dq_demo_quality_check
WHERE batch_id IN ('B-B','B-C')
ORDER BY batch_id,snapshot_version,rule_id;
~~~

Diễn giải:

- **B-B/v1**: SOURCE_SEALED PASS, ROW_COUNT PASS, AMOUNT_REQUIRED **FAIL**, AMOUNT_POSITIVE **FAIL**, CONTROL_SUM **NOT_EVALUATED** vì tiền đề không đạt.
- **B-C/v1**: SOURCE_SEALED **UNKNOWN**, ROW_COUNT **NOT_EVALUATED** vì nguồn chưa đóng, AMOUNT_REQUIRED PASS và AMOUNT_POSITIVE PASS trên 4 dòng đã thấy, CONTROL_SUM **NOT_EVALUATED**.
- **B-C/v2**: cả năm rule **PASS**.

Đây là ví dụ về **“PASS ở một rule” không đồng nghĩa “PASS ở cả batch”**. Cần nhìn kết quả tổng có độ phủ và dependency.

## 14. Kiểm tra tính đầy đủ của kết quả trước publish

Nếu catalog yêu cầu 5 rule/snapshot, mỗi evaluation cần **đúng 5 check details**, không có `UNKNOWN/NOT_EVALUATED` khi công bố PASS theo policy này.

~~~sql
SELECT
    e.batch_id,e.snapshot_version,
    e.quality_status,
    COUNT(c.rule_id) AS detail_count,
    COUNT(c.rule_id) FILTER (
        WHERE c.outcome = 'FAIL'
    ) AS failed_checks,
    COUNT(c.rule_id) FILTER (
        WHERE c.outcome IN (
            'UNKNOWN','NOT_EVALUATED'
        )
    ) AS unresolved_checks,
    CASE
        WHEN e.quality_status = 'PASS'
         AND e.evaluation_state = 'FINAL'
         AND COUNT(c.rule_id) = 5
         AND COUNT(c.rule_id) FILTER (
             WHERE c.outcome <> 'PASS'
         ) = 0
            THEN TRUE
        ELSE FALSE
    END AS quality_gate_complete
FROM dq_demo_quality_evaluation AS e
LEFT JOIN dq_demo_quality_check AS c
  ON c.batch_id=e.batch_id
 AND c.snapshot_version=e.snapshot_version
 AND c.evaluation_version=e.evaluation_version
GROUP BY
    e.batch_id,e.snapshot_version,e.quality_status,
    e.evaluation_state
ORDER BY e.batch_id,e.snapshot_version;
~~~

Kết quả `quality_gate_complete` chỉ TRUE cho **B-A/v1** và **B-C/v2**.

**Giới hạn rõ ràng:** `COUNT=5` tự nó không chứng minh đủ **đúng năm rule** nếu cùng catalog có rule bị thay hoặc thiếu; bảng demo dùng danh mục cố định và PRIMARY KEY `rule_id`. Production nên so `expected_rule_manifest` bằng **anti-join** để thấy quy tắc nào thiếu và `policy_version` có còn được phê duyệt hay không.

## 15. PostgreSQL: trạng thái công bố, active pointer và outbox

Sau khi có evaluation, tạo trạng thái **NOT_PUBLISHED** cho từng evaluation, cùng bảng active pointer cho mỗi scope và event outbox phục vụ downstream.

### 15.1. Bảng trạng thái công bố

~~~sql
CREATE TEMP TABLE dq_demo_release_state (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    publication_status TEXT NOT NULL
        CHECK (publication_status IN (
            'NOT_PUBLISHED','PUBLISHED',
            'SUPERSEDED','RETRACTED'
        )),
    PRIMARY KEY (
        batch_id,snapshot_version,evaluation_version
    ),
    FOREIGN KEY (
        batch_id,snapshot_version,evaluation_version
    ) REFERENCES dq_demo_quality_evaluation (
        batch_id,snapshot_version,evaluation_version
    )
);

INSERT INTO dq_demo_release_state (
    batch_id,snapshot_version,evaluation_version,
    publication_status
)
SELECT
    batch_id,snapshot_version,evaluation_version,
    'NOT_PUBLISHED'
FROM dq_demo_quality_evaluation;
~~~

Quality result đã commit nhưng vẫn **NOT_PUBLISHED**. Đây là trạng thái hợp lệ, không phải dữ liệu bị lỗi.

### 15.2. Active publication pointer

~~~sql
CREATE TEMP TABLE dq_demo_active_pointer (
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    publish_generation INTEGER NOT NULL
        CHECK (publish_generation >= 1),
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_system,business_date),
    FOREIGN KEY (
        batch_id,snapshot_version,evaluation_version
    ) REFERENCES dq_demo_quality_evaluation (
        batch_id,snapshot_version,evaluation_version
    )
);
~~~

**Một source/ngày chỉ có một pointer hiện hành**. Bảng này không chứa các hàng nghiệp vụ; nó xác định **snapshot nào được reader cho phép thấy**. Foreign key bảo đảm evaluation tồn tại, nhưng riêng FK chưa bảo đảm evaluation đó PASS: publication function bên dưới thực hiện quality gate và điều kiện phiên bản.

### 15.3. Transactional outbox

~~~sql
CREATE TEMP TABLE dq_demo_publish_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_key TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL
        CHECK (event_type IN (
            'BATCH_PUBLISHED','BATCH_RETRACTED'
        )),
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    publish_generation INTEGER NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    delivered_at TIMESTAMPTZ,
    UNIQUE (
        source_system,business_date,publish_generation
    )
);
~~~

Đây là **outbox trong cùng PostgreSQL transaction với pointer**. Relay/broker nằm ngoài transaction; consumer phải xử lý event trùng dựa trên `event_key`, và bảo vệ thứ tự bằng `publish_generation`.

## 16. PostgreSQL: publish với quality gate và idempotency

Để có thể thử với B-A và B-C, phần này dùng một function được tạo trong schema session `pg_temp`. Nó thực hiện:

1. Đọc evaluation và manifest **đúng batch/snapshot/eval**.
2. Chỉ cho phép `FINAL + PASS + source_closed + snapshot_id khớp + policy_version`.
3. Kiểm đủ 5 rule có `PASS`, không chỉ tin một chuỗi quality status.
4. Khóa logic theo `(source_system,business_date)` cho các writer phối hợp.
5. Nếu pointer đã trỏ đúng target, trả `ALREADY_PUBLISHED`, **không tạo thêm event**.
6. Không cho version cũ ghi đè version mới (trong phạm vi **một batch trên source/ngày** của demo).
7. Thay pointer, đổi publication state và ghi outbox **trong cùng transaction**.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.publish_approved_batch(
    p_batch_id TEXT,
    p_snapshot_version INTEGER,
    p_evaluation_version INTEGER
)
RETURNS TEXT
LANGUAGE plpgsql
AS $function$
DECLARE
    v_target RECORD;
    v_previous RECORD;
    v_existing BOOLEAN;
    v_generation INTEGER;
    v_rows INTEGER;
BEGIN
    SELECT
        e.batch_id,e.snapshot_version,e.evaluation_version,
        e.quality_status,e.evaluation_state,
        e.policy_version,e.evaluated_snapshot_id,
        m.source_system,m.business_date,
        m.source_closed,m.snapshot_id
    INTO v_target
    FROM dq_demo_quality_evaluation AS e
    JOIN dq_demo_batch_manifest AS m
      ON m.batch_id=e.batch_id
     AND m.snapshot_version=e.snapshot_version
    WHERE e.batch_id = p_batch_id
      AND e.snapshot_version = p_snapshot_version
      AND e.evaluation_version = p_evaluation_version;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Evaluation not found for batch % version % eval %',
            p_batch_id,p_snapshot_version,p_evaluation_version;
    END IF;

    IF v_target.quality_status <> 'PASS'
       OR v_target.evaluation_state <> 'FINAL'
       OR NOT v_target.source_closed
       OR v_target.snapshot_id <>
          v_target.evaluated_snapshot_id
       OR v_target.policy_version <> 'DQ-BATCH-V1'
    THEN
        RAISE EXCEPTION
            'Quality gate rejects batch % snapshot %',
            p_batch_id,p_snapshot_version;
    END IF;

    IF (
        SELECT COUNT(*)
        FROM dq_demo_quality_check AS c
        WHERE c.batch_id=p_batch_id
          AND c.snapshot_version=p_snapshot_version
          AND c.evaluation_version=p_evaluation_version
    ) <> 5
    OR EXISTS (
        SELECT 1
        FROM dq_demo_quality_check AS c
        WHERE c.batch_id=p_batch_id
          AND c.snapshot_version=p_snapshot_version
          AND c.evaluation_version=p_evaluation_version
          AND c.outcome <> 'PASS'
    )
    THEN
        RAISE EXCEPTION
            'Evaluation detail coverage is incomplete';
    END IF;

    -- Các writer phải dùng cùng lock protocol.
    -- Production có thể dùng control-scope row lock
    -- và publication_epoch thay cho hash lock.
    PERFORM pg_advisory_xact_lock(
        hashtextextended(
            v_target.source_system || '|' ||
            v_target.business_date::TEXT, 0
        )
    );

    SELECT *
    INTO v_previous
    FROM dq_demo_active_pointer
    WHERE source_system = v_target.source_system
      AND business_date = v_target.business_date
    FOR UPDATE;

    v_existing := FOUND;

    IF v_existing THEN
        IF v_previous.batch_id=p_batch_id
           AND v_previous.snapshot_version=p_snapshot_version
           AND v_previous.evaluation_version=p_evaluation_version
        THEN
            RETURN 'ALREADY_PUBLISHED';
        END IF;

        -- GIỚI HẠN DEMO: một batch_id/source/day,
        -- snapshot_version tăng dần.
        IF v_previous.batch_id <> p_batch_id
           OR v_previous.snapshot_version >= p_snapshot_version
        THEN
            RAISE EXCEPTION
                'Stale or different-batch publication conflict';
        END IF;

        v_generation := v_previous.publish_generation+1;

        UPDATE dq_demo_release_state
        SET publication_status='SUPERSEDED'
        WHERE batch_id=v_previous.batch_id
          AND snapshot_version=v_previous.snapshot_version
          AND evaluation_version=v_previous.evaluation_version
          AND publication_status='PUBLISHED';
    ELSE
        v_generation := 1;
    END IF;

    INSERT INTO dq_demo_active_pointer (
        source_system,business_date,batch_id,
        snapshot_version,evaluation_version,
        publish_generation,published_at
    )
    VALUES (
        v_target.source_system,v_target.business_date,
        p_batch_id,p_snapshot_version,p_evaluation_version,
        v_generation,clock_timestamp()
    )
    ON CONFLICT (source_system,business_date)
    DO UPDATE SET
        batch_id=EXCLUDED.batch_id,
        snapshot_version=EXCLUDED.snapshot_version,
        evaluation_version=EXCLUDED.evaluation_version,
        publish_generation=EXCLUDED.publish_generation,
        published_at=EXCLUDED.published_at
    WHERE dq_demo_active_pointer.publish_generation
        = EXCLUDED.publish_generation-1;

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION
            'Pointer CAS failed: concurrent publication';
    END IF;

    UPDATE dq_demo_release_state
    SET publication_status='PUBLISHED'
    WHERE batch_id=p_batch_id
      AND snapshot_version=p_snapshot_version
      AND evaluation_version=p_evaluation_version
      AND publication_status='NOT_PUBLISHED';

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION
            'Release state transition rejected';
    END IF;

    INSERT INTO dq_demo_publish_outbox (
        event_key,event_type,
        source_system,business_date,
        batch_id,snapshot_version,evaluation_version,
        publish_generation,payload
    )
    VALUES (
        v_target.source_system || '|' ||
          v_target.business_date::TEXT || '|' ||
          p_batch_id || '|' ||
          p_snapshot_version::TEXT || '|' ||
          p_evaluation_version::TEXT || '|' ||
          v_generation::TEXT,
        'BATCH_PUBLISHED',
        v_target.source_system,v_target.business_date,
        p_batch_id,p_snapshot_version,p_evaluation_version,
        v_generation,
        jsonb_build_object(
            'batch_id',p_batch_id,
            'snapshot_version',p_snapshot_version,
            'evaluation_version',p_evaluation_version,
            'quality_status','PASS',
            'publish_generation',v_generation
        )
    );

    RETURN 'PUBLISHED';
END;
$function$;
~~~

**Giới hạn concurrency:** advisory lock sử dụng khóa hash và chỉ điều phối những writer **cùng tuân thủ giao thức**; nó không phải cơ chế phân quyền/chống bypass. Trong production cần **role permissions**, bắt mọi publication đi qua procedure/transaction đã duyệt và kiểm soát phạm vi khóa không va chạm ngữ nghĩa. Unique/foreign keys và điều kiện CAS là hàng rào dữ liệu bổ sung.

**Giới hạn freshness của policy:** function hard-code `DQ-BATCH-V1` cho demo; production cần tra `active_policy_version` có hiệu lực theo scope/time, sau đó kiểm tra evaluation được phép công bố. Một evaluation PASS theo policy đã bị thu hồi không nên được publish chỉ vì có chữ PASS.

### 16.1. Công bố B-A và B-C/v2

Chạy hai transaction ngắn:

~~~sql
BEGIN;
SELECT pg_temp.publish_approved_batch(
    'B-A',1,1
) AS result;
COMMIT;

BEGIN;
SELECT pg_temp.publish_approved_batch(
    'B-C',2,1
) AS result;
COMMIT;
~~~

Mỗi lần trả `PUBLISHED`. Không có giao dịch nào cho B-B hoặc B-C/v1 vì chúng không đạt gate.

**Thử publish FAIL/UNKNOWN một cách an toàn:** có thể xem cột `can_publish` sau, thay vì cố ý tạo exception giữa script mẫu:

~~~sql
SELECT
    batch_id,snapshot_version,quality_status,
    evaluation_state,
    (
        quality_status='PASS'
        AND evaluation_state='FINAL'
    ) AS can_publish_precheck
FROM dq_demo_quality_evaluation
ORDER BY batch_id,snapshot_version;
~~~

B-A/v1 và B-C/v2 trả TRUE; B-B/v1 và B-C/v1 trả FALSE. Đây chỉ là **precheck UI**, transaction function còn xác minh manifest, policy, details, pointer và state.

### 16.2. Retry sau khi commit

Giả sử client không nhận phản hồi của lần publish B-A do timeout và gọi lại:

~~~sql
BEGIN;
SELECT pg_temp.publish_approved_batch(
    'B-A',1,1
) AS retry_result;
COMMIT;
~~~

Kết quả là **`ALREADY_PUBLISHED`**. Outbox không có event thứ hai, pointer không tăng generation, vì chính target vẫn đang active.

Nếu đã có một snapshot mới hơn được công bố, retry target cũ sẽ **bị từ chối**, không thể âm thầm quay về dữ liệu cũ. Đây là **fencing bằng phiên bản**, khác với việc chấp nhận mọi retry vô điều kiện.

## 17. Serving view: đọc đúng snapshot đã được công bố

Tạo một view đọc qua **active pointer**; guard lại evaluation `PASS` và release state `PUBLISHED` để phòng một phần lỗi cấu hình/quyền.

~~~sql
CREATE TEMP VIEW dq_demo_batch_serving AS
SELECT
    p.source_system,p.business_date,
    p.batch_id,p.snapshot_version,
    p.evaluation_version,p.publish_generation,
    s.order_id,s.customer_id,s.amount_vnd
FROM dq_demo_active_pointer AS p
JOIN dq_demo_quality_evaluation AS e
  ON e.batch_id=p.batch_id
 AND e.snapshot_version=p.snapshot_version
 AND e.evaluation_version=p.evaluation_version
JOIN dq_demo_release_state AS r
  ON r.batch_id=e.batch_id
 AND r.snapshot_version=e.snapshot_version
 AND r.evaluation_version=e.evaluation_version
JOIN dq_demo_batch_stage AS s
  ON s.batch_id=p.batch_id
 AND s.snapshot_version=p.snapshot_version
WHERE e.quality_status = 'PASS'
  AND e.evaluation_state = 'FINAL'
  AND r.publication_status = 'PUBLISHED';

SELECT
    source_system,business_date,
    COUNT(*) AS published_rows,
    SUM(amount_vnd) AS published_amount_vnd
FROM dq_demo_batch_serving
GROUP BY source_system,business_date
ORDER BY source_system;
~~~

Kết quả sau khi publish B-A và B-C/v2:

| Source | Business date | Published rows | Published amount (VND) |
|---|---|---:|---:|
| **PARTNER** | 2026-12-09 | **5** | **800.000** |
| **WEB** | 2026-12-09 | **6** | **1.100.000** |
| **Tổng** | | **11** | **1.900.000** |

Không có STORE. B-B vẫn tồn tại trong staging/evaluation để xử lý và điều tra, **không bị xóa**. B-C/v1 vẫn tồn tại như lịch sử, **không được cộng hai lần**.

### 17.1. Kiểm tra pointer, release state và outbox

~~~sql
SELECT
    source_system,business_date,batch_id,
    snapshot_version,evaluation_version,
    publish_generation
FROM dq_demo_active_pointer
ORDER BY source_system;

SELECT
    batch_id,snapshot_version,
    publication_status
FROM dq_demo_release_state
ORDER BY batch_id,snapshot_version;

SELECT
    event_type,source_system,batch_id,
    snapshot_version,publish_generation,
    delivered_at
FROM dq_demo_publish_outbox
ORDER BY outbox_id;
~~~

Kết quả:

- `active_pointer`: **2 dòng** — WEB/B-A/v1/generation 1 và PARTNER/B-C/v2/generation 1.
- `release_state`: **2 PUBLISHED**, **2 NOT_PUBLISHED** (B-B/v1 và B-C/v1).
- `outbox`: **2 BATCH_PUBLISHED events**, `delivered_at=NULL` vì relay ngoài DB chưa được chạy.

**`delivered_at=NULL` không nghĩa publish trong DB thất bại.** Nó nghĩa delivery ngoài DB chưa xác nhận. Nếu downstream chỉ đọc serving view cùng DB, nó đã có thể thấy dữ liệu approved.

### 17.2. Đếm đúng số lô và số snapshot

- **3 business batches**: B-A, B-B, B-C.
- **4 staged snapshots**: A/v1, B/v1, C/v1, C/v2.
- **4 evaluations**: mỗi staged snapshot một evaluation version 1 trong demo.
- **2 published scopes**: WEB/day và PARTNER/day.
- **11 serving rows**: 6 WEB + 5 PARTNER.
- **2 outbox publication events**.
- **0 STORE serving rows**, vì B-B quality FAIL.

Không gọi `2/4=50%` là “tỷ lệ batch được publish” nếu grain muốn đo **business batch**: 4 là snapshot evaluations, còn số business batches là 3. Định nghĩa tỷ lệ theo **batch**, **snapshot**, **scope** hay **publication attempt** trước khi tính KPI.

## 18. Vì sao không lấy trạng thái trực tiếp từ một row trong bảng đích?

Một anti-pattern:

~~~sql
-- Anti-pattern: ghi thẳng vào bảng serving
-- trước khi đủ điều kiện kiểm soát.
INSERT INTO production_orders (...)
SELECT ... FROM staging_orders;

-- Chạy quality checks sau đó.
UPDATE batch_status
SET quality_status = 'FAIL'
WHERE batch_id = 'B-B';
~~~

Nếu insert đã commit, reader có thể nhìn thấy B-B trong khoảng giữa. Khi status FAIL, việc xóa dữ liệu có thể **mất dấu vết** hoặc đụng các report downstream đã đọc.

Một anti-pattern khác:

~~~sql
-- Không bảo vệ version hoặc current state:
UPDATE batch_status
SET quality_status='PASS'
WHERE batch_id='B-C';
~~~

Nếu W1 đang kiểm tra v1 rồi W2 đã publish v2, một UPDATE chung theo batch_id có thể **đóng dấu PASS sai snapshot**.

**Sửa thiết kế:**

1. Ghi vào **staging immutable** (không cho reader production đọc).
2. Gắn **evaluation vào snapshot key + policy**.
3. Publish bằng **một pointer có version và quality gate**.
4. Reader luôn join qua pointer hoặc đọc materialization được **swap atomically**.
5. Không xóa evidence của FAIL/UNKNOWN để biến báo cáo thành “sạch”.

### 18.1. Nếu cần materialize dữ liệu serving thay vì dùng view

Với dữ liệu khối lượng lớn, có thể cần bảng/tệp vật lý ở lớp serving:

- Ghi dữ liệu vào **bản materialized version mới chưa active** (ví dụ partition/table/object prefix theo version).
- Đảm bảo **row counts, checksum, schema, manifest, quality PASS** trên **đúng bản vật lý** sẽ phục vụ.
- Dùng một **atomic pointer/manifest swap** hoặc transaction ngắn để chuyển reader sang version mới.
- Giữ version cũ cho rollback/restatement theo retention.
- Nếu object storage không có atomic rename/transaction trên mọi object, dùng **immutable objects + một manifest/pointer duy nhất** được cập nhật theo cơ chế nhất quán, không expose danh sách file đang ghi dở.
- Với dữ liệu tham chiếu nhiều bảng, mọi pointer liên quan cần cùng **publication generation/transaction boundary** hoặc một snapshot catalog chung.

**Không gọi `INSERT từng chunk rồi UPDATE status ở cuối` là atomic** nếu reader có thể truy cập các chunk trước khi status đổi. Điều quyết định là **đường đọc production có bị gate bởi một tham chiếu committed hay không**.
## 19. Thất bại giữa chừng: điều gì được phép tồn tại sau crash?

Không có pipeline thực tế nào tránh được mọi timeout, process crash hoặc đứt mạng. Thiết kế an toàn là định nghĩa **điều kiện phục hồi** cho từng thời điểm lỗi.

| Thời điểm lỗi | Trạng thái có thể đã commit | Hành vi phục hồi |
|---|---|---|
| Khi đang nhận từng chunk của source | Có staging/manifest **chưa sealed**, chưa có quality PASS | Giữ UNKNOWN/IN_PROGRESS, không publish |
| Khi tính rule trên snapshot | Chưa có evaluation được commit | Retry evaluation với snapshot/version y hệt hoặc tạo attempt khác |
| Giữa INSERT summary và INSERT check details trong **cùng transaction** | Không có **partial committed result** | ROLLBACK, retry theo idempotency |
| Sau commit evaluation nhưng trước publish | **PASS + NOT_PUBLISHED** hợp lệ | Publish retry sau khi gate kiểm lại |
| Giữa pointer update và outbox insert **trong cùng transaction** | Không có pointer “nửa commit” | Transaction rollback toàn bộ; retry |
| Sau commit publish nhưng client bị timeout | Pointer và outbox **đã tồn tại** | Retry trả ALREADY_PUBLISHED, không nhân đôi event |
| Sau commit outbox nhưng relay chưa publish | Pointer active, event vẫn pending | Relay retry, đo outbox lag |
| Relay publish thành công nhưng crash trước khi đánh delivered | Có thể có message trùng | Consumer inbox/dedupe theo event key |
| Consumer xử lý rồi ACK thất bại | Consumer có thể thấy cùng event nhiều lần | Idempotent apply trên khóa event |
| Snapshot tốt bị phát hiện lỗi hậu kiểm | Đã từng PUBLISHED, cần quyết định rút | RETRACT/SUPERSEDE có event, backfill/restate |
| Worker cũ tỉnh sau khi snapshot mới active | Pointer/generation đã tiến | Stale write bị chặn bởi gate/CAS/epoch |

**Không gắn PASS cho một evaluation mà tính rule chưa hoàn tất.** Trường hợp không đủ chứng cứ cần `UNKNOWN`, `FAILED_TO_EXECUTE`, `PROVISIONAL` hoặc trạng thái pipeline tương ứng, theo contract; không đồng nghĩa `quality FAIL` nếu bản thân dữ liệu chưa thể kết luận.

### 19.1. Data correction sau publish

Giả sử B-A đã PUBLISHED rồi phát hiện một hóa đơn chưa khớp:

1. **Đóng băng evidence**: active pointer, evaluation, snapshot, nguồn tham chiếu, reports đã sử dụng.
2. Xác định độ nghiêm trọng và phạm vi ảnh hưởng.
3. Nếu có rủi ro cao, **rút quyền phục vụ phiên bản** bằng transaction cập nhật pointer/release state và event `BATCH_RETRACTED`; không xóa audit evaluation cũ.
4. Dựng **snapshot mới** từ raw/correction có version; chạy lại rule theo policy hợp lệ.
5. Khi PASS và được duyệt, publish phiên bản mới, supersede phiên bản cũ.
6. Phát event bù trừ/backfill để downstream refresh; kiểm tra các consumer đã phản ánh đúng.
7. Nếu báo cáo đã công bố, có thể cần **restatement** có `supersedes_report_id`.

**Không UPDATE quality status đã công bố từ PASS thành FAIL không có phiên bản.** Kết luận trước đây là điều đã được quyết định theo evidence/policy **tại thời điểm đó**; phải lưu **finding mới, invalidation event, review decision và trạng thái công bố mới** để tái lập timeline.

### 19.2. Khi chính sách quality thay đổi

Cùng snapshot B-A v1 có thể được đánh giá lần đầu theo `DQ-BATCH-V1`, rồi đánh giá lại theo `DQ-BATCH-V2` vì thêm rule. Nên tạo:

~~~text
(B-A, snapshot v1, evaluation v1, policy DQ-BATCH-V1) → PASS
(B-A, snapshot v1, evaluation v2, policy DQ-BATCH-V2) → FAIL
~~~

Việc cập nhật **active evaluation pointer** cần quy trình quản trị riêng: nếu V2 có hiệu lực từ ngày nào, có ảnh hưởng hồi tố không, và có cần retract dữ liệu đã công bố theo V1 không? Ví dụ publish function ở mục 16 chỉ cho tăng `snapshot_version` cho **một batch/source/day**; nó **không hỗ trợ đổi evaluation trên cùng snapshot**. Production phải dùng **publication generation/expected current pointer token** để quản lý ca này, không tự sửa hàm thành “cho phép mọi eval version lớn hơn” mà thiếu kiểm tra policy và sự phê duyệt.

## 20. Java 17: mô phỏng quality gate và publication state

Chương trình tự chứa sau dùng **Java 17**, không cần thư viện ngoài JDK. Nó tạo cùng bốn snapshot, tính số dòng/NULL/amount không dương/tổng amount dương, đánh giá PASS/FAIL/UNKNOWN và mô phỏng việc publish.

Mô hình giữ riêng:

- `Snapshot`: input bất biến theo batch/version.
- `Evaluation`: quality status trên đúng snapshot.
- `ReleaseStatus`: NOT_PUBLISHED, PUBLISHED, SUPERSEDED.
- `Pointer`: source/day đang dùng batch version nào, generation bao nhiêu.
- `OutboxEvent`: một thông báo phát hành theo generation.

**Quan trọng:** ví dụ dùng `synchronized` và `Map` trong một JVM để giải thích logic. Nó **không có crash durability/atomicity như PostgreSQL**; nếu process chết giữa nhiều phép `put`, trạng thái có thể mất hoặc bị lệch. Trong production phải thực hiện publication state/pointer/outbox bằng **transaction DB** như mục 16.

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.HashSet;

public final class SynchronizedBatchReleaseDemo {
    enum Quality { PASS, FAIL, UNKNOWN }
    enum Release {
        NOT_PUBLISHED, PUBLISHED, SUPERSEDED
    }

    record BatchKey(String batchId, int version) {}

    record Order(String orderId, Long amountVnd) {}

    record Snapshot(
        BatchKey key,
        String sourceSystem,
        LocalDate businessDate,
        int expectedRows,
        long expectedPositiveSumVnd,
        boolean sourceClosed,
        List<Order> orders
    ) {
        Snapshot {
            orders = List.copyOf(orders);
        }
    }

    record Profile(
        int receivedRows,
        int missingRows,
        int nonpositiveRows,
        long positiveSumVnd
    ) {}

    record Evaluation(
        BatchKey key,
        int evaluationVersion,
        Quality quality,
        Profile profile
    ) {}

    record Pointer(
        BatchKey key,
        int evaluationVersion,
        int publishGeneration
    ) {}

    record OutboxEvent(
        String eventKey,
        String sourceSystem,
        LocalDate businessDate,
        BatchKey key,
        int publishGeneration
    ) {}

    static List<Order> orders(
            String prefix, int firstNumber, Long... amounts) {
        List<Order> list = new ArrayList<>();
        for (int i = 0; i < amounts.length; i++) {
            list.add(new Order(
                prefix + (firstNumber + i),
                amounts[i]));
        }
        return list;
    }

    static Profile profile(Snapshot snapshot) {
        int missing = 0;
        int nonpositive = 0;
        long positiveSum = 0;
        Set<String> seen = new HashSet<>();

        for (Order row : snapshot.orders()) {
            if (!seen.add(row.orderId())) {
                throw new IllegalStateException(
                    "Duplicate business key in snapshot");
            }

            Long amount = row.amountVnd();
            if (amount == null) {
                missing++;
            } else if (amount <= 0) {
                nonpositive++;
            } else {
                positiveSum = Math.addExact(
                    positiveSum, amount);
            }
        }

        return new Profile(
            snapshot.orders().size(),
            missing, nonpositive, positiveSum);
    }

    static final class Engine {
        private final Map<BatchKey, Snapshot> snapshots =
            new LinkedHashMap<>();
        private final Map<BatchKey, Evaluation> evaluations =
            new LinkedHashMap<>();
        private final Map<BatchKey, Release> releases =
            new LinkedHashMap<>();
        private final Map<String, Pointer> active =
            new LinkedHashMap<>();
        private final List<OutboxEvent> outbox =
            new ArrayList<>();

        synchronized void register(Snapshot snapshot) {
            if (snapshots.putIfAbsent(
                snapshot.key(), snapshot) != null) {
                throw new IllegalStateException(
                    "Snapshot already exists");
            }
        }

        synchronized Evaluation evaluate(BatchKey key) {
            Evaluation existing = evaluations.get(key);
            if (existing != null) return existing;

            Snapshot snapshot = snapshots.get(key);
            if (snapshot == null) {
                throw new IllegalArgumentException(
                    "Unknown snapshot");
            }

            Profile p = profile(snapshot);
            Quality quality;

            if (!snapshot.sourceClosed()) {
                quality = Quality.UNKNOWN;
            } else if (
                p.receivedRows() != snapshot.expectedRows()
                || p.missingRows() > 0
                || p.nonpositiveRows() > 0
                || p.positiveSumVnd()
                    != snapshot.expectedPositiveSumVnd()
            ) {
                quality = Quality.FAIL;
            } else {
                quality = Quality.PASS;
            }

            Evaluation result = new Evaluation(
                key, 1, quality, p);
            evaluations.put(key, result);
            releases.put(key, Release.NOT_PUBLISHED);
            return result;
        }

        private static String scope(Snapshot s) {
            return s.sourceSystem() + "|"
                + s.businessDate();
        }

        synchronized String publish(BatchKey key) {
            Snapshot snapshot = snapshots.get(key);
            Evaluation evaluation = evaluations.get(key);
            if (snapshot == null || evaluation == null) {
                throw new IllegalStateException(
                    "MISSING_EVALUATION");
            }
            if (evaluation.quality() != Quality.PASS
                || !snapshot.sourceClosed()) {
                throw new IllegalStateException(
                    "QUALITY_" + evaluation.quality());
            }

            String scopeKey = scope(snapshot);
            Pointer old = active.get(scopeKey);

            if (old != null && old.key().equals(key)) {
                return "ALREADY_PUBLISHED";
            }

            // GIỚI HẠN DEMO: một batch mỗi source/day,
            // version của batch tăng đơn điệu.
            if (old != null
                && (!old.key().batchId().equals(
                        key.batchId())
                    || old.key().version() >=
                       key.version())) {
                throw new IllegalStateException(
                    "STALE_OR_DIFFERENT_BATCH");
            }

            int nextGeneration = old == null
                ? 1 : old.publishGeneration()+1;

            if (releases.get(key)
                    != Release.NOT_PUBLISHED) {
                throw new IllegalStateException(
                    "INVALID_RELEASE_TRANSITION");
            }

            if (old != null) {
                releases.put(
                    old.key(), Release.SUPERSEDED);
            }
            active.put(scopeKey, new Pointer(
                key, evaluation.evaluationVersion(),
                nextGeneration));
            releases.put(key, Release.PUBLISHED);

            String eventKey = scopeKey + "|" +
                key.batchId() + "|" + key.version()
                + "|" + nextGeneration;

            outbox.add(new OutboxEvent(
                eventKey, snapshot.sourceSystem(),
                snapshot.businessDate(),
                key, nextGeneration));

            return "PUBLISHED";
        }

        synchronized void showEvaluations() {
            for (Evaluation e : evaluations.values()) {
                Snapshot s = snapshots.get(e.key());
                Profile p = e.profile();
                System.out.printf(Locale.ROOT,
                    "%s/v%d rows=%d/%d missing=%d "
                    + "nonpositive=%d positive_sum=%d quality=%s%n",
                    e.key().batchId(),
                    e.key().version(),
                    p.receivedRows(), s.expectedRows(),
                    p.missingRows(), p.nonpositiveRows(),
                    p.positiveSumVnd(), e.quality());
            }
        }

        synchronized void showServing() {
            long sum = 0;
            int rows = 0;

            for (Pointer pointer : active.values()) {
                BatchKey key = pointer.key();
                Evaluation e = evaluations.get(key);
                if (e.quality() != Quality.PASS
                    || releases.get(key) !=
                        Release.PUBLISHED) {
                    throw new IllegalStateException(
                        "Published state is inconsistent");
                }
                for (Order row : snapshots.get(key).orders()) {
                    if (row.amountVnd() == null
                        || row.amountVnd() <= 0) {
                        throw new IllegalStateException(
                            "Invalid amount in serving");
                    }
                    rows++;
                    sum = Math.addExact(sum, row.amountVnd());
                }
            }
            System.out.printf(Locale.ROOT,
                "published_scopes=%d serving_rows=%d "
                + "serving_sum=%d outbox_events=%d%n",
                active.size(),rows,sum,outbox.size());
        }
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026,12,9);
        Engine engine = new Engine();

        BatchKey a = new BatchKey("B-A",1);
        BatchKey b = new BatchKey("B-B",1);
        BatchKey c1 = new BatchKey("B-C",1);
        BatchKey c2 = new BatchKey("B-C",2);

        engine.register(new Snapshot(
            a,"WEB",day,6,1100000,true,
            orders("A",101,
                120000L,180000L,240000L,
                160000L,300000L,100000L)));

        engine.register(new Snapshot(
            b,"STORE",day,6,1600000,true,
            orders("B",201,
                300000L,400000L,null,
                500000L,-50000L,250000L)));

        engine.register(new Snapshot(
            c1,"PARTNER",day,5,800000,false,
            orders("C",301,
                200000L,120000L,180000L,160000L)));

        engine.register(new Snapshot(
            c2,"PARTNER",day,5,800000,true,
            orders("C",301,
                200000L,120000L,180000L,
                160000L,140000L)));

        for (BatchKey key : List.of(a,b,c1,c2)) {
            engine.evaluate(key);
        }
        engine.showEvaluations();

        System.out.println("publish_A="
            + engine.publish(a));

        try {
            engine.publish(b);
        } catch (IllegalStateException e) {
            System.out.println("publish_B_rejected="
                + e.getMessage());
        }

        try {
            engine.publish(c1);
        } catch (IllegalStateException e) {
            System.out.println("publish_C1_rejected="
                + e.getMessage());
        }

        System.out.println("publish_C2="
            + engine.publish(c2));

        // Retry cùng target: không tạo thêm outbox event.
        System.out.println("retry_A="
            + engine.publish(a));

        engine.showServing();
    }
}
~~~

Kết quả kỳ vọng:

~~~text
B-A/v1 rows=6/6 missing=0 nonpositive=0 positive_sum=1100000 quality=PASS
B-B/v1 rows=6/6 missing=1 nonpositive=1 positive_sum=1450000 quality=FAIL
B-C/v1 rows=4/5 missing=0 nonpositive=0 positive_sum=660000 quality=UNKNOWN
B-C/v2 rows=5/5 missing=0 nonpositive=0 positive_sum=800000 quality=PASS
publish_A=PUBLISHED
publish_B_rejected=QUALITY_FAIL
publish_C1_rejected=QUALITY_UNKNOWN
publish_C2=PUBLISHED
retry_A=ALREADY_PUBLISHED
published_scopes=2 serving_rows=11 serving_sum=1900000 outbox_events=2
~~~

### 20.1. Những giới hạn quan trọng của mã Java

- `synchronized` chỉ tuần tự hóa các thread **trên cùng instance Engine**, không chặn worker ở process/host khác.
- `Map` và `List` trong RAM mất nếu process chết, **không có durable audit**.
- Nhiều `put` liên tiếp không phải transaction; production phải dùng PostgreSQL hoặc hệ lưu trữ giao dịch.
- `positive_sum` dùng `long` và `Math.addExact` để không im lặng khi tràn số; với tính toán tiền tệ quy mô lớn, dùng `NUMERIC/BigDecimal` cùng đơn vị/rounding được duyệt.
- Bài không mô phỏng message relay/consumer ACK; `outbox_events=2` chỉ nghĩa **hai event được tạo trong mô phỏng**, không phải delivery thành công.
- Idempotency `evaluate()` trả cùng object nếu key trùng; trong sản xuất phải kiểm cả **snapshot digest, policy và request payload** để phát hiện cùng key khác nội dung.
- Code cho một batch/source/day; với nhiều batch, thay guard bằng **scope-level publication generation + CAS**, phân giải thứ tự phiên bản và late arrivals.
- `Snapshot` giữ `List.copyOf` của các record bất biến; chỉ nội bộ in-memory. Production cần **immutable input snapshots có hash/manifest**, không chỉ record Java.

### 20.2. Khi chuyển logic sang JDBC production

Trong Java JDBC, thay các bước `Map.put` bằng một transaction trên DB:

~~~java
// Khung minh họa: không phải chương trình JDBC đầy đủ.
// conn là java.sql.Connection đã xác thực và phân quyền.
conn.setAutoCommit(false);
try {
    // 1. Lock/CAS publication scope.
    // 2. Đọc evaluation + snapshot ID + policy/version.
    // 3. Verify PASS, FINAL, detail completeness.
    // 4. Compare expected pointer generation.
    // 5. UPDATE release state cũ thành SUPERSEDED.
    // 6. UPSERT active pointer.
    // 7. UPDATE release state mới thành PUBLISHED.
    // 8. INSERT unique event vào outbox.
    // 9. Check affected-row counts.
    conn.commit();
} catch (Exception ex) {
    conn.rollback();
    throw ex;
} finally {
    conn.setAutoCommit(true);
}
~~~

Trong ứng dụng thật phải có `PreparedStatement`, transaction isolation phù hợp, handle `SQLException`, idempotency và audit, driver/config, error classification. Mã mẫu không thể chạy độc lập vì `conn` chưa được khởi tạo; chương trình **SynchronizedBatchReleaseDemo** ở trên mới là ví dụ Java 17 tự chạy.

## 21. Idempotent delivery và consumer fencing

Kể cả khi pointer/outbox được commit nguyên tử, relay có thể gửi message **hai lần**. Consumer cần xử lý:

~~~text
BATCH_PUBLISHED
  event_key=PARTNER|2026-12-09|B-C|2|1
  source=PARTNER
  business_date=2026-12-09
  batch_id=B-C
  snapshot_version=2
  evaluation_version=1
  publish_generation=1
  snapshot_id=snap-C-v2
~~~

Trong một consumer DB, có thể dùng **inbox table**:

~~~sql
-- Phác thảo cho DB phía consumer.
CREATE TABLE consumer_inbox (
    consumer_id TEXT NOT NULL,
    event_key TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_id,event_key)
);
~~~

Để đạt idempotency cho hiệu ứng DB, consumer phải ghi **inbox và business effect trong cùng transaction**. Nếu chỉ INSERT inbox rồi gọi external API, crash có thể tạo trường hợp “đã đánh dấu xử lý nhưng external effect chưa có”. Với external side effects, cần idempotency protocol/saga tương ứng.

### 21.1. Fencing bằng generation

Giả sử PARTNER lần lượt publish generation 1 (C/v2), rồi generation 2 (C/v3). Broker có thể phát message generation 2 trước generation 1.

Consumer cần giữ:

~~~text
consumer_current_pointer(
  source_system, business_date,
  latest_applied_generation,
  batch_id, snapshot_version
)
~~~

Khi thấy generation **nhỏ hơn hoặc bằng** `latest_applied_generation`, consumer **không áp trạng thái cũ lên mới**. Nếu có khoảng trống, ví dụ nhận generation 3 nhưng chưa nhận 2, consumer cần contract: có được apply snapshot mới nhất trực tiếp hay phải đợi/replay mọi event? Một consumer **chỉ giữ current snapshot** có thể bỏ qua version cũ; consumer **tính delta hoặc ledger** có thể bắt buộc xử lý đủ thứ tự. Không tự chọn một cách cho mọi downstream.

**Generation không bảo đảm authenticity**. Event vẫn cần nguồn gửi đáng tin, schema/version, authorization và tham chiếu tới publication manifest được phê duyệt.

## 22. Khi có lỗi sau publication: retract, supersede và restatement

Không nên xóa B-A hoặc C/v2 khỏi lịch sử chỉ vì xuất hiện vấn đề mới.

### 22.1. Supersede: có phiên bản thay thế hợp lệ

Nếu C/v3 đã đạt quality PASS:

1. Tạo C/v3 từ một input snapshot mới.
2. Đánh giá C/v3 với policy có hiệu lực, lưu đủ check details.
3. Publish transaction đổi pointer PARTNER/day sang C/v3.
4. Đổi state C/v2 thành `SUPERSEDED`, C/v3 thành `PUBLISHED`.
5. Ghi `BATCH_PUBLISHED` generation tăng lên 2.
6. Consumer refresh theo generation; báo cáo đã khóa version cũ có thể giữ lịch sử hoặc restate theo yêu cầu.

### 22.2. Retract: chưa có phiên bản thay thế

Nếu snapshot đang PUBLISHED bị xác nhận có lỗi nghiêm trọng nhưng chưa có bản PASS thay thế:

- Không trỏ pointer sang một snapshot FAIL/UNKNOWN chỉ để “lấp khoảng trống”.
- Transaction **rút hoặc vô hiệu hóa pointer**, đổi release state sang `RETRACTED`, ghi outbox event `BATCH_RETRACTED`, giữ audit.
- Serving view theo contract có thể **không còn bản công bố** cho source/day đó; downstream cần xử lý khoảng trống một cách minh bạch.
- Quyết định cho phép phục vụ **last-known-good** hay hiển thị **DATA_UNAVAILABLE** phải theo business SLA và tính kịp thời, không tự động khôi phục version cũ vốn cũng có thể sai.
- Khi có bản thay thế, publish snapshot mới theo policy và backfill/reconcile.

**Ví dụ code phần 16 chỉ triển khai `BATCH_PUBLISHED`, không tự thực hiện RETRACT**. Để làm production, cần một transaction retract có quyền, scope lock/CAS, audit reason, generation mới và event. Không coi việc `DELETE` pointer riêng lẻ là khôi phục đầy đủ downstream.

### 22.3. Mẫu kết luận sự cố

~~~text
incident_id: INC-20261210-007
source: PARTNER
business_date: 2026-12-09
published_snapshot: B-C/v2, generation=1
finding: reference reconciliation changed after publish
detected_at: 2026-12-10T10:00+07
decision: RETRACT_PENDING_REPAIR
approved_by: data-steward
new_snapshot: B-C/v3 (proposed)
quality_gate: awaiting evaluation
downstream_impact: BI-mart-daily, risk-report
recovery_status: PENDING_RETEST
~~~

Incident được coi đã xử lý khi **có bằng chứng downstream không còn dùng dữ liệu sai**, không chỉ khi một cột status đổi thành `CLOSED`.

## 23. Giám sát và audit cho tính đồng bộ

Một dashboard nên đo cả **quality results** và **tính nhất quán trạng thái/công bố**.

| KPI | Định nghĩa | Rủi ro khi sai |
|---|---|---|
| **Snapshot coverage** | Số snapshot có evaluation / số snapshot cần đánh giá | Lô nhận nhưng không kiểm |
| **Evaluation detail completeness** | Evaluation có đủ required rules / tổng evaluation | PASS thiếu chứng cứ |
| **Quality PASS/FAIL/UNKNOWN by scope** | Số lượng theo source, day, policy | Phân loại thiếu dữ liệu và lỗi |
| **Source close coverage** | Source/day có manifest sealed / expected source/day | Đánh UNKNOWN thành PASS |
| **Row-count reconciliation** | `actual_rows vs expected_rows` mỗi snapshot | Mất partition hoặc partial batch |
| **Field NULL/invalid rate** | Missing/nonpositive theo snapshot | Thất bại hard rule |
| **Control-sum reconciliation** | Valid sum và nguồn reference | Sai lệch tiền/đơn vị |
| **Illegal publication count** | Pointer trỏ vào eval không PASS/FINAL | **P0 invariant breach** |
| **Pointer-state mismatch** | Pointer active nhưng release state không PUBLISHED | Serving không nhất quán |
| **Stale publish blocked** | Số CAS/version conflicts được chặn | Worker trễ/retry race |
| **Idempotent retry count** | Retry trả kết quả cũ không nhân đôi event | Chống double publication |
| **Outbox pending age** | Tuổi event chưa delivered/acked | Downstream tụt sau DB |
| **Generation gap** | Consumer thấy thiếu event generation | Mất thứ tự/khả năng replay |
| **Publish latency** | Published_at − quality_evaluated_at | Batch PASS nhưng serving đến chậm |
| **End-to-end freshness** | Consumer_ack_at − source business event/sealed | SLA phục vụ dữ liệu |
| **Retracted/superseded count** | Số lần rút/thay snapshot đã publish | Tính ổn định nguồn và rule |
| **Backfill/retest coverage** | Các downstream bị ảnh hưởng đã kiểm lại / expected | Còn dữ liệu sai ngoài DB |

**Không dùng chỉ “job exit code = 0” để đánh PASS.** Exit code thành công có thể chỉ nghĩa chương trình chạy xong; chất lượng phải lấy từ **evaluation manifest/check results**, và publication phải xác minh gate.

### 23.1. SQL chẩn đoán pointer-state inconsistency

~~~sql
SELECT
    p.source_system,p.business_date,
    p.batch_id,p.snapshot_version,
    p.publish_generation,
    e.quality_status,e.evaluation_state,
    r.publication_status,
    CASE
        WHEN e.quality_status='PASS'
         AND e.evaluation_state='FINAL'
         AND r.publication_status='PUBLISHED'
            THEN 'SYNC_OK'
        ELSE 'SYNC_BROKEN'
    END AS sync_check
FROM dq_demo_active_pointer AS p
JOIN dq_demo_quality_evaluation AS e
  ON e.batch_id=p.batch_id
 AND e.snapshot_version=p.snapshot_version
 AND e.evaluation_version=p.evaluation_version
JOIN dq_demo_release_state AS r
  ON r.batch_id=p.batch_id
 AND r.snapshot_version=p.snapshot_version
 AND r.evaluation_version=p.evaluation_version
ORDER BY p.source_system;
~~~

Với dữ liệu demo có **2 dòng SYNC_OK**. Trong production, nếu cần phát hiện pointer trỏ tới **evaluation bị xóa hoặc release state thiếu**, dùng **LEFT JOIN + CASE** thay vì INNER JOIN để không làm mất bất thường khỏi bảng giám sát. Foreign key và quyền xóa có thể giảm nhưng không loại bỏ mọi rủi ro schema hoặc migration.

### 23.2. Kiểm tra outbox đang chờ

~~~sql
SELECT
    event_type,source_system,batch_id,
    snapshot_version,publish_generation,
    EXTRACT(
        EPOCH FROM (clock_timestamp()-created_at)
    ) AS pending_seconds
FROM dq_demo_publish_outbox
WHERE delivered_at IS NULL
ORDER BY created_at;
~~~

Số giây phụ thuộc thời điểm chạy truy vấn, không có expected number cố định trong bài. **Outbox pending không hạ quality PASS về FAIL**; nó tạo **delivery lag** cần theo dõi riêng.

## 24. Ma trận kiểm thử bắt buộc

| Kịch bản | Đầu vào/hành vi | Kỳ vọng |
|---|---|---|
| Snapshot hợp lệ đã chốt | A/v1 có 6/6, amount đúng | Quality PASS, publish được |
| Amount NULL | B/v1 có một NULL | Quality FAIL, không publish |
| Amount âm | B/v1 có `-50000` | Quality FAIL, lưu finding |
| Source còn mở | C/v1 chỉ 4/5 | Quality UNKNOWN, không tự FAIL/PASS |
| Bổ sung late row | C/v2 đủ 5/5 | PASS trên snapshot mới, v1 giữ lịch sử |
| Summary insert thành công, detail insert lỗi | Cùng DB transaction | Cả hai rollback, không có PASS thiếu detail |
| Quality PASS, publish chưa chạy | Kết quả eval có đủ details | PASS + NOT_PUBLISHED hợp lệ |
| Pointer update rồi outbox insert lỗi | Cùng publication transaction | Cả hai rollback, pointer không đổi |
| Client timeout sau COMMIT publish | Retry đúng request/target | ALREADY_PUBLISHED, không thêm outbox |
| Hai worker publish cạnh tranh | Cũ/generation thấp đến sau | CAS/fencing chặn stale writer |
| New category/source chưa được duyệt | Manifest/policy không tương thích | UNKNOWN/NOT_COMPARABLE, không auto-pass |
| Rule quan trọng không thực thi | Check detail thiếu hoặc UNKNOWN | Chặn publish |
| Chỉ 4/5 row nhưng all amount dương | C/v1 | Không lấy positive-only làm completeness PASS |
| Trùng raw order ID | PK stage từ chối row | Capture duplicate rejection, không che lỗi |
| Consumer nhận event hai lần | Cùng event_key | Dedupe inbox, một hiệu ứng |
| Consumer nhận generation 2 rồi 1 | Thứ tự mạng đảo | Không ghi đè generation mới |
| Snapshot PASS nhưng policy bị revoke | Publish vào ngày mới | Kiểm active policy, chặn nếu không còn hiệu lực |
| Sau publish phát hiện reference sai | Invalidation/review | RETRACT/SUPERSEDE có event và restatement |
| Storage ngoài DB ghi nửa batch | Ghi chunks trước manifest | Reader không nhìn thấy trước atomic manifest swap |
| BI chạy nhiều truy vấn giữa hai publish | Pointer đổi giữa queries | Dùng pinned generation/snapshot |

**Test về đồng bộ trạng thái phải kiểm tra cả tình huống lỗi**, không chỉ happy path. Đặc biệt, cần **fault injection** tại ranh giới trước/sau DB COMMIT, sau publish message và trước ACK consumer.

### 24.1. Một số bất biến dễ viết thành test

~~~text
I1. active_pointer ⇒ matching evaluation exists.
I2. active_pointer ⇒ evaluation=FINAL and quality=PASS
    under currently accepted policy.
I3. active_pointer ⇒ matching publication_state=PUBLISHED.
I4. publication_state=PUBLISHED ⇒ exactly one active
    pointer to that evaluation for its publication scope.
I5. one evaluation version ⇒ immutable snapshot ID/hash.
I6. evaluation PASS ⇒ every required hard-rule detail exists
    with acceptable outcome and sample/denominator.
I7. retry same target ⇒ no new pointer generation/outbox event.
I8. stale worker ⇒ cannot reduce publication generation.
I9. downstream applied generation never goes backward.
I10. stage FAIL/UNKNOWN ⇒ no row accessible via serving view.
~~~

Ở production, không phải mọi bất biến đều dễ biểu diễn bằng **CHECK** hoặc **FK**; có thể cần unique partial indexes, triggers, transactional procedures, read permissions, monitoring queries và property-based tests. Quan trọng là **bất biến có thể kiểm chứng, có owner và có alarm khi vi phạm**.

## 25. Bài tập thực hành

Một đội dữ liệu có source **APP**, ngày nghiệp vụ **2026-12-10**, batch `B-D`. Manifest dự kiến **5 record** và tổng amount dương đúng **1.000.000 VND**. Lần đầu đã chốt v1:

| Order | Amount v1 (VND) |
|---|---:|
| D401 | 100.000 |
| D402 | 200.000 |
| D403 | 150.000 |
| **D404** | **NULL** |
| D405 | 250.000 |

Sau khi lấy lại chứng từ có thẩm quyền, phát hiện amount D404 phải là **300.000 VND**. Đội tạo snapshot **v2**, vẫn có 5 record nhưng D404 được thay bằng 300.000. Mỗi version có một evaluation version 1 theo cùng policy `DQ-BATCH-V1`, có các hard gates như ví dụ chính.

**Câu hỏi**

1. Tính `received_rows`, `missing_rows`, `invalid_rows` và `sum_positive` của B-D/v1.
2. B-D/v1 phải mang `PASS`, `FAIL` hay `UNKNOWN` nếu source đã chốt và rule amount bắt buộc có mặt?
3. Nếu source thực tế **chưa chốt**, status nào phù hợp và điều gì không được phép xảy ra?
4. Tính tổng amount và trạng thái B-D/v2.
5. Nếu v1 quality FAIL nhưng client gọi publish v1, server phải phản hồi như thế nào? Có được ghi con trỏ APP/day không?
6. Nếu v2 quality PASS và đã lưu summary nhưng chưa lưu **đủ chi tiết rule**, có được publish không?
7. Nếu v2 đã được chấm PASS đầy đủ nhưng không có pointer APP/day, thuộc hai trạng thái quality/publication nào?
8. Nếu publish v2 commit thành công rồi HTTP response bị mất, retry đúng request cần trả gì và outbox có thêm event không?
9. Nếu outbox đã commit nhưng relay chết, serving view trong cùng DB có thấy v2 không? Consumer bên ngoài đã chắc nhận chưa?
10. Nếu B-D/v3 đã publish rồi W1 cố publish B-D/v2, điều kiện nào phải ngăn lùi version?
11. Nêu lý do tại sao không nên UPDATE v1 để điền D404 rồi tiếp tục gọi nó là v1.
12. Đếm số `staged rows` qua v1 và v2; có bao nhiêu **order phân biệt** theo batch thực?
13. Nếu APP và WEB cùng dùng order ID `D401`, khóa stage nên gồm thành phần nào?
14. Nêu một trường hợp quality PASS nhưng cần `RETRACTED` về sau; trạng thái evaluation cũ có nên bị xóa không?
15. Viết phác thảo SQL query serving dựa vào active pointer và evaluation gate.
16. Nêu khác nhau giữa **quality status**, **publication status** và **outbox delivery status**.
17. Đề xuất ít nhất **12 metadata** giúp dựng lại bản ghi đã công bố.
18. Khi một dashboard chạy ba query ở ba thời điểm khác nhau và một publish xảy ra giữa các query, cần làm gì để ba kết quả phản ánh cùng một snapshot?
19. Nếu policy V2 thêm rule quan trọng làm snapshot B-D/v2 bị FAIL, có thể giữ nguyên PASS V1 không? Cần thao tác nào để giải thích trạng thái công bố?
20. Đề xuất năm failure-injection tests và kết quả mong đợi.

### 25.1. Đáp án gợi ý

**Câu 1.** B-D/v1 có **5/5 record**, `missing_rows=1`, `invalid_rows=0` theo định nghĩa invalid `amount<=0` trên giá trị có mặt. Tổng amount dương:

\[
100000+200000+150000+250000
=\boxed{700000\text{ VND}}.
\]

Tỷ lệ field missing theo số record là **1/5 = 20%**.

**Câu 2.** **FAIL** vì source đã chốt, một amount bắt buộc bị thiếu. Control sum không nên được coi PASS/FAIL độc lập khi missing làm phép đối soát chưa có đủ dữ liệu; giữ `NOT_EVALUATED` cho rule phụ thuộc và FAIL cho `AMOUNT_REQUIRED`.

**Câu 3.** Nếu source chưa chốt, overall **UNKNOWN/PROVISIONAL** để chờ đủ nguồn, dù amount đang NULL. Không publish snapshot chưa đủ chứng cứ, không tự gọi PASS vì số record bằng expected.

**Câu 4.** v2 có 5 amount dương:

\[
700000+300000=\boxed{1000000\text{ VND}}.
\]

Nếu source closed, snapshot sealed, manifest khớp và các hard gates khác đạt, **PASS**.

**Câu 5.** Từ chối publish theo quality gate, không đổi pointer. Trả mã lỗi/response rõ **QUALITY_GATE_REJECTED**, kèm `batch_id, snapshot_version, evaluation_version` để điều tra.

**Câu 6.** Không. Summary PASS thiếu rule details là **evaluation chưa hoàn chỉnh**, không đủ điều kiện publish. Cùng transaction là giải pháp chính; publish kiểm đủ rule manifest là hàng rào thứ hai.

**Câu 7.** **Quality=PASS; publication=NOT_PUBLISHED**. Đây là trạng thái hợp lệ đang chờ publish, không đánh FAIL hay “đã công bố”.

**Câu 8.** Nếu pointer vẫn trỏ tới đúng B-D/v2 và payload/request khớp, **ALREADY_PUBLISHED** (hoặc trả lại kết quả committed cũ theo API contract), **không tăng generation hoặc nhân đôi outbox**.

**Câu 9.** **Có**, reader phục vụ qua pointer cùng DB đã thấy v2 sau COMMIT. **Không thể khẳng định** consumer bên ngoài đã nhận; outbox còn pending cho tới khi relay/consumer xử lý và xác nhận.

**Câu 10.** Kiểm tra `expected_pointer_generation`, scope lock, CAS và version/epoch tăng đơn điệu. Khi v3 active, retry v2 phải bị **STALE_PUBLICATION_REJECTED**.

**Câu 11.** Nếu v1 bị UPDATE sau khi đã evaluate, kết quả PASS/FAIL gắn với v1 không còn phản ánh đúng bytes của snapshot; mất khả năng tái lập, phá consistency và lineage. Tạo v2 có manifest/hash mới.

**Câu 12.** V1 có 5 dòng, v2 có 5 dòng, tổng **10 snapshot rows lưu lịch sử**. Nhưng chỉ **5 order phân biệt** thuộc batch B-D; serving chỉ dùng **một version**.

**Câu 13.** Ít nhất `(tenant_id,source_system,batch_id,snapshot_version,business_key)` theo grain đã duyệt. Nếu ID có namespace toàn cục hoặc nhiều record cùng key hợp lệ, phải nêu rõ contract. Không dùng `order_id` toàn cục khi các nguồn có thể dùng lại mã.

**Câu 14.** Ví dụ sau publish phát hiện invoice reference thay đổi có chứng cứ hoặc một schema mapping sai. Cần `RETRACTED` hoặc SUPERSEDE với version/decision và downstream correction; **không xóa evaluation cũ**, vì cần tái lập điều đã xảy ra.

**Câu 15.** Phác thảo:

~~~sql
SELECT s.*
FROM active_pointer AS p
JOIN quality_evaluation AS e
  ON e.batch_id=p.batch_id
 AND e.snapshot_version=p.snapshot_version
 AND e.evaluation_version=p.evaluation_version
JOIN stage_snapshot AS s
  ON s.batch_id=p.batch_id
 AND s.snapshot_version=p.snapshot_version
WHERE e.quality_status='PASS'
  AND e.evaluation_state='FINAL';
~~~

Production phải còn kiểm `publication_state=PUBLISHED`, accepted policy, scope/tenant, quyền đọc và snapshot hash. SQL chạy đầy đủ với dữ liệu demo có ở mục 17.

**Câu 16.** Quality cho biết **snapshot có đạt quy tắc không**; publication cho biết **snapshot có được reader phục vụ không**; outbox delivery cho biết **event công bố đã được chuyển/xử lý ở hệ ngoài chưa**. Ba trạng thái có thể tiến triển khác thời điểm.

**Câu 17.** Ví dụ `batch_id`, `tenant_id`, `source_system`, `business_date`, `snapshot_version`, `snapshot_id/hash`, `expected_rows`, `received_rows`, `expected_control_sum`, `observed_control_sum`, `evaluation_version`, `policy_version`, `quality_status`, `rule_result_manifest`, `publication_status`, `publish_generation`, `published_at`, `outbox_event_key`, `source_watermark`, `source_closed`, `evaluated_at`, `owner/approval`, `result_version`, `supersedes_id`.

**Câu 18.** Pin `publish_generation` hoặc `snapshot_id` ở đầu báo cáo và dùng nó cho cả ba query; hoặc đặt các query trong **read-only transaction với isolation/snapshot** phù hợp. Không dùng ba `SELECT current pointer` độc lập và giả định chúng nhìn cùng version.

**Câu 19.** Giữ immutable evaluation V1 PASS như **lịch sử theo policy V1**; thêm evaluation V2 FAIL với policy V2 và quyết định hiệu lực hồi tố/hiện hành. Nếu policy V2 áp cho dữ liệu đã publish, phải review **RETRACT/SUPERSEDE** hoặc risk acceptance có approval; không âm thầm thay quality status V1 hoặc bỏ qua vi phạm mới.

**Câu 20.** Ví dụ: crash giữa summary/detail insert → rollback; crash sau eval commit trước publish → PASS + NOT_PUBLISHED; crash giữa pointer/outbox insert → rollback cả hai; client timeout sau COMMIT → idempotent replay; relay chết sau publish trước ACK → retry idempotent; stale worker → CAS reject; kiểm tra downstream vẫn đúng generation mới sau duplicate/out-of-order.

## 26. Checklist triển khai

- [ ] Đã xác định **batch/snapshot/evaluation/publish scope** đúng grain, không trộn version và job run.
- [ ] Đã tách **processing, quality, publication và delivery states**.
- [ ] Đã định nghĩa **quality PASS/FAIL/WARN/UNKNOWN** và rule-level NOT_EVALUATED.
- [ ] Đã chốt **source watermark/manifest, business timezone, expected counts/sums và completeness**.
- [ ] Đã bảo vệ **staging immutable**, snapshot ID/hash có nguồn gốc và version khi late arrivals.
- [ ] Đã có **rule manifest/version**, hard gate và kiểm tra đủ check details.
- [ ] Đã ghi **evaluation summary + detail/evidence nguyên tử**.
- [ ] Đã chặn **FAIL, UNKNOWN, missing reference/policy mismatch** khỏi publish.
- [ ] Đã có **pointer serving** hoặc atomic materialized-manifest swap.
- [ ] Đã cập nhật **pointer, publication state và outbox nguyên tử** trong DB.
- [ ] Đã kiểm soát **stale worker, race, CAS và publication generation**.
- [ ] Đã có **idempotency key/payload verification** và replay sau timeout.
- [ ] Đã xử lý **partial source, source_close, late arrivals, re-evaluation và policy changes**.
- [ ] Đã chặn **reader bypass staging** bằng permission, view/API contract.
- [ ] Đã có **consumer inbox/dedupe + generation fencing** nếu publish bên ngoài DB.
- [ ] Đã bảo vệ **event ordering, replay, delivery lag, DLQ và ACK status**.
- [ ] Đã thiết kế **retract/supersede, lineage, backfill và restatement** sau sự cố.
- [ ] Đã có KPI **detail coverage, quality vs publication sync, source completeness, latency, stale conflicts**.
- [ ] Đã có **failure injection tests** ở ranh giới giao dịch và external delivery.
- [ ] Đã xác minh **số dòng/tổng tiền serving đúng snapshot**, không cộng lịch sử staging.

## 27. Ghi nhớ

- **Kiểm tra chất lượng và công bố là hai quyết định khác nhau.** Một snapshot PASS có thể vẫn NOT_PUBLISHED; một snapshot UNKNOWN/FAIL không được phép xuất hiện trong serving nếu policy cấm.
- **Chỉ kiểm đúng snapshot bất biến.** Evaluation gắn với `batch_id, snapshot_version, evaluation_version, policy_version` và snapshot ID/hash.
- **Không để quality status PASS tồn tại mà thiếu check details**: cùng transaction và manifest coverage check.
- **Không ghi dữ liệu serving rồi mới kiểm tra sau** nếu reader có thể thấy dữ liệu chưa qua gate.
- Một **publication pointer** hoặc **atomic manifest swap** làm rõ ai đang là bản active và bảo vệ reader khỏi các hàng stage lỗi.
- **Pointer, publication state và outbox cùng transaction** giúp không có bản publish nửa chừng trong một PostgreSQL DB.
- **Ra ngoài DB là bài toán delivery**, cần outbox/inbox, idempotency, acknowledgments và generation fencing; không tự tuyên bố end-to-end exactly once.
- Ví dụ B-A PASS, B-B FAIL, B-C/v1 UNKNOWN và B-C/v2 PASS; serving chứa **11 dòng**, tổng **1.900.000 VND**, không chứa STORE hoặc snapshot PARTNER v1.
- **Snapshot version, evaluation version và publication generation** có mục đích khác nhau; production nhiều batch cần generation theo scope và CAS.
- **Rollback/retract sau công bố không phải xóa lịch sử**: tạo event điều chỉnh, giữ audit, retest/backfill downstream.
- **Đếm đúng mẫu số** khi báo snapshot coverage, business-batch publish rate, affected records và outbox events.

Trong **DATA_QUALITY**, thiết kế ghi kết quả đồng bộ với trạng thái kiểm tra chất lượng nhằm giữ một lời hứa rất cụ thể với người sử dụng dữ liệu: **mọi dữ liệu được công bố đều trỏ về đúng snapshot đã được kiểm tra, dưới đúng quy tắc và thời điểm có thể kiểm chứng**. Khi staging không bị lộ, evaluation có đầy đủ bằng chứng, publication thực hiện nguyên tử, retries không nhân đôi và phiên bản mới không bị worker cũ ghi đè, hệ thống có thể giám sát các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** mà không đánh đổi sự tin cậy để lấy tiến độ xử lý nhanh hơn.
