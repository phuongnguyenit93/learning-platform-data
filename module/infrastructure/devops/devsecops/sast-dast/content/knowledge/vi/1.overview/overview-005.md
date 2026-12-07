# So sánh SAST và DAST về đầu vào, thời điểm chạy và loại bằng chứng

Trong DevSecOps, **SAST (Static Application Security Testing)** và **DAST (Dynamic Application Security Testing)** trả lời hai câu hỏi bổ sung cho nhau:

- **SAST:** “Nhìn vào mã và luồng dữ liệu, điều gì *có thể* tạo ra lỗ hổng?”
- **DAST:** “Khi ứng dụng thực sự chạy, hành vi hoặc phản hồi nào cho thấy một rủi ro bảo mật *đang biểu hiện*?”

Khác biệt quan trọng nhất không nằm ở tên công cụ, mà ở **đầu vào được phân tích**, **thời điểm có thể chạy** và **bằng chứng mà kết quả kiểm tra cung cấp**. Hiểu ba điểm này giúp chọn kỹ thuật đúng cho từng rủi ro, đọc cảnh báo chính xác và đưa Semgrep, CodeQL, OWASP ZAP vào CI/CD một cách có ích.

## 1. Bảng đối chiếu nhanh

| Khía cạnh | SAST – phân tích tĩnh | DAST – kiểm thử động |
|---|---|---|
| Đối tượng quan sát | Mã nguồn, cú pháp, cấu trúc chương trình, luồng dữ liệu; một số công cụ còn phân tích mã trung gian/bytecode | Ứng dụng đã triển khai, giao diện HTTP/API, yêu cầu và phản hồi mạng, hành vi khi chạy |
| Đầu vào tối thiểu | Mã hoặc hiện vật mà bộ phân tích hỗ trợ; tập quy tắc/truy vấn | URL/địa chỉ đích có thể truy cập và ứng dụng đang hoạt động |
| Ngữ cảnh hữu ích bổ sung | Ngôn ngữ, framework, cấu hình build, mã phụ thuộc nội bộ, mô hình source–sink | Tài khoản kiểm thử, phiên đăng nhập, API schema/OpenAPI, danh sách endpoint, dữ liệu thử nghiệm, proxy |
| Có cần khởi chạy ứng dụng? | Thông thường **không**; một số dạng phân tích cần build hoặc database mã | **Có**, vì phải gửi yêu cầu và quan sát phản hồi thực |
| Thời điểm sớm nhất | Khi có mã: trong IDE, commit, pull request, trước build/deploy | Sau khi ứng dụng hoặc bản preview đã chạy và truy cập được |
| Cách phát hiện | Đối chiếu mẫu mã, quan hệ dữ liệu, dataflow/taint, lời gọi API nguy hiểm | Gửi yêu cầu, thu thập phản hồi; có thể thăm dò thụ động hoặc chủ động trong phạm vi được phép |
| Bằng chứng chủ đạo | Vị trí file/dòng, quy tắc, đường đi dữ liệu từ đầu vào đến thao tác nhạy cảm | URL, phương thức, request/response, header, trạng thái HTTP, hành vi khác biệt có thể tái hiện |
| Điểm mạnh | Chỉ ra vị trí nên sửa trong mã; phát hiện đường đi rủi ro trước triển khai | Xác minh hành vi qua thành phần đang chạy, gồm server, middleware, proxy, cấu hình triển khai |
| Giới hạn đặc trưng | Cảnh báo có thể không khai thác được do điều kiện runtime; khó thấy cấu hình và hành vi sản xuất thực tế | Không tự biết dòng mã gây lỗi; chỉ thấy luồng có thể tiếp cận trong môi trường và quyền truy cập được cấp |
| Công cụ tiêu biểu | Semgrep, CodeQL | OWASP ZAP |
| Ví dụ kết quả | “Dữ liệu từ `req.query.id` được ghép vào câu SQL tại `users.js:18`” | “Endpoint `/api/users` phản hồi khác thường sau một yêu cầu thử nghiệm được phép” |

