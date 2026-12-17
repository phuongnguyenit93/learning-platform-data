# Bảo đảm khả năng tái chạy và không ghi trùng dữ liệu

Một job có thể đã ghi dữ liệu thành công nhưng mất kết nối trước khi nhận được xác nhận. Nếu lần chạy sau chỉ nối tiếp cùng dữ liệu, đơn có thể bị đếm hai lần. Nếu nhóm tránh trùng bằng cách bỏ mọi dòng cùng mã đơn, một bản cập nhật hợp lệ lại có thể bị mất. Khả năng tái chạy cần được thiết kế theo ý nghĩa của từng loại bản ghi và trạng thái công bố.

Trong Data Engineering, vấn đề này xuất hiện khi đọc cơ sở dữ liệu, tệp hoặc API theo lô, và cũng gặp ở các luồng thời gian thực. Kho dữ liệu hoặc lakehouse, Spark, các mô hình dbt, bộ điều phối, kiểm tra chất lượng và DataOps phải giữ một giao thức thống nhất về định danh, tiến độ và ghi đầu ra. Không thể bảo đảm không trùng chỉ bằng nút retry hoặc một câu `DISTINCT`.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Định nghĩa idempotency theo phạm vi dữ liệu và hiệu ứng cần bảo toàn.
- Phân biệt retry cùng thao tác, replay đầu vào và tính lại với logic mới.
- Chọn khóa capture, sự kiện, thực thể và phiên bản theo từng grain.
- Thiết kế ledger, staging, giao dịch và checkpoint có đường phục hồi rõ.
- Xử lý bản gửi lại, xung đột payload, cập nhật cũ và chạy đồng thời.
- Nghiệm thu bằng trạng thái dữ liệu sau lỗi, không chỉ trạng thái job.

## 2. Tái chạy có nhiều mục đích

| Hoạt động | Điều giữ nguyên | Điều có thể thay đổi |
|---|---|---|
| Retry sau lỗi | Ý định thao tác, phạm vi và đầu vào tương ứng | Mã attempt, máy thực thi, thời điểm thử |
| Tái hiện kết quả cũ | Đầu vào, logic, tham số và phụ thuộc cần thiết | Metadata lần kiểm chứng |
| Replay dữ liệu đã lưu | Tập đầu vào được chọn | Có thể dùng lại hoặc đổi logic theo mục đích công bố |
| Tính lại sau sửa logic | Phạm vi nghiệp vụ cần sửa | Logic, kết quả và phiên bản công bố có chủ đích |
| Điều chỉnh bằng dữ liệu đến muộn | Kỳ nghiệp vụ được xem xét | Phần dữ liệu đã biết và kết quả mới |

Không gọi mọi hoạt động trên là “chạy lại y hệt”. Một retry không nên tự chọn ngày hiện tại hoặc một snapshot nguồn mới rồi coi đó vẫn là cùng thao tác cũ.

Khi cần đổi đầu vào hoặc logic, giữ phiên bản và mục đích rõ. Đổi mã execution không tự làm sự kiện nghiệp vụ thành sự kiện mới để được ghi thêm vào một bảng duy nhất theo event.

## 3. Idempotency là bảo toàn hiệu ứng trong phạm vi cụ thể

Một thao tác idempotent có thể được áp dụng lại mà trạng thái nghiệp vụ cuối tương đương áp dụng một lần, trong các điều kiện đã định nghĩa.

```text
Áp dụng capture B42 một lần → trạng thái nghiệp vụ S
Retry cùng B42             → vẫn là trạng thái nghiệp vụ S
```

Log có thể có thêm một attempt, metric retry có thể tăng và thời điểm kiểm tra có thể khác. Chúng không làm vi phạm idempotency nếu hợp đồng chỉ yêu cầu trạng thái nghiệp vụ giữ nguyên.

### 3.1. Ba thuộc tính không được gộp

