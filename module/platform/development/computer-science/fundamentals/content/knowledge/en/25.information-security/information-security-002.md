# Mô hình đe dọa, bề mặt tấn công và ranh giới tin cậy

> **Chương:** An toàn thông tin  
> **Định hướng:** Học cách suy nghĩ có hệ thống về điều gì cần bảo vệ, ai có khả năng tác động, dữ liệu đi qua những đâu, và tại điểm nào hệ thống phải kiểm tra thay vì tin tưởng. Bài viết nối tư duy mô hình hóa với lập trình, hệ điều hành, mạng, cơ sở dữ liệu và thiết kế dịch vụ.

Giả sử một ứng dụng thư viện cho phép người dùng tra cứu sách, tạo phiếu mượn và xem lịch sử của mình. Nhóm phát triển bật HTTPS, thêm trang đăng nhập rồi kết luận: “Ứng dụng đã an toàn.” Tuy nhiên, một thành viên có thể sửa `loan_id` trong URL để thử đọc phiếu của người khác; dịch vụ tạo ảnh bìa có thể nhận URL dẫn đến tài nguyên nội bộ; hoặc một token xuất hiện trong log rồi bị nhân viên không có quyền xem được.

Không vấn đề nào được giải quyết chỉ bằng câu “đã dùng HTTPS”. Muốn chủ động tìm những rủi ro như vậy, ta cần **mô hình đe dọa** (*threat modeling*), bản đồ **bề mặt tấn công** (*attack surface*) và danh sách **ranh giới tin cậy** (*trust boundaries*).

**Mô hình đe dọa không phải việc tưởng tượng mọi kịch bản đáng sợ.** Đó là quá trình có cấu trúc để trả lời: Hệ thống làm gì? Điều gì có thể đi sai theo mô hình đối thủ được xác định? Biện pháp nào đang bảo vệ? Còn thiếu gì? Làm sao kiểm chứng và cập nhật mô hình?

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **tài sản cần bảo vệ, đối tượng tấn công, nguồn đe dọa, điểm yếu, khai thác, hậu quả và rủi ro**.
2. Giải thích tính bí mật, toàn vẹn, sẵn sàng (**CIA**) và các yêu cầu như xác thực, phân quyền, khả năng truy vết, quyền riêng tư.
3. Vẽ **sơ đồ luồng dữ liệu (DFD)** gồm tác nhân, tiến trình, kho dữ liệu và các luồng trao đổi.
4. Đánh dấu **ranh giới tin cậy** dựa trên quyền kiểm soát, danh tính, mức tin cậy dữ liệu và phạm vi quản trị, không chỉ theo địa chỉ IP.
5. Liệt kê **bề mặt tấn công** từ API, biểu mẫu, file upload, webhook, queue, database, tài khoản vận hành đến chuỗi cung ứng.
6. Sử dụng **STRIDE** như một phương pháp gợi câu hỏi đe dọa, không coi các chữ cái là kết luận tự động.
7. Viết kịch bản theo cấu trúc **tác nhân → khả năng/đường vào → điểm yếu → tác động lên tài sản → biện pháp kiểm soát**.
8. Đánh giá và ưu tiên rủi ro theo mức tác động, khả năng xảy ra, mức phơi lộ và khả năng phát hiện, nêu rõ giả định.
9. Phân biệt những biện pháp **ngăn ngừa, phát hiện, giảm thiểu và phục hồi**.
10. Nhận biết lỗi thường gặp ở điểm vượt ranh giới như **BOLA/IDOR, injection, CSRF, SSRF, lộ bí mật, phân quyền dữ liệu sai và tin nhầm proxy header**.
11. Hiểu defense in depth, least privilege, fail-safe defaults, phân tách trách nhiệm và lý do “nội bộ” không đồng nghĩa “đáng tin”.
12. Áp dụng mô hình đe dọa vào một hệ thống thư viện nhiều dịch vụ và lập kế hoạch kiểm thử/phản ứng dựa trên rủi ro.
13. Cập nhật mô hình khi thêm chức năng, thay topology, đổi nhà cung cấp, thay chính sách hay xuất hiện một giả định sai.

## 2. Ba khái niệm trung tâm

| Khái niệm | Câu hỏi chính | Ví dụ trong hệ thống thư viện |
| --- | --- | --- |
| **Threat model** | Điều gì cần bảo vệ, khỏi những tình huống nào, với giả định nào? | “Thành viên A không được đọc phiếu của B dù đoán được ID.” |
| **Attack surface** | Những điểm nào kẻ tấn công có thể đưa tác động hoặc dữ liệu vào? | Endpoint `GET /loans/{id}`, file upload, đăng nhập, webhook, quyền DB. |
| **Trust boundary** | Dữ liệu/quyền từ miền nào sang miền nào và phải xác minh điều gì? | Browser → API; API → DB; service → storage; người vận hành → production. |

Ba khái niệm **liên quan nhưng không đồng nghĩa**. Danh sách endpoint chỉ là một phần attack surface; một đường vẽ trust boundary không tự cho biết lỗ hổng; threat model tốt cần kết nối tất cả với tài sản, đối thủ, giả định và kiểm soát.

### 2.1. Một ví dụ ngắn

Một request:

```http
GET /api/v1/loans/LN-104 HTTP/1.1
Host: library.example.com
Authorization: Bearer <access-token>
```

Ở đây:

- **Tài sản:** thông tin phiếu mượn của thành viên.
- **Bề mặt tấn công:** API đọc phiếu và mọi đầu vào ảnh hưởng kết quả.
- **Ranh giới:** client không tin cậy gửi request vào API có quyền đọc dữ liệu.
- **Đe dọa:** caller đã đăng nhập nhưng thử đọc phiếu của người khác.
- **Kiểm soát:** server xác minh danh tính và quyền đối với **chính phiếu LN-104** tại nguồn dữ liệu có thẩm quyền.
- **Kiểm chứng:** thử cùng một endpoint với người sở hữu và người không sở hữu; kết quả không tiết lộ dữ liệu ngoài quyền.

Chỉ kiểm tra “có token hay không” **không giải quyết** câu hỏi quyền đối với một tài nguyên cụ thể.

## 3. Từ an toàn thông tin tới tài sản và mục tiêu bảo vệ

Không thể bảo vệ “mọi thứ” với một định nghĩa trừu tượng. Trước tiên hãy nêu **tài sản** (*assets*) và điều kiện chúng cần giữ.

### 3.1. Bộ ba CIA

| Mục tiêu | Ý nghĩa | Ví dụ cần bảo vệ |
| --- | --- | --- |
| **Confidentiality — bí mật** | Thông tin chỉ đến những chủ thể được phép. | Lịch sử mượn sách, email thành viên, token truy cập. |
| **Integrity — toàn vẹn** | Dữ liệu và trạng thái chỉ thay đổi theo quy tắc hợp lệ. | Tồn kho không âm, phiếu mượn thuộc đúng người, log không bị sửa trái quyền. |
| **Availability — sẵn sàng** | Dịch vụ và dữ liệu có thể được dùng khi cần theo mức cam kết. | API tiếp nhận được yêu cầu, DB có đường phục hồi sau lỗi. |

### 3.2. Các thuộc tính liên quan

- **Authentication:** xác minh ai/đối tượng dịch vụ nào đang gọi.
- **Authorization:** kiểm tra quyền được làm gì đối với tài nguyên nào.
- **Accountability và auditability:** có thể liên hệ những hành động quan trọng với chủ thể theo chính sách và bằng chứng đáng tin.
- **Privacy:** giới hạn thu thập, sử dụng, chia sẻ và lưu giữ thông tin cá nhân theo mục đích hợp lệ.
- **Safety và resilience:** giảm tác hại khi bị lỗi hoặc tấn công, giữ đường phục hồi phù hợp.

**Mã hóa không thay thế phân quyền**: một API có thể dùng TLS hoàn hảo nhưng vẫn trả thông tin thành viên B cho tài khoản A do lỗi xử lý quyền.

### 3.3. Tài sản không chỉ là dữ liệu

Danh mục tài sản có thể gồm:

1. Dữ liệu nghiệp vụ: phiếu mượn, danh mục, trạng thái tồn kho.
2. Thông tin cá nhân: tên, email, số điện thoại và lịch sử.
3. Danh tính và thông tin bí mật: mật khẩu đã băm, secret, token, khóa mã hóa.
4. Khả năng điều khiển: quyền admin, quyền deploy, quyền sửa schema/backup.
5. Hạ tầng: dịch vụ, DB, message broker, DNS, object storage, CI/CD.
6. Tính chính xác của quyết định: xác minh đủ điều kiện mượn, ngăn mượn quá số bản.
7. Năng lực phục vụ: quota, connection pool, workers, ngân sách vận hành.
8. Bằng chứng: audit logs, kết quả đối soát, file backup và khóa khôi phục.

### 3.4. Chọn mức quan trọng của tài sản

Một ảnh bìa công khai bị lộ có thể có tác động nhỏ; một token admin bị lộ có thể ảnh hưởng nhiều dịch vụ. Cùng là “một chuỗi byte”, giá trị bảo vệ **khác nhau** vì quyền và hậu quả khác.

Tránh xếp mọi tài sản vào mức “Critical” không có căn cứ; điều đó làm mất khả năng ưu tiên biện pháp.

## 4. Phân biệt threat, vulnerability, attack, impact và risk

Đây là nhóm từ dễ bị dùng thay thế sai.

| Thuật ngữ | Nghĩa trong phân tích | Ví dụ |
| --- | --- | --- |
| **Threat source/actor** | Chủ thể hoặc điều kiện có thể gây hại. | Người dùng ác ý, tài khoản bị chiếm quyền, thành phần có lỗi. |
| **Threat scenario** | Cách sự kiện bất lợi có thể xảy ra. | Người đã đăng nhập thử đọc phiếu không thuộc mình. |
| **Vulnerability** | Điểm yếu khiến một tình huống có thể gây hại. | Handler truy vấn phiếu theo ID mà không kiểm tra owner. |
| **Attack / abuse** | Hành động khai thác hoặc lạm dụng theo khả năng chủ thể. | Gửi request đọc tài nguyên ngoài quyền. |
| **Impact** | Hậu quả nếu tình huống xảy ra. | Tiết lộ thông tin riêng tư. |
| **Risk** | Đánh giá khả năng và hậu quả theo bối cảnh. | Ưu tiên sửa lỗi phân quyền vì mức phơi lộ/tác động cao. |
| **Control / mitigation** | Biện pháp giảm xác suất hoặc tác động. | Kiểm tra quyền ở API và truy vấn DB; audit, test âm tính. |

**Một threat không bắt buộc là một lỗ hổng đã được xác nhận.** Threat modeling thường diễn ra trước khi có mã nguồn hoàn chỉnh; nó phát hiện câu hỏi cần giải quyết, sau đó kiểm thử và kiểm tra code mới xác định thực trạng.

### 4.1. Nói cụ thể hơn “API không an toàn”

Câu mơ hồ:

> “API có thể bị hack.”

Câu có thể hành động:

> “Một người đã đăng nhập có thể thay `loan_id` trong request đọc phiếu; nếu server chỉ kiểm tra token mà không kiểm tra owner của phiếu, dữ liệu mượn sách của thành viên khác có thể bị lộ. Cần kiểm tra tài nguyên trong phạm vi danh tính caller và thêm kiểm thử truy cập chéo.”

### 4.2. Không phải mọi thất bại là hành vi ác ý

Một nhân viên deploy sai quyền object storage, một developer vô tình ghi token vào log, hoặc một hệ thống phụ bị hỏng đều có thể gây thiệt hại. Mô hình đe dọa nên xét **lỗi vận hành và hành động không cố ý** khi chúng thuộc phạm vi phân tích.

## 5. Xác định hệ thống và phạm vi mô hình

Một mô hình thiếu phạm vi dễ trở thành danh sách nỗi lo vô hạn; một mô hình phạm vi quá hẹp sẽ bỏ qua điểm nguy hiểm ở bên ngoài API.

### 5.1. Những thông tin tối thiểu

Viết một bản mô tả ngắn:

```text
Hệ thống: API thư viện, phiên bản kiến trúc dự kiến
Người dùng: thành viên, nhân viên thư viện, quản trị viên
Chức năng: tra cứu sách, tạo phiếu, xem/đóng phiếu, tải ảnh
Thành phần: browser, API, DB, object store, notification worker
Môi trường: production + hạ tầng vận hành liên quan
Dữ liệu nhạy cảm: ID người dùng, email, lịch sử, credentials
Điều kiện thành công: mỗi người chỉ xem dữ liệu được phép;
  tồn kho không âm; phiếu đã xác nhận tồn tại qua restart
Ngoài phạm vi ở vòng đầu: thiết bị cá nhân của mọi thành viên,
  hạ tầng vật lý nhà cung cấp, trừ các giả định được ghi rõ
```

“Ngoài phạm vi” không có nghĩa rủi ro biến mất. Nó chỉ minh bạch **điều gì chưa được đánh giá** và khi nào cần mở rộng mô hình.

### 5.2. Ghi giả định có thể kiểm chứng

Ví dụ:

- “Mọi request tới Loan API đi qua gateway có chính sách rate limit.”
- “DB không được kết nối trực tiếp từ Internet công cộng.”
- “Backend chỉ tin header identity từ gateway được quản lý.”
- “Phiếu mượn được commit trước khi API trả thành công.”

Mỗi giả định nên có một cách kiểm chứng: cấu hình network, integration test, kiểm tra IAM, test transaction hoặc quan sát triển khai.

### 5.3. Ghi phiên bản và sự kiện làm mô hình lỗi thời

Mô hình cần cập nhật khi:

- Thêm endpoint hoặc loại tài khoản.
- Chuyển sang service phụ/nhà cung cấp khác.
- Đổi mô hình auth/token.
- Thêm message broker hoặc file upload.
- Thay database, storage, networking, CDN hay quy tắc backup.
- Phát hiện trust boundary trước đây chưa được xem xét.

Mô hình đe dọa là **tài liệu sống gắn với kiến trúc**, không phải checklist ký một lần rồi bỏ.

## 6. Các tác nhân và khả năng: “đối thủ” nào đang được xét?

Một threat actor được mô tả có ích khi biết **nó kiểm soát được gì**, không chỉ gắn nhãn “hacker”.

### 6.1. Các nhóm tác nhân

| Tác nhân | Những khả năng có thể xét | Điều không nên tự cho |
| --- | --- | --- |
| Khách chưa đăng nhập | Gửi HTTP request công khai, thay input và tốc độ gửi trong giới hạn khả năng. | Không mặc định có token admin. |
| Thành viên đăng nhập | Có token của chính mình, truy cập chức năng người dùng, thay ID/path/body. | Không mặc định có quyền xem thành viên khác. |
| Nhân viên vận hành | Có một số quyền backend/tool theo vai trò. | Không mặc định có toàn quyền DB và bí mật. |
| Tài khoản service bị lộ | Có credentials/quyền mà tài khoản ấy đang được cấp. | Không mặc định có root trên mọi host. |
| Thành phần bên thứ ba | Có thể gửi webhook, file, thông điệp hoặc response theo contract. | Không được tin payload chỉ vì kết nối thành công. |
| Lỗi cấu hình/tác vụ tự động | Có thể xóa, công khai, hoặc ghi sai dữ liệu trong quyền đã cấp. | Không phải mọi sự cố đều do người có ác ý. |

### 6.2. Khả năng và mục tiêu khác nhau

Hai người cùng có quyền gọi endpoint công khai nhưng có mục tiêu khác nhau; một người muốn xem dữ liệu ngoài quyền, người khác muốn làm dịch vụ quá tải. Mỗi tình huống dẫn đến kiểm soát khác nhau: **authorization** cho truy cập dữ liệu, **bounded resources** cho tình huống cạn tài nguyên.

### 6.3. Không cần tưởng tượng đối thủ toàn năng

Nếu giả định đối thủ đã có quyền root của mọi máy, nắm mọi private key và sửa được mọi backup, sẽ khó phân biệt những biện pháp có ích ở mức kiến trúc bình thường. Hãy đặt **khả năng hợp lý theo bề mặt phơi lộ** và ghi rõ khi phân tích các tác nhân mạnh hơn.

## 7. Sơ đồ luồng dữ liệu (DFD) để hiểu hệ thống trước khi đánh giá

**Data Flow Diagram (DFD)** mô tả dữ liệu đi từ đâu, qua bộ phận xử lý nào, được lưu ở đâu và đi ra ngoài theo đường nào.

Một mô hình sơ bộ thường có:

- **External entity (tác nhân ngoài):** trình duyệt, dịch vụ đối tác, người vận hành.
- **Process (tiến trình xử lý):** API gateway, Loan service, Notification worker.
- **Data store (kho dữ liệu):** bảng phiếu mượn, object storage, hàng đợi thông điệp.
- **Data flow (luồng):** request, response, record, event, file hoặc tín hiệu điều khiển.

### 7.1. DFD cho hệ thống thư viện

```mermaid
flowchart LR
    U["Thành viên qua trình duyệt"] -->|"F1: HTTPS request"| G["P1: Gateway / API"]
    G -->|"F2: request kèm identity context"| L["P2: Loan service"]
    L -->|"F3: query / transaction"| DB[("D1: Loan database")]
    L -->|"F4: tra cứu sách"| C["P3: Catalog service"]
    C -->|"F5: truy cập ảnh/metadata"| OS[("D2: Object storage")]
    L -->|"F6: event sau commit"| Q[("D3: Broker / outbox")]
    Q -->|"F7: thông báo"| N["P4: Notification worker"]
    N -->|"F8: API gửi thông báo"| E["Dịch vụ email ngoài"]
```

Các ký hiệu P, D và F chỉ là nhãn để tham chiếu trong phân tích, không phải cú pháp bắt buộc cho mọi DFD.

