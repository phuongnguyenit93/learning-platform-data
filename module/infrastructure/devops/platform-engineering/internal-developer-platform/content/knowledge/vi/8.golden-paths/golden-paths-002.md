# Phân biệt golden path với template tạo mã ban đầu

Trong Internal Developer Platform (IDP), project template và golden path đều giúp lập trình viên bắt đầu công việc theo cách đã được tổ chức chuẩn hóa. Hai khái niệm thường xuất hiện cùng nhau, nhưng giải quyết những phạm vi khác nhau. Template tạo bộ mã và cấu trúc ban đầu cho một repository hoặc dự án. Golden path định nghĩa một lộ trình được khuyến nghị và hỗ trợ xuyên suốt những công việc cần thiết để xây dựng, kiểm tra, triển khai và vận hành một loại dịch vụ.

Nếu coi template là toàn bộ golden path, nhóm phát triển có thể nhận được một repository đẹp nhưng vẫn phải tự tìm cách cấp tài nguyên, thiết lập quyền, đưa ứng dụng qua pipeline và vận hành sau triển khai. Nếu coi golden path chỉ là một bộ template, đội nền tảng sẽ khó bảo đảm các bước sau khởi tạo có trải nghiệm nhất quán. Một template có thể là thành phần khởi đầu của golden path; golden path kết nối nó với các năng lực nền tảng, chính sách và quy trình vận hành.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, sự phân biệt này giúp xác định đúng sản phẩm mà đội nền tảng cần cung cấp. Người dùng chọn một lộ trình phù hợp với mục tiêu của họ, nhận cấu trúc dự án ban đầu, rồi tiếp tục qua những bước được hỗ trợ với trạng thái, hướng dẫn và trách nhiệm rõ ràng.

## 1. Template tạo mã ban đầu là gì?

Project template (template dự án) là bộ khung được dùng để tạo repository hoặc cấu trúc ứng dụng mới. Template thường chứa các tệp, thư mục, ví dụ mã nguồn, cấu hình ban đầu và biến đầu vào để tùy chỉnh kết quả theo dự án.

Một template cho dịch vụ HTTP có thể tạo ra:

- Cấu trúc thư mục mã nguồn và kiểm thử.
- Tệp README với hướng dẫn cài đặt, chạy và kiểm thử.
- Metadata dịch vụ như tên, nhóm sở hữu và loại ứng dụng.
- Cấu hình runtime, dependency và công cụ phát triển.
- Dockerfile hoặc cấu hình đóng gói tương đương.
- Pipeline CI cơ bản để lint, test và build.
- Tệp cấu hình triển khai mẫu hoặc liên kết tới workflow dùng chung.

Template giải quyết câu hỏi: **“Khi bắt đầu một dự án mới thuộc loại này, tôi cần có những tệp và cấu trúc nào?”**

Nó có thể được áp dụng một lần khi tạo repository, sau đó mã nguồn được nhóm phát triển duy trì. Một số hệ thống hỗ trợ cập nhật template hoặc đồng bộ thay đổi về sau, nhưng đó là năng lực riêng cần được thiết kế. Việc tạo một repository từ template không tự động bảo đảm repository đó tiếp tục nhận các cải tiến, chính sách và hướng dẫn mới.

## 2. Golden path là gì?

Golden path là lộ trình được tổ chức thiết kế, kiểm chứng và hỗ trợ để giúp một nhóm người dùng hoàn thành một loại công việc kỹ thuật từ đầu đến kết quả mong muốn. Lộ trình này kết hợp hướng dẫn, cấu hình mặc định, công cụ, tự động hóa, kiểm soát chính sách và năng lực vận hành.

Golden path không nhất thiết là một công cụ hoặc một pipeline đơn lẻ. Nó có thể bao gồm:

- Cách chọn loại dịch vụ và template phù hợp.
- Cách tạo repository và đăng ký dịch vụ trong catalog.
- Cách thiết lập môi trường phát triển và chạy kiểm thử.
- Cách yêu cầu database, queue, storage hoặc năng lực hạ tầng.
- Cách kiểm tra bảo mật, tạo artifact và triển khai.
- Cách cấu hình log, metric, trace, dashboard và cảnh báo.
- Cách quản lý thay đổi, nâng cấp và xử lý sự cố.
- Cách ngừng dịch vụ và thu hồi tài nguyên khi không còn sử dụng.

