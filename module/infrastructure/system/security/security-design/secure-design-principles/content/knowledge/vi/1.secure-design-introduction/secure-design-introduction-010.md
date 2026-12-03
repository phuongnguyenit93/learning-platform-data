# Lộ trình học các nguyên tắc thiết kế

## 1. Mục tiêu và cách tiếp cận

**Secure design (thiết kế an toàn)** là việc đưa yêu cầu bảo mật vào các quyết định kiến trúc ngay từ đầu: ai được truy cập tài nguyên nào, dữ liệu đi qua những ranh giới tin cậy nào, thành phần nào có quyền làm gì, và hệ thống sẽ phản ứng ra sao khi có lỗi hoặc bị tấn công. Đây không chỉ là việc thêm xác thực, mã hóa hay công cụ quét lỗi vào cuối dự án.

Trong phần **Nhập môn secure design**, lộ trình này dẫn người học từ cách nhìn hệ thống và rủi ro đến việc **vận dụng các nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng an toàn**, đồng thời **xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai**.

Sau khi hoàn thành, người học có thể:

1. Nhận diện tài sản cần bảo vệ, tác nhân, luồng dữ liệu và ranh giới tin cậy trong một sơ đồ hệ thống.
2. Diễn giải và áp dụng những nguyên tắc secure design vào một quyết định cụ thể, thay vì chỉ học thuộc định nghĩa.
3. Phát hiện một số thiết kế nguy hiểm thường gặp: quyền quá rộng, truy cập được cho phép theo mặc định, một lớp phòng vệ duy nhất, lỗi trả về trạng thái không an toàn và giao diện quản trị phơi bày ra Internet.
4. Đề xuất phương án giảm rủi ro và xác định cách kiểm chứng phương án đó bằng thử nghiệm, cấu hình hoặc bằng chứng thiết kế.
5. Viết bản ghi quyết định kiến trúc ngắn, nêu rõ rủi ro còn lại và điều kiện phải thỏa trước khi triển khai.

**Đầu vào khuyến nghị:** biết cơ bản về HTTP/API, cơ sở dữ liệu, tài khoản người dùng và cách các thành phần ứng dụng giao tiếp. Không cần từng làm chuyên gia bảo mật. Với mỗi chặng, hãy học khái niệm, áp dụng vào một hệ thống mẫu, rồi tự kiểm tra bằng câu hỏi hoặc kịch bản lỗi.

## 2. Bức tranh toàn bộ lộ trình

```mermaid
flowchart TD
    A[1. Nhận diện tài sản và mục tiêu bảo vệ]
    B[2. Vẽ luồng dữ liệu và ranh giới tin cậy]
    C[3. Mặc định an toàn và đặc quyền tối thiểu]
    D[4. Phòng vệ chiều sâu và phân tách trách nhiệm]
    E[5. Xử lý lỗi theo hướng an toàn]
    F[6. Giảm bề mặt tấn công]
    G[7. Đánh giá kiến trúc trước triển khai]
    H[8. Bài thực hành tổng hợp]
    A --> B --> C --> D --> E --> F --> G --> H
    B -. Cập nhật khi kiến trúc thay đổi .-> G
    G -. Phát hiện rủi ro mới .-> B
```

Các chặng được sắp theo sự phụ thuộc: muốn cấp quyền đúng phải biết tài nguyên và ranh giới; muốn thiết kế nhiều lớp bảo vệ phải biết mỗi lớp đang bảo vệ điều gì; muốn phê duyệt kiến trúc phải có chứng cứ cho từng quyết định. Trong dự án thực tế, đây là **vòng lặp**: mỗi thay đổi kiến trúc có thể buộc nhóm quay lại mô hình đe dọa và kiểm tra quyền.

