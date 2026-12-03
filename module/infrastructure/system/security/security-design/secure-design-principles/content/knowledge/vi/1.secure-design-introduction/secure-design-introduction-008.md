# Quan hệ với attack surface và threat modeling

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **attack surface** (bề mặt tấn công) và **threat modeling** (mô hình hóa mối đe dọa) khác nhau ở đâu và bổ trợ nhau như thế nào.
- Xác định các điểm vào, luồng dữ liệu, tài sản, quyền hạn và ranh giới tin cậy của một thiết kế hệ thống.
- Dùng các câu hỏi threat modeling để chuyển danh sách bề mặt tấn công thành kịch bản tấn công cụ thể.
- Đề xuất quyết định thiết kế theo nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu** và **xử lý lỗi theo hướng an toàn**.
- Viết tiêu chí kiểm thử để xác nhận rằng biện pháp giảm thiểu rủi ro thật sự hoạt động.

## 1. Hai khái niệm giải quyết hai câu hỏi liên quan

Trong secure design, việc bảo vệ hệ thống phải bắt đầu **trước khi viết và triển khai phần lớn mã nguồn**. Kiến trúc quyết định những gì có thể truy cập, ai được làm gì, dữ liệu đi qua đâu và một thành phần bị xâm nhập có thể gây hậu quả đến mức nào.

**Attack surface** là tập hợp các điểm và con đường mà một tác nhân có thể tương tác với hệ thống hoặc tác động đến trạng thái, dữ liệu, quyền hạn của hệ thống. Chúng bao gồm giao diện công khai lẫn nội bộ, API, tệp tải lên, webhook, hàng đợi, cấu hình, danh tính dịch vụ, quyền truy cập và thành phần phụ thuộc. Một điểm **không trực tiếp mở ra Internet** vẫn có thể là bề mặt tấn công khi tác nhân đã xâm nhập mạng nội bộ hoặc điều khiển được một hệ thống tích hợp.

**Threat modeling** là hoạt động có cấu trúc nhằm trả lời: hệ thống cần bảo vệ điều gì, vận hành như thế nào, ai có thể gây hại, điều gì có thể diễn ra sai, hậu quả ra sao và cần kiểm soát bằng thiết kế gì. Kết quả không chỉ là sơ đồ hoặc danh sách lỗ hổng: nó là các **kịch bản đe dọa, quyết định kiểm soát và việc xác minh tương ứng**.

| Góc nhìn | Attack surface | Threat modeling |
| --- | --- | --- |
| Câu hỏi chính | *Ở đâu và qua con đường nào có thể bị tác động?* | *Ai có thể lợi dụng con đường đó, bằng cách nào và gây ra tác hại gì?* |
| Đầu vào điển hình | Giao diện, tài sản, điểm vào, danh tính, cấu hình, phụ thuộc, luồng dữ liệu | Bề mặt tấn công, kiến trúc, ranh giới tin cậy, tác nhân, giả định và mục tiêu bảo vệ |
| Đầu ra điển hình | Danh mục bề mặt tấn công và mức phơi lộ | Kịch bản đe dọa, đánh giá ưu tiên, biện pháp xử lý, rủi ro còn lại và yêu cầu kiểm thử |
| Câu hỏi khi thay đổi thiết kế | *Có thêm hoặc loại bỏ đường tương tác nào?* | *Đường tương tác thay đổi có tạo kịch bản gây hại nào mới không?* |

Hai hoạt động tạo thành **vòng phản hồi**: khảo sát bề mặt tấn công cung cấp đầu vào cho threat modeling; phân tích đe dọa lại chỉ ra các điểm vào, đường đi hoặc quyền hạn bị bỏ sót; quyết định bảo vệ có thể giảm hoặc phân tách bề mặt tấn công; hệ thống thay đổi thì cả hai cần được cập nhật.

> **Phân biệt quan trọng:** Attack surface không đồng nghĩa với lỗ hổng đã tồn tại. Một endpoint được phân quyền đúng vẫn thuộc bề mặt tấn công; một lỗ hổng là điểm yếu cụ thể có thể khiến một đe dọa trở thành hiện thực. Số lượng endpoint thấp cũng không tự chứng minh hệ thống an toàn: một endpoint có quyền quản trị toàn bộ dữ liệu có thể nguy hiểm hơn nhiều endpoint chỉ đọc dữ liệu công khai.

