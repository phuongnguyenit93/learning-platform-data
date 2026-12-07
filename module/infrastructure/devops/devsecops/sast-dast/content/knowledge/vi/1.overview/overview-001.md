# SAST và DAST là gì, giải quyết vấn đề nào trong phát triển phần mềm?

## 1. Vì sao cần kiểm tra bảo mật trong vòng đời phát triển?

Một ứng dụng có thể chạy đúng chức năng, vượt qua toàn bộ unit test và vẫn tồn tại lỗ hổng bảo mật. Ví dụ, màn hình tìm kiếm người dùng trả về kết quả chính xác với dữ liệu hợp lệ nhưng cách ghép chuỗi để tạo câu SQL lại cho phép dữ liệu nhập vào thay đổi ý nghĩa truy vấn. Lỗi không nhất thiết xuất hiện trong các ca kiểm thử chức năng thông thường.

Hai câu hỏi bảo mật khác nhau cần được trả lời:

- **Mã nguồn có chứa cách triển khai nguy hiểm không?** Ví dụ: ghép dữ liệu không tin cậy vào truy vấn SQL, sử dụng API mã hóa yếu, bỏ qua kiểm tra chứng chỉ TLS hoặc ghi thông tin bí mật vào log.
- **Ứng dụng khi thực sự chạy có thể bị tác động theo cách không mong muốn không?** Ví dụ: endpoint cho phép truy cập tài nguyên sai quyền, phản hồi tiết lộ thông tin nhạy cảm, thiếu cấu hình bảo vệ cookie hoặc xử lý đầu vào gây ra hành vi bất thường.

**SAST (Static Application Security Testing)** hỗ trợ câu hỏi thứ nhất bằng cách phân tích biểu diễn của chương trình mà không cần khởi chạy ứng dụng. **DAST (Dynamic Application Security Testing)** hỗ trợ câu hỏi thứ hai bằng cách tương tác với ứng dụng đang chạy, quan sát yêu cầu và phản hồi. Đây là hai nhóm kỹ thuật bổ sung cho nhau trong DevSecOps, không phải hai tên gọi của cùng một phép kiểm tra.

Trong module **DEVSECOPS_SAST_DAST**, mục tiêu là hiểu sự khác biệt đó, chọn phép kiểm tra phù hợp với loại rủi ro, đọc và xác minh cảnh báo, xử lý cảnh báo sai, rồi đưa các phép kiểm tra vào CI/CD bằng công cụ như **Semgrep**, **CodeQL** và **OWASP ZAP**.

### Kết quả học tập kỳ vọng

Sau bài này, người học có thể:

1. Giải thích đầu vào, phương pháp và loại bằng chứng mà SAST/DAST tạo ra.
2. Nhận biết các điểm mạnh, điểm mù và điều kiện thực hiện của từng kỹ thuật.
3. Phân biệt **phát hiện nghi vấn**, **xác minh có thể khai thác** và **đánh giá mức độ ảnh hưởng**.
4. Phác thảo cách kết hợp SAST/DAST trong quy trình phát triển và triển khai.

## 2. SAST: kiểm tra cách chương trình được viết

SAST phân tích mã nguồn, mã trung gian hoặc biểu diễn chương trình để tìm mẫu lập trình có khả năng gây mất an toàn. Thông thường quá trình này không cần khởi chạy ứng dụng hay gửi HTTP request tới một server. Một số công cụ hoặc ngôn ngữ vẫn cần bước biên dịch, trích xuất database hoặc giải quyết dependency để xây dựng mô hình phân tích.

### 2.1. SAST thực hiện điều gì?

Tùy công cụ và rule, SAST có thể:

- Đối chiếu **cú pháp và mẫu mã**: phát hiện lời gọi API nguy hiểm, thiết lập cấu hình không an toàn hoặc mẫu ghép chuỗi rủi ro.
- Phân tích **cấu trúc chương trình**: cây cú pháp trừu tượng (AST), luồng điều khiển hoặc quan hệ giữa các lời gọi hàm.
- Phân tích **luồng dữ liệu** (*data flow/taint analysis*): lần theo dữ liệu từ **source** không tin cậy (request, tham số, file nhập) tới **sink** nhạy cảm (truy vấn SQL, thực thi lệnh, render HTML), đồng thời xem có biện pháp làm sạch/kiểm soát phù hợp hay không.

Ví dụ:

```text
HTTP request tham số email (source)
                |
                v
       request.args["email"]
                |
                v
          f"SELECT ... {email}"
                |
                v
        database.execute(sql) (sink)
```

