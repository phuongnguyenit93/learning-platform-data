# Khác biệt giữa cảnh báo từ phản hồi và bằng chứng khai thác

## 1. Tại sao phải phân biệt hai loại kết quả?

Trong kiểm thử bảo mật động (**DAST — Dynamic Application Security Testing**), công cụ tương tác với ứng dụng đang chạy và quan sát **HTTP status, header, body, thời gian phản hồi, chuyển hướng hoặc tương tác mạng**. Từ những quan sát đó, scanner có thể phát sinh cảnh báo. Nhưng **cảnh báo không đồng nghĩa đã chứng minh ứng dụng bị khai thác**, và một phản hồi bất thường cũng chưa đủ chứng minh nguyên nhân là lỗ hổng bảo mật.

Đây là chủ đề cốt lõi của chương **Cơ chế DAST** trong module **DEVSECOPS_SAST_DAST**: phân biệt điều công cụ **thấy được**, điều công cụ **suy luận**, và điều người kiểm thử **đã xác minh**. **OWASP ZAP** hỗ trợ thu thập và phân tích phản hồi động; **Semgrep** và **CodeQL** ở phía SAST có thể cung cấp bằng chứng đường đi mã nguồn để đối chiếu, nhưng kết quả SAST cũng cần xác minh ngữ cảnh.

Sau bài học, người đọc có thể:

1. Phân biệt **observation**, **indicator**, **scanner alert**, **reproducible behavior**, **confirmed vulnerability** và **proof of impact**.
2. Hiểu vì sao các tín hiệu như **HTTP 500**, phản hồi **200**, chuỗi dữ liệu phản xạ, khác biệt thời gian hoặc một header vắng mặt **chưa tự chứng minh khả năng khai thác**.
3. Xây một quy trình xác minh dựa trên **giả thuyết, request đối chứng, thay đổi một biến, kiểm tra tác động và khả năng tái lập**.
4. Đọc các trường **risk, confidence, evidence, URL, parameter** của một alert ZAP mà không diễn giải quá mức.
5. Ghi bằng chứng phù hợp cho các nhóm lỗi phổ biến: XSS, SQL injection, phân quyền đối tượng, SSRF, path traversal và cấu hình bảo mật.
6. Triage true positive/false positive, ghi rõ giới hạn kết quả và quyết định khi nào finding được đưa vào gate của CI/CD.

**Quy tắc xuyên suốt:** chỉ thực hiện kiểm chứng chủ động trên **lab hoặc staging được cấp quyền**, với tài khoản và dữ liệu thử. Không dùng chứng minh lỗ hổng làm lý do để đọc dữ liệu thật, gửi tiền, gửi thư thật, tạo tải gây gián đoạn hoặc truy cập hệ thống ngoài phạm vi.

## 2. Từ tín hiệu phản hồi đến bằng chứng đáng tin cậy

### 2.1. Những thuật ngữ dễ bị dùng lẫn

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Observation / quan sát** | Dữ kiện thấy được từ request/response hoặc telemetry | Gửi request và nhận HTTP 500 |
| **Indicator / dấu hiệu** | Quan sát gợi ý một vấn đề, nhưng còn nhiều lời giải thích | Lỗi chứa tên thư viện database |
| **Alert / cảnh báo** | Kết luận sơ bộ do một quy tắc công cụ tạo ra | ZAP báo có khả năng phản xạ input hoặc thiếu header |
| **Hypothesis / giả thuyết** | Mệnh đề có thể kiểm tra về lỗi và tác động | Input có thể được đưa vào HTML chưa mã hóa |
| **Reproduced behavior / hành vi tái lập được** | Kết quả lặp lại với điều kiện, request đối chứng rõ ràng | Một marker của user xuất hiện ổn định trong thuộc tính HTML |
| **Confirmed vulnerability / lỗ hổng đã xác minh** | Có đủ bằng chứng một thuộc tính bảo mật bị vi phạm | User B đọc được đơn hàng giả thuộc user A dù không được phép |
| **Proof of impact / chứng cứ tác động** | Bằng chứng minh họa hệ quả trong phạm vi kiểm thử | API trả trường dữ liệu giả chỉ user A được xem |
| **Remediation verification** | Xác minh sau sửa rằng điều kiện lỗi không còn và chức năng hợp lệ vẫn chạy | User B không thể đọc đơn A, user A vẫn đọc được |

Một scanner có thể đặt tên trường kết quả là **evidence**, **proof**, **attack** hoặc **confidence**. Đó là **thuộc tính bản ghi của công cụ**, không tự động tương đương bằng chứng khai thác đã được người kiểm thử xác nhận.

### 2.2. Mức chứng cứ thực dụng

Để tránh nhầm lẫn, có thể sử dụng thang **E0–E4** nội bộ sau đây. Đây là **khung học tập đề xuất**, không phải cấp độ chuẩn chính thức của OWASP ZAP hay CVSS.

| Mức | Loại bằng chứng | Có thể khẳng định | Chưa thể khẳng định |
| --- | --- | --- | --- |
| **E0 — Chưa kiểm tra** | Không có request hợp lệ, scanner lỗi hoặc thiếu dữ liệu | Chưa có đủ thông tin | Không có lỗ hổng |
| **E1 — Dấu hiệu** | Một phản hồi bất thường hoặc header thiếu | Có điểm cần xem xét | Lỗ hổng có thể khai thác |
| **E2 — Hành vi tái lập** | Có request đối chứng, điều kiện và khác biệt lặp lại | Có hành vi đáng chú ý, phù hợp giả thuyết | Tác động bảo mật nếu chưa có bằng chứng vi phạm |
| **E3 — Vi phạm đã xác minh** | Chứng minh thuộc tính bảo mật bị phá vỡ trong lab | Lỗ hổng có thật trong điều kiện đã nêu | Tác động trên mọi môi trường hoặc mọi vai trò |
| **E4 — Tác động được giới hạn và đo lường** | E3 cộng chứng cứ về phạm vi/đối tượng bị ảnh hưởng bằng dữ liệu thử | Hệ quả cụ thể đã được chứng minh trong phạm vi cấp quyền | Mức độ lan rộng ngoài những gì đã kiểm tra |

Ví dụ, **chuỗi được phản xạ trong HTML** có thể ở E1/E2. Nếu thực sự xác minh được input làm trình duyệt thực thi JavaScript ngoài ý muốn trong môi trường lab, đó có thể là E3 đối với XSS. Không cần vượt phạm vi sang đánh cắp cookie hoặc dữ liệu thật mới chứng minh lỗi XSS.

