# Phân biệt phạm vi mã nguồn của SAST với bề mặt chạy thực tế của DAST

Trong DevSecOps, một báo cáo **SAST không có cảnh báo** không chứng minh ứng dụng đang chạy an toàn. Tương tự, **DAST quét thành công một URL** không chứng minh toàn bộ mã nguồn đã được kiểm thử. Hai kỹ thuật nhìn vào cùng một hệ thống qua hai ranh giới khác nhau:

- **SAST (Static Application Security Testing)** khảo sát *mã hoặc biểu diễn mã có trong phạm vi phân tích*: tệp được đưa vào, ngôn ngữ được hỗ trợ, đường dữ liệu, điểm gọi hàm và quy tắc phát hiện.
- **DAST (Dynamic Application Security Testing)** khảo sát *bề mặt có thể tương tác của một bản triển khai cụ thể*: URL, endpoint, phương thức HTTP, vai trò người dùng, phiên đăng nhập, cấu hình hạ tầng, cờ tính năng và trạng thái dữ liệu trong thời gian quét.

Sự khác biệt này quyết định **công cụ có cơ hội nhìn thấy lỗ hổng hay không**. Phạm vi quét không đồng nghĩa độ bao phủ đầy đủ, và một lỗ hổng có thể nằm trong phạm vi của cả hai kỹ thuật nhưng chỉ được một kỹ thuật phát hiện do giới hạn phân tích hoặc giới hạn kịch bản kiểm thử.

## 1. Hai kiểu ranh giới kiểm thử

### 1.1. Phạm vi SAST: những gì có thể phân tích từ mã

Đối với một lượt SAST, hãy trả lời:

1. **Nguồn mã nào được đưa vào?** Repository nào, commit nào, thư mục nào, tệp nào; có xét monorepo, submodule, mã sinh tự động, template, mã test và IaC không?
2. **Công cụ hiểu những gì?** Ngôn ngữ, framework, cú pháp, quy tắc và khả năng phân tích liên hàm/liên tệp; với công cụ cần build, cơ sở dữ liệu phân tích có chứa đúng đơn vị mã được biên dịch không?
3. **Kiểu lỗi nào được tìm?** SQL injection, command injection, XSS, xử lý dữ liệu không an toàn, mẫu mật mã yếu… Quy tắc nào bật/tắt, ngưỡng nào được đặt?
4. **Đầu vào và đường thực thi được mô hình hóa ra sao?** Công cụ có biết tham số HTTP là nguồn dữ liệu không tin cậy, hàm gọi truy vấn là vị trí nguy hiểm và thao tác làm sạch dữ liệu là hợp lệ không?

**SAST có thể phát hiện mẫu nguy hiểm trong code chưa được triển khai**, code chỉ chạy theo lịch, nhánh xử lý đang tắt bằng feature flag hoặc code chỉ được gọi nội bộ — miễn chúng nằm trong phạm vi phân tích và công cụ có quy tắc phù hợp. Điều này tạo ưu thế phát hiện sớm, nhưng cũng có thể báo lỗi tại nhánh không thể chạm tới trong cấu hình sản phẩm hiện tại.

Ngược lại, SAST không tự thấy mọi hành vi do **reverse proxy, CDN, WAF, header được thêm/xóa khi chạy, quyền trên cloud, dữ liệu sản xuất, cấu hình runtime và kết nối với dịch vụ ngoài** tạo ra. Một số cấu hình hạ tầng có thể được kiểm bằng công cụ phân tích IaC hoặc rule riêng nếu các tệp ấy được đưa vào phạm vi, nhưng đó là một phạm vi đầu vào cần khai báo rõ; không nên mặc định một lượt SAST mã ứng dụng đã kiểm tra toàn bộ hạ tầng.

### 1.2. Phạm vi DAST: những gì có thể tiếp cận và kích hoạt khi chạy

Đối với một lượt DAST, hãy trả lời:

1. **Bản triển khai nào đang bị quét?** Staging, production hoặc một môi trường tạm thời; phiên bản code, image, cấu hình và feature flag là gì?
2. **Điểm vào nào tiếp cận được?** Host, subdomain, đường dẫn, route, HTTP method, GraphQL operation, WebSocket/API nếu công cụ hỗ trợ và được cấu hình; có qua gateway hoặc proxy không?
3. **Danh tính nào được dùng?** Không đăng nhập, người dùng thường, người quản trị, người thuộc tenant khác; cách tạo/duy trì session, CSRF token và MFA ra sao?
4. **Hành vi nào có thể kích hoạt?** Tính năng đã bật, dữ liệu thử nghiệm, workflow nhiều bước, điều kiện lỗi, hạn mức và ràng buộc bảo vệ hệ thống.
5. **Giới hạn vận hành nào được áp dụng?** Phạm vi được phép, giới hạn request/tải, những thao tác có thể thay đổi dữ liệu và những host phải loại trừ.

