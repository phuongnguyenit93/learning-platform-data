# Bí mật, toàn vẹn, khả dụng và tài sản cần bảo vệ

> **Chương:** An toàn thông tin  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với chương trình, hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế.

Giả sử một hệ thống bán hàng trực tuyến đang hoạt động: khách đăng nhập, xem sản phẩm và đặt hàng; ứng dụng lưu đơn hàng trong cơ sở dữ liệu, giao tiếp với hệ thống thanh toán, gửi thông báo và tạo bản sao dự phòng. Khi hỏi **“hệ thống có an toàn không?”**, câu trả lời không thể chỉ là “trang web dùng HTTPS” hoặc “có mật khẩu”. Cần hỏi cụ thể:

- **Bí mật (confidentiality):** một khách có thể xem đơn hàng hoặc thông tin thanh toán của khách khác không?
- **Toàn vẹn (integrity):** số tiền, số lượng và chủ sở hữu đơn hàng có thể bị thay đổi ngoài quy tắc nghiệp vụ không?
- **Khả dụng (availability):** người dùng hợp lệ có thể đặt hàng đúng lúc cần, kể cả khi một máy chủ hoặc một đường mạng gặp sự cố không?

Ba thuộc tính này thường được gọi là **bộ ba CIA** (*Confidentiality–Integrity–Availability*). Chúng là **mục tiêu bảo vệ**, không phải ba sản phẩm phần mềm và cũng không phải ba cơ chế luôn độc lập. Muốn áp dụng, trước tiên phải xác định **tài sản nào cần bảo vệ, ai có quyền làm gì, điều gì có thể gây hại và mức thiệt hại có thể chấp nhận**.

~~~text
                        AN TOÀN THÔNG TIN
                               |
               +---------------+---------------+
               |               |               |
            BÍ MẬT          TOÀN VẸN        KHẢ DỤNG
          Không lộ sai     Không sửa sai    Dùng được khi
          người/phạm vi    hoặc sai nghĩa   có nhu cầu
               |               |               |
               +---------------+---------------+
                               |
                         TÀI SẢN CỤ THỂ
                  Dữ liệu · Tài khoản · Dịch vụ
                  Hạ tầng · Khóa · Mã nguồn ...
                               |
                        RỦI RO VÀ BIỆN PHÁP
                Ngăn ngừa · Phát hiện · Ứng phó
~~~

**Mục tiêu học tập.** Sau bài này, người học có thể giải thích CIA theo một **tài sản và bối cảnh cụ thể**; phân biệt tài sản, mối đe dọa, lỗ hổng, sự kiện, hậu quả và rủi ro; xác định chủ sở hữu tài sản, vòng đời dữ liệu, ranh giới tin cậy và quyền truy cập; lựa chọn kiểm soát phòng ngừa–phát hiện–khôi phục; liên hệ CIA với hệ điều hành, mạng, API, cơ sở dữ liệu, sao lưu và tính đúng đắn chương trình; cuối cùng đánh giá một hệ thống qua ví dụ, bài tập và câu hỏi tình huống.

## 1. An toàn thông tin nhằm bảo vệ điều gì?

**An toàn thông tin** là việc bảo vệ thông tin và những hệ thống xử lý thông tin trước các hành động hoặc sự cố có thể làm mất **bí mật, toàn vẹn, khả dụng** và những thuộc tính cần thiết khác. Đây là một hoạt động **quản lý rủi ro liên tục**, không phải trạng thái nhị phân “đã an toàn tuyệt đối” hoặc “không an toàn”.

Một tài sản có thể là dữ liệu, một dịch vụ, thiết bị, quyền quản trị, bí mật mật mã, thuật toán nghiệp vụ, tài liệu, uy tín hoặc khả năng tiếp tục hoạt động. Bảo vệ tài sản phải dựa trên **giá trị và tác động khi bị tổn hại**, không chỉ giá thành mua thiết bị.

### 1.1. Ví dụ: một đơn hàng

Một bản ghi đơn hàng có thể chứa:

~~~json
{
  "order_id": "o-210",
  "customer_id": "u-42",
  "items": [{"sku": "book-7", "quantity": 2}],
  "total_minor_units": 250000,
  "currency": "VND",
  "status": "PAID"
}
~~~

Trong ví dụ giả định, **đơn vị tiền được xác định là đơn vị nhỏ nhất mà ứng dụng quy ước cho VND**. Tên trường và giá trị chỉ dùng cho bài học, không phản ánh dữ liệu thực.

| Thuộc tính | Vi phạm ví dụ | Hậu quả |
|---|---|---|
| **Bí mật** | Người dùng A đọc được đơn của B | Lộ thông tin mua hàng/định danh |
| **Toàn vẹn** | `total_minor_units` bị đổi không qua quy trình | Thu sai tiền, đối soát sai |
| **Khả dụng** | Hệ đặt hàng ngừng trong giờ cao điểm | Người dùng không tạo/tra cứu đơn |

Điểm quan trọng: **cùng một tài sản** có thể cần bảo vệ **cả ba thuộc tính** nhưng với mức ưu tiên khác nhau theo thời điểm và hoạt động nghiệp vụ.

### 1.2. CIA là mục tiêu, cơ chế là phương tiện

Ví dụ, **TLS** có thể cung cấp bảo mật đường truyền giữa hai endpoint theo cấu hình và xác thực phù hợp; **quyền truy cập** kiểm soát ai đọc/sửa; **transaction** giúp giữ bất biến dữ liệu; **replication và backup** hỗ trợ tiếp tục hoặc khôi phục dịch vụ. Nhưng không cơ chế nào tự bảo đảm toàn bộ CIA cho mọi tầng.

~~~text
MỤC TIÊU                 MỘT SỐ BIỆN PHÁP
Bí mật              ←    quyền truy cập, mã hóa, quản lý secret
Toàn vẹn            ←    validation, transaction, chữ ký/MAC, audit
Khả dụng            ←    redundancy, giới hạn tải, backup, khôi phục
~~~

Các biện pháp có thể hỗ trợ **nhiều thuộc tính cùng lúc**, và đôi khi cải thiện một thuộc tính lại tăng chi phí hoặc ảnh hưởng thuộc tính khác.

### 1.3. Không phải mọi rủi ro đều từ kẻ tấn công

Vi phạm CIA có thể bắt nguồn từ:

- Nhân viên gửi nhầm tệp chứa dữ liệu khách hàng.
- Lỗi chương trình ghi đè bản ghi.
- Ổ đĩa hỏng hoặc lỗi vùng lưu trữ.
- Cấu hình mạng làm dịch vụ không truy cập được.
- Thiên tai, mất điện, sự cố nhà cung cấp.
- Người có ý đồ xấu lợi dụng lỗ hổng.

An toàn thông tin cần xét **cả lỗi vô ý và hành vi cố ý**, không chỉ chống mã độc.

## 2. Bí mật (Confidentiality): thông tin chỉ đến đúng chủ thể được phép

**Bí mật** nghĩa là thông tin không bị tiết lộ cho **người, tiến trình, hệ thống hoặc phạm vi không được phép**. Định nghĩa “được phép” phải dựa trên **chính sách và ngữ cảnh**, không chỉ “đã đăng nhập”.

### 2.1. Authentication khác authorization

- **Authentication (xác thực):** xác minh chủ thể đang yêu cầu là ai hoặc đã chứng minh điều gì về danh tính.
- **Authorization (phân quyền):** xác định chủ thể ấy **được thực hiện hành động nào với tài nguyên nào**, theo chính sách hiện hành.

Ví dụ user `u-42` đã đăng nhập hợp lệ nhưng **không được xem** `/orders/o-999` nếu đơn ấy thuộc user khác.

~~~text
Request: GET /orders/o-999
   |
   v
Kiểm tra phiên/token hợp lệ? -- không --> 401 hoặc phản hồi theo policy
   |
  có
   v
User có quyền xem order này? -- không --> từ chối phù hợp
   |
  có
   v
Trả dữ liệu được phép
~~~

Mã HTTP cụ thể, cách tránh lộ sự tồn tại tài nguyên và thông báo lỗi tùy hợp đồng API. **Một token hợp lệ không tự cấp quyền xem mọi đơn hàng.**

### 2.2. Những con đường lộ dữ liệu

| Con đường | Ví dụ | Điểm cần bảo vệ |
|---|---|---|
| API | Trả thông tin user khác do kiểm tra ownership sai | Phân quyền cấp tài nguyên |
| Cơ sở dữ liệu | Tài khoản app có quyền đọc mọi bảng nhạy cảm không cần thiết | Quyền DB tối thiểu |
| Log | In token, mật khẩu hoặc payload chứa PII | Redaction và chính sách log |
| Backup | Bản sao không mã hóa bị công khai | Bảo vệ truy cập/khóa mã hóa |
| Mạng | Gửi plaintext qua liên kết không tin cậy | TLS/secure transport |
| Cache | Shared cache phục vụ nhầm response cá nhân | Cache key và no-store/private theo policy |
| Màn hình/báo cáo | Nhân viên xem dữ liệu ngoài nhiệm vụ | Role, purpose, audit |
| Thiết bị đầu cuối | Máy tính bị mất, disk không được bảo vệ | Mã hóa thiết bị và quản lý truy cập |

### 2.3. Tối thiểu hóa dữ liệu được tiết lộ

Nếu trang danh sách đơn chỉ cần `order_id`, `created_at` và `status`, API không nên trả **địa chỉ, số điện thoại, ghi chú và thông tin thanh toán** chỉ vì frontend hiện chưa hiển thị chúng.

**Ít dữ liệu truyền và lưu hơn** có thể giảm cả thiệt hại khi rò rỉ lẫn độ phức tạp của kiểm soát.

### 2.4. Bí mật không đồng nghĩa “dữ liệu được mã hóa”

Dữ liệu mã hóa trên đường truyền vẫn có thể:

- Bị lộ tại endpoint sau khi giải mã.
- Xuất hiện trong debug log.
- Bị truy cập qua token bị đánh cắp.
- Bị trả cho sai user do authorization lỗi.
- Bị đọc từ backup không bảo vệ tương đương.

Mã hóa là **một biện pháp**, không thay thế toàn bộ ranh giới truy cập và vòng đời dữ liệu.

## 3. Toàn vẹn (Integrity): dữ liệu và hành vi không bị thay đổi trái phép hoặc sai lệch

**Toàn vẹn** không có nghĩa dữ liệu **không bao giờ thay đổi**. Nó có nghĩa thay đổi chỉ diễn ra **theo quy tắc hợp lệ**, và kết quả không bị sửa trái phép, hỏng hoặc mất ý nghĩa.

Một bản ghi đơn hàng từ `PENDING` chuyển sang `PAID` có thể là **thay đổi hợp lệ** sau xác nhận thanh toán. Đổi từ `PAID` sang `CANCELLED` mà không tuân thủ quy trình hoàn tiền có thể vi phạm bất biến nghiệp vụ.

### 3.1. Toàn vẹn dữ liệu và toàn vẹn nghiệp vụ

**Toàn vẹn ở mức dữ liệu** có thể gồm:

- Giá trị lưu/đọc không bị lỗi bit hoặc thay byte ngoài dự kiến.
- Bản ghi có schema và kiểu phù hợp.
- Khóa ngoại, uniqueness, checksum, version được kiểm soát.

**Toàn vẹn nghiệp vụ** gồm:

- Số dư không âm theo những điều kiện nghiệp vụ.
- Tổng các dòng hàng khớp số tiền hóa đơn theo quy tắc làm tròn.
- Một yêu cầu có idempotency key không tạo giao dịch hai lần.
- User chỉ thay đổi dữ liệu thuộc quyền của mình.

Một chuỗi JSON có checksum đúng vẫn có thể chứa **giá sai do chương trình tính sai**. **Checksum không kiểm chứng mọi quy tắc nghiệp vụ.**

### 3.2. Các tình huống vi phạm toàn vẹn

~~~text
Inventory còn 5

Transaction A đọc 5, muốn giữ 4
Transaction B đọc 5, muốn giữ 3

Nếu cả hai đều chấp nhận từ cùng snapshot mà không đồng bộ:
  Tổng giữ = 7 > 5  → vi phạm bất biến
~~~

Đây có thể là **lỗi đồng thời** dù không có kẻ tấn công. Cần một **điểm commit có điều kiện** hoặc transaction/đồng bộ phù hợp, không chỉ kiểm tra ở frontend.

### 3.3. Phát hiện thay đổi khác ngăn thay đổi

Một checksum có thể giúp **phát hiện lỗi truyền/lưu ngẫu nhiên**. Hash mật mã có đặc tính mạnh hơn trong mô hình tấn công phù hợp, nhưng **hash không có bí mật riêng** không chứng minh nguồn dữ liệu đáng tin: người sửa dữ liệu có thể tính lại hash nếu kiểm soát cả dữ liệu lẫn hash.

Muốn xác thực nguồn/tính toàn vẹn chống thay đổi cố ý có thể dùng **MAC hoặc chữ ký số** với khóa được bảo vệ và giao thức kiểm tra đúng. Chúng vẫn không chứng minh nội dung **đúng về nghiệp vụ** nếu người có thẩm quyền ký một dữ liệu sai.

### 3.4. Audit giúp truy vết, không tự sửa lỗi

Audit log có thể ghi ai đã thay đổi trường nào, lúc nào, theo request ID gì. Nó hỗ trợ **phát hiện, điều tra và đối soát**. Nhưng nếu log có thể bị sửa tùy ý bởi cùng chủ thể gây lỗi, khả năng truy vết yếu đi; và **có log không có nghĩa dữ liệu gốc đã được khôi phục**.

## 4. Khả dụng (Availability): người được phép có thể dùng dịch vụ khi cần

**Khả dụng** là khả năng tài sản/dịch vụ có thể được truy cập và sử dụng **đúng nhu cầu, đúng điều kiện và trong giới hạn thời gian chấp nhận**.

Một website vẫn trả trang HTML nhưng chức năng **đặt hàng luôn lỗi** có thể không đạt khả dụng nghiệp vụ, dù ping server và health endpoint vẫn thành công.

### 4.1. Các nguyên nhân giảm khả dụng

- Máy chủ, ổ đĩa hoặc dịch vụ phụ thuộc gặp sự cố.
- Đường mạng hoặc DNS bị lỗi.
- Traffic tăng đột biến vượt năng lực.
- Lỗi deploy/cấu hình làm mọi instance không ready.
- Cơ sở dữ liệu bị khóa hoặc đầy connection pool.
- Tài nguyên CPU/RAM/disk bị cạn.
- Một cuộc tấn công từ chối dịch vụ.
- Phần mềm bị lỗi logic, rơi vào deadlock hoặc chờ vô hạn.

Tăng số máy chủ ứng dụng không tự giúp nếu **tất cả cùng phụ thuộc một database đang hỏng**.

### 4.2. SLO và độ trễ

Khả dụng cần có định nghĩa đo được. Ví dụ:

> “Trong một tháng, ít nhất 99,9% yêu cầu tạo đơn hợp lệ nhận được kết quả xác định trong 2 giây theo phép đo đã quy định.”

Đây là **SLO giả định** để minh họa, không phải một tiêu chuẩn bắt buộc. Cần định nghĩa **mẫu số, những request nào được tính, cửa sổ đo, vùng mạng và loại kết quả**. Một phản hồi `500` trong 10 ms không đồng nghĩa chức năng đặt hàng khả dụng.

### 4.3. Phân biệt availability và durability

- **Availability:** có dùng được dịch vụ/dữ liệu ngay khi cần không?
- **Durability:** sau khi dữ liệu đã commit theo hợp đồng, dữ liệu có tiếp tục tồn tại qua lỗi theo bảo đảm hệ thống không?

Một DB có thể **tạm ngừng phục vụ** nhưng dữ liệu vẫn an toàn trên đĩa — khả dụng giảm, durability có thể còn. Ngược lại, hệ thống có thể phản hồi nhanh từ bộ nhớ nhưng **mất dữ liệu sau crash** — khả dụng nhất thời cao, durability thấp.

### 4.4. Redundancy và phụ thuộc chung

~~~text
      Load balancer
       /         \
      v           v
    App A       App B
       \         /
        v       v
         DB X
~~~

Hai app instance hỗ trợ chịu lỗi **ở lớp ứng dụng**, nhưng **DB X** vẫn có thể là điểm lỗi chung. Để nâng khả dụng, cần xem **toàn bộ dependency graph**, không chỉ số replica ở một tầng.

### 4.5. Phục hồi cũng là thành phần của khả dụng

Backup, kế hoạch khôi phục, runbook và diễn tập phục hồi ảnh hưởng tới **thời gian dịch vụ trở lại**. Một bản backup chưa được thử restore không tự bảo đảm đáp ứng thời gian phục hồi mong muốn.

## 5. CIA liên quan nhưng không thay thế nhau

Ba thuộc tính có thể cùng bị tác động hoặc có những đánh đổi:

| Tình huống | Bí mật | Toàn vẹn | Khả dụng |
|---|---|---|---|
| User A đọc hồ sơ B | **Vi phạm** | Chưa chắc | Có thể bình thường |
| Số tiền bị ghi sai | Có thể còn | **Vi phạm** | Hệ vẫn chạy |
| Dịch vụ ngừng 3 giờ | Có thể còn | Có thể còn | **Vi phạm** |
| Ransomware mã hóa dữ liệu bất hợp pháp | Có thể phát sinh rò rỉ tùy sự kiện | Có thể bị phá hoặc không thể kiểm chứng | **Suy giảm nghiêm trọng** |
| Backup công khai | **Vi phạm** | Không bắt buộc | Không bắt buộc |
| Xóa nhầm bảng | Không nhất thiết | **Có thể mất tính toàn vẹn** | **Có thể không phục vụ được** |
| Phát hành token sai quyền | **Có thể lộ dữ liệu** | **Có thể cho sửa trái phép** | Có thể ảnh hưởng |

**Không suy rằng một vụ việc chắc chắn phá cả ba thuộc tính.** Hãy phân tích từng mục tiêu theo tài sản và phạm vi ảnh hưởng.

### 5.1. Tăng bảo mật nhưng giảm khả dụng?

Nếu chính sách khóa tài khoản sau ba lần nhập sai mà **không kiểm soát lạm dụng**, một người khác có thể cố tình tạo nhiều lần thất bại, làm người dùng hợp lệ không đăng nhập được. Chính sách chống đoán mật khẩu phải cân nhắc **rate limiting, giám sát, cơ chế phục hồi và trải nghiệm người dùng**.

### 5.2. Mã hóa có đủ để giữ toàn vẹn không?

Không phải mọi cơ chế **mã hóa để bảo mật** đều cung cấp bảo đảm toàn vẹn chống sửa đổi. Nhiều hệ thống hiện đại dùng **authenticated encryption** theo giao thức chuẩn để đồng thời bảo vệ bí mật và phát hiện sửa đổi ciphertext, nhưng cần **quản lý khóa, nonce và xác minh tag** đúng. Không nên tự ghép thuật toán mật mã theo cảm tính.

### 5.3. Backup phục hồi cả ba mục tiêu?

Backup thường hỗ trợ **durability/khả năng phục hồi** và một phần **toàn vẹn** nếu kiểm tra/đối soát. Nhưng backup **không tự khôi phục bí mật** một khi thông tin đã bị lộ; không thể “thu hồi khỏi trí nhớ người đã xem” chỉ bằng khôi phục dữ liệu.

### 5.4. Mô hình tam giác là điểm khởi đầu

Ngoài CIA, hệ thống còn có thể cần **tính xác thực (authenticity), trách nhiệm giải trình (accountability), khả năng truy vết, quyền riêng tư, an toàn con người và tuân thủ**. Không nên ép mọi yêu cầu vào CIA khi thuộc tính bổ sung giải thích mục tiêu rõ hơn.

## 6. Tài sản (assets) là gì?

**Tài sản cần bảo vệ** là bất cứ thứ gì có giá trị đối với tổ chức/người dùng và có thể bị ảnh hưởng bởi sự cố. Không chỉ dữ liệu và máy tính:

| Nhóm tài sản | Ví dụ | Vì sao có giá trị |
|---|---|---|
| **Thông tin cá nhân** | Hồ sơ khách, địa chỉ, lịch sử đơn | Quyền riêng tư và nghĩa vụ bảo vệ |
| **Dữ liệu nghiệp vụ** | Số dư, tồn kho, đơn hàng, hóa đơn | Hoạt động và tính đúng tài chính |
| **Bí mật xác thực** | API key, khóa ký, credential, session token | Có thể trao quyền nếu lộ |
| **Dịch vụ** | API đặt hàng, cổng đăng nhập | Khả năng phục vụ người dùng |
| **Phần mềm** | Mã nguồn, pipeline triển khai, cấu hình | Kiểm soát logic và bản phát hành |
| **Hạ tầng** | Máy chủ, router, DNS, cloud account | Nền thực thi/lưu trữ |
| **Dữ liệu phái sinh** | Log, backup, data warehouse, cache | Có thể chứa bản sao nhạy cảm |
| **Kiến thức/tài liệu** | Thiết kế nội bộ, mô hình kinh doanh | Lợi thế và quyết định vận hành |
| **Niềm tin và uy tín** | Sự tin cậy của người dùng | Tác động sau sự cố |
| **Khả năng khôi phục** | Bản backup, khóa giải mã, runbook | Giảm thiệt hại khi lỗi |

### 6.1. “Asset owner” có nghĩa gì?

**Owner của tài sản** ở góc độ quản trị là vai trò chịu trách nhiệm **định nghĩa giá trị, quyền, mục tiêu bảo vệ, thời hạn giữ và rủi ro chấp nhận**. Owner không nhất thiết tự quản trị server.

Ví dụ:

- Bộ phận nghiệp vụ sở hữu **ý nghĩa và quyền xử lý** dữ liệu đơn hàng.
- Nhóm ứng dụng vận hành **API**.
- Nhóm dữ liệu vận hành **database**.
- Nhóm hạ tầng vận hành **backup và mạng**.

Một tài sản cần phân định cả **người quyết định chính sách** và **người vận hành kiểm soát**, không chỉ điền tên một team vào bảng.

### 6.2. Tài sản có thể là một quyền, không phải một file

Một tài khoản quản trị cloud có quyền sửa chính sách IAM, thay DNS, xem secrets hoặc xóa backup. Tài sản quan trọng ở đây là **quyền điều khiển hệ thống**. Tác động của việc lộ credential không thể đánh giá chỉ bằng dung lượng file chứa nó.

### 6.3. Bản sao cũng là tài sản

Hồ sơ khách hàng có thể có:

~~~text
Database chính
   ├── Replica
   ├── Backup
   ├── Search index
   ├── Redis cache
   ├── Data warehouse
   └── Debug log / export
~~~

Nếu bảo vệ database chính nhưng vô tình công khai bản export, **bí mật vẫn bị vi phạm**. Kiểm kê tài sản phải xét **bản sao, nơi truyền và nơi lưu tạm**, không chỉ bảng ban đầu.

## 7. Đánh giá tài sản theo tác động CIA

Một dữ liệu có thể cần mức bảo vệ khác tùy ngữ cảnh. Đừng kết luận `public/private` chỉ từ đuôi file hoặc loại máy chủ.

### 7.1. Ma trận tác động minh họa

| Tài sản | Mất bí mật | Mất toàn vẹn | Mất khả dụng |
|---|---|---|---|
| Trang giới thiệu công khai | Thấp (nội dung đã công bố) | Cao nếu bị sửa thành nội dung giả | Trung bình |
| Bản ghi thanh toán | Cao | **Rất cao** | Cao |
| API đặt hàng | Tùy dữ liệu API | Cao | **Rất cao** giờ cao điểm |
| Khóa ký token | **Rất cao** | Rất cao nếu bị thay | Cao nếu không thể ký/xác minh |
| Backup dữ liệu cá nhân | **Rất cao** | Cao | Cao khi cần phục hồi |
| Catalog ảnh sản phẩm | Thường thấp | Trung bình/cao nếu bị tráo | Trung bình/cao |
| Quy trình deploy | Cao nếu lộ bí mật | **Rất cao** nếu bản phát hành bị thay | Cao |

Đây là **định tính giả định**; điểm thực phải dựa trên tác động được chủ tài sản phê duyệt. Một trang công khai về hướng dẫn cấp cứu hoặc cảnh báo thiên tai có thể cần toàn vẹn và khả dụng đặc biệt cao, không thể suy từ nhãn “public” rằng nó ít quan trọng.

### 7.2. Khai báo nhu cầu ở mức tài sản

Ví dụ đơn hàng:

~~~text
Asset: order records
Owner: bộ phận vận hành bán hàng
Confidentiality: chỉ chủ đơn và nhân viên có vai trò phù hợp
Integrity: tổng tiền/trạng thái phải qua giao dịch và quy tắc chuyển trạng thái
Availability: tra cứu và tạo đơn theo mục tiêu dịch vụ
Retention: theo chính sách được phê duyệt
Recovery: backup, đối soát và kế hoạch khôi phục
~~~

Đây là dạng **data contract/security requirement** khởi đầu. Một yêu cầu bảo vệ hữu ích phải chỉ rõ **người dùng, hành động, thời điểm và phạm vi**.

### 7.3. Mức độ tác động là tương đối và phụ thuộc thời điểm

Việc mất API thanh toán trong 10 phút vào giờ ít người dùng có thể khác thiệt hại so với 10 phút trong đợt sale. Một tài liệu nội bộ có thể được công bố công khai sau ngày ra mắt, khiến yêu cầu bí mật thay đổi. **Phân loại cần được rà soát khi tài sản và mục đích sử dụng thay đổi.**

## 8. Kiểm kê tài sản: không thể bảo vệ thứ mình không biết đang tồn tại

Một **asset inventory** liệt kê tài sản, vị trí, người chịu trách nhiệm, dữ liệu mà nó xử lý, phụ thuộc và mức độ quan trọng. Danh sách này cần **được duy trì**, không chỉ được lập một lần khi bắt đầu dự án.

### 8.1. Mẫu bản ghi tài sản

| Trường | Ví dụ điền |
|---|---|
| ID tài sản | `ASSET-ORDERS-DB` |
| Tên/kiểu | Database đơn hàng |
| Owner nghiệp vụ | Nhóm vận hành đơn hàng |
| Custodian kỹ thuật | Nhóm quản trị dữ liệu |
| Dữ liệu xử lý | Đơn hàng, định danh user, địa chỉ giao hàng |
| Mục đích | Lưu và xử lý giao dịch |
| Vị trí/ranh giới | Vùng mạng private, các replica/backup liên quan |
| Chủ thể truy cập | Order service, reporting role hạn chế |
| Nhu cầu CIA | C cao, I rất cao, A cao |
| Retention/phục hồi | Theo chính sách dữ liệu và RPO/RTO |
| Phụ thuộc | IAM, mạng, DNS nội bộ, khóa, lưu trữ |
| Kiểm soát | Access control, audit, transaction, backup, giám sát |

**Đây là ví dụ**, không phải danh mục bắt buộc của một tiêu chuẩn cụ thể. Điều cốt yếu là owner và phạm vi bảo vệ đủ rõ để ra quyết định.

### 8.2. Tài sản “bóng”

Trong thực tế có thể xuất hiện:

- Tệp CSV do một nhân viên xuất ra.
- Bản sao database dùng để thử nghiệm.
- Bucket lưu log không còn được kiểm tra.
- Script tự chạy bằng API key có quyền cao.
- Một worker cũ nhưng vẫn chạy theo lịch.
- Cache tạm có dữ liệu cá nhân.

Những tài sản này dễ bị bỏ quên vì không nằm trong sơ đồ kiến trúc chính. Quy trình kiểm kê cần xét **sự tạo mới, thay đổi, chuyển giao và hủy tài sản**.

### 8.3. Dependency mapping

Một ứng dụng có thể có điểm lỗi chung:

~~~text
      Frontend
         |
       API
      / | \
     v  v  v
   Auth DB Queue
     \  |  /
      \ | /
    Cloud IAM / DNS
~~~

Hai hệ độc lập về tính toán có thể **cùng phụ thuộc** một dịch vụ định danh hoặc DNS. Khi xem khả dụng, phải tính những phụ thuộc chung này thay vì chỉ số bản sao của API.

### 8.4. Chủ tài sản phải xác nhận giá trị, không chỉ kỹ thuật

Nhóm kỹ thuật có thể biết bảng được sao lưu 4 giờ một lần; nhưng chỉ người chịu trách nhiệm nghiệp vụ mới quyết định **mất 4 giờ giao dịch có chấp nhận được không**. Kỹ thuật và nghiệp vụ phải thống nhất RPO/RTO và mục tiêu bí mật/toàn vẹn.

## 9. Phân loại dữ liệu và quy tắc xử lý

Một tổ chức có thể dùng các mức **Public / Internal / Confidential / Restricted** hoặc một hệ thống phân loại khác. Tên và số mức **không phổ quát**; mục tiêu là liên kết nhãn với **cách lưu, truyền, chia sẻ và xóa**.

### 9.1. Ví dụ chính sách phân loại đơn giản

| Mức minh họa | Dữ liệu ví dụ | Nguyên tắc xử lý |
|---|---|---|
| **Công khai** | Tài liệu sản phẩm đã công bố | Vẫn cần bảo vệ toàn vẹn và khả dụng |
| **Nội bộ** | Tài liệu vận hành không dành công khai | Giới hạn truy cập theo công việc |
| **Bảo mật** | Thông tin khách, hợp đồng chưa công bố | Phân quyền theo mục đích, bảo vệ truyền/lưu |
| **Hạn chế cao** | Khóa ký, credential quản trị, dữ liệu đặc biệt nhạy cảm | Quyền tối thiểu, kiểm soát nghiêm ngặt, giám sát |

Không tự xem nhãn “Internal” là bảo đảm dữ liệu **không chứa thông tin cá nhân**. Cần kiểm tra bản chất thông tin và nghĩa vụ pháp lý áp dụng.

### 9.2. Phân loại phải theo nội dung, không theo extension

Một file `debug.txt` có thể chứa **token và dữ liệu riêng**, trong khi file `catalog.json` có thể chứa thông tin hoàn toàn công khai. Phân loại `txt` là an toàn còn `json` là nguy hiểm là suy luận sai.

### 9.3. Chính sách xử lý theo mục đích

Cùng là địa chỉ giao hàng:

- Bộ phận vận chuyển có thể cần địa chỉ cho **đơn đang xử lý**.
- Bộ phận hỗ trợ có thể cần xem một phần địa chỉ để giải quyết sự cố.
- Hệ thống phân tích có thể chỉ cần **mã vùng tổng hợp**, không cần địa chỉ đầy đủ.
- Một nhân viên không có nhiệm vụ liên quan không nên được cấp quyền xem.

**Người có quyền đăng nhập** không mặc định có quyền biết mọi dữ liệu. Nên giới hạn theo **mục đích, vai trò, phạm vi bản ghi và thời gian**.

### 9.4. Gắn nhãn và lưu vết

Một nhãn dữ liệu hữu ích khi đi kèm người phê duyệt truy cập, chính sách mã hóa/log/chia sẻ, vị trí lưu và bản sao, thời hạn giữ/hủy, và quy trình xử lý sự cố. Nếu nhãn không ảnh hưởng hành vi hoặc quyền, nó chỉ là metadata trang trí.

## 10. Vòng đời thông tin: tạo, sử dụng, truyền, lưu, sao lưu, hủy

An toàn thông tin phải xét **vòng đời dữ liệu**:

~~~text
Thu thập / tạo
      |
      v
Xác thực và ghi
      |
      +--> Xử lý / truy vấn / phân tích
      |         |
      |         +--> Truyền qua API / mạng
      |         +--> Cache / index / export
      |
      +--> Backup / lưu trữ dài hạn
      |
      v
Hết mục đích / hết thời hạn
      |
      v
Xóa, ẩn danh hoặc lưu tiếp theo chính sách được phép
~~~

### 10.1. Data at rest, in transit và in use

| Trạng thái | Ví dụ | Kiểm soát cần xem |
|---|---|---|
| **At rest** | DB file, bucket, backup, disk | Access control, encryption, backup, retention |
| **In transit** | HTTPS request, DB connection, message | TLS/mTLS phù hợp, xác thực endpoint, chống sửa |
| **In use** | Bộ nhớ tiến trình, màn hình, kết quả truy vấn | Phân quyền, isolation, tránh log và leak |

Dữ liệu mã hóa khi lưu có thể xuất hiện **dưới dạng plaintext trong RAM ứng dụng** khi xử lý; phải bảo vệ cả nơi đó và những thành phần có quyền giải mã.

### 10.2. Data minimization và retention

Không thu thập dữ liệu không cần cho mục đích đã xác định. Khi hết thời hạn giữ hoặc không còn căn cứ, cần phương án **xóa/hủy/phân tách/anonymize** phù hợp với chính sách và luật áp dụng.

Một hệ thống backup bất biến có thể có chính sách xóa khác database chính; cần công bố đúng giới hạn kỹ thuật, không khẳng định đã xóa khỏi mọi bản sao khi chưa chứng minh.

### 10.3. Dữ liệu phát sinh từ dữ liệu gốc

Một báo cáo tổng hợp không tự an toàn chỉ vì không chứa email. Nếu nhóm đủ nhỏ hoặc có thể kết hợp với dữ liệu khác để suy ra cá nhân, vẫn có rủi ro tiết lộ. Đánh giá **khả năng tái định danh và ngữ cảnh sử dụng**, không chỉ xem tên trường.

### 10.4. Bảo mật dữ liệu thử nghiệm

Sao chép database thật sang môi trường dev/test có thể làm tăng bề mặt rò rỉ. Cân nhắc dữ liệu tổng hợp, khử định danh theo kỹ thuật phù hợp hoặc một môi trường có kiểm soát tương đương; **xóa tên** đơn thuần không nhất thiết đủ để dữ liệu thành vô danh.

## 11. Mối đe dọa, lỗ hổng, sự kiện và tác động

Bốn khái niệm cần tách bạch:

- **Tài sản (asset):** thứ cần bảo vệ.
- **Mối đe dọa (threat):** điều có thể gây hại, gồm con người, lỗi, sự cố môi trường.
- **Lỗ hổng (vulnerability):** điểm yếu hoặc điều kiện có thể bị khai thác hay khiến thiệt hại xảy ra.
- **Sự kiện (event/incident):** điều đã xảy ra hoặc đang diễn ra.
- **Tác động (impact):** hậu quả đối với tài sản, người dùng và hoạt động.

### 11.1. Ví dụ từ API

~~~text
Tài sản:          Đơn hàng riêng của khách
Mối đe dọa:       Truy cập ngoài quyền
Lỗ hổng:          API chỉ kiểm tra user đã đăng nhập,
                  không kiểm tra quyền trên order cụ thể
Sự kiện:          User A nhận dữ liệu đơn của B
Tác động:         Lộ thông tin cá nhân, mất tin cậy
Biện pháp:        Authorization cấp tài nguyên, kiểm thử,
                  log theo chính sách và giám sát bất thường
~~~

Đây là mô hình phân tích **phòng vệ**, không phải một quy trình khai thác hệ thống.

### 11.2. “Có lỗ hổng” và “đã bị khai thác” khác nhau

Một cấu hình sai có thể tồn tại nhưng chưa có bằng chứng bị lợi dụng. Tuy vậy, thiếu bằng chứng **không chứng minh chưa từng xảy ra rò rỉ**. Cần phân biệt **risk exposure** với **observed incident**, đồng thời đưa ra mức độ chắc chắn của chứng cứ.

### 11.3. Sự cố không nhất thiết là tấn công

Một lỗi migration ghi nhầm tiền có thể phá **toàn vẹn** mà không có attacker. Một đứt cáp hoặc mất điện kéo dài có thể phá **khả dụng** mà không có malware. Mô hình rủi ro cần rộng hơn danh sách kỹ thuật tấn công.

### 11.4. Attack surface

**Bề mặt tấn công** là tập các điểm tiếp xúc, chức năng, đầu vào, quyền và giao diện có thể bị tác động bởi chủ thể không tin cậy hoặc bởi lỗi trong môi trường.

Ví dụ một ứng dụng có endpoint công khai, form upload file, đường gọi admin, token trong CI/CD, package/dependency và cấu hình cloud/database. Chỉ bảo vệ giao diện web mà bỏ qua quyền CI/CD hoặc backup có thể vẫn để tài sản ở trạng thái rủi ro cao.

## 12. Rủi ro: kết hợp khả năng xảy ra và hậu quả

**Rủi ro** liên hệ sự kiện không mong muốn, **khả năng xảy ra** và **mức tác động** trong một bối cảnh. Cách biểu diễn định tính thường là:

\[
Risk \sim Likelihood \times Impact.
\]

Đây là **mô hình tư duy đơn giản**, không phải công thức xác suất chính xác cho mọi tình huống. Điểm 1–5 là **thang thứ bậc**, nên phép nhân chỉ cho một cách ưu tiên tương đối có giới hạn, không biến điểm số thành xác suất thật.

### 12.1. Ví dụ ma trận rủi ro minh họa

| Sự kiện | Khả năng (1–5) | Tác động (1–5) | Điểm tương đối |
|---|---:|---:|---:|
| Nhân viên gửi nhầm file nội bộ | 3 | 3 | 9 |
| Database ngừng phục vụ giờ cao điểm | 3 | 5 | 15 |
| Tệp CSS công khai lỗi trong một giờ | 3 | 2 | 6 |
| Khóa ký token quản trị bị lộ | 2 | 5 | 10 |

Các số là **giả định cho bài học**, không phản ánh thống kê hoặc đánh giá một tổ chức. Không nên kết luận 15 “lớn hơn 10 đúng 50% rủi ro” chỉ từ điểm số thô.

### 12.2. Likelihood không chỉ là “dễ bị tấn công”

Đánh giá có thể xét khả năng lỗi/sự cố xảy ra, chủ thể có động cơ, mức độ lộ ra ngoài, điểm yếu có thể bị lợi dụng, trạng thái thực tế của kiểm soát, và sự thay đổi môi trường. Đối với thiên tai hoặc lỗi phần cứng, không nhất thiết có người tấn công.

### 12.3. Tác động nhiều chiều

Tác động có thể là mất tiền, thời gian phục hồi, dữ liệu không còn đáng tin, vi phạm quyền riêng tư, gián đoạn dịch vụ quan trọng, chi phí điều tra/thông báo, hoặc mất uy tín.

Một rò rỉ nhỏ về **số lượng bản ghi** vẫn có thể có tác động cao nếu dữ liệu cực nhạy cảm; không đo rủi ro chỉ bằng số byte.

### 12.4. Rủi ro trước và sau biện pháp

- **Inherent risk:** rủi ro trước khi xét/áp dụng kiểm soát theo mô hình tổ chức.
- **Residual risk:** phần rủi ro còn lại sau khi triển khai kiểm soát.

Không có bảo đảm một biện pháp giảm residual risk xuống **0**. Cần một **risk owner** có thẩm quyền quyết định chấp nhận hay tiếp tục xử lý.

### 12.5. Độ không chắc chắn

Một điểm rủi ro có thể thiếu dữ liệu hoặc phụ thuộc giả định. Báo cáo nên nêu **nguồn bằng chứng, độ tin cậy và điều kiện thay đổi kết luận**, thay vì che giấu bất định bằng điểm số có nhiều chữ số thập phân.

## 13. Ranh giới tin cậy (trust boundary)

**Trust boundary** là nơi dữ liệu, quyền hoặc lời khẳng định về danh tính đi từ **phạm vi tin cậy này sang phạm vi khác**. Khi đi qua ranh giới cần kiểm chứng giả định thích hợp.

~~~text
[Internet / client không tin cậy]
             |
        HTTPS request
             v
-------- RANH GIỚI TIN CẬY --------
             |
        [API gateway]
             |
        [Application]
             |
-------- RANH GIỚI QUYỀN DB -------
             |
         [Database]
~~~

### 13.1. “Mạng nội bộ” chưa đủ để tin mọi request

Một service bên trong cụm có thể bị cấu hình sai hoặc sử dụng credential đã lộ. Kiểm tra **identity, quyền và dữ liệu nhận** ở ranh giới thích hợp vẫn cần thiết; không chỉ dựa vào địa chỉ IP nội bộ.

### 13.2. Danh tính đã xác thực không xác nhận dữ liệu caller chọn

Một token hợp lệ có thể nêu `sub=u-42`. Nhưng `order_id=o-99` trong URL vẫn là **giá trị caller chọn**; ứng dụng phải kiểm tra user `u-42` có quyền với đơn `o-99` không.

### 13.3. Forwarded headers và nguồn gốc yêu cầu

`X-Forwarded-For` hoặc `X-Forwarded-Proto` có thể được client tự khai. Backend chỉ nên tin các header này khi chúng được **proxy đáng tin cậy thiết lập hoặc chuẩn hóa** theo trust chain cấu hình.

### 13.4. Dữ liệu từ database có luôn đáng tin?

Database có thể chứa dữ liệu người dùng nhập từ hôm trước, hoặc dữ liệu từ đối tác. Khi hiển thị, ứng dụng vẫn cần **output encoding/validation theo ngữ cảnh**. Một trường “đã lưu trong DB” không tự trở thành HTML/SQL an toàn.

### 13.5. Sơ đồ luồng dữ liệu (DFD)

Một DFD giúp xác định:

- **External entities:** trình duyệt, đối tác, admin.
- **Processes:** API, worker, xử lý thanh toán.
- **Data stores:** DB, cache, file.
- **Data flows:** request, event, backup.
- **Trust boundaries:** nơi dữ liệu/quyền đổi phạm vi.

Không cần sơ đồ quá phức tạp; điều quan trọng là **không quên đường dữ liệu đi vòng qua luồng chính**, như export, backup hoặc admin API.

## 14. Threat modeling ở mức nền tảng

**Threat modeling** là quá trình có cấu trúc để hiểu **hệ thống, tài sản, những điều có thể xảy ra sai, tác động và phương án giảm rủi ro**. Đây không phải chỉ là liệt kê kỹ thuật tấn công, mà giúp đưa ra quyết định phòng vệ có thể kiểm tra.

### 14.1. Quy trình năm câu hỏi

1. **Chúng ta đang xây gì?** Thành phần, luồng dữ liệu, trust boundaries.
2. **Điều gì cần bảo vệ?** Tài sản và mục tiêu CIA.
3. **Điều gì có thể sai?** Lỗi, lạm dụng, quyền quá rộng, lỗi phụ thuộc.
4. **Chúng ta sẽ làm gì?** Ngăn ngừa, phát hiện, hạn chế tác động, khôi phục.
5. **Làm sao biết hiệu quả?** Test, metric, audit, diễn tập và cập nhật mô hình.

### 14.2. Ví dụ dịch vụ tải tài liệu

~~~text
Người dùng → API xem tài liệu → Object storage
                   |
                   +→ Audit log
~~~

Phân tích:

- **Tài sản:** file, metadata chủ sở hữu, credential truy cập storage.
- **Bí mật:** người lạ không xem được file private.
- **Toàn vẹn:** người không có quyền không được sửa/xóa.
- **Khả dụng:** người có quyền tải file trong SLO.
- **Ranh giới:** client–API, API–storage, API–log.
- **Kiểm soát:** auth/authz từng file, URL tải giới hạn quyền/thời gian, backup, audit và giới hạn tải.

Mô hình thực tế còn cần tài liệu hóa vòng đời file, quyền chia sẻ, retention và biện pháp xử lý sự cố.

### 14.3. STRIDE như bộ câu hỏi hỗ trợ

| Chữ | Nhóm rủi ro | Câu hỏi minh họa |
|---|---|---|
| **S — Spoofing** | Mạo danh | Danh tính được xác minh như thế nào? |
| **T — Tampering** | Sửa đổi | Dữ liệu có bị thay ngoài quy tắc? |
| **R — Repudiation** | Chối bỏ | Có bằng chứng thích hợp để đối soát không? |
| **I — Information Disclosure** | Lộ thông tin | Ai có thể xem dữ liệu vượt quyền? |
| **D — Denial of Service** | Làm gián đoạn | Nút cổ chai nào có thể cạn tài nguyên? |
| **E — Elevation of Privilege** | Leo thang quyền | Vai trò có thể vượt quyền hợp lệ không? |

STRIDE là **công cụ gợi câu hỏi**, không phải danh sách mọi rủi ro; một lỗi làm tròn tiền có thể phá toàn vẹn nghiệp vụ mà không cần attacker.

### 14.4. Không phải mọi lỗ hổng có cùng mức ưu tiên

Một lỗi ảnh hưởng ảnh công khai và một lỗi cho phép sửa số dư trái phép cần ưu tiên khác nhau. Threat model phải kết hợp **tài sản, tác động, khả năng và kiểm soát hiện có**, chứ không chỉ đếm số cảnh báo.

## 15. Biện pháp kiểm soát: ngăn ngừa, phát hiện, sửa chữa và phục hồi

| Vai trò | Mục tiêu | Ví dụ |
|---|---|---|
| **Preventive** | Giảm khả năng sự kiện xảy ra | Phân quyền tối thiểu, MFA phù hợp, validation |
| **Detective** | Phát hiện sớm sự cố | Monitoring, audit, kiểm tra toàn vẹn |
| **Corrective** | Sửa hậu quả hoặc trạng thái sai | Thu hồi token, sửa dữ liệu/cấu hình |
| **Recovery** | Khôi phục hoạt động/dữ liệu | Backup restore, failover, runbook |
| **Deterrent** | Giảm động cơ vi phạm | Chính sách và giám sát được thông báo hợp pháp |
| **Compensating** | Giảm rủi ro khi kiểm soát chính chưa khả thi | Kiểm soát bổ sung có scope rõ |

Một biện pháp có thể thuộc nhiều nhóm. Ví dụ audit log là detective; nếu gắn với quy trình ứng cứu và thu hồi credential khi cần, hệ còn có phần corrective.

### 15.1. Defense in depth

~~~text
Internet
  → Chính sách edge / hạn chế lưu lượng
  → Xác thực và phân quyền ở API
  → Validation và bất biến nghiệp vụ
  → Quyền database tối thiểu / transaction
  → Audit + phát hiện bất thường
  → Backup và kế hoạch phục hồi
~~~

Không lớp nào bảo đảm an toàn tuyệt đối. **Nhiều lớp độc lập** giúp một sai sót không nhất thiết phá toàn hệ, nhưng cần tránh mọi lớp cùng dựa vào **một giả định sai**.

### 15.2. Principle of least privilege

Cấp **ít quyền nhất đủ hoàn thành nhiệm vụ** trong phạm vi/thời gian cần thiết. Service chỉ đọc catalog không cần quyền xóa toàn bộ bảng đơn hàng.

### 15.3. Secure defaults và fail safely

Khi thiếu thông tin về quyền, hệ nên chọn hành vi **không tiết lộ/không cho sửa trái phép**, thay vì tự cấp quyền. Nhưng khi từ chối vì lỗi phụ thuộc, cũng phải xem **khả dụng** và thông báo phù hợp; không luôn coi fail-open hoặc fail-closed thích hợp với mọi chức năng.

### 15.4. Kiểm soát phải có cách kiểm chứng

“Đã bật logging” không đủ nếu không ai đọc, nếu log thiếu ID tương quan hoặc lại ghi token bí mật. Một yêu cầu kiểm soát nên kèm **test, metric hoặc bằng chứng cấu hình có thể quan sát**.

## 16. Bảo vệ bí mật bằng danh tính, quyền truy cập và phân tách trách nhiệm

Bí mật không thể bảo vệ chỉ bằng một bức tường mạng. Cần biết **chủ thể nào đang yêu cầu**, **quyền nào được cấp**, và **quyền ấy cần được kiểm tra ở đâu**.

### 16.1. Chủ thể, tài nguyên, hành động và ngữ cảnh

Một quyết định phân quyền có thể được mô tả:

\[
Allow(s, a, r, c) \in \{\mathrm{true},\mathrm{false}\},
\]

với \(s\) là **subject** (chủ thể), \(a\) là **action**, \(r\) là **resource**, \(c\) là **context**. Ví dụ:

~~~text
Subject:  user-42
Action:   read
Resource: order-210
Context:  phiên hợp lệ, user là chủ đơn, đơn không bị hạn chế
Decision: ALLOW hoặc DENY
~~~

Đây là mô hình khái niệm, không phải một hàm có thể trả `true` chỉ từ một field trong URL.

### 16.2. RBAC, ABAC và phân quyền theo bản ghi

| Mô hình | Ý tưởng | Ví dụ |
|---|---|---|
| **RBAC** | Quyền gắn với role | Role `support_readonly` được xem một số trường |
| **ABAC** | Dựa trên thuộc tính của subject/resource/context | Chỉ xem tài liệu của tenant hiện tại |
| **Owner/resource-based** | Kiểm tra quyền theo tài nguyên cụ thể | User chỉ xem đơn của mình |
| **Capability-based** | Quyền gắn với một token/handle được cấp theo phạm vi | URL tải file có phạm vi và hạn ngắn |

Các mô hình có thể kết hợp. Một nhân viên có role `support` vẫn có thể cần **lý do xử lý một đơn cụ thể**, hoặc bị giới hạn trường nhạy cảm theo nhiệm vụ.

### 16.3. Xác thực nhiều yếu tố và phishing resistance

**MFA** kết hợp các yếu tố độc lập phù hợp như điều người dùng biết, sở hữu hoặc là. Nhưng không phải mọi MFA chống lừa đảo ở cùng mức; chính sách cho tài khoản quản trị nên xem **mức chống phishing, cơ chế recovery và bảo vệ phiên**.

Không được xem “bật MFA” đồng nghĩa token phiên không thể bị lộ hoặc endpoint không thể có lỗi authorization.

### 16.4. Quản lý vòng đời quyền

~~~text
Tạo tài khoản → Cấp quyền → Sử dụng → Rà soát định kỳ
                              |
                              v
                         Đổi vai trò
                              |
                              v
                         Thu hồi / Xóa
~~~

Quyền cấp trước đây có thể không còn phù hợp khi nhân viên chuyển nhóm hoặc kết thúc hợp tác. **Offboarding và thu hồi quyền** là một phần của confidentiality, không phải công việc quản trị tách rời.

### 16.5. Không cấp quyền rộng chỉ để sửa lỗi nhanh

Khi một job không đọc được bảng, cấp `superuser` cho job có thể giúp nó chạy nhưng mở rộng phạm vi hậu quả nếu token bị lộ hoặc code lỗi. Cần xác định **quyền tối thiểu thật sự thiếu**, điều chỉnh đúng scope và ghi lại lý do.

### 16.6. Phân tách nhiệm vụ

Với hành động nhạy cảm như xóa backup, đổi chính sách thanh toán hoặc phát hành mã vào production, có thể cần **phê duyệt độc lập**. Đây là kiểm soát quản trị và toàn vẹn, giảm nguy cơ một tài khoản bị lạm dụng gây thiệt hại lớn.

## 17. Mật mã học ở góc độ mục tiêu CIA