Nếu một quy tắc phân tích nhận ra dữ liệu người dùng đi vào sink SQL thông qua phép ghép chuỗi mà không được tham số hóa, công cụ có thể cảnh báo nguy cơ SQL injection. **Cảnh báo là giả thuyết cần xác minh**, vì độ chính xác phụ thuộc rule, mô hình luồng dữ liệu và ngữ cảnh thực tế.

### 2.2. SAST giúp giải quyết những vấn đề nào?

| Vấn đề | Giá trị của SAST |
|---|---|
Lỗi xuất hiện ngay khi viết code | Có thể tìm sớm trong lúc lập trình hoặc lúc tạo pull request. |
Codebase lớn, review thủ công khó bao quát | Tự động kiểm tra nhiều file theo bộ quy tắc nhất quán. |
Dữ liệu đi qua nhiều hàm trước khi đến điểm nguy hiểm | Một số bộ phân tích luồng dữ liệu có thể chỉ ra đường đi giữa source và sink. |
Lỗi lặp lại trong nhiều module | Cảnh báo nhiều vị trí có cùng kiểu triển khai, hỗ trợ sửa theo mẫu. |
Muốn ngăn lỗi quay lại | Đưa rule vào CI và kiểm tra lại các thay đổi mới. |

Ưu thế nổi bật là **phản hồi sớm**, thường có vị trí file/dòng code để developer lần theo nguyên nhân. SAST cũng có thể phân tích đoạn code chưa được chạy trong môi trường kiểm thử.

### 2.3. Giới hạn của SAST

SAST không trực tiếp chứng minh một đường tấn công có thể thực hiện từ bên ngoài. Kết quả có thể sai hoặc thiếu vì:

- Công cụ không hiểu đầy đủ framework, cơ chế escaping, dữ liệu được kiểm tra ở hàm khác hoặc cấu hình chỉ tồn tại lúc chạy.
- Đoạn code chứa mẫu nguy hiểm nhưng không thể truy cập trong cấu hình triển khai hiện tại.
- Rule không hỗ trợ ngôn ngữ, framework, biến thể xử lý dữ liệu hoặc đường truyền giữa các service.
- Lỗi nằm trong cấu hình môi trường, phân quyền thực tế, hệ thống proxy hoặc tương tác nghiệp vụ mà mã nguồn riêng lẻ khó phản ánh.

Vì vậy, **SAST không phát hiện tất cả lỗ hổng và không phải mọi kết quả SAST đều khai thác được**.

## 3. DAST: kiểm tra hành vi của ứng dụng đang chạy

DAST kiểm thử ứng dụng thông qua bề mặt giao tiếp có thể truy cập, điển hình là HTTP/HTTPS, API hoặc luồng duyệt web. Công cụ gửi request, theo dõi phản hồi, cookie, header, chuyển hướng và hành vi của endpoint để phát hiện dấu hiệu mất an toàn. DAST có thể thực hiện khi không có mã nguồn, miễn là có môi trường chạy và quyền truy cập cần thiết.

Một vòng kiểm thử DAST thường bao gồm:

1. **Xác định phạm vi**: URL, API, môi trường staging, tài khoản test, vai trò được phép truy cập và các endpoint cần loại trừ.
2. **Khám phá bề mặt**: thu thập đường dẫn bằng spider, OpenAPI, hành trình UI, cấu hình URL hoặc các request có sẵn.
3. **Tạo lưu lượng kiểm tra**: quan sát lưu lượng bình thường và, khi được cho phép, gửi các biến thể đầu vào để thử phản ứng của ứng dụng.
4. **Phân tích bằng chứng**: so sánh request/response và trạng thái đăng nhập, ghi nhận các dấu hiệu bất thường hoặc hành vi vi phạm chính sách bảo mật.
5. **Xác minh, sửa và kiểm tra lại**: xác định khả năng tái hiện, ảnh hưởng thực tế, sau đó chạy lại kiểm thử.

### 3.1. Hai kiểu quét thường gặp

**Passive scanning (quét thụ động)** quan sát lưu lượng đã phát sinh mà không chủ động tạo payload tấn công cho từng điểm nhập. Ví dụ, bộ quét có thể cảnh báo cookie thiếu thuộc tính bảo vệ hoặc response có header không phù hợp. Quá trình khám phá/spider tạo ra lưu lượng HTTP, nên “passive” không đồng nghĩa với “không gửi request”.