Golden path trả lời câu hỏi: **“Để xây dựng và vận hành loại dịch vụ này trong tổ chức, tôi nên đi theo lộ trình nào, dùng năng lực nào và nhận được hỗ trợ gì ở mỗi bước?”**

Một golden path tốt giảm số quyết định mà mỗi nhóm phải tự giải quyết, đồng thời làm rõ những tiêu chuẩn bắt buộc và lựa chọn được khuyến nghị. Nó tạo ra một con đường dễ tìm, có thể thực hiện và có trách nhiệm hỗ trợ rõ ràng. Nhóm phát triển vẫn có thể cần lựa chọn khác khi bối cảnh yêu cầu; lộ trình cần nói rõ giới hạn và cách xử lý những trường hợp đó.

## 3. So sánh trực tiếp

| Khía cạnh | Template tạo mã ban đầu | Golden path |
|---|---|---|
| Phạm vi | Khởi tạo repository hoặc cấu trúc dự án | Hành trình phát triển và vận hành một loại dịch vụ |
| Thời điểm sử dụng | Chủ yếu khi tạo dự án; có thể hỗ trợ cập nhật nếu được thiết kế | Từ lúc khám phá và khởi tạo đến triển khai, vận hành và thay đổi |
| Đầu vào | Tên dự án, runtime, owner và biến cấu hình | Mục tiêu, loại workload, yêu cầu dữ liệu, môi trường, quyền và lựa chọn kỹ thuật |
| Đầu ra | Tệp, thư mục, metadata và cấu hình ban đầu | Dịch vụ đi qua các bước đã được hỗ trợ với trạng thái và kết quả rõ |
| Thành phần chính | Skeleton, biến thay thế, tệp mẫu và quy tắc kết xuất | Template, workflow, API, tài nguyên nền tảng, policy, tài liệu và vận hành |
| Tự động hóa | Tạo và cấu hình ban đầu | Điều phối nhiều tác vụ và tích hợp xuyên suốt vòng đời |
| Chính sách | Có thể tạo sẵn cấu hình đáp ứng một số yêu cầu | Kết nối và thực thi kiểm soát ở các điểm phù hợp trong lộ trình |
| Trách nhiệm | Nhóm duy trì template và người dùng duy trì repository được tạo | Đội nền tảng duy trì lộ trình và năng lực; nhóm sản phẩm chịu trách nhiệm về dịch vụ |
| Cách đo | Tỷ lệ tạo thành công, thời gian tạo, chất lượng repository ban đầu | Thời gian đến kết quả hữu ích, tỷ lệ hoàn thành, chất lượng phát hành và trải nghiệm vận hành |

Template tập trung vào cấu trúc ban đầu. Golden path tập trung vào khả năng hoàn thành công việc qua nhiều bước. Vì vậy, hai thành phần bổ trợ nhau và thường được triển khai cùng nhau.

## 4. Quan hệ giữa template và golden path

Template có thể là bước đầu tiên hoặc một thành phần được golden path gọi tới. Khi người dùng chọn “Tạo dịch vụ API”, nền tảng có thể dùng template để tạo repository, sau đó tiếp tục đăng ký catalog, cấp tài nguyên, kết nối pipeline và hướng dẫn triển khai theo golden path tương ứng.

```mermaid
flowchart TD
    A[Chọn golden path phù hợp] --> B[Nhập thông tin dịch vụ]
    B --> C[Template tạo repository và cấu trúc ban đầu]
    C --> D[Đăng ký service catalog]
    D --> E[Thiết lập quyền và tài nguyên]
    E --> F[Chạy kiểm tra và build artifact]
    F --> G[Triển khai theo môi trường]
    G --> H[Cấu hình quan sát và vận hành]
    H --> I[Cải tiến, nâng cấp và ngừng dịch vụ]
```

Sơ đồ cho thấy template chỉ tạo một phần kết quả. Golden path xác định cách các bước tiếp theo kết nối với nhau và cách người dùng biết mình đã hoàn thành từng bước.

