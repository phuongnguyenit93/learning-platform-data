# Lựa chọn tải toàn bộ, tải tăng dần và snapshot định kỳ

Một bảng nguồn có thể được đọc toàn bộ mỗi đêm, chỉ lấy những thay đổi mới hoặc chụp lại trạng thái theo các mốc định kỳ. Cả ba cách đều xuất hiện trong thu thập theo lô, nhưng không trả lời cùng một câu hỏi. Đọc toàn bộ nói về phạm vi trích xuất; tải tăng dần cần cơ chế nhận diện thay đổi; snapshot định kỳ chủ động lưu các trạng thái theo thời gian.

Lựa chọn ảnh hưởng đến tải lên hệ thống nguồn, lịch sử có thể tái dựng, cách phản ánh xóa, khả năng chạy lại và điều kiện công bố. Một nền tảng warehouse hoặc lakehouse thường kết hợp các cách: tải nền ban đầu, cập nhật tăng dần, rồi dùng snapshot hoặc đối soát định kỳ để kiểm tra và bổ sung.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt phạm vi đọc nguồn, cách ghi đích và cách giữ lịch sử.
- So sánh tải toàn bộ, tải tăng dần và snapshot định kỳ theo yêu cầu thực tế.
- Chọn dấu mốc tăng dần phù hợp và nhận diện giới hạn của timestamp hoặc ID tăng.
- Thiết kế xử lý cập nhật/xóa, snapshot không đầy đủ và dữ liệu đến muộn.
- Lập trình tự tiếp nhận, checkpoint, kiểm tra và công bố có tính lặp an toàn.
- Xây phương án kết hợp cùng bằng chứng đối soát trong pipeline Spark, dbt và DataOps.

## 2. Ba quyết định cần được tách riêng

### 2.1. Đọc bao nhiêu từ nguồn?

- Đọc toàn bộ phạm vi được chỉ định.
- Đọc phần mới/thay đổi từ một mốc đã biết.
- Đọc một phạm vi để sửa hoặc backfill.

Đây là quyết định về **trích xuất**. Một lần đọc toàn bộ có thể ghi đè bảng hiện tại hoặc thêm một snapshot mới. Một lần đọc tăng dần có thể append sự kiện hoặc merge trạng thái, tùy hợp đồng.

### 2.2. Ghi như thế nào ở đích?

| Cách ghi | Ý nghĩa | Điều cần bảo vệ |
|---|---|---|
| Append | Thêm dòng mới | Grain sự kiện/lần nhận và gửi lại |
| Upsert/merge | Thêm mới hoặc cập nhật theo khóa | Phiên bản, nhiều dòng nguồn cùng khóa, xung đột |
| Thay toàn bộ | Đổi toàn bộ trạng thái đích trong phạm vi | Đầu vào phải đầy đủ, công bố không ghi dở |
| Thay partition/phạm vi | Xây lại một phần đã xác định | Đủ dữ liệu cho phần thay, không tác động ngoài phạm vi |
| Ghi snapshot mới | Giữ một ảnh trạng thái có định danh | Tính đầy đủ, mốc chụp, khóa snapshot và vòng đời |

Không suy từ chữ incremental rằng engine tự biết cách xử lý xóa hoặc chống trùng. Những hành vi đó phải được thiết kế và kiểm chứng.

### 2.3. Giữ loại lịch sử nào?

Có thể giữ:

```text
Chỉ trạng thái hiện tại
Những trạng thái quan sát được tại các mốc snapshot
Mọi phiên bản thay đổi được nguồn cung cấp
Sự kiện nghiệp vụ được nguồn xác nhận
```

Bốn lựa chọn khác nhau. Snapshot mỗi ngày không tự lưu mọi trạng thái trong ngày. Một bảng hiện tại được upsert không tự có lịch sử chỉ vì pipeline chạy tăng dần.

## 3. Tải toàn bộ: đọc đủ phạm vi tại một mốc được xác định

### 3.1. Phạm vi phải được mô tả rõ

“Tải toàn bộ” có thể là toàn bảng khách hàng, toàn dữ liệu của một đối tác hoặc toàn tháng cần xây lại. Cần biết tập đầy đủ trong phạm vi đó và thời điểm dữ liệu được đọc.

Không nhất thiết phải đọc mọi dữ liệu của cả hệ thống. Chọn cột, nguồn và khoảng dữ liệu theo mục đích/quyền đã xác định.

### 3.2. Quy trình điển hình

```text
Xác định phạm vi và ảnh nguồn
→ trích xuất toàn phạm vi
→ ghi vào vùng chuẩn bị có định danh
→ kiểm tra số lượng/khóa/giá trị và độ đầy đủ
→ thay trạng thái đích hoặc công bố snapshot mới
```

Nếu đọc nhiều trang hoặc nhiều bảng, cần hiểu tính nhất quán của ảnh nguồn. Đọc trang đầu trước cập nhật và trang cuối sau cập nhật có thể tạo một tập không từng tồn tại đầy đủ tại một thời điểm.

