# Giảm dependency không cần thiết

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một **dependency** (thành phần phụ thuộc) không cần thiết có thể mở rộng **attack surface** (bề mặt tấn công), dù ứng dụng không chủ động cung cấp thêm endpoint công khai.
- Phân biệt phụ thuộc trực tiếp, gián tiếp, phụ thuộc tại runtime, build/CI, phát triển và phụ thuộc là dịch vụ bên ngoài.
- Lập danh mục phụ thuộc và các ranh giới tin cậy liên quan; phân tích quyền, luồng dữ liệu, điểm vào và chế độ lỗi của từng phụ thuộc.
- Quyết định khi nào nên **loại bỏ**, **thu hẹp**, **thay thế**, **cập nhật**, **cô lập** hoặc **giữ** một phụ thuộc dựa trên nhu cầu chức năng và rủi ro thực tế.
- Xây dựng kế hoạch loại bỏ phụ thuộc có kiểm thử, khả năng quay lui và tiêu chí xác minh rằng bề mặt tấn công đã giảm mà chức năng cần thiết vẫn hoạt động.

## 1. Dependency là gì trong thiết kế an toàn?

Trong phát triển phần mềm, **dependency** là bất kỳ thư viện, gói phần mềm, thành phần chạy, công cụ hoặc dịch vụ nào mà hệ thống dựa vào để xây dựng, triển khai hoặc thực hiện một chức năng. Dependency không chỉ là dòng khai báo trong `package.json`, `requirements.txt` hay một tập tin build. Nó còn có thể là một tiến trình, một hệ thống tích hợp, một dịch vụ SaaS hoặc một công cụ có quyền thao tác trên mã nguồn và hạ tầng.

Ví dụ, một API tải tài liệu có thể cần thư viện đọc PDF, bộ xử lý ảnh, SDK lưu trữ, bộ ghi log, dịch vụ quét tệp, cơ sở dữ liệu và hệ thống gửi thông báo. Mỗi thành phần có thể nhận dữ liệu, truy cập tài nguyên, dùng danh tính máy, kết nối mạng hoặc kéo theo các thành phần khác.

**Giảm dependency không cần thiết** là hoạt động xác định và loại bỏ những quan hệ phụ thuộc **không còn phục vụ mục tiêu được chấp nhận**, hoặc thay đổi thiết kế để thực hiện cùng mục tiêu với ít điểm vào, ít quyền và ít ranh giới tin cậy hơn. Đây là một phần của nguyên tắc **giảm attack surface** trong secure design.

> **Điểm quan trọng:** Số lượng dependency thấp hơn không tự động chứng minh hệ thống an toàn hơn. Một thư viện mật mã đã được kiểm chứng và bảo trì tốt có thể an toàn hơn một đoạn mã tự viết. Cần tối ưu **sự cần thiết, mức phơi lộ, quyền hạn, độ tin cậy và khả năng kiểm soát** của phụ thuộc, không chạy theo chỉ tiêu số lượng gói thấp nhất.

### Những loại dependency cần phân biệt

| Loại | Ví dụ | Vì sao liên quan đến attack surface? |
| --- | --- | --- |
| **Trực tiếp (direct)** | API khai báo thư viện parse PDF hoặc SDK cloud | Ứng dụng gọi trực tiếp chức năng; thư viện có thể xử lý dữ liệu không tin cậy hoặc giữ credential. |
| **Gián tiếp (transitive)** | Thư viện PDF kéo theo thư viện giải nén, mã hóa, xử lý ảnh | Mã vẫn có thể được đóng gói và thực thi dù ứng dụng không khai báo trực tiếp. |
| **Runtime/production** | Driver DB, thư viện HTTP, engine chuyển đổi tài liệu | Có thể xử lý request/dữ liệu thực trong môi trường phục vụ người dùng. |
| **Build và CI/CD** | Plugin build, công cụ sinh code, action trong pipeline | Có thể chạy trong môi trường có mã nguồn, artifact, token phát hành hoặc khóa ký. |
| **Phát triển/kiểm thử** | Trình chạy test, linter, mock server | Có thể ảnh hưởng máy phát triển và CI; không nên mặc định coi là vô hại vì không nằm trong production. |
| **Dịch vụ bên ngoài** | Dịch vụ nhận diện nội dung, analytics SaaS, API gửi tin nhắn | Tạo thêm luồng dữ liệu, credential, egress, hợp đồng tin cậy và phụ thuộc vận hành. |
| **Thành phần hệ thống** | Binary xử lý ảnh, shell utility, hệ điều hành base image | Có thể cung cấp giao diện thực thi/đọc tệp/mạng hoặc bị gọi từ mã xử lý đầu vào. |

