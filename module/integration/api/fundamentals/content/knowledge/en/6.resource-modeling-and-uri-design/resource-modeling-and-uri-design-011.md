# Phân biệt xóa vật lý, xóa logic, lưu trữ và thời hạn tồn tại

Trong một API quản lý tài nguyên, “xóa” không nhất thiết có nghĩa là dữ liệu biến mất ngay khỏi mọi nơi. Một hồ sơ có thể bị **ẩn khỏi màn hình làm việc**, được **chuyển vào kho lưu trữ**, **hết hạn sử dụng** hoặc bị **loại bỏ vật lý** theo một quy trình riêng. Nếu không mô tả rõ các khả năng này, consumer có thể hiểu nhầm một phản hồi `204 No Content` là “mọi bản sao đều đã bị tiêu hủy”, hoặc hiểu `404 Not Found` là “đối tượng chưa từng tồn tại”.

Bài học thuộc chương **Mô hình tài nguyên và thiết kế URI**, trong module **INTEGRATION_API_FUNDAMENTALS**. Trọng tâm là biến vòng đời tài nguyên thành **hợp đồng API có thể dự đoán và kiểm thử**, từ URI, HTTP method và response cho đến bảo mật, tính nhất quán, thời gian lưu giữ, khả năng phục hồi, hiệu năng và tương thích giữa hệ thống.

Ví dụ xuyên suốt: hệ thống bán hàng tạo **hồ sơ đối soát đơn hàng** trên dịch vụ tài liệu:

```text
GET https://api.docs.example/v1/reconciliation-documents/doc_7824
```

Tài nguyên `doc_7824` có thể đang sử dụng, được lưu trữ để tra cứu, bị đánh dấu đã xóa hoặc được dọn bỏ theo chính sách. URL và giá trị trong bài là **minh họa**, không phải API đang tồn tại; các mốc lưu giữ cũng chỉ là ví dụ thiết kế, không phải quy định pháp lý chung.

## 1. Bốn khái niệm không thể dùng thay thế cho nhau

| Khái niệm | Điều xảy ra về mặt nghiệp vụ | Dữ liệu vật lý có còn không? | Có thể đọc/khôi phục? | Ví dụ |
| --- | --- | --- | --- | --- |
| **Xóa vật lý** (*hard delete / physical deletion*) | Loại bỏ dữ liệu khỏi kho lưu trữ thuộc phạm vi xóa xác định. | Dữ liệu nguồn được loại bỏ; bản sao, backup, cache, log cần xử lý theo chính sách riêng. | Thường không khôi phục bằng API thông thường; có thể còn bản sao theo chính sách dự phòng. | Xóa hẳn tài liệu đã hết hạn giữ và không còn nghĩa vụ bảo toàn. |
| **Xóa logic** (*soft delete / logical deletion*) | Ghi trạng thái hoặc dấu thời gian “đã xóa”; ngăn sử dụng tài nguyên như đang hoạt động. | **Có**, bản ghi thường vẫn tồn tại. | Có thể khôi phục **nếu hợp đồng cho phép** và chưa bị purge. | Người dùng đưa hồ sơ vào “Thùng rác”. |
| **Lưu trữ** (*archive*) | Chuyển tài nguyên sang trạng thái hoặc tầng dữ liệu dành cho tham chiếu/lịch sử, thường hạn chế chỉnh sửa. | **Có**, có thể ở kho/tầng lưu trữ khác. | Thường còn đọc được theo quyền; khôi phục về hoạt động tùy nghiệp vụ. | Hồ sơ đối soát đã hoàn tất được giữ để tra cứu. |
| **Thời hạn tồn tại** (*TTL / expiration*) | Một **quy tắc thời gian** xác định khi nào tài nguyên hết hiệu lực hoặc đến hạn thực hiện chuyển trạng thái. | **Không suy ra được** chỉ từ TTL. | Tùy hành vi sau khi hết hạn: chặn đọc, archive, soft delete, purge... | Giỏ hàng hết hạn sau 30 phút không hoạt động. |

Hai điểm quan trọng:

1. **TTL không phải một kiểu xóa.** Nó là điều kiện thời gian có thể **kích hoạt** xóa logic, xóa vật lý, lưu trữ hoặc chỉ làm tài nguyên không còn hợp lệ.
2. **Lưu trữ không đồng nghĩa xóa logic.** Tài nguyên lưu trữ thường có giá trị lịch sử và quyền tra cứu riêng; tài nguyên đã xóa logic thường được coi là không còn hiện diện trong các luồng làm việc bình thường.

Cách triển khai có thể dùng cột `deletedAt`, `status`, chuyển bảng, chuyển object storage hoặc đánh dấu tombstone. **Chi tiết lưu trữ nội bộ không quyết định ý nghĩa HTTP một cách tự động.** Provider phải công bố những gì consumer quan sát được.

## 2. Phân biệt trạng thái nghiệp vụ, khả năng truy cập và nơi lưu dữ liệu

Một tài nguyên tồn tại trên **nhiều góc nhìn**:

- **Trạng thái nghiệp vụ:** đang hoạt động, đã hoàn tất, lưu trữ, đã xóa, hết hạn...
- **Khả năng truy cập qua API:** có được đọc, sửa, tìm trong danh sách, khôi phục hay không?
- **Sự tồn tại vật lý:** bản ghi còn trong database, object storage, index, bản sao hay backup?
- **Quy tắc giữ dữ liệu:** phải giữ đến khi nào, được purge khi nào, có yêu cầu bảo toàn (*legal hold*) hay không?

Ví dụ cùng một hồ sơ đã xóa logic có thể:

