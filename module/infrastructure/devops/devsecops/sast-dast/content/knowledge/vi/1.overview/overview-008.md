# Nhận diện vai trò bổ trợ của IAST, RASP và kiểm thử bảo mật thủ công

## Mục tiêu bài học

Trong DevSecOps, **SAST (Static Application Security Testing)** phân tích mã nguồn hoặc biểu diễn trung gian mà không cần chạy ứng dụng; **DAST (Dynamic Application Security Testing)** tương tác với ứng dụng đang chạy từ bên ngoài. Hai kỹ thuật này tạo nền tảng tốt nhưng không thể trả lời mọi câu hỏi: một đường dữ liệu nguy hiểm có thật sự được thực thi không, ứng dụng có thể tự phát hiện hành vi tấn công khi vận hành không, và một luồng nghiệp vụ có cho phép người dùng vượt quyền theo cách công cụ tự động khó nhận ra không?

Ba cách tiếp cận bổ trợ cho những khoảng trống đó là:

- **IAST (Interactive Application Security Testing):** thu thập bằng chứng bảo mật từ *bên trong* ứng dụng khi các ca kiểm thử hoặc yêu cầu thực tế đang chạy, thường thông qua cơ chế instrumentation/agent.
- **RASP (Runtime Application Self-Protection):** giám sát hành vi nhạy cảm *ngay trong lúc ứng dụng hoạt động*, có thể cảnh báo hoặc ngăn chặn một số hành vi đáng ngờ theo chính sách.
- **Kiểm thử bảo mật thủ công:** chuyên gia chủ động xây dựng giả thuyết, thử các tình huống và đánh giá tác động dựa trên ngữ cảnh kỹ thuật lẫn nghiệp vụ.

Sau bài học, người học có thể giải thích IAST, RASP và kiểm thử thủ công bổ sung cho SAST/DAST ở đâu; chọn kỹ thuật theo môi trường, loại rủi ro và độ bao phủ; đọc và xác minh kết quả; đồng thời bố trí chúng trong CI/CD mà không nhầm một công cụ phát hiện với biện pháp khắc phục lỗ hổng.

## 1. Nhìn từ câu hỏi mà mỗi kỹ thuật trả lời

| Kỹ thuật | Câu hỏi trọng tâm | Vị trí quan sát | Đầu ra thường gặp |
| --- | --- | --- | --- |
| **SAST** | Mã nguồn có cấu trúc hoặc luồng dữ liệu tiềm ẩn lỗ hổng không? | Mã nguồn, bytecode hoặc kết quả phân tích tĩnh | Cảnh báo gắn với tệp, dòng mã, luồng dữ liệu |
| **DAST** | Khi gửi yêu cầu từ bên ngoài, ứng dụng đang chạy bộc lộ lỗi gì? | Giao diện HTTP/API và phản hồi có thể quan sát | Yêu cầu/phản hồi, bằng chứng hành vi bất thường |
| **IAST** | Khi một luồng được thực thi, dữ liệu đã đi qua những điểm nhạy cảm nào trong ứng dụng? | Bên trong tiến trình hoặc môi trường thực thi được gắn cảm biến | Luồng source → sink, stack trace, endpoint và ngữ cảnh thực thi (tùy sản phẩm) |
| **RASP** | Trong lúc chạy, có hành vi cần phát hiện hoặc chặn ngay tại ứng dụng không? | Trong/tiếp giáp môi trường thực thi của ứng dụng | Sự kiện bảo vệ, cảnh báo, quyết định cho phép/chặn |
| **Thủ công** | Có thể lạm dụng quyền, logic, chuỗi thao tác hoặc bối cảnh nghiệp vụ để gây hại không? | Nhiều lớp: UI, API, mã nguồn, thiết kế, phân quyền, quy trình | Kịch bản khai thác đã xác minh, tác động, khuyến nghị sửa |

Một cách phân biệt hữu ích là **SAST tìm điểm nghi vấn trong mã; DAST tìm biểu hiện từ bên ngoài; IAST cung cấp ngữ cảnh thực thi; RASP bổ sung phản ứng trong thời gian chạy; người kiểm thử thủ công đánh giá ý nghĩa và khả năng lạm dụng**. Các tập kết quả có thể giao nhau và không có kỹ thuật đơn lẻ nào bảo đảm tìm được tất cả lỗ hổng.

## 2. IAST: bổ sung bằng chứng từ luồng chạy thực tế

### 2.1. IAST hoạt động như thế nào?

