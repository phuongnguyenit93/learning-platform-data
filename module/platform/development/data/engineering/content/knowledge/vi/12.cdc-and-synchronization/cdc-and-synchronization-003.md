# Mô hình hóa sự kiện insert, update, delete và tombstone

Một cập nhật có giá trị null không tự là thao tác xóa dòng. Một sự kiện delete có phần `after` null cũng không nhất thiết là thông điệp có toàn bộ value null. Một tombstone trong nhật ký compact lại có mục tiêu khác dấu xóa được giữ trong bảng trạng thái đích. Nếu gộp những trường hợp này, consumer có thể bỏ sót delete hoặc xóa nhầm dữ liệu mới.

Trong Data Engineering, mô hình sự kiện CDC là hợp đồng nối nguồn thay đổi với kho dữ liệu, lakehouse và các sản phẩm downstream. Spark, các engine được dbt sử dụng, checkpoint, bộ điều phối, kiểm tra chất lượng, lineage và DataOps đều cần giữ cùng ngữ nghĩa khi xử lý theo lô hoặc theo luồng. Mục tiêu của bài là xác định rõ khóa, thao tác, payload, thứ tự và cách diễn giải dấu xóa trước khi chọn câu lệnh ghi.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt insert, update, delete và các cách dùng thuật ngữ tombstone.
- Thiết kế envelope có đủ định danh, metadata và trạng thái trước/sau theo hợp đồng.
- Giữ khác biệt giữa trường vắng, trường null và value null ở tầng truyền.
- Áp thay đổi vào bảng hiện tại mà không cộng lặp hoặc ghi lùi phiên bản.
- Xử lý xóa đến trước insert và bản cũ đến sau xóa.
- Đánh giá tác động của compaction, retention và việc tái sử dụng khóa.

## 2. Bắt đầu từ grain và phạm vi định danh

### 2.1. Sự kiện khác thực thể

Một đơn có thể được tạo một lần, cập nhật nhiều lần và bị xóa. Sổ sự kiện có grain một dòng/sự kiện được nhận diện; bảng trạng thái hiện tại có grain một dòng/đơn trong namespace đã quy định.

Cần tách:

| Định danh | Câu hỏi trả lời |
|---|---|
| Khóa thực thể | Thay đổi liên quan đơn hoặc đối tượng nào? |
| Event ID | Đây là cùng sự kiện được gửi lại hay một sự kiện khác? |
| Phiên bản/thứ tự nguồn | Thay đổi nào được áp sau cho cùng thực thể? |
| Schema/contract version | Payload được giải mã và diễn giải theo hợp đồng nào? |
| Mã batch/attempt | Công việc kỹ thuật nào đã tiếp nhận/xử lý? |

Không dùng schema version để chọn trạng thái mới nhất của đơn. Không dùng attempt ID mới của consumer để tạo event nghiệp vụ mới.

### 2.2. Namespace là một phần của khóa

Một khóa có thể cần `(source_system, source_table, tenant_id, order_id)` hoặc phạm vi khác mà nguồn bảo đảm. Cùng `order_id = O1` ở hai tenant chưa chắc cùng đơn.

Chỉ giữ phần mã rồi merge có thể cập nhật hoặc xóa đối tượng sai. Nếu dùng hash/khóa thay thế, vẫn cần cách tạo ổn định có namespace và provenance để đối soát; hash không tự giải quyết semantics định danh.

### 2.3. Thứ tự phải có phạm vi rõ

Một vị trí nguồn có thể chỉ so sánh được trong một partition, một stream epoch hoặc một nguồn cụ thể. Không so offset của hai partition như một số phiên bản toàn cục.

Timestamp không mặc định đủ phân biệt: nhiều thay đổi có thể cùng thời điểm theo độ chính xác nguồn, hoặc đến sai thứ tự. Cần dùng metadata thứ tự được nguồn/connector xác nhận và giữ giới hạn đó trong hợp đồng.

## 3. Bốn loại thông tin thường gặp

