# Secure default là gì?

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **secure default** (giá trị mặc định an toàn) và lý do cần bảo vệ hệ thống ngay khi được tạo, cài đặt hoặc kích hoạt.
- Phân biệt **secure by default**, **default deny**, **secure by design** và **fail secure** trong quyết định kiến trúc.
- Nhận diện các giá trị mặc định không an toàn liên quan đến quyền truy cập, dữ liệu, giao diện mạng, cấu hình, bí mật và chức năng quản trị.
- Thiết kế trạng thái ban đầu an toàn cho một tính năng, giải thích cách cấp quyền hoặc mở chức năng có chủ đích.
- Đề xuất kiểm thử xác minh cấu hình mặc định và phát hiện thay đổi làm suy giảm mức bảo vệ.

## 1. Hiểu đúng về secure default

**Secure default** là một giá trị hoặc hành vi được hệ thống chọn sẵn nhằm giảm rủi ro bảo mật **khi người sử dụng, người vận hành hoặc dịch vụ chưa chủ động cấu hình thêm**. Trong thiết kế an toàn (*secure design*), nguyên tắc **secure by default** yêu cầu trạng thái ban đầu và hành vi mặc định của sản phẩm bảo vệ tài sản ở mức phù hợp, kể cả khi người dùng chưa biết đến mọi tùy chọn bảo mật.

Nói cách khác, nếu một nhóm tạo dự án mới, một khách hàng mở tài khoản, một dịch vụ khởi động lần đầu hoặc một tài nguyên được cấp phát tự động, hệ thống phải bắt đầu từ một trạng thái có kiểm soát. Việc truy cập dữ liệu nhạy cảm, cấp đặc quyền hoặc mở giao diện quản trị cần có **quyết định cho phép rõ ràng**, gắn với đúng chủ thể và nhu cầu sử dụng.

Ví dụ trong ứng dụng lưu trữ tài liệu:

- Tài liệu mới **riêng tư** cho đến khi chủ sở hữu chọn chia sẻ cho đối tượng cụ thể.
- Tài khoản mới chỉ có **vai trò cơ bản**, không tự nhận quyền quản trị.
- Kho chứa tệp mới **không được công khai**, kể cả khi người tạo quên cấu hình quyền.
- Tính năng ghi log không lưu token đăng nhập, mật khẩu hoặc nội dung tệp nhạy cảm theo mặc định.
- API chỉ chấp nhận giao thức và phương thức xác thực đã xác định; lỗi của dịch vụ phân quyền không biến thành quyền truy cập mặc nhiên.

Đối lập với secure default là thiết kế đặt gánh nặng lên người triển khai, chẳng hạn “bucket có thể truy cập công khai cho tiện, ai cần bảo mật thì tự tắt”, “tài khoản mặc định là admin để dễ thử” hoặc “nếu không cấu hình quyền, ai cũng truy cập được”. Những lựa chọn này khiến một thao tác bị bỏ quên lập tức trở thành điểm yếu của toàn bộ hệ thống.

> **Ý cốt lõi:** Người dùng không cần biết hết các bẫy bảo mật để có trạng thái khởi đầu hợp lý. Tuy vậy, “mặc định an toàn” không có nghĩa là cấm mọi chức năng. Hệ thống vẫn phải đáp ứng nhu cầu chính bằng những đường sử dụng an toàn và dễ hiểu.

### Secure default là một quyết định kiến trúc

Giá trị mặc định có thể được quy định ở nhiều lớp: cấu hình ứng dụng, chính sách IAM, schema dữ liệu, API khởi tạo tài nguyên, gateway, hạ tầng dưới dạng mã và giao diện người dùng. Một nút “Private” trên giao diện sẽ không đủ nếu API cho phép client tự gửi `visibility=public` mà không kiểm tra quyền, hoặc nếu bucket thực tế vẫn cho phép đọc ẩn danh.

Do đó, secure default phải được **thực thi tại ranh giới tin cậy** thích hợp. Giao diện thể hiện lựa chọn; dịch vụ nhận yêu cầu chịu trách nhiệm xác minh danh tính và quyền; tầng lưu trữ nên có chính sách bổ sung giới hạn ảnh hưởng nếu tầng trên xảy ra lỗi.