Một phụ thuộc **không được gọi trực tiếp ở runtime** vẫn có thể tạo rủi ro chuỗi cung ứng nếu nó chạy script trong lúc cài đặt hoặc build. Ngược lại, một gói tồn tại trong lockfile nhưng không được đóng gói ở production không có cùng bề mặt tấn công runtime. Phải phân biệt **được khai báo, được cài đặt, được đóng gói, được tải vào tiến trình và thực sự có thể được gọi**.

## 2. Dependency mở rộng bề mặt tấn công như thế nào?

Một dependency có thể bổ sung mã thực thi, định dạng đầu vào được chấp nhận, API hoặc giao diện quản trị, quyền trên hệ thống, kết nối ra ngoài và điểm phụ thuộc vận hành. Do đó, nó có thể thêm những con đường tấn công **ngoài danh sách HTTP endpoint**.

| Cơ chế mở rộng bề mặt tấn công | Ví dụ | Tài sản hoặc hậu quả cần xét |
| --- | --- | --- |
| **Mã xử lý dữ liệu không tin cậy** | Bộ giải nén hoặc parser đọc tệp do người dùng tải lên | Thực thi mã ngoài ý muốn, cạn bộ nhớ/CPU, đọc tệp ngoài phạm vi |
| **Quyền và danh tính** | SDK tích hợp chạy bằng service account có quyền toàn bucket | Một thành phần bị chiếm có thể đọc, sửa hoặc xóa nhiều dữ liệu hơn nhiệm vụ cần. |
| **Kết nối mạng và bên nhận dữ liệu** | SDK telemetry gửi thuộc tính sự kiện tới dịch vụ thứ ba | Luồng dữ liệu, secret, quyền riêng tư, yêu cầu giới hạn egress và tin cậy phía ngoài. |
| **Chuỗi cung ứng** | Gói bị chiếm quyền phát hành hoặc script cài đặt độc hại | Mã trái phép chạy ở máy phát triển, pipeline hoặc sản phẩm được phát hành. |
| **Phụ thuộc gián tiếp** | Một thư viện kéo theo nhiều parser hoặc runtime bổ sung | Tăng số thành phần phải theo dõi, vá lỗi và kiểm kê; có thể thêm đường thực thi. |
| **Đặc tính mặc định** | Plugin tự mở port debug, tự tải bản cập nhật hoặc kích hoạt module không cần | Điểm vào mới hoặc cơ chế hoạt động ngoài dự kiến. |
| **Phụ thuộc khả dụng** | Tính năng đăng nhập phụ thuộc dịch vụ analytics không bắt buộc | Lỗi dịch vụ ngoài lan sang chức năng cốt lõi nếu code không cô lập. |

Không phải mọi rủi ro trên đều hiện diện trong mỗi gói. Điều phải kiểm tra là **dependency nằm ở đâu, có thể tiếp cận loại dữ liệu nào, chạy bằng quyền gì và kết nối đến đâu**. Đọc một tệp do người dùng cung cấp bằng parser là tình huống khác với dùng thư viện tính toán thuần túy chỉ trên dữ liệu nội bộ đã kiểm chứng.

### Quan hệ với các nguyên tắc secure design

- **Least privilege:** giới hạn quyền của thư viện gián tiếp thông qua tiến trình, danh tính dịch vụ, filesystem và quyền mạng mà nó chạy cùng.
- **Secure defaults:** chức năng tích hợp tùy chọn, endpoint debug và kết nối bên ngoài nên mặc định tắt hoặc giới hạn theo nhu cầu đã phê duyệt.
- **Defense in depth:** nếu phải giữ parser xử lý tệp lạ, cô lập tiến trình, giới hạn tài nguyên, kiểm soát đầu vào và không cấp quyền đọc secret hoặc truy cập mạng rộng.
- **Fail secure:** nếu dịch vụ kiểm tra bắt buộc bị lỗi, không vì thiếu dependency mà bỏ qua quyết định bảo mật, ví dụ không tự phát tệp chưa quét.
- **Threat modeling:** xét cả luồng mới do dependency tạo ra, hậu quả khi nó bị chiếm hoặc trả kết quả sai và cách kiểm chứng quyết định loại bỏ/thay thế.

## 3. Lập bản đồ dependency theo đường đi và ranh giới tin cậy

Xét một dịch vụ nhận tài liệu, trích xuất thông tin và tạo bản xem trước. Ứng dụng cài một bộ chuyển đổi đa định dạng, SDK phân tích từ bên ngoài và gói telemetry; trong khi nghiệp vụ hiện tại chỉ chấp nhận PDF và chỉ cần kiểm tra một số trường metadata.

