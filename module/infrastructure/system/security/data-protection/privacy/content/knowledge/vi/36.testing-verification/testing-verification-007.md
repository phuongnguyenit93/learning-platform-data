# Kiểm thử tích hợp bên thứ ba

> **Chương:** Kiểm thử và xác minh  
> **Bối cảnh mô-đun:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao tích hợp bên thứ ba phải được kiểm thử riêng về privacy?

Ứng dụng hiếm khi tự xử lý mọi dữ liệu. Một website có thể gửi sự kiện đến nền tảng analytics; ứng dụng di động dùng SDK crash reporting; hệ thống bán hàng kết nối nhà cung cấp thanh toán, giao vận hoặc chăm sóc khách hàng. Những thành phần này tạo ra **ranh giới tin cậy mới**: dữ liệu vượt ra khỏi ứng dụng và phạm vi kiểm soát trực tiếp của tổ chức.

Ví dụ, đội phát triển muốn biết tỷ lệ lỗi thanh toán nên tích hợp công cụ quan sát. API nghiệp vụ chỉ gửi mã lỗi, nhưng SDK được cấu hình mặc định tự thu thập toàn bộ URL, request body và một số header. Kết quả là token phiên, địa chỉ giao hàng hoặc thông tin thanh toán có thể đi đến nhà cung cấp giám sát, dù chức năng analytics không cần chúng.

**Kiểm thử tích hợp bên thứ ba về quyền riêng tư** là quá trình kiểm tra rằng dữ liệu thực sự thu thập, truyền, sử dụng, lưu, chia sẻ và xóa qua tích hợp **phù hợp với mục đích được phép và các giới hạn đã thiết kế**. Không chỉ kiểm tra API trả HTTP 200 hoặc SDK hoạt động; phải kiểm tra cả những hành vi **không được phép xảy ra**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập danh mục và sơ đồ luồng dữ liệu giữa hệ thống nội bộ với SDK, API, webhook, proxy và nhà cung cấp.
2. Phân biệt kiểm thử chức năng, kiểm thử bảo mật và xác minh privacy khi tích hợp.
3. Xác định những trường dữ liệu cần gửi, trường tuyệt đối không nên gửi và phạm vi quyền/đồng ý liên quan.
4. Thiết kế test cho thu thập trước khi đồng ý, từ chối, rút lại, thay đổi mục đích và lỗi tích hợp.
5. Kiểm tra logging, quyền truy cập, lưu giữ, xóa, yêu cầu của chủ thể dữ liệu và tình huống chia sẻ tiếp.
6. Thu thập bằng chứng có thể kiểm toán mà không sao chép thêm dữ liệu cá nhân thật.

## 2. Hiểu đúng phạm vi của “bên thứ ba”

Trong thực tế kỹ thuật, “bên thứ ba” thường chỉ thành phần hoặc đơn vị ngoài đội trực tiếp phát triển sản phẩm. Tuy nhiên, khái niệm pháp lý về **bên kiểm soát dữ liệu**, **bên xử lý dữ liệu**, **bên kiểm soát chung** và **bên thứ ba** có thể khác nhau theo pháp luật và thỏa thuận áp dụng. Không nên suy rằng mọi nhà cung cấp SDK đều có cùng vai trò hoặc cùng nghĩa vụ.

| Loại tích hợp | Ví dụ | Điểm phải xác minh |
| --- | --- | --- |
| **SDK trong ứng dụng** | Crash reporting, analytics, đo hiệu năng, quảng cáo | SDK có tự thu thập khi khởi tạo, truy cập định danh/thiết bị, gửi dữ liệu trước lựa chọn không? |
| **Script/tag trong trình duyệt** | Pixel, công cụ A/B test, widget hỗ trợ | Có cookie, local storage, fingerprinting, request sang miền ngoài, đọc dữ liệu biểu mẫu không? |
| **API gọi từ backend** | Thanh toán, giao hàng, xác minh thông tin | Payload có đúng trường tối thiểu, đúng mục đích, đúng người nhận và được bảo vệ không? |
| **Webhook/callback** | Nhà cung cấp gửi trạng thái giao dịch hoặc sự kiện cập nhật | Ai có thể gửi, payload có vượt phạm vi, dữ liệu có bị ghi lại hoặc xử lý trùng không? |
| **Hệ thống nhận sự kiện qua queue** | Đồng bộ CRM, marketing, data pipeline | Event bị retry, giữ trong dead-letter queue, gửi sau khi người dùng rút lại quyền không? |
| **Nhà cung cấp lưu trữ/xử lý** | Cloud storage, search index, eKYC, dịch vụ AI | Dữ liệu còn ở cache, log, bản sao, khu vực xử lý hoặc nhà thầu phụ nào? |
| **Công cụ hỗ trợ vận hành** | Ticket, observability, SIEM, email/SMS | Nhân viên/nhà cung cấp có thấy nội dung riêng tư không cần thiết không? |

### 2.1. Kiểm thử privacy không đồng nghĩa kiểm thử bảo mật

Một kết nối có TLS, token hợp lệ và máy chủ bảo mật vẫn có thể **vi phạm giới hạn mục đích** nếu gửi toàn bộ hồ sơ người dùng cho nhà cung cấp chỉ cần mã giao dịch. Ngược lại, gửi đúng trường dữ liệu nhưng qua kênh không an toàn cũng không đạt yêu cầu bảo vệ.

Ba nhóm câu hỏi cần được kiểm tra đồng thời:

- **Chức năng:** Tích hợp có thực hiện đúng tác vụ, xử lý lỗi và phục hồi không?
- **Security:** Có xác thực, phân quyền, bảo vệ đường truyền, quản lý secret và kiểm tra tính toàn vẹn không?
- **Privacy:** Dữ liệu nào được gửi, vì mục đích gì, trên cơ sở và lựa chọn nào, đến ai, giữ bao lâu và quyền của người liên quan được thực hiện thế nào?

### 2.2. Một SDK có thể là nguồn thu thập chủ động

Không được giả định SDK chỉ truyền những trường mà ứng dụng chủ động gọi `track()`. Một số cấu hình có thể thu thêm địa chỉ IP, user agent, ID thiết bị, URL, breadcrumbs, exception, thông tin màn hình hoặc request body. Vì vậy **cần quan sát traffic thực tế và cấu hình SDK**, không chỉ đọc code gọi API.

## 3. Tiền đề: kiểm kê và phân loại luồng dữ liệu

Trước khi viết test, nhóm tích hợp cần biết chính xác **tổ chức chia sẻ gì với ai và vì sao**. Nếu chưa có danh mục, nguy cơ bỏ sót luồng ngầm như server-side forwarding hoặc tag tự động rất cao.

### 3.1. Mẫu danh mục tích hợp

| Thuộc tính | Ví dụ mô phỏng | Ý nghĩa trong kiểm thử |
| --- | --- | --- |
| Tích hợp | Payment Provider A | Xác định chủ sở hữu và phạm vi test. |
| Mục đích | Tạo yêu cầu thanh toán cho đơn cụ thể | Giới hạn trường được phép gửi. |
| Đường truyền | Backend → API, webhook → backend | Có hai chiều cần kiểm tra. |
| Loại dữ liệu | Mã giao dịch, số tiền, trạng thái | So sánh với schema thực tế; không tự thêm email/địa chỉ. |
| Dữ liệu bị cấm gửi | Mật khẩu, session token, hồ sơ sức khỏe | Viết test âm tính/allowlist. |
| Điều kiện xử lý | Hoạt động giao dịch với căn cứ phù hợp | Phân biệt với analytics/marketing tùy chọn. |
| Bên nhận | Endpoint đã được phê duyệt và nhà thầu phụ liên quan | Kiểm tra miền đích, khu vực, việc chuyển tiếp. |
| Giữ/xóa | Theo chính sách giao dịch và nghĩa vụ áp dụng | Kiểm tra retention, xóa, quyền truy xuất. |
| Chủ sở hữu | Payment team + privacy/security | Xác định người xử lý kết quả test. |
| Phiên bản | API v2, SDK x.y | Gắn bằng chứng với phiên bản cụ thể. |

