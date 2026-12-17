# Xử lý dữ liệu nguồn bị sửa, bị xóa hoặc đến muộn

Một pipeline chỉ thêm dữ liệu mới có thể hoạt động đúng trong những ngày đầu rồi bắt đầu lệch: một giao dịch cũ được sửa tiền, một bản ghi bị xóa ở nguồn, một đơn thuộc tuần trước mới được gửi hôm nay. Nếu mỗi lần nhận đều được append như một giao dịch độc lập, tổng tăng sai. Nếu chỉ đọc ngày hiện tại, các thay đổi lịch sử bị bỏ sót.

Thu thập theo lô cần mô hình hóa cả dữ kiện và sự thay đổi của dữ kiện. Phải biết nguồn biểu diễn update/delete ra sao, thứ tự nào có thẩm quyền, những kỳ đầu ra nào bị ảnh hưởng và khi nào được công bố bản điều chỉnh. Những quyết định đó áp dụng cho warehouse hoặc lakehouse dù xử lý bằng SQL, dbt, Spark hay một chương trình tiếp nhận khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt dữ liệu mới, sửa dữ kiện, sự kiện bù, xóa và dữ liệu đến muộn.
- Chọn cơ chế phát hiện thay đổi có bao phủ cập nhật/xóa trong phạm vi yêu cầu.
- Áp dụng phiên bản nguồn để bản cũ không ghi đè bản mới hoặc làm dữ liệu đã xóa xuất hiện lại.
- Xác định các khóa, partition và bảng tổng hợp bị ảnh hưởng ở cả trạng thái trước lẫn sau thay đổi.
- Thiết kế lịch sử, tombstone, cách ly và xử lý lại theo vòng đời phù hợp.
- Kiểm chứng full load, incremental, retry và backfill bằng các ca sửa/xóa/muộn cụ thể trong quy trình DataOps.

## 2. Trước tiên, xác định nguồn đang nói điều gì

### 2.1. Sửa dữ kiện khác với một sự kiện mới

Một dòng bán được nguồn hiệu chỉnh từ 100000 thành 120000 có thể vẫn là cùng một dòng bán ở phiên bản mới. Hai giá trị không được cộng thành hai giao dịch.

Một khoản hoàn 20000 sau thanh toán 100000 lại có thể là một sự kiện nghiệp vụ mới. Thanh toán gốc vẫn tồn tại; chỉ tiêu thu trừ hoàn kết hợp hai sự kiện theo quy tắc thời gian đã chọn.

```text
Hiệu chỉnh dữ kiện:
SaleLine F1 v1: 100000 → SaleLine F1 v2: 120000

Sự kiện bù:
Payment P1: +100000
Refund R1, liên quan P1: -20000 trong biểu diễn có dấu
```

Không dùng operation DELETE như một khoản hoàn, và không dùng update trạng thái đơn như bằng chứng tiền đã hoàn nếu nguồn không bảo đảm ý nghĩa đó.

### 2.2. Xóa có nhiều nguyên nhân

| Loại tình huống | Ví dụ | Điều cần làm rõ |
|---|---|---|
| Xóa dữ kiện sai khỏi phạm vi hiện hành | Dòng kiểm thử bị nhập nhầm vào nguồn bán thật | Có loại khỏi báo cáo đã chốt không, có giữ dấu vết điều chỉnh không? |
| Soft delete | Bản ghi vẫn tồn tại với cờ đã xóa | Cờ có được tiếp nhận và áp cho mọi đầu ra liên quan không? |
| Hard delete | Bản ghi không còn trong bảng hiện hành của nguồn | Có changelog/tombstone/snapshot đầy đủ để nhận biết không? |
| Kết thúc hiệu lực | Một sản phẩm ngừng bán | Có phải xóa lịch sử giao dịch không, hay chỉ kết thúc thuộc tính hiện tại? |
| Xử lý vòng đời/quyền riêng tư | Dữ liệu phải được loại hoặc hạn chế theo chính sách áp dụng | Phạm vi bản sao, lịch sử, log, backup và backfill thế nào? |
| Ra khỏi phạm vi trích xuất | Bộ lọc nguồn thay đổi | Có thật là xóa nghiệp vụ hay chỉ không thuộc tập đang đọc? |

Ngữ nghĩa xóa cần được người sở hữu dữ kiện xác nhận. Một dòng không còn trong kết quả query chưa tự chứng minh nó đã bị xóa khỏi nguồn hoặc phải bị xóa khỏi mọi lịch sử phân tích.

### 2.3. Đến muộn so với mốc nào?

Có thể muộn so với thời điểm sự kiện, thời điểm nguồn công bố, lịch tiếp nhận hoặc hạn chốt báo cáo. Hãy ghi rõ mốc và mức trễ.

Một giao dịch xảy ra 01/05, nguồn công bố 04/05, kho công bố 05/05 có phần trễ nguồn và phần trễ nền tảng. Tăng tài nguyên Spark không giúp kho nhận dữ liệu trước khi nguồn cho phép đọc nó.

Không đổi ngày nghiệp vụ thành ngày nhận chỉ để tránh cập nhật kỳ cũ. Điều đó làm thay đổi câu hỏi mà báo cáo đang trả lời.

## 3. Nguồn cung cấp bằng chứng thay đổi bằng cách nào?

