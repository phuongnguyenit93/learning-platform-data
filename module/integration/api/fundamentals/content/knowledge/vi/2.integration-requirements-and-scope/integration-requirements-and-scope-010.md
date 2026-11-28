# Ghi nhận giả định, giới hạn và các trường hợp nằm ngoài phạm vi

## 1. Vì sao xác định phạm vi chưa đủ?

Trước khi thiết kế endpoint, cấu trúc JSON hay mã HTTP, hai bên tích hợp cần thống nhất **API sẽ giải quyết nhu cầu nào, trong điều kiện nào và không chịu trách nhiệm cho những gì**. Nếu chỉ ghi “Tích hợp hệ thống bán hàng với đơn vị vận chuyển”, mỗi nhóm có thể tưởng tượng một hợp đồng khác nhau:

- Nhóm bán hàng nghĩ rằng gửi yêu cầu là **đã tạo vận đơn thành công**.
- Nhóm vận chuyển hiểu rằng API chỉ **tiếp nhận yêu cầu**, còn cấp vận đơn là một bước xử lý sau.
- Nhóm phát triển mặc định có thể gửi lại request khi timeout, trong khi hệ thống đích chưa hỗ trợ chống tạo vận đơn trùng.
- Nhóm vận hành tưởng trạng thái được đẩy bằng webhook, nhưng đội API chỉ dự kiến cơ chế truy vấn định kỳ.

Những hiểu lầm trên có thể tồn tại dù hai đội đã thống nhất một URL và một bản nháp OpenAPI. Chúng bắt nguồn từ các **giả định chưa kiểm chứng**, **giới hạn chưa được công bố** và **những phần việc chưa xác định nằm trong hay ngoài phạm vi**.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem là hợp đồng giao tiếp giữa các hệ thống. Hợp đồng này bao gồm mô hình request–response, dữ liệu trao đổi, HTTP, lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Vì vậy, việc ghi nhận ba loại thông tin nói trên là một bước thiết kế nền tảng, giúp giảm tranh cãi khi triển khai, kiểm thử và vận hành.

**Mục tiêu học tập:** sau bài học, bạn có thể phân biệt giả định, giới hạn và ngoài phạm vi; thiết lập sổ theo dõi có người xác nhận; chuyển chúng thành điều khoản hợp đồng và tiêu chí nghiệm thu; và xử lý khi một giả định không còn đúng.

## 2. Phân biệt giả định, giới hạn và ngoài phạm vi

Ba khái niệm thường xuất hiện gần nhau nhưng có vai trò khác nhau.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong tích hợp | Hành động cần làm |
| --- | --- | --- | --- |
| **Giả định (assumption)** | “Điều gì đang được coi là đúng nhưng chưa được xác minh đủ?” | “Mỗi `externalOrderId` là duy nhất trong một đối tác.” | Ghi mức độ tin cậy, chủ sở hữu, cách và hạn xác nhận |
| **Giới hạn (constraint/limit)** | “Điều kiện bắt buộc nào giới hạn giải pháp hoặc hành vi hệ thống?” | “Đối tác chỉ cho phép tối đa 60 request/phút.” | Công bố phạm vi áp dụng, cách đo và cách API phản ứng khi vượt giới hạn |
| **Ngoài phạm vi (out of scope)** | “Công việc hoặc trách nhiệm nào không được cam kết trong đợt tích hợp này?” | “Đợt 1 chưa cung cấp API hủy vận đơn.” | Nêu rõ chức năng bị loại trừ, hậu quả và phương án xử lý liên quan |

Một số khái niệm liên quan:

- **Yêu cầu (requirement)** là hành vi hoặc điều kiện mà giải pháp **phải đáp ứng**, ví dụ “Client có thể tra cứu trạng thái vận đơn bằng mã yêu cầu”.
- **Phụ thuộc (dependency)** là điều kiện từ hệ thống, đội nhóm hoặc quyết định khác cần có để triển khai, ví dụ “Phải được cấp thông tin xác thực cho môi trường kiểm thử”. Phụ thuộc có thể tạo ra một giả định hoặc giới hạn, nhưng bản thân nó cần theo dõi tiến độ riêng.
- **Rủi ro (risk)** là khả năng xảy ra sự kiện gây hậu quả bất lợi, ví dụ “Nếu khóa định danh không duy nhất, thử lại có thể tạo bản ghi trùng”. Rủi ro không phải cách viết khác của giả định: nó mô tả **hậu quả có thể xảy ra nếu giả định sai**.
- **Quyết định (decision)** là lựa chọn đã được người có thẩm quyền chấp thuận, ví dụ “Đợt 1 dùng polling; webhook được đánh giá ở đợt sau”.

### Cùng một vấn đề, ba cách ghi khác nhau

Xét trường hợp hệ thống vận chuyển nhận yêu cầu tạo vận đơn:

> **Giả định A-01:** Hệ thống bán hàng có thể cung cấp một `externalOrderId` không đổi và duy nhất trong từng đối tác. Chưa được đội bán hàng xác nhận bằng kiểm thử dữ liệu.

> **Giới hạn C-01:** Trong đợt 1, API chỉ chấp nhận tối đa 60 request tạo vận đơn/phút cho mỗi đối tác, theo giới hạn giả định của ví dụ này; hành vi vượt giới hạn phải được xác nhận trước phát hành.

> **Ngoài phạm vi O-01:** Chức năng tự động hủy vận đơn sau khi tạo không nằm trong đợt 1. Quy trình xử lý yêu cầu hủy sẽ được thống nhất riêng.

Nếu A-01 được xác minh, nó có thể trở thành **yêu cầu dữ liệu được xác nhận**. C-01 là một **ràng buộc phải thiết kế và kiểm thử**. O-01 xác định **ranh giới cam kết**. Không nên trộn cả ba vào một câu mơ hồ như “Hệ thống sẽ hỗ trợ đơn hàng trong giới hạn hiện tại”.

## 3. Thu thập thông tin trước khi viết sổ giả định

Ghi nhận hiệu quả bắt đầu bằng việc hỏi đúng người và kiểm tra bằng chứng, thay vì chỉ suy diễn từ màn hình nghiệp vụ hoặc một bản mô tả sơ bộ.

| Góc nhìn | Câu hỏi cần đặt | Vai trò nên tham gia |
| --- | --- | --- |
| **Mục tiêu tích hợp** | Sự kiện nào kích hoạt trao đổi? Kết quả kinh doanh đo được là gì? | Chủ sản phẩm/nghiệp vụ |
| **Dòng dữ liệu** | Dữ liệu nào được gửi? Ai tạo, sở hữu và có quyền sửa từng trường? | Chủ dữ liệu, nhà phân tích, kỹ thuật |
| **Vòng đời** | “Tiếp nhận”, “xử lý”, “hoàn tất” khác nhau thế nào? Có trường hợp hủy hoặc đảo ngược? | Chủ quy trình hai bên |
| **Ranh giới hệ thống** | Hệ thống nào kiểm tra, lưu dữ liệu, quyết định giá trị cuối và phát thông báo? | Kiến trúc sư, nhóm tích hợp |
| **Bảo mật** | Danh tính bên gọi, quyền theo tenant, phân loại dữ liệu và yêu cầu lưu giữ ra sao? | Nhóm bảo mật và chủ dữ liệu |
| **Độ tin cậy** | Nếu timeout, mất mạng, gửi trùng, chậm đồng bộ thì làm gì? | Nhóm tích hợp, vận hành |
| **Hiệu năng/vận hành** | Khối lượng đỉnh, timeout, rate limit, giờ bảo trì và cách giám sát? | Vận hành, nhà cung cấp API |
| **Tiến hóa** | Client cũ được hỗ trợ bao lâu? Thay đổi schema, enum hoặc endpoint được thông báo thế nào? | Chủ API và các bên tiêu thụ |

**Nguồn bằng chứng** có thể là hợp đồng nghiệp vụ đã chấp thuận, tài liệu API có phiên bản, dữ liệu mẫu được phép sử dụng, kết quả thử tích hợp, log đã loại thông tin nhạy cảm và xác nhận bằng văn bản của người phụ trách. Nếu thông tin chỉ xuất phát từ câu “chắc là vậy”, hãy ghi là **chưa xác nhận**.

### Phân biệt “chưa biết” với “không hỗ trợ”

“Chưa biết đối tác có hỗ trợ webhook không” là **câu hỏi mở**, không có nghĩa webhook không được hỗ trợ. “Đã quyết định đợt 1 không triển khai webhook” là **ngoài phạm vi**. “Webhook chỉ gửi được đến URL HTTPS công khai” là một **giới hạn kỹ thuật**, nếu đã có bằng chứng xác nhận. Viết đúng loại giúp tránh tình trạng một sự thật chưa kiểm tra bị biến thành cam kết.

## 4. Tạo sổ giả định có thể kiểm chứng

Một giả định chỉ hữu ích khi có cách xác minh và người chịu trách nhiệm. Nên dùng **assumption register** với tối thiểu các trường:

| Trường | Ý nghĩa |
| --- | --- |
| **ID** | Mã duy nhất, ổn định như `A-01` để tham chiếu từ đặc tả và kiểm thử |
| **Phát biểu** | Một mệnh đề cụ thể, có thể kiểm chứng, tránh “hệ thống ổn định” hoặc “dữ liệu chuẩn” |
| **Nguồn/bằng chứng hiện có** | Tài liệu, kết quả kiểm thử hoặc người đã cung cấp thông tin |
| **Người xác nhận** | Vai trò có thẩm quyền xác nhận đúng/sai; khác với người ghi chép |
| **Trạng thái** | Chưa xác nhận, đang xác minh, đã xác nhận, bị bác bỏ hoặc đã thay thế |
| **Hạn xác nhận** | Mốc trước thời điểm phải chốt thiết kế, kiểm thử hoặc phát hành |
| **Cách xác minh** | Truy vấn dữ liệu, thử API, xem hồ sơ giao diện, xác nhận nghiệp vụ... |
| **Tác động nếu sai** | Những thay đổi cần làm về schema, HTTP, bảo mật, retry, tiến độ... |
| **Quyết định sau xác minh** | Cập nhật yêu cầu/giới hạn, đổi phạm vi hoặc mở rủi ro và kế hoạch xử lý |

Ví dụ sổ giả định cho một dự án **giả định** tích hợp bán hàng và vận chuyển:

| ID | Giả định cần kiểm tra | Chủ xác nhận | Cách xác minh | Hậu quả nếu sai | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| `A-01` | `externalOrderId` duy nhất trong từng đối tác | Chủ dữ liệu hệ bán hàng | Kiểm tra dữ liệu mẫu và quy tắc sinh ID | Phải bổ sung khóa khác để chống trùng | Chưa xác nhận |
| `A-02` | Đối tác không cần biết trạng thái vận đơn ngay trong response tạo mới | Chủ sản phẩm hai bên | Thống nhất luồng nghiệp vụ và thời gian chấp nhận chờ | Có thể phải đổi từ bất đồng bộ sang mô hình khác | Đang xác minh |
| `A-03` | Mọi thời điểm gửi qua API có múi giờ hoặc dùng UTC | Chủ tích hợp hai bên | Soát schema và dữ liệu lịch sử | Nguy cơ sai thời hạn lấy hàng | Chưa xác nhận |
| `A-04` | Client có thể giữ và gửi lại khóa idempotency cho cùng một ý định tạo | Nhóm phát triển phía gọi | Kiểm thử retry sau mất kết nối | Phải xây cơ chế tra cứu/chống trùng thay thế | Chưa xác nhận |

**Lưu ý:** đây là tình huống minh họa, không phải số liệu hay quy định thực tế của một hệ thống. Người phụ trách phải xác nhận từ hệ thống đích trước khi chuyển thành yêu cầu chính thức.

### Cách viết một giả định đủ tốt

So sánh:

- **Mơ hồ:** “Mã đơn hàng luôn đúng.”
- **Có thể kiểm chứng:** “Trong phạm vi một `partnerId`, `externalOrderId` là chuỗi không rỗng, không đổi sau khi tạo và không được tái sử dụng cho hai đơn khác nhau; đội dữ liệu hệ bán hàng xác nhận bằng quy tắc sinh ID và kiểm tra mẫu trước khi chốt thiết kế.”

Một giả định tốt phải có **phạm vi**, **điều kiện đúng/sai** và **cách xác minh**. Không nên chọn cách “cứ triển khai trước” nếu giả định ảnh hưởng đến tiền, dữ liệu cá nhân, quyền truy cập hoặc khả năng tránh giao dịch trùng.

### Vòng đời của giả định

~~~text
Phát hiện điều chưa chắc chắn
            |
            v
     Ghi ID và tác động
            |
            v
Giao người xác nhận + thời hạn
            |
            v
   Thu thập bằng chứng
      /           \
     /             \
Được xác nhận    Bị bác bỏ
     |               |
     v               v
Chuyển thành      Điều chỉnh thiết kế,
yêu cầu/giới hạn  phạm vi và rủi ro
đã xác nhận           |
     \_______________/
             |
             v
     Cập nhật hợp đồng,
     kiểm thử và quyết định
~~~

Không xóa bản ghi khi giả định bị bác bỏ: giữ lịch sử, bằng chứng và quyết định giúp giải thích vì sao hợp đồng thay đổi.

## 5. Ghi nhận giới hạn với đơn vị đo và phạm vi áp dụng

Giới hạn có thể xuất phát từ hệ thống nguồn, nhà cung cấp, ngân sách, chính sách bảo mật hoặc khả năng vận hành. Phát biểu “API chịu tải tốt” không đủ để một bên tích hợp thiết kế client. Thay vào đó, cần chỉ rõ **đại lượng, đơn vị, đối tượng áp dụng, thời điểm và cách xử lý khi chạm giới hạn**.