Có thể dùng snapshot/transaction đọc phù hợp, bản xuất được nguồn quản lý hoặc cơ chế khác được hỗ trợ. Không mặc định mọi API có phân trang đều cung cấp snapshot nhất quán.

### 3.3. Khi nào đáng cân nhắc?

- Dữ liệu tương đối nhỏ hoặc thay đổi ít nhưng không có cơ chế lấy thay đổi đáng tin cậy.
- Nguồn cung cấp bản xuất hoàn chỉnh theo kỳ.
- Cần khởi tạo nền ban đầu.
- Cần xây lại một phạm vi hoặc đối soát sau sự cố.
- Đơn giản vận hành có giá trị hơn phần chi phí đọc được tiết kiệm ở quy mô hiện tại.

Không có ngưỡng số dòng chung để kết luận toàn bộ quá lớn. Cần đo byte, thời gian, mức đồng thời, tải nguồn, hạn hoàn thành và chi phí áp dụng.

### 3.4. Những giới hạn

Đọc nhiều dữ liệu lặp lại có thể gây tải nguồn và kéo dài thời gian. Nếu chỉ thay trạng thái hiện tại, lịch sử đã bị nguồn ghi đè/xóa có thể không còn dựng lại được.

Truncate bảng phục vụ trước khi đọc xong có thể để người dùng nhìn bảng rỗng hoặc ghi dở. Đầu vào thất bại giữa chừng không được công bố như một bản toàn bộ hợp lệ.

Một lần full load cũng có thể cần xử lý lại schema, quyền và vòng đời cho lượng dữ liệu lớn hơn. Đơn giản về phạm vi không có nghĩa không cần kiểm tra và phục hồi.

## 4. Tải tăng dần: phải biết thế nào là thay đổi

### 4.1. Các cơ chế thường gặp

| Cơ chế | Có thể nhận diện | Giới hạn cần khảo sát |
|---|---|---|
| ID tăng | Một số bản ghi thêm mới | Không tự bắt cập nhật/xóa, ID có thể không phản ánh commit |
| `updated_at` | Thêm/sửa nếu nguồn cập nhật đáng tin | Tie, precision, commit muộn, xóa vật lý và thay đổi không sửa timestamp |
| Change table/changelog | Các thay đổi nguồn biểu diễn | Thời hạn giữ, thứ tự, danh tính, cập nhật/xóa và điểm khởi đầu |
| CDC theo log/vị trí | Thay đổi theo cơ chế nguồn | Snapshot ban đầu, vị trí, retention, thứ tự và khả năng replay |
| Bộ tệp delta có manifest | Phần thay đổi được nguồn xuất | Hợp đồng operation/version và độ đầy đủ bộ tệp |

Không chọn chỉ vì có sẵn một cột có tên `updated_at`. Cần chứng minh mọi thay đổi liên quan được phản ánh và thời gian đó có semantics phù hợp.

### 4.2. ID mới không phải mọi thay đổi

Một điều kiện `id > last_id` có thể phù hợp bảng append-only nếu nguồn bảo đảm đầy đủ về danh tính/thứ tự và cách commit. Nó không tự thấy đơn cũ đổi trạng thái hoặc bị xóa.

Ngay cả với thêm mới, ID được cấp trước commit có thể làm thứ tự commit khác thứ tự ID. Nếu tiến mốc lên theo một ID lớn đã nhìn thấy, một ID nhỏ commit muộn có thể bị bỏ qua nếu không có cơ chế bảo vệ.

Cần hiểu cách nguồn cấp khóa và công bố dữ liệu, không suy ra từ việc ID trong dữ liệu mẫu đang tăng đều.

### 4.3. Timestamp cần quy tắc biên và phân trang

Một phạm vi khái niệm có thể là:

```text
mốc đã áp dụng < updated_at <= cutoff của lần đọc
```

Nhưng chỉ có biểu thức này chưa đủ:

- Nhiều dòng có thể cùng timestamp.
- Timestamp có thể bị cắt precision khi truyền.
- Phân trang không ổn định có thể bỏ hoặc lặp dòng.
- Một transaction có thể được gán timestamp trước khi commit.
- Thay đổi có thể không cập nhật cột này theo hợp đồng nguồn.

Khi phân trang theo `(updated_at, primary_key)`, cần giữ thứ tự tổng và điều kiện tiếp tục theo cả cặp trong một phạm vi đọc ổn định. Cách đó xử lý một số vấn đề tie/phân trang, nhưng không tự bắt transaction commit muộn hoặc xóa vật lý.

### 4.4. Một ví dụ bỏ sót do timestamp trước commit

```text
10:00: nguồn gán updated_at = 10:00 cho một thay đổi, transaction còn mở
10:02: extractor chụp phạm vi tới 10:02, chưa nhìn thấy thay đổi chưa commit
10:03: transaction nguồn commit
Lần sau: chỉ đọc updated_at > 10:02
```

Thay đổi có timestamp 10:00 không thuộc lần sau, dù vừa trở nên có thể đọc. Đọc snapshot nhất quán ở 10:02 không tự giải quyết việc mốc cập nhật không theo thứ tự công bố.

