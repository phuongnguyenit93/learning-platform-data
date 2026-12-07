# Vai trò của SAST và DAST trong DevSecOps và vòng đời phát triển an toàn

## 1. Vì sao DevSecOps cần cả SAST và DAST?

Trong quy trình phát triển truyền thống, nhóm bảo mật thường chỉ kiểm tra ứng dụng gần ngày phát hành. Khi phát hiện lỗ hổng, việc truy nguyên mã nguồn, chỉnh thiết kế hoặc triển khai lại có thể tốn kém. **DevSecOps** đưa hoạt động bảo mật thành một phần liên tục của quá trình thiết kế, lập trình, kiểm thử, triển khai và vận hành. Trách nhiệm bảo mật được chia sẻ giữa lập trình viên, kiểm thử viên, nhóm an ninh và nhóm nền tảng.

Hai kỹ thuật chủ chốt là:

- **SAST (Static Application Security Testing)**: phân tích mã nguồn, mã trung gian hoặc mã đã biên dịch mà không cần chạy ứng dụng, nhằm tìm cấu trúc và luồng dữ liệu có khả năng dẫn đến lỗ hổng.
- **DAST (Dynamic Application Security Testing)**: kiểm tra ứng dụng **đang chạy** thông qua các giao diện như HTTP/API, quan sát hành vi và phản hồi để tìm biểu hiện của lỗ hổng có thể tiếp cận từ bên ngoài.

Ví dụ, một API nhận `userId` từ URL và ghép thẳng giá trị đó vào câu SQL. SAST có thể nhận diện luồng dữ liệu từ đầu vào không tin cậy đến câu truy vấn không tham số hóa ngay trong pull request. Sau khi API được chạy ở môi trường thử nghiệm, DAST có thể tương tác với endpoint để kiểm tra ứng dụng xử lý đầu vào bất thường ra sao. Phát hiện của hai kỹ thuật bổ sung cho nhau; **một lần quét sạch cảnh báo không chứng minh ứng dụng an toàn**.

Sau bài này, người học có thể giải thích thời điểm và phạm vi quan sát của SAST/DAST, chọn kỹ thuật theo loại rủi ro, đọc và xác minh phát hiện, xử lý cảnh báo sai có kiểm soát, đồng thời bố trí công cụ như **Semgrep, CodeQL, OWASP ZAP** vào CI/CD.

## 2. SAST và DAST quan sát hệ thống như thế nào?

### 2.1. SAST: nhìn vào cấu trúc và luồng dữ liệu của mã

Một công cụ SAST có thể đọc cú pháp và cây cú pháp trừu tượng (AST), so khớp các mẫu nguy hiểm hoặc phân tích đường đi của dữ liệu từ **nguồn** (*source*, chẳng hạn tham số HTTP) đến **điểm sử dụng nhạy cảm** (*sink*, chẳng hạn lời gọi SQL hay thực thi lệnh). Một số công cụ còn xét ngữ cảnh, các hàm làm sạch/kiểm tra đầu vào và luồng dữ liệu xuyên hàm.

SAST đặc biệt hữu ích để phát hiện sớm các khả năng như ghép chuỗi vào câu SQL, thao tác file thiếu kiểm soát, sử dụng API mật mã không an toàn hoặc luồng dữ liệu không tin cậy đến hàm nguy hiểm. Nó giúp chỉ ra **file, dòng mã và đường đi dữ liệu** để người phát triển sửa ngay cả khi chưa có môi trường triển khai.

Tuy nhiên, cảnh báo tĩnh có thể dựa trên giả định chưa đúng về dữ liệu, cấu hình hoặc đường đi thực thi. Nó cũng khó nhìn thấy đầy đủ các lỗi quyền truy cập phụ thuộc vào tài khoản, quy tắc nghiệp vụ và cấu hình tại thời điểm chạy. Phạm vi phân tích thực tế phụ thuộc vào ngôn ngữ, quy tắc, cấu hình và khả năng của công cụ.

### 2.2. DAST: quan sát hành vi khi ứng dụng vận hành

