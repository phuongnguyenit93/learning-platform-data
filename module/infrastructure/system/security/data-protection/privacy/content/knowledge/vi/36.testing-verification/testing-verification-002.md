# Kiểm thử dữ liệu tối thiểu

Một ứng dụng có thể công bố chính sách “chỉ thu thập dữ liệu cần thiết”, nhưng thực tế lại gửi vị trí chính xác trong mỗi request, lưu toàn bộ biểu mẫu vào log, chuyển email cho công cụ analytics hoặc giữ bản sao sau khi mục đích đã kết thúc. **Kiểm thử dữ liệu tối thiểu** nhằm phát hiện khoảng cách giữa lời cam kết, thiết kế và hành vi thực tế của hệ thống.

Bài học thuộc chương **Kiểm thử và xác minh** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là biến các nguyên tắc **Privacy by Design**, xác định mục đích, giảm thu thập, thông báo minh bạch, kiểm soát chia sẻ, lưu giữ và xóa dữ liệu, bảo vệ quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư thành **tiêu chí chấp nhận có thể kiểm tra** trong quy trình phát triển phần mềm.

Sau bài học, người học có thể:

- Giải thích thế nào là **dữ liệu tối thiểu theo mục đích**, thay vì coi một danh sách trường cố định là tối thiểu trong mọi tình huống.
- Lập **ma trận truy vết mục đích → trường dữ liệu → bên nhận → thời hạn → phép thử**.
- Viết ca kiểm thử tích cực và tiêu cực cho biểu mẫu, API, cơ sở dữ liệu, event, log, SDK, analytics, export và lưu giữ.
- Sử dụng dữ liệu hư cấu và **canary** để quan sát việc hệ thống có thu thập, truyền, ghi hoặc chia sẻ quá mức hay không.
- Phân biệt bằng chứng kiểm thử với giả định: “không phát hiện trong các điểm đã kiểm tra” không đồng nghĩa “không có rủi ro ở mọi nơi”.
- Tổ chức kiểm thử hồi quy và ghi nhận phát hiện theo mức độ ảnh hưởng đến quyền riêng tư.

## 1. “Tối thiểu” phải được định nghĩa trước khi kiểm thử

**Data minimization** là nguyên tắc chỉ xử lý dữ liệu **phù hợp, liên quan và giới hạn ở mức cần thiết** đối với mục đích đã xác định. Điều này không chỉ áp dụng cho bước nhập biểu mẫu; nó tiếp tục có ý nghĩa khi dữ liệu được dùng, chuyển tiếp, tổng hợp, lưu, sao lưu hoặc xóa.

Ví dụ, hệ thống đặt lịch tư vấn có thể cần một kênh liên lạc và thời gian đặt hẹn. Nhưng nếu người dùng chọn nhận xác nhận qua email, việc bắt buộc cung cấp thêm số điện thoại, địa chỉ nhà, vị trí GPS và ngày sinh chỉ để hoàn tất đặt lịch là điều cần được chất vấn.

**Điểm quan trọng:** dữ liệu tối thiểu không phải “càng ít byte càng tốt” mà là **đủ để thực hiện đúng chức năng hợp lệ, không nhiều hơn mức cần thiết**. Một nghiệp vụ có nghĩa vụ an toàn hoặc tuân thủ cụ thể đôi khi thực sự cần thông tin bổ sung. Yêu cầu kiểm thử phải ghi rõ lý do, mục đích và phạm vi đó thay vì tự coi mọi trường nhạy cảm đều bị cấm trong mọi hoàn cảnh.

### Phân biệt ba câu hỏi

| Câu hỏi | Ý nghĩa | Phép thử tương ứng |
| --- | --- | --- |
| **Có được phép xử lý không?** | Mục đích, cơ sở xử lý, thông báo và điều kiện áp dụng có phù hợp không? | Kiểm tra yêu cầu nghiệp vụ, quy trình quyền riêng tư, cấu hình lựa chọn và điểm kích hoạt |
| **Có thực sự cần dữ liệu này không?** | Chức năng có đạt mục đích với ít trường hoặc độ chi tiết thấp hơn không? | Thử bỏ trường, dùng dữ liệu thay thế hoặc kiểm tra hành vi khi trường vắng mặt |
| **Có xử lý nhiều hơn đã thiết kế không?** | Hệ thống có gửi, lưu, chia sẻ hoặc giữ dữ liệu ngoài hợp đồng không? | Kiểm tra request/response, storage, telemetry, message, tệp xuất và thời hạn |

Một căn cứ xử lý hợp lệ hoặc một lựa chọn đồng ý không tự động chứng minh việc thu thập là tối thiểu. Cũng không nên dùng nhãn “anonymous” cho dữ liệu chỉ bỏ họ tên nhưng vẫn có thể liên kết tới cá nhân bằng ID ổn định.

## 2. Bảy chiều cần kiểm thử của việc tối thiểu hóa

Chỉ kiểm tra số cột trong bảng là quá hẹp. Một hệ thống thu thập đúng tên trường nhưng sai độ chính xác, tần suất hoặc thời hạn vẫn có thể xử lý quá mức.

