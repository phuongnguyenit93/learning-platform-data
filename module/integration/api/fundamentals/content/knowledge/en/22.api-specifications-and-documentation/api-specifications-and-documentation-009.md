# Quản lý changelog, hướng dẫn chuyển đổi và đầu mối hỗ trợ

## 1. Vì sao một API tốt vẫn có thể khó tích hợp nếu thiếu tài liệu thay đổi?

Hãy tưởng tượng hệ thống thương mại A tích hợp với Orders API của nền tảng B. Sau một lần cập nhật phía B, lệnh tạo đơn trước đây trả `201 Created` nay có thể trả `202 Accepted` vì cần xử lý bất đồng bộ; cấu trúc lỗi thay đổi và bộ SDK Java có phiên bản mới. API mới có thể được thiết kế hợp lý, nhưng A vẫn gặp sự cố nếu không biết:

- **Điều gì thay đổi** và có áp dụng cho những endpoint A đang gọi không?
- **Ngày nào** thay đổi bắt đầu có hiệu lực trên sandbox và production?
- **Có phá tương thích không** với ứng dụng, SDK hoặc job cũ?
- **Phải sửa những dòng xử lý nào** thay vì chỉ thay URL?
- **Làm sao tự kiểm chứng** tích hợp đã xử lý đúng thành công, lỗi, retry và tác dụng phụ?
- **Liên hệ với ai** khi kết quả sandbox khác tài liệu hoặc khi giao dịch bị treo?

Một bản OpenAPI mô tả **giao diện tại một phiên bản**; nó không tự kể đầy đủ **lịch sử thay đổi, lý do, hậu quả, hướng nâng cấp và trách nhiệm hỗ trợ**. Changelog, migration guide và đầu mối hỗ trợ bổ sung ba năng lực đó.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu HTTP và mã lỗi tới bảo mật, độ tin cậy, hiệu năng, version và khả năng tương thích. Bài này thuộc chương **“Đặc tả và tài liệu phục vụ tích hợp”**, tập trung biến hợp đồng đã thiết kế thành tài liệu **có thể theo dõi, thực hiện hành động và được hỗ trợ trong suốt vòng đời**.

### Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **API changelog**, release notes sản phẩm, OpenAPI diff, SDK changelog và lịch sự cố.
2. Xác định metadata tối thiểu cho mỗi thay đổi: phạm vi, mốc hiệu lực, mức ảnh hưởng, phiên bản và kênh liên hệ.
3. Tổ chức changelog dễ tìm, có lịch sử ổn định và liên kết từ đặc tả tới hướng dẫn thực hiện.
4. Viết **migration guide before/after** bao phủ request, response, errors, auth, phân trang, async và webhook.
5. Thiết kế **bài kiểm thử chuyển đổi và tiêu chí xác nhận thành công** cho từng consumer.
6. Xây quy trình công bố, kiểm duyệt, phát hành và cập nhật tài liệu khi rollout thay đổi.
7. Phân vai **API owner, người hỗ trợ, đầu mối bảo mật, vận hành và đối tác** với cơ chế xử lý ticket/escalation.
8. Đo chất lượng tài liệu và hỗ trợ dựa trên **khả năng tích hợp thực tế**, không chỉ số trang đã viết.

## 2. Ba công cụ phục vụ ba câu hỏi khác nhau

| Thành phần | Câu hỏi trả lời | Độc giả chính | Đầu ra hữu ích |
| --- | --- | --- | --- |
| **Changelog** | “Từ trước tới nay có gì đổi?” | Người quản lý tích hợp, developer, SRE | Bản ghi thay đổi có mốc, phạm vi, tác động và liên kết |
| **Migration guide** | “Tôi cần làm gì để nâng cấp an toàn?” | Người viết client/SDK/ETL/webhook | Bước trước–sau, mapping, code, test và rollback |
| **Đầu mối hỗ trợ** | “Khi gặp khó khăn, ai nhận và giải quyết?” | Developer, vận hành, đối tác | Kênh liên hệ, ticket schema, trách nhiệm và tiến trình xử lý |

Ba công cụ nên có **liên kết hai chiều**. Mỗi mục changelog dẫn tới migration guide khi cần; guide dẫn về tài liệu API đúng phiên bản; các bước gặp lỗi có đường dẫn mở ticket hoặc hướng dẫn tự chẩn đoán.

### 2.1. Changelog không thay tài liệu reference

Changelog có thể ghi “thêm `If-Match` cho PATCH”, nhưng developer vẫn cần reference mô tả **cú pháp header, ETag được lấy từ đâu, response 412/428 và tính nguyên tử**. Không buộc người dùng ghép hàng chục bản tin theo thời gian để hiểu contract hiện tại.

### 2.2. Migration guide không thay changelog

Guide có thể chỉ dẫn chuyển từ v1 sang v2, nhưng không cho biết **các thay đổi nhỏ phát hành sau đó**. Changelog vẫn cần phân biệt thay đổi đã phát hành và thay đổi mới dự kiến, nhất là khi khách có nhiều bản SDK hoặc môi trường.

### 2.3. Hỗ trợ không thay tài liệu tự phục vụ

Nếu mọi câu hỏi thông thường như “lấy ETag ở đâu?” đều phải mở ticket, chất lượng self-service documentation còn thấp. Mục tiêu là **giúp tích hợp độc lập**, đồng thời có đầu mối để xử lý sự cố, chỗ mơ hồ và quyết định có rủi ro.

## 3. Phân biệt changelog với các nguồn thông tin lân cận

| Nguồn | Phạm vi | Ví dụ |
| --- | --- | --- |
| **API changelog** | Hợp đồng API cho consumer | `POST /v2/orders` hỗ trợ `202 Accepted` |
| **Product release notes** | Tính năng người dùng/sản phẩm | “Có luồng xác nhận đơn mới” |
| **OpenAPI diff** | Thay đổi có thể so sánh ở đặc tả | Parameter `If-Match` chuyển thành required |
| **SDK changelog** | Giao diện thư viện và runtime | Java SDK 3.0 thêm lớp `OperationClient` |
| **Infrastructure deploy log** | Thành phần/code build đã triển khai | `orders-service` build 2027.04.01.5 |
| **Incident/status history** | Sự cố và gián đoạn | “Một phần request tạo đơn timeout từ 10:00–10:20” |
| **Policy/security notice** | Thay đổi quyền, secret, TLS, compliance | “Khóa API cũ cần luân chuyển trước ngày X” |
| **Migration guide** | Cách đi từ contract cũ sang contract mới | “POST xong poll operation và đối soát khi timeout” |

**Không lấy commit hash của backend làm phiên bản API**, trừ khi kiến trúc đã định nghĩa quan hệ đó rõ ràng. Một backend deploy nhiều lần không làm hợp đồng API thay đổi; ngược lại, một lần deploy có thể thay nhiều operation và cần nhiều mục changelog.

### 3.1. Changelog dành cho consumer, không chỉ đội phát triển provider

Thông tin “refactor service thành microservice” ít giá trị với consumer nếu contract không đổi. Điều consumer cần là **hành vi quan sát được**, khả năng tương thích, mốc hiệu lực và những gì họ phải làm.

### 3.2. Thay đổi chỉ ở SDK cũng cần công bố đúng nơi

Nếu SDK sửa lỗi retry nhưng API wire protocol không đổi, nên ghi vào **SDK changelog** và có liên kết từ portal nếu ảnh hưởng quan trọng. Không ghi “API v3” chỉ vì SDK lên major version 3.

### 3.3. Incident không nên được trình bày thành planned change

Một lỗi production làm response 500 tăng đột biến thuộc **incident communication**. Khi sau đó sửa hẳn error contract hoặc đổi timeout, cần mục API changelog riêng. Hướng dẫn hỗ trợ phải phân biệt **sự cố đang diễn ra** với **thay đổi có kế hoạch**.

## 4. Thế nào là một mục changelog có thể hành động?

Mục “Updated API performance” không giúp developer biết phải làm gì. Một entry tốt thường có:

| Thuộc tính | Nội dung cần ghi |
| --- | --- |
| **Change ID** | Định danh ổn định, ví dụ `ORDERS-CHANGE-2027-014` |
| **Tiêu đề** | Động từ + đối tượng, nêu khác biệt quan sát được |
| **Trạng thái** | Proposed, announced, available in sandbox, rolling out, released, deprecated... |
| **Ngày công bố** | Thời điểm công bố có timezone |
| **Ngày hiệu lực** | Sandbox, canary, production, từng vùng nếu khác |
| **Phạm vi** | API product, path/method, field, event, SDK, version |
| **Thay đổi trước/sau** | Request/response/status/semantics cụ thể |
| **Loại tương thích** | Additive, breaking, behavioral, operational, security |
| **Consumer ảnh hưởng** | Web, mobile, SDK, B2B, batch, webhook, role/tenant |
| **Hành động cần làm** | None, opt-in, đổi code, xin scope mới, kiểm thử |
| **Migration/Reference links** | Link ổn định tới guide và OpenAPI đúng phiên bản |
| **Mức độ rủi ro** | Ảnh hưởng tới dữ liệu, side effect, downtime, bảo mật |
| **Owner/kênh hỗ trợ** | Đầu mối giải đáp, cách mở ticket/escalate |
| **Chính sách ngược dòng** | Rollback, hỗ trợ behavior cũ, mốc sunset nếu liên quan |

Không phải mục nhỏ nào cũng cần một trang dài, nhưng **thay đổi breaking hoặc ảnh hưởng tài chính** phải đủ thông tin để consumer lập kế hoạch.

### 4.1. Một mục ngắn nhưng rõ

~~~text
CHANGE ID: ORDERS-CHANGE-2027-014
Ngày công bố: 2027-03-01T09:00:00Z
Ngày hiệu lực production dự kiến: 2027-05-01T00:00:00Z
Trạng thái: ANNOUNCED
Phạm vi: PATCH /v2/orders/{orderId}
Loại: BREAKING cho client chưa gửi precondition

Thay đổi:
  - Trước: PATCH không cần If-Match
  - Sau: PATCH bắt buộc If-Match với strong ETag của resource
  - Thiếu header: 428 Precondition Required
  - ETag không khớp: 412 Precondition Failed