```text
Trạng thái nghiệp vụ:       deleted
GET thông thường:          404 Not Found (theo hợp đồng ví dụ)
GET qua API quản trị:       200 OK + deletedAt (nếu có quyền)
Database nguồn:            vẫn còn bản ghi
Search index công khai:    đã loại khỏi kết quả
Backup:                   giữ theo chu kỳ lưu backup riêng
```

Như vậy, **“không tìm thấy qua API” không chứng minh dữ liệu đã bị xóa vật lý**. Ngược lại, dữ liệu còn trong kho lưu trữ không có nghĩa consumer vẫn được phép sử dụng nó cho nghiệp vụ hiện tại.

## 3. Mô hình vòng đời trước khi thiết kế URI

Trước khi quyết định endpoint, hãy cùng chủ nghiệp vụ xác định **trạng thái** và **chuyển trạng thái hợp lệ**. Ví dụ:

```mermaid
stateDiagram-v2
    [*] --> Active: Tạo hồ sơ
    Active --> Archived: Kết thúc đối soát / archive
    Archived --> Active: Mở lại (nếu được phép)
    Active --> SoftDeleted: DELETE (xóa logic)
    Archived --> SoftDeleted: DELETE (xóa logic)
    SoftDeleted --> Active: Restore trạng thái gốc active
    SoftDeleted --> Archived: Restore trạng thái gốc archived
    SoftDeleted --> Purged: Hết thời hạn giữ và được phép purge
    Purged --> [*]
```

Sơ đồ là **một lựa chọn thiết kế**, không phải vòng đời bắt buộc của tất cả API. Một hệ thống khác có thể chỉ hỗ trợ `Active → Purged`, hoặc không cho phép đưa hồ sơ đã lưu trữ về hoạt động.

**TTL không được vẽ như một trạng thái nối tiếp cố định** vì nó có thể áp dụng lên bất kỳ trạng thái phù hợp nào. Một sự kiện “đến `expiresAt`” có thể khiến service chuyển tài nguyên sang `SoftDeleted`, `Archived`, `Expired` hoặc xử lý purge. Hợp đồng phải chọn và nói rõ hành vi.

### 3.1. Đặt quy tắc cho từng chuyển trạng thái

| Chuyển trạng thái | Điều kiện tiền đề | Tác động quan sát được | Không được giả định |
| --- | --- | --- | --- |
| `Active → Archived` | Hồ sơ đã hoàn tất, caller đủ quyền | Không còn xuất hiện trong danh sách làm việc; vẫn đọc được qua chế độ archive nếu cho phép | Không phải dữ liệu đã bị xóa |
| `Active/Archived → SoftDeleted` | Có quyền xóa, không bị quy tắc nghiệp vụ chặn | Khỏi danh sách mặc định; không cho thao tác nghiệp vụ thông thường | Không phải bản ghi đã biến mất khỏi database |
| `SoftDeleted → Active/Archived` | Chưa purge, đủ quyền khôi phục, không vi phạm ràng buộc | Cùng ID có thể hoạt động lại theo trạng thái đã được xác định | Không mặc nhiên luôn khôi phục về `Active` |
| `SoftDeleted → Purged` | Đã qua mốc cho phép purge, không có yêu cầu giữ | Dữ liệu nguồn bị loại khỏi phạm vi purge; khả năng phục hồi bị giới hạn | Không đồng nghĩa mọi backup/log ngay lập tức biến mất |

Nếu tài nguyên có liên hệ với tài nguyên khác — ví dụ một hồ sơ chứa file chứng từ hoặc có event đã phát sang ERP — cần ghi rõ **quan hệ nào bị ảnh hưởng**. Xóa hồ sơ cha **không tự buộc** xóa mọi tài nguyên con nếu hợp đồng không quy định chính sách cascade.

## 4. Xóa vật lý: loại bỏ dữ liệu là một quy trình có phạm vi

### 4.1. Xóa vật lý thực chất xóa những gì?

**Xóa vật lý** là thao tác loại bỏ dữ liệu khỏi nơi lưu trữ cụ thể, chẳng hạn xóa row trong bảng hoặc xóa object. Tuy vậy một hồ sơ có thể còn dấu vết ở:

- Bản sao dữ liệu theo cơ chế replication.
- Search index hoặc cache/CDN.
- Bản sao lưu dự phòng và snapshot.
- Message queue, event log, data warehouse hoặc hệ thống tích hợp khác.
- Log và trace từng ghi dữ liệu nhạy cảm.
- Bản lưu đặc biệt được giữ theo nghĩa vụ tuân thủ hoặc chính sách vận hành.

Do đó, câu “đã xóa vĩnh viễn” phải được định nghĩa **theo phạm vi hệ thống, các bản sao liên quan và thời hạn hoàn tất**. Không nên trả `204` rồi quảng bá “xóa sạch mọi nơi ngay lập tức” nếu việc dọn backup hoặc hệ thống downstream còn chạy theo chu kỳ.

### 4.2. Khi nào chọn xóa vật lý?

Thích hợp khi dữ liệu không còn cần thiết, đã hết giới hạn lưu giữ được phép, hoặc chính sách xóa yêu cầu loại bỏ khỏi kho nguồn. Trong hệ thống có nghĩa vụ bảo toàn, purge có thể **bị chặn** bởi trạng thái *legal hold* hoặc quy định giữ dữ liệu; áp dụng chính sách hiện hành của tổ chức và pháp luật liên quan thay vì đặt TTL tùy ý.

Nếu purge là tác vụ tốn thời gian, nên thực hiện bằng **công việc nền có trạng thái** thay vì giữ một HTTP connection trong nhiều phút. Khi bảo mật nhạy cảm, có thể không cung cấp API purge công khai; hệ thống quản trị nội bộ hoặc tác vụ vòng đời được kiểm soát sẽ thực hiện.

