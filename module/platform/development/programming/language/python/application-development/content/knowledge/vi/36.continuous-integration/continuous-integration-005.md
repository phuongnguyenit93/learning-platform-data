# Quản lý secret và phân quyền tối thiểu cho workflow

> **Trọng tâm bài học:** Thiết kế quyền tối thiểu cho từng công đoạn CI của ứng dụng Python bằng mục đích, phạm vi và bằng chứng cụ thể. **Nguyên tắc cốt lõi:** Giảm nhu cầu secret ngay từ thiết kế, giữ kiểm tra chất lượng chỉ đọc trong phạm vi đã duyệt và không coi kết quả chất lượng đạt là quyền phát hành.

## Mục tiêu học tập

- Phân biệt secret, credential, cấu hình không bí mật và quyền truy cập qua hồ sơ metadata tổng hợp.
- Lập bảng quyền tối thiểu theo mục đích, hành động, tài nguyên và khoảng hiệu lực của từng công đoạn.
- Đối chiếu cờ hiện diện credential ứng dụng mà không đọc, lưu hoặc yêu cầu giá trị bí mật.
- Kiểm chứng mối liên hệ giữa bằng chứng chất lượng, ứng viên và điều kiện duyệt tại ranh giới phát hành.
- Viết kết luận đạt, không đạt hoặc chờ xác minh có lý do, giữ nguyên giới hạn không thực thi của bài.

Trong phát triển ứng dụng Python, một quy trình tích hợp liên tục có thể kiểm tra mã nguồn, môi trường phụ thuộc, giao diện dòng lệnh, API, lớp truy cập dữ liệu và cấu hình máy chủ WSGI hoặc ASGI. Những nhu cầu đó không đồng nghĩa với việc mọi công đoạn phải có thông tin đăng nhập của hệ thống đang phục vụ người dùng.

Bài học thuộc chương **Tích hợp liên tục** của học phần **PYTHON_APPLICATION_DEVELOPMENT**. Trọng tâm là thiết kế quyền và giảm sự hiện diện của dữ liệu bí mật trong chuỗi xây dựng, kiểm thử, đóng gói và chuẩn bị phát hành ứng dụng Python. Kết quả cần đạt là giải thích được mỗi quyền phục vụ việc gì, ai chịu trách nhiệm và điều kiện nào buộc quy trình dừng để chờ duyệt.

> **Giới hạn thực hành:** Tất cả bảng và khối YAML dưới đây là dữ liệu giả lập ngoại tuyến để con người đọc, không phải cấu hình workflow có thể chạy. Không sử dụng tài khoản, giá trị secret, địa chỉ dịch vụ hay kho mã thật. Không thực thi CI, gọi API, lấy token, tải phụ thuộc hoặc phát hành sản phẩm. Các cờ hiện diện chỉ là dữ kiện của bài tập, không được tạo bằng cách đọc bí mật thật.

## 1. Phân biệt secret, cấu hình và quyền

**Secret** là thông tin cần được giữ kín vì việc nắm giữ nó có thể cho phép xác thực hoặc thực hiện một hành động nhạy cảm. **Credential** là bằng chứng dùng để xác thực, chẳng hạn một thông tin đăng nhập. Hai khái niệm thường giao nhau nhưng không hoàn toàn giống nhau: dữ liệu cá nhân có thể nhạy cảm dù không phải credential.

**Cấu hình không bí mật** mô tả cách ứng dụng hoạt động mà không tự cấp quyền truy cập. **Quyền** mô tả chủ thể được làm gì với tài nguyên nào. Đưa một dữ liệu vào biến môi trường không tự làm dữ liệu đó trở thành bí mật hoặc thay đổi quyền của nó.

| Thành phần | Câu hỏi cần trả lời | Cách biểu diễn trong bài này |
| --- | --- | --- |
| Danh tính | Công đoạn nào đang được xét? | Bí danh tổng hợp như `quality-alpha` |
| Credential | Công đoạn có cần xác thực không? | Cờ có/không/không rõ, không có giá trị |
| Quyền | Được đọc, sửa hay không được truy cập? | Bảng quyền mong muốn |
| Tài nguyên | Quyền áp dụng cho phạm vi nào? | Nhãn giả lập như `source-snapshot-A` |
| Phê duyệt | Ai chấp nhận hành động nhạy cảm? | Vai trò giả lập và trạng thái xét duyệt |
| Bằng chứng | Vì sao kết luận đáp ứng chính sách? | Kết quả đối chiếu metadata đã được phép đọc |

Một số nhầm lẫn cần loại bỏ:

- Không ghi secret trực tiếp trong mã nguồn mới giải quyết một phần vấn đề. Secret vẫn cần có mục đích, chủ sở hữu, phạm vi và thời hạn thích hợp.
- Không có secret do nhóm tự lưu không có nghĩa công đoạn hoàn toàn không có credential. Nền tảng có thể cấp danh tính tự động.
- Quyền chỉ đọc vẫn là quyền truy cập dữ liệu. Cần giới hạn tập dữ liệu được đọc, không chỉ loại bỏ quyền sửa.
- Người có thể sửa logic workflow có ảnh hưởng đến cách workflow sử dụng quyền. Việc duyệt thay đổi logic là một phần của quản trị quyền.
- Một cờ `true` trong hồ sơ kiểm tra chỉ ghi một khẳng định. Nó không tạo cơ chế cưỡng chế trên nền tảng.

## 2. Suy ra quyền từ nhiệm vụ, không từ công cụ

Phân quyền tối thiểu bắt đầu từ một danh sách công việc cụ thể. Câu “công cụ này thường cần quyền rộng” không đủ để chấp thuận quyền cho công đoạn hiện tại.

Với mỗi công đoạn, lập một dòng gồm:

1. **Mục đích:** kết quả cần tạo ra là gì?
2. **Đầu vào:** dữ liệu nào thực sự cần thiết?
3. **Hành động:** chỉ đọc hay làm thay đổi tài nguyên?
4. **Phạm vi:** bản chụp mã nguồn, kho mã, gói ứng dụng hay môi trường nào?
5. **Khoảng hiệu lực:** quyền cần trong công đoạn nào và kết thúc khi nào?
6. **Người chịu trách nhiệm:** ai duyệt và ai xử lý khi quyền không còn cần thiết?

Có thể dùng quy tắc thiết kế sau để thảo luận, không phải công thức tính quyền của một nhà cung cấp:

> Chỉ chấp thuận hành động khi **mục đích phù hợp**, **đầu vào phù hợp**, **quyền đủ hẹp**, **phạm vi xác định** và **điều kiện duyệt đầy đủ** cùng được đáp ứng. Thiếu một điều kiện thì giữ lại để rà soát.

### Ba chiều của quyền tối thiểu

| Chiều | Câu hỏi tốt | Ví dụ quyết định trong hồ sơ giả lập |
| --- | --- | --- |
| Hành động | Có cần làm thay đổi gì không? | Kiểm tra chất lượng không sửa kho mã |
| Phạm vi | Có cần đọc toàn bộ hệ thống không? | Chỉ đọc bản chụp nguồn được giao |
| Thời gian | Quyền có cần tồn tại sau công đoạn không? | Không có quyền phát hành thường trực trong khâu kiểm tra |

Không nên “thử cấp quyền rộng rồi thu hẹp sau”. Cách thiết kế dễ kiểm toán hơn là bắt đầu từ không có quyền không cần thiết, ghi rõ nhu cầu, rồi để người có thẩm quyền xem xét từng ngoại lệ. Nếu chưa xác định được nhu cầu thì trạng thái là **chờ xác minh**, không phải tự chấp thuận.

## 3. Tách kiểm tra chất lượng khỏi ranh giới phát hành

Đối với ứng dụng Python, nhiều kiểm tra có thể được thiết kế quanh dữ liệu tổng hợp: hợp đồng đầu vào/đầu ra của CLI, định dạng phản hồi API giả, quy tắc nghiệp vụ thuần, cấu trúc gói và tính nhất quán của metadata phụ thuộc. Chúng không cần thông tin truy cập cơ sở dữ liệu đang hoạt động hay máy chủ triển khai.

Bảng sau là **chính sách mong muốn của ví dụ**, không khẳng định mọi công cụ đều tự đáp ứng được thiết kế này:

| Công đoạn | Đầu vào được chấp nhận | Quyền đối với hệ thống bên ngoài | Secret ứng dụng | Kết quả |
| --- | --- | --- | --- | --- |
| Đọc hồ sơ chất lượng | Bản chụp nguồn và metadata tổng hợp đã duyệt | Không sửa, không phát hành | Không | Danh sách nhận xét |
| Đối chiếu kiểm thử | Báo cáo mẫu và fixture tổng hợp có sẵn | Không truy cập dịch vụ | Không | Kết luận theo tiêu chí |
| Xem hồ sơ gói | Danh mục tệp, nhãn ứng viên giả lập | Không ghi kho gói | Không | Chấp nhận hoặc yêu cầu sửa hồ sơ |
| Xem xét ranh giới phát hành | Bằng chứng chất lượng và chính sách đã duyệt | Không thực hiện phát hành trong bài | Không | Sẵn sàng để người duyệt quyết định hoặc tiếp tục giữ |

**Chỉ đọc** ở đây nói về tài nguyên nguồn và hệ thống bên ngoài. Trong một hệ thống CI thực tế, kiểm thử có thể cần thư mục tạm để ghi kết quả; quyền ghi cục bộ có kiểm soát ấy khác với quyền sửa kho mã, kho gói hoặc cơ sở dữ liệu. Trong bài thực hành này, ngay cả kiểm thử cũng chỉ được biểu diễn bằng metadata, không chạy chương trình.

Luồng quyết định ở mức hồ sơ:

```mermaid
flowchart TD
    A["Bản chụp tổng hợp được phép đọc"] --> B["Đối chiếu chính sách chất lượng chỉ đọc"]
    B --> C{"Cờ hiện diện và phạm vi phù hợp?"}
    C -->|"Không hoặc chưa rõ"| H["Giữ hồ sơ và ghi lý do"]
    C -->|"Có"| D["Ghi nhận bằng chứng không chứa bí mật"]
    D --> E{"Bằng chứng khớp ứng viên?"}
    E -->|"Không hoặc chưa rõ"| H
    E -->|"Có"| F["Người duyệt độc lập xem ranh giới phát hành"]
    F --> G{"Duyệt và kiểm soát được xác minh?"}
    G -->|"Không hoặc chưa rõ"| H
    G -->|"Có"| I["Đủ hồ sơ để người duyệt xem xét"]
    H --> J["Dừng: không thực hiện phát hành"]
    I --> J
```

Kết quả kiểm tra đạt không tự cấp quyền phát hành. Nếu ứng viên thay đổi, bằng chứng của ứng viên cũ không đủ cho ứng viên mới. Nếu người duyệt chưa xác nhận, trạng thái tiếp tục là chờ duyệt dù mọi tiêu chí chất lượng đã đạt.

## 4. Đối chiếu với mô hình GitHub Actions

Phần này dùng GitHub Actions trên **GitHub.com** làm ví dụ thuật ngữ. Đây không phải hướng dẫn cấu hình chạy. Không giả định tính năng của GitHub.com giống mọi phiên bản GitHub Enterprise Server, mọi gói dịch vụ hoặc mọi thiết lập tổ chức.

### 4.1. Credential tự động và quyền của từng job

GitHub tạo `GITHUB_TOKEN` riêng cho mỗi job; quyền token giới hạn trong kho chứa workflow và token hết hiệu lực khi job kết thúc hoặc đạt giới hạn hiệu lực tương ứng. Vì vậy cần xét credential tự động ngay cả khi nhóm không tự lưu secret. [GitHub Docs: GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token).

