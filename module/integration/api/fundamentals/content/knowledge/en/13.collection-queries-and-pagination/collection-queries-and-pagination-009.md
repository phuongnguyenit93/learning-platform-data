# Tổng số bản ghi, chi phí đếm và kỳ vọng độ chính xác

Một API trả về 20 đơn hàng trong một trang không có nghĩa chỉ tồn tại 20 đơn hàng. Để làm giao diện phân trang hoặc đồng bộ dữ liệu, client thường muốn biết **còn trang tiếp theo hay không**, **đang xem bao nhiêu phần tử**, thậm chí **tổng cộng bao nhiêu phần tử khớp truy vấn**. Nhưng những câu hỏi này có chi phí và mức độ chính xác rất khác nhau.

Trong chương **Thiết kế truy vấn, tập hợp và phân trang** thuộc module **INTEGRATION_API_FUNDAMENTALS**, chúng ta xem API là hợp đồng giữa các hệ thống. Bài học tập trung vào cách diễn đạt **tổng số bản ghi**, lựa chọn **đếm chính xác, đếm ước lượng hoặc không cung cấp tổng số**, và quản lý kỳ vọng khi bộ lọc phức tạp hoặc dữ liệu đang thay đổi. Các ví dụ dùng API đơn hàng để minh họa, nhưng nguyên tắc cũng áp dụng cho tìm kiếm sản phẩm, báo cáo giao dịch và truy vấn hồ sơ lớn.

## 1. Cần phân biệt “số bản ghi của trang” và “tổng số bản ghi”

Giả sử client yêu cầu:

~~~http
GET /v1/orders?status=paid&limit=20 HTTP/1.1
Accept: application/json
~~~

Có ít nhất bốn khái niệm cần tách riêng:

| Khái niệm | Ví dụ | Phạm vi và ý nghĩa |
| --- | --- | --- |
| **page size / limit** | **20** | Số phần tử tối đa client yêu cầu hoặc server thực tế áp dụng cho một trang |
| **returned_count** | **20** | Số phần tử *thực tế* trong mảng dữ liệu của trang hiện tại |
| **has_more** | **true** | Tín hiệu có thể đi đến trang tiếp theo theo cơ chế phân trang đã công bố |
| **total_count** | **18.342** | Số tài nguyên khớp bộ lọc trong **toàn tập kết quả**, theo phạm vi, thời điểm và phương pháp đếm xác định |

Ví dụ: **returned_count = 20** và **has_more = true** không cho biết **total_count** là 21, 10.000 hay 1.000.000. Tương tự, **limit = 20** không có nghĩa server chắc chắn trả đúng 20 phần tử: trang cuối có thể ít hơn, còn giới hạn và chính sách phân trang phải được tài liệu hóa.

**Tổng số được tính trên tập nào?** Với URI trên, một định nghĩa hữu ích là: “số *đơn hàng duy nhất*, có **status = paid**, mà người gọi được quyền xem, sau khi áp dụng các bộ lọc khác, tại một thời điểm hoặc ảnh chụp nhất định”. Nếu định nghĩa thiếu bộ lọc, tenant hoặc quyền truy cập, client sẽ hiểu sai kết quả và có thể nhận thông tin không được phép biết.

### 1.1. Ví dụ phản hồi có phân trang nhưng không cần tổng số

~~~json
{
  "data": [
    {"id": "ord_901", "status": "paid"},
    {"id": "ord_902", "status": "paid"}
  ],
  "meta": {
    "returned_count": 2,
    "pagination": {
      "limit": 2,
      "has_more": true,
      "next_cursor": "cursor_example_02"
    }
  },
  "links": {
    "next": "/v1/orders?status=paid&limit=2&cursor=cursor_example_02"
  }
}
~~~

Trong ví dụ này, client có thể tiếp tục đồng bộ theo **links.next** mà **không cần biết tổng số bản ghi**. Đây thường là nhu cầu thực tế quan trọng nhất của các ứng dụng lấy dữ liệu theo từng đợt. Cursor là token **opaque**: client không nên giải mã hoặc tự tạo cursor từ các ID bên trong.

**has_more** có thể được xác định bằng cách lấy tối đa **limit + 1** phần tử theo thứ tự phân trang ổn định: trả tối đa **limit** phần tử và dùng phần tử dư để biết có trang tiếp theo. Cách này có thể tránh phải đếm toàn bộ tập kết quả. Nó vẫn cần truy vấn và kiểm tra quyền đúng; bản thân **has_more** không bảo đảm toàn bộ các trang tương lai là một ảnh chụp bất biến.

## 2. Ba mức cam kết về tổng số

Không phải API nào cũng nên hứa **total_count** luôn chính xác và sẵn có. Người thiết kế cần chọn một mức cam kết có thể duy trì khi dữ liệu tăng và hệ thống phân tán:

| Mức cam kết | Ý nghĩa | Tình huống phù hợp |
| --- | --- | --- |
| **Chính xác (exact)** | Số lượng phần tử khớp tiêu chí trong phạm vi và thời điểm xác định | Báo cáo kiểm toán, đối soát, số liệu dùng để quyết định nghiệp vụ |
| **Ước lượng (estimated)** | Một giá trị xấp xỉ từ thống kê, lấy mẫu, chỉ mục tìm kiếm hoặc dữ liệu tổng hợp | Trang tìm kiếm lớn, hiển thị quy mô tương đối, giao diện khám phá |
| **Không cung cấp (unavailable/omitted)** | API không cam kết có số đếm tại truy vấn này | Duyệt dữ liệu bằng cursor, danh sách có bộ lọc tốn kém hoặc chi phí đếm không tương xứng |

Một mức bổ sung thường hữu ích là **cận dưới (lower bound)**, ví dụ “có ít nhất 10.000 bản ghi”. Con số này không phải ước lượng thống kê cũng không phải tổng chính xác. Nếu dùng, hợp đồng phải nói rõ giá trị là cận dưới; tuyệt đối không trả nó như **total_count = 10.000** mà không có định nghĩa.

Độ chính xác không đồng nghĩa độ mới: một số đếm **chính xác tại 09:00** có thể đã cũ khi client đọc lúc 09:05; một số đếm **ước lượng vừa được tạo** có thể mới hơn nhưng kém chính xác hơn về mặt số học.

### 2.1. Công bố mức chính xác trong response

Một quy ước minh họa cho endpoint có hỗ trợ số đếm:

~~~json
{
  "data": [
    {"id": "ord_901", "status": "paid"},
    {"id": "ord_902", "status": "paid"}
  ],
  "meta": {
    "returned_count": 2,
    "pagination": {
      "limit": 2,
      "has_more": true,
      "next_cursor": "cursor_example_02"
    },
    "count": {
      "value": 18342,
      "kind": "exact",
      "computed_at": "2026-11-27T08:00:00Z"
    }
  },
  "links": {
    "next": "/v1/orders?status=paid&limit=2&cursor=cursor_example_02"
  }
}
~~~

**count.kind** là quy ước của API này, không phải thuộc tính mặc định của JSON, HTTP hay OpenAPI. Trường **computed_at** chỉ thời điểm phép đếm được thực hiện/hoàn tất theo hợp đồng; **nó không tự chứng minh dữ liệu của trang và phép đếm được đọc từ cùng một snapshot**. Nếu có yêu cầu cùng snapshot, API phải thực thi cơ chế nhất quán tương ứng và công bố ranh giới rõ ràng.

Trong một phản hồi khác, API có thể trả ước lượng:

~~~json
{
  "meta": {
    "count": {
      "value": 18000,
      "kind": "estimated",
      "computed_at": "2026-11-27T07:55:00Z"
    }
  }
}
~~~

Giá trị **18.000** chỉ minh họa số ước lượng. Client nên hiển thị như “Khoảng 18.000 kết quả”, không viết thành “Chính xác 18.000 kết quả” hoặc dùng nó làm ràng buộc nghiệp vụ.

Khi không thể tính:

~~~json
{
  "meta": {
    "count": {
      "value": null,
      "kind": "unavailable"
    }
  }
}
~~~

**null** có nghĩa là **không có thông tin đếm**, khác hoàn toàn với **0** là *đã đếm và xác định không có bản ghi*. API cũng có thể bỏ hẳn **count** nếu hợp đồng quy định trường này tùy chọn; cần thống nhất một cách để client không suy đoán.

Một schema đơn giản cho các biến thể trên:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "oneOf": [
    {
      "type": "object",
      "required": ["value", "kind", "computed_at"],
      "properties": {
        "value": {"type": "integer", "minimum": 0},
        "kind": {"const": "exact"},
        "computed_at": {"type": "string", "format": "date-time"}
      }
    },
    {
      "type": "object",
      "required": ["value", "kind", "computed_at"],
      "properties": {
        "value": {"type": "integer", "minimum": 0},
        "kind": {"const": "estimated"},
        "computed_at": {"type": "string", "format": "date-time"}
      }
    },
    {
      "type": "object",
      "required": ["value", "kind"],
      "properties": {
        "value": {"type": "null"},
        "kind": {"const": "unavailable"}
      }
    }
  ]
}
~~~

Schema minh họa xác định sự kết hợp giữa **kind** và kiểu của **value**; chưa khóa mọi trường bổ sung hoặc mọi mối quan hệ với phần phân trang. Hợp đồng thực tế cần mô tả rõ khi nào count được yêu cầu, có thể thiếu, và bộ lọc nào được áp dụng. Với trường **format: date-time**, cần bật kiểm tra format nếu công cụ JSON Schema không kiểm tra mặc định.

## 3. Vì sao đếm có thể đắt hơn lấy một trang?

Giả sử client chỉ cần **20 đơn hàng mới nhất** thỏa bộ lọc **status=paid**. Cơ sở dữ liệu có thể sử dụng chỉ mục phù hợp để truy cập một vùng nhỏ dữ liệu, đọc 21 bản ghi và trả về 20 bản ghi đầu. Nhưng để biết **tổng số đơn hàng khớp bộ lọc**, hệ thống có thể phải kiểm tra lượng dữ liệu lớn hơn nhiều.

