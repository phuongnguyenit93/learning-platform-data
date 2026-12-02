# Thiết kế an toàn khi lỗi xảy ra

> **Chương:** Privacy by Design  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thiểu thu thập, minh bạch, thực thi quyền của chủ thể, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product, UX, Backend/Frontend, Data Engineering, Security, Privacy/Legal, QA, SRE và Operations.  
> **Sản phẩm thực hành:** Ma trận hành vi an toàn khi lỗi xảy ra, kiến trúc xử lý lỗi có kiểm soát, bộ test fault injection và runbook ứng phó đối với những luồng xử lý dữ liệu cá nhân.

## 1. Khi hệ thống lỗi, dữ liệu cá nhân có thể bị xử lý sai thế nào?

Một ứng dụng học trực tuyến cho phép học viên bật hoặc tắt tính năng gợi ý dựa trên tiến độ học. Bình thường, máy chủ chỉ gửi sự kiện học sang hệ thống gợi ý khi đã kiểm tra điều kiện xử lý phù hợp. Vào một ngày cao điểm, dịch vụ lưu lựa chọn quyền riêng tư không trả lời; nhóm kỹ thuật sửa tạm bằng cách cho mọi yêu cầu đi tiếp để ứng dụng không gián đoạn.

Trong vài phút đó, hệ thống có thể gửi tiến độ của những học viên **chưa lựa chọn hoặc đã từ chối** sang bên nhận ngoài phạm vi. Không có sự cố đánh cắp dữ liệu nào được xác nhận, nhưng **lỗi khả dụng của một thành phần đã biến thành việc xử lý dữ liệu trái chính sách quyền riêng tư**.

Ở một kịch bản khác, khách hàng gửi yêu cầu xóa dữ liệu. Hệ thống tiếp nhận yêu cầu bị lỗi, giao diện chỉ hiện “Xin thử lại” và không tạo hồ sơ. Khách tưởng yêu cầu đã được gửi, trong khi thời hạn xử lý không được theo dõi. Nếu khắc phục bằng cách tự xóa toàn bộ tài khoản mà chưa xác minh người gửi, hệ thống lại có nguy cơ **xóa nhầm dữ liệu của người khác**.

Hai tình huống có chung bài học: **lỗi hệ thống phải được thiết kế thành trạng thái có giới hạn, quan sát được, có người chịu trách nhiệm và không tự làm mở rộng quyền xử lý dữ liệu**.

### Định nghĩa thực hành

**Thiết kế an toàn khi lỗi xảy ra** (*fail safely / fail securely* trong bối cảnh Privacy by Design) là thiết kế để khi một thành phần, điều kiện hoặc quy trình không hoạt động như dự kiến, hệ thống vẫn:

1. Không tự thu, dùng, tiết lộ hoặc lưu thêm dữ liệu cá nhân ngoài phạm vi đã được xác minh.
2. Bảo vệ dữ liệu khỏi truy cập nhầm người, nhầm tenant và sai mục đích.
3. Duy trì hoặc cung cấp đường dự phòng phù hợp cho những nghĩa vụ và quyền cần thực hiện.
4. Phân biệt **đã yêu cầu**, **đã chấp nhận**, **đã xử lý** và **đã kiểm chứng**.
5. Ghi nhận sự cố bằng chứng tối thiểu, hỗ trợ phục hồi và khắc phục mà không tạo thêm rủi ro quyền riêng tư.

**Không đồng nghĩa:** “Cứ lỗi là dừng toàn bộ dịch vụ” hoặc “Cứ lỗi là xóa sạch dữ liệu”. Hành vi an toàn phụ thuộc **mục đích, loại thao tác, hậu quả đối với cá nhân, cơ sở/điều kiện xử lý và nghĩa vụ thực tế**.

### Sau bài này bạn sẽ làm được

- Phân biệt *fail-open*, *fail-closed*, *graceful degradation* và *fail-safe recovery*.
- Lập ma trận thao tác–lỗi–rủi ro–hành vi dự phòng–bằng chứng.
- Xử lý mất consent service, stale cache, SDK thu trước lựa chọn và policy không xác định.
- Thiết kế API, queue, data pipeline, tích hợp nhà cung cấp và luồng DSAR an toàn khi lỗi.
- Quản lý retry, duplicate, race condition, khôi phục backup và ngăn dữ liệu tái sinh.
- Thử nghiệm lỗi có chủ đích và xác minh hệ thống không vượt mục đích, không đánh mất yêu cầu quyền của cá nhân.

## 2. Privacy by Design yêu cầu nghĩ đến trạng thái lỗi ngay từ thiết kế

Trong một dự án chỉ tối ưu đường đi thành công, đội phát triển thường mô tả:

> Người dùng bật tính năng → gửi request → kiểm tra điều kiện → lưu dữ liệu → trả kết quả.

Nhưng trong thực tế có rất nhiều nhánh: request đến trước khi lựa chọn được ghi; cache cũ; consent service timeout; nhà cung cấp trả HTTP 202 nhưng chưa xử lý; một thông điệp được gửi hai lần; event cũ đến sau sự kiện rút lại; kết quả xóa thành công ở database nhưng thất bại ở search index; restore backup tái tạo dữ liệu đã xóa.

**Privacy by Design** yêu cầu cân nhắc giới hạn mục đích, giảm dữ liệu, minh bạch, quyền và an toàn **ngay từ kiến trúc**, bao gồm cả những trạng thái xấu. Việc viết thêm khối xử lý exception trước ngày phát hành không thể thay thế việc chọn mặc định an toàn, phân định trách nhiệm và thiết kế luồng dữ liệu có khả năng khôi phục đúng.

### Phân biệt với nguyên tắc bảo mật

| Khía cạnh | Câu hỏi điển hình | Ý nghĩa khi gặp lỗi |
| --- | --- | --- |
| **Security** | Ai có thể truy cập hoặc sửa dữ liệu? | Không cấp quyền, trả dữ liệu hoặc bỏ xác thực khi dịch vụ IAM lỗi. |
| **Privacy** | Có được xử lý loại dữ liệu này cho mục đích và người nhận đó không? | Không biến trạng thái điều kiện chưa xác định thành được phép theo dõi/chia sẻ. |
| **Availability** | Dịch vụ còn thực hiện chức năng cần thiết không? | Giữ các chức năng được phép bằng phương án suy giảm thích hợp. |
| **Data integrity** | Thao tác nào đã hoàn tất, dữ liệu nào đúng phiên bản? | Không ghi đè lựa chọn mới bằng bản ghi cũ, không báo đã xóa khi chưa thực hiện. |
| **Transparency** | Có thể nói chính xác điều gì đã diễn ra? | Báo trạng thái thật, tránh xác nhận thành công sai. |
| **Rights & compliance** | Có quyền hoặc nghĩa vụ nào phải tiếp tục được xử lý? | Không làm mất yêu cầu quyền hoặc tự vô hiệu hóa cơ chế phản hồi vì dịch vụ phụ lỗi. |

**Bảo mật mạnh không thay thế sự cần thiết của xử lý.** Dữ liệu được mã hóa tốt vẫn có thể bị thu quá mức hoặc gửi cho bên nhận sai mục đích. Ngược lại, một sản phẩm chặn toàn bộ yêu cầu xóa khi hệ thống kiểm tra consent lỗi cũng không thể được gọi là thiết kế quyền riêng tư tốt.

## 3. Bốn chiến lược phản ứng khi một điều kiện thất bại

### 3.1. Fail-open: tiếp tục xử lý khi không kiểm tra được

Ví dụ: kiểm tra consent timeout thì mặc định true; bộ kiểm tra người nhận không hoạt động thì tiếp tục xuất CSV; service xác thực lỗi thì dùng tài khoản khách với quyền quản trị.

Đây thường là **hành vi nguy hiểm** với các hoạt động thu, sử dụng, tiết lộ hoặc cấp quyền truy cập dữ liệu cá nhân. **Không được biến “dịch vụ quan trọng” thành lý do mặc định bỏ qua kiểm soát quyền riêng tư.**

### 3.2. Fail-closed: chặn thao tác khi chưa đủ điều kiện

Ví dụ: một job gửi quảng cáo chỉ chạy sau khi xác minh phạm vi xử lý được phép; nếu không xác minh được trạng thái, job không gửi dữ liệu. Một API xuất dữ liệu từ chối khi không thể xác thực vai trò người gọi.

Fail-closed phù hợp với **những thao tác có rủi ro tiết lộ hoặc xử lý ngoài phạm vi**, nhưng không nên áp dụng máy móc cho mọi tác vụ. Nếu hệ thống không thể ghi nhận yêu cầu của chủ thể, “chặn hoàn toàn” có thể làm mất quyền của họ; cần một luồng tiếp nhận dự phòng an toàn.

### 3.3. Graceful degradation: duy trì chức năng ở phạm vi ít dữ liệu hơn

Ví dụ: hệ thống gợi ý cá nhân hóa bị tạm dừng do không xác minh consent, nhưng vẫn hiển thị danh mục bài học chung; trang web không tải SDK quảng cáo nhưng phần đọc nội dung cơ bản vẫn hoạt động; phân tích theo cá nhân tạm ngừng nhưng tổng hợp đã được xác minh có thể tiếp tục.

Phương án dự phòng chỉ hợp lý khi **thực sự độc lập với dữ liệu hoặc mục đích bị chặn**, có điều kiện xử lý riêng phù hợp và không lén lưu lại dữ liệu phụ “để gửi bù sau”.

### 3.4. Fail-safe recovery: khôi phục an toàn, không tái tạo tác hại

Ví dụ: tác vụ xóa ở vendor thất bại thì giữ trạng thái chưa hoàn thành, thử lại theo quyền và phạm vi đã duyệt, tránh tác vụ trùng; sau restore backup, áp dụng lại những quyết định xóa/hạn chế hợp lệ trước khi mở pipeline.

Mục tiêu là **phục hồi tính đúng đắn và quyền của cá nhân**, không chỉ đưa hệ thống trở lại trạng thái “có thể xử lý dữ liệu”.

| Chiến lược | Khi nào hữu ích | Không được bỏ qua |
| --- | --- | --- |
| Fail-open | Chỉ có thể xem xét ở hoạt động đã được chứng minh đủ điều kiện **độc lập** với kiểm tra đang lỗi; không phải tự động cho qua kiểm soát | Phân định rõ căn cứ, điều kiện, rủi ro và phê duyệt |
| Fail-closed | Quyền truy cập, export, tracking, personalization cần điều kiện chưa xác minh | Thông báo lỗi phù hợp, không rò dữ liệu trong lỗi |
| Graceful degradation | Có lựa chọn ít dữ liệu hoặc không định danh đáp ứng chức năng | Không dùng dữ liệu phụ đã bị từ chối |
| Fail-safe recovery | Có job phân tán, vendor, backup, yêu cầu quyền, xử lý bất đồng bộ | Version, idempotency, retry, bằng chứng, deadline và owner |

**Quy tắc lựa chọn:** Không hỏi “Luôn fail-open hay fail-closed?”. Hỏi “Đối với **thao tác cụ thể** này, hành vi nào ngăn hậu quả quyền riêng tư không được phép mà vẫn thực hiện những nghĩa vụ hợp lệ?”.

## 4. Ma trận quyết định khi thiếu điều kiện hoặc thành phần lỗi

| Thao tác | Điều kiện bị thiếu/lỗi | Hành vi an toàn mặc định cần thiết kế | Điều vẫn phải làm |
| --- | --- | --- | --- |
| Thu event quảng cáo có định danh | Chưa có hoặc không xác minh được consent nếu hoạt động dựa trên consent | Không khởi chạy tracking thuộc mục đích đó | Cho sử dụng chức năng cơ bản có điều kiện riêng |
| Gửi email marketing | Không đọc được lựa chọn hiện tại hoặc có withdrawal mới | Không gửi/không enqueue chiến dịch mới | Theo dõi sự kiện rút lại và đồng bộ vendor |
| Đăng nhập tài khoản | Hệ thống xác thực/phân quyền lỗi | Không cấp quyền mới hoặc trả dữ liệu người khác | Có thể cung cấp thông báo, hỗ trợ và quy trình khôi phục có xác thực |
| Hiển thị tiến độ cá nhân | Không xác minh được chủ tài khoản | Không trả tiến độ theo ID đoán được | Cho hiển thị nội dung công khai nếu được phép |
| Gửi dữ liệu cho đối tác | Chưa xác minh bên nhận hoặc field contract | Không gửi hoặc giảm đến tập dữ liệu được duyệt nếu đáp ứng mục đích | Báo lỗi và theo dõi chuyển thành công/thất bại |
| API lưu dữ liệu | Payload chứa trường ngoài schema đã duyệt | Từ chối hoặc lọc theo hợp đồng đã kiểm thử | Không ghi request body chứa PII vào log lỗi |
| Batch cá nhân hóa | Cache consent cũ, dịch vụ đánh giá không phản hồi | Dừng tác vụ thuộc mục đích cần consent; không tin snapshot cũ | Thử lại sau xác minh; tránh tác vụ trùng |
| Tiếp nhận yêu cầu xóa | Dịch vụ xử lý DSAR chính lỗi | Dùng kênh tiếp nhận dự phòng có kiểm soát hoặc ghi vào hàng đợi an toàn | Ghi mốc nhận, bảo vệ deadline, thông báo đúng trạng thái |
| Xóa dữ liệu ở vendor | Vendor timeout/HTTP 202 | Chưa đánh dấu hoàn tất; giữ trạng thái pending | Retry, escalation, kiểm tra bản sao và phản hồi phù hợp |
| Job retention | Đang có legal hold chưa được giải thích | Tạm dừng hành động không thể đảo ngược với phần chưa rõ | Review sớm, không giữ toàn bộ vô thời hạn |
| Restore backup | Bản sao chứa dữ liệu đã xóa hợp lệ | Không mở lại luồng xử lý trước khi áp dụng lại các quyết định cần thiết | Dùng ledger tối thiểu, kiểm tra và ghi bằng chứng |
| Ghi audit | Dịch vụ log lỗi | Không đẩy dữ liệu cá nhân thô sang nơi tạm không được duyệt | Xác định hoạt động nào phải chặn; có giám sát lỗi và khôi phục |

