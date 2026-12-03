# Control dependency

Control dependency (sự phụ thuộc giữa các kiểm soát) là mối quan hệ trong đó một kiểm soát cần một hoặc nhiều kiểm soát, thành phần, dịch vụ, dữ liệu, nhân sự hoặc quy trình khác để được thiết kế, triển khai, vận hành, giám sát hay tạo bằng chứng. Khi một thành phần phụ thuộc không sẵn sàng hoặc mất hiệu lực, kiểm soát dựa vào nó có thể suy giảm hoặc thất bại theo.

Trong module **SECURITY_GOVERNANCE_RISK**, hiểu rõ control dependency giúp tổ chức đánh giá hiệu lực kiểm soát theo toàn bộ chuỗi hoạt động thay vì chỉ xem từng kiểm soát riêng lẻ. Một kiểm soát có thể được thiết kế tốt nhưng vẫn không đạt mục tiêu nếu phụ thuộc vào dịch vụ định danh đang lỗi, nguồn nhật ký không đầy đủ, dữ liệu tài sản lỗi thời, quy trình phê duyệt không hoạt động hoặc một nhóm nhân sự duy nhất.

Mục tiêu của phân tích phụ thuộc là nhận diện các quan hệ quan trọng, hiểu hậu quả khi một mắt xích thất bại, xác định điểm lỗi chung và thiết kế phương án duy trì hiệu lực. Kết quả cần được liên kết với risk register, control register, kiến trúc hệ thống, chủ sở hữu và bằng chứng vận hành.

## 1. Vì sao cần quản lý control dependency?

Kiểm soát an toàn thông tin hiếm khi hoạt động độc lập. Một quy trình rà soát quyền cần danh sách tài khoản chính xác, dữ liệu về người quản lý, hệ thống quản lý yêu cầu, người phê duyệt và quy trình thu hồi quyền. Nếu một thành phần trong chuỗi không hoạt động, việc rà soát có thể không phát hiện hoặc không xử lý được quyền dư thừa.

Ví dụ, tổ chức triển khai SIEM để phát hiện đăng nhập bất thường. SIEM cần nguồn log từ hệ thống định danh, máy chủ và ứng dụng; cần đồng bộ thời gian; cần quy tắc phát hiện; cần người trực xử lý cảnh báo; và cần quy trình điều tra. Nếu log không được gửi, đồng hồ hệ thống lệch, cảnh báo không có người xử lý hoặc quy trình không có quyền khóa tài khoản, mục tiêu phát hiện và phản ứng sẽ không đạt.

Phân tích control dependency giúp:

- Nhận diện các kiểm soát không thể vận hành nếu thiếu thành phần hỗ trợ.
- Phát hiện điểm lỗi đơn và điểm phụ thuộc chung.
- Đánh giá tác động dây chuyền khi một kiểm soát hoặc dịch vụ thất bại.
- Tránh đánh giá hiệu lực dựa trên tài liệu hoặc cấu hình riêng lẻ.
- Xác định kiểm soát nào cần dự phòng, giám sát độc lập hoặc quy trình thay thế.
- Ưu tiên kiểm thử theo mức độ ảnh hưởng của phụ thuộc.
- Cải thiện khả năng giải trình khi kiểm toán hoặc đánh giá rủi ro.

Nếu không quản lý phụ thuộc, tổ chức có thể đánh giá quá cao hiệu lực của nhiều kiểm soát cùng lúc vì tất cả dựa trên một thành phần chưa được kiểm chứng.

## 2. Phân biệt control dependency với các quan hệ liên quan

Không phải mọi liên kết giữa hai kiểm soát đều là phụ thuộc. Cần xác định bản chất quan hệ để chọn cách quản lý.

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Dependency – Phụ thuộc | Kiểm soát A cần B để đạt mục tiêu hoặc vận hành | Rà soát quyền cần danh sách tài khoản chính xác |
| Shared dependency – Phụ thuộc chung | Nhiều kiểm soát cùng dựa vào một thành phần | MFA, SSO và quy trình thu hồi quyền cùng dựa vào dịch vụ định danh |
| Prerequisite – Điều kiện tiên quyết | Một hoạt động phải hoàn tất trước hoạt động khác | Kiểm kê tài sản trước khi quét lỗ hổng |
| Complementary control – Kiểm soát bổ trợ | Hai kiểm soát hỗ trợ nhau nhưng không nhất thiết kiểm soát này cần kiểm soát kia để hoạt động | Phân đoạn mạng và giám sát lưu lượng |
| Compensating control – Kiểm soát bù đắp | Biện pháp thay thế hoặc bù mục tiêu khi kiểm soát chuẩn chưa đáp ứng | Jump server có MFA thay cho MFA trực tiếp trên máy chủ cũ |
| Inherited control – Kiểm soát kế thừa | Hệ thống hoặc đơn vị dựa vào kiểm soát do nền tảng hoặc đơn vị khác cung cấp | Ứng dụng kế thừa kiểm soát bảo vệ trung tâm dữ liệu từ nhà cung cấp |
| Correlation – Tương quan | Hai kiểm soát hoặc kết quả có thể cùng biến động do nguyên nhân chung | Nhiều công cụ cùng suy giảm khi dịch vụ định danh lỗi |

Một quan hệ bổ trợ không nhất thiết là phụ thuộc. Ví dụ, EDR và phân đoạn mạng cùng giảm nguy cơ lan rộng nhưng mỗi biện pháp vẫn có thể hoạt động khi biện pháp kia ngừng. Ngược lại, kiểm soát phát hiện dựa trên log không thể hoạt động đúng nếu nguồn log không gửi dữ liệu.

## 3. Các loại phụ thuộc giữa kiểm soát

Có thể phân loại phụ thuộc theo thành phần mà kiểm soát cần đến.

| Loại phụ thuộc | Mô tả | Ví dụ |
|---|---|---|
| Công nghệ/hạ tầng | Cần hệ thống, mạng, máy chủ, nền tảng hoặc thiết bị | Tường lửa cần nguồn điện, mạng quản trị và bộ điều khiển |
| Danh tính và quyền truy cập | Cần dịch vụ xác thực, tài khoản, khóa hoặc quyền | Quy trình phê duyệt truy cập cần SSO và MFA |
| Dữ liệu | Cần dữ liệu chính xác, đầy đủ và cập nhật | Rà soát quyền cần CMDB và danh sách nhân sự |
| Nhật ký và giám sát | Cần log, đồng bộ thời gian, quy tắc và hệ thống cảnh báo | SIEM cần log từ ứng dụng và máy chủ |
| Quy trình | Cần thủ tục, phê duyệt, bàn giao và quy trình xử lý | Thu hồi quyền cần quy trình nghỉ việc |
| Nhân sự và kỹ năng | Cần người có năng lực, lịch trực và người thay thế | SOC cần chuyên viên phân tích cảnh báo |
| Nhà cung cấp | Cần dịch vụ, hỗ trợ, dữ liệu hoặc cam kết từ bên ngoài | Dịch vụ quét lỗ hổng cần nền tảng SaaS |
| Vật lý và môi trường | Cần địa điểm, nguồn điện, kiểm soát ra vào hoặc thiết bị | Camera giám sát cần nguồn điện và lưu trữ |
| Quản trị và thẩm quyền | Cần chính sách, khẩu vị, người phê duyệt hoặc cơ chế leo thang | Ngoại lệ cần cấp phê duyệt có thẩm quyền |