**Mức chứng cứ khác mức nghiêm trọng.** Một header bảo mật thiếu có thể được xác nhận chắc chắn nhưng tác động cụ thể còn phụ thuộc cấu hình. Một cảnh báo SSRF tiềm ẩn có thể rất đáng ưu tiên vì ảnh hưởng nếu khai thác, dù hiện tại chưa có proof of impact.

~~~mermaid
flowchart TD
    A["Request/response được quan sát"] --> B["Quy tắc tạo alert"]
    B --> C["Giả thuyết bảo mật"]
    C --> D["Đối chứng và kiểm tra an toàn"]
    D --> E{"Vi phạm thuộc tính bảo mật?"}
    E -->|Chưa chứng minh| F["Indicator / cần xác minh / FP có căn cứ"]
    E -->|Có| G["Confirmed vulnerability"]
    G --> H["Đo phạm vi bằng dữ liệu thử"]
    H --> I["Khắc phục + regression test"]
~~~

## 3. Cơ chế DAST tạo cảnh báo từ phản hồi

Một DAST scanner thường tạo request hoặc phân tích traffic, nhận response, tìm các biểu hiện khớp quy tắc và tạo alert. **Không phải tất cả alert đều đến từ một phép thử khai thác**.

### 3.1. Passive scan: quan sát mà không tự phát payload kiểm thử

**Passive scanning** của ZAP phân tích các HTTP request/response mà ZAP đã thu thập: header bảo mật, cookie flag, URL, nội dung HTML hoặc dữ liệu nhạy cảm có thể bị lộ. Passive scanner tự nó không cần gửi payload tấn công bổ sung để phân tích; tuy nhiên **traffic được proxy, spider hoặc trình duyệt tạo ra trước đó vẫn có thể thay đổi trạng thái**.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html><body>Welcome</body></html>
~~~

Nếu response thiếu một header phòng vệ theo chính sách, scanner có thể báo alert. Đây là **quan sát cấu hình**, chưa phải bằng chứng một kẻ tấn công đã thành công ở một chuỗi khai thác cụ thể. Có thể xác minh **header thiếu** bằng cách xem response và cấu hình áp dụng cho những trang liên quan, rồi đánh giá mức ảnh hưởng theo ngữ cảnh.

### 3.2. Active scan: kiểm tra phản ứng với request biến đổi

**Active scanning** gửi các request thử để so sánh phản hồi với baseline và các dấu hiệu dự kiến. Nó có thể hỗ trợ phát hiện vấn đề injection, xử lý input không an toàn hoặc lỗi khác; tuy nhiên khả năng kiểm chứng phụ thuộc loại rule, dữ liệu thử, cấu hình session và hành vi ứng dụng.

Các dấu hiệu phổ biến:

- Thông báo lỗi có cú pháp giống **database/parser**.
- Một marker được đưa vào input và xuất hiện tại vị trí nguy hiểm trong response.
- Response thay đổi khi input thay đổi.
- Có **redirect**, request mạng phụ, phản hồi ngoài ý muốn hoặc mã lỗi khác.
- Thời gian phản hồi khác baseline.
- Một endpoint trả dữ liệu mà danh tính thử không nên xem được.

Mỗi dấu hiệu đều có thể có **nguyên nhân không phải lỗ hổng**: lỗi ứng dụng thông thường, cache, WAF, rate limit, retry, phiên hết hạn, cân bằng tải, xử lý đầu vào hợp lệ hoặc dữ liệu test bị thay đổi.

**ZAP baseline scan** thường bao gồm crawl và passive scan, không phải chứng nhận “không có hoạt động nào gây tác động”. Các chế độ crawl có thể truy cập URL mới. Active scan cần đánh giá an toàn riêng và không nên chạy bừa trên production.

### 3.3. Thông tin nào của alert đáng đọc?

| Trường thường gặp trong công cụ | Cách hiểu đúng | Điều cần kiểm tra thêm |
| --- | --- | --- |
| **Alert name / rule ID** | Loại dấu hiệu mà quy tắc đang tìm | Quy tắc dùng tín hiệu gì, phiên bản nào? |
| **Risk** | Mức rủi ro do rule/công cụ gợi ý | Có phù hợp tài sản và tác động thực tế? |
| **Confidence** | Mức tự tin của cơ chế phát hiện | Không phải tỉ lệ phần trăm xác suất và không thay xác minh thủ công |
| **URL / method / parameter** | Điểm quan sát hoặc nguồn input liên quan | Request này có đúng phiên, vai trò, trạng thái? |
| **Evidence** | Đoạn response, marker hoặc chuỗi công cụ dùng làm dấu hiệu | Đây là tín hiệu hay thực sự chứng minh vi phạm bảo mật? |
| **Attack** | Input dùng trong phép thử, nếu công cụ có ghi | Nó có được gửi thành công và đi qua ứng dụng đúng cách? |
| **Description / solution** | Diễn giải rủi ro và biện pháp khuyến nghị | Có phù hợp framework và nguyên nhân thực tế? |
| **CWE / reference** | Liên kết phân loại và kiến thức hỗ trợ | Không dùng CWE để thay thế bằng chứng tái lập |

**Risk và confidence là hai trục khác nhau:** một cảnh báo có risk cao nhưng confidence thấp cần ưu tiên xác minh cẩn trọng, chứ không tự gắn nhãn confirmed. Ngược lại, một thiếu sót header có confidence cao vì quan sát rõ ràng nhưng mức độ bảo mật cần xét tác động và chính sách.

## 4. Bẫy khi đọc HTTP status, body và thời gian phản hồi

### 4.1. Status 200 không chứng minh thành công khai thác

Nhiều API trả HTTP **200** cho cả thao tác thành công và thông báo lỗi ứng dụng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"message":"Not permitted"}
~~~

Ngược lại, một GraphQL response có thể chứa dữ liệu một phần và mảng **errors**; gRPC thường có trạng thái tầng RPC như **grpc-status** khác với HTTP status. Với WebSocket, handshake **101** chỉ cho biết kết nối được thiết lập, chưa chứng minh quyền nhận sự kiện. Khi kiểm thử phải đọc **ngữ nghĩa của giao thức và response body**.

### 4.2. HTTP 500 không chứng minh SQL injection

Một response 500 sau khi thay đổi tham số có thể đến từ:

- Lỗi parse hoặc chuyển kiểu dữ liệu.
- Đầu vào vượt giới hạn kích thước.
- Null pointer, timeout, kết nối database bị mất.
- Bảo vệ input bị lỗi hoặc xử lý exception không nhất quán.
- Truy vấn SQL thật sự được tạo không an toàn.