| Chiều | Câu hỏi | Ví dụ phép thử |
| --- | --- | --- |
| **Loại trường** | Có thu trường không phục vụ chức năng? | Tạo lịch hẹn không nhập ngày sinh hay địa chỉ nếu không cần |
| **Độ chi tiết** | Có cần giá trị chính xác hay chỉ cần một nhóm/trạng thái? | Chỉ gửi vùng hành chính thay vì tọa độ GPS khi đủ để chọn cơ sở |
| **Tần suất** | Có thu nhiều lần hơn nhu cầu? | Không gửi vị trí định kỳ khi người dùng chỉ cần tìm cơ sở một lần |
| **Phạm vi chủ thể/bản ghi** | Có tải toàn bộ người dùng thay vì nhóm đúng nhiệm vụ? | Nhân viên chỉ lấy lịch hẹn được phân công, không tải cả bảng khách hàng |
| **Người nhận** | Có dịch vụ, vai trò hoặc nhà cung cấp nhận dữ liệu không cần? | Analytics không nhận số điện thoại, ghi chú riêng tư hoặc token |
| **Thời gian lưu** | Có dữ liệu tồn tại sau mục đích và thời hạn được xác định? | Tệp trung gian/queue/cache được xử lý và hết hạn theo lịch |
| **Mục đích thứ cấp và suy luận** | Dữ liệu có bị dùng lại để tạo hồ sơ, quảng cáo hoặc kết luận nhạy cảm? | Không tự đưa lịch sử liên hệ hỗ trợ vào hệ thống profiling |

Những chiều này cần xét cùng nhau. Ví dụ, gửi vị trí **đã làm tròn** nhưng **mỗi giây suốt nhiều tháng** vẫn có thể tiết lộ lịch di chuyển; thay email bằng một mã ID ổn định rồi chuyển toàn bộ lịch sử cho nhiều đối tác vẫn tạo nguy cơ liên kết.

## 3. Biến nguyên tắc thành hợp đồng kiểm thử

Không thể kiểm thử một yêu cầu mơ hồ như “ứng dụng thu ít dữ liệu nhất có thể”. Hãy tạo **hợp đồng dữ liệu** nêu rõ trường nào được dùng trong chức năng nào, trạng thái nào và cho người nhận nào.

### 3.1. Mẫu ma trận truy vết

Giả sử một ứng dụng đặt lịch tư vấn cho phép chọn xác nhận qua **email hoặc SMS**:

| Mã | Mục đích | Trường tối thiểu | Điều kiện | Người nhận được phép | Thời hạn cần xác định |
| --- | --- | --- | --- | --- | --- |
| P-01 | Tạo lịch hẹn | service_code, slot_id | Người dùng xác nhận đặt lịch | Dịch vụ đặt lịch | Theo vòng đời lịch hẹn và nghĩa vụ liên quan |
| P-02 | Gửi xác nhận qua email | contact_email | Chỉ khi chọn email | Dịch vụ thông báo email được phê duyệt | Theo thời hạn cần gửi và xử lý giao nhận |
| P-03 | Gửi xác nhận qua SMS | contact_phone | Chỉ khi chọn SMS | Dịch vụ SMS được phê duyệt | Theo thời hạn cần gửi và xử lý giao nhận |
| P-04 | Đo số lượt đặt lịch | appointment_count theo ngày và loại dịch vụ | Báo cáo vận hành | Kho phân tích được cấp quyền | Theo chính sách báo cáo |
| P-05 | Chẩn đoán lỗi API | request_id, loại lỗi, thời điểm | Khi có sự cố kỹ thuật | Hệ thống giám sát được phân quyền | Theo thời hạn xử lý sự cố |

Trong ví dụ trên, **ngày sinh đầy đủ, định danh giấy tờ, vị trí GPS liên tục, toàn bộ danh bạ** không nằm trong hợp đồng của chức năng đặt lịch cơ bản. Nếu sản phẩm đề nghị thêm các trường này, phải chứng minh một mục đích mới và đánh giá lại thay vì tự đưa vào request.

### 3.2. Viết tiêu chí chấp nhận có thể kiểm chứng

Ví dụ:

> **Given** người dùng chọn xác nhận qua email và không nhập số điện thoại.  
> **When** người dùng hoàn tất đặt lịch.  
> **Then** request chỉ chứa trường đặt lịch bắt buộc và email; server không bắt buộc hoặc lưu phone; không gửi email tới hệ thống SMS hay analytics.

Và ca kiểm thử tiêu cực:

> **Given** client gửi thêm trường date_of_birth và precise_location ngoài hợp đồng.  
> **When** server xử lý yêu cầu.  
> **Then** server từ chối hoặc bỏ qua theo chính sách đã quy định, không lưu hay phát tán các trường thừa; lỗi trả về không phản chiếu giá trị nhạy cảm.

Không nhất thiết mọi API phải trả cùng một mã lỗi. **Kết quả mong đợi phải nhất quán với hợp đồng**: lựa chọn từ chối trường ngoài danh sách thường dễ kiểm chứng, còn nếu cho phép bỏ qua trường thừa thì phải xác nhận server không âm thầm lưu hoặc log chúng.

## 4. Lập sơ đồ đường dữ liệu để xác định điểm quan sát

Dữ liệu có thể bị thu thập quá mức trước khi đến cơ sở dữ liệu chính. Khi thiết kế phép thử, đánh dấu tất cả điểm dữ liệu đi qua:

~~~mermaid
flowchart LR
    A[Biểu mẫu / thiết bị] --> B[Request API]
    B --> C[Kiểm tra schema và mục đích]
    C --> D[(Dữ liệu nghiệp vụ)]
    C --> E[Event / queue]
    C --> F[Log / tracing]
    D --> G[Export / báo cáo]
    E --> H[Consumer / đối tác]
    D --> I[Backup / cache]
    G --> J[Analytics]
    H --> K[Kho dữ liệu phía nhận]
~~~