DAST tiếp cận ứng dụng giống một khách hàng hoặc người kiểm thử: gửi các yêu cầu được phép tới endpoint, theo dõi mã trạng thái, nội dung trả về, cookie, redirect, header và các dấu hiệu lỗi. Công cụ có thể khám phá URL, kiểm tra form, API và một số kiểu xử lý đầu vào. Các vấn đề có thể được nhận diện gồm cấu hình HTTP không an toàn, một số dạng XSS, lỗi xử lý đầu vào hoặc vấn đề xác thực và phiên khi kịch bản quét được thiết lập phù hợp.

DAST cho bằng chứng gần hành vi thực tế hơn đối với **đường đi có thể truy cập**, đồng thời quan sát được hiệu ứng của cấu hình máy chủ, reverse proxy hoặc lớp ứng dụng. Đổi lại, công cụ không thấy toàn bộ mã, thường không biết chính xác dòng mã gây lỗi và không kiểm tra được endpoint chưa khám phá, luồng cần đăng nhập nếu không có phiên, hay nhánh logic chưa được kích hoạt.

Một lượt quét DAST không tự động kiểm chứng đầy đủ các quy tắc **phân quyền theo nghiệp vụ**. Chẳng hạn, để kiểm tra một người dùng có đọc được đơn hàng của người khác hay không, cần xây dựng ca kiểm thử với **hai tài khoản có quyền khác nhau**, dữ liệu thử nghiệm xác định và kết quả mong đợi rõ ràng.

### 2.3. So sánh trực tiếp

| Tiêu chí | SAST | DAST |
|---|---|---|
| Đối tượng đầu vào | Mã nguồn, bytecode hoặc artifact phù hợp | Ứng dụng/API đã chạy, URL và tài khoản thử nghiệm |
| Thời điểm phù hợp | Khi lập trình, commit, pull request, build | Sau khi có môi trường kiểm thử/staging chạy được |
| Góc nhìn | Bên trong mã: cấu trúc, dữ liệu, lời gọi hàm | Bên ngoài: yêu cầu, phản hồi và hành vi thực tế |
| Thế mạnh | Phản hồi sớm, định vị vị trí cần sửa, bao phủ mã chưa chạy | Xác nhận biểu hiện trong môi trường thực thi và cấu hình đã triển khai |
| Giới hạn | Có thể cảnh báo sai; thiếu ngữ cảnh runtime/nghiệp vụ | Phụ thuộc khả năng khám phá, tài khoản, trạng thái và dữ liệu kiểm thử |
| Kết quả điển hình | Vị trí mã, quy tắc, đường truyền dữ liệu, mức độ tin cậy | Endpoint, yêu cầu/đáp ứng kiểm chứng, dấu hiệu và điều kiện tái hiện |
| Công cụ ví dụ | Semgrep, CodeQL | OWASP ZAP |

**Lưu ý về phạm vi:** SAST và DAST không thay thế hoàn toàn **SCA** (phân tích thành phần và thư viện phụ thuộc), quét secret, rà soát cấu hình hạ tầng, threat modeling, kiểm thử thâm nhập có ủy quyền hay kiểm thử phân quyền theo nghiệp vụ. Mỗi kỹ thuật trả lời một nhóm câu hỏi riêng.

## 3. Đặt hai kỹ thuật vào vòng đời phát triển an toàn (SSDLC)

Kiểm tra bảo mật tốt cần đi theo dòng thay đổi từ lúc xác định yêu cầu cho đến vận hành. SAST phù hợp với hướng **shift left** (đưa phát hiện lỗi về gần thời điểm viết mã), còn DAST bổ sung góc nhìn **sau khi triển khai**. Hai kỹ thuật cùng tạo thành vòng phản hồi cho người sửa lỗi.