IAST thường sử dụng agent hoặc instrumentation để quan sát một ứng dụng đang thực thi trong môi trường kiểm thử. Khi bộ kiểm thử API, UI hoặc người kiểm thử thực hiện một luồng nghiệp vụ, cảm biến có thể thu thập:

1. **Nguồn dữ liệu (source):** đầu vào đến từ HTTP parameter, header, body hoặc nguồn không đáng tin cậy khác.
2. **Các bước biến đổi:** dữ liệu đi qua hàm xử lý, kiểm tra, chuẩn hóa, mã hóa, ràng buộc kiểu, v.v.
3. **Điểm sử dụng nhạy cảm (sink):** câu truy vấn cơ sở dữ liệu, lệnh hệ điều hành, truy cập tệp, template renderer, hoặc điểm xử lý nguy hiểm khác.
4. **Ngữ cảnh:** tuyến API, stack trace, đoạn mã và kết quả kiểm tra an toàn mà công cụ hỗ trợ ghi nhận.

Ví dụ, khi một test gọi API tìm kiếm, IAST có thể thấy dữ liệu từ query parameter đi vào câu lệnh SQL được ghép chuỗi. Với các công cụ có khả năng *taint tracking*, báo cáo source → sink giúp người phát triển khoanh vùng nguyên nhân nhanh hơn một phản hồi HTTP bất thường đơn lẻ.

~~~mermaid
flowchart LR
    T["Test API/UI hoặc thao tác thủ công"] --> A["Ứng dụng chạy trong môi trường test"]
    A --> I["Agent / instrumentation IAST"]
    I --> E["Bằng chứng: source → biến đổi → sink"]
    E --> V["Xác minh và sửa mã"]
    V --> T
~~~

**Điều kiện quan trọng:** IAST chỉ quan sát được những đường chạy đã được kích hoạt và nằm trong phạm vi công cụ hỗ trợ. Nếu test không đi qua chức năng đặt lại mật khẩu, không thể mặc nhiên kết luận chức năng ấy an toàn vì báo cáo IAST không có phát hiện. Một số công cụ IAST phân tích thụ động; số khác có thêm cơ chế chủ động. Không nên giả định mọi công cụ đều theo dõi dữ liệu, xác định khả năng khai thác hoặc chặn yêu cầu theo cùng một cách.

### 2.2. IAST bổ sung SAST và DAST ở điểm nào?

- **Đối với SAST:** IAST cung cấp thông tin đường chạy và điều kiện thực tế tại thời điểm test, giúp ưu tiên một số cảnh báo tĩnh và tìm vị trí gây lỗi. Tuy nhiên, một cảnh báo SAST không xuất hiện trong IAST **không đồng nghĩa** cảnh báo đó là sai; test có thể chưa kích hoạt đường mã.
- **Đối với DAST:** DAST chỉ quan sát đầu vào/đầu ra; IAST có thể thêm bằng chứng từ bên trong ứng dụng, chẳng hạn dữ liệu đã tới hàm truy vấn nào. Ngược lại, DAST kiểm tra bề mặt ứng dụng theo góc nhìn bên ngoài và vẫn hữu ích khi không thể cài agent.
- **Đối với test chức năng:** test tích hợp và end-to-end đang có được tái sử dụng làm tác nhân kích hoạt các luồng bảo mật. Chất lượng của ca test, dữ liệu test, tài khoản theo vai trò và độ bao phủ endpoint ảnh hưởng trực tiếp đến giá trị IAST.

**Khi nên cân nhắc IAST:** nhóm kiểm soát được ứng dụng và môi trường chạy; hệ sinh thái ngôn ngữ/framework được công cụ hỗ trợ; đã có bộ integration/E2E test đủ tốt; cần tăng ngữ cảnh để phân loại cảnh báo SAST hoặc DAST. **Khi khó áp dụng:** ứng dụng bên thứ ba không cho gắn agent, hệ thống test ít đường chạy, hoặc môi trường không đáp ứng yêu cầu cài đặt/hiệu năng của agent.

### 2.3. Thực hành đọc một cảnh báo IAST

Giả sử báo cáo có nội dung minh họa:

~~~text
Finding: Potential SQL Injection
Entry point: GET /orders?order_id=...
Source: HTTP query parameter "order_id"
Sink: database.execute(...)
Evidence: user-controlled value reaches a dynamically built SQL statement
Observed during: integration test "view_order"
~~~

Đọc báo cáo theo trình tự:

1. **Xác nhận phạm vi:** endpoint và build nào đã được chạy; test dùng role nào; agent thu thập dữ liệu trên môi trường nào?
2. **Lần theo source → sink:** có thực sự ghép dữ liệu không tin cậy vào cú pháp SQL, hay dữ liệu đã được tham số hóa đúng trước khi gọi driver?
3. **Tái hiện an toàn trong test:** sử dụng dữ liệu kiểm thử được phép, quan sát cách ứng dụng xử lý trường hợp đầu vào bất thường; không suy ra có thể khai thác chỉ từ nhãn “Potential”.
4. **Sửa nguyên nhân:** dùng prepared/parameterized query, kiểm tra quyền truy cập theo bản ghi và bổ sung regression test.
5. **Chạy lại:** xác minh đường test vẫn được thực thi và cảnh báo đã được giải quyết; đối chiếu thêm với SAST/DAST nếu cần.

Lưu ý: stack trace, đường dữ liệu và kết quả test là **bằng chứng hỗ trợ**, chưa tự động chứng minh mức độ nghiêm trọng hoặc tác động kinh doanh. Xác minh cần gắn với hành vi thực tế.

## 3. RASP: bổ sung lớp phát hiện và phản ứng khi ứng dụng vận hành

### 3.1. RASP làm gì?

RASP đưa cơ chế giám sát và áp dụng chính sách vào bên trong hoặc rất gần ngữ cảnh thực thi của ứng dụng. Tùy sản phẩm và cấu hình, nó có thể nhận biết một số tương tác đáng ngờ ở các điểm như thực thi lệnh, truy vấn SQL, xử lý template hoặc truy cập tệp; sau đó **ghi log, cảnh báo hoặc chặn** một hoạt động.

RASP khác với WAF về vị trí quan sát. **WAF** chủ yếu xem lưu lượng đi qua lớp mạng/HTTP trước ứng dụng; **RASP** có thể hiểu thêm một phần ngữ cảnh thực thi bên trong ứng dụng. Phạm vi bảo vệ thực tế của RASP vẫn phụ thuộc ngôn ngữ, framework, phiên bản runtime, vị trí instrumentation, cấu hình và kỹ thuật tấn công; nó không tự động thay thế WAF.

~~~mermaid
flowchart LR
    U["Yêu cầu đến ứng dụng"] --> AP["Ứng dụng xử lý"]
    AP --> H["Điểm thực thi nhạy cảm"]
    H --> R{"Chính sách RASP"}
    R -->|Cho phép| OK["Tiếp tục xử lý"]
    R -->|Cảnh báo| LOG["Ghi sự kiện và tiếp tục, nếu chính sách quy định"]
    R -->|Chặn| B["Từ chối hành động hoặc yêu cầu"]
    LOG --> MON["Theo dõi / triage"]
    B --> MON
~~~

RASP có ích như một lớp *defense in depth* khi hệ thống đang vận hành và đội ngũ cần phát hiện/phản ứng sớm với một số hành vi nguy hiểm. Nhưng **chặn được một yêu cầu không đồng nghĩa mã nguồn đã hết lỗ hổng**. Cách khắc phục bền vững vẫn là sửa code, cấu hình, thiết kế hoặc phân quyền và triển khai bản sửa đã kiểm thử.

### 3.2. Cảnh báo RASP có nghĩa gì, và không có nghĩa gì?

Ví dụ, RASP ghi nhận một nỗ lực đưa dữ liệu đáng ngờ vào câu SQL. Sự kiện này có thể chỉ ra một **nỗ lực tấn công bị phát hiện**, chưa đủ để kết luận lỗ hổng có thể bị khai thác thành công. Ngược lại, việc không có cảnh báo RASP không chứng minh hệ thống không có lỗ hổng: hành vi có thể chưa xảy ra hoặc nằm ngoài phạm vi công cụ.

Khi phân tích một sự kiện RASP, cần tách bạch:

- **Loại sự kiện:** phát hiện, ghi log, chặn, hay chỉ đánh dấu để điều tra?
- **Ngữ cảnh:** endpoint, thời điểm, phiên bản build, hành động được yêu cầu, dấu vết tương quan; xử lý dữ liệu cá nhân trong log theo chính sách bảo mật.
- **Ảnh hưởng:** có làm gián đoạn yêu cầu hợp lệ không; cơ chế chặn có gây lỗi giao dịch hoặc tăng độ trễ không?
- **Hướng xử lý:** phân biệt tấn công thực tế, hành vi hợp lệ bị nhận nhầm, và thiếu sót trong cấu hình/chính sách; mở issue sửa nguyên nhân nếu có lỗ hổng.