**DAST quan sát hệ thống đã được ghép từ mã, framework, dịch vụ phụ trợ và hạ tầng.** Do đó, nó có thể phát hiện lỗi xuất hiện khi triển khai như header cookie thiếu thuộc tính phù hợp, cấu hình CORS không an toàn hoặc điểm cuối mở ngoài dự kiến. Tuy nhiên, nếu một route chưa được khám phá, một vai trò không đăng nhập được hoặc một workflow chưa được chạy qua, DAST có thể không nhìn thấy phần đó.

Một ứng dụng không có lỗ hổng trong các request đã kiểm tra **không đồng nghĩa** các request khác hoặc môi trường khác cũng không có lỗ hổng.

### 1.3. Minh họa hai phạm vi

```mermaid
flowchart TB
    subgraph S["Phạm vi SAST: mã được phân tích"]
        A["Repository / commit"]
        B["Mã backend, frontend, thư viện nội bộ"]
        C["Quy tắc, ngôn ngữ và mô hình luồng dữ liệu"]
        A --> B --> C
    end
    subgraph R["Bản triển khai và bề mặt chạy"]
        D["Artifact + dependency + cấu hình"]
        E["Gateway / ingress / reverse proxy"]
        F["API, trang web và workflow"]
        G["Vai trò, phiên và dữ liệu"]
        D --> E --> F --> G
    end
    C -. "Phát hiện đường mã khả nghi" .-> D
    subgraph T["Phạm vi DAST: tương tác quan sát được"]
        H["Mục tiêu / host được phép"]
        I["Crawl, API schema, HTTP requests"]
        J["Phản hồi và bằng chứng thực thi"]
        H --> I --> J
    end
    E --> H
    F -. "Chỉ những đường được chạm tới" .-> I
    G -. "Quyền và trạng thái quyết định đường đi" .-> I
```

SAST chủ yếu trả lời: **“Có gì bất thường trong phần mã ta đã phân tích?”** DAST chủ yếu trả lời: **“Bản triển khai này đã biểu lộ điều gì khi ta gửi những tương tác này?”** Hai câu hỏi liên quan nhưng không thay thế nhau.

## 2. Phạm vi SAST: từ repository đến đoạn mã được thấy

Giả sử hệ thống bán hàng gồm nhiều thành phần:

```text
commerce/
├── services/
│   ├── catalog-api/       # Python: tìm kiếm sản phẩm
│   ├── order-api/         # Java: đơn hàng, phân quyền
│   └── notification/      # Node.js: công việc nền
├── web/                   # TypeScript: giao diện trình duyệt
├── packages/shared/       # Thư viện nội bộ
├── generated/             # Mã được sinh ra
├── infra/                 # IaC, cấu hình triển khai
└── docs/
```

Một pipeline chỉ chạy Semgrep trong `services/catalog-api` có thể đưa ra kết quả hữu ích cho service đó, nhưng **chưa kiểm tra** `order-api`, `notification` hay `web`. Cũng cần kiểm tra file ignore, quy tắc chọn đường dẫn, ngôn ngữ có được hỗ trợ và cách CI checkout mã. Việc pipeline in chữ `PASS` không đồng nghĩa mọi thư mục đều được phân tích.

### 2.1. Những lớp phạm vi cần ghi rõ

| Lớp | Ví dụ câu hỏi | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Repository và revision** | Quét đúng commit của pull request hay chỉ quét nhánh mặc định hôm qua? | Báo cáo không phản ánh mã đang review |
| **Đường dẫn** | Có quét đủ các service, package nội bộ và source ngoài thư mục `src` không? | Mã dễ bị tấn công nằm ngoài tập tệp quét |
| **Ngôn ngữ và framework** | Rule hỗ trợ Java, Python, TypeScript và framework đang dùng đến mức nào? | Không hiểu nguồn dữ liệu, sink hoặc sanitizer đặc thù |
| **Mã được sinh/biên dịch** | Có cần phân tích generated code, source đã được biến đổi hoặc mã được build theo feature/profile không? | Mã chạy thực tế khác tập mã phân tích |
| **Cấu hình quy tắc** | Có bật phân tích taint/dataflow, rule bảo mật cần thiết và exclude phù hợp không? | Tệp có được đọc nhưng loại lỗi cần tìm không được kiểm |
| **Ngữ cảnh liên hàm** | Dữ liệu đi qua thư viện chung, callback, reflection hoặc RPC có được theo dõi không? | Đường từ đầu vào đến thao tác nguy hiểm bị đứt |
| **Đơn vị phân tích của công cụ** | CodeQL có tạo database đầy đủ cho đúng ngôn ngữ/target build không? | Thiếu một phần code đã tham gia sản phẩm |

