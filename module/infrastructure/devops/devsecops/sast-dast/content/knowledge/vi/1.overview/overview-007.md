# Phân biệt SAST, DAST, SCA, quét bí mật và kiểm thử xâm nhập

Trong DevSecOps, không có một công cụ duy nhất có thể phát hiện tất cả lỗ hổng. **SAST** đọc mã và luồng dữ liệu, **DAST** kiểm tra ứng dụng đang chạy, **SCA** rà soát thư viện và thành phần phụ thuộc, **quét bí mật** tìm thông tin xác thực bị lộ, còn **kiểm thử xâm nhập (penetration testing, pentest)** đánh giá khả năng bị khai thác thông qua các kịch bản có chủ đích. Các phương pháp này bổ sung cho nhau vì chúng quan sát những phần khác nhau của hệ thống.

Sau bài này, bạn có thể:
- Giải thích đầu vào, điểm mạnh và giới hạn của năm phương pháp.
- Chọn phép kiểm tra cho một rủi ro cụ thể thay vì chỉ dựa vào tên công cụ.
- Đọc và xác minh một phát hiện, xử lý cảnh báo sai và xác định mức ưu tiên sửa lỗi.
- Đặt các phép kiểm tra vào đúng giai đoạn CI/CD, ví dụ với Semgrep, CodeQL và OWASP ZAP.

## 1. Năm phương pháp đang trả lời năm loại câu hỏi

| Phương pháp | Câu hỏi chính | Đối tượng/đầu vào | Ví dụ phát hiện | Giới hạn điển hình |
| --- | --- | --- | --- | --- |
| **SAST** (Static Application Security Testing) | Mã có chứa luồng xử lý hoặc mẫu lập trình không an toàn không? | Mã nguồn, cây cú pháp, luồng dữ liệu; đôi khi mã biên dịch | Nối chuỗi vào truy vấn SQL, xử lý đầu vào thiếu an toàn, dùng API nguy hiểm | Có thể cảnh báo ở đoạn mã không thể khai thác; khó kết luận trạng thái triển khai thực tế |
| **DAST** (Dynamic Application Security Testing) | Ứng dụng đang chạy phản ứng thế nào trước đầu vào và thao tác kiểm thử? | URL, API, HTTP request/response, phiên đăng nhập, môi trường chạy | SQL injection, XSS, cấu hình HTTP thiếu an toàn, lỗi xác thực có thể tái hiện | Chỉ thấy các đường đi/điểm cuối đã truy cập; khó chỉ ra dòng mã gốc |
| **SCA** (Software Composition Analysis) | Thư viện và thành phần bên thứ ba đang dùng có rủi ro đã biết không? | Manifest, lockfile, danh sách gói, SBOM; đôi khi artifact/image | Phiên bản thư viện có CVE, phụ thuộc bắc cầu dễ bị tấn công, gói hết hỗ trợ | Có CVE không đồng nghĩa ứng dụng khai thác được; phụ thuộc vào cơ sở dữ liệu tư vấn bảo mật |
| **Quét bí mật** (secret scanning) | Có mật khẩu, token, khóa API, khóa riêng tư hoặc chuỗi xác thực bị đưa vào nơi không phù hợp không? | Mã, tệp cấu hình, commit và lịch sử Git, log hoặc artifact nếu được tích hợp | Token thật trong repository, private key trong tệp cấu hình | Có thể bắt nhầm dữ liệu mẫu; không chứng minh token còn hiệu lực hoặc đã bị sử dụng |
| **Pentest** | Trong phạm vi được cho phép, kẻ tấn công có thể khai thác và kết hợp những điểm yếu nào để đạt mục tiêu? | Hệ thống, tài khoản kiểm thử, luồng nghiệp vụ, cấu hình, kết quả từ các công cụ | Vượt quyền theo chuỗi bước, lộ dữ liệu đa người dùng, khai thác kết hợp nhiều lỗi | Bị giới hạn bởi thời gian, phạm vi, kỹ năng và điểm truy cập; không thể bảo đảm “không còn lỗ hổng” |