### 3.3. Triển khai RASP an toàn

Một quy trình thực tế:

1. **Kiểm tra tương thích** agent/runtime, mức tiêu thụ CPU/bộ nhớ, độ trễ, khả năng quan sát và cơ chế xử lý khi agent gặp lỗi.
2. **Bắt đầu ở chế độ monitor/detect** trong test hoặc staging; đo kết quả trên luồng nghiệp vụ thật.
3. **Thử tải và regression test** với các tình huống đăng nhập, thanh toán, tải tệp, truy vấn phức tạp, xử lý batch, lỗi ngoại lệ.
4. **Triển khai từng phần (canary)**, theo dõi tỷ lệ yêu cầu bị từ chối, cảnh báo nhầm, độ trễ, lỗi 5xx và phản hồi hỗ trợ khách hàng.
5. **Chỉ bật block cho chính sách đã xác minh**, có người chịu trách nhiệm, kênh theo dõi và phương án rollback; tiếp tục đánh giá sau khi nâng cấp.
6. **Ưu tiên vá lỗ hổng trong ứng dụng**. RASP giúp giảm một phần rủi ro vận hành trong lúc xử lý, không phải lý do để trì hoãn bản vá vô thời hạn.

Không nên tự động đưa mọi cảnh báo RASP vào trạng thái “lỗ hổng xác nhận” hoặc lấy số yêu cầu bị chặn làm thước đo duy nhất về mức an toàn.

## 4. Kiểm thử bảo mật thủ công: hiểu quyền và logic nghiệp vụ

Các công cụ có thể kiểm tra quy tắc đã biết, nhưng chúng thường không biết ý nghĩa của “đơn hàng thuộc người mua”, “giám đốc chi nhánh chỉ phê duyệt trong hạn mức”, hay “mã khuyến mại chỉ được sử dụng một lần”. Người kiểm thử thủ công dựa vào hiểu biết nghiệp vụ và thiết kế để tìm ra các cách lạm dụng quy trình.

Các nhóm rủi ro thường cần suy luận thủ công:

- **Phân quyền cấp đối tượng (BOLA/IDOR):** người dùng hợp lệ cố truy cập tài nguyên thuộc một người dùng khác bằng cách thay ID.
- **Phân quyền theo chức năng:** role chỉ có quyền xem lại có thể gọi API duyệt, hủy hoặc xuất dữ liệu?
- **Logic trạng thái:** có thể bỏ qua bước phê duyệt, dùng lại mã giảm giá, chuyển trạng thái không hợp lệ, hoặc thay đổi giá sau xác nhận?
- **Chuỗi hành vi:** nhiều thao tác riêng lẻ có vẻ bình thường nhưng khi kết hợp tạo thành vượt quyền hay lộ thông tin.
- **Các giả định thiết kế:** giới hạn số lần, thứ tự xử lý, đồng thời hóa, cách ứng dụng tin cậy dữ liệu do client cung cấp.

Kiểm thử thủ công không nhất thiết chỉ là pentest ở cuối dự án. Nó còn bao gồm threat modeling, security code review theo ngữ cảnh, exploratory testing, kiểm tra quyền theo vai trò và xác minh cảnh báo tự động. Đối với mục tiêu an toàn, chỉ kiểm thử trong **phạm vi tài sản, tài khoản, môi trường và mức tác động đã được cho phép**.

### 4.1. Ví dụ: API xem đơn hàng

Giả sử người mua A và B có các đơn hàng riêng. Endpoint như sau:

~~~http
GET /api/orders/481
Authorization: Bearer <token-cua-nguoi-dung-A>
~~~

Một test chức năng có thể chỉ xác nhận A xem được đơn hàng của A. Kiểm thử bảo mật thủ công bổ sung trường hợp **A thử xem đơn hàng thuộc B**, với dữ liệu thử nghiệm và quyền truy cập hợp lệ để kiểm thử. Kết quả mong đợi là ứng dụng từ chối theo chính sách (ví dụ HTTP 403 hoặc 404 nhất quán), không trả về chi tiết đơn hàng B. Đồng thời phải kiểm tra rằng A vẫn xem được đơn hàng của mình, tránh nhầm lỗi chức năng với bản sửa bảo mật.

