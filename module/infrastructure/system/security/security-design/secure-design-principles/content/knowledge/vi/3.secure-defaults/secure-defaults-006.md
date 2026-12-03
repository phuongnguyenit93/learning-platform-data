# Không bật debug trong production

## 1. Một cấu hình hỗ trợ lập trình có thể trở thành đường tấn công

Trong lúc phát triển một API, lập trình viên thường bật chế độ debug để thấy chi tiết lỗi, biến đầu vào, câu lệnh truy vấn, đường dẫn tệp hoặc trạng thái chạy chương trình. Điều đó có thể giúp tìm nguyên nhân nhanh hơn trong môi trường phát triển được kiểm soát. Tuy nhiên, nếu cùng cấu hình được mang lên **production** (môi trường phục vụ người dùng thật), thông tin vốn dành cho người phát triển có thể bị trả về cho người dùng ngoài ý muốn hoặc mở thêm bề mặt tấn công.

Ví dụ, một API đăng nhập gặp lỗi kết nối cơ sở dữ liệu. Trong chế độ thông thường, client có thể chỉ nhận:

```json
{
  "error": "INTERNAL_ERROR",
  "message": "Yêu cầu chưa thể xử lý",
  "requestId": "req-7f2a"
}
```

Nếu hệ thống bật trang lỗi debug, phản hồi có thể kèm **stack trace**, tên bảng, đường dẫn nội bộ, cấu hình hoặc các phần dữ liệu của yêu cầu. Ở một số nền tảng, chế độ debug còn kích hoạt trình gỡ lỗi tương tác hoặc endpoint phục vụ chẩn đoán. Khi truy cập từ mạng không đáng tin, những khả năng này có thể làm tăng đáng kể rủi ro.

Nguyên tắc thiết kế ở đây là: **production khởi động ở trạng thái không debug; các chức năng hỗ trợ gỡ lỗi có khả năng làm lộ dữ liệu hoặc mở quyền phải bị tắt theo mặc định và không được truy cập công khai**. Hệ thống vẫn cần khả năng quan sát để điều tra sự cố, nhưng khả năng đó phải được thiết kế riêng với quyền hạn, phạm vi dữ liệu và quy trình vận hành phù hợp.

Bài này thuộc chương **Secure defaults** trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Chủ đề áp dụng các nguyên tắc **mặc định an toàn**, **đặc quyền tối thiểu**, **phòng vệ chiều sâu**, **xử lý lỗi an toàn**, **ranh giới tin cậy** và **giảm bề mặt tấn công** vào cấu hình và vận hành production ngay từ khi thiết kế.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chế độ debug của framework, debugger tương tác, endpoint chẩn đoán và mức ghi log.
2. Giải thích những rủi ro khi bật debug trên production, đặc biệt đối với dữ liệu nhạy cảm và bề mặt tấn công.
3. Thiết kế cấu hình mặc định an toàn cho các môi trường và cơ chế từ chối khởi động khi cấu hình production trái chính sách.
4. Tổ chức quan sát, theo dõi lỗi và xử lý sự cố mà không phải bật debugger công khai.
5. Đề xuất các kiểm tra trong CI/CD, lúc khởi động và sau triển khai để chứng minh môi trường production không lộ giao diện debug.

## 2. “Debug” không chỉ là một biến `DEBUG=true`

Từ “debug” có thể chỉ nhiều khả năng khác nhau. Khi xem xét kiến trúc, phải xác định từng loại thay vì chỉ tìm một biến cấu hình.

| Khả năng | Phục vụ mục đích gì? | Rủi ro nếu để mở trong production |
| --- | --- | --- |
| **Chế độ debug của framework** | Hiển thị lỗi chi tiết, tự nạp lại mã, bật công cụ hỗ trợ phát triển | Rò stack trace, cấu hình, đường dẫn, chi tiết request; đôi khi bật thêm tính năng nguy hiểm |
| **Debugger tương tác** | Kết nối vào tiến trình, dừng tại breakpoint, quan sát biến và thực thi thao tác chẩn đoán | Có thể đọc dữ liệu trong bộ nhớ, thay đổi trạng thái hoặc điều khiển tiến trình nếu bị truy cập trái phép |
| **Endpoint chẩn đoán** | Xem cấu hình, bean, metric, thread, heap, môi trường, profiler | Lộ cấu hình, dữ liệu nội bộ hoặc tạo tác vụ tốn tài nguyên |
| **Lỗi HTTP chi tiết** | Giúp nhà phát triển hiểu nguyên nhân lỗi | Tiết lộ schema, thư viện, đường dẫn hoặc dữ liệu liên quan đến người dùng |
| **Ghi log mức DEBUG/TRACE** | Ghi nhiều chi tiết để phân tích một đường chạy | Có thể ghi token, cookie, payload, thông tin cá nhân; tăng chi phí và lưu lượng log |
| **Công cụ phát triển được đóng gói** | Phục vụ reload, console, mock, inspector | Tăng số điểm vào, quyền thực thi hoặc các thành phần không cần thiết |
| **Source map hoặc artifact chẩn đoán** | Ánh xạ mã đã biên dịch về nguồn để hỗ trợ điều tra | Có thể làm lộ cấu trúc mã và đôi khi cả mã nguồn nếu công bố ngoài chủ đích |

