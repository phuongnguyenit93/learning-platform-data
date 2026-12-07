# Thiết kế quality gate cho mã mới và lỗi bảo mật

## 1. Quality gate không chỉ là nút màu xanh

Trong một nhóm phát triển Java Spring, mỗi pull request (PR) thường có nhiều thay đổi: sửa lỗi nghiệp vụ, thêm API, chỉnh quyền truy cập và tái cấu trúc mã. Nếu chỉ nhìn số cảnh báo trên toàn bộ repository, một dự án cũ có hàng nghìn vấn đề sẽ khó áp dụng một chính sách chất lượng khả thi. Ngược lại, nếu gate chỉ nhìn coverage hoặc duplication, một thay đổi mới chứa lỗ hổng bảo mật vẫn có thể được hợp nhất.

**SonarQube** hỗ trợ phân tích tĩnh mã nguồn, phân loại vấn đề và đánh giá **quality gate** trên các điều kiện có thể đo được. Tư tưởng **Clean as You Code** tập trung giữ **mã mới hoặc mã thay đổi** đạt chất lượng đã xác định, đồng thời quản lý nợ tồn đọng theo lộ trình riêng. Khi thiết kế gate bảo mật, điều cần trả lời không phải chỉ là “SonarQube có báo OK không?” mà là:

- **Mã mới được định nghĩa thế nào?** PR so với nhánh đích, hoặc nhánh dài hạn so với baseline nào?
- **Bộ quy tắc được bật gồm những gì?** Có rule phù hợp ngôn ngữ, framework và rủi ro của sản phẩm không?
- **Điều kiện bảo mật có được đo trên phần mã cần kiểm?** Có lỗ hổng mới, security hotspot chưa review, hoặc cảnh báo quan trọng chưa được xử lý không?
- **Coverage/duplication có dữ liệu hợp lệ?** Test report và các module quan trọng có thật sự được phân tích không?
- **Kết quả có thuộc đúng commit/build?** Pipeline có chờ kết quả server và xử lý đúng trạng thái lỗi không?
- **Công cụ chưa kiểm được những gì?** SonarQube là một lớp SAST/quality analysis, không thay thế Semgrep, CodeQL, ZAP và các phép thử phân quyền có xác thực.

Bài thuộc chương **SAST với SonarQube** của module **DEVSECOPS_SAST_DAST**, được thiết kế để giúp người học phân biệt **SAST** và **DAST**, đọc/xác minh kết quả, giảm cảnh báo sai và tích hợp các phép kiểm tra bảo mật vào CI/CD. Trọng tâm của bài là **thiết kế quality gate cho mã mới và lỗi bảo mật**: vừa đủ nghiêm để chống hồi quy, vừa minh bạch để không ngăn phát triển vì những điều kiện thiếu cơ sở.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **Quality Profile**, **Quality Gate**, **analysis result**, **new code period** và **issue workflow**.
2. Giải thích *Clean as You Code* và lý do ưu tiên mã mới, nhưng không bỏ qua rủi ro cũ nghiêm trọng.
3. Chọn điều kiện gate về **security/reliability/maintainability**, **new-code coverage**, **duplication** và **Security Hotspots Reviewed** khi phiên bản hỗ trợ.
4. Phân biệt **Vulnerability** và **Security Hotspot**, mức nghiêm trọng với trạng thái review, và các giới hạn của SAST.
5. Đưa SonarQube vào PR/build CI một cách **đúng commit, đúng nhánh và đúng thời điểm chờ kết quả**.
6. Ngăn tình huống **scanner lỗi, thiếu module hoặc thiếu coverage report** nhưng pipeline lại coi là PASS.
7. Thiết kế chính sách xử lý **new finding, legacy debt, false positive, accepted risk** và trường hợp ngoại lệ có owner.
8. Thực hành trên Java Spring lab, mô phỏng thay đổi có lỗi bảo mật và kiểm nghiệm gate trước khi áp dụng rộng.

**Lưu ý phiên bản:** giao diện, tên metric, Quality Gate conditions, kiểu trải nghiệm phân loại rule và khả năng phân tích branch/PR có thể khác giữa **SonarQube Server, SonarQube Cloud, các phiên bản và gói tính năng**. Các ngưỡng, trạng thái và ví dụ trong bài đều được ghi là **chính sách minh họa**, không phải khẳng định mọi phiên bản SonarQube đều có sẵn y hệt. Khi triển khai thật, hãy đối chiếu tính năng và cấu hình trên bản đang vận hành.

## 2. Hệ thuật ngữ: nhiều khái niệm không thể thay thế cho nhau

| Thuật ngữ | Ý nghĩa | Lỗi hiểu thường gặp |
| --- | --- | --- |
| **Static analysis** | Phân tích mã bằng rules mà không cần thực thi ứng dụng như DAST | Coi mọi issue là khai thác được |
| **Quality Profile** | Tập các quy tắc phân tích được bật cho một ngôn ngữ | Tưởng đó là ngưỡng PASS/FAIL |
| **Quality Gate** | Tập điều kiện trên metrics hoặc trạng thái phân tích để quyết định chất lượng | Tưởng gate tự phát hiện lỗ hổng |
| **Project analysis** | Một lượt SonarQube phân tích project/branch/revision | Coi job chạy xong là server đã đánh giá xong |
| **New Code** | Phần mã mới theo định nghĩa baseline của project/branch/PR | Coi nó luôn là mọi file trong commit |
| **Overall Code** | Phạm vi code toàn dự án được phân tích | Coi debt cũ là do PR mới |
| **Issue** | Phát hiện theo một quy tắc/mô hình | Coi mọi issue là confirmed vulnerability |
| **Vulnerability** | Kết quả SonarQube phân loại là vấn đề bảo mật cần khắc phục/xác minh | Coi issue type là bằng chứng runtime |
| **Security Hotspot** | Đoạn mã nhạy cảm cần con người kiểm tra ngữ cảnh sử dụng | Coi mọi hotspot là lỗ hổng thật |
| **Security review** | Quy trình xác minh hotspot/finding theo code/context | Chỉ bấm Reviewed mà không xem code |
| **Coverage** | Phần mã được test report xác nhận thực thi theo metric | Coi coverage là tỷ lệ kiểm thử bảo mật |
| **Quality Gate Status** | Kết quả server đánh giá các điều kiện gate | Đồng nhất với scanner process exit code |
| **Security Gate** | Chính sách chặn bảo mật tổng thể của tổ chức | Cho rằng SonarQube bao quát mọi nguồn rủi ro |

### 2.1. Quality Profile trả lời “phát hiện gì?”

Ví dụ team Java muốn kích hoạt quy tắc về:

- Ghép dữ liệu không tin cậy vào câu SQL, nếu bản SonarQube/engine có khả năng tương ứng.
- Cấu hình TLS không an toàn, thuật toán mật mã yếu hoặc cách xử lý input nguy hiểm.
- Các lỗi correctness/reliability và code smells ảnh hưởng bảo trì.

**Quality Profile** quyết định phạm vi rule thực thi và có thể đi kèm cấu hình mức nghiêm trọng. Nếu rule về một mẫu lỗi không được bật hoặc ngôn ngữ/framework chưa được hỗ trợ, quality gate **không thể suy ra lỗi ấy đã được loại bỏ** từ một báo cáo sạch.

### 2.2. Quality Gate trả lời “đủ tiêu chí chấp nhận chưa?”

Một **Quality Gate** có thể yêu cầu:

~~~text
Trên NEW CODE theo baseline đã duyệt:
  Security issues/new vulnerabilities: đáp ứng điều kiện của tổ chức
  Reliability/security ratings: đáp ứng ngưỡng đã duyệt
  Test coverage: đủ ngưỡng trên phần mã mới có thể đo
  Duplicated lines: không vượt ngưỡng
  Security hotspots: được review khi metric/policy hỗ trợ
~~~

Gate không tự thay thế việc **chọn rule, chạy scanner, nhập test report hoặc xác minh findings**. Một hệ thống đủ coverage và không có lỗi SonarQube nhưng thiếu test authorization user A/B vẫn có thể có BOLA.

### 2.3. Sơ đồ từ rule đến quyết định hợp nhất PR

~~~mermaid
flowchart TD
    A["PR commit và mã nguồn"] --> B["Sonar scanner + Quality Profile"]
    B --> C["SonarQube server xử lý analysis"]
    C --> D["Issues, Hotspots, Measures trên New Code"]
    D --> E["Quality Gate evaluation"]
    E --> F{"Gate đạt?"}
    F -->|Có| G["Kiểm các gates bổ trợ: SAST/DAST, tests, policy"]
    F -->|Không| H["Điều tra, sửa mã hoặc xử lý ngoại lệ"]
    G --> I{"Tất cả yêu cầu phát hành đạt?"}
    I -->|Có| J["Merge/release theo quy trình"]
    I -->|Không| H
~~~

**SonarQube gate là một đầu vào quan trọng**, không tự là quyền phê duyệt phát hành cuối cùng. Việc gate PASS không xác nhận runtime authorization, MFA/SSO, API tenant isolation hoặc vulnerability trong dependency nếu phép phân tích tương ứng chưa được đưa vào.

## 3. Clean as You Code: cải thiện mã mới mà không bóp méo bức tranh rủi ro

Chiến lược **Clean as You Code** khuyến khích đặt chuẩn rõ cho **mã mới hoặc mã vừa thay đổi** thay vì buộc một dự án đã tồn tại lâu năm phải xử lý toàn bộ technical debt trong cùng PR. Có thể hình dung:

~~~text
Legacy repository:
  260 issues đã có trước kỳ đo
  Nhiều file có test coverage thấp
  Một số module có duplication cao

Pull request:
  Thêm endpoint /lab/orders/search
  Sửa lớp SQL helper và cập nhật controller

Mục tiêu gate:
  Không tạo thêm vấn đề bảo mật nghiêm trọng trên new code
  Mã mới có coverage và duplication theo chính sách
  Không làm mất các kiểm soát bảo mật đang có

Mục tiêu khác, không bỏ quên:
  Lập kế hoạch giải quyết 260 vấn đề legacy theo rủi ro
~~~

Không nên sử dụng “new code clean” để **che giấu một lỗ hổng cũ đã xác minh có thể khai thác nghiêm trọng**. Nếu một legacy vulnerability ảnh hưởng dữ liệu nhạy cảm và vượt khẩu vị rủi ro, tổ chức có thể đặt **additional overall-code/security release blockers** hoặc lịch xử lý riêng. Cần tách **chất lượng thay đổi mới** và **rủi ro còn tồn tại của hệ thống**.

### 3.1. Hai trục đánh giá độc lập

| Trục | Câu hỏi | Gợi ý chính sách |
| --- | --- | --- |
| **New-code gate** | PR này có làm tệ hơn hoặc mang lỗi mới không? | Cứng rắn với security, coverage và duplication của mã mới |
| **Existing-risk management** | Tồn đọng cũ có rủi ro nào phải giải quyết trước release? | Risk register, SLA, owner, periodic assessment và exception |

Một dự án có thể đạt new-code gate nhưng **vẫn chưa đủ điều kiện release** do lỗ hổng cũ chưa được giảm thiểu. Ngược lại, legacy debt lớn không nhất thiết khiến mọi PR chỉ sửa lỗi nhỏ bị chặn, nếu chính sách đã phân tầng phù hợp.

### 3.2. “Mã mới” không có nghĩa “toàn bộ file bị sửa”

SonarQube xác định **New Code** dựa trên phương pháp so sánh và dữ liệu SCM/branch, không đơn giản lấy toàn bộ file nằm trong danh sách changed files. Một file 2.000 dòng chỉ sửa 15 dòng không nhất thiết có 2.000 dòng được coi là mã mới. Tuy nhiên, refactoring lớn, formatting hàng loạt, file renames và cách tính baseline có thể làm **phạm vi new code thay đổi**; hãy kiểm thay vì tự suy.

### 3.3. Điều cần xem khi định nghĩa new code

- Mục tiêu là **PR ngắn**, **release branch**, hay **nhánh phát triển dài hạn**?
- Baseline được xác định theo **reference branch, phiên bản trước hoặc cửa sổ thời gian**, tùy khả năng SonarQube đang dùng?
- SCM blame/history có đầy đủ để SonarQube nhận diện thay đổi không?
- Project hoặc nhánh có **new code definition được phê duyệt** và ổn định không?
- Khi thay baseline, có báo **số lượng dòng mới, coverage và vấn đề biến động** không?

Thay đổi phương pháp định nghĩa new code có thể làm gate chuyển từ FAIL sang PASS **dù source code không được sửa**. Đó là thay đổi chính sách/measurement cần review.

## 4. Thiết lập New Code Definition có chủ đích

Các sản phẩm và phiên bản SonarQube hỗ trợ những lựa chọn new-code period khác nhau. Những phương pháp thường được nhắc tới là **so với phiên bản trước**, **so với nhánh tham chiếu** hoặc **theo số ngày**, với chi tiết sẵn có phụ thuộc loại project/branch. PR thường so sánh với **target branch** qua cơ chế PR analysis khi tính năng hỗ trợ.

### 4.1. So với nhánh tham chiếu