**Mỗi mũi tên là một điểm có thể cần phép thử.** Một trường bị bỏ khỏi cơ sở dữ liệu nghiệp vụ nhưng vẫn xuất hiện trong request body và log gateway đã làm phát sinh xử lý dữ liệu. Một API trả kết quả đã che trên UI nhưng chứa toàn bộ số điện thoại trong JSON vẫn lộ dữ liệu cho trình duyệt.

Nên ghi lại bốn thông tin cho từng điểm:

1. **Đầu vào nào** có thể đến điểm này?
2. **Chỉ những trường nào** được phép qua ranh giới đó?
3. **Ai** được quyền nhận/đọc và cho mục đích gì?
4. **Lưu bao lâu** và xóa/thu hồi bằng cơ chế nào?

Không dừng ở phần mềm tự phát triển: plugin, SDK analytics, crash reporter, thư viện ghi lỗi, tag manager và dịch vụ bên ngoài có thể phát sinh thêm luồng dữ liệu.

## 5. Chuẩn bị dữ liệu kiểm thử an toàn

Việc tìm rò rỉ **không được tạo ra một rò rỉ thật**. Dùng tài khoản, hồ sơ và định danh hoàn toàn giả lập trong môi trường được phép; tránh sao chép hồ sơ khách hàng thật vào máy phát triển hoặc công cụ ghi log kiểm thử.

### 5.1. Bộ fixture minh họa

~~~json
{
  "test_case_id": "MIN-BOOKING-042",
  "service_code": "CONSULT-01",
  "slot_id": "SLOT-DEMO-01",
  "contact_channel": "email",
  "contact_email": "minimization-canary-042@example.invalid",
  "extra_fields_not_needed": {
    "contact_phone": "000-555-0142",
    "date_of_birth": "DOB_CANARY_NOT_REQUIRED",
    "precise_location": "GPS_CANARY_NOT_REQUIRED",
    "private_note": "PRIVATE_NOTE_CANARY_042"
  }
}
~~~

Trong ví dụ, email dùng miền .invalid, các chuỗi canary không phải dữ liệu của người thật. Khi tạo trường thử có hình thức giống giấy tờ hoặc số điện thoại, cần tránh dùng một giá trị có thể trùng thông tin thực tế.

### 5.2. Vai trò của canary

**Canary** là chuỗi kiểm thử dễ nhận ra, giúp phát hiện dữ liệu “không nên có ở đây” trong request, event, tệp xuất, log, trace hoặc dữ liệu được chia sẻ. Nên tạo canary khác nhau cho từng nguồn để truy được đường phát tán.

Ví dụ: một trường ghi chú nhạy cảm giả có giá trị PRIVATE_NOTE_CANARY_042. Nếu sự kiện analytics hoặc thông điệp lỗi chứa chuỗi đó thì đây là bằng chứng thực nghiệm về luồng dữ liệu ngoài thiết kế.

Tuy nhiên, **không tìm thấy một chuỗi canary** chưa đủ để kết luận an toàn: dữ liệu có thể bị biến đổi, mã hóa biểu diễn, cắt đoạn, lưu trong định dạng nhị phân hoặc chỉ xuất hiện ở nhánh xử lý chưa chạy. Cần kết hợp kiểm thử hợp đồng trường, rà soát mã, dữ liệu đầu ra và cấu hình nhà cung cấp.

### 5.3. Quy tắc thực thi test

- Dùng **tài khoản và dữ liệu hư cấu**; không kích hoạt thu thập không cần thiết với người dùng thật.
- Chỉ thử trên hệ thống/thiết bị mà nhóm kiểm thử được phép quản lý; không cố truy cập dữ liệu của người khác.
- Không tắt bảo vệ production để “xem cho rõ” payload; dùng telemetry đã được phân quyền và môi trường kiểm thử phù hợp.
- Ticket lỗi nên mô tả **loại trường, đường phát tán, vai trò, mã chứng cứ** thay vì chép raw PII.
- Sau kiểm thử, dọn fixture và bản tạm theo quy trình; không để hệ thống báo cáo chứa dấu thử tồn tại không giới hạn.

## 6. Kiểm thử ở lớp biểu mẫu và ứng dụng khách

Mục tiêu ở lớp này là phát hiện **câu hỏi thu thập không cần thiết** và **dữ liệu bị gửi ngầm**.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| UI-01 | Người dùng không điền một trường tùy chọn | Chức năng không phụ thuộc trường đó vẫn hoàn tất |
| UI-02 | Người dùng chọn email làm kênh liên hệ | Không bắt buộc số điện thoại, không đưa phone vào payload |
| UI-03 | Người dùng từ chối quyền vị trí/camera | Chức năng không liên quan vẫn dùng được; không thu nguồn đó ngầm |
| UI-04 | Người dùng hủy thao tác giữa chừng | Dữ liệu nhập tạm được giữ/xóa theo mục đích và thời hạn định trước |
| UI-05 | Một trang hiển thị thông tin đã che | Phản hồi API và dữ liệu trình duyệt không mang giá trị đầy đủ nếu vai trò không được phép nhận |
| UI-06 | SDK chạy khi tải trang đầu tiên | Chỉ gửi trường và sự kiện phù hợp với mục đích/cơ chế lựa chọn đang có |
| UI-07 | Ứng dụng vào nền, thiết bị offline rồi kết nối lại | Không đồng bộ thêm dữ liệu hoặc gửi sự kiện tích lũy vượt mục đích |

Phép thử UI cần quan sát **network request, local storage, IndexedDB, cookie, cache, log ứng dụng và tệp tạm** trong phạm vi phù hợp. Một trường không hiển thị trên form vẫn có thể được tính từ thiết bị hoặc thư viện và gửi đi.