### 4.3. Tác động của xóa không thể đảo ngược

Một thao tác đã loại bỏ dữ liệu nguồn mà không có bản sao khôi phục hợp lệ sẽ không thể “restore” chỉ bằng đổi `deletedAt` về `null`. Đây là khác biệt thiết yếu giữa **restore sau soft delete** và **phục hồi từ backup**. Phục hồi từ backup còn có thể làm ảnh hưởng nhiều bản ghi khác, làm quay lại dữ liệu cũ và cần quy trình kiểm soát riêng.

## 5. Xóa logic: ẩn tài nguyên nhưng giữ dữ liệu

### 5.1. Cách triển khai và hành vi người dùng nhìn thấy

Một cách triển khai phổ biến:

```json
{
  "id": "doc_7824",
  "status": "deleted",
  "deletedAt": "2026-11-27T09:00:00Z",
  "deletedBy": "user_291",
  "previousStatus": "archived"
}
```

Đây là **representation quản trị minh họa**, không phải schema bắt buộc của API công khai. `deletedAt` cho biết thời điểm đánh dấu xóa; `deletedBy` là thông tin cần kiểm soát quyền truy cập; `previousStatus` giúp khôi phục về trạng thái có ý nghĩa.

Từ phía consumer, hợp đồng cần quy định:

- Sau khi xóa, `GET /v1/reconciliation-documents/doc_7824` trả gì?
- Tài nguyên có xuất hiện trong `GET /v1/reconciliation-documents` không?
- Caller nào có thể xem hoặc khôi phục tài nguyên đã xóa?
- Thời hạn khôi phục là bao lâu và việc khôi phục đưa tài nguyên về trạng thái nào?
- Có được tạo một tài nguyên mới trùng mã nghiệp vụ đã xóa logic không?
- Khi nhiều request `DELETE`/`restore` đồng thời, ai thắng và làm sao nhận biết xung đột?

Nếu soft delete để hỗ trợ “thùng rác”, danh sách mặc định thường **loại bản ghi đã xóa**. Cách truy cập dành cho quản trị có thể sử dụng một endpoint được phân quyền riêng hoặc bộ lọc như `?lifecycleStatus=deleted`. Không vì cần khôi phục mà mở quyền xem thông tin đã xóa cho mọi caller.

### 5.2. Định danh vẫn cần ổn định

URI `/v1/reconciliation-documents/doc_7824` nên tiếp tục gắn với cùng định danh logic xuyên suốt các bước xóa và khôi phục. Nếu xóa logic rồi tái sử dụng `doc_7824` cho hồ sơ khác, những link/bookmark, log và sự kiện cũ có thể trỏ nhầm đối tượng. **Không tái sử dụng ID khi chưa có quy tắc an toàn được công bố**.

Một mã nghiệp vụ như `externalOrderId` có thể có chính sách khác với ID tài nguyên nội bộ. Việc hồ sơ đã xóa logic có tiếp tục chiếm ràng buộc uniqueness hay không phải được quy định: cho tạo lại ngay có thể gây nhầm lẫn khi đối soát, trong khi giữ uniqueness mãi có thể cản trở quy trình hợp lệ.

### 5.3. Xóa logic không giải quyết mọi yêu cầu xóa dữ liệu

Nếu mục tiêu của người dùng là **loại bỏ dữ liệu nhạy cảm**, chỉ đổi `status = deleted` nhưng vẫn giữ dữ liệu trong database có thể không đáp ứng mục tiêu. Cần xác định chính sách lưu giữ, loại bỏ thông tin định danh, thời hạn purge và hệ thống bản sao liên quan. Không đánh đồng “không hiển thị trên UI” với “không còn được lưu trữ”.

## 6. Lưu trữ (archive): giữ tài nguyên để tham chiếu lịch sử

Archive là một **trạng thái nghiệp vụ hoặc lớp lưu trữ** thường dành cho tài nguyên không còn tham gia luồng xử lý hằng ngày nhưng vẫn có giá trị tra cứu.

Ví dụ hồ sơ đối soát đã chốt:

```json
{
  "id": "doc_7824",
  "lifecycleStatus": "archived",
  "archivedAt": "2026-11-27T08:30:00Z",
  "readOnly": true,
  "retentionUntil": "2027-11-27T08:30:00Z"
}
```

**Mốc `retentionUntil` chỉ là ví dụ**. Với mỗi loại dữ liệu, thời gian lưu giữ phải được xác định bởi chính sách/nhu cầu tương ứng.

### 6.1. Archive không phải soft delete

| Tiêu chí | Archived | Soft-deleted |
| --- | --- | --- |
| Ý định | Giữ tài liệu lịch sử để tra cứu | Rút tài liệu khỏi luồng sử dụng và có thể cho khôi phục |
| Tìm kiếm mặc định | Thường không nằm trong danh sách hoạt động; có thể có chế độ tìm archive | Thường bị ẩn khỏi mọi danh sách thông thường |
| Khả năng đọc | Có thể cho đọc với quyền phù hợp | Thường chặn đọc công khai; quản trị có thể đọc |
| Quyền sửa | Thường chỉ đọc, hoặc cần “mở lại” | Thường không cho sửa cho đến khi restore |
| Thời hạn giữ | Có thể dài hạn, phụ thuộc loại hồ sơ | Thường có khoảng cho phép khôi phục rồi đến purge |
| Tác động tới lưu trữ vật lý | Có thể chuyển sang tầng rẻ hơn/chậm hơn | Có thể chỉ đánh dấu trên cùng cơ sở dữ liệu |

