# Xác định trường hợp sử dụng và phạm vi giá trị ban đầu của Backstage

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **vấn đề cần giải quyết**, **trường hợp sử dụng (use case)**, **tính năng Backstage** và **giá trị có thể đo lường**.
2. Khảo sát nhu cầu của lập trình viên, nhóm nền tảng và các bên liên quan để lựa chọn những luồng công việc có ích nhất.
3. Đề xuất phạm vi MVP (Minimum Viable Product) cho cổng thông tin lập trình viên dựa trên **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs**.
4. Xác định các ranh giới về dữ liệu, tích hợp DevOps, danh tính, phân quyền, vận hành và mức độ tự phục vụ.
5. Xây dựng tiêu chí nghiệm thu, chỉ số giá trị và kế hoạch thí điểm để quyết định có nên mở rộng portal hay không.

## 1. Tại sao phải xác định use case trước khi xây dựng portal?

Backstage là nền tảng mở để xây dựng **developer portal**. Một portal có thể cung cấp danh mục phần mềm, tài liệu kỹ thuật, mẫu khởi tạo dự án, các plugin và điểm truy cập tới công cụ DevOps. Tuy nhiên, việc tập hợp nhiều đường dẫn trên một giao diện chưa chắc đã giúp lập trình viên hoàn thành công việc nhanh hơn.

Trong phạm vi **DEVOPS_BACKSTAGE**, mục tiêu là kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs, phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn thành một trải nghiệm tự phục vụ có thể vận hành lâu dài. Để đạt mục tiêu này, nhóm nền tảng cần trả lời trước bốn câu hỏi:

- **Ai** đang gặp khó khăn, trong tình huống nào?
- **Công việc nào** hiện mất nhiều thời gian, cần chuyển giao thủ công hoặc có nguy cơ sai sót?
- **Năng lực nào của Backstage** trực tiếp thay đổi kết quả công việc đó?
- **Đo thế nào** để biết portal đã tạo ra giá trị, thay vì chỉ thu hút lượt truy cập?

Ví dụ, yêu cầu “cài thêm plugin CI/CD” là một ý tưởng về giải pháp. Một vấn đề cụ thể hơn là: “Khi bản phát hành thất bại, lập trình viên phải mở ba hệ thống mới tìm được pipeline, log và người sở hữu dịch vụ.” Use case phù hợp có thể là “Từ trang của một dịch vụ trong Catalog, truy cập ngay pipeline và người phụ trách”. Giá trị kỳ vọng là **giảm thời gian tìm đúng thông tin khi xử lý sự cố**.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ với Backstage |
| --- | --- | --- |
| Vấn đề (*problem*) | Người dùng đang gặp trở ngại gì? | Không rõ nhóm nào sở hữu `payment-api`. |
| Trường hợp sử dụng (*use case*) | Người dùng muốn hoàn tất việc gì? | Tìm chủ sở hữu và kênh hỗ trợ của `payment-api`. |
| Năng lực (*capability*) | Dùng thành phần nào để giải quyết? | Software Catalog, `Component`, `Group`, quan hệ sở hữu. |
| Giá trị (*outcome*) | Điều gì cải thiện sau khi áp dụng? | Giảm thời gian tìm owner; ít yêu cầu hỏi nhầm nhóm. |
| Tín hiệu đo lường (*metric*) | Cần thu thập bằng chứng gì? | Thời gian tìm owner theo bài kiểm tra tác vụ; tỷ lệ dịch vụ có owner hợp lệ. |

Một **use case tốt** mô tả được tác nhân, tình huống bắt đầu, chuỗi thao tác, kết quả mong muốn và điều kiện thành công. Nó không nên chỉ là tên một trang, plugin hay tính năng.

## 2. Khảo sát người dùng và hiện trạng

### 2.1. Xác định các nhóm người dùng

Những người dùng của Backstage có động cơ khác nhau. Cần chọn nhóm sử dụng thực tế thay vì giả định mọi lập trình viên đều cần cùng một giao diện.