Lưu ý: SAST **không nhất thiết chỉ đọc văn bản source nguyên gốc**. Tùy công cụ, nó có thể phân tích AST, biểu diễn trung gian hoặc mã biên dịch. Điểm cốt lõi vẫn là **phần chương trình mà công cụ thực sự nạp và hiểu**, không phải toàn bộ file nằm đâu đó trong repository.

### 2.2. Phạm vi “đã đọc tệp” khác với phạm vi “đã tìm được lỗi”

Cho đoạn Python sau:

```python
# Ví dụ cố ý chứa mẫu rủi ro để minh họa.
def search_products(conn, keyword):
    query = "SELECT * FROM products WHERE name LIKE '%" + keyword + "%'"
    return conn.execute(query).fetchall()
```

Nếu file chứa đoạn này được đưa vào SAST, công cụ **có thể** phát hiện dữ liệu đầu vào tham gia tạo câu SQL, tùy rule và khả năng phân tích. Ngay cả khi công cụ không cảnh báo, vẫn cần hỏi:

- File có thực sự được quét và không nằm trong tập exclude không?
- Ngôn ngữ và phiên bản cú pháp có được hỗ trợ không?
- Quy tắc phát hiện SQL injection có bật không?
- Công cụ có nhận diện `conn.execute` là một sink nguy hiểm không?
- Có phải công cụ chỉ chạy ở chế độ kiểm tra mẫu đơn giản, không theo dõi luồng dữ liệu?

Bản sửa đúng hướng là truy vấn tham số hóa, ví dụ với driver hỗ trợ placeholder `?`:

```python
def search_products(conn, keyword):
    query = "SELECT * FROM products WHERE name LIKE ?"
    return conn.execute(query, ("%" + keyword + "%",)).fetchall()
```

Kết luận: **Không có finding** có thể do mã không lỗi, mã không được quét, rule không phù hợp hoặc công cụ bỏ sót. Kết quả SAST phải được hiểu cùng metadata phạm vi.

## 3. Phạm vi DAST: từ host đến hành trình người dùng

Một ứng dụng web khi chạy có thể bao gồm web server, ingress, identity provider, API gateway, service mesh, cache, database, CDN và nhiều service. DAST quan sát **bề mặt có thể gọi tới**, chịu ảnh hưởng bởi routing và quyền truy cập thực tế.

Với ví dụ commerce, giả sử staging dùng các đường truy cập:

| Bề mặt chạy | Đường tiếp cận | Điều kiện kiểm thử | Công cụ có thể bỏ sót khi |
| --- | --- | --- | --- |
| Trang tìm sản phẩm | `GET /shop/search?q=...` | Có route và dữ liệu sản phẩm | Chỉ quét homepage, không crawl hoặc không có URL trong danh sách |
| API đơn hàng | `GET /api/orders/{id}` | Đăng nhập; tài khoản có đơn hàng mẫu | Không có session hoặc không thử nhiều tài khoản |
| Giao diện quản trị | `/admin/*` | Vai trò admin được phép dùng trong kiểm thử | Chỉ chạy với người dùng thường |
| API nhận webhook | `POST /integrations/payment/callback` | Nguồn gọi, định dạng và chữ ký phù hợp theo quy trình test | Scanner chỉ gửi GET, không có request body hợp lệ |
| Chức năng sau feature flag | `POST /api/returns` | Flag bật và dữ liệu đơn có thể hoàn trả | Môi trường quét tắt tính năng |
| Tác vụ nền | Worker xử lý message từ queue | Harness hoặc luồng nhập message được kiểm soát | Quét HTTP không kích hoạt được worker |
| Domain phụ | `https://files.staging.example.test` | Host được phép và đã khai báo trong scope | Scope chỉ liệt kê host chính |

Các địa chỉ, route và tên host trên chỉ là **ví dụ**, không đại diện cho hệ thống thật. Đặc biệt với endpoint có tác dụng phụ, phải dùng môi trường và dữ liệu thử nghiệm được cho phép.

### 3.1. Có endpoint không có nghĩa là đã kiểm được endpoint

DAST thường phải qua một chuỗi điều kiện:

```mermaid
flowchart LR
    A["Host nằm trong scope"] --> B["Kết nối được"]
    B --> C["Khám phá đúng URL và HTTP method"]
    C --> D["Được xác thực, có đúng vai trò"]
    D --> E["Có dữ liệu và trạng thái cần thiết"]
    E --> F["Thực thi kịch bản / payload phù hợp"]
    F --> G["Quan sát phản hồi và xác minh"]
```