Theo tài liệu cú pháp, `permissions` có thể đặt ở cấp workflow hoặc job. Khi khai báo một số quyền trong bản đồ này, những quyền không khai báo được đặt thành `none`. Quyền còn chịu ảnh hưởng của thiết lập nền tảng và ngữ cảnh thực thi; không suy quyền hiệu lực chỉ từ một đoạn YAML rời. [GitHub Docs: Workflow syntax, permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions).

Bảng dưới là hồ sơ mong muốn để người duyệt đối chiếu, **không phải cú pháp workflow**:

| Hạng mục đối chiếu | Mong muốn cho khâu chất lượng giả lập | Lý do trong tình huống này |
| --- | --- | --- |
| Đọc nội dung nguồn | Chỉ đọc đúng phạm vi đã duyệt nếu cần | Xem mã và cấu trúc gói |
| Sửa nội dung nguồn | Không | Báo cáo không cần sửa nguồn |
| Sửa issue hoặc pull request | Không | Nhận xét được lưu trong hồ sơ ngoại tuyến |
| Ghi kho gói, triển khai | Không | Chưa đi qua quyết định phát hành |
| Yêu cầu danh tính liên kết với dịch vụ ngoài | Không | Khâu chất lượng không dùng dịch vụ ngoài |
| Credential ứng dụng do nhóm lưu | Không hiện diện | Fixture tổng hợp đáp ứng đầu vào |

Không nên coi một mức mặc định “chỉ đọc mọi thứ” là tự động tối thiểu. Trong chính sách của bài, không đọc tài nguyên không liên quan. Cũng không lấy việc bỏ trống khai báo làm bằng chứng rằng không có quyền.

### 4.2. Phạm vi lưu secret và phạm vi sử dụng