| Chặng | Trọng tâm | Sản phẩm học tập | Dấu hiệu đạt |
| --- | --- | --- | --- |
| 1. Tài sản và mục tiêu | Điều cần bảo vệ, đối tượng sử dụng, tác động sự cố | Danh sách tài sản và yêu cầu bảo mật | Giải thích được hậu quả khi một tài sản bị lộ, sửa hoặc mất khả dụng |
| 2. Ranh giới tin cậy | Điểm vào, luồng dữ liệu, tác nhân bên ngoài | Sơ đồ luồng dữ liệu có đánh dấu ranh giới | Chỉ ra điểm nào cần kiểm tra danh tính, quyền và dữ liệu đầu vào |
| 3. Quyền và mặc định | Least privilege, deny by default, kiểm tra ở mỗi thao tác | Ma trận quyền và chính sách mặc định | Thử truy cập trái quyền bị từ chối |
| 4. Nhiều lớp bảo vệ | Defense in depth, cô lập, phân tách trách nhiệm | Sơ đồ các lớp kiểm soát | Một lớp gặp lỗi không đồng nghĩa mất toàn bộ bảo vệ |
| 5. Trạng thái khi lỗi | Fail secure, thông báo lỗi và phục hồi | Bảng lỗi và hành vi mong đợi | Lỗi không làm cấp quyền, tiết lộ bí mật hoặc bỏ qua kiểm tra |
| 6. Bề mặt tấn công | Giảm cổng, API, quyền, dữ liệu và tính năng không cần thiết | Danh sách bề mặt tấn công được rà soát | Mọi điểm truy cập công khai đều có lý do tồn tại |
| 7. Thẩm định kiến trúc | Đánh đổi, rủi ro tồn dư, bằng chứng | Bản ghi quyết định kiến trúc (ADR) | Có người chịu trách nhiệm và tiêu chí nghiệm thu cụ thể |
| 8. Tổng hợp | Kết nối toàn bộ nguyên tắc | Đề xuất thiết kế kèm kịch bản kiểm thử | Bảo vệ được quyết định trước câu hỏi phản biện |

## 3. Tình huống xuyên suốt: dịch vụ đặt hàng

Giả sử nhóm xây dựng một API cho phép khách hàng xem và đặt đơn; nhân viên hỗ trợ được xem một phần thông tin để xử lý khiếu nại; một nhà cung cấp thanh toán gửi sự kiện đến webhook. Hệ thống có cơ sở dữ liệu chứa đơn hàng, địa chỉ giao hàng và trạng thái thanh toán.

**Tài sản:** thông tin cá nhân, dữ liệu đơn hàng, trạng thái thanh toán, thông tin xác thực dịch vụ và khả năng tiếp tục xử lý đơn. **Tác nhân:** khách hàng, nhân viên hỗ trợ, quản trị viên vận hành, nhà cung cấp thanh toán và người không được cấp quyền. Đây là ví dụ giả định để luyện tư duy; không mặc nhiên coi nhà cung cấp hoặc mạng nội bộ là đáng tin tuyệt đối.

```mermaid
flowchart LR
    KH[Khách hàng] -->|HTTPS| API[API đặt hàng]
    NV[Nhân viên hỗ trợ] -->|Giao diện nội bộ| API
    TT[Nhà cung cấp thanh toán] -->|Webhook HTTPS| API
    API -->|Kết nối DB| DB[(Cơ sở dữ liệu đơn hàng)]
    API -->|Sự kiện đã xác minh| Q[Hàng đợi xử lý]
```

Đánh dấu ít nhất ba ranh giới tin cậy: **thiết bị người dùng → API**, **hệ thống thanh toán bên ngoài → webhook** và **API → kho dữ liệu/hàng đợi**. Một yêu cầu đi qua HTTPS chưa có nghĩa người gửi có quyền xem đơn hàng. Một webhook đến từ Internet chưa có nghĩa sự kiện thanh toán hợp lệ. Một dịch vụ nằm trong mạng riêng vẫn cần quyền hạn giới hạn đối với cơ sở dữ liệu.

Ta sẽ quay lại cùng tình huống ở từng chặng để thấy cách các nguyên tắc phối hợp.

## 4. Chặng 1 — Xác định tài sản và mục tiêu bảo vệ

