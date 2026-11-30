# Cảnh báo truy cập bất thường

Trong hệ thống xử lý dữ liệu cá nhân, việc **ghi nhật ký** giúp trả lời câu hỏi “ai đã làm gì, khi nào, trên dữ liệu nào”; còn **cảnh báo truy cập bất thường** giúp phát hiện sớm hành vi có thể vượt quá mục đích sử dụng, quyền được cấp hoặc mức độ truy cập thông thường. Đây là một phần của chương **Nhật ký và giám sát** và trực tiếp hỗ trợ bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu: từ thiết kế quyền truy cập theo mục đích, giám sát việc chia sẻ, cho đến điều tra sự cố và kiểm soát lưu giữ thông tin.

Mục tiêu của bài học là giúp người học:

1. Nhận diện dấu hiệu truy cập dữ liệu cá nhân đáng nghi trong bối cảnh nghiệp vụ cụ thể.
2. Thiết kế tín hiệu, quy tắc và ngưỡng cảnh báo dựa trên rủi ro thay vì chỉ dựa vào số lượng truy cập.
3. Xử lý cảnh báo theo một quy trình có bằng chứng, có người chịu trách nhiệm và có biện pháp phù hợp.
4. Áp dụng **Privacy by Design** cho chính hệ thống giám sát: nhật ký đủ dùng để phát hiện sự cố nhưng không trở thành kho dữ liệu cá nhân thứ hai.

## 1. Khi nào một lượt truy cập là “bất thường”?

Một lượt truy cập cần được xem xét khi **lệch đáng kể so với hành vi dự kiến hoặc vi phạm ràng buộc đã được xác định**. Hai nhóm này không đồng nhất:

- **Vi phạm chính sách rõ ràng:** tài khoản đã thu hồi quyền vẫn đọc dữ liệu; nhân viên truy cập hồ sơ ngoài phạm vi công việc; dịch vụ gọi API trái mục đích đã đăng ký; xuất dữ liệu khi không có phê duyệt bắt buộc.
- **Bất thường theo ngữ cảnh:** tài khoản thường chỉ đọc vài hồ sơ mỗi giờ bỗng truy xuất hàng nghìn hồ sơ; xuất hiện nhiều lần tải dữ liệu vào giờ lạ; một tài khoản đổi thiết bị, mạng nguồn, rồi bắt đầu đọc dữ liệu nhạy cảm với tốc độ cao.

“Bất thường” **không tự động đồng nghĩa với xâm nhập hay vi phạm quyền riêng tư**. Ví dụ, nhân viên hỗ trợ khách hàng có thể xử lý lượng yêu cầu tăng đột biến khi hệ thống gặp sự cố. Cảnh báo là tín hiệu để kiểm tra **danh tính, quyền, mục đích, phạm vi và bằng chứng phê duyệt** trước khi kết luận.

Về mặt kiến trúc, một cơ chế phát hiện thường có luồng:

```mermaid
flowchart LR
    A[Ứng dụng, API, IAM, kho dữ liệu] --> B[Nhật ký có cấu trúc]
    B --> C[Chuẩn hóa và bảo vệ dữ liệu log]
    C --> D[Quy tắc và phân tích hành vi]
    D --> E[Chấm điểm, khử trùng lặp]
    E --> F[Cảnh báo và phân công xử lý]
    F --> G[Điều tra, ứng phó, cải tiến]
    G -. Phản hồi về ngưỡng .-> D
```

Hệ thống phải đủ khả năng liên kết hành vi với một chủ thể có trách nhiệm, nhưng danh tính chi tiết chỉ nên được giải mã khi người xử lý có thẩm quyền và có lý do phù hợp.

## 2. Các dấu hiệu cần giám sát

