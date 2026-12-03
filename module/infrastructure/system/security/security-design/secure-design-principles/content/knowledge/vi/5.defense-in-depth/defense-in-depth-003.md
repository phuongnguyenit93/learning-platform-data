# Phối hợp control khác loại trong Defense in Depth

## 1. Tại sao phải phối hợp nhiều loại control?

Trong thiết kế an toàn (**secure design**), một biện pháp bảo vệ đơn lẻ có thể bị bỏ qua, bị cấu hình sai, gặp lỗi, hoặc hoạt động đúng nhưng vẫn không xử lý hết rủi ro. **Defense in depth (phòng vệ chiều sâu)** tổ chức nhiều biện pháp kiểm soát bảo mật (*security controls*) ở các điểm khác nhau để hạn chế khả năng tấn công thành công, tăng khả năng phát hiện, rút ngắn thời gian ứng phó và giảm tổn thất khi sự cố xảy ra.

Chẳng hạn, một hệ thống có cổng API giới hạn số lượng yêu cầu không vì thế mà an toàn trước người dùng đăng nhập hợp lệ nhưng truy cập hóa đơn của công ty khác. Muốn bảo vệ dữ liệu cần kết hợp **kiểm tra phân quyền theo đối tượng**, **giới hạn quyền tại cơ sở dữ liệu**, **giám sát hành vi truy cập** và **quy trình thu hồi quyền**. Mỗi control giải quyết một phần khác nhau của chuỗi rủi ro.

Trong chương **Defense in depth** của module **Secure Design Principles**, phối hợp control khác loại là khả năng chọn và tổ chức các biện pháp theo **chức năng**, **vị trí thực thi**, **ranh giới tin cậy** và **kiểu thất bại**. Việc này liên hệ trực tiếp với:

- **Least privilege:** chỉ cấp quyền cần thiết cho người dùng, dịch vụ và tác vụ, giảm tác động nếu một lớp bị xâm phạm.
- **Secure by default:** mặc định từ chối thao tác chưa được cho phép; cấu hình chưa hoàn chỉnh không tự mở rộng quyền.
- **Fail securely:** lỗi xác thực, phân quyền hoặc dịch vụ chính sách không biến thành quyết định cho phép.
- **Minimize attack surface:** loại bỏ cổng, endpoint, danh tính và tính năng không cần thiết để giảm số nơi phải bảo vệ.

Mục tiêu của bài là biết **vì sao cần chọn các control bổ sung nhau**, thiết kế chúng trên một kiến trúc cụ thể, và kiểm chứng hiệu quả bằng tình huống bình thường lẫn tình huống một lớp bảo vệ thất bại.

## 2. Hai trục phân loại control cần hiểu

**Loại control** có thể được phân loại theo *chức năng* hoặc theo *phương thức triển khai*. Đây là hai trục khác nhau; một control có thể thuộc nhiều nhóm.

### 2.1. Phân loại theo chức năng trong vòng đời sự cố

| Chức năng | Mục đích | Ví dụ | Giới hạn quan trọng |
|---|---|---|---|
| **Phòng ngừa (preventive)** | Ngăn hành động trái phép hoặc giảm cơ hội khai thác | Phân quyền theo đối tượng, hạn chế IAM, chặn public access, segmentation | Không thể chặn mọi kỹ thuật tấn công và mọi cấu hình sai |
| **Phát hiện (detective)** | Nhận ra hành vi hoặc trạng thái đáng ngờ để điều tra | Audit log, phát hiện tải hàng loạt, kiểm tra cấu hình lệch chuẩn | Chỉ có ích nếu thu thập đúng sự kiện và có người hoặc hệ thống xử lý |
| **Ứng phó/khắc phục (responsive/corrective)** | Chặn tấn công đang diễn ra và xử lý nguyên nhân | Thu hồi token, cách ly workload, vô hiệu hóa khóa, sửa policy | Quyết định ứng phó sai có thể làm gián đoạn hệ thống; cần kiểm soát quyền và thử nghiệm |
| **Khôi phục (recovery)** | Phục hồi chức năng, tính toàn vẹn và dữ liệu sau sự cố | Backup bất biến phù hợp, restore thử nghiệm, xây dựng lại hệ thống từ nguồn tin cậy | Backup không ngăn được dữ liệu đã bị đọc trộm; restore chưa được thử có thể thất bại |

Một control đôi khi đóng nhiều vai trò. Ví dụ hệ thống phát hiện một tài khoản gửi quá nhiều yêu cầu có thể tự chặn tạm thời: **phát hiện** là tín hiệu bất thường, **ứng phó** là quyết định chặn. Khi phân tích, cần tách hai bước để biết từng bước có hoạt động hay không.

### 2.2. Phân loại theo phương thức thực thi