Ví dụ minh họa SQL cho một hệ quản trị quan hệ:

~~~sql
-- Lấy một trang với 1 phần tử dư để xác định has_more.
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND deleted_at IS NULL
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

Để lấy số đếm chính xác trên *cùng định nghĩa tập kết quả*:

~~~sql
SELECT COUNT(*) AS total_count
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND deleted_at IS NULL;
~~~

Các giá trị **:tenant_id**, **:status** và giới hạn phải được truyền bằng cơ chế tham số hóa phù hợp, không nối trực tiếp chuỗi nhập của người dùng vào SQL. Hai truy vấn phải dùng cùng quy tắc lọc về mặt ngữ nghĩa và phân quyền. Trong hệ thống có row-level security hoặc kiểm soát quyền ở tầng ứng dụng, việc áp dụng các quy tắc này cho phép đếm cần được kiểm tra kỹ.

### 3.1. Những yếu tố làm tăng chi phí count

| Tình huống | Vì sao có thể tốn kém? |
| --- | --- |
| **Bộ dữ liệu rất lớn** | Phải xem xét nhiều bản ghi hoặc mục chỉ mục phù hợp để tính chính xác |
| **Bộ lọc có độ chọn lọc thấp** | Phần lớn bản ghi khớp; đếm vẫn cần xác định số lượng dù chỉ trả ít phần tử |
| **Join nhiều bảng** | Có thể phát sinh phép nối lớn, cần loại bản ghi trùng hoặc tính tổng trên tài nguyên duy nhất |
| **Tìm kiếm toàn văn/đa điều kiện** | Bộ máy tìm kiếm có thể ưu tiên lấy top kết quả hơn là tính toàn bộ số khớp chính xác |
| **Phân quyền theo từng dòng** | Count chỉ được tính trên tài nguyên caller có quyền thấy; điều kiện quyền có thể phức tạp |
| **Sharding hoặc nhiều service** | Cần gom kết quả từ nhiều phân vùng, chịu độ trễ mạng và ranh giới nhất quán |
| **Nguồn dữ liệu thay đổi liên tục** | Phải quyết định phép đếm phản ánh thời điểm nào, và có cần snapshot nhất quán không |
| **Nhiều request cùng yêu cầu exact count** | Chi phí lặp lại có thể tiêu thụ CPU/I/O, gây tranh chấp tài nguyên và tăng độ trễ truy vấn khác |

**Không nên khẳng định COUNT(*) lúc nào cũng quét toàn bộ bảng.** Tùy cơ sở dữ liệu, điều kiện, loại chỉ mục, thống kê và dữ liệu đang nằm trong cache, phép đếm có thể chạy khá nhanh hoặc tận dụng index-only scan/cơ chế tối ưu khác. Tuy nhiên, trả về 20 dòng thường có khả năng **dừng sớm**, còn exact count phải chứng minh số phần tử của toàn tập khớp điều kiện; với truy vấn khó, chi phí có thể lớn hơn nhiều.

Đặc biệt, nếu một đơn hàng có ba dòng hàng và phép nối tạo ba dòng SQL, **COUNT(*)** trên kết quả join có thể đếm **ba dòng**, trong khi yêu cầu nghiệp vụ là **một đơn hàng duy nhất**. Cần thiết kế truy vấn đếm tương đương với tài nguyên được trả về, có thể dùng **COUNT(DISTINCT orders.id)** hoặc cấu trúc truy vấn khác khi phù hợp.

### 3.2. Khác biệt giữa độ trễ trang và độ trễ count

Một endpoint trả dữ liệu trang kèm exact count có thể bị giới hạn bởi bước chậm nhất:

~~~text
Truy vấn trang: lấy tối đa 21 phần tử theo chỉ mục phù hợp
Truy vấn count: kiểm tra toàn bộ tập khớp bộ lọc
API response: phụ thuộc cả hai nếu buộc phải có exact count
~~~

Trong thực tế, độ trễ phải được **đo bằng workload và dữ liệu thật**: phân phối số bản ghi, bộ lọc phổ biến, thời gian cao điểm, cache, phân quyền và kế hoạch truy vấn. Không thể suy ra một ngưỡng “đếm luôn rẻ” chỉ từ tổng số dòng của bảng.

## 4. Count phải phản ánh đúng bộ lọc và phạm vi quyền

Một số đếm chỉ hữu ích nếu client biết chính xác nó đang đếm cái gì. Với:

~~~http
GET /v1/orders?status=paid&from=2026-11-01&to=2026-11-30&limit=50 HTTP/1.1
~~~

**total_count** có thể được định nghĩa là số đơn hàng *khớp cả ba điều kiện* **status**, **from**, **to** mà caller được xem. Nó **không** phải tổng tất cả đơn hàng của công ty, không phải tổng số của riêng trang và không phải tổng số trên tất cả các tenant.

Cần làm rõ:

1. **Bộ lọc:** count có áp dụng đầy đủ filter, search term, tình trạng soft-delete và phạm vi ngày không?
2. **Phạm vi quyền:** count có loại những bản ghi caller không được xem và dữ liệu của tenant khác không?
3. **Đơn vị đếm:** số *tài nguyên duy nhất*, số dòng kết quả SQL, số nhóm aggregate, hay số sự kiện?
4. **Thời gian:** count dựa trên dữ liệu hiện hành, replica có độ trễ, snapshot cố định hay bản tổng hợp định kỳ?
5. **Loại bản ghi:** bản nháp, bản lưu trữ, bản hủy hoặc bản đã xóa mềm có được tính không?

Thậm chí một con số tổng cũng có thể tiết lộ thông tin. Ví dụ người gọi không được xem đơn hàng của tenant khác nhưng nhận được tổng số đơn hàng của toàn bộ hệ thống: đây có thể là **rò rỉ thông tin qua metadata**. Các phép đếm phải tuân thủ kiểm soát quyền như chính tập tài nguyên được truy vấn.

Với thống kê ước lượng dựa trên toàn bộ bảng, cũng không được lấy ước lượng toàn cục rồi gắn nhãn như thể đó là tổng số **đã lọc theo quyền caller**.

## 5. “Exact” là chính xác tại *thời điểm nào*?

Khi dữ liệu cập nhật liên tục, total count ở hai request có thể khác nhau mà không có lỗi. Một đơn hàng mới được tạo, một đơn hàng đổi trạng thái, hoặc quyền truy cập thay đổi đều có thể khiến số khớp bộ lọc biến động.

### 5.1. Trang và count có thể thuộc hai thời điểm khác nhau

Giả sử server:

1. Đọc một trang 20 đơn hàng tại thời điểm **T1**.
2. Một giao dịch khác tạo thêm đơn hàng thỏa bộ lọc.
3. Thực hiện **COUNT(*)** tại **T2** rồi trả response.

Con số tại T2 có thể chính xác tại T2, nhưng không nhất thiết biểu diễn cùng ảnh chụp với trang đã lấy tại T1. **Hai truy vấn chạy trong cùng một request HTTP không tự động có cùng snapshot đọc.** Nếu nghiệp vụ yêu cầu nhất quán, server cần dùng cơ chế đọc nhất quán thích hợp (ví dụ một transaction với snapshot isolation phù hợp trong hệ quản trị hỗ trợ) hoặc kiến trúc ảnh chụp dữ liệu tương đương.

Trong hệ thống phân tán, **một transaction ở một database không bảo đảm snapshot nhất quán xuyên nhiều service**. Các nguồn có đồng hồ, độ trễ sao chép và chính sách ghi khác nhau; API cần công bố phạm vi nhất quán thực sự mà nó hỗ trợ.

### 5.2. Qua nhiều trang, tổng số không phải cam kết tập cố định

Ngay cả khi trang đầu có **count.kind = exact**, client dùng cursor để tải các trang tiếp theo trong nhiều phút vẫn có thể gặp:

- Đơn hàng mới xuất hiện trong tập truy vấn.
- Đơn hàng rời khỏi tập khi trạng thái thay đổi.
- Bản ghi bị xóa hoặc không còn quyền xem.
- Khóa sắp xếp thay đổi, gây nguy cơ lặp hoặc bỏ sót nếu thứ tự/cursor không được thiết kế cẩn thận.

**Exact count của trang đầu không chứng minh rằng tải đủ số lượng đó qua nhiều trang sẽ thấy đúng từng ấy ID duy nhất.** Muốn có tập cố định, API cần cung cấp cơ chế như snapshot token, phiên bản truy vấn, dữ liệu xuất tại một điểm thời gian hoặc chính sách nhất quán khác; và phải nêu rõ thời hạn, giới hạn của cơ chế đó.

### 5.3. “Exact” khác “fresh”

| Dạng count | Điều có thể cam kết | Điều không thể tự suy ra |
| --- | --- | --- |
| Exact count từ database chính | Chính xác cho tập và snapshot đọc được xác định | Tập kết quả không thay đổi sau thời điểm đó |
| Exact count từ read replica | Chính xác cho trạng thái replica tại điểm đọc tương ứng | Đồng nhất tức thì với dữ liệu vừa ghi ở database chính |
| Estimated count từ thống kê | Ước lượng theo thuật toán hoặc nguồn dữ liệu cụ thể | Độ sai lệch cố định nếu chưa công bố và kiểm chứng |
| Count trong cache | Là con số đã được tính và lưu ở một thời điểm | Luôn phản ánh ngay các cập nhật mới |

Nếu có trường **computed_at**, cần phân biệt thời điểm tính toán với **as_of** (mốc dữ liệu mà phép đếm thực sự phản ánh) và **cache_updated_at** (thời điểm cache được làm mới). Không nên tự gọi chúng là “snapshot time” nếu hệ thống không có snapshot tương ứng.

## 6. Đếm ước lượng và cách công bố sai số