| Giai đoạn | Hoạt động bảo mật | Vai trò SAST/DAST |
|---|---|---|
| Yêu cầu và thiết kế | Xác định dữ liệu nhạy cảm, ranh giới tin cậy, mô hình đe dọa, yêu cầu phân quyền | Dùng kết quả các lần quét trước để xây tiêu chí và ca kiểm thử |
| Lập trình | Kiểm tra dữ liệu đầu vào, quyền truy cập, truy vấn và API | Chạy SAST cục bộ hoặc qua hook để phản hồi nhanh |
| Pull request | Review mã, unit test, kiểm tra chính sách bảo mật | SAST tự động trên thay đổi; yêu cầu xác minh phát hiện mức chặn |
| Build và kiểm thử tích hợp | Tạo artifact, kiểm thử chức năng, tạo dữ liệu thử | SAST sâu hơn theo lịch hoặc nhánh chính; chuẩn bị ứng dụng để DAST quét |
| Deploy staging/preview | Chạy ứng dụng với cấu hình đại diện và dữ liệu giả lập | DAST quét các endpoint được phép; ưu tiên kịch bản có đăng nhập và API |
| Phát hành | Rà soát rủi ro còn lại, bằng chứng sửa lỗi, cơ chế rollback | Đánh giá kết quả triage và các ngưỡng chặn đã định trước |
| Vận hành | Theo dõi sự cố, thay đổi cấu hình và bề mặt tấn công | Quét lại có lịch trong phạm vi được phép; phản hồi vào backlog phát triển |

```mermaid
flowchart TD
    A[Commit hoặc pull request] --> B[SAST: Semgrep / CodeQL]
    B --> C{Có phát hiện cần chặn?}
    C -- Có --> D[Đối soát, sửa mã và kiểm tra lại]
    D --> A
    C -- Không --> E[Build và kiểm thử chức năng]
    E --> F[Triển khai staging có dữ liệu thử]
    F --> G[DAST: ZAP và kịch bản API]
    G --> H{Có vấn đề đã xác minh?}
    H -- Có --> I[Sửa lỗi, bổ sung kiểm thử hồi quy]
    I --> A
    H -- Không --> J[Rà soát rủi ro và phát hành]
    J --> K[Theo dõi, quét định kỳ]
    K --> A
```

Sơ đồ mô tả **quy trình quyết định**, không có nghĩa mọi cảnh báo đều tự động làm build thất bại. Chính sách chặn phải xem xét mức độ nghiêm trọng, độ tin cậy, khả năng khai thác, tài sản bị ảnh hưởng, phát hiện mới hay tồn đọng và trạng thái đã xác minh.

Vai trò cũng cần rõ ràng: **developer** sửa mã và bổ sung regression test; **QA** xây dựng ca kiểm thử theo hành vi; **security** hỗ trợ xác nhận và quản trị ngoại lệ; **platform/DevOps** vận hành bộ quét, quyền truy cập, artifact báo cáo và việc cách ly môi trường.

## 4. Chọn SAST, DAST hay kết hợp?

Điểm xuất phát là câu hỏi cần chứng minh: “Trong mã có đường đi nguy hiểm?” hay “Ứng dụng triển khai thực sự phản ứng không an toàn?” Một vấn đề có thể cần cả hai câu trả lời.

| Tình huống | Kỹ thuật ưu tiên | Vì sao |
|---|---|---|
| Lập trình viên ghép trực tiếp tham số request vào SQL | **SAST trước, DAST sau** | SAST chỉ ra vị trí luồng dữ liệu; DAST hỗ trợ xác minh đường dẫn có thể truy cập |
| Trang web trả về script từ đầu vào chưa mã hóa | **SAST + DAST** | SAST kiểm tra cách dựng HTML; DAST xác nhận hành vi của trang ở trình duyệt/ngữ cảnh thực |
| Thiếu `HttpOnly`, `Secure` cho cookie hoặc HTTP security headers | **DAST** | Quan sát được cấu hình và header của phiên bản đã triển khai |
| Người dùng A có thể xem tài nguyên riêng của B | **Kiểm thử phân quyền động có thiết kế**, kết hợp review mã | Cần phiên đăng nhập, dữ liệu và kỳ vọng quyền truy cập; quét tự động chung có thể bỏ sót |
| Mã dùng hàm thực thi lệnh với đầu vào không tin cậy | **SAST trước** | Có thể truy vết source–sink ngay cả khi nhánh ít được chạy |
| Phát hiện thư viện có lỗ hổng đã công bố | **SCA** | Phụ thuộc vào danh sách gói, phiên bản và tình trạng bản vá, ngoài phạm vi chính của SAST/DAST |
| Ứng dụng chạy sai cấu hình máy chủ/proxy | **DAST + rà soát cấu hình** | Cấu hình thực thi có thể khác giả định trong repository |

