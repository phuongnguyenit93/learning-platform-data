# Phân biệt API key, application key và client token

Một Agent gửi metrics, một script quản lý monitor và một trang web gửi dữ liệu trải nghiệm người dùng đều có thể kết nối tới Datadog. Ba luồng này không có cùng nhu cầu xác thực. Nếu dùng nhầm loại key, kết nối có thể thất bại; nếu đặt một secret dành cho máy chủ vào mã frontend, phạm vi ảnh hưởng có thể vượt xa mục đích thu thập ban đầu.

Trong module Datadog, metrics, logs và APM traces cần được gửi tới đúng organization; các thao tác truy vấn hoặc quản lý cần quyền phù hợp; dữ liệu phía người dùng cần cơ chế dành cho môi trường không giữ được bí mật. Bài học giải thích ba khái niệm thường gặp: **API key**, **application key** và **client token**.

Mọi giá trị trong ví dụ đều là placeholder. Không sử dụng key thật trong bài tập, tài liệu hoặc đoạn mã được chia sẻ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn loại thông tin xác thực theo luồng kết nối và nơi mã chạy.
- Giải thích vì sao application key không thay thế API key trong những API yêu cầu cả hai.
- Phân biệt application key với mã định danh của một ứng dụng RUM.
- Nhận diện lý do client token có thể xuất hiện ở frontend nhưng vẫn cần được quản lý.
- Thiết kế việc lưu trữ, phân quyền, kiểm tra và thay key có kiểm soát.
- Phân biệt lỗi xác thực, lỗi quyền, sai site và sai cấu hình thu thập.

Bạn nên hiểu khái niệm HTTP header, biến môi trường và khác biệt giữa backend với frontend. Không cần tạo key thật để hoàn thành bài.

## 2. Bắt đầu từ luồng kết nối

Trước khi hỏi “cần key nào?”, hãy trả lời ba câu:

1. Thành phần nào thực sự kết nối tới Datadog?
2. Nó cần gửi dữ liệu, đọc dữ liệu hay quản lý cấu hình?
3. Thành phần đó có khả năng giữ bí mật không?

Ví dụ:

```text
Agent trên máy chủ → gửi telemetry → có thể nhận secret được quản lý.

Script vận hành → đọc hoặc quản lý qua API → cần xác thực và quyền API.

JavaScript trên trình duyệt → gửi dữ liệu client → không thể giấu secret khỏi người dùng.
```

Không suy luận loại key chỉ từ tên ứng dụng. Một hệ thống có frontend, backend và Agent có thể sử dụng các cơ chế khác nhau ở từng chặng.

## 3. Bảng phân biệt ba loại

| Thuộc tính | API key | Application key | Client token |
| --- | --- | --- | --- |
| Vai trò thường gặp | Xác thực organization trong thu thập dữ liệu và các API yêu cầu API key | Cấp ngữ cảnh quyền cho các thao tác API yêu cầu application key | Cho phép các SDK hoặc luồng client được hỗ trợ gửi dữ liệu |
| Nơi sử dụng điển hình | Agent, bộ chuyển tiếp, backend, công cụ vận hành | Script hoặc dịch vụ tự động hóa ở môi trường máy chủ | Trình duyệt, ứng dụng client hoặc integration phù hợp |
| Có cần giữ bí mật không? | Có | Có | Được thiết kế để có thể xuất hiện trong client theo hướng dẫn sản phẩm |
| Có phải quyền quản trị tổng quát không? | Không nên diễn giải như vậy; chức năng phụ thuộc endpoint và cấu hình | Quyền phụ thuộc chủ thể, scope và quyền liên quan | Không phải thông tin xác thực cho API quản lý |
| Có thể dùng thay hai loại còn lại không? | Không | Không | Không |

Bảng mô tả vai trò phổ biến, không thay thế yêu cầu xác thực của từng endpoint. Một số luồng có cơ chế xác thực khác; cần theo đúng hướng dẫn của API hoặc SDK đang dùng.

## 4. API key: xác thực cho organization và luồng được hỗ trợ