~~~text
Main branch: đường baseline ổn định
Feature PR: tập thay đổi so với main
SonarQube PR analysis: new-code measures trong phạm vi thay đổi
Quality gate: áp điều kiện cho PR
~~~

Hợp lý khi muốn đo **mã mới của feature** đối với trạng thái chung. Tuy nhiên một PR có thể được phân tích sai baseline nếu PR target bị cấu hình nhầm, server không có hỗ trợ PR analysis hoặc checkout history thiếu. Cần kiểm **branch key, PR key/base, SCM và commit SHA** được job ghi nhận.

### 4.2. Theo phiên bản phát hành trước

Một dự án có chu kỳ phát hành rõ có thể chọn so với **version baseline**. Khi khai báo phiên bản mới, new-code window thay đổi theo cách công cụ hỗ trợ. Cần xác định:

- Ai được phép cập nhật project version/baseline?
- Việc cập nhật được thực hiện ở bước nào của release?
- Liệu một thay đổi version chỉ nhằm “reset gate” có bị phát hiện không?
- Khi release branch tồn tại nhiều tháng, new code có bao gồm thay đổi cần kiểm hay không?

Không đổi version tùy tiện để loại các issues vừa được báo. Phân biệt **thay đổi sản phẩm** với **thay đổi mốc tính metrics**.

### 4.3. Theo số ngày

Một cửa sổ thời gian có thể phù hợp một số mô hình phát triển, nhưng dễ khiến mã từng được coi là mới **tự rời khỏi kỳ đo khi thời gian trôi qua**, trong khi lỗi chưa được xử lý. Nếu sử dụng, phải có **issue SLA và overall risk controls** bổ trợ; không coi việc hết ngày là remediation.

### 4.4. Bảng lựa chọn định nghĩa

| Bối cảnh | Lựa chọn cân nhắc | Rủi ro phải kiểm |
| --- | --- | --- |
| Pull request | So với target branch khi PR analysis được hỗ trợ | Sai base, thiếu SCM history hoặc PR metadata |
| Nhánh release dài hạn | Reference branch hoặc previous-version baseline theo chính sách | Branch divergence và thay đổi phiên bản |
| Dự án deploy liên tục | Reference branch hoặc new-code window phù hợp | Drift baseline, issues quá hạn |
| Legacy được tiếp quản | Baseline được duyệt + remediation register | Reset baseline để “xóa” issues |
| Monorepo nhiều modules | Theo project/service inventory, có owner | Module bỏ quét hoặc di chuyển đường dẫn |

Một baseline tốt là baseline có **người chịu trách nhiệm, lịch thay đổi được biết và khả năng kiểm chứng**. Không để developer tự hạ chuẩn trong cùng PR bị chặn mà không có review từ chủ chính sách.

## 5. Những chỉ số phổ biến của quality gate

SonarQube đo các thuộc tính chất lượng và bảo mật khác nhau; tên hiển thị, **mô hình phân loại** (standard hay đa chiều theo phiên bản), điều kiện sẵn có và cách tính có thể khác. Bảng sau mô tả **ý nghĩa vận hành**, không ấn định mặc định của một phiên bản cụ thể.

| Nhóm | Điều cần đánh giá | Đừng suy ra |
| --- | --- | --- |
| **Security/Vulnerabilities** | Những phát hiện bảo mật mới hoặc security rating theo policy | Không có mọi loại lỗ hổng |
| **Reliability/Bugs** | Lỗi correctness/reliability mới | Không có lỗ hổng logic nghiệp vụ |
| **Maintainability/Code Smells** | Khả năng bảo trì/rủi ro kỹ thuật của mã mới | Một smell là vulnerability |
| **Coverage on New Code** | Phần mã mới được test report ghi nhận theo metric | Các security tests đã đạt |
| **Duplicated Lines on New Code** | Tỷ lệ dòng trùng lặp trong phạm vi đo | Mã trùng luôn không an toàn |
| **Security Hotspots Reviewed** | Những hotspots cần xem đã được review theo workflow hỗ trợ | Hotspot được review đều là lỗ hổng đã sửa |
| **New Issues** | Số/vùng vấn đề mới thuộc quality model | Issue type/severity đều có impact tương đương |

### 5.1. Security rating và số vulnerabilities

Một gate có thể được biểu diễn bằng **security rating đạt hạng tốt** hoặc điều kiện về **new vulnerabilities/issues**, tùy sản phẩm/version/experience. Đừng cấu hình đồng thời những điều kiện trùng nghĩa mà không biết chúng có tạo hiệu ứng khác nhau không. Điều quan trọng là **cam kết cụ thể**:

> Không chấp nhận lỗ hổng mới vượt chính sách trên phần mã mới đã phân tích; nếu có finding cần xác minh, áp workflow triage và exception đã duyệt.

Một high-severity finding chưa được xác minh có thể cần **HOLD/NEEDS_TRIAGE** ở cổng tổng hợp của tổ chức, thay vì tự coi là false positive hoặc mặc định confirmed chỉ theo nhãn.

### 5.2. Reliability và maintainability không thể thay cho security

Một đoạn code có 0 bugs và 0 smells vẫn có thể lộ dữ liệu chéo tenant. Một đoạn code có một code smell về tên biến không đồng nghĩa có SQL injection. Hãy sử dụng **nhiều chiều gate độc lập**, quyết định ngưỡng tương xứng với rủi ro, và đừng dùng “quality score” chung để bù cho một **security blocker**.

### 5.3. Coverage không phải phát hiện bảo mật

Nếu 95% dòng mới được unit test chạy qua nhưng không có ca user B đọc tài nguyên user A, không có bằng chứng rằng **object-level authorization** đã được kiểm. Nếu coverage chỉ 30% do report JaCoCo không được import, chưa chắc code không có unit tests: cần phân biệt **thiếu execution**, **thiếu report** và **nhập sai report**.

### 5.4. Duplication là một điều kiện bảo trì

Giảm duplication có thể giảm khả năng bug được copy sang nhiều chỗ, nhưng một finding SQLi vẫn phải bị xử lý kể cả duplication thấp hơn ngưỡng. Cùng logic, một PR fail vì **duplicated lines** phải được thông báo như vấn đề maintainability, không ghi thành vulnerability.

## 6. Mẫu quality gate cho New Code và Security

Ví dụ dưới đây dùng các ngưỡng được nhiều đội tham khảo để minh họa cách suy nghĩ, **không phải ngưỡng mặc định bắt buộc của mọi SonarQube**:

| Điều kiện minh họa | Ngưỡng minh họa | Ý nghĩa quản trị |
| --- | --- | --- |
| New-code security | Không có new unaccepted vulnerabilities hoặc security condition fail | Không đưa vấn đề bảo mật mới chưa xử lý vào sản phẩm |
| New-code reliability | Rating đạt yêu cầu, ví dụ hạng A khi được hỗ trợ | Không tạo lỗi correctness mới theo profile |
| New-code maintainability | Rating đạt yêu cầu, ví dụ hạng A khi được hỗ trợ | Duy trì khả năng sửa đổi của code mới |
| Coverage on new code | Ví dụ từ **80%** trở lên với các trường hợp đủ điều kiện | Đảm bảo test report được nhập và có ý nghĩa |
| Duplicated lines on new code | Ví dụ **không quá 3%** | Hạn chế copy/paste trong code mới |
| New Security Hotspots Reviewed | Ví dụ **100% đã được review** khi hỗ trợ | Mỗi hotspot mới có quyết định review theo ngữ cảnh |

**80% và 3% chỉ là ví dụ**, không phải bằng chứng 80% là đủ cho mọi ứng dụng hay một khẳng định về preset ở phiên bản hiện hành. Một controller xử lý thanh toán, quyền admin hoặc dữ liệu nhạy cảm có thể cần **security regression tests đầy đủ ở mức thuộc tính** dù coverage tổng cao. Với rất ít dòng mới, cách gate xử lý ngưỡng coverage có thể có **grace period/điều kiện đặc thù theo phiên bản**; phải kiểm hiệu lực thực tế trước khi áp.

### 6.1. Gate không nên “bù trừ”

~~~text
New-code coverage: 95%         PASS
New-code duplication: 1.0%     PASS
New-code reliability: A        PASS
New-code security: FAIL        FAIL
Security hotspot review: DONE  PASS

Overall quality gate: FAIL
~~~

Một điều kiện bảo mật FAIL không bị bù bởi coverage rất cao. Đây là logic quan trọng khi giải thích vì sao PR đã đủ unit tests vẫn bị chặn.

### 6.2. Cổng ứng dụng ngoài SonarQube

Một số chính sách không thể thể hiện đầy đủ bằng điều kiện metric sẵn có, chẳng hạn:

- Mọi route admin mới phải có **API authorization regression tests**.
- Không còn **confirmed critical findings** ở Semgrep/CodeQL ngoài phạm vi SonarQube.
- DAST ZAP phải có **authenticated coverage** ở các operation quan trọng.
- Phải **revoke test sessions và cleanup fixtures** sau staging tests.

Những yêu cầu đó cần **gate tổng hợp bên ngoài** hoặc CI jobs bổ trợ. Đừng cố gán một SonarQube metric không phản ánh nội dung cần kiểm rồi gọi đã bao phủ rủi ro.

## 7. Vulnerability khác Security Hotspot như thế nào?

Trong SonarQube, một **Vulnerability** biểu thị phát hiện mà rule đánh giá là vấn đề bảo mật cần xử lý hoặc xác minh. **Security Hotspot** chỉ ra đoạn mã có hoạt động nhạy cảm, cần **con người review ngữ cảnh sử dụng** để xác định nó có an toàn không. Các loại này có workflow, trạng thái và tiêu chí gate không hoàn toàn giống nhau.

### 7.1. Ví dụ phân biệt

| Quan sát từ mã | Có thể được báo như | Việc reviewer phải làm |
| --- | --- | --- |
| Dữ liệu người dùng ghép vào raw SQL sink | Vulnerability nếu engine/rule có mô hình phù hợp | Kiểm nguồn, sink, parameterization và path |
| Sử dụng thuật toán mã hóa nhạy cảm | Hotspot tùy rule | Kiểm mục đích, mode, key handling và threat model |
| Cấu hình cookie hoặc TLS đáng chú ý | Hotspot hoặc vulnerability tùy rule | Kiểm deployment/transport và chính sách |
| Request đi vào admin route thiếu kiểm quyền | Có thể không được tự phát hiện | Dùng security review và API A/B authorization tests |
| Một vùng code giống pattern nguy hiểm nhưng có guard | Vẫn có thể xuất hiện alert | Chứng minh guard/bảo vệ và xử lý trạng thái đúng |

Không đồng nhất **mọi hotspot với một confirmed vulnerability**. Nếu phát hiện được đánh dấu “reviewed” hoặc “safe” sau review, việc này **không chứng minh các security controls khác đều an toàn**.

### 7.2. Workflow review hotspot

~~~mermaid
flowchart TD
    A["New Security Hotspot"] --> B["Giao owner và đọc mã/context"]
    B --> C{"Có rủi ro thực theo threat model?"}
    C -->|Có| D["Tạo issue/fix; kiểm regression"]
    C -->|Không| E["Ghi lý do safe theo quy trình"]
    C -->|Chưa rõ| F["Needs review / điều tra thêm"]
    D --> G["Review kết quả và evidence"]
    E --> G
    F --> B
~~~

Các nút và nhãn trong sơ đồ mô tả **quy trình logic**; tên trạng thái cụ thể trên giao diện SonarQube có thể khác theo phiên bản. Điều quan trọng là **có người chịu trách nhiệm, quyết định có bằng chứng và không đóng hotspot chỉ để làm đủ tỷ lệ review**.

### 7.3. “100% reviewed” có thể là điều kiện hữu ích, nhưng chưa đủ

Nếu gate yêu cầu tỷ lệ hotspot đã được review, trạng thái REVIEWED không tự chứng minh:

- Các issue đã được sửa.
- Reviewer có đúng quyền/năng lực hay không.
- Quyết định “safe” có ghi evidence hay chỉ thao tác hàng loạt.
- Những hotspot ở mã legacy đã được đánh giá đầy đủ hay chưa.
- Những vấn đề bảo mật không tạo hotspot đã được phát hiện hay chưa.

Cần kết hợp **review governance**, vulnerability gate, risk acceptance và test bảo mật thực tế. Một team có thể đạt tỷ lệ review cao nhưng vẫn tồn tại một **confirmed SQL injection** chưa xử lý: release gate vẫn phải FAIL theo chính sách bảo mật.

## 8. Quality Profile là điểm kiểm soát độ bao phủ rules

Quality Gate không thể báo lỗi đối với một quy tắc **không được chạy**. Vì vậy thiết kế gate luôn cần đánh giá **Quality Profile** và sự tương thích với ngôn ngữ/framework.

### 8.1. Profile mặc định và profile riêng

SonarQube có những profile quy tắc được nhà cung cấp đề xuất, thường được dùng làm điểm bắt đầu; nhiều đội tạo **profile riêng kế thừa hoặc điều chỉnh** để phù hợp với Java Spring, TypeScript, Python và hệ thống nội bộ. Không nên tắt rules bảo mật chỉ để giảm số issues và làm gate xanh. Nếu một rule báo nhiều false positives, cần:

1. Thu thập **ít nhất một positive case và một negative case**.
2. Kiểm rule có phù hợp **ngôn ngữ/framework/version** đang dùng không.
3. Triage source và sink, xem code đã có guard thật chưa.
4. Nếu rule không phù hợp, ghi **owner, lý do, tác động coverage và ngày review**.
5. Duy trì kiểm tra bù (Semgrep, CodeQL, security tests) khi cần.

### 8.2. Ví dụ ma trận profile theo module

| Thành phần | Ngôn ngữ | Nhóm quy tắc quan trọng | Giới hạn cần ghi |
| --- | --- | --- | --- |
| Orders API | Java | SQL, input handling, TLS, crypto | Custom SQL wrapper có thể chưa model |
| Web UI | TypeScript | DOM render, unsafe API usage | Browser runtime context khác static |
| Auth library | Java | Token handling, randomness, crypto | Business roles/ABAC vẫn cần tests |
| Data worker | Python | Deserialization, file/path, HTTP client | Không có inbound HTTP để ZAP spider |
| Config/infra | YAML/IaC | Chỉ những engine/rule được hỗ trợ | Không coi source SAST thay thế policy scanner |

### 8.3. Đổi profile cũng là thay đổi chính sách

Một nhóm update profile làm giảm rules active từ 600 xuống 400 có thể khiến số findings giảm **không phải do sửa code**. Khi change:

- Ghi **before/after active rule IDs**.
- Chạy thử trên repository và **seeded vulnerable/fixed fixtures**.
- So **new/disappeared alerts**, confidence và false positive rate.
- Có review từ AppSec và owner framework.
- Phân biệt **rule-scope change** với **code remediation** trong dashboard.

Nếu một rule severity thay đổi, cũng cần đánh giá **quality gate threshold** vì số hoặc phân loại issue có thể khác. Đừng thay profile và gate trong cùng PR rồi cho phép người thay đổi tự phê duyệt.

## 9. Test coverage và SonarQube: ai tạo dữ liệu, ai đánh giá?

**SonarQube thường tiêu thụ báo cáo test coverage do công cụ test/coverage tương ứng tạo**, chứ không tự chạy toàn bộ unit tests của dự án rồi suy ra dòng nào được test. Với Java, một phương án phổ biến là **JaCoCo** xuất XML và scanner nhập tệp đó. Với JavaScript/TypeScript hoặc ngôn ngữ khác, report format/property sẽ khác.

### 9.1. Chuỗi dữ liệu coverage trong Java

~~~mermaid
flowchart LR
    A["Java source + unit tests"] --> B["Maven/Gradle test"]
    B --> C["JaCoCo coverage XML"]
    A --> D["Sonar scanner"]
    C --> D
    D --> E["SonarQube measures new-code coverage"]
    E --> F["Quality gate condition"]
~~~

Quá trình scanner thành công không chứng minh **test step đã chạy**. Nếu không có report, scanner có thể báo coverage thiếu hoặc metric không như kỳ vọng. Đánh giá gate cần đồng thời kiểm **test job exit code, JaCoCo XML tồn tại/parse được và source mapping**.

### 9.2. Ví dụ cấu hình tham chiếu Java

~~~properties
# Các property minh họa; dùng trong cấu hình project/scanner phù hợp.
sonar.projectKey=orders-api-lab
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

Các đường dẫn giả định dự án **Maven Java** với build output tương ứng. Thực tế đường dẫn có thể khác do **multi-module, Gradle, aggregator reports hoặc build container**. Hãy xác minh bản SonarQube/scanner đang dùng, không copy đường dẫn này vào mọi repository. Một file XML trống, cũ hoặc không map tới source commit **không thể là bằng chứng coverage**.

### 9.3. Kiểm tra coverage mới với mẫu số

~~~text
Eligible lines in New Code:     120
Covered new lines:              96
Uncovered new lines:            24

Illustrative line coverage:      96/120 = 80%

Important question:
  New /lab/admin/audit authorization branch tested?
  Not answered by 80% line coverage alone.
~~~

SonarQube có thể kết hợp **line/condition coverage** theo định nghĩa metric và report, không phải lúc nào chỉ tính covered lines / total lines. Ví dụ trên giúp hiểu mẫu số, không phải công thức thay thế hoàn toàn cho cách metric của từng phiên bản tính.

### 9.4. Vì sao coverage không thể tự quyết định bảo mật?

Giả sử 100% dòng controller đã được test bởi một token admin, nhưng không có bài kiểm thử user thường truy cập object của tenant khác. Một **BOLA/IDOR** vẫn có thể tồn tại. Phải đặt thêm:

- **Positive control:** user A đọc object A.
- **Positive control:** user B đọc object B.
- **Negative control:** user B không đọc object A khi chính sách cấm.
- **Cross-tenant:** user C không lấy dữ liệu tenant A.
- **Role separation:** user thường không gọi được operation dành cho admin.

Tỷ lệ coverage trong quality gate cho biết **mã đã được thực thi theo report**, còn **security test assertions** mới kiểm chứng thuộc tính authorization. Hai thứ bổ trợ nhau chứ không thay nhau.

## 10. Duplicate code và new-code maintainability trong gate

Duplication có thể dẫn đến nhiều nhánh cùng lặp lại logic xác thực hoặc xử lý input. Khi một guard bị sửa ở một nơi nhưng chưa sửa ở các bản sao, rủi ro tăng. Tuy vậy tỷ lệ duplication **không phải chỉ số trực tiếp của khả năng khai thác**.

### 10.1. Ví dụ đánh đổi

~~~text
PR A:
  New code coverage: 92%
  Duplicated lines: 9%
  New vulnerabilities: none detected
  Decision: FAIL duplication nếu policy <= 3%.

PR B:
  New code coverage: 95%
  Duplicated lines: 1%
  New vulnerability: potential SQL injection
  Decision: FAIL security dù duplication tốt.
~~~

Với PR A, cần tái cấu trúc code trùng hoặc xử lý ngoại lệ theo policy; với PR B, cần xác minh/sửa SQL issue. Không gắn severity bảo mật cho duplication mà không có bằng chứng.

### 10.2. Những chỗ cần thận trọng

- Generated code, migration files, test fixtures có thể có duplication hợp lệ; exclusions phải được review.
- Một refactor đưa logic vào shared helper có thể làm **dataflow path khó nhìn hơn**; test security regression phải còn.
- Đổi nhiều dòng formatting có thể thay **new code denominator** và metrics; đừng sửa baseline để né gate.
- Một mức duplication thấp không bảo đảm **DRY implementation** đã giữ authorization ở mọi caller.

## 11. Đưa SonarQube scanner vào CI/CD đúng trình tự

Scanner phân tích source và đẩy **analysis report** tới SonarQube server; ở nhiều quy trình, server còn có **bước xử lý analysis bất đồng bộ** trước khi quality gate result được cập nhật. Vì thế **scanner process exit 0** không tự nghĩa **quality gate PASS**.

### 11.1. Pipeline chuẩn

~~~mermaid
sequenceDiagram
    autonumber
    participant CI as CI Runner
    participant BUILD as Build + Tests
    participant SCAN as Sonar Scanner
    participant SERVER as SonarQube Server
    participant GATE as Trusted Gate Evaluator
    CI->>BUILD: Checkout exact commit, compile and test
    BUILD-->>CI: Build status + coverage XML
    CI->>SCAN: Run analysis with correct project/branch settings
    SCAN->>SERVER: Submit analysis report
    SERVER-->>SCAN: Submission/processing reference
    SERVER->>SERVER: Process analysis and evaluate gate
    SCAN-->>CI: Scanner completion/quality gate wait result
    CI->>GATE: Analysis ID + gate status + health evidence
    GATE-->>CI: PASS / FAIL / UNKNOWN
~~~

### 11.2. Ví dụ lệnh scanner dành cho lab

~~~bash
# Chạy sau bước compile/test và tạo báo cáo coverage.
# SONAR_HOST_URL và SONAR_TOKEN phải đến từ secret/env của CI.
sonar-scanner \
  -Dsonar.projectKey=orders-api-lab \
  -Dsonar.sources=src/main/java \
  -Dsonar.tests=src/test/java \
  -Dsonar.java.binaries=target/classes \
  -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml \
  -Dsonar.qualitygate.wait=true
~~~

Trong thực tế có thể dùng **SonarScanner for Maven/Gradle/dotnet** hoặc scanner CLI phù hợp project. Ví dụ trên **chưa chạy độc lập** vì thiếu server, token, source, build và secret config; flags và cơ chế đặt URL/token cần được kiểm theo **phiên bản scanner đang dùng**. Không ghi token vào command history, log hoặc repo. Một số integrations cung cấp quality gate check riêng qua **status API/webhook** thay vì chờ ngay trong scanner process.

### 11.3. Ba điều kiện phải kiểm trước khi công nhận PASS

~~~text
1. Scanner health:
   Job kết thúc hợp lệ, report được gửi cho đúng project/commit.

2. Server processing:
   Server xử lý xong analysis tương ứng, có quality gate status.

3. CI policy:
   Gate status đạt và các security jobs bắt buộc khác cũng đạt.
~~~

Nếu scanner đã gửi report nhưng server chưa xử lý xong, trạng thái đúng là **PENDING/UNKNOWN**, không phải PASS. Nếu server trả ERROR quality gate, **phải chặn theo policy**, không chỉ log warning rồi tiếp tục.

### 11.4. Branch/PR metadata không nên tự phát minh

Trong PR integration, việc xác định **projectKey, PR key, source branch và target branch** thường do CI/plugin đưa vào, với khả năng khác nhau theo edition/plan. Nếu tự cấu hình, phải dùng các thông số được **bản SonarQube đang chạy** hỗ trợ. Một PR bị phân tích nhầm vào main branch có thể ảnh hưởng baseline hoặc cho kết luận sai. Không suy rằng scanner tự nhận mọi PR khi chạy ngoài tích hợp chính thức.

## 12. Xử lý kết quả gate bất đồng bộ và không nhầm build success

### 12.1. Sự khác nhau giữa ba mã trạng thái

| Bước | Thành công có nghĩa | Không có nghĩa |
| --- | --- | --- |
| Build/test exit 0 | Compile và test command hoàn tất | Quality gate PASS |
| Scanner exit 0 | Scanner thao tác đúng theo contract | Server quality gate nhất định đã xong |
| SonarQube quality gate OK | Điều kiện gate đã cấu hình đạt trên analysis tương ứng | Toàn bộ bảo mật runtime và supply chain đã được kiểm |

Khi dùng cơ chế **quality gate wait** được bản scanner hỗ trợ, CI có thể nhận kết quả FAIL qua exit status hoặc quality gate step. Dù cách nào, phải kiểm log **analysis ID/commit, server task status, gate result** và sự hiện diện của metrics.

### 12.2. Một kịch bản fail-open cần tránh

~~~text
Build: SUCCESS
Scanner: SUCCESS (report submitted)
SonarQube background task: PENDING
CI default: allowed to merge
Next morning server result: ERROR (new security issue)
~~~

Sai lầm là **cấp merge trước khi server đánh giá gate**. Cần dùng cơ chế chờ hoặc webhook/status check đáng tin, gắn với **cùng commit/revision**, và đặt timeout thành **UNKNOWN/BLOCKED** chứ không PASS.

### 12.3. Ví dụ logic kiểm tra ngoài scanner

~~~text
if scannerFailed or reportInvalid:
    decision = SCAN_FAILURE
else if serverAnalysisTaskNotCompleted:
    decision = WAIT_OR_UNKNOWN
else if resultNotForRequestedCommit:
    decision = PROVENANCE_MISMATCH
else if gateStatusIsError:
    decision = QUALITY_GATE_FAIL
else if gateStatusIsOk:
    decision = CHECK_OTHER_REQUIRED_SECURITY_GATES
else:
    decision = UNKNOWN_OR_UNSUPPORTED_STATUS
~~~

Đây là **pseudocode**, không phải script API thực thi. Với một phiên bản cụ thể cần xác định trạng thái nào được API trả về, cách kiểm chữ ký/webhook và cách map results trong CI. Đừng hardcode tất cả trạng thái không nhận biết thành OK.

## 13. Thực hành Java Spring: lỗi SQL trong mã mới

Một minh họa tốt cho gate bảo mật là **thêm endpoint tìm kiếm** và cố ý đưa input vào raw SQL. Chỉ dùng mã lỗi này trong **repository huấn luyện, database tổng hợp và môi trường được phép**; không triển khai lên production hoặc dịch vụ public.

### 13.1. Bản lỗi minh họa

~~~java
// VULNERABLE TRAINING EXAMPLE: không dùng trong sản phẩm.
@GetMapping("/lab/documents")
List<DocumentRow> findDocs(@RequestParam String category) {
    String sql = "SELECT id, title FROM lab_documents WHERE category = '"
            + category + "'";
    return jdbcTemplate.query(sql, documentRowMapper);
}
~~~

Trong ví dụ, **category** đến từ HTTP query parameter và được ghép thành **cú pháp SQL**. Một rule có khả năng theo dõi source→SQL sink có thể báo vấn đề; tuy nhiên **việc SonarQube cụ thể có báo hay không** còn phụ thuộc analyzer, Quality Profile, khả năng taint, bản quyền/tính năng, ngôn ngữ và version. Không hứa một ruleset bất kỳ sẽ tự bắt được mọi variation.