**Không đánh đồng “phát hiện” với “xác nhận khai thác”.** Kết quả SAST thường nêu một đường đi *tiềm ẩn* nguy hiểm. Kết quả DAST cho thấy một hành vi *quan sát được*, nhưng mức độ chứng minh vẫn tùy loại phép thử: thiếu header bảo mật có thể thấy trực tiếp; một lỗi SQL do đầu vào bất thường chưa tự nó chứng minh SQL injection khai thác được.

## 2. Đầu vào của mỗi kỹ thuật

### 2.1. SAST: cần mã và ngữ nghĩa của chương trình

Giả sử ứng dụng Node.js nhận một tham số từ HTTP rồi truy vấn cơ sở dữ liệu:

```javascript
// Ví dụ cố ý có lỗi, chỉ để học và kiểm thử trong môi trường cô lập.
app.get("/api/users/:id", async (req, res) => {
  const sql = "SELECT id, name FROM users WHERE id = " + req.params.id;
  const rows = await db.query(sql);
  res.json(rows);
});
```

Một bộ phân tích SAST có thể xem:

1. **Nguồn dữ liệu không tin cậy (source):** `req.params.id` do client cung cấp.
2. **Đường truyền dữ liệu (flow):** giá trị được nối chuỗi để xây dựng `sql`.
3. **Điểm sử dụng nhạy cảm (sink):** `db.query(sql)` thực thi câu truy vấn.
4. **Biện pháp bảo vệ:** có hay không cơ chế tham số hóa, kiểm tra kiểu hoặc xử lý phù hợp trước sink.

SAST có thể tạo cảnh báo theo hướng “nguy cơ SQL injection” ngay khi mã chưa triển khai. Công cụ chỉ tìm được luồng này nếu hỗ trợ ngôn ngữ, framework, thư viện và quy tắc/phân tích dataflow tương ứng; **không phải mọi SAST đều tự động hiểu mọi đường đi dữ liệu**.

Đầu vào SAST thường gồm:

- **Mã ứng dụng và mã nội bộ liên quan:** tệp nguồn, module, hàm xử lý dữ liệu và điểm gọi thư viện.
- **Quy tắc/truy vấn phân tích:** mẫu cần tìm, định nghĩa nguồn dữ liệu không tin cậy, sink và sanitizer.
- **Ngữ cảnh build khi cần:** một số cách chạy CodeQL hoặc phân tích ngôn ngữ biên dịch cần xây dựng cơ sở dữ liệu mã, đôi khi phải chạy build. Điều này **không đồng nghĩa** phải khởi động dịch vụ web.
- **Phạm vi scan:** thư mục, nhánh mã, file được bỏ qua, phiên bản quy tắc và cấu hình.

Không nên coi SAST là công cụ kiểm tra mọi loại rủi ro trong kho mã. **SCA** tập trung vào thành phần phụ thuộc và lỗ hổng đã biết; **secret scanning** tập trung vào khóa/token bị lộ. Chúng có thể chạy cùng pipeline với SAST nhưng là các nhóm phép kiểm khác nhau.

### 2.2. DAST: cần một mục tiêu có thể tương tác

DAST nhìn ứng dụng từ bên ngoài qua giao diện đang chạy. Với web/API, đầu vào điển hình là:

- **Địa chỉ đích:** ví dụ `https://staging.example.test` hoặc URL nội bộ của môi trường kiểm thử.
- **Phạm vi được phép:** hostname, đường dẫn, endpoint, phương thức HTTP, giới hạn tốc độ và các phần tuyệt đối không quét.
- **Khả năng đi tới chức năng:** đường dẫn khởi đầu, sơ đồ API/OpenAPI, điều hướng hoặc tập request chuẩn bị sẵn.
- **Xác thực và dữ liệu:** tài khoản kiểm thử theo từng vai trò, phiên đăng nhập hợp lệ, dữ liệu giả có thể tạo/xóa.
- **Trạng thái môi trường:** bản build, cấu hình server/proxy, database thử nghiệm, feature flag và thời điểm quét.