API key gắn với organization Datadog. Trong nhiều mô hình thu thập, Agent hoặc bộ chuyển tiếp sử dụng API key để gửi telemetry tới Datadog.

```mermaid
flowchart LR
    A[Ứng dụng và hạ tầng] --> B[Agent hoặc bộ chuyển tiếp]
    S[Secret được quản lý: API key] --> B
    B --> C[Endpoint tiếp nhận của site phù hợp]
    C --> D[Organization đích]
```

Ứng dụng có thể gửi dữ liệu tới Agent cục bộ mà không trực tiếp giữ API key của organization. Cần xác định đường đi thực tế để biết thành phần nào phải nhận secret.

### API key không đồng nghĩa quyền thao tác mọi API

Nhiều thao tác API cần thêm application key hoặc cơ chế xác thực khác. Một API key được chấp nhận cho việc gửi dữ liệu chưa chứng minh nó đủ điều kiện để đọc dashboard hoặc sửa monitor.

Ngược lại, một lỗi trên API quản lý không chứng minh Agent không thể gửi dữ liệu. Hai luồng có thể sử dụng endpoint và yêu cầu quyền khác nhau.

### Gắn API key với mục đích vận hành

Trong quản trị nội bộ, nên biết mỗi key được dùng cho luồng nào, ai chịu trách nhiệm và những workload nào đang phụ thuộc vào nó. Tên tham chiếu rõ ràng giúp thay key và xử lý sự cố.

Ví dụ tên tham chiếu secret, không phải key thật:

```text
observability/production/datadog/collector-api-key
observability/staging/datadog/collector-api-key
```

Cách chia key phải phù hợp với mô hình quản trị của organization. Không cần tạo một key cho mọi instance nếu điều đó làm việc quản lý khó hơn mà không có giá trị tương ứng; cũng không nên dùng chung tùy tiện cho những phạm vi có yêu cầu thay key và trách nhiệm khác nhau.

## 5. Application key: quyền cho thao tác API

Application key được dùng với những API yêu cầu loại key này. Trong nhiều request API, application key được cung cấp cùng API key: API key liên quan organization, còn application key liên quan chủ thể và phạm vi quyền của thao tác.

Tên “application key” dễ gây hiểu lầm. Nó không có nghĩa đây là key phải gắn vào mọi ứng dụng mà bạn muốn theo dõi. Cài APM cho một dịch vụ không đồng nghĩa phải nhúng application key vào mã dịch vụ.

### Chủ thể sở hữu và scope

Application key có thể được quản trị gắn với người dùng hoặc service account theo mô hình sử dụng. Quyền hiệu lực liên quan đến quyền của chủ thể và scope được cấp cho key.

Nếu script chỉ cần đọc một loại tài nguyên, hãy cấp phạm vi cần thiết cho việc đọc đó thay vì mở rộng sang quyền sửa hoặc xóa. Việc có scope phù hợp không loại bỏ yêu cầu chủ thể phải có quyền tương ứng.

Với tự động hóa dài hạn, cần thiết kế quyền sở hữu ổn định. Một script phụ thuộc application key cá nhân có thể bị ảnh hưởng khi quyền hoặc trạng thái tài khoản thay đổi. Không nên xem key của một nhân sự là nền tảng quản trị mặc định cho toàn bộ tự động hóa của nhóm.

### Minh họa request dùng hai header

Một số API Datadog sử dụng các header như sau:

```http
GET /api/v1/monitor HTTP/1.1
Host: api.datadoghq.eu
DD-API-KEY: <api-key-duoc-quan-ly>
DD-APPLICATION-KEY: <application-key-co-quyen-doc-phu-hop>
```

Đây là ví dụ hình dạng request, không phải lệnh cần chạy và không chứa key thật. Host minh họa thuộc site EU; chỉ sử dụng khi organization đích thực sự thuộc site đó. Thao tác đọc monitor còn phải đáp ứng yêu cầu quyền của endpoint.

Không dùng client token ở vị trí application key. Cũng không cho rằng một endpoint chỉ cần API key nếu endpoint đó yêu cầu cả hai.