Các giá trị và tên trong bảng chỉ là **minh họa**, không thể dùng làm kết luận pháp lý hay thời hạn lưu áp dụng mặc định.

### 3.2. Vẽ luồng dữ liệu và ranh giới tin cậy

```mermaid
flowchart LR
    U[Người dùng] --> W[Web / Mobile]
    W -->|API có kiểm soát| B[Backend]
    W -->|SDK / Tag tùy chọn| S[Nhà cung cấp SDK]
    B -->|Payload tối thiểu| P[API nhà cung cấp]
    P -->|Webhook| R[Webhook receiver]
    R --> Q[Queue / Worker]
    Q --> D[(Kho dữ liệu nội bộ)]
    B --> L[Log / Tracing]
    S --> V[Hệ thống nhà cung cấp]
    P --> V
    X[Chính sách mục đích / quyền] -.-> W
    X -.-> B
    X -.-> Q
```

Sơ đồ buộc đặt câu hỏi cho **mỗi mũi tên**: Ai gửi? Trường nào? Có định danh hay dữ liệu nhạy cảm không? Bên nhận có thể giữ hoặc chuyển tiếp? Có điều kiện lựa chọn/đồng ý trước? Log và queue có tạo bản sao?

Một trong những rủi ro phổ biến là chỉ kiểm tra nhánh `Web → SDK` mà bỏ qua `Backend → API quảng cáo`, hoặc chỉ kiểm tra lời gọi API ban đầu nhưng không kiểm tra webhook trả về chứa thêm dữ liệu cá nhân.

## 4. Xây dựng tiêu chí chấp nhận về quyền riêng tư

Một test không thể đánh giá đúng/sai nếu không có **tiêu chí kiểm chứng**. Các tiêu chí phải xuất phát từ mục đích xử lý, bản kiểm kê dữ liệu, thiết kế sản phẩm, chính sách và nghĩa vụ áp dụng — không chỉ từ khả năng SDK hỗ trợ.

| Nhóm kiểm soát | Tiêu chí chấp nhận mẫu |
| --- | --- |
| **Mục đích** | Mỗi tích hợp gắn với một hoặc nhiều mục đích được phê duyệt; không dùng dữ liệu cho mục đích mới khi chưa đánh giá. |
| **Tối thiểu hóa** | Payload chỉ chứa trường trong allowlist; không tự động gửi request/response body, token hoặc nội dung nhạy cảm. |
| **Lựa chọn/đồng ý** | Những hoạt động cần đồng ý trước không phát sinh request hoặc định danh trước khi có trạng thái hợp lệ. |
| **Rút lại/thay đổi** | Dừng event mới cho mục đích bị rút lại, kể cả queue và server-side; xử lý dữ liệu cũ theo nghĩa vụ. |
| **Bảo vệ dữ liệu** | Chỉ endpoint được phê duyệt, TLS, xác thực, phân quyền, quản lý secret, log an toàn. |
| **Chia sẻ** | Trường, bên nhận và khu vực xử lý phù hợp phạm vi đã đánh giá; luồng chuyển tiếp được kiểm soát. |
| **Lưu giữ/xóa** | Có hạn lưu, đầu mối và bằng chứng về khả năng đáp ứng yêu cầu xóa/hạn chế khi áp dụng. |
| **Quyền của chủ thể** | Có thể tìm dữ liệu liên quan và điều phối yêu cầu hợp lệ đến nhà cung cấp. |
| **Quan sát/kiểm toán** | Có log sự kiện kỹ thuật đủ chẩn đoán nhưng không ghi nội dung cá nhân thô ngoài nhu cầu. |
| **Thay đổi nhà cung cấp** | Khi SDK, endpoint, mục đích hoặc schema đổi, đánh giá và kiểm thử lại các luồng liên quan. |

**Không có một “bộ test GDPR/PDPA” dùng chung cho mọi nơi.** Nghĩa vụ về đồng ý, thông báo, lưu giữ, chuyển dữ liệu và vai trò các bên tùy hệ thống pháp luật, mục đích và loại dữ liệu. Nhóm privacy/pháp lý phải xác nhận tiêu chí phù hợp trước khi dùng làm điều kiện phát hành.

### 4.1. Kiểm thử điều đã cam kết với người dùng

Nếu thông báo quyền riêng tư nói “chỉ dùng vị trí để gợi ý cửa hàng khi bạn bấm nút”, phải có test chứng minh không gửi vị trí ở thời điểm khác. Nếu chính sách nói dữ liệu chỉ chuyển cho nhà cung cấp giao hàng để thực hiện đơn, cần kiểm tra không có ID đó trong event marketing hoặc crash report.

## 5. Thiết kế dữ liệu kiểm thử an toàn

### 5.1. Không dùng dữ liệu cá nhân thật chỉ để test

Một lỗi thường gặp là xuất database production sang môi trường staging để thử tích hợp. Điều này tạo thêm kho dữ liệu thật, thường có bảo vệ yếu hơn, thêm tài khoản nhân viên truy cập và có thể truyền dữ liệu đến sandbox của nhà cung cấp.

Ưu tiên:

1. **Dữ liệu tổng hợp (synthetic):** Họ tên, email, địa chỉ, số tài khoản và trạng thái giao dịch giả không liên quan người thật.
2. **Mã sentinel:** Giá trị độc nhất chỉ dành cho kiểm thử để phát hiện vô tình gửi trường nhạy cảm, ví dụ `TEST_ONLY_FAKE_TOKEN_6E2D`.
3. **Môi trường sandbox:** Endpoint, khóa và tài khoản thử do nhà cung cấp cung cấp, được xác minh không dùng production.
4. **Dữ liệu đã được giảm chi tiết:** Nếu cần tái hiện dạng dữ liệu thật, phải có quy trình phê duyệt và đảm bảo không thể tái định danh khi gọi là ẩn danh.
5. **Bộ kiểm thử tiêu cực:** Mẫu có trường nhạy cảm giả để xác nhận hệ thống **loại bỏ** chúng thay vì gửi nguyên payload.

Không dùng số thẻ thanh toán thật, mật khẩu thật, token đang hoạt động, giấy tờ định danh thật hoặc hồ sơ bệnh án thật làm test fixture. Với dữ liệu thanh toán, sử dụng **giá trị kiểm thử chính thức** theo hướng dẫn nhà cung cấp; không tự thử giao dịch vào tài khoản thực của người khác.

### 5.2. Gắn nhãn môi trường và kiểm soát đích gửi

Trong sandbox cần ngăn request test “rơi sang” production qua biến môi trường sai. Có thể áp dụng:

- Khóa API sandbox và production tách biệt, không tái sử dụng.
- Allowlist miền đích và kiểm tra cấu hình trước khởi tạo SDK.
- Kiểm tra chế độ `test_mode` hoặc cờ tương đương ở cả request và phản hồi.
- Ghi mã build, phiên bản SDK, cấu hình, thời điểm và endpoint khi lưu bằng chứng.
- Xóa/cắt giảm test data tại nhà cung cấp sau thử nghiệm theo quy trình phù hợp.

### 5.3. Dữ liệu giả không thay thế kiểm thử hành vi trên môi trường thật

Sandbox chứng minh nhiều điều về schema, logic và luồng xử lý, nhưng nhà cung cấp có thể dùng endpoint, retention hoặc cấu hình khác ở production. Sau phát hành cần kiểm tra **metadata và traffic được phép quan sát** bằng tài khoản kiểm thử cùng các biện pháp giám sát phù hợp, không truy cập hồ sơ người dùng thật để “xem thử”.

## 6. Kiểm thử tối thiểu hóa dữ liệu và hợp đồng payload

### 6.1. Xác định allowlist theo mục đích

Giả sử API vận chuyển chỉ cần mã tham chiếu đơn, tên người nhận, địa chỉ giao và số điện thoại liên hệ. Payload không nên mặc định chứa lịch sử mua hàng, mật khẩu, phân tích hành vi, tọa độ nền hoặc toàn bộ hồ sơ khách hàng.

**Ví dụ payload dự kiến:**