Tài nguyên archive **không nhất thiết phải chuyển sang ổ đĩa khác**. Có hệ thống chỉ đổi trạng thái và filter; có hệ thống chuyển sang object storage hoặc dữ liệu cold tier. Vì vậy, hợp đồng không nên hứa độ trễ giống tài nguyên active nếu việc lấy dữ liệu archive có thể cần phục hồi từ tầng lưu trữ chậm.

### 6.2. Thiết kế khả năng truy cập archive

Cần chỉ rõ một trong những lựa chọn:

- `GET /v1/reconciliation-documents/{id}` trả `200` cả khi active và archived, body có `lifecycleStatus`; khi archived thì chỉ đọc.
- Endpoint bình thường chỉ đọc active; có API archive riêng hoặc chế độ lọc được phân quyền.
- Truy xuất từ cold storage mất thời gian: trả `202 Accepted` kèm tài nguyên job để consumer theo dõi thay vì giữ kết nối cho tới khi phục hồi xong.

Không có lựa chọn nào đúng cho tất cả hệ thống. Quan trọng là **consumer biết trước hành vi**, quyền truy cập và giới hạn thời gian. Mỗi lần thay đổi hành vi đọc một URI cần đánh giá tương thích.

## 7. Thời hạn tồn tại: hết hiệu lực khác với bị xóa

### 7.1. TTL và thời điểm hết hạn

**TTL** (*time to live*) thường là khoảng thời gian tính từ một mốc xác định; **`expiresAt`** là thời điểm tuyệt đối tài nguyên hết hiệu lực. Ví dụ:

```json
{
  "id": "draft_1042",
  "createdAt": "2026-11-27T09:00:00Z",
  "expiresAt": "2026-11-27T09:30:00Z",
  "lifecycleStatus": "active"
}
```

Nếu chính sách là “hết hạn 30 phút sau khi tạo”, `expiresAt` được tính từ `createdAt`. Nếu chính sách là “30 phút sau lần sử dụng cuối”, mỗi lần gia hạn có thể thay đổi `expiresAt`. Hợp đồng phải ghi rõ **mốc bắt đầu**, thao tác có được gia hạn hay không, timezone/độ chính xác và điều gì xảy ra ngay tại ranh giới hết hạn.

**Đến `expiresAt` không có nghĩa database đã purge tại đúng mili-giây đó.** Có thể tồn tại hai cơ chế:

1. **Kiểm tra hiệu lực khi truy cập:** API từ chối sử dụng tài nguyên ngay khi đã hết hạn theo đồng hồ server.
2. **Dọn vật lý nền:** scheduler/worker purge bản ghi sau đó, có độ trễ quét và retry theo vận hành.

Nếu chỉ dựa vào cleanup theo lịch mà không kiểm tra hiệu lực, tài nguyên có thể vẫn dùng được sau hết hạn một khoảng không mong muốn. Nếu nghiệp vụ yêu cầu “không còn sử dụng được đúng thời điểm”, phải có quy tắc thực thi ở luồng request.

### 7.2. TTL không đồng nghĩa retention

| Khái niệm thời gian | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| `expiresAt` | Tài nguyên **còn hiệu lực sử dụng** đến khi nào? | Link tải một lần hết hạn sau 15 phút. |
| `deletedAt` | Khi nào tài nguyên bị **đánh dấu đã xóa**? | Người dùng xóa hồ sơ vào 09:00. |
| `archivedAt` | Khi nào tài nguyên chuyển vào **lưu trữ lịch sử**? | Đối soát hoàn tất lúc 08:30. |
| `retentionUntil` | Trước mốc nào dữ liệu **không được purge** theo chính sách? | Hồ sơ phải được giữ đến mốc đã thỏa thuận. |
| `purgeAfter` | Từ khi nào dữ liệu **đủ điều kiện để dọn**, nếu không có điều kiện chặn? | 30 ngày sau `deletedAt`. |
| `purgedAt` | Khi nào quy trình purge xác nhận **đã hoàn tất trong phạm vi công bố**? | Đánh dấu sau khi dọn nguồn và các thành phần có trách nhiệm. |

`retentionUntil` và `purgeAfter` là **metadata nghiệp vụ/vận hành tùy thiết kế**, không phải HTTP header chuẩn. Nếu vừa có TTL ngắn vừa có thời gian giữ dài, tài nguyên có thể **không còn sử dụng được nhưng vẫn phải giữ bản ghi**. Nếu có *legal hold*, dữ liệu có thể chưa được phép purge dù đã qua `purgeAfter`.

**Đừng nhầm TTL của tài nguyên với TTL của cache.** `Cache-Control: max-age=60` nói về độ tươi của representation ở cache HTTP, không quy định tài nguyên bị xóa sau 60 giây. TTL của DNS, access token và vòng đời bản ghi cũng là những cơ chế riêng, không thể suy ra lẫn nhau.

### 7.3. Chính sách thời gian cần có giới hạn thực thi

Một hợp đồng dễ vận hành có thể nói:

> “Bản nháp hết hiệu lực tại `expiresAt` và không thể được chuyển thành đơn hàng sau thời điểm đó. Tác vụ dọn dữ liệu chạy định kỳ; việc loại bỏ vật lý được thực hiện trong khoảng thời gian vận hành đã thỏa thuận, trừ dữ liệu phải giữ theo chính sách.”

Câu này **tách hiệu lực nghiệp vụ khỏi thời gian thực hiện cleanup**. Nếu đưa ra một cam kết về thời gian purge, phải có chỉ số đo, giám sát backlog, cảnh báo và phương án khi worker dọn dữ liệu bị lỗi.

## 8. Thiết kế URI và HTTP cho các hành vi vòng đời

### 8.1. Xóa một tài nguyên với `DELETE`

Ví dụ thiết kế: endpoint `DELETE` chỉ thực hiện **xóa logic**, không purge.