Hành động:
  1. GET resource và lưu strong ETag
  2. PATCH kèm If-Match
  3. Xử lý 412 bằng GET lại và hợp nhất an toàn

Tài liệu: /guides/orders/conditional-updates
Hỗ trợ: Developer Support > Orders API
~~~

Các ngày, URI và kênh là **ví dụ giáo dục**. Mốc có thể được thay đổi theo quy trình thông báo, không phải cam kết thực tế.

### 4.2. Trạng thái entry không phải trạng thái deployment mơ hồ

Nếu entry ghi `RELEASED`, phải rõ “đã có trong production ở tất cả regions” hay “mới bật cho 10% tenants”. Dùng trạng thái có quy ước, không để consumer dựa vào chữ “Released” rồi gọi tính năng chưa có ở vùng của họ.

## 5. Phân loại thay đổi để người đọc biết cần phản ứng thế nào

Một cách phân loại có ích là **mức yêu cầu hành động** kết hợp **loại thay đổi**.

| Loại | Ví dụ | Hành động consumer |
| --- | --- | --- |
| **Informational** | Sửa ví dụ/docs không đổi contract | Thường chỉ cần đọc |
| **Additive** | Thêm field optional vào response | Kiểm tra parser strict và privacy |
| **Behavioral** | Thay sort mặc định của collection | Kiểm thử phân trang/đối soát |
| **Breaking** | Đổi field required, URI, status, media type | Cần migration trước rollout |
| **Security** | Đổi OAuth scope hoặc token audience | Chuẩn bị credentials/authorization |
| **Reliability/operational** | Giảm quota, đổi retry/timeout | Chỉnh backoff, concurrency, SLA |
| **Async/webhook** | Thêm event type, đổi signature, 201 sang 202 | Chỉnh receiver, dedup, polling, workflow |
| **Deprecation/sunset** | Công bố bỏ v1 | Lập kế hoạch nâng cấp theo mốc |

### 5.1. “Additive” không chứng minh tương thích tuyệt đối

Thêm response field `deliveryWindow` có thể phá parser JSON với `additionalProperties: false` hoặc ETL import schema cứng. Thêm enum `RETURNING` có thể làm SDK closed enum không deserialize được. Vì vậy entry nên nói **“được thiết kế để tương thích với tolerant readers; cần kiểm tra client strict”** thay vì tuyên bố chắc chắn “100% backward compatible”.

### 5.2. Phạm vi và mức tác động phải dựa trên consumer thực tế

Một tham số chỉ ảnh hưởng job đối soát tháng có thể hiếm trên dashboard nhưng quan trọng hơn field hiển thị của UI. Changelog nên có thông tin **critical consumers** và cảnh báo khi tác động tới tiền, dữ liệu hoặc quyền truy cập.

### 5.3. Thay đổi tài liệu cũng có thể có ý nghĩa hợp đồng

Nếu docs sửa “tiền được trả về bằng đơn vị chính” thành “đơn vị nhỏ nhất”, cần phân biệt **docs trước đây ghi sai** hay **API thực sự đổi dữ liệu**. Sửa một câu không đồng nghĩa behavior đổi; nhưng một lỗi docs như vậy có thể đã khiến consumer tính sai, cần thông báo rõ và hướng khắc phục.

## 6. Định danh phiên bản: API, specification, SDK và deployment khác nhau

Có thể tồn tại đồng thời:

~~~text
API public: Orders API v2
OpenAPI document revision: 2027-03-15-2
Java SDK version: 3.4.1
Python SDK version: 2.8.0
Backend service build: 2027.03.16.17
Webhook schema version: 1.2
~~~

**Không tự giả định các số này phải bằng nhau.**

- **API version**: biểu diễn hợp đồng public, có thể ở path, header hoặc media type.
- **OpenAPI revision**: tài liệu source-of-truth tại một thời điểm; có thể sửa mô tả mà không đổi behavior.
- **SDK version**: giao diện thư viện, dependency và bug fixes; mỗi ngôn ngữ có lịch riêng.
- **Deployment revision**: mã đang chạy ở một môi trường/vùng; không luôn biểu hiện đổi contract.
- **Webhook schema version**: hợp đồng event, có vòng đời và consumer khác.

### 6.1. Semantic Versioning có ích nhưng không tự trả lời tương thích

Một tổ chức có thể dùng SemVer cho SDK hoặc đặc tả, nhưng thay đổi API qua mạng có thể phá client cũ dù chỉ có một field additive đối với schema. Cần kết hợp **phân loại impact thực tế và test với consumer**, không chỉ nhìn major/minor/patch.

### 6.2. Ghi rõ môi trường và vùng

Một entry nên nói rõ **sandbox, staging, production**, ngày khả dụng, vùng/cụm được bật và feature flag nếu khác nhau. Không phát hướng dẫn “gọi endpoint mới ngay” khi production tenant của đối tác chưa có.

### 6.3. Mốc UTC và độ chính xác

Thông báo “ngày mai” hoặc “bật vào 9 giờ” có thể gây hiểu sai khi các đội ở nhiều timezone. Ưu tiên `2027-05-01T00:00:00Z` kèm diễn giải múi giờ khi cần. Đối với rollout dần, dùng **khoảng dự kiến và trạng thái cập nhật** thay vì một thời điểm giả chính xác.

## 7. Changelog phải liên kết tới “hợp đồng hiện tại” thay vì tự trở thành tài liệu duy nhất

Một bộ tài liệu API có thể tổ chức:

~~~text
Developer Portal
  ├─ API Reference (OpenAPI / examples)
  ├─ Guides
  │    ├─ Authentication
  │    ├─ Pagination
  │    ├─ Idempotency
  │    └─ Asynchronous Operations
  ├─ Changelog
  │    ├─ Orders API
  │    └─ Webhooks
  ├─ Migrations
  │    ├─ Orders v1 -> v2
  │    └─ Webhook event v1 -> v2
  ├─ Compatibility / Version Support
  ├─ FAQ / Troubleshooting
  └─ Support / Escalation
~~~

Cấu trúc minh họa. Quan trọng là **từ một trang API reference có thể tìm thay đổi liên quan, và từ một changelog entry có thể đi đến guide cùng đặc tả đúng phiên bản**.

### 7.1. Một nguồn sự thật nhưng nhiều cách công bố

Thông tin như ngày hiệu lực, status, scope, change ID và migration URL nên có **nguồn quản trị thống nhất** để tránh email ghi ngày X, portal ghi ngày Y và header ghi ngày Z.

Các kênh có thể gồm:

- Changelog trên developer portal.
- RSS/Atom hoặc feed nếu sản phẩm hỗ trợ.
- Email đăng ký nhận thông báo.
- Partner dashboard theo client ID.
- SDK release notes hoặc deprecation warning.
- API response `Deprecation`/`Sunset` khi phù hợp.
- Support knowledge base và thông báo tới on-call.

Không phải mọi hệ thống phải có tất cả kênh. Chọn theo loại consumer, mức rủi ro và khả năng duy trì đồng bộ.

### 7.2. Liên kết ổn định và lịch sử sửa đổi

Một mục changelog nên có **permalink/anchor bền vững** và change ID không tái sử dụng. Khi điều chỉnh lịch hoặc sửa chi tiết, ghi **lịch sử cập nhật** để consumer biết thông báo nào mới nhất; không âm thầm thay một ngày đã công bố mà không giải thích.

### 7.3. Không dùng trang “latest” cho mọi link lịch sử

Một migration guide của v1→v2 cần liên kết tới OpenAPI v1/v2 đúng phiên bản, không chỉ `/docs/latest` vì trang latest có thể thay đổi tiếp thành v3 và làm ví dụ không còn khớp.

## 8. Docs-as-Code và quy trình quản lý thay đổi tài liệu

Để tránh documentation drift, tài liệu và đặc tả có thể được quản lý bằng quy trình tương tự code:

~~~mermaid
flowchart TD
    A["Đề xuất API change"] --> B["Cập nhật OpenAPI, changelog và migration guide"]
    B --> C["Review của API owner, consumer owner, security nếu cần"]
    C --> D["Kiểm tra schema/link/examples và contract tests"]
    D --> E{"Review và kiểm tra đạt?"}
    E -->|"Không"| B
    E -->|"Có"| F["Publish docs phù hợp với rollout"]
    F --> G["Thông báo tới consumers"]
    G --> H["Giám sát phản hồi, usage và lỗi"]
    H --> I["Sửa docs và giữ change history nếu phát hiện bất nhất"]
~~~

### 8.1. Tài liệu nên được cập nhật cùng thời điểm thiết kế

Nếu chỉ viết changelog sau khi backend đã deploy, consumer có thể gặp behavior mới trước khi có guide. Với breaking change, **tài liệu và phương án migration nên sẵn sàng trước rollout**, cùng cơ chế công bố đúng mốc.

### 8.2. Các kiểm tra tự động hữu ích

- OpenAPI parse/validate và lint.
- Schema examples phù hợp request/response.
- Kiểm tra links/anchors và redirects của tài liệu.
- Kiểm tra tham số path/query/header có mô tả.
- Diff đặc tả với bản đang được hỗ trợ.
- Kiểm tra changelog có entry khi thay đổi công khai.
- Chạy request examples trên sandbox/test environment.
- Kiểm tra secrets/credentials không xuất hiện trong docs.
- Đối chiếu mốc và link giữa các kênh phát hành.
- Test các client cũ quan trọng nếu thay đổi behavior.

**Không biến việc publish docs thành phụ thuộc vào một hệ thống CI riêng không được chủ sở hữu bảo trì**. Quy trình phải có người nhận trách nhiệm, cách xử lý lỗi và versioning rõ.

### 8.3. Review chuyên môn và review trải nghiệm consumer khác nhau

API owner có thể xác nhận field có tên đúng; consumer owner có thể phát hiện guide thiếu bước **đọc lại sau 412**, hoặc thiếu ví dụ lỗi webhook. Nên có một lượt xem tài liệu từ góc nhìn **người chưa biết chi tiết implementation**.

## 9. Changelog và OpenAPI diff bổ sung cho nhau

Một diff schema có thể báo:

~~~yaml
# Before: PATCH /v2/orders/{orderId}
parameters: []

# After: PATCH /v2/orders/{orderId}
parameters:
  - name: If-Match
    in: header
    required: true
    schema:
      type: string