Ví dụ, OWASP ZAP có thể quan sát phản hồi HTTPS để thấy một header bảo mật bị thiếu mà không cần biết ứng dụng viết bằng Java, Go hay JavaScript. Ngược lại, nếu ZAP chỉ truy cập trang đăng nhập, nó **không đủ dữ liệu** để kết luận các API phía sau đăng nhập là an toàn.

DAST thường có hai mức hoạt động:

- **Quét thụ động (passive):** kiểm tra yêu cầu/phản hồi đã quan sát, chẳng hạn header hoặc thuộc tính cookie; không cố ý chèn đầu vào tấn công vào ứng dụng.
- **Quét chủ động (active):** gửi đầu vào kiểm tra có chủ đích tới endpoint nằm trong phạm vi; có thể tạo tải, thay đổi dữ liệu hoặc kích hoạt luồng nghiệp vụ.

Vì vậy, hãy dùng ứng dụng kiểm thử được ủy quyền và dữ liệu có thể phục hồi; chỉ chạy active scan theo phạm vi, tài khoản và giới hạn tốc độ đã thống nhất.

### 2.3. Khi đầu vào thay đổi, kết quả cũng thay đổi

| Tình huống | Ảnh hưởng đến SAST | Ảnh hưởng đến DAST |
|---|---|---|
| Mã có nhánh ít khi được thực thi | Vẫn có cơ hội phát hiện mẫu và luồng dữ liệu trong nhánh | Có thể bỏ sót nếu crawler/test không tới nhánh đó |
| Ứng dụng chưa deploy | Có thể phân tích mã | Chưa có mục tiêu để quét |
| Cấu hình reverse proxy đặt header sai | Chỉ thấy được nếu cấu hình liên quan nằm trong phạm vi và quy tắc hỗ trợ | Có thể quan sát trực tiếp header cuối cùng mà client nhận |
| Endpoint cần vai trò quản trị | Có thể xem code xử lý nếu được bao phủ | Không thấy hành vi nếu thiếu phiên đăng nhập đúng quyền |
| Một rule không hiểu thư viện ORM tùy biến | Có thể bỏ sót hoặc cảnh báo nhầm | Vẫn có thể phát hiện triệu chứng ở runtime nếu endpoint và phép thử phù hợp |
| Môi trường staging khác production | Phân tích mã đang có trong repo; khó phản ánh toàn bộ khác biệt triển khai | Chỉ chứng minh hành vi của **môi trường đã quét**, không tự động đại diện production |

## 3. Thời điểm chạy trong vòng đời phát triển

SAST phù hợp với vòng phản hồi sớm khi lập trình viên còn đang sửa code. DAST cần một ứng dụng có thể chạy, vì thế thường xuất hiện sau build và triển khai vào môi trường thử nghiệm.

```mermaid
flowchart LR
    A["Viết mã / Pull request"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Build và triển khai bản preview/staging"]
    C --> D["DAST thụ động / baseline"]
    D --> E["DAST chủ động có kiểm soát"]
    E --> F["Đánh giá phát hiện và phát hành"]
    F --> G["DAST định kỳ trên môi trường được phép"]
```

Đây là sơ đồ thời điểm **thường dùng**, không phải thứ tự bắt buộc cho mọi dự án. Ví dụ một bản preview có thể chạy DAST ngay trong pull request; CodeQL cũng có thể phân tích theo lịch trên nhánh chính.