| Cơ chế | Thêm/sửa | Xóa | Giới hạn cần khảo sát |
|---|---|---|---|
| Chỉ ID mới | Một số thêm mới | Không tự thấy | Không bao phủ sửa bản cũ, ID có thể cấp trước commit |
| `updated_at` | Khi nguồn cập nhật mốc đáng tin | Chỉ khi có soft delete hoặc tín hiệu khác | Tie, precision, commit muộn, mốc quay ngược |
| Change table/delta export | Theo hợp đồng operation/version | Có nếu nguồn xuất DELETE/tombstone | Tính đầy đủ, retention, phạm vi và thứ tự |
| CDC theo log | Theo khả năng nguồn/connector | Có khi được biểu diễn và tiếp nhận | Bootstrap, vị trí commit, before image, retention |
| Snapshot đầy đủ | So trạng thái quan sát | Có thể phát hiện khóa rời phạm vi | Phải đủ/nhất quán, không thấy mọi diễn biến giữa mốc |
| Sự kiện nghiệp vụ | Theo loại sự kiện được nguồn phát | Theo ngữ nghĩa sự kiện, không tự có hard delete | Có thể không thay cho nhật ký mọi thay đổi cơ sở dữ liệu |

Không lấy tên công cụ làm bảo đảm. Một connector CDC được cấu hình bỏ loại operation hoặc một tệp delta thiếu phần xóa vẫn có thể không đáp ứng yêu cầu.

### 3.1. Timestamp đơn lẻ có thể bỏ sửa muộn

Nếu nguồn gán `updated_at = 10:00` nhưng transaction chỉ commit lúc 10:03, extractor đã chốt tới 10:02 có thể không thấy dòng ở lần trước và bỏ nó ở lần sau với điều kiện `updated_at > 10:02`.

Khóa phụ giúp phân trang khi nhiều dòng cùng timestamp, không tự sửa thứ tự timestamp/commit. Cửa sổ nhìn lại chỉ bao phủ phần trễ nằm trong giới hạn đã hỗ trợ; cần đối soát hoặc cơ chế nguồn khác cho phần vượt giới hạn.

### 3.2. Không suy xóa từ một bản trích xuất dở

Nếu snapshot dự kiến có ba tệp nhưng mới nhận hai, lấy tập khóa đã nhận so với kho rồi xóa phần vắng có thể làm mất dữ liệu hợp lệ.

Chỉ diễn giải “vắng trong snapshot mới nghĩa đã rời trạng thái hiện hành” khi nguồn xác nhận ảnh đầy đủ, đúng phạm vi và cùng cách định danh. Đối chiếu count đơn lẻ chưa đủ: một tệp lặp có thể bù số dòng của tệp thiếu.

### 3.3. Before image hỗ trợ xác định ảnh hưởng cũ

Thay đổi có thể cung cấp dữ kiện trước và sau, hoặc chỉ sau. Before image hữu ích khi ngày, khóa chiều hoặc giá trị đổi và bảng tổng hợp cần loại đóng góp cũ.

Nếu nguồn không cung cấp, pipeline có thể cần trạng thái đích/lịch sử đáng tin để tìm giá trị cũ trước khi áp thay đổi. Không ghi đè hết rồi mới hỏi bản ghi đã từng thuộc partition nào.

## 4. Thiết kế danh tính, phiên bản và các trục thời gian

### 4.1. Tách những loại khóa

```text
Business key: cùng dữ kiện/thực thể nào đang được sửa?
Change/event ID: thay đổi nào, có thể được gửi lại không?
Source version/position: thứ tự có thẩm quyền trong phạm vi nào?
Ingest ID: một lần nhận tại nền tảng
Run/batch ID: một phạm vi xử lý
```

Một ingest ID mới không làm cùng update trở thành giao dịch mới. Hai nguồn cùng `order_id = 1001` không tự cùng đơn; khóa cần namespace hoặc quy tắc tích hợp đã xác nhận.

### 4.2. Phiên bản phải bao gồm delete khi dùng để bảo vệ hiện hành

Nếu source_version tăng cho mọi operation của một khóa, DELETE v2 có thể ngăn UPSERT v1 gửi lại làm bản ghi sống lại.

Nếu delete không có version/position so sánh được, cần một quy tắc khác có căn cứ. Không tự lấy thời điểm nhận làm thứ tự nguồn, vì bản cũ có thể đến sau.

Một khóa bị xóa rồi tái sử dụng cho thực thể khác có thể cần generation/định danh mới hoặc version tiếp tục tăng theo hợp đồng. Nếu nguồn reset version về 1 mà giữ cùng khóa, pipeline cần hiểu đó là tái tạo hợp lệ hay phát lại dữ liệu cũ; không thể đoán từ số version đơn lẻ.

### 4.3. Giữ riêng thời gian nghiệp vụ và thời gian khả dụng

| Mốc | Ví dụ sử dụng |
|---|---|
| `event_time`/`business_date` | Phân kỳ hoạt động, chọn dimension lịch sử |
| `source_commit_time`/position | Theo dõi thay đổi đã được nguồn công bố |
| `ingested_at` | Tìm phần đầu vào mới và đo trễ tiếp nhận |
| `first_available_at` hoặc lịch sử ghi nhận phù hợp | Tái hiện dữ liệu đã có ở một đường phục vụ |
| `published_at` và product version | Xác định bản báo cáo được công bố |

Một báo cáo lịch sử đã điều chỉnh có thể chứa dữ kiện chưa biết ở ngày cũ. Một đánh giá quyết định quá khứ cần giới hạn theo thông tin thực sự khả dụng lúc đó. Hai cách nhìn cần hợp đồng khác nhau.

### 4.4. Chọn grain hiện hành và lịch sử

Có thể giữ:

```text
raw_change_receipts: một lần nhận nguồn
accepted_source_versions: một phiên bản nguồn hợp lệ, có operation
entity_state: một khóa nghiệp vụ ở phiên bản cao nhất đã áp dụng
business_fact_current: các dữ kiện hiện hành đủ điều kiện sử dụng
```

