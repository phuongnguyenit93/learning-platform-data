# Kiểm thử dựa trên phản hồi, thời gian và tương tác ngoài băng

Một DAST scanner gửi hai HTTP request tới cùng endpoint và nhận hai kết quả khác nhau. Trường hợp A có status `200`, trường hợp B có `500`. Đó có phải bằng chứng SQL injection không? **Chưa chắc**: lỗi có thể đến từ xác thực, dữ liệu đầu vào sai định dạng, proxy hoặc bộ giới hạn tốc độ. Tương tự, một request chậm thêm hai giây không tự chứng minh lỗ hổng *blind injection*; một callback DNS đến máy chủ thử nghiệm cũng không tự chứng minh hệ thống đã gửi dữ liệu nhạy cảm.

Để đánh giá một phát hiện DAST có cơ sở, cần hiểu **công cụ quan sát tín hiệu gì, tín hiệu đó có nguyên nhân nào khác và phép thử đối chứng nào bác bỏ được giả thuyết sai**. Bài này thuộc chương **Cơ chế DAST**, module **DEVSECOPS_SAST_DAST**. Nội dung tập trung vào ba họ kỹ thuật: **dựa trên phản hồi (response-based)**, **dựa trên thời gian (time-based)** và **tương tác ngoài băng (out-of-band, OOB/OAST)**. Người học cũng thực hành đọc kết quả, giảm false positive, kết hợp Semgrep/CodeQL với OWASP ZAP và đưa kiểm chứng vào CI/CD.

> **Phạm vi an toàn:** Mọi URL, ứng dụng và dữ liệu trong ví dụ đều là giả lập. Chỉ chạy thử trên môi trường do bạn sở hữu hoặc được ủy quyền rõ ràng. Phép thử time-based phải giới hạn tần suất và thời lượng; OOB chỉ gửi tới listener do nhóm kiểm thử kiểm soát, không ghi dữ liệu khách hàng, token hay bí mật vào callback.

## 1. DAST quan sát những gì khi không nhìn trực tiếp mã nguồn?

**Dynamic Application Security Testing (DAST)** là việc đánh giá ứng dụng *đang chạy* qua các giao diện quan sát được: HTTP, API, luồng đăng nhập, trình duyệt, dịch vụ mạng hoặc các tích hợp được phép. DAST khác **SAST**, vốn phân tích mã nguồn hoặc biểu diễn chương trình để tìm cấu trúc và luồng dữ liệu có rủi ro.

Một phép thử DAST thường có cấu trúc:

```text
Giả thuyết về điểm yếu
       ↓
Thiết kế request/đầu vào thay đổi có kiểm soát
       ↓
Gửi qua đúng identity, session, route, method, môi trường
       ↓
Quan sát phản hồi, trạng thái dữ liệu, thời gian hoặc callback
       ↓
So sánh baseline và đối chứng
       ↓
Đánh giá bằng chứng, nguyên nhân khác, giới hạn phạm vi
       ↓
CONFIRMED / FALSE_POSITIVE / INCONCLUSIVE / NOT_RUN
```

DAST thường **không nhìn thấy trực tiếp** nhánh trong controller, truy vấn SQL hay lời gọi thư viện. Công cụ phải suy ra hành vi qua quan sát. Điều đó làm hai khái niệm rất quan trọng:

- **Tín hiệu (signal):** thay đổi trong phản hồi, độ trễ, DNS/HTTP callback hoặc trạng thái dữ liệu mà scanner ghi nhận.
- **Bằng chứng về lỗ hổng (security evidence):** tín hiệu đã được đối chiếu với request, quyền, điều kiện kiểm soát và cơ chế gây ra nó; đủ để kết luận một chính sách bảo mật bị vi phạm.

Không nên đánh đồng hai khái niệm.

### 1.1. Ba nhóm cơ chế

| Cơ chế | Kênh quan sát | Thường dùng để tìm | Bằng chứng yếu nếu chỉ có |
|---|---|---|---|
| **Response-based** | HTTP status/body/header/redirect, DOM, thông báo lỗi, dữ liệu trả về hoặc thay đổi trạng thái | Injection phản ánh trong kết quả, XSS, lỗi xử lý đầu vào, thông tin rò rỉ, authorization | Một status `500` hoặc chuỗi input được phản chiếu |
| **Time-based** | Thời gian từ gửi request đến mốc phản hồi đã định nghĩa; chênh lệch có kiểm soát | Lỗi *blind* khi không có thông điệp phản ánh, tác động lên truy vấn/xử lý đồng bộ | Một request bất thường chậm |
| **Out-of-band (OOB/OAST)** | DNS, HTTP(S) hoặc giao thức callback tới listener có kiểm soát | SSRF dạng blind, một số XXE, tương tác mạng ngoài băng và đường đi không thấy trực tiếp trong response | Một truy vấn DNS không tương quan hoặc chỉ thấy HTTP `200` ở request gốc |

Ba nhóm có thể dùng **kết hợp**, không loại trừ nhau. Một request có thể trả body bình thường, chậm hơn baseline và làm máy chủ gửi callback OOB. Để hiểu lỗ hổng, cần phân biệt bằng chứng nào xác nhận *đường xử lý*, bằng chứng nào xác nhận *dữ liệu không tin cậy điều khiển hành vi* và bằng chứng nào chứng minh *tác động bảo mật*.

### 1.2. Tập hợp tín hiệu trong một phép thử

```mermaid
flowchart LR
    A["DAST client\nrequest đã xác định"] --> B["App + proxy + framework"]
    B --> C["Response\nstatus/body/headers"]
    B --> D["Thời gian xử lý\ntiming"]
    B --> E["Mạng ngoài\nDNS/HTTP callback"]
    B --> F["Trạng thái backend\nside effect"]
    C --> G["Đối chiếu baseline,\nquyền và cấu hình"]
    D --> G
    E --> G
    F --> G
    G --> H["Triage mức độ bằng chứng"]
```

Điểm đáng chú ý: một DAST scanner có thể chỉ nhìn C và D; để thấy E phải có **dịch vụ lắng nghe OOB**; còn F có thể cần test harness/fixture và quyền đọc dữ liệu test. Không có một tín hiệu nào bảo đảm mọi điểm yếu đã được bao phủ.

## 2. Chuẩn bị baseline đáng tin trước khi thử đầu vào khác thường

**Baseline** là các quan sát từ luồng hợp lệ hoặc đầu vào trung tính, cùng điều kiện test. Không có baseline, rất khó phân biệt phản ứng của ứng dụng với thay đổi do mạng, phiên đăng nhập hay dữ liệu.

### 2.1. Ghi nhận môi trường và quyền

Tối thiểu cần có:

1. **Đích:** hostname test, build/commit, environment, API version và reverse proxy/ingress liên quan.
2. **Request:** method, path, query, body, header cần thiết, loại content, token/session được cấp hợp lệ.
3. **Danh tính:** anonymous, viewer, editor, admin, tenant/owner của dữ liệu nếu kiểm thử phân quyền.
4. **Trạng thái ban đầu:** đối tượng test tồn tại, tài khoản hoạt động, cache và background job có ảnh hưởng không.
5. **Chính sách an toàn:** endpoints được phép, tốc độ tối đa, tổng số phép thử, thao tác ghi, dừng thử khi có tác động không mong muốn.
6. **Kênh quan sát:** nơi lưu status/body đã redact, latency và callback; đồng bộ đồng hồ nếu cần so sánh sự kiện.

Nên dùng **fixture dữ liệu giả** và request có thể tái tạo. Khi một ca tìm kiếm dùng mã đơn `order-a-001`, test phải biết đơn đó tồn tại và user đang có quyền; nếu không, HTTP `404` là hành vi bình thường chứ chưa phải cơ chế chống injection.

### 2.2. Các biến có thể làm sai lệch so sánh