| Nhóm người dùng | Công việc thường gặp | Vấn đề cần khảo sát | Kết quả portal có thể hỗ trợ |
| --- | --- | --- | --- |
| Lập trình viên ứng dụng | Tìm service, repository, API, tài liệu, tạo dự án | Không biết dịch vụ nằm ở đâu; bước khởi tạo khó lặp lại | Tìm service, xem tài liệu và dùng template được chuẩn hóa |
| Người trực vận hành/on-call | Tìm owner, dashboard, pipeline, runbook khi có sự cố | Mất thời gian chuyển giữa các công cụ | Từ trang service tìm đúng liên kết và đầu mối chịu trách nhiệm |
| Platform engineer | Cung cấp môi trường và quy trình tạo service | Nhiều ticket lặp lại; yêu cầu thiếu thông tin | Tự phục vụ có kiểm soát qua Software Templates |
| Tech lead/engineering manager | Nắm hệ thống, vòng đời và trách nhiệm dịch vụ | Không có bức tranh nhất quán về danh mục phần mềm | Catalog có metadata, quan hệ và định nghĩa trạng thái rõ ràng |
| Nhóm bảo mật/quản trị | Kiểm tra trách nhiệm và quyền truy cập | Thiếu owner, thao tác tự động vượt quyền, rò rỉ thông tin | Metadata kiểm chứng được, chính sách quyền và dấu vết thao tác |

Hãy phỏng vấn một vài người đại diện mỗi nhóm, quan sát họ hoàn thành tác vụ thật, và thu thập ví dụ cụ thể. Thay vì hỏi “Bạn có muốn portal không?”, hãy hỏi: “Lần gần nhất bạn cần tìm chủ sở hữu một service, bạn đã làm gì, mất bao lâu và phải nhờ ai?”.

### 2.2. Dựng bản đồ luồng công việc hiện tại

Với mỗi tác vụ, ghi lại các bước, hệ thống tham gia, điểm phải chờ người khác và cách xử lý ngoại lệ. Ví dụ:

1. Lập trình viên nhận nhiệm vụ sửa `payment-api`.
2. Tìm repository trong hệ thống Git, nhưng không chắc tên repository.
3. Hỏi một nhóm chat để tìm người phụ trách.
4. Mở wiki khác để đọc hướng dẫn chạy cục bộ.
5. Tìm dashboard và pipeline qua các trang DevOps riêng.

Ở mỗi bước, thu thập **bằng chứng nền** (*baseline*): thời gian, số lần chuyển công cụ, số ticket nhờ hỗ trợ, tỷ lệ hoàn tất mà không cần trợ giúp và loại lỗi thường gặp. Chỉ số chưa được đo thì ghi là **chưa có baseline**, không tự ước lượng thành số liệu thực tế.

### 2.3. Kiểm kê nguồn dữ liệu và trách nhiệm

Trước khi lựa chọn công nghệ tích hợp, cần biết dữ liệu sẽ đến từ đâu và ai có quyền xác nhận nó:

| Loại thông tin | Nguồn thường gặp | Câu hỏi chất lượng dữ liệu |
| --- | --- | --- |
| Tên, repository, loại service | Repository Git, manifest triển khai, hệ thống quản lý dịch vụ | Có quy tắc đặt tên chung và định danh ổn định không? |
| Owner, nhóm, hệ thống liên quan | Nhóm trong IdP, cấu hình trong repository, danh bạ kỹ thuật | Ai duyệt và cập nhật owner khi tổ chức thay đổi? |
| Tài liệu, runbook | Markdown trong repository, wiki, hệ thống tài liệu | Nội dung nào được phép công khai trong phạm vi portal? |
| Pipeline, trạng thái build, deployment | Công cụ CI/CD, GitOps, CD dashboard | Có API, quyền đọc và liên kết đến đúng service không? |
| Quyền truy cập | SSO/IdP, nhóm người dùng, chính sách hệ thống đích | Portal có thể xác thực danh tính và giới hạn thao tác đến đâu? |

Một bản ghi trong Catalog chỉ hữu ích khi metadata có **nguồn sự thật rõ ràng**, chủ sở hữu được xác nhận và có cơ chế cập nhật khi dịch vụ thay đổi. Catalog không tự làm cho dữ liệu thiếu chính xác trở nên đáng tin cậy.

## 3. Chuyển vấn đề thành danh sách use case có thể kiểm chứng

### 3.1. Mẫu mô tả một use case

Mỗi đề xuất nên có đủ các trường sau:

| Trường | Nội dung cần điền |
| --- | --- |
| Tên | Động từ + kết quả: “Tìm owner của service” |
| Tác nhân | Ai khởi tạo? Ví dụ: developer, on-call, platform engineer |
| Tình huống kích hoạt | Khi nào cần thực hiện tác vụ? |
| Hiện trạng | Các bước, công cụ và khó khăn hiện nay |
| Kết quả mong muốn | Người dùng nhận được thông tin hoặc tài nguyên nào? |
| Phạm vi dữ liệu | Service, team, repository nào đủ điều kiện? |
| Năng lực Backstage | Catalog, Templates, TechDocs hoặc plugin cụ thể |
| Điều kiện phụ thuộc | Metadata, IdP, Git, CI/CD, quyền, người duy trì |
| Tiêu chí nghiệm thu | Một kịch bản kiểm thử có thể lặp lại |
| Cách đo giá trị | Baseline, chỉ số sau triển khai và người chịu trách nhiệm đo |