Không bắt buộc vật chất hóa cả bốn thành bốn bảng. Điều cần có là không trộn grain đến mức người dùng cộng mọi phiên bản như các giao dịch độc lập.

## 5. Quy tắc áp dụng thay đổi

Mã giả sau minh họa một hợp đồng có version tăng đáng tin cho mỗi khóa, gồm cả delete:

```text
Với từng khóa nguồn:
  Kiểm tra cùng version không có nội dung nghiệp vụ xung đột
  Giữ lịch sử hợp lệ theo chính sách
  Chọn thay đổi mới nhất của khóa trong phạm vi đang xét
  So với version hiện hành:
    incoming thấp hơn: không thay hiện hành; ghi trạng thái bản cũ
    incoming bằng và cùng nội dung: không tạo thêm hiệu ứng
    incoming bằng nhưng khác nội dung: báo xung đột
    incoming cao hơn và hợp lệ:
      lưu phạm vi/đóng góp cũ cần xử lý
      áp UPSERT hoặc DELETE theo hợp đồng
      xác định phạm vi/đóng góp mới
      kiểm tra và cập nhật đầu ra phụ thuộc
```

Đây là logic khái niệm, không phải thuật toán đủ cho mọi cơ chế đồng thời. Hai writer cùng đọc phiên bản cũ vẫn cần giao dịch/điều phối/kiểm tra điều kiện ghi phù hợp để không tạo race.

### 5.1. Nhiều dòng cùng khóa trong một lô

Lô có thể chứa v1, v2 và bản gửi lại v1. Một bảng hiện hành cần v2, nhưng bảng lịch sử có thể cần cả v1/v2 sau kiểm tra xung đột.

Không mặc định `MERGE` tự chọn đúng khi nhiều dòng nguồn khớp cùng một dòng đích. Chuẩn hóa tập đầu vào và kiểm chứng khả năng engine/loại bảng.

### 5.2. Phiên bản mới nhất lỗi không làm phiên bản cũ trở thành sự thật hiện hành

Nếu v2 có số tiền sai kiểu, việc chọn v1 vì nó parse được có thể che cập nhật đang bị chặn. Có thể giữ v1 trên đường phục vụ theo chính sách, nhưng phải ghi rõ bản cũ và phần chưa áp dụng.

Vùng cách ly giữ danh tính, version, raw reference và mã lỗi; độ đầy đủ/độ mới phản ánh v2 chưa được giải quyết. Không đổi lỗi thành 0 hoặc âm thầm hạ version.

### 5.3. Đừng xử lý sửa tay bằng cách mất dấu vết

Nếu cần một điều chỉnh đã được xác nhận ngoài nguồn, mô hình hóa căn cứ, phạm vi, chủ sở hữu và version phù hợp. Sửa trực tiếp một số tổng trong dashboard rồi để lần chạy sau ghi đè không tạo được đường vận hành đáng tin.

Thông điệp nguồn và raw nên giữ được bằng chứng trong phạm vi vòng đời được phép. Hiệu chỉnh mới liên kết với bản cũ, không giả rằng nguồn chưa từng gửi giá trị lỗi.

## 6. Delete, tombstone và khả năng dữ liệu xuất hiện lại

### 6.1. Xóa khỏi hiện hành vẫn cần nhớ thứ tự

Một tombstone là biểu diễn cho biết khóa đã bị xóa hoặc bị loại khỏi hiện hành theo phiên bản/position. Nếu bỏ cả bản ghi và mọi bằng chứng version, một UPSERT cũ gửi lại có thể được coi là dữ liệu mới.

Ví dụ:

```text
F2 v1 UPSERT 200000
F2 v2 DELETE
F2 v1 gửi lại sau đó
```

Hiện hành vẫn phải là đã xóa theo hợp đồng trên. Không thêm lại F2 chỉ vì bảng fact phục vụ hiện không tìm thấy khóa đó.

Có thể giữ version/deletion state trong bảng trạng thái riêng hoặc cơ chế tương đương. Tombstone không bắt buộc là một dòng tiền âm và không tự là sự kiện hoàn.

### 6.2. Tombstone cũng có vòng đời

Giữ tombstone đủ để ngăn replay cũ cần xét retention nguồn, backfill, backup và thời hạn hoạt động của consumer. Tuy nhiên, không tự giữ mọi định danh vô hạn.

Dữ liệu dùng để thực thi xóa có mục đích, quyền và thời hạn riêng. Nếu yêu cầu vòng đời không cho giữ định danh dạng hiện tại, phải thiết kế cách phù hợp cùng bên có trách nhiệm; không coi tombstone là ngoại lệ tự động.

### 6.3. Xóa theo bản ghi và xóa vật lý là các mức khác nhau

Fact không còn xuất hiện trong snapshot hiện hành có thể vẫn nằm ở snapshot cũ, file lịch sử, cache hoặc backup. Nếu có yêu cầu xóa/giới hạn sử dụng cụ thể, xác định phạm vi và bằng chứng hoàn tất cho từng nơi.

Trong lakehouse, dùng thao tác bảng và bảo trì tương thích để xử lý dữ liệu/metadata. Không xóa tệp trực tiếp chỉ vì nó có bản ghi bị xóa, vì nó có thể chứa các bản ghi cần giữ hoặc được reader/snapshot khác tham chiếu.

### 6.4. Quan hệ không phải lúc nào xóa dây chuyền

Xóa khách hiện tại không tự quyết định phải xóa mọi fact bán, đặt khách unknown hay giữ một khóa hạn chế. Điều đó phụ thuộc ý nghĩa và chính sách áp dụng.