Một kiểm soát có thể có nhiều loại phụ thuộc. Chẳng hạn, kiểm soát quản lý bản vá cần dữ liệu tài sản, công cụ quét, kho bản vá, cửa sổ thay đổi, người phê duyệt và đội vận hành.

## 4. Phân biệt phụ thuộc trực tiếp và gián tiếp

Phụ thuộc trực tiếp là thành phần mà kiểm soát sử dụng ngay để thực hiện hoạt động. Phụ thuộc gián tiếp là thành phần nằm phía sau một hoặc nhiều lớp trung gian nhưng vẫn ảnh hưởng đến kết quả.

Ví dụ, quy trình phê duyệt quyền truy cập có thể phụ thuộc trực tiếp vào hệ thống quản lý yêu cầu. Hệ thống này lại phụ thuộc vào dịch vụ định danh, cơ sở dữ liệu, mạng và dịch vụ email. Nếu dịch vụ định danh lỗi, người phê duyệt không thể đăng nhập; nếu email lỗi, thông báo có thể không đến người cần xử lý.

Khi lập bản đồ, cần theo dõi cả hai loại:

- Thành phần mà kiểm soát gọi hoặc sử dụng trực tiếp.
- Dịch vụ nền tảng và nguồn dữ liệu hỗ trợ thành phần đó.
- Nhà cung cấp hoặc nhà thầu phụ vận hành dịch vụ.
- Nhân sự và quy trình cần để duy trì hoặc khôi phục.
- Quyền quản trị và cơ chế xác thực của từng thành phần.

Chỉ liệt kê thành phần trực tiếp có thể bỏ sót điểm lỗi chung nằm sâu trong kiến trúc hoặc chuỗi cung ứng.

## 5. Quan hệ phụ thuộc theo chuỗi và song song

Có thể xem xét cách các thành phần phối hợp để xác định một kiểm soát có thể tiếp tục hoạt động khi một thành phần thất bại hay không.

**Phụ thuộc nối tiếp (serial dependency):** các thành phần phải hoạt động theo chuỗi. Nếu một mắt xích thiết yếu thất bại, toàn bộ chức năng có thể không đạt mục tiêu.

Ví dụ: nguồn log → bộ thu thập → SIEM → quy tắc cảnh báo → người phân tích → quy trình phản ứng.

**Phụ thuộc song song (parallel dependency):** có nhiều thành phần hoặc đường thay thế, có thể cho phép hoạt động tiếp tục khi một thành phần thất bại. Tuy nhiên, cần xác minh phương án dự phòng thực sự độc lập và có thể chuyển đổi.

Ví dụ: hai nguồn giám sát độc lập hoặc hai đường kết nối quản trị được bảo vệ riêng biệt.

Không nên suy luận rằng có hai thành phần thì đã có dự phòng. Nếu cả hai dùng chung nguồn điện, tài khoản quản trị, mạng, nhà cung cấp hoặc kho cấu hình, một lỗi chung vẫn có thể làm cả hai thất bại.

## 6. Shared control và inherited control

**Shared control (kiểm soát dùng chung)** là kiểm soát được cung cấp cho nhiều hệ thống, đơn vị hoặc dịch vụ. **Inherited control (kiểm soát kế thừa)** là kiểm soát mà một hệ thống hoặc đơn vị dựa vào do một nền tảng, tổ chức mẹ hoặc nhà cung cấp vận hành.

Ví dụ, nhà cung cấp cloud có thể vận hành kiểm soát an ninh vật lý và nguồn điện cho nhiều khách hàng. Các ứng dụng triển khai trên nền tảng đó có thể kế thừa một phần kiểm soát. Tuy nhiên, ứng dụng vẫn chịu trách nhiệm với cấu hình, quyền truy cập, dữ liệu, nhật ký và các lớp kiểm soát thuộc phạm vi của mình.

Khi sử dụng kiểm soát dùng chung hoặc kế thừa, cần ghi:

- Đơn vị hoặc bên cung cấp kiểm soát.
- Mục tiêu và phạm vi kiểm soát được cung cấp.
- Hệ thống hoặc đơn vị nhận kiểm soát.
- Trách nhiệm của bên cung cấp và bên sử dụng.
- Bằng chứng bảo đảm và thời kỳ hiệu lực.
- Các điều kiện, giới hạn và phần trách nhiệm còn lại.
- Cách thông báo khi kiểm soát thay đổi hoặc thất bại.

Không nên coi chứng chỉ hoặc báo cáo bảo đảm của nhà cung cấp là bằng chứng rằng mọi kiểm soát của tổ chức đã được đáp ứng. Cần đối chiếu phạm vi dịch vụ, thời kỳ báo cáo, ngoại lệ và trách nhiệm phía khách hàng.

## 7. Xác định mục tiêu và ranh giới của kiểm soát

Trước khi phân tích phụ thuộc, cần xác định kiểm soát đang bảo vệ mục tiêu nào. Một tên kiểm soát có thể bao gồm nhiều hoạt động và nhiều mục tiêu khác nhau.

Ví dụ, “quản lý truy cập” có thể bao gồm:

- Xác minh danh tính người yêu cầu.
- Kiểm tra nhu cầu nghiệp vụ.
- Phê duyệt quyền.
- Cấp quyền trên hệ thống.
- Rà soát quyền định kỳ.
- Thu hồi quyền khi thay đổi vai trò hoặc nghỉ việc.
- Giám sát hoạt động đặc quyền.

Mỗi hoạt động có thể có phụ thuộc khác nhau. Phê duyệt quyền cần người quản lý và thông tin vai trò; cấp quyền cần hệ thống IAM; rà soát cần danh sách tài khoản và quyền; thu hồi cần dữ liệu nhân sự và quy trình bàn giao.

Nên xác định ranh giới của kiểm soát, đầu vào, đầu ra, tần suất, chủ sở hữu và tiêu chí hiệu lực. Điều này giúp tránh gán toàn bộ hiệu lực của một quy trình phức tạp cho một công cụ hoặc một nhóm vận hành.

## 8. Lập bản đồ control dependency

Bản đồ phụ thuộc mô tả kiểm soát nào cần thành phần nào, quan hệ đó quan trọng ra sao và điều gì xảy ra khi thành phần không hoạt động.

Một bản đồ tối thiểu nên có:

| Trường | Ý nghĩa |
|---|---|
| Control ID | Mã kiểm soát được phân tích |
| Dependent component | Thành phần mà kiểm soát phụ thuộc |
| Dependency type | Công nghệ, dữ liệu, nhân sự, quy trình, nhà cung cấp... |
| Relationship | Nối tiếp, song song, dùng chung, kế thừa... |
| Criticality | Mức quan trọng của phụ thuộc |
| Failure scenario | Cách phụ thuộc có thể thất bại |
| Impact | Ảnh hưởng đến mục tiêu kiểm soát |
| Fallback | Phương án thay thế khi thất bại |
| Owner | Chủ sở hữu thành phần và kiểm soát |
| Evidence | Bằng chứng về quan hệ và hiệu lực |
| Review date | Ngày xác minh gần nhất |

Có thể biểu diễn bằng sơ đồ hướng. Mũi tên cần có quy ước rõ, chẳng hạn từ kiểm soát đến thành phần mà nó cần. Không nên dùng sơ đồ chỉ để mô tả kiến trúc mà không chỉ ra mục tiêu kiểm soát và hậu quả khi phụ thuộc thất bại.

~~~mermaid
flowchart TD
    A[Kiểm soát phát hiện đăng nhập bất thường] --> B[Nguồn log]
    A --> C[Quy tắc phát hiện]
    A --> D[Nhân sự SOC]
    B --> E[Dịch vụ định danh]
    B --> F[Máy chủ và ứng dụng]
    C --> G[Kho cấu hình và use case]
    D --> H[Quy trình ứng phó]
    H --> I[Quyền khóa tài khoản]
    I --> E
~~~

Sơ đồ cho thấy kiểm soát phát hiện phụ thuộc vào nguồn log, quy tắc, nhân sự và quy trình phản ứng. Nếu cảnh báo được tạo nhưng nhân sự không có quyền hoặc quy trình khóa tài khoản không hoạt động, mục tiêu giảm thời gian phơi lộ vẫn không đạt.

## 9. Xác định mức độ quan trọng của phụ thuộc

Không phải mọi phụ thuộc đều quan trọng như nhau. Cần xác định mức độ mà sự thất bại của thành phần làm suy giảm mục tiêu kiểm soát.

Có thể đánh giá theo các yếu tố:

- Mức độ thiết yếu đối với hoạt động kiểm soát.
- Có thành phần thay thế hay không.
- Thời gian có thể hoạt động khi phụ thuộc bị gián đoạn.
- Phạm vi tài sản và quy trình bị ảnh hưởng.
- Mức độ phụ thuộc của các kiểm soát khác vào cùng thành phần.
- Khả năng phát hiện sự cố ở thành phần phụ thuộc.
- Thời gian và độ phức tạp để khôi phục.
- Mức độ độc lập của phương án dự phòng.
- Hậu quả đối với rủi ro, nghĩa vụ và hoạt động.

Ví dụ, hệ thống email có thể là phương tiện thông báo cho quy trình phê duyệt. Nếu email ngừng hoạt động, yêu cầu vẫn có thể được xử lý qua cổng quản lý công việc. Trong trường hợp này, email là phụ thuộc có phương án thay thế. Nhưng nếu hệ thống phê duyệt chỉ gửi thông báo qua email và không có hàng đợi hoặc giao diện kiểm tra, phụ thuộc có thể trở nên trọng yếu.

## 10. Điểm lỗi đơn và nguyên nhân chung

Single point of failure (SPOF – điểm lỗi đơn) là thành phần mà khi thất bại có thể làm mất chức năng quan trọng vì không có phương án thay thế đủ hiệu lực.

Common-cause failure (lỗi do nguyên nhân chung) xảy ra khi một nguyên nhân có thể làm nhiều thành phần hoặc kiểm soát thất bại cùng lúc.

Ví dụ:

- Nhiều kiểm soát xác thực cùng dựa vào một dịch vụ định danh.
- Hai hệ thống giám sát cùng gửi cảnh báo qua một kênh duy nhất.
- Bản sao lưu và dữ liệu sản xuất cùng chịu quyền xóa của một tài khoản.
- Hai đường mạng dự phòng cùng đi qua một thiết bị hoặc tuyến vật lý.
- Nhiều kiểm soát cùng dùng một danh mục tài sản không được cập nhật.

SPOF thường là một thành phần đơn lẻ có vai trò không thể thay thế; common-cause failure nhấn mạnh nguyên nhân chung có thể tác động nhiều thành phần. Một thành phần có thể vừa là SPOF vừa là điểm gây lỗi chung.

Khi phát hiện, cần xác định mức chấp nhận, phương án dự phòng, cách phát hiện thất bại và người chịu trách nhiệm. Không nên mặc định mọi SPOF đều phải loại bỏ; có thể tồn tại vì chi phí hoặc kiến trúc, nhưng cần được đánh giá, phê duyệt và giám sát phù hợp.

## 11. Phân tích tác động dây chuyền

Khi một phụ thuộc thất bại, tác động có thể lan từ thành phần nền tảng đến nhiều kiểm soát và sau đó đến tài sản, quy trình nghiệp vụ.

Ví dụ:

1. Dịch vụ định danh ngừng hoạt động.
2. Nhân viên SOC không đăng nhập được vào SIEM.
3. Cảnh báo vẫn được tạo nhưng không được xử lý kịp thời.
4. Quy trình khóa tài khoản và cô lập thiết bị bị chậm.
5. Kẻ tấn công có thêm thời gian truy cập.
6. Nhiều hệ thống và dữ liệu có thể bị ảnh hưởng.

Phân tích cần xác định:

- Thành phần khởi phát và điều kiện thất bại.
- Kiểm soát trực tiếp bị ảnh hưởng.
- Các kiểm soát phụ thuộc tiếp theo.
- Thời gian trước khi phát hiện và kích hoạt phương án thay thế.
- Phạm vi rủi ro tăng lên.
- Hậu quả đến tài sản, quy trình và nghĩa vụ.
- Điểm có thể ngăn chặn hoặc giới hạn lan truyền.

Không nên chỉ mô tả chuỗi kỹ thuật. Cần chuyển kết quả thành hậu quả đối với mục tiêu kiểm soát và rủi ro của tổ chức.

## 12. Phụ thuộc vòng và quan hệ khó quan sát

Một số phụ thuộc tạo thành vòng, trong đó kiểm soát này cần kiểm soát hoặc dịch vụ kia để hoạt động, còn dịch vụ kia lại cần kiểm soát đầu tiên.

Ví dụ, quy trình khôi phục tài khoản quản trị cần hệ thống email để xác minh; hệ thống email lại dùng chính nền tảng định danh đang gặp sự cố. Nếu không có phương án xác minh độc lập, tổ chức có thể không khôi phục được quyền quản trị khi cần.

Các dạng phụ thuộc vòng khác:

- Khôi phục SIEM cần hệ thống quản lý khóa, nhưng hệ thống quản lý khóa cần SIEM để cấp quyền truy cập.
- Quy trình ứng phó cần nền tảng ticket, nhưng nền tảng ticket cần mạng hoặc danh tính đang bị gián đoạn.
- Sao lưu cấu hình cần tài khoản quản trị, nhưng tài khoản đó chỉ có thể khôi phục từ hệ thống đang lỗi.

Cần nhận diện những hoạt động khẩn cấp có thể phải vận hành khi hệ thống bình thường không sẵn sàng. Quy trình khẩn cấp nên có cơ chế truy cập, xác minh, phê duyệt và ghi nhận độc lập nhưng vẫn được bảo vệ chặt chẽ.

## 13. Đánh giá phụ thuộc vào dữ liệu

Nhiều kiểm soát dựa vào dữ liệu để xác định phạm vi, đưa ra quyết định hoặc chứng minh hiệu lực. Dữ liệu thiếu, sai hoặc lỗi thời có thể khiến kiểm soát thất bại mà không có lỗi kỹ thuật rõ ràng.

Ví dụ:

- Rà soát quyền truy cập dựa vào danh sách tài khoản không đầy đủ.
- Quản lý bản vá dựa vào CMDB thiếu máy chủ.
- Phân loại dữ liệu dựa vào nhãn không chính xác.
- Kiểm tra nhà cung cấp dựa vào danh sách hợp đồng cũ.
- Theo dõi ngoại lệ dựa vào ngày hết hạn không được cập nhật.

Cần xác minh:

- Nguồn dữ liệu có đáng tin cậy và được quản lý không?
- Dữ liệu có đủ phạm vi, chính xác và cập nhật không?
- Có đối soát với nguồn độc lập không?
- Ai chịu trách nhiệm chất lượng dữ liệu?
- Có phát hiện dữ liệu thiếu hoặc bất thường không?
- Khi dữ liệu không sẵn sàng, kiểm soát có phương án thay thế không?

Một kiểm soát tự động có thể chạy thành công về mặt kỹ thuật nhưng vẫn tạo kết quả sai nếu dữ liệu đầu vào không đầy đủ. Vì vậy, chất lượng dữ liệu là một phần của hiệu lực kiểm soát.

## 14. Phụ thuộc vào nhân sự và năng lực

Kiểm soát có thể phụ thuộc vào người có kỹ năng hoặc thẩm quyền đặc biệt. Nếu chỉ một người có thể thực hiện, phê duyệt hoặc khôi phục, sự vắng mặt của người đó có thể làm kiểm soát ngừng hoạt động.

Cần xem xét:

- Có người thay thế đủ năng lực không?
- Tài liệu vận hành có đầy đủ và được cập nhật không?
- Quyền truy cập có được cấp riêng theo cá nhân không?
- Có phân tách nhiệm vụ và kiểm tra chéo không?
- Lịch trực có đáp ứng thời gian phản ứng yêu cầu không?
- Kiến thức có tập trung ở nhà cung cấp hoặc một cá nhân không?
- Có diễn tập khi người chủ chốt không sẵn sàng không?

Biện pháp giảm phụ thuộc gồm đào tạo chéo, tài liệu hóa, kế hoạch bàn giao, luân phiên nhiệm vụ, người thay thế và quy trình leo thang. Không nên giải quyết bằng cách dùng chung tài khoản hoặc chia sẻ bí mật xác thực, vì điều đó làm suy giảm khả năng truy xuất trách nhiệm.

## 15. Phụ thuộc vào nhà cung cấp và dịch vụ bên ngoài

Một kiểm soát có thể do nhà cung cấp cung cấp hoặc cần dịch vụ bên ngoài để hoạt động. Ví dụ, công cụ quét lỗ hổng SaaS cần dịch vụ cloud, thông tin xác thực, kết nối mạng và hỗ trợ kỹ thuật.

Cần xem xét:

- Phạm vi dịch vụ và thành phần mà nhà cung cấp chịu trách nhiệm.
- SLA, thời gian hỗ trợ và cam kết phục hồi.
- Nhà thầu phụ và nền tảng phía sau.
- Cách thông báo sự cố và thay đổi dịch vụ.
- Khả năng xuất dữ liệu và chuyển đổi nhà cung cấp.
- Bằng chứng kiểm soát, báo cáo bảo đảm và ngoại lệ.
- Phụ thuộc vào khu vực địa lý hoặc hạ tầng dùng chung.
- Khả năng duy trì kiểm soát khi nhà cung cấp không sẵn sàng.

Không nên coi việc thuê ngoài là chuyển toàn bộ trách nhiệm kiểm soát. Tổ chức vẫn cần xác định phần trách nhiệm của mình, cách giám sát và phương án khi dịch vụ không đáp ứng.

## 16. Xác minh phụ thuộc và hiệu lực kiểm soát

Bản đồ phụ thuộc cần được xác minh bằng bằng chứng thực tế. Sơ đồ thiết kế hoặc tài liệu nhà cung cấp chỉ là một nguồn thông tin.

Các cách xác minh:

- Phỏng vấn chủ sở hữu kiểm soát và nhóm vận hành.
- Đối chiếu kiến trúc với cấu hình và luồng kết nối thực tế.
- Kiểm tra danh sách tài sản, tài khoản, nguồn log và dịch vụ tích hợp.
- Rà soát hợp đồng, SLA và tài liệu trách nhiệm nhà cung cấp.
- Kiểm tra nhật ký, cảnh báo và quy trình xử lý.
- Thử nghiệm khi thành phần phụ thuộc bị gián đoạn trong môi trường được kiểm soát.
- Diễn tập quy trình thay thế và khôi phục.
- Kiểm tra mẫu các lần kiểm soát thực hiện trong kỳ.

Cần phân biệt ba khía cạnh:

1. **Thiết kế:** phụ thuộc có được nhận diện và xử lý trong thiết kế kiểm soát không?
2. **Triển khai:** phương án dự phòng và cơ chế giám sát đã được áp dụng đúng phạm vi chưa?
3. **Vận hành:** khi phụ thuộc lỗi hoặc suy giảm, kiểm soát có tiếp tục đạt mục tiêu hay chuyển sang phương án thay thế đúng cách không?

Nếu chỉ kiểm tra thành phần đang hoạt động bình thường, tổ chức chưa có bằng chứng về khả năng chịu lỗi. Cần kiểm thử theo kịch bản phù hợp và được phê duyệt.

## 17. Thiết kế để giảm phụ thuộc nguy hiểm

Không phải phụ thuộc nào cũng cần loại bỏ. Một số phụ thuộc là cần thiết và hợp lý. Mục tiêu là giảm các phụ thuộc tạo ra mức rủi ro không phù hợp hoặc không có phương án xử lý.

Các nguyên tắc thiết kế:

- Tránh để nhiều kiểm soát trọng yếu cùng phụ thuộc một thành phần duy nhất nếu hậu quả không chấp nhận được.
- Tách biệt quyền quản trị và cơ chế xác thực cho các thành phần quan trọng.
- Duy trì nguồn log hoặc phương tiện giám sát độc lập khi phù hợp.
- Có phương án thủ công hoặc ngoại tuyến cho hoạt động khẩn cấp.
- Bảo vệ dữ liệu cấu hình và bản sao lưu khỏi cùng quyền xóa.
- Duy trì phương án thay thế cho nhà cung cấp hoặc dịch vụ trọng yếu.
- Tài liệu hóa quy trình và đào tạo người thay thế.
- Thiết kế khả năng suy giảm có kiểm soát khi thành phần hỗ trợ không sẵn sàng.
- Giám sát tình trạng phụ thuộc và cảnh báo trước khi kiểm soát mất hiệu lực.

Đa dạng hóa không phải lúc nào cũng tốt hơn. Nhiều nền tảng có thể làm tăng độ phức tạp, chi phí, sai lệch cấu hình và bề mặt tấn công. Cần so sánh lợi ích giảm phụ thuộc với rủi ro mới do thiết kế đa dạng tạo ra.

## 18. Thiết kế phương án dự phòng và chế độ suy giảm

Phương án dự phòng cần chỉ rõ kiểm soát sẽ hoạt động như thế nào khi một phụ thuộc quan trọng không sẵn sàng.

Một phương án có thể gồm:

- Chuyển sang thành phần dự phòng đã được kiểm thử.
- Dùng nguồn dữ liệu hoặc kênh giám sát thay thế.
- Chuyển sang quy trình thủ công có giới hạn và ghi nhận.
- Tạm giảm chức năng hoặc hạn chế phạm vi truy cập.
- Kích hoạt tài khoản khẩn cấp theo cơ chế kiểm soát riêng.
- Tăng tần suất kiểm tra hoặc giám sát thủ công trong thời gian gián đoạn.
- Tạm dừng hoạt động có rủi ro cao nếu không thể duy trì mục tiêu bảo vệ.

Cần xác định điều kiện kích hoạt, người có quyền quyết định, thời gian sử dụng, bằng chứng phải lưu và cách quay lại vận hành bình thường. Phương án thủ công không được trở thành đường bỏ qua kiểm soát không giới hạn.

Nếu kiểm soát không thể tiếp tục hoạt động an toàn khi phụ thuộc lỗi, tổ chức cần xác định rõ điều kiện dừng hoạt động hoặc chấp nhận rủi ro theo thẩm quyền.

## 19. Kiểm soát phụ thuộc trong kiến trúc định danh

Dịch vụ định danh thường là phụ thuộc chung của nhiều kiểm soát: xác thực người dùng, quản lý đặc quyền, phê duyệt truy cập, giám sát phiên và thu hồi quyền.

Một sự cố định danh có thể tạo ra hai loại hậu quả:

- Mất sẵn sàng: người dùng hợp lệ không thể truy cập dịch vụ hoặc nhóm vận hành không thể thực hiện nhiệm vụ.
- Mất kiểm soát truy cập: tài khoản quản trị bị chiếm quyền hoặc chính sách xác thực bị thay đổi.

Các biện pháp cần cân nhắc:

- Tách tài khoản quản trị nền tảng định danh khỏi tài khoản sử dụng hằng ngày.
- Bảo vệ tài khoản khẩn cấp với phê duyệt, giám sát và rà soát sau sử dụng.
- Giới hạn quyền quản trị theo phạm vi và nhiệm vụ.
- Duy trì quy trình thu hồi quyền khi dịch vụ định danh chính lỗi.
- Có nguồn nhật ký hoặc cơ chế kiểm tra độc lập.
- Kiểm thử tình huống mất dịch vụ và khôi phục quyền quản trị.
- Kiểm soát thay đổi cấu hình và quan hệ tin cậy giữa các hệ thống.

Cần kiểm tra các ứng dụng có phụ thuộc vào cùng một tenant, miền, nhà cung cấp hoặc cơ chế đồng bộ danh tính không. Nhiều ứng dụng khác nhau không đồng nghĩa với nhiều miền kiểm soát độc lập.

## 20. Kiểm soát phụ thuộc trong giám sát và ứng phó

Giám sát an toàn thông tin là một chuỗi kiểm soát có nhiều phụ thuộc. Chuỗi có thể gồm nguồn sự kiện, thu thập, truyền tải, lưu trữ, phân tích, cảnh báo, người xử lý và quy trình ứng phó.

Nếu một nguồn log bị mất, công cụ SIEM vẫn có thể hiển thị trạng thái hoạt động bình thường nhưng không nhìn thấy hệ thống đó. Nếu cảnh báo được tạo nhưng không có người trực hoặc quyền hành động, khả năng phát hiện không chuyển thành khả năng ứng phó.

Cần xác định:

- Nguồn log trọng yếu và mức bao phủ.
- Cơ chế phát hiện khi nguồn log ngừng gửi.
- Đồng bộ thời gian và tính toàn vẹn log.
- Quy tắc cảnh báo và kiểm thử định kỳ.
- Lịch trực, người thay thế và thời gian phản ứng.
- Quyền cô lập, khóa tài khoản hoặc chặn kết nối.
- Kênh liên lạc thay thế khi nền tảng chính lỗi.
- Quy trình điều tra và lưu bằng chứng.

Một kiểm soát giám sát tốt cần phát hiện cả việc chính nó mất khả năng giám sát. Nếu hệ thống không thể báo rằng nguồn log đã ngừng gửi, điểm mù có thể kéo dài mà không ai nhận biết.

## 21. Kiểm soát phụ thuộc trong sao lưu và phục hồi

Sao lưu chỉ có giá trị khi dữ liệu có thể được khôi phục trong điều kiện cần thiết. Quá trình này phụ thuộc vào dữ liệu nguồn, lịch sao lưu, tài khoản, khóa mã hóa, hạ tầng lưu trữ, phần mềm phục hồi, tài liệu và nhân sự.

Các câu hỏi cần kiểm tra:

- Bản sao lưu có độc lập với môi trường sản xuất không?
- Tài khoản quản trị sao lưu có tách biệt không?
- Khóa mã hóa có thể truy cập khi hệ thống chính bị lỗi không?
- Dữ liệu và cấu hình cần để phục hồi có đầy đủ không?
- Hệ thống phục hồi có phụ thuộc cùng nhà cung cấp hoặc vùng lỗi không?
- Người vận hành có thể thực hiện khi dịch vụ định danh chính không sẵn sàng không?
- Đã kiểm thử khôi phục đầu cuối và đo RTO/RPO thực tế chưa?

Ví dụ, bản sao lưu được lưu thành công nhưng khóa giải mã chỉ nằm trong hệ thống quản lý khóa của môi trường sản xuất. Nếu môi trường đó bị xâm nhập hoặc ngừng hoạt động, tổ chức có thể không giải mã được bản sao. Phụ thuộc vào khóa và quyền truy cập phải được đưa vào bản đồ phục hồi.