Không phải mọi golden path đều cần template mới. Một dịch vụ có sẵn có thể tham gia golden path bằng cách bổ sung metadata, kết nối pipeline hiện tại, áp dụng các kiểm tra cần thiết và thiết lập vận hành. Tương tự, một template có thể được dùng độc lập cho một thư viện hoặc ví dụ mã không cần toàn bộ quy trình triển khai dịch vụ.

## 5. Các lớp cấu thành một golden path

Để golden path có thể được sử dụng và duy trì như một sản phẩm nội bộ, nên mô tả nó thành các lớp có trách nhiệm rõ ràng.

### 5.1. Trải nghiệm khám phá và lựa chọn

Người dùng cần biết lộ trình này dành cho loại dịch vụ nào, điều kiện sử dụng, kết quả nhận được và giới hạn hỗ trợ. Service catalog hoặc portal có thể hiển thị tên, mô tả, owner, trạng thái hỗ trợ, thời gian dự kiến, tài liệu và phiên bản.

Một danh mục tốt giúp người dùng chọn đúng đường đi trước khi bắt đầu. Ví dụ, API đồng bộ, worker xử lý nền và thư viện dùng chung có thể cần các lộ trình khác nhau vì chúng có yêu cầu triển khai, quan sát và vận hành khác nhau.

### 5.2. Bootstrap và template

Template tạo repository, metadata, cấu trúc ứng dụng và cấu hình khởi đầu. Nó nên được kiểm thử để dự án mới có thể cài dependency, chạy test và build một phiên bản mẫu. Những biến đầu vào cần được xác thực và có mô tả rõ.

### 5.3. Workflow và điều phối

Workflow kết nối các bước: tạo repository, đăng ký catalog, cấu hình quyền, yêu cầu tài nguyên, tạo pipeline và cập nhật trạng thái. Nó cần xử lý retry, thao tác lặp an toàn, trạng thái một phần và lỗi tích hợp. Người dùng cần biết bước nào đã xong, bước nào đang chờ và cần làm gì tiếp theo.

### 5.4. Năng lực nền tảng dùng chung

Golden path có thể tích hợp các dịch vụ nền tảng như source control, CI/CD, artifact registry, secrets manager, cloud provisioning, Kubernetes, database, message broker và observability. Lộ trình nên tái sử dụng API hoặc workflow dùng chung để các nhóm nhận được cách hỗ trợ nhất quán.

### 5.5. Guardrails và chính sách

Các tiêu chuẩn bắt buộc cần được kiểm tra ở điểm thích hợp, ví dụ xác thực owner khi tạo dịch vụ, kiểm tra dependency và secret trong CI, kiểm tra quyền và cấu hình khi cấp tài nguyên hoặc triển khai. Các lựa chọn mặc định được khuyến nghị cần được giải thích và có thể điều chỉnh trong phạm vi cho phép.

### 5.6. Hợp đồng vận hành

Golden path cần mô tả trách nhiệm sau khi dịch vụ chạy: ai sở hữu workload, ai vận hành nền tảng, SLO nào được áp dụng, dashboard và runbook nằm ở đâu, cách nhận cảnh báo và cách yêu cầu hỗ trợ. Nếu lộ trình kết thúc ngay sau khi deployment thành công, người dùng vẫn phải tự ghép phần vận hành.

### 5.7. Tài liệu và phản hồi

Tài liệu cần gắn với từng bước và cung cấp hướng xử lý khi lỗi. Phản hồi từ người dùng, tỷ lệ hoàn thành, thời gian chờ và dữ liệu vận hành giúp đội nền tảng biết lộ trình nào cần cải tiến.

## 6. Hợp đồng của một golden path

Golden path nên có một mô tả có thể kiểm tra, để người dùng hiểu điều gì được hỗ trợ và đội nền tảng biết mình phải duy trì những gì.

