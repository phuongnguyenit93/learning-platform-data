# Vai trò của nhóm nền tảng, nhóm ứng dụng và người quản trị trong Backstage

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của **nhóm nền tảng (platform team)**, **nhóm ứng dụng (application team)** và **người quản trị (administrator)** khi tổ chức sử dụng Backstage.
- Xác định ai tạo và vận hành portal, ai sở hữu thông tin của một dịch vụ, ai quyết định chính sách danh tính và quyền truy cập.
- Áp dụng cách phân công trách nhiệm vào **Software Catalog**, **Software Templates**, **TechDocs**, plugin và các tích hợp DevOps.
- Thiết kế quy trình tự phục vụ có điểm kiểm soát rõ ràng, tránh tình trạng portal trở thành một danh sách dịch vụ lỗi thời hoặc một công cụ chỉ nhóm nền tảng mới sử dụng được.

## 1. Ba vai trò trong một cổng thông tin lập trình viên

**Backstage** là nền tảng mã nguồn mở để xây dựng cổng thông tin dành cho lập trình viên (*developer portal*). Một triển khai Backstage có thể tập hợp danh mục phần mềm (**Software Catalog**), các quy trình tạo dự án qua **Software Templates**, tài liệu kỹ thuật qua **TechDocs** và các plugin kết nối công cụ DevOps. Mục tiêu là giúp đội phát triển tìm thông tin, khởi tạo thành phần mới và thực hiện các tác vụ thường gặp từ một trải nghiệm thống nhất.

Backstage cung cấp nền tảng kỹ thuật; việc portal thực sự hữu ích phụ thuộc vào cách tổ chức chia quyền quyết định và trách nhiệm duy trì dữ liệu. Có thể nhìn hệ sinh thái qua ba câu hỏi:

| Vai trò | Câu hỏi họ chịu trách nhiệm chính | Kết quả kỳ vọng |
| --- | --- | --- |
| **Nhóm nền tảng** | Làm thế nào để mọi nhóm phát triển có một con đường tự phục vụ thuận tiện, đáng tin cậy? | Portal, plugin, mẫu khởi tạo và tích hợp được duy trì như một sản phẩm nội bộ. |
| **Nhóm ứng dụng** | Dịch vụ của chúng tôi là gì, ai sở hữu và làm thế nào để phát triển/vận hành nó? | Mã nguồn, metadata, tài liệu và vòng đời dịch vụ chính xác. |
| **Người quản trị** | Ai được truy cập, được thực hiện hành động nào và những quy định nào phải được áp dụng? | Danh tính, phân quyền, cấu hình quản trị và cơ chế kiểm soát phù hợp. |

Đây là **các vai trò chức năng**, không bắt buộc tương ứng với ba phòng ban độc lập. Một tổ chức nhỏ có thể để cùng một nhóm đảm nhiệm nhiều vai trò, nhưng vẫn cần xác định người chịu trách nhiệm cuối cùng cho từng quyết định.

```mermaid
flowchart TB
    AD[Người quản trị\nDanh tính, quyền, chính sách]
    PL[Nhóm nền tảng\nPortal, templates, plugin, tích hợp]
    AP[Nhóm ứng dụng\nDịch vụ, metadata, TechDocs]
    BS[(Backstage developer portal)]
    TO[Kho mã nguồn, CI/CD, cloud, monitoring]

    AD -->|Thiết lập quy tắc và quyền| BS
    PL -->|Xây dựng và vận hành| BS
    AP -->|Đăng ký, cập nhật, sử dụng| BS
    BS <-->|Plugin và tích hợp| TO
    AP -->|Phát triển và vận hành dịch vụ| TO
```

Trong sơ đồ, Backstage là **điểm truy cập và điều phối thông tin**. Các hệ thống như Git, CI/CD, hệ thống giám sát hoặc nền tảng triển khai vẫn có cơ chế phân quyền và vòng đời riêng. Một hành động hiển thị trên Backstage không mặc nhiên được phép thực hiện ở hệ thống bên ngoài.

## 2. Nhóm nền tảng: cung cấp Backstage như một sản phẩm nội bộ

