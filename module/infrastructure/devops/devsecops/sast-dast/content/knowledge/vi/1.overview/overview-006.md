# Kết hợp SAST và DAST để bù đắp khoảng trống phát hiện

Một ứng dụng có thể **không có cảnh báo từ công cụ đọc mã nguồn** nhưng vẫn để lộ dữ liệu khi chạy; ngược lại, một lỗi nguy hiểm nằm trong nhánh mã ít được truy cập có thể **không xuất hiện trong lần quét ứng dụng**. Vì thế, trong DevSecOps, SAST (Static Application Security Testing) và DAST (Dynamic Application Security Testing) nên được dùng như hai nguồn bằng chứng bổ sung cho nhau.

**Mục tiêu bài học:** Sau bài này, bạn có thể giải thích điểm mù của từng kỹ thuật; chọn cách kiểm tra cho từng loại rủi ro; đối chiếu kết quả từ Semgrep/CodeQL và OWASP ZAP; xác minh cảnh báo sai; thiết kế các điểm kiểm tra trong CI/CD mà không bỏ sót những lỗ hổng đã biết.

> **Nguyên tắc cốt lõi:** SAST trả lời chủ yếu câu hỏi *“Có luồng dữ liệu hay mẫu mã nguồn nào có khả năng gây lỗi?”*; DAST trả lời chủ yếu *“Ứng dụng đang chạy có biểu hiện dễ bị tấn công ở đường đi đã kiểm tra hay không?”*. Cả hai đều cung cấp bằng chứng có giới hạn, không phải chứng nhận ứng dụng an toàn tuyệt đối.

## 1. Vì sao phải phối hợp?

### Hai góc nhìn khác nhau về cùng một ứng dụng

| Khía cạnh | SAST — kiểm tra tĩnh | DAST — kiểm tra động |
|---|---|---|
| Đầu vào | Mã nguồn, biểu diễn mã/luồng dữ liệu; đôi khi bytecode | Ứng dụng/API đang chạy, HTTP request/response và hành vi thực tế |
| Giai đoạn phù hợp | Khi lập trình, lúc tạo pull request và trước build | Sau khi triển khai vào môi trường thử nghiệm có thể truy cập |
| Điểm mạnh | Chỉ ra file, dòng, luồng dữ liệu nguy hiểm; nhìn được cả nhánh chưa chạy | Kiểm tra hành vi thực của hệ thống, cấu hình runtime, máy chủ và một phần luồng xác thực |
| Điểm mù thường gặp | Thiếu ngữ cảnh runtime, cấu hình thật, quyền truy cập và ý nghĩa nghiệp vụ | Chỉ quan sát phần ứng dụng tiếp cận được; khó thấy mã không chạy hoặc điều kiện chưa kích hoạt |
| Kết quả điển hình | Rule ID, vị trí mã, source → sink, CWE, mức độ ưu tiên | URL, tham số, request/response, evidence, độ tin cậy và mức rủi ro |
| Cảnh báo sai | Một luồng dữ liệu trông nguy hiểm nhưng được ràng buộc hoặc làm sạch đúng cách | Một phản hồi bất thường bị diễn giải nhầm là lỗ hổng, ví dụ trang lỗi chung bị coi là bằng chứng SQL injection |

**Ví dụ:** Một API ghép tham số người dùng vào chuỗi SQL. Semgrep hoặc CodeQL có thể phát hiện mẫu xây dựng truy vấn đáng ngờ ở dòng mã cụ thể. ZAP chỉ có cơ hội tìm thấy biểu hiện SQL injection nếu quét đúng endpoint, có đủ quyền truy cập và kích hoạt được luồng xử lý đó. Nếu ZAP không báo lỗi, cảnh báo SAST vẫn cần được phân tích; việc không tái hiện được chưa chứng minh mã an toàn.

Ở chiều ngược lại, môi trường staging có thể thiếu cookie `Secure` hoặc trả về HTTP security headers không phù hợp. ZAP quan sát được phản hồi hiện tại; một lượt SAST chỉ phân tích mã ứng dụng có thể không thấy lỗi nằm trong reverse proxy hoặc cấu hình triển khai.