Trước khi chọn cơ chế, hãy hỏi: **điều gì có thể bị lộ, bị sửa trái phép, bị giả mạo hoặc ngừng hoạt động; tác động đến ai?** Hãy phân biệt yêu cầu chức năng ("khách hàng xem đơn của mình") với bất biến bảo mật ("khách hàng không bao giờ xem hoặc sửa đơn của người khác").

Với dịch vụ đặt hàng, có thể lập bảng:

| Tài sản hoặc thao tác | Mục tiêu cần giữ | Hậu quả nếu vi phạm |
| --- | --- | --- |
| Địa chỉ và số điện thoại giao hàng | Chỉ người có quyền được đọc | Lộ thông tin cá nhân |
| Chủ sở hữu đơn hàng | Không thể thay đổi trái quyền | Chiếm quyền xem hoặc xử lý đơn |
| Trạng thái `paid` | Chỉ cập nhật từ nguồn được xác minh theo quy tắc nghiệp vụ | Giao hàng khi chưa thanh toán hoặc thanh toán bị ghi sai |
| Khóa dùng xác minh webhook | Không lộ cho máy khách hoặc nhật ký | Kẻ tấn công giả mạo thông báo thanh toán |
| API đặt hàng | Có giới hạn tài nguyên và khả năng phục hồi hợp lý | Dịch vụ gián đoạn, đơn bị trùng hoặc mất |

**Thực hành:** chọn ba tài sản; với mỗi tài sản ghi chủ sở hữu trách nhiệm, ai cần quyền sử dụng, tình huống lạm dụng và tác động. Tránh câu trả lời chung chung như "phải an toàn": mục tiêu cần đủ cụ thể để kiểm tra.

**Tiêu chí đạt:** viết được ít nhất hai bất biến bảo mật có thể biến thành test, ví dụ "người dùng thuộc tenant A không thể đọc đơn thuộc tenant B" và "yêu cầu webhook thiếu xác thực không được chuyển đơn sang trạng thái đã thanh toán".

## 5. Chặng 2 — Nhận diện ranh giới tin cậy và đường tấn công

**Ranh giới tin cậy (trust boundary)** là nơi dữ liệu hoặc yêu cầu chuyển từ phạm vi có giả định bảo mật này sang phạm vi khác. Ranh giới có thể nằm giữa trình duyệt và API, các dịch vụ với nhau, hoặc ứng dụng và cơ sở dữ liệu. Tại ranh giới, hãy làm rõ ai đang được tin tưởng, tin vì bằng chứng nào và tin trong phạm vi hành động nào.

Quy trình thực hành:

1. Vẽ tác nhân, dịch vụ, kho dữ liệu và các luồng; ghi rõ giao thức, mục đích và dữ liệu nhạy cảm đi qua.
2. Khoanh vị trí dữ liệu đi từ bên ngoài vào, nơi phân quyền, nơi thay đổi trạng thái có giá trị và nơi quyền được chuyển tiếp giữa các thành phần.
3. Đặt câu hỏi lạm dụng cho mỗi điểm: nếu giả mạo danh tính, thay ID tài nguyên, gửi lại sự kiện, gửi dữ liệu quá lớn, làm lỗi thành phần phụ thuộc thì điều gì xảy ra?
4. Gắn rủi ro với một hoặc nhiều biện pháp kiểm soát; nêu cách kiểm chứng biện pháp đó.

Ví dụ, URL `GET /orders/123` nhận ID từ người dùng. Đổi `123` thành ID thuộc tài khoản khác là trường hợp phải kiểm thử; chỉ xác thực token là chưa đủ. Webhook có thể bị gửi lại nhiều lần; kiểm tra chữ ký thôi chưa giải quyết vấn đề xử lý lặp. Trạng thái đơn cần kiểm tra xác thực sự kiện, tính hợp lệ của chuyển trạng thái và tính idempotent.

**Tiêu chí đạt:** mọi luồng dữ liệu từ bên ngoài hoặc vượt ranh giới đều có câu trả lời cho ba câu hỏi: *nguồn được xác minh bằng gì, nguồn được phép làm gì, dữ liệu được kiểm tra ở đâu?*

## 6. Chặng 3 — Mặc định an toàn và đặc quyền tối thiểu