## 6. Client token: dành cho luồng client được hỗ trợ

Mã chạy trên trình duyệt không giữ được bí mật theo cùng cách backend giữ secret. Người dùng có thể xem bundle JavaScript, request mạng và nhiều giá trị cấu hình được chuyển tới client.

Client token được thiết kế cho những luồng thu thập phía client được Datadog hỗ trợ, chẳng hạn các SDK quan sát ứng dụng phía người dùng. Nó cho phép gửi loại dữ liệu phù hợp mà không cần đưa API key hoặc application key bí mật vào ứng dụng client.

### Có thể xuất hiện ở client không có nghĩa không cần quản lý

Client token không cấp quyền đọc hoặc quản lý organization như một thông tin xác thực cho API quản trị. Tuy vậy, việc sử dụng token sai mục đích có thể liên quan đến dữ liệu gửi không mong muốn, nhiễu phân tích hoặc khối lượng thu thập tăng.

Cần biết token đang dùng cho ứng dụng nào, ai phụ trách và thay thế bằng cách nào nếu cần. Sử dụng các cơ chế kiểm soát mà sản phẩm và mô hình triển khai hỗ trợ; không mặc nhiên coi một tùy chọn kiểm soát là hàng rào chống mọi kiểu lạm dụng.

### Client token khác API key và application key

Không dùng API key hoặc application key để “sửa nhanh” khi SDK frontend không gửi dữ liệu. Trước hết kiểm tra đúng loại SDK, organization, site, token, cấu hình ứng dụng và đường mạng.

Cũng không dùng client token để gọi API liệt kê monitor hoặc quản lý dashboard. Đó là một luồng có mục đích và yêu cầu quyền khác.

## 7. Application key khác RUM application ID

Trong cấu hình Real User Monitoring, bạn có thể gặp cả `clientToken` và `applicationId`. Giá trị `applicationId` nhận diện ứng dụng RUM; nó không phải application key dùng để cấp quyền gọi API quản lý.

Ví dụ cấu hình dữ liệu minh họa:

```javascript
const browserObservationConfig = {
  applicationId: '<rum-application-id>',
  clientToken: '<client-token>',
  site: 'datadoghq.eu',
  service: 'storefront-web',
  env: 'staging',
  version: 'web-2.4.0'
};
```

Đoạn trên chỉ minh họa các giá trị cấu hình thường gặp, không phải hướng dẫn tích hợp SDK hoàn chỉnh. Cách khởi tạo và các tùy chọn cần dùng phụ thuộc SDK cụ thể.

Điểm cần nhớ:

```text
applicationId: mã định danh ứng dụng RUM.
application key: thông tin bí mật cho các thao tác API yêu cầu nó.
clientToken: token cho luồng thu thập client được hỗ trợ.
```

Nếu một application key bí mật đã được điền vào cấu hình frontend và phát hành, cần xử lý như một secret có thể đã lộ. Việc sửa tên biến mà không thay hoặc thu hồi key không giải quyết được rủi ro của giá trị đã phát tán.

## 8. Chọn loại key theo tình huống

| Tình huống | Lựa chọn cần xem xét | Điều phải xác nhận |
| --- | --- | --- |
| Agent gửi metrics hoặc telemetry của organization | API key cho luồng thu thập tương ứng | Organization, site, cấu hình có hiệu lực |
| Backend gửi dữ liệu trực tiếp qua API được hỗ trợ | Cơ chế xác thực của endpoint, thường có API key | Loại dữ liệu, endpoint, cách bảo vệ secret |
| Script đọc monitor | API key và application key theo yêu cầu API | Quyền đọc, scope, chủ thể sở hữu, site |
| Công cụ tự động hóa sửa cấu hình | Thông tin xác thực và quyền của API cụ thể | Quyền tối thiểu, phạm vi tài nguyên, lưu vết thay đổi |
| SDK quan sát trong trình duyệt | Client token và các mã định danh theo SDK | Token, ứng dụng, site, dữ liệu được phép thu thập |
| Người dùng đăng nhập giao diện | Cơ chế đăng nhập của organization | Tài khoản, SSO hoặc cách xác thực được tổ chức áp dụng |