**Cryptography** cung cấp công cụ bảo vệ một số thuộc tính dưới những **giả định toán học và quản lý khóa**. Muốn chọn đúng cần phân biệt mã hóa, hash, MAC, chữ ký và mật khẩu.

### 17.1. Mã hóa đối xứng

Với khóa bí mật \(K\):

\[
C=Enc_K(M),\qquad M=Dec_K(C).
\]

\(M\) là plaintext, \(C\) là ciphertext. Thuật toán đúng phải được dùng trong **mode/giao thức chuẩn**, với nonce/IV và kiểm tra xác thực theo yêu cầu. Không tự xây “mã hóa” bằng phép XOR tĩnh hoặc đổi chỗ ký tự.

### 17.2. Mã hóa không tự xác thực toàn vẹn

Một thiết kế chỉ tập trung **che nội dung** không nhất thiết phát hiện được dữ liệu mã hóa đã bị thay. **Authenticated encryption** (ví dụ một cơ chế AEAD đã được chuẩn hóa và triển khai đúng) vừa bảo mật vừa cung cấp cơ chế kiểm tra tính xác thực ciphertext theo phạm vi thuật toán. Không bỏ qua bước xác minh tag trước khi tin plaintext.

### 17.3. Hash và checksum

\[
h=H(M).
\]

Hash mật mã là phép biến đổi một chiều có các mục tiêu an toàn như chống tìm va chạm ở mức phù hợp. Hash **không giấu nội dung**: nếu \(M\) là một mật khẩu dễ đoán hoặc giá trị có không gian nhỏ, người khác vẫn có thể thử những giá trị khả dĩ.

**Checksum** như CRC chủ yếu giúp phát hiện lỗi truyền/lưu ngẫu nhiên theo giới hạn thuật toán; không dùng CRC để chống người cố tình sửa dữ liệu vì có thể tính lại dễ dàng.

### 17.4. MAC và chữ ký số

| Cơ chế | Có bí mật nội dung? | Kiểm tra thay đổi/xác thực nguồn? | Phụ thuộc |
|---|---|---|---|
| Hash riêng lẻ | Không | Không đủ chống người sửa cả dữ liệu và hash | Thuật toán hash |
| **MAC** | Không tự mã hóa | Có, đối với bên nắm khóa bí mật dùng chung | Bảo vệ khóa dùng chung |
| **Chữ ký số** | Không tự mã hóa | Có, với private key ký và public key verify đáng tin | PKI/khóa, quy tắc ký |
| **AEAD** | Có | Có, theo message/associated data và mô hình thuật toán | Khóa, nonce, tag |

Chữ ký không tự chứng minh **sự kiện ghi trong tài liệu là đúng**; nó giúp chứng minh dữ liệu được ký bằng một private key tương ứng, trong phạm vi tin cậy khóa và giao thức.

### 17.5. Mật khẩu không nên mã hóa để “giải mã lại”

Khi hệ thống cần xác thực mật khẩu, cách thiết kế đúng thường là dùng **hàm dẫn xuất/hash mật khẩu chuyên dụng, có salt duy nhất và tham số chi phí phù hợp**, thay vì lưu plaintext hoặc dùng hash nhanh không salt. Những lựa chọn thuật toán, tham số và cơ chế nâng cấp phụ thuộc môi trường/threat model và cần dựa trên thư viện đáng tin cậy.

Mật khẩu đã nhập vào frontend cũng phải được bảo vệ khi truyền và xử lý; **hash ở backend không thay thế TLS**.

### 17.6. Quản lý khóa mới là vấn đề vận hành trọng tâm

Phải biết:

- Ai tạo/được dùng khóa?
- Khóa lưu trong đâu, ai có quyền đọc?
- Xoay khóa (*rotation*) thế nào?
- Dữ liệu cũ còn giải mã được không khi đổi khóa?
- Khóa có được backup và khôi phục hợp lệ không?
- Nếu nghi lộ, cần thu hồi và xử lý ảnh hưởng gì?

Mã hóa tốt nhưng để key trong source repository hoặc log có thể làm **bí mật của hệ thống mất ý nghĩa**.

### 17.7. TLS bảo vệ những đoạn nào?

~~~text
Browser ==TLS==> Reverse proxy --HTTP--> App
~~~

TLS bảo vệ **đoạn client–proxy** theo cấu hình, nhưng nếu proxy giải mã thì đoạn proxy–app đã là một **kết nối khác**. Nếu cần bảo vệ đoạn ấy, có thể sử dụng TLS/mTLS phù hợp; không tự gọi toàn bộ chuỗi là một kênh TLS đầu-cuối tới app.

## 18. Kiểm soát toàn vẹn: validation, transaction, version và audit

**Integrity** thường cần nhiều lớp:

~~~text
Input validation
    |
    v
Authorization kiểm tra người được sửa
    |
    v
Business invariants
    |
    v
Transaction / conditional commit
    |
    v
Audit, đối soát và khả năng phục hồi
~~~

### 18.1. Validate không đồng nghĩa dữ liệu là đáng tin

Ví dụ một `quantity` là integer dương vẫn **không chứng minh** user được mua sản phẩm đó, có tồn kho đủ hay tổng giá tính đúng. Validation là một bước cần thiết nhưng không thay thế authorization và business logic.

### 18.2. Bất biến và ràng buộc

Với tồn kho:

\[
\forall sku:\quad remaining(sku) \ge 0.
\]

Một ứng dụng có thể kiểm tra trước khi update, nhưng hai request cạnh tranh vẫn có thể đọc cùng số lượng cũ. Phải bảo vệ tại **điểm commit**.

Ví dụ PostgreSQL minh họa:

~~~sql
UPDATE inventory
SET remaining = remaining - 2
WHERE sku = 'book-7'
  AND remaining >= 2;
~~~

Ứng dụng phải xem **số dòng thực sự được cập nhật** để biết có chấp nhận được không, và dùng transaction phù hợp khi một đơn liên quan nhiều sản phẩm hoặc nhiều bảng. Đây là ví dụ ngôn ngữ SQL, **không được chạy trên database thật** khi chưa có bối cảnh và phê duyệt.

### 18.3. Referential integrity và uniqueness

Khóa ngoại giúp ngăn tham chiếu đến record không hợp lệ theo ràng buộc DB. Ràng buộc duy nhất giúp ngăn trùng theo semantics index. Nhưng chúng không tự chứng minh **quyền sở hữu**, **ngữ nghĩa tài chính** hoặc toàn bộ điều kiện nghiệp vụ.

### 18.4. Idempotency

Nếu một `POST /orders` đã commit nhưng response mất, client có thể gửi lại. Muốn tránh tạo trùng, có thể dùng **request ID/idempotency key**, lưu trạng thái và kết quả trong phạm vi transaction phù hợp. Timeout không tự đồng nghĩa request chưa chạy.

### 18.5. Đối soát và phát hiện lỗi âm thầm

Một hệ có thể đối chiếu:

- Tổng các dòng hàng và tổng hóa đơn.
- Ledger entries cân đối theo quy tắc nghiệp vụ.
- Số lượng hàng đã giữ và hàng khả dụng.
- Số sự kiện đã xử lý và giao dịch đã commit.

Một bản ghi vẫn tồn tại trong DB không chứng minh **mọi con số trong đó đúng**. Integrity cần phép kiểm chứng **ngữ nghĩa**.

### 18.6. Audit: ai, khi nào, hành động gì?

Audit nên ghi **chủ thể, hành động, tài nguyên, kết quả, thời điểm, request ID**, theo nhu cầu điều tra và chính sách riêng tư. Nếu audit log chứa mọi payload nhạy cảm, chính log có thể trở thành **rủi ro confidentiality**.

### 18.7. Kiểm soát đường triển khai mã nguồn

Một phần mềm chạy đúng hôm nay vẫn có thể bị thay bằng bản build không được phê duyệt. Toàn vẹn của hệ thống còn cần **kiểm soát nguồn mã, quyền CI/CD, integrity của artifact, phê duyệt và cách triển khai**, không chỉ CHECK constraint trong database.

## 19. Kiểm soát khả dụng: giới hạn tải, dự phòng và khôi phục

Muốn dịch vụ khả dụng, phải xây cho **sự cố có thể xảy ra**, thay vì giả định mọi máy/nút mạng sẽ luôn hoạt động.

### 19.1. Redundancy và failover

~~~text
          Load balancer
             /    \
            v      v
          App A   App B
             \    /
           Shared DB
~~~

Khi App A lỗi, proxy có thể ngừng gửi request mới tới A và chuyển sang B. Nhưng:

- Các request **đang thực hiện trên A** vẫn có thể lỗi hoặc có trạng thái không rõ.
- B có thể không đủ sức nhận toàn bộ tải.
- Cả hai có thể cùng hỏng vì **DB hoặc DNS chung**.

Do đó cần kết hợp **health checks, capacity và xử lý retry an toàn**.

### 19.2. Bounded queues và backpressure

Nếu producer gửi nhanh hơn consumer xử lý, backlog tăng:

\[
\Delta Q \approx (\lambda-\mu)t
\]

trong mô hình tốc độ đều, backlog chưa bị giới hạn, \(\lambda>\mu\). Ví dụ 400 yêu cầu/giây tới một worker chỉ xử lý 300/giây trong 20 giây, backlog có thể tăng khoảng:

\[
(400-300)\cdot20 = 2000\text{ yêu cầu}.
\]

Đây là **bài tính minh họa**, không phải đo thực tế. Queue hữu hạn, rate limit và load shedding có thể ngăn cạn RAM; nhưng phải quy định **từ chối có nghĩa**, không âm thầm báo thành công cho yêu cầu bị bỏ.

### 19.3. Circuit breaker và retry budget

Retry vô hạn có thể làm một dịch vụ đang lỗi **càng quá tải**. Cần:

- Deadline tổng.
- Retry có giới hạn cho thao tác **an toàn để lặp**.
- Backoff và jitter theo chính sách.
- Circuit breaker/fallback khi phụ thuộc không phục hồi.
- Giám sát số attempts, error rate, p95/p99.

Với thao tác thanh toán, **không được suy từ timeout rằng chưa commit** rồi lặp lại không có idempotency.

### 19.4. Backup, restore và RPO/RTO

- **RPO** (*Recovery Point Objective*): mức mất dữ liệu do điểm khôi phục tối đa được chấp nhận.
- **RTO** (*Recovery Time Objective*): thời gian mục tiêu để khôi phục chức năng.

Ví dụ giả định: RPO 5 phút và RTO 30 phút nghĩa là doanh nghiệp mong chấp nhận mất tối đa khoảng 5 phút dữ liệu theo phạm vi được định nghĩa và khôi phục trong 30 phút. **Có backup mỗi 5 phút không tự chứng minh đạt RPO/RTO**; cần tính tính nhất quán, phục hồi log, dữ liệu external và thử restore.

### 19.5. Redundancy không tự bảo vệ toàn vẹn

Nếu một bản ghi bị sai và lập tức replication sang ba bản sao, hệ thống có **ba bản sai nhất quán**. Backup phiên bản lịch sử, audit và công cụ đối soát vẫn cần thiết. Replica không thay thế backup.

### 19.6. Graceful degradation

Khi DB đặt hàng gián đoạn, website có thể vẫn cho khách **xem catalog công khai từ cache có policy phù hợp**, nhưng không nên báo **đã tạo đơn thành công** khi transaction chưa được xác minh. Khả dụng cao không được đánh đổi bằng **nói sai trạng thái nghiệp vụ**.

### 19.7. Quan sát khả dụng theo hành trình người dùng

Một health endpoint trả `200` không đủ. Cần synthetic checks hoặc metrics theo **hành động chính**: đăng nhập, tra cứu, đặt hàng, thanh toán, tải tệp. Tình huống có DNS hoạt động, API trả response nhưng DB commit lỗi vẫn là **sự cố khả dụng** cho người dùng.

## 20. Hệ điều hành: tài sản và ranh giới ở mức tiến trình, tệp và tài nguyên

Ở cấp hệ điều hành, các tiến trình chạy với **quyền**, dùng CPU/RAM/file/network và chia sẻ một số tài nguyên. CIA của một ứng dụng phụ thuộc việc hệ điều hành và cấu hình cô lập các tài nguyên đó.

### 20.1. Process isolation và quyền truy cập tệp

Hai tiến trình không nên mặc định được đọc mọi tệp của nhau. Tài khoản hệ điều hành, quyền file/directory, sandbox và các cơ chế cô lập giúp giới hạn tác động nếu một tiến trình lỗi.

Ví dụ logic:

~~~text
Web app process:
  đọc template/cấu hình không nhạy cảm
  kết nối database bằng credential có quyền hạn chế
  không có quyền đọc private key dùng cho hệ không liên quan
  không có quyền xóa toàn bộ backup
~~~

Nếu mọi tiến trình cùng chạy dưới tài khoản quản trị có thể đọc/xóa tất cả, một lỗi phần mềm nhỏ có thể có tác động rộng hơn.

### 20.2. Quyền truy cập chỉ là một lớp

Khi một process có quyền đọc tệp vì cần chức năng, bug trong process vẫn có thể làm lộ dữ liệu ra response/log. Cần kết hợp **quyền OS**, **validation**, **authorization nghiệp vụ**, **monitoring** và quản lý secret.

### 20.3. Patch và thay đổi hệ thống

Hệ điều hành và thư viện có thể tồn tại lỗ hổng đã biết. Quản lý bản vá cần **kiểm kê phiên bản, thử tương thích, triển khai theo kế hoạch và theo dõi lỗi sau cập nhật**. Chỉ “cài bản mới nhất ngay” cũng có rủi ro phá khả dụng nếu không kiểm thử; ngược lại không cập nhật kéo dài có thể làm tăng exposure.

### 20.4. Resource limits

Giới hạn CPU/RAM, file descriptor, số tiến trình và quota có thể **giảm ảnh hưởng của công việc lỗi** tới phần còn lại. Nhưng đặt giới hạn quá thấp làm service bị kill/throttle thường xuyên, giảm khả dụng; cần đo workload và có cảnh báo.

### 20.5. Swap, disk và dữ liệu nhạy cảm

Một giá trị bí mật trong bộ nhớ có thể tồn tại trong log, dump, crash report, swap hoặc snapshot tùy hệ. Khi đánh giá bí mật, đừng chỉ nhìn vào file cấu hình nguồn; hãy xem **đường đi thực tế của dữ liệu** và chính sách quản lý bản dump/bản sao.

### 20.6. Container và VM

Container cung cấp cô lập theo cơ chế kernel và cấu hình; VM có ranh giới ảo hóa riêng. **Không công nghệ nào mặc định “bảo mật tuyệt đối”**. Quyền host, mount, runtime, network policy, image source và các API điều khiển đều là phần của threat model.

## 21. Mạng: bảo vệ dữ liệu qua các hop và kiểm soát đường truy cập

Khi request đi qua mạng:

~~~text
Browser --Internet--> Edge proxy --Internal network--> App --DB connection--> DB
~~~

Cần hỏi **mỗi đoạn có mã hóa/xác thực không, ai có thể quan sát/đổi dữ liệu, và nếu một đoạn lỗi thì chuyện gì xảy ra**.

### 21.1. TLS và danh tính endpoint

TLS được cấu hình đúng có thể giúp xác thực endpoint và bảo vệ bí mật/toàn vẹn của lưu lượng giữa hai đầu kết nối theo giao thức. Nhưng:

- Khi **TLS termination ở proxy**, proxy là một endpoint có quyền xem dữ liệu.
- Nếu backend được gọi qua đường không bảo vệ, dữ liệu có thể lộ trong đoạn ấy.
- Xác thực chứng chỉ/cấu hình trust không đúng làm yếu mô hình bảo mật.

“Có biểu tượng ổ khóa trong browser” không chứng minh backend đã bảo vệ mọi bản sao dữ liệu.

### 21.2. Segmentation và network policy

Hệ thống nên chỉ cho phép đường kết nối cần thiết:

~~~text
Internet   → 443 → Edge
Edge       → port dịch vụ → App
App        → port DB → Database
Không mở Database trực tiếp ra Internet nếu không có lý do/phương án được phê duyệt.
~~~

Network segmentation giảm bề mặt kết nối và khả năng lan rộng của sự cố, nhưng **không thay thế phân quyền DB** hay xác thực service.

### 21.3. DNS và availability

DNS là thành phần giúp client tìm endpoint. Dù app và DB khỏe, nếu DNS không phân giải được hoặc bản ghi sai, user có thể không truy cập. Cần quản lý **quyền thay đổi DNS, TTL, cấu hình dự phòng và giám sát từ bên ngoài**.

Một DNS record không đúng cũng có thể ảnh hưởng **bí mật/toàn vẹn** nếu client bị hướng tới điểm không đáng tin, tùy các cơ chế xác thực đầu cuối.

### 21.4. Proxy headers và client IP

Trong mô hình reverse proxy, backend có thể thấy IP của proxy thay vì IP khách. Các header truyền IP gốc có thể bị **client tự khai**, nên logic rate limit/allowlist không được tin tùy ý dữ liệu này. Cần **trusted proxy configuration**.

### 21.5. Phòng thủ trước gián đoạn lưu lượng