### Kiểm tra “thiết kế bắt người dùng cung cấp quá mức”

Hãy thử đi hết luồng nghiệp vụ bằng dữ liệu tối thiểu được định nghĩa. Nếu hệ thống buộc người dùng cung cấp ngày sinh hoặc địa chỉ mà hợp đồng không yêu cầu, test phải thất bại ngay cả khi API lưu dữ liệu an toàn. **Bảo mật tốt không làm việc thu thập thừa trở nên cần thiết.**

## 7. Kiểm thử API và logic server: chặn trường thừa ngay tại ranh giới

Server phải kiểm soát các trường được phép theo **chức năng, người dùng, quyền truy cập và mục đích**, không chỉ tin rằng giao diện đã ẩn những ô không cần thiết.

Các ca cần có:

- **Over-posting/mass assignment:** client gửi thêm các field không được phép, ví dụ is_admin, personal_id, health_note, marketing_profile.
- **Trường lồng nhau và mảng:** PII ẩn trong metadata, attachments, custom_fields hoặc danh sách con.
- **Trường được phép nhưng giá trị sai mục đích:** email được nhét vào slot_id hoặc correlation_id.
- **Endpoint cũ hoặc biến thể:** API v1, import CSV, batch update, tìm kiếm, phân trang và truy vấn GraphQL nếu có.
- **Lỗi xác thực/ủy quyền:** lỗi không phản chiếu nguyên request body hoặc dữ liệu cá nhân của đối tượng khác.
- **Khác vai trò:** nhân viên hỗ trợ, nhà phân tích, đối tác không nhận trường mà chỉ chủ tài khoản mới được xem.
- **Thu thập từ header:** Authorization token, IP, user-agent và thiết bị có thể bị sử dụng ngoài mục đích vận hành hợp lệ.

### 7.1. Ví dụ Python: allowlist theo kênh liên hệ

Đoạn mã minh họa sau chỉ nhằm dạy tư duy **xây dựng payload từ danh sách cho phép**. Trong sản phẩm thật, cần bổ sung kiểm tra định dạng, chiều dài, xác thực, giới hạn tốc độ, phân quyền, kiểm tra chống lạm dụng và xử lý các yêu cầu nghiệp vụ.

~~~python
ALLOWED_CHANNELS = {"email", "sms"}


def build_booking_payload(form: dict) -> dict:
    """Tạo payload theo mục đích; không sao chép toàn bộ form."""
    channel = form["contact_channel"]
    if channel not in ALLOWED_CHANNELS:
        raise ValueError("Unsupported contact channel")

    result = {
        "service_code": form["service_code"],
        "slot_id": form["slot_id"],
        "contact_channel": channel,
    }

    if channel == "email":
        result["contact_email"] = form["contact_email"]
    else:
        result["contact_phone"] = form["contact_phone"]
    return result


def test_email_booking_excludes_unneeded_fields():
    form = {
        "service_code": "CONSULT-01",
        "slot_id": "SLOT-DEMO-01",
        "contact_channel": "email",
        "contact_email": "minimization-canary-042@example.invalid",
        "contact_phone": "000-555-0142",
        "date_of_birth": "DOB_CANARY_NOT_REQUIRED",
        "precise_location": "GPS_CANARY_NOT_REQUIRED",
        "private_note": "PRIVATE_NOTE_CANARY_042",
    }
    payload = build_booking_payload(form)

    assert set(payload) == {
        "service_code", "slot_id", "contact_channel", "contact_email"
    }
    assert "contact_phone" not in payload
    assert "date_of_birth" not in payload
    assert "precise_location" not in payload
    assert "private_note" not in payload


def test_sms_booking_does_not_send_email():
    form = {
        "service_code": "CONSULT-01",
        "slot_id": "SLOT-DEMO-02",
        "contact_channel": "sms",
        "contact_phone": "000-555-0142",
        "contact_email": "unused@example.invalid",
    }
    payload = build_booking_payload(form)

    assert set(payload) == {
        "service_code", "slot_id", "contact_channel", "contact_phone"
    }
    assert "contact_email" not in payload
~~~

**Hạn chế quan trọng:** đoạn mã chỉ chứng minh hàm tạo payload không sao chép field thừa. Nếu client vẫn gửi nguyên form trước khi gọi hàm, hoặc server ghi log raw request trước khi lọc, việc thu thập đã xảy ra. Cần kiểm thử từ **đầu vào mạng tới lưu trữ và chia sẻ**.

### 7.2. Ví dụ kiểm thử tích hợp phía server

Giả sử hợp đồng API quy định từ chối trường ngoài danh sách bằng HTTP 422. Với các fixture api_client và test_db do dự án cung cấp:

~~~python
def test_server_rejects_extra_personal_fields(api_client, test_db):
    payload = {
        "service_code": "CONSULT-01",
        "slot_id": "SLOT-DEMO-01",
        "contact_channel": "email",
        "contact_email": "minimization-canary-042@example.invalid",
        "date_of_birth": "DOB_CANARY_NOT_REQUIRED",
        "private_note": "PRIVATE_NOTE_CANARY_042",
    }

    response = api_client.post("/appointments", json=payload)

    assert response.status_code == 422
    assert "PRIVATE_NOTE_CANARY_042" not in response.text
    assert not test_db.find_appointment_by_email(
        "minimization-canary-042@example.invalid"
    )
~~~

Đây là **mẫu kiểm thử minh họa**, không phải mã có thể chạy ngay: fixture, URL, database helper và chính sách trả lỗi phải được triển khai trong hệ thống thực tế. Cần kiểm tra thêm gateway log, queue, telemetry và dữ liệu được lưu khi server xử lý lỗi. Việc API trả 422 chưa chứng minh các tầng trước đó không ghi dữ liệu.