```http
DELETE /v1/reconciliation-documents/doc_7824 HTTP/1.1
Host: api.docs.example
Authorization: Bearer <access-token>
If-Match: "doc-7824-v7"
```

Nếu xóa logic thành công ngay và không cần body:

```http
HTTP/1.1 204 No Content
ETag: "doc-7824-v8"
```

`204 No Content` không có response body; nó chỉ nói yêu cầu đã được xử lý thành công với cách biểu diễn response tương ứng. **Việc đã làm là soft delete hay hard delete phải được công bố trong hợp đồng**, không thể suy ra từ method `DELETE` hay status `204`.

Một thiết kế khác có thể trả `200 OK` kèm representation kết quả. Nếu xóa là công việc bất đồng bộ, `202 Accepted` thường phù hợp **khi yêu cầu đã được tiếp nhận nhưng thao tác chưa hoàn tất**.

### 8.2. Archive và restore: biểu diễn bằng trạng thái hay thao tác?

Có hai hướng API hợp lý, cần chọn nhất quán:

| Cách thiết kế | Ví dụ | Điều cần chú ý |
| --- | --- | --- |
| **Cập nhật trạng thái tài nguyên** | `PATCH /v1/reconciliation-documents/doc_7824` với `{"lifecycleStatus":"archived"}` | Phải quy định những trạng thái client được phép yêu cầu, validation, quyền và concurrency. |
| **Tài nguyên thao tác/command** | `POST /v1/reconciliation-documents/doc_7824/archive` hoặc `POST .../restore` | Thích hợp nếu chuyển trạng thái có quy tắc, side effect hoặc luồng phê duyệt; cần mô tả retry/idempotency. |

Không có quy tắc REST bắt buộc rằng archive phải là `POST` hay `PATCH`. Điều quan trọng là **tài nguyên và chuyển trạng thái có ngữ nghĩa nhất quán**, không đẩy chi tiết cột database vào URI như `/setDeletedFlagTrue`.

Ví dụ dùng JSON Merge Patch (đã được API công bố hỗ trợ):

```http
PATCH /v1/reconciliation-documents/doc_7824 HTTP/1.1
Host: api.docs.example
Content-Type: application/merge-patch+json
If-Match: "doc-7824-v7"

{"lifecycleStatus":"archived"}
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-7824-v8"

{
  "id": "doc_7824",
  "lifecycleStatus": "archived",
  "archivedAt": "2026-11-27T09:00:00Z",
  "readOnly": true
}
```

Với khôi phục một tài nguyên đã xóa logic, ví dụ có thể chọn:

```http
POST /v1/reconciliation-documents/doc_7824/restore HTTP/1.1
Host: api.docs.example
Authorization: Bearer <access-token>
```

Nếu API hỗ trợ, kết quả có thể trả `200 OK` và trạng thái sau khôi phục; **phải nêu rõ khôi phục về `active`, `archived` hay trạng thái lưu trước khi xóa**. Nếu đã purge thì thao tác này không còn khả thi bằng API khôi phục logic.

### 8.3. URI của tài nguyên nên ổn định

Chuyển từ `active` sang `archived` không bắt buộc đổi `/v1/reconciliation-documents/doc_7824` thành một URI khác. Giữ URI ổn định và trả trạng thái trong representation giúp client, bookmark và hệ thống đối soát tiếp tục tham chiếu cùng đối tượng.

Nếu thiết kế một “kho archive” với URI khác, cần công bố **quan hệ giữa URI cũ và mới**, redirect/link và quy tắc quyền. Hai URL khác nhau **không tự chứng minh** chúng có cùng identity. Đừng để client phải lưu địa chỉ IP hoặc đường dẫn vật lý tới cold storage như định danh của hồ sơ.

### 8.4. Hành vi đọc tài nguyên đã xóa

| Trạng thái tài nguyên | `GET /v1/reconciliation-documents/{id}` có thể trả | Điều cần tài liệu hóa |
| --- | --- | --- |
| Active | `200 OK` với representation | Trường dữ liệu, ETag, quyền, cache |
| Archived | `200 OK` với `lifecycleStatus=archived` hoặc truy cập qua endpoint archive riêng | Có đọc được không, có cho sửa không, độ trễ lấy dữ liệu |
| Soft-deleted | `404 Not Found` **hoặc** `410 Gone` theo chính sách | Có lộ sự tồn tại của tài nguyên không; cách restore dành cho caller có quyền |
| Purged | Thường `404`; đôi khi `410` nếu còn tombstone và muốn công bố | Có giữ tombstone không; khi nào bỏ, ID có được tái sử dụng không |
| Chưa từng tồn tại | Thường `404 Not Found` | Không buộc client phân biệt với dữ liệu đã xóa nếu chính sách không cho phép |

`410 Gone` phù hợp khi server **biết tài nguyên không còn sẵn có và tình trạng ấy được coi là lâu dài**; không phải mọi soft delete đều nên trả `410`, nhất là khi có thể restore. `404` không nói tài nguyên chưa từng tồn tại, và server có thể cố ý tránh tiết lộ sự tồn tại của tài nguyên mà caller không được phép thấy.

### 8.5. Idempotency và xung đột trạng thái

Theo ngữ nghĩa HTTP, `DELETE` là **idempotent xét tác động dự kiến lên trạng thái server**. Một lần xóa đầu có thể trả `204`, lần sau trả `404` hoặc `410` mà vẫn idempotent: response không bắt buộc giống nhau. Điều này khác với yêu cầu “retry thành công luôn trả 204”.

Với `POST .../restore` hoặc `POST .../archive`, cần tự quy định khi gọi lặp có tạo thêm side effect hay không, trả lỗi gì nếu trạng thái đích đã được áp dụng, và có sử dụng `Idempotency-Key` hay không. Đừng mặc định `POST` an toàn khi gửi lặp.