responses:
  "412":
    description: If-Match không khớp
  "428":
    description: Thiếu precondition bắt buộc
~~~

Nhưng bản diff không tự giải thích:

- Lấy ETag ở endpoint nào?
- `If-Match` dùng **strong comparison**, có cho `If-Match: *` không?
- Nếu precondition không thỏa, client phải **GET lại và hợp nhất** hay chỉ chờ?
- Có thay đổi state machine hoặc constraint database không?
- SDK nào đã hỗ trợ và version tối thiểu là bao nhiêu?
- Mốc bật thực tế có giống mốc công bố không?

Changelog là **bản kể về thay đổi có ý nghĩa đối với consumer**; migration guide là **thủ tục hành động**; OpenAPI là **đặc tả hiện hành để kiểm chứng bằng máy**.

### 9.1. Những thay đổi diff thường không phát hiện

- Thay default sort hoặc tính nhất quán của phân trang.
- Đổi ý nghĩa status `PAID` mà vẫn cùng enum.
- Đổi đơn vị tiền từ đồng sang đơn vị khác.
- Thay deadline, rate limit hoặc retention.
- Chuyển webhook delivery sang at-least-once với duplicate thường xuyên hơn.
- Thay mức độ quyền trả dữ liệu dựa trên tenant.
- Sửa lỗi bug khiến một client từng dựa vào hành vi sai bị ảnh hưởng.

**Thay đổi hành vi phải được ghi dù OpenAPI diff không hiện khác biệt.**

## 10. Migration guide phải bắt đầu từ “Ai cần làm gì?”

Một guide hữu ích nên trả lời ngay:

- **Ai bị ảnh hưởng?** Operation, API version, SDK, webhook subscription, job batch nào?
- **Vì sao cần đổi?** Tương thích, bảo mật, hiệu năng, tính đúng dữ liệu hoặc thay thế tính năng.
- **Điều gì là breaking?** Kiểu dữ liệu, method, auth, status, retry, business semantics...
- **Trạng thái khả dụng:** Sandbox khi nào? Production khi nào? Old version còn hoạt động đến đâu?
- **Tôi phải chỉnh code gì?** Before/after, code snippets và lỗi khi chưa nâng.
- **Tôi tự kiểm tra ra sao?** Test cases, fixtures, expected outcomes.
- **Có thể rollback không?** Đến đâu, rủi ro data đã ghi, quy tắc idempotency.
- **Ai hỗ trợ khi kẹt?** Ticket fields, SLA/response expectation, kênh escalations.

### 10.1. Template hướng dẫn chuyển đổi

~~~text
1. Overview / mục tiêu nâng cấp
2. Applicability / nhóm consumer và operation bị ảnh hưởng
3. Timeline và điều kiện phiên bản
4. Before/after contract (HTTP request/response/error examples)
5. Mapping fields/status/units/headers
6. Authorization, idempotency và các rủi ro side effects
7. Các bước nâng code/SDK/configuration
8. Testing sandbox và contract verification
9. Canary/rollout và monitoring
10. Rollback hoặc forward-fix
11. FAQ, known issues, support/escalation
12. Change ID và liên kết tới changelog, OpenAPI snapshots
~~~

Guide phải **có thể dùng độc lập**; không buộc developer mở hàng chục ticket để nhận schema hoặc biết điều kiện tương thích.

### 10.2. Không chỉ viết cho happy path

Một guide chỉ có request thành công `200` không đủ cho hệ thống tích hợp. Cần ít nhất: validation errors, 401/403, 409/412, 429, 503/504, network timeout, duplicate/idempotency, pagination boundaries hoặc webhook retry **theo những tình huống thực tế của thay đổi**.

## 11. Ví dụ xuyên suốt: chuyển API tạo đơn từ đồng bộ sang bất đồng bộ

Giả sử đối tác A dùng Orders API v1:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-501", "quantity": 2 }]
}
~~~

Phản hồi v1:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord-501

{
  "orderId": "ord-501",
  "status": "CREATED"
}
~~~

V2 đổi sang xử lý nền khi tạo đơn cần phối hợp kho:

~~~http
POST /v2/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: create-order-partner-a-781
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-501", "quantity": 2 }]
}
~~~

Phản hồi v2 minh họa:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v2/operations/op-701

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v2/operations/op-701"
}
~~~

**Vấn đề tương thích:** Client cũ vốn đọc `orderId` ngay từ response POST, nay chỉ có `operationId`. Nếu chỉ thay URL mà không sửa luồng xử lý, client có thể coi đơn chưa được tạo hoặc gửi POST lần nữa gây trùng.

### 11.1. Changelog entry của thay đổi

~~~yaml
changeId: ORDERS-CHANGE-2027-021
api: Orders API
category: breaking
status: announced
sandboxAvailableAt: "2027-03-01T00:00:00Z"
productionTargetAt: "2027-05-01T00:00:00Z"
scope:
  - "POST /v2/orders"
consumerActionRequired: true
summary: "Tạo đơn có thể phản hồi 202 và xử lý bất đồng bộ"
migrationGuide: "/guides/migrations/orders-v1-v2"
supportCategory: "Orders API integration"
~~~

Đây là YAML **ví dụ quản trị changelog**, không phải OpenAPI chuẩn hay file metadata của khóa học.

### 11.2. Kết quả status endpoint

~~~http
GET /v2/operations/op-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "SUCCEEDED",
  "result": {
    "orderId": "ord-501"
  }
}
~~~

Một GET status có thể trả HTTP `200` kèm `status=FAILED`. Điều này nghĩa **GET thành công nhưng business job thất bại**. Guide phải nói rõ cách client phân loại kết quả.

## 12. Migration guide chi tiết cho tình huống tạo đơn

| Bước | Client v1 | Client v2 |
| --- | --- | --- |
| Chuẩn bị request | Body tạo đơn | Body và stable `Idempotency-Key` |
| Gửi request | POST v1 | POST v2 |
| Nhận kết quả | 201 + orderId | 202 + operationId/statusUrl |
| Theo dõi | Không cần đối với thành công ngay | GET operation đến terminal status |
| Kết quả | Sử dụng orderId ngay | Chỉ dùng orderId khi SUCCEEDED |
| Lỗi validation | Schema lỗi v1 | Schema/error contract v2 |
| Timeout sau POST | Kết quả có thể chưa biết | Tra theo key/business ID, không tạo intent mới |
| Giới hạn | Theo chính sách cũ | 429, Retry-After, quota/poll budget theo contract |
| Hủy | Theo workflow v1 | Operation cancel API nếu hỗ trợ và có policy |

### 12.1. Pseudocode client trước/sau

Trước:

~~~text
response = POST /v1/orders
assert response.status == 201
orderId = response.body.orderId
markOrderCreated(orderId)
~~~

Sau:

~~~text
intent = loadOrCreateBusinessIntent(externalOrderId)
key = stableIdempotencyKey(intent)

response = POST /v2/orders with key
if response.status == 202:
    operation = monitorById(response.body.operationId)
    if operation.status == SUCCEEDED:
        markOrderCreated(operation.result.orderId)
    else if operation.status == FAILED:
        handleDomainError(operation.error.code)
    else:
        keepPendingAndReconcile()
else if response is network timeout:
    markOutcomeUnknown()
    reconcileByIntentOrKeyBeforeRetry()
else:
    handleAccordingToNewContract()
~~~

Đây là **pseudocode**, không phải production SDK. Cần tính cả auth, deadline, 404/410 status lookup, job retention, 429/503 và xử lý hủy.

### 12.2. Bắt buộc có ngữ nghĩa idempotency

Đối tác A có thể không nhận được response 202 dù server đã chấp nhận tạo đơn. Nếu gửi lại POST dưới một intent/key khác, có thể tạo hai đơn. Hợp đồng v2 cần quy định rõ **scope, TTL, payload matching, xử lý concurrency và cách tra cứu kết quả** của idempotency; không chỉ nói “có header là an toàn”.

### 12.3. Đừng coi 202 là CREATED

UI nên hiển thị **“Đang xử lý đơn”** cho trạng thái QUEUED/RUNNING thay vì “Đơn đã tạo” khi chưa có business outcome. Một webhook hoàn thành có thể hỗ trợ nhưng không thay endpoint tra cứu khi notification bị mất.

## 13. Hướng dẫn migration phải bao phủ lỗi và xử lý hồi phục

Một thay đổi API thường kéo theo thay đổi error contract:

| Tình huống | Response điển hình | Client cần làm |
| --- | --- | --- |
| Body sai | 400/422 | Sửa request, không retry nguyên body vô hạn |
| Token thiếu/hết hạn | 401 | Xử lý credential theo policy |
| Không đủ quyền tenant/scope | 403/404 theo policy | Dừng hoặc xin cấp quyền hợp lệ |
| Xung đột nghiệp vụ | 409 | Đọc state và sửa ý định |
| `If-Match` không còn khớp | 412 | GET lại, hợp nhất an toàn |
| Thiếu precondition bắt buộc | 428 | GET ETag rồi gửi điều kiện |
| Rate limited | 429 | Tôn trọng Retry-After/backoff nếu contract hỗ trợ |
| Service tạm lỗi | 503 | Retry có giới hạn, tránh side effect lặp |
| Gateway timeout | 504 | Không suy ra backend rollback; đối soát |
| Client mất response | Không có HTTP status | Trạng thái UNKNOWN, tra kết quả trước khi gửi lại |

### 13.1. Ví dụ Problem Details trong guide

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.net/problems/idempotency-conflict",
  "title": "Khóa idempotency đã dùng cho yêu cầu khác",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "Không thể dùng cùng khóa với payload khác."
}
~~~

`code` là **extension** do API ví dụ quy định theo RFC 9457; client nên nhánh theo **mã lỗi ổn định**, không parse `detail` vốn dành cho người đọc.

### 13.2. Guide cần chỉ đường chẩn đoán

Một thông báo “nếu lỗi, liên hệ support” không đủ. Trước khi mở ticket, developer nên biết cách:

1. Kiểm tra URI/method, Content-Type, API/SDK version và môi trường.
2. Xác định `requestId`, `operationId`, `eventId` nếu có.
3. Kiểm tra token scope/audience **mà không gửi raw token lên support**.
4. Đọc error code, Retry-After, trạng thái job và quyền của caller.
5. Đối soát business ID khi timeout; không retry tạo một intent mới mù quáng.
6. So sánh với sandbox example và expected response được tài liệu hóa.
7. Nếu vẫn không rõ, gửi ticket chứa **reproduction tối thiểu, đã redacted**.