| Điểm kích hoạt | SAST đề xuất | DAST đề xuất | Lý do |
|---|---|---|---|
| Trong IDE / trước commit | Rule nhanh trên file đang sửa | Thường chưa cần | Phản hồi ngay tại vị trí code |
| Tạo/cập nhật pull request | Scan thay đổi và các luồng liên quan; đưa cảnh báo tới người sửa | Smoke/baseline nếu có preview đã chạy | Giảm chi phí phát hiện trước khi merge |
| Merge vào nhánh chính | Scan đủ phạm vi, truy vấn chuyên sâu khi phù hợp | Baseline trên staging sau deploy | Kiểm tra cả mã được tích hợp và phản hồi runtime |
| Trước release | Đánh giá phát hiện mới chưa xử lý | Active scan giới hạn trên môi trường sẵn sàng kiểm thử | Xác minh luồng thực thi và cấu hình phát hành |
| Theo lịch / sau thay đổi cấu hình | Quét lại khi rules, thư viện, mã đổi | Quét định kỳ các mục tiêu được phép, nhất là sau thay đổi proxy/auth | Phát hiện rủi ro phát sinh ngoài thay đổi mã ứng dụng |

Không nên ép một active DAST scan dài, có thể tác động dữ liệu vào mọi commit nếu môi trường không chịu được tải. Ngược lại, chỉ chạy SAST sau release làm mất lợi thế phát hiện sớm. Chọn lịch theo độ lớn ứng dụng, khả năng tạo môi trường thử nghiệm và mức rủi ro của phép quét.

## 4. “Bằng chứng” của SAST khác DAST như thế nào?

### 4.1. Bằng chứng SAST: đường đi trong mã

Một phát hiện SAST có giá trị nên giúp người sửa trả lời:

- Quy tắc/truy vấn nào gắn cờ? Thuộc nhóm rủi ro hoặc CWE nào?
- Vị trí chính xác: file, dòng, hàm và nhánh mã nào?
- Dữ liệu không tin cậy đi từ đâu đến sink bằng đường nào?
- Đã có validation, encoding, tham số hóa hoặc kiểm soát quyền phù hợp chưa?
- Điều kiện nào khiến đường đi này thực sự reachable khi chạy?

Ví dụ bản ghi diễn giải (minh họa, **không phải output nguyên dạng của một công cụ**):

```text
Loại: Nguy cơ SQL injection
Vị trí: src/routes/users.js:3
Source: req.params.id (đầu vào từ URL)
Flow: req.params.id -> phép nối chuỗi -> biến sql
Sink: db.query(sql)
Nhận định: Câu truy vấn được tạo từ đầu vào client không tham số hóa.
Trạng thái xác minh: Chưa kiểm chứng hành vi khi chạy.
```

Lợi ích lớn là dấu vết dẫn thẳng đến code cần xem xét. Hạn chế là **đường đi trong mã chưa đủ chứng minh có thể khai thác trong môi trường triển khai**: ví dụ có thể có kiểm soát ở lớp khác, đường đi không thể tới, hoặc analyzer hiểu sai một sanitizer tùy biến.

### 4.2. Bằng chứng DAST: giao dịch và hành vi khi chạy

Một phát hiện DAST có giá trị nên lưu đủ ngữ cảnh tái hiện:

- Môi trường/bản build, URL, endpoint, phương thức HTTP, vai trò đăng nhập được dùng.
- Điều kiện trước khi gửi request và bước thử nghiệm có kiểm soát.
- Request và response liên quan: status, header, phần body cần thiết, thay đổi hành vi.
- Vì sao quan sát đó thể hiện rủi ro; kết quả lặp lại khi kiểm tra lại.
- Mức độ tin cậy và giới hạn: chỉ là dấu hiệu hay đã có xác minh trực tiếp?

Ví dụ, ứng dụng trả HTTPS response mà thiếu header `Strict-Transport-Security`. ZAP có thể ghi lại yêu cầu, phản hồi và header vắng mặt. Đây là **bằng chứng trực tiếp về cấu hình HTTP mà người dùng nhận tại điểm kiểm thử**. Tuy nhiên cần đánh giá chính sách HSTS mong muốn, loại hostname và lớp proxy trước khi ấn định mức độ ưu tiên.

Một ví dụ khác: khi gửi đầu vào bất thường tới một API, server trả HTTP 500 kèm lỗi SQL. Đây là **dấu hiệu cần điều tra**; chỉ riêng HTTP 500 hoặc lỗi cú pháp **chưa đủ** kết luận đã xác minh SQL injection. Muốn nâng kết luận, phải thực hiện kiểm chứng an toàn, có quyền, có thể tái hiện và phù hợp môi trường.