Chỉ nguyên nhân cuối liên quan trực tiếp đến giả thuyết SQL injection; ngay cả lỗi SQL không mặc nhiên chứng minh đầu vào có thể làm thay đổi **cấu trúc câu truy vấn**. Cần đối chiếu code/driver hoặc kiểm thử lab có điều kiện kiểm soát.

### 4.3. Khác biệt thời gian không tự chứng minh blind injection

Phản hồi chậm có thể do cold start, tải máy, GC, mạng, cache miss, database lock hoặc rate limit. Một lần đo riêng lẻ không đủ. Nếu kiểm tra thời gian trên lab, hãy có **baseline nhiều lần**, cửa sổ đo tương đương, biến được kiểm soát và phân tích nhiễu; không thực hiện thử nghiệm tạo độ trễ hay tải quá mức lên hệ thống ngoài phạm vi.

### 4.4. Một chuỗi phản xạ chưa đồng nghĩa XSS

~~~http
GET /search?q=MARKER_TEST_123 HTTP/1.1
Host: lab.example.test
~~~

~~~html
<p>Results for: MARKER_TEST_123</p>
~~~

Việc marker xuất hiện trong HTML là **bằng chứng phản xạ**. Nếu mã HTML được escape đúng ngữ cảnh hoặc nội dung chỉ được gán qua API DOM dạng text, chưa có bằng chứng JavaScript ngoài ý muốn được thực thi. Cần xác minh **vị trí output, encoding, DOM sink, các CSP/biện pháp liên quan và hành vi trình duyệt trong lab**.

## 5. Kỹ thuật xác minh: đối chứng thay vì chỉ nhìn “response lạ”

Một thí nghiệm kiểm thử có giá trị cần phân biệt **giả thuyết đang được thử** với **biến ngoại lai**.

### 5.1. Mẫu năm bước

1. **Viết giả thuyết có thể bác bỏ:** “User B có thể truy cập đối tượng chỉ user A sở hữu” cụ thể hơn “API có thể có IDOR”.
2. **Thiết lập điều kiện nền:** phiên bản build, tài khoản A/B, đối tượng dữ liệu thử, quyền dự kiến, trạng thái hệ thống và phạm vi cho phép.
3. **Chạy request đối chứng:** cùng endpoint với người có quyền; xác nhận fixture và chức năng hoạt động bình thường.
4. **Thay đổi một biến có chủ đích:** ví dụ chỉ thay danh tính A thành B, giữ đối tượng và các tham số khác giống nhau.
5. **So sánh với tiêu chí rõ ràng:** có dữ liệu ngoài quyền hay không; nếu cần lặp lại trên cùng phiên bản và ghi bằng chứng đã được làm sạch.

Đối chứng giúp loại bỏ tình huống **“404 vì không có dữ liệu”**, **“403 vì token hết hạn”**, hoặc **“200 là trang đăng nhập thay vì nội dung API”**.

~~~mermaid
flowchart LR
    H["Giả thuyết"] --> P["Fixture và quyền kỳ vọng"]
    P --> A["Request đối chứng"]
    A --> B["Request kiểm tra: thay một biến"]
    B --> C["So sánh status + body + side effect"]
    C --> D["Lặp/đối chiếu nguồn thứ hai"]
    D --> E["Kết luận trong phạm vi đã đo"]
~~~

### 5.2. Một bảng ghi kết quả kiểm thử

| Lượt thử | Danh tính | Đối tượng | Kết quả mong đợi | Quan sát | Diễn giải |
| --- | --- | --- | --- | --- | --- |
| Control A | User A | Đơn giả của A | Xem được đơn | 200 + dữ liệu đúng | Fixture hợp lệ |
| Control B | User B | Đơn giả của B | Xem được đơn | 200 + dữ liệu đúng | Token B hợp lệ |
| Negative B | User B | Đơn giả của A | Không thấy dữ liệu A | 403/404 hoặc dữ liệu bị che | Có dấu hiệu phân quyền đúng |
| Negative lỗi | User B | Đơn giả của A | Không thấy dữ liệu A | 200 + nội dung riêng của A | **Vi phạm phân quyền cần xác minh và báo cáo** |

Các mã trong bảng là **kết quả giả định**. Một API có thể dùng 403, 404 hoặc cơ chế GraphQL lỗi riêng; **thuộc tính cần chứng minh là không lộ dữ liệu vượt quyền**, không phải ép mọi API trả cùng một mã.

## 6. Ví dụ chi tiết: khi nào một finding BOLA/IDOR được xác nhận?

Giả sử có môi trường **staging cô lập**, hai user thử **A** và **B**, cùng hai đơn giả **demo-order-a** và **demo-order-b**. Cả hai user đã được xác thực hợp lệ; B không có quyền với đơn của A.

~~~http
GET /api/orders/demo-order-a HTTP/1.1
Host: lab.example.test
Authorization: Bearer <token-user-a>
Accept: application/json
~~~

Phản hồi cho A:

~~~json
{
  "id": "demo-order-a",
  "ownerId": "user-a",
  "totalCents": 1200
}
~~~

Thử cùng đối tượng bằng **token user B**. Nếu API trả lại toàn bộ nội dung trên hoặc một trường của A vốn không được phép, ta có **bằng chứng trực tiếp về vi phạm phân quyền** trong điều kiện thử. Nếu B chỉ nhận **404**, cần xác minh response không chứa dữ liệu A và policy thực sự chặn quyền; không tự nhận định lỗ hổng.

### 6.1. Mã kiểm thử hồi quy không phá hủy

Ví dụ Python/pytest **chỉ kiểm tra đọc dữ liệu giả** ở server lab chạy localhost. Token test được cấp qua biến môi trường, không viết cứng trong tệp và không in ra báo cáo:

~~~python
import os

import requests

BASE = "http://127.0.0.1:8000"  # server lab do nhóm kiểm soát
ORDER_A = "demo-order-a"          # fixture thuộc user A

def get_order(token, order_id):
    return requests.get(
        f"{BASE}/api/orders/{order_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5,
    )

def test_cross_user_order_access_is_denied():
    token_a = os.environ["LAB_TOKEN_A"]
    token_b = os.environ["LAB_TOKEN_B"]

    owner = get_order(token_a, ORDER_A)
    assert owner.status_code == 200
    assert owner.json()["id"] == ORDER_A

    outsider = get_order(token_b, ORDER_A)
    assert outsider.status_code in (403, 404)
    # Với API dùng phản hồi khác, cần assertion tương đương:
    # không có trường dữ liệu thuộc quyền user A.