## 22. Quản lý phụ thuộc trong chuỗi cung ứng kiểm soát

Một kiểm soát có thể phụ thuộc nhiều nhà cung cấp khác nhau. Ví dụ, dịch vụ giám sát thuê ngoài dùng nền tảng cloud, nhà thầu phụ lưu trữ log và một dịch vụ định danh bên ngoài. Sự cố ở bất kỳ mắt xích nào có thể làm suy giảm kết quả kiểm soát.

Tổ chức cần:

- Xác định các nhà cung cấp và chức năng họ cung cấp.
- Ghi nhận nhà thầu phụ trọng yếu khi có thể.
- Đánh giá phụ thuộc chung giữa nhiều nhà cung cấp.
- Xác định trách nhiệm và điểm bàn giao trong hợp đồng.
- Quy định thông báo sự cố và thay đổi dịch vụ.
- Yêu cầu bằng chứng vận hành và báo cáo phù hợp.
- Kiểm thử khả năng xuất dữ liệu, chuyển đổi và tiếp tục giám sát.
- Đánh giá khả năng thay thế hoặc chấm dứt dịch vụ.

Không nên chỉ đánh giá nhà cung cấp trực tiếp. Nếu nhiều nhà cung cấp cùng dựa vào một nền tảng phía sau, tổ chức vẫn có thể có điểm lỗi chung.

## 23. Định lượng và xếp hạng mức độ phụ thuộc

Tổ chức có thể dùng thang định tính hoặc bán định lượng để ưu tiên phụ thuộc. Cần tránh tạo điểm số có vẻ chính xác khi dữ liệu không đủ.

Một thang minh họa:

| Mức | Mô tả | Dấu hiệu |
|---|---|---|
| 1 – Thấp | Phụ thuộc ít quan trọng, dễ thay thế | Có phương án thay thế đã kiểm thử, ảnh hưởng hạn chế |
| 2 – Trung bình thấp | Có ảnh hưởng nhưng có thể duy trì trong thời gian ngắn | Phục hồi hoặc chuyển đổi tương đối đơn giản |
| 3 – Trung bình | Kiểm soát suy giảm đáng kể nếu phụ thuộc lỗi | Phương án thay thế có giới hạn hoặc cần điều phối |
| 4 – Cao | Nhiều kiểm soát hoặc dịch vụ trọng yếu bị ảnh hưởng | Khó thay thế, thời gian phục hồi dài |
| 5 – Nghiêm trọng | Phụ thuộc là điểm lỗi chung, thất bại có thể làm mất nhiều mục tiêu kiểm soát | Không có phương án độc lập đủ hiệu lực |

Có thể xây dựng điểm ưu tiên từ mức quan trọng, phạm vi ảnh hưởng, khả năng thay thế và thời gian phục hồi. Nếu dùng công thức, phải định nghĩa thang đo, trọng số và ngưỡng; không nên cộng điểm tùy ý.

Một phụ thuộc có thể có mức quan trọng cao dù xác suất lỗi thấp, vì hậu quả nếu thất bại rất lớn. Cần xem xét đồng thời khả năng xảy ra và tác động, cùng yêu cầu bắt buộc.

## 24. Kiểm thử khả năng chịu lỗi của kiểm soát

Kiểm thử giúp xác minh kiểm soát có tiếp tục đạt mục tiêu khi một phụ thuộc quan trọng gặp sự cố hay không. Kiểm thử phải được lập kế hoạch, phê duyệt và thực hiện trong phạm vi an toàn.

Các loại thử nghiệm:

- Tắt hoặc cô lập một nguồn log trong môi trường thử nghiệm để xác minh cảnh báo mất nguồn.
- Mô phỏng dịch vụ định danh không sẵn sàng để kiểm tra quy trình khẩn cấp.
- Kiểm tra đường truy cập dự phòng và khả năng thu hồi quyền.
- Thử khôi phục dữ liệu khi hệ thống quản trị chính không khả dụng.
- Diễn tập nhà cung cấp không phản hồi trong thời hạn SLA.
- Kiểm tra quy trình thủ công khi nền tảng ticket hoặc email không hoạt động.
- Thử nghiệm chuyển đổi sang thành phần dự phòng và quay lại.

Kết quả cần ghi mục tiêu, phạm vi, điều kiện, người thực hiện, kết quả mong đợi, kết quả thực tế, vấn đề phát hiện và hành động khắc phục. Không nên thực hiện thử nghiệm gây gián đoạn trên hệ thống sản xuất nếu chưa có phê duyệt và phương án bảo vệ phù hợp.

## 25. Quản lý thay đổi làm biến động phụ thuộc

Phụ thuộc có thể thay đổi khi tổ chức nâng cấp hệ thống, chuyển nhà cung cấp, hợp nhất nền tảng, thay đổi nhân sự hoặc điều chỉnh quy trình.

Mỗi thay đổi quan trọng cần xem xét:

- Kiểm soát nào đang dùng thành phần bị thay đổi?
- Có phụ thuộc mới được tạo ra không?
- Có phụ thuộc cũ bị loại bỏ hoặc thay thế không?
- Quyền, dữ liệu, log và quy trình có thay đổi không?
- Kiểm soát dự phòng có còn độc lập không?
- Bằng chứng và chỉ số có cần cập nhật không?
- Có cần kiểm thử lại trước khi đóng thay đổi không?

Bản đồ phụ thuộc cần được cập nhật cùng hồ sơ kiến trúc và control register. Không nên chờ đến kỳ đánh giá hằng năm nếu một thay đổi đã làm thay đổi đáng kể cách kiểm soát vận hành.

## 26. Theo dõi sức khỏe của phụ thuộc

Tổ chức nên theo dõi tình trạng các phụ thuộc trọng yếu, không chỉ theo dõi trạng thái của kiểm soát chính.

Chỉ số có thể gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Dependency availability | Tỷ lệ sẵn sàng của dịch vụ phụ thuộc |
| Data freshness | Mức cập nhật của dữ liệu đầu vào |
| Log source coverage | Tỷ lệ nguồn log gửi dữ liệu đúng yêu cầu |
| Dependency failure count | Số lần phụ thuộc thất bại hoặc suy giảm |
| Mean time to detect dependency failure | Thời gian phát hiện phụ thuộc không hoạt động |
| Fallback success rate | Tỷ lệ kích hoạt phương án thay thế thành công |
| Recovery time | Thời gian khôi phục phụ thuộc |
| Critical single points | Số điểm lỗi đơn chưa có biện pháp xử lý |
| Overdue dependency reviews | Số phụ thuộc trọng yếu chưa được rà soát đúng hạn |
| Evidence completeness | Mức đầy đủ của bằng chứng về phụ thuộc và kiểm soát |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng và hành động khi vượt ngưỡng. Tỷ lệ sẵn sàng cao không đủ để kết luận phụ thuộc an toàn nếu chưa kiểm tra khả năng dự phòng và hậu quả của sự cố hiếm nhưng nghiêm trọng.