| Nhóm tín hiệu | Ví dụ cần cảnh báo | Điều cần đối chiếu trước khi kết luận |
|---|---|---|
| **Khối lượng và tốc độ** | Một tài khoản đọc số lượng hồ sơ lớn bất thường trong 5–15 phút; xuất dữ liệu liên tục. | Công việc được giao, chiến dịch hợp lệ, lô đồng bộ đã đăng ký, quy mô dữ liệu thông thường. |
| **Phạm vi dữ liệu** | Truy cập nhóm hồ sơ ngoài khách hàng/đơn vị được phân công; đọc dữ liệu có mức nhạy cảm cao hơn vai trò. | Chính sách ABAC/RBAC, quyền truy cập tạm thời, trường hợp xử lý khẩn cấp có kiểm soát. |
| **Thời điểm và vị trí** | Đọc lượng lớn dữ liệu ngoài ca làm việc hoặc từ mạng/thiết bị hiếm gặp. | Ca trực, công tác, kết nối VPN, thay đổi hạ tầng; không suy luận vi phạm chỉ từ địa lý. |
| **Tài khoản và xác thực** | Nhiều lần thất bại rồi đăng nhập thành công; phiên mới không có bước xác thực bổ sung cần thiết. | Sự cố đăng nhập, chính sách MFA, thay đổi mật khẩu, trạng thái phiên và thiết bị. |
| **Đặc quyền** | Nâng quyền ngay trước khi xem/tải dữ liệu nhạy cảm; dùng tài khoản kỹ thuật để đọc hàng loạt. | Phiếu thay đổi, phê duyệt, quyền khẩn cấp, chủ sở hữu tài khoản dịch vụ. |
| **Mục đích và chia sẻ** | Mục đích ghi nhận trong truy vấn không phù hợp với tác vụ; tải dữ liệu rồi chuyển sang đích bên ngoài chưa được cho phép. | Phân loại dữ liệu, mục đích đã công bố, hợp đồng xử lý dữ liệu, danh sách đích được phê duyệt. |
| **Sau thay đổi quyền** | Đọc dữ liệu sau khi nghỉ việc, hết hạn quyền tạm thời hoặc bị thu hồi vai trò. | Đồng bộ danh tính có trễ, thời điểm hiệu lực chính sách, tài khoản dùng chung còn tồn tại. |

Một tín hiệu đơn lẻ thường yếu. **Chuỗi sự kiện có quan hệ nhân quả** đáng tin hơn, chẳng hạn: đăng nhập từ thiết bị mới → yêu cầu cấp quyền nhạy cảm → truy cập hàng loạt → xuất tệp. Cần tương quan theo tài khoản, phiên, vai trò, tài nguyên, mục đích và khoảng thời gian.

## 3. Thu thập sự kiện đủ dùng để phát hiện

Nguồn dữ liệu thường bao gồm hệ thống quản lý danh tính (IAM/SSO), nhật ký ứng dụng và API, cơ sở dữ liệu, kho đối tượng, hệ thống xuất báo cáo và cổng chia sẻ. Mọi nguồn nên dùng chung **thời gian UTC**, định danh tương quan và định nghĩa sự kiện nhất quán.

Ví dụ một sự kiện đã giảm thiểu dữ liệu nhạy cảm:

```json
{
  "timestamp": "2026-11-30T02:15:40Z",
  "event_id": "evt_7d2c1",
  "event_type": "personal_data.read",
  "actor_token": "usr_82ab",
  "session_id": "sess_15f4",
  "role": "customer_support",
  "resource_class": "customer_profile",
  "sensitivity": "restricted",
  "subject_count": 25,
  "purpose_code": "support_case",
  "case_reference": "case_1032",
  "authorization_decision": "allow",
  "source_network_class": "untrusted",
  "device_trust": "unknown",
  "outcome": "success"
}
```

Trong ví dụ này, `actor_token` là mã định danh được bảo vệ để liên kết sự kiện, không phải tên hay email. `case_reference` là mã tham chiếu nghiệp vụ, không đưa nội dung vụ việc vào log. Không ghi nội dung hồ sơ, mật khẩu, token xác thực, dữ liệu biểu mẫu hoặc bản sao kết quả truy vấn. Nếu cần điều tra danh tính thật, phải đi qua cơ chế ánh xạ có phân quyền, ghi nhận lượt tra cứu và lý do truy cập.

Các trường quan trọng cần kiểm tra trước khi triển khai gồm:

- **Ai và qua đường nào:** actor, vai trò, tài khoản dịch vụ, phiên, phương thức xác thực, kết quả phân quyền.
- **Đã làm gì:** loại hành động (`read`, `search`, `export`, `share`, `update`), số bản ghi hoặc đối tượng tác động, thành công/thất bại.
- **Với dữ liệu nào:** loại tài nguyên, mức nhạy cảm, phạm vi nghiệp vụ; chỉ dùng định danh đối tượng khi thật cần thiết.
- **Vì mục đích gì:** mã mục đích, mã tác vụ/phiếu phê duyệt và quy tắc áp dụng nếu hệ thống có quản lý theo mục đích.
- **Trong ngữ cảnh nào:** thời gian, mức tin cậy thiết bị, loại mạng nguồn, dấu vết liên kết giữa các dịch vụ.

Chất lượng phát hiện phụ thuộc vào độ đầy đủ của log: nếu chỉ ghi “đăng nhập thành công” thì không thể phát hiện truy xuất hàng loạt hồ sơ sau đăng nhập. Ngược lại, thu thập toàn bộ nội dung hồ sơ để giám sát là không cần thiết và làm tăng rủi ro riêng tư.

## 4. Thiết kế quy tắc cảnh báo theo rủi ro

### 4.1. Thiết lập đường cơ sở có ngữ cảnh

Thống kê hành vi bình thường theo **vai trò, nhóm công việc, loại dữ liệu, giờ làm việc, tài khoản người hay tài khoản dịch vụ** và tính mùa vụ. Có thể dùng trung vị, phân vị cao hoặc phân phối lịch sử theo các cửa sổ thời gian. Nên so sánh đồng thời:

- **Với chính tài khoản đó:** tài khoản A thường đọc 5–20 hồ sơ/giờ, nay đọc 600 hồ sơ trong 10 phút.
- **Với nhóm tương đương:** công việc của A có thực sự khác những người cùng vai trò và phạm vi trách nhiệm?
- **Với chính sách cứng:** dù số lượng nhỏ, đọc hồ sơ không được phân quyền vẫn cần ghi nhận và có thể cảnh báo mức cao.

Đường cơ sở phải được cập nhật khi có thay đổi được phê duyệt, nhưng không nên để dữ liệu của một đợt truy cập đáng nghi tự động biến thành “bình thường”. Lưu lịch sử cấu hình để sau này biết một cảnh báo được đánh giá theo quy tắc nào.

### 4.2. Kết hợp nhiều tín hiệu

Ví dụ minh họa về **điểm rủi ro** của một chuỗi hành vi trong khoảng 10 phút:

| Tín hiệu | Điểm minh họa |
|---|---:|
| Số hồ sơ truy cập vượt ngưỡng lịch sử của vai trò | +30 |
| Có hành động xuất hàng loạt dữ liệu nhạy cảm | +25 |
| Thiết bị hoặc mạng nguồn không quen thuộc | +15 |
| Vừa nâng quyền hoặc cấp quyền tạm thời | +20 |
| Không có tham chiếu nghiệp vụ/phê duyệt hợp lệ khi bắt buộc | +25 |

Có thể gắn **mức cao** khi điểm từ 70 trở lên, **mức trung bình** khi từ 40 đến dưới 70; đồng thời đặt một số điều kiện chính sách cứng thành cảnh báo ngay, không chờ cộng điểm. Đây **chỉ là con số để học cách thiết kế**: đội vận hành phải hiệu chỉnh bằng dữ liệu, mức nhạy cảm và khả năng xử lý thực tế. Tránh cộng nhiều lần những tín hiệu vốn chỉ là hai cách mô tả cùng một hành vi.

Ví dụ quy tắc mô tả cho một hệ thống giám sát, không phụ thuộc sản phẩm SIEM cụ thể:

```yaml
rule_id: unusual-personal-data-bulk-read
window: 10m
group_by: [actor_token, role, resource_class]
conditions:
  - event_type == "personal_data.read"
  - outcome == "success"
  - unique_subjects > role_baseline_p99
  - unique_subjects >= 100
  - approved_bulk_job == false
severity: high
deduplicate_for: 30m
notify: [security_on_call, privacy_response_owner]
```