~~~

Test này minh họa **một hợp đồng API giả định** trả 403 hoặc 404. Không sao chép nguyên assertion cho GraphQL/gRPC/WebSocket mà không xem cách giao thức biểu diễn lỗi. Khi tìm thấy lỗi BOLA thật trong lab, báo cáo mô tả hành vi và dữ liệu **giả** bị lộ; không tiếp tục thử trên đơn khách hàng thật.

### 6.2. Mức kết luận

| Bằng chứng có được | Kết luận thích hợp |
| --- | --- |
| URL chứa ID do người dùng chỉnh được | Chỉ là bề mặt cần kiểm tra |
| User B gọi ID của A nhưng API trả 404 | Không chứng minh IDOR |
| User B được trả 200 nhưng body là lỗi truy cập | Không chứng minh IDOR |
| User B được trả thông tin giả của A ngoài quyền | **Confirmed BOLA** cho đối tượng và vai trò đã thử |
| User B nhận sự kiện đơn A qua WebSocket subscription | **Confirmed unauthorized disclosure** tại kênh sự kiện đã kiểm tra |

Nếu mục tiêu chỉ là **chứng minh lỗi**, không cần duyệt qua nhiều ID hay lấy khối lượng dữ liệu lớn. Dừng tại một đối tượng giả đủ chứng minh thuộc tính bảo mật bị phá vỡ.

## 7. Đánh giá bằng chứng theo từng loại lỗ hổng

### 7.1. Cross-site scripting (XSS)

**Tín hiệu yếu:** input xuất hiện trong HTML/DOM; một response thiếu CSP; chuỗi chứa ký tự đặc biệt không bị thay đổi.

**Điều cần chứng minh:** dữ liệu do phía không đáng tin kiểm soát có thể khiến trình duyệt thực thi hành vi JavaScript ngoài ý muốn trong ngữ cảnh bảo mật của ứng dụng, thay vì chỉ được hiển thị như văn bản. Phải xem **context cụ thể**: HTML text, attribute, inline script, URL hoặc DOM API.

**Kiểm chứng an toàn:** dùng trang và tài khoản lab, quan sát tác động vô hại được thiết kế riêng trong môi trường thử; không gửi cookie/token đi đâu, không thử trên người dùng thật. Đối chiếu template/output encoding và **DOM sink** như innerHTML so với textContent. CSP có thể giảm tác động trong một số tình huống nhưng không thay thế cách xử lý output đúng ngữ cảnh.

**Lỗi triage thường gặp:** đánh dấu **confirmed XSS** chỉ vì marker xuất hiện trong đoạn HTML đã escape. Trường evidence của scanner có thể chứa marker nhưng không chứng minh được trình duyệt thực thi mã.

### 7.2. SQL injection

**Tín hiệu yếu:** lỗi từ database, 500, nội dung trả về khác, thời gian thay đổi hoặc query string có ký tự đặc biệt.

**Điều cần chứng minh:** đầu vào có thể can thiệp **cú pháp/ngữ nghĩa** câu SQL ngoài hợp đồng dữ liệu, thay vì chỉ là một giá trị bind parameter. Có thể xác minh bằng kết hợp **trace SAST/code review**, log truy vấn lab đã làm sạch và kiểm thử tác động giới hạn trên dữ liệu giả.

Ví dụ đối chiếu mã:

~~~java
// Nguy cơ: input trở thành một phần câu lệnh SQL.
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
jdbcTemplate.queryForList(sql);

// Đã tách cú pháp SQL và dữ liệu:
jdbcTemplate.queryForList(
    "SELECT id FROM users WHERE name = ?", name);
~~~

Sự khác biệt trong mã là **chứng cứ về cơ chế**: trường hợp đầu ghép input vào cú pháp, trường hợp sau dùng binding. Nhưng nếu đây là mã không được deploy hoặc route không thể đi tới, vẫn cần ghi **giới hạn reachability**. Một SQL error trong DAST chỉ là dấu hiệu và phải được đối chiếu trước khi kết luận lỗi khai thác.

### 7.3. Server-side request forgery (SSRF)

**Tín hiệu yếu:** server phản hồi khác khi user cung cấp URL lạ; request mất nhiều thời gian; log gợi ý có gọi HTTP client.

**Điều cần chứng minh:** input có thể khiến **server** chủ động kết nối đến đích mà chính sách không cho phép. Dùng **endpoint nhận request do nhóm kiểm soát** hoặc fake service trong lab, với token đánh dấu không chứa bí mật, để ghi nhận callback. Không sử dụng địa chỉ nội bộ nhạy cảm hoặc metadata cloud thật làm mục tiêu.

Một callback nhận được có thể chứng minh **có tương tác outbound trong phạm vi thử** nếu xác định đúng nguồn và chuỗi tương quan. Nó **chưa tự chứng minh** server có thể đọc nội dung tài nguyên nội bộ, vượt mọi egress policy hoặc lấy bí mật. Cần phân biệt callback do ứng dụng, proxy, scanner, link preview, WAF hoặc dịch vụ trung gian tạo ra.

### 7.4. Path traversal và truy cập file

**Tín hiệu yếu:** response 200, tên file hoặc nội dung thông báo lỗi chứa đường dẫn hệ thống.

**Điều cần chứng minh:** một input có thể dẫn đến đọc/ghi file **ngoài thư mục được phép**, so với chính sách truy cập. Trong lab, tạo một tệp **canary vô hại** nằm ngoài thư mục được phép nhưng trong môi trường test; đối chiếu tên và nội dung marker. Không dùng file hệ thống hoặc dữ liệu thật để chứng minh.

Cần kiểm tra cả **normalization, percent-encoding, symlink, đường dẫn tương đối/tuyệt đối** và các tầng proxy/framework liên quan. Một endpoint trả chuỗi giống đường dẫn mà không truy cập file có thể chỉ là dấu hiệu yếu.

### 7.5. Thiếu header hoặc cookie flag

**Tín hiệu:** response thiếu một security header, cookie thiếu Secure/HttpOnly/SameSite theo chính sách, hoặc CORS phản hồi không như kỳ vọng.

**Điều có thể xác minh ngay:** header/flag trong response thực tế. Đây là **cấu hình hoặc hành vi quan sát được**, nhưng mức độ ảnh hưởng phụ thuộc nguồn tài nguyên, ngữ cảnh trình duyệt, scheme HTTPS, credential, chính sách cross-origin và các lớp bảo vệ khác.