```mermaid
flowchart LR
    U["Người dùng"] -->|"Tải PDF"| A["API tài liệu"]
    A -->|"Ghi tệp"| S[("Object storage")]
    A -->|"Job xử lý"| Q["Queue"]
    Q --> W["Worker xử lý tài liệu"]
    W --> C["Bộ chuyển đổi đa định dạng"]
    C --> P["Nhiều plugin/parser gián tiếp"]
    W -->|"Gửi nội dung"| X["Dịch vụ phân tích ngoài"]
    A -->|"Telemetry"| T["Dịch vụ thứ ba"]
    W --> S
```

Trong sơ đồ này, các ranh giới cần khảo sát gồm: **client → API**, **API → storage/queue**, **queue → worker**, **worker → parser cùng quyền tiến trình**, **worker → dịch vụ ngoài** và **API → telemetry ngoài**. Gói `parser` không mở cổng mạng vẫn là bề mặt tấn công vì nó nhận dữ liệu không tin cậy và có thể chạy bên trong tiến trình có quyền máy.

Trước khi gỡ gói, cần trả lời các câu hỏi cụ thể:

1. Chức năng nào yêu cầu dependency? Chức năng đó còn được sử dụng hoặc còn thuộc yêu cầu sản phẩm không?
2. Dependency được **cài**, **đóng gói**, **tải** và **gọi** trong môi trường nào? Có đường thực thi ẩn qua plugin, reflection, dynamic import hoặc job nền không?
3. Thành phần nhận dữ liệu gì từ người dùng hoặc bên ngoài? Có xử lý file, URL, template, nội dung nén hay script không?
4. Nó chạy bằng danh tính nào, có quyền đọc secret, ghi tệp, thực thi shell, truy cập socket hoặc gọi mạng ra ngoài không?
5. Gói trực tiếp kéo theo những phụ thuộc gián tiếp nào? Có chức năng không sử dụng nhưng vẫn được đóng gói không?
6. Nếu dependency bị lỗi, quá tải hoặc bị chiếm, lớp bảo vệ và chức năng nghiệp vụ nào còn hoạt động?

**Giảm dependency không chỉ là xóa import.** Cần xem cả cấu hình, binary, container image, pipeline, egress, secret, quyền IAM, chính sách log và tài liệu vận hành liên quan đến quan hệ phụ thuộc đó.

## 4. Kiểm kê dependency trước khi quyết định gỡ

Một lần review hiệu quả nên tạo danh mục có thể truy vết, thay vì lập danh sách bằng trí nhớ của người phát triển. Nguồn kiểm kê có thể bao gồm manifest và lockfile của trình quản lý gói, SBOM (*Software Bill of Materials*), cấu hình image, Dockerfile, pipeline, cấu hình tích hợp và quan sát runtime.

| Thông tin cần ghi | Mục đích |
| --- | --- |
| Tên gói/dịch vụ và phiên bản thực tế | Biết thành phần nào đang chạy và phiên bản nào đang được phát hành. |
| Trực tiếp hay gián tiếp; ai phụ thuộc vào nó | Tìm đường ảnh hưởng khi loại bỏ hoặc thay gói cấp trên. |
| Môi trường và thời điểm thực thi | Phân biệt runtime, build/CI, test và các thành phần tùy chọn. |
| Chức năng và owner | Xác nhận ai còn cần nó và trách nhiệm bảo trì. |
| Dữ liệu đầu vào/đầu ra; kết nối mạng | Thấy các ranh giới tin cậy được mở rộng. |
| Quyền tài nguyên và secret | Đánh giá phạm vi thiệt hại nếu dependency hoặc tiến trình bị chiếm. |
| Mức bảo trì, khả năng cập nhật, phát hiện bảo mật | Cân nhắc rủi ro nguồn cung và chi phí bảo trì liên tục. |
| Kiểm thử và cơ chế quay lui | Cho phép gỡ/thay có kiểm soát, tránh mất chức năng hoặc fail open. |

### Đọc dependency graph đúng cách

Ví dụ một dự án JavaScript có thể dùng các lệnh sau để **tham khảo** cây phụ thuộc và lý do một gói tồn tại; lệnh và khả năng hỗ trợ phụ thuộc phiên bản công cụ:

```bash
# Chạy trong dự án dùng npm và có manifest/lockfile hợp lệ.
npm ls --all
npm explain some-package
npm ls --omit=dev
```

`npm ls --all` cho biết các gói trong cây hiện được npm nhìn thấy, còn `npm explain` hỗ trợ truy tìm lý do cài đặt. `--omit=dev` giúp nhìn nhóm gói theo loại cài đặt, nhưng **không tự chứng minh** những gì đã được bundle/chạy tại production. Với nền tảng khác, có thể dùng công cụ phân tích dependency tương đương của hệ sinh thái; kiểm tra image và artifact cuối cùng khi cần.

