# Mối quan hệ giữa confidentiality, integrity và availability

Khi thiết kế một hệ thống an toàn, câu hỏi không chỉ là “dữ liệu có được mã hóa không?”, mà còn là “ai được dùng dữ liệu, dữ liệu có đáng tin và dịch vụ có hoạt động khi cần không?”. Ba câu hỏi này tương ứng với **confidentiality (tính bí mật), integrity (tính toàn vẹn) và availability (tính sẵn sàng)**, thường gọi là **bộ ba CIA**.

Trong secure design, CIA là ba mục tiêu cần được xem xét **cùng lúc** khi lựa chọn kiến trúc, phân chia quyền, xác lập ranh giới tin cậy, xử lý lỗi và vận hành. Một giải pháp có thể bảo vệ tốt một mục tiêu nhưng làm phát sinh rủi ro cho mục tiêu khác. Thiết kế tốt phải nhận diện những tác động đó và đưa ra cách xử lý có chủ đích.

## 1. Hiểu đúng từng thuộc tính của CIA

| Thuộc tính | Câu hỏi thiết kế | Ví dụ vi phạm | Biện pháp thường dùng |
|---|---|---|---|
| **Confidentiality — Bí mật** | Ai được phép nhìn thấy thông tin nào, trong hoàn cảnh nào? | Người dùng A đọc được hồ sơ, token hoặc đơn hàng của B; dữ liệu lộ qua log hoặc bản sao lưu. | Xác thực, phân quyền theo từng tài nguyên, đặc quyền tối thiểu, mã hóa dữ liệu khi truyền/lưu, quản lý khóa và bí mật, hạn chế ghi log nhạy cảm. |
| **Integrity — Toàn vẹn** | Làm sao biết dữ liệu và hành động vẫn đúng, đầy đủ, có nguồn gốc hợp lệ và không bị sửa trái phép? | Số tiền chuyển bị thay đổi, đơn hàng ghi hai lần, cấu hình quyền bị sửa ngoài quy trình. | Kiểm tra đầu vào, phân quyền ghi, ràng buộc cơ sở dữ liệu, giao dịch nguyên tử, kiểm soát phiên bản, chữ ký/MAC khi cần xác thực nguồn, lưu vết kiểm toán. |
| **Availability — Sẵn sàng** | Người dùng hợp lệ có thể truy cập đúng chức năng trong thời gian và điều kiện đã cam kết không? | Dịch vụ ngừng vì DDoS, phụ thuộc xác thực bị lỗi, cơ sở dữ liệu không phục hồi được. | Dự phòng, giới hạn tải, kiểm soát nghẽn, timeout, circuit breaker, giám sát, sao lưu và diễn tập khôi phục. |

Ba thuộc tính đều phải gắn với **tài sản, thao tác và đối tượng cụ thể**. Ví dụ, một trang giới thiệu công khai gần như không cần giữ bí mật nội dung, nhưng tính toàn vẹn vẫn quan trọng vì thông tin bị thay đổi có thể dẫn người truy cập đến website giả mạo. Ngược lại, hồ sơ sức khỏe cần bảo mật cao và phải truy cập kịp thời trong trường hợp cấp cứu.

Một số điểm cần phân biệt:

- **Bí mật** không đồng nghĩa với “đã bật HTTPS”: dữ liệu vẫn có thể lộ qua API phân quyền sai, nhật ký ứng dụng, quyền truy cập quá rộng hoặc bản sao lưu.
- **Toàn vẹn** không chỉ là “file chưa đổi bit”. Thao tác hợp lệ về kỹ thuật nhưng sai quy tắc nghiệp vụ, chẳng hạn ghi nhận hai lần một khoản thanh toán, cũng phá vỡ tính toàn vẹn nghiệp vụ. Hàm băm đơn lẻ có thể phát hiện thay đổi nếu giá trị đối chiếu được bảo vệ, nhưng không chứng minh ai là người tạo dữ liệu.
- **Sẵn sàng** không có nghĩa là mọi yêu cầu đều phải được xử lý. Hệ thống phải phục vụ **người dùng và thao tác hợp lệ** ở mức dịch vụ đã định; việc từ chối truy cập trái phép vẫn là hành vi đúng.

## 2. Vì sao CIA phải được thiết kế cùng nhau?

### 2.1. Một sự cố có thể lan từ thuộc tính này sang thuộc tính khác

Hãy xét một hệ thống quản lý tài khoản:

1. Kẻ tấn công sửa cấu hình phân quyền: **integrity** của cấu hình bị phá vỡ.
2. Cấu hình sai cho phép đọc dữ liệu của khách hàng khác: **confidentiality** bị ảnh hưởng.
3. Kẻ tấn công tiếp tục xóa dữ liệu hoặc làm nghẽn dịch vụ: **availability** suy giảm.

Chiều ngược lại cũng xảy ra: khi dịch vụ quá tải, một giao dịch có thể bị timeout sau khi đã ghi thành công. Nếu phía khách gửi lại và hệ thống không xử lý yêu cầu lặp an toàn, tính sẵn sàng kém sẽ kéo theo lỗi toàn vẹn (ghi nợ hai lần).

Vì thế, không nên chỉ đánh giá sự cố theo một nhãn “lộ dữ liệu”, “sai dữ liệu” hay “sập hệ thống”. Cần xem **chuỗi nguyên nhân – hậu quả** và tài sản chịu ảnh hưởng.

### 2.2. Một kiểm soát có thể giúp nhiều mục tiêu, đồng thời tạo đánh đổi

| Quyết định thiết kế | Lợi ích chính | Rủi ro hoặc đánh đổi | Cách cân bằng |
|---|---|---|---|
| Mã hóa kết nối TLS và dữ liệu nhạy cảm | Giảm nguy cơ lộ dữ liệu; khi dùng cơ chế mã hóa có xác thực phù hợp cũng giúp phát hiện sửa đổi khi truyền. | Chứng chỉ, khóa hoặc dịch vụ quản lý khóa gặp lỗi có thể làm gián đoạn truy cập. | Quản lý vòng đời chứng chỉ/khóa, dự phòng thành phần quan trọng, kiểm thử khôi phục; không bỏ kiểm tra chứng chỉ để “chữa” sự cố. |
| Xác thực mạnh và phân quyền chi tiết | Ngăn đọc/sửa trái phép, hỗ trợ bí mật và toàn vẹn. | Người dùng hợp lệ có thể bị khóa ngoài nếu dịch vụ danh tính lỗi hoặc chính sách quá chặt. | Thiết kế khả dụng cho hệ thống danh tính, xử lý lỗi rõ ràng, cơ chế khôi phục tài khoản an toàn; giới hạn các quyền ngoại lệ. |
| Nhân bản dữ liệu, cache, vùng dự phòng | Giảm thời gian gián đoạn, tăng khả năng chịu lỗi. | Thêm bản sao làm tăng bề mặt tấn công; cache hoặc replica có thể chậm cập nhật. | Mã hóa và kiểm soát quyền cho từng bản sao; xác định nơi nào được phép đọc dữ liệu cũ, nơi nào phải kiểm tra dữ liệu mới nhất. |
| Giới hạn tốc độ và chặn lưu lượng bất thường | Chống lạm dụng, giúp hệ thống còn tài nguyên cho yêu cầu hợp lệ. | Giới hạn sai có thể từ chối khách thật. | Phân tách ngân sách tải theo người dùng/đường API, điều chỉnh ngưỡng theo quan sát, có cơ chế xử lý trường hợp vượt giới hạn. |
| Giao dịch nguyên tử và kiểm tra ràng buộc dữ liệu | Tránh trạng thái ghi dở, sai số dư hoặc dữ liệu mâu thuẫn. | Có thể giảm thông lượng và tăng độ trễ; khi mất kết nối tới nơi ghi có thẩm quyền phải tạm dừng thao tác quan trọng. | Tối ưu phạm vi giao dịch; dùng hàng đợi và quy trình đối soát đúng chỗ; xác định thao tác nào được tiếp tục an toàn. |

**Không tồn tại thứ tự ưu tiên CIA cố định cho mọi hệ thống.** Quyết định phụ thuộc vào hậu quả khi lộ thông tin, thay đổi sai dữ liệu hoặc ngừng cung cấp dịch vụ. Điều cần giữ ổn định là các ràng buộc an toàn tối thiểu: ví dụ không mở quyền đọc dữ liệu nhạy cảm chỉ vì hệ thống phân quyền đang gặp lỗi.

### 2.3. “Fail securely” ảnh hưởng trực tiếp đến availability

Giả sử API chuyển tiền phải hỏi dịch vụ phân quyền trước khi ghi nợ:

- Nếu kết quả là **DENY**, API từ chối yêu cầu.
- Nếu dịch vụ phân quyền **không phản hồi**, API không thể kết luận yêu cầu được phép. Mặc định an toàn là **không thực hiện chuyển tiền** và trả lỗi tạm thời phù hợp, chẳng hạn HTTP 503.
- Để giảm ảnh hưởng đến **availability**, kiến trúc cần dự phòng, timeout hợp lý, theo dõi sức khỏe phụ thuộc và phương án phục hồi dịch vụ phân quyền.

Đó là sự khác biệt giữa **thất bại an toàn** và **cố duy trì hoạt động bằng cách bỏ kiểm soát**. Một hệ thống có thể chủ động giảm chức năng: cho phép xem nội dung công khai đã được kiểm soát độ mới trong khi tạm dừng các thao tác nhạy cảm. Cơ chế truy cập khẩn cấp (*break-glass*) chỉ phù hợp khi đã được thiết kế trước với quyền hạn, điều kiện kích hoạt, giám sát và kiểm toán cụ thể; nó không phải “cho phép mọi yêu cầu khi lỗi”.

## 3. Đưa CIA vào kiến trúc và ranh giới tin cậy

Xét một API chuyển tiền đơn giản:

```mermaid
flowchart LR
    U["Ứng dụng khách"] -->|"TLS"| G["API Gateway"]
    G --> S["Dịch vụ chuyển tiền"]
    S -->|"kiểm tra quyền"| P["Dịch vụ danh tính / chính sách"]
    S -->|"giao dịch"| DB[("Cơ sở dữ liệu")]
    DB -->|"sao lưu được bảo vệ"| BK[("Kho sao lưu")]
```

Mỗi mũi tên đi qua một vùng có mức tin cậy khác nhau. **Ranh giới tin cậy** là chỗ dữ liệu, danh tính hoặc quyền hạn đi từ một phạm vi kiểm soát sang phạm vi khác. Vị trí ranh giới thực tế còn tùy cách triển khai mạng, tiến trình, tài khoản dịch vụ và lưu trữ.

| Ranh giới hoặc thành phần | Confidentiality | Integrity | Availability |
|---|---|---|---|
| Khách → API Gateway | TLS, không đưa token vào URL/log, xác thực danh tính. | Chống giả mạo yêu cầu, xác thực đầu vào tại điểm tiếp nhận. | Giới hạn kích thước/tần suất yêu cầu, chống nghẽn và timeout. |
| Gateway → dịch vụ ứng dụng | Xác thực dịch vụ, hạn chế quyền truy cập nội bộ, không mặc nhiên tin header do khách gửi. | Kiểm tra lại quyền trên tài nguyên và điều kiện nghiệp vụ tại dịch vụ có trách nhiệm. | Giới hạn kết nối, điều khiển quá tải, cách ly lỗi giữa các dịch vụ. |
| Dịch vụ → cơ sở dữ liệu | Tài khoản DB đúng quyền, truy vấn theo phạm vi tenant, mã hóa phù hợp. | Giao dịch, ràng buộc UNIQUE/CHECK/FOREIGN KEY, chống cập nhật cạnh tranh. | Sao lưu, giám sát độ trễ, khôi phục, failover có kiểm soát. |
| Dữ liệu → backup/replica | Mã hóa, giới hạn người có thể giải mã và quyền tải xuống. | Xác minh tính nhất quán bản sao, bảo vệ khỏi sửa/xóa trái phép. | Định kỳ thử **khôi phục thật**, đặt mục tiêu RPO/RTO và kiểm tra khả năng đáp ứng. |

Để giảm bề mặt tấn công, nên hạn chế API công khai, quyền quản trị, cổng kết nối và bản sao dữ liệu không cần thiết. Nhưng **giảm bề mặt tấn công không được làm mất đường phục hồi bắt buộc**: backup, tài khoản cứu hộ và cơ chế giám sát vẫn cần được thiết kế, kiểm soát quyền và thử nghiệm.

Các nguyên tắc secure design hỗ trợ cả CIA:

- **Đặc quyền tối thiểu (least privilege):** người dùng, tiến trình và tài khoản dịch vụ chỉ được thực hiện các thao tác cần thiết, đúng tài nguyên và thời hạn.
- **Mặc định an toàn (secure defaults):** tài nguyên mới không tự công khai; quyền ghi, khả năng xuất dữ liệu hay bỏ kiểm tra phải được cho phép tường minh.
- **Phòng vệ chiều sâu (defense in depth):** gateway lọc đầu vào, ứng dụng kiểm tra quyền và quy tắc nghiệp vụ, cơ sở dữ liệu thực thi ràng buộc; một lớp thất bại không tự làm vô hiệu các lớp còn lại.
- **Xử lý lỗi theo hướng bảo vệ (fail securely):** lỗi trong xác thực, phân quyền hoặc kiểm tra toàn vẹn không biến thành quyền truy cập mặc định; trả lỗi có kiểm soát và tránh lộ thông tin nội bộ.
- **Tách trách nhiệm và kiểm toán:** hạn chế người vừa tự cấp quyền vừa sửa dữ liệu tài chính; ghi sự kiện quan trọng đủ truy vết nhưng không đưa bí mật vào log.