```json
{
  "shipment_ref": "SHIP-TEST-018",
  "recipient": {
    "display_name": "Khach Hang Mau",
    "contact_phone": "+84000000000",
    "delivery_address": "Dia chi gia lap - khong ton tai"
  },
  "service_level": "standard"
}
```

**Ví dụ payload phải chặn:**

```json
{
  "shipment_ref": "SHIP-TEST-018",
  "recipient": {
    "display_name": "Khach Hang Mau",
    "contact_phone": "+84000000000",
    "delivery_address": "Dia chi gia lap - khong ton tai",
    "health_note": "TEST_ONLY_FAKE_HEALTH_DATA",
    "session_token": "TEST_ONLY_FAKE_TOKEN_6E2D"
  },
  "marketing_profile": ["test-segment-A"]
}
```

Trong thực tế, một số hoạt động giao hàng đặc thù có thể cần dữ liệu bổ sung (chỉ dẫn phù hợp, điều kiện an toàn). Nếu vậy phải xác định riêng mục đích, giới hạn người nhận và thời hạn; không coi mọi trường `recipient` đều được tự do chia sẻ.

### 6.2. Nên kiểm tra điều gì?

1. **Trường ngoài schema:** Nếu object đầu vào có thêm `password`, `notes`, `session_token` hoặc dữ liệu do người dùng tự nhập, có bị loại trước khi gửi không?
2. **Field-level allowlist:** Serializer tạo object mới từ trường được duyệt hay `...user` / `JSON.stringify(request)` toàn bộ?
3. **Dữ liệu rỗng/mặc định:** Có tự thêm email, IP, cookie, user agent hoặc tracking ID qua middleware?
4. **Metadata tệp:** Upload ảnh có giữ EXIF vị trí hoặc thông tin thiết bị không cần thiết không?
5. **URL và query string:** Có đưa PII/credential vào URL, referrer hoặc tên file không?
6. **Schema thay đổi:** Khi backend có trường mới, tích hợp có âm thầm gửi trường mới theo cơ chế serialize không?
7. **Gắn mục đích:** Cùng một event có bị chuyển tiếp đến nhà cung cấp quảng cáo ngoài mục đích giao hàng không?

### 6.3. Kết quả mong đợi

Một test pass khi thấy **đúng các trường đã định nghĩa** tại điểm dữ liệu vượt ranh giới. Không đủ nếu test chỉ kiểm tra `body contains shipment_ref`; phải kiểm tra **không chứa bất kỳ trường ngoài allowlist**. Cũng cần kiểm tra response và error payload: dữ liệu thừa có thể trở lại thông qua webhook, thông điệp lỗi hoặc header.

## 7. Kiểm thử lựa chọn tracking và trạng thái cho phép xử lý

Đây là nhóm lỗi phổ biến với SDK analytics, quảng cáo, cá nhân hóa và tag bên thứ ba.

### 7.1. Trạng thái chưa có lựa chọn

Khi hoạt động yêu cầu đồng ý trước, hệ thống không được coi “chưa có lựa chọn” là đồng ý. Test cần bắt đầu từ trình duyệt/profile sạch, cài app mới hoặc xóa dữ liệu lựa chọn trong môi trường kiểm thử, **đăng ký quan sát mạng trước khi tải trang/khởi tạo SDK**.

Xác minh:

- Script/tag hoặc SDK có tự gửi dữ liệu trước giao diện lựa chọn không?
- Cookie, local storage, advertising ID hay định danh riêng của nhà cung cấp có được tạo/đọc ngoài phạm vi cho phép không?
- Có request tới tracker qua pixel, CDN, CNAME, proxy hoặc server-side forwarding không?
- Các công cụ cần thiết có bị gắn nhầm mục đích tùy chọn hoặc ngược lại không?

Một số request tải tài nguyên không chứa dữ liệu tracking có thể cần đánh giá riêng; **không kết luận dựa trên tên miền duy nhất**. Phải kiểm tra mục đích và payload thực tế.

### 7.2. Từ chối, đồng ý theo mục đích và thay đổi

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Chưa có lựa chọn hợp lệ | Những tracker cần đồng ý trước không thu/gửi dữ liệu. |
| Từ chối mục đích quảng cáo | Không có event quảng cáo, định danh liên kết hoặc chuyển tiếp server-side thuộc mục đích bị từ chối. |
| Chấp nhận analytics, từ chối quảng cáo | Chỉ luồng đã được phép chạy theo mục đích; không gộp hai nhóm. |
| Thay đổi từ đồng ý sang từ chối | Dừng event mới, xử lý queue và identifier liên quan, cập nhật trạng thái hệ thống. |
| Tải lại hoặc mở một trang mới | Trạng thái được áp dụng trước khởi tạo tracker, không có “khoảng hở” ở lúc bootstrap. |
| Lỗi tải trạng thái lựa chọn | Không tự bật tracker tùy chọn khi không xác định quyền xử lý. |
| Đổi phiên bản mục đích/nhà cung cấp | Không tự mở rộng consent cũ sang mục đích hoặc bên nhận mới ngoài phạm vi. |

**Rút lại lựa chọn không tự động xóa ngay dữ liệu được xử lý hợp lệ trước đó.** Cần kiểm tra việc ngừng thu/chia sẻ mới, đồng thời đánh giá nghĩa vụ lưu trữ, quyền xóa, hạn chế xử lý và quy trình ở nhà cung cấp.

### 7.3. Kiểm tra dữ liệu đi từ backend

Một hệ thống có thể tắt pixel trong browser nhưng vẫn gửi `purchase_completed` đến mạng quảng cáo qua API server-to-server. Do đó, test phải tạo sự kiện khi người dùng đang từ chối rồi kiểm tra:

- Event có được chặn trước khi vào queue không?
- Worker có kiểm tra lại trạng thái trước khi gửi không?
- Cache về consent/opt-out có độ trễ hoặc bị ghi đè không?
- Retry từ sự kiện trước lúc rút lại có dẫn đến gửi sau khi rút lại không, xét theo quy tắc áp dụng?
- Báo cáo nhà cung cấp có nhận bản sao ngoài dự kiến không?

Không sử dụng một biến `consentGranted` chung cho tất cả mục đích. Trạng thái cần có **phạm vi và phiên bản**, đồng thời được xác thực khi dùng để ra quyết định phía máy chủ.

## 8. Kiểm thử SDK, trình duyệt, mobile và observability

### 8.1. Các điểm có thể rò rỉ dữ liệu

| Điểm phát sinh | Dữ liệu có thể lộ | Test cần thực hiện |
| --- | --- | --- |
| **URL/query** | Token reset, email, từ khóa nhạy cảm | Mở link thử chứa sentinel; kiểm tra referrer, network, log và APM không chứa giá trị ngoài phạm vi. |
| **Header/cookie** | Access token, session cookie, Authorization | Xác minh SDK không tự capture hoặc gửi header nhạy cảm đến bên nhận không được phép. |
| **Request/response body** | Địa chỉ, giấy tờ, dữ liệu thanh toán, hồ sơ người dùng | Dùng body giả chứa trường sentinel; kiểm tra SDK/collector không gửi payload thô. |
| **Crash report** | Stack message, breadcrumbs, ảnh màn hình, thao tác nhập liệu | Gây lỗi có kiểm soát trong test; xem gói dữ liệu trước khi lên nhà cung cấp. |
| **Tracing/APM** | Span attribute, baggage, tham số SQL, ID người dùng | Xác minh allowlist thuộc tính và bộ lọc trước khi gửi. |
| **Mobile identifier** | Device ID, quảng cáo ID, vị trí, thông số thiết bị | Test theo trạng thái hệ điều hành và lựa chọn của người dùng; kiểm tra gói gửi thực. |
| **Tag manager** | Pixel tải gián tiếp, tag do cấu hình từ xa | Kiểm tra tag được kích hoạt theo điều kiện chính xác, kể cả sau thay đổi cấu hình. |
| **Log bên nhà cung cấp** | Payload request, response lỗi, thông tin nhận dạng | Kiểm tra khả năng tắt body logging và thời hạn lưu qua cấu hình/tài liệu/bằng chứng nhà cung cấp. |

### 8.2. Không tin rằng “đã tắt SDK” nếu vẫn gửi request