### 13.2. Bản sửa dùng parameter binding

~~~java
@GetMapping("/lab/documents")
List<DocumentRow> findDocs(@RequestParam String category) {
    String sql = "SELECT id, title FROM lab_documents WHERE category = ?";
    return jdbcTemplate.query(sql, documentRowMapper, category);
}
~~~

Đây là **mã minh họa cách bind SQL value**; để chạy trong project thật cần các imports, class/interface, wiring, exception handling và dependency tương ứng. **Dynamic table/column names hoặc ORDER BY direction** không thể thay bằng value placeholder trong mọi driver; các trường hợp ấy cần **allowlist/mapping structural identifiers**.

### 13.3. Kiểm tra gate bằng cặp vulnerable/fixed

| Thử nghiệm | Kết quả mong đợi |
| --- | --- |
| PR thêm raw SQL mới | SAST rule thích hợp báo finding nếu engine/rule đủ khả năng |
| PR đổi raw SQL sang parameter binding | Finding tương ứng không còn trên path đã sửa |
| Unit test với category hợp lệ | Endpoint vẫn hoạt động đúng |
| Integration test với DB synthetic | Không cần payload phá hoại, xác minh input là giá trị dữ liệu |
| Sonar scanner trên đúng commit | Coverage, rule IDs và gate status có thể truy nguyên |
| Query/Quality Profile thiếu rule | Ghi khoảng trống detection, không tự gọi an toàn |

**Không chỉ đo SonarQube có tạo issue hay không**. Tạo một **ground-truth fixture** có reviewer, rồi kiểm cả **true positive, false positive, đường dữ liệu và tác động của quality profile**. Nếu SonarQube không phát hiện do hạn chế phân tích, có thể bổ sung Semgrep/CodeQL phù hợp và security integration tests.

### 13.4. Đừng dùng test coverage để “che” SQLi

Giả sử PR đạt 97% coverage trên mã mới nhưng vẫn ghép category vào SQL. Coverage cao chỉ chứng minh test chạy nhiều đoạn mã; không chứng minh test đã kiểm **tính chất input không được đi vào SQL syntax**. Nếu SAST phát hiện vấn đề bảo mật theo policy, gate phải chặn dù coverage tốt.

## 14. Mô hình Security Hotspot review trong pull request

Một **Security Hotspot** yêu cầu người có năng lực đánh giá cách sử dụng API/thiết lập bảo mật trong ngữ cảnh. Ví dụ một cấu hình tạo cookie, lựa chọn thuật toán mã hóa hoặc thao tác với dữ liệu nhạy cảm có thể được gắn hotspot theo ruleset. Với mỗi hotspot:

1. Ghi **rule ID, file/line, commit và đoạn code liên quan**.
2. Hiểu **ý định của code**: cookie login, internal-only token, test fixture hay production?
3. Đọc **documentation và yêu cầu của tổ chức**, không chỉ message cảnh báo.
4. Kiểm **threat model**: dữ liệu/credential nào đi qua trust boundary?
5. Tìm bằng chứng **config/runtime** nếu cần: TLS termination, cookie flags, deployment environment.
6. Đặt quyết định **safe/fix/further investigation** theo workflow của bản đang dùng.
7. Lưu **reviewer, reasoning, evidence và điều kiện mở lại**.
8. Nếu cần sửa, kiểm tra bản sửa trong **new analysis và regression tests**.

### 14.1. Ví dụ hồ sơ hotspot

~~~yaml
# Record nội bộ minh họa, không phải schema API của SonarQube.
hotspot_review:
  project: orders-api-lab
  analysis_commit: abc123-lab
  rule_id: recorded-from-sonarqube
  location: src/main/java/lab/SessionController.java
  area: session_cookie_configuration
  reviewer: appsec-lab
  assessment:
    tls_termination: validated-on-staging
    cookie_flags: inspected_against_policy
    sensitivity: synthetic-session-lab
  decision: needs_fix_or_safe_with_evidence
  evidence_reference: restricted-review-record
  review_due: set-by-policy
~~~

Không sử dụng giá trị **needs_fix_or_safe_with_evidence** làm trạng thái hợp lệ của SonarQube; đây là record diễn giải cho bài. Trong hệ thống thật phải dùng **các trạng thái chính thức được bản SonarQube hỗ trợ**, bảo đảm reviewer hiểu hậu quả khi đánh dấu hotspot “safe”.

### 14.2. Hotspot được review nhưng chưa khắc phục

Một hotspot được review và xác định **cần sửa** vẫn có thể tạo rủi ro nếu chưa khắc phục. Điều kiện “tỷ lệ reviewed = 100%” **không được hiểu là “mọi hotspot đã fix”**. Ngoài metric review, cần kiểm:

- Có finding được chuyển sang security issue/ticket hay không.
- Rủi ro được chấp nhận có **người phê duyệt và thời hạn** hay chưa.
- Có **test xác nhận bản sửa** không.
- Có **security blocker vượt ngưỡng** theo release policy không.

### 14.3. Review hotspot hàng loạt là anti-pattern

Nếu mọi hotspot mới đều bị đánh dấu “Safe” trong vài giây và không có evidence, tỷ lệ reviewed cao chỉ chứng minh thao tác workflow. Nên có **review permissions, audit trail, spot checks** và quy tắc yêu cầu bằng chứng với các loại hotspot nhạy cảm.

## 15. Quy trình xử lý Vulnerability và False Positive

Với issue được SonarQube phân loại là vulnerability, một quy trình triage thực chất gồm:

~~~mermaid
flowchart TD
    A["SonarQube security issue"] --> B["Đối chiếu rule và code/path"]
    B --> C{"Giả thuyết có đúng ngữ cảnh?"}
    C -->|Đúng| D["Xác minh scope và impact; tạo fix/test"]
    C -->|Sai có bằng chứng| E["False positive disposition được review"]
    C -->|Chưa đủ| F["Needs verification có owner"]
    D --> G["Phân tích lại + regression"]
    E --> H["Ghi rule/file/bằng chứng, mở lại nếu đổi code"]
    F --> B
    G --> I{"Đúng build và risk đã xử lý?"}
    I -->|Có| J["Verified outcome"]
    I -->|Không| D
~~~

### 15.1. Severity, confidence và verification là ba câu hỏi

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Severity/Impact** | Nếu issue đúng, ảnh hưởng thế nào với asset này? | Cross-tenant data exposure có thể rất nghiêm trọng |
| **Confidence/Precision** | Rule có bằng chứng tốt đến đâu? | Có trace nguồn→sink nhưng thiếu wrapper model |
| **Verification status** | Reviewer đã xác minh điều gì? | Needs review / Confirmed / False positive |

Một issue severity cao **không mặc nhiên confirmed**, còn một issue bị dán severity thấp **không mặc nhiên vô hại** khi ảnh hưởng dữ liệu nhạy cảm. Nếu issue cần review trước merge, có thể sử dụng **external triage hold** song song với các điều kiện SonarQube hỗ trợ.

### 15.2. False positive phải có bằng chứng cụ thể

Giả sử rule báo SQL injection vì thấy một helper xây query string, nhưng implementation thực tế **tách cấu trúc SQL cố định và bind tất cả value đúng cách**. Trước khi đánh dấu false positive:

- Truy source tới sink và đọc implementation helper.
- Xác minh binding thay vì tin tên hàm **safeQuery**.
- Kiểm có cách gọi khác của helper nhận **dynamic identifiers** không.
- Ghi **source location, rule ID, reasoning và reviewer**.
- Chỉ suppress đúng occurrence/rule khi cần và có **điều kiện mở lại**.

Không tắt cả nhóm rules SQLi chỉ vì một false positive. Việc làm đó có thể xóa khả năng phát hiện lỗi thật trong PR tiếp theo.

### 15.3. Accepted risk không phải False Positive

- **False positive:** giả thuyết của rule được chứng minh không đúng tại vị trí này.
- **Accepted risk:** vấn đề có thật hoặc có rủi ro được nhận thức, nhưng owner có thẩm quyền chấp nhận **trong điều kiện và thời hạn xác định**.
- **Fixed:** mã/cấu hình đã được sửa và xác minh qua analysis/test trên phiên bản phù hợp.
- **Not reproduced:** chưa đủ để xác nhận/loại bỏ; có thể do môi trường hoặc fixture khác.

Cần giữ các trạng thái riêng trong issue tracker và gate tổng hợp. Nếu một risk acceptance hết hạn, nó không còn là căn cứ để release PASS.

## 16. Xử lý Legacy Debt mà không tha thứ lỗi mới

Chiến lược *Clean as You Code* không nên trở thành cơ chế loại bỏ mọi trách nhiệm với mã cũ. Một chương trình thực tế có thể phân thành:

| Tập vấn đề | Chiến lược | Ví dụ |
| --- | --- | --- |
| **New security issues** | Chặn/triage ngay theo policy | PR thêm raw SQL |
| **New maintainability issues** | Quality gate trên mã mới | PR copy lớn logic controller |
| **Existing confirmed critical vulnerabilities** | Risk-based release blocker hoặc deadline khẩn | Lỗ hổng authz ở API đang dùng |
| **Existing medium/low debt** | Backlog có owner/SLA và kế hoạch giảm dần | Duplication ở module legacy |
| **Existing security hotspots** | Review theo mức rủi ro, có thứ tự ưu tiên | Mật mã, session hoặc TLS settings |
| **Unknown/unsupported coverage** | Thêm scanner/test bổ trợ | Custom framework wrapper chưa model |

### 16.1. Không “reset baseline” để chữa lỗi

Một PR thất bại vì có new vulnerability. Nếu team đổi **new-code baseline** thành commit hiện tại, issue có thể không còn được tính là new code. **Code chưa được sửa.** Đó là thay đổi measurement, không phải remediation.

Một policy tốt nên hạn chế **quyền đổi new-code definition, Quality Profile và Quality Gate**, yêu cầu reviewer độc lập, và lưu diff cấu hình để audit.

### 16.2. Các lỗi cũ bị ảnh hưởng bởi mã mới

Giả sử issue cũ nằm trong helper **UnsafeSqlBuilder**, PR mới không sửa helper nhưng thêm controller gọi helper ấy. SonarQube có thể ghi issue ở **dòng cũ**, không nhất thiết ở đoạn thay đổi. Team vẫn phải cân nhắc **new exposure/reachability** theo threat model; có thể cần **change impact analysis** và security review ngoài strict new-code issue count.

Không dùng định nghĩa new-code như lý do bỏ kiểm **affected paths**. Nếu một thay đổi mở rộng phạm vi tác động của code cũ, đó có thể là **rủi ro mới ở mức sản phẩm** dù SAST chỉ hiện issue lịch sử.

## 17. Ngăn quality gate xanh giả khi phép phân tích chưa đủ

Một quality gate chỉ đánh giá các **measures mà SonarQube đã nhận và tính** theo cấu hình. Điều này tạo khoảng trống nếu scanner bỏ qua source file, test report không được nhập, nhánh bị nhận diện sai hoặc một security rule bắt buộc không được chạy. Các vấn đề ấy cần **scan-health/coverage checks** bên ngoài kết quả conditions thông thường.

### 17.1. Bảng các trường hợp sai lệch

| Quan sát | Nguyên nhân khả dĩ | Trạng thái đúng |
| --- | --- | --- |
| SonarQube 0 new vulnerabilities | Quality Profile thiếu rule về custom SQL helper | **DETECTION_COVERAGE_GAP**, không chứng minh an toàn |
| Coverage trống nhưng gate không có điều kiện hiệu lực | Missing JaCoCo report hoặc không có eligible new lines | **MEASURE_UNKNOWN**, kiểm nguyên nhân |
| Scanner chỉ phân tích một module | sonar.sources/build scope cấu hình sai | **PARTIAL_SOURCE_COVERAGE** |
| Scanner exit 0, server task chưa xong | Bước xử lý bất đồng bộ | **PENDING**, không cấp merge |
| Gate OK ở commit cũ | Kết quả lấy từ analysis trước | **PROVENANCE_MISMATCH** |
| Security Hotspots 100% reviewed | Tất cả được bấm Safe nhưng thiếu bằng chứng | **REVIEW_QUALITY_GAP** |
| Mã mới rỗng vì baseline bị đổi | New-code definition không đúng | **INVALID_BASELINE** |
| Project report thành công nhưng PR analysis không được hỗ trợ | Edition/tích hợp thiếu khả năng cần thiết | **UNSUPPORTED_WORKFLOW**, chọn phương án bù |

**Không đồng nhất UNKNOWN với 0 và NOT_RUN với PASS.** Nếu required check không có dữ liệu, cổng tổng hợp phải chặn hoặc HOLD theo chính sách, trừ khi **NOT_APPLICABLE được xác nhận rõ**.

### 17.2. Kiểm tra file/đường dẫn được phân tích

Trong một monorepo, danh sách phải có:

~~~text
Expected:
  orders-api/src/main/java
  shared-auth/src/main/java
  admin-api/src/main/java

Actually included:
  orders-api/src/main/java
  shared-auth/src/main/java