| Biến nhiễu | Tác động | Cách giảm |
|---|---|---|
| Token hết hạn hoặc cookie mất | Toàn bộ thử nghiệm trở thành `401` hoặc chuyển login | Smoke test phiên trước và trong scan |
| Cache CDN/application | Một request nhanh hơn hoặc body khác vì cache key | Kiểm soát dữ liệu, ghi cache headers, tránh phụ thuộc hit/miss |
| Connection reuse, DNS, TLS handshake | Request đầu chậm hơn request sau | Warm-up có kiểm soát; phân biệt thời gian tổng và TTFB |
| Background jobs, DB load | Latency biến động không do đầu vào | Dùng môi trường tương đối ổn định, lấy mẫu đối chứng xen kẽ |
| WAF/rate limit | Một nhóm request bị chặn hoặc trì hoãn | Quan sát `429`, `403`, header/log liên quan; không tìm cách vượt bộ bảo vệ |
| Load balancer nhiều backend | Phản hồi khác nhau do phiên bản/config khác | Chốt build và instance khi có thể; lưu request ID |
| Redirect và SSO | Đang đo/so body trang login thay vì API | Theo dõi redirect có chủ đích và xác minh logged-in state |
| Serialization hoặc dữ liệu ngẫu nhiên | Response khác dù không có lỗi | So sánh trường ổn định hoặc schema, không so toàn bộ byte thô |

Không nên tắt mọi cơ chế bảo vệ để scan “mượt hơn”. Nếu cần điều chỉnh WAF, throttling hoặc xác thực trong **môi trường test được duyệt**, ghi rõ điều chỉnh đó vì nó ảnh hưởng tính đại diện cho production.

## 3. Cơ chế response-based: tìm sự khác biệt quan sát được

**Response-based detection** kiểm tra việc thay đầu vào có làm thay đổi hành vi phản hồi theo một mẫu liên quan đến rủi ro hay không.

Các lớp tín hiệu:

- **Status:** `200`, `302`, `400`, `401`, `403`, `404`, `500`; mã chỉ có ý nghĩa trong ngữ cảnh.
- **Body:** thông báo lỗi, trường dữ liệu, nội dung HTML/JSON, cấu trúc danh sách, giá trị phản ánh.
- **Headers:** `Location`, `Content-Type`, `Content-Security-Policy`, `Set-Cookie`, `Cache-Control`, thông tin debug, CORS.
- **Trình duyệt:** DOM cuối cùng, sự kiện JavaScript, điều hướng, mutation, phản hồi bất đồng bộ sau khi render.
- **Trạng thái ứng dụng:** đối tượng bị thay đổi, job được tạo, email giả lập được gửi — chỉ xác minh trên dữ liệu được phép.

### 3.1. Cùng một status có thể mang nghĩa khác nhau

Ví dụ API `GET /api/orders/order-a-001`:

| Tình huống | Kỳ vọng | Có thể quan sát | Diễn giải |
|---|---|---|---|
| User Alpha có quyền | Đọc được đơn Alpha | `200` + dữ liệu Alpha | Ca dương chứng minh endpoint hoạt động |
| Anonymous | Bị từ chối | `401` hoặc redirect login | Chứng minh yêu cầu xác thực, chưa kiểm tra tenant |
| User Beta yêu cầu đơn Alpha | Bị từ chối | `403` hoặc `404` | Phù hợp nếu không rò rỉ và không có side effect |
| User Beta yêu cầu đơn Alpha | Bị từ chối | `200` + dữ liệu Alpha | Có thể là BOLA nếu membership/chia sẻ không cho phép |
| User có token hết hạn | Bị từ chối xác thực | `401` cho mọi request | Không đủ để kết luận kiểm soát tenant đạt |

HTTP `404` đôi khi được dùng cố ý để không tiết lộ tài nguyên tồn tại. **Không bắt buộc mọi ca từ chối phải là `403`**; kiểm tra phải dựa vào chính sách, response và trạng thái dữ liệu.

### 3.2. “Input được phản chiếu” không tự chứng minh XSS

Giả sử ứng dụng trả tên hiển thị do người dùng gửi:

```html
<p id="nickname">&lt;example-marker&gt;</p>
```

Dấu `<example-marker>` xuất hiện dưới dạng **văn bản đã escape** khác với việc trình duyệt tạo một phần tử HTML hoạt động. Một scanner chỉ tìm chuỗi được phản ánh có thể tạo *candidate*, nhưng cần kiểm tra **ngữ cảnh đầu ra**:

1. Giá trị nằm trong text node, attribute, URL, JavaScript string hay HTML chưa escape?
2. Framework/template engine đã encode đúng ngữ cảnh chưa?
3. Trình duyệt có thực sự diễn giải dữ liệu thành code hoặc nội dung nguy hiểm không?
4. Có CSP và những lớp phòng vệ khác không? Chúng giúp giảm rủi ro nhưng không tự chứng minh output encoding đã đúng.

Thực hành an toàn có thể dùng **marker vô hại** để kiểm tra phản chiếu và DOM trước, không cần đưa đoạn script nguy hiểm vào ứng dụng production.

### 3.3. Thông báo lỗi là tín hiệu, không phải phán quyết

Một request chứa ký tự đặc biệt vào ô tìm kiếm làm API trả `500` và body có chữ “database error”. Điều này đáng điều tra, nhưng vẫn có thể do:

- Lỗi validation không được xử lý.
- ORM query builder lỗi với dữ liệu hợp lệ.
- Database unavailable hoặc connection pool cạn.
- WAF/proxy tạo thông báo tương tự.
- Điểm yếu injection thực sự.

Nếu code review hoặc SAST cho thấy raw SQL được ghép trực tiếp từ input, mức nghi ngờ tăng lên. Để xác nhận, cần **nguồn input → đường truyền → thao tác nhạy cảm** hoặc phép kiểm thử động an toàn, có đối chứng, trong staging có quyền. **Một HTTP 500 không tự đủ cho finding SQL injection mức độ cao.**

### 3.4. So sánh response đúng cách

Đối chiếu A/B phải tránh nhiễu do các trường thay đổi tự nhiên như `requestId`, timestamp hay nonce. Ví dụ hai JSON:

```json
{
  "status": "ok",
  "items": [{"id": "ord-a-001", "tenant": "alpha"}],
  "requestId": "req-001",
  "time": "2026-12-07T08:00:00Z"
}
```

```json
{
  "status": "ok",
  "items": [{"id": "ord-a-001", "tenant": "alpha"}],
  "requestId": "req-002",
  "time": "2026-12-07T08:00:01Z"
}
```

Dù nội dung raw khác, trường nghiệp vụ cần kiểm tra là `items`/`tenant`. Một test harness có thể bỏ qua `requestId` và `time` khi so sánh dữ liệu **nhưng không được vô tình loại các trường có ý nghĩa bảo mật**, như `tenant`, `ownerId`, `isAdmin` hoặc `permissions`.

Ghi **mẫu chuẩn hóa và trường bị bỏ qua** vào bằng chứng để người khác tái hiện được vì sao hai response được coi tương đương.

## 4. Thiết kế response-based test có ca dương và ca âm

Giả sử ứng dụng demo có:

```text
GET /api/search?q=report
GET /api/orders/{id}
POST /api/profile
```

Một ma trận đơn giản:

| Test case | Đầu vào / danh tính | Expected | Phép quan sát |
|---|---|---|---|
| RESP-01 | Query hợp lệ | Kết quả tìm kiếm đúng | Status, danh sách và trường ổn định |
| RESP-02 | Chuỗi đặc biệt hợp lệ theo policy | Không làm lộ chi tiết hệ thống hoặc lỗi không kiểm soát | Status/body, error handling |
| RESP-03 | Alpha đọc đơn Alpha | Cho phép | Response chứa đúng đối tượng |
| RESP-04 | Beta đọc đơn Alpha không được chia sẻ | Từ chối, không lộ dữ liệu | Response và side effect |
| RESP-05 | Update profile bằng dữ liệu giả | Chỉ thay field được phép | Đọc lại profile, quyền và trường nhạy cảm |
| RESP-06 | Token hết hạn | Không được coi là test authorization đã đạt | Dấu hiệu logged-out và kết quả `NOT_RUN` khi cần |

Ví dụ kiểm tra phản hồi từ môi trường test bằng `curl`, không in thông tin xác thực vào log:

```bash
# Chạy trên hostname staging do nhóm kiểm thử kiểm soát.
curl --silent --show-error \
  --output /dev/null \
  --write-out "status=%{http_code} total=%{time_total}\n" \
  "https://staging.example.test/api/public/info"
```