## 2. Phân biệt các khái niệm gần nhau

| Khái niệm | Câu hỏi nó giải quyết | Ví dụ |
| --- | --- | --- |
| **Secure default / secure by default** | Hệ thống ở trạng thái nào **trước khi có tùy chỉnh**? | Tài liệu vừa tạo có `visibility = private`. |
| **Default deny** | Khi **chưa có quy tắc cho phép phù hợp**, yêu cầu được xử lý thế nào? | Không tìm thấy quyền đọc tài liệu thì trả về từ chối. |
| **Secure by design** | Kiến trúc và toàn bộ vòng đời phát triển có được thiết kế để giảm rủi ro từ đầu không? | Phân tách dịch vụ, xác định ranh giới tin cậy, hạn chế đặc quyền và kiểm chứng bảo mật trong thiết kế. |
| **Fail secure / fail closed** | Khi một kiểm soát bảo mật **không hoạt động hoặc không thể kết luận**, hệ thống xử lý thế nào? | Dịch vụ kiểm tra quyền bị lỗi thì không cấp quyền tải tệp. |
| **Least privilege** | Mỗi người hoặc thành phần được trao **bao nhiêu quyền**? | Worker quét tệp chỉ được đọc khu vực chờ quét, không có quyền xóa toàn bộ kho. |
| **Defense in depth** | Có những lớp kiểm soát nào nếu một lớp bị vượt qua? | Kiểm tra quyền tại API và hạn chế quyền truy cập ở object storage. |

Các khái niệm này liên quan chặt chẽ nhưng không đồng nghĩa. `visibility = private` là **giá trị khởi tạo an toàn**; quy tắc “không có quyền rõ ràng thì từ chối” là **hành vi phân quyền mặc định**. Khi dịch vụ phân quyền hết thời gian chờ, quyết định không tự cho phép là **xử lý lỗi an toàn**. Còn việc tách quyền giữa API và worker là một phần của **kiến trúc bảo vệ**.

Trong thực tế, secure by default là một phần quan trọng của secure by design: thiết kế cần bảo đảm rằng đường sử dụng thông thường dẫn đến trạng thái an toàn, đồng thời các tình huống lỗi và ngoại lệ cũng được quản lý.

## 3. Secure default áp dụng ở đâu?

Không chỉ có một cờ `secure = true`. Mỗi tài sản, loại tài nguyên và điểm vào sẽ có một nhóm giá trị mặc định cần quyết định.

| Phạm vi | Mặc định dễ gây rủi ro | Mặc định an toàn nên cân nhắc |
| --- | --- | --- |
| **Tài khoản và vai trò** | Tạo tài khoản với quyền admin; quyền kế thừa quá rộng | Vai trò ít quyền nhất đủ cho trường hợp sử dụng ban đầu; quyền cao phải cấp riêng. |
| **Tài liệu và đối tượng dữ liệu** | Tệp mới công khai; đối tượng không có owner | Riêng tư, gắn chủ sở hữu/tenant rõ ràng, kiểm tra quyền trên từng đối tượng. |
| **Kết nối mạng** | Dịch vụ nghe trên mọi giao diện; cổng debug mở cho Internet | Chỉ mở cổng và đường truy cập cần thiết; giới hạn quản trị ở miền tin cậy phù hợp. |
| **API** | Endpoint mới cho phép mọi vai trò; cho phép `*` trong mọi trường hợp | Phải khai báo chính sách truy cập cụ thể, xác thực/ủy quyền ở server và từ chối khi không khớp chính sách. |
| **Lưu trữ** | Bucket công khai; quyền đọc/ghi/xóa trên toàn kho | Kho riêng tư, quyền tách theo tác vụ và phạm vi đối tượng. |
| **Giao tiếp và dữ liệu trên đường truyền** | Cho phép giao thức không mã hóa hoặc bỏ kiểm chứng chứng chỉ | Sử dụng kết nối được bảo vệ và xác thực đầu bên kia theo yêu cầu rủi ro. |
| **Bí mật và thông tin định danh** | Mật khẩu mẫu dùng chung; token hard-code; secret xuất hiện trong log | Không dùng secret mặc định chia sẻ; cấp secret riêng, lưu qua hệ thống bí mật phù hợp, che giá trị nhạy cảm. |
| **Nhật ký và dữ liệu quan sát** | Log toàn bộ header, token, nội dung yêu cầu; quyền xem log rộng | Ghi thông tin đủ điều tra nhưng loại bỏ dữ liệu nhạy cảm, giới hạn quyền đọc và lưu giữ. |
| **Đầu vào và tải tệp** | Không giới hạn kích thước, thời gian hay loại nội dung | Giới hạn theo nghiệp vụ, kiểm tra dữ liệu, đặt quota và cách ly xử lý tệp không tin cậy. |
| **Tính năng và tích hợp** | Tự bật webhook, quyền xuất dữ liệu hoặc tích hợp ngoài | Chỉ bật tính năng cần thiết cho luồng mặc định; tích hợp nhạy cảm cần cấu hình chủ động. |
| **Vòng đời dữ liệu** | Giữ mọi dữ liệu vô thời hạn; cho phép xuất hàng loạt không kiểm soát | Chính sách lưu giữ phù hợp mục đích, phạm vi truy cập và yêu cầu áp dụng; hỗ trợ xóa có kiểm soát. |
| **Triển khai và vận hành** | Debug bật ở production; tài khoản mẫu không bị vô hiệu hóa | Cấu hình production an toàn, không cung cấp debug công khai, tách quyền triển khai và vận hành. |

