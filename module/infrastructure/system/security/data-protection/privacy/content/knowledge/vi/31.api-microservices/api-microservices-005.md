# Bảo vệ filter và search khỏi suy diễn

## 1. Mục tiêu và bối cảnh

Trong API và microservices, **filter** (lọc theo thuộc tính) và **search** (tìm kiếm theo từ khóa, bộ chỉ mục hoặc các tiêu chí) giúp người dùng nhanh chóng tìm bản ghi cần thiết. Tuy nhiên, một API chỉ trả mã định danh, số lượng kết quả, tên nhóm lọc hoặc thông báo “không tìm thấy” vẫn có thể tiết lộ thông tin về người khác. Kẻ quan sát không nhất thiết cần đọc nội dung hồ sơ: chỉ cần biết một bản ghi **có tồn tại**, thuộc nhóm nào, có gắn nhãn nhạy cảm hay thay đổi vào thời điểm nào cũng có thể xâm phạm quyền riêng tư.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, việc bảo vệ search/filter gắn với toàn bộ vòng đời dữ liệu cá nhân: **giới hạn mục đích và thu thập tối thiểu**, minh bạch, quyền của chủ thể dữ liệu, **Privacy by Design**, giới hạn chia sẻ giữa dịch vụ/bên thứ ba, lưu giữ và xóa dữ liệu, đánh giá tác động quyền riêng tư. Trọng tâm ở đây là ngăn một chức năng tra cứu hợp lệ bị lợi dụng làm **kênh suy diễn** (*inference channel*).

Sau bài học, người học có thể:

1. Nhận diện rò rỉ thông tin qua số lượng kết quả, thứ tự, gợi ý, facet, lỗi, thời gian phản hồi và truy vấn chồng lấn.
2. Phân biệt **quyền xem bản ghi**, **quyền dùng trường để lọc/tìm kiếm** và **quyền xem thống kê suy ra từ trường đó**.
3. Đặt giới hạn truy cập dữ liệu theo người dùng và tenant trước khi lọc, tính tổng, xếp hạng và phân trang.
4. Thiết kế API search với trường cho phép, hạn mức và phản hồi tối thiểu; xử lý cache, search index, export và log.
5. Kiểm thử các kịch bản suy diễn bằng dữ liệu thử được kiểm soát và ghi nhận bằng chứng để cải tiến hệ thống.

## 2. Suy diễn qua filter/search là gì?

**Suy diễn thông tin** xảy ra khi một người không có quyền truy cập trực tiếp vào dữ liệu vẫn suy ra được thuộc tính, sự hiện diện hoặc mối liên hệ của một cá nhân từ đầu ra của hệ thống. Đầu ra có thể là một kết quả đúng, con số, lỗi hoặc khác biệt giữa các lần truy vấn.

### 2.1. Ví dụ tối giản: API không trả hồ sơ nhưng vẫn xác nhận điều nhạy cảm

Giả sử một ứng dụng khảo sát sức khỏe có endpoint thống kê dùng dữ liệu **giả lập**:

~~~http
GET /api/v1/participants?district=K2&diagnosis=X&limit=0
~~~

Phản hồi chỉ có:

~~~json
{
  "items": [],
  "total": 1
}
~~~

Nếu người gọi biết rằng chỉ một người đã tham gia khảo sát trong phạm vi **K2** và endpoint cho phép lọc theo chẩn đoán **X**, thì con số 1 có thể khiến họ suy ra thông tin y tế của người đó. Việc không trả danh sách hồ sơ, đã mask tên hoặc đặt **limit = 0** không ngăn rò rỉ qua **total**. Đây là ví dụ về nguy cơ, **không phải hướng dẫn truy vấn hệ thống thật**.

Ngay cả khi không có bộ lọc nhạy cảm, phép lọc theo tổ hợp ngày, khu vực, nghề hiếm hoặc hành vi sử dụng có thể cô lập một người. API đã hạn chế xem nội dung nhưng cho phép hỏi các câu “người đó có thuộc tập này không?” vẫn là một **oracle về sự hiện diện**.

### 2.2. Ba cấp độ quyền thường bị nhầm

| Cấp độ | Ví dụ | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Quyền xem bản ghi** | Nhân viên chỉ xem phiếu hỗ trợ của khách hàng thuộc nhóm mình phụ trách | Một hàng có được phép xuất hiện trong phạm vi tra cứu của người này không? |
| **Quyền lọc/tìm trên trường** | Người dùng được xem phiếu nhưng không được lọc theo chẩn đoán, thu nhập hay cờ rủi ro riêng tư | Giá trị của trường bị ẩn có làm thay đổi kết quả, lỗi hoặc thứ tự mà người dùng nhận không? |
| **Quyền xem kết quả tổng hợp** | Báo cáo trả số lượng theo nhóm, phân bố và facet | Có cho phép suy ra thuộc tính cá nhân từ nhóm nhỏ, truy vấn chồng lấn hoặc nhiều lần trả kết quả không? |