Nâng khả dụng có thể dùng CDN, giới hạn kết nối, rate limiting, autoscaling, traffic shaping và dịch vụ bảo vệ theo khả năng hạ tầng. Không có một cấu hình tĩnh nào bảo đảm chống mọi quy mô sự cố. Cần đánh giá **capacity, quy tắc từ chối, chi phí, khả năng điều tra và đường failover**.

### 21.6. Một kết nối bảo mật vẫn có thể mang lệnh sai

TLS bảo vệ request trên đường truyền không làm một `POST` **tự có quyền hợp lệ**. Server vẫn phải **xác thực danh tính, kiểm tra phân quyền, xác minh nghiệp vụ và kiểm soát đồng thời**.

## 22. Cơ sở dữ liệu: bảo vệ nội dung, quy tắc và khả năng truy cập

Database là ví dụ rõ nhất về việc cùng một hệ cần đủ CIA:

| Mục tiêu | Lỗi ví dụ | Kiểm soát |
|---|---|---|
| Bí mật | Role báo cáo đọc thông tin khách không cần thiết | Role hạn chế, row/column policies, audit |
| Toàn vẹn | Hai transaction giữ quá số lượng tồn kho | Conditional update, transaction, constraint |
| Khả dụng | Hết connection pool, lock dài, disk đầy | Pool limit, giám sát, backup/replication, tối ưu |

### 22.1. Quyền database phải phù hợp ứng dụng

Tài khoản chỉ đọc catalog không cần `DROP TABLE`. Worker chỉ cập nhật trạng thái đơn không cần truy cập khóa ký token. Quyền DB nên tách theo **ứng dụng và trách nhiệm**, với các ngoại lệ được phê duyệt rõ.

### 22.2. Row-level policy và kiểm tra ở app

Một số DB cung cấp **row-level security**, hạn chế row theo chính sách ở tầng DB. Đây là một biện pháp mạnh khi cấu hình đúng, nhưng phải xác định **vai trò thực thi, session context, quyền bypass và semantics transaction**. App vẫn cần thiết kế authorization rõ để tránh phụ thuộc vào giả định không được kiểm chứng.

### 22.3. SQL parameterization

Không ghép giá trị input do client chọn vào cú pháp SQL bằng nối chuỗi. Dùng **parameterized queries/prepared statements** theo driver, để dữ liệu được xử lý như **giá trị**, không phải đoạn SQL.

~~~python
def get_order(conn, order_id: str):
    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT id, customer_id, status FROM orders WHERE id = %s",
            (order_id,),
        )
        return cursor.fetchone()
~~~

Đây là cú pháp **minh họa theo DB-API/driver hỗ trợ placeholder `%s`**; không phải mọi driver dùng cùng placeholder. Và truy vấn được parameterize **không tự kiểm tra user có quyền xem order đó**: phải thêm authorization theo hợp đồng.

### 22.4. Transaction và isolation

Khi chuyển tiền/giữ tồn kho, không phải cứ hai câu `UPDATE` lần lượt thành công là giao dịch nghiệp vụ tự nguyên tử. Cần **transaction boundary, isolation/locking phù hợp, kiểm tra điều kiện** và xử lý lỗi commit/timeout.

### 22.5. Backup không phải replica

Một replica có thể sao chép **việc xóa nhầm** và dữ liệu đã bị hỏng. Backup có phiên bản/lịch sử phục hồi có thể hỗ trợ quay lại, nhưng restore về quá khứ cũng có thể **mất các giao dịch hợp lệ mới**. Cần kế hoạch đối soát và PITR theo hạ tầng.

### 22.6. Migration ảnh hưởng CIA

Đổi schema có thể:

- Làm lộ dữ liệu nếu bản sao thử nghiệm thiếu quyền.
- Làm mất toàn vẹn nếu conversion sai.
- Làm giảm khả dụng nếu khóa bảng lâu hoặc làm replica lag.

Vì thế migration là một hoạt động **quản lý rủi ro dữ liệu**, không chỉ là code review SQL.

## 23. Ứng dụng/API: bảo vệ ở nơi hiểu nghiệp vụ

Hệ điều hành và mạng thường không biết một `order_id` thuộc user nào. **Ứng dụng** phải thực hiện kiểm soát những quy tắc mà chỉ tầng nghiệp vụ mới hiểu.

### 23.1. Authentication rồi authorization cấp tài nguyên

Ví dụ một API để xem đơn hàng:

~~~python
def get_order_for_user(repository, order_id: str, user_id: str):
    order = repository.get(order_id)
    if order is None:
        return None
    if order.customer_id != user_id:
        raise PermissionError("Not authorized for this order")
    return {
        "order_id": order.id,
        "status": order.status,
    }
~~~

Đây là ví dụ logic, giả định `user_id` được lấy từ **ngữ cảnh xác thực đáng tin**, không phải user tự đặt vào body. Nếu hệ có nhóm hỗ trợ/ủy quyền chia sẻ, chính sách thực phải rộng hơn phép so owner đơn giản. Response cố ý **chỉ chứa những trường cần thiết** để giảm tiết lộ.

### 23.2. Input validation và output encoding

Kiểm tra kiểu/độ dài/miền giá trị của dữ liệu đầu vào. Khi xuất dữ liệu lên HTML, JSON, SQL hoặc shell, dùng **encoder hoặc API phù hợp ngữ cảnh**, không lấy một hàm escape chung cho mọi môi trường. Đừng nhầm “đã validate một chuỗi” với “chuỗi ấy an toàn ở mọi parser”.

### 23.3. Secrets không đặt trong code và response

API key, DB password hoặc private key không nên nằm trong mã nguồn commit, ảnh chụp lỗi, log, URL query hoặc response trả cho browser. Cần **secret manager/quản lý quyền** theo môi trường và khả năng rotation/revocation.

### 23.4. Các giới hạn để bảo vệ khả dụng

Giới hạn kích thước upload, số request, thời gian xử lý, độ dài truy vấn và tổng công việc theo yêu cầu. Nếu một API cho phép truy vấn không giới hạn tạo quá nhiều kết quả, hệ có thể hết RAM dù không có lỗi xác thực.

### 23.5. Đừng tin kết quả tính toán ở phía client

Frontend có thể hiển thị tổng tiền, nhưng backend cần tự **xác minh lại giá, quantity, discount và quyền áp dụng** trước commit. Người dùng có thể kiểm soát request của mình; giá trị gửi từ browser không phải dữ liệu authoritative.

### 23.6. Một bài toán tích hợp ba mục tiêu

~~~text
POST /orders
  1. Xác thực request                → danh tính hợp lệ
  2. Kiểm tra quyền mua/địa chỉ       → bí mật & phân quyền
  3. Kiểm tra giá, tồn kho            → toàn vẹn
  4. Transaction + idempotency key    → toàn vẹn khi cạnh tranh/retry
  5. Giới hạn tải, timeout rõ         → khả dụng
  6. Audit + metric + backup          → phát hiện và phục hồi
~~~

**Không báo đơn đã tạo thành công** khi không xác định được transaction đã commit hay chưa; cần trạng thái có thể truy vấn hoặc cơ chế idempotent retry.

## 24. Cloud và chuỗi cung ứng phần mềm: trách nhiệm không biến mất khi thuê dịch vụ

Khi dùng dịch vụ cloud, đội sản phẩm có thể không tự quản lý phần cứng, nhưng vẫn cần bảo vệ **dữ liệu, danh tính, quyền, cấu hình và ứng dụng** thuộc phạm vi trách nhiệm của mình.

### 24.1. Shared responsibility

~~~text
Nhà cung cấp cloud:
  hạ tầng vật lý, phần công nghệ nền theo mô hình dịch vụ

Khách hàng / đội sản phẩm:
  dữ liệu, chính sách truy cập, cấu hình dịch vụ,
  workload, secrets, phân quyền ứng dụng và vận hành
~~~

Ranh giới trách nhiệm thay đổi giữa **IaaS, PaaS, SaaS** và từng dịch vụ. Không có một bảng trách nhiệm chung đúng cho mọi nhà cung cấp và hợp đồng.

### 24.2. Bucket lưu trữ

Một bucket dùng chứa backup riêng có thể được cấp quyền chia sẻ rộng do cấu hình lỗi. Dữ liệu được mã hóa at rest không tự ngăn người **được API cấp quyền đọc** lấy nội dung đã giải mã. Cần kiểm tra **public access policy, IAM, audit, mã hóa, lifecycle và dữ liệu thực được lưu**.

### 24.3. IAM là tài sản trọng yếu

Credential của một service account có thể có quyền xóa snapshot, sửa network rule hoặc đọc secret. Khi xếp hạng tài sản, đừng chỉ đánh giá file chứa credential theo dung lượng; hãy xem **quyền mà nó trao**.

### 24.4. Dependency và supply chain

Ứng dụng dựa trên thư viện, package registry, builder, CI/CD, container image và hệ thống cập nhật. Rủi ro có thể xuất phát từ dependency lỗi/không được cập nhật hoặc artifact bị thay trên đường build.

Các kiểm soát có thể gồm **kiểm kê dependency/SBOM, pin version có chủ đích, kiểm tra nguồn, xác minh artifact, phân quyền pipeline và triển khai theo giai đoạn**. Không mặc định “package phổ biến thì an toàn” hoặc “cài update không cần thử nghiệm”.

### 24.5. Kịch bản nhà cung cấp bị gián đoạn

Một SaaS phục vụ xác thực có thể gặp outage, khiến ứng dụng khác không cho user đăng nhập. Cần hiểu **mức độ phụ thuộc**, giới hạn cache token/session và chính sách degraded mode. Việc tắt xác thực vô điều kiện để giữ website hoạt động có thể vi phạm bí mật/toàn vẹn; không nên làm vậy nếu không có **phương án và ranh giới được phê duyệt**.

## 25. Quyền riêng tư và an toàn thông tin: liên quan nhưng không đồng nhất

**Privacy** quan tâm tới việc dữ liệu về con người được **thu thập, sử dụng, chia sẻ, lưu giữ và xử lý** có phù hợp quyền, mục đích, kỳ vọng và nghĩa vụ áp dụng hay không. **Information security** tập trung bảo vệ thông tin/hệ thống trước mất bí mật, toàn vẹn và khả dụng.

### 25.1. Một hệ có thể an toàn kỹ thuật nhưng dùng dữ liệu sai mục đích

Giả sử hồ sơ khách được mã hóa, chỉ một nhóm nhỏ được đọc và không có lộ dữ liệu. Nếu hệ thống **thu thập thông tin không cần thiết hoặc sử dụng vượt mục đích được phép**, vẫn có vấn đề privacy. CIA là **nền quan trọng**, không phải toàn bộ chuẩn mực xử lý dữ liệu cá nhân.

### 25.2. Data minimization

Một tính năng hiển thị trạng thái giao hàng có thể chỉ cần mã đơn và khu vực, không cần tải toàn bộ địa chỉ/điện thoại ở mỗi request. Giảm thông tin được thu thập và đưa qua các tầng giúp giảm **tác động của rò rỉ**, cũng như giảm chi phí duy trì.

### 25.3. Truy cập có quyền không đồng nghĩa sử dụng đúng mục đích

Một nhân viên hỗ trợ có thể được cấp quyền xem đơn hàng để giải quyết khiếu nại, nhưng không vì thế được dùng địa chỉ cho mục đích cá nhân. Thiết kế cần kết hợp **role, purpose, training, audit và cơ chế phản hồi khi lạm dụng**.

### 25.4. Retention có rủi ro riêng

Lưu hồ sơ vĩnh viễn tạo thêm lượng dữ liệu có thể bị lộ sau này. Nhưng xóa quá sớm có thể cản trở giao dịch, nghĩa vụ lưu trữ hoặc quyền của người dùng. **Retention policy** cần được phê duyệt theo ngữ cảnh pháp lý/nghiệp vụ hiện hành, không ấn định một số ngày chung cho mọi loại dữ liệu.

### 25.5. Khử định danh không phải chỉ xóa một cột

Xóa `name` khỏi dataset nhưng còn `email_hash`, địa chỉ chi tiết, timestamp và lịch sử giao dịch có thể vẫn cho phép liên kết hoặc tái định danh. Cần đánh giá **khả năng kết hợp với nguồn ngoài**, mức nhóm nhỏ và kỹ thuật khử định danh phù hợp.

### 25.6. Thiết kế privacy by default

Các mặc định hữu ích có thể là:

- Chỉ thu thập trường cần thiết.
- Không ghi token/PII vào log thông thường.
- Không cho public/shared cache lưu hồ sơ cá nhân.
- Giới hạn quyền export và thời gian tồn tại của bản export.
- Quy định thời hạn giữ và quy trình xóa.
- Thông báo và xử lý sự cố theo quy trình phù hợp.

Không thể bảo đảm mọi nghĩa vụ pháp lý chỉ từ một checklist kỹ thuật; phải kiểm tra quy định đúng địa bàn và loại dữ liệu.

## 26. Xử lý rủi ro: giảm, tránh, chuyển giao hay chấp nhận

Sau khi xác định một rủi ro, có nhiều chiến lược xử lý:

| Chiến lược | Ý nghĩa | Ví dụ |
|---|---|---|
| **Mitigate / giảm** | Áp dụng kiểm soát để giảm likelihood/impact | Phân quyền, backup, giới hạn tải |
| **Avoid / tránh** | Không thực hiện hoạt động tạo rủi ro | Không thu thập dữ liệu không cần |
| **Transfer / chia sẻ** | Chuyển một phần tác động/trách nhiệm theo hợp đồng | Bảo hiểm, dịch vụ có cam kết hỗ trợ |
| **Accept / chấp nhận** | Chủ rủi ro chấp nhận phần còn lại có thông tin | Chấp nhận gián đoạn ngắn của chức năng phụ |

**Chuyển giao rủi ro không có nghĩa mọi trách nhiệm biến mất.** Dùng nhà cung cấp thanh toán hoặc cloud vẫn đòi hỏi cấu hình, quản lý quyền và bảo vệ dữ liệu thuộc phạm vi của mình.

### 26.1. Ưu tiên dựa trên tài sản và tác động

Giữa hai việc:

- Sửa một trường CSS hiển thị không đúng trên trang giới thiệu.
- Sửa lỗi cho phép user xem tài liệu private của user khác.

Hai việc đều có thể quan trọng, nhưng lỗi thứ hai tác động trực tiếp **bí mật và quyền của người dùng**, thường cần mức ưu tiên ứng cứu cao hơn. Không chọn ưu tiên chỉ theo số dòng code hoặc độ dễ sửa.

### 26.2. Hiệu quả kiểm soát cần có bằng chứng

Một chính sách “tất cả dữ liệu nhạy cảm chỉ người cần biết được xem” phải được chuyển thành:

- Các role/quyền cụ thể.
- Test chứng minh user không được quyền không truy cập được.
- Audit và cảnh báo có ý nghĩa.
- Rà soát định kỳ khi nhân sự hoặc mục đích đổi.

**Ý định bảo mật** không đồng nhất **kiểm soát đang hoạt động**.

### 26.3. Không chấp nhận rủi ro thay người có thẩm quyền

Nhóm phát triển có thể đề xuất giữ một chức năng ở degraded mode. Nhưng việc chấp nhận mất dữ liệu, exposure riêng tư hoặc gián đoạn dịch vụ quan trọng cần **risk owner/đại diện nghiệp vụ** có quyền quyết định và được ghi nhận theo quy trình.

### 26.4. Rủi ro thay đổi theo thời gian

Một endpoint ban đầu chỉ phục vụ nội bộ có thể được mở cho đối tác; một file public có thể bắt đầu chứa dữ liệu cá nhân; một dependency cũ có thể xuất hiện lỗ hổng mới. Phải **đánh giá lại khi kiến trúc, quyền, dữ liệu hoặc môi trường thay đổi**.

## 27. Phát hiện và ứng phó sự cố

Không kiểm soát nào ngăn mọi lỗi; an toàn còn phụ thuộc **khả năng phát hiện, khoanh vùng, sửa và học từ sự cố**.

### 27.1. Vòng đời phản ứng

~~~text
Chuẩn bị (inventory, logs, runbook, người trực)
       |
       v
Phát hiện và phân loại
       |
       v
Khoanh vùng / hạn chế ảnh hưởng
       |
       v
Loại bỏ nguyên nhân và khôi phục
       |
       v
Xác minh tính đúng và khả dụng
       |
       v
Đánh giá sau sự cố, cải thiện kiểm soát
~~~

Đây là mô hình khái quát; trong sự cố thật, các bước có thể lặp/diễn ra chồng lấn và phải theo kế hoạch ứng cứu của tổ chức.

### 27.2. Phân biệt incident, alert và event

- **Event:** điều hệ thống quan sát được, có thể bình thường.
- **Alert:** tín hiệu vượt điều kiện cần kiểm tra.
- **Incident:** sự kiện/chuỗi sự kiện được xác định là gây hoặc có khả năng gây ảnh hưởng theo tiêu chí vận hành.

Một lần đăng nhập sai chưa chắc là incident; nhưng một chuỗi bất thường cùng với thay đổi quyền trái phép có thể cần điều tra.

### 27.3. Log là tài sản