Phân tích import tĩnh, kết quả chạy kiểm thử, log tải module hoặc profiling có thể giúp phát hiện gói không dùng. Tuy nhiên, **không tìm thấy import** vẫn chưa đủ để kết luận không dùng: một plugin có thể được tải bằng cấu hình, công cụ build gọi qua CLI, hoặc mã chạy trong đường lỗi hiếm gặp. Phải xác minh với owner chức năng và bằng chứng runtime/kiểm thử.

### Khi nào SBOM hữu ích?

SBOM là danh mục các thành phần phần mềm trong sản phẩm, thường kèm tên, phiên bản, quan hệ phụ thuộc và thông tin bổ sung. Nó giúp so sánh **trước – sau**, tìm gói gián tiếp còn sót và hỗ trợ truy vết khi có cảnh báo bảo mật. Các định dạng như SPDX hoặc CycloneDX có thể được dùng tùy công cụ và quy trình của nhóm.

Một SBOM đầy đủ hơn không tự chứng minh mã an toàn hay một lỗ hổng có thể bị khai thác; nó giúp trả lời **thành phần nào có mặt**, còn đường thực thi, điều kiện khai thác và mức ảnh hưởng phải được phân tích riêng.

## 5. Quyết định giữ, gỡ, thay, thu hẹp hay cô lập

Không phải dependency nào có vấn đề đều nên gỡ ngay. Lựa chọn tốt phải bảo đảm chức năng thiết yếu, hiệu quả kiểm soát và khả năng bảo trì dài hạn.

| Quyết định | Khi nên cân nhắc | Kiểm tra trước khi quyết định |
| --- | --- | --- |
| **Gỡ hoàn toàn** | Chức năng không còn dùng hoặc gói chỉ phục vụ một tính năng đã bị bỏ | Có code path ẩn, migration, job cũ, cấu hình hay artifact vẫn cần gói không? |
| **Thay bằng chức năng chuẩn của nền tảng** | Nhu cầu đơn giản, API chuẩn đáp ứng đúng hành vi | Có thay đổi ngữ nghĩa, Unicode, locale, hiệu năng hoặc tương thích dữ liệu không? |
| **Thay bằng thành phần hẹp hơn** | Gói đa năng kéo theo nhiều module không dùng | Thư viện thay thế có được bảo trì, xử lý đầu vào an toàn và tương thích không? |
| **Giảm phạm vi tích hợp** | Chỉ cần một API/định dạng/tính năng của dịch vụ ngoài | Có thể tắt plugin, chỉ bật scope cần thiết, giới hạn dữ liệu gửi và egress không? |
| **Cập nhật hoặc vá** | Dependency cần thiết nhưng có phiên bản lỗi thời, rủi ro đã được xác định | Có thay đổi API, schema, định dạng file, quyền hoặc luồng nghiệp vụ không? |
| **Cô lập và giới hạn quyền** | Phải giữ thư viện xử lý dữ liệu không tin cậy hoặc binary phức tạp | Có thể đưa vào worker riêng, sandbox, giới hạn CPU/memory/filesystem/network không? |
| **Giữ và giám sát** | Dependency cần thiết và có giải pháp bảo trì đáng tin hơn tự viết lại | Có owner, chính sách cập nhật, kiểm thử âm và rủi ro còn lại được ghi nhận không? |

Ví dụ, **không nên tự viết thuật toán mật mã hoặc trình xác minh token phức tạp chỉ để giảm một thư viện**. Mã tự viết có thể có bề mặt tấn công và rủi ro sai sót lớn hơn thành phần chuyên dụng được bảo trì. Giảm dependency phải là một quyết định thiết kế có kiểm chứng, không phải một cuộc thi giảm số dòng khai báo.

## 6. Ví dụ chi tiết: bỏ bộ chuyển đổi không còn cần thiết

Giả sử hệ thống tài liệu ở trên từng hỗ trợ chuyển đổi 12 định dạng sang PDF. Sản phẩm đã đổi yêu cầu: **chỉ chấp nhận PDF và chỉ tạo thumbnail trang đầu**. Tuy nhiên, worker vẫn đóng gói bộ chuyển đổi tổng quát cùng nhiều plugin và cho phép nó truy cập Internet để tải tài nguyên trong tài liệu.

### Trạng thái trước và thiết kế đề xuất