Để tránh ghi đè trạng thái vừa được thay đổi, API có thể dùng `ETag` và `If-Match`; một precondition không còn đúng có thể trả `412 Precondition Failed`. Khi chuyển trạng thái trái quy tắc nghiệp vụ — ví dụ archive tài liệu đang bị khóa để kiểm toán — `409 Conflict` có thể được chọn kèm mã lỗi rõ nghĩa. Nếu API yêu cầu precondition mà client không gửi, `428 Precondition Required` có thể phù hợp.

## 9. Xóa bất đồng bộ và thông tin kết quả

Purge có thể là quy trình gồm nhiều bước: cập nhật nguồn, xóa index, xử lý bản sao, phát event và chờ các hệ thống downstream xác nhận. Đừng giữ request mở quá lâu hoặc tuyên bố đã dọn xong khi mới đưa job vào hàng đợi.

```mermaid
sequenceDiagram
    participant C as API Consumer / Admin
    participant A as API quản trị
    participant Q as Purge Queue
    participant W as Worker
    participant S as Các kho dữ liệu được quản lý
    C->>A: POST /v1/document-purge-jobs (doc_7824)
    A->>A: Xác thực, phân quyền, kiểm tra retention/hold
    A->>Q: Ghi yêu cầu purge bền vững
    A-->>C: 202 Accepted + Location của job
    W->>Q: Nhận job
    W->>S: Purge theo phạm vi đã định
    S-->>W: Kết quả
    W->>A: Cập nhật trạng thái completed / failed
    C->>A: GET /v1/document-purge-jobs/job_63
    A-->>C: 200 OK + trạng thái job
```

Một API quản trị minh họa:

```http
POST /v1/document-purge-jobs HTTP/1.1
Host: api.docs.example
Authorization: Bearer <admin-token>
Content-Type: application/json
Idempotency-Key: purge-doc_7824-2026

{"documentId":"doc_7824","reason":"retention-complete"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/document-purge-jobs/job_63
Content-Type: application/json

{
  "jobId": "job_63",
  "status": "queued",
  "documentId": "doc_7824"
}
```

`202` có nghĩa yêu cầu đã được **tiếp nhận để xử lý**, không phải purge đã thành công. Endpoint theo dõi cần mô tả các trạng thái `queued`, `running`, `completed`, `failed`, xử lý lỗi một phần, khả năng retry và điều gì được tính là hoàn tất.

Không nên cung cấp chức năng này cho mọi người dùng. Đặc quyền purge cần tách khỏi quyền xóa logic thông thường; những yêu cầu liên quan retention hoặc legal hold phải được kiểm tra **trước khi thực hiện**.

## 10. Tính nhất quán, hệ thống tích hợp và dữ liệu sao chép

### 10.1. Một thay đổi vòng đời có thể phải lan sang nơi khác

```mermaid
flowchart TD
    A["API tài liệu<br/>active / archived / deleted"]
    DB["Database nguồn"]
    IDX["Search index"]
    E["Event / Outbox"]
    ERP["ERP / hệ thống tiêu thụ"]
    CACHE["Cache / CDN"]
    BACKUP["Backup / snapshot"]
    A --> DB
    A --> E
    E --> IDX
    E --> ERP
    A --> CACHE
    DB -. "Chu kỳ backup riêng" .-> BACKUP
```

Khi tài liệu bị xóa logic, danh sách ở database có thể đã ẩn nhưng search index vẫn trả kết quả cũ trong vài giây. Khi archive, ERP có thể cần đổi trạng thái theo event. Khi purge, một bản sao trong backup có thể vẫn tồn tại tới ngày hết hạn chính sách lưu backup. Đó là **tính nhất quán xuyên hệ thống**, không chỉ là câu lệnh `DELETE` thành công.

Một hợp đồng tích hợp nên trả lời:

- **Nguồn sự thật** cho trạng thái vòng đời là hệ thống nào?
- Các consumer nhận thay đổi bằng request–response, polling hay sự kiện như `document.archived`, `document.deleted`, `document.purged`?
- Event có chứa ID, thời điểm, version và thông tin cần thiết để xử lý không?
- Nếu event đến muộn, trùng hoặc sai thứ tự, consumer phân biệt trạng thái nào mới hơn?
- Khi đồng bộ hỏng, có cơ chế tra cứu/đối soát để phục hồi không?

Ví dụ event:

```json
{
  "eventId": "evt_4501",
  "type": "document.deleted",
  "occurredAt": "2026-11-27T09:05:00Z",
  "documentId": "doc_7824",
  "lifecycleVersion": 8,
  "deletionMode": "logical"
}
```

Event này chỉ minh họa; **`document.deleted` cần nói rõ xóa logic hay xóa vật lý**. Nếu consumer suy ra “đã purge” từ chữ `deleted` chung chung, một hệ thống có thể hủy dữ liệu còn cần cho quy trình khôi phục.

Với hệ thống bất đồng bộ, có thể dùng transactional outbox hoặc cơ chế tương đương để hạn chế tình trạng database đã cập nhật nhưng event không được phát. Consumer vẫn nên chống xử lý trùng và kiểm tra version; **không mặc định giao nhận exactly-once** chỉ vì có broker.

### 10.2. Cache và tìm kiếm

Không chỉ xóa bản ghi trong database: cần quyết định **bao lâu kết quả tìm kiếm và cache sẽ ngừng chứa tài nguyên không còn hiển thị**. `Cache-Control` điều khiển lưu cache HTTP nhưng không đồng nghĩa thời hạn purge nghiệp vụ; có thể cần invalidation/eviction theo sự kiện và kiểm tra quyền khi trả dữ liệu.