Hai nguyên tắc này gắn chặt với nhau nhưng xử lý hai vấn đề khác nhau:

- **Mặc định an toàn (secure defaults / fail-safe defaults):** khi chưa có quy tắc cho phép rõ ràng, hệ thống từ chối. Tài khoản mới không có quyền quản trị; API mới không tự động công khai; tài nguyên mới mang cấu hình truy cập hạn chế.
- **Đặc quyền tối thiểu (least privilege):** mỗi người, tiến trình hay dịch vụ chỉ có quyền cần thiết để hoàn thành nhiệm vụ, trong phạm vi tài nguyên và thời gian cần thiết. Dịch vụ chỉ đọc dữ liệu không cần quyền xóa bảng; nhân viên hỗ trợ không cần được xuất toàn bộ dữ liệu khách hàng.

Áp dụng **kiểm tra quyền cho từng thao tác nhạy cảm** ở phía máy chủ. Xác thực cho biết người gọi là ai; phân quyền quyết định người đó có thể làm gì với *tài nguyên cụ thể*. Không coi nút bị ẩn trên giao diện là biện pháp phân quyền.

Ma trận quyền tối giản cho ví dụ:

| Tác nhân | Đọc đơn | Sửa trạng thái thanh toán | Xuất dữ liệu hàng loạt |
| --- | --- | --- | --- |
| Khách hàng | Chỉ đơn của mình | Không | Không |
| Nhân viên hỗ trợ | Chỉ hồ sơ được giao, trường dữ liệu được phép | Không | Không theo mặc định |
| Bộ xử lý thanh toán | Chỉ thao tác cập nhật hợp lệ sau khi xác minh sự kiện | Có điều kiện | Không |
| Quản trị vận hành | Theo nhiệm vụ và quyền được phê duyệt | Không mặc định | Theo quy trình có kiểm soát |

Đoạn giả mã sau thể hiện chính sách **từ chối trước, cho phép khi đủ điều kiện**:

```python
def read_order(actor, order_id):
    order = repository.get(order_id)
    if order is None:
        return not_found()

    # Cả phạm vi tenant và quyền trên đơn đều do máy chủ kiểm tra.
    if actor.tenant_id != order.tenant_id:
        return not_found()  # Áp dụng chính sách tránh lộ sự tồn tại tài nguyên.
    if not policy.can_read_order(actor, order):
        return forbidden()

    return public_order_fields(order)
```

Mã trên là **minh họa nguyên tắc**, chưa phải mẫu ứng dụng đầy đủ: truy vấn, định danh, chuyển đổi dữ liệu và việc trả 403/404 phải theo chính sách bảo mật thống nhất. Với thao tác ghi, kiểm tra quyền và điều kiện chuyển trạng thái còn phải tránh lỗi cạnh tranh khi dữ liệu thay đổi; cân nhắc thực hiện trong giao dịch hoặc bằng ràng buộc dữ liệu phù hợp.

**Thực hành:** tạo ma trận vai trò–hành động–tài nguyên; kiểm thử cả yêu cầu hợp lệ lẫn trường hợp đổi ID, đổi tenant, gọi trực tiếp endpoint hoặc thiếu thông tin phân quyền. Liệt kê quyền DB/service account và bỏ mọi quyền không phục vụ nhiệm vụ.

**Tiêu chí đạt:** hệ thống từ chối yêu cầu không có chính sách cho phép; mọi quyền nâng cao có lý do, phạm vi và người chịu trách nhiệm rõ ràng.

## 7. Chặng 4 — Phòng vệ chiều sâu và phân tách trách nhiệm

**Phòng vệ chiều sâu (defense in depth)** đặt nhiều cơ chế độc lập, bổ sung cho nhau quanh tài sản quan trọng. Không nên phụ thuộc toàn bộ vào một lớp như firewall, gateway hoặc giao diện người dùng. Các lớp cần giải quyết những điểm thất bại khác nhau; lặp cùng một cấu hình sai ở ba nơi chưa chắc tạo được ba lớp bảo vệ.