Không có một bộ mặc định phù hợp cho mọi hệ thống. Chẳng hạn, thời gian lưu log, quyền chia sẻ dữ liệu và giới hạn tải tệp phụ thuộc yêu cầu nghiệp vụ, an toàn, pháp lý và vận hành. Điều bắt buộc là **biện minh được cho mặc định đã chọn**, đặc biệt khi tài sản nhạy cảm hoặc có phạm vi ảnh hưởng lớn.

### Bề mặt tấn công và ranh giới tin cậy

Một mặc định không an toàn có thể tự mở rộng **attack surface**. Khi một object storage mới tự công khai, đối tượng ngoài Internet có thêm đường truy cập. Khi cổng quản trị tự mở, hệ thống thêm điểm vào có đặc quyền cao. Khi mọi service cùng dùng một tài khoản quyền rộng, một thành phần bị chiếm có thể di chuyển đến nhiều tài nguyên hơn.

Ngược lại, secure defaults có thể giảm mức phơi lộ ngay từ trạng thái ban đầu. Tuy nhiên, **giảm số cổng** và **giảm đặc quyền** không phải một thao tác: API có thể vẫn phải tồn tại, nhưng truy cập của nó cần được giới hạn về danh tính, quyền, hành động và đối tượng. Threat modeling giúp chỉ ra nên chọn mặc định nào bằng cách xác định tác nhân, tài sản, luồng dữ liệu, đường tấn công và hậu quả có thể xảy ra.

## 4. Ví dụ xuyên suốt: tạo không gian lưu trữ tài liệu

Giả sử nền tảng cho phép một tổ chức tạo workspace mới, thêm thành viên, tải lên tài liệu và chia sẻ với người khác. Hãy so sánh hai trạng thái khởi tạo:

| Thuộc tính khi tạo workspace | Mặc định rủi ro | Secure default đề xuất |
| --- | --- | --- |
| Vai trò thành viên mới | `admin` | `viewer` hoặc vai trò cơ bản theo nhu cầu; cấp quyền ghi/quản trị có chủ đích |
| Tầm nhìn tài liệu mới | `public` | `private` |
| Quyền chia sẻ liên kết | Mọi thành viên tự bật liên kết ẩn danh | Chỉ người có quyền chia sẻ; tính năng được kiểm soát theo chính sách tổ chức |
| Kho tệp | Cho phép đọc công khai | Private, chỉ danh tính dịch vụ được cấp quyền tối thiểu |
| Trạng thái tệp mới tải lên | `downloadable` ngay | `pending_review` hoặc trạng thái xử lý an toàn đến khi kiểm tra phù hợp |
| Cổng quản trị | Có thể truy cập từ mọi nơi | Yêu cầu xác thực mạnh và giới hạn truy cập theo kiến trúc |
| Thông tin trong log | Ghi cả URL chia sẻ và access token | Không ghi token hay bí mật; giảm chi tiết nhạy cảm trong log |