Bảng là hướng **kỹ thuật để thiết kế và review**, không thay thế kết luận về căn cứ/ngoại lệ trong pháp luật. Một hoạt động khẩn cấp thực sự bảo vệ sự an toàn của người có thể có quy trình và điều kiện xử lý riêng; không dùng nguyên tắc chặn tracking để làm gián đoạn vô lý những hoạt động thiết yếu đã được đánh giá.

## 5. Xác định “hành vi an toàn” bằng câu hỏi về mục đích và rủi ro

Trước khi viết fallback, lập hồ sơ cho mỗi hoạt động theo các chiều:

| Chiều đánh giá | Câu hỏi phải trả lời |
| --- | --- |
| **Purpose** | Công việc nhằm đạt kết quả cụ thể nào? Có mục đích phụ tách biệt không? |
| **Legal/Privacy condition** | Hoạt động dựa trên cơ chế/điều kiện nào? Có consent, nghĩa vụ hay ngoại lệ cần xác minh không? |
| **Data scope** | Loại trường, mức chính xác, nhóm chủ thể, dữ liệu dẫn xuất nào sẽ đi qua? |
| **Side effect** | Có tạo/lưu/chia sẻ dữ liệu, thay đổi quyền hoặc xóa dữ liệu không thể đảo ngược không? |
| **Recipient** | Dữ liệu có đến bên thứ ba/processor/subprocessor hay vùng ngoài kiểm soát không? |
| **Failure mode** | Timeout, lỗi cấu hình, trạng thái không rõ, dữ liệu cũ, race, sai tenant, duplicate, partial success? |
| **Impact** | Sai lệch có thể dẫn tới lộ dữ liệu, theo dõi trái lựa chọn, mất quyền hoặc xóa nhầm không? |
| **Safe fallback** | Dừng đúng thao tác, giảm chức năng, nhận yêu cầu dự phòng hay chuyển review? |
| **Evidence** | Làm sao phân biệt “đã kiểm tra”, “đã thực hiện” và “đã xác minh”? |
| **Owner & recovery** | Ai giám sát, có lịch retry/escalation, mốc phục hồi và thông báo nào? |

Nếu điều kiện pháp lý hoặc nguồn policy không rõ, **không tự chọn một căn cứ thay thế**. Trạng thái cần làm rõ phải được thể hiện rõ để đầu mối Privacy/Legal đánh giá; kỹ thuật không được “cho qua trước, giải thích sau” đối với tác vụ có nguy cơ cao.

### Một ví dụ FMEA ngắn

*Failure Modes and Effects Analysis (FMEA)* giúp kiểm tra từng lỗi, hậu quả, khả năng phát hiện và biện pháp. Không cần biến điểm rủi ro thành kết luận pháp lý tự động.

| Thành phần | Lỗi giả định | Hệ quả quyền riêng tư | Cơ chế phòng ngừa/phát hiện |
| --- | --- | --- | --- |
| Consent service | Timeout | Event gửi khi chưa đủ điều kiện | Default deny cho purpose này, kiểm tra request thực, cảnh báo |
| Cache lựa chọn | Dữ liệu GRANTED cũ | Tiếp tục marketing sau withdrawal | Version monotonic, invalidation, recheck trước side effect |
| Export service | Nhầm tenant | Dữ liệu của tổ chức A tới B | Tenant binding, access check phía server, negative test |
| Deletion orchestrator | Retry trùng hoặc job lỗi | Xóa sai, báo hoàn tất sai | Idempotency, per-dataset state, reconciliation |
| Backup restore | Khôi phục bản ghi đã xóa | Dữ liệu tái sinh | Restore guard, áp dụng quyết định xóa và test |
| Logger | Ghi toàn bộ request khi exception | PII, token lọt vào log | Structured metadata log, redaction, test lỗi |

## 6. Các bất biến quyền riêng tư cần giữ kể cả khi lỗi

Một **bất biến (invariant)** là điều phải luôn đúng trong những trạng thái mà hệ thống cam kết hỗ trợ. Hãy viết chúng thành test thay vì chỉ khẩu hiệu:

1. **Không phát sinh xử lý cho mục đích cần consent nếu chưa xác minh được consent phù hợp.**
2. **Không xuất dữ liệu cá nhân cho người nhận chưa xác minh hoặc sai tenant.**
3. **Không lưu trường ngoài field contract được duyệt chỉ vì gặp exception.**
4. **Không dùng kết quả policy của phiên bản cũ để ghi đè trạng thái quyền mới hơn.**
5. **Không ghi raw PII, token hoặc bí mật vào error log chung như biện pháp debug mặc định.**
6. **Không đánh dấu yêu cầu quyền COMPLETED chỉ dựa vào ACK/queue hoặc một tác vụ thành công một phần.**
7. **Không phục hồi dữ liệu đã được xử lý xóa hợp lệ vào luồng sử dụng mới mà bỏ qua biện pháp chống tái sinh.**
8. **Không để một lỗi của tính năng phụ vô hiệu hóa vô cớ chức năng/nhu cầu hợp lệ độc lập.**
9. **Không che giấu những phần chưa xác minh hoặc các giới hạn của biện pháp xử lý.**
10. **Không dùng “sự cố” làm lý do thu thêm dữ liệu mà không có mục đích và kiểm soát phù hợp.**

Hãy đặt bất biến cạnh API contract, test suite, review checklist và monitoring. **Công bố một invariant** chưa đủ: phải xác định nơi kiểm tra và phạm vi bao phủ để tránh nhầm “không thấy event” với “không có hoạt động xử lý”.

## 7. Kiến trúc tham chiếu: tách quyết định khỏi tác vụ có tác động

Một kiến trúc an toàn cần phân biệt:

- **Policy/Purpose Registry:** mục đích, nhóm dữ liệu, bên nhận, điều kiện, chủ sở hữu và phiên bản đã duyệt.
- **Authoritative State:** trạng thái lựa chọn/đồng ý, hạn chế, quyền, legal hold và hồ sơ yêu cầu có nguồn tin cậy.
- **Decision Point:** kiểm tra hoạt động sắp làm với policy và trạng thái hiện tại.
- **Enforcement Point:** chặn hoặc cho chạy tại API, SDK, queue consumer, export worker hoặc job thực sự xử lý.
- **Processing Worker:** chỉ thực hiện đúng các trường, đối tượng, bên nhận đã được phê duyệt.
- **Outcome/Audit:** ghi kết quả và trạng thái tối thiểu, không sao chép toàn bộ payload.
- **Recovery/Privacy Operations:** retry, xử lý lỗi, giám sát deadline, yêu cầu vendor và phục hồi.

~~~mermaid
flowchart TD
    A["Yêu cầu xử lý<br/>purpose + operation + scope"] --> B["Policy/Purpose Registry<br/>có version"]
    A --> C["Authoritative choices,<br/>rights & restrictions"]
    B --> D{"Policy decision<br/>ALLOW / BLOCK / REVIEW"}
    C --> D
    D -->|"ALLOW"| E["Enforcement point<br/>field/recipient allowlist"]
    D -->|"BLOCK"| X["Không xử lý mục đích này<br/>trả trạng thái an toàn"]
    D -->|"REVIEW"| Y["Tạm dừng side effect<br/>và chuyển đầu mối"]
    E --> F["API / Queue / Job / Vendor"]
    F --> G["Outcome + evidence<br/>tối thiểu"]
    G --> H["Reconcile, retry,<br/>alert và recovery"]
    H -->|"Thay đổi / lỗi"| D
~~~

### Nơi dễ thiết kế sai

**Chỉ kiểm tra ở giao diện:** Một client bị sửa có thể gọi API trực tiếp, còn batch job không đi qua UI. Cần cưỡng chế ở điểm xử lý tin cậy. Đồng thời, SDK phía trình duyệt có thể thu dữ liệu **trước khi** backend nhận request, nên phần tracking phụ phải được chặn ngay từ lúc tải/chạy SDK.

**Một Boolean global:** Cờ isAllowed=true không cho biết mục đích, dữ liệu, bên nhận, trạng thái pháp lý hay phiên bản. Hãy kiểm tra scope chính xác; không dùng giá trị “đã từng đồng ý” cho mọi tác vụ về sau.

**Audit trước khi làm:** Quyết định ALLOW chứng minh chính sách đã được đánh giá tại một thời điểm; không chứng minh tác vụ thực sự đã chạy hoặc chỉ chạy trong phạm vi đó. Outcome cần được ghi riêng, có reconciliation khi mất sự kiện.

## 8. Quy trình chín bước để thiết kế lỗi một cách có chủ đích

### Bước 1 — Mô tả mục đích và hành vi bình thường

Product nêu người dùng muốn đạt kết quả gì; Legal/Privacy đánh giá điều kiện xử lý; Engineering mô tả các trường, endpoint, job, dataset và bên nhận. Nếu mục đích chưa rõ thì không thể xác định hành vi “an toàn”.

**Đầu ra:** purpose statement, data flow và danh sách side effects.

### Bước 2 — Vẽ đường đi thành công và đường đi thất bại

Với từng điểm xử lý, giả định timeout, network partition, 401/403, lỗi 429/5xx, dữ liệu thiếu, cache cũ, lỗi đồng thời, job bị chạy lại, vendor không phản hồi và restore. Không chỉ vẽ lỗi có thể xảy ra thường xuyên; xét cả lỗi có hậu quả quyền riêng tư cao.

**Đầu ra:** failure-mode inventory có nguyên nhân và kết quả có thể quan sát.

### Bước 3 — Xác định bất biến và mức tác động

Liên hệ các rủi ro: lộ dữ liệu, dùng sai mục đích, mất dữ liệu, bỏ sót quyền, giữ quá hạn, xóa nhầm. Đặc biệt chú ý các thao tác **không thể thu hồi sau khi gửi cho người nhận khác**.

**Đầu ra:** mức ưu tiên xử lý và các trường hợp cần dừng tác vụ ngay.

### Bước 4 — Chọn fallback cho từng thao tác

Không chọn một chế độ duy nhất cho toàn ứng dụng. Tách xử lý **đăng nhập**, **gửi quảng cáo**, **ghi tiến độ**, **gửi dữ liệu tới vendor**, **tiếp nhận DSAR** và **xóa**. Chọn block, queue an toàn, degraded mode, yêu cầu review hay recovery.

**Đầu ra:** bảng “khi X lỗi → cho phép/không cho phép Y → thông báo Z”.

### Bước 5 — Thiết kế trạng thái và tính nhất quán

Đặt trạng thái như UNKNOWN, PENDING, APPROVED, DENIED, IN_PROGRESS, PARTIAL, VERIFIED theo từng loại nghiệp vụ. Dùng version, transaction, idempotency key, policy scope và authoritative source để tránh race condition.

**Đầu ra:** state machine và giao thức cập nhật.

### Bước 6 — Giới hạn dữ liệu trong cơ chế xử lý lỗi

Kiểm tra exception, retry payload, dead-letter queue, tracing, debug logs, support ticket và crash reports. Xử lý lỗi thường dễ tạo “kho dữ liệu PII thứ hai” nếu lập trình viên chỉ serialise toàn bộ request để debug.

**Đầu ra:** logging contract và data minimization cho recovery.

### Bước 7 — Thiết kế phản hồi và đường escalation

Người dùng cần biết tính năng phụ tạm dừng hay yêu cầu quyền đã được tiếp nhận. Operations cần biết ai xử lý cảnh báo, cách phục hồi, thời hạn và khi nào cần chuyển Privacy/Legal hoặc Security. Không công bố đã xóa/đã gửi yêu cầu nếu mới chỉ thử thực hiện.

**Đầu ra:** thông điệp UI, runbook, owner, deadline và alert rules.

### Bước 8 — Fault injection và kiểm thử âm tính