## 14. Hướng dẫn chuyển đổi phân trang và dữ liệu danh sách

Một API list có thể đổi `offset` sang `cursor`. Nếu guide chỉ ghi “đổi tham số offset thành cursor” thì chưa đủ vì cursor là **token opaque do server cấp**, không phải offset được mã hóa tùy ý.

V1:

~~~http
GET /v1/orders?limit=100&offset=100&sort=createdAt HTTP/1.1
Authorization: Bearer <access-token>
~~~

V2:

~~~http
GET /v2/orders?limit=100&cursor=<cursor-from-previous-response> HTTP/1.1
Authorization: Bearer <access-token>
~~~

Guide phải mô tả:

- Cách lấy `nextCursor` và điều kiện kết thúc.
- Cursor có gắn với filters, sort, tenant và snapshot không.
- Cursor có TTL, có thể resume và xử lý expired cursor thế nào.
- Có thể có record mới/xóa khi duyệt nhiều trang không.
- Cách tránh bỏ sót/trùng bằng checkpoint và business key.
- Default sort, maxLimit, time range và null filters có đổi không.
- Cách test batch/ETL đầy đủ dữ liệu, không chỉ status 200.

### 14.1. Mẫu kiểm chứng ETL

~~~text
Dataset kiểm thử:
  - 1,005 đơn có createdAt trùng nhau ở nhiều bản ghi
  - Có insert/delete giữa các lần lấy trang
  - Có nhiều tenant, quyền lọc theo phạm vi
  - Có cursor hết hạn và retry sau timeout

Kết quả kỳ vọng:
  - Đủ định danh đơn theo phạm vi contract
  - Không có duplicate không mong đợi
  - Tổng tiền/quantity theo dữ liệu nguồn khớp
  - Checkpoint/resume đúng sau lỗi
~~~

Đây là mục tiêu kiểm thử cần điều chỉnh theo consistency model cụ thể. Nếu contract chỉ cam kết **eventual consistency**, kết quả so sánh phải gắn mốc snapshot/watermark phù hợp; không yêu cầu một bảo đảm mà API không cung cấp.

## 15. Hướng dẫn migration cho webhook và tác vụ bất đồng bộ

Webhook thường do provider gọi chủ động tới URL của consumer nên việc đổi event/schema ảnh hưởng nhóm kỹ thuật khác với người gọi REST API.

### 15.1. Nội dung bắt buộc cho webhook migration

| Hạng mục | Cần mô tả |
| --- | --- |
| Event types | Event nào đổi tên, thêm hoặc ngừng phát |
| Schema | Before/after, nullable, enum, version, snapshot vs delta |
| Authentication | Cách tính chữ ký, raw body, timestamp, secret rotation |
| Delivery | HTTP 2xx được coi ack nào, timeout, retry policy |
| Idempotency | `eventId` có giữ qua retries không, dedup retention |
| Ordering | Per-resource sequence/version, xử lý out-of-order |
| Replay | Event cũ trong DLQ/manual replay còn schema nào |
| Subscription | Đăng ký v2 trước, chuyển giao v1 theo lịch nào |
| Support | Cách báo missed/double delivery với eventId/attemptId |

### 15.2. Đừng cắt event cũ trước khi consumer sẵn sàng

Nếu đổi từ `order.paid.v1` sang `order.payment-confirmed.v2`, consumer cũ có thể chỉ xử lý `order.paid.v1`. Phát song song hai event có thể giúp chuyển đổi nhưng cũng tạo rủi ro **double side effect** khi một consumer nhận cả hai. Guide phải nêu rõ mapping, event identity/correlation và cách tránh xử lý trùng.

### 15.3. Mất notification cần đường đối soát

Webhook có thể đến trễ, lặp hoặc không đến khi receiver offline quá retry horizon. Guide phải hướng dẫn **GET operation/business state** hoặc replay/list events nếu có; không biến webhook thành nguồn sự thật duy nhất.

## 16. Đưa migration guide thành checklist thực hiện theo giai đoạn

Một hướng dẫn chỉ liệt kê code snippets khó giúp đội B2B biết họ đã sẵn sàng đến đâu. Nên có các bước:

~~~mermaid
flowchart TD
    A["Kiểm kê client, job, SDK và webhook đang dùng"] --> B["Đọc changelog + mapping v1/v2"]
    B --> C["Cập nhật code và cấu hình trong nhánh migration"]
    C --> D["Chạy contract tests + sandbox"]
    D --> E{"Các tình huống dữ liệu/lỗi đạt?"}
    E -->|"Không"| F["Sửa tích hợp, hỏi support nếu cần"]
    F --> D
    E -->|"Có"| G["Canary theo consumer/tenant"]
    G --> H["Đo HTTP và business outcomes"]
    H --> I{"Không có regression?"}
    I -->|"Không"| J["Pause/rollback/forward-fix theo runbook"]
    J --> D
    I -->|"Có"| K["Mở rộng production rollout"]
    K --> L["Xác minh v1 usage giảm và đóng migration"]
~~~

### 16.1. Đừng đếm “đã đổi code” là hoàn tất

Consumer có thể còn job tháng cũ, mobile offline, webhook subscription hoặc cache dùng v1. Cần **xác nhận từng đường tích hợp** chứ không chỉ một bản build thành công.

### 16.2. Phải có tiêu chí chấp nhận

Ví dụ:

~~~text
- Tất cả request chính đi v2 trên sandbox.
- Gọi POST timeout không tạo trùng đơn.
- 429/Retry-After không gây retry storm.
- 202 được theo dõi đến terminal state.
- Error 409/412/422 được phân loại đúng.
- Webhook v2 nhận, xác minh, dedup và replay an toàn.
- ETL cuối tháng đối chiếu đủ bản ghi và tổng tiền.
- Không tăng 4xx/5xx, timeouts và tác động tới khách vượt guardrail.
- Owner từng consumer xác nhận migration với evidence.
~~~

Các tiêu chí phải dựa vào nghiệp vụ và cam kết API thật, không áp một bảng mẫu làm chuẩn tuyệt đối.

## 17. Đầu mối hỗ trợ: phải có người chịu trách nhiệm, không chỉ một biểu mẫu liên hệ

Một trang “Contact us” vô danh không đủ cho một API có các hệ thống phụ thuộc. Người tích hợp cần biết **vấn đề nào đưa tới kênh nào, ai tiếp nhận, khi nào được phản hồi và cách theo dõi tiến độ**.

### 17.1. Phân biệt các vai trò

| Vai trò | Trách nhiệm chính | Không nên bị mặc định gánh |
| --- | --- | --- |
| **API product owner** | Quyết định contract, roadmap, tương thích và lịch công bố | Điều tra mọi packet trace |
| **API technical owner** | Giải thích behavior, spec, limitation; xác nhận bug | Quyết định một mình về chính sách đối tác |
| **Developer Support / Partner Engineering** | Tiếp nhận, hướng dẫn, phân loại và theo dõi ticket | Thay thế tài liệu cơ bản vô hạn |
| **SRE/Operations** | Sự cố availability/latency, incident response, rollback | Phê duyệt semantics nghiệp vụ ngoài phạm vi |
| **Security / IAM** | Vấn đề token, quyền, secret, nghi ngờ lạm dụng hoặc rò rỉ | Nhận credential bí mật qua ticket chung |
| **SDK maintainers** | Lỗi thư viện, generated clients, runtime compatibility | Cam kết behavior server chưa công bố |
| **Consumer owner** | Cung cấp reproduction, kiểm thử bản fix, lên lịch nâng cấp | Tự đoán cách provider xử lý backend |
| **Business escalation owner** | Ưu tiên với rủi ro đơn hàng, thanh toán, đối soát | Bỏ qua kênh xử lý sự cố kỹ thuật |

Một tổ chức nhỏ có thể gộp vai trò, nhưng **API owner và kênh chịu trách nhiệm phải được chỉ định**, kể cả khi người trực thay đổi.

### 17.2. Đầu mối phải theo API và loại vấn đề

Ví dụ:

~~~text
Orders API
  - Reference / changelog: Developer Portal > Orders
  - Integration question: Developer Support > Orders
  - Production outage: Incident channel / on-call theo hợp đồng
  - Security issue: Security disclosure channel riêng
  - SDK issue: Java/Python SDK support category
  - Migration exception: API owner + partner success
~~~

Các tên kênh là ví dụ. Không tự tạo email/tài khoản người thật trong tài liệu; link phải được **API owner xác nhận và duy trì**.

### 17.3. Không dùng đầu mối cá nhân duy nhất

Một hướng dẫn ghi “hãy nhắn cho kỹ sư X” có thể hết hiệu lực khi họ chuyển nhóm hoặc nghỉ phép. Cần alias/team queue, backup owner, lịch trực và quy trình bàn giao; có thể kèm người phụ trách cụ thể nhưng không phụ thuộc duy nhất vào họ.

## 18. Phân tuyến yêu cầu hỗ trợ: câu hỏi, lỗi tích hợp, sự cố hay bảo mật?

Không phải mọi request hỗ trợ đều có cùng mức khẩn cấp.

| Loại | Ví dụ | Đường xử lý đề xuất |
| --- | --- | --- |
| **Documentation question** | “`nextCursor` có thể rỗng không?” | KB/FAQ và Developer Support |
| **How-to / migration** | “SDK 2.x sửa flow 202 thế nào?” | Migration guide, code sample, partner engineering |
| **Contract ambiguity** | Docs ghi 409 nhưng API trả 412 | API owner xác minh spec vs implementation |
| **SDK bug** | Deserialize enum mới bị exception | SDK maintainer + API owner nếu contract liên quan |
| **Production incident** | API tăng 503, ảnh hưởng đơn hàng | Incident/on-call process; không nằm chờ FAQ ticket |
| **Data correctness issue** | Batch thiếu đơn, tạo trùng payment | Business critical + engineering triage/đối soát |
| **Access and credential** | Token audience/scope không phù hợp | IAM/Security và owner được xác thực |
| **Vulnerability report** | Có dấu hiệu xem được đơn tenant khác | Kênh security disclosure hạn chế quyền |
| **Change request** | Muốn thêm filter hoặc export format | Product backlog/feature request |
| **Migration exception** | Cần gia hạn sunset vì kỳ khóa sổ | API owner + risk/business approval |