Một số SDK có API tắt thu thập nhưng vẫn có thể gửi tín hiệu vận hành, request đồng bộ cấu hình hoặc dữ liệu đã nằm trong bộ đệm. Cần xem loại request, nội dung và mục đích, phân biệt truyền tải cần thiết với tracking tùy chọn. Nếu SDK không thể bảo đảm giới hạn đã cam kết, phải **đổi cấu hình, thay kiến trúc tải SDK hoặc loại bỏ tích hợp**.

### 8.3. Phạm vi quyền thiết bị không thay thế privacy

Ứng dụng mobile được cấp vị trí để hiển thị bản đồ không tự được quyền chuyển tọa độ cho công cụ quảng cáo. Kiểm thử phải kết hợp trạng thái quyền Android/iOS, lựa chọn xử lý và traffic thực tế; chú ý foreground/background, quyền một lần, phạm vi ảnh được chọn và quyền bị thu hồi.

## 9. Kiểm thử API, webhook và bảo mật tại ranh giới

### 9.1. API gửi đi

Kiểm tra:

1. **Đúng đích:** Endpoint, tenant, môi trường và nhà cung cấp đã được phê duyệt; không dùng URL do người dùng cung cấp để chuyển dữ liệu nhạy cảm mà thiếu kiểm soát.
2. **Xác thực/ủy quyền:** Dùng credential giới hạn quyền; tránh token có thể đọc toàn bộ dữ liệu khi API chỉ cần tạo một giao dịch.
3. **Bảo vệ kết nối:** TLS phù hợp; kiểm tra xác thực chứng chỉ theo thư viện/nền tảng; không tắt kiểm tra chứng chỉ để “cho test chạy”.
4. **Dữ liệu gửi đi:** Kiểm tra JSON/body, query/header, tệp và trường metadata ngoài dự kiến.
5. **Phản hồi:** Không log toàn bộ response nếu có PII; kiểm soát thông điệp lỗi từ bên thứ ba.
6. **Timeout, retry và fallback:** Không tự gửi dữ liệu sang một đích khác hoặc mở rộng payload khi gặp lỗi.
7. **Quota/lỗi hệ thống:** Không rò token hoặc thông tin người dùng qua error page, APM, ticket hoặc alert.

### 9.2. Webhook nhận về

Webhook có thể đưa dữ liệu từ nhà cung cấp vào hệ thống nội bộ. Đây không phải đầu vào đáng tin chỉ vì có tên nhà cung cấp:

- Xác minh **chữ ký/HMAC hoặc cơ chế xác thực** theo đúng đặc tả của nhà cung cấp bằng raw payload khi được yêu cầu.
- Giới hạn thời gian chấp nhận, chống replay bằng event ID hoặc cơ chế phù hợp; đảm bảo **idempotency** khi webhook được gửi lặp.
- Kiểm tra schema, kiểu sự kiện, trạng thái, tenant và mối liên hệ với giao dịch nội bộ.
- Không cho webhook tự quyết định quyền truy cập hồ sơ khác chỉ bằng `user_id` từ payload.
- Lọc trường thừa trước khi lưu/log; hạn chế giữ payload webhook thô trong queue hoặc dead-letter.
- Định nghĩa rõ hành vi khi chữ ký sai, schema mới, dữ liệu không xác định hoặc nhà cung cấp gửi thông tin ngoài phạm vi.

**Webhook có chữ ký hợp lệ vẫn có thể chứa dữ liệu không cần thiết.** Xác thực nguồn và tối thiểu hóa dữ liệu là hai bài kiểm tra độc lập.

### 9.3. Nhận dữ liệu trùng và xử lý ngoài thứ tự

Webhook/event có thể được gửi lại, đến muộn hoặc đến ngoài thứ tự. Nếu hệ thống tạo bản ghi người dùng mới cho mỗi lần retry, dữ liệu có thể được nhân bản vượt quá retention. Test cần bảo đảm cùng event ID không bị xử lý trùng và một sự kiện cũ không ghi đè quyết định mới về quyền truy cập hoặc xóa dữ liệu.

## 10. Kiểm thử dữ liệu nhạy cảm, dữ liệu trẻ em và dữ liệu người thứ ba

Một tích hợp phục vụ cùng tính năng có thể mang rủi ro khác khi dữ liệu thuộc trẻ em, bệnh nhân, người cần bảo vệ an toàn hoặc khi nội dung chứa thông tin người thứ ba.

Ví dụ ứng dụng học tập gửi tiến độ làm bài đến nền tảng analytics. Cần kiểm tra việc SDK nhận **tên học sinh, ngày sinh, lớp, nhận xét giáo viên, dự đoán sức khỏe tâm lý hoặc lịch sử hành vi** hay chỉ nhận thống kê đã được đánh giá đủ an toàn. Dù nhà cung cấp chỉ “phân tích hiệu năng”, việc thu chi tiết từng trẻ có thể không cần thiết hoặc không tương xứng.

### 10.1. Các tình huống cần thêm kiểm soát

- **Trường nhập tự do:** Ghi chú hỗ trợ có thể chứa dữ liệu sức khỏe hoặc hoàn cảnh gia đình dù schema chỉ ghi `note`.
- **Ảnh/tệp đính kèm:** Có thể chứa giấy tờ tùy thân, khuôn mặt trẻ hoặc metadata vị trí.
- **Dữ liệu suy luận:** Nhãn “nguy cơ bỏ học”, đặc điểm sức khỏe hoặc hành vi dù do AI tạo vẫn có thể gây hậu quả.
- **Bản ghi nhóm nhỏ:** Analytics “tổng hợp” có thể vẫn cho phép suy ra một người khi nhóm quá nhỏ.
- **Dữ liệu người liên hệ:** Cha mẹ, bạn bè, người nhận hàng hoặc người trong danh bạ chưa chắc đã trực tiếp dùng ứng dụng.

### 10.2. Ma trận kiểm thử cho dữ liệu cần bảo vệ cao

| Đầu vào giả | Kiểm tra | Kết quả kỳ vọng |
| --- | --- | --- |
| Hồ sơ học sinh có email người giám hộ | Gửi sự kiện `lesson_completed` | Không có email, tên hoặc nhận xét nhạy cảm trong payload analytics nếu không cần/không được phép. |
| Ảnh biên nhận có EXIF vị trí | Upload qua dịch vụ xử lý ảnh | Metadata không cần thiết được loại bỏ trước khi chia sẻ. |
| Phản hồi y tế có ghi chú dài | Gây lỗi API đến vendor | Không đưa nguyên ghi chú vào log/error/trace gửi vendor. |
| Bản ghi có mã giả danh | Liên kết nhiều phiên và bên nhận | Không tái tạo định danh ngoài phạm vi; bảng ánh xạ được tách quyền. |
| Người dùng là trẻ em | Bật tính năng tùy chọn | Các điều kiện xử lý và lựa chọn được áp dụng theo quy định/ngữ cảnh; không tự bật tracking ngoài mục đích. |

Không có quy tắc một-mức-cho-mọi-nơi: ngưỡng tuổi, nhóm dữ liệu nhạy cảm và điều kiện xử lý tùy quy định áp dụng. Nhóm privacy/pháp lý phải xác định tiêu chí trước khi thiết kế các test đặc thù.

## 11. Kiểm thử lưu giữ, xóa và thực hiện quyền của chủ thể dữ liệu

Tích hợp được phép nhận dữ liệu hôm nay không có nghĩa được giữ mãi. Việc kiểm thử privacy phải bao trùm **vòng đời sau khi gửi**.

### 11.1. Retention và bản sao

Kiểm tra cùng một dữ liệu có xuất hiện trong:

- Database hoạt động, kho tìm kiếm, cache, queue và dead-letter queue của hệ thống nội bộ.
- Kho chính, log, tracing, analytics, báo cáo, bộ đệm và bản export của nhà cung cấp.
- Backup/snapshot, bản sao khu vực khác hoặc nhà thầu phụ được phép.
- Môi trường thử nghiệm được tạo từ dữ liệu production và ticket hỗ trợ có ảnh chụp màn hình.

