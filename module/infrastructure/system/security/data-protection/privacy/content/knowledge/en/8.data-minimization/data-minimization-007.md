# Tối thiểu hóa dữ liệu trong API request

Khi người học nhấn **“Lưu tiến độ”**, ứng dụng có thể gửi một API request chỉ gồm mã bài học và vị trí đang học. Nhưng một cách triển khai thiếu kiểm soát lại gửi cả tên, email, ngày sinh, địa chỉ IP, vị trí, thông tin thiết bị và hồ sơ người học. Máy chủ có thể bỏ qua hầu hết những trường ấy, nhưng dữ liệu **đã được truyền đi và có thể bị xử lý, ghi log, sao chép hoặc chuyển tiếp**.

**Tối thiểu hóa dữ liệu** (*data minimization*) trong API request là việc thiết kế để chỉ thu thập và truyền **những dữ liệu phù hợp, liên quan và thực sự cần thiết** cho mục đích xử lý đã xác định. Bài học thuộc chương **Tối thiểu hóa dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung kết nối thiết kế API với các trách nhiệm quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân: giới hạn mục đích, minh bạch, quyền của chủ thể dữ liệu, *Privacy by Design*, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động.

Mục tiêu không phải làm API thiếu thông tin để hoạt động. Mục tiêu là **một request vừa đủ thực hiện chức năng, đồng thời hạn chế việc dữ liệu cá nhân đi vào những hệ thống không cần nhận nó**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện dữ liệu cá nhân trong mọi phần của request: **URL path, query, headers, cookies, body, tệp đính kèm và metadata**.
2. Phân biệt dữ liệu cần để thực hiện mục đích nghiệp vụ với dữ liệu được truyền vì tiện lợi, dùng lại cấu trúc hoặc mong muốn phân tích tương lai.
3. Thiết kế hợp đồng API với danh sách trường đầu vào rõ ràng, ưu tiên **server tự xác định thông tin từ ngữ cảnh xác thực** khi phù hợp.
4. Áp dụng kiểm tra schema, danh sách trường cho phép, giới hạn độ chi tiết, kích thước, tần suất và cơ chế xử lý trường dư.
5. Kiểm soát bản sao dữ liệu request tại API gateway, log, trace, thông báo lỗi, retry queue, nhà cung cấp và môi trường kiểm thử.
6. Phân tích một request quá nhiều dữ liệu và chuyển nó thành thiết kế tối thiểu có thể kiểm chứng.

## 2. Vì sao API request là điểm kiểm soát quan trọng?

API request là điểm giao giữa ứng dụng, hạ tầng và dịch vụ xử lý. Dữ liệu gửi trong một request có thể đi qua **trình duyệt hoặc ứng dụng di động → mạng → gateway → dịch vụ → queue → log → kho lưu trữ hoặc bên thứ ba**. Mỗi điểm có cấu hình truy cập, thời hạn lưu và rủi ro khác nhau.

~~~mermaid
flowchart LR
    A["Client: form, app, SDK"] --> B["API Gateway / Proxy"]
    B --> C["API service"]
    C --> D["Business storage"]
    C --> E["Queue / downstream service"]
    B -.-> F["Access log / observability"]
    C -.-> F
    E -.-> F
    G["Kiểm soát tối thiểu hóa"] -.-> A
    G -.-> B
    G -.-> C
    G -.-> E
~~~

Ngay cả khi trường dư thừa **không được ghi vào database chính**, nó vẫn có thể xuất hiện trong request tracing, WAF audit, thông báo lỗi, bản ghi chẩn đoán hoặc request được đưa vào queue để thử lại. Vì vậy, chỉ xóa trường ở bước cuối cùng trong service là một biện pháp chưa đủ.

### 2.1. Phân biệt mục đích và sự thuận tiện

Giả sử API có mục đích **“lưu trạng thái hoàn thành bài học của tài khoản đang đăng nhập”**:

| Dữ liệu | Có cần trong request? | Lý do |
| --- | --- | --- |
| Mã bài học | Thường cần | Xác định bài nào cần lưu. |
| Trạng thái hoàn thành | Thường cần | Xác định thay đổi cần ghi nhận. |
| Mã người học do client tự gửi | Có thể không cần | Backend có thể lấy từ phiên đăng nhập đã xác thực. |
| Họ tên, email | Không cần cho mục đích này trong thiết kế thông thường | Thông tin hiển thị hoặc liên hệ không tham gia ghi nhận trạng thái. |
| Vị trí GPS | Không cần nếu tính năng không dựa trên vị trí | Việc có sẵn quyền vị trí trên thiết bị không tạo ra nhu cầu thu. |
| Mỗi lần nhấp chuột trong bài | Không cần nếu chỉ lưu trạng thái cuối | Là dữ liệu hành vi chi tiết hơn mục đích đã nêu. |
| Ngôn ngữ giao diện | Chỉ khi logic thực sự cần | Không mặc định truyền mọi thuộc tính profile ở mọi request. |

Đây là đánh giá minh họa. Một quy trình có yêu cầu nghiệp vụ hoặc nghĩa vụ pháp lý khác cần được phân tích riêng; **không có tập trường tối thiểu chung cho mọi API**.

## 3. Sáu vị trí có thể chứa dữ liệu cá nhân trong request

### 3.1. URL path

URL thường được đưa vào access log, công cụ giám sát, lịch sử trình duyệt, ảnh chụp, bảng điều khiển mạng hoặc hệ thống phân tích. Vì vậy, nên tránh đưa dữ liệu cá nhân có độ nhạy cao vào path.

Ví dụ cần cân nhắc:

~~~http
GET /v1/users/nguoi.hoc@example.invalid/progress HTTP/1.1
Host: api.example.invalid
~~~

Thiết kế tương ứng có thể sử dụng một endpoint lấy tiến độ của tài khoản hiện tại:

~~~http
GET /v1/me/progress HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <access-token>
~~~

Token ở ví dụ là **giá trị đại diện, không phải bí mật thật**. Backend xác định chủ thể từ thông tin xác thực được kiểm tra và chỉ trả dữ liệu trong phạm vi được phép. Nếu nghiệp vụ cần truy vấn tài khoản khác, có thể dùng định danh nội bộ phù hợp và kiểm tra phân quyền; mã nội bộ **vẫn có thể là dữ liệu cá nhân** khi liên kết đến người cụ thể.