| Loại | Nghĩa logic | Payload có thể có | Điều phải làm rõ |
|---|---|---|---|
| Insert | Tạo một dòng/đối tượng trong phạm vi nguồn | Khóa và ảnh sau | Có phải trạng thái đầy đủ không? Gửi lại xử lý thế nào? |
| Update | Sửa dòng đã có | Khóa, ảnh trước/sau hoặc phần thay đổi | Full-state hay patch? Thay khóa biểu diễn ra sao? |
| Delete | Dòng bị loại khỏi trạng thái nguồn | Khóa, metadata; có thể có ảnh trước | Có đủ khóa và thứ tự để áp tại đích không? |
| Tombstone | Một dấu biểu diễn trạng thái xóa theo ngữ cảnh | Có thể là key + value null hoặc một dòng trạng thái xóa | Đang nói về log truyền, bảng đích hay lưu trữ vật lý? |

Không có một envelope chung được mọi nguồn CDC sử dụng. Các mã `I/U/D`, tên `create/update/delete`, snapshot/read và cấu trúc before/after là những quy ước cần ánh xạ từ giao diện thực tế.

Một record snapshot ban đầu không tự là sự kiện insert nghiệp vụ vừa mới xảy ra. Nó có thể chỉ cho biết đối tượng đang tồn tại ở ranh giới snapshot. Nếu nguồn có loại snapshot riêng, cần giữ hoặc diễn giải đúng thay vì tự dùng thời điểm nạp như thời điểm tạo.

## 4. Envelope CDC minh họa

Ví dụ sau là hợp đồng học tập, không phải wire format của một sản phẩm cụ thể:

```json
{
  "contract_version": "orders.cdc.v1",
  "event_id": "srcA/orders/epoch1/p0/105/0",
  "source": {
    "system": "srcA",
    "table": "orders",
    "stream_epoch": "epoch1",
    "partition": "0",
    "position": "105",
    "event_index": 0
  },
  "key": {
    "tenant_id": "T1",
    "order_id": "O1"
  },
  "operation": "update",
  "entity_version": 4,
  "before": {"amount": 100},
  "after": {"amount": 120},
  "source_committed_at": "2026-01-20T01:00:00Z",
  "ingested_at": "2026-01-20T01:00:02Z"
}
```

Amount dùng đơn vị giả định đã thống nhất trong ví dụ; không tự gán loại tiền. `source_committed_at` và `ingested_at` là hai mốc khác nhau, không thay cho thời điểm nghiệp vụ nếu sản phẩm cần mốc đó.

### 4.1. Những điều ví dụ cam kết

- `event_id` ổn định khi cùng sự kiện được giao lại.
- `entity_version` tăng theo mỗi khóa đơn trong phạm vi nguồn của bài.
- Update mang trạng thái đầy đủ của những thuộc tính được mô hình đích quản lý trong ví dụ.
- Vị trí nguồn có cấu trúc để truy vết, không bị tự đổi thành một số có thứ tự toàn cục.
- Khóa ở envelope là nguồn nhận diện đích; nếu payload cũng có khóa, phải kiểm tra tính nhất quán.

Nguồn thật không cung cấp entity version thì không được tự bịa một version từ giờ nhận rồi coi đó là thứ tự nguồn. Phải xác định cách dùng cursor/metadata khác hoặc ghi giới hạn chưa đủ điều kiện.

### 4.2. Before và after không luôn đầy đủ

Một connector có thể chỉ có khóa trong before hoặc chỉ những trường đổi trong after. Một số loại cột có thể cần đọc bổ sung hay có giới hạn theo cấu hình.

Khi cần dữ liệu lịch sử hoặc đảo ảnh hưởng, phải biết thông tin có đủ không. Không gọi một API lấy trạng thái hiện tại rồi coi kết quả đó là ảnh trước tại thời điểm sự kiện; trạng thái có thể đã đổi tiếp.

## 5. Update: ảnh đầy đủ, patch và null