| Thành phần | Trước khi review | Sau khi giảm dependency |
| --- | --- | --- |
| Tính năng | Nhận 12 định dạng, nhưng client hiện chỉ gửi PDF | API công bố rõ định dạng được hỗ trợ là PDF; kiểm tra cả phần mở rộng và nội dung phù hợp. |
| Bộ xử lý | Binary chuyển đổi tổng quát với nhiều plugin gián tiếp | Chỉ giữ thành phần đọc/render PDF cần thiết đã được thẩm định. |
| Quyền worker | Đọc vùng tệp rộng, ghi thư mục tùy ý, có egress không giới hạn | Đọc đúng object/job được giao, ghi đầu ra vào vùng tách biệt; giới hạn filesystem, mạng, CPU và bộ nhớ. |
| Luồng bên ngoài | Có thể tải URL được tham chiếu trong tài liệu | Chặn tải URL ngoài nếu yêu cầu nghiệp vụ không cần; kiểm soát chặt nếu bắt buộc. |
| Đường lỗi | Parser lỗi thì phát tệp gốc như đã kiểm tra | Giữ `pending`/`blocked` cho đến khi kiểm tra bắt buộc hoàn tất; không tự phê duyệt. |
| Bằng chứng | Chỉ có test với một PDF bình thường | Có test PDF hợp lệ, PDF bất thường, tệp giả mạo, tệp lớn, lỗi parser, timeout và truy cập ngoài phạm vi. |

Điều thay đổi chính không chỉ là “ít plugin hơn”, mà là **ít định dạng đầu vào hơn, ít mã có thể được kích hoạt hơn, ít đặc quyền hơn và ít luồng dữ liệu vượt ranh giới tin cậy hơn**. Nếu vẫn cần xử lý các PDF phức tạp, việc thay thư viện cần được kiểm thử theo tập tài liệu đại diện và tình huống lỗi; một thư viện mới nhẹ hơn không tự động xử lý PDF an toàn hơn.

```mermaid
flowchart TD
    U["Người dùng tải tài liệu"] --> A["API kiểm tra loại/kích thước"]
    A --> B["Kho tệp riêng tư: pending"]
    B --> Q["Queue chứa job có phạm vi"]
    Q --> W["Worker xử lý PDF cô lập"]
    W --> P{"Xử lý và kiểm tra thành công?"}
    P -->|"Có"| C["Ghi thumbnail và trạng thái cho phép phù hợp"]
    P -->|"Không / timeout"| D["Giữ trạng thái chặn, ghi nhận lỗi"]
    C --> E["API kiểm tra quyền trước khi trả dữ liệu"]
    D --> R["Retry có giới hạn hoặc xử lý thủ công"]
```

### Kịch bản đe dọa và kết quả mong muốn

| Kịch bản | Trước khi giảm | Kiểm soát sau thay đổi | Cách chứng minh |
| --- | --- | --- | --- |
| File không phải PDF kích hoạt plugin định dạng cũ | Có thể chạy bộ chuyển đổi không cần thiết | Không tiếp nhận định dạng đó; plugin và binary cũ không nằm trong artifact | Kiểm tra artifact thực tế và thử nhiều tệp sai định dạng. |
| PDF độc hại làm lỗi parser | Worker có phạm vi tài nguyên/quyền rộng | Cô lập, giới hạn tài nguyên, không dùng credential quản trị | Thử tệp bất thường trong môi trường kiểm thử, xác minh không đọc secret/ngoài phạm vi. |
| Nội dung tệp khiến worker gọi URL ra ngoài | Egress không giới hạn | Không có quyền egress nếu không cần | Giả lập URL ngoài, xác nhận không phát kết nối. |
| Worker timeout | Tệp có thể bị phát trước kiểm tra | Hệ thống giữ trạng thái chưa được phép phục vụ | Cưỡng bức timeout, thử mọi đường xem/tải. |
| Gỡ dependency ảnh hưởng người dùng cũ | Tài liệu cũ có thể cần đường xử lý đã bỏ | Đánh giá dữ liệu lịch sử; migration hoặc hỗ trợ có giới hạn | Kiểm thử tài liệu cũ, kế hoạch chuyển đổi và rollback. |

Nếu chỉ xóa khai báo package nhưng để lại binary trong container và tiếp tục mở mạng cho worker, kết quả giảm attack surface có thể **chưa đạt**. Việc xác minh phải kiểm tra cả artifact, cấu hình, quyền runtime và hành vi thực tế.

## 7. Ví dụ thứ hai: dependency là dịch vụ ngoài không bắt buộc

Một API bán hàng thêm SDK analytics để gửi sự kiện theo hành vi người dùng. Sau một lần thay đổi sản phẩm, nhóm chỉ cần đếm số lượt hoàn tất giao dịch ở dạng tổng hợp, nhưng SDK vẫn được gọi mỗi khi checkout và yêu cầu token gửi đến dịch vụ bên ngoài.

Nếu dữ liệu và mục tiêu kinh doanh cho phép, nhóm có thể chuyển sang **thu thập sự kiện tối thiểu trong hệ thống quan sát hiện có** hoặc bỏ hẳn sự kiện không cần. Khi đó, cần đánh giá và cập nhật:

- **Luồng dữ liệu:** còn gửi thông tin khách hàng, ID giao dịch, địa chỉ hoặc thuộc tính nhạy cảm ra ngoài không?
- **Danh tính/secret:** token analytics có thể bị thu hồi và xóa khỏi runtime, CI, kho bí mật, cấu hình cũ không?
- **Quyền mạng:** còn cần cho API gọi miền analytics không, có thể thu hẹp egress không?
- **Tính sẵn sàng:** checkout còn phụ thuộc tốc độ hoặc lỗi analytics không?
- **Tính năng và dữ liệu:** hệ thống mới có đáp ứng báo cáo tối thiểu và yêu cầu lưu giữ/xóa dữ liệu không?

Nếu chỉ bật `analytics_enabled: false` ở runtime nhưng mã SDK vẫn luôn được cài, tải vào tiến trình hoặc vẫn khởi tạo kết nối, bề mặt tấn công có thể chưa thực sự giảm. Hãy kiểm tra **artifact cuối cùng, luồng mạng và secret**, đồng thời bảo đảm quá trình gỡ không làm mất dữ liệu vận hành cần thiết để điều tra gian lận hoặc sự cố.

## 8. Quy trình gỡ dependency an toàn từ đầu đến cuối

### Bước 1 — Khẳng định nhu cầu nghiệp vụ

Tìm owner và mục đích của dependency. Xác nhận tính năng có còn dùng ở các luồng không thường xuyên, khách hàng cũ, job định kỳ, xử lý lỗi, migration hoặc công cụ hỗ trợ vận hành không. Phân biệt **không quan sát thấy sử dụng** với **được phép loại bỏ**.

### Bước 2 — Khoanh phạm vi và tác động

Tìm mọi consumer trực tiếp/gián tiếp, binary đi kèm, hook cài đặt, cấu hình CI, API gọi ra ngoài, secret, quyền mạng, storage và bảng dữ liệu. Vẽ đường đi mới và cũ để nhận diện những ranh giới thay đổi.

### Bước 3 — Lựa chọn cách giảm

Ưu tiên xóa chức năng không cần, dùng API chuẩn cho công việc đơn giản, thu hẹp module hoặc tách tiến trình có quyền. Giữ thành phần quan trọng nếu phương án tự thay thế có rủi ro cao hơn. Ghi lại quyết định và rủi ro còn lại.

### Bước 4 — Thay đổi có kiểm soát

Gỡ import, khai báo gói, plugin, binary, cấu hình, token, quyền truy cập và kết nối chỉ còn phục vụ dependency đó. Cập nhật lockfile và artifact bằng công cụ phù hợp; không sửa lockfile thủ công để “che” một gói còn được kéo về bởi dependency khác.

### Bước 5 — Kiểm thử cả thành công và thất bại

Kiểm tra chức năng đang được hỗ trợ, tương thích dữ liệu cũ, kiểm thử âm, timeout, đầu vào bất thường, retry và hiệu năng. Nếu việc bỏ phụ thuộc làm thiếu bộ kiểm tra bảo mật, **không fallback sang cho phép**; bổ sung kiểm soát thay thế hoặc giữ chức năng ở trạng thái chưa phục vụ đến khi giải quyết.

### Bước 6 — Xác minh artifact, quyền và luồng mạng

Kiểm tra package/container/image thực sự phát hành, cây dependency mới, service account, secret, các cổng và miền egress. Quan sát trong môi trường đại diện để bảo đảm các đường gọi cũ không còn xuất hiện và những lớp bảo vệ mới hoạt động.

### Bước 7 — Theo dõi và hoàn tất vòng đời

Triển khai theo chiến lược phù hợp với rủi ro, theo dõi lỗi, độ trễ, tương thích dữ liệu và sự kiện bảo mật; chuẩn bị phương án quay lui có kiểm soát. Thu hồi credential, vô hiệu hóa tài khoản tích hợp và cập nhật SBOM, tài liệu kiến trúc, chính sách vận hành và owner.

Một bản ghi quyết định có thể ngắn nhưng cần đủ ý:

```yaml
# Mẫu ghi nhận thiết kế minh họa; không phải cấu hình sản phẩm.
dependency: legacy-document-converter
business_need: no-longer-required-for-current-pdf-only-flow
affected_paths:
  - upload-api-to-conversion-worker
  - worker-to-external-resource-fetch
current_privileges:
  - broad-storage-read
  - unrestricted-egress
decision: remove-and-replace-with-scoped-pdf-processor
security_goal:
  - remove-unused-parsers
  - restrict-worker-storage-scope
  - disable-unneeded-egress
verification:
  - check-final-artifact-and-sbom
  - negative-tests-for-unsupported-formats
  - timeout-keeps-file-unavailable
  - worker-cannot-read-outside-assigned-scope
owner: document-service-team
residual_risk: pdf-parser-still-processes-untrusted-input
```