Với luồng đọc đơn hàng, ví dụ các lớp bảo vệ gồm:

1. **Ở điểm vào:** TLS, giới hạn kích thước và tần suất yêu cầu, định tuyến đến endpoint được phép.
2. **Ở API:** xác thực người gọi và kiểm tra quyền gắn với tài nguyên ngay tại thao tác nghiệp vụ.
3. **Ở dữ liệu:** tài khoản dịch vụ chỉ có quyền cần thiết, phân vùng dữ liệu phù hợp, truy vấn tránh trả dư trường nhạy cảm.
4. **Ở vận hành:** nhật ký truy cập có kiểm soát, cảnh báo các mẫu bất thường, quy trình thu hồi quyền và phản ứng sự cố.

**Phân tách trách nhiệm** làm giảm hậu quả khi một người hoặc một thành phần bị lạm dụng. Chẳng hạn dịch vụ nhận webhook chỉ xác minh sự kiện và đẩy sự kiện hợp lệ đến bộ xử lý; nó không cần toàn bộ quyền quản trị đơn hàng. Người có quyền thay đổi cấu hình sản xuất không nhất thiết có quyền xem khóa bí mật ở dạng rõ.

Một kịch bản phản biện: *Nếu gateway vô tình cấu hình sai và chuyển mọi yêu cầu vào API, liệu một khách hàng có đọc được đơn của người khác?* Nếu API vẫn kiểm tra quyền trên từng đơn và DB giới hạn quyền truy cập, tác động của một lỗi cấu hình sẽ bị thu hẹp.

**Tiêu chí đạt:** nêu được ít nhất hai lớp kiểm soát thực sự độc lập cho mỗi tài sản quan trọng và diễn giải rủi ro còn lại nếu một lớp không hoạt động.

## 8. Chặng 5 — Xử lý lỗi và trạng thái bất thường theo hướng an toàn

**Fail secure (fail closed)** nghĩa là khi thiếu bằng chứng để cấp quyền hoặc không xác minh được điều kiện bảo mật, hệ thống không tự mở quyền hoặc chấp nhận thao tác nguy hiểm. Cần phân biệt từ chối hành động rủi ro với ngừng hoàn toàn dịch vụ: mục tiêu là duy trì trạng thái an toàn, đồng thời cho phép khôi phục có kiểm soát.

| Tình huống | Hành vi không an toàn | Hướng xử lý an toàn hơn |
| --- | --- | --- |
| Dịch vụ phân quyền không phản hồi | Bỏ qua kiểm tra và cho phép | Từ chối thao tác nhạy cảm, trả lỗi thích hợp, phát tín hiệu vận hành |
| Webhook thanh toán không xác minh được chữ ký | Ghi `paid` để tránh mất đơn | Không thay trạng thái; ghi nhận lỗi an toàn và xử lý lại nếu hợp lệ |
| Hệ thống gửi lại cùng sự kiện | Cộng tiền hoặc giao hàng nhiều lần | Xử lý idempotent bằng định danh sự kiện và ràng buộc nghiệp vụ |
| Lỗi cơ sở dữ liệu | Trả truy vấn SQL, token hoặc stack trace cho máy khách | Thông báo lỗi tối giản; lưu chi tiết cần thiết trong nhật ký đã kiểm soát |
| Hết hạn phiên hoặc thiếu quyền | Dùng quyền mặc định cao hơn | Bắt buộc xác thực lại hoặc từ chối |

Thử nghiệm lỗi cần trả lời câu hỏi: hệ thống **giữ được bất biến bảo mật** nào khi timeout, khởi động lại, mất kết nối hoặc nhận dữ liệu ngoài dự kiến? Ví dụ, thanh toán chưa được xác minh không được tự động biến thành "đã thanh toán" khi hàng đợi tạm ngừng. Nhật ký giúp điều tra nhưng không nên chứa token, mật khẩu, thông tin thanh toán thô hoặc dữ liệu cá nhân không cần thiết.

**Tiêu chí đạt:** có bảng ít nhất năm kịch bản lỗi kèm trạng thái kỳ vọng, cách quan sát và cơ chế phục hồi; không có trường hợp bỏ qua kiểm tra quyền vì lỗi phụ thuộc.