Thử nghiệm này cần người kiểm thử hiểu **quy tắc sở hữu dữ liệu**; một DAST scanner chỉ nhìn HTTP có thể không tự biết quan hệ chủ sở hữu giữa hai tài khoản. SAST có thể thấy chỗ truy vấn thiếu điều kiện lọc theo chủ sở hữu nếu quy tắc được mã hóa rõ ràng; IAST có thể ghi lại truy vấn đã chạy; nhưng việc chứng minh BOLA thường đòi hỏi test nhiều danh tính và kỳ vọng phân quyền cụ thể.

### 4.2. Quy trình kiểm thử thủ công có thể kiểm chứng

1. **Xác định phạm vi và giả thuyết:** tài sản, chức năng, tài khoản test, quyền dự kiến và dữ liệu được phép sử dụng.
2. **Lập ma trận vai trò – hành động – đối tượng:** ai được xem/sửa/xóa/duyệt tài nguyên nào, trong trạng thái nào?
3. **Kiểm thử trường hợp hợp lệ và không hợp lệ:** với ít nhất hai danh tính khi kiểm tra quyền sở hữu; ghi lại điều kiện ban đầu và kết quả.
4. **Giảm tác động:** dùng dữ liệu giả lập; tránh thao tác phá hủy, tăng tải ngoài thỏa thuận hoặc chạm vào dữ liệu người dùng thật.
5. **Viết phát hiện đủ tái hiện:** precondition, request/flow đã rút gọn và khử bí mật, actual versus expected, tác động, nguyên nhân khả dĩ và cách sửa.
6. **Retest và biến thành test tự động** nếu có thể, đặc biệt với lỗi phân quyền, luồng nghiệp vụ cốt lõi và regression dễ tái phát.

Một kết quả thủ công có giá trị khi người khác có thể tái hiện trong phạm vi được phép và đối chiếu nó với quy tắc nghiệp vụ rõ ràng.

## 5. Một lỗ hổng, năm góc nhìn

Xem đoạn Python **cố ý không an toàn**, chỉ để phân tích trong tài liệu hoặc môi trường test:

~~~python
def get_order(request, db):
    order_id = request.query["order_id"]
    sql = f"SELECT id, owner_id, total FROM orders WHERE id = '{order_id}'"
    return db.query_one(sql)
~~~

Có hai vấn đề cần xem xét độc lập:

1. Dữ liệu từ request được ghép trực tiếp vào câu SQL, tạo nguy cơ **SQL injection**.
2. Truy vấn không ràng buộc đơn hàng với danh tính đang đăng nhập, tạo nguy cơ **BOLA/IDOR** nếu không có lớp kiểm tra quyền tương đương ở nơi khác.

| Kỹ thuật | Điều có thể phát hiện hoặc hỗ trợ trong ví dụ |
| --- | --- |
| **Semgrep/CodeQL (SAST)** | Cảnh báo SQL dựng bằng nội suy chuỗi, gợi ý nơi cần xem lại mã; phát hiện BOLA phụ thuộc quy tắc và hiểu biết phân quyền |
| **ZAP hoặc DAST khác** | Gửi yêu cầu đến ứng dụng test và tìm biểu hiện SQL injection qua phản hồi; không nhất thiết hiểu logic chủ sở hữu |
| **IAST** | Khi endpoint được test, ghi dấu đường dữ liệu từ query parameter tới thao tác SQL, cung cấp ngữ cảnh runtime |
| **RASP** | Ở runtime, có thể ghi nhận/cảnh báo/chặn một số thao tác SQL đáng ngờ nếu agent và chính sách hỗ trợ |
| **Thủ công** | Dùng tài khoản A/B và đơn hàng test để xác minh quy tắc sở hữu; phân tích cả nguy cơ SQL injection lẫn lỗi vượt quyền |

Một hướng sửa là dùng truy vấn tham số hóa **và** kiểm tra quyền sở hữu trong cùng đường xử lý:

~~~python
def get_order(request, db, current_user):
    order_id = request.query["order_id"]
    sql = """
        SELECT id, owner_id, total
        FROM orders
        WHERE id = ? AND owner_id = ?
    """
    return db.query_one(sql, (order_id, current_user.id))
~~~

Đây là mã minh họa: cú pháp tham số tùy driver và ứng dụng còn phải xác thực, xử lý trạng thái “không tìm thấy”, kiểm soát quyền ở các thao tác khác. Bản sửa phải đi kèm test cho **đơn hàng của chính mình**, **đơn hàng của tài khoản khác** và **đầu vào bất thường**. Không dùng chính sách RASP để thay thế hai thay đổi trong mã này.