Nhóm nền tảng thiết kế và vận hành môi trường chung để các nhóm ứng dụng có thể tự phục vụ. Họ là bên xây dựng trải nghiệm của Backstage, đồng thời là khách hàng của phản hồi từ lập trình viên.

### 2.1. Trách nhiệm chính

**Thiết kế và vận hành portal**

- Khởi tạo ứng dụng Backstage, cấu hình frontend/backend, môi trường triển khai, sao lưu, giám sát, logging và quá trình nâng cấp.
- Thiết lập các tích hợp được tổ chức sử dụng: kho mã nguồn, CI/CD, hệ thống issue, hạ tầng đám mây, monitoring, dịch vụ danh tính và tài liệu.
- Bảo đảm đường dẫn, plugin, tính sẵn sàng và hiệu năng đáp ứng nhu cầu nội bộ.

**Xây dựng “con đường chuẩn” (*golden path*)**

- Phát triển, kiểm thử và duy trì **Software Templates** để tạo repository, cấu trúc dự án, pipeline, tệp khai báo Catalog và tài liệu ban đầu.
- Đóng gói các thực hành đã được tổ chức chấp thuận, chẳng hạn kiểm tra mã, quy trình review, quy ước logging hay cách tích hợp observability.
- Làm cho luồng khởi tạo dễ dùng và có khả năng phản hồi lỗi; hạn chế buộc nhóm ứng dụng phải hiểu toàn bộ hạ tầng bên dưới.

**Xây dựng và quản lý phần mở rộng**

- Đánh giá và phát triển plugin hoặc các thành phần tùy biến có nhu cầu sử dụng rộng.
- Quản lý tương thích khi nâng cấp Backstage hoặc tích hợp; kiểm tra phạm vi dữ liệu và quyền cần thiết của plugin.
- Tạo cơ chế hỗ trợ, hướng dẫn sử dụng và kênh thu thập phản hồi.

**Định nghĩa hợp đồng kỹ thuật cho Catalog và TechDocs**

- Công bố các quy ước như cách đặt tên entity, namespace, giá trị `spec.type`, vòng đời, cách dẫn tới repository và tài liệu.
- Thiết lập phương thức nhập Catalog (ví dụ đăng ký vị trí tệp YAML trong Git hoặc qua cơ chế đồng bộ phù hợp).
- Cung cấp hạ tầng xây dựng, lưu trữ và hiển thị TechDocs; hướng dẫn nhóm ứng dụng viết và phát hành tài liệu.

Nhóm nền tảng **không nên tự nhận là chủ sở hữu nghiệp vụ của mọi dịch vụ** chỉ vì họ vận hành Backstage. Họ sở hữu khả năng dùng chung; từng nhóm ứng dụng chịu trách nhiệm về thành phần phần mềm của mình.

### 2.2. Sản phẩm bàn giao và cách đánh giá

Một số sản phẩm đầu ra là portal chạy ổn định, bộ template có phiên bản, tài liệu hướng dẫn tích hợp, plugin được hỗ trợ, cơ chế quan sát và quy trình hỗ trợ sự cố. Đánh giá nhóm nền tảng có thể dựa trên tỷ lệ dịch vụ được đưa vào Catalog, thời gian tạo dịch vụ mới, mức sử dụng template, mức hài lòng của người dùng và độ tin cậy của portal. Các chỉ số này chỉ có ý nghĩa khi đồng thời xét chất lượng metadata và trải nghiệm thực tế.

## 3. Nhóm ứng dụng: sở hữu sản phẩm và sự chính xác của Catalog

Nhóm ứng dụng trực tiếp phát triển, triển khai và vận hành các thành phần phần mềm. Họ sử dụng Backstage để khám phá hệ thống, bắt đầu dự án, xem tài liệu, theo dõi kết quả tích hợp và thực hiện những thao tác được cấp quyền.

### 3.1. Trách nhiệm chính

**Duy trì metadata của thành phần mình sở hữu**