Quy tắc áp dụng thực tế: **quét SAST sớm và thường xuyên** trên những thay đổi mã; **quét DAST khi môi trường chạy sẵn sàng**; dùng kiểm thử thủ công hoặc ca kiểm thử được thiết kế riêng cho lỗi nghiệp vụ, phân quyền và các luồng cần trạng thái phức tạp.

## 5. Ví dụ xuyên suốt: phát hiện và sửa rủi ro SQL Injection

Giả sử dịch vụ Node.js/Express dùng PostgreSQL có endpoint tra cứu người dùng. Đoạn mã dưới đây **cố ý không an toàn, chỉ dùng để học**:

```js
app.get('/users', async (req, res) => {
  const userId = req.query.id;
  const result = await db.query(
    `SELECT id, email FROM users WHERE id = ${userId}`
  );
  res.json(result.rows);
});
```

Điểm đáng ngờ nằm ở việc `req.query.id` là đầu vào không tin cậy, nhưng lại được ghép trực tiếp thành **cú pháp SQL**. Công cụ SAST có quy tắc/luồng dữ liệu phù hợp có thể gắn cảnh báo vào lời gọi `db.query(...)` và nêu đường đi từ `req.query.id`. Cảnh báo vẫn cần được kiểm tra: có thực sự dùng PostgreSQL, thư viện `db.query` có tự tham số hóa hay không, dữ liệu có đi qua bộ kiểm tra tin cậy trước đó hay không?

Một cách sửa là **kiểm tra kiểu dữ liệu và tham số hóa truy vấn**:

```js
app.get('/users', async (req, res) => {
  const rawId = req.query.id;
  const userId = Number(rawId);

  if (typeof rawId !== 'string' ||
      !/^[1-9]\d*$/.test(rawId) ||
      !Number.isSafeInteger(userId)) {
    return res.status(400).json({ error: 'ID không hợp lệ' });
  }

  const result = await db.query(
    'SELECT id, email FROM users WHERE id = $1',
    [userId]
  );
  return res.json(result.rows);
});
```

Ở đây, `$1` là placeholder của thư viện truy vấn PostgreSQL hỗ trợ tham số. Cơ chế tham số hóa tách dữ liệu khỏi cú pháp SQL; kiểm tra kiểu và miền giá trị giúp API từ chối đầu vào không hợp lệ. Nếu thông tin người dùng là riêng tư, endpoint vẫn cần **xác thực và kiểm tra quyền truy cập**, dù đã xử lý SQL Injection.

Quy trình xác minh thích hợp:

1. Chạy lại SAST, kiểm tra cảnh báo tương ứng đã hết hay chưa và vì sao.
2. Viết unit/integration test cho ID hợp lệ, ID sai định dạng và trường hợp không có quyền.
3. Triển khai lên môi trường staging với dữ liệu giả, rồi chạy DAST trong phạm vi endpoint được cho phép; quan sát response, log và bằng chứng do công cụ tạo.
4. Nếu cảnh báo vẫn xuất hiện, đối chiếu dữ liệu đầu vào, ngữ cảnh code và cấu hình runtime trước khi quyết định sửa tiếp hay đánh dấu cảnh báo sai.

**Không suy ra** rằng SAST chắc chắn sẽ phát hiện ví dụ với mọi rule set, hoặc DAST chắc chắn xác nhận được nếu ứng dụng có xác thực, luồng xử lý đặc thù hay endpoint không được khám phá.

## 6. Ba công cụ thực hành: Semgrep, CodeQL và OWASP ZAP

### 6.1. Semgrep: phản hồi tĩnh nhanh cho developer

**Semgrep** hỗ trợ tìm mẫu cú pháp và các quy tắc phân tích phù hợp trên mã nguồn. Đội ngũ có thể chọn bộ quy tắc theo công nghệ hoặc viết quy tắc riêng cho các kiểu lập trình nguy hiểm trong dự án.