**Không cần tự dựng chuỗi tấn công gây hại** chỉ để xác nhận một header vắng mặt. Chỉ cần phân biệt rõ **thiếu kiểm soát đã xác minh** với **hệ quả khai thác chưa chứng minh**, đồng thời cân nhắc khuyến nghị cấu hình phù hợp.

### 7.6. Business logic, phân quyền và tác vụ có side effect

**Tín hiệu yếu:** endpoint chấp nhận request với status 200/202; API có trường role hoặc amount do client gửi.

**Điều cần chứng minh:** giao dịch, trạng thái hay dữ liệu vượt khỏi quy tắc nghiệp vụ được xác định. Với chức năng **thanh toán, email, xóa, webhook và queue**, chỉ thực hành bằng fake/sandbox và fixture reset được. Một response **202 Accepted** có thể chỉ báo đã enqueue; tác động thực tế có thể xuất hiện sau, nên phải xem **log, queue và sự kiện giả** trong cửa sổ quan sát.

## 8. Vì sao cùng một cảnh báo có thể là true positive hoặc false positive?

| Alert / quan sát | Giải thích có thể đúng | Nguyên nhân false positive hoặc chưa đủ bằng chứng |
| --- | --- | --- |
| Input được phản xạ vào trang | Có thể nằm trong sink HTML nguy hiểm | Input chỉ hiển thị qua HTML escaping/textContent |
| Chuỗi giống lỗi SQL xuất hiện | SQL parser có thể nhận dữ liệu nguy hiểm | Lỗi kết nối, dữ liệu giả trong thông báo hoặc lỗi parser không do SQL injection |
| Server phản hồi chậm | Có thể có xử lý đặc thù theo input | GC, cache miss, network, rate limit, cold start |
| Endpoint trả 200 cho ID khác | Có thể là BOLA | Body là “access denied”, dữ liệu public hoặc fixture có quyền chia sẻ |
| Thiếu header bảo mật | Cấu hình thiếu ở endpoint cụ thể | Header do gateway áp dụng tại tầng khác hoặc không áp dụng cho loại resource đang xét |
| Gọi URL do client cung cấp | Có thể có SSRF | Wrapper chỉ chấp nhận allowlist, chặn redirect/egress hoặc không truy cập URL thực |
| Callback mạng xuất hiện | Có khả năng server phát request | Callback do scanner/proxy/link preview, không phải hệ thống đích |
| Request lỗi khi có ký tự đặc biệt | Có thể là injection | Validation từ chối input không hợp lệ theo thiết kế |

Phân loại **false positive** cần bằng chứng kỹ thuật cụ thể: đoạn mã thực thi, config runtime, kết quả kiểm thử đối chứng hoặc policy áp dụng. Không đánh dấu FP chỉ vì scanner chạy một lần không tái hiện được; có thể là **thiếu trạng thái, thiếu token, bị WAF chặn hoặc dữ liệu test không phù hợp**.

### 8.1. False negative: không có cảnh báo cũng chưa đủ

Không có alert có thể vì:

- Scanner không tìm thấy endpoint hoặc operation.
- Không có tài khoản đúng vai trò, phiên hết hạn hoặc cần nhiều bước nghiệp vụ.
- Rule không hỗ trợ một loại API (GraphQL resolver, WebSocket message, gRPC method, custom framework).
- Input được mã hóa/biến đổi làm scanner không nhận diện mối liên hệ.
- Ứng dụng trả kết quả bất đồng bộ qua queue/callback mà scanner không theo dõi.
- WAF/rate limiter ngăn request trước khi vào handler.
- Engine/scan job lỗi, time out hoặc bỏ qua path mà không được chú ý.

**Không có bằng chứng của lỗ hổng không tương đương có bằng chứng rằng lỗ hổng không tồn tại.** Báo cáo phải ghi coverage và những điều kiện không thể kiểm tra, thay vì ghi “an toàn” chỉ vì danh sách alert rỗng.

## 9. SAST giúp xác minh cơ chế, DAST giúp xác minh hành vi

Trong cùng một finding, **DAST** và **SAST** trả lời các câu hỏi khác nhau:

| Câu hỏi | DAST / OWASP ZAP | SAST / Semgrep / CodeQL |
| --- | --- | --- |
| Input nào thực sự được gửi và nhận? | HTTP request/response và traffic quan sát được | Biến, tham số và source trong mã |
| Có endpoint đang chạy? | Xác định được nếu có request thành công | Mã có thể tồn tại nhưng không được deploy |
| Từ request đến thao tác nguy hiểm qua đâu? | Suy từ phản hồi; có thể thiếu luồng nội bộ | Có thể lần theo source → propagation → sink |
| Có sanitizer/guard không? | Quan sát hiệu ứng, đôi khi suy ra gián tiếp | Xem implementation và policy được gọi |
| Lỗi có gây vi phạm ở runtime? | Có thể xác minh bằng kiểm thử có kiểm soát | Không tự bảo đảm code path reachable hay khai thác được |
| Phạm vi chưa được kiểm tra? | Không có traffic/operation/role phù hợp | File/module/build/rule thiếu hoặc model không hỗ trợ |

Ví dụ DAST báo lỗi SQL sau một request, còn CodeQL/Semgrep chỉ ra chuỗi request được nối vào câu SQL tại repository. **Hai nguồn chứng cứ bổ trợ**, giúp tăng độ chắc chắn. Tuy nhiên:

- Một SAST trace có thể đi qua mã chưa được deploy.
- Một DAST alert có thể do hệ thống khác như gateway hoặc WAF tạo ra.
- Khi DAST không tái hiện được, không vội phủ định một SAST trace đáng tin nếu scanner chưa đi đúng nhánh.
- Khi SAST không phát hiện, không phủ định proof of impact từ DAST nếu framework/custom wrapper chưa được model hóa.

**Triage là quá trình kiểm tra giả thuyết từ nhiều nguồn, không phải chọn công cụ “đúng” hơn theo số lượng alert.**

## 10. Làm việc với một alert OWASP ZAP

### 10.1. Ví dụ bản ghi minh họa

Giả sử ZAP hiển thị một alert giả định:

~~~json
{
  "name": "Potentially Unsafe Reflection",
  "risk": "Medium",
  "confidence": "Medium",
  "url": "http://127.0.0.1:8000/search?q=MARKER_TEST_123",
  "parameter": "q",
  "evidence": "MARKER_TEST_123",
  "status": "Needs verification"
}
~~~