- **Tính xác định:** cùng đầu vào, logic và tham số tạo cùng kết quả có nghĩa.
- **Idempotency:** áp lại thao tác không tạo hiệu ứng nghiệp vụ thêm ngoài thiết kế.
- **Tính nguyên tử:** những thay đổi trong phạm vi giao dịch được công bố như một đơn vị theo bảo đảm hệ thống.

Một câu `SELECT` xác định ghi bằng `INSERT` nối tiếp vẫn có thể nhân dòng. Một giao dịch nguyên tử vẫn có thể commit cả lô trùng nếu không có khóa hoặc quy tắc. Một khóa duy nhất làm retry lỗi cũng chưa hoàn tất mục tiêu phục hồi nếu client không biết cách nhận diện dữ liệu đã ghi.

### 3.2. Giao nhận ít nhất một lần và hiệu ứng

Nguồn có thể gửi lại khi không nhận ACK. Có thể chấp nhận nhiều lần nhận ở raw nhưng tạo một hiệu ứng ở bảng nghiệp vụ bằng định danh và cơ chế ghi phù hợp.

Điều đó không tự là một bảo đảm exactly once toàn hệ thống. Phải nêu rõ nguồn, trạng thái, đích và tác động bên ngoài nào nằm trong phạm vi kiểm soát. Gửi thông báo hoặc cập nhật hệ thống khác có thể cần một giao thức riêng.

## 4. Chọn định danh theo grain

| Định danh | Grain được nhận diện | Cách dùng |
|---|---|---|
| Capture ID | Một tập đầu vào hoặc lần xuất có phạm vi ổn định | Theo dõi toàn lô, manifest và việc công bố |
| Chunk/page ID | Một phần trong capture | Tiếp tục phần đọc và ngăn đăng ký cùng phần ngoài chủ đích |
| Event ID | Một sự kiện nghiệp vụ trong namespace nguồn | Ngăn bản gửi lại tạo sự kiện mới |
| Entity key | Một đơn, khách hoặc đối tượng | Hợp nhất trạng thái hiện tại theo khóa |
| Entity version | Một trạng thái/thay đổi có thứ tự của đối tượng | Ngăn bản cũ ghi đè mới, phát hiện xung đột |
| Attempt ID | Một lần thử thực thi | Log và điều tra; thường không phải khóa nghiệp vụ |

Namespace có thể gồm nguồn, tenant hoặc phạm vi khác do nguồn quy định. Cùng `event_id` ở hai hệ độc lập không tự là cùng sự kiện.

### 4.1. Tên tệp không đủ nhận diện nội dung

Tệp `orders.csv` có thể được gửi lại nguyên vẹn hoặc bị ghi đè bằng bản sửa. Cần capture/version và fingerprint phù hợp để phân loại. Cùng tên nhưng khác nội dung không được tự bỏ như một bản sao thông thường.

### 4.2. Fingerprint là bằng chứng trong ranh giới nào?

Checksum byte giúp nhận diện nội dung byte theo cách tính; cùng dữ liệu logic đổi encoding, thứ tự hoặc codec có thể có checksum khác. Hash payload logic cần quy tắc canonicalization về kiểu, null, thứ tự và biểu diễn.

Không coi hash là bằng chứng duy nhất của cùng thực thể hoặc mọi sự kiện giống nhau. Hai giao dịch hợp lệ có thể cùng giá trị và thời gian nhưng là hai sự kiện khác nhau.

Nếu cùng event ID mà payload khác trong một hợp đồng ID bất biến, đó là xung đột cần được xử lý, không đơn thuần là duplicate để bỏ qua.

## 5. Chọn chiến lược ghi theo mô hình đích

### 5.1. Sổ sự kiện duy nhất

Grain một dòng/sự kiện. Có thể cưỡng chế hoặc kiểm tra duy nhất theo `(source_namespace, event_id)`, kết hợp cơ chế ghi hỗ trợ đồng thời.