**Active scanning (quét chủ động)** tạo các request có chủ đích nhằm kiểm tra khả năng phản ứng với payload. Ví dụ, công cụ có thể biến đổi tham số URL hoặc body để dò tìm lỗ hổng injection. Hoạt động này có thể thay đổi dữ liệu, tạo nhiều tải lên server hoặc kích hoạt chức năng nghiệp vụ ngoài ý muốn. Chỉ chạy trong phạm vi được ủy quyền và có dữ liệu kiểm thử phù hợp; với staging cần tài khoản, giới hạn tốc độ và cơ chế phục hồi dữ liệu khi cần.

### 3.2. DAST giúp giải quyết những vấn đề nào?

| Vấn đề | Giá trị của DAST |
|---|---|
Ứng dụng đã chạy nhưng cấu hình an toàn chưa rõ | Quan sát trực tiếp cookie, header, chuyển hướng, lỗi và bề mặt HTTP thực tế. |
Lỗ hổng chỉ lộ ra qua hành vi runtime | Thử nghiệm đầu vào và xác nhận biểu hiện bất thường ở endpoint có thể truy cập. |
Không có source code của một hệ thống web | Có thể kiểm thử từ giao diện truy cập nếu có quyền và phạm vi phù hợp. |
Muốn đánh giá tác động của cấu hình tích hợp | Kiểm tra ứng dụng sau khi qua reverse proxy, middleware, đăng nhập hoặc cấu hình deployment. |
Muốn xác nhận lỗi sau khi vá | Gửi lại request tái hiện và so sánh phản hồi trước/sau trên cùng điều kiện kiểm thử. |

### 3.3. Giới hạn của DAST

- DAST chỉ kiểm tra được những luồng mà công cụ **đi tới được**. Nếu không đăng nhập, không có dữ liệu test hoặc thiếu mô tả API thì nhiều chức năng không được quét.
- Không có bằng chứng phản hồi bất thường **không có nghĩa** ứng dụng không có lỗ hổng. Có thể endpoint bị bỏ sót, cơ chế bảo vệ che tín hiệu hoặc payload không phù hợp.
- Kết quả thường chỉ ra URL, tham số và request/response; việc xác định chính xác file hoặc hàm cần sửa vẫn đòi hỏi điều tra bổ sung.
- Kiểm tra quyền truy cập phức tạp, luồng nhiều bước và quy tắc nghiệp vụ thường cần kịch bản thủ công hoặc automated tests chuyên biệt.

DAST cần một hệ thống **đã khởi chạy và có thể truy cập**, nhưng việc ứng dụng trả về HTTP 200 không đủ để đánh giá độ an toàn.

## 4. SAST và DAST khác nhau như thế nào?

| Tiêu chí | SAST | DAST |
|---|---|---|
Đối tượng quan sát | Code hoặc biểu diễn chương trình. | Ứng dụng đang thực thi qua giao diện truy cập. |
Đầu vào tối thiểu | Source/build artifact và cấu hình phân tích. | URL/endpoint, môi trường đang chạy và phạm vi được phép. |
Thời điểm thường dùng | Khi code, commit, pull request, build. | Sau khi deploy môi trường kiểm thử/staging, trước release hoặc kiểm tra định kỳ. |
Loại bằng chứng chính | Rule, file, dòng code, đường đi dữ liệu, nguồn và sink. | Request, response, URL, tham số, trạng thái xác thực và điều kiện tái hiện. |
Phân tích đường đi chưa thực thi | Có thể, tùy khả năng công cụ. | Không, nếu không thể chạm tới đường đi đó. |
Quan sát cấu hình runtime | Hạn chế nếu không có thông tin môi trường. | Tốt hơn với hành vi có thể quan sát qua giao diện. |
Xác định vị trí sửa code | Thường trực tiếp hơn. | Thường cần tra cứu mã nguồn/log để tìm gốc lỗi. |
Nguy cơ tác động lên dữ liệu runtime | Không gửi payload vào app; việc build/scan vẫn dùng tài nguyên máy. | Có lưu lượng truy cập; quét chủ động có thể tạo side effect. |
Nguồn cảnh báo sai | Rule khái quát, luồng dữ liệu chưa đầy đủ, code không tới được. | Payload không phù hợp, cơ chế bảo vệ, session và trạng thái ứng dụng. |
Ví dụ công cụ | Semgrep, CodeQL. | OWASP ZAP. |

Sơ đồ dưới đây cho thấy vị trí thường dùng của hai kỹ thuật trong quá trình tạo ra một phiên bản phần mềm:

```mermaid
flowchart LR
    A["Developer thay đổi code"] --> B["SAST trên commit/PR"]
    B --> C["Build và kiểm thử"]
    C --> D["Triển khai staging"]
    D --> E["DAST trên ứng dụng đang chạy"]
    E --> F["Triage và sửa lỗi"]
    F --> G["Quyết định release"]
    F -. "Thay đổi code" .-> A
```