### 5.1. Trạng thái đầy đủ

Nếu after là trạng thái đầy đủ theo hợp đồng, consumer có thể thay giá trị đã quản lý khi phiên bản mới hơn được chấp nhận. Những cột không thuộc phạm vi ảnh cần quy tắc riêng, không được tự xóa vì không xuất hiện trong một cấu trúc rút gọn.

Ví dụ after amount 120 nghĩa amount của đơn trở thành 120; không phải cộng thêm 120 vào 100. Cùng kiểu số có thể biểu diễn trạng thái hoặc số gia, nên cần nghĩa rõ.

### 5.2. Partial update

Một patch chỉ gửi địa chỉ không tự yêu cầu amount thành null. Có thể cần cờ hiện diện, danh sách trường thay đổi hoặc cấu trúc patch rõ để phân biệt:

```text
Trường vắng → không tác động trường đó theo hợp đồng patch.
Trường có mặt với null → đặt giá trị thành null nếu được phép.
Trường có mặt với giá trị → cập nhật giá trị đó.
```

`COALESCE(incoming, old)` không giải quyết mọi trường hợp vì nó có thể bỏ yêu cầu đặt null hợp lệ. Parser đã biến cả trường vắng và parse lỗi thành null còn cần metadata/lý do riêng để không mất thông tin.

### 5.3. Bỏ phiên bản trung gian có thể làm mất patch

Nếu phiên bản 5 chỉ sửa địa chỉ và phiên bản 6 chỉ sửa tên, chọn duy nhất after của phiên bản 6 không nhất thiết tạo đủ trạng thái. Cần áp chuỗi patch đúng thứ tự hoặc một cơ chế hợp nhất trạng thái được chứng minh.

Chọn phiên bản cao nhất trong batch chỉ phù hợp khi mỗi ứng viên mang đủ trạng thái cần thiết, hoặc đã được chuẩn hóa thành trạng thái đầy đủ. Đừng dùng cùng thuật toán cho mọi loại envelope.

## 6. Delete: khóa và thứ tự vẫn cần tồn tại

### 6.1. After null không có nghĩa toàn thông điệp null

Một delete có thể là:

```json
{
  "contract_version": "orders.cdc.v1",
  "event_id": "delete-O2-v6",
  "key": {"tenant_id": "T1", "order_id": "O2"},
  "operation": "delete",
  "entity_version": 6,
  "before": {"amount": 200},
  "after": null
}
```

Toàn envelope vẫn có dữ liệu: khóa, thao tác, phiên bản và provenance. Không áp quy tắc “after null thì bỏ record lỗi” khi delete hợp lệ dùng chính biểu diễn đó.

Ảnh before có thể vắng hoặc chỉ có khóa theo nguồn. Consumer đồng bộ trạng thái có thể vẫn xóa đúng nếu khóa và thứ tự đủ, nhưng một phép phân tích cần amount cũ phải có nguồn thông tin khác phù hợp.

### 6.2. Không có dòng đích chưa chứng minh delete thừa

Delete có thể đến khi consumer chưa thấy insert, hoặc snapshot/luồng đang được điều hòa. Nếu bỏ hoàn toàn dấu xóa, một insert/update cũ tới sau có thể tạo lại dòng.

Có thể cần giữ trạng thái đã xóa cùng phiên bản cao nhất, hoặc một ledger tương đương. Điều này không yêu cầu giữ toàn bộ payload cũ; giữ gì vẫn phải phù hợp quyền và retention.

### 6.3. Xóa logic khác kết thúc mọi bản sao

Delete khỏi bảng hiện tại không tự xóa ngay byte khỏi lịch sử snapshot, raw, cache hoặc bản sao. Nếu cần thực thi một chính sách xóa/lưu giữ, phải xác định phạm vi và cơ chế thực tế của các lớp liên quan.

CDC delete là một tín hiệu thay đổi trạng thái nguồn, không tự là một quy trình hoàn chỉnh quản lý vòng đời dữ liệu của cả nền tảng.