| Thành phần hợp đồng | Nội dung cần nêu |
|---|---|
| Mục đích | Loại công việc và kết quả mà lộ trình hỗ trợ |
| Đối tượng | Nhóm, loại dịch vụ, runtime hoặc workload phù hợp |
| Điều kiện đầu vào | Quyền, thông tin, phân loại dữ liệu và phụ thuộc cần có |
| Template | Template hoặc cách bootstrap được sử dụng, phiên bản tương thích |
| Các bước | Thứ tự, trạng thái, điểm chờ và điều kiện hoàn thành |
| Năng lực tích hợp | API, workflow, tài nguyên và hệ thống bên ngoài |
| Tiêu chuẩn bắt buộc | Kiểm soát phải đáp ứng và bằng chứng được tạo |
| Mặc định khuyến nghị | Lựa chọn được đề xuất, lý do và cách thay đổi |
| Trách nhiệm | Owner của lộ trình, owner dịch vụ và operator của nền tảng |
| Hỗ trợ | Kênh liên hệ, mức hỗ trợ và giới hạn đã biết |
| Vòng đời | Phiên bản, tương thích, lịch cập nhật và chính sách ngừng hỗ trợ |
| Đo lường | Chỉ số hoàn thành, thời gian, chất lượng và phản hồi |

Ví dụ metadata rút gọn:

```yaml
golden_path:
  id: backend-api
  name: Backend API service
  version: 2.1.0
  audience:
    - product-engineering-teams
  supported_runtimes:
    - node
    - java
  bootstrap_template: backend-service
  outcomes:
    - repository-created
    - service-registered
    - ci-ready
    - staging-deployed
    - observability-connected
  owner: platform-engineering
```

Đây là ví dụ minh họa, không phải schema của một công cụ cụ thể. Trong triển khai thực tế, cần liên kết phiên bản template, workflow, policy và các API được sử dụng để biết một phiên bản golden path phụ thuộc vào những thành phần nào.

## 7. Ví dụ: golden path cho một dịch vụ API

Giả sử một nhóm cần tạo `invoice-api` để xử lý hóa đơn. Nhóm muốn có repository, database staging, pipeline và cách triển khai có thể quan sát.

**Bước 1: Chọn lộ trình.** Tech lead chọn golden path cho backend API. Trang giới thiệu nêu runtime được hỗ trợ, đầu vào cần chuẩn bị, các bước sẽ được tự động hóa và tiêu chuẩn áp dụng.

**Bước 2: Khai báo dịch vụ.** Lập trình viên nhập tên `invoice-api`, nhóm sở hữu `team-finance`, domain và phân loại dữ liệu. Nền tảng xác thực quyền và dữ liệu trước khi tiếp tục.

**Bước 3: Tạo repository bằng template.** Template sinh cấu trúc mã nguồn, README, unit test, metadata và cấu hình runtime. Repository được tạo với quyền nhóm và liên kết tới service ID ổn định.

**Bước 4: Đăng ký catalog.** Workflow tạo hoặc cập nhật bản ghi dịch vụ, liên kết owner, repository, tài liệu và trạng thái vòng đời. Nếu bước catalog lỗi sau khi repository đã tạo, người dùng thấy trạng thái một phần và có thể tiếp tục mà không tạo repository trùng.

**Bước 5: Cấp tài nguyên.** Người dùng yêu cầu database staging theo loại dữ liệu và dung lượng ban đầu. Nền tảng kiểm tra quota, policy, vùng triển khai và quyền; sau đó cấp database, tạo tham chiếu secret và ghi quan hệ vào catalog.

**Bước 6: Kiểm tra và build.** Pipeline chạy lint, test, kiểm tra dependency, quét bảo mật theo chính sách và build artifact. Lỗi trả về mã bước, nguyên nhân và hướng khắc phục.

**Bước 7: Triển khai.** Workflow triển khai artifact lên staging, kiểm tra health endpoint và ghi nhận phiên bản đang chạy. Nếu cần phê duyệt trước production, trạng thái và người chịu trách nhiệm được hiển thị.

**Bước 8: Kết nối vận hành.** Catalog liên kết dashboard, log, trace, cảnh báo và runbook. Nhóm biết ai nhận cảnh báo, cách xử lý sự cố và cách nâng cấp runtime.

Template tạo mã nguồn và cấu hình ban đầu ở bước 3. Golden path bao gồm cả lựa chọn lộ trình, tạo dịch vụ, catalog, provisioning, kiểm tra, triển khai và vận hành. Nhờ đó, nhóm nhận được một kết quả có thể tiếp tục phát triển và duy trì.

