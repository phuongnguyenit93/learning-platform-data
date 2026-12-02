# Chuyển yêu cầu nghiệp vụ thành khả năng mà API cần cung cấp

> **Chương:** Xác định nhu cầu tích hợp và phạm vi hợp đồng  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

API là **hợp đồng giao tiếp giữa các hệ thống**. Một hợp đồng có giá trị khi những thao tác, dữ liệu và kết quả mà nó cam kết giúp các bên hoàn thành một mục tiêu nghiệp vụ cụ thể. Vì vậy, thiết kế API không bắt đầu từ việc liệt kê `GET`, `POST` hay đặt tên URL, mà từ việc biến nhu cầu thực tế thành những **khả năng (capabilities)** được mô tả rõ ràng, có ranh giới trách nhiệm và có thể kiểm chứng.

Sau bài này, bạn có thể:

1. Phân biệt yêu cầu nghiệp vụ, ca sử dụng, khả năng API và đặc tả endpoint.
2. Phân rã một mục tiêu nghiệp vụ thành hành vi mà hệ thống cung cấp API thực sự cần cam kết.
3. Nhận diện thao tác, dữ liệu, quy tắc, trạng thái, lỗi, quyền truy cập và yêu cầu phi chức năng của mỗi khả năng.
4. Xây dựng danh mục khả năng, ánh xạ tới HTTP hoặc sự kiện, xác định ưu tiên và phạm vi phiên bản đầu tiên.
5. Liên kết từng khả năng với tiêu chí chấp nhận để tránh thiết kế thừa, thiếu hoặc sai ngữ nghĩa nghiệp vụ.

## 1. Phân biệt nhu cầu, khả năng và giao diện API

Giả sử một nền tảng bán hàng nói: **“Không được nhận đơn khi hàng trong kho không đủ.”** Đây là yêu cầu nghiệp vụ; nó chưa cho biết phải cung cấp API nào.

Một cách chuyển đổi hợp lý:

| Tầng mô tả | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Mục tiêu nghiệp vụ** | Kết quả nào cần bảo đảm? | Không bán vượt số lượng hàng có thể phân bổ. |
| **Ca sử dụng** | Ai làm gì, khi nào, trong tình huống nào? | Khi người mua xác nhận thanh toán, dịch vụ checkout yêu cầu giữ hàng cho đơn. |
| **Khả năng API** | Hệ thống cung cấp phải làm được việc gì cho hệ thống gọi? | Giữ một lượng tồn kho theo yêu cầu và trả kết quả giữ thành công hoặc không đủ hàng một cách nhất quán. |
| **Hợp đồng giao tiếp** | Bên gọi gửi gì, nhận gì, có thể tin vào điều gì? | Mã lần checkout, danh sách SKU/số lượng, mã giữ hàng, trạng thái, thời điểm hết hạn, mã lỗi. |
| **Giao diện cụ thể** | Diễn đạt hợp đồng qua giao thức nào? | `POST /v1/inventory-reservations` và `GET /v1/inventory-reservations/{id}`. |
| **Tiêu chí chấp nhận** | Làm sao chứng minh lời hứa được thực hiện? | Hai yêu cầu đồng thời không thể cùng giữ vượt lượng tồn khả dụng; retry không giữ hàng hai lần. |

**Khả năng** là một hành vi có ý nghĩa nghiệp vụ mà bên cung cấp cho phép bên sử dụng thực hiện hoặc quan sát. **Endpoint** là một điểm truy cập cụ thể để thực hiện một phần hoặc toàn bộ khả năng ấy. Không có quy tắc “một yêu cầu nghiệp vụ = một endpoint”: một khả năng có thể cần nhiều tương tác, và một endpoint có thể phục vụ nhiều kịch bản liên quan.

Ví dụ, chỉ có `GET /stock/{sku}` là **chưa đủ** để thực thi “không bán vượt tồn”: số lượng trả về có thể thay đổi ngay sau khi đọc. Khả năng cốt lõi là **giữ/phân bổ hàng theo cơ chế kiểm soát đồng thời** do hệ thống có thẩm quyền quản lý tồn kho thực hiện.

## 2. Làm rõ yêu cầu trước khi chuyển đổi

Một phát biểu nghiệp vụ thường còn chứa các khái niệm chưa xác định: “ngay lập tức”, “đơn hợp lệ”, “khách hàng được phép”, “không trùng”, “đủ hàng”. Nếu chuyển thẳng thành API, mỗi nhóm có thể hiểu một cách.

### 2.1. Viết yêu cầu theo kết quả quan sát được

So sánh hai cách viết:

| Câu nói ban đầu | Yêu cầu nghiệp vụ rõ hơn |
| --- | --- |
| “Đồng bộ khách hàng.” | Khi hồ sơ khách hàng được xác minh, hệ thống CRM cung cấp mã định danh và các thuộc tính đã được phép chia sẻ cho hệ thống chăm sóc khách hàng. |
| “Cần API tìm sản phẩm nhanh.” | Khi người mua nhập mã SKU, ứng dụng phải hiển thị sản phẩm tương ứng theo quyền truy cập và độ mới dữ liệu đã thống nhất. |
| “Thanh toán không trùng.” | Khi dịch vụ đặt hàng gửi lại cùng một ý định thu tiền do timeout, hệ thống thanh toán không được ghi nhận giao dịch thu tiền thứ hai cho ý định đó. |
| “Kho không được hết hàng âm.” | Khi nhiều giao dịch đồng thời giữ cùng SKU, tổng số lượng đang được phân bổ không được vượt lượng tồn có thể bán. |

Yêu cầu tốt thường có **tác nhân**, **điểm kích hoạt**, **điều kiện**, **kết quả** và **quy tắc bất biến**. Các định lượng về tải, độ trễ hoặc độ mới dữ liệu cần được xác nhận từ thực tế, không tự gắn số liệu vào lời hứa của API.

### 2.2. Bốn nguồn thông tin cần kết hợp