Log hỗ trợ trách nhiệm giải trình, nhưng có thể chứa tên user, IP, access token hoặc thông tin nghiệp vụ. Cần **quyền đọc/ghi, bảo vệ integrity, retention, giới hạn dữ liệu và cơ chế truy vết**. Không copy toàn bộ log production vào chat hoặc máy cá nhân chỉ để điều tra thuận tiện.

### 27.4. Thu hồi quyền và containment

Khi nghi credential đã lộ, có thể cần thu hồi/đổi khóa, giới hạn quyền, kiểm tra audit và xác minh mọi workload đang dùng credential đó. **Đổi key** có thể làm gián đoạn service nếu các phiên bản cũ chưa được chuyển; phải phối hợp **bí mật và khả dụng**.

### 27.5. Phục hồi không chỉ khởi động lại máy

Sau một sự cố sửa dữ liệu, cho API chạy lại không chứng minh **dữ liệu chính xác**. Cần xác minh bất biến nghiệp vụ, đối chiếu event/transaction, kiểm thử quyền và đánh giá trạng thái người dùng.

### 27.6. Bài học sau sự cố

Postmortem có thể tập trung vào:

- Điều kiện hệ thống cho phép lỗi xảy ra.
- Vì sao alert chưa phát hiện sớm.
- Những dependency làm ảnh hưởng lan rộng.
- Thời gian khôi phục thực tế so với mục tiêu.
- Những kiểm soát/test/runbook cần bổ sung.

Mục tiêu là **cải thiện thiết kế và năng lực phục hồi**, không chỉ tìm một người để quy trách nhiệm.

## 28. Đo lường CIA: từ mục tiêu trừu tượng đến bằng chứng vận hành

CIA là mục tiêu; muốn kiểm soát cần **bằng chứng có định nghĩa rõ**.

### 28.1. Chỉ số bảo vệ bí mật

Những chỉ báo có thể dùng:

- Số tài khoản có quyền truy cập dữ liệu nhạy cảm và tần suất rà soát.
- Tỷ lệ endpoint/đường đọc đã có authorization test.
- Số lần truy cập bị từ chối theo chính sách và cảnh báo bất thường.
- Tình trạng mã hóa/lưu khóa theo kiểm soát đã thiết kế.
- Số bản export/backup không còn owner hoặc đã quá retention.

**Số vụ rò rỉ được phát hiện bằng 0 không chứng minh không có rò rỉ**, vì detection có thể thiếu.

### 28.2. Chỉ số bảo vệ toàn vẹn

- Tỷ lệ đối soát hóa đơn/ledger thành công.
- Số row vi phạm constraint hoặc số mismatch ở projection.
- Số trường hợp idempotency dedup hoạt động khi retry.
- Tỷ lệ artifact triển khai được xác minh theo policy.
- Số sự kiện bất thường được phát hiện trong audit.

### 28.3. Chỉ số khả dụng

- Error rate theo **hành trình quan trọng**.
- P95/P99 latency và deadline violations.
- RPS, queue depth, connection pool saturation.
- Thời gian gián đoạn/MTTR theo định nghĩa.
- Khả năng restore/độ mới của backup khi diễn tập.

### 28.4. Tính toán availability

Nếu trong một khoảng đo 30 ngày, dịch vụ có đúng **43,2 phút downtime được tính theo SLO**, thì trong mô hình thời gian:

\[
Availability = 1 - \frac{43.2}{30\cdot24\cdot60}
= 1 - \frac{43.2}{43200}=0.999=99.9\%.
\]

Con số này là **tình huống toán học giả định**. Một SLO thực tế có thể đo theo **request hợp lệ** thay vì thời gian, có điều kiện loại trừ và phạm vi cụ thể. Không thay thế SLO đã cam kết bằng phép tính tùy ý.

### 28.5. Phân biệt độ đo với mục tiêu

Một hệ có uptime 99,99% nhưng thường **trả dữ liệu user khác** không thể gọi là an toàn. Một hệ không lộ dữ liệu nhưng ghi **sai số dư** cũng không đạt mục tiêu. Các metric phải phản ánh **cả ba thuộc tính** và không được biến thành mục tiêu tối ưu cô lập.

## 29. Case study: một cổng học tập có tài khoản và bài kiểm tra

Một nền tảng học tập cho phép học viên đăng nhập, học bài, làm bài kiểm tra và nhận kết quả. Hệ gồm:

~~~text
Học viên (browser/mobile)
           |
           v
       API gateway
           |
     +-----+------+
     |            |
  Learning API  Grading worker
     |            |
     +-----+------+
           |
      Database
         |
      Backups
~~~

### 29.1. Tài sản

| Tài sản | Bí mật | Toàn vẹn | Khả dụng |
|---|---|---|---|
| Hồ sơ học viên | Cao | Cao | Trung bình/cao |
| Câu trả lời của học viên | Cao trước khi công bố theo policy | **Rất cao** | Cao trong giờ thi |
| Điểm số và kết quả | Có thể nhạy cảm | **Rất cao** | Cao khi xem/cấp chứng nhận |
| Câu hỏi chưa công bố | **Rất cao** | Cao | Trung bình |
| API làm bài | Có dữ liệu riêng | Cao | **Rất cao** trong giờ thi |
| Khóa xác thực | **Rất cao** | Cao | Cao |
| Backup | Cao | Cao | Cao khi cần restore |

Mức định tính mang tính **minh họa**, phụ thuộc loại lớp học, quy chế thi và quyền người học.

### 29.2. Ba tình huống

**Tình huống A — Bí mật:** học viên A nhìn thấy đáp án/điểm của B do API không kiểm tra ownership. Biện pháp gồm xác thực, authorization theo bài làm, test chéo tài khoản và giới hạn trường response.

**Tình huống B — Toàn vẹn:** bài làm được chấm điểm hai lần do worker nhận lại message sau timeout; mỗi lần ghi cộng điểm. Biện pháp gồm **job ID/idempotency**, trạng thái tính toán xác định, transaction có điều kiện và đối soát điểm.

**Tình huống C — Khả dụng:** đúng giờ thi, 50.000 học viên gửi bài gần đồng thời. Queue chấm điểm tăng, DB hết connection pool. Biện pháp gồm capacity planning, bounded queue, tách bước **nhận bài bền vững** với **chấm điểm bất đồng bộ** và phản hồi trạng thái rõ. Không báo đã nhận bài thành công nếu bài chưa được lưu theo cam kết.

### 29.3. Luồng nộp bài có hợp đồng

~~~text
Client gửi Submission(id, answers)
            |
            v
Xác thực / quyền trên kỳ thi
            |
            v
Kiểm tra deadline / schema / idempotency
            |
            v
Commit bài nộp + trạng thái nhận (transaction)
            |
            v
Phản hồi mã nộp bài có thể tra cứu
            |
            v
Worker chấm điểm → ghi điểm có kiểm soát
~~~

Nêu rõ **thời điểm nhận bài được xem là thành công** giúp bảo vệ tính toàn vẹn và khả dụng cảm nhận của người dùng, nhất là khi mạng hoặc worker gặp lỗi.

### 29.4. Giới hạn truy cập của giám khảo

Giám khảo có thể xem bài thuộc kỳ thi mình phụ trách, nhưng không vì thế có quyền đọc mọi hồ sơ hay thay điểm mọi kỳ thi. Nên phân quyền theo **role + scope**, audit thay đổi điểm và có quy trình phê duyệt cho hành động nhạy cảm.

### 29.5. Backup và yêu cầu phục hồi

Nếu hệ bị lỗi sau khi nhiều học viên nộp bài, restore về snapshot trước giờ thi có thể làm mất bài đã nộp. Cần **RPO phù hợp, transaction log/đường phục hồi và đối chiếu submission IDs**, không chỉ nói “có replica”.

## 30. Viết yêu cầu CIA thành điều kiện có thể kiểm thử

Những phát biểu như “hệ thống phải bảo mật tốt” khó kiểm chứng. Nên thay bằng yêu cầu **cụ thể, có phạm vi và phép thử**.

### 30.1. Ví dụ yêu cầu bí mật

> “Một user chỉ được xem bài nộp của chính mình; giám khảo được xem bài thuộc khóa học được phân công; tài khoản khác phải bị từ chối theo chính sách.”

Một bộ test minh họa theo Python với **đối tượng giả**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Submission:
    submission_id: str
    student_id: str
    course_id: str

def can_view_submission(
    actor_id: str,
    submission: Submission,
    assigned_course_ids: frozenset[str],
) -> bool:
    if actor_id == submission.student_id:
        return True
    return submission.course_id in assigned_course_ids

record = Submission("s-77", "student-A", "course-X")
assert can_view_submission("student-A", record, frozenset())
assert not can_view_submission("student-B", record, frozenset())
assert can_view_submission("teacher-C", record, frozenset({"course-X"}))
~~~

**Giới hạn ví dụ:** tham số `assigned_course_ids` phải đến từ **nguồn phân quyền đáng tin** gắn với `actor_id`, không được để caller tự chọn. Trong sản phẩm thực còn cần xác thực, trạng thái khóa học, trường dữ liệu được trả, ủy quyền và audit. Các `assert` chỉ mô tả **kết quả mong đợi**, không phải xác nhận đã chạy.

### 30.2. Ví dụ yêu cầu toàn vẹn

> “Một bài nộp chỉ có một bản ghi chấp nhận cho mỗi `submission_id` theo quy tắc; retry cùng ID không làm tăng số bài đã nhận.”

Kiểm tra ở tầng business logic và DB:

~~~text
Tạo submission ID x → accepted
Gửi lại ID x với cùng nội dung → trả lại kết quả đã lưu
Gửi lại ID x với nội dung khác → phản hồi xung đột theo policy
Số submission duy nhất sau cả ba bước → vẫn là 1
~~~

Trong DB có thể dùng **unique constraint** trên ID và giao thức transaction/idempotency phù hợp. Không chỉ dùng một `if id not in set` trong RAM của từng instance, vì nhiều instance có thể cạnh tranh.

### 30.3. Ví dụ yêu cầu khả dụng

> “Trong giờ thi, một request nộp bài hợp lệ nhận được mã xác nhận bền vững trong giới hạn thời gian đã cam kết, hoặc nhận trạng thái lỗi rõ để có đường phục hồi.”

Phép thử:

- Load test ở số người dùng đồng thời dự kiến.
- Giả lập mất một app instance.
- Kiểm tra số bài nộp có xác nhận khớp số record đã commit.
- Kiểm tra queue đầy, timeout, retry và idempotency.
- Đo p95/p99 và tần suất thất bại theo cửa sổ SLO.

### 30.4. Property-based thinking

Một số bất biến có thể mô tả hình thức:

\[
\forall s,\ r:\quad
\neg Authorized(s,\mathrm{read},r)\Rightarrow \neg Disclose(s,r).
\]

\[
\forall k:\quad
Apply(k)\text{ nhiều lần vẫn chỉ tạo một hiệu ứng nghiệp vụ theo hợp đồng}.
\]

Đây là phát biểu **mục tiêu thiết kế**, không phải bằng chứng tự động rằng mọi cách triển khai đã đạt. Trong test thực tế cần định nghĩa thế nào là **disclose**, kết quả nào được xem là cùng hiệu ứng, và những ngoại lệ hợp lệ.

### 30.5. Kết hợp unit, integration và chaos/recovery tests

| Loại kiểm thử | Câu hỏi |
|---|---|
| Unit | Hàm kiểm tra quyền hoặc tính toán kết quả đúng với đầu vào mẫu không? |
| Integration | API + DB + IAM có thực thi quyền/transaction như hợp đồng không? |
| Concurrency | Nhiều request cùng thay dữ liệu có giữ invariant không? |
| Contract | Client/producer/consumer phiên bản khác nhau có hiểu dữ liệu không? |
| Security review/test | Ranh giới tin cậy và quyền có bị thiếu không? |
| Load/soak | Khi tải tăng lâu, tài nguyên có cạn và latency vượt SLO không? |
| Recovery rehearsal | Khi mất node/restore, dữ liệu và chức năng có trở lại đúng không? |

Thử nghiệm gây gián đoạn chỉ thực hiện ở **môi trường, phạm vi và thời điểm được cho phép**, có kế hoạch khôi phục. Không cần phá production để chứng minh khái niệm.

## 31. Những đánh đổi cần quyết định chứ không thể né tránh

An toàn thông tin có những giới hạn về hiệu năng, chi phí, trải nghiệm và khả năng vận hành.

### 31.1. Bí mật và khả năng phục vụ

Mã hóa dữ liệu có thể làm tăng chi phí quản lý khóa và xử lý. Một khóa không sẵn sàng có thể khiến ứng dụng **không đọc được dữ liệu dù DB còn sống**. Hệ thống cần kế hoạch **khả dụng của dịch vụ khóa, phân quyền và rotation**, thay vì tắt mã hóa khi có lỗi.

### 31.2. Toàn vẹn và độ trễ

Giao dịch có consistency mạnh hoặc xác nhận nhiều bản sao có thể cần thêm thời gian/đường mạng. Giảm latency bằng cách bỏ một bước kiểm tra bắt buộc có thể khiến ứng dụng **commit dữ liệu sai**. Chọn mức nhất quán theo **bất biến nghiệp vụ** và chứng minh bằng test.

### 31.3. Khả dụng và bảo vệ truy cập

Một hệ thống xác thực ngoài gặp lỗi có thể khiến người dùng không đăng nhập được. Một số luồng có thể hỗ trợ **degraded mode có giới hạn** (ví dụ xem nội dung công khai đã cache), nhưng không nên cho phép thay số dư hoặc xem hồ sơ cá nhân **không qua authorization** chỉ để tăng tỷ lệ response 200.

### 31.4. Bảo mật log và năng lực điều tra

Ghi quá ít log khiến khó xác định sự cố; ghi quá nhiều có thể lộ bí mật và tăng chi phí lưu. Cần thiết kế **trường nào có ích cho truy vết**, masking, phân quyền, retention và độ tin cậy của log theo cùng một chính sách.

### 31.5. Backup nhiều và nguy cơ nhân bản dữ liệu

Nhiều backup tăng khả năng phục hồi nhưng cũng tạo nhiều nơi chứa dữ liệu nhạy cảm. Cần **mã hóa, quyền, vòng đời, kiểm thử restore và kiểm kê bản sao**. Không tối ưu khả dụng bằng sao chép vô hạn không kiểm soát.

### 31.6. Sự minh bạch của lỗi

Một API cần cung cấp thông tin đủ để client xử lý lỗi, nhưng **không nên lộ stack trace, secret, query DB hoặc chi tiết nội bộ không cần thiết**. Người vận hành có thể cần thông tin chi tiết trong log được bảo vệ; client nhận mã lỗi và thông báo phù hợp.

### 31.7. Không có con số tối ưu chung

Mức độ mã hóa, retention log, thời gian phục hồi, số lớp xác thực và chính sách rate limit phải phù hợp **giá trị tài sản, quyền người dùng, SLO, luật áp dụng và năng lực hệ thống**. “Mọi thứ đều tối đa” không phải chiến lược khả thi hoặc luôn an toàn hơn.

