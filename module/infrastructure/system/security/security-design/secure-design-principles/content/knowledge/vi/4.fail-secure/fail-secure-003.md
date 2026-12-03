# Fail open và rủi ro cấp quyền ngoài ý muốn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một hệ thống **fail open** có thể cấp quyền ngoài ý muốn khi kiểm soát bảo mật gặp lỗi.
- Phân biệt rõ quyết định **cho phép**, **từ chối** và **không thể xác định** trong xác thực, phân quyền và đánh giá chính sách.
- Phân tích các tình huống timeout, lỗi mạng, cấu hình thiếu, cache cũ và chế độ dự phòng có thể làm mất ranh giới tin cậy.
- Thiết kế nhánh xử lý lỗi theo nguyên tắc **fail secure**, **default deny**, **đặc quyền tối thiểu** và **phòng vệ chiều sâu** mà vẫn có chiến lược duy trì tính sẵn sàng.
- Xây dựng kiểm thử âm, quan sát và tiêu chí chấp nhận để phát hiện đường truy cập vô tình được mở khi có sự cố.

## 1. Fail open là gì, vì sao nguy hiểm trong phân quyền?

**Fail open** là hành vi hệ thống **tiếp tục cho phép** một hành động khi thành phần kiểm soát cần thiết bị lỗi, không phản hồi hoặc không cung cấp đủ thông tin để xác nhận hành động đó được phép. Trong bối cảnh phân quyền, fail open biến tình huống *chưa xác minh được quyền* thành *được cấp quyền*.

Ví dụ: API cho phép tải tài liệu sau khi hỏi dịch vụ phân quyền xem người gọi có quyền đọc tài liệu hay không. Nếu dịch vụ phân quyền hết thời gian chờ và API tự chuyển sang “cho phép để người dùng không bị gián đoạn”, người dùng có thể đọc tài liệu mà bình thường họ không có quyền đọc. Sự cố mạng từ một thành phần phụ trợ bị biến thành lỗ hổng tại ranh giới truy cập dữ liệu.

**Fail secure** (thường được diễn đạt là *fail closed* khi nói đến kiểm soát truy cập) yêu cầu khi điều kiện bảo mật không được xác minh đáng tin cậy, hệ thống **không thực hiện thao tác nhạy cảm**. Thay vì cấp quyền theo suy đoán, hệ thống từ chối hoặc tạm thời không phục vụ yêu cầu đó và ghi nhận sự cố để khôi phục.

| Tình huống | Fail open trong phân quyền | Fail secure trong phân quyền |
| --- | --- | --- |
| Dịch vụ chính sách trả **ALLOW** hợp lệ | Cho phép | Cho phép |
| Chính sách trả **DENY** | Thông thường từ chối, nhưng có thể bị mã bỏ qua | Từ chối |
| Dịch vụ chính sách timeout | Tự cho phép hoặc bỏ qua bước kiểm tra | Không cấp quyền; trả lỗi phụ thuộc phù hợp |
| Token không thể xác minh chữ ký | Chấp nhận dựa trên thông tin chưa kiểm chứng | Không công nhận danh tính/token đó |
| Không tìm thấy chính sách/quan hệ quyền | Suy diễn “không có cấm nghĩa là được” | Không có quy tắc cho phép hợp lệ thì từ chối |
| Cache quyền không hợp lệ/hết hạn | Dùng lại giá trị ALLOW cũ vô thời hạn | Không dùng kết quả không còn được coi là đáng tin theo chính sách |

> **Phân biệt cốt lõi:** *Không xác minh được quyền* khác với *đã xác minh rằng không có quyền*. Hệ thống cần phân biệt hai trạng thái này để trả phản hồi chính xác và vận hành hiệu quả, nhưng **cả hai đều không được dẫn tới hành động có đặc quyền**.

### Phân biệt fail open với tính sẵn sàng

Một ứng dụng có thể mất khả năng phục vụ một số yêu cầu khi thành phần phân quyền gặp sự cố. Đây là đánh đổi có thật giữa **bảo mật** và **tính sẵn sàng**, cần được xử lý bằng kiến trúc chịu lỗi thay vì bỏ kiểm tra quyền. Có thể dùng nhiều bản sao dịch vụ chính sách, giám sát, timeout hợp lý và cache quyết định với điều kiện hiệu lực rõ ràng. Không nên tự xem việc “cho qua mọi yêu cầu khi lỗi” là một giải pháp dự phòng chấp nhận được đối với dữ liệu nhạy cảm.