Trong thực tế, SAST có thể chạy nhiều lần (IDE, PR, nightly), còn DAST có thể chạy sau mỗi lần deploy hoặc theo lịch. Sơ đồ là trình tự mẫu, không áp đặt một pipeline duy nhất.

## 5. Cùng một lỗi, SAST và DAST nhìn thấy gì?

Giả sử một ứng dụng Python/Flask cho phép tra cứu người dùng theo email. Đoạn mã sau chỉ để minh họa phần xử lý endpoint; biến kết nối database được tạo ở nơi khác.

```python
from flask import request, jsonify

@app.get("/users")
def find_users():
    email = request.args.get("email", "")
    sql = f"SELECT id, email FROM users WHERE email = '{email}'"
    rows = db.execute(sql).fetchall()
    return jsonify([{"id": row[0], "email": row[1]} for row in rows])
```

Vấn đề nằm ở chỗ giá trị email do client cung cấp được đưa thẳng vào câu SQL qua phép nội suy chuỗi. Khi dữ liệu chứa cú pháp SQL đặc biệt, nó có khả năng thay đổi cấu trúc truy vấn. Đây là một **nguy cơ SQL injection**.

### 5.1. Góc nhìn của SAST

Một rule phù hợp có thể lần theo đường dữ liệu:

```text
request.args.get("email") --> email --> f"...{email}..." --> db.execute(sql)
            source                       ghép chuỗi         sink
```

Kết quả có thể chỉ ra file và dòng chứa câu SQL, tên rule, mức độ nghiêm trọng và đường đi dữ liệu. Người kiểm tra xem xét có cơ chế tham số hóa hoặc kiểm soát luồng dữ liệu khác hay không. Công cụ không cần gọi endpoint để tìm mẫu triển khai này.

### 5.2. Góc nhìn của DAST

Sau khi deploy phiên bản được phép kiểm thử, một DAST scanner có thể khám phá route **/users?email=...** rồi gửi các giá trị đầu vào thử nghiệm. Nếu ứng dụng phản hồi khác thường, bộ quét tạo alert kèm URL, tham số và cặp request/response. Cần xác minh tiếp vì thông báo lỗi SQL, chênh lệch status code hoặc thời gian phản hồi **chưa tự nó chứng minh** có thể truy xuất dữ liệu trái phép.

Nếu route bị ẩn sau đăng nhập hoặc không được crawler biết tới, DAST có thể không chạm đến nó. Ngược lại, nếu scanner nhìn thấy một header cấu hình thiếu trên reverse proxy, SAST chỉ quét mã ứng dụng có thể hoàn toàn không nhận ra vấn đề.

### 5.3. Cách sửa tại nguồn

Giải pháp cốt lõi là **parameterized query**, để database phân biệt cấu trúc câu lệnh với dữ liệu đầu vào:

```python
@app.get("/users")
def find_users():
    email = request.args.get("email", "")
    rows = db.execute(
        "SELECT id, email FROM users WHERE email = ?",
        (email,),
    ).fetchall()
    return jsonify([{"id": row[0], "email": row[1]} for row in rows])
```

Ví dụ dùng dấu **?** theo cú pháp tham số của driver SQLite. Driver khác có thể dùng placeholder khác; cần theo API của driver/ORM. Kiểm tra định dạng email, phân quyền truy cập danh sách người dùng và xử lý lỗi an toàn vẫn là những yêu cầu riêng.

Sau khi sửa, chạy lại rule SAST và request kiểm thử DAST dưới cùng điều kiện. Cả hai phép kiểm tra giúp tăng độ tin cậy, nhưng vẫn cần review và kiểm thử liên quan đến phân quyền.

## 6. Chọn kỹ thuật theo mục tiêu phát hiện

Không có nguyên tắc “lúc nào cũng dùng SAST” hoặc “DAST mạnh hơn SAST”. Hãy bắt đầu từ loại bằng chứng cần thu thập.