Một cửa sổ nhìn lại có thể bắt một phần trường hợp nếu độ trễ được giới hạn và logic ghi chống lặp đúng. Nó không tạo bảo đảm tuyệt đối cho trễ vượt cửa sổ. Khi cần, dùng cơ chế thay đổi theo vị trí commit hoặc một hợp đồng nguồn phù hợp hơn.

### 4.5. Checkpoint không nên lấy từ phần đã lọc nghiệp vụ

Nếu lô chứa cả trạng thái PENDING và SUCCEEDED nhưng chỉ SUCCEEDED được công bố, vẫn phải quản lý tiến độ và phần chưa đủ điều kiện đúng phạm vi tiếp nhận.

Không lấy `MAX(updated_at)` của bảng báo cáo đã lọc như bằng chứng toàn nguồn đã được đọc/applied. Nguồn bị cách ly hoặc trạng thái không tham gia chỉ tiêu vẫn có thể ảnh hưởng tiến độ và cập nhật tương lai.

## 5. Cập nhật và xóa trong tải tăng dần

### 5.1. Chọn grain hiện hành hay lịch sử

Một bảng trạng thái hiện tại có thể dùng khóa `(source_system, payment_id)` và version nguồn. Một bảng lịch sử thay đổi có thể dùng thêm source_version hoặc định danh change event.

Không append mọi phiên bản vào bảng mà người dùng cộng như các payment độc lập. Cũng không chỉ giữ hiện tại nếu mục tiêu cần tái dựng trạng thái cũ mà nguồn không giữ được nữa.

### 5.2. Xóa phải có một tín hiệu hoặc bằng chứng đầy đủ

Các cách có thể gồm:

- Changelog/CDC có operation DELETE.
- Soft delete hoặc trạng thái hết hiệu lực được nguồn cập nhật đáng tin.
- Bộ tệp delta có danh sách xóa.
- So một snapshot đầy đủ mới với tập khóa cũ trong cùng phạm vi.

`updated_at` trên những dòng còn tồn tại không tự cho biết dòng nào đã bị xóa vật lý. Thiếu một dòng trong kết quả truy vấn delta cũng không nghĩa dòng đó phải xóa.

### 5.3. Không suy xóa từ snapshot thiếu

Nếu API bị lỗi sau trang thứ hai hoặc manifest thiếu một tệp, tập đọc được chưa phải snapshot đầy đủ. Lấy hiệu khóa với lần trước rồi xóa đích có thể làm mất nhiều dữ kiện hợp lệ.

Chỉ áp dụng quy tắc “vắng trong ảnh mới nghĩa xóa” khi hợp đồng xác nhận ảnh đầy đủ trong cùng phạm vi và cùng cách định danh. Có thể vẫn cần phân biệt xóa kỹ thuật với hành động nghiệp vụ có ý nghĩa khác.

Một payment bị xóa khỏi nguồn không tự là một khoản hoàn tiền. Nghĩa của thao tác phải do hợp đồng nghiệp vụ xác định.

## 6. Snapshot định kỳ: giữ trạng thái đã quan sát

### 6.1. Snapshot có grain riêng

Một bảng snapshot có thể là:

```text
payment_periodic_snapshot
- snapshot_id
- source_cutoff hoặc mốc ảnh nguồn
- source_system
- payment_id
- status, amount_vnd và thuộc tính cần thiết
- received_at và metadata kiểm tra
```

Grain là một payment tại một snapshot trong phạm vi nguồn. Khóa gồm snapshot_id và khóa payment. Hai snapshot cùng payment không phải hai giao dịch tiền độc lập.

Không cộng `amount_vnd` qua mọi snapshot rồi gọi là tổng thu trong kỳ. Đó có thể là cộng lặp trạng thái của cùng payment ở nhiều mốc.

### 6.2. Snapshot giúp so trạng thái, không ghi mọi diễn biến

Nếu một đơn được tạo rồi xóa giữa hai lần chụp, cả hai snapshot có thể không thấy nó. Nếu trạng thái chuyển A → B → A giữa hai mốc, kết quả cuối không cho biết đã từng có B.

Snapshot định kỳ phù hợp khi câu hỏi là trạng thái tại các mốc quan sát và tần suất đủ cho mục đích. Nếu cần mọi thay đổi hoặc thứ tự sự kiện, phải có nguồn lịch sử/change log phù hợp.

### 6.3. Có thể sinh snapshot bằng nhiều đường

Snapshot có thể được tạo từ một bản đọc toàn bộ nguồn hoặc từ trạng thái hiện hành đã được duy trì bằng thay đổi tăng dần, nếu trạng thái đó đủ đúng/đầy đủ và mốc ảnh rõ.

Vì vậy, snapshot không phải lúc nào cũng là phương án thay thế hoàn toàn độc lập với full/incremental. Nó còn là quyết định về biểu diễn lịch sử ở đích.

Không nhầm snapshot dữ liệu định kỳ này với snapshot/commit kỹ thuật của một bảng lakehouse. Snapshot kỹ thuật xác định trạng thái bảng; nó không tự khẳng định bảng đã chứa đủ dữ liệu nguồn tại mốc nghiệp vụ mong muốn.

