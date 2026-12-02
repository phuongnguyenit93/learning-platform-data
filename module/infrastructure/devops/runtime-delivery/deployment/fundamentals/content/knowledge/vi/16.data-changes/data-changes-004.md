# Chuyển dữ liệu lịch sử theo từng phần có thể theo dõi

Khi ứng dụng thay đổi schema hoặc cách lưu trữ, dữ liệu đã tồn tại thường cần được chuyển sang cấu trúc mới. Với bảng có hàng triệu bản ghi, việc cập nhật tất cả trong một transaction lớn có thể khóa tài nguyên lâu, tạo tải đột biến, làm đầy transaction log hoặc khiến tiến trình không thể tiếp tục khi gặp lỗi giữa chừng. Một cách an toàn hơn là chia dữ liệu lịch sử thành các lô nhỏ, xử lý từng lô, lưu tiến độ và xác minh kết quả sau mỗi bước.

Quá trình này thường được gọi là **backfill** hoặc **batch migration**. Mỗi lô có phạm vi xác định, giới hạn số bản ghi hoặc thời gian xử lý và có thể được chạy lại an toàn. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, chuyển dữ liệu theo từng phần giúp phối hợp thay đổi dữ liệu với rollout ứng dụng, giữ hệ thống phục vụ trong lúc migration và cung cấp bằng chứng để quyết định tiếp tục, tạm dừng hoặc phục hồi.

## 1. Vì sao nên chuyển dữ liệu theo từng phần?

Một migration xử lý toàn bộ dữ liệu trong một lần có thể gặp nhiều vấn đề:

- **Transaction quá lớn:** transaction kéo dài giữ lock, tăng transaction log hoặc undo data, làm ảnh hưởng truy vấn của ứng dụng.
- **Tải tăng đột ngột:** CPU, I/O, buffer pool và replication lag có thể tăng cao, khiến workload đang phục vụ người dùng bị chậm.
- **Khó phục hồi:** nếu tiến trình lỗi gần cuối, phải xác định phần nào đã commit và phần nào cần chạy lại.
- **Thời gian triển khai khó dự đoán:** kích thước dữ liệu và tốc độ xử lý có thể khác nhau giữa môi trường thử nghiệm và production.
- **Khó quan sát:** một câu lệnh chạy lâu không cho biết rõ tiến độ, tốc độ xử lý hoặc vị trí bản ghi gây lỗi.

Batch migration chia công việc thành các đơn vị nhỏ hơn. Mỗi lô có thể commit độc lập, ghi nhận checkpoint và được thử lại mà không làm lặp tác dụng phụ. Nhóm có thể điều chỉnh kích thước lô, tốc độ xử lý và khoảng nghỉ để cân bằng giữa thời gian hoàn tất với tải của hệ thống.

Chuyển theo từng phần không tự động bảo đảm tính đúng đắn. Cần xác định tập dữ liệu nguồn, cách xử lý bản ghi thay đổi trong lúc backfill, tính idempotent, cách xác minh và điều kiện kết thúc trước khi chạy ở production.

## 2. Xác định phạm vi và đích chuyển đổi

Trước khi chạy, cần mô tả chính xác dữ liệu nào phải chuyển và kết quả mong đợi là gì.

**Nguồn dữ liệu:** bảng, collection, partition, object store hoặc tập bản ghi lịch sử cần xử lý. Xác định điều kiện chọn bản ghi, ví dụ bản ghi trước một thời điểm, chưa có giá trị ở trường mới hoặc thuộc một nhóm trạng thái nhất định.

**Đích dữ liệu:** cột mới, bảng mới, định dạng mới, kho lưu trữ mới hoặc cấu trúc đã chuẩn hóa. Mỗi bản ghi nguồn cần có quy tắc ánh xạ rõ ràng sang đích.

**Quy tắc chuyển đổi:** xác định cách xử lý giá trị null, dữ liệu không hợp lệ, đơn vị đo, múi giờ, encoding, enum cũ và các trường hợp ngoại lệ. Quy tắc cần xác định được cùng một đầu vào sẽ cho cùng một kết quả mong đợi.

