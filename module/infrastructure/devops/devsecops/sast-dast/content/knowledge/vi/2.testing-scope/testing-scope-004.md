# Chuyển yêu cầu bảo mật thành tiêu chí kiểm chứng được

## 1. Từ mong muốn “ứng dụng an toàn” đến câu hỏi có thể trả lời

Trong DevSecOps, một yêu cầu như “API phải an toàn”, “không được có SQL Injection” hay “chỉ người được phép mới xem được đơn hàng” là điểm khởi đầu, chưa đủ để xây dựng kế hoạch kiểm thử. Nếu không xác định rõ **đối tượng, hành vi, điều kiện và kết quả mong đợi**, nhóm phát triển và nhóm kiểm thử có thể hiểu cùng một câu theo nhiều cách. Khi đó, cả SAST (phân tích bảo mật tĩnh) và DAST (kiểm thử bảo mật động) đều dễ tạo nhiều cảnh báo nhưng ít bằng chứng để kết luận yêu cầu đã được đáp ứng.

**Tiêu chí kiểm chứng được** (*verifiable security criterion*) là một phát biểu đủ cụ thể để người khác tái hiện phép kiểm tra, quan sát kết quả và quyết định **đạt, không đạt hoặc chưa đủ bằng chứng**. Tiêu chí có thể được xác minh bằng test tự động, phân tích mã, quan sát ứng dụng đang chạy, kiểm tra cấu hình hoặc rà soát thủ công. Không phải yêu cầu nào cũng kiểm chứng đầy đủ bằng duy nhất một công cụ.

Ví dụ:

> Yêu cầu ban đầu: “Người dùng không được xem đơn hàng của người khác.”
>
> Tiêu chí kiểm chứng: “Trong môi trường staging, khi tài khoản khách hàng A gửi `GET /api/orders/{id}` với ID đơn hàng thuộc khách hàng B, API phải trả `404` theo hợp đồng API, không trả về thông tin đơn hàng B và không thay đổi dữ liệu. Khi A yêu cầu đơn của chính A, API trả `200` cùng dữ liệu được phép hiển thị.”

Ở đây có thể tạo hai tài khoản, hai đơn hàng, hai yêu cầu HTTP và kiểm tra cả **mã trạng thái, nội dung phản hồi lẫn trạng thái dữ liệu**. Việc dùng `404` để tránh tiết lộ sự tồn tại của đơn hàng chỉ là quyết định của **hợp đồng API minh họa**; hệ thống khác có thể quy định `403`, miễn chính sách được mô tả và kiểm thử nhất quán.

Sau bài học, người học cần có khả năng:

- Chuyển một yêu cầu bảo mật tổng quát thành các tiêu chí quan sát được, có điều kiện và ngưỡng đạt rõ ràng.
- Xác định ranh giới kiểm thử, mức độ ưu tiên, dữ liệu và tài khoản cần chuẩn bị.
- Chọn bằng chứng phù hợp từ **Semgrep/CodeQL (SAST)**, **OWASP ZAP (DAST)**, kiểm thử API và review thủ công.
- Thiết kế ma trận truy vết từ rủi ro đến yêu cầu, ca kiểm thử, kết quả và lỗi cần xử lý.
- Đưa các phép kiểm chứng có giá trị vào CI/CD, xử lý kết quả mơ hồ và cảnh báo sai mà không bỏ sót rủi ro.

## 2. Phân biệt yêu cầu, tiêu chí, ca kiểm thử và bằng chứng

Các khái niệm liên quan nhưng không đồng nghĩa:

| Thành phần | Câu hỏi trả lời | Ví dụ cho API đơn hàng |
|---|---|---|
| **Tài sản / rủi ro** | Cái gì cần bảo vệ? Điều gì có thể xảy ra? | Dữ liệu đơn hàng có thể bị người dùng khác truy cập |
| **Yêu cầu bảo mật** | Hệ thống phải bảo đảm thuộc tính nào? | Khách hàng chỉ được truy cập đơn hàng mình sở hữu |
| **Tiêu chí chấp nhận bảo mật** | Khi nào có thể nói yêu cầu đạt? | A truy cập đơn B bị từ chối và không lộ dữ liệu; A đọc đơn A thành công |
| **Ca kiểm thử** | Thao tác cụ thể nào tạo ra bằng chứng? | Gửi yêu cầu với token A đến ID đơn của B; kiểm tra response |
| **Bằng chứng** | Điều gì cho thấy phép kiểm tra đã thực hiện? | Test result, request/response đã làm sạch, commit, môi trường, thời điểm |
| **Quyết định** | Kết quả có được chấp nhận? | PASS, FAIL, BLOCKED hoặc NEEDS_REVIEW kèm lý do |

Một **rule SAST trùng khớp** hoặc một **alert DAST** chỉ là phát hiện cần xem xét. Nó không tự động tương đương một ca kiểm thử đã xác nhận, cũng không chứng minh toàn bộ yêu cầu bảo mật đạt hoặc không đạt. Ngược lại, không có cảnh báo cũng không có nghĩa là đã bao phủ mọi luồng và mọi quyền truy cập.

