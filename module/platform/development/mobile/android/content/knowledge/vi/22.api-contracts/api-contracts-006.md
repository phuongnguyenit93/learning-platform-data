# Thiết kế phân trang và thứ tự sắp xếp ổn định

Ứng dụng Android viết bằng **Kotlin và Jetpack Compose** thường hiển thị danh sách ghi chú, nhật ký hoạt động hoặc kết quả tìm kiếm dài hơn một màn hình. Ứng dụng không nên tải hàng chục nghìn bản ghi trong một yêu cầu; nó cần **phân trang** (*pagination*) để tải dần khi người dùng cuộn. Tuy nhiên, phân trang không chỉ là thêm tham số `page=2` hoặc `limit=20`. Nếu API trả về một **thứ tự không xác định**, cùng một ghi chú có thể xuất hiện ở hai trang hoặc biến mất khỏi các trang đang duyệt, nhất là khi dữ liệu được tạo/xóa trong lúc người dùng cuộn.

Bài học thuộc chương **Hợp đồng API** hướng dẫn thiết kế một API có **thứ tự tổng quát, có thể lặp lại** cho tập dữ liệu không đổi và sử dụng **cursor/keyset pagination** để giảm lỗi dịch vị trí khi tập dữ liệu thay đổi. Ví dụ theo ứng dụng ghi chú offline-first: backend cung cấp `GET /v1/notes`, tầng dữ liệu Android nhận phản hồi qua Retrofit, lưu cache bằng **Room**, màn hình Compose lấy dữ liệu qua **Paging 3**, còn **WorkManager** xử lý đồng bộ thay đổi nền theo một hợp đồng riêng.

## 1. Mục tiêu học tập và tình huống

Sau bài học, bạn có thể:

1. Giải thích vì sao `ORDER BY created_at DESC` **chưa đủ** khi nhiều bản ghi có cùng thời điểm; thêm khóa phụ ổn định để tạo một **total order**.
2. Phân tích lỗi trùng/bỏ sót của `OFFSET/LIMIT` khi dữ liệu thay đổi giữa các lần tải và lợi ích/giới hạn của cursor pagination.
3. Đặc tả request, response, `nextCursor`, `hasMore`, `limit`, bộ lọc, lỗi đầu vào và quy tắc kết thúc danh sách.
4. Viết truy vấn keyset có **điều kiện biên phù hợp với ORDER BY** và sinh cursor từ mục cuối **đã trả về**.
5. Xử lý bảo mật cursor, ranh giới xác thực, dữ liệu tạo/xóa/sửa và nhu cầu snapshot thật sự.
6. Tích hợp dữ liệu phân trang với **Retrofit, Room, Paging 3/RemoteMediator, ViewModel và Compose**, không coi cache cục bộ là bằng chứng server đã đồng bộ.
7. Xây dựng ma trận kiểm thử hợp đồng và các trường hợp nhiều người dùng cập nhật cùng lúc.

**Tình huống:** mỗi ghi chú có ID số nguyên duy nhất `id: Long`, tiêu đề `title`, thời điểm tạo `createdAtMs: Long` (mili giây kể từ Unix epoch, do server cấp) và trạng thái ghim `isPinned`. Một tài khoản có nhiều ghi chú; màn Danh sách mặc định hiển thị **mới tạo trước**. Có thể lọc `pinnedOnly=true`. ID và thời gian tạo **không đổi sau khi tạo**; đây là giả định quan trọng để xây dựng thứ tự trang ổn định. Những mã, timestamp và đường dẫn trong bài là dữ liệu học tập độc lập, không đại diện server thật.

## 2. Định nghĩa “thứ tự ổn định” trước khi chọn API

Giả sử backend dùng:

```sql
SELECT id, title, created_at_ms
FROM notes
WHERE account_id = :currentAccountId
ORDER BY created_at_ms DESC;
```

Khi hai ghi chú có `created_at_ms` giống nhau, câu truy vấn **không quy định** ghi chú nào đứng trước. Engine có thể trả các bản ghi cùng thời gian theo những thứ tự khác nhau sau thay đổi plan/index hoặc giữa hai request. Nếu ranh giới trang rơi giữa nhóm này, người dùng có thể thấy một ID ở hai trang hoặc không thấy ID nào đó.

Để có **thứ tự tổng quát** (*total order*) cho dữ liệu đang tồn tại, thêm khóa phá hòa **duy nhất, bất biến**:

```sql
ORDER BY created_at_ms DESC, id DESC
```

Vì `id` là duy nhất nên không có hai ghi chú khác nhau có cùng cặp khóa `(created_at_ms, id)`. Mỗi tập kết quả **tại một thời điểm** có thứ tự xác định. Server và ứng dụng Android phải dùng **cùng định nghĩa cặp khóa**; không được để server so sánh ID theo kiểu số còn client sắp xếp như chuỗi, khiến `"10"` đứng trước `"2"` theo cách khác.

| Khóa sắp xếp | Có thể hòa? | Ổn định theo hợp đồng? |
| --- | --- | --- |
| `createdAtMs DESC` | Có, nhiều ghi chú tạo trong cùng mili giây. | **Chưa**: thứ tự các mục hòa không xác định. |
| `createdAtMs DESC, id DESC` | Không nếu ID là duy nhất. | **Có**, với tập dữ liệu và hai khóa không đổi. |
| `title ASC` | Có, nhiều ghi chú trùng tiêu đề. | Thêm ID phá hòa, nhưng tiêu đề có thể sửa làm mục đổi vị trí. |
| `updatedAt DESC, id DESC` | Khóa phụ giải quyết hòa. | Xác định tại một thời điểm, **không bảo đảm không đổi** khi `updatedAt` liên tục thay đổi. |
| `isPinned DESC, createdAtMs DESC, id DESC` | Không nếu ID là duy nhất. | Xác định tại một thời điểm; **ghim/bỏ ghim làm mục đổi nhóm** giữa các request. |

**Hai tính chất cần phân biệt:**

- **Deterministic order:** với **cùng tập bản ghi** và cùng điều kiện lọc, API luôn trả cùng thứ tự; cần khóa phá hòa.
- **Stable traversal while data changes:** khi có thêm/xóa/sửa bản ghi trong lúc đang cuộn, người dùng không bị trùng/bỏ sót bất thường; cursor trên **khóa bất biến** giúp giảm lỗi dịch vị trí, nhưng **không phải snapshot bất biến** của cả dữ liệu.

## 3. Vì sao offset pagination dễ trùng hoặc bỏ sót?

Giả sử danh sách ban đầu đã được sắp theo khóa giảm dần, mỗi trang có 2 ghi chú:

| Vị trí ban đầu | ID | createdAtMs minh họa |
| --- | ---: | ---: |
| 1 | 105 | 5000 |
| 2 | 104 | 4000 |
| 3 | 103 | 3000 |
| 4 | 102 | 2000 |
| 5 | 101 | 1000 |

Trang đầu:

```http
GET /v1/notes?limit=2&offset=0
→ [105, 104]
```

**Ca A — thêm ghi chú 106 ở đầu trước khi lấy trang hai.** Danh sách mới là `[106,105,104,103,102,101]`. Truy vấn `OFFSET 2 LIMIT 2` trả `[104,103]`; ID `104` **bị lặp** dù trang một đã chứa nó.

**Ca B — xóa ghi chú 105 trước khi lấy trang hai.** Danh sách mới là `[104,103,102,101]`. Truy vấn `OFFSET 2 LIMIT 2` trả `[102,101]`; ID `103` **bị bỏ qua**. Hai ca độc lập này minh họa lỗi do **dịch vị trí**, không phải do thiếu `ORDER BY`.

Với tập dữ liệu lớn, `OFFSET` sâu còn có thể tốn chi phí vì database vẫn phải đi qua nhiều hàng trước khi trả `LIMIT` mục. Offset vẫn có chỗ dùng — ví dụ tập dữ liệu nhỏ, ít thay đổi, giao diện cần tới trang số cụ thể hoặc có snapshot ổn định — nhưng cần chấp nhận/có chính sách xử lý dữ liệu thay đổi.

## 4. Cursor/keyset pagination: tiếp tục từ bản ghi cuối đã thấy

Thay vì “bỏ qua 2 vị trí”, client nói “lấy những bản ghi **đứng sau** khóa `(4000, 104)` của item cuối trang trước”. Với thứ tự giảm dần `createdAtMs DESC, id DESC`, các bản ghi tiếp theo phải có:

```sql
created_at_ms < 4000
OR (created_at_ms = 4000 AND id < 104)
```