| Tình huống | Kỹ thuật nên ưu tiên | Lý do và lưu ý |
|---|---|---|
Phát hiện dữ liệu người dùng đi vào câu SQL hoặc lệnh hệ điều hành trong PR | **SAST** | Phân tích luồng dữ liệu và sửa ngay tại code; nên kiểm thử runtime nếu nghi vấn có thể khai thác. |
Kiểm tra cookie có thuộc tính Secure/HttpOnly/SameSite thích hợp và header bảo vệ tại staging | **DAST** | Quan sát response thực tế; ngữ cảnh HTTPS và chức năng quyết định thuộc tính cần áp dụng. |
Kiểm tra một tài khoản thường có đọc được dữ liệu của tài khoản khác không | **DAST có xác thực + kiểm thử quyền truy cập** | Cần hai vai trò/tài khoản và dữ liệu test; quét tự động đơn lẻ dễ bỏ sót IDOR hoặc lỗi logic. |
Code gọi hàm mã hóa bị cấm hoặc API không an toàn | **SAST** | Dựa trên dấu vết gọi hàm, quy tắc và thông tin phiên bản. |
Phát hiện thư viện bên thứ ba có CVE đã công bố | **SCA (Software Composition Analysis)** | SAST/DAST không thay thế kiểm tra dependency và SBOM. |
Kiểm tra cấu hình Kubernetes, Terraform hoặc secret bị commit | **IaC scanning/secret scanning** | Sử dụng kỹ thuật dành cho cấu hình/hệ thống bí mật; kết hợp các kiểm tra khác. |
Xác minh endpoint API xử lý input có thể gây lỗi trên bản build đang chạy | **DAST**, bổ sung SAST | Cần endpoint, token và schema/collection để mở rộng độ bao phủ. |
Lỗi logic chuyển tiền, thứ tự thao tác hoặc chống gian lận | **Threat modeling, review và security tests theo nghiệp vụ** | Các scanner tổng quát thường không hiểu đầy đủ quy tắc miền nghiệp vụ. |

**Nguyên tắc chọn:** nếu cần biết *đường đi và cách viết code*, bắt đầu từ SAST; nếu cần biết *hành vi thật của hệ thống ở một môi trường*, bắt đầu từ DAST. Với lỗ hổng quan trọng, dùng thêm kiểm thử phù hợp để bổ sung góc nhìn.

## 7. Ba công cụ điển hình: Semgrep, CodeQL và OWASP ZAP

### 7.1. Semgrep — SAST dựa trên rule

Semgrep dùng các quy tắc để phát hiện mẫu code và, với các khả năng tương ứng, phân tích luồng dữ liệu. Nó phù hợp để đưa phản hồi tự động vào quá trình review và xây dựng rule cho quy ước dự án. Ví dụ lệnh minh họa khi đã cài Semgrep CLI:

```bash
# Quét dự án Python bằng bộ rule trong Semgrep Registry.
semgrep scan --config p/python .

# Kết xuất báo cáo máy có thể đọc được để lưu thành artifact.
semgrep scan --config p/python --json --output semgrep-results.json .
```

Khi đọc báo cáo, chú ý **rule ID**, mức độ, file và dòng, thông điệp, đoạn code liên quan và gợi ý cách sửa. Mức độ do rule gán không tự động phản ánh tác động cuối cùng lên hệ thống. Nên pin phiên bản CLI và bộ rule đã kiểm thử để các kết quả giữa các lần chạy có thể so sánh; cách truy cập rule công khai có thể thay đổi giữa các phiên bản/phân phối.

### 7.2. CodeQL — SAST dựa trên database và truy vấn

CodeQL tạo biểu diễn chương trình dạng database và chạy các truy vấn phân tích, bao gồm các truy vấn về bảo mật. Kỹ thuật này hữu ích khi cần nghiên cứu luồng dữ liệu hoặc tận dụng bộ query theo ngôn ngữ. Ví dụ quy trình khái quát cho một dự án Python:

```bash
# Tạo database phân tích từ source.
codeql database create codeql-db --language=python --source-root=.

# Chạy query pack phù hợp và xuất SARIF cho công cụ review.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Một số ngôn ngữ biên dịch cần quy trình build để CodeQL thu thập thông tin chương trình. Chọn đúng query pack/suite, phiên bản CodeQL, ngôn ngữ và môi trường build; không thể suy ra “không có lỗi” chỉ vì database được tạo thành công.

### 7.3. OWASP ZAP — DAST cho ứng dụng web và API

ZAP hoạt động như proxy và bộ công cụ phân tích traffic HTTP, có khả năng khám phá ứng dụng, passive scan và active scan. Với một môi trường staging được phép kiểm tra, ví dụ chạy **ZAP Baseline Scan** bằng container trên shell tương thích Unix:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

Địa chỉ **staging.example.test** chỉ là placeholder; thay bằng URL được cấp phép và có thể truy cập từ container. Báo cáo HTML được ghi vào thư mục đã mount. Baseline Scan chủ yếu dùng spider kết hợp passive scanning, phù hợp làm bước đầu để quan sát nhiều lỗi cấu hình/phản hồi; nó **không tương đương** với một cuộc kiểm thử chủ động toàn diện. Dùng API definition, context và phương án xác thực phù hợp nếu muốn bao phủ các route yêu cầu đăng nhập.

Với cả ba công cụ, lệnh là điểm khởi đầu; chất lượng kết quả phụ thuộc **bộ rule/query, phạm vi, độ bao phủ, phiên bản và dữ liệu kiểm thử**. Không đặt secret thật trong câu lệnh, artifact hoặc ví dụ request.

## 8. Đọc kết quả, xác minh và xử lý cảnh báo sai

Một hệ thống quét tốt vẫn có thể đưa ra **false positive** (cảnh báo không tương ứng với lỗ hổng có thể xảy ra trong ngữ cảnh đã xét) và **false negative** (không phát hiện một lỗ hổng thực sự). “Quét chạy thành công” chỉ nói rằng bước quét hoàn tất theo cấu hình, không nói rằng mọi vấn đề đã được tìm thấy.

### 8.1. Quy trình triage thực tế

1. **Lưu bằng chứng và ngữ cảnh.** Với SAST: commit SHA, file, dòng, rule ID, source/sink và đường đi dữ liệu nếu có. Với DAST: URL, method, tham số, request/response đã ẩn token và dữ liệu nhạy cảm, tài khoản test, thời điểm và môi trường.
2. **Đánh giá độ bao phủ.** Rule có áp dụng với đúng ngôn ngữ/framework không? Route có được gọi với session và vai trò cần thiết không? Công cụ có bỏ qua các file/endpoint quan trọng không?
3. **Tái hiện an toàn.** Xác minh đường đi dữ liệu trong code hoặc gửi request kiểm thử vào staging được ủy quyền. Không dùng dữ liệu khách hàng thật hay các payload gây thay đổi ngoài ý muốn.
4. **Đánh giá khả năng tiếp cận và ảnh hưởng.** Endpoint public hay nội bộ? Cần quyền nào? Dữ liệu nào có thể bị lộ/chỉnh sửa? Có biện pháp kiểm soát bù trừ ở tầng khác không?
5. **Phân loại.** Xác nhận lỗi, cảnh báo sai có căn cứ, trùng lặp, chưa đủ dữ kiện hoặc rủi ro chấp nhận có phê duyệt; không ép mọi phát hiện vào hai nhãn đúng/sai.
6. **Sửa nguyên nhân gốc và bổ sung kiểm thử hồi quy.** Ưu tiên thay đổi code/cấu hình đúng thiết kế thay vì chỉ che thông báo lỗi. Chạy lại kiểm tra liên quan.
7. **Ghi lại quyết định.** Với ngoại lệ/suppression, lưu rule, lý do, owner, phạm vi và hạn xem xét lại. Tránh tắt toàn bộ rule vì một trường hợp báo sai.

### 8.2. Minh họa cảnh báo sai

**Trường hợp SAST:** một rule phát hiện dữ liệu đầu vào nối với HTML, nhưng tại đúng sink dữ liệu thực tế được xử lý bằng encoder tương ứng với ngữ cảnh xuất HTML. Người review phải kiểm tra đường đi đầy đủ và encoder có đúng ngữ cảnh hay không; nếu đủ bằng chứng không thể gây XSS thì mới đánh dấu false positive hoặc điều chỉnh rule. Chỉ nhìn thấy tên một hàm “sanitize” chưa phải bằng chứng.

**Trường hợp DAST:** một rule kiểm tra đường dẫn tùy chỉnh cảnh báo nghi vấn truy cập tệp vì URL thử nghiệm trả HTTP 200. Tuy nhiên, ứng dụng single-page có thể trả cùng một trang **index.html** cho mọi đường dẫn không tồn tại mà không hề tiết lộ nội dung tệp. Người kiểm tra phải so sánh response body, content type, đường dẫn gốc và dữ liệu thực sự được trả về, thay vì kết luận chỉ từ status code.

### 8.3. Ưu tiên xử lý theo rủi ro

Độ nghiêm trọng do scanner gán là dữ liệu đầu vào, không phải quyết định cuối. Nên kết hợp **khả năng tiếp cận**, **mức độ ảnh hưởng**, **khả năng khai thác**, **dữ liệu/tài sản liên quan**, **mức tin cậy của bằng chứng** và **các biện pháp kiểm soát đang hoạt động**.

Ví dụ, một lỗi injection có thể truy cập không cần đăng nhập ở API chứa dữ liệu nhạy cảm thường được xử lý trước một mẫu code nguy hiểm trong chức năng thử nghiệm không được triển khai. Ngược lại, không được bỏ qua vấn đề chỉ vì DAST chưa tái hiện trong một phiên quét thiếu dữ liệu hoặc thiếu quyền truy cập.

## 9. Đưa SAST và DAST vào CI/CD như thế nào?

Mục tiêu của DevSecOps là đưa thông tin về rủi ro tới đúng người **đủ sớm để sửa**, đồng thời kiểm tra được hành vi của bản build trước khi phát hành.

| Mốc trong pipeline | Hoạt động phù hợp | Phản hồi và đầu ra |
|---|---|---|
Trong IDE/nhánh làm việc | SAST nhẹ hoặc rule chọn lọc | Nhận biết lỗi ngay khi viết code. |
Pull request | SAST Semgrep/CodeQL trên phần code liên quan hoặc toàn repo | Annotation, SARIF/JSON và danh sách phát hiện để review. |
Build/test | Unit test, kiểm thử tích hợp, kiểm tra dependency và cấu hình | Khẳng định chương trình hoạt động và bề mặt rủi ro bổ sung. |
Deploy staging | Khởi chạy phiên bản và seed dữ liệu/tài khoản test | Môi trường xác định cho phép kiểm tra runtime. |
Sau deploy staging | DAST ZAP baseline; active scan có kiểm soát theo lịch/mục tiêu | Báo cáo endpoint/header, các phát hiện cần xác minh. |
Trước release | Triage phát hiện, kiểm tra lại lỗi đã sửa và áp dụng chính sách chặn | Quyết định release dựa trên rủi ro và ngoại lệ được duyệt. |

Một bộ chính sách khả thi có thể bắt đầu như sau:

- **SAST trong PR:** chạy rule đã xác nhận phù hợp với ngôn ngữ/framework; hiển thị findings mới. Chặn merge đối với lỗi có mức độ và độ tin cậy đáp ứng chính sách của nhóm, đặc biệt với lỗ hổng nghiêm trọng đã được xác minh.
- **DAST sau deploy:** kiểm tra sức khỏe service, chuẩn bị tài khoản test và dữ liệu an toàn, rồi chạy baseline trước. Nếu cần active scan, dùng job riêng với scope, cửa sổ chạy, timeout và rate limit được kiểm soát.
- **Báo cáo:** lưu artifacts dưới dạng JSON/SARIF/HTML theo công cụ; liên kết với commit, build, phiên bản scanner và URL staging; hạn chế truy cập khi log chứa dữ liệu nhạy cảm.
- **Xử lý kết quả:** phân biệt lỗi scanner (timeout, không tới được target), không có findings và có findings. Không cho phép công việc quét âm thầm bị bỏ qua khi môi trường lỗi; đồng thời tránh chặn tất cả build chỉ vì cảnh báo chưa triage.
- **Duy trì:** cập nhật rule/query và phiên bản công cụ có kiểm thử, quản lý danh sách ngoại lệ có thời hạn, đo độ bao phủ route và thời gian xử lý findings.

Đặt SAST trước khi merge giúp giảm chi phí sửa code. Đặt DAST sau khi có deployment thật giúp nhìn thấy rủi ro từ nhiều thành phần tích hợp. Lịch quét không thay thế threat modeling, code review, kiểm thử quyền truy cập hoặc quản lý lỗ hổng dependency.

### Ví dụ luồng xử lý một phát hiện

```mermaid
flowchart TD
    A["Scanner tạo finding"] --> B{"Có đủ ngữ cảnh và bằng chứng?"}
    B -- "Chưa" --> C["Bổ sung trace, request, cấu hình, phạm vi"]
    C --> B
    B -- "Có" --> D{"Xác minh là lỗ hổng?"}
    D -- "Có" --> E["Đánh giá rủi ro và giao owner sửa"]
    E --> F["Sửa lỗi + kiểm thử hồi quy"]
    F --> G["Quét lại và đóng finding"]
    D -- "Không" --> H["Ghi căn cứ, điều chỉnh rule/scope hoặc suppression có hạn"]