- Thêm hoặc cập nhật mô tả dịch vụ, loại thành phần, vòng đời, nhóm sở hữu, hệ thống liên quan và API phụ thuộc khi có thay đổi.
- Bảo đảm đường dẫn tới mã nguồn, API, dashboard, tài liệu hoặc runbook hợp lệ.
- Chủ động điều chỉnh `spec.owner` khi chuyển giao trách nhiệm giữa các nhóm.
- Phản hồi các kiểm tra chất lượng Catalog, chẳng hạn entity thiếu chủ sở hữu hoặc thông tin ngừng phát triển đã lỗi thời.

**Duy trì tài liệu kỹ thuật**

- Viết TechDocs về kiến trúc, chạy dự án tại máy phát triển, quy trình triển khai, xử lý sự cố, yêu cầu vận hành và các quyết định quan trọng.
- Review tài liệu cùng với thay đổi mã nguồn hoặc cấu hình liên quan.
- Thông báo các điều kiện tiên quyết và rủi ro mà người dùng dịch vụ cần biết.

**Sử dụng luồng tự phục vụ có trách nhiệm**

- Chọn Software Template phù hợp và cung cấp đầu vào đúng, như tên hệ thống, repository, nhóm sở hữu và thông số môi trường.
- Kiểm tra kết quả được sinh ra thay vì giả định mọi thành phần do template tạo đều sẵn sàng cho production.
- Tuân thủ chính sách review, CI/CD, quyền triển khai, bảo mật và vòng đời dịch vụ đã được tổ chức thống nhất.

**Đóng góp ngược cho nền tảng**

- Báo lỗi template, plugin hoặc tích hợp, đưa ví dụ tái hiện và đề xuất nhu cầu mới.
- Có thể đóng góp mã cho plugin/template theo quy trình review của nhóm nền tảng.

### 3.2. Ví dụ: nhóm Orders đăng ký một dịch vụ

Giả sử tổ chức có nhóm `team-orders` sở hữu dịch vụ `orders-api`. Dữ liệu dưới đây minh họa hai entity trong **Software Catalog**: một `Group` mô tả nhóm và một `Component` mô tả dịch vụ.

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-orders
  description: Nhóm phát triển và vận hành nghiệp vụ đơn hàng