Các nền tảng tìm kiếm lớn đôi khi ưu tiên độ trễ thấp và dùng ước lượng để hiển thị “khoảng N kết quả”. Giá trị ước lượng có thể đến từ thống kê chỉ mục, dữ liệu lấy mẫu, bảng tổng hợp, hoặc phép đếm được giới hạn tới một ngưỡng.

### 6.1. Ước lượng không chỉ là làm tròn số chính xác

**Làm tròn** số đếm chính xác 18.342 thành “khoảng 18.000” là lựa chọn trình bày. **Ước lượng** là con số được suy ra từ một phương pháp có khả năng sai lệch so với giá trị thật. Hai trường hợp cần ghi nhãn phù hợp:

- Có giá trị exact nhưng UI chủ động làm tròn: server có thể vẫn trả **count.kind = exact** và client chỉ làm tròn khi hiển thị, theo chính sách sản phẩm.
- Chỉ có số liệu lấy mẫu hoặc chỉ mục chưa cập nhật hết: server trả **count.kind = estimated**.

Ví dụ, một hệ thống ước lượng 18.000 trong khi count chính xác tại cùng snapshot là 18.342. Sai số tuyệt đối là **342**, sai số tương đối khi đối chiếu với exact là khoảng **1,86%**. Đây chỉ là phép tính minh họa, **không phải bảo đảm rằng phương pháp ước lượng luôn sai số dưới 2%**.

### 6.2. Công bố kỳ vọng chính xác theo nhu cầu sử dụng

Nếu sản phẩm sử dụng ước lượng, cần trả lời:

| Câu hỏi | Tác động tới contract |
| --- | --- |
| Ước lượng phục vụ mục đích gì? | Chỉ để gợi ý quy mô, hay còn phục vụ quyết định nghiệp vụ? |
| Có cho biết phương pháp tính không? | Có thể công bố nguồn/method khi có ích; tránh hứa những tính chất không được đo |
| Có biết sai số không? | Nếu có đánh giá đáng tin, công bố phạm vi, điều kiện và độ tin cậy theo thuật toán thực tế |
| Có biết độ mới không? | Công bố mốc dữ liệu/cập nhật và giới hạn trễ nếu có |
| Có áp dụng đủ bộ lọc và quyền không? | Count phải dùng ngữ nghĩa truy vấn được mô tả |
| Khi không có ước lượng đáng tin thì sao? | Trả **unavailable** hoặc bỏ count theo hợp đồng; không đoán thành 0 |

Không nên tự thêm **confidence = 95%** hoặc **error <= 5%** cho một phép đếm ước lượng nếu chưa có phương pháp thống kê và phép đo thực sự biện minh cho con số đó. Ước lượng từ thống kê cơ sở dữ liệu có thể lệch rất khác nhau theo bộ lọc, độ lệch dữ liệu và thời gian cập nhật thống kê.

### 6.3. Cận dưới khi dừng đếm sau một ngưỡng

Một API tìm kiếm có thể dừng kiểm tra tổng sau khi biết **ít nhất 10.000** kết quả. Nếu công bố cận dưới:

~~~json
{
  "meta": {
    "count": {
      "value": 10000,
      "kind": "at_least"
    }
  }
}
~~~

Client có thể hiển thị **“10.000+ kết quả”**. Đừng hiển thị **“10.000 kết quả”** hoặc suy ra có chính xác 500 trang khi kích thước trang là 20. Nếu hỗ trợ **at_least**, schema và danh sách giá trị của **kind** phải được mở rộng có chủ đích, đồng thời client cũ cần fallback cho giá trị mới.

## 7. Thiết kế API để client chủ động chọn nhu cầu đếm

Thay vì luôn chạy truy vấn exact count, một API có thể cho phép:

~~~http
GET /v1/orders?status=paid&limit=50&count=none HTTP/1.1
GET /v1/orders?status=paid&limit=50&count=estimated HTTP/1.1
GET /v1/orders?status=paid&limit=50&count=exact HTTP/1.1
~~~

Đây là **thiết kế minh họa**, không phải tham số chuẩn của HTTP. Hợp đồng cần mô tả:

| Tham số | Dữ liệu trả về | Chi phí/kỳ vọng |
| --- | --- | --- |
| **count=none** | Trang dữ liệu, **has_more**, cursor; không yêu cầu tổng số | Phù hợp mặc định cho đồng bộ hoặc cuộn vô hạn |
| **count=estimated** | Có thể kèm số ước lượng và metadata độ mới | Ưu tiên phản hồi nhanh, không dùng như chứng cứ exact |
| **count=exact** | Đếm chính xác theo phạm vi và snapshot được công bố | Có thể tăng độ trễ, sử dụng tài nguyên nhiều hơn hoặc cần giới hạn truy vấn |

Nếu tham số **count=exact** không được hỗ trợ ở một bộ lọc đặc biệt, server cần **trả lỗi rõ theo hợp đồng** hoặc cung cấp cách lấy kết quả tương ứng. Không được lặng lẽ thay exact thành estimated nhưng vẫn gắn **kind = exact**.