## 7. So sánh theo yêu cầu

| Tiêu chí | Tải toàn bộ | Tải tăng dần | Snapshot định kỳ |
|---|---|---|---|
| Đọc nguồn | Toàn phạm vi mỗi lần theo thiết kế | Phần thay đổi nếu nguồn cung cấp đủ | Có thể đọc toàn bộ hoặc dựng từ trạng thái đã duy trì |
| Độ phức tạp tiến độ | Thường đơn giản hơn về phạm vi, vẫn cần phiên bản/lô | Cần checkpoint, ranh giới, thứ tự và replay | Cần định danh/mốc snapshot và tính đầy đủ |
| Cập nhật | Có trong ảnh đầy đủ mới | Phải được cơ chế thay đổi nhận diện | Phản ánh tại các mốc chụp |
| Xóa | Có thể nhận ra khi so ảnh đầy đủ hoặc thay trạng thái | Cần operation/tín hiệu hoặc đối soát bổ sung | Có thể nhận ra khác biệt giữa ảnh đầy đủ, không thấy mọi diễn biến |
| Lịch sử | Phụ thuộc có giữ ảnh cũ không | Phụ thuộc giữ change hay chỉ upsert | Giữ những trạng thái quan sát được |
| Tải nguồn | Có thể cao khi dữ liệu lớn | Có thể giảm phạm vi đọc nhưng có chi phí theo dõi thay đổi | Phụ thuộc cách tạo và tần suất |
| Khôi phục | Có thể tải lại nếu nguồn còn đủ và cho phép | Cần checkpoint, log/raw và đường bắt kịp | Có mốc tham chiếu nhưng có thể thiếu thay đổi giữa mốc |

Không có lựa chọn thắng cho mọi bảng. Bảng danh mục nhỏ có thể full load hợp lý, fact lớn có thể cần incremental, còn tồn cuối ngày có nhu cầu snapshot rõ ràng.

## 8. Tình huống xuyên suốt: ba payment cũ và một payment mới

Tất cả dữ kiện dưới đây là giả định học tập. Tiền là **VND nguyên**; thời điểm ảnh nguồn dùng **UTC**. Bảng là trạng thái hiện hành của payment; khóa `(SHOP_A, payment_id)`. Các snapshot được nguồn xác nhận đầy đủ và nhất quán trong phạm vi bài.

### 8.1. Snapshot nguồn T1 lúc 00:00 ngày 02/05/2026

| Payment | Status | Amount, VND |
|---|---|---:|
| P1 | PENDING | 100000 |
| P2 | SUCCEEDED | 200000 |
| P3 | SUCCEEDED | 50000 |

Có ba payment, tổng giá trị các dòng **350000**. Chỉ tiêu tiền thành công theo trạng thái hiện hành là **250000**. Không coi P1 chờ là tiền đã thu thành công.

### 8.2. Snapshot nguồn T2 lúc 00:00 ngày 03/05/2026

| Payment | Status | Amount, VND |
|---|---|---:|
| P1 | SUCCEEDED | 100000 |
| P2 | SUCCEEDED | 250000 |
| P4 | SUCCEEDED | 80000 |

Giữa hai mốc:

```text
P1 đổi trạng thái
P2 sửa số tiền
P3 bị xóa khỏi phạm vi hiện hành theo hợp đồng bài
P4 được thêm
```

Có ba payment, tổng giá trị **430000**; tất cả thành công nên chỉ tiêu thành công cũng 430000. Bài chỉ mô tả trạng thái nguồn, không giải thích thao tác xóa là một khoản hoàn hoặc thay thế định nghĩa kế toán.

### 8.3. Kết quả của các cách tải

**Full load hiện hành:** đọc đủ T2, kiểm tra rồi thay phạm vi đích. Kết quả đúng P1/P2/P4.

**Incremental có thay đổi đầy đủ:** áp update P1, update P2, delete P3 và insert P4 theo danh tính/phiên bản. Kết quả cũng P1/P2/P4.

**Snapshot định kỳ:** giữ T1 và T2 với snapshot_id riêng. Có sáu dòng snapshot, nhưng chỉ ba payment trong mỗi ảnh. Không có sáu payment hiện hành và không được cộng 350000 + 430000 như tiền thu của hai ngày.

### 8.4. Chỉ lấy ID mới tạo ra một lỗi khó thấy

Nếu pipeline chỉ đọc payment ID mới, nó nhận P4 nhưng không biết ba thay đổi còn lại. Đích trở thành:

```text
P1 PENDING 100000
P2 SUCCEEDED 200000
P3 SUCCEEDED 50000
P4 SUCCEEDED 80000
```

Có bốn dòng, tổng giá trị **430000**, tình cờ bằng tổng đúng T2. Nhưng tập khóa và trạng thái sai; chỉ tiêu thành công chỉ **330000**, thấp hơn đúng 100000.