**Phạm vi thời gian:** xác định bản ghi nào thuộc lịch sử tại thời điểm bắt đầu và cách xử lý bản ghi được tạo hoặc cập nhật sau mốc đó.

**Điều kiện hoàn tất:** không chỉ là worker đã duyệt hết danh sách ID. Cần xác nhận số bản ghi được chuyển, số bản ghi bỏ qua có lý do, số lỗi còn lại và các invariant dữ liệu sau chuyển đổi.

Nên lưu phiên bản của migration logic và tham số chạy như source revision, target schema version, thời điểm bắt đầu, watermark và batch size. Điều này giúp tái dựng chính xác cách dữ liệu được chuyển nếu cần điều tra.

## 3. Chia tập dữ liệu thành các batch

Một batch là một phần dữ liệu được xử lý và xác nhận độc lập. Có thể chia theo khóa chính, khoảng thời gian, partition, tenant hoặc một thuộc tính có chỉ mục.

### Chia theo khoảng khóa

Nếu bảng có khóa tăng dần và phân bố phù hợp, có thể xử lý từng khoảng ID: từ `last_id + 1` đến một giới hạn tiếp theo. Cách này dễ ghi checkpoint và tránh phải quét lại phần đã hoàn tất.

```text
Batch 1: id 1       đến 10,000
Batch 2: id 10,001  đến 20,000
Batch 3: id 20,001  đến 30,000
...
```

Các khoảng trên chỉ minh họa. Kích thước phù hợp phụ thuộc số hàng, kích thước bản ghi, index, độ phức tạp chuyển đổi và năng lực database. Nếu ID có khoảng trống, batch vẫn có thể tiến bằng cách truy vấn các ID thực tế trong khoảng.

### Keyset pagination

Với bảng lớn, keyset pagination thường ổn định hơn việc dùng `OFFSET` lớn. Thay vì bỏ qua một số lượng hàng ngày càng tăng, truy vấn lấy các bản ghi có khóa lớn hơn checkpoint cuối cùng:

```sql
SELECT id, legacy_value
FROM source_records
WHERE id > :last_id
  AND id <= :high_watermark
ORDER BY id
LIMIT :batch_size;
```

Sau khi batch được xử lý và commit thành công, checkpoint có thể cập nhật thành ID cuối cùng đã hoàn tất. Cách này hiệu quả khi khóa có thứ tự và có index phù hợp. Nếu dùng khóa ghép, chẳng hạn `(created_at, id)`, thứ tự và điều kiện tiếp tục cần bao gồm toàn bộ khóa để không bỏ sót bản ghi trùng timestamp.

### Chia theo thời gian hoặc partition

Với dữ liệu có partition theo ngày/tháng hoặc trường thời gian được index, có thể chuyển từng partition hoặc từng cửa sổ thời gian. Cách này hữu ích cho log, event và dữ liệu lịch sử. Cần chú ý múi giờ, ranh giới thời gian và bản ghi đến muộn.

### Chia theo tenant hoặc nhóm nghiệp vụ

Với hệ thống multi-tenant, có thể chuyển lần lượt theo tenant hoặc nhóm tenant. Cách này giúp giới hạn blast radius và dễ đối chiếu dữ liệu theo khách hàng. Tuy nhiên, tenant có kích thước rất khác nhau; không nên giả định mỗi tenant có cùng khối lượng công việc.

Không nên chọn cách chia chỉ vì dễ viết truy vấn. Phân vùng batch cần hỗ trợ checkpoint đáng tin cậy, truy vấn hiệu quả và khả năng cô lập tải.

## 4. Checkpoint để tiếp tục sau gián đoạn

Checkpoint ghi nhận tiến độ đã hoàn tất để tiến trình có thể tiếp tục sau khi worker restart, node mất kết nối hoặc migration được tạm dừng.

Một checkpoint tối thiểu có thể chứa:

- Migration ID và phiên bản logic chuyển đổi.
- Phạm vi nguồn hoặc partition đang xử lý.
- Khóa cuối cùng đã hoàn tất hoặc cursor tiếp theo.
- Watermark giới hạn tập dữ liệu của lần chạy.
- Số batch đã commit, số bản ghi xử lý và số bản ghi lỗi.
- Trạng thái migration: pending, running, paused, completed hoặc failed.
- Thời điểm cập nhật và thông tin worker sở hữu lease nếu có chạy song song.

Checkpoint chỉ được tiến lên sau khi các thay đổi dữ liệu của batch đã commit thành công. Nếu ghi checkpoint trước rồi transaction dữ liệu thất bại, lần chạy tiếp theo có thể bỏ qua bản ghi chưa chuyển. Nếu dữ liệu đã commit nhưng checkpoint chưa ghi, batch có thể chạy lại; vì vậy, phép chuyển đổi phải idempotent.

Với database hỗ trợ transaction phù hợp, có thể cập nhật dữ liệu của batch và checkpoint trong cùng transaction nếu chúng nằm trong cùng ranh giới giao dịch. Nếu checkpoint được lưu ở hệ thống khác, cần thiết kế để trường hợp một bên thành công còn bên kia thất bại vẫn có thể chạy lại an toàn.

Khi có nhiều worker, cần cơ chế lease, khóa hoặc phân vùng công việc để tránh hai worker xử lý cùng một batch ngoài chủ đích. Lease cần có thời hạn và khả năng gia hạn; khi worker chết, worker khác có thể nhận lại phần việc sau khi xác minh trạng thái commit.

## 5. Thiết kế phép chuyển đổi idempotent

Một thao tác idempotent có thể được thực hiện nhiều lần mà trạng thái cuối cùng vẫn giống như chỉ thực hiện một lần. Đây là điều kiện quan trọng vì batch có thể bị retry sau timeout hoặc mất kết nối dù database đã commit.

Một số cách tăng tính idempotent:

- Chỉ cập nhật đích khi giá trị chưa được chuyển hoặc khi version nguồn mới hơn version đã xử lý.
- Dùng khóa duy nhất ổn định để upsert thay vì insert không kiểm soát.
- Ghi migration version hoặc trạng thái đã xử lý cùng bản ghi đích.
- Tránh tăng bộ đếm hoặc cộng dồn giá trị nếu không có khóa chống lặp.
- Dùng transaction để cập nhật dữ liệu liên quan trong cùng batch.
- Với thao tác gọi hệ thống ngoài, dùng idempotency key hoặc outbox/inbox pattern phù hợp.

Ví dụ, nếu `legacy_status` được ánh xạ sang `normalized_status`, câu lệnh cập nhật có thể chỉ ghi khi trường đích còn null hoặc chưa mang version chuyển đổi hiện tại. Khi batch chạy lại, các bản ghi đã được xử lý sẽ không bị biến đổi thêm lần nữa.

Idempotence cần xét cả dữ liệu nguồn thay đổi. Nếu một bản ghi được cập nhật nghiệp vụ sau khi backfill, chạy lại một batch cũ không được ghi đè giá trị mới bằng kết quả tính từ snapshot cũ. Cần có version, `updated_at`, row version hoặc điều kiện compare-and-set để tránh ghi đè thay đổi mới.

## 6. Xử lý dữ liệu phát sinh trong lúc backfill

Trong production, ứng dụng có thể tiếp tục tạo và cập nhật dữ liệu khi migration lịch sử đang chạy. Nếu chỉ quét một lần, có thể bỏ sót bản ghi mới hoặc trạng thái thay đổi sau khi batch đã đọc nguồn.

Một số chiến lược thường dùng:

**Giới hạn bằng high watermark:** ghi nhận mốc dữ liệu ban đầu, ví dụ ID lớn nhất hoặc thời điểm bắt đầu. Backfill xử lý đến mốc đó; dữ liệu mới hơn được xử lý bằng luồng riêng hoặc một lượt catch-up sau đó.

**Dual-write có kiểm soát:** trong giai đoạn chuyển tiếp, ứng dụng ghi cả cấu trúc cũ và mới. Cần bảo đảm hai lần ghi nhất quán, có xử lý lỗi một phía thành công và quan sát được sai lệch. Dual-write đơn giản ở hai câu lệnh không cùng transaction có thể tạo dữ liệu lệch.