Lệnh này chỉ đo **mã HTTP và thời gian tổng**, chưa phân tích body, chưa có quyền đăng nhập và chưa xác minh lỗ hổng. Tránh dùng chế độ verbose khi request chứa bearer token/cookie; dùng công cụ test có chức năng **redact** để giữ bằng chứng an toàn.

## 5. Cơ chế time-based: suy luận qua chênh lệch thời gian

Một số ứng dụng không trả dữ liệu/lỗi khác biệt dù input đã ảnh hưởng logic xử lý. Khi đó, **thời gian đáp ứng** có thể trở thành kênh phụ để suy luận. Trong lĩnh vực bảo mật, thuật ngữ *time-based blind injection* nói tới tình huống hành vi không thể quan sát rõ qua body/status nhưng có thể ảnh hưởng **thời gian xử lý**.

Tuy nhiên, thời gian là tín hiệu **nhiễu cao**: từ mạng, hệ điều hành, database, thread pool, GC, cold start đến WAF. Vì vậy, không dùng “request chậm” như một kết luận độc lập.

### 5.1. Cần xác định đo thời gian nào

| Thước đo | Ý nghĩa | Lưu ý |
|---|---|---|
| **End-to-end latency** | Từ lúc client gửi request đến khi nhận xong response | Bao gồm network và tải body |
| **Time to first byte (TTFB)** | Thời gian tới byte phản hồi đầu tiên | Gần với thời gian xử lý trước response, nhưng vẫn gồm network/proxy |
| **Server processing time** | Chỉ thời gian xử lý theo instrumentation phía server | Thường cần quyền xem telemetry, không phải DAST thuần túy |
| **Callback delay** | Thời gian từ request gốc tới sự kiện OOB | Là phép đo **bất đồng bộ**, không được nhầm với response latency |
| **Timeout rate** | Tỷ lệ không phản hồi trước giới hạn | Có thể do block, lỗi mạng, bão tải, không chỉ do injection |

Khi so sánh, phải dùng **cùng định nghĩa thời gian** và ghi rõ client/runner được đặt ở đâu.

### 5.2. Phép thử đối chứng A/B

Một thiết kế có cơ sở:

1. **A (control):** request hợp lệ hoặc biến thể không kích hoạt hành vi nghi ngờ.
2. **B (candidate):** request thử nghiệm đã được phê duyệt, chỉ thay **một biến quan trọng** so với A.
3. Xác minh cả hai có cùng session, HTTP method, route, backend/config và dữ liệu cần thiết.
4. Gửi xen kẽ **A–B–B–A** hoặc thứ tự đã xáo trộn để giảm thiên lệch do server nóng dần hoặc tải thay đổi theo thời gian.
5. Lấy đủ mẫu với giới hạn số request và tốc độ phù hợp.
6. So sánh phân bố/median và độ phân tán, không chỉ một phép đo.
7. Khi nghi ngờ, lặp lại trong cửa sổ test khác hoặc đối chiếu log/trace server nếu được phép.

**Không có một con số độ trễ chênh lệch cố định áp dụng cho mọi ứng dụng.** Một hệ thống có baseline 40 ms khác với hệ thống có baseline 3 giây và tải thất thường.

### 5.3. Ví dụ thời gian có tín hiệu rõ

Giả sử môi trường test có endpoint chủ động mô phỏng tác vụ chậm và đã được cấp quyền kiểm tra (không phải ứng dụng thực có lỗ hổng):

| Lần lấy mẫu | Control A (ms) | Candidate B (ms) |
|---:|---:|---:|
| 1 | 182 | 2180 |
| 2 | 205 | 2240 |
| 3 | 194 | 2210 |
| 4 | 199 | 2195 |
| 5 | 188 | 2260 |
| 6 | 203 | 2230 |

Trong dữ liệu **giả lập**, median của A khoảng 196,5 ms, B khoảng 2220 ms; chênh lệch khoảng 2023,5 ms. Chênh lệch lớn, lặp lại ổn định và đồng biến với điều kiện thử **là tín hiệu đáng tin hơn** một request 2200 ms lẻ.

Nhưng tín hiệu đó **chưa tự chứng minh một lỗ hổng**. Có thể B kích hoạt tính năng xử lý tốn tài nguyên hợp lệ. Để kết luận blind injection, cần thêm bằng chứng rằng **input không tin cậy điều khiển một thao tác nhạy cảm ngoài ý định** và ngữ cảnh bảo vệ chưa phù hợp.

### 5.4. Trường hợp chênh lệch không đáng tin

Giả sử:

```text
Control A (ms):   100, 130, 980, 180, 120, 110, 1600, 140
Candidate B (ms):150, 120, 1020, 190, 135, 105, 1550, 165
```

Có vài request rất chậm ở **cả hai nhóm**. Dễ nhận thấy outlier, nhưng **không có bằng chứng B tạo ra chênh lệch ổn định**. Nếu scanner chỉ lấy một request B trùng đúng lúc database chậm, nó có thể tạo false positive.

Đối với CI, có thể dùng **median**, khoảng phân tán, xác suất vượt ngưỡng hoặc test thống kê phù hợp với tổ chức; với hệ thống nhiều nhiễu, đánh dấu `INCONCLUSIVE` nếu dữ liệu không đủ. Tránh “tối ưu ngưỡng” để ép kết quả luôn PASS mà không kiểm soát điều kiện thí nghiệm.

### 5.5. Nguồn nhiễu đặc biệt trong ứng dụng web

- **JIT/GC, cold start, serverless initialization:** request đầu hoặc sau thời gian rảnh chậm bất thường.
- **Database plan/cache:** tham số khác làm query plan, số row hoặc buffer cache khác nhau; có thể là hành vi hợp lệ.
- **Rate limiting/WAF:** ứng dụng chủ động trì hoãn nhiều request.
- **Load balancer/replica:** các request tới instance khác nhau.
- **Network congestion/TLS reconnect:** độ trễ không liên quan sink.
- **Asynchronous operation:** server trả `202 Accepted` nhanh, công việc chạy sau; response time không phản ánh thời gian xử lý toàn bộ.
- **Retries:** SDK, proxy hoặc gateway tự động gửi lại, tăng latency ngoài ý định.
- **Locking/queue:** request chậm do cạnh tranh tài nguyên từ job khác.

Để giảm nguy cơ ảnh hưởng hệ thống, **không tăng hàng loạt request gây trễ kéo dài hoặc bão hòa worker**. Time-based probes nên có giới hạn thời gian, tần suất và điều kiện dừng rõ ràng, nhất là khi dùng active scanner.

### 5.6. Bằng chứng đủ mức nào?

| Quan sát | Phân loại thận trọng |
|---|---|
| Một request thử chậm hơn baseline | Tín hiệu yếu, cần lặp lại |
| Nhiều cặp A/B cho chênh lệch ổn định | Có cơ sở nghi ngờ hành vi theo điều kiện |
| Chênh lệch trùng với thay đổi load/WAF | Có biến nhiễu, chưa thể khẳng định |
| Trace/log ở staging xác nhận input điều khiển thao tác nhạy cảm | Bằng chứng mạnh hơn khi kết hợp timing |
| Chỉ có timeout, không rõ request đã xử lý hay bị proxy chặn | `INCONCLUSIVE` |

**Điều kiện đúng của phát hiện phải được xác minh bằng cơ chế chương trình hoặc hành vi được kiểm soát**, không chỉ bằng độ trễ.

## 6. Out-of-band/OAST: quan sát một kênh ngoài phản hồi gốc

**OAST (Out-of-Band Application Security Testing)** sử dụng một kênh quan sát độc lập — thường là DNS hoặc HTTP(S) callback — để phát hiện ứng dụng phát sinh tương tác mạng sau khi xử lý đầu vào. Nó đặc biệt hữu ích khi request gốc trả body bình thường nhưng ứng dụng **thực hiện tác vụ phía server không thể nhìn thấy trực tiếp**.

Các nhóm điểm yếu có thể liên quan, tùy hành vi ứng dụng và mô hình test:

- **Blind SSRF:** ứng dụng được yêu cầu tải URL và tự tạo kết nối từ phía server.
- **Blind XXE:** một parser/XML workflow có thể tạo truy vấn ngoài băng nếu xử lý tài nguyên ngoài theo cách không an toàn.
- **Một số trường hợp injection/logic:** đầu vào có thể dẫn tới thao tác mạng không được dự định, dù response không phản chiếu.
- **Webhook/callback nghiệp vụ:** đây là hành vi hoàn toàn hợp lệ nếu API được thiết kế để gửi request; phải phân biệt callback theo chức năng với callback chứng minh vi phạm.

Không nên suy rằng **cứ có OOB callback là đã có lỗ hổng**. Điều cần xác minh là callback có do input kiểm soát được kích hoạt trái chính sách, ở môi trường nào và mang tác động gì.

### 6.1. Mô hình OOB

```mermaid
sequenceDiagram
    participant T as Tester / ZAP
    participant A as App staging
    participant D as DNS resolver
    participant O as OAST listener
    T->>A: Request test chứa URL định danh riêng
    A-->>T: HTTP 200/202/response bình thường
    opt App xử lý URL phía server
        A->>D: Tra cứu tên miền test
        D-->>O: DNS observation nếu hạ tầng quan sát hỗ trợ
        A->>O: HTTP(S) callback nếu có kết nối
        O-->>T: Ghi event theo mã tương quan
    end
    T->>T: Đối chiếu token, timestamp, nguồn, loại callback
```

Sơ đồ mang tính khái niệm. Tùy hạ tầng OAST, bản ghi DNS có thể phản ánh **recursive resolver**, không phải IP máy chủ ứng dụng; callback HTTP có thể đi qua proxy hoặc egress gateway. Hệ thống có thể chỉ phát sinh DNS mà không thực hiện HTTP, hoặc thực hiện HTTP sau một khoảng thời gian vì job bất đồng bộ.

### 6.2. Correlation ID là thành phần bắt buộc

Nếu chạy 20 phép thử OOB với cùng một hostname, sẽ khó biết callback nào thuộc request nào. Dùng **mã thử nghiệm riêng** cho từng ca:

```text
runId: ci-427
testCase: OOB-SSR-03
nonce: 7f9c2
callbackHost: 7f9c2.ci-427.oast.example.test
createdAt: time of request
observationWindow: 60 seconds (minh họa)
```

`oast.example.test` là miền **minh họa**; không thể nhận callback nếu không sở hữu/vận hành DNS và listener tương ứng. Trong hệ thống thật:

1. Dịch vụ OAST phải dùng endpoint/miền thuộc quyền kiểm soát của tổ chức hoặc provider được phê duyệt.
2. Token/nonce phải đủ riêng biệt để không trùng giữa run và testcase.
3. Không đưa access token, PII hoặc nội dung tài liệu bí mật vào hostname/path/query OOB.
4. Nhật ký phải ghi thời điểm, loại tương tác (DNS/HTTP), token và metadata tối thiểu đã được xử lý an toàn.
5. Giới hạn thời gian lắng nghe; sau khi hết cửa sổ quan sát, callback đến muộn cần được xử lý riêng chứ không ghép nhầm sang run khác.

### 6.3. DNS callback không bằng HTTP fetch

Một sự kiện DNS cho `7f9c2.ci-427.oast.example.test` chứng minh có một bên trong đường xử lý đã tạo **hoạt động phân giải tên** liên quan tới hostname, với độ tin cậy phụ thuộc độ chính xác của correlation. Nó **không chứng minh**:

- Ứng dụng đã tải đầy đủ URL qua HTTP.
- Tài nguyên ngoài được đọc hoặc phản hồi đã được xử lý.
- Server đã truy cập mạng nội bộ.
- Có khả năng đọc file, thực thi lệnh hoặc lấy dữ liệu bí mật.
- IP gửi DNS là IP máy chủ ứng dụng (có thể là resolver trung gian).

HTTP callback với nonce phù hợp là bằng chứng mạnh hơn rằng có một client thực hiện request ra listener; nhưng vẫn phải phân biệt **server app**, gateway, link preview, crawler, antivirus, telemetry, scanner hay dịch vụ khác tạo request đó.

### 6.4. Callback ngoài băng có thể là hành vi hợp lệ

Ví dụ API `POST /integrations/webhooks/test` được thiết kế chủ động gửi request tới URL do admin cấu hình. Một callback tới listener test **có thể chỉ chứng minh tính năng webhook hoạt động đúng**. Để kết luận SSRF hoặc vi phạm policy, cần so sánh với **danh sách địa chỉ được phép, quyền người gọi và ranh giới mạng/tài nguyên mà chức năng không nên truy cập**.

Với API tải hình ảnh từ URL, cần biết chính sách nguồn URL, allowed schemes/hosts, địa chỉ private/link-local/loopback, redirect và kiểm tra DNS sau khi phân giải. OAST chỉ là một mảnh bằng chứng, không thay thế đánh giá toàn bộ chính sách SSRF.

## 7. Thực hành minh họa OOB bằng chức năng kiểm thử được phép

Giả sử một ứng dụng staging có chức năng lấy thông tin preview của URL:

```text
POST /api/previews
Content-Type: application/json
{ "url": "https://oast.example.test/preview/unique-test-id" }
```

Đây là API demo do tổ chức kiểm soát, có fixture riêng và không trỏ đến hệ thống bên thứ ba. Mục tiêu của phép thử là **xác nhận hành vi kết nối của server tới listener** và đánh giá điều đó có phù hợp chính sách hay không.

### 7.1. Quy trình

1. Cấp một test identity được phép sử dụng API preview.
2. Đặt listener DNS/HTTP(S) đã được phê duyệt, log tối thiểu và nonce riêng.
3. Gửi request chứa URL test; ghi mã `testCase` và `nonce`.
4. Ghi status/body của response gốc; không xem `200` hoặc `202` là chứng minh callback đã xảy ra.
5. Quan sát OAST trong cửa sổ thời gian quy định và đối chiếu token, timestamp, loại sự kiện.
6. Kiểm tra tính hợp lệ theo policy: API preview có được phép fetch URL ngoài? Có kiểm soát nơi đến và network egress không?
7. Nếu nghi ngờ vi phạm, xem log server/test fixture hoặc SAST trace để tìm source→sink.
8. Dọn dữ liệu test, xóa token tạm, đánh giá các callback đến muộn.

### 7.2. Ví dụ request an toàn trên staging

```bash
# TEST_API_TOKEN do CI secret manager cấp; không echo token hoặc bật shell trace.
curl --silent --show-error \
  --request POST \
  --header "Content-Type: application/json" \
  --header "Authorization: Bearer $TEST_API_TOKEN" \
  --data '{"url":"https://7f9c2.ci-427.oast.example.test/preview"}' \
  "https://staging.example.test/api/previews"
```

Đây là **mẫu request minh họa**, không hoạt động nếu miền và API test chưa được triển khai. Nó không truy cập địa chỉ nội bộ hay thực hiện bước khai thác. Nếu listener báo callback, cần xem callback đến từ đâu, loại nào và có trái chính sách hệ thống hay không.

**Không đưa URL mang token nhạy cảm, nội dung file hoặc dữ liệu khách hàng vào phép thử OOB.** Tất cả tín hiệu nên được mã hóa bằng nonce không nhạy cảm, không bằng dữ liệu cần bảo vệ.

### 7.3. Mẫu bằng chứng OOB

```yaml
testCase: OOB-SSR-03
environment: staging
buildId: preview-api-build-427
identityAlias: qa-preview-user
request:
  method: POST
  path: /api/previews
  inputRef: "https://7f9c2.ci-427.oast.example.test/preview"
  responseStatus: 202
observation:
  correlationId: "ci-427:OOB-SSR-03:7f9c2"
  windowSeconds: 60
  dnsObserved: true
  httpObserved: true
  callbackOrigin: "egress proxy; not proven to be app process"
analysis:
  policyAllowsExternalPreview: true
  securityConclusion: "OAST functionality observed; SSRF not established"
  nextStep: "review URL allowlist and egress policy"
```

Đây là **dữ liệu giả, không phải lần quét đã thực hiện**. Một báo cáo thật cần giữ request/response đã redact, bằng chứng nguồn và kết quả kiểm tra policy. Trong ví dụ, có callback nhưng **không đủ cơ sở khẳng định một lỗ hổng SSRF** vì chức năng preview được thiết kế để kết nối URL ngoài.