### 3.2. Query string

Thông số query thường xuất hiện trong URL và nhiều loại log. Cần tránh đặt token, email, số định danh, nội dung phản hồi riêng tư hoặc dữ liệu nhạy cảm vào query.

~~~http
GET /v1/search?email=nguoi.hoc@example.invalid&phone=0123456789 HTTP/1.1
Host: api.example.invalid
~~~

Nếu chức năng tìm kiếm thực sự cần xử lý thông tin nhận diện, cần đánh giá lại **mục đích, quyền truy cập, độ chính xác, bảo vệ dữ liệu trong đường truyền và log**. Chuyển dữ liệu sang request body có thể giảm một số đường lộ qua URL, nhưng không làm dữ liệu tự nhiên an toàn hoặc hợp lệ; body vẫn có thể bị ghi log hay chuyển tiếp.

### 3.3. HTTP headers, cookies và thông tin xác thực

Headers có thể chứa access token, cookie phiên, thông tin client, định danh thiết bị và giá trị do SDK thêm tự động. Các token hoặc cookie thường là **bí mật bảo mật**, đồng thời có thể liên kết đến một người hoặc phiên sử dụng cụ thể.

Những điểm cần kiểm tra:

- Chỉ gửi thông tin xác thực cần thiết cho đúng dịch vụ và phạm vi.
- Không chuyển tiếp \`Authorization\`, \`Cookie\` hoặc header định danh thiết bị sang bên nhận không cần chúng.
- Kiểm tra SDK, proxy và middleware có tự động thêm định danh hay profile vào mọi request không.
- Không ghi nguyên token, cookie hoặc header nhạy cảm vào log và thông báo lỗi.
- Giới hạn claims trong token phù hợp với dịch vụ nhận; tránh nhúng toàn bộ hồ sơ cá nhân trong token chỉ vì nó tiện để đọc.

**Lưu ý:** một JWT chứa nhiều claims về người dùng vẫn có thể làm lộ thông tin cho mọi dịch vụ và thành phần có thể đọc token đó. Việc token được ký không có nghĩa nội dung đã được mã hóa hay chỉ người nhận dự kiến mới đọc được.

### 3.4. JSON, form body và payload sự kiện

Đây là nơi dữ liệu dư thường xuất hiện do client gửi **toàn bộ object của màn hình** thay vì cấu trúc riêng cho thao tác.

Ví dụ chưa tối thiểu:

~~~json
{
  "action": "save_progress",
  "lesson_id": "PRIVACY-007",
  "progress_percent": 65,
  "learner": {
    "id": "L-481",
    "full_name": "Người học giả lập",
    "email": "learner481@example.invalid",
    "birth_date": "1990-01-01",
    "home_address": "Địa chỉ giả định",
    "department": "Training"
  },
  "device": {
    "device_id": "DEVICE-481",
    "latitude": 10.8,
    "longitude": 106.7
  },
  "recent_clicks": ["play", "pause", "seek"]
}
~~~

Với mục đích đã nêu, có thể rút thành:

~~~http
PATCH /v1/me/lessons/PRIVACY-007/progress HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "progress_percent": 65
}
~~~

Server liên kết request với người học đã xác thực, áp dụng quyền truy cập và chỉ cập nhật trường tiến độ tương ứng. Mức tiến độ cần được kiểm tra miền giá trị, ví dụ từ 0 đến 100. Khi thiết kế cụ thể yêu cầu trạng thái hoặc timestamp khác, phải chứng minh lý do cần thêm trường.

### 3.5. Tệp đính kèm và multipart request

API nhận ảnh, PDF, bảng tính hoặc âm thanh có thể nhận dữ liệu cá nhân **trong nội dung tệp và metadata**. Một ảnh chụp lỗi có thể chứa tên hoặc thông tin của người thứ ba, một bảng tính có sheet ẩn, một ảnh có metadata vị trí.

Giảm thiểu có thể gồm: hướng dẫn gửi đúng vùng ảnh, cắt và che dữ liệu không liên quan; chỉ nhận loại tệp cần cho tác vụ; giới hạn dung lượng; giới hạn người truy cập; xử lý metadata khi phù hợp; đặt thời hạn và bảo vệ kho tệp. Công cụ dò dữ liệu tự động có thể hỗ trợ nhưng không bảo đảm phát hiện mọi thông tin nhận diện.

### 3.6. Metadata phát sinh trong quá trình vận chuyển

Thời điểm request, IP nguồn, user agent, request ID, route name, địa chỉ mạng và thông tin chẩn đoán có thể được hệ thống tự ghi. Một số trường cần cho an ninh, vận hành hoặc tuân thủ; cần xác định mục đích và thời hạn riêng thay vì đưa chúng vào mọi kho phân tích.

**Không thể tối thiểu hóa bằng cách chỉ nhìn file JSON body.** Bản thiết kế phải xem cả dữ liệu do **client, SDK, proxy, gateway và hạ tầng quan sát** tạo ra.

## 4. Chọn dữ liệu theo mục đích nghiệp vụ

### 4.1. Viết mục đích thành một câu kiểm chứng được

Mục đích tốt trả lời: **đầu vào được sử dụng để tạo ra kết quả gì, cho ai và ở bước nào?**

| Mô tả mơ hồ | Mô tả giúp thiết kế request |
| --- | --- |
| “Cải thiện trải nghiệm học” | “Lưu vị trí bài đang học để người dùng tiếp tục từ vị trí đó.” |
| “Hiểu khách hàng” | “Tổng hợp số lượng lỗi theo phiên bản ứng dụng trong một khoảng thời gian xác định.” |
| “Phục vụ hỗ trợ” | “Nhận mã lỗi và bước tái hiện để xác định nguyên nhân yêu cầu hỗ trợ.” |
| “Tăng tính bảo mật” | “Kiểm tra dấu hiệu đăng nhập bất thường theo các tín hiệu cần thiết đã được đánh giá.” |

Trong trường hợp bảo mật, chống gian lận hoặc nghĩa vụ pháp lý, có thể cần dữ liệu khác với API nghiệp vụ đơn giản. Những nhu cầu này phải được **định nghĩa riêng**, có căn cứ xử lý, giới hạn, quyền truy cập và thời hạn phù hợp.

### 4.2. Kiểm tra sự cần thiết của từng trường

Với mỗi thuộc tính API, hãy hỏi:

1. Trường này được **dùng trực tiếp** trong bước xử lý nào?
2. Nếu bỏ trường, chức năng có còn đáp ứng yêu cầu không?
3. Có thể **suy ra an toàn từ thông tin backend đã có** mà không truyền từ client không?
4. Có thể dùng giá trị ít chi tiết hơn: trạng thái thay vì lịch sử, vùng thay vì tọa độ, nhóm thay vì từng người?
5. Có thể gửi dữ liệu **khi phát sinh nhu cầu** thay vì trong mọi request không?
6. Trường này có được sao chép vào log, queue, kho phân tích hoặc đối tác không?
7. Dữ liệu có phải của người thứ ba hoặc thuộc nhóm cần bảo vệ tăng cường không?

Đưa những câu trả lời vào tài liệu API để khi một trường mới được đề xuất, nhóm có thể so sánh với mục đích đã xác định.

### 4.3. Tối thiểu hóa theo bốn chiều

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Số trường** | Gửi những thuộc tính nào? | Chỉ \`progress_percent\`, không gửi cả hồ sơ người học. |
| **Độ chi tiết** | Chính xác đến mức nào? | Gửi trạng thái \`completed\` thay vì ghi từng lần tua video khi không cần. |
| **Phạm vi bản ghi** | Có gửi dữ liệu của bao nhiêu người/sự kiện? | Chỉ cập nhật bài của tài khoản hiện tại, không gửi cả danh sách lớp. |
| **Tần suất và thời điểm** | Gửi khi nào, bao nhiêu lần? | Chỉ lưu ở mốc cần thiết, không gửi telemetry liên tục khi không có mục đích. |

Giảm số trường nhưng gửi hàng nghìn lần mỗi ngày vẫn có thể tạo hồ sơ hành vi rất chi tiết. Do đó, cần xét **khối lượng dữ liệu qua thời gian**, không chỉ kích thước một request.

## 5. Thiết kế hợp đồng API để hạn chế dữ liệu dư

### 5.1. Tách DTO theo thao tác

Không nên lấy object \`UserProfile\` với hàng chục trường làm request body cho mọi API. Mỗi thao tác cần một **kiểu đầu vào riêng** (*request DTO*) phản ánh mục đích cụ thể.

Ví dụ:

~~~typescript
// Minh họa kiểu dữ liệu; không phải mã triển khai hoàn chỉnh.
type UpdateLessonProgressRequest = {
  progressPercent: number;
};

type UpdateContactPreferenceRequest = {
  receiveCourseUpdates: boolean;
};

// Tránh dùng một UserProfile lớn làm request
// cho hai mục đích xử lý hoàn toàn khác nhau.
~~~

Điều này giúp nhóm phát triển nhìn rõ nếu đề xuất thêm \`birthDate\`, \`phone\` hoặc \`location\` vào endpoint lưu tiến độ: trường mới phải có lý do gắn với chức năng hiện tại.

### 5.2. Lấy ngữ cảnh xác thực ở backend khi phù hợp

Nếu thao tác là **“cập nhật tiến độ của chính tôi”**, client có thể không cần gửi \`learner_id\`. Server có thể xác định tài khoản từ phiên xác thực, kiểm tra quyền và ánh xạ tới hồ sơ cần cập nhật.

Tuy nhiên, việc loại ID khỏi body không thay thế kiểm tra ủy quyền. Với API dành cho giảng viên xem tiến độ học viên khác, backend phải xác minh **giảng viên được phép truy cập người học và khóa học cụ thể**. Không được tin một mã ID do client gửi chỉ vì nó khớp định dạng.

### 5.3. Chỉ cho phép những trường đã khai báo

API nên có schema đầu vào rõ ràng và quy tắc xử lý trường ngoài schema. Một số hệ thống chọn từ chối trường dư để client nhận lỗi sớm; một số cần quy trình tương thích phiên bản. Dù lựa chọn nào, không được **âm thầm ghi, chuyển tiếp hoặc sử dụng các trường ngoài mục đích đã được duyệt**.

Ví dụ OpenAPI mang tính minh họa:

~~~yaml
paths:
  /v1/me/lessons/{lessonId}/progress:
    patch:
      summary: Cập nhật tiến độ của người học hiện tại
      parameters:
        - in: path
          name: lessonId
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required:
                - progress_percent
              properties:
                progress_percent:
                  type: integer
                  minimum: 0
                  maximum: 100
      responses:
        "204":
          description: Đã cập nhật thành công
~~~

Schema giới hạn cấu trúc, nhưng **không tự kiểm tra căn cứ pháp lý, quyền truy cập hay mục đích**. Ngoài ra, \`additionalProperties: false\` cần được thực thi đúng bởi framework hoặc validator thực tế; chỉ ghi trong tài liệu chưa đảm bảo server làm theo.

### 5.4. Allowlist thay vì sao chép nguyên object

Một ví dụ kiểm tra và chọn trường trong service:

~~~typescript
type Input = Record<string, unknown>;

function parseProgressRequest(body: Input): { progressPercent: number } {
  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "progress_percent") {
    throw new Error("Invalid request shape");
  }
  const value = body.progress_percent;
  if (!Number.isInteger(value) || (value as number) < 0 || (value as number) > 100) {
    throw new Error("Invalid progress value");
  }
  return { progressPercent: value as number };
}
~~~

Đây là ví dụ cho **một body JSON phẳng đã được framework giải mã và kiểm tra kiểu đối tượng**; mã triển khai thật cần giới hạn kích thước body, xử lý kiểu dữ liệu bất thường, xác thực/ủy quyền, định dạng lỗi và các trường hợp biên khác. Điểm chính là **chủ động xác định trường được xử lý**, thay vì đưa nguyên dữ liệu client gửi vào model lưu trữ.

### 5.5. Hạn chế nhận tràn thuộc tính (*overposting/mass assignment*)

Nếu backend ánh xạ toàn bộ JSON vào object nội bộ, client có thể gửi thêm thuộc tính như \`role\`, \`isAdmin\`, \`ownerId\` hoặc trường riêng tư không được dự kiến. Đây vừa là vấn đề bảo mật, vừa mở rộng phạm vi dữ liệu mà API nhận và có thể ghi lại.

Hợp đồng API tối thiểu cần kết hợp **schema validation, allowlist trường ghi, ủy quyền theo thuộc tính/tài nguyên và kiểm tra mục đích**. Không coi việc client ẩn một trường trên giao diện là biện pháp bảo vệ vì client có thể tự tạo request.

## 6. Những lựa chọn thiết kế API thường gây thu thập quá mức

### 6.1. Gửi toàn bộ profile trong mọi thao tác

Một form có thể giữ nhiều thuộc tính để hiển thị, nhưng endpoint chỉ cần một hoặc hai trường. Hãy tạo payload từ schema thao tác, thay vì \`JSON.stringify(userProfile)\` nguyên object.

### 6.2. “Lưu sẵn để phân tích về sau”

Thêm \`device_id\`, vị trí hoặc lịch sử thao tác vì “có thể hữu ích” làm tăng phạm vi thu thập. Cần mô tả mục đích mới, lựa chọn ít dữ liệu hơn, thời hạn và điều kiện xử lý trước khi thêm.

### 6.3. Gửi định danh ở mọi tầng

Client truyền ID, gateway thêm email, service thêm profile, queue mang theo object đầy đủ và downstream chỉ dùng một trường. Khi thiết kế luồng, hãy xác định **mỗi bên cần biết gì**, không gửi toàn bộ context cho tất cả.

### 6.4. Tự động bổ sung thông tin từ SDK

SDK phân tích hoặc theo dõi lỗi có thể gửi thông số thiết bị, IP, route, ID phiên, nội dung trường nhập hoặc thông tin khác. Xem tài liệu và cấu hình thực tế; thử inspect request trước khi phát hành. Không suy luận rằng “chỉ gửi sự kiện click” từ tên hàm gọi SDK.

### 6.5. Nhận tệp quá rộng

API hỗ trợ khách hàng có thể cho phép tải toàn bộ bộ nhớ, bảng tính hoặc ảnh dài trong khi chỉ cần mã lỗi. Cần hướng dẫn giảm nội dung, giới hạn loại tệp/dung lượng và kiểm soát lưu trữ, truy cập, xóa.

### 6.6. GraphQL và các API truy vấn linh hoạt

GraphQL cho phép client chọn trường trả về, nhưng không tự giới hạn dữ liệu mà server truy cập hoặc dữ liệu nằm trong input variables. Cần kiểm soát **những trường được phép yêu cầu**, phân quyền ở resolver, hạn chế độ sâu/chi phí truy vấn và xem xét log variables. Một field chỉ dành cho quản trị viên không nên có thể lấy bởi người dùng thông thường chỉ vì client biết tên.

### 6.7. Batch và các request đa tác vụ

Một API batch có thể chuyển hàng trăm bản ghi của nhiều cá nhân để hoàn thành việc chỉ cập nhật một vài mục. Nên giới hạn số lượng phần tử, loại thao tác, người được phép gửi và dữ liệu cần thiết; kiểm tra khả năng báo lỗi từng phần mà không in toàn bộ payload.

## 7. Request tối thiểu nhưng vẫn đúng mục đích, an toàn và tin cậy

Tối thiểu hóa không đồng nghĩa với việc cắt bỏ những dữ liệu thật sự cần cho an ninh hoặc tính toàn vẹn nghiệp vụ. Ví dụ, một thao tác tài chính có thể cần mã tham chiếu, dữ liệu kiểm tra gian lận hoặc bằng chứng giao dịch theo yêu cầu áp dụng. Nhưng mỗi nhóm phải có **mục đích và giới hạn riêng**, không trở thành lý do mặc định thu mọi thông tin có sẵn.

### 7.1. Giá trị mặc định và dữ liệu tùy chọn

- Trường **bắt buộc** phải có lý do nghiệp vụ rõ ràng.
- Trường **tùy chọn** chỉ cần gửi khi có nhu cầu thật; không gửi \`null\`, chuỗi rỗng hoặc profile phụ chỉ vì client luôn dựng sẵn object nếu có thể tránh.
- Nếu giá trị có thể do server xác định một cách đáng tin cậy, cân nhắc không yêu cầu client nhập lại.
- Tránh đặt dữ liệu không liên quan vào \`metadata\`, \`context\`, \`extras\` hoặc \`debug\` để đi vòng kiểm tra schema.

### 7.2. Idempotency và retry

Các request cần xử lý lại có thể mang mã idempotency để tránh thực hiện thao tác trùng. Không cần dùng email, số điện thoại hoặc số định danh cá nhân làm khóa idempotency. Nên dùng giá trị ngẫu nhiên phù hợp với cơ chế và vòng đời tác vụ.

Khi request thất bại, queue retry có thể **lưu bản sao payload**, làm thay đổi số nơi dữ liệu tồn tại và thời hạn. Kiểm tra field lưu trong queue, quyền truy cập, số lần retry, dead-letter queue và cơ chế xóa.

### 7.3. Dữ liệu cần cho vận hành và bảo mật

Hệ thống có thể cần IP, thông tin thời gian, mã phiên hoặc dấu vết chẩn đoán. Cần tách mục đích vận hành/bảo mật khỏi mục đích sản phẩm, giới hạn độ chi tiết, quyền, thời hạn và dữ liệu được xuất. Ví dụ, log để phát hiện tấn công có thể không cần lưu nguyên request body chứa câu trả lời riêng tư.

### 7.4. Truyền bằng HTTPS chưa đủ

HTTPS giúp bảo vệ dữ liệu khi truyền trên mạng trong những điều kiện phù hợp. Nó **không** quyết định có nên thu dữ liệu không; cũng không ngăn server, proxy, log hoặc đối tác được cấp quyền lưu dữ liệu dư thừa. Tối thiểu hóa cần kết hợp mã hóa, kiểm soát truy cập, quản trị mục đích và vòng đời.

## 8. Giảm dữ liệu trong luồng xử lý phía server

### 8.1. Tối thiểu hóa theo hop

Một endpoint có thể cần nhận một số trường để xác thực hoặc xử lý, nhưng các dịch vụ sau không nhất thiết cần toàn bộ. Hãy xác định dữ liệu tối thiểu tại **mỗi điểm chuyển**:

| Thành phần | Dữ liệu có thể cần | Điều cần tránh |
| --- | --- | --- |
| Gateway | Route, dữ liệu xác thực cần thiết, metadata an ninh phù hợp | Ghi nguyên URL có thông tin riêng tư hoặc body vào mọi access log. |
| Service nghiệp vụ | Trường phục vụ thao tác và định danh nội bộ cần thiết | Nhận và lưu toàn bộ object profile. |
| Queue tác vụ | Mã tác vụ, thuộc tính cần để thực thi, dữ liệu giới hạn | Chuyển nguyên request và token nếu downstream không cần. |
| Dịch vụ gửi thông báo | Địa chỉ nhận và nội dung cần gửi | Nhận toàn bộ hồ sơ, lịch sử hành vi hoặc kết quả học. |
| Analytics | Sự kiện và mức chi tiết đã được phê duyệt cho mục đích phân tích | Nhận mọi trường của request nghiệp vụ theo mặc định. |
| Observability | Mã lỗi, loại thao tác, độ trễ, ID tương quan phù hợp | Ghi token, nội dung biểu mẫu hoặc dữ liệu cá nhân không cần cho chẩn đoán. |

### 8.2. Ghi log có chọn lọc

Ví dụ log dễ tạo rủi ro:

~~~text
ERROR saveProgress failed:
requestBody={"full_name":"Người học giả lập","email":"learner481@example.invalid",
"progress_percent":65,"access_token":"<token>"}
~~~

Một cách ghi có mục tiêu hơn:

~~~json
{
  "event": "learning_progress_update_failed",
  "route": "/v1/me/lessons/{lessonId}/progress",
  "error_code": "PROGRESS_CONFLICT",
  "correlation_id": "req-demo-7f2",
  "retryable": false
}
~~~

ID tương quan vẫn cần được quản lý phù hợp nếu có thể liên kết đến cá nhân hoặc hoạt động của họ. Không đưa nguyên body vào log lỗi. Với trường hợp bắt buộc điều tra dữ liệu nhạy cảm, sử dụng quy trình chẩn đoán có mục đích, phân quyền và thời hạn riêng.

### 8.3. Không phản chiếu dữ liệu dư trong phản hồi lỗi

Phản hồi \`400 Bad Request\` có thể nêu trường nào sai mà không lặp lại toàn bộ giá trị nhạy cảm người dùng đã gửi. Ví dụ:

~~~json
{
  "error": "INVALID_FIELD",
  "field": "progress_percent",
  "message": "Giá trị phải là số nguyên từ 0 đến 100"
}
~~~

Tránh thông điệp “Không hợp lệ: giá trị bạn gửi là [toàn bộ JSON]”, nhất là khi phản hồi được đưa vào hệ thống giám sát lỗi của client.

## 9. Tối thiểu hóa dữ liệu khi tích hợp đối tác

Tích hợp API với nhà cung cấp email, thông báo, thanh toán, phân tích hoặc AI có thể đưa dữ liệu ra ngoài phạm vi kiểm soát trực tiếp của tổ chức. Việc giảm dữ liệu cần được đánh giá **trước khi gọi API của bên nhận**.

### Ví dụ: gửi thông báo hoàn thành khóa

Giả sử nhà cung cấp chỉ cần địa chỉ nhận và mã mẫu thông báo. Request chưa tối thiểu:

~~~json
{
  "email": "learner481@example.invalid",
  "full_profile": {
    "full_name": "Người học giả lập",
    "department": "Training",
    "learning_history": ["PRIVACY-001", "PRIVACY-007"],
    "last_login_ip": "192.0.2.10"
  },
  "template": "course_completed"
}
~~~

Thiết kế ít dữ liệu hơn, nếu phù hợp với chức năng thông báo:

~~~json
{
  "recipient": "learner481@example.invalid",
  "template_id": "course_completed",
  "template_parameters": {
    "course_label": "Khóa học quyền riêng tư"
  }
}
~~~

Email vẫn là dữ liệu cá nhân; việc giảm trường **không miễn trách nhiệm** xác định căn cứ, vai trò của nhà cung cấp, điều kiện hợp đồng, nơi xử lý, thời hạn, hỗ trợ quyền chủ thể và các nghĩa vụ chuyển giao nếu áp dụng.

### Điểm chặn trước khi gửi

1. Xác định mục đích và vai trò bên nhận.
2. Đối chiếu chính xác các trường API đối tác yêu cầu; không gửi thêm toàn bộ object nghiệp vụ.
3. Kiểm tra đối tác có tự dùng dữ liệu cho mục đích riêng hoặc chuyển cho bên phụ không.
4. Bảo vệ bí mật xác thực và hạn chế quyền truy cập của tích hợp.
5. Kiểm tra log, error, retry, hệ thống sandbox và thời hạn lưu của bên nhận.
6. Có cơ chế điều phối khi cần chỉnh sửa, xóa, hạn chế xử lý hoặc kết thúc hợp tác.

## 10. Kiểm soát sự mở rộng mục đích trong API

Một request đang phục vụ mục đích A có thể bị mở rộng để phục vụ B mà không ai thay đổi giao diện. Chẳng hạn, API lưu tiến độ bắt đầu nhận thêm \`engagement_score\`, \`device_fingerprint\` và toàn bộ lịch sử tương tác để chấm điểm người học.

Đây là dấu hiệu cần **đánh giá mục đích mới**, không chỉ bổ sung trường vào schema. Câu hỏi cần làm rõ:

- Tại sao mục đích hiện tại chưa đủ đáp ứng nhu cầu?
- Dữ liệu mới có thật sự cần, hoặc có phương án dùng kết quả tổng hợp ít nhận diện hơn không?
- Người bị ảnh hưởng có được thông tin phù hợp và có quyền/khả năng lựa chọn khi cần không?
- Có thêm điểm suy luận, quyết định tự động hoặc chia sẻ cho quản lý không?
- Có thay đổi mức độ rủi ro hoặc phát sinh yêu cầu đánh giá tác động quyền riêng tư không?
- Có ai chịu trách nhiệm cập nhật bản đồ dữ liệu, thời hạn, quyền và hợp đồng tích hợp không?

**Không dùng việc field đã tồn tại trong API khác làm lý do mặc định để đưa nó vào API hiện tại.** Nguyên tắc giới hạn mục đích áp dụng cho từng hoạt động xử lý.

## 11. API request và quyền của chủ thể dữ liệu

Khi một người yêu cầu truy cập, sửa, xóa hoặc thực hiện quyền khác theo pháp luật áp dụng, tổ chức cần biết dữ liệu của họ đã đi qua những đâu. Nếu request được sao chép toàn bộ vào log, queue, phân tích và đối tác, phạm vi tra cứu hoặc xóa có thể trở nên phức tạp hơn nhiều.

Tối thiểu hóa giúp:

- Giảm số bản sao chứa dữ liệu cá nhân.
- Giảm khả năng dữ liệu của người khác xuất hiện ngoài ý muốn trong payload.
- Giới hạn nguồn dữ liệu cần rà soát khi có yêu cầu hợp lệ.
- Hạn chế rủi ro một thao tác thử lại hoặc khôi phục khơi lại dữ liệu phải xóa.
- Giúp mô tả rõ người nhận và hoạt động xử lý trong thông báo quyền riêng tư.

Tuy nhiên, không thể coi “chỉ lưu dữ liệu tối thiểu” là đã hoàn thành nghĩa vụ quyền của chủ thể. Cần có quy trình tiếp nhận, xác minh tương xứng, xác định dữ liệu, xử lý quyền và ngoại lệ, phản hồi trong thời hạn áp dụng và ghi bằng chứng phù hợp.

Với request chứa dữ liệu của **người thứ ba**, ví dụ khách hàng nhập địa chỉ người nhận hàng, cần xem người nhận cũng có thể là chủ thể dữ liệu. Thiết kế tối thiểu hóa phải xét cả người không trực tiếp gửi request.

## 12. Tối thiểu hóa gắn với thời hạn lưu giữ và xóa

API chỉ nên nhận dữ liệu cần thiết, nhưng tổ chức vẫn cần chính sách vòng đời cho **những trường thật sự đã nhận**. Một request có thể tồn tại trong nhiều bản sao:

~~~mermaid
flowchart TD
    A["API request"] --> B["Service xử lý"]
    B --> C["CSDL nghiệp vụ"]
    B --> D["Log / trace"]
    B --> E["Retry / dead-letter queue"]
    B --> F["Nhà cung cấp"]
    C --> G["Kết thúc mục đích / xử lý hết hạn"]
    D --> G
    E --> G
    F --> G
    G --> H["Xóa, ẩn danh hoặc giữ hạn chế khi có căn cứ"]
~~~

Mỗi nơi có thể cần thời hạn hoặc tiêu chí lưu giữ khác nhau theo mục đích vận hành, an ninh và nghĩa vụ pháp lý. Không có một số ngày chung phù hợp mọi hệ thống. Cần xác định **người sở hữu, điều kiện hết hạn, cách xóa/ẩn danh, phạm vi bản sao và cách kiểm chứng**.

Việc xóa ở database không tự động xóa payload trong log hoặc queue. Nếu bản sao lưu không chỉnh sửa trực tiếp được, phải xem xét giới hạn truy cập, vòng đời bản sao lưu và nguy cơ bản ghi đã xóa quay trở lại sau khi khôi phục.

## 13. Đưa kiểm soát vào vòng đời phát triển API

### 13.1. Khi phân tích yêu cầu

Viết mục đích xử lý thành một câu; xác định người có dữ liệu, hoạt động tạo ra, trường ứng viên, đối tượng được phép gọi API và tác động. Đối chiếu từng trường với một nhu cầu cụ thể.

### 13.2. Khi thiết kế hợp đồng

Định nghĩa DTO riêng, schema rõ ràng, trường bắt buộc/tùy chọn, giới hạn độ dài, số lượng, tần suất, quy tắc nhận dữ liệu thừa và phương án lấy thông tin từ server. Ghi riêng những trường phục vụ an ninh nếu cần.

### 13.3. Khi triển khai

Dùng validator phù hợp, kiểm soát quyền theo tài nguyên, hạn chế field mapping, tránh sao chép nguyên body vào downstream. Rà soát SDK, middleware, gateway và log.

### 13.4. Khi kiểm thử

Kiểm tra **request thực tế trên mạng**, không chỉ mock hoặc kiểu TypeScript. Thử các tình huống:

| Tình huống test | Kết quả mong đợi |
| --- | --- |
| Request hợp lệ chỉ có trường cần | Hoạt động thành công. |
| Request có email và profile dư | Không được lưu hoặc chuyển tiếp những trường dư; xử lý theo hợp đồng API. |
| Request chứa \`ownerId\` hoặc \`role\` ngoài schema | Không được thay đổi quyền hay chủ sở hữu do client yêu cầu. |
| Sai kiểu dữ liệu hoặc ngoài miền giá trị | Từ chối an toàn, thông báo lỗi không phản chiếu dữ liệu cá nhân. |
| Request thất bại gây retry | Queue và log không giữ payload dư thừa ngoài nhu cầu. |
| Chạy qua gateway và công cụ quan sát | Xác nhận route, headers và body nhạy cảm không bị ghi quá mức. |
| Upload file có metadata hoặc thông tin người khác | Hướng dẫn/giới hạn và xử lý theo chính sách tệp. |
| Client sử dụng SDK mới | Không tự động gửi thêm định danh hoặc sự kiện ngoài danh mục. |
| Quyền người dùng khác nhau | API không trả/ghi dữ liệu của người khác khi thiếu quyền. |

### 13.5. Khi phát hành và vận hành

So sánh payload thực tế với schema và tài liệu mục đích. Đặt cơ chế xem xét khi thêm trường, endpoint, tích hợp, chức năng phân tích hoặc quyền truy cập. Phát hiện luồng mới và rà soát dữ liệu tồn đọng ngoài thời hạn.

## 14. Tình huống xuyên suốt: thiết kế API lưu tiến độ học tập

### 14.1. Bối cảnh

Nhóm phát triển xây endpoint \`POST /v1/learning-events\`. Client gửi một object lớn vì frontend đã có đầy đủ thông tin người học và thiết bị.

~~~json
{
  "event_type": "lesson_progress",
  "user_id": "L-481",
  "user_email": "learner481@example.invalid",
  "user_name": "Người học giả lập",
  "lesson_id": "PRIVACY-007",
  "progress_percent": 65,
  "events": [
    {"action": "play", "at": "10:00:01"},
    {"action": "pause", "at": "10:02:12"}
  ],
  "gps": {"lat": 10.8, "lon": 106.7},
  "device_fingerprint": "device-demo",
  "profile_snapshot": {"department": "Training"}
}
~~~

Mục đích nghiệp vụ được xác định là **“lưu vị trí học hiện tại để người học quay lại đúng bài”**.

### 14.2. Phân tích từng trường

| Trường | Quyết định sơ bộ | Lý do |
| --- | --- | --- |
| \`lesson_id\` | Giữ trong path hoặc body | Cần biết bài được cập nhật. |
| \`progress_percent\` | Giữ, kiểm tra miền hợp lệ | Kết quả cần lưu. |
| \`user_id\` | Bỏ khỏi body nếu server suy ra từ phiên hợp lệ | Tránh client điều khiển định danh người được cập nhật. |
| \`user_email\`, \`user_name\` | Bỏ | Không cần để lưu tiến độ. |
| \`events\` chi tiết | Bỏ cho endpoint này | Mục đích đã nêu không yêu cầu lịch sử play/pause. |
| \`gps\` | Bỏ | Không liên quan tới lưu tiến độ. |
| \`device_fingerprint\` | Bỏ khỏi payload nghiệp vụ | Nếu có mục đích bảo mật riêng, phải xem xét ở luồng phù hợp. |
| \`profile_snapshot\` | Bỏ | Không phục vụ cập nhật vị trí học. |

### 14.3. Request đề xuất

~~~http
PATCH /v1/me/lessons/PRIVACY-007/progress HTTP/1.1
Host: api.example.invalid
Content-Type: application/json
Authorization: Bearer <access-token>

{"progress_percent":65}
~~~

Server kiểm tra phiên và quyền sở hữu/đăng ký bài trước khi cập nhật. Trong mô hình này, request không cần truyền bản sao hồ sơ người học. Khi phát triển tính năng **phân tích hành vi học**, đội sản phẩm phải mô tả và đánh giá mục đích mới thay vì tự bổ sung sự kiện vào endpoint lưu tiến độ.

### 14.4. Xác minh ngoài database

Để bảo đảm thiết kế đã được áp dụng thực tế, hãy kiểm tra:

1. Client thật có gửi đúng payload hay SDK tự thêm dữ liệu?
2. Gateway có ghi nguyên request body, token hoặc URL vào log không?
3. Service có chuyển nguyên \`req.body\` sang queue hoặc analytics không?
4. Retry/dead-letter queue có giữ request quá lâu hay không?
5. Lỗi validate có trả lại email hoặc các giá trị ngoài schema không?
6. Dashboard QA có lưu ảnh/log với thông tin người học thật không?
7. Khi người học yêu cầu xóa, bản sao dữ liệu nào cần được rà soát?

Kết quả kiểm chứng cần được ghi lại tại các điểm xử lý liên quan. Việc API **trả 200/204** là kiểm tra chức năng, chưa chứng minh request đã được tối thiểu hóa trên toàn tuyến.

## 15. Tình huống bổ sung

### A. Form báo lỗi đính kèm ảnh có số điện thoại đồng nghiệp

API \`POST /support/tickets\` nhận ảnh màn hình để tái hiện lỗi. Ảnh còn chứa cửa sổ chat với số điện thoại người khác. Nên hướng dẫn cắt/che vùng ngoài lỗi trước khi gửi; nếu đã nhận, hạn chế truy cập và xử lý phần không cần theo quy trình. Không thể coi tất cả thông tin trong tệp là dữ liệu của người gửi.

### B. Gửi danh sách nhiều học viên để điểm danh

Giảng viên muốn đánh dấu một học viên hoàn thành nhưng frontend gửi toàn bộ danh sách lớp. API có thể nhận mã học viên cần cập nhật và trạng thái, sau đó kiểm tra quyền giảng viên. Nếu nghiệp vụ là cập nhật hàng loạt, cần một endpoint batch với phạm vi trường và số lượng bản ghi phù hợp.

### C. Công cụ APM ghi nội dung request khi xảy ra lỗi

Dù body đã giảm trường, một số request hỗ trợ có nội dung riêng tư vẫn có thể bị chụp nguyên văn khi phát sinh exception. Cần kiểm tra cấu hình thu thập của công cụ, quyền truy cập, thời hạn và việc che/loại bỏ trường; thử nghiệm cả nhánh lỗi và timeout.

### D. Truy vấn GraphQL yêu cầu mọi thuộc tính cá nhân

Client hiển thị danh sách tên khóa nhưng query trả cả email, ngày sinh và lịch sử học. Hãy giới hạn lựa chọn trường tại client, đồng thời đặt kiểm soát ở schema/resolver và quyền truy cập. Client chỉ chọn ít field **không đủ** nếu một client khác vẫn có thể yêu cầu dữ liệu vượt quyền.

### E. Sử dụng request của người dùng làm dữ liệu thử nghiệm AI

Nhóm kỹ thuật muốn gửi request lỗi thật vào công cụ AI để nhờ tạo testcase. Nếu request chứa thông tin cá nhân, phải xem xét công cụ được phép dùng, mục đích, dữ liệu tối thiểu, nhà cung cấp, lưu giữ và khả năng đầu ra nhắc lại thông tin. Nên bắt đầu từ request giả hoặc bản đã giảm dữ liệu phù hợp.

## 16. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Backend không lưu trường dư nên không có vấn đề quyền riêng tư.” | Dữ liệu đã được truyền, có thể qua gateway, log, queue hoặc công cụ khác. |
| “Request body luôn an toàn hơn query string.” | Body thường ít xuất hiện trong URL log nhưng vẫn có thể được ghi, chuyển tiếp hoặc truy cập. |
| “Đã có HTTPS nên gửi thêm trường cũng được.” | Bảo mật đường truyền không xác định tính cần thiết hoặc mục đích xử lý. |
| “ID nội bộ không phải dữ liệu cá nhân.” | ID có thể liên kết tới người cụ thể. |
| “Dữ liệu là tùy chọn nên cứ gửi \`null\` hoặc object đầy đủ.” | Nên chỉ gửi trường thực sự cần và thiết kế schema theo thao tác. |
| “Frontend ẩn trường là đủ chống overposting.” | Client có thể tự tạo request; backend phải xác thực schema và kiểm soát quyền. |
| “Token JWT có chữ ký thì claims không thể bị đọc.” | Chữ ký bảo đảm tính xác thực/toàn vẹn theo điều kiện sử dụng, không tự mã hóa claims. |
| “Log giúp debug nên được lưu nguyên payload vô hạn.” | Phải xác định mức dữ liệu cần, phân quyền, thời hạn và cách xử lý bản sao. |
| “Chỉ cần đổi từ tên sang mã là ẩn danh.” | Giả danh hóa vẫn có thể cho phép liên kết đến người. |
| “Request mới thêm trường nhưng vẫn cùng API thì không đổi mục đích.” | Mục đích xử lý cần được đánh giá theo hoạt động thực tế, không theo tên endpoint. |

## 17. Bài tập tự kiểm tra

**Câu 1.** API lưu tiến độ đã có session xác thực nhưng client vẫn gửi \`full_name\`, \`email\` và \`learner_id\`. Bước đầu nên đánh giá gì?

**Gợi ý:** Xác định mục đích và trường thật sự cần; cân nhắc lấy tài khoản từ server, bỏ tên/email khỏi body; vẫn kiểm tra ủy quyền.

**Câu 2.** Vì sao chuyển email từ query string sang JSON body chưa đủ để bảo đảm quyền riêng tư?

**Gợi ý:** Email vẫn được thu và xử lý, có thể ghi log hoặc chuyển tiếp. Cần đánh giá mục đích, căn cứ, sự cần thiết, quyền, nơi nhận và lưu giữ.

**Câu 3.** Một API request hợp lệ có field \`progress_percent\`, nhưng client thêm \`role=admin\`. Server cần làm gì?

**Gợi ý:** Không tin hay ánh xạ field ngoài schema vào thuộc tính quyền. Cần allowlist, kiểm tra đầu vào và ủy quyền trên server.

**Câu 4.** Vì sao nên kiểm tra nhánh lỗi và retry khi đánh giá minimization?

**Gợi ý:** Những nhánh này có thể ghi lại nguyên payload, token hoặc tạo bản sao trong queue, log và artifact với thời hạn khác database chính.

**Câu 5.** Một hệ thống chỉ cần tỷ lệ hoàn thành khóa theo phòng ban. Có phải gửi lịch sử học từng người đến đối tác phân tích không?

**Gợi ý:** Không mặc định. Có thể tính tại nguồn, chia sẻ kết quả tổng hợp phù hợp; kiểm tra rủi ro nhận diện từ nhóm nhỏ và điều kiện chia sẻ.

**Câu 6.** Có nên bỏ toàn bộ IP và log an ninh để tối thiểu hóa dữ liệu không?

**Gợi ý:** Không phải luôn như vậy. Cần làm rõ mục đích bảo mật/vận hành, đánh giá sự cần thiết và chọn mức chi tiết, quyền truy cập, thời hạn tương xứng.

**Câu 7.** API mới cho phép người học tải ảnh lỗi. Những loại dữ liệu nào có thể xuất hiện ngoài các field JSON?

**Gợi ý:** Nội dung ảnh, dữ liệu của người khác, metadata, thông tin phiên, header, logs, bản xem trước và tệp lưu trung gian.

**Câu 8.** Khi thêm một trường telemetry mới cho tính năng gợi ý bài học, tại sao không nên chỉ bổ sung vào DTO hiện có?

**Gợi ý:** Cần đánh giá mục đích mới, tính cần thiết, tác động, người nhận, thông báo, quyền, lưu giữ và phạm vi xử lý thực tế.

## 18. Checklist triển khai API request tối thiểu

Trước khi phát hành hoặc thay đổi API có dữ liệu cá nhân, xác nhận:

- [ ] Mục đích của endpoint và hoạt động xử lý đã được mô tả cụ thể.
- [ ] Từng trường request có lý do cần thiết và mức độ chi tiết phù hợp.
- [ ] Đã xem URL path, query, headers, cookies, body, file và metadata phát sinh.
- [ ] Đã đánh giá việc lấy thông tin từ ngữ cảnh server thay vì gửi lại profile.
- [ ] Request DTO, schema và giới hạn trường được xác định theo từng thao tác.
- [ ] Đã kiểm tra allowlist, kiểu dữ liệu, độ dài, số lượng, quyền theo tài nguyên và field ngoài schema.
- [ ] Không sao chép nguyên request sang downstream, queue hoặc nhà cung cấp nếu họ không cần.
- [ ] Đã kiểm tra log, trace, lỗi, retry, dead-letter queue, CI artifact và SDK.
- [ ] Đã đánh giá các trường phục vụ an ninh/vận hành theo mục đích và thời hạn riêng.
- [ ] Những người có dữ liệu, kể cả người thứ ba, và các yêu cầu minh bạch/quyền liên quan đã được xem xét.
- [ ] Đã rà soát bên nhận, điều kiện chia sẻ và bảo vệ dữ liệu.
- [ ] Đã xác định nơi lưu, thời hạn, bản sao và cơ chế xóa/ẩn danh phù hợp.
- [ ] Đã đánh giá thay đổi mục đích, suy luận hoặc rủi ro cần đánh giá tác động khi phát sinh.
- [ ] Đã kiểm tra request thực tế và có bằng chứng phù hợp trước khi bật tính năng.

Checklist là công cụ hỗ trợ thiết kế và rà soát, **không phải chứng nhận tuân thủ pháp luật**. Những trường hợp có rủi ro cao hoặc nghĩa vụ đặc thù cần được đánh giá theo quy định áp dụng.

## 19. Kết luận

**Tối thiểu hóa dữ liệu trong API request bắt đầu trước khi client gửi dữ liệu.** Nó đòi hỏi xác định rõ mục đích, chỉ chọn trường cần thiết, giảm độ chi tiết và tần suất, thiết kế hợp đồng API chặt chẽ, kiểm soát truy cập và rà soát từng điểm trung gian có thể ghi hoặc chuyển tiếp dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, kiểm soát này kết nối trực tiếp với *Privacy by Design*, giới hạn mục đích, minh bạch, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Khi request chứa ít dữ liệu có căn cứ hơn, hệ thống có ít bản sao cần bảo vệ hơn và dễ giải thích cách dữ liệu được xử lý hơn.

**Trước khi thêm một field vào API, hãy hỏi: “Field này phục vụ quyết định nào trong tác vụ hiện tại, ai thật sự cần nhận nó, và điều gì xảy ra nếu chúng ta không gửi nó?”**