Mỗi bước thất bại đều tạo **khoảng trống độ bao phủ**:

- Một scanner chỉ crawl từ trang chủ có thể không tìm thấy endpoint API không được liên kết qua HTML.
- API trả `401 Unauthorized` hoặc `403 Forbidden` chưa được kiểm thử chức năng phía sau, dù request đã được gửi.
- Một luồng trả hàng chỉ hoạt động với đơn ở trạng thái `DELIVERED` sẽ không được kiểm tra đầy đủ nếu tài khoản test không có đơn như vậy.
- Việc gọi endpoint bằng GET không có nghĩa POST/PUT/PATCH/DELETE của endpoint ấy được đánh giá.
- Có phản hồi HTTP 200 không chứng minh kiểm tra phân quyền đúng; cần thử với dữ liệu của nhiều danh tính và so sánh hành vi.

Do đó, cần lập danh mục theo tổ hợp **host + method + route + vai trò + kịch bản**, không chỉ đếm số URL crawl được.

### 3.2. Bề mặt chạy không luôn trùng đường dẫn code

Ví dụ, ingress ánh xạ:

```text
Bên ngoài: https://staging.example.test/api/v2/orders/42
                       |
                  API Gateway
                       |
Bên trong: http://order-api:8080/orders/42
                       |
               controller + service + database
```

SAST có thể phân tích controller trong `services/order-api` mà không biết URL bên ngoài có prefix `/api/v2` nếu ánh xạ đó nằm ở cấu hình triển khai khác. Ngược lại, DAST thấy endpoint ngoài qua gateway nhưng có thể không biết handler nào đã xử lý request. Gateway có thể thêm/bỏ header, chuyển hướng, áp dụng xác thực, rate limit hoặc rewrite đường dẫn. Đây là lý do cần **bản đồ đối chiếu route triển khai với mã xử lý**, nhất là khi triage phát hiện.

### 3.3. Bề mặt còn phụ thuộc cấu hình và dữ liệu tại thời điểm kiểm thử

Hai môi trường chạy cùng một commit có thể tạo ra bề mặt khác nhau:

| Khía cạnh | Staging | Production | Hệ quả |
| --- | --- | --- | --- |
| Feature flag | Tính năng mới đang bật | Chưa bật | DAST staging có thể thấy chức năng production chưa phơi lộ |
| Reverse proxy | Route debug đã vô hiệu hóa | Đường debug cấu hình sai và đang mở | DAST staging sạch không đại diện chính xác cho production |
| Role test | Có user thường | Có user, admin, service account | Không thể suy từ một role ra toàn bộ phân quyền |
| Seed data | Ít trạng thái đơn hàng | Nhiều trạng thái nghiệp vụ | Kịch bản chỉ chạy được trên một tập dữ liệu con |
| Header/cookie | Cấu hình bảo mật riêng | Chính sách CDN/proxy khác | Lỗ hổng runtime có thể khác dù source giống nhau |

Khi chuyển kết luận từ staging sang production, cần kiểm tra **mức tương đồng cấu hình và bề mặt**, không chỉ khớp hash commit.

## 4. Đặt SAST và DAST cạnh cùng một lỗ hổng

Giả sử API đơn hàng có handler sau:

```python
# Ví dụ minh họa: ứng dụng có xác thực nhưng thiếu kiểm tra quyền sở hữu.
@app.get("/orders/{order_id}")
def get_order(order_id: int, user=Depends(get_current_user)):
    return order_repository.find_by_id(order_id)
```

Giả định người dùng A không được phép xem đơn hàng của người dùng B.

**Ở góc nhìn SAST:**
- Mã nằm trong repository đã quét nên công cụ có thể khảo sát handler.
- Một rule phân quyền chuyên biệt có thể chỉ ra code đọc đối tượng theo ID mà thiếu kiểm tra quyền; **không bảo đảm** mọi bộ rule SAST thông thường phát hiện được BOLA/IDOR.
- Người review cần truy vết `find_by_id`, các dependency và middleware: quyền có được kiểm tra ở lớp khác không?
- Nếu file handler bị exclude hoặc framework không được mô hình hóa, SAST có thể không tạo finding.

**Ở góc nhìn DAST:**
- Request cần đi qua gateway, xác thực và routing đến handler.
- Người kiểm thử cần có tài khoản A, B và ít nhất một đơn thuộc B. Sau đó gửi request từ A tới ID đơn của B trong phạm vi được phép.
- Nếu API trả dữ liệu đơn B cho A, đây là bằng chứng hành vi sai phân quyền trên **bản triển khai đang kiểm thử**.
- Một lượt scanner tự động chỉ dùng tài khoản A và không có dữ liệu đối chiếu B có thể bỏ sót hoàn toàn.