Ví dụ chạy cục bộ ở thư mục repository, khi đã cài CLI và có thể truy cập bộ quy tắc:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

Đọc bản ghi JSON hoặc giao diện báo cáo để tìm các thông tin như **rule ID, mức độ, vị trí mã, thông điệp, bằng chứng và gợi ý sửa**. `--config auto` chọn quy tắc tự động, nên bộ quy tắc thực tế có thể thay đổi; trong CI nên quản lý hoặc pin cấu hình để kết quả có thể tái hiện. Sử dụng đường cơ sở (*baseline*) và chỉ chặn phát hiện mới đã được nhóm thống nhất là một cách triển khai theo từng giai đoạn.

### 6.2. CodeQL: truy vấn ngữ nghĩa và luồng dữ liệu

**CodeQL** xây dựng cơ sở dữ liệu từ code và hỗ trợ truy vấn tìm mẫu rủi ro, bao gồm các trường hợp cần hiểu quan hệ giữa nguồn dữ liệu và nơi sử dụng. Trong hệ sinh thái GitHub, CodeQL có thể tích hợp với code scanning để hiển thị phát hiện theo vị trí, đường đi dữ liệu và trạng thái xử lý.

Luồng triển khai điển hình là **checkout code → khởi tạo phân tích theo ngôn ngữ → build khi ngôn ngữ yêu cầu → chạy truy vấn → xuất/kết nối kết quả**. Với GitHub Actions, các bước thường dùng thuộc nhóm `github/codeql-action` (khởi tạo, phân tích và tải kết quả lên hệ thống code scanning theo cấu hình repository). Cần chọn phiên bản action được hỗ trợ tại thời điểm triển khai, cấu hình ngôn ngữ đúng và cấp quyền cần thiết cho việc lưu báo cáo.

Một phát hiện CodeQL có thể cung cấp nhiều bước truyền dữ liệu để xác minh điểm nguồn, bước biến đổi, điều kiện lọc và điểm sử dụng. Không nên tự kết luận khả năng khai thác chỉ từ nhãn mức độ nghiêm trọng của quy tắc.

### 6.3. OWASP ZAP: nhìn ứng dụng từ HTTP/API

**OWASP ZAP** là công cụ kiểm tra ứng dụng web/API đang chạy. Có thể bắt đầu với **Baseline Scan**, kết hợp khám phá nội dung được phép và kiểm tra thụ động, phù hợp cho lần kiểm tra sớm trên staging. Ví dụ trên máy chạy Docker và có quyền truy cập môi trường thử nghiệm:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.com -r zap-report.html
```

Thay `https://staging.example.com` bằng URL **do đội dự án sở hữu/được phép kiểm thử**. Lệnh ví dụ tạo báo cáo HTML trong thư mục hiện tại. Baseline Scan dựa chủ yếu trên passive scanning; nó **không tương đương** kiểm thử chủ động chuyên sâu và không đủ xác minh các luồng cần đăng nhập nếu chưa cấu hình phiên/context và phạm vi phù hợp.

Với API, cung cấp đặc tả OpenAPI và dữ liệu thử nghiệm có thể cải thiện khả năng khám phá endpoint. Với các trang yêu cầu đăng nhập, cần cấu hình xác thực, tài khoản thử, session handling và điều kiện kiểm tra hợp lệ. Chỉ thực hiện **active scan** khi có phê duyệt phạm vi và môi trường tách biệt, vì request kiểm tra có thể thay đổi dữ liệu, tạo tải hoặc tác động đến trạng thái ứng dụng.

Khi đọc kết quả ZAP, hãy chú ý **URL, tham số, loại cảnh báo, mức rủi ro, mức tin cậy, bằng chứng yêu cầu/đáp ứng và hướng dẫn khắc phục**. Một header thiếu trong phản hồi có thể là phát hiện thực nhưng mức độ ảnh hưởng còn tùy môi trường; một cảnh báo có độ tin cậy thấp cần xác minh trước khi tạo yêu cầu sửa bắt buộc.

## 7. Đọc, xác minh và xử lý cảnh báo sai