## 8. Thiết kế workflow đáng tin cậy

Một golden path thường gọi nhiều hệ thống. Workflow cần xử lý trường hợp một bước thành công còn bước sau thất bại.

```mermaid
flowchart TD
    A[Nhận yêu cầu] --> B[Validate input và quyền]
    B -->|Không hợp lệ| C[Trả lỗi có hướng dẫn]
    B -->|Hợp lệ| D[Tạo service ID và request ID]
    D --> E[Tạo repository]
    E --> F[Đăng ký catalog]
    F --> G[Cấp tài nguyên]
    G --> H[Tạo hoặc kích hoạt pipeline]
    H --> I[Kiểm tra trạng thái]
    I --> J[Trả kết quả và liên kết]
    E -->|Lỗi sau khi tạo một phần| K[Lưu trạng thái và cho phép tiếp tục]
    F -->|Lỗi tích hợp| K
    G -->|Lỗi tích hợp| K
    K --> I
```

Các nguyên tắc quan trọng:

- **Định danh xuyên suốt:** dùng request ID và service ID để liên kết các bước.
- **Idempotency:** gửi lại cùng một yêu cầu không tạo tài nguyên trùng.
- **Trạng thái có thể quan sát:** người dùng biết workflow đang ở bước nào.
- **Retry có kiểm soát:** chỉ thử lại lỗi có thể phục hồi và có giới hạn.
- **Xử lý một phần:** lưu kết quả từng bước và hỗ trợ tiếp tục hoặc hoàn tác theo khả năng.
- **Audit:** ghi lại ai yêu cầu, lựa chọn nào được dùng và thao tác nào đã diễn ra.
- **Quyền tối thiểu:** mỗi tích hợp chỉ có quyền thực hiện các thao tác cần thiết.

Golden path không nên che giấu sự phức tạp bằng một nút bấm nếu người dùng không thể biết kết quả hoặc xử lý lỗi. Tự động hóa tốt giúp giảm thao tác nhưng vẫn cung cấp trạng thái và trách nhiệm rõ ràng.

## 9. Phân biệt tiêu chuẩn bắt buộc và lựa chọn khuyến nghị trong golden path

Golden path thường đóng gói các phương án đã được kiểm chứng, nhưng không phải mọi cấu hình trong lộ trình đều có cùng mức ràng buộc.

| Loại | Ví dụ | Hành vi phù hợp |
|---|---|---|
| Tiêu chuẩn bắt buộc | Owner hợp lệ, không commit secret, kiểm tra bảo mật bắt buộc, quota | Kiểm tra và chặn khi không đạt trong phạm vi áp dụng |
| Mặc định được khuyến nghị | Runtime, cấu trúc thư mục, kích thước tài nguyên khởi đầu, thư viện logging | Điền sẵn, giải thích lợi ích và cho phép thay đổi nếu còn hợp lệ |
| Lựa chọn được hỗ trợ | Runtime hoặc nền tảng triển khai thay thế đã được kiểm thử | Công bố điều kiện tương thích và mức hỗ trợ |
| Ngoài phạm vi hỗ trợ | Công cụ hoặc cách triển khai không được đội nền tảng duy trì | Nêu rõ trách nhiệm tự quản lý và yêu cầu tương thích |

Nếu một lựa chọn được gọi là khuyến nghị nhưng workflow luôn từ chối phương án khác, người dùng sẽ hiểu đó là tiêu chuẩn bắt buộc. Mức ràng buộc phải nhất quán trong portal, template, API, pipeline và tài liệu.

Với trường hợp cần ngoại lệ, lộ trình nên cung cấp cách yêu cầu và xác định ai có quyền chấp nhận rủi ro. Ngoại lệ cần phạm vi, lý do, biện pháp giảm thiểu và thời hạn xem xét.

## 10. Mức độ tùy chỉnh và đường thoát

Không có một lộ trình phù hợp cho mọi workload. Một golden path cần nêu rõ những điểm có thể cấu hình và những ranh giới phải giữ. Nếu người dùng cần thay đổi runtime, database hoặc cách triển khai, họ cần biết lựa chọn đó có được hỗ trợ không và tác động tới vận hành như thế nào.

Có thể phân chia tùy chỉnh thành ba mức:

1. **Tùy chỉnh trong lộ trình:** thay đổi tham số đã được dự liệu, ví dụ runtime trong danh sách hỗ trợ, dung lượng hoặc số replica trong quota.
2. **Mở rộng lộ trình:** thêm một bước hoặc tích hợp riêng nhưng vẫn giữ hợp đồng về metadata, bảo mật và vận hành.
3. **Đi ngoài lộ trình:** tự chọn công nghệ hoặc workflow khác; nhóm phát triển chịu trách nhiệm cho phần nằm ngoài phạm vi hỗ trợ, đồng thời vẫn tuân thủ các tiêu chuẩn bắt buộc của tổ chức.

Đường thoát (escape hatch) cần có chủ đích. Nó không phải cách bỏ qua bảo mật hoặc chính sách; nó là cơ chế cho phép nhóm giải quyết nhu cầu đặc thù mà không ép mọi workload vào một khuôn duy nhất. Đội nền tảng nên thu thập lý do người dùng đi ngoài lộ trình. Nếu nhiều nhóm cần cùng một thay đổi, đó có thể là tín hiệu để mở rộng golden path.

## 11. Quản trị và vòng đời golden path

Golden path là sản phẩm nội bộ nên cần owner, phiên bản, tài liệu, kênh hỗ trợ và lịch cải tiến. Một lộ trình có thể trở nên lỗi thời khi runtime hết hỗ trợ, API nền tảng thay đổi, chính sách mới được áp dụng hoặc người dùng có nhu cầu khác.

Vòng đời có thể gồm:

- **Đề xuất:** xác định nhóm người dùng, công việc lặp lại và vấn đề cần giải quyết.
- **Thiết kế:** mô tả luồng, template, API, policy, trách nhiệm và tiêu chí thành công.
- **Thử nghiệm:** chạy với một số nhóm đại diện, thu thập lỗi và phản hồi.
- **Phát hành:** công bố phiên bản, điều kiện hỗ trợ và hướng dẫn bắt đầu.
- **Vận hành:** theo dõi tỷ lệ hoàn thành, lỗi tích hợp, độ mới của thành phần và nhu cầu hỗ trợ.
- **Cải tiến:** cập nhật template, workflow, tài liệu và năng lực tích hợp.
- **Ngừng hỗ trợ:** thông báo lộ trình thay thế, thời hạn và cách xử lý dịch vụ đang sử dụng phiên bản cũ.

### 11.1. Quản lý phiên bản và tương thích

Golden path có thể phụ thuộc nhiều phiên bản thành phần: template, workflow, action CI, API provisioning, policy bundle và schema catalog. Nên ghi nhận tổ hợp phiên bản đã được kiểm thử. Khi một thành phần thay đổi, cần đánh giá ảnh hưởng tới lộ trình và dịch vụ đã tạo.

Một lần cập nhật golden path không nên âm thầm sửa repository của mọi dịch vụ cũ. Thay đổi đối với dự án đã tạo cần có migration hoặc quy trình nâng cấp riêng, có kiểm tra và hướng dẫn. Các dự án mới có thể sử dụng phiên bản mới theo chính sách phát hành.

### 11.2. Chủ sở hữu và hỗ trợ

Mỗi golden path cần một nhóm chịu trách nhiệm về trải nghiệm và tích hợp. Nhóm này phối hợp với owner của template, service catalog, bảo mật, CI/CD, provisioning và observability. Người dùng cần biết nơi báo lỗi và phần nào do đội nền tảng hỗ trợ, phần nào do nhóm dịch vụ tự quản lý.

## 12. Đo lường hiệu quả của template và golden path

Vì hai thành phần giải quyết phạm vi khác nhau, chỉ số đo cũng cần khác nhau.