Hướng khắc phục là kiểm tra quyền phía server, chẳng hạn chọn đơn theo **ID và owner/tenant được phép**, hoặc áp dụng chính sách phân quyền tập trung trước khi trả dữ liệu. Sau sửa cần có regression test cho A→A, A→B, B→A và vai trò đặc biệt được phép, nếu có.

Tình huống này cho thấy câu hỏi “đã chạy SAST và DAST chưa?” chưa đủ. Cần hỏi **“SAST đã thấy handler chưa, DAST đã gọi đúng endpoint trong vai trò và trạng thái phù hợp chưa?”**

## 5. Lập bản đồ phạm vi trước khi chạy công cụ

Cách thực hành hiệu quả là lập hai bản kiểm kê độc lập rồi đối chiếu:

**Bản đồ mã nguồn cho SAST**

| Mục | Ví dụ ghi nhận |
| --- | --- |
| Revision | Commit SHA của bản đang review |
| Module | `services/order-api`, `services/catalog-api`, `web` |
| Ngôn ngữ | Java, Python, TypeScript |
| Công cụ | Semgrep với rule đã chọn; CodeQL cho các ngôn ngữ/build được hỗ trợ |
| Tập exclude | Thư mục dependency tải ngoài, build output, ví dụ mẫu; lý do loại trừ |
| Kết quả coverage | Số/tập tệp phân tích, module bị bỏ qua, rule không áp dụng được, lỗi phân tích |

**Bản đồ bề mặt chạy cho DAST**

| Mục | Ví dụ ghi nhận |
| --- | --- |
| Môi trường | Staging với deployment ID và image digest |
| Host được phép | `https://staging.example.test` |
| Endpoint | API contract/OpenAPI, route phát hiện qua crawl, route gateway |
| Quyền | Anonymous, buyer A, buyer B, admin |
| Trạng thái dữ liệu | Đơn chờ xử lý, đơn đã giao, đơn của tenant khác |
| Phương thức/quy trình | GET/POST theo OpenAPI, workflow checkout, refund, upload |
| Kết quả coverage | Route-method-role đã chạy, bị chặn 401/403, lỗi session, những route chưa kiểm tra |

Sau đó ghép **mã ↔ deployment ↔ route ↔ vai trò**:

| Mã phụ trách | Đường chạy dự kiến | SAST | DAST | Khoảng trống còn lại |
| --- | --- | --- | --- | --- |
| `catalog-api/search.py` | `GET /shop/search` | Đã quét với rule phù hợp | Đã thử query với dữ liệu mẫu | Cần kiểm tra trường hợp tìm kiếm nâng cao |
| `order-api/OrderController.java` | `GET /api/v2/orders/{id}` | Đã quét | Mới chạy buyer A | Thiếu buyer B và đối chiếu phân quyền |
| `notification/worker.js` | Queue consumer | Đã quét | Không có bề mặt HTTP trực tiếp | Cần test message/queue qua harness |
| Cấu hình gateway | Route/headers của `/admin/*` | Chưa có phân tích cấu hình | Đã truy cập với anonymous | Chưa thử vai trò admin; cần đánh giá cấu hình gateway |

Đây là ví dụ kiểm kê giả định. Trong hệ thống thật, đánh dấu `đã quét` phải được hỗ trợ bằng **artifact báo cáo và metadata run**, không chỉ bằng trạng thái job CI màu xanh.

### 5.1. Chọn điểm nối giữa hai bản đồ

Dùng những mối liên hệ sau để lần lỗi:

1. **Từ SAST sang DAST:** finding → file/hàm → route hoặc event kích hoạt → deployment chứa phiên bản code đó → tài khoản/dữ liệu kiểm thử → request tái hiện.
2. **Từ DAST sang SAST:** host/method/path → gateway rewrite → backend service → handler/route → commit và source file → phân tích luồng dữ liệu và sửa lỗi.
3. **Từ build sang cả hai:** commit SHA, image digest, cấu hình deploy và danh sách dependency giúp bảo đảm kiểm thử thực sự nói về cùng một phiên bản.
4. **Với chức năng phi HTTP:** SAST vẫn có thể phân tích code worker, nhưng DAST web scanner không phải công cụ bao phủ thích hợp; cần kiểm thử động qua message, job runner hoặc giao diện tương ứng.

SAST, DAST và kiểm thử tích hợp có thể cùng cung cấp bằng chứng cho một lỗ hổng; cần giữ rõ **nguồn bằng chứng và giới hạn** của từng nguồn.

## 6. Thiết lập công cụ theo phạm vi định trước

### 6.1. Semgrep: chỉ rõ nguồn quét và rule