Cần xác định hành vi khi gửi lại cùng payload, khi cùng ID khác payload và khi sự kiện mới có cùng entity key. Không xóa trùng theo đơn nếu muốn giữ các phiên bản sự kiện hợp lệ.

### 5.2. Bảng trạng thái hiện tại

Grain một dòng/thực thể. Upsert theo entity key và thứ tự phiên bản nguồn được xác nhận. Một bản v1 đến sau v2 không được ghi lùi chỉ vì nhận muộn hơn.

Cùng phiên bản khác payload cần chính sách xung đột. Lệnh merge không tự biết chọn bản nào nếu nguồn có nhiều ứng viên cùng khóa; phải chuẩn bị đầu vào phù hợp.

Nếu có xóa, cần giữ dấu phiên bản hoặc cơ chế tương đương đủ để bản cũ không làm sống lại thực thể đã xóa. Xóa hẳn dòng mà quên thứ tự cao nhất có thể phá idempotency khi replay.

### 5.3. Thay thế phạm vi hữu hạn

Với bảng tổng hợp ngày, có thể tính đầu ra ứng viên, kiểm tra rồi thay đúng ngày bằng giao dịch hoặc commit bảng được hỗ trợ. Retry cùng phạm vi và cùng ứng viên không cộng thêm một ngày nữa.

Phải xử lý cả phạm vi có kết quả rỗng. Nếu chỉ upsert những dòng còn có trong ứng viên, nhóm cũ không còn hợp lệ có thể vẫn nằm ở đích. Thay phạm vi cần đủ nguồn để xác nhận tập mới là hoàn chỉnh.

### 5.4. Áp số gia

`total = total + delta` không idempotent nếu cùng delta có thể được áp lại. Cần định danh điều chỉnh/sự kiện đã áp và giao thức ngăn áp hai lần hoặc một cách tính lại từ sổ sự kiện duy nhất.

Không dùng upsert ghi đè như trạng thái đầy đủ nếu nguồn thực sự cung cấp số gia. Cả hai đều có thể dùng cùng kiểu số nhưng nghĩa khác nhau.

## 6. Ví dụ xuyên suốt: capture B42

### 6.1. Hợp đồng dữ kiện

Nguồn `web` phát trạng thái đầy đủ của đơn. Event ID bất biến trong namespace nguồn; phiên bản tăng theo từng đơn. Amount dùng đơn vị giả định, không gán tên loại tiền.

Bảng sự kiện đích giữ một dòng/sự kiện duy nhất. Bảng trạng thái giữ một dòng/đơn theo phiên bản nguồn cao nhất đã chấp nhận. Đầu vào ban đầu của ví dụ chưa có các sự kiện này ở đích.

Capture B42 chứa:

| Dòng nhận | Event | Đơn | Phiên bản | Amount | Ghi chú |
|---:|---|---|---:|---:|---|
| 1 | E1 | O1 | 1 | 100 | Trạng thái đầu |
| 2 | E1 | O1 | 1 | 100 | Gửi lại cùng sự kiện/payload |
| 3 | E2 | O1 | 2 | 120 | Phiên bản mới của cùng đơn |
| 4 | E3 | O2 | 1 | 50 | Một đơn khác |

Không có thao tác xóa và không có payload xung đột trong capture gốc.

### 6.2. Ba số đếm có nghĩa khác nhau

```text
Lần nhận trong B42: 4
Sự kiện duy nhất:   3 → E1, E2, E3
Đơn hiện tại:       2 → O1 v2, O2 v1
```

Sổ sự kiện có ba trạng thái nguồn. Tổng amount của cả ba sự kiện là 270, nhưng **không phải** tổng giá trị hai đơn hiện tại, vì O1 được đo hai lần ở hai phiên bản.

Bảng trạng thái hiện tại:

| Đơn | Phiên bản | Amount |
|---|---:|---:|
| O1 | 2 | 120 |
| O2 | 1 | 50 |

Tổng trạng thái hiện tại là **170**. Nạp lại B42 không được biến nó thành 340 hoặc tạo O1/O2 thêm dòng.