| Nhóm chỉ số | Template | Golden path |
|---|---|---|
| Tốc độ | Thời gian tạo repository | Thời gian từ lúc bắt đầu đến khi đạt kết quả hữu ích, ví dụ staging-ready |
| Hoàn thành | Tỷ lệ tạo template thành công | Tỷ lệ hoàn tất toàn bộ lộ trình hoặc từng chặng |
| Chất lượng | Tỷ lệ repository mới build và test thành công | Tỷ lệ triển khai thành công, kiểm soát đạt và dịch vụ có telemetry |
| Sử dụng | Số lượt tạo theo template và phiên bản | Tỷ lệ dịch vụ phù hợp sử dụng lộ trình và mức độ quay lại dùng |
| Hỗ trợ | Số lỗi hoặc câu hỏi liên quan đến skeleton | Số lần can thiệp thủ công, điểm workflow thất bại và ticket theo từng bước |
| Trải nghiệm | Mức dễ hiểu của đầu vào và tài liệu khởi tạo | Nỗ lực người dùng, thời gian chờ và mức độ tự chủ xuyên suốt |

Một số chỉ số cụ thể cho golden path:

- **Time to first successful deployment:** thời gian từ khi bắt đầu tạo dịch vụ đến khi phiên bản đầu tiên triển khai thành công trong môi trường mục tiêu đã định nghĩa.
- **Path completion rate:** tỷ lệ yêu cầu hoàn thành các bước bắt buộc của lộ trình.
- **Manual intervention rate:** tỷ lệ yêu cầu cần đội nền tảng xử lý thủ công ngoài workflow.
- **Failure rate by step:** tỷ lệ lỗi tại từng bước như tạo repository, catalog, provisioning hoặc deployment.
- **Adoption by eligible services:** tỷ lệ dịch vụ thuộc phạm vi phù hợp đã sử dụng lộ trình.
- **Developer effort:** phản hồi về mức độ dễ hoàn thành và các thao tác người dùng vẫn phải tự làm.

Không nên chỉ tối ưu lượt sử dụng hoặc thời gian hoàn thành. Một golden path được dùng nhiều nhưng thường tạo dịch vụ không có owner, thiếu quan sát hoặc vượt chính sách thì chưa đạt mục tiêu. Cần kết hợp chỉ số trải nghiệm với các chỉ số bảo vệ về bảo mật, độ tin cậy, chi phí và chất lượng vận hành.

## 13. Những sai lầm thường gặp

**Gọi template là golden path.** Một bộ khung repository không bao phủ provisioning, deployment và vận hành. Hãy mô tả rõ phạm vi của từng thành phần.

**Golden path chỉ là tài liệu hướng dẫn.** Tài liệu giúp người dùng hiểu việc cần làm nhưng không tự kết nối các API, quyền, tài nguyên và workflow. Lộ trình cần có khả năng thực hiện hoặc tích hợp với năng lực nền tảng.

**Tự động hóa nhưng không có trạng thái.** Người dùng bấm nút và không biết bước nào đang chạy hoặc thất bại. Workflow cần trả trạng thái, mã yêu cầu và cách tiếp tục.

**Một lộ trình cho mọi loại workload.** API, worker, frontend, thư viện và job định kỳ có yêu cầu khác nhau. Hãy thiết kế theo nhóm công việc có điểm chung thực tế.

**Khóa mọi lựa chọn.** Một lộ trình quá cứng tạo ra nhiều yêu cầu ngoại lệ và thúc đẩy nhóm đi đường riêng. Hãy phân biệt tiêu chuẩn bắt buộc với mặc định khuyến nghị.

**Không duy trì sau phát hành.** Runtime, policy và API thay đổi nhưng golden path không được cập nhật. Cần owner, phiên bản, kiểm thử và lịch rà soát.

**Không hỗ trợ dịch vụ đã tạo.** Lộ trình mới hoạt động tốt nhưng repository cũ không có cách nâng cấp. Cần hướng dẫn migration và cơ chế tương thích.

**Đo số lượt tạo thay vì kết quả.** Tạo repository không đồng nghĩa dịch vụ chạy được. Đo đến kết quả mà người dùng cần, chẳng hạn triển khai staging và có dashboard vận hành.

## 14. Lộ trình xây dựng golden path

Một đội nền tảng có thể bắt đầu bằng một loại dịch vụ phổ biến và mở rộng dựa trên bằng chứng.