## 2. Nhìn bề mặt tấn công theo luồng, quyền và ranh giới

Để khảo sát bề mặt tấn công đầy đủ, đừng chỉ đếm cổng mạng hoặc đường dẫn HTTP. Hãy lần theo **dữ liệu, hành vi và quyền hạn** từ bên ngoài vào đến các thành phần nội bộ.

| Nhóm bề mặt | Ví dụ cần xem xét | Câu hỏi thiết kế |
| --- | --- | --- |
| Điểm vào trực tiếp | Trang đăng nhập, API REST/GraphQL, cổng quản trị, RPC, giao thức mạng | Ai gọi được, có cần xác thực và có giới hạn thao tác không? |
| Đầu vào và nội dung không tin cậy | JSON, tham số URL, tệp tải lên, dữ liệu nhập từ đối tác, webhook | Dữ liệu được kiểm tra, giới hạn kích thước, phân quyền và xử lý ở đâu? |
| Luồng nội bộ và bất đồng bộ | Message queue, job nền, event bus, cache, giao tiếp giữa dịch vụ | Ai phát thông điệp, ai tiêu thụ, dữ liệu có được xác minh lại không? |
| Lưu trữ và dữ liệu | CSDL, object storage, backup, log, bản sao dữ liệu | Danh tính nào đọc/ghi được và có đường truy cập ngoài ý muốn không? |
| Quản trị và vận hành | CI/CD, cổng metrics, debug endpoint, secret, tài khoản máy | Có tách quyền, giới hạn mạng và ghi nhận thay đổi không? |
| Phụ thuộc và kết nối ra ngoài | SDK, thư viện, dịch vụ bên thứ ba, HTTP egress, DNS | Nếu bên ngoài lỗi hoặc bị điều khiển, hệ thống chịu ảnh hưởng thế nào? |

Các khái niệm dùng khi vẽ kiến trúc:

- **Tài sản (asset):** thứ phải bảo vệ, chẳng hạn tài liệu cá nhân, khóa truy cập, tính toàn vẹn số dư, khả năng phục vụ.
- **Tác nhân (actor):** người dùng, quản trị viên, dịch vụ hợp lệ hoặc đối tượng có thể gây hại. Không mặc định tác nhân đã xác thực là đáng tin ở mọi thao tác.
- **Điểm vào (entry point):** nơi nhận một yêu cầu hoặc đầu vào, chẳng hạn `POST /documents`, thông điệp từ queue hoặc file parser.
- **Luồng dữ liệu (data flow):** dữ liệu di chuyển giữa các thành phần, bao gồm cả yêu cầu, phản hồi, tệp, thông điệp và kết quả xử lý.
- **Ranh giới tin cậy (trust boundary):** nơi dữ liệu hoặc quyền đi từ miền có giả định tin cậy này sang miền khác, ví dụ trình duyệt → API, API → kho lưu trữ, dịch vụ → nhà cung cấp ngoài. Vượt ranh giới cần xác thực, kiểm tra và ủy quyền phù hợp.
- **Quyền hạn (privilege):** khả năng thực hiện hành động; phải đánh giá ở cả người dùng và danh tính dịch vụ, không chỉ tại giao diện.

### Bề mặt tấn công thay đổi theo thiết kế

Hãy xét tính năng xem tài liệu. Phương án A cho trình duyệt tải trực tiếp từ object storage qua một URL công khai; phương án B dùng kho riêng tư và API kiểm tra quyền truy cập từng tài liệu; phương án C cho API phát URL ký có thời hạn, ràng buộc chính xác đối tượng và thao tác. Cả ba đều có bề mặt tấn công, nhưng **đường truy cập, nơi đặt kiểm soát và rủi ro khi lộ liên kết** khác nhau. URL ký cũng là một dạng quyền truy cập tạm thời: ai giữ được URL thường có thể sử dụng nó trong phạm vi hiệu lực, nên thời hạn, phạm vi, khả năng lộ qua log và chính sách lưu trữ đều quan trọng.

Thiết kế giảm bề mặt tấn công thường bao gồm: tắt cổng hoặc chức năng không cần thiết, không public kho dữ liệu, cô lập cổng quản trị, tách danh tính dịch vụ, thu hẹp quyền trên đối tượng, giới hạn egress và giảm việc xử lý trực tiếp đầu vào nguy hiểm. **Đóng một điểm vào** có thể giảm phơi lộ; **thêm phân quyền** giảm khả năng khai thác qua điểm vào vẫn phải tồn tại. Đây là hai loại quyết định bổ trợ nhưng không thể thay thế cho nhau.