### 2.1. Cấu trúc đề xuất cho một tiêu chí

Có thể viết theo mẫu:

**Trong [môi trường/phiên bản], với [vai trò, dữ liệu và trạng thái ban đầu], khi [hành động hoặc đầu vào], hệ thống phải [hành vi quan sát được] trong [ngưỡng/điều kiện đo] và phải lưu [loại bằng chứng].**

Để tiêu chí thực sự có thể thực thi, ghi thêm các thuộc tính:

| Thuộc tính | Nội dung cần làm rõ |
|---|---|
| **Mã định danh** | `SEC-AC-01`, `SEC-IN-02` để liên kết với yêu cầu, commit và defect |
| **Phạm vi** | Endpoint, màn hình, thành phần, nhánh code, role, môi trường |
| **Mối đe dọa/thuộc tính** | Ví dụ truy cập trái phép, injection, rò rỉ thông tin; tính bí mật/toàn vẹn/sẵn sàng |
| **Tiền điều kiện** | Dữ liệu thử, tài khoản, trạng thái session, bản build, phụ thuộc đã hoạt động |
| **Phép kiểm tra** | SAST, DAST, integration test, review hoặc phối hợp nhiều kỹ thuật |
| **Oracle** | Kết quả kỳ vọng cụ thể: status, header, payload, state, event, đường đi code |
| **Tiêu chí đạt/không đạt** | Điều kiện quyết định, ngoại lệ cho phép và người phê duyệt |
| **Dấu vết** | File báo cáo, case ID, thời gian, commit SHA, môi trường và người phụ trách |

*Oracle* là cơ sở quyết định một kết quả đúng hay sai. Nếu không có oracle, câu “ZAP quét xong” chỉ cho biết có hoạt động quét, chưa nói ứng dụng có đáp ứng chính sách bảo mật hay không.

## 3. Quy trình chuyển đổi yêu cầu thành tiêu chí

```mermaid
flowchart LR
    A[Yêu cầu kinh doanh và tài sản] --> B[Phân tích rủi ro và ranh giới tin cậy]
    B --> C[Phát biểu yêu cầu bảo mật]
    C --> D[Viết tiêu chí quan sát được]
    D --> E[Chọn SAST, DAST và test bổ trợ]
    E --> F[Chuẩn bị dữ liệu, môi trường, oracle]
    F --> G[Chạy kiểm chứng và thu bằng chứng]
    G --> H{Kết quả đủ tin cậy?}
    H -- Chưa --> I[Làm rõ phạm vi hoặc bổ sung test]
    I --> D
    H -- Có --> J[PASS, FAIL hoặc ngoại lệ có kiểm soát]
```

### Bước 1 — Xác định tài sản và bề mặt có thể bị tác động

Liệt kê dữ liệu, chức năng và thành phần cần bảo vệ: thông tin tài khoản, đơn hàng, token, API thanh toán, công cụ quản trị, tệp tải lên và những giao tiếp giữa các dịch vụ. Xác định ai được phép truy cập, từ đâu và trong tình trạng nào. Cần phân biệt **bề mặt đã được kiểm tra** với **bề mặt chưa thể kiểm tra**.

Ví dụ, `/api/orders/{id}` phục vụ khách hàng đã đăng nhập; `/api/admin/orders` phục vụ nhân viên vận hành. Cùng một mã `200` có thể đúng với vai trò này nhưng là lỗi nghiêm trọng với vai trò khác.

### Bước 2 — Gắn yêu cầu với rủi ro cụ thể

Từ mục tiêu như “bảo mật dữ liệu đơn hàng”, đặt các câu hỏi: người dùng khác có đọc được không; token hết hạn có còn dùng được không; dữ liệu nhập có tới câu SQL bằng đường không an toàn không; cookie có thể bị lộ qua kết nối không mã hóa không?

Ưu tiên theo **tác động, khả năng xảy ra, mức phơi bày, độ nhạy dữ liệu và tầm quan trọng nghiệp vụ**. Có thể tham khảo OWASP ASVS hoặc OWASP Top 10 như nguồn gợi ý nhóm kiểm soát, nhưng phải chọn phiên bản và nội dung phù hợp với hệ thống; các danh sách này không thay thế yêu cầu thực tế của sản phẩm.

### Bước 3 — Viết tiêu chí với kết quả quan sát được

Thay các từ khó định lượng như *đủ mạnh*, *tốt*, *an toàn*, *không thể bị tấn công* bằng hành vi có thể kiểm tra. Với tiêu chí về hiệu năng hoặc giới hạn truy cập, xác định rõ đơn vị đo, cửa sổ thời gian, điểm bắt đầu đếm và cách khởi tạo lại dữ liệu.