Missing:
  admin-api/src/main/java

Conclusion:
  SonarQube analysis is PARTIAL.
  Do not grant full-project security gate PASS.
~~~

Nên so **source inventory độc lập** với các phân tích/exclusions được scanner ghi; không chỉ nhìn số dòng phân tích tăng hay giảm. Có thể có những directory chưa được ngôn ngữ của SonarQube hỗ trợ; khi ấy ghi giới hạn và bổ sung công cụ phù hợp thay vì giả vờ full coverage.

### 17.3. Ba kiểu “không có dữ liệu” khác nhau

| Trường hợp | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **N/A hợp lệ** | PR chỉ sửa tài liệu, không có source code cần đo theo policy | Ghi lý do và xác minh scope |
| **Report missing** | Job test bị skip, JaCoCo XML không được tạo | SCAN/MEASURE_FAILURE |
| **Parser/mapping failure** | JaCoCo XML có nhưng source paths không khớp | FIX_INTEGRATION, chạy lại |

Gate không nên dùng một giá trị giả **100% coverage** cho mọi N/A; cũng không nên đòi 80% trên PR không có mã mới theo cách gây bế tắc. Tổ chức phải xác định cách kiểm **eligible new code** và áp cơ chế của phiên bản SonarQube.

### 17.4. Theo dõi thay đổi trong Quality Profile

Một run có thể phân tích đủ file nhưng thiếu rule quan trọng. **Profile coverage** cần ghi danh sách active rule IDs theo ngôn ngữ hoặc nhóm control được duyệt:

~~~text
Required security controls:
  Java SQL injection analysis
  Unsafe redirect detection
  Insecure TLS/crypto checks

Active rule/profile selection:
  SQL analysis: missing for internal SQL wrapper
  Redirect rule: enabled
  TLS rule: enabled

Decision:
  Missing required control requires compensating check or approval.
~~~

Không thể buộc SonarQube native quality gate tự đo mọi capability gap. Đặt việc này thành **chính sách ngoài scanner**, có owner và evidence, giống yêu cầu kiểm Query Pack trong CodeQL.

## 18. Quản lý phạm vi PR, branch và merge checks

Chất lượng của gate phụ thuộc **nó đang kiểm đúng thay đổi nào**. Một CI chạy trên feature branch nhưng đưa kết quả về default branch có thể khiến dashboard không phản ánh PR, hoặc làm biến mất cách tính new code phù hợp.

### 18.1. Các định danh phải nhất quán

| Dữ liệu | Nguồn | Vì sao quan trọng? |
| --- | --- | --- |
| **Repository/project key** | Project config được owner quản lý | Không gửi report sang project khác |
| **Source commit SHA** | CI checkout | Gắn findings với revision thực |
| **PR identifier** | CI PR event | Phân biệt review này với branch khác |
| **Source/target branch** | CI metadata | Xác định baseline new code |
| **Build/test artifact** | CI build job | Mapping Java binaries và coverage đúng |
| **SonarQube analysis identifier** | Scanner/server response | Ghép gate result đúng analysis |
| **Quality Profile/Gate versions** | Chính sách SonarQube được quản trị | Reproduce quyết định |

### 18.2. Branch analysis không luôn giống PR analysis

- Một **long-lived branch** có thể dùng new-code baseline theo cấu hình của nhánh/project.
- Một **PR analysis** được thiết kế để xem thay đổi so với nhánh đích khi sản phẩm/edition hỗ trợ.
- Trên các phiên bản/gói tính năng không có PR decoration/branch analysis, phải **thừa nhận giới hạn** và chọn workflow khác được hỗ trợ.
- Không tự khẳng định phân tích một **snapshot ở main** tương đương phân tích PR trước merge.

### 18.3. Merge protection và trusted CI

Một mô hình an toàn:

~~~text
Merge requirements:
  Build/tests succeeded
  SonarQube analysis completed for exact PR revision
  Quality gate passed
  Required external SAST/DAST/security tests passed
  No unapproved security exception
~~~

Nếu PR từ fork chứa code chưa tin cậy, đừng cấp secrets/admin SonarQube token hoặc registry credentials có quyền cao cho job có thể thực thi code do contributor sửa. Dùng cơ chế **least-privilege token, protected trusted checks và tách nhánh/release permissions** theo CI platform.

### 18.4. Mốc thời gian của kết quả

Một lần phân tích cũ có thể PASS ở commit **A**, sau đó PR force-push commit **B** chứa issue mới. Merge gate phải yêu cầu result **của B**, không dùng badge màu xanh trên A. Điều này đặc biệt quan trọng khi server xử lý bất đồng bộ hoặc quality gate callback đến trễ.

## 19. Thiết kế chính sách dưới dạng hợp đồng có thể kiểm toán

Mặc dù các **Quality Gate conditions** được quản lý bên trong SonarQube, tổ chức còn cần một tài liệu **giải thích giá trị, ngưỡng, người phê duyệt và cách xử lý dữ liệu thiếu**. Những mục ngoài khả năng SonarQube nên thực thi bằng một **trusted evaluator** riêng.

### 19.1. Ví dụ policy minh họa

~~~yaml
# PSEUDOCODE quản trị nội bộ. KHÔNG phải API/schema SonarQube thực thi.
policy:
  id: spring-api-new-code-gate
  revision: approved-lab-v3
  target:
    project: orders-api-lab
    branches: PR-and-release-according-to-supported-edition
    require_exact_commit: true
  quality_profile:
    java_profile: reviewed-security-profile
    require_approved_security_rule_inventory: true
  new_code:
    definition: reviewed-reference-or-pr-target
    require_valid_scm_baseline: true
  sonar_conditions:
    security: no_unaccepted_new_vulnerabilities
    reliability: meet_approved_rating
    maintainability: meet_approved_rating
    new_code_coverage_percent_minimum: 80
    new_code_duplication_percent_maximum: 3
    security_hotspot_review: all_new_hotspots_reviewed_when_supported
  scan_health:
    required_modules: [orders-api, shared-auth, admin-api]
    require_test_report_if_eligible: true
    require_completed_server_analysis: true
    require_valid_sonar_gate_response: true
    reject_unknown_or_stale_analysis: true
  additional_security:
    require_role_object_regression_tests: true
    require_approved_other_sast_checks: true
    require_targeted_staging_dast_when_in_scope: true
  exceptions:
    owner_approval_required: true
    expiration_required: true
    audit_log_required: true
~~~

Đây **không phải file để import trực tiếp vào SonarQube**. Nó giúp team thống nhất chính sách trước khi hiện thực hóa qua UI/API SonarQube và các bước CI phù hợp. Những ngưỡng 80%/3% và tên điều kiện mang tính minh họa; cần map sang **metrics có thật trên phiên bản**.

### 19.2. Tách gate thật sự chạy được và chính sách bên ngoài

| Trách nhiệm | SonarQube Quality Gate | CI/trusted evaluator ngoài SonarQube |
| --- | --- | --- |
| Security/reliability/new-code measures | Có thể dùng metric/condition được hỗ trợ | Xác minh đúng analysis và policy |
| Coverage/duplication | Dùng các measures được hỗ trợ | Kiểm test report, modules, denominator |
| Hotspot review metric | Khi bản hỗ trợ điều kiện tương ứng | Review audit, owner/evidence |
| CodeQL/Semgrep findings khác | Không tự nằm trong Sonar native metrics | Cổng tổng hợp riêng |
| ZAP authenticated API coverage | Không phải metric mặc định tương đương | Kiểm DAST harness và scope |
| Risk acceptance có hạn | Issue workflow có thể lưu trạng thái | Kiểm owner, expiry và release controls |
| Security scan health | Scanner/server diagnostics | Fail-safe đối với missing/stale report |

Nếu chỉ có **SonarQube quality gate OK**, báo cáo phát hành nên diễn đạt “SonarQube conditions đã đạt cho analysis này”, không “mọi phép kiểm thử bảo mật đã đạt” nếu các yêu cầu ngoài Sonar chưa chạy.

## 20. Ngoại lệ, waiver và quyền quản trị gate

Không phải mọi issue đều có thể khắc phục trong cùng PR; một số trường hợp có **false positive có bằng chứng**, một số có risk acceptance đã phê duyệt. Ngoại lệ phải được quản trị chặt để gate không biến thành thủ tục hình thức.

### 20.1. Ma trận quyết định

| Tình huống | Loại xử lý | Kết quả phù hợp |
| --- | --- | --- |
| SQLi confirmed trên new code | Sửa trước merge hoặc xử lý risk theo thẩm quyền | FAIL/HOLD theo policy |
| Issue được xác minh không áp dụng | FP disposition kèm evidence | Không chặn nhầm occurrence |
| Hotspot cần review | Giao reviewer | REVIEW_PENDING, không tự Safe |
| Hotspot được review thấy cần sửa | Tạo remediation item | Không coi reviewed là fixed |
| Bug/maintainability nhỏ có deadline | Exception có hạn nếu policy cho phép | Ghi owner, scope và expiry |
| Scanner không chạy hoặc thiếu module | Không phải FP hay waiver finding | SCAN_FAILURE/PARTIAL_COVERAGE |
| Legacy critical vulnerability chưa xử lý | Risk escalation | Release blocker hoặc approval cấp phù hợp |

### 20.2. Mẫu hồ sơ ngoại lệ

~~~yaml
# Record nội bộ minh họa; không phải SonarQube issue API request.
exception:
  id: LAB-SONAR-024
  project: orders-api-lab
  issue_or_rule_id: recorded-reference
  analysis_commit: abc123-lab
  kind: risk_acceptance
  reason: documented-and-validated
  owner: application-security-owner
  approver: authorized-risk-owner
  scope: explicit-file-or-endpoint-and-release
  compensating_controls:
    - reviewed-staging-control
    - targeted-regression-test
  expires: managed-by-policy
  review_on_change: source-or-exposure-change
~~~

**Exception không chứng minh issue đã được fix.** Báo cáo cần giữ cả finding gốc, lý do acceptance, asset liên quan và ngày hết hạn; khi thay đổi flow/endpoint, có thể phải review lại. Không cho PR author tự đặt exception với quyền đủ sửa policy rồi tự merge.

### 20.3. Những thay đổi phải có reviewer độc lập

- Đổi **Quality Gate conditions** hoặc ngưỡng.
- Đổi **Quality Profile/rule activation/severity**.
- Đổi **New Code Definition** hoặc branch baseline.
- Thêm các **source exclusions** và **coverage exclusions**.
- Tắt kiểm tra coverage/hotspot do thường xuyên FAIL.
- Cho phép **skip scanner** hoặc xử lý lỗi bằng continue-on-error.

Mỗi thay đổi nên ghi **before/after, lý do, affected projects, người phê duyệt, test evidence và ngày hiệu lực**. Phân quyền quản trị được xem như một biện pháp bảo vệ chính pipeline.

## 21. Những loại exclusions và ngụy trang coverage

Một số file có thể cần được loại khỏi phân tích hoặc coverage: generated sources, test fixtures, vendor code hoặc migration không mang logic nghiệp vụ. Tuy nhiên **source exclusion** và **coverage exclusion** có hậu quả khác nhau.

### 21.1. Exclude khỏi source analysis

Nếu một file bị loại khỏi phạm vi scanner **source analysis**, các rules và issues liên quan **có thể không được tính/quan sát**. Không nên exclude nguyên thư mục **admin-api** chỉ để bỏ một false positive. Đây là **security detection coverage change** phải review.

### 21.2. Exclude khỏi coverage measure

Một file vẫn được phân tích issues nhưng **không đóng góp vào mẫu số coverage** theo cấu hình tương ứng. Điều này có thể hợp lý cho generated code nhưng cũng có thể bị lạm dụng để tăng coverage từ 55% lên 95% mà không tăng test nào. Cần:

- Danh sách file/path cụ thể, ưu tiên hẹp.
- Lý do và owner được duyệt.
- So sánh **mẫu số trước/sau exclusion**.
- Kiểm tệp không chứa **security-sensitive business logic**.
- Review lại khi generator hoặc packaging thay đổi.

### 21.3. Nguồn test và production code

Đừng cấu hình khiến **src/test** được tính là production source để làm tăng số dòng/lệch issues, hoặc khiến production code biến thành test source nhằm né gate. Với Java, **sonar.sources, sonar.tests và sonar.java.binaries** phải khớp cấu trúc build; với monorepo, cách cấu hình có thể khác nếu dùng Maven/Gradle scanner.

### 21.4. Baseline chính sách và điều kiện tối thiểu

~~~text
Change request:
  Exclude generated DTO source from coverage.

Checks:
  Confirm generated from schema and no business logic.
  Confirm still analyzed for relevant issues if required.
  Diff eligible line count and coverage threshold.
  Record owner/approval and rationale.
  Do not modify unrelated modules.
~~~

Nếu một exclusion làm **mất khả năng phát hiện lỗ hổng** đã được policy yêu cầu, phải có **bù trừ bằng rule/test khác** hoặc xử lý rủi ro theo thẩm quyền.

## 22. Kết hợp SonarQube với Semgrep, CodeQL và ZAP