## 4. Ví dụ xuyên suốt: thiết kế thao tác chuyển tiền

Yêu cầu nghiệp vụ: khách hàng chuyển 500.000 đồng từ tài khoản A sang B qua một API. Người dùng có thể bấm lại nút “Chuyển” khi mạng chập chờn.

**Mục tiêu CIA theo hành động:**

- **C:** chỉ người có quyền mới xem số dư, thông tin tài khoản và lịch sử giao dịch tương ứng.
- **I:** không được thay đổi tài khoản nguồn, đích hoặc số tiền ngoài yêu cầu được ủy quyền; không ghi nợ hai lần; tổng số tiền phải được hạch toán đúng.
- **A:** yêu cầu hợp lệ được tiếp nhận, trả kết quả rõ ràng hoặc có thể tra cứu kết quả sau lỗi mạng; hệ thống có thể phục hồi mà không nhân đôi giao dịch.

Một luồng xử lý minh họa ở mức thiết kế:

```text
POST /transfers (người gửi, tài khoản nguồn, đích, số tiền, idempotency_key)

1. Xác thực người gửi; không hợp lệ -> 401.
2. Kiểm tra quyền ghi nợ trên tài khoản nguồn.
   DENY -> 403; không xác định được quyền -> 503, không ghi nợ.
3. Kiểm tra dữ liệu đầu vào và quy tắc nghiệp vụ (số tiền, hạn mức,
   trạng thái tài khoản, phạm vi tenant, chống yêu cầu trái phép).
4. Trong một giao dịch cơ sở dữ liệu:
   - Tra khóa duy nhất (người gửi, idempotency_key).
   - Nếu đã xử lý: so khớp dấu vân tay nội dung yêu cầu;
     khác nội dung -> 409; trùng -> trả kết quả đã lưu.
   - Kiểm tra điều kiện số dư và cập nhật có bảo vệ cạnh tranh.
   - Ghi nợ, ghi có và kết quả nghiệp vụ một cách nguyên tử.
   - Ghi sự kiện vào outbox để gửi sau khi giao dịch commit.
5. Trả kết quả; nếu phía khách mất phản hồi, truy vấn lại theo khóa
   idempotency_key hoặc mã giao dịch thay vì tạo giao dịch mới.
```

Đây là **mô hình minh họa**, không phải mã chạy được. Trong triển khai, phải xác định riêng xử lý giao dịch trùng đang chạy đồng thời, lỗi sau commit, quyền truy cập kết quả và vòng đời khóa idempotency. Nếu chuyển tiền qua **nhiều hệ thống hoặc tổ chức độc lập**, một giao dịch cơ sở dữ liệu đơn lẻ không bảo đảm nguyên tử xuyên mọi hệ thống; cần thiết kế trạng thái trung gian, thông báo tin cậy và đối soát/bù trừ.

Phân tích tác dụng của từng quyết định:

| Quyết định | CIA được bảo vệ | Nếu thiếu |
|---|---|---|
| Kiểm tra quyền trên **tài khoản nguồn cụ thể**, không chỉ vai trò chung | C, I | Người đã đăng nhập có thể xem hoặc chuyển tiền của tài khoản khác (IDOR/BOLA). |
| Ràng buộc số dư và cập nhật nguyên tử | I | Hai yêu cầu đồng thời có thể tạo số dư sai hoặc ghi nợ không nhất quán. |
| Khóa idempotency gắn với danh tính và nội dung | I, A | Người dùng retry sau timeout gây chuyển tiền lặp; hoặc một khóa bị tái dùng sai nội dung. |
| Outbox cùng giao dịch và xử lý sự kiện lặp an toàn | I, A | Tiền đã chuyển nhưng sự kiện bị mất; hoặc thông báo lặp làm hệ thống sau ghi nhận hai lần. |
| Redact/mask dữ liệu nhạy cảm trong log | C | API an toàn nhưng số tài khoản, token hoặc dữ liệu cá nhân lộ qua hệ thống quan sát. |
| Dự phòng thành phần phân quyền, giám sát và khôi phục | A, hỗ trợ C/I | Phân quyền lỗi khiến giao dịch hợp lệ bị gián đoạn; người vận hành dễ bị cám dỗ bỏ kiểm soát. |