Chủ động ngắt consent API, trả policy lạ, tạo stale cache, lặp message, làm vendor timeout, restore snapshot cũ. Kiểm tra cả kết quả dữ liệu **không xuất hiện** ở nơi không được phép và chức năng hợp lệ độc lập vẫn hoạt động.

**Đầu ra:** test results và các điểm chưa quan sát được.

### Bước 9 — Rà soát lại sau thay đổi

Mỗi SDK, trường mới, policy mới, vendor, model, dữ liệu nhạy cảm, luật/quyền hoặc luồng backup mới đều có thể thay đổi đáp án “fail safely”. Cập nhật runbook, test, policy, data map và đánh giá tác động khi phù hợp.

**Đầu ra:** quyết định được version và kiểm soát trong SDLC.

## 9. Khi consent service mất kết nối

Đây là một tình huống dễ xuất hiện trong sản phẩm có lựa chọn quảng cáo, đo lường hành vi hoặc cá nhân hóa dựa trên đồng ý.

### 9.1. Phân biệt trạng thái thực tế

| Consent state | Ý nghĩa | Đối với hoạt động **dựa trên consent** |
| --- | --- | --- |
| UNKNOWN | Chưa có bằng chứng đáng tin về lựa chọn | Không xử lý mục đích đó |
| PENDING | Người dùng được hỏi nhưng chưa chọn hợp lệ | Không xử lý mục đích đó |
| DENIED | Đã từ chối | Không xử lý mục đích đó |
| GRANTED + valid scope | Bằng chứng phù hợp mục đích, trường, bên nhận, phiên bản | Có thể xét ALLOW nếu những điều kiện khác cũng đủ |
| WITHDRAWN | Đồng ý đã bị rút lại | Không tiếp tục xử lý mới dựa trên đồng ý đó |
| STALE / UNVERIFIABLE | Bản ghi quá cũ, lỗi kết nối hoặc không xác minh được | Không mặc định GRANTED |

Trạng thái UNKNOWN khác DENIED ở khía cạnh bằng chứng và UX, nhưng **cùng không cấp quyền xử lý** đối với tác vụ thực sự dựa trên đồng ý.

### 9.2. Các lỗi cần chặn

- Trang web tải SDK và phát event có ID thiết bị trước khi nhận quyết định.
- Backend dựa vào consent=true do client gửi mà không kiểm tra nguồn có thẩm quyền.
- Cache GRANTED từ hôm qua được ưu tiên hơn bản ghi WITHDRAWN mới.
- Job enqueue lúc còn consent nhưng thực thi sau khi người dùng rút lại.
- Mất consent service thì hệ thống tự chuyển mục đích sang “đảm bảo chất lượng” để tiếp tục tracking tương tự.
- Event trong dead-letter queue được replay sau nhiều ngày mà không đánh giá lại điều kiện.

### 9.3. Cách thiết kế an toàn

**Frontend:** Chỉ khởi tạo những thư viện và sự kiện thuộc mục đích cần consent sau khi có kết luận đủ điều kiện; kiểm tra request thực và các thuộc tính tự động của SDK. Không được buffer dữ liệu cá nhân **trước consent** chỉ để phát đi khi kết nối phục hồi.

**Backend:** Policy evaluation từ nguồn tin cậy, khớp purpose/scope/recipient; khi lỗi không tự cho phép. Nếu có đường xử lý hợp pháp khác cho chức năng thiết yếu, phải là chính sách riêng được review, không phải nhánh fallback của cùng mục đích marketing.

**Queue/Batch:** Consumer kiểm tra lại trạng thái và policy trước side effect; sử dụng version và idempotency để chặn trạng thái cũ. Nếu không xác minh được, chuyển tác vụ tới trạng thái chờ có kiểm soát hoặc hủy theo chính sách.

**UX:** Dịch vụ cá nhân hóa tạm không hoạt động thì có thể hiển thị gợi ý chung, nếu gợi ý chung không dùng dữ liệu ngoài điều kiện. Tránh thông báo “Bạn đã đồng ý” khi trạng thái chưa được ghi nhận.

### 9.4. Điều không được đánh đồng

Một người rút đồng ý quảng cáo **không tự làm mất cơ sở để xử lý chứng từ giao dịch, bảo mật tài khoản hoặc quyền xóa** nếu những hoạt động đó được xác minh trên cơ sở khác. Tương tự, xử lý yêu cầu rút lại đồng ý là hoạt động cần có đường xử lý hợp lệ; không thể bị khóa vì thiếu consent với chính mục đích quảng cáo.

## 10. Khi chính sách mục đích hoặc phân quyền không xác định

**Lỗi policy registry:** Một API nhận yêu cầu export dữ liệu học viên, nhưng purpose_id lạ không tìm thấy trong chính sách đã duyệt. Hành vi an toàn là **không xuất dữ liệu**, ghi cảnh báo và yêu cầu kiểm tra; không gán nhãn chung “analytics” để cho qua.

**Lỗi IAM:** Một request tới trang quản trị chứa dữ liệu cá nhân nhưng dịch vụ xác thực bị lỗi. Không được chuyển sang tài khoản admin dự phòng mặc định hoặc tin user_id do client tự khai. Có thể cung cấp trang thông báo và kênh khôi phục tài khoản riêng được bảo vệ.

**Lỗi phân vùng tenant:** Hai khách hàng doanh nghiệp có bản ghi trùng ID số học. Khi xác minh dataset, điều kiện truy vấn phải ràng buộc **tenant và chủ thể có thẩm quyền**, không chỉ dùng một ID. Lỗi mapping không được làm rò thông tin của tổ chức khác.

**Lỗi feature flag:** Khi tắt tính năng gợi ý bằng flag, phải bảo đảm **pipeline phía sau** cũng ngừng thu và tạo hồ sơ, không chỉ ẩn một widget trên UI.

| Điểm lỗi | Kiểm tra bắt buộc | Hành vi fallback |
| --- | --- | --- |
| Purpose ID không rõ | Danh mục đã duyệt, operation, dataset, recipient, version | BLOCK/REVIEW đối với side effect |
| Policy bị sửa nhưng chưa phê duyệt | Chữ ký/phiên bản, owner, hiệu lực | Không kích hoạt policy mới trái quy trình |
| Token hết hạn | Xác thực server, tenant binding, scopes | Không trả dữ liệu, yêu cầu xác thực lại |
| Metadata dataset thiếu | Dữ liệu thuộc loại nào, ai chịu trách nhiệm | Không dùng cho hoạt động phụ rủi ro cao trước review |
| Đồng hồ hệ thống lệch | Thời điểm có thể xác minh, thứ tự event | Không dùng timestamp bất thường để phục hồi quyền cũ |
| Phân quyền vendor không rõ | Bên nhận, hợp đồng, trường và hoạt động | Không export ngoài phạm vi đã xác minh |

## 11. Giảm thu thập ngay cả trong nhánh lỗi của form và API

Một form đăng ký được duyệt chỉ lấy email và mã sự kiện. Khi lỗi validation, framework tự ghi toàn bộ body vào log hoặc hàng đợi lỗi, bao gồm các trường client tự thêm như số điện thoại, địa chỉ, token hoặc ghi chú tự do. Như vậy, **nhánh lỗi đã thu nhiều hơn nhánh thành công**.

### Biện pháp cần thiết kế

1. **Allowlist đầu vào:** Backend chỉ chấp nhận những trường đã được duyệt cho mục đích cụ thể.
2. **Kiểm tra trước ghi:** Không serialize cả request vào database, queue hoặc log trước khi validation/policy quyết định.
3. **Thông báo lỗi tối thiểu:** Trả mã lỗi và hướng dẫn phù hợp, không phản chiếu giá trị PII trong response.
4. **Structured logging:** Ghi operation ID, request correlation ID, status, loại lỗi, không mặc định ghi payload.
5. **Safe telemetry:** Lọc tự động metadata mà SDK và middleware chèn khi gặp exception.
6. **Giới hạn debug mode:** Không bật log toàn bộ dữ liệu người dùng rộng rãi khi production lỗi.
7. **Kiểm thử payload lạ:** Gửi trường ngoài schema để xác nhận dữ liệu không bị giữ lại.

### Pseudocode kiểm tra đầu vào

~~~typescript
type RegisterTicket = { email: string; eventId: string };

function validateInput(body: unknown): RegisterTicket {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    throw new Error("INVALID_REQUEST");
  }

  const input = body as Record<string, unknown>;
  const allowedFields = new Set(["email", "eventId"]);

  for (const key of Object.keys(input)) {
    if (!allowedFields.has(key)) {
      throw new Error("UNEXPECTED_FIELD");
    }
  }

  if (typeof input.email !== "string" ||
      typeof input.eventId !== "string") {
    throw new Error("INVALID_FIELDS");
  }
  // Cần bổ sung format, độ dài, authorization, rate-limit và policy ở production.
  return { email: input.email, eventId: input.eventId };
}

function logValidationFailure(errorCode: string, requestId: string) {
  // Không ghi raw body, token hoặc dữ liệu người dùng vào log chung.
  audit.info({ event: "INPUT_REJECTED", errorCode, requestId });
}
~~~

**Lưu ý:** Đây là ví dụ kiến trúc học tập, không phải thư viện hoàn chỉnh. Kiểm tra dữ liệu tối thiểu không thay thế căn cứ xử lý, phân quyền hoặc các yêu cầu bảo mật khác; nội dung log còn phụ thuộc bối cảnh và chính sách lưu được duyệt.

## 12. Khi các lần ghi dữ liệu không hoàn tất đồng thời

Ví dụ, backend ghi consent WITHDRAWN vào database rồi gọi trực tiếp hệ thống marketing. Database thành công nhưng cuộc gọi tới marketing timeout. Nếu API trả “Đã rút lại hoàn tất ở mọi nơi” sẽ không đúng; nếu rollback bản ghi WITHDRAWN để cố “đồng nhất” trạng thái, hệ thống có thể tiếp tục xử lý không còn được phép.

### 12.1. Phân biệt authoritative state với downstream propagation

- **Nguồn có thẩm quyền** lưu quyết định mới.
- **Outbox hoặc cơ chế chuyển sự kiện đáng tin** ghi sự kiện cần đồng bộ trong cùng transaction khi phù hợp.
- **Worker** gửi thông điệp với idempotency key và version.
- **Bên nhận** xác nhận theo trạng thái ACK/EXECUTED/VERIFIED.
- **Reconciliation** đối chiếu lỗi, retry, cảnh báo và xử lý thủ công.

Không có giao thức nào tự bảo đảm xóa ngay tại mọi vendor. Thiết kế phải xác định **điều gì đã được chặn ngay**, **điều gì cần được đồng bộ** và **phần nào chưa được xác minh**.

### 12.2. Transactional outbox — ví dụ luồng

~~~mermaid
sequenceDiagram
    participant U as Chủ thể
    participant API as Backend
    participant DB as DB + Outbox
    participant W as Sync Worker
    participant V as Vendor
    U->>API: Rút lại đồng ý P-ADS
    API->>DB: Transaction: ghi WITHDRAWN + outbox
    DB-->>API: Commit thành công
    API-->>U: Đã ghi nhận thay đổi; đồng bộ đang xử lý
    W->>DB: Lấy event version mới
    W->>V: Gửi instruction có scope và idempotency key
    alt Vendor xử lý
      V-->>W: EXECUTED / evidence
      W->>DB: Ghi outcome và verify status
    else Vendor timeout
      W->>DB: Ghi PENDING + retry / escalation
    end
~~~

### 12.3. Saga và bù trừ (compensation)

Với chuỗi nhiều dịch vụ, có thể dùng saga để điều phối các bước hoặc hành động bù trừ khi an toàn. Nhưng **không phải side effect nào cũng đảo ngược được**: email gửi nhầm không thể “thu hồi” theo nghĩa đảm bảo mọi người chưa đọc; file đã xuất ra ngoài không thể chắc chắn kéo lại; xóa dữ liệu có thể làm mất trạng thái cần bảo toàn.

Do đó, **chặn trước khi gửi** quan trọng hơn hy vọng bù trừ sau. Compensation chỉ được dùng cho những thao tác có cách khắc phục hợp lệ và được đánh giá, không phải lý do để bỏ precondition checks.

## 13. Queue, retry, idempotency và thứ tự sự kiện

Hàng đợi làm hệ thống chịu lỗi tốt hơn, nhưng cũng có thể khiến dữ liệu được dùng **sau khi điều kiện đã thay đổi**.

### 13.1. Recheck trước side effect

Một event được enqueue lúc 09:00 khi người dùng đồng ý, nhưng đến 12:00 họ rút lại và worker chạy lúc 23:00. Consumer phải có cơ chế kiểm tra trạng thái có thẩm quyền **sát thời điểm gửi/tạo hồ sơ**; không chỉ dựa vào cờ đã chụp khi enqueue.

### 13.2. Idempotency