Hai đầu ra “có cảnh báo” và “không có cảnh báo” đều cần được đặt trong ngữ cảnh. Quy trình phân loại (*triage*) có thể thống nhất thành sáu bước:

1. **Xác định phạm vi:** quy tắc gì, phiên bản commit/artifact nào, file hoặc URL nào, môi trường nào, tài khoản và dữ liệu thử nào?
2. **Hiểu giả thuyết lỗi:** đầu vào nào được coi là không tin cậy, điểm sử dụng nhạy cảm là gì, phản hồi HTTP chứng minh điều gì?
3. **Tái hiện an toàn:** dùng staging, dữ liệu giả, phiên bản ứng dụng được ghi rõ; so sánh với log và kiểm thử chức năng. Chỉ gửi yêu cầu trong phạm vi cho phép.
4. **Phân loại:** xác nhận lỗ hổng, cảnh báo sai (*false positive*), chưa đủ bằng chứng hoặc rủi ro được chấp nhận có thời hạn. Không gom tất cả trường hợp chưa xử lý thành “false positive”.
5. **Khắc phục và kiểm thử hồi quy:** sửa nguyên nhân gốc, bổ sung test ở cấp mã hoặc HTTP, chạy lại bộ quét liên quan.
6. **Lưu dấu vết:** ghi người chịu trách nhiệm, bằng chứng, mức ưu tiên, phiên bản đã sửa và lý do xử lý ngoại lệ.

**Ví dụ false positive của SAST:** công cụ suy ra `userId` có thể chứa chuỗi tùy ý, trong khi tầng validation chung đã chuyển nó thành kiểu số nguyên an toàn trước khi gọi truy vấn. Cần kiểm tra thật sự rằng mọi đường đi tới điểm sử dụng đều qua validation; nếu có nhánh bỏ qua bước này, cảnh báo vẫn có thể đúng.

**Ví dụ kết quả DAST cần xác minh:** công cụ báo thiếu security header trên một endpoint, nhưng reverse proxy của staging cố ý cấu hình khác production. Phải so sánh môi trường, header thực tế và chính sách yêu cầu trước khi phân loại. Kết quả staging khác production không tự động làm cảnh báo thành sai.

Khi suppress hoặc ignore, nên **giới hạn theo quy tắc và vị trí cụ thể**, kèm lý do, người duyệt và kỳ xem xét lại. Không loại bỏ toàn bộ rule set để “làm xanh” pipeline. Tương tự, **false negative** (lỗ hổng có thật nhưng công cụ bỏ sót) vẫn có thể xảy ra và cần được bù bằng review, kiểm thử nghiệp vụ và mở rộng phạm vi quét.

## 8. Thiết kế kiểm tra SAST/DAST trong CI/CD

Một pipeline có ích phải phản hồi nhanh cho người viết mã, tạo kết quả có thể truy vết và tránh tạo nguy cơ cho hệ thống đang phục vụ người dùng.

| Điểm kích hoạt | Việc chạy | Điều kiện và đầu ra khuyến nghị |
|---|---|---|
| Mỗi pull request | Semgrep SAST theo quy tắc đã chọn, unit test bảo mật | Kết quả gắn commit/PR; chặn phát hiện **mới, mức ưu tiên cao, đã xác minh theo chính sách** |
| Push vào nhánh chính hoặc chạy theo lịch | CodeQL hoặc SAST chuyên sâu, đối chiếu baseline | Báo cáo phân tích, dấu vết lỗi cần xử lý và regression test |
| Sau deploy staging/preview | ZAP Baseline và bài kiểm thử HTTP/API có phạm vi rõ | Chỉ quét URL được phép, dùng tài khoản/dữ liệu thử và lưu báo cáo |
| Lịch kiểm tra staging được phê duyệt | DAST chuyên sâu và kịch bản xác thực/phân quyền | Giới hạn tải, dọn dữ liệu sau quét, có người chịu trách nhiệm xử lý |
| Trước quyết định phát hành | Tổng hợp cảnh báo và rủi ro còn mở | Tiêu chí pass/fail, ngoại lệ có thời hạn, bằng chứng đã sửa |