## 6. Chọn kỹ thuật theo rủi ro và điều kiện thực tế

| Tình huống | Ưu tiên và lý do |
| --- | --- |
| Mỗi pull request đều thay đổi mã nguồn | **SAST (Semgrep/CodeQL) + code review** để nhận phản hồi sớm; test bảo mật được bổ sung theo mức rủi ro |
| Có bản triển khai staging và cần quan sát bề mặt HTTP/API | **DAST (ví dụ ZAP)** để kiểm thử từ bên ngoài trong phạm vi được phép |
| Có test tích hợp/E2E đáng tin cậy và cài được agent trong môi trường test | **IAST** chạy đồng thời với test, bổ sung bằng chứng đường thực thi và giúp triage |
| Ứng dụng production có rủi ro cần lớp phản ứng trong thời gian chạy | **RASP** sau khi đánh giá tương thích, hiệu năng và cảnh báo nhầm; vẫn cần kế hoạch sửa mã |
| Chức năng chuyển tiền, hoàn tiền, phân quyền, phê duyệt, logic nhiều bước | **Kiểm thử thủ công dựa trên threat model**, sau đó đưa các case tái hiện được vào automation |
| Ứng dụng bên thứ ba không có mã nguồn hoặc không thể gắn agent | **DAST + kiểm thử thủ công theo phạm vi**; SAST/IAST có thể không khả dụng |
| Một cảnh báo tự động gây tranh cãi về độ nghiêm trọng | **Xác minh thủ công**, dùng code context của SAST, hành vi DAST và chứng cứ IAST/RASP nếu có |

Việc lựa chọn phải dựa trên **tài sản cần bảo vệ, loại rủi ro, quyền truy cập kỹ thuật, độ bao phủ kiểm thử và chi phí vận hành**. Không có một thứ tự cứng “IAST tốt hơn DAST” hoặc “RASP tốt hơn SAST”: chúng giải quyết những câu hỏi khác nhau.

## 7. Đưa các lớp kiểm tra vào CI/CD và vận hành

Một cách bố trí phù hợp cho nhóm đã dùng Semgrep, CodeQL và ZAP:

~~~mermaid
flowchart TD
    PR["Pull request"] --> ST["SAST: Semgrep / CodeQL"]
    ST --> T["Build + unit/integration tests"]
    T --> STAGE["Triển khai vào môi trường staging"]
    STAGE --> E2E["E2E/API tests có gắn IAST nếu phù hợp"]
    STAGE --> D["DAST: ZAP trên phạm vi staging cho phép"]
    E2E --> TRIAGE["Đối chiếu phát hiện, xác minh, sửa và retest"]
    D --> TRIAGE
    TRIAGE --> G{"Đạt tiêu chí phát hành?"}
    G -->|Chưa| PR
    G -->|Đạt| RELEASE["Phát hành có kiểm soát"]
    RELEASE --> MON["Quan sát vận hành; RASP monitor/block theo chính sách"]
    MAN["Kiểm thử thủ công theo rủi ro, thay đổi lớn, định kỳ"] --> TRIAGE
~~~

**Trên pull request:** SAST cho vòng phản hồi nhanh về pattern nguy hiểm và luồng dữ liệu có thể phân tích tĩnh. Cảnh báo cần gắn với trách nhiệm xử lý, độ tin cậy và quy tắc chặn phù hợp; việc chặn toàn bộ build vì mọi cảnh báo mức thấp có thể gây quá tải và dẫn tới bỏ qua hàng loạt.

**Trong staging:** dùng test API/E2E để đi qua các đường nghiệp vụ quan trọng. Nếu có IAST, cài đặt đúng phiên bản agent và thu kết quả gắn với build/test. Chạy ZAP trên môi trường có quyền kiểm thử, định nghĩa phạm vi, tài khoản và giới hạn tác động rõ ràng. Kiểm tra các luồng đăng nhập, phân quyền và thao tác ghi dữ liệu bằng test riêng, vì một lượt quét tự động không bảo đảm bao phủ những luồng này.

**Trước khi phát hành thay đổi rủi ro cao:** kiểm thử thủ công những gì scanner khó hiểu, đặc biệt ranh giới tenant, vai trò, trạng thái giao dịch và điều kiện đua. Phát hiện quan trọng phải được xác minh, sửa và retest; ngoại lệ/acceptance cần được ghi lại với chủ sở hữu và thời hạn theo quy trình của tổ chức.