## 3. Quy trình từ attack surface đến threat modeling

Có thể sử dụng một vòng phân tích ngắn, lặp lại khi thêm tính năng, thay đổi luồng dữ liệu hoặc mở rộng quyền:

1. **Xác định mục tiêu và tài sản.** Nêu rõ dữ liệu/hành vi cần bảo vệ, yêu cầu bí mật, toàn vẹn, sẵn sàng và các giả định về môi trường.
2. **Vẽ kiến trúc và luồng dữ liệu.** Chỉ ra tác nhân, tiến trình, kho dữ liệu, hệ thống ngoài và ranh giới tin cậy. Đánh dấu cả luồng nền, đường lỗi và giao diện vận hành.
3. **Liệt kê bề mặt tấn công.** Với từng luồng, xác định đầu vào, ai điều khiển đầu vào, danh tính nhận yêu cầu, quyền mà tiến trình đang giữ và các điểm phát sinh tác động phụ.
4. **Đặt kịch bản đe dọa.** Hỏi điều gì xảy ra nếu người gọi giả mạo danh tính, sửa đối tượng truy cập, gửi đầu vào độc hại, làm cạn tài nguyên, khiến thành phần phụ trợ lỗi hoặc chiếm một danh tính dịch vụ.
5. **Đánh giá và ưu tiên.** Xem xét khả năng xảy ra dựa trên mức phơi lộ, độ khó khai thác và các kiểm soát hiện tại; kết hợp với tác động lên tài sản và phạm vi ảnh hưởng. Ghi rõ giả định thay vì gán điểm số thiếu căn cứ.
6. **Ra quyết định thiết kế và tạo bằng chứng.** Chọn cách loại bỏ, giảm, cô lập hoặc kiểm soát đường tấn công; gán người chịu trách nhiệm và viết điều kiện kiểm thử. Ghi nhận rủi ro còn lại nếu chưa thể xử lý.
7. **Cập nhật khi hệ thống thay đổi.** API mới, scope quyền mới, tích hợp bên thứ ba hoặc thay đổi hạ tầng đều có thể làm lệch mô hình ban đầu.

Một kỹ thuật gợi ý kịch bản là **STRIDE**. Đây là bộ câu hỏi hỗ trợ, không phải danh sách đủ để bao phủ mọi loại rủi ro:

| STRIDE | Ý nghĩa | Câu hỏi cần đặt |
| --- | --- | --- |
| **S — Spoofing** | Giả mạo danh tính | Kẻ tấn công có thể dùng token, thông điệp hoặc danh tính dịch vụ giả để được tin cậy không? |
| **T — Tampering** | Sửa dữ liệu trái phép | Có thể thay nội dung file, tham số chủ sở hữu, trạng thái job hoặc kết quả quét không? |
| **R — Repudiation** | Chối bỏ hành động | Có thiếu dấu vết đáng tin cậy để điều tra một lần đọc, xóa hoặc cấp quyền không? |
| **I — Information disclosure** | Rò rỉ thông tin | Có thể đọc dữ liệu của người khác, lộ secret qua log hoặc qua URL truy cập không? |
| **D — Denial of service** | Làm gián đoạn dịch vụ | Có thể gây cạn CPU, bộ nhớ, lưu trữ, queue, quota hoặc công suất dịch vụ phụ trợ không? |
| **E — Elevation of privilege** | Leo thang đặc quyền | Thành phần ít quyền có thể thực hiện thao tác của vai trò hoặc dịch vụ nhiều quyền hơn không? |

STRIDE nên được áp dụng lên **từng thành phần, luồng và ranh giới quan trọng**, đồng thời bổ sung abuse case theo nghiệp vụ. Ví dụ, API chuyển tiền cần xem xét giới hạn giao dịch và gian lận nghiệp vụ, kể cả khi kiểm tra STRIDE chưa diễn tả hết nguy cơ đó.

## 4. Ví dụ xuyên suốt: thiết kế dịch vụ lưu trữ tài liệu

Giả sử một ứng dụng cho người dùng tải lên và xem tài liệu của mình. API ghi metadata vào CSDL, tệp vào object storage riêng tư, rồi đưa job vào hàng đợi để worker quét nội dung trước khi cho phép tải về.