| Loại giới hạn | Ví dụ cần làm rõ | Ảnh hưởng tới hợp đồng API |
| --- | --- | --- |
| **Chức năng** | Chỉ hỗ trợ tạo và tra cứu vận đơn; chưa hỗ trợ sửa địa chỉ sau tạo | Danh sách endpoint, trạng thái được phép chuyển |
| **Dữ liệu** | Độ dài `externalOrderId`, số phần tử `items`, đơn vị tiền, định dạng ngày | Schema, validation, mã lỗi |
| **Lưu lượng** | Số request/phút tính theo tenant hay toàn API; burst có được phép không | 429, `Retry-After`, backoff, hàng đợi |
| **Thời gian** | Timeout, thời gian xử lý dự kiến, khoảng trễ đồng bộ | 202, API tra cứu trạng thái, kỳ vọng nhất quán |
| **Bảo mật** | Phạm vi token, quyền theo đối tác, giới hạn IP hoặc dữ liệu được phép lưu | Security scheme, 401/403, kiểm tra quyền từng tài nguyên |
| **Hạ tầng** | Chỉ triển khai một vùng, phụ thuộc hệ thống đích theo lịch bảo trì | Xử lý 503, lịch bảo trì và phương án dự phòng |
| **Vận hành** | Giữ log hoặc dữ liệu trạng thái trong thời gian đã thỏa thuận | Khả năng tra cứu, hỗ trợ sự cố, chính sách lưu trữ |
| **Thay đổi** | Khung thời gian thông báo breaking change và kỳ hạn dùng phiên bản cũ | Versioning, deprecation, kế hoạch nâng cấp client |

### Ví dụ viết giới hạn có thể kiểm thử

Thay cho “API không hỗ trợ quá nhiều request”, viết một điều khoản minh họa:

> **C-02 — Giới hạn tốc độ (giả định cần phê duyệt):** Mỗi `partnerId` được gửi tối đa 60 request/phút tới `POST /v1/shipments`, tính theo cửa sổ thời gian được nhà cung cấp quy định. Request vượt hạn mức nhận `429 Too Many Requests`; server có thể cung cấp `Retry-After`. Cách tính cửa sổ, cho phép burst và hạn mức khác cho môi trường kiểm thử phải được hai bên xác nhận trước khi ký hợp đồng API.

Điều khoản này chỉ có giá trị sau khi chốt **số lượng**, **scope tính**, **cách đo** và **hành vi API**. Nếu thời hạn còn chưa rõ, phải để trạng thái **đề xuất**, không âm thầm ghi như một đảm bảo đã được phía đích chấp thuận.

Một ví dụ khác:

> **C-03 — Quy ước thời gian:** Trường `pickupAt` dùng chuỗi ngày giờ RFC 3339 có offset múi giờ. Nếu bên gọi không cung cấp offset, server trả lỗi validation đã công bố. Hai bên cần xác nhận quy tắc này tương thích với hệ thống nguồn.

Giới hạn có thể dẫn đến thiết kế cụ thể: chọn một schema rõ ràng, đưa thông tin vào tài liệu OpenAPI, thêm kiểm thử 429/422, dùng hàng đợi, hoặc giảm tốc độ phía client. **Ghi nhận không có nghĩa là đã giải quyết**; cần chỉ ra tác động và hạng mục triển khai đi kèm.

## 6. Xác định rõ những gì nằm ngoài phạm vi

Danh sách ngoài phạm vi giúp hai bên thống nhất **đợt bàn giao này không bao gồm chức năng hoặc trách nhiệm nào**. Nó không phải nơi “giấu” các vấn đề quan trọng chưa giải quyết.

Một mục ngoài phạm vi nên có bốn phần:

1. **Chức năng/trách nhiệm bị loại trừ:** mô tả cụ thể thay vì “các tính năng nâng cao”.
2. **Ranh giới áp dụng:** áp dụng cho endpoint nào, giai đoạn nào, dữ liệu hoặc trường hợp nào.
3. **Hệ quả đối với client và nghiệp vụ:** bên gọi sẽ làm gì khi gặp tình huống đó.
4. **Hướng xử lý:** quy trình thủ công, hệ thống khác, điều kiện đề xuất cho giai đoạn sau hoặc chủ sở hữu quyết định.

Ví dụ:

| ID | Ngoài phạm vi đợt 1 | Hệ quả/hướng xử lý |
| --- | --- | --- |
| `O-01` | **Hủy vận đơn qua API** sau khi vận đơn đã được cấp | Chưa công bố endpoint hủy; yêu cầu hủy theo quy trình hỗ trợ riêng đã được hai bên thống nhất |
| `O-02` | **Webhook đẩy thay đổi trạng thái** | Client tra cứu qua `GET /v1/shipments/{id}`; tần suất polling phải tôn trọng rate limit |
| `O-03` | **Đồng bộ toàn bộ lịch sử vận đơn trước ngày triển khai** | Nếu cần chuyển dữ liệu lịch sử, phải có một hạng mục migration riêng |
| `O-04` | **Đối soát cước và thanh toán** | Phạm vi API chỉ liên quan tạo và theo dõi vận đơn; nghiệp vụ tài chính thuộc luồng/hợp đồng khác |
| `O-05` | **Chỉnh sửa người nhận sau khi vận đơn đã tiếp nhận** | Phải định nghĩa cách xử lý qua kênh hỗ trợ hoặc giai đoạn tiếp theo; không giả định client có thể `PATCH` |