## 8. Kiểm thử lưu trữ: bản ghi, bản sao và dữ liệu dẫn xuất

Ngay cả khi API chỉ trả trường phù hợp, dữ liệu thừa vẫn có thể đến kho khác qua import, tác vụ nền hoặc pipeline phân tích.

### Các điểm cần đối chiếu

| Nơi lưu | Dạng xử lý vượt mục đích | Phép kiểm chứng |
| --- | --- | --- |
| Cơ sở dữ liệu nghiệp vụ | Lưu phone/email đồng thời dù người dùng chỉ chọn một kênh | Đối chiếu bản ghi được tạo với hợp đồng theo trạng thái |
| Bảng staging/outbox | Lưu nguyên request body để xử lý lại | Kiểm tra schema, dữ liệu mẫu và retention |
| Cache | Giữ hồ sơ đầy đủ, dữ liệu sau thu hồi quyền | Kiểm tra khóa, TTL, vô hiệu hóa và người đọc |
| Event/message queue | Fan-out dữ liệu cá nhân cho các consumer không cần | Kiểm tra payload, header, topic ACL và DLQ |
| Data warehouse | Đổ nguyên bảng người dùng vào mọi dataset | Kiểm tra bảng đích, độ hạt, quyền và số lần đồng bộ |
| Log/tracing | Ghi raw request, token, URL có dữ liệu riêng tư | Gửi canary trong test và truy dấu ở sink có quyền |
| Backup/snapshot | Giữ bản sao lâu hơn mục đích đã xác định | Đối chiếu chính sách, khả năng khôi phục và lịch hết hạn |
| Export/báo cáo | Có cột ẩn, sheet phụ, metadata hoặc ID liên kết | Mở tệp thật trong test và rà soát mọi dữ liệu phát hành |

**Tối thiểu hóa ở lưu trữ** không chỉ là xóa trường khỏi bảng chính. Phải có danh mục nơi dữ liệu có thể xuất hiện, bao gồm bản sao kỹ thuật và dữ liệu suy ra.

### Kiểm tra sự vắng mặt tại kho đích

Nếu thiết kế quy định không lưu date_of_birth trong bảng đặt lịch, test cần xác minh cả schema và bản ghi được tạo. Trường không hiện trong phản hồi API vẫn có thể được server giữ lại. Đối với kho dữ liệu lớn, dùng **dữ liệu giả và truy vấn trong phạm vi kiểm thử**; tránh quét hoặc xuất toàn bộ hồ sơ production để tìm một mẫu.

## 9. Kiểm thử analytics, SDK, AI và bên thứ ba

Hoạt động phân tích thường là nơi xuất hiện sự khác biệt giữa “cần cho tính năng” và “có ích cho doanh nghiệp”. Một công cụ analytics có thể thu IP, device ID, danh tính tài khoản, URL, tên sự kiện và các thuộc tính tự động mà nhóm sản phẩm không khai báo trong thiết kế.

### 9.1. Hỏi dữ liệu nào thực sự phục vụ chỉ số

| Mục tiêu | Phương án thu thập quá mức | Phương án ít dữ liệu hơn |
| --- | --- | --- |
| Đếm số lượt đặt lịch theo loại dịch vụ | Gửi email, số điện thoại, địa chỉ, ghi chú của từng lịch | Số lượt theo dịch vụ/ngày ở mức nhóm phù hợp |
| Đo lỗi ứng dụng | Gửi nguyên request body và thông tin xác thực vào crash report | Mã lỗi, request ID không chứa PII, phiên bản ứng dụng, thời gian |
| Đánh giá hành trình người dùng | Session replay ghi màn hình, biểu mẫu và con trỏ từng người | Sự kiện tối thiểu hoặc số liệu tổng hợp theo mục đích |
| Tối ưu quảng cáo | Chia sẻ danh sách người đặt lịch cho nền tảng quảng cáo | Xem xét không chia sẻ dữ liệu cá nhân; chỉ xử lý theo mục đích và điều kiện được phép |
| Huấn luyện mô hình | Chuyển bản ghi hỗ trợ chứa thông tin riêng tư cho dịch vụ AI bên ngoài | Giảm trường, dùng dữ liệu giả lập/đã đánh giá biến đổi, kiểm soát mục đích và nhà cung cấp |

Nếu sử dụng dữ liệu tổng hợp, cần đánh giá **nhóm quá nhỏ**, lát cắt chồng lấn, suy luận và khả năng liên kết với nguồn khác. Báo cáo không chứa tên vẫn có thể làm lộ kết quả của một người nếu chỉ có một người thuộc nhóm.

### 9.2. Kiểm thử hành vi thực tế của SDK

1. Khởi động ứng dụng từ trạng thái sạch với tài khoản thử.
2. Quan sát request tới các miền và endpoint của nhà cung cấp trong phạm vi cho phép.
3. So sánh payload với danh mục mục đích, trường và điều kiện kích hoạt được phê duyệt.
4. Thử các trạng thái đồng ý/từ chối hoặc tùy chọn liên quan khi quy định yêu cầu; kiểm tra không gửi sự kiện ngoài mục đích khi bị từ chối.
5. Kiểm tra các trạng thái lỗi, retry và hàng đợi sự kiện ngoại tuyến để phát hiện dữ liệu gửi muộn.
6. Rà soát **server-side tracking**: việc không nhìn thấy pixel từ trình duyệt không có nghĩa server không gửi sự kiện tới đối tác.