**Trong production:** quan sát sự kiện an ninh và, nếu dùng RASP, đánh giá hành vi trên lưu lượng thật. Các quyết định block ảnh hưởng trực tiếp đến khả dụng; do đó cần monitor, dữ liệu đo hiệu năng, quy trình xử lý nhầm và rollback. Không chạy các phép quét chủ động gây tác động lên production ngoài phạm vi được cho phép.

### 7.1. Gắn kết quả với cùng một bản phát hành

Một bản ghi phát hiện hữu ích nên chứa những thông tin sau, khi công cụ cung cấp được:

| Trường | Mục đích |
| --- | --- |
| Repository, commit/build, môi trường, thời gian | Biết chính xác kết quả thuộc phiên bản nào |
| Công cụ/loại kỹ thuật và rule ID | Hiểu cách cảnh báo được tạo |
| Đường mã, endpoint, source/sink hoặc request/response đã khử bí mật | Tái hiện và tìm nguyên nhân |
| Điều kiện test/role, mức độ bao phủ liên quan | Tránh suy luận quá mức từ việc “không có cảnh báo” |
| Trạng thái triage và người phụ trách | Theo dõi xử lý và tránh đếm lặp |
| Link issue, bản sửa, test hồi quy và bằng chứng retest | Chứng minh kết quả đã được xử lý |

Không đẩy token, mật khẩu, cookie, thông tin cá nhân hoặc nội dung nhạy cảm của khách hàng vào artifact CI, log IAST hay cảnh báo RASP. Dữ liệu bằng chứng cần được giảm thiểu và kiểm soát truy cập.

### 7.2. Phân loại và xử lý cảnh báo sai

Một quy trình triage tối thiểu:

1. **Gộp các cảnh báo trùng nguyên nhân:** cùng điểm mã/endpoint và cùng điều kiện lỗi có thể được phát hiện bởi SAST, DAST, IAST hoặc người kiểm thử.
2. **Kiểm tra tính hợp lệ:** cảnh báo có đúng build, reachable path, quyền và cấu hình không? Dùng bằng chứng thực thi nếu có, nhưng không phủ nhận cảnh báo SAST chỉ vì IAST chưa chạy qua nhánh đó.
3. **Phân biệt trạng thái:** *confirmed* (đã xác nhận), *needs investigation* (chưa đủ bằng chứng), *false positive* (có bằng chứng không phải lỗ hổng), *accepted risk* (rủi ro có thật được chấp thuận theo quy trình), *fixed* (đã sửa và retest).
4. **Sửa nguyên nhân, thêm regression test** và ghi nhận hạn xử lý theo mức ảnh hưởng thực tế.
5. **Nếu suppress cảnh báo sai:** giới hạn phạm vi suppression, giải thích lý do, có người sở hữu và thời điểm xem lại; tránh tắt cả nhóm rule khi chỉ một finding sai.

Ví dụ: SAST đánh dấu biến nhập từ người dùng xuất hiện trước một SQL query. Người kiểm tra thấy mã thực tế dùng prepared statement và dữ liệu luôn truyền qua binding parameter, nên có thể phân loại cảnh báo tương ứng là false positive **khi đã kiểm chứng được luồng đi tới sink**. Trái lại, không thấy phản hồi bất thường khi quét DAST một lần không phải bằng chứng đủ để đóng cảnh báo SAST về đường mã chưa được test.

### 7.3. Đo lường điều gì?

Đừng chỉ đếm tổng số cảnh báo hoặc yêu cầu bị RASP chặn. Theo dõi cả:

- **Độ bao phủ test:** tuyến API, vai trò và luồng nghiệp vụ trọng yếu được chạy; đặc biệt là phần được IAST quan sát.
- **Khả năng xử lý:** thời gian xác minh, thời gian sửa, tỷ lệ phát hiện đã retest, số lỗi tái xuất hiện.
- **Chất lượng cảnh báo:** số cảnh báo trùng, tỷ lệ false positive đã xác minh, mức độ hữu ích của bằng chứng.
- **Ảnh hưởng vận hành RASP:** số block nhầm, độ trễ, lỗi phát sinh, khối lượng sự kiện, thời gian phản ứng và khả năng rollback.
- **Kiểm thử thủ công:** bao nhiêu ranh giới quyền và luồng nghiệp vụ có ma trận test, kết quả test/issue và test hồi quy tương ứng.