Cần xem dimension, fact, tập đặc trưng, bảng tổng hợp và các đầu ra chia sẻ. Khóa ngoại tồn tại có thể được bảo vệ bằng một member phù hợp trong một thiết kế, nhưng không thay thế quyết định về danh tính/lịch sử/quyền riêng tư.

## 7. Tình huống xuyên suốt: sửa, xóa, đổi ngày và đến muộn

Đây là dữ liệu học tập giả định. Tiền dùng **VND nguyên**, ngày nghiệp vụ theo **Asia/Ho_Chi_Minh**, năm **2026**. Nguồn SHOP_A bảo đảm source_version tăng theo `sale_line_id`, gồm UPSERT và DELETE.

Grain báo cáo là một dòng bán hiện hành đủ điều kiện. Trong tình huống này, DELETE nghĩa loại dữ kiện khỏi phạm vi báo cáo hiện hành; **không phải hoàn tiền**. Bộ chuẩn không có thuế, phí, tiền tệ khác hoặc hiệu chỉnh dimension.

### 7.1. Trạng thái sau B1 ngày 03/05

| sale_line_id | Version | Khách | Ngày bán | Tiền, VND |
|---|---:|---|---|---:|
| F1 | 1 | C1 | 2026-05-01 | 100000 |
| F2 | 1 | C2 | 2026-05-02 | 200000 |
| F3 | 1 | C3 | 2026-05-02 | 50000 |

Có ba dòng hiện hành, tổng 350000. Ngày 01/05 là 100000; ngày 02/05 là 250000.

### 7.2. B2 được nhận ngày 05/05

| Lần nhận | Khóa | Version | Operation | Ngày bán sau thay đổi | Tiền sau thay đổi | Ý nghĩa |
|---|---|---:|---|---|---:|---|
| I4 | F1 | 2 | UPSERT | 2026-05-01 | 120000 | Sửa tiền |
| I5 | F2 | 2 | DELETE | Không cần trong payload xóa của bài | Không cần | Loại F2 hiện hành |
| I6 | F4 | 1 | UPSERT | 2026-05-01 | 80000 | Dòng cũ mới đến |
| I7 | F3 | 2 | UPSERT | 2026-05-03 | 50000 | Sửa ngày bán |
| I8 | F1 | 1 | UPSERT | 2026-05-01 | 100000 | Phiên bản cũ gửi lại |
| I9 | F2 | 1 | UPSERT | 2026-05-02 | 200000 | Bản cũ sau delete |

I8/I9 có nội dung như những phiên bản đã nhận trong B1. Không phải hai cập nhật mới có thẩm quyền vì chúng được nhận sau.

Payload DELETE của bài chỉ cần khóa/version/operation và metadata theo hợp đồng. Để sửa tổng cũ, pipeline dùng trạng thái đã giữ của F2 trước xóa: ngày 02/05, tiền 200000.

### 7.3. Trạng thái đúng sau B2

| Khóa | Version cao nhất | Trạng thái hiện hành | Ngày bán | Tiền được tính |
|---|---:|---|---|---:|
| F1 | 2 | ACTIVE | 2026-05-01 | 120000 |
| F2 | 2 | DELETED | Không tham gia báo cáo | Không tham gia báo cáo |
| F3 | 2 | ACTIVE | 2026-05-03 | 50000 |
| F4 | 1 | ACTIVE | 2026-05-01 | 80000 |

Bảng trạng thái có thể giữ bốn khóa gồm F2 đã xóa; fact phục vụ có ba dòng active. Không gọi bốn dòng trạng thái là bốn giao dịch đang được tính tiền.

Raw có chín lần nhận sau hai lô: ba trong B1, sáu trong B2. Có bảy cặp khóa/version duy nhất theo bộ chuẩn: ba phiên bản đầu và bốn phiên bản mới. Hai lần nhận I8/I9 không làm tăng số phiên bản nghiệp vụ.

### 7.4. Đối soát tổng trước/sau

```text
B1:                         350000
F1 sửa tiền:                +20000
F2 bị loại hiện hành:       -200000
F4 đến muộn:                +80000
F3 đổi ngày, tiền giữ nguyên:     0
B2 sau áp đúng:              250000 VND
```

Theo ngày:

| Ngày nghiệp vụ | Trước B2 | Điều chỉnh | Sau B2 |
|---|---:|---|---:|
| 01/05 | 100000 | +20000 từ F1, +80000 từ F4 | 200000 |
| 02/05 | 250000 | -200000 F2, -50000 F3 chuyển ngày | 0 |
| 03/05 | 0 | +50000 F3 chuyển đến | 50000 |
| Tổng | 350000 | -100000 | 250000 |

Một bảng tổng hợp thưa có thể không còn dòng ngày 02/05; một bảng có lịch đầy đủ có thể giữ dòng 0 khi hợp đồng đã xác nhận không còn hoạt động trong phạm vi. Sự khác nhau về biểu diễn này phải được kiểm soát trong consumer/đối soát.

Ngày 05/05 là ngày phát hiện thay đổi, không phải ngày mọi số tiền được ghi nhận. Chỉ xây lại partition ngày 05/05 sẽ bỏ sót các kỳ 01/05, 02/05 và 03/05.

### 7.5. Hai câu hỏi lịch sử

Báo cáo đã được công bố sau B1 có thể từng hiển thị 350000. Báo cáo theo dữ kiện hiện đã hiệu chỉnh cho cùng phạm vi có thể là 250000.

Muốn giải thích cả hai cần product version hoặc lịch sử phù hợp. Một bảng hiện hành duy nhất sau B2 không tự chứng minh người dùng đã thấy gì sau B1.