Nếu có thêm ID `106` ở đầu danh sách, điều kiện trên vẫn dẫn tới `[103,102]` ở trang tiếp theo. Nếu xóa ID `105` ở đầu, mốc `(4000,104)` **vẫn có nghĩa**, không phụ thuộc số hàng nằm trước. Khóa cuối không nhất thiết phải còn tồn tại trong database để phép so sánh hoạt động.

### 4.1. Khi nhiều item có cùng thời gian tạo

Cho ba ghi chú có cùng `createdAtMs = 3000`, ID lần lượt `109,108,107`. Với thứ tự giảm dần:

```text
(3000,109), (3000,108), (3000,107), (2000,106), ...
              └── item cuối trang đầu
```

Trang sau phải dùng:

```sql
WHERE created_at_ms < 3000
   OR (created_at_ms = 3000 AND id < 108)
ORDER BY created_at_ms DESC, id DESC
```

Kết quả bắt đầu bằng `(3000,107)`. Nếu chỉ lọc `created_at_ms < 3000`, bạn **bỏ sót ghi chú 107**. Nếu dùng `<= 3000` mà không ràng buộc ID, bạn có thể **lặp** các ghi chú 109/108. Điều kiện cursor phải khớp **chính xác** danh sách khóa trong `ORDER BY` và chiều tăng/giảm của từng khóa.

### 4.2. Cursor và page number không thể trao đổi tùy ý

Cursor ở đây chứa ý nghĩa của **một ranh giới trong thứ tự cụ thể**. Nó không nói “đang ở trang số 3” và không nên được đoán bằng cách tăng một số. Nếu người dùng đổi cách sắp xếp, bộ lọc hoặc tài khoản, cursor cũ không còn tương ứng với tập dữ liệu đang xem; client phải **khởi tạo lại từ trang đầu**.

## 5. Hợp đồng API đề xuất: request, response và bất biến

Chọn endpoint ví dụ:

```http
GET /v1/notes?limit=2&sort=created_desc_id_desc&pinnedOnly=false
Authorization: Bearer <token>
Accept: application/json
```

Trong request thực, giá trị `<token>` do tầng authentication quản lý; **không đặt token trong URL/cursor**. Mô tả hợp đồng:

| Trường | Kiểu/vị trí | Quy tắc |
| --- | --- | --- |
| `limit` | Query integer | Từ 1 đến 50; mặc định 20. Server từ chối ngoài phạm vi hoặc chuẩn hóa một cách nhất quán theo tài liệu. |
| `sort` | Query enum | Phiên bản 1 chỉ hỗ trợ `created_desc_id_desc`; server không cho phép tên cột SQL tùy ý. |
| `pinnedOnly` | Query boolean | Mặc định `false`; làm thay đổi tập kết quả, phải gắn với cursor. |
| `cursor` | Query string tùy chọn | Không có ở trang đầu; các trang tiếp theo gửi đúng `nextCursor` nhận từ server. |
| Danh tính người dùng | Header/phiên xác thực | Server dùng để lọc `account_id` và kiểm tra quyền; client không gửi `accountId` tùy ý để vượt ranh giới dữ liệu. |

Phản hồi trang đầu với dữ liệu minh họa:

```json
{
  "items": [
    {
      "id": 105,
      "title": "Kế hoạch offline",
      "createdAtMs": 5000,
      "isPinned": false
    },
    {
      "id": 104,
      "title": "Kiểm thử Android",
      "createdAtMs": 4000,
      "isPinned": true
    }
  ],
  "pageInfo": {
    "nextCursor": "eyJ...opaque...signed",
    "hasMore": true
  }
}
```

Client lưu và gửi nguyên chuỗi `nextCursor`:

```http
GET /v1/notes?limit=2&sort=created_desc_id_desc&pinnedOnly=false&cursor=eyJ...opaque...signed
Authorization: Bearer <token>
```

Ví dụ trang cuối:

```json
{
  "items": [
    {
      "id": 101,
      "title": "Ghi chú cũ",
      "createdAtMs": 1000,
      "isPinned": false
    }
  ],
  "pageInfo": {
    "nextCursor": null,
    "hasMore": false
  }
}
```

### 5.1. Bất biến cần được mô tả rõ

1. `items` chỉ chứa bản ghi **người gọi có quyền xem**, đã được sắp theo `createdAtMs DESC, id DESC`, không quá `limit` mục.
2. Trong **một response**, không có hai phần tử có cùng `id`. Các trang liên tục trên dữ liệu không đổi không được lặp ID và khi ghép trang phải giữ đúng thứ tự toàn cục.
3. `hasMore=true` chỉ khi server xác định có ít nhất **một bản ghi tiếp theo tại thời điểm truy vấn**, đồng thời `nextCursor` phải là chuỗi khác null và khác rỗng; `hasMore=false` thì `nextCursor=null`.
4. Trang đầu không cần cursor; khi tiếp tục phải giữ **sort, filter, danh tính/quyền và các tham số ràng buộc** tương thích với cursor.
5. Nếu trả trang rỗng vì tập kết quả đã hết, phản hồi là `items=[]`, `hasMore=false`, `nextCursor=null` — **không phải lỗi 404**.
6. Tính đúng đắn của cursor **không dựa vào việc client tự giải mã hay tạo token**; client chỉ lưu/chuyển tiếp nguyên vẹn.

**Lưu ý về “độ ổn định”:** các bất biến trên không cam kết danh sách **không thay đổi qua nhiều request**. Nếu một ghi chú bị xóa trước khi client đến trang chứa nó, ghi chú đó không còn xuất hiện. Nếu ghi chú mới được tạo ở **phía trước** mốc cursor, nó không tự động chen vào các trang sau; người dùng cần refresh để thấy dữ liệu mới.

## 6. Phía server: SQL keyset đúng chiều và sinh nextCursor

Với giả định `created_at_ms` và `id` là hai số nguyên bất biến, câu truy vấn kiểu PostgreSQL/SQL minh họa có thể là:

```sql
-- Các giá trị :accountId đến từ phiên đã xác thực.
-- :cursorCreatedAtMs / :cursorId cùng NULL ở trang đầu.
SELECT id, title, created_at_ms, is_pinned
FROM notes
WHERE account_id = :accountId
  AND (:pinnedOnly = FALSE OR is_pinned = TRUE)
  AND (
       :cursorCreatedAtMs IS NULL
       OR created_at_ms < :cursorCreatedAtMs
       OR (
           created_at_ms = :cursorCreatedAtMs
           AND id < :cursorId
       )
  )
ORDER BY created_at_ms DESC, id DESC
LIMIT :limitPlusOne;
```

Trong SQL thật, hãy dùng **prepared statements/bind parameters**, không nối chuỗi từ request vào `ORDER BY` hoặc `WHERE`. `account_id` phải đến từ danh tính server đã xác thực, không lấy từ một trường do client muốn truy cập tùy ý.

### 6.1. Thuật toán sinh trang

Giả sử request có `limit = 20`, server thực hiện:

1. Xác thực người dùng, kiểm tra quyền và chuẩn hóa `limit, sort, pinnedOnly`.
2. Nếu có cursor, kiểm tra chữ ký/tra cứu token, phiên bản, hạn dùng và ràng buộc với danh tính, bộ lọc, cách sắp xếp, giới hạn.
3. Giải mã/tra cứu **khóa cuối của trang trước** để tạo điều kiện ranh giới.
4. Truy vấn tối đa **21 dòng** (tức `limit + 1`) theo đúng thứ tự đã công bố.
5. Nếu nhận 21 dòng, chỉ trả **20 dòng đầu** và đặt `hasMore=true`. Nếu nhận 20 dòng trở xuống, trả toàn bộ và đặt `hasMore=false`.
6. Khi `hasMore=true`, tạo `nextCursor` từ **khóa của dòng cuối nằm trong 20 dòng đã trả**, không dùng dòng thứ 21 vốn chỉ để kiểm tra còn dữ liệu.
7. Khi `hasMore=false`, trả `nextCursor=null`. Không phát một cursor vô nghĩa chỉ để client tiếp tục gọi trang rỗng.

Ví dụ mã giả:

```text
rows = query(limit + 1, afterKey)
hasMore = rows.size > limit
visible = rows.take(limit)

nextCursor =
    if (hasMore)
        encodeOpaqueCursor(
            lastCreatedAtMs = visible.last.createdAtMs,
            lastId = visible.last.id,
            sort = request.sort,
            filter = request.pinnedOnly,
            accountScope = authenticatedAccount
        )
    else
        null

return Page(items=visible, nextCursor=nextCursor, hasMore=hasMore)
```

**Cạnh biên:** nếu `limit=0` bị chấp nhận nhầm, `visible.last` sẽ lỗi và client có thể bị vòng lặp. Hợp đồng phải từ chối 0/số âm; server cũng cần giới hạn chuỗi cursor quá dài và giá trị input bất thường. Đừng dùng `COUNT(*)` ở mọi lần tải chỉ để tính `hasMore` nếu không có nhu cầu nghiệp vụ và chi phí quá lớn.

### 6.2. Index cần hỗ trợ cả lọc và thứ tự

Ví dụ index cho truy vấn theo tài khoản:

```sql
CREATE INDEX idx_notes_owner_created_id
ON notes (account_id, created_at_ms DESC, id DESC);

-- Nếu pinnedOnly=true là kiểu lọc thường gặp,
-- cân nhắc index riêng sau khi đo plan/query thật:
CREATE INDEX idx_notes_pinned_owner_created_id
ON notes (account_id, created_at_ms DESC, id DESC)
WHERE is_pinned = TRUE;
```

Index là **gợi ý thiết kế cần đo thực tế**, không bảo đảm mọi query planner luôn chọn index đó. Khi thay đổi filter (ví dụ tìm kiếm toàn văn), cần thiết kế index/search engine và thứ tự riêng; không giữ nguyên cursor nếu bộ lọc đã đổi. Kiểm tra với dữ liệu lớn và `EXPLAIN`/query plan theo database sản phẩm, thay vì kết luận chỉ từ bài test vài ghi chú.

### 6.3. Kiểu dữ liệu và phép so sánh phải thống nhất

- Backend và client cần đồng ý `createdAtMs` là **mili giây UTC** do server cấp; không trộn giây với mili giây hoặc timestamp của đồng hồ thiết bị.
- Nếu backend lưu timestamp chính xác đến microsecond nhưng API chỉ trả mili giây, cursor tạo từ giá trị bị làm tròn có thể **sai ranh giới**. Chọn cùng độ chính xác nội bộ/API hoặc dùng khóa thứ tự bất biến do server cấp với biểu diễn chính xác.
- `id` được minh họa bằng số nguyên có thứ tự xác định. Nếu sản phẩm dùng UUID/chuỗi, phải quy định **thứ tự so sánh/collation tương thích giữa backend, cursor và Room**; không mặc định các hệ quản trị sắp xếp chuỗi giống nhau.
- `NULL` trong cột sắp xếp làm điều kiện `<`/`>` phức tạp; nên đảm bảo khóa thứ tự `NOT NULL` hoặc đặc tả rõ thứ tự `NULLS FIRST/LAST` trong cả truy vấn và cursor.
- Nếu thêm `ORDER BY is_pinned DESC`, mọi khóa sắp xếp và điều kiện ranh giới đều phải mở rộng tương ứng, đồng thời kiểm tra việc `is_pinned` có thể đổi trong lúc duyệt.

## 7. Cursor phải opaque, kiểm tra được và không cấp quyền

**Opaque cursor** nghĩa là client chỉ **lưu và chuyển tiếp token**, không phụ thuộc vào cấu trúc nội bộ của nó. Một implementation server có thể dùng token ngẫu nhiên ánh xạ tới dữ liệu trên server, hoặc payload đã ký/mã hóa. Hình thức minh họa của dữ liệu mà server cần ràng buộc:

```json
{
  "version": 1,
  "after": {
    "createdAtMs": 4000,
    "id": 104
  },
  "sort": "created_desc_id_desc",
  "pinnedOnly": false,
  "limit": 2,
  "accountScopeHash": "opaque-account-binding",
  "expiresAtEpochSeconds": 1780000000
}
```

**Đây không phải token thực tế để gửi cho client**. Server cần bảo vệ tính toàn vẹn: ví dụ dùng HMAC với khóa chỉ server biết và kiểm tra chữ ký theo cách an toàn, hoặc cấp token ngẫu nhiên được tra cứu server-side. **Base64URL chỉ mã hóa biểu diễn, không mã hóa bảo mật**: nếu payload chứa account ID hoặc dữ liệu nhạy cảm, phải cân nhắc dùng token hoàn toàn opaque hoặc bảo mật nội dung bằng cơ chế thích hợp. Không đặt access token, nội dung ghi chú hay bí mật ký vào cursor.

### 7.1. Chống cursor bị dùng sai ngữ cảnh

Server phải kiểm tra:

- **Danh tính/tenant:** cursor của tài khoản A không được dùng để duyệt dữ liệu của B. Dù token còn chữ ký hợp lệ, server vẫn phải áp quyền đọc mỗi request.
- **Filter và sort:** thay `pinnedOnly` hoặc `sort` cần tạo trang đầu mới; cursor cũ bị từ chối nếu không khớp.
- **Giới hạn và phiên bản:** nếu contract ràng buộc `limit` vào cursor, không cho đổi giá trị khi append. Khi nâng cấp schema/sort algorithm, token phiên bản cũ có thể cần refresh.
- **Hạn dùng:** cursor hết hạn phải trả lỗi rõ ràng để client làm mới, không trả một trang sai thứ tự.
- **Kích thước đầu vào:** không chấp nhận chuỗi token vô hạn, token sửa nội dung hoặc số nguyên tràn giới hạn.

| Mã HTTP minh họa | Tình huống | Phản hồi và xử lý phía Android |
| --- | --- | --- |
| `200` | Trang hợp lệ (kể cả rỗng). | Đọc items/pageInfo; kết thúc khi `hasMore=false`. |
| `400` | Limit/filter/cursor sai định dạng hoặc không khớp. | Ghi nhận lỗi hợp đồng, không tự tăng offset để “sửa”. |
| `401` | Chưa xác thực hoặc phiên hết hạn. | Xử lý đăng nhập/refresh token theo tầng auth, không gán thành hết trang. |
| `403` | Không đủ quyền đối với tập dữ liệu. | Không hiển thị thông tin riêng tư từ response hay cache trái quyền. |
| `410` | Cursor hết hạn/không còn dùng được **nếu API quy ước như vậy**. | Gợi ý người dùng tải lại từ đầu; xóa key cũ theo đúng luồng refresh. |
| `429` | Quá nhiều yêu cầu. | Backoff và tôn trọng `Retry-After` khi có. |
| `5xx` / lỗi mạng | Server/mạng không sẵn sàng. | Giữ cache, hiển thị lỗi tải trang, cho retry; không coi như cuối danh sách. |

Mã lỗi cụ thể là **quyết định của hợp đồng API**, không phải mọi server bắt buộc dùng 410 cho cursor hết hạn. Khi backend chọn mã khác, Android cần ánh xạ theo tài liệu chính thức của dự án.

### 7.2. Giới hạn vòng đời và refresh

Cursor không nên được dùng như một con trỏ vĩnh viễn. Nó có thể trở nên không hợp lệ khi bộ lọc, thuật toán sắp xếp, phạm vi tài khoản hoặc cấu trúc token thay đổi. Khi người dùng **kéo để làm mới**, đổi tài khoản hay đổi bộ lọc, hãy **tải trang đầu với cursor null** và tạo chuỗi phân trang mới. Phân biệt refresh với append để không lặp trang đầu vào cuối danh sách.

## 8. Dữ liệu thay đổi giữa các trang: chính xác đến đâu?

Cursor dùng khóa tạo bất biến giảm những lỗi dịch vị trí của offset, nhưng không có nghĩa client nhìn thấy một ảnh chụp bất biến của dữ liệu:

| Thay đổi xảy ra khi đang cuộn | Với `createdAtMs DESC, id DESC` và cursor | Điều cần giải thích cho người học |
| --- | --- | --- |
| Ghi chú mới được tạo ở đầu | Không tự xuất hiện ở trang sau mốc cũ. | Người dùng cần refresh để thấy mục mới. |
| Ghi chú ở phía trước cursor bị xóa | Không làm các mục phía sau dịch “offset”. | Cursor vẫn tìm đúng ranh giới, dù số mục thực đã đổi. |
| Ghi chú chưa tải ở phía sau bị xóa | Không xuất hiện trong các trang sau. | Không thể yêu cầu hiển thị một bản ghi đã bị xóa nếu không có snapshot. |
| Tiêu đề được sửa | Vị trí không đổi nếu sắp theo thời điểm tạo/ID. | Nội dung item có thể mới hơn; danh sách không phải cùng phiên bản dữ liệu. |
| `createdAtMs` bị sửa trái quy ước | Bản ghi có thể nhảy qua ranh giới. | Phá giả định khóa bất biến; phải cấm sửa hoặc đổi thiết kế. |
| Sắp theo `updatedAt DESC` rồi một item được cập nhật | Item có thể chuyển từ phía sau lên trước cursor. | Keyset có thể **bỏ sót** item đã nhảy; khóa phụ ID không giải quyết cập nhật khóa chính. |
| Ghim/bỏ ghim khi sort ưu tiên ghim | Item đổi nhóm, có thể đi qua ranh giới. | Dùng chính sách refresh/snapshot hoặc mô hình cập nhật danh sách có kiểm soát. |

### 8.1. Phân trang “ổn định” không đồng nghĩa snapshot transaction dài

Nếu yêu cầu nghiệp vụ là **“xuất chính xác tất cả ghi chú thuộc tập dữ liệu tại thời điểm T, không trùng và không thiếu dù người khác sửa/xóa”**, chỉ dùng keyset với thời điểm tạo bất biến **chưa đủ**. Một `snapshotAsOf = T` gắn vào cursor cũng **không tự tạo lịch sử dữ liệu** nếu các hàng đã bị xóa/sửa sau T và backend không có khả năng đọc trạng thái lúc T.

Cần một cơ chế snapshot thực sự: ví dụ snapshot/MVCC có vòng đời được quản lý, tập ID kết quả được materialize với hạn dùng, hoặc một hệ thống versioned/history có thể truy vấn trạng thái tại thời điểm chỉ định. Sau đó cursor phải được ràng buộc với **cùng snapshot**. Chi phí bộ nhớ/lưu trữ và hết hạn snapshot cần được công bố trong contract. Với màn hình cuộn ghi chú thông thường, keyset trên khóa tạo bất biến thường là lựa chọn thực dụng hơn một snapshot nặng.

### 8.2. Tách phân trang danh sách khỏi đồng bộ gia tăng

Một API `GET /notes?cursor=...` dùng để **duyệt trang đã sắp xếp** không phải mặc nhiên là API **delta sync**. Khi thiết bị offline nhiều ngày, các bản ghi bị xóa/đổi nội dung có thể không còn nằm trong trang đang duyệt. Nếu muốn đồng bộ Room đáng tin cậy, backend nên có hợp đồng riêng cho thay đổi kể từ mốc đồng bộ, ví dụ `GET /notes/changes?since=...` với **change token, tombstone xóa, phiên bản và chính sách idempotency** thích hợp.

WorkManager có thể kích hoạt tiến trình sync dựa trên kết nối, nhưng việc enqueue/worker chạy thành công không đồng nghĩa tất cả thay đổi đã được backend xác nhận. Không trộn `nextCursor` của feed pagination với `syncToken` của change feed nếu hai token mang ý nghĩa khác nhau.

## 9. Android: gọi API qua Retrofit và xác minh hợp đồng nhận được

Trên Android, tầng data cần nắm rõ **kiểu và bất biến của response**, chứ không truyền trực tiếp cursor ra thành phần giao diện để người dùng tự tăng. Ví dụ Retrofit đơn giản:

```kotlin
// com.example.notes.data.remote.NotesApi.kt
package com.example.notes.data.remote

import retrofit2.http.GET
import retrofit2.http.Query

data class NoteDto(
    val id: Long,
    val title: String,
    val createdAtMs: Long,
    val isPinned: Boolean
)

data class PageInfoDto(
    val nextCursor: String?,
    val hasMore: Boolean
)

data class NotesPageDto(
    val items: List<NoteDto>,
    val pageInfo: PageInfoDto
)

interface NotesApi {
    @GET("v1/notes")
    suspend fun listNotes(
        @Query("limit") limit: Int,
        @Query("sort") sort: String,
        @Query("pinnedOnly") pinnedOnly: Boolean,
        @Query("cursor") cursor: String?
    ): NotesPageDto
}
```

Khi `cursor=null`, Retrofit thường **bỏ tham số query đó** khỏi URL, tương ứng với trang đầu. Token xác thực phải đến từ interceptor/tầng authentication được cấu hình thích hợp; không lưu access token trong `NoteDto` hoặc `PageInfoDto`. Cần cấu hình một **JSON converter** (Moshi/Gson/kotlinx.serialization với adapter phù hợp) tương thích kiểu DTO; các data class không tự bảo đảm Retrofit có thể giải mã JSON khi chưa cấu hình converter.

### 9.1. Kiểm tra response ngay tại ranh giới data

Không nên để một backend vô tình trả cursor lỗi khiến UI quay vòng vô hạn. Có thể thêm lớp kiểm tra hợp đồng:

```kotlin
// com.example.notes.data.remote.PageValidation.kt
package com.example.notes.data.remote

fun NotesPageDto.validated(limit: Int): NotesPageDto {
    require(limit in 1..50) { "Invalid requested limit" }
    check(items.size <= limit) { "Server returned too many items" }
    check(items.map { it.id }.distinct().size == items.size) {
        "Server returned duplicate IDs in one page"
    }

    val inOrder = items.zipWithNext().all { (before, after) ->
        before.createdAtMs > after.createdAtMs ||
            (before.createdAtMs == after.createdAtMs &&
                before.id > after.id)
    }
    check(inOrder) { "Server response violates advertised sort" }

    check(
        (pageInfo.hasMore && !pageInfo.nextCursor.isNullOrBlank()) ||
            (!pageInfo.hasMore && pageInfo.nextCursor == null)
    ) {
        "Inconsistent hasMore/nextCursor"
    }
    return this
}
```

Đây là **kiểm tra phòng vệ** phía client, không thay thế test API server. Khi lỗi hợp đồng xảy ra, nên báo lỗi tải trang theo cách dễ hiểu và thu thập thông tin chẩn đoán **không chứa cursor/token đầy đủ hay nội dung nhạy cảm**. Không âm thầm sửa thứ tự trong client rồi tiếp tục dùng cursor: cursor được định nghĩa theo thứ tự của server và việc sắp xếp lại có thể che lỗi ranh giới.

### 9.2. Những ngoại lệ phải phân biệt

| Tín hiệu từ Retrofit/tầng data | Ý nghĩa | Hành động |
| --- | --- | --- |
| Thành công và `hasMore=false` | Đã tới cuối tập kết quả hiện tại. | Không append nữa; vẫn cho refresh. |
| `IOException` | Lỗi mạng/I/O, có thể tạm thời. | Giữ cache, cho retry. |
| `HttpException` với 401 | Vấn đề xác thực/phiên. | Giao cho tầng auth; không ghi nhận “hết trang”. |
| 400/cursor mismatch | Request dùng sai hợp đồng. | Kiểm tra filter/sort và làm mới chuỗi nếu phù hợp. |
| 410/cursor expired theo contract | Không thể dùng tiếp cursor cũ. | Dùng refresh từ trang đầu thay vì append tiếp token cũ. |
| 429/5xx | Server giới hạn hoặc lỗi. | Backoff/retry có kiểm soát; không bỏ dữ liệu đã cache. |
| `CancellationException` | Coroutine bị hủy do vòng đời/luồng thay đổi. | **Ném lại**, không biến thành end-of-pagination. |

Khi user chuyển bộ lọc từ `pinnedOnly=false` sang `true`, phải dùng chuỗi phân trang **mới**, không tiếp tục `nextCursor` của bộ lọc cũ. Đổi tài khoản cũng phải chuyển sang nguồn/cache theo tài khoản mới; client không được trộn các ghi chú có quyền truy cập khác nhau trong một danh sách.

## 10. Android offline-first: Room làm nguồn phát cho Paging 3

Với một danh sách ghi chú vừa tải từ mạng vừa dùng được khi offline, một cách tổ chức là:

```text
Jetpack Compose LazyColumn + Paging Compose
              │ collectAsLazyPagingItems()
              ▼
ViewModel: Flow<PagingData<CachedNote>>
              │ cachedIn(viewModelScope)
              ▼
Repository: Pager(PagingConfig, RemoteMediator)
              │                         │
              │ Room PagingSource       │ RemoteMediator
              ▼                         ▼
        Room (dữ liệu đã cache) ← Retrofit /v1/notes
              │                     │ nextCursor
              │                     ▼
              └────────── FeedCursor trong Room
```

**Nguyên tắc single source of truth:** UI lấy danh sách đang hiển thị từ **Room PagingSource**, không vừa append trực tiếp JSON vào danh sách Compose vừa chèn Room cùng lúc. `RemoteMediator` dùng API để tải trang và ghi chúng vào Room; khi Room thay đổi, PagingSource sẽ được invalidated và phát dữ liệu mới. Khi mất mạng, người dùng vẫn có thể xem phần đã cache nếu chính sách offline cho phép.

### 10.1. Entity và DAO tách cache theo feed

Một feed cần được phân biệt bởi **tài khoản + bộ lọc + phiên bản sort**. Ví dụ `feedKey` do tầng repository tạo từ một account scope đã được xác thực, `pinnedOnly` và sort mode; tuyệt đối không dùng `"all_users"` cho dữ liệu riêng tư của nhiều tài khoản.

```kotlin
// com.example.notes.data.local.PagingEntities.kt
package com.example.notes.data.local

import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Upsert

@Entity(
    tableName = "cached_notes",
    primaryKeys = ["feedKey", "id"],
    indices = [Index(value = ["feedKey", "createdAtMs", "id"])]
)
data class CachedNote(
    val feedKey: String,
    val id: Long,
    val title: String,
    val createdAtMs: Long,
    val isPinned: Boolean
)

@Entity(tableName = "feed_cursors")
data class FeedCursor(
    @PrimaryKey val feedKey: String,
    val nextCursor: String?,
    val endReached: Boolean
)

@Dao
interface CachedNoteDao {
    @Query("""
        SELECT * FROM cached_notes
        WHERE feedKey = :feedKey
        ORDER BY createdAtMs DESC, id DESC
    """)
    fun pagingSource(feedKey: String): PagingSource<Int, CachedNote>

    @Upsert
    suspend fun upsertAll(notes: List<CachedNote>)

    @Query("DELETE FROM cached_notes WHERE feedKey = :feedKey")
    suspend fun deleteFeed(feedKey: String)
}

@Dao
interface FeedCursorDao {
    @Query("SELECT * FROM feed_cursors WHERE feedKey = :feedKey LIMIT 1")
    suspend fun find(feedKey: String): FeedCursor?

    @Upsert
    suspend fun upsert(cursor: FeedCursor)

    @Query("DELETE FROM feed_cursors WHERE feedKey = :feedKey")
    suspend fun deleteFeed(feedKey: String)
}

@Database(
    entities = [CachedNote::class, FeedCursor::class],
    version = 1,
    exportSchema = true
)
abstract class NotesPagingDatabase : RoomDatabase() {
    abstract fun cachedNoteDao(): CachedNoteDao
    abstract fun feedCursorDao(): FeedCursorDao
}
```

`@Upsert` cần phiên bản Room có hỗ trợ API này; kết hợp Room, Paging, Lifecycle, Retrofit và Compose bằng các phiên bản thư viện tương thích trong dự án. Trong schema thật, nếu đồng thời dùng Room để lưu **bản ghi ghi chú gốc và outbox**, cần phân biệt các bảng **nguồn ghi dữ liệu nghiệp vụ** với **cache hiển thị của feed**; `deleteFeed` ở đây chỉ xóa **hàng feed cache** của đúng bộ lọc, **không xóa ghi chú mà người dùng đã tạo hay các thao tác offline pending**.

### 10.2. Lưu remote cursor riêng cho từng feed

`FeedCursor` không được giữ duy nhất trong một biến ViewModel vì Activity có thể bị tái tạo hoặc người dùng chuyển giữa các màn hình. Khi dùng `RemoteMediator`, ghi hàng dữ liệu cùng `nextCursor` trong **một transaction Room** để tránh tình huống “đã tăng cursor nhưng dữ liệu của trang chưa commit”.

Quy ước cho `FeedCursor`:

- `nextCursor`: token dùng cho **lượt append kế tiếp**, đã được backend trả.
- `endReached=true`: API xác nhận hết dữ liệu tại thời điểm tải; các lượt APPEND không cần gọi mạng.
- Mỗi bộ lọc/account có **key riêng**; đổi `pinnedOnly` cần một key khác hoặc xóa/reset cache theo chính sách.
- Nếu không có remote key nhưng vẫn có cache, phải kiểm tra nguyên nhân (migration, cache đã bị xóa một phần, lỗi tương thích). **Không mặc định suy ra đã hết mọi trang** khi metadata bị thiếu; yêu cầu refresh/khôi phục key.
- Cursor trả về từ server có thể hết hạn, ngay cả khi được lưu bền trong Room; `refresh()` cần bỏ key cũ và bắt đầu bằng cursor null.

### 10.3. RemoteMediator thực hiện REFRESH, APPEND, PREPEND

Ví dụ sau minh họa trọn luồng: `REFRESH` dùng cursor null; `APPEND` đọc cursor đã lưu; `PREPEND` không hỗ trợ vì feed chỉ đi từ mới sang cũ. Khi API trả trang, dữ liệu và cursor được ghi cùng transaction.

```kotlin
// com.example.notes.data.NotesRemoteMediator.kt
package com.example.notes.data

import androidx.paging.ExperimentalPagingApi
import androidx.paging.LoadType
import androidx.paging.PagingState
import androidx.paging.RemoteMediator
import androidx.room.withTransaction
import com.example.notes.data.local.CachedNote
import com.example.notes.data.local.FeedCursor
import com.example.notes.data.local.NotesPagingDatabase
import com.example.notes.data.remote.NotesApi
import com.example.notes.data.remote.validated
import kotlinx.coroutines.CancellationException

@OptIn(ExperimentalPagingApi::class)
class NotesRemoteMediator(
    private val database: NotesPagingDatabase,
    private val api: NotesApi,
    private val feedKey: String,
    private val pinnedOnly: Boolean
) : RemoteMediator<Int, CachedNote>() {

    override suspend fun load(
        loadType: LoadType,
        state: PagingState<Int, CachedNote>
    ): MediatorResult {
        return try {
            val cursor: String? = when (loadType) {
                LoadType.REFRESH -> null

                LoadType.PREPEND ->
                    return MediatorResult.Success(
                        endOfPaginationReached = true
                    )

                LoadType.APPEND -> {
                    val key = database.feedCursorDao().find(feedKey)
                        ?: return MediatorResult.Error(
                            IllegalStateException(
                                "Missing remote cursor: refresh required"
                            )
                        )
                    if (key.endReached) {
                        return MediatorResult.Success(
                            endOfPaginationReached = true
                        )
                    }
                    key.nextCursor ?: return MediatorResult.Error(
                        IllegalStateException(
                            "Invalid remote cursor: refresh required"
                        )
                    )
                }
            }

            val limit = state.config.pageSize.coerceIn(1, 50)
            val page = api.listNotes(
                limit = limit,
                sort = "created_desc_id_desc",
                pinnedOnly = pinnedOnly,
                cursor = cursor
            ).validated(limit)

            check(!page.pageInfo.hasMore || page.items.isNotEmpty()) {
                "Cannot continue from an empty page"
            }

            database.withTransaction {
                if (loadType == LoadType.REFRESH) {
                    // Chỉ xóa cache feed này SAU KHI nhận trang hợp lệ.
                    database.cachedNoteDao().deleteFeed(feedKey)
                    database.feedCursorDao().deleteFeed(feedKey)
                }

                val rows = page.items.map { dto ->
                    CachedNote(
                        feedKey = feedKey,
                        id = dto.id,
                        title = dto.title,
                        createdAtMs = dto.createdAtMs,
                        isPinned = dto.isPinned
                    )
                }
                database.cachedNoteDao().upsertAll(rows)
                database.feedCursorDao().upsert(
                    FeedCursor(
                        feedKey = feedKey,
                        nextCursor = page.pageInfo.nextCursor,
                        endReached = !page.pageInfo.hasMore
                    )
                )
            }

            MediatorResult.Success(
                endOfPaginationReached = !page.pageInfo.hasMore
            )
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            MediatorResult.Error(error)
        }
    }
}
```

**Những quyết định cần hiểu, không chỉ chép mã:**

- **Ghi cùng transaction:** nếu ghi dữ liệu thành công nhưng cập nhật cursor thất bại (hoặc ngược lại), transaction rollback để tránh trạng thái phân trang không khớp.
- **Giữ cache khi lỗi mạng:** API được gọi trước transaction; nếu thất bại, hàng cache hiện tại không bị xóa. Màn hình có thể báo lỗi refresh nhưng vẫn cho đọc ghi chú đã cache.
- **REFRESH phải reset khóa:** không giữ cursor của thứ tự cũ sau khi đã tải lại trang đầu.
- **APPEND thiếu remote key là bất thường:** mẫu trả `MediatorResult.Error` để UI cho refresh; trong sản phẩm có thể thêm cơ chế phục hồi cache/metadata theo chính sách.
- **Lỗi 410/cursor hết hạn:** mẫu trả lỗi tải, **không âm thầm chuyển một APPEND thành REFRESH ngay trong cùng lượt**, tránh tạo vòng load khó đoán. Tầng UI/repository có thể đề nghị làm mới từ trang đầu.
- **Không dùng PREPEND:** chỉ hợp lệ với feed đi từ mới đến cũ. Feed hai chiều phải có một hợp đồng cursor đầu/trước riêng, không tự suy ra từ `nextCursor`.

### 10.4. Hai màn hình cùng tải một feed có thể chạy đồng thời

Nếu hai Activity/Compose screen tạo **hai `Pager`/`RemoteMediator` độc lập** cho cùng `feedKey`, các lượt APPEND có thể chạy gần nhau và đọc cùng cursor. Khóa chính `(feedKey, id)` và `@Upsert` giúp tránh một số lỗi duplicate row, nhưng **không đảm bảo** remote cursor không bị ghi đè bởi response đến muộn.

Ứng dụng thực có thể cần chia sẻ một `Pager` theo scope thích hợp hoặc đồng bộ hóa **theo feedKey** tại tầng repository/mediator để tuần tự hóa lấy key → tải mạng → commit key. `Mutex` chỉ bảo vệ trong cùng process, không thay cơ chế liên tiến trình nếu ứng dụng có nhiều process. Cần test các tình huống hai cửa sổ cuộn cùng lúc hoặc đổi filter trong khi APPEND đang chạy.

### 10.5. Nối Pager với ViewModel

```kotlin
// com.example.notes.data.PagedNotesRepository.kt
package com.example.notes.data

import androidx.paging.ExperimentalPagingApi
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import com.example.notes.data.local.CachedNote
import com.example.notes.data.local.NotesPagingDatabase
import com.example.notes.data.remote.NotesApi
import kotlinx.coroutines.flow.Flow

class PagedNotesRepository(
    private val db: NotesPagingDatabase,
    private val api: NotesApi
) {
    @OptIn(ExperimentalPagingApi::class)
    fun feed(feedKey: String, pinnedOnly: Boolean): Flow<PagingData<CachedNote>> =
        Pager(
            config = PagingConfig(
                pageSize = 20,
                enablePlaceholders = false
            ),
            remoteMediator = NotesRemoteMediator(
                database = db,
                api = api,
                feedKey = feedKey,
                pinnedOnly = pinnedOnly
            ),
            pagingSourceFactory = {
                db.cachedNoteDao().pagingSource(feedKey)
            }
        ).flow
}
```

```kotlin
// com.example.notes.ui.NotesFeedViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.cachedIn
import com.example.notes.data.PagedNotesRepository

class NotesFeedViewModel(
    repository: PagedNotesRepository,
    feedKey: String,
    pinnedOnly: Boolean
) : ViewModel() {
    val notes = repository.feed(feedKey, pinnedOnly)
        .cachedIn(viewModelScope)
}
```

`cachedIn(viewModelScope)` giúp chia sẻ cache của luồng Paging trong phạm vi ViewModel, hữu ích khi màn hình được tạo lại theo vòng đời. Nó **không** khiến dữ liệu thành vĩnh viễn, cũng không thay DB cache. `feedKey` phải được tạo ở lớp sở hữu phiên/bộ lọc và cập nhật khi account/filter thay đổi. Trong app với bộ lọc động, có thể dùng `flatMapLatest` trên state bộ lọc để tạo luồng Pager mới, hủy chuỗi phân trang cũ và bắt đầu cursor mới.

## 11. Compose: hiển thị cache, loading và lỗi APPEND đúng chỗ

Với Paging Compose, màn hình không cần quản lý một list thủ công và không tự giữ `nextCursor`:

```kotlin
// com.example.notes.ui.NotesFeedScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.paging.LoadState
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemKey

@Composable
fun NotesFeedScreen(viewModel: NotesFeedViewModel) {
    val items = viewModel.notes.collectAsLazyPagingItems()
    val refresh = items.loadState.refresh
    val append = items.loadState.append

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Button(onClick = { items.refresh() }) {
            Text("Làm mới từ đầu")
        }

        if (refresh is LoadState.Loading && items.itemCount == 0) {
            CircularProgressIndicator()
            Text("Đang tải ghi chú")
        }
        if (refresh is LoadState.Error) {
            if (items.itemCount > 0) {
                Text("Chưa làm mới được. Đang xem ghi chú đã lưu trên thiết bị.")
            } else {
                Text("Không tải được danh sách ghi chú.")
            }
            Button(onClick = { items.retry() }) {
                Text("Thử lại tải dữ liệu")
            }
        }

        LazyColumn(modifier = Modifier.weight(1f)) {
            items(
                count = items.itemCount,
                key = items.itemKey { note -> note.id }
            ) { index ->
                val note = items[index]
                if (note != null) {
                    Text(text = note.title)
                } else {
                    Text("Đang tải mục ghi chú")
                }
            }

            if (append is LoadState.Loading) {
                item(key = "append-loading") {
                    CircularProgressIndicator()
                }
            }
            if (append is LoadState.Error) {
                item(key = "append-error") {
                    Text("Không tải được trang tiếp theo.")
                    Button(onClick = { items.retry() }) {
                        Text("Thử lại trang này")
                    }
                }
            }
        }
    }
}
```

**Lưu ý UI:**

- `items.refresh()` bắt đầu một chuỗi tải mới từ đầu; `items.retry()` thử lại lượt tải đã thất bại. Chúng **không đồng nghĩa** khi cursor đã hết hạn.
- Khi refresh mạng thất bại nhưng Room vẫn có cache, **không phủ màn bằng Error** che toàn bộ dữ liệu; hiển thị banner cùng danh sách cũ khi chính sách dữ liệu cho phép.
- Lỗi APPEND thuộc **cuối danh sách**, không cần xóa các item đã tải. Nếu có `HttpException(410)`, nút “Làm mới từ đầu” thích hợp hơn việc `retry()` lặp token cũ.
- Key item dùng **ID ổn định**, không dùng vị trí cuộn làm key. Nếu các feed khác nhau được gộp trong cùng một danh sách UI, phải bảo đảm key không va chạm giữa các item.
- Khi `pinnedOnly` hoặc account thay đổi, cần **luồng Pager/feedKey mới** để Room không hiển thị dữ liệu trái bộ lọc/quyền; chỉ gọi `refresh()` với feedKey cũ không đủ để đổi query.
- Với TalkBack, thông báo loading/lỗi cần được mô tả bằng text có nghĩa; không chỉ dùng spinner/màu.

**Cảnh báo kỹ thuật:** các snippet trên minh họa một hệ thống Paging 3 điển hình. Tên API và import có thể thay đổi theo phiên bản AndroidX/Room/Paging mà dự án sử dụng; cần đối chiếu dependency tương thích và có bài integration test trên emulator/thiết bị. Việc một DAO đã dùng `ORDER BY` không tự bảo đảm server có cùng thứ tự: cả hai phải tuân thủ **cùng contract**.

## 12. Kiểm thử hợp đồng API: không trùng, không thiếu do dịch vị trí

Phân trang cần được kiểm tra bằng **dữ liệu và sự kiện cố định**, không chỉ “cuộn thấy nhiều item”. Mỗi ca cần ghi rõ thứ tự khởi đầu, kích thước trang, ranh giới cursor, hành động thay đổi dữ liệu và kết quả dự kiến.

### 12.1. Ma trận test server

| Ca | Dữ liệu/điều kiện | Kỳ vọng |
| --- | --- | --- |
| A — Không có ghi chú | Tập kết quả rỗng. | `200, items=[], hasMore=false, nextCursor=null`. |
| B — Ít hơn giới hạn | Có 1 ghi chú, `limit=20`. | Trả 1 mục, hết trang. |
| C — Chính xác bằng giới hạn | Có 20 ghi chú, `limit=20`. | Trả 20, `hasMore=false` nếu dùng truy vấn `limit+1` và không còn dòng. |
| D — Nhiều hơn giới hạn | 21 ghi chú, `limit=20`. | Trang đầu 20, `hasMore=true`, cursor dựa trên **mục thứ 20**, trang tiếp có ID thứ 21. |
| E — Trùng timestamp | `(3000,109), (3000,108), (3000,107)` với `limit=2`. | Trang 1: 109,108; trang 2 bắt đầu 107, không mất mục. |
| F — Insert trước mốc | Lấy 105,104 rồi thêm 106 mới hơn. | Trang tiếp từ (4000,104) là 103,102; 106 chờ refresh. |
| G — Delete trước mốc | Lấy 105,104 rồi xóa 105. | Trang tiếp vẫn 103,102; không bỏ 103 vì offset dịch. |
| H — Delete sau mốc | Lấy 105,104 rồi xóa 103. | Trang sau bỏ mục đã xóa, lấy các mục còn tồn tại theo thứ tự. |
| I — Lọc pinned | Lấy trang đầu với `pinnedOnly=true` rồi dùng token với `false`. | Server từ chối cursor sai ngữ cảnh, không trộn hai tập kết quả. |
| J — Đổi sort | Cursor `created_desc_id_desc` được gửi với sort khác. | Từ chối hoặc yêu cầu chuỗi mới, không tự diễn giải cursor cũ theo thứ tự mới. |
| K — Đổi tài khoản | Cursor của A gửi từ phiên B. | Không trả ghi chú A; server thực thi authorization và ràng buộc cursor. |
| L — Token bị sửa/hết hạn | Cursor sai chữ ký hoặc quá hạn. | Lỗi theo contract (ví dụ 400/410), không crash/không tiết lộ dữ liệu. |
| M — Hệ thống trả lỗi mạng | Lượt append lỗi 5xx/timeout. | Giữ trang đã có, retry an toàn; không đánh dấu `hasMore=false` do lỗi. |
| N — Sort key có thể đổi | Duyệt theo `updatedAt` trong lúc cập nhật. | Ghi nhận giới hạn keyset; cần chiến lược refresh/snapshot nếu yêu cầu không trùng/thiếu. |

Trong một test end-to-end trên tập dữ liệu không đổi, có thể nối `items` từ các trang theo `nextCursor` cho tới `hasMore=false`, rồi assert:

- Mỗi ID xuất hiện **đúng một lần**.
- Thứ tự các cặp `(createdAtMs, id)` là **giảm nghiêm ngặt**.
- Tập ID cuối bằng tập ID đủ quyền được backend chọn trước khi bắt đầu test.
- Số request bị giới hạn hợp lý; không có vòng lặp vô tận khi server trả token lỗi.

Khi cố ý **thêm/xóa dữ liệu** giữa các trang, không assert “kết quả phải bằng snapshot ban đầu” nếu contract **không hứa snapshot**. Thay vào đó, assert ranh giới keyset hoạt động đúng và giải thích các item mới/xóa.

### 12.2. Unit test thuật toán ranh giới (không cần server)

Kiểm tra logic “sau khóa cuối” bằng các giá trị cố định. Đây là **mã test Kotlin thuần** cho thuật toán, không phải implementation SQL:

```kotlin
// src/test/.../KeysetBoundaryTest.kt
package com.example.notes.contract

import org.junit.Assert.assertEquals
import org.junit.Test

data class SortKey(val createdAtMs: Long, val id: Long)

private fun pageAfter(
    records: List<SortKey>,
    after: SortKey?,
    limit: Int
): List<SortKey> = records
    .asSequence()
    .filter { key ->
        after == null ||
            key.createdAtMs < after.createdAtMs ||
            (key.createdAtMs == after.createdAtMs && key.id < after.id)
    }
    .sortedWith(
        compareByDescending<SortKey> { it.createdAtMs }
            .thenByDescending { it.id }
    )
    .take(limit)
    .toList()

class KeysetBoundaryTest {
    @Test
    fun tiedTimestampUsesIdAsTieBreaker() {
        val keys = listOf(
            SortKey(3000, 109),
            SortKey(3000, 108),
            SortKey(3000, 107),
            SortKey(2000, 106)
        )
        val first = pageAfter(keys, null, limit = 2)
        val second = pageAfter(keys, first.last(), limit = 2)

        assertEquals(listOf(109L, 108L), first.map { it.id })
        assertEquals(listOf(107L, 106L), second.map { it.id })
    }

    @Test
    fun insertAheadDoesNotDuplicatePreviousPage() {
        val keys = listOf(
            SortKey(5000, 105),
            SortKey(4000, 104),
            SortKey(3000, 103),
            SortKey(2000, 102),
            SortKey(1000, 101)
        )
        val first = pageAfter(keys, null, limit = 2)
        val newKeys = keys + SortKey(6000, 106)
        val second = pageAfter(newKeys, first.last(), limit = 2)

        assertEquals(listOf(105L, 104L), first.map { it.id })
        assertEquals(listOf(103L, 102L), second.map { it.id })
    }

    @Test
    fun deleteAheadDoesNotSkipNextItem() {
        val keys = listOf(
            SortKey(5000, 105),
            SortKey(4000, 104),
            SortKey(3000, 103),
            SortKey(2000, 102),
            SortKey(1000, 101)
        )
        val first = pageAfter(keys, null, limit = 2)
        val withoutFirst = keys.filterNot { it.id == 105L }
        val second = pageAfter(withoutFirst, first.last(), limit = 2)

        assertEquals(listOf(103L, 102L), second.map { it.id })
    }
}
```

Test này chứng minh logic ranh giới và ví dụ dữ liệu **theo thứ tự đã định nghĩa**. Nó chưa chứng minh SQL trên backend thật sử dụng đúng index, cùng độ chính xác timestamp hoặc áp quyền đọc đúng. Đó là lý do cần integration/contract tests với cơ sở dữ liệu và API thực tế.

## 13. Kiểm tra Android Paging 3 và offline theo từng tình huống

### 13.1. Ma trận load state và Room cache

| Tình huống | UI/Room/Paging phải làm gì |
| --- | --- |
| Mở danh sách lần đầu online | RemoteMediator REFRESH từ cursor null, ghi trang + cursor cùng transaction; Compose hiển thị item theo Room. |
| Cuộn gần cuối | APPEND dùng cursor kế tiếp của **đúng feedKey**, ghi thêm item, không làm đổi thứ tự đã có. |
| Trang cuối | Remote key `endReached=true`; Paging ngừng gọi APPEND cho feed hiện hành. |
| Mất mạng trước khi REFRESH | Cache vẫn ở Room; UI báo chưa làm mới được nếu có dữ liệu được phép hiển thị. |
| Mất mạng khi APPEND | Giữ các trang đã tải; hiện lỗi và nút retry ở cuối. |
| Đổi bộ lọc pinned | Tạo query/feedKey khác, không nối vào `nextCursor` của bộ lọc cũ. |
| Pull to refresh | Reset key bằng trang đầu (cursor null), thay dữ liệu feed cache sau khi trang mới hợp lệ. |
| Token hết hạn (ví dụ 410) | Lỗi append cần hành động refresh; không lặp retry cùng token vô hạn. |
| App bị process death | Room còn cache/remote key theo chính sách; khi khởi tạo lại phải kiểm tra khả năng dùng token đã lưu. |
| Đăng xuất tài khoản A, đăng nhập B | Hủy/đổi stream cũ, cache tách hoặc xóa theo tài khoản; không hiện ghi chú A ở B. |
| Hai cửa sổ cùng cuộn | Không sinh feed cursor ghi đè sai do nhiều mediator dùng chung key. |

### 13.2. Kiểm thử RemoteMediator bằng fake API và Room test

Với instrumented test, có thể tạo **Room in-memory database**, truyền một fake `NotesApi` trả các `NotesPageDto` theo chuỗi cố định, rồi gọi/kiểm tra luồng `RemoteMediator` ở những `LoadType` tương ứng. Những assertion quan trọng:

1. Sau REFRESH thành công: hàng cache đúng số lượng, thứ tự DAO đúng, remote key mang token `nextCursor` của trang đầu.
2. Sau APPEND thành công: không có trùng ID, remote key chuyển sang token tiếp theo; khi `hasMore=false`, `endReached=true`.
3. Sau APPEND thất bại: transaction không tạo trang/remote key giả; data cũ vẫn còn.
4. Sau REFRESH thất bại vì offline: **cache cũ không bị xóa**.
5. Thay đổi `feedKey`: các dòng của bộ lọc/tài khoản khác không bị xóa nhầm.
6. Khi một response sai `hasMore/nextCursor` hoặc thứ tự, lớp `validated()` phát hiện lỗi và không ghi trang đó.

**Không đồng nhất unit test với test thực thi trên thiết bị.** Mock/fake API chỉ chứng minh client dùng đúng contract đã giả lập; test thật với backend cần thêm kiểm tra chữ ký/TTL cursor, lọc tài khoản và câu SQL. Room in-memory kiểm tra một số hành vi thực của Room nhưng không tự thay thế bài kiểm thử migration database lưu bền sau nâng cấp ứng dụng.

### 13.3. UI test Compose phải kiểm tra trạng thái lỗi lẫn thứ tự

Cấp một `PagingData` fake có ID theo thứ tự cố định, rồi kiểm tra danh sách Compose có text/item key phù hợp. Kiểm tra riêng các trạng thái `LoadState.Loading`/`Error` qua một nguồn Paging test có thể điều khiển. Với dữ liệu lớn, kiểm tra khi cuộn tới ranh giới trang, bấm retry và làm mới. Test trên thiết bị có thể dùng Android Studio Profiler/JankStats để xem cuộn có giật do cache hoặc biến đổi dữ liệu quá mức hay không; số request API và số truy vấn Room cần được đo, không chỉ quan sát spinner.

## 14. Những lỗi thiết kế phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ `ORDER BY created_at DESC`. | Các mục trùng timestamp có thứ tự bất định. | Thêm khóa phá hòa duy nhất và bất biến `id DESC`. |
| Dùng offset trên feed đang thay đổi mạnh. | Thêm/xóa phía trước làm trùng/bỏ sót. | Cursor/keyset trên khóa bất biến hoặc snapshot nếu cần tính nhất quán chặt. |
| Cursor chỉ chứa timestamp, bỏ ID. | Mất item có thời gian tạo bằng nhau. | Lưu toàn bộ khóa thứ tự, ví dụ `createdAtMs + id`. |
| Dùng `<=` thay cho ranh giới `<` khi sort DESC. | Lặp item cuối trang trước. | Điều kiện strict phù hợp chiều sort và tie-break. |
| Dùng dòng nhìn trước (limit+1) làm cursor. | Bỏ qua một item chưa trả cho client. | Cursor lấy từ **dòng cuối đã trả**. |
| Trả `hasMore=true` nhưng `nextCursor=null`. | Client không biết tải tiếp thế nào. | Kiểm tra bất biến response và trả token hợp lệ. |
| Đổi filter/sort nhưng tiếp tục cursor cũ. | Trộn hai tập kết quả, trùng/bỏ sót. | Reset cursor và feedKey, bắt đầu REFRESH. |
| Cursor được Base64 rồi coi như đã an toàn. | Người dùng sửa payload để truy vấn sai account/khóa. | Token opaque hoặc ký/mã hóa/tra cứu server-side; vẫn kiểm tra auth. |
| Xem `nextCursor` như quyền đọc. | Rò ghi chú tài khoản khác nếu auth thiếu. | Backend xác thực/phân quyền mỗi request, ràng buộc token theo phiên. |
| Dùng `updatedAt` thay đổi liên tục nhưng hứa snapshot. | Item nhảy qua ranh giới, có thể bị thiếu. | Dùng khóa bất biến hoặc cơ chế snapshot thật, công bố giới hạn. |
| Refresh mạng lỗi mà xóa Room cache trước. | Người dùng mất cả dữ liệu đang đọc. | Chỉ thay cache sau response hợp lệ, transaction đầy đủ. |
| Cursor đổi nhưng chưa ghi rows Room. | Trang tiếp bỏ qua dữ liệu chưa được commit. | Ghi rows + remote key cùng transaction. |
| Một cursor dùng chung mọi tài khoản/feed. | Nhầm phạm vi dữ liệu; rò thông tin riêng tư. | Partition theo account/filter/sort, kiểm soát logout. |
| Mất mạng bị coi như `hasMore=false`. | Không thể tải phần còn lại khi kết nối hồi phục. | Phân biệt lỗi tải với kết thúc thật. |
| Dùng cursor phân trang làm sync token WorkManager. | Bỏ sót cập nhật/xóa ngoài chuỗi trang hiện tại. | Hợp đồng change feed/delta sync riêng, có tombstone/version. |
| Hai Pager cập nhật cùng cursor không phối hợp. | Token có thể bị ghi đè bởi response đến muộn. | Đồng bộ hóa theo feed ở tầng repository và test concurrent load. |

## 15. Bài thực hành: đặc tả và kiểm tra một feed ghi chú

**Đề bài.** Thiết kế `GET /v1/notes` cho ứng dụng ghi chú. Dữ liệu được sắp theo `createdAtMs DESC, id DESC`; mỗi trang **2 mục**. Mỗi dòng biểu diễn một ghi chú thuộc **cùng tài khoản A** và không áp filter pinned.

| ID | createdAtMs | Tiêu đề |
| ---: | ---: | --- |
| 109 | 3000 | Ghi chú 109 |
| 108 | 3000 | Ghi chú 108 |
| 107 | 3000 | Ghi chú 107 |
| 106 | 2000 | Ghi chú 106 |
| 105 | 1000 | Ghi chú 105 |

**Các nhiệm vụ:**

1. Liệt kê trang đầu, trang hai, trang ba khi dữ liệu không đổi. Ghi ranh giới cursor ở cuối từng trang và trạng thái `hasMore/nextCursor`. Giải thích vì sao chỉ dùng timestamp để làm cursor sẽ sai.
2. Viết điều kiện `WHERE` keyset đúng cho trang sau khi trang đầu kết thúc ở `(3000,108)`. Đảm bảo bạn không lặp 109/108 và không bỏ 107.
3. Giả sử **sau khi tải trang đầu** có ghi chú mới `(createdAtMs=4000, id=110)` được tạo. Trang hai từ cursor cũ nên bắt đầu bằng ID nào? Khi nào người dùng thấy 110?
4. Trong một kịch bản **độc lập**, ghi chú 109 bị xóa sau trang đầu. So sánh trang hai của offset và keyset; chỉ ra mục nào có nguy cơ bị bỏ sót khi dùng offset.
5. Thiết kế schema request/response có `limit`, `sort`, `pinnedOnly`, `cursor`, `items`, `nextCursor`, `hasMore`. Nêu ít nhất **ba bất biến** server cần bảo đảm.
6. Nếu người dùng đổi từ `pinnedOnly=false` sang `true` hoặc đổi tài khoản A sang B, mô tả việc client/Room/Paging cần làm với cursor và cache. Vì sao cursor đúng chữ ký vẫn chưa đủ để đọc dữ liệu?
7. Đề xuất cấu trúc Room `CachedNote`, `FeedCursor` và một `RemoteMediator` xử lý REFRESH/APPEND; giải thích vì sao dữ liệu và remote key cần commit trong cùng transaction.
8. Mô tả test offline: API lỗi khi APPEND, nhưng Room đã có 2 trang. UI nên tiếp tục hiển thị gì và cung cấp hành động nào?
9. Một yêu cầu nghiệp vụ khác đòi **xuất chính xác snapshot danh sách tại thời điểm T** trong khi người dùng khác đang sửa/xóa. Giải thích tại sao chỉ dùng `createdAtMs/id` và một `asOf=T` chưa đủ, rồi đề xuất cơ chế server thích hợp.

### Gợi ý tự đối chiếu

| Câu hỏi | Kết quả cần đạt |
| --- | --- |
| Trang 1 | ID `[109,108]`; cursor lấy từ khóa `(3000,108)`; `hasMore=true`. |
| Trang 2 | ID `[107,106]`; cursor từ `(2000,106)`; `hasMore=true`. |
| Trang 3 | ID `[105]`; `hasMore=false`, `nextCursor=null`. |
| Điều kiện sau trang 1 | `createdAtMs < 3000 OR (createdAtMs = 3000 AND id < 108)`. |
| Thêm 110 trước mốc | Trang 2 từ cursor cũ vẫn `[107,106]`; 110 xuất hiện khi REFRESH từ đầu. |
| Xóa 109 trước mốc | Keyset vẫn `[107,106]`; offset trang 2 có thể bỏ 107 do danh sách dịch. |
| Đổi filter/account | Bỏ cursor cũ, tạo feedKey/chuỗi tải mới, đảm bảo quyền; không trộn cache tài khoản. |
| APPEND offline | Giữ Room cache, hiện lỗi tải trang tiếp và nút retry; không kết luận hết trang. |
| Snapshot thật | Cần backend giữ phiên bản lịch sử/ảnh chụp/tập ID cố định, không chỉ ghi một timestamp vào token. |

**Kết luận:** một hợp đồng phân trang tốt phải quy định **thứ tự tổng quát**, **ranh giới cursor**, **cách kết thúc trang**, **sự ràng buộc token với quyền và bộ lọc**, cùng **giới hạn nhất quán khi dữ liệu thay đổi**. Với Android, việc nhận trang từ Retrofit, lưu các item và `nextCursor` trong cùng transaction Room rồi trình bày bằng Paging 3/Compose giúp người dùng cuộn mượt hơn và vẫn đọc được cache khi offline. Đừng đồng nhất cursor pagination với snapshot hoặc đồng bộ gia tăng: mỗi nhu cầu có hợp đồng và bài kiểm thử riêng.