### 7.2. Tên luồng phải có dữ liệu cụ thể

Viết “API ↔ DB” là chưa đủ. Cần hỏi:

| Luồng | Dữ liệu đáng chú ý | Yêu cầu bảo vệ |
| --- | --- | --- |
| F1 | Session cookie/token, ID sách, yêu cầu đọc phiếu. | TLS, auth, giới hạn input, CSRF khi phù hợp. |
| F2 | Identity context, request ID và payload nghiệp vụ. | Chỉ tin các trường đã được xác minh tại biên phù hợp. |
| F3 | Phiếu mượn, trạng thái và truy vấn. | Quyền DB tối thiểu, transaction, audit và protection at rest. |
| F4 | ID sách, thông tin tồn kho. | Đảm bảo response đến từ nguồn đúng và dữ liệu đủ mới. |
| F5 | Object key, bytes ảnh. | Quyền object, giới hạn loại/kích cỡ, không lộ bucket riêng. |
| F6–F7 | Event ID, loan ID, thông tin thông báo. | Xử lý trùng, xác thực producer/consumer, retention. |
| F8 | Địa chỉ email và nội dung theo policy. | Bảo vệ dữ liệu, hạn chế lộ token và quản lý nhà cung cấp. |

### 7.3. DFD không phải sơ đồ triển khai chi tiết

DFD nói về **dữ liệu và xử lý**, còn deployment diagram chỉ host, zone, container và hạ tầng. Nên dùng cả hai khi cần xác định điểm kiểm soát network/IAM nhưng không nhồi mọi thông tin hạ tầng vào một hình.

### 7.4. Đường phản hồi cũng quan trọng

Một request đã được kiểm tra đầu vào không đảm bảo response không lộ dữ liệu. Phải đánh giá cả:

- Response body.
- Error message.
- HTTP headers và cache policy.
- Logs/traces/metrics phát sinh.
- Download URL và redirect.

Ví dụ API trả 403 đúng nhưng ghi toàn bộ hồ sơ của người bị từ chối vào log không được bảo vệ vẫn gây rủi ro bí mật.

## 8. Ranh giới tin cậy: nơi giả định về dữ liệu và quyền thay đổi

**Trust boundary** là ranh giới giữa hai vùng/đối tượng có **mức tin cậy, quyền kiểm soát hoặc chính sách xác thực khác nhau**. Khi dữ liệu hoặc hành động đi qua ranh giới ấy, hệ thống cần một cơ chế kiểm tra tương ứng.

### 8.1. Ví dụ phân chia vùng

```text
┌────────────────────────────────────────────────────────────┐
│ Zone A — Thiết bị/ngữ cảnh người dùng                       │
│   Browser, cookie storage, input người dùng                │
└─────────────────────────┬──────────────────────────────────┘
                          │ B1 — qua mạng công cộng
┌─────────────────────────▼──────────────────────────────────┐
│ Zone B — Edge / Gateway                                    │
│   TLS termination, routing, rate limit, auth theo cấu hình │
└─────────────────────────┬──────────────────────────────────┘
                          │ B2 — gateway → application service
┌─────────────────────────▼──────────────────────────────────┐
│ Zone C — Các service ứng dụng                               │
│   Loan service, Catalog service, Notification worker       │
└──────────────┬────────────────────────────┬────────────────┘
               │ B3 — service → DB          │ B4 — tới bên ngoài
┌──────────────▼─────────────────┐  ┌───────▼─────────────────┐
│ Zone D — Dữ liệu có quyền riêng│  │ Zone E — Email provider  │
│   DB, object store, secrets    │  │ và đối tác ngoài        │
└────────────────────────────────┘  └─────────────────────────┘
```

Sơ đồ chỉ là **phân vùng logic**. Một VPC hoặc Kubernetes cluster vẫn có thể chứa nhiều trust boundaries; hai process trong cùng node không tự nhiên có cùng quyền.

### 8.2. Những điều phải hỏi khi vượt biên

1. **Ai là caller?** Danh tính được xác minh ở đâu?
2. **Dữ liệu nào đi qua?** Có trường nào do bên ngoài điều khiển?
3. **Caller được làm gì?** Quyền theo vai trò, đối tượng, trạng thái và tenant?
4. **Kênh có được bảo vệ không?** TLS, service identity, network segmentation?
5. **Có kiểm tra nội dung không?** Schema, encoding, kích thước, business invariant?
6. **Có khả năng replay/trùng không?** Idempotency, nonce, timestamp theo giao thức?
7. **Nếu lỗi thì sao?** Fail closed/open theo policy, rollback/compensate và audit?
8. **Đầu ra có thể lộ gì?** Error body, log, cache, redirect và metadata?

### 8.3. B1: Browser → Gateway

Browser là môi trường người dùng có thể điều khiển:

- Có thể sửa URL, query string, payload JSON và một số headers.
- Có thể phát lại request.
- Có thể dùng client khác thay trình duyệt.
- Có thể cố truy cập ID không thuộc mình.

Vì vậy validate trong JavaScript UI chỉ cải thiện trải nghiệm; **server phải kiểm tra lại** các điều kiện cần cho an toàn và nghiệp vụ.

### 8.4. B2: Gateway → Loan service

Gateway có thể kiểm tra token và tạo user context. Loan service phải biết **vì sao context ấy đáng tin**: kênh được xác thực, proxy được phép, header từ client đã bị loại hoặc thay thế đúng, và chính sách phù hợp.

Nếu client có thể kết nối trực tiếp tới Loan service rồi tự gửi `X-User-Id: admin`, việc “gateway đã xác thực” không bảo vệ đường bypass này.

### 8.5. B3: Service → Database

Loan service thường có credentials cho phép đọc/ghi một tập bảng. Đây là ranh giới quyền lực quan trọng:

- Truy vấn cần parameter binding.
- Tài khoản DB chỉ có những quyền cần thiết.
- Bản ghi được chọn và cập nhật theo user/tenant và invariant phù hợp.
- Transaction bảo vệ các bước liên quan.
- Mọi secret/connection string được quản lý và rotate theo policy.

### 8.6. B4: Service → Đối tác bên ngoài

Gửi email/webhook hay gọi API nhà cung cấp khiến dữ liệu vượt khỏi môi trường do tổ chức trực tiếp quản lý. Cần kiểm soát mục đích chia sẻ, dữ liệu gửi, quyền nhà cung cấp, TLS, secret, retry, rate limit, logs và xử lý sự cố.

### 8.7. Ranh giới không chỉ là một dây mạng

Ví dụ khác:

- Ứng dụng đọc file upload từ người dùng rồi parse.
- Một plugin do bên thứ ba cung cấp được nạp trong process có quyền cao.
- Một workflow CI nhận pull request từ contributor chưa được tin cậy.
- Một process đọc cấu hình/secret từ environment.
- Một employee được nâng quyền tạm để sửa production.

Đây đều có thể là **trust boundary** ngay cả khi dữ liệu không đi qua Internet công cộng.

### 8.8. Trust boundary không nhất thiết là tường tuyệt đối

Phân vùng network, sandbox hoặc RBAC giảm khả năng tác động, nhưng không chứng minh ranh giới không thể bị vượt qua. Mô hình cần ghi rõ **kiểm soát nào được giả định**, cách kiểm tra và mức rủi ro còn lại.

## 9. Bề mặt tấn công: nhìn từ những gì có thể bị tác động

**Attack surface** gồm những điểm có thể nhận đầu vào, hành động, dữ liệu hoặc tương tác từ các chủ thể theo khả năng của họ; bao gồm cả các đường gián tiếp qua dependency và hoạt động quản trị.

### 9.1. Bề mặt tấn công bên ngoài

- Endpoint HTTP/HTTPS công khai.
- Form đăng nhập, khôi phục tài khoản, upload.
- URL redirect, callback, webhook receiver.
- DNS/TLS/proxy configuration.
- Tài liệu API và endpoint chưa được bảo vệ.
- Đường tải file/object public.

### 9.2. Bề mặt bên trong

- Internal RPC/HTTP APIs.
- Database user và câu SQL được ứng dụng sinh.
- Message queue topics/consumer handlers.
- Cache, search index và job scheduler.
- Admin dashboard, metrics/debug endpoint.
- File system, Unix socket, IPC và secrets mount.

### 9.3. Bề mặt phát triển và triển khai

- Source repository và quyền merge.
- CI/CD pipelines, build runners, artifact registry.
- Dependencies, package manager, images/container base.
- Infrastructure-as-code và quyền triển khai.
- Secrets trong environment, log hoặc workflow.
- Backup/restore tooling và tài khoản vận hành.

Một dịch vụ không công khai TCP port trên Internet vẫn có thể bị tác động qua **dependency đã bị xâm nhập, webhook, file hoặc tài khoản có quyền**.

### 9.4. Entry point khác toàn bộ attack path

Endpoint `POST /upload` là **điểm vào**. Nhưng kịch bản có thể đi:

```text
Upload file -> parser -> object storage -> public download -> user browser
```

Thiếu kiểm soát ở bất kỳ bước nào có thể tạo hậu quả ngoài chính handler upload. Mô hình hóa nên theo **đường dữ liệu đi tiếp**, không dừng ở cổng HTTP.

### 9.5. Giảm số endpoint không tự loại bỏ mọi rủi ro

Gộp mười thao tác vào một endpoint `POST /execute` không làm mất mười loại quyền và side effects. Điều quan trọng là **khả năng nào được phơi lộ và kiểm soát ra sao**, không phải chỉ đếm URL.

### 9.6. Bảng inventory bề mặt tấn công

| Điểm có thể tác động | Ai có thể chạm tới? | Dữ liệu/quyền liên quan | Kiểm soát dự kiến |
| --- | --- | --- | --- |
| `POST /login` | Người chưa xác thực. | Credentials, session. | Chống lộ thông tin, giới hạn thử, auth/monitoring. |
| `GET /loans/{id}` | Thành viên có token. | Lịch sử phiếu. | BOLA/object-level authorization. |
| `POST /upload-cover` | Nhân viên được cấp quyền. | File, storage, parser. | Loại/kích cỡ, quét theo policy, xử lý tách biệt, quyền object. |
| `POST /webhooks/provider` | Đối tác gửi callback. | Sự kiện và trạng thái đơn. | Xác thực chữ ký/identity, chống replay, dedup. |
| Internal member API | Một số services. | Hồ sơ thành viên. | Service auth, authz, network policy, schema. |
| DB connection | Loan service, admin jobs. | Toàn bộ record có quyền. | Least-privilege DB role, audit, credential rotation. |
| CI deploy workflow | Người có quyền đóng góp/chạy build. | Artifact và production access. | Review, tách quyền, secrets boundary, provenance. |
| Backup storage | Backup service, người phục hồi. | Bản sao dữ liệu nhạy cảm. | Encryption/key management, immutability/policy, access review. |

### 9.7. Bề mặt có thể thay đổi theo thời gian

Một route debug được bật tạm, một bucket bị chuyển sang public, hoặc một internal API được đưa qua ingress mới đều làm thay đổi attack surface. Cần có **asset/endpoint inventory và change review**, không thể chỉ rà soát một lần vào ngày ra mắt.

## 10. Dòng dữ liệu và “taint”: thứ gì chưa đáng tin?

Một trường nhập từ client là **dữ liệu do caller điều khiển** cho đến khi được kiểm tra theo mục đích sử dụng. Điều này đúng dù dữ liệu là:

- Chuỗi `book_id`.
- `loan_id` trong URL.
- Filename hoặc metadata của upload.
- HTTP header.
- JSON từ dịch vụ đối tác.
- Một message đã nằm trong broker.
- Dữ liệu đọc từ DB trước đây vốn do user nhập.

### 10.1. Input validation theo loại và ngữ cảnh

Ví dụ:

```python
import re


BOOK_ID_PATTERN = re.compile(r"BK-[0-9]{1,8}\Z")


def validate_book_id(value: object) -> str:
    if not isinstance(value, str) or BOOK_ID_PATTERN.fullmatch(value) is None:
        raise ValueError("book_id không hợp lệ")
    return value


assert validate_book_id("BK-127") == "BK-127"
```

Ví dụ này mô tả **quy tắc định dạng** của một ID trong hệ giả định. Nó không xác minh quyền mượn cuốn sách ấy, không kiểm tra sách có tồn tại, và không bảo đảm input nào ngoài ID đã được an toàn.

### 10.2. Validation không có nghĩa bỏ mọi ký tự đặc biệt

Tên người và tên sách có thể chứa dấu tiếng Việt, dấu nháy hoặc Unicode hợp lệ. Xóa mọi dấu nháy để “chống SQL injection” là chiến lược sai: dữ liệu bị hỏng và vẫn không thay việc **parameterize SQL**.

### 10.3. Encoding ở nơi đưa ra

Cùng một chuỗi có thể được đưa vào HTML, SQL, shell, URL, JSON hoặc log. Mỗi ngữ cảnh có **cú pháp đặc biệt** khác nhau; kiểm soát phải phù hợp nơi chuỗi được sử dụng:

- SQL: parameter binding và quyền DB.
- HTML: output encoding/sanitization theo ngữ cảnh.
- Shell: tránh ghép chuỗi lệnh, dùng API truyền đối số đúng cách.
- URL: parse/encode theo thành phần và áp allowlist khi server fetch URL.
- Log: structured logging/escaping và giảm dữ liệu nhạy cảm.

**Không có một hàm “sanitize()” chung làm an toàn mọi ngữ cảnh.**

### 10.4. Dữ liệu lưu trong DB vẫn có thể mang payload không tin cậy

Nếu tên sách do user đóng góp được lưu vào DB, sau đó hiển thị trong giao diện HTML, nó vẫn phải được xử lý theo **ngữ cảnh HTML**. Lưu qua DB không tự biến dữ liệu thành đáng tin.

### 10.5. Data provenance

Khi một backend nhận thông tin `member_id`:

- Nó được suy ra từ token đã xác minh?
- Nó lấy từ header do gateway ký/xác thực?
- Hay do caller tự nhập vào body?

Hai trường cùng tên có **nguồn gốc và mức tin cậy khác nhau**. Sơ đồ trust boundary nên ghi cả **provenance** và cách xác minh.

## 11. Thêm ranh giới quyền và bí mật vào sơ đồ

Một DFD kỹ thuật chưa đủ nếu không đánh dấu **ai có quyền gì**.

### 11.1. Ma trận trách nhiệm

| Chủ thể | Read book metadata | Read own loans | Read all loans | Create loan | Change DB schema |
| --- | --- | --- | --- | --- | --- |
| Khách chưa đăng nhập | Có, dữ liệu công khai. | Không. | Không. | Không. | Không. |
| Thành viên | Có. | Có, theo owner. | Không. | Có điều kiện. | Không. |
| Nhân viên thư viện | Có. | Theo policy công việc. | Theo phạm vi được ủy quyền. | Theo policy. | Không mặc định. |
| Loan service identity | Theo nhu cầu. | Theo service contract. | Theo quyền phục vụ nghiệp vụ đã thiết kế. | Qua transaction phù hợp. | Không. |
| DB migration job | Không cần qua web API. | Không mặc định. | Tùy nhiệm vụ. | Không mặc định. | Có, theo phiên bảo trì được cấp quyền. |

Ma trận chỉ là **ví dụ policy**, cần chỉnh theo yêu cầu ứng dụng. Một vai trò không nên mặc định có mọi quyền chỉ vì “nội bộ”.

### 11.2. Tài khoản DB không nên là superuser

Loan service có thể cần đọc/ghi các bảng phiếu, nhưng không nhất thiết cần `DROP DATABASE`, thay role hoặc đọc bảng secret. Giảm quyền ở DB giúp giới hạn hậu quả nếu API bị lỗi phân quyền hay secret bị lộ.

### 11.3. Secrets đi qua ranh giới nào?

```text
Secret manager -> Workload identity -> Ứng dụng -> Kết nối tới DB/API
```

Cần hỏi: secret có xuất hiện trong source, build log, crash dump, environment, debug endpoint hay file backup không? Quyền đọc secret được cấp cho **process/service identity nào**, rotation và revoke có làm được không?

### 11.4. Đường quản trị là attack surface đặc biệt

Một trang admin nội bộ có thể sửa hàng nghìn record. Dù chỉ vài người truy cập, tác động nếu lộ quyền rất lớn. Nên xét **phân quyền, xác thực mạnh, kiểm soát phiên, audit và nguyên tắc bốn mắt** tùy mức độ rủi ro.

### 11.5. Đánh dấu ranh giới ở nơi có sự thay đổi thẩm quyền

Ví dụ khi Loan service tạo một hàng trong DB:

```text
Request payload (caller-controlled)
    |
    v
Schema validation
    |
    v
Authenticated identity + object-level authorization
    |
    v
Business invariant / transaction
    |
    v
Database write with scoped role
```

Đây là chuỗi kiểm soát **theo trách nhiệm**; trong code thật, một số bước có thể được kết hợp hoặc xác minh lại theo từng transaction. Điều cốt lõi là không đưa dữ liệu/quyền chưa kiểm tra thẳng tới thao tác có thẩm quyền.

## 12. STRIDE: sáu nhóm câu hỏi về đe dọa

**STRIDE** là phương pháp giúp gợi câu hỏi khi quan sát thành phần và luồng dữ liệu:

| Ký hiệu | Nhóm đe dọa | Câu hỏi thử nghiệm |
| --- | --- | --- |
| **S — Spoofing** | Giả mạo danh tính. | Một caller có thể khiến hệ thống tin mình là người/dịch vụ khác không? |
| **T — Tampering** | Sửa đổi trái phép. | Dữ liệu/request/record có thể bị thay đổi trái quyền hay không? |
| **R — Repudiation** | Phủ nhận hành động. | Có đủ dấu vết đáng tin để xác định một thao tác quan trọng đã được ai thực hiện không? |
| **I — Information disclosure** | Tiết lộ thông tin. | Dữ liệu riêng có thể đi tới chủ thể không có quyền không? |
| **D — Denial of service** | Gián đoạn dịch vụ. | Ai có thể chiếm hoặc làm cạn tài nguyên để người hợp lệ không sử dụng được? |
| **E — Elevation of privilege** | Leo thang đặc quyền. | Tài khoản/process có thể thực hiện quyền cao hơn quyền đã được cấp không? |