Ở mức triển khai, một pipeline có thể gồm các lệnh khái niệm sau (mỗi bước cần điều kiện chạy và môi trường riêng):

```text
PR                  → checkout → Semgrep / CodeQL → triage kết quả mới
main                → build → unit + integration tests → deploy staging
staging sẵn sàng    → kiểm tra health → ZAP Baseline → lưu báo cáo
release gate        → đánh giá rủi ro đã xác minh → quyết định phát hành
```

Các nguyên tắc vận hành quan trọng:

- **Tách quyền và môi trường:** job từ pull request không đáng tin cậy không nên nhận secret sản xuất; DAST chạy trên staging/preview cô lập, có URL thuộc phạm vi được cho phép.
- **Có đường cơ sở và ngưỡng chặn:** bắt đầu bằng hiển thị kết quả, hiệu chỉnh quy tắc, rồi chặn theo mức độ/rủi ro được thống nhất. Không dùng số lượng cảnh báo thô làm tiêu chí duy nhất.
- **Bảo đảm khả năng tái hiện:** lưu commit SHA, phiên bản công cụ, cấu hình quy tắc, thời gian quét, URL/môi trường và artifact như JSON, SARIF hoặc HTML tùy công cụ.
- **Đối xử với báo cáo như dữ liệu nhạy cảm:** phản hồi HTTP, stack trace và mẫu dữ liệu có thể chứa thông tin nội bộ. Giới hạn quyền xem, làm sạch thông tin bí mật và đặt thời hạn lưu hợp lý.
- **Đặt giới hạn cho DAST:** chỉ chạy khi ứng dụng đã sẵn sàng, áp dụng timeout/rate limit, loại trừ thao tác phá hủy dữ liệu và tránh quét chủ động trên production nếu chưa có phê duyệt cụ thể.
- **Đóng vòng phản hồi:** mọi phát hiện được xác nhận phải có owner, mức ưu tiên và cách chứng minh đã sửa; bổ sung kiểm thử hồi quy để tránh tái xuất hiện.

Các chỉ số đáng theo dõi gồm **thời gian từ phát hiện đến xác minh**, **thời gian khắc phục theo mức độ**, **tỷ lệ cảnh báo sai**, **số phát hiện mới có thể xử lý** và **độ bao phủ endpoint/kho mã**. Một pipeline chạy nhanh nhưng không quét được các luồng cần đăng nhập vẫn có khoảng trống lớn.

## 9. Tình huống áp dụng

Nhóm đang phát triển dịch vụ đặt hàng gồm mã backend, frontend và các API sau đăng nhập. Trong pull request, Semgrep báo một truy vấn SQL sử dụng tham số đầu vào; CodeQL cho thấy đường truyền dữ liệu từ request đến truy vấn. Đồng thời ZAP trên staging báo một cookie thiếu thuộc tính `Secure` và không kiểm tra được các trang sau đăng nhập.

Một cách xử lý hợp lý là:

1. Xác minh đường đi dữ liệu ở mã nguồn, sửa truy vấn có rủi ro bằng tham số hóa, thêm test và quét lại SAST.
2. Kiểm tra cookie được tạo ở ứng dụng hay reverse proxy, so sánh yêu cầu bảo mật với cấu hình HTTPS của staging và xác minh phản hồi thực tế.
3. Cấu hình ZAP dùng tài khoản thử và phạm vi URL hợp lệ; viết thêm test phân quyền cho đơn hàng của hai tài khoản khác nhau.
4. Lưu lại báo cáo, kết quả tái kiểm tra và trạng thái ngoại lệ; chỉ chặn phát hành dựa trên chính sách đã thống nhất và bằng chứng đủ tin cậy.

Tình huống này cho thấy SAST giúp **tìm nguyên nhân trong mã**, DAST giúp **kiểm tra hệ thống đã chạy**, còn các kịch bản nghiệp vụ và quy trình triage quyết định mức độ tin cậy của kết luận. Sự phối hợp đó là vai trò cốt lõi của SAST và DAST trong DevSecOps: phát hiện sớm, xác minh trong môi trường thực thi, sửa đúng nguyên nhân và kiểm soát rủi ro liên tục suốt vòng đời phần mềm.