### 18.1. Cấp độ nghiêm trọng phải mô tả dựa trên tác động

Không mặc định tất cả lỗi 500 là Sev-1, cũng không coi lỗi trả 200 là không nghiêm trọng. Một batch nhận 200 nhưng thiếu dữ liệu tài chính có thể cần xử lý nhanh hơn lỗi 503 trong sandbox.

Một thang phân loại minh họa:

~~~text
Critical: Rủi ro an toàn, tiền, dữ liệu hoặc ngừng luồng nghiệp vụ quan trọng.
High: Tích hợp production chính bị gián đoạn, có workaround hạn chế.
Normal: Lỗi tái hiện nhưng có đường tạm/không ảnh hưởng lớn.
Question: Cần giải thích hoặc cải thiện tài liệu.
~~~

**Không gán thời gian đáp ứng/SLA giả** trong bài học. Mỗi API provider phải công bố giờ hỗ trợ, mức dịch vụ và kênh incident **theo hợp đồng thực tế**; thời gian phản hồi đầu tiên khác thời gian giải quyết cuối cùng.

### 18.2. Support hours và incident coverage có thể khác

Developer Support có thể hoạt động theo giờ làm việc, trong khi hệ thống thanh toán yêu cầu on-call 24/7. Tài liệu phải phân biệt **giờ hỗ trợ chung, điều kiện escalations, khu vực/múi giờ và kênh khẩn cấp**, tránh gửi sự cố production vào biểu mẫu chỉ được đọc ngày hôm sau.

## 19. Ticket chất lượng: đủ để điều tra nhưng không rò dữ liệu

Một ticket chỉ ghi “API không chạy” thường làm chậm phân tích. Nên cung cấp mẫu có thể sao chép:

~~~yaml
issueType: integration-bug
apiProduct: Orders API
apiVersion: v2
environment: production
observedAt: "2027-05-06T10:15:00Z"
routeTemplate: "POST /v2/orders"
clientApplication: "partner-a-orders"
sdkVersion: "java-sdk-3.4.1"
httpStatus: 409
errorCode: "IDEMPOTENCY_KEY_REUSED"
requestId: "req-901"
operationId: "op-701"
impact: "Một đơn không thể xác nhận kết quả ở client"
expected: "Lặp lại cùng ý định phải trả kết quả được đối soát"
actual: "Phát sinh conflict khi client gửi body có trường quantity khác"
reproduction: "Sandbox fixture ref: example-781 (không chứa dữ liệu thật)"
knownWorkaround: "Tra cứu operation theo business reference"
~~~

Đây là **ticket mẫu**, không phải format bắt buộc. Trong ticket thực, người gửi chỉ đưa những trường phù hợp và được phép chia sẻ.

### 19.1. Thông tin hữu ích nhất

- Thời gian có timezone và môi trường/region.
- HTTP method + **route template**, API version, SDK version.
- Status HTTP, error code và `requestId` (nếu có).
- `operationId`/`eventId` cho luồng async/webhook, theo quyền.
- Expected vs actual behavior dựa trên tài liệu phiên bản nào.
- Reproduction nhỏ nhất **đã redacted** hoặc dữ liệu synthetic.
- Tần suất, tỷ lệ ảnh hưởng, business impact, cách khắc phục tạm.
- Changelog change ID/guide section liên quan.

### 19.2. Những thứ không đưa vào ticket thường

- Raw `Authorization: Bearer ...`, refresh token, API key.
- Password, private key, webhook HMAC secret, chữ ký dài hạn.
- Toàn bộ body đơn hàng chứa tên, số điện thoại, địa chỉ khách.
- Payload thanh toán, thông tin tài chính ngoài nhu cầu điều tra.
- Signed download URL có thể cho người khác truy cập dữ liệu.
- PII của tenant khác hoặc screenshot không được che thông tin.

**Nếu cần dữ liệu nhạy cảm để điều tra, phải dùng kênh/chính sách hỗ trợ bảo mật chuyên biệt**, không yêu cầu “gửi token lên ticket để tôi thử”.

### 19.3. Reproduction phải gắn với contract, không chỉ stack trace

Một lỗi SDK parse `status=RETURNING` nên kèm **schema version, JSON fixture tối thiểu và parser configuration**, thay vì chỉ 200 dòng stack trace. Điều này giúp xác định lỗi ở provider, SDK hay logic của consumer.

## 20. Vòng đời ticket và cơ chế escalation

Một quy trình hỗ trợ có thể mô hình hóa:

~~~mermaid
flowchart TD
    A["Consumer gửi yêu cầu với requestId/contract"] --> B["Support nhận và xác minh phạm vi"]
    B --> C{"Phân loại"}
    C -->|"Câu hỏi"| D["Giải thích, chỉ guide/FAQ"]
    C -->|"Bug contract/SDK"| E["Tái hiện và chuyển owner kỹ thuật"]
    C -->|"Incident"| F["Kích hoạt on-call/incident process"]
    C -->|"Security"| G["Chuyển kênh disclosure hạn chế quyền"]
    E --> H["Xác nhận lỗi và mitigation"]
    F --> H
    D --> I["Consumer xác nhận đã giải quyết"]
    H --> J["Fix, workaround hoặc thay đổi tài liệu"]
    J --> K["Kiểm thử và công bố trạng thái"]
    K --> I
    I --> L["Đóng ticket, liên kết KB/changelog"]
~~~

### 20.1. Các trạng thái ticket gợi ý

~~~text
OPEN
  -> TRIAGED
  -> INVESTIGATING
  -> WAITING_FOR_CONSUMER
  -> FIX_READY
  -> VALIDATING
  -> RESOLVED
  -> CLOSED
~~~

Không nhất thiết mọi ticket đi hết các trạng thái. Quan trọng là **consumer có thể thấy ai đang xử lý, cần hành động gì tiếp và khi nào sẽ có thông tin mới**.

### 20.2. Escalation phải có điều kiện rõ

Ví dụ:

- Tác động tiền, đối soát hoặc mất dữ liệu: escalations tới **business + incident owner**.
- Không phản hồi trong cửa sổ hỗ trợ cam kết: escalations tới **team lead/on-call theo hợp đồng**.
- Quyền truy cập sai/tenant data leak: kích hoạt **security process** riêng.
- Lặp lại nhiều ticket cùng một thay đổi: escalations cho API owner để đánh giá rollback/communication.
- Đối tác không kịp sunset: chuyển sang **migration exception review**, không coi là lỗi kỹ thuật ngẫu nhiên.

### 20.3. Không giữ ticket “resolved” khi chưa kiểm chứng business outcome

“Đã deploy fix” chưa chắc giao dịch đang ở trạng thái đúng. Với bug tạo trùng đơn, support cần giúp consumer **đối soát, làm sạch trạng thái và ngăn lặp** theo quy trình, không chỉ gửi phiên bản SDK mới.

## 21. Tài liệu troubleshooting: từ triệu chứng đến hành động an toàn

Một phần hỗ trợ tự phục vụ nên nhóm theo **triệu chứng quan sát được**.

| Triệu chứng | Kiểm tra trước | Hành động cần tránh |
| --- | --- | --- |
| 401 | Token có đúng issuer/audience/expiry không | Gửi token thật cho support |
| 403/404 | Scope, tenant, resource authorization | Đoán ID tenant khác để thử |
| 400/422 | Schema, field type, null vs missing, media type | Retry nguyên request liên tục |
| 409 | Mã lỗi nghiệp vụ, trạng thái hiện tại | Coi mọi 409 đều là lỗi tạm |
| 412/428 | ETag/If-Match, precondition bắt buộc | Thay ETag mới vào full body cũ mà không merge |
| 429 | Quota, Retry-After, số attempts | Retry đồng loạt, không jitter |
| 503/504 | Availability, operation outcome, idempotency | Giả định POST chưa commit |
| Timeout POST | Business ID, idempotency key, operation status | Tạo business intent mới ngay |
| 202 nhưng job chưa xong | GET operation, deadline, terminal state | Coi 202 là SUCCEEDED |
| Webhook lặp | EventId, delivery ack, inbox dedup | Xử lý side effect hai lần |
| Webhook signature sai | Raw bytes, timestamp, secret version | Bỏ verify signature để thử production |
| Cursor hết hạn | TTL, filter/sort scope, checkpoint | Tự giải mã/sửa cursor opaque |
| Dữ liệu thiếu sau migration | Filter, pagination, scope, consistency | Chỉ kiểm tra HTTP 200 và đóng ticket |

### 21.1. Cây quyết định khi POST bị timeout

~~~mermaid
flowchart TD
    A["POST tạo đơn bị timeout"] --> B{"Có response HTTP đáng tin?"}
    B -->|"Có 201/202"| C["Xử lý theo contract và operation status"]
    B -->|"Không"| D["Ghi UNKNOWN_OUTCOME"]
    D --> E["Tra cứu theo idempotency/business ID"]
    E --> F{"Đã có operation/đơn?"}
    F -->|"Có"| G["Đối soát trạng thái, không tạo trùng"]
    F -->|"Chưa rõ"| H["Retry lookup trong giới hạn và escalate"]
    F -->|"Được contract chứng minh chưa nhận"| I["Retry cùng ý định/key khi an toàn"]
~~~

Không nên bỏ qua chặng **UNKNOWN_OUTCOME** chỉ để UI hiển thị “failed” dễ hiểu hơn. Nếu server đã commit trước khi mất response, việc tạo intent mới có thể gây tác dụng phụ trùng.

### 21.2. Hướng dẫn cần có cách tự đánh giá đã khắc phục

Một KB tốt không chỉ nói “đổi timeout lên 10 giây”; nó còn nói phải **đọc lại business result, kiểm tra retry, đo p95/p99 và xem có phát sinh duplicate không**. Sửa lỗi ở tầng transport không đủ nếu đã có dữ liệu sai.

## 22. Changelog và support phải kết nối với incident communication

Khi một thay đổi có chủ ý dẫn tới sự cố production, có ba luồng thông tin:

1. **Changelog:** thay đổi nào đã/đang phát hành, phạm vi và behavior mong đợi.
2. **Incident updates:** sự cố thực tế, tác động, trạng thái phục hồi và cách giảm rủi ro hiện tại.
3. **Post-incident documentation:** nguyên nhân, sửa đổi contract/docs, follow-up và bài học vận hành.

### 22.1. Đừng giấu incident vào một dòng changelog

Nếu v2 gây 503 toàn vùng, consumer cần biết **có sự cố đang diễn ra, vùng nào bị ảnh hưởng và khi nào có cập nhật tiếp theo**, không chỉ thấy entry “improve performance”.

### 22.2. Đừng biến mọi bug fix thành API version mới

Một bug fix khôi phục behavior đã công bố thường không đòi tạo phiên bản public mới, nhưng có thể cần changelog/incident note nếu consumer đã phụ thuộc vào hành vi lỗi. Nếu fix thay semantics thực tế mà nhiều client đang sử dụng, phải đánh giá tương thích và thông báo.

### 22.3. Mốc sự cố cần nguồn sự thật

Ghi rõ thời gian phát hiện, thời gian bắt đầu ảnh hưởng, mitigation, khôi phục và trạng thái cuối. Đừng gửi lịch cập nhật khác nhau giữa status page, portal, support và changelog mà không giải thích.

## 23. Thông báo thay đổi theo kênh phù hợp từng loại consumer

Một API có nhiều nhóm dùng không nên chỉ dựa vào developer portal.

| Kênh | Hữu ích cho | Rủi ro cần tránh |
| --- | --- | --- |
| Developer portal | Tài liệu chuẩn và lịch sử | Người dùng cũ không quay lại đọc |
| Email technical contact | Đối tác B2B và migration có mốc | Contact lỗi thời, thông báo không tới owner |
| Partner dashboard | Client IDs còn version cũ | Hiển thị dữ liệu vượt tenant |
| RSS/Atom/feed | Tích hợp tự động thông báo | Người đăng ký bỏ qua breaking change |
| SDK warnings/changelog | Developer nâng SDK | Binary cũ không đọc release notes |
| HTTP metadata | Client/gateway thấy ngay khi gọi | Không đảm bảo developer xem được header |
| Incident/status channel | Lỗi production cấp bách | Không nên lẫn với change planned |
| Security advisory channel | Credential/vulnerability | Không công khai chi tiết khai thác khi chưa xử lý |
| Support account manager | Consumer quan trọng/khó nâng cấp | Phụ thuộc người cá nhân nếu không có queue |

### 23.1. Đăng ký nhận thay đổi theo sở thích và phạm vi

Consumer có thể chỉ muốn nhận thông báo cho **Orders API**, cho **webhook shipments**, hoặc cho thay đổi **breaking/security**, thay vì mọi release nội bộ. Cần cân bằng không bỏ sót thông tin quan trọng và tránh spam khiến người nhận bỏ qua.

### 23.2. Xác định “đã nhận thông báo” khác “đã hoàn tất migration”

Một email được mở hoặc click không chứng minh client đã nâng cấp. Nếu dashboard có trạng thái `ACKNOWLEDGED`, vẫn cần `CANARY`, `MIGRATED_VERIFIED` hoặc bằng chứng tương đương trước khi ngừng hỗ trợ phiên bản cũ.

### 23.3. Phải có đường công bố khi thay đổi lịch

Nếu mốc sunset đổi, hãy cập nhật **nguồn lịch chính thức, changelog, migration guide, email/dashboard và các headers liên quan**, kèm lý do. Không âm thầm sửa một bản tin cũ rồi để đối tác khác tiếp tục theo thời hạn ban đầu.

## 24. Changelog cho ngừng hỗ trợ: deprecation, sunset và removal

Các khái niệm có vai trò khác nhau:

- **Deprecation:** không còn khuyến nghị dùng, nhưng có thể vẫn hoạt động.
- **End of support:** thay đổi mức cam kết hỗ trợ theo hợp đồng.
- **Sunset:** mốc dự kiến tài nguyên/khả năng không còn sẵn dùng.
- **Removal:** giao diện thực sự đã bị loại bỏ hoặc vô hiệu hóa.

Một API có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://docs.example.net/migrations/orders-v2>; rel="deprecation"

{
  "id": "ord-501",
  "status": "PAID"
}
~~~

**Deprecation** theo RFC 9745 dùng Structured Field Date như `@1798761600` (mốc minh họa 2027-01-01T00:00:00Z). **Sunset** theo RFC 8594 dùng HTTP-date. Hai header là tín hiệu công bố, không tự động buộc server tắt ở ngày đó và không thay một migration guide đầy đủ.

### 24.1. Không mặc định mọi removal đều phải trả 410

`410 Gone` có thể phù hợp khi resource được biết đã không còn và sự mất đi được dự kiến có tính dài hạn. Nhưng không có quy tắc mọi endpoint sunset đều phải trả 410, cũng không nên lộ sự tồn tại resource của tenant khác. Chọn 404/410/error body theo HTTP semantics và policy.

### 24.2. Changelog về deprecation phải nêu rõ phạm vi

Nếu chỉ SDK Java 1.x hết hỗ trợ nhưng Orders API v1 còn hoạt động, **đừng phát header Sunset cho toàn bộ API** khiến tất cả consumer tưởng endpoint sắp tắt.

### 24.3. Hỗ trợ ngoại lệ

Một đối tác có thể được gia hạn theo hợp đồng và rủi ro. Mục changelog vẫn mô tả chính sách chung; dashboard/partner support thể hiện ngoại lệ **có owner, scope và expiry**, không lộ dữ liệu của đối tác khác.

## 25. Quy trình đính chính khi changelog hoặc guide sai

Tài liệu không phải bất biến tuyệt đối. Một ví dụ bị sai hoặc một ngày rollout đổi cần được sửa minh bạch.

### 25.1. Những trường hợp thường gặp

- Changelog ghi field `optional` nhưng production bắt `required`.
- SDK guide nói 201, server trả 202 theo feature flag.
- Ví dụ HMAC ký JSON đã parse trong khi server ký raw body.
- Mã lỗi trong docs là `RESOURCE_CONFLICT` nhưng response thực tế là `ORDER_STATE_CONFLICT`.
- Link sandbox không hoạt động hoặc yêu cầu scope khác.
- Ngày production bị lùi so với announcement.

### 25.2. Phân biệt documentation bug với runtime bug

Nếu docs sai còn API thực thi đúng contract đã phê duyệt, sửa tài liệu và cân nhắc thông báo **docs correction**. Nếu API khác hợp đồng, cần đánh giá **implementation defect hoặc contract change**, không lặng lẽ sửa docs để hợp thức hóa hành vi có thể breaking.

### 25.3. Cách đính chính nên có dấu vết

~~~text
CHANGE ID: ORDERS-CHANGE-2027-021
Correction published at: 2027-04-05T09:00:00Z
Previous text: "GET /operations returns 201 after completion"
Corrected text: "GET /operations returns 200 with status=SUCCEEDED"
Reason: Documentation example error; no API behavior change
Action: No migration step changes required
~~~

Nếu sửa nội dung làm thay đổi quyết định của consumer, phải **chủ động thông báo** tới những bên đã nhận phiên bản cũ thay vì chỉ cập nhật trang.

### 25.4. Đừng xóa lịch sử quan trọng

Một permalink từng được dùng trong ticket/incident cần tiếp tục hoạt động hoặc redirect tới entry mới, không trả 404 chỉ vì website được tái cấu trúc.

## 26. Chất lượng tài liệu đo bằng khả năng hoàn thành tích hợp

Số trang, số ví dụ hoặc số lần xem docs không tự chứng minh người dùng tích hợp được.

### 26.1. Metrics có thể hữu ích

| Chỉ số | Câu hỏi | Điểm mù |
| --- | --- | --- |
| Time to first successful API call | Người mới gọi API đúng nhanh không? | Một call 200 chưa chứng minh workflow đúng |
| Time to complete integration | Mất bao lâu để kết thúc use case? | Phụ thuộc độ khó nghiệp vụ |
| Repeated support questions | Mục nào giải thích chưa rõ? | Có thể do người dùng không tìm thấy tài liệu |
| Broken link/example failures | Docs có tự nhất quán không? | Test không bao phủ business semantics |
| Migration completion per consumer | Ai đã chuyển v1→v2? | Tự khai khác kết quả production |
| 4xx/5xx after change | Thay đổi có gây hồi quy không? | Có lỗi dữ liệu không hiện qua status |
| SDK deserialization failures | Enum/schema mới có làm client cũ lỗi? | Chỉ thấy ở client có telemetry |
| Webhook delivery errors/DLQ | Receiver hiểu hợp đồng mới không? | Có thể vẫn xử lý business trùng sau 2xx |
| Support first response and resolution | Kênh hỗ trợ có đáp ứng cam kết không? | Thời gian nhanh không đồng nghĩa sửa đúng |
| Business reconciliation accuracy | Tích hợp có giữ đúng dữ liệu/tiền không? | Cần nguồn đối chiếu đáng tin |

### 26.2. Dùng feedback cải thiện docs

Nếu nhiều ticket cùng hỏi “vì sao POST trả 202?” thì **thêm hướng dẫn ngay vào mục 202 và SDK examples**, không chỉ đóng từng ticket bằng câu trả lời giống nhau.

### 26.3. Chú ý trải nghiệm tìm kiếm

Một guide tốt nhưng không tìm được qua từ “timeout”, “async order”, “API 202” hoặc mã lỗi có thể có giá trị thực tế thấp. Cần metadata, tags, redirects, mục lục và liên kết từ error documentation.

### 26.4. Không theo dõi người dùng vượt nhu cầu

Telemetry trang docs và support phải tuân chính sách privacy, data minimization và retention. Không thu thập raw token, query nhạy cảm hoặc lịch sử truy cập cá nhân chỉ để tăng chỉ số “docs adoption”.

## 27. OpenAPI 3.1 và phần tài liệu hỗ trợ: ví dụ tích hợp

OpenAPI có thể chỉ đến **đầu mối hỗ trợ** ở `info.contact`, đồng thời mô tả operation, status và schema. Ví dụ rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 2.0.0
  description: >
    Giao diện tạo và theo dõi đơn. Xem changelog và migration
    guide trong developer portal tại URL chính thức của dịch vụ.
  contact:
    name: Orders API Developer Support
    url: https://docs.example.net/support/orders