### 6.3. Chống trùng capture chưa đủ chống trùng xuyên capture

Một capture B43 sau đó chứa:

- E2 được nguồn gửi lại, payload vẫn O1 v2 amount 120.
- E4 mới cho O3 v1 amount 70.

B43 là capture mới, nên ledger capture không được bỏ toàn bộ nó. Nhưng E2 vẫn là sự kiện cũ và không được trở thành một sự kiện mới trong sổ nghiệp vụ.

Sau B43, sổ có E1/E2/E3/E4; bảng trạng thái có O1/O2/O3, tổng `120 + 50 + 70 = 240`. Đây là ví dụ cần cả định danh capture lẫn định danh sự kiện, không chọn một loại để thay mọi loại còn lại.

## 7. Ledger và phạm vi giao dịch

### 7.1. Ledger ghi điều gì?

Một sổ capture có thể giữ:

```text
pipeline_id
capture_id
input_fingerprint hoặc tham chiếu manifest/snapshot
source_range
schema_version
intent: ingest / replay / recompute
processing_generation hoặc phiên bản công bố, nếu cần
status
input/output references
validation results
```

Mã attempt được lưu trong log riêng hoặc bảng liên quan. Không dùng một attempt mới để tự nhận diện cùng capture là một dữ liệu nghiệp vụ mới.

Logic version cần được ghi để truy vết. Nhưng thêm logic version vào khóa rồi nối tiếp cùng sự kiện dưới một khóa mới không tự là cách sửa đúng một bảng được công bố một dòng/sự kiện. Recompute cần cơ chế đầu ra phiên bản hoặc thay phạm vi được định nghĩa riêng.

### 7.2. Claim và dữ liệu trong cùng giao dịch khi khả thi

Một giao thức khái niệm:

```text
BEGIN giao dịch đích

Nhận quyền xử lý capture bằng cơ chế duy nhất/khóa phù hợp.
Nếu capture đã COMMITTED:
    Xác nhận fingerprint/phạm vi đúng cùng thao tác.
    Trả kết quả đã commit thay vì ghi thêm.
Nếu cùng định danh nhưng đầu vào khác:
    Báo xung đột; không tự coi đã xử lý.
Nếu capture chưa commit và được phép xử lý:
    Kiểm tra/ghi sự kiện duy nhất theo namespace + event_id.
    Xử lý payload trùng hoặc xung đột theo chính sách.
    Cập nhật trạng thái theo phiên bản nguồn.
    Chạy các kiểm tra trong phạm vi giao dịch phù hợp.
    Ghi trạng thái COMMITTED và tham chiếu đầu ra.

COMMIT giao dịch đích
```

Cần triển khai bằng cơ chế đồng thời thực sự được đích hỗ trợ. Kiểm tra `SELECT` thấy chưa có rồi `INSERT` ở hai transaction độc lập không tự ngăn cả hai writer cùng xử lý.

Nếu ledger COMMITTED được ghi trước dữ liệu trong một transaction riêng, job có thể lỗi sau đó và retry bỏ qua capture chưa thật sự được ghi. Nếu dữ liệu commit rồi ledger riêng thất bại, retry có thể ghi lại. Các ranh giới này phải được giải quyết, không chỉ thêm một cột status.

### 7.3. Những lệnh SQL chỉ là một phần bảo vệ

PostgreSQL có thể cưỡng chế sổ sự kiện bằng khóa:

```sql
CREATE TABLE ingested_order_events (
    source_namespace VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    order_id VARCHAR(100) NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC NOT NULL,
    PRIMARY KEY (source_namespace, event_id)
);
```

Khóa này ngăn hai dòng cùng event ID tồn tại trong bảng theo cơ chế hệ thống. Nó không tự phát hiện một sự kiện bị producer cấp hai ID khác nhau; không tự so payload khi `ON CONFLICT DO NOTHING`; và không bảo đảm bảng trạng thái, ledger cùng commit nếu các thao tác nằm ngoài cùng giao dịch.