Khi một message được gửi hai lần, hệ thống không được tạo hai bản sao dữ liệu ngoài phạm vi, gửi hai email không mong muốn hoặc đổi trạng thái quyền theo thứ tự sai. Dùng khóa idempotency theo thao tác, scope và phiên bản, cùng logic transaction phù hợp.

### 13.3. Event version monotonic

WITHDRAWN version 18 phải không bị ghi đè bởi GRANTED version 17 đến muộn. Thứ tự thời gian trên các máy không đủ tin cậy nếu đồng hồ sai; có thể cần version tăng dần tại nguồn có thẩm quyền và kiểm tra cạnh tranh.

### 13.4. Dead-letter queue cũng là nơi xử lý dữ liệu

DLQ có thể chứa body, subject ID, email, token hoặc payload lỗi. Phải giới hạn dữ liệu, phân quyền, thời hạn, khả năng xem và replay; không dùng một queue lỗi chung không kiểm soát để giữ dữ liệu cá nhân vô thời hạn.

### 13.5. Replay có điều kiện

Sau khi sửa lỗi, worker không được mặc định replay toàn bộ sự kiện quảng cáo đã tích lũy khi consent service down. Nếu chúng được tạo khi chưa đủ điều kiện, việc gửi bù có thể vi phạm phạm vi. Thao tác replay cần **xác minh policy và trạng thái hiện tại** theo loại công việc.

### Checklist cho consumer

- Xác thực nguồn thông điệp và tenant.
- Kiểm tra purpose, operation, data categories và recipient.
- Đọc policy có phiên bản và những trạng thái quyền có liên quan.
- Chặn message quá cũ, hết thời hạn nghiệp vụ hoặc bị thay thế.
- Sử dụng idempotency, xử lý retry không ghi đè phiên bản mới.
- Chỉ ghi metadata cần cho audit và theo dõi lỗi.
- Tách outcome thực thi, xác nhận bên nhận và kiểm chứng cuối.

## 14. Khi SDK hoặc công cụ phân tích không hoạt động đúng

Một thư viện đo lường có thể tự khởi tạo cookie, gửi URL, IP, mã thiết bị hoặc phát sự kiện khi chưa được cấu hình xong. Một SDK lỗi có thể bật lại chế độ mặc định thu rộng sau khi bản phát hành thay đổi.

**Privacy by Design ở đây bắt đầu từ việc lựa chọn công cụ**: nếu không thể kiểm soát trường, thời điểm và bên nhận để đáp ứng điều kiện xử lý, cân nhắc không dùng SDK đó hoặc thay giải pháp.

| Sự cố SDK | Hành vi an toàn | Cách xác minh |
| --- | --- | --- |
| Không tải được lựa chọn | Không khởi chạy tracking dựa trên lựa chọn chưa biết | Network test trên trang mới, chưa đồng ý |
| SDK gửi thêm trường tự động | Tắt/chặn trường hoặc tích hợp; review phạm vi | So payload thực với field contract |
| SDK khởi động trước UI | Kiểm soát script load và init | Ghi request sớm bằng dữ liệu thử |
| SDK cập nhật version | Không mặc định giữ cấu hình và điều kiện cũ | Test hồi quy, kiểm tra changelog/cấu hình và recipient |
| SDK không tắt được khi rút đồng ý | Ngừng tích hợp hoặc chặn cách thu/gửi phù hợp | Kiểm tra request sau withdrawal, reload và phiên |
| SDK gửi lỗi chứa nội dung form | Tắt raw exception payload, redaction | Mô phỏng lỗi có dữ liệu thử chứa chuỗi canary |

**Một gói dữ liệu được gửi sai không trở thành đúng chỉ vì bên nhận cam kết bảo mật.** Cần đánh giá mục đích và điều kiện chia sẻ trước, rồi mới xem biện pháp bảo vệ.

## 15. Khi tích hợp bên xử lý hoặc bên nhận bị lỗi

Một API gửi dữ liệu cho processor có thể timeout sau khi bên nhận đã thực sự nhận request. Retry nguyên request khi không có idempotency có thể tạo dữ liệu trùng; thay người nhận bằng email cá nhân nhân viên vendor để “xử lý tay” có thể tạo luồng chia sẻ ngoài kiểm soát.

### Phân biệt các kết quả

| Trạng thái | Có thể kết luận gì? | Chưa thể kết luận gì? |
| --- | --- | --- |
| NOT_SENT | Ứng dụng chưa ghi nhận gửi qua kênh đã kiểm soát | Không chứng minh không có luồng khác |
| SENT | Client đã phát request | Không chứng minh server đích đã nhận |
| ACKNOWLEDGED | Vendor báo đã nhận | Không chứng minh đã thực thi hoặc xóa |
| ACCEPTED | Vendor chấp nhận phạm vi tác vụ | Chưa chứng minh đã chạy xong |
| EXECUTED | Vendor báo đã thực hiện | Chưa chắc mọi bản sao/subprocessor đã được xác minh |
| PARTIAL / FAILED | Có lỗi hoặc phần chưa hoàn thành | Không thể báo toàn bộ yêu cầu hoàn tất |
| VERIFIED | Đã đối chiếu kết quả theo tiêu chí phù hợp phạm vi | Không tự khẳng định phạm vi bên ngoài không thể quan sát đã được xóa |

### Quy tắc cho chia sẻ dữ liệu

1. Chỉ gửi dữ liệu khi **bên nhận, điều kiện, tập trường, chủ thể và purpose** đã được xác minh.
2. Ràng buộc tenant, xác thực bên nhận và thông điệp; không chuyển sang kênh tạm không được duyệt khi API lỗi.
3. Dùng retry/idempotency khi hợp lệ, tránh replay dữ liệu đã hết mục đích.
4. Ghi riêng trạng thái gửi–nhận–thực hiện–xác minh; cảnh báo nếu không có phản hồi.
5. Biết processor có subprocessor nào và phạm vi dữ liệu đi tiếp; hợp đồng/kênh escalation phải phản ánh thực tế.
6. Khi vendor lỗi kéo dài, cân nhắc **giảm hoặc ngừng hoạt động phụ** thay vì gửi dữ liệu tới một bên chưa thẩm định.

### Ví dụ ngắn

Hệ thống gửi bản tin nhận timeout từ vendor. Không thể biết chắc bên nhận đã lưu danh sách hay chưa. Thay vì gửi bản sao qua email cá nhân hoặc báo “chưa gửi gì”, ghi trạng thái UNCONFIRMED; đối chiếu theo request ID, tránh gửi trùng và xử lý khi người dùng đã rút consent. Nếu không có bằng chứng đáng tin, không tự coi workflow đã thành công.

## 16. Khi dịch vụ tiếp nhận và xử lý quyền của chủ thể bị lỗi

Thiết kế “an toàn” không có nghĩa là chặn mọi giao dịch nếu dịch vụ quản lý yêu cầu quyền dữ liệu (DSAR) tạm ngừng. Một người cần có cách phù hợp để **gửi yêu cầu và được ghi nhận thời điểm tiếp nhận** theo quy trình hợp lệ, trong khi hệ thống vẫn xác minh danh tính và thẩm quyền trước các thao tác có tác động.

### 16.1. Ba nhóm lỗi khác nhau

**Lỗi tiếp nhận:** Form DSAR không ghi được case, không gửi được biên nhận, kênh hỗ trợ không hoạt động. Cần một kênh dự phòng có kiểm soát như ticket bảo mật hoặc cách tiếp nhận thủ công được công bố; không bắt người gửi tải lên dữ liệu định danh nhạy cảm tại một dịch vụ không được duyệt.

**Lỗi ra quyết định:** Không thể xác minh người yêu cầu, phân biệt quyền, điều kiện, ngoại lệ hoặc nghĩa vụ lưu. Không tự cấp quyền xem/xóa của cá nhân khác. Giữ trạng thái chờ xác minh, theo dõi deadline và chuyển đầu mối có thẩm quyền.

**Lỗi thực thi:** Case đã duyệt, nhưng kho dữ liệu hoặc vendor không phản hồi. Không biến lỗi thành quyết định từ chối quyền; tiếp tục điều phối retry, escalation và phản hồi đúng trạng thái theo yêu cầu pháp luật áp dụng.

### 16.2. Trạng thái nên tách

| Trạng thái | Cần nói được điều gì? | Không được khẳng định |
| --- | --- | --- |
| RECEIVED | Hệ thống đã ghi nhận yêu cầu và thời điểm | Quyền đã được xác minh hoặc dữ liệu đã xóa |
| VERIFYING | Đang xác minh danh tính, đại diện hoặc phạm vi | Yêu cầu không hợp lệ chỉ vì còn thiếu tài liệu |
| UNDER_REVIEW | Đang đánh giá căn cứ, ngoại lệ hoặc quan hệ nhiều chủ thể | Tất cả đã được phê duyệt |
| APPROVED_FOR_ACTION | Một phạm vi thao tác đã được duyệt | Mọi bên nhận đã thực hiện |
| IN_PROGRESS | Tác vụ đang chạy hoặc gửi tới vendor | Kết quả đã hoàn tất |
| PARTIAL / BLOCKED | Một phần thất bại, thiếu bằng chứng hoặc chờ điều kiện | Tất cả dữ liệu đã được xử lý |
| VERIFIED | Đã đối chiếu kết quả của phạm vi được duyệt | Mọi bản sao không thể quan sát bên ngoài cũng đã biến mất |
| CLOSED_WITH_EXPLANATION | Đã xử lý và phản hồi theo quyết định/ngoại lệ hợp lệ | Chỉ cần đổi trạng thái trong dashboard là đủ |

### 16.3. Khi deadline tiến gần

Case manager phải theo dõi mốc tiếp nhận, mốc phản hồi, mốc thực thi, vendor và quy tắc gia hạn **theo chế độ pháp lý thật**. Không tự “dừng đồng hồ” vì chuyển sang nhà cung cấp hay đổi trạng thái thành pending. Khi rủi ro trễ hạn xuất hiện, thông báo cho owner và Privacy/Legal sớm, thực hiện biện pháp và thông tin phù hợp với quy định.

### 16.4. Thiết kế tiếp nhận không bỏ sót chủ thể

Người nhận hàng không có tài khoản, người được ghi âm trong cuộc gọi hỗ trợ hoặc người được nhập thông tin bởi bên khác có thể vẫn có quyền liên quan. Khi auth service của người mua lỗi, không nên từ đó suy ra người không có tài khoản không thể gửi yêu cầu; cung cấp kênh xác minh thay thế tương xứng, đồng thời không làm lộ dữ liệu giao dịch của người mua.

**Bất biến:** Lỗi hạ tầng có thể làm chậm thực thi theo tình huống thực tế, nhưng không được **âm thầm làm mất request, giả mạo phản hồi hoàn tất hoặc bỏ qua quy trình thực hiện quyền**.

## 17. Khi xóa dữ liệu, hết hạn lưu hoặc khôi phục backup thất bại

### 17.1. Xóa một nơi không đồng nghĩa toàn bộ đã xóa

Một lệnh xóa có thể hoàn thành ở database chính nhưng thất bại ở search index, data warehouse, cache hoặc vendor. Đừng đánh dấu COMPLETED vì một hàm delete trả thành công. Cần theo dõi **per-dataset/per-recipient status** và tiêu chí VERIFIED.

### 17.2. Retention job lỗi không được làm dữ liệu được giữ vô thời hạn

Nếu job xóa theo lịch thất bại, cần alert, retry có giới hạn, owner và biện pháp hạn chế truy cập/xử lý phù hợp khi chờ. Không để lỗi định kỳ âm thầm chuyển thời hạn lưu đã duyệt thành vô hạn. Thời hạn ví dụ trong thiết kế phải được thay bằng thời hạn đã xác minh theo mục đích, nghĩa vụ và pháp luật áp dụng.

### 17.3. Legal hold cần quyết định rõ phạm vi

Khi có nghĩa vụ bảo toàn dữ liệu hoặc lệnh giữ hợp lệ, phải xác định chính xác **điều kiện, dữ liệu, thời gian, người phê duyệt và cách gỡ**. Nếu policy mâu thuẫn hoặc thiếu bằng chứng, tạm dừng thao tác không thể đảo ngược đối với **phần bị ảnh hưởng** và chuyển Legal/Privacy review. Không giữ mọi dataset vô thời hạn chỉ vì có một vụ việc.

### 17.4. Backup và nguy cơ dữ liệu tái sinh

Khôi phục snapshot cũ có thể đưa dữ liệu đã xóa trở lại. Cơ chế phục hồi cần xét danh sách/ledger quyết định xóa hợp lệ ở dạng metadata tối thiểu, kiểm soát thứ tự restore và chỉ mở dịch vụ sau khi những biện pháp cần thiết đã được áp dụng và kiểm tra.