Ví dụ quét thư mục service trong repository:

```bash
semgrep scan --config auto --json --output semgrep-order.json services/order-api
```

Khi đọc kết quả và log, cần kiểm tra phạm vi đường dẫn, tệp bị bỏ qua, số lượng rule áp dụng và lỗi phân tích. `--config auto` giúp bắt đầu nhanh nhưng không bảo đảm rule nào cũng thích hợp cho ngôn ngữ, framework hay chính sách bảo mật của dự án. Với monorepo, chỉ định `services/order-api` sẽ không bao phủ các module khác.

Có thể mở rộng bằng các rule do đội phát triển chọn, ví dụ:

```bash
semgrep scan --config ./security/semgrep-rules.yml \
  --json --output semgrep-report.json .
```

Tệp rule ở ví dụ là đường dẫn minh họa; phải tồn tại trước khi chạy. Tránh dùng `--exclude` quá rộng khiến code sản phẩm bị loại ngoài ý muốn. Nếu có cấu hình ignore, cần ghi nhận các đường dẫn bị bỏ qua.

### 6.2. CodeQL: database phải phản ánh đúng mã/build

CodeQL phân tích cơ sở dữ liệu được tạo cho ngôn ngữ và phiên bản mã được chọn. Ví dụ với dự án Python:

```bash
codeql database create ./codeql-db \
  --language=python \
  --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Đối với dự án biên dịch, cách tạo database có thể cần theo dõi đúng lệnh build hoặc chọn chế độ build phù hợp; phải xác minh số tệp và module đi vào database. Một database tạo từ nhánh, build profile hoặc source root khác không thể đại diện cho toàn bộ sản phẩm. Chỉ xuất được SARIF không đồng nghĩa trích xuất mã đã đầy đủ.

### 6.3. OWASP ZAP: host mục tiêu chỉ là điểm khởi đầu

Ví dụ baseline scan **thụ động** trên một staging đã được cho phép:

```bash
zap-baseline.py -t https://staging.example.test -J zap-baseline.json
```

Bản baseline quét với cấu hình mặc định thường tập trung vào crawl và passive scanning; nó không xác minh mọi lỗ hổng đòi hỏi tương tác chủ động. Những route chỉ xuất hiện khi đăng nhập hoặc chỉ được mô tả trong OpenAPI có thể cần nhập API definition, cấu hình context, session management và xác thực riêng.

Với những ứng dụng có đăng nhập, định nghĩa một **bảng kịch bản** trước khi scan:

| Kịch bản | Tài khoản | Đường | Hành vi kỳ vọng |
| --- | --- | --- | --- |
| Truy cập công khai | Anonymous | `GET /shop/search` | Đọc dữ liệu công khai hợp lệ |
| Đọc đơn của chính mình | Buyer A | `GET /api/v2/orders/A1` | 200, trả đơn A1 |
| Đọc đơn người khác | Buyer A | `GET /api/v2/orders/B1` | 403 hoặc 404 tùy thiết kế; không rò rỉ nội dung |
| Quản lý đơn | Admin kiểm thử | `GET /admin/orders` | Hành vi đúng theo quyền admin |
| Truy cập quản trị trái quyền | Buyer A | `GET /admin/orders` | Bị từ chối |

**Không quét chủ động tùy tiện trên production.** Những request thử nghiệm có thể thay đổi trạng thái, gửi thông báo, tạo đơn, tác động dữ liệu hoặc gây tải. Chỉ dùng host, tài khoản, dữ liệu và cường độ kiểm thử đã được cho phép; với tình huống có tác dụng phụ cần có dữ liệu cô lập và cơ chế dọn dẹp.

### 6.4. Pipeline mẫu theo tư duy phạm vi

```yaml
# Pseudocode định hướng, không phải cấu hình đầy đủ của một CI cụ thể.
on_pull_request:
  sast:
    inputs: [commit_sha, service_source_paths, rule_set]
    outputs: [sast_report, analyzed_file_manifest]
  dependency_scan:
    inputs: [lockfiles, build_metadata]
    outputs: [sca_report]

on_staging_deploy:
  record_deployment:
    outputs: [image_digest, commit_sha, config_revision]
  dast:
    inputs: [approved_hosts, api_schema, test_roles, test_data]
    outputs: [dast_report, attempted_route_method_role_matrix]

on_security_review:
  reconcile_scope:
    inputs: [sast_report, analyzed_file_manifest, dast_report,
             deployment_identity, route_inventory]
    outputs: [confirmed_findings, coverage_gaps, owners]