- **Mục tiêu và chỉ số nghiệp vụ:** cần giảm điều gì, tăng điều gì, tuân thủ điều gì; ví dụ giảm đơn bị hủy vì hết hàng.
- **Quy trình thực tế và ca sử dụng:** ai kích hoạt, hệ thống nào tham gia, bước nào có thể lỗi, ai xử lý ngoại lệ.
- **Quy tắc và dữ liệu nghiệp vụ:** quyền sở hữu dữ liệu, trường bắt buộc, trạng thái hợp lệ, điều kiện sửa/hủy, cách định danh duy nhất.
- **Bối cảnh vận hành:** hệ thống hiện có, giới hạn đối tác, lưu lượng, dữ liệu nhạy cảm, kỳ vọng thời gian và cách khắc phục khi mất kết nối.

Với mỗi phát biểu còn mơ hồ, ghi rõ đó là **sự thật đã được xác nhận**, **giả định cần kiểm chứng** hay **câu hỏi mở có người chịu trách nhiệm trả lời**. Ví dụ “giữ hàng có hiệu lực 15 phút” chỉ được coi là yêu cầu khi bộ phận nghiệp vụ đã chốt, không vì lập trình viên chọn giá trị timeout dễ triển khai.

### 2.3. Xác định đúng ranh giới trách nhiệm

Trước khi thêm khả năng vào danh mục API, hỏi:

1. Hệ thống nào là **nguồn có thẩm quyền** quyết định kết quả? Ví dụ hệ thống kho quyết định giữ hàng, hệ thống thanh toán xác nhận giao dịch đã ghi nhận.
2. Bên nào sở hữu **quy tắc bất biến** và có thể cập nhật nó an toàn trong điều kiện đồng thời?
3. Bên gọi cần **ra lệnh**, **tra cứu** hay **được thông báo**? Ba nhu cầu này thường dẫn tới cách giao tiếp khác nhau.
4. Có bước nào là quyết định nội bộ của provider, không cần mở thành một lời gọi công khai?
5. Bên gọi thực sự cần biết kết quả gì để tiếp tục quy trình, và vào lúc nào?

Không nên yêu cầu consumer tự đọc tồn kho rồi trừ số lượng ở hệ thống riêng nếu provider mới là nơi kiểm soát tồn kho. Việc đẩy quy tắc cốt lõi qua ranh giới hệ thống tạo ra nguy cơ xung đột dữ liệu và khó bảo đảm tính nhất quán.

## 3. Quy trình chuyển đổi yêu cầu thành danh mục khả năng

Có thể làm theo bảy bước; mỗi bước để lại một đầu ra có thể thảo luận với nghiệp vụ và kỹ thuật.

### Bước 1 — Chọn một kết quả nghiệp vụ cụ thể

Viết thành một câu có thể kiểm chứng, chẳng hạn: “Một lần checkout hợp lệ chỉ được xác nhận khi toàn bộ mặt hàng cần thiết đã được giữ; nếu không đủ hàng, hệ thống cho biết lý do để người mua sửa giỏ.” Tránh ghép nhiều kết quả không liên quan vào một yêu cầu chung chung.

### Bước 2 — Phác họa tình huống và các biến thể

Ghi rõ tác nhân, sự kiện kích hoạt, điều kiện trước, kết quả thành công và tối thiểu các tình huống lỗi quan trọng. Với giữ hàng: còn hàng, không đủ hàng, yêu cầu lặp, khách bỏ giỏ, yêu cầu hết hạn, hai lần checkout tranh cùng SKU.

### Bước 3 — Trích xuất các hành vi mà provider phải cung cấp

Sử dụng cách diễn đạt **động từ nghiệp vụ + đối tượng + kết quả cam kết**:

- *Giữ* số lượng hàng cho một lần checkout, có kiểm tra điều kiện tồn kho.
- *Tra cứu* trạng thái giữ hàng theo định danh ổn định.
- *Giải phóng* lượng hàng đã giữ khi ý định mua bị hủy và còn được phép giải phóng.
- *Kết thúc hiệu lực* của yêu cầu giữ hàng hết hạn theo quy tắc nghiệp vụ.
- *Thông báo* khi trạng thái giữ hàng đổi theo những sự kiện consumer cần biết.

Trong danh mục đầu tiên, **chưa cần quyết định ngay URL, HTTP method hoặc tên class**. Mục đích là xác định hợp đồng hành vi, tránh tự giam bài toán vào CRUD.

### Bước 4 — Gắn dữ liệu, điều kiện và trạng thái vào từng khả năng

Với khả năng “giữ hàng”, ghi: cần mã lần checkout, SKU, số lượng và ngữ cảnh kho; chỉ chấp nhận số lượng dương; chỉ giữ được phần hàng còn có thể phân bổ; trả mã giữ hàng và trạng thái; có quy tắc hết hạn. Xác định ai tạo định danh, cách phân biệt ý định mới với retry của ý định cũ, và tính duy nhất được giữ trong phạm vi nào.

### Bước 5 — Tìm những lời hứa ngầm về lỗi và độ tin cậy

Nếu bên gọi có thể timeout, khả năng “giữ hàng” còn cần **cách xác định kết quả sau khi response bị mất**. Nếu hai yêu cầu đến đồng thời, provider cần bảo toàn bất biến tồn kho. Nếu quá tải, caller cần hành vi giới hạn tốc độ và phục hồi an toàn. Các điều kiện này là một phần thiết yếu của khả năng, không phải chi tiết phụ có thể để cuối dự án.

### Bước 6 — Chọn cơ chế phơi bày khả năng và ranh giới hợp đồng

Xác định thao tác nào phù hợp với request–response, thao tác nào cần xử lý bất đồng bộ hoặc sự kiện. Sau đó mới quyết định tài nguyên, đường dẫn, phương thức HTTP, schema request/response, mã lỗi và chính sách phiên bản.

### Bước 7 — Ưu tiên và liên kết với phép thử chấp nhận

Mỗi khả năng phải truy ngược được về nhu cầu ban đầu và có tiêu chí kiểm thử. Những khả năng không phục vụ ca sử dụng hiện tại, chưa có người sở hữu hoặc không có tiêu chí chấp nhận nên được xem xét lại trước khi đưa vào phạm vi phiên bản đầu.

