# Ghi nhận giả định, phần loại trừ và rủi ro chưa được kiểm thử

## Mục tiêu bài học

Trong một hoạt động kiểm thử bảo mật, câu hỏi quan trọng không chỉ là **“đã tìm được lỗ hổng nào?”** mà còn là **“kết luận đó đúng trong phạm vi và điều kiện nào?”**. Một báo cáo ghi “không phát hiện lỗ hổng nghiêm trọng” có thể bị hiểu sai thành “ứng dụng an toàn”, trong khi nhóm chỉ quét một nhánh mã, một số API công khai hoặc một môi trường staging chưa có chức năng mới nhất.

Với module **DEVSECOPS_SAST_DAST**, người học cần biết phân biệt kiểm thử bảo mật tĩnh (**SAST**) với kiểm thử động (**DAST**), đọc và xác minh kết quả từ **Semgrep**, **CodeQL**, **ZAP** và sử dụng các kết quả này trong **CI/CD**. Để kết quả thực sự hỗ trợ quyết định phát hành, mỗi đợt kiểm thử phải ghi rõ **giả định**, **phần loại trừ** và **rủi ro chưa được kiểm thử**.

Sau bài học, bạn có thể:

1. Phân biệt một điều kiện được giả định đúng, một hạng mục nằm ngoài phạm vi và một rủi ro chưa được kiểm chứng.
2. Ghi lại phạm vi SAST/DAST theo phiên bản, môi trường, chức năng, danh tính, công cụ, thời điểm và giới hạn.
3. Chỉ ra phần còn thiếu của một báo cáo “không có finding” mà không suy diễn rằng hệ thống đã an toàn.
4. Chuyển khoảng trống kiểm thử thành **risk register**, có người chịu trách nhiệm, mức ưu tiên và phương án xử lý.
5. Duy trì hồ sơ phạm vi khi tích hợp Semgrep, CodeQL, ZAP và các bài kiểm thử thủ công vào CI/CD.

## 1. Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong SAST/DAST | Hành động cần làm |
| --- | --- | --- | --- |
| **Giả định (assumption)** | Điều gì đang được coi là đúng để lập kế hoạch hoặc diễn giải kết quả? | “Build staging sử dụng đúng commit được kiểm tra bằng SAST.” | Ghi nguồn xác minh, chủ sở hữu, điều kiện hiệu lực và việc làm nếu giả định sai |
| **Phần loại trừ (exclusion)** | Tài sản, luồng, vai trò hoặc kiểu kiểm tra nào được chủ động để ngoài phạm vi? | “Không chạy ZAP active scan trên endpoint gửi email hàng loạt.” | Ghi lý do, ranh giới, người phê duyệt, ngày xem lại và đánh giá phần rủi ro còn tồn tại |
| **Rủi ro chưa được kiểm thử (untested risk)** | Mối đe dọa hoặc thuộc tính bảo mật nào chưa có đủ bằng chứng kiểm chứng? | “Chưa kiểm tra BOLA giữa hai tenant ở API hóa đơn.” | Mô tả tác động có thể xảy ra, mức ưu tiên, phép kiểm thử cần làm và người phụ trách |

**Giả định** là điều kiện để một kết luận có giá trị. **Loại trừ** là quyết định về ranh giới công việc. **Rủi ro chưa được kiểm thử** là vấn đề còn mở, cần quản lý dù được tạo ra bởi loại trừ, giới hạn kỹ thuật, thiếu dữ liệu hay thiếu thời gian. Cả ba có liên hệ nhưng không thể dùng thay thế cho nhau.

Ví dụ: nhóm **giả định** tài khoản test có quyền của role “khách hàng”; nhóm **loại trừ** chức năng thanh toán thật khỏi ZAP active scan; vì vậy **rủi ro chưa được kiểm thử** có thể là khả năng thao túng trạng thái hoàn tiền qua API. Một câu ghi chú “chức năng thanh toán ngoài phạm vi” chưa đủ để thể hiện tác động, người xử lý và thời điểm kiểm thử bù.

### 1.1. Bốn trạng thái kết luận phải được viết khác nhau

| Trạng thái | Ý nghĩa chính xác | Câu nên dùng trong báo cáo |
| --- | --- | --- |
| **Đã kiểm thử, không thấy phát hiện** | Đã thực hiện phép kiểm tra xác định trên phạm vi xác định, không thấy finding theo khả năng công cụ và dữ liệu test | “ZAP baseline scan không ghi nhận cảnh báo High trên các URL công khai mà spider truy cập được, với cấu hình và thời điểm ghi trong báo cáo.” |
| **Đã kiểm thử, có phát hiện** | Có bằng chứng cần xác minh hoặc đã được xác nhận | “Semgrep tạo finding X ở commit Y; đang xác minh khả năng khai thác và tác động.” |
| **Chưa kiểm thử / không đủ bao phủ** | Không có bằng chứng kiểm tra phù hợp cho một mục tiêu bảo mật | “Chưa thực hiện kiểm tra phân quyền giữa các tenant bằng hai tài khoản.” |
| **Không áp dụng (not applicable)** | Yêu cầu không phù hợp với kiến trúc hoặc chức năng thực tế, có căn cứ | “Kiểm tra CORS trên dịch vụ batch không cung cấp HTTP endpoint: không áp dụng theo thiết kế đã xác minh.” |