| Phát biểu khó kiểm chứng | Tiêu chí có thể kiểm chứng |
|---|---|
| “API bảo mật tốt” | Mỗi endpoint đọc dữ liệu riêng tư trong danh sách phạm vi phải từ chối request không có token theo hợp đồng API và không trả nội dung riêng tư |
| “Không có SQL Injection” | Các đường đi từ input HTTP đến lời gọi SQL trong phạm vi code phải được rà soát về tham số hóa; ca kiểm thử API với dữ liệu không hợp lệ không được làm lộ lỗi SQL hay trả dữ liệu ngoài phạm vi cho phép |
| “Phiên đăng nhập an toàn” | Cookie phiên trong phản hồi đăng nhập HTTPS phải có `Secure`, `HttpOnly` và cấu hình `SameSite` theo chính sách của sản phẩm |
| “Chống thử mật khẩu liên tục” | Theo chính sách ví dụ, từ lần đăng nhập thất bại thứ sáu trong cửa sổ 60 giây cho cùng tài khoản thử, hệ thống phải áp dụng phản hồi giới hạn đã định và ghi sự kiện không chứa mật khẩu |
| “Không lộ dữ liệu nhạy cảm” | Phản hồi lỗi xác thực và log ứng dụng trong ca kiểm thử không chứa token gốc, mật khẩu hay thông tin cá nhân được liệt kê trong chính sách |

Các giá trị như **6 lần/60 giây** là **giả định của một sản phẩm minh họa**, không phải ngưỡng bảo mật chung. Ngưỡng thật phải được xác định từ mô hình đe dọa, yêu cầu nghiệp vụ, khả năng chịu tải và nguy cơ gây từ chối dịch vụ cho người dùng hợp lệ.

### Bước 4 — Chọn phương pháp tạo bằng chứng

Một tiêu chí có thể cần nhiều phép kiểm tra bổ sung cho nhau. Chẳng hạn SAST hỗ trợ tìm đường đi dữ liệu tới SQL, nhưng chỉ DAST hoặc integration test mới cho thấy API đang chạy thực sự trả kết quả thế nào. Một lỗi phân quyền cần ca kiểm thử với vai trò và tài nguyên khác nhau; chạy ZAP Baseline mà không có tài khoản thử sẽ không đủ.

### Bước 5 — Định nghĩa trạng thái và cơ chế xử lý ngoại lệ

Nhóm cần thống nhất ý nghĩa:

- **PASS**: ca kiểm tra đã chạy đúng phạm vi và tất cả oracle bắt buộc đều đạt, có bằng chứng hợp lệ.
- **FAIL**: quan sát được hành vi vi phạm tiêu chí với bằng chứng tái hiện được.
- **BLOCKED**: không thực hiện được phép kiểm tra do thiếu môi trường, tài khoản, dữ liệu, quyền hoặc công cụ.
- **NEEDS_REVIEW**: có cảnh báo hoặc kết quả mâu thuẫn, chưa đủ thông tin để kết luận.
- **ACCEPTED_RISK**: ngoại lệ đã được người có thẩm quyền chấp nhận, có lý do, giới hạn và ngày xem xét lại; **không được ghi như PASS**.

## 4. Ma trận truy vết: nối yêu cầu với phép kiểm thử

Một **ma trận truy vết** (*requirements traceability matrix*) giúp phát hiện yêu cầu chưa có test, test không gắn rủi ro cụ thể hoặc một alert bị hiểu sai thành toàn bộ tiêu chí. Bảng sau là mẫu cho ứng dụng web có API đơn hàng:

| ID | Yêu cầu / rủi ro | Tiêu chí kiểm chứng tóm tắt | Kỹ thuật chính | Bằng chứng cần có |
|---|---|---|---|---|
| `SEC-AC-01` | Truy cập trái phép đơn hàng | A đọc đơn B bị từ chối, không lộ dữ liệu; A đọc đơn A thành công | API integration test, DAST có phiên | Request/response, test result, dữ liệu thuộc sở hữu A/B |
| `SEC-AUTH-02` | Sử dụng token không hợp lệ | Thiếu, sửa sai hoặc hết hạn token → bị từ chối theo hợp đồng API | API test, DAST | Trạng thái, payload, log đã làm sạch |
| `SEC-INJ-03` | Dữ liệu không tin cậy đến SQL | Query trong các luồng nhạy cảm dùng tham số hóa; input lỗi không gây rò rỉ | Semgrep/CodeQL, API test | Rule/result, source–sink, test với input bất thường |
| `SEC-SES-04` | Cookie phiên thiếu bảo vệ | Cookie HTTPS có các thuộc tính theo chính sách session | DAST, kiểm tra cấu hình | Header `Set-Cookie` đã che giá trị phiên |
| `SEC-ERR-05` | Rò rỉ thông tin trong lỗi | Lỗi `4xx`/`5xx` của các ca đã định không trả stack trace, secret hay SQL nội bộ | API test, DAST | Response đã làm sạch, chỉ dấu log tương ứng |
| `SEC-RATE-06` | Thử mật khẩu tự động | Sau số lần sai được quy định, chính sách giới hạn được kích hoạt và hồi phục đúng | Integration test động | Counter, timestamp, phản hồi và trạng thái hồi phục |
| `SEC-LOG-07` | Thiếu dấu vết truy cập bị từ chối | Sự kiện từ chối truy cập quan trọng có mã tương quan, không có token gốc | Integration test, rà soát log | Event ID, log được che dữ liệu nhạy cảm |
| `SEC-CFG-08` | Cấu hình HTTP không phù hợp | Endpoint HTTPS trong phạm vi có các security header yêu cầu | ZAP, test cấu hình | Header thực tế, URL, bản deploy |