Lưu ý: **tính toàn vẹn không đồng nhất với tính nhất quán tức thời của mọi bản sao**. Có chức năng chỉ cần dữ liệu cuối cùng hội tụ đúng sau một khoảng thời gian, như bộ đếm lượt xem. Với số dư dùng để quyết định cho rút tiền, đọc dữ liệu cũ không kiểm soát có thể tạo quyết định nghiệp vụ sai. Cần mô tả rõ dữ liệu nào được phép trễ và dữ liệu nào cần trạng thái có thẩm quyền.

## 5. Khi mục tiêu xung đột, lựa chọn thế nào?

Nên đánh giá theo **tác động của từng loại vi phạm**, quy định áp dụng, rủi ro còn lại và yêu cầu vận hành:

| Bối cảnh | Điều đáng bảo vệ | Lựa chọn kiến trúc hợp lý |
|---|---|---|
| Website tài liệu công khai | Bí mật của nội dung công khai thấp; tính chính xác và khả năng truy cập quan trọng. | Có thể dùng CDN và cache rộng rãi; quản lý chặt quy trình xuất bản và chống sửa nội dung. |
| Hệ thống thanh toán | Cả thông tin khách hàng và số dư phải được bảo vệ; sai giao dịch có thể nghiêm trọng hơn vài giây chờ. | Không bỏ kiểm tra quyền khi lỗi; cập nhật nguyên tử, idempotency, đối soát; tăng availability bằng dự phòng và phục hồi. |
| Hệ thống hồ sơ y tế phục vụ cấp cứu | Thông tin bệnh nhân bí mật; dữ liệu điều trị cần chính xác và có thể truy cập đúng lúc. | Phân quyền theo vai trò/ngữ cảnh; nếu có truy cập khẩn cấp thì phải được định nghĩa trước, giới hạn phạm vi, ghi vết và rà soát sau sử dụng. |

Có thể dùng quy trình năm bước cho mỗi quyết định:

1. **Xác định tài sản và thao tác:** dữ liệu nào, ai được đọc/ghi, dịch vụ phục vụ nghiệp vụ nào?
2. **Định lượng tác động C/I/A:** lộ dữ liệu dẫn đến hậu quả gì; sai dữ liệu tác động thế nào; gián đoạn bao lâu thì không chấp nhận được?
3. **Xác định điểm tin cậy và kịch bản đe dọa:** gọi từ bên ngoài, dịch vụ nội bộ bị chiếm quyền, dữ liệu replica chậm, mất hệ thống quản lý khóa hay chính sách.
4. **So sánh phương án và rủi ro còn lại:** kiểm soát ngăn chặn, chi phí vận hành, khả năng lỗi chung, điều kiện suy giảm và cách phục hồi.
5. **Gắn quyết định với phép đo và kiểm thử:** không chỉ ghi “bảo mật cao” hoặc “luôn sẵn sàng”, mà nêu điều kiện được coi là đạt và tình huống lỗi phải chịu được.

**Ví dụ về yêu cầu có thể kiểm thử:** “Nếu bộ phận phân quyền không phản hồi, API chuyển tiền không ghi thay đổi tài khoản, trả lỗi tạm thời có mã theo dõi, và khi hệ thống phục hồi thì retry với cùng khóa không tạo thêm giao dịch”. Yêu cầu này kiểm tra được cả C/I, cách xử lý lỗi và trải nghiệm availability.

## 6. Kiểm chứng CIA trong suốt vòng đời phát triển

| Thuộc tính | Một số phép kiểm thử và chỉ số |
|---|---|
| **Confidentiality** | Test truy cập chéo người dùng/tenant; xem quyền của tài khoản dịch vụ; thử truy xuất log, backup và object storage; xác minh TLS, quản lý khóa và không để lộ dữ liệu khi lỗi. Có thể đo số phát hiện truy cập trái phép và thời gian thu hồi quyền. |
| **Integrity** | Test sửa tham số/giả mạo yêu cầu; gửi song song, retry và replay; tiêm lỗi trước/sau commit; xác minh ràng buộc DB, audit/outbox và đối soát. Có thể theo dõi số bản ghi không khớp, giao dịch lặp hay lỗi toàn vẹn. |
| **Availability** | Kiểm thử tải và chống nghẽn; ngắt thử các phụ thuộc/replica; diễn tập backup–restore và failover; kiểm tra timeout và khả năng suy giảm chức năng an toàn. Đo bằng SLI/SLO đã chọn, độ trễ, tỷ lệ lỗi, **RTO** (thời gian khôi phục mục tiêu) và **RPO** (mức mất dữ liệu tối đa chấp nhận được). |