Việc một SDK được cài đặt trong ứng dụng hoặc một nhà cung cấp tuyên bố “privacy-friendly” không phải bằng chứng rằng cấu hình thực tế thu thập tối thiểu. Phải kiểm chứng theo phiên bản và môi trường triển khai.

## 10. Kiểm thử retention và xóa: tối thiểu hóa theo thời gian

Một dữ liệu từng cần thiết có thể trở thành **không còn cần thiết** sau khi công việc hoàn tất. Kiểm thử cần chứng minh việc giới hạn lưu trữ không chỉ tồn tại trên tài liệu.

### 10.1. Phân loại các thời điểm

- **Tạo dữ liệu:** khi đặt lịch, gửi biểu mẫu hoặc phát event.
- **Hoàn thành mục đích:** khi gửi xác nhận, hủy lịch hoặc kết thúc nhiệm vụ.
- **Bắt đầu thời hạn lưu tiếp theo:** nếu còn nghĩa vụ được phép giữ, cần nêu cơ sở và phạm vi.
- **Đủ điều kiện xóa/biến đổi:** khi đã hết mục đích và không có lý do tiếp tục giữ.
- **Hoàn tất ở các bản sao:** dữ liệu ở cache, queue, log, export, backup được xử lý theo chính sách và khả năng kỹ thuật đã công bố.

Không đưa ra một thời hạn chung như “30 ngày cho mọi dữ liệu”. Mỗi hệ thống phải thiết lập thời hạn dựa trên mục đích và nghĩa vụ cụ thể; giá trị trong ví dụ chỉ để minh họa phương pháp kiểm tra.

### 10.2. Ví dụ kiểm tra bản ghi quá hạn với SQL

Giả sử môi trường thử có chính sách minh họa **xóa request tạm sau 7 ngày kể từ khi trạng thái completed được ghi nhận**, trừ những bản ghi thuộc diện giữ hợp lệ. Kiểm tra ứng viên xóa:

~~~sql
-- DỮ LIỆU GIẢ TRONG MÔI TRƯỜNG KIỂM THỬ.
-- Đây là truy vấn tìm ứng viên kiểm tra, không tự xóa dữ liệu.
SELECT request_id, completed_at
FROM temporary_appointment_requests
WHERE state = 'completed'
  AND retention_hold = FALSE
  AND completed_at < CURRENT_TIMESTAMP - INTERVAL '7 days';
~~~

Nếu chính sách quy định job đã chạy và mọi bản ghi đủ điều kiện phải được xóa, danh sách còn lại cần được điều tra. Tuy nhiên, **truy vấn không trả dòng** chưa chứng minh mọi bản sao đã biến mất: dữ liệu có thể ở cache, DLQ, snapshot, log, export hoặc nơi khác. Tên bảng/cột và chính sách 7 ngày ở đây đều hư cấu.

### 10.3. Thử ranh giới thời gian và ngoại lệ

- Trước thời điểm hết hạn một chút, dữ liệu cần thiết vẫn được giữ nếu chính sách cho phép.
- Sau khi hết hạn và đã qua lịch thực thi job, bản ghi đủ điều kiện không còn ở kho hoạt động.
- Trường hợp dữ liệu đang có **legal hold/nghĩa vụ lưu giữ** được xử lý đúng phạm vi; không dùng nhãn “hold” để giữ vô thời hạn mà thiếu chủ sở hữu.
- Khi cache/backup được khôi phục, quy tắc xóa và trạng thái quyền hiện hành phải được áp dụng phù hợp, tránh “hồi sinh” dữ liệu không còn được phép dùng.
- Với yêu cầu xóa hợp lệ của chủ thể dữ liệu, phải theo dõi người nhận và trạng thái downstream, không chỉ xóa một hàng nguồn.

**Lưu ý:** backup bất biến có thể có vòng đời riêng; nghĩa vụ và giải pháp xử lý phụ thuộc quy định và kiến trúc. Không tuyên bố xóa tức thì trên mọi bản sao nếu thực tế chưa kiểm chứng.

## 11. Kỹ thuật kiểm thử tiêu cực và tình huống biên

Các lỗi thu thập thừa thường xuất hiện ở nhánh ít được chạy hoặc khi hệ thống thay đổi.

| Tình huống biên | Rủi ro | Phép thử |
| --- | --- | --- |
| Người dùng chuyển kênh liên hệ từ SMS sang email | Phone vẫn còn trong payload hoặc bản ghi dù không cần | Thử chuyển nhiều lần; kiểm tra request cuối, storage và kênh gửi |
| Người dùng bỏ dở biểu mẫu | Cache giữ trường nhập dở lâu hoặc đồng bộ sang analytics | Đóng trang, mất kết nối, đăng xuất; kiểm tra dữ liệu tạm |
| Thêm trường mới vào model | Serializer tự phát tán trường tới API/event | Contract test dùng allowlist, từ chối field ngoài schema |
| API lỗi xác thực hoặc validation | Log phản chiếu raw request chứa PII | Gửi canary, quan sát response và log trong test |
| Retry/job nền | Message bị lặp, lưu nhiều bản sao hoặc chứa trường không còn cần | Kích hoạt retry có kiểm soát; kiểm tra idempotency và retention |
| Đổi vai trò nhân viên | Quyền cũ còn cho phép tải quá nhiều bản ghi | Thu hồi/quyền mới, kiểm tra cache, API và export |
| Tính năng tìm kiếm | Danh sách kết quả trả quá nhiều thông tin | Kiểm tra phân trang, phạm vi và field theo role |
| Nhúng bên thứ ba hoặc cập nhật SDK | Mặc định bổ sung các trường telemetry | Kiểm tra thay đổi bản phát hành và request thực tế |
| Người dùng rút lựa chọn | Luồng analytics vẫn gửi sự kiện trong bộ đệm | Thử ngừng và tái tải ứng dụng, đối chiếu request |
| Dữ liệu nhóm nhỏ | Suy ra kết quả cá nhân từ báo cáo tổng hợp | Kiểm tra lát cắt, truy vấn liên tiếp và dữ liệu phụ trợ |