servers:
  - url: https://api.example.net
paths:
  /v2/orders:
    post:
      summary: Tạo đơn hoặc tiếp nhận operation tạo đơn
      operationId: createOrder
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              properties:
                externalOrderId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Đơn được tạo ngay theo contract
        "202":
          description: Đã nhận xử lý bất đồng bộ
          headers:
            Location:
              description: URI operation status
              schema:
                type: string
        "409":
          description: Xung đột nghiệp vụ hoặc idempotency
        "422":
          description: Nội dung không hợp lệ
        "429":
          description: Vượt hạn mức
  /v2/operations/{operationId}:
    get:
      summary: Tra cứu kết quả operation
      operationId: getOperation
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Trạng thái operation, kể cả FAILED
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status]
                properties:
                  operationId:
                    type: string
                  status:
                    type: string
                    enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
                  result:
                    type: object
                  error:
                    type: object
        "404":
          description: Không tìm thấy hoặc không tiết lộ
~~~

Ví dụ này **chưa phải OpenAPI production hoàn chỉnh**: thiếu security schemes, toàn bộ error response schemas, quy tắc `Idempotency-Key`, polling, tenant policy và nhiều mô tả khác. URL `example.net` là placeholder. Đầu mối hỗ trợ phải được provider duy trì thật.

### 27.1. OpenAPI `info.contact` không đủ cho escalation

Nó có thể chỉ tới portal support, nhưng không diễn đạt đầy đủ **phân tuyến incident, security disclosure, support hours, severity và owner từng API**. Cần tài liệu hỗ trợ riêng, không nhồi tất cả vào một chuỗi description.

### 27.2. Changelog có thể tham chiếu OpenAPI snapshots

Một entry nên trỏ tới bản OpenAPI trước/sau hoặc một diff đáng tin, để developer dùng tooling của họ so sánh. Nhưng **dữ liệu về behavior và migration steps** vẫn phải được mô tả bằng văn bản.

### 27.3. Sample code cần có cảnh báo môi trường

Không dùng token thật trong ví dụ. URI, request IDs, secret và idempotency key là minh họa; khi đưa vào tutorial interactive phải có **cơ chế cấp credential sandbox riêng và scope tối thiểu**.

## 28. Case study: đối tác bị lỗi sau khi nâng SDK, changelog có cứu được không?

Đối tác A dùng Java SDK 2.x để đồng bộ đơn từ B. Nhóm B phát hành API v2 và Java SDK 3.x kèm thay đổi tạo đơn bất đồng bộ.

### 28.1. Trước khi nâng

A gọi POST và chờ 201 + orderId:

~~~text
response = ordersClient.createOrder(input)
saveOrderId(response.getOrderId())
~~~

Các bước retry theo mã lỗi cũ đã hoạt động lâu trong môi trường A.

### 28.2. Changelog bị viết quá chung chung

Giả sử một mục chỉ ghi:

> “Orders API upgraded. Java SDK 3.0 available. Better performance.”

A không thấy 202, operationId, error changes, idempotency hoặc callback policy. Họ nâng SDK nhưng giữ logic cũ, khiến đơn có thể bị đánh dấu “thất bại” khi không thấy orderId.

### 28.3. Changelog đúng cần nêu khác biệt

~~~text
Change ID: ORDERS-CHANGE-2027-021
Impact: BREAKING for synchronous create-order clients
Before: POST /v1/orders -> 201 + orderId
After:  POST /v2/orders -> 201 or 202 + operationId
Required:
  - Poll GET /v2/operations/{operationId} if 202
  - Use stable Idempotency-Key across attempts
  - Handle business status FAILED independently of HTTP 200
  - Reconcile on timeout; do not create new intent
Java SDK:
  - Min supported migration example: 3.x
Docs:
  - /guides/migrations/orders-v1-v2
  - /reference/orders-v2
Support:
  - Orders API Developer Support
~~~

Nếu triển khai v2 chỉ trả 202, entry phải ghi đúng **“trả 202”** thay vì “201 hoặc 202”; nội dung công bố phải phù hợp behavior thực tế theo từng môi trường/feature flag.

### 28.4. Support ticket tái hiện lỗi

A gửi ticket có:

- `clientApplication=partner-a-order-sync`.
- SDK 3.x, production, method và route.
- `requestId` của lần tạo.
- HTTP 202 và response đã redacted.
- Expected “có orderId ngay”; actual “chỉ có operationId”.
- Lịch sử job/bản ghi có thể bị tạo trùng.

Support đối chiếu change ID và guide, hướng dẫn A **tra cứu operation đã có trước khi retry** để ngăn trùng đơn. Nếu thực sự server trả body khác spec, API technical owner phải xác minh và sửa contract/docs phù hợp.

### 28.5. Sau khi khắc phục

A chạy contract tests với các nhánh `201/202/409/429/504`, xác minh job terminal và kết quả kinh doanh, rồi canary theo tenant. B cập nhật KB với câu hỏi “Vì sao v2 POST không trả orderId ngay?” để giảm ticket tương tự.

### 28.6. Điều rút ra

Changelog là **tín hiệu thay đổi**; guide là **thao tác nâng cấp**; support là **đường phục hồi và cải thiện hợp đồng**. Thiếu một trong ba, consumer dễ phải tự đoán ý nghĩa của API đang thay đổi.

## 29. Ma trận kiểm thử tài liệu, migration và support

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Change nhỏ chỉ sửa typo | Ghi đúng docs correction, không bịa API behavior change |
| Thay field response optional | Có impact note cho strict parsers và SDK |
| Thêm enum value | Có hướng unknown enum/fail-safe, test client cũ |
| Đổi request required field | Changelog đánh dấu breaking và migration cụ thể |
| Đổi auth scope | Guide có bước cấp quyền/credential, không log token |
| Đổi 201 thành 202 | Guide mô tả operation status và failure |
| Đổi error format | Mapping status/code/Problem Details đầy đủ |
| Bắt buộc `If-Match` | Hướng GET ETag và xử lý 412/428 |
| Đổi offset sang cursor | Ví dụ lấy next cursor, checkpoint và consistency |
| Đổi webhook signature | Hướng raw body, timestamp và secret rotation |
| Webhook gửi lặp/sai thứ tự | Guide test dedup/event version |
| Sandbox và production bật khác ngày | Changelog nêu hai mốc rõ |
| Rollout chỉ một số tenants | Entry không tuyên bố đã active cho tất cả |
| Changelog đổi ngày | Có cập nhật tất cả kênh và lịch sử sửa |
| Link guide cũ | Có permalink/redirect hoạt động |
| API reference latest lên v3 | Guide v1→v2 vẫn trỏ đúng bản |
| Docs có raw bearer token | Kiểm tra chống rò bí mật thất bại |
| SDK sample thiếu dependency/version | Example validation phát hiện |
| 401/403 trong troubleshooting | Chỉ dẫn auth hợp lệ, không xin raw token |
| Timeout POST đã commit | Guide yêu cầu đối soát, không POST tạo mới |
| Ticket thiếu thời gian/requestId | Support yêu cầu bổ sung thông tin không nhạy cảm |
| Ticket có token thật | Cơ chế redaction/quarantine theo policy |
| Lỗi production nghiêm trọng | Vào incident channel, không nằm chờ ticket FAQ |
| Báo cáo lỗ hổng tenant | Chuyển đúng security disclosure channel |
| Support câu hỏi lặp nhiều lần | Có cập nhật KB/guide với dấu vết |
| Migration v2 đã deploy nhưng batch cũ còn v1 | Không kết luận migration verified |
| SDK client cũ parse lỗi enum | Contract test phiên bản đang dùng phát hiện |
| Link contact trong OpenAPI | Trỏ tới kênh được sở hữu và còn hoạt động |
| Hết giờ Developer Support nhưng có incident | Hướng dẫn kênh on-call theo cam kết |
| Tắt v1 nhưng còn event DLQ v1 | Replay/decoder có kế hoạch rõ |
| Chuyển đổi tạo đơn sai business state | Kiểm thử kết quả cuối và đối soát |
| Guide nói “retry” nhưng thiếu giới hạn | Review yêu cầu deadline/backoff/idempotency |
| Security fix khẩn cấp | Thông báo và migration theo rủi ro, không giữ lỗ hổng |
| Support closure sau fix | Consumer có bằng chứng xác nhận outcome |
| Tài liệu dịch đa ngôn ngữ | Các bản đồng bộ mốc, mã lỗi và link chính |

**Kiểm thử tài liệu phải nhìn tới hành vi consumer**, không chỉ Markdown render hay link hoạt động. Một ví dụ JSON đúng cú pháp nhưng sai ngữ nghĩa `202` vẫn là lỗi nghiêm trọng.

