# Response từ third-party, webhook và message queue

Ứng dụng thường nhận dữ liệu từ API của nhà cung cấp, webhook hoặc message queue do một hệ thống khác ghi vào. Những nguồn này có thể đã được xác thực ở tầng kết nối, nhưng nội dung vẫn phải được xem là dữ liệu không tin cậy. Tài khoản nhà cung cấp có thể bị xâm nhập, webhook có thể bị gửi lại, message có thể được tạo bởi một producer lỗi, và payload hợp lệ về cú pháp vẫn có thể chứa giá trị nguy hiểm.

Mục tiêu là xây dựng một ranh giới xử lý rõ ràng: xác minh nguồn và tính toàn vẹn khi cần, giới hạn dữ liệu trước khi phân tích, kiểm tra cấu trúc và ý nghĩa, chuẩn hóa đúng một lần, rồi chỉ đưa dữ liệu vào từng nơi sử dụng bằng cơ chế an toàn phù hợp với ngữ cảnh. Cách làm này giúp giảm nguy cơ injection, XSS, xử lý tệp độc hại và rò rỉ thông tin qua log hoặc API.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích vì sao TLS, API key hoặc chữ ký webhook không làm payload trở thành dữ liệu đáng tin cậy.
- Thiết kế luồng tiếp nhận riêng cho response từ third-party, webhook và message queue.
- Phân biệt kiểm tra đầu vào (validation), chuẩn hóa (canonicalization), làm sạch nội dung (sanitization) và mã hóa đầu ra (output encoding).
- Chọn cách đưa dữ liệu vào HTML, JavaScript, URL, JSON, truy vấn cơ sở dữ liệu, shell và log mà không tạo lỗ hổng injection.
- Xử lý an toàn message trùng lặp, message lỗi, tệp đính kèm và lỗi từ hệ thống ngoài.

## 1. Xác định ranh giới tin cậy

Dữ liệu đi vào ứng dụng qua nhiều đường khác nhau:

- **Response từ third-party:** ứng dụng chủ động gọi API bên ngoài rồi nhận status, header và body. TLS xác minh kết nối tới máy chủ theo chứng thư và bảo vệ dữ liệu trên đường truyền; nó không chứng minh mọi trường trong body đều đúng hoặc an toàn.
- **Webhook:** hệ thống bên ngoài chủ động gửi HTTP request tới ứng dụng. Chữ ký hợp lệ chứng minh payload được tạo bởi bên nắm giữ khóa tương ứng theo giao thức đã thỏa thuận; payload vẫn có thể sai nghiệp vụ, quá lớn, cũ hoặc chứa nội dung nguy hiểm.
- **Message queue:** ứng dụng đọc message do producer khác ghi vào broker. Broker có thể bảo vệ quyền publish/consume, nhưng message vẫn cần được kiểm tra như một đầu vào mới. Producer có thể lỗi, bị xâm nhập hoặc phát message theo phiên bản schema cũ.

Các header, metadata, tên topic, routing key, message key, tên tệp, URL và trường định danh cũng là đầu vào. Không chỉ body mới cần kiểm tra.

Một luồng xử lý an toàn thường có dạng:

~~~mermaid
flowchart TD
    A["API third-party / Webhook / Queue"] --> B["Giới hạn kích thước và thời gian"]
    B --> C["Xác minh nguồn, chữ ký hoặc quyền truy cập"]
    C --> D["Phân tích cú pháp có giới hạn"]
    D --> E["Canonicalization theo từng trường"]
    E --> F["Schema validation"]
    F --> G["Kiểm tra nghiệp vụ và quyền"]
    G --> H["Mô hình dữ liệu nội bộ"]
    H --> I["Lưu trữ hoặc xử lý"]
    I --> J["Mã hóa đầu ra theo ngữ cảnh"]
~~~

Thứ tự chi tiết có thể thay đổi theo giao thức. Riêng webhook có chữ ký trên raw body phải được xác minh trên đúng byte nhận được trước khi parse hoặc biến đổi body. Sau khi xác minh, ứng dụng vẫn phải parse, canonicalize, validate và kiểm tra quyền.

Không dùng một cờ kiểu **trusted = true** để bỏ qua các bước còn lại. Độ tin cậy là thuộc tính của một phép kiểm tra cụ thể: TLS bảo vệ kênh truyền, chữ ký xác minh tính toàn vẹn theo khóa, schema kiểm tra cấu trúc, còn kiểm tra nghiệp vụ xác nhận dữ liệu có ý nghĩa trong miền ứng dụng.

## 2. Nhận response từ API third-party

### 2.1 Bảo vệ request và kết nối ra ngoài

Khi gọi API bên ngoài:

- Dùng HTTPS và xác minh chứng thư TLS theo cấu hình mặc định an toàn của thư viện.
- Chỉ gọi hostname hoặc endpoint nằm trong cấu hình được quản trị. Không lấy URL tùy ý từ payload rồi dùng làm đích gọi HTTP.
- Đặt timeout kết nối, timeout đọc và giới hạn kích thước response. Cân nhắc giới hạn cả kích thước sau giải nén để tránh payload nén nhỏ nhưng bung ra rất lớn.
- Xác định rõ có cho phép redirect hay không. Nếu cho phép, kiểm tra lại scheme, hostname và địa chỉ đích ở từng bước redirect; không chuyển credential sang host ngoài allowlist.
- Chỉ gửi token và credential tới đúng host, đúng audience và đúng scope. Không ghi chúng vào URL query string nếu có thể tránh.
- Giới hạn số request, concurrency và retry. Retry có backoff và jitter; không retry vô hạn hoặc retry thao tác không idempotent một cách mù quáng.

Nếu API trả về URL của ảnh, tài liệu hoặc callback để ứng dụng tải tiếp, URL đó tạo ra một request outbound mới và có thể dẫn tới SSRF. Hãy parse URL bằng thư viện chuẩn, chỉ chấp nhận scheme cần thiết, kiểm tra hostname theo allowlist, chặn địa chỉ loopback, private, link-local và metadata service theo chính sách mạng, đồng thời kiểm tra lại sau DNS resolution và redirect. Tốt nhất là ánh xạ mã tài nguyên của nhà cung cấp sang endpoint cố định thay vì tải một URL tùy ý do họ gửi.

### 2.2 Kiểm tra response trước khi sử dụng

Không giả định status 200 đồng nghĩa body hợp lệ. Ứng dụng cần:

1. Xử lý status code theo hợp đồng API; phân biệt lỗi xác thực, giới hạn tốc độ, lỗi tạm thời và lỗi nghiệp vụ.
2. Kiểm tra Content-Type theo định dạng mong đợi. Không parse HTML hoặc XML như JSON chỉ vì body trông có vẻ giống JSON.
3. Giới hạn số byte, độ sâu lồng nhau, số phần tử và thời gian parse nếu thư viện hỗ trợ.
4. Parse bằng parser chuẩn. Parser chỉ xác nhận cú pháp, không thay thế schema validation.
5. Kiểm tra schema ở runtime: kiểu dữ liệu, trường bắt buộc, độ dài, enum, miền giá trị và phiên bản schema.
6. Kiểm tra điều kiện nghiệp vụ: trạng thái có được phép chuyển không, số tiền có hợp lệ không, tài nguyên có thuộc tenant hiện tại không.
7. Chỉ ánh xạ các trường được phép vào mô hình nội bộ. Tránh đưa nguyên object từ nhà cung cấp vào model nghiệp vụ hoặc trả thẳng cho client.

Ví dụ, response có dạng JSON hợp lệ nhưng amount là số âm, currency là mã không hỗ trợ, hoặc customerId thuộc tenant khác vẫn phải bị từ chối. Kiểu dữ liệu đúng không có nghĩa là dữ liệu được phép.

Khi API có phiên bản, hãy ràng buộc parser với phiên bản đã hỗ trợ. Nếu nhận phiên bản không biết, xử lý theo chính sách tương thích đã định nghĩa và ghi nhận sự kiện; không âm thầm diễn giải một schema mới như schema cũ. Với trường mở rộng, chỉ chấp nhận trường chưa biết nếu hợp đồng cho phép và chúng không ảnh hưởng tới quyết định bảo mật.

## 3. Tiếp nhận webhook an toàn

Webhook là HTTP endpoint công khai hoặc có thể truy cập từ hệ thống ngoài. Hãy xem nó như một API có xác thực riêng, kiểm soát tải và xử lý phát lại.

### 3.1 Xác minh chữ ký trên raw body

Nếu nhà cung cấp hỗ trợ HMAC hoặc chữ ký số:

- Lấy đúng raw body theo byte mà máy chủ nhận được. Không parse JSON, đổi newline, đổi encoding hoặc serialize lại trước khi xác minh.
- Xác minh theo chính xác thuật toán, thứ tự trường, delimiter và định dạng chữ ký mà nhà cung cấp quy định.
- Nếu chữ ký bao gồm timestamp, kiểm tra timestamp trong cửa sổ thời gian cho phép. Timestamp phải nằm trong dữ liệu được ký; chỉ kiểm tra một header timestamp chưa được ký là không đủ.
- So sánh MAC bằng hàm constant-time của thư viện mật mã. Kiểm tra định dạng và độ dài trước khi gọi hàm so sánh.
- Hỗ trợ xoay khóa có kiểm soát: có thể chấp nhận khóa hiện tại và khóa kế tiếp trong một khoảng chuyển tiếp ngắn, sau đó thu hồi khóa cũ.
- Giới hạn kích thước body và rate limit endpoint trước khi thực hiện công việc tốn tài nguyên.