### Ma trận khoảng trống phát hiện

Các đánh giá dưới đây là **khả năng tương đối**, không phải bảo đảm rằng công cụ nào cũng có rule tương ứng.

| Rủi ro | SAST có thể đóng góp | DAST có thể đóng góp | Cách bù đắp khoảng trống |
|---|---|---|---|
| SQL injection, command injection | Phân tích dữ liệu không tin cậy chảy tới truy vấn/lệnh nguy hiểm | Kiểm tra phản hồi bất thường hoặc bằng chứng khai thác trong đường đi thực tế | Dùng đường dẫn mã của SAST để ưu tiên endpoint; xác nhận hành vi trên staging rồi sửa tại source/sink |
| XSS | Tìm nguồn dữ liệu đi vào HTML/JavaScript sink và thiếu cơ chế encode | Kiểm tra một số tình huống phản chiếu/lưu trữ, trong phạm vi quét và trình duyệt hỗ trợ | Kết hợp context encode ở mã với request/response; bổ sung kiểm thử front-end cho DOM XSS |
| Truy cập sai đối tượng (IDOR/BOLA) | Có thể gợi ý điểm thiếu kiểm tra quyền, nhưng không luôn hiểu chính sách nghiệp vụ | Thử cùng tài nguyên với hai tài khoản/role; công cụ tự động thường cần kịch bản tùy chỉnh | Viết kiểm thử quyền theo ma trận người dùng–tài nguyên, thay vì chỉ dựa vào scan tự động |
| Cookie, header, TLS, cấu hình reverse proxy | Hữu ích nếu cấu hình liên quan có trong phạm vi phân tích | Quan sát trực tiếp các header và thuộc tính phiên trên môi trường chạy | Kiểm tra cấu hình môi trường và xác minh lại sau khi triển khai |
| Bí mật hardcode hoặc hàm mật mã yếu | Có thể phát hiện trong mã và cấu hình đã quét | Thường không nhìn thấy secret chỉ tồn tại trong source | Kết hợp SAST với secret scanning và quản lý secret; DAST không thay thế được |
| Lỗi logic nghiệp vụ | Thường khó suy ra yêu cầu kinh doanh | Có thể phát hiện bằng kịch bản người dùng được thiết kế riêng | Threat modeling, kiểm thử quyền, test luồng nghiệp vụ và review thủ công |
| Thư viện có CVE | Đôi khi rule phát hiện cách sử dụng nguy hiểm | Có thể nhận diện một số dấu hiệu phiên bản hoặc hành vi, không đáng tin cậy để liệt kê phụ thuộc | Cần bổ sung SCA/SBOM; SAST + DAST không bao phủ đầy đủ thành phần bên thứ ba |

Không nên cộng số cảnh báo SAST và DAST rồi xem đó là “số lỗ hổng thật”. Một lỗi có thể xuất hiện ở cả hai báo cáo; một cảnh báo có thể là sai; và một loại rủi ro quan trọng có thể hoàn toàn không được quét tới.

## 2. Quy trình phối hợp theo vòng đời phát triển

```mermaid
flowchart LR
    A[Developer tạo PR] --> B[SAST: Semgrep / CodeQL]
    B --> C[Review kết quả, sửa code]
    C --> D[Build và kiểm thử chức năng]
    D --> E[Triển khai staging cô lập]
    E --> F[DAST: ZAP + kiểm thử quyền]
    F --> G[Đối chiếu bằng chứng và ưu tiên]
    G --> H{Đạt tiêu chí bảo mật?}
    H -->|Chưa| I[Sửa, bổ sung test, quét lại]
    I --> B
    H -->|Đạt| J[Cho phép promote / release]
```

