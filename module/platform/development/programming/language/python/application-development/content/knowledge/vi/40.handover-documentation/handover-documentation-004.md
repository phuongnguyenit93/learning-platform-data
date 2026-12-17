# Ghi lại quyết định kiến trúc và hợp đồng giữa các thành phần

> **Trọng tâm bài học:** Ghi lại lý do của quyết định kiến trúc và các nghĩa vụ quan sát được giữa CLI, API, lớp nghiệp vụ, dữ liệu và worker. **Nguyên tắc cốt lõi:** Mỗi cam kết phải có phạm vi, hành vi khi lỗi, phiên bản áp dụng và cách kiểm chứng; trạng thái quyết định được chấp nhận không thay thế bằng chứng triển khai.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt quyết định kiến trúc, sơ đồ hiện trạng, hợp đồng giao tiếp và hướng dẫn vận hành.
- Viết một ADR có bối cảnh, lựa chọn, lý do, hệ quả và điều kiện xem xét lại.
- Ghi hợp đồng HTTP, sự kiện và lời gọi nội bộ Python, bao gồm cả hành vi khi lỗi.
- Đánh giá thay đổi có phá vỡ tương thích hay không từ góc nhìn bên sử dụng.
- Nối quyết định với hợp đồng, dữ liệu mẫu, tiêu chí kiểm chứng và phiên bản bàn giao.

## 1. Bối cảnh và kiến thức chuẩn bị

Một nhóm nhận bàn giao ứng dụng Python cần trả lời được hai câu hỏi khác nhau: **vì sao hệ thống được xây như hiện tại** và **mỗi thành phần được phép trông đợi điều gì ở thành phần khác**. Mã nguồn cho thấy nhiều chi tiết triển khai nhưng thường không giữ lại phương án đã bị loại, giả định ban đầu hoặc cách xử lý tình huống gián đoạn. ADR và hợp đồng thành phần lấp khoảng trống đó.

Bài học thuộc phạm vi xây dựng và phát hành ứng dụng Python: công cụ dòng lệnh, API, cơ sở dữ liệu, tác vụ nền, kiểm thử và gói phát hành. Mục tiêu là tạo tài liệu đủ rõ để nhóm tiếp nhận thay đổi một phần mà không vô tình phá hỏng phần còn lại.

Nên biết trước: giao dịch cơ sở dữ liệu, HTTP request/response, JSON, type hint Python và sự khác biệt giữa xử lý đồng bộ với tác vụ nền. Không cần triển khai hệ thống phân tán để học cách ghi hợp đồng.

**Phạm vi thực hành:** toàn bộ hệ thống, số liệu, tên nhóm, phiên bản và bản ghi bên dưới là giả định phục vụ học tập. Chỉ đọc, soạn và đối chiếu các hiện vật văn bản ngoại tuyến. Không có địa chỉ đích, thông tin đăng nhập thật, lệnh triển khai hoặc yêu cầu chạy mã.

## 2. Bốn tài liệu phục vụ bốn nhu cầu

| Hiện vật | Câu hỏi chính | Nội dung điển hình | Không thay thế được |
| --- | --- | --- | --- |
| Sơ đồ thành phần | Có những phần nào, phụ thuộc theo chiều nào? | CLI, API, lớp nghiệp vụ, kho dữ liệu, worker | Lý do lựa chọn và hành vi khi lỗi |
| ADR, Architecture Decision Record | Vì sao chọn cách này trong bối cảnh đó? | Các phương án, quyết định, đánh đổi | Đặc tả mọi trường dữ liệu |
| Hợp đồng thành phần | Bên cung cấp và bên dùng cam kết gì? | Dữ liệu, ngữ nghĩa, lỗi, thời gian, phiên bản | Lý do kiến trúc đầy đủ |
| Hướng dẫn vận hành | Người trực xử lý một tình huống thế nào? | Dấu hiệu, bước kiểm tra, đầu mối, giới hạn can thiệp | Hợp đồng nghiệp vụ lâu dài |

Ví dụ: sơ đồ có mũi tên `API → worker` chưa cho biết worker có thể nhận cùng sự kiện hai lần hay không. ADR có thể giải thích tại sao xử lý nền, còn hợp đồng phải nói rõ hành vi với bản sao sự kiện.

Theo cách tiếp cận ADR của Michael Nygard, nên ghi riêng các quyết định có ảnh hưởng đáng kể đến cấu trúc, giao diện, phụ thuộc hoặc đặc tính chất lượng. Một bản ghi tập trung vào một quyết định giúp người tiếp nhận hiểu lựa chọn cũ trước khi giữ lại hoặc thay đổi nó. [Bài gốc về ADR](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions).

## 3. Tình huống xuyên suốt: ứng dụng Phiếu Việc

Phiếu Việc là ứng dụng giả định do một nhóm sở hữu, cho phép nhân viên tạo phiếu công việc của chính họ. Nhóm bàn giao giả định gồm vai trò API, xử lý nền và dữ liệu; không gán cho người thật.

Các giả định đã được chấp nhận trong tình huống:

- Mỗi ngày có khoảng 4.000 lần tạo phiếu; đây là dữ kiện thiết kế giả định, không phải kết quả đo.
- Mục tiêu phản hồi tạo phiếu là p95 không quá 300 ms trong điều kiện tải đã thống nhất. Chưa có bằng chứng kiểm thử hiệu năng trong bài.
- Sau khi tạo phiếu, worker tạo bản thông báo trong hộp thư nội bộ. Tính toán nội dung có thể mất khoảng 2 giây và có thể lỗi độc lập với thao tác tạo phiếu.
- Worker có thể dừng 10 phút; yêu cầu tạo phiếu vẫn phải được lưu nếu cơ sở dữ liệu hoạt động.
- Không được mất yêu cầu tạo thông báo sau khi việc tạo phiếu đã được xác nhận. Khi worker hoạt động trở lại, tồn đọng phải còn để xử lý.
- Không gửi email, SMS hay thông báo đến dịch vụ bên ngoài. Hộp thư trong ví dụ chỉ là bảng dữ liệu thuộc ứng dụng.
- Đích bàn giao giả định dùng Python 3.12, API theo ASGI và PostgreSQL. CLI, API và worker được đóng gói từ cùng một mã phát hành.

```text
CLI ── H-01: HTTP/JSON ──> API ASGI
                              │
                         H-02: lời gọi Python
                              ▼
                         TicketService
                              │
                         H-03: giao dịch
                              ▼
              PostgreSQL: tickets + outbox + idempotency
                              │
                     H-04: bản ghi sự kiện
                              ▼
                            Worker
                              │
                 giao dịch: inbox + consumed_events
```

`outbox` là bảng ghi việc cần xử lý sau; `inbox` trong sơ đồ là bảng thông báo nghiệp vụ, không phải hộp thư email. `consumed_events` là sổ ghi sự kiện đã xử lý để chống tạo trùng. Bảng outbox không tự chạy công việc: cần worker đọc, nhận việc, thử lại và ghi nhận kết quả.

Sơ đồ Mermaid dưới đây bổ sung các ranh giới cam kết và hai thời điểm commit; đây chỉ là minh họa tĩnh, không thực thi luồng:

```mermaid
flowchart TD
    CLI["CLI: giữ khóa và nội dung"] -->|"H-01: yêu cầu HTTP"| API["API ASGI: xác thực và ánh xạ lỗi"]
    API -->|"H-02: lệnh nghiệp vụ"| Service["TicketService: chuẩn hóa và điều phối"]
    Service -->|"H-03: giao dịch tạo phiếu"| DB["PostgreSQL: phiếu, outbox, kết quả chống trùng"]
    DB -->|"Commit thành công: snapshot 201"| API
    API -->|"Kết quả đã lưu"| CLI
    DB -->|"H-04: sự kiện đã commit"| Worker["Worker: nhận việc có thời hạn"]
    Worker -->|"Giao dịch hoàn tất"| Inbox["Thông báo, dấu xử lý, trạng thái outbox"]
    Worker -->|"Lỗi tạm thời"| Retry["Thử lại có giới hạn: giữ event_id"]
    Retry --> Worker
```

Bản đồ sở hữu giúp người tiếp nhận biết phải trao đổi với ai:

| Mã | Bên cung cấp → bên dùng | Chủ hợp đồng giả định | Ranh giới đáng chú ý |
| --- | --- | --- | --- |
| H-01 | API → CLI | Vai trò phụ trách API, có CLI duyệt | Xác thực, JSON, lỗi, thời hạn chống trùng |
| H-02 | TicketService → bộ điều hợp HTTP | Vai trò nghiệp vụ | Ngoại lệ nghiệp vụ, dữ liệu trả về |
| H-03 | Kho dữ liệu → TicketService | Vai trò dữ liệu | Ai mở/commit giao dịch, ràng buộc duy nhất |
| H-04 | Bộ tạo sự kiện → worker | API và xử lý nền cùng duyệt | Phiên bản, lặp lại, thử lại, dữ liệu tối thiểu |

Một nhóm có thể giữ nhiều vai trò. Vẫn nên ghi trách nhiệm theo vai trò để hợp đồng không mất chủ khi một cá nhân chuyển việc.

## 4. Chọn điều gì cần ADR

Không cần ADR cho mỗi lần đổi tên biến. Cần cân nhắc ADR khi quyết định:

- Tạo hoặc thay đổi ranh giới giữa CLI, API, thư viện nghiệp vụ và worker.
- Chuyển nền tảng lưu trữ, cơ chế giao dịch, mô hình đồng bộ hoặc bất đồng bộ.
- Thay đổi định dạng sự kiện, chính sách tương thích hay cách kiểm soát dữ liệu nhạy cảm.
- Chọn WSGI hay ASGI khi lựa chọn đó tác động đến thư viện, mô hình đồng thời và cách vận hành.
- Đưa thêm phụ thuộc hoặc dịch vụ khiến việc phát hành, hỗ trợ và khôi phục thay đổi đáng kể.

Một phép thử hữu ích: **người mới có thể muốn đảo quyết định này nhưng không nhìn thấy cái giá của việc đảo không?** Nếu có, ADR thường đáng viết.

Không ghi “chọn ASGI vì hiện đại”. Hãy ghi khối lượng I/O, yêu cầu thư viện, công việc không được làm trong request, lựa chọn thay thế và chi phí vận hành. Tương tự, chọn ASGI không tự làm mã truy cập dữ liệu chặn trở thành không chặn; hợp đồng thời gian và bằng chứng kiểm thử vẫn cần riêng.

### 4.1. Cấu trúc một ADR có thể sử dụng

```text
ADR-<số>: <quyết định cụ thể>
Trạng thái: Proposed | Accepted | Rejected | Superseded
Ngày, phạm vi áp dụng, chủ trì, người duyệt
Bối cảnh: mục tiêu, dữ kiện, ràng buộc và điều chưa biết
Các phương án: ưu điểm, chi phí, lý do không chọn
Quyết định: chọn gì, giới hạn áp dụng là gì
Hệ quả: được gì, phải trả gì, rủi ro còn lại
Kiểm chứng: điều gì phải được chứng minh
Xem xét lại: điều kiện nào khiến giả định không còn đúng
Liên kết: hợp đồng, thay đổi mã, kiểm thử, bản phát hành
Thay thế / bị thay thế bởi: mã ADR nếu có
```

Đây là mẫu làm việc của bài, không phải một chuẩn định dạng bắt buộc. Tên trạng thái và quyền duyệt phải được nhóm thống nhất.

### 4.2. Vòng đời và việc giữ lịch sử

1. Ghi `Proposed` khi còn lựa chọn; phân biệt dữ kiện đo được và giả định.
2. Mời bên chịu tác động, gồm bên dùng giao diện và người vận hành, xem xét.
3. Chỉ ghi `Accepted` khi người có trách nhiệm đã chấp nhận. Việc chấp nhận chưa chứng minh mã đã triển khai đúng.
4. Liên kết trạng thái triển khai và bằng chứng kiểm chứng riêng, chẳng hạn “dự kiến cho bản 1.4.0, chưa xác nhận”.
5. Khi đảo quyết định, tạo ADR mới và nối hai chiều. Giữ bối cảnh ADR cũ; không sửa lịch sử để làm như nhóm chưa từng chọn phương án đó.

Có thể sửa lỗi chính tả hoặc bổ sung liên kết trong ADR đã chấp nhận. Thay đổi quyết định hoặc giả định trọng yếu phải để lại dấu vết duyệt, thường qua ADR thay thế. Một phương án bị từ chối cũng có giá trị nếu nó ngăn nhóm tranh luận lại mà thiếu dữ kiện mới.

## 5. ADR mẫu: lưu yêu cầu xử lý nền cùng giao dịch tạo phiếu

> Bản ghi hoàn chỉnh dưới đây là ví dụ đã được chấp nhận trong tình huống giả định, không phải quyết định hay kết quả triển khai của một dự án thực.

### ADR-007: Dùng outbox trong PostgreSQL cho việc tạo thông báo nội bộ

**Trạng thái:** Accepted trong tình huống.  
**Ngày giả định:** 2025-02-18.  
**Phạm vi:** thao tác tạo phiếu và thông báo phát sinh từ thao tác đó.  
**Chủ trì:** vai trò nghiệp vụ. **Người duyệt:** vai trò API, dữ liệu, xử lý nền.

**Bối cảnh.** API cần xác nhận việc tạo phiếu mà không chờ tính toán thông báo khoảng 2 giây. Worker có thể dừng 10 phút. Việc đã xác nhận không được phụ thuộc vào bộ nhớ của tiến trình API. Nhóm hiện vận hành PostgreSQL nhưng không vận hành một hệ thống môi giới thông điệp riêng.

**Phương án đã cân nhắc:**

| Phương án | Lợi ích | Giới hạn trong bối cảnh này |
| --- | --- | --- |
| Tạo thông báo ngay trong request | Ít thành phần, dễ theo dõi một luồng | Tăng thời gian phản hồi; lỗi tính toán có thể ảnh hưởng tạo phiếu |
| Commit phiếu rồi đưa việc vào bộ nhớ API | Cài đặt ban đầu đơn giản | API có thể dừng sau commit trước khi ghi việc; khởi động lại mất hàng chờ |
| Ghi phiếu và outbox cùng giao dịch | Ý định xử lý nền được lưu cùng kết quả nghiệp vụ | Thêm bảng, worker, cơ chế nhận việc, giám sát và dọn dữ liệu |

**Quyết định.** Lưu `tickets`, bản ghi outbox và kết quả chống trùng request trong cùng một giao dịch. Chỉ trả kết quả tạo mới khi commit thành công. Worker đọc outbox đã commit bằng cơ chế nhận việc có thời hạn; việc hết thời hạn có thể được nhận lại. Không đưa thêm broker ở phạm vi này.

Worker tạo thông báo và dấu đã xử lý trong cùng giao dịch cơ sở dữ liệu, có ràng buộc duy nhất theo `event_id`. Thành công được đánh dấu vào outbox trong giao dịch hoàn tất đó. Hợp đồng không hứa có xử lý nếu worker dừng vĩnh viễn hoặc không còn được vận hành.

**Hệ quả tích cực.** Lỗi tiến trình API sau commit không làm mất ý định tạo thông báo. Thời gian tạo thông báo không nằm trong đường phản hồi thành công của API.

**Chi phí và rủi ro.** Thông báo có thể xuất hiện muộn. Phải quản lý tồn đọng, bản ghi lỗi và dung lượng. Một việc có thể được thử nhiều lần sau khi tiến trình gián đoạn. Không được suy ra “chính xác một lần” cho mọi hiệu ứng, đặc biệt nếu sau này thêm gửi ra hệ thống ngoài.

**Kiểm chứng cần có trước bàn giao.** Bộ ca tĩnh ở mục 10 phải được chuyển thành bằng chứng kiểm thử của dự án: rollback không để lại phiếu lẻ; commit giữ đủ ba loại bản ghi; nhận lại một sự kiện không tạo hai thông báo. Bài học này chỉ mô tả ca, chưa chạy và chưa khẳng định các ca đã đạt.

**Điều kiện xem xét lại.** Tốc độ sinh việc vượt khả năng xử lý đã đo, yêu cầu nhiều bên dùng độc lập, hoặc chính sách dữ liệu không còn cho phép lưu payload hiện tại. Khi đó đánh giá ADR thay thế, không mặc định broker sẽ giải quyết mọi vấn đề.

**Liên kết logic:** H-01, H-03, H-04; ca C04–C08; bản phát hành giả định 1.4.0. Chưa có mã commit hay báo cáo CI thật để dẫn.