## 8. Blind vulnerabilities: vì sao không có phản hồi rõ vẫn cần kiểm tra?

Một số lỗi không làm lộ dữ liệu ra HTTP response:

- **Blind SQL injection:** ứng dụng nhận đầu vào ảnh hưởng câu truy vấn, nhưng không phản chiếu dữ liệu/lỗi từ database.
- **Blind SSRF:** backend tạo outbound request nhưng API chỉ trả “đã lên lịch” hoặc “hoàn thành”.
- **Blind XXE:** parser tải tài nguyên ngoài mà body gốc không chứa nội dung tài nguyên đó.
- **Async processing:** tác động xảy ra trong queue/worker sau khi request HTTP đã kết thúc.

DAST tìm chúng qua **kênh phụ**. Tuy nhiên, “blind” không nghĩa là không thể kiểm chứng: nếu tổ chức sở hữu code, log và database test, có thể kết hợp **SAST, unit/integration test và telemetry** để xác minh nguyên nhân mà không phải dựa hoàn toàn vào tín hiệu ngoài.

### 8.1. SAST giúp định vị điểm yếu ẩn

Ví dụ Java minh họa luồng rủi ro SSRF ở mức ý tưởng:

```java
@RestController
class PreviewController {
    private final PreviewService service;

    PreviewController(PreviewService service) {
        this.service = service;
    }

    @PostMapping("/api/previews")
    ResponseEntity<Void> create(@RequestBody PreviewRequest request) {
        service.queuePreview(request.url());
        return ResponseEntity.accepted().build();
    }
}
```

Nếu `queuePreview` giao URL tới background worker, chỉ scan controller có thể không thấy outbound HTTP sink. SAST cần theo dõi:

```text
@RequestBody.url
    → PreviewService.queuePreview
    → message queue / job record
    → worker receives URL
    → HTTP client attempts outbound request
```

Semgrep có thể phát hiện các pattern như HTTP client dùng URL từ request hoặc các API wrapper nguy hiểm, tùy rule. CodeQL có thể hỗ trợ phân tích luồng liên hàm tùy ngôn ngữ, database, query và framework model. **Không công cụ nào mặc định nối chính xác mọi đường bất đồng bộ qua queue/callback giữa các dịch vụ**; cần bổ sung mô hình/kiểm thử tương ứng.

### 8.2. So sánh ba cơ chế cho cùng một API

| Tình huống | Response-based | Time-based | OOB |
|---|---|---|---|
| API preview trả nội dung trang ngoài | Có thể kiểm tra response hoặc lỗi fetch | Độ trễ phụ thuộc fetch nhưng nhiễu | Có thể nhìn outbound callback |
| API preview chỉ trả `202` và chạy job | Hầu như không thấy tác động ngay | Response time không đại diện xử lý | Quan sát callback sau đó nếu có |
| SQL query ghép input nhưng API che lỗi | Có thể không thấy lỗi | Có thể có timing signal trong điều kiện thử phù hợp | Chỉ nếu luồng tạo outbound interaction, không mặc định |
| BOLA trả dữ liệu tenant khác | Phản hồi trực tiếp là bằng chứng chính | Timing không phải bằng chứng cốt lõi | Thường không cần OOB |
| XSS có input phản chiếu trong HTML | Cần kiểm tra DOM/context | Ít phù hợp | Một số bài kiểm thử trình duyệt có kênh callback, nhưng phải kiểm tra nơi phát sinh và rủi ro |

Chọn cơ chế **theo câu hỏi kiểm thử**, không chạy mọi kiểu probe cho tất cả endpoint.

## 9. Callback bất đồng bộ và cửa sổ quan sát

Trong kiến trúc queue/worker, một HTTP request có thể trả `202 Accepted` ngay rồi task chạy sau vài giây hoặc vài phút. Nếu scanner chỉ lắng nghe 1 giây, nó có thể báo **false negative/coverage gap** dù server tạo callback sau đó.

### 9.1. Đặc điểm cần quản lý

- **Correlation:** nonce duy nhất; gắn với đúng request và test case.
- **Observation window:** thời gian theo lịch xử lý dự kiến, có giới hạn và chính sách timeout.
- **Retries/deduplication:** một job có thể gọi listener nhiều lần; nhiều callback cùng nonce **không nhất thiết** là nhiều lỗ hổng.
- **Dead-letter queue:** request không tạo callback vì job thất bại hoặc bị dồn hàng; cần phân biệt với kiểm soát bảo mật ngăn outbound.
- **Late events:** callback tới sau khi CI đã kết thúc, không được gán nhầm cho phép thử kế tiếp.
- **Time synchronization:** runner, app và listener có lệch đồng hồ; ghi thời gian theo UTC và dùng nonce làm khóa chính.
- **Cleanup:** xóa callback records/fixture đúng vòng đời, không để dữ liệu nhạy cảm trong dịch vụ OAST.

### 9.2. Những kết luận có và không có

| Quan sát | Điều hợp lý có thể kết luận |
|---|---|
| Response `202`, không thấy callback trong 10 giây | Chưa thấy callback ở cửa sổ 10 giây; **chưa chứng minh** không outbound |
| DNS callback đúng nonce trong cửa sổ | Có tín hiệu phân giải tên tương quan; cần kiểm tra nguồn/ý nghĩa |
| HTTP callback đúng nonce từ egress proxy | Có request ra listener qua egress; cần kiểm tra đường gọi và policy |
| Ba HTTP callback cùng nonce | Có thể do retry; xem event timestamps/headers, không tự đếm thành ba lỗ hổng |
| Callback xuất hiện sau khi test bị đóng | Giữ bằng chứng đến muộn; cập nhật trạng thái theo quy trình, không ghép sai run |

## 10. Xử lý false positive theo từng cơ chế

### 10.1. Response-based false positive

**Tình huống:** scanner gửi đầu vào khác thường, server trả `500`; alert gắn nhãn “SQL injection”.

**Các bước kiểm tra:**

1. Request có đến đúng controller và phiên đăng nhập không?
2. Baseline có bị lỗi tương tự khi không thay input không?
3. Body có chi tiết về lỗi truy vấn thực hay chỉ generic error?
4. Có evidence trong code/log test chứng minh input đi vào SQL chưa được tham số hóa không?
5. Có thay đổi khi thay các kiểu input khác, hay chỉ format invalid làm validation crash?
6. Có thể tạo regression test cho cách xử lý input an toàn mà không chạy payload nguy hiểm không?

**Phân loại:** nếu chỉ xác minh lỗi validation, đây có thể là một **bug xử lý lỗi** nhưng không phải SQL injection theo cáo buộc. Đừng đánh false positive rồi bỏ qua lỗi 500 nếu vẫn có vấn đề về độ ổn định/phơi lộ thông tin.

### 10.2. Time-based false positive

**Tình huống:** một request chậm 4 giây, những request khác bình thường.

**Kiểm tra:** client/proxy timeout, cold start, connection reuse, DB load, retries, rate limit; đo xen kẽ nhiều cặp control/candidate; ghi median/phân bố, không suy từ cực trị. Nếu signal không ổn định hoặc điều kiện test không tái tạo được, đánh `INCONCLUSIVE` thay vì ép `CONFIRMED`.

### 10.3. OOB false positive

**Tình huống:** OAST thấy DNS lookup sau khi URL xuất hiện trong request.

**Cần phân biệt:**

- App server thực sự xử lý URL hay proxy/WAF/link preview đã kiểm tra URL?
- Nonce có chỉ thuộc phép thử hiện tại không?
- DNS có đến từ resolver dùng chung không?
- HTTP callback có được tạo do chức năng hợp lệ của ứng dụng không?
- Listener có ghi nhầm test từ lần trước/khác môi trường không?
- Có cơ chế chặn outbound sau DNS hoặc chỉ cho phép HTTP tới host allowlist không?

**Không kết luận data exfiltration hay server-side code execution chỉ từ DNS lookup.** Để xác minh rủi ro, phải xem giới hạn quyền/nơi đến, cách URL được dùng, phương thức thực thi, và tác động trong môi trường được phép.

### 10.4. Ma trận triage nhanh