Ví dụ use case đầu tiên:

> **Tìm chủ sở hữu một dịch vụ**: Khi nhận cảnh báo của `payment-api`, người trực vận hành nhập tên dịch vụ trong portal, mở trang Component và xem được nhóm sở hữu, liên kết repository, runbook và pipeline trong phạm vi mà họ được phép truy cập. Hoàn tất khi họ tìm được đúng đầu mối kỹ thuật mà không cần hỏi một nhóm chat trung gian.

Đề bài này vừa xác định trải nghiệm người dùng, vừa buộc nhóm xây dựng portal kiểm tra sự tồn tại của metadata owner, tài liệu và liên kết phù hợp.

### 3.2. Các use case điển hình cho DEVOPS_BACKSTAGE

| Use case | Thành phần Backstage chủ đạo | Giá trị ban đầu | Phụ thuộc quan trọng |
| --- | --- | --- | --- |
| Khám phá service và owner | Software Catalog, `Component`, `Group`, `System` | Tìm thông tin nhanh và rõ trách nhiệm | Nguồn metadata, đồng nhất tên service/nhóm |
| Đọc hướng dẫn chạy và vận hành | TechDocs, tài liệu trong repository | Giảm câu hỏi lặp lại và thời gian làm quen | Nội dung hữu ích, pipeline xuất bản TechDocs |
| Tạo service theo mẫu được duyệt | Software Templates/Scaffolder | Giảm thao tác thiết lập thủ công, chuẩn hóa đầu ra | Quyền tạo repository, template được bảo trì, tích hợp Git/CI |
| Xem thông tin build và deployment | Plugin/integration CI/CD | Giảm thao tác chuyển giữa các công cụ | Liên kết service–pipeline, API và quyền đọc |
| Tra cứu quan hệ giữa hệ thống | Catalog entity relations | Nhận biết ngữ cảnh khi thay đổi dịch vụ | Dữ liệu `System`, API, dependency có chất lượng |
| Đề nghị cấp môi trường hoặc tài nguyên | Template và tác vụ tự động được kiểm soát | Chuẩn hóa yêu cầu, rút ngắn thời gian cấp phát | Chính sách tài nguyên, phê duyệt, quota, audit |

Không nhất thiết xây dựng mọi use case trên cùng một mốc phát hành. Một portal được dùng thường xuyên để **tìm đúng service, đúng owner, đúng tài liệu** có thể tạo giá trị sớm hơn một portal có nhiều plugin nhưng metadata rỗng.

## 4. Ưu tiên dựa trên giá trị, khả thi và rủi ro

### 4.1. Xác định tiêu chí ưu tiên

Cho mỗi use case, đánh giá theo thang 1–5, trong đó điểm cao thể hiện:

- **Tác động**: giảm rõ thời gian, lỗi hoặc sự phụ thuộc vào hỗ trợ thủ công.
- **Tần suất**: tác vụ xảy ra thường xuyên hoặc ảnh hưởng nhiều người dùng.
- **Sẵn sàng dữ liệu**: có nguồn đáng tin và người chịu trách nhiệm.
- **Mức dễ triển khai**: có thể đưa vào pilot trong thời gian ngắn với ít phụ thuộc.

Sử dụng kết quả như công cụ thảo luận, không xem tổng điểm là một “chân lý” định lượng. Các ràng buộc về bảo mật, quyền và chính xác dữ liệu là **điều kiện bắt buộc**, không thể được bù bằng điểm tác động cao.

Ví dụ chấm điểm *minh họa, chưa phải kết quả khảo sát*:

| Use case | Tác động | Tần suất | Dữ liệu sẵn sàng | Dễ triển khai | Quyết định gợi ý |
| --- | ---: | ---: | ---: | ---: | --- |
| Tìm service và owner | 5 | 5 | 4 | 4 | Ưu tiên pilot |
| Đọc runbook qua TechDocs | 4 | 4 | 3 | 4 | Ưu tiên với service quan trọng |
| Tạo service bằng một template chuẩn | 5 | 3 | 3 | 3 | Pilot có giới hạn, sau khi thống nhất metadata |
| Hiển thị trạng thái CI/CD | 3 | 4 | 4 | 3 | Tích hợp chọn lọc nếu còn nguồn lực |
| Tự động cấp hạ tầng production | 5 | 2 | 2 | 1 | Đưa vào giai đoạn sau; cần thiết kế kiểm soát |