| Nhóm | Đặc điểm | Ví dụ trong secure design |
|---|---|---|
| **Kỹ thuật (technical)** | Chính sách, mã, cấu hình và công cụ tác động trực tiếp lên hệ thống | Authorization ở API, database row-level security, IAM, TLS, telemetry, secret manager |
| **Quản trị/quy trình (administrative)** | Quy định trách nhiệm, cách ra quyết định và cách vận hành | Phê duyệt quyền, threat modeling, rà soát cấu hình, diễn tập ứng phó, quy trình quản lý thay đổi |
| **Vật lý (physical)** | Bảo vệ con người và tài sản ở môi trường vật lý | Kiểm soát ra vào phòng máy, khóa thiết bị, quản lý người được vào khu vực nhạy cảm |

**Không nên đồng nhất hai trục.** Kiểm soát kỹ thuật có thể vừa phòng ngừa vừa phát hiện; một quy trình quản trị có thể hỗ trợ phòng ngừa hoặc khôi phục; kiểm soát vật lý có thể ngăn truy cập và cung cấp tín hiệu phát hiện.

Trong một dịch vụ thuần cloud, yếu tố vật lý có thể do nhà cung cấp thực hiện theo mô hình trách nhiệm chia sẻ. Điều đó không xóa trách nhiệm của nhóm ứng dụng đối với quyền truy cập logic, cấu hình dữ liệu và khả năng phục hồi do mình quản lý.

## 3. “Nhiều lớp” khác “nhiều sản phẩm bảo mật” ở điểm nào?

Đếm số công cụ hoặc số quy tắc không phản ánh chiều sâu phòng vệ. Hai biện pháp có cùng điểm lỗi vẫn có thể bị vô hiệu hóa đồng thời.

**Ví dụ chưa đủ đa dạng:** đặt hai WAF cùng dùng chung bộ quy tắc trước API. Nếu lỗi là thiếu kiểm tra quyền trên hóa đơn và yêu cầu truy cập vẫn hợp lệ về mặt cú pháp, cả hai WAF có thể cho đi qua. Hai công cụ này có thể hữu ích cho lưu lượng độc hại, nhưng không tạo lớp phân quyền đối tượng.

**Ví dụ bổ sung tốt hơn:** cổng API kiểm tra lưu lượng và giới hạn tốc độ; ứng dụng kiểm tra quyền theo tài nguyên; danh tính truy vấn dữ liệu bị giới hạn tenant; audit phát hiện mẫu truy cập bất thường; đội vận hành có thể thu hồi phiên và cô lập tác nhân. Các control chặn hoặc xử lý **những bước khác nhau** trong chuỗi tấn công.

Để đánh giá một tổ hợp, hãy hỏi:

1. **Mối đe dọa nào** mà từng control giảm bớt?
2. **Control nằm ở đâu** so với ranh giới tin cậy và tài sản cần bảo vệ?
3. **Nó ngăn, phát hiện, ứng phó hay khôi phục** phần nào của sự cố?
4. Nếu control đó **bị vô hiệu hóa, thiếu cấu hình hoặc bị vượt qua**, biện pháp nào khác còn tác dụng?
5. Các control có phụ thuộc vào **cùng một danh tính, policy, kho bí mật, kênh log hoặc cơ chế cấu hình** hay không?
6. **Có thể thử nghiệm** hành vi thực tế của từng lớp và của toàn bộ tổ hợp không?

Không nhất thiết mỗi mối đe dọa phải có đủ cả bốn chức năng. Số lượng và mức độc lập cần tỷ lệ với **mức rủi ro**, khả năng vận hành và chi phí. Tuy vậy, một phương án chỉ phòng ngừa mà không có cách phát hiện hay xử lý khi thất bại thường để lại khoảng trống đáng kể với dữ liệu nhạy cảm.

## 4. Bắt đầu từ đường tấn công và ranh giới tin cậy

Giả sử hệ thống quản lý hóa đơn phục vụ nhiều doanh nghiệp (*tenant*). Một người dùng thuộc tenant A đăng nhập và thử đọc hóa đơn của tenant B bằng cách thay mã định danh trên URL.

**Tài sản:** nội dung hóa đơn, danh tính người dùng, quyền quản trị, thông tin liên hệ và dữ liệu thanh toán.

**Đường tấn công giả định:** từ client ít tin cậy → API công khai → dịch vụ xử lý → cơ sở dữ liệu. Kẻ tấn công có thể đã có phiên đăng nhập hợp lệ. Vì vậy, chỉ kiểm tra sự tồn tại của token là không đủ.

~~~mermaid
flowchart LR
    U["Client / mạng ít tin cậy"] --> G["Gateway: TLS, rate limit, lọc yêu cầu"]
    G --> A["API: xác thực và phân quyền từng đối tượng"]
    A --> D["Data: giới hạn tenant và quyền DB"]
    A --> E["Audit event"]
    D --> E
    E --> M["Giám sát: phát hiện truy cập bất thường"]
    M --> R["Ứng phó: thu hồi phiên, điều tra và cô lập"]
    D --> B["Backup và khả năng restore"]
~~~

Trong hình, luồng **audit → giám sát → ứng phó** giúp phát hiện và hạn chế sự cố; nhánh **backup** phục vụ một số kịch bản mất hoặc hỏng dữ liệu. Cả hai **không thay thế** kiểm tra quyền trên luồng đọc API.