Kết quả DAST thường gần với trải nghiệm của client hơn, song khó quy trực tiếp về dòng mã. Để tìm nguyên nhân, nhóm sửa lỗi thường đối chiếu access log, trace, source code và kết quả SAST.

### 4.3. Đọc mức độ bằng chứng một cách có kỷ luật

| Câu hỏi kiểm chứng | Cách đọc kết quả SAST | Cách đọc kết quả DAST |
|---|---|---|
| “Tôi đang thấy gì?” | Mẫu mã hoặc flow có khả năng gây lỗi | Request/response hoặc hành vi bất thường thực tế |
| “Có điểm sửa cụ thể không?” | Thường có file/dòng/source/sink | Thường cần truy vết thêm tới handler, middleware, proxy |
| “Đã xác nhận có thể bị khai thác chưa?” | Thường **chưa** chỉ từ alert | **Tùy phép thử**; dấu hiệu thụ động khác với kiểm chứng thành công |
| “Có thể tái hiện bằng cách nào?” | Checkout cùng mã/rule, truy lại luồng và điều kiện | Dùng cùng build, dữ liệu, phiên/quyền, request và phạm vi được phép |
| “Bằng chứng thiếu gì?” | Reachability, sanitizer, điều kiện runtime | Đường dẫn code, phạm vi endpoint chưa crawl, ngữ cảnh quyền và môi trường |

**Severity**, **confidence** và **trạng thái xác minh** là ba thứ khác nhau. Một quy tắc gắn mức rủi ro cao vẫn có thể là false positive; một alert có confidence cao chưa tự động có tác động kinh doanh cao.

## 5. Chọn SAST, DAST hay kết hợp theo loại rủi ro

| Rủi ro cần tìm | Nên ưu tiên | Giải thích thực tế |
|---|---|---|
| Nối chuỗi đầu vào vào SQL, command hoặc template | **SAST sớm**, bổ sung DAST | SAST chỉ ra nguồn–sink; DAST có thể xác minh triệu chứng ở endpoint truy cập được |
| XSS phản chiếu/lưu trữ | **Kết hợp** | SAST tìm luồng output không được xử lý; DAST kiểm tra render và hành vi trình duyệt thực |
| Thiếu header, cookie flag, cấu hình TLS/redirect tại proxy | **DAST** | Quan sát HTTP cuối cùng thường rõ hơn suy luận từ mã |
| Thiếu kiểm soát quyền ở một API (IDOR/BOLA) | **DAST với ít nhất hai vai trò**, kết hợp code review/SAST | Cần so sánh hành vi theo danh tính và đối tượng; crawler ẩn danh thường không đủ |
| Dữ liệu nhạy cảm bị ghi log ở một nhánh mã | **SAST** và kiểm tra log có kiểm soát | SAST thấy lời gọi log; hành vi cuối cùng còn phụ thuộc cấu hình runtime |
| Khóa bí mật hardcode | **Secret scanning** là kỹ thuật chuyên dụng | Không nên xem đây là thế mạnh mặc định của DAST hoặc một rule SAST chung |
| Lỗ hổng đã biết trong thư viện phụ thuộc | **SCA** là kỹ thuật chuyên dụng | Kiểm tra phiên bản/phụ thuộc; SAST/DAST có thể hỗ trợ đánh giá mức độ phơi lộ |
| Lỗi nghiệp vụ nhiều bước | Kiểm thử nghiệp vụ có thiết kế, phối hợp DAST/manual | Không thể mong scanner tự suy ra mọi quy tắc kinh doanh |

Một phát hiện không xuất hiện trong SAST hoặc DAST **không chứng minh ứng dụng an toàn**. Kết quả luôn bị giới hạn bởi phạm vi file, quy tắc, endpoint, vai trò, dữ liệu và môi trường đã đưa vào công cụ.

## 6. Ví dụ xuyên suốt: từ cảnh báo đến sửa lỗi

Xét route SQL ở mục 2:

**Bước 1 – SAST phát hiện sớm.** Một quy tắc Semgrep hoặc truy vấn CodeQL có hỗ trợ luồng dữ liệu liên quan có thể đánh dấu phép nối chuỗi với `req.params.id` trước `db.query`. Người đánh giá xem đường đi có bị chặn bởi kiểu dữ liệu, validation hoặc API truy vấn an toàn nào không. Nếu xác nhận đầu vào đi thẳng vào SQL, tạo ticket kèm file/dòng và đề xuất sửa.

**Bước 2 – DAST kiểm tra trên staging.** Sau khi deploy bản thử nghiệm có dữ liệu giả, ZAP hoặc người kiểm thử được phép gửi một tập request giới hạn tới `/api/users/:id`, quan sát lỗi và sự khác biệt phản hồi. Có thể cần kiểm tra thêm trước khi khẳng định SQL injection; không dựa duy nhất vào một mã lỗi server. Ghi lại request/response đã lược thông tin nhạy cảm, bản build và điều kiện thử nghiệm.

**Bước 3 – Sửa ở nguồn gốc.** Dùng truy vấn tham số hóa theo đúng API của driver, đồng thời kiểm tra kiểu và xử lý lỗi hợp lý. Ví dụ với driver hỗ trợ placeholder `?`:

```javascript
app.get("/api/users/:id", async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isSafeInteger(id) || id <= 0) {
    return res.status(400).json({ error: "Invalid user ID" });
  }

  const rows = await db.query(
    "SELECT id, name FROM users WHERE id = ?",
    [id]
  );
  res.json(rows);
});
```

Đoạn sửa minh họa cách truyền **dữ liệu** tách khỏi **câu lệnh SQL**; cú pháp và kiểu trả về cụ thể tùy thư viện DB. Validate đầu vào là lớp kiểm soát bổ sung, không thay thế tham số hóa.

**Bước 4 – Xác minh hai chiều.** Chạy lại rule SAST để kiểm tra luồng source–sink nguy hiểm đã biến mất, rồi chạy lại các request DAST/test hồi quy trên bản deploy mới để bảo đảm endpoint xử lý đầu vào đúng và không còn biểu hiện lỗi. Kết luận chỉ áp dụng cho code, cấu hình và môi trường thực sự đã kiểm tra.

Ví dụ đối lập: nếu ZAP phát hiện thiếu header bảo mật do cấu hình ingress, nhóm có thể phải sửa reverse proxy hoặc cấu hình triển khai. Chỉ tìm dòng JavaScript trong route sẽ không giải quyết được nguyên nhân.

## 7. Đọc và xử lý cảnh báo sai

### Khi SAST gắn cờ sai

- Kiểm tra **source** có thực sự chịu điều khiển từ người dùng không.
- Truy lại toàn bộ **flow** để xác định dữ liệu có đi qua sanitizer hoặc API an toàn mà công cụ chưa hiểu hay không.
- Xét **reachability**: mã có đang được gọi từ một luồng khả dụng không? Có kiểm soát quyền hoặc điều kiện nào thay đổi đánh giá không?
- Nếu là false positive, ghi lý do cụ thể, bằng chứng và phạm vi ngoại lệ/rule; không tắt cả nhóm quy tắc vì một trường hợp.
- Nếu là true positive, tạo bản sửa và xác minh lại bằng SAST cùng test liên quan.

### Khi DAST báo lỗi không xác thực

- Lặp lại request trên **đúng môi trường, build, vai trò và trạng thái dữ liệu**; kiểm tra phiên có hết hạn hoặc bị chuyển hướng không.
- Phân biệt phản hồi thật của ứng dụng với lỗi mạng, WAF, proxy, rate limit hoặc trang lỗi chung.
- Đánh giá bằng chứng có đủ để suy ra lỗ hổng hay chỉ là dấu hiệu: HTTP 500, chênh lệch thời gian hoặc thiếu header không phải lúc nào cũng có cùng ý nghĩa bảo mật.
- Nếu scanner không đi qua đăng nhập hoặc bỏ sót API, cải thiện **coverage** (OpenAPI, authenticated context, luồng điều hướng), thay vì kết luận không có lỗi.
- Giữ request/response ở dạng **đã che token, cookie, dữ liệu cá nhân và bí mật** trước khi đính kèm ticket hoặc CI artifact.