1. **Khi developer tạo PR:** chạy Semgrep cho các rule phù hợp ngôn ngữ/framework; dùng CodeQL để tìm luồng dữ liệu và các mẫu lỗi sâu hơn nếu dự án hỗ trợ. Gắn kết quả với commit SHA để biết cảnh báo thuộc phiên bản nào.
2. **Khi build thành công:** triển khai chính artifact dự kiến phát hành lên staging hoặc môi trường tạm thời. Chuẩn bị dữ liệu giả, tài khoản với các role khác nhau, tuyến API và health check.
3. **Khi ứng dụng sẵn sàng:** chạy ZAP baseline/passive scan cho vòng nhanh; chạy active scan có giới hạn và kiểm thử xác thực/ủy quyền cho các tuyến quan trọng trong staging đã cho phép. Active scan có thể thay đổi dữ liệu; không tự chạy vào production.
4. **Khi có báo cáo:** liên kết URL/endpoint DAST với controller/handler, file và rule SAST. Xác nhận từng phát hiện bằng bằng chứng thực tế, khắc phục nguyên nhân gốc rồi quét lại.
5. **Trước release:** áp dụng chính sách đối với **lỗi mới đã xác minh**, ghi nhận ngoại lệ có người phụ trách và hạn hết hiệu lực; lưu báo cáo phục vụ truy vết.

Nhịp thực thi thực tế thường là **SAST ở mỗi PR**, **DAST nhanh sau khi deploy staging**, và **DAST sâu theo lịch hoặc trước release lớn**. Lựa chọn tần suất theo độ nhạy của hệ thống, thời gian chạy và khả năng tạo môi trường thử nghiệm.

## 3. Thực hành đối chiếu một lỗ hổng do hai nguồn phát hiện

Giả sử dịch vụ Node.js có endpoint lấy đơn hàng theo mã do client cung cấp:

```javascript
// Ví dụ CÓ LỖ HỔNG, chỉ dùng trong môi trường học tập.
app.get('/api/orders', requireLogin, async (req, res) => {
  const sql = `SELECT * FROM orders WHERE code = '${req.query.code}'`;
  const result = await db.query(sql);
  res.json(result);
});
```

`req.query.code` là **source** không đáng tin cậy. `db.query(sql)` là **sink** thực thi câu lệnh. Việc nội suy `code` vào SQL tạo nguy cơ SQL injection. Ở SAST, Semgrep hoặc CodeQL có thể cảnh báo nếu rule và mô hình thư viện nhận diện được luồng dữ liệu này.

Khi kiểm tra staging, ZAP có thể phát hiện một biểu hiện bất thường tại `GET /api/orders?code=...`. Tuy nhiên, **HTTP 500 hoặc thông báo lỗi SQL đơn lẻ chưa đủ để kết luận có thể khai thác SQL injection**. Người triage cần kiểm tra bằng chứng, khả năng tái hiện ổn định trong môi trường cho phép, log ứng dụng và mối liên hệ với đoạn code.

Sửa lỗi tại nguyên nhân gốc bằng truy vấn có tham số:

```javascript
app.get('/api/orders', requireLogin, async (req, res) => {
  // Dấu ? chỉ minh họa; cú pháp tham số phụ thuộc driver SQL.
  const sql = 'SELECT * FROM orders WHERE code = ?';
  const result = await db.query(sql, [req.query.code]);
  res.json(result);
});
```

Sau khi sửa, cần chạy lại rule SAST và bài kiểm thử động đã tái hiện lỗi. Cảnh báo SAST biến mất chỉ chứng minh rule không còn khớp trong phạm vi đã phân tích; kiểm thử DAST thành công chỉ chứng minh hành vi rủi ro không còn tái hiện trong kịch bản đã thử. Để tránh tái phát, bổ sung kiểm thử regression có đầu vào đặc biệt và xác nhận dữ liệu trả về đúng theo mã đơn hàng.

### Trường hợp DAST làm lộ điểm mù của SAST: IDOR/BOLA

Một route khác có xác thực nhưng thiếu kiểm tra quyền sở hữu:

```javascript
// Ví dụ CÓ LỖ HỔNG: requireLogin chỉ kiểm tra đăng nhập.
app.get('/api/orders/:id', requireLogin, async (req, res) => {
  const order = await orders.findById(req.params.id);
  if (!order) return res.sendStatus(404);
  res.json(order);
});
```

- Chuẩn bị hai tài khoản thử nghiệm A và B; tạo `orderA` thuộc A, `orderB` thuộc B.
- A gọi API lấy `orderB`. Nếu nhận được dữ liệu của B dù A không có quyền, đây là bằng chứng mạnh về **Broken Object Level Authorization (BOLA/IDOR)**.
- Rule SAST chung không nhất thiết hiểu được quyền sở hữu trong mô hình dữ liệu. Ngược lại, ZAP quét không cấu hình hai phiên đăng nhập cũng rất dễ bỏ qua lỗi này.

Sửa bằng cách kiểm tra quyền theo đối tượng tại lớp nghiệp vụ hoặc truy vấn, ví dụ với ORM minh họa:

```javascript
const order = await orders.findOne({
  where: { id: req.params.id, ownerId: req.user.id }
});
if (!order) return res.sendStatus(404);
```

Nếu hệ thống có role như `admin`, phải áp dụng chính sách ủy quyền thực tế thay vì dùng một phép so sánh `ownerId` cho tất cả vai trò. Viết integration test để xác nhận A không đọc/sửa được đơn của B và các quyền hợp lệ vẫn hoạt động.

## 4. Đọc và hợp nhất kết quả mà không suy diễn quá mức

Mỗi công cụ trình bày bằng chứng khác nhau. Khi triage, chuẩn hóa thành một bản ghi có tối thiểu các cột sau:

| Trường | Ý nghĩa / ví dụ |
|---|---|
| `build` / `commit` | Commit SHA và phiên bản artifact đã được quét |
| `source` | `semgrep`, `codeql`, `zap`, `manual-test` |
| `identifier` | Rule ID/CWE; không xem CWE là ID duy nhất của lỗi |
| `location` | `src/orders.js:42` hoặc `GET /api/orders?code=...` |
| `evidence` | Code flow, đoạn code, request/response đã giảm thiểu dữ liệu nhạy cảm |
| `environment` | Nhánh, staging URL, cấu hình, role dùng khi quét |
| `confidence` / `status` | Độ tin cậy, đã xác minh/chưa xác minh/cảnh báo sai |
| `owner` / `due date` | Người sửa, mức ưu tiên và ngày xử lý |

**Đọc báo cáo SAST:** Với Semgrep, chú ý rule ID, đường dẫn/dòng, thông điệp của rule và ngữ cảnh đoạn code. Với CodeQL, kiểm tra đường đi dữ liệu từ source đến sink (nếu query cung cấp code flow) và liệu hàm làm sạch đã được mô hình hóa đúng chưa. Xem toàn bộ logic liên quan thay vì kết luận chỉ từ dòng bị tô sáng.

**Đọc báo cáo ZAP:** Với mỗi alert, xem URL, tham số, risk, confidence, evidence và request/response liên quan. Đối chiếu trạng thái xác thực, cấu hình endpoint, môi trường, dữ liệu thử nghiệm. Alert về thiếu security header thường có thể xác minh trực tiếp ở response; alert về injection cần xem mức độ chứng minh cụ thể và khả năng tái hiện.

| Tình huống sau khi đối chiếu | Cách xử lý |
|---|---|
| SAST cảnh báo và DAST tái hiện cùng lỗi | Ưu tiên sửa; lưu cả vị trí code và bằng chứng runtime; sau đó hồi quy cả hai phép kiểm tra |
| SAST cảnh báo, DAST không thấy | Kiểm tra DAST đã chạm đúng tuyến/role/điều kiện chưa; không tự đánh dấu false positive |
| Chỉ DAST cảnh báo | Kiểm tra cấu hình, code path, framework/third-party hoặc nghiệp vụ; bổ sung rule/test nếu cần |
| Cả hai im lặng | Chỉ kết luận *“chưa phát hiện trong phạm vi quét”*; đánh giá lại độ bao phủ và kiểm thử bổ sung |