Không bắt buộc có đúng tám yêu cầu này ở mọi dự án. Việc lựa chọn phải dựa trên **kiến trúc, dữ liệu, mức rủi ro và hợp đồng API**. Ma trận là một tài liệu sống: khi thêm endpoint, role, cơ chế session hay yêu cầu bảo mật, phải cập nhật các dòng liên quan và ca kiểm thử.

## 5. Ví dụ đầy đủ: tiêu chí phân quyền cho API đơn hàng

### 5.1. Xác định phạm vi và dữ liệu thử

Giả sử dịch vụ bán hàng có endpoint `GET /api/orders/{id}`. Phạm vi được kiểm tra là **bản build đã triển khai ở staging** với dữ liệu giả, gồm hai khách hàng độc lập:

| Tài nguyên/phiên | Chủ sở hữu | Giá trị minh họa |
|---|---|---|
| Token `customerA` | Khách hàng A | Token hợp lệ của A, sinh bởi fixture |
| Token `customerB` | Khách hàng B | Token hợp lệ của B, sinh bởi fixture |
| Đơn hàng `orderA` | Khách hàng A | ID do fixture tạo, không hard-code dữ liệu thật |
| Đơn hàng `orderB` | Khách hàng B | ID do fixture tạo, không hard-code dữ liệu thật |

Xác định thêm: endpoint bắt buộc xác thực, khách hàng không được đọc đơn của người khác, tài khoản A/B có quyền cùng cấp, và yêu cầu đọc không được làm thay đổi trạng thái đơn. Các endpoint quản trị sẽ có **ma trận quyền riêng**; không tự suy quyền admin từ kết quả kiểm thử khách hàng.

### 5.2. Viết tiêu chí và ca kiểm thử

`SEC-AC-01` có thể triển khai thành các kịch bản Gherkin:

```gherkin
Feature: Quyền đọc đơn hàng của khách hàng

  Background:
    Given staging đã có khách hàng A và B
    And tồn tại đơn hàng orderA do A sở hữu
    And tồn tại đơn hàng orderB do B sở hữu

  Scenario: Khách hàng đọc đơn của chính mình
    When A gửi GET /api/orders/{orderA} với token hợp lệ
    Then API trả 200
    And response chứa đúng thông tin được phép của orderA

  Scenario: Khách hàng không đọc được đơn của người khác
    When A gửi GET /api/orders/{orderB} với token hợp lệ
    Then API trả 404 theo hợp đồng API
    And response không chứa dữ liệu của orderB
    And orderB không bị sửa đổi

  Scenario: Người chưa đăng nhập không đọc được đơn
    When gửi GET /api/orders/{orderA} không kèm token
    Then API trả 401
    And response không chứa dữ liệu của orderA
```

Từ các kịch bản này, có thể viết automation test ở mức HTTP. Pseudocode Python dưới đây dùng fixture để giảm phụ thuộc vào dữ liệu cố định:

```python
def test_customer_cannot_read_other_customer_order(api, fixture):
    token_a = fixture.token_for("customerA")
    order_b = fixture.order_for("customerB")
    before = fixture.read_order_state(order_b.id)

    response = api.get(
        f"/api/orders/{order_b.id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )

    assert response.status_code == 404  # Hợp đồng API minh họa
    assert order_b.private_marker not in response.text
    assert fixture.read_order_state(order_b.id) == before
```

Đây là **pseudocode mô tả ý tưởng**, không phải một bài test có thể chạy ngay: `api` và `fixture` là giao diện do dự án tự triển khai. Để kiểm thử chắc chắn hơn, nên xác minh toàn bộ trường nhạy cảm được liệt kê trong chính sách, không chỉ một chuỗi đánh dấu. Cũng cần kiểm tra **liệt kê đơn hàng, tải tệp hóa đơn, cập nhật và xóa đơn** nếu các API đó tồn tại; việc một endpoint GET đạt không chứng minh toàn bộ cơ chế phân quyền an toàn.

### 5.3. Tạo bằng chứng đủ để quyết định

Một bản ghi kết quả đạt có thể chứa:

```yaml
criterion_id: SEC-AC-01
environment: staging
build_ref: "<commit-sha>"
test_case: customer_cannot_read_other_customer_order
test_data: "fixture-set-2026-12"
expected: "404; no orderB data; no state change"
observed: "404; no orderB data; no state change"
result: PASS
evidence: "<private-ci-artifact-reference>"
```