Một sơ đồ lớp chỉ hữu ích khi chỉ ra được điểm thực thi và tài sản. Hãy đánh dấu rõ những ranh giới sau trong bản thiết kế:

- **Client → gateway/API:** client kiểm soát URL, body, header và có thể gửi token không hợp lệ.
- **Gateway → ứng dụng:** các header về danh tính chỉ được tin khi gateway có cơ chế xác minh và chống giả mạo, ứng dụng xác minh nguồn/định dạng phù hợp.
- **Ứng dụng → kho dữ liệu:** ứng dụng có thể mắc lỗi nghiệp vụ hoặc bị xâm phạm; danh tính DB cần có phạm vi quyền riêng.
- **Dịch vụ → hệ thống log/giám sát:** sự kiện cần được truyền an toàn, bảo vệ khỏi sửa/xóa trái phép và giới hạn dữ liệu nhạy cảm.
- **Vận hành → hệ thống production:** quyền sửa policy, truy vấn dữ liệu và thu hồi phiên phải được cấp phát, xác thực, phê duyệt và lưu vết đúng mức.

## 5. Thiết kế một tổ hợp control theo từng vai trò

### 5.1. Lớp phòng ngừa: chặn đúng hành động và giới hạn tác động

Với nguy cơ đọc hóa đơn chéo tenant:

1. **Gateway:** kiểm tra điều kiện đầu vào, áp dụng TLS cho đường truyền cần bảo vệ, giới hạn tốc độ và chỉ công khai những route cần thiết.
2. **API:** xác thực người gọi và kiểm tra **quyền trên từng hóa đơn** đối với mỗi yêu cầu, dựa trên danh tính/ngữ cảnh được xác minh.
3. **Tầng dữ liệu:** giới hạn truy vấn theo tenant, phân quyền DB phù hợp; có thể sử dụng row-level security nếu thiết kế và cơ sở dữ liệu hỗ trợ.
4. **IAM:** danh tính ứng dụng không có quyền quản trị hay truy cập mọi kho dữ liệu khi không cần.
5. **Cấu hình mặc định:** thiếu policy hoặc lỗi kiểm tra quyền phải khiến thao tác nhạy cảm bị từ chối; API quản trị không được mở công khai mặc định.

Các biện pháp này khác nhau về phạm vi: gateway giúp giảm lưu lượng/tấn công phổ biến; API thực thi **quyết định quyền nghiệp vụ**; tầng dữ liệu hạn chế hậu quả khi logic ứng dụng sai; IAM giảm phạm vi xâm phạm của danh tính dịch vụ.

### 5.2. Lớp phát hiện: nhận ra điều lớp phòng ngừa bỏ sót

Sự kiện quan trọng có thể gồm: truy cập bị từ chối nhiều lần vào các ID khác tenant, tỷ lệ lỗi phân quyền tăng bất thường, truy vấn xuất dữ liệu lớn, thay đổi policy IAM hoặc một workload bắt đầu truy cập tài nguyên không thường dùng.

Một hệ thống giám sát tốt cần có:

- **Nguồn tín hiệu**: audit của ứng dụng, log truy cập, sự kiện IAM, truy vấn quan trọng hoặc telemetry phù hợp.
- **Ngữ cảnh**: danh tính đã xác minh, hành động, loại tài nguyên, tenant và kết quả, với cách ẩn hoặc không thu thập bí mật và dữ liệu riêng tư quá mức.
- **Quy tắc phát hiện**: điều kiện cảnh báo có thể kiểm thử, tránh chỉ dựa vào số lượng request mà bỏ qua tác động nghiệp vụ.
- **Người hoặc hệ thống nhận cảnh báo**: đường chuyển giao, mức ưu tiên và phản hồi xác định.

**Có log không đồng nghĩa có phát hiện.** Nếu sự kiện bị loại bỏ, gửi sai kho, không có cảnh báo hoặc không ai xử lý, lớp này gần như không làm giảm thời gian tấn công.

### 5.3. Lớp ứng phó: hạn chế tổn thất khi tín hiệu xuất hiện

Khi xác nhận người dùng hoặc danh tính dịch vụ đang bị lạm dụng, có thể:

- Thu hồi phiên, token hoặc thông tin xác thực bị lộ; xoay khóa theo quy trình.
- Tạm khóa quyền truy cập của danh tính cụ thể, cô lập workload và ngăn đường truyền liên quan.
- Thay đổi policy để chặn thao tác nguy hiểm, ghi nhận và bảo tồn bằng chứng điều tra.
- Kiểm tra dữ liệu bị ảnh hưởng và sửa nguyên nhân trong ứng dụng.

Quyền thực hiện ứng phó cũng phải theo **least privilege**. Một tài khoản cảnh báo không nên mặc nhiên có quyền xóa dữ liệu production. Nếu tự động khóa tài khoản, cần tính đến cảnh báo sai và khả năng khôi phục hoạt động hợp lệ.

### 5.4. Lớp khôi phục: trở về trạng thái tin cậy