Các điều kiện ở trên là **mã giả để minh họa ý tưởng**. Trong triển khai thật, `role_baseline_p99` phải được tính từ dữ liệu đủ chất lượng, `approved_bulk_job` phải xác minh bằng sổ đăng ký công việc hoặc phê duyệt thực tế; thiếu phê duyệt không được tự coi là đã có phê duyệt. Ngưỡng `100` và cửa sổ `10m` chỉ để thử nghiệm, không phải chuẩn bắt buộc.

### 4.3. Giảm nhiễu và ưu tiên đúng việc

- **Khử trùng lặp:** gom các sự kiện cùng nguyên nhân và tài khoản thành một vụ việc; giữ lại số lần lặp, thời điểm đầu/cuối và diễn tiến.
- **Ngoại lệ có kiểm soát:** các đợt chuyển dữ liệu hoặc sao lưu đã đăng ký phải có chủ sở hữu, phạm vi, lịch và ngày hết hạn ngoại lệ. Tránh miễn trừ vĩnh viễn theo tên tài khoản.
- **Phân mức nghiêm trọng:** ưu tiên truy cập trái quyền, xuất dữ liệu nhạy cảm, vượt ranh giới mục đích và dấu hiệu chiếm quyền; dùng khối lượng truy cập làm tín hiệu bổ trợ.
- **Xử lý thiếu log:** khi nguồn nhật ký ngừng gửi, đồng hồ sai lệch hoặc cơ chế phát hiện bị vô hiệu, phát cảnh báo về **khoảng trống giám sát**.
- **Cải tiến có phản hồi:** người điều tra đánh dấu kết quả (đã xác nhận, hợp lệ, chưa đủ chứng cứ), giúp hiệu chỉnh luật mà không làm mất lịch sử.

## 5. Từ cảnh báo đến ứng phó

Mỗi cảnh báo cần có **thông tin hành động được**, không chỉ một dòng “tài khoản bất thường”. Một bản ghi cảnh báo nên chứa: mã cảnh báo, thời điểm và cửa sổ phát hiện, quy tắc và phiên bản, mức độ nghiêm trọng, tín hiệu làm phát sinh, mã chủ thể/tài nguyên đã tối thiểu hóa, tham chiếu sự kiện, người tiếp nhận và trạng thái xử lý.

Quy trình xử lý thực tế:

| Bước | Hành động cần thực hiện | Dấu vết cần lưu |
|---|---|---|
| **1. Tiếp nhận và phân loại** | Kiểm tra độ tin cậy của nguồn log; xác định dữ liệu bị tác động, rủi ro và mức ưu tiên. | Mã vụ việc, thời điểm, người phụ trách, lý do phân mức. |
| **2. Xác minh ngữ cảnh** | Đối chiếu nhiệm vụ, quyền tại thời điểm xảy ra, mục đích, phiếu phê duyệt, thay đổi tài khoản, nhật ký đăng nhập và xuất dữ liệu. | Liên kết đến bằng chứng đã bảo vệ, quyết định sơ bộ. |
| **3. Khoanh vùng theo mức rủi ro** | Với dấu hiệu nghiêm trọng, thu hồi phiên, tạm khóa thông tin xác thực, chặn đường xuất dữ liệu hoặc thu hẹp quyền theo quy trình sự cố. | Ai phê duyệt, hành động, thời điểm, tác động nghiệp vụ. |
| **4. Điều tra và phối hợp** | Xác định số lượng, loại dữ liệu, phạm vi truy cập và khả năng chia sẻ trái phép; phối hợp an ninh, chủ sở hữu dữ liệu và bộ phận phụ trách quyền riêng tư. | Dòng thời gian, bằng chứng, đánh giá tác động, quyết định thông báo nếu cần. |
| **5. Khép lại và cải tiến** | Phân loại kết quả, sửa nguyên nhân gốc (quyền quá rộng, thiếu kiểm tra mục đích, lỗ hổng kiểm soát), thử lại quy tắc phát hiện. | Kết luận, hành động khắc phục, người xác nhận, ngày theo dõi lại. |