**Change Data Capture (CDC):** ghi nhận thay đổi phát sinh sau watermark từ transaction log hoặc cơ chế change stream, rồi áp dụng vào đích. Cần quản lý thứ tự, offset, duplicate event và khả năng replay.

**Catch-up pass:** sau khi backfill lịch sử hoàn tất, chạy một hoặc nhiều lượt đối chiếu để xử lý bản ghi mới hoặc thay đổi trong thời gian chuyển đổi.

**Tạm dừng ghi trong cửa sổ bảo trì:** phù hợp khi downtime được chấp nhận và dữ liệu cần một điểm nhất quán đơn giản. Cần tính cả thời gian drain writer, chuyển dữ liệu và xác minh.

Chiến lược được chọn cần xác định nguồn nào là authoritative trong từng giai đoạn. Nếu cả cấu trúc cũ và mới đều có thể được cập nhật độc lập mà không có quy tắc phân xử, hệ thống có thể không biết giá trị nào là đúng.

## 7. Điều chỉnh batch size và tốc độ xử lý

Batch lớn giảm overhead điều phối và số lần commit, nhưng tăng thời gian transaction, lượng lock, bộ nhớ và tác động khi retry. Batch nhỏ giảm phạm vi mỗi transaction và dễ điều tiết hơn, nhưng có thể tăng overhead và kéo dài tổng thời gian migration.

Nên bắt đầu với batch size thận trọng trên dữ liệu gần production, đo thời gian xử lý và tải, sau đó điều chỉnh. Có thể dùng các giới hạn:

- Số bản ghi tối đa trong một batch.
- Thời gian tối đa cho một transaction.
- Số batch chạy đồng thời.
- Giới hạn CPU, I/O hoặc connection mà migration được phép dùng.
- Khoảng nghỉ giữa các batch.
- Tốc độ tối đa theo số bản ghi hoặc byte mỗi giây.

Nếu database đang có latency cao, replication lag tăng hoặc lock wait vượt ngưỡng, worker nên giảm tốc độ hoặc tạm dừng. Không nên cố đạt tốc độ backfill cao bằng cách làm suy giảm dịch vụ đang phục vụ người dùng.

Một cơ chế adaptive throttling có thể tăng tốc khi hệ thống còn headroom và giảm tốc khi metric vượt ngưỡng. Dù tự động hay thủ công, quy tắc throttle cần có giới hạn và hành vi an toàn khi metric không có dữ liệu.

## 8. Retry, lỗi bản ghi và xử lý ngoại lệ

Không phải mọi lỗi đều nên retry giống nhau.

**Lỗi tạm thời:** timeout, deadlock, lỗi kết nối hoặc throttling có thể được retry với exponential backoff và jitter. Cần giới hạn số lần thử và tổng thời gian.

**Lỗi dữ liệu:** giá trị không hợp lệ, encoding sai hoặc thiếu thông tin bắt buộc thường không tự hết khi retry. Ghi lại bản ghi vào danh sách lỗi hoặc dead-letter store với lý do và định danh để xử lý riêng.

**Lỗi logic chuyển đổi:** sai mapping hoặc bug trong migration cần dừng batch hoặc toàn bộ migration tùy phạm vi. Không nên tiếp tục hàng loạt khi kết quả đang sai.

**Lỗi quyền hoặc cấu hình:** credential hết hạn, thiếu quyền hoặc đích sai cần dừng và sửa nguyên nhân; retry liên tục không giải quyết được.

Nếu cho phép bỏ qua bản ghi lỗi, phải ghi nhận số lượng, ID, loại lỗi và quy tắc xử lý. Không được âm thầm bỏ qua vì có thể khiến migration được đánh dấu hoàn tất dù dữ liệu còn thiếu. Các bản ghi bị cách ly cần được đối chiếu và xử lý trước khi chuyển trạng thái hoàn tất cuối cùng.

## 9. Theo dõi tiến độ và chất lượng dữ liệu

Một migration có thể chạy nhiều giờ hoặc nhiều ngày, vì vậy cần quan sát cả tiến độ lẫn tác động lên hệ thống.