F4 ngày bán 01/05 chỉ được nhận 05/05. Không đưa F4 vào một tập đầu vào được mô tả là “những gì hệ thống đã biết ngày 03/05” nếu thời điểm khả dụng chưa cho phép.
## 8. Xác định phạm vi ảnh hưởng từ trạng thái trước và sau

### 8.1. Hợp các kỳ cũ và mới

Với một update:

```text
affected_keys = khóa dữ kiện thay đổi
affected_business_dates = ngày trước thay đổi ∪ ngày sau thay đổi
affected_dimensions = nhóm cũ ∪ nhóm mới khi thuộc tính gắn fact đổi
affected_outputs = các mô hình/tổng hợp phụ thuộc tương ứng
```

Với delete, thường chỉ có đóng góp cũ cần loại. Với insert đến muộn, có đóng góp mới ở kỳ cũ. Với sửa ngày/khách/sản phẩm, cần loại khỏi nhóm cũ và thêm vào nhóm mới.

Lưu trạng thái trước trước khi ghi đè hoặc dựng được nó từ lịch sử đúng phiên bản. Nếu bỏ mất ngày cũ của F3, việc chỉ tính lại ngày mới 03/05 sẽ để 50000 còn sót ở ngày 02/05.

### 8.2. Tính lại phạm vi hay áp delta?

Hai hướng thường gặp:

| Hướng | Cách làm | Điều cần bảo vệ |
|---|---|---|
| Xây lại các partition/nhóm bị ảnh hưởng | Đọc đủ trạng thái hiện hành của các nhóm đó và thay đầu ra an toàn | Đầu vào đủ, phạm vi cũ/mới đúng, không ghi dở |
| Áp đóng góp chênh lệch | Trừ đóng góp cũ, cộng đóng góp mới | Before/after chính xác, thứ tự, retry không áp hai lần |

Tính lại phạm vi thường dễ giải thích cho một số mô hình tổng hợp. Áp delta có thể giảm lượng đọc nhưng thêm trách nhiệm lưu hiệu ứng đã áp và xử lý lỗi giữa chừng.

Không áp -200000 của F2 hai lần khi retry delete. Không lấy tiền sau delete là 0 rồi mất thông tin cần trừ khỏi tổng cũ.

### 8.3. Một số chỉ tiêu lan ảnh hưởng xa hơn ngày thay đổi

Sửa tiền một ngày có thể làm đổi tổng lũy kế của các ngày sau. Dữ liệu mới có thể làm đổi xếp hạng toàn kỳ, trung bình trượt hoặc đặc trưng theo cửa sổ.

Không mặc định ảnh hưởng luôn chỉ là một partition. Dùng hợp đồng của mô hình để xác định phạm vi cần tính lại. Lineage theo bảng/cột hỗ trợ, nhưng quy tắc thời gian của chỉ tiêu vẫn cần được hiểu.

## 9. SQL kiểm tra hiện hành sau áp dụng

Ví dụ dùng các cấu trúc SQL phổ biến. `sale_line_state` là bảng trạng thái đã được ghi theo quy tắc khóa/version, gồm source_system, sale_line_id, source_version, operation, sale_date và amount_vnd. Người học tạo fixture theo bài và kiểm tra kiểu/cú pháp phù hợp engine.

### 9.1. Không có hai trạng thái hiện hành cho cùng khóa

```sql
SELECT
    source_system,
    sale_line_id,
    COUNT(*) AS state_row_count
FROM sale_line_state
GROUP BY source_system, sale_line_id
HAVING COUNT(*) <> 1;
```

Bộ chuẩn không trả dòng. Kiểm tra khóa thiếu riêng, vì truy vấn nhóm không tự chứng minh namespace/key hợp lệ.

### 9.2. Kiểm tra version và operation kỳ vọng

Sau B2, F1/F2/F3 ở version 2, F4 ở version 1; F2 là DELETE. So từng khóa với bảng kết quả chuẩn, không chỉ `MAX(source_version)` toàn bảng.

Một version cao của F1 không chứng minh F2 đã áp delete. Tương tự, một checkpoint đã tới cuối B2 không chứng minh mọi thay đổi của B2 đã vào đúng trạng thái.

### 9.3. Tính chỉ tiêu từ active rows

```sql
SELECT
    sale_date,
    COUNT(*) AS active_sale_line_count,
    SUM(amount_vnd) AS active_sale_amount_vnd
FROM sale_line_state
WHERE operation = 'UPSERT'
GROUP BY sale_date
ORDER BY sale_date;
```

Kết quả thưa là 01/05 có hai dòng/200000 và 03/05 có một dòng/50000. Điều kiện UPSERT chỉ phù hợp enum và mô hình trạng thái của bài; không dùng nguyên bộ lọc này cho một bảng change log chứa nhiều phiên bản.

### 9.4. Kiểm tra không quay về bản cũ sau replay

Chạy lại B1 hoặc nhận I8/I9 sau B2, trạng thái vẫn như phần kết quả chuẩn. F2 không trở lại active, F1 không giảm về 100000.

Bộ thử cần có replay lô cũ sau lô mới, không chỉ retry ngay cùng lô trên một đích rỗng. Đây là tình huống thường làm lộ thiếu bảo vệ source_version/tombstone.

## 10. Hàng chờ, tham chiếu muộn và công bố điều chỉnh

### 10.1. Fact có thể hợp lệ nhưng thiếu dimension

Dòng bán đã có tiền đúng nhưng chưa có phiên bản khách tại ngày bán có thể cần pending/unknown/inferred theo hợp đồng. Không bỏ fact âm thầm qua inner join.