**Quyền xem bản ghi không tự động đồng nghĩa quyền tìm kiếm theo mọi thuộc tính**; **quyền xem số đếm cũng không đồng nghĩa quyền xem số đếm cho mọi tổ hợp bộ lọc**. Phải xác định chính sách ở từng cấp.

## 3. Những kênh rò rỉ thường gặp

| Kênh | Ví dụ biểu hiện | Dữ liệu có thể bị suy ra |
| --- | --- | --- |
| **Có/không có kết quả** | Kết quả rỗng khác với một hàng được trả | Có tồn tại một người hoặc giao dịch phù hợp điều kiện hay không. |
| **Total count** | Trả total = 0/1 dù danh sách bị ẩn | Sự hiện diện của một bản ghi hoặc thuộc tính của một nhóm rất nhỏ. |
| **Facets / aggregations** | Phân bố theo loại bệnh, tình trạng tài chính hoặc địa điểm | Thuộc tính nhạy cảm trong nhóm hẹp; sự khác nhau giữa nhóm và toàn bộ. |
| **Autocomplete / suggestions** | Gợi ý tên, email, mã hồ sơ, từ khóa ít gặp | Định danh, tên tài liệu bí mật hoặc giá trị chỉ tồn tại trong dữ liệu chưa được cấp quyền. |
| **Sorting / ranking / score** | Thứ tự thay đổi khi sắp theo thuộc tính bị ẩn | Quan hệ lớn/nhỏ hoặc giá trị tương đối của trường nhạy cảm. |
| **Pagination / cursor** | Tổng số trang, has_more, offset, vị trí kết quả | Quy mô tập bản ghi và thay đổi của tập qua thời gian. |
| **Lỗi và mã trạng thái** | 403 cho ID có thật, 404 cho ID không tồn tại | Sự hiện diện của tài nguyên bị cấm xem. |
| **Thời gian phản hồi** | Truy vấn khớp dữ liệu nhạy cảm mất thời gian khác biệt ổn định | Có thể tạo kênh phụ, nhất là khi khác biệt dễ lặp lại. |
| **Cache và chỉ mục** | Gợi ý hoặc bản đếm từ một tenant khác; tài liệu đã thu hồi vẫn hiện | Dữ liệu vượt ranh giới tenant hoặc dữ liệu đã thay đổi quyền. |
| **Xuất dữ liệu / log tìm kiếm** | CSV, analytics và audit log giữ filter chứa email, giá trị bí mật | Dữ liệu nhạy cảm nằm ngoài phản hồi chính, gây rò rỉ thứ cấp. |

Một trường được ẩn khỏi JSON response nhưng vẫn được dùng để **lọc, sắp xếp, tính facet hoặc xếp hạng** có thể làm lộ thông tin. Cần xem xét mọi phép tính ảnh hưởng đến đầu ra, không chỉ kiểm tra trường có bị trả trực tiếp hay không.

## 4. Các kiểu tấn công suy diễn cần mô hình hóa

### 4.1. Membership và existence oracle

API trả khác nhau giữa **không tồn tại**, **tồn tại nhưng bị từ chối** và **tồn tại có thể xem**. Nếu không có nhu cầu nghiệp vụ, người không có quyền không nên xác định được tài nguyên riêng tư có tồn tại chỉ bằng mã trạng thái hoặc thông báo chi tiết. Có thể thống nhất phản hồi bên ngoài cho những tài nguyên ngoài phạm vi, đồng thời vẫn log lý do từ chối vào kênh kiểm toán được bảo vệ.

Lưu ý: việc thống nhất thông báo **không thay thế** kiểm tra phân quyền trên dữ liệu; nếu count, thời gian xử lý hay cache vẫn phân biệt được, kênh rò rỉ còn tồn tại.

### 4.2. Differencing: hiệu giữa các truy vấn gần nhau

Giả sử một báo cáo giả lập về nhóm nhân viên có hai kết quả:

- Truy vấn A: số người thuộc một nhóm thống kê = **8**.
- Truy vấn B: cùng nhóm, nhưng **loại trừ đúng một người đã biết** = **7**.

Nếu một trường nhạy cảm được đưa thêm vào điều kiện, người xem có thể so sánh những tổng gần giống để suy ra thuộc tính của người bị loại hoặc thêm. Việc chỉ trả số đếm lớn hơn 1 cũng không loại bỏ nguy cơ, vì **hiệu của hai tổng** có thể chỉ tương ứng với một cá nhân.

Đây là lý do ngưỡng nhóm tối thiểu **k** hoặc che các ô nhỏ có thể hữu ích nhưng **không đủ khi cho phép truy vấn tùy ý, chồng lấn hoặc lặp đi lặp lại**. Phải quản lý **tập truy vấn, phạm vi quyền và cơ chế thống kê**, không chỉ kiểm tra từng phản hồi độc lập.

### 4.3. Facet, filter dựa trên trường bị ẩn và suy luận thuộc tính