## 7. Hai nghĩa tombstone phải tách rõ

### 7.1. Tombstone ở tầng log/transport

Trong một số nhật ký compact theo key, một thông điệp có key và value null được dùng làm dấu loại key theo semantics của log:

```text
key   = {tenant_id: T1, order_id: O2}
value = null
```

Một nguồn có thể phát delete envelope trước rồi phát marker này. Một nguồn khác có thể dùng một giao thức khác, hoặc dùng chính tombstone làm tín hiệu xóa được tài liệu hóa. Consumer phải biết loại nào đang được nhận; không áp quy tắc chung “bỏ mọi value null” hoặc “mọi value null là một delete nghiệp vụ mới”.

Null value ở tầng truyền khác chuỗi văn bản `"null"`, object thiếu field, hoặc một field after null. Deserializer cần giữ được sự phân biệt, không cố parse mọi value null như JSON hỏng rồi cách ly delete hợp lệ.

### 7.2. Tombstone ở bảng trạng thái đích

Một bảng có thể giữ:

```text
source_key
last_source_version
is_deleted = true
payload = null hoặc phần tối thiểu theo hợp đồng
```

Đây là trạng thái giúp ngăn bản cũ ghi lại, không nhất thiết là một thông điệp null ở log. Bảng hoạt động lọc `is_deleted = false`; bảng trạng thái đầy đủ có thể vẫn có các khóa đã xóa.

Không đếm mọi dòng trạng thái là số đơn còn hoạt động. Không xóa tombstone chỉ để số dòng bằng số đơn mà quên mục tiêu chống tái sinh dữ liệu cũ.

### 7.3. Marker không có thứ tự không được xóa tùy ý trạng thái mới

Nếu một marker chỉ có key và null mà không có thông tin phiên bản đủ cho consumer, không tự áp nó như một lệnh xóa vô điều kiện lên một trạng thái đã tái tạo mới hơn. Phải theo thứ tự/giao thức log hoặc liên kết tới delete có metadata theo hợp đồng.

Một consumer nhận event D đầy đủ và marker compact theo sau không được tính thành hai lần hủy, hai giao dịch điều chỉnh hoặc hai lần giảm tổng. Marker phục vụ vòng đời log không tự là một sự kiện nghiệp vụ mới.

## 8. Compaction và giữ dấu xóa có giới hạn

### 8.1. Log compact không phải lịch sử đầy đủ

Cơ chế compact có thể giữ trạng thái theo key thay vì mọi phiên bản đã từng xuất hiện. Chi tiết giữ/xóa marker và thời gian thực hiện phụ thuộc hệ thống, chính sách và trạng thái consumer.

Một log còn giữ được trạng thái mới nhất có thể hỗ trợ một số kiểu bootstrap, nhưng không mặc nhiên giữ đủ mọi thay đổi để dựng lịch sử nghiệp vụ bất kỳ. Cần xem payload, marker và những thứ đã bị loại.

### 8.2. Consumer cũ có thể còn dữ liệu cần xóa

Một consumer ngừng lâu, giữ trạng thái O2 cũ, rồi tiếp tục sau khi tín hiệu xóa không còn đọc được có thể không biết phải xóa O2. Không được coi “không thấy key trong phần đọc mới” là tự đủ cho một lệnh xóa chính xác.

Cần thời hạn đọc lại phù hợp, giám sát lag, snapshot nền hoặc cơ chế full reconciliation theo giao thức. Nếu vượt khả năng lịch sử, có thể phải xây lại trạng thái thay vì tiếp tục từ checkpoint cũ một cách mù quáng.

### 8.3. Khi bỏ tombstone ở đích

Phải xem bản cũ còn có thể tới từ retry, replay raw, snapshot cũ hay consumer/producer khác không. Có thể cần mốc tiến độ, generation hoặc epoch đủ để bác bỏ bản cũ sau khi dọn chi tiết.