Khi tài nguyên đã bị xóa logic nhưng vẫn hiện trong search index, cần chặn truy cập ở endpoint chính để tránh lộ dữ liệu. Chỉ dùng “không hiện trong danh sách” để bảo vệ tài nguyên đã xóa là không đủ.

### 10.3. Quan hệ cha–con và lưu dữ liệu có kiểm soát

Nếu hồ sơ `doc_7824` chứa file đính kèm, API cần quy tắc:

| Quan hệ | Câu hỏi phải trả lời |
| --- | --- |
| Xóa logic hồ sơ cha | File đính kèm còn truy cập được qua URI trực tiếp hay phải bị ẩn? |
| Archive hồ sơ cha | File có chuyển sang read-only/cold storage cùng thời điểm không? |
| Khôi phục hồ sơ cha | File và quyền truy cập có cần phục hồi đồng bộ không? |
| Purge hồ sơ cha | Có purge file, index, phiên bản cũ và bản sao theo phạm vi quy định không? |
| Hồ sơ được tham chiếu từ ERP | ERP giữ ID, tombstone hoặc trạng thái nào sau khi xóa? |

“Cascade delete” không nên là giả định ngầm. Nếu cần giữ chứng từ liên quan theo chính sách, có thể không được xóa con ngay cả khi cha bị xóa logic.

## 11. Bảo mật, lưu giữ và quyền kiểm soát

### 11.1. Phân quyền theo thao tác và trạng thái

Quyền `document:delete` không tự đồng nghĩa với `document:purge` hoặc `document:restore`. Một ma trận ví dụ:

| Vai trò | Đọc active | Đọc archived | Soft delete | Restore | Purge |
| --- | --- | --- | --- | --- | --- |
| Nhân viên nghiệp vụ | Theo phạm vi | Nếu được cấp | Theo quyền và quy trình | Theo quyền | Không |
| Kiểm toán viên | Theo phân quyền | Thường cần quyền đọc | Không mặc định | Không mặc định | Không |
| Quản trị dữ liệu | Theo phạm vi | Theo phạm vi | Theo chính sách | Theo chính sách | Chỉ khi đủ điều kiện và được phê duyệt |

Bảng là minh họa. Server phải kiểm tra **danh tính, tenant, phạm vi tài nguyên và trạng thái** với từng request; không tin một header `X-Role: admin` do client tự điền. Đối với tài nguyên soft-deleted, trả `403` hoặc `404` theo chính sách chống lộ sự tồn tại; không có quy tắc chung phải tiết lộ tombstone.

### 11.2. Giữ dữ liệu và yêu cầu xóa có thể xung đột

Một hồ sơ có thể được người dùng yêu cầu xóa nhưng vẫn phải giữ tạm thời vì nghĩa vụ bảo toàn, tranh chấp hoặc chính sách an toàn. Ngược lại, một bản ghi đã hết hạn nghiệp vụ vẫn có thể chứa dữ liệu cá nhân phải xử lý theo yêu cầu bảo vệ dữ liệu. Cần tham vấn chính sách thực tế và bộ phận chịu trách nhiệm, **không tự suy ra rằng soft delete hoặc archive là đủ để đáp ứng nghĩa vụ xóa**.

Theo dõi quy trình xóa ở mức cần thiết để xác minh, nhưng log/audit cũng phải tránh ghi lại bản sao nhạy cảm không cần thiết. Nếu audit record phải được giữ, cần phân tách nó khỏi payload có thể cần xóa.

### 11.3. Bảo vệ quyền khôi phục

Restore không đơn thuần là “undo”. Phải xem:

- Tài nguyên còn trong thời hạn được phép khôi phục không?
- Người gọi có quyền đối với tenant và trạng thái hiện tại không?
- Dữ liệu gắn kết còn đầy đủ hay đã được purge một phần?
- Có đối tượng mới nào chiếm mã nghiệp vụ cũ và gây xung đột không?
- Restore có phát event, cập nhật search index và quyền truy cập liên quan không?

Nếu không đảm bảo các điều kiện, trả lỗi có mã nghiệp vụ rõ ràng thay vì khôi phục âm thầm một tài nguyên thiếu dữ liệu.

## 12. Ma trận lỗi và phản hồi API

| Tình huống | Một lựa chọn HTTP | Ý nghĩa cần công bố |
| --- | --- | --- |
| Soft delete hoàn tất ngay, không trả body | `204 No Content` | Xóa **logic** đã thành công trong phạm vi giao dịch được cam kết. |
| Chấp nhận yêu cầu purge để xử lý nền | `202 Accepted` | Đã nhận job, **chưa xác nhận** loại bỏ vật lý hoàn tất. |
| Đọc tài nguyên active hoặc archived được phép | `200 OK` | Representation có trạng thái vòng đời rõ. |
| Tài nguyên không hiển thị theo quyền/không có | `404 Not Found` | Không nhất thiết nghĩa là chưa từng tồn tại. |
| Tài nguyên được xác định đã không còn sẵn có lâu dài | `410 Gone` | Chỉ dùng khi ý nghĩa này phù hợp và không lộ thông tin cấm. |
| Caller không có quyền thao tác | `403 Forbidden` | Không thực hiện thay đổi; có thể áp chính sách che giấu. |
| Chuyển trạng thái trái quy tắc nghiệp vụ | `409 Conflict` | Ví dụ đang legal hold hoặc ràng buộc restore không thỏa. |
| `If-Match` không còn khớp ETag | `412 Precondition Failed` | Client đang dựa trên trạng thái cũ. |
| API đòi điều kiện nhưng client không gửi | `428 Precondition Required` | Gửi lại với precondition hợp lệ. |
| Dữ liệu request không hợp lệ | `400` hoặc `422` theo hợp đồng | Lỗi schema/ngữ nghĩa, không biến đổi trạng thái ngoài mong muốn. |