**Ngoài phạm vi không có nghĩa bỏ qua an toàn.** Chẳng hạn, “không làm giao diện quản trị quyền” có thể nằm ngoài phạm vi, nhưng API vẫn phải kiểm tra phân quyền ở runtime. “Không thực hiện đối soát thanh toán” không có nghĩa được bỏ qua xử lý trùng request tạo vận đơn, vì tạo trùng vẫn gây rủi ro cho phạm vi đã cam kết.

### Phân biệt ngoài phạm vi với trường hợp lỗi

Nếu không cung cấp `DELETE /v1/shipments/{id}`, không nhất thiết phải định nghĩa một lỗi nghiệp vụ cho request xóa này; nó đơn giản là **operation chưa được công bố**. Nếu công bố `POST /v1/shipments/{id}/cancel` nhưng chỉ cho hủy ở một số trạng thái, đó là **chức năng trong phạm vi có quy tắc nghiệp vụ**, và API cần nêu rõ lỗi như 409 khi trạng thái không cho phép. Đừng ghi “hủy vận đơn ngoài phạm vi” trong khi tài liệu vẫn có endpoint hủy.

### Chú ý đến trách nhiệm giữa hai bên

Ranh giới phạm vi cần nói rõ **ai làm gì**: hệ thống bán hàng chịu trách nhiệm kiểm tra người dùng có quyền khởi tạo yêu cầu; dịch vụ vận chuyển vẫn phải tự xác thực và kiểm tra quyền của bên gọi; mỗi bên chịu trách nhiệm về dữ liệu do mình phát sinh và những cam kết đã thống nhất. Không dùng cụm “đối tác tự chịu trách nhiệm dữ liệu” để che phần API bắt buộc kiểm tra theo hợp đồng hoặc bảo mật.

## 7. Tình huống xuyên suốt: tích hợp tạo và theo dõi vận đơn

Giả sử **hệ thống bán hàng A** cần gửi yêu cầu tạo vận đơn cho **dịch vụ vận chuyển B**. Mục tiêu giai đoạn đầu được đề xuất là:

> Khi một đơn hàng đạt trạng thái sẵn sàng giao, A có thể yêu cầu B tiếp nhận yêu cầu vận chuyển và sau đó tra cứu trạng thái xử lý, với khả năng phát hiện lỗi và tránh tạo trùng khi kết nối không ổn định.

Đây là **bài toán minh họa**, không phải thông tin về một hệ thống có thật. Các con số, endpoint và chính sách bên dưới đều là đề xuất cần được xác nhận khi dùng trong dự án.

### 7.1. Chốt hành vi dự kiến trước khi chốt URL

| Hạng mục | Trong phạm vi dự kiến | Cần xác nhận thêm |
| --- | --- | --- |
| Tạo yêu cầu | `POST /v1/shipments` với `externalOrderId`, thông tin người nhận và gói hàng | Các trường dữ liệu tối thiểu, loại dữ liệu nhạy cảm |
| Phản hồi tiếp nhận | Trả `202 Accepted` cùng `requestId` và đường dẫn tra cứu | Hệ thống B có hỗ trợ xử lý bất đồng bộ thật không? |
| Tra cứu kết quả | `GET /v1/shipments/requests/{requestId}` trả trạng thái xử lý | Tập trạng thái, thời hạn lưu request, tần suất polling |
| Xác thực | Token theo cơ chế hai bên chọn | Cách cấp/thu hồi token, quyền và tenant |
| Chống trùng | Khóa idempotency trên một yêu cầu tạo vận đơn | Cách nhận biết cùng payload, thời hạn giữ khóa và xử lý xung đột |
| Phục hồi lỗi | Trả HTTP status, error code và request ID | Các loại lỗi có thể retry và thời gian chờ |

Đề xuất dùng **202 Accepted** chỉ hợp lý khi API thật sự nhận yêu cầu để xử lý tiếp và cung cấp cách theo dõi trạng thái. Nếu B đã cấp vận đơn trong cùng request, thiết kế có thể phù hợp hơn với **201 Created** và `Location` đến tài nguyên mới. Không được tự chọn status chỉ vì “sẽ xây API”.

### 7.2. Ví dụ hợp đồng request–response ở trạng thái đề xuất

~~~http
POST /v1/shipments HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: partner-a-order-7842