Không có một số ngày chung an toàn cho mọi nguồn. Retention phải được thiết kế cùng thời hạn replay, chính sách nguồn và yêu cầu dữ liệu. Định danh tombstone cũng có thể cần quản trị; không mặc định giữ vô hạn mọi dấu xóa.

## 9. Ví dụ xuyên suốt: không làm sống lại dòng đã xóa

### 9.1. Hợp đồng ví dụ

Tất cả khóa thuộc cùng namespace `srcA/orders/T1`. Entity version tăng theo từng đơn; insert/update là trạng thái đầy đủ amount. Amount dùng cùng đơn vị giả định. Delete không mang một số gia cần cộng; marker transport được xử lý riêng theo giao thức, không cấp thêm phiên bản nghiệp vụ.

Ban đầu:

| Đơn | Phiên bản | Đã xóa? | Amount |
|---|---:|---|---:|
| O1 | 3 | false | 100 |
| O2 | 5 | false | 200 |

### 9.2. Các thông điệp nhận

| Thông điệp | Đơn | Phiên bản | Nội dung |
|---|---|---:|---|
| E1 | O1 | 4 | Update amount 120 |
| E1 gửi lại | O1 | 4 | Cùng payload |
| E2 | O2 | 6 | Delete |
| T2 | O2 | — | Marker key/value null của log, gắn với giao thức sau delete |
| E3 | O3 | 9 | Delete, đích chưa có O3 |
| E4 | O1 | 2 | Update amount 90 đến muộn |
| E5 | O2 | 5 | Update amount 200 đến muộn |
| E6 | O4 | 1 | Insert amount 50 |

Chỉ có một copy nghiệp vụ của E1. T2 không được xem như một sự kiện hủy mới để áp thêm hiệu ứng. Nó cũng không cung cấp một entity version mới trong fixture.

### 9.3. Trạng thái cuối đúng

| Đơn | Phiên bản được giữ | Đã xóa? | Amount ở bảng trạng thái ví dụ |
|---|---:|---|---:|
| O1 | 4 | false | 120 |
| O2 | 6 | true | NULL |
| O3 | 9 | true | NULL |
| O4 | 1 | false | 50 |

Có 4 khóa trạng thái, **2 đơn hoạt động**, tổng amount hoạt động **170**. O2 v5 không vượt v6 nên không sống lại. O1 v2 không ghi lùi v4. O3 giữ dấu xóa dù insert chưa được nhìn thấy.

Một O3 v8 đến sau cũng không được chèn như đối tượng mới theo mô hình này. Nếu nguồn cho tạo lại cùng khóa bằng một phiên bản lớn hơn, đó là một thay đổi hợp lệ có thể được chấp nhận theo chính sách vòng đời; không tự cấm mọi sự xuất hiện tương lai hoặc tự chấp nhận việc version reset không có namespace/generation.

## 10. Thuật toán áp trạng thái khái quát

Mã giả dưới đây áp dụng cho **full-state** và thứ tự phiên bản của ví dụ, không phải mọi loại patch hoặc connector:

```text
Nhận message theo wire contract.

Nếu là transport tombstone:
    xử lý theo giao thức log đã xác định;
    không tự tạo một delete nghiệp vụ mới thiếu metadata;
    ghi dấu quan sát cần thiết và kết thúc nhánh này.

Nếu là CDC envelope:
    kiểm tra schema, namespace, khóa, operation, version và payload.
    nếu event_id đã thấy:
        cùng payload chuẩn hóa → giao lại, không áp thêm;
        khác payload → báo xung đột theo chính sách.

    đọc trạng thái hiện tại và phiên bản cuối của khóa.
    nếu incoming_version thấp hơn:
        giữ raw/provenance theo hợp đồng, không ghi lùi trạng thái.
    nếu bằng:
        cùng trạng thái → không đổi hiệu ứng;
        khác trạng thái → xung đột, không chọn ngẫu nhiên.
    nếu mới hơn hoặc chưa có:
        insert/update → ghi trạng thái đầy đủ được chấp nhận;
        delete → ghi is_deleted và phiên bản, bỏ payload không cần giữ.

    commit dữ liệu, dấu đã áp sự kiện và tiến độ
    trong phạm vi/giao thức có thể phục hồi được thiết kế.
```