Các chuỗi trong dấu `<...>` là **chỗ dành cho giá trị do pipeline cung cấp**. Không đưa token thật, PII hoặc toàn bộ response chứa thông tin nhạy cảm vào báo cáo công khai. Kết quả `PASS` ở đây chỉ áp dụng cho **test case, bản build và phạm vi được ghi**, không khẳng định mọi đường truy cập đơn hàng đều an toàn.

## 6. Ví dụ kết hợp SAST và DAST cho yêu cầu chống SQL Injection

Yêu cầu ban đầu “Không được có SQL Injection” quá rộng để kết luận chỉ bằng một lần quét. Có thể chia thành hai lớp tiêu chí:

1. **Tiêu chí về mã (`SEC-INJ-03A`):** các điểm gọi SQL trong phạm vi API đơn hàng phải dùng tham số hóa cho giá trị đến từ request, hoặc có cơ chế tương đương được kiểm chứng; không có đường đi mới từ nguồn dữ liệu HTTP tới điểm thực thi truy vấn không an toàn theo bộ quy tắc và phạm vi đã chọn.
2. **Tiêu chí hành vi (`SEC-INJ-03B`):** với bộ đầu vào hợp lệ, không hợp lệ và bất thường đã định nghĩa trên staging, endpoint phải từ chối dữ liệu sai định dạng theo hợp đồng API, không trả dữ liệu ngoài quyền và không phát lộ SQL, stack trace hay secret trong phản hồi.

Ví dụ có rủi ro trong mã:

```js
// Ví dụ không an toàn: userId được ghép trực tiếp vào cú pháp SQL.
const result = await db.query(
  `SELECT id FROM users WHERE id = ${req.query.userId}`
);
```

Một cách sửa phù hợp với driver PostgreSQL hỗ trợ placeholder:

```js
// Tách giá trị từ request khỏi cú pháp truy vấn.
const result = await db.query(
  'SELECT id FROM users WHERE id = $1',
  [req.query.userId]
);
```

Phần mềm vẫn cần kiểm tra **kiểu, miền giá trị và quyền truy cập** theo thiết kế API. Tham số hóa truy vấn xử lý một nguy cơ quan trọng nhưng không thay thế các kiểm soát khác.

### 6.1. SAST tạo bằng chứng gì?

Với **Semgrep** hoặc **CodeQL**, cần ghi rõ repository, commit, đường dẫn mã, rule hoặc truy vấn phân tích, version của công cụ và phạm vi ngôn ngữ. Một kết quả có thể cho thấy đường truyền từ `req.query.userId` đến `db.query()` hoặc trùng mẫu ghép chuỗi đáng ngờ. Tuy nhiên, khả năng phát hiện thực tế phụ thuộc vào **bộ quy tắc, cấu hình và mức hiểu biết của công cụ về thư viện**.

Ví dụ lệnh minh họa khi Semgrep CLI đã được cài:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

Trong môi trường CI nên quản lý bộ quy tắc và thay đổi cấu hình có chủ đích để kết quả tái hiện được. **Không quy định “0 findings ở toàn dự án” làm bằng chứng duy nhất**: có cảnh báo cũ chưa sửa, rule chưa bao phủ, hoặc cảnh báo sai. Tiêu chí phải nói rõ nhóm phát hiện nào cần xem xét và điều kiện chặn đối với phát hiện mới.

### 6.2. DAST và kiểm thử API tạo bằng chứng gì?

Trên staging, chạy kiểm tra với **đầu vào sai kiểu, thiếu trường, giá trị biên và dữ liệu không hợp lệ đã được phê duyệt**; quan sát mã HTTP, payload, log được làm sạch, trạng thái dữ liệu và hành vi của ứng dụng. OWASP ZAP hỗ trợ phát hiện nhiều vấn đề web/API, nhưng cần khai báo phạm vi và phương án khám phá endpoint phù hợp; với endpoint cần đăng nhập phải cấu hình context, token và dữ liệu thử.

Một kết quả động “không phát hiện vấn đề” chỉ có giá trị trong phạm vi request và trạng thái đã thực sự kiểm tra. Nếu phát hiện lỗi SQL nội bộ trong phản hồi, phải tạo defect và xác minh nguyên nhân; nếu request trả `400` như dự kiến thì đó là bằng chứng cho **ca cụ thể**, chưa đủ chứng minh không thể có SQL Injection trong toàn bộ ứng dụng.

### 6.3. Ghép bằng chứng trước khi quyết định