```mermaid
flowchart LR
    U["Người dùng / trình duyệt"] -->|"HTTPS: tải lên, xem tài liệu"| A["API tài liệu"]
    A -->|"SQL: metadata, chủ sở hữu, trạng thái"| D[("CSDL metadata")]
    A -->|"SDK: ghi/đọc đối tượng"| O[("Object storage riêng tư")]
    A -->|"Job: mã đối tượng cần quét"| Q["Hàng đợi"]
    Q -->|"Job"| W["Worker quét"]
    W -->|"Đọc đối tượng"| O
    W -->|"Kết quả quét"| D
    A -->|"Nội dung được phép xem"| U
```

**Tài sản:** nội dung tài liệu, quan hệ tài liệu–chủ sở hữu, trạng thái đã quét, token truy cập, tính sẵn sàng của API và worker.

**Các ranh giới đáng chú ý:** (1) trình duyệt không tin cậy → API; (2) API → CSDL và kho lưu trữ với danh tính dịch vụ; (3) API → queue → worker, nơi dữ liệu không tin cậy được xử lý bằng công cụ có thể có lỗ hổng; (4) worker → kho dữ liệu và CSDL. Mạng nội bộ không tự làm mất nhu cầu xác thực, phân quyền và kiểm tra dữ liệu.

**Danh mục bề mặt tấn công ban đầu:** endpoint tải lên, endpoint tải/xóa tài liệu theo `documentId`, phần xử lý loại tệp và metadata, token phiên đăng nhập, queue message, thư viện phân tích tệp, danh tính service account, chính sách bucket, cổng quản trị và log chứa định danh/URL truy cập.

### Từ điểm vào đến kịch bản có thể hành động

| Bề mặt / ranh giới | Kịch bản đe dọa | Quyết định thiết kế | Cách xác minh |
| --- | --- | --- | --- |
| `GET /documents/{id}`; trình duyệt → API | Người dùng A đoán `id` của người dùng B và đọc được tài liệu B (lỗi phân quyền mức đối tượng) | Mỗi lần đọc kiểm tra quyền trên **đối tượng cụ thể** theo danh tính đã xác thực; mặc định từ chối | Test A đọc ID thuộc B phải bị từ chối; cùng phép kiểm tra áp dụng cho tải, xem trước và xóa |
| `POST /documents`; đầu vào tải lên | Tệp rất lớn, định dạng bất thường hoặc file độc hại làm cạn tài nguyên hay ảnh hưởng bộ phân tích | Giới hạn kích thước/loại, quota, timeout; xử lý cách ly; tài liệu ở trạng thái chờ cho tới khi kiểm tra đạt | Thử file vượt giới hạn, nội dung sai định dạng, quét thất bại và nhiều yêu cầu đồng thời |
| Queue → worker | Thông điệp giả hoặc bị sửa khiến worker quét/đọc object ngoài phạm vi | Chỉ publisher được phép ghi queue; kiểm tra cấu trúc, liên hệ job–object và scope danh tính worker | Message chứa object không thuộc phạm vi hoặc trạng thái không hợp lệ bị loại |
| API/worker → object storage | Lộ danh tính dịch vụ làm truy cập toàn bucket hoặc xóa tệp của mọi người | Kho riêng tư, service identity tối thiểu quyền, chia tách quyền đọc/ghi/xóa và phạm vi đối tượng | Dùng danh tính worker thử thao tác ngoài phạm vi phải thất bại |
| Metadata/trạng thái quét | Tệp chưa quét hoặc quét lỗi vẫn được phát cho người dùng | Trạng thái rõ ràng: `pending` → `clean` hoặc `blocked`; chỉ `clean` mới được tải; lỗi giữ trạng thái không phục vụ | Mô phỏng worker timeout, thiếu kết quả và kết quả lỗi; API không phát nội dung |
| Log, metrics và đường quản trị | Log ghi token/URL ký; cổng debug lộ thông tin nội bộ | Loại dữ liệu nhạy cảm khỏi log; giới hạn quyền truy cập log; không công khai giao diện quản trị | Rà soát log mẫu, thử truy cập từ vùng mạng không được phép |

Lấy dòng đầu tiên làm ví dụ phân tích đầy đủ:

1. **Tài sản:** nội dung tài liệu riêng tư của người B.
2. **Điểm vào:** API đọc tài liệu có tham số `documentId` do client kiểm soát.
3. **Ranh giới:** người dùng A được xác thực nhưng không có quyền đọc tài liệu của B. Việc xác thực phiên **không** chứng minh quyền với mọi đối tượng.
4. **Kịch bản:** A dùng ID thu thập từ đường dẫn, log hoặc đoán tuần tự để yêu cầu tài liệu của B. Nếu API chỉ kiểm tra đăng nhập, dữ liệu có thể bị lộ.
5. **Kiểm soát:** tra cứu quyền theo cặp *(principal, documentId)* trên máy chủ, áp dụng thống nhất cho mọi cách đọc và mọi API liên quan, không chấp nhận `ownerId` do client tự khai làm căn cứ cấp quyền.
6. **Bằng chứng:** kiểm thử âm với hai người dùng, nhiều endpoint và đường tải qua URL ký; kết quả phải từ chối truy cập trái phép, không trả dữ liệu, không tiết lộ thông tin nhạy cảm trong lỗi.

Nếu ứng dụng chuyển sang phát **URL ký** cho trình duyệt tải trực tiếp, đường tải tệp sẽ không đi qua API tại thời điểm tải. Threat model phải cập nhật: kiểm tra quyền trước khi cấp URL, giới hạn đúng object/thao tác/thời hạn, bảo vệ URL khỏi log hoặc chia sẻ không chủ đích, và xét khả năng thu hồi quyền trong thời gian URL còn hiệu lực. Đây là ví dụ một thay đổi kiến trúc vừa **thay đổi attack surface** vừa **thay đổi nơi đặt kiểm soát**.

## 5. Chuyển kết quả threat modeling thành nguyên tắc secure design

**Đặc quyền tối thiểu (least privilege).** Quyền của người dùng, API, worker, pipeline triển khai và công cụ vận hành nên đủ cho thao tác cần thiết. Ví dụ, worker chỉ cần đọc các object chờ quét và ghi kết quả phù hợp; không mặc nhiên cần quyền xóa bucket hoặc quản lý tài khoản người dùng. Khi một danh tính bị chiếm, phạm vi ảnh hưởng nhờ vậy giảm đi.

**Mặc định an toàn (secure by default / default deny).** Một tài liệu mới được tải lên là riêng tư và chưa được phép phát tán. Một tài khoản hoặc service mới không tự có quyền truy cập dữ liệu của tất cả người dùng. Chỉ các hành động và mối quan hệ được cho phép rõ ràng mới được thông qua; kiểm soát phải áp dụng trên server.

**Phòng vệ chiều sâu (defense in depth).** Không đặt toàn bộ bảo vệ lên một lớp duy nhất. Có thể kết hợp giới hạn kích thước tại gateway, xác thực và phân quyền tại API, chính sách tại storage, cô lập worker, giám sát và audit. Mỗi lớp giải quyết một kiểu thất bại; không nên xem lớp bổ sung là lý do để bỏ kiểm tra quyền ở lớp ứng dụng.

**Xử lý lỗi theo hướng an toàn (fail secure).** Khi hệ thống phân quyền, dịch vụ quét hoặc cơ chế xác minh thất bại, không tự chuyển sang trạng thái cho phép truy cập. Ví dụ, nếu worker quét hết thời gian hoặc kết quả không xác minh được, tài liệu vẫn bị chặn và hệ thống thông báo lỗi phù hợp, thay vì phát tệp như đã an toàn. Cần cân bằng với khả năng phục vụ bằng retry có kiểm soát, hàng đợi xử lý lỗi và đường khôi phục được giám sát.

**Giảm bề mặt tấn công.** Loại endpoint thừa, tắt debug trên production, phân đoạn mạng, bảo vệ giao diện quản trị và hạn chế kết nối ra ngoài. Với worker đọc tệp không tin cậy, xem xét cô lập tiến trình, giới hạn tài nguyên, hệ thống tệp và khả năng truy cập mạng. Giảm bề mặt tấn công hiệu quả thường đến từ **thay đổi cấu trúc quyền và luồng** trong kiến trúc, không chỉ thêm bộ lọc chuỗi đầu vào.

Các quyết định trên gắn với cùng một chuỗi truy vết:

```text
Tài sản cần bảo vệ
  -> Điểm vào / luồng / ranh giới tin cậy
  -> Kịch bản đe dọa và tác động
  -> Quyết định kiến trúc và kiểm soát
  -> Kiểm thử, giám sát và rủi ro còn lại
```