Không nên tự động gộp hai cảnh báo chỉ vì chúng có chung CWE: hai endpoint có thể mắc hai lỗi riêng biệt. Chỉ gộp khi có bằng chứng cùng **nguyên nhân gốc**, cùng tài nguyên/call path hoặc cùng thay đổi khắc phục. Việc gộp giúp ưu tiên và đo tiến độ nhưng không được xóa dấu vết của từng kết quả gốc.

### Phân biệt cảnh báo sai, chưa xác minh và bỏ sót

- **False positive (cảnh báo sai):** có bằng chứng cụ thể rằng điều kiện nguy hiểm không tồn tại, ví dụ giá trị đã được ràng buộc bằng prepared statement; reviewer phải kiểm tra đúng driver và đúng đường đi dữ liệu.
- **Needs verification (cần xác minh):** bằng chứng chưa đủ, không có quyền truy cập hoặc thiếu dữ liệu để tái hiện. Đây **không phải** false positive.
- **False negative (bỏ sót):** lỗ hổng tồn tại nhưng công cụ không nêu ra, có thể do rule không hỗ trợ, không quét nhánh mã, thiếu đăng nhập hoặc thiếu test scenario.
- **Accepted risk (chấp nhận rủi ro):** nguy cơ có thật nhưng được chấp nhận có thời hạn và kiểm soát bù trừ, không được đổi nhãn thành false positive.

Khi suppression/waiver, ghi rõ lý do, bằng chứng, người phê duyệt, phạm vi và ngày hết hạn. Tránh tắt toàn bộ rule chỉ để pipeline chuyển sang màu xanh. Đối với cảnh báo sai lặp lại, cải tiến model của rule hoặc test fixture; đối với bỏ sót, bổ sung đường đi, tài khoản và trường hợp kiểm thử.

## 5. Đưa SAST/DAST vào CI/CD với Semgrep, CodeQL và ZAP

### SAST: kiểm tra sớm và giữ báo cáo có thể truy vết

Ví dụ chạy Semgrep từ thư mục source (cần cài Semgrep và quyền tải rule phù hợp):

```bash
semgrep scan --config auto --json --output semgrep.json .
```

Lệnh này minh họa cách sinh báo cáo JSON. Trong CI thực tế, nên chọn và cố định bộ rule phù hợp ngôn ngữ/framework, kiểm soát phiên bản công cụ và thiết lập cơ chế fail theo chính sách thay vì giả định tất cả cảnh báo đều là lỗi nghiêm trọng. Tùy cấu hình, cần dùng tùy chọn báo lỗi hoặc bước đánh giá report riêng để pipeline có thể fail theo ngưỡng đã định.

Với **CodeQL**, quy trình thông thường là xác định ngôn ngữ và cách build, tạo/phân tích database theo query suite phù hợp, sau đó xuất kết quả (thường qua SARIF trong tích hợp CI). Xem code flow để tìm nguyên nhân gốc; không mặc định một kết quả CodeQL trùng với một cảnh báo Semgrep chỉ vì cùng CWE.

**Cấu hình PR hợp lý:** quét phần mã thay đổi và baseline hiện tại, ưu tiên lỗi mới có mức rủi ro cao; đưa kết quả vào code review dưới dạng link đến báo cáo hoặc annotation; vẫn giữ quét toàn repository theo lịch để tìm lỗi cũ và ảnh hưởng của rule mới.

### DAST: quét đúng ứng dụng đã triển khai và đúng quyền

Ví dụ dùng OWASP ZAP Baseline Scan trên staging đã được cấp phép:

```bash
# STAGING_URL trỏ tới môi trường staging cô lập đã sẵn sàng.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t "$STAGING_URL" -J zap-report.json -r zap-report.html
```