Trong API cần count phục vụ báo cáo phức tạp, có thể tách thành:

~~~http
GET /v1/orders?status=paid&limit=50
GET /v1/orders/count?status=paid
~~~

Hoặc API cung cấp tác vụ đếm/báo cáo bất đồng bộ: nhận yêu cầu, trả **202 Accepted** nếu chưa hoàn tất, cung cấp tài nguyên theo dõi và kết quả cuối cùng với mốc dữ liệu rõ ràng. Với mô hình này, phân trang để hiển thị không phải chờ phép đếm nặng.

**Lưu ý khi tách endpoint:** hai request độc lập thường không có cùng snapshot mặc định. Không nên so sánh chặt chẽ count từ endpoint riêng với trang đầu nếu không có giao thức snapshot hoặc cùng mốc dữ liệu.

### 7.1. Quy tắc giá trị mặc định và giới hạn

Nếu hỗ trợ **count**, hãy xác định giá trị mặc định rõ ràng. Chẳng hạn **count=none** để hạn chế chi phí bất ngờ. Ngoài ra:

- Tài liệu hóa phạm vi count, độ chính xác, thời gian xử lý và các giới hạn với bộ lọc nặng.
- Nêu rõ **limit** tối đa và cách server xử lý giá trị vượt giới hạn.
- Quy định phản hồi khi yêu cầu tham số không hợp lệ, ví dụ **400 Bad Request**.
- Áp dụng rate limit, timeout, giới hạn chi phí hoặc tác vụ nền đối với exact count đắt tiền.
- Thực thi cùng phân quyền và điều kiện lọc cho cả endpoint dữ liệu và endpoint count.
- Không thay đổi mặc định từ **none** sang **exact** chỉ để thêm metadata, vì điều này có thể làm tăng độ trễ của client hiện hữu.

### 7.2. Cache và bảng tổng hợp

Nếu số đếm cho một bộ lọc phổ biến được yêu cầu rất thường xuyên, cache hoặc dữ liệu tổng hợp trước có thể giảm tải. Nhưng cần xác định **khóa cache** gồm những gì: tenant, bộ lọc, phạm vi quyền, phiên bản dữ liệu và các tham số ảnh hưởng tới tập kết quả.

Ví dụ cache chỉ theo **status=paid** mà bỏ **tenant_id** có thể trả tổng của tenant khác. Ngược lại, cache trên từng tổ hợp filter tùy ý có thể tạo quá nhiều khóa và lợi ích thấp. Cần đo tải thực tế trước khi chọn chiến lược cache.

Nếu số đếm được duy trì bằng counter cập nhật theo sự kiện, cần xử lý event trùng/mất/thứ tự sai và đồng bộ lại khi phát hiện lệch. Đừng tự gắn nhãn **exact** cho counter cuối cùng nhất quán (eventually consistent) nếu nó có thể thiếu cập nhật tại thời điểm trả lời.

## 8. Phân trang và tổng số: đừng biến count thành điểm dừng duy nhất

### 8.1. Cursor pagination

Với cursor, client nên theo **links.next** hoặc **next_cursor** đến khi endpoint báo hết trang. Không nên tự suy ra số lần gọi bằng công thức **ceil(total_count / limit)**, vì count có thể vắng mặt, ước lượng, khác thời điểm hoặc thay đổi khi đang duyệt.

~~~typescript
type Page<T> = {
  data: T[];
  meta: {
    returned_count: number;
    pagination: {
      has_more: boolean;
      next_cursor: string | null;
    };
    count?: {
      value: number | null;
      kind: string;
    };
  };
};

async function consumePages<T>(
  fetchPage: (cursor: string | null) => Promise<Page<T>>,
  processItem: (item: T) => Promise<void>
) {
  let cursor: string | null = null;
  for (;;) {
    const page = await fetchPage(cursor);
    for (const item of page.data) {
      await processItem(item);
    }
    if (!page.meta.pagination.has_more) break;
    const next = page.meta.pagination.next_cursor;
    if (!next || next === cursor) {
      throw new Error("Thiếu cursor hợp lệ để tiếp tục phân trang");
    }
    cursor = next;
  }
}
~~~

Đoạn TypeScript minh họa giả định API hỗ trợ cursor và đặt **has_more**, **next_cursor** nhất quán. Trong ứng dụng thật cần thêm giới hạn số trang, timeout, xử lý retry/idempotency ở **processItem**, xác thực cursor và xử lý bản ghi trùng nếu tập thay đổi. **total_count** chỉ là metadata; nó không được dùng để quyết định có lấy trang kế tiếp hay không trong ví dụ này.

Nếu cursor có thời hạn hiệu lực, cần công bố cách phục hồi khi hết hạn, chẳng hạn truy vấn lại từ điểm đồng bộ đã lưu hoặc một cơ chế snapshot khác.

### 8.2. Offset pagination

Với offset/limit, client có thể muốn hiển thị **trang 1/10** và nút đi thẳng tới một trang bất kỳ. **total_pages** có thể tính bằng:

\[
\text{total\_pages} = \left\lceil \frac{\text{total\_count}}{\text{page\_size}} \right\rceil
\]

Điều này chỉ có ý nghĩa chặt chẽ khi **total_count là exact**, **page_size** được xác định, và tập dữ liệu phù hợp với phép đếm. Nếu **total_count = 0**, tổng số trang dữ liệu có thể là **0** theo hợp đồng; UI có thể vẫn hiển thị một màn hình rỗng, nhưng không nên đánh tráo thành một trang có dữ liệu.

**Offset pagination** vẫn có thể bỏ sót hoặc lặp bản ghi khi có thêm/xóa dữ liệu trước vị trí đang đọc, kể cả khi tổng ban đầu chính xác. Count không giải quyết vấn đề này; cần cân nhắc sắp xếp ổn định, cursor hoặc snapshot khi duyệt dữ liệu dài.

### 8.3. Những cách dùng count dễ dẫn đến lỗi

| Cách dùng | Rủi ro | Cách phù hợp hơn |
| --- | --- | --- |
| **returned_count = 20** nên “còn đúng 20 bản ghi” | Nhầm kích thước trang thành tổng | Dùng **has_more** để xác định trang kế tiếp |
| **estimated = 18.000** nên có đúng 900 trang | Đánh đồng ước lượng với exact | Hiển thị “khoảng 18.000”, không khóa điều hướng theo nó |
| **count = null** được ép thành **0** | Báo sai dữ liệu trống | Phân biệt unknown/unavailable với zero |
| Dùng count của trang đầu làm điều kiện kết thúc đồng bộ | Dữ liệu có thể biến động giữa các trang | Theo cursor/link; dùng snapshot nếu cần tập cố định |
| Count lấy từ toàn hệ thống cho client chỉ thấy một tenant | Rò rỉ thông tin và sai semantics | Áp dụng đầy đủ quyền và bộ lọc |
| Count từ cache cũ nhưng công bố chính xác tại thời điểm hiện tại | Client ra quyết định dựa trên thông tin lỗi thời | Công bố độ mới/mốc dữ liệu hoặc không cam kết exact hiện hành |

## 9. Kỳ vọng độ chính xác theo tình huống nghiệp vụ

Không phải người dùng nào cũng cần tổng số, và không phải tổng số nào cũng cần chính xác đến từng bản ghi.

| Tình huống | Yêu cầu chính | Mức count phù hợp |
| --- | --- | --- |
| Đồng bộ đơn hàng theo lô | Không bỏ sót, có thể tiếp tục khi gián đoạn | Thường **không cần count**; cần cursor/điểm đồng bộ bền vững |
| Danh sách sản phẩm trong ứng dụng | Hiển thị nhanh và biết còn kết quả | **has_more** là đủ; ước lượng nếu cần cảm nhận quy mô |
| Tìm kiếm toàn văn hàng triệu tài liệu | Phản hồi nhanh, có xấp xỉ số kết quả | **estimated** hoặc **at_least** với nhãn phù hợp |
| Xuất danh sách đối soát kế toán | Xác định số dòng xuất và bảo đảm đủ dữ liệu | **exact tại một snapshot** hoặc một kết quả xuất có đối chiếu |
| Báo cáo tổng kết theo ngày | Số liệu dùng để quyết định/kiểm toán | **exact** với quy tắc ngày, múi giờ và mốc dữ liệu rõ |
| Dashboard vận hành thời gian gần thực | Quan sát xu hướng nhanh | Có thể dùng tổng hợp/ước lượng; công bố độ trễ |

**Ví dụ: đối soát 10.000 giao dịch.** Nếu hệ thống cần chứng minh đủ 10.000 giao dịch được xuất tại mốc chốt sổ, số đếm chính xác phải gắn với **cùng tập dữ liệu được xuất**. Một phép COUNT(*) riêng chạy trước khi xuất không tự bảo đảm file xuất có đúng từng ấy bản ghi nếu trong lúc xuất có cập nhật. Cách tốt hơn là xuất từ snapshot nhất quán, gắn phiên bản/batch ID và đối chiếu số dòng thực tế của file theo hợp đồng.

**Ví dụ: tìm kiếm sản phẩm.** Nếu giao diện chỉ cần cho người dùng duyệt kết quả và nhấn “Xem thêm”, một query count chính xác cho hàng triệu sản phẩm có thể không đem lại giá trị tương xứng. Tín hiệu **has_more** và độ trễ phản hồi ổn định có thể hữu ích hơn.

## 10. Kiểm thử count: đếm đúng *và* đếm với chi phí phù hợp

Một API có thể trả count chính xác trong bộ dữ liệu thử nghiệm nhỏ nhưng quá chậm dưới tải thật. Vì vậy cần kiểm tra cả **ngữ nghĩa**, **độ chính xác**, **nhất quán** và **chi phí**.