## 30. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Changelog chính là danh sách commit.” | Changelog mô tả thay đổi quan sát được bởi consumer |
| “Đã có OpenAPI thì không cần changelog.” | OpenAPI không tự kể timeline, impact và migration |
| “Có changelog thì không cần migration guide.” | Guide đưa bước thực hiện và kiểm chứng |
| “Thêm field JSON chắc chắn an toàn.” | Strict parsers, ETL và nullability có thể bị ảnh hưởng |
| “SDK 3.0 nghĩa API cũng là v3.” | Phiên bản SDK/API/deploy có vòng đời riêng |
| “Đã deploy là released cho mọi tenant.” | Rollout có thể theo canary/region/feature flag |
| “Changelog chỉ nên ghi breaking changes.” | Additive, operational, security và docs corrections cũng có ích |
| “Chỉ cần ngày công bố, không cần ngày hiệu lực.” | Consumer cần biết khi nào behavior đổi theo môi trường |
| “Guide chỉ cần ví dụ success.” | Error, timeout, retry, auth và side effects quan trọng |
| “Nâng URL từ v1 sang v2 là migration xong.” | Status, schema, state machine và nghiệp vụ có thể khác |
| “HTTP 200 từ GET operation nghĩa job thành công.” | Có thể 200 + status FAILED |
| “202 Accepted nghĩa có orderId cuối.” | Có thể mới QUEUED/RUNNING |
| “Mọi 409 retry được.” | Phải phân loại theo error code và business state |
| “Sau timeout có thể tạo intent mới.” | Outcome chưa biết, cần tra cứu/idempotency |
| “Webhook delivery 204 nghĩa business receiver đã xử lý xong.” | Có thể chỉ ghi bền vững event |
| “Mọi câu hỏi gửi thẳng cho một kỹ sư duy nhất.” | Cần team ownership/backup và escalation |
| “Ticket càng nhiều dữ liệu càng dễ sửa.” | Secret/PII phải được loại bỏ hoặc dùng kênh bảo vệ |
| “SLA response là deadline sửa xong.” | First response khác resolution commitment |
| “Bug docs thì cứ sửa âm thầm.” | Sửa ảnh hưởng consumer cần đính chính và lịch sử |
| “Có support tốt thì docs không cần cập nhật.” | Ticket lặp lại là tín hiệu cải thiện docs |
| “Chỉ đo ticket count là chất lượng tích hợp.” | Cần business outcomes và time-to-integration |
| “Đã click email là đã nâng cấp.” | Acknowledgement khác migration verified |
| “Sunset header tự tắt API.” | Header là thông báo, server phải quản lý cutover |
| “Ngừng SDK nghĩa ngừng mọi API.” | Phạm vi hỗ trợ phải tách biệt |
| “Giữ hành vi mất an toàn là nghĩa vụ tương thích.” | Security fix có thể cần ưu tiên và thông báo thích hợp |

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Một API bổ sung `deliveryWindow` vào JSON. Changelog có nên viết “không ảnh hưởng client” không?

**Trả lời:** Không chắc. Cần kiểm tra strict parser, SDK, ETL, nullability và dữ liệu nhạy cảm; ghi rõ điều kiện tương thích.

**Câu 2.** Tại sao changelog không thay được OpenAPI reference?

**Trả lời:** Changelog tóm tắt lịch sử thay đổi; reference mô tả request, response, headers và schema của contract hiện tại. Cần cả hai.

**Câu 3.** Khi POST v1 trả 201 nhưng POST v2 trả 202, migration guide cần hướng dẫn điều gì?

**Trả lời:** Nhận operationId, GET status đến terminal, phân biệt HTTP 200 với business success, idempotency và đối soát khi mất response.

**Câu 4.** Java SDK 3.x được phát hành. Có được kết luận API major version phải thành v3?

**Trả lời:** Không. SDK version và API version là các định danh khác nhau.

**Câu 5.** Nếu production bật feature mới sau sandbox một tháng, changelog nên ghi ngày nào?

**Trả lời:** Ghi cả mốc sandbox và production, kèm tình trạng rollout/tenant scope; không chỉ một ngày mơ hồ.

**Câu 6.** Consumer hỏi cách khắc phục 412. Trả lời “retry PATCH” có đủ không?

**Trả lời:** Không. Client cần GET trạng thái và ETag mới, so sánh/hợp nhất thay đổi rồi gửi lại an toàn; không dùng payload cũ để ghi đè.

**Câu 7.** Vì sao cần `requestId` khi mở ticket?

**Trả lời:** Giúp provider truy vết attempt cụ thể mà không cần người dùng gửi access token hoặc toàn bộ payload nhạy cảm.

**Câu 8.** Một đối tác báo nghi ngờ đọc được dữ liệu tenant khác. Có nên gửi vào public FAQ ticket không?

**Trả lời:** Không. Chuyển kênh security disclosure/incident theo chính sách hạn chế quyền.

**Câu 9.** Support đã triển khai fix, nhưng business reconciliation còn sai. Ticket có thể coi hoàn tất chưa?

**Trả lời:** Chưa chắc. Cần xác nhận dữ liệu/tác dụng phụ cuối và hướng khắc phục tồn đọng.

**Câu 10.** Mục changelog đã công bố một ngày rollout nhưng thực tế lùi hai tuần. Làm gì?

**Trả lời:** Cập nhật nguồn lịch, changelog, guide, email/dashboard, ghi lịch sử đính chính và thông báo cho consumer liên quan.

**Câu 11.** Nếu webhook nhận được 2xx rồi receiver xử lý business lỗi sau đó, provider có nên gửi lại event ngay không?

**Trả lời:** Không mặc định. Nếu ack nghĩa durable acceptance, receiver chịu trách nhiệm xử lý lại nội bộ; cần xem delivery contract.

**Câu 12.** KPI nào giúp đánh giá migration guide hữu dụng hơn số lượt xem?

**Trả lời:** Tỷ lệ tích hợp thành công với test dữ liệu/lỗi, thời gian hoàn thành migration, tần suất câu hỏi lặp, business outcomes và kết quả đối soát.

**Câu 13.** Vì sao một changelog entry nên có change ID và permalink?

**Trả lời:** Để liên kết thống nhất giữa docs, support tickets, thông báo, code/test và lịch sử sửa đổi.

**Câu 14.** Có nên đưa token thật vào curl snippet để đối tác chạy nhanh hơn?

**Trả lời:** Không. Dùng placeholder và hướng dẫn cấp credential sandbox có quyền tối thiểu.

## 32. Checklist quản lý changelog và hỗ trợ tích hợp

- [ ] Có **changelog công khai/phù hợp đối tượng** với change ID và permalink ổn định.
- [ ] Mỗi entry xác định scope: API, method/path, field, SDK, webhook, version.
- [ ] Phân biệt change **informational, additive, breaking, behavioral, security, operational**.
- [ ] Ngày công bố, sandbox availability và production effective date có timezone.
- [ ] Entry ghi rõ trạng thái: announced, rolling out, released, deprecated...
- [ ] Không xem SDK version, API version và backend build là một.
- [ ] Có before/after khi thay request/response/status/semantics.
- [ ] Changelog dẫn tới migration guide và bản OpenAPI/reference đúng version.
- [ ] Migration guide mở đầu bằng **ai bị ảnh hưởng và cần làm gì**.
- [ ] Có field/enum/nullability/unit mapping khi dữ liệu đổi.
- [ ] Có hướng dẫn chuyển lỗi HTTP, Problem Details, retry và auth.
- [ ] Có hướng dẫn 201/202, operation status, idempotency và UNKNOWN_OUTCOME khi cần.
- [ ] Có ví dụ pagination/cursor và kiểm chứng ETL nếu thay collection queries.
- [ ] Có migration webhook: event type, schema, signature, retry, dedup, replay.
- [ ] Có test cases/fixtures sandbox và tiêu chí nghiệm thu business outcomes.
- [ ] Có phương án canary, rollback/forward-fix và xử lý data đã commit.
- [ ] Có Docs-as-Code/review và kiểm tra examples, links, OpenAPI, secrets.
- [ ] Có một nguồn lịch chính thức để tránh mốc mâu thuẫn giữa các kênh.
- [ ] Có log đính chính khi tài liệu sai hoặc lịch thay đổi.
- [ ] Portal/SDK/docs có kênh đăng ký theo dõi thay đổi phù hợp.
- [ ] Có đầu mối hỗ trợ **theo API và loại vấn đề**, backup owner và escalation.
- [ ] Phân biệt developer support, incident/on-call và security disclosure.
- [ ] Công bố support hours, severity và cam kết đáp ứng theo hợp đồng thực tế.
- [ ] Ticket mẫu yêu cầu method, route, version, timestamp, requestId và reproduction.
- [ ] Không thu thập token, secret hoặc PII ngoài phạm vi cần thiết.
- [ ] Ticket có owner/status, đường chuyển nhóm và quy trình xác nhận giải quyết.
- [ ] FAQ/troubleshooting bao phủ 401/403, 409/412, 429, 503, timeout và webhook.
- [ ] Ticket lặp trở thành đầu vào cải thiện changelog/guide/SDK examples.
- [ ] Đo chất lượng qua kết quả tích hợp và dữ liệu đúng, không chỉ lượt xem docs.
- [ ] Thay đổi support policy/deprecation/sunset được công bố đúng phạm vi và lịch.
- [ ] Migration được xác minh theo từng consumer, không chỉ một ứng dụng chung.
- [ ] Có kế hoạch hỗ trợ người dùng mới và xử lý client còn ở version cũ.

## 33. Ghi nhớ và tài liệu tham khảo

Một API có thể được mô tả bằng OpenAPI rất đầy đủ mà vẫn khó tích hợp nếu consumer **không biết điều gì đã đổi, không tìm được cách nâng cấp và không biết ai chịu trách nhiệm khi phát sinh vấn đề**. Changelog, migration guide và đầu mối hỗ trợ chính là ba phần giúp hợp đồng API có thể sống và tiến hóa trong thực tế.

**Changelog** phải cho người dùng biết thay đổi quan sát được, thời điểm, phạm vi, tác động và hành động cần làm. **Migration guide** phải biến điều đó thành các bước before/after, code, lỗi, kiểm thử, rollout và rollback an toàn. **Đầu mối hỗ trợ** phải giúp phân tuyến câu hỏi, lỗi tích hợp, incident và rủi ro bảo mật tới đúng người, với dữ liệu chẩn đoán đủ dùng nhưng không lộ bí mật.

Hãy quản lý tài liệu như một sản phẩm: **có owner, version, review, kiểm tra tự động, kênh thông báo, history và vòng phản hồi**. Mục tiêu cuối cùng không phải số trang changelog được xuất bản, mà là việc bên tiêu thụ có thể **hiểu đúng hợp đồng, thực hiện chuyển đổi an toàn và giữ kết quả nghiệp vụ nhất quán khi API phát triển**.

**Tài liệu tham khảo định hướng:** OpenAPI Specification 3.1 (đặc tả, examples, `info.contact` và `deprecated`); RFC 9110 (*HTTP Semantics*, status codes và `Retry-After`); RFC 9457 (*Problem Details for HTTP APIs*); RFC 9745 (*The Deprecation HTTP Response Header Field*); RFC 8594 (*The Sunset HTTP Header Field*); JSON Schema 2020-12; RFC 7386 (*JSON Merge Patch*); các thực hành consumer-driven contract testing, Docs-as-Code và API lifecycle governance. Tên URI, change ID, support category, mốc, response và workflow trong bài chỉ là ví dụ giáo dục; cần xác nhận với hợp đồng và hệ thống thực tế trước khi sử dụng.