Không phải mọi khả năng ở bảng trên đều có cùng mức nguy hiểm hay luôn bị cấm theo cùng một cách. Chẳng hạn **log mức INFO, metric và distributed tracing được thiết kế an toàn** là thành phần bình thường của production; ngược lại, cổng debugger tương tác hoặc console debug công khai là các điểm cần vô hiệu hóa hoặc cô lập nghiêm ngặt. Một số source map được dùng cho giám sát lỗi thông qua hệ thống nội bộ; vấn đề là **ai có thể lấy artifact và artifact chứa gì**, chứ không phải chỉ sự tồn tại của source map.

**Quy tắc thực hành:** không coi việc đặt `APP_DEBUG=false` là đã hoàn thành. Cần xác minh cả cổng mạng, đường dẫn HTTP, kiểu phản hồi lỗi, cấu hình framework, tùy chọn chạy tiến trình và dữ liệu được ghi vào hệ thống quan sát.

## 3. Risk: điều gì có thể xảy ra khi debug lọt vào production?

### 3.1. Lộ thông tin hỗ trợ tấn công

Một trang lỗi chi tiết có thể để lộ tên gói thư viện, phiên bản, đường dẫn hệ thống, cấu trúc câu lệnh SQL hoặc tên biến nội bộ. Những dữ kiện này giúp kẻ tấn công hiểu cấu trúc hệ thống và chọn đường khai thác. Đôi khi lỗi còn chứa giá trị đầu vào, thông tin nhận dạng hoặc bí mật nếu ứng dụng hay framework đưa các giá trị đó vào phần chẩn đoán.

**Kịch bản rủi ro:** người ngoài gửi đầu vào gây lỗi; ứng dụng trả trang debug chứa chi tiết truy vấn và giá trị cấu hình, khiến thông tin nội bộ vượt qua ranh giới từ server sang client.

### 3.2. Tăng quyền truy cập vào tiến trình

Debugger tương tác có thể cho phép quan sát trạng thái bộ nhớ, đánh giá biểu thức hoặc điều khiển luồng chương trình, tùy ngôn ngữ và công cụ. Nếu cổng điều khiển tiến trình được công khai hoặc cấu hình xác thực yếu, hậu quả có thể lớn hơn việc chỉ lộ stack trace.

**Kịch bản rủi ro:** một cổng inspector vốn chỉ dành cho máy phát triển vô tình được ánh xạ ra địa chỉ mạng production; tác nhân ngoài phạm vi quản trị có thể tiếp cận giao diện chẩn đoán tiến trình.

### 3.3. Rò dữ liệu qua log và hệ thống giám sát

Việc bật ghi log chi tiết toàn bộ request/response có thể khiến token xác thực, cookie, mã định danh cá nhân, dữ liệu tài chính hoặc nội dung bài nộp xuất hiện trong kho log. Nhân sự hoặc hệ thống có quyền đọc log chưa chắc được phép đọc toàn bộ dữ liệu nghiệp vụ.

**Kịch bản rủi ro:** để điều tra lỗi đăng nhập, nhóm bật log tất cả header; `Authorization` và session cookie được lưu lại trong hệ thống tập trung có thời gian lưu giữ dài.

### 3.4. Ảnh hưởng tính sẵn sàng

Ghi log quá nhiều, chụp heap, bật profiler liên tục hoặc dừng tiến trình ở breakpoint có thể tăng độ trễ, chiếm CPU, dung lượng và I/O. Một endpoint chẩn đoán nặng cũng có thể bị lạm dụng để tạo tải.

**Kịch bản rủi ro:** ghi log payload của mọi yêu cầu ở mức TRACE khiến kho log đầy và ứng dụng chậm khi lưu lượng tăng.

### 3.5. Sai lệch giữa môi trường thử nghiệm và production

Chạy development server với chế độ auto-reload hoặc công cụ phát triển có thể khác đáng kể với máy chủ ứng dụng dùng trong production: quản lý tiến trình, timeout, khả năng phục hồi và các cơ chế an toàn có thể không tương đương.

**Kịch bản rủi ro:** nhóm triển khai bằng lệnh khởi chạy dành cho phát triển; cấu hình debug và dev server được dùng phục vụ lưu lượng thật mà không đi qua cơ chế vận hành dự kiến.

### Bảng định hướng risk → principle → control

| Risk | Principle liên quan | Control thiết kế | Bằng chứng kiểm chứng |
| --- | --- | --- | --- |
| Trang lỗi lộ chi tiết nội bộ | Secure defaults, fail securely | Tắt debug; trả thông báo lỗi công khai đã chuẩn hóa | Kiểm thử lỗi 4xx/5xx không xuất stack trace hoặc cấu hình |
| Cổng debugger bị truy cập trái phép | Minimize attack surface, least privilege | Không chạy inspector/JDWP/debugger trong production; không mở cổng chẩn đoán | Kiểm tra tham số tiến trình, cổng nghe và cấu hình mạng |
| Log chứa token hoặc thông tin cá nhân | Least privilege, defense in depth | Redact/mask dữ liệu nhạy cảm tại nguồn; giới hạn quyền và thời gian lưu log | Kiểm thử log với dữ liệu giả có marker, rà soát quyền đọc |
| Endpoint chẩn đoán trả cấu hình | Secure defaults, complete mediation | Chỉ công bố endpoint cần thiết; yêu cầu xác thực, phân quyền và phân đoạn mạng | Thử gọi từ client ngoài và tài khoản không có quyền |
| Cấu hình debug vô tình được mang lên production | Fail securely, secure defaults | Kiểm tra cấu hình trong CI/CD và lúc khởi động; từ chối triển khai trái chính sách | Kiểm thử bản triển khai với flag debug cố ý bật |
| Debug quá nặng gây giảm khả dụng | Defense in depth, minimize attack surface | Giới hạn thu thập, sampling, quota và thời gian hoạt động | Load test, giám sát log volume/CPU/latency |