## 32. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao không đúng | Cách nghĩ chính xác |
|---|---|---|
| “CIA là ba sản phẩm phần mềm.” | Là ba **mục tiêu bảo vệ** | Chọn controls theo tài sản |
| “Dữ liệu công khai không cần bảo mật.” | Vẫn cần toàn vẹn/khả dụng | Đánh giá từng thuộc tính |
| “Không bị lộ thì hệ thống an toàn.” | Có thể sai tiền hoặc mất dịch vụ | Xét đủ CIA |
| “Toàn vẹn là dữ liệu không bao giờ đổi.” | Thay đổi hợp lệ là cần thiết | Bảo vệ thay đổi theo quy tắc |
| “Khả dụng là ping server được.” | Chức năng nghiệp vụ có thể lỗi | Đo user journey |
| “Replica tự là backup.” | Replica có thể sao chép xóa/sai dữ liệu | Backup lịch sử và restore test |
| “Mã hóa nghĩa mọi thứ tự an toàn.” | Endpoint/log/quyền vẫn có thể lộ | Kiểm soát xuyên vòng đời |
| “Hash luôn giữ bí mật dữ liệu.” | Hash không mã hóa; input dễ đoán có thể bị dò | Chọn primitive theo mục tiêu |
| “Checksum chứng minh nguồn dữ liệu.” | Bên sửa có thể tính lại checksum | MAC/chữ ký theo mô hình tin cậy |
| “TLS đến proxy nghĩa TLS đến app.” | Proxy có thể giải mã | Kiểm tra từng hop |
| “Xác thực là đủ để xem dữ liệu.” | Cần authorization trên tài nguyên | Kiểm tra subject–action–resource |
| “Mạng nội bộ luôn tin cậy.” | Sai cấu hình/credential lộ vẫn xảy ra | Trust boundaries và identity |
| “Cấp admin cho service làm hết lỗi.” | Tăng blast radius | Least privilege |
| “Có role hỗ trợ thì xem được mọi khách.” | Phải có scope/mục đích | RBAC + resource authorization |
| “Bản sao test không quan trọng.” | Có thể chứa dữ liệu thật | Inventory và bảo vệ như dữ liệu gốc |
| “File .txt chắc chắn không nhạy cảm.” | Nội dung mới quyết định | Data classification |
| “Không có incident nghĩa không có rủi ro.” | Kiểm soát có thể chưa phát hiện | Risk và detection riêng |
| “Risk score 15 lớn hơn 10 đúng 50%.” | Thang thứ bậc không là tỷ lệ xác suất | Xem score như công cụ ưu tiên |
| “Mọi rủi ro đều do hacker.” | Lỗi người, hạ tầng, thiên tai | Threat model rộng |
| “Có WAF nên backend không cần phân quyền.” | WAF không biết ownership đầy đủ | Authorization tại nơi hiểu nghiệp vụ |
| “Một transaction luôn cứu mọi thao tác mạng.” | DB và broker/payment là ranh giới khác | Idempotency và giao thức end-to-end |
| “Timeout nghĩa DB chưa commit.” | Commit có thể thành công trước khi response mất | Tra cứu kết quả/idempotent retry |
| “Code mới nhất luôn an toàn hơn khi deploy ngay.” | Có thể phá compatibility/availability | Patch management có kiểm thử |
| “Cloud lo hết mọi vấn đề bảo mật.” | Trách nhiệm được chia theo dịch vụ | Quản lý IAM, data, config |
| “Log càng nhiều càng tốt.” | Log có thể chứa token/PII | Giới hạn, mask và retention |
| “Mất 3 giờ là chấp nhận nếu dữ liệu còn.” | SLO phụ thuộc nhu cầu sử dụng | Định nghĩa availability |
| “Backup mỗi 5 phút bảo đảm RPO 5 phút.” | Phải xét restore/log/consistency | Diễn tập phục hồi |
| “MFA bảo vệ mọi endpoint khỏi lộ dữ liệu.” | Authorization bug vẫn tồn tại | Nhiều lớp kiểm soát |
| “Đã cấp quyền thì dùng dữ liệu vào mọi mục đích.” | Quyền riêng tư còn mục đích/retention | Privacy và security cùng cần |
| “Một lớp bảo vệ không bị lỗi là đủ.” | Giả định một điểm không sai là mong manh | Defense in depth |
| “Rủi ro có thể giảm về đúng 0.” | Luôn còn bất định/phụ thuộc | Residual risk và risk owner |
| “Trả 200 nhanh là hệ an toàn.” | Có thể sai người/sai số dư | Đo CIA và correctness |
| “Không cần người phụ trách tài sản nếu có công cụ.” | Công cụ không quyết định tác động nghiệp vụ | Asset owner và trách nhiệm |

## 33. Bài tập vận dụng

Hãy làm bài trước khi xem đáp án. Các con số và hệ thống trong đề là **giả định để học**, không phải dữ liệu được kiểm chứng của một doanh nghiệp. Với câu hỏi kiến trúc, nêu rõ **phạm vi, người được phép và điều kiện** thay vì đưa ra lời hứa an toàn tuyệt đối.

**Bài 1 — CIA.** Viết đầy đủ tên tiếng Anh và ý nghĩa tiếng Việt của ba chữ C, I, A.

**Bài 2 — Lộ đơn hàng.** User A đã đăng nhập nhưng đọc được đơn của B. Thuộc tính CIA nào bị vi phạm trực tiếp? Authentication có chắc đã sai không?

**Bài 3 — Sai giá.** Giá sản phẩm bị một bug chuyển từ 100.000 đồng thành 10.000 đồng mà không được phát hiện, trong khi trang vẫn chạy nhanh. Thuộc tính nào bị vi phạm trước hết?

**Bài 4 — Outage.** Dịch vụ đặt hàng không hoạt động 2 giờ nhưng mọi bản ghi được lưu nguyên và chưa bị lộ. Thuộc tính nào bị ảnh hưởng trực tiếp? Có thể khẳng định hai thuộc tính còn lại đã bị mất không?

**Bài 5 — Toàn vẹn không phải bất biến tuyệt đối.** Vì sao việc đổi trạng thái đơn từ `PENDING` sang `PAID` sau xác nhận thanh toán không mặc định là vi phạm integrity?

**Bài 6 — Khả dụng so với durability.** Database không truy cập được 10 phút nhưng dữ liệu commit vẫn an toàn, và một bộ đệm trả phản hồi thành công rồi mất tất cả sau crash. Phân biệt hai tình huống theo availability và durability.

**Bài 7 — CIA đa chiều.** Một nhân viên xóa nhầm bảng chứa đơn hàng. Nêu ít nhất hai thuộc tính CIA có thể bị ảnh hưởng; vì sao không chắc đây là vi phạm confidentiality?

**Bài 8 — Tài sản ngoài dữ liệu.** Ngoài database, nêu năm tài sản cần bảo vệ trong một ứng dụng web.

**Bài 9 — Owner và custodian.** Ai quyết định mất tối đa bao nhiêu giờ giao dịch được chấp nhận, và ai cấu hình backup? Vì sao cần phối hợp hai vai trò?

**Bài 10 — Dữ liệu công khai.** File hướng dẫn được công bố cho mọi người. Có thể loại bỏ mọi kiểm soát bảo mật với file ấy không? Vì sao?

**Bài 11 — Shadow assets.** Nhân viên xuất dữ liệu khách sang file CSV trên máy cá nhân. Tại sao file đó phải nằm trong phạm vi đánh giá tài sản?

**Bài 12 — Phân loại dữ liệu.** Một file `debug.txt` có access token và một file `catalog.json` chỉ có tên sản phẩm công khai. File nào cần kiểm soát bí mật cao hơn, và dựa vào đâu?

**Bài 13 — Vòng đời.** Nêu sáu giai đoạn/hoạt động trong vòng đời dữ liệu cần xét an toàn thông tin.

**Bài 14 — At rest/in transit/in use.** Một token được mã hóa trên disk và truyền qua TLS nhưng bị in ra log tại application. Việc bảo vệ hai trạng thái đầu đã đủ chưa?

**Bài 15 — Risk vocabulary.** Phân biệt asset, threat, vulnerability, incident và impact bằng một ví dụ API.

**Bài 16 — Lỗi vô ý.** Một transaction thiếu đồng bộ làm hai khách cùng giữ số hàng vượt tồn kho. Có thể là vấn đề bảo mật/toàn vẹn dù không có kẻ tấn công không?

**Bài 17 — Likelihood và impact.** Vì sao một lỗ hổng dễ gặp nhưng tác động thấp không nhất thiết được ưu tiên hơn một rủi ro hiếm hơn nhưng hậu quả cực lớn?

**Bài 18 — Điểm rủi ro.** Theo phép nhân minh họa likelihood 4 và impact 3, score bằng bao nhiêu? Có được diễn giải score 12 là xác suất thiệt hại 12% không?

**Bài 19 — Inherent/residual risk.** Phân biệt hai loại và nêu vì sao dùng MFA không làm residual risk thành 0.

**Bài 20 — Trust boundary.** Một API nhận `user_id` trong JSON request và dùng nó để quyết định đơn hàng thuộc ai, không kiểm tra token phiên. Sai lầm nằm ở đâu?

**Bài 21 — Header IP client.** Vì sao server không nên tin ngay `X-Forwarded-For` do HTTP client gửi khi dùng nó cho rate limiting?

**Bài 22 — DFD.** Với luồng browser → API → DB và API → log, hãy xác định external entity, process, stores và ít nhất hai trust boundaries.

**Bài 23 — STRIDE.** Kể đủ sáu chữ và ghép với mạo danh, sửa dữ liệu, chối bỏ, lộ thông tin, gián đoạn, leo thang quyền.

**Bài 24 — Defense in depth.** Vì sao chỉ có firewall/WAF không đủ chứng minh API đặt hàng an toàn? Nêu ít nhất ba lớp bổ sung.

**Bài 25 — Least privilege.** Service đọc catalog được cấp quyền `DROP TABLE orders`. Có phù hợp không? Đề xuất thay thế.

**Bài 26 — RBAC/ABAC.** Role `teacher` được xem bài thi nhưng chỉ thuộc khóa học mình phụ trách. Vì sao role đơn thuần có thể chưa đủ?

**Bài 27 — MFA.** Bật MFA cho admin có loại bỏ lỗi API trả hồ sơ của user B cho user A không? Tại sao?

**Bài 28 — Mã hóa và hash.** Phân biệt encryption với hash. Có được dùng hash của một mật khẩu dễ đoán mà không có cơ chế password hashing chuyên dụng để bảo vệ nó không?

**Bài 29 — Checksum vs MAC.** Khi attacker sửa được cả dữ liệu và checksum, CRC có chứng minh nguồn dữ liệu đáng tin không? Cần kiểu cơ chế nào nếu mục tiêu chống sửa cố ý?

**Bài 30 — TLS termination.** Browser dùng HTTPS tới edge, edge kết nối HTTP tới app. Có TLS trên hop edge→app không? Để bảo vệ hop này cần thay đổi gì?

**Bài 31 — Khóa mật mã.** Vì sao mã hóa dữ liệu bằng thuật toán tốt nhưng lưu khóa giải mã trong log có thể làm vô hiệu mục tiêu bí mật?

**Bài 32 — Validation.** `quantity=3` là số nguyên dương. Chỉ kiểm tra kiểu và \(quantity>0\) có bảo đảm user được mua, tồn kho đủ và tổng tiền đúng không?

**Bài 33 — Đồng thời.** Kho còn 5; hai khách cùng muốn giữ 4 và 3; cả hai đọc 5 rồi đều chấp nhận. Nêu lỗi và cách bảo vệ bất biến ở điểm commit.

**Bài 34 — Idempotency.** Client gửi `POST /orders`, server commit nhưng response mất. Tại sao retry với ID hoàn toàn mới có thể tạo hai đơn?

**Bài 35 — SQL.** Khi tìm đơn hàng theo `order_id` nhận từ user, nên dùng nối chuỗi vào SQL hay parameterized query? Cách đó có thay authorization cấp đơn không?

**Bài 36 — Availability.** App A và B ở hai máy nhưng cùng dùng DB X. Nếu DB X lỗi, tại sao hai app không bảo đảm chức năng đặt hàng vẫn khả dụng?

**Bài 37 — Backpressure.** Producer gửi 450 yêu cầu/giây, consumer xử lý 300/giây trong 20 giây, queue không giới hạn và ban đầu rỗng. Backlog tăng bao nhiêu theo mô hình đơn giản?

**Bài 38 — RPO/RTO.** Phân biệt hai mục tiêu. Có backup mỗi 10 phút thì có tự chứng minh ứng dụng có thể khôi phục trong 15 phút không?

**Bài 39 — Replication.** Vì sao ba replica đồng bộ không bảo đảm phục hồi được một row đã bị xóa nhầm từ hôm qua?

**Bài 40 — Cloud.** Một DB managed được nhà cung cấp bảo trì phần cứng. Khách hàng có thể bỏ qua IAM, backup policy và kiểm tra permission ứng dụng không?

**Bài 41 — Privacy.** Hệ thống mã hóa mọi hồ sơ nhưng thu thập cả dữ liệu không cần cho tính năng và giữ vĩnh viễn. Có thể còn vấn đề privacy không?

**Bài 42 — Logging.** Một bản ghi lỗi chứa `Authorization` token giúp debug nhanh. Vì sao không nên log token theo cách đó? Nêu cách thay thế để vẫn điều tra được.

**Bài 43 — SLO và toán.** Trong 30 ngày có 43,2 phút downtime theo tiêu chí đo thời gian. Tính availability minh họa; vì sao vẫn cần chỉ rõ cách tính “downtime”?

**Bài 44 — Ứng cứu.** Một credential DB bị nghi rò rỉ. Nêu các bước ở mức phòng vệ để hạn chế ảnh hưởng, khôi phục và kiểm chứng, có cân nhắc tránh gây outage không cần thiết.

**Bài 45 — Tình huống tổng hợp.** Một cổng học tập có bài thi riêng tư, điểm số cần chính xác, và 50.000 học viên nộp gần đồng thời. Hãy lập bảng tài sản/mục tiêu CIA, nêu ba rủi ro và chọn kiểm soát ngăn ngừa–phát hiện–phục hồi. Giải thích cách tránh việc trả “nộp bài thành công” trước khi dữ liệu được lưu theo hợp đồng.

## 34. Lời giải và lập luận

### 34.1. CIA và tài sản (Bài 1–14)

1. **C — Confidentiality (bí mật):** chỉ tiết lộ thông tin cho chủ thể được phép. **I — Integrity (toàn vẹn):** giữ dữ liệu/hành vi không bị sửa trái phép hoặc sai quy tắc. **A — Availability (khả dụng):** người được phép sử dụng được tài sản/chức năng khi cần trong thời gian chấp nhận. Chúng là **mục tiêu**, không phải các tên phần mềm.
2. **Bí mật** bị vi phạm vì B không cho A xem đơn. Authentication của A **có thể hoàn toàn đúng**; lỗi thường nằm ở **authorization trên tài nguyên**. Một user hợp lệ không có quyền đối với mọi order.
3. Chủ yếu là **toàn vẹn**: dữ liệu giá và quy tắc nghiệp vụ không còn đúng. Khả dụng ở tầng trang có thể vẫn cao vì response trả nhanh; confidentiality không nhất thiết bị ảnh hưởng.
4. **Khả dụng** bị ảnh hưởng trực tiếp. Theo giả định, không có bằng chứng bí mật hoặc toàn vẹn bị vi phạm. Phân tích từng thuộc tính, không suy một sự cố chắc chắn phá cả ba.
5. Integrity không cấm thay đổi hợp lệ. Sau khi thanh toán được xác minh và chuyển trạng thái đúng quy tắc, `PENDING→PAID` là **một thay đổi bảo toàn toàn vẹn nghiệp vụ**. Vấn đề là chuyển trạng thái **ngoài giao thức hoặc sai thẩm quyền**.
6. DB ngừng 10 phút nhưng dữ liệu commit còn là **khả dụng giảm, durability có thể vẫn được giữ**. Bộ đệm nhận dữ liệu rồi mất sau crash có thể có **khả dụng tạm thời** nhưng thiếu **durability của kết quả đã cam kết**. Hai mục tiêu không đồng nhất.
7. Xóa nhầm có thể làm mất **toàn vẹn** (bản ghi bị xóa trái quy tắc) và **khả dụng** (không còn dữ liệu để phục vụ). Confidentiality **không tự bị mất** vì xóa không nhất thiết tiết lộ thông tin cho người ngoài.
8. Ví dụ: API/service, tài khoản IAM, private key, CI/CD pipeline, source code, DNS, router, backup, cache, tài liệu nội bộ. Cần chọn ít nhất năm và giải thích giá trị: quyền điều khiển, khả năng phục vụ hoặc chứa dữ liệu có giá trị.
9. **Asset/risk owner nghiệp vụ** cần quyết định thiệt hại tối đa có thể chấp nhận và mục tiêu phục hồi; **custodian kỹ thuật/DB/operations** thiết kế backup và quy trình restore. Phải phối hợp vì khả năng kỹ thuật đạt được có thể khác yêu cầu nghiệp vụ.
10. **Không.** Nội dung public không cần giữ bí mật sau khi công bố, nhưng vẫn cần **toàn vẹn** (không bị tráo thành nội dung giả) và **khả dụng** (người dùng truy cập được). Nếu tài liệu có lịch sử chưa công bố thì còn có yêu cầu bí mật ở thời điểm tương ứng.
11. CSV là **bản sao mới** của dữ liệu khách, có thể chứa PII ngoài database chính. Máy cá nhân, quyền chia sẻ, cloud sync, retention và xóa đều tạo rủi ro; phải kiểm kê và áp chính sách phù hợp, không xem export là vô hại.
12. **`debug.txt` chứa token** cần bảo vệ bí mật cao hơn vì token có thể cấp quyền truy cập. **Nội dung và quyền mà dữ liệu trao** quyết định phân loại, không phải đuôi file hay định dạng.
13. Có thể nêu: **thu thập/tạo**, **kiểm tra và ghi**, **xử lý/sử dụng**, **truyền/chia sẻ**, **lưu/backup**, **xóa/hủy hoặc giữ theo retention**. Từng giai đoạn có bản sao, quyền và trách nhiệm khác nhau.
14. **Chưa đủ.** Token xuất hiện plaintext trong log tại nơi xử lý (**in use/observability**) có thể bị người đọc log sử dụng. Cần redaction/masking phù hợp, log quyền hạn chế, không ghi secret, và có quy trình thu hồi nếu lộ.

### 34.2. Mối đe dọa, rủi ro và quyền (Bài 15–27)

