# Kiểm thử dữ liệu nhạy cảm bị lộ

Ứng dụng có thể mã hóa cơ sở dữ liệu, dùng HTTPS và che một phần số điện thoại trên giao diện nhưng vẫn làm lộ dữ liệu nhạy cảm qua API, log, thông báo lỗi, bản xuất CSV hoặc công cụ phân tích. Vì vậy, **kiểm thử rò rỉ dữ liệu** cần xem xét toàn bộ đường đi của dữ liệu, từ lúc được thu thập, xử lý, hiển thị, chia sẻ cho tới khi lưu giữ và xóa.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề này gắn trực tiếp với tư duy **Privacy by Design**: xác định mục đích sử dụng, giảm thu thập, giới hạn người nhận, minh bạch với chủ thể dữ liệu và bảo vệ dữ liệu trong toàn bộ vòng đời. Kiểm thử giúp xác nhận các cam kết đó có được thực thi ở từng ranh giới truy cập hay không.

Sau bài học, người học có thể:

- Nhận diện dữ liệu và đường truyền có nguy cơ làm lộ thông tin cá nhân, thông tin nhạy cảm hoặc bí mật xác thực.
- Thiết kế tình huống kiểm thử cho mã hóa, che giấu, phân quyền, API, log, báo cáo và dữ liệu xuất.
- Dùng **dữ liệu giả lập có dấu nhận diện (canary)** để tìm đường rò rỉ mà không đưa dữ liệu thật vào môi trường kiểm thử.
- Phân biệt kết quả kiểm tra theo mẫu với bằng chứng bảo vệ thực tế; giảm bỏ sót và báo động giả.
- Ghi nhận, phân loại và xử lý phát hiện theo mức độ ảnh hưởng đến quyền riêng tư.

## 1. Hiểu đúng “dữ liệu nhạy cảm bị lộ”

Một dữ liệu được coi là **bị lộ trong bối cảnh kiểm thử** khi người, hệ thống, vai trò hoặc kênh **không được phép** có thể nhìn thấy, suy ra, tải xuống hay tiếp tục truy cập dữ liệu vượt quá mục đích sử dụng đã được phê duyệt. Dữ liệu không nhất thiết phải xuất hiện trên Internet công khai mới tạo thành sự cố: một nhân viên hỗ trợ nhìn thấy thông tin thanh toán đầy đủ dù chỉ cần bốn chữ số cuối cũng là tín hiệu phải điều tra.

Ví dụ về những nhóm cần được xem xét:

| Nhóm | Ví dụ | Rủi ro nếu lộ |
| --- | --- | --- |
| Định danh cá nhân | Họ tên đi kèm mã khách hàng, email, số điện thoại, số giấy tờ định danh | Nhận dạng, liên hệ trái phép, giả mạo |
| Dữ liệu cá nhân có tính riêng tư cao | Thông tin sức khỏe, vị trí chính xác, dữ liệu sinh trắc học, thông tin tài chính, dữ liệu của trẻ em | Tổn hại riêng tư, phân biệt đối xử, gian lận |
| Thông tin xác thực | Mật khẩu, access token, refresh token, API key, khóa mã hóa | Chiếm quyền truy cập, mở rộng sự cố |
| Dữ liệu có thể liên kết | Định danh thiết bị, mã giả danh ổn định, lịch sử sự kiện có dấu thời gian chi tiết | Theo dõi và tái nhận dạng |
| Dữ liệu suy ra | Nhóm khách hàng, điểm rủi ro, kết quả dự đoán, thuộc tính rút ra từ hành vi | Tiết lộ thông tin riêng tư dù không chứa định danh trực tiếp |

Mức độ “nhạy cảm” phụ thuộc vào ngữ cảnh, nội dung và quy định áp dụng. Một chuỗi riêng lẻ có thể ít rủi ro, nhưng khi ghép với thời gian, vị trí và thông tin khác có thể nhận dạng một người. Do đó không nên dựa vào tên cột hoặc danh sách mẫu cố định để kết luận dữ liệu an toàn.

### Bốn câu hỏi cốt lõi cho mỗi phép thử

1. **Dữ liệu nào?** Trường nào là bí mật, dữ liệu cá nhân, dữ liệu gần định danh hoặc dẫn xuất nhạy cảm?
2. **Ai được thấy?** Chủ thể, người hỗ trợ, nhà phân tích, đối tác, người dùng chưa xác thực hay hệ thống quan sát?
3. **Được thấy ở mức nào?** Đầy đủ, che một phần, mã giả, thống kê tổng hợp hay hoàn toàn không được xuất hiện?
4. **Qua kênh nào và trong bao lâu?** UI, API, log, hàng đợi, bộ nhớ đệm, bộ lưu trữ, tệp tải xuống, sao lưu, email và thời hạn xóa?