**Điểm phân biệt quan trọng:** SAST và DAST là cách *kiểm tra mã hay hành vi*, SCA là cách *đánh giá rủi ro của thành phần phụ thuộc*, quét bí mật là cách *tìm vật liệu xác thực nhạy cảm*, còn pentest là *hoạt động kiểm thử có mục tiêu*, có thể sử dụng kết quả của cả bốn loại trên. “Pentest” không đồng nghĩa với việc chạy một máy quét tự động.

### SAST: nhìn từ bên trong mã

SAST có thể phân tích mã trước khi ứng dụng chạy. Một luật đơn giản nhận diện mẫu không an toàn; phân tích sâu hơn có thể theo dõi dữ liệu từ **source** (đầu vào người dùng), qua các bước biến đổi, đến **sink** (vị trí nguy hiểm như thực thi truy vấn SQL hoặc lệnh hệ điều hành). Semgrep thường được dùng để kiểm tra mẫu mã và quy tắc chuyên biệt; CodeQL cho phép truy vấn quan hệ và luồng dữ liệu trong cơ sở dữ liệu phân tích mã.

Ưu thế của SAST là phản hồi sớm ngay trên nhánh phát triển và thường gắn cảnh báo với dòng mã cụ thể. Tuy nhiên, kết quả còn phụ thuộc khả năng phân tích của công cụ, rule, ngôn ngữ và framework. Một cảnh báo SAST là **giả thuyết có bằng chứng trong mã**, chưa tự động là chứng cứ khai thác được trên môi trường thật.

### DAST: nhìn từ bên ngoài ứng dụng

DAST gửi yêu cầu đến ứng dụng đang chạy và quan sát phản hồi. Chẳng hạn, công cụ phát hiện lỗi phản chiếu đầu vào vào HTML, phản hồi bất thường khi đưa ký tự đặc biệt vào tham số, hoặc thiếu header bảo mật. OWASP ZAP có khả năng thu thập endpoint, phân tích thụ động và thực hiện quét chủ động theo cấu hình.

DAST phụ thuộc rất lớn vào **độ bao phủ**: danh sách URL/API, dữ liệu kiểm thử, phiên đăng nhập, vai trò người dùng và khả năng đi qua luồng nghiệp vụ. DAST không truy cập một tính năng thì cũng không thể kết luận tính năng ấy an toàn. Quét chủ động có thể gây thay đổi dữ liệu hoặc tạo tải nên cần chạy trên môi trường và phạm vi đã được cho phép, với tài khoản/dữ liệu kiểm thử phù hợp.

### SCA: nhìn vào chuỗi cung ứng phần mềm

Một ứng dụng có thể viết mã nội bộ cẩn thận nhưng vẫn sử dụng thư viện có lỗ hổng công bố. SCA lập danh mục **phụ thuộc trực tiếp và bắc cầu**, đối chiếu phiên bản với advisory/CVE, rồi hỗ trợ cập nhật hoặc thay thế. SBOM (Software Bill of Materials) giúp mô tả thành phần đang có trong bản xây dựng.

Tính ưu tiên của một phát hiện SCA cần xem phiên bản *thực sự được đóng gói và sử dụng*, khả năng đi đến đoạn mã dễ bị tấn công, cấu hình, mức phơi lộ và khả năng có bản vá. Một CVE xuất hiện trong báo cáo chưa chứng minh tuyến khai thác tồn tại. Ngược lại, việc một thư viện chưa có CVE được công bố cũng không chứng minh nó an toàn.

### Quét bí mật: nhìn vào vật liệu xác thực

Quét bí mật tìm chuỗi giống credential, khóa riêng tư và token trong mã hoặc lịch sử thay đổi. Một số bộ quét dùng mẫu định dạng; một số có khả năng xác thực token thông qua cơ chế phù hợp của nhà cung cấp. Kết quả cần xem xét cẩn thận để tránh làm lộ lại giá trị bí mật trong log, ticket hoặc báo cáo.