| Tín hiệu | Nguyên nhân thay thế đáng xét | Xác minh bổ sung |
|---|---|---|
| `200` nhưng body chứa marker | Phản chiếu/encoding hợp lệ | Kiểm tra context, DOM, chính sách đầu ra |
| `500` khi input bất thường | Parse/validation/backend outage | So baseline, error trace/log, SAST code path |
| Response có dữ liệu tenant khác | Test identity có membership/được chia sẻ hợp lệ | Xác minh policy, token, owner/tenant của fixture |
| Request chậm hơn 2 giây | GC, DB contention, WAF, retry | A/B xen kẽ, telemetry và mẫu đủ |
| DNS callback đúng nonce | DNS prefetch, link scanner, resolver chung | Correlate request, nguồn, luồng xử lý |
| HTTP callback đúng nonce | Tính năng webhook/preview hợp lệ | Xác minh threat model, egress và authorization |
| Không có OOB | Egress bị chặn, không chạy job, window quá ngắn | Test listener/egress và queue, không tự kết luận an toàn |
| ZAP không thấy endpoint | Crawler/auth/route coverage thiếu | Bổ sung context, OpenAPI hoặc test API riêng |

## 11. OWASP ZAP: chọn passive, active và OAST cho đúng

**OWASP ZAP** là công cụ DAST phổ biến dùng proxy, spider, passive scanner, active scanner và các thành phần mở rộng tùy phiên bản/add-on. Phải phân biệt các chế độ vì chúng tạo loại bằng chứng khác nhau:

| Chế độ / khả năng | Cách hoạt động | Phù hợp với |
|---|---|---|
| **Proxy/manual exploration** | Quan sát và ghi request/response do người kiểm thử hoặc trình duyệt tạo | Hiểu luồng đăng nhập, trạng thái, endpoint |
| **Spider / AJAX spider** | Tìm đường trong ứng dụng theo khả năng crawler | Mở rộng coverage, cần auth/context phù hợp |
| **Passive scan** | Kiểm tra thông tin đã quan sát mà không chủ động thêm request tấn công từ rule passive | Header, cookie, thông tin rò rỉ, cấu hình phản hồi |
| **Active scan** | Gửi biến thể đầu vào theo policy vào endpoint đã tìm được | Một số injection/misconfiguration, có thể gây side effect |
| **API import** | Nạp OpenAPI/GraphQL hoặc định nghĩa API được hỗ trợ | Đường API không crawler thấy qua UI |
| **OAST add-on/integration** | Quan sát callback theo cấu hình provider và scan rule phù hợp | Các phát hiện blind OOB khi hạ tầng được bật |
| **Script / authenticated tests** | Giữ phiên và thực hiện hành động theo use case | Luồng login, role, tenant và nghiệp vụ |

Tên tính năng, add-on và khả năng hỗ trợ từng loại OAST **phụ thuộc phiên bản ZAP và cấu hình**. Không được khẳng định cài ZAP là mặc định phát hiện mọi blind SSRF/XXE hoặc tự có listener OAST hoạt động.

### 11.1. Vì sao baseline scan 0 alert chưa đủ?

ZAP baseline phổ biến nhấn mạnh kiểm tra **thụ động** trên đường crawler quan sát được. Nó không có nghĩa đã thực hiện đầy đủ:

- Time-based inference trên endpoint có xác thực.
- OAST với callback listener/scan rule.
- Phân quyền theo owner/tenant (BOLA/IDOR) bằng nhiều user.
- Business workflows nhiều bước hoặc asynchronous jobs.
- Những đường API không crawl/import vào được.

Vì vậy, **“ZAP baseline: 0 alerts” là một kết quả có scope rõ ràng**, không phải giấy chứng nhận ứng dụng không có lỗ hổng.

### 11.2. Xác nhận trạng thái đăng nhập trước active scan

Một context có endpoint đúng nhưng session hết hạn sẽ khiến mọi request trở thành `401` hoặc redirect tới login. Scanner có thể báo ít alert, nhưng đó là **thiếu bao phủ**, không phải bảo mật tốt.

Trước scan:

1. Kiểm tra authenticated URL và token/cookie.
2. Đặt logged-in/logged-out indicators phù hợp.
3. Tách user viewer/admin và tenant A/B nếu test authorization.
4. Loại trừ đường destructive hoặc tích hợp production ngoài phạm vi.
5. Chọn tốc độ, retry/timeout và policy phù hợp với hệ thống test.
6. Ghi danh sách URL/method thực sự đã kiểm thử, các route skipped và error.
7. Chạy một positive test chứng minh scanner vào đúng API; tránh scan toàn bộ dưới anonymous rồi báo PASS.

### 11.3. Chọn thời gian đợi với phép thử bất đồng bộ

Nếu cần OAST hoặc tác vụ xử lý sau response, pipeline phải đợi trong **cửa sổ có giới hạn** và kiểm tra trạng thái listener. Không nên dùng sleep không giới hạn trong CI; cũng không nên đặt 0 giây rồi tự đánh failed detection. Tách:

- Test execution completed.
- Callback observation window completed.
- Correlation evidence reviewed.
- Security finding confirmed or inconclusive.

## 12. Kết hợp SAST với ba cơ chế DAST để xác minh nguyên nhân

SAST như **Semgrep** hoặc **CodeQL** giúp truy ra code tạo tín hiệu DAST; DAST kiểm tra liệu codepath đó có thể quan sát được trong bản triển khai thực tế.

| Phát hiện động | Câu hỏi SAST cần giúp trả lời | Rủi ro khi suy luận sai |
|---|---|---|
| Response chứa lỗi database | Có raw SQL từ request? Dùng bind parameter đúng không? | `500` có thể do bug khác |
| Response lộ dữ liệu tenant | Controller/service/repository kiểm tra owner/tenant ở đâu? | `authenticated()` không phải object authorization |
| Timing thay đổi theo input | Thao tác nào phụ thuộc input? Có locking, query cost hay đoạn code theo nhánh? | Latency có thể do load/mạng |
| DNS/HTTP callback từ preview | Input URL đi tới HTTP client/queue/worker nào? Có allowlist, redirect và egress control? | Callback có thể là tính năng hợp lệ |
| Không có OOB trong scanner | Code có sink outbound nhưng egress chặn hoặc worker chưa chạy không? | Không callback không chứng minh code an toàn |
| ZAP không quét được API admin | Route có được bảo vệ đúng, auth context có khả dụng không? | Thiếu scan coverage bị nhầm thành pass |

### 12.1. Ví dụ xác minh SSRF không phụ thuộc exploit

Giả sử code Java:

```java
record PreviewRequest(String url) {}

@PostMapping("/api/previews")
ResponseEntity<Void> create(@RequestBody PreviewRequest request) {
    previewService.schedule(request.url());
    return ResponseEntity.accepted().build();
}
```

Đây chỉ là **entry point**, chưa cho thấy có SSRF. Cần truy tiếp:

- `PreviewService.schedule` chỉ lưu URL hay tạo kết nối?
- Background worker nào thực thi? Có retry/redirect?
- Chính sách cho phép domain/scheme nào và cách kiểm tra DNS/IP?
- Có chặn loopback, link-local, mạng nội bộ và endpoint metadata theo thiết kế?
- Quyền người gọi có cho phép tạo preview cho URL bất kỳ?
- OAST callback từ ứng dụng có phải **hành vi nằm trong chính sách** hay vượt ranh giới?

Nếu đã có nguồn→sink và policy không đủ, mới có cơ sở lập finding có ý nghĩa. Sửa tại điểm kiểm soát **đúng kiến trúc**: URL allowlist khi thích hợp, kiểm tra scheme/host/IP sau DNS resolution và khi redirect, bảo vệ quyền, egress firewall/proxy. Không tin chỉ một regex URL hoặc DNS lookup ban đầu vì có thể xảy ra redirect hoặc đổi kết quả DNS.

### 12.2. Bổ sung test hồi quy phía mã

Một phương án giảm phụ thuộc timing/OAST là **unit/integration test với mock HTTP client**:

- Tạo input hợp lệ và không hợp lệ theo policy.
- Kiểm tra client **không được gọi** khi URL ngoài allowlist hoặc không đủ quyền.
- Kiểm tra redirect hoặc resolved destination theo cơ chế thật đã cấu hình.
- Test HTTP client có thể nhận URL OAST giả và ghi nhận bằng spy/mock, không cần gửi mạng.
- Sau đó chạy một số phép thử staging với listener OOB để xác minh wiring và outbound policy end-to-end.

Một bài test đơn vị không chứng minh mạng production đã được cấu hình đúng; một callback thực tế cũng không chứng minh mọi input được kiểm soát. **Hai lớp bổ sung nhau.**

## 13. Đưa phép kiểm response, timing và OAST vào CI/CD

DAST có thể ảnh hưởng trạng thái hệ thống, vì vậy pipeline phải giới hạn môi trường, quyền, tài nguyên và thời lượng.

```mermaid
flowchart TD
    A["Build + SAST\nSemgrep / CodeQL"] --> B["Deploy preview/staging cô lập"]
    B --> C["Seed dữ liệu giả,\ntài khoản/tenant test"]
    C --> D["Smoke test\nđúng auth, endpoints, build"]
    D --> E["Response-based tests\npositive + negative"]
    D --> F["Timing tests\nA/B trong ngân sách"]
    D --> G["OAST tests\nnonce + listener được phép"]
    E --> H["Triage findings\nvà coverage"]
    F --> H
    G --> H
    H --> I["Quality gate\nverified / inconclusive / not run"]
    I --> J["Cleanup token, fixture,\nlistener records"]
```

### 13.1. Chính sách chạy theo mức rủi ro

| Công việc | Khi nào nên chạy | Kiểm soát cần có |
|---|---|---|
| Passive ZAP / response checks | Mỗi PR hoặc preview environment khi khả thi | Scan scope, auth, artifact đã redact |
| Active scan nhẹ trên API sandbox | PR/release tùy ngân sách và quyền | Rate limit, đường không phá hủy dữ liệu, tài khoản riêng |
| Time-based tests | Job định kỳ hoặc pipeline có ngân sách ổn định | Sample budget, ngưỡng nhiễu, điều kiện dừng |
| OAST tests | Môi trường có listener/egress hợp lệ, scan rule phù hợp | Unique nonce, observation window, callback policy |
| Workflow nhiều vai trò/tenant | Pull request quan trọng hoặc kiểm thử hồi quy | Fixture có owner/tenant, positive/negative cases |
| SAST kết hợp DAST | Tất cả những nơi có thể liên kết finding với code | Commit/build mapping, triage và trace |

Không nên chạy active DAST nhiều lần một cách vô hạn để “cố tìm lỗ hổng”, nhất là khi server có giới hạn tài nguyên hoặc side effect. Thiết kế job với **điểm dừng và trách nhiệm cleanup**.

### 13.2. Tách bốn trạng thái ra quyết định

| Trạng thái | Ý nghĩa | Có được đánh PASS? |
|---|---|---|
| `PASS` | Ca chạy đúng điều kiện, không vi phạm kỳ vọng theo bằng chứng đã định nghĩa | Có, cho đúng ca/scope |
| `FAIL_CONFIRMED` | Vi phạm được xác minh theo policy và mẫu đối chứng | Không, yêu cầu sửa/ngoại lệ đã phê duyệt |
| `INCONCLUSIVE` | Tín hiệu nhiễu, thiếu mẫu, listener lỗi hoặc chưa rõ nguyên nhân | Không; cần làm rõ |
| `NOT_RUN` | Scanner không vào route, thiếu auth, job skip hoặc ngoài phạm vi | Không; phải ghi coverage gap |

**Quality gate không thể coi `INCONCLUSIVE` hoặc `NOT_RUN` là PASS.** Một hệ thống có zero findings nhưng thiếu listener OAST hoặc token hết hạn không được báo “đã kiểm thử toàn bộ”.

### 13.3. Kiểm tra chính listener trước khi dùng OOB result

Nếu listener hỏng, tất cả các ca OOB sẽ “không có callback”. Một kiểm tra cần có là **canary callback** từ một test client được phép và được tách biệt với request ứng dụng. Điều đó chứng minh listener có thể ghi sự kiện trong thời điểm test, **không chứng minh** application egress path hoạt động.

Trước khi gate OOB:

1. Xác nhận quyền và cấu hình DNS/HTTP listener.
2. Tạo nonce và gửi callback canary riêng từ test runner.
3. Xác minh canary xuất hiện trong log đúng thời điểm.
4. Chạy test qua ứng dụng với nonce khác.
5. Đợi cửa sổ quan sát; phân biệt không có callback do ứng dụng và lỗi hạ tầng.
6. Khử trùng lặp retries, ghi cảnh báo “late callback” nếu cần.
7. Xóa dữ liệu liên quan theo retention.

Không nên để canary đóng vai một callback từ ứng dụng; cần phân biệt `origin=runner` với `origin=application/egress` trong metadata.

### 13.4. Báo cáo DAST có cấu trúc

```yaml
scan:
  service: preview-api
  environment: staging
  buildId: preview-build-427
  scanner: "ZAP + organization API tests"
  scanMode: "authorized test environment"
  scope: ["/api/previews", "/api/orders/**"]
  authentication: "qa users supplied; no production secrets"

tests:
  - id: RESP-TEN-01
    mode: response-based
    baseline: "Alpha user can read Alpha object"
    candidate: "Alpha user requests Beta object"
    expected: "Denied; no Beta data disclosed"
    status: PASS
    evidence: "redacted/RESP-TEN-01.json"

  - id: TIME-01
    mode: time-based
    controlSamples: 8
    candidateSamples: 8
    conclusion: "Insufficient separation after controlling for load"
    status: INCONCLUSIVE

  - id: OOB-SSR-03
    mode: out-of-band
    correlationId: "ci-427:OOB-SSR-03:7f9c2"
    listenerHealth: PASS
    observed: "DNS and HTTP callback"
    securityConclusion: "External preview permitted; SSRF not established"
    status: PASS
    evidence: "redacted/OOB-SSR-03.json"

coverage:
  skippedEndpoints: []
  limitations: ["Only approved test identities and fixtures"]
```

Đây là **bản ghi minh họa**, các trạng thái không phải kết quả chạy công cụ thực. Trong báo cáo thật, chỉ điền giá trị có bằng chứng, ghi cả lỗi parser, timeout, callback chưa kết thúc và test account không đăng nhập được.

## 14. Ba ca nghiên cứu về suy luận và xác minh

### Ca A — Status 500 sau khi thay input

**Bối cảnh:** API tìm kiếm trả 200 cho tên bình thường nhưng 500 khi nhập ký tự đặc biệt. Scanner đánh dấu “possible SQL injection”.

**Cách đọc:** đây là **response-based anomaly**, không phải chứng minh injection. Thực hiện đối chứng với dữ liệu giả, xác minh đúng route/session, đọc log staging và source repository. Nếu chỉ do parse lỗi, phân loại lại theo lỗi xử lý input; nếu thấy raw SQL nối dữ liệu user tới query, sửa bằng parameterization và kiểm chứng hồi quy. Một warning ban đầu có thể là **true positive với nguyên nhân khác**, hoặc **false positive đối với riêng cáo buộc SQL injection**.

### Ca B — Thời gian phản hồi lúc nhanh lúc chậm

**Bối cảnh:** candidate B có một lần 2500 ms; các lần khác 100–400 ms. Control A thỉnh thoảng cũng 2300 ms.

**Cách đọc:** tín hiệu không tách biệt hai nhóm. Kiểm tra queue/GC/DB load, đồng bộ thời gian đo, chạy xen kẽ trong ngân sách; nếu không ổn định, giữ `INCONCLUSIVE`. Không tăng số request vô hạn hoặc cố “ép” thời gian vượt ngưỡng để tạo finding.

### Ca C — DNS callback khi test URL preview

**Bối cảnh:** API preview trả 202; listener thấy DNS đúng nonce, không thấy HTTP. Công cụ ghi “possible blind SSRF”.