Ví dụ minh họa dưới đây giả định giao thức của nhà cung cấp ký chuỗi gồm timestamp, dấu chấm và raw body bằng HMAC-SHA256, rồi gửi chữ ký dạng hex. Đây không phải định dạng chung cho mọi nhà cung cấp; phải thay phần tạo dữ liệu ký và cách đọc header theo tài liệu của dịch vụ thực tế.

~~~ts
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyWebhook(
  rawBody: Buffer,
  timestampHeader: string,
  signatureHeader: string,
  secret: Buffer
): boolean {
  const timestamp = Number(timestampHeader);
  if (!Number.isSafeInteger(timestamp)) return false;

  const now = Math.floor(Date.now() / 1000);
  if (Math.abs(now - timestamp) > 300) return false;

  const signatureHex = signatureHeader.replace(/^sha256=/i, "");
  if (!/^[0-9a-f]{64}$/i.test(signatureHex)) return false;

  const received = Buffer.from(signatureHex, "hex");
  const expected = createHmac("sha256", secret)
    .update(String(timestamp))
    .update(".")
    .update(rawBody)
    .digest();

  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}
~~~

Nếu framework chỉ cung cấp body đã parse, cấu hình middleware để giữ raw body cho route webhook hoặc dùng cơ chế xác minh chính thức của SDK. Không tự ghép lại JSON rồi hy vọng kết quả giống byte ban đầu.

Chữ ký hợp lệ không thay thế các kiểm tra khác. Sau khi xác minh, vẫn phải kiểm tra schema, event type, tenant, trạng thái tài nguyên và quyền thực hiện hành động. Không cho phép payload tự chọn tài khoản hoặc tenant đích nếu danh tính đó không được ràng buộc với cấu hình tích hợp đã xác thực.

### 3.2 Chống phát lại và xử lý gửi trùng

Nhà cung cấp thường gửi lại webhook khi không nhận được phản hồi hoặc gặp timeout. Một webhook hợp lệ vì thế có thể xuất hiện nhiều lần.

- Dùng event ID ổn định do nhà cung cấp cấp, hoặc khóa idempotency được tạo theo hợp đồng.
- Lưu event ID với ràng buộc unique trong cơ sở dữ liệu. Việc ghi nhận event và tạo công việc cần nằm trong cùng transaction hoặc một cơ chế inbox/outbox tương đương.
- Nếu event đã được xử lý, trả phản hồi phù hợp với hợp đồng và không lặp lại side effect.
- Không chỉ dựa vào timestamp để chống replay. Timestamp giới hạn tuổi của request; kho event ID mới giúp nhận ra cùng một event được gửi lại trong cửa sổ đó.
- Không dùng một ID do client tự chọn làm khóa idempotency nếu nó không được xác thực và ràng buộc với nguồn gửi.

Phản hồi HTTP thành công nên được gửi sau khi event đã được lưu bền vững vào hàng đợi hoặc inbox nội bộ. Nếu xử lý nghiệp vụ lâu, xác minh và lưu event trước, sau đó xử lý bất đồng bộ. Nếu trả 2xx trước khi lưu bền vững, ứng dụng có thể mất event khi tiến trình dừng.

## 4. Tiếp nhận message từ message queue

Message queue giúp tách producer và consumer, nhưng không loại bỏ ranh giới tin cậy.

### 4.1 Bảo vệ broker và message

- Bật TLS và xác thực producer/consumer theo cơ chế của broker.
- Phân quyền publish/consume theo topic, queue, subscription và consumer group; tránh credential dùng chung có quyền rộng.
- Không coi tên topic hoặc routing key là bằng chứng về nguồn gốc. Xác minh danh tính producer ở tầng broker và, khi cần, trong envelope đã ký.
- Kiểm tra header, key, content type, schema version và body. Metadata có thể bị producer gửi sai hoặc bị dùng để gây lỗi parser.
- Giới hạn kích thước message, số phần tử, độ sâu JSON và số lần retry.
- Không đưa secret, token hoặc dữ liệu nhạy cảm vào header hay message nếu consumer không cần.

### 4.2 Thiết kế consumer có thể chịu lỗi

Nhiều broker cung cấp giao nhận at-least-once: một message có thể được giao lại. Consumer phải idempotent và chịu được message đến trễ hoặc sai thứ tự.

Một consumer an toàn thường thực hiện theo thứ tự:

1. Nhận message và kiểm tra giới hạn kích thước.
2. Xác minh producer hoặc chữ ký nếu hợp đồng yêu cầu.
3. Parse và validate envelope cùng payload theo schema version.
4. Kiểm tra event ID, tenant, thời gian phát hành và điều kiện nghiệp vụ.
5. Thực hiện thay đổi dữ liệu cùng thao tác ghi nhận message đã xử lý trong một transaction khi có thể.
6. ACK sau khi dữ liệu đã được commit.