## 4. Ranh giới tin cậy: thông tin nội bộ không được tự động đi ra ngoài

Trong production, ít nhất có ba nhóm người và hệ thống có mức tin cậy khác nhau:

1. **Người dùng/API client:** có thể gửi yêu cầu và nhận phản hồi công khai nhưng không được mặc định xem chi tiết tiến trình, cấu hình, log hay dữ liệu người khác.
2. **Dịch vụ và nền tảng vận hành:** cần metric, trace, trạng thái và khả năng chẩn đoán có giới hạn, với danh tính và quyền được kiểm soát.
3. **Người vận hành được ủy quyền:** có thể cần truy cập log hoặc công cụ khắc phục sự cố; quyền này phải gắn với nhu cầu, thời hạn và trách nhiệm giải trình.

```mermaid
flowchart LR
    C["Người dùng / client bên ngoài"] -->|"HTTP request"| A["API production"]
    A -->|"Lỗi công khai: mã lỗi + requestId"| C
    A -->|"Log / metric / trace đã lọc dữ liệu"| O[("Nền tảng quan sát")]
    I["Nhân sự vận hành có quyền"] -->|"Truy cập được xác thực và ghi nhận"| O
    A -->|"Lệnh tác nghiệp được cấp phép"| S["Dịch vụ nội bộ"]
    X["Debugger và console phát triển"] -.->|"Không được mở công khai"| A
```

Điểm quyết định trong sơ đồ là **mối quan hệ giữa nơi phát sinh thông tin và đối tượng được nhận thông tin**. Một stack trace có thể hữu ích với kỹ sư, nhưng không phải nội dung cần trả về cho người dùng. Log có thể lưu thông tin phục vụ điều tra trong phạm vi cần thiết nhưng phải qua lọc dữ liệu, chính sách quyền và lưu giữ; không nên sao chép nguyên request một cách vô điều kiện.

## 5. Cấu hình production theo nguyên tắc mặc định an toàn

### 5.1. Tách rõ profile môi trường

Phân biệt môi trường bằng nguồn cấu hình có thẩm quyền do quy trình triển khai quản lý. Không dựa vào việc lập trình viên nhớ đổi một biến thủ công trước khi phát hành.

| Thuộc tính | Development cục bộ | Staging / kiểm thử tích hợp | Production |
| --- | --- | --- | --- |
| Debug framework | Có thể bật trong môi trường cô lập | Tắt theo mặc định; ngoại lệ chỉ trong môi trường kiểm thử được kiểm soát | **Tắt** |
| Debugger tương tác | Chỉ trên máy/cụm được cho phép | Chỉ khi có nhu cầu và cô lập | **Không bật và không phơi bày** |
| Stack trace trả cho client | Có thể thấy khi phát triển | Không dùng dữ liệu thật và không công khai | **Không trả** |
| Log/trace | Chi tiết theo nhu cầu | Có lọc dữ liệu, giới hạn lưu giữ | Có cấu trúc, loại bỏ bí mật, phân quyền và kiểm soát dung lượng |
| Endpoint chẩn đoán | Có thể mở cục bộ | Hạn chế truy cập | Chỉ mục thật sự cần; xác thực, phân quyền và tách mạng |
| Dữ liệu | Dữ liệu giả hoặc được phép sử dụng | Dữ liệu thử nghiệm phù hợp | Dữ liệu thật cần được bảo vệ |

Một bản cấu hình mô tả ý định có thể như sau:

```yaml
# Ví dụ mô hình cấu hình, không phải cú pháp chung của mọi framework.
environment: production
application:
  debug: false
  showDetailedErrors: false
diagnostics:
  interactiveDebugger: false
  publicDiagnosticEndpoints: false
logging:
  level: INFO
  redactSensitiveFields: true
```

Các khóa ví dụ trong YAML này chỉ có tác dụng khi ứng dụng và hạ tầng **thực sự đọc, kiểm tra và thực thi** chúng. Không nên suy luận rằng viết `debug: false` vào một file bất kỳ sẽ tự vô hiệu hóa debugger của runtime.

### 5.2. Mặc định tắt và kiểm tra giá trị một cách rõ ràng

Một lỗi thường gặp khi đọc biến môi trường là coi mọi chuỗi không rỗng thành `true`. Chẳng hạn, chuỗi `"false"` vẫn truthy trong JavaScript. Cần parse chính xác và từ chối giá trị không hợp lệ.