Việc khóa tài khoản hoặc cắt phiên tự động có thể gây gián đoạn dịch vụ. Chỉ tự động thực thi các biện pháp đã được đánh giá rủi ro, kiểm thử và phê duyệt; còn lại cần cơ chế xác nhận theo mức độ nghiêm trọng. Mọi bước điều tra, bao gồm truy cập dữ liệu nhận dạng để xác minh, cũng phải được ghi nhật ký.

Khi có khả năng xảy ra sự cố dữ liệu cá nhân, sử dụng quy trình ứng phó và đánh giá nghĩa vụ thông báo theo quy định áp dụng. Không xác nhận “rò rỉ dữ liệu” chỉ vì quy tắc phát hiện được kích hoạt; nhưng cũng không bỏ qua cảnh báo chỉ vì bước đầu chưa chứng minh được truy xuất trái phép.

## 6. Privacy by Design cho chính hệ thống giám sát

Hệ thống cảnh báo có thể làm lộ thêm thông tin nếu gửi trực tiếp dữ liệu cá nhân vào email, công cụ chat hoặc bảng điều khiển công khai. Các kiểm soát cần được thiết kế ngay từ đầu:

1. **Giảm thu thập:** ưu tiên metadata truy cập và mã loại dữ liệu; không chép nội dung hồ sơ hoặc kết quả truy vấn vào log.
2. **Giới hạn mục đích:** dùng log cho bảo mật, phát hiện bất thường, kiểm toán và điều tra theo mục đích đã xác định; kiểm soát việc sử dụng lại để theo dõi hành vi cá nhân ngoài phạm vi phù hợp.
3. **Giảm khả năng nhận dạng:** sử dụng mã đại diện hoặc mã hóa danh tính có kiểm soát. Dữ liệu đã giả danh vẫn có thể là dữ liệu cá nhân nếu còn khả năng liên kết để nhận dạng.
4. **Phân quyền và bảo mật:** giới hạn người xem log, cảnh báo và ánh xạ danh tính; mã hóa khi truyền/lưu; quản lý khóa và ghi nhận lịch sử truy cập log.
5. **Bảo toàn bằng chứng:** giữ tính toàn vẹn nhật ký, đồng bộ thời gian, hạn chế sửa/xóa trái phép; quy định ai được trích xuất chứng cứ và cách chuyển giao.
6. **Lưu giữ có thời hạn:** xác định thời hạn theo mục đích, nhu cầu điều tra và quy định áp dụng; có cơ chế xóa/ẩn dữ liệu hết hạn và xử lý ngoại lệ lưu giữ chứng cứ.
7. **Minh bạch và đánh giá tác động:** mô tả hoạt động ghi log/giám sát trong tài liệu quản trị phù hợp; xem xét tác động riêng tư nếu mở rộng dữ liệu thu thập, kết hợp nhiều nguồn hoặc triển khai phân tích hành vi sâu.

Kênh thông báo nên chuyển **mã cảnh báo + mức độ + đường dẫn tới giao diện được phân quyền**. Không gửi tên khách hàng, số định danh, ảnh chụp hồ sơ hoặc các trường nhạy cảm trong nội dung thông báo. Mỗi lần mở chi tiết hay giải mã danh tính cần được kiểm soát.

## 7. Tình huống thực hành

**Bối cảnh:** nhóm chăm sóc khách hàng có quyền đọc hồ sơ của khách hàng được giao khi xử lý yêu cầu hợp lệ. Một tài khoản thường đọc khoảng 20 hồ sơ/ngày. Trong 10 phút, tài khoản đọc 420 hồ sơ thuộc nhiều khu vực, xuất một tệp dữ liệu và phiên đăng nhập xuất phát từ thiết bị chưa từng thấy.

**Phân tích từng lớp:**