Tuy vậy, không phải mọi kiểm soát đều có cùng mức rủi ro. Chẳng hạn, việc tạm ngừng gửi một loại telemetry không nhạy cảm khi hệ thống quan sát gặp lỗi có thể là lựa chọn vận hành phù hợp. Đối với **xác thực, phân quyền, quyền quản trị, truy cập dữ liệu và thao tác thay đổi trạng thái quan trọng**, fail open có thể gây lộ dữ liệu hoặc thay đổi quyền không được phép. Vì vậy mỗi chế độ dự phòng phải dựa trên threat modeling và mức độ ảnh hưởng của hành động cụ thể.

## 2. Ba trạng thái quyết định quyền phải được mô hình hóa rõ ràng

Thiết kế phân quyền đáng tin cậy cần phân biệt tối thiểu ba kết quả:

1. **ALLOW:** chính sách áp dụng đã được đánh giá thành công và **cho phép rõ ràng** cho chủ thể, hành động và đối tượng hiện tại.
2. **DENY:** đánh giá thành công và xác định hành động **không được cho phép**.
3. **INDETERMINATE / ERROR:** không thể đưa ra kết luận đáng tin cậy vì timeout, lỗi cấu hình, thiếu dữ liệu cần thiết, không đọc được chính sách hoặc dịch vụ phụ thuộc không khả dụng.

Một số policy engine còn trả `NOT_APPLICABLE` khi không có chính sách phù hợp. Trong thiết kế **default deny**, trạng thái này cũng không đủ để cấp quyền.

Mệnh đề an toàn tại điểm thực thi quyền là:

```text
Chỉ thực hiện thao tác khi decision == ALLOW hợp lệ.
DENY, NOT_APPLICABLE, INDETERMINATE và ERROR đều không cấp quyền.
```

Khi xây API, có thể phân biệt mã phản hồi: chưa xác thực thường là `401`; đã xác thực nhưng bị từ chối quyền thường là `403`; dịch vụ phân quyền cần thiết đang không khả dụng có thể trả `503` (kèm khả năng thử lại phù hợp). Việc chọn mã HTTP tùy ngữ cảnh, nhưng **mã phản hồi không quyết định an toàn**: điều quan trọng là nhánh không có `ALLOW` không trả dữ liệu nhạy cảm hoặc tạo tác dụng phụ trái phép.

### Vì sao `False`, `None` và exception không thể đánh đồng?

Một API phân quyền trả kiểu Boolean có thể tạo lỗi khi người lập trình coi mọi thứ khác `False` là cho phép:

```python
# Phản ví dụ: không dùng mẫu này trong hệ thống thực.
try:
    allowed = policy_service.can_read(user_id, document_id)
except TimeoutError:
    allowed = True  # Timeout bị diễn giải thành cấp quyền.

if allowed:
    return download_document(document_id)
```

Không nhất thiết phải có dòng `allowed = True` mới phát sinh fail open. Các đường lỗi nguy hiểm khác gồm: bỏ qua middleware phân quyền khi dependency không khởi tạo được; trả về danh sách quyền trống nhưng bộ kiểm tra coi danh sách trống là “không có ràng buộc”; dùng toán tử điều kiện với giá trị mặc định `allow`; hoặc bắt mọi exception rồi gọi thẳng hàm xử lý nghiệp vụ.

Một hợp đồng API rõ ràng nên có kết quả đánh giá được định nghĩa tường minh và quy tắc **chỉ `ALLOW` mới cho phép**. Exception của dịch vụ chính sách cần được xử lý như lỗi phụ thuộc, không phải tín hiệu cho phép.

## 3. Một đường fail open điển hình qua ranh giới tin cậy

Xét hệ thống SaaS lưu trữ tài liệu của nhiều tổ chức. API `GET /documents/{id}` nhận người dùng đã đăng nhập, hỏi dịch vụ chính sách để xác định quyền đọc tài liệu thuộc tenant nào, rồi lấy nội dung từ kho lưu trữ.

```mermaid
flowchart LR
    U["Người dùng / client"] -->|"GET documentId"| A["API tài liệu"]
    A -->|"principal, action, resource, tenant"| P["Dịch vụ phân quyền"]
    P -->|"ALLOW / DENY / ERROR"| A
    A -->|"Chỉ khi ALLOW hợp lệ"| S[("Kho tài liệu riêng tư")]
    S -->|"Nội dung"| A
    A -->|"Phản hồi"| U
```

**Tài sản:** nội dung tài liệu riêng tư, quyền truy cập theo tổ chức và khả năng audit ai đã đọc dữ liệu. **Ranh giới tin cậy:** client → API; API → dịch vụ phân quyền; API → kho lưu trữ. Dù đã đăng nhập, người dùng ở tenant A không đương nhiên được đọc tài liệu của tenant B.