```mermaid
flowchart TD
    A[Giá trị nghiệp vụ mong muốn] --> B[Ca sử dụng và tình huống lỗi]
    B --> C[Hành vi hệ thống phải cam kết]
    C --> D[Dữ liệu, quyền và quy tắc bất biến]
    D --> E[Danh mục khả năng API]
    E --> F[Hợp đồng request-response hoặc sự kiện]
    F --> G[Tiêu chí chấp nhận và thử nghiệm]
    G --> H{Đáp ứng mục tiêu ban đầu?}
    H -- Chưa --> B
    H -- Có --> I[Chốt phạm vi triển khai]
```

## 4. Ghi lại mỗi khả năng theo một mẫu thống nhất

Một **capability card** giúp các nhóm nghiệp vụ, thiết kế API và kiểm thử nói về cùng một lời hứa. Có thể dùng mẫu sau:

| Trường | Câu hỏi trả lời |
| --- | --- |
| `Capability ID` và tên | Khả năng được định danh và đặt tên theo hành vi nghiệp vụ nào? |
| Nhu cầu nguồn | Yêu cầu/ca sử dụng nào làm phát sinh khả năng? |
| Consumer và provider | Bên nào yêu cầu/nhận kết quả; hệ thống nào chịu trách nhiệm thực hiện? |
| Trigger và điều kiện trước | Khi nào được gọi; trạng thái/dữ liệu bắt buộc? |
| Lời hứa nghiệp vụ | Hành động thành công mang ý nghĩa gì và điều gì tuyệt đối không được xảy ra? |
| Dữ liệu đầu vào/đầu ra | Thông tin cần có và trả về, ý nghĩa đơn vị, định danh, tính tùy chọn. |
| Quy tắc và vòng đời | Validation, quyền sở hữu dữ liệu, trạng thái và chuyển trạng thái được phép. |
| Lỗi và phục hồi | Các trường hợp từ chối, lỗi tạm thời, timeout, retry, duplicate, đối soát. |
| Bảo mật và vận hành | Xác thực, phân quyền, nhạy cảm dữ liệu, độ trễ, lưu lượng, ghi vết. |
| Cơ chế tích hợp dự kiến | Request–response, webhook, thông điệp, polling, hoặc kết hợp. |
| Ưu tiên và người chốt | Mức ưu tiên, người xác nhận nghiệp vụ và nhóm kỹ thuật chịu trách nhiệm. |
| Tiêu chí chấp nhận | Các điều kiện cụ thể để khẳng định đã cung cấp đúng khả năng. |

**Lưu ý:** card mô tả *điều hệ thống cần làm được*. Tài liệu OpenAPI, AsyncAPI hoặc tài liệu hợp đồng chi tiết sẽ cụ thể hóa cách gọi và dữ liệu, nhưng không thay thế việc chứng minh nhu cầu đứng sau khả năng.

## 5. Ví dụ xuyên suốt: giữ tồn kho khi checkout

Giả định một nền tảng thương mại điện tử có dịch vụ checkout độc lập với dịch vụ quản lý tồn kho. Người mua chọn hàng; checkout phải xin giữ hàng trước khi xác nhận bước tiếp theo. Hàng được giữ có thời hạn và có thể được giải phóng khi hủy checkout. Các mã, đường dẫn và trạng thái bên dưới là **thiết kế minh họa** để luyện tư duy chuyển đổi, không phải đặc tả bắt buộc cho mọi dự án.

### 5.1. Từ yêu cầu của nghiệp vụ tới khả năng

| ID yêu cầu | Yêu cầu nghiệp vụ | Khả năng suy ra | Lý do |
| --- | --- | --- | --- |
| `BR-01` | Không xác nhận checkout nếu không đủ hàng cho toàn bộ giỏ. | `CAP-01 – Giữ hàng có điều kiện, toàn bộ hoặc không giữ` | Cần quyết định từ provider và duy trì bất biến tồn kho. |
| `BR-02` | Checkout có thể tiếp tục sau lỗi mạng mà không giữ hàng hai lần. | `CAP-02 – Tra cứu kết quả giữ hàng`; quy tắc gửi lại an toàn trong `CAP-01` | Kết quả giao tiếp có thể bị mất dù provider đã xử lý. |
| `BR-03` | Người mua hủy checkout thì hàng được trả lại để người khác mua. | `CAP-03 – Giải phóng hàng đã giữ` | Cần chuyển trạng thái và trả lượng phân bổ. |
| `BR-04` | Hàng không bị giữ mãi khi người mua bỏ dở. | `CAP-04 – Tự hết hạn giữ hàng` | Một quy tắc vòng đời ở provider, không nhất thiết cần endpoint kích hoạt riêng. |
| `BR-05` | Checkout biết khi một yêu cầu giữ hàng không còn hiệu lực. | `CAP-05 – Cung cấp thay đổi trạng thái giữ hàng` | Consumer cần biết để không tiếp tục dựa vào dữ liệu cũ. |
| `BR-06` | Người mua xem được ước lượng còn hàng trước khi checkout. | `CAP-06 – Xem khả dụng của sản phẩm` | Hữu ích cho UI nhưng chỉ là thông tin tham khảo, không thay thế giữ hàng. |

Điểm quan trọng: `CAP-04` có thể là hành vi nội bộ được đảm bảo bởi provider; `CAP-05` có thể được cung cấp qua webhook hoặc qua tra cứu; `CAP-01` và `CAP-02` có thể chia sẻ cùng một tài nguyên. **Danh mục khả năng không đồng nghĩa danh sách endpoint một-một.**

### 5.2. Viết card chi tiết cho khả năng cốt lõi

**`CAP-01 – Giữ hàng có điều kiện`**