Một nhân viên có quyền xem phiếu hỗ trợ tổng quát nhưng không được xem trường **risk_flag** của khách hàng. Nếu API cho lọc theo risk_flag, việc phiếu có biến mất khỏi kết quả khi thay điều kiện có thể tiết lộ giá trị cờ. Ngay cả khi không hỗ trợ filter trực tiếp, facet theo **risk_flag**, hoặc sort theo cờ đó, vẫn có thể rò rỉ.

Vì vậy cần **quyền trên từng thao tác**: read field, filter field, sort field, aggregate field, export field. Nhiều hệ thống chỉ thực thi quyền khi serialize JSON, tức là quá muộn.

### 4.4. Enumeration và autocomplete

Autocomplete có thể tiết lộ họ tên, email, tên tài liệu hoặc giá trị nhạy cảm mà người dùng không có quyền đọc. Các truy vấn từ khóa rất ngắn, ký tự đại diện hoặc phân trang không giới hạn làm tăng nguy cơ liệt kê. Giới hạn độ dài truy vấn và tần suất giúp giảm quy mô lạm dụng, nhưng **không thể thay việc lọc kết quả gợi ý theo quyền**.

### 4.5. Liên kết giữa các lần công bố và dịch vụ

Hôm nay search trả 0 kết quả, hôm sau trả 1, qua đó hé lộ một sự kiện mới; một bản cache từ lần truy vấn trước có thể tồn tại sau khi quyền bị thu hồi; hai microservices có thể áp dụng chính sách khác nhau cho cùng một đối tượng. Khi tập kết quả, các bộ lọc và thời điểm được kết hợp, rủi ro tăng lên kể cả khi từng request riêng lẻ đều hợp lệ.

## 5. Nguyên tắc thiết kế: quyền dữ liệu trước, filter/search sau

~~~mermaid
flowchart TD
    A[Client gửi điều kiện tìm kiếm] --> B[Xác thực và lấy ngữ cảnh tin cậy]
    B --> C[Xây dựng phạm vi dữ liệu được phép]
    C --> D[Kiểm tra quyền dùng trường và toán tử filter/search]
    D --> E[Truy vấn trên tập dữ liệu đã giới hạn quyền]
    E --> F[Xếp hạng, facet, count, phân trang theo chính sách]
    F --> G[Giảm thiểu dữ liệu phản hồi và kiểm soát cache]
    G --> H[Phản hồi và log an toàn]
~~~

**Thứ tự có ý nghĩa:** không lấy toàn bộ dữ liệu, tính tổng hoặc gợi ý trước rồi mới ẩn các hàng bị cấm ở bước cuối. Các phép tính search, scoring, facet và pagination phải hoạt động trên **tập dữ liệu thực sự được phép truy cập** hoặc theo một chính sách tiết lộ thống kê riêng đã được phê duyệt.

### 5.1. Scope từ server, không tin tenant hoặc owner do client khai báo

Với ứng dụng nhiều tenant, máy chủ xác định tenant từ thông tin đã xác thực và được ủy quyền. Không coi query parameter **tenant_id**, **owner_id**, **role** hay header tự nhập là bằng chứng quyền truy cập.

Ví dụ, nếu một người chỉ được xem phiếu do mình phụ trách trong tenant của mình, mọi truy vấn phải ràng buộc đồng thời điều kiện **tenant hợp lệ** và **assigned_to = người gọi** (trừ các vai trò có quyền rộng hơn đã được chứng thực). Điều kiện này phải có hiệu lực trước khi tính tổng hay gợi ý.

Nếu dùng PostgreSQL Row-Level Security (RLS), có thể dùng như lớp bảo vệ bổ sung, nhưng cần kiểm soát cách truyền danh tính đáng tin cậy vào phiên truy vấn, quyền bypass RLS, connection pooling và kiểm thử quyền. Không coi RLS là đủ nếu ứng dụng còn search index bên ngoài.

### 5.2. Chính sách cho trường và toán tử

| Nhóm trường | Read | Filter/Search | Sort/Facet | Ví dụ cách quyết định |
| --- | --- | --- | --- | --- |
| Trạng thái công việc, ngày tạo đã được cấp quyền | Theo vai trò | Có thể cho phép | Có thể cho phép | Phục vụ workflow được phê duyệt. |
| Họ tên/email trong hồ sơ riêng tư | Hạn chế | Hạn chế riêng | Thường hạn chế | Người hỗ trợ có thể tra đúng hồ sơ được phân công, không tìm trên toàn tổ chức. |
| Chẩn đoán, mức lương, risk_flag | Rất hạn chế | Không mặc định | Không mặc định | Không lọc gián tiếp bằng thuộc tính bị cấm xem. |
| Mã token, mật khẩu, thông tin xác thực | Không trả | Không cho | Không cho | Không tạo index tìm kiếm cho secret. |
| Trường sinh tự do từ metadata | Theo định nghĩa và kiểm duyệt | Chỉ qua allowlist cụ thể | Không tự kích hoạt | Ngăn mở rộng filter khi thêm cột mới. |

**Allowlist** nên quy định riêng trường, toán tử và kiểu dữ liệu. Ví dụ chỉ cho **status in tập giá trị cố định**, **created_after dưới dạng ngày hợp lệ** và **sort_by thuộc danh sách cho phép**; từ chối filter tùy ý vào JSON path, nested property hoặc toán tử truy vấn của engine.