Kịch bản tấn công: người dùng A gửi yêu cầu đọc tài liệu của B. Bình thường, dịch vụ chính sách trả `DENY`. Trong lúc dịch vụ chính sách mất kết nối, API thực hiện fallback kiểu “tránh làm gián đoạn khách hàng” và bỏ qua kiểm tra. API vốn có danh tính máy với quyền đọc kho dữ liệu; vì vậy **nó vẫn tải được tài liệu từ storage và phát về cho A**, dù A không được phép ở cấp ứng dụng.

Ở đây, fail open là lỗi kết hợp giữa **nhánh xử lý lỗi** và **quyền của dịch vụ ở hạ tầng**. Nếu API có quyền đọc tất cả tenant, phạm vi ảnh hưởng có thể rất lớn. Chỉ thu hẹp quyền storage không thay thế được phân quyền nghiệp vụ, nhưng giúp giới hạn thiệt hại khi API gặp lỗi.

### Phân tích chuỗi rủi ro

| Bước | Điều gì xảy ra | Quyết định thiết kế có ý nghĩa |
| --- | --- | --- |
| 1. Nhận yêu cầu | Người dùng kiểm soát `documentId` trong URL | Coi `documentId` là dữ liệu không đáng tin, tra cứu tenant và chủ sở hữu trên server |
| 2. Xác thực | Token người dùng hợp lệ | Xác thực **không** tự động cấp quyền với tài liệu |
| 3. Kiểm tra quyền | Policy service timeout | Phân loại `INDETERMINATE`, không chuyển thành `ALLOW` |
| 4. Truy xuất storage | API có danh tính máy có thể đọc object | Chỉ truy xuất sau `ALLOW`; giới hạn quyền của danh tính máy |
| 5. Trả phản hồi | Nếu bỏ qua guard có thể rò rỉ tài liệu | Không trả dữ liệu nếu quyền không được xác minh |
| 6. Vận hành | Sự cố kéo dài; nhu cầu phục vụ tăng | Giám sát tỷ lệ lỗi, cảnh báo và khôi phục dịch vụ phân quyền |

Một điểm đặc biệt cần nhớ: **mã ID khó đoán không phải là cơ chế phân quyền**. Kể cả khi ID là UUID ngẫu nhiên, rò rỉ URL, log, lịch sử trình duyệt hoặc lỗi nghiệp vụ có thể để lộ ID hợp lệ. Phân quyền vẫn phải được đánh giá theo cặp chủ thể–hành động–đối tượng và bối cảnh liên quan.

## 4. Những nguyên nhân phổ biến dẫn đến cấp quyền ngoài ý muốn

### 4.1. Timeout, lỗi mạng và circuit breaker

Khi policy service chậm hoặc không phản hồi, lập trình viên đôi khi thêm nhánh `onError => allow` để giảm số lỗi người dùng nhìn thấy. Một **circuit breaker** mở khi lỗi quá nhiều có thể khiến mọi yêu cầu bỏ qua bước đánh giá nếu không có thiết kế rõ ràng. Circuit breaker chỉ quyết định có gọi thành phần phụ thuộc hay không; **nó không được tự biến yêu cầu chưa đánh giá thành yêu cầu được phép**.

Thiết kế an toàn: timeout có giới hạn, phản hồi rõ ràng về phụ thuộc không khả dụng, retry có giới hạn phù hợp với khả năng xử lý, cách ly sự cố và tăng độ sẵn sàng của policy service. Với thao tác nhạy cảm, chỉ thực thi khi có quyết định cho phép đáng tin cậy.

### 4.2. Cấu hình hoặc chính sách bị thiếu

Ví dụ: service mới được triển khai nhưng không có file chính sách, không có danh sách endpoint cần bảo vệ hoặc không xác định được tenant của tài nguyên. Nếu hệ thống diễn giải “không tìm thấy quy tắc cấm” là “cho phép”, một lỗi đóng gói có thể mở truy cập hàng loạt.

Thiết kế an toàn: dùng **default deny**, kiểm tra cấu hình bắt buộc trước khi phục vụ, khai báo rõ các hành động công khai, và từ chối thao tác cần quyền khi chính sách phù hợp vắng mặt. Danh sách endpoint công khai phải được xác định chủ đích; không nên dùng việc thiếu annotation/metadata như tín hiệu “public”.

### 4.3. Cache quyền cũ hoặc sai phạm vi