**Đây là JSON mô phỏng để giải thích trường**, không phải schema xuất file chính thức hoặc tên một rule ZAP được bảo đảm tồn tại ở mọi phiên bản. Trường **status** do quy trình triage nội bộ bổ sung; không mặc định là trường ZAP chuẩn.

Đọc như sau:

1. **name** diễn giải loại dấu hiệu, không phải kết luận đã khai thác.
2. **risk** là phân loại sơ bộ; sẽ được điều chỉnh theo ngữ cảnh ứng dụng.
3. **confidence** nói về độ tin cậy phát hiện theo rule, không phải proof of impact.
4. **url/parameter** cho biết vị trí cần kiểm tra.
5. **evidence** chỉ là marker xuất hiện trong response; cần xác định nó ở text node, HTML attribute, DOM sink hoặc nơi khác.
6. **status** giữ “Needs verification” cho tới khi có kết quả đối chứng hợp lệ.

### 10.2. Quy trình triage ZAP theo thứ tự

1. **Xác nhận lần chạy:** ZAP version, rule/add-on, build ứng dụng, thời điểm, môi trường và quyền kiểm thử.
2. **Mở request/response gốc:** kiểm tra method, header, cookie đã làm sạch, body và vị trí evidence trong response.
3. **Đọc mô tả alert:** nó dùng heuristic nào, có yêu cầu auth/active scan không, confidence ra sao?
4. **Kiểm tra baseline/control:** cùng endpoint với dữ liệu bình thường và trạng thái hợp lệ có phản hồi thế nào?
5. **Xây phép thử xác minh tối thiểu:** chỉ thay yếu tố liên quan, dùng dữ liệu giả và không gây tác động.
6. **Xem cơ chế thực thi:** nếu có mã, đối chiếu route/handler, template, SQL query, policy hoặc cấu hình gateway.
7. **Ghi kết luận:** confirmed, false positive có căn cứ, needs verification, accepted risk hoặc scan failure.
8. **Tạo regression test:** sau sửa phải kiểm tra cùng điều kiện lỗi và chức năng hợp lệ.

Nếu không đủ quyền hoặc không có fixture, **giữ “chưa xác minh”** và nêu blocker. Đừng cố tăng confidence bằng cách gửi nhiều payload ngoài phạm vi hoặc làm thay đổi dữ liệu thật.

## 11. Gói bằng chứng đủ để người khác tái hiện

Một finding chất lượng cần có tối thiểu:

| Trường trong báo cáo | Nội dung nên lưu |
| --- | --- |
| **Finding ID và loại lỗi** | ID nội bộ, mô tả và CWE nếu phù hợp |
| **Tài sản / phiên bản** | Service, môi trường, commit/build, endpoint hoặc operation |
| **Quyền và điều kiện ban đầu** | Vai trò A/B, dữ liệu giả, điều kiện feature flag và phiên làm việc |
| **Giả thuyết** | Thuộc tính bảo mật nào bị cho là vi phạm |
| **Request đối chứng** | Các trường cần thiết, đã che token và dữ liệu nhạy cảm |
| **Request kiểm tra** | Biến được thay so với đối chứng; lý do thay |
| **Response/effect** | Status, body đã làm sạch, event/callback/DB state liên quan |
| **Mức chứng cứ** | E0–E4 theo thang nội bộ, nêu rõ căn cứ |
| **Tái lập** | Số lần thử/điều kiện và giới hạn phép thử |
| **Risk và confidence** | Đánh giá rủi ro tách biệt mức chắc chắn |
| **Bằng chứng mã nguồn** | Source/sink/guard hoặc cấu hình liên quan nếu có |
| **Khuyến nghị và kiểm thử hồi quy** | Sửa nguyên nhân, assertion cần duy trì |
| **Owner và trạng thái** | Người xử lý, TP/FP/cần kiểm tra, thời điểm và ngoại lệ |

**Không đính kèm token thật, cookie phiên, dữ liệu khách hàng, private key, payload có thể gây tác động hoặc toàn bộ log nhạy cảm** vào báo cáo chia sẻ rộng. Có thể lưu artifact hạn chế quyền và cung cấp bản đã làm sạch khi cần trao đổi.

### 11.1. Tách ba cột bắt buộc

Không trộn điều mắt thấy, giả thuyết và kết luận thành một câu:

| Quan sát (*observed*) | Diễn giải (*inference*) | Kết luận (*verified*) |
| --- | --- | --- |
| Khi dùng token B, response 200 chứa ownerId=user-a từ fixture | Endpoint có thể không kiểm tra quyền đối tượng | **Confirmed BOLA** nếu policy xác nhận B không được đọc A và các đối chứng hợp lệ |
| Phản hồi có tên một SQL exception | Input có thể ảnh hưởng tới query | **Chưa xác minh SQL injection** nếu chưa chứng minh can thiệp cú pháp |
| Marker xuất hiện trong HTML | Có khả năng reflected XSS | **Chưa xác minh XSS** nếu chưa có bằng chứng thực thi không mong muốn |
| Không có Content-Security-Policy trên response | Thiếu một lớp giảm thiểu XSS theo chính sách | **Thiếu header đã xác minh** ở response đó, chưa chứng minh khai thác XSS |

Ghi theo ba cột giúp reviewer tìm đúng khoảng trống chứng cứ và tránh phóng đại finding.

## 12. Phân loại và ưu tiên không đánh đồng độ chắc chắn với mức hại

Một finding nên được đánh giá tối thiểu theo **hai chiều độc lập**:

1. **Mức độ chắc chắn:** nguồn, chất lượng đối chứng, khả năng tái lập và bằng chứng vi phạm.
2. **Mức rủi ro:** quyền bị ảnh hưởng, độ nhạy dữ liệu, mức phơi lộ, các lớp giảm thiểu, khả năng tác động và phạm vi tài sản.

| Tình huống | Cách quản lý |
| --- | --- |
| Alert high risk nhưng chưa có đủ chứng cứ | Ưu tiên xác minh theo rủi ro tiềm năng; không tự gắn confirmed |
| BOLA trên fixture với dữ liệu giả đã được xác nhận | Lập issue remediation, regression test và đánh giá phạm vi ảnh hưởng |
| Thiếu header có bằng chứng rõ | Chỉnh cấu hình/policy nếu phù hợp, không phóng đại thành chiếm quyền |
| Finding false positive có chứng cứ | Ghi nguyên nhân, phản hồi rule owner và suppression hẹp nếu cần |
| Lỗ hổng thật nhưng có risk acceptance | Lưu phê duyệt và hạn rà soát, không đánh dấu false positive |
| Scanner không kiểm tra được endpoint | Ghi **untested/scan failure**, không tính như pass |