Tổng toàn bảng khớp không chứng minh tải tăng dần đúng. P2 thiếu phần sửa +50000 và P3 còn thừa 50000 đã bù nhau trong tổng; P1 trạng thái chưa được áp lại tạo lỗi cho chỉ tiêu.

### 8.5. Bắt update nhưng bỏ delete vẫn sai

Nếu áp đúng P1/P2/P4 nhưng không xóa P3, đích có bốn payment tổng **480000**, cao hơn đúng 50000.

Một cửa sổ `updated_at` chỉ thấy dòng còn tồn tại sẽ không tự phát hiện P3. Cần hợp đồng xóa hoặc đối soát với ảnh đầy đủ theo phạm vi.

## 9. Bootstrap và nối sang tăng dần không bỏ khoảng

### 9.1. Snapshot ban đầu và change log cần phối hợp

Một bảng lớn có thể cần tải nền trước khi áp thay đổi. Trong lúc full read đang chạy, nguồn vẫn có thể được cập nhật.

Cần cơ chế nguồn/connector hỗ trợ để xác định quan hệ giữa ảnh nền và vị trí thay đổi:

```text
Mốc ảnh nguồn nào được dùng?
Thay đổi bắt đầu/kết thúc ở vị trí nào?
Những thay đổi chồng lấn được nhận diện thế nào?
Có khoảng không được snapshot hoặc log bao phủ không?
Khi chạy lại, đầu vào và checkpoint có còn đủ không?
```

Không tự ghi “bắt đầu CDC sau khi full load xong” rồi coi đã có mọi thay đổi trong thời gian full load. Cũng không áp một change cũ lên một ảnh mới hơn mà không xét phiên bản.

### 9.2. Trùng có thể xử lý được, khoảng mất cần được tránh

Một thiết kế có thể chủ động có phần chồng lấn và dùng danh tính/phiên bản để tránh hiệu ứng lặp. Điều này cần bằng chứng về cách apply, không chỉ mong `DISTINCT` sửa mọi thứ.

Nếu log nguồn hết hạn trước khi bootstrap bắt kịp, cần kế hoạch snapshot lại hoặc đường phục hồi phù hợp. Không tiến checkpoint qua phần không đọc được rồi tiếp tục báo dữ liệu đầy đủ.

### 9.3. Chạy thử trong phạm vi được kiểm soát

Tạo update, insert và delete ở những mốc giao nhau với quá trình chụp nền trong môi trường thử. So trạng thái đích với snapshot nguồn đã chốt sau bắt kịp, theo tập khóa và giá trị.

Phép thử phải dùng cơ chế connector thật dự định triển khai. Một mô phỏng không có concurrent writes chưa chứng minh đường bootstrap vận hành an toàn.

## 10. Checkpoint, commit và khả năng chạy lại

### 10.1. Metadata một lần tải

```text
run_id, source_system và dataset
load_strategy và contract/schema version
lower/upper source position hoặc manifest/snapshot ID
thời điểm nguồn, tiếp nhận, xử lý và công bố
phạm vi nghiệp vụ bị ảnh hưởng
số dòng/khóa/operation và kết quả kiểm tra
trạng thái raw, đích và checkpoint
code_version, target_snapshot/version khi có
```

Các trường tùy nguồn; không bịa upper bound theo thời gian máy pipeline nếu nguồn không có bảo đảm tương ứng.

### 10.2. Ghi checkpoint quá sớm có thể mất dữ liệu

Nếu lưu mốc nguồn trước khi raw/đích đủ bền vững, lỗi giữa chừng có thể làm dữ liệu bị bỏ qua. Nếu ghi đích xong nhưng checkpoint chưa lưu, lần sau có thể đọc lại cùng thay đổi.

Cần cách phối hợp và xử lý lặp an toàn theo ranh giới hệ thống. Không mặc định transaction một bảng bao phủ API, object storage và trạng thái bộ điều phối.

Một đường thiết kế có thể giữ raw bền vững, quản lý tiến độ tiếp nhận riêng với tiến độ áp dụng, rồi xây lại đích từ raw khi cần. Cách này vẫn cần khóa, phạm vi và điều kiện công bố; không phải cứ có raw là tự phục hồi được.

### 10.3. Retry theo loại thao tác

- Append sự kiện cần danh tính để không nhân lần gửi lại.
- Merge hiện hành cần thứ tự/phiên bản để bản cũ không ghi đè bản mới.
- Thay phạm vi cần đầu vào đủ và ranh giới công bố an toàn.
- Snapshot cần một snapshot_id/lô có semantics ổn định để retry không tạo một ảnh giả mới ngoài ý định.

Một timeout khi commit có thể là trạng thái chưa rõ, không tự nghĩa chưa ghi. Tra metadata/operation theo khả năng nền tảng trước quyết định có thể tạo hiệu ứng lặp.

### 10.4. Không để bảng ghi dở thành đầu ra chính thức

Ghi vào vùng chuẩn bị rồi kiểm tra/công bố, hoặc dùng transaction/giao thức bảng phù hợp. Với nhiều bảng, commit riêng từng bảng không tự tạo một phiên bản sản phẩm nhất quán.