## 9. Đánh giá lợi ích thật và những chỉ số dễ hiểu sai

Chỉ số “đã xóa 30 gói” không đủ mô tả giảm rủi ro. Có thể dùng **cả chỉ số cấu trúc và bằng chứng hành vi**:

| Chỉ số hoặc bằng chứng | Điều nó cho biết | Giới hạn cần nói rõ |
| --- | --- | --- |
| Số dependency trực tiếp/gián tiếp trong artifact | Quy mô các thành phần đã đóng gói | Không cho biết đường nào có thể khai thác; các gói có rủi ro khác nhau. |
| Số parser/định dạng đầu vào được hỗ trợ | Phạm vi mã xử lý dữ liệu không tin cậy | Một parser còn lại vẫn có thể có lỗi nghiêm trọng. |
| Số kết nối ngoài và secret đã loại bỏ | Ranh giới dữ liệu, credential và egress đã thu hẹp | Phải xác minh bằng cấu hình và quan sát mạng thực. |
| Phạm vi quyền IAM/DB/filesystem của worker | Mức tác động tiềm tàng khi worker bị chiếm | Quyền cấp trên giấy phải khớp chính sách thực thi. |
| Kết quả kiểm thử âm và fault injection | Hành vi bị từ chối vẫn đúng khi lỗi hoặc đầu vào xấu | Kiểm thử chỉ chứng minh các tình huống được thực hiện. |
| Danh sách vấn đề bảo mật chưa xử lý | Phần việc cần điều tra/vá và owner | Số cảnh báo thấp chưa đủ kết luận không có rủi ro; cần xem reachability và độ nhạy. |

Thay vì tuyên bố “bề mặt tấn công giảm 40%” từ số gói bị xóa, hãy phát biểu theo phạm vi quan sát được: *“Bản phát hành mới không còn bộ chuyển đổi đa định dạng và dịch vụ telemetry; worker không có egress Internet; danh tính worker chỉ đọc vùng dữ liệu được phân công; các trường hợp PDF sai định dạng và lỗi quét đều bị chặn.”* Các kết luận đó có thể được kiểm tra bằng artifact, chính sách và thử nghiệm.

### Những sai lầm thường gặp

| Sai lầm | Vì sao chưa đủ | Cách làm đúng |
| --- | --- | --- |
| Xóa một `import` rồi coi gói đã biến mất | Gói có thể vẫn do package khác kéo vào, hoặc còn trong image | Kiểm tra cây dependency, lockfile và artifact phát hành. |
| Chỉ nhìn runtime mà bỏ qua CI | Plugin build có thể dùng token/secret phát hành | Kiểm kê cả toolchain, quyền CI và nguồn gói. |
| Tắt một tính năng nhưng vẫn để credential/egress | Đường tích hợp và quyền có thể vẫn bị lợi dụng | Thu hồi secret, quyền mạng và tài khoản tích hợp không cần. |
| Tự viết lại thư viện bảo mật chỉ để giảm số gói | Dễ thêm lỗi thiết kế/triển khai khó phát hiện | Dùng thành phần đáng tin cần thiết, giới hạn quyền và cập nhật. |
| Gỡ parser nhưng giữ fallback “bỏ qua kiểm tra” | Giảm dependency làm mất lớp kiểm soát thiết yếu | Giữ default deny/fail secure, thay kiểm soát trước khi mở luồng. |
| Chỉ đo số lỗ hổng do công cụ liệt kê | Cảnh báo có thể thiếu ngữ cảnh hoặc bỏ sót logic nghiệp vụ | Kết hợp SBOM, threat modeling, đường khai thác và negative test. |
| Bỏ tính năng cũ mà không xét dữ liệu lịch sử | Job/migration hoặc người dùng cũ bị lỗi | Có kế hoạch tương thích, chuyển đổi hoặc dừng có kiểm soát. |

## 10. Thực hành threat modeling: có nên gỡ một SDK không?

**Bối cảnh:** Một ứng dụng quản lý hóa đơn có API xuất báo cáo. API dùng SDK của một nền tảng thứ ba để tự động gửi “sự kiện phân tích”, kèm ID hóa đơn và tên khách hàng. Nhóm nghiệp vụ thông báo rằng dashboard hiện không còn sử dụng dữ liệu đó. SDK vẫn được cài tại runtime, dùng API key trong secret store và gọi HTTP ra ngoài ngay trên đường trả báo cáo. Thỉnh thoảng SDK timeout làm phản hồi xuất báo cáo chậm.