| Thành phần | Lỗi | Biện pháp an toàn |
| --- | --- | --- |
| Database chính | Xóa thất bại giữa transaction | Rollback hoặc xử lý trạng thái phần theo thiết kế; ghi lỗi tối thiểu |
| Search index | Chỉ mục chưa cập nhật | Chặn hiển thị/thao tác theo dữ liệu cũ; reindex và kiểm chứng |
| Analytics | Batch cũ tạo lại hồ sơ | Chặn producer/consumer không còn được phép, versioned decision |
| Vendor | API xóa timeout | Giữ trạng thái chưa xác minh, đối chiếu và escalation |
| Backup | Không xóa chọn lọc ngay | Chính sách lưu/giới hạn và restore guard phù hợp luật |
| Retention engine | Scheduler ngừng chạy | Monitoring, backfill có kiểm tra điều kiện, không lưu mãi |
| Legal hold | Hold không có ngày review | Owner, thời hạn và kiểm tra định kỳ; tránh giữ tràn phạm vi |

**Lưu ý kỹ thuật:** Hủy khóa mã hóa có thể là biện pháp xóa bằng mật mã khi kiến trúc và quản lý khóa phù hợp, nhưng không chứng minh bản rõ, bản sao, khóa dự phòng hoặc đường khôi phục khác đã biến mất. Phải đánh giá hiệu quả và điều kiện pháp lý thực tế.

## 18. Khi dữ liệu AI, điểm suy luận hoặc bản tổng hợp không thể cập nhật ngay

Đôi khi dữ liệu cá nhân đã góp phần tạo điểm rủi ro, embedding, nhóm phân tích hoặc mô hình dự đoán. Khi nguồn dữ liệu phải được hạn chế hoặc xóa theo quyết định hợp lệ, việc chỉ xóa row gốc có thể chưa đủ.

### Những câu hỏi cần được trả lời

- Đầu ra còn liên quan đến cá nhân có thể nhận diện không?
- Có thể định vị feature, vector, profile và bản sao theo lineage không?
- Model được huấn luyện từ dữ liệu nào, tại phiên bản nào, có khả năng ghi nhớ/trích xuất thông tin liên quan tới cá nhân không?
- Việc huấn luyện hoặc suy luận là một mục đích riêng đã được xem xét chưa?
- Có thể tạm ngừng việc **phục vụ kết quả theo cá nhân** khi chưa xác minh quyền xử lý không?
- Cần đánh giá tác động quyền riêng tư và biện pháp khắc phục nào theo quy định áp dụng?

**Không tự kết luận** mọi trọng số AI đều là dữ liệu cá nhân, nhưng cũng không tự cho rằng tất cả dữ liệu đã đi vào model trở thành vô danh. Fail-safe trong giai đoạn đánh giá có thể là **dừng đầu ra hoặc tính năng liên quan đến mục đích đang bị tranh chấp**, trong khi giữ dịch vụ khác hợp lệ hoạt động.

### Ví dụ

Một ứng dụng học có điểm dự đoán “có nguy cơ bỏ học”. Nếu trạng thái xử lý dữ liệu đầu vào không còn được xác minh, hệ thống có thể không hiển thị điểm hay gửi cảnh báo cá nhân hóa, mà hiển thị tiến độ học trực tiếp theo chức năng được phép. Data/Privacy review lineage, model version, phạm vi dữ liệu và khả năng xử lý các feature liên quan trước khi khởi động lại tính năng.

## 19. Thông báo lỗi và minh bạch: không che giấu, không tiết lộ quá mức

Một thông báo lỗi quyền riêng tư cần **đúng về trạng thái** nhưng không được vô tình tiết lộ thông tin của người khác, khóa nội bộ hoặc chi tiết hệ thống dễ bị lợi dụng.

| Trường hợp | Thông điệp nên hướng tới | Tránh nói |
| --- | --- | --- |
| Không tải được lựa chọn quảng cáo | “Hiện chưa thể xác minh lựa chọn; tính năng quảng cáo cá nhân hóa chưa được kích hoạt.” | “Chúng tôi tạm cho phép mọi quảng cáo để ứng dụng hoạt động.” |
| Không gửi được yêu cầu xóa | “Chưa thể xác nhận yêu cầu đã được tiếp nhận. Vui lòng dùng kênh dự phòng…” nếu đó là tình trạng thật | “Đã xóa thành công” khi chưa ghi nhận request |
| Đã tiếp nhận nhưng vendor chờ xử lý | “Yêu cầu đã được ghi nhận; một số hệ thống đang được xử lý.” | “Mọi bản sao đã xóa” chỉ vì vendor ACK |
| Không xác minh được người yêu cầu | “Cần hoàn thành bước xác minh trước khi cung cấp dữ liệu.” | “Email này chắc chắn thuộc khách hàng X” nếu chưa đủ thẩm quyền |
| API export bị từ chối | Thông báo chung về không đủ điều kiện/quyền, kênh hỗ trợ | Chi tiết record hoặc tên người dùng khác trong error response |
| Hệ thống cá nhân hóa lỗi | Hiển thị phương án phù hợp không cá nhân hóa nếu có | Âm thầm thay bằng tracking từ SDK khác |

### Minh bạch không phải công khai mọi debug detail

Lý do kỹ thuật, stack trace, tên bảng, token và payload cần ở kênh vận hành đã phân quyền. Người dùng thường cần biết **điều gì đã hoặc chưa xảy ra, quyền bị ảnh hưởng ra sao, lựa chọn tiếp theo và kênh liên hệ**, hơn là chi tiết thực thi có thể làm lộ dữ liệu.

### Không dùng lỗi để thao túng lựa chọn

Khi hệ thống không tải được consent, nút “Bật mọi dữ liệu để tiếp tục” không phải fallback tốt. Người dùng phải có lựa chọn phù hợp, không chịu áp lực vô lý cung cấp dữ liệu cho mục đích không liên quan. UX cần nhất quán giữa đường thành công và đường lỗi.

## 20. Quan sát lỗi mà không xây một kho dữ liệu cá nhân mới

Trong sự cố sản xuất, đội kỹ thuật thường muốn “bật full debug”. Nhưng request/response, URL, header và exception có thể chứa email, số định danh, địa chỉ, token, lịch sử sức khỏe, dữ liệu của trẻ em hoặc trường người dùng tự nhập.

### 20.1. Log tối thiểu

~~~json
{
  "event": "PRIVACY_POLICY_DECISION",
  "occurred_at": "2026-11-30T09:00:00+07:00",
  "purpose_id": "P-RECOMMEND",
  "operation_id": "GENERATE_RECOMMENDATIONS",
  "policy_version": "scope-5",
  "decision": "BLOCK",
  "reason_code": "CONSENT_STATE_UNAVAILABLE",
  "service_ref": "recommendation-worker",
  "correlation_ref": "run-demo-102",
  "subject_scope_ref": "protected-reference",
  "side_effect_executed": false
}
~~~

Giá trị trong ví dụ là giả lập. Ngay cả subject_scope_ref, actor và thời điểm cũng có thể cho phép liên kết tới cá nhân trong một bối cảnh; cần phân quyền, retention, mục đích và kiểm soát truy cập audit tương ứng. Không ghi trực tiếp consent token, địa chỉ email, toàn bộ tiến độ học hoặc PII thô vào log chung.

### 20.2. Phân biệt ba lớp bằng chứng

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Decision evidence** | Hệ thống đã đánh giá cho phép/chặn thế nào? | DENY do trạng thái consent không xác minh được |
| **Execution evidence** | Thao tác thực sự chạy tới đâu? | Worker không phát event hoặc API trả lỗi trước ghi |
| **Reconciliation evidence** | Kết quả tại đích/bản sao đã được đối chiếu chưa? | Vendor xác nhận dữ liệu không còn ở scope đã duyệt |

Một event BLOCK **không đủ** chứng minh SDK phía client chưa gửi data. Một event EXECUTED **không đủ** chứng minh recipient đã xóa. Cần quan sát tại đúng điểm có side effect.

### 20.3. Chỉ số vận hành

| Chỉ số | Mục tiêu phát hiện | Chú ý |
| --- | --- | --- |
| Số BLOCK/REVIEW theo purpose | Policy lỗi, scope không hợp lệ, mất consent service | Không “sửa” số liệu bằng cách fail-open |
| Số request bị gửi trước consent | SDK init quá sớm | Kiểm tra request thực và thuộc tính tự thêm |
| Thời gian lan truyền withdrawal | Consumer/vendor nhận bản mới chậm | Xem độ trễ và yêu cầu áp dụng |
| Số sự kiện out-of-order bị từ chối | Versioning có hoạt động không | Không chỉ dựa vào timestamp trên máy |
| Tỷ lệ DSAR có outcome VERIFIED | Thực thi quyền có bằng chứng | Không tự đổi PENDING thành VERIFIED |
| Số bản ghi tái sinh sau restore/replay | Rủi ro khôi phục dữ liệu không còn được phép | Test định kỳ trên dữ liệu mô phỏng |
| Số lần log chứa dữ liệu canary | Ghi PII ngoài nhu cầu khi lỗi | Không dùng PII thật làm canary |
| Số luồng mới chưa có failure review | Mở rộng phạm vi không được xét lỗi | Gắn checklist với SDLC |

**Lỗi thiếu log** không có nghĩa không xảy ra xử lý. Cần đo độ bao phủ instrumentation, đối chiếu job thực chạy, network traffic và hệ thống bên nhận, ghi rõ điểm mù.

## 21. Pseudocode: một cổng quyết định theo mục đích

Giả mã dưới đây thể hiện nguyên tắc: **quyết định xử lý theo từng hoạt động**, trả trạng thái rõ ràng, không tự động cho phép khi thông tin không đáng tin. Những hoạt động phục vụ quyền hoặc nghĩa vụ hợp lệ khác có chính sách riêng thay vì nhánh bypass.

~~~typescript
type Decision =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "BLOCK"; reason: string }
  | { kind: "REVIEW"; reason: string };

type ProcessIntent = {
  purposeId: string;
  operationId: string;
  datasetIds: string[];
  recipientId: string;
  subjectRef: string;
};

async function decide(intent: ProcessIntent): Promise<Decision> {
  const policy = await getApprovedPurposePolicy(intent.purposeId);
  if (!policy) return { kind: "REVIEW", reason: "POLICY_UNKNOWN" };

  if (!policy.permitsOperationAndScope(intent)) {
    return { kind: "BLOCK", reason: "OUT_OF_SCOPE" };
  }

  const conditions = await evaluateApprovedLegalConditions(policy, intent);
  if (conditions === "UNAVAILABLE") {
    return { kind: "REVIEW", reason: "CONDITIONS_UNAVAILABLE" };
  }
  if (conditions !== "SATISFIED") {
    return { kind: "BLOCK", reason: "CONDITIONS_NOT_MET" };
  }

  if (policy.requiresConsent) {
    const consent = await getAuthoritativeConsent(
      intent.subjectRef, intent.purposeId
    );
    if (!consent || consent.status !== "GRANTED") {
      return { kind: "BLOCK", reason: "CONSENT_NOT_VERIFIED" };
    }
    if (!consent.matchesScope(intent, policy) ||
        consent.withdrawnOrSuperseded) {
      return { kind: "BLOCK", reason: "CONSENT_OUT_OF_SCOPE" };
    }
  }

  return { kind: "ALLOW", policyVersion: policy.version };
}

async function processIfAllowed(intent: ProcessIntent) {
  let result: Decision;
  try {
    result = await decide(intent);
  } catch {
    result = { kind: "REVIEW", reason: "POLICY_DEPENDENCY_FAILURE" };
  }

  if (result.kind !== "ALLOW") {
    auditMinimalDecision(intent, result);
    return { status: "NOT_PROCESSED", reason: result.kind };
  }

  // Production cần version/transaction hoặc recheck trước side effect.
  return executeScopedOperationWithVersionCheck(intent, result.policyVersion);
}
~~~

### Những gì giả mã chưa bảo đảm

Hàm chưa thể hiện xác thực caller, quyền theo tenant, cách tin cậy vào subjectRef, transaction và kiểm tra race đầy đủ, chống replay, kiểm tra field-level, tải SDK phía client, nhà cung cấp, xử lý lỗi database hoặc ngoại lệ pháp lý chuyên ngành. Nó **không** phải mã có thể dùng trực tiếp ở production.

Đặc biệt, một tác vụ thực hiện **yêu cầu rút lại đồng ý** không được gọi lại chính policy xử lý marketing rồi bị chặn vì consent không còn. Hãy quản trị **mục đích và operation khác** cho tiếp nhận/thực hiện quyền, với điều kiện đã được Legal/Privacy phê duyệt.

## 22. Mẫu cấu hình failure policy và runbook

Mẫu YAML này dùng để thảo luận giữa Product, Privacy, Engineering, QA và Operations. Không tự coi các trạng thái “reviewed” ở ví dụ là sự phê duyệt pháp lý thật.

~~~yaml
feature_id: "course-personalization"
business_owner: "Learning Product"
purpose_id: "P-RECOMMEND"
purpose: "Gợi ý nội dung dựa trên tiến độ học"
legal_privacy_review:
  jurisdiction: "<framework_to_verify>"
  basis_or_condition: "CONSENT_FOR_TRAINING_EXAMPLE"
  status: "pending_real_review"