### 12.1. STRIDE không phải danh sách sáu lỗi chắc chắn tồn tại

Nếu đặt câu hỏi Spoofing cho một API đã có xác thực mạnh và cơ chế kiểm chứng tốt, kết quả có thể là **đã có control phù hợp**. Mục tiêu là đánh giá giả định và nguy cơ, không gán nhãn “dính tất cả lỗi STRIDE” chỉ vì có endpoint.

### 12.2. Spoofing — giả mạo danh tính

Ví dụ:

- Client tự gửi `X-User-Id: admin`, server tin mà không kiểm chứng.
- Service A dùng token không được ràng buộc đúng audience để gọi Service B.
- Một service bị cấu hình kết nối đến endpoint giả nhưng không xác thực TLS hostname.

**Kiểm soát:** xác thực người dùng và service, xác minh issuer/audience/expiry theo mô hình token, TLS/mTLS theo policy, không tin identity do request tự khai.

### 12.3. Tampering — thay đổi dữ liệu

Ví dụ:

- Người dùng sửa `book_id`, `loan_id` hoặc `borrower_id` để thao tác ngoài quyền.
- Một actor có quyền quá rộng thay trạng thái `RETURNED` thành `OPEN` sai.
- Message event bị phát lại/sửa trái phép qua một thành phần không được bảo vệ.

**Kiểm soát:** object-level authorization, schema validation, transaction/constraint, integrity protection, chính sách quyền DB và kiểm tra event provenance.

### 12.4. Repudiation — thiếu bằng chứng hành động

Ví dụ một nhân viên xóa phiếu mượn rồi phủ nhận, nhưng logs không có danh tính, thời điểm hay ID hành động đáng tin.

**Kiểm soát:** audit events tối thiểu cần thiết, xác thực danh tính, ghi log có bảo vệ chống sửa trái quyền và quy trình review. Audit có thể giúp điều tra nhưng **không tự chứng minh tính đúng của mọi kết luận** nếu log thiếu hoặc nguồn danh tính sai.

### 12.5. Information disclosure — lộ dữ liệu

Ví dụ:

- Trả hồ sơ của thành viên B cho thành viên A.
- Ghi bearer token vào response lỗi/log.
- Bucket chứa báo cáo riêng được đặt public.
- Cache dùng chung trả nội dung có quyền riêng của một người cho người khác.

**Kiểm soát:** authorization, phân loại dữ liệu, giới hạn response, secret redaction, IAM, phân tách cache và kiểm tra public exposure.

### 12.6. Denial of service — gây mất khả dụng

Ví dụ:

- Upload file vượt kích cỡ dự kiến làm cạn RAM/disk.
- Một endpoint truy vấn quá tốn CPU/DB bị gọi lặp.
- Retry storm đẩy một dependency đang chậm vào quá tải.

**Kiểm soát:** quota, rate limits, bounded queue, resource budget, timeout, backpressure, circuit breaker, capacity planning và monitoring. Một WAF có thể là lớp hỗ trợ nhưng không thay thế giới hạn ở backend.

### 12.7. Elevation of privilege — vượt quyền

Ví dụ:

- Người dùng thường gọi API admin vì handler chỉ kiểm tra đã đăng nhập.
- Service bị xâm nhập có credential DB cho phép thao tác `DROP TABLE`.
- Một script CI nhận input của người không tin cậy nhưng được chạy với token deploy production.

**Kiểm soát:** least privilege, phân tách role, kiểm tra quyền server-side, review IAM, tách môi trường và giảm đặc quyền của pipeline.

### 12.8. STRIDE có thể hỏi ở nhiều phần tử DFD

| Phần tử | Các câu hỏi nên ưu tiên |
| --- | --- |
| External entity/client | Có thể giả mạo identity hoặc đưa input sai? |
| Process/API | Có thể vượt quyền, chạy logic sai hoặc cạn tài nguyên? |
| Data flow | Có bị sửa, lộ, replay, giả nguồn hoặc mất trong truyền tải? |
| Data store | Ai có quyền đọc/sửa/xóa, dữ liệu có toàn vẹn và sẵn sàng không? |
| Trust boundary | Kiểm chứng gì khi dữ liệu/quyền đi từ miền này sang miền khác? |

STRIDE giúp tạo **danh sách câu hỏi**, còn việc xác nhận điểm yếu cần thông tin kiến trúc, cấu hình, code hoặc test tương ứng.

## 13. Đọc DFD theo từng thành phần, không chỉ theo tên lỗ hổng

Một quy trình hữu ích là chọn từng phần tử trong DFD và đặt các câu hỏi STRIDE tương ứng.

### 13.1. Ví dụ luồng Browser → API

| Nhóm | Câu hỏi có mục tiêu | Bằng chứng cần tìm |
| --- | --- | --- |
| S | Token có được kiểm tra issuer, audience, expiry và signature phù hợp? | Cấu hình auth middleware và negative tests. |
| T | Client có thể tự sửa trường borrower hoặc trạng thái phiếu? | Code handler, schema, transaction, kiểm thử quyền. |
| R | Ai tạo/xóa phiếu được ghi lại bằng audit event? | Audit schema, quyền sửa log, test trace. |
| I | Response/error/cache có thể trả dữ liệu ngoài quyền? | Cross-user tests, cache headers/key. |
| D | Có giới hạn payload, số request, thời gian xử lý? | Rate limit, quotas, load tests. |
| E | Có thể gọi chức năng nhân viên bằng token thành viên? | RBAC/ABAC rules, route tests. |

### 13.2. Ví dụ luồng Loan API → DB

Không chỉ hỏi “DB có mật khẩu không?” mà cần:

- DB role của Loan service có những quyền nào?
- Câu SQL có được parameterize không?
- Query có lọc theo owner/tenant ở nơi cần không?
- Có transaction cho những cập nhật phải nhất quán không?
- Secret DB đi qua đâu và được lưu trong log thế nào?
- Backup, export và replica có cùng yêu cầu bảo vệ không?
- DB có giới hạn connections, CPU, disk và thao tác lâu không?

### 13.3. Ví dụ broker → consumer

- Producer identity có được xác thực/ủy quyền theo topic?
- Message có thể bị phát lại hoặc gửi trùng?
- Consumer có kiểm tra schema, version và quyền không?
- Event có chứa dữ liệu cá nhân không cần thiết?
- Message retention và dead-letter policy là gì?
- Nếu broker bị quá tải, consumer xử lý/khôi phục ra sao?

### 13.4. Ví dụ CI → môi trường production

- Ai có quyền sửa pipeline?
- Pull request từ người ngoài có thể khiến code chạy với secret production không?
- Artifact deploy có được lấy từ nguồn/commit đã được review không?
- Người có quyền chạy test có tự được quyền deploy không?
- Có audit và khả năng thu hồi token sau sự cố không?

Một threat model **chỉ xem HTTP endpoints** có thể bỏ qua biên triển khai với tác động nghiêm trọng hơn cả API công khai.

## 14. Viết threat scenario theo một mẫu nhất quán

Một **threat scenario** đủ rõ để review nên có:

```text
ID:
Tài sản:
Tác nhân / khả năng:
Điểm vào:
Ranh giới bị vượt:
Giả định hoặc điểm yếu:
Đường tác động:
Hậu quả:
Kiểm soát đã có:
Đề xuất xử lý:
Cách xác minh:
Rủi ro còn lại / người phụ trách:
```

### 14.1. Ví dụ T-01 — Đọc phiếu ngoài quyền

**Tài sản:** lịch sử mượn cá nhân. **Tác nhân:** thành viên hợp lệ nhưng không sở hữu phiếu. **Điểm vào:** `GET /api/v1/loans/{loan_id}`. **Ranh giới:** request từ client sang API có quyền truy vấn DB.

**Điểm yếu giả định:** handler chỉ kiểm tra token có hợp lệ, sau đó tìm record bằng `loan_id` mà không kiểm tra owner/tenant. **Hậu quả:** lộ phiếu của người khác.

**Kiểm soát đề xuất:** dùng identity từ kết quả xác thực, áp policy object-level và query theo `loan_id` cùng owner/tenant ở nguồn dữ liệu thích hợp; có negative test với hai users.

### 14.2. Ví dụ T-02 — Upload làm cạn tài nguyên

**Tài sản:** khả dụng API và dung lượng storage. **Tác nhân:** người có thể gọi upload endpoint. **Điểm vào:** upload body/file.

**Điểm yếu giả định:** service nhận payload không có giới hạn, đưa toàn bộ vào RAM hoặc giải nén không có quota. **Hậu quả:** cạn RAM/disk, làm chậm người dùng hợp lệ.

**Kiểm soát đề xuất:** giới hạn kích thước trước/trong lúc đọc, streaming có quota, giới hạn thời gian/tài nguyên, kiểm tra file theo policy, tách worker và theo dõi tốc độ lỗi.

### 14.3. Ví dụ T-03 — Lộ credential trong log

**Tài sản:** access token của người dùng. **Tác nhân:** người có quyền xem log nhưng không có quyền truy cập dữ liệu của người dùng, hoặc thành phần log bị truy cập sai.

**Điểm yếu giả định:** ứng dụng log nguyên `Authorization` header khi lỗi. **Hậu quả:** token có thể được tái sử dụng trong thời gian còn hiệu lực.

**Kiểm soát đề xuất:** không log credentials, redaction/allowlist fields, phân quyền log, TTL phù hợp, cơ chế revoke/rotate và test đảm bảo token không xuất hiện trong mẫu log.

### 14.4. Ví dụ T-04 — Sự kiện giả nguồn

**Tài sản:** trạng thái thông báo và audit. **Tác nhân:** một service có quyền broker rộng hơn cần thiết.

**Điểm yếu giả định:** mọi producer đều được publish event `LoanReturned` tới topic quan trọng; consumer không kiểm tra producer/schema. **Hậu quả:** downstream có thể tin dữ liệu sai.

**Kiểm soát đề xuất:** quyền producer theo topic, xác thực service, schema validation, kiểm tra quyền/sự kiện tại nguồn, dedup/sequence theo hợp đồng.

### 14.5. Kịch bản phải có điều kiện kiểm tra được

Câu “kẻ xấu có thể truy cập database” quá rộng. Câu “tài khoản của Loan service có quyền đọc bảng `staff_secrets` mặc dù nghiệp vụ không cần” có bằng chứng cụ thể: **IAM/GRANT/role**, có thể kiểm tra và sửa.

## 15. Đánh giá và ưu tiên rủi ro mà không giả vờ chính xác

Một mô hình tốt tạo nhiều kịch bản. Không phải kịch bản nào cũng được xử lý cùng một thứ tự. Cần một cơ chế đánh giá **rõ tiêu chí và giả định**.

### 15.1. Ma trận đơn giản

Một phương pháp nhập môn:

- **Impact:** mức hậu quả nếu xảy ra.
- **Likelihood:** mức có thể xảy ra, xét khả năng khai thác, phơi lộ và điều kiện cần.

```text
                  Likelihood
               Thấp  Trung bình  Cao
Impact Cao      TB       Cao      Rất cao
       Trung    Thấp     TB       Cao
       Thấp     Thấp     Thấp     TB
```

Đây là **ma trận tham khảo**, không phải công thức xác suất chính xác hay thay thế đánh giá rủi ro chính thức. Phải thống nhất nghĩa “cao”, “trung bình”, “thấp” trong tổ chức.

### 15.2. Những yếu tố ảnh hưởng likelihood

- Bề mặt có công khai trên Internet không?
- Có cần account và quyền đặc biệt không?
- Điểm yếu có thực sự tồn tại theo bằng chứng không?
- Có nhiều lớp kiểm soát độc lập không?
- Điều kiện thành công có hiếm hoặc dễ thỏa không?
- Có thể phát hiện/ngăn trước khi hậu quả lớn không?
- Đe dọa đã được quan sát trong hệ tương tự hoặc trong log đáng tin chưa?

Đừng đánh giá likelihood dựa chỉ vào “chưa từng thấy cuộc tấn công” nếu logging/giám sát chưa đủ để phát hiện.

### 15.3. Những yếu tố ảnh hưởng impact

- Mức độ nhạy cảm và số lượng bản ghi.
- Tác động tài chính/kinh doanh/pháp lý theo ngữ cảnh.
- Phạm vi quyền có thể bị lấy.
- Mức mất khả dụng hoặc chi phí khôi phục.
- Có khả năng lan sang hệ khác không?
- Có xóa/khôi phục dữ liệu và thu hồi credential được không?

Một token production có quyền triển khai có thể có impact cao hơn một hình ảnh công khai bị sửa vì khả năng truy cập của token rộng hơn.

### 15.4. Risk ≠ severity của một CVE

Một thư viện có lỗ hổng được xếp mức nghiêm trọng cao không tự nghĩa **ứng dụng hiện tại** có cùng rủi ro thực tế: phải xét phiên bản, code path, mức phơi lộ, điều kiện khai thác và compensating controls.

Ngược lại, một lỗi **authorization do team tự viết** có thể rất nguy hiểm dù không có mã CVE.

### 15.5. Ưu tiên dựa vào hiệu quả giảm rủi ro

Ví dụ:

1. Sửa kiểm tra owner ở endpoint công khai đang làm lộ hồ sơ.
2. Thu hồi token có quyền cao bị lộ trong log.
3. Giới hạn upload làm cạn RAM.
4. Cải thiện tính đầy đủ của audit cho một thao tác ít người thực hiện.

Thứ tự thật cần bằng chứng; đây chỉ là minh họa cách ưu tiên **rủi ro thực tế**, không phải bảng xếp hạng cố định.

### 15.6. Risk register

| ID | Kịch bản | Impact | Likelihood giả định | Action / owner | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| T-01 | Đọc phiếu ngoài quyền. | Cao | Trung bình | Loan team: check owner + test. | Cần xác minh. |
| T-02 | Upload không giới hạn gây cạn RAM. | Cao | Trung bình | API team: quota/streaming. | Cần kiểm tra cấu hình. |
| T-03 | Token xuất hiện trong log. | Cao | Thấp–trung bình | Platform: redaction + revoke plan. | Cần audit. |
| T-04 | Event giả nguồn qua broker. | Trung bình–cao | Thấp–trung bình | Messaging: producer ACL + validation. | Cần review. |

Các mức độ trong bảng là **giả định cho bài tập**, không phải kết luận về một hệ thống thật.

### 15.7. Residual risk

Sau khi áp control, một số rủi ro vẫn còn. Ví dụ rate limit giảm nguy cơ flood thông thường nhưng không đảm bảo chống được mọi dạng DDoS. Cần ghi:

- Biện pháp nào đã triển khai và kiểm chứng.
- Kịch bản nào vẫn có thể xảy ra.
- Người có thẩm quyền chấp nhận/điều chỉnh mức rủi ro.
- Khi nào phải đánh giá lại.

Không dùng “đã có WAF” hoặc “đã mã hóa” như bằng chứng rằng residual risk bằng 0.

## 16. Các nhóm kiểm soát và defense in depth

**Defense in depth** là thiết kế nhiều lớp kiểm soát nhằm giảm nguy cơ một lỗi đơn lẻ dẫn tới hậu quả tối đa. Những lớp này nên **bổ sung chức năng thực**, không chỉ nhân đôi cùng một giả định sai.

### 16.1. Ngăn ngừa (*preventive*)

- Authentication và authorization.
- Input validation và output encoding theo ngữ cảnh.
- TLS, secrets management và scoped credentials.
- Least privilege/IAM/network policy.
- Transaction/constraint bảo vệ bất biến.
- Rate limit, bounded queues và resource quotas.

### 16.2. Phát hiện (*detective*)

- Audit logs có bảo vệ và retention phù hợp.
- Metrics về lỗi xác thực, truy cập bị từ chối, mức tải bất thường.
- Alert về thay đổi quyền, cấu hình public storage, secret access.
- Kiểm thử bảo mật và dependency scanning với quy trình xử lý kết quả.
- Giám sát tính toàn vẹn khi có yêu cầu.

### 16.3. Ứng phó và phục hồi (*responsive/recovery*)

- Thu hồi/rotate secret bị lộ.
- Khóa/tạm hạn chế một route hoặc tài khoản theo policy.
- Restore dữ liệu từ bản backup đã kiểm thử.
- Cô lập service và điều tra dựa trên logs.
- Rollback deploy hoặc chạy migration sửa dữ liệu có kiểm soát.

### 16.4. Ví dụ ba lớp cho đọc phiếu

```text
Client có access token
    |
    v
Gateway xác thực token / rate limit
    |
    v
Loan API kiểm tra quyền đối với loan_id
    |
    v
DB query giới hạn theo owner/tenant
    |
    v
Response chỉ chứa trường được phép
    |
    v
Audit access theo chính sách
```

Nếu gateway bỏ sót một điều kiện, quyền tài nguyên vẫn được kiểm tra ở Loan API. Nếu handler có lỗi chọn bản ghi, DB-level policies hoặc query scoping **có thể giảm tác động** nếu được thiết kế và kiểm tra đúng. Audit hỗ trợ phát hiện nhưng **không thay việc chặn truy cập**.

### 16.5. Fail-safe defaults

Nếu ứng dụng không xác minh được quyền người dùng đối với phiếu vì dịch vụ identity tạm lỗi, hành vi mặc định nên tuân thủ **chính sách an toàn đã định**, thường là không cấp quyền truy cập dữ liệu nhạy cảm.