Trong kịch bản dữ liệu bị sửa, xóa hoặc mã độc mã hóa, cần bản sao lưu hoặc khả năng tái tạo hệ thống:

- Bản sao lưu độc lập đủ mức khỏi danh tính production có thể bị chiếm quyền.
- Chính sách lưu giữ và quyền xóa hạn chế; có thể dùng khả năng bất biến theo yêu cầu và nền tảng.
- Kiểm tra định kỳ việc **khôi phục thực tế**, tính toàn vẹn dữ liệu và thời gian phục hồi.
- Định nghĩa mục tiêu phục hồi dữ liệu (**RPO**) và thời gian phục hồi (**RTO**) theo nghiệp vụ.

Backup **không thu hồi được dữ liệu đã bị đọc trộm**. Nó đặc biệt quan trọng cho tính sẵn sàng và toàn vẹn, nên phải được ghép đúng với những rủi ro mà nó xử lý.

## 6. Ví dụ chi tiết: xử lý yêu cầu đọc hóa đơn

### 6.1. Liên kết rủi ro, requirement và control

| Mã | Rủi ro / yêu cầu | Control chính | Control bổ sung | Cách xác nhận |
|---|---|---|---|---|
| R1 | Người dùng tenant A không được đọc hóa đơn tenant B | Kiểm tra quyền đối tượng tại API | Truy vấn lọc tenant, giới hạn quyền ở DB | Test chéo tenant qua từng endpoint và luồng xuất dữ liệu |
| R2 | Dịch vụ phân quyền lỗi không được tự động cho phép truy cập | Từ chối theo mặc định, xử lý timeout rõ ràng | Hạn chế quyền ở dữ liệu, cảnh báo lỗi policy | Fault injection, kiểm tra không có side effect |
| R3 | Lạm dụng ID tuần tự hoặc tải dữ liệu hàng loạt phải có khả năng phát hiện | Audit hành vi đọc/từ chối | Theo dõi ngưỡng và mẫu truy cập, rate limit | Phát sinh chuỗi request giả lập và đối chiếu cảnh báo |
| R4 | Danh tính bị chiếm phải có phương án giảm tác động | Thu hồi phiên/quyền, cô lập nếu cần | Phiên có tuổi thọ hợp lý, least privilege | Diễn tập thu hồi, thử quyền cũ bị từ chối |
| R5 | Hóa đơn bị xóa/sửa trái phép phải có khả năng phục hồi trong mục tiêu nghiệp vụ | Backup và quy trình restore | Hạn chế quyền ghi/xóa, audit thay đổi | Diễn tập restore và đối chiếu dữ liệu |

**R1 và R2** ưu tiên phòng ngừa. **R3** tăng khả năng phát hiện; **R4** tạo đường ứng phó; **R5** bảo vệ khả năng phục hồi. Các requirement liên quan nhưng không thay thế nhau.

### 6.2. Mã giả cho hai điểm kiểm soát ở ứng dụng và dữ liệu

~~~python
def read_invoice(request, invoice_id):
    # authenticate chỉ trả về principal sau khi xác minh danh tính.
    principal = authenticate(request)
    if principal is None:
        return response(401)

    # Phạm vi tenant lấy từ danh tính/ngữ cảnh đã xác minh.
    # Repository thực thi ràng buộc trên dữ liệu truy vấn.
    invoice = repository.find_one(
        invoice_id=invoice_id,
        tenant_id=principal.tenant_id,
    )
    if invoice is None:
        return response(404)

    try:
        permitted = policy.can(principal, "invoice:read", invoice)
    except PolicyUnavailable:
        # Không tự đổi lỗi hệ thống thành ALLOW.
        audit.policy_error(principal.id, "invoice:read")
        return response(503)

    if not permitted:
        audit.access_denied(principal.id, "invoice:read", invoice_id)
        return response(404)  # Chính sách tránh tiết lộ sự tồn tại.

    audit.access_granted(principal.id, "invoice:read", invoice_id)
    return response(200, serialize_allowed_fields(invoice))
~~~

Đây chỉ là **mã giả để phân tích các lớp**, không phải triển khai production hoàn chỉnh. Trong hệ thống thật cần xác minh rằng quyền tenant là quyền hiện tại chứ không phải một claim cũ không còn hiệu lực; truy vấn DB phải chống bỏ sót ràng buộc; dữ liệu audit không được chứa token hay thông tin nhạy cảm; lỗi DB cũng phải được xử lý an toàn. Cần kiểm thử tất cả đường đọc như API, batch, export, job nền và truy cập storage.

Nếu quyền yêu cầu được kiểm tra tại API nhưng DB account có quyền đọc mọi tenant, đó vẫn là **rủi ro tồn dư** khi API bị khai thác. Tùy nhu cầu và kiến trúc, có thể tăng mức cô lập bằng chính sách hàng dữ liệu ở DB, tài khoản/danh tính riêng hoặc kiến trúc tách dữ liệu. Không thể khẳng định “phòng vệ hai lớp độc lập” nếu cả hai kiểm tra dùng cùng một giá trị tenant do client giả mạo.