Key cho chương trình không thay thế quy trình đăng nhập của người dùng. Không yêu cầu người vận hành dán key vào một trang không thuộc luồng tích hợp đã được xác nhận.

### Quy tắc quyết định ngắn

```text
Mã chạy ở client không giữ được bí mật?
→ Dùng cơ chế client được sản phẩm hỗ trợ.

Thành phần gửi telemetry ở backend hoặc collector?
→ Kiểm tra xác thực cho luồng gửi, thường liên quan API key.

Chương trình đọc hoặc quản lý tài nguyên qua API?
→ Kiểm tra đầy đủ loại key, scope và quyền của endpoint.
```

Nếu vẫn chưa xác định được loại key, quay lại sơ đồ đường kết nối. Không chọn dựa trên việc tên key nghe giống tên ứng dụng.

## 9. Site, organization và key phải khớp nhau

Một key không phải giá trị dùng chung cho mọi site và organization. Khi cấu hình một kết nối, cần xác nhận đồng thời:

```text
Organization đích:
Site:
Endpoint và chức năng:
Loại thông tin xác thực:
Tham chiếu secret hoặc token:
Chủ thể và quyền cần thiết:
Thành phần thực sự sử dụng:
```

Các trường `env`, `service` và `version` giúp mô tả dữ liệu. Chúng không chuyển dữ liệu sang organization khác và không cấp thêm quyền API.

Một API key hợp lệ của organization A có thể là key sai đối với dự án cần gửi vào organization B. Nếu hai organization cùng site, một phép kiểm tra key đơn lẻ có thể không phát hiện được nhầm lẫn về đích nghiệp vụ. Cần quản lý nguồn cấp key và đối chiếu nơi dữ liệu thực sự xuất hiện.

## 10. Giữ bí mật đúng nơi

### Backend và công cụ vận hành

API key và application key nên được cấp qua hệ thống quản lý secret hoặc cơ chế triển khai có kiểm soát phù hợp. Hạn chế quyền đọc secret, không ghi vào repository và không đưa vào thông báo lỗi.

Biến môi trường là một cách truyền giá trị cho tiến trình, không phải bằng chứng rằng secret đã được bảo vệ đầy đủ. Quyền đọc cấu hình tiến trình, log triển khai và công cụ chẩn đoán vẫn cần được xem xét.

Khi kiểm tra lỗi, tránh in:

- Header chứa key.
- URL hoặc tham số có chứa secret.
- Toàn bộ đối tượng cấu hình có thông tin xác thực.
- Nội dung secret được trích từ hệ thống quản lý bí mật.

Ưu tiên ghi tên tham chiếu, loại key, hostname đích, thời gian và loại lỗi đã được che dữ liệu nhạy cảm.

### Frontend và quá trình build

Nếu một biến được đóng gói vào JavaScript gửi tới trình duyệt, giá trị đó có thể được người dùng đọc. Việc đặt tên biến có chữ `SECRET`, lưu giá trị trong file môi trường hoặc làm rối mã không biến nó thành bí mật ở client.

Vì vậy, không đưa API key và application key vào bundle frontend. Chỉ chuyển các giá trị mà SDK client được thiết kế để sử dụng và dữ liệu cấu hình được phép công khai theo mô hình sản phẩm.

### Proxy không tự giải quyết mọi vấn đề

Nếu backend đứng giữa client và Datadog, backend có thể giữ secret thay cho client. Tuy nhiên, endpoint trung gian phải có xác thực, giới hạn chức năng và kiểm soát lưu lượng phù hợp với thiết kế.

Một proxy cho phép bất kỳ ai gửi request tùy ý bằng key phía máy chủ có thể trở thành cổng sử dụng trái phép key đó. Việc giấu key khỏi bundle chưa đủ để đảm bảo luồng kết nối an toàn.

## 11. Quản lý vòng đời và thay key