Cơ sở của tính nguyên tử ở đây là giao dịch PostgreSQL: các thay đổi trong giao dịch cùng được commit hoặc bị rollback. Điều này chỉ áp dụng cho những thay đổi nằm trong giao dịch đó, không bao trùm một lời gọi ngoài cơ sở dữ liệu. [Tài liệu giao dịch PostgreSQL 17](https://www.postgresql.org/docs/17/tutorial-transactions.html).

## 6. Hợp đồng phải ghi cả dữ liệu và hành vi

Một chữ ký như `create_ticket(title: str) -> Ticket` chưa trả lời được: chuỗi trắng có hợp lệ không, ai cấp ID, gọi lại có tạo trùng không, hoặc timeout có nghĩa là giao dịch đã thất bại hay chưa.

Với mỗi ranh giới, ghi tối thiểu:

| Nhóm thông tin | Câu hỏi phải trả lời |
| --- | --- |
| Danh tính | Mã hợp đồng, phiên bản, chủ sở hữu, bên dùng nào được hỗ trợ? |
| Ngữ nghĩa | Thao tác làm gì, điều kiện trước/sau, điều gì không được bảo đảm? |
| Dữ liệu | Trường bắt buộc, kiểu, miền giá trị, đơn vị, múi giờ, thiếu và null? |
| Quyền | Ai được gọi, phạm vi bản ghi nào, kiểm tra ở đâu? |
| Tính nhất quán | Thời điểm commit, khả năng nhìn thấy dữ liệu, hiệu ứng phụ? |
| Lỗi | Mã lỗi ổn định, có thể thử lại không, trạng thái có thể chưa rõ không? |
| Thời gian | Timeout của bên gọi, ngân sách thử lại, độ trễ xử lý nền? |
| Trùng lặp và thứ tự | Khóa chống trùng, phạm vi và thời hạn; có giữ thứ tự không? |
| Thay đổi | Chính sách trường mới, phiên bản mới, thời gian cùng tồn tại? |
| Kiểm chứng | Dữ liệu mẫu, ca biên, bằng chứng và phiên bản áp dụng? |

Các con số là thỏa thuận của hệ thống cụ thể. Không sao chép thời hạn thử lại hay mục tiêu độ trễ của ví dụ sang dự án khác mà không xét tải và yêu cầu nghiệp vụ.

## 7. H-01: hợp đồng HTTP giữa CLI và API

### 7.1. Quy tắc nghiệp vụ và chống trùng

H-01 phiên bản `1.0.0` mô tả `POST /v1/tickets`:

- Xác thực trước, chỉ thao tác trong tài khoản đã xác thực. Ví dụ không định nghĩa cơ chế phát hành token thật.
- Body là JSON chỉ có `title`. API bỏ khoảng trắng đầu/cuối rồi chuẩn hóa Unicode NFC trước khi kiểm tra độ dài 1–120 ký tự Unicode. Không đếm byte UTF-8 hay số ký tự người dùng nhìn thấy trên màn hình. Không chấp nhận `null`, chuỗi chỉ có khoảng trắng hoặc trường ngoài hợp đồng.
- `Idempotency-Key` là header do ứng dụng này quy ước: 16–64 ký tự thuộc `A–Z`, `a–z`, `0–9`, `_`, `-`. Không diễn giải chính sách cụ thể này thành quy tắc chung của HTTP.
- Khóa được phân phạm vi theo `(tài khoản đã xác thực, thao tác create_ticket, key)`. Không trả lại kết quả của tài khoản khác.
- Trong 24 giờ tính từ commit thành công, cùng khóa và cùng nội dung sau chuẩn hóa trả lại nguyên status, body và `Location` đã lưu. Khác nội dung trả `409`, không tạo thêm phiếu. Request đang xử lý với cùng khóa cũng có thể trả `409` với mã lỗi riêng.
- Ràng buộc duy nhất và giao dịch của H-03 phải bảo vệ cả hai request đến đồng thời; không chỉ kiểm tra tồn tại trong bộ nhớ trước khi ghi.
- Sau 24 giờ, hợp đồng không bảo đảm chống trùng bằng khóa cũ. CLI không tự gửi lại thao tác cũ ngoài cửa sổ này mà không đối chiếu kết quả.
- HTTP `201` nghĩa là phiếu cùng ý định tạo thông báo đã commit. Không có nghĩa thông báo đã được tạo.

Timeout là “chưa biết kết quả” đối với bên gọi, không phải bằng chứng rollback. HTTP không mặc định cho phép thử lại mọi `POST` một cách an toàn; khả năng thử lại ở đây đến từ hợp đồng chống trùng của ứng dụng. [Ngữ nghĩa HTTP và tính idempotent, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

### 7.2. Ví dụ dữ liệu tổng hợp

```http
POST /v1/tickets HTTP/1.1
Content-Type: application/json
Authorization: Bearer DEMO_ONLY_NOT_VALID
Idempotency-Key: demo_key_00000001

{"title":"  Kiểm tra bản bàn giao  "}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/tickets/tkt_demo_001

{
  "id": "tkt_demo_001",
  "title": "Kiểm tra bản bàn giao",
  "status": "open",
  "created_at": "2025-02-18T09:00:00Z"
}
```

`created_at` do API cấp, là thời điểm tạo tài nguyên, ghi UTC với hậu tố `Z` trong hợp đồng này. Độ phân giải ví dụ là giây; không dùng timestamp làm khóa duy nhất. Đường dẫn `Location` là định danh tài nguyên; muốn dùng nó để đọc phiếu phải có hợp đồng đọc riêng, ngoài phạm vi H-01.

### 7.3. Đặc tả máy đọc được hỗ trợ tài liệu người đọc

Đoạn OpenAPI dưới đây minh họa phần thành công và cấu trúc lỗi chung. Nó không chép toàn bộ quy tắc chuẩn hóa, chống trùng, phân quyền và bảng lỗi; các phần văn xuôi cũng là thành phần của hợp đồng. Chọn cố định OpenAPI `3.1.1` cho ví dụ, không hàm ý đây là phiên bản mới nhất.

```yaml
openapi: 3.1.1
info:
  title: Phieu Viec - Create Ticket Contract
  version: 1.0.0
paths:
  /v1/tickets:
    post:
      operationId: createTicket
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 16
            maxLength: 64
            pattern: '^[A-Za-z0-9_-]+$'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateTicket'
      responses:
        '201':
          description: Phieu va y dinh tao thong bao da commit
          headers:
            Location:
              schema:
                type: string
                format: uri-reference
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Ticket'
        default:
          description: Loi theo bang ma cua H-01
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateTicket:
      type: object
      additionalProperties: false
      required: [title]
      properties:
        title:
          type: string
          description: Chuan hoa va kiem tra theo H-01 truoc khi luu
    Ticket:
      type: object
      required: [id, title, status, created_at]
      properties:
        id:
          type: string
        title:
          type: string
          minLength: 1
          maxLength: 120
        status:
          const: open
        created_at:
          type: string
          format: date-time
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        code:
          type: string
        detail:
          type: string
```

OpenAPI mô tả giao diện HTTP và Schema Object của dòng 3.1 gắn với JSON Schema. Tuy nhiên, một tài liệu sinh tự động từ framework không tự chứng minh hành vi đã khớp thỏa thuận. Ở đây schema request cố ý không giới hạn độ dài thô để tránh từ chối sai chuỗi hợp lệ sau chuẩn hóa. Các quy tắc sau chuẩn hóa cần kiểm chứng riêng. [Đặc tả OpenAPI 3.1.1](https://spec.openapis.org/oas/v3.1.1.html).

`properties` không tự làm trường trở thành bắt buộc; phải khai báo `required`. Không khai báo cấm thuộc tính thêm thì không thể kết luận chúng bị từ chối. Bản ví dụ đóng request nhưng để response có thể thêm trường; CLI phải bỏ qua trường response chưa biết. Đây là hai chính sách theo hai chiều, không mâu thuẫn. [JSON Schema: kiểu object](https://json-schema.org/understanding-json-schema/reference/object).

### 7.4. Hợp đồng lỗi và giới hạn thử lại

| HTTP | `code` của ứng dụng | Ý nghĩa và cách bên gọi xử lý |
| --- | --- | --- |
| 400 | `invalid_request` | JSON hỏng hoặc header khóa thiếu/sai; sửa request, không lặp nguyên lỗi |
| 401 | `unauthenticated` | Thiếu hoặc sai xác thực; xử lý xác thực, không ghi khóa chống trùng |
| 409 | `idempotency_conflict` | Cùng khóa nhưng khác nội dung; không tự đổi khóa rồi gửi lại |
| 409 | `request_in_progress` | Request cùng khóa chưa hoàn tất; chỉ thử lại cùng nội dung, cùng khóa trong ngân sách |
| 422 | `invalid_title` | Body/tiêu đề không đáp ứng quy tắc; sửa dữ liệu |
| 503 | `temporarily_unavailable` | Không thể bảo đảm trả kết quả lúc này; trạng thái commit có thể chưa rõ |
| 500 | `internal_error` | Lỗi ngoài dự kiến; CLI dừng tự thử, giữ khóa để đối chiếu |

Với `401`, phản hồi có `WWW-Authenticate: Bearer` phù hợp cơ chế xác thực. Nếu lỗi body chứa trường không hợp lệ khác, mã `invalid_title` trong ví dụ này vẫn chỉ nhóm lỗi đầu vào tạo phiếu; dự án lớn có thể chọn mã tổng quát hơn nhưng phải thay đồng bộ bảng và ca đối chiếu.

Hợp đồng giả định cho CLI: timeout mỗi lần gọi 5 giây; tối đa 2 lần thử lại, tổng cộng tối đa 3 lần gọi. Chỉ tự thử với timeout/lỗi kết nối, `503`, hoặc `409 request_in_progress`; luôn giữ khóa và nội dung. Chờ lần lượt 1 rồi 2 giây, mỗi lần có thể thêm tối đa 0,5 giây ngẫu nhiên. Toàn thao tác có ngân sách 20 giây; hết ngân sách thì dừng, báo “chưa xác định kết quả”, không báo “chắc chắn tạo thất bại”. Nếu có chỉ dẫn chờ từ máy chủ vượt phần thời gian còn lại thì dừng thay vì bỏ qua giới hạn.

Dạng lỗi mẫu sử dụng `application/problem+json` và trường mở rộng `code`:

```json
{
  "type": "urn:phieuviec:problem:idempotency-conflict",
  "title": "Khóa đã được dùng với nội dung khác",
  "status": 409,
  "code": "idempotency_conflict",
  "detail": "Giữ khóa để đối chiếu thao tác đã gửi trước đó."
}
```

Đây là ví dụ kiểu Problem Details theo RFC 9457. CLI rẽ nhánh bằng `code` hoặc `type` đã thỏa thuận, không phân tích câu chữ `detail`; thông báo cho người có thể đổi hoặc được dịch. Không trả stack trace, câu SQL, token hay payload riêng tư trong lỗi. [RFC 9457: Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html).

## 8. H-02 và H-03: hợp đồng nội bộ Python và dữ liệu

Lời gọi nội bộ cũng cần ranh giới rõ. Nếu CLI cùng gói gọi trực tiếp lớp nghiệp vụ thay vì HTTP, nó phải có bộ điều hợp riêng giữ các quy tắc tương đương; không mặc nhiên dùng lại hợp đồng HTTP như chữ ký hàm.

Ví dụ type hint chỉ mô tả phần dữ liệu nghiệp vụ của giao diện, không phải mã ứng dụng hoàn chỉnh để thực thi:

```python
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class CreateTicketCommand:
    account_id: str
    title: str
    idempotency_key: str

@dataclass(frozen=True)
class TicketReceipt:
    ticket_id: str
    normalized_title: str
    created_at_utc: str

class TicketCreator(Protocol):
    def create(self, command: CreateTicketCommand) -> TicketReceipt:
        """Tra receipt chi sau commit; ap dung quy tac H-02/H-03."""
        ...
```

Các điểm phải ghi kèm H-02:

- `account_id` lấy từ ngữ cảnh đã xác thực, không tin giá trị tự khai trong body HTTP.
- Lớp nghiệp vụ chuẩn hóa và kiểm tra dữ liệu theo H-01; các bộ điều hợp không tự đặt quy tắc khác nhau.
- Trả receipt đồng nghĩa commit thành công. Ngoại lệ nghiệp vụ được đặt tên và ánh xạ: `InvalidTitle` → 422; `IdempotencyConflict` → 409; `RequestInProgress` → 409.
- Lỗi lưu trữ tạm thời được bộ điều hợp ánh xạ sang 503 với trạng thái có thể chưa rõ, không suy ra “chưa có bản ghi”. Ngoại lệ ngoài dự kiến thành 500, chỉ ghi chi tiết ở kênh nhật ký được kiểm soát.
- Không để ngoại lệ riêng của thư viện cơ sở dữ liệu trở thành giao diện công khai. Không để lớp nghiệp vụ phụ thuộc request object của framework.
- `TicketReceipt` ở trên là mô hình nghiệp vụ rút gọn. Giao diện ứng dụng đầy đủ còn phải trả được snapshot HTTP đã lưu. Một bộ trình bày thuần, không phụ thuộc framework, dựng status, body và Location trước commit; `TicketService` lưu snapshot đó trong cùng giao dịch H-03. Bộ điều hợp HTTP chỉ phát snapshot đã lưu, không tái tạo response cũ bằng mã trình bày mới.

`Protocol` giúp mô tả giao diện cho công cụ kiểm tra kiểu; type hint không xác thực JSON, không áp đặt giao dịch và không chứng minh hậu điều kiện. Ngay cả protocol có `runtime_checkable` cũng không kiểm tra đầy đủ chữ ký kiểu khi dùng `isinstance`. [Tài liệu typing Python 3.12](https://docs.python.org/3.12/library/typing.html#typing.Protocol).

H-03 cần làm rõ **một chủ sở hữu giao dịch**. Trong tình huống này, `TicketService` điều phối unit of work; repository không tự commit giữa chừng. Một giao dịch thành công giữ đồng thời:

1. Phiếu mới thuộc đúng tài khoản.
2. Một sự kiện `ticket.created.v1` trong outbox.
3. Bản ghi chống trùng chứa khóa, nội dung chuẩn hóa, kết quả HTTP cần khôi phục và thời điểm hết hạn.

Ràng buộc duy nhất tối thiểu gồm khóa chống trùng theo phạm vi đã nêu và `event_id`. Nếu bất kỳ bước nào thất bại trước commit, toàn bộ thay đổi của giao dịch bị rollback. Nếu mất kết nối lúc commit, bên gọi có thể không biết kết quả; lần đối chiếu bằng khóa là một phần của thiết kế.

**Quyền sở hữu dữ liệu:** API/nghiệp vụ sở hữu ý nghĩa bảng phiếu; worker không tự sửa tiêu đề hay trạng thái phiếu. Worker chỉ được đọc các cột outbox đã thỏa thuận và ghi phần thông báo/đánh dấu xử lý theo hợp đồng. Dù cùng một PostgreSQL, schema chia sẻ vẫn là ranh giới cần quản lý, không phải quyền truy cập tùy ý.

## 9. H-04: hợp đồng sự kiện và xử lý lặp

### 9.1. Mẫu sự kiện ngoại tuyến

```json
{
  "event_id": "evt_demo_001",
  "event_type": "ticket.created.v1",
  "occurred_at": "2025-02-18T09:00:00Z",
  "account_id": "acc_demo_001",
  "data": {
    "ticket_id": "tkt_demo_001",
    "title": "Kiểm tra bản bàn giao"
  }
}
```

Đây là envelope riêng của ứng dụng, không tuyên bố tuân theo một chuẩn sự kiện khác. Trong `ticket.created.v1`, tất cả trường xuất hiện trên đều bắt buộc và không nhận `null`; `event_id`, `account_id`, `ticket_id` là chuỗi không rỗng. `occurred_at` là thời điểm tạo phiếu do bên cung cấp ghi UTC, không phải lúc worker nhận việc. `title` là bản chụp sau chuẩn hóa tại thời điểm tạo, dài 1–120 ký tự; không hứa phản ánh mọi chỉnh sửa về sau.

Consumer phải bỏ qua trường bổ sung chưa hiểu, nhưng không bỏ qua việc thiếu trường bắt buộc, sai kiểu hay `event_type` chưa hỗ trợ. Không đưa token, bí mật cấu hình hoặc mô tả riêng tư không cần cho thông báo vào sự kiện. Khi có nhiều tài khoản, worker phải dùng `account_id` để ghi đúng hộp thư, không tra cứu chéo tài khoản chỉ bằng `ticket_id`.

### 9.2. Ngữ nghĩa giao nhận và phục hồi

| Thuộc tính | Cam kết trong H-04 |
| --- | --- |
| Điều kiện xuất hiện | Chỉ đọc sự kiện của giao dịch tạo phiếu đã commit |
| Khả năng thử lại | Một sự kiện có thể được nhận nhiều lần sau gián đoạn; không hứa chỉ nhận một lần |
| Khóa chống trùng | `event_id` giữ nguyên qua mọi lần nhận lại |
| Hiệu ứng nội bộ | Dấu đã xử lý và thông báo được ghi nguyên tử, có khóa duy nhất theo `event_id` |
| Thứ tự | Không bảo đảm thứ tự toàn cục; loại sự kiện hiện tại không phụ thuộc thứ tự giữa các phiếu |
| Nhận việc | Có thời hạn sở hữu; worker chết thì việc được phép nhận lại khi hết thời hạn |
| Lỗi tạm thời | Thử lại có giới hạn, lưu số lần và lý do gần nhất; không sửa `event_id` |
| Lỗi vĩnh viễn | Sai schema/loại không hỗ trợ được cách ly để người phụ trách xem xét, không lặp vô hạn |
| Việc hết lượt thử | Giữ bản ghi ở trạng thái cần xử lý thủ công, không xóa như đã thành công |

Chính sách giả định: tối đa 5 lần thử tự động cho lỗi tạm thời của một đợt xử lý. Việc hết lượt thử vẫn còn trong danh sách tồn đọng cần can thiệp; “không mất việc” không đồng nghĩa “sẽ tự thành công trong mọi trường hợp”. Thời hạn nhận việc, khoảng chờ và dung lượng phải được chốt trong cấu hình vận hành được bàn giao, không lấy thời gian xử lý trung bình làm timeout tuyệt đối.

Tình huống quan trọng: worker đã commit thông báo và dấu xử lý nhưng tiến trình dừng trước khi bên điều phối biết kết quả. Nếu nhận lại sự kiện, consumer thấy `event_id` đã xử lý và kết thúc mà không tạo thông báo thứ hai. Chỉ kiểm tra ID rồi chèn thông báo trong hai giao dịch rời nhau vẫn có khe hở cạnh tranh.

Nếu sau này thông báo trở thành lời gọi tới dịch vụ ngoài, giao dịch PostgreSQL không bao trùm tác dụng phụ đó. Phải viết ADR và hợp đồng mới về chống trùng bên nhận, xác nhận kết quả và đối soát; không giữ nguyên lời hứa của hiệu ứng nội bộ.

## 10. Kiểm chứng hợp đồng bằng hiện vật tổng hợp

Bàn giao tốt liên kết điều đã viết với bằng chứng. Tách rõ:

- **Kiểm tra cấu trúc:** schema, kiểu, trường bắt buộc, tài liệu OpenAPI có nhất quán không.
- **Kiểm tra hành vi:** ngữ nghĩa commit, phân quyền, thử lại, chống trùng và ánh xạ lỗi.
- **Kiểm tra tương thích:** bên dùng cũ có tiếp tục hiểu dữ liệu và hành vi của bên cung cấp mới không.

Bảng dưới là bộ ca **thiết kế**, không phải báo cáo đã chạy. Người học đối chiếu trên văn bản; khi áp dụng vào dự án, nhóm mới tạo kiểm thử tự động trong môi trường do mình sở hữu.

| Ca | Đầu vào hoặc điểm gián đoạn giả định | Kết quả phải có | Liên kết |
| --- | --- | --- | --- |
| C01 | Tiêu đề có khoảng trắng như mẫu H-01 | Receipt dùng tiêu đề đã chuẩn hóa; 201 và Location đúng | H-01, H-02 |
| C02 | `title` là null, trắng hoặc dài 121 ký tự sau chuẩn hóa | 422; không tạo phiếu, outbox hay kết quả thành công | H-01, H-03 |
| C03 | Cùng tài khoản, cùng khóa và nội dung chuẩn hóa trong 24 giờ | Cùng kết quả 201 đã lưu; một phiếu, một sự kiện | H-01, H-03 |
| C04 | Cùng khóa nhưng đổi nội dung, hoặc hai request đồng thời | Khác nội dung: 409; cùng nội dung: 409 đang xử lý hoặc 201 khôi phục sau commit; không tạo trùng | H-01, H-03 |
| C05 | Lỗi sau khi ghi phiếu nhưng trước commit | Rollback cả phiếu, outbox và bản ghi chống trùng | ADR-007, H-03 |
| C06 | API dừng sau commit trước khi trả body | Dữ liệu vẫn còn; gọi lại đúng khóa khôi phục kết quả | ADR-007, H-01 |
| C07 | Worker nhận cùng `evt_demo_001` hai lần | Một thông báo; dấu đã xử lý chống hiệu ứng trùng | ADR-007, H-04 |
| C08 | Worker dừng, rồi nhận lại việc hết thời hạn sở hữu | Việc chưa hoàn tất không bị xóa; còn đường xử lý | ADR-007, H-04 |
| C09 | Response có thêm trường tùy chọn | CLI cũ bỏ qua trường, vẫn đọc được trường cam kết | H-01 |
| C10 | Event thiếu `ticket_id`, sai kiểu hoặc loại v2 chưa hỗ trợ | Cách ly; không tạo thông báo sai và không lặp vô hạn | H-04 |
| C11 | Hai tài khoản dùng cùng chuỗi key | Không khôi phục chéo kết quả, không lộ dữ liệu tài khoản khác | H-01, H-03 |
| C12 | Client timeout và hết toàn bộ ngân sách thử lại | Báo chưa xác định, giữ khóa; không tự tạo yêu cầu mới khác khóa | H-01 |

Các mức kiểm thử không thay thế nhau. Unit test bộ chuẩn hóa không chứng minh ràng buộc cơ sở dữ liệu hoạt động khi cạnh tranh. Kiểm thử provider theo schema không chứng minh consumer cũ chấp nhận enum mới. Mock luôn trả thành công không chứng minh giao dịch hay phục hồi sau gián đoạn.

Khi có bằng chứng thật, bản bàn giao cần ghi bộ ca, phiên bản provider/consumer, phiên bản schema, môi trường kiểm thử, ngày thực hiện và liên kết kết quả. Không đánh dấu “đã xác minh” chỉ vì tài liệu có checklist.

## 11. Quản lý thay đổi mà không phá bên dùng

Đánh giá thay đổi theo **chiều dữ liệu và hành vi**, không chỉ theo số phiên bản.

| Thay đổi dự kiến | Tác động trong hợp đồng hiện tại | Cách xử lý |
| --- | --- | --- |
| Thêm trường response tùy chọn | Có thể tương thích vì CLI đã cam kết bỏ qua trường lạ | Kiểm tra CLI cũ thật sự tuân thủ; bổ sung ca mẫu |
| CLI gửi thêm trường request | Không tương thích với request đóng của H-01 | API chấp nhận trước, rồi mới phát hành CLI gửi trường đó |
| Đổi `ticket_id` thành số | Phá kiểu dữ liệu ở event | Tạo phiên bản mới và kế hoạch chuyển đổi |
| Đổi ý nghĩa `occurred_at` thành thời điểm worker nhận | Phá ngữ nghĩa dù vẫn là chuỗi timestamp | Không đổi âm thầm; tạo hợp đồng mới nếu cần |
| Thêm trạng thái `queued` vào response thay cho `open` | Phá miền giá trị đã cam kết là `open` | Thỏa thuận chuyển đổi và kiểm tra bên dùng |
| Bắt buộc trường request trước đây tùy chọn | Có thể làm bên gọi cũ thất bại | Giai đoạn cùng tồn tại hoặc endpoint/phiên bản mới |
| Rút cửa sổ chống trùng từ 24 giờ xuống 1 giờ | Phá giả định thử lại, có thể tạo trùng | Thay hợp đồng, thông báo và chuyển đổi có kiểm soát |
| Thêm trường event không bắt buộc | Có thể tương thích theo chính sách H-04 | Bên dùng phải bỏ qua trường lạ, giữ giới hạn payload |

Không đồng nhất ba loại phiên bản:

- `openapi: 3.1.1` là phiên bản ngôn ngữ đặc tả.
- `info.version: 1.0.0` là phiên bản hợp đồng HTTP do nhóm đặt.
- Bản ứng dụng giả định `1.4.0` là phiên bản phát hành của mã/gói. `ticket.created.v1` lại là họ phiên bản sự kiện.

Một kế hoạch chuyển đổi event v1 sang v2 nên gồm:

1. Ghi ADR mới giải thích nhu cầu và khác biệt; liệt kê mọi consumer còn dùng v1.
2. Định nghĩa v2 cùng dữ liệu hợp lệ, không hợp lệ và bảng ánh xạ ngữ nghĩa.
3. Phát hành consumer hiểu cả hai trước khi producer tạo v2, nếu kiến trúc cho phép.
4. Kiểm tra tồn đọng: việc v1 đã lưu vẫn có thể xuất hiện sau khi mã mới được phát hành.
5. Chỉ ngừng v1 khi các consumer và bản ghi tồn đọng liên quan đã được xử lý theo tiêu chí đã thống nhất.
6. Ghi điều kiện quay lui. Nếu quay lui producer, consumer vẫn phải hiểu sự kiện mới đã được tạo trước đó; đảo gói mã không xóa được lịch sử dữ liệu.

Không phát đồng thời v1 và v2 cho cùng hiệu ứng nghiệp vụ nếu chưa có cơ chế nhận diện cùng một sự kiện logic. Hai ID khác nhau cho hai bản biểu diễn có thể khiến worker tạo hai thông báo.

## 12. Đặt tài liệu vào gói bàn giao ứng dụng Python

Bộ tài liệu có thể đặt cùng kho mã để thay đổi qua cùng quy trình duyệt. Cây sau chỉ là cấu trúc đề xuất bên trong ví dụ, không phải yêu cầu tạo các tệp trong bài thực hành:

```text
project/
  docs/
    architecture/adr-007-outbox.md
    contracts/h-01-create-ticket.md
    contracts/h-04-ticket-created-v1.md
    handover/compatibility-matrix.md
  contracts/
    http/openapi.yaml
    events/ticket-created-v1.schema.json
  tests/
    contract/fixtures/
  pyproject.toml
```

Đường dẫn tương đối trong ADR nên trỏ đến tài liệu đúng phiên bản trong kho mã. Tài liệu phát hành cần tham chiếu tag hoặc mã commit cố định; liên kết chỉ đến nhánh đang thay đổi có thể cho người nhận nội dung khác với gói họ vận hành.

Trong bản bàn giao giả định, ma trận cần chốt các điểm sau:

| Hạng mục | Điều phải ghi, không được suy đoán |
| --- | --- |
| Python và phụ thuộc | Phiên bản Python được hỗ trợ; tệp khóa/snapshot phụ thuộc tương ứng artifact |
| Gói ứng dụng | Artifact của CLI, API, worker cùng mã phát hành hay được nâng độc lập |
| Máy chủ | API cần giao diện ASGI; tên entry point và cấu hình thực tế thuộc tài liệu phát hành |
| Dữ liệu | Mã migration, phiên bản schema được hỗ trợ, cột nào worker cũ còn đọc |
| Hợp đồng | H-01 1.0.0, event v1; consumer nào đã xác nhận hỗ trợ |
| Bằng chứng | Kết quả ca hợp đồng, điều chưa kiểm chứng, rủi ro còn lại |
| Chịu trách nhiệm | Vai trò duyệt ADR, duyệt contract, xử lý việc bị cách ly |

WSGI và ASGI là giao diện giữa ứng dụng Python với máy chủ, không thay thế hợp đồng nghiệp vụ HTTP H-01. Xem [PEP 3333 về WSGI](https://peps.python.org/pep-3333/) và [đặc tả ASGI](https://asgi.readthedocs.io/en/stable/specs/main.html). Khi đổi máy chủ hoặc giao diện phục vụ, vẫn phải kiểm tra shutdown, timeout và việc hoàn tất giao dịch/tác vụ theo kiến trúc thực tế. Không suy luận rằng mọi tác vụ chạy sau khi trả response đều bền vững như outbox.

Bảng dữ liệu mở rộng nên cho phép API và worker cũ/mới cùng hoạt động trong giai đoạn chuyển tiếp đã định. Không xóa cột hoặc đổi ý nghĩa dữ liệu ngay khi một phía được cập nhật. Ghi rõ phiên bản được hỗ trợ cùng nhau và thời điểm chấm dứt hỗ trợ; khôi phục mã không đồng nghĩa khôi phục schema an toàn.

## Sản phẩm mẫu: bản bàn giao đầu-cuối cho thao tác tạo phiếu

### Đầu vào và hiện vật bàn giao hoàn chỉnh

Nhóm tiếp nhận cần đối chiếu bản phát hành giả định `1.4.0` của Phiếu Việc mà không hỏi lại tác giả. Dữ kiện đầu vào là tài khoản `acc_demo_001`, khóa `demo_key_00000001`, tiêu đề `  Kiểm tra bản bàn giao  ` và thời điểm tạo giả định `2025-02-18T09:00:00Z`. Toàn bộ sản phẩm dưới đây là hồ sơ thiết kế ngoại tuyến, không phải biên bản chạy thử.

**Bản bàn giao PV-1.4.0 — phạm vi tạo phiếu và thông báo nội bộ**

| Trường bàn giao | Giá trị đã chốt trong tình huống |
| --- | --- |
| Quyết định hiệu lực | ADR-007, Accepted trong giả định; lưu phiếu, outbox và kết quả chống trùng cùng giao dịch |
| Phiên bản áp dụng | Mã ứng dụng 1.4.0 dùng chung cho CLI/API/worker; H-01 1.0.0; sự kiện `ticket.created.v1` |
| Chủ trách nhiệm | Vai trò API có CLI duyệt H-01; nghiệp vụ giữ H-02; dữ liệu giữ H-03; API và xử lý nền cùng duyệt H-04 |
| Kết quả giao dịch tạo phiếu | `tkt_demo_001` thuộc `acc_demo_001`, tiêu đề `Kiểm tra bản bàn giao`; outbox chứa `evt_demo_001`; kết quả chống trùng lưu snapshot HTTP và hết hạn sau 24 giờ từ commit |
| Snapshot thành công | Status 201; Location `/v1/tickets/tkt_demo_001`; body có `id=tkt_demo_001`, `title=Kiểm tra bản bàn giao`, `status=open`, `created_at=2025-02-18T09:00:00Z` như mẫu mục 7.2 |
| Kết quả xử lý nền | Worker dùng `event_id=evt_demo_001`, `account_id=acc_demo_001` và dữ liệu H-04 để tạo một thông báo nội bộ; ghi thông báo, dấu đã xử lý và hoàn tất outbox trong giao dịch hoàn tất |
| Giới hạn cam kết | 201 không đợi thông báo; không gửi ra dịch vụ ngoài; không hứa xử lý nếu worker ngừng vĩnh viễn; không hứa chống trùng request sau cửa sổ 24 giờ |
| Bằng chứng và việc còn lại | Đã có ca thiết kế C01–C12 trong tài liệu; chưa có kết quả chạy, mã commit hay báo cáo CI. Nhóm tiếp nhận phải bổ sung bằng chứng thật trước khi tuyên bố triển khai đạt |

**Luồng đối chiếu:** CLI chuẩn bị khóa và nội dung; API xác thực rồi chuyển lệnh sang TicketService. TicketService chuẩn hóa tiêu đề và commit đủ ba bản ghi H-03 trước khi API phát snapshot 201. Worker sau đó nhận sự kiện đã commit và hoàn tất thông báo trong giao dịch riêng. Hồ sơ nghiệm thu văn bản gắn các bước này với tiêu chí Given–When–Then sau:

| Ca hồ sơ | Given — điều kiện | When — tình huống giả định | Then — kết quả bắt buộc và ca liên quan |
| --- | --- | --- | --- |
| PV-A | Khóa mới, tài khoản hợp lệ, tiêu đề như đầu vào | Hoàn tất giao dịch tạo phiếu rồi worker hoàn tất | Có phiếu và snapshot đúng mẫu, một sự kiện và một thông báo; C01, C07 |
| PV-B | Phiếu đã commit nhưng CLI không nhận response | CLI gửi lại cùng khóa và nội dung trong 24 giờ | Khôi phục nguyên snapshot 201, không sinh phiếu/outbox thứ hai; C03, C06 |
| PV-C | Thông báo và dấu xử lý đã commit | Worker nhận lại `evt_demo_001` | Nhận diện đã xử lý, không tạo thêm thông báo; C07 |
| PV-D | Giao dịch tạo phiếu chưa commit | Có lỗi sau khi ghi phiếu | Rollback cả phiếu, outbox và kết quả chống trùng; C05 |
| PV-E | Khóa đã dùng cho nội dung đầu vào | Cùng tài khoản gửi cùng khóa nhưng tiêu đề khác | 409 `idempotency_conflict`, không tự đổi khóa để né xung đột; C04 |

### Phân tích thiết kế và nhánh ngoại lệ

1. **Gắn ADR với cam kết và phiên bản:** ADR-007 giải thích vì sao chọn outbox; H-01–H-04 và PV-A–PV-E mô tả điều người nhận phải quan sát. Chốt từng phiên bản giúp tránh lấy tài liệu mới để diễn giải artifact cũ.
2. **Tách hai giao dịch có chủ sở hữu:** TicketService chịu trách nhiệm giao dịch tạo phiếu, worker chịu trách nhiệm giao dịch hoàn tất thông báo. Vì thông báo có thể chậm hoặc lỗi độc lập, 201 chỉ xác nhận giao dịch thứ nhất.
3. **Phân biệt hai lớp chống trùng:** Khóa request theo tài khoản và thao tác bảo vệ việc tạo phiếu; `event_id` bảo vệ hiệu ứng thông báo khi nhận lại. Dùng một cơ chế thay cho cả hai sẽ bỏ sót một ranh giới lỗi.
4. **Không trộn kế hoạch với bằng chứng:** Ca tĩnh giúp người nhận biết cần chứng minh gì nhưng không cho phép đánh dấu kiểm thử đã đạt. Vai trò sở hữu phải chốt kết quả kiểm chứng khi áp dụng vào dự án thật.

**Nhánh ngoại lệ đầu-cuối:** nếu API commit rồi dừng trước khi trả response, CLI chưa biết kết quả, giữ nguyên khóa và thử lại theo ngân sách H-01. PV-B yêu cầu trả snapshot đã lưu. Nếu hết ngân sách 20 giây, CLI báo chưa xác định và giữ khóa để đối chiếu, không tự tạo thao tác mới. Sau đó, nếu worker đã commit thông báo rồi dừng trước khi bên điều phối biết kết quả, PV-C yêu cầu lần nhận lại không tạo thông báo thứ hai. Khi thêm dịch vụ thông báo ngoài, bản bàn giao này không còn đủ: cần ADR/hợp đồng mới về tác dụng phụ và đối soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| ADR chỉ có kết luận “dùng outbox” | Người nhận không biết giới hạn, phương án khác hay lý do không dùng hàng chờ trong bộ nhớ | Bổ sung bối cảnh, các phương án đã loại, giả định và đánh đổi như ADR-007 |
| Đồng nhất Accepted với đã triển khai | Bản ghi được chấp nhận nhưng mã chưa phát hành; người nhận có thể tin một bảo đảm chưa tồn tại | Tách trạng thái quyết định, triển khai và kiểm chứng; ghi rõ “chưa có bằng chứng” khi chưa chạy |
| Chỉ liệt kê JSON mẫu | Không nói bắt buộc, null, dữ liệu thêm hay miền giá trị; hai bên có thể hiểu khác nhau dù cùng đọc một mẫu | Thêm schema và quy tắc ngữ nghĩa; chẳng hạn `required` cho trường bắt buộc và chính sách trường lạ theo từng chiều |
| Viết “retry khi lỗi” | Bên gọi đổi khóa sau timeout có thể nhân bản thao tác đã commit | Ghi lỗi nào được thử lại, ngân sách, khóa, phạm vi và cửa sổ; timeout giữ khóa, nội dung và trạng thái chưa xác định |
| Hứa “exactly once” không có ranh giới | Chống trùng bảng thông báo không bảo đảm một dịch vụ ngoài chỉ nhận một lần | Ghi phạm vi hiệu ứng được bảo vệ: thông báo nội bộ và dấu xử lý ghi nguyên tử theo `event_id`; thêm dịch vụ ngoài phải đổi hợp đồng |
| Đổi enum nhưng gọi là thêm tính năng | Consumer cũ có thể rẽ nhánh không đầy đủ, chẳng hạn chỉ chấp nhận `open` | Kiểm tra bên dùng thay vì chỉ kiểm tra provider; lập kế hoạch chuyển đổi trước khi trả `queued` |
| Tài liệu “luôn mới nhất” không gắn artifact | Người nhận không biết hợp đồng nào đi với phiên bản đang vận hành | Chốt snapshot tài liệu theo bản phát hành và dẫn tag/mã commit cố định khi đã có, không bịa mã tham chiếu |
| Đưa dữ liệu thật vào ví dụ | Thông tin riêng tư có thể bị lộ qua tài liệu và fixture được chia sẻ rộng | Chỉ dùng ID, token giả và nội dung tổng hợp như trong bài; rà cả payload sự kiện và phản hồi lỗi trước bàn giao |

## Bài thực hành

Chỉ soạn và đối chiếu tài liệu ngoại tuyến của Phiếu Việc. Mỗi bài độc lập, dùng dữ kiện đã nêu trong đề; không chạy mã, gọi API hay cơ sở dữ liệu.

1. **Phân biệt cấu trúc với hành vi.** Đầu vào: H-01 có request chỉ gồm chuỗi `title`, đồng thời yêu cầu phân quyền theo tài khoản và commit nguyên tử phiếu/outbox/kết quả chống trùng. Đầu ra: bảng hai hàng nêu hai yêu cầu hành vi không thể chứng minh chỉ bằng JSON khớp schema, cùng một ca đối chiếu phù hợp cho mỗi yêu cầu.
2. **Viết H-04 rút gọn.** Đầu vào: `ticket.created.v1` với các trường bắt buộc `event_id`, `event_type`, `occurred_at`, `account_id`, `data.ticket_id`, `data.title`; worker có thể nhận lại cùng sự kiện. Đầu ra: một trang hợp đồng ghi chủ sở hữu, schema/ngữ nghĩa, trùng lặp, lỗi, tương thích và liên kết ca kiểm chứng; phải nêu cả trường thêm và loại sự kiện chưa hỗ trợ.
3. **Đối chiếu ranh giới commit.** Đầu vào: ba thẻ giấy tượng trưng cho phiếu `tkt_demo_001`, outbox `evt_demo_001` và kết quả của khóa `demo_key_00000001`; lỗi có thể xuất hiện trước commit hoặc response có thể mất sau commit. Đầu ra: bảng ba trạng thái trước commit, sau rollback, sau commit nhưng mất response; ghi bản ghi nào bền vững, CLI có được báo thành công không và lần gọi lại dùng khóa nào.
4. **Đánh giá thay đổi phá tương thích.** Đầu vào: worker định tuyến bằng `account_id`; CLI có cửa sổ chống trùng 24 giờ. Hai đề xuất độc lập là bỏ `account_id` vì đã có `ticket_id` và rút cửa sổ còn một giờ để giảm lưu trữ. Đầu ra: hai hàng phân tích bên chịu ảnh hưởng, nguy cơ và điều kiện chuyển đổi; không tự coi lợi ích lưu trữ là bằng chứng chấp thuận.
5. **Soạn ADR thay thế.** Đầu vào: ADR-007 đang Accepted; worker có thể dừng 10 phút, chưa có dữ kiện tăng tải mới nhưng có đề xuất thay worker đọc PostgreSQL bằng cơ chế phân phối khác. Đầu ra: ADR ở trạng thái phù hợp, có bối cảnh, ít nhất hai phương án, quyết định hiện tại, dữ kiện còn thiếu, hệ quả và liên kết H-03/H-04 cùng điều kiện xem xét lại. Không tự bịa số đo để chấp nhận đề xuất.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Hai yêu cầu ngoài schema:** phân quyền phải bảo đảm hai tài khoản dùng cùng chuỗi khóa không khôi phục chéo dữ liệu, đối chiếu C11; tính nguyên tử phải rollback cả phiếu/outbox/kết quả chống trùng khi lỗi trước commit, đối chiếu C05. JSON hợp lệ chỉ mô tả hình dạng dữ liệu, không chứng minh quyền truy cập hay giao dịch. Có thể bổ sung ví dụ chuẩn hóa Unicode trước so sánh khóa hoặc giữ kết quả đủ 24 giờ, nhưng vẫn phải nêu cách kiểm chứng hành vi.
2. **Trang H-04 cần đủ các cam kết sau:** chủ sở hữu API và xử lý nền cùng duyệt; loại `ticket.created.v1`; mọi trường đề nêu bắt buộc, không null. ID là chuỗi không rỗng; `occurred_at` là lúc tạo phiếu theo UTC; tiêu đề là bản chụp sau chuẩn hóa dài 1–120 ký tự. Chỉ nhận sự kiện đã commit; giữ `event_id` qua lần nhận lại; ghi thông báo/dấu xử lý và hoàn tất outbox nguyên tử. Lỗi tạm thời có tối đa 5 lần thử tự động trong một đợt; hết lượt giữ việc để xử lý thủ công. Thiếu trường, sai kiểu hoặc loại chưa hỗ trợ phải cách ly; trường bổ sung chưa hiểu được bỏ qua. Gắn C07, C08, C10. Những mục này giữ đủ cả dữ liệu, hành vi lỗi và tương thích, thay vì chỉ sao chép JSON.
3. **Bảng trạng thái hợp lệ:**

   | Thời điểm | Bản ghi bền vững của thao tác này | CLI và việc gọi lại |
   | --- | --- | --- |
   | Trước commit | Chưa có bộ ba được xác nhận bền vững; thay đổi chưa commit không phải thành công | Chưa được báo thành công; giữ khóa ban đầu nếu chưa biết kết quả |
   | Sau rollback đã xác định | Không giữ riêng phiếu, outbox hay kết quả thành công | Không báo 201; nếu nguyên nhân cho phép thử lại thì vẫn dùng khóa/nội dung ban đầu trong chính sách H-01 |
   | Sau commit nhưng mất response | Có đủ cả ba bản ghi, dù CLI chưa nhận được kết quả | CLI báo chưa xác định; thử lại đúng khóa `demo_key_00000001` trong cửa sổ để khôi phục snapshot |

   Gọi lại đúng khóa đối chiếu kết quả đã lưu, không tạo bộ thẻ mới; timeout tự nó không chứng minh rollback.
4. **Hai thay đổi cần đánh giá độc lập:** bỏ tài khoản ảnh hưởng producer và worker, có thể phá định tuyến và ranh giới dữ liệu; cần hợp đồng mới có ngữ cảnh tài khoản thay thế được duyệt, kiểm tra consumer và kế hoạch cùng tồn tại trước khi bỏ trường. Rút thời hạn khóa ảnh hưởng CLI/API/kho kết quả, phá giả định thử lại trong 24 giờ và tăng nguy cơ tạo trùng; cần cập nhật hợp đồng, thông báo và chuyển đổi có kiểm soát, không áp thời hạn ngắn lên khóa còn được cam kết 24 giờ. Chỉ sửa provider không bảo vệ được bên dùng cũ.
5. **ADR thay thế mẫu ở mức quyết định:** trạng thái `Proposed`, tham chiếu ADR-007/H-03/H-04; bối cảnh giữ yêu cầu không mất việc đã xác nhận và worker có thể dừng 10 phút. Phương án A giữ outbox/worker hiện tại, có chi phí quản lý tồn đọng nhưng chưa cần hạ tầng mới; phương án B phân phối qua cơ chế khác, cần đánh giá độ bền, chống trùng, năng lực vận hành và chuyển đổi việc tồn. Quyết định hiện tại là chưa thay ADR-007. Cần dữ liệu tồn đọng, độ trễ, tải, yêu cầu bên dùng, chi phí và kế hoạch chuyển đổi/quay lui trước khi duyệt. Điều kiện xem xét lại là tải đo được vượt năng lực hoặc có nhu cầu consumer mới. “Công nghệ mới hơn” chưa đủ để chấp nhận một quyết định có chi phí và rủi ro chưa biết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sơ đồ thành phần không thay thế ADR dù đã chỉ rõ tất cả mũi tên phụ thuộc?
2. HTTP 201 ở H-01 có chứng minh thông báo đã xuất hiện trong hộp thư nội bộ không? Vì sao?
3. Việc request cấm trường lạ nhưng response cho phép trường mới có mâu thuẫn không?
4. `Protocol` và type hint Python có tự bảo đảm JSON hợp lệ và commit nguyên tử không?
5. Khác biệt giữa phiên bản OpenAPI `3.1.1`, `info.version: 1.0.0` và bản ứng dụng `1.4.0` là gì?
6. Điều gì có thể xảy ra khi quay lui mã producer sau khi nó đã tạo sự kiện v2 mà consumer cũ không hiểu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Sơ đồ mô tả thành phần và quan hệ hiện tại; ADR lưu bối cảnh, phương án đã loại và đánh đổi. Không có ADR, người tiếp nhận không biết cái giá của việc đảo quyết định dù nhìn rõ cấu trúc.
2. Không. 201 chỉ xác nhận phiếu, ý định tạo thông báo và kết quả chống trùng đã commit; worker còn phải hoàn tất giao dịch riêng nên thông báo có thể chậm hoặc lỗi.
3. Không. Đây là hai chiều dữ liệu khác nhau: API từ chối request ngoài cam kết, trong khi CLI đã cam kết bỏ qua trường response chưa biết. Tính tương thích chỉ có nếu bên dùng thật sự tuân thủ chính sách đó.
4. Không. Chúng hỗ trợ mô tả và kiểm tra kiểu, không thay xác thực dữ liệu lúc chạy hay ràng buộc/giao dịch cơ sở dữ liệu. Kể cả `runtime_checkable` cũng không kiểm chứng đầy đủ chữ ký kiểu.
5. `3.1.1` là phiên bản ngôn ngữ đặc tả; `1.0.0` là phiên bản hợp đồng HTTP nhóm đặt; `1.4.0` là phiên bản phát hành ứng dụng. Chúng phục vụ mục đích khác nhau nên không buộc tăng cùng nhau.
6. Sự kiện v2 đã lưu không biến mất khi quay lui mã. Consumer cũ có thể cách ly sự kiện chưa hỗ trợ, làm việc tồn đọng; kế hoạch quay lui phải xét dữ liệu đã sinh và duy trì khả năng xử lý, không chỉ đảo artifact.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ADR ghi bối cảnh, phương án đã loại, quyết định, hệ quả và điều kiện xem xét lại.
- [ ] Trạng thái Accepted được tách khỏi trạng thái triển khai và bằng chứng kiểm chứng; phần chưa chạy được ghi rõ.
- [ ] H-01–H-04 có bên cung cấp, bên dùng, chủ duyệt và phiên bản áp dụng.
- [ ] H-01 ghi đủ chuẩn hóa tiêu đề, trường bắt buộc, null, trường thêm và nguồn tài khoản xác thực.
- [ ] Phạm vi khóa chống trùng, cửa sổ 24 giờ và hành vi khi đồng thời/khác nội dung được ghi rõ.
- [ ] Bảng lỗi chỉ rõ mã ổn định, lỗi nào được thử lại, ngân sách và cách báo kết quả chưa xác định sau timeout.
- [ ] H-03 chỉ rõ chủ giao dịch và bảo đảm phiếu, outbox, snapshot chống trùng cùng commit hoặc rollback.
- [ ] H-04 ghi `event_id` ổn định, ghi hiệu ứng nguyên tử, nhận lại, hết lượt thử và cách ly sự kiện sai schema.
- [ ] Thay đổi trường, enum, ngữ nghĩa và thời hạn được đối chiếu với consumer cũ, việc tồn đọng và kế hoạch quay lui.
- [ ] Hồ sơ bàn giao gắn artifact với snapshot hợp đồng và ca C01–C12; không dùng ca thiết kế như kết quả đã đạt.
- [ ] Payload, fixture và lỗi mẫu chỉ chứa dữ liệu tổng hợp, không có token thật, stack trace hay dữ liệu riêng tư.

## 13. Tóm tắt để sử dụng khi bàn giao

ADR lưu **bối cảnh và lý do** của quyết định; hợp đồng lưu **nghĩa vụ quan sát được** giữa các thành phần. Hai loại tài liệu cần nối với nhau nhưng không thay thế nhau. Với ứng dụng Python có CLI, API, cơ sở dữ liệu và worker, hãy theo từng ranh giới, ghi cả đường thành công lẫn lỗi, và phân biệt điều được thiết kế với điều đã có bằng chứng.

Một người mới đọc bộ bàn giao phải tìm được: quyết định đang có hiệu lực, hợp đồng ứng với bản phát hành nào, dữ liệu thuộc bên nào, phản ứng khi timeout hoặc nhận lặp, và ai có trách nhiệm duyệt thay đổi. Nếu còn phải hỏi tác giả cũ để biết “thử lại có tạo trùng không”, tài liệu chưa mô tả đủ ranh giới quan trọng đó.

## Tài liệu tham khảo

- [Michael Nygard: Documenting Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions). Tra cứu cách ghi quyết định kiến trúc theo bối cảnh, trạng thái và hệ quả, làm cơ sở xây dựng ADR.
- [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html). Tra cứu mô tả HTTP operation, tham số, response và Schema Object để đối chiếu H-01.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2). Tra cứu ý nghĩa idempotent và giới hạn suy luận về việc tự thử lại một POST.
- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html). Tra cứu cấu trúc lỗi `application/problem+json` và trường mở rộng cho hợp đồng lỗi ổn định.
- [PostgreSQL 17: Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html). Tra cứu commit, rollback và phạm vi tính nguyên tử làm nền cho H-03 và ADR-007.
- [Python 3.12: typing.Protocol](https://docs.python.org/3.12/library/typing.html#typing.Protocol). Tra cứu mô tả giao diện bằng protocol và phân biệt hợp đồng kiểu với bảo đảm hành vi lúc chạy.