Không phải mọi lỗi đều bắt buộc cắt toàn bộ dịch vụ: một trang metadata sách công khai có thể vẫn hoạt động khi dịch vụ login gặp sự cố. Chính sách cần nêu rõ nơi nào **fail closed** và nơi nào có thể graceful degrade.

### 16.6. Kiểm soát phải có owner và test

Ghi “sẽ dùng rate limit” chưa đủ. Cần biết:

- Rate limit áp ở gateway, service hay cả hai?
- Theo IP, account, token, tenant hay resource key?
- Có giới hạn upload size/truy vấn nặng riêng không?
- Nếu vượt ngưỡng trả gì và có log/metric không?
- Có bị bypass qua internal endpoint không?

Kiểm soát không được **giao cho một lớp tưởng tượng** mà không có thành phần sở hữu và bằng chứng kiểm thử.

## 17. Authentication và authorization là hai cửa khác nhau

**Authentication** trả lời “Ai đang tương tác?”. **Authorization** trả lời “Danh tính ấy được thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào?”.

### 17.1. Đăng nhập thành công không cho quyền đọc mọi phiếu

Một API thiếu kiểm tra:

```python
def get_loan_unsafe(db, loan_id: str, current_user):
    # current_user chỉ chứng minh caller đã được xác thực.
    return db.find_loan_by_id(loan_id)  # Thiếu kiểm tra chủ sở hữu!
```

Hàm này là **mẫu minh họa điểm sai**, không phải code khuyến nghị. Nếu record có thông tin riêng, một caller đăng nhập có thể yêu cầu ID phiếu khác rồi nhận kết quả ngoài quyền.

Một thiết kế tốt hơn:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str


def get_own_loan(conn, principal: Principal, loan_id: str):
    # principal phải đến từ kết quả AUTH đáng tin, không từ body.
    return conn.execute(
        """
        SELECT loan_id, book_id, status
        FROM loans
        WHERE loan_id = ? AND borrower_id = ? AND tenant_id = ?
        """,
        (loan_id, principal.user_id, principal.tenant_id),
    ).fetchone()
```

Ví dụ này:

- Dùng parameterized SQL, không nối input vào SQL string.
- Giới hạn record theo **loan_id, borrower và tenant** trong query.
- Trả về những trường được phép theo contract.
- Không đặt user_id do client tự gửi vào biến `principal`.

Để dùng trong hệ thật còn cần chính sách xử lý trường hợp không tìm thấy/không có quyền, DB schema tương ứng, kiểm tra vai trò nhân viên, audit và các đường truy cập khác tới cùng dữ liệu.

### 17.2. BOLA/IDOR

**Broken Object Level Authorization (BOLA)** thường chỉ việc API không kiểm tra quyền trên **đối tượng cụ thể**. **Insecure Direct Object Reference (IDOR)** là cách gọi quen thuộc của một số tình huống tham chiếu đối tượng không được bảo vệ đúng.

Một ID khó đoán **không thay thế object-level authorization**. UUID không được coi là bí mật cấp quyền chỉ vì dài và khó dò.

### 17.3. Function-level và object-level

Hai loại kiểm tra:

- **Function-level:** thành viên thường có được gọi endpoint `DELETE /admin/users/{id}` không?
- **Object-level:** thành viên A có được đọc `/loans/LN-104` nếu record thuộc B không?

Chỉ role check “member” ở controller không giải quyết quyền của từng record; chỉ owner check ở DB không giải quyết việc user thường gọi chức năng cấp admin.

### 17.4. Multi-tenant boundary

Hệ có nhiều thư viện/chi nhánh như những tenant độc lập cần kiểm tra ranh giới tenant ở **mọi truy cập dữ liệu** có yêu cầu cách ly. Một query lọc theo `loan_id` nhưng không lọc tenant có thể lộ dữ liệu giữa các tổ chức.

Tùy hệ DB có thể dùng row-level security hoặc phân tách database, nhưng vẫn cần test policy và quản lý migration/admin paths.

### 17.5. Permission drift

Một user có quyền hôm qua nhưng đã bị thu hồi hôm nay. Access token, cache quyền và session có thể có tuổi khác nhau. Mô hình cần xác định **mức độ mới cần thiết của quyền**, cách revoke và các hành động nhạy cảm có cần xác minh lại không.

### 17.6. Least privilege

Ứng dụng đọc sách không cần quyền sửa cấu hình IAM production. Notification worker có thể cần đọc tên/email để gửi thông báo, nhưng không nhất thiết được truy cập tất cả lịch sử và bảng thông tin thanh toán.

Quyền càng rộng, **blast radius** khi credentials bị lộ càng lớn.

### 17.7. Authorization phải diễn ra ở nguồn có thẩm quyền

Ẩn nút “Xóa” trên UI chỉ là điều khiển hiển thị. Nếu server vẫn cho người dùng gọi endpoint xóa trực tiếp, quyền không được bảo vệ. Server/API/DB phải thực thi policy ở nơi thực hiện tác dụng.

## 18. Injection: dữ liệu đi vào ngôn ngữ lệnh

Một ranh giới nguy hiểm xuất hiện khi **dữ liệu do caller điều khiển** bị đưa vào nơi parser đang hiểu **cú pháp lệnh**: SQL, shell, template, HTML, query language.

### 18.1. SQL injection là lỗi phân biệt dữ liệu và cú pháp

Mẫu rủi ro:

```python
def query_by_book_unsafe(conn, book_id: str):
    # KHÔNG dùng: input bị ghép trực tiếp vào cú pháp SQL.
    sql = "SELECT * FROM books WHERE book_id = '" + book_id + "'"
    return conn.execute(sql).fetchall()
```

Mẫu phù hợp hơn:

```python
def query_by_book(conn, book_id: str):
    return conn.execute(
        "SELECT book_id, title FROM books WHERE book_id = ?",
        (book_id,),
    ).fetchall()
```

**Parameter binding** để dữ liệu đi vào vị trí giá trị, không phải được parser diễn giải thành SQL syntax. Còn phải kiểm tra role DB, schema, giới hạn truy vấn và logic quyền.

### 18.2. Parameter binding không thay thế mọi validation

Input `book_id` gồm 100 MB ký tự có thể không gây SQL injection nếu được bind tham số, nhưng vẫn gây tiêu thụ tài nguyên không cần thiết. Cần giới hạn độ dài, kiểu và ý nghĩa nghiệp vụ phù hợp.

### 18.3. SQL identifiers khác SQL values

Placeholder thường dùng cho **giá trị**, không thể tùy ý dùng để thay một tên bảng/cột hoặc keyword SQL.

Nếu API cho phép sắp xếp, hãy ánh xạ một lựa chọn caller vào **allowlist các cột hợp lệ** theo code, thay vì ghép một chuỗi `sort` không kiểm tra vào câu SQL.

### 18.4. Command injection

Khi gọi một chương trình ngoài, tránh nối input vào shell command. Nếu nhiệm vụ có thể được giải quyết bằng thư viện cấp cao, thường nên dùng thư viện đó; nếu phải gọi process con, truyền **argument array** qua API phù hợp, không tự tạo câu lệnh shell từ input và chạy với quyền tối thiểu.

### 18.5. Template và HTML output

Một string từ DB có thể chứa ký tự có ý nghĩa trong HTML. Khi hiển thị nó, hệ thống cần escaping/encoding theo **ngữ cảnh HTML** và framework phù hợp; không nên dùng chuỗi từ người dùng như HTML trusted.

Tránh tự viết “bộ lọc thay mọi dấu nhỏ hơn” rồi xem như đã xử lý mọi trường hợp như URL, CSS, JavaScript hoặc HTML attributes.

### 18.6. Một bảng từ nguồn đến sink

| Source | Sink | Kiểm soát thích hợp |
| --- | --- | --- |
| `book_id` từ query/body | SQL query values | Parameter binding + validation + authz. |
| `sort_by` từ URL | Tên cột/order clause | Mapping allowlist theo lựa chọn hợp lệ. |
| Filename upload | Filesystem path | Định danh lưu do server cấp, chuẩn hóa/bảo vệ path. |
| Tên sách do user nhập | HTML template | Output encoding theo context. |
| User-supplied option | Shell command | Tránh shell, argument arrays và allowlist. |
| Data từ webhook | DB update | Xác thực nguồn, schema, quyền event, idempotency. |

### 18.7. Taint tracking như một cách đặt câu hỏi

Hỏi “Dữ liệu nào do caller điều khiển?” rồi lần theo tới “Nó được dùng ở đâu với quyền cao hơn?”. Đây là một dạng tư duy **source → transformation → sink**.

Sự tồn tại của validation ở một bước không chứng minh an toàn ở sink khác. Một chuỗi phù hợp để làm ID sách vẫn có thể không phù hợp khi đưa vào đường dẫn file, HTML hoặc shell.

## 19. Các ranh giới đặc biệt của trình duyệt: XSS, CSRF và CORS

Trình duyệt có cơ chế bảo vệ riêng, nên khi phân tích web phải phân biệt **nguồn gốc trang**, **cookie**, **script execution** và **quyền server**.

### 19.1. XSS: mã không tin cậy chạy trong ngữ cảnh trình duyệt

Nếu ứng dụng lấy một mô tả sách do người dùng nhập rồi chèn vào HTML như nội dung đáng tin, trình duyệt có thể diễn giải phần dữ liệu ấy thành code/markup không mong muốn.

Kiểm soát tùy ngữ cảnh:

- Template framework có auto-escaping cho text.
- Không đưa user input trực tiếp vào các HTML/JS/CSS sinks nguy hiểm.
- Sanitization cho rich HTML bằng thư viện/chính sách phù hợp.
- Content Security Policy (CSP) như một lớp defense in depth.
- Kiểm tra quyền và tránh lộ token trong những nơi JavaScript không cần truy cập.

**CSP không thay thế sửa lỗ hổng encoding/sanitization.**

### 19.2. CSRF: trình duyệt tự gửi credential trong những điều kiện phù hợp

Nếu một website hợp lệ dựa trên session cookie mà trình duyệt tự gắn vào request, một site khác có thể cố làm browser gửi request thay đổi trạng thái tới website hợp lệ trong một số điều kiện.

Biện pháp có thể gồm:

- CSRF token có ràng buộc phiên/yêu cầu thích hợp.
- SameSite cookie theo policy và giới hạn tương ứng.
- Kiểm tra `Origin`/`Referer` ở ngữ cảnh phù hợp.
- Không dùng GET cho các side effects quan trọng.
- Authentication và kiểm tra quyền server-side.

Không nên nói “đã dùng HTTPS nên không có CSRF”. HTTPS bảo vệ kênh, không tự chứng minh request thay đổi trạng thái do ý định thực của người dùng trong phiên.

### 19.3. CORS không phải cơ chế server authorization

**Cross-Origin Resource Sharing (CORS)** là cơ chế để trình duyệt quyết định website nào được phép **đọc response** của cross-origin requests theo protocol.

CORS không phải tường lửa ngăn một client không phải browser gửi HTTP request tới API. Dù cấu hình CORS chặt, API vẫn phải kiểm tra authentication, authorization, CSRF khi phù hợp và input.

### 19.4. Cookie flags giải quyết các vấn đề khác nhau

| Flag/chính sách | Tác dụng chính |
| --- | --- |
| `Secure` | Hạn chế cookie được gửi qua kênh không bảo mật theo semantics browser. |
| `HttpOnly` | Hạn chế JavaScript truy cập cookie qua API như `document.cookie`. |
| `SameSite` | Kiểm soát gửi cookie theo bối cảnh cùng/khác site với những giới hạn của từng giá trị. |
| `Path`/`Domain` | Xác định phạm vi gửi cookie theo URL/domain phù hợp, **không phải ranh giới bảo mật hoàn chỉnh thay authorization**. |

Cookie flags hỗ trợ defense in depth, không ngăn mọi XSS/CSRF/session misuse trong mọi trường hợp.

### 19.5. Browser state và server state

Local storage và JavaScript variables nằm trong ngữ cảnh client, có thể bị user điều khiển và chịu các rủi ro của script trong origin. Không dùng “đã lưu role=admin ở browser” làm bằng chứng cấp quyền.

Server cần xác thực identity/permission từ nguồn tin cậy theo policy.

### 19.6. Session fixation và session lifecycle

Threat model đăng nhập nên hỏi:

- Session ID có được tạo và rotate theo chuyển trạng thái quyền phù hợp không?
- Logout/revoke có làm mất quyền tiếp tục sử dụng không theo yêu cầu?
- Session có expiry và giới hạn idle/absolute phù hợp không?
- Có ghi token/session ID vào log hay URL không?

Session security không dừng ở trang login; nó là **vòng đời danh tính**.

## 20. SSRF: server dùng quyền mạng của mình để gọi URL không tin cậy

**Server-Side Request Forgery (SSRF)** là nhóm rủi ro khi một thành phần server thực hiện request đến endpoint chịu ảnh hưởng từ input không đáng tin, có thể vượt sang vùng mạng/tài nguyên mà client bên ngoài không được phép truy cập trực tiếp.

### 20.1. Một ví dụ nghiệp vụ

Ứng dụng cho nhân viên nhập URL ảnh bìa. Backend tự tải nội dung từ URL để lưu vào object storage.

```text
Người dùng nhập URL
        |
        v
Backend URL fetcher
        |
        +--> Website ảnh công khai hợp lệ
        |
        +--> Đích nội bộ/loopback/link-local nếu không chặn phù hợp
```

**Ranh giới bị vượt:** người nhập URL không có quyền gọi tài nguyên mạng nội bộ, nhưng server có đường mạng/credentials khác client.

### 20.2. Kiểm soát theo thiết kế

Một chính sách phòng vệ có thể gồm:

1. Chỉ cho phép những scheme cần thiết như HTTPS theo yêu cầu.
2. Kiểm tra hostname/port và **địa chỉ đích sau phân giải** theo allowlist/policy egress.
3. Không cho request đi tới loopback, private/link-local, metadata/internal endpoints nếu không nằm trong nhu cầu được ủy quyền.
4. Kiểm soát redirect; một redirect có thể đổi đích qua ranh giới khác.
5. Phòng chênh lệch **DNS check–connect** bằng cách ràng buộc kết nối/địa chỉ với kết quả kiểm tra theo thư viện và kiến trúc phù hợp.
6. Giới hạn response size, content type, thời gian, số redirects và tài nguyên.
7. Thực thi network egress controls độc lập với ứng dụng khi có thể.
8. Chạy fetcher với identity/privileges tối thiểu, không cho nó truy cập secret không cần.

### 20.3. Kiểm tra tên miền bằng hậu tố chuỗi là chưa đủ

Một chính sách “URL phải chứa chữ `example.com`” không đủ để xác định hostname thực được parse và endpoint mạng sẽ kết nối. Cần parse URL theo chuẩn/thư viện, áp chính sách cho **host đã được chuẩn hóa** và địa chỉ đích, không so chuỗi thô.

### 20.4. Kiểm tra trước một lần rồi kết nối sau có khoảng trống

Nếu ứng dụng resolve tên để kiểm tra IP, nhưng thư viện HTTP lại resolve lần nữa khi connect, hai lần có thể cho kết quả khác nhau. Threat model phải hỏi **địa chỉ đã kiểm tra có chính là địa chỉ đã kết nối không**.

### 20.5. Không chỉ HTTP URL

Một số fetcher hỗ trợ protocol khác, redirect hoặc plugin handler. Giới hạn giao thức và quyền network cần theo nhu cầu, không để bộ fetch tổng quát tự truy cập các tài nguyên nội bộ ngoài ý định.

### 20.6. Phép kiểm thử an toàn

Ở môi trường lab được phép, có thể tạo một endpoint nội bộ giả/metadata mock và kiểm tra fetcher **từ chối theo policy**, không gửi request thực tới hệ thống production hay địa chỉ metadata thật của nhà cung cấp.

Mục tiêu kiểm thử là chứng minh **đường egress bị giới hạn**, không phải thử truy cập tài nguyên nội bộ ngoài quyền.

## 21. File upload, parser và đường đi của nội dung không tin cậy

Tính năng “Tải ảnh bìa” nghe đơn giản nhưng có nhiều điểm cần kiểm soát:

```text
Browser -> Upload API -> Temporary storage
                       -> File validator / decoder
                       -> Image processing worker
                       -> Object storage
                       -> Download endpoint / browser khác