Một phép thử đúng phải nêu rõ **người nhận – bối cảnh – dữ liệu – kết quả mong đợi**. Ví dụ: “Nhân viên hỗ trợ chỉ thấy bốn chữ số cuối của số điện thoại trong màn hình xử lý yêu cầu và trong JSON mà màn hình gọi; không nhận toàn bộ số để che ở trình duyệt.”

## 2. Mã hóa và che giấu bảo vệ những ranh giới khác nhau

Mã hóa và che giấu dữ liệu thường được dùng cùng nhau nhưng giải quyết các vấn đề khác nhau.

| Biện pháp | Chức năng chính | Cần kiểm thử điều gì? | Không thể tự bảo đảm điều gì? |
| --- | --- | --- | --- |
| **Mã hóa khi truyền** (TLS) | Giảm khả năng đọc trộm nội dung trên đường truyền | Kết nối và giao thức được yêu cầu, chứng chỉ hợp lệ, không có endpoint truyền dữ liệu nhạy cảm qua HTTP không bảo vệ | Phía nhận hợp lệ vẫn có thể ghi log hoặc trả dữ liệu quá mức |
| **Mã hóa khi lưu** | Bảo vệ dữ liệu lưu trữ trước một số kiểu truy cập trái phép vào đĩa, bản sao hoặc thiết bị | Dữ liệu và bản sao lưu thuộc phạm vi mã hóa, khóa được quản lý, phân quyền giải mã hợp lý | Người hoặc ứng dụng có quyền giải mã vẫn có thể xem dữ liệu gốc |
| **Mã hóa ở cấp trường** | Bảo vệ trường cụ thể trong tầng ứng dụng hoặc kho dữ liệu | Quyền giải mã, vòng đời khóa, dữ liệu không bị lộ sau giải mã ở các đầu ra | Không thay thế phân quyền nghiệp vụ |
| **Che giấu dữ liệu** (masking/redaction) | Giảm thông tin được hiển thị hoặc truyền cho người nhận | Dữ liệu ở **phản hồi API, bản xuất, log** đã được che hoặc loại bỏ đúng quy tắc | Chỉ che bằng CSS/JavaScript vẫn có thể để nguyên giá trị trong phản hồi mạng |
| **Tokenization/giả danh hóa** | Thay định danh bằng mã tham chiếu để giới hạn chia sẻ trực tiếp | Kho ánh xạ, khả năng đảo ngược và khả năng liên kết được bảo vệ | Mã ổn định vẫn có thể theo dõi một người |
| **Tổng hợp và giảm độ chi tiết** | Trả số liệu ở mức nhóm thay vì từng cá nhân | Không thể lộ nhóm quá nhỏ hoặc suy ngược qua nhiều bảng | Một báo cáo tổng hợp không tự động trở thành dữ liệu ẩn danh |

**Nguyên tắc kiểm thử:** nơi nào dữ liệu được **giải mã**, **biến đổi**, **ghi nhận**, **xuất** hoặc **chuyển cho vai trò khác**, nơi đó phải có phép thử quyền riêng tư phù hợp.

Ví dụ, cơ sở dữ liệu được mã hóa ở trạng thái lưu không chứng minh rằng API đọc hồ sơ an toàn. API vẫn có thể gửi nguyên số giấy tờ định danh cho tài khoản không đủ quyền. Ngược lại, dữ liệu được che trên giao diện chưa đủ nếu nội dung JSON, thuộc tính HTML, log trình duyệt hoặc tệp tải xuống vẫn chứa giá trị gốc.

## 3. Lập bản đồ đường đi dữ liệu và các điểm có thể lộ

Để tránh chỉ kiểm tra trang hiển thị, hãy bắt đầu với luồng dữ liệu thực tế:

~~~mermaid
flowchart LR
    A[Thu thập dữ liệu] --> B[API tiếp nhận]
    B --> C[(Kho dữ liệu được bảo vệ)]
    C --> D[Ứng dụng xử lý và giải mã có kiểm soát]
    D --> E[API trả kết quả]
    D --> F[Log và giám sát]
    D --> G[Phân tích và báo cáo]
    E --> H[Giao diện và ứng dụng khách]
    G --> I[Xuất tệp và chia sẻ đối tác]
    C --> J[Sao lưu và lưu trữ dài hạn]