### 5.3. Giới hạn và trả ít metadata cần thiết

Chọn phản hồi có **items** và một con trỏ trang kế tiếp phù hợp, nhưng không mặc định trả **total**, **total_pages**, **facets**, **distinct values** hoặc score chi tiết. Việc giấu total chỉ giảm một kênh; **has_more**, thứ tự, lỗi và số item vẫn có thể tiết lộ thông tin nên cũng cần đánh giá.

Nếu cần thống kê, hãy xác định **ai được phép xem thống kê nào**, phạm vi cohort nào, độ chi tiết nào và có được truy vấn liên tục không. Không coi ngưỡng nhóm nhỏ, làm tròn số hoặc delay phản hồi là bảo đảm đầy đủ.

## 6. Ví dụ API lọc phiếu hỗ trợ có giới hạn quyền

Đoạn Python sau minh họa cách dựng truy vấn SQL trong một backend. Dữ liệu ví dụ thuộc bảng **support_tickets** với các cột: ticket_id, tenant_id, assigned_user_id, status, created_at và normalized_title. Nhân viên thường chỉ được xem phiếu của mình trong tenant; người quản lý được xem phiếu của tenant khi quyền quản lý đã được xác thực.

~~~python
from dataclasses import dataclass
import sqlite3

ALLOWED_STATUS = {"open", "pending", "closed"}
ALLOWED_SORT = {
    "newest": "created_at DESC, ticket_id DESC",
    "oldest": "created_at ASC, ticket_id ASC",
}


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    can_view_tenant_tickets: bool  # Tính từ quyền đã được xác minh ở server.


def search_tickets(
    connection: sqlite3.Connection,
    principal: Principal,
    *,
    status: str | None = None,
    keyword: str | None = None,
    sort: str = "newest",
    limit: int = 20,
) -> list[tuple]:
    if not principal.user_id or not principal.tenant_id:
        raise ValueError("Thiếu ngữ cảnh xác thực")
    if status is not None and status not in ALLOWED_STATUS:
        raise ValueError("Trạng thái không hợp lệ")
    if sort not in ALLOWED_SORT:
        raise ValueError("Kiểu sắp xếp không hợp lệ")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Giới hạn trang không hợp lệ")
    if keyword is not None:
        keyword = keyword.strip()
        if not 3 <= len(keyword) <= 80:
            raise ValueError("Từ khóa không hợp lệ")

    # Tenant lấy từ principal tin cậy, không nhận từ query parameter.
    sql = (
        "SELECT ticket_id, status, created_at "
        "FROM support_tickets WHERE tenant_id = ?"
    )
    values: list[object] = [principal.tenant_id]

    # Phân quyền hàng trước khi áp dụng filter/tìm kiếm.
    if not principal.can_view_tenant_tickets:
        sql += " AND assigned_user_id = ?"
        values.append(principal.user_id)

    if status is not None:
        sql += " AND status = ?"
        values.append(status)

    if keyword is not None:
        # Chỉ tìm trên normalized_title khi chính sách cho phép vai trò này.
        # Tùy sản phẩm, trường tiêu đề có thể cần được kiểm duyệt để tránh PII.
        sql += " AND normalized_title LIKE ?"
        values.append("%" + keyword + "%")

    # ORDER BY lấy từ tập hằng số ở server, không ghép input tùy ý.
    sql += " ORDER BY " + ALLOWED_SORT[sort] + " LIMIT ?"
    values.append(limit)
    return connection.execute(sql, values).fetchall()
~~~

**Đọc đúng phạm vi ví dụ:**

- Đoạn mã minh họa **ràng buộc tenant, giới hạn hàng, allowlist filter, parameterized SQL và danh sách trường trả về tối thiểu**. Các trường được dùng để lọc và tìm kiếm đều cần được policy cho phép; nếu tiêu đề có PII, phải xử lý hoặc cấm tìm trên trường đó.
- Giá trị **can_view_tenant_tickets** phải do cơ chế phân quyền tin cậy xác định, **không** nhận từ body hoặc query do client tự khai. Nếu phân quyền theo nhóm, phòng ban, trạng thái hay hồ sơ chuyên biệt, cần bổ sung các ràng buộc tương ứng.
- **LIKE** có thể coi ký tự % và _ là wildcard; tùy mục tiêu có thể phải escape wildcard hoặc sử dụng full-text search đã kiểm soát. Mã này chưa triển khai rate limit, cursor, kiểm soát thống kê, auditing, hay xử lý đồng bộ search index.
- Không trả **COUNT(*)** hoặc facet trong ví dụ vì endpoint chỉ cần danh sách phiếu được phép xem. Nếu sản phẩm cần tổng, phải thiết kế quyền và rủi ro suy diễn riêng.
- Không nên áp dụng nguyên mẫu SQLite này cho production mà không xử lý xác thực, truy vấn thực tế, phân trang an toàn, dữ liệu đầu vào và kiểm thử hệ thống.