Với cả hai công cụ, nên ghi ít nhất: **phát hiện → đánh giá bằng chứng → trạng thái (đúng/sai/chưa đủ dữ kiện) → người phụ trách → cách xử lý → kết quả scan lại**. Một cảnh báo bị đóng vì chấp nhận rủi ro cần có lý do và thời hạn xem xét lại.

## 8. Đưa phép kiểm vào CI/CD

Mục tiêu là đưa SAST tới gần thay đổi code và đưa DAST tới gần hành vi của một bản triển khai có thể kiểm thử.

### Giai đoạn A: kiểm tra mã trong pull request

Ví dụ chạy Semgrep từ thư mục repository đã cài CLI:

```bash
mkdir -p reports
semgrep scan --config auto --json --output reports/semgrep.json .
```

Lệnh trên minh họa quét tĩnh và lưu báo cáo JSON. `--config auto` sử dụng lựa chọn quy tắc tự động của Semgrep; cần cấu hình mạng/quy tắc và xác định chính sách exit code phù hợp với runner đang dùng. **Không nên mặc định mọi phát hiện đều làm fail build** trước khi nhóm thống nhất baseline, mức nghiêm trọng và cách xử lý ngoại lệ.

Có thể dùng CodeQL trong workflow tương ứng của nền tảng CI: khởi tạo phân tích theo ngôn ngữ, chuẩn bị/build nếu quy trình yêu cầu, chạy truy vấn rồi xuất kết quả (thường là SARIF). CodeQL đặc biệt có ích khi cần xem luồng dữ liệu liên hàm hoặc các truy vấn chuyên sâu; chi phí phân tích và yêu cầu build có thể lớn hơn một bộ rule nhanh.

### Giai đoạn B: quét ứng dụng sau khi deploy staging

Ví dụ runner Linux có Docker, ứng dụng được đặt trong Docker network `app-test` dưới tên `app` và thư mục `reports` đã tồn tại:

```bash
docker run --rm --network app-test \
  -v "$PWD/reports:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t http://app:3000 -J zap-baseline.json
```

Đây là ví dụ **ZAP Baseline Scan**, chủ yếu dùng spider ngắn và kiểm tra thụ động. Cần thay URL/network bằng đúng địa chỉ runner truy cập được, chỉ định phạm vi crawl, đặt thời gian tối đa và cấu hình xử lý exit code theo chính sách dự án. Artifact `reports/zap-baseline.json` giúp nhóm đọc bằng chứng sau job. Baseline **không tương đương một active scan đầy đủ**, và không bảo đảm kiểm thử hết API yêu cầu đăng nhập.

Với luồng cần auth, nạp context/phiên kiểm thử và API definition theo cách công cụ hỗ trợ; dùng tài khoản giả cho từng vai trò. Active scan nên chạy trên staging hoặc môi trường chuyên dụng có giới hạn phạm vi, tốc độ và khả năng khôi phục dữ liệu. Không đưa credentials hoặc request chứa dữ liệu nhạy cảm vào log công khai.

### Giai đoạn C: triage và quality gate

Một quy trình khả thi:

1. **PR:** chạy SAST; hiện kết quả cạnh phần mã thay đổi, ưu tiên cảnh báo mới có độ tin cậy cao.
2. **Deploy preview/staging:** xác nhận health check, seed dữ liệu giả, chạy DAST baseline ở phạm vi giới hạn.
3. **Theo lịch / trước release:** chạy DAST chủ động ở môi trường cho phép, bổ sung kịch bản API có xác thực và kiểm tra phân quyền.
4. **Triage:** gộp phát hiện trùng, xác minh bằng chứng, gắn severity/confidence và owner; lưu ngoại lệ có lý do.
5. **Gate:** chặn theo chính sách đã thống nhất (ví dụ phát hiện mới nghiêm trọng đã xác minh, chưa được chấp nhận rủi ro), theo dõi các phát hiện còn lại qua ticket và SLA.
6. **Sau sửa:** chạy lại scan/test đúng phạm vi và đối chiếu kết quả trước khi đóng ticket.