Ở nền tảng không cưỡng chế khóa theo cách này, cần cơ chế ghi, điều phối và kiểm tra tương ứng. Khai báo một constraint chỉ có tính metadata không được coi như đã có cùng bảo đảm thực thi.

## 8. Khi dữ liệu và ledger ở những hệ khác nhau

Không phải kho raw, bảng lakehouse và sổ điều phối cùng tham gia một transaction. Có thể thiết kế:

1. Lưu capture bền với định danh/manifest ổn định.
2. Xác định phiên bản đầu ra hoặc thao tác ghi có thể nhận diện.
3. Công bố qua giao thức bảng/đích được hỗ trợ.
4. Ghi bằng chứng commit đủ để tra lại.
5. Đồng bộ ledger điều phối từ trạng thái có thẩm quyền, có đường xử lý khi xác nhận bị mất.

Nếu client không biết commit thành công hay chưa, nó cần tra kết quả theo cơ chế hỗ trợ hoặc retry một thao tác có hiệu ứng idempotent. Không tự suy “timeout là chưa ghi” rồi nối tiếp lần nữa.

Một tệp marker do ứng dụng tự ghi sau dữ liệu chưa tự biến nhiều thao tác thành transaction. Nếu marker và đầu ra không có cùng giao thức, vẫn cần chứng minh trạng thái nào là nguồn thẩm quyền và cách phục hồi từng điểm lỗi.

Trên lakehouse, dùng giao thức commit của bảng và hiểu phạm vi một bảng/nhiều bảng. Không xóa tệp đích rồi ghi lại bằng đường filesystem ngoài giao thức và gọi đó là công bố nguyên tử.

## 9. Staging, kiểm tra và công bố

```mermaid
flowchart LR
    A[Capture nguồn có phạm vi] --> B[Raw bền và manifest]
    B --> C[Staging theo capture/phiên bản]
    C --> D[Kiểm tra khóa, payload và phiên bản]
    D --> E[Đầu ra ứng viên]
    E --> F[Commit/công bố theo giao thức]
    F --> G[Đối soát và metadata ledger]
    G --> H[Downstream]
```

Staging giúp tách phần chưa kiểm tra khỏi dữ liệu phục vụ. Nhưng staging tự tạo không có nghĩa mọi bản sao đã được xử lý. Cần chọn grain, chống trùng và chính sách lỗi rõ.

Một bảng đã có capture ID vẫn có thể chứa cùng sự kiện ở hai capture. Dữ liệu nguồn lặp hoặc phiên bản xung đột cần được phát hiện trong cả batch và đối chiếu với đích.

Công bố chỉ khi các điều kiện bắt buộc đạt. Nếu sản phẩm cho phép phần dữ liệu tạm, trạng thái đó cần thể hiện rõ; không để “task thành công” thay cho điều kiện sẵn sàng sử dụng.

## 10. Checkpoint và ba điểm lỗi quan trọng

### 10.1. Đọc xong nhưng chưa lưu bền

Nếu checkpoint đã tiến, lần sau bắt đầu sau phạm vi đó trong khi payload không còn. Cần không tiến mốc “đã thu bền” trước ranh giới lưu bền, hoặc có giao thức bảo đảm tương đương.

### 10.2. Đã lưu raw nhưng chưa công bố nghiệp vụ

Checkpoint thu thập có thể tiến nếu có sổ capture bền giữ phần còn chờ xử lý. Trạng thái công bố nghiệp vụ vẫn chưa đạt. Lần tiếp tục có thể đọc raw thay vì gây tải lại nguồn.

Một mốc duy nhất không phân biệt những trạng thái này có thể làm dữ liệu bị bỏ quên dù raw còn nguyên.

### 10.3. Đã commit đích nhưng chưa ACK điều phối/nguồn