1. **Chọn công việc có giá trị:** tìm một loại dịch vụ được tạo thường xuyên và có nhiều bước lặp lại hoặc điểm chờ.
2. **Khảo sát hành trình hiện tại:** ghi lại thao tác, hệ thống, thời gian chờ, lỗi và yêu cầu hỗ trợ.
3. **Định nghĩa kết quả:** xác định khi nào người dùng có thể xem là hoàn thành, ví dụ repository chạy test và triển khai được lên staging.
4. **Xác định guardrails:** phân loại tiêu chuẩn bắt buộc, mặc định khuyến nghị và lựa chọn được hỗ trợ.
5. **Tích hợp template:** tạo skeleton tối thiểu có thể chạy và kiểm thử.
6. **Kết nối năng lực nền tảng:** service catalog, provisioning, CI/CD, secrets, deployment và observability.
7. **Thiết kế trạng thái và lỗi:** hỗ trợ idempotency, retry, partial failure và hướng dẫn khắc phục.
8. **Thử nghiệm với người dùng:** quan sát người mới và người có kinh nghiệm hoàn thành tác vụ thực tế.
9. **Phát hành và đo lường:** theo dõi adoption, completion, time to outcome, lỗi và phản hồi.
10. **Cải tiến hoặc mở rộng:** điều chỉnh lộ trình hoặc tạo golden path khác khi nhu cầu khác biệt đáng kể.

Không cần xây dựng tất cả năng lực cùng lúc. Có thể bắt đầu với repository, catalog và pipeline, sau đó thêm provisioning và vận hành. Mỗi giai đoạn cần có kết quả người dùng có thể kiểm chứng.

## 15. Danh sách kiểm tra

### Đối với template

- [ ] Mục đích và loại dự án phù hợp được mô tả rõ.
- [ ] Đầu vào có kiểu, giá trị mặc định và quy tắc xác thực.
- [ ] Repository tạo ra có cấu trúc, README và metadata cần thiết.
- [ ] Dự án mẫu có thể cài dependency, chạy test và build.
- [ ] Template có owner, phiên bản và lịch cập nhật.

### Đối với golden path

- [ ] Đối tượng sử dụng, điều kiện và kết quả mong đợi được công bố.
- [ ] Các bước từ khởi tạo đến triển khai và vận hành được mô tả.
- [ ] Template được tích hợp ở đúng bước và có phiên bản tương thích.
- [ ] Workflow kết nối catalog, provisioning, CI/CD và observability khi cần.
- [ ] Tiêu chuẩn bắt buộc và mặc định khuyến nghị được phân biệt.
- [ ] Quyền, trạng thái, lỗi và thao tác thử lại được xử lý rõ.
- [ ] Có owner, kênh hỗ trợ và giới hạn trách nhiệm.
- [ ] Có versioning, migration và chính sách ngừng hỗ trợ.
- [ ] Có chỉ số đo kết quả và trải nghiệm người dùng.

## 16. Bài tập áp dụng

Chọn một loại dịch vụ phổ biến trong tổ chức, ví dụ backend API. Hãy thiết kế một template tạo repository và một golden path bao quanh nó. Liệt kê những tệp template cần tạo, các bước sau khi repository được tạo, API hoặc dịch vụ nền tảng cần tích hợp, tiêu chuẩn bắt buộc và lựa chọn mặc định.

Sau đó mô tả điều gì xảy ra khi provisioning thành công nhưng đăng ký catalog thất bại, hoặc khi nhóm muốn thay runtime mặc định. Xác định trạng thái người dùng nhìn thấy, cách tiếp tục workflow và điều kiện để lựa chọn thay thế vẫn được hỗ trợ. Cuối cùng, chọn một chỉ số cho template và hai chỉ số cho golden path để đo xem người dùng có đạt được kết quả mong muốn hay không.

## Kết luận

Template tạo mã ban đầu cung cấp repository, cấu trúc và cấu hình để một dự án bắt đầu. Golden path kết nối template với các năng lực, workflow, chính sách và hoạt động vận hành cần thiết để nhóm phát triển hoàn thành công việc xuyên suốt vòng đời dịch vụ. Khi xác định đúng phạm vi, trách nhiệm, khả năng tùy chỉnh và cách đo lường, IDP có thể cung cấp một lộ trình được hỗ trợ thực sự, giúp lập trình viên bắt đầu nhanh và đưa dịch vụ vào vận hành với kết quả có thể dự đoán.