**Đừng dùng riêng “0 cảnh báo” làm chuẩn chất lượng.** Một job xanh cũng có thể chỉ quét trang đăng nhập, thiếu rule hoặc không có quyền tới endpoint quan trọng. Theo dõi thêm phạm vi mã, endpoint, vai trò đã kiểm tra, độ ổn định của công cụ và số phát hiện được xác minh.

## 9. Thực hành tự đánh giá

**Tình huống A.** Một developer đẩy lên pull request đoạn mã nhận `userId` từ request rồi ghép vào câu SQL. Chưa có bản deploy. Chọn **SAST trước** để xác định vị trí source–sink; sau khi sửa và triển khai bản thử nghiệm, dùng DAST/test hồi quy để quan sát hành vi API. Bằng chứng SAST nên có file/dòng/flow; bằng chứng DAST cần request/response và phiên bản ứng dụng.

**Tình huống B.** Trang HTTPS trên staging bị thiếu header `Strict-Transport-Security` do reverse proxy cấu hình sai. Chọn **DAST** vì HTTP response cuối cùng là bằng chứng trực tiếp. Nếu muốn tìm điểm sửa, kiểm tra cấu hình ingress/proxy; kết quả chỉ có giá trị trên hostname và môi trường đang quét.

**Tình huống C.** Hai người dùng có thể truy cập `/api/orders/{id}`; cần xác minh người A có xem được đơn của B không. Thiết kế **kiểm thử động có hai phiên người dùng khác nhau** với dữ liệu giả và quyền hợp lệ. Có thể review mã/SAST để tìm chỗ kiểm soát quyền, nhưng chỉ scan ẩn danh sẽ không đủ để kiểm chứng rủi ro cấp đối tượng (BOLA/IDOR).

**Tự kiểm tra:** Nếu một quy tắc SAST cảnh báo “SQL injection” và một ZAP baseline scan không báo gì, có mâu thuẫn không? **Không.** Baseline chủ yếu dùng kiểm tra thụ động; ứng dụng có thể chưa deploy đúng đoạn code, URL chưa được crawl hoặc không có phép thử phù hợp. Cần xem phạm vi và chất lượng bằng chứng của từng công cụ trước khi kết luận.

## 10. Checklist khi nhận một kết quả scan

- [ ] Xác nhận **đầu vào thực tế**: commit/rules cho SAST; URL, build, auth, dữ liệu và scope cho DAST.
- [ ] Xác nhận **thời điểm chạy**: trước build, sau deploy, trước release hay quét định kỳ.
- [ ] Đọc **loại bằng chứng**: file/dòng/flow hay HTTP request/response/hành vi.
- [ ] Phân biệt **tín hiệu**, **phát hiện có cơ sở** và **lỗ hổng đã được xác minh**.
- [ ] Tái hiện trong phạm vi cho phép, bảo vệ thông tin nhạy cảm và ghi nhận kết luận triage.
- [ ] Sửa tại đúng lớp nguyên nhân (mã ứng dụng, xác thực/phân quyền, cấu hình hoặc hạ tầng).
- [ ] Chạy lại phép kiểm thích hợp và lưu bằng chứng trước/sau sửa.

SAST giúp nhìn thấy rủi ro ngay trong mã, còn DAST giúp kiểm tra tác động của mã **cùng với môi trường đang chạy**. Dùng đồng thời và hiểu đúng loại bằng chứng sẽ giúp nhóm DevSecOps tránh cả hai sai lầm: bỏ qua cảnh báo có cơ sở vì “chưa thấy lỗi khi chạy”, hoặc coi mọi alert tự động là một lỗ hổng đã khai thác được.