### 6.3. Kiểm thử hành vi khi từng control thất bại

| Kịch bản thử | Control được cố ý làm lỗi hoặc bỏ qua | Control còn lại phải làm gì? | Bằng chứng kỳ vọng |
|---|---|---|---|
| Một API endpoint quên kiểm tra quyền đối tượng | Kiểm tra quyền tại API | Tầng dữ liệu vẫn giới hạn dữ liệu theo tenant nếu được thiết kế như lớp bảo vệ độc lập | Không trả dữ liệu tenant khác; tìm được lỗi qua review/test |
| Dịch vụ policy không phản hồi | Kiểm tra policy không có kết quả | API từ chối thao tác nhạy cảm; lớp data không mở rộng quyền | Response lỗi an toàn, không truy cập trái phép, không tạo side effect |
| Một tài khoản hợp lệ thử nhiều ID không có quyền | Tài khoản vượt qua xác thực danh tính | Authorization chặn; audit và alert phát hiện mẫu lạm dụng | Không lộ nội dung; alert được sinh và gửi đúng nơi |
| Người dùng bị thu hồi quyền giữa hai lần gọi | Phiên hoặc claim cũ còn tồn tại | Policy phải xử lý tính mới của quyền theo thiết kế; revocation giới hạn cửa sổ rủi ro | Yêu cầu sau thu hồi bị từ chối trong thời gian cam kết |
| Danh tính service bị lấy cắp | Lớp bảo vệ danh tính không còn hiệu lực | IAM/data/network hạn chế phạm vi; giám sát và ứng phó phát hiện, cô lập | Thử vượt quyền thất bại, diễn tập phát hiện và thu hồi |

Trong các bài test phá vỡ một lớp, chỉ thực hiện trong **môi trường được phép** và dùng dữ liệu giả lập. Kết quả PASS phải dựa trên quan sát, không suy ra từ việc cấu hình “có vẻ đúng”.

## 7. Phối hợp control khác loại cho các mối đe dọa khác

Một ma trận giúp tránh việc áp dụng cùng một bộ công cụ cho mọi rủi ro:

| Tình huống | Phòng ngừa | Phát hiện | Ứng phó | Khôi phục / giới hạn thiệt hại |
|---|---|---|---|---|
| **Tài khoản quản trị bị chiếm** | MFA phù hợp, quyền tối thiểu, giới hạn thao tác nhạy cảm | Audit thay đổi quyền, dấu hiệu đăng nhập bất thường | Thu hồi phiên, khóa hoặc giảm quyền, rà soát thay đổi | Khôi phục cấu hình/chính sách từ bản tin cậy nếu bị sửa |
| **Lỗi phân quyền theo object** | Authorization trên từng object và kiểm soát tại DB | Log truy cập bị từ chối, phát hiện tải dữ liệu hàng loạt | Chặn hành vi, sửa kiểm tra quyền, điều tra phạm vi lộ | Phục hồi dữ liệu bị sửa/xóa nếu có; dữ liệu đã lộ không thể “thu hồi” bằng backup |
| **Workload bị khai thác** | Workload identity ít quyền, cô lập mạng, hạn chế egress | Telemetry hành vi tiến trình/mạng, cảnh báo truy cập bí mật | Cô lập workload, thu hồi credential, vá lỗi | Rebuild từ image tin cậy, phục hồi dữ liệu cần thiết |
| **Ransomware hoặc xóa dữ liệu** | Hạn chế quyền ghi/xóa, kiểm soát truy cập máy chủ | Cảnh báo xóa hàng loạt, thay đổi backup hoặc lưu lượng bất thường | Cô lập tài khoản/hệ thống ảnh hưởng | Restore từ backup được bảo vệ và kiểm thử; xác minh tính toàn vẹn |
| **Lộ giao diện quản trị** | Không public mặc định, hạn chế mạng, xác thực và phân quyền | Kiểm tra exposure, log truy cập không hợp lệ | Đóng đường vào, xoay credential nếu bị lộ, sửa cấu hình | Khôi phục cấu hình đúng từ source of truth và kiểm chứng lại |

Không thể lấy điểm PASS của một cột để thay thế những cột khác. Ví dụ, **mã hóa khi truyền** bảo vệ dữ liệu trên đường mạng nhưng không thay thế kiểm tra quyền tại API; **SIEM** thu thập log nhưng không tự ngăn truy cập; **backup** không xử lý rò rỉ bí mật đã xảy ra.

## 8. Tính độc lập, phụ thuộc chung và lỗi lan truyền

Phòng vệ chiều sâu hiệu quả phụ thuộc vào việc nhiều lớp **không cùng sụp đổ vì một nguyên nhân**. Phải phân tích các điểm phụ thuộc chung (*common-mode failures*):