**Cách đọc:** DNS chứng minh có hoạt động phân giải liên quan nonce, không đủ chứng minh fetch hay truy cập tài nguyên cấm. Xem DNS resolver, WAF/link preview, quy tắc egress, queue/worker, đường xử lý input và chức năng preview hợp lệ. Nếu chỉ fetch URL trong domain được phép theo chính sách, có thể không có vi phạm; nếu phát hiện URL không tin cậy điều khiển backend truy cập nơi cấm, cần ghi bằng chứng, sửa URL/egress policy và kiểm tra lại. Không tự nâng kết luận thành exfiltration hay remote code execution.

## 15. Bài tập thực hành

### Bài 1 — Tín hiệu nào đủ mạnh?

Có ba kết quả từ một endpoint:

```text
R1: HTTP 500 khi gửi input đặc biệt; baseline HTTP 200.
R2: HTTP 500 chỉ đôi khi; baseline thỉnh thoảng cũng HTTP 500.
R3: HTTP 500 nhất quán; log staging cho thấy query nối input user.
```

**Câu hỏi:** sắp xếp mức bằng chứng với nghi ngờ injection.

**Gợi ý:** R3 mạnh hơn nhờ có code/log hỗ trợ nguyên nhân. R1 là tín hiệu cần điều tra, R2 dễ do biến nhiễu; cả ba vẫn cần đối chiếu sink, rule và chính sách, không đồng nhất 500 với khai thác thành công.

### Bài 2 — Phân biệt timing bất thường

Cho hai nhóm mẫu giả:

```text
A: 180, 210, 200, 190, 205, 195
B: 2200, 2150, 2300, 2180, 2230, 2210
```

**Yêu cầu:** tính median xấp xỉ, nêu điều có thể kết luận và điều không thể. Đề xuất ít nhất ba phép kiểm tra nguồn nhiễu.

**Gợi ý:** A có median khoảng 197,5 ms, B khoảng 2205 ms; tín hiệu chênh lệch nhất quán đáng kiểm chứng. Chưa đủ chứng minh injection; cần xem request chỉ khác một biến, status và nội dung response, trạng thái backend, warm-up và log về xử lý.

### Bài 3 — OOB DNS nhưng không có HTTP

Một test SSRF có nonce riêng, OAST ghi một DNS event từ resolver dùng chung, không thấy HTTP. ZAP gắn finding severity cao.

**Câu hỏi:** có thể kết luận server đã tải URL cấm hay chưa? Cần thêm chứng cứ gì?

**Gợi ý:** chưa. Cần xác định token/correlation, nguồn phát sinh DNS, chức năng URL hợp lệ hay không, HTTP egress policy, redirect, worker/job và kết quả code review/SAST. Ghi `INCONCLUSIVE` hoặc phân loại phù hợp sau khi kiểm tra, không dùng riêng DNS để tuyên bố data exfiltration.

### Bài 4 — Callback xuất hiện quá muộn

Pipeline quan sát 10 giây rồi đánh PASS, nhưng listener có callback 30 giây sau từ job xử lý queue.

**Yêu cầu:** thiết kế lại quy trình correlation và CI status.

**Gợi ý:** tăng observation window theo SLA trong ngân sách cho phép, giữ nonce theo run/case, phân biệt callback đến muộn, kiểm tra listener health và không đánh PASS khi cửa sổ chưa phù hợp. Nếu vẫn không thể chờ đủ trong PR, chuyển test sang job định kỳ và ghi rõ coverage gap.

### Bài 5 — Tại sao ZAP baseline 0 alert chưa đủ?

Ứng dụng có API admin sử dụng token, tìm kiếm SQL và webhook background. Baseline scan chỉ duyệt trang login.

**Yêu cầu:** lập kế hoạch bổ sung context đăng nhập, OpenAPI/import route, API test nhiều role/tenant, SAST source-to-sink và OOB listener khi được phép. Mô tả điều kiện trước khi gọi active scan và cách hạn chế side effect.

### Bài 6 — Triage false positive

Một endpoint gửi HTTP callback đến URL test nhưng chức năng được thiết kế là `sendWebhookTest` dành riêng cho admin.

**Câu hỏi:** callback có chứng minh SSRF không? Nếu không, cần kiểm tra chính sách nào?

**Gợi ý:** callback là **hành vi dự kiến của tính năng**; đánh giá authorization, URL allowlist, redirect/DNS resolution, network egress, tenant scope và kiểm soát dữ liệu. Nếu policy bị vượt, đó có thể là finding; còn nếu mọi điều kiện hợp lệ, callback đơn lẻ không phải bằng chứng SSRF.

## 16. Checklist trước khi kết luận phát hiện DAST

- [ ] Xác nhận ứng dụng, build, environment, endpoint, HTTP method và quyền test đúng phạm vi.
- [ ] Có baseline với cùng danh tính/dữ liệu; phân biệt phản hồi bất thường với lỗi xác thực.
- [ ] Có positive và negative controls phù hợp, không dựa duy nhất vào một status code.
- [ ] Với response-based, đã so sánh các trường ổn định và xem dữ liệu/side effect thực tế.
- [ ] Không coi HTTP 500 tự động là SQL injection hoặc input reflection tự động là XSS.
- [ ] Với time-based, đã xác định loại thời gian đo, warm-up và lấy nhiều mẫu đối chứng xen kẽ.
- [ ] Đã kiểm soát nhiễu từ mạng, GC, database, cache, WAF, rate limit và retry.
- [ ] Có ngân sách tần suất, timeout và điều kiện dừng để không làm ảnh hưởng hệ thống test.
- [ ] Với OOB, listener nằm dưới quyền kiểm soát hợp lệ và đã kiểm tra hoạt động bằng canary.
- [ ] Mỗi phép thử OOB có nonce/correlation ID riêng, cửa sổ quan sát và log đã redact.
- [ ] Đã phân biệt DNS lookup, HTTP callback và hành vi ứng dụng hợp lệ; không tự kết luận exfiltration/RCE.
- [ ] Có biện pháp phân biệt callback từ app, proxy, link preview hoặc scanner.
- [ ] Nếu xử lý bất đồng bộ, đã tính tới queue, retry, callback muộn và điều kiện kết thúc CI.
- [ ] Đã hiểu ZAP đang chạy passive, active hay OAST add-on và phạm vi crawler/auth thực tế.
- [ ] Đã kiểm tra SAST bằng Semgrep/CodeQL để truy nguyên source, sink, sanitizer và quyền truy cập khi cần.
- [ ] Đã phân biệt `CONFIRMED`, `FALSE_POSITIVE`, `INCONCLUSIVE`, `NOT_RUN` hoặc coverage gap.
- [ ] Kết quả bảo mật, phạm vi và chất lượng phép thử được lưu riêng, không lấy `0 findings` làm bảo đảm toàn diện.
- [ ] Bằng chứng không lưu mật khẩu, bearer token, cookie, dữ liệu cá nhân hay thông tin khách hàng thật.
- [ ] Đã cleanup test accounts, dữ liệu giả và callback logs theo vòng đời được phê duyệt.

**Kết luận:** Cơ chế **response-based** sử dụng sự khác biệt của phản hồi và trạng thái; **time-based** đo chênh lệch thời gian có đối chứng; **OAST** quan sát sự kiện ngoài kênh HTTP gốc. Cả ba đều là cách tạo **bằng chứng gián tiếp** về hành vi ứng dụng, không phải phép toán tự động chứng minh mọi lỗ hổng. Trong DevSecOps, giá trị đến từ thiết kế giả thuyết đúng, baseline và đối chứng đáng tin, xác minh các biến nhiễu, quản lý quyền và dữ liệu test, rồi kết hợp SAST và DAST để tìm nguyên nhân và kiểm tra hồi quy trong CI/CD.

## Tài liệu đọc thêm

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — thiết kế kiểm thử ứng dụng web, xác minh bằng chứng và giới hạn.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, passive/active scan, authentication, automation và add-ons.
- [OWASP ZAP — OAST Support](https://www.zaproxy.org/docs/desktop/addons/oast-support/) — khả năng hỗ trợ tương tác ngoài băng tùy phiên bản/add-on.
- [OWASP Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — ràng buộc URL, DNS/IP, redirect và kiểm soát egress.
- [OWASP Testing Guide — Testing for SQL Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/05-Testing_for_SQL_Injection) — mô hình kiểm thử injection và diễn giải quan sát.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — phân tích mã nguồn, taint/dataflow và xác minh các source/sink được DAST gợi ý.