Dấu event đã áp và dữ liệu ở hai hệ khác nhau không tự nằm trong một transaction. Nếu lỗi sau ghi trước ACK, cần tra trạng thái hoặc retry idempotent. Không ghi “đã xử lý” trước dữ liệu trong một bước riêng rồi bỏ qua khi dữ liệu thật chưa có.

Trong một bảng hiện tại, có thể dùng merge/upsert theo entity key và điều kiện phiên bản ở nhánh cập nhật. Không đặt điều kiện “source version lớn hơn” làm điều kiện nhận diện duy nhất rồi để bản cũ rơi sang nhánh insert.

Nếu có nhiều writer, kiểm tra trước ghi chưa đủ chống race. Cần mức cô lập, điều kiện commit, ràng buộc hoặc điều phối phù hợp nền tảng, cùng kiểm chứng sau lỗi/đồng thời.

## 11. Thay khóa và tái sử dụng khóa

### 11.1. Primary key thay đổi

Một nguồn có thể biểu diễn đổi khóa bằng một update có before/after key, bằng delete khóa cũ + insert khóa mới hoặc một cấu trúc riêng. Consumer phải hiểu đúng giao diện đó.

Nếu chỉ upsert khóa mới mà không loại trạng thái khóa cũ, đích có thể giữ hai đối tượng. Nếu xóa khóa cũ quá sớm nhưng chưa công bố khóa mới, người dùng có thể nhìn thấy thiếu trong khoảng chuyển đổi. Mức nhất quán cần được chọn và kiểm chứng theo giao dịch/đích.

### 11.2. Mã được cấp lại

Nếu order_id hoặc mã đối tượng được tái sử dụng cho một thực thể khác và phiên bản reset, khóa cũ cùng version cao có thể chặn nhầm dữ liệu mới, hoặc một consumer khác có thể gộp hai vòng đời.

Cần định danh bất biến, lifecycle/generation hoặc hiệu lực có bằng chứng từ nguồn. Không tự dùng thời gian nhận làm generation chỉ để vượt tombstone, vì retry cũ cũng được nhận lúc mới.

Phạm vi khóa là một quyết định nghiệp vụ và hệ thống nguồn; không thể sửa đầy đủ bằng đổi kiểu hash mà không có thông tin phân biệt vòng đời.

## 12. Mô hình các lớp đầu ra

| Lớp/đầu ra | Grain | Vai trò với delete/tombstone |
|---|---|---|
| Raw nhận | Một lần nhận hoặc capture theo hợp đồng | Giữ wire/payload và provenance đủ điều tra trong retention |
| Sổ sự kiện | Một sự kiện nguồn được chấp nhận | Phân biệt bản gửi lại, xung đột, delete và marker transport |
| Trạng thái hiện tại | Một entity key/generation | Áp version, giữ dấu xóa khi cần ngăn bản cũ |
| Giao diện hoạt động | Một đối tượng chưa xóa | Lọc trạng thái theo hợp đồng rõ |
| Lịch sử/phân tích | Sự kiện, phiên bản hoặc fact có grain riêng | Diễn giải xóa, hủy và điều chỉnh theo nhu cầu nghiệp vụ |

Một delete kỹ thuật không tự là “đơn bị hủy” trong chỉ số kinh doanh. Nguồn có thể dọn dữ liệu vận hành sau thời hạn trong khi báo cáo vẫn phải theo chính sách lưu giữ của sản phẩm; hoặc có một yêu cầu xử lý dữ liệu khác cần áp dụng rộng hơn. Cần xác định nghĩa và quyền, không để thao tác vật lý thay quyết định nghiệp vụ.