spec:
  type: team
  children: []
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API quản lý đơn hàng
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: ordering
```

Ở đây:

- `kind: Group` mô tả nhóm phát triển; tùy cách tổ chức đồng bộ danh tính, `Group` có thể được quản lý thông qua nguồn tổ chức hoặc cấu hình Catalog khác. **Không tạo bản khai báo trùng lặp** nếu nhóm đã được đồng bộ từ nguồn chính.
- `kind: Component` biểu diễn một thành phần phần mềm. `spec.owner` trỏ tới nhóm chịu trách nhiệm; cú pháp `group:default/team-orders` chỉ rõ loại entity và namespace.
- `spec.lifecycle: production` mô tả trạng thái vòng đời được khai báo trong Catalog, **không** phải bằng chứng hệ thống đang được triển khai hoặc khỏe mạnh.
- `spec.system: ordering` biểu thị hệ thống chứa dịch vụ; trong triển khai thực tế cần có entity `System` tương ứng nếu tổ chức muốn sử dụng quan hệ này đầy đủ.
- `backstage.io/techdocs-ref: dir:.` chỉ vị trí nguồn tài liệu tương đối với tệp mô tả entity. TechDocs còn cần cấu hình build/publish và file tài liệu phù hợp để hiển thị.

Ví dụ trên trình bày cấu trúc metadata; việc đưa entity vào Catalog vẫn cần một phương thức đăng ký/đồng bộ được nhóm nền tảng cấu hình. Nhóm ứng dụng phải cập nhật nguồn dữ liệu khi tên nhóm, hệ thống hay trạng thái dịch vụ thay đổi.

**Phân biệt quan trọng:** `spec.owner` cho biết *ai chịu trách nhiệm đối với entity*; nó **không tự động cấp quyền sửa repository, chạy pipeline hoặc triển khai production**. Các quyền đó được quyết định bởi chính sách Backstage, các plugin/tích hợp và hệ thống đích.

## 4. Người quản trị: danh tính, quyền và quy tắc vận hành

Người quản trị là vai trò chịu trách nhiệm về **quy tắc truy cập và quản trị tổ chức** đối với portal. Trong một số doanh nghiệp, vai trò này thuộc IAM/Security, IT Operations hoặc một nhóm quản trị Backstage riêng; nhóm nền tảng có thể trực tiếp thực thi cấu hình theo chính sách do người có thẩm quyền phê duyệt.

### 4.1. Trách nhiệm chính

**Danh tính và nhóm người dùng**

- Quyết định phương thức đăng nhập (ví dụ nhà cung cấp danh tính doanh nghiệp phù hợp) và quy trình cấp/ngừng quyền truy cập.
- Xác định nguồn dữ liệu chuẩn cho người dùng, nhóm và quan hệ thành viên; thiết lập quy trình xử lý khi nhân viên chuyển nhóm hoặc rời tổ chức.
- Phối hợp nhóm nền tảng cấu hình tích hợp đăng nhập và cơ chế đồng bộ thực tế.

**Phân quyền cho hành động và dữ liệu**

- Xác định vai trò nào được xem thông tin, đăng ký/sửa vị trí Catalog, thực thi template, xem dữ liệu nhạy cảm hoặc dùng các hành động quản trị.
- Xem xét chính sách cấp quyền theo nguyên tắc đặc quyền tối thiểu; kiểm soát các thao tác có tác động lớn như tạo repository, cấu hình hạ tầng hoặc thực thi hành động triển khai.
- Bảo đảm quyền cấp trong Backstage tương thích với quyền ở Git, cloud, CI/CD và các hệ thống tích hợp.

**Quản trị và kiểm soát thay đổi**

- Phê duyệt hoặc ủy quyền phê duyệt các quy tắc tổ chức: chuẩn phân loại Catalog, yêu cầu về owner, quy trình chuyển giao dịch vụ và điều kiện cho phép xuất bản template/plugin.
- Theo dõi việc áp dụng chính sách, phối hợp xử lý sự cố truy cập, bảo mật hoặc dữ liệu không còn hợp lệ.
- Quy định cách xử lý secret, credential, nhật ký kiểm toán và thời gian lưu dữ liệu theo yêu cầu nội bộ.

### 4.2. Ba khái niệm dễ bị nhầm lẫn

| Khái niệm | Nó trả lời câu hỏi gì? | Ví dụ |
| --- | --- | --- |
| **Authentication (xác thực)** | Người đăng nhập là ai? | Người dùng đăng nhập thông qua nhà cung cấp danh tính của tổ chức. |
| **Ownership (sở hữu)** | Nhóm nào chịu trách nhiệm về entity? | `orders-api` có `spec.owner: group:default/team-orders`. |
| **Authorization (cấp quyền)** | Danh tính này được phép thực hiện hành động nào? | Người dùng có được phép thực thi template tạo repository hay không. |

Không thể suy ra quyền quản trị chỉ từ tên `Group` có chữ `admin` hoặc từ `spec.owner`. Backstage có cơ chế permission để ứng dụng và plugin có thể thực thi chính sách, nhưng **quyền cụ thể phụ thuộc cấu hình triển khai, chính sách và phần tích hợp**; không nên giả định Backstage tự có sẵn một bộ vai trò RBAC đáp ứng mọi tổ chức. Việc ẩn nút trên giao diện cũng không thay cho kiểm tra quyền ở backend và ở hệ thống đích.

## 5. Bảng phân chia trách nhiệm theo các năng lực của Backstage

Có thể dùng ma trận **RACI** để làm rõ người thực hiện và người chịu trách nhiệm cuối cùng:

- **R — Responsible:** người trực tiếp thực hiện.
- **A — Accountable:** người chịu trách nhiệm cuối cùng và quyết định/phê duyệt; mỗi công việc nên có một bên A rõ ràng.
- **C — Consulted:** bên cần được hỏi ý kiến.
- **I — Informed:** bên cần được thông báo.

Ma trận dưới đây là **mẫu tham khảo để thảo luận**, không phải một cấu hình hay quy tắc mặc định do Backstage bắt buộc. Nếu tổ chức có bộ phận Security/IAM riêng, có thể chuyển vai trò A tương ứng cho bộ phận đó.

| Công việc | Nhóm nền tảng | Nhóm ứng dụng | Người quản trị |
| --- | :---: | :---: | :---: |
| Thiết kế và vận hành ứng dụng Backstage | **A/R** | I | C |
| Xây dựng, nâng cấp plugin và tích hợp DevOps | **A/R** | C | C |
| Thiết kế và bảo trì Software Templates | **A/R** | C | C |
| Tạo dịch vụ từ template và phát triển mã nguồn | C | **A/R** | I |
| Khai báo, cập nhật metadata và `spec.owner` của dịch vụ | C | **A/R** | I |
| Viết và cập nhật nội dung TechDocs của dịch vụ | C | **A/R** | I |
| Vận hành hạ tầng xuất bản/hiển thị TechDocs | **A/R** | C | I |
| Xác lập chính sách danh tính, cấp quyền và kiểm soát quản trị | R | C | **A** |
| Định nghĩa quy ước tổ chức đối với nhóm và ownership | R | C | **A** |
| Kiểm tra tuân thủ metadata trên toàn tổ chức | R | R | **A** |

Hai điểm cần làm rõ khi áp dụng bảng:

1. **Một dịch vụ có owner không có nghĩa là nhóm sở hữu có thể tự cấp mọi quyền.** Nhóm ứng dụng được quyền thay đổi theo phạm vi được cấp; người quản trị đặt giới hạn, nhóm nền tảng triển khai cơ chế thực thi.
2. **Platform cung cấp khả năng, nhóm ứng dụng sở hữu nội dung.** Ví dụ platform làm cho TechDocs hoạt động; nhóm ứng dụng chịu trách nhiệm hướng dẫn triển khai và runbook của chính `orders-api`.

## 6. Cách ba vai trò phối hợp trong vòng đời dịch vụ

Xét luồng đưa một dịch vụ mới lên portal và duy trì nó từ lúc bắt đầu đến khi ngừng hoạt động.

```mermaid
sequenceDiagram
    participant A as Quản trị
    participant P as Nhóm nền tảng
    participant D as Nhóm ứng dụng
    participant B as Backstage
    participant E as Git / CI-CD / Hệ thống đích

    A->>P: Thống nhất quy tắc identity, owner, quyền
    P->>B: Cung cấp template, Catalog, TechDocs, plugin
    D->>B: Chọn Software Template và nhập thông tin
    B->>E: Gọi hành động tạo dự án theo quyền được cấu hình
    E-->>D: Repository và pipeline mới
    D->>E: Review mã nguồn, metadata, tài liệu
    E-->>B: Catalog/TechDocs nhận bản cập nhật qua tích hợp
    D->>B: Tra cứu entity, tài liệu, liên kết vận hành
    A->>P: Đánh giá quyền và chính sách theo chu kỳ