Nếu xác định một bí mật **thật** đã xuất hiện trong repository hoặc nơi người khác có thể truy cập, cách xử lý thường là **thu hồi/xoay vòng credential**, cập nhật hệ thống dùng khóa mới và rà soát dấu hiệu sử dụng trái phép; xóa dòng mã hay sửa commit đơn lẻ không tự làm khóa cũ mất hiệu lực. Đặt khóa trong secret manager hoặc kho bí mật của CI/CD, giới hạn quyền và thời hạn sử dụng. Không đưa giá trị token thật vào báo cáo triage.

### Pentest: nhìn vào đường tấn công và tác động nghiệp vụ

Pentester thiết lập giả thuyết, kiểm tra từng bước và có thể kết hợp nhiều lỗ hổng: từ một tài khoản ít quyền, tìm đường truy cập dữ liệu của tài khoản khác hoặc gọi API theo trình tự không được dự tính. Phần lớn máy quét khó hiểu quy tắc nghiệp vụ như “người mua không được hoàn tiền cho đơn của người khác”, trong khi pentest có thể kiểm tra quy tắc ấy bằng nhiều vai trò và trạng thái dữ liệu.

Pentest cần **phạm vi, mục tiêu, thời gian, giới hạn tác động và quyền kiểm thử rõ ràng**. Một đợt pentest là đánh giá tại thời điểm nhất định, không thay thế kiểm tra tự động thường xuyên sau mỗi lần thay đổi mã.

## 2. Cùng một ứng dụng: mỗi phép kiểm tra thấy điều gì?

Giả sử dịch vụ quản lý đơn hàng cung cấp API `GET /api/orders/{id}` và có đoạn Python minh họa sau:

```python
# Ví dụ có chủ ý không an toàn: không dùng trong sản phẩm.
def get_order(conn, order_id, current_user_id):
    sql = f"SELECT id, owner_id, total FROM orders WHERE id = {order_id}"
    return conn.execute(sql).fetchone()
```

Đoạn mã có **hai vấn đề độc lập**:
1. `order_id` được nối trực tiếp vào SQL, tạo nguy cơ **SQL injection** khi dữ liệu đến từ request.
2. Câu truy vấn không hạn chế `owner_id` theo người đang đăng nhập, tạo nguy cơ **Broken Object Level Authorization (BOLA/IDOR)**: người dùng có thể xem đơn hàng không thuộc quyền của mình.

Cách nhìn từ từng phương pháp:

| Phương pháp | Phát hiện có thể có trong tình huống này | Điều phải kiểm tra thêm |
| --- | --- | --- |
| SAST (Semgrep/CodeQL) | Luồng đầu vào đi vào câu SQL được tạo bằng nội suy chuỗi; rule phù hợp có thể gợi ý thiếu kiểm tra quyền | `order_id` thực sự có nguồn gốc từ request không? Có bước kiểm tra/chuẩn hóa và phân quyền ở tầng khác không? |
| DAST (ZAP, kiểm thử API) | Khi gửi request đến API đang chạy, có thể quan sát dấu hiệu SQL injection; thử hai tài khoản có thể làm lộ lỗi phân quyền nếu kịch bản và dữ liệu được thiết kế phù hợp | Endpoint đã được khám phá và xác thực đúng vai trò chưa? Phản hồi có chứng minh truy cập trái phép không? |
| SCA | Không phát hiện trực tiếp hai lỗi trong mã ví dụ; có thể báo riêng thư viện database/web framework đang dùng có CVE | Thư viện có nằm trong bản triển khai, phiên bản bị ảnh hưởng và đường đi khai thác có phù hợp không? |
| Quét bí mật | Không nhằm phát hiện SQL injection hay BOLA; có thể báo thêm API key bị commit vào cấu hình | Chuỗi là credential thật hay mẫu thử? Nếu thật, cần thu hồi/xoay vòng ra sao? |
| Pentest | Dùng tài khoản A và B để thử truy cập đơn của nhau, điều tra kết hợp lỗi phân quyền với các bước nghiệp vụ khác | Kết quả có tái hiện được, nằm trong phạm vi cho phép và thể hiện tác động ra sao? |

Bản sửa ứng dụng có thể kết hợp **truy vấn tham số hóa** với **ràng buộc quyền sở hữu dữ liệu** ngay khi truy vấn:

```python
# Ví dụ sử dụng sqlite3: dấu ? là placeholder của driver.
def get_order(conn, order_id: int, current_user_id: int):
    return conn.execute(
        "SELECT id, owner_id, total "
        "FROM orders WHERE id = ? AND owner_id = ?",
        (order_id, current_user_id),
    ).fetchone()
```

Sau khi sửa, cần kiểm thử hồi quy với hai tài khoản có dữ liệu khác nhau: A lấy đơn của A thành công, A không lấy được đơn của B, B không lấy được đơn của A; đồng thời kiểm thử input không hợp lệ cho `order_id`. Nếu ứng dụng có quyền quản trị hoặc chia sẻ đơn, chính sách truy cập phải được mô hình hóa rõ thay vì mặc định mọi vai trò đều dùng cùng một truy vấn.

**Bài học:** Một lỗi được SAST gợi ý có thể được DAST hoặc kiểm thử thủ công xác minh, nhưng việc sửa SQL injection chưa tự giải quyết lỗi phân quyền. SCA và quét bí mật vẫn cần chạy vì chúng bảo vệ các bề mặt rủi ro khác.

## 3. Chọn kỹ thuật theo loại rủi ro

| Nhu cầu hoặc rủi ro | Ưu tiên kiểm tra | Bổ sung khi cần |
| --- | --- | --- |
| Thay đổi mã xử lý request, truy vấn SQL, template, giải mã dữ liệu | SAST trong pull request | DAST trên endpoint tương ứng; kiểm thử đơn vị/tích hợp về hành vi bảo mật |
| Nghi ngờ XSS, cấu hình cookie/header, lỗi xử lý HTTP trên bản đã triển khai | DAST có crawl và phiên xác thực phù hợp | SAST để lần ra nguồn và sửa chính xác |
| Cập nhật thư viện, framework, phụ thuộc bắc cầu hoặc tạo bản phát hành | SCA trên manifest/lockfile/SBOM của bản build | Kiểm thử đường sử dụng thư viện; quét artifact/container nếu phạm vi có hình ảnh triển khai |
| Có thể đã commit token, mật khẩu, private key | Quét bí mật trên thay đổi và lịch sử liên quan | Xác minh an toàn, thu hồi/xoay vòng, rà soát quyền và nhật ký truy cập |
| Người dùng có thể truy cập tài nguyên của tài khoản khác hoặc vượt bước phê duyệt | Kiểm thử phân quyền và nghiệp vụ có chủ đích; pentest cho các luồng rủi ro cao | DAST/API test với nhiều vai trò; SAST tìm điểm kiểm tra quyền |
| Chuẩn bị đưa hệ thống quan trọng ra Internet hoặc thay đổi kiến trúc đăng nhập/thanh toán | Phối hợp SAST + DAST + SCA + quét bí mật; pentest theo phạm vi rủi ro | Threat modeling, kiểm thử tích hợp và xác nhận khắc phục |

Không nên dùng bảng này như một quy tắc “chỉ chọn một công cụ”. Khi mục tiêu là giảm rủi ro một ứng dụng web, các nguồn bằng chứng thường phải được **ghép** với nhau.

## 4. Phối hợp thành một chu trình DevSecOps

```mermaid
flowchart LR
    A["Lập trình / commit"] --> B["Quét bí mật + SAST nhanh"]
    B --> C["Pull request: SAST sâu + SCA"]
    C --> D["Build, kiểm thử và phát hành artifact"]
    D --> E["Staging: DAST có xác thực"]
    E --> F["Đánh giá và xử lý phát hiện"]
    F --> G["Phát hành có kiểm soát"]
    G --> H["Theo dõi, quét định kỳ, pentest theo rủi ro"]
    H -. "Thông tin lỗ hổng mới" .-> C
```

Một cách phân công thực tế:

1. **Trên máy lập trình/commit:** kiểm tra nhanh các chuỗi bí mật và một số quy tắc SAST để chặn lỗi đơn giản trước khi đẩy mã. Cấu hình tránh log token nguyên vẹn.
2. **Khi tạo pull request:** chạy SAST với rule phù hợp ngôn ngữ/framework; chạy SCA trên dependency manifest và lockfile. Trình bày kết quả ngay trong nơi review, gắn vị trí mã và đường nâng cấp.
3. **Khi build:** đối chiếu chính xác dependency của bản build; tạo SBOM nếu quy trình yêu cầu. Có thể bổ sung kiểm tra image, cấu hình hạ tầng và artifact, nhưng đó là những bề mặt kiểm tra riêng cần định nghĩa rõ.
4. **Trên staging:** triển khai ứng dụng và chạy DAST với URL, test account, quyền truy cập, dữ liệu và giới hạn tải cụ thể. Bắt đầu từ passive/baseline scan; chỉ dùng active scan trong môi trường và phạm vi cho phép.
5. **Trước các phát hành rủi ro cao và theo chu kỳ:** pentest các luồng nhạy cảm như đăng nhập, phân quyền, thanh toán, nhập/xuất dữ liệu; xác minh bản vá bằng kiểm thử lại.
6. **Sau khi phát hành:** giám sát advisory mới cho các gói đang dùng, quét lại theo lịch và gắn phát hiện mới với người chịu trách nhiệm xử lý.

### Ví dụ lệnh tham khảo

SAST với **Semgrep**: quét repository bằng bộ rule tự động và xuất báo cáo JSON:

```bash
semgrep scan --config auto --json --output semgrep.json .
```

SAST với **CodeQL CLI** trên một dự án Python: tạo cơ sở dữ liệu mã rồi chạy bộ truy vấn:

```bash
codeql database create ./codeql-db --language=python --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql.sarif
```

DAST với **OWASP ZAP** (giả sử chạy trong môi trường đã cài các script của ZAP): dùng baseline scan với địa chỉ staging đã được cho phép:

```bash
zap-baseline.py -t https://staging.example.test -J zap-report.json
```

Các lệnh trên là **mẫu khởi đầu**, cần điều chỉnh theo bản công cụ, cách cài đặt, chính sách rule, quyền truy cập và vị trí lưu artifact của pipeline. Với CodeQL, môi trường cần có CLI và query pack tương ứng; với ZAP, địa chỉ `staging.example.test` chỉ là ví dụ, không phải đích cần quét. ZAP baseline thiên về khám phá và kiểm tra thụ động; muốn xác minh các lỗi đòi hỏi payload chủ động phải lập kịch bản kiểm thử phù hợp và xin quyền quét rõ ràng.

**Không đánh đồng exit code với mức độ rủi ro.** Ban đầu nên thu thập báo cáo và phân loại; sau khi có baseline ổn định, có thể chặn merge/release với phát hiện mới đã xác nhận hoặc đáp ứng tiêu chí chặn do đội quy định. Một CVE điểm CVSS cao nhưng không đi vào đường triển khai có thể cần xử lý khác với một lỗ hổng phân quyền dễ khai thác đang mở ra Internet.

## 5. Đọc một phát hiện và xử lý cảnh báo sai

Một báo cáo hữu ích thường có: công cụ và phiên bản/rule, vị trí mã hoặc endpoint, yếu tố đầu vào, mô tả bằng chứng, mức độ nghiêm trọng, điều kiện ảnh hưởng, mã CVE/CWE nếu liên quan, và gợi ý khắc phục. **Severity do công cụ gắn không tự thay thế đánh giá tác động trong hệ thống cụ thể.**

Quy trình triage có thể áp dụng cho cả năm phương pháp:

1. **Xác định đúng đối tượng:** repository, nhánh, phiên bản artifact, môi trường, endpoint, thư viện hay credential nào được nhắc tới.
2. **Kiểm tra bằng chứng:** SAST có source-to-sink hợp lý không; DAST có HTTP request/response tái hiện không; SCA có đúng phiên bản và đường phụ thuộc không; secret scanning có đúng định dạng và ngữ cảnh không; pentest có bước tái hiện và kết quả rõ ràng không.
3. **Đánh giá khả năng ảnh hưởng:** đoạn mã có thể chạy được không; endpoint có phơi lộ không; có yêu cầu xác thực/đặc quyền không; thành phần dễ bị tấn công có được gọi không; dữ liệu và chức năng nào chịu tác động.
4. **Phân loại:** `confirmed` (đã xác nhận), `false positive` (cảnh báo sai), `needs investigation` (cần kiểm tra thêm), hoặc `accepted risk` (chấp nhận rủi ro có thời hạn và người chịu trách nhiệm). Có thể dùng trạng thái khác theo hệ thống quản lý nội bộ nhưng phải giữ ý nghĩa nhất quán.
5. **Khắc phục và kiểm thử hồi quy:** sửa gốc, bổ sung test cho kịch bản đã phát hiện, quét lại bằng công cụ liên quan; xác nhận phát hiện cũ không còn và chức năng hợp lệ vẫn hoạt động.
6. **Ghi dấu quyết định:** ai xác minh, bằng chứng nào, lý do ưu tiên/loại trừ, liên kết commit sửa, thời điểm cần xem lại. Mọi ngoại lệ nên có chủ sở hữu và ngày hết hạn.

### Phân biệt cảnh báo sai với âm tính giả

- **Dương tính giả (false positive):** công cụ báo lỗi nhưng khi kiểm tra không có lỗ hổng tương ứng trong ngữ cảnh được đánh giá. Ví dụ SAST cảnh báo biến đi vào SQL ở một nhánh chỉ sử dụng chuỗi hằng được kiểm soát, hoặc secret scanner nhận nhầm chuỗi tài liệu mẫu. Trước khi loại trừ, cần chứng minh dữ liệu thật không thể đi vào nhánh nguy hiểm.
- **Âm tính giả (false negative):** lỗ hổng có tồn tại nhưng công cụ bỏ sót. Ví dụ DAST quét không có tài khoản đăng nhập nên không thấy chức năng quản trị; SAST không hiểu cơ chế gọi hàm động của framework; SCA không nhìn thấy dependency được chép thủ công ngoài manifest.

Không nên tắt toàn bộ một rule chỉ vì một cảnh báo sai. Hãy sửa cấu hình, thêm rule exception **hẹp, có giải thích** và kiểm tra lại khi mã thay đổi. Với secret scanning, việc xác minh phải tránh gọi thử một token thật vào dịch vụ ngoài phạm vi được phép.

### Ví dụ ưu tiên xử lý

| Phát hiện | Cần xác minh | Quyết định thực tế |
| --- | --- | --- |
| SAST báo SQL injection ở API nhận input Internet | Đường dữ liệu từ request đến truy vấn; có parameterization hoặc kiểm tra quyền ở nơi khác không | Nếu xác nhận: sửa truy vấn, kiểm thử dữ liệu bất thường và thêm regression test |
| DAST báo thiếu header bảo mật | Header nào, trên route nào, có được reverse proxy thêm ở tầng khác không | Xác minh bằng phản hồi thực tế và đánh giá ảnh hưởng trước khi cấu hình |
| SCA báo CVE trong dependency bắc cầu | Bản có nằm trong artifact không, có bản vá không, có gọi chức năng bị ảnh hưởng không | Ưu tiên theo khả năng phơi lộ và tác động; ghi nhận lý do khi hoãn |
| Secret scanner báo token trong lịch sử Git | Chuỗi có phải credential thật, đã từng được phát hành hoặc chia sẻ, còn hiệu lực không | Nếu thật: thu hồi/xoay vòng ngay theo quy trình, không đăng lại giá trị trong ticket |
| Pentest chỉ ra tài khoản A đọc được dữ liệu của B | Tài khoản, quyền, bước tái hiện, dữ liệu được phép kiểm thử, kết quả sau sửa | Sửa kiểm soát truy cập phía server và chạy lại kịch bản nhiều vai trò |

## 6. Đo hiệu quả theo khả năng giảm rủi ro

Đếm tổng số cảnh báo có thể gây hiểu nhầm: bật thêm rule thường làm số lượng tăng dù hệ thống chưa kém an toàn hơn. Một số thước đo thiết thực hơn gồm:

- **Độ bao phủ:** tỷ lệ repository/nhánh/bản build đã chạy SAST, SCA và secret scanning; tỷ lệ endpoint và vai trò thực sự được DAST kiểm thử.
- **Thời gian xử lý:** thời gian từ lúc phát hiện đến xác minh, từ xác minh đến khắc phục, nhất là với lỗi nghiêm trọng đã xác nhận.
- **Chất lượng kết quả:** tỷ lệ cảnh báo được xác minh, tỷ lệ dương tính giả, số phát hiện tái xuất hiện sau khi sửa.
- **Rủi ro tồn đọng:** số phát hiện nghiêm trọng đang mở, thời gian mở và ngoại lệ đã quá hạn; phân tách theo môi trường có thể khai thác.
- **Hiệu quả phòng ngừa:** số lỗi có regression test và số lỗi được phát hiện trước khi triển khai so với sau phát hành.

Không nên xem số lượng lỗ hổng bằng không là bằng chứng chắc chắn an toàn. Kết luận phải gắn với **phạm vi, thời điểm, cấu hình, dữ liệu và khả năng bao phủ** của từng phép kiểm tra.

## 7. Tình huống tự kiểm tra

**Tình huống A:** Repository không có SQL injection theo SAST, nhưng staging vẫn có endpoint phản hồi khác thường khi nhận payload. Có thể bỏ kết quả DAST không?

**Không.** SAST có thể bỏ sót do thiếu rule, luồng dữ liệu phức tạp hoặc lỗi nằm trong thành phần/configuration đang chạy. Cần tái hiện phản hồi, kiểm tra ảnh hưởng, đối chiếu phiên bản được triển khai và lần về mã/cấu hình.

**Tình huống B:** SCA phát hiện thư viện phụ thuộc có CVE nghiêm trọng, nhưng DAST không thấy dấu hiệu khai thác. Có thể kết luận CVE không ảnh hưởng không?

**Chưa.** DAST có thể chưa chạm tới tuyến dễ bị tấn công. Cần xác nhận phiên bản, điều kiện khai thác, mức độ sử dụng và độ phơi lộ; ưu tiên cập nhật hoặc biện pháp giảm thiểu theo rủi ro thực tế.

**Tình huống C:** Sau khi xóa API key khỏi tệp cấu hình và tạo commit mới, secret scanner không còn báo ở bản mới. Công việc đã hoàn tất chưa?

**Chưa.** Credential có thể vẫn ở lịch sử repository, bản sao, artifact hoặc log. Cần thu hồi/xoay vòng khóa, cập nhật nơi sử dụng và kiểm tra truy cập nghi ngờ theo quy trình vận hành.

**Tình huống D:** Đội muốn chắc rằng nhân viên chỉ có thể xem đơn hàng thuộc nhóm của mình. Chỉ chạy DAST tự động có đủ không?

**Không.** Cần thiết kế kịch bản nhiều danh tính và dữ liệu giữa các nhóm, kiểm thử phân quyền phía server, và có thể pentest các luồng nhạy cảm. DAST phát huy tác dụng khi được cấu hình vai trò và kịch bản phù hợp.

## Ghi nhớ

- **SAST** trả lời “mã có mẫu hoặc luồng nguy hiểm nào?”; **DAST** trả lời “hệ thống đang chạy có biểu hiện dễ bị khai thác nào?”.
- **SCA** quản lý rủi ro từ thư viện/phụ thuộc; **quét bí mật** tìm credential bị lộ và thường kéo theo yêu cầu thu hồi khóa.
- **Pentest** kiểm tra các mục tiêu tấn công và luồng nghiệp vụ trong phạm vi cho phép, kết hợp công cụ với suy luận của người kiểm thử.
- Chọn phép kiểm tra theo **rủi ro cần tìm, đối tượng có thể quan sát và giai đoạn triển khai**; đặt các phép quét lặp lại trong CI/CD, đồng thời duy trì xác minh thủ công và kiểm thử hồi quy cho phát hiện quan trọng.