data_categories:
  - "learning_progress"
  - "selected_interests"
approved_recipients:
  - "internal_recommendation_service"
policy_version: 5
safe_fallback:
  consent_unknown: "BLOCK_RECOMMENDATION_PROCESSING"
  policy_unavailable: "REVIEW_AND_BLOCK"
  vendor_unavailable: "DO_NOT_EXPORT"
  invalid_subject_scope: "BLOCK"
  presentation: "NON_PERSONALIZED_COURSE_LIST"
  preserve_other_approved_functions: true
enforcement_points:
  - "frontend_sdk_initialization"
  - "recommendation_api"
  - "event_consumer"
  - "vendor_export"
failure_controls:
  recheck_before_side_effect: true
  monotonic_consent_version: true
  idempotency: true
  retry_with_scope_revalidation: true
  dead_letter_restricted: true
  no_raw_pii_in_error_logs: true
recovery:
  owner: "SRE and Privacy Operations"
  alert_on_policy_unavailable: true
  require_reconciliation: true
  incident_escalation: "per_approved_risk_procedure"
subject_communication:
  do_not_claim_success_before_verification: true
test_cases:
  - "unknown_consent_blocks_sdk"
  - "withdrawal_blocks_queued_job"
  - "stale_cache_cannot_override_withdrawal"
  - "vendor_timeout_no_unapproved_export"
  - "recovery_does_not_replay_unapproved_events"
review_triggers:
  - "new_data_field"
  - "new_purpose"
  - "new_sdk_or_vendor"
  - "new_legal_condition"
  - "new_storage_or_backup_mode"
~~~

### Cách sử dụng trong quy trình

Product xác nhận chức năng chính và fallback; Privacy/Legal xác định hoạt động nào cần consent hay điều kiện khác; Engineering gắn enforcement; SRE chuẩn bị runbook; QA thử failure modes. Khi một bên không thể xác minh điều kiện, giữ trạng thái **pending review** và không triển khai side effect có nguy cơ cao trước khi đủ điều kiện.

## 23. Tình huống A — Nền tảng học trực tuyến bị mất consent service

### Bối cảnh

Nền tảng có hai hoạt động:

- **P-LEARN:** Hiển thị tiến độ cho học viên theo điều kiện xử lý riêng đã được xác minh.
- **P-RECOMMEND:** Cá nhân hóa gợi ý từ tiến độ, dựa trên consent theo giả định của tình huống.

Lúc 10:00, dịch vụ consent timeout trong 20 phút. Một số phiên đã có trạng thái WITHDRAWN, số khác chưa từng đồng ý. Job gợi ý chạy định kỳ; UI có SDK cá nhân hóa và SDK được thiết kế để gửi sự kiện mặc định.

### 23.1. Thiết kế thiếu an toàn

Backend fallback sang GRANTED; SDK tải trước khi tra consent; job lấy cache từ ngày trước; khi phục hồi hệ thống gửi tất cả sự kiện đã buffer trong khoảng lỗi.

Hậu quả tiềm ẩn: học viên bị lập hồ sơ dù chưa đủ điều kiện; dữ liệu được truyền cho mục đích và bên nhận ngoài lựa chọn; việc điều tra khó vì audit chỉ ghi success.

### 23.2. Thiết kế an toàn hơn

| Thành phần | Khi consent service bình thường | Khi consent service lỗi |
| --- | --- | --- |
| Course page | Hiển thị tiến độ P-LEARN theo cơ sở riêng | Vẫn phục vụ P-LEARN nếu điều kiện riêng đã được xác minh |
| UI cá nhân hóa | Chỉ bật khi đủ điều kiện P-RECOMMEND | Hiển thị danh sách nội dung chung, không tự tính hồ sơ |
| SDK | Khởi tạo sau kết luận hợp lệ | Không tải/chạy phần tracking thuộc P-RECOMMEND |
| Backend recommender | Kiểm tra consent và scope | BLOCK/REVIEW; không xuất dữ liệu mới |
| Job hàng đợi | Kiểm tra lại trước side effect | Không gửi bù event đã phát sinh khi chưa đủ điều kiện |
| Audit | Ghi decision và outcome riêng | Ghi mã lỗi, scope và status tối thiểu; cảnh báo SRE/Privacy |
| Phục hồi | Có source of truth và version | Đồng bộ lại trạng thái mới nhất, không ghi đè WITHDRAWN bằng GRANTED cũ |

### 23.3. Điều phải chứng minh trong test

1. Trình duyệt chưa có consent phù hợp **không phát request tracking** khi trang được tải.
2. Người đã WITHDRAWN không bị gán lại GRANTED sau khi cache phục hồi.
3. Không có hồ sơ mới được tạo trong P-RECOMMEND khi trạng thái chưa xác minh.
4. Chức năng xem bài học chung còn hoạt động nếu độc lập về điều kiện.
5. Log và báo lỗi không chứa tiến độ học, email hoặc token thừa.

### 23.4. Giới hạn kết luận

Không thể tuyên bố “không dữ liệu nào bị xử lý” chỉ vì job trả BLOCK: cần kiểm tra **SDK phía client, data flow, queue, export và nhà cung cấp**. Những xử lý đã diễn ra trong thời gian lỗi, nếu có, cần điều tra và khắc phục theo đánh giá rủi ro và nghĩa vụ áp dụng.

## 24. Tình huống B — Sàn thương mại điện tử xử lý rút đồng ý và xóa dữ liệu

### Bối cảnh

Khách Lan vừa rút đồng ý nhận ưu đãi và yêu cầu xóa hồ sơ quảng cáo. Doanh nghiệp có CRM, nền tảng email A, hệ thống analytics B, hàng đợi chiến dịch, chứng từ giao dịch và backup. Khi yêu cầu được gửi:

- Consent store đã ghi WITHDRAWN.
- API vendor A timeout, chưa biết đã nhận instruction chưa.
- Vendor B trả HTTP 202, còn task chờ.
- Worker chiến dịch vẫn có message được enqueue từ trước.
- Một job backup đêm sẽ khôi phục snapshot vào môi trường thử nghiệm.

### 24.1. Phương án không an toàn

Đổi màn hình “đã xóa tất cả”, bỏ qua vendor timeout, tiếp tục gửi email queued, restore dữ liệu vào môi trường thử nghiệm và để marketing job tạo lại hồ sơ.

### 24.2. Phương án an toàn

1. **Ghi trạng thái có thẩm quyền:** withdrawal và request được lưu với version/case ID, xác nhận chính xác điều đã nhận.
2. **Chặn marketing ngay tại điểm gửi:** Consumer kiểm tra trạng thái trước side effect, không phụ thuộc vào thời điểm enqueue.
3. **Chia dữ liệu theo mục đích:** Hồ sơ quảng cáo, đơn hàng, chứng từ và hoạt động bảo mật được đánh giá riêng; không xóa toàn bộ không xét căn cứ.
4. **Theo dõi từng vendor:** A là UNCONFIRMED, B là ACCEPTED/PENDING; không đổi thành VERIFIED.
5. **Retry có giới hạn:** Sử dụng instruction ID và version để tránh xử lý trùng hoặc nhầm tenant.
6. **Giám sát dữ liệu dẫn xuất:** Chặn segment và job tái tạo profile không còn được phép.
7. **Kiểm soát restore:** Môi trường thử nghiệm không được khôi phục dữ liệu cá nhân thật ngoài điều kiện phù hợp; nếu có bản restore được phép, áp dụng các quyết định cần thiết trước khi dùng.
8. **Phản hồi trung thực:** Cho khách biết phần đã ghi nhận, phần đã xử lý, phần đang theo dõi và những hồ sơ có căn cứ tiếp tục lưu theo luật.

### 24.3. Các trạng thái nên ghi

| Đối tượng | Trạng thái | Bước kế tiếp |
| --- | --- | --- |
| Consent cho P-ADS | WITHDRAWN/version mới nhất | Chặn xử lý mới cho mục đích này |
| CRM profile | DELETE_APPROVED hoặc REVIEW theo phạm vi | Xóa/hạn chế và verify |
| Email A | UNCONFIRMED | Đối chiếu instruction ID, escalation |
| Analytics B | ACCEPTED_NOT_VERIFIED | Theo dõi job, dữ liệu dẫn xuất và bằng chứng |
| Marketing queue | MUST_RECHECK | Bỏ message không còn được phép |
| Chứng từ giao dịch | LEGAL_REVIEW/RESTRICTED_RETENTION nếu hợp lệ | Xác minh nghĩa vụ, thời hạn và quyền |
| Backup/test environment | RESTORE_GUARD_REQUIRED | Không tái tạo dữ liệu vượt phạm vi |

### Bài học

Một workflow an toàn không nhất thiết hoàn tất mọi thứ trong một transaction. Nó phải **giữ quyết định đúng, ngăn side effect sai, biết phần nào chưa được xác minh và khép vòng xử lý**.

## 25. Tình huống C — Lỗi phân quyền và yêu cầu truy cập hồ sơ nhân viên

Một hệ thống HR cho phép quản lý xem thông tin nhân viên thuộc bộ phận mình. Sau đợt triển khai, dịch vụ kiểm tra phạm vi bộ phận bị lỗi. Đội vận hành đề xuất tạm bỏ filter theo phòng ban để quản lý không bị gián đoạn công việc.

### Vấn đề

Nếu bỏ filter, người quản lý có thể xem lương, nghỉ phép, thông tin liên hệ hoặc hồ sơ của nhân viên ở bộ phận khác. Đây là lỗi **phân quyền và quyền riêng tư** có hậu quả cao.

### Cách xử lý có kiểm soát

- Chặn truy cập dữ liệu nhạy cảm nếu không thể xác minh quyền và scope.
- Có thể duy trì trang thông tin nội bộ chung không chứa dữ liệu cá nhân ngoài phạm vi.
- Chỉ cho bộ phận được ủy quyền dùng đường xử lý khẩn đã phê duyệt nếu thật sự cần; ghi nhận thẩm quyền, phạm vi, thời gian và kiểm tra sau sự kiện.
- Không tự gán quyền cao hơn hoặc lưu bản xuất dữ liệu HR “để dùng tạm”.
- Kiểm tra server-side row-level/attribute-level authorization, tenant/department binding, dữ liệu cache và truy vấn trực tiếp.

### Tiêu chí test

1. Khi policy service lỗi, manager A **không thể xem** dữ liệu manager B quản lý.
2. API trực tiếp không thể bỏ filter bằng sửa parameter phía client.
3. Log lỗi không ghi lương, hồ sơ y tế hoặc PII thô.
4. Một kênh hỗ trợ khẩn có thẩm quyền (nếu được thiết kế) không làm mở quyền chung cho tất cả người dùng.
5. Sau khi khôi phục, không còn token, cache hay quyền tạm được duy trì ngoài thời hạn được duyệt.

## 26. Kiểm thử lỗi có chủ đích: fault injection và chaos testing

Lỗi thường xuất hiện ở **ranh giới** giữa hệ thống, vì thế kiểm thử thành công nghiệp vụ chưa đủ. Cần thử các trạng thái lỗi, dùng dữ liệu giả và xác minh hành vi tại nơi dữ liệu thật có thể được ghi, truyền hoặc tiết lộ.

### 26.1. Ma trận kiểm thử tối thiểu

| Mã test | Lỗi tạo ra | Kết quả mong đợi |
| --- | --- | --- |
| F-01 | Consent service timeout trước khi mở trang | Không tải/gửi SDK theo dõi dựa trên consent; chức năng độc lập không bị chặn nhầm |
| F-02 | Consent UNKNOWN | Không xử lý cho mục đích cần consent |
| F-03 | Người dùng DENIED nhưng client gửi consent=true | Backend không tin input client, chặn thao tác |
| F-04 | WITHDRAWN version mới, GRANTED version cũ đến muộn | Không đảo ngược withdrawal |
| F-05 | Job enqueue khi hợp lệ, chạy sau withdrawal | Consumer kiểm tra lại và không tạo side effect trái phạm vi |
| F-06 | Policy purpose không tồn tại | BLOCK/REVIEW; không tự gán purpose tổng quát |
| F-07 | IAM service timeout | Không rò dữ liệu ngoài quyền hoặc nhầm tenant |
| F-08 | Request có trường ngoài schema | Không lưu trường dư vào DB, queue hoặc log |
| F-09 | Exception có dữ liệu canary mô phỏng | Log và crash report không chứa giá trị canary bị cấm |
| F-10 | Vendor export nhận 429/5xx | Không đổi người nhận sang endpoint không được duyệt; retry đúng scope |
| F-11 | Vendor gửi HTTP 202 | Không đánh dấu VERIFIED khi mới được chấp nhận |
| F-12 | Webhook vendor giả mạo | Callback bị từ chối; không ghi trạng thái hoàn tất |
| F-13 | Gửi duplicate instruction xóa | Không xóa nhầm hoặc nhân đôi side effect |
| F-14 | Xóa DB thành công, index thất bại | Case PARTIAL; kiểm tra hiển thị và retry |
| F-15 | DSAR intake chính bị lỗi | Kênh dự phòng có kiểm soát ghi nhận request/mốc thời gian nếu triển khai |
| F-16 | Vendor không phản hồi sắp tới deadline | Alert và escalation, không tự gia hạn hoặc đóng case |
| F-17 | Retention worker ngừng chạy | Phát hiện job bỏ lỡ; backfill có kiểm tra ngoại lệ |
| F-18 | Restore snapshot trước yêu cầu xóa | Không tái kích hoạt dữ liệu phải xóa trước khi áp dụng lại quyết định |
| F-19 | DLQ replay dữ liệu cũ | Recheck policy, purpose, consent/version và TTL |
| F-20 | Processor/subprocessor không xác nhận | Trạng thái mở và bằng chứng thiếu được hiển thị, không báo tất cả xong |
| F-21 | Feature flag tắt UI nhưng worker vẫn chạy | Phát hiện sự kiện và chặn pipeline |
| F-22 | Dữ liệu AI dẫn xuất còn ở feature store | Phát hiện lineage và chuyển review/xử lý phù hợp |
| F-23 | User không có tài khoản gửi yêu cầu | Có đường tiếp nhận/xác minh tương xứng |
| F-24 | Khôi phục sau sự cố làm bật lại config SDK mặc định | Regression test xác minh payload/recipient sau restart |