```

### Bước 1 — Thiết lập quy tắc và nền tảng

Người quản trị xác định cách đăng nhập, cơ chế cấp quyền, nhóm được phép tạo dịch vụ và điều kiện bắt buộc khi khai báo owner. Nhóm nền tảng hiện thực các điều kiện tương ứng trong Backstage, thiết lập plugin và chuẩn bị template có thể dùng lại. Nhóm ứng dụng được hướng dẫn cách cung cấp dữ liệu đầu vào.

### Bước 2 — Khởi tạo dịch vụ

Nhóm ứng dụng chọn template, ví dụ một template dành cho ứng dụng Spring Boot. Template có thể tạo repository, tệp `catalog-info.yaml`, bộ khung tài liệu và pipeline CI. Các hành động thực tế phụ thuộc vào template và quyền tích hợp được cấu hình; **không phải mọi template đều mặc nhiên tạo các tài nguyên này**. Nhóm ứng dụng chịu trách nhiệm review kết quả, thiết lập biến môi trường và đưa mã nguồn qua quy trình kiểm thử trước khi triển khai.

### Bước 3 — Đăng ký Catalog và phát hành tài liệu

Nhóm ứng dụng kiểm tra entity mới có đúng `kind`, `metadata.name`, `spec.owner` và các quan hệ hay không; bổ sung tài liệu vận hành. Nhóm nền tảng bảo đảm cơ chế đăng ký hoặc đồng bộ nhận được tệp nguồn, đồng thời duy trì hệ thống TechDocs. Nếu Catalog thiếu entity hoặc quan hệ không khớp, nhóm ứng dụng và nhóm nền tảng phân tích theo ranh giới dữ liệu nguồn và cơ chế ingest.

### Bước 4 — Vận hành và thay đổi

Khi dịch vụ thay đổi API, người phụ trách hoặc trạng thái vòng đời, nhóm ứng dụng sửa metadata và tài liệu cùng nhịp phát hành. Nhóm nền tảng duy trì tích hợp theo dõi CI/CD, giám sát và các đường dẫn vận hành. Người quản trị kiểm tra quyền truy cập khi có thay đổi về nhân sự, môi trường hay chính sách.

### Bước 5 — Chuyển giao hoặc ngừng hoạt động

Nếu `orders-api` được chuyển sang nhóm khác, cần đồng thời xác nhận nhóm tiếp nhận, cập nhật `spec.owner`, bàn giao runbook và thay đổi quyền ở repository, CI/CD, cloud theo quy trình của tổ chức. Khi ngừng dịch vụ, nhóm ứng dụng cập nhật trạng thái phù hợp và xử lý dữ liệu liên quan; quản trị viên phối hợp thu hồi quyền không còn cần thiết. **Đổi giá trị `lifecycle` trong Catalog tự nó không tắt deployment hoặc thu hồi credential.**

## 7. Tình huống thực hành: ai xử lý khi portal có vấn đề?

Giả sử `orders-api` đã có trang Catalog nhưng tài liệu không hiển thị, tên owner cũ và nút chạy template bị từ chối quyền. Cả ba vấn đề xuất hiện trong cùng một portal nhưng cần phân công khác nhau.

| Hiện tượng | Bên xử lý chính | Cách xác minh và phối hợp |
| --- | --- | --- |
| `spec.owner` vẫn trỏ tới nhóm cũ | **Nhóm ứng dụng** | Sửa metadata tại nguồn; phối hợp quản trị để xác nhận nhóm tiếp nhận và cập nhật quyền thực ở các hệ thống liên quan. |
| TechDocs của một dịch vụ thiếu file `mkdocs.yml` hoặc nội dung | **Nhóm ứng dụng** | Bổ sung nguồn tài liệu; nhờ platform hỗ trợ nếu chưa rõ chuẩn cấu trúc. |
| Nhiều dịch vụ đều lỗi build/publish TechDocs | **Nhóm nền tảng** | Kiểm tra pipeline tạo tài liệu, cấu hình TechDocs, nơi lưu trữ và plugin. |
| Template báo lỗi khi gọi API hệ thống bên ngoài | **Nhóm nền tảng** | Kiểm tra template, action, tích hợp, giới hạn quyền của credential; tham vấn quản trị nếu chính sách cấp quyền cần thay đổi. |
| Người dùng đủ điều kiện nhưng bị từ chối thực thi template | **Người quản trị** (quyết định chính sách), **nhóm nền tảng** (điều tra kỹ thuật) | Đối chiếu danh tính, nhóm, quy tắc permission và quyền hệ thống đích; tránh cấp quyền rộng chỉ để vượt lỗi. |
| Repository của dịch vụ không có pipeline phù hợp | **Nhóm ứng dụng**; **nhóm nền tảng** nếu template sinh cấu hình lỗi chung | Phân biệt cấu hình riêng của dự án với lỗi xuất hiện trên mọi dự án tạo từ cùng template. |

Không nhất thiết mọi sự cố đều do một nhóm giải quyết độc lập. Điểm quan trọng là **xác định bên sở hữu dữ liệu, bên sở hữu cơ chế và bên có thẩm quyền thay đổi chính sách** trước khi sửa.

## 8. Nguyên tắc thiết kế quy trình tự phục vụ an toàn

### 8.1. Ownership cần có khả năng kiểm chứng

Mỗi thành phần quan trọng nên có nhóm chịu trách nhiệm rõ ràng, đầu mối hỗ trợ và quy trình chuyển giao. Nhóm nền tảng có thể cung cấp báo cáo entity thiếu owner hoặc owner không tồn tại. Nhóm ứng dụng xử lý dữ liệu nguồn; quản trị viên quy định cách giải quyết khi không tìm được nhóm sở hữu.

Catalog là **bản mô tả do tổ chức quản lý**, có thể trễ hơn hệ thống thực tế. Metadata cần được cập nhật và kiểm tra định kỳ; việc hiển thị trên portal không tự chứng minh rằng dịch vụ còn được duy trì.

### 8.2. Tự phục vụ phải đi cùng ranh giới quyền rõ ràng

Software Templates giúp người dùng không cần gửi yêu cầu thủ công cho từng dự án. Tuy nhiên, action có thể tác động tới repository, tài nguyên cloud hoặc pipeline. Vì vậy cần xác định ai được thực thi từng loại hành động, credential dùng phạm vi nào và hệ thống đích kiểm tra quyền ra sao. Giao diện Backstage, backend permission và quyền API của hệ thống đích phải phối hợp thống nhất.

Không đưa token, mật khẩu hoặc secret vào `catalog-info.yaml`, TechDocs hay ví dụ dùng chung. Các giá trị nhạy cảm cần được quản lý bằng cơ chế secret phù hợp và được cấu hình tại môi trường thực thi tương ứng.

### 8.3. Chuẩn hóa mà vẫn cho phép mở rộng

Template chung nên thể hiện các yêu cầu lặp lại được nhiều nhóm chấp nhận; không nên ép mọi đội vào một kiến trúc không phù hợp. Nhóm nền tảng công bố điểm mở rộng, phiên bản template và quy trình đề xuất thay đổi. Nhóm ứng dụng cung cấp phản hồi có thể kiểm chứng; người quản trị tham gia khi thay đổi ảnh hưởng chính sách hoặc quyền.

### 8.4. Quy trình thay đổi phải có nguồn sự thật

Các tệp catalog và TechDocs thường nên được version control cùng mã nguồn hoặc một repository quản lý tập trung, tùy kiến trúc tổ chức. Mọi thay đổi quan trọng nên có lịch sử, review và người chịu trách nhiệm. Nếu dữ liệu nhóm được đồng bộ từ nhà cung cấp danh tính, không tạo thêm bản sao thủ công thiếu cơ chế đồng bộ. Nếu metadata được tổng hợp từ nhiều nơi, cần quy định nguồn nào được ưu tiên khi thông tin mâu thuẫn.

## 9. Các sai lầm thường gặp

1. **Gán owner là `platform` cho mọi thành phần.** Catalog trông có người phụ trách nhưng không chỉ ra ai thực sự sửa lỗi hoặc quyết định thay đổi nghiệp vụ. Cần đưa ownership về đúng nhóm ứng dụng.
2. **Cho rằng tạo entity đồng nghĩa với cấp quyền.** `Group` và `spec.owner` giúp mô tả tổ chức; quyền chạy action và truy cập hệ thống đích cần được cấu hình, thực thi và kiểm thử riêng.
3. **Coi TechDocs là việc riêng của nhóm nền tảng.** Platform vận hành công cụ hiển thị, nhưng tác giả và reviewer nội dung chuyên môn phải là nhóm sở hữu thành phần.
4. **Phát triển template mà không có nhóm ứng dụng tham gia.** Template dễ sinh cấu trúc không phù hợp hoặc buộc người dùng sửa nhiều bằng tay. Cần thử nghiệm với nhóm sử dụng thật và duy trì phản hồi.
5. **Đưa thông tin nhạy cảm vào metadata.** Catalog và tài liệu có thể được nhiều người nhìn thấy; không dùng chúng để lưu secret.
6. **Không quản lý vòng đời entity.** Dịch vụ chuyển nhóm, đổi tên, bị thay thế hoặc ngừng vận hành nhưng thông tin trong Catalog vẫn giữ nguyên, làm giảm độ tin cậy của portal.
7. **Chỉ kiểm soát quyền ở giao diện.** Việc ẩn chức năng không bảo vệ API hoặc action backend; cần thực thi quyền tại các lớp có thể tạo tác động thực tế.

## 10. Danh sách kiểm tra khi đưa Backstage vào tổ chức

**Đối với nhóm nền tảng**

- [ ] Portal có chủ sở hữu vận hành, cơ chế giám sát và quy trình hỗ trợ rõ ràng.
- [ ] Catalog có quy ước đặt tên, owner, vòng đời và cách đăng ký/đồng bộ được tài liệu hóa.
- [ ] Template được kiểm thử, có phiên bản, có hướng dẫn và có đầu mối tiếp nhận phản hồi.
- [ ] TechDocs và các plugin tích hợp có cách xây dựng, cấp quyền và xử lý lỗi được xác định.

**Đối với nhóm ứng dụng**

- [ ] Các dịch vụ do nhóm sở hữu được khai báo đúng `owner` và liên kết tới nguồn cần thiết.
- [ ] Tài liệu khởi chạy, triển khai và xử lý sự cố đủ để đồng đội sử dụng.
- [ ] Metadata và TechDocs được cập nhật khi code, kiến trúc hoặc nhân sự thay đổi.
- [ ] Dự án được tạo từ template đã trải qua review, kiểm thử và áp dụng quyền theo quy định.

**Đối với người quản trị**

- [ ] Nguồn danh tính, quy trình vào/ra tổ chức và thành viên nhóm được xác định.
- [ ] Có quy tắc rõ cho hành động nhạy cảm trên Backstage và các hệ thống tích hợp.
- [ ] Quyền được rà soát khi chuyển vai trò; không cấp quyền rộng để giải quyết lỗi tạm thời.
- [ ] Có cơ chế xem xét entity không có owner, dữ liệu không còn hợp lệ và thay đổi quan trọng.

## 11. Câu hỏi tự kiểm tra

**Tình huống A:** Một nhóm ứng dụng muốn bổ sung dashboard monitoring vào trang `orders-api`. Ai chịu trách nhiệm? Nhóm ứng dụng cung cấp dashboard và bảo đảm đường dẫn/dữ liệu đúng; nhóm nền tảng cung cấp hoặc bảo trì plugin hiển thị và kết nối; quản trị viên tham gia nếu quyền truy cập dữ liệu monitoring cần được thay đổi.

**Tình huống B:** Một kỹ sư được chuyển từ `team-orders` sang nhóm khác. Chỉ sửa `spec.owner` của dịch vụ có đủ không? Không. Cần xác định quyền sở hữu dịch vụ có đổi hay không, cập nhật dữ liệu thành viên nhóm từ nguồn chuẩn và điều chỉnh các quyền liên quan ở Backstage cũng như hệ thống bên ngoài theo quy trình của tổ chức.

**Tình huống C:** Mẫu tạo dịch vụ mới sinh được repository nhưng mọi yêu cầu publish đều thất bại. Ai điều tra đầu tiên? Nhóm nền tảng kiểm tra action của template, tích hợp và quyền của credential; nhóm ứng dụng cung cấp thông tin đầu vào/lỗi; người quản trị xử lý khi phát hiện yêu cầu cấp quyền cần được phê duyệt.

## Kết luận

Backstage hiệu quả khi có **phân công rõ ràng và sự phối hợp liên tục**: nhóm nền tảng xây dựng khả năng tự phục vụ, nhóm ứng dụng duy trì phần mềm cùng metadata và tài liệu, còn người quản trị xác định danh tính, quyền và các quy tắc vận hành. Software Catalog cho biết ai chịu trách nhiệm; Software Templates chuẩn hóa cách bắt đầu; TechDocs giúp chia sẻ kiến thức; plugin kết nối trải nghiệm với hệ thống DevOps hiện có. Cả ba vai trò cùng giữ cho portal hữu ích, an toàn và đáng tin cậy trong suốt vòng đời dịch vụ.