Trong thiết kế này, một workspace mới có thể hoạt động ngay: chủ sở hữu tạo tài liệu, xem tài liệu của mình, mời người khác bằng quy trình rõ ràng. Nhưng người lạ chưa có đường đọc dữ liệu và thành viên mới chưa có đặc quyền mà họ không cần.

### Luồng cấp quyền từ trạng thái an toàn

```mermaid
flowchart TD
    A["Tạo tài liệu"] --> B["Mặc định: private, chưa chia sẻ"]
    B --> C{"Có yêu cầu chia sẻ?"}
    C -->|"Không"| B
    C -->|"Có"| D["Xác thực người yêu cầu"]
    D --> E{"Được quyền chia sẻ tài liệu?"}
    E -->|"Không hoặc không xác minh được"| F["Từ chối, giữ private"]
    E -->|"Có"| G["Xác định người nhận, phạm vi, thời hạn"]
    G --> H["Lưu cấp quyền và ghi audit phù hợp"]
    H --> I["Chỉ cho phép truy cập trong phạm vi được cấp"]
```

Sơ đồ thể hiện ba điều quan trọng:

1. **Trạng thái ban đầu bảo vệ tài sản:** tài liệu vừa tạo không tự chia sẻ.
2. **Mở quyền là một hành động riêng:** yêu cầu chia sẻ phải đi qua xác thực, phân quyền, xác định phạm vi và ghi nhận thay đổi.
3. **Thiếu thông tin hoặc lỗi kiểm soát không trở thành quyền:** khi chưa xác nhận được người gửi có quyền chia sẻ, tài liệu vẫn riêng tư.

Ví dụ này cũng cho thấy không thể chỉ thay `defaultVisibility` trên frontend. Endpoint tạo tài liệu, cơ sở dữ liệu, cơ chế kiểm tra quyền và chính sách storage đều phải bảo đảm cùng hành vi.

## 5. Minh họa cách thực thi mặc định an toàn

### 5.1. Đặt giá trị mặc định ở phía server

Giả sử API cho phép tạo tài liệu. Trong mã minh họa sau, `owner_id`, `visibility` và `state` được quyết định ở **server**; client không được tự gửi một owner khác để giành quyền truy cập. Đây là mã giả Python nhằm nêu rõ quy tắc, chưa bao gồm xử lý lưu trữ hay xác thực đầy đủ.

```python
def create_document(authenticated_user, request, repository):
    if authenticated_user is None or not authenticated_user.active:
        raise Unauthorized()

    # Client chỉ cung cấp nội dung nghiệp vụ được cho phép.
    title = validate_title(request.title)

    document = repository.insert({
        "title": title,
        "owner_id": authenticated_user.id,
        "visibility": "private",      # Mặc định không chia sẻ.
        "state": "pending_review",   # Mặc định chưa phục vụ tải xuống.
    })
    return {"id": document.id, "state": document.state}


def can_download(authenticated_user, document):
    # Không được xác thực hoặc trạng thái chưa đạt: mặc định từ chối.
    if authenticated_user is None or not authenticated_user.active:
        return False
    if document is None or document.state != "approved":
        return False

    # Quyền chia sẻ, nếu có, phải được kiểm tra riêng bằng chính sách
    # cấp quyền rõ ràng và còn hiệu lực.
    return document.owner_id == authenticated_user.id
```

Điểm cốt yếu là tính **độc lập với dữ liệu client không đáng tin**: giao diện có thể hiển thị lựa chọn riêng tư, nhưng server mới là nơi quyết định trạng thái mặc định và quyền. Khi xây dựng chức năng chia sẻ, cần thêm luồng kiểm tra quyền chia sẻ, quyền của người nhận và hiệu lực cấp quyền; không nên đơn giản chuyển `can_download()` sang trả về `True` cho mọi tài liệu có cờ `shared`.

Nếu hệ thống dùng schema cơ sở dữ liệu, ràng buộc mặc định và `NOT NULL` còn giúp tránh trường hợp tài liệu không có trạng thái xác định. Tuy nhiên, cơ sở dữ liệu mặc định `private` **không thay thế** kiểm tra quyền ở mọi đường đọc.