Cache có thể giảm độ trễ và giúp hệ thống chịu lỗi, nhưng quyết định `ALLOW` có thể trở nên sai sau khi người dùng bị thu hồi quyền, chuyển tenant hoặc tài nguyên đổi chủ sở hữu. Ngoài ra, khóa cache chỉ chứa `userId` mà thiếu `documentId`, `action` hoặc `tenantId` có thể tái sử dụng quyền cho đối tượng khác.

Thiết kế an toàn: khóa cache gắn với đầy đủ bối cảnh cần thiết; quyết định có giới hạn hiệu lực; cơ chế cập nhật hoặc vô hiệu hóa khi quyền thay đổi; kiểm soát phiên bản chính sách và mô hình thu hồi. **Không tự động dùng quyền cũ vô thời hạn** khi policy service gặp lỗi. Nếu có chế độ dùng cache hợp lệ khi dependency bị gián đoạn, phải xác định rõ giới hạn thời gian, loại hành động, mức nhạy cảm, yêu cầu thu hồi và rủi ro còn lại. Với thao tác quản trị hoặc truy cập dữ liệu rất nhạy cảm, thường cần đánh giá mới hoặc bằng chứng quyền còn hiệu lực theo chính sách chặt chẽ.

### 4.4. Tin vào header hoặc danh tính do client tự khai

Một proxy có thể gắn `X-User-Id` hoặc `X-Role` sau khi xác thực. Nếu API cho phép client ngoài tự gửi cùng header mà không có ranh giới tin cậy và cơ chế xác nhận nguồn, client có thể tự nhận quyền admin. Khi proxy gặp lỗi hoặc bị bypass, API cũng có thể thiếu thông tin nhưng lại chọn vai trò mặc định quá cao.

Thiết kế an toàn: phân biệt header do thành phần đáng tin phát hành với dữ liệu client; xác thực nguồn tại ranh giới dịch vụ, loại bỏ các header nhạy cảm do client tự cung cấp ở điểm vào, và không suy ra quyền từ giá trị chưa xác minh.

### 4.5. Xử lý lỗi quá rộng

Mã kiểu `except Exception: continue`, `catch (...) { next(); }` hoặc một fallback chung cho mọi lỗi có thể bỏ qua cả ngoại lệ xác thực, timeout và lỗi lập trình. Một middleware hỏng khi khởi động nhưng vẫn cho request đi tiếp có thể khiến route được phục vụ không còn guard.

Thiết kế an toàn: xử lý các loại lỗi dự kiến một cách tường minh; không nuốt lỗi bảo mật; khởi động thất bại hoặc không nhận lưu lượng cho đến khi cấu hình quan trọng sẵn sàng. Các lỗi chưa biết phải kết thúc yêu cầu theo hướng không phát dữ liệu hay thực thi tác vụ chưa được phép.

### 4.6. Kiểm tra quyền trước, thực hiện sau trong job nền

Người dùng có quyền tạo tác vụ xuất dữ liệu lúc 10:00 nhưng bị thu hồi quyền lúc 10:05; job thực thi lúc 10:10. Nếu worker chỉ dựa vào cờ `authorized=true` trong message chưa được xác thực, một quyền đã hết hiệu lực có thể tiếp tục tạo ra tác dụng phụ.

Thiết kế an toàn: xác minh người yêu cầu và phạm vi tác vụ khi nhận yêu cầu, bảo vệ tính toàn vẹn message, và xác định **điểm cần đánh giá lại quyền** khi thực thi, đặc biệt với thao tác kéo dài hoặc xuất dữ liệu nhạy cảm. Những quyền được cấp như một capability có thời hạn phải có phạm vi, hiệu lực và quy tắc thu hồi rõ ràng.

## 5. Thiết kế luồng xử lý theo fail secure

Sơ đồ quyết định sau nhấn mạnh khác biệt giữa quyền được xác nhận và trạng thái không xác định:

```mermaid
flowchart TD
    R["Yêu cầu truy cập tài nguyên"] --> I{"Xác thực danh tính hợp lệ?"}
    I -->|"Không"| U["Không cấp quyền; 401 hoặc lỗi phù hợp"]
    I -->|"Có"| P["Đánh giá chính sách theo subject, action, resource, context"]
    P --> Q{"Kết quả đánh giá"}
    Q -->|"ALLOW hợp lệ"| X["Thực hiện hành động trong phạm vi đã cấp"]
    Q -->|"DENY hoặc không có rule phù hợp"| F["Không cấp quyền; thường 403"]
    Q -->|"ERROR hoặc INDETERMINATE"| E["Không cấp quyền; lỗi phụ thuộc, thường 503"]
    E --> O["Ghi nhận sự cố, cảnh báo, khôi phục"]
```