1. Quy tắc về khối lượng và thiết bị mới kích hoạt; hành động xuất dữ liệu làm tăng mức ưu tiên.
2. Người trực xác minh phiên đăng nhập, thời điểm cấp quyền, phạm vi khách hàng được giao và mã tác vụ/phê duyệt của lượt xuất.
3. Nếu hệ thống xác nhận đây là công việc đối soát đã được phê duyệt với phạm vi đúng, đánh dấu truy cập hợp lệ; cân nhắc đăng ký công việc để tránh lặp cảnh báo mà không miễn trừ toàn bộ tài khoản.
4. Nếu không có mục đích hợp lệ hoặc xuất vượt phạm vi, kích hoạt quy trình ứng phó, bảo toàn bằng chứng, giới hạn truy cập theo mức rủi ro và phối hợp đánh giá tác động riêng tư.

**Điểm mấu chốt:** nhiều hồ sơ bị truy cập chưa chứng minh dữ liệu đã bị tiết lộ; còn việc đăng nhập thành công cũng không chứng minh các thao tác sau đó đúng mục đích. Cần xem xét **chuỗi hành động, chính sách và bằng chứng nghiệp vụ**.

## 8. Đo hiệu quả và vận hành bền vững

Cần theo dõi cả chất lượng phát hiện lẫn chất lượng xử lý:

| Chỉ số | Ý nghĩa và cách sử dụng |
|---|---|
| **Độ bao phủ nhật ký** | Tỷ lệ luồng truy cập dữ liệu quan trọng phát ra sự kiện có đủ trường cần thiết; đo riêng các nguồn thiếu hoặc lỗi. |
| **Độ trễ phát hiện** | Thời gian từ hành vi đầu tiên có thể phát hiện đến khi cảnh báo được tạo; dùng để xem có đáp ứng nhu cầu bảo vệ dữ liệu hay không. |
| **Thời gian xác minh/ứng phó** | Thời gian từ cảnh báo đến khi có người xác minh, và đến khi hoàn thành hành động khoanh vùng thích hợp. |
| **Tỷ lệ cảnh báo hữu ích** | Số cảnh báo có căn cứ cần hành động chia cho số cảnh báo đã được phân loại; phân tích theo từng quy tắc để giảm nhiễu. |
| **Ca bỏ sót qua mô phỏng** | Tỷ lệ kịch bản truy cập trái phép được diễn tập nhưng quy tắc không phát hiện; dùng để tìm khoảng trống mà chỉ nhìn cảnh báo hiện có không thấy được. |
| **Mức tuân thủ lưu giữ và truy cập log** | Số trường hợp truy cập log sai quyền, cảnh báo chứa dữ liệu thừa, log hết hạn chưa được xử lý. |

Trước khi mở rộng triển khai, thử quy tắc bằng các trường hợp **đáng ngờ** (đọc ngoài phạm vi, truy xuất hàng loạt, nâng quyền rồi xuất dữ liệu) và **hợp lệ nhưng dễ gây nhiễu** (ca trực đêm, di chuyển qua VPN, xử lý sự cố, đồng bộ được duyệt). Điều chỉnh ngưỡng, kiểm thử tải, quy trình tiếp nhận và cách hiển thị thông tin tối thiểu trên cảnh báo.

### Tự kiểm tra sau bài học

- Quy tắc có gắn truy cập với **vai trò, mục đích, phạm vi dữ liệu và thời điểm** hay chỉ đếm số lần gọi API?
- Có phát hiện được **vi phạm chính sách cứng** dù khối lượng truy cập thấp không?
- Có cách xác minh ngoại lệ được phê duyệt mà không bỏ qua mọi hành vi của một tài khoản không?
- Cảnh báo có người chịu trách nhiệm, bằng chứng, trạng thái và quy trình khép lại không?
- Nhật ký, bảng điều khiển và kênh gửi thông báo đã tối thiểu hóa dữ liệu cá nhân, hạn chế quyền xem và quy định thời hạn lưu giữ chưa?

Một cơ chế cảnh báo có giá trị khi giúp phát hiện đúng rủi ro, đưa người xử lý đến quyết định có căn cứ và lưu lại bằng chứng để cải thiện kiểm soát. Với dữ liệu cá nhân, hiệu quả đó phải luôn đi cùng nguyên tắc **chỉ thu thập và sử dụng thông tin giám sát trong phạm vi cần thiết**.