Không tự cộng số delete vào một chỉ số hủy hoặc trừ amount khỏi báo cáo mà chưa biết đó là trạng thái, số gia hay một sự kiện miền được xác nhận.

## 13. Kiểm tra hợp đồng và phục hồi

| Tình huống thử | Điều cần kiểm chứng |
|---|---|
| Insert giao lại | Không tạo thêm thực thể/sự kiện nghiệp vụ |
| Update version cũ tới sau mới | Không ghi lùi |
| Cùng event ID khác payload | Phát hiện xung đột |
| Cùng entity version khác payload | Không chọn tùy ý |
| Delete after null | Vẫn được nhận diện đúng qua envelope |
| Transport value null | Không bị parse nhầm hoặc áp thêm hiệu ứng ngoài giao thức |
| Delete trước insert | Giữ đủ trạng thái để chặn bản cũ |
| Partial update đặt null | Phân biệt trường vắng và yêu cầu null |
| Thay primary key | Khóa cũ/mới phản ánh đúng, không để bản sao ngoài chủ đích |
| Lỗi sau đích commit trước ACK | Retry giữ cùng kết quả nghiệp vụ |
| Vượt retention log/tombstone | Phát hiện không còn đủ cơ sở tiếp tục; dùng đường rebuild phù hợp |

Đối chiếu theo khóa và phiên bản, không chỉ số dòng. Một delete thiếu và một insert thiếu có thể bù tổng đếm nhưng để trạng thái sai.

Thử với snapshot-to-change handoff nếu có: delete xảy ra trong lúc nạp ban đầu phải được phản ánh theo giao thức. Không mặc định snapshot và stream tự có cùng ranh giới chỉ vì chạy trong cùng một job.

## 14. Vận hành với dbt, Spark và DataOps

Spark có thể giải mã, chuẩn hóa và áp CDC qua connector/bảng được hỗ trợ. Nếu deserializer biến null transport thành record lỗi chung, phải sửa ranh giới giải mã theo hợp đồng trước khi bàn chuyện merge.

Các mô hình dbt downstream cần nhận biết thay đổi/xóa ở khóa hoặc kỳ cũ. Chỉ xử lý ngày mới có thể để lại tổng cũ sau delete. Lineage cho biết mô hình phụ thuộc; logic phạm vi cho biết những ngày/nhóm cần làm mới.

Catalog và định dạng bảng lakehouse quản lý snapshot, schema và commit; tombstone ở transport không tự đồng nghĩa một delete file hay metadata xóa của định dạng bảng. Cần ánh xạ qua engine đúng, không sửa tệp vật lý ngoài giao thức.

DataOps giữ phiên bản schema, mapping operation, chính sách xóa, cấu hình retention và runbook. Theo dõi lag, số delete, marker, giao lại, xung đột, bản cũ bị chặn và chênh đối soát. Không có delete trong một kỳ có thể là bình thường; cần nguồn/heartbeat và kỳ vọng phù hợp trước khi cảnh báo.

Quyền và retention áp dụng cho cả ảnh before, tombstone, raw và log. Ghi payload nhạy cảm đầy đủ vào log lỗi không phải điều kiện bắt buộc của lineage; có thể giữ tham chiếu ở nơi được bảo vệ phù hợp.

## 15. Bài tập thực hành

### 15.1. Đề bài

Dùng đúng trạng thái đầu và E1–E6/T2 ở phần 9. Các câu hỏi độc lập:

1. Viết khóa đầy đủ, grain sổ sự kiện và grain bảng trạng thái.
2. Xác định trạng thái cuối, số khóa trạng thái, số đơn hoạt động và tổng amount hoạt động.
3. Vì sao E1 gửi lại không tạo trạng thái mới, nhưng E2 vẫn cần giữ phiên bản sau xóa?
4. E3 có thể bị bỏ chỉ vì O3 chưa có ở đích không?
5. Vì sao T2 không được tự tính như một lần hủy nghiệp vụ mới trong hợp đồng bài?
6. Nếu một patch không có amount, có được đặt amount thành null không?
7. Sau khi dọn dấu xóa, một O2 v5 được replay từ raw. Cần điều kiện nào ngăn nó sống lại?
8. Nêu ít nhất bốn phép thử và các bằng chứng cần nộp khi triển khai consumer.