{
  "externalOrderId": "order-7842",
  "recipient": {
    "name": "Khach hang mau",
    "address": "Dia chi minh hoa"
  },
  "packages": [
    {
      "weightGrams": 750
    }
  ]
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipments/requests/req-27b4
X-Request-Id: req-27b4

{
  "requestId": "req-27b4",
  "status": "QUEUED",
  "statusUrl": "/v1/shipments/requests/req-27b4"
}
~~~

Lưu ý tính chất **minh họa** của các trường: `Idempotency-Key` chỉ phát huy tác dụng khi B thực sự triển khai cơ chế chống trùng; `weightGrams` dùng gram là một đề xuất cần xác nhận; thông tin người nhận là dữ liệu cá nhân phải kiểm soát truy cập và lưu trữ theo yêu cầu áp dụng. Trong triển khai thật, cần schema đầy đủ, địa chỉ có cấu trúc và kiểm tra dữ liệu phù hợp.

### 7.3. Gắn giả định, giới hạn, ngoài phạm vi với quyết định thiết kế

| Mã | Phát biểu/điều kiện dự kiến | Nếu được xác nhận, cần ghi ở đâu? |
| --- | --- | --- |
| `A-01` | ID đơn hàng duy nhất trong một đối tác | Quy tắc định danh, schema và kiểm thử tạo trùng |
| `A-02` | Chấp nhận xử lý bất đồng bộ | Mô tả 202, vòng đời trạng thái, API tra cứu |
| `A-04` | Client gửi lại khóa idempotency ổn định | Header, scope khóa, xử lý retry và xung đột |
| `C-02` | Hạn mức 60 request/phút/đối tác (ví dụ) | Rate limit, phản hồi 429, vận hành và load test |
| `C-03` | Ngày giờ có offset (đề xuất) | Schema và validation 422 |
| `O-01` | Chưa có chức năng hủy vận đơn | Danh mục operation giai đoạn 1 và quy trình hỗ trợ |
| `O-02` | Chưa có webhook | Luồng polling, giới hạn tần suất và tài liệu client |

**Traceability** là khả năng truy ngược từ một điều khoản tới quyết định thiết kế và kiểm thử. Ví dụ, khi giả định `A-04` bị bác bỏ vì client không giữ được khóa idempotency, nhóm thiết kế phải sửa cả **hợp đồng retry**, **cơ chế chống trùng** và **kịch bản kiểm thử mất kết nối**. Không nên chỉ đổi một dòng trong sổ giả định rồi để OpenAPI, client và test tiếp tục hoạt động theo giả định cũ.

## 8. Chuyển bản ghi thành hợp đồng và tiêu chí nghiệm thu

Một sổ giả định/giới hạn/ngoài phạm vi là **tài liệu quản lý quyết định**. Nó cần liên kết với tài liệu kỹ thuật có thể kiểm thử, thay vì tồn tại đơn độc trong biên bản họp.

| Bản ghi đã thống nhất | Tài liệu/hiện vật nhận tác động | Ví dụ tiêu chí nghiệm thu |
| --- | --- | --- |
| Quy tắc ID duy nhất | Schema request, unique constraint, error catalog | Cùng ID cùng ý định không sinh hai vận đơn; ID trùng khác ý định có phản hồi đã công bố |
| Chấp nhận bất đồng bộ | Operation và schema response, trạng thái job | Request 202 có mã tra cứu; trạng thái cuối phản ánh thành công/thất bại |
| Giới hạn tốc độ | Tài liệu HTTP 429, header, vận hành | Quá hạn mức nhận phản hồi đúng chính sách, client backoff được |
| Phạm vi truy cập theo tenant | Security scheme, authorization, kiểm thử | Token đối tác A không xem được dữ liệu đối tác B |
| Ngoài phạm vi hủy | Danh sách endpoint, tài liệu nghiệp vụ | Không công bố operation hủy; người dùng biết kênh xử lý thay thế |
| Thời gian/đơn vị | Schema, ràng buộc dữ liệu, ví dụ | Thời điểm thiếu offset hoặc khối lượng sai đơn vị bị từ chối theo hợp đồng |

Ví dụ một đoạn tài liệu quyết định có thể dùng ngay trong cuộc họp chốt phạm vi:

~~~yaml
scopeDecision:
  id: "D-007"
  topic: "Tạo vận đơn qua API"
  status: "PROPOSED"
  inScope:
    - "Tiếp nhận yêu cầu tạo vận đơn"
    - "Tra cứu trạng thái xử lý qua requestId"
  assumptions:
    - "A-01: externalOrderId duy nhất theo đối tác"
    - "A-02: hai bên chấp nhận xử lý bất đồng bộ"
  constraints:
    - "C-02: giới hạn tốc độ còn chờ phê duyệt"
  outOfScope:
    - "O-01: hủy vận đơn qua API"
    - "O-02: webhook trạng thái"
  approvalsNeeded:
    - "Chủ sản phẩm phía gọi"
    - "Chủ sản phẩm phía nhận"
    - "Đại diện bảo mật và vận hành cho các điều kiện tương ứng"
~~~

Đây là **mẫu ghi chép giả định**; định dạng trường không phải chuẩn HTTP hay OpenAPI. `status: PROPOSED` giúp người đọc biết đây chưa phải quyết định có hiệu lực. Sau khi phê duyệt, cần lưu lịch sử phiên bản và liên kết đến bản OpenAPI và bài kiểm thử liên quan.

### Phân biệt tiêu chí nghiệm thu với giả định

- **Giả định:** “Hệ thống B lưu trạng thái yêu cầu trong ít nhất 7 ngày.”
- **Yêu cầu sau khi được xác nhận:** “B cung cấp truy vấn trạng thái theo `requestId` trong 7 ngày kể từ lúc tiếp nhận.”
- **Tiêu chí nghiệm thu:** “Với request tạo thành công, truy vấn theo `requestId` còn trả được kết quả trong thời gian cam kết; sau thời hạn lưu có hành vi và mã phản hồi đã công bố.”

Con số **7 ngày chỉ là ví dụ**, không phải SLA thực tế. Bên sở hữu B phải xác nhận thời hạn lưu và cách kiểm thử trước khi nó trở thành yêu cầu.

## 9. Xử lý giả định bị bác bỏ hoặc giới hạn thay đổi

Trong dự án tích hợp, thay đổi là bình thường: hệ thống đối tác chưa hỗ trợ một header, khối lượng tăng ngoài dự kiến hoặc quyền truy cập bị giới hạn hơn. Điều quan trọng là thay đổi phải đi qua quy trình rõ ràng.

1. **Ghi nhận bằng chứng mới.** Ví dụ kiểm thử cho thấy `externalOrderId` trùng giữa hai cửa hàng của cùng đối tác; cập nhật `A-01` là bị bác bỏ và dẫn chứng kiểm thử.
2. **Đánh giá tác động.** Khóa chống trùng có thể cần thêm `storeId`; schema request, lưu trữ, retry và khả năng tương thích đều có thể bị ảnh hưởng.
3. **Đề xuất phương án.** Tạo khóa ghép `partnerId + storeId + externalOrderId`, hoặc dùng ID do hệ thống B phát hành; so sánh độ phức tạp và rủi ro.
4. **Xin quyết định từ chủ thể phù hợp.** Người quyết định nghiệp vụ phê duyệt phạm vi, đội kỹ thuật xác nhận khả thi, bảo mật và vận hành xem xét tác động thuộc trách nhiệm của mình.
5. **Cập nhật tất cả hiện vật liên quan.** Đặc tả, OpenAPI, ví dụ, error catalog, test case, hướng dẫn tích hợp, kế hoạch phát hành và bản ghi quyết định.
6. **Thông báo cho bên tiêu thụ trước khi thay đổi có hiệu lực.** Nếu ảnh hưởng client đang hoạt động, xử lý theo chính sách phiên bản và tương thích đã cam kết.

Không nên đánh dấu “đã xử lý” khi mới nhận biết vấn đề. Một vấn đề chỉ được đóng khi có **quyết định**, **người chịu trách nhiệm** và **bằng chứng triển khai/kiểm chứng** phù hợp.

### Những giả định nào phải chốt trước khi phát hành?

Nên xem giả định là điều kiện chặn phát hành khi nó liên quan đến:

- **Mất dữ liệu hoặc giao dịch trùng:** định danh, retry, timeout, tính idempotent.
- **Bảo mật và quyền truy cập:** tenant, dữ liệu cá nhân, cách cấp quyền, thời hạn credential.
- **Ngữ nghĩa dữ liệu có tác động nghiệp vụ:** tiền, đơn vị đo, múi giờ, trạng thái hoàn tất.
- **Khả năng vận hành bắt buộc:** cách phục hồi sau sự cố, API tra cứu trạng thái, giới hạn mà client phải tuân thủ.

Với giả định ít tác động, nhóm có thể chấp nhận rủi ro có thời hạn nếu người có thẩm quyền đồng ý, ghi rõ điều kiện và kế hoạch xử lý. Không được biến quyết định chấp nhận rủi ro thành “sự thật đã xác nhận”.

## 10. Các lỗi thường gặp khi ghi phạm vi

| Cách ghi chưa tốt | Vì sao nguy hiểm | Cách viết tốt hơn |
| --- | --- | --- |
| “Dữ liệu luôn hợp lệ.” | Không chỉ rõ loại dữ liệu, nguồn, điều kiện | Ghi schema và quy tắc validation; nêu người xác nhận |
| “API sẽ phản hồi nhanh.” | Không có đơn vị hay mức tải | Định nghĩa độ trễ mục tiêu dưới điều kiện đo được, nếu thực sự cam kết |
| “Hỗ trợ retry.” | Không rõ retry loại lỗi nào và có thể tạo trùng không | Nêu timeout, status, idempotency, backoff, giới hạn |
| “Không xử lý các lỗi đặc biệt.” | Mơ hồ, đùn đẩy trách nhiệm an toàn | Liệt kê lỗi hoặc hành vi nào không hỗ trợ và phương án thay thế |
| “Webhook ở giai đoạn sau.” | Không có quyết định về cách lấy trạng thái hiện tại | Ghi rõ polling trong phạm vi và webhook ngoài phạm vi đợt 1 |
| “Mọi bên đã đồng ý.” | Không truy được ai phê duyệt nội dung nào | Ghi người phê duyệt, phiên bản tài liệu, ngày và quyết định |
| “Ngoài phạm vi: bảo mật.” | Không thể loại bỏ kiểm soát bảo mật cốt lõi | Tách chức năng quản trị bổ sung khỏi kiểm soát API bắt buộc |
| “Đã chốt giới hạn 60 req/phút” khi chưa xác minh | Biến đề xuất thành cam kết giả | Đánh dấu đề xuất và giao chủ xác nhận trước release |

### Ba câu hỏi để tự đánh giá

**Câu hỏi 1:** Đội tích hợp tin rằng mọi timeout đều có thể gửi lại `POST` mà không tạo dữ liệu trùng, nhưng chưa kiểm tra hệ thống đích. Đây là loại thông tin nào?

**Trả lời:** Là **giả định chưa xác nhận** có rủi ro cao. Cần xác minh idempotency hoặc có cơ chế tra cứu kết quả trước khi thiết kế retry và chốt hợp đồng.

**Câu hỏi 2:** API chỉ cho phép 60 request/phút/tenant và trả 429 khi vượt mức. Điều này là giới hạn hay ngoài phạm vi?

**Trả lời:** Là **giới hạn** vì chức năng vẫn được hỗ trợ trong điều kiện xác định. Cần tài liệu hóa scope tính, cách đo, hành vi 429 và phương án giảm tải; con số chỉ có giá trị khi được xác nhận.

**Câu hỏi 3:** Giai đoạn 1 không cung cấp webhook và client phải tự truy vấn trạng thái. Chỉ cần ghi “webhook ngoài phạm vi” đã đủ chưa?

**Trả lời:** Chưa. Cần mô tả **luồng thay thế trong phạm vi**: endpoint tra cứu, trạng thái, điều kiện kết thúc polling, hạn mức và cách xử lý khi thất bại.

## 11. Checklist chốt phạm vi hợp đồng API

Trước khi đội phát triển hiện thực hoặc công bố API, hãy kiểm tra:

- [ ] Mục tiêu tích hợp được mô tả bằng **kết quả nghiệp vụ có thể kiểm chứng**.
- [ ] Các hệ thống, bên gọi, bên nhận và chủ sở hữu dữ liệu được xác định.
- [ ] Mỗi giả định quan trọng có ID, phạm vi, bằng chứng, người xác nhận, trạng thái và hạn xử lý.
- [ ] Các điều chưa biết được phân biệt với quyết định đã chốt và tính năng chưa hỗ trợ.
- [ ] Giới hạn có **đơn vị**, **phạm vi áp dụng**, **cách đo** và **hành vi khi vượt giới hạn**.
- [ ] Ngoài phạm vi nêu cụ thể chức năng/trách nhiệm bị loại trừ và luồng thay thế phù hợp.
- [ ] Những giả định liên quan tới bảo mật, dữ liệu, retry, idempotency và trạng thái giao dịch đã được chốt trước khi phát hành.
- [ ] Mỗi quyết định ảnh hưởng request–response được chuyển thành schema, status, header và error contract rõ ràng.
- [ ] Từng giới hạn quan trọng có tiêu chí nghiệm thu hoặc bài kiểm thử hợp đồng tương ứng.
- [ ] Thay đổi có người phê duyệt, lịch sử quyết định và thông báo cho các bên tiêu thụ.

## 12. Kết luận

**Giả định** là điều cần xác nhận; **giới hạn** là điều kiện mà giải pháp phải tuân thủ; **ngoài phạm vi** là ranh giới chức năng hoặc trách nhiệm được cam kết. Ghi nhận đầy đủ cả ba giúp đội tích hợp lựa chọn đúng mô hình request–response, schema, mã HTTP, chính sách lỗi, bảo mật, độ tin cậy, hiệu năng và phiên bản API. Một bản ghi tốt luôn có **người sở hữu, bằng chứng và tác động kỹ thuật**, rồi được nối tới tài liệu hợp đồng và kiểm thử. Khi đó, hai hệ thống có thể phối hợp dựa trên những cam kết đã được kiểm chứng thay vì dựa vào điều mỗi bên tự tưởng là hiển nhiên.

**Tài liệu tham khảo định hướng:** RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details for HTTP APIs), OpenAPI Specification 3.1. Các mẫu sổ giả định, giới hạn, ngoài phạm vi và số liệu trong bài là ví dụ phục vụ học tập, không phải quy định bắt buộc của các tiêu chuẩn này.