## 9. Chặng 6 — Thu nhỏ bề mặt tấn công

**Bề mặt tấn công (attack surface)** là tập các điểm mà tác nhân có thể tương tác với hệ thống theo cách có khả năng gây rủi ro: cổng mạng, API, giao diện quản trị, tính năng tải tệp, webhook, tài khoản, phụ thuộc, cấu hình và đường dữ liệu. Giảm bề mặt tấn công nghĩa là **loại bỏ hoặc giới hạn những khả năng không cần thiết**, không chỉ che giấu chúng.

Hãy kiểm kê theo góc nhìn người tấn công:

| Điểm tiếp xúc | Câu hỏi rà soát | Quyết định ví dụ |
| --- | --- | --- |
| Endpoint công khai | Có bắt buộc công khai không? Cần phương thức HTTP nào? | Tắt API thử nghiệm; chỉ mở các route cần dùng |
| Giao diện quản trị | Ai có thể đi đến giao diện này? | Đưa vào vùng truy cập kiểm soát và yêu cầu quyền riêng |
| Tài khoản dịch vụ | Có quyền truy cập lan sang hệ thống khác? | Dùng tài khoản riêng, scope quyền và quản lý vòng đời credential |
| Cổng và dịch vụ nền | Có thành phần mặc định nào chưa sử dụng? | Tắt dịch vụ, cổng và giao thức không dùng |
| Dữ liệu trả về | API có trả thừa trường nhạy cảm? | Chỉ trả trường phục vụ nghiệp vụ, giới hạn truy vấn |
| Tính năng tải nội dung | Có kiểm tra loại, kích thước và nơi lưu? | Giới hạn định dạng và xử lý nội dung trong vùng cô lập phù hợp |

Đừng đánh đồng "chỉ dùng trong nội bộ" với "không cần kiểm soát". Một endpoint không có liên kết trên giao diện nhưng vẫn gọi trực tiếp được vẫn thuộc bề mặt tấn công. Bề mặt giảm đi phải được xác minh bằng cấu hình triển khai, danh sách route và kiểm thử từ góc nhìn mạng/người dùng thích hợp.

**Tiêu chí đạt:** lập được danh mục điểm vào, chủ sở hữu, mục đích, ai được phép truy cập và quyết định giữ/thu hẹp/loại bỏ; chứng minh được các điểm đã loại bỏ không còn truy cập được.

## 10. Chặng 7 — Đánh giá quyết định kiến trúc trước triển khai

Không có một nguyên tắc đơn lẻ bảo đảm hệ thống an toàn. Đánh giá kiến trúc cần xem **mối liên hệ giữa tài sản, đe dọa, quyết định, biện pháp kiểm soát, chi phí vận hành và rủi ro còn lại**. Đề xuất tốt phải đủ rõ để một người khác kiểm tra, chứ không chỉ nói "nên dùng bảo mật nhiều lớp".

Trước khi duyệt, thực hiện phiên rà soát với các câu hỏi:

1. Có tài sản quan trọng, đường dữ liệu hay ranh giới tin cậy nào chưa được thể hiện trên sơ đồ?
2. Quyền mặc định của người dùng, API, dịch vụ và cơ sở dữ liệu là gì? Ai có thể nâng quyền, bằng quy trình nào?
3. Nếu một lớp phòng vệ thất bại, lớp nào còn bảo vệ tài sản?
4. Nếu phụ thuộc bị lỗi, trạng thái còn lại có giữ được bất biến bảo mật không?
5. Có endpoint, quyền, dữ liệu hoặc tích hợp nào có thể bỏ bớt?
6. Giải pháp sẽ được kiểm chứng thế nào trong kiểm thử, cấu hình, quan sát vận hành và quy trình xử lý sự cố?
7. Rủi ro nào chưa được xử lý, mức độ ảnh hưởng ra sao và ai chịu trách nhiệm chấp nhận/khắc phục?

### Mẫu bản ghi quyết định kiến trúc (ADR)