Một key cần có chủ sở hữu vận hành, mục đích, nguồn lưu, danh sách nơi sử dụng và kế hoạch thay thế. Giá trị bí mật không nên là thông tin duy nhất giúp nhận diện nó.

### Quy trình thay key có kiểm soát

1. Xác định đầy đủ workload hoặc script đang phụ thuộc key cũ.
2. Tạo thông tin xác thực thay thế ở đúng organization, với quyền phù hợp.
3. Cập nhật nguồn secret và triển khai tới các thành phần sử dụng.
4. Kiểm tra thành phần đã nhận cấu hình mới và luồng dữ liệu hoặc API hoạt động đúng.
5. Theo dõi lỗi xác thực, khoảng trống dữ liệu và tác động tới cảnh báo.
6. Thu hồi key cũ khi đã đáp ứng điều kiện chuyển đổi, hoặc theo quy trình ứng phó khẩn cấp nếu key bị lộ.
7. Cập nhật thông tin quản trị và những nơi còn tham chiếu key cũ.

Không giả định rằng sửa giá trị trong hệ thống secret làm mọi tiến trình đang chạy nhận ngay giá trị mới. Một số thành phần cần đọc lại cấu hình hoặc được triển khai lại theo cơ chế của chúng.

### Khi nghi ngờ secret đã lộ

API key hoặc application key xuất hiện trong bundle công khai, repository, log hoặc ticket cần được xử lý theo quy trình sự cố của tổ chức. Các hành động có thể gồm thay hoặc thu hồi key, kiểm tra nơi sử dụng, đánh giá hoạt động liên quan và sửa đường làm lộ.

Chỉ xóa dòng key khỏi phiên bản mã mới không bảo đảm các bản sao, lịch sử hoặc artefact cũ đã biến mất. Trọng tâm là làm cho giá trị bị lộ không còn dùng được và giảm khả năng tái diễn.

Với client token, cần đánh giá tình huống theo chức năng và khả năng lạm dụng của luồng client. Không áp dụng máy móc cùng một mức ảnh hưởng như application key quản trị, nhưng cũng không bỏ qua dữ liệu gửi bất thường hoặc chi phí tăng.

## 12. Kiểm tra lỗi theo từng lớp

| Hiện tượng | Câu hỏi nên kiểm tra | Điều không nên kết luận vội |
| --- | --- | --- |
| Agent không gửi dữ liệu | API key có đúng organization, site và tiến trình nhận secret không? | Mọi loại dữ liệu đều dùng cùng một cấu hình |
| API trả lỗi xác thực | Có đúng loại key, header, site và giá trị đang có hiệu lực không? | Chỉ cần cấp thêm quyền là sẽ sửa được |
| API từ chối thao tác | Chủ thể và application key có quyền, scope cần thiết không? | API key chắc chắn không hợp lệ |
| SDK frontend không gửi dữ liệu | Client token, application ID nếu cần, site và cấu hình SDK có khớp không? | Phải thay bằng application key |
| Kiểm tra key thành công nhưng không thấy dữ liệu | Thành phần gửi có dùng đúng key và dữ liệu vào đúng organization không? | Xác thực thành công đồng nghĩa toàn pipeline thành công |
| Lỗi sau thay đổi tài khoản | Automation phụ thuộc chủ thể hoặc quyền nào? | Mọi key có cùng vòng đời với tài khoản cá nhân |

Khi phân tích phản hồi HTTP, đọc nội dung lỗi và yêu cầu của endpoint. Không dùng một mã trạng thái duy nhất như kết luận cho mọi nguyên nhân; proxy, quyền và cấu hình request đều có thể ảnh hưởng.

Không gửi key tới một hostname chưa được xác nhận chỉ để thử kết nối. Chọn đúng đích trước, rồi kiểm tra mạng, xác thực, quyền và kết quả theo thứ tự.

## 13. Tình huống hoàn chỉnh: một cửa hàng có ba luồng Datadog

Hệ thống gồm `storefront-web`, `order-api`, Agent trên hạ tầng và một công cụ tự động hóa monitor.

### Luồng A: Agent gửi telemetry