```

Mẫu trên nhấn mạnh **đầu vào phạm vi và bằng chứng đầu ra**. Trong pipeline thật, cách đặt các biến, quản lý credential và lưu artifact phụ thuộc CI đang dùng. DAST chỉ nên chạy sau khi ứng dụng triển khai xong và đạt trạng thái sẵn sàng; báo cáo phải giữ thông tin deployment để phục vụ truy vết.

## 7. Những ngộ nhận thường gặp

| Khẳng định | Vì sao sai hoặc thiếu | Cách diễn giải đúng |
| --- | --- | --- |
| “SAST đã quét cả repo nên không cần DAST.” | Rủi ro có thể xuất hiện khi runtime, proxy, cấu hình và dữ liệu thực tế kết hợp. | SAST đánh giá code; DAST giúp xác minh hành vi của bản triển khai. |
| “DAST quét 100 URL nên bao phủ hết ứng dụng.” | Một URL có nhiều method, role và trạng thái; còn API không có đường dẫn từ trang chủ. | Đánh giá theo endpoint, method, role, workflow và điều kiện chạy. |
| “DAST không báo SQL injection nên SAST finding là sai.” | DAST có thể chưa chạm route, không có input phù hợp hoặc thiếu quyền. | Xác minh đường mã và tái hiện có kiểm soát trước khi kết luận. |
| “SAST báo lỗ hổng ở mã feature flag tắt nên cứ xóa cảnh báo.” | Cấu hình có thể thay đổi; mã có thể dùng trong luồng khác hoặc môi trường khác. | Xác minh reachability và chính sách xử lý, ghi rõ lý do nếu tạm hoãn. |
| “Cùng một commit nghĩa là phạm vi giống nhau.” | Cấu hình, image, build flags, secrets, dịch vụ phụ trợ và routing có thể khác. | Đối chiếu cả phiên bản build/deploy và runtime configuration. |
| “Crawl có HTTP 200 nghĩa là route đã được kiểm thử bảo mật.” | HTTP 200 chỉ cho thấy response; scanner có thể chưa kiểm được các quy tắc nghiệp vụ. | Chỉ tính bao phủ khi đã chạy kịch bản và kiểm tra kết quả phù hợp. |
| “CodeQL xuất SARIF là toàn bộ code đã được phân tích.” | Database có thể thiếu module, ngôn ngữ hoặc build target. | Kiểm tra log tạo database và inventory mã được trích xuất. |

## 8. Đo độ bao phủ mà không tạo cảm giác an toàn giả

Không có một tỷ lệ “coverage” duy nhất đo được toàn bộ bảo mật. Thay vào đó nên lưu một số chỉ báo có mẫu số rõ ràng:

**Đối với SAST**

- Tỷ lệ **module sản phẩm dự kiến** được quét thành công trong commit đang xét.
- Tỷ lệ **tệp đủ điều kiện** đã được công cụ nạp, phân theo ngôn ngữ.
- Những tệp/module nằm ngoài phạm vi, kèm lý do exclude.
- Danh sách rule hoặc loại lỗ hổng cần tìm, những phần ngôn ngữ/framework chưa được hỗ trợ.
- Tỷ lệ lượt quét có lỗi parser/build/extraction; có báo cáo nhưng thiếu dữ liệu không được tính là hoàn tất.

**Đối với DAST**

- Tỷ lệ **host/API operation dự kiến** đã được tiếp cận, theo phương thức và vai trò.
- Tỷ lệ **kịch bản nghiệp vụ ưu tiên** đã chạy tới trạng thái mong muốn.
- Những endpoint bị chặn xác thực, thiếu dữ liệu, không tìm thấy hoặc không hỗ trợ giao thức.
- Tỷ lệ route được đưa vào từ **đặc tả API** so với chỉ khám phá qua crawl.
- Phiên bản deployment, cấu hình, phiên quét và loại kiểm tra đã chạy: passive, active trong phạm vi cho phép hay kịch bản có xác thực.

Ví dụ một báo cáo tóm tắt đúng:

> SAST đã phân tích 3/4 service thuộc commit X; service Node.js còn thiếu vì cấu hình loại trừ. DAST trên staging deployment Y đã thực thi 42/50 tổ hợp route–method ưu tiên, trong đó 28 tổ hợp dùng vai trò người dùng thường; chưa có kịch bản admin và đa tenant. Không có lỗ hổng nghiêm trọng được xác nhận trong phần đã kiểm tra, nhưng hai khoảng trống vẫn cần được xử lý.

Báo cáo này minh bạch hơn “SAST PASS, DAST PASS, ứng dụng an toàn”.

## 9. Bài tập áp dụng

### Tình huống 1: Quét đúng repo, sai phiên bản

Pipeline SAST quét commit `abc123`, nhưng staging chạy image được build từ commit `def456`. DAST báo một endpoint lạ và SAST không có cảnh báo.

**Cách xử lý:** Xác minh source của image, so sánh code và cấu hình routing, chạy lại SAST trên revision tạo ra artifact hoặc xác định rõ giới hạn kết luận. Không lấy báo cáo SAST của `abc123` để chứng minh an toàn cho `def456`.

### Tình huống 2: Có route nhưng chưa có quyền

ZAP crawl được `/admin` nhưng nhận 403. Nhóm vận hành ghi “đã kiểm thử admin”.

**Cách xử lý:** Ghi nhận 403 là bằng chứng kiểm tra anonymous/role hiện tại không được vào admin. Để đánh giá chức năng bên trong, cần một phiên admin kiểm thử được cấp phép, dữ liệu phù hợp và kịch bản cụ thể. Vẫn giữ kịch bản người dùng thường truy cập trái phép để kiểm tra phân quyền.

### Tình huống 3: Lỗi trong worker xử lý queue

Semgrep phát hiện một nhánh thực thi lệnh hệ điều hành với dữ liệu đến từ nội dung message. ZAP quét toàn bộ host HTTP nhưng không báo lỗi.

**Cách xử lý:** Đây không phải mâu thuẫn. Worker không có endpoint HTTP tương ứng. Cần xác minh đường luồng dữ liệu trong code và kiểm thử động qua queue/message bằng dữ liệu test đã được phép, đồng thời khắc phục thao tác xử lý đầu vào nguy hiểm.

### Tình huống 4: Lỗ hổng chỉ xảy ra khi chạy

DAST nhận thấy cookie phiên thiếu thuộc tính bảo vệ cần thiết trên domain production; SAST không có finding ở source backend.

**Cách xử lý:** Kiểm tra nơi cookie được phát hành hoặc biến đổi: ứng dụng, middleware, reverse proxy, load balancer/CDN. Sửa cấu hình ở tầng thực sự chịu trách nhiệm, triển khai lại và xác minh bằng HTTP response. Không ép một rule SAST mã nguồn phải phát hiện mọi cấu hình runtime.

### Tình huống 5: Có báo cáo nhưng thiếu một service

Một monorepo gồm bốn service. SAST được gọi bằng lệnh trỏ tới `services/api` và tạo file JSON hợp lệ. Nhóm ghi “toàn bộ monorepo đã quét”.

**Cách xử lý:** So sánh danh mục service với đầu vào quét, điều chỉnh phạm vi hoặc tách job theo ngôn ngữ/service, xác minh log phân tích thành công và lưu danh mục đường dẫn được xử lý làm bằng chứng.

## 10. Checklist khi review một lượt quét

| Kiểm tra | SAST | DAST |
| --- | --- | --- |
| Định danh phiên bản | Commit SHA, source root, rule set | Image digest/deployment, cấu hình, thời điểm |
| Định danh mục tiêu | Module, tệp, ngôn ngữ, build target | Host, route, method, vai trò, dữ liệu |
| Kiểm tra loại trừ | Ignore/exclude, parser/build failure | Out-of-scope host, 401/403, route không crawl được |
| Kiểm tra tính phù hợp | Rule/dataflow có hiểu framework? | Scanner có auth/session/API schema và workflow? |
| Bằng chứng finding | File, dòng, source–sink, điều kiện | Request/response, phiên, hành vi và kết quả |
| Bằng chứng hoàn tất | Log, số tệp/module đã phân tích | Các kịch bản đã thực thi, lỗi kết nối/đăng nhập |
| Giới hạn kết luận | Chỉ loại lỗi và mã được phân tích | Chỉ bề mặt và trạng thái runtime đã truy cập |

### Ghi nhớ

- **Ranh giới SAST là tập mã được phân tích cùng khả năng hiểu mã và bộ quy tắc.** Có source trong repository chưa đủ để nói source ấy đã được quét hiệu quả.
- **Ranh giới DAST là bề mặt của một bản triển khai cụ thể mà scanner có thể kích hoạt.** Có URL trong báo cáo chưa đủ để nói các hành vi phía sau đã được kiểm tra.
- **Một hệ thống có thể có mã nguy hiểm chưa lộ ra runtime, hoặc hành vi runtime không an toàn mà SAST mã ứng dụng không thấy.**
- **Độ bao phủ cần được đối chiếu bằng inventory mã, route, method, role, workflow, commit và deployment.** Khi hai bản đồ không khớp, hãy ghi nhận khoảng trống và bổ sung phép kiểm tra phù hợp.
- **Semgrep, CodeQL và ZAP hỗ trợ các góc nhìn khác nhau trong CI/CD.** Kết quả chỉ có ý nghĩa khi phạm vi quét, giới hạn công cụ và bằng chứng xác minh được ghi rõ.