| Trường hợp kiểm thử | Kỳ vọng |
| --- | --- |
| Bộ lọc không khớp bản ghi | Exact count là **0**; trang trả **[]**; phân biệt với unavailable |
| Có đúng một bản ghi | **returned_count = 1**, exact count = 1 khi yêu cầu exact |
| Có nhiều bản ghi nhưng trang giới hạn 20 | **returned_count** tối đa 20; **total_count** theo toàn bộ tập được lọc |
| Hai tenant có dữ liệu khác nhau | Count và trang chỉ gồm dữ liệu tenant được phép xem |
| Soft-delete hoặc phân quyền thay đổi | Count và truy vấn trang thống nhất phạm vi |
| Join nhân bản dòng SQL | Count tài nguyên duy nhất thay vì số dòng join nếu hợp đồng yêu cầu |
| Server trả **count=estimated** | **kind** đúng; client không coi là exact |
| Không thể có count | **null/unavailable** hoặc bỏ trường theo hợp đồng, không biến thành 0 |
| Trang đầu và count đọc ở thời điểm khác nhau | Response không hứa cùng snapshot nếu chưa triển khai cơ chế |
| Dữ liệu bị chèn/xóa khi client tải nhiều trang | Client đi theo cursor, có hành vi xử lý trùng/mất theo hợp đồng |
| Bộ lọc đắt, lưu lượng cao | Đo latency, I/O, CPU và ảnh hưởng lên các truy vấn khác |
| Yêu cầu exact với bộ lọc không được hỗ trợ | Phản hồi theo lỗi/luồng bất đồng bộ đã công bố, không đổi sang estimated âm thầm |

**Đo độ trễ theo phân vị** (ví dụ p50, p95, p99) trên workload thật, kết hợp quan sát số dòng/index entry đọc, mức sử dụng CPU/I/O, độ trễ replica và tỷ lệ cache hit. So sánh riêng đường **count=none**, **estimated**, **exact** để thấy chi phí tăng thêm. Nếu exact count làm suy giảm hiệu năng chung, có thể giới hạn truy vấn, tối ưu index, dùng bảng tổng hợp phù hợp hoặc chuyển sang tác vụ báo cáo.

Về bảo mật, cần kiểm thử count qua các tổ hợp vai trò và bộ lọc; ngay cả khi API không trả các dòng dữ liệu, count vẫn có thể tiết lộ sự tồn tại hoặc quy mô của dữ liệu nhạy cảm.

## 11. Câu hỏi thực hành: thiết kế hợp đồng cho danh sách giao dịch

Một API phục vụ hai nhóm client:

- **Ứng dụng bán hàng** hiển thị đơn hàng theo trạng thái, mỗi lần 30 đơn và nút “Xem thêm”; người dùng muốn giao diện nhanh.
- **Hệ thống kế toán** xuất toàn bộ giao dịch của một ngày và yêu cầu đối soát số dòng xuất chính xác.

Kho dữ liệu có hàng chục triệu đơn hàng, các bản ghi liên tục cập nhật trạng thái. Hãy thiết kế hai luồng truy vấn:

1. Với ứng dụng bán hàng, có cần exact count trong mọi request không? Hãy xác định response tối thiểu, cách báo còn trang, và khi nào có thể dùng ước lượng.
2. Với hệ thống kế toán, count chính xác cần gắn với tập kết quả nào và mốc thời gian nào? Làm sao bảo đảm số đã đếm khớp số được xuất?
3. Nếu một người dùng không có quyền xem đơn hàng của chi nhánh khác, server phải tính count trên dữ liệu nào?
4. Nếu phép đếm chạy lâu, bạn sẽ thay đổi hợp đồng API như thế nào để thao tác tải trang không bị chặn?
5. Khi phép đếm trả về **null**, **0**, **estimated 18.000** và **exact 18.342**, client nên trình bày khác nhau ra sao?

**Hướng giải tham khảo:** Ứng dụng bán hàng thường chỉ cần **data**, **has_more**, **next_cursor**; ước lượng là tùy chọn cho hiển thị. Hệ thống kế toán cần cơ chế xuất/đếm trên **cùng snapshot hoặc batch cố định**, kiểm tra tổng số dòng thực tế và ghi nhận mốc dữ liệu. Mọi phép đếm áp dụng đầy đủ bộ lọc và quyền truy cập. Với count đắt, ưu tiên tách tác vụ, cho chọn chế độ count hoặc báo cáo bất đồng bộ. Client không bao giờ được hiểu **unavailable** là **0**, hay ước lượng là con số kiểm toán chính xác.

**Điểm cần ghi nhớ:** **returned_count** cho biết trang vừa nhận có bao nhiêu phần tử; **has_more** cho biết có thể tiếp tục lấy trang; **total_count** cho biết quy mô *toàn bộ tập khớp truy vấn* nhưng chỉ có ý nghĩa khi gắn với **phạm vi, thời điểm và mức chính xác**. Một hợp đồng API tốt không mặc định buộc mọi truy vấn phải đếm chính xác: nó lựa chọn mức cam kết cần thiết, nói rõ chi phí và giúp client hoạt động đúng ngay cả khi tổng số chưa biết.