| Thành phần | Đặc tả nghiệp vụ minh họa |
| --- | --- |
| Consumer | `checkout-service`, được xác thực theo danh tính dịch vụ. |
| Provider | `inventory-service`, nguồn có thẩm quyền về số lượng hàng có thể phân bổ. |
| Trigger | Người mua yêu cầu checkout từ giỏ hàng đã được kiểm tra hợp lệ. |
| Input tối thiểu | Mã lần checkout, danh sách SKU và số lượng nguyên dương, ngữ cảnh kho/địa điểm nếu nghiệp vụ yêu cầu. |
| Kết quả thành công | Một reservation được tạo, gắn với đúng lần checkout, giữ đủ tất cả mặt hàng được yêu cầu. |
| Bất biến | Không giữ vượt lượng tồn có thể phân bổ; trong phương án này không giữ một phần giỏ; retry cùng ý định không tạo reservation thứ hai. |
| Kết quả thất bại | Phản hồi có thể phân biệt không đủ tồn kho, dữ liệu sai, thiếu quyền, xung đột trạng thái và lỗi tạm thời. |
| Vòng đời | `HELD` → `RELEASED`, `EXPIRED` hoặc trạng thái hoàn tất đã được thống nhất với quy trình đặt hàng. |
| Thông tin trả về | `reservationId`, mã lần checkout, trạng thái, thời hạn hiệu lực và thông tin đối chiếu cần thiết. |
| Chấp nhận | Kiểm thử đối đầu tranh cùng tồn, retry khi mất response, trường hợp SKU không tồn tại và thiếu quyền. |

Với yêu cầu `BR-01`, “toàn bộ hoặc không giữ” là **quy tắc thiết kế đã chọn trong ví dụ**. Một nghiệp vụ hỗ trợ giao từng phần có thể yêu cầu giữ được một phần giỏ và phải mô tả kết quả chi tiết cho từng dòng. Không tự áp dụng cùng một quy tắc cho mọi sản phẩm.

### 5.3. Hình dung ranh giới giao tiếp

```mermaid
sequenceDiagram
    autonumber
    actor Buyer as Người mua
    participant Checkout as Dịch vụ Checkout
    participant Inventory as API Tồn kho
    Buyer->>Checkout: Xác nhận giỏ hàng
    Checkout->>Inventory: Yêu cầu giữ hàng (checkoutAttemptId, items)
    alt Đủ hàng
        Inventory-->>Checkout: Reservation HELD và expiresAt
        Checkout-->>Buyer: Hàng đã được giữ, tiếp tục quy trình
        opt Người mua hủy trước khi hoàn tất
            Buyer->>Checkout: Hủy checkout
            Checkout->>Inventory: Yêu cầu giải phóng reservation
            Inventory-->>Checkout: Reservation RELEASED
        end
    else Không đủ hàng
        Inventory-->>Checkout: Lỗi nghiệp vụ INSUFFICIENT_STOCK
        Checkout-->>Buyer: Cập nhật giỏ hoặc chọn sản phẩm khác
    end
```

Sơ đồ cố ý tập trung vào hợp đồng với kho. Xử lý thanh toán, giao hàng và quyết định chuyển giữ hàng thành lượng bán thực tế cần được thiết kế trong ca sử dụng liên quan; không mặc nhiên thuộc phạm vi của khả năng “giữ hàng”.

## 6. Từ danh mục khả năng đến mô hình giao diện

### 6.1. Phân biệt truy vấn, mệnh lệnh và thông báo

| Nhu cầu trao đổi | Ví dụ | Cách thể hiện thường gặp | Cần làm rõ |
| --- | --- | --- | --- |
| **Tra cứu (query)** | Xem trạng thái reservation. | `GET` qua HTTP. | Độ mới dữ liệu, quyền xem, không làm thay đổi trạng thái nghiệp vụ. |
| **Yêu cầu thay đổi (command)** | Giữ hoặc giải phóng tồn kho. | `POST`, đôi khi `PUT`, `PATCH`, `DELETE` theo ngữ nghĩa tài nguyên. | Điều kiện trước, tác động, lặp yêu cầu, xung đột, kết quả. |
| **Thông báo (event)** | Reservation vừa hết hạn. | Webhook hoặc hệ thống thông điệp. | Ai phát, ai nhận, khả năng gửi lặp/trễ, xác minh nguồn và đối soát. |

Quyết định chọn `POST`, `PUT`, `PATCH` hay `DELETE` phụ thuộc vào mô hình tài nguyên và ngữ nghĩa, không phụ thuộc đơn giản vào tên động từ tiếng Việt. Ví dụ một reservation có lịch sử vòng đời cần lưu có thể dùng một thao tác nghiệp vụ `POST /.../{id}/release` thay vì xóa hẳn dữ liệu; hai cách đều cần giải thích rõ kết quả và tính lặp an toàn.

### 6.2. Đề xuất ánh xạ HTTP cho ví dụ

| Khả năng | Giao diện minh họa | Ngữ nghĩa |
| --- | --- | --- |
| `CAP-01` | `POST /v1/inventory-reservations` | Yêu cầu tạo reservation; provider kiểm tra và giữ tồn kho theo quy tắc. |
| `CAP-02` | `GET /v1/inventory-reservations/{reservationId}` | Đọc trạng thái; có thể cần thêm tra cứu bằng mã yêu cầu khi response tạo bị mất. |
| `CAP-03` | `POST /v1/inventory-reservations/{reservationId}/release` | Đề nghị giải phóng theo điều kiện nghiệp vụ. |
| `CAP-04` | Xử lý hạn dùng nội bộ | Bảo đảm hết hạn đúng quy tắc, không cần consumer kích hoạt riêng. |
| `CAP-05` | `reservation.expired` qua webhook hoặc thông điệp | Thông báo thay đổi, có mã sự kiện và mã reservation. |
| `CAP-06` | `GET /v1/products/{sku}/availability` | Trả kết quả tra cứu có độ mới và phạm vi kho xác định. |

Tên đường dẫn trên là **ví dụ**, không phải một quy chuẩn bất biến. Đặc biệt với `CAP-02`, nếu chỉ có `GET` theo `reservationId` nhưng consumer đã mất response tạo và chưa từng nhận được ID đó, cơ chế tra cứu chưa đủ để phục hồi. Cần xác định cách truy vấn an toàn theo `checkoutAttemptId` hoặc khoá idempotency, hoặc bảo đảm retry của request tạo luôn trả lại kết quả đã được ghi nhận.