### 6.1. Vì sao không thể “lọc quyền ở bước cuối”?

Phản ví dụ về thứ tự xử lý sai:

~~~text
1. Search toàn bộ index của tổ chức với điều kiện nhạy cảm.
2. Tính total, facets và top_score trên mọi bản ghi tìm được.
3. Sau đó chỉ xóa các item bị cấm khỏi response.items.
4. Trả total và facet như cũ.
~~~

Người dùng không thấy item bị cấm nhưng **total, facet và score đã chịu ảnh hưởng của item đó**. Cách xử lý đúng là giới hạn tập tài liệu được phép ngay khi truy vấn engine, trước khi tính mọi kết quả phụ. Trong trường hợp nghiệp vụ chỉ cho phép aggregate mà không cho phép dữ liệu hàng, cần một **chính sách xuất số liệu thống kê riêng**, không tái sử dụng quyền list item một cách tùy tiện.

### 6.2. Khi dùng Elasticsearch, OpenSearch hoặc công cụ search ngoài

Điều kiện truy vấn phải có **bộ lọc bắt buộc do server tạo** theo tenant và ACL tài liệu. Bộ lọc này áp dụng đồng nhất cho hits, suggestions, aggregations, highlighting và vector/hybrid search; kiểm tra cả các tính năng engine có thực hiện gợi ý hoặc thu thập từ điển độc lập với bộ lọc hits hay không.

Không để client gửi thẳng DSL của engine với các trường tùy ý. Cân nhắc phân tách index nếu cần để giảm phạm vi dữ liệu, nhưng vẫn phải kiểm tra ACL ở đường đọc. Khi tài liệu đổi người sở hữu, bị thu hồi quyền hoặc yêu cầu xóa, **index, bản sao tìm kiếm, autocomplete và cache** phải được cập nhật/thu hồi đúng quy trình. Chỉ sửa quyền trên cơ sở dữ liệu gốc chưa đủ nếu index vẫn trả nội dung cũ.

## 7. Bảo vệ các tính năng phụ của search

### 7.1. Total, facets và thống kê

Một báo cáo tổng hợp được phép xem không nhất thiết được phép mở rộng thành mọi bộ lọc có độ chi tiết tùy ý. Những cách giảm thiểu cần đánh giá theo từng trường hợp:

- Dùng **tập thống kê được định nghĩa trước** thay vì cho phép người dùng ghép mọi điều kiện.
- Không trả kết quả của nhóm quá nhỏ, đồng thời xét **các truy vấn lân cận hoặc chồng lấn** có thể lấy hiệu.
- Giảm độ chi tiết thời gian, địa điểm, nhóm tuổi và hạn chế kết hợp thuộc tính nhạy cảm.
- Giới hạn truy vấn theo người dùng, tenant, mục đích, độ rộng cửa sổ và phạm vi truy cập.
- Khi cần bảo đảm toán học cho thống kê, xem xét **differential privacy** được thiết kế đúng với đơn vị bảo vệ, cơ chế nhiễu và ngân sách quyền riêng tư được quản lý; không gọi phép làm tròn hay thêm nhiễu tùy ý là differential privacy.

**K-anonymity, che ô nhỏ và làm tròn số không đủ cho mọi tập truy vấn**, đặc biệt khi nhiều lần trả kết quả có thể được so sánh. Rate limiting cũng không ngăn một truy vấn đơn lẻ gây rò rỉ nghiêm trọng.

### 7.2. Autocomplete, suggestions và tìm kiếm mờ

Gợi ý cần chạy trên tài liệu hoặc từ điển đã được cấp quyền. Không xây bộ từ điển toàn hệ thống chứa họ tên, email hoặc nội dung tài liệu bí mật rồi để mọi tenant cùng tra cứu. Kiểm soát độ dài từ khóa, số gợi ý và khả năng truy vấn ký tự đại diện. Với hệ thống có dữ liệu đặc biệt nhạy cảm, có thể tắt tính năng gợi ý trên trường đó, hoặc chỉ dùng danh mục công khai đã được phê duyệt.

Fuzzy search, tìm kiếm ngữ nghĩa và embedding cũng cần bảo vệ: điểm tương đồng, snippet, highlight hoặc trích dẫn của tài liệu bị cấm có thể lộ thông tin nếu pipeline không lọc theo quyền ở tầng retrieval. Không dùng một mô hình ngôn ngữ để diễn giải nội dung tài liệu mà người gọi không có quyền truy cập.

### 7.3. Pagination và cursor

**Offset**, **total_pages** và **has_more** có thể tiết lộ quy mô hoặc biến động tập kết quả. Con trỏ trang nên là giá trị không dễ giả mạo, có thời hạn, gắn với **ngữ cảnh người dùng/tenant, filter và sort hợp lệ** khi cần; không lấy cursor như giấy phép bỏ qua bước phân quyền ở request kế tiếp. Dù dùng cursor, mỗi trang vẫn phải thực thi chính sách đọc hiện hành.