```text
Tiêu đề: ADR-SEC-01 — Kiểm soát quyền truy cập đơn hàng
Trạng thái: Đề xuất / Đã chấp thuận / Cần bổ sung
Bối cảnh: API GET /orders/{id} phục vụ nhiều khách hàng/tenant.
Tài sản & ranh giới: Thông tin đơn hàng; từ client bên ngoài vào API/DB.
Đe dọa: Người gọi thay order ID để xem đơn của người khác.
Quyết định: Xác thực + kiểm tra tenant/ownership cho mỗi yêu cầu ở API;
            tài khoản DB có quyền tối thiểu; chỉ trả trường dữ liệu cần thiết.
Đánh đổi: Phát sinh chi phí truy vấn kiểm tra quyền và bảo trì chính sách.
Rủi ro còn lại: Sai sót ở policy hoặc ánh xạ quyền; cần kiểm thử hồi quy.
Bằng chứng: Test cross-tenant, test quyền thiếu, rà soát DB grants.
Người chịu trách nhiệm: Chủ sở hữu API và người phê duyệt kiến trúc.
Điều kiện triển khai: Các phép thử và rà soát quyền đạt yêu cầu.
```

**Tiêu chí đạt:** mỗi rủi ro đáng kể có quyết định xử lý hoặc chấp nhận rủi ro được ghi nhận; mỗi quyết định có ít nhất một cách xác minh, và điều kiện chấp thuận được công bố trước triển khai.

## 11. Chặng 8 — Bài thực hành tổng hợp

**Đề bài:** nhóm mở thêm tính năng "nhân viên hỗ trợ tra cứu đơn theo mã" và "nhận webhook xác nhận thanh toán". Bản thiết kế ban đầu cho nhân viên hỗ trợ đọc mọi đơn, cho webhook cập nhật trực tiếp cột `paid`, và trả chi tiết lỗi cơ sở dữ liệu về máy khách. Hãy chỉnh lại trước khi đưa lên môi trường sản xuất.

Thực hiện theo trình tự:

1. **Định nghĩa bất biến:** khách hàng chỉ xem đơn của họ; nhân viên hỗ trợ chỉ xem hồ sơ được giao và những trường cần thiết; đơn chỉ được đánh dấu thanh toán khi có sự kiện hợp lệ; lỗi không làm thay đổi các nguyên tắc này.
2. **Vẽ sơ đồ:** khách hàng, nhân viên, API, hệ thống thanh toán, DB và hàng đợi; đánh dấu ranh giới cùng vị trí kiểm tra quyền, xác minh webhook, ghi trạng thái.
3. **Thiết lập mặc định:** route hỗ trợ mặc định từ chối nếu thiếu quyền; tài khoản xử lý webhook chỉ có quyền phù hợp; endpoint quản trị không công khai tùy tiện.
4. **Thiết kế các lớp:** kiểm tra truy cập ở API, quyền DB giới hạn, xác minh sự kiện và quy tắc chuyển trạng thái ở bộ xử lý, ghi nhận sự kiện phục vụ kiểm toán.
5. **Thiết kế lỗi:** chữ ký sai → không chuyển `paid`; webhook trùng → không xử lý trùng tác động; phân quyền bị gián đoạn → từ chối hành động nhạy cảm; lỗi DB → không lộ thông tin nội bộ.
6. **Loại bỏ điểm vào dư thừa:** xóa route debug, giảm dữ liệu trả về và đóng quyền không sử dụng.
7. **Viết ADR:** ghi nhận lựa chọn, rủi ro còn lại và bằng chứng cần có trước khi triển khai.

Để tự kiểm tra, viết ít nhất sáu kịch bản: (a) khách hàng A truy cập đơn B; (b) nhân viên hỗ trợ truy cập đơn ngoài phạm vi được giao; (c) request không có quyền; (d) webhook có chữ ký không hợp lệ; (e) gửi lặp cùng sự kiện thanh toán; (f) hệ thống phân quyền/DB không sẵn sàng. Với mỗi kịch bản ghi **đầu vào → kiểm soát nào kích hoạt → kết quả mong đợi → dấu vết để xác minh**. Thêm một kịch bản cho phép hợp lệ để bảo đảm chính sách không chặn chức năng cần thiết.