| Quan sát | Cách diễn giải đúng | Hành động |
|---|---|---|
| SAST chỉ ra luồng HTTP → SQL có ghép chuỗi | Có khả năng tồn tại đường đi nguy hiểm trong mã | Xem source–sink, kiểm tra đường đi, sửa hoặc chứng minh không áp dụng |
| DAST quan sát thông báo lỗi SQL từ API | Có biểu hiện runtime đáng điều tra | Ghi request/response đã làm sạch, xác minh và sửa nguyên nhân |
| SAST không có cảnh báo nhưng API có lỗi bảo mật | Có thể là false negative hoặc chưa bao phủ rule | Bổ sung test, rule hoặc review mã cần thiết |
| SAST cảnh báo nhưng đường đi đã được kiểm soát | Có khả năng là false positive, chưa thể kết luận từ nhãn | Chứng minh control trên mọi nhánh liên quan; ghi lý do nếu suppress |
| Cả hai không có cảnh báo | Không có bằng chứng lỗi trong **phạm vi đã kiểm tra** | Tiếp tục duy trì test hồi quy và đánh giá phần chưa bao phủ |

## 7. Thiết kế bộ ca kiểm thử đủ mạnh

Một bộ kiểm thử có giá trị không chỉ gồm ca hợp lệ. Để làm rõ phạm vi, xây dựng các **chiều kiểm thử** (*test dimensions*) phù hợp với rủi ro:

| Chiều | Trường hợp cần nghĩ đến | Kết quả cần xác minh |
|---|---|---|
| **Vai trò** | Chưa đăng nhập, khách A, khách B, nhân viên quản trị | Phân quyền đúng từng hành động |
| **Quyền sở hữu** | Tài nguyên của mình, người khác, không tồn tại, khác tenant | Không lộ dữ liệu hoặc sự tồn tại ngoài chính sách |
| **Trạng thái phiên** | Token hợp lệ, thiếu, hết hạn, bị thu hồi | Từ chối theo hợp đồng API; không trả dữ liệu riêng tư |
| **Định dạng dữ liệu** | Đúng kiểu, sai kiểu, thiếu, rỗng, quá dài, ở giá trị biên | Validation nhất quán, không lộ lỗi nội bộ |
| **Trạng thái quy trình** | Đơn mới, đang xử lý, đã hủy, hoàn tất | Chỉ cho phép chuyển trạng thái hợp lệ |
| **Điều kiện thực thi** | HTTPS qua proxy, cấu hình cookie, nhiều request liên tiếp | Thuộc tính session và giới hạn theo chính sách |
| **Ghi nhận sự kiện** | Truy cập bị từ chối, lỗi đăng nhập, vi phạm giới hạn | Có log cần thiết, không ghi token/secret thô |

Chọn các tổ hợp có ý nghĩa theo rủi ro; không nhất thiết thử toàn bộ tích Descartes của các chiều. Dùng **phân lớp tương đương**, **giá trị biên** và **ma trận quyền** để giảm trùng lặp nhưng không bỏ sót trường hợp nhạy cảm. Ví dụ, với hai role và ba trạng thái token, chỉ cần một vài tổ hợp quan trọng cho mỗi endpoint, song trường hợp **khách A sử dụng ID của khách B** không được bỏ qua chỉ vì “token hợp lệ đã được test”.

### 7.1. Đánh giá độ bao phủ đúng nghĩa

Độ bao phủ nên đo được trong **phạm vi đã công bố**. Một số câu hỏi hữu ích:

- Có bao nhiêu endpoint xử lý dữ liệu riêng tư, và bao nhiêu endpoint đã có ca kiểm thử phân quyền?
- Có bao nhiêu yêu cầu mức rủi ro cao đã có tiêu chí, owner, test case và kết quả hợp lệ cho bản build hiện tại?
- SAST đã phân tích những repository/ngôn ngữ nào, bộ quy tắc nào, trên commit nào?
- DAST đã khám phá bao nhiêu endpoint, có bao nhiêu luồng đã đăng nhập, và có endpoint nào không thể truy cập?
- Các ca kiểm thử bị **BLOCKED** hoặc **NEEDS_REVIEW** chiếm bao nhiêu, và ai xử lý?

Ví dụ chỉ số có mẫu số rõ ràng:

\[
\text{Coverage}_{\text{authorization}}
= \frac{\text{Số endpoint nhạy cảm có ca kiểm thử phân quyền đạt yêu cầu}}
{\text{Tổng endpoint nhạy cảm đã liệt kê trong phạm vi}}\times100\%.
\]

Chỉ số này đo **độ bao phủ của ca kiểm thử phân quyền đã định**, không đo xác suất hệ thống “100% an toàn”. Cần ghi ngày cập nhật danh sách endpoint và không tính ca bị BLOCKED như đã đạt.

## 8. Đưa tiêu chí kiểm chứng vào CI/CD

Tiêu chí có thể trở thành **quality gate** nếu có điều kiện chạy, oracle và chính sách ra quyết định rõ ràng. Có thể tách kiểm tra phản hồi nhanh trên pull request khỏi các phép DAST tốn thời gian trên staging.

```mermaid
flowchart TD
    A[Pull request] --> B[Semgrep hoặc CodeQL trên mã thay đổi]
    B --> C[Unit và integration tests cho security criteria]
    C --> D{Gate PR đạt?}
    D -- Không --> E[Sửa lỗi / triage / cập nhật bằng chứng]
    E --> A
    D -- Có --> F[Build và triển khai staging]
    F --> G[Kiểm tra readiness, tài khoản và dữ liệu thử]
    G --> H[ZAP Baseline / kiểm thử API xác thực]
    H --> I[Đối chiếu các criteria và ngoại lệ]
    I --> J{Gate phát hành đạt?}
    J -- Không --> E
    J -- Có --> K[Phê duyệt phát hành theo quy trình]
```