15. Ví dụ: **asset** = đơn hàng riêng; **threat** = truy cập trái phép; **vulnerability** = API bỏ qua kiểm tra owner; **incident** = A đã xem được đơn B; **impact** = lộ thông tin, mất tin cậy. Có lỗ hổng không tự chứng minh đã có incident.
16. **Có.** Hai giao dịch cạnh tranh có thể cùng chấp nhận lượng hàng vượt tồn kho, làm sai dữ liệu nghiệp vụ dù không có attacker. Integrity bao gồm chống lỗi vô ý/đồng thời, không chỉ chống sửa cố ý.
17. Ưu tiên cần xét **khả năng, tác động, tài sản và kiểm soát hiện tại**. Một sự kiện ít xảy ra nhưng ảnh hưởng nghiêm trọng tới dữ liệu nhạy cảm hoặc giao dịch có thể cần ưu tiên rất cao. Không chỉ xếp theo tần suất.
18. Điểm minh họa là \(4\times3=\boxed{12}\). **Không** suy thành 12%: điểm 1–5 là thang định tính có giả định, phép nhân không tạo ra xác suất hay số tiền thiệt hại chính xác.
19. **Inherent risk** là rủi ro trước kiểm soát theo phạm vi đánh giá; **residual risk** là phần còn lại sau kiểm soát. MFA giảm một số nguy cơ mạo danh nhưng vẫn có token bị lộ, authorization bug, recovery yếu, lừa đảo hoặc lỗi khác. Rủi ro còn lại không mặc định bằng 0.
20. Ứng dụng đang tin **`user_id` do caller tự cung cấp** vượt qua trust boundary như thể đã xác thực. Phải lấy danh tính từ ngữ cảnh đáng tin đã xác minh và kiểm tra **quyền theo từng order**, không tin trường body để quyết định ai sở hữu.
21. Client có thể tự tạo `X-Forwarded-For`. Nếu rate limiter dùng nó như IP được xác minh, policy dễ áp dụng sai. Chỉ tin header từ **proxy được nhận diện, có quy tắc ghi/chuẩn hóa chain**; nếu có kết nối trực tiếp cần xử lý riêng.
22. **External entity:** browser. **Process:** API. **Stores:** database và hệ log. **Flows:** request và SQL query/write, log event. **Boundaries:** Internet→API và API→database; có thể thêm API→log/monitoring nếu quyền/miền quản trị khác.
23. **S = Spoofing** (mạo danh), **T = Tampering** (sửa đổi), **R = Repudiation** (chối bỏ), **I = Information Disclosure** (lộ thông tin), **D = Denial of Service** (gián đoạn), **E = Elevation of Privilege** (leo thang quyền). Đây là bộ câu hỏi, không bao phủ mọi lỗi nghiệp vụ.
24. Firewall/WAF không biết mọi quy tắc đơn hàng/ownership. Cần **xác thực và authorization ở API**, **validation/bất biến/transaction** để giữ tiền/tồn kho, **quyền DB tối thiểu**, **audit/metrics** và **backup/recovery**. Không lớp nào được dùng như lời hứa các lớp khác không cần.
25. **Không phù hợp** với least privilege. Service catalog nên có quyền SELECT trên bảng/view cần thiết, hoặc API truy vấn chỉ đọc; không cấp quyền DDL/xóa dữ liệu đơn hàng. Nếu có thao tác quản trị cần một danh tính/quy trình riêng.
26. Role `teacher` chỉ nói người đó là giảng viên, chưa nói **khóa học được phân công**. Cần kiểm tra **resource scope/attributes** hoặc role được gắn đúng khóa học, và quyền xem/sửa tách riêng.
27. **Không.** MFA giúp bảo vệ một số con đường mạo danh admin, không sửa API thiếu kiểm tra owner. User A đã xác thực vẫn không được nhận hồ sơ B; cần authorization và test chéo tài khoản.

### 34.3. Mật mã, dữ liệu và khả dụng (Bài 28–40)

28. **Encryption** dùng khóa và cơ chế giải mã phù hợp để bảo vệ bí mật nội dung; **hash** tạo digest, không có thao tác giải mã và không tự giấu những input dễ đoán. Mật khẩu nên dùng **password hashing/KDF chuyên dụng, salt riêng và tham số chi phí phù hợp**, không chỉ hash nhanh/plaintext.
29. **Không.** CRC/checksum có thể bị tính lại khi dữ liệu thay đổi, nên không chứng minh nguồn dữ liệu đáng tin trước attacker sửa có chủ đích. Dùng **MAC có khóa bí mật hoặc chữ ký số** theo mô hình tin cậy và quản lý khóa phù hợp; nếu còn cần giấu nội dung, dùng mã hóa có xác thực theo giao thức.
30. **Không.** TLS kết thúc tại edge, còn edge→app trong đề là HTTP thuần. Có thể dùng **TLS/mTLS giữa edge và app**, xác thực endpoint và quản lý chứng chỉ/khóa, hoặc một kiến trúc pass-through phù hợp với nhu cầu. Không gọi hai hop này là một TLS connection liên tục.
31. Kẻ đọc log có thể lấy được **khóa giải mã** và dùng nó đọc ciphertext được bảo vệ bằng khóa ấy. Do đó secret manager, quyền tối thiểu, không log key, rotation/revocation và theo dõi truy cập khóa quan trọng không kém lựa chọn thuật toán.
32. **Không.** Số lượng dương mới là validation về miền giá trị. Còn phải kiểm tra user được đặt hàng, giá/discount đúng, tồn kho tại điểm commit và các ràng buộc nghiệp vụ. Chỉ validate frontend hoặc API input không bảo đảm toàn vẹn giao dịch.
33. Cả hai cùng chấp nhận từ snapshot 5 tạo **overselling**: \(4+3=7>5\). Cần conditional update/transaction/lock/single-writer phù hợp để **chỉ commit khi `remaining>=requested` trên trạng thái hiện hành**, cùng nguyên tắc ghi nhiều bảng nguyên tử khi cần.
34. Request đầu có thể đã tạo đơn và commit, nhưng response không tới client. Retry với ID mới khiến server xem là **yêu cầu mới**, có thể tạo hai đơn. Dùng **idempotency key nhất quán, lưu kết quả trong transaction và tra cứu trạng thái** trước khi quyết định gửi lại.
35. Nên dùng **parameterized query** theo driver để đầu vào được xử lý như giá trị, không như mã SQL. Nhưng cách đó **không chứng minh authorization**: sau khi lấy record phải kiểm tra user hiện tại có quyền truy cập đơn đó theo policy, hoặc tích hợp vào truy vấn được thiết kế đúng.
36. **DB X là phụ thuộc chung**. Hai app có thể vẫn chạy, nhưng nếu không đọc/ghi được DB bắt buộc, chức năng đặt hàng không khả dụng. Cần xem failover/replication theo chính sách, khôi phục DB và degraded mode không làm sai trạng thái đơn.
37. Trong mô hình tốc độ đều, backlog tăng \((450-300)\times20=\boxed{3000}\) yêu cầu. Queue hữu hạn hoặc load shedding có thể thay kết quả thực; bài toán này chỉ phản ánh chênh lệch đến và xử lý khi không giới hạn.
38. **RPO** là điểm khôi phục/mức mất dữ liệu chấp nhận; **RTO** là thời gian mục tiêu phục hồi chức năng. Backup 10 phút/lần không tự chứng minh RTO 15 phút vì cần **restore, replay log, khởi động dịch vụ, kiểm tra dữ liệu và quyền**; thậm chí RPO cũng phụ thuộc tính nhất quán và các ghi sau backup.
39. Replication có thể sao chép **DELETE nhầm** sang mọi replica, nên ba bản hiện tại đều thiếu record. Backup/PITR giữ lịch sử và kế hoạch đối soát có thể hỗ trợ phục hồi; replica chỉ giải quyết một số kịch bản chịu lỗi, không thay backup.
40. **Không.** Nhà cung cấp bảo trì phần cứng theo phạm vi dịch vụ không tự quyết định IAM đúng, ai được xem dữ liệu, retention, thiết kế backup hay logic app. Shared responsibility thay đổi theo dịch vụ và hợp đồng; đội sản phẩm vẫn chịu trách nhiệm các phần thuộc mình.

### 34.4. Privacy, quan sát và tình huống tổng hợp (Bài 41–45)

41. **Có.** Mã hóa và phân quyền kỹ thuật có thể bảo vệ dữ liệu khỏi truy cập trái phép, nhưng thu thập vượt mục đích hoặc giữ vô hạn khi không còn căn cứ có thể vi phạm **nguyên tắc privacy/retention**. Cần đánh giá mục đích xử lý, lượng dữ liệu, thời hạn, quyền và chính sách áp dụng.
42. Token trong log có thể cho người đọc log **sử dụng quyền của tài khoản** hoặc gây lộ qua dịch vụ lưu log, export/debug. Thay bằng **request ID, mã lỗi, metadata cần thiết, masking/redaction, quyền đọc log tối thiểu và thời hạn lưu**, không chứa secret raw.
43. 30 ngày có \(30\times24\times60=43\,200\) phút. Availability theo thời gian bằng \(1-43.2/43200=0.999=\boxed{99.9\%}\). Phải quy định **cửa sổ thời gian, chức năng được đo, nguồn quan sát, thế nào là outage và trường hợp loại trừ**; SLO theo request có thể cho kết quả khác.
44. Một hướng xử lý phòng vệ: **xác minh tín hiệu và phạm vi**, **khoanh vùng quyền/đường dùng credential**, **rotate/revoke theo kế hoạch giữ dịch vụ hoạt động**, chuyển các workload sang credential mới, kiểm tra audit/log và quyền truy cập dữ liệu, đánh giá thiệt hại, kiểm chứng ứng dụng/DB hoạt động và sự kiện bất thường đã chấm dứt. Nếu nghi dữ liệu đã bị thay, phải đối soát **toàn vẹn**, không chỉ đổi mật khẩu rồi kết luận xong. Các bước thực tế theo runbook và người có thẩm quyền.
45. Một thiết kế khả thi:

    **Tài sản và CIA:** bài nộp/hồ sơ học viên cần **bí mật** theo owner; điểm số và kết quả chấm cần **toàn vẹn rất cao**; API nhận bài cần **khả dụng cao đúng giờ thi**; khóa xác thực/backup cần bí mật và khả năng phục hồi. Mọi mức “cao” là tương đối, phải xác định theo nghiệp vụ.

    **Ba rủi ro chính:** (a) user xem bài/điểm không thuộc quyền vì thiếu authorization; (b) nộp/chấm trùng hoặc thay điểm sai khi retry và concurrent writes; (c) quá tải hoặc outage khiến bài không được nhận trong thời gian quy định.

    **Ngăn ngừa:** authentication và authorization theo tài nguyên/khóa học; dữ liệu response tối thiểu; transaction lưu bài và unique/idempotency key; bounded queue, capacity planning, rate limit phù hợp; backup và kiểm soát quyền.

    **Phát hiện:** audit theo request/submission ID, authorization failure rate, duplicate/dedup metrics, đối soát bài–điểm; p95/p99 latency, queue depth, connection pool saturation và error rate của endpoint nhận bài.

    **Khôi phục:** có runbook, restore rehearsal/RPO/RTO, replay job chấm điểm idempotent, đối soát mã bài nộp và phương án xử lý timeout/mất kết nối mà không đánh mất tính đúng.

    **Điểm xác nhận:** API chỉ trả thông báo **“đã nhận bài”** sau khi bài nộp (và metadata cần thiết để xử lý tiếp) **được commit bền vững theo hợp đồng**. Chấm điểm có thể diễn ra sau đó và có trạng thái `PENDING_GRADE`. Nếu response mất sau commit, client tra cứu bằng **submission ID** thay vì tạo một bài mới độc lập.

## 35. Checklist tự đánh giá và tổng kết

- [ ] Tôi nhớ đầy đủ tên/ý nghĩa **Confidentiality, Integrity, Availability**.
- [ ] Tôi phân biệt **mục tiêu bảo vệ** với **công cụ triển khai**.
- [ ] Tôi đưa được một ví dụ **mất bí mật mà toàn vẹn và khả dụng vẫn có thể còn**.
- [ ] Tôi hiểu toàn vẹn cho phép **thay đổi hợp lệ**, không phải “không bao giờ đổi”.
- [ ] Tôi phân biệt **availability** với **durability**.
- [ ] Tôi biết trang public vẫn cần bảo vệ toàn vẹn và khả dụng.
- [ ] Tôi nhận diện **dữ liệu, tài khoản, credential, hạ tầng, source code, pipeline và backup** là các tài sản.
- [ ] Tôi phân biệt **asset owner** với **technical custodian**.
- [ ] Tôi lập được asset inventory có owner, location, data, CIA, dependencies và controls.
- [ ] Tôi biết bản export, log, cache và dataset test có thể chứa bản sao cần bảo vệ.
- [ ] Tôi biết phân loại dữ liệu theo **nội dung và tác động**, không theo đuôi file.
- [ ] Tôi giải thích được vòng đời **thu thập–xử lý–truyền–lưu–sao lưu–hủy**.
- [ ] Tôi phân biệt dữ liệu **at rest, in transit, in use**.
- [ ] Tôi hiểu mã hóa disk/TLS không tự bảo vệ dữ liệu sau khi app giải mã.
- [ ] Tôi phân biệt **asset, threat, vulnerability, incident và impact**.
- [ ] Tôi biết rủi ro có thể đến từ **lỗi vô ý, thiên tai và lỗi hạ tầng**, không chỉ attacker.
- [ ] Tôi biết risk score định tính không tự là **xác suất thống kê**.
- [ ] Tôi phân biệt **inherent** và **residual risk**, và cần risk owner.
- [ ] Tôi vẽ được DFD đơn giản và chỉ ra **trust boundaries**.
- [ ] Tôi không tin dữ liệu do client cung cấp chỉ vì nó nằm trong HTTP header hoặc JSON.
- [ ] Tôi biết sơ đồ STRIDE là **bộ câu hỏi**, không phải danh sách mọi lỗi.
- [ ] Tôi phân biệt kiểm soát **preventive, detective, corrective và recovery**.
- [ ] Tôi hiểu **defense in depth** và **least privilege**.
- [ ] Tôi phân biệt **authentication** với **authorization** trên tài nguyên.
- [ ] Tôi biết RBAC có thể cần resource scope/attributes để ra quyết định.
- [ ] Tôi hiểu MFA không tự giải quyết lỗi quyền ở API.
- [ ] Tôi phân biệt **encryption, hash, checksum, MAC, signature và AEAD** về mục đích.
- [ ] Tôi biết không dùng hash nhanh không salt như cách bảo vệ mật khẩu phù hợp.
- [ ] Tôi biết quản lý **khóa và secret** quan trọng không kém thuật toán.
- [ ] Tôi xác định được endpoint và trust boundary của từng hop TLS.
- [ ] Tôi biết transaction/conditional update giúp giữ bất biến khi có ghi đồng thời.
- [ ] Tôi nhận ra **timeout không đồng nghĩa chưa commit**; cần idempotency.
- [ ] Tôi biết parameterized SQL **không tự thay authorization**.
- [ ] Tôi hiểu vai trò của quyền OS, process isolation, quotas và cập nhật có kiểm thử.
- [ ] Tôi biết DB replica không thay backup và dữ liệu sai có thể được replicate.
- [ ] Tôi có thể tính backlog từ \(\lambda-\mu\) trong mô hình đơn giản.
- [ ] Tôi giải thích được **RPO, RTO**, và vì sao phải diễn tập khôi phục.
- [ ] Tôi biết app dự phòng vẫn có thể cùng hỏng do **dependency chung**.
- [ ] Tôi hiểu **shared responsibility** khi dùng cloud.
- [ ] Tôi phân biệt **privacy** với CIA và hiểu data minimization/retention.
- [ ] Tôi biết lựa chọn **giảm, tránh, chuyển giao hoặc chấp nhận rủi ro**.
- [ ] Tôi phân biệt event, alert và incident; hiểu quy trình ứng phó.
- [ ] Tôi biết log giúp điều tra nhưng là một tài sản chứa dữ liệu nhạy cảm.
- [ ] Tôi biết đo CIA bằng **test, metric, audit, đối soát và restore rehearsal**.
- [ ] Tôi tính được availability theo **phạm vi đo đã định nghĩa**.
- [ ] Tôi có thể lập threat model cơ bản cho một hệ thống web/API.
- [ ] Tôi có thể chuyển một yêu cầu CIA thành **điều kiện kiểm thử rõ ràng**.
- [ ] Tôi có thể lập kế hoạch bảo vệ cổng học tập với bài nộp, điểm số và tải cao mà **không đánh đổi tính đúng lấy response 200 nhanh**.

**Điểm cốt lõi:** an toàn thông tin bắt đầu từ việc biết **tài sản nào có giá trị, ai được phép làm gì và điều gì có thể gây thiệt hại**. Bộ ba **bí mật–toàn vẹn–khả dụng** cung cấp ba góc nhìn bổ sung để thiết kế yêu cầu bảo vệ: thông tin chỉ tới đúng người, thay đổi dữ liệu phải giữ đúng quy tắc và dịch vụ phải dùng được khi cần. Những mục tiêu ấy được hiện thực hóa qua **phân loại dữ liệu, ranh giới tin cậy, phân quyền, mã hóa, transaction, giới hạn tải, backup, audit, ứng phó và kiểm thử**. Không có một sản phẩm hoặc phép kiểm tra đơn lẻ chứng minh “hệ thống an toàn”; phải đánh giá **đầy đủ vòng đời tài sản, hiệu lực kiểm soát và phần rủi ro còn lại** bằng những điều kiện và bằng chứng cụ thể.