SonarQube thuận tiện để duy trì **chất lượng mã mới, security rules, hotspot review và feedback PR**, nhưng các lớp bảo mật khác thường cần công cụ bổ trợ.

| Loại vấn đề | SonarQube | Semgrep | CodeQL | ZAP/API tests |
| --- | --- | --- | --- | --- |
| Source anti-pattern | Có thể phát hiện theo profile/engine | Quy tắc pattern/taint theo cấu hình | Query/semantic path theo gói | Không đọc source |
| Source→sink SQL injection | Phụ thuộc analyzer/rule/model | Phụ thuộc rule/engine | Có thể phân tích dataflow | Runtime evidence khi endpoint reachable |
| SSL/TLS client config | Source rules tùy hỗ trợ | Source rules | Query tương ứng | Runtime TLS verification cần công cụ đúng |
| Security Hotspot | Workflow review của SonarQube | Không cùng taxonomy mặc định | Không cùng taxonomy mặc định | Không là một code-review workflow |
| BOLA/IDOR | Có thể hỗ trợ review code, không biết hết business policy | Có thể kiểm mẫu guard | Có thể hỗ trợ query models | Cần actor-object positive/negative tests |
| Cookie/CSP/security headers | Một số config/source rules | Config/source rules | Một số queries | DAST quan sát runtime headers |
| New code maintainability/coverage | Điểm mạnh của gate | Không thay test coverage | Không thay test coverage | Không đo code coverage trực tiếp |

### 22.1. Tương quan findings nhưng không mất bằng chứng

~~~text
Canonical issue: SEC-ORDERS-17

SonarQube:
  Issue near raw SQL builder on new code.
Semgrep:
  Pattern match in the same repository.
CodeQL:
  Taint path from controller to SQL sink.
ZAP:
  Lab observation on approved search endpoint.

Reviewer:
  One root cause, multiple evidence sources.
  Keep source paths, affected assets and test conditions.
~~~

Không tự gọi bốn alerts thành bốn vulnerabilities, cũng không gộp tất cả khi thực tế có **hai source paths hoặc hai services bị ảnh hưởng khác nhau**. Ghi **commit/image, role, endpoint, query/rule ID, verification** rồi mới quyết định issue canonical.

### 22.2. Đừng lấy sự đồng thuận công cụ làm sự thật

Hai SAST engines có thể dùng mẫu quy tắc tương tự và cùng báo false positive. Một ZAP result có thể chỉ là HTTP 500 do môi trường, không phải bằng chứng injection. Dùng **ground truth, reviewer độc lập và lab test đối chứng** để quyết định.

### 22.3. DAST gate có điều kiện riêng

Đối với application staging:

- DAST target phải **được cấp quyền và đúng image/commit**.
- Test identity phải **login thật và được xác minh bằng business response**, không chỉ có token được cấu hình.
- Operations/role/tenant critical phải có **coverage và positive/negative assertions**.
- Active scan phải giới hạn **side effects, request budgets và cleanup**.

Một SonarQube gate PASS không thể bù cho ZAP **AUTH_SETUP_FAIL** hoặc thiếu test authorization trên API mới.

## 23. Khác biệt phiên bản, edition và chế độ triển khai

Thiết kế gate phải bắt đầu bằng việc xác định **SonarQube đang chạy ở đâu, bản nào và gói tính năng nào được phép dùng**. Không nên dùng tài liệu hoặc video của một bản khác để khẳng định UI hiện tại có một trường metric hay chế độ PR giống hệt.

### 23.1. Những câu hỏi cần được ghi

~~~text
Product: SonarQube Server hoặc SonarQube Cloud
Product version / edition: ghi từ hệ thống được phép
Scanner/integration: CLI, Maven, Gradle, .NET, GitHub/GitLab...
Supported analysis types: branch, PR, main (xác minh)
Quality model/experience: xác định theo phiên bản
Effective Quality Profile: theo ngôn ngữ
Effective Quality Gate: tên và các conditions
SCM/new code definition: giá trị được ghi trong run
Permissions: project admin, quality profile admin, security reviewer
~~~

### 23.2. Tại sao version/edition ảnh hưởng thiết kế?

| Khả năng | Điểm cần xác minh |
| --- | --- |
| **Pull request analysis/decoration** | Edition/plan và tích hợp ALM có hỗ trợ không? |
| **Branch analysis** | Phân tích nhánh dài hạn và định nghĩa new code nào dùng được? |
| **Rule/security analysis** | Analyzer/rule/model có sẵn cho ngôn ngữ/phiên bản? |
| **Quality Gate conditions** | Metric nào có thể chọn và có ngưỡng mới/overall? |
| **Security Hotspot workflow** | Các trạng thái review và quyền thay đổi ra sao? |
| **CI integration** | Scanner/Action/plugin hỗ trợ quality gate wait hay status API nào? |
| **Tài liệu/REST APIs** | Đường dẫn và đối số áp dụng với bản đang chạy? |

Nếu một project dùng phiên bản/gói không hỗ trợ PR analysis thì không được tự hứa “SonarQube sẽ comment từng PR” khi chưa xác minh. Có thể đặt **branch/main analysis theo quy trình phù hợp** hoặc dùng **công cụ hỗ trợ khác**, nhưng báo rõ sự khác biệt với quality gate trên PR.

### 23.3. Không gán nhãn cứng cho severity model

Các phiên bản SonarQube có thể sử dụng cách trình bày **issue type, severity, software qualities hoặc ratings** khác nhau. Khi so sánh báo cáo cũ/mới:

- Lưu **raw rule ID, issue status, severity và quality model**.
- Không chuyển một nhãn cũ thành nhãn mới bằng phỏng đoán.
- Kiểm quality gate conditions có còn cùng ý nghĩa không.
- Chạy thử trên **fixture có lỗi và đã sửa** trước khi rollout.
- Báo **dashboard delta do model migration** khác với code regression.

Điều cốt lõi không đổi: **một issue về bảo mật cần được triage theo risk**, còn một metric chỉ có ý nghĩa trong **mẫu số và phạm vi hỗ trợ** của phiên bản đang dùng.

## 24. Metrics theo dõi sau khi vận hành quality gate

Một gate mới có thể hữu ích trong tuần đầu nhưng tạo nhiều vấn đề vận hành: false positives, timeout, báo cáo thiếu coverage hoặc PR bị chặn do môi trường. Cần đo **kết quả và chi phí** thay vì chỉ số PR PASS.

### 24.1. Các chỉ số cần theo dõi riêng

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Gate effectiveness | Số new vulnerabilities/critical issues được giữ lại trước merge | Đánh giá mục đích giảm hồi quy |
| False positives | Issues đã được review và bác bỏ | Cần tune rule/profile hoặc reviewer guidance |
| Time to triage | Từ issue mới đến reviewer disposition | Đo độ rõ bằng chứng và năng lực xử lý |
| Fix turnaround | Từ confirmed issue đến code change + verification | Đo quy trình sửa |
| New-code coverage | Coverage và mẫu số eligible theo PR | Không gộp với security test coverage |
| Duplication | Tỷ lệ mã mới trùng lặp | Theo dõi maintainability |
| Hotspot review | Số/tỷ lệ cần review, evidence quality | Không nhầm với vulnerabilities fixed |
| Scan reliability | Scanner/network/background task failures | Đo chất lượng pipeline |
| Scope completeness | Modules/languages/rules cần có so với thực tế | Phát hiện green-but-incomplete |
| Exception aging | Waivers quá hạn, risk acceptances còn tồn tại | Ngăn ngoại lệ vĩnh viễn |

### 24.2. Dashboard không nên chỉ có một tỷ lệ PASS

~~~text
Monthly DevSecOps dashboard:
  PRs with valid SonarQube analysis: 98%
  Quality gate passed among valid analyses: 84%
  New security issues verified: 7
  Security Hotspots pending review: 3
  Legacy confirmed high-risk issues outstanding: 2
  Scanner/coverage failures: 5
  Missing or expired exceptions: 1
  DAST required role coverage: 90% in staging subset
~~~

Số liệu trên hoàn toàn **giả định để minh họa**. Điểm đáng chú ý: **84% gate PASS** không nói gì về 5 scan failures hoặc những issues legacy. Cần diễn giải cả **mẫu số và loại trừ**, tránh tạo KPI thúc đẩy team tắt rule để tăng tỷ lệ xanh.

### 24.3. Phân tích tác động thay đổi gate

Nếu hạ ngưỡng coverage từ 80% xuống 50%, tỷ lệ gate PASS có thể tăng ngay cả khi tests không đổi. Một báo cáo quản trị phải thể hiện:

~~~text
Policy revision: before/after
Reason: approved business/engineering rationale
Affected projects and number of PRs
Historical results under old vs new thresholds
Security regressions not covered by the new policy
Owner, approver, effective date, review date
~~~

Không đặt mục tiêu **“100% PR xanh”** độc lập với khả năng kiểm lỗ hổng. Mục tiêu đúng là **phản hồi đáng tin, kịp thời, có khả năng sửa và đo được điểm mù**.

## 25. Case study: PR đạt coverage cao nhưng chứa lỗ hổng bảo mật

### 25.1. Bối cảnh giả định

Dự án **orders-api-lab** trên Java Spring có:

- Main branch chứa 200 code smells và vài security hotspots legacy.
- Quality Gate được cấu hình theo New Code, có các điều kiện minh họa **coverage ≥80%**, **duplication ≤3%**, security/risk conditions theo profile.
- PR thêm endpoint tìm kiếm và đổi SQL helper.
- CI chạy unit tests, JaCoCo và SonarQube analysis.

Lượt phân tích đầu:

~~~text
PR source commit: lab-commit-A
New code coverage: 96%
New code duplicated lines: 1.1%
New reliability issues: 0
New maintainability issues: 0 (per selected conditions)
New security issue: 1 suspected SQL injection
New Security Hotspots: 1 reviewed safely with evidence
Effective Quality Profile: includes a SQL rule relevant to the sample
SonarQube quality gate: FAIL due to security condition
~~~

Các số đều là **dữ liệu tình huống**, không phải kết quả chạy SonarQube thực.

### 25.2. Vì sao PR phải bị chặn?

Quality Gate không phải điểm trung bình các yếu tố. Một SQL injection mới theo policy không được bù bằng coverage 96%. Team cần:

1. Xác minh **issue location, rule ID, flow, SQL helper implementation**.
2. Kiểm đây có thật sự là user-controlled input hay dữ liệu cố định.
3. Nếu xác nhận lỗi, dùng **parameter binding** và test regression.
4. Không thay Quality Profile hoặc new-code baseline để issue biến mất.
5. Chạy lại analysis **đúng commit mới**, chờ server gate result.
6. Chạy API tests trên synthetic DB nếu cần xác minh behavior.

### 25.3. Lượt sau khi sửa

~~~text
PR source commit: lab-commit-B
Vulnerable query construction: replaced by parameter binding
Unit/integration tests: PASS
Coverage report: imported and validated
Required modules: all analyzed
New security issue: no longer reported for that path
SonarQube analysis: complete for commit B
Quality gate: OK by configured conditions
External API authorization tests: PASS
Release decision: eligible for review/merge per policy
~~~

Chỉ khi **source fix + new analysis + regression** có bằng chứng mới được đánh dấu issue đã được sửa. Nếu issue biến mất chỉ vì profile rule bị tắt, đó **không phải kết quả remediation hợp lệ**.

### 25.4. Biến thể A — Bản sửa thêm lỗ hổng ở code legacy

Giả sử PR thay logic routing và làm một **existing admin helper** reachable từ endpoint public, nhưng code helper nằm ở file legacy. Strict new-code issue count có thể không báo đúng mức rủi ro mới. Cần **change-impact review**, test role/tenant, và có thể thêm CodeQL/Semgrep hoặc API tests tương ứng. Kết quả quality gate không loại trừ trách nhiệm xét **thay đổi exposure**.

### 25.5. Biến thể B — Gate OK do mất JaCoCo XML

Nếu test report không được tạo và một project không có condition coverage hiệu lực cho PR, SonarQube có thể không chặn như team mong đợi. **Không suy ra coverage 100% hoặc test đã đạt**. Job kiểm scan health phải xác minh **JaCoCo report tồn tại/valid và module coverage phù hợp**, sau đó HOLD nếu thiếu evidence.

### 25.6. Biến thể C — Security Hotspot được “review” hàng loạt

PR có một hotspot mới; reviewer gắn safe nhưng không đọc context. Tỷ lệ reviewed tăng lên 100%, nhưng không có lý do. Cần **quality of review checks** và reviewer ownership; không chấp nhận thao tác hàng loạt như bằng chứng an toàn. Nếu hotspot đánh dấu cần sửa, phải có issue và workflow remediation dù reviewed metric đã đạt.

## 26. Kiểm thử chính Quality Gate: đừng chỉ kiểm ứng dụng

Gate là code/chính sách điều phối phát hành, nên **bản thân gate phải được kiểm thử**. Mục tiêu không phải cố làm hỏng server SonarQube thật, mà dùng **mock analysis responses, fixture project và CI lab** để chứng minh những trạng thái thiếu dữ liệu hoặc bất thường không được chuyển thành PASS.

### 26.1. Ma trận self-tests