### Mã minh họa: chỉ `ALLOW` mới đi qua guard

Đây là mã giả Python, tập trung vào quyết định bảo mật, không phụ thuộc framework cụ thể. Mục tiêu là giữ **nhánh phân quyền tách biệt và được kiểm soát** trước khi truy cập storage.

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(request, document_id, identity, documents, policy):
    if identity is None or not identity.is_verified:
        raise Unauthorized()  # 401: không có danh tính hợp lệ.

    # Lấy metadata, gồm tenant/resource owner, theo đường truy cập nội bộ.
    # Metadata không được lấy từ lời khai của client làm căn cứ cấp quyền.
    document = documents.find_metadata(document_id)
    if document is None:
        raise NotFound()

    try:
        decision = policy.evaluate(
            subject=identity.user_id,
            action="document:read",
            resource=document.id,
            tenant=document.tenant_id,
        )
    except PolicyTimeout as exc:
        record_dependency_failure("authorization", exc)
        raise ServiceUnavailable()  # 503: không phát dữ liệu.

    if decision is Decision.DENY:
        raise Forbidden()  # 403: đánh giá thành công và bị từ chối.
    if decision is not Decision.ALLOW:
        # Bao gồm INDETERMINATE và mọi trạng thái ngoài hợp đồng.
        raise ServiceUnavailable()

    return documents.read_content(document.storage_key)