### 26.2. Cách quan sát kết quả

Kiểm tra Network, API gateway, database, queue, audit, pipeline, data warehouse và những đích chia sẻ được phép quan sát. Đối với việc chứng minh “không xử lý”, không chỉ dựa vào **thiếu một event**; cần test tại những điểm side effect có thể xảy ra, xem dữ liệu phát sinh thực tế và ghi giới hạn kiểm tra.

### 26.3. Fault injection phải an toàn

Không cố tình làm rò dữ liệu hoặc phá workflow quyền thật trong production chỉ để test. Dùng sandbox/canary giả lập, phân quyền và cửa sổ thử nghiệm phù hợp; những hệ thống có dữ liệu nhạy cảm hoặc yêu cầu có deadline cần kiểm soát rủi ro riêng. Test chaos được phép phải có rollback và owner, không tự mở rộng phạm vi truy cập.

### 26.4. Tiêu chí pass

Một test được coi PASS khi có bằng chứng rằng:

1. Bất biến phù hợp **không bị phá** ở điểm xử lý thực tế.
2. Phần chức năng hợp lệ vẫn hoạt động hoặc được thông báo là tạm dừng đúng cách.
3. Lỗi được phát hiện bằng dữ liệu quan sát đủ tin cậy.
4. Retry/recovery không tạo xử lý ngoài phạm vi hay khôi phục trạng thái cũ.
5. Người phụ trách biết điểm mở, deadline và cách đóng sau xác minh.

## 27. Quy trình vận hành khi lỗi quyền riêng tư xảy ra

### 27.1. Nhận diện và phân loại

Phân biệt lỗi dịch vụ thông thường với nghi vấn sử dụng dữ liệu sai mục đích, tiết lộ trái quyền, mất dữ liệu hoặc không đáp ứng quyền. Một số sự cố kỹ thuật **không** có tác động quyền riêng tư; ngược lại có sai lệch quyền riêng tư dù mọi API trả 200.

### 27.2. Hạn chế tác động

Chặn luồng tracking/export/job phụ có nghi vấn; thu hẹp quyền; ngắt hoặc đổi cấu hình tích hợp theo phương án đã review. **Không xóa bằng chứng quan trọng hoặc dữ liệu thuộc nghĩa vụ giữ hợp lệ một cách tùy tiện**. Với hoạt động thiết yếu, kích hoạt mode dự phòng được thiết kế trước.

### 27.3. Giữ bằng chứng tối thiểu

Ghi thời điểm, phiên bản cấu hình, job ID, event ID, phạm vi dữ liệu/bên nhận và những kết quả đã kiểm chứng. Tránh nhân bản full payload hoặc gửi dữ liệu thật qua kênh chat không được phê duyệt. Nếu cần điều tra sâu, dùng quyền và quy trình truy cập được kiểm soát.

### 27.4. Đánh giá rủi ro và nghĩa vụ

Security/Privacy/Legal xem nhóm chủ thể, dữ liệu, phạm vi, hậu quả, khả năng nhận diện, bên nhận, điều kiện xử lý và nghĩa vụ báo cáo/thông báo theo luật áp dụng. Không coi mọi cảnh báo thành sự cố phải thông báo; cũng không bỏ qua chỉ vì chưa phát hiện hacker.

### 27.5. Khắc phục và xác minh

Sửa policy/SDK/job, kiểm tra dữ liệu đã phát sinh và các bên nhận, xử lý bản sao, phục hồi đúng trạng thái, chạy regression và ghi kết quả. Khi có thay đổi phạm vi, cập nhật thông báo/quyền và tài liệu tương ứng sau đánh giá.

### 27.6. Học từ sự cố

Thêm failure test và monitoring vào pipeline, cập nhật FMEA, runbook, checklist vendor, trách nhiệm owner. Đừng chỉ restart service nếu lỗ hổng nằm ở nhánh cho phép mặc định hay xóa thất bại không được phát hiện.

## 28. Trách nhiệm giữa các nhóm

| Vai trò | Khi thiết kế | Khi xảy ra lỗi |
| --- | --- | --- |
| **Product/Business** | Xác định kết quả chính, mục đích phụ, fallback chấp nhận được, UX | Quyết định ưu tiên tính năng và thông điệp người dùng trong phạm vi phê duyệt |
| **Legal/Privacy** | Xác minh điều kiện, quyền, ngoại lệ, thời hạn, PIA/DPIA khi cần | Đánh giá ảnh hưởng tới chủ thể, căn cứ, nghĩa vụ phản hồi và khắc phục |
| **Security** | Threat model, phân quyền, tenant isolation, log an toàn, thiết kế incident | Điều tra truy cập/tiết lộ, giới hạn tác động và kiểm chứng an ninh |
| **Backend/Platform** | Policy enforcement, API contract, version, transaction, outbox | Chặn side effect, sửa race, replay/reconcile, xác minh kỹ thuật |
| **Frontend/UX** | Chặn SDK phụ trước điều kiện, lựa chọn rõ, trạng thái lỗi trung thực | Kiểm tra request browser và tránh nhắc người dùng cung cấp dữ liệu thừa |
| **Data/Analytics/ML** | Dataset/lineage, schema, purpose gating cho job và model | Dừng tác vụ ngoài phạm vi, kiểm tra dữ liệu dẫn xuất, output và bản sao |
| **SRE/Operations** | Monitoring, DR/restore, retry, runbook, circuit breaker | Khôi phục đúng chính sách, theo dõi deadline và lỗi hệ thống |
| **Vendor Management** | DPA, API xử lý quyền, SLA, subprocessor và kênh escalation | Đối chiếu vendor, lấy bằng chứng, xử lý điểm mở |
| **QA** | Negative tests, failure injection, concurrency, recovery cases | Kiểm thử sửa lỗi, chống regression và xác nhận tiêu chí pass |
| **Support/DSAR Operations** | Kênh quyền, xác minh, deadline, mẫu phản hồi | Không để mất yêu cầu, giao tiếp đúng trạng thái và escalation |

### Nguyên tắc ra quyết định

Nếu Product muốn “bật tracking tạm khi consent API lỗi” vì chỉ số bị giảm, Engineering không nên tự phê duyệt. Nhóm phải xem mục đích, điều kiện pháp lý, tác động, khả năng giảm chức năng, rủi ro và giải pháp. Một cơ chế đã được thiết kế và phê duyệt trước khi lỗi xảy ra sẽ ít rủi ro hơn quyết định tức thời khi đang chịu áp lực.

## 29. Sai lầm phổ biến và cách tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Fail-open mọi request khi dependency timeout | Cho xử lý/tiết lộ ngoài điều kiện | BLOCK/REVIEW cho side effect cần kiểm tra, fallback theo purpose |
| Fail-closed toàn ứng dụng dù chỉ SDK quảng cáo lỗi | Làm gián đoạn hoạt động hợp lệ và quyền chủ thể | Graceful degradation theo chức năng, không theo trạng thái toàn cục |
| Cho consent cũ sống mãi trong cache | Tiếp tục processing sau withdrawal | Monotonic version, invalidation, recheck sát side effect |
| Coi client consent=true là căn cứ | Dễ giả mạo và vượt scope | Authoritative server-side state, kiểm chứng phạm vi |
| Chặn ở frontend, backend vẫn gửi dữ liệu | Theo dõi diễn ra dù UI tắt | Enforce cả điểm khởi tạo SDK và nơi xử lý server |
| Ghi raw payload khi lỗi | Tạo kho PII và token thừa | Structured minimal logging, redaction và test canary |
| Khi lỗi vendor chuyển sang email cá nhân | Lộ dữ liệu ngoài kênh được duyệt | Kênh dự phòng có bảo vệ và thẩm quyền |
| Retry mọi event sau sự cố | Replay dữ liệu đã hết mục đích/đồng ý | Re-evaluate condition, TTL, version, idempotency |
| HTTP 200 nghĩa là đã xóa | Bản sao và job có thể chưa xử lý | ACK/EXECUTED/VERIFIED riêng, reconciliation |
| Retention job ngừng nhưng không cảnh báo | Giữ dữ liệu quá hạn | Monitoring, backfill có kiểm soát, owner |
| Restore database mà không restore privacy state | Dữ liệu đã xóa/withdrawn bị tái sinh | Restore guard, ledger và version checks |
| Dùng legal hold chung để tránh xóa | Giữ dữ liệu vô thời hạn ngoài phạm vi | Review bằng nguồn luật, dataset, thời hạn và owner |
| Không test wrong-tenant/wrong-subject | Lộ hoặc xóa nhầm dữ liệu | Authz server-side, field/tenant binding, negative tests |
| Dashboard luôn hiện màu xanh nếu thiếu event | Che khuất hệ thống không quan sát được | Ghi UNKNOWN/MISSING_EVIDENCE và coverage |
| Phản hồi “đã hoàn tất” khi mới enqueue | Thông tin sai về quyền và trạng thái | Bằng chứng per-system, trả lời đúng thực tế |
| Chỉ sửa mã, bỏ cập nhật runbook và vendor | Lỗi tái diễn ở luồng phụ | Thay đổi tài liệu, hợp đồng, test và monitoring |

## 30. Bài tập thực hành

### Bài tập A — Ứng dụng đọc báo mất trạng thái đồng ý

Ứng dụng hỏi người đọc có muốn xem quảng cáo cá nhân hóa không. Khi consent service down, website vẫn cần hiển thị tin tức công khai. SDK quảng cáo mặc định tự gửi ID thiết bị trước khi hiện banner.

**Yêu cầu:**

1. Tách chức năng đọc tin và quảng cáo cá nhân hóa theo mục đích.
2. Chọn fallback cho từng chức năng khi consent UNKNOWN.
3. Vẽ thứ tự tải script, kiểm tra condition, cho phép/chặn event.
4. Viết ít nhất năm test, gồm browser Network và server-side.
5. Giải thích vì sao không được buffer thông tin cá nhân trước khi có điều kiện rồi gửi bù.

**Gợi ý:** Phần đọc nội dung có thể tiếp tục theo điều kiện riêng đã xác minh; quảng cáo cá nhân hóa dựa trên consent phải chặn tracking khi chưa đủ điều kiện. Kiểm tra các thuộc tính tự động SDK tạo ra.

### Bài tập B — Rút đồng ý lúc job đang chờ

Người dùng rút consent quảng cáo lúc 12:00. Job phân nhóm tạo lúc 09:00 sẽ chạy lúc 23:00. Cache vùng A có WITHDRAWN version 12; vùng B còn GRANTED version 11.

**Yêu cầu:**

1. Thiết kế source of truth và giao thức version.
2. Chỉ ra thời điểm consumer phải kiểm tra lại.
3. Chọn hành vi khi consent store timeout.
4. Đề xuất cách tránh job cũ tạo lại profile sau khi đã xóa.
5. Viết test out-of-order, duplicate và recovery.

**Gợi ý:** Không dùng cache cũ làm căn cứ cho tác vụ mới; version mới không bị ghi đè; chặn side effect khi điều kiện chưa được xác minh, không chặn hoạt động có cơ sở độc lập.

### Bài tập C — Nhà cung cấp email trả ACK nhưng không xóa

Một công ty gửi chỉ dẫn xóa contact đến processor email. API trả HTTP 202, nhưng service thực thi báo lỗi ở một subprocessor. Đồng thời, team Support đã báo người dùng “dữ liệu của bạn đã được xóa hoàn toàn”.

**Yêu cầu:** Thiết kế trạng thái per-vendor, cách sửa thông tin đã gửi sai, owner escalation, bằng chứng cần lấy và tiêu chí đóng case. Nêu biện pháp ngăn sự cố tương tự.