Đây là tình huống kinh điển tạo giao lại. Nếu dữ liệu và ledger commit đúng giao thức, retry nhận ra B42 đã có và không tác động thêm. Nếu không dùng cùng transaction, phải có cơ chế tra/bù/xác nhận được kiểm chứng theo kiến trúc.

ACK chỉ nên phản ánh nghĩa được định nghĩa của checkpoint đó: nhận bền, xử lý hay công bố. Không gọi mọi loại ACK là “xong toàn pipeline”.

## 11. Chạy đồng thời và phiên bản công bố

### 11.1. Hai worker cùng capture

Cần quyền sở hữu có cơ chế đồng thời: khóa/ràng buộc/giao thức claim hoặc điều phối được hỗ trợ. Một cờ trong bộ nhớ hoặc đọc status chưa có không bảo đảm chỉ một writer.

Nếu dùng lease hết hạn, worker cũ có thể còn chạy sau khi worker mới nhận việc. Có thể cần thế hệ/fencing hoặc điều kiện commit tương ứng để ngăn bên cũ tiếp tục công bố không hợp lệ. Một lease không tự là khóa giao dịch dữ liệu.

### 11.2. Hai capture có cùng sự kiện

B42 và B43 khác nhau nhưng cùng E2. Kiểm soát capture độc lập không đủ; cơ chế duy nhất hoặc xử lý sự kiện phải an toàn cả khi hai capture commit đồng thời.

Một kiểm tra trùng trước ghi trên snapshot cũ có thể cùng cho “không có”. Cần bảo đảm ở ranh giới commit hoặc điều phối phù hợp, cùng kiểm tra dữ liệu cuối.

### 11.3. Lần nạp bù cũ hoàn tất sau lần mới

Nếu bảng hiện tại chỉ cho phép phiên bản nguồn hoặc mốc chốt tiến lên, một job cũ không được ghi lùi kết quả chỉ vì hoàn tất sau. Cần so phiên bản/generation theo chính sách công bố.

Với phép tính lại có chủ đích áp logic mới, thứ tự số phiên bản nguồn chưa đủ thể hiện mọi quy tắc. Hãy tạo phiên bản sản phẩm hoặc thay phạm vi theo một quyết định rõ, không dùng thời gian hoàn tất task làm thứ tự nghiệp vụ mặc định.

## 12. Những cách chống trùng dễ làm mất dữ liệu

| Cách làm | Vì sao không đủ |
|---|---|
| `SELECT DISTINCT *` | Metadata nhận khác nhau làm bản sao vẫn còn; sự kiện khác có thể trùng payload |
| Giữ một dòng/đơn trong sổ sự kiện | Bỏ các phiên bản hợp lệ của cùng đơn |
| `SUM(DISTINCT amount)` | Hai đơn có cùng tiền vẫn phải tính riêng |
| Sinh khóa mới mỗi lần nhận | Mọi retry trở thành dòng “duy nhất” về kỹ thuật |
| Dùng `updated_at` lớn nhất | Có thể bỏ timestamp bằng nhau, commit muộn, xóa hoặc đường sửa không cập nhật mốc |
| Bỏ mọi xung đột khóa | Che payload thay đổi hoặc nguồn vi phạm ID bất biến |
| Đánh dấu xong trước khi ghi | Retry có thể bỏ cả capture chưa có dữ liệu |
| Tăng retry của nhiều tầng | Có thể tạo nhiều lần áp thao tác và tăng tải ngoài ngân sách |

Không có một câu lệnh chống trùng đúng cho mọi grain. Cần định nghĩa thế nào là cùng sự kiện, cùng phiên bản và cùng thao tác trước khi chọn cơ chế.

## 13. Kiểm chứng bằng fixture và lỗi có kiểm soát

### 13.1. Những kết quả cần so