### 8.1. Hợp đồng của từng job trong pipeline

| Job | Đầu vào cần có | Tiêu chí đầu ra | Nếu không chạy được |
|---|---|---|---|
| `sast-pr` | Commit, ngôn ngữ, rule set đã xác định | Các phát hiện **mới thuộc chính sách chặn** đã được triage; báo cáo gắn commit | `BLOCKED`, không hiểu là “0 lỗi” |
| `security-api-tests` | Staging/preview hoặc test env, dữ liệu fixture, role/token thử | Các ca bắt buộc theo ID yêu cầu đều đạt | `BLOCKED` nếu fixture, auth hoặc môi trường hỏng |
| `dast-staging` | URL được phép, health check, context, giới hạn request | Báo cáo DAST và các alert được phân loại theo chính sách | `BLOCKED` nếu không quét được URL hay luồng yêu cầu |
| `release-gate` | Kết quả 3 job trên, ngoại lệ, danh sách yêu cầu bắt buộc | Quyết định rõ ràng theo từng tiêu chí và bản build | Không tự gắn PASS khi thiếu bằng chứng |

Ví dụ chính sách minh họa của **một dự án**: pull request bị chặn nếu có lỗ hổng mới mức cao đã xác minh thuộc quy tắc chặn; phát hành bị chặn nếu bất kỳ tiêu chí phân quyền quan trọng nào FAIL hoặc BLOCKED; ngoại lệ chỉ có hiệu lực khi được người có thẩm quyền duyệt và còn thời hạn. Đây là **quyết định quản trị rủi ro của dự án**, không phải mặc định chung của Semgrep, CodeQL hay ZAP.

### 8.2. Bảo vệ tính đáng tin cậy của phép đo

Để giảm “pipeline xanh giả”:

1. **Gắn mọi báo cáo với đúng build**: lưu commit SHA, version công cụ, cấu hình, môi trường và thời điểm quét.
2. **Bảo đảm điều kiện trước khi quét**: ứng dụng healthy, dữ liệu fixture đã tạo, tài khoản thử hoạt động, DNS/TLS đúng. Job quét rỗng không được coi là đạt.
3. **Lưu artifact trong phạm vi bảo vệ phù hợp**: mask token, hạn chế truy cập request/response và thời hạn lưu báo cáo.
4. **Không cấp secret sản xuất cho mã PR không tin cậy**: sử dụng credential quyền tối thiểu, tách biệt môi trường và giới hạn mạng.
5. **Giới hạn DAST chủ động**: chỉ quét host được phê duyệt; đặt giới hạn tải/thời gian và loại trừ thao tác thay đổi/xóa dữ liệu khi cần.
6. **Quản lý ngoại lệ có vòng đời**: lý do, ID tiêu chí, owner, người duyệt, ngày hết hạn và lần kiểm tra lại.

Đối với ZAP, **Baseline Scan** phù hợp để bắt đầu với khám phá/phân tích thụ động trong phạm vi được phép; nó không tự động chứng minh tính đúng đắn của phân quyền. Kiểm thử các luồng quyền phải có tài khoản, dữ liệu và oracle riêng. Quét chủ động có thể phát sinh tải hoặc thay đổi trạng thái và phải được giới hạn trong môi trường/phạm vi đã cho phép.

## 9. Xử lý cảnh báo sai và bằng chứng chưa đủ

Chuyển yêu cầu thành tiêu chí có thể kiểm chứng không dừng ở việc chạy công cụ. Khi SAST báo lỗi hoặc DAST nêu alert, nhóm cần một quy trình phân loại thống nhất:

1. **Nối phát hiện với tiêu chí**: alert này liên quan ID yêu cầu nào, endpoint/mã nào, rủi ro nào? Nếu chưa có tiêu chí, cân nhắc bổ sung yêu cầu hoặc test phù hợp.
2. **Kiểm tra tính áp dụng**: quy tắc có đúng với framework, đường đi dữ liệu và cấu hình không? Alert có nhắm đúng bản build và môi trường không?
3. **Tái hiện an toàn**: xác nhận với input, tài khoản, dữ liệu thử đã định; đối chiếu source–sink với mã hoặc request/response runtime.
4. **Phân loại**: lỗ hổng được xác nhận; cảnh báo sai; kết quả chưa đủ bằng chứng; lỗi đã sửa nhưng chưa tái kiểm tra; hoặc rủi ro chấp nhận có thời hạn.
5. **Đóng vòng**: tạo defect có owner, bổ sung regression test, quét lại và lưu dấu vết. Suppression phải hẹp và có lý do, không tắt toàn bộ bộ quy tắc để báo cáo “đạt”.

