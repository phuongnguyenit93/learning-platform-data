# Phân trang, xử lý từng phần và hợp đồng xử lý theo lô

> **Chương:** API dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING — mô tả dữ liệu bằng hợp đồng rõ ràng, giới hạn trạng thái biến đổi và tách các phép biến đổi khỏi cách biểu diễn. Khi cần mở rộng hiệu năng, phải xem xét vòng đời, bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD dựa trên dữ liệu cùng phép đo thực tế.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Phân biệt **phân trang (pagination)**, **xử lý từng phần (chunked/streaming processing)** và **thao tác theo lô (batch operations)**; không nhầm lẫn “chia nhỏ để đọc” với “chấp nhận thành công một phần”.
2. Thiết kế hợp đồng API có giới hạn trang, thứ tự ổn định, con trỏ tiếp tục, siêu dữ liệu và trạng thái kết thúc rõ ràng.
3. Chọn phân trang theo offset hoặc theo khóa/con trỏ (keyset/cursor) dựa trên mẫu truy cập, mức thay đổi dữ liệu và yêu cầu nhất quán.
4. Giải thích ảnh hưởng của thêm, xóa, sửa bản ghi trong khi duyệt nhiều trang; nêu giới hạn của các cách giữ snapshot.
5. Xây dựng pipeline xử lý theo phần với giới hạn bộ nhớ, khả năng dừng, backpressure và chính sách lỗi.
6. Công bố hợp đồng lô về **tính nguyên tử**, **chấp nhận từng phần**, **mã định danh từng mục**, **thử lại**, **idempotency** và **kết quả có thể đối soát**.
7. Phân biệt kết quả đồng bộ, tác vụ bất đồng bộ và trạng thái “đã nhận” nhưng chưa xử lý xong.
8. Liên hệ những hợp đồng này với mô hình dữ liệu có kiểu, phép biến đổi thuần, chỉ mục, SoA, ECS, batch/SIMD và các tiêu chí hiệu năng đầu cuối.

## 2. Một vấn đề, ba công cụ khác nhau

Giả sử một dịch vụ có 12 triệu bản ghi giao dịch và cần hỗ trợ ba hoạt động:

- **Màn hình quản trị:** lấy 50 giao dịch mỗi lượt, có thể xem tiếp.
- **Job phân tích:** đọc hàng triệu bản ghi nhưng chỉ giữ tối đa 2.000 bản ghi trong RAM ở mỗi bước.
- **API nhập liệu:** nhận 200 yêu cầu cập nhật, thông báo chính xác mục nào thành công, mục nào thất bại.

Ba hoạt động trông giống “chia thành nhóm”, nhưng hợp đồng rất khác:

| Khái niệm | Mục tiêu chính | Ranh giới | Điểm phải làm rõ |
| --- | --- | --- | --- |
| **Pagination** | Trả một phần của tập kết quả truy vấn | Tập bản ghi và vị trí đọc | Thứ tự, trang tiếp theo, tính nhất quán, hoàn tất |
| **Chunking / processing in parts** | Giảm bộ nhớ đỉnh, điều tiết công việc | Một đoạn dữ liệu hay một khối byte | Kích thước phần, thứ tự, checkpoint, backpressure |
| **Batch API** | Thực hiện nhiều lệnh/yêu cầu trong một giao dịch giao tiếp | Tập thao tác nghiệp vụ | Atomic hay partial, lỗi từng mục, idempotency, retry |

**Phân trang không tự tạo tính nguyên tử.** Một trang 100 bản ghi chỉ là cách trả dữ liệu; không có nghĩa 100 bản ghi được tạo hoặc cập nhật trong cùng một giao dịch.

**Xử lý từng phần không tự cho phép bỏ bản ghi lỗi.** Một worker duyệt lần lượt từng chunk vẫn cần quyết định có tiếp tục khi chunk trước thất bại hay không.

**Một batch không nhất thiết được xử lý song song.** API có thể nhận 500 lệnh trong một request rồi thực hiện lần lượt để bảo toàn thứ tự.

### 2.1. Sơ đồ tổng quan

```mermaid
flowchart TD
    A["Client / job / consumer"] --> B{"Mục tiêu?"}
    B -->|Đọc tập kết quả| C["Pagination"]
    B -->|Giới hạn tài nguyên| D["Chunk / Stream"]
    B -->|Nhiều thao tác nghiệp vụ| E["Batch API"]
    C --> F["Cursor, limit, order, snapshot"]
    D --> G["Bộ đệm, checkpoint, backpressure"]
    E --> H["Atomic/partial, item status, idempotency"]
    F --> I["Hợp đồng dữ liệu và quan sát"]
    G --> I
    H --> I
```

## 3. Bắt đầu từ workload và hợp đồng dữ liệu

Không nên quyết định “mỗi trang 100” hoặc “batch 1.000” chỉ vì số đó phổ biến. Hãy ghi lại:

1. **Hình dạng:** bản ghi có trường nào, kích thước trung bình và cực đại ra sao?
2. **Số lượng:** tổng số bản ghi, tốc độ tăng, số lượng mỗi người dùng thường xem?
3. **Mẫu truy cập:** duyệt tuần tự, truy cập trang bất kỳ, tìm theo ID hay đọc hết tập?
4. **Biến động:** trong lúc duyệt, bản ghi có thể được thêm, xóa, đổi khóa sắp xếp không?
5. **Mức nhất quán:** phải thấy cùng một snapshot hay chấp nhận dữ liệu thay đổi theo thời gian?
6. **Giới hạn tài nguyên:** RAM, CPU, băng thông mạng, số kết nối DB, thời gian request?
7. **Ý nghĩa lỗi:** một mục lỗi có phải làm hủy toàn bộ công việc không?
8. **Định danh:** có khóa bất biến để đối soát và thực hiện lại an toàn không?

Ví dụ một bản ghi giao dịch minh họa:

```ts
type Transaction = Readonly<{
  id: number;
  customerId: string;
  createdAt: string; // ISO 8601 UTC theo hợp đồng API
  amountVnd: number;  // số nguyên VND đã kiểm tra
  status: "posted" | "voided";
}>;
```

Trong ví dụ, `id` là số nguyên duy nhất tăng dần khi tạo bản ghi; sau khi tạo thì không đổi. **Đây là một giả định của ví dụ**, không phải đặc tính của mọi cơ sở dữ liệu. Trong sản phẩm có UUID hoặc nhiều nguồn ghi phân tán, cần chọn khóa và thứ tự khác phù hợp.

### 3.1. Xác thực trước khi phân trang hoặc xử lý lô

API nhận `limit`, `cursor` hoặc danh sách thao tác từ bên ngoài. Chúng là **đầu vào chưa tin cậy**:

- `limit` có thể âm, là chuỗi lạ hoặc rất lớn.
- `cursor` có thể bị sửa, hết hạn hoặc thuộc truy vấn khác.
- Batch có thể chứa ID trùng, kiểu sai, số vượt miền hay một lệnh người gọi không có quyền thực hiện.
- Một tài liệu JSON hợp lệ về cú pháp chưa chắc hợp lệ về nghiệp vụ.

Hãy dùng quy trình:

```text
Byte/HTTP → giới hạn kích thước → parse
          → validate hợp đồng → normalize có kiểm soát
          → xử lý nghiệp vụ / truy vấn
          → serialize kết quả
```

Không dùng một phép ép kiểu TypeScript như `input as PageRequest` để thay thế kiểm tra runtime.

## 4. Phân trang: hợp đồng phải ổn định hơn nút “Xem thêm”

Một endpoint đọc danh sách có thể có dạng minh họa:

```http
GET /v1/transactions?limit=50
Accept: application/json
```

Phản hồi:

```json
{
  "items": [
    {
      "id": 101,
      "customerId": "C-01",
      "createdAt": "2026-12-01T08:00:00Z",
      "amountVnd": 120000,
      "status": "posted"
    },
    {
      "id": 102,
      "customerId": "C-02",
      "createdAt": "2026-12-01T08:00:01Z",
      "amountVnd": 25000,
      "status": "posted"
    }
  ],
  "page": {
    "limit": 50,
    "nextCursor": "opaque-token-from-server",
    "hasMore": true
  }
}
```

Các trường quan trọng:

| Trường | Ý nghĩa | Hợp đồng cần công bố |
| --- | --- | --- |
| `items` | Danh sách bản ghi trong một trang | Kiểu, đơn vị, trạng thái null/optional |
| `limit` | Giới hạn số phần tử trả về | Mặc định, tối thiểu, tối đa; có tự giới hạn không |
| `nextCursor` | Dấu mốc tiếp tục truy vấn | Là chuỗi opaque; `null` hoặc vắng mặt khi hết tùy hợp đồng |
| `hasMore` | Còn kết quả theo ngữ cảnh truy vấn hiện tại? | Không đồng nghĩa tổng dữ liệu không thay đổi |
| `totalCount` (nếu có) | Tổng số phần tử khớp điều kiện | Có chính xác, tốn công đếm hay chỉ ước lượng? |
| `snapshotId` (nếu có) | Định danh phiên bản dữ liệu phục vụ một lượt duyệt | Cơ chế snapshot và thời hạn dùng |

Trong ví dụ, `"opaque-token-from-server"` là **giá trị minh họa**, không phải token hợp lệ để gửi thật. Client cần sử dụng nguyên văn token server cung cấp và không tự tạo hoặc sửa nội dung.

### 4.1. Các câu hỏi tối thiểu cho một API phân trang

- Có cho phép trang rỗng không? Trả rỗng khi nào?
- Thứ tự mặc định là gì? Có tie-breaker duy nhất không?
- Khi đổi filter hoặc sort, cursor cũ có còn hợp lệ không?
- `limit=0`, `limit=-1`, `limit=1000000` được xử lý thế nào?
- Khi cursor bị sai, hết hạn hoặc bị sửa thì trả mã lỗi nào?
- Dữ liệu mới chèn giữa hai lần gọi có ảnh hưởng kết quả không?
- Client có thể yêu cầu trang bất kỳ hay chỉ tiến từng trang?
- Có cung cấp kết quả đếm tổng không, và nếu có thì bảo đảm gì?

Một API hợp đồng tốt không bắt client suy ra những điều này từ hành vi tình cờ.

## 5. Offset pagination: đơn giản nhưng có giới hạn

Offset pagination dùng vị trí bắt đầu và số lượng phần tử:

```http
GET /v1/transactions?offset=100&limit=50
```

Về ý tưởng truy vấn:

```sql
SELECT id, customer_id, created_at, amount_vnd, status
FROM transactions
ORDER BY created_at ASC, id ASC
LIMIT :limit OFFSET :offset;
```

Chỉ mục và thứ tự có thể giúp truy vấn, nhưng `OFFSET` lớn vẫn có thể buộc hệ quản trị duyệt hoặc bỏ qua rất nhiều bản ghi trước khi lấy trang mong muốn. Chi phí cụ thể phụ thuộc hệ DB và kế hoạch truy vấn.

### 5.1. Ưu điểm

- Dễ hiểu: trang số 3 với kích thước 50 thường tương ứng `offset=100`.
- Phù hợp với tập tương đối nhỏ, bảng quản trị hoặc nhu cầu nhảy tới trang bất kỳ.
- Dễ kết hợp bộ lọc và sắp xếp nếu truy vấn có thứ tự đầy đủ.

### 5.2. Nhược điểm với dữ liệu biến động

Giả sử dữ liệu sắp theo ID tăng dần:

```text
Ban đầu: [10, 20, 30, 40, 50, 60]
Trang 1 (offset=0, limit=3): [10, 20, 30]

Nếu xóa 20 trước lần đọc tiếp:
Sau xóa: [10, 30, 40, 50, 60]
Trang 2 (offset=3, limit=3): [50, 60]
→ 40 bị bỏ qua.
```

Ngược lại, nếu một bản ghi mới được chèn trước vị trí phân trang, client có thể thấy một bản ghi đã đọc xuất hiện lại trong trang tiếp theo.

Đây là vấn đề **dịch chuyển vị trí**. Offset không đại diện cho một bản ghi ổn định; nó chỉ nói “bỏ qua bao nhiêu phần tử trong kết quả hiện tại”.

### 5.3. Khi offset vẫn hợp lý

Offset có thể là lựa chọn tốt khi:

- Tập dữ liệu nhỏ/vừa, truy vấn tương đối ít.
- Nhu cầu nhảy trang theo số lớn hơn nhu cầu duyệt tuần tự dài.
- Kết quả được tạo từ một snapshot cố định.
- Khả năng dữ liệu thay đổi trong một phiên xem thấp hoặc sai lệch được chấp nhận.
- Benchmark trên hệ DB đích cho thấy chi phí phù hợp.

Không nên khẳng định “offset luôn sai”; đúng hay không phụ thuộc **hợp đồng nhất quán và workload**.

## 6. Keyset và cursor pagination

**Keyset pagination** dựa vào khóa sắp xếp của phần tử cuối đã trả, thay vì số lượng phần tử phải bỏ qua.

Ví dụ nếu có ID số duy nhất, tăng dần và bất biến:

```sql
SELECT id, customer_id, created_at, amount_vnd, status
FROM transactions
WHERE id > :last_seen_id
ORDER BY id ASC
LIMIT :limit_plus_one;
```

Cách làm:

1. Trả tối đa `limit` phần tử đầu tiên.
2. Truy vấn thêm một phần tử `limit + 1` để xác định có trang tiếp theo.
3. Nếu có, dùng ID của phần tử cuối **đã trả** làm mốc tiếp tục.
4. Client gửi mốc đó trong yêu cầu kế tiếp.

Cursor pagination thường **đóng gói thông tin mốc và ngữ cảnh truy vấn** vào một token. Keyset là phương pháp chọn bản ghi kế tiếp; cursor là giao diện/protocol chuyển dấu mốc giữa client và server. Hai thuật ngữ thường đi cùng nhưng không đồng nghĩa tuyệt đối.

### 6.1. Lợi ích của keyset

- Không phải phụ thuộc vào offset tăng dần qua hàng triệu bản ghi.
- Với chỉ mục sắp xếp phù hợp, DB có thể bắt đầu gần vị trí cần đọc.
- Thứ tự tiếp tục ổn định hơn khi bản ghi trước vị trí đã duyệt bị xóa.
- Phù hợp với “Xem thêm”, scroll vô hạn và job quét tuần tự.

### 6.2. Không phải mọi trường sắp xếp đều duy nhất

Nếu sắp theo `createdAt` mà nhiều bản ghi có cùng thời điểm, chỉ dùng điều kiện `created_at > :last_timestamp` có thể **bỏ sót** những bản ghi có timestamp trùng.

Giải pháp là thứ tự tổng hợp có tie-breaker duy nhất:

```sql
SELECT id, created_at, amount_vnd
FROM transactions
WHERE
  created_at > :last_created_at
  OR (
    created_at = :last_created_at
    AND id > :last_id
  )
ORDER BY created_at ASC, id ASC
LIMIT :limit_plus_one;
```

Trong các DB hỗ trợ so sánh tuple và có cùng semantics sắp xếp, có thể dùng điều kiện dạng `(created_at, id) > (:last_created_at, :last_id)`. Cần đặc biệt chú ý giá trị `NULL`, collation và thời gian được chuẩn hóa nếu chúng có mặt trong khóa.

### 6.3. Keyset vẫn có giới hạn

- Khó nhảy thẳng tới “trang 800” nếu không có cấu trúc hỗ trợ.
- Cần khóa sắp xếp ổn định và index phù hợp.
- Nếu bản ghi được cập nhật làm đổi khóa sắp xếp, có thể xuất hiện lại hoặc bị bỏ qua.
- Nếu bộ lọc thay đổi giữa các lần gọi, cursor cũ có thể không còn hợp lệ.
- Nếu dữ liệu bị xóa, một trang sau có thể trả ít phần tử hơn hoặc trở nên rỗng.
- Nếu backend là nhiều shard có thứ tự phân tán, con trỏ có thể cần mang nhiều dấu mốc hoặc một quy tắc merge ổn định.

**Keyset giảm rủi ro do dịch chuyển offset; nó không tự tạo snapshot bất biến.**

## 7. Thiết kế cursor như một hợp đồng API

Trong thực tế, client không nên phải biết các trường nội bộ như `lastId`, `snapshotMaxId`, tên index hay cấu trúc database. Server có thể trả **opaque cursor** chỉ dùng để gửi lại.

Một cursor nội bộ có thể chứa ý tưởng:

```json
{
  "version": 1,
  "lastId": 102,
  "snapshotMaxId": 9000000,
  "sort": "id_asc",
  "filterFingerprint": "hash-of-canonical-filters",
  "issuedAt": 1796090000,
  "expiresAt": 1796093600
}
```

Đây là **cấu trúc mô tả**, không phải token thực tế và không phải mẫu chữ ký an toàn.

Những trường server có thể cần quản lý:

- **Phiên bản format cursor:** cho phép thay đổi cách mã hóa/giải mã về sau.
- **Dấu mốc cuối:** ID hoặc tuple của bản ghi cuối đã trả.
- **Snapshot/cutoff:** ràng buộc phạm vi dữ liệu nếu có.
- **Filter/sort fingerprint:** tránh dùng cursor của truy vấn A cho truy vấn B.
- **Phạm vi người dùng/tenant:** không để token của một chủ thể dùng vào dữ liệu chủ thể khác.
- **Thời hạn:** tránh giữ snapshot hoặc state server quá lâu.

Nếu cursor chứa dữ liệu nhạy cảm, không nên chỉ base64 rồi coi là “bí mật”. Có thể dùng token opaque dựa trên state server, hoặc token được **bảo vệ tính toàn vẹn** bằng cơ chế ký/MAC phù hợp; mã hóa khi cần giữ bí mật. Dù token được ký, API vẫn phải kiểm tra quyền truy cập vào các bản ghi ở từng yêu cầu. Một token hợp lệ về chữ ký không thay thế authorization.

### 7.1. Kiểm tra cursor và phản hồi lỗi

Khi nhận cursor:

1. Kiểm soát độ dài token trước khi giải mã.
2. Xác minh format, phiên bản và chữ ký/MAC nếu được sử dụng.
3. Kiểm tra thời hạn.
4. Kiểm tra filter, sort, tenant và quyền truy cập tương ứng.
5. Kiểm tra dấu mốc, kiểu dữ liệu, các cận và snapshot.
6. Chỉ sau đó tạo truy vấn.

Nên phân biệt ít nhất:

| Trường hợp | Hành vi gợi ý |
| --- | --- |
| Cursor không parse được hoặc bị sửa | Trả lỗi đầu vào, không chạy truy vấn |
| Cursor hết hạn | Trả lỗi rõ để client khởi động lại lượt duyệt |
| Cursor thuộc filter/sort khác | Từ chối, không tự “cố dùng” |
| Cursor thuộc tenant khác | Từ chối; không tiết lộ dữ liệu |
| Đã hết kết quả | `items=[]` và `nextCursor=null` theo hợp đồng |
| Không có cursor | Bắt đầu một lượt duyệt mới |

Mã HTTP cụ thể có thể là `400` cho token sai và một mã lỗi ứng dụng riêng như `CURSOR_EXPIRED`; việc chọn `410` hoặc cơ chế khác cần được công bố nhất quán, không được suy diễn là bắt buộc bởi một tiêu chuẩn chung.

## 8. Nhất quán giữa các trang: snapshot, cutoff và dữ liệu sống

Một phiên đọc nhiều trang có thể kéo dài vài giây hoặc hàng giờ. Trong thời gian đó, dữ liệu có thể thay đổi.

### 8.1. Ba mức hợp đồng thường dùng

| Mức | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| **Live view** | Mỗi trang phản ánh dữ liệu mới nhất tại thời điểm truy vấn | Ít chi phí giữ snapshot, nhưng có thể thay đổi giữa các trang |
| **Bounded scan / high-water mark** | Giới hạn khóa tối đa hoặc thời điểm cutoff từ trang đầu | Ngăn nhận thêm một số dữ liệu mới, nhưng không giữ nguyên các bản ghi cũ đã sửa/xóa |
| **Consistent snapshot** | Các trang đọc cùng một phiên bản logic của tập kết quả | Chính xác hơn cho export/đối soát, nhưng cần cơ chế DB/storage và vòng đời snapshot |

Ví dụ với ID tăng đơn điệu, dữ liệu chỉ **append-only** và bản ghi cũ bất biến, một `snapshotMaxId` lấy ở trang đầu có thể giới hạn lượt duyệt:

```sql
SELECT id, amount_vnd, status
FROM transactions
WHERE id > :last_id
  AND id <= :snapshot_max_id
ORDER BY id ASC
LIMIT :limit_plus_one;
```

Điều này có thể tạo phạm vi duyệt ổn định **theo giả định ID mới luôn lớn hơn ID cũ, bản ghi cũ không đổi và không bị xóa**. Nếu bản ghi có ID cũ bị xóa hoặc trạng thái thay đổi, high-water mark không tạo snapshot lịch sử.

### 8.2. Snapshot thực sự cần cơ chế lưu trữ

Nếu yêu cầu là “xuất đúng tập giao dịch tại 08:00”, cần khả năng tái hiện trạng thái thời điểm đó: transaction snapshot/MVCC có vòng đời được quản lý, bản snapshot vật lý, event-log với mốc phiên bản, hoặc cơ chế tương đương.

Không thể giả định giữ một kết nối database/transaction mở qua hàng nghìn request HTTP luôn là giải pháp tốt; làm vậy có thể giữ tài nguyên, làm tăng áp lực version retention hoặc gây timeout. Nên thiết kế snapshot có vòng đời và thời hạn rõ, hoặc xuất dữ liệu thành một job bất đồng bộ có file kết quả được tạo dưới một ngữ cảnh nhất quán.

### 8.3. Không cam kết “không trùng/không thiếu” nếu chưa chứng minh

Chỉ thêm `nextCursor` không bảo đảm không trùng và không thiếu trong mọi trạng thái cập nhật. Để đưa ra cam kết mạnh, phải xác định:

- Khóa sắp xếp là bất biến hay có thể sửa?
- Bộ lọc có dùng trạng thái biến đổi không?
- Các bản ghi có thể bị xóa không?
- Dữ liệu có đến muộn hoặc bị ghi ngược thời gian không?
- Có snapshot cố định không?
- Có nhiều nguồn dữ liệu/shard không?
- Khi retry cùng cursor, kết quả có bắt buộc như cũ không?

Nếu cần **mỗi phần tử đúng một lần ở phía client**, có thể còn cần xử lý trùng theo ID, checkpoint bền vững và cơ chế đối soát; riêng pagination không cung cấp exactly-once processing cho tác dụng phụ.

## 9. Ví dụ TypeScript: phân trang keyset trên dữ liệu append-only

Để tách khái niệm thuật toán khỏi việc ký token, ví dụ dưới đây dùng trực tiếp hai giá trị server-side: `afterId` và `snapshotMaxId`. Đây là **mô hình nội bộ của thuật toán**, không phải khuyến nghị để client tùy ý gửi mốc thiếu xác thực ra mạng.

### 9.1. Kiểu dữ liệu

```ts
type FeedRow = Readonly<{
  id: number;
  title: string;
}>;

type PageRequest = Readonly<{
  limit: number;
  afterId?: number;
  snapshotMaxId?: number;
}>;

type PageResult = Readonly<{
  items: ReadonlyArray<FeedRow>;
  limit: number;
  snapshotMaxId: number;
  nextAfterId: number | null;
  hasMore: boolean;
}>;
```

Giả định:

- `id` là số nguyên an toàn dương, duy nhất và không đổi.
- ID mới luôn lớn hơn ID cũ.
- Dữ liệu đã trả không bị sửa/xóa trong lượt duyệt của bài tập.
- Client dùng một phiên có cùng `snapshotMaxId`; trong API thực, server mã hóa và xác thực thông tin này bên trong cursor.

### 9.2. Hàm minh họa

```ts
function pageAppendOnly(
  rows: readonly FeedRow[],
  request: PageRequest
): PageResult {
  const { limit, afterId } = request;

  if (!Number.isSafeInteger(limit) ||
      limit < 1 || limit > 200) {
    throw new RangeError("limit phải trong 1..200");
  }

  if (
    afterId !== undefined &&
    (!Number.isSafeInteger(afterId) || afterId < 0)
  ) {
    throw new RangeError("afterId không hợp lệ");
  }

  const currentMaxId = rows.reduce(
    (max, item) => Math.max(max, item.id),
    0
  );
  const snapshotMaxId =
    request.snapshotMaxId ?? currentMaxId;

  if (!Number.isSafeInteger(snapshotMaxId) ||
      snapshotMaxId < 0 ||
      (afterId !== undefined && afterId > snapshotMaxId)) {
    throw new RangeError("snapshot không hợp lệ");
  }

  // Chỉ để học: lọc + sắp xếp trên toàn mảng.
  // Với dữ liệu lớn, dùng truy vấn index như mục 8.3.
  const candidates = rows
    .filter((item) =>
      item.id > (afterId ?? 0) &&
      item.id <= snapshotMaxId
    )
    .sort((a, b) => a.id - b.id)
    .slice(0, limit + 1);

  const hasMore = candidates.length > limit;
  const items = candidates.slice(0, limit);
  const nextAfterId =
    hasMore ? items[items.length - 1].id : null;

  return {
    items,
    limit,
    snapshotMaxId,
    nextAfterId,
    hasMore
  };
}
```

### 9.3. Sử dụng

```ts
const rows: FeedRow[] = [
  { id: 1, title: "A" },
  { id: 2, title: "B" },
  { id: 3, title: "C" },
  { id: 4, title: "D" },
  { id: 5, title: "E" }
];

const first = pageAppendOnly(rows, { limit: 2 });
// first.items: [1, 2]
// first.nextAfterId: 2
// first.snapshotMaxId: 5

const second = pageAppendOnly(rows, {
  limit: 2,
  afterId: first.nextAfterId ?? undefined,
  snapshotMaxId: first.snapshotMaxId
});
// second.items: [3, 4]

const third = pageAppendOnly(rows, {
  limit: 2,
  afterId: second.nextAfterId ?? undefined,
  snapshotMaxId: first.snapshotMaxId
});
// third.items: [5]
// third.hasMore: false
```

Hàm này cố tình đơn giản để dễ đọc nhưng **không tối ưu**: `filter` và `sort` toàn mảng có thể gây chi phí `O(N log N)` mỗi lượt với dữ liệu chưa sắp; trong cơ sở dữ liệu thật, hãy dùng index và truy vấn keyset để tránh làm lại công việc. Nó cũng không có chữ ký cursor, authorization, kiểm tra trùng ID hoặc transaction snapshot. Các phần đó thuộc tầng API/storage.

### 9.4. SQL với index phù hợp

Cho workload đọc theo ID tăng dần:

```sql
CREATE INDEX idx_transactions_id
  ON transactions (id);

SELECT id, customer_id, created_at, amount_vnd, status
FROM transactions
WHERE id > :after_id
  AND id <= :snapshot_max_id
ORDER BY id ASC
LIMIT :limit_plus_one;
```

Nếu `id` vốn là primary key với index thích hợp, index riêng trùng lặp có thể không cần; lệnh `CREATE INDEX` chỉ minh họa ý định, không phải yêu cầu tạo thêm index trong mọi database.

Nếu API còn lọc `customerId`, cần xem xét index như `(customer_id, id)` và kiểm tra kế hoạch truy vấn thực tế. Không thể suy ra hiệu năng chỉ từ tên index.

## 10. Hợp đồng pagination đầy đủ: filter, sort, count và phiên bản

Một request phổ biến có thể gồm:

```http
GET /v1/transactions?customerId=C-01&status=posted&limit=100
```

Phản hồi:

```json
{
  "items": [
    {
      "id": 103,
      "customerId": "C-01",
      "createdAt": "2026-12-01T09:00:00Z",
      "amountVnd": 50000,
      "status": "posted"
    }
  ],
  "page": {
    "limit": 100,
    "nextCursor": null,
    "hasMore": false
  }
}
```

### 10.1. Những ràng buộc cần ghi thành API contract

| Thuộc tính | Gợi ý hợp đồng |
| --- | --- |
| `limit` mặc định | Ví dụ 50 nếu client không gửi |
| `limit` tối đa | Ví dụ 200, từ chối hoặc clamp theo chính sách đã công bố |
| Thứ tự | Ví dụ `id ASC`, duy nhất và ổn định |
| Lọc | Danh sách trường, kiểu và miền được phép |
| Cursor | Opaque, có phiên bản, ràng buộc với filter/sort/tenant |
| Kết thúc | `nextCursor=null` và `hasMore=false` |
| Trang rỗng | Hợp lệ, trả `items=[]` theo hợp đồng |
| Tổng số kết quả | Bỏ qua nếu đếm quá tốn; nếu trả phải xác định ngữ nghĩa |
| Thời hạn cursor | Có thể hết hạn và có mã lỗi rõ |
| Mức nhất quán | Live, bounded hay consistent snapshot |
| Phiên bản API | Thay đổi semantics được công bố và kiểm thử |

### 10.2. Có nên luôn trả `totalCount`?

Tổng số bản ghi khớp bộ lọc có thể tốn chi phí khi:

- Query phân tán qua nhiều shard.
- Filter phức tạp hoặc truy vấn gần realtime.
- Số bản ghi liên tục tăng.
- Cần quét một phần lớn chỉ mục.

Không phải API “chuyên nghiệp” nào cũng bắt buộc trả `totalCount`. Có thể:

- Chỉ trả `hasMore` và `nextCursor` cho màn hình “Xem thêm”.
- Trả tổng số chính xác ở một endpoint riêng, chấp nhận chi phí đo đếm.
- Trả ước lượng kèm trường xác định **đây là số ước lượng**.
- Trả số đếm tại snapshot đã xác định khi cần nhất quán.

Không được trình bày số ước lượng như số chính xác.

### 10.3. ETag và caching

HTTP cache/ETag có thể giúp tránh truyền lại cùng biểu diễn khi dữ liệu chưa đổi, nhưng **không tự thay thế** cursor hay snapshot. ETag áp dụng cho representation của tài nguyên được yêu cầu theo ngữ cảnh nhất định; một cursor được dùng ở lần sau vẫn cần giữ hợp đồng truy vấn.

Nếu response phụ thuộc tenant/quyền, cấu hình cache phải ngăn người dùng nhận nội dung của người khác.

## 11. Xử lý từng phần: giảm bộ nhớ đỉnh mà không làm mất dữ liệu

**Chunking** là chia một tập công việc thành các đoạn để xử lý tuần tự hoặc có giới hạn đồng thời. Nó có thể xảy ra:

- Trong ứng dụng khi duyệt mảng lớn.
- Khi đọc file hoặc mạng theo khối byte.
- Khi lấy nhiều trang từ API rồi xử lý lần lượt.
- Khi chia dữ liệu đầu vào thành các batch cho worker.
- Khi ghi dữ liệu theo từng lô để giảm overhead.

Chunk là ranh giới **tài nguyên và điều phối**, không mặc nhiên là ranh giới nghiệp vụ.

Ví dụ: một job cần cộng số lượng của 5 triệu dòng giao dịch. Nếu giữ tất cả trong RAM, có thể tiêu tốn bộ nhớ lớn. Nếu đọc 2.000 dòng rồi cộng dồn, chỉ cần giữ một phần dữ liệu cùng trạng thái tích lũy nhỏ.

### 11.1. Công thức bộ nhớ gần đúng

Giả sử mỗi phần tử biểu diễn ở RAM chiếm trung bình `B` byte (đã tính overhead phù hợp), số phần tử mỗi chunk là `K`, số chunk đang được xử lý đồng thời là `C`. Bộ nhớ dữ liệu đang hoạt động có thể xấp xỉ:

\[
M_{\mathrm{active}} \approx K \times B \times C
\]

Đây chỉ là ước lượng. Cần tính thêm:

- Dữ liệu nguồn nếu còn nằm trong RAM.
- Mảng kết quả, object trung gian, chỉ mục và buffer network.
- JSON parser/serializer.
- GC, runtime metadata và snapshot.
- Hàng đợi đã nhận nhưng chưa xử lý.
- Bộ nhớ của request/worker đang chờ I/O.

Nếu không có backpressure, hàng đợi có thể tăng vô hạn dù mỗi chunk chỉ có 100 phần tử.

### 11.2. Chia mảng có sẵn thành chunk

```ts
function* chunksOf<T>(
  items: readonly T[],
  size: number
): IterableIterator<readonly T[]> {
  if (!Number.isSafeInteger(size) || size < 1) {
    throw new RangeError("size phải là số nguyên dương");
  }

  for (let start = 0; start < items.length; start += size) {
    yield items.slice(start, start + size);
  }
}

for (const chunk of chunksOf([1, 2, 3, 4, 5], 2)) {
  console.log(chunk); // [1,2], [3,4], [5]
}
```

Hàm tạo một mảng mới cho mỗi chunk bằng `slice`. Nó **không giải phóng mảng nguồn** nếu `items` vẫn đang tồn tại trong RAM. Với nguồn dữ liệu rất lớn, nên đọc theo từng trang/stream từ storage, tránh lấy toàn bộ vào bộ nhớ trước rồi mới chia.

### 11.3. Xử lý từng chunk theo phép biến đổi

```ts
type Line = Readonly<{
  quantity: number;
  unitPriceVnd: number;
}>;

function subtotalVnd(lines: readonly Line[]): number {
  let total = 0;

  for (const line of lines) {
    const next = total + line.quantity * line.unitPriceVnd;

    if (!Number.isSafeInteger(next)) {
      throw new RangeError("Tổng vượt số nguyên an toàn");
    }
    total = next;
  }

  return total;
}

function totalByChunks(
  source: readonly Line[],
  chunkSize: number
): number {
  let total = 0;

  for (const chunk of chunksOf(source, chunkSize)) {
    total += subtotalVnd(chunk);

    if (!Number.isSafeInteger(total)) {
      throw new RangeError("Tổng cộng dồn vượt giới hạn");
    }
  }

  return total;
}
```

Hàm `subtotalVnd` được tách khỏi cơ chế chia chunk. Với cùng tập dữ liệu hợp lệ, kết quả tổng phải như nhau bất kể `chunkSize` (trong phạm vi số nguyên an toàn và không có phép toán phụ thuộc thứ tự).

## 12. Streaming: dữ liệu đến dần, không nhất thiết có điểm kết thúc sớm

Với file lớn hoặc HTTP stream, nguồn dữ liệu có thể đến từng phần. Một xử lý streaming thường cần:

1. **Đọc một đoạn** dữ liệu.
2. **Giải mã và kiểm tra hợp đồng** của các bản ghi đủ hoàn chỉnh.
3. **Biến đổi** theo quy tắc nghiệp vụ.
4. **Ghi hoặc tiêu thụ kết quả**.
5. Chỉ đọc tiếp khi downstream có khả năng xử lý, hoặc điều tiết bằng cơ chế backpressure.

### 12.1. Chunk byte không phải chunk bản ghi

Một HTTP chunk 64 KiB có thể kết thúc **giữa một JSON object, giữa một chuỗi UTF-8 hoặc giữa một dòng**. Vì vậy, không thể lấy từng khối byte rồi gọi `JSON.parse` với giả định nó là một bản ghi hoàn chỉnh.

Các chiến lược:

- Dùng **NDJSON / JSON Lines**: mỗi dòng là một JSON value độc lập, nhưng vẫn phải xử lý trường hợp một dòng bị chia giữa nhiều khối byte.
- Dùng parser streaming hiểu cấu trúc JSON.
- Dùng định dạng framing rõ như length-prefix/protobuf nếu hệ thống hỗ trợ.
- Dùng phân trang API ở tầng ứng dụng thay vì truyền một JSON array rất lớn.

Mỗi cách cần giới hạn kích thước **một bản ghi**, không chỉ giới hạn kích thước chunk byte.

### 12.2. Ví dụ xử lý một luồng bản ghi đã được giải mã

```ts
type Event = Readonly<{
  eventId: string;
  value: number;
}>;

async function aggregateStream(
  source: AsyncIterable<Event>
): Promise<number> {
  let total = 0;

  for await (const event of source) {
    if (!Number.isFinite(event.value)) {
      throw new Error("Giá trị sự kiện không hợp lệ");
    }

    total += event.value;
    if (!Number.isFinite(total)) {
      throw new RangeError("Kết quả không hữu hạn");
    }
  }

  return total;
}
```

Trong ví dụ, `AsyncIterable<Event>` là một **abstraction của các bản ghi đã tách khung và xác minh kiểu**. Nếu nguồn thật là byte/chuỗi, vẫn cần reader + decoder kiểm tra đầu vào chưa tin cậy. Hàm cũng giả định có quyền đọc toàn bộ stream đến hết; nếu stream vô hạn thì nó không tự trả kết quả cuối cùng. Khi đó phải dùng cửa sổ thời gian, windowing hoặc cơ chế phát kết quả từng kỳ.

### 12.3. Cancellation và timeout

Một job streaming dài cần có cách dừng:

- Client đóng kết nối.
- Người dùng hủy export.
- Server vượt hạn mức thời gian hoặc tài nguyên.
- Downstream lỗi và không thể tiếp tục.

Dùng cơ chế cancel/abort của nền tảng, giải phóng connection, file handle và worker. Nếu đã có tác dụng phụ, hủy **không đồng nghĩa rollback**; cần checkpoint và quy tắc retry/đối soát.

## 13. Backpressure: tránh producer nhanh hơn consumer

Nếu nguồn tạo 10.000 bản ghi/giây còn consumer chỉ xử lý 4.000 bản ghi/giây, hàng đợi sẽ tăng khoảng 6.000 bản ghi mỗi giây nếu không có điều tiết hoặc giới hạn.

\[
\Delta Q \approx (\lambda_{\mathrm{in}} -
\lambda_{\mathrm{out}})\,\Delta t
\]

Trong đó `λ_in` là tốc độ đến và `λ_out` là tốc độ xử lý, giả sử trong khoảng thời gian có tốc độ gần ổn định.

Sau 60 giây, hàng đợi có thể tăng khoảng:

\[
(10.000 - 4.000) \times 60 = 360.000
\ \text{bản ghi}
\]

Chưa tính kích thước mỗi bản ghi và overhead.

**Backpressure** là cơ chế khiến nguồn hoặc tầng điều phối chậm lại khi consumer không theo kịp, hoặc có chính sách rõ để từ chối/đẩy sang lưu trữ bền vững.

Các giải pháp có thể cân nhắc:

- Bounded queue có giới hạn phần tử/byte.
- Producer đợi consumer xử lý xong một chunk rồi mới gửi tiếp.
- Giới hạn số request/worker/chunk đồng thời.
- Điều tiết tốc độ hoặc trả `429 Too Many Requests` / `503` theo trường hợp.
- Ghi thông điệp vào message queue bền vững nếu độ trễ chấp nhận được.
- Dùng checkpoint để khởi động lại mà không quét toàn bộ từ đầu.

Không nên dùng một hàng đợi vô hạn chỉ vì mỗi item rất nhỏ; bộ nhớ và độ trễ cuối cùng vẫn tăng.

## 14. Batch API: một request, nhiều thao tác nghiệp vụ

Ví dụ API nhập nhiều yêu cầu cập nhật tồn kho:

```http
POST /v1/inventory/adjustments:batch
Content-Type: application/json
Idempotency-Key: batch-req-87
```

Payload:

```json
{
  "mode": "partial",
  "items": [
    {
      "clientItemId": "line-1",
      "sku": "SP-01",
      "delta": 5
    },
    {
      "clientItemId": "line-2",
      "sku": "SP-02",
      "delta": -2
    },
    {
      "clientItemId": "line-3",
      "sku": "UNKNOWN",
      "delta": 3
    }
  ]
}
```

Hợp đồng phải quyết định:

- Các thao tác có độc lập nhau không?
- Có cho phép trừ tồn kho dẫn tới âm không?
- Nếu một SKU không tồn tại, cả batch thất bại hay chỉ item đó?
- Các item cùng SKU có được phép xuất hiện không, và xử lý theo thứ tự nào?
- Nếu client retry, một thay đổi đã thành công có bị áp dụng lần hai không?
- Client dùng trường nào để đối chiếu kết quả từng item?
- Toàn bộ batch có giới hạn bao nhiêu item/byte và chạy tối đa bao lâu?

**Kích thước batch không quyết định chính sách lỗi.** Một batch 3 item có thể atomic hoặc partial. Cần ghi rõ ngữ nghĩa trước khi triển khai.

### 14.1. Batch không phải phương thức HTTP chuẩn riêng

Đường dẫn `:batch` ở trên chỉ là một **quy ước API minh họa**. HTTP không quy định mọi API phải có endpoint `:batch` hay một mẫu response duy nhất. Hệ thống cần thiết kế rõ phương thức, status code, request/response và tính tương thích.

## 15. Atomic batch và partial batch: hai hợp đồng khác nhau

### 15.1. Atomic: toàn bộ hoặc không gì cả

**Atomic batch** áp dụng tất cả các thao tác nếu toàn bộ hợp lệ; nếu một thao tác thất bại thì không công bố thay đổi nào của batch.

```text
Validate all → kiểm tra điều kiện nghiệp vụ
            → bắt đầu transaction
            → thực hiện toàn bộ thao tác
            → commit nếu tất cả thành công
            → rollback nếu bất kỳ thao tác thất bại
```

Đặc điểm:

- Dễ giữ bất biến xuyên nhiều item có liên hệ.
- Cần transactional boundary phù hợp với nguồn dữ liệu.
- Có thể làm tăng thời gian khóa, contention và chi phí rollback ở batch lớn.
- Không đồng nghĩa validation trước transaction sẽ loại bỏ mọi race; điều kiện phụ thuộc trạng thái chia sẻ cần được kiểm tra trong transaction hoặc với cơ chế concurrency tương đương.

Ví dụ nếu batch gồm “trừ 5 khỏi kho A” và “cộng 5 vào kho B” như một thao tác chuyển kho, partial acceptance có thể để mất cân đối. Khi đó atomicity là một yêu cầu nghiệp vụ.

### 15.2. Partial: xử lý từng mục độc lập và báo cáo đầy đủ

**Partial batch** cho phép một số item thành công và một số item thất bại:

```json
{
  "batchId": "B-0087",
  "mode": "partial",
  "status": "completed",
  "summary": {
    "received": 3,
    "succeeded": 2,
    "failed": 1
  },
  "results": [
    {
      "clientItemId": "line-1",
      "status": "succeeded",
      "adjustmentId": "ADJ-1001"
    },
    {
      "clientItemId": "line-2",
      "status": "succeeded",
      "adjustmentId": "ADJ-1002"
    },
    {
      "clientItemId": "line-3",
      "status": "failed",
      "error": {
        "code": "SKU_NOT_FOUND",
        "message": "Không tìm thấy sản phẩm",
        "retryable": false
      }
    }
  ]
}
```

Đây là **ví dụ JSON hợp đồng**: các ID và kết quả đều minh họa, không phải phản hồi đã thực thi. Với partial, client phải đọc `results` chứ không chỉ dựa vào mã HTTP tổng.

Partial có thể phù hợp khi item độc lập, mỗi item có khóa idempotency, và tác dụng phụ của item A không phụ thuộc item B. Nếu các item cùng cập nhật một nguồn dữ liệu, cần làm rõ thứ tự hoặc quy tắc xung đột.

### 15.3. Bảng so sánh

| Tiêu chí | Atomic | Partial |
| --- | --- | --- |
| Thất bại một item | Cả batch không commit | Item lỗi, item khác có thể commit |
| Tính nhất quán xuyên item | Dễ diễn đạt bằng transaction | Cần chứng minh các item độc lập |
| Kết quả theo item | Hữu ích để chỉ ra item gây từ chối | Bắt buộc để đối soát |
| Retry | Có thể retry cả batch nếu hợp đồng idempotent | Nên retry từng item thất bại hoặc cả batch có dedupe |
| Giao dịch dài | Có thể tăng lock/rollback | Thường chia thành giao dịch nhỏ hơn |
| Khi phù hợp | Chuyển tiền nội bộ, chuyển kho ràng buộc | Nhập metadata độc lập, gắn tag độc lập |
| Nguy cơ chính | Batch lớn khóa tài nguyên | Người gọi bỏ sót mục lỗi, tạo trạng thái nửa thành công |

**Không nên để client tự chọn `mode=partial` với mọi loại thao tác nếu nghiệp vụ không cho phép.** Server phải giới hạn những mode hợp lệ theo endpoint và quyền truy cập.

## 16. Hợp đồng request/response cho batch

Một batch API nên công bố:

| Thành phần | Hợp đồng cần rõ |
| --- | --- |
| Định danh batch | `batchId` server cấp hay client cấp? Có cần trong retry? |
| Định danh từng item | `clientItemId` duy nhất trong batch hoặc trong một phạm vi nhất định |
| Giới hạn | Số item tối thiểu/tối đa, byte, độ sâu, độ dài trường |
| Kiểu thao tác | Các biến thể lệnh được hỗ trợ và version |
| Validation | Kiểu, miền, trường bắt buộc, quan hệ giữa item |
| Thứ tự | Có thực thi theo thứ tự gửi không? Có ảnh hưởng nghiệp vụ không? |
| Atomicity | Toàn batch hay từng item |
| Idempotency | Phạm vi khóa, retention, xung đột khi cùng khóa khác payload |
| Timeout | Request bị timeout có thể đã commit hay chưa? |
| Kết quả | Toàn batch, từng item, error code, retryable, định danh kết quả |
| Xử lý bất đồng bộ | Trạng thái đang xử lý, polling, callback/webhook nếu có |
| Consistency | Khi nào kết quả có thể đọc qua API khác |
| Authorization | Quyền đối với từng item và toàn batch |

### 16.1. Đừng dùng index mảng làm định danh lâu dài

Nếu chỉ trả:

```json
{
  "results": [
    {"index": 0, "status": "succeeded"},
    {"index": 1, "status": "failed"}
  ]
}
```

Client có thể đối chiếu theo vị trí nếu request/response giữ thứ tự. Nhưng khi batch được chia nhỏ, xử lý bất đồng bộ, sắp xếp hoặc chỉ retry tập con, chỉ số mảng dễ mất ý nghĩa.

Dùng `clientItemId` ổn định hoặc ID nghiệp vụ thích hợp giúp đối soát chắc chắn hơn. Có thể trả cả `index` để hỗ trợ hiển thị, nhưng không nên dùng nó làm khóa idempotency nếu item có thể được gửi lại trong batch khác.

### 16.2. Lỗi ở cấp batch và lỗi ở cấp item

Ví dụ:

- **Malformed JSON, quá giới hạn byte, sai mode:** có thể từ chối toàn bộ request trước khi bắt đầu.
- **Một item sai SKU trong partial:** trả lỗi tại item đó, những item khác được xử lý theo chính sách.
- **Không có quyền với cả endpoint:** từ chối batch trước khi thực hiện.
- **Không có quyền với một item:** trong partial có thể là lỗi item; trong atomic có thể từ chối toàn bộ.
- **Hết thời gian trước khi biết kết quả:** trạng thái **không xác định** cần tra cứu bằng idempotency key/batchId, không tự kết luận tất cả thất bại.

Mã lỗi nghiệp vụ nên ổn định và tách khỏi thông điệp hiển thị, để client có thể xử lý dựa trên `code`.

## 17. Ví dụ TypeScript: giải mã lô và lập kế hoạch xử lý

Ví dụ sau tập trung vào **hợp đồng dữ liệu** và phân loại item. Nó không mô phỏng transaction cơ sở dữ liệu hoặc commit tồn kho. Đầu ra “valid” chỉ nghĩa là qua validation, **chưa có tác dụng phụ nghiệp vụ**.

### 17.1. Các kiểu rõ ràng

```ts
type Adjustment = Readonly<{
  clientItemId: string;
  sku: string;
  delta: number;
}>;

type Issue = Readonly<{
  path: string;
  code: "TYPE" | "REQUIRED" | "RANGE" | "FORMAT";
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

type ItemPlan =
  | Readonly<{
      index: number;
      status: "valid";
      value: Adjustment;
    }>
  | Readonly<{
      index: number;
      status: "invalid";
      issues: readonly Issue[];
    }>;
```

### 17.2. Decoder cho một item

```ts
function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}

function decodeAdjustment(
  input: unknown,
  path: string
): Result<Adjustment> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path, code: "TYPE", message: "Cần object"
      }]
    };
  }

  const issues: Issue[] = [];
  const rawId = input.clientItemId;
  const rawSku = input.sku;
  const rawDelta = input.delta;

  const clientItemId =
    typeof rawId === "string" ? rawId.trim() : "";
  const sku =
    typeof rawSku === "string" ? rawSku.trim() : "";

  const idValid =
    clientItemId.length >= 1 && clientItemId.length <= 64;
  const skuValid =
    /^[A-Z0-9-]{1,32}$/.test(sku);
  const deltaValid =
    typeof rawDelta === "number" &&
    Number.isSafeInteger(rawDelta) &&
    rawDelta !== 0 &&
    Math.abs(rawDelta) <= 1000;

  if (!idValid) {
    issues.push({
      path: path + ".clientItemId",
      code: typeof rawId === "string" ? "RANGE" : "TYPE",
      message: "Cần ID chuỗi dài 1..64"
    });
  }
  if (!skuValid) {
    issues.push({
      path: path + ".sku",
      code: typeof rawSku === "string" ? "FORMAT" : "TYPE",
      message: "SKU không đúng định dạng"
    });
  }
  if (!deltaValid) {
    issues.push({
      path: path + ".delta",
      code: typeof rawDelta === "number" ? "RANGE" : "TYPE",
      message: "delta là số nguyên khác 0 trong -1000..1000"
    });
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  // Ép kiểu chỉ sau khi kiểm tra runtime thành công.
  return {
    ok: true,
    value: {
      clientItemId,
      sku,
      delta: rawDelta as number
    }
  };
}
```

`delta` dùng số nguyên có dấu: số dương là tăng tồn kho, số âm là giảm. Kiểm tra này **chưa xác minh tồn kho thực tế**, quyền người dùng hoặc SKU có tồn tại. Các điều kiện đó cần ở bước nghiệp vụ và có thể phải kiểm tra trong transaction.

### 17.3. Giải mã danh sách, giữ nguyên vị trí lỗi

```ts
function planPartialBatch(input: unknown): Result<ItemPlan[]> {
  if (!Array.isArray(input)) {
    return {
      ok: false,
      issues: [{
        path: "$.items",
        code: "TYPE",
        message: "items phải là mảng"
      }]
    };
  }

  if (input.length < 1 || input.length > 500) {
    return {
      ok: false,
      issues: [{
        path: "$.items",
        code: "RANGE",
        message: "Một batch phải có 1..500 item"
      }]
    };
  }

  const seen = new Set<string>();
  const plan: ItemPlan[] = [];

  for (let index = 0; index < input.length; index++) {
    const path = "$.items[" + index + "]";

    if (!(index in input)) {
      plan.push({
        index,
        status: "invalid",
        issues: [{
          path,
          code: "REQUIRED",
          message: "Thiếu item ở vị trí này"
        }]
      });
      continue;
    }

    const decoded = decodeAdjustment(input[index], path);

    if (!decoded.ok) {
      plan.push({
        index,
        status: "invalid",
        issues: decoded.issues
      });
      continue;
    }

    // Chính sách minh họa: clientItemId là duy nhất trong batch.
    if (seen.has(decoded.value.clientItemId)) {
      plan.push({
        index,
        status: "invalid",
        issues: [{
          path: path + ".clientItemId",
          code: "FORMAT",
          message: "clientItemId bị trùng trong batch"
        }]
      });
      continue;
    }

    seen.add(decoded.value.clientItemId);
    plan.push({
      index,
      status: "valid",
      value: decoded.value
    });
  }

  return { ok: true, value: plan };
}
```

### 17.4. Sử dụng

```ts
const payload: unknown = [
  { clientItemId: "line-1", sku: "SP-01", delta: 5 },
  { clientItemId: "line-2", sku: "SP-02", delta: -2 },
  { clientItemId: "line-3", sku: "bad sku", delta: 3 }
];

const prepared = planPartialBatch(payload);

if (!prepared.ok) {
  // Lỗi cấp batch: mảng sai kiểu hoặc số item ngoài miền.
  console.log(prepared.issues);
} else {
  for (const item of prepared.value) {
    if (item.status === "invalid") {
      console.log(item.index, item.issues);
    } else {
      // Chỉ là một kế hoạch đã validate.
      // Tầng thực thi phải kiểm tra quyền/kinh doanh
      // và commit an toàn trước khi báo "succeeded".
      console.log(item.index, item.value);
    }
  }
}
```

Trong ví dụ, item thứ ba sai định dạng SKU, nên kế hoạch giữ nó ở trạng thái `invalid`. **Không được trả `succeeded` chỉ vì `decodeAdjustment` thành công**; chỉ có thao tác được commit theo hợp đồng mới có thể được báo thành công nghiệp vụ.

### 17.5. Atomic mode phải kiểm tra trước khi thực thi

Nếu API chọn `mode="atomic"`:

1. Parse và kiểm tra envelope/batch size.
2. Decode tất cả item, kiểm tra ID trùng.
3. Nếu có một lỗi dữ liệu, từ chối cả lô **trước khi ghi**.
4. Mở transaction hoặc dùng cơ chế nguyên tử của storage.
5. Kiểm tra điều kiện nghiệp vụ phụ thuộc trạng thái hiện tại trong phạm vi nhất quán thích hợp.
6. Áp dụng tất cả thay đổi; commit nếu mọi điều kiện thỏa.
7. Khi lỗi thì rollback; phản hồi đúng trạng thái và xử lý trường hợp commit kết quả không rõ do đứt kết nối.

Đừng mô phỏng transaction bằng một vòng `for` gọi cập nhật độc lập rồi tin rằng cuối cùng có thể “undo” hoàn hảo. Với thao tác có tác dụng phụ bên ngoài, rollback có thể không đơn giản hoặc không khả thi.

## 18. Idempotency và retry: tránh tác dụng phụ trùng lặp

Một request có thể được xử lý thành công ở server nhưng response bị mất trên mạng. Client thấy timeout và không biết thao tác đã commit hay chưa.

Nếu client retry một lệnh `delta=+5` mà server thực hiện lần hai, tồn kho tăng 10 thay vì 5. Đó là lý do batch API có tác dụng phụ cần thiết kế **idempotency**.

### 18.1. Ý nghĩa của idempotency

Một thao tác idempotent cho phép áp dụng lại cùng yêu cầu mà **không tạo thêm tác dụng phụ nghiệp vụ** so với lần đầu trong phạm vi hợp đồng.

Không phải mọi thao tác HTTP POST đều mặc nhiên idempotent. Một hệ thống có thể xây cơ chế idempotency dựa trên:

- `Idempotency-Key` do client cấp cho request.
- Mã lệnh hoặc `clientItemId` duy nhất trong một phạm vi xác định.
- Bảng lưu kết quả lệnh đã xử lý.
- Unique constraint/transaction để ngăn xử lý trùng.
- Thời gian lưu bản ghi dedupe và chính sách khi hết hạn.

### 18.2. Những điều phải công bố cho khóa idempotency

| Vấn đề | Câu hỏi |
| --- | --- |
| Phạm vi khóa | Trong tenant, tài khoản, endpoint hay toàn hệ thống? |
| Thời hạn | Server giữ kết quả bao lâu để retry? |
| Cùng khóa, cùng payload | Trả lại kết quả cũ, tiếp tục job cũ hay cách khác? |
| Cùng khóa, payload khác | Thường phải báo xung đột, không thực thi lệnh mới dưới cùng khóa |
| Batch partial | Khóa request đủ chưa, hay cần dedupe tới cấp item? |
| Lệnh đang xử lý | Retry nhận trạng thái gì? |
| Sau hết hạn | Client có thể bị tạo tác dụng phụ mới không? |
| Độ bền | Bảng idempotency có được commit đồng thời với dữ liệu nghiệp vụ không? |

### 18.3. Hai tầng idempotency

**Request-level:** client retry **nguyên batch** với cùng `Idempotency-Key`, server nhận diện và trả kết quả cũ hoặc trạng thái job đang xử lý.

**Item-level:** client chỉ retry các item thất bại trong một batch mới. Khi đó mỗi item cần định danh ổn định trong phạm vi nghiệp vụ; chỉ `Idempotency-Key` của batch ban đầu không đủ để ngăn thực hiện lại item đã thành công nếu nó bị gửi trong batch khác.

Nếu một batch partial chứa ba item mà chỉ item thứ ba thất bại, client có thể gửi lại đúng item thứ ba. Nhưng retry một item nghiệp vụ đã thành công mà không dedupe sẽ gây trùng tác dụng phụ.

### 18.4. “Exactly once” cần hiểu cẩn thận

Mạng có thể giao lại message, consumer có thể restart, response có thể mất. Nói “message được gửi đúng một lần” thường không đủ để bảo đảm **tác dụng phụ chỉ xảy ra đúng một lần**.

Một cách tiếp cận thực tế là xử lý ít nhất một lần (*at-least-once delivery*) kết hợp **idempotent effect** và lưu trạng thái xử lý trong giao dịch thích hợp. Mức cam kết phải được định nghĩa tại ranh giới **tác dụng phụ**, không chỉ ở số lần callback chạy.

## 19. HTTP status, lỗi và ý nghĩa thực sự của “thành công”

Không có một status code áp dụng cho mọi batch API. Hãy chọn theo hợp đồng và giải thích trong tài liệu.

| Tình huống | Mã HTTP thường có thể dùng | Điều cần công bố |
| --- | --- | --- |
| GET page thành công | `200 OK` | Body có `items`, trang tiếp |
| Tạo tài nguyên đồng bộ | `201 Created` khi thích hợp | Resource/Location theo hợp đồng |
| Batch partial hoàn tất | `200 OK` với trạng thái từng item là một lựa chọn đơn giản | HTTP 200 không có nghĩa mọi item thành công |
| Job được nhận, chưa xử lý xong | `202 Accepted` | Trả job/batch ID và endpoint kiểm tra |
| JSON hoặc tham số sai | `400 Bad Request` | Mã lỗi trường và đường dẫn |
| Không được xác thực | `401 Unauthorized` | Cơ chế xác thực phù hợp |
| Không đủ quyền | `403 Forbidden` | Không tiết lộ dữ liệu nhạy cảm |
| Xung đột định danh/idempotency | `409 Conflict` trong nhiều thiết kế | Phạm vi khóa và cách xử lý |
| Payload quá lớn | `413 Content Too Large` | Giới hạn byte/item |
| Validation ngữ nghĩa thất bại | `422 Unprocessable Content` nếu API lựa chọn | Phân biệt với cú pháp sai |
| Vượt hạn mức | `429 Too Many Requests` | Hướng dẫn retry và `Retry-After` khi có |
| Dịch vụ tạm thời không sẵn sàng | `503 Service Unavailable` | Chính sách retry có giới hạn |

`207 Multi-Status` tồn tại trong WebDAV và có thể được dùng trong một số thiết kế, nhưng **không phải mã bắt buộc hoặc tiêu chuẩn chung cho mọi batch REST API có kết quả hỗn hợp**. Một `200` kèm danh sách kết quả từng item thường dễ hiểu nếu đã được công bố. Không nên dựa duy nhất vào HTTP status để suy ra thành công từng mục.

### 19.1. Retry an toàn

Client chỉ nên retry khi:

- Lỗi là tạm thời hoặc hợp đồng đánh dấu `retryable=true`.
- Có idempotency để tránh lặp tác dụng phụ.
- Có giới hạn số lần thử, exponential backoff và jitter khi cần.
- Tôn trọng `Retry-After` nếu server cung cấp giá trị hợp lệ.
- Theo dõi timeout, trạng thái unknown và kiểm tra bằng batchId khi có.

Không nên retry vô hạn khi payload sai schema, thiếu quyền hoặc biến thể lệnh chưa được hỗ trợ.

### 19.2. Request timeout không chứng minh rollback

Nếu server đã commit nhưng client mất kết nối trước khi nhận response, retry có thể tạo tác dụng phụ mới nếu không có cơ chế chống trùng. Hợp đồng nên cho phép client **tra cứu kết quả bằng ID hoặc idempotency key** trong thời hạn đã công bố.

## 20. Batch bất đồng bộ: nhận trước, xử lý sau

Với lô lớn hoặc xử lý cần nhiều phút, giữ kết nối HTTP tới khi tất cả item hoàn tất có thể kém tin cậy. Một API có thể tiếp nhận job bất đồng bộ:

```http
POST /v1/batches
Content-Type: application/json
Idempotency-Key: import-2026-12-a
```

Phản hồi ví dụ:

```http
HTTP/1.1 202 Accepted
Location: /v1/batches/B-0901
Content-Type: application/json
```

```json
{
  "batchId": "B-0901",
  "status": "queued",
  "statusUrl": "/v1/batches/B-0901"
}
```

Sau đó:

```http
GET /v1/batches/B-0901
```

```json
{
  "batchId": "B-0901",
  "status": "running",
  "summary": {
    "received": 10000,
    "processed": 6000,
    "succeeded": 5900,
    "failed": 100
  }
}
```

### 20.1. Trạng thái job phải có ngữ nghĩa rõ

Một mô hình khả dĩ:

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    queued --> cancelled
    running --> completed
    running --> completed_with_errors
    running --> failed
    running --> cancelling
    cancelling --> cancelled
    cancelling --> completed_with_errors
    completed --> [*]
    completed_with_errors --> [*]
    failed --> [*]
    cancelled --> [*]
```

Đây là **state machine minh họa**. Một hệ thống khác có thể có tên trạng thái khác, nhưng phải công bố:

- Trạng thái terminal là những trạng thái nào?
- `completed` có nghĩa mọi item thành công hay chỉ mọi item đã được xử lý?
- `completed_with_errors` có được xem là hoàn tất để client không retry cả lô?
- `cancelled` có nghĩa các item đã commit được rollback hay không? Thường **không mặc định** như vậy.
- Làm sao lấy kết quả chi tiết của hàng chục nghìn item?
- Kết quả được giữ bao lâu, khi hết hạn API trả gì?
- Nếu worker restart, job có tiếp tục không và progress được đối soát ra sao?

### 20.2. Trả kết quả chi tiết cũng cần phân trang

Một batch 200.000 item có thể có 200.000 kết quả. Không nên bắt client tải một JSON chứa mọi kết quả chỉ để xem vài mục lỗi.

Có thể thiết kế:

```http
GET /v1/batches/B-0901/results?limit=100&cursor=...
```

Kết quả được phân trang với `clientItemId`, `status` và `error.code`. Điều này kết hợp **batch operation** với **pagination** mà không trộn ý nghĩa: batch là đơn vị xử lý; pagination là cách đọc log kết quả.

### 20.3. Progress phải đo được chứ không đoán

Nếu nhận 10.000 item và xử lý 6.000, có thể báo:

\[
\text{progress} = \frac{6.000}{10.000} \times 100\% = 60\%
\]

Nhưng **processed** phải được định nghĩa: đã validate, đã thử thực thi, hay đã commit/trả lỗi cuối cùng? Nếu một item retry nhiều lần, không được tăng `processed` mỗi lần thử khi chỉ có một item nghiệp vụ.

Một quy tắc tốt: `processed = succeeded + failed_final` đối với kết quả terminal từng item; các item đang retry vẫn là pending/running. Nếu có trạng thái skipped/cancelled, phải mở rộng cách tính sao cho tổng không bị trùng.

## 21. Tính đúng đắn theo nhiều lớp: một ví dụ tổng hợp

Một dịch vụ nhập dữ liệu hàng loạt từ file CSV, rồi cho quản trị viên xem danh sách lỗi.

Quy trình đề xuất:

```mermaid
flowchart TD
    A["Tải file / tạo batch"] --> B["Giới hạn byte và số item"]
    B --> C["Chia chunk / parse"]
    C --> D["Validate từng item"]
    D --> E{"Chính sách atomic?"}
    E -->|Có| F["Kiểm tra toàn lô + transaction"]
    E -->|Không| G["Xử lý độc lập có idempotency"]
    F --> H["Kết quả batch"]
    G --> H
    H --> I["Lưu kết quả có clientItemId"]
    I --> J["GET kết quả phân trang"]
    J --> K["UI hiển thị trang và lỗi"]
```

Các nguyên tắc:

1. **Dữ liệu chưa tin cậy** dừng ở ranh giới parse/validate.
2. **Chunking** giúp kiểm soát bộ nhớ/độ đồng thời, không quyết định atomicity.
3. **Batch contract** quyết định điều gì được commit khi một item lỗi.
4. **Idempotency** ngăn retry nhân đôi tác dụng phụ.
5. **Pagination** giúp tải một phần kết quả đã ghi nhận.
6. **Quan sát** cho biết kết quả có hoàn tất, lỗi nào cần sửa và trạng thái đọc có mới nhất không.

Đây là ví dụ cách các khái niệm phối hợp trong một API dữ liệu, không phải một chức năng đơn lẻ có thể “bật” lên để giải quyết mọi yêu cầu.

## 22. Data Oriented Programming: tách biểu diễn khỏi thực thi

Các hợp đồng về trang và batch phù hợp với tư duy lập trình lấy dữ liệu làm trung tâm:

- Dữ liệu có hình dạng và bất biến công bố.
- Các bước xử lý nhận giá trị hợp lệ và tạo giá trị mới hoặc kết quả lỗi tường minh.
- Trạng thái mutable được giới hạn ở nơi cần thiết: cursor server, transaction, queue, index, snapshot, bộ đệm.
- Phép biến đổi nghiệp vụ không cần biết dữ liệu được tải qua HTTP page, NDJSON hay chunk trong một worker.
- Các lớp hạ tầng quản lý I/O, retry và giao dịch, thay vì để callback ánh xạ lén thực hiện tác dụng phụ.

### 22.1. Một hàm biến đổi thuần không cần biết kích thước batch

```ts
type RawLine = Readonly<{
  quantity: number;
  unitPriceVnd: number;
}>;

type LineTotal = Readonly<{
  amountVnd: number;
}>;

function toLineTotal(line: RawLine): LineTotal {
  const amountVnd = line.quantity * line.unitPriceVnd;

  if (!Number.isSafeInteger(amountVnd) ||
      amountVnd < 0) {
    throw new RangeError("Thành tiền không hợp lệ");
  }

  return { amountVnd };
}

function transformChunk(
  lines: readonly RawLine[]
): LineTotal[] {
  return lines.map(toLineTotal);
}
```

`toLineTotal` không biết client tải trang thứ mấy, batch có bao nhiêu item hay kết quả có được ghi xuống DB hay không. Điều này giúp kiểm thử bằng dữ liệu nhỏ và tái sử dụng cho stream/batch phù hợp.

### 22.2. Không nhầm tính thuần với không có trạng thái

Pagination cursor, queue, kết quả job và index đều có trạng thái. Mục tiêu là **đặt trạng thái vào ranh giới có quyền sở hữu và vòng đời rõ**, không phải giả vờ hệ thống phân tán không có trạng thái.

Ví dụ một job cần lưu:

- Batch ID và idempotency key.
- Trạng thái tổng và từng item.
- Checkpoint đọc nguồn.
- Số lần retry.
- Mốc cursor và snapshot nếu có.
- Thời hạn lưu và dấu vết đối soát.

Các trạng thái này phục vụ độ tin cậy; phần transform thuần chỉ là một thành phần bên trong toàn bộ pipeline.

## 23. Bố trí bộ nhớ, locality, SoA, ECS và SIMD

Một API data-oriented có thể cần vừa chuyển dữ liệu qua mạng vừa tính toán số lượng lớn. Chọn bố trí dữ liệu theo **đường truy cập nóng**:

| Workload | Biểu diễn hợp lý để thử | Đánh đổi |
| --- | --- | --- |
| Trả JSON trang gồm 50 bản ghi đầy đủ | Mảng object/DTO | Dễ serialize; không nhất thiết tối ưu quét số |
| Tính tổng 10 triệu giá trị số | Typed array hoặc SoA sau validate | Chuyển đổi ban đầu, độ chính xác và bộ nhớ |
| Tra cứu một giao dịch theo ID | Index theo ID | Bộ nhớ và chi phí duy trì |
| Xử lý nhiều entity có component chung | ECS/archetype nếu workload phù hợp | Quản lý thêm/bớt component |
| Nhập nhiều item qua API | Chunk + batch có hợp đồng lỗi | Backpressure, idempotency, giao dịch |
| Vector hóa phép tính số đồng nhất | Bố trí liên tục và thuật toán phù hợp | Cần xác minh SIMD thực sự và sai số |

### 23.1. Page và chunk không nhất thiết cùng kích thước

Trang API là một đơn vị giao tiếp với client. Chunk trong tính toán có thể lớn hoặc nhỏ hơn:

```text
HTTP page = 100 bản ghi
   ↓
Validate / normalize
   ↓
Bộ đệm tính toán = 1.000 bản ghi (gom 10 trang)
   ↓
Phép quét SoA
   ↓
Kết quả được ghi theo lô 200 bản ghi
```

Kích thước 100, 1.000 và 200 là **ví dụ minh họa**. Cần đo overhead, latency, RAM, kích thước bản ghi và độ đồng thời để chọn con số thích hợp.

### 23.2. SoA và SIMD không thay thế hợp đồng API

Một mảng `Uint32Array` có thể quét rất nhanh, nhưng:

- Phải xác minh mọi số phù hợp miền của `Uint32` trước khi chuyển.
- Phải có mapping từ vị trí trong mảng về ID nghiệp vụ nếu cần báo lỗi từng item.
- Phải xử lý số phần tử còn lại khi độ dài không chia hết chiều rộng xử lý.
- Không được kết luận SIMD đã được dùng chỉ vì có typed array.
- Phải tính cả chi phí chuyển từ JSON thành mảng số và chuyển kết quả ngược.

Nếu batch có lỗi tại item 137, một buffer không lưu ánh xạ vị trí → `clientItemId` có thể khó đối soát. Tốc độ không đáng đổi lấy việc không biết item nào sai.

### 23.3. ECS và trang dữ liệu

Trong ECS, hệ thống có thể xử lý thành phần của nhiều entity theo các trang/chunk nội bộ, nhưng đó không phải pagination API HTTP. Entity có thể chuyển archetype khi thêm/bớt component, làm vị trí vật lý thay đổi. Nếu API trả danh sách entity theo vị trí vật lý mà không có định danh/thứ tự ổn định, client có thể thấy trùng/thiếu khi dữ liệu cập nhật.

Nên tách **khóa và ngữ nghĩa phân trang bên ngoài** khỏi **bố trí vật lý nội bộ**.

## 24. Đo hiệu năng của pagination, chunking và batch

Không thể kết luận “batch lớn hơn luôn nhanh hơn” hoặc “cursor luôn nhanh hơn offset” nếu chưa đo đúng workload.

### 24.1. Bộ dữ liệu thử nghiệm

Cần các hồ sơ:

- Tập nhỏ, trung bình và rất lớn.
- Bản ghi nhỏ và bản ghi lớn.
- Dữ liệu tương đối tĩnh và cập nhật liên tục.
- Bộ lọc chọn ít phần tử và bộ lọc trả phần lớn bảng.
- Khóa sắp xếp có giá trị trùng.
- ID tăng đều và dữ liệu nhiều shard/tenant.
- Batch hoàn toàn hợp lệ, một ít lỗi và nhiều lỗi.
- Batch có item cùng khóa, item trùng và trường hợp thiếu quyền.
- Nguồn đến đều và dồn đột ngột.

### 24.2. Các chỉ số cần đo

| Phạm vi | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Pagination | p50/p95/p99 latency theo độ sâu trang | Offset sâu có chậm không, cursor có ổn định không |
| Pagination | Rows scanned / query plan | DB đọc bao nhiêu hàng để trả `limit` hàng |
| Pagination | Duplicate/missing trong tình huống update | Độ đúng của hợp đồng nhất quán |
| Chunk | Peak heap/RSS | Có thực sự giảm bộ nhớ đỉnh không |
| Chunk | Queue depth / lag | Consumer có theo kịp producer không |
| Chunk | Time to first result | Chunk lớn có làm chậm phản hồi ban đầu không |
| Batch | Items/second, batches/second | Phân biệt đơn vị throughput |
| Batch | Item error rate theo code | Chất lượng dữ liệu và hành vi lỗi |
| Batch | Commit/rollback latency | Chi phí tính nguyên tử |
| Batch | Retry/dedupe hit rate | Idempotency và độ tin cậy |
| Batch | Time to terminal state | Job bất đồng bộ cần bao lâu để hoàn thành |
| Tổng thể | End-to-end latency và peak memory | Chi phí parse, validate, I/O, chuyển đổi |

### 24.3. Tránh benchmark sai

- Không đo cursor chỉ ở trang đầu rồi kết luận cho mọi độ sâu.
- Không so offset và keyset trên hai tập dữ liệu khác nhau.
- Không chỉ đo batch 100% thành công nếu sản xuất có nhiều lỗi.
- Không quên chi phí ký/giải mã cursor hoặc xây index.
- Không chỉ đo throughput mà quên p99, RAM và timeout.
- Không dùng mỗi một lần chạy rồi chọn thời gian nhanh nhất.
- Không giả định stream đã giảm RAM nếu kết quả vẫn được tích lũy toàn bộ trong mảng.
- Không bỏ qua chi phí retry/đối soát khi đánh giá partial success.

## 25. Kiểm thử hợp đồng và tình huống biên

### 25.1. Ma trận kiểm thử phân trang

| Ca | Đầu vào/tình huống | Điều phải kiểm chứng |
| --- | --- | --- |
| Trang đầu bình thường | `limit=2` trên 5 bản ghi | Trả 2 item, cursor hợp lệ |
| Trang cuối | Chỉ còn 1 item | `hasMore=false`, `nextCursor=null` |
| Tập rỗng | Không có kết quả | `items=[]`, không có trang tiếp |
| Limit bằng 0 | `limit=0` | Từ chối hoặc xử lý theo chính sách công bố |
| Limit quá lớn | `limit=100000` | Không cấp phát/tải không giới hạn |
| Cursor bị sửa | Token sai chữ ký/format | Từ chối, không chạy truy vấn |
| Cursor hết hạn | Token cũ | Mã lỗi rõ và cách bắt đầu lại |
| Đổi filter | Cursor cũ với filter mới | Từ chối hoặc bắt đầu mới theo hợp đồng |
| Sort có tie | Nhiều bản ghi trùng `createdAt` | Không bỏ sót nhờ tie-breaker |
| Xóa giữa hai trang | Xóa bản ghi cũ | Hành vi đúng mức consistency công bố |
| Thêm giữa hai trang | Thêm record mới | Hành vi đúng theo live/bounded/snapshot |
| Retry cùng cursor | Gọi lại request | Tính ổn định theo hợp đồng, không tự suy đoán |
| Nhiều tenant | Cursor tenant A ở tenant B | Không rò rỉ dữ liệu |

### 25.2. Ma trận kiểm thử batch

| Ca | Tình huống | Điều phải kiểm chứng |
| --- | --- | --- |
| Tất cả hợp lệ | 3 item độc lập | Kết quả từng item đầy đủ |
| Một item sai | Partial mode | Item hợp lệ có thể commit; item sai có lỗi |
| Một item sai | Atomic mode | Không item nào commit |
| Item trùng ID | Hai dòng có cùng `clientItemId` | Quy tắc trùng được thực thi |
| Timeout sau commit | Mất response | Retry không nhân đôi tác dụng phụ |
| Retry cùng key/cùng payload | Gửi lại request | Trả kết quả cũ hoặc job hiện có |
| Retry cùng key/payload khác | Đổi delta | Xung đột, không áp dụng |
| Không đủ quyền | Một item thuộc tenant khác | Không rò dữ liệu, không commit trái quyền |
| Batch quá lớn | 501 item nếu giới hạn 500 | Từ chối trước khi xử lý |
| Dữ liệu số sai | `delta="5"` hoặc `NaN` | Không được coi là số nguyên hợp lệ |
| Nhiều item cùng SKU | Delta cộng/trừ xen kẽ | Thứ tự/transaction theo hợp đồng |
| Job bị hủy | Một phần item đã commit | Không báo đã rollback nếu không đúng |
| Mất worker và tiếp tục | Restart giữa batch | Checkpoint/dedupe không nhân đôi item |
| Kết quả quá lớn | 100.000 kết quả | Endpoint results phân trang |
| Thử lại lỗi không thể sửa | SKU sai schema | Không retry vô hạn |

### 25.3. Kiểm thử tính chất

Với bộ dữ liệu bất biến có ID duy nhất và keyset đúng:

- Nối các trang từ trang đầu đến trang cuối phải tạo ra danh sách ID đúng thứ tự.
- Không có ID lặp nếu hợp đồng và giả định snapshot/append-only được giữ.
- Số phần tử mỗi trang không vượt `limit`.
- Cursor cuối cùng phải biểu diễn trạng thái kết thúc.
- Thay đổi kích thước trang (trong phạm vi cho phép) không làm thay đổi **tập kết quả** của cùng một snapshot.

Với batch partial có item độc lập:

- Mỗi `clientItemId` có một kết quả terminal theo hợp đồng.
- `succeeded + failed_final + skipped/cancelled = received` nếu tập trạng thái terminal đã được xác định.
- Không có item được báo thành công trước khi commit được xác nhận.
- Retry cùng khóa trong thời hạn không lặp tác dụng phụ.
- Không có bản ghi sai hợp đồng đi vào phép tính/ghi như bản ghi hợp lệ.

## 26. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng offset khi dữ liệu biến động mà cam kết không trùng/thiếu | Trang dịch chuyển, đọc sai | Keyset/snapshot và hợp đồng nhất quán |
| Sắp xếp theo timestamp không có tie-breaker | Bỏ sót bản ghi trùng timestamp | Ghép khóa sắp xếp duy nhất |
| Cursor chỉ là base64 không kiểm tra | Dễ sửa ngữ cảnh truy vấn, có thể rò thông tin | Opaque token bảo vệ integrity và authorization |
| Đổi filter nhưng vẫn dùng cursor cũ | Duyệt sai tập dữ liệu | Ràng buộc token với filter/sort |
| Coi high-water mark là snapshot tuyệt đối | Không phát hiện sửa/xóa bản ghi cũ | Dùng snapshot thực sự khi cần |
| Trả `totalCount` chính xác ở mọi request | Đếm tốn tài nguyên không cần thiết | Chỉ trả khi cần; phân biệt ước lượng |
| Lấy toàn bộ dữ liệu rồi mới chia chunk | Không giảm bộ nhớ nguồn | Đọc phân trang/stream từ storage |
| Nghĩ một chunk byte là một JSON object | Parse lỗi khi ranh giới cắt giữa token | Framing/streaming parser |
| Không giới hạn hàng đợi | RAM và latency tăng khi downstream chậm | Backpressure, bounded queue |
| Dùng batch nhưng không nói atomic hay partial | Client không biết trạng thái sau lỗi | Hợp đồng mode rõ |
| HTTP 200 nghĩa mọi item thành công | Bỏ sót lỗi từng mục | Kết quả item-level |
| Báo `succeeded` sau validation | Tưởng đã commit dù chưa ghi | Tách validation với transaction |
| Retry POST sau timeout mà không idempotency | Tăng/trừ dữ liệu hai lần | Request/item dedupe |
| Dùng vị trí trong batch làm định danh mãi mãi | Retry/reorder mất liên kết | `clientItemId` ổn định |
| Chạy mọi callback async song song vô hạn | Quá tải DB/API, tăng RAM | Giới hạn concurrency và chunk |
| Chỉ tối ưu vòng quét, bỏ chi phí parse/validate | Benchmark không phản ánh đầu cuối | Đo full pipeline |
| Chuyển typed array trước khi validate | Giá trị có thể bị cắt/tràn | Validate trước bố trí mới |
| Nhầm ECS chunk với trang HTTP | Phụ thuộc bố trí vật lý không ổn định | Dùng ID và cursor theo hợp đồng API |

## 27. Bài tập thực hành

### Bài 1 — Chọn offset hay keyset

Một trang quản trị cho phép nhảy tới trang thứ 20 trong bảng tương đối nhỏ. Một ứng dụng khác dùng infinite scroll trên 30 triệu sự kiện tăng liên tục. Đề xuất cách phân trang cho từng hệ thống và các yêu cầu nhất quán phải ghi rõ.

### Bài 2 — Tìm lỗi phân trang theo thời gian

Có các bản ghi:

```text
(id=1, createdAt=10:00)
(id=2, createdAt=10:00)
(id=3, createdAt=10:00)
(id=4, createdAt=10:01)
```

Trang đầu trả ID 1 và 2. Client dùng điều kiện `createdAt > 10:00` ở trang tiếp. Điều gì xảy ra? Viết điều kiện keyset đúng với cặp `(createdAt, id)`.

### Bài 3 — Phân biệt cutoff và snapshot

Một service dùng `snapshotMaxId=1000` rồi duyệt `id <= 1000`. Trong lúc duyệt, bản ghi ID 500 bị xóa và ID 600 đổi trạng thái. Nó có còn là snapshot của lần đọc ban đầu không? Muốn export chính xác trạng thái thời điểm đầu thì cần gì?

### Bài 4 — Tính lượng hàng đợi tăng

Producer tạo 8.000 bản ghi/giây, consumer xử lý 5.500 bản ghi/giây trong 2 phút. Nếu không backpressure và bỏ qua overhead, hàng đợi tăng bao nhiêu bản ghi? Nêu ít nhất ba cách ngăn tăng không giới hạn.

### Bài 5 — Atomic hay partial?

Một batch gồm hai điều chỉnh chuyển 10 sản phẩm từ kho A sang kho B. Batch khác gồm 100 thay đổi nhãn metadata không liên quan. Chọn atomic hay partial cho mỗi trường hợp và giải thích.

### Bài 6 — Retry an toàn

Client gửi batch tăng tồn kho, server commit xong nhưng response mất. Client gửi lại cùng payload. Thiết kế idempotency ở cấp request và cấp item như thế nào? Phải làm gì nếu cùng khóa được gửi với payload khác?

### Bài 7 — Phân loại kết quả job

Một job nhận 1.000 item, có 790 thành công, 160 thất bại cuối cùng và 50 vẫn retry. Có được báo `completed` không? Hãy đề xuất trường `summary` và điều kiện terminal phù hợp.

### Bài 8 — Test API kết quả phân trang

Một batch bất đồng bộ tạo 400.000 kết quả. Thiết kế endpoint đọc kết quả với `limit` và `cursor`. Nêu những trường nào cần trong response và vì sao `clientItemId` quan trọng hơn index mảng khi retry.

### Bài 9 — Thiết kế xử lý file lớn

Một file NDJSON có 20 GB dữ liệu. Hãy thiết kế pipeline đọc, kiểm soát byte, tách dòng, validate, gom chunk, xử lý và ghi kết quả. Nêu cách xử lý dòng bị chia qua nhiều byte-chunk, retry và checkpoint.

### Bài 10 — Đánh đổi DOP và hiệu năng

Một API trả trang gồm 100 DTO JSON, nhưng backend dùng SoA để chạy phép quét trên 2 triệu bản ghi. Cần đặt ranh giới chuyển đổi ở đâu và đo những khoản chi phí nào? Việc thêm ECS/SIMD có tự bảo đảm throughput API cao hơn không?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Bảng nhỏ có nhu cầu nhảy trang có thể dùng offset nếu dữ liệu tương đối ổn định hoặc chấp nhận thay đổi giữa trang. Infinite scroll trên tập rất lớn phù hợp keyset/cursor với thứ tự duy nhất, index và hợp đồng live/bounded/snapshot rõ ràng.

**Bài 2.** ID 3 có `createdAt=10:00` sẽ bị bỏ sót. Dùng điều kiện `createdAt > 10:00 OR (createdAt = 10:00 AND id > 2)`, sắp `ORDER BY createdAt ASC, id ASC`.

**Bài 3.** Không. High-water mark chỉ chặn ID mới lớn hơn 1000 trong các giả định thích hợp; sửa/xóa bản ghi cũ vẫn ảnh hưởng kết quả. Cần snapshot thực sự, phiên bản lưu trữ hoặc export job được xây từ trạng thái thời điểm được xác định.

**Bài 4.** Tăng `(8.000−5.500)×120=300.000` bản ghi. Có thể dùng bounded queue, điều tiết producer, scale consumer, chia partition, lưu queue bền vững hoặc chính sách từ chối có kiểm soát.

**Bài 5.** Chuyển kho có ràng buộc bảo toàn nên atomic. Các thay đổi metadata độc lập có thể partial nếu mỗi item có kết quả/ID và không làm phá bất biến giữa các item.

**Bài 6.** Server lưu `Idempotency-Key` và fingerprint payload cùng trạng thái/kết quả trong phạm vi tenant/endpoint; cùng key/payload trả kết quả đã ghi. Các item có `clientItemId`/commandId ổn định để tránh nhân đôi khi retry tập con. Cùng key nhưng payload khác cần từ chối xung đột.

**Bài 7.** Chưa hoàn tất vì còn 50 item retry. Có thể báo `status=running`, `received=1000`, `processedTerminal=950`, `succeeded=790`, `failedFinal=160`, `pendingOrRetrying=50`. Chỉ chuyển terminal khi mọi item được giải quyết theo chính sách, kể cả skipped/cancelled nếu có.

**Bài 8.** Có thể dùng `GET /v1/batches/{batchId}/results?limit=100&cursor=...` và trả `items` gồm `clientItemId`, `status`, `error.code` (nếu lỗi), cùng `nextCursor` và `hasMore`. ID giúp đối soát dù thay đổi thứ tự hoặc tách batch retry.

**Bài 9.** Đọc byte với giới hạn/bộ đệm, giải mã UTF-8 theo luồng, ghép các đoạn tới newline, giới hạn kích thước một dòng, parse/validate từng JSON value, chuyển thành model, xử lý chunk có backpressure, ghi kết quả/idempotency, lưu checkpoint sau commit. Khi restart phải tránh đọc lại và áp dụng tác dụng phụ trùng; có thể dùng khóa item và commit checkpoint phù hợp.

**Bài 10.** Giữ schema DTO bên ngoài độc lập layout nội bộ; chuyển JSON/DTO ↔ biểu diễn tính toán tại ranh giới có ownership. Đo parse, validate, conversion, quét, serialize, peak memory, GC, latency p95/p99, throughput và chi phí cập nhật. ECS/SIMD chỉ hữu ích nếu workload và cơ chế thực thi phù hợp, cần benchmark xác minh.

</details>

## 28. Bảng kiểm thiết kế trước khi phát hành

### Phân trang

- [ ] Có thứ tự được công bố và tie-breaker duy nhất.
- [ ] Có giới hạn `limit` (mặc định, min/max) và kiểm tra runtime.
- [ ] Token tiếp tục được xác thực và ràng buộc với filter/sort/tenant.
- [ ] Có định nghĩa trang rỗng và trạng thái kết thúc.
- [ ] Có hợp đồng nhất quán: live, bounded hoặc snapshot.
- [ ] Đã kiểm tra hành vi khi thêm/sửa/xóa trong lúc duyệt.
- [ ] `totalCount` có ngữ nghĩa chính xác hoặc được đánh dấu ước lượng.
- [ ] Có test cursor bị sửa, hết hạn và nhầm ngữ cảnh.

### Xử lý từng phần

- [ ] Có giới hạn kích thước chunk theo item/byte và độ đồng thời.
- [ ] Có backpressure/cancellation/timeout.
- [ ] Có framing đúng khi dữ liệu đến ở dạng byte stream.
- [ ] Không vô tình giữ toàn bộ đầu vào/đầu ra trong RAM.
- [ ] Có checkpoint và quy tắc thử lại nếu job dài.
- [ ] Có test lỗi giữa một chunk, giữa một record và khi consumer chậm.

### Batch API

- [ ] Có hợp đồng atomic hoặc partial rõ ràng theo thao tác.
- [ ] Mỗi item có định danh để đối soát.
- [ ] Có giới hạn số item và kích thước payload.
- [ ] Xác thực và kiểm tra quyền trước khi tạo tác dụng phụ.
- [ ] Không báo item succeeded trước khi commit xác nhận.
- [ ] Có cơ chế idempotency và retention được công bố.
- [ ] Có trạng thái unknown/running/terminal cho xử lý bất đồng bộ.
- [ ] Lỗi từng item có `code`, `message` và `retryable` khi phù hợp.
- [ ] Retry có giới hạn, backoff và tôn trọng điều tiết tải.
- [ ] Kết quả batch lớn có cách đọc phân trang.
- [ ] Có giám sát số lỗi, duplicate, queue lag và kết quả cuối cùng.

## 29. Thuật ngữ và kết luận

- **Pagination / phân trang:** trả một đoạn của tập kết quả truy vấn theo hợp đồng vị trí và thứ tự.
- **Offset:** số phần tử bỏ qua trước khi lấy một trang.
- **Keyset pagination:** chọn trang tiếp dựa vào khóa của phần tử cuối đã đọc.
- **Cursor:** dấu mốc tiếp tục được client gửi lại, thường opaque và ràng buộc ngữ cảnh.
- **Stable order / tie-breaker:** thứ tự xác định đủ rõ, không bỏ sót các phần tử có giá trị sắp xếp trùng.
- **Snapshot:** trạng thái dữ liệu ở một phiên bản logic có thể được đọc nhất quán.
- **High-water mark:** dấu giới hạn dữ liệu, không tự tương đương snapshot.
- **Chunk:** đoạn dữ liệu dùng để giới hạn tài nguyên hoặc điều phối xử lý.
- **Streaming:** xử lý dữ liệu đến dần mà không cần giữ toàn bộ nội dung trong RAM.
- **Backpressure:** cơ chế điều tiết producer khi consumer không theo kịp.
- **Batch operation:** một request hoặc job mang nhiều thao tác nghiệp vụ.
- **Atomic batch:** toàn bộ thao tác được commit hoặc không thao tác nào được commit.
- **Partial success:** một số item thành công, item khác thất bại theo hợp đồng.
- **Idempotency:** cùng một lệnh lặp lại không tạo thêm tác dụng phụ ngoài kết quả được công bố.
- **Retry:** thử thực hiện lại khi thất bại hoặc không nhận được kết quả xác nhận.
- **Checkpoint:** trạng thái tiến độ có thể dùng tiếp tục sau gián đoạn.
- **Dead-letter/quarantine:** nơi giữ thông điệp không thể xử lý an toàn.
- **AoS/SoA:** cách bố trí dữ liệu theo bản ghi hoặc các cột trường.
- **ECS:** cách tổ chức Entity–Component–System theo tập component và system xử lý.
- **SIMD:** cơ chế một chỉ thị thao tác trên nhiều phần tử, phải được xác minh trong runtime.

**Kết luận:** Phân trang, xử lý từng phần và batch API đều là cách điều phối dữ liệu, nhưng giải quyết các vấn đề khác nhau. Phân trang cần thứ tự và hợp đồng tiếp tục; chunking cần giới hạn tài nguyên và backpressure; batch operation cần atomicity, trạng thái từng mục và idempotency. Trong Data Oriented Programming, hãy tách các hợp đồng ấy khỏi logic biến đổi, giữ bất biến và quyền sở hữu rõ ràng, rồi tối ưu bộ nhớ hoặc xử lý theo lô dựa trên workload cùng kết quả đo được — không đánh đổi tính đúng đắn để lấy tốc độ.