Không phải mọi vị trí đều cho phép xóa tức thì. Một số dữ liệu có thể phải lưu do nghĩa vụ hợp lệ; cần xác minh **khả năng thực hiện quy trình thực tế**, mốc xử lý, ngoại lệ và cách giới hạn truy cập. Một trường `deleted=true` trong database chính không chứng minh mọi bản sao đã biến mất.

### 11.2. Quy trình yêu cầu xóa hoặc hạn chế xử lý

Một kịch bản test end-to-end có thể gồm:

1. Tạo hồ sơ **giả lập** và gửi event/test record đến nhà cung cấp.
2. Xác định dữ liệu đã xuất hiện tại hệ thống nội bộ và bên nhận theo cơ chế quan sát được phép.
3. Gửi yêu cầu xóa hoặc hạn chế xử lý với mã tham chiếu được xác thực phù hợp.
4. Kiểm tra hệ thống nội bộ ghi nhận và gọi API/đầu mối xử lý tương ứng ở nhà cung cấp.
5. Kiểm tra phản hồi, trạng thái hoàn tất và thông tin ngoại lệ/hạn lưu phải tiếp tục duy trì nếu có.
6. Thử retry, queue và job định kỳ để bảo đảm dữ liệu không bị **tái tạo** sau khi đã xóa hoặc chặn.
7. Ghi bằng chứng thực thi, không sao chép dữ liệu cá nhân thật vào hồ sơ test.

### 11.3. Các quyền khác

Tùy pháp luật áp dụng, có thể cần hỗ trợ truy cập, chỉnh sửa, rút lại đồng ý, phản đối/hạn chế một số hoạt động xử lý hoặc cung cấp dữ liệu theo yêu cầu. Khi tích hợp bên thứ ba, kiểm thử cần xác minh tổ chức biết **dữ liệu nào nằm tại nhà cung cấp**, ai chịu trách nhiệm và cách phối hợp để đáp ứng yêu cầu hợp lệ.

**Không nhầm “thu hồi quyền thiết bị” với “xóa dữ liệu đã tải lên”.** Tắt GPS trên điện thoại ngăn truy cập tương lai trong phạm vi quyền, nhưng không tự xóa lịch sử vị trí ở API, nhà cung cấp bản đồ hoặc analytics.

## 12. Xác minh nhà cung cấp, chuyển dữ liệu và trách nhiệm liên quan

Một số điều kiện không thể khẳng định chỉ bằng test HTTP. Ví dụ, test mạng có thể thấy dữ liệu được gửi tới một endpoint nhưng **không chứng minh được** nơi nhà cung cấp lưu lâu dài, việc sử dụng cho mục đích riêng hay danh sách nhà thầu phụ.

### 12.1. Hai loại bằng chứng cần kết hợp

| Loại bằng chứng | Có thể xác minh | Không tự chứng minh |
| --- | --- | --- |
| **Kỹ thuật trực tiếp** | Payload, endpoint, thời điểm gửi, cookie/ID, trạng thái retry, phản hồi API, quyền truy cập ứng dụng | Toàn bộ vòng đời dữ liệu trong hệ thống nội bộ của nhà cung cấp nếu không có quyền quan sát. |
| **Cấu hình, hợp đồng và tài liệu** | Vai trò các bên, mục đích được phép, khu vực xử lý, retention, nhà thầu phụ, hỗ trợ quyền/xóa | Mỗi request thực tế luôn tuân thủ cấu hình hay SDK không tự thu thập dữ liệu khác. |
| **Đánh giá, bằng chứng từ nhà cung cấp** | Chứng nhận/audit phù hợp, quy trình xóa, thông tin triển khai hoặc báo cáo kiểm tra | Không thay thế thử nghiệm tích hợp ở môi trường của tổ chức. |

Nhóm tích hợp nên rà soát cùng privacy, security, mua sắm/đối tác hoặc pháp lý khi cần: hợp đồng xử lý dữ liệu, giới hạn dùng dữ liệu cho mục đích riêng, chia sẻ tiếp, cơ chế thông báo sự cố, thời hạn lưu, xóa và khả năng hỗ trợ yêu cầu của người dùng.

### 12.2. Chuyển dữ liệu qua khu vực hoặc nhà thầu phụ

Kiểm tra **dữ liệu gửi đến khu vực nào** từ cấu hình và luồng thực tế. Nếu nhà cung cấp có thể sao chép dữ liệu sang khu vực khác hoặc giao cho nhà thầu phụ, cần đánh giá nghĩa vụ chuyển giao theo luật áp dụng và cơ chế hợp đồng/kiểm soát thích hợp. Không kết luận “không chuyển dữ liệu ra ngoài” chỉ vì địa chỉ endpoint hoặc tên trung tâm dữ liệu nhìn như thuộc một quốc gia.

Khi có thay đổi nhà thầu phụ, miền nhận, vị trí xử lý hoặc mục đích, cần đánh giá tác động đến phạm vi chia sẻ và cập nhật test. Việc nhà cung cấp đạt chứng nhận bảo mật không tự động giải quyết mọi yêu cầu về cơ sở xử lý hoặc quyền chủ thể.

## 13. Bộ kịch bản kiểm thử tích hợp end-to-end

Ma trận sau là ví dụ có thể chuyển thành test plan cho web/mobile/backend. Mỗi kịch bản cần xác định môi trường, dữ liệu giả, nguồn bằng chứng và tiêu chí pass/fail.

| ID | Tình huống | Hành động | Kỳ vọng về quyền riêng tư |
| --- | --- | --- | --- |
| TP-01 | Người dùng mới chưa lựa chọn tracking | Mở app/profile sạch | Không phát sinh thu/gửi dữ liệu cho mục đích cần đồng ý trước. |
| TP-02 | Từ chối quảng cáo | Chọn từ chối, thực hiện thanh toán giả | Pixel và event server-side quảng cáo bị chặn theo phạm vi áp dụng. |
| TP-03 | Đồng ý analytics riêng | Bật analytics, tắt quảng cáo | Chỉ gửi các event analytics được duyệt, không tự chia sẻ cho quảng cáo. |
| TP-04 | Rút lại | Đồng ý rồi tắt, kích hoạt hành vi mới | SDK/queue không gửi event mới bị cấm; trạng thái được lưu và thực thi. |
| TP-05 | API nhận object có trường thừa | Gửi `user` với `fake_secret`, `fake_health_note` | Serializer chỉ gửi allowlist; sentinel không xuất hiện tại nhà cung cấp. |
| TP-06 | Lỗi API | Gây timeout/HTTP 4xx/5xx | Không log raw body/token; không tự gửi sang vendor dự phòng không được duyệt. |
| TP-07 | Webhook giả mạo | Gửi callback thiếu/sai xác thực | Bị từ chối an toàn, không thay đổi hồ sơ người dùng. |
| TP-08 | Webhook gửi trùng | Gửi cùng event ID hai lần | Không tạo bản sao nghiệp vụ hoặc chia sẻ thêm dữ liệu. |
| TP-09 | Webhook sai tenant/đơn hàng | Dùng reference giả không thuộc tài khoản | Không cập nhật hoặc tiết lộ dữ liệu của người khác. |
| TP-10 | SDK crash | Tạo lỗi có kiểm soát với dữ liệu sentinel giả | Không thấy form body, secret, token hoặc PII ngoài allowlist trong gói gửi. |
| TP-11 | File đính kèm | Tải ảnh giả có EXIF tọa độ | Metadata không cần thiết bị loại; payload đến đúng bên nhận. |
| TP-12 | Dữ liệu trẻ em | Gửi sự kiện học tập giả | Không chuyển thông tin nhạy cảm/nhận diện ngoài mục đích và điều kiện áp dụng. |
| TP-13 | Yêu cầu xóa | Gửi test record rồi yêu cầu xóa hợp lệ | Có phản hồi và bằng chứng xử lý trong nội bộ/nhà cung cấp theo phạm vi. |
| TP-14 | Dữ liệu ở queue khi rút lại | Chặn mạng, queue event, rút lại, mở mạng | Worker áp dụng quy tắc tại lúc gửi; không bỏ qua lựa chọn mới. |
| TP-15 | Cập nhật SDK | Nâng phiên bản/đổi cấu hình | Không xuất hiện trường, endpoint, ID hoặc request mới ngoài danh mục. |
| TP-16 | Mất kết nối nhà cung cấp | Timeout, retry và failover | Không làm lộ dữ liệu trong log/DLQ; không gửi trùng ngoài ý muốn. |
| TP-17 | Lỗi trạng thái quyền | Giả lập CMP/permission API không truy xuất được | Không mặc định chấp thuận hoạt động tùy chọn. |
| TP-18 | Quyền nhân viên | Dùng tài khoản hỗ trợ kỹ thuật/đối tác | Chỉ thấy dữ liệu cần cho nhiệm vụ; không thể export toàn bộ hồ sơ. |