Nếu nguồn chưa đủ hoặc phần dữ liệu bị cách ly, báo trạng thái rõ. Việc tác vụ nạp hoàn tất không thay cho điều kiện dữ liệu đủ và dùng được.

## 11. Snapshot diff và lịch sử thay đổi dẫn xuất

### 11.1. So theo khóa trước, giá trị sau

Từ hai snapshot đầy đủ T1/T2:

```text
Chỉ có ở T2 → ứng viên thêm trong phạm vi
Chỉ có ở T1 → ứng viên đã rời phạm vi theo hợp đồng
Cùng khóa, thuộc tính quan trọng khác → thay đổi quan sát được
Cùng khóa, cùng giá trị → không đổi theo thuộc tính được so
```

Kiểm tra khóa duy nhất trước join để phép đối chiếu không tự nhân dòng. Giá trị NULL cần phép so sánh phù hợp, không dùng `<>` rồi bỏ qua UNKNOWN.

Nếu dùng hash để hỗ trợ phát hiện thay đổi, chốt cột, thứ tự, kiểu, null, encoding và thuật toán. Hash không tự chứng minh mọi giá trị đúng; cần đường giải thích chênh lệch và giới hạn va chạm theo mục đích.

### 11.2. Diff không phải nhật ký mọi sự kiện

Giữa T1/T2, P1 có thể đã đi qua nhiều trạng thái nhưng diff chỉ biết điểm đầu/cuối. Một đối tượng thêm rồi xóa giữa mốc có thể không xuất hiện ở cả hai.

Nếu dùng diff để tạo lịch sử hiệu lực, cần nói rõ thời điểm thay đổi được biết ở mức mốc quan sát, không tự gán một timestamp chính xác chưa có căn cứ.

### 11.3. Lịch sử có thể là mục tiêu riêng

Một snapshot hàng ngày hỗ trợ báo cáo trạng thái cuối ngày. Một bảng SCD hoặc lịch sử phiên bản hỗ trợ thuộc tính theo thời gian với hợp đồng khác. Một event log hỗ trợ chuỗi thay đổi nếu nguồn đầy đủ.

Có thể dùng chúng phối hợp, nhưng không đặt tên chung là history rồi cho người dùng tự đoán mức chi tiết.

## 12. Chọn phương án theo bằng chứng và nguồn lực

### 12.1. Các câu hỏi quyết định

1. Người dùng cần hiện tại, trạng thái tại các mốc hay mọi thay đổi?
2. Nguồn cung cấp snapshot/change/delete nào có thẩm quyền?
3. Phạm vi dữ liệu, tốc độ thay đổi và cửa sổ tải là bao nhiêu?
4. Độ tươi, đầy đủ và hạn công bố cần đạt thế nào?
5. Nguồn chịu được tải đọc nào và khi nào?
6. Khi mất checkpoint/log hết hạn, có thể khôi phục từ đâu?
7. Quyền, thời hạn giữ và yêu cầu xóa áp dụng cho các bản lịch sử ra sao?
8. Đội ngũ có thể vận hành độ phức tạp nào?

### 12.2. Một số hướng kết hợp

| Nhu cầu/điều kiện | Hướng có thể xem xét | Điều vẫn phải kiểm chứng |
|---|---|---|
| Danh mục nhỏ, ảnh nguồn đầy đủ | Full load có vùng chuẩn bị và công bố | Tải nguồn, mất lịch sử nếu chỉ giữ hiện tại |
| Bảng lớn có change log đáng tin | Bootstrap rồi incremental | Ranh giới nền/log, xóa, phiên bản, retention |
| Nguồn chỉ có `updated_at` | Delta theo mốc có bảo vệ và đối soát bổ sung | Commit muộn, tie, delete, thay đổi không cập nhật mốc |
| Cần tồn cuối ngày | Snapshot định kỳ từ ảnh/trạng thái đủ | Mốc chụp, tính bán cộng được qua thời gian, dữ liệu muộn |
| Cần mọi diễn biến | Nguồn lịch sử/change/event phù hợp | Tính đầy đủ, thứ tự và semantics sự kiện |
| Nguồn delta chưa chứng minh đủ | Giữ phạm vi thử, đối soát full định kỳ hoặc đổi cơ chế | Chi phí và khả năng sửa phần bỏ sót |

Không triển khai CDC chỉ để có một công nghệ mới nếu full load hiện tại đáp ứng tốt. Cũng không giữ full load vì đơn giản nếu nó liên tục làm nguồn quá tải hoặc không kịp hạn.

### 12.3. Ước lượng byte không phải dự báo thời gian

Ví dụ giả định: 10 triệu dòng, mỗi dòng trung bình 1000 byte trước nén tương đương khoảng 10 GB thập phân. Nếu 50000 dòng thay đổi trong lô, phần payload tương ứng khoảng 50 MB theo cùng giả định.

Đó là chênh phạm vi dữ liệu, không chứng minh delta nhanh gấp 200 lần. Query nguồn, chỉ mục, quét để tìm thay đổi, network, parse, merge, kiểm tra và công bố đều ảnh hưởng thời gian/chi phí.