Các chỉ số tiến độ hữu ích:

- Tổng số bản ghi ước tính trong phạm vi và số bản ghi đã xử lý.
- Số batch hoàn tất, batch đang chạy và batch chờ.
- Khóa hoặc watermark cuối cùng đã hoàn tất.
- Tốc độ xử lý theo thời gian và thời gian ước tính còn lại.
- Số bản ghi lỗi, bị bỏ qua có lý do hoặc phải đưa vào quarantine.
- Số lần retry, batch thất bại và thời gian xử lý mỗi batch.

Các chỉ số tác động hệ thống:

- Database CPU, memory, I/O, query latency và lock wait.
- Transaction log/undo growth, replication lag và connection count.
- Request latency, error rate và saturation của ứng dụng đang phục vụ.
- Queue backlog, consumer lag và tốc độ phát sinh dữ liệu mới.

Không nên chỉ dùng phần trăm hoàn thành làm bằng chứng đúng đắn. Một migration báo 100% vẫn có thể chuyển sai giá trị hoặc bỏ sót bản ghi. Cần đối soát số lượng, tổng hợp theo nhóm và các invariant nghiệp vụ.

## 10. Đối soát dữ liệu sau mỗi giai đoạn

Đối soát (reconciliation) kiểm tra dữ liệu đích có phản ánh đúng dữ liệu nguồn theo quy tắc chuyển đổi hay không. Có thể thực hiện theo nhiều mức:

**Đếm bản ghi:** so sánh số lượng bản ghi trong phạm vi nguồn với số lượng bản ghi đích tương ứng. Cần tính đến bản ghi hợp lệ bị loại theo quy tắc và bản ghi đã tồn tại từ trước.

**Đối chiếu theo partition hoặc batch:** so sánh số lượng và trạng thái theo khoảng ID, tenant hoặc thời gian để khoanh vùng sai lệch.

**Tổng hợp nghiệp vụ:** so sánh tổng tiền, số đơn theo trạng thái, số sự kiện hoặc các giá trị tổng hợp có ý nghĩa. Tổng số hàng bằng nhau không chứng minh nội dung từng hàng đúng.

**Kiểm tra mẫu và invariant:** lấy mẫu bản ghi để so sánh từng trường; kiểm tra khóa duy nhất, quan hệ tham chiếu, constraint và quy tắc nghiệp vụ.

**Checksum hoặc hash:** có thể tính checksum theo partition để phát hiện khác biệt, nhưng cần chuẩn hóa thứ tự, encoding, null và biểu diễn dữ liệu. Hash tổng thể không cho biết sai lệch nằm ở đâu; nên chia theo nhóm để điều tra dễ hơn.

Đối soát cần tính đến thay đổi đồng thời. Nếu nguồn tiếp tục được cập nhật, hai phía có thể khác nhau tại thời điểm truy vấn dù migration đúng. Cần dùng snapshot, watermark hoặc một quy trình catch-up để so sánh trên cùng phạm vi và thời điểm logic.

## 11. Ví dụ: backfill trạng thái đơn hàng

Giả sử hệ thống `orders-api` có bảng `orders` với trường `legacy_status`. Phiên bản mới cần dùng `normalized_status` để chuẩn hóa trạng thái theo một tập giá trị mới. Bảng có hàng chục triệu đơn hàng và ứng dụng vẫn tiếp tục nhận đơn.

Nhóm có thể thực hiện theo trình tự:

1. Thêm `normalized_status` theo cách tương thích, chưa xóa `legacy_status`.
2. Phát hành ứng dụng có thể đọc cả hai trường và ghi theo quy tắc chuyển tiếp đã xác định. Xác định rõ trường nào là nguồn chuẩn trong giai đoạn này.
3. Ghi lại high watermark là ID lớn nhất tại thời điểm bắt đầu backfill.
4. Chạy worker theo keyset pagination, mỗi batch lấy một khoảng ID nhỏ hơn hoặc bằng watermark, ánh xạ trạng thái và cập nhật đích theo điều kiện idempotent.
5. Sau khi dữ liệu của batch commit, cập nhật checkpoint đến ID cuối cùng đã xử lý.
6. Điều chỉnh tốc độ dựa trên database latency, lock wait và replication lag. Nếu vượt ngưỡng, giảm batch hoặc tạm dừng.
7. Theo dõi các bản ghi mới và thay đổi sau watermark bằng dual-write hoặc CDC; sau backfill lịch sử, chạy catch-up pass.
8. Đối soát số lượng theo trạng thái, kiểm tra mẫu và xác minh các invariant như đơn đã hủy không bị chuyển thành đang giao.
9. Chỉ chuyển ứng dụng sang đọc trường mới làm nguồn chính sau khi sai lệch nằm trong ngưỡng cho phép và các consumer đã tương thích.
10. Giữ trường cũ trong cửa sổ rollback; chỉ loại bỏ ở một release sau khi xác nhận không còn phụ thuộc.

Nếu worker bị dừng sau khi cập nhật một batch nhưng trước khi ghi checkpoint, batch có thể được chạy lại. Điều kiện cập nhật và version migration giúp lần chạy lại không tạo trạng thái sai. Nếu bản ghi được cập nhật bởi luồng nghiệp vụ sau khi worker đọc nó, điều kiện version hoặc `updated_at` giúp tránh ghi đè thay đổi mới bằng giá trị tính từ dữ liệu cũ.

## 12. Tạm dừng, tiếp tục và kết thúc migration

Một migration vận hành tốt cần hỗ trợ pause/resume có kiểm soát. Khi tạm dừng, worker nên hoàn tất hoặc rollback batch hiện tại, ghi checkpoint đã commit và giải phóng lease. Khi tiếp tục, worker đọc checkpoint, xác minh migration version và điều kiện nguồn/đích rồi mới chạy batch kế tiếp.

Không nên sửa thủ công checkpoint để bỏ qua một khoảng dữ liệu nếu chưa xác minh các bản ghi trong khoảng đó. Nếu cần chạy lại một partition, phải có cách xác định phạm vi và bảo đảm idempotence.

Điều kiện kết thúc nên bao gồm:

- Tất cả batch trong phạm vi watermark đã hoàn tất.
- Các thay đổi phát sinh sau watermark đã được catch-up hoặc xử lý bằng luồng đồng bộ.
- Không còn lỗi dữ liệu chưa được phân loại và giải quyết.
- Đối soát số lượng, checksum hoặc invariant đạt tiêu chí chấp nhận.
- Ứng dụng và consumer đã chuyển sang đọc/ghi cấu trúc đích theo kế hoạch.
- Có bản ghi kết quả, migration version, thời điểm hoàn tất và người hoặc pipeline xác nhận.

Chỉ đánh dấu migration completed khi tất cả điều kiện đã đạt. Nếu còn bản ghi được quarantine, trạng thái nên thể hiện rõ migration hoàn tất một phần hoặc chờ xử lý, không nên che giấu phần thiếu.

## 13. Rollback và phục hồi khi backfill có vấn đề

Không phải mọi batch migration đều có thể rollback bằng cách chạy ngược một câu lệnh. Một số chuyển đổi làm mất thông tin hoặc gộp nhiều giá trị nguồn thành một giá trị đích. Trước khi chạy, cần phân loại khả năng đảo ngược:

- **Có thể đảo ngược:** giá trị nguồn được giữ nguyên và mapping ngược không mất thông tin.
- **Có thể khôi phục từ nguồn:** dữ liệu đích có thể được tạo lại từ dữ liệu nguồn còn nguyên.
- **Không thể đảo ngược trực tiếp:** chuyển đổi làm mất độ chính xác, xóa thông tin hoặc gọi hệ thống ngoài.

Các biện pháp giảm rủi ro:

- Giữ nguyên trường hoặc bảng nguồn trong cửa sổ rollback.
- Backup/snapshot theo chính sách và xác minh khả năng restore.
- Ghi migration version và batch ID để biết dữ liệu nào đã được xử lý.
- Có chế độ dry-run hoặc chạy thử trên bản sao dữ liệu đại diện.
- Dừng tự động khi tỷ lệ lỗi hoặc sai lệch vượt ngưỡng.
- Có quy trình roll-forward nếu dữ liệu đã chuyển không thể quay ngược.