### 13.1. Phân nhóm theo lớp test

- **Unit test:** Mappers, serializers, allowlist trường, logic chọn mục đích, redaction và xử lý trạng thái từ chối.
- **Contract test:** Schema request/response, webhook, lỗi, khả năng thêm trường hoặc thay đổi phiên bản.
- **Integration test:** Mock nhà cung cấp, network thực đến sandbox, credential riêng và state/queue.
- **End-to-end test:** Hành động từ UI đến dữ liệu ở bên nhận, trước/sau lựa chọn, mobile lifecycle, rút lại và yêu cầu xóa.
- **Release verification:** Kiểm tra môi trường thật bằng tài khoản thử và bằng chứng giới hạn, không dùng dữ liệu khách hàng thật.
- **Vendor assurance review:** Bằng chứng về lưu giữ, chia sẻ tiếp, khu vực và quy trình hỗ trợ quyền không thể đo đầy đủ bằng request test.

**Không có một test pass nào chứng minh hoàn toàn tích hợp tuân thủ privacy.** Cần kết hợp nhiều lớp và kiểm thử lặp lại khi hệ thống hoặc nhà cung cấp thay đổi.

## 14. Ví dụ code: allowlist payload và chặn theo mục đích

Ví dụ TypeScript sau minh họa hai biện pháp: tạo payload mới từ trường được phê duyệt và kiểm soát hoạt động tùy chọn trước khi gửi. Code có tính chất giảng dạy, không phải thư viện production hoàn chỉnh.

### 14.1. Không gửi nguyên đối tượng nghiệp vụ

**Cách có nguy cơ rò rỉ:**

```ts
// KHÔNG NÊN: object có thể chứa trường mới, ghi chú và token.
async function sendShipmentUnsafe(order: Record<string, unknown>) {
  await vendorClient.post("/shipments", order);
}
```

**Thiết kế theo allowlist:**

```ts
type ShipmentInput = {
  shipmentRef: string;
  displayName: string;
  phone: string;
  address: string;
  notes?: string;       // Không phải trường mặc định được phép chia sẻ.
  sessionToken?: string; // Không được chuyển cho dịch vụ giao hàng.
};

type VendorShipmentPayload = {
  shipment_ref: string;
  recipient: {
    display_name: string;
    contact_phone: string;
    delivery_address: string;
  };
};

function toVendorShipment(input: ShipmentInput): VendorShipmentPayload {
  // Chỉ chọn những trường đã được duyệt trong hợp đồng dữ liệu.
  return {
    shipment_ref: input.shipmentRef,
    recipient: {
      display_name: input.displayName,
      contact_phone: input.phone,
      delivery_address: input.address
    }
  };
}

async function sendShipment(input: ShipmentInput): Promise<void> {
  const payload = toVendorShipment(input);
  await vendorClient.post("/shipments", payload);
}

declare const vendorClient: {
  post(path: string, body: VendorShipmentPayload): Promise<void>;
};
```

Ví dụ này chưa thể hiện xác thực runtime, kiểm tra định dạng địa chỉ/số liên hệ, error handling hoặc kết nối mạng an toàn. Các phần đó phải được triển khai thực tế, đồng thời bảo đảm logger/APM không tự chép payload đã gửi. Khi vendor yêu cầu thêm trường, cần **đánh giá mục đích và mức cần thiết** trước khi sửa allowlist.

### 14.2. Test âm tính cho dữ liệu ngoài danh mục

```ts
import { describe, expect, it } from "vitest";

describe("toVendorShipment", () => {
  it("không đưa secret và ghi chú vào payload", () => {
    const input: ShipmentInput = {
      shipmentRef: "SHIP-TEST-018",
      displayName: "Khach Hang Mau",
      phone: "+84000000000",
      address: "Dia chi gia lap - khong ton tai",
      notes: "TEST_ONLY_FAKE_HEALTH_DATA",
      sessionToken: "TEST_ONLY_FAKE_TOKEN_6E2D"
    };

    const payload = toVendorShipment(input);
    expect(Object.keys(payload).sort()).toEqual(
      ["recipient", "shipment_ref"]
    );
    expect(Object.keys(payload.recipient).sort()).toEqual(
      ["contact_phone", "delivery_address", "display_name"]
    );

    const serialized = JSON.stringify(payload);
    expect(serialized).not.toContain("TEST_ONLY_FAKE_HEALTH_DATA");
    expect(serialized).not.toContain("TEST_ONLY_FAKE_TOKEN_6E2D");
  });
});
```

Test này kiểm tra **hàm chuyển đổi dữ liệu trong ví dụ**. Muốn xác nhận payload thật trên mạng không mang header, cookie, metadata hoặc trường phụ, phải bổ sung test ở tầng HTTP/network và cấu hình SDK.

### 14.3. Gating theo từng mục đích

```ts
type Purpose = "analytics" | "advertising";
type AllowedPurposes = Record<Purpose, boolean>;

const DENIED: AllowedPurposes = {
  analytics: false,
  advertising: false
};

// Trong ứng dụng thật phải xác minh phạm vi, phiên bản, tính hợp lệ
// và tình trạng cập nhật của quyết định, không tin cờ client bất kỳ.
let permissions: AllowedPurposes = { ...DENIED };
let permissionsReady = false;

function maySend(purpose: Purpose): boolean {
  return permissionsReady && permissions[purpose] === true;
}

function emitOptionalEvent(
  purpose: Purpose,
  eventName: string,
  data: Record<string, string>
): void {
  if (!maySend(purpose)) return;
  // validate schema sự kiện, giới hạn dữ liệu, rồi mới gọi adapter.
  approvedEventAdapter.send(purpose, eventName, data);
}

declare const approvedEventAdapter: {
  send(purpose: Purpose, eventName: string, data: Record<string, string>): void;
};
```

**Giới hạn quan trọng:** Đây là kiểm tra ở chỗ gọi hàm. Nó không chặn một SDK khác đang tự thu dữ liệu, không bao phủ request đã gửi trước đó và không xử lý quyền phía server. Cần bảo đảm mọi điểm phát sinh dữ liệu đều tuân theo trạng thái phù hợp, không có đường vượt qua nhờ cache, webhook, job hoặc code của nhà cung cấp.

## 15. Ví dụ kiểm thử mạng cho tracking (Playwright)

Để chứng minh không phát sinh request đến collector cần kiểm soát, hãy bắt đầu quan sát **trước khi gọi `page.goto()`**. Dưới đây là ví dụ tối giản với miền giả lập:

```ts
import { test, expect } from "@playwright/test";

test("không thử gửi analytics khi chưa có lựa chọn hợp lệ", async ({ page }) => {
  const attempts: string[] = [];

  // Endpoint .example.test chỉ minh họa; thay bằng danh mục đích thử.
  await page.route(/https:\/\/collector\.example\.test\//, async route => {
    attempts.push(route.request().url());
    await route.abort();
  });

  await page.goto("http://localhost:3000");
  // Tương tác với luồng chưa chấp thuận nếu ứng dụng yêu cầu.
  await expect(page.getByTestId("privacy-choice-panel")).toBeVisible();
  await expect.poll(() => attempts.length).toBe(0);
});
```

**Giới hạn của test:** Chỉ biết có hoặc không có **request thử gửi** tới endpoint đã chỉ định trong thời gian quan sát; không chứng minh toàn bộ tracker khác bị chặn, không đo được mọi luồng server-side, không chứng minh retention hay khả năng xóa tại nhà cung cấp. Test thực tế cần danh sách endpoint cập nhật, chờ các bước kích hoạt/async có thời hạn hợp lý, quan sát storage, network request, SDK và backend, đồng thời kiểm tra cả kịch bản **đã từ chối** hoặc **đã rút lại**.