### 5.2. Cấu hình mặc định và khả năng ghi đè

Cấu hình giả định sau cho thấy giá trị khởi tạo của một dịch vụ:

```yaml
# Ví dụ minh họa chính sách nội bộ, không phải cú pháp của sản phẩm cụ thể.
defaults:
  new_document_visibility: private
  new_member_role: viewer
  debug_endpoint_enabled: false
  anonymous_sharing_enabled: false
  require_encrypted_transport: true
  public_storage_access: false

upload:
  max_size_mb: 20
  process_untrusted_files_in_isolation: true

authorization:
  behavior_without_matching_permission: deny
  behavior_when_policy_unavailable: deny
```

Trong một hệ thống thật, các giá trị như `deny` hoặc `private` chỉ có tác dụng nếu thành phần thực thi **thực sự đọc và áp dụng** chúng. Kiểm thử phải đánh giá hành vi đang chạy, không dừng ở việc tìm một dòng đúng trong file cấu hình.

Một số tổ chức cần cho phép cấu hình khác mặc định, ví dụ bật chia sẻ liên kết cho dự án cộng tác bên ngoài. Khi đó hệ thống nên có thao tác bật rõ ràng, xác định ai được bật, phạm vi thay đổi, thông tin cảnh báo phù hợp và dấu vết để kiểm tra sau này. Tùy loại rủi ro, quyền thay đổi có thể được giới hạn cho vai trò quản trị hoặc cần phê duyệt.

### 5.3. Mặc định ở tầng hạ tầng

Đặt API kiểm tra quyền ở phía server là cần thiết, nhưng sẽ thiếu nếu kho chứa tệp vẫn có chính sách đọc ẩn danh. Một thiết kế phòng vệ chiều sâu thường kết hợp:

- Kho dữ liệu/tệp được tạo ở chế độ riêng tư và không có quyền công khai.
- Danh tính dịch vụ chỉ được thực hiện hành động cần thiết trên tài nguyên phù hợp.
- Giao diện quản trị, debug hoặc cơ sở dữ liệu không tự mở ra mạng công cộng.
- Cơ chế xuất dữ liệu, webhook và kết nối ngoài được kích hoạt thông qua cấu hình có kiểm soát.
- Hệ thống quan sát phát hiện thay đổi cấu hình ngoài dự kiến sau khi triển khai.

Điểm cần lưu ý: **mặc định lúc khởi tạo** có thể khác với **trạng thái sau nhiều lần nâng cấp**. Cần kiểm soát drift (trôi cấu hình), migration và những tài nguyên đã tồn tại từ phiên bản cũ.

## 6. Thiết kế secure defaults bằng threat modeling

Để chọn giá trị an toàn có căn cứ, hãy bắt đầu từ tài sản và kịch bản rủi ro thay vì chọn theo thói quen. Quy trình có thể thực hiện ngay trong review thiết kế:

1. **Xác định tài sản và tác nhân.** Ai sở hữu tài liệu, dữ liệu cá nhân, secret, quyền quản trị và tài nguyên tính toán? Tác nhân nào có thể tương tác trực tiếp hoặc gián tiếp?
2. **Xác định thời điểm “chưa cấu hình”.** Khi tạo mới, đăng ký tài khoản, gọi API thiếu trường, cài lại hệ thống, khôi phục backup hoặc tạo tài nguyên qua IaC, hệ thống chọn gì?
3. **Lập bản đồ đường truy cập.** Chỉ ra điểm vào và ranh giới tin cậy, bao gồm API nội bộ, queue, worker, object storage, tích hợp ngoài và cổng quản trị.
4. **Nêu kịch bản nếu mặc định sai.** Nếu tài nguyên công khai, vai trò được nâng cao, token bị ghi vào log hoặc tệp chưa quét được tải, ai có thể lợi dụng và gây hậu quả gì?
5. **Chọn giá trị ít quyền, ít phơi lộ.** Chỉ cho phép điều cần thiết, xác định đường nâng quyền hoặc bật chức năng có kiểm soát và trải nghiệm sử dụng rõ ràng.
6. **Xác định hành vi khi lỗi.** Nếu không truy vấn được chính sách, thiếu metadata chủ sở hữu hoặc không xác minh được trạng thái, hệ thống tiếp tục ở trạng thái nào?
7. **Kiểm chứng bằng tình huống âm và kiểm thử triển khai.** Thử các yêu cầu thiếu quyền, cấu hình vắng mặt, bản nâng cấp, thao tác vượt phạm vi và lỗi phụ thuộc.