**Gợi ý:** ACK không phải VERIFIED. Ghi PARTIAL/OPEN, sửa thông tin theo quy trình, kiểm tra bản sao và xác nhận subprocessor, thiết kế test cả timeout và hồi đáp sai.

### Bài tập D — Retention và backup trong doanh nghiệp

Một hệ thống nhân sự phải xóa một số dữ liệu đã hết mục đích theo chính sách được duyệt. Scheduler xóa lỗi trong hai tuần; một số bản ghi thuộc legal hold có phạm vi rất hẹp; đội SRE khôi phục bản backup cũ vào môi trường thử nghiệm.

**Yêu cầu:**

1. Vẽ data flow và nơi bản ghi có thể tồn tại.
2. Phân biệt dữ liệu thuộc legal hold với dữ liệu phải xử lý hết hạn.
3. Đề xuất alert, retry, backfill, quyền truy cập và restore guard.
4. Đưa ra ít nhất ba ca kiểm thử dữ liệu tái sinh.
5. Giải thích vì sao “backup không xóa được” không tự thay thế đánh giá pháp lý.

**Gợi ý:** Legal hold phải có phạm vi, lý do, owner và điểm review. Dữ liệu ngoài phạm vi không được giữ vô thời hạn vì scheduler lỗi; restore phải xét quyền và trạng thái đã cập nhật.

### Bài tập E — Nhầm tenant trong API xuất dữ liệu

Hai doanh nghiệp A và B dùng chung một SaaS. API export dùng recordId theo số nhưng không ràng buộc tenant. Khi auth service timeout, hệ thống cho phép truy vấn bằng recordId để “không làm gián đoạn báo cáo”.

**Yêu cầu:** Mô tả rủi ro, bất biến về tenant, cách fail-closed, fallback chức năng và test negative authorization. Thiết kế error response không làm lộ sự tồn tại của hồ sơ thuộc B.

**Gợi ý:** RecordId không chứng minh quyền. Không trả dữ liệu khi chưa xác minh caller, tenant và scope; có thể hiển thị thông báo an toàn hoặc báo cáo tổng hợp thực sự độc lập nếu có điều kiện được duyệt.

### Bài tập F — Dữ liệu học viên dùng cho AI khi pipeline lỗi

Một mô hình đề xuất mới lấy tiến độ học, dữ liệu click và ticket hỗ trợ. Khi dịch vụ xác minh policy không hoạt động, nhóm Data gán mọi bản ghi vào mục đích “cải thiện dịch vụ” để huấn luyện tiếp. Một số học viên đã từ chối xử lý cá nhân hóa.

**Yêu cầu:** Phân tách mục đích, nguồn dữ liệu, dữ liệu dẫn xuất, quyền và điều kiện; thiết kế fallback; nêu cần đánh giá model/feature store nào; đề xuất test kỹ thuật ngăn hồ sơ trái phạm vi đi vào training.

**Gợi ý:** Không đổi nhãn cơ sở cho dữ liệu đã có nhằm né kiểm soát. Hoãn tác vụ huấn luyện cần điều kiện cho đến khi được xác minh; giữ các chức năng học tập độc lập hoạt động khi phù hợp.

### Thang tự đánh giá

Với mỗi tiêu chí, cho **0 = chưa làm, 1 = cần hỗ trợ, 2 = giải thích và chứng minh được**:

| Tiêu chí | Minh chứng đạt 2 điểm |
| --- | --- |
| Phạm vi và căn cứ | Tách được từng mục đích, dữ liệu, chủ thể, bên nhận và điều kiện |
| Failure model | Liệt kê lỗi tại client, API, queue, DB, vendor và recovery |
| Hành vi fallback | Chọn được block/degrade/review/retry đúng theo side effect |
| Kiểm soát tính nhất quán | Có version, recheck, idempotency và chống race |
| Bằng chứng và UX | Không báo hoàn tất sai; log tối thiểu và quyền được theo dõi |
| Kiểm thử & vận hành | Test lỗi, alert, owner, escalation và phục hồi đã xác minh |

Mục tiêu tự học gợi ý **10/12 điểm**, với ít nhất hai negative tests có bằng chứng; đây **không** phải chứng nhận tuân thủ pháp luật.

## 31. Checklist review trước phát hành

- [ ] Có mục đích cụ thể, cơ sở/điều kiện được xác minh cho từng hoạt động.
- [ ] Đã nhận diện dữ liệu, nhóm chủ thể, bên nhận, tác vụ không thể đảo ngược và rủi ro.
- [ ] Có failure-mode inventory bao gồm timeout, stale cache, sai phiên bản, duplicate, race, partial failure và restore.
- [ ] Chọn hành vi fallback theo từng purpose/operation, không gắn một chính sách global cho mọi dữ liệu.
- [ ] Hoạt động phụ cần consent không chạy khi consent chưa đủ điều kiện hoặc không xác minh được.
- [ ] Frontend không tải/chạy SDK tracking trước khi đủ điều kiện tương ứng.
- [ ] Backend kiểm tra policy, quyền và tenant ở điểm thực thi tin cậy; không tin dữ liệu client tự khai.
- [ ] Chức năng hợp lệ độc lập có đường suy giảm thích hợp, không bị chặn nhầm bởi lỗi marketing.
- [ ] Schema input/output và error handling không thu/lộ trường dữ liệu ngoài hợp đồng.
- [ ] Queue/batch recheck điều kiện trước side effect; có version monotonic, idempotency và TTL/retry phù hợp.
- [ ] DLQ, debug log, crash report và telemetry không thành kho chứa PII thô ngoài mục đích.
- [ ] Export/vendor có xác thực, field/recipient allowlist và trạng thái ACK–EXECUTED–VERIFIED riêng.
- [ ] DSAR có kênh tiếp nhận, trạng thái, deadline và fallback an toàn khi hệ thống chính lỗi.
- [ ] Xóa, retention và legal hold có per-dataset scope, owner, bằng chứng và xử lý phần thất bại.
- [ ] Backup/restore không vô tình tái kích hoạt dữ liệu đã được xử lý xóa/hạn chế hợp lệ.
- [ ] Dữ liệu dẫn xuất/AI được rà soát theo lineage và tính liên quan đến cá nhân.
- [ ] Người dùng thấy thông báo trạng thái đúng, không bị ép chia sẻ thêm dữ liệu để vượt lỗi.
- [ ] Có decision evidence, execution evidence và reconciliation evidence với giới hạn quan sát rõ ràng.
- [ ] Có fault-injection tests bao gồm những thao tác phải **không xảy ra**.
- [ ] Có SRE/Privacy/Security runbook, mức ưu tiên, owner, escalation và kiểm tra sau khắc phục.
- [ ] Khi thêm SDK, vendor, model, purpose hoặc luật mới, failure policy và test được review lại.

### Tiêu chí hoàn thành

Một người review chưa tham gia triển khai có thể chọn bất kỳ thao tác xử lý nào rồi lần theo:

**Purpose → điều kiện xử lý → dữ liệu/chủ thể/bên nhận → failure modes → bất biến → fallback → nơi thực thi → trạng thái sau lỗi → bằng chứng → phương án phục hồi → người chịu trách nhiệm**.

Nếu không xác minh được một mắt xích quan trọng, phải ghi **điểm mở và người phụ trách**, không tự cho phép side effect chỉ vì thiếu thông tin. Checklist chỉ là công cụ thiết kế và đánh giá kỹ thuật, không tự chứng nhận toàn bộ hoạt động hợp pháp.

## 32. Câu hỏi tự kiểm tra

1. Fail-open, fail-closed, graceful degradation và fail-safe recovery khác nhau ra sao?
2. Vì sao “cứ lỗi là dừng toàn bộ dịch vụ” không phải nguyên tắc Privacy by Design hoàn chỉnh?
3. Nếu consent service timeout, khi nào phải chặn tracking và chức năng nào vẫn có thể tiếp tục?
4. Vì sao kiểm tra consent ở frontend không đủ bảo vệ batch và API?
5. Điều gì khiến cache GRANTED cũ nguy hiểm sau WITHDRAWN?
6. Vì sao dữ liệu trong dead-letter queue vẫn cần purpose, quyền và retention?
7. API trả HTTP 200 hoặc 202 có chứng minh vendor đã xóa dữ liệu chưa?
8. Nếu xóa database chính thành công nhưng search index còn dữ liệu, case nên có trạng thái gì?
9. Làm sao tránh restore backup tái tạo dữ liệu đã xử lý xóa hợp lệ?
10. Vì sao việc ghi mọi request body vào log khi lỗi làm tăng rủi ro riêng tư?
11. Bất biến phân quyền tenant cần được kiểm thử thế nào khi IAM lỗi?
12. Nếu có một ngoại lệ pháp lý thực sự, có thể dùng ngoại lệ đó để bật tất cả tracking không?
13. Transactional outbox giúp giải quyết vấn đề gì, và nó **không** bảo đảm điều gì?
14. Vì sao replay tất cả message khi hệ thống phục hồi là nguy hiểm?
15. Cần phân biệt bằng chứng policy decision, execution và reconciliation như thế nào?
16. Một kênh DSAR dự phòng nên bảo vệ những yếu tố nào?
17. Khi job xóa theo lịch lỗi, vì sao không được mặc định giữ dữ liệu vô thời hạn?
18. Tại sao một tính năng AI có thể cần dừng đầu ra cá nhân hóa trong lúc kiểm tra policy?
19. Những sự kiện nào phải kích hoạt review failure policy sau phát hành?
20. Khi nào cần phối hợp Security, Privacy/Legal, Product và vendor trong một sự cố?

**Gợi ý trả lời:** Thiết kế an toàn phụ thuộc thao tác và hậu quả; chặn những side effect chưa đủ điều kiện nhưng duy trì chức năng hợp lệ độc lập qua degraded mode. Dùng policy có version, kiểm tra ở nơi thực thi và recheck trước side effect; không tin client hoặc snapshot cũ. Theo dõi ACK–EXECUTED–VERIFIED, retry idempotent, tránh replay trái phạm vi, audit metadata tối thiểu và có restore guard. Yêu cầu quyền có đường tiếp nhận, deadline và phản hồi trung thực. Những trường hợp ngoại lệ phải được xác minh theo luật và mục đích riêng, không phải giấy phép bypass toàn bộ.

## 33. Tài liệu tham khảo và định hướng đọc thêm

1. **Regulation (EU) 2016/679 (GDPR)** — đặc biệt **Điều 5** về nguyên tắc xử lý, **Điều 25** về bảo vệ dữ liệu theo thiết kế và mặc định, **Điều 28** về quan hệ với bên xử lý và **Điều 32** về bảo mật xử lý: [Văn bản GDPR tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **NIST Privacy Framework** — khung quản lý rủi ro quyền riêng tư giúp kết nối hoạt động xử lý, quản trị và kiểm soát trong vòng đời hệ thống: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
3. **OWASP Cheat Sheet Series** — các hướng dẫn thực hành về xử lý lỗi, logging và kiểm soát truy cập an toàn: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/). Khi tham khảo cần chọn đúng bài và phiên bản liên quan.
4. **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 của Việt Nam**, hiệu lực từ 01/01/2026, và **Nghị định 356/2025/NĐ-CP** về biện pháp thi hành: [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm), [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160). Cần kiểm tra văn bản gốc, văn bản sửa đổi và quy định chuyên ngành khi triển khai.

Những khung trên hỗ trợ tư duy **thiết kế và đánh giá**, không cung cấp một công thức fail-open/fail-closed có hiệu lực cho mọi hoạt động. Khi yêu cầu liên quan dữ liệu nhạy cảm, trẻ em, xử lý xuyên biên giới, quyền của chủ thể hoặc nghĩa vụ lưu, phải xác minh trường hợp và luật áp dụng.

## 34. Ghi nhớ và áp dụng

**Thiết kế an toàn khi lỗi xảy ra nghĩa là lỗi kỹ thuật không được âm thầm biến thành quyền thu thập, sử dụng hoặc tiết lộ dữ liệu rộng hơn; đồng thời cũng không được làm mất quyền và nghĩa vụ cần thực hiện.** Chặn đúng side effect, giảm chức năng ở nơi có thể, giữ trạng thái có thẩm quyền, kiểm tra lại trước khi xử lý, bảo vệ log và truyền thông đúng thực tế là các biểu hiện cụ thể của *Privacy by Design*.

Trong tính năng tiếp theo, hãy chọn **một luồng có dữ liệu cá nhân và ít nhất năm lỗi có thể xảy ra**. Với mỗi lỗi, ghi **điều kiện xử lý → hậu quả → bất biến → fallback → bằng chứng → recovery**; sau đó chạy hai negative tests và một bài thử khôi phục. Khi chứng minh được rằng lỗi không tạo xử lý ngoài phạm vi, không làm mất yêu cầu quyền và được khắc phục có kiểm chứng, bạn đã biến nguyên tắc thiết kế an toàn thành một năng lực vận hành thật sự.