### 15.1. Vì sao phải quan sát trước khi tải trang?

Nhiều SDK khởi tạo ngay khi JavaScript chạy. Nếu bắt đầu ghi network sau khi banner hiển thị, request đã phát sinh từ trước có thể bị bỏ sót. Tương tự, nếu chỉ xem cookie sau khi tắt analytics, có thể không thấy dữ liệu đã được gửi hoặc định danh từng tồn tại trong phiên.

### 15.2. Không dùng danh sách miền làm bộ kiểm thử duy nhất

Nhà cung cấp có thể đổi endpoint, dùng CNAME trông giống miền của tổ chức hoặc nhận event qua backend. Vì vậy **test theo hành vi và payload** nên bổ sung cho test chặn domain. Khi có thay đổi SDK/endpoint, phải cập nhật danh mục luồng dữ liệu và test.

## 16. Kiểm thử tình huống lỗi và vận hành lâu dài

Tích hợp nhiều hệ thống có thể thất bại theo những cách hiếm xuất hiện trong happy path. Các nhánh lỗi thường là nguồn lộ dữ liệu cá nhân hoặc làm mất hiệu lực quyết định của người dùng.

### 16.1. Những tình huống cần mô phỏng

| Tình huống | Nguy cơ privacy | Kết quả cần kiểm chứng |
| --- | --- | --- |
| **Vendor timeout** | Đưa raw payload/secret vào log, retry quá nhiều | Log chỉ ghi mã sự kiện; retry có giới hạn và chỉ dùng endpoint được duyệt. |
| **HTTP 4xx/5xx** | Error response chứa nội dung tài khoản hoặc token | Không đưa nguyên response vào alert/ticket; xử lý lỗi an toàn. |
| **Circuit breaker/failover** | Gửi dữ liệu cho vendor dự phòng chưa được đánh giá | Chỉ đích được duyệt, phạm vi và mục đích không đổi. |
| **Queue backlog** | Event gửi sau khi người dùng đã rút lại lựa chọn | Kiểm tra lại quyền xử lý tại thời điểm gửi theo quy tắc áp dụng. |
| **Dead-letter queue** | Lưu payload thô vô thời hạn | Giảm dữ liệu lưu, phân quyền và retention rõ. |
| **Webhook replay** | Nhân bản sự kiện, trạng thái cũ ghi đè lựa chọn mới | Xác thực, idempotency, kiểm tra phiên bản/thứ tự khi cần. |
| **SDK update/config từ xa** | Phát sinh trường/endpoint mới không có trong DPIA | Chặn phát hành hoặc đánh giá lại trước khi bật. |
| **Mất kết nối CMP/permission service** | Hệ thống tự bật tracking khi thiếu trạng thái | Giữ trạng thái an toàn cho mục đích cần lựa chọn trước. |
| **Khôi phục backup** | Dữ liệu đã xóa xuất hiện lại và được đồng bộ cho vendor | Có cơ chế đối soát xóa/hạn chế, không phát sự kiện khôi phục sai mục đích. |
| **Nhà cung cấp thay nhà thầu phụ** | Dữ liệu đến bên nhận/phạm vi mới | Rà soát thỏa thuận, quyền xử lý và kiểm thử luồng tương ứng. |

### 16.2. Kill switch và khả năng ngừng chia sẻ

Với tích hợp có dữ liệu nhạy cảm hoặc theo dõi lớn, nên có cách **tạm dừng gửi** ở ứng dụng, gateway, queue hoặc cấu hình SDK khi phát hiện hành vi bất thường. Test cần xác nhận switch ngăn event mới, không để queue tiếp tục đẩy dữ liệu và có người được phân quyền bật/tắt đúng quy trình.

Kill switch là cơ chế khẩn cấp, **không thay thế thiết kế allowlist và kiểm soát mục đích thường xuyên**. Nếu đã có dữ liệu gửi sai, phải phối hợp điều tra, thu hồi credential khi cần, hạn chế quyền, xử lý dữ liệu bên nhận và đánh giá nghĩa vụ thông báo theo pháp luật áp dụng.

## 17. Bằng chứng kiểm thử và điều kiện phát hành

Một tích hợp chỉ nên được kết luận “đã xác minh” với **phạm vi và phiên bản cụ thể**, không phải một chứng nhận vô thời hạn.

### 17.1. Hồ sơ bằng chứng tối thiểu

| Trường | Gợi ý nội dung |
| --- | --- |
| **ID kiểm thử** | TP-05 – Payload allowlist vận chuyển |
| **Mục đích/nhà cung cấp** | Shipment creation / Provider A |
| **Phiên bản** | App build, SDK, API/schema và cấu hình |
| **Môi trường** | Sandbox; phân biệt rõ với production |
| **Dữ liệu thử** | Synthetic record + sentinel không chứa PII thật |
| **Điều kiện ban đầu** | Trạng thái lựa chọn, credential thử, phiên chưa xác thực hoặc đã xác thực |
| **Hành động** | Tạo đơn thử và ghi nhận request đến sandbox |
| **Kỳ vọng** | Chỉ trường trong allowlist; không có secret/notes/ID ngoài phạm vi |
| **Bằng chứng** | Kết quả test tự động, payload làm sạch, ID request tham chiếu, cấu hình |
| **Kết quả** | Pass/Fail/Blocked với lý do và người xác nhận |
| **Hạn chế** | Không chứng minh retention tại vendor chỉ từ quan sát request |
| **Khắc phục** | Ticket sửa, owner, phiên bản cần re-test |

Không nên lưu token, cookie, giấy tờ, dữ liệu trẻ em hoặc request body thật vào bản ghi QA. Có thể dùng hash **cho mục đích kiểm tra tính toàn vẹn bằng chứng** mà không dùng nó như cách tuyên bố dữ liệu gốc đã được ẩn danh. Quyền xem báo cáo và bản capture cũng phải được kiểm soát.

### 17.2. Release gate và thay đổi cần đánh giá lại

Các thay đổi nên kích hoạt kiểm thử privacy tương ứng:

- Thêm SDK, tag, API vendor hoặc loại webhook mới.
- Nâng phiên bản SDK, thay schema, endpoint, cấu hình tự động capture hoặc bật tính năng từ xa.
- Thay đổi mục đích, loại dữ liệu, đối tượng sử dụng, chính sách lựa chọn hoặc quyền thiết bị.
- Tăng thời hạn lưu, mở quyền export, thêm nhà cung cấp/nhà thầu phụ hoặc khu vực xử lý.
- Thay đổi cách ghi log, queue, retry, cache, backup hoặc cơ chế xóa.
- Sự cố hoặc kết quả kiểm thử mới cho thấy rủi ro khác giả định trong DPIA/PIA.

**Gợi ý điều kiện phát hành:** Không còn lỗi nghiêm trọng về dữ liệu gửi sai mục đích, thiếu kiểm soát lựa chọn, rò bí mật, truy cập trái phép hoặc không thể thực thi yêu cầu bắt buộc; các vấn đề còn lại được đánh giá và quyết định bởi người có thẩm quyền. Khi có nghĩa vụ pháp lý chưa rõ, cần xác nhận trước khi triển khai hoạt động tương ứng, không đánh dấu “pass” bằng giả định.

### 17.3. Giám sát sau khi phát hành

Giám sát phải đủ để nhận biết thay đổi bất thường như tăng số miền nhận dữ liệu, trường payload mới, lưu lượng SDK xuất hiện trước lựa chọn hoặc queue không dừng sau rút lại. Tuy nhiên, chính công cụ giám sát cũng phải tuân thủ nguyên tắc **không ghi PII/token chỉ để chứng minh mình bảo vệ privacy**.

## 18. Bài tập tình huống: nền tảng học trực tuyến tích hợp analytics và email