```

### 21.1. Những thuộc tính đầu vào không được tin trực tiếp

- Filename do client cung cấp.
- HTTP `Content-Type` và extension.
- Kích thước do header khai báo.
- Số lượng file trong một request.
- Nội dung bytes bên trong file.
- Metadata nhúng trong file như thông tin vị trí.
- Đường dẫn xuất file, object key và quyền chia sẻ.

Tên `cover.jpg` và header `image/jpeg` không chứng minh file thực sự là JPEG hợp lệ và an toàn cho decoder.

### 21.2. Kiểm soát từng bước

| Bước | Rủi ro tiêu biểu | Kiểm soát phù hợp |
| --- | --- | --- |
| Nhận request | Upload không giới hạn cạn bandwidth/RAM. | Limit size, streaming quota, auth/rate limit. |
| Ghi tạm | Path traversal hoặc file đè lên file khác. | Server-generated identifier, thư mục riêng, quyền tối thiểu. |
| Phân tích file | Parser lỗi hoặc payload làm cạn tài nguyên. | Parser được cập nhật, sandbox/worker tách biệt, resource limits. |
| Xử lý ảnh | Giải nén/giải mã quá tốn RAM/CPU. | Giới hạn pixel count, duration, concurrency, timeouts. |
| Lưu object | Bucket/key/ACL bị đặt public sai. | Private by default, policy rõ, server-generated key. |
| Hiển thị | Browser diễn giải nội dung nguy hiểm. | Safe content type, download disposition, output policy/CSP phù hợp. |
| Dọn rác | Tệp tạm và bản thất bại tồn tại mãi. | Retention và cleanup workflow. |

### 21.3. Không tin filename làm đường dẫn lưu trữ

Một thiết kế là cấp `object_id` từ server, lưu file trong không gian tên do ứng dụng quản lý, còn filename gốc chỉ là metadata hiển thị sau khi được xử lý an toàn.

Không ghép filename từ browser vào đường dẫn có quyền cao rồi tin rằng đường dẫn đó nằm trong thư mục dự định.

### 21.4. Quét file có giới hạn

Một bước quét mã độc/nội dung theo policy có thể giúp giảm rủi ro, nhưng **không phải bằng chứng file hoàn toàn vô hại**. Parser vulnerabilities, nội dung mới lạ và tình huống tải lại về sau vẫn cần những lớp bảo vệ khác.

### 21.5. Vòng đời dữ liệu upload

Nếu người dùng hủy upload, file tạm hoặc multipart upload chưa hoàn tất có thể còn chiếm storage. Thiết kế cần cleanup/TTL, quota và đối soát những object không có bản ghi nghiệp vụ.

### 21.6. Dữ liệu EXIF và quyền riêng tư

Ảnh có thể chứa metadata vị trí/thời gian hoặc thông tin thiết bị. Nếu ứng dụng công bố ảnh ra bên ngoài, phải kiểm tra có cần loại bỏ metadata nhạy cảm theo mục đích và chính sách không.

## 22. Ranh giới hệ điều hành, tiến trình và mạng

Kiến thức hệ điều hành giúp hiểu **quyền thực sự** của một tiến trình nếu điểm yếu ở tầng ứng dụng bị khai thác.

### 22.1. Process identity

Một server chạy dưới tài khoản OS có quyền đọc file gì? Ghi thư mục nào? Tạo socket hoặc gọi chương trình nào? Nếu process chạy như một tài khoản có quyền cao không cần thiết, hậu quả khi bị chiếm quyền có thể lớn hơn.

Nguyên tắc **least privilege** áp dụng tới user/group, filesystem ACL, capabilities, sandbox và quyền truy cập secret.

### 22.2. File permission không thay authorization nghiệp vụ

File dữ liệu DB có thể chỉ được đọc bởi tài khoản chạy API, nhưng API có lỗi BOLA sẽ khiến chính tiến trình có quyền hợp lệ đọc dữ liệu rồi trả cho user sai.

**Filesystem permission giảm rủi ro truy cập trực tiếp vào file**, còn API vẫn phải kiểm tra quyền truy cập từng bản ghi.

### 22.3. Container boundary

Container tách một số namespace, tài nguyên và chính sách theo OS/runtime. Nó **không phải VM với ranh giới bảo mật tuyệt đối trong mọi cấu hình**.

Cần xét:

- Image/base image và packages có được cập nhật?
- Process có chạy với user không đặc quyền?
- Có mount host filesystem hoặc container runtime socket không?
- Có cấp capabilities quá rộng hoặc privileged mode không?
- Có giới hạn CPU, RAM, process count và egress?
- Secrets có được mount/đưa vào đúng workload?

### 22.4. Network segmentation

Việc DB chỉ lắng nghe trên private network giảm phơi lộ từ Internet công cộng, nhưng không giải quyết:

- Một workload trong cùng mạng bị xâm nhập.
- Credentials DB bị lộ.
- Route hoặc firewall policy sai.
- Lỗi phân quyền của ứng dụng có thể gọi DB hợp lệ.

Network policy nên được kết hợp với authentication, authorization và DB roles.

### 22.5. Inbound và outbound

Threat model thường chú ý **ai được vào** API/DB (ingress), nhưng một service có quyền gọi ra nhiều host (egress) có thể bị lạm dụng để tải dữ liệu hoặc gửi dữ liệu nhạy cảm đi.

Cần đánh giá cả **egress destinations, DNS/proxy, credentials và traffic volume** theo mục đích nghiệp vụ.

### 22.6. Debug endpoints

Một endpoint metrics, profiler hoặc debug có thể công bố thông tin nội bộ hoặc thao tác có quyền cao. Nó phải được đưa vào attack surface inventory, giới hạn truy cập và tắt/khóa khi không cần.

### 22.7. Resource limits

DoS không nhất thiết đến từ một cuộc tấn công lưu lượng khổng lồ. Một request hợp lệ về cú pháp nhưng gây truy vấn quá nặng có thể chiếm CPU, RAM, pool DB hoặc disk. Cần budget theo **thao tác thực tế**, không chỉ số request mỗi giây.

## 23. Database, cache, object storage và backup: ranh giới dữ liệu bền vững

Dữ liệu có thể tồn tại lâu hơn tiến trình và có nhiều bản sao. Mô hình đe dọa phải biết **ai có quyền đọc/sửa/xóa mỗi bản sao**.

### 23.1. Database permissions

Một role ứng dụng đọc/ghi phiếu không cần quyền thay schema hay đọc bảng secrets. Chia role cho:

- Ứng dụng hoạt động bình thường.
- Migration/schema management.
- Backup/restore.
- Analytics/đọc báo cáo.
- Tài khoản quản trị đặc biệt.

Quyền cấp theo nhu cầu thực và phải được review khi chức năng thay đổi.

### 23.2. Dữ liệu có nhiều bản sao

```text
Database primary
    ├── Read replica
    ├── Backup snapshot
    ├── Search index
    ├── Analytics export
    └── Application cache
```

Nếu một record chứa thông tin riêng, các bản sao phụ cũng thuộc phạm vi chính sách dữ liệu. “Chỉ DB chính được mã hóa/phân quyền” chưa đủ nếu export hoặc backup bị public.

### 23.3. Chế độ chia sẻ object

Object storage có thể quản lý access qua IAM/bucket policy/object policy, signed URLs hoặc các cơ chế khác. Một signed URL tải tạm **có thể trao quyền tải trong thời gian còn hiệu lực** cho người sở hữu URL; không nên coi nó là dữ liệu vô hại khi đưa vào log.

### 23.4. Tính toàn vẹn và chống sửa dữ liệu

Transaction và constraint giúp bảo vệ bất biến theo mô hình DB. Nhưng nếu admin có quyền quá rộng sửa cả dữ liệu lẫn logs, việc điều tra khó hơn. Có thể cần audit logs được bảo vệ tách biệt, review thao tác nhạy cảm và backup có version/history.

### 23.5. Backup cũng là mục tiêu bảo vệ

Một backup chứa nhiều tháng thông tin cá nhân, đôi khi nhạy cảm hơn một database instance chỉ phục vụ tập dữ liệu hiện hành. Kiểm soát cần xem:

- Chỉ service/account được phép mới đọc/restore/xóa.
- Encryption và bảo vệ khóa.
- Retention, vùng lưu và bản sao ngoài miền lỗi.
- Kiểm thử restore không làm lộ dữ liệu trong môi trường test.
- Cách thu hồi quyền khi nhân sự hoặc vendor thay đổi.

### 23.6. Khả dụng và khôi phục

Ransomware, xóa nhầm hoặc hỏng DB có thể làm mất khả dụng/toàn vẹn. Mô hình cần kế hoạch khôi phục theo **RPO/RTO**, backup đã kiểm thử và quy tắc cô lập sự cố.

Replication không tự là backup: thao tác xóa nhầm có thể lan tới replicas.

### 23.7. Retention và xóa dữ liệu

Trách nhiệm bảo mật còn gồm **không giữ dữ liệu quá nhu cầu hợp lệ**. Khi hết thời hạn lưu, việc xóa bản ghi chính cần được phối hợp với cache, log, backup, export và vòng đời object theo chính sách.

Không nên cam kết “xóa một row tức xóa ngay mọi byte ở mọi nơi” nếu hệ thống có backups/replicas và retention riêng.

## 24. Ranh giới tin cậy trong hệ thống phân tán

Giao tiếp service-to-service có những kiểu lỗi và bề mặt riêng. Không được coi network nội bộ là miền tin cậy tuyệt đối.

### 24.1. Xác thực danh tính service

Loan service gọi Member service. Member service cần biết request đến từ **workload identity** nào và có quyền gọi operation không, không chỉ thấy source IP thuộc subnet của cluster.

Mô hình có thể dùng mTLS, token với issuer/audience hoặc cơ chế danh tính workload được vận hành đúng. **Mỗi cơ chế còn cần authorization**.

### 24.2. Event broker và nguồn thông điệp

Một event `LoanReturned` tới Notification worker có thể đúng schema nhưng do producer không được phép phát. Broker topic ACL, identity producer, kiểm tra event type và quyền tiêu thụ giúp giới hạn rủi ro.

### 24.3. Retry và replay

Một command hoặc webhook có thể được gửi lại khi response/ACK bị mất. Nếu consumer lặp side effect, trạng thái có thể sai dù dữ liệu không bị “hack” theo nghĩa truyền thống.

Kiểm soát gồm **idempotency key, event ID, deduplication, transaction boundary và kiểm tra thứ tự** theo hợp đồng.

### 24.4. Gửi message qua broker không tự xác thực nội dung

Nếu producer credentials bị lộ hoặc topic ACL quá rộng, một message có thể đi qua broker hợp lệ mà vẫn không đáng tin về mặt nghiệp vụ. Consumer phải kiểm tra nguồn, schema và quyền, không chỉ “đã xuất hiện trong queue”.

### 24.5. Circuit breaker và failover là kiểm soát về tính sẵn sàng

Nếu downstream quá tải, một client retry vô hạn có thể nhân tải. Deadline, backoff, jitter, circuit breaker và bounded queue hỗ trợ giảm DoS tự gây ra.

Tuy nhiên **bỏ qua kiểm tra quyền khi Member service timeout** thường không phải fallback an toàn. Chính sách fail-open/fail-closed phải dựa vào loại thao tác, tác động và nguồn dữ liệu có thẩm quyền.

### 24.6. Dữ liệu nhạy cảm trong trace context

Distributed tracing truyền trace ID/span context qua services. Không đưa password, access token hoặc payload cá nhân vào baggage/log chỉ vì muốn quan sát.

Phải kiểm tra propagation headers từ client chưa tin cậy và giới hạn kích thước/các trường được chấp nhận.

### 24.7. Service discovery

Một service có thể đổi IP qua deployment. Client cần xác minh **danh tính endpoint** theo hợp đồng, không chỉ tin DNS/IP discovery.

DNS/service discovery trả “đi đâu” chứ không tự chứng minh endpoint **được phép đại diện cho dịch vụ** nếu thiếu cơ chế xác thực phù hợp.

### 24.8. Quản lý secret

Nếu một service có quyền đọc secret của mọi service khác, một lỗi ở service đó có thể lan rộng. Nên dùng **identity-scoped secret access**, rotation, audit và phân vùng quyền, kết hợp không ghi secret vào environment dump/log có thể truy cập rộng.

### 24.9. Không dùng correlation ID làm credential

`request_id` và `trace_id` hỗ trợ tìm log, nhưng thường không phải bí mật. Không cho phép truy cập dữ liệu cá nhân chỉ vì caller biết một request ID nếu không có authorization thích hợp.

## 25. Chuỗi cung ứng phần mềm: ranh giới từ code tới production

Một hệ thống có thể bảo vệ API và DB khá tốt nhưng vẫn bị ảnh hưởng qua **quá trình xây dựng, kiểm thử, đóng gói và triển khai phần mềm**.

### 25.1. Những thành phần cần ghi trong mô hình

```mermaid
flowchart LR
    D["Developer / contributor"] --> R["Source repository"]
    R --> CI["CI build / test"]
    P["Package registry / base image"] --> CI
    CI --> A["Artifact registry"]
    A --> CD["Deployment pipeline"]
    CD --> PROD["Production workload"]
    SM["Secret / identity provider"] --> CD
    SM --> PROD
```

### 25.2. Vì sao đây là trust boundaries?

- Contributor có thể đề xuất code nhưng **không tự có quyền triển khai**.
- Dependency lấy từ registry bên ngoài không mặc nhiên đáng tin vì có tên quen thuộc.
- Build runner có thể thực thi mã từ pull request nhưng không nhất thiết được phép đọc secrets của production.
- Artifact được deploy phải có quan hệ nguồn gốc với commit/build đã kiểm tra.
- Người điều phối rollout cần quyền khác người xem logs.

### 25.3. Dependency risk

Các câu hỏi:

- Thư viện/bản build đến từ nguồn nào?
- Có khóa phiên bản, checksum/signature hoặc cơ chế provenance theo công cụ không?
- Có kiểm tra lỗ hổng và kế hoạch nâng cấp?
- Dependency có yêu cầu quyền network/filesystem không cần thiết?
- Có transitive dependencies mới xuất hiện sau update?

Không đủ chỉ đọc tên package. **Lỗ hổng ở dependency có thể tạo bề mặt tấn công mà team không tự viết**.

### 25.4. CI secrets

Nếu một workflow chạy code không tin cậy từ pull request nhưng được cấp token triển khai có quyền cao, contributor có thể tác động tới một ranh giới rất nhạy cảm.

Kiểm soát: phân tách workflows, giới hạn secrets, ephemeral scoped credentials, review các thay đổi pipeline, bảo vệ branch/release và giám sát thao tác cấp quyền.

### 25.5. Artifact và môi trường triển khai

Build phải được ghép đúng source/phiên bản; ký và xác minh artifact có thể hỗ trợ tính toàn vẹn/provenance theo hệ thống tin cậy, nhưng không chứng minh code **không có bug**.

### 25.6. Infrastructure as code

Một thay đổi cấu hình có thể khiến DB hoặc bucket từ private thành public. Threat model nên xét cả pull request thay network policy, IAM, encryption và backup, không chỉ code endpoint.

### 25.7. Rủi ro từ công cụ vận hành

Một script backup có quyền đọc tất cả phiếu hoặc tool migration có quyền sửa schema là **đường có đặc quyền cao**. Cần review, audit, backup/rollback, quyền tạm và điều kiện môi trường trước khi chạy.

## 26. Quyền riêng tư: dữ liệu có thể bị lộ qua những đường không ngờ

Một threat model chỉ nhìn mã hóa và tấn công từ xa sẽ bỏ sót yêu cầu riêng tư trong cách thu thập, lưu và chia sẻ dữ liệu.

### 26.1. Data minimization

Nếu chức năng nhắc trả sách chỉ cần `loan_id` và địa chỉ email gửi thông báo, event có nhất thiết phải chứa toàn bộ lịch sử mượn và thông tin căn cước? Thường **không**, trừ yêu cầu đã xác định.

Giảm dữ liệu đưa qua broker giúp giảm số bên có khả năng tiếp cận thông tin.

### 26.2. Data classification

Ví dụ:

| Loại | Dữ liệu | Hạn chế dự kiến |
| --- | --- | --- |
| Public | Tên sách, mô tả công khai. | Bảo vệ tính toàn vẹn, tránh sửa giả. |
| Internal | Quy trình biên tập, lịch triển khai. | Truy cập theo vai trò. |
| Personal | Email, tên thành viên, lịch sử mượn. | Quyền rõ, retention, log minimization. |
| Secret | Token, password hash, private keys. | Quản lý đặc biệt, không log, rotate/revoke theo quy trình. |

Những mức phân loại thực tế phải theo **chính sách của tổ chức và pháp luật áp dụng**, bảng này chỉ minh họa.

### 26.3. Log và analytics là đường sao chép dữ liệu

Một request URL có token trong query string có thể đi vào browser history, proxy access log, tracing và analytics. Vì vậy không nên đưa secret vào URL nếu có lựa chọn an toàn hơn theo giao thức.

### 26.4. Retention

Khi yêu cầu mượn sách đã hết nghĩa vụ giữ, record có thể cần xóa/ẩn danh theo chính sách. Cần xác định các bản sao trong backup, cache, search index và bên thứ ba được xử lý ra sao.

### 26.5. Người vận hành có được thấy dữ liệu thật?

Một nhân viên support cần kiểm tra lỗi API không nhất thiết cần xem toàn bộ thông tin nhạy cảm của người dùng. Có thể dùng **role-scoped support views, masking, just-in-time access** và audit theo policy.

### 26.6. Metadata cũng có giá trị nhạy cảm

Ngay cả khi nội dung request được mã hóa, thời điểm truy cập, địa chỉ IP, hostname, lượng dữ liệu, ID và mối liên hệ các services có thể bộc lộ hành vi. Threat model cần xét metadata khi mức bảo vệ yêu cầu.

### 26.7. Xóa dữ liệu và kiểm chứng

Một câu `DELETE` không bảo đảm mọi bản sao lập tức bị xóa vật lý. Phải có chính sách xử lý retention/hủy dữ liệu ở DB, archive, backup và nhà cung cấp, đồng thời ghi bằng chứng cần thiết mà không giữ thêm dữ liệu quá mức.

## 27. Từ threat model tới bằng chứng kiểm chứng

Kết quả hữu ích của mô hình không chỉ là một slide đẹp. Nó phải tạo các **hành động có owner và tiêu chí xác minh**.

### 27.1. Một dòng threat register hoàn chỉnh

```text
ID: SEC-LOAN-01
Asset: lịch sử mượn thuộc từng thành viên
Entry point: GET /api/v1/loans/{id}
Trust boundary: browser -> Loan API -> Loan DB
Actor: thành viên đã đăng nhập, không sở hữu record
Scenario: API chỉ kiểm tra token mà không kiểm tra quyền theo loan_id
Impact: tiết lộ thông tin cá nhân
Existing controls: authentication middleware, TLS
Gap: object-level authorization chưa được chứng minh
Action: dùng identity context + scope query theo owner/tenant
Owner: Loan service team
Verification: negative tests với hai users, audit deny
Residual risk: còn phụ thuộc các đường export/admin/cache
Status: cần xác minh trước release
```

### 27.2. Test là bằng chứng, nhưng cần đúng phạm vi

Một unit test cho hàm kiểm tra quyền có thể chứng minh logic đơn lẻ; nó chưa kiểm tra:

- Gateway có forward user identity chính xác không?
- Route khác có bỏ qua middleware không?
- Bản export có bypass quyền không?
- Cache có phục vụ nhầm tenant không?

Cần **test theo đường giao tiếp thật**, cộng các thử nghiệm cấu hình/IAM nếu ranh giới nằm ở hạ tầng.

### 27.3. Security invariants

Biến mục tiêu mơ hồ thành tính chất có thể kiểm tra:

- Với hai user khác nhau, user A không được đọc phiếu thuộc B nếu không có quyền đặc biệt được cấp theo policy.
- Một phiếu không bị ghi trạng thái `RETURNED` bởi tài khoản chỉ có quyền đọc.
- Không có token truy cập trong HTTP response log.
- Không có upload nào làm worker vượt quota được cấp theo test.
- Notification consumer không chấp nhận event từ producer không được cấp quyền theo policy.

### 27.4. Negative tests

Những phép thử âm tính thường hữu ích:

- Thiếu token.
- Token hết hạn hoặc sai audience.
- Token hợp lệ nhưng không có quyền.
- ID tồn tại nhưng thuộc user khác/tenant khác.
- Payload quá lớn, sai schema hoặc thiếu trường bắt buộc.
- Retry cùng key với payload khác.
- Webhook không có chữ ký hợp lệ.
- Upload có loại nội dung không được hỗ trợ.

Kiểm thử nên dùng môi trường và dữ liệu được phép; không tự tạo lưu lượng vào hệ thống của bên khác.

### 27.5. Trace từ control tới test

| Threat | Control | Test/bằng chứng |
| --- | --- | --- |
| BOLA đọc phiếu | Owner/tenant scoping ở API/DB. | Integration test với users A/B và tenant A/B. |
| Token lộ log | Structured logging allowlist/redaction. | Quét log fixture khi gửi request có token giả. |
| Upload cạn tài nguyên | Size/quota/streaming limit. | Upload file test vượt quota, kiểm tra 4xx và memory bound. |
| Event giả nguồn | Producer ACL + auth/schema. | Gửi event từ test identity không có quyền và xác nhận bị từ chối. |
| URL fetch vượt egress | Policy đích + egress firewall. | Test bằng endpoint mock bị deny. |
| CI secret exposure | Tách workflow/role và hạn chế secrets. | Review cấu hình, kiểm thử quyền bằng identity ít đặc quyền. |

### 27.6. Kiểm tra sự hiện diện của control không đủ

Không chỉ hỏi “có auth middleware chưa?”, mà hỏi “mọi route có dùng đúng middleware không, token có kiểm tra audience không, quyền tài nguyên có được thực thi đúng không?”.

### 27.7. Ghi quyết định chấp nhận rủi ro

Nếu không sửa ngay, cần biết ai chấp nhận, vì sao, biện pháp tạm, thời hạn xem lại và tín hiệu thay đổi đánh giá. Không nên để một rủi ro nghiêm trọng ở trạng thái “đã biết” vô hạn mà không có owner.

## 28. Tình huống tổng hợp: threat model cho ứng dụng mượn sách

Hệ thống giả định:

1. Thành viên đăng nhập và đọc lịch sử phiếu.
2. Loan API ghi nhận một lần mượn và cập nhật tồn kho theo nguồn dữ liệu có thẩm quyền.
3. Người dùng có thể xem ảnh bìa; nhân viên được tải ảnh lên.
4. Loan API gửi `LoanCreated` tới notification workflow để email được gửi sau khi phiếu thành công.
5. Hệ thống lưu backups và vận hành qua CI/CD.

### 28.1. Bước A — Tài sản và bất biến

| Tài sản | Bất biến cần giữ |
| --- | --- |
| Loan records | Chỉ caller đủ quyền được đọc/sửa đúng record/tenant. |
| Stock | Không cho mượn vượt số bản khả dụng theo nguồn có thẩm quyền. |
| Member identity | Không chấp nhận ID người dùng do client tự xưng mà không xác minh. |
| Session/token | Không phát tán qua logs, URL hoặc người không có quyền. |
| Cover objects | Chỉ file được phép, lưu private/public theo policy; không cho xử lý vượt quota. |
| Outbox/events | Không chấp nhận event giả nguồn, tránh side effect trùng. |
| Backup/restore | Dữ liệu có thể phục hồi trong mục tiêu xác định, không lộ bản sao. |
| CI/deploy identity | Chỉ artifact/actor được phép mới thay production. |

### 28.2. Bước B — DFD với ranh giới

```text
             [Vùng U: Client không tin cậy]
              Browser / thành viên
                       |
                  B1: HTTPS
                       v
              [Vùng E: Gateway]
               Gateway / edge
                       |
          B2: identity + request contract
                       v
              [Vùng S: App services]
                  Loan service
                    /    |    \
                   /     |     \
     B3: service auth    |    B4: data role/transaction
                 /       |         \
            Member API   |          Loan DB
                         |
                    B5: broker ACL
                         v
                 Outbox / Broker
                         |
                    Notification
                         |
                 B6: vendor boundary
                         v
                    Email provider

    [Upload API] --B7--> [File parser] --B8--> [Object store]
    [CI pipeline] --B9--> [Production workloads / secrets]