```

## 10. Bài thực hành định hướng cho người mới

Có thể bắt đầu với một ứng dụng demo chạy ở máy cá nhân hoặc staging riêng, dữ liệu giả lập và mã nguồn được phép chỉnh sửa:

1. **Quan sát lỗi ở code.** Đọc hàm truy vấn SQL ghép chuỗi ở mục 5, tìm source, sink và đoạn xử lý khiến input ảnh hưởng câu truy vấn.
2. **Chạy SAST.** Dùng Semgrep với rule phù hợp hoặc CodeQL với query pack cho ngôn ngữ của dự án. Mở báo cáo để xác định file, dòng và đường dữ liệu; ghi lại các kết quả tìm được và những điều công cụ chưa chứng minh.
3. **Triển khai ứng dụng thử nghiệm.** Cho chạy phiên bản demo trên môi trường có thể hủy/khôi phục; kiểm tra endpoint hoạt động bằng input hợp lệ và chuẩn bị tài khoản test nếu cần.
4. **Chạy DAST được cho phép.** Dùng ZAP Baseline trước, bổ sung route/API definition và phiên xác thực. Quan sát findings và request/response; với kiểm thử chủ động chỉ sử dụng môi trường demo đã chấp thuận.
5. **Sửa và đánh giá lại.** Tham số hóa truy vấn SQL, chạy lại SAST, gửi lại các request tái hiện đã lưu và so sánh hành vi. Nếu có cảnh báo sai, ghi rõ bằng chứng rồi mới điều chỉnh rule hoặc tạo exception.
6. **Định nghĩa gate cho pipeline.** Ghi rõ mốc chạy, điều kiện đạt/thất bại, người chịu trách nhiệm triage và nơi lưu artifacts. Kiểm tra cả tình huống scanner không kết nối được staging.

Kết quả thực hành có thể là một bảng ngắn:

| Phát hiện | SAST cho biết | DAST cho biết | Bằng chứng cần xác minh | Hướng xử lý |
|---|---|---|---|---|
Truy vấn SQL ghép chuỗi | Dòng code và luồng dữ liệu đáng ngờ | Phản ứng của endpoint khi nhận input kiểm thử, nếu route được bao phủ | Code xử lý SQL, request/response và quyền truy cập | Dùng parameterized query, bổ sung test. |
Cookie thiếu cấu hình bảo vệ | Có thể thấy cấu hình tạo cookie nếu code nằm trong phạm vi | Header Set-Cookie thực tế | Môi trường HTTPS, loại cookie và mục tiêu sử dụng | Cấu hình thuộc tính phù hợp, quét lại. |
Endpoint bị bỏ sót sau đăng nhập | Có thể thấy code xử lý route, nhưng không xác minh phân quyền runtime | Không đưa ra kết luận nếu chưa đăng nhập/khám phá được route | Tài khoản test và ma trận vai trò | Bổ sung authenticated scan và test phân quyền. |

## 11. Những ngộ nhận cần tránh

- **“SAST sạch nghĩa là ứng dụng an toàn.”** Không đúng: rule, phạm vi quét và mô hình phân tích luôn có điểm mù.
- **“DAST không cần hiểu ứng dụng.”** Không đúng: muốn quét tốt phải biết endpoint, vai trò, xác thực, luồng nghiệp vụ và vùng dữ liệu được phép thử.
- **“Alert mức High là lỗ hổng chắc chắn khai thác được.”** Không đúng: phải xác minh bằng chứng, khả năng tiếp cận và tác động trong hệ thống cụ thể.
- **“DAST luôn an toàn vì chỉ gửi HTTP request.”** Không đúng: đặc biệt với active scan, request có thể kích hoạt thay đổi dữ liệu hoặc tiêu thụ nhiều tài nguyên.
- **“SAST và DAST thay cho mọi loại security testing.”** Không đúng: SCA, secret scanning, IaC scanning, review phân quyền, threat modeling và kiểm thử logic nghiệp vụ vẫn có vai trò riêng.

## 12. Tổng kết

**SAST trả lời “trong code có cách xử lý nào đáng ngờ?”; DAST trả lời “ứng dụng đang chạy biểu hiện gì khi được tương tác/kiểm thử?”** SAST giúp tìm và sửa lỗi sớm tại nguồn, còn DAST cung cấp bằng chứng thực tế ở môi trường triển khai. Cả hai cần phạm vi quét phù hợp, rule/scan đủ bao phủ và quy trình xác minh kết quả.

Để áp dụng hiệu quả, hãy bắt đầu bằng những rule SAST có giá trị trên pull request, một bước ZAP Baseline sau deploy staging và quy trình triage có người chịu trách nhiệm. Sau đó mới mở rộng phân tích luồng dữ liệu, authenticated scan, active scan có kiểm soát và policy chặn release theo rủi ro đã được kiểm chứng. Kết hợp đúng kỹ thuật với đúng thời điểm giúp phát hiện sớm lỗ hổng trong mã nguồn **và** xác minh vấn đề ở ứng dụng thực tế.