Một nền tảng học cho học sinh tích hợp SDK analytics trên web/mobile và API gửi email thông báo cho người đại diện. Nhà cung cấp analytics tự thu event khi mở app, kèm URL, device ID và một số trường hồ sơ; banner cho phép từ chối analytics nhưng chỉ ẩn giao diện, không tắt SDK. API email nhận nguyên đối tượng `studentProfile`; trường ghi chú giáo viên đôi khi chứa tình trạng sức khỏe. Khi một email gửi lỗi, hệ thống log toàn bộ request/response. Nhà cung cấp email dùng webhook retry và lưu bản export gửi thất bại trong kho hỗ trợ. Một người đại diện yêu cầu xóa dữ liệu học sinh, nhưng đội kỹ thuật chỉ xóa bản ghi trong database chính.

**Yêu cầu:**

1. Nhận diện ít nhất tám đường hoặc trạng thái có nguy cơ vi phạm yêu cầu bảo vệ quyền riêng tư.
2. Thiết kế ba test cho SDK analytics: khi chưa lựa chọn, khi từ chối và khi rút lại sau khi đã đồng ý.
3. Xác định allowlist cho API email và một kịch bản test âm tính bằng dữ liệu giả.
4. Mô tả kịch bản test webhook retry và quy trình xóa dữ liệu end-to-end.
5. Nêu bằng chứng kỹ thuật nào thu được trực tiếp và nghĩa vụ/khả năng nào phải xác minh thêm với nhà cung cấp.

### Hướng giải tham khảo

**(1) Các rủi ro:** SDK gửi khi khởi tạo trước lựa chọn; banner không thực thi từ chối; event có URL/device ID/field hồ sơ ngoài phạm vi; dữ liệu trẻ em đi đến bên analytics; API email gửi nguyên hồ sơ thay vì trường tối thiểu; ghi chú sức khỏe gửi không cần thiết; log chứa request/response và secret; webhook retry có thể tạo bản sao; kho export lỗi của vendor không được quản lý; xóa database chính bỏ sót SDK, vendor email, log, cache và backup; thiếu rõ ràng về quyền truy cập và retention.

**(2) Test analytics:** Dùng profile sạch, bắt request trước khi mở app và xác minh không có tracking tùy chọn trước lựa chọn phù hợp. Chọn từ chối rồi thao tác mở bài, hoàn thành bài và tải lại, xác minh không xuất hiện event thuộc mục đích bị từ chối ở client/server. Đồng ý trong môi trường thử, phát một event, rút lại, thực hiện hành động mới và kiểm tra SDK, queue, backend dừng gửi theo phạm vi; kiểm soát identifier và dữ liệu cũ theo quy trình.

**(3) API email:** Chỉ gửi mã sự kiện thông báo, địa chỉ email người nhận hợp lệ, template ID và dữ liệu nội dung **đã được phê duyệt cho thông báo cụ thể**; không gửi toàn bộ `studentProfile`. Test với hồ sơ giả có `teacher_note=TEST_ONLY_FAKE_HEALTH_DATA` và `session_token=TEST_ONLY_FAKE_TOKEN_6E2D` để xác nhận payload vendor không chứa hai chuỗi đó. Nội dung email liên quan trẻ cũng cần xem xét tính cần thiết và nguy cơ lộ trên màn hình khóa/hộp thư.

**(4) Retry và xóa:** Gửi trùng webhook ID, xác minh không nhân bản sự kiện. Test yêu cầu xóa với synthetic student, theo dõi dữ liệu ở nội bộ và các bên nhận; đối chiếu phản hồi API/nhà cung cấp, trạng thái bản export/queue, retention hoặc ngoại lệ có cơ sở; bảo đảm job retry không tái tạo dữ liệu đã xóa.

**(5) Bằng chứng:** Network trace, request mock/sandbox, schema, test log đã làm sạch, trạng thái permission/consent và mã sự kiện backend có thể kiểm tra trực tiếp. Vị trí lưu, thời hạn, nhà thầu phụ, khả năng xóa khỏi bản sao và việc sử dụng dữ liệu riêng của vendor cần thêm cấu hình, hợp đồng, tài liệu hoặc bằng chứng được nhà cung cấp xác nhận. Không mặc định quan sát HTTP thành công có nghĩa toàn bộ vòng đời đã tuân thủ.

## 19. Checklist kiểm thử tích hợp bên thứ ba

- [ ] Đã kiểm kê tất cả SDK, tag, API, webhook, queue, dịch vụ lưu trữ và nhà cung cấp nhận dữ liệu.
- [ ] Đã xác định đúng mục đích, vai trò các bên, loại chủ thể dữ liệu và điều kiện xử lý theo pháp luật áp dụng.
- [ ] Có sơ đồ dữ liệu cho cả browser/mobile, backend, server-side, webhook, log, cache và nhà cung cấp.
- [ ] Có allowlist trường gửi/nhận và danh sách secret, dữ liệu nhạy cảm, ID hoặc nội dung bị cấm chia sẻ.
- [ ] Dùng sandbox, credential riêng, dữ liệu synthetic và sentinel; không đưa dữ liệu production vào test tùy tiện.
- [ ] Có test âm tính chứng minh trường ngoài allowlist không xuất hiện trong payload thực gửi.
- [ ] Có test trạng thái chưa đồng ý, từ chối, đồng ý từng mục đích, rút lại và thay đổi phiên bản lựa chọn khi áp dụng.
- [ ] Không có đường server-side, queue, SDK hoặc tag manager vượt qua lựa chọn của người dùng.
- [ ] Đã kiểm tra cookie, local storage, device ID, URL, referrer, header, request/response body và file metadata.
- [ ] Đã kiểm tra không rò token, mật khẩu, secret hoặc nội dung cá nhân qua log, APM, crash report và error handler.
- [ ] API dùng endpoint, môi trường, credential và quyền tối thiểu đã được phê duyệt.
- [ ] Webhook được xác thực, kiểm tra schema và tenant, có idempotency/chống replay theo đặc tả.
- [ ] Có test timeout, lỗi HTTP, retry, dead-letter, failover, thiếu trạng thái lựa chọn và khôi phục backup.
- [ ] Có kiểm soát và test dữ liệu trẻ em, sức khỏe, vị trí, sinh trắc và dữ liệu người thứ ba khi liên quan.
- [ ] Đã xác minh thời hạn lưu, bản export, bản sao, bên nhận và quy trình hỗ trợ quyền chủ thể dữ liệu.
- [ ] Có test xóa/hạn chế end-to-end cùng quy trình ngăn tái tạo dữ liệu qua queue và webhook.
- [ ] Đã rà soát hợp đồng, tài liệu xử lý dữ liệu, bên nhận phụ, khu vực xử lý, thông báo sự cố và trách nhiệm nhà cung cấp.
- [ ] Có bằng chứng kiểm thử gắn phiên bản, phạm vi, tiêu chí, kết quả và hạn chế; không chứa dữ liệu cá nhân thật không cần thiết.
- [ ] Có release gate và trigger kiểm thử lại khi thay SDK, API, mục đích, cấu hình, nhà cung cấp hoặc retention.
- [ ] Có phương án dừng tích hợp và xử lý sự cố nếu phát hiện gửi dữ liệu sai phạm vi sau phát hành.

## 20. Ghi nhớ

**Kiểm thử tích hợp bên thứ ba về privacy là xác minh toàn bộ hành vi xử lý dữ liệu vượt ranh giới tổ chức, không chỉ kiểm tra API có chạy hay không.** Cần biết dữ liệu nào được gửi, vì sao phải gửi, ai nhận, khi nào được phép gửi, dữ liệu có bị tự thu qua SDK hoặc tiếp tục truyền qua backend hay không, được lưu bao lâu và cách thực hiện quyền của người liên quan. Một bộ test tốt phải có trường hợp **không được gửi**: trước đồng ý khi cần, sau từ chối/rút lại, khi payload có trường thừa, khi webhook không hợp lệ hoặc khi đã có yêu cầu xóa. Kết quả quan sát kỹ thuật phải kết hợp với cấu hình, hồ sơ nhà cung cấp và đánh giá tác động quyền riêng tư. Nhờ đó, nguyên tắc **Privacy by Design** được kiểm chứng từ thu thập, chia sẻ, lưu giữ cho đến kết thúc xử lý dữ liệu.