Lệnh trên mang tính minh họa cho shell kiểu Bash/Linux (chẳng hạn runner Ubuntu); đường dẫn mount phải được điều chỉnh nếu dùng Windows. Baseline chủ yếu thu thập trang và chạy passive checks; nó **không thay thế** active scan hoặc kiểm thử quyền truy cập. Các mã thoát của ZAP có thể phân biệt lỗi công cụ, WARN và FAIL tùy cấu hình; CI phải đọc chính sách exit code/report thay vì coi mọi exit code khác 0 là một lỗ hổng được xác minh.

Để tăng độ bao phủ DAST, cần cung cấp OpenAPI/route inventory, thiết lập context đăng nhập và tài khoản cho từng role, kiểm tra token/session, cho phép spider tìm được tuyến quan trọng. Chỉ chạy active scan, fuzzing hoặc các bài kiểm tra có tác động trên **môi trường được phép**, dùng dữ liệu giả, giới hạn tốc độ/phạm vi và bảo đảm có khả năng khôi phục trạng thái.

### Chính sách quality gate gợi ý

| Điểm kiểm tra | Điều kiện nên áp dụng | Khi có vấn đề |
|---|---|---|
| Pull request — SAST | Không thêm lỗi Critical/High mới đã xác minh; rule chất lượng và độ phủ tối thiểu hợp lý | Chặn merge theo chính sách, giao chủ sở hữu, yêu cầu sửa hoặc waiver có hạn |
| Sau deploy staging — DAST nhanh | Endpoint thiết yếu truy cập được; không có vấn đề nghiêm trọng mới được xác nhận | Chặn promote và yêu cầu tái hiện/sửa |
| Quét sâu theo lịch | Active scan có phạm vi, xác thực nhiều role, báo cáo và test regression | Tạo ticket có bằng chứng, ưu tiên theo mức tác động và khả năng bị khai thác |
| Trước release | Rà lại các phát hiện chưa xử lý, tuổi tồn đọng và hạn waiver | Release owner quyết định trên bằng chứng, ghi nhận rủi ro còn lại |

Một pipeline có thể ghi nhận alert dạng *needs verification* mà chưa chặn mọi thay đổi; ngược lại, một lỗi nghiêm trọng đã tái hiện cần được xử lý ngay dù rule của công cụ báo mức độ thấp. Chính sách phải nêu rõ ai có quyền xác minh, ai phê duyệt ngoại lệ và thời hạn xử lý.

### Dữ liệu và bí mật trong quá trình quét

Request/response và báo cáo DAST có thể chứa session cookie, token hoặc dữ liệu người dùng. Dùng tài khoản test, ẩn/loại dữ liệu nhạy cảm trước khi lưu artifact, đặt thời hạn giữ báo cáo và giới hạn quyền xem. Không cho scanner làm việc vượt danh sách host/đường dẫn được duyệt. Luôn ghi lại phiên bản công cụ/rule và commit để các kết quả trước sau so sánh được.

## 6. Bài thực hành nhỏ: lập bản đồ bằng chứng

**Bối cảnh:** Nhóm chuẩn bị phát hành API đơn hàng. Bạn có source code, staging với tài khoản A/B, Semgrep hoặc CodeQL, và ZAP. Mục tiêu là chứng minh các phép kiểm tra bổ sung cho nhau.

1. **Lập phạm vi:** ghi `GET /api/orders`, `GET /api/orders/:id`, role A/B, trạng thái đăng nhập, commit SHA và staging URL. Chỉ dùng dữ liệu giả.
2. **Chạy SAST:** kiểm tra route lấy đơn hàng theo mã; ghi rule ID, file/dòng, source/sink, điều kiện được rule phát hiện. Nếu không ra cảnh báo, ghi rõ rule/phiên bản và phạm vi quét.
3. **Chạy DAST:** quét staging bằng ZAP; ghi alert, risk/confidence, endpoint và bằng chứng. Thực hiện kiểm thử A truy cập đơn hàng thuộc B bằng script/integration test có kiểm soát.
4. **Đối chiếu:** nhóm phát hiện theo nguyên nhân gốc; với mỗi phát hiện quyết định `confirmed`, `needs verification`, `false positive` hoặc `accepted risk` (nếu có phê duyệt). Không đổi nhãn chỉ để giảm tổng số lỗi.
5. **Khắc phục và hồi quy:** sửa truy vấn bằng parameter binding; thêm kiểm tra ủy quyền theo đối tượng; chạy lại SAST, ZAP và test chéo tài khoản. Ghi kết quả trước/sau của cùng commit hoặc artifact.