Nếu cursor mã hóa ID/khóa sort nhạy cảm, cần ký hoặc bảo vệ nội dung phù hợp; mã hóa base64 đơn thuần không bảo mật giá trị. Việc quay lại một cursor sau khi bị thu hồi quyền phải tuân theo chính sách quyền mới.

### 7.4. Lỗi và khác biệt thời gian

Đối với tài nguyên không được phép biết là có tồn tại, có thể thống nhất mã phản hồi và thông điệp cho trường hợp ngoài phạm vi truy cập. Tuy nhiên không nhất thiết phải làm mọi endpoint có thời gian đáp ứng giống nhau tuyệt đối; cần đánh giá xem chênh lệch ổn định có tạo kênh phụ đáng kể không, đặc biệt với ID dễ đoán hoặc truy vấn tập nhỏ.

Tránh thông báo chi tiết kiểu “Mã hồ sơ hợp lệ nhưng hồ sơ thuộc tenant khác” ở kênh client. Chi tiết phục vụ điều tra có thể nằm trong audit log được bảo vệ và giới hạn lưu giữ.

### 7.5. Cache và CDN

Kết quả search mang tính cá nhân hoặc tenant không được chia sẻ bằng cache key chỉ gồm URL khi phản hồi phụ thuộc quyền của người gọi. Cần chọn đúng chế độ private/no-store nếu phù hợp, hoặc cache có khóa ràng buộc ngữ cảnh chính sách với quy tắc invalidation rõ ràng. Kiểm tra cache ở gateway, reverse proxy, search service, CDN và phía client.

Khi quyền thay đổi hoặc hồ sơ bị xóa, phải có đường làm mất hiệu lực kết quả và gợi ý cũ. **Cache hit** không được bỏ qua kiểm tra quyền với dữ liệu nhạy cảm.

## 8. Môi trường microservices: tránh chính sách lệch nhau

Giả sử service **patients** kiểm tra quyền đúng ở endpoint đọc hồ sơ, nhưng service **analytics** cho phép facet theo phòng khám trên toàn kho; hoặc service **search** vẫn giữ document đã bị service nguồn thu hồi quyền. Khi đó kẻ quan sát có thể đi đường vòng qua service phụ.

### 8.1. Ranh giới cần giữ đồng bộ

| Thành phần | Rủi ro nếu thiếu nhất quán | Kiểm soát chính |
| --- | --- | --- |
| API gateway | Chỉ kiểm tra đăng nhập nhưng không kiểm tra quyền dữ liệu | Authentication ở biên; authorization theo đối tượng ở service chịu trách nhiệm. |
| Search service | Index lưu dữ liệu vượt tenant hoặc ACL lỗi thời | Scope cưỡng chế từ ngữ cảnh tin cậy, lọc tài liệu trước scoring/aggregation. |
| Analytics service | Nhận truy vấn thống kê tùy ý, dùng dữ liệu rộng hơn quyền | Chính sách quyền thống kê, độ chi tiết, kiểm soát phép lấy hiệu. |
| Autocomplete service | Trả từ điển xây từ toàn kho dữ liệu | Nguồn gợi ý công khai hoặc tập dữ liệu theo quyền được xác minh. |
| Export service | Xuất nhiều cột/bản ghi hơn danh sách trên UI | Phân quyền và allowlist độc lập; không dựa vào mask tại frontend. |
| Cache/queue | Dữ liệu từ tenant này hiển thị cho tenant khác; quyền cũ còn tồn tại | Khóa cache theo policy, kiểm tra TTL/invalidation và đường xử lý sự kiện quyền. |
| Log/APM | Ghi nguyên search term, email, token, filter nhạy cảm | Giảm dữ liệu log, redaction tại nguồn, bảo vệ audit và retention. |

### 8.2. Không coi service-to-service authentication là đủ

Một service có thể được phép kết nối tới search index nhưng vẫn không được tự do thực hiện mọi truy vấn cho mọi người dùng. Chuyển **ngữ cảnh người gọi và quyền đã xác minh** qua ranh giới nội bộ bằng cơ chế tin cậy, giới hạn mục đích và quyền service account. Kiểm tra authorization ở điểm chịu trách nhiệm cho tài nguyên; không tin tùy ý header người gọi tự gửi đến public API.

Các tác vụ nền, báo cáo theo lịch hoặc consumer sự kiện cần **service principal và phạm vi truy cập riêng**, không mượn một tài khoản quản trị toàn cục làm mặc định. Quyền của một người dùng bị thu hồi phải được áp dụng đồng bộ ở các dịch vụ liên quan.

## 9. Kiểm thử các kịch bản suy diễn bằng dữ liệu giả lập

Không kiểm thử bằng cách cố ý liệt kê hồ sơ người thật hay liên tục thăm dò thuộc tính nhạy cảm trong production. Chuẩn bị fixture giả lập, hoặc môi trường kiểm thử được cấp phép, với ít nhất:

- **Tenant A** và **Tenant B** có dữ liệu phân biệt.
- **User A1** chỉ xem bản ghi của mình, **A-manager** có quyền theo nhóm, **B1** thuộc tenant khác.
- Một bản ghi có thuộc tính cần bảo vệ mà không ai ngoài vai trò được cấp quyền được phép biết.
- Một trường hợp nhóm nhỏ, một cặp truy vấn chồng lấn và một tài liệu vừa bị thu hồi quyền.