| ID | Input giả định trong lab | Kỳ vọng |
| --- | --- | --- |
| QG-01 | Đúng commit, scan xong, mọi condition đạt | PASS theo policy |
| QG-02 | New vulnerability vượt điều kiện bảo mật | QUALITY_GATE_FAIL |
| QG-03 | New-code coverage dưới ngưỡng và eligible code tồn tại | QUALITY_GATE_FAIL |
| QG-04 | New-code duplication cao hơn ngưỡng | QUALITY_GATE_FAIL |
| QG-05 | Hotspot chưa review khi policy bắt buộc review | HOLD/FAIL theo metric và version |
| QG-06 | Hotspot đã reviewed nhưng review record không có evidence | REVIEW_QUALITY_FAIL ở evaluator bổ trợ |
| QG-07 | Scanner exit không thành công | SCAN_FAILURE |
| QG-08 | Scanner gửi report, server task PENDING | WAIT/UNKNOWN, không PASS |
| QG-09 | Server task FAILED/CANCELLED | ANALYSIS_FAILURE |
| QG-10 | SonarQube report từ commit cũ | PROVENANCE_MISMATCH |
| QG-11 | Missing JaCoCo XML dù có eligible new code | COVERAGE_REPORT_MISSING |
| QG-12 | Excluded module admin mà không có approval | PARTIAL_SOURCE_COVERAGE |
| QG-13 | Mã mới rỗng do sai SCM/PR baseline | INVALID_BASELINE |
| QG-14 | Quality Profile thiếu security rule bắt buộc | PROFILE_COVERAGE_GAP |
| QG-15 | Report JSON/API parse hỏng | INVALID_REPORT |
| QG-16 | Risk acceptance quá hạn | EXCEPTION_EXPIRED |
| QG-17 | PR chỉ sửa README, policy cho N/A có evidence | NOT_APPLICABLE hợp lệ cho source-specific conditions |
| QG-18 | Confirmed legacy critical issue còn mở | Release HOLD theo risk policy dù new-code gate OK |
| QG-19 | New route public gọi helper legacy không an toàn | Security review bổ trợ, không chỉ new-line gate |
| QG-20 | SonarQube PASS nhưng DAST authenticated check FAIL | Overall security release gate FAIL/HOLD |

Các nhãn trạng thái trong bảng như **PROFILE_COVERAGE_GAP** là **tên nội bộ để giải thích**, không phải mọi cái đều là trạng thái API native của SonarQube. Tập self-tests cần map vào kết quả thật của trusted evaluator.

### 26.2. Ba bất biến quan trọng

~~~text
Invariant A:
  A missing, stale or failed analysis cannot create PASS.

Invariant B:
  Passing coverage and duplication cannot offset
  a policy-blocking security issue.

Invariant C:
  Changing rules, baselines or exclusions without approval
  cannot create an authorized PASS.
~~~

### 26.3. Cần kiểm hành vi khi pipeline bị ngắt

Một runner có thể timeout, bị cancel hoặc mất kết nối sau khi submit report. Trong trường hợp ấy:

- Job không được tự **reuse status của run trước**.
- Cần ghi **analysis identifier, commit, server task ID hoặc tương đương** theo integration.
- Nếu nhận callback/webhook, phải xác minh nó thuộc đúng run.
- Nếu hết thời gian chờ, trạng thái phải **UNKNOWN/BLOCKED hoặc retry** theo policy.
- Không cần làm server SonarQube production dừng để kiểm điều này; **mock/task fixtures** là đủ.

### 26.4. Tách cảnh báo bảo mật với lỗi công cụ

Một QUALITY_GATE_FAIL do SQLi khác SCAN_FAILURE do server không thể phân tích. Cả hai đều có thể chặn merge, nhưng cần owner và hành động khác:

| Loại | Người xử lý ưu tiên | Hành động |
| --- | --- | --- |
| Security issue | Developer + AppSec | Triage, fix, regression |
| Coverage issue | Developer + test owner | Tạo thêm test, sửa JaCoCo report |
| Scanner/server issue | CI/platform owner | Khôi phục scanner, credentials, server task |
| Baseline/profile governance | Project/AppSec admin | Review policy/version/config |
| Risk exception | Owner và risk approver | Phê duyệt, hạn xử lý, kiểm bù |

Không cho **lỗi hạ tầng lặp đi lặp lại** trở thành lý do thường trực để tắt security gate.

## 27. Bài thực hành: thiết kế New Code Gate cho Java Spring

### 27.1. Mô tả lab

Học viên được cấp **repository Java Maven và SonarQube lab** do chủ nhóm quản lý; dữ liệu đều synthetic, không có kết nối production. Repo có ba modules:

~~~text
training-orders/
  orders-api/
    src/main/java/lab/orders/
    src/test/java/lab/orders/
  shared-auth/
    src/main/java/lab/auth/
    src/test/java/lab/auth/
  admin-api/
    src/main/java/lab/admin/
    src/test/java/lab/admin/
~~~

Giả định một nhánh main sạch ở trạng thái baseline, và PR thêm **GET /lab/orders/search**. Team có thể dùng Maven, JaCoCo và scanner integration phù hợp; các công cụ cần được chủ lab cấu hình trước.

**Không phải yêu cầu chạy exploit hoặc active scan lên server ngoài quyền.** Bài tập chỉ dùng intentionally vulnerable code trong lab và một database synthetic không cho side effects thật.

### 27.2. Nhiệm vụ A — Chốt Quality Profile và New Code Definition

Điền bảng:

| Thông tin | Học viên phải nộp |
| --- | --- |
| SonarQube product/version/edition | Giá trị được lab owner xác minh |
| Project/branch/PR analysis support | Có/không và phương án nếu không hỗ trợ |
| Quality Profile cho Java | Tên, các nhóm security rules quan trọng |
| Quality Gate | Tên, điều kiện new-code security/reliability/coverage/duplication |
| New Code Definition | So PR target/main/reference baseline hay phương án hỗ trợ |
| Owners/approvers | Developer, reviewer AppSec, CI/platform owner |
| External security checks | Semgrep/CodeQL, API auth tests, ZAP khi có staging được phép |

Nếu SonarQube lab không có PR feature theo edition, học viên phải **ghi rõ giới hạn và dùng workflow được bản đó hỗ trợ**, không tự nhận đã kiểm PR nếu chỉ phân tích một default branch.

### 27.3. Nhiệm vụ B — Tạo cặp mã lỗi và đã sửa

Sử dụng đoạn Java Spring raw SQL và parameter binding ở mục 13, bảo đảm code của **lab project có thể build/test**. Yêu cầu:

1. **Vulnerable variant:** category từ HTTP đi vào raw SQL concatenation.
2. **Fixed variant:** category được bind làm parameter value.
3. **Unit/integration tests:** endpoint trả dữ liệu fixture hợp lệ và không hỏng chức năng.
4. **Security regression:** xác minh cách xây SQL, không cần payload phá hoại.
5. **Ground truth:** reviewer giải thích vì sao lỗi là source→sink SQL syntax.
6. **SonarQube evidence:** rule ID/issue nếu có, project, commit, new-code scope, quality gate result.

Nếu Quality Profile/engine không phát hiện biến thể lỗi, ghi **DETECTION_COVERAGE_GAP** và thử kiểm bằng công cụ có khả năng phù hợp (Semgrep/CodeQL) trong lab. Không bỏ qua bài vì không xuất hiện issue, cũng không tự tạo giả finding.

### 27.4. Nhiệm vụ C — Kiểm test coverage và gate

Các tình huống:

~~~text
Case C1:
  PR adds tested business logic
  New-code coverage: 92%
  New-code duplication: 1.5%
  No blocking new security issue
  Expected: Sonar conditions PASS if all required metrics valid.

Case C2:
  Same PR with missing JaCoCo XML
  Expected: coverage evidence failure; external gate must not auto PASS.

Case C3:
  Same PR with raw SQL vulnerability candidate
  New-code coverage: 96%
  Expected: security finding reviewed; gate FAIL/HOLD if policy-blocking.

Case C4:
  PR excludes admin-api without approval
  Expected: PARTIAL_SOURCE_COVERAGE, independent of Sonar status.
~~~

Đối chiếu thực tế với **policy và metric support của bản SonarQube đang dùng**. Nếu một condition không có trong phiên bản đó, không tự điền PASS; ghi cần evaluator bổ trợ hoặc đổi thiết kế có phê duyệt.

### 27.5. Nhiệm vụ D — Triage Security Hotspot

Tạo hoặc dùng một hotspot synthetic được lab owner cho phép, chẳng hạn code cấu hình cookie/session trong lab. Với mỗi item:

- Ghi **rule, location, context, reviewer**.
- Kiểm threat model và config liên quan.
- Quyết định **safe, needs fix hoặc needs investigation** với evidence.
- Kiểm metric review theo policy, nếu có.
- Đảm bảo **reviewed không được hiểu là fixed**.

Không dùng account production hoặc sửa chính sách authentication của ứng dụng thật chỉ để tạo hotspot.

### 27.6. Nhiệm vụ E — Tích hợp PR/build gate

Thiết kế pipeline:

~~~yaml
# DAG minh họa, không phải GitHub Actions/GitLab CI YAML có thể chạy.
jobs:
  build_and_test:
    output: [compiled_sources, jacoco_xml, source_commit]
  sonar_analysis:
    needs: [build_and_test]
    input: [source_commit, approved_profile, new_code_baseline]
    output: [analysis_id, scanner_status]
  quality_gate_wait:
    needs: [sonar_analysis]
    checks: [server_task_complete, exact_commit, gate_status]
  security_controls:
    needs: [build_and_test]
    checks: [required_rule_inventory, coverage, authorization_tests]
  merge_decision:
    needs: [quality_gate_wait, security_controls]
    fail_on_unknown_or_incomplete: true
~~~

Học viên phải giải thích điều gì xảy ra khi:

- Scanner thất bại hoặc không có analysis ID.
- Server task quá thời gian chờ.
- Gate PASS nhưng dùng commit cũ.
- SonarQube gate OK nhưng API authorization tests FAIL.
- Quality Profile bị thay đổi trong cùng PR.

### 27.7. Nhiệm vụ F — Báo cáo cuối

Nộp báo cáo có:

1. **Scope và authority:** repo, server, runner, quyền truy cập lab.
2. **Analysis provenance:** commit, branch/PR, server version, scanner version.
3. **Profile/gate:** rules active, new-code definition, conditions/thresholds.
4. **Report validity:** source/modules, JaCoCo XML, analysis/server task.
5. **Findings:** new vulnerabilities, hotspots, false positives, risk exceptions.
6. **Triage evidence:** source→sink/path, fix và tests.
7. **External checks:** Semgrep/CodeQL/DAST/API khi bắt buộc.
8. **Decision:** PASS/FAIL/HOLD với từng lý do, không chỉ một badge.
9. **Owners:** ai sửa code, ai xử lý scanner, ai approve risk.
10. **Cleanup:** nếu có stateful tests trong sandbox.

### 27.8. Rubric chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| New-code definition | Rõ, ổn định và phù hợp branch/PR |
| Security conditions | Không cho issue bảo mật vượt policy được bù trừ |
| Quality Profile | Rules/security coverage được quản trị |
| Coverage/duplication | Có dữ liệu hợp lệ, ngưỡng giải thích được |
| Hotspot review | Phân biệt review/safe/fix và có evidence |
| CI integration | Chờ đúng server analysis, commit và gate status |
| Scan health | Missing report/module/rule không bị biến thành PASS |
| Legacy risk | Có risk register/blockers theo mức độ |
| Tool boundaries | Không coi SonarQube thay DAST hoặc API authorization |
| Safety | Chỉ dùng code lỗi và test identities trong lab được phép |
| Auditability | Có policy version, owner và thay đổi có review |

## 28. Câu hỏi tự đánh giá

**Câu 1.** Quality Profile và Quality Gate khác nhau ở điểm nào?

**Câu 2.** Clean as You Code giải quyết khó khăn nào khi dự án có nhiều vấn đề tồn đọng?

**Câu 3.** Một PR sửa 10 dòng trong file 2.000 dòng có nhất thiết bị coi là 2.000 dòng New Code không?

**Câu 4.** Vì sao thay New Code Definition có thể đổi chất lượng gate dù không sửa code?

**Câu 5.** Khi nào new-code gate PASS nhưng sản phẩm vẫn chưa đủ an toàn để release?

**Câu 6.** Security Rating A hoặc 0 new vulnerabilities có tự chứng minh không còn BOLA/IDOR không?

**Câu 7.** Security Hotspot có đồng nghĩa với Vulnerability đã được xác minh không?

**Câu 8.** Vì sao tỷ lệ Security Hotspots Reviewed = 100% chưa chắc nghĩa mọi vấn đề bảo mật đã được sửa?

**Câu 9.** Một dự án có 95% new-code coverage nhưng SonarQube báo raw SQL vulnerability. Gate nên làm gì?

**Câu 10.** Coverage do SonarQube tự tạo từ mã hay thường cần test runner/coverage report?

**Câu 11.** Trong Java Maven, JaCoCo XML có vai trò gì đối với SonarQube?

**Câu 12.** Nếu JaCoCo report không tồn tại, có thể tự đặt coverage=100% khi PR ít thay đổi không?