### 6.3. Ví dụ request–response của `CAP-01`

Giả sử provider chốt xử lý giữ hàng đồng bộ và trả `201 Created` chỉ sau khi đã giữ thành công:

```http
POST /v1/inventory-reservations HTTP/1.1
Authorization: Bearer <service-access-token>
Content-Type: application/json
Idempotency-Key: checkout-attempt-8245

{
  "checkoutAttemptId": "checkout-8245",
  "warehouseId": "wh-east",
  "items": [
    { "sku": "book-api-01", "quantity": 2 },
    { "sku": "pen-02", "quantity": 1 }
  ]
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/inventory-reservations/res-9102

{
  "reservationId": "res-9102",
  "checkoutAttemptId": "checkout-8245",
  "status": "HELD",
  "expiresAt": "2026-11-27T10:45:00Z",
  "items": [
    { "sku": "book-api-01", "quantity": 2 },
    { "sku": "pen-02", "quantity": 1 }
  ]
}
```

Ở đây, `expiresAt` là giá trị mẫu để minh họa định dạng thời gian UTC theo ISO 8601; **không phải cam kết thời hạn giữ hàng áp dụng cho dự án thực tế**. Khi thống nhất schema, cần quyết định cách biểu diễn thời gian, đơn vị của số lượng, tính phân biệt chữ hoa/thường của SKU, mã kho hợp lệ, phần tử trùng SKU trong mảng và giới hạn kích thước giỏ.

Phản hồi lỗi nghiệp vụ có thể được thiết kế nhất quán, ví dụ:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Unable to reserve requested stock",
  "status": 409,
  "detail": "Không đủ hàng khả dụng cho một hoặc nhiều SKU.",
  "code": "INSUFFICIENT_STOCK",
  "traceId": "req-7fa2"
}
```

Đây là **schema minh họa** theo hướng Problem Details của HTTP; định dạng, mã lỗi nghiệp vụ, việc có trả tồn còn lại hay không và thông tin nào được phép lộ cho consumer cần được chốt trong hợp đồng. `409` là một lựa chọn hợp lý khi thao tác xung đột với tồn kho hiện tại; các hệ thống khác có thể thỏa thuận phân loại lỗi theo quy ước riêng, miễn nhất quán và có thể kiểm thử.

### 6.4. Làm rõ ngữ nghĩa trước khi đặt tên trường

Các cặp câu hỏi sau thường quyết định đúng/sai của hợp đồng:

| Câu hỏi | Ví dụ phương án cần thống nhất |
| --- | --- |
| “Một lần checkout” là gì? | Một mã `checkoutAttemptId` ổn định khi retry; thay đổi giỏ có tạo ý định mới không? |
| Có được giữ từng phần không? | Giữ nguyên giỏ hoặc trả về số lượng đã giữ/thiếu cho từng SKU. |
| Khi yêu cầu lặp, điều gì được trả? | Cùng reservation/kết quả tương đương; nếu cùng khóa nhưng nội dung khác, báo xung đột theo hợp đồng. |
| “Hết hạn” có nghĩa gì? | Thời điểm không còn bảo đảm quyền giữ hàng, quy tắc giải phóng và thông báo tương ứng. |
| Có thể giải phóng sau khi hàng đã chuyển sang đơn xác nhận không? | Phải định nghĩa trạng thái nào được phép release, trạng thái nào cần nghiệp vụ bù trừ riêng. |
| Điều gì xảy ra khi provider lỗi sau khi đã giữ hàng nhưng trước khi trả lời? | Cách retry/tra cứu xác định kết quả và tránh giữ trùng. |

Đó là các **quyết định nghiệp vụ của hợp đồng**. Tên JSON hợp lý hay tài liệu endpoint đẹp không thể bù cho việc bỏ trống những câu hỏi này.

## 7. Gắn quy tắc dữ liệu, trạng thái và bảo mật vào khả năng

### 7.1. Dữ liệu cần được mô hình hóa theo ý nghĩa nghiệp vụ

Với mỗi trường, làm rõ kiểu dữ liệu, đơn vị, miền giá trị, tính bắt buộc, nguồn sở hữu và quyền đọc/ghi. Ví dụ `quantity` là số nguyên dương theo **đơn vị hàng hóa** được thống nhất, không tùy ý hiểu là số thùng hay số sản phẩm. `warehouseId` có thể do consumer chọn hoặc do provider quyết định theo chính sách phân bổ; sự khác biệt này tác động trực tiếp đến hợp đồng.

Không sao chép cả hồ sơ người mua vào API tồn kho nếu việc giữ hàng chỉ cần mã checkout và danh sách sản phẩm. **Tối thiểu hóa dữ liệu** giảm rủi ro riêng tư và giảm phụ thuộc giữa các hệ thống.

### 7.2. Vòng đời trạng thái phải có chuyển tiếp hợp lệ

```mermaid
stateDiagram-v2
    [*] --> HELD: Giữ hàng thành công
    HELD --> RELEASED: Hủy checkout hợp lệ
    HELD --> EXPIRED: Quá thời hạn giữ
    HELD --> COMMITTED: Quy trình đơn hàng hoàn tất theo quy tắc
    RELEASED --> [*]
    EXPIRED --> [*]
    COMMITTED --> [*]