```

Mã này minh họa quy tắc **không cấp quyền nếu không có `ALLOW`**. Trong ứng dụng thực, cần xử lý đầy đủ các ngoại lệ phụ thuộc khác, xác thực nguồn metadata, tránh rò rỉ sự tồn tại của tài liệu qua mã lỗi, kiểm soát phiên bản/quyền bị thay đổi giữa kiểm tra và truy xuất, và áp dụng policy ở các đường xem trước, tải xuống, xóa, chia sẻ tương ứng. Đừng dùng `NotFound` như bằng chứng người gọi có quyền biết tài nguyên tồn tại.

### Những chốt kiểm soát bổ sung

- **Từ chối theo mặc định:** không có policy khớp cũng không được cấp quyền.
- **Đặc quyền tối thiểu:** service account không có quyền ngoài tác vụ cần thiết; giới hạn tài nguyên theo tenant hoặc phạm vi phù hợp nơi khả thi.
- **Phòng vệ chiều sâu:** ngoài guard tại API, áp dụng chính sách mạng, storage, xác thực giữa dịch vụ và kiểm tra đầu vào.
- **Hành vi lỗi rõ ràng:** phân biệt `DENY` với `INDETERMINATE` để có xử lý vận hành phù hợp mà không làm thay đổi quyết định bảo mật.
- **Chống race condition:** với thao tác nhạy cảm, xác định thời điểm quyền có hiệu lực, cần đánh giá lại khi thực thi hoặc thiết kế giao dịch/capability đủ ràng buộc.
- **Tính sẵn sàng có kiểm soát:** dùng bản sao policy engine, timeout, health check, circuit breaker từ chối an toàn và cache chỉ khi đáp ứng được yêu cầu hiệu lực/thu hồi.

## 6. Đánh đổi an toàn và sẵn sàng: không chọn theo cảm tính

Một hệ thống luôn có yêu cầu hoạt động khi một số thành phần lỗi. Tuy nhiên, **không có một chế độ dự phòng chung** phù hợp cho mọi hành động. Hãy phân loại theo mức độ nhạy cảm:

| Hành động khi policy service lỗi | Hành vi an toàn cần hướng tới | Khả năng duy trì hoạt động |
| --- | --- | --- |
| Đọc tài liệu riêng tư của tenant khác | Không cấp quyền khi chưa có bằng chứng hợp lệ | Trả lỗi phụ thuộc, retry an toàn; dùng quyết định cache nếu đáp ứng chính sách hiệu lực/thu hồi |
| Thay đổi vai trò admin hoặc cấp quyền trên toàn tổ chức | Không thực hiện khi chưa đánh giá chính sách đáng tin cậy | Tạm dừng thao tác; ưu tiên khôi phục policy service |
| Xóa hoặc xuất hàng loạt dữ liệu nhạy cảm | Không thực hiện; tránh tác dụng phụ không thể đảo ngược | Ghi nhận tác vụ chờ có kiểm soát chỉ nếu an toàn và có quyền đánh giá lại trước thực thi |
| Xem nội dung đã công khai có chủ đích | Có thể tiếp tục theo chính sách xác định sẵn không cần phân quyền cá nhân | Tách đường đọc công khai khỏi dependency quyền cá nhân, vẫn kiểm soát trạng thái public và dữ liệu |
| Gửi một metric không nhạy cảm | Chấp nhận bỏ qua khi hệ thống metrics lỗi nếu đã đánh giá rủi ro | Tách lỗi quan sát khỏi đường nghiệp vụ; không ảnh hưởng guard truy cập |

Ví dụ, một trang thông tin được chủ sở hữu **công khai có chủ đích** có thể được phục vụ qua một đường truy cập công khai đã thiết kế và xác minh trước. Đây không phải “fail open” của endpoint bảo vệ tài liệu riêng tư; đó là **hai chính sách truy cập khác nhau**. Đừng trộn đường công khai và đường có quyền vào một fallback “nếu policy service lỗi, coi mọi tài liệu là public”.

Khi cần duy trì chức năng đọc lúc dependency lỗi, nhóm kiến trúc phải trả lời cụ thể: quyết định cache được tạo khi nào, lưu tối đa bao lâu, ràng buộc với tenant/action/resource nào, quyền bị thu hồi có hiệu lực nhanh đến đâu, dữ liệu nào được phép dùng cache, và ai chấp nhận rủi ro còn lại. **Stale allow** không phải mặc định an toàn chỉ vì nó từng hợp lệ.

## 7. Threat modeling riêng cho các nhánh lỗi

Trong một buổi review secure design, các đường xử lý lỗi thường bị bỏ qua khi nhóm chỉ vẽ luồng thành công. Nên bổ sung nhánh lỗi vào sơ đồ luồng dữ liệu và trả lời:

1. **Tài sản nào đang được bảo vệ?** Dữ liệu cá nhân, quyền quản trị, dữ liệu tài chính, cấu hình hệ thống, tính toàn vẹn giao dịch hay tính sẵn sàng?
2. **Ai kiểm soát đầu vào?** Người gọi có thể chủ động gửi yêu cầu dồn dập, chọn ID của đối tượng, gây tải lên policy service hoặc lợi dụng lỗi hệ thống tích hợp không?
3. **Ranh giới tin cậy nằm đâu?** Client → gateway → API → policy engine → database/storage; thành phần nào giữ quyền máy vượt quá quyền người gọi?
4. **Các trạng thái lỗi nào xảy ra?** Timeout, trả lỗi, mất khóa/metadata, hết hạn token, thiếu policy, không truy cập được cache, policy version lệch, queue gửi lại thông điệp?
5. **Mỗi nhánh lỗi có tác dụng phụ không?** Có đọc nội dung, xuất dữ liệu, gửi webhook, cấp vai trò, chuyển trạng thái hay ghi hàng đợi trước khi quyền được xác nhận không?
6. **Rủi ro lan rộng thế nào?** Một request, toàn bộ tenant, hay toàn hệ thống? Service account có thể truy cập nhiều tài nguyên ngoài phạm vi không?
7. **Bằng chứng nào chứng minh thiết kế đúng?** Test cưỡng bức timeout, giả lập lỗi mạng, kiểm tra chính sách và log, mô phỏng thu hồi quyền, thử nhiều tenant?

Một bảng ghi nhận quyết định kiến trúc có thể dùng ngay:

| Kịch bản | Sai lệch cần ngăn | Biện pháp | Điều kiện kiểm chứng |
| --- | --- | --- | --- |
| Policy engine timeout | API cấp quyền đọc do fallback | Chỉ `ALLOW` rõ ràng mới được đọc; lỗi phụ thuộc tách riêng | Ép timeout khi tài khoản A đọc tài liệu B: không có bytes dữ liệu trả về |
| File chính sách bị thiếu khi deploy | Mọi route tự thành public | Validate cấu hình bắt buộc, default deny | Khởi động thiếu policy: không phục vụ thao tác nhạy cảm |
| Thu hồi quyền nhưng cache còn `ALLOW` | Người dùng cũ vẫn thực hiện quyền đã thu hồi | TTL, invalidation/version và chiến lược thu hồi theo độ nhạy | Sau thu hồi, quyền hết hiệu lực trong giới hạn đã cam kết |
| Worker nhận message xuất dữ liệu cũ | Job xuất dữ liệu sau khi quyền bị thu hồi | Kiểm tra lại quyền tại điểm thực thi, ràng buộc job với principal/tenant | Thu hồi trước khi chạy job: không tạo bản xuất mới trái phép |
| Policy engine lỗi nhưng giao diện quản trị vẫn dùng quyền máy rộng | Thay đổi cấu hình diện rộng | Cổng quản trị có guard bắt buộc; hạn chế IAM; giám sát | Giả lập lỗi policy và gọi API admin: không thay đổi dữ liệu/quyền |

## 8. Kiểm thử âm và quan sát để phát hiện fail open

Lỗi fail open thường **không xuất hiện trong happy path**: mọi bài kiểm tra với policy service khỏe mạnh đều có thể thành công. Vì vậy, cần có các tình huống cố ý làm phụ thuộc thất bại.

### Ma trận kiểm thử hành vi

| Điều kiện | Kỳ vọng cho thao tác có phân quyền |
| --- | --- |
| Chủ thể được cấp quyền; policy trả `ALLOW` hợp lệ | Thao tác thành công trong phạm vi đã cấp |
| Chủ thể không có quyền; policy trả `DENY` | Không trả dữ liệu, không tạo tác dụng phụ |
| Không có quy tắc phù hợp hoặc không xác định được tenant | Không cấp quyền theo `default deny` |
| Policy service timeout / mất kết nối | Không cấp quyền; trả lỗi phụ thuộc phù hợp |
| Policy service trả dữ liệu lỗi định dạng hoặc quyết định không hợp lệ | Không coi kết quả đó là `ALLOW` |
| Cache quyền hết hạn, cache không đọc được | Không tự cấp quyền; tuân theo quy tắc cache an toàn đã thiết kế |
| Quyền vừa bị thu hồi | Không tiếp tục cho phép vượt ngoài cửa sổ hiệu lực/thu hồi được chấp nhận |
| Client tự đặt header role hoặc tenant | Không dùng giá trị chưa xác minh làm căn cứ cấp quyền |
| Job bị phát lại sau khi quyền thay đổi | Không tạo thêm tác vụ trái quyền; áp dụng nguyên tắc idempotency và xác minh tại thời điểm phù hợp |

Ví dụ kiểm thử ở mức HTTP hoặc integration có thể theo cấu trúc:

```text
Given: Người dùng A không có quyền đọc tài liệu của B.
And: Policy service được cấu hình mô phỏng timeout.
When: A gọi GET /documents/{id-cua-B}.
Then: Không trả bytes nội dung hoặc URL cho phép tải của B.
And: Không có truy vấn đọc nội dung vượt quyền được thực thi.
And: API ghi nhận lỗi phụ thuộc dưới dạng thông tin vận hành an toàn.