GitHub hỗ trợ secret ở cấp repository, environment và organization; cấp organization có chính sách chọn kho mã được phép truy cập. Chọn nơi lưu là một quyết định về phạm vi chia sẻ, không thay thế việc xác định công đoạn nào thực sự cần dùng. [GitHub Docs: Understanding GitHub secret types](https://docs.github.com/en/code-security/reference/secret-security/secret-types).

Trong thiết kế của bài:

- Khâu chất lượng không có nhu cầu dùng secret ứng dụng, nên không xin quyền truy cập secret ở bất kỳ cấp nào.
- Hồ sơ phát hành chỉ tham chiếu nhãn chính sách, người phụ trách và trạng thái duyệt; không sao chép nội dung secret vào hồ sơ.
- Không gom mọi thông tin xác thực vào một đối tượng dùng chung cho nhiều môi trường.
- Không mặc định rằng một công đoạn cần một mục là có thể nhận toàn bộ tập bí mật của dự án.

GitHub không tự động chuyển secret sang reusable workflow. Thiếu secret có thể khiến biểu thức tham chiếu trả về chuỗi rỗng. Vì vậy lỗi thiếu đầu vào cần được phân loại, không được xử lý bằng cách mở rộng quyền hàng loạt. Bài chỉ dùng cờ trạng thái giả lập để học cách phân loại. [GitHub Docs: Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).

### 4.3. Environment và phê duyệt không phải tên gọi trang trí

Environment có thể có các điều kiện bảo vệ. Job tham chiếu environment chỉ được truy cập secret của environment sau khi các điều kiện đã cấu hình được đáp ứng. Khả năng sử dụng environment và quy tắc bảo vệ phụ thuộc gói dịch vụ và loại kho mã; cần kiểm tra đúng bối cảnh trước khi xem đó là một kiểm soát đã có hiệu lực. [GitHub Docs: Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

Với required reviewers, tài liệu hiện hành nêu rằng chỉ cần một người trong danh sách duyệt để job có thể tiếp tục; có tùy chọn ngăn người khởi tạo tự duyệt. Với GitHub Free, Pro và Team, required reviewers chỉ có cho kho công khai. Danh sách nhiều reviewer không tự đồng nghĩa cần tất cả cùng chấp thuận. [GitHub Docs: Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments#required-reviewers).

Nếu tổ chức đặt yêu cầu kiểm soát cao hơn khả năng hiện có, kết luận phải là **chưa đủ điều kiện**, chờ một cơ chế được phê duyệt và xác minh. Một nhãn `approved` tự viết trong hồ sơ không thay thế được cổng duyệt thực sự.

### 4.4. Giảm secret dài hạn bằng danh tính ngắn hạn

OIDC cho phép thiết lập quan hệ tin cậy với nhà cung cấp hỗ trợ để workflow nhận thông tin truy cập ngắn hạn, giảm nhu cầu sao chép credential đám mây dài hạn vào GitHub. Tuy nhiên, quan hệ tin cậy và quyền phía dịch vụ vẫn phải được giới hạn đúng. [GitHub Docs: OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect).

Đó là định hướng kiến trúc cần được người phụ trách đánh giá riêng, không phải lý do để khâu kiểm tra chất lượng xin thêm danh tính. Trong bài này, trạng thái liên kết danh tính của khâu chất lượng luôn là không yêu cầu; không có mẫu lấy token hay cấu hình dịch vụ.

## 5. Tối thiểu hóa secret trong ứng dụng Python

Một ứng dụng có thể có CLI quản trị, API web, tác vụ nền và lớp truy cập cơ sở dữ liệu trong cùng kho mã. Nếu toàn bộ thành phần dùng chung một cấu hình phục vụ thật, bài kiểm tra đơn giản cũng dễ bị phụ thuộc vào tài nguyên không cần thiết. Cách tách thiết kế nên được thể hiện ngay trong hồ sơ kiểm tra.

| Khu vực Python | Dữ liệu tổng hợp đủ dùng cho phần kiểm tra được giao | Ranh giới cần giữ |
| --- | --- | --- |
| CLI | Đầu vào mẫu, mã kết quả và thông báo kỳ vọng | Không dùng tài khoản vận hành |
| API | Yêu cầu và phản hồi giả, lược đồ dữ liệu | Không gọi địa chỉ dịch vụ thật |
| Lớp nghiệp vụ | Đối tượng dữ liệu tự tạo | Không sao chép dữ liệu khách hàng |
| Lớp cơ sở dữ liệu | Hợp đồng truy vấn hoặc fixture giả đã duyệt | Không dùng bản sao dữ liệu đang phục vụ |
| Tác vụ nền | Danh sách công việc tổng hợp và trạng thái mẫu | Không truy cập hàng đợi thật |
| WSGI hoặc ASGI | Hồ sơ cấu hình không bí mật và kỳ vọng giao diện | Không kết nối máy chủ triển khai |
| Phụ thuộc | Metadata và danh sách đã được cung cấp để đọc | Không thêm thông tin truy cập kho riêng vào báo cáo |
| Đóng gói | Danh mục tệp dự kiến trong gói | Không đưa tệp cấu hình nhạy cảm vào gói |

Những dữ liệu trên không thay thế toàn bộ kiểm thử tích hợp của một sản phẩm. Nếu có nhu cầu kiểm thử tích hợp riêng, nhu cầu ấy cần môi trường biệt lập, dữ liệu tổng hợp và phê duyệt riêng theo chính sách tổ chức. Không lấy hạn chế của một bài kiểm tra ngoại tuyến làm lý do sử dụng dữ liệu thật.

### Rà soát bề mặt dữ liệu trước khi nhận xét đạt

Trong phạm vi được phép đọc, người duyệt kiểm tra **danh mục và quy tắc thu thập**, không mở tệp bí mật để tìm bằng chứng:

- Báo cáo kiểm thử chỉ chứa kết quả và thông tin lỗi cần thiết; không yêu cầu bản chụp toàn bộ cấu hình.
- Danh mục gói không bao gồm tệp chứa credential, bản sao lưu dữ liệu hoặc cấu hình riêng của máy phát triển.
- Metadata bộ nhớ đệm chỉ mô tả dữ liệu có thể tái tạo và không nhạy cảm; bộ nhớ đệm không được dùng làm kho secret.
- Hồ sơ phụ thuộc không mang thông tin xác thực. Phân biệt định danh gói không bí mật với dữ liệu đăng nhập kho gói.
- Bằng chứng phê duyệt chỉ dùng bí danh cần thiết và mã hồ sơ; không kèm nội dung nhạy cảm của người dùng.

Các đề xuất này là tiêu chí thiết kế cho tình huống học tập. Một tên tệp trông bình thường không chứng minh nội dung của nó an toàn. Khi danh mục chưa đủ thông tin để xác định, ghi **chờ xác minh** thay vì tự mở rộng phạm vi đọc.

## 6. Kiểm kê bằng metadata, không kiểm kê bằng giá trị

Một bảng kiểm kê hữu ích không cần giữ bản sao secret. Nó cần thể hiện lý do tồn tại và trách nhiệm quản lý.

| Trường hồ sơ | Mục đích | Ví dụ tổng hợp |
| --- | --- | --- |
| Bí danh | Liên hệ các nhận xét trong bài | `credential-record-A` |
| Mục đích khai báo | Vì sao từng được đề xuất? | Chuẩn bị ranh giới phát hành |
| Chủ sở hữu | Ai giải trình nhu cầu? | `release-owner-A` |
| Phạm vi chính sách | Được xem xét cho khu vực nào? | `release-boundary-A` |
| Hiện diện được khai báo | Có được nêu trong dữ kiện không? | Không rõ |
| Hạn rà soát | Khi nào xem lại nhu cầu? | Trước lần duyệt ứng viên tiếp theo |
| Kết luận | Giữ, bỏ khỏi thiết kế hay chờ xác minh? | Chờ xác minh |

Trong bảng này, bí danh không phải tên secret trên nền tảng; nhãn phạm vi không phải tài nguyên thật. Trạng thái “có” chỉ nói rằng dữ kiện mẫu khai báo hiện diện, không chứng minh credential còn hợp lệ hoặc đã được phép dùng. Trạng thái “không rõ” cũng không được tự chuyển thành “không”.

Vòng đời quản trị nên có các mốc: đề xuất nhu cầu, duyệt phạm vi, xác nhận người chịu trách nhiệm, rà soát định kỳ và ngừng sử dụng khi không còn cần. Nếu phát hiện nghi vấn lộ bí mật, hồ sơ chất lượng phải dừng ở trạng thái cần xử lý bởi người có thẩm quyền; không chép giá trị nghi vấn vào báo cáo để minh họa.

GitHub lưu ý rằng che dữ liệu tự động trong log không được bảo đảm trong mọi tình huống và khuyến nghị thu hồi/thay mới secret đã bị lộ. Vì vậy một báo cáo đã che bớt nội dung không phải bằng chứng rằng việc đưa secret vào báo cáo là chấp nhận được. [GitHub Docs: Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).

Trong bài ngoại tuyến, chỉ ghi nhãn như `sensitive-content-review-required`. Việc xử lý dữ liệu thật, thay đổi credential và hạn chế quyền xem bản ghi thật thuộc quy trình riêng đã được phê duyệt, không được thực hiện trong bài này.

## 7. Sản phẩm mẫu: hồ sơ chính sách giả lập hoàn chỉnh

**Bối cảnh và đầu vào:** Nhóm giả lập rà soát ứng viên `candidate-A` của ứng dụng Python gồm CLI và API, gắn với `source-snapshot-A`. Hồ sơ cho phép đọc metadata tổng hợp, không khai báo credential ứng dụng trong khâu chất lượng, có bằng chứng khớp ứng viên nhưng chưa hoàn tất duyệt độc lập và chưa xác minh kiểm soát môi trường. Đầu ra cần nộp là hồ sơ chính sách cùng bản nhận xét có quyết định cuối, không phải mã chạy hoặc cấu hình CI.

Khối dưới đây là YAML **trơ**. Nó không có bộ thực thi, không khai báo tác vụ CI và không cấp bất kỳ quyền nào. Không đặt nó vào thư mục workflow. Mọi trường đều do tình huống giả lập cung cấp.

```yaml
offline_policy_record:
  record_kind: synthetic_read_only_review
  executable: false
  platform_changes_allowed: false
  external_access_allowed: false
  candidate_alias: candidate-A
  source_snapshot_alias: source-snapshot-A
  quality_boundary:
    purpose: inspect_approved_quality_metadata
    approval_to_read_metadata: true
    source_access_expectation: approved_snapshot_read_only
    repository_mutation_allowed: false
    package_publication_allowed: false
    deployment_allowed: false
    application_credential_declared_present: false
    external_identity_requested: false
    evidence_kind: synthetic_metadata_only
  release_boundary:
    purpose: review_release_readiness_only
    actual_publication_allowed_in_exercise: false
    independent_review_required: true
    independent_review_complete: false
    quality_evidence_matches_candidate: true
    environment_control_verified: false
    decision: hold
  evidence_policy:
    secret_values_allowed: false
    credential_material_allowed: false
    approved_content_only: true
    unresolved_facts_require_review: true
```

### Cách diễn giải đúng

- `approval_to_read_metadata: true` là một dữ kiện tổng hợp rằng việc đọc hồ sơ mẫu đã được cho phép. Nó không cho phép đọc tài khoản hoặc kho mã khác.
- `application_credential_declared_present: false` nói rằng bài mẫu không khai báo credential ứng dụng trong khâu chất lượng. Không dùng cờ này để khẳng định về token tự động của nền tảng thật.
- `external_identity_requested: false` nhất quán với việc không truy cập dịch vụ ngoài.
- `quality_evidence_matches_candidate: true` chỉ giải quyết quan hệ giữa bằng chứng và ứng viên; nó không chứng minh các điều kiện còn lại.
- `independent_review_complete: false` và `environment_control_verified: false` buộc quyết định tiếp tục là `hold`.
- `actual_publication_allowed_in_exercise: false` không thay đổi ngay cả khi mọi điều kiện xem xét đều đạt. Sản phẩm của bài là nhận xét, không phải một lần phát hành.

Một hồ sơ thiếu trường quan trọng cần được trả lại để làm rõ. Không đoán rằng trường bị bỏ trống có ý nghĩa cho phép, và không tự thêm bằng chứng chưa có.

### Bản nhận xét đầu-cuối cho sản phẩm mẫu

Người học đọc đúng hồ sơ trên, đối chiếu từng ranh giới và hoàn tất bản nhận xét sau. Các kết luận chỉ mô tả tính nhất quán của dữ kiện tổng hợp, không xác nhận một hệ thống thật.

| Hạng mục đầu ra | Kết luận hoàn chỉnh |
| --- | --- |
| Phạm vi đã xem | Hồ sơ `candidate-A`, nhãn `source-snapshot-A` và các cờ đã cho; không mở thêm nguồn |
| Chất lượng chỉ đọc | Phạm vi đọc được khai báo đã duyệt; sửa kho mã, ghi kho gói, triển khai và truy cập ngoài đều không được phép |
| Credential ứng dụng | Cờ khai báo hiện diện là `false`, phù hợp chính sách không dùng credential ứng dụng ở khâu chất lượng; chưa kết luận về danh tính nền tảng thật |
| Bằng chứng ứng viên | Cờ khớp ứng viên là `true`; riêng cờ này không chứng minh mọi kiểm thử đã đạt |
| Ranh giới được duyệt | Duyệt độc lập chưa hoàn tất và kiểm soát môi trường chưa được xác minh, nên chưa đủ tiền đề xem xét tiếp |
| Quyết định cuối | `hold`; cần kết quả duyệt độc lập đúng ứng viên và metadata xác nhận kiểm soát từ người có thẩm quyền, không cần giá trị secret |
| Giới hạn hành động | Không thực thi CI, không sửa nền tảng và không phát hành, kể cả khi hồ sơ được bổ sung đủ điều kiện |

**Ba lựa chọn thiết kế và lý do:**

1. Dùng cờ hiện diện thay giá trị credential để đủ phân loại theo chính sách mà không tạo thêm bản sao dữ liệu bí mật.
2. Gắn nhận xét với cả ứng viên và nhãn bản chụp để không dùng bằng chứng của một đầu vào cho đầu vào khác.
3. Tách chất lượng chỉ đọc khỏi ranh giới phát hành được duyệt độc lập để kết quả kiểm tra không tự trở thành sự cho phép hành động.

**Nhánh ngoại lệ:** Nếu cờ hiện diện credential bị thiếu hoặc là `unknown`, không đổi thành `false`; ghi chờ xác minh và giữ hồ sơ. Nếu cờ là `true`, ghi không đạt chính sách khâu chất lượng và yêu cầu sửa thiết kế. Cả hai nhánh đều không cho phép xin xem giá trị bí mật hay tự mở ranh giới phát hành.

## 8. Quy trình đối chiếu chỉ đọc đã được phê duyệt

Quy trình sau dành cho người học xem các bảng trong bài. Không có lệnh, chương trình hay workflow được thực thi.

### Bước 1: Xác định phạm vi cho phép

Xác nhận tài liệu đang xem là hồ sơ giả lập đã được giao. Chỉ dùng dữ kiện trong hồ sơ. Nếu yêu cầu mới đòi đọc nguồn khác hoặc xác minh credential thật, dừng phần đó và chuyển về người có thẩm quyền.

### Bước 2: Kiểm tra mục đích và quyền

Với từng dòng quyền mong muốn, tìm một công việc cụ thể giải thích nhu cầu. Công việc kiểm tra chất lượng trong tình huống này không có hành động sửa tài nguyên ngoài, nên mọi đề xuất quyền như vậy bị đánh dấu không phù hợp. Chưa đủ dữ kiện để xác định phạm vi đọc thì chưa thể kết luận đạt.

### Bước 3: Kiểm tra sự hiện diện của dữ liệu nhạy cảm

Chỉ đọc cờ tổng hợp và quy tắc thu thập. Không yêu cầu “xem thử” một phần secret. Nếu hồ sơ khai báo credential ứng dụng hiện diện trong khâu chất lượng, kết luận không đạt chính sách của bài và đề nghị loại bỏ sự phụ thuộc đó khỏi thiết kế để xét lại.

### Bước 4: Kiểm tra tính nhất quán của bằng chứng

Ứng viên, bản chụp nguồn và kết quả chất lượng phải cùng bộ dữ kiện. Một báo cáo đạt của `candidate-A` không đủ để kết luận cho `candidate-B`. Một nhãn phê duyệt không có phạm vi ứng viên cũng chưa đủ để mở ranh giới xem xét phát hành.

### Bước 5: Kiểm tra điều kiện duyệt

Đọc trạng thái người duyệt độc lập và bằng chứng cơ chế bảo vệ đã được xác minh. Điều kiện chưa rõ dẫn đến giữ lại. Không thay kiểm soát còn thiếu bằng sự tự xác nhận của người lập hồ sơ.

### Bước 6: Ghi kết luận có giới hạn

| Trạng thái | Ý nghĩa | Hành động trong phạm vi bài |
| --- | --- | --- |
| Đạt tiêu chí chất lượng | Mọi tiêu chí được giao đều có bằng chứng phù hợp | Ghi nhận, không cấp quyền phát hành |
| Không đạt | Có dữ kiện mâu thuẫn với chính sách | Nêu mã nhận xét và yêu cầu sửa thiết kế |
| Chờ xác minh | Thiếu dữ kiện hoặc chưa xác định được hiệu lực kiểm soát | Giữ lại, nêu đúng thông tin cần người phụ trách xác nhận |
| Đủ hồ sơ để người duyệt xem xét | Các điều kiện tiền đề có bằng chứng | Chuyển kết luận hồ sơ, vẫn không thực thi phát hành |

Nên ghi rõ **đã đọc gì**, **tiêu chí nào được xét** và **điều gì chưa được xác minh**. Tránh kết luận bao trùm “workflow an toàn” khi mới đối chiếu một bảng quyền.

## 9. Tình huống xuyên suốt: ứng viên Python có ba hồ sơ

Một nhóm giả lập chuẩn bị ứng viên của ứng dụng gồm CLI và API. Nhóm cung cấp sẵn ba hồ sơ dưới đây. Mọi báo cáo, bí danh và cờ đều tổng hợp. Người học được phép đọc các bảng, không được mở thêm nguồn hay thực hiện tác vụ ngoài.

Chính sách của tình huống:

- Khâu chất lượng chỉ đọc bản chụp nguồn đã duyệt, không dùng credential ứng dụng và không có quyền thay đổi tài nguyên ngoài.
- Chuyển sang bước người duyệt xem xét hồ sơ phát hành cần bằng chứng khớp ứng viên, rà soát độc lập hoàn tất và kiểm soát môi trường được xác minh.
- Dù hồ sơ đầy đủ, bài học không cho phép phát hành thực tế.

| Dữ kiện | Hồ sơ A | Hồ sơ B | Hồ sơ C |
| --- | --- | --- | --- |
| Bí danh ứng viên | `candidate-A` | `candidate-B` | `candidate-C` |
| Đọc bản chụp nguồn đã duyệt | Có | Có | Có |
| Credential ứng dụng khai báo trong khâu chất lượng | Không | Có | Không |
| Đề xuất sửa tài nguyên ngoài ở khâu chất lượng | Không | Không | Không |
| Bằng chứng chất lượng đạt và khớp ứng viên | Có | Có | Có |
| Duyệt độc lập hoàn tất | Không | Có | Có |
| Kiểm soát môi trường được xác minh | Có | Có | Không rõ |

### Tự giải trước khi đối chiếu

1. Khâu chất lượng của hồ sơ nào không đáp ứng chính sách giảm secret?
2. Hồ sơ nào có thể được đánh dấu đã hoàn tất rà soát độc lập?
3. Có hồ sơ nào được phép phát hành thực tế trong bài không?
4. Cần bổ sung thông tin nào cho A và C mà không đọc secret?

<details>
<summary>Đối chiếu bốn câu hỏi của tình huống ba hồ sơ</summary>

### Kết quả đối chiếu

**Hồ sơ A:** Có bằng chứng chất lượng đạt, không có credential ứng dụng khai báo trong khâu chất lượng và không đề xuất sửa tài nguyên ngoài. Tuy nhiên, duyệt độc lập chưa hoàn tất. Kết luận là giữ tại ranh giới phát hành; thông tin cần bổ sung là kết quả duyệt đúng ứng viên, không phải một credential.

**Hồ sơ B:** Cờ hiện diện credential ứng dụng là có, mâu thuẫn với chính sách của khâu chất lượng. Các cờ duyệt khác không xóa được vi phạm này. Cần sửa thiết kế giảm phụ thuộc bí mật và xét lại bằng chứng liên quan, không xin xem giá trị credential.

**Hồ sơ C:** Chưa xác định hiệu lực kiểm soát môi trường. Không được suy từ việc duyệt độc lập đã hoàn tất rằng cổng kỹ thuật hoặc quản trị đã có hiệu lực. Cần người có thẩm quyền xác nhận metadata kiểm soát thích hợp; tiếp tục giữ đến lúc có bằng chứng.

**Không hồ sơ nào được phát hành thực tế.** Đó là giới hạn cố định của bài. Ngay cả một hồ sơ giả lập có đủ mọi cờ cũng chỉ đạt mức đủ thông tin để người duyệt xem xét, không trở thành lệnh hành động.

Đối với câu hỏi 2, hồ sơ B và C đều khai báo duyệt độc lập hoàn tất. Đây chỉ là một điều kiện riêng: B vẫn vi phạm chính sách credential ứng dụng, còn C vẫn thiếu xác minh kiểm soát môi trường.

</details>

## Bài thực hành

### Bài 1: Loại bỏ quyền không gắn mục đích

Một hồ sơ tổng hợp đề xuất bốn khả năng cho công đoạn đọc danh mục gói Python: đọc bản chụp nguồn được giao, sửa nguồn, ghi kho gói và truy cập môi trường triển khai. Công đoạn chỉ cần nhận xét danh mục tệp.

Hãy lập bảng giữ/bỏ cho bốn khả năng, nêu một lý do cho mỗi quyết định. Không viết cấu hình workflow.

### Bài 2: Đừng hợp thức hóa điều chưa rõ

Một hồ sơ ghi `credential_declared_present: unknown`, `quality_evidence_matches_candidate: true` và `independent_review_complete: true`. Quy tắc khâu chất lượng yêu cầu không có credential ứng dụng được khai báo.

Có thể đánh dấu đạt toàn bộ không? Hãy viết một nhận xét ngắn, chỉ yêu cầu metadata cần làm rõ và không yêu cầu giá trị bí mật.

### Bài 3: Phân biệt chất lượng với duyệt phát hành

Ứng viên `candidate-D` có báo cáo chất lượng khớp và không khai báo credential ứng dụng. Hồ sơ duyệt lại chỉ ghi bí danh `candidate-C`. Những điều kiện khác chưa được cung cấp.

Xác định trạng thái phù hợp và hai thông tin cần người có thẩm quyền làm rõ. Không tự tạo kết quả phê duyệt.

### Bài 4: Nhận xét một khẳng định quá rộng

Một người viết: “Không có secret trong hồ sơ nên job không có danh tính nào; hơn nữa tên environment đã đủ bảo đảm có người duyệt.”

Hãy sửa thành hai câu chính xác hơn, phân biệt dữ kiện giả lập với cơ chế nền tảng thực tế.

Để tổng hợp thành thiết kế, dùng thêm các dữ kiện: khâu chất lượng chỉ được đọc metadata tổng hợp đã duyệt; chưa có kết quả duyệt độc lập; việc phát hành thực tế luôn bị loại khỏi bài. Nộp thêm bảng ba dòng cho khâu chất lượng, bước rà soát độc lập và phát hành, chỉ rõ đầu vào được đọc, kết luận được ghi và hành động không được làm. Không bổ sung bằng chứng hoặc quyền chưa có.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. Giữ khả năng đọc đúng bản chụp đã duyệt nếu cần cho nhận xét. Bỏ ba khả năng làm thay đổi tài nguyên hoặc truy cập triển khai vì không có nhiệm vụ tương ứng. Việc giữ quyền đọc vẫn cần phạm vi rõ ràng.
2. Chưa đạt toàn bộ. Cần xác nhận metadata về hiện diện credential trong đúng khâu chất lượng. Hai cờ còn lại không chứng minh một trạng thái đang chưa rõ.
3. Giữ lại. Cần bằng chứng duyệt gắn đúng `candidate-D` và thông tin xác minh các điều kiện bảo vệ còn thiếu. Không dùng duyệt cho C để kết luận cho D.
4. “Hồ sơ chỉ cho biết không khai báo secret ứng dụng; vẫn phải xét danh tính tự động của nền tảng. Tên environment chưa chứng minh cổng duyệt có hiệu lực; cần xác nhận cấu hình và khả năng áp dụng đúng bối cảnh.”

Bảng tổng hợp cho Bài 4:

| Ranh giới | Đầu vào được đọc | Kết luận được ghi | Không được làm |
| --- | --- | --- | --- |
| Chất lượng | Metadata tổng hợp đã duyệt | Nhận xét trong đúng phạm vi dữ kiện; không suy ra danh tính thực tế | Đọc secret hoặc sửa tài nguyên ngoài |
| Rà soát độc lập | Hồ sơ ứng viên và trạng thái duyệt được cung cấp | Chưa có kết quả duyệt, tiếp tục giữ | Tự ghi đã duyệt hoặc coi tên environment là bằng chứng kiểm soát |
| Phát hành | Giới hạn cố định của bài | Không được thực hiện trong bài, dù hồ sơ đầy đủ | Chạy CI hoặc công bố ứng dụng |

Bảng này giữ công việc đọc và công việc duyệt tách biệt; không biến dữ kiện còn thiếu thành sự chấp thuận.

</details>

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao chưa đủ | Cách sửa ở mức chính sách |
| --- | --- | --- |
| Cấp cùng một tập quyền cho mọi công đoạn | Nhu cầu kiểm tra và phát hành khác nhau | Tách mục đích, phạm vi và người duyệt |
| Coi quyền đọc rộng là không đáng quan tâm | Có thể bao gồm dữ liệu không cần thiết | Chỉ cho đọc đúng tài nguyên được giao |
| Đồng nhất “không khai báo secret” với “không có danh tính” | Bỏ sót credential nền tảng | Kiểm kê từng loại danh tính bằng metadata |
| Dùng cấu hình ứng dụng thật cho mọi kiểm tra | Tạo phụ thuộc không cần thiết vào bí mật và dịch vụ | Thiết kế đầu vào tổng hợp phù hợp cho kiểm tra được giao |
| Tin rằng che log giải quyết mọi vấn đề | Không giảm việc secret đã hiện diện | Giảm dữ liệu được thu thập ngay từ đầu |
| Tin nhãn environment đồng nghĩa đã có cổng duyệt | Nhãn không chứng minh hiệu lực cơ chế | Xác minh kiểm soát phù hợp gói và loại kho |
| Xem nhiều reviewer là bắt buộc tất cả duyệt | Không khớp mặc định của tính năng được xét | Ghi rõ yêu cầu và xác minh cơ chế đáp ứng |
| Coi metadata mẫu là chính sách đã được thực thi | Hồ sơ không tự cưỡng chế hành vi | Ghi rõ phạm vi mô phỏng và giới hạn kết luận |
| Cho tiếp tục khi dữ kiện thiếu | Biến điều chưa biết thành sự chấp thuận | Giữ lại và yêu cầu xác nhận đúng phạm vi |

## Câu hỏi tự kiểm tra

1. Cấu hình không bí mật và quyền truy cập trả lời hai câu hỏi khác nhau như thế nào?
2. Vì sao đưa một dữ liệu vào biến môi trường không chứng minh dữ liệu ấy đã được quản lý an toàn?
3. Khi chính sách yêu cầu không khai báo credential ứng dụng, `false` khác `unknown` ở điểm nào?
4. Một cờ `approved` trong hồ sơ và một kiểm soát có hiệu lực trên nền tảng khác nhau ra sao?
5. Vì sao quyền ghi thư mục tạm cho kiểm thử không đồng nghĩa với quyền sửa kho mã hay ghi kho gói?
6. Báo cáo đã che bớt nội dung có đủ chứng minh việc thu thập secret là chấp nhận được không? Vì sao?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Cấu hình không bí mật mô tả cách ứng dụng hoạt động; quyền xác định chủ thể được làm gì với tài nguyên nào. Một tùy chọn ứng dụng không tự cấp quyền, nên cần xem riêng dữ liệu cấu hình và phạm vi truy cập.
2. Biến môi trường chỉ là nơi truyền dữ liệu, không tự xác định độ nhạy cảm, mục đích hay phạm vi quyền. Vẫn cần chính sách thu thập và quản lý phù hợp, thay vì coi vị trí lưu là bằng chứng an toàn.
3. `false` là dữ kiện mẫu khai báo không hiện diện trong phạm vi đang xét; `unknown` là chưa biết. Trạng thái chưa biết phải giữ để làm rõ metadata, không được dùng như bằng chứng đáp ứng điều kiện.
4. Cờ chỉ ghi một khẳng định; kiểm soát có hiệu lực cần được người có thẩm quyền xác minh trong đúng bối cảnh. Vì thế hồ sơ mẫu không tự cưỡng chế hành vi của workflow thật.
5. Hai quyền có hành động, tài nguyên và phạm vi khác nhau. Ghi kết quả vào vùng tạm được kiểm soát không giải thích được nhu cầu sửa kho mã hoặc công bố gói; bài ngoại tuyến này cũng không chạy kiểm thử.
6. Không. Việc che nội dung không loại bỏ sự hiện diện ban đầu của secret và không bảo đảm mọi dữ liệu đều được che; cần giảm dữ liệu thu thập theo chính sách, không xin xem giá trị để chứng minh.

</details>

## Checklist trước khi xuất bản

Checklist này nghiệm thu **hồ sơ học tập**, không phải sự cho phép xuất bản ứng dụng.

- [ ] Xác nhận mọi đầu vào là metadata tổng hợp được giao và được phép đọc, không dùng nguồn hoặc tài khoản thật.
- [ ] Đối chiếu mỗi quyền đề xuất với mục đích, hành động, tài nguyên và khoảng hiệu lực cụ thể; loại quyền không có nhu cầu tương ứng.
- [ ] Kiểm tra khâu chất lượng không đề xuất sửa kho mã, ghi kho gói, triển khai hoặc truy cập dịch vụ ngoài.
- [ ] Đối chiếu cờ hiện diện credential ứng dụng: `false` phù hợp tiêu chí này; `true` là không đạt, thiếu hoặc `unknown` phải giữ lại.
- [ ] Phân biệt credential ứng dụng với danh tính nền tảng; không kết luận không có danh tính chỉ từ việc không khai báo secret.
- [ ] Xem quy tắc thu thập cho báo cáo, danh mục gói và bộ nhớ đệm; không có giá trị secret hay yêu cầu mở nội dung nhạy cảm.
- [ ] Kiểm chứng bí danh ứng viên và bản chụp nguồn khớp bằng chứng; ghi rõ giới hạn nếu hồ sơ chỉ có cờ khớp mà không có kết quả kiểm thử.
- [ ] Chỉ ghi đủ tiền đề xem xét tiếp khi có kết quả duyệt độc lập và xác minh kiểm soát môi trường phù hợp đúng ứng viên.
- [ ] Ghi kết luận chờ xác minh cho dữ kiện thiếu hoặc chưa rõ, kèm đúng metadata cần người có thẩm quyền làm rõ; không tự tạo phê duyệt.
- [ ] Giữ hồ sơ trơ, không có tác vụ thực thi; quyền phát hành thực tế trong bài vẫn là không cho phép dù các điều kiện xem xét đã đủ.

## 10. Tổng kết

Một thiết kế CI dễ tin cậy cần trả lời được ba câu hỏi: **công đoạn cần quyền gì**, **vì sao cần** và **điều kiện nào buộc nó dừng**. Với nhiều kiểm tra ứng dụng Python, cách giảm rủi ro hữu ích nhất là bỏ nhu cầu secret bằng đầu vào tổng hợp, giữ quyền chỉ đọc đúng phạm vi và tách quyết định phát hành sang ranh giới được duyệt độc lập.

Các bảng ngoại tuyến trong bài giúp luyện cách đọc chính sách và phát hiện thông tin thiếu. Chúng không xác nhận quyền hiệu lực của một workflow thật và không cho phép truy cập hay phát hành bất kỳ tài nguyên nào.

## Tài liệu tham khảo

Các nội dung phụ thuộc nền tảng đã được đối chiếu với tài liệu chính thức GitHub.com khi biên soạn. Khi áp dụng cho một hệ thống khác, cần xác minh lại phiên bản, gói dịch vụ, loại kho mã và chính sách tổ chức, thay vì sao chép giả định:

- [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token): danh tính tự động theo job và phạm vi token.
- [Workflow syntax: permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#permissions): vị trí khai báo và ý nghĩa quyền không khai báo.
- [Understanding GitHub secret types](https://docs.github.com/en/code-security/reference/secret-security/secret-types): phạm vi các loại secret.
- [Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): hành vi secret khi tái sử dụng workflow và khi chưa thiết lập.
- [Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments): điều kiện truy cập secret của environment và khả năng sử dụng tính năng.
- [Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments): cơ chế reviewer và giới hạn theo gói.
- [OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): định hướng giảm credential dài hạn.
- [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): nguyên tắc quyền tối thiểu và giới hạn che dữ liệu tự động.