### “Không thấy trên giao diện” không phải bằng chứng

Một trường có thể bị ẩn bằng CSS hoặc không được hiển thị ở HTML nhưng vẫn có trong JSON API. Tương tự, mã hóa khi truyền không chứng minh nội dung truyền là tối thiểu; nó chỉ bảo vệ một lớp đường truyền. Các test phải phân biệt **bảo vệ khỏi đọc trộm** và **không xử lý dữ liệu thừa ngay từ đầu**.

## 12. Tổ chức tự động hóa và cổng kiểm soát trước phát hành

Một bộ test hiệu quả thường có nhiều lớp:

| Lớp kiểm thử | Nội dung nên tự động hóa | Giới hạn |
| --- | --- | --- |
| **Unit test** | Hàm allowlist, logic điều kiện, tính toán độ hạt, redaction | Không chứng minh request/SDK ngoài hàm không thu thêm dữ liệu |
| **Contract/schema test** | Những field được phép theo API/event/consumer và vai trò | Không tự phân biệt giá trị có PII bị nhét vào field hợp lệ |
| **Integration test** | Dữ liệu đi từ request đến database, queue, log, export | Phải cấu hình đủ dịch vụ, fake provider và nhánh lỗi |
| **End-to-end test** | Trạng thái người dùng, quyền thiết bị, network request, SDK | Phụ thuộc nền tảng/phiên bản, có thể tốn thời gian |
| **Data pipeline test** | Field, granularity, join, consumer, retention và bản sao | Cần kiểm tra hành vi thực tế ngoài schema |
| **Kiểm tra định kỳ vận hành** | Dấu canary trong telemetry được phép, danh mục SDK, job xóa, quyền truy cập | Không thay thế điều tra hoặc đánh giá yêu cầu mới |

### Khi nào nên chặn phát hành?

Nên có tiêu chí chặn rõ ràng, ví dụ:

- Luồng hiện hành bắt buộc thu một trường nhạy cảm **chưa có mục đích/căn cứ được phê duyệt**.
- API gửi nguyên hồ sơ hoặc trường không cần sang consumer, SDK hay đối tác ngoài hợp đồng.
- Phát hiện canary nhạy cảm trong log/tracing mà nơi nhận không được phép xử lý.
- Thay đổi schema làm mở rộng dữ liệu nhưng chưa có đánh giá người nhận, quyền và thời hạn.
- Job lưu/xóa không đáp ứng yêu cầu đã được xác định mà chưa có biện pháp kiểm soát thay thế.

Mức độ ưu tiên cần xem xét **độ nhạy, phạm vi chủ thể, người nhận, khả năng nhận dạng, thời gian lộ và khả năng gây hại**; không quyết định chỉ bằng số trường dư.

## 13. Báo cáo phát hiện mà không tạo thêm rủi ro

Ticket về lỗi tối thiểu hóa phải giúp đội kỹ thuật **tái hiện và sửa nguyên nhân** nhưng không tự trở thành kho chứa PII.

| Trường của ticket | Ví dụ giả lập |
| --- | --- |
| Mã phát hiện | MIN-API-017 |
| Mục đích | Tạo lịch hẹn, xác nhận qua email |
| Đầu ra vượt hợp đồng | contact_phone và date_of_birth trong event analytics |
| Điểm quan sát | Event sink test, phiên bản 1.4.0 |
| Điều kiện tái hiện | Chuyển kênh liên hệ từ SMS sang email rồi xác nhận |
| Kết quả mong đợi | Chỉ gửi loại dịch vụ, slot và chỉ số phân tích phù hợp |
| Kết quả thực tế | Consumer analytics nhận giá trị canary của hai trường không cần |
| Mức độ ảnh hưởng | Đánh giá theo dữ liệu thực tế/đối tượng/bên nhận trước khi xếp ưu tiên |
| Bằng chứng | ID sự kiện test và đường dẫn kho bằng chứng giới hạn quyền |
| Khắc phục và xác minh | Sửa serializer, contract test và kiểm tra lại request/event/log |

Không đính kèm toàn bộ request/response có dữ liệu thật vào ticket. Nếu cần mẫu, dùng **dữ liệu giả lập** và trỏ tới bằng chứng được phân quyền. Rà soát cả quyền của người đọc ticket và thời hạn lưu báo cáo lỗi.

### Cách diễn đạt kết luận

- **Có cơ sở:** “Trong phiên kiểm thử T-042, event analytics chứa trường private_note ngoài hợp đồng.”
- **Không đủ cơ sở:** “Toàn hệ thống đã rò rỉ tất cả hồ sơ.”
- **Có giới hạn rõ:** “Không phát hiện canary ở API, event và log đã kiểm tra; chưa bao phủ các bản backup và provider ngoài môi trường test.”

Mọi phép thử đều có **phạm vi bao phủ**, tỷ lệ phát hiện sai và khả năng bỏ sót. Kết quả PASS là bằng chứng trong phạm vi đã định nghĩa, không phải giấy chứng nhận tuân thủ quyền riêng tư tuyệt đối.