Nếu phát hiện mapping sai, cần dừng worker, xác định các batch và bản ghi đã bị ảnh hưởng, sau đó chọn phục hồi từ nguồn, chạy correction migration hoặc restore theo kế hoạch. Không tiếp tục chạy batch tiếp theo với logic sai chỉ để đạt 100% tiến độ.

## 14. Những lỗi thường gặp khi backfill dữ liệu lịch sử

**Dùng OFFSET lớn trên bảng lớn:** truy vấn phải bỏ qua ngày càng nhiều hàng và có thể chậm dần. Ưu tiên keyset pagination hoặc partition phù hợp.

**Checkpoint ghi trước dữ liệu:** tiến độ vượt trước trạng thái commit, khiến bản ghi bị bỏ sót khi chạy lại. Chỉ cập nhật checkpoint sau khi batch được xác nhận.

**Phép chuyển đổi không idempotent:** retry làm nhân đôi giá trị, tạo bản ghi trùng hoặc ghi đè trạng thái mới. Thiết kế khóa duy nhất, version và điều kiện cập nhật.

**Không tính dữ liệu phát sinh đồng thời:** backfill kết thúc nhưng bản ghi mới hoặc bản ghi vừa thay đổi không được chuyển. Dùng watermark, CDC, dual-write hoặc catch-up pass.

**Batch quá lớn hoặc chạy quá nhiều worker:** database bị lock, I/O tăng và ứng dụng phục vụ người dùng bị chậm. Điều chỉnh batch size, concurrency và throttle.

**Bỏ qua bản ghi lỗi:** migration báo hoàn tất nhưng dữ liệu thiếu. Cần quarantine, phân loại và đối soát các bản ghi lỗi.

**Chỉ đếm số hàng:** số lượng bằng nhau nhưng giá trị hoặc quan hệ nghiệp vụ sai. Bổ sung kiểm tra invariant, tổng hợp và sampling.

**Xóa cấu trúc cũ quá sớm:** phiên bản cũ không thể rollback hoặc consumer chưa chuyển. Tách bước contract khỏi backfill ban đầu.

## 15. Checklist trước khi chạy batch migration

Trước khi chạy trên dữ liệu thật, hãy xác nhận:

- Phạm vi nguồn, đích và quy tắc ánh xạ được mô tả rõ.
- Đã xác định high watermark hoặc cách bao phủ dữ liệu phát sinh đồng thời.
- Batch key có thứ tự ổn định và truy vấn có index phù hợp.
- Batch size, concurrency, timeout và throttle đã được thử nghiệm.
- Checkpoint chỉ tiến sau khi dữ liệu batch commit.
- Phép chuyển đổi idempotent và không ghi đè cập nhật nghiệp vụ mới.
- Có cơ chế pause/resume và phân quyền worker phù hợp.
- Retry phân biệt lỗi tạm thời với lỗi dữ liệu hoặc lỗi logic.
- Bản ghi lỗi được ghi nhận, quarantine và có quy trình xử lý.
- Có metric tiến độ, tác động database và ảnh hưởng đến ứng dụng.
- Có đối soát theo batch/partition và invariant nghiệp vụ.
- Backup, khả năng phục hồi hoặc kế hoạch roll-forward đã được xác định.
- Cấu trúc nguồn được giữ cho đến khi hết phụ thuộc và cửa sổ rollback.
- Điều kiện hoàn tất và người xác nhận được ghi rõ.

Chuyển dữ liệu lịch sử theo từng phần giúp một migration lớn trở thành chuỗi công việc nhỏ, có checkpoint, có thể điều tiết và có thể xác minh. Khi phạm vi dữ liệu, watermark, tính idempotent, xử lý thay đổi đồng thời và tiêu chí đối soát được thiết kế ngay từ đầu, nhóm có thể chuyển đổi dữ liệu trong lúc dịch vụ tiếp tục hoạt động mà vẫn kiểm soát được tải và khả năng phục hồi.