```ts
// Ví dụ TypeScript minh họa kiểm tra cấu hình ở thời điểm khởi động.
type Profile = "development" | "staging" | "production";

function readProfile(raw: string | undefined): Profile {
  if (raw === "development" || raw === "staging" || raw === "production") {
    return raw;
  }
  throw new Error("DEPLOYMENT_PROFILE không hợp lệ hoặc bị thiếu");
}

function readBoolean(raw: string | undefined): boolean {
  if (raw === undefined || raw === "false") return false;
  if (raw === "true") return true;
  throw new Error("APP_DEBUG phải là 'true' hoặc 'false'");
}

const profile = readProfile(process.env.DEPLOYMENT_PROFILE);
const debugEnabled = readBoolean(process.env.APP_DEBUG);

if (profile !== "development" && debugEnabled) {
  throw new Error("Không cho phép APP_DEBUG trong staging/production");
}

export const securitySettings = Object.freeze({
  profile,
  debugEnabled
});
```

Thiết kế trên có ba điểm quan trọng:

- `APP_DEBUG` mặc định `false`; chuỗi lạ không tự động bật debug.
- Profile triển khai phải được khai báo hợp lệ, không ngầm xem cấu hình thiếu là development.
- Khi profile không cho phép debug nhưng flag lại bật, **ứng dụng từ chối khởi động** thay vì âm thầm tiếp tục với tổ hợp cấu hình nguy hiểm.

Đây vẫn chỉ là **một lớp bảo vệ ở ứng dụng**. Runtime có thể được chạy với tùy chọn debugger độc lập, container có thể công bố cổng ngoài ý muốn và ingress có thể đưa endpoint quản trị ra mạng công cộng. Chính sách sản xuất vì vậy còn phải được thực thi tại manifest triển khai, tham số tiến trình, hạ tầng mạng và các kiểm tra sau triển khai.

### 5.3. Không để client tự điều khiển debug

Những tham số như `?debug=true`, header `X-Debug: 1` hay cookie do trình duyệt đặt không được tự động cho phép xem stack trace, SQL hoặc cấu hình trên production. Dữ liệu do client cung cấp nằm ngoài ranh giới tin cậy; một “đường tắt” như vậy biến chức năng chẩn đoán thành API tiềm ẩn.

Nếu có tính năng chẩn đoán nội bộ thực sự cần thiết, hãy thiết kế riêng: danh tính được xác thực, quyền cụ thể, giới hạn phạm vi, tách mạng, thời gian hoạt động và nhật ký thao tác. Không dùng một tham số công khai để thay thế cơ chế cấp quyền.

## 6. Kiểm soát cụ thể theo nền tảng

### 6.1. Django (Python)

Với Django, cần cấu hình `DEBUG = False` trên production, đặt danh sách host hợp lệ, bảo vệ khóa bí mật và thiết lập cách báo lỗi phù hợp.

```python
# settings/production.py — rút gọn, mang tính minh họa.
import os

DEBUG = False
ALLOWED_HOSTS = ["learning.example.com"]
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
```

Không đưa `SECRET_KEY` vào mã nguồn hoặc tệp cấu hình được công khai. Ngoài `DEBUG`, cần xem toàn bộ cấu hình triển khai, phân quyền dữ liệu và yêu cầu bảo mật HTTP của ứng dụng. Chế độ tắt debug không thay thế xác thực, ủy quyền hay xử lý đầu vào.

### 6.2. Flask (Python)

Không sử dụng trình chủ phát triển hoặc trình gỡ lỗi tương tác của Flask/Werkzeug để phục vụ production. Cấu hình tắt debug và chạy ứng dụng qua máy chủ phù hợp với môi trường vận hành.

```python
# Ví dụ cấu hình trong ứng dụng Flask.
app.config["DEBUG"] = False
```

Kiểm tra thêm **cách tiến trình thực sự được khởi chạy** và tùy chọn môi trường liên quan; một dòng cấu hình trong code không đủ nếu entrypoint khác kích hoạt chế độ phát triển. Không để giao diện debugger có thể truy cập qua mạng công khai.

### 6.3. Express / Node.js

Trên Node.js, cần phân biệt các cờ debug của ứng dụng và cổng inspector của runtime (ví dụ tùy chọn `--inspect`). Việc tắt thông báo lỗi chi tiết trong Express **không tự đóng cổng inspector** nếu tiến trình được khởi chạy với tùy chọn đó.

Xử lý lỗi ở API nên không trả stack trace hay `error.message` thô cho client khi xảy ra lỗi nội bộ:

```ts
// Pseudocode Express; logger và requestId được cấu hình riêng.
app.use((error, request, response, next) => {
  const requestId = request.id;

  // Chỉ ghi trường an toàn; không log nguyên header, token, body.
  logger.error({
    event: "UNHANDLED_REQUEST_ERROR",
    requestId
  });

  response.status(500).json({
    error: "INTERNAL_ERROR",
    message: "Yêu cầu chưa thể xử lý",
    requestId
  });
});
```

Trong ứng dụng thực tế, nên chuẩn hóa các lỗi 4xx hợp lệ và phân biệt lỗi nghiệp vụ với lỗi không mong đợi. Quan trọng là **mọi đường lỗi nội bộ đều không đưa chi tiết nhạy cảm ra client**, kể cả lỗi phát sinh từ middleware hoặc dịch vụ phụ thuộc.