Khi hai use case có giá trị tương đương, ưu tiên phương án giúp hình thành nền tảng tái sử dụng: định danh service nhất quán, owner được kiểm chứng, nhóm trong IdP được ánh xạ đúng và tài liệu có người duy trì.

### 4.2. Xác định phụ thuộc giữa các use case

Không phải các năng lực độc lập hoàn toàn. Chẳng hạn, muốn tạo service mới qua Software Templates rồi tra cứu được ngay trong Catalog, luồng khởi tạo cần xuất bản metadata hợp lệ và bảo đảm quy trình đăng ký entity hoạt động. Muốn có trang hướng dẫn TechDocs, repository cần chứa tài liệu và có cơ chế xây dựng/hiển thị tài liệu phù hợp cấu hình.

```mermaid
flowchart TD
    A[Khảo sát người dùng và nguồn dữ liệu] --> B[Thống nhất định danh service, owner và lifecycle]
    B --> C[Đăng ký Software Catalog]
    C --> D[Tìm service và owner]
    B --> E[Chuẩn hóa tài liệu trong repository]
    E --> F[TechDocs và runbook]
    C --> G[Template tạo service có metadata]
    G --> H[Tích hợp Git và CI theo quyền]
    C --> I[Liên kết plugin DevOps]
    J[SSO, quyền và kiểm soát thao tác] --> C
    J --> G
    J --> I
```

Sơ đồ cho thấy **thỏa thuận dữ liệu** và **kiểm soát truy cập** là nền móng của trải nghiệm tự phục vụ. Đây cũng là lý do cần xác định phạm vi giá trị ban đầu trước khi phát triển nhiều plugin riêng.

## 5. Chốt phạm vi MVP: nhỏ nhưng hoàn chỉnh từ đầu đến cuối

MVP nên là một luồng công việc thực sự sử dụng được, có dữ liệu đúng, người duy trì và phép đo giá trị. “Có trang Catalog” là một mốc kỹ thuật; “người trực vận hành tìm đúng owner trong hai phút” mới là một kết quả sản phẩm.

### 5.1. Kịch bản pilot giả định

Giả sử một tổ chức có nhiều repository và công cụ DevOps, nhưng muốn thí điểm Backstage trong **hai nhóm kỹ thuật với 20 service**. Những con số sau chỉ để minh họa cách xác định phạm vi, không phải thông số tiêu chuẩn của Backstage.

**Mục tiêu pilot:** Từ một địa chỉ portal, lập trình viên có thể tìm một service, xác định đúng owner, mở tài liệu vận hành và tạo một service thử nghiệm qua mẫu được duyệt.

| Thành phần | Trong phạm vi MVP | Ngoài phạm vi MVP |
| --- | --- | --- |
| Software Catalog | 20 service pilot; `Component`, `Group` và `System` cần thiết; owner, type, lifecycle, repository | Đồng bộ toàn bộ tài sản công nghệ của tổ chức ngay lập tức |
| Metadata sở hữu | Owner có nhóm chịu trách nhiệm và quy trình cập nhật | Tự suy đoán owner từ người commit gần nhất |
| TechDocs | Tài liệu bắt đầu và runbook của 5 service trọng yếu | Di chuyển toàn bộ wiki cũ hoặc lập công cụ quản trị tài liệu mới |
| Software Templates | Một mẫu tạo service thử nghiệm, sinh repository, khung tài liệu và metadata | Tự cấp production database, Kubernetes cluster hoặc quyền quản trị rộng |
| Tích hợp DevOps | Liên kết repository và pipeline đang có; một plugin đọc trạng thái nếu hữu ích | Thay thế hệ thống Git, CI/CD hay observability hiện hữu |
| Danh tính và phân quyền | Đăng nhập SSO, nhóm pilot, quyền xem và quyền thực thi template phù hợp | Cấp quyền chung cho mọi nhân viên hoặc bypass quyền công cụ đích |
| Vận hành portal | Môi trường pilot, log, giám sát lỗi, quy trình hỗ trợ và rollback | Cam kết khả dụng production toàn tổ chức khi chưa có dữ liệu pilot |

Đây là phạm vi **theo hành trình người dùng**: tìm → hiểu → hành động, cùng một mô hình ownership và các biện pháp bảo vệ tối thiểu. Nếu một template tạo thành công repository nhưng không đăng ký hoặc liên kết metadata cho service mới, hành trình vẫn chưa hoàn tất.