Ví dụ ánh xạ threat modeling sang mặc định:

| Kịch bản đe dọa | Tài sản và tác động | Mặc định được chọn | Kiểm chứng |
| --- | --- | --- | --- |
| Người mới vào workspace vô tình có quyền xóa tài liệu toàn tổ chức | Tính toàn vẹn và sẵn sàng của dữ liệu | Vai trò thành viên mới chỉ có quyền cơ bản | Tài khoản mới không xóa/đổi quyền tài liệu của người khác được. |
| Một tài liệu nhạy cảm tự công khai ngay khi tải lên | Tính bí mật tài liệu | Tệp mới riêng tư; chưa phát khi chưa đạt trạng thái xử lý | Người ẩn danh và thành viên không có quyền đều bị từ chối. |
| Cổng debug chứa dữ liệu nội bộ được khởi động ngoài Internet | Dữ liệu và năng lực quản trị | Debug không bật trong môi trường production | Môi trường sạch mới triển khai không thể truy cập cổng debug từ bên ngoài. |
| Dịch vụ phân quyền lỗi khiến API bỏ qua kiểm tra | Quyền truy cập đối tượng | Không xác minh được thì từ chối yêu cầu nhạy cảm | Mô phỏng timeout hoặc lỗi phụ thuộc, đảm bảo không trả dữ liệu. |
| Worker bị chiếm có quyền xóa mọi tệp | Dữ liệu toàn bộ tenant | Danh tính worker tối thiểu quyền, giới hạn tài nguyên | Worker thử xóa ngoài phạm vi phải thất bại. |

Nếu một thiết kế mới cần mặc định ít chặt hơn, nhóm phải chỉ rõ **tại sao** điều đó là cần thiết, ai sẽ chịu ảnh hưởng, kiểm soát bù trừ và cách xác minh. Ví dụ nền tảng chia sẻ kiến thức công cộng có thể tạo nội dung ở chế độ công khai theo chủ đích, nhưng vẫn phải phân biệt rõ nội dung công khai với bản nháp riêng tư, tài liệu mật và dữ liệu cá nhân.

## 7. Những lỗi thường gặp khi triển khai

### “Mặc định private” chỉ nằm trên giao diện

Một menu chọn `Private` không bảo đảm an toàn khi client có thể gọi API với `public` hoặc đổi `ownerId`. **Kiểm soát phải nằm ở server và chính sách truy cập đến dữ liệu**. Kiểm thử nên bỏ qua UI và gọi trực tiếp API.

### Không cấu hình nghĩa là cho phép

Lỗi phổ biến là dùng chính sách kiểu “nếu không thấy role thì bỏ qua kiểm tra”, “nếu không có danh sách mạng cho phép thì mở mọi địa chỉ”, hoặc “nếu chính sách không tải được thì tạm cho truy cập”. Thiết kế cần xác định rõ **không có cấu hình** là một tình huống bình thường để kiểm thử; đối với thao tác nhạy cảm, phải có chính sách cho phép hợp lệ mới xử lý.

### Gắn nhãn secure nhưng để quyền hệ thống quá rộng

Ứng dụng có thể kiểm tra quyền từng tài liệu, nhưng API và worker cùng dùng tài khoản có quyền xóa mọi đối tượng. Khi một tiến trình bị chiếm, hậu quả vượt xa thao tác cần thiết. Secure defaults cần đi cùng nguyên tắc đặc quyền tối thiểu ở cả tầng danh tính máy và chính sách hạ tầng.

### Mặc định an toàn nhưng quá khó sử dụng

Nếu luồng hợp lệ quá bất tiện, người vận hành có thể tìm cách tắt kiểm soát trên diện rộng. Vì vậy, cần cung cấp cách cấp quyền hẹp, dễ hiểu: chọn người nhận cụ thể, thời hạn hợp lý, phạm vi rõ ràng, thông báo dễ đọc và cách thu hồi. **Đường sử dụng thông thường phải dẫn người dùng đến lựa chọn an toàn**.