Một delta nhỏ nhưng phải quét toàn bảng nguồn để tìm có thể vẫn gây tải lớn. Đo kế hoạch và tác động thực tế thay vì chỉ đếm số dòng trả về.

## 13. Phối hợp Spark, dbt và DataOps

### 13.1. Spark hiện thực đọc/ghi theo hợp đồng nguồn

Spark có thể xử lý full file set, delta hoặc snapshot bằng những connector/API phù hợp. Cần schema, phạm vi, partition, kiểu số và thời gian rõ ràng.

Nhiều kết nối đọc song song có thể tăng tải lên cơ sở dữ liệu nguồn; cũng cần hiểu chúng có cùng ảnh nhất quán không. Tăng số task không tự giải quyết semantics snapshot.

Khi ghi lakehouse, dùng giao thức bảng/engine tương thích cho replace, merge, delete và commit. Không thay tệp trực tiếp ngoài metadata của bảng để thực hiện một full refresh.

### 13.2. dbt incremental không thay cơ chế trích xuất

Trong môi trường được hỗ trợ, dbt tổ chức biến đổi và các chiến lược materialization trên engine. Nguồn đã được nhận đầy đủ bằng cách nào vẫn là câu hỏi riêng.

Một mô hình incremental cần phạm vi ảnh hưởng, khóa và xử lý update/delete theo khả năng thực tế. Chỉ thêm điều kiện timestamp không tự tạo tính đúng cho mọi mô hình.

Các snapshot hoặc cơ chế lịch sử của công cụ cũng cần hợp đồng grain, lịch, xóa và thời gian. Không coi tên tính năng là bằng chứng giữ mọi trạng thái của nguồn.

### 13.3. Điều phối quản lý scope và điều kiện đủ

Bộ điều phối cần biết manifest/mốc nguồn, kỳ bị ảnh hưởng, trạng thái nhận/apply và công bố. Phụ thuộc “job A thành công” phải gắn đúng phạm vi dữ liệu mà job B cần.

Backfill có thể dùng cùng logic nhưng phạm vi và tài nguyên khác lịch hằng ngày. Cần tránh một lô cũ hoàn tất muộn ghi đè trạng thái mới hoặc công bố kết quả cũ hơn ngoài quy tắc.

### 13.4. DataOps giữ thay đổi có thể giải thích

Lưu strategy, schema, cấu hình mốc, code, kiểm tra, policy lưu raw/log và bằng chứng đối soát. Khi đổi full sang incremental, chạy song song có thời hạn trong phạm vi thích hợp để so tập khóa/giá trị và các chỉ tiêu quan trọng.

Lineage giúp tìm những bảng/tổng hợp phải xây lại khi một thay đổi muộn được áp dụng. Quyền và vòng đời phải bao phủ raw, snapshot định kỳ, bảng hiện tại, log và bản sao phục hồi.

## 14. Bộ tình huống nghiệm thu

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Insert/update/delete giữa hai lô | Đích đúng cả tập khóa, trạng thái và tiền |
| Nhiều dòng cùng timestamp | Phân trang/ranh giới không bỏ hoặc nhân hiệu ứng |
| Timestamp/ID trước commit | Giới hạn cơ chế được biết và có đường bảo vệ/đối soát |
| Nguồn snapshot thiếu trang/tệp | Không suy xóa hàng loạt hoặc công bố đầy đủ |
| Bản cũ đến sau bản mới | Hiện hành không quay về quá khứ |
| Bootstrap khi nguồn tiếp tục ghi | Nền/log không có khoảng bị mất |
| Log nguồn hết hạn | Phát hiện gap, chọn khởi tạo/phục hồi phù hợp |
| Ghi đích xong nhưng checkpoint lỗi | Retry không nhân dữ liệu |
| Checkpoint ở sau phần chưa apply | Có thể phục hồi từ raw/phạm vi nguồn còn đủ |
| Snapshot định kỳ có cùng khóa nhiều ngày | Không cộng nhầm như các giao dịch độc lập |
| Xóa/giới hạn vòng đời rồi backfill | Không tái công bố dữ liệu bị loại ngoài chính sách |
| Fact cũ đến hôm nay | Cập nhật đúng kỳ nghiệp vụ và bảng phụ thuộc |

Dùng dữ liệu tổng hợp và môi trường có phạm vi rõ. Fixture nhỏ kiểm chứng ngữ nghĩa; dữ liệu/tải đại diện kiểm chứng hiệu năng, nguồn và hạn công bố. Một lần query nhanh không thay bằng chứng toàn chuỗi.

## 15. Bài tập tự kiểm tra

### Bài 1: Ba trục khác nhau

Một pipeline đọc toàn bộ bảng mỗi đêm, ghi thêm một snapshot_id mới và giữ 30 ảnh theo chính sách giả định.

Đây là tải toàn bộ hay snapshot định kỳ? Hãy mô tả riêng phạm vi đọc, cách ghi và lịch sử được giữ. Vì sao hai tên không loại trừ nhau?

### Bài 2: Tổng khớp nhưng tăng dần sai