| Kịch bản | Kỳ vọng theo B42/B43 |
|---|---|
| Nạp B42 một lần | 3 sự kiện, 2 đơn hiện tại, tổng 170 |
| Retry B42 sau commit | Giữ các giá trị trên |
| Đảo thứ tự dòng B42 | Vẫn chọn O1 v2, không phụ thuộc thứ tự vật lý |
| B42 chạy đồng thời hai attempt | Một hiệu ứng theo phạm vi thiết kế |
| Nạp B43 sau B42 | 4 sự kiện, 3 đơn hiện tại, tổng 240 |
| E1 cùng ID nhưng amount đổi | Phát hiện xung đột, không tự bỏ như duplicate thường |
| O1 v1 tới sau v2 | Không ghi lùi trạng thái O1 |
| Lỗi sau raw trước nghiệp vụ | Có đường tiếp tục phần đã lưu |
| Lỗi sau commit trước ACK | Không áp lại capture/sự kiện |

Kiểm tra cả khóa, phiên bản và amount theo từng đơn. Tổng 170 đơn lẻ chưa chứng minh đúng nếu O1/O2 sai giá trị nhưng bù nhau.

### 13.2. Kiểm tra hiệu ứng bên ngoài

Nếu downstream có thông báo, export hoặc cập nhật hệ thống khác, phải kiểm chứng chúng riêng. Hai lần tính cùng kết quả bảng vẫn có thể gửi hai thông báo nếu hành động không có cơ chế ngăn lặp.

Có thể tách ý định tác động ra một sổ có định danh ổn định và quy trình gửi phù hợp, nhưng khả năng của hệ thống nhận vẫn quyết định bảo đảm đầu cuối. Không hứa exactly once cho tác động không nằm trong giao thức đã chứng minh.

### 13.3. Bằng chứng vận hành

Lưu phạm vi, fingerprint/manifest, phiên bản logic, attempt, kết quả kiểm tra và tham chiếu commit. Không cần sao chép payload nhạy cảm đầy đủ vào log.

Metric hữu ích gồm capture chờ lâu, retry, sự kiện giao lại, xung đột cùng ID/phiên bản, trạng thái ghi lùi bị chặn và chênh đối soát. Tỷ lệ duplicate tăng có thể do cơ chế giao lại hoạt động bình thường hoặc do lỗi mới; cần điều tra theo ngữ cảnh.

## 14. Phối hợp dbt, Spark và DataOps

Spark có thể chống trùng, chuẩn bị phiên bản và ghi bảng qua connector được hỗ trợ. Những thao tác như chọn dòng đầu tùy ý không tự xác định đúng bản ghi; dùng thứ tự nguồn và phát hiện xung đột.

Mô hình dbt tăng dần cần grain, khóa và chiến lược ghi phù hợp engine. Cấu hình tên là unique key không được suy tự động là ràng buộc được đích cưỡng chế. Kiểm tra dữ liệu và thử lại trên nền tảng thực vẫn cần.

Bộ điều phối giữ ý định capture ổn định qua retry, tránh tái tạo snapshot hoặc mốc báo cáo mới âm thầm. DataOps phiên bản hóa logic, ledger, schema và quy trình phục hồi. Lineage giúp nhận diện downstream cần tính lại khi logic hoặc dữ liệu cũ được sửa.

Kiểm tra nên chạy theo rủi ro: logic chọn phiên bản, chiến lược ghi, ledger hoặc đồng thời đổi thì cần kiểm chứng tương ứng. Một lần retry thành công trong môi trường không có lỗi chưa đủ thay cho thử điểm lỗi sau commit.

## 15. Bài tập thực hành

### 15.1. Đề bài

Dùng B42/B43 và đúng các quy tắc đã nêu. Trả lời:

1. B42 có bao nhiêu lần nhận, sự kiện duy nhất và đơn hiện tại?
2. Vì sao tổng 270 của sổ sự kiện không phải tổng đơn hiện tại?
3. Lần đầu B42 đã commit dữ liệu và ledger nhưng ACK thất bại. Retry phải làm gì?
4. Khi B43 tới, có được bỏ toàn bộ capture vì chứa E2 đã gặp không?
5. Nếu E2 tới lại với cùng event ID nhưng amount 130, điều gì cần xảy ra?
6. Một worker đọc status chưa có B42 rồi bắt đầu ghi, worker khác làm giống vậy. Vì sao thao tác kiểm tra đó chưa đủ?
7. Nếu chỉ thay logic và muốn tính lại lịch sử, có được đổi attempt ID rồi nối tiếp mọi sự kiện vào cùng bảng duy nhất không?
8. Nêu ít nhất bốn điểm lỗi/phép thử và các bằng chứng cần lưu.

### 15.2. Phần tự đối chiếu

**Câu 1:** 4 lần nhận, 3 sự kiện duy nhất, 2 đơn hiện tại. O1 dùng v2 amount 120, O2 v1 amount 50.

**Câu 2:** Sổ gồm O1 v1 100 và O1 v2 120, cùng O2 50. Cộng 270 đo các giá trị trên nhiều trạng thái, không phải trạng thái mỗi đơn một lần. Tổng hiện tại là 170.

**Câu 3:** Nhận diện cùng capture/phạm vi/fingerprint đã COMMITTED và trả trạng thái tương ứng, không ghi thêm. Log attempt có thể tăng. Cần kiểm chứng dữ liệu và ledger thật sự nằm trong giao thức commit đã thiết kế.

**Câu 4:** Không. B43 còn E4 mới cho O3 amount 70. Xử lý theo event/phiên bản: E2 không tạo sự kiện mới, E4 được chấp nhận. Kết quả sổ có 4 sự kiện, trạng thái 3 đơn, tổng 240.

**Câu 5:** Đây là payload xung đột với ID bất biến theo hợp đồng. Không tự chọn 120/130 hoặc bỏ qua không dấu vết. Cần chặn/cách ly phạm vi và xác minh theo chính sách nguồn/đơn vị sở hữu.

**Câu 6:** Hai worker có thể cùng đọc thấy chưa có trước khi ai commit. Cần cơ chế nhận quyền hoặc ràng buộc/giao thức đồng thời có hiệu lực ở ranh giới ghi, không chỉ một phép kiểm tra không đồng bộ.

**Câu 7:** Không. Attempt mới không phải sự kiện nghiệp vụ mới. Tính lại cần đầu ra ứng viên/phiên bản hoặc thay phạm vi theo hợp đồng; giữ định danh và provenance đủ để không nhân dữ liệu.

**Câu 8:** Thử lỗi trước lưu bền, sau raw trước công bố, sau commit trước ACK, hai writer cùng capture, sự kiện trùng xuyên capture, phiên bản cũ đến sau và payload xung đột. Lưu input manifest/snapshot, fingerprint có ranh giới, phiên bản logic, mã capture/attempt, kết quả kiểm tra và tham chiếu commit. Giá trị kỳ vọng phải được đối chiếu theo khóa và trạng thái.

## 16. Câu hỏi tự kiểm tra

- Tại sao khóa tự tăng có thể duy nhất nhưng bảng vẫn trùng nghiệp vụ?
- Khi nào raw được phép giữ bản gửi lại mà bảng sự kiện không được phép tính thêm?
- Khóa duy nhất kết hợp bỏ qua xung đột đã đủ phát hiện payload thay đổi chưa?
- Một ledger cần có quan hệ thế nào với dữ liệu để không đánh dấu nhầm đã xử lý?
- Khi đầu ra là số gia thay vì trạng thái đầy đủ, bảo vệ retry khác ở điểm nào?
- Phạm vi nào cần được nêu trước khi dùng cụm từ exactly once?

Khả năng tái chạy xuất phát từ định danh và ranh giới hiệu ứng, không chỉ từ cơ chế thử lại. Khi capture, sự kiện, phiên bản, ledger và công bố được thiết kế cùng nhau, nhóm có thể nhận dữ liệu nhiều lần nhưng giữ trạng thái nghiệp vụ đúng, phục hồi sau lỗi và giải thích những thay đổi có chủ đích.