### 15.2. Phần tự đối chiếu

**Câu 1:** Namespace trong bài là srcA/orders/T1 cùng order_id. Sổ nhận diện một sự kiện theo event ID ổn định, bảng trạng thái một dòng/entity key theo phiên bản được chấp nhận. Marker transport có nhánh xử lý riêng; không bị coi là một dòng đơn mới.

**Câu 2:** O1 v4 amount 120 hoạt động; O2 v6 đã xóa; O3 v9 đã xóa; O4 v1 amount 50 hoạt động. Có 4 khóa trạng thái, 2 đơn hoạt động, tổng 170. Bản O1 v2 và O2 v5 không ghi đè phiên bản cao hơn.

**Câu 3:** E1 cùng ID/payload là giao lại, không tạo hiệu ứng thêm. E2 giữ mốc xóa v6 để chặn O2 v5; nếu xóa hết thông tin thứ tự mà không cơ chế tương đương, consumer có thể coi khóa chưa có và insert lại.

**Câu 4:** Không theo mô hình đã chọn. Delete có thể tới trước trạng thái, và O3 v8 có thể đến sau. Tombstone v9 hoặc ledger tương đương ngăn nó được tạo lại từ dữ liệu cũ.

**Câu 5:** T2 là marker log theo sau delete, không có entity version nghiệp vụ mới trong fixture. Nó không tự chứng minh một lần hủy đơn khác hoặc số gia tiền mới. Nguồn thật dùng tombstone làm tín hiệu chính phải có hợp đồng khác được xử lý rõ.

**Câu 6:** Không tự như vậy. Trường vắng và trường có mặt null có semantics riêng. Cần giữ cờ hiện diện/giao thức patch và đủ chuỗi thay đổi để tạo trạng thái đúng.

**Câu 7:** Cần một trạng thái phiên bản cao nhất, generation/epoch hoặc bằng chứng tiến độ đủ để từ chối bản cũ, hay một giao thức rebuild không áp vào trạng thái tồn tại theo cách đó. Không đủ để nói đã qua một số ngày rồi mọi replay đều an toàn.

**Câu 8:** Giao lại, bản cũ sau mới/xóa, same-ID/version xung đột, delete trước insert, after-null/transport-null, patch/null, thay khóa và lỗi commit/ACK. Bằng chứng gồm input theo schema, khóa/phiên bản, snapshot/cursor nguồn, trạng thái đích, chỉ số đối soát, phiên bản mã và kết quả thử. Chọn theo những khả năng consumer thật sự công bố.

## 16. Câu hỏi tự kiểm tra

- Vì sao một envelope delete có after null vẫn có nhiều thông tin cần xử lý?
- Tombstone transport và tombstone trạng thái đích khác nhau ở nguồn thẩm quyền và mục tiêu nào?
- Khi log đã compact, điều gì không thể mặc định về lịch sử còn lại?
- Tại sao chọn phiên bản cao nhất chưa đủ cho partial update?
- Một delete nguồn có tự đủ nghĩa để giảm chỉ số kinh doanh không?
- Khi nguồn tái sử dụng mã và reset version, mô hình cần thêm thông tin gì để phân biệt vòng đời?

Sự kiện CDC đáng tin cần giữ rõ đối tượng, thao tác, payload và thứ tự. Khi insert/update/delete được tách khỏi các dấu xóa ở transport và trạng thái đích, consumer có thể xử lý giao lại, dữ liệu muộn và replay mà không ghi lùi hoặc làm sống lại dòng cũ. Những bảo đảm đó phải được kiểm chứng trong phạm vi nguồn, engine và retention thực tế.