### 5.2. Tiêu chí chấp nhận của ba hành trình ưu tiên

**Hành trình A — Khám phá service:**

1. Người dùng thuộc pilot đăng nhập bằng danh tính hợp lệ.
2. Tìm `payment-api` bằng tên hoặc từ khóa được thống nhất.
3. Trang Component cho thấy owner là một nhóm có thật, loại service, vòng đời, repository và các liên kết được phép xem.
4. Mở được trang nhóm sở hữu; thay đổi owner qua nguồn metadata được phản ánh sau chu kỳ cập nhật đã công bố.
5. Nếu owner thiếu hoặc tham chiếu không hợp lệ, có cảnh báo và cơ chế sửa dữ liệu thay vì hiển thị thông tin giả.

**Hành trình B — Đọc tài liệu vận hành:**

1. Từ trang Component, mở được TechDocs của service thuộc diện pilot.
2. Tài liệu có mục đích service, cách chạy cục bộ, đường dẫn runbook và liên hệ hỗ trợ.
3. Quy trình cập nhật tài liệu từ repository đến bản được hiển thị được kiểm thử.
4. Không công bố token, khóa, mật khẩu, dữ liệu nhạy cảm hoặc tài liệu chỉ dành cho nhóm không có quyền.

**Hành trình C — Tạo service bằng template:**

1. Người được cấp quyền chọn một template thử nghiệm và nhập tên service, nhóm sở hữu, thông tin cần thiết.
2. Portal xác thực dữ liệu đầu vào; quy trình tạo repository ở tổ chức/dự án được cho phép.
3. Repository có cấu trúc chuẩn, tài liệu khởi đầu, cấu hình CI cần thiết và `catalog-info.yaml` hợp lệ.
4. Entity xuất hiện trong Catalog sau quy trình đăng ký hoặc đồng bộ đã cấu hình.
5. Nếu một bước thất bại, người dùng nhận được trạng thái lỗi rõ ràng; nhóm nền tảng có log đủ để xử lý và biết tài nguyên nào đã được tạo.

Các tiêu chí này có thể chuyển trực tiếp thành kịch bản demo, kiểm thử chấp nhận hoặc checklist nghiệm thu của pilot.

## 6. Thiết kế hợp đồng metadata tối thiểu

Software Catalog là điểm nối giữa các hành trình. Với mỗi service trong MVP, cần thống nhất ít nhất:

| Thuộc tính | Ý nghĩa quản trị | Quy tắc cho pilot |
| --- | --- | --- |
| `kind` và `metadata.name` | Loại và định danh entity | Duy nhất trong phạm vi namespace/kind đã chọn |
| `spec.type` | Phân loại service, library, website... | Chọn từ danh sách loại được thống nhất |
| `spec.lifecycle` | Trạng thái phát triển/vận hành | Định nghĩa rõ `experimental`, `production`, `deprecated` nếu sử dụng |
| `spec.owner` | Nhóm chịu trách nhiệm | Trỏ tới entity `Group` hợp lệ; quy định ai được sửa |
| `spec.system` | Hệ thống nghiệp vụ/kỹ thuật chứa service | Entity `System` phải tồn tại nếu khai báo |
| Repository và tài liệu | Điểm xuất phát để làm việc | Link sống, quyền phù hợp, có quy trình cập nhật |

Một ví dụ file `catalog-info.yaml` đặt cùng mã nguồn service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý nghiệp vụ thanh toán
  annotations:
    backstage.io/source-location: url:https://git.example.org/example/payment-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

Ví dụ này giả định tổ chức đã đăng ký nhóm `payments` và hệ thống `checkout`; repository và tài liệu là địa chỉ minh họa. Cần có cấu hình thu thập entity của Catalog, cấu trúc tài liệu và cơ chế xây dựng/hiển thị TechDocs tương ứng. **Chỉ thêm một annotation không tự tạo tài liệu, owner hoặc sự tích hợp.**

Quyết định quan trọng hơn cú pháp YAML là **ai duy trì bản ghi**. Chẳng hạn, quy định nhóm sở hữu cập nhật `catalog-info.yaml` cùng pull request khi đổi tên, chuyển owner hoặc nghỉ vận hành service; platform team kiểm tra schema và các tham chiếu liên quan trong quy trình CI.

## 7. Xác định ranh giới tích hợp và tự phục vụ an toàn

Backstage là portal kết nối nhiều hệ thống; các thao tác thực tế thường phụ thuộc API, quyền và quy trình vận hành của Git, CI/CD, cloud, hệ thống danh tính hoặc công cụ nội bộ. Cần mô tả chính xác **portal đọc dữ liệu gì** và **được phép thực thi hành động gì**.