Agent nhận API key qua cơ chế secret của môi trường triển khai. Nó gửi dữ liệu tới endpoint của site tương ứng với organization đích. Các tag như `env`, `service`, `version` mô tả nguồn dữ liệu.

Không cần đưa application key của công cụ quản lý monitor cho Agent chỉ vì cả hai cùng sử dụng Datadog.

### Luồng B: frontend gửi dữ liệu trải nghiệm

SDK client dùng client token và các mã định danh ứng dụng theo yêu cầu. Cấu hình chứa tên dịch vụ frontend, môi trường và phiên bản frontend.

Không đưa API key của Agent hoặc application key tự động hóa vào mã web. Cũng không gửi dữ liệu biểu mẫu nhạy cảm chỉ vì SDK đã được tích hợp.

### Luồng C: tự động hóa quản lý monitor

Công cụ vận hành dùng thông tin xác thực theo yêu cầu API, gắn với chủ thể và quyền phù hợp. Nếu chỉ cần đọc, cấp quyền đọc cần thiết; nếu cần sửa, quyền sửa phải được thiết kế theo phạm vi công việc.

Công cụ có nguồn secret và vòng đời riêng để việc thay key không vô tình làm gián đoạn thu thập của Agent.

| Luồng | Loại cần tập trung quản lý | Bằng chứng kiểm tra |
| --- | --- | --- |
| Agent | API key | Dữ liệu xuất hiện đúng organization và nguồn |
| Frontend | Client token, application ID khi SDK yêu cầu | Dữ liệu client đúng ứng dụng, môi trường và cấu hình thu thập |
| Tự động hóa API | API key, application key hoặc cơ chế theo endpoint | Thao tác đúng quyền, đúng tài nguyên và đúng site |

Kiểm tra thành công một luồng không thay thế việc kiểm tra hai luồng còn lại.

## 14. Bài tập thực hành tư duy

Đọc các cấu hình giả định và xác định vấn đề:

1. Một developer điền application key vào trường `applicationId` của cấu hình RUM rồi build frontend.
2. Một script chỉ đọc monitor nhưng dùng application key có nhiều quyền thay đổi không cần thiết.
3. Agent đã thay secret trong hệ thống quản lý bí mật nhưng tiến trình vẫn gửi bằng key cũ.
4. Client token được dùng trong header của một API quản lý dashboard.
5. API key hợp lệ nhưng thuộc organization của phòng lab thay vì production.

Với mỗi trường hợp, nêu:

- Loại nhầm lẫn đang xảy ra.
- Hậu quả có thể có đối với chức năng, quyền hoặc dữ liệu.
- Bằng chứng cần xem mà không làm lộ key.
- Cách sửa và điều kiện xác nhận sau khi sửa.

Bài làm đạt yêu cầu khi trường hợp 1 được nhận diện là vừa sai loại giá trị vừa có khả năng làm lộ secret; trường hợp 3 yêu cầu kiểm tra cấu hình có hiệu lực; và trường hợp 5 không được coi là đúng chỉ vì API key vượt qua phép kiểm tra hợp lệ.

## 15. Tự kiểm tra

1. Vì sao cùng một hệ thống có thể cần nhiều loại thông tin xác thực Datadog?
2. API key và application key bổ sung vai trò cho nhau như thế nào trong một API yêu cầu cả hai?
3. Vì sao application key không phải RUM application ID?
4. Client token có thể xuất hiện ở frontend nhưng vẫn cần quản lý ở những khía cạnh nào?
5. Scope của application key liên quan thế nào đến quyền của chủ thể sở hữu?
6. Vì sao biến môi trường frontend không phải nơi giấu API key?
7. Sau khi thay secret, cần kiểm tra gì để biết tiến trình thật sự dùng giá trị mới?
8. Vì sao key hợp lệ chưa đủ để chứng minh dữ liệu đang vào đúng organization của dự án?

Hãy trả lời theo luồng kết nối, nơi mã chạy và quyền cần thực hiện. Ba yếu tố đó giúp chọn đúng loại thông tin xác thực và giữ phạm vi sử dụng rõ ràng.