## 27. Liên kết control dependency với risk register và control register

Phụ thuộc nên được quản lý bằng tham chiếu có cấu trúc thay vì chỉ ghi trong ghi chú tự do.

Một hồ sơ phụ thuộc có thể gồm:

~~~yaml
dependency_id: DEP-000128
control_id: CTL-000208
dependent_component_id: SVC-000014
dependency_type: identity
relationship: critical
description: Quy trình rà soát quyền cần dịch vụ định danh để xác thực người thực hiện
failure_scenario: Dịch vụ định danh không sẵn sàng khiến người rà soát không thể truy cập công cụ
impact: Quy trình rà soát và thu hồi quyền bị trì hoãn
fallback: Quy trình khẩn cấp có phê duyệt và ghi nhận độc lập
dependency_owner: identity_service_owner
control_owner: access_review_owner
review_date: 2026-12-03
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Tổ chức cần thống nhất ID, giá trị cho phép, quan hệ và quyền cập nhật.

Các liên kết hữu ích:

- Control ID ↔ Dependency ID.
- Dependency ID ↔ Service/Asset ID.
- Control ID ↔ Risk ID.
- Dependency ID ↔ Vendor ID.
- Control ID ↔ Evidence ID.
- Dependency ID ↔ Incident ID.
- Treatment action ↔ Dependency ID.

Liên kết giúp truy xuất những rủi ro nào tăng lên khi phụ thuộc thất bại và kiểm soát nào cần kiểm thử sau khi có sự cố.

## 28. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Control owner | Xác định mục tiêu, phụ thuộc và hiệu lực kiểm soát |
| Dependency owner | Quản lý dịch vụ hoặc thành phần phụ thuộc |
| Asset/System owner | Cung cấp kiến trúc, phạm vi và thông tin vận hành |
| Service owner | Theo dõi SLA, sẵn sàng và khả năng phục hồi |
| Vendor owner/procurement | Quản lý hợp đồng và phụ thuộc nhà cung cấp |
| Risk owner | Đánh giá ảnh hưởng đến rủi ro và quyết định xử lý |
| An toàn thông tin | Tư vấn kiến trúc kiểm soát, đánh giá điểm lỗi chung và giám sát |
| Business continuity/IT operations | Xây dựng phương án dự phòng, khôi phục và diễn tập |
| Risk management | Tổng hợp phụ thuộc trọng yếu, ngưỡng và báo cáo |
| Internal audit | Đánh giá độc lập chất lượng bản đồ và bằng chứng |

Một phụ thuộc có thể có chủ sở hữu dịch vụ khác với chủ sở hữu kiểm soát. Cần xác định rõ ai chịu trách nhiệm duy trì thành phần, ai đánh giá tác động và ai quyết định khi kiểm soát không thể đạt mục tiêu.

## 29. Ví dụ thực hành: Phụ thuộc của kiểm soát rà soát quyền

Một tổ chức thực hiện rà soát quyền truy cập hằng quý cho hệ thống CRM. Mục tiêu là xác nhận người dùng chỉ giữ quyền cần thiết và thu hồi quyền dư thừa.

**Kiểm soát chính:** chủ sở hữu nghiệp vụ rà soát danh sách người dùng, vai trò và quyền; người quản lý phê duyệt; IAM thực hiện thay đổi.

**Các phụ thuộc:**

- Danh sách nhân sự và trạng thái làm việc từ hệ thống HR.
- Danh mục tài khoản và quyền từ CRM/IAM.
- Dữ liệu quản lý vai trò và chủ sở hữu nghiệp vụ.
- Hệ thống workflow để gửi và ghi nhận phê duyệt.
- Dịch vụ định danh để người rà soát đăng nhập.
- Nhóm IAM để thực hiện thu hồi quyền.
- Nhật ký để chứng minh hành động đã hoàn thành.

**Kịch bản thất bại:** dữ liệu HR không cập nhật nhân viên đã nghỉ việc. Danh sách rà soát vì vậy không bao gồm tài khoản cần thu hồi. Quy trình hoàn tất đúng hạn nhưng kết quả vẫn thiếu, làm tài khoản cũ tiếp tục có quyền.

**Biện pháp xử lý:**

1. Đối chiếu dữ liệu HR với danh sách tài khoản độc lập.
2. Cảnh báo khi tài khoản không có mã nhân sự hoặc trạng thái hợp lệ.
3. Xác định người chịu trách nhiệm cập nhật dữ liệu nguồn.
4. Kiểm tra mẫu tài khoản sau mỗi kỳ rà soát.
5. Theo dõi tỷ lệ đối soát và thời gian thu hồi quyền.
6. Có quy trình khẩn cấp để khóa tài khoản khi phát hiện nhân viên nghỉ việc.

Ví dụ cho thấy kiểm soát có thể hoàn thành về mặt quy trình nhưng vẫn không hiệu quả nếu dữ liệu đầu vào không đáng tin cậy.

## 30. Ví dụ thực hành: Phụ thuộc của kiểm soát giám sát an ninh

Một SOC sử dụng SIEM để phát hiện đăng nhập bất thường và cảnh báo hành vi đáng ngờ.

**Chuỗi phụ thuộc:** nguồn log → bộ thu thập → truyền tải → lưu trữ → quy tắc phân tích → cảnh báo → nhân sự SOC → quy trình ứng phó → quyền hành động.

**Kịch bản:** log từ dịch vụ định danh ngừng gửi nhưng SIEM không phát hiện tình trạng mất nguồn. SOC vẫn nhìn thấy dashboard hoạt động, nhưng không nhận biết được sự kiện đăng nhập bất thường.

**Tác động:** điểm mù giám sát kéo dài; tài khoản bị xâm phạm có thể tiếp tục được sử dụng; thời gian phát hiện và phản ứng tăng.

**Biện pháp:**

- Thiết lập cảnh báo heartbeat cho từng nguồn log trọng yếu.
- Theo dõi độ trễ, số lượng sự kiện và tính đầy đủ.
- Có nguồn giám sát độc lập cho tình trạng pipeline.
- Diễn tập mất nguồn log và xác minh cảnh báo.
- Quy định quy trình xử lý khi nguồn log không hoạt động.
- Định kỳ kiểm tra quyền và khả năng truy cập nền tảng SIEM.

Kết quả kiểm thử cần chứng minh không chỉ SIEM có thể nhận log mà còn có thể phát hiện khi log bị mất và cảnh báo được xử lý đúng hạn.

## 31. Quy trình quản lý control dependency

Một quy trình thực hành có thể triển khai như sau:

1. Xác định kiểm soát và mục tiêu cần đạt.
2. Xác định đầu vào, đầu ra, thành phần, dữ liệu, nhân sự và dịch vụ cần thiết.
3. Phân loại phụ thuộc trực tiếp, gián tiếp, dùng chung, kế thừa, nối tiếp hoặc song song.
4. Lập bản đồ và xác định chủ sở hữu từng phụ thuộc.
5. Đánh giá mức quan trọng, khả năng thay thế và thời gian phục hồi.
6. Xây dựng kịch bản thất bại, lỗi chung và tác động dây chuyền.
7. Xác định kiểm soát dự phòng, chế độ suy giảm hoặc điều kiện dừng.
8. Kiểm thử khả năng chịu lỗi và thu thập bằng chứng.
9. Ghi nhận rủi ro còn lại, ngưỡng và hành động xử lý.
10. Theo dõi sức khỏe phụ thuộc và cập nhật khi có thay đổi.

~~~mermaid
flowchart TD
    A[Xác định kiểm soát và mục tiêu] --> B[Liệt kê thành phần phụ thuộc]
    B --> C[Phân loại và lập bản đồ]
    C --> D[Đánh giá mức quan trọng và điểm lỗi chung]
    D --> E[Xây dựng kịch bản thất bại]
    E --> F[Thiết kế dự phòng hoặc chế độ suy giảm]
    F --> G[Kiểm thử và xác minh bằng chứng]
    G --> H{Kiểm soát vẫn đạt mục tiêu?}
    H -->|Có| I[Theo dõi sức khỏe phụ thuộc]
    H -->|Không| J[Bổ sung kiểm soát hoặc thay đổi kiến trúc]
    J --> F
    I --> K[Rà soát khi có thay đổi hoặc sự cố]
    K --> B
~~~

Quy trình cần được thực hiện cùng chủ sở hữu nghiệp vụ, kiểm soát, hệ thống và nhà cung cấp. Nếu không thể duy trì mục tiêu khi phụ thuộc thất bại, cần ghi rõ mức rủi ro và trình quyết định theo thẩm quyền.

## 32. Những sai lầm thường gặp

- Chỉ liệt kê công cụ mà không xác định mục tiêu kiểm soát.
- Nhầm kiểm soát bổ trợ với phụ thuộc bắt buộc.
- Chỉ ghi phụ thuộc trực tiếp và bỏ qua dịch vụ nền tảng.
- Coi hai thành phần dự phòng là độc lập dù dùng chung nguồn lỗi.
- Không đánh giá chất lượng dữ liệu đầu vào.
- Bỏ qua phụ thuộc nhân sự, quy trình và thẩm quyền.
- Coi chứng chỉ nhà cung cấp là bằng chứng đủ cho mọi kiểm soát kế thừa.
- Không kiểm tra nguồn log có bị mất hoặc ngừng gửi.
- Không thử nghiệm phương án dự phòng khi phụ thuộc lỗi.
- Không nhận diện phụ thuộc vòng trong quy trình khẩn cấp.
- Không cập nhật bản đồ sau thay đổi kiến trúc hoặc nhà cung cấp.
- Đánh giá kiểm soát riêng lẻ mà không xem xét tác động dây chuyền.
- Không có chủ sở hữu và ngưỡng leo thang cho phụ thuộc trọng yếu.
- Coi việc thành phần đang hoạt động bình thường là bằng chứng kiểm soát chịu lỗi tốt.

## 33. Danh sách tự rà soát control dependency

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Mục tiêu và ranh giới kiểm soát đã rõ chưa? | Mô tả mục tiêu, đầu vào, đầu ra và phạm vi |
| Các phụ thuộc trực tiếp và gián tiếp đã được nhận diện chưa? | Bản đồ kiến trúc, dữ liệu, quy trình và nhà cung cấp |
| Đã phân loại quan hệ phụ thuộc chưa? | Dependency type và loại quan hệ |
| Có phụ thuộc chung hoặc điểm lỗi đơn không? | Sơ đồ quan hệ và kịch bản common-cause |
| Chất lượng dữ liệu đầu vào có được xác minh không? | Nguồn, độ đầy đủ, độ chính xác và độ mới |
| Phụ thuộc nhân sự và thẩm quyền đã rõ chưa? | Ma trận vai trò, lịch trực và người thay thế |
| Phụ thuộc nhà cung cấp có được quản lý không? | Hợp đồng, SLA, nhà thầu phụ và bằng chứng |
| Có phương án thay thế hoặc chế độ suy giảm không? | Runbook, điều kiện kích hoạt và quyền quyết định |
| Phương án dự phòng có thực sự độc lập không? | Kết quả kiểm thử và phân tích phụ thuộc chung |
| Đã thử nghiệm khi phụ thuộc thất bại chưa? | Kế hoạch, kết quả và hành động khắc phục |
| Có chỉ số theo dõi sức khỏe phụ thuộc không? | Nguồn dữ liệu, ngưỡng và cảnh báo |
| Chủ sở hữu và cơ chế leo thang đã rõ chưa? | Control owner, dependency owner và Risk owner |
| Bản đồ được cập nhật sau thay đổi chưa? | Lịch sử thay đổi, ngày xác minh và phê duyệt |
| Residual risk đã được ghi nhận chưa? | Đánh giá, quyết định và kế hoạch xử lý |

## 34. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích control dependency và phân biệt với kiểm soát bổ trợ, kế thừa, bù đắp và tương quan.
2. Nhận diện phụ thuộc về công nghệ, danh tính, dữ liệu, quy trình, nhân sự, nhà cung cấp và môi trường.
3. Phân biệt phụ thuộc trực tiếp, gián tiếp, nối tiếp, song song và dùng chung.
4. Lập bản đồ phụ thuộc giữa kiểm soát, dịch vụ và thành phần hỗ trợ.
5. Nhận diện điểm lỗi đơn, nguyên nhân chung, phụ thuộc vòng và tác động dây chuyền.
6. Đánh giá chất lượng dữ liệu và hiệu lực của các thành phần phụ thuộc.
7. Thiết kế phương án dự phòng, chế độ suy giảm và điều kiện dừng.
8. Xác minh hiệu lực bằng kiểm thử, log và bằng chứng vận hành.
9. Gắn phụ thuộc với risk register, control register và chủ sở hữu.
10. Theo dõi chỉ số và cập nhật bản đồ khi có thay đổi.

Control dependency cho thấy hiệu lực của một kiểm soát phụ thuộc vào cả mạng lưới thành phần hỗ trợ phía sau. Khi tổ chức nhận diện được quan hệ trực tiếp và gián tiếp, kiểm tra điểm lỗi chung, thử nghiệm phương án thay thế và phân công chủ sở hữu rõ ràng, tổ chức có thể đánh giá hiệu lực kiểm soát thực tế và giảm nguy cơ nhiều lớp bảo vệ cùng thất bại vì một nguyên nhân duy nhất.