**Câu 13.** Vì sao 80% coverage không chứng minh authorization theo user/tenant đã được kiểm?

**Câu 14.** Tỷ lệ duplication có liên hệ thế nào với bảo mật, và vì sao không dùng nó thay security gate?

**Câu 15.** Scanner process exit 0 có bảo đảm SonarQube server đã tính xong Quality Gate không?

**Câu 16.** Khi server analysis PENDING hoặc timeout, kết luận phù hợp là gì?

**Câu 17.** Tại sao phải gắn quality gate result với đúng source commit và PR base?

**Câu 18.** Nếu SonarQube version/edition không hỗ trợ PR analysis, cần làm gì?

**Câu 19.** Quality Profile tắt rule SQLi vì nhiễu có thể ảnh hưởng kết luận nào?

**Câu 20.** False positive khác accepted risk và fixed như thế nào?

**Câu 21.** Có thể tự phê duyệt exception để bỏ security issue mới khi mình là tác giả PR không?

**Câu 22.** Source exclusion khác coverage exclusion ở điều gì?

**Câu 23.** Một PR đạt new-code gate nhưng vừa làm code legacy nhạy cảm reachable từ public route. Nên xử lý thế nào?

**Câu 24.** Đối với mô hình nhiều ngôn ngữ/monorepo, tại sao phải kiểm module inventory?

**Câu 25.** SonarQube cho Quality Gate OK nhưng ZAP chưa xác thực được vào API có quyền. Có thể coi release security gate PASS không?

**Câu 26.** Một SonarQube issue và một CodeQL path cùng nằm ở helper SQL có nên tự đếm thành hai root causes không?

**Câu 27.** Vì sao cần test chính gate bằng các cases missing report, scanner failure và stale result?

**Câu 28.** Một risk acceptance đã hết hạn có thể tiếp tục được coi là hợp lệ cho release không?

**Câu 29.** Khi nâng SonarQube/rule model khiến số issues giảm, có thể tự kết luận đã sửa các lỗ hổng không?

**Câu 30.** Một báo cáo hoàn thành gate đáng tin phải có những thông tin tối thiểu nào?

### Gợi ý đáp án

1. **Quality Profile** xác định các rules được chạy theo ngôn ngữ; **Quality Gate** xác định điều kiện metrics/analysis để đưa ra OK/ERROR theo chính sách.
2. Tập trung không tạo debt mới và giữ quality của thay đổi, trong khi rủi ro legacy được quản lý riêng theo ưu tiên.
3. Không. New Code được đo theo SCM/baseline và mô hình phiên bản; phải kiểm kết quả thực chứ không suy từ toàn bộ file.
4. Baseline đổi làm tập được coi là New Code và các mẫu số thay đổi, dù source giữ nguyên.
5. Khi còn confirmed critical vulnerabilities trên overall/legacy code, thiếu API authorization tests hoặc DAST scan không hợp lệ.
6. Không. SAST rule/model chỉ bao phủ phần được hỗ trợ; BOLA cần actor-object/tenant tests.
7. Không. Hotspot là vùng cần human review context; vulnerability là giả thuyết vấn đề bảo mật theo analyzer.
8. Reviewed chỉ ghi nhận trạng thái review, không đồng nghĩa đã fix hoặc risk acceptance đã đúng.
9. Không cho coverage bù security condition; triage và sửa/hay xử lý exception đúng thẩm quyền.
10. SonarQube thường nhập report từ tools khác; scanner không tự thay mọi test runner.
11. Chứa dữ liệu coverage từ JaCoCo để SonarQube tính metrics trên mã Java; phải map với đúng source/build.
12. Không. Report thiếu là khoảng trống dữ liệu; xác minh eligible code và policy, không tự cho PASS.
13. Line/branch coverage không tự đảm bảo test user B đọc dữ liệu A hay negative role assertions.
14. Duplication đo maintainability và có thể làm lỗi lan rộng, nhưng không đo trực tiếp vulnerability severity hoặc exploitability.
15. Không. Scanner có thể mới submit report, server còn xử lý; cần chờ/truy kết quả đúng analysis.
16. PENDING/UNKNOWN/HOLD hoặc retry theo policy, không PASS từ kết quả cũ.
17. Tránh áp gate của commit A lên commit B, hoặc so PR với target branch sai.
18. Ghi hạn chế và dùng workflow phân tích chính thức bản đó hỗ trợ; không tuyên bố PR gate đã chạy khi chưa có khả năng.
19. Làm mất khả năng phát hiện tương ứng; phải review profile change, bổ sung tool/test khi cần.
20. FP có bằng chứng giả thuyết sai; accepted risk là chấp nhận rủi ro thật có thời hạn; fixed là đã sửa và xác minh.
21. Không nếu chính sách yêu cầu reviewer/risk approver độc lập; tránh tự thay gate để qua.
22. Source exclusion có thể ngừng phân tích rule ở file; coverage exclusion thay mẫu số coverage mà file có thể vẫn được phân tích issues.
23. Thực hiện change-impact/security review và test các exposed paths, không chỉ nhìn số issue ở dòng New Code.
24. Để không bỏ qua admin/auth modules hoặc language không được analyzer hỗ trợ nhưng vẫn báo full scan.
25. Không. DAST AUTH_SETUP_FAIL và thiếu protected operation coverage là blocker của security gate tổng hợp.
26. Không tự động. Cần kiểm root cause/path/commit và giữ từng observation/affected assets.
27. Để bảo đảm missing/unknown không bị đổi thành PASS và đánh giá đúng commit, đúng thời điểm.
28. Không. Hết hạn phải được review/phê duyệt lại hoặc xử lý vấn đề theo policy.
29. Không. Có thể do Quality Profile/rule/measurement đổi; phải so source và phát hiện trước/sau.
30. Project, commit, branch/baseline, scanner/server versions, rule/profile/gate, report health, coverage/modules, findings, hotspot decisions, risk exceptions và decision có owner.

## 29. Những ngộ nhận thường gặp cần sửa ngay

| Ngộ nhận | Nhận định đúng |
| --- | --- |
| “Quality Profile chính là Quality Gate.” | Profile chọn quy tắc; Gate đánh giá metrics/conditions sau phân tích. |
| “Gate OK nghĩa SonarQube đã tìm mọi lỗ hổng.” | Chỉ áp dụng rules, languages, scopes, source và thời điểm đã phân tích. |
| “Cứ bật nhiều rule nhất là gate tốt nhất.” | Cần relevance, precision, performance và false positive triage. |
| “Clean as You Code cho phép bỏ qua toàn bộ legacy vulnerabilities.” | Legacy risk vẫn cần SLA, owner và release blockers phù hợp. |
| “New Code luôn bằng toàn bộ file được sửa.” | New Code dựa trên baseline/SCM và logic của sản phẩm. |
| “Đổi baseline để mã bị lỗi không còn mới nghĩa là đã sửa.” | Đó là thay đổi measurement, không sửa root cause. |
| “0 vulnerabilities là không còn lỗi authz.” | Static analyzer không tự hiểu mọi role/tenant/business policy. |
| “Security Hotspot chắc chắn là vulnerability.” | Nó đánh dấu vị trí cần review context; kết quả có thể safe hoặc cần fix. |
| “Reviewed 100% nghĩa 100% hotspot đã fix.” | Reviewed chỉ thể hiện review workflow, không phải remediation. |
| “95% test coverage bảo đảm bảo mật mạnh.” | Security properties cần assertions riêng, không chỉ dòng được thực thi. |
| “Coverage report bị thiếu thì cứ dùng kết quả cũ.” | Dữ liệu sai build/commit không hợp lệ; phải chặn hoặc chạy lại. |
| “Sonar scanner exit code 0 nghĩa Quality Gate OK.” | Server có thể còn xử lý analysis; cần xác nhận gate status. |
| “Gate PASS ở commit trước vẫn dùng cho PR mới.” | Kết quả phải gắn đúng revision/branch/analysis. |
| “Duplication thấp có thể bù security issue cao.” | Gate conditions không nên bù trừ security blockers. |
| “File bị loại khỏi coverage tương đương không scan file.” | Coverage exclusion và source analysis exclusion có tác động khác nhau. |
| “Tắt security rule làm report sạch nghĩa đã cải thiện bảo mật.” | Có thể chỉ giảm detection capability. |
| “Issue có severity High chắc chắn confirmed.” | Severity và verification là hai chiều khác nhau. |
| “False positive chỉ cần nhấn dismiss.” | Cần evidence, reviewer, phạm vi và reopening conditions. |
| “Accepted risk và fixed là cùng trạng thái.” | Risk acceptance là quyết định quản trị có hạn; fixed cần verification. |
| “Staging nào cũng được phép quét active DAST.” | Cần authorization, allowed operations, quotas và cô lập tác động. |
| “SonarQube có thể thay CodeQL, Semgrep và ZAP trong mọi tình huống.” | Chọn công cụ theo ngôn ngữ, threat model, nguồn chứng cứ và coverage. |
| “Bản SonarQube nào cũng hỗ trợ PR analysis và metric giống nhau.” | Edition, version, service và quality model có thể khác. |
| “Scanner lỗi thường xuyên thì cho bypass để không ảnh hưởng tiến độ.” | Bypass phải là exception có thẩm quyền; missing evidence không PASS. |
| “Dashboard càng nhiều PR xanh càng chứng minh an toàn.” | Phải đọc coverage, confirmed issues, false positives, legacy risk và failures. |

## 30. Checklist nghiệm thu và tổng kết

Trước khi sử dụng **SonarQube Quality Gate** để chặn hoặc cho phép merge/release, kiểm toàn bộ những câu hỏi dưới đây.

### 30.1. Checklist cho Project/CI Owner

| Kiểm tra | Chỉ đánh dấu PASS khi |
| --- | --- |
| **SonarQube version/edition** | Khả năng PR/branch/metrics đã được xác minh |
| **Correct project/commit** | Project key, revision, PR/base và analysis ID khớp |
| **Quality Profile** | Rule set bảo mật phù hợp ngôn ngữ, có owner |
| **New Code Definition** | Baseline rõ ràng, SCM đủ, thay đổi được audit |
| **Quality Gate conditions** | Các điều kiện new-code và security theo policy được hỗ trợ |
| **Coverage report** | Test job thành công, report tồn tại và đúng mã nguồn |
| **Required modules** | Source/analysis inventory bao phủ các modules cần kiểm |
| **Security issues** | Không có unaccepted blockers theo policy |
| **Security Hotspots** | Review đúng ngữ cảnh, có evidence, không gộp reviewed với fixed |
| **Duplication/maintainability** | Conditions đạt hoặc exception có hạn hợp lệ |
| **Server task processing** | Analysis đã xử lý xong, gate thuộc đúng revision |
| **CI merge protection** | Không dùng stale/unknown status để cấp merge |
| **Legacy security risk** | Confirmed critical issues được quản lý riêng |
| **Exclusions** | Source/coverage exclusions có lý do và được review |
| **Other security tests** | Semgrep/CodeQL/DAST/API controls đạt khi nằm trong scope |
| **Exception governance** | Owner, approver, evidence và expiry rõ |
| **Audit/reporting** | Giữ điều kiện, metrics, diagnostics, finding outcomes và thời điểm |

### 30.2. Quy tắc bốn bước để đưa vào thực tế

~~~text
STEP A: DEFINE
  Chọn new-code baseline, threat model, owner và supported conditions.

STEP B: MEASURE
  Chạy tests + coverage, quét đúng source/commit,
  kiểm Quality Profile, server task và query/rule coverage.

STEP C: DECIDE
  Áp SonarQube gate và những security gates bổ trợ;
  FAIL/HOLD khi missing data hoặc security blocker.

STEP D: IMPROVE
  Sửa lỗ hổng, kiểm regression; quản lý legacy risk,
  cải thiện profile/test và theo dõi hiệu quả gate.
~~~

### 30.3. Kết luận

Một **Quality Gate tốt cho SonarQube** cần có **New Code Definition hợp lệ**, **Quality Profile phù hợp**, các điều kiện đo được về **bảo mật, reliability, maintainability, coverage và duplication**, cùng **quy trình review Security Hotspots** và triage vulnerabilities có trách nhiệm.

Tư tưởng **Clean as You Code** giúp ngăn tạo debt mới, nhưng không phải giấy phép bỏ qua **lỗ hổng cũ nghiêm trọng** hay những rủi ro mới phát sinh từ code legacy. Hãy quản lý hai trục **new-code quality** và **overall product risk** độc lập. Chỉ ghi PASS khi **scanner hoạt động, server đã hoàn tất phân tích đúng revision, source/test coverage hợp lệ, gate conditions đạt và các security checks bắt buộc khác được xác minh**.

Trong module **DEVSECOPS_SAST_DAST**, SonarQube hỗ trợ giữ chất lượng và bảo mật mã mới; **Semgrep và CodeQL** bổ sung phân tích theo rules/dataflow, còn **OWASP ZAP và API tests có xác thực** kiểm hành vi ứng dụng đang chạy. Việc kết hợp các lớp này, quản trị ngoại lệ minh bạch và bảo vệ pipeline khỏi báo cáo sạch giả mới tạo được **quality gate đáng tin để ra quyết định CI/CD**.