~~~

Đặt kiểm tra ở cả **đường đi chính** và **đường đi phụ**:

| Điểm kiểm tra | Câu hỏi phải trả lời | Phép thử tiêu biểu |
| --- | --- | --- |
| Biểu mẫu, ứng dụng khách | Dữ liệu nhập có được thu thập tối thiểu và gửi qua kênh bảo vệ không? | Kiểm tra payload gửi đi, điều kiện thông báo/đồng ý và giao thức |
| API nội bộ/công khai | Có trả trường nhạy cảm cho vai trò không được phép không? | Thử vai trò, trường lồng nhau, phân trang, tìm kiếm, endpoint cũ |
| UI | Có che dữ liệu đúng vai trò và tránh đưa giá trị gốc vào HTML/JavaScript không? | So sánh giao diện với phản hồi API và dữ liệu trình duyệt được tạo ra |
| Log, APM, tracing | Giá trị gốc có bị ghi vào sự kiện, thẻ tag, breadcrumb, payload hoặc lỗi không? | Gửi sự kiện dùng canary rồi tìm trên toàn bộ đường log và trace |
| Cơ sở dữ liệu, kho đối tượng | Người không có quyền có đọc được bản ghi rõ hoặc giải mã không? | Kiểm tra quyền, cấu hình mã hóa, tài khoản dịch vụ và đường đọc |
| Tác vụ nền, hàng đợi | Tin nhắn có chứa dữ liệu không cần thiết, tồn đọng hoặc bị đưa vào dead-letter queue không? | Kiểm tra mẫu payload, quyền, thời hạn lưu và retry |
| Export, báo cáo, chia sẻ | Có đưa nguyên dữ liệu cá nhân sang CSV, Excel, JSON, email hoặc đối tác không? | Kiểm tra tệp thực tế, metadata, ô ẩn, tab phụ và quyền tải |
| Cache, sao lưu, bản tạm | Khi thu hồi quyền hoặc xóa dữ liệu, bản sao có còn xuất hiện ngoài chính sách không? | Kiểm tra vô hiệu hóa cache, lưu giữ, vòng đời sao lưu và hạn chế phục hồi |

Các hệ thống có thể chấp nhận **mức độ hiển thị khác nhau cho từng bên nhận**. Vì vậy, quy tắc chặn dữ liệu phải xuất phát từ hợp đồng API và mô hình quyền, thay vì quy tắc “không bao giờ có trường email” áp dụng cho mọi luồng.

## 4. Thiết kế bộ dữ liệu kiểm thử an toàn

**Không đưa dữ liệu cá nhân thật vào bài test để cố tình tạo rò rỉ.** Dùng hồ sơ hư cấu, các giá trị minh họa và môi trường đã được phê duyệt. Chuẩn bị dữ liệu đủ đặc trưng để phát hiện lộ lọt qua nhiều định dạng.

Ví dụ cho một tài khoản thử nghiệm do nhóm kiểm thử kiểm soát:

~~~json
{
  "test_subject_id": "qa-subject-042",
  "email": "privacy-canary-042@example.invalid",
  "phone": "000-555-0142",
  "address": "DIA_CHI_GIA_LAP_042",
  "private_note": "CANARY_PRIVATE_NOTE_042",
  "test_token": "FAKE_TEST_TOKEN_CANARY_042"
}
~~~

Các giá trị này là **giả lập**, không được dùng làm thông tin đăng nhập thật. Tên miền .invalid giúp thể hiện rõ email mẫu không phải địa chỉ nhận thư thực tế. Nếu thử định dạng số giấy tờ hoặc số điện thoại của một quốc gia, hãy sử dụng dải/giá trị dành cho thử nghiệm khi có, tránh trùng một người thật.

### Cách dùng canary

1. **Gắn dấu có thể nhận ra:** tạo chuỗi khác nhau cho email, địa chỉ, ghi chú; không dùng bí mật thật.
2. **Nạp vào đường đi được phép:** tạo hồ sơ thử trong môi trường kiểm thử, hoặc một tài khoản thử nghiệm đã được phê duyệt trong phạm vi kiểm thử production hạn chế.
3. **Kích hoạt nghiệp vụ cần kiểm tra:** xem trang chi tiết, tìm kiếm, cập nhật, xuất báo cáo, phát sinh lỗi có kiểm soát.
4. **Tìm dấu vết ở điểm nhận:** phản hồi mạng, tệp tải, log, trace, sự kiện phân tích, cache hay dữ liệu chia sẻ.
5. **Thu thập bằng chứng tối thiểu:** ghi tên hệ thống, đường đi, vai trò, phiên bản, thời điểm và vị trí xuất hiện; hạn chế sao chép nguyên giá trị nhạy cảm vào ticket.
6. **Dọn dữ liệu và xác nhận vòng đời:** gỡ test fixture đúng quy trình, tính đến bản tạm và thời hạn xóa sao lưu.