```mermaid
flowchart LR
    U[Developer / Platform Engineer] --> P[Backstage Portal]
    IDP[SSO / Identity Provider] --> P
    P --> C[Software Catalog]
    P --> D[TechDocs]
    P --> T[Software Templates / Scaffolder]
    P --> PL[Plugin DevOps]
    C <-->|Metadata và đăng ký| G[Git repositories]
    D <-->|Tài liệu từ mã nguồn| G
    T -->|Tạo tài nguyên có kiểm soát| G
    T -->|Cấu hình pipeline theo quyền| CI[CI/CD]
    PL -->|API đọc trạng thái| CI
```

Tối thiểu cần quyết định:

- **Xác thực:** dùng nhà cung cấp danh tính nào; ánh xạ người dùng và nhóm sang entity Backstage ra sao; xử lý trường hợp không khớp danh tính thế nào.
- **Phân quyền:** ai được xem entity, ai chạy template, ai sửa metadata; kiểm tra quyền cả ở portal, backend/plugin và hệ thống đích, theo thiết kế từng tích hợp.
- **Thông tin xác thực máy:** token, credential và tài khoản dịch vụ được lưu/quản lý ở đâu; ưu tiên đặc quyền tối thiểu và luân chuyển an toàn; không chèn bí mật vào repository hay log.
- **Dữ liệu nhạy cảm:** plugin được phép hiển thị loại metadata nào; TechDocs nào phải hạn chế; cách xử lý API trả về lỗi quyền.
- **Tác vụ tạo tài nguyên:** có cần phê duyệt, hạn mức, naming convention hoặc sandbox hay không; ai chịu trách nhiệm dọn tài nguyên tạo dở.
- **Vận hành:** ai xử lý đồng bộ Catalog lỗi, TechDocs build lỗi, template thất bại, portal không truy cập được; điểm quay lui của pilot.

Nguyên tắc là **tăng mức tự phục vụ từng bước theo mức kiểm soát đã kiểm chứng**. Giai đoạn đầu thường có thể mở quyền đọc thông tin được phép chia sẻ và một template thử nghiệm; quy trình có khả năng tạo chi phí, thay đổi production hay cấp đặc quyền cần đánh giá riêng.

## 8. Xác định giá trị ban đầu bằng chỉ số có thể kiểm tra

Số lượt đăng nhập và số plugin cài đặt có ích cho quan sát sử dụng, nhưng **không đủ** để khẳng định portal tạo giá trị. Hãy kết hợp chỉ số kết quả tác vụ, độ tin cậy dữ liệu và an toàn vận hành.

| Chỉ số | Cách đo / mẫu số | Giá trị muốn kiểm chứng |
| --- | --- | --- |
| Độ bao phủ Catalog | Số service đủ điều kiện có entity hợp lệ / tổng service đủ điều kiện trong pilot | Bao nhiêu service thực sự tìm được? |
| Độ đầy đủ owner | Số Component có tham chiếu owner hợp lệ / số Component trong phạm vi | Có tìm được người chịu trách nhiệm không? |
| Thời gian tìm owner | Thời gian hoàn tất bài kiểm tra “tìm đúng nhóm sở hữu”, đo trước/sau trên tập service tương đương | Tác vụ có nhanh hơn không? |
| Tỷ lệ hoàn thành tự phục vụ | Số yêu cầu tạo service hoàn tất theo tiêu chí chấp nhận / số lần thực hiện hợp lệ | Template có thực sự thay thế thao tác thủ công không? |
| Chất lượng TechDocs | Tỷ lệ service trọng yếu có tài liệu truy cập được và qua kiểm tra nội dung định kỳ | Tài liệu có sử dụng được không? |
| Yêu cầu hỗ trợ lặp lại | Số ticket hỏi owner, khởi tạo service hoặc link tài liệu trên mỗi khoảng thời gian với cùng phạm vi pilot | Khối lượng hỗ trợ có giảm không? |
| Lỗi và an toàn | Lỗi đồng bộ, build, template; sự cố lộ dữ liệu hoặc thao tác vượt quyền | Trải nghiệm có đủ tin cậy và an toàn không? |

Ví dụ mục tiêu *giả định* sau một vòng pilot: ít nhất **18/20 service** có owner hợp lệ; thời gian trung vị tìm đúng owner từ **8 phút xuống tối đa 2 phút**; **5/5 service trọng yếu** có runbook được kiểm tra; ít nhất **80% lần chạy template hợp lệ** hoàn tất toàn bộ luồng. Các giá trị này chỉ trở thành mục tiêu chính thức sau khi nhóm xác nhận baseline, mẫu người dùng và tính khả thi.