Độ bao phủ test không tương đương “độ bao phủ mọi lỗ hổng”; tỷ lệ cảnh báo thấp cũng không tự động chứng minh ứng dụng an toàn.

## 8. Những nhầm lẫn cần tránh

| Nhận định dễ nhầm | Cách hiểu đúng |
| --- | --- |
| “IAST không báo lỗi nên toàn bộ mã an toàn.” | IAST phụ thuộc đường thực thi đã kích hoạt và phạm vi công cụ hỗ trợ. |
| “IAST thay thế SAST hoặc DAST.” | IAST bổ sung ngữ cảnh thực thi; SAST vẫn quét mã chưa chạy và DAST vẫn nhìn từ bên ngoài. |
| “RASP chặn được tấn công tức là hết lỗ hổng.” | RASP là lớp bảo vệ vận hành; vẫn phải xử lý nguyên nhân trong ứng dụng. |
| “Mỗi sự kiện RASP là một lỗ hổng đã khai thác.” | Phải phân biệt dấu hiệu tấn công, hành vi bị chặn, cảnh báo nhầm và tác động thực tế. |
| “Scanner sẽ tự phát hiện mọi lỗi phân quyền.” | Phần lớn bài toán quyền và nghiệp vụ cần dữ liệu theo vai trò, mô hình quyền và xác minh thủ công. |
| “Không có phát hiện sau một lần quét nghĩa là không có rủi ro.” | Kết luận chỉ có giá trị trong phạm vi, phiên bản, tài khoản và luồng đã kiểm thử. |
| “False positive và accepted risk là một.” | False positive là cảnh báo không đúng sau xác minh; accepted risk là rủi ro có thật được chấp nhận có chủ đích. |

## 9. Bài tập tình huống tự kiểm tra

**Tình huống A.** Một API Java có bộ integration test chạy hàng ngày. Đội muốn biết đầu vào không tin cậy có đi tới hàm thực thi câu lệnh SQL khi test chạy không. Có quyền cài agent ở staging.  
**Gợi ý lựa chọn:** IAST phối hợp integration test, cùng với SAST để kiểm tra mã và DAST để xác minh biểu hiện bên ngoài. Phải bảo đảm test kích hoạt API liên quan.

**Tình huống B.** Một hệ thống đang hoạt động có cảnh báo về hành vi đầu vào nguy hiểm; bản vá cần qua quy trình kiểm thử. Nhóm muốn tăng khả năng phát hiện và giảm một phần rủi ro runtime trong thời gian xử lý.  
**Gợi ý lựa chọn:** cân nhắc RASP theo chế độ monitor trước, đánh giá tương thích/hiệu năng và chỉ block có kiểm soát sau khi xác minh; vẫn ưu tiên sửa nguyên nhân và retest.

**Tình huống C.** Một người dùng thường có thể gửi yêu cầu phê duyệt giao dịch thuộc bộ phận khác bằng cách thay mã giao dịch, nhưng scanner chỉ thấy HTTP 200 ở các trường hợp thông thường.  
**Gợi ý lựa chọn:** kiểm thử thủ công với ma trận quyền và hai tài khoản test; đánh giá phản hồi, tác động và test hồi quy cho điều kiện phân quyền. SAST/IAST có thể bổ sung ngữ cảnh nhưng không thay thế việc kiểm chứng quy tắc nghiệp vụ.

**Tình huống D.** Nhóm nhận cảnh báo SAST tại một hàm ít khi được chạy. IAST và DAST hiện không phát hiện gì.  
**Gợi ý xử lý:** kiểm tra đường dữ liệu và điều kiện kích hoạt trong mã, tạo test có kiểm soát nếu phù hợp, rồi xác minh. Không đánh dấu false positive chỉ vì hai công cụ runtime chưa đi qua hàm.

## Ghi nhớ

IAST giúp nhìn thấy **đường dữ liệu và ngữ cảnh khi test thực thi**; RASP giúp **quan sát và có thể phản ứng khi ứng dụng đang chạy**; kiểm thử thủ công giúp **xác minh khả năng lạm dụng và các quy tắc nghiệp vụ**. Trong một quy trình DevSecOps dựa trên SAST và DAST, phối hợp ba kỹ thuật này theo rủi ro, độ bao phủ và quyền kiểm thử sẽ tạo ra bằng chứng tốt hơn và khả năng bảo vệ nhiều lớp. Mục tiêu cuối cùng vẫn là **phát hiện đúng, xác minh được, sửa tận gốc và kiểm thử lại**.