“Chưa kiểm thử” **không phải** “đã kiểm thử và không có lỗi”; “không áp dụng” cũng phải có bằng chứng về kiến trúc hoặc hành vi. “Cảnh báo sai” (**false positive**) chỉ được kết luận sau khi đã xác minh một finding cụ thể. “Chấp nhận rủi ro” (**risk acceptance**) là quyết định có chủ đích về rủi ro thật, với thẩm quyền và thời hạn phù hợp; nó không phát sinh tự động chỉ vì một phần việc bị loại trừ.

## 2. Xác định ranh giới kiểm thử đủ để tái hiện

Một mô tả kiểu “quét hệ thống bán hàng trên staging” còn quá rộng. Người đọc phải biết **hệ thống nào**, **phiên bản nào**, **bề mặt nào**, **vai trò nào**, **công cụ nào** và **điều gì đã diễn ra**.

| Thành phần cần ghi | SAST: Semgrep / CodeQL | DAST: ZAP |
| --- | --- | --- |
| **Đối tượng** | Repository, thư mục, module, ngôn ngữ, các thành phần được/không được phân tích | Host, ứng dụng, base path, endpoint/API, môi trường và bề mặt được phép quét |
| **Phiên bản** | Commit SHA, branch/tag, phiên bản công cụ và rules/query packs | Build/deployment ID, commit nếu truy được, thời điểm scan, phiên bản ZAP/add-ons |
| **Độ bao phủ** | Tệp, ngôn ngữ, rule được bật, bước build/extraction thành công, phạm vi loại trừ | Các URL/method thực sự được truy cập, context, người dùng, xác thực, spider/import API, loại scan |
| **Danh tính** | Thường không phụ thuộc tài khoản runtime; vẫn cần quyền đọc mã và cấu hình phân tích | Người dùng test, role, tenant, session và cơ chế đăng nhập |
| **Điều kiện môi trường** | Dependency, generated code, cấu hình build, quyền truy cập kho mã | Database/test data, feature flags, reverse proxy, rate limits, WAF, service phụ trợ |
| **Giới hạn** | Không có mã bên thứ ba; rule không hỗ trợ pattern; build/extraction lỗi; bỏ qua đường dẫn | Endpoint không crawl được, chưa đăng nhập, không có dữ liệu, giới hạn tốc độ, thao tác nhạy cảm bị loại trừ |
| **Bằng chứng** | Artifact SARIF/JSON, log scanner, commit và số lượng tệp/rule đã phân tích | Report, cấu hình ZAP, danh sách URL truy cập được, HTTP evidence đã làm sạch thông tin nhạy cảm |

**Định nghĩa một lần chạy kiểm thử** nên gắn với một tuple tối thiểu:

~~~text
(service, version/build, environment, time,
 technique/tool/config, assets/paths, identities,
 tests actually executed, exclusions, evidence)
~~~

Nếu thiếu một trong các trường trọng yếu, kết luận có thể không chuyển được sang bản phát hành khác. Chẳng hạn scan thành công ở build `B-101` không chứng minh build `B-102` an toàn nếu bản mới thêm endpoint hoặc đổi bộ rule.

### 2.1. Phạm vi dự kiến khác với độ bao phủ thực tế

**Phạm vi dự kiến (planned scope)** mô tả những gì đội muốn kiểm tra. **Độ bao phủ thực tế (observed coverage)** mô tả những gì công cụ và test đã thực sự chạm tới. Hai tập này có thể khác nhau dù pipeline báo thành công.

Ví dụ minh họa:

~~~text
Planned DAST scope: /api/v1/orders/**, /api/v1/refunds/**
Observed by ZAP:   /api/v1/orders GET, /api/v1/orders/{id} GET
Not observed:      POST /api/v1/refunds, GET /api/v1/refunds/{id}
Reason:            authenticated context expired during scan
Result:            scan completed, but refund authorization is UNTESTED
~~~

Ở đây “scan completed” chỉ nói rằng tác vụ đã kết thúc; không thể viết “toàn bộ API orders và refunds đã được kiểm thử”. Cần khôi phục phiên đăng nhập, bổ sung test bằng tài khoản phù hợp hoặc đưa rủi ro vào danh sách theo dõi.

Với SAST cũng tương tự: CodeQL chạy thành công trên một repository nhưng có ngôn ngữ được chọn không phù hợp, bước tạo database không đưa được module quan trọng vào phân tích, hoặc rule pack bị giới hạn. Báo cáo phải phản ánh **phạm vi mã thực sự được phân tích**, không mặc nhiên coi toàn bộ repository đã được kiểm tra.

## 3. Ghi giả định rõ ràng, có thể bác bỏ và kiểm chứng

Giả định giúp hoạt động kiểm thử tiến hành khi một số thông tin chưa được chứng minh, nhưng giả định tốt phải **cụ thể và kiểm chứng được**.

Một giả định nên có:

- **ID và phát biểu:** một mệnh đề có thể đúng hoặc sai, tránh diễn đạt mơ hồ.
- **Lý do và nguồn:** tài liệu kiến trúc, pipeline, cấu hình, lời xác nhận có danh tính, hoặc artifact kỹ thuật.
- **Người chịu trách nhiệm:** ai kiểm tra lại khi điều kiện thay đổi?
- **Cách kiểm chứng:** log deployment, checksum/build SHA, quyền tài khoản, test xác thực, kết quả kiểm tra cấu hình.
- **Thời hạn hoặc trigger xem lại:** khi đổi environment, release, credential, framework, API contract hoặc feature flag.
- **Hậu quả nếu sai:** kết luận kiểm thử nào sẽ mất hiệu lực, phải kiểm tra bù điều gì?

Ví dụ bảng giả định của đợt kiểm thử *giả lập*:

| ID | Giả định | Cách kiểm chứng | Nếu sai |
| --- | --- | --- | --- |
| A-01 | Staging triển khai đúng commit `abc1234` đã chạy SAST | Đối chiếu metadata build với deployment ID | Không ghép finding SAST và DAST như cùng phiên bản; quét lại build đúng |
| A-02 | Tài khoản `buyer-test` chỉ có quyền người mua | Đối chiếu ma trận quyền, login và test role | Kết luận về kiểm tra quyền truy cập không còn đáng tin |
| A-03 | Database staging chỉ chứa dữ liệu giả và có thể khôi phục | Xác nhận từ người quản lý môi trường và quy trình reset | Dừng các phép kiểm tra có thể thay đổi dữ liệu; đánh giá lại phạm vi |
| A-04 | Host API staging không gửi thông báo đến khách hàng thật | Kiểm tra cấu hình mail/webhook và thử gửi tới sink kiểm soát | Loại trừ hành động gửi/trigger, xử lý nguy cơ ảnh hưởng bên ngoài |

Các giá trị commit, tài khoản và điều kiện trong bảng chỉ là ví dụ. Không đưa thông tin bí mật, token hoặc dữ liệu khách hàng vào hồ sơ phạm vi.

**Cách viết yếu:** “Môi trường test giống production.”

**Cách viết mạnh hơn:** “Staging sử dụng cùng phiên bản backend và cấu hình kiểm soát quyền của build `B-101`; cổng thanh toán dùng mock và WAF không bật. Đã đối chiếu deployment manifest ngày 2026-12-07. Kết luận về xử lý thanh toán qua nhà cung cấp thật và quy tắc WAF của production không nằm trong phạm vi.”

Đoạn thứ hai thể hiện **phần tương đồng đã kiểm chứng**, **khác biệt cụ thể** và **hạn chế của kết luận**.

## 4. Ghi phần loại trừ: ranh giới và hệ quả

Phần loại trừ có thể hợp lý vì an toàn vận hành, quyền được cấp, dữ liệu sẵn có, thời gian hoặc giới hạn công cụ. Tuy nhiên, **mỗi loại trừ phải có lý do và một hướng xử lý phần rủi ro còn lại**.

### 4.1. Những nhóm loại trừ thường gặp

| Nhóm | Ví dụ | Rủi ro hoặc điều cần xác minh tiếp |
| --- | --- | --- |
| **Tài sản nằm ngoài quyền sở hữu/phạm vi** | Hệ thống nhà cung cấp thanh toán bên ngoài | Giao diện tích hợp, xử lý callback và xác thực chữ ký vẫn cần đánh giá trong phần ứng dụng của mình |
| **Hành động có tác động lớn** | ZAP active scan trên API hoàn tiền, gửi email, xóa dữ liệu | Chưa có bằng chứng về lỗ hổng ở các thao tác thay đổi trạng thái; cần môi trường dữ liệu giả và test có kiểm soát |
| **Bề mặt cần đặc quyền** | API quản trị yêu cầu role admin nhưng đợt kiểm thử chỉ được cấp account người dùng | Rủi ro thiếu kiểm tra phân quyền chức năng quản trị vẫn mở |
| **Khác biệt môi trường** | Hệ thống staging dùng mock payment, không có mobile push thực | Không suy rộng kết quả staging cho tích hợp với nhà cung cấp thật |
| **Giới hạn phân tích tĩnh** | Module tạo mã động hoặc dependency đóng không được scanner phân tích | Các nhánh logic này chưa có bằng chứng từ SAST; cân nhắc kiểm tra bổ sung |
| **Giới hạn thời gian/công cụ** | ZAP không vượt qua được quy trình đăng nhập nhiều bước | Các endpoint phía sau đăng nhập chưa được kiểm tra; cần cấu hình auth hoặc test thủ công |

Ví dụ ghi một loại trừ theo cấu trúc:

~~~yaml
# Minh họa cho hồ sơ phạm vi kiểm thử, không phải cấu hình ZAP
id: EX-03
target: "POST /api/v1/refunds"
technique: "DAST active scan"
decision: "excluded"
reason: "Endpoint tạo giao dịch có tác động; staging chưa có dữ liệu hoàn tiền giả có thể reset"
owner: "Security test lead"
approved_by: "Application owner"
valid_until: "2026-12-21"
compensating_action: "Tạo dữ liệu giả, test phân quyền và logic số tiền bằng hai role"
linked_risk: "R-02"
~~~

**Không gộp hai lý do khác nhau vào một nhãn “out of scope”.** Nếu API bên thứ ba không thuộc tài sản được cho phép, đó là **ranh giới thẩm quyền**; nếu API thuộc phạm vi nhưng không thể crawl vì phiên đăng nhập hết hạn, đó là **lỗ hổng độ bao phủ cần xử lý**. Cách khắc phục và mức rủi ro theo dõi khác nhau.

### 4.2. Loại trừ không được che giấu trong cấu hình công cụ

Một cấu hình quét có thể bỏ qua tệp/thư mục, endpoint, query hoặc loại cảnh báo. Nếu chỉ giữ danh sách loại trừ trong file cấu hình, người đọc báo cáo có thể không biết vì sao chúng được bỏ qua.

Với **Semgrep**, chú ý phạm vi thư mục, pattern include/exclude và rule được bật/tắt. Với **CodeQL**, chú ý ngôn ngữ, build/extraction và query suite được sử dụng. Với **ZAP**, chú ý context, regex loại trừ, authentication, các URL bị skip, hình thức passive/baseline so với active scan và khả năng spider/API import. **“Không thấy cảnh báo” tại phần bị bỏ qua không phải kết quả âm tính.**

Mỗi loại trừ có ảnh hưởng đáng kể cần được đối chiếu với cấu hình thực tế, lưu dấu phiên bản và đưa vào báo cáo cùng người phê duyệt, hạn xem lại. Nếu chỉ loại trừ một finding đã xác minh là false positive, hãy ghi riêng quyết định suppress finding; không mặc nhiên loại trừ toàn bộ endpoint hoặc nhóm rule.

## 5. Biến khoảng trống thành rủi ro chưa được kiểm thử

Một **khoảng trống kiểm thử (coverage gap)** là chênh lệch giữa những gì phải kiểm tra và những gì đã có bằng chứng. Một **rủi ro chưa được kiểm thử** diễn đạt tác hại có thể phát sinh từ khoảng trống đó.

Ví dụ:

- **Khoảng trống:** “Chưa thử API đọc hóa đơn bằng tài khoản của tenant khác.”
- **Rủi ro:** “Nếu API không kiểm tra quan hệ người dùng–tenant ở từng hóa đơn, người dùng có thể đọc hóa đơn của tenant khác; hiện chưa có bằng chứng kiểm chứng điều kiện phân quyền này.”

Không khẳng định ứng dụng có BOLA/IDOR khi chưa thử, nhưng cũng không xóa rủi ro chỉ vì chưa có finding.

### 5.1. Các trường tối thiểu của risk register

| Trường | Điều cần thể hiện |
| --- | --- |
| **ID, ngày mở, nguồn** | Theo dõi được rủi ro sinh ra từ loại trừ, giả định chưa kiểm chứng, lỗi test hay coverage review nào |
| **Tài sản, version, môi trường** | Định danh phạm vi áp dụng; tránh dùng một risk chung cho mọi bản phát hành |
| **Kịch bản rủi ro** | “Nếu điều kiện X sai hoặc thiếu kiểm soát Y, tác động Z có thể xảy ra” |
| **Cơ sở đánh giá** | Phân loại dữ liệu, giá trị nghiệp vụ, khả năng tiếp xúc, bảo vệ hiện có, bằng chứng hiện có và phần chưa biết |
| **Mức ưu tiên tạm thời** | Kết hợp tác động và khả năng xảy ra theo thang của tổ chức; ghi độ bất định |
| **Phương án** | Test bù, thay đổi môi trường, phân tích thiết kế, kiểm thử thủ công, giảm thiểu tạm thời hoặc chờ tài nguyên |
| **Người phụ trách và thời hạn** | Ai phải kiểm tra/ra quyết định trước mốc nào; có kênh escalation khi quá hạn |
| **Trạng thái và bằng chứng đóng** | Open, scheduled, tested, mitigated, accepted theo quy trình; liên kết test/result/retest |

Mức ưu tiên của rủi ro **chưa được kiểm thử là ước lượng**, không phải bằng chứng đã khai thác được lỗ hổng. Có thể dùng tiêu chí như mức nhạy cảm của dữ liệu, chức năng chuyển tiền/hoàn tiền, khả năng truy cập từ Internet, độ phức tạp của phân quyền, thay đổi gần đây và biện pháp kiểm soát hiện hữu để sắp xếp lịch kiểm thử.

### 5.2. Ví dụ một risk register sau đợt SAST/DAST

Tất cả dữ liệu dưới đây là **giả định minh họa**:

| Risk ID | Phần chưa được kiểm thử | Tác động giả định | Ưu tiên tạm thời | Chủ sở hữu và bước tiếp |
| --- | --- | --- | --- | --- |
| R-01 | Phân quyền API hóa đơn giữa các tenant (chưa có hai account test) | Lộ hóa đơn và thông tin khách hàng | Cao | Backend owner: tạo cặp tenant test, kiểm tra BOLA |
| R-02 | Đường hoàn tiền bị loại khỏi ZAP active scan | Thay đổi trạng thái hoàn tiền trái phép | Cao | QA/Security: tạo sandbox dữ liệu giả, test role và số tiền |
| R-03 | Một module sinh mã động không được SAST phân tích | Bỏ sót luồng dữ liệu nguy hiểm | Trung bình, cần xác minh | App owner: review thủ công và test tích hợp có instrumentation nếu phù hợp |
| R-04 | Staging không bật cấu hình WAF giống production | Kết luận DAST không bao hàm chính sách WAF production | Phụ thuộc threat model | Operations: so sánh cấu hình và chạy test phù hợp theo quyền |

Để tránh đếm nhầm, khi phát hiện lỗi thật sau test bù, risk record phải dẫn đến **finding/issue đã xác nhận**, với mức độ nghiêm trọng được đánh giá lại. Có thể giữ liên kết giữa “coverage gap” và “vulnerability finding”, nhưng nên có hai trạng thái khác nhau.

## 6. Ví dụ xuyên suốt: kiểm thử hệ thống đơn hàng

Giả sử một nhóm thực hiện kiểm thử ứng dụng bán hàng với mục tiêu đánh giá SQL injection, phân quyền theo đơn hàng và an toàn API trên bản phát hành giả định `B-101`.

**Kế hoạch ban đầu**

| Bề mặt | Kỹ thuật | Điều kiện |
| --- | --- | --- |
| Repository backend | Semgrep + CodeQL | Commit `abc1234`, rule/query suite đã xác định |
| API đọc đơn hàng | ZAP passive/baseline + test API | Staging, người mua thử nghiệm A |
| API hoàn tiền | Kiểm thử thủ công và có thể DAST giới hạn | Chỉ được thực hiện trên dữ liệu giả có thể reset |
| Quyền giữa tenant A/B | Test thủ công với hai danh tính | Cần cấp thêm tài khoản test tenant B |

**Thực tế sau khi chạy**

1. Semgrep và CodeQL hoàn thành trên phần mã backend có hỗ trợ; nhóm lưu cấu hình rule, log và commit làm bằng chứng. Chưa rà soát một package mã sinh tự động.
2. ZAP tiếp cận được các tuyến GET đọc đơn hàng, nhưng phiên xác thực hết hạn trước khi crawler khám phá tuyến ghi.
3. API hoàn tiền được **loại trừ chủ động** khỏi active scan vì chưa có dữ liệu giao dịch giả.
4. Chưa có tài khoản tenant B nên kiểm tra quyền truy cập chéo tenant **không diễn ra**.

**Báo cáo sai cách:**

> “SAST và DAST đều pass. Không có rủi ro bảo mật đáng kể; có thể phát hành.”

**Báo cáo đúng hơn:**

> “Semgrep và CodeQL đã hoàn thành trên các thành phần backend ghi trong artifact cho commit abc1234; ZAP đã quét các GET endpoint đọc đơn hàng quan sát được trên staging của build B-101. Chưa có bằng chứng kiểm tra quyền chéo tenant, API hoàn tiền, các tuyến ghi không crawl được và package sinh mã tự động. Các khoảng trống được theo dõi qua R-01 đến R-03 và yêu cầu owner quyết định biện pháp trước khi phát hành.”

Đây không phải lời khẳng định rằng luôn phải hoãn mọi bản phát hành có khoảng trống. **Quyết định phát hành phụ thuộc chính sách quản trị rủi ro của tổ chức**, mức tác động, dữ liệu còn thiếu, thời điểm có thể test bù và người có thẩm quyền. Điều bắt buộc là quyết định phải dựa trên hồ sơ minh bạch, không dựa trên nhãn “green” của pipeline.

### 6.1. Ma trận kiểm thử dự kiến và thực tế

Một bảng coverage có thể trông như sau:

| Tài sản/chức năng | Mục tiêu kiểm thử | Kỹ thuật | Planned | Executed | Kết luận |
| --- | --- | --- | --- | --- | --- |
| Backend mã nguồn | SQL injection pattern | SAST | Có | Có, phạm vi rule đã lưu | Có báo cáo finding/không finding theo artifact |
| GET /orders/{id} | Input validation | DAST | Có | Có với role A | Kết quả giới hạn ở các request đã thực hiện |
| GET /orders/{id} | Quyền sở hữu theo tenant | Thủ công | Có | Không | Chưa kiểm thử, R-01 |
| POST /refunds | Phân quyền, thay đổi số tiền | DAST/manual | Có | Không | Loại trừ active scan EX-03, R-02 |
| Package sinh mã | Luồng dữ liệu tới sink nguy hiểm | SAST | Có | Không | Chưa bao phủ, R-03 |

Ở cột “Executed”, nên dùng dữ liệu từ log, test report hoặc danh sách request thực tế. Không tự đánh dấu “Có” vì chỉ thấy tên endpoint trong OpenAPI spec hay vì scanner khởi chạy thành công.

## 7. Mẫu hồ sơ phạm vi có thể lưu kèm artifact

Nhóm có thể ghi bằng Markdown, YAML hoặc dữ liệu trong hệ thống quản lý kiểm thử. Mẫu dưới đây **là cấu trúc tài liệu minh họa**, không phải tệp cấu hình được Semgrep/CodeQL/ZAP tự động đọc:

~~~yaml
test_scope:
  service: "order-api"
  release: "B-101"
  source_commit: "abc1234"
  environment: "staging"
  started_at: "2026-12-07T09:00:00+07:00"
  completed_at: "2026-12-07T11:00:00+07:00"
  owner: "AppSec lead"

  techniques:
    - name: "SAST"
      tools: ["Semgrep", "CodeQL"]
      targets: ["backend/"]
      rule_config_artifact: "artifacts/sast-config-summary.txt"
      result_artifact: "artifacts/sast-summary.json"
      observed_gaps: ["generated package excluded"]
    - name: "DAST"
      tools: ["ZAP"]
      target: "https://staging.example.test/api/v1/"
      mode: "passive/baseline"
      identity: "buyer-test-A"
      evidence_artifact: "artifacts/zap-report.html"
      observed_gaps: ["refund endpoints not exercised", "auth session expired"]

  assumptions:
    - id: "A-01"
      statement: "Deployment matches source_commit"
      evidence: "release manifest"
      owner: "Release engineer"
      verify_on: "every deployment"

  exclusions:
    - id: "EX-03"
      target: "POST /api/v1/refunds"
      reason: "State-changing action; resettable test data unavailable"
      approved_by: "Application owner"
      review_by: "2026-12-21"
      linked_risks: ["R-02"]

  untested_risks:
    - id: "R-01"
      scenario: "Cross-tenant order read authorization is unverified"
      priority: "high (provisional)"
      owner: "Backend owner"
      action: "Test with two isolated tenant accounts"
      due: "2026-12-10"
      status: "open"
    - id: "R-02"
      scenario: "Refund authorization and amount integrity unverified"
      priority: "high (provisional)"
      owner: "QA/Security"
      action: "Prepare resettable fake data and run scoped tests"
      due: "2026-12-12"
      status: "open"

  release_decision:
    status: "pending risk review"
    decision_owner: "Release authority"
    rationale: "Review R-01/R-02 before approval"
~~~

Cần coi các đường dẫn artifact là **tham chiếu logic**, phải thay bằng đường dẫn/report ID thật sau mỗi lần chạy. Ví dụ `example.test` là tên minh họa, không phải máy chủ để quét. Thời điểm, phiên bản và người phụ trách trong hồ sơ thực tế phải dựa trên kết quả hệ thống, không được tự điền giả.

### 7.1. Mẫu ghi chú ngắn trong báo cáo kết quả

Khi kết thúc một đợt kiểm thử, mỗi mục nên trả lời ít nhất năm điều:

~~~markdown
### Phạm vi và giới hạn
- Đã kiểm tra: <tài sản, phiên bản, môi trường, role, kỹ thuật>
- Bằng chứng thực hiện: <log/report/test ID, timestamp>
- Giả định còn hiệu lực: <ID + cách xác minh>
- Loại trừ có phê duyệt: <ID + lý do + mốc rà soát>
- Rủi ro chưa được kiểm thử: <risk ID + owner + bước tiếp>

### Kết luận có điều kiện
Kết quả chỉ áp dụng cho <phiên bản, môi trường, cấu hình, độ bao phủ>.
Các phần chưa được kiểm chứng: <liệt kê cụ thể>.
Quyết định chấp nhận/tiếp tục xử lý rủi ro: <người có thẩm quyền, ngày, bằng chứng>.
~~~

Tách rõ “finding”, “khoảng trống kiểm thử” và “quyết định chấp nhận” giúp báo cáo không biến thiếu bằng chứng thành kết luận an toàn.

## 8. Đưa việc ghi nhận phạm vi vào CI/CD

Trong DevSecOps, hồ sơ phạm vi cần được cập nhật **cùng lần chạy kiểm thử**, có thể tra cứu khi review pull request hoặc phát hành. Không cần ép mọi việc thành một điều kiện chặn build duy nhất; cần đảm bảo các khoảng trống được báo cáo và xử lý đúng quy trình.

~~~mermaid
flowchart TD
    A["Thay đổi mã hoặc yêu cầu phát hành"] --> B["Xác định asset, build, vai trò và mục tiêu"]
    B --> C["Lưu giả định + ranh giới + loại trừ dự kiến"]
    C --> D["Chạy SAST / DAST / test thủ công theo phạm vi"]
    D --> E["Thu kết quả + độ bao phủ thực tế + lỗi cấu hình/đăng nhập"]
    E --> F{"Có khoảng trống hoặc giả định sai?"}
    F -->|Có| G["Tạo/cập nhật risk register và phép test bù"]
    F -->|Không| H["Báo cáo kết quả trong phạm vi đã xác minh"]
    G --> I["Owner đánh giá và quyết định hướng xử lý"]
    H --> I
    I --> J["Quyết định phát hành theo chính sách"]
    J --> K["Lưu artifact và xem lại khi điều kiện đổi"]
~~~

### 8.1. Điểm kiểm tra ở các giai đoạn

| Giai đoạn | Việc cần ghi nhận hoặc xác minh |
| --- | --- |
| **Lập kế hoạch / pull request** | Những asset thay đổi, đường mã API mới, rủi ro ưu tiên, phạm vi rule SAST và đối tượng DAST dự kiến |
| **Chạy SAST** | Commit, công cụ, version/rule set, thành phần đã phân tích, log lỗi, file bị bỏ qua và đường dẫn finding |
| **Deploy staging** | Build ID và commit thực sự triển khai, feature flags, dependency, tài khoản/role, độ khác biệt so với production |
| **Chạy DAST** | URL đã truy cập, context, auth thành công hay thất bại, loại scan, giới hạn tác động, thời điểm và artifact |
| **Review kết quả** | Finding đã xác minh, false positive có bằng chứng, khoảng trống mới, loại trừ và risk ID liên quan |
| **Release gate** | Rủi ro chưa kiểm thử vượt ngưỡng có người đánh giá, phương án tiếp theo, phê duyệt hoặc từ chối có thể truy vết |
| **Sau phát hành** | Cập nhật khi có endpoint, tenant, role, dependency hoặc cách triển khai mới; đóng risk sau test bổ sung |

Một số kiểm tra tự động hữu ích:

1. Xác nhận report được tạo cho **đúng commit/build** thay vì lấy report cũ.
2. Kiểm tra scanner **thực sự phân tích/tiếp cận được** đối tượng dự kiến; nếu không, báo “coverage incomplete” riêng với “no vulnerability finding”.
3. Đưa các phần loại trừ và endpoint quan trọng chưa quan sát vào artifact, để người review nhìn thấy.
4. Liên kết risk ID và người phụ trách trong ticket, kiểm tra mốc review đã đến hạn.
5. Chặn hoặc yêu cầu phê duyệt cho những rủi ro thuộc điều kiện release gate do tổ chức quy định; ghi lại lý do của ngoại lệ.

Ví dụ pseudocode cho phần đánh giá phạm vi (không phụ thuộc sản phẩm CI):

~~~text
read expected_scope_for_release
read scanner_run_metadata_and_observed_coverage

if scanned_commit != deployed_commit:
    mark "SCOPE_MISMATCH"

for each required_coverage_item:
    if not supported_by_execution_evidence:
        record "UNTESTED" with owner, reason and next_action

for each exclusion:
    require reason, owner, approval_reference, review_date

publish:
    scanner_findings
    actual_vs_planned_coverage
    assumptions_and_exclusions
    unresolved_untested_risks

apply_release_policy_and_request_authorized_decision()
~~~

Mục đích là **không để pipeline báo xanh che đi vấn đề về độ bao phủ**. CI có thể hoàn tất đúng kỹ thuật nhưng vẫn thiếu một phép thử trọng yếu. Đặc biệt, chạy ZAP baseline/passive scan không tự động kiểm tra đầy đủ các tình huống cần active scan hoặc các luồng nghiệp vụ yêu cầu nhiều role.

### 8.2. Khi nào phải đánh giá lại?

Giả định, loại trừ và risk register phải được xem lại khi:

- Thêm endpoint, API method, workflow, chức năng upload, thanh toán hoặc tài nguyên nhạy cảm.
- Thay đổi role, mô hình phân quyền, ranh giới tenant hoặc cách xác thực.
- Thêm ngôn ngữ, framework, dependency, generated code hoặc đổi cấu hình Semgrep/CodeQL.
- Thay đổi cách đăng nhập ZAP, token test, context, dữ liệu hoặc môi trường.
- Đưa một phần test từ staging lên production, thay đổi WAF/RASP hay feature flags.
- Đến ngày hết hiệu lực loại trừ, phát hiện mới xuất hiện, hoặc có bằng chứng phủ định giả định cũ.

Khi đã hoàn thành phép thử bù, phải cập nhật **bằng chứng, trạng thái và tác động** của risk record. Nếu tìm được lỗ hổng thực sự, tạo hoặc liên kết finding; nếu phép thử đủ bằng chứng không phát hiện lỗi, ghi rõ điều kiện thực thi để đóng hoặc giảm ưu tiên rủi ro tương ứng. Không xóa lịch sử loại trừ cũ vì nó giải thích giới hạn của báo cáo trước đó.

## 9. Những lỗi phổ biến khi ghi phạm vi

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Viết “đã scan toàn bộ” chỉ vì pipeline hoàn thành | Người đọc tưởng các nhánh, endpoint và role đều đã được kiểm tra | Ghi planned scope và observed coverage riêng |
| Chỉ ghi “out of scope” không nêu nguyên nhân | Không biết do giới hạn pháp lý, kỹ thuật hay an toàn vận hành | Ghi asset/endpoint, lý do, owner, phê duyệt và ngày xem lại |
| Xem loại trừ như chấp nhận rủi ro | Bỏ qua quyết định của người có thẩm quyền | Tách exclusion record khỏi risk acceptance |
| Xem không có finding là không còn rủi ro | Khả năng bỏ sót do rule, quyền truy cập, test data, đường chạy | Báo kết luận trong phạm vi đã có bằng chứng |
| Ghi “staging giống production” khi chưa so sánh | Kết quả bị suy rộng sang môi trường có cấu hình khác | Ghi từng điều kiện tương đồng/khác biệt và chứng cứ |
| Tự động đánh giá mọi khoảng trống là “High vulnerability” | Sai bản chất vì chưa có bằng chứng lỗi | Ghi *untested risk*, độ bất định và ưu tiên kiểm thử tạm thời |
| Không cập nhật loại trừ sau thay đổi kiến trúc | Cảnh báo cũ tiếp tục bị bỏ qua dù bề mặt đã đổi | Thiết lập trigger review và hạn hiệu lực |
| Lưu session cookie/token trong log hoặc file phạm vi | Tăng nguy cơ lộ bí mật qua artifact CI | Chỉ lưu role/test ID, xóa/che bí mật, phân quyền và giới hạn lưu trữ |

## 10. Bài tập thực hành

### Tình huống A — Phân biệt ba khái niệm

Nhóm chạy ZAP trên staging. Nhóm cho rằng staging dùng cùng bản build production nhưng chưa xác minh; nhóm không quét API xóa tài khoản do có thể xóa dữ liệu; nhóm chưa có tài khoản admin nên không test được quyền truy cập bảng điều khiển quản trị.

**Yêu cầu:** xác định giả định, loại trừ và rủi ro chưa kiểm thử; viết một dòng risk register.

**Gợi ý:**

- Giả định: staging cùng build production, cần đối chiếu build/commit ID.
- Loại trừ: API xóa tài khoản khỏi hoạt động scan có thể thay đổi dữ liệu, kèm lý do và cách test thay thế trong sandbox.
- Rủi ro chưa kiểm thử: quyền quản trị có thể bị thực thi sai vì chưa kiểm tra với danh tính admin và non-admin; đặt người phụ trách cấp tài khoản và ngày test.

### Tình huống B — Đọc trạng thái pipeline

Semgrep báo 0 finding ở một package. Log cho thấy thư mục `generated/` bị bỏ qua; trong thư mục đó có mã tạo query SQL phục vụ API mới.

**Yêu cầu:** có thể tuyên bố API mới không có SQL injection không?

**Gợi ý:** không. Kết luận không finding chỉ có hiệu lực trên phần đã phân tích. Ghi loại trừ hoặc coverage gap đối với `generated/`, đánh giá nguyên nhân, điều chỉnh phạm vi quét nếu có thể hoặc bổ sung review/kiểm thử động. Chưa có bằng chứng khẳng định mã có lỗ hổng, nhưng cần risk record nếu phần chưa được kiểm tra có tác động đáng kể.

### Tình huống C — Triage kết quả DAST

ZAP kết thúc với exit code thành công, nhưng request log chỉ có trang `/login` và một số asset tĩnh. Người báo cáo ghi “không phát hiện lỗ hổng trong API người dùng”.

**Yêu cầu:** chỉnh lại kết luận và đề xuất bước tiếp theo.

**Gợi ý:** kết quả chỉ áp dụng cho nội dung mà scan đã tiếp cận; API sau đăng nhập hiện **chưa được kiểm thử**. Kiểm tra authentication context/session, dùng tài khoản test đúng role, cung cấp OpenAPI/endpoint trong phạm vi cho phép và chạy lại. Lưu thêm coverage report thực tế để không lặp lại nhầm lẫn.

### Tình huống D — Review release gate

Một release có hai risk chưa kiểm thử: quyền đọc hóa đơn chéo tenant (có thể lộ dữ liệu khách hàng) và phần giao diện thử nghiệm không chứa dữ liệu nhạy cảm (chưa có người dùng ngoài). Nhóm chỉ còn một buổi kiểm thử thủ công.

**Yêu cầu:** đề xuất thứ tự kiểm thử, nhưng không đưa ra kết luận có lỗ hổng khi chưa có bằng chứng.

**Gợi ý:** ưu tiên kiểm tra quyền hóa đơn do mức tác động và bề mặt dữ liệu nhạy cảm; ghi điều kiện môi trường, hai tài khoản tenant và kỳ vọng phân quyền. Phần giao diện thử nghiệm vẫn cần owner, thời hạn, điều kiện mở cho người dùng và cơ chế đánh giá lại. Nếu cần phát hành trước khi test bù, trình rủi ro cho người có thẩm quyền theo chính sách.

## 11. Checklist trước khi công bố báo cáo

- [ ] Tài sản, repository/URL, commit hoặc build và môi trường đều được định danh.
- [ ] Đã liệt kê kỹ thuật, công cụ, phiên bản/cấu hình, loại scan và mục tiêu kiểm thử.
- [ ] Đã phân biệt phạm vi dự kiến và phạm vi **thực sự** được phân tích hoặc truy cập.
- [ ] Các giả định trọng yếu có bằng chứng kiểm chứng, owner và thời điểm xem lại.
- [ ] Các phần loại trừ nêu ranh giới cụ thể, lý do, người phê duyệt và hạn hiệu lực.
- [ ] Khoảng trống có thể gây tác động đã được chuyển thành rủi ro chưa kiểm thử với bước tiếp và owner.
- [ ] Không diễn giải “0 finding”, “scanner pass” hoặc “not applicable” thành “an toàn tuyệt đối”.
- [ ] Đã phân biệt finding, false positive, coverage gap và accepted risk.
- [ ] Tài liệu và artifact không chứa mật khẩu, token, cookie hoặc dữ liệu thật không cần thiết.
- [ ] Kết luận phát hành ghi rõ điều kiện hiệu lực và người có thẩm quyền quyết định.

## Ghi nhớ

Một kết quả SAST/DAST chỉ đáng tin khi người đọc biết **đã kiểm tra điều gì, bằng cách nào, trong điều kiện nào và còn thiếu bằng chứng ở đâu**. Ghi giả định để kiểm chứng điều kiện của kết luận; ghi loại trừ để làm rõ ranh giới; ghi rủi ro chưa được kiểm thử để không bỏ quên tác động có thể xảy ra. Khi các bản ghi này được liên kết với Semgrep, CodeQL, ZAP, test thủ công và CI/CD, đội ngũ có thể đưa ra quyết định bảo mật **minh bạch, có trách nhiệm và có thể kiểm tra lại**.