Khi thiết kế phép đo, lưu ý:

1. Định nghĩa mẫu số trước: “20 service trong pilot” khác với “toàn bộ service của công ty”.
2. So sánh tác vụ tương đương và ghi lại số người tham gia; tránh kết luận nhân quả mạnh từ một thử nghiệm nhỏ.
3. Đo cả **tỷ lệ thành công lẫn thời gian**, vì hoàn tất nhanh nhưng sai owner không mang lại giá trị.
4. Theo dõi tình trạng metadata cũ, tài liệu không cập nhật và template thất bại, tránh chỉ đo số lượng entity hoặc lượt mở trang.
5. Thu thập dữ liệu sử dụng ở mức cần thiết, có mục đích rõ ràng và phù hợp chính sách riêng tư của tổ chức.

## 9. Kế hoạch triển khai pilot theo vòng phản hồi

Một lộ trình minh họa trong sáu tuần giúp đội ngũ giảm phạm vi mơ hồ. Thời gian thực tế phụ thuộc hệ thống danh tính, chất lượng metadata và năng lực tích hợp; không nên coi đây là cam kết cố định.

| Giai đoạn | Hoạt động chính | Bằng chứng hoàn thành |
| --- | --- | --- |
| Tuần 1: Khám phá | Phỏng vấn các nhóm pilot, chốt ba use case, ghi baseline, liệt kê service đủ điều kiện | Hồ sơ use case, danh sách service và mục tiêu đo lường |
| Tuần 2: Hợp đồng dữ liệu | Thống nhất `Component`, `Group`, owner, lifecycle, nguồn repository; kiểm tra quyền truy cập | Schema và quy trình sửa metadata được duyệt |
| Tuần 3: Luồng khám phá | Tích hợp Catalog, xác thực SSO, đăng ký service và nhóm thí điểm | Demo tìm service, owner, repository và lỗi tham chiếu |
| Tuần 4: TechDocs | Chọn service trọng yếu, chuẩn hóa tài liệu, kết nối quy trình xuất bản | Demo đọc tài liệu và kiểm tra bản cập nhật |
| Tuần 5: Tự phục vụ | Xây một Software Template có kiểm tra đầu vào và quyền tạo tài nguyên | Demo tạo repository, metadata, tài liệu, pipeline thử nghiệm |
| Tuần 6: Đo và quyết định | Kiểm thử tác vụ, đối chiếu chỉ số, sửa lỗi nghiêm trọng, phỏng vấn lại người dùng | Báo cáo kết quả và quyết định mở rộng/điều chỉnh/dừng |

Thiết lập nhịp đánh giá ngắn giữa nhóm nền tảng và nhóm pilot để phát hiện những vấn đề như tên service khó tìm, link sai, thiếu owner hoặc template tạo tài nguyên nhưng bỏ dở. Mọi thay đổi phạm vi nên gắn với một tác vụ người dùng và tiêu chí nghiệm thu, tránh mở rộng chỉ vì một plugin mới trông hấp dẫn.

### 9.1. Điều kiện để mở rộng khỏi pilot

Chỉ nên nhân rộng sau khi có bằng chứng rằng:

- Các luồng ưu tiên hoạt động từ đầu đến cuối với tỷ lệ thành công chấp nhận được.
- Chủ sở hữu metadata và tài liệu có thể duy trì nội dung mà không cần platform team sửa tay mọi thay đổi.
- Danh tính, quyền xem và quyền chạy template đáp ứng chính sách của tổ chức.
- Nhóm vận hành portal có log, giám sát, hướng dẫn xử lý sự cố, quy trình sao lưu/khôi phục hoặc rollback phù hợp kiến trúc triển khai.
- Chỉ số tác vụ có cải thiện, người dùng pilot muốn tiếp tục sử dụng và chi phí duy trì nằm trong khả năng đội ngũ.

Nếu dữ liệu nguồn chưa đủ tin cậy, hành động phù hợp là cải thiện hợp đồng metadata và ownership trước khi tăng số service hay tích hợp thêm công cụ.