Nếu ACK trước khi commit, tiến trình có thể mất dữ liệu khi crash. Nếu commit xong nhưng chưa ACK, broker có thể giao lại; idempotency phải bảo đảm lần giao lại không lặp side effect.

Phân biệt lỗi tạm thời với lỗi dữ liệu:

- Lỗi tạm thời như timeout cơ sở dữ liệu có thể retry với backoff và giới hạn số lần.
- Message sai schema, chữ ký không hợp lệ hoặc vi phạm quy tắc nghiệp vụ thường không tự hết lỗi khi retry. Đưa chúng vào dead-letter queue (DLQ) theo chính sách.
- DLQ cũng chứa dữ liệu không tin cậy. Hạn chế quyền truy cập, mã hóa khi lưu, đặt thời hạn lưu giữ, tránh hiển thị payload nhạy cảm trong dashboard và chỉ replay sau khi đã sửa nguyên nhân.
- Không để một poison message làm consumer retry vô hạn hoặc chặn toàn bộ partition. Cần theo dõi số lần giao, tuổi message và tốc độ tăng DLQ.

Nếu nghiệp vụ phụ thuộc thứ tự, phải xác định rõ khóa phân vùng và phạm vi thứ tự mà broker bảo đảm. Không suy ra thứ tự toàn cục từ thứ tự nhận message ở một consumer.

## 5. Phân biệt validation, canonicalization, sanitization và output encoding

Bốn thao tác này giải quyết bốn vấn đề khác nhau. Dùng sai thao tác sẽ tạo cảm giác an toàn giả.

| Thao tác | Câu hỏi cần trả lời | Ví dụ | Không thay thế cho |
|---|---|---|---|
| Validation | Giá trị có đúng cấu trúc và quy tắc được phép không? | currency thuộc danh sách hỗ trợ; amount nằm trong miền hợp lệ | Mã hóa đầu ra hoặc xác thực nguồn |
| Canonicalization | Các cách biểu diễn tương đương được đưa về một dạng chuẩn nào? | Parse URL, chuẩn hóa Unicode theo quy tắc của trường, giải mã đúng một lần | Validation hoặc sanitization |
| Sanitization | Nội dung giàu tính năng nào được phép giữ lại? | Giữ một tập thẻ HTML và thuộc tính được cho phép | Output encoding tổng quát |
| Output encoding | Ký tự phải được biểu diễn thế nào tại sink cụ thể để không bị hiểu thành cú pháp? | HTML-escape văn bản; encode từng URL component | Validation nghiệp vụ hoặc làm sạch HTML |

### 5.1 Validation: kiểm tra cú pháp, schema và nghiệp vụ

Validation nên có nhiều lớp:

- **Cú pháp:** JSON parse thành công, timestamp đúng định dạng, email hoặc URL có thể parse.
- **Schema:** trường bắt buộc hiện diện; kiểu dữ liệu đúng; độ dài, số phần tử và miền số nằm trong giới hạn; enum thuộc tập cho phép.
- **Nghiệp vụ:** trạng thái chuyển hợp lệ; đơn hàng thuộc đúng khách hàng; số tiền và loại tiền được hỗ trợ; event chưa hết hạn theo quy tắc nghiệp vụ.
- **Quyền:** người gọi hoặc tích hợp đã xác thực có quyền tác động lên tài nguyên cụ thể trong tenant cụ thể.

Ưu tiên allowlist cho giá trị có tập lựa chọn hữu hạn. Ví dụ, kiểm tra status bằng tập trạng thái đã biết an toàn hơn việc chỉ loại bỏ một vài ký tự lạ. Với chuỗi tự do, đặt giới hạn độ dài, giới hạn tập ký tự khi nghiệp vụ cho phép và kiểm soát cách hiển thị ở nơi sử dụng.

Validation phải chạy ở server. Kiểm tra phía client chỉ cải thiện trải nghiệm, không tạo ranh giới bảo mật. Không dựa vào TypeScript type, interface hoặc annotation tĩnh để xác thực dữ liệu runtime từ mạng; cần schema validator hoặc logic kiểm tra runtime.

### 5.2 Canonicalization: chuẩn hóa trước khi so sánh và ra quyết định

Một giá trị có thể có nhiều cách biểu diễn. Nếu hai lớp của hệ thống diễn giải khác nhau, kẻ tấn công có thể vượt qua kiểm tra ở lớp đầu rồi khai thác lớp sau.

Ví dụ thường gặp:

- URL percent-encoding, hostname chữ hoa/thường hoặc tên miền quốc tế hóa.
- Unicode có nhiều dạng biểu diễn cho ký tự nhìn giống nhau.
- Đường dẫn có dấu chấm hoặc hai dấu chấm, dấu phân cách khác nhau, hoặc chuỗi được URL-decode nhiều lần.
- Số có dấu, khoảng trắng, dấu thập phân hoặc định dạng locale khác nhau.

Quy tắc thực hành:

1. Xác định canonical form theo từng trường và theo thư viện/định dạng sẽ sử dụng.
2. Parse bằng parser chuẩn thay vì tự viết bộ giải mã.
3. Chuẩn hóa đúng một lần tại ranh giới được xác định; từ đó trở đi dùng giá trị canonical.
4. Validate trên biểu diễn canonical và dùng cùng biểu diễn đó khi so sánh, kiểm tra quyền và truy cập tài nguyên.
5. Từ chối encoding sai, mơ hồ hoặc không được hỗ trợ. Không giải mã lặp cho tới khi chuỗi trông có vẻ bình thường.

Có một ngoại lệ quan trọng: xác minh chữ ký webhook phải dùng raw body chính xác theo giao thức. Không canonicalize body trước khi tính HMAC. Sau khi chữ ký hợp lệ mới parse và chuẩn hóa các trường.

Với đường dẫn tệp, không chỉ loại bỏ chuỗi hai dấu chấm và dấu phân cách. Dùng API đường dẫn của hệ điều hành, resolve đường dẫn cuối cùng dưới thư mục gốc được phép, rồi kiểm tra đường dẫn kết quả vẫn nằm bên trong thư mục đó. Cần cân nhắc symbolic link và race condition; cách tốt hơn thường là tạo tên lưu trữ ngẫu nhiên và không dùng tên do người gửi cung cấp làm đường dẫn thật.

### 5.3 Sanitization: chỉ dùng khi cần cho phép nội dung có cấu trúc

Sanitization phù hợp khi sản phẩm cần chấp nhận một tập con nội dung chủ động, chẳng hạn phần mô tả có định dạng HTML. Dùng thư viện sanitizer đã được duy trì, với allowlist cụ thể cho:

- Thẻ được phép, ví dụ đoạn văn, danh sách và nhấn mạnh.
- Thuộc tính được phép; thường loại bỏ event handler như onclick.
- Scheme URL được phép; loại bỏ javascript: và scheme không cần thiết.
- CSS hoặc SVG nếu thực sự cần; mặc định nên loại bỏ vì chúng có bề mặt tấn công lớn.

Không dùng regex đơn giản để xóa script khỏi HTML. HTML parser có quy tắc phức tạp, và cách lọc thủ công dễ bỏ sót cú pháp hoặc ngữ cảnh nguy hiểm. Không coi sanitizer HTML là bộ mã hóa an toàn cho JavaScript, CSS, URL hoặc SQL.

Nếu ứng dụng chỉ cần văn bản thuần, lưu văn bản thuần và output-encode tại nơi hiển thị. Đừng chuyển văn bản thành HTML bằng cách nối chuỗi.

### 5.4 Output encoding: bảo vệ theo đúng ngữ cảnh

Output encoding phải được chọn theo nơi dữ liệu được đưa vào. Không có một hàm escape dùng được cho mọi ngữ cảnh.

| Ngữ cảnh | Cách làm an toàn | Điều cần tránh |
|---|---|---|
| HTML text node | Dùng template/framework có auto-escape; dữ liệu được render như text | Chèn chuỗi không tin cậy vào innerHTML |
| HTML attribute | Dùng thuộc tính được framework quản lý, luôn đặt trong dấu nháy và dùng attribute encoding | Nối chuỗi vào tên thuộc tính hoặc event handler |
| JavaScript | Truyền dữ liệu qua JSON serialization hoặc data binding an toàn; tốt nhất tải dữ liệu qua API | Nối dữ liệu vào mã JavaScript hoặc chuỗi script |
| URL | Parse và kiểm tra scheme/host; encode từng component khi xây URL | Dùng dữ liệu thô làm URL hoặc chỉ encode cả URL một cách mù quáng |
| JSON | Dùng JSON serializer chuẩn | Tự nối chuỗi JSON |
| SQL | Dùng parameterized query hoặc prepared statement | Nối input vào câu SQL |
| Shell | Gọi executable cố định với danh sách argument riêng, tắt shell khi API hỗ trợ | Ghép input thành command string |
| Log | Structured logging, giới hạn độ dài, xử lý control character và redact dữ liệu nhạy cảm | Ghi nguyên payload hoặc token vào log |

Một số điểm cần nhớ:

- HTML encoding ngăn ký tự được hiểu là markup trong HTML text; nó không xác minh URL có scheme an toàn hay không.
- JavaScript string encoding không giống HTML attribute encoding. Tránh nhúng dữ liệu mạng trực tiếp vào script. Nếu buộc phải nhúng JSON vào HTML, dùng serializer được thiết kế cho ngữ cảnh đó và bảo đảm ký tự có thể đóng thẻ script được xử lý an toàn.
- URL encoding áp dụng cho từng path segment hoặc query parameter. Sau khi encode, vẫn phải kiểm tra scheme, host và quyền truy cập. Scheme javascript: không trở nên an toàn chỉ vì đã encode một phần.
- JSON serialization bảo đảm cấu trúc JSON, nhưng consumer tiếp theo vẫn phải validate và encode dữ liệu theo sink của chính nó.
- Parameterized query bảo vệ giá trị trong truy vấn SQL; tên bảng, tên cột hoặc hướng sort động thường không thể bind như value, nên phải chọn từ allowlist.
- Với shell, nếu không thể tránh chạy chương trình ngoài, dùng API nhận executable và argument riêng, executable cố định, đường dẫn được kiểm soát và quyền hệ điều hành tối thiểu. Không đưa input vào shell command string.

Ví dụ hiển thị văn bản trong giao diện:

~~~tsx
// An toàn hơn: framework render giá trị như text và tự escape.
return <p>{partnerMessage}</p>;

// Nguy hiểm: coi dữ liệu bên ngoài là HTML.
element.innerHTML = partnerMessage;
~~~

Nếu sản phẩm thực sự cần HTML từ nhà cung cấp, sanitizer phải chạy trước khi đưa nội dung vào một sink HTML được kiểm soát. Không áp dụng cách này cho mọi trường dữ liệu khác.

## 6. Xử lý tệp nhận từ hệ thống ngoài

Webhook, API hoặc message queue có thể mang theo tệp, URL tải tệp hoặc metadata của tệp. Tên phần mở rộng và MIME type do bên gửi khai báo đều có thể giả mạo.

- Chỉ cho phép các loại tệp phục vụ nhu cầu sản phẩm; kiểm tra extension, MIME và magic bytes bằng thư viện phù hợp. Không dựa vào một tín hiệu duy nhất.
- Giới hạn kích thước, số lượng, thời gian xử lý và tỷ lệ giải nén. Chặn archive bomb, tệp lồng quá sâu và cấu trúc nén bất thường.
- Giải nén vào thư mục cách ly. Kiểm tra từng entry sau khi resolve đường dẫn để ngăn Zip Slip và ghi tệp ra ngoài thư mục đích.
- Tạo tên lưu trữ ngẫu nhiên phía server. Giữ tên gốc chỉ như metadata đã giới hạn độ dài và được encode khi hiển thị.
- Lưu tệp ngoài web root hoặc trong object storage riêng tư; không cho phép thực thi. Áp dụng quyền truy cập theo người dùng/tenant.
- Quét malware hoặc chuyển qua pipeline kiểm tra phù hợp với mức rủi ro. Tệp chưa kiểm tra ở trạng thái quarantine và không được phục vụ công khai.
- Dùng parser cập nhật cho PDF, ảnh, Office hoặc định dạng phức tạp; parser cũng là bề mặt tấn công. Cân nhắc xử lý trong sandbox.
- Khi phục vụ tệp, đặt Content-Type phù hợp, Content-Disposition an toàn và X-Content-Type-Options: nosniff. Không render HTML hoặc SVG không tin cậy trên cùng origin nhạy cảm nếu chưa có biện pháp cách ly.

Nếu chỉ cần nội dung văn bản từ một tệp, chuyển đổi trong môi trường giới hạn rồi validate kết quả. Không cho phép tệp quyết định executable, đường dẫn lưu trữ hoặc quyền truy cập.

## 7. Ngăn rò rỉ dữ liệu qua API và log

### 7.1 API response

Dữ liệu từ nhà cung cấp có thể chứa thông tin nội bộ, token hoặc trường không dành cho client. Hãy tạo response DTO riêng với allowlist trường:

- Chỉ trả trường cần thiết cho use case và người gọi.
- Redact hoặc loại bỏ credential, access token, secret, thông tin định danh nhạy cảm và dữ liệu nội bộ.
- Không trả nguyên response third-party, object ORM hoặc message envelope.
- Dùng JSON serializer chuẩn; không nối chuỗi JSON thủ công.
- Trả lỗi có mã và thông điệp công khai ổn định. Không trả stack trace, câu truy vấn, đường dẫn nội bộ hoặc raw payload.
- Kiểm tra quyền ở từng tài nguyên và tenant trước khi trả dữ liệu. Việc biết một ID không đồng nghĩa có quyền đọc nó.

Một API proxy không nên vô tình trở thành đường chuyển tiếp dữ liệu tùy ý từ nhà cung cấp sang người dùng. Xác định rõ trường nào được công khai và lý do công khai.