| Phụ thuộc chung | Nguy cơ | Cải thiện thiết kế |
|---|---|---|
| API và database cùng tin tenant ID trực tiếp từ client | Giả mạo một giá trị vượt cả hai lớp | Xác minh tenant từ danh tính và kiểm tra quyền tại ranh giới thích hợp |
| Gateway và ứng dụng đều tin header quyền do client có thể tự đặt | Client giả mạo quyền và đi qua cả hai lớp | Chặn/ghi đè header không tin cậy; xác minh nguồn và token đúng |
| Tất cả service dùng chung tài khoản IAM quyền quản trị | Một secret bị lộ cho phép đi qua nhiều lớp | Workload identity riêng, scope quyền theo service, rotation |
| Audit log có thể bị cùng tài khoản ứng dụng xóa | Kẻ tấn công vừa khai thác vừa xóa dấu vết | Đưa log tới nơi có quyền quản lý tách biệt, chống sửa/xóa phù hợp |
| Backup được xóa bởi cùng danh tính ghi dữ liệu production | Khi bị ransomware, backup cũng có thể mất | Tách quyền xóa, chính sách lưu giữ/khả năng bất biến và restore drill |
| Hai công cụ phát hiện cùng lấy từ một nguồn telemetry duy nhất | Nguồn telemetry mất thì cả hai “mù” | Kiểm tra sức khỏe pipeline, cân nhắc nguồn sự kiện độc lập |
| Nhiều policy được đẩy từ cùng một cấu hình sai | Sai cấu hình lan tới mọi lớp | Policy validation, canary, review và khả năng rollback có kiểm chứng |

**Đa dạng không có nghĩa là mọi lớp phải khác công nghệ hoặc khác nhà cung cấp.** Điều cần đánh giá là: một lỗi, một danh tính bị xâm phạm hoặc một thay đổi cấu hình có thể làm vô hiệu hóa bao nhiêu lớp? Sử dụng công cụ khác nhau nhưng phụ thuộc vào cùng một bí mật, IAM hoặc nguồn cấu hình chưa chắc mang lại độc lập thực sự.

### Khi một lớp thất bại: fail securely

Cần nêu rõ trạng thái khi phụ thuộc không sẵn sàng:

- Nếu không xác minh được danh tính, không thực hiện thao tác yêu cầu danh tính.
- Nếu không nhận được quyết định phân quyền hợp lệ, không tự chuyển thành ALLOW.
- Nếu không gửi được audit, cần xác định hành vi theo mức nhạy cảm và chính sách: có nghiệp vụ bắt buộc dừng, có nghiệp vụ dùng hàng đợi bền vững để ghi lại sau; không được âm thầm mất dấu vết của thao tác cần bắt buộc lưu vết.
- Nếu công cụ phát hiện tạm ngừng, không được mặc định coi tình hình là bình thường; cần có tín hiệu sức khỏe và cơ chế theo dõi mất telemetry.
- Nếu quá trình khôi phục lỗi, phải bảo vệ bản dữ liệu còn lại và xác minh tính toàn vẹn trước khi đưa hệ thống trở lại phục vụ.

**Fail securely không đồng nghĩa toàn hệ thống luôn phải dừng.** Hãy tách chức năng nhạy cảm với chức năng an toàn có thể duy trì, và ghi rõ các đánh đổi về khả năng sẵn sàng.

## 9. Tổ chức review thiết kế và kiểm thử hiệu quả của tổ hợp

### 9.1. Ma trận kiểm chứng thực tế

Với mỗi threat hoặc rủi ro đáng kể, nhóm thiết kế cần ghi được:

| Trường | Nội dung mẫu |
|---|---|
| **Threat ID** | T-01: người dùng A đọc hóa đơn tenant B |
| **Tài sản/ranh giới** | Hóa đơn; client → API → DB |
| **Requirement** | Chỉ người có quyền hợp lệ trên hóa đơn được đọc |
| **Control phòng ngừa** | C-P1: authorization theo object; C-P2: giới hạn tenant ở data |
| **Control phát hiện** | C-D1: audit truy cập bị từ chối; C-D2: quy tắc phát hiện mẫu bất thường |
| **Control ứng phó** | C-R1: thu hồi phiên/khóa tác nhân, quy trình xử lý cảnh báo |
| **Control khôi phục** | C-REC1: restore nếu hóa đơn bị xóa/sửa; không dùng backup để “sửa” dữ liệu đã lộ |
| **Kiểu thất bại cần thử** | Bỏ qua middleware; timeout policy; danh tính bị chiếm; log pipeline mất |
| **Bằng chứng** | Tên test, kết quả thực tế, phiên bản và môi trường; review IAM/DB; diễn tập alert |
| **Rủi ro còn lại** | Quyền bị thu hồi nhưng token cache chưa hết hạn; cần giới hạn thời gian hiệu lực |

Các mã ở bảng là minh họa, không phải kết quả kiểm thử của một hệ thống cụ thể.

### 9.2. Những mức kiểm thử nên kết hợp