## 10. Những sai lầm thường gặp khi chốt giá trị ban đầu

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Bắt đầu từ danh sách plugin muốn cài | Portal có nhiều chức năng nhưng không giải quyết tác vụ cụ thể | Mỗi plugin cần có use case, người dùng và phép đo giá trị |
| Đưa toàn bộ hệ thống vào Catalog cùng lúc | Metadata thiếu owner, khó kiểm chứng và nhanh lỗi thời | Đăng ký nhóm pilot; đặt quy tắc chất lượng, mở rộng theo từng đợt |
| Đếm entity như một chỉ số thành công duy nhất | Có danh mục lớn nhưng khó sử dụng | Đo khả năng tìm đúng thông tin và hoàn thành tác vụ |
| Xây template trước khi thống nhất owner và định danh | Service tạo xong nhưng không biết thuộc ai, Catalog mất nhất quán | Chuẩn hóa metadata và đầu ra của template trước |
| Tài liệu được nhập một lần rồi bỏ quên | TechDocs trở thành nơi lưu thông tin lỗi thời | Gắn tài liệu với repository, người duy trì và kiểm tra định kỳ |
| Nhầm xác thực portal với quyền thao tác đích | Người dùng có thể thấy hoặc thực hiện hành động vượt phạm vi | Thiết kế chính sách tại từng lớp tích hợp, kiểm tra luồng backend |
| Bỏ qua trách nhiệm vận hành portal | Không ai xử lý đồng bộ, sự cố hoặc template lỗi | Giao owner, cảnh báo, runbook và cách rollback cho portal |

## 11. Bài thực hành: viết đề xuất MVP cho tổ chức của bạn

**Bối cảnh:** Một nhóm phát triển có 30 service trên nhiều repository. Người mới cần vài ngày để tìm tài liệu, nhóm on-call thường hỏi owner trên chat, còn platform team nhận nhiều ticket tạo dự án mới. Doanh nghiệp đã có Git, CI/CD và SSO nhưng chưa có developer portal.

**Yêu cầu thực hiện:**

1. Chọn **hai nhóm người dùng ưu tiên** và mô tả một khó khăn quan sát được của mỗi nhóm.
2. Viết **ba use case** theo mẫu ở mục 3.1; phải có tình huống kích hoạt, kết quả, phụ thuộc và tiêu chí nghiệm thu.
3. Lựa chọn phạm vi pilot chỉ gồm **10–15 service**; ghi rõ entity Catalog, trường metadata bắt buộc, người duy trì và cách cập nhật.
4. Xác định **một** hành trình TechDocs hoặc Software Templates đủ để minh họa tự phục vụ; vẽ luồng tích hợp và điểm kiểm tra quyền.
5. Ghi **ba chỉ số giá trị** có cách đo, mẫu số và cách lấy baseline; thêm tối thiểu hai điều kiện an toàn/vận hành.
6. Tạo một bảng **trong phạm vi / ngoài phạm vi** và đề xuất điều kiện mở rộng sau pilot.

Bạn có thể trình bày bằng mẫu tài liệu ngắn sau:

```text
Tên đề xuất: Backstage Developer Portal MVP
Người dùng pilot: ...
Vấn đề ưu tiên: ...
Use case 1 / 2 / 3: ...
Dịch vụ đủ điều kiện: ...
Nguồn metadata + người duy trì: ...
Năng lực Backstage sử dụng: ...
Tích hợp, danh tính và quyền cần có: ...
Trong phạm vi: ...
Ngoài phạm vi: ...
Baseline và mục tiêu đo: ...
Tiêu chí nghiệm thu: ...
Điều kiện mở rộng: ...
```

**Tự đánh giá:** Một người khác có thể dùng bản đề xuất để xác định ai sẽ dùng portal, thực hiện demo hành trình nào, dữ liệu lấy từ đâu, ai có quyền thao tác, khi nào hoàn thành và bằng chứng nào cho thấy đã tạo giá trị hay chưa? Nếu chưa, cần làm rõ use case trước khi triển khai.

## 12. Kết nối với các chủ đề Backstage tiếp theo

Phạm vi giá trị ban đầu là đầu vào cho các quyết định kỹ thuật sâu hơn trong **DEVOPS_BACKSTAGE**: mô hình dữ liệu Software Catalog, quản trị ownership, quy trình viết và phát hành TechDocs, hành động của Software Templates, thiết kế plugin, tích hợp API DevOps, ánh xạ danh tính và triển khai portal an toàn.

Khi mỗi quyết định kỹ thuật truy ngược được về **một tác vụ người dùng và một kết quả đo được**, đội ngũ có thể tiến hóa portal theo nhu cầu thật: bắt đầu bằng tìm đúng phần mềm và người chịu trách nhiệm, mở rộng sang tài liệu đáng tin và tự phục vụ có kiểm soát, rồi mới tăng độ phức tạp của các tích hợp và tác vụ tự động.