### 6.4. Spring Boot / Java

Với Spring Boot, có thể giới hạn chi tiết lỗi công khai và diện tích endpoint quản trị bằng cấu hình tương ứng với phiên bản đang dùng:

```yaml
# Ví dụ cấu hình Spring Boot, cần xác nhận với phiên bản sử dụng.
server:
  error:
    include-message: never
    include-stacktrace: never
management:
  endpoints:
    web:
      exposure:
        include: health
```

Endpoint `health` cũng cần thiết kế nội dung hiển thị phù hợp; một số thông tin tình trạng chi tiết chỉ dành cho người có quyền. Tránh bật các endpoint hiển thị môi trường, cấu hình hoặc bộ nhớ trên giao diện công khai. Kiểm tra đồng thời tham số JVM để bảo đảm không bật remote debugger/JDWP ngoài chủ đích.

### 6.5. Frontend và artifact được phát hành

Đối với web frontend, cờ build, dev server và source map cũng là phần của quyết định production. Cần xác nhận:

- Bản build dùng profile production và không chứa công cụ phát triển không cần thiết.
- Dev server, hot reload và endpoint hỗ trợ phát triển không được đưa ra ngoài.
- Source map được quản lý theo chính sách: nếu dùng để đối chiếu lỗi, lưu và cấp quyền có kiểm soát; nếu không cần công khai thì không xuất bản công khai.
- Không chứa token, khóa API bí mật hoặc thông tin nhạy cảm được hardcode trong bundle. **Tắt source map không che được bí mật đã nhúng trong mã frontend**.

## 7. Quan sát production mà không mở debugger

Không bật debug không có nghĩa là chấp nhận “mù” khi xảy ra lỗi. Hãy thiết kế **observability** (khả năng quan sát) như một năng lực sản phẩm có giới hạn quyền rõ ràng.

| Nhu cầu vận hành | Cách hỗ trợ trong production | Giới hạn an toàn |
| --- | --- | --- |
| Biết lỗi xảy ra ở request nào | Mã tương quan `requestId` hoặc trace ID trong phản hồi và log | Mã không chứa token hoặc thông tin riêng tư |
| Hiểu loại sự cố | Mã lỗi có cấu trúc, số lần lỗi, loại thành phần, thời điểm | Không trả stack trace hoặc cấu hình cho client |
| Tìm đường đi gây lỗi | Distributed tracing với sampling và thuộc tính được kiểm soát | Tránh ghi body/header nhạy cảm vào span |
| Xem hiệu năng | Metric latency, error rate, throughput, saturation | Không gắn thông tin cá nhân vào nhãn metric |
| Điều tra lỗi khó | Log có cấu trúc, mức chi tiết phù hợp, chỉ cấp quyền cho người cần | Lọc bí mật, quy định lưu giữ và kiểm tra truy cập |
| Xác định thay đổi gây lỗi | Liên kết lỗi với phiên bản triển khai và thời điểm phát hành | Không công khai thông tin nội bộ không cần thiết |

### Phản hồi lỗi công khai và nhật ký nội bộ là hai kênh khác nhau

Một mô hình tốt:

```mermaid
sequenceDiagram
    participant User as Client
    participant API as API production
    participant Logs as Log/tracing có kiểm soát
    participant Ops as Người vận hành được cấp quyền
    User->>API: Gửi yêu cầu
    API->>API: Gặp lỗi nội bộ
    API->>Logs: Ghi event + requestId + mã lỗi đã lọc
    API-->>User: HTTP 500 + mã lỗi + requestId
    Ops->>Logs: Tra cứu theo requestId với quyền phù hợp
```

Tại nguồn phát sinh log, nên xác định một **allowlist các trường được ghi**, hoặc áp dụng cơ chế redaction bảo đảm hiệu lực. Các mục như `Authorization`, cookie phiên, khóa bí mật, mật khẩu, số định danh và payload nhạy cảm cần được xử lý trước khi gửi tới nơi lưu trữ log. Lọc tại nguồn hữu ích vì bản ghi đã phát tán sang hệ thống log có thể khó thu hồi hoàn toàn.

Không nên đưa nguyên exception kèm mọi biến cục bộ vào log production theo mặc định. Stack trace có thể hữu ích với nhân sự được ủy quyền trong kênh riêng nhưng vẫn phải xét nội dung nhạy cảm, quyền đọc và thời gian lưu giữ.

## 8. Thiết kế hàng rào bảo vệ ở nhiều lớp

Một cấu hình `debug=false` trên ứng dụng rất dễ bị vô hiệu hóa bởi lỗi đóng gói hoặc triển khai. **Phòng vệ chiều sâu** yêu cầu nhiều điểm kiểm tra có vai trò bổ sung:

1. **Mã nguồn và cấu hình:** profile production mặc định tắt debug; lỗi cấu hình không hợp lệ khiến khởi động thất bại.
2. **Build:** tạo bản dựng cho production, loại bỏ gói hoặc công cụ phát triển không cần thiết; quản lý source map.
3. **CI:** kiểm tra cấu hình dự định triển khai; từ chối artifact/manifest có cờ debug, cổng inspector hoặc endpoint chẩn đoán trái chính sách.
4. **CD / chính sách hạ tầng:** giới hạn cổng container, security group, ingress, endpoint quản trị và quyền của tài khoản triển khai.
5. **Kiểm tra lúc khởi động:** xác nhận profile, cờ debug và các bất biến liên quan; từ chối trạng thái trái chính sách.
6. **Kiểm chứng sau triển khai:** dùng kiểm thử black-box trên đường truy cập thực tế và kiểm tra runtime/listener để bắt những khác biệt giữa ý định và thực trạng.
7. **Giám sát thay đổi:** phát hiện drift cấu hình, cổng mới, endpoint mới hoặc log bỗng chứa dữ liệu nhạy cảm.

### Ví dụ kiểm tra chính sách phát hành

Giả sử một lần triển khai production chứa:

```yaml
environment: production
app:
  debug: true
runtime:
  inspectorEnabled: false
```

Pipeline phải **chặn phát hành** vì `app.debug=true`, dù inspector đang tắt. Một lần triển khai khác có `app.debug=false` nhưng bật cổng inspector cũng phải bị chặn. Mỗi loại debug là một điều kiện riêng, có thể cần biện pháp kiểm tra riêng.

Không nên chỉ tìm chuỗi `debug: true` trong toàn repository rồi kết luận an toàn: có thể có tên cờ khác, tham số ở runtime, cấu hình được ghi đè khi khởi động hoặc cổng được mở bởi hạ tầng. Kiểm tra cần dựa vào cấu hình cuối cùng sẽ triển khai, danh sách điểm vào và cách tiến trình chạy thực tế.

## 9. Kiểm chứng: những test nào chứng minh production không bật debug?

### 9.1. Kiểm thử cấu hình

- **Case 1:** `DEPLOYMENT_PROFILE=production`, `APP_DEBUG=false` → ứng dụng có thể khởi động nếu các điều kiện còn lại hợp lệ.
- **Case 2:** `DEPLOYMENT_PROFILE=production`, `APP_DEBUG=true` → ứng dụng từ chối khởi động.
- **Case 3:** giá trị `APP_DEBUG` không hợp lệ → ứng dụng không tự hiểu thành bật debug.
- **Case 4:** thiếu profile hoặc profile lạ → cấu hình bị từ chối theo chính sách, không tự coi là development.
- **Case 5:** runtime được khởi chạy với tùy chọn debugger hoặc manifest mở cổng chẩn đoán không được phép → kiểm tra pipeline hoặc chính sách triển khai phát hiện và ngăn chặn.

### 9.2. Kiểm thử phản hồi từ đường mạng thật

Trên môi trường kiểm thử có cấu hình tương đương production, chủ động gây **lỗi kiểm soát được** qua endpoint dành cho kiểm thử, không gây hại tới người dùng thật. Xác minh:

- Phản hồi không chứa stack trace, câu lệnh truy vấn, đường dẫn máy chủ, token hoặc biến môi trường.
- Người dùng nhận mã lỗi, mã tương quan và thông điệp phù hợp với hợp đồng API.
- Một yêu cầu lỗi không làm bật lại giao diện debug hoặc endpoint hỗ trợ phát triển.
- Các mã 4xx do từ chối quyền không tiết lộ sự tồn tại của tài nguyên ngoài phạm vi nếu chính sách yêu cầu che giấu.

### 9.3. Kiểm tra điểm vào chẩn đoán

Đối chiếu danh sách cổng nghe, ingress, firewall, endpoint ứng dụng, health/metrics và tham số chạy của tiến trình. Truy cập từ góc nhìn của client ngoài phạm vi quản trị phải **không được phép** đi tới console hoặc debugger nội bộ. Không coi “khó đoán đường dẫn” là cơ chế bảo vệ.

### 9.4. Kiểm thử dữ liệu trong log

Dùng dữ liệu thử nghiệm có marker rõ ràng đại diện cho token hoặc thông tin nhạy cảm; phát sinh request và kiểm tra bản ghi tại từng nơi nhận log/trace. Xác minh các trường phải ẩn đã được xóa hoặc làm mờ theo chính sách. Không dùng bí mật thật trong bài kiểm thử.

### 9.5. Kiểm thử sự cố và thay đổi cấu hình

Thử tình huống thiếu cấu hình, service phụ thuộc lỗi, thay đổi log level, rollback triển khai và autoscaling tạo instance mới. Mục tiêu là tránh một instance khởi động bằng profile phát triển hoặc mở cổng chẩn đoán khi hệ thống đang phục hồi.

| Bằng chứng | Điều chứng minh | Điều chưa chứng minh |
| --- | --- | --- |
| File production có `debug: false` | Ý định cấu hình của một thành phần | Runtime, biến ghi đè và toàn bộ endpoint đều an toàn |
| Pipeline chặn cờ debug | Cơ chế kiểm soát trước phát hành có hoạt động | Không có thay đổi ngoài pipeline sau triển khai |
| Kiểm tra cổng và endpoint production | Điểm vào hiện có phù hợp chính sách tại thời điểm kiểm tra | Ứng dụng không có lỗ hổng phân quyền khác |
| Test lỗi không trả stack trace | Một hoặc một số đường lỗi đã được bảo vệ | Tất cả nhánh lỗi và service phụ thuộc đều giống nhau |
| Kiểm thử redaction ở log đích | Một luồng log không lưu marker thử nghiệm | Mọi dữ liệu nhạy cảm khác đều được lọc hoàn toàn |