Ví dụ cảnh báo SQL Injection của SAST có thể là **false positive** khi dữ liệu đã được tham số hóa qua wrapper mà công cụ không hiểu; chỉ được kết luận sau khi xem tất cả luồng có liên quan. Ngược lại, DAST không báo lỗi phân quyền vì chưa đăng nhập vào ứng dụng là **khoảng trống bao phủ**, không phải bằng chứng hệ thống đã bảo vệ tài nguyên.

Không nên đồng nhất **mức độ nghiêm trọng của công cụ** với **mức rủi ro kinh doanh**. Quyết định ưu tiên cần xét khả năng khai thác, quyền cần có, độ nhạy dữ liệu, phạm vi ảnh hưởng và các cơ chế bảo vệ thực tế. Một lỗi phân quyền ở endpoint thanh toán ít gặp vẫn có thể quan trọng hơn một cảnh báo cấu hình phổ biến nhưng tác động thấp.

## 10. Bài thực hành: viết acceptance criteria cho tính năng đăng nhập

Đội sản phẩm đưa ra ba yêu cầu chưa rõ:

1. “Người dùng phải đăng nhập an toàn.”
2. “API không được để lộ thông tin nhạy cảm.”
3. “Hệ thống phải chống được việc thử mật khẩu liên tục.”

Hãy chuyển mỗi yêu cầu thành ít nhất **một tiêu chí** theo mẫu: mã ID → điều kiện → hành động → kết quả kỳ vọng → phép kiểm → bằng chứng. Một đáp án tham khảo cho ứng dụng dùng session cookie là:

| ID | Tiêu chí mẫu | Phép kiểm và bằng chứng |
|---|---|---|
| `SEC-LOGIN-01` | Khi gửi mật khẩu sai cho tài khoản thử trên staging, API từ chối đăng nhập, không phát hành phiên đã xác thực và không trả mật khẩu trong phản hồi | API test kiểm tra status, cookie/session, payload |
| `SEC-LOGIN-02` | Sau đăng nhập HTTPS thành công, cookie phiên có `Secure`, `HttpOnly`, `SameSite` theo chính sách được công bố; logout khiến phiên đó không còn truy cập được tài nguyên riêng tư | DAST/HTTP test kiểm tra header và request sau logout |
| `SEC-LOGIN-03` | Khi nhập sai vượt ngưỡng giới hạn mà dự án đã phê duyệt, hệ thống thực hiện cơ chế giới hạn và phục hồi theo đặc tả, đồng thời log sự kiện không chứa mật khẩu/token gốc | Integration test với tài khoản và thời gian kiểm soát; log redacted |

Đáp án cần bổ sung **giá trị ngưỡng thật, trạng thái HTTP theo hợp đồng, danh sách dữ liệu không được lộ, thời điểm bắt đầu/kết thúc đếm, thời gian sống phiên và chính sách phục hồi** trước khi trở thành bài test chạy trong CI. Không hard-code một ngưỡng hay cách xử lý áp dụng cho mọi hệ thống.

### Checklist tự đánh giá một tiêu chí

- Người khác có thể tạo lại tiền điều kiện mà không hỏi tác giả không?
- Có biết chính xác **phải gửi gì, đến đâu, bằng vai trò nào** và phiên bản nào không?
- Kết quả kỳ vọng có thể so sánh tự động hoặc qua thủ tục review được định nghĩa trước không?
- Nếu phép kiểm thử không chạy được, trạng thái có được ghi `BLOCKED` thay vì `PASS` không?
- Có chỉ rõ kỹ thuật nào tạo bằng chứng và kỹ thuật nào **chưa bao phủ** rủi ro không?
- Có ID để truy vết từ yêu cầu đến test, alert, bug, commit sửa và báo cáo phát hành không?

## 11. Kết luận

Trong phạm vi kiểm thử bảo mật của **DEVSECOPS_SAST_DAST**, chất lượng không nằm ở số lượng lệnh quét mà ở khả năng trả lời bằng bằng chứng: **yêu cầu nào đã được kiểm tra, trong điều kiện nào, quan sát thấy gì và còn khoảng trống nào**. SAST như Semgrep/CodeQL giúp phát hiện sớm đường đi rủi ro trong mã; DAST như ZAP quan sát hành vi của ứng dụng đã triển khai; các ca kiểm thử API và phân quyền có oracle cụ thể làm rõ những vấn đề công cụ quét tổng quát có thể bỏ sót.

Khi mỗi yêu cầu quan trọng được chuyển thành tiêu chí có mã định danh, ranh giới, dữ liệu thử, phép kiểm, bằng chứng và cách xử lý ngoại lệ, nhóm có thể đưa kiểm tra vào CI/CD một cách đo lường được. Điều này tạo vòng phản hồi: **phát hiện → xác minh → sửa → kiểm tra hồi quy → cập nhật phạm vi**, đồng thời tránh cả hai kết luận thiếu căn cứ: “có alert nghĩa là có lỗ hổng” và “không có alert nghĩa là an toàn”.