### 7.2 Log và telemetry

Log thường tồn tại lâu, được nhiều người và hệ thống truy cập, nên có thể trở thành nơi rò rỉ dữ liệu.

- Không log access token, API key, cookie, chữ ký webhook, mật khẩu hoặc toàn bộ payload theo mặc định.
- Redact trường nhạy cảm theo schema trước khi ghi log; tránh chỉ dựa vào regex trên chuỗi đã serialize.
- Dùng structured logging để giá trị được ghi thành field, không nối input vào một dòng log tự do.
- Giới hạn độ dài field và loại bỏ hoặc encode CR, LF cùng control character để ngăn log forging và giả mạo dòng log.
- Log event ID, integration ID, message ID, correlation ID, loại lỗi và kết quả xử lý khi đủ dùng; không cần ghi nội dung bí mật để điều tra.
- Giới hạn quyền đọc log, đặt retention phù hợp, mã hóa nơi lưu và kiểm soát việc export log sang dịch vụ bên ngoài.
- Khi cần lưu raw payload để điều tra, phải có mục đích rõ ràng, thời hạn ngắn, mã hóa, quyền truy cập hẹp và quy trình xóa. Không dùng bản lưu này làm đầu vào xử lý tự động lần nữa mà bỏ qua validation.

Không ghi nội dung không tin cậy trực tiếp vào tên metric hoặc label có cardinality cao. Dùng tập label giới hạn để tránh làm phình hệ thống telemetry.

## 8. Một mẫu xử lý thống nhất

Ví dụ giả lập dưới đây cho thấy cách tách parse, validate và thực thi nghiệp vụ. Hàm validatePartnerEvent phải là kiểm tra runtime theo schema thực tế của tích hợp.

~~~ts
type PartnerEvent = {
  eventId: string;
  tenantId: string;
  type: "payment.settled" | "payment.failed";
  amountMinor: number;
  currency: "VND" | "USD";
};

async function handlePartnerPayload(rawBody: Buffer, tenantFromIntegration: string) {
  // Với webhook có chữ ký: xác minh rawBody trước khi gọi hàm này
  // hoặc xác minh ngay tại route trước bước parse.
  if (rawBody.byteLength > 256 * 1024) {
    throw new Error("Payload too large");
  }

  const parsed: unknown = JSON.parse(rawBody.toString("utf8"));
  const event: PartnerEvent = validatePartnerEvent(parsed);

  if (event.tenantId !== tenantFromIntegration) {
    throw new Error("Tenant mismatch");
  }

  if (!Number.isSafeInteger(event.amountMinor) || event.amountMinor < 0) {
    throw new Error("Invalid amount");
  }

  // Hàm này phải dùng transaction và unique constraint trên eventId
  // để chống xử lý trùng khi webhook hoặc queue giao lại message.
  return processIdempotently(event.eventId, async (tx) => {
    await tx.paymentEvents.insert({
      eventId: event.eventId,
      tenantId: tenantFromIntegration,
      type: event.type,
      amountMinor: event.amountMinor,
      currency: event.currency
    });
  });
}
~~~

Ví dụ trên là khung minh họa, không phải bộ xử lý hoàn chỉnh cho mọi nhà cung cấp. Trong triển khai thực tế cần xác minh chữ ký theo giao thức cụ thể, kiểm tra schema bằng thư viện runtime, kiểm soát transaction và lỗi, đồng thời không trả raw exception cho người gọi.

Một nguyên tắc hữu ích là tạo mô hình dữ liệu nội bộ mới từ các trường đã được kiểm tra. Đừng truyền object không tin cậy qua nhiều tầng rồi hy vọng mọi nơi đều nhớ kiểm tra. Mỗi ranh giới có thể đưa dữ liệu vào một sink mới vẫn phải dùng cơ chế phù hợp ở sink đó.

## 9. Xử lý lỗi, retry và quan sát vận hành

Phân loại lỗi giúp tránh cả mất dữ liệu lẫn retry nguy hiểm:

| Loại lỗi | Cách xử lý thường phù hợp |
|---|---|
| Không xác minh được chữ ký hoặc producer | Từ chối; ghi metadata tối thiểu để điều tra |
| Payload quá lớn hoặc sai định dạng | Từ chối request hoặc đưa message vào DLQ theo hợp đồng |
| Schema version chưa hỗ trợ | Cách ly, cảnh báo và cập nhật consumer theo quy trình |
| Vi phạm quy tắc nghiệp vụ | Từ chối hoặc chuyển xử lý thủ công; không retry vô hạn |
| Lỗi mạng hoặc dịch vụ tạm thời | Retry có giới hạn, backoff và jitter |
| Event/message đã xử lý | Xử lý idempotent và trả kết quả phù hợp với giao thức |