**Kết luận kiểm thử phải dựa trên phạm vi bằng chứng.** Một test chạy thành công là tín hiệu tích cực, nhưng không thay thế việc rà soát mọi cách kích hoạt debug khi kiến trúc và môi trường thay đổi.

## 10. Khi cần điều tra sự cố production thì làm gì?

Có những sự cố chỉ xuất hiện dưới tải và dữ liệu thật. Nhu cầu điều tra là chính đáng, nhưng việc bật chế độ debug framework hoặc công bố debugger trên production thường tạo thêm rủi ro đúng lúc hệ thống đang bất ổn.

Thứ tự xử lý nên ưu tiên:

1. **Đối chiếu mã tương quan, log được lọc, metric và trace** để giới hạn chức năng, thời điểm và thành phần có lỗi.
2. **So sánh thay đổi gần nhất**: cấu hình, bản phát hành, hạ tầng, phụ thuộc và lưu lượng.
3. **Tái hiện ở môi trường cô lập** với phiên bản và cấu hình tương đương, dữ liệu thử nghiệm hoặc dữ liệu đã được xử lý phù hợp.
4. **Tăng mức quan sát một cách có giới hạn**, chẳng hạn sampling cho một luồng hoặc nhóm request, với điều kiện không ghi dữ liệu nhạy cảm và có cơ chế tự hết hạn.
5. **Áp dụng thao tác chẩn đoán đặc biệt khi thực sự cần**, qua quyền hạn, phê duyệt, phạm vi mạng và quy trình vận hành riêng; xem xét tác động hiệu năng và lưu giữ bằng chứng.

### Chế độ chẩn đoán khẩn cấp có được dùng không?

Một số hệ thống cho phép truy vết hoặc thu thập thông tin chuyên sâu theo chính sách ứng cứu sự cố. Điều đó **khác với bật công khai chế độ debug của framework**. Nếu có cơ chế chẩn đoán khẩn cấp, thiết kế nên bảo đảm:

- Chỉ người hoặc quy trình được ủy quyền có thể kích hoạt; thao tác được ghi nhận.
- Phạm vi giới hạn theo dịch vụ, yêu cầu và khoảng thời gian thực sự cần.
- Không làm lộ token, dữ liệu cá nhân hoặc chi tiết nội bộ ra phản hồi công khai.
- Không mở cổng debugger ra mạng công cộng; có kiểm soát mạng và danh tính phù hợp.
- Có thời gian hết hạn, trạng thái tắt lại và bước xác minh sau khi xử lý.
- Có người chịu trách nhiệm đánh giá tác động đến tính sẵn sàng và dữ liệu.

Nếu những điều kiện này chưa có, phương án an toàn là giữ debugger ở trạng thái tắt, thu thập bằng chứng bằng các kênh đã được thiết kế cho production.

## 11. Tình huống thực hành: một bản phát hành tưởng như đã an toàn

Một dịch vụ quản lý bài nộp có các thành phần:

- API Node.js nhận yêu cầu và trả lỗi JSON.
- Worker Java tạo báo cáo điểm và có endpoint quản trị.
- Nền tảng log tập trung nhận request log và exception.
- CI/CD chạy test rồi triển khai container lên production.

Nhóm phát triển xác nhận `APP_DEBUG=false` ở API. Trong buổi rà soát, phát hiện thêm:

1. Lệnh chạy tiến trình Node.js vẫn có tùy chọn inspector.
2. Endpoint quản trị của worker được proxy công khai để “dễ theo dõi”.
3. Bộ ghi log lưu toàn bộ header khi request thất bại.
4. Pipeline chỉ kiểm tra biến `APP_DEBUG`, không kiểm tra cổng hoặc cấu hình worker.

### Phân tích risk → principle → control

| Phát hiện | Rủi ro | Nguyên tắc | Biện pháp thiết kế cần làm |
| --- | --- | --- | --- |
| Inspector còn bật | Truy cập trái phép vào chức năng điều khiển tiến trình | Minimize attack surface, least privilege | Loại bỏ tham số inspector trên production; kiểm tra quy trình khởi chạy/cổng mạng |
| Endpoint quản trị công khai | Lộ thông tin chẩn đoán hoặc tác vụ quản trị ngoài quyền | Secure defaults, complete mediation | Chỉ mở endpoint thật sự cần; tách mạng quản trị, xác thực và phân quyền |
| Log toàn bộ header | Token/cookie có thể được lưu ngoài phạm vi xử lý nghiệp vụ | Least privilege, defense in depth | Chỉ ghi trường được phép; lọc bí mật ở nguồn; kiểm tra quyền đọc và thời gian lưu |
| Pipeline chỉ kiểm tra một cờ | Các đường debug khác vượt qua kiểm soát phát hành | Defense in depth, fail securely | Bổ sung chính sách cho manifest, runtime, endpoint và kiểm chứng sau triển khai |