### 9.1. Ma trận kiểm tra tối thiểu

| Kiểm tra | Điều kiện giả lập | Kỳ vọng |
| --- | --- | --- |
| Ranh giới tenant | B1 truy vấn ID, filter hoặc từ khóa chỉ có ở Tenant A | Không nhận tài liệu, count, facet hay gợi ý tiết lộ A. |
| Ranh giới theo người | A1 truy vấn một phiếu chỉ A-manager xem được | Không nhận item hoặc tín hiệu xác nhận tồn tại vượt chính sách. |
| Trường bị cấm | A1 thử filter/sort/facet theo cờ nhạy cảm | Bị từ chối theo chính sách; không phản hồi khác biệt tiết lộ giá trị. |
| Tổng và nhóm nhỏ | Analyst xem report có nhóm giả lập chỉ một người | Không tiết lộ cá nhân qua total/facet theo chính sách báo cáo. |
| Truy vấn chồng lấn | Hai báo cáo hợp lệ có thể lấy hiệu ra một cá nhân | Chính sách thống kê xử lý được nguy cơ tổ hợp truy vấn. |
| Autocomplete | Từ khóa giả lập chỉ tồn tại trong tài liệu bị cấm | Không gợi ý nội dung, tên hoặc ID từ tài liệu đó. |
| Sorting và pagination | Thay sort/cursor để tiếp cận bản ghi bị cấm | Mọi trang giữ đúng quyền; không bị ảnh hưởng bởi bản ghi ngoài phạm vi. |
| Thu hồi quyền | Quyền xem tài liệu bị xóa sau khi đã tạo index/cache | Search, facet, gợi ý, cache không còn trả dữ liệu cũ. |
| Export | Dùng quyền viewer tải dữ liệu hoặc báo cáo | Export không vượt phạm vi và cột được phép. |
| Log | Search chứa giá trị thử định danh | Log không giữ search term/PII không cần thiết; audit có mục đích và giới hạn. |

### 9.2. Kiểm tra số liệu mà không làm lộ dữ liệu thật

Nên thu thập **pass/fail theo test case**, mức quyền, route, loại đầu ra và số lượng trường hợp vi phạm. Nếu phát hiện dữ liệu nhạy cảm trong log hoặc response, bằng chứng cần được biên tập và lưu trong phạm vi có kiểm soát. Ghi rõ bản build, thời điểm, principal giả lập, chính sách kỳ vọng và kết quả thật để có thể kiểm tra lại sau khi sửa.

Test âm tính chỉ ra chưa phát hiện rò rỉ ở những trường hợp đã kiểm, **không chứng minh không có mọi kênh suy diễn**. Thay đổi bộ lọc, index mapping, quyền, search engine hoặc phạm vi chia sẻ đều có thể mở kênh mới.

## 10. Checklist thiết kế và rà soát API

Trước khi đưa một chức năng filter/search có dữ liệu cá nhân vào production, hãy đối chiếu:

- [ ] Mục đích tìm kiếm rõ ràng; người dùng có thật sự cần số đếm, facet, score hay tìm trên từng thuộc tính không?
- [ ] Ngữ cảnh người gọi, tenant và quyền được lấy từ nguồn xác thực tin cậy, không lấy từ tham số tự khai?
- [ ] Quyền trên bản ghi được thực thi **trước** tìm kiếm, xếp hạng, thống kê và phân trang?
- [ ] Có allowlist trường, toán tử, điều kiện filter, độ dài truy vấn, sort và export theo vai trò?
- [ ] Trường bị cấm đọc có bị chặn cả **filter, sort, facet, highlight và suggestion**?
- [ ] Mọi truy vấn có giới hạn chi phí, số kết quả và tần suất hợp lý, kèm kiểm soát hành vi lạm dụng?
- [ ] Các báo cáo tổng hợp có xét nhóm nhỏ, truy vấn chồng lấn, differencing và nhiều lần phát hành?
- [ ] Search index, vector store, autocomplete và các dịch vụ phụ có quyền và dữ liệu đồng bộ với nguồn không?
- [ ] Cache/cursor có gắn ngữ cảnh chính sách, thay đổi quyền có làm mất hiệu lực dữ liệu cũ?
- [ ] Lỗi, tổng trang, has_more và thời gian phản hồi có bị lợi dụng làm tín hiệu ngoài quyền không?
- [ ] Search term, filter chứa PII hoặc secret có bị ghi vào log, tracing, analytics và công cụ bên thứ ba không?
- [ ] Quy trình quyền của chủ thể dữ liệu, retention và deletion áp dụng cho index, cache, bản sao và log liên quan?
- [ ] Đã kiểm thử ít nhất hai tenant, nhiều vai trò, một bản ghi nhạy cảm giả lập và tình huống thu hồi quyền?
- [ ] Có quyết định đánh giá tác động quyền riêng tư khi quy mô, tính nhạy cảm hoặc kiểu xử lý đòi hỏi theo quy định áp dụng?