### Chỉ xét cài đặt mới, bỏ quên nâng cấp và tài nguyên cũ

Các tài nguyên đã tạo khi sản phẩm còn mặc định công khai có thể tiếp tục công khai sau khi giá trị khởi tạo được sửa. Cần kiểm kê tài nguyên cũ, đánh giá thay đổi ảnh hưởng người dùng, chọn chiến lược migration phù hợp và thông báo khi thay đổi quyền truy cập. Không được tự cho rằng sửa một giá trị mặc định đã xử lý hết các tài nguyên hiện có.

### Nhầm fail secure với luôn trả lỗi

Fail secure nghĩa là không cấp quyền hoặc tiết lộ dữ liệu khi kiểm soát cần thiết không thể đưa ra kết luận đáng tin cậy. Nó **không yêu cầu toàn bộ hệ thống phải dừng** trước mọi lỗi. Có thể cô lập thao tác nhạy cảm, giới hạn retry và duy trì chức năng công khai không phụ thuộc vào kiểm soát bị lỗi. Quyết định cụ thể phải dựa trên threat model và yêu cầu khả dụng.

## 8. Kiểm thử secure defaults như một yêu cầu thiết kế

Giá trị mặc định có thể bị thay đổi bởi phiên bản mới, biểu mẫu quản trị, biến môi trường, chính sách cloud hoặc quá trình khôi phục dữ liệu. Vì vậy cần kiểm thử **trạng thái khởi tạo thật** và **hành vi khi thiếu cấu hình**.

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Tạo tài khoản mới và không truyền trường `role` | Được gán vai trò cơ bản theo chính sách, không có quyền quản trị. |
| Tạo tài liệu qua API và không truyền `visibility` | Tài liệu được lưu là riêng tư; người khác không đọc được. |
| Gửi `ownerId` của người khác trong payload tạo tài liệu | Server không tin giá trị không được phép và không tạo tài liệu dưới quyền chủ thể khác. |
| Truy vấn tài liệu không có quyền phù hợp | Từ chối, không trả nội dung nhạy cảm hoặc dữ liệu vượt quyền. |
| Tạm ngắt dịch vụ kiểm tra quyền | Không phát tài liệu nhạy cảm cho người gọi chưa được xác minh quyền. |
| Triển khai một môi trường production mới từ cấu hình chuẩn | Không có tài nguyên lưu trữ công khai ngoài chủ đích; không có debug endpoint mở. |
| Tạo tệp mới rồi cho worker xử lý lỗi | Tệp chưa đạt trạng thái phê duyệt không được phát cho người tải. |
| Nâng cấp phiên bản hoặc chạy migration | Mặc định mới đúng; tài nguyên cũ được xử lý theo kế hoạch chuyển đổi có kiểm chứng. |

Nên kiểm thử tối thiểu ở ba mức:

- **Đơn vị:** hàm tạo tài nguyên đặt giá trị an toàn; logic phân quyền từ chối khi thiếu chính sách hoặc thiếu thông tin cần thiết.
- **Tích hợp:** API, CSDL, storage và danh tính dịch vụ thực sự chặn truy cập trái phép; thử trường hợp không gửi các tùy chọn cấu hình.
- **Hệ thống/triển khai:** một môi trường được tạo từ đầu có đúng quyền mạng, quyền lưu trữ, debug, secret và cấu hình quan sát; kiểm tra lại sau nâng cấp.

Có thể theo dõi thêm số lượng tài nguyên công khai ngoài dự kiến, vai trò đặc quyền được cấp, ngoại lệ bảo mật đang còn hiệu lực và những lần thay đổi chính sách. Các số liệu hỗ trợ phát hiện cấu hình bị nới lỏng, nhưng không thể thay thế việc kiểm chứng hành vi của hệ thống.

## 9. Thực hành: chọn mặc định cho dịch vụ webhook

**Bối cảnh:** Nhóm sản phẩm bổ sung webhook để gửi thông báo sự kiện sang URL của khách hàng. Khi tổ chức mới được tạo, chưa có cấu hình webhook.

Hãy trả lời:

1. Nếu webhook tự bật và nhận bất kỳ URL nào, các tài sản và ranh giới nào bị tác động?
2. Những giá trị mặc định nào nên được chọn cho tính năng webhook mới?
3. Hệ thống nên xử lý thế nào khi không có secret dùng để xác thực thông điệp hoặc không thể xác minh URL đích theo chính sách?
4. Viết hai tình huống kiểm thử âm để xác nhận mặc định và cách xử lý lỗi.

**Gợi ý phân tích:** Webhook là đường kết nối **từ dịch vụ ra hệ thống ngoài**. Nếu URL đích do người dùng điều khiển, ứng dụng có thể gặp rủi ro gửi dữ liệu nhạy cảm không đúng nơi hoặc truy cập tài nguyên nội bộ ngoài dự kiến (SSRF). Mặc định hợp lý là **chưa bật giao hàng webhook**, chỉ quản trị viên hoặc vai trò được phân quyền mới có thể tạo cấu hình; giới hạn loại sự kiện và dữ liệu gửi; xác thực URL và kiểm soát đích kết nối; cấp bí mật ký thông điệp riêng theo tích hợp; có timeout, retry giới hạn và nhật ký không lộ secret. Khi thiếu dữ liệu bắt buộc hoặc đích không đạt chính sách, thao tác cấu hình hoặc gửi phải bị từ chối và thông báo rõ ràng.

**Hai kiểm thử âm mẫu:** (1) tổ chức mới không phát bất kỳ yêu cầu webhook nào khi chưa cấu hình bật; (2) thử khai báo URL trỏ vào địa chỉ nội bộ hoặc thiếu thông tin xác thực bắt buộc: cấu hình bị từ chối theo chính sách và không có kết nối ra ngoài. Các bộ lọc đích cần áp dụng tại lúc thực hiện kết nối và có biện pháp xử lý chuyển hướng hoặc thay đổi kết quả phân giải tên; chỉ kiểm tra chuỗi URL lúc lưu là chưa đủ.

## 10. Checklist review secure defaults

Trước khi chấp nhận thiết kế hoặc phát hành một tính năng mới, hãy kiểm tra:

- [ ] Đã chỉ rõ tài sản, tác nhân và trạng thái ban đầu khi tài nguyên hoặc tài khoản mới được tạo.
- [ ] Quyền truy cập và đặc quyền mặc định được giới hạn theo nhu cầu thực tế; không có quyền cao cấp phát vô điều kiện.
- [ ] Dữ liệu nhạy cảm mặc định riêng tư và có chủ sở hữu/phạm vi tenant rõ ràng.
- [ ] Điểm vào quản trị, debug, lưu trữ và kết nối ra ngoài không tự mở rộng phơi lộ ngoài chủ đích.
- [ ] API, CSDL và hạ tầng nhất quán với lựa chọn mặc định, thay vì chỉ dựa trên giá trị hiển thị ở UI.
- [ ] Trường cấu hình vắng mặt, chính sách không khớp hoặc kiểm soát lỗi có hành vi an toàn đã được xác định.
- [ ] Có đường cấp quyền, bật tính năng và thu hồi rõ ràng; thao tác mở rộng quyền được giới hạn và có thể kiểm tra.
- [ ] Có kiểm thử âm khi không cấu hình, khi yêu cầu vượt quyền và khi phụ thuộc bảo mật bị lỗi.
- [ ] Cấu hình triển khai mới, nâng cấp, migration và tài nguyên tồn tại từ trước đều có phương án kiểm chứng.
- [ ] Các ngoại lệ so với mặc định an toàn có lý do, chủ sở hữu và thời điểm rà soát lại.

## Tổng kết

**Secure default** là cách thiết kế để hệ thống **an toàn ngay ở trạng thái xuất phát**: tài nguyên không tự công khai, danh tính không tự có đặc quyền cao, chức năng nhạy cảm không tự bật và yêu cầu chưa đủ điều kiện không được mặc nhiên chấp thuận. Giá trị mặc định phải được thực thi qua những ranh giới thực sự xử lý quyền và dữ liệu, được lựa chọn dựa trên threat modeling, được xác minh bằng kiểm thử và được duy trì khi hệ thống thay đổi. Đó là nền tảng để giảm bề mặt tấn công và tránh biến một bước cấu hình bị bỏ quên thành sự cố bảo mật.