**Quyết định kiến trúc:** áp dụng bộ chính sách production cho tất cả thành phần, không chỉ API. Bất kỳ bản phát hành nào vi phạm các điều kiện quan trọng phải bị chặn, đồng thời cần kiểm tra trên môi trường đã triển khai để phát hiện cấu hình cuối cùng khác dự kiến.

**Tiêu chí chấp nhận:** không có cổng debugger không được phép; endpoint quản trị không truy cập được từ bên ngoài; phản hồi lỗi không lộ thông tin nội bộ; log không lưu header nhạy cảm; CI/CD từ chối bản triển khai cố tình bật một trong các chức năng debug bị cấm.

## 12. Bài tập tự đánh giá

### Bài tập 1 — Tìm lỗ hổng trong cấu hình

Một ứng dụng production có:

```yaml
environment: production
application:
  debug: false
logging:
  level: TRACE
diagnostics:
  publicConsole: true
```

**Câu hỏi:** Có thể kết luận môi trường này an toàn chỉ vì `debug: false` không? Hãy xác định ít nhất hai rủi ro, nguyên tắc tương ứng và kiểm chứng cần bổ sung.

**Gợi ý:** `TRACE` không tự động đồng nghĩa với rò dữ liệu nhưng có thể tăng nguy cơ log payload/secret và gây tải. `publicConsole: true` là bề mặt quản trị cần loại bỏ hoặc cô lập. Phải kiểm tra chính sách ghi log, quyền truy cập console và các cổng/runtime thực tế. Không thể suy ra hiệu lực của một khóa YAML nếu không biết ứng dụng có thực thi nó hay không.

### Bài tập 2 — Thiết kế phản hồi lỗi an toàn

Một endpoint trả:

```json
{
  "error": "DatabaseError",
  "detail": "query failed on table student_grades",
  "stack": "Internal module / application path ..."
}
```

**Câu hỏi:** Hãy thiết kế phản hồi thích hợp cho client và xác định thông tin nào nên được gửi sang nền tảng quan sát có kiểm soát.

**Gợi ý:** Client nhận mã lỗi ổn định, thông điệp chung và request ID; nội bộ có thể ghi sự kiện kỹ thuật được lọc để tra cứu. Không trả stack trace, câu truy vấn hay đường dẫn nội bộ trực tiếp. Phân quyền và thời gian lưu giữ của dữ liệu quan sát cũng cần được thiết kế.

### Bài tập 3 — Chọn bằng chứng phát hành

Chính sách yêu cầu: “Không có debugger tương tác hoặc console debug công khai trên production”.

**Câu hỏi:** Viết ba kiểm chứng độc lập ở các lớp **build/CI**, **triển khai/hạ tầng** và **runtime sau triển khai**.

**Gợi ý:** CI kiểm tra tham số chạy và cấu hình cổng; hạ tầng chỉ cho phép cổng đã phê duyệt, không định tuyến console chẩn đoán; sau triển khai kiểm tra các listener/route thực tế từ góc nhìn phù hợp. Mỗi bước có bằng chứng và người chịu trách nhiệm.

## 13. Checklist triển khai và review production

- [ ] Profile production được khai báo rõ, không tự chuyển sang development khi thiếu cấu hình?
- [ ] Chế độ debug framework, auto-reload và debugger tương tác được tắt?
- [ ] Runtime không khởi chạy cùng inspector hoặc tùy chọn debug ngoài chính sách?
- [ ] Không công khai endpoint, console hoặc cổng chẩn đoán không cần thiết?
- [ ] Phản hồi lỗi công khai không chứa stack trace, cấu hình, token hay đường dẫn nội bộ?
- [ ] Log/trace/metric có chính sách lọc dữ liệu nhạy cảm, phân quyền và thời gian lưu giữ?
- [ ] Tệp build, source map và công cụ phát triển được phát hành theo chính sách dữ liệu?
- [ ] CI/CD chặn cấu hình debug trái chính sách và kiểm tra manifest cuối cùng?
- [ ] Có kiểm tra thực tế sau triển khai cho cổng, endpoint, lỗi HTTP và log?
- [ ] Có cơ chế giám sát drift cấu hình khi triển khai mới hoặc khôi phục sự cố?
- [ ] Có phương án chẩn đoán production được cấp quyền, giới hạn phạm vi và có thể tắt lại?
- [ ] Đã ghi nhận rủi ro còn lại và trách nhiệm duy trì các kiểm soát?

## 14. Điểm cần ghi nhớ

**Không bật debug trong production** là một quyết định **secure defaults** mang tính kiến trúc và vận hành, không đơn thuần là đặt `DEBUG=false`. Cần nhận diện đầy đủ chế độ debug của framework, debugger tương tác, endpoint chẩn đoán, log quá chi tiết và artifact phát triển; đánh giá dữ liệu nào có thể đi qua ranh giới tin cậy; áp dụng đặc quyền tối thiểu và giảm bề mặt tấn công; thiết kế phản hồi lỗi an toàn; kiểm soát cấu hình từ build đến runtime. Khi hệ thống cần điều tra sự cố, hãy dùng khả năng quan sát được thiết kế có kiểm soát và ghi nhận bằng chứng kiểm chứng, thay vì mặc định mở công cụ debug cho lưu lượng production.