Giữ danh tính nguồn, thời gian lookup, lý do và trạng thái. Khi dimension được bổ sung, fact cũ cần được xét lại dù không có thông điệp fact mới.

Nếu ngày của fact đổi, khóa dimension lịch sử có thể cũng phải đổi. Gán khóa cũ vì fact đã từng được RESOLVED có thể sai hiệu lực sau hiệu chỉnh.

### 10.2. Có cho sửa kỳ đã chốt không?

Chính sách có thể là mở lại kỳ, phát hành phiên bản điều chỉnh hoặc ghi một điều chỉnh theo kỳ được xác định. Cách chọn phụ thuộc chỉ tiêu và trách nhiệm nghiệp vụ.

Không chuyển mọi dữ liệu muộn sang ngày hôm nay để tránh sửa báo cáo. Cũng không tự ghi đè bản chốt mà không dấu vết khi người dùng cần giải thích sự thay đổi.

Một bản tạm có thể chấp nhận phần chưa phân giải với thông báo rõ. Bản chính thức cần các điều kiện riêng; “job hoàn thành” không thay chúng.

### 10.3. Kiểm tra trước công bố

Xác minh:

```text
Tập nguồn/manifest/position đã đủ phạm vi
Không có xung đột phiên bản bị che
Số khóa active/deleted/pending được giải thích
Số tiền và ngày/nhóm khớp đối soát
Bảng tổng hợp cùng phiên bản/phạm vi với chi tiết
Quyền và đường người dùng truy cập đúng
Lý do/thời điểm điều chỉnh được lưu khi cần
```

Công bố fact mới nhưng tổng hợp cũ có thể tạo một sản phẩm không nhất quán dù mỗi bảng có atomic commit riêng. Dùng giao dịch nhiều bảng nếu thật sự được hỗ trợ, hoặc cơ chế phiên bản/công bố phù hợp phạm vi.

## 11. Retry, checkpoint và lỗi giữa chừng

### 11.1. Tách tiến độ tiếp nhận và tiến độ áp dụng

Một cursor nguồn có thể đã tiến tới cuối B2 vì raw được giữ đủ, trong khi apply đích chưa xong. Cần metadata để tìm phần chưa áp dụng từ raw hoặc nguồn còn retention.

Không lấy vị trí cao nhất đã nhìn thấy làm bằng chứng toàn bộ đầu ra đã hoàn tất. Cách ly/pending vẫn thuộc phạm vi cần giải thích.

### 11.2. Các điểm lỗi cần diễn tập

```text
Raw ghi xong, apply chưa chạy
Fact update xong, tombstone delete chưa ghi
Trạng thái đích commit xong, checkpoint chưa lưu
Checkpoint lưu trước khi dữ liệu bền vững
Fact mới, bảng tổng hợp hoặc công bố thất bại
Client timeout nhưng commit có thể đã thành công
```

Mỗi tình huống cần đường xác minh hiệu ứng và phục hồi. Không retry append hoặc delta adjustment vô điều kiện rồi mong transaction của công cụ tự loại trùng nghiệp vụ.

### 11.3. Giữ operation ID ở đúng đường thực thi

Run/operation ID giúp truy vết và có thể tham gia cơ chế idempotency nếu hệ thống hỗ trợ. Chỉ in ID trong log không ngăn cùng delete/correction áp nhiều lần vào một bảng delta.

Nếu không rõ commit có thành công, tra metadata/target state theo khả năng hệ thống trước quyết định có thể tạo hiệu ứng lặp. Timeout không tự nghĩa chưa có ghi.

### 11.4. Backfill không được làm sống dữ liệu đã loại

Một tác vụ xây lại từ snapshot cũ có thể không biết F2 DELETE v2 và đưa F2 v1 trở lại. Cần áp trạng thái xóa/version/quyết định vòng đời còn hiệu lực hoặc xây từ nguồn đã bao phủ đầy đủ những thay đổi đó.

Không chỉ tắt bảo vệ version để backfill “chạy được”. Nếu mục tiêu thật sự là tái hiện báo cáo từng công bố, dùng tài nguyên/phiên bản lịch sử có mục đích rõ, không ghi nhầm vào hiện hành.

## 12. Đối soát và chỉ số vận hành

| Chỉ số/kiểm tra | Câu hỏi trả lời |
|---|---|
| Insert/update/delete theo nguồn và phạm vi | Nguồn đang phát loại thay đổi nào, có bất thường không? |
| Bản cũ/gửi lại/xung đột cùng version | Thứ tự và danh tính có được bảo vệ không? |
| Active/deleted/pending theo khóa | Mọi trạng thái được giải thích ở grain đúng chưa? |
| Late data theo event/source/received time | Phần trễ ở đâu và bao nhiêu vượt giới hạn? |
| Kỳ/nhóm cũ mới bị ảnh hưởng | Backfill/tổng hợp đã cập nhật đủ phạm vi chưa? |
| Tổng và tập khóa so với nguồn đúng cutoff | Có mất, nhân hoặc áp thiếu thay đổi không? |
| Tuổi hàng chờ và phần tiền đã biết | Lỗi nào đang ảnh hưởng điều kiện công bố? |
| Trạng thái sau retry/replay | Có quay về version cũ hoặc nhân hiệu ứng không? |
| Lịch sử/snapshot và vòng đời | Còn đủ đường tái lập/phục hồi trong phạm vi cam kết không? |

Đối soát theo khóa và lát cắt quan trọng, không chỉ tổng. Trong bộ bài, F3 đổi ngày giữ nguyên tổng; chỉ so 250000 toàn kỳ sẽ không phát hiện F3 còn ở ngày sai.