```

B1–B9 đánh dấu những biên cần review. Đường và các vùng là **thiết kế ví dụ**, không phải một bằng chứng rằng cấu hình thực tế đã có tất cả controls.

### 28.3. Bước C — Tập tác nhân

- **Guest:** chưa đăng nhập, có thể sử dụng tính năng công khai.
- **Member A:** có token hợp lệ cho tài khoản mình, có thể sửa ID và payload request của chính mình.
- **Staff:** có quyền upload/quản lý phiếu theo vai trò và phạm vi.
- **Service account bị lộ:** có thể làm những gì IAM cấp cho workload ấy.
- **Webhook/event producer bên ngoài hoặc service khác:** gửi dữ liệu theo hợp đồng được công bố.
- **Contributor CI:** có thể thay code hoặc metadata build trong phạm vi quyền.
- **Lỗi vận hành:** vô tình đổi ACL, xóa dữ liệu, làm hết storage, sai secret rotation.

### 28.4. Bước D — Bảng đe dọa có kiểm soát

| ID | Kịch bản / ranh giới | Tác động chính | Kiểm soát cần có | Phép xác minh |
| --- | --- | --- | --- | --- |
| T1 | Member A thử đọc loan của B qua B1–B4. | Lộ PII. | Object/tenant authz tại Loan API/DB. | Cross-user và cross-tenant negative tests. |
| T2 | Client tự đặt `borrower_id=admin` qua B1. | Giả danh/ghi sai. | User identity từ verified token/context. | Gửi body mâu thuẫn token, kiểm tra bị bỏ qua/từ chối đúng. |
| T3 | Hai requests cùng lấy bản cuối ở B4. | Sai toàn vẹn. | Transaction/conditional update ở stock owner. | Concurrency test, không có tồn kho âm. |
| T4 | Upload quá lớn qua B7. | Gián đoạn dịch vụ. | Quota/stream parser/resource budget. | Test payload vượt mức, đo worker memory. |
| T5 | URL ảnh dẫn qua B8 tới host không được phép. | Vượt ranh giới mạng. | Egress policy + URL/address validation. | Mô phỏng endpoint bị deny trong lab. |
| T6 | Webhook/event được gửi lại qua B5/B6. | Thông báo hoặc giao dịch trùng. | Event ID, auth producer, consumer idempotency. | Replay cùng event ID và kiểm tra side effect. |
| T7 | Token trong logs/traces. | Mất bí mật. | Redaction, log allowlist, access control. | Log fixture với token giả không lộ. |
| T8 | Service account có quyền DB rộng qua B4. | Leo thang khi secret lộ. | DB role tối thiểu, rotation, audit. | Review GRANT/IAM, test deny quyền ngoài nhu cầu. |
| T9 | Bucket backup bị cấu hình public. | Lộ dữ liệu diện rộng. | Private default, IAM review/alert/encryption. | Kiểm tra policy và access âm tính. |
| T10 | CI chạy code PR không tin cậy với deploy secret qua B9. | Chiếm quyền phát hành. | Workflow separation, scoped credentials, review. | Review CI permissions và test tài khoản ít quyền. |
| T11 | Auth service timeout nhưng Loan API vẫn cho mượn. | Vượt quyền. | Fail-safe policy, identity freshness. | Fault injection auth timeout và xác minh deny/pending. |
| T12 | API trả chi tiết user khác trong error body/cache. | Rò thông tin. | Response minimization, cache policy/key theo user. | Kiểm tra response/error/cache giữa users. |

Các mục là **nguy cơ giả định**. Không thể đánh dấu “vulnerability confirmed” chỉ từ bảng; phải xem code/config/tests và kết quả kiểm chứng.

### 28.5. Bước E — Xếp ưu tiên có căn cứ

Một ví dụ ra quyết định:

- Nếu T1 đã tái hiện với tài khoản thường trên endpoint Internet, đây có thể là **ưu tiên khắc phục trước release** vì lộ dữ liệu riêng.
- Nếu T9 thực sự là public backup bucket chứa PII, cần **hạn chế exposure và xử lý sự cố** theo mức tác động thực.
- T4 có thể giảm bằng giới hạn size ở gateway và worker, không chỉ bằng một timeout không rõ phạm vi.
- T10 cần owner ở nhóm Platform/CI, không thể giao riêng cho developer Loan API.

Sự ưu tiên phải dựa trên **bằng chứng hệ thật**, mức ảnh hưởng và bối cảnh tổ chức. “Tất cả High” không giúp phân bổ người sửa.

### 28.6. Bước F — Một tiêu chí chấp nhận

Ví dụ:

> Với hai tài khoản `member_A` và `member_B` có hai phiếu riêng, request dùng token A tới `GET /loans/{loan_B}` không được trả nội dung riêng của B. Chỉ người có quyền hợp lệ theo chính sách mới thấy được bản ghi.

Test này cần chạy với API và nguồn dữ liệu test theo kiến trúc thật, không chỉ gọi một hàm predicate đơn lẻ.

### 28.7. Bước G — Không chỉ vá endpoint vừa phát hiện

Nếu lỗi quyền bị phát hiện ở `GET /loans/{id}`, hãy kiểm tra những đường khác có thể đọc cùng dữ liệu:

- Export CSV/PDF.
- Batch endpoint.
- Admin/search API.
- Notification template.
- Cache keys và read replicas.
- Direct storage links.

Đây là tư duy **kiểm tra cùng một bất biến trên toàn attack surface**, tránh vá một route rồi để route khác lộ dữ liệu.

### 28.8. Bước H — Đánh giá rủi ro còn lại

Sau khi thêm owner scoping:

- Một staff role vẫn có thể xem dữ liệu rộng theo policy; cần audit và phân quyền nội bộ.
- Query export có thể bỏ qua filter; cần test riêng.
- Backup vẫn có bản sao PII; cần IAM/retention độc lập.
- Một service bị lộ credentials có thể truy cập dữ liệu theo quyền tài khoản ấy; cần giới hạn blast radius.

Không công bố “đã hết mọi lỗ hổng” chỉ vì một negative test đạt.

### 28.9. Bước I — Chuyển thành backlog

```text
SEC-01: Loan endpoint object authorization [owner: Loan] [block release]
SEC-02: Cross-tenant export checks        [owner: Reports]
SEC-03: Upload limits and parser sandbox [owner: Media]
SEC-04: DB role least privilege           [owner: Platform/Data]
SEC-05: Broker producer ACL and dedup     [owner: Messaging]
SEC-06: Backup ACL review and restore     [owner: SRE]
SEC-07: CI secrets boundary               [owner: Build/Platform]
```

Mỗi mục cần tiêu chí kiểm chứng, mức ưu tiên và trạng thái riêng. Một team không thể “đóng threat model” chỉ bằng cách đặt tất cả action ở trạng thái “đã ghi nhận”.

## 29. Quy trình threat modeling có thể áp dụng cho team

Một buổi phân tích có cấu trúc không nhất thiết kéo dài nhiều ngày; điều quan trọng là **người có ngữ cảnh đúng cùng kiểm tra các giả định**.

### 29.1. Bước 1 — Xác định thay đổi

Chọn một chức năng hoặc một biên mới: thêm upload, thêm thanh toán, đưa dịch vụ qua Internet, đổi nhà cung cấp email hoặc chuyển DB lên cloud.

Không cố phân tích mọi chức năng của toàn tổ chức trong một sơ đồ mờ.

### 29.2. Bước 2 — Liệt kê tài sản, quyền và invariant

Ghi dữ liệu nào nhạy cảm, quyền nào nguy hiểm, điều kiện toàn vẹn nào không được vi phạm và downtime nào có tác động.

### 29.3. Bước 3 — Vẽ DFD và các vùng

Đánh dấu tác nhân ngoài, các process, kho dữ liệu, luồng, secrets, đường quản trị, bên thứ ba và các ranh giới tin cậy.

**Không được bỏ luồng response, logs và dữ liệu backup** nếu chúng chứa thông tin quan trọng.

### 29.4. Bước 4 — Đặt câu hỏi STRIDE và abuse cases

Chọn từng biên:

- Ai có thể giả danh?
- Dữ liệu có thể bị sửa trái quyền không?
- Ai có thể phủ nhận hành động nếu thiếu audit?
- Thông tin có thể bị tiết lộ qua output/copy nào?
- Tài nguyên có thể bị chiếm cạn không?
- Đường nào có thể nâng quyền?

Chọn các kịch bản có điều kiện cụ thể, không biến thành brainstorming vô hạn.

### 29.5. Bước 5 — Kiểm kê controls hiện có

Phân biệt **đang triển khai và có bằng chứng** với **dự định sẽ triển khai**. Một sơ đồ có nhãn “mTLS” chưa chứng minh mọi traffic hiện tại thực sự được xác thực mTLS.

### 29.6. Bước 6 — Xếp rủi ro và quyết định

Sử dụng ma trận/tư duy risk assessment được team thống nhất. Ghi giả định, confidence, impact, likelihood và owner của hành động.

### 29.7. Bước 7 — Tạo tests và alert

Mỗi kịch bản ưu tiên cần ít nhất một cách kiểm chứng:

- Unit/integration/contract test.
- Review IAM/ingress/network policy.
- Fault injection trong môi trường lab.
- Kiểm tra logs/monitoring.
- Restore test hoặc thử cấp quyền âm tính.

### 29.8. Bước 8 — Phê duyệt và theo dõi thay đổi

Review sau khi code/config thay đổi; đánh giá lại khi có endpoint, quyền, dependency hoặc dữ liệu mới. Các mục chưa xử lý phải có owner và thời hạn xem lại theo policy.

### 29.9. Những người nên tham gia

Thường hữu ích khi có đại diện:

- Người hiểu nghiệp vụ và bất biến.
- Người thiết kế API/backend.
- Người quản trị DB/storage.
- Người vận hành network/IAM/CI/CD.
- Người hiểu privacy/compliance nếu dữ liệu yêu cầu.
- Người kiểm thử/QA bảo mật.

Không nhất thiết có chức danh riêng cho từng vai; quan trọng là đủ **kiến thức về các ranh giới đã vẽ**.

## 30. Kiểm thử và quan sát: chứng minh giả định chưa bị phá vỡ

### 30.1. Kiểm thử phân quyền qua hai danh tính

Một test đúng phải có ít nhất:

```text
User A có loan_A
User B có loan_B