## 11. Bài tập tình huống

### Tình huống A — Ẩn kết quả nhưng giữ total

Một API chỉ trả ba phiếu gần nhất được cấp quyền. Dù người gọi không được xem hồ sơ thuộc nhóm khác, trường **total** vẫn tính trên toàn bộ bản ghi phù hợp từ khóa trước khi áp dụng quyền.

**Câu hỏi:** Có rò rỉ không? Nên đặt phép tính total ở đâu?

**Gợi ý:** Có thể rò rỉ sự hiện diện và quy mô của nhóm không được phép. Nếu total là cần thiết và được phép, chỉ tính trên tập đã được giới hạn quyền. Nếu có báo cáo thống kê riêng, phải thiết kế chính sách tiết lộ phù hợp thay vì dùng total toàn cục.

### Tình huống B — Search không trả trường lương

Người dùng thấy danh sách nhân viên nhưng không được xem lương. API lại cho phép filter theo **salary_above** và trả danh sách nhân viên khớp điều kiện.

**Câu hỏi:** Chỉ ẩn trường lương khỏi JSON đã đủ chưa?

**Gợi ý:** Chưa. Filter theo lương có thể tiết lộ quan hệ lớn/nhỏ, kể cả khi không có trường salary trong response. Phải kiểm tra quyền **filter/sort theo lương** độc lập với quyền xem hàng và trả trường.

### Tình huống C — Gợi ý tìm kiếm trên toàn kho

Autocomplete index trộn tên tài liệu công khai và tài liệu nội bộ của nhiều tenant, trong khi kết quả search chính đã kiểm tra tenant rất chặt.

**Câu hỏi:** Vấn đề nằm ở đâu?

**Gợi ý:** Suggestion là một đầu ra riêng; từ điển gợi ý không được phép chứa hoặc để lộ dữ liệu từ tài liệu ngoài quyền. Cần lọc tại nguồn gợi ý, phân tách dữ liệu hoặc chỉ sử dụng từ điển công khai phù hợp.

### Tình huống D — Cache sau khi thu hồi quyền

Người dùng có quyền đọc một phiếu lúc 09:00. Quyền bị thu hồi lúc 09:10 nhưng kết quả tìm kiếm đã cache vẫn trả phiếu đó lúc 09:15.

**Câu hỏi:** Cache cần đáp ứng những nguyên tắc nào?

**Gợi ý:** Cache phải gắn với phạm vi người dùng/quyền, có cơ chế invalidation hoặc kiểm tra quyền lại khi phục vụ dữ liệu nhạy cảm. TTL ngắn không thay thế kiểm tra quyền nếu yêu cầu thu hồi hiệu lực ngay.

## 12. Câu hỏi tự kiểm tra

1. Vì sao API không trả **items** nhưng vẫn trả **total = 1** có thể rò rỉ thông tin?
2. Nếu người dùng được xem một danh sách, họ có tự động được phép filter hoặc sort theo trường nhạy cảm của các hàng đó không?
3. Tại sao chặn các nhóm nhỏ tại từng response không đủ khi cho phép truy vấn thống kê chồng lấn?
4. Với search index bên ngoài cơ sở dữ liệu gốc, quyền tài liệu cần được áp dụng ở thời điểm nào?
5. Những bản sao nào ngoài search API chính cần được kiểm tra sau khi thu hồi quyền hoặc xóa một hồ sơ?

**Gợi ý đáp án:** (1) Số đếm có thể xác nhận sự hiện diện hoặc một thuộc tính của cá nhân. (2) Không; quyền filter/sort/aggregate là quyền riêng cần kiểm soát. (3) Hiệu hoặc giao của nhiều tổng có thể cô lập một người. (4) Trước khi trả hits, suggestions, scores, facet và count, đồng thời cập nhật index khi quyền thay đổi. (5) Cache, autocomplete, vector/search index, export, analytics, snapshot và log liên quan theo quy định áp dụng.

## 13. Ghi nhớ

**Filter và search có thể tiết lộ dữ liệu dù không trả hồ sơ cá nhân trực tiếp.** Số lượng, thứ tự, gợi ý, thống kê, thời gian phản hồi và những thay đổi giữa các truy vấn đều có thể trở thành kênh suy diễn. Vì vậy, bảo vệ quyền riêng tư cần được áp dụng ở tầng truy vấn và mọi dịch vụ phụ, không chỉ ở lớp hiển thị hay ở bước loại trường khỏi JSON.

Một thiết kế theo **Privacy by Design** sẽ xác định mục đích, đặt scope dữ liệu được phép từ ngữ cảnh tin cậy, kiểm soát riêng quyền dùng từng trường để lọc/tìm/sắp xếp/tổng hợp, giảm metadata trả về, bảo vệ search index/cache/export/log, quản lý quyền và lưu giữ theo vòng đời, đồng thời kiểm thử các tình huống suy diễn với dữ liệu giả lập trước và sau khi hệ thống thay đổi.