Số dòng raw, số phiên bản và số active fact khác nhau: 9, 7 và 3 trong bộ chuẩn. Mỗi phép đo cần tên/grain và mẫu số rõ.

Không đổi mẫu số xuống phần đã chấp nhận để báo 100% đầy đủ. Những thay đổi không bao giờ đến còn cần bằng chứng nguồn/manifest, không thể tìm trong hàng cách ly vốn chỉ chứa dữ liệu đã nhận.

## 13. Phối hợp Spark, dbt và kiến trúc lakehouse

### 13.1. Spark: xử lý trạng thái và cardinality trước khi ghi

Spark có thể đọc các batch thay đổi, kiểm tra version, xây trạng thái và những kỳ bị ảnh hưởng. Cần schema, kiểu tiền, thời gian và khóa theo hợp đồng.

Trước join/merge, kiểm tra khóa, nhiều dòng nguồn cùng đích và version xung đột. `dropDuplicates` tùy ý không xác định nội dung đúng khi cùng version khác nhau.

Nguồn DELETE chỉ có khóa không được ép qua validator bắt buộc có amount như một UPSERT. Quy tắc cần theo operation; ngược lại, không bỏ kiểm tra tiền của UPSERT chỉ vì cùng bảng có DELETE nullable.

### 13.2. dbt incremental: xét cả dữ liệu và phụ thuộc thay đổi

Trong môi trường được hỗ trợ, dbt tổ chức mô hình, materialization, kiểm tra và tài liệu. Hành vi merge/delete/schema phụ thuộc adapter, engine và loại bảng thật.

Điều kiện `sale_date >= current_date - ...` có thể bỏ hiệu chỉnh cũ hơn cửa sổ. Chỉ đọc fact nguồn mới cũng có thể bỏ fact pending cần dimension vừa đến.

Chọn tập đầu vào gồm thay đổi nguồn, hàng chờ và các khóa/phạm vi phụ thuộc bị ảnh hưởng. So incremental với kết quả xây lại đúng trong những ca insert/update/delete/muộn quan trọng; full refresh đúng chưa chứng minh incremental đúng.

### 13.3. Lakehouse: ghi và dọn qua giao thức bảng

Update/delete có thể được hiện thực bằng rewrite hoặc cấu trúc thay đổi/xóa riêng tùy giao thức. Reader phải hiểu tính năng bảng để thấy dữ liệu logic đúng.

Không đọc trực tiếp mọi tệp nền để backfill nếu cách đó bỏ qua delete. Không xóa file để thực hiện business DELETE ngoài metadata của bảng.

Nhiều engine cùng truy cập cần tương thích schema, protocol, catalog và quyền. Có snapshot không tự tạo khóa nghiệp vụ duy nhất hoặc giải quyết mọi xung đột writer.

### 13.4. Điều phối và DataOps

Bộ điều phối quản lý scope, source position, run state và các bước kiểm tra/công bố. Cần phối hợp lô cũ, lô mới và backfill để kết quả cũ không ghi đè hiện hành.

DataOps lưu code, quy tắc operation/version, schema, tombstone policy, cấu hình lookback và bằng chứng đối soát. Khi đổi hợp đồng xóa hoặc lịch sử, đánh giá những fact/mart, cache, tệp xuất và dữ liệu học máy liên quan.

Lineage giúp tìm phạm vi đầu ra phải sửa. Dữ liệu log/cách ly/tombstone vẫn có quyền và vòng đời; không chia sẻ mã khách hoặc toàn payload rộng hơn chỉ để tiện điều tra.

## 14. Bộ tình huống nghiệm thu

| Ca độc lập | Kỳ vọng |
|---|---|
| Sửa tiền cùng khóa | Một fact hiện hành, giá trị mới được áp đúng |
| Đổi ngày hoặc khóa chiều | Đóng góp bị loại khỏi nhóm cũ và thêm đúng nhóm mới |
| Delete rồi replay UPSERT cũ | Bản ghi không sống lại ngoài hợp đồng |
| Cùng key/version khác nội dung | Phát hiện xung đột, không chọn ngẫu nhiên |
| Version mới sai kiểu | Không giả bản cũ là dữ kiện mới nhất đã xác nhận |
| Khóa tái sử dụng | Phân biệt generation/thực thể theo hợp đồng nguồn |
| Fact đến muộn ngoài lookback | Có đường đối soát/backfill, không bỏ âm thầm |
| Snapshot thiếu tệp | Không suy xóa từ ảnh dở |
| Fact chưa có dimension lịch sử | Giữ trạng thái và phân giải lại đúng mốc |
| Chạy lại lô cũ sau lô mới | Hiện hành/version không quay ngược |
| Fact commit, tổng hợp lỗi | Không công bố tập phiên bản như hoàn tất |
| Backfill/restore sau quyết định xóa | Không tái công bố dữ liệu bị loại trái chính sách |

Dùng fixture tổng hợp có trạng thái trước, đầu vào và kỳ vọng riêng cho từng ca. Không cộng dữ liệu lỗi vào bộ chuẩn rồi tiếp tục đối chiếu tổng 250000.

Thử tải đại diện khi cần đánh giá chi phí sửa/xóa và phạm vi đọc lại. Một delta nhỏ có thể vẫn gây quét/rewrite lớn tùy layout, giao thức và engine; số dòng thay đổi chưa đủ dự báo thời gian hay hóa đơn.

## 15. Bài tập tự kiểm tra

### Bài 1: Hiệu chỉnh hay hoàn tiền?

Nguồn gửi F1 version 2 sửa giá trị từ 100000 thành 120000. Một nguồn khác phát Refund R1 = 20000 liên quan Payment P1.