1. **Review kiến trúc:** xác định tài sản, kịch bản tấn công, ranh giới tin cậy, danh tính, điểm thực thi; đánh dấu các control cùng phụ thuộc.
2. **Kiểm thử đơn vị và tích hợp:** xác minh authorization, default deny, giới hạn quyền ở lớp dữ liệu và xử lý lỗi/timeout.
3. **Kiểm thử đầu-cuối theo luồng tấn công:** thử đăng nhập hợp lệ nhưng không đủ quyền, ID chéo tenant, đường API phụ và job nền.
4. **Fault injection có kiểm soát:** giả lập lỗi của gateway, policy service, audit pipeline hoặc cơ chế bảo vệ riêng; quan sát lớp nào vẫn còn hiệu lực.
5. **Diễn tập phát hiện và ứng phó:** tạo sự kiện giả lập, đo thời gian phát hiện và xử lý, xác minh thu hồi quyền và bảo tồn bằng chứng.
6. **Diễn tập khôi phục:** khôi phục từ backup và xác nhận thời gian, độ toàn vẹn, quyền của môi trường vừa phục hồi.
7. **Kiểm tra cấu hình trước và sau triển khai:** so sánh manifest với cấu hình có hiệu lực; phát hiện drift về IAM, network, storage và audit.

Không phải mọi test đều phải chạy trong production; thí nghiệm gây gián đoạn nên thực hiện tại môi trường thử có dữ liệu giả, quy trình rõ ràng. Những kiểm chứng chỉ có thể làm ở production cần giới hạn tác động và có sự cho phép vận hành phù hợp.

### 9.3. Đánh giá hiệu quả bằng phép đo phù hợp

Một số phép đo có ích:

- **Khả năng phòng ngừa:** tỷ lệ test từ chối truy cập trái phép thành công, số đường truy cập chưa bao phủ, quyền vượt mức cần thiết được phát hiện.
- **Khả năng phát hiện:** tỷ lệ kịch bản thử tạo được alert, thời gian từ sự kiện đến phát hiện, tỷ lệ cảnh báo sai trong môi trường đo được.
- **Khả năng ứng phó:** thời gian thu hồi quyền, thời gian cô lập, xác suất thực thi đúng quy trình trong diễn tập.
- **Khả năng khôi phục:** tỷ lệ restore thành công, RPO/RTO thực tế đo trong các buổi diễn tập phù hợp.

Không nên diễn giải một chỉ số như “100% test xanh” thành “không còn lỗ hổng”. Phải ghi **những kịch bản đã thử**, phiên bản, môi trường và những rủi ro chưa được bao phủ. Hiệu quả của control giảm theo thời gian khi kiến trúc, nhân sự, quyền và dữ liệu thay đổi.

## 10. Các lỗi phối hợp control thường gặp

### 10.1. Xếp nhiều control cùng loại nhưng cùng điểm yếu

Hai lớp lọc đầu vào ở gateway không xử lý được lỗi phân quyền nghiệp vụ. Cần bổ sung kiểm tra quyền tại nơi hiểu **ai được làm gì với tài nguyên nào**.

### 10.2. Chỉ đầu tư vào phòng ngừa

Nếu quyền service bị đánh cắp qua một lỗi chưa biết, không có telemetry hoặc đường thu hồi thì kẻ tấn công có thể tồn tại lâu. Phối hợp tối thiểu những tín hiệu giúp phát hiện và hành động ứng phó phù hợp với mức rủi ro.

### 10.3. Dùng phát hiện để thay thế ngăn chặn

Log và cảnh báo có thể cho biết dữ liệu đang bị truy cập trái phép, nhưng không bảo đảm ngăn dữ liệu được đọc. Phân quyền, cách ly dữ liệu và quyền tối thiểu vẫn là control thiết yếu.

### 10.4. Mặc định cho phép khi lớp bảo mật lỗi

Nếu ứng dụng coi timeout từ policy engine là ALLOW, lớp kiểm tra quyền biến mất đúng vào lúc cần bảo vệ. Thiết kế phải định nghĩa fallback an toàn, có test failure mode và trách nhiệm vận hành.

### 10.5. Phòng vệ quá phức tạp, không rõ người chịu trách nhiệm

Nhiều công cụ không có chủ sở hữu, không có kế hoạch bảo trì hoặc cảnh báo không ai nhận sẽ tạo cảm giác an toàn sai. Mỗi control cần có **người chịu trách nhiệm**, yêu cầu cụ thể, cách kiểm tra sức khỏe và phương án xử lý khi lỗi.

### 10.6. Backup có nhưng chưa từng restore

Backup trông có vẻ đầy đủ nhưng quyền xóa và lỗi định dạng có thể khiến restore thất bại. Cần kiểm thử khôi phục độc lập, đo RPO/RTO và xác nhận tính toàn vẹn.

## 11. Bài tập thực hành: thiết kế phòng vệ cho dịch vụ xuất báo cáo

Một dịch vụ SaaS cho phép người dùng yêu cầu tạo báo cáo chứa thông tin tài chính. API tạo job vào queue; worker đọc dữ liệu và tải file lên object storage. Hiện tại:

- API kiểm tra người dùng đã đăng nhập nhưng **không kiểm tra** người đó có quyền trên báo cáo cụ thể hay không.
- Worker dùng tài khoản cloud có quyền đọc mọi kho dữ liệu và ghi/xóa mọi bucket.
- Storage đang cho phép tải file qua URL lâu dài; log chỉ ghi lỗi hệ thống.
- Có backup nhưng chưa có diễn tập phục hồi.