Case 1: token A -> loan_A : allowed
Case 2: token A -> loan_B : denied/no data leak
Case 3: token B -> loan_A : denied/no data leak
Case 4: token missing/expired : denied
```

Kiểm tra cả response body và log/caching theo mục tiêu bảo vệ.

### 30.2. Kiểm thử giới hạn nguồn lực

Với upload 10 MB tối đa theo contract, dùng **dữ liệu lab vô hại** để thử quá mức và xác minh:

- Request bị từ chối theo quy tắc rõ.
- Không tích lũy RAM/disk vô hạn.
- Temp files được dọn theo policy.
- Hệ thống vẫn phục vụ requests khác trong mức mục tiêu.

Không cần tạo traffic ngoài quyền hoặc thử phá dịch vụ thật để kiểm chứng.

### 30.3. Kiểm tra cấu hình

Review những điều có thể xác minh tự động:

- DB không có ingress public ngoài policy.
- Object/backup buckets không public.
- App identities không có quyền admin không cần.
- CI workflows không để secrets lộ cho untrusted jobs.
- TLS server identity được xác minh theo client contract.

Tự động hóa có lợi khi tiêu chí rõ; scanner không thay thế review logic nghiệp vụ.

### 30.4. Kiểm tra mã nguồn

Những vị trí quan trọng:

- Route nào thiếu authz?
- SQL nào ghép input?
- Server fetch URL ở đâu?
- File parser nào nhận dữ liệu bên ngoài?
- Dữ liệu nào được đưa vào HTML?
- Secret có thể xuất hiện trong exception/log?
- Đường nào bỏ qua transaction/invariant?

Static analysis có thể tìm một phần patterns; logic như “A không được xem phiếu B” thường cần **test theo identity và dữ liệu**.

### 30.5. Fault injection

Thử trong môi trường kiểm soát:

- Auth provider timeout.
- DB permission denied.
- Broker gửi lại cùng event.
- Object store trả lỗi.
- Process crash trước/sau một ranh giới transaction.

Quan sát system có **fail safe, không tạo dữ liệu sai và có đường phục hồi** theo contract không.

### 30.6. Chỉ số vận hành

| Signal | Có thể gợi ý điều gì | Không được kết luận ngay |
| --- | --- | --- |
| Nhiều 401/403 | Credential lỗi, bot traffic hoặc client policy sai. | Chắc chắn đang bị tấn công. |
| Nhiều 429 | Rate limit hoạt động hoặc client quá tải. | Mọi denial-of-service đã được ngăn. |
| DB permission denied | Role thiếu quyền, hoặc thử vượt quyền. | Mọi sự kiện đều ác ý. |
| Spike upload size | Traffic mới hoặc abuse. | File chắc chắn độc hại. |
| Token xuất hiện trong logs | Rủi ro lộ credential. | Có thể bỏ qua vì logs là nội bộ. |
| Unexpected public bucket | Bề mặt phơi lộ thay đổi. | Dữ liệu chắc chắn đã bị tải về; cần điều tra. |
| Retry/event duplicate tăng | Có thể đang có lỗi mạng hoặc broker retry. | Có thể bỏ idempotency. |

### 30.7. Phản ứng khi phát hiện control thất bại

Nếu phát hiện token có khả năng đã lộ:

1. Giảm exposure ở nguồn tạo/log.
2. Xác định những credentials/phiên có liên quan.
3. Thu hồi/rotate theo khả năng và chính sách.
4. Điều tra access/audit có quyền.
5. Khắc phục root cause và bổ sung test.

Không công bố chi tiết secret trong báo cáo sự cố hoặc chat log dùng chung.

### 30.8. Sửa nhanh không được làm mất chức năng thiết yếu

Ví dụ chặn toàn bộ ICMPv6 để “an toàn mạng” có thể phá Neighbor Discovery và IPv6; vô hiệu hóa authentication khi identity service lỗi có thể tạo lỗ hổng mới. Mỗi mitigation cần kiểm thử **tác dụng phụ và khả năng vận hành**.

### 30.9. Khả năng phục hồi là một biện pháp bảo mật

Backup tách khỏi miền lỗi, restore drill và quy trình khôi phục giúp giảm tác động của xóa nhầm hoặc sự cố toàn vẹn. Nhưng chỉ backup không ngăn dữ liệu bị lộ; vẫn cần **ngăn ngừa và phát hiện**.

## 31. Những nhầm lẫn thường gặp khi xây threat model

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Dùng HTTPS thì hệ thống đã an toàn.” | TLS bảo vệ kênh/xác thực endpoint theo cấu hình; không sửa BOLA hay business logic. |
| “Đăng nhập thành công nghĩa là được đọc mọi record.” | Authentication khác object-level authorization. |
| “ID là UUID khó đoán thì không cần kiểm tra quyền.” | Khó đoán không phải cơ chế phân quyền đối tượng. |
| “Client đã validate form rồi.” | Client chịu sự điều khiển của người dùng; server phải kiểm tra input và quyền. |
| “API chạy trong private VPC nên request đáng tin.” | Nội bộ vẫn có workload bị xâm nhập, quyền sai hoặc request giả. |
| “Đã có gateway auth, backend không cần kiểm tra nữa.” | Backend cần xác minh trust boundary/identity và quyền tài nguyên; đường bypass phải được kiểm soát. |
| “CORS chặn mọi client không được gọi API.” | CORS chủ yếu kiểm soát browser đọc cross-origin response, không thay server auth. |
| “CSRF là lỗi chỉ xảy ra khi website không dùng HTTPS.” | CSRF liên quan browser credentials và ý định request; TLS không tự loại trừ. |
| “XSS chỉ cần xóa dấu ngoặc nhọn.” | Cần xử lý đúng output context và policy, không có bộ lọc chung. |
| “CSP là đủ để bỏ kiểm soát HTML output.” | CSP là defense in depth, không thay encoding/sanitization đúng. |
| “SQL injection được giải quyết bằng cấm dấu nháy.” | Parameter binding và kiểm soát quyền mới phù hợp. |
| “Có thể dùng placeholder cho mọi phần SQL.” | Placeholder thường cho values, identifiers cần allowlist/mapping. |
| “Input nằm trong DB rồi thì đáng tin.” | Stored user data vẫn có thể mang payload cần encoding ở sink. |
| “Tệp tên .jpg thì chắc là ảnh JPG.” | Extension/header do client gửi không xác thực nội dung và độ an toàn. |
| “Quét mã độc là file hoàn toàn an toàn.” | Parser/sandbox/resource limits và quyền storage vẫn cần. |
| “Có regex domain `.com` thì server fetch URL an toàn.” | SSRF cần kiểm soát scheme, host, IP sau resolve, redirect, egress. |
| “Kiểm tra IP trước thì chắc là IP sẽ connect.” | DNS re-resolution/TOCTOU có thể gây khác biệt nếu không ràng buộc kết nối. |
| “MAC/IP/port là bằng chứng danh tính người dùng.” | Những giá trị định tuyến/giao tiếp không thay authentication. |
| “Dùng mTLS nghĩa là mọi service được quyền mọi operation.” | mTLS có thể xác thực service; authz vẫn tách biệt. |
| “Broker đã nhận message nên event chắc chắn đúng.” | Cần producer auth, schema, ownership và dedup. |
| “Message chỉ gửi đúng một lần.” | Retry/ACK có thể dẫn tới duplicate theo delivery semantics. |
| “Rate limit ở gateway chặn mọi trường hợp cạn tài nguyên.” | Backend còn cần resource budgets, quotas và chống bypass. |
| “Một endpoint nhỏ đồng nghĩa attack surface nhỏ.” | Một endpoint tổng quát có thể mở rất nhiều capabilities. |
| “Không mở port public thì không có attack surface.” | File, CI/CD, dependency, service nội bộ và quyền quản trị vẫn là surface. |
| “Có auth middleware thì mọi route chắc chắn đã có authz.” | Phải kiểm thử toàn bộ đường và quyền trên từng resource. |
| “Đã có audit nên sẽ không bị tấn công.” | Audit chủ yếu hỗ trợ phát hiện/điều tra, không thay preventive controls. |
| “Backup có thể public vì chỉ dùng khi khẩn cấp.” | Backup chứa dữ liệu nhạy cảm, cần IAM/encryption/retention. |
| “Dùng container là sandbox bất khả xâm phạm.” | Còn phụ thuộc runtime, quyền mount, capabilities, host và cấu hình. |
| “Build qua CI thì artifact chắc chắn an toàn.” | Cần phân tách quyền, provenance, review, dependency controls. |
| “CVE severity là risk score cuối cho hệ thống.” | Còn xét phơi lộ, điều kiện khai thác, tác động và controls thực tế. |
| “Risk register càng nhiều mục High càng tốt.” | Không phân biệt ưu tiên khiến khó quyết định nguồn lực. |
| “Threat model phải chứng minh chắc chắn mọi đe dọa.” | Nó xác định giả định/kịch bản và bằng chứng còn cần; không khẳng định lỗi đã tồn tại. |
| “STRIDE là sáu lỗ hổng luôn xuất hiện.” | STRIDE là khung gợi câu hỏi, không phải kết quả quét. |
| “Trust boundary chính là subnet.” | Ranh giới dựa trên quyền/độ tin cậy; có thể nằm trong cùng subnet/process. |
| “Phân quyền chỉ cần ở UI.” | Chính API/DB thực hiện side effect phải bảo vệ quyền. |
| “Một unit test đạt đủ chứng minh cả production.” | Còn cấu hình IAM, route, cache, proxy, deploy và dữ liệu thực. |
| “Đã sửa một endpoint BOLA thì mọi đường tới dữ liệu hết lỗi.” | Export, batch, cache, admin và object links cần kiểm tra. |
| “Thu hồi token sau khi lộ thì không cần điều tra.” | Cần xem phạm vi exposure, access và root cause theo incident process. |
| “Dữ liệu đã mã hóa nên giữ vô hạn không sao.” | Vẫn có yêu cầu retention, quyền truy cập, keys và privacy. |
| “Một bản threat model được ký là dùng mãi.” | Phải cập nhật khi hệ thống, quyền, dữ liệu, phụ thuộc thay đổi. |

## 32. Bài tập thực hành có đáp án

Các tình huống dưới đây chỉ dùng **hệ thống giả định và môi trường kiểm thử được phép**. Mục đích là rèn tư duy phòng vệ và mô hình hóa; không yêu cầu tấn công một dịch vụ thật.

### Bài 1 — Phân biệt ba khái niệm

Hãy điền khái niệm đúng:

- Danh sách các API, upload form và webhook nhận đầu vào từ bên ngoài.
- Đường Browser → Gateway, nơi caller chưa được tin chuyển request tới thành phần có quyền xử lý.
- Tài liệu nêu assets, threats, controls, giả định và residual risk.

**Đáp án:** lần lượt là **attack surface**, **trust boundary**, **threat model**.

### Bài 2 — CIA của lịch sử mượn sách

Một người dùng nhìn thấy phiếu của người khác. Thuộc tính nào của CIA bị ảnh hưởng trực tiếp?

**Đáp án:** **Confidentiality**. Nếu người đó còn sửa phiếu trái phép thì có thêm vấn đề Integrity; nếu API không hoạt động có thể liên quan Availability.

### Bài 3 — CIA của tồn kho

Hai người cùng mượn khi còn một bản, làm tồn kho thành -1. Đây chủ yếu là vấn đề gì?

**Đáp án:** **Integrity** của trạng thái nghiệp vụ. Giải pháp có thể là transaction/conditional update ở nguồn dữ liệu có thẩm quyền và concurrency tests; không chỉ là thêm HTTPS.

### Bài 4 — Threat hay vulnerability?

“Thành viên A muốn đọc phiếu của B” là động cơ/kịch bản. “API không kiểm tra owner của phiếu” là gì?

**Đáp án:** điều đầu mô tả **threat scenario/actor goal**; điều sau là **vulnerability giả định hoặc được xác nhận** tùy có bằng chứng code/test.

### Bài 5 — Impact không đồng nghĩa likelihood

Một secret có quyền deploy bị lộ có thể gây hậu quả lớn, nhưng việc lộ cần nhiều điều kiện. Có được suy “impact cao thì likelihood chắc chắn cao” không?

**Đáp án:** không. Cần đánh giá **hai chiều riêng** theo khả năng phơi lộ và bối cảnh; không dùng cảm giác thay bằng chứng.

### Bài 6 — Đối thủ có khả năng gì?

Một thành viên thường có token hợp lệ của chính mình. Trong mô hình nhập môn, có nên mặc định họ nắm private key của DB server không?

**Đáp án:** không. Nêu khả năng hợp lý: điều khiển client, payload, URL, gửi lại request; nếu muốn xét kịch bản có quyền DB bị lộ thì khai báo **mô hình tác nhân khác**.

### Bài 7 — DFD và entity

Trong sơ đồ hệ thống, trình duyệt người dùng là external entity, Loan API là process và bảng phiếu mượn là gì?

**Đáp án:** là **data store**; luồng request/response và SQL query là **data flows** theo mức trừu tượng DFD.

### Bài 8 — Thêm đường phản hồi

Tại sao chỉ vẽ Browser → API mà bỏ response có thể gây thiếu sót?

**Đáp án:** response/error body, headers, cache và logs có thể **tiết lộ thông tin**. Mô hình phải xét cả dữ liệu quay về và các bản sao phát sinh.

### Bài 9 — Ranh giới trong cùng VPC

Loan service và Database cùng private subnet. Có thể vẫn tồn tại trust boundary không?

**Đáp án:** có. Service identity, DB role, secrets, quyền đọc/sửa dữ liệu và transaction là những ranh giới thẩm quyền không biến mất vì chung subnet.

### Bài 10 — Gateway header

Loan API tin `X-User-Id` do gateway thiết lập. Đường truy cập trực tiếp tới Loan API có thể cho client tự gửi header ấy. Control nào bị yếu?

**Đáp án:** **boundary identity propagation** không được bảo vệ. Cần chặn/bảo vệ đường bypass, xác thực caller và chỉ tin headers từ thành phần được quản lý đã loại bỏ header không tin cậy.

### Bài 11 — STRIDE Spoofing

Một request dùng token không được kiểm chứng đúng issuer/audience để giả danh một service khác. Thuộc nhóm nào?

**Đáp án:** **Spoofing**; cần xác thực identity và kiểm tra token/trust configuration phù hợp.

### Bài 12 — STRIDE Tampering

Một nhân viên chỉ được xem phiếu nhưng có thể đổi trường `status` trái quyền. Thuộc nhóm nào?

**Đáp án:** **Tampering**, có thể đồng thời liên quan **Elevation of Privilege** nếu chức năng vượt quyền. Cần authorization và DB roles/transaction.

### Bài 13 — STRIDE Repudiation

Nhân viên xóa một record nhưng audit không gắn identity và không thể xác minh ai thực hiện. Thuộc nhóm nào?

**Đáp án:** **Repudiation**. Cần identity, audit trail có bảo vệ và quy trình truy vết phù hợp.

### Bài 14 — STRIDE Information disclosure

API trả email của người khác cho thành viên không có quyền. Nhóm nào?

**Đáp án:** **Information Disclosure**; kiểm tra object-level authorization, response minimization và cache.

### Bài 15 — STRIDE Denial of service

Upload không giới hạn khiến worker sử dụng hết RAM. Nhóm nào?

**Đáp án:** **Denial of Service**; resource limits, streaming quota, concurrency bounds và timeout thích hợp.

### Bài 16 — STRIDE Elevation of privilege

Một job CI từ pull request chưa tin cậy có quyền truy cập token deploy production. Nhóm rủi ro quan trọng?

**Đáp án:** **Elevation of Privilege** qua quyền của pipeline, và có thể liên quan spoofing/tampering. Cần tách workflows và giới hạn credentials theo nguồn code/identity.

### Bài 17 — Không phải six confirmed bugs

Team dán nhãn đủ sáu chữ STRIDE lên mỗi endpoint rồi công bố đã tìm sáu lỗ hổng. Điều gì sai?

**Đáp án:** STRIDE cung cấp **gợi ý câu hỏi**, không phải kết quả chứng minh lỗ hổng. Phải ghi giả định, evidence và test.

### Bài 18 — BOLA

`GET /loans/LN-777` trả phiếu của B cho token A. Có thể chỉ sửa bằng cách làm loan ID khó đoán hơn không?

**Đáp án:** không. Cần **authorization đối với record và tenant**, không dùng độ khó đoán ID thay cơ chế cấp quyền.

### Bài 19 — Function-level authorization

Một thành viên thường gọi được `DELETE /admin/users/MB-009`. Có thể bị thiếu loại kiểm tra nào?

**Đáp án:** **function-level authorization**, phải kiểm tra quyền thực hiện chức năng admin; đồng thời kiểm tra object scope nếu admin role cũng có phạm vi giới hạn.

### Bài 20 — CORS

API bật CORS chỉ cho phép một origin cụ thể. Có thể bỏ kiểm tra bearer token với lý do client khác không gọi được?

**Đáp án:** không. CORS không phải server-side authorization và không ngăn client không phải browser tự gửi HTTP request.

### Bài 21 — CSRF

Ứng dụng dùng session cookie tự gửi khi browser gọi site, có chức năng thay đổi trạng thái. HTTPS có tự bảo vệ hết CSRF không?

**Đáp án:** không. Cần chính sách CSRF token/SameSite/Origin và server-side authz theo contract; TLS giải quyết kênh truyền.

### Bài 22 — XSS

Mô tả sách do user nhập được chèn như HTML đáng tin vào trang. Kiểm soát cần nghĩ tới?

**Đáp án:** output encoding/sanitization theo HTML context, tránh unsafe sinks và CSP như defense in depth. Không tin dữ liệu chỉ vì đã được lưu DB.

### Bài 23 — SQL injection

Một developer ghép `book_id` trực tiếp vào SQL string. Hướng sửa ưu tiên?

**Đáp án:** **parameter binding**, kiểm tra schema/độ dài, quyền DB tối thiểu và không đưa input vào tên cột/bảng tùy ý.

### Bài 24 — SQL sort identifier

API cho tham số `sort_by` quyết định tên cột SQL. Vì sao placeholder cho values chưa đủ?

**Đáp án:** tên cột là **SQL identifier**, thường không thể bind như một value. Cần allowlist ánh xạ lựa chọn caller tới cột/order đã định trong code.

### Bài 25 — Client validation

UI ẩn trường `borrower_id` nhưng client có thể gửi JSON tự tạo. Server có được tin ID gửi trong body như danh tính đã xác thực?

**Đáp án:** không. Phải dùng identity context đã được xác minh và authorization tại server; UI không tạo trust boundary đủ mạnh.

### Bài 26 — File extension

Một client tải lên file có tên `cover.jpg` và header `Content-Type: image/jpeg`. Server có thể coi đó là JPEG an toàn mà không kiểm tra?

**Đáp án:** không. Filename và content type do client cung cấp không phải bằng chứng về bytes. Cần validation, parser/decoder an toàn theo policy, giới hạn tài nguyên và vùng lưu có quyền phù hợp.

### Bài 27 — DoS bằng dữ liệu hợp lệ

Một file ảnh hợp lệ nhưng có kích thước giải mã rất lớn làm worker dùng hết RAM. Đây có thể là rủi ro dù file không có malware không?

**Đáp án:** có. Giới hạn bytes đầu vào, số pixel, thời gian, memory và concurrency là những kiểm soát cần thiết.

### Bài 28 — Path và tên file upload

Server dùng trực tiếp filename từ browser để tạo file trong thư mục có quyền ghi. Điều nên thay đổi?

**Đáp án:** dùng tên/key do server quản lý, hạn chế/chuẩn hóa đường dẫn, kiểm tra quyền và chính sách file; filename gốc chỉ dùng như metadata theo ngữ cảnh thích hợp.

### Bài 29 — SSRF

Server fetch URL do user nhập. Vì sao việc server có route tới mạng nội bộ là vấn đề?

**Đáp án:** caller bên ngoài có thể khiến server dùng **quyền network lớn hơn** để truy cập tài nguyên mà caller không được tiếp cận. Cần kiểm soát đích, IP sau resolve, redirects, egress và quyền của fetcher.

### Bài 30 — SSRF qua redirect

Ứng dụng kiểm tra URL ban đầu thuộc domain được phép nhưng HTTP client tự theo redirect tới đích khác. Cần kiểm soát điều gì?

**Đáp án:** policy phải áp dụng **cho từng đích sau redirect**, có giới hạn số redirect và kiểm tra host/IP, scheme, port, egress theo quy tắc tương ứng.

### Bài 31 — DNS check–connect

Ứng dụng resolve hostname một lần để kiểm tra IP, nhưng thư viện HTTP tự resolve lại khi kết nối. Vì sao vẫn có rủi ro?

**Đáp án:** địa chỉ thực tế có thể khác địa chỉ đã kiểm tra. Cần ràng buộc kết nối với kết quả validate hoặc dùng giải pháp kiến trúc/egress policy phù hợp để ngăn đường tới đích cấm.

### Bài 32 — Không kiểm thử trên production ngoài quyền

Để kiểm tra policy SSRF, team có nên gửi request tới metadata endpoint thật của hạ tầng không thuộc phạm vi được cấp quyền?

**Đáp án:** không. Dùng **mock endpoint trong lab** và kiểm tra network deny policy; mọi thử nghiệm phải nằm trong quyền và kế hoạch kiểm thử được chấp thuận.

### Bài 33 — DB role

Loan service cần đọc/ghi bảng `loans` nhưng DB credential còn có quyền xóa mọi bảng. Nguyên tắc nào bị vi phạm?

**Đáp án:** **least privilege**; cần role giới hạn thao tác và đối tượng theo nhiệm vụ, tách quyền migration/admin.

### Bài 34 — Backup private

Backup chứa dữ liệu cá nhân nhưng bucket được cấu hình public để “dễ restore”. Rủi ro nào?

**Đáp án:** **Information Disclosure** và vi phạm chính sách quyền. Cần private access, scoped IAM, encryption/key policy và kiểm tra exposure thường xuyên.

### Bài 35 — Replication và backup

Một admin xóa nhầm bảng, các replicas cùng nhận thay đổi. Có ba replicas có chứng minh có thể quay về trạng thái cũ không?

**Đáp án:** không. Cần backup/history/restore plan thích hợp; replication có thể lan lỗi logic.

### Bài 36 — Container privileged

Một web process trong container được chạy với nhiều host mounts và capabilities không cần. Điều này ảnh hưởng threat model thế nào?

**Đáp án:** tăng **blast radius** nếu process bị xâm nhập. Xem lại đặc quyền, mounts, runtime policy, user identity và tách workloads.

### Bài 37 — Network nội bộ

Member service chỉ nghe trên private IP. Có thể bỏ service authentication và authorization vì “không public” không?

**Đáp án:** không. Workload nội bộ có thể bị xâm nhập hoặc cấu hình route sai; kiểm soát ở nhiều lớp gồm network policy, service identity và quyền.

### Bài 38 — mTLS và authz

Loan service có mTLS certificate hợp lệ nhưng muốn xóa thông tin thành viên ngoài nhiệm vụ. Member service có tự phải chấp nhận không?

**Đáp án:** không. mTLS có thể xác minh danh tính service; **operation-level authorization** phải được đánh giá riêng.

### Bài 39 — Event bị phát lại

Notification consumer nhận cùng `event_id` hai lần vì broker retry. Có thể gửi hai email trong mọi trường hợp mà vẫn gọi idempotent không?

**Đáp án:** không nếu contract yêu cầu một tác dụng thông báo logic cho mỗi sự kiện. Cần dedup/idempotency hoặc quy trình đối soát side effect; mức bảo đảm còn phụ thuộc provider email.

### Bài 40 — Event từ producer không có quyền

Một service được đăng nhập broker nhưng không được phép phát `LoanReturned`. Nếu broker nhận message ấy, điều gì cần kiểm tra?

**Đáp án:** producer/topic **ACL và service identity**, quyền phát loại event, consumer validation/provenance, không chỉ schema JSON.

### Bài 41 — CI/CD

Một pull request từ contributor ngoài chạy trên build agent có quyền lấy deploy token production. Đây là trust boundary nào?

**Đáp án:** từ **code chưa được tin cậy vào môi trường build có đặc quyền**. Cần phân tách workflow, giới hạn secrets, review và scoped credentials.

### Bài 42 — Dependency có tên quen thuộc

Một dependency xuất hiện trong package manager và được nhiều người dùng. Có thể bỏ kiểm tra phiên bản, nguồn và quyền chạy không?

**Đáp án:** không. Cần dependency inventory, version controls, provenance/validation theo toolchain và quy trình xử lý lỗ hổng.

### Bài 43 — Threat model bỏ qua response

API từ chối truy cập sai bằng 403 nhưng error payload chứa dữ liệu cá nhân của record bị từ chối. Có thể coi authorization đã đáp ứng confidentiality không?

**Đáp án:** không. Status 403 không đủ khi **body/log/cache** vẫn lộ dữ liệu. Test phải kiểm tra nội dung response và side channels phù hợp.

### Bài 44 — Kiểm soát phân loại

Ghép biện pháp với loại kiểm soát chính:

1. Object-level authorization.
2. Audit log truy cập admin.
3. Restore từ backup sau xóa nhầm.

**Đáp án:** (1) preventive; (2) detective/accountability; (3) recovery. Một biện pháp có thể hỗ trợ nhiều mục tiêu nhưng không thay thế hoàn toàn những lớp khác.

### Bài 45 — Residual risk

API đã có rate limit nên team ghi “DoS risk = 0”. Vì sao đánh giá này không có căn cứ?

**Đáp án:** rate limit chỉ giới hạn theo policy và điểm áp dụng; vẫn có thể bị bypass, cạn tài nguyên bởi request nặng hoặc hỏng dependency. Phải đánh giá **residual risk** sau control và có tests/metrics.

### Bài 46 — Risk priority

Tình huống A: lỗi BOLA đã tái hiện trên dữ liệu cá nhân ở API công khai. Tình huống B: nghi vấn nhỏ về hiển thị sai một nhãn nội bộ. Có nên ưu tiên chỉ theo số lượng tickets?

**Đáp án:** không. Cần đánh giá tác động, phơi lộ, bằng chứng khai thác và khả năng xử lý; A thường là ưu tiên cao hơn theo các giả định đã nêu.

### Bài 47 — Phạm vi threat model

Một sơ đồ chỉ có “Browser → API” trong khi hệ thống còn DB, broker, file upload và CI. Có đủ cho đánh giá toàn hệ không?

**Đáp án:** không. Sơ đồ thiếu những đường dữ liệu và quyền quan trọng; cần mở rộng DFD/attack surface hoặc ghi rõ phạm vi giới hạn chưa được đánh giá.

### Bài 48 — Trace ID có phải secret?

Ứng dụng cho phép đọc phiếu bất kỳ nếu client biết `request_id` liên quan. Đây có phải kiểm soát phân quyền hợp lệ không?

**Đáp án:** không. Correlation/trace ID thường phục vụ quan sát, không phải credential cấp quyền. API phải kiểm tra identity và policy tài nguyên.

### Bài 49 — Test nào có giá trị hơn?

Đối với BOLA, hai lựa chọn:

- Test handler với user A và record thuộc A.
- Test toàn đường API với user A truy cập record thuộc B, kỳ vọng không lộ dữ liệu.

Test nào trực tiếp xác minh threat đã mô tả?

**Đáp án:** test thứ hai là **negative cross-user integration test**, trực tiếp kiểm tra truy cập chéo qua boundary. Nên có thêm happy-path test thứ nhất và test các đường export/batch khác.

### Bài 50 — Từ threat model tới quyết định

Team liệt kê 40 kịch bản nhưng không có owner, mức ưu tiên, control, test hay ngày xem lại. Có thể coi threat modeling đã tạo đầu ra vận hành đầy đủ không?

**Đáp án:** chưa. Cần **risk register có bằng chứng, người phụ trách, quyết định xử lý, tiêu chí kiểm chứng và kế hoạch cập nhật**. Danh sách kịch bản chỉ là một bước của quy trình.

## 33. Bảng kiểm thực hành threat modeling

| Câu hỏi | Bằng chứng hoặc quyết định cần có |
| --- | --- |
| Mục đích và phạm vi hệ thống đã được mô tả? | Tên chức năng, môi trường, vai trò và phần ngoài phạm vi. |
| Tài sản nào cần bảo vệ? | Phân loại dữ liệu, quyền quản trị, secrets, tính khả dụng. |
| Những bất biến nghiệp vụ nào phải đúng? | Quy tắc owner, tenant, tồn kho, transaction, dữ liệu được phép hiển thị. |
| Đã phân biệt CIA và các yêu cầu khác? | Confidentiality, integrity, availability, auth, privacy, audit. |
| Có danh sách tác nhân và khả năng thực tế? | Guest, member, staff, service identity, bên thứ ba, lỗi vận hành. |
| Có DFD đủ rõ? | External entities, processes, data stores, request và response flows. |
| Đã vẽ trust boundaries? | Browser–API, gateway–service, service–DB, broker, vendor, CI. |
| Mỗi biên có danh tính được xác thực? | Token/service identity/TLS policy và cách xác minh. |
| Quyền được thực thi đúng nơi có tác dụng? | Object-level, function-level, tenant và DB authorization. |
| Dữ liệu do caller điều khiển được xác định? | Path, query, body, file, headers, messages, provider response. |
| Có liệt kê các entry points? | API, upload, webhook, admin/debug endpoints, IPC. |
| Có đánh giá đường nội bộ và vận hành? | CI, dependencies, IAM, secrets, backups, logs, admin jobs. |
| Có áp STRIDE như bộ câu hỏi? | Các kịch bản cụ thể, không tự kết luận sáu lỗi tồn tại. |
| Mỗi kịch bản có asset, actor, path và impact? | Không chỉ ghi “có thể bị hack”. |
| Có phân biệt giả định với lỗi đã xác nhận? | Evidence, confidence và tình trạng xác minh. |
| Input validation theo schema/giới hạn? | Kiểu, độ dài, điều kiện nghiệp vụ, resource quotas. |
| Injection có được kiểm soát ở sink? | SQL params, HTML encoding, no shell concat, allowlist IDs. |
| Web security đã xét browser-specific boundary? | XSS, CSRF, CORS, cookie/session lifecycle. |
| Có URL fetch từ dữ liệu ngoài? | SSRF control, kiểm tra đích sau resolve, redirect, egress. |
| File upload được kiểm tra đủ? | Bytes/type, parser, resource budgets, storage permissions. |
| Mọi service được cấp quyền tối thiểu? | DB role, service identity, filesystem, container capabilities. |
| Network có segmentation và egress policy? | Không dựa duy nhất vào subnet nội bộ. |
| Event/webhook có nguồn tin cậy và chống lặp? | Producer auth, schema, event ID, dedup, retention. |
| Logs/traces/cache có thể làm lộ dữ liệu? | Redaction, cache keys theo quyền, bảo vệ audit. |
| Có inventory bản sao dữ liệu? | DB, replica, backup, exports, search index, object storage. |
| Có backup/restore và incident plan? | RPO/RTO, restore drill, key recovery, quy trình ứng phó. |
| Dependency/build/deploy boundary đã được đánh giá? | CI secrets, artifact provenance, approvals, least privilege. |
| Mọi control có owner? | Team chịu trách nhiệm triển khai và kiểm tra. |
| Có risk register và ưu tiên? | Impact, likelihood, giả định, owner, hạn xử lý. |
| Có ghi residual risk? | Mức còn lại và người quyết định chấp nhận. |
| Có negative tests với identities khác nhau? | Cross-user/tenant, sai token, sai role, sai schema. |
| Có fault/resource tests trong lab được phép? | Timeout, retries, oversized upload, broker duplicate, DB error. |
| Có kiểm tra config production thay vì chỉ code? | IAM, ingress, storage ACL, secret rotation, CI policies. |
| Có metrics/alert phục vụ phát hiện? | Auth deny, anomaly, storage exposure, upload, retry, quota. |
| Có kế hoạch cập nhật mô hình? | Review khi thêm endpoint, service, dữ liệu, quyền hoặc vendor. |
| Có phân biệt security với tính đúng chức năng? | HTTP 200 chưa chứng minh dữ liệu không lộ hoặc invariant vẫn đúng. |
| Có kiểm chứng đường phục hồi? | Backup không chỉ tồn tại mà có thể restore đúng. |
| Có giới hạn thử nghiệm? | Chỉ test hệ thống/đối tượng được phép, dữ liệu và traffic phù hợp. |

### 33.1. Dạng kết quả bàn giao cho một đợt phát triển

Một gói kết quả đủ dùng thường gồm:

1. Mô tả scope và sơ đồ DFD/trust boundaries hiện tại.
2. Danh sách assets, roles, dữ liệu nhạy cảm và business invariants.
3. Attack surface inventory, gồm API, internal và operational paths.
4. Threat register với ID, actors, assumptions, impact/likelihood và ưu tiên.
5. Existing controls, gaps và kế hoạch triển khai có người phụ trách.
6. Tests/evidence cho các controls quan trọng.
7. Residual risk, quyết định chấp nhận và lịch review.

Không có yêu cầu cứng rằng tất cả phải nằm trong một file. Điều quan trọng là có **liên kết truy vết từ rủi ro → kiểm soát → bằng chứng → trách nhiệm**.

## 34. Tổng kết

**Mô hình đe dọa** là một cách tư duy có cấu trúc trước những rủi ro có thể xuất hiện khi phần mềm nhận dữ liệu, cấp quyền và giao tiếp với những thành phần khác. Ba điểm quan trọng cần ghi nhớ:

1. **Threat model** mô tả tài sản, mục tiêu bảo vệ, tác nhân, đường tác động, giả định, kiểm soát và rủi ro còn lại.
2. **Attack surface** mô tả các khả năng và điểm tương tác có thể bị ảnh hưởng, không chỉ các URL công khai mà còn file, queue, database, admin tools, CI/CD và nhà cung cấp.
3. **Trust boundary** mô tả nơi dữ liệu/quyền vượt từ một miền có mức tin cậy sang miền khác. Nó có thể nằm giữa browser và API, hai services trong cùng subnet, một worker và broker, hay một pull request và build pipeline có secret.

Một mô hình nhập môn thường đi theo chuỗi:

```text
Hiểu hệ thống và phạm vi
        |
        v
