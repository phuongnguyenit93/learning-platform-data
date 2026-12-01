# DPIA khi cần – Đánh giá tác động bảo vệ dữ liệu ngay từ khâu thiết kế

**DPIA (Data Protection Impact Assessment)** là một quy trình có cấu trúc nhằm **mô tả hoạt động xử lý dữ liệu cá nhân, đánh giá tính cần thiết và tương xứng, xác định rủi ro đối với con người, lựa chọn biện pháp giảm rủi ro và ghi nhận quyết định trước khi xử lý được triển khai hoặc thay đổi đáng kể**. “**DPIA khi cần**” nhấn mạnh hai năng lực: biết **khi nào phải hoặc nên thực hiện DPIA** và biết **thực hiện đánh giá có ý nghĩa** thay vì lập một biểu mẫu hợp thức hóa thiết kế đã xong.

Ví dụ, một nền tảng thương mại điện tử muốn dùng dịch vụ OCR/AI bên ngoài để tự động đọc ảnh tài liệu trong ticket hỗ trợ, liên kết kết quả với lịch sử mua hàng và chấm điểm mức độ ưu tiên xử lý. Giải pháp có thể giúp giảm thời gian phản hồi nhưng cũng tạo thêm rủi ro: thu thập giấy tờ không cần thiết, gửi dữ liệu tới bên nhận mới, xử lý sai thông tin, tạo profile khó giải thích, hoặc giữ file scan trong log và dataset huấn luyện. Việc chỉ mã hóa truyền tải hoặc ký hợp đồng với nhà cung cấp **không đủ trả lời** những rủi ro ấy.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, DPIA là một cơ chế **privacy by design** để nối các quyết định kiểm kê, phân loại nhạy cảm, mục đích sử dụng và phạm vi chia sẻ với **tối thiểu hóa thu thập/xử lý/lưu trữ/truy cập, masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử** trong toàn bộ vòng đời.

> **Nguyên tắc quan trọng:** không phải mọi xử lý dữ liệu đều đương nhiên cần một DPIA đầy đủ theo mọi hệ thống pháp luật. Tuy nhiên, **mọi thay đổi có liên quan đến dữ liệu cá nhân nên được sàng lọc rủi ro theo quy trình của tổ chức**, và khi có nghĩa vụ pháp lý hoặc dấu hiệu rủi ro cao thì phải đưa vào quy trình đánh giá, phê duyệt và tham vấn thích hợp trước khi triển khai. Quy tắc pháp luật, tiêu chí bắt buộc, hồ sơ và thời hạn có thể khác theo khu vực pháp lý.

## 1. DPIA giải quyết điều gì mà checklist bảo mật chưa đủ?

Một security review thường hỏi: hệ thống có xác thực, mã hóa, phân quyền, chống xâm nhập và ghi log an toàn không? **DPIA hỏi rộng hơn:** có nên xử lý dữ liệu này không, dùng cho mục đích nào, ai bị ảnh hưởng, có thể đạt kết quả bằng ít dữ liệu hơn không, và ngay cả khi không bị hacker tấn công thì hoạt động xử lý vẫn có thể gây hại gì?

| Góc nhìn | Ví dụ câu hỏi | Vì sao cần |
| --- | --- | --- |
| **Mục đích và tính cần thiết** | Tại sao cần ảnh giấy tờ đầy đủ để xác định loại ticket? | Thu thập không cần thiết vẫn là vấn đề dù được mã hóa. |
| **Tương xứng** | Lợi ích của dự đoán tự động có tương xứng với việc liên kết hồ sơ chi tiết? | Xử lý quá sâu có thể gây xâm phạm quyền hoặc kỳ vọng chính đáng. |
| **Tác động đến con người** | Nếu model nhầm, ai bị chậm hỗ trợ, bị từ chối hay bị phân biệt? | Rủi ro không chỉ là lộ dữ liệu. |
| **Người nhận và quyền kiểm soát** | Nhà cung cấp OCR có giữ file hoặc dùng lại cho mục đích khác? | Chia sẻ làm thay đổi phạm vi và khả năng kiểm soát. |
| **Quyền, minh bạch và khả năng khắc phục** | Người dùng biết gì và có kênh chỉnh sửa/khiếu nại phù hợp không? | Tác động có thể kéo dài dù hạ tầng hoạt động bình thường. |
| **An ninh dữ liệu** | Ai có thể đọc plaintext, export, restore hoặc xem log? | Ngăn truy cập trái phép và sự cố rò rỉ. |
| **Vòng đời** | File thô, OCR text, embedding, log, backup bị giữ đến khi nào? | Dữ liệu tiếp tục gây rủi ro sau khi tác vụ kết thúc. |

DPIA có thể sử dụng kết quả threat modeling, security risk assessment, data classification, data mapping và privacy review. **Không nên đồng nhất DPIA với penetration test, checklist tuân thủ, biểu mẫu xin phép hay biên bản bảo mật của nhà cung cấp**: những đầu vào đó hỗ trợ nhưng không thay thế việc đánh giá tác động và quyết định xử lý.

## 2. Phân biệt DPIA screening và DPIA đầy đủ

**Screening** là bước sàng lọc ban đầu để xác định có nghĩa vụ hoặc mức rủi ro khiến phải làm DPIA hay không. **DPIA đầy đủ** là bước phân tích hoạt động xử lý, tác động, rủi ro, phương án giảm thiểu, mức rủi ro còn lại và quyết định.

| Bước | Mục tiêu | Đầu ra tối thiểu |
| --- | --- | --- |
| **DPIA screening** | Xác định yêu cầu pháp lý và dấu hiệu rủi ro; quyết định nhánh xử lý | Screening decision, lý do, owner, phiên bản, trigger review. |
| **Full DPIA** | Đánh giá tác động và rủi ro theo phạm vi xử lý cụ thể | Data flow, necessity/proportionality, risk register, mitigations, residual risk, phê duyệt. |
| **Privacy design review** | Kiểm tra thiết kế privacy của thay đổi chưa đạt ngưỡng full DPIA | Field/purpose/recipient decisions, security/privacy controls và bằng chứng. |
| **Operational monitoring** | Kiểm chứng biện pháp đã triển khai và các thay đổi rủi ro | Test results, incidents, data flow drift, trigger đánh giá lại. |

**Screening kết luận chưa cần DPIA không đồng nghĩa “không cần bảo vệ dữ liệu”.** Tài sản vẫn cần mục đích hợp lệ, classification, access control, retention, quyền của chủ thể, các chính sách khác và giám sát thay đổi.

Ngược lại, nếu luật áp dụng yêu cầu DPIA cho một hoạt động cụ thể, việc nhóm nội bộ đánh giá điểm rủi ro thấp **không tự loại bỏ nghĩa vụ đó**. Khi tiêu chí chưa rõ, phải chuyển người có thẩm quyền về privacy/pháp lý xem xét, không tự ý đánh dấu EXEMPT.

## 3. Khi nào cần xem xét DPIA?

Các tín hiệu thường khiến một tổ chức phải cân nhắc DPIA hoặc đánh giá sâu hơn gồm:

1. **Xử lý quy mô lớn hoặc có tác động rộng:** rất nhiều người, nhiều nguồn, thời gian dài hoặc dữ liệu tập trung vào một hồ sơ lớn.
2. **Dữ liệu đặc biệt nhạy cảm:** dữ liệu sức khỏe, sinh trắc, giấy tờ định danh, thông tin tài chính, bí mật xác thực hoặc những nhóm có nghĩa vụ bảo vệ riêng.
3. **Theo dõi có hệ thống:** quan sát liên tục hành vi, vị trí, hoạt động trực tuyến hoặc khu vực mà người liên quan có kỳ vọng về quyền riêng tư.
4. **Phân tích, chấm điểm, profiling hoặc quyết định tự động có ảnh hưởng đáng kể:** đánh giá uy tín, quyền tiếp cận dịch vụ, mức ưu tiên hoặc điều kiện áp dụng.
5. **Liên kết nhiều nguồn dữ liệu:** kết hợp lịch sử giao dịch, hỗ trợ, thiết bị, vị trí hoặc nguồn bên thứ ba để suy ra thuộc tính mới.
6. **Công nghệ và mô hình xử lý mới:** AI, nhận dạng hình ảnh/giọng nói, phân tích hành vi, cảm biến hoặc định danh có tác động chưa rõ.
7. **Người có khả năng dễ bị tổn thương:** trẻ em, người phụ thuộc hoặc nhóm khó từ chối/kiểm soát hoạt động xử lý.
8. **Mở rộng người nhận hoặc phạm vi:** chuyển raw data cho vendor, subprocessor, hệ thống AI hoặc địa điểm xử lý mới.
9. **Đổi mục đích hoặc thêm khả năng suy luận:** dữ liệu thu để giao hàng được tái dùng để dự đoán hành vi cá nhân.
10. **Lịch sử sự cố và rủi ro đã biết:** có bằng chứng lộ dữ liệu, sai nhãn, permission bypass, model bias hoặc yêu cầu xóa không hiệu quả.

**Danh sách là tín hiệu sàng lọc, không phải một bảng luật chung.** Chẳng hạn, dưới một số khuôn khổ như GDPR, việc xử lý **có khả năng dẫn đến rủi ro cao đối với quyền và tự do của cá nhân** là căn cứ quan trọng khi đánh giá nghĩa vụ DPIA; các tình huống và quy tắc cụ thể phải được đối chiếu với luật, hướng dẫn và danh mục của cơ quan có thẩm quyền áp dụng. Những khuôn khổ khác có thể có yêu cầu đánh giá tác động riêng, khác về phạm vi và hồ sơ.

### Không suy diễn từ một từ khóa

“Dùng AI” không tự chứng minh mọi hoạt động xử lý đều có cùng mức rủi ro. “Chỉ dùng dữ liệu INTERNAL” cũng không bảo đảm rủi ro thấp nếu kết quả có thể ảnh hưởng cá nhân. Hãy xem **dữ liệu thực, quy mô, mục đích, quyết định gây ảnh hưởng, bối cảnh và kiểm soát**.

## 4. Ma trận sàng lọc DPIA

Một screening form có thể có các cột **câu hỏi – bằng chứng – mức quan ngại – quyết định**, với ngưỡng và luật áp dụng do tổ chức phê duyệt.

| Câu hỏi screening | Tín hiệu cần đào sâu | Bằng chứng có thể dùng |
| --- | --- | --- |
| Có dữ liệu cá nhân hoặc dữ liệu có thể liên kết tới cá nhân? | Định danh trực tiếp hoặc gián tiếp, văn bản tự do, token ổn định | Data inventory, schema, sample được phép xem. |
| Có nhóm dữ liệu nhạy cảm hoặc nghĩa vụ riêng? | Giấy tờ, sức khỏe, sinh trắc, hồ sơ tài chính, secret | Data category và classification decision. |
| Có profiling, đánh giá hoặc quyết định tự động? | Chấm điểm, xếp hạng, phân luồng ảnh hưởng quyền lợi | Business rule, model card, decision flow. |
| Có giám sát liên tục hoặc kết hợp nguồn? | Hành vi, vị trí, cross-device, data matching | System diagram, event map, data lineage. |
| Có quy mô hoặc thời gian tiếp xúc lớn? | Nhiều cá nhân, rất nhiều bản ghi, giữ lâu | Số liệu phạm vi, retention rule và access map. |
| Có bên thứ ba/subprocessor mới? | Raw export, AI/OCR provider, SDK mới | Recipient register, vendor assessment. |
| Có người thuộc nhóm cần bảo vệ đặc biệt? | Trẻ em hoặc người khó thực hiện quyền | Product audience, accessibility/risk review. |
| Có thay đổi mục đích, recipient hoặc quyền truy cập? | Reuse, thêm marketing, mở dữ liệu cho nhiều nhóm | Purpose registry, policy diff. |
| Có dấu hiệu rủi ro cao chưa được xử lý? | Lỗi xóa, rò rỉ, under-classification, data misuse | Incident, audit, test results. |
| Luật/quy định có trigger riêng? | Hoạt động thuộc danh mục phải đánh giá | Legal/privacy determination có nguồn và phiên bản. |

**Kết quả screening nên thuộc một trong các nhánh có nghĩa rõ:**

- **DPIA_REQUIRED:** có nghĩa vụ hoặc rủi ro đáng kể theo tiêu chí được duyệt.
- **DPIA_RECOMMENDED:** luật chưa xác định bắt buộc nhưng rủi ro/phức tạp đủ để làm DPIA nhằm giảm bất định.
- **PRIVACY_REVIEW_SUFFICIENT:** có cơ sở ghi nhận rằng review khác đủ tại thời điểm này; lưu lý do và trigger.
- **PENDING_LEGAL_OR_PRIVACY_REVIEW:** chưa đủ chứng cứ, không tự tuyên bố miễn DPIA.
- **OUT_OF_SCOPE_WITH_REASON:** dự án không xử lý dữ liệu trong phạm vi đánh giá, với bằng chứng giải thích rõ.

Không tự gán một điểm tổng cố định để thay cho đánh giá nghĩa vụ pháp lý. Các tiêu chí định lượng nếu có phải được ban hành và kiểm chứng nội bộ.

## 5. Ví dụ hai trường hợp có kết luận sàng lọc khác nhau

| Tình huống | Phân tích | Quyết định minh họa |
| --- | --- | --- |
| Một dashboard nội bộ đếm số ticket theo tuần từ nguồn đã có, không thêm người nhận hoặc mục đích, không cấp raw access | Có thể đánh giá không phát sinh thay đổi rủi ro đáng kể, nhưng vẫn phải xem nhóm nhỏ, báo cáo cũ và policy | Screening + privacy review có ghi nhận; nghĩa vụ cụ thể vẫn cần đối chiếu. |
| Hệ thống phân tích nội dung ticket, ảnh giấy tờ, lịch sử giao dịch bằng AI của bên thứ ba và tự động giảm ưu tiên khiếu nại | Liên kết nguồn, dữ liệu nhạy cảm, bên nhận mới, quyết định ảnh hưởng người dùng, lưu prompt/OCR | Có nhiều tín hiệu nên thực hiện DPIA sâu và đánh giá nghĩa vụ pháp lý trước triển khai. |

Đây không phải quyết định pháp lý cho hai sản phẩm thật. Một dashboard tưởng vô hại có thể rủi ro nếu cho lọc đến một cá nhân; một ứng dụng AI có phạm vi khác có thể có đánh giá khác. **Mọi kết luận phải gắn vào dữ kiện và quy định của dự án**.

## 6. Luồng quyết định khi nào làm DPIA

~~~mermaid
flowchart TD
    A["Ý tưởng mới / thay đổi xử lý"] --> B["Ghi purpose, data categories, actors, recipient và flow"]
    B --> C{"Có dữ liệu trong phạm vi privacy review?"}
    C -->|Không, có bằng chứng| D["OUT_OF_SCOPE_WITH_REASON + review trigger"]
    C -->|Có hoặc chưa rõ| E["Screening theo nghĩa vụ và dấu hiệu rủi ro"]
    E --> F{"Có trigger pháp lý bắt buộc?"}
    F -->|Có| G["DPIA_REQUIRED"]
    F -->|Chưa rõ| H["PENDING_LEGAL_OR_PRIVACY_REVIEW"]
    F -->|Không được xác định| I{"Có khả năng rủi ro cao / bất định đáng kể?"}
    I -->|Có| G
    I -->|Có cơ sở chưa cần| J["Privacy review + ghi lý do không làm full DPIA"]
    G --> K["Full DPIA, giảm thiểu, đánh giá residual risk"]
    K --> L{"Rủi ro và nghĩa vụ đã được xử lý đủ?"}
    L -->|Chưa| M["Sửa thiết kế / dừng / chuyển thẩm quyền tham vấn"]
    L -->|Có| N["Approval gates + evidence + go-live checks"]
    J --> N
    N --> O["Monitoring và review khi có thay đổi"]
    O --> E
~~~

Sơ đồ là **quy trình tham khảo**, không tự gắn tiêu chí “rủi ro cao” vào một kết quả kỹ thuật. Với nghĩa vụ phải tham vấn cơ quan có thẩm quyền khi còn rủi ro cao chưa được giảm theo khuôn khổ áp dụng, tổ chức phải thực hiện theo quy trình đó; **không dùng sơ đồ để bỏ qua tham vấn hoặc thông báo bắt buộc**.

## 7. DPIA phải bắt đầu khi nào trong SDLC?

DPIA có hiệu quả nhất khi bắt đầu **trước khi khóa thiết kế, ký hợp đồng chia sẻ dữ liệu hoặc triển khai thu thập thật**, bởi giai đoạn này còn có thể chọn phương án ít dữ liệu hơn.

| Giai đoạn | Việc cần làm | Bằng chứng |
| --- | --- | --- |
| **Discovery / Product proposal** | Mô tả mục đích, nhóm người, lợi ích, nguồn và người nhận | Use case, screening sơ bộ, owner. |
| **Requirements** | Necessity test cho từng trường/hành động; xác định căn cứ và quyền | Field inventory, purpose mapping. |
| **Architecture/design** | Data flow, threat/privacy risks, lựa chọn raw vs aggregate, third-party scope | Diagram, risk register, options analysis. |
| **Procurement/integration** | Rà vendor, địa điểm, subprocessor, dữ liệu chuyển và điều khoản | Recipient record, assessment, approval. |
| **Development** | Thực thi API allowlist, masking, TTL, least privilege, xóa, audit | Code review, policy-as-code, schemas. |
| **Pre-release** | Kiểm thử hiệu lực, residual risk và quyết định phát hành | Test report, sign-off, exception register. |
| **Operation** | Kiểm chứng drift, log, thay đổi scope và thực thi retention/deletion | Monitoring, access review, audit. |
| **Change/decommission** | Sàng lọc lại khi đổi mục đích, model, dữ liệu, bên nhận hoặc dừng xử lý | Change log, updated DPIA, deletion evidence. |

**DPIA không phải bước viết sau khi sản phẩm đã hoàn tất**. Nếu chỉ đánh giá ở ngày go-live, phương án giảm dữ liệu có thể trở nên tốn kém và dễ bị bác bỏ vì tiến độ. Review sớm giúp thay đổi schema, chọn mô hình truy cập hoặc bỏ một chức năng không cần thiết trước khi phát sinh chi phí.

## 8. Phạm vi DPIA: đánh giá một hoạt động xử lý, không chỉ một service

Một DPIA cần mô tả **phạm vi hoạt động xử lý và vòng đời**, có thể trải qua nhiều service và nhà cung cấp. Chỉ vẽ database của service mới sẽ bỏ sót egress và bản sao.

### Câu hỏi xác định phạm vi

1. **Ai chịu tác động?** Khách hàng, người nhận hàng, nhân viên, người thứ ba được nhắc trong ticket.
2. **Tác vụ nào?** Thu thập, OCR, lưu, phân loại, suy luận, gợi ý, quyết định, chia sẻ và xóa.
3. **Dữ liệu nào?** Category, sensitivity, precision, free text, file scan, metadata, token, embedding.
4. **Nguồn nào?** Form, SoR, event, data warehouse, đối tác hoặc dữ liệu công khai.
5. **Người nhận nào?** Service nội bộ, reviewer, vendor AI, subprocessor, operator, export.
6. **Địa điểm và môi trường nào?** Production, staging, test, region xử lý, nơi backup và nơi có thể truy cập từ xa.
7. **Thời gian nào?** Trigger thu thập, thời gian dùng, retention, hold, quy trình xóa và restore.
8. **Quyền kiểm soát nào của cá nhân?** Thông báo, lựa chọn, truy cập, sửa sai, phản đối/khiếu nại và xử lý yêu cầu phù hợp.

### Ví dụ data-flow inventory

| Bước | Dữ liệu | Mục đích | Actor/recipient | Bản sao/phát sinh |
| --- | --- | --- | --- | --- |
| Upload ticket | Mã đơn, nội dung mô tả, file được phép tải | Hỗ trợ yêu cầu | Customer → support API | File staging, CDN/cache nếu có. |
| OCR | Đoạn ảnh hoặc file tài liệu được duyệt | Trích thông tin cần cho hỗ trợ | OCR service nội bộ/được duyệt | OCR text, thumbnail, job log. |
| Classification | Nội dung đã xử lý, finding metadata | Gắn nhãn/phân luồng | Classifier & policy service | Label decision, confidence, review queue. |
| Human review | Trích đoạn cần thiết và nội dung có quyền | Xác minh sai lệch/rủi ro | Reviewer được phân quyền | Audit, correction record. |
| AI analysis | Dữ liệu đã giảm trường trong phạm vi dùng AI được duyệt | Đề xuất loại yêu cầu | AI provider nếu được phép | Prompt, output, logs/cache của provider. |
| Delivery result | Ticket reference + suggestion | Hỗ trợ nhân viên, không tự quyết định nếu chưa duyệt | Support operator | UI cache, audit và feedback. |
| Retention/delete | Source + bản dẫn xuất và người nhận | Kết thúc mục đích/tuân thủ | SoR, consumers, vendors | Backup, export, test, exception report. |

Nếu một bước chưa rõ, ghi **UNKNOWN/PENDING_REVIEW** thay vì bỏ khỏi sơ đồ để khiến rủi ro trông thấp hơn.

## 9. Kiểm kê dữ liệu và phân loại trong DPIA

DPIA cần dùng **data category và sensitivity** như thông tin đầu vào, nhưng không được chỉ dựa vào nhãn của database. Một tài liệu FREE_TEXT có thể chứa giấy tờ, số điện thoại, token hoặc chi tiết sức khỏe mà schema không ghi nhận.

| Nhóm | Cần kiểm tra | Ví dụ quyết định |
| --- | --- | --- |
| **Direct identifiers** | Tên, email, điện thoại, số định danh | Có cần truyền cho AI provider không? |
| **Indirect identifiers** | orderRef, deviceId, IP, time/location | Dễ liên kết với người qua SoR hoặc nguồn ngoài không? |
| **Sensitive content** | Giấy tờ, sức khỏe, tài chính, sinh trắc | Có biện pháp/phạm vi đặc biệt theo policy và luật không? |
| **Secrets** | Token, OTP, mật khẩu, API key trong log/free text | Không đưa vào payload/telemetry; xử lý lộ bí mật khi cần. |
| **Derived data** | Score, category, vector, embedding, transcript | Có thể suy ra đặc tính hoặc quyết định ảnh hưởng cá nhân? |
| **Metadata** | Filename, uploader, createdAt, policyRef | Có thể nhận diện hoặc làm lộ quan hệ giữa các bên? |
| **Copies** | OCR text, thumbnail, cache, backup, training set | Có mục đích/retention/owner riêng không? |

Một nhãn như CONFIDENTIAL hoặc RESTRICTED thường giúp ưu tiên kiểm soát, nhưng **nguy cơ đến cá nhân còn phụ thuộc cách xử lý**: một hệ thống profiling không có rò rỉ dữ liệu vẫn có thể phân biệt đối xử hoặc tạo quyết định không phù hợp.

Với file không đọc được hoặc parser chỉ đọc một phần, không kết luận “không có dữ liệu nhạy cảm”. Phải làm rõ coverage, phương án review và trạng thái phân loại thận trọng.

## 10. Necessity và proportionality: hai câu hỏi khác nhau

**Necessity (tính cần thiết)** hỏi dữ liệu hoặc phương pháp xử lý có thực sự cần để đạt mục đích hợp lệ không. **Proportionality (tính tương xứng)** xem mức xâm nhập, độ chi tiết, thời hạn và phạm vi xử lý có hợp lý so với mục tiêu và những lựa chọn ít tác động hơn không.

### Bài kiểm tra necessity cho từng bước

1. Mục tiêu nghiệp vụ cụ thể, được mô tả không mơ hồ là gì?
2. Không có dữ liệu/trường này thì mục tiêu có thể đạt bằng cách khác không?
3. Có thể dùng **trạng thái, tham chiếu hoặc giá trị được xác thực** thay plaintext?
4. Có thể dùng **aggregation** thay raw records hoặc xử lý trên thiết bị/nguồn?
5. Có thể **giảm precision** (khu vực thay địa chỉ, tháng/năm thay ngày sinh) không?
6. Có thể **chỉ hỏi khi người dùng chọn nhánh** hoặc phát sinh nhu cầu không?
7. Có cần lưu dữ liệu gốc hay chỉ cần kết quả kiểm tra tạm thời?
8. Có cần bên thứ ba nhận dữ liệu hay có thể dùng API tác vụ hoặc giải pháp nội bộ?

### Bài kiểm tra proportionality

- Có xử lý nhiều người hơn số thực sự liên quan không?
- Có lấy lịch sử lâu hơn hoặc chi tiết hơn yêu cầu của chức năng không?
- Có công bố kết quả cho người nhận vượt nhu cầu biết không?
- Có sử dụng quyết định tự động ở tình huống cần review của con người không?
- Có thông báo và cơ chế sửa/khắc phục tương xứng với tác động không?
- Có thu dữ liệu của người thứ ba hoặc nhóm dễ bị tổn thương mà chưa xét ảnh hưởng?
- Có giải pháp thay thế ít tác động hơn với chất lượng chấp nhận được không?

Nếu không giải thích được vì sao cần giữ cả ảnh giấy tờ sau khi đã lấy trạng thái kiểm tra hợp lệ, không nên dùng mã hóa như lý do bỏ qua necessity test.

## 11. Phân tích các lựa chọn thiết kế thay thế

DPIA tốt cần cho thấy nhóm **đã so sánh phương án**, không chỉ lập danh sách kiểm soát cho phương án định làm.

| Phương án | Dữ liệu xử lý | Lợi ích | Hạn chế/rủi ro |
| --- | --- | --- | --- |
| **A. Gửi full ticket + attachment sang AI vendor** | Raw free text, ảnh, contact, lịch sử đơn | Dễ phát triển prototype | Chia sẻ rộng, bản sao tại vendor, khó kiểm soát secret và retention. |
| **B. Local classification + chỉ gửi đoạn đã giảm trường** | Chỉ text/field cần cho model | Giảm dữ liệu tới bên ngoài | Có thể mất thông tin ngữ cảnh, cần đánh giá chất lượng. |
| **C. Rule-based + human review cho nhóm rủi ro** | Metadata và mẫu được phân quyền | Dễ kiểm soát mục đích, giải thích quyết định | Tốn công reviewer, cần đào tạo và monitoring. |
| **D. Xử lý hoàn toàn trong vùng nội bộ** | Raw không rời hạ tầng được phép | Giảm một số bên nhận | Vẫn có rủi ro nội bộ, chi phí vận hành và lỗi model. |
| **E. Không xử lý ảnh không cần thiết** | Chỉ orderRef, reasonCode | Ít dữ liệu nhất cho tác vụ đơn giản | Không phục vụ được một số ca cần chứng từ. |

Không mặc định chọn phương án “ít dữ liệu nhất” nếu nó không thể đáp ứng nhiệm vụ cần thiết hoặc làm tăng nguy cơ an toàn khác. **Cần lý giải phương án cuối bằng mục đích, hiệu quả, rủi ro và điều kiện vận hành**.

## 12. Đánh giá rủi ro đến cá nhân, không chỉ rủi ro của tổ chức

Rủi ro DPIA nên xem **khả năng một tình huống gây hại cho cá nhân và mức nghiêm trọng nếu xảy ra**, xét cả tác động trực tiếp và gián tiếp. Không chỉ tính thiệt hại tài chính hoặc uy tín của doanh nghiệp.

| Nhóm tác động | Ví dụ |
| --- | --- |
| **Mất bí mật thông tin** | Ảnh giấy tờ, địa chỉ, số liên hệ, thông tin khiếu nại bị lộ. |
| **Mất quyền kiểm soát và bất ngờ về mục đích** | Dữ liệu giao hàng bị dùng để suy luận hành vi ngoài kỳ vọng hợp lý. |
| **Mất khả năng sửa sai** | Model gắn nhãn sai khiến yêu cầu bị ưu tiên thấp, không có kênh kháng nghị. |
| **Phân biệt đối xử/đối xử bất lợi** | Điểm số từ dữ liệu quá khứ gây hậu quả không công bằng cho nhóm cụ thể. |
| **Gây tổn hại tài chính/vật chất** | Thông tin liên hệ hoặc định danh bị lạm dụng để mạo danh. |
| **Theo dõi hoặc suy luận đời sống** | Kết hợp vị trí, thời gian và lịch sử mua hàng để lập profile. |
| **Tâm lý/xã hội/danh tiếng** | Nội dung nhạy cảm hoặc sự cố hỗ trợ bị tiết lộ. |
| **Chặn quyền tiếp cận dịch vụ** | Sai phân loại/định danh làm người dùng không được hỗ trợ kịp thời. |
| **Tác động kéo dài** | Bản sao ở vendor/backups tiếp tục được dùng sau khi purpose kết thúc. |

### Phân biệt threat, vulnerability và harm

- **Threat event:** tài khoản vendor bị lạm dụng, model phân loại sai, operator export nhầm, workflow dùng sai mục đích.
- **Vulnerability:** thiếu row authorization, log raw payload, không có review khi confidence thấp, không quản lý bản sao.
- **Harm:** người bị nhận diện, lộ giấy tờ, bị đối xử bất lợi, không thể sửa quyết định, mất kiểm soát dữ liệu.

Một rủi ro được mô tả tốt nên liên kết ba yếu tố. Ví dụ: “Vì adapter gửi customerMessage đầy đủ và provider giữ request log, khi provider log bị truy cập trái phép, nội dung khiếu nại và số điện thoại của người dùng có thể bị lộ”.

## 13. Thang đánh giá likelihood, severity và residual risk

Nhiều tổ chức dùng ma trận **khả năng xảy ra (likelihood)** và **mức độ tác động (severity)**. Đây là công cụ thảo luận, không phải công thức pháp lý chung. Nên mô tả tiêu chí và bằng chứng thay vì chỉ ghi một con số.

### Thang đánh giá minh họa

| Mức | Likelihood | Severity đến cá nhân |
| --- | --- | --- |
| **1 – Thấp** | Kịch bản khó xảy ra với kiến trúc và thực tế hiện tại, có bằng chứng kiểm soát | Bất tiện nhỏ, ảnh hưởng hạn chế và có thể khắc phục dễ. |
| **2 – Trung bình** | Có đường xảy ra thực tế, phụ thuộc điều kiện hoặc một số kiểm soát còn yếu | Ảnh hưởng đáng kể nhưng phạm vi/khả năng khắc phục còn tương đối rõ. |
| **3 – Cao** | Đã có sự cố tương tự, thiếu kiểm soát trọng yếu hoặc khả năng lạm dụng rõ | Tác động nghiêm trọng tới quyền, lợi ích hoặc an toàn của cá nhân. |

Ví dụ **risk score nội bộ** có thể biểu diễn bằng likelihood × severity để tiện phân loại backlog, nhưng **không dùng điểm nhỏ để tự động bỏ qua một tác động nghiêm trọng** hoặc gạt bỏ nghĩa vụ DPIA. Sự cố hiếm nhưng rất nghiêm trọng vẫn có thể cần quyết định cấp cao.

### Inherent risk và residual risk

- **Inherent risk:** rủi ro của thiết kế nếu chưa tính các biện pháp dự kiến.
- **Control effectiveness:** bằng chứng biện pháp được thiết kế và vận hành đúng.
- **Residual risk:** rủi ro còn lại sau những biện pháp đã được xác minh, không chỉ sau khi nhóm cam kết “sẽ thêm mã hóa”.

Phải phân biệt **control planned**, **implemented**, **tested** và **operationally verified**. Một ticket “sẽ xóa log sau 30 ngày” không được coi là đã giảm rủi ro nếu chưa có cấu hình, job, kết quả kiểm tra và owner.

## 14. Ví dụ risk register cho dự án OCR/AI hỗ trợ khách hàng

| ID | Tình huống rủi ro | Harm đến cá nhân | Kiểm soát đề xuất | Bằng chứng cần | Residual status |
| --- | --- | --- | --- | --- | --- |
| R1 | Form upload thu ảnh giấy tờ dù ticket giao chậm không cần | Thu thập dữ liệu nhạy cảm vượt mục đích | Chỉ bật upload có điều kiện; form allowlist | Test nhánh form và API reject | PENDING_TEST |
| R2 | OCR vendor nhận toàn bộ file chứa contact/secret | Lộ hoặc reuse nội dung cá nhân | Chỉ gửi đoạn cần, redaction, scope hợp đồng | Egress payload test, recipient review | PENDING_REVIEW |
| R3 | Model gắn priority thấp sai cho một nhóm | Chậm hỗ trợ, đối xử bất lợi | Human review, kiểm thử theo nhóm, appeal | Quality metrics, escalation tests | PENDING_TEST |
| R4 | Debug log lưu request body và OCR text | Truy cập trái phép/giữ lâu nội dung nhạy cảm | Structured logging, deny raw payload, TTL | Log sampling hợp lệ, policy | PENDING_TEST |
| R5 | Dataset đánh giá copy production không kiểm soát | Rò rỉ/giữ dữ liệu ngoài mục đích | Synthetic data, approval, access, retention | Data map, inventory, cleanup test | PENDING_REVIEW |
| R6 | Khi xóa ticket, OCR text/embedding vẫn ở cache hoặc vendor | Dữ liệu tiếp tục tồn tại và sử dụng ngoài mục đích | Lineage, delete propagation, evidence | Reconciliation theo đích | PENDING_TEST |
| R7 | UI che thông tin nhưng service trả plaintext đầy đủ | Người không có nhu cầu xem dữ liệu gốc | API field filtering, masked view server-side | Authorization/response test | PENDING_TEST |

Các trạng thái trên là ví dụ **chưa kết luận residual risk đã chấp nhận**. Nhóm triển khai phải chấm mức rủi ro theo phương pháp đã duyệt, kiểm chứng control và quyết định có thể tiếp tục hay phải đổi phương án. Không đánh dấu LOW chỉ vì checklist có cột “mitigation”.

## 15. Privacy controls theo từng giai đoạn vòng đời

| Giai đoạn | Câu hỏi trong DPIA | Biện pháp có thể chọn |
| --- | --- | --- |
| **Thu thập** | Có hỏi những trường không phục vụ purpose? | Form field necessity, conditional collection, giảm precision. |
| **Tiền xử lý** | Có ghi bản thô không cần vào staging/OCR? | Filter, redaction tại nguồn, TTL và cleanup. |
| **Phân loại** | Nhãn có phản ánh nội dung free text và file thực? | Classifier + rule + reviewer, coverage khi không đọc được. |
| **Sử dụng/ra quyết định** | Có thể gây sai sót hoặc tác động đáng kể tới người dùng? | Human oversight, đánh giá chất lượng và kênh khắc phục. |
| **API/truy cập** | Ai đọc plaintext, field nào và vì sao? | Field/row authorization, tokenization, delegated action. |
| **Chia sẻ** | Đối tác nhận đúng bản ghi, trường và thời gian? | Recipient scope, egress allowlist, aggregate khi đủ mục đích. |
| **Logging/monitoring** | Log có tạo bản sao mới? | Structured metadata, redaction, thời hạn và quyền hạn chế. |
| **Cache/queue/index** | Dữ liệu đã xử lý có xuất hiện ở đích không kiểm kê? | TTL, minimization, invalidation, DLQ cleanup, lineage. |
| **Huấn luyện/kiểm thử** | Có dùng dữ liệu thật ngoài mục đích? | Synthetic/approved samples, ngăn production dumps, retention. |
| **Archive/backup** | Có giữ lâu hoặc restore trái trạng thái hiện hành? | Record class, hold, backup lifecycle, reapply deletion. |
| **Retention/xóa** | Có biết khi nào mục đích kết thúc và ai xác nhận xóa? | Trigger, job, idempotency, vendor attestations, reconciliation. |

**Không biện pháp đơn lẻ nào thay thế một DPIA.** Token hóa mà vẫn dùng mã cố định để ghép profile đa mục đích có thể làm rủi ro theo dõi tăng. Mã hóa toàn bộ dữ liệu nhưng giữ vô hạn vẫn không tự đáp ứng tối thiểu hóa. Aggregate theo nhóm một người cũng không tự thành dữ liệu vô danh.

## 16. Quyền của chủ thể dữ liệu và minh bạch

DPIA cần xem cá nhân có hiểu việc xử lý và có khả năng thực hiện quyền phù hợp với khuôn khổ áp dụng hay không.

| Chủ đề | Câu hỏi thiết kế |
| --- | --- |
| **Minh bạch** | Người dùng được biết dữ liệu nào được dùng và vì sao, có AI/vendor hay không theo yêu cầu áp dụng? |
| **Access** | Có cách truy xuất dữ liệu và các quyết định liên quan khi có yêu cầu hợp lệ? |
| **Correction** | Nếu OCR/model ghi sai thông tin, ai sửa ở SoR, index, output và các bản sao? |
| **Deletion** | Yêu cầu hợp lệ có được đánh giá và xử lý ở nguồn, dẫn xuất, vendor và backup? |
| **Objection/choice** | Có cơ chế lựa chọn hoặc phản đối khi pháp luật/quy trình cho phép? |
| **Human intervention/appeal** | Quyết định tự động có ảnh hưởng lớn có đường xem xét bởi người có thẩm quyền không? |
| **Contact point** | Có kênh hỗ trợ privacy, SLA nội bộ và owner rõ? |
| **Auditability** | Có thể giải thích xử lý theo purpose, policy và model version, không tái tạo raw payload? |

Không khẳng định tất cả các quyền áp dụng với cùng phạm vi, điều kiện và thời hạn ở mọi khu vực. Phải đánh giá luật, loại dữ liệu, quan hệ giữa các bên và ngoại lệ hợp lệ. **Biện pháp kỹ thuật nên hỗ trợ thực thi quyết định pháp lý**, không tự xác định quyền của cá nhân từ một cờ config.

## 17. Đánh giá third-party và chuyển dữ liệu trong DPIA

Nếu có bên ngoài xử lý dữ liệu, đánh giá không dừng ở việc ký hợp đồng bảo mật. Cần xét **người nhận thực tế, mục đích, địa điểm, thời hạn và khả năng dùng dữ liệu tiếp**.

### Bộ câu hỏi tối thiểu

1. Vendor cần **raw data hay chỉ một tập trường/đoạn/aggregate**?
2. Có thể cung cấp **task API** hoặc token thay vì giá trị gốc không?
3. Vendor có nhận dữ liệu qua **SDK, debugging, telemetry hoặc subprocessor** mà sơ đồ chính chưa thể hiện?
4. Có tái sử dụng để cải tiến dịch vụ, phân tích hoặc huấn luyện mô hình không; điều kiện nào cho phép/cấm?
5. Dữ liệu ở những vùng nào, ai có quyền truy cập từ xa và thay đổi địa điểm có cần review?
6. Có quy trình **delete/return**, backup expiry, restore và evidence không?
7. Có quyền audit, thông báo sự cố và quản trị thay đổi subcontractor phù hợp không?
8. Khi hết hợp đồng hoặc khi yêu cầu cá nhân hợp lệ, dữ liệu đã chia sẻ được xử lý thế nào?

**Rủi ro đến từ chuỗi xử lý, không chỉ từ tên vendor chính.** Nếu đối tác A thuê B để OCR và C để lưu log, DPIA cần nhận diện dòng dữ liệu đi qua B/C theo mức độ cần thiết và thẩm quyền quản trị.

Các yêu cầu về transfer hoặc đánh giá riêng theo quốc gia/vùng phải được xem xét theo quy định áp dụng. **Không đưa ra kết luận rằng mọi giao dịch xuyên biên giới đều bị cấm hoặc đều được phép** khi chưa xác định luật và hoàn cảnh.

## 18. AI/ML và automated decisions: những rủi ro thường bị bỏ sót

Với AI hoặc mô hình tự động, cần bổ sung các câu hỏi ngoài bảo mật truyền thống.

| Vấn đề | Tình huống | Cách đánh giá |
| --- | --- | --- |
| **Input creep** | Đưa toàn bộ lịch sử khách hàng vào prompt để “tăng chất lượng” | So sánh chất lượng khi chỉ cung cấp trường thực sự cần. |
| **Unexpected inference** | Model suy ra thuộc tính nhạy cảm từ dữ liệu gián tiếp | Kiểm tra đầu ra/feature, mục đích và người nhận. |
| **Bias và chất lượng** | Một nhóm nhận kết quả phân loại kém hơn | Đánh giá theo nhóm có cơ sở, hướng khắc phục và oversight. |
| **Non-deterministic errors** | Cùng đầu vào có thể tạo gợi ý khác hoặc sai | Không coi gợi ý là ground truth; kiểm tra, human review. |
| **Prompt injection/data exfiltration** | Tài liệu gửi lên chứa chỉ thị độc hại | Treat content as untrusted, giới hạn tools/egress, test. |
| **Training reuse** | Prompt hoặc ticket được lưu để huấn luyện ngoài purpose | Đánh giá điều khoản, cấu hình, retention và data map. |
| **Embeddings/derived outputs** | Vector hoặc summary vẫn liên kết cá nhân | Classification và retention riêng, không tự coi là anonymous. |
| **Model drift** | Đầu vào mới làm under-classification hoặc sai quyết định | Giám sát coverage, ground truth, risk triggers, fallback. |
| **Explainability** | Người dùng không hiểu vì sao bị xếp ưu tiên thấp | Decision record, thông tin phù hợp và đường review. |

Nếu mô hình chỉ đưa ra **gợi ý** nhưng nhân viên luôn chấp nhận mặc định mà không có khả năng xem xét thực chất, phải đánh giá ảnh hưởng thực tế của quy trình, không chỉ dựa vào nhãn “human-in-the-loop” trong tài liệu.

## 19. DPIA governance: ai làm, ai duyệt, ai chịu trách nhiệm?

DPIA cần có **owner và trách nhiệm thực tế**, không phải một file không có người theo dõi.

| Vai trò minh họa | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Định nghĩa mục đích, giá trị, tác động người dùng, quyết định phạm vi tính năng. |
| **Data owner** | Xác nhận dữ liệu nào cần, SoR, category, sensitivity, retention và quyền chia sẻ. |
| **Engineering/Architecture** | Mô tả luồng xử lý, bản sao, khả năng xóa, control thiết kế và test. |
| **Security** | Threat model, access, secrets, encryption, logging, incident và kiểm chứng kiểm soát. |
| **Privacy/DPO hoặc chức năng tương đương** | Tư vấn sàng lọc, rủi ro quyền riêng tư, nghĩa vụ và review DPIA. |
| **Legal/Compliance** | Xác định khuôn khổ áp dụng, căn cứ, các nghĩa vụ và tham vấn cần thiết. |
| **Vendor/Procurement owner** | Điều khoản xử lý, subprocessors, địa điểm, retention và bằng chứng bên nhận. |
| **Reviewer/decision authority** | Đánh giá residual risk, phê duyệt điều kiện hoặc yêu cầu sửa/dừng. |
| **Operations** | Giám sát control sau go-live, xử lý sự cố, drift, quyền và vòng đời. |

**Vai trò pháp lý chính thức** (chẳng hạn DPO, controller, processor hoặc bộ phận quản lý) tùy quy định áp dụng và tổ chức. Không suy từ tên chức danh trong bảng mà kết luận ai được phép chấp nhận rủi ro hoặc thay trách nhiệm của bên có nghĩa vụ.

### Ý kiến người bị tác động

Khi phù hợp và có cơ sở, cần thu thập góc nhìn của nhóm người bị ảnh hưởng hoặc đại diện, chẳng hạn liệu người dùng có hiểu tính năng, có thể phản hồi hay bị tác động ngoài dự kiến không. Việc tham vấn này phải an toàn và không tạo thêm thu thập dữ liệu vượt mục đích.

## 20. Phê duyệt rủi ro còn lại và quyết định go/no-go

Một DPIA đầy đủ không nên kết thúc bằng nhãn “DONE” nếu vẫn còn rủi ro đáng kể và control chưa được kiểm chứng. Cần ghi **residual risk**, quyết định, người chịu trách nhiệm và điều kiện vận hành.

| Quyết định minh họa | Điều kiện | Hành động |
| --- | --- | --- |
| **APPROVE_WITH_CONTROLS** | Các biện pháp đã được triển khai/kiểm thử, rủi ro trong ngưỡng có thẩm quyền | Cho triển khai trong phạm vi và theo dõi. |
| **APPROVE_LIMITED_PILOT** | Cần kiểm chứng với phạm vi hẹp, không được vượt rào chắn bắt buộc | Giới hạn users/data/recipient và có tiêu chí dừng. |
| **REWORK_REQUIRED** | Còn cơ hội giảm dữ liệu hoặc control quan trọng chưa đủ | Sửa thiết kế, cập nhật DPIA, test lại. |
| **ESCALATE_FOR_ADVICE** | Rủi ro hoặc nghĩa vụ không rõ, vượt thẩm quyền nhóm | Tham vấn privacy/legal/security và cấp quyết định phù hợp. |
| **NO_GO** | Rủi ro không thể giảm về mức chấp nhận hoặc không có cơ sở xử lý | Không triển khai phạm vi đề xuất. |

Trong những khuôn khổ yêu cầu **tham vấn cơ quan quản lý trước khi bắt đầu xử lý khi còn rủi ro cao chưa được giảm**, nhóm phải thực hiện quy trình đó trước triển khai. **“Risk accepted” nội bộ không thay thế nghĩa vụ theo luật**.

Go-live gate có thể yêu cầu: DPIA version/decision, egress schema tests, access review, retention/delete test, vendor agreement refs, human oversight, incident runbook và owner giám sát. Nếu không thỏa điều kiện, không đánh dấu completed chỉ vì đã có file tài liệu.

## 21. DPIA metadata và risk register mẫu bằng YAML

Ví dụ dưới đây là **artifact minh họa**, không phải format pháp lý hoặc cấu hình bắt buộc cho bất cứ cơ quan nào. Những giá trị về policy, thẩm quyền và assessment phải do tổ chức xác minh.

~~~yaml
privacyImpactAssessment:
  assessmentId: DPIA_SUPPORT_OCR_ROUTING
  version: "1.0"
  title: "OCR và hỗ trợ phân loại ticket"
  ownerRole: support_product_owner
  privacyReviewerRole: privacy_governance
  securityReviewerRole: security_architecture
  status: IN_ASSESSMENT

  screening:
    decision: DPIA_REQUIRED
    screeningReasonRefs:
      - THIRD_PARTY_CONTENT_PROCESSING
      - DOCUMENTS_MAY_CONTAIN_SENSITIVE_DATA
      - AUTOMATED_ROUTING_POTENTIAL_IMPACT
    legalApplicabilityReviewRef: PRIVACY_LEGAL_REVIEW_019
    decisionOwnerRef: PRIVACY_OWNER_APPROVAL_PENDING

  processing:
    purposeRefs:
      - SUPPORT_ISSUE_ROUTING
    sourceRefs:
      - support-ticket-service
      - approved-attachment-store
    subjectGroups:
      - customers
      - third_parties_mentioned_in_tickets
    dataCategoryRefs:
      - TRANSACTION_DATA
      - FREE_TEXT
      - DOCUMENT_ATTACHMENT
      - CONTACT_DATA
    labelVocabularyRef: DATA_LABELS@2.0
    classificationRef: SUPPORT_TICKET_CLASSIFICATION
    dataFlowRef: SUPPORT_OCR_DATA_MAP
    recipientRegisterRef: APPROVED_OCR_RECIPIENTS

  minimization:
    formNecessityReviewRef: SUPPORT_UPLOAD_FIELD_REVIEW
    sourceProjectionRef: SUPPORT_AI_INPUT_ALLOWLIST
    conditionalUploadRequired: true
    excludeUnrelatedAttachments: true
    rawPayloadLoggingAllowed: false
    aggregateOnlyReporting: true

  lifecycle:
    sourceRetentionPolicyRef: SUPPORT_RECORD_RETENTION
    stagingRetentionPolicyRef: OCR_TEMP_PROCESSING_TTL
    vendorRetentionReviewRef: OCR_VENDOR_DATA_LIFECYCLE
    copyLineageRef: SUPPORT_OCR_DERIVED_COPIES
    deletePropagationPolicyRef: SUPPORT_ATTACHMENT_DISPOSITION
    backupRestorePolicyRef: SUPPORT_RESTORE_RECONCILIATION

  riskRegister:
    - riskId: R1
      event: UNNECESSARY_ID_DOCUMENT_UPLOADED
      harm: UNNECESSARY_SENSITIVE_DATA_EXPOSURE
      mitigationRefs:
        - UPLOAD_CONDITIONAL_UI
        - BACKEND_FILE_POLICY
      controlState: PENDING_TEST
      residualRiskState: NOT_YET_ASSESSED
    - riskId: R2
      event: VENDOR_LOG_STORES_RAW_OCR_TEXT
      harm: SENSITIVE_CONTENT_RETAINED_OUTSIDE_SCOPE
      mitigationRefs:
        - VENDOR_FIELD_MINIMIZATION
        - NO_RAW_PAYLOAD_LOGGING
        - DELETE_EVIDENCE_PROCESS
      controlState: PENDING_VENDOR_REVIEW
      residualRiskState: NOT_YET_ASSESSED

  decision:
    gate: NO_GO_UNTIL_REVIEW_COMPLETE
    requiredEvidenceRefs:
      - EGRESS_FIELD_SCOPE_TEST
      - RETENTION_AND_DELETE_TEST
      - MODEL_QUALITY_AND_HUMAN_REVIEW_TEST
      - THIRD_PARTY_SCOPE_APPROVAL
    changeTriggers:
      - new_processing_purpose
      - new_data_category
      - new_recipient_or_subprocessor
      - ai_model_or_decision_logic_changed
      - retention_or_location_changed
      - serious_incident_or_control_failure
~~~

**Ý nghĩa quan trọng:** có screeningReasonRef không đồng nghĩa hệ thống tự động kết luận nghĩa vụ theo luật; legalApplicabilityReviewRef phải tham chiếu một quyết định đã được xác minh. Tương tự, việc YAML ghi controlState=PENDING_TEST không được xem là biện pháp đã hoạt động.

## 22. Mã giả gating DPIA trong quy trình thay đổi sản phẩm

~~~text
function assessPrivacyChange(changeRef, trustedActor):
    assertAuthorizedProjectOwner(trustedActor, changeRef)
    change = trustedChangeRegistry.load(changeRef)

    processing = trustedDataInventory.describe(
        sources = change.sourceRefs,
        fields = change.changedFields,
        purposes = change.proposedPurposes,
        recipients = change.proposedRecipients,
        operations = change.processingOperations
    )

    screening = approvedDpiaScreeningPolicy.evaluate(
        processing,
        legalDeterminations = trustedLegalRegistry.getApplicableReviews(change)
    )

    if screening.result == "PENDING_REVIEW":
        blockUnapprovedProcessingChange(changeRef)
        notifyPrivacyOwnerWithMetadata(changeRef, screening.reasonRefs)
        return "WAITING_FOR_REVIEW"

    if screening.result == "DPIA_REQUIRED":
        dpia = trustedDpiaRegistry.getCurrentAssessment(changeRef)
        if dpia is null or dpia.status != "APPROVED_FOR_SCOPE":
            blockUnapprovedProcessingChange(changeRef)
            return "DPIA_GATE_NOT_SATISFIED"
        if not dpia.scopeCovers(processing):
            blockUnapprovedProcessingChange(changeRef)
            return "DPIA_SCOPE_CHANGED"
        if not allMandatoryControlsVerified(dpia.controlEvidenceRefs):
            blockUnapprovedProcessingChange(changeRef)
            return "CONTROLS_NOT_VERIFIED"
        if dpia.requiresExternalConsultation and not dpia.consultationCompleted:
            blockUnapprovedProcessingChange(changeRef)
            return "CONSULTATION_PENDING"

    assertDataUsePoliciesApproved(processing)
    assertEgressAndAccessPoliciesDeployed(processing)
    recordAuditWithoutSensitivePayload(
        changeRef, screening.reference, "RELEASE_GATE_EVALUATED"
    )
    return "MAY_PROCEED_TO_OTHER_RELEASE_GATES"
~~~

Mã giả cho thấy **DPIA là một release gate liên kết với bằng chứng**, không phải bộ máy tự xác định luật hoặc tự ký phê duyệt. Một kết quả MAY_PROCEED_TO_OTHER_RELEASE_GATES cũng **không thay thế** các bước kiểm tra bảo mật, pháp lý, nghiệp vụ hay vận hành khác.

Không ghi mẫu dữ liệu thật, nội dung ticket hoặc hồ sơ người dùng vào audit để chứng minh screening; dùng assetRef, decisionRef, policy version và trạng thái được kiểm soát.

## 23. DPIA và thay đổi: khi nào cần đánh giá lại?

DPIA không “có hiệu lực mãi mãi” nếu hệ thống, người nhận hoặc mục đích đã thay đổi.

| Thay đổi | Vì sao ảnh hưởng DPIA | Hướng xử lý |
| --- | --- | --- |
| Thêm trường form | Có thể tăng dữ liệu thu, độ nhạy cảm hoặc số chủ thể | Necessity test, classification, cập nhật screening. |
| Thêm use case/reuse | Dữ liệu được dùng cho mục đích mới | Review purpose, căn cứ, quyền và rủi ro. |
| Thay AI model/decision logic | Chất lượng, feature hoặc tác động quyết định đổi | Test model risk, human oversight, đánh giá lại harm. |
| Thêm vendor/subprocessor | Có người nhận và đường retention mới | Third-party scope, location, lifecycle review. |
| Mở quyền raw/export | Tăng người có khả năng đọc dữ liệu gốc | Access review, egress tests và residual risk. |
| Mở rộng quy mô/nhóm người | Người dễ bị tổn thương hoặc số lượng tăng | Reevaluate screening và scale assumptions. |
| Tăng retention | Dữ liệu tồn tại lâu và thêm bản sao | Purpose/obligation review, xóa/backup impact. |
| Phát hiện incident/drift | Control không còn hiệu lực như giả định | Điều tra, sửa kiểm soát và cập nhật DPIA. |
| Khôi phục backup hoặc chuyển nơi xử lý | Có thể tái xuất dữ liệu/địa điểm mới | Restore/transfer review và evidence. |
| Hết mục đích hoặc dừng hệ thống | Cần xử lý SoR, archive, provider, test copies | Disposition plan, owner và đối soát. |

Cần version hóa **assessment, data flow, policy, model, recipient và quyết định phê duyệt** riêng. Một thay đổi nhỏ về mã nguồn nhưng mở thêm field trong event có thể là thay đổi privacy đáng kể.

### Lịch review

Ngoài thay đổi sự kiện, có thể áp dụng kỳ rà soát theo mức rủi ro và quy định nội bộ. Tuy nhiên không nên tuyên bố một khoảng thời gian bắt buộc cho mọi DPIA nếu chưa đối chiếu luật và policy. Một review định kỳ chỉ có ý nghĩa khi kiểm tra **assumptions và bằng chứng mới**, không chỉ cập nhật ngày trên tài liệu.

## 24. Kiểm thử biện pháp giảm rủi ro trong DPIA

| Kịch bản kiểm thử | Bằng chứng mong đợi |
| --- | --- |
| **Form không cần ảnh giấy tờ** | UI không hiển thị/upload ở nhánh thường; API từ chối payload ngoài schema. |
| **Người dùng dán token giả vào mô tả** | Token không bị in vào log/SDK, có quy trình xử lý nội dung bất ngờ. |
| **Tài liệu scan không OCR được** | Không tự hạ sensitivity; PENDING_REVIEW/fallback phù hợp. |
| **AI vendor nhận request** | Chỉ trường/đoạn được duyệt, không chứa lịch sử và định danh thừa. |
| **Vendor lỗi hoặc timeout** | Không fallback sang raw logging, không mở quyền cho service khác. |
| **Model phân loại sai nhóm nhạy cảm** | Human review, escalation và metric theo phân khúc được thực thi. |
| **Decision ảnh hưởng người dùng** | Có kênh kiểm tra, sửa sai và giải quyết khiếu nại phù hợp. |
| **Cross-tenant request** | Không đọc ticket/file của tài khoản khác. |
| **Client sửa purposeRef hoặc classification** | Không làm thay đổi quyền hay nới handling policy. |
| **Admin export hàng loạt** | Có scope/approval, audit metadata và tránh payload không cần. |
| **Bật session replay/error tracker** | Không thu form input, file, request body nhạy cảm trái scope. |
| **Ticket đóng/hết retention** | Job xử lý nguồn, OCR text, cache, index, test sample và người nhận. |
| **Legal hold áp dụng một phần** | Chỉ giữ đúng phạm vi, quyền giới hạn, review date rõ. |
| **Restore backup cũ** | Không phục hồi trái phép bản đã xóa, quyền cũ hoặc model/policy lỗi thời. |
| **Partner/subprocessor mới** | Gate yêu cầu review scope trước khi egress được mở. |
| **Policy/model version mới** | Re-screen khi cần, không tự nhận approval của phiên bản cũ. |
| **DPIA chưa phê duyệt** | Release gate chặn hoạt động xử lý thuộc phạm vi bắt buộc. |

Không dùng dữ liệu cá nhân thật không cần thiết để tạo bằng chứng kiểm thử. Ưu tiên **synthetic data, token giả và mẫu đã được phê duyệt**, có quyền, thời hạn và cleanup riêng nếu bắt buộc dùng dữ liệu nhạy cảm.

## 25. Đo lường DPIA có hiệu lực hay chỉ là thủ tục

Không nên dùng **số DPIA đã hoàn thành** làm thước đo chính. Chỉ số quan trọng hơn là DPIA có dẫn đến thiết kế giảm rủi ro thực và các cam kết được vận hành hay không.

| Metric | Ý nghĩa |
| --- | --- |
| **Screening coverage** | Tỷ lệ dự án/thay đổi có quyết định sàng lọc và reasonRef. |
| **Late DPIA rate** | Số DPIA bắt đầu khi đã go-live hoặc sau khi ký chia sẻ dữ liệu. |
| **Unresolved high risks** | Tình huống rủi ro cao chưa được giảm/đánh giá đủ. |
| **Control evidence completion** | Tỷ lệ biện pháp trọng yếu được test, không chỉ khai báo. |
| **Raw-field reduction** | Số trường nhạy cảm đã bỏ khỏi form, event, API, vendor payload. |
| **Third-party scope drift** | Số field/recipient/subprocessor mới chưa có review. |
| **Access minimization** | Số service/người có quyền plaintext/raw sau triển khai. |
| **Retention/deletion effectiveness** | Số bản sao quá hạn, job failed, vendor chưa xác minh. |
| **Data subject issue trends** | Sai sót, phản hồi/khiếu nại và thời gian khắc phục phù hợp. |
| **Incident-driven updates** | Các phát hiện mới có dẫn tới cập nhật risk register và control? |
| **Reassessment trigger handling** | Thay đổi model, mục đích hoặc dữ liệu được xử lý trước khi deploy? |

Không thu thêm dữ liệu cá nhân chỉ để tính metric DPIA. Đo chủ yếu bằng metadata được phân quyền: assetRef, policyRef, trạng thái biện pháp, số lượng, thời điểm và đối tượng kiểm tra; vẫn cần đánh giá khả năng liên kết của metadata đó.

## 26. Bài tập tình huống: DPIA cho tính năng hỗ trợ khách hàng bằng AI

Một hệ thống thương mại điện tử dự kiến triển khai:

~~~text
customer-support-form:
  orderRef, issueType, customerMessage
  optional upload: image/PDF

support-service:
  orderRef, accountRef, ticketText, attachmentRefs, ticketStatus

new-pipeline:
  1. OCR toàn bộ attachment
  2. Gửi OCR text và lịch sử giao dịch 12 tháng tới AI vendor
  3. Model đề xuất category và priorityScore
  4. Tự động đưa ticket có priorityScore thấp xuống cuối hàng chờ
  5. Ghi toàn bộ prompt/output để debug

vendor:
  có cloud processing và các subprocessors
  chưa có chính sách retention xác minh

analytics:
  BI team muốn nhận raw ticket + priorityScore để đo KPI

test:
  đang dùng production ticket dump

business-goal:
  rút ngắn thời gian phân luồng yêu cầu thông thường
  không làm giảm khả năng hỗ trợ khiếu nại nghiêm trọng
~~~

Nhóm sản phẩm cho rằng đã dùng HTTPS và AI vendor có cam kết bảo mật nên chỉ cần tick “Privacy Review = Done”. Privacy owner yêu cầu thực hiện screening và đánh giá thiết kế trước khi chạy thử dữ liệu thật.

### Nhiệm vụ

1. Ghi **DPIA screening decision** với lý do dựa trên hoạt động xử lý và ghi rõ phần cần legal/privacy review.
2. Lập **data flow** từ form đến SoR, OCR, AI vendor, reviewer, BI, log, backup và test.
3. Đưa ra ít nhất **sáu risk scenarios** có harm đến cá nhân, không chỉ security breach.
4. Thực hiện **necessity/proportionality test** cho lịch sử giao dịch 12 tháng, toàn bộ ảnh upload và raw prompt logging.
5. So sánh **ít nhất ba phương án thiết kế** nhằm giảm dữ liệu và tác động.
6. Đề xuất control cho **field/row scope, recipient, model quality, human review và retention/xóa**.
7. Xác định **residual risk, evidence, người duyệt và go/no-go gate**.
8. Liệt kê những thay đổi buộc **sàng lọc hoặc đánh giá lại DPIA** sau go-live.

### Gợi ý lời giải

**Bước 1 – Screening.** Có nhiều tín hiệu cần đánh giá sâu: free text và attachment có thể chứa dữ liệu nhạy cảm, nhà cung cấp AI mới, liên kết lịch sử mua hàng, tạo priorityScore và tự động thay đổi mức ưu tiên hỗ trợ. Đây là trường hợp nên làm DPIA sâu và phải xác minh nghĩa vụ pháp lý áp dụng; không kết luận chỉ dựa vào một cờ trong sản phẩm.

**Bước 2 – Data map.** Vẽ customer → support API → attachment staging → OCR → AI vendor/subprocessors → score → support queue. Thêm log, prompts/outputs, index, cache, BI export, test dataset, backup và retention. Với mỗi đích ghi field, purpose, category, sensitivity, owner và delete capability.

**Bước 3 – Harm.** Ví dụ: upload giấy tờ thừa, lộ nội dung từ log, vendor reuse ngoài mục đích, chấm điểm sai làm chậm xử lý người cần hỗ trợ, thiếu kênh sửa quyết định, group bias, copy production vào test, OCR text tồn tại sau khi người dùng yêu cầu xử lý/xóa hợp lệ.

**Bước 4 – Necessity.** Không thể giả định mọi ticket cần lịch sử 12 tháng. Thử phân loại chỉ từ issueType/orderRef và một đoạn mô tả rút gọn; chỉ truy xuất thêm thông tin theo nhánh nếu thực sự cần. Không mặc định OCR mọi file; giới hạn upload. Raw prompt logging phải thay bằng metadata audit có thời hạn và quyền hạn chế nếu đủ cho debug.

**Bước 5 – Phương án.** A: rule-based phân luồng đơn giản và human review; B: local OCR/classification + gửi đoạn đã giảm trường cho vendor; C: AI nội bộ trong vùng kiểm soát; D: bỏ tự động giảm ưu tiên, chỉ hiển thị gợi ý và buộc reviewer xem ca ảnh hưởng đáng kể. Đánh giá hiệu quả và rủi ro của từng phương án bằng thử nghiệm có kiểm soát.

**Bước 6 – Kiểm soát.** API allowlist, authorization theo ticket, OCR conditional, không log raw, egress field projection, hợp đồng người nhận và subprocessor, model tests theo nhóm/định dạng, review khi confidence thấp hoặc tác động cao, kênh khiếu nại, backup/replay safeguards và xóa bản dẫn xuất.

**Bước 7 – Decision.** Các control chưa được kiểm chứng phải để PENDING, risk chưa được xác nhận thì không tự đánh LOW. Đưa ra NO_GO hoặc chỉ cho phép phạm vi thử nghiệm phù hợp sau khi có phê duyệt đầy đủ; đánh giá nghĩa vụ tham vấn nếu còn rủi ro cao theo luật áp dụng. Lưu decisionRef, approver, evidence và điều kiện.

**Bước 8 – Reassessment.** Cần screening/review khi thêm model, mở scope dữ liệu, thay vendor, thay subprocessor, dùng score để quyết định tự động, thêm thị trường/nhóm người, đổi retention, phát hiện data leak hoặc khi model drift dẫn đến ảnh hưởng đáng kể.

## 27. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm hoặc chưa đủ | Cách xử lý |
| --- | --- | --- |
| DPIA chỉ làm sau go-live | Không còn cơ hội giảm dữ liệu trước khi thiết kế khóa | Screening từ discovery, cập nhật cùng SDLC. |
| Mọi xử lý đều phải có DPIA giống nhau | Không phản ánh luật và mức rủi ro theo phạm vi | Screening có căn cứ, escalations và criteria đã duyệt. |
| Dữ liệu được mã hóa nên không có privacy risk | Còn misuse, purpose creep, profiling và bias | Đánh giá harms đến cá nhân ngoài breach. |
| Dữ liệu nhãn INTERNAL nên không đáng quan tâm | Nhãn không tự chứng minh không có dữ liệu cá nhân | Xem category, context, khả năng liên kết và tác động. |
| Copy privacy template của dự án cũ | Scope, vendor, purpose và control khác có thể không còn đúng | Mỗi DPIA gắn data flow, version và bằng chứng. |
| Điền toàn bộ rủi ro “LOW” vì đã có roadmap | Planned controls chưa phải đã được kiểm thử | Tách inherent, control state và residual. |
| Chỉ hỏi đội kỹ thuật, không hỏi người bị tác động | Bỏ sót harms vận hành và quyền khắc phục | Tham vấn vai trò phù hợp và đánh giá tác động thực tế. |
| Dùng thang điểm để né yêu cầu pháp luật | Risk score nội bộ không quyết định nghĩa vụ | Legal/privacy determination riêng. |
| Chỉ xét database chính | Log, cache, OCR, embeddings, backup, test còn dữ liệu | Data map toàn vòng đời. |
| Vendor có NDA nên không cần review | Có thể có subprocessor, reuse và retention khác | Third-party assessment và field scope. |
| Masking UI nghĩa là không gửi plaintext | JS/API/SDK vẫn có thể thấy giá trị đầy đủ | Server-side minimization và network test. |
| GROUP BY là ẩn danh | Nhóm nhỏ, differencing và liên kết vẫn có rủi ro | Review output và mức công bố. |
| Human-in-the-loop là đủ | Người review có thể không có quyền hoặc chỉ bấm đồng ý | Thiết kế oversight thực chất và kiểm chứng. |
| Dùng data production cho test để lấy bằng chứng | Tạo thêm bản sao nhạy cảm ngoài mục đích | Synthetic/test data governance. |
| DPIA approved là giấy phép xử lý vô thời hạn | Thay scope/model/recipient có thể thay đổi rủi ro | Trigger reassessment và versioned approval. |
| Thu hồi API access nghĩa là xóa hết | Vendor đã có bản sao, backup hoặc log | Reconciliation và bằng chứng disposition. |
| Chỉ đo số DPIA hoàn tất | Không chứng minh đã giảm rủi ro | Theo dõi biện pháp, quyền và bản sao thực tế. |

## 28. Checklist tự đánh giá

- Tôi giải thích được **DPIA là gì**, và phân biệt DPIA với screening, security review, pen test và checklist vendor?
- Tôi biết **không phải mọi dự án đều có cùng nghĩa vụ DPIA**, và phải đối chiếu luật/chính sách cụ thể?
- Có cơ chế screening cho dự án/thay đổi xử lý dữ liệu cá nhân với **reasonRef, owner, review trigger**?
- Tôi nhận diện được tín hiệu **profiling, large-scale, sensitive data, monitoring, linking và new recipients**?
- Tôi đã lập **data flow gồm nguồn, nhân sự, service, nhà cung cấp, log, cache, index, backup và test**?
- Mỗi nhóm dữ liệu có **category, sensitivity, purpose, owner, recipient, retention và khả năng xóa**?
- Đã kiểm tra **necessity và proportionality** cho các trường, thời hạn và thao tác xử lý?
- Đã so sánh phương án **ít dữ liệu hơn, aggregate, token, API tác vụ và xử lý nội bộ**?
- Risk register có nêu **threat event, vulnerability, harm đến cá nhân và control**?
- Đã phân biệt **inherent risk, planned control, verified control và residual risk**?
- Tôi có xem rủi ro **sai quyết định, thiếu quyền khắc phục, phân biệt đối xử, profiling**, không chỉ data breach?
- Có đánh giá **AI/ML: quality, drift, prompt/context exposure, training reuse, human oversight**?
- Với third party, có **recipient scope, subprocessors, location, retention/delete commitments**?
- Có kiểm chứng **field/row authorization, masking, logging, egress, backup restore và delete propagation**?
- Có xác định các **quyền và kênh yêu cầu của cá nhân** phù hợp luật/quy trình áp dụng?
- Quyết định go-live có **approver, evidence, pending conditions và residual risk** rõ?
- Rủi ro cao chưa thể giảm có được **escalate/tham vấn theo nghĩa vụ pháp lý**, không tự accept?
- Có trigger đánh giá lại khi **đổi purpose, model, recipient, quy mô, field, retention hoặc xảy ra incident**?
- Chỉ số giám sát có chứng minh **giảm dữ liệu, giảm quyền raw và xử lý bản sao**, không chỉ hoàn thành tài liệu?
- Khi không cần full DPIA, có **screening decision có căn cứ** chứ không mặc định bỏ qua privacy by design?

**Kết quả học tập mong đợi:** người học có thể sàng lọc đúng thời điểm cần DPIA, xác định nghĩa vụ và tín hiệu rủi ro theo bối cảnh, lập data map và đánh giá tính cần thiết/tương xứng, mô tả rủi ro đối với cá nhân và phương án giảm thiểu, chọn kiểm soát về phân loại, tối thiểu hóa, masking, quyền truy cập, third-party scope, retention và xóa dữ liệu; đồng thời quản trị bằng chứng, rủi ro còn lại, phê duyệt, giám sát và tái đánh giá khi hệ thống thay đổi.