**Yêu cầu thực hành:**

1. Xác định ít nhất ba ranh giới tin cậy và hai đường khai thác khả dĩ.
2. Đề xuất một tổ hợp control gồm phòng ngừa, phát hiện, ứng phó và khôi phục; giải thích từng control giải quyết rủi ro nào.
3. Chỉ ra ít nhất hai điểm lỗi chung làm nhiều lớp cùng thất bại.
4. Viết ba testcase âm tính và một phép thử cho lớp phát hiện hoặc khôi phục.

### Gợi ý lời giải

**Ranh giới:** client → API; API → queue/worker; worker → DB/storage; người tải file → storage. Đường khai thác gồm sửa report ID để xuất báo cáo khác tenant, hoặc chiếm workload identity để đọc dữ liệu vượt quyền; URL tải bị lộ cũng có thể khiến người không được phép truy cập file.

| Vai trò | Control đề xuất | Lý do |
|---|---|---|
| Phòng ngừa | Kiểm tra quyền theo report ID ở API, kiểm tra ngữ cảnh tin cậy tại worker | Không phụ thuộc chỉ vào việc có token đăng nhập |
| Phòng ngừa | Workload identity ít quyền, giới hạn truy vấn dữ liệu và bucket, object private | Giảm hậu quả khi worker hoặc job bị lạm dụng |
| Phòng ngừa | URL tải có thời hạn/phạm vi phù hợp, hoặc tải qua API kiểm tra quyền hiện tại | Giảm khả năng sử dụng URL bị lộ; cần quyết định rõ mô hình thu hồi |
| Phát hiện | Audit các lần tạo job/tải file, cảnh báo hành vi xuất hàng loạt hoặc sai tenant | Quan sát hành vi bất thường và hỗ trợ điều tra |
| Ứng phó | Thu hồi phiên, vô hiệu hóa URL/quyền liên quan theo cơ chế khả dụng, cô lập worker | Cắt đường lạm dụng và giảm thời gian sự cố |
| Khôi phục | Backup được bảo vệ độc lập và diễn tập restore | Phục hồi khi dữ liệu bị hỏng hoặc xóa; không thể thu hồi nội dung đã bị đọc |

**Điểm lỗi chung:** Nếu API và worker đều tin tenant ID do client điền trong job, một lần giả mạo có thể vượt hai lớp. Nếu cùng một cloud credential có quyền truy cập DB, storage và xóa backup, chiếm credential có thể vô hiệu hóa cả bảo vệ dữ liệu và khôi phục.

**Test âm tính:** người dùng A yêu cầu report B phải bị từ chối và không tạo job; job có tenant ID giả phải bị từ chối ở worker; người không có quyền thử tải object phải thất bại. **Test phát hiện:** tạo chuỗi yêu cầu xuất bất thường bằng dữ liệu giả và xác nhận alert đến đúng nơi. **Test khôi phục:** xóa dữ liệu thử nghiệm có kiểm soát rồi restore, so sánh checksum/kết quả nghiệp vụ và đo thời gian.

## 12. Checklist khi đánh giá quyết định kiến trúc trước triển khai

- [ ] Đã liệt kê tài sản quan trọng, đường tấn công và ranh giới tin cậy.
- [ ] Đã ghi requirement cần bảo đảm, kể cả trường hợp lỗi và thiếu cấu hình.
- [ ] Control được phân loại theo **phòng ngừa, phát hiện, ứng phó, khôi phục** và điểm thực thi cụ thể.
- [ ] Đã đánh giá khả năng một lỗi đơn lẻ, một policy sai hoặc một credential bị chiếm làm nhiều lớp cùng mất tác dụng.
- [ ] Danh tính của từng dịch vụ tuân theo **least privilege** và cấu hình mặc định theo **secure by default**.
- [ ] Đã quyết định cách **fail securely** khi mất xác thực, phân quyền, audit hoặc control phụ thuộc.
- [ ] Mỗi cảnh báo có chủ sở hữu và quy trình xử lý; khả năng khôi phục được thử thực tế nếu cần.
- [ ] Có testcase vượt quyền, bypass, lỗi thành phần, mất telemetry và khôi phục tương ứng với rủi ro.
- [ ] Có bằng chứng kiểm tra trong môi trường/phiên bản mục tiêu, cùng rủi ro tồn dư và điều kiện đánh giá lại.

**Điểm cốt lõi:** Defense in depth hiệu quả khi **các control khác vai trò và khác điểm thất bại phối hợp để bảo vệ cùng tài sản**. Hãy thiết kế theo đường tấn công cụ thể, dùng control phòng ngừa để chặn và giới hạn quyền, control phát hiện để nhận ra sai lệch, control ứng phó để giảm thiệt hại và control khôi phục để phục hồi khi phù hợp. Mọi quyết định cần được xác nhận bằng **hành vi thực tế và phép thử khi một lớp bảo vệ thất bại**, thay vì đếm số công cụ đã cài đặt.