Dùng T1/T2. Pipeline chỉ lấy ID mới P4, giữ P1/P2/P3 cũ.

Có bao nhiêu dòng đích, tổng giá trị và chỉ tiêu thành công là bao nhiêu? Kết quả đúng T2 là gì? Những kiểm tra nào phát hiện lỗi mà tổng toàn bảng không phát hiện?

### Bài 3: Có update nhưng không delete

Pipeline áp đúng P1/P2/P4 nhưng không có tín hiệu xóa P3.

Tổng và số dòng sai là bao nhiêu? Có thể dùng việc P3 không xuất hiện trong delta để tự xóa không? Khi nào đối chiếu ảnh đầy đủ có thể giúp?

### Bài 4: Timestamp và commit

Nguồn gán updated_at 10:00, extractor chụp tới 10:02 khi transaction chưa commit, nguồn commit lúc 10:03. Lần sau chỉ đọc updated_at lớn hơn 10:02.

Thay đổi có bị bỏ sót không? Phân trang thêm primary_key có tự sửa vấn đề này không? Hãy nêu vai trò/giới hạn của nhìn lại và cơ chế change theo vị trí nguồn.

### Bài 5: Snapshot thiếu

Một full read bị ngắt sau hai trong ba trang. Script so khóa với lần trước và xóa mọi khóa chưa thấy trong hai trang mới.

Vì sao nguy hiểm? Cần điều kiện đủ và ranh giới công bố nào trước khi áp quy tắc vắng nghĩa xóa?

### Bài 6: Lịch sử cần mọi diễn biến

Một khách chuyển nhóm A → B → A giữa hai snapshot ngày, nên hai ảnh đều là A. Người dùng muốn biết có từng ở B trong ngày không.

Snapshot định kỳ có đủ dữ kiện không? Cần nguồn/lịch sử nào và phải tránh khẳng định điều gì từ diff bằng 0?

## 16. Gợi ý tự đối chiếu

**Bài 1:** Phạm vi đọc là full load, cách giữ đầu ra là snapshot định kỳ bằng append theo snapshot_id. Hai tên nói về các quyết định khác nhau. Tập giữ là trạng thái tại 30 ảnh được chụp/đủ điều kiện, không tự là mọi thay đổi trong khoảng đó.

**Bài 2:** Đích sai có bốn dòng, tổng 430000 và chỉ tiêu thành công 330000. T2 đúng có ba dòng P1/P2/P4, tổng và thành công 430000. Tổng bị bù giữa sửa P2 thiếu 50000 và P3 còn thừa 50000; trạng thái P1 cũng sai. So tập khóa, giá trị theo payment và trạng thái/chỉ tiêu phát hiện được.

**Bài 3:** Có bốn dòng, tổng 480000 thay vì ba dòng/430000. Vắng trong delta không chứng minh bị xóa vì delta chỉ chứa thay đổi được chọn. Một ảnh nguồn đầy đủ, nhất quán và cùng phạm vi có thể giúp nhận ra P3 đã rời trạng thái hiện hành theo hợp đồng; cần kiểm tra đủ ảnh trước khi suy xóa.

**Bài 4:** Có thể bị bỏ sót vì timestamp nằm trước checkpoint nhưng dữ liệu chỉ có thể đọc sau đó. Khóa phụ xử lý tie/phân trang, không tự sửa thứ tự timestamp/commit. Nhìn lại bắt được phần trễ trong giới hạn được hỗ trợ, cần chống lặp và đường xử lý phần vượt cửa sổ. Change log/vị trí commit phù hợp có thể cung cấp ranh giới đáng tin hơn, vẫn cần retention và bootstrap đúng.

**Bài 5:** Những khóa ở trang chưa nhận bị hiểu nhầm là xóa. Cần chứng minh đủ trang/tệp, ảnh nguồn phù hợp, không lỗi/cách ly ngoài chính sách và cùng phạm vi danh tính. Giữ trạng thái phục vụ trước hoặc bản tạm đúng hợp đồng, không thay/xóa đích từ một ảnh dở.

**Bài 6:** Không đủ. Cần nhật ký thay đổi/sự kiện hoặc lịch sử nguồn có độ chi tiết và tính đầy đủ thích hợp. Hai snapshot bằng nhau chỉ chứng minh trạng thái quan sát tại hai mốc giống nhau theo thuộc tính so, không chứng minh không có diễn biến giữa chúng.

## 17. Ghi nhớ

Tải toàn bộ xác định phạm vi đọc, tải tăng dần phụ thuộc cơ chế nhận diện thay đổi, snapshot định kỳ giữ các trạng thái đã quan sát. Cách ghi đích và loại lịch sử là những quyết định cần được mô tả riêng.

Chọn theo nhu cầu hiện tại/lịch sử, khả năng nguồn, độ tươi, tải và đường phục hồi. Bảo vệ mốc/phiên bản, update/delete, độ đầy đủ, retry và công bố; đối soát theo khóa cùng giá trị khi hiện thực với Spark, dbt, warehouse hoặc lakehouse trong quy trình DataOps.