## 14. Bài tập tổng hợp: kiểm thử luồng đặt lịch

**Bối cảnh:** một ứng dụng đặt lịch trực tuyến hỗ trợ hai kênh xác nhận. Người dùng chọn email nhưng giao diện vẫn tải SDK vị trí, request gửi cả phone và date_of_birth; server lưu nguyên request vào bảng staging; dữ liệu analytics chứa email và location; bản ghi staging được giữ không có thời hạn.

### Yêu cầu bài tập

1. Chỉ ra **các chiều tối thiểu hóa** đang bị vi phạm hoặc cần điều tra.
2. Lập ma trận các điểm quan sát: trình duyệt, request, server, staging, analytics, log và backup.
3. Đề xuất ít nhất **sáu ca kiểm thử** có Given/When/Then, gồm một ca khi thiếu thông tin không cần thiết, một ca gửi field thừa và một ca kiểm tra thời hạn.
4. Đề xuất thay đổi hợp đồng API và luồng xử lý để chỉ dùng email khi người dùng chọn email.
5. Xác định bằng chứng cần thu thập và cách tránh chép dữ liệu thật vào ticket.

### Gợi ý lời giải

| Phát hiện | Ca kiểm thử đề xuất | Sửa ở đâu? |
| --- | --- | --- |
| UI vẫn lấy vị trí | Từ chối quyền vị trí, đặt lịch email vẫn thành công và không gửi location | Quyền thiết bị/SDK và logic front-end |
| Gửi phone dù kênh email | Gửi email, quan sát payload không có phone | Builder payload theo kênh |
| Gửi ngày sinh không cần | Gửi payload có date_of_birth, API từ chối/không lưu theo hợp đồng | Schema validation và controller |
| Staging giữ nguyên request | Tạo lịch hẹn bằng fixture có canary, kiểm tra bảng staging không chứa trường ngoài hợp đồng | Tác vụ nền, outbox/staging serializer |
| Analytics có email/vị trí | Thử luồng email và xem event analytics chỉ có chỉ số phù hợp | Tracking plan, SDK hoặc server-side event |
| Không có retention | Tạo bản ghi giả đủ điều kiện hết hạn, chạy job thử và xác minh bản hoạt động đã xóa | Chính sách retention, scheduler và kiểm thử khôi phục |
| Lỗi server ghi raw request | Gây validation error có kiểm soát, kiểm tra log/trace không phản chiếu canary | Logging và error handler |

**Lưu ý:** không nên “sửa” bằng cách chỉ xóa trường khỏi màn hình báo cáo cuối cùng, vì request, staging, log và các consumer có thể đã nhận bản sao. Cần ưu tiên loại dữ liệu ở **điểm thu thập và điểm phát tán sớm nhất** phù hợp kiến trúc.

## 15. Checklist trước khi chấp nhận một luồng dữ liệu

- [ ] Mỗi trường, sự kiện và nguồn dữ liệu có **mục đích cụ thể**, bên nhận và chủ sở hữu.
- [ ] Có bằng chứng giải thích vì sao không thể đạt mục đích với ít trường hoặc độ chi tiết thấp hơn.
- [ ] Biểu mẫu không bắt người dùng cung cấp dữ liệu không cần; quyền camera/vị trí/danh bạ chỉ yêu cầu đúng chức năng.
- [ ] Các trạng thái người dùng khác nhau không làm thu thập thêm dữ liệu một cách ngầm định.
- [ ] Request API và phản hồi theo vai trò không chứa trường ngoài hợp đồng; server chống over-posting/mass assignment.
- [ ] Event, queue, DLQ, cache, outbox và kho phân tích được kiểm tra theo mục đích của consumer.
- [ ] Log, tracing, crash report và telemetry không chứa bí mật hoặc PII vượt phạm vi cần thiết.
- [ ] SDK, AI và bên thứ ba được kiểm tra ở hành vi thực tế, kể cả luồng server-side.
- [ ] Analytics và dữ liệu tổng hợp được đánh giá về độ hạt, nhóm nhỏ và khả năng suy luận/tái nhận dạng.
- [ ] Có thời hạn lưu, quy trình xóa/biến đổi và xử lý bản sao, backup, khôi phục theo chính sách.
- [ ] Việc rút lựa chọn hoặc thực hiện quyền dữ liệu hợp lệ được kiểm thử ở các hệ thống liên quan.
- [ ] Bộ test sử dụng fixture/canary hư cấu; báo cáo lỗi và bằng chứng không tạo điểm lộ mới.
- [ ] Thay đổi model/schema, SDK, mục đích hoặc đối tác phải kích hoạt kiểm thử hồi quy và rà soát riêng tư.
- [ ] Các lỗi vượt hợp đồng nghiêm trọng được xử lý trước phát hành; ngoại lệ có người phê duyệt và biện pháp giảm rủi ro.
- [ ] Kết luận kiểm thử ghi rõ phạm vi, trường hợp chưa bao phủ và người chịu trách nhiệm theo dõi.

**Ghi nhớ:** một hệ thống chỉ thực sự thực hiện **data minimization** khi có thể chứng minh **đúng dữ liệu, đúng độ chi tiết, đúng đối tượng, đúng bên nhận và đúng thời hạn** cho từng mục đích. Kiểm thử tốt phải theo dữ liệu qua toàn bộ luồng xử lý, bao gồm những nơi người dùng không nhìn thấy. Mục tiêu không chỉ là phát hiện dữ liệu thừa, mà là đưa kết quả kiểm thử trở lại thiết kế Privacy by Design để loại bỏ nhu cầu thu thập và phát tán không cần thiết ngay từ đầu.