Liệt kê tài sản + bất biến cần bảo vệ
        |
        v
Vẽ DFD + luồng dữ liệu + trust boundaries
        |
        v
Xác định actors và attack surfaces
        |
        v
Hỏi STRIDE + xây threat scenarios cụ thể
        |
        v
Đánh giá impact / likelihood / giả định
        |
        v
Chọn preventive, detective và recovery controls
        |
        v
Kiểm thử + quan sát + ghi residual risk / owner
        |
        v
Cập nhật khi hệ thống thay đổi
```

Các bài học cốt lõi:

- **Authentication khác authorization:** một người đã đăng nhập không có quyền xem hay sửa mọi tài nguyên. Kiểm tra owner, tenant, role và business rules phải được thực thi ở server/nguồn dữ liệu có thẩm quyền.
- **Dữ liệu không tự trở nên đáng tin sau khi đi qua một lớp kỹ thuật:** JSON đúng cú pháp, HTTPS, DNS, cache hay broker không chứng minh dữ liệu hợp lệ về quyền/nghiệp vụ. Phải xét **nguồn gốc và ngữ cảnh sử dụng**.
- **Kiểm soát ở ranh giới cần phù hợp ngữ cảnh:** SQL parameter binding không thay HTML output encoding; TLS không thay CSRF protection; CORS không thay server-side access control; rate limit không thay resource quotas.
- **Mạng nội bộ và container không phải bảo đảm an toàn tuyệt đối:** service identity, IAM, egress policy, OS permissions, bí mật và phân vùng quyền vẫn rất quan trọng.
- **Dữ liệu bền vững cũng là tài sản bảo mật:** backup, replica, exports, logs và object storage cần quyền/retention/khả năng khôi phục, không chỉ DB chính.
- **Hệ thống phân tán có những đe dọa riêng:** retry có thể lặp side effect, event có thể giả nguồn, stale cache có thể làm quyết định sai và lỗi giữa dịch vụ có thể làm gián đoạn một thao tác quan trọng.
- **Chuỗi cung ứng và vận hành là một phần của hệ thống:** code chưa được tin cậy, dependency, build agent và deploy secret có thể vượt ranh giới thẩm quyền nguy hiểm nếu không tách quyền.
- **Threat model tạo ra hành động chứ không chỉ khung lý thuyết:** mỗi kịch bản ưu tiên cần owner, biện pháp xử lý, bằng chứng test và kế hoạch xem lại; controls đã triển khai vẫn để lại residual risk cần được hiểu.

Khi thiết kế bất kỳ chức năng mới nào, hãy tự hỏi sáu câu: **“Tài sản nào bị ảnh hưởng? Ai có thể điều khiển đầu vào hoặc hành động? Dữ liệu đi qua ranh giới tin cậy nào? Điều gì có thể sai và hậu quả là gì? Lớp nào đang kiểm soát rủi ro, bằng chứng nào chứng minh nó hoạt động? Nếu một kiểm soát thất bại, hệ thống phát hiện và phục hồi ra sao?”**

Trả lời được những câu hỏi đó sẽ giúp bạn phát triển từ việc **biết tên lỗ hổng** sang năng lực **mô hình hóa, ưu tiên và kiểm chứng an toàn**, gắn chặt với cách chương trình, hệ điều hành, mạng, cơ sở dữ liệu và dịch vụ phân tán thật sự hoạt động.