Hai trường hợp có cùng grain/operation không? Vì sao không append hai version F1 như hai giao dịch hoặc dùng DELETE như một khoản hoàn?

### Bài 2: Tính kết quả B2

Dùng toàn bộ tình huống của bài. Sau B2 có bao nhiêu lần nhận, cặp key/version, khóa trạng thái và fact active? Tổng tiền và các ngày nghiệp vụ đúng là gì?

Những thay đổi nào tăng/giảm tổng, thay đổi nào chỉ đổi phân bổ ngày?

### Bài 3: Bản cũ sau delete

F2 DELETE v2 đã được áp dụng, sau đó F2 UPSERT v1 được gửi lại. Pipeline đã xóa hết F2 khỏi fact và cũng không giữ metadata version nào.

Nguy cơ là gì? Cần giữ trạng thái tối thiểu hoặc cơ chế nào để ngăn tái tạo sai? Vòng đời của metadata đó cần xét những đường replay nào?

### Bài 4: Chỉ xây lại ngày mới

F3 chuyển sale_date từ 02/05 sang 03/05, tiền 50000. Tác vụ chỉ xây lại bảng tổng hợp ngày 03/05.

Điều gì có thể còn sai ngày 02/05? Cần giữ before/after nào và lấy hợp phạm vi ra sao? Vì sao tổng có thể bị tăng khi fact chi tiết vẫn chỉ có một F3?

### Bài 5: Vắng khỏi snapshot

Nguồn dự kiến có ba tệp snapshot, nhưng consumer mới nhận hai. Một script lấy hiệu khóa với đích để phát delete.

Điều kiện nào chưa được chứng minh? Phải làm gì với trạng thái công bố và đối soát trước khi suy vắng nghĩa xóa?

### Bài 6: Incremental và dữ liệu chờ

Một fact nhận tuần trước đang chờ phiên bản khách lịch sử. Hôm nay dimension đủ nhưng không có fact nguồn mới. Mô hình chỉ chọn fact có ingested_at hôm nay.

Vì sao chưa phân giải được? Cần thêm những tập khóa/phạm vi nào, và khi cập nhật phải bảo toàn những dữ kiện gì của fact?

## 16. Gợi ý tự đối chiếu

**Bài 1:** F1 là cùng dữ kiện ở phiên bản hiệu chỉnh, còn refund là một sự kiện khác liên quan thanh toán gốc theo hợp đồng. Hai version không phải hai giao dịch độc lập; DELETE loại khỏi hiện hành không tự có ngữ nghĩa tiền đã hoàn. Phải giữ danh tính/operation và vai trò thời gian theo nguồn có thẩm quyền.

**Bài 2:** Có 9 lần nhận, 7 cặp key/version duy nhất, 4 khóa trạng thái gồm F2 deleted và 3 fact active. Tổng 250000: ngày 01/05 là 200000, ngày 02/05 là 0 trong biểu diễn lịch đầy đủ, ngày 03/05 là 50000. Sửa F1 +20000, delete F2 -200000, late F4 +80000; F3 giữ tiền và chuyển 50000 giữa hai ngày. I8/I9 không tạo thêm hiệu ứng.

**Bài 3:** UPSERT cũ có thể bị coi là khóa mới và làm F2 sống lại. Cần version/deletion state hoặc cơ chế nguồn/đích đủ để xác nhận v1 thấp hơn delete v2, cùng kiểm soát ghi đồng thời. Thời hạn phải xét replay nguồn, raw, backfill, consumer và restore, đồng thời đáp ứng chính sách lưu dữ liệu và quyền; không tự giữ định danh mãi mãi.

**Bài 4:** 50000 có thể còn trong tổng cũ ngày 02/05, trong khi 03/05 đã thêm 50000, khiến tổng dẫn xuất bị cộng hai lần dù fact hiện hành duy nhất. Giữ ngày/nhóm trước và sau, tính lại hoặc áp delta đúng cả hai phạm vi với retry an toàn. Chỉ biết ngày mới không đủ loại đóng góp cũ.

**Bài 5:** Chưa chứng minh ảnh đầy đủ, nhất quán và cùng phạm vi. Cần đủ manifest/tệp, schema/kiểm tra và đối soát theo hợp đồng trước khi dùng hiệu khóa. Giữ hoặc công bố tạm đúng chính sách, không phát xóa hiện hành từ một ảnh dở và không giảm mẫu số xuống hai tệp đã nhận.

**Bài 6:** Fact cũ không thuộc bộ lọc ingested_at mới. Cần tập pending, thay đổi dimension và các khoảng hiệu lực/khóa bị ảnh hưởng, cùng đối soát định kỳ phù hợp. Cập nhật khóa chiều/trạng thái đúng lịch sử, giữ khóa fact, ngày nghiệp vụ và tiền nếu không có hiệu chỉnh dữ kiện; không append thêm bản fact thứ hai để phân giải.

## 17. Ghi nhớ

Sửa, xóa và đến muộn cần được xử lý như những thay đổi có danh tính, thứ tự và ngữ nghĩa. Chọn cơ chế nguồn bao phủ update/delete, giữ bằng chứng đủ và không để bản cũ làm hiện hành quay về quá khứ.

Tính phạm vi ảnh hưởng từ trạng thái trước lẫn sau, đối soát theo khóa/ngày/nhóm và công bố phiên bản điều chỉnh đúng hợp đồng. Khi retry, tombstone, pending, backfill và vòng đời được quản lý cùng Spark, dbt, warehouse hoặc lakehouse trong DataOps, pipeline theo lô có thể cập nhật lịch sử mà vẫn giải thích được số liệu.