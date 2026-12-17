# Thiết kế phân trang, lọc, sắp xếp và truy vấn danh sách

> **Trọng tâm bài học:** Thiết kế API danh sách có ngữ nghĩa lọc rõ ràng, thứ tự đầy đủ và cơ chế phân trang phù hợp với cách dữ liệu thay đổi. **Nguyên tắc cốt lõi:** Áp dụng quyền truy cập trước phân trang, bind giá trị truy vấn và tạo điểm tiếp tục từ mục cuối thực sự trả về, đồng thời không hứa tính nhất quán vượt quá khả năng của cơ sở dữ liệu.

## Mục tiêu học tập

- Phân biệt offset, cursor và keyset để chọn cơ chế phù hợp với nhảy trang hoặc duyệt tiếp.
- Thiết kế hợp đồng cho tham số lặp, bộ lọc kết hợp, trường sắp xếp và các giới hạn đầu vào.
- Xây dựng điều kiện keyset có khóa phân xử duy nhất và tính đúng `has_more`, `next_cursor`.
- Triển khai lớp truy vấn Python dùng bind parameter, danh sách trường cho phép và phạm vi tổ chức bắt buộc.
- Kiểm chứng hành vi khi trùng thời điểm, thay đổi dữ liệu, cursor sai và dữ liệu thuộc nhiều tổ chức.

Một API danh sách không chỉ là câu lệnh `SELECT` trả về nhiều dòng. Nó là hợp đồng cho cách ứng dụng tìm dữ liệu, xác định thứ tự, lấy trang tiếp theo và giữ chi phí truy vấn trong giới hạn. Hợp đồng thiếu rõ ràng thường gây lỗi khó nhận ra: cùng một bản ghi xuất hiện ở hai trang, bộ lọc bị bỏ qua, số lượng tổng tiết lộ dữ liệu không được phép xem, hoặc một yêu cầu hợp lệ làm máy chủ đọc hàng triệu dòng.

Trong ứng dụng Python, nên tách ba phần: lớp HTTP đọc và kiểm tra tham số; lớp dịch vụ áp dụng quyền truy cập cùng quy tắc nghiệp vụ; lớp truy vấn chuyển đặc tả đã kiểm tra thành câu lệnh cơ sở dữ liệu. Cách chia này dùng được cho dịch vụ web WSGI hoặc ASGI, đồng thời cho phép công cụ dòng lệnh và tác vụ nền tái sử dụng cùng logic tìm kiếm mà không phải giả lập một yêu cầu HTTP.

Bài học dùng danh sách công việc để thiết kế đầy đủ bộ lọc, thứ tự và hai cách phân trang phổ biến. Mục tiêu là chọn được hợp đồng phù hợp với cách người dùng duyệt dữ liệu, không phải thêm mọi kiểu tham số vào một endpoint.

## 1. Bắt đầu từ hợp đồng truy vấn

Giả sử ứng dụng có tài nguyên công việc với những trường sau:

| Trường | Ý nghĩa | Đặc điểm liên quan đến truy vấn |
|---|---|---|
| `id` | Mã công việc | Số nguyên duy nhất, không đổi |
| `tenant_id` | Tổ chức sở hữu | Luôn lấy từ ngữ cảnh xác thực, không tin giá trị do client gửi |
| `project_id` | Dự án | Có thể lọc theo một dự án |
| `title` | Tiêu đề | Có thể sắp xếp, cần quy định cách đối chiếu chuỗi |
| `status` | Trạng thái | Chỉ nhận `open`, `blocked`, `done` |
| `created_at` | Thời điểm tạo | Không rỗng, không thay đổi sau khi tạo |

Một yêu cầu dành cho màn hình quản trị có thể là:

```http
GET /v1/tasks?project_id=12&status=open&status=blocked&sort=-created_at&limit=20&offset=0
```

Đọc yêu cầu này thành câu nghiệp vụ trước khi viết SQL:

> Trong các công việc mà người đang đăng nhập được phép xem, lấy công việc thuộc dự án 12, có trạng thái open hoặc blocked, mới tạo trước; trả tối đa 20 mục sau khi bỏ qua 0 mục.

Đặc tả tối thiểu cần quyết định:

| Tham số | Hợp đồng ví dụ |
|---|---|
| `project_id` | Không bắt buộc; nếu có phải là số nguyên dương |
| `status` | Có thể lặp; các giá trị cùng trường được nối bằng OR |
| `sort` | Chỉ nhận `-created_at`, `created_at` hoặc `title`; mặc định `-created_at` |
| `limit` | Số nguyên từ 1 đến 100; mặc định 20 |
| `offset` | Số nguyên từ 0 đến 10.000; mặc định 0 trong chế độ offset |
| `cursor` | Token tiếp tục do máy chủ phát hành, chỉ dùng trong chế độ cursor |

Giới hạn 100 và 10.000 là lựa chọn minh họa. Sản phẩm thực tế phải chọn theo kích thước bản ghi, thời gian đáp ứng và ngân sách cơ sở dữ liệu. Khi client vượt giới hạn, hợp đồng ở đây trả lỗi thay vì âm thầm đổi giá trị. Không để tài liệu nói tối đa 100 nhưng máy chủ vẫn chấp nhận một triệu.

Nên chọn một cơ chế phân trang mặc định cho từng endpoint. Nếu API hỗ trợ cả offset và cursor, phải có quy tắc chọn chế độ rõ ràng và từ chối yêu cầu gửi đồng thời hai loại. Không để client đoán cơ chế qua hình dạng phản hồi.

## 2. Lọc dữ liệu: ngữ nghĩa phải rõ hơn cú pháp

### 2.1. Quy định AND, OR và tham số lặp

Với hợp đồng trên:

```text
project_id=12&status=open&status=blocked
```

tương ứng với:

```sql
project_id = 12 AND status IN ('open', 'blocked')
```

Các giá trị trong cùng bộ lọc `status` nối bằng OR; các trường khác nhau nối bằng AND. Không tự hiểu `status=open,blocked` giống hai tham số lặp nếu API chưa định nghĩa cú pháp dấu phẩy.

Những chi tiết nhỏ cũng phải có câu trả lời:

- Không truyền `status`: không giới hạn theo trạng thái.
- Truyền `status=`: lỗi giá trị rỗng, không coi như không truyền.
- Truyền trạng thái không có trong tập cho phép: lỗi, không bỏ qua âm thầm.
- Trùng `status=open&status=open`: có thể chuẩn hóa thành một giá trị vì ngữ nghĩa là tập hợp.
- Trùng tham số chỉ nhận một giá trị như `limit=10&limit=90`: từ chối thay vì tùy framework chọn giá trị đầu hoặc cuối.
- Tham số không được hỗ trợ như `statsu=open`: nên trả lỗi để client phát hiện lỗi chính tả.

Lớp HTTP cần đọc được toàn bộ giá trị của tham số lặp. Chuyển sớm query string thành một dictionary chỉ giữ một giá trị có thể làm mất một phần bộ lọc.

### 2.2. Khoảng thời gian và giá trị rỗng

Nếu bổ sung bộ lọc thời gian, dạng nửa kín thường dễ ghép các khoảng liên tiếp:

```text
created_from=2025-01-01T00:00:00Z
created_before=2025-02-01T00:00:00Z
```

Nghĩa là:

```sql
created_at >= :created_from AND created_at < :created_before
```

Tháng kế tiếp có thể bắt đầu đúng tại mốc kết thúc mà không cần đoán “giây cuối cùng” hay độ chính xác phần thập phân. Kiểm tra mốc bắt đầu nhỏ hơn mốc kết thúc; yêu cầu múi giờ rõ ràng và chuẩn hóa trước khi truy vấn. Không so sánh chuỗi thời gian có nhiều độ dài hoặc nhiều độ lệch múi giờ như thể chúng luôn có thứ tự thời gian giống thứ tự từ điển.

Phân biệt ba trường hợp: tham số vắng mặt, chuỗi rỗng và yêu cầu tìm giá trị `NULL`. Nếu trường nghiệp vụ cho phép rỗng, có thể dùng một tham số riêng như `assignee_is_null=true`. Không tự dùng chuỗi `null` để biểu thị mọi loại giá trị rỗng.

### 2.3. Bộ lọc không được thay thế phạm vi phân quyền

Phạm vi truy cập phải là điều kiện bắt buộc, đứng ngoài quyền lựa chọn của client:

```sql
WHERE tenant_id = :authenticated_tenant
  AND project_id = :project_id
  AND status IN (:status_1, :status_2)
```

Không lấy `tenant_id` trực tiếp từ query string rồi dùng làm căn cứ duy nhất để đọc dữ liệu. Nếu hệ thống có phân quyền ở mức dự án hoặc từng bản ghi, bổ sung điều kiện quyền tương ứng trước phân trang. Ví dụ chỉ lọc theo tổ chức trong bài không thay thế toàn bộ mô hình phân quyền của sản phẩm.

Không lấy một trang rộng từ cơ sở dữ liệu rồi loại các mục không có quyền trong Python. Cách đó vừa lãng phí vừa làm sai kích thước trang, `has_more` và tổng số mục. Đếm, tìm kiếm và tạo cursor đều phải dùng cùng phạm vi truy cập.

## 3. Sắp xếp: tạo ra một thứ tự đầy đủ

`ORDER BY created_at DESC` chưa đủ để phân trang ổn định. Nhiều công việc có thể có cùng thời điểm tạo. Cơ sở dữ liệu không có nghĩa vụ giữ nguyên thứ tự giữa các dòng bằng nhau trên mọi lần thực thi.

Thêm khóa phân xử duy nhất:

```sql
ORDER BY created_at DESC, id DESC
```

Hợp đồng công khai có thể cho phép `sort=-created_at`, còn máy chủ tự bổ sung `id DESC`. Với `sort=created_at`, dùng `created_at ASC, id ASC`. Với `sort=title`, có thể dùng `title ASC, id ASC`.

Một danh sách có thứ tự đầy đủ giúp xác định chính xác điểm tiếp tục. Nó không tự tạo ảnh chụp dữ liệu bất biến. Nếu dữ liệu thay đổi giữa các yêu cầu, tập kết quả vẫn có thể thay đổi.

### Danh sách trường cho phép

Không ghép trực tiếp giá trị `sort` vào SQL:

```python
# Không dùng: client điều khiển một phần cú pháp SQL.
sql = f"SELECT * FROM tasks ORDER BY {raw_sort}"
```

Giá trị bộ lọc cần bind bằng tham số. Tên cột và chiều sắp xếp nên lấy từ bảng ánh xạ do máy chủ định nghĩa:

```python
SORT_SQL = {
    "-created_at": "created_at DESC, id DESC",
    "created_at": "created_at ASC, id ASC",
    "title": "title ASC, id ASC",
}
```

Chỉ nội dung trong bảng ánh xạ mới được đưa vào `ORDER BY`. Placeholder dành cho giá trị không biến một tên cột tùy ý thành cú pháp sắp xếp an toàn.

Nếu hỗ trợ nhiều trường, phải quy định số trường tối đa, trường được phép lặp hay không, và cách thêm khóa phân xử. Không cho phép mọi cột chỉ vì chúng tồn tại trong bảng.

### Chuỗi và NULL

Sắp xếp theo tiêu đề cần thống nhất collation: phân biệt hoa thường hay không, xử lý dấu tiếng Việt như thế nào. Phân trang bằng cursor phải dùng cùng quy tắc đối chiếu với câu lệnh sắp xếp, không so sánh chuỗi theo quy tắc khác trong Python.

Với trường có thể `NULL`, quy định rõ `NULL` đứng đầu hay cuối. Biểu thức tiếp tục cũng phải xử lý nhóm `NULL`, vì phép so sánh thông thường với `NULL` không trả về đúng hoặc sai như so sánh hai giá trị có dữ liệu. Ví dụ chính của bài cố ý dùng `created_at` và `id` không rỗng để tập trung vào cơ chế phân trang.

## 4. Offset pagination: đơn giản, nhưng vị trí có thể dịch chuyển

Offset pagination bỏ qua một số dòng rồi lấy một lượng giới hạn:

```sql
SELECT id, project_id, title, status, created_at
FROM tasks
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :fetch_limit OFFSET :offset;
```

Với giao diện đánh số trang bắt đầu từ 1:

```text
limit = page_size
offset = (page - 1) × page_size
```

Phải kiểm tra `page >= 1`, giới hạn kích thước trang và không đồng thời nhận cả `page` lẫn `offset` nếu chưa có quy tắc ưu tiên.

### 4.1. Vì sao trang có thể lặp hoặc bỏ sót?

Giả sử dữ liệu đang được sắp theo mã giảm dần để minh họa:

```text
Ban đầu: 105, 104, 103, 102, 101
Trang 1, limit=2, offset=0: 105, 104
```

Một mục 106 được thêm vào đầu danh sách trước yêu cầu tiếp theo:

```text
Hiện tại: 106, 105, 104, 103, 102, 101
Trang 2, limit=2, offset=2: 104, 103
```

Mục 104 bị lặp vì offset chỉ mô tả số dòng cần bỏ qua, không mô tả điểm đã đọc. Nếu một mục phía trước bị xóa, một mục chưa đọc có thể bị bỏ sót theo cách tương tự.

### 4.2. Chi phí trang sâu

Cơ sở dữ liệu thường vẫn phải xử lý các mục bị bỏ qua để đi tới offset. Chỉ trả 20 dòng không có nghĩa là chỉ đọc 20 dòng. Chỉ mục phù hợp giúp ích nhưng không làm mọi offset sâu trở thành truy vấn chi phí cố định.

Offset phù hợp khi:

- Tập dữ liệu nhỏ hoặc bị giới hạn rõ ràng.
- Người dùng cần nhảy đến trang số cụ thể.
- Dữ liệu ít thay đổi và sản phẩm chấp nhận độ dịch chuyển giữa các trang.

Nếu người dùng cần xuất toàn bộ một tập rất lớn, nên thiết kế tác vụ xuất riêng, có giới hạn và cơ chế nhất quán phù hợp, thay vì tăng `limit` vô hạn hoặc chạy qua hàng nghìn trang sâu trong một yêu cầu web.

## 5. Cursor và keyset pagination

Cursor là token cho biết cách tiếp tục danh sách. Keyset là kỹ thuật truy vấn tiếp từ các giá trị khóa sắp xếp. Hai khái niệm không đồng nhất: token có thể chỉ bọc một offset. Thiết kế dưới đây dùng cursor chứa điểm tiếp tục keyset.

Với thứ tự:

```sql
ORDER BY created_at DESC, id DESC
```

giả sử mục cuối trang vừa trả có:

```text
created_at = 2025-01-20T08:30:00.000000Z
id = 104
```

Trang kế tiếp dùng điều kiện:

```sql
AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
)
ORDER BY created_at DESC, id DESC
LIMIT :fetch_limit;
```

Nhánh thứ nhất lấy các thời điểm cũ hơn. Nhánh thứ hai lấy những mục còn lại trong cùng thời điểm. Nếu chỉ lưu `created_at`, các mục trùng thời điểm có thể bị bỏ sót.

Với cả hai khóa tăng dần, đổi các dấu `<` thành `>`. Với chiều sắp xếp hỗn hợp, phải xây dựng điều kiện theo từng khóa. Ví dụ `score DESC, id ASC` tiếp tục bằng:

```sql
score < :last_score
OR (score = :last_score AND id > :last_id)
```

Không đổi tất cả dấu so sánh theo một quy tắc chung khi các khóa có chiều khác nhau.

### 5.1. Lấy dư một mục để biết còn trang hay không

Để trả tối đa `limit` mục:

1. Truy vấn `limit + 1` mục.
2. Nếu nhận nhiều hơn `limit`, đặt `has_more=true`.
3. Chỉ trả `limit` mục đầu.
4. Nếu còn trang, tạo cursor từ **mục cuối thực sự được trả**, không phải mục dư.

Ví dụ truy vấn nhận `[105, 104, 103]` với `limit=2`: trả `[105, 104]` và tạo cursor từ 104. Nếu tạo cursor từ 103, mục 103 sẽ bị bỏ qua.

Nếu không còn trang, `next_cursor` là `null`. Danh sách rỗng cũng là kết quả thành công, không phải lỗi không tìm thấy tài nguyên.

### 5.2. Cursor có thể tiếp tục sau khi bản ghi cuối bị xóa

Cursor lưu giá trị các khóa nên không nhất thiết phải tìm lại bản ghi có `id=104`. Nếu bản ghi đó đã bị xóa, điều kiện tiếp tục vẫn có ý nghĩa. Một thiết kế chỉ lưu ID rồi truy vấn lại thời điểm tạo sẽ gặp khó khăn nếu bản ghi mốc không còn tồn tại.

### 5.3. Những điều cursor không hứa hẹn

Keyset giảm tác động của việc chèn mới trước vị trí đã đọc và tránh chi phí bỏ qua offset sâu khi có kế hoạch truy vấn phù hợp. Tuy nhiên:

- Nếu khóa sắp xếp thay đổi, một mục có thể di chuyển qua ranh giới đã đọc.
- Nếu trạng thái thay đổi, mục có thể gia nhập hoặc rời khỏi bộ lọc.
- Bản ghi mới có khóa nằm phía sau cursor vẫn có thể xuất hiện ở trang sau.
- Quyền truy cập thay đổi cũng có thể làm tập kết quả khác đi.

Vì thế, `created_at` bất biến phù hợp hơn `updated_at` cho luồng duyệt cần hạn chế dịch chuyển. Dù dùng khóa bất biến, các yêu cầu độc lập vẫn không tạo ra một ảnh chụp duy nhất. Nếu cần xuất báo cáo không thiếu, không lặp theo một mốc dữ liệu chính xác, phải có thiết kế snapshot, dữ liệu được vật hóa hoặc cơ chế tương đương. Không giữ một transaction cơ sở dữ liệu mở xuyên qua thời gian người dùng suy nghĩ giữa hai trang.

## 6. Thiết kế token cursor như một phần của giao thức

Client nên coi cursor là một chuỗi không cần hiểu cấu trúc. Không yêu cầu client tự giải mã rồi chỉnh giá trị để đi tiếp.

Payload minh họa trước khi mã hóa:

```json
{
  "v": 1,
  "query_fingerprint": "<dau-van-tay-cua-truy-van-da-chuan-hoa>",
  "after": ["2025-01-20T08:30:00.000000Z", 104],
  "expires_at": 1737450000
}
```

`expires_at` trong ví dụ là thời điểm hết hạn theo Unix time, không phải thời gian lưu tối thiểu. Hạn dùng thực tế phụ thuộc sản phẩm.

Dấu vân tay truy vấn nên bao gồm:

- Tài nguyên và phiên bản ngữ nghĩa truy vấn.
- Phạm vi tổ chức/người dùng thích hợp với mô hình phân quyền.
- Bộ lọc sau chuẩn hóa, bao gồm các giá trị mặc định có ảnh hưởng.
- Toàn bộ thứ tự sắp xếp, kể cả khóa phân xử.
- Mốc snapshot hoặc mốc giới hạn dữ liệu nếu cơ chế có dùng chúng.

Hai tập trạng thái `open,blocked` và `blocked,open` nên có cùng biểu diễn chuẩn nếu thứ tự của chúng không có ý nghĩa. Một chuỗi JSON tùy thứ tự khóa không phải nền tảng tốt để so khớp nếu hai phía không thống nhất cách tuần tự hóa.

Có thể cho phép đổi `limit` giữa các trang nếu cursor không ràng buộc kích thước trang và giới hạn mới vẫn hợp lệ. Cũng có thể cố định kích thước trang trong token. Chọn một cách và ghi vào hợp đồng.

### Bảo vệ tính toàn vẹn, không nhầm với mã hóa bí mật

Base64 chỉ là biểu diễn dữ liệu. Nó không ngăn client sửa điểm tiếp tục hoặc phạm vi truy vấn. Một cách triển khai là ký payload bằng HMAC với khóa bí mật phía máy chủ; một cách khác là phát token ngẫu nhiên rồi lưu trạng thái ở máy chủ.

Luồng xử lý token có chữ ký; chữ ký được xác minh trên dữ liệu đã ký trước khi tin vào nội dung payload:

```mermaid
flowchart TD
    A["Kiểm tra độ dài và định dạng token"] -->|Đạt| B["Xác minh chữ ký bằng so sánh an toàn theo thời gian"]
    B -->|Đạt| C["Kiểm tra cấu trúc payload, phiên bản và hạn dùng"]
    C -->|Đạt| D["Chuẩn hóa truy vấn cùng phạm vi truy cập hiện tại"]
    D --> E["So khớp dấu vân tay truy vấn"]
    E -->|Khớp| F["Kiểm tra kiểu và miền giá trị của khóa after"]
    F -->|Đạt| G["Dựng truy vấn từ danh sách trường cho phép"]
    G --> H["Bind giá trị và lấy tối đa limit cộng một mục"]
    A -->|Sai| R["Trả lỗi có kiểm soát, không truy vấn danh sách"]
    B -->|Sai| R
    C -->|Sai| R
    E -->|Không khớp| R
    F -->|Sai| R
```

Giới hạn kích thước trước khi xử lý token để tránh nhận payload không giới hạn. Token hết hạn, sai chữ ký hoặc dùng với bộ lọc khác phải tạo lỗi có kiểm soát, không được lặng lẽ quay lại trang đầu. Khi đổi định dạng token hoặc xoay khóa ký, có chiến lược phiên bản và thời gian chuyển tiếp rõ ràng.

Chữ ký không giấu nội dung payload. Không đưa bí mật vào token chỉ vì nó trông khó đọc. Nếu cần giữ bí mật nội dung, chọn thiết kế mã hóa có xác thực hoặc token tham chiếu phía máy chủ phù hợp. Dù token hợp lệ, máy chủ vẫn phải kiểm tra quyền ở từng yêu cầu; token không phải giấy phép truy cập.

## 7. Sản phẩm mẫu: truy vấn có kiểm soát với sqlite3

Ví dụ sau tập trung vào lớp truy vấn, dùng thư viện chuẩn Python để không gắn thiết kế với một web framework. Hai hàm phân trang là hai cách triển khai để lựa chọn, không phải yêu cầu mở đồng thời mọi chế độ cho client.

Lược đồ minh họa:

```sql
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    project_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'blocked', 'done')),
    created_at TEXT NOT NULL
);

CREATE INDEX idx_tasks_tenant_created_id
ON tasks (tenant_id, created_at DESC, id DESC);
```

Trong ví dụ SQLite này, mọi `created_at` phải được ghi cùng định dạng UTC có độ rộng cố định `YYYY-MM-DDTHH:MM:SS.ffffffZ`, để thứ tự chuỗi khớp thứ tự thời gian. Ràng buộc định dạng cần được thực thi tại đường ghi dữ liệu; khai báo `TEXT NOT NULL` tự nó không đảm bảo điều đó. Hệ quản trị có kiểu thời gian riêng nên dùng kiểu phù hợp và quy tắc múi giờ thống nhất.

Lớp HTTP đã chuyển số nguyên, giữ các giá trị `status` lặp và từ chối tham số không được hỗ trợ. Lớp truy vấn vẫn bảo vệ các bất biến quan trọng:

```python
import sqlite3

ALLOWED_STATUSES = frozenset({"open", "blocked", "done"})
SORT_SQL = {
    "-created_at": "created_at DESC, id DESC",
    "created_at": "created_at ASC, id ASC",
    "title": "title ASC, id ASC",
}
COLUMNS = "id, project_id, title, status, created_at"


def require_int(name: str, value: int, minimum: int, maximum: int) -> None:
    # bool là lớp con của int trong Python, nhưng không hợp lệ ở đây.
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer in [{minimum}, {maximum}]")


def base_filter(
    tenant_id: int,
    project_id: int | None,
    statuses: tuple[str, ...],
) -> tuple[list[str], list[object]]:
    require_int("tenant_id", tenant_id, 1, 2**63 - 1)
    if not isinstance(statuses, tuple) or len(statuses) > 20:
        raise ValueError("invalid status collection")
    if any(not isinstance(s, str) or s not in ALLOWED_STATUSES for s in statuses):
        raise ValueError("unsupported status")

    # tenant_id phải đến từ ngữ cảnh đã xác thực, không từ query string.
    clauses = ["tenant_id = ?"]
    params: list[object] = [tenant_id]

    if project_id is not None:
        require_int("project_id", project_id, 1, 2**63 - 1)
        clauses.append("project_id = ?")
        params.append(project_id)

    values = sorted(set(statuses))
    if values:
        placeholders = ", ".join("?" for _ in values)
        clauses.append(f"status IN ({placeholders})")
        params.extend(values)

    return clauses, params


def list_tasks_offset(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    project_id: int | None = None,
    statuses: tuple[str, ...] = (),
    sort: str = "-created_at",
    limit: int = 20,
    offset: int = 0,
) -> dict:
    require_int("limit", limit, 1, 100)
    require_int("offset", offset, 0, 10_000)
    if not isinstance(sort, str) or sort not in SORT_SQL:
        raise ValueError("unsupported sort")

    clauses, params = base_filter(tenant_id, project_id, statuses)
    sql = (
        f"SELECT {COLUMNS} FROM tasks "
        f"WHERE {' AND '.join(clauses)} "
        f"ORDER BY {SORT_SQL[sort]} LIMIT ? OFFSET ?"
    )
    rows = conn.execute(sql, [*params, limit + 1, offset]).fetchall()
    has_more = len(rows) > limit
    items = [dict(row) for row in rows[:limit]]
    return {
        "items": items,
        "page": {
            "limit": limit,
            "offset": offset,
            "has_more": has_more,
        },
    }
```

Kết nối dùng bởi ví dụ cần cấu hình `Row` để chuyển mỗi dòng thành dictionary:

```python
conn = sqlite3.connect("app.db")
conn.row_factory = sqlite3.Row
try:
    result = list_tasks_offset(
        conn,
        tenant_id=7,  # Ví dụ: lấy từ người dùng đã xác thực.
        project_id=12,
        statuses=("open", "blocked"),
        sort="-created_at",
        limit=20,
        offset=0,
    )
finally:
    conn.close()
```

Đây là ví dụ gọi lớp truy vấn, không phải hướng dẫn mở một kết nối mới ở mọi nơi trong ứng dụng. Dịch vụ thực tế cần quản lý vòng đời kết nối và transaction theo kiến trúc đã chọn. Dùng hàm truy cập dữ liệu đồng bộ này trực tiếp trong một vòng lặp sự kiện ASGI có thể chặn vòng lặp; lớp tích hợp phải dùng cơ chế thực thi phù hợp hoặc driver bất đồng bộ.

Các chuỗi được chèn bằng f-string trong câu SQL ở trên đều do chương trình tạo: danh sách cột cố định, các mệnh đề cố định, số lượng placeholder và giá trị ánh xạ sắp xếp. Giá trị do client cung cấp luôn nằm trong danh sách tham số bind. Không mở rộng ví dụ bằng cách chèn một đoạn `where` tùy ý do client gửi.

### Bản keyset cho thứ tự mới nhất trước

Hàm dưới đây chỉ hỗ trợ một thứ tự cố định. `after` là dữ liệu nội bộ đã được lớp giải mã cursor xác minh chữ ký, phiên bản, hạn dùng, dấu vân tay truy vấn và định dạng thời gian. Không nối trực tiếp giá trị query string vào `after`.

```python
def list_tasks_newest(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    project_id: int | None = None,
    statuses: tuple[str, ...] = (),
    limit: int = 20,
    after: tuple[str, int] | None = None,
) -> dict:
    require_int("limit", limit, 1, 100)
    clauses, params = base_filter(tenant_id, project_id, statuses)

    if after is not None:
        if not isinstance(after, tuple) or len(after) != 2:
            raise ValueError("invalid continuation key")
        last_created_at, last_id = after
        if not isinstance(last_created_at, str) or not last_created_at:
            raise ValueError("invalid continuation timestamp")
        require_int("last_id", last_id, 1, 2**63 - 1)
        clauses.append(
            "(created_at < ? OR (created_at = ? AND id < ?))"
        )
        params.extend([last_created_at, last_created_at, last_id])

    sql = (
        f"SELECT {COLUMNS} FROM tasks "
        f"WHERE {' AND '.join(clauses)} "
        "ORDER BY created_at DESC, id DESC LIMIT ?"
    )
    rows = conn.execute(sql, [*params, limit + 1]).fetchall()
    has_more = len(rows) > limit
    visible_rows = rows[:limit]
    items = [dict(row) for row in visible_rows]

    # Chỉ trả nội bộ cho lớp dịch vụ ký token, không trả tuple này làm cursor công khai.
    next_after = None
    if has_more:
        last = visible_rows[-1]
        next_after = (last["created_at"], last["id"])

    return {
        "items": items,
        "has_more": has_more,
        "next_after": next_after,
    }
```

Phần xác minh cursor không được thay bằng việc chỉ kiểm tra tuple có hai phần tử. Kiểm tra kiểu trong hàm là lớp bảo vệ bổ sung; xác thực token và so khớp truy vấn nằm ở lớp dịch vụ. Khi nhận một cursor không hợp lệ, endpoint dừng trước khi thực thi câu truy vấn danh sách.

### Kịch bản đầu-cuối và đầu ra

Màn hình công việc của tổ chức 7 cần duyệt dự án 12, chỉ lấy trạng thái `open` hoặc `blocked`, mới nhất trước, hai mục mỗi trang. Có năm mục phù hợp mang ID 31 đến 27; hai mục khác cố ý thuộc tổ chức khác hoặc trạng thái `done` để kiểm tra phạm vi lọc. Sản phẩm mẫu hoàn chỉnh ở đây là một chương trình lớp truy vấn, không phải endpoint HTTP hay bộ ký cursor công khai.

Để tạo `list_demo.py` trên Python 3.10 trở lên, ghép khối Python khai báo `import sqlite3` và các hàm offset ở trên, khối định nghĩa `list_tasks_newest`, rồi khối chạy dưới đây theo đúng thứ tự. Đoạn mở `app.db` trước đó chỉ minh họa tích hợp với một tệp dữ liệu đã tồn tại, không đưa vào chương trình demo. Chương trình tự tạo SQLite trong bộ nhớ, nạp dữ liệu, lấy ba trang và đóng kết nối; không cần máy chủ hay gói phụ thuộc ngoài thư viện chuẩn.

```python
def main() -> None:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript("""
            CREATE TABLE tasks (
                id INTEGER PRIMARY KEY,
                tenant_id INTEGER NOT NULL,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL
                    CHECK (status IN ('open', 'blocked', 'done')),
                created_at TEXT NOT NULL
            );
            CREATE INDEX idx_tasks_tenant_created_id
            ON tasks (tenant_id, created_at DESC, id DESC);
        """)
        conn.executemany(
            "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?)",
            [
                (31, 7, 12, "Soát bản phát hành", "open",
                 "2025-01-20T10:00:00.000000Z"),
                (30, 7, 12, "Sửa tài liệu", "blocked",
                 "2025-01-20T10:00:00.000000Z"),
                (29, 7, 12, "Kiểm tra cấu hình", "open",
                 "2025-01-20T09:00:00.000000Z"),
                (28, 7, 12, "Rà soát API", "open",
                 "2025-01-20T08:00:00.000000Z"),
                (27, 7, 12, "Chuẩn bị ghi chú", "blocked",
                 "2025-01-20T08:00:00.000000Z"),
                (90, 8, 12, "Tổ chức khác", "open",
                 "2025-01-20T12:00:00.000000Z"),
                (80, 7, 12, "Đã hoàn thành", "done",
                 "2025-01-20T12:00:00.000000Z"),
            ],
        )
        scope = {
            "tenant_id": 7,
            "project_id": 12,
            "statuses": ("open", "blocked"),
            "limit": 2,
        }
        first = list_tasks_newest(conn, **scope)
        print("page 1:", [x["id"] for x in first["items"]], first["has_more"])

        # Nhánh biên: xóa bản ghi mốc và thêm mục mới trước điểm đã đọc.
        conn.execute("DELETE FROM tasks WHERE id = ? AND tenant_id = ?", (30, 7))
        conn.execute(
            "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?)",
            (32, 7, 12, "Mục mới", "open", "2025-01-20T11:00:00.000000Z"),
        )
        second = list_tasks_newest(conn, **scope, after=first["next_after"])
        print("page 2:", [x["id"] for x in second["items"]], second["has_more"])
        third = list_tasks_newest(conn, **scope, after=second["next_after"])
        print("page 3:", [x["id"] for x in third["items"]], third["has_more"])
        print("next_after:", third["next_after"])

        try:
            list_tasks_newest(conn, tenant_id=7, statuses=("archived",))
        except ValueError as exc:
            print("invalid status:", str(exc))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

Chạy `python list_demo.py`; đầu ra mong đợi:

```text
page 1: [31, 30] True
page 2: [29, 28] True
page 3: [27] False
next_after: None
invalid status: unsupported status
```

Bốn quyết định thiết kế cần phân tích:

1. **Phân quyền và bộ lọc dùng chung:** `base_filter` buộc `tenant_id` hiện diện trước khi áp dụng phân trang; do đó mục 90 không ảnh hưởng cả trang lẫn `has_more`. Giá trị 7 trong demo đại diện cho ngữ cảnh xác thực, không phải một tham số client được phép tự chọn.
2. **Thứ tự đầy đủ và khóa bất biến:** 31 đứng trước 30 dù cùng thời điểm. `after` lưu cả thời gian lẫn ID, nên khi xóa 30 vẫn tiếp tục được từ giá trị đã lưu mà không truy vấn lại bản ghi mốc.
3. **Lấy dư nhưng không bỏ mất mục:** truy vấn đầu lấy ba dòng phù hợp, trả hai dòng và giữ mốc 30. Mục dư 29 trở thành mục đầu trang hai; không dùng 29 làm mốc trang một.
4. **Cam kết vừa đủ:** mục mới 32 ở trước mốc không chen vào lượt tiếp tục này. Đây không phải snapshot; demo chỉ minh họa hai biến động cụ thể và không hứa xử lý mọi thay đổi dữ liệu mà không thiếu/lặp.

Nhánh lỗi `archived` bị từ chối trong `base_filter` trước câu SELECT danh sách. Ở lớp HTTP, lỗi `ValueError` cần được chuyển sang phản hồi lỗi theo hợp đồng, không trả traceback; việc chuyển đổi này nằm ngoài chương trình lớp truy vấn. Demo không commit dữ liệu vì chỉ dùng bộ nhớ rồi hủy, còn đường ghi bền vững của ứng dụng phải quản lý transaction riêng.

## 8. Thiết kế phản hồi để client không phải suy đoán

Phản hồi cursor có thể có dạng:

```json
{
  "items": [
    {
      "id": 105,
      "project_id": 12,
      "title": "Kiểm tra bản phát hành",
      "status": "open",
      "created_at": "2025-01-20T09:00:00.000000Z"
    },
    {
      "id": 104,
      "project_id": 12,
      "title": "Cập nhật tài liệu",
      "status": "blocked",
      "created_at": "2025-01-20T08:30:00.000000Z"
    }
  ],
  "page": {
    "limit": 2,
    "has_more": true,
    "next_cursor": "<token-do-may-chu-phat-hanh>"
  }
}
```

Token trong ví dụ là ký hiệu minh họa, không phải token có thể gửi thử. Trang cuối trả `has_more=false` và `next_cursor=null`. Trang rỗng vẫn trả `items=[]` cùng metadata hợp lệ.

Có thể thêm liên kết `next` đã chứa bộ lọc và cursor để client chỉ cần đi theo. Khi tạo URL, encode tham số đúng cách, giữ các tham số lặp và dùng nguồn địa chỉ công khai đáng tin cậy. Không lấy tùy ý header do client gửi làm hostname của liên kết.

### Có cần tổng số bản ghi không?

Không nên bắt mọi truy vấn danh sách trả `total` chính xác. Truy vấn đếm có thể đắt hơn nhiều so với lấy một trang ngắn, nhất là khi có tìm kiếm hoặc phân quyền phức tạp.

Ba lựa chọn thường gặp:

- Không có `total`, chỉ có `has_more`: phù hợp cuộn tiếp hoặc xử lý tuần tự.
- Có tổng chính xác khi client yêu cầu: cần giới hạn phạm vi và đo chi phí.
- Có tổng ước lượng: phải đặt tên hoặc metadata cho biết là ước lượng; không trình bày như số chính xác.

Nếu trả tổng, nó phải áp dụng cùng bộ lọc, quyền truy cập và cùng ngữ nghĩa tài nguyên. Với truy vấn join quan hệ một-nhiều, đếm số dòng join có thể khác số công việc duy nhất.

Một câu `COUNT` và một câu lấy trang riêng có thể nhìn thấy hai trạng thái dữ liệu khác nhau. Nếu hợp đồng hứa tổng và danh sách thuộc cùng một snapshot trong một yêu cầu, dùng cơ chế nhất quán thích hợp của cơ sở dữ liệu. Đừng giả định rằng chỉ cần viết hai câu SQL liên tiếp hoặc mở bất kỳ transaction nào là đã có đúng mức cô lập cần thiết.

## 9. Tìm kiếm văn bản khác với lọc có cấu trúc

Một tham số `q` trông đơn giản nhưng cần định nghĩa rõ:

- Tìm trên tiêu đề hay cả mô tả?
- Tìm tiền tố, chứa chuỗi hay tìm theo từ?
- Có phân biệt hoa thường và dấu tiếng Việt không?
- Nhiều từ được nối bằng AND, OR hay coi là cả cụm?
- Kết quả theo thời gian hay theo mức liên quan?

Không gọi `LIKE '%chuỗi%'` là tìm kiếm toàn văn với mọi tính năng. Truy vấn chứa chuỗi có thể không tận dụng được chỉ mục B-tree thông thường theo cách truy vấn tiền tố hoặc điều kiện bằng tận dụng được. Nếu cần tách từ, xếp hạng và tìm kiếm lớn, đánh giá cơ chế tìm kiếm toàn văn của hệ quản trị hoặc dịch vụ tìm kiếm chuyên dụng.

Bind tham số tránh dữ liệu bị hiểu thành cú pháp SQL, nhưng không tự biến ký tự `%` và `_` thành ký tự thường trong biểu thức `LIKE`. Nếu hợp đồng là “tìm chuỗi nguyên văn”, phải escape wildcard và quy định ký tự escape. Nếu hợp đồng cho phép wildcard, hãy giới hạn mức phức tạp và mô tả rõ.

Nếu sắp xếp theo điểm liên quan, cursor cần giữ đủ thông tin cho thứ tự đó, gồm khóa phân xử. Điểm có thể thay đổi khi chỉ mục tìm kiếm cập nhật. Khi cần kết quả nhất quán qua nhiều trang, phải dùng cơ chế phiên tìm kiếm hoặc snapshot mà hệ thống thực sự hỗ trợ; không áp công thức thời gian của ví dụ một cách máy móc.

Giới hạn độ dài truy vấn và số lượng điều kiện. Tránh công khai ngôn ngữ truy vấn cho phép client tùy ý điều khiển regex, quan hệ join hoặc biểu thức tính toán nếu chưa có cơ chế kiểm soát chi phí tương ứng.

## 10. Giữ truy vấn danh sách có chi phí dự đoán được

### 10.1. Chỉ mục bám theo mẫu truy vấn

Với truy vấn luôn giới hạn theo tổ chức và sắp xếp thời gian, chỉ mục sau là điểm xuất phát hợp lý:

```sql
CREATE INDEX idx_tasks_tenant_created_id
ON tasks (tenant_id, created_at DESC, id DESC);
```

Nếu phần lớn yêu cầu còn cố định một dự án, có thể đánh giá:

```sql
CREATE INDEX idx_tasks_tenant_project_created_id
ON tasks (tenant_id, project_id, created_at DESC, id DESC);
```

Không tạo chỉ mục cho mọi tổ hợp bộ lọc. Mỗi chỉ mục tốn dung lượng và làm tăng công việc khi ghi dữ liệu. Với lọc nhiều trạng thái bằng `IN`, chỉ mục chứa `status` trước khóa sắp xếp không đảm bảo một cách máy móc rằng cơ sở dữ liệu có thể trả toàn bộ kết quả theo thứ tự mong muốn mà không có bước xử lý thêm.

Đọc kế hoạch thực thi với tập dữ liệu và phân bố gần thực tế: tổ chức ít dữ liệu, tổ chức rất lớn, trạng thái phổ biến, trạng thái hiếm, trang đầu và điểm tiếp tục sâu. Keyset chỉ nhanh khi cách lọc, thứ tự và chỉ mục cho phép tìm tiếp hiệu quả; tên “cursor” trong query string không tự tối ưu SQL.

### 10.2. Tránh nổ số dòng khi join

Một công việc có nhiều nhãn. Nếu join trực tiếp bảng nhãn rồi phân trang trên dòng join, một công việc có thể chiếm nhiều vị trí. `limit=20` khi đó không còn chắc là 20 công việc.

Các hướng xử lý gồm dùng `EXISTS` để lọc theo nhãn, phân trang ID công việc trước rồi tải quan hệ cho những ID đó, hoặc dùng cấu trúc truy vấn khác giữ đúng một dòng cho mỗi tài nguyên. Nếu tải chi tiết bằng truy vấn thứ hai, giữ lại thứ tự đã xác định ở bước lấy ID.

Không sửa vấn đề bằng cách chỉ `set()` các mục sau khi lấy một trang. Khi ấy kích thước trang và cursor đã được tính trên đơn vị sai.

### 10.3. Dữ liệu trả về và thời gian xử lý

Chỉ chọn những cột thuộc hợp đồng trả về; không dùng `SELECT *` nếu bảng có trường nội bộ hoặc nội dung lớn. Hạn chế tải quan hệ theo từng dòng để tránh kiểu truy vấn N+1: lấy một trang rồi phát thêm một truy vấn cho mỗi công việc.

Ngoài giới hạn `limit`, cần cân nhắc giới hạn thời gian truy vấn, kích thước phản hồi, tần suất yêu cầu và số giá trị bộ lọc. Một trang 100 mục có trường văn bản khổng lồ hoặc hàng nghìn phần tử quan hệ vẫn có thể quá lớn.

Tác vụ xuất nhiều dữ liệu nên có ngân sách riêng, chạy nền nếu cần và trả tệp theo cơ chế được phân quyền. Chuyển truy vấn nặng vào tác vụ nền không có nghĩa là bỏ mọi giới hạn cơ sở dữ liệu.

## 11. Lỗi, cache và quan sát vận hành

### Lỗi có cấu trúc

Chọn một định dạng thống nhất để client xử lý được lỗi cụ thể:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
```

```json
{
  "error": {
    "code": "INVALID_QUERY_PARAMETER",
    "message": "limit phải là số nguyên từ 1 đến 100",
    "parameter": "limit"
  }
}
```

Các trường hợp nên có mã lỗi rõ gồm: tham số không hỗ trợ, giá trị ngoài miền, offset vượt giới hạn, cursor không hợp lệ, cursor hết hạn và cursor không khớp bộ lọc. Không trả dấu vết SQL hoặc chi tiết khóa ký trong phản hồi lỗi.

Khung ứng dụng có thể mặc định dùng mã HTTP khác cho lỗi validation. Chọn chính sách chung cho API, cấu hình lớp chuyển đổi lỗi và tài liệu hóa nhất quán. Không để cùng một tham số sai lúc trả một định dạng, lúc trả một định dạng khác tùy nó bị phát hiện ở HTTP hay lớp dịch vụ.

### Cache không được trộn người dùng

Khóa cache danh sách phải phản ánh truy vấn đã chuẩn hóa và phạm vi truy cập. Hai người gửi cùng URL không nhất thiết được xem cùng dữ liệu. Không đưa kết quả phụ thuộc quyền vào cache dùng chung chỉ dựa trên URL.

Khi dữ liệu biến đổi thường xuyên, cân nhắc có nên cache từng trang cursor hay không. Hạn dùng token và hạn dùng cache là hai quyết định khác nhau. Một token còn hợp lệ không chứng minh phản hồi cache còn mới.

### Đo điều cần biết, tránh ghi dữ liệu nhạy cảm

Theo dõi thời gian truy vấn, số mục trả về, tỷ lệ lỗi tham số, tần suất chạm giới hạn và những mẫu lọc/sắp xếp chậm. Chuẩn hóa nhãn đo lường để không tạo một chuỗi nhãn mới cho từng cursor hoặc từ khóa tìm kiếm.

Query string thường xuất hiện trong log của nhiều lớp hạ tầng. Không đặt bí mật vào bộ lọc hay token và không ghi toàn bộ truy vấn nhạy cảm vào log chỉ để gỡ lỗi. Với cursor lỗi, log mã nguyên nhân và mã truy vết thường hữu ích hơn lưu nguyên token.

## 12. Kiểm thử theo bất biến, không chỉ theo trang đầu

Các ví dụ kiểm thử cần dùng dữ liệu có thời điểm trùng nhau, nhiều tổ chức và nhiều trạng thái. Một bộ dữ liệu toàn giá trị khác nhau có thể che giấu lỗi thiếu khóa phân xử.

| Nhóm | Tình huống | Điều cần khẳng định |
|---|---|---|
| Biên trang | Không có mục, ít hơn limit, đúng limit, limit + 1 | Danh sách và `has_more` đúng; không phát cursor rỗng giả |
| Giới hạn | 0, số âm, quá lớn, số thực, chuỗi không phải số | Lỗi có cấu trúc, không đổi ngầm sang giá trị khác |
| Bộ lọc | Nhiều status, status rỗng, status sai, project kết hợp status | Ngữ nghĩa OR trong trường và AND giữa trường đúng |
| Thứ tự | Nhiều dòng có cùng created_at | Thứ tự phụ theo id luôn được áp dụng |
| Phân quyền | Hai tổ chức có dữ liệu gần giống | Không rò mục, tổng số hay khóa tiếp tục của tổ chức khác |
| Cursor | Sửa token, hết hạn, đổi bộ lọc, đổi sort | Bị từ chối trước truy vấn danh sách |
| Vòng duyệt | Đi đến hết một tập dữ liệu cố định | Hợp các trang bằng toàn bộ tập phù hợp và không trùng ID |
| Biến động | Thêm, xóa, đổi trạng thái giữa hai trang | Hành vi khớp cam kết nhất quán đã công bố |
| Hiệu năng | Bộ lọc phổ biến, hiếm và trang sâu | Chi phí trong ngân sách với dữ liệu đủ lớn |

Với kiểm thử vòng duyệt trên tập cố định, có hai bất biến riêng:

```text
len(all_seen_ids) == len(set(all_seen_ids))
set(all_seen_ids) == set(expected_authorized_ids)
```

Điều kiện đầu phát hiện lặp. Điều kiện sau phát hiện thiếu hoặc thừa dữ liệu. Chỉ kiểm tra không lặp vẫn có thể bỏ sót gần hết danh sách.

Không biến tính chất của tập cố định thành lời hứa cho dữ liệu đang thay đổi. Kiểm thử biến động phải chỉ rõ thao tác nào xảy ra ở đâu giữa hai yêu cầu và kết quả nào được hợp đồng cho phép.

## Lỗi thường gặp và cách sửa

| Lỗi | Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Thiếu khóa phân xử | Chỉ dùng `ORDER BY created_at DESC` và cursor chỉ giữ thời gian. | Hai mục trùng thời điểm có thứ tự không xác định; điều kiện `< thời_gian` bỏ qua các mục bằng thời gian chưa đọc. | Dùng `created_at DESC, id DESC`; lưu cả hai giá trị và điều kiện so sánh từ điển tương ứng. |
| Lấy mốc từ dòng dư | Lấy `[31, 30, 29]`, trả `[31, 30]` nhưng tạo mốc từ 29. | Dòng dư chỉ dùng để phát hiện còn trang, dùng nó làm mốc khiến mục 29 biến mất khỏi lượt duyệt. | Tính `has_more` từ số dòng đã lấy, cắt còn `limit`, rồi lấy mốc từ mục cuối trong phần đã trả là 30. |
| Bind nhầm cú pháp sắp xếp | Ghép `raw_sort` trực tiếp vào SQL hoặc thử dùng `ORDER BY ?` với tên cột. | Ghép chuỗi mở đường chèn SQL; bind một chuỗi không có nghĩa là yêu cầu sắp xếp theo cột có tên đó. | Ánh xạ giá trị công khai qua `SORT_SQL` cố định; chỉ bind các giá trị lọc và giới hạn. |
| Phân quyền sau phân trang | Lấy 20 dòng rồi bỏ mục khác tổ chức trong Python. | Trang ngắn giả tạo, `has_more` hoặc `total` có thể tiết lộ sự tồn tại của dữ liệu không được xem. | Đặt phạm vi xác thực trong WHERE trước LIMIT; dùng cùng phạm vi cho truy vấn đếm, cursor và cache. |
| Tin token chỉ vì giải mã được | Giải Base64 rồi dùng `after`, hoặc chấp nhận cursor cũ khi đổi `status`. | Client có thể sửa payload hoặc ghép token với truy vấn khác; tập kết quả tiếp tục sai ngữ nghĩa. | Xác minh tính toàn vẹn, phiên bản, hạn dùng và dấu vân tay đã chuẩn hóa; từ chối lỗi thay vì tự trở về trang đầu. |
| Phân trang trên dòng join | Join công việc với nhiều nhãn rồi `LIMIT 20`, sau đó loại trùng bằng `set()`. | Một tài nguyên chiếm nhiều vị trí nên kích thước trang, tổng số và mốc tiếp tục không còn đúng đơn vị công việc. | Lọc bằng `EXISTS` hoặc phân trang ID công việc trước; tải nhãn sau và giữ nguyên thứ tự ID. |
| Làm mất tham số lặp | Ép query string thành dictionary một giá trị, chỉ còn `status=blocked` hoặc âm thầm nhận một trong hai `limit`. | Bộ lọc OR bị thu hẹp và hành vi lệ thuộc framework, khiến client khó tái hiện lỗi. | Đọc danh sách giá trị trước; cho phép lặp riêng `status`, chuẩn hóa tập trạng thái và từ chối lặp tham số đơn như `limit`. |

## Bài thực hành

### Bài 1. Chuẩn hóa yêu cầu trước khi dựng SQL

Người dùng đã xác thực thuộc tổ chức 7 gửi `GET /v1/tasks?project_id=12&status=open&status=blocked&status=open&limit=2`. Endpoint này dùng offset mặc định 0 và thứ tự mặc định `-created_at`, theo hợp đồng ở mục 1. Hãy viết đặc tả nội bộ gồm phạm vi, bộ lọc đã chuẩn hóa, thứ tự đầy đủ và tham số phân trang; ghi điều kiện WHERE tương đương. Nếu thêm `&limit=4`, yêu cầu phải được xử lý ra sao và ở lớp nào?

### Bài 2. Kiểm tra các biên trang độc lập

Một tập cố định đã được phân quyền có các khóa `(created_at, id)` là `(2025-02-01T10:00:00.000000Z, 9)`, `(2025-02-01T10:00:00.000000Z, 8)`, `(2025-02-01T09:00:00.000000Z, 7)`. Dùng keyset mới nhất trước với `limit=1`. Viết ID từng trang, khóa tiếp tục, `has_more` và `next_after` khi kết thúc. Sau đó nêu kết quả metadata của hai yêu cầu trang đầu độc lập với `limit=2`: một tập rỗng và một tập có đúng hai mục. Giải thích vì sao không tạo cursor chỉ dựa trên việc số mục trả bằng `limit`.

### Bài 3. Thiết kế luồng duyệt khi dữ liệu thay đổi

Một màn hình hoạt động cần duyệt các công việc của một tổ chức, mới nhất trước. Có thể lọc theo một dự án và nhiều trạng thái; không cần nhảy đến trang số bất kỳ. Dữ liệu thường xuyên có mục mới. Chưa có yêu cầu snapshot hoặc tổng chính xác.

Trong phạm vi người dùng được phép xem, sau khi lọc có dữ liệu sau; các thời điểm đều cùng ngày và cùng múi giờ UTC:

| id | created_at |
|---:|---|
| 31 | 2025-01-20T10:00:00.000000Z |
| 30 | 2025-01-20T10:00:00.000000Z |
| 29 | 2025-01-20T09:00:00.000000Z |
| 28 | 2025-01-20T08:00:00.000000Z |
| 27 | 2025-01-20T08:00:00.000000Z |

1. Chọn cơ chế phân trang, thứ tự đầy đủ và metadata cần trả.
2. Với `limit=2`, ghi các mục của từng trang và khóa `after` sau trang đầu.
3. Sau trang đầu, thêm mục 32 có thời điểm `2025-01-20T11:00:00.000000Z`. Trang thứ hai bằng keyset chứa gì? Nếu dùng `offset=2` thì sao?
4. Client lấy cursor với `status=open` rồi gửi lại cùng cursor với `status=done`. Máy chủ nên làm gì?
5. Nêu hai kiểm thử cần có trước khi đưa endpoint vào sử dụng.

### Bài 4. Phân trang tài nguyên có quan hệ một-nhiều

Một endpoint liệt kê công việc theo ID giảm dần, lọc `label=urgent`, `limit=2`. Bảng `tasks(id, tenant_id)` chứa `(4, 8)`, `(3, 7)`, `(2, 7)`, `(1, 7)`; bảng `task_labels(task_id, label)` chứa `(4, urgent)`, `(3, urgent)`, `(3, urgent)`, `(2, urgent)`, `(1, normal)`. Người dùng thuộc tổ chức 7. Dữ liệu nhãn lặp là tình huống chất lượng dữ liệu mà endpoint vẫn cần trả đúng tài nguyên, không được nhân bản công việc.

Viết SQL lấy trang đầu bằng bind parameter và `EXISTS`, chỉ ra ID trả về cùng `has_more`. Đề xuất cách tiếp tục keyset cho các trang sau, khóa cache tối thiểu và ba điều kiện nghiệm thu phát hiện rò dữ liệu, trùng mục hoặc cursor không tương thích. Không cần xây dựng cơ chế ký token trong bài này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Đặc tả nội bộ là `tenant_id=7`, `project_id=12`, `statuses=("blocked", "open")`, `sort="-created_at"`, `limit=2`, `offset=0`. WHERE tương đương `tenant_id = ? AND project_id = ? AND status IN (?, ?)` với giá trị `[7, 12, "blocked", "open"]`; ORDER BY là `created_at DESC, id DESC`. Chuẩn hóa trạng thái thành tập có thứ tự chuẩn giúp hai query string tương đương có cùng dấu vân tay. Khi thêm `limit=4`, lớp HTTP phát hiện tham số đơn bị lặp và trả lỗi có cấu trúc theo hợp đồng, không tùy ý lấy giá trị đầu hoặc cuối rồi mới truy vấn.

### Bài 2

| Trang | ID trả | `has_more` | `next_after` |
|---|---|---|---|
| 1 | `[9]` | `true` | `("2025-02-01T10:00:00.000000Z", 9)` |
| 2 | `[8]` | `true` | `("2025-02-01T10:00:00.000000Z", 8)` |
| 3 | `[7]` | `false` | `None` |

Sau trang một, điều kiện tiếp tục phải bao gồm nhánh cùng thời điểm và `id < 9`, nhờ đó không bỏ sót 8. Với `limit=2`, tập rỗng trả `items=[]`, `has_more=false`, `next_after=None`; tập đúng hai mục trả cả hai, cũng `has_more=false`, `next_after=None`. Phải tìm mục thứ ba để chứng minh còn trang, vì số mục trả bằng `limit` chỉ cho biết trang đầy, không chứng minh tồn tại mục tiếp theo. `None` ở lớp Python tương ứng `null` trong phản hồi JSON công khai.

### Bài 3

1. Keyset qua cursor phù hợp với cách duyệt tiếp và dữ liệu chèn mới. Dùng `created_at DESC, id DESC`; trả `limit`, `has_more`, `next_cursor`, chưa cần `total`.
2. Trên tập dữ liệu cố định, các trang là `[31, 30]`, `[29, 28]`, `[27]`. Khóa sau trang đầu là `("2025-01-20T10:00:00.000000Z", 30)`. Khi lấy dư ba dòng ở lần đầu, cursor vẫn lấy từ 30 chứ không phải 29.
3. Keyset tiếp tục sau khóa của 30 nên trang thứ hai là `[29, 28]`. Offset trên danh sách mới `[32, 31, 30, 29, 28, 27]` trả `[30, 29]`, lặp mục 30. Mục 32 được xem khi bắt đầu một lượt duyệt mới; không thuộc phần tiếp tục phía sau cursor này.
4. Từ chối bằng lỗi cursor không khớp truy vấn. Muốn đổi bộ lọc, client bắt đầu lại không có cursor.
5. Ví dụ: duyệt hết dữ liệu có timestamp trùng để kiểm tra không thiếu/không lặp; kiểm tra cách ly dữ liệu giữa hai tổ chức. Các kiểm thử khác trong bảng trên vẫn cần được bổ sung theo hợp đồng thực tế.

### Bài 4

SQL cho trang đầu lấy dư một mục:

```sql
SELECT t.id
FROM tasks AS t
WHERE t.tenant_id = :tenant_id
  AND EXISTS (
      SELECT 1
      FROM task_labels AS l
      WHERE l.task_id = t.id AND l.label = :label
  )
ORDER BY t.id DESC
LIMIT :fetch_limit;
```

Bind `tenant_id=7`, `label="urgent"`, `fetch_limit=3`. Kết quả là `[3, 2]`, nên trả hai công việc và `has_more=false`, không phát cursor tiếp theo. `EXISTS` kiểm tra sự tồn tại thay vì nhân số dòng; công việc 3 xuất hiện một lần dù có hai nhãn giống nhau, còn 4 bị loại bởi phạm vi tổ chức trước phân trang. Có thể đồng thời sửa dữ liệu lặp và thêm ràng buộc duy nhất `(task_id, label)` sau khi đánh giá nghiệp vụ, nhưng tính đúng của trang này không được phụ thuộc vào bước dọn dữ liệu sau đó.

Khi một tập lớn hơn có trang tiếp theo, thêm điều kiện `AND t.id < :last_id` từ mục cuối thực sự đã trả; cursor ràng buộc với tài nguyên, bộ lọc nhãn, thứ tự và phạm vi truy cập hiện tại. Khóa cache tối thiểu gồm phiên bản endpoint, phạm vi tổ chức/quyền, nhãn chuẩn hóa, thứ tự, kích thước trang và điểm tiếp tục; chỉ dùng tenant là chưa đủ nếu người trong cùng tenant có quyền khác nhau. Ba điều kiện nghiệm thu:

1. Mọi ID trả và mọi số đếm đều thuộc phạm vi tổ chức/quyền của yêu cầu, do đó không có 4 ở kết quả cho tổ chức 7.
2. Với tập cố định, hợp các trang bằng đúng tập công việc phù hợp, không trùng ID; dữ liệu nhãn lặp vẫn không tạo hai mục 3.
3. Cursor phát hành cho `label=urgent` bị từ chối nếu dùng với `label=normal` hoặc một phạm vi truy cập không khớp, trước khi chạy truy vấn danh sách.

</details>

## Câu hỏi tự kiểm tra

1. Cursor và keyset có phải luôn là cùng một cơ chế không? Một cursor chứa offset có tránh được chi phí trang sâu không?
2. Vì sao ký payload bằng HMAC không làm các giá trị bên trong trở thành bí mật?
3. Placeholder bảo vệ giá trị SQL khác gì với danh sách trường sắp xếp cho phép?
4. Hai truy vấn COUNT và lấy trang liên tiếp có tự đảm bảo cùng một snapshot không? Khi nào cần nêu rõ mức nhất quán?
5. Vì sao dùng trường sắp xếp có `NULL` hoặc collation khác nhau giữa Python và SQL làm điều kiện tiếp tục khó đúng?
6. Vì sao hàm `require_int` trong ví dụ kiểm tra `type(value) is int` thay vì chỉ dùng `isinstance(value, int)`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Cursor là hình thức token của giao thức, còn keyset là cách truy vấn bằng khóa sắp xếp; token chỉ bọc offset vẫn có thể buộc cơ sở dữ liệu xử lý nhiều dòng bị bỏ qua ở trang sâu.
2. HMAC bảo vệ tính toàn vẹn và cho phép máy chủ phát hiện sửa đổi khi giữ kín khóa ký; payload vẫn đọc được nếu chỉ mã hóa biểu diễn bằng Base64. Muốn giấu nội dung phải dùng mã hóa có xác thực hoặc token tham chiếu phía máy chủ, đồng thời vẫn kiểm tra quyền từng yêu cầu.
3. Placeholder giữ giá trị như `"open"` tách khỏi cú pháp SQL. Tên cột và chiều sắp xếp thuộc cú pháp, nên phải chọn từ ánh xạ do máy chủ kiểm soát thay vì tin chuỗi do client gửi.
4. Không. Các truy vấn có thể thấy trạng thái dữ liệu khác nhau tùy hệ quản trị, transaction và mức cô lập. Nếu phản hồi hứa tổng chính xác tương ứng với danh sách tại cùng một mốc, phải chọn và kiểm chứng cơ chế nhất quán thực sự đáp ứng lời hứa đó.
5. So sánh thông thường với `NULL` không tạo ranh giới như với giá trị không rỗng, còn collation quyết định quan hệ trước/sau của chuỗi. Điều kiện keyset phải tái hiện đúng quy tắc ORDER BY, gồm vị trí `NULL` và quy tắc đối chiếu, nếu không có thể lặp hoặc bỏ sót.
6. Trong Python, `bool` là lớp con của `int`, nên `isinstance(True, int)` là đúng. Kiểm tra kiểu chính xác giúp lớp truy vấn từ chối `True` như một `limit` hoặc ID hợp lệ dù đối tượng đó đến từ một lời gọi nội bộ thay vì query string.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng nêu rõ tham số đơn/lặp, mặc định, ngữ nghĩa AND/OR và phản hồi cho giá trị rỗng hoặc tham số không hỗ trợ.
- [ ] `limit`, offset, số giá trị bộ lọc và độ dài token có giới hạn cụ thể được kiểm tra trước truy vấn danh sách.
- [ ] Phạm vi truy cập lấy từ xác thực và được áp dụng trước phân trang, trong truy vấn đếm và trong khóa cache.
- [ ] Mọi thứ tự hỗ trợ có khóa phân xử duy nhất; keyset dùng đủ khóa, cùng chiều và cùng collation với ORDER BY.
- [ ] Giá trị được bind; tên cột và chiều sắp xếp chỉ lấy từ ánh xạ cố định phía máy chủ.
- [ ] `has_more` dựa trên mục dư; mốc tiếp tục lấy từ mục cuối đã trả; trang cuối/rỗng không phát cursor giả.
- [ ] Cursor sai chữ ký, hết hạn, không hỗ trợ phiên bản hoặc lệch bộ lọc bị từ chối có kiểm soát trước truy vấn danh sách.
- [ ] Kiểm thử tập cố định có timestamp trùng khẳng định đồng thời không trùng ID và không thiếu/thừa ID được phép xem.
- [ ] Kiểm thử chèn mới, xóa bản ghi mốc, đổi trạng thái và đổi quyền khớp cam kết nhất quán đã công bố, không hứa snapshot ngầm.
- [ ] Quan hệ một-nhiều không nhân bản đơn vị phân trang; kế hoạch thực thi được rà soát với bộ lọc phổ biến/hiếm và dữ liệu đủ lớn, log không lưu nguyên token nhạy cảm.

## Tổng kết

Điểm cốt lõi của một API danh sách tốt là sự thống nhất: bộ lọc có nghĩa rõ ràng, thứ tự có khóa phân xử, phân trang khớp với thứ tự, quyền truy cập nằm ngay trong truy vấn và metadata không hứa nhiều hơn cơ chế dữ liệu có thể bảo đảm. Khi những phần này được thiết kế cùng nhau, lớp triển khai Python trở nên dễ kiểm thử, dễ tối ưu và ít gây bất ngờ cho ứng dụng sử dụng API.

## Tài liệu tham khảo

- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html): tra cứu bind parameter, `sqlite3.Row`, kết nối trong bộ nhớ và quản lý transaction cho lớp truy vấn Python.
- [SQLite: SELECT](https://www.sqlite.org/lang_select.html): tra cứu ngữ nghĩa WHERE, ORDER BY, LIMIT và OFFSET khi triển khai lọc, sắp xếp và lấy trang.
- [SQLite: Query Planning](https://www.sqlite.org/queryplanner.html): tra cứu chỉ mục nhiều cột cùng cách phối hợp tìm kiếm và sắp xếp để đánh giá chi phí truy vấn danh sách.
- [Google AIP-158: Pagination](https://google.aip.dev/158): đối chiếu thiết kế page token, tính không trong suốt với client, ràng buộc tham số và hạn dùng token. Đây là hướng dẫn cho hệ API của Google, không phải yêu cầu phải sao chép tên trường hay chính sách giới hạn sang hợp đồng riêng của bài.