**Chú ý:** không gửi canary vào hệ thống bên ngoài hoặc môi trường production khi chưa được phép; không bật chế độ ghi toàn bộ request/response chứa dữ liệu cá nhân chỉ để phục vụ phép thử.

## 5. Ví dụ: kiểm thử hồ sơ khách hàng theo vai trò

Giả sử dịch vụ có các trường email, phone, shipping_address, payment_last4 và support_note. Tổ chức quy định:

- **Chính chủ đã xác thực:** có thể xem và cập nhật một số trường dữ liệu của mình sau khi hệ thống xác minh quyền; các bí mật xác thực không được trả ngược.
- **Nhân viên hỗ trợ:** chỉ thấy số điện thoại được che, bốn số cuối của phương tiện thanh toán và dữ liệu tối thiểu cần xử lý yêu cầu; không xem ghi chú riêng tư ngoài phạm vi.
- **Nhà phân tích:** chỉ nhận số liệu tổng hợp đã đánh giá rủi ro, không nhận bản ghi hồ sơ.
- **Khách chưa đăng nhập:** không thể lấy hồ sơ cá nhân từ endpoint riêng tư.

Ma trận kiểm thử minh họa:

| Mã | Tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| PII-01 | Khách chưa đăng nhập gọi API hồ sơ | Bị từ chối phù hợp, phản hồi lỗi không kèm dữ liệu riêng tư |
| PII-02 | Người dùng A xem hồ sơ của B | Không trả thông tin của B; phân quyền kiểm tra ở server |
| PII-03 | Chủ tài khoản xem hồ sơ của mình | Chỉ trả trường cần cho chức năng và có quyền; không trả mật khẩu, token hoặc khóa |
| PII-04 | Hỗ trợ xem thông tin liên hệ | Số điện thoại/email được che theo chính sách ngay trong API, không chỉ ở UI |
| PII-05 | Nhà phân tích tải báo cáo | Không có email, định danh cá nhân hoặc nhóm thống kê quá nhỏ theo tiêu chí phát hành |
| PII-06 | Ứng dụng gặp lỗi xác thực hoặc xác thực dữ liệu | Log và lỗi trả về không chứa mật khẩu, token, ghi chú riêng tư hoặc toàn bộ request |
| PII-07 | Tải CSV, sử dụng endpoint v1, phân trang và lọc | Quy tắc hạn chế trường nhất quán trên mọi dạng truy xuất |
| PII-08 | Thu hồi quyền/đóng tài khoản | Phiên, cache và quyền tải không tiếp tục cấp dữ liệu ngoài thời hạn cho phép |
| PII-09 | Người có quyền kiểm tra bản sao lưu | Quyền truy cập/giải mã và cơ chế lưu giữ đúng thiết kế |
| PII-10 | Dữ liệu tới hệ thống giám sát hoặc nhà cung cấp | Trường nhạy cảm được loại bỏ/che trước khi gửi; phạm vi chia sẻ phù hợp |

### Ví dụ phản hồi: che ở phía server

Giả sử nhân viên hỗ trợ được phép nhìn số điện thoại kết thúc bằng 0142. Đầu ra **của API** có thể là:

~~~json
{
  "subject_ref": "support-case-042",
  "phone_masked": "*******0142",
  "payment_last4": "4242"
}
~~~

Các trường như phone_full, access_token, support_note_private không nên tồn tại trong payload nếu vai trò đó không được phép đọc. Nếu API trả toàn bộ số rồi ứng dụng khách gọi hàm maskPhone(), dữ liệu gốc đã đến trình duyệt và có thể thấy trong phản hồi mạng hoặc mã JavaScript. Đó vẫn là phát hiện cần sửa.

## 6. Tự động hóa kiểm tra cấu trúc và dấu dữ liệu bị lộ

Kiểm tra tự động nên có ít nhất hai lớp:

1. **Kiểm tra theo hợp đồng dữ liệu:** các trường nhạy cảm bị cấm không được xuất hiện trong phản hồi cho vai trò đã chỉ định.
2. **Kiểm tra theo giá trị canary:** giá trị giả lập không được xuất hiện ở đầu ra, kể cả khi bị đặt dưới tên trường mới hoặc lồng trong cấu trúc khác.

Đoạn mã sau minh họa cách kiểm tra JSON bằng pytest. api_client, sample_user và support_auth là các fixture do dự án cung cấp; không tự động dùng được nếu chưa xây dựng bộ test tích hợp.

~~~python
import json

FORBIDDEN_PUBLIC_KEYS = {
    "email",
    "phone",
    "national_id",
    "address",
    "access_token",
    "refresh_token",
    "private_note",
}

def find_forbidden_keys(value, path="$"):
    """Tìm khóa không được phép, kể cả trong object/array lồng nhau."""
    found = []
    if isinstance(value, dict):
        for key, child in value.items():
            next_path = f"{path}.{key}"
            if key.lower() in FORBIDDEN_PUBLIC_KEYS:
                found.append(next_path)
            found.extend(find_forbidden_keys(child, next_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(find_forbidden_keys(child, f"{path}[{index}]"))
    return found

def test_public_profile_has_no_private_fields(api_client, sample_user):
    response = api_client.get(f"/public-profiles/{sample_user.public_id}")
    assert response.status_code == 200
    payload = response.json()

    # Chỉ thông báo vị trí trường; không ghi nguyên phản hồi vào lỗi test.
    forbidden = find_forbidden_keys(payload)
    assert not forbidden, f"Sensitive keys found at: {forbidden}"

    serialized = json.dumps(payload, ensure_ascii=False)
    assert sample_user.private_canary not in serialized, (
        "Sensitive canary appeared in public response"
    )

def test_support_api_masks_phone(api_client, sample_user, support_auth):
    response = api_client.get(
        f"/support/profiles/{sample_user.public_id}",
        headers=support_auth,
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["phone_masked"] == "*******0142"
    assert "phone_full" not in payload
    assert sample_user.raw_phone not in json.dumps(payload)
~~~

**Giới hạn của đoạn mã:** tên trường khác nhau (mobileNumber, contact.phone) có thể lọt qua bộ cấm nếu không cập nhật hợp đồng; dữ liệu có thể được mã hóa biểu diễn, cắt đoạn hoặc nằm trong tệp nhị phân; giá trị ở nested metadata có thể bị bỏ sót nếu test không lấy đủ phản hồi. Vì vậy, phép thử này **không chứng minh không có rò rỉ**. Cần bổ sung test theo schema, kiểm tra dữ liệu thực tế ở từng điểm xuất và đánh giá thủ công khi cần.

### Kiểm thử log và telemetry

Sau khi kích hoạt một luồng xử lý với canary:

- Truy vấn log ứng dụng, log truy cập, APM/traces, log gateway, hàng đợi lỗi và công cụ phân tích sự kiện nơi đội kiểm thử có quyền hợp lệ.
- Kiểm tra cả **message**, **structured attributes**, **stack trace**, **URL query string**, header, tag và breadcrumb; một hệ thống lọc message nhưng bỏ qua attributes vẫn có thể làm lộ dữ liệu.
- Xác minh chức năng redaction chạy **trước khi dữ liệu ra khỏi miền tin cậy**, kể cả khi phát sinh lỗi.
- Đừng xuất toàn bộ log chứa dữ liệu thật về máy cá nhân để “grep cho tiện”. Dùng công cụ tìm kiếm đã được phân quyền và chỉ lưu vị trí bằng chứng tối thiểu.

Ví dụ phép thử log trong phạm vi một đơn vị xử lý (chỉ dùng chuỗi giả):

~~~python
def test_invalid_input_does_not_log_private_note(
    caplog, service, synthetic_request
):
    canary = "CANARY_PRIVATE_NOTE_042"
    synthetic_request["private_note"] = canary

    service.process_invalid_request(synthetic_request)

    # Kiểm tra text log tại tầng hiện tại; vẫn phải kiểm tra sink phía sau.
    text = "\n".join(record.getMessage() for record in caplog.records)
    assert canary not in text, "Private note leaked into application logs"
~~~

Lưu ý caplog.records ở ví dụ chỉ bao phủ logger trong phạm vi test. Nó không thể thay thế phép kiểm tra agent giám sát, proxy, collector, dead-letter queue hoặc nhà cung cấp telemetry ở môi trường tích hợp.

### Phát hiện theo mẫu: hữu ích nhưng không đủ

Các công cụ DLP/secret scanning có thể phát hiện định dạng email, số giấy tờ, token hoặc khóa. Chúng hỗ trợ rà soát diện rộng nhưng có hai giới hạn lớn:

- **False positive:** chuỗi trông giống email hay thẻ thanh toán có thể chỉ là dữ liệu thử hoặc văn bản không nhạy cảm.
- **False negative:** dữ liệu nhạy cảm có định dạng lạ, đã chia nhỏ, mã hóa biểu diễn hoặc là thông tin suy ra có thể không khớp biểu thức mẫu.

Vì vậy, hãy kết hợp **luật theo schema và phân quyền**, **canary**, **công cụ quét mẫu**, và **kiểm tra theo bối cảnh nghiệp vụ**. Đặt mức ưu tiên xử lý theo mức độ phơi lộ và tác động, không chỉ theo số lượng chuỗi khớp mẫu.

## 7. Kiểm thử các trường hợp dễ bị bỏ qua

### 7.1. Lỗi và các nhánh xử lý bất thường

Kiểm tra lỗi xác thực, dữ liệu đầu vào sai, timeout, retry, truy vấn thất bại và lỗi dịch vụ phụ trợ. Đường đi bình thường có thể được che dữ liệu, nhưng một hàm xử lý exception lại in nguyên request body hoặc đối tượng người dùng. Các bài test nên xác minh cả phản hồi lỗi trả cho người gọi lẫn log nội bộ.

### 7.2. Vai trò, quyền truy cập và quyền bị thu hồi

Kiểm tra tính nhất quán giữa các phương thức GET, POST, tìm kiếm, xuất tệp, job nền và endpoint cũ. Khi người dùng đổi vai trò hoặc bị thu hồi quyền, cache và đường tải báo cáo phải phản ánh quyền mới đúng thời điểm theo thiết kế. Chỉ ẩn nút trong UI không tạo ra kiểm soát truy cập ở server.

### 7.3. Phản hồi API và trình duyệt

Ngoài nội dung hiển thị, xem dữ liệu trong phản hồi mạng, state được lưu tại trình duyệt, HTML được tạo phía server và cơ chế lưu cache. Đảm bảo dữ liệu nhạy cảm không bị đưa vào URL, đặc biệt query string có thể được ghi lại tại nhiều tầng. Kiểm tra chính sách lưu cache cho trang hoặc phản hồi cá nhân theo nhu cầu nghiệp vụ.

### 7.4. Bản xuất và dữ liệu phân tích

CSV/Excel/PDF/JSON export có thể chứa cột ngoài màn hình, worksheet ẩn, metadata hoặc bản ghi thô. Một dashboard được che đúng không có nghĩa endpoint xuất tệp cũng đúng. Kiểm tra các tệp được tạo thực tế cho từng vai trò, kể cả truy vấn lọc và báo cáo chạy theo lịch.

### 7.5. Dữ liệu trung gian, môi trường thử nghiệm và sao lưu

Sao chép cơ sở dữ liệu production sang môi trường phát triển có thể tạo một điểm lộ mới nếu chưa giảm hoặc biến đổi dữ liệu thích hợp. Kiểm thử quyền truy cập kho dữ liệu, cấu hình mã hóa, vòng đời khóa, bản snapshot, tệp tạm và chính sách lưu giữ. Việc xóa trong dữ liệu hoạt động có thể khác với thời gian hết hạn của bản sao lưu; phải ghi rõ chính sách và kiểm tra đường khôi phục.

### 7.6. Dữ liệu có thể suy ra

Khi API không trả trực tiếp thông tin cá nhân, thông tin vẫn có thể lộ qua chênh lệch số đếm, nhóm quá nhỏ, tín hiệu tồn tại tài khoản hoặc sự khác biệt phản hồi theo trạng thái riêng tư. Với báo cáo thống kê, nên đánh giá khả năng **liên kết**, **nhận diện cá thể** và **suy luận** qua nhiều lần truy vấn. Giảm độ hạt, gộp nhóm và kiểm soát truy vấn có thể cần thiết bên cạnh masking.

## 8. Kiểm thử trong quy trình phát triển và vận hành

Các phép kiểm tra nên được thiết kế theo lớp để phát hiện lỗi sớm và xác minh ở môi trường thực tế:

| Giai đoạn | Kiểm tra phù hợp | Tiêu chí qua |
| --- | --- | --- |
| Thiết kế | Ma trận phân loại dữ liệu, mục đích, quyền xem, sơ đồ luồng dữ liệu và đánh giá tác động nếu cần | Có yêu cầu cụ thể về trường được phép xuất ở từng vai trò |
| Unit test | Hàm masking, serialization, loại trường nhạy cảm, xử lý lỗi, redaction | Giá trị kiểm thử không xuất hiện ở output bị cấm |
| Integration test | API + phân quyền + logging + hàng đợi + exporter | Chính sách giữ nguyên qua các thành phần và nhánh lỗi |
| End-to-end test | UI, network response, file tải xuống và kết quả chia sẻ | Dữ liệu gốc không lọt tới vai trò/kênh không được phép |
| Pipeline CI/CD | Schema checks, secret scanning, test regression | Không phát hành khi vi phạm chính sách nghiêm trọng chưa được xử lý |
| Kiểm tra vận hành | DLP/quan sát có kiểm soát, rà soát quyền, định kỳ thử canary, kiểm tra backup/retention | Có cảnh báo, chủ sở hữu, bằng chứng và quy trình khắc phục |

Nên có **bộ trường nhạy cảm và quy tắc phát hành dùng chung** cho API, báo cáo và xuất tệp. Khi thêm một trường mới, bộ kiểm thử phải được cập nhật cùng thay đổi dữ liệu. Một trường customerRiskScore được bổ sung sau này vẫn cần đánh giá quyền riêng tư dù không nằm trong danh sách PII quen thuộc.

### Tiêu chí đánh giá kết quả

Một test được coi là **PASS** khi đầu ra quan sát được phù hợp với yêu cầu quyền, mức che giấu và mục đích dữ liệu đã mô tả. Một lần quét không phát hiện mẫu nhạy cảm chỉ là **không phát hiện trong phạm vi đã quét**, không phải bằng chứng tuyệt đối rằng hệ thống an toàn.

Có thể theo dõi các chỉ số: số đường dữ liệu đã kiểm tra so với danh mục, tỷ lệ test đi qua từng vai trò, số phát hiện mức nghiêm trọng theo đường xuất, thời gian khắc phục, số lỗi tái xuất hiện. Tránh diễn giải “0 mẫu khớp regex” thành “0 nguy cơ rò rỉ”.

## 9. Xử lý khi phát hiện dữ liệu bị lộ

Khi test tìm thấy canary hoặc dữ liệu thật tại điểm không được phép, ưu tiên ghi nhận bằng chứng tối thiểu và bảo vệ người bị ảnh hưởng. Không đưa dữ liệu thô vào báo cáo lỗi mở rộng quyền xem.

1. **Xác định phạm vi:** dữ liệu gì, kênh nào, ai có thể truy cập, thời gian có thể tồn tại, có bản sao hay bên thứ ba nhận không.
2. **Giảm phơi lộ:** giới hạn truy cập hoặc ngừng đường xuất lỗi theo quy trình ứng phó; tránh xóa bằng chứng cần thiết cho điều tra.
3. **Phân loại tác động:** thông tin xác thực có thể cần thu hồi/đổi khóa; dữ liệu cá nhân cần đánh giá khả năng nhận dạng, số chủ thể và mức độ ảnh hưởng.
4. **Sửa nguyên nhân gốc:** sửa phân quyền phía server, serializer, bộ lọc log, job xuất, cấu hình mã hóa hoặc đường chia sẻ sai; kiểm tra cả các endpoint tương đương.
5. **Kiểm thử lại:** chạy regression với canary, xác minh đường chính, nhánh lỗi, log, cache, các bản xuất liên quan và quyền theo vai trò.
6. **Thực hiện trách nhiệm riêng tư:** phối hợp bộ phận phụ trách bảo mật/quyền riêng tư để đánh giá thông báo sự cố, quyền của chủ thể, xóa hoặc hạn chế bản sao, và nghĩa vụ theo quy định áp dụng.

Ví dụ về ghi nhận phát hiện mà không chép dữ liệu cá nhân:

| Thuộc tính ticket | Giá trị minh họa |
| --- | --- |
| Mã phát hiện | PII-LOG-018 |
| Điểm xuất | Trace attribute của dịch vụ xử lý hồ sơ |
| Dữ liệu | Trường private_note của tài khoản canary |
| Vai trò/kênh | Nhà cung cấp giám sát có quyền nhận telemetry nhưng không được nhận nội dung ghi chú |
| Bằng chứng | Mã truy vết đã hạn chế truy cập, thời điểm, môi trường và kết quả tìm dấu canary |
| Khắc phục cần xác minh | Loại trường trước khi gửi telemetry, bổ sung regression test và kiểm tra các nhánh lỗi |

Việc ưu tiên khắc phục phụ thuộc vào **phạm vi người nhận**, **độ nhạy**, **khả năng khai thác**, **thời gian phơi lộ** và **khả năng tiếp tục truy cập**. Phát hiện ở môi trường thử nghiệm có dữ liệu giả có thể có tác động thấp hơn sự cố trên dữ liệu thật, nhưng vẫn cho thấy một lỗi thiết kế cần được sửa.

## 10. Bài tập áp dụng

**Tình huống:** hệ thống chăm sóc khách hàng hiển thị trên UI số điện thoại dạng *******0142. Nhân viên hỗ trợ mở DevTools và thấy phản hồi API chứa trường phone_raw. Hệ thống cũng lưu nguyên request khi API gặp lỗi. Báo cáo hàng ngày được xuất thành CSV cho đối tác phân tích.

Hãy tự trả lời:

1. Có bao nhiêu điểm có nguy cơ lộ dữ liệu? Vì sao che trên UI chưa đủ?
2. Cần thêm các ca kiểm thử nào cho API bình thường, API lỗi, log và CSV export?
3. Nếu nhân viên hỗ trợ chỉ cần bốn chữ số cuối, payload nào phù hợp hơn?
4. Với đối tác chỉ cần số lượng yêu cầu theo ngày và vùng, tại sao cần loại bỏ phone_raw và các mã có thể liên kết?
5. Làm thế nào dùng canary và bằng chứng tối thiểu để kiểm tra lại sau khi sửa?

**Gợi ý đối chiếu:** ít nhất ba đường xuất cần rà soát là phản hồi API, log lỗi và CSV. API cho hỗ trợ nên chỉ chứa dữ liệu được phép, ví dụ phone_masked; luồng log phải redaction trước khi chuyển đến nơi lưu/giám sát; CSV của đối tác nên chứa các chỉ số tổng hợp tối thiểu đã kiểm tra rủi ro. Cần test cả giá trị giả lập lẫn hợp đồng trường theo vai trò, và kiểm tra đầu ra thực tế ở từng điểm.

## 11. Danh sách kiểm tra trước khi chấp nhận phát hành

- [ ] Mục đích xử lý, dữ liệu tối thiểu, mức độ nhạy cảm và vai trò được phép đã được xác định.
- [ ] Có ma trận kiểm thử quyền cho chính chủ, hỗ trợ, nhà phân tích, đối tác và người chưa xác thực.
- [ ] Giá trị gốc không đến UI/API/exports của vai trò không được phép; che giấu được thực hiện trước ranh giới chia sẻ.
- [ ] Đã kiểm tra mã hóa khi truyền/lưu, quyền giải mã và quản lý khóa phù hợp với yêu cầu kỹ thuật.
- [ ] Các luồng lỗi, log, APM, tracing, queue, cache, bản xuất và backup được rà soát theo phạm vi.
- [ ] Dữ liệu kiểm thử là dữ liệu giả lập/canary; kết quả test và ticket không làm phát sinh điểm lộ mới.
- [ ] Có kiểm tra theo schema và theo dấu canary, kèm quy trình đánh giá false positive và false negative.
- [ ] Quyền bị thu hồi và việc xóa/lưu giữ dữ liệu được kiểm tra theo chính sách áp dụng.
- [ ] Lỗi phát hiện được sửa tại nguyên nhân gốc, có regression test và xác minh trên đường xuất thực tế.
- [ ] Có chủ sở hữu phê duyệt, phạm vi kiểm thử rõ ràng và kế hoạch đánh giá lại khi hệ thống hoặc bên nhận thay đổi.

**Ghi nhớ:** kiểm thử dữ liệu nhạy cảm bị lộ không chỉ là tìm chuỗi giống email hay xác nhận cơ sở dữ liệu đã bật mã hóa. Mục tiêu là chứng minh, trong phạm vi đã kiểm tra, rằng **mỗi người và mỗi hệ thống chỉ nhận đúng phần dữ liệu cần thiết**, trên những kênh được bảo vệ, với thời gian truy cập và lưu giữ phù hợp. Đó là cách biến nguyên tắc bảo vệ quyền riêng tư thành tiêu chí chất lượng kiểm thử có thể kiểm chứng.