Một bản nộp tốt gồm **sơ đồ, bảng tài sản, bảng quyền, bảng lỗi, danh mục bề mặt tấn công, ADR và các kịch bản kiểm thử**. Đây là chứng cứ người học biết vận dụng nguyên tắc vào thiết kế, không phải chứng minh hệ thống đã hoàn toàn an toàn.

## 12. Nhịp học gợi ý và cách tự đánh giá

Có thể chia thành bốn buổi, tùy nền tảng của người học:

| Buổi | Học và thực hành | Đầu ra có thể kiểm tra |
| --- | --- | --- |
| 1 | Chặng 1–2: tài sản, dữ liệu, đe dọa và ranh giới | Sơ đồ có chú thích + hai bất biến bảo mật |
| 2 | Chặng 3–4: quyền, mặc định, phòng vệ chiều sâu | Ma trận quyền + các lớp phòng vệ cho hai luồng |
| 3 | Chặng 5–6: lỗi, trạng thái an toàn, bề mặt tấn công | Bảng xử lý lỗi + danh mục điểm vào đã rà soát |
| 4 | Chặng 7–8: thẩm định kiến trúc và bài tổng hợp | ADR + kịch bản kiểm thử chấp nhận/loại bỏ yêu cầu |

Hãy tự đánh giá theo ba mức: **nhận biết** (giải thích được nguyên tắc), **áp dụng** (phát hiện lỗi trong tình huống và đề xuất thay đổi), **kiểm chứng** (chứng minh bằng mô hình, kiểm thử hoặc cấu hình rằng thay đổi đạt mục tiêu). Người hoàn thành lộ trình cần đạt mức *kiểm chứng* với ít nhất một luồng nghiệp vụ nhạy cảm.

Những nhầm lẫn cần tránh khi tự đánh giá:

- **"Đã đăng nhập" không tương đương "được phép truy cập mọi tài nguyên".** Kiểm tra quyền theo đối tượng và hành động vẫn cần thiết.
- **"Có firewall" không tương đương "đã phòng vệ chiều sâu".** Phải xét rủi ro nếu firewall/gateway cấu hình sai.
- **"Lỗi thì cho qua để hệ thống chạy tiếp" có thể phá vỡ bất biến bảo mật.** Chức năng nhạy cảm cần dừng ở trạng thái an toàn.
- **"API không có trên giao diện" không có nghĩa API không thể bị gọi.** Điểm vào phải thực sự được gỡ, giới hạn hoặc bảo vệ.
- **"Áp dụng càng nhiều biện pháp càng tốt" không phải tiêu chí duy nhất.** Cần biện pháp phù hợp rủi ro, vận hành được và có bằng chứng kiểm chứng.

### Câu hỏi ôn tập

1. Vì sao việc xác thực thành công không ngăn được người dùng thay ID để xem tài nguyên của người khác?
2. Nếu cơ chế phân quyền gặp timeout, lựa chọn nào giữ được trạng thái an toàn và nhóm phải thiết kế phục hồi thế nào?
3. Hai biện pháp nào còn bảo vệ dữ liệu đơn hàng khi cấu hình gateway gặp lỗi? Chúng có thực sự độc lập không?
4. Cách nào chứng minh endpoint debug đã được loại khỏi bề mặt tấn công sau khi triển khai?
5. Một ADR có đủ thông tin gì để kiến trúc sư, lập trình viên và vận hành cùng kiểm chứng trước khi phát hành?

**Điểm kết thúc của lộ trình:** người học có thể nhận một sơ đồ hoặc tính năng mới, chỉ ra điểm tin cậy và rủi ro, chọn nguyên tắc thiết kế phù hợp, viết quyết định có đánh đổi rõ ràng và đề xuất bằng chứng nghiệm thu. Tư duy này tiếp tục được áp dụng mỗi khi có người dùng, luồng dữ liệu, tích hợp hoặc quyền hạn mới.