## 6. Đánh giá ưu tiên và lưu vết quyết định

Không phải mọi bề mặt đều có mức ưu tiên như nhau. Một cuộc rà soát thiết kế hữu ích cần xét **mức phơi lộ** (Internet, đối tác, nội bộ), **khả năng tác nhân điều khiển đầu vào**, **đặc quyền của thành phần xử lý**, **độ nhạy tài sản**, **phạm vi ảnh hưởng** và **biện pháp sẵn có**. Nội bộ hoặc đã xác thực chỉ làm thay đổi giả định tấn công, không triệt tiêu rủi ro.

Ví dụ đánh giá định tính trong hệ thống tài liệu:

| Kịch bản | Tác động có thể xảy ra | Căn cứ ưu tiên | Hướng xử lý |
| --- | --- | --- | --- |
| Đọc tài liệu người khác qua ID | Lộ dữ liệu cá nhân hàng loạt | Đầu vào người dùng điều khiển, API thường xuyên được gọi, tài sản nhạy cảm | Ưu tiên kiểm tra quyền cấp đối tượng trước khi phát hành |
| Worker có quyền xóa toàn kho | Mất dữ liệu trên diện rộng nếu worker bị chiếm | Quyền cao so với nhu cầu xử lý và phạm vi ảnh hưởng lớn | Thu hẹp quyền worker, cô lập và kiểm thử chính sách |
| Giao diện metrics nội bộ lộ thống kê không nhạy cảm | Rò rỉ thông tin hoạt động ở mức hạn chế tùy nội dung | Phơi lộ thấp hơn nhưng cần xác minh có secret hoặc đường quản trị không | Kiểm kê dữ liệu, hạn chế mạng và quyền, xem lại mức ưu tiên |

Một quyết định threat modeling tối thiểu nên ghi rõ: **kịch bản**, **tài sản**, **giả định**, **mức ưu tiên kèm lý do**, **biện pháp và chủ sở hữu**, **tiêu chí kiểm tra**, **rủi ro còn lại**. Với rủi ro chưa xử lý, cần người có thẩm quyền chấp nhận và thời điểm xem xét lại. Tránh coi bảng STRIDE đã điền đủ là bằng chứng hệ thống đã an toàn.

### Điều kiện hoàn thành có thể kiểm chứng

Thay vì chỉ viết “API an toàn”, hãy đưa ra tiêu chí có thể thực hiện:

- Tài khoản A không xem, tải, sửa hoặc xóa tài liệu của B qua bất kỳ endpoint nào; backend kiểm tra quyền đối tượng ở mỗi yêu cầu liên quan.
- Tài liệu có trạng thái `pending`, `blocked` hoặc kết quả quét không xác định không được tải, kể cả khi worker lỗi, chậm hoặc job bị gửi lại.
- Danh tính worker không thể liệt kê, xóa hoặc đọc object nằm ngoài phạm vi được cấp.
- Endpoint tải lên từ chối tệp vượt giới hạn, giới hạn tài nguyên và ghi nhận lỗi mà không đưa dữ liệu nhạy cảm vào log.
- Thêm endpoint, loại tệp mới, tích hợp mới hoặc thay đổi quyền dịch vụ phải kích hoạt cập nhật sơ đồ luồng và các kịch bản liên quan.

Tùy hệ thống, kiểm chứng có thể gồm kiểm thử chức năng âm, integration test với chính sách IAM thực tế, rà soát cấu hình, kiểm thử giới hạn tải, kiểm tra log và diễn tập lỗi. Chỉ chạy quét lỗ hổng tự động không thể xác minh đầy đủ các yêu cầu phân quyền theo nghiệp vụ.

## 7. Những nhầm lẫn dễ gặp