Theo dõi tỷ lệ chữ ký thất bại, payload bị từ chối, lỗi schema, retry, message trễ, DLQ, thời gian xử lý và lỗi từ nhà cung cấp. Alert nên dựa trên xu hướng hoặc ngưỡng có ý nghĩa, tránh đưa payload hay dữ liệu nhạy cảm vào nội dung alert.

Khi tích hợp gặp lỗi kéo dài, có thể tạm dừng consumer hoặc circuit-breaker theo chính sách để bảo vệ hệ thống. Việc replay DLQ cần có kiểm soát: xác minh nguyên nhân đã được khắc phục, giới hạn số lượng, giữ idempotency và theo dõi kết quả. Không sửa payload thủ công rồi replay mà không lưu lại dấu vết kiểm toán.

## 10. Các lỗi triển khai thường gặp

- **Tin response vì gọi qua HTTPS:** TLS bảo vệ kênh truyền, không xác nhận logic hay nội dung của nhà cung cấp.
- **Parse rồi mới xác minh webhook:** làm thay đổi byte được ký và có thể khiến xác minh sai; giữ raw body để xác minh trước.
- **Chỉ kiểm tra chữ ký:** chữ ký không ngăn event hợp lệ nhưng sai tenant, sai trạng thái hoặc gửi lặp.
- **Chỉ kiểm tra JSON parse:** cú pháp hợp lệ không bảo đảm kiểu, giới hạn, quyền hay ý nghĩa nghiệp vụ.
- **Dùng một hàm escape cho mọi nơi:** HTML, JavaScript, URL, JSON, SQL và shell có quy tắc khác nhau.
- **Xóa ký tự nguy hiểm bằng regex:** có thể làm dữ liệu biến dạng mà vẫn bỏ sót cách diễn giải khác của parser.
- **Decode nhiều lần:** tạo khác biệt giữa giá trị được validate và giá trị được sử dụng.
- **Dùng tên tệp hoặc URL do bên gửi cung cấp trực tiếp:** có thể dẫn đến path traversal, SSRF hoặc ghi đè tài nguyên.
- **ACK message trước khi commit:** có thể mất message; commit trước rồi ACK, đồng thời bảo đảm idempotency.
- **Log toàn bộ payload để tiện debug:** dễ làm lộ token, thông tin cá nhân và dữ liệu khách hàng.

## 11. Checklist trước khi đưa tích hợp vào production

- [ ] Endpoint outbound, redirect, timeout, response size và retry đã có giới hạn.
- [ ] Webhook giữ raw body, xác minh chữ ký đúng giao thức và có cơ chế xoay khóa.
- [ ] Webhook và consumer có idempotency; duplicate event không lặp side effect.
- [ ] Producer, topic, queue và quyền publish/consume được giới hạn.
- [ ] Body, header, metadata và file đều được coi là đầu vào không tin cậy.
- [ ] Parser, schema version, kích thước, độ sâu và số phần tử có giới hạn.
- [ ] Canonicalization được xác định theo từng trường và chỉ thực hiện đúng một lần.
- [ ] Kiểm tra schema, nghiệp vụ, tenant và quyền diễn ra trước side effect.
- [ ] HTML được render bằng cơ chế auto-escape; HTML chủ động được phép dùng sanitizer allowlist.
- [ ] JavaScript, URL, JSON, SQL và shell dùng cơ chế serialization, encoding hoặc parameterization đúng ngữ cảnh.
- [ ] Tệp được kiểm tra loại, kích thước, nội dung, đường dẫn giải nén và trạng thái quarantine.
- [ ] API response dùng DTO allowlist; lỗi không làm lộ stack trace hoặc raw payload.
- [ ] Log có cấu trúc, redact secret, giới hạn độ dài và xử lý control character.
- [ ] Retry, DLQ, retention, replay và cảnh báo đã có chính sách vận hành.
- [ ] Có kiểm thử cho payload sai schema, payload quá lớn, ký tự Unicode bất thường, URL nguy hiểm, message trùng, message đến trễ, file giả mạo MIME và dữ liệu chứa chuỗi XSS/injection.

## Kết luận

Response từ third-party, webhook và message queue đều đi qua ranh giới tin cậy. Một triển khai vững chắc xác minh nguồn theo giao thức, giới hạn tài nguyên, parse có kiểm soát, canonicalize rồi validate dữ liệu, kiểm tra nghiệp vụ và quyền, sau đó encode hoặc parameterize tại đúng nơi sử dụng. Sanitization chỉ dành cho nội dung có cấu trúc mà sản phẩm chủ động cho phép. Idempotency, xử lý lỗi và log có kiểm soát giúp các biện pháp này tiếp tục hiệu quả khi hệ thống ngoài gửi lại, gửi sai hoặc gặp sự cố.