Có thể dùng **Problem Details (RFC 9457)** để thống nhất nội dung lỗi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.docs.example/problems/document-retention-hold",
  "title": "Không thể xóa vật lý tài liệu",
  "status": 409,
  "detail": "Tài liệu đang bị giữ theo chính sách lưu giữ.",
  "code": "RETENTION_HOLD"
}
```

`code` là trường mở rộng do **API ví dụ** định nghĩa. Cần tránh gửi chi tiết bảo mật nội bộ hoặc thông tin nhạy cảm trong `detail`; consumer nên dựa vào **mã lỗi ổn định**, không parse chuỗi thông báo tiếng Việt để quyết định retry hay hướng xử lý.

## 13. Checklist thiết kế hợp đồng vòng đời

Trước khi công bố `DELETE`, archive, restore hay TTL, kiểm tra các câu hỏi sau:

1. **Ý nghĩa nghiệp vụ:** “Xóa” là soft delete, hard delete hay thu hồi quyền sử dụng? “Archive” còn đọc và tìm kiếm được không?
2. **Trạng thái và chuyển trạng thái:** có sơ đồ trạng thái, điều kiện, side effect, restore và trường hợp terminal không?
3. **Định danh và URI:** ID có ổn định, không tái sử dụng sai và có thể tham chiếu sau chuyển trạng thái không?
4. **HTTP:** method, status, `Location`, schema, `404`/`410`, hành vi `DELETE` gọi lặp và response khi xử lý nền được quy định chưa?
5. **Concurrency:** có dùng ETag/`If-Match` hay cơ chế kiểm soát cập nhật khác để ngăn xung đột không?
6. **Thời gian:** `expiresAt`, `deletedAt`, `retentionUntil`, `purgeAfter` có mốc tính, timezone, điều kiện và độ trễ xử lý rõ không?
7. **Phân quyền:** ai được đọc archived, xem deleted, restore hoặc purge? Có bảo vệ tenant và ngăn lộ sự tồn tại?
8. **Dữ liệu liên quan:** có chính sách file đính kèm, search index, cache, replication, backup, log và downstream không?
9. **Độ tin cậy:** thao tác nền có ID, trạng thái, retry, cảnh báo, đối soát và kiểm chứng hoàn tất không?
10. **Tương thích:** consumer cũ có phụ thuộc vào việc `GET` trả `200` cho archived, hay format của `404`, hoặc thời hạn khôi phục không?

### 13.1. Bài tập tình huống

**Tình huống 1:** Product yêu cầu “xóa đơn hàng khỏi màn hình ngay, nhưng cho khôi phục trong 14 ngày”.  
**Phân tích:** phù hợp với soft delete, ẩn khỏi truy vấn mặc định, có endpoint restore được phân quyền và mốc `purgeAfter` (nếu chính sách cho phép). Không cần xóa vật lý ngay.

**Tình huống 2:** Audit cần tra cứu hồ sơ đã chốt trong một khoảng thời gian quy định, nhưng người dùng không được sửa.  
**Phân tích:** archive/read-only là một lựa chọn; `retentionUntil` do chính sách xác định, `GET` cần phân quyền và độ trễ archive được công bố. Archive không đồng nghĩa purge.

**Tình huống 3:** Link tải tài liệu phải hết hạn sau 15 phút, nhưng tài liệu gốc vẫn tồn tại.  
**Phân tích:** TTL của **link/token truy cập** khác vòng đời của tài liệu gốc. Hết hạn link không nên làm tài liệu bị hard delete.

**Tình huống 4:** API trả `202` khi xóa hồ sơ, nhưng ứng dụng hiển thị “Đã xóa vĩnh viễn” ngay.  
**Phân tích:** đây là cam kết sai. `202` chỉ là đã tiếp nhận; phải theo dõi job và chỉ báo hoàn tất theo phạm vi được hệ thống xác nhận.

**Tình huống 5:** Client gửi `DELETE` hai lần; lần đầu `204`, lần sau `404`. Có trái idempotency không?  
**Phân tích:** không nhất thiết. Idempotency nói **tác động dự kiến** của thao tác lặp giống một lần, không bắt buộc cùng status hay body.

**Tình huống 6:** Tài liệu đã xóa logic nhưng vẫn tìm thấy khi gọi URI của file đính kèm.  
**Phân tích:** có lỗi thiết kế ranh giới truy cập. Phải kiểm tra quyền và trạng thái cha trên API file, đồng thời quy định xử lý cache/index; chỉ ẩn tài liệu khỏi danh sách không đủ.

## Ghi nhớ

**Xóa vật lý** xử lý việc loại bỏ dữ liệu khỏi các kho thuộc phạm vi xóa. **Xóa logic** giữ bản ghi nhưng đánh dấu không còn được sử dụng bình thường. **Lưu trữ** giữ tài nguyên cho nhu cầu lịch sử hoặc tham chiếu, thường có quyền đọc và quy tắc sửa riêng. **TTL/thời điểm hết hạn** là quy tắc về hiệu lực theo thời gian, có thể kích hoạt một hành động vòng đời nhưng không tự đồng nghĩa xóa hay purge.

Khi thiết kế HTTP API, hãy định nghĩa **trạng thái, URI ổn định, chuyển trạng thái, phương thức, status code, điều kiện thời gian, quyền và bằng chứng hoàn tất** trước khi triển khai. Chính sự rõ ràng đó biến vòng đời tài nguyên thành **hợp đồng tương thích, bảo mật và đáng tin cậy** giữa provider với các hệ thống tích hợp.