| Nhầm lẫn | Cách nhìn đúng |
| --- | --- |
| “Đã có WAF thì không cần threat modeling.” | WAF có thể giảm một số kiểu lưu lượng độc hại nhưng không hiểu đủ quyền truy cập từng tài liệu hoặc lỗi quy trình nghiệp vụ. |
| “API nội bộ không nằm trong attack surface.” | API nội bộ vẫn nhận dữ liệu và có thể bị gọi qua dịch vụ bị chiếm, kết nối nhầm hoặc quyền cấu hình sai. |
| “Xác thực thành công nghĩa là được truy cập mọi đối tượng.” | Xác thực định danh; phân quyền quyết định danh tính ấy được làm gì với đối tượng cụ thể. |
| “Không có CVE là không có đe dọa.” | Lạm dụng quyền hợp lệ, sai logic nghiệp vụ, cấu hình public hoặc lỗi ranh giới tin cậy có thể tạo rủi ro dù không gắn CVE. |
| “Mô hình đe dọa chỉ lập một lần ở đầu dự án.” | Thay đổi API, dữ liệu, vai trò, SDK và hạ tầng làm thay đổi điểm vào, giả định và kịch bản. |
| “Càng ít endpoint càng an toàn.” | Cần xem đặc quyền, loại dữ liệu, khả năng truy cập và độ mạnh của kiểm soát; số lượng đơn thuần không đủ để kết luận. |

## 8. Bài thực hành ngắn

**Tình huống:** Đội phát triển muốn thêm tính năng “chia sẻ tài liệu bằng liên kết” vào dịch vụ ở trên. Người nhận có thể mở liên kết mà không đăng nhập.

Hãy thực hiện bốn việc:

1. Liệt kê những bề mặt tấn công mới hoặc bị thay đổi.
2. Chọn ít nhất ba kịch bản gây hại và xác định tài sản bị ảnh hưởng.
3. Đề xuất kiểm soát ở cấp kiến trúc, ưu tiên các biện pháp mặc định an toàn và giới hạn quyền.
4. Viết tối thiểu hai kiểm thử âm để xác nhận ranh giới quyền truy cập.

**Gợi ý lời giải:** Bề mặt mới gồm endpoint tạo/thu hồi liên kết, mã liên kết, endpoint truy cập ẩn danh, log/referrer có thể chứa liên kết và cơ chế kiểm tra hết hạn. Kịch bản gồm đoán hoặc làm lộ mã, truy cập sau khi chủ sở hữu thu hồi, tạo liên kết cho tài liệu của người khác, và phát tệp chưa quét. Thiết kế có thể yêu cầu chủ sở hữu được phân quyền mới tạo được liên kết, mã ngẫu nhiên khó đoán, thời hạn và phạm vi rõ ràng, thu hồi phía máy chủ, chỉ phục vụ tài liệu đạt trạng thái cho phép, giới hạn truy cập và tránh ghi mã vào log. Kiểm thử âm: người B không tạo được liên kết cho tài liệu A; liên kết bị thu hồi hoặc hết hạn không còn đọc được, kể cả khi được gọi trực tiếp. Nếu dùng URL ký độc lập với trạng thái thu hồi, cần xác định và ghi nhận giới hạn thu hồi trước khi chọn thiết kế.

## 9. Checklist khi review thiết kế

- **Tài sản:** Đã nêu dữ liệu, chức năng và yêu cầu bảo vệ quan trọng chưa?
- **Sơ đồ:** Đã thể hiện tác nhân, luồng, kho dữ liệu, job nền, thành phần ngoài và ranh giới tin cậy chưa?
- **Bề mặt tấn công:** Đã xem cả điểm vào, quyền danh tính dịch vụ, quản trị, phụ thuộc và kết nối ra ngoài chưa?
- **Kịch bản:** Với từng đường quan trọng, đã hỏi ai có thể lợi dụng, kiểm soát đầu vào gì, tạo tác động gì chưa?
- **Thiết kế:** Đã loại bỏ đường không cần thiết, giới hạn quyền, mặc định từ chối, thêm lớp bảo vệ và xác định cách xử lý lỗi an toàn chưa?
- **Kiểm chứng:** Mỗi rủi ro ưu tiên đã có kiểm thử hoặc bằng chứng cấu hình tương ứng chưa?
- **Vận hành:** Đã ghi nhận chủ sở hữu, rủi ro còn lại và điều kiện cập nhật mô hình khi thay đổi hệ thống chưa?

**Điểm cần ghi nhớ:** Attack surface giúp tìm **nơi có thể bị tác động**; threat modeling giúp hiểu **kịch bản tác động, hậu quả và lựa chọn kiểm soát**. Kết hợp chúng từ giai đoạn thiết kế giúp quyết định kiến trúc có căn cứ, giảm đặc quyền và phơi lộ không cần thiết, đồng thời chuyển các giả định an toàn thành điều kiện có thể kiểm tra trước khi triển khai.