Mẫu ghi chép ngắn:

| Phát hiện | SAST | DAST / kiểm thử động | Bằng chứng xác minh | Hành động |
|---|---|---|---|---|
| Nguy cơ SQL injection ở `/api/orders` | Có thể chỉ ra chuỗi SQL ghép dữ liệu từ `req.query.code` | Có thể quan sát dấu hiệu tại endpoint đã quét | Kiểm tra luồng source → sink và khả năng tái hiện trong staging | Bind tham số, thêm regression test |
| A đọc đơn của B | Rule chung có thể bỏ sót quyền sở hữu | Test hai tài khoản thấy dữ liệu vượt quyền | Response trả dữ liệu B khi dùng phiên A | Kiểm tra quyền theo đối tượng, test phủ role |
| Cookie thiếu `Secure` tại staging HTTPS | Không chắc thấy cấu hình reverse proxy | ZAP quan sát response header | `Set-Cookie` thực tế thiếu thuộc tính | Cập nhật cấu hình, xác minh lại |

### Câu hỏi tự kiểm tra

1. **DAST không báo SQL injection nhưng SAST tìm thấy dữ liệu chưa tin cậy đi vào SQL. Có đóng cảnh báo không?** Không. Cần đọc code flow, kiểm tra khả năng tham số hóa và xác minh endpoint/role/điều kiện quét; DAST có thể chưa chạm tới luồng lỗi.
2. **SAST và ZAP đều không báo BOLA. Ứng dụng đã an toàn về phân quyền chưa?** Chưa thể kết luận. Cần kiểm thử chính sách truy cập bằng nhiều tài khoản và tài nguyên thực tế.
3. **Có nên chặn CI vì mọi ZAP WARN?** Không mặc định. Phải định nghĩa ngưỡng, xác minh mức độ và xem trường hợp cụ thể; duy trì cơ chế xử lý cho các phát hiện chưa xác minh.

## 7. Những giới hạn cần nhớ

- SAST phụ thuộc rule, hỗ trợ ngôn ngữ và khả năng phân tích luồng dữ liệu; DAST phụ thuộc phạm vi được quét, trạng thái đăng nhập, seed data và hành vi runtime.
- Bảo mật ứng dụng còn cần kiểm thử đơn vị/tích hợp về quyền, đánh giá thiết kế, review mã, secret scanning, SCA, kiểm tra hạ tầng/cấu hình và kiểm thử thủ công theo mức độ rủi ro.
- **Độ bao phủ hữu ích hơn số lượng alert:** theo dõi tỷ lệ endpoint quan trọng đã được kiểm tra theo role, số lỗi mới đã xác minh, tỷ lệ cảnh báo sai sau triage, thời gian khắc phục và lỗi tái phát. Đếm endpoint chỉ là chỉ số gần đúng, không phản ánh đầy đủ số nhánh nghiệp vụ được thử.
- Bằng chứng từ hai công cụ đáng tin cậy nhất khi cùng gắn với **một phiên bản artifact**, môi trường được ghi nhận và kịch bản tái hiện có thể chạy lại.

Khi được phối hợp đúng, SAST giúp nhóm phát hiện và sửa nguy cơ ngay lúc viết code; DAST kiểm tra giả định đó trong ứng dụng vận hành và tìm vấn đề chỉ lộ ra ở runtime. Giá trị của việc kết hợp nằm ở **khả năng truy nguyên, xác minh và khắc phục khoảng trống phát hiện**, không nằm ở việc chạy thêm công cụ cho đủ danh sách.