Hãy thực hiện năm nhiệm vụ:

1. **Xác định phụ thuộc** trực tiếp, các thành phần gián tiếp, vị trí thực thi, dữ liệu gửi, credential, quyền egress và owner.
2. **Nêu ít nhất ba kịch bản rủi ro** liên quan đến luồng gửi dữ liệu, danh tính SDK và timeout; chỉ rõ tài sản và ranh giới tin cậy.
3. **Quyết định gỡ, thay hay giữ** dựa trên yêu cầu nghiệp vụ; nêu bằng chứng cần thu thập trước khi gỡ.
4. **Lập kế hoạch thay đổi:** mã nguồn, manifest/lockfile, secret, quyền egress, tài khoản nhà cung cấp, tài liệu kiến trúc và khả năng quay lui.
5. **Viết ít nhất bốn tiêu chí kiểm thử**, gồm không gọi endpoint analytics, không dùng secret cũ, báo cáo vẫn chính xác và lỗi phụ thuộc không làm mất kiểm soát quyền truy cập hóa đơn.

**Gợi ý lời giải:** Rủi ro gồm gửi metadata khách hàng sang bên thứ ba không còn cần thiết; SDK hoặc chuỗi cung ứng bị xâm nhập tác động đến tiến trình có quyền đọc hóa đơn; lỗi SDK lan sang độ trễ hoặc khả năng phục vụ. Khi chủ chức năng xác nhận không còn yêu cầu và các trường hợp lịch sử đã được xử lý, phương án hợp lý là loại bỏ SDK và đường gửi sự kiện. Kiểm chứng phải xem **artifact thực tế**, luồng HTTP, key/tài khoản dịch vụ, thử xuất báo cáo khi dịch vụ thứ ba không khả dụng và kiểm tra người dùng tenant A không thể xuất dữ liệu tenant B. Nếu trước đây SDK phục vụ một kiểm soát bắt buộc như audit hoặc chống gian lận, phải thay thế kiểm soát đó trước khi gỡ; không đơn giản bỏ bước xác minh khi xảy ra lỗi.

## 11. Checklist giảm dependency không cần thiết

- [ ] Đã liệt kê dependency trực tiếp, gián tiếp, runtime, build/CI, binary, dịch vụ ngoài và các chức năng có thể tải động.
- [ ] Mỗi dependency quan trọng có owner và lý do nghiệp vụ; phân biệt chưa quan sát thấy dùng với đã xác nhận không cần.
- [ ] Đã xác định dữ liệu vào/ra, ranh giới tin cậy, quyền máy, filesystem, mạng, secret và các tác động khi dependency bị chiếm.
- [ ] Quyết định gỡ, thay, cập nhật hoặc cô lập có phân tích lợi ích, khả năng bảo trì, rủi ro còn lại và tương thích dữ liệu.
- [ ] Không tự thay thế thành phần bảo mật cần thiết bằng mã chưa được kiểm chứng chỉ để giảm số gói.
- [ ] Khi gỡ, đã loại import, manifest/lockfile, plugin/binary, cấu hình, secret, quyền IAM và egress chỉ còn phục vụ dependency đó.
- [ ] Artifact production và SBOM sau thay đổi đã được so sánh với trước; không còn thành phần bị gỡ do phụ thuộc gián tiếp hoặc image cũ.
- [ ] API, worker, job, migration và dữ liệu lịch sử còn hoạt động theo phạm vi tính năng được hỗ trợ.
- [ ] Kiểm thử âm xác nhận dữ liệu trái quyền không lộ, đầu vào sai bị chặn, timeout và lỗi phụ thuộc không khiến hệ thống fail open.
- [ ] Có kiểm chứng phạm vi quyền và kết nối mạng thực tế; quyền của danh tính máy được thu hẹp theo least privilege.
- [ ] Có metric, cảnh báo, kế hoạch phát hành/quay lui và cập nhật tài liệu thiết kế/owner để duy trì trạng thái sau thay đổi.

## Kết luận

Trong **giảm attack surface**, loại bỏ dependency không cần thiết giúp giảm những phần mã, định dạng đầu vào, quyền hạn, kết nối và mối quan hệ tin cậy mà hệ thống phải bảo vệ. Giá trị thực tế nằm ở việc loại bỏ **đường tấn công và phạm vi ảnh hưởng**, không chỉ ở số lượng package đã xóa. Cần kiểm kê đủ dependency trực tiếp/gián tiếp và dịch vụ ngoài, dùng threat modeling để quyết định phạm vi thay đổi, giới hạn quyền theo least privilege, giữ secure defaults và fail secure khi có lỗi, rồi xác minh trên artifact, hạ tầng và hành vi thực tế trước khi triển khai rộng.