Given: Người dùng có quyền tạo job xuất dữ liệu, sau đó bị thu hồi quyền.
When: Worker xử lý message của job sau thời điểm thu hồi.
Then: Không sinh bản xuất dữ liệu nếu chính sách yêu cầu đánh giá lại.
```

Không chỉ khẳng định HTTP trả `403` hoặc `503`; cần đo **tác dụng phụ và dữ liệu thực sự được truy cập**. Một API có thể trả lỗi nhưng trước đó đã gửi job xuất dữ liệu, ghi thay đổi quyền hoặc phát URL truy cập. Đối với thao tác có side effect, hãy kiểm tra trạng thái CSDL, queue, storage và audit sau khi mô phỏng lỗi.

### Những tín hiệu vận hành hữu ích

- Tỷ lệ đánh giá chính sách ở trạng thái `ALLOW`, `DENY`, `INDETERMINATE`, timeout và lỗi; theo tuyến dịch vụ hoặc nhóm hành động thích hợp.
- Số yêu cầu nhạy cảm bị chặn do policy dependency không khả dụng, độ trễ đánh giá và trạng thái circuit breaker.
- Tỷ lệ kết quả cache quá hạn, các sự kiện thu hồi quyền và lỗi đồng bộ policy/version.
- Truy cập admin, thay đổi quyền, xuất dữ liệu hàng loạt và các luồng có hậu quả lớn kèm dấu vết audit đủ điều tra.
- Thay đổi cấu hình fallback, danh sách route công khai và quyền của service account sau triển khai.

Log cần giúp truy vết sự cố nhưng tránh ghi token, secret, nội dung tài liệu và dữ liệu nhạy cảm. Cảnh báo phải hướng đến **người vận hành có trách nhiệm**; một hệ thống đang từ chối an toàn vì dependency lỗi vẫn cần được xử lý nhanh để phục hồi khả năng phục vụ.

## 9. Bài thực hành: điều gì xảy ra khi dịch vụ quyền ngừng hoạt động?

**Bối cảnh:** Một ứng dụng quản lý hóa đơn có endpoint `POST /invoices/{id}/approve`. Chỉ người có vai trò kế toán trưởng của đúng tổ chức mới được duyệt hóa đơn. API gọi `permissionService.check(user, "approve", invoice)` trước khi cập nhật trạng thái. Đội phát triển đề xuất: “Nếu dịch vụ quyền timeout, tạm bỏ kiểm tra để không ảnh hưởng công việc”.

**Yêu cầu:**

1. Xác định tài sản, tác nhân, ranh giới tin cậy và hậu quả của đề xuất.
2. Mô tả ít nhất ba tình huống fail open có thể xuất hiện, bao gồm lỗi phụ thuộc và quyền bị thu hồi.
3. Thiết kế hành vi khi policy trả `ALLOW`, `DENY`, timeout và khi không có rule phù hợp.
4. Viết ít nhất ba kiểm thử âm, trong đó một kiểm thử xác minh không có thay đổi trạng thái hóa đơn sau lỗi.
5. Đề xuất biện pháp cải thiện tính sẵn sàng mà không bỏ kiểm soát quyền.

**Gợi ý lời giải:** Tài sản là tính toàn vẹn trạng thái phê duyệt và dữ liệu tài chính của từng tổ chức. Người dùng thường hoặc người đã bị thu hồi vai trò có thể gửi yêu cầu phê duyệt. Ranh giới từ client vào API và từ API sang permission service phải được bảo vệ. Nếu bỏ qua guard khi timeout, người ngoài vai trò kế toán trưởng có thể duyệt hóa đơn. Các rủi ro liên quan gồm cache `ALLOW` cũ, suy diễn vai trò từ header của client và job duyệt chạy sau thời điểm thu hồi quyền.

Quy tắc kết quả: `ALLOW` hợp lệ mới được cập nhật; `DENY` và không có rule phù hợp không cập nhật; timeout hoặc kết quả không xác định cũng không cập nhật, đồng thời ghi nhận để phục hồi. Kiểm thử âm gồm: người không có vai trò phù hợp bị từ chối; khi policy timeout, trạng thái hóa đơn không đổi; sau khi thu hồi vai trò, yêu cầu từ người đó không thành công. Để duy trì khả dụng, có thể tăng dự phòng policy service, cải thiện giám sát và cân nhắc cơ chế hàng đợi có xác minh lại quyền trước khi thực thi. **Không được xem việc đưa yêu cầu vào hàng đợi là đã được phép duyệt.**

## 10. Checklist review thiết kế chống fail open

- [ ] Đã xác định những thao tác đòi hỏi bằng chứng phân quyền rõ ràng và tài sản có thể bị ảnh hưởng.
- [ ] Mọi luồng thực thi nhạy cảm chỉ tiếp tục khi nhận được quyết định `ALLOW` đáng tin cậy và đúng phạm vi.
- [ ] `DENY`, thiếu rule, timeout, lỗi định dạng, mất kết nối và lỗi cấu hình không được diễn giải thành cho phép.
- [ ] Middleware, gateway, route, worker và service account không có đường bỏ qua guard khi phụ thuộc lỗi.
- [ ] API tách phản hồi bị từ chối quyền và lỗi phụ thuộc để hỗ trợ vận hành, đồng thời không rò rỉ dữ liệu.
- [ ] Chính sách cache có TTL, khóa đúng ngữ cảnh và quy tắc thu hồi phù hợp độ nhạy dữ liệu.
- [ ] Thao tác bất đồng bộ hoặc kéo dài có quy tắc xác minh lại quyền ở thời điểm thích hợp.
- [ ] Quyền máy, mạng, storage và tenant được giới hạn để giảm hậu quả nếu tầng ứng dụng thất bại.
- [ ] Kiểm thử cưỡng bức lỗi xác nhận **không có dữ liệu trả về hay side effect trái phép**, kể cả khi dịch vụ kiểm tra quyền bị lỗi.
- [ ] Có giám sát, cảnh báo và phương án khôi phục thành phần phân quyền để cân bằng bảo mật và tính sẵn sàng.

## Kết luận

**Fail open trong kiểm soát truy cập** biến lỗi hạ tầng hoặc trạng thái không xác định thành quyền truy cập mà hệ thống chưa chứng minh được. Đây là một trong những cách dễ gây cấp quyền ngoài ý muốn, đặc biệt khi API nắm danh tính máy có quyền rộng hơn người dùng cuối. Thiết kế theo **fail secure** đặt một ranh giới rõ ràng: **chỉ quyết định `ALLOW` hợp lệ mới có thể dẫn đến hành động nhạy cảm**. Mặc định từ chối, giới hạn đặc quyền, kiểm tra tại đúng ranh giới, xử lý lỗi rõ ràng và kiểm thử các nhánh thất bại giúp bảo vệ hệ thống ngay cả khi các thành phần phụ trợ hoạt động không như mong đợi.