```

`COMMITTED` được nêu để chỉ ranh giới với bước hoàn tất đơn; bài này **không thiết kế chi tiết API chuyển trạng thái đó**. Trên thực tế, hệ thống cần chốt rõ thời điểm ghi nhận bán, cách xử lý trả hàng/hủy và việc có được chuyển ngược trạng thái hay không. Quy tắc nhất quán phải tính cả trường hợp thao tác hủy và tiến trình hết hạn xảy ra gần như đồng thời.

### 7.3. Quyền truy cập là một phần của lời hứa

Khả năng “tra cứu reservation” cần xác định **ai được xem reservation nào**. Việc biết `reservationId` không mặc nhiên cấp quyền đọc. Consumer phải được xác thực, phân quyền theo dịch vụ/đơn vị/khách hàng phù hợp và chỉ nhận dữ liệu cần thiết.

Với webhook, hai bên phải thỏa thuận cách xác minh nguồn gửi, chống phát lại trái phép, xác nhận đã nhận, retry và xử lý sự kiện trùng. Mã tương quan dùng để điều tra cần xuất hiện phù hợp trong log mà không ghi lộ access token hoặc dữ liệu nhạy cảm.

## 8. Đưa yêu cầu phi chức năng vào ngay khi xác định khả năng

Một khả năng API được xem là đầy đủ khi có đủ hành vi **và** mức chất lượng cần thiết cho ca sử dụng. Các thuộc tính phi chức năng phải dựa trên yêu cầu đã đo đạc hoặc được bên liên quan xác nhận.

| Nhóm | Câu hỏi của nghiệp vụ/kỹ thuật | Ảnh hưởng đến hợp đồng |
| --- | --- | --- |
| **Hiệu năng** | Người dùng có thể chờ bao lâu; tải đỉnh theo sự kiện gì? | Chọn đồng bộ hay bất đồng bộ; phân biệt timeout HTTP với thời gian hoàn tất nghiệp vụ. |
| **Độ tin cậy** | Nếu request hoặc response bị mất thì sao? | Idempotency, retry/backoff, tra cứu trạng thái và cơ chế đối soát. |
| **Tính nhất quán** | Trạng thái nào buộc phải đúng ngay khi trả kết quả? | Bảo đảm bất biến giữ tồn kho; xác định độ trễ cho bản sao đọc hoặc sự kiện. |
| **Khả dụng** | Lúc provider bảo trì, checkout cần xử lý thế nào? | Thông báo lỗi tạm thời, hàng đợi nếu phù hợp, giới hạn thời gian chờ và cơ chế phục hồi. |
| **Bảo mật** | Ai được dùng khả năng, dữ liệu nào nhạy cảm? | Xác thực, phân quyền, bảo vệ đường truyền, audit và dữ liệu được trả. |
| **Khả năng quan sát** | Đội vận hành tìm được nguyên nhân lỗi bằng cách nào? | `traceId`, mã yêu cầu nghiệp vụ, log, chỉ số và cảnh báo phù hợp. |
| **Khả năng tương thích** | Khi thêm trường, trạng thái hoặc thay đổi quy tắc thì sao? | Chính sách phiên bản, schema evolution, thông báo thay đổi và kiểm thử consumer. |

Ví dụ, yêu cầu “người mua không bị treo ở trang checkout” chưa đủ. Cần hỏi bên nghiệp vụ: thời gian chờ nào còn chấp nhận được, trạng thái chờ có hợp lệ không, lỗi cần hiển thị thế nào và khi nào được phép cho người mua thử lại. Sau đó mới chọn SLO/giới hạn cụ thể có thể đo được.

### 8.1. Không nhầm các kiểu thành công

- `200 OK`/`201 Created` có thể biểu đạt kết quả đã hoàn thành tại thời điểm trả lời **nếu hợp đồng định nghĩa như vậy**.
- `202 Accepted` cho biết yêu cầu đã được nhận để xử lý tiếp, **chưa chứng minh công việc nghiệp vụ hoàn tất**.
- Gửi một webhook thành công về mặt HTTP chưa bảo đảm hệ thống nhận đã áp dụng sự kiện vào trạng thái nghiệp vụ đúng.
- Không nhận response sau timeout không cho phép suy luận rằng provider chưa thực hiện thao tác.

Hãy ghi trạng thái nghiệp vụ và cách xác định kết quả cuối, đặc biệt với thao tác có tác dụng phụ như thanh toán, cấp quyền, tạo vận đơn và giữ tồn kho.

## 9. Ưu tiên phạm vi và quản lý thay đổi hợp đồng

Không phải mọi khả năng được phát hiện đều cần làm cùng lúc. Phạm vi phiên bản đầu phải khép kín một **hành trình nghiệp vụ có ích** và đủ điều kiện vận hành an toàn.

### 9.1. Phân nhóm khả năng trong ví dụ

| Khả năng | Phạm vi gợi ý cho bản đầu | Vì sao |
| --- | --- | --- |
| `CAP-01 – Giữ hàng có điều kiện` | Bắt buộc | Đáp ứng giá trị nghiệp vụ cốt lõi. |
| `CAP-02 – Tra cứu kết quả` | Bắt buộc | Phục hồi sau mất response và theo dõi trạng thái. |
| `CAP-03 – Giải phóng giữ hàng` | Bắt buộc nếu checkout cho phép hủy | Tránh giữ tồn lâu và bảo toàn vòng đời quy trình. |
| `CAP-04 – Tự hết hạn` | Bắt buộc nếu giữ hàng có hạn | Không để tài nguyên bị chiếm vô thời hạn. |
| `CAP-05 – Thông báo thay đổi trạng thái` | Theo nhu cầu của consumer | Có thể được đáp ứng qua polling nếu độ trễ và tải cho phép. |
| `CAP-06 – Xem khả dụng trước checkout` | Có thể triển khai sau | Hữu ích cho trải nghiệm nhưng không thay thế khả năng giữ hàng. |

**Bảng chỉ là minh họa ưu tiên**, không phải kế hoạch chính thức. Nếu hệ thống có yêu cầu pháp lý, vận hành hoặc trải nghiệm bắt buộc khác, phạm vi phải điều chỉnh tương ứng.

### 9.2. Đánh giá thay đổi về khả năng tương thích

Khi một bên đề nghị “thêm một điều kiện mới” vào khả năng hiện hữu, hãy hỏi:

- Thêm trường phản hồi tùy chọn có làm consumer cũ lỗi khi gặp trường lạ không?
- Thêm giá trị enum hoặc trạng thái mới có khiến consumer cũ xử lý sai nhánh không?
- Chuyển một trường request từ tùy chọn sang bắt buộc có chặn consumer hiện tại không?
- Thay đổi ý nghĩa của `HELD`, cách tính thời hạn hoặc quy tắc idempotency có phá vỡ cam kết cũ không?
- Có cần phiên bản mới, giai đoạn chuyển tiếp, thông báo trước và phép thử tương thích không?

**Versioning** không chỉ là đổi `/v1` thành `/v2`; nhiều thay đổi về ngữ nghĩa và dữ liệu có thể gây lỗi ngay cả khi URL giữ nguyên. Nên có bảng lịch sử quyết định, người chịu trách nhiệm chấp nhận và kế hoạch kiểm thử consumer trước khi phát hành.

## 10. Ma trận truy vết: bảo đảm API thực sự phục vụ nhu cầu

Ma trận này nối từng yêu cầu với khả năng, phần hợp đồng dự kiến và phép kiểm thử. Nó giúp phát hiện hai loại khoảng trống: yêu cầu chưa có API hỗ trợ và endpoint không truy được về mục tiêu nghiệp vụ nào.

| Yêu cầu | Khả năng | Thành phần hợp đồng | Tiêu chí kiểm chứng |
| --- | --- | --- | --- |
| `BR-01` – Không bán vượt tồn | `CAP-01` | Tạo reservation nguyên tử; quy tắc tất cả hoặc không giữ; lỗi không đủ hàng | Hai checkout tranh số lượng cuối cùng không thể cùng giữ thành công vượt tồn. |
| `BR-02` – Retry không giữ trùng | `CAP-01`, `CAP-02` | Khóa idempotency, mã ý định, API tra cứu kết quả | Gửi lặp và làm mất response vẫn dẫn đến tối đa một lần giữ theo ý định. |
| `BR-03` – Hủy giải phóng hàng | `CAP-03` | Thao tác release, trạng thái và điều kiện cho phép | Sau hủy hợp lệ, lượng hàng trở lại mức khả dụng theo quy tắc kho. |
| `BR-04` – Không giữ vô hạn | `CAP-04` | Thời hạn hiệu lực, chuyển trạng thái hết hạn | Reservation hết hạn không còn được coi là đang giữ hàng. |
| `BR-05` – Checkout biết trạng thái | `CAP-02`, `CAP-05` | Truy vấn trạng thái/sự kiện và quy tắc xử lý trùng | Consumer có thể phục hồi nếu một thông báo bị mất. |

Nếu bỏ `CAP-02` trong khi tiêu chí `BR-02` yêu cầu biết kết quả sau mất response, thiết kế có lỗ hổng. Nếu thêm API quản lý người dùng mà không có ca sử dụng hoặc nhu cầu đã chốt nào cần nó, đó là dấu hiệu mở rộng phạm vi chưa có căn cứ.

### 10.1. Tiêu chí chấp nhận theo tình huống

**AC-01 — Không giữ vượt tồn trong cạnh tranh đồng thời**

```gherkin
Given SKU A chỉ còn 1 đơn vị có thể phân bổ
And hai lần checkout độc lập cùng yêu cầu giữ 1 đơn vị SKU A
When hai yêu cầu đến gần như đồng thời
Then tối đa một lần checkout được giữ hàng thành công
And số lượng hàng có thể phân bổ không trở thành số âm
And lần checkout còn lại nhận kết quả từ chối theo hợp đồng
```

**AC-02 — Thử lại khi mất response**

```gherkin
Given provider đã ghi nhận thành công lần giữ hàng đầu tiên
And consumer không nhận được response do lỗi mạng
When consumer gửi lại cùng ý định và khóa idempotency theo hợp đồng
Then không phát sinh reservation thứ hai cho cùng ý định
And consumer nhận hoặc tra cứu được kết quả đã ghi nhận
```

**AC-03 — Trạng thái hết hạn**

```gherkin
Given một reservation đang ở trạng thái HELD
When thời điểm hết hiệu lực theo quy tắc nghiệp vụ đã đến
Then reservation không còn bảo đảm lượng hàng được giữ
And yêu cầu đọc trạng thái phản ánh kết quả theo hợp đồng
And bên gọi có phương án nhận biết hoặc đối soát thay đổi đó
```

**AC-04 — Quyền truy cập**

```gherkin
Given consumer A không có quyền đọc reservation thuộc phạm vi consumer B
When consumer A gửi yêu cầu xem reservation đó
Then provider từ chối theo chính sách phân quyền
And response không tiết lộ dữ liệu bảo mật của consumer B
```

Các bài kiểm thử này đo **hành vi bên ngoài**. Không buộc provider triển khai bằng một cơ sở dữ liệu, queue hay thuật toán cụ thể nào, miễn hợp đồng và bất biến được đáp ứng.

## 11. Các sai lầm thường gặp khi chuyển đổi yêu cầu

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Mỗi động từ trong tài liệu nghiệp vụ thành một endpoint | Nhiều API vụn, phụ thuộc chặt quy trình nội bộ. | Gom theo khả năng có giá trị và ranh giới trách nhiệm ổn định. |
| Chỉ thiết kế CRUD | Không biểu đạt được quy tắc giữ hàng nguyên tử, phê duyệt, đối soát. | Đặt tên khả năng theo hành vi nghiệp vụ rồi lựa chọn mô hình tài nguyên thích hợp. |
| Để consumer tự kết hợp nhiều thao tác để bảo đảm quy tắc cốt lõi | Race condition, dữ liệu không nhất quán. | Đưa kiểm tra và thay đổi bất biến vào hệ thống có thẩm quyền. |
| Chỉ viết happy path | Không thể phục hồi sau timeout, dữ liệu sai hoặc sự kiện mất. | Liệt kê nhánh lỗi quan trọng và hợp đồng phục hồi cho từng khả năng. |
| Trộn nghiệp vụ với cách hiện thực | Yêu cầu “dùng Kafka”, “tạo 5 endpoint” trước khi biết mục tiêu. | Tách kết quả cần đạt khỏi lựa chọn công nghệ, ghi rõ ràng buộc nền tảng nếu thực sự có. |
| Dùng cùng từ cho nhiều trạng thái | Consumer hiểu `SUCCESS` là đã xong nhưng provider chỉ mới nhận request. | Định nghĩa trạng thái và thời điểm cam kết kết quả cuối. |
| Quên nguồn dữ liệu và phạm vi quyền | Rò rỉ hoặc ghi sai dữ liệu giữa các đơn vị. | Xác định owner, quyền truy cập và dữ liệu tối thiểu cho từng khả năng. |
| Không có ma trận truy vết | Không chứng minh được endpoint phục vụ yêu cầu nào. | Gắn `BR → CAP → contract → acceptance test`. |
| Đưa số liệu chất lượng tùy ý | Cam kết không thể kiểm chứng hoặc không phù hợp chi phí. | Thu thập tải, ngưỡng, SLO với chủ nghiệp vụ và vận hành. |

## 12. Bài thực hành: chuyển yêu cầu thành capability catalog

**Bối cảnh:** Một tổ chức đào tạo dùng hệ thống học tập và hệ thống quản lý nhân sự riêng. Khi nhân viên hoàn thành khóa đào tạo bắt buộc, hệ thống nhân sự cần ghi nhận kết quả. Có nhân viên học lại, sự kiện hoàn thành có thể được gửi trùng, hệ thống nhân sự có lúc bảo trì và quản lý chỉ được xem kết quả của nhân viên thuộc phạm vi mình phụ trách.

**Yêu cầu thực hiện:**

1. Viết lại ít nhất ba yêu cầu nghiệp vụ theo mẫu *tác nhân – tình huống – kết quả – quy tắc*.
2. Lập danh mục từ ba đến năm khả năng API, đặt tên bằng động từ nghiệp vụ. Phân biệt hành vi nào thuộc hệ thống học tập, hành vi nào thuộc hệ thống nhân sự.
3. Với một khả năng, mô tả input, output, validation, phân quyền, trạng thái và cách phục hồi khi gửi trùng hoặc mất kết nối.
4. Đề xuất cơ chế request–response hoặc sự kiện, giải thích vì sao phù hợp với điểm kích hoạt và yêu cầu độ trễ.
5. Viết hai tiêu chí chấp nhận Given–When–Then: một về sự kiện gửi trùng, một về quản lý truy cập dữ liệu sai phạm vi.

**Một phương án tham khảo để tự đối chiếu:**

| Nhu cầu | Khả năng có thể cần | Điều cần chốt |
| --- | --- | --- |
| HR ghi nhận kết quả khi học viên hoàn tất | Tiếp nhận bản ghi hoàn thành đào tạo | Hệ thống nào có thẩm quyền về trạng thái hoàn thành, định danh nhân viên/khóa. |
| Sự kiện có thể gửi trùng hoặc mất | Tra cứu kết quả đồng bộ và tiếp nhận an toàn theo mã sự kiện | Cách dedup, replay, đối soát và quy tắc khi có lần học lại. |
| Quản lý xem tiến độ nhân viên | Tra cứu lịch sử đào tạo theo phạm vi quyền | Phân quyền theo cơ cấu tổ chức, tính mới dữ liệu, ẩn dữ liệu không được phép. |
| Nhân viên học lại khóa | Phân biệt các lần hoàn thành | Khóa định danh `(employeeId, courseId, attemptId)` có phù hợp nghiệp vụ không. |

Ví dụ trên không có một danh sách endpoint duy nhất được coi là đúng. Điều cần chứng minh là **mỗi khả năng có chủ sở hữu và ý nghĩa rõ, phục vụ yêu cầu nguồn, có hợp đồng kiểm chứng được và xử lý được tình huống lỗi quan trọng**.

## 13. Checklist trước khi viết đặc tả API chi tiết

- [ ] Từng yêu cầu nghiệp vụ được viết bằng kết quả có thể quan sát, có sự kiện kích hoạt và điều kiện rõ ràng.
- [ ] Đã nhận diện đúng consumer, provider, nguồn dữ liệu có thẩm quyền và bên chịu trách nhiệm xử lý lỗi.
- [ ] Mỗi khả năng mang tên hành vi nghiệp vụ và truy vết được về ít nhất một nhu cầu thực tế.
- [ ] Không nhầm khả năng với endpoint hoặc mặc định CRUD đủ để bảo đảm quy tắc nghiệp vụ.
- [ ] Có mô tả input/output, ngữ nghĩa định danh, validation, trạng thái và điều kiện chuyển trạng thái.
- [ ] Đã ghi bất biến nghiệp vụ, tình huống xử lý đồng thời, duplicate, timeout và cách phục hồi phù hợp.
- [ ] Quyền truy cập, dữ liệu nhạy cảm và trách nhiệm sở hữu dữ liệu được xác định cho từng khả năng.
- [ ] Đã quyết định cơ chế đồng bộ/bất đồng bộ dựa trên thời điểm cần kết quả, độ trễ và độ tin cậy.
- [ ] Những mục tiêu về hiệu năng, khả dụng và giới hạn tải được xác nhận và có cách đo.
- [ ] Phân biệt rõ phạm vi bản đầu, phụ thuộc, giả định và câu hỏi mở; có người chịu trách nhiệm chốt.
- [ ] Có ma trận `yêu cầu → khả năng → hợp đồng → tiêu chí chấp nhận` và kiểm thử cả nhánh thất bại.
- [ ] Đã xem xét phiên bản, tương thích ngược và cách triển khai thay đổi ngữ nghĩa hoặc schema.

**Ghi nhớ:** yêu cầu nghiệp vụ trả lời **vì sao** cần tích hợp; khả năng API trả lời **hệ thống phải làm được gì**; hợp đồng request–response, dữ liệu, HTTP, lỗi và sự kiện trả lời **các bên phối hợp thế nào**; tiêu chí chấp nhận trả lời **điều đó đã được thực hiện đúng hay chưa**. Giữ liên kết giữa bốn tầng này là nền tảng để thiết kế API hữu ích, an toàn, đáng tin cậy, có hiệu năng phù hợp và có thể phát triển mà không phá vỡ nhu cầu tích hợp.