CVSS hoặc thang severity nội bộ có thể hỗ trợ ưu tiên, nhưng không thay thế việc xác minh **điều kiện ảnh hưởng và mức chứng cứ**. Một lỗ hổng được chứng minh bằng dữ liệu thử vẫn phải được đánh giá ảnh hưởng trên môi trường thực tế một cách thận trọng, không tự suy rộng.

## 13. Xác minh bản sửa: cùng bằng chứng, điều kiện kiểm soát

Quy trình khép kín:

~~~mermaid
flowchart LR
    A["Alert ban đầu"] --> B["Kiểm chứng bằng fixture"]
    B --> C["Xác định nguyên nhân"]
    C --> D["Sửa mã/cấu hình"]
    D --> E["Regression test"]
    E --> F["Quét lại có kiểm soát"]
    F --> G["Đối chiếu finding và coverage"]
    G --> H["Kết luận / bằng chứng đóng"]
~~~

Để xác minh đã sửa:

- Dùng **cùng hợp đồng nghiệp vụ**, vai trò và dữ liệu test tương đương với lúc tìm lỗi.
- Ghi **commit/build** trước và sau sửa để tránh so hai môi trường khác nhau.
- Kiểm tra **negative case** không còn vi phạm, đồng thời **positive case** còn hoạt động.
- Nếu lỗi nằm ở luồng bất đồng bộ, kiểm tra **queue, callback, event và side effect** sau thời điểm phản hồi.
- Nếu SAST từng phát hiện đường source-to-sink, quét lại và đọc trace; nếu DAST từng có proof of impact, chạy lại ca kiểm chứng an toàn.
- Nếu alert biến mất vì **scanner không còn crawl endpoint**, không có token, rule bị tắt hoặc build thiếu code, đó **không phải** bằng chứng khắc phục.

Ví dụ BOLA: sau sửa, B không nhận dữ liệu đơn A; A vẫn xem đơn A; các kênh API khác như GraphQL subscription hoặc gRPC method dùng cùng dữ liệu cũng cần được kiểm tra nếu chúng có mặt trong hệ thống.

## 14. Đưa chất lượng bằng chứng vào CI/CD

### 14.1. Không nên chặn phát hành chỉ theo số alert thô

Một số alert phản hồi có thể là heuristic và gây nhiễu; trong khi đó một regression test chứng minh vi phạm phân quyền là điều kiện đáng tin cậy để chặn. Chính sách CI/CD nên tách rõ:

| Công việc | Mục tiêu | Kết quả cần phân biệt |
| --- | --- | --- |
| **SAST Semgrep/CodeQL** | Phát hiện đường mã/source-sink đáng ngờ | Finding, no finding, scan failure, code chưa bao phủ |
| **DAST ZAP baseline/passive** | Thu thập dấu hiệu cấu hình và hành vi HTTP | Alert theo risk/confidence, crawl coverage, scanner failure |
| **DAST/API kiểm thử có kịch bản** | Xác minh hợp đồng bảo mật bằng fixture và role | Assertion pass/fail, môi trường không đạt preflight |
| **Manual triage** | Phân loại alert cần kiểm chứng sâu | Confirmed, FP, cần xác minh, accepted risk |
| **Regression test** | Ngăn lỗi đã sửa tái xuất hiện | Test có điều kiện rõ, kết quả lặp lại |
| **Report gate** | Chặn theo chính sách có thể giải thích | Finding mới đã xác minh hoặc điều kiện tin cậy phù hợp |

### 14.2. Mẫu pipeline dạng khái niệm

~~~yaml
pipeline:
  preflight:
    - verify_target_is_authorized_staging
    - verify_test_accounts_and_synthetic_data
    - verify_no_real_payment_or_email_side_effects
  static_analysis:
    - run_semgrep_and_codeql
    - record_scan_health_and_coverage
  dast_observation:
    - run_zap_with_reviewed_scope
    - collect_sanitized_alerts
  verification:
    - run_read_only_authorization_regressions
    - run_other_approved_security_tests
    - separate_confirmed_from_unverified
  gate:
    - fail_on_verified_policy_violations
    - fail_on_incomplete_required_tests
    - route_heuristic_alerts_to_triage
  reporting:
    - store_request_response_evidence_safely
    - record_versions_and_coverage
~~~

Đây là **sơ đồ logic bằng YAML**, không phải cấu hình chạy trực tiếp của GitHub Actions, GitLab CI hay ZAP. Trong CI thật cần lệnh cụ thể, secret store, hạn mức, thời gian chạy, quy tắc egress và quyền trên artifact.

**Lưu ý quan trọng:** scanner không chạy được, endpoint không reachable, thiếu token hoặc không có dữ liệu fixture phải tạo trạng thái **FAILURE/UNTESTED**, không tự động được ghi là không có lỗ hổng. Nếu chương trình chỉ muốn quan sát alert mới trước khi bật gate, vẫn phải có owner và thời hạn triage.

### 14.3. Chỉ số nên theo dõi

| Chỉ số | Mục đích |
| --- | --- |
| Tỷ lệ alert được triage | Biết các dấu hiệu có người xử lý |
| Số finding confirmed từ test có đối chứng | Đo vấn đề có bằng chứng rõ |
| Tỷ lệ FP trong tập đã xác minh | Cải thiện rule, không đo bằng cảm nhận |
| Số alert còn Needs verification quá hạn | Tránh tích tụ nợ xác minh |
| Endpoint/operation/role coverage | Biết đã kiểm tra điều gì |
| Scanner failure và skipped scope | Tránh “pass giả” khi scan không đầy đủ |
| Tỷ lệ regression tests đạt sau sửa | Theo dõi ngăn lỗi tái diễn |
| Thời gian từ alert đến kết luận | Đánh giá hiệu quả triage |

Không dùng chỉ số **“số alert giảm”** như bằng chứng an toàn duy nhất: rule có thể bị vô hiệu hóa, coverage giảm hoặc ứng dụng thay đổi phản hồi mà lỗi vẫn tồn tại.

## 15. Bài thực hành: phân loại một bộ cảnh báo DAST

Bạn được giao đánh giá một ứng dụng **lab do nhóm sở hữu** có tài khoản A/B và dữ liệu giả. Các quan sát dưới đây là **tình huống mô phỏng**, không phải báo cáo quét thực tế:

| Mã | Quan sát ban đầu | Câu hỏi cần làm rõ |
| --- | --- | --- |
| A1 | Trang tìm kiếm phản xạ marker người dùng trong HTML | Output có được encode đúng ngữ cảnh không? Trình duyệt có thực thi ngoài ý muốn không? |
| A2 | Request với ký tự đặc biệt làm API trả 500 | Lỗi là validation, server exception hay SQL query nguy hiểm? |
| A3 | User B yêu cầu ID của A và được 200 | Body có thực sự chứa dữ liệu A ngoài quyền không? |
| A4 | Trang public thiếu header CSP | Ở endpoint nào, cấu hình hiện có và tác động có phù hợp chính sách? |
| A5 | Request có URL do client nhập tạo callback vào receiver lab | Callback do ứng dụng hay dịch vụ trung gian; đã chứng minh điều gì? |
| A6 | Job ZAP hết thời gian, không có alert | Đây là no finding hợp lệ hay scan failure? |

**Yêu cầu:**

1. Gán trạng thái ban đầu E0–E4 cho từng mục và giải thích vì sao.
2. Chọn request đối chứng và yếu tố duy nhất cần thay đổi khi kiểm chứng A1, A2 và A3.
3. Nêu **bằng chứng tối thiểu** để có thể kết luận A3 là BOLA mà không truy cập dữ liệu thật.
4. Với A5, viết kết luận giới hạn đúng mức về tương tác mạng, tránh suy ra đã truy cập bí mật nội bộ.
5. Giải thích tại sao A4 có thể là thiếu cấu hình đã xác minh nhưng chưa cần tạo một chuỗi khai thác độc hại.
6. Với A6, thiết kế cách CI báo lỗi và thu thập lý do scanner không hoàn thành.
7. Chọn một mục và tạo bản báo cáo theo ba cột **observed / inference / verified**, có owner, build, scope và regression test.

### Gợi ý đáp án

- **A1:** thường E1 lúc ban đầu. Cần xem output context, cách encoding và hành vi trình duyệt trong lab để nâng mức chứng cứ.
- **A2:** E1; HTTP 500 chỉ là tín hiệu. Đối chứng với input hợp lệ, xem log và code/SQL binding ở lab; chưa thể tự gọi SQL injection.
- **A3:** status 200 đơn độc chỉ E1/E2. Nếu token B hợp lệ, fixture của A có quyền sở hữu rõ, body trả dữ liệu riêng của A và điều này trái policy thì có thể ghi **confirmed BOLA**.
- **A4:** header vắng mặt có thể xác minh bằng response. Risk và khuyến nghị cấu hình phải xét ngữ cảnh; không suy ra XSS khai thác thành công.
- **A5:** callback có thể xác minh **một tương tác outbound** nếu trace nguồn đúng; chưa chứng minh đọc mạng nội bộ hay lấy bí mật.
- **A6:** **E0 — Scan failure** nếu job không hoàn thành; không được coi là “0 finding”.

**Tiêu chí hoàn thành:** sinh viên không đánh đồng phản hồi bất thường với khai thác thành công, biết đặt giả thuyết có thể bác bỏ, kiểm chứng bằng dữ liệu giả và báo cáo cả **điều đã được xác minh lẫn điều chưa đủ chứng cứ**.

## 16. Câu hỏi tự đánh giá

**Câu 1.** ZAP đánh dấu confidence cao và có evidence là một đoạn HTML chứa marker. Có thể lập tức kết luận confirmed XSS không?

**Câu 2.** API trả HTTP 500 sau một request khác thường. Vì sao đó chưa phải bằng chứng SQL injection?

**Câu 3.** User B nhận status 200 khi gọi đơn của A, nhưng body là thông báo “Not permitted”. Có thể xác nhận BOLA không?

**Câu 4.** Một callback được ghi ở receiver lab. Nó chứng minh điều gì và chưa chứng minh điều gì về SSRF?

**Câu 5.** Vì sao nên giữ hai chiều **confidence** và **severity/risk** độc lập?

**Câu 6.** Một scanner không có alert vì không đăng nhập được. Nên ghi “scan passed” hay “coverage gap”?

**Câu 7.** Sau bản sửa, ZAP không còn alert nhưng endpoint cũng bị loại khỏi scope. Có thể kết luận đã khắc phục không?

**Câu 8.** Một lỗ hổng đã được xác nhận trong lab với dữ liệu giả có thể được dùng để suy ra mọi user và mọi môi trường đều bị ảnh hưởng không?

**Đáp án gợi ý:**

1. Không. Evidence dạng marker là tín hiệu phản xạ; cần chứng minh thực thi JavaScript ngoài ý muốn hoặc điều kiện bảo mật tương ứng trong ngữ cảnh.
2. HTTP 500 có nhiều nguyên nhân; phải kiểm tra đối chứng và cơ chế tạo SQL để chứng minh dữ liệu can thiệp cú pháp truy vấn.
3. Không. Status 200 có thể mang lỗi nghiệp vụ; điều quyết định là B có nhận dữ liệu ngoài quyền hay không.
4. Có thể chứng minh một tương tác outbound sau khi đối chiếu nguồn; chưa chứng minh đọc bí mật hay vượt mọi giới hạn mạng.
5. Độ chắc chắn nói về tính đúng của phát hiện; mức rủi ro nói về tác động và điều kiện khai thác. Hai chiều có thể khác nhau.
6. Ghi **untested/coverage gap** hoặc scanner failure tùy nguyên nhân; không coi không có alert là an toàn.
7. Không. Phải chạy lại phép kiểm tra tương đương trên cùng bề mặt và vai trò; mất coverage không chứng minh sửa lỗi.
8. Không. Có thể xác nhận lỗi trong điều kiện đã đo, sau đó cần đánh giá riêng phạm vi triển khai, quyền, dữ liệu và cấu hình.

**Ghi nhớ:** DAST bắt đầu bằng **tín hiệu từ phản hồi**, còn **bằng chứng khai thác** phải thể hiện một thuộc tính bảo mật bị vi phạm qua kiểm thử hợp lệ, có đối chứng, điều kiện rõ ràng và tác động giới hạn. Đọc alert ZAP theo **risk + confidence + evidence**, đối chiếu Semgrep/CodeQL để hiểu cơ chế, xác minh an toàn và lưu cả giới hạn coverage. Trong CI/CD, chỉ coi kiểm tra hoàn thành khi biết rõ **đã quan sát gì, đã chứng minh gì và còn gì chưa được thử**.