Một kịch bản kiểm thử tốt thường kết hợp nhiều thuộc tính: mô phỏng dịch vụ phân quyền chậm trong giờ cao điểm, sau đó xác minh đồng thời rằng (1) người không đủ quyền vẫn không chuyển tiền, (2) hệ thống không tạo giao dịch trùng, (3) lỗi được trả và giám sát đầy đủ, và (4) khi phụ thuộc phục hồi thì giao dịch hợp lệ có thể thực hiện lại an toàn.

## 7. Những ngộ nhận cần tránh

- **“Đã mã hóa thì dữ liệu an toàn.”** Mã hóa không thay thế phân quyền theo tài nguyên, kiểm tra nghiệp vụ, bảo vệ khóa và kế hoạch khôi phục. Cần phân biệt mã hóa chỉ giữ bí mật với cơ chế còn bảo vệ tính xác thực/toàn vẹn.
- **“Nhiều replica thì hệ thống vừa sẵn sàng vừa đúng trong mọi trường hợp.”** Replica vẫn có thể cùng bị xóa nhầm, bị mã độc mã hóa hoặc dùng dữ liệu lỗi thời. Sao lưu có khả năng khôi phục là yêu cầu khác với nhân bản phục vụ truy cập.
- **“Lúc sự cố cứ fail-open để tăng availability.”** Cho phép thao tác nhạy cảm khi không xác định được quyền có thể gây lộ dữ liệu và sửa trái phép. Khả dụng phải được nâng bằng kiến trúc chịu lỗi, không bằng bỏ điều kiện an toàn.
- **“Tính nhất quán (consistency) trong định lý CAP chính là confidentiality của CIA.”** Không phải: chữ C của CAP nói về mô hình nhất quán dữ liệu phân tán, còn C của CIA là bí mật. Trong phân hoạch mạng, việc chọn tạm dừng một số thao tác ghi để giữ trạng thái có thẩm quyền liên quan đến **integrity nghiệp vụ** và **availability**, nhưng không khiến hai khái niệm C này đồng nghĩa.
- **“Đạt một mục tiêu thì phải hy sinh mục tiêu còn lại.”** Nhiều biện pháp hỗ trợ đồng thời: giao dịch idempotent giúp dữ liệu đúng cả khi mạng lỗi; kiểm soát tải giúp bảo vệ khả dụng và hạn chế lạm dụng; phòng vệ nhiều lớp giảm rủi ro dây chuyền.

## 8. Câu hỏi tự rà soát trước khi phê duyệt thiết kế

1. Nếu một người dùng đã xác thực thay đổi ID tài khoản trong request, tầng nào phát hiện và từ chối? Kiểm soát này bảo vệ C, I hay cả hai?
2. Nếu dịch vụ xác thực hoặc cơ sở dữ liệu ngừng phản hồi giữa giao dịch, hệ thống có thể tiếp tục **chức năng nào** mà không bỏ quyền hoặc làm sai dữ liệu?
3. Nếu API trả timeout ngay sau khi ghi thành công, người dùng có thể retry mà không phát sinh bản ghi trùng không?
4. Nếu backup hoặc replica bị đánh cắp, dữ liệu có còn được bảo mật không? Nếu bản chính bị hỏng, việc khôi phục có bảo toàn trạng thái nghiệp vụ cần thiết không?
5. Ai chịu trách nhiệm đánh giá và chấp nhận phần rủi ro còn lại khi chọn cache cũ, chế độ suy giảm hay truy cập khẩn cấp?

**Kết luận:** Confidentiality, integrity và availability là ba góc nhìn bổ sung cho nhau trên cùng một quyết định kiến trúc. Trong thiết kế an toàn, cần xác định chính xác dữ liệu và thao tác được bảo vệ, phân tích ảnh hưởng qua các ranh giới tin cậy, áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi bảo vệ hệ thống. Sau đó kiểm chứng bằng các tình huống thực tế, đặc biệt là khi hệ thống lỗi, bị tấn công hoặc buộc phải phục hồi.
