# Bài toán phân tán thông tin, quyền sở hữu và công cụ phát triển

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện ba dạng phân mảnh phổ biến trong một tổ chức kỹ thuật: **thông tin về phần mềm**, **quyền sở hữu/trách nhiệm** và **công cụ phát triển**.
- Giải thích vì sao việc có đủ Git, CI/CD, monitoring và wiki vẫn chưa bảo đảm lập trình viên tìm được thông tin cần thiết đúng lúc.
- Phân biệt **chủ sở hữu dịch vụ** với người viết mã, người trực vận hành và người có quyền truy cập hệ thống.
- Mô tả vai trò của **Backstage Software Catalog**, **Software Templates**, **TechDocs**, plugin và tích hợp trong việc xây dựng cổng thông tin lập trình viên (developer portal).
- Đề xuất cách tổ chức metadata, quy trình duy trì thông tin và chỉ số đánh giá một cổng tự phục vụ.

## 1. Một tổ chức có nhiều công cụ vẫn có thể thiếu một điểm bắt đầu

Giả sử một công ty có nhiều nhóm phát triển và vài chục dịch vụ. Mã nguồn nằm trên Git, pipeline chạy ở hệ thống CI, ứng dụng được triển khai lên Kubernetes, log được lưu ở một nền tảng quan sát, dashboard nằm ở nơi khác, còn tài liệu được viết trên wiki và trong các repository. Mỗi công cụ đều giải quyết tốt một phần việc, nhưng không công cụ đơn lẻ nào trả lời trọn vẹn câu hỏi:

> “Dịch vụ này làm gì, ai chịu trách nhiệm, nó liên quan đến những hệ thống nào, tài liệu ở đâu và tôi phải đi đến đâu để thao tác tiếp?”

Ví dụ: lúc 9 giờ, cảnh báo về lỗi thanh toán xuất hiện. Kỹ sư trực vận hành biết tên deployment `checkout-api`, nhưng dashboard không chỉ rõ repository. Repository có nhiều người đóng góp, song chưa rõ nhóm nào đang sở hữu dịch vụ. Tài liệu xử lý sự cố nằm trong một trang wiki đã đổi tên; đường dẫn pipeline nằm trong tin nhắn cũ. Việc đầu tiên của cả nhóm trở thành **truy tìm thông tin** trước khi có thể **giải quyết sự cố**.

Đây là bài toán mà một *internal developer portal* như **Backstage** hướng tới: tạo điểm truy cập nhất quán để lập trình viên khám phá phần mềm, hiểu trách nhiệm, tìm tài liệu và đi tới các công cụ hoặc quy trình tự phục vụ. Backstage không tự động sửa toàn bộ quy trình kỹ thuật; hiệu quả phụ thuộc vào dữ liệu, tích hợp và cách tổ chức duy trì chúng.

## 2. Ba dạng phân mảnh cần giải quyết

### 2.1. Phân tán thông tin: biết dữ liệu tồn tại nhưng không biết tìm ở đâu

Thông tin quan trọng thường xuất hiện ở nhiều nơi, theo những cấu trúc khác nhau:

| Câu hỏi của lập trình viên | Nguồn thường gặp | Khó khăn khi thiếu kết nối |
| --- | --- | --- |
| Dịch vụ này dùng để làm gì? | README, wiki, tài liệu kiến trúc | Mô tả khác nhau hoặc đã lỗi thời |
| Mã nguồn và API ở đâu? | Git, API gateway, OpenAPI | Khó nối tên triển khai với tên repository |
| Phiên bản đang chạy là gì? | CI/CD, môi trường triển khai | Phải biết đúng project, cluster hoặc namespace |
| Tình trạng vận hành ra sao? | Log, metrics, tracing, cảnh báo | Phải tự ghép nhiều liên kết, thiếu ngữ cảnh dịch vụ |
| Làm thế nào để thay đổi an toàn? | Runbook, quy định, lịch sử sự cố | Quy trình phân tán và khó xác định bản mới nhất |

Vấn đề cốt lõi không chỉ là số lượng tài liệu. Đó còn là thiếu **định danh chung** cho cùng một thực thể phần mềm. Một dịch vụ có thể được gọi là `checkout-api` trong mã nguồn, `payment-gateway` trên dashboard và `checkout-service` trong tài liệu. Nếu không có quy ước ánh xạ, người dùng phải tự suy luận rằng các tên này liên quan đến nhau.

Một cổng thông tin hữu ích cần có danh mục thực thể, metadata đủ tin cậy và các liên kết dẫn đến nguồn gốc thông tin. **Cổng là điểm khám phá; repository, CI/CD và hệ thống quan sát vẫn có thể là nguồn dữ liệu gốc** của từng loại thông tin.

### 2.2. Phân tán quyền sở hữu: “Ai chịu trách nhiệm?” không có câu trả lời rõ ràng

Một repository có người tạo, người duyệt pull request, người quản trị quyền truy cập và một nhóm vận hành. Những vai trò đó có thể khác với **nhóm chịu trách nhiệm dài hạn cho dịch vụ**.

Phân biệt các khái niệm:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Service owner** (nhóm sở hữu dịch vụ) | Ai chịu trách nhiệm về vòng đời, chất lượng và sự duy trì của dịch vụ? | `team-checkout` |
| **Code maintainer/reviewer** | Ai thường bảo trì mã và đánh giá thay đổi? | Nhóm reviewer được cấu hình trong repository |
| **On-call responder** | Ai đang trực để tiếp nhận sự cố ở thời điểm này? | Người trực trong lịch phân ca |
| **Access administrator** | Ai có quyền cấp hoặc thu hồi quyền trên công cụ? | Quản trị viên nền tảng hoặc bảo mật |
| **Business stakeholder** | Ai đại diện cho nhu cầu nghiệp vụ và mức ưu tiên? | Chủ sản phẩm thanh toán |

Nếu không xác định owner, những câu hỏi như “ai duyệt nâng cấp?”, “ai cập nhật runbook?” hoặc “ai phản hồi khi có lỗ hổng bảo mật?” sẽ bị chuyển qua nhiều nhóm. Trách nhiệm dễ bị đứt đoạn khi nhân sự thay đổi hoặc khi một dự án chuyển từ giai đoạn xây dựng sang vận hành.

Metadata `spec.owner` trong Backstage Software Catalog biểu diễn **mối quan hệ sở hữu được tổ chức khai báo**. Nó hỗ trợ khám phá và điều phối trách nhiệm, nhưng **không tự cấp quyền**, không thay thế RBAC, lịch trực hoặc quy trình phê duyệt. Cần thiết kế quản lý danh tính và phân quyền riêng cho portal và các hệ thống được tích hợp.

### 2.3. Phân tán công cụ: cùng một tác vụ phải qua nhiều giao diện

Vòng đời một dịch vụ thường trải qua:

```mermaid
flowchart LR
    A[Khởi tạo dự án] --> B[Viết mã và review]
    B --> C[Build và kiểm thử]
    C --> D[Triển khai]
    D --> E[Quan sát và xử lý sự cố]
    E --> F[Cập nhật tài liệu]
    F --> B
```

Mỗi bước có thể thuộc một hệ thống với tài khoản, cách đặt tên, cấu trúc phân quyền và cách điều hướng riêng. Người mới cần học không chỉ cách dùng công cụ mà còn **cách tìm đúng tài nguyên trong từng công cụ**. Khi nhiều nhóm tự xây script và tài liệu hướng dẫn riêng, cùng một nhiệm vụ như tạo dịch vụ mới có thể dẫn đến các kết quả rất khác nhau.

Hệ quả là *context switching* (chuyển ngữ cảnh liên tục), quy trình thủ công lặp lại, khả năng bỏ sót bước bảo mật và khó duy trì một chuẩn kỹ thuật chung. Mục tiêu của developer portal là tạo một điểm xuất phát thống nhất, kết nối các công cụ và tự động hóa những luồng thao tác được lựa chọn. Không nhất thiết phải đưa mọi chức năng của từng công cụ vào portal.

## 3. Tác động lên công việc hằng ngày

Ba dạng phân mảnh thường cùng xuất hiện, khiến một vấn đề nhỏ kéo theo nhiều bước tìm kiếm và xác nhận.

| Tình huống | Khi thông tin bị phân mảnh | Kết quả mong muốn |
| --- | --- | --- |
| Một kỹ sư mới tiếp quản dịch vụ | Hỏi đồng nghiệp để tìm repo, dashboard, môi trường và runbook | Mở trang dịch vụ, đọc mô tả, owner, tài liệu và các liên kết liên quan |
| Nhận cảnh báo sản xuất | Không rõ tên triển khai tương ứng với dịch vụ và nhóm nào | Đi từ thực thể dịch vụ tới nhóm sở hữu, dashboard và runbook |
| Tạo một API mới | Tự sao chép dự án cũ, thiết lập CI và tài liệu bằng tay | Chọn một mẫu đã thống nhất, nhập tham số, nhận cấu trúc dự án ban đầu |
| Đánh giá một thay đổi kiến trúc | Không rõ các dịch vụ phụ thuộc hoặc API liên quan | Tra cứu mối quan hệ đã khai báo giữa các thực thể |
| Rà soát tiêu chuẩn kỹ thuật | Thiếu danh sách dịch vụ và dữ liệu owner/lifecycle nhất quán | Lọc catalog theo nhóm, loại dịch vụ, giai đoạn vòng đời |

Những tổn thất có thể quan sát gồm thời gian tìm đúng người, thời gian đưa lập trình viên mới vào dự án, số bước thủ công để tạo dịch vụ, thời gian phản hồi sự cố và số thành phần không có người chịu trách nhiệm. Không nên gán sẵn các con số cải thiện: cần đo đường cơ sở của chính tổ chức trước khi triển khai.

## 4. Gốc rễ không chỉ nằm ở việc thiếu một công cụ mới

Các nguyên nhân phổ biến có thể nhóm thành bốn lớp:

1. **Thiếu mô hình phần mềm thống nhất.** Không có danh sách chuẩn cho dịch vụ, website, thư viện, API, hệ thống và đội nhóm; mỗi công cụ dùng một định danh khác nhau.
2. **Thiếu trách nhiệm duy trì metadata.** Có thông tin lúc tạo dự án nhưng không ai cập nhật khi repo đổi tên, hệ thống ngừng hoạt động hoặc ownership chuyển nhóm.
3. **Công cụ được triển khai theo từng nhu cầu cục bộ.** Các nhóm chọn CI, dashboard, wiki hoặc script riêng mà không có trải nghiệm liên thông cho người dùng.
4. **Quy trình tự phục vụ chưa được chuẩn hóa.** Tạo dự án, đăng ký dịch vụ, cấp tài nguyên hay công bố tài liệu phụ thuộc vào người có kinh nghiệm và các bước làm bằng tay.

Một trang tổng hợp đường dẫn có thể giảm thời gian tìm kiếm ban đầu, nhưng khó giải quyết những nguyên nhân này nếu nó không có mô hình thực thể, cơ chế duy trì dữ liệu và quy trình phối hợp rõ ràng.

## 5. Backstage giải quyết phần nào của bài toán?

Backstage là nền tảng để xây dựng **developer portal**. Trong phạm vi module `DEVOPS_BACKSTAGE`, portal được hình dung như trải nghiệm tự phục vụ kết hợp các khả năng sau:

| Khả năng | Vai trò trong bài toán | Điều kiện để hữu ích |
| --- | --- | --- |
| **Software Catalog** | Mô hình hóa, tìm kiếm và liên kết các thực thể phần mềm, nhóm, hệ thống, API | Có metadata, định danh và quy trình duy trì đáng tin cậy |
| **Metadata sở hữu** | Hiển thị ai chịu trách nhiệm, trạng thái vòng đời, loại thành phần và các quan hệ | Team/Group được định nghĩa rõ và cập nhật khi đổi tổ chức |
| **Software Templates** | Cung cấp luồng khởi tạo, cấu hình và đăng ký dự án theo mẫu | Template thể hiện chuẩn thực sự được duy trì, có quyền phù hợp |
| **TechDocs** | Đưa tài liệu kỹ thuật đến cùng ngữ cảnh với thực thể phần mềm | Nội dung tài liệu có người chịu trách nhiệm và được xuất bản đúng quy trình |
| **Plugin và tích hợp DevOps** | Hiển thị hoặc liên kết trạng thái Git, CI/CD, triển khai, giám sát và các công cụ khác | Tích hợp có cấu hình, phân quyền và cách xử lý lỗi rõ ràng |
| **Danh tính và bảo mật** | Xác thực người dùng, áp dụng chính sách truy cập và kiểm soát hành động | Có mô hình danh tính, phân quyền và quản lý bí mật thích hợp |

Một mô hình kết nối khái niệm:

```mermaid
flowchart TB
    Dev[Lập trình viên] --> Portal[Backstage Developer Portal]
    Portal --> Catalog[Software Catalog]
    Portal --> Templates[Software Templates]
    Portal --> TechDocs[TechDocs]
    Portal --> Plugins[Plugins và tích hợp]
    Repo[Repository và metadata] --> Catalog
    Repo --> TechDocs
    Templates --> Repo
    Plugins --> Tools[Git, CI/CD, triển khai, quan sát]
    Catalog --- Groups[Nhóm sở hữu và quan hệ phần mềm]
```

Sơ đồ thể hiện các vai trò điển hình, không phải luồng dữ liệu bắt buộc của mọi bản cài đặt. Ví dụ, template có thể tạo repository và đăng ký thực thể, còn tài liệu TechDocs có thể được xây dựng trong một pipeline riêng tùy kiến trúc triển khai.

### 5.1. Software Catalog: một bản đồ dịch vụ có ngữ cảnh

Catalog giúp trả lời các câu hỏi “có những gì?”, “thuộc nhóm nào?” và “liên quan đến nhau như thế nào?”. Các loại thực thể thường gặp gồm:

- `Component`: một thành phần phần mềm như backend service, website hoặc thư viện.
- `API`: giao diện được cung cấp hoặc tiêu thụ bởi thành phần phần mềm.
- `System`: nhóm các thành phần hợp tác để thực hiện một chức năng lớn hơn.
- `Domain`: phạm vi nghiệp vụ hoặc kỹ thuật dùng để phân nhóm các hệ thống.
- `Group` và `User`: nhóm và người trong tổ chức, phục vụ hiển thị quan hệ trách nhiệm.
- `Resource`: tài nguyên hạ tầng như cơ sở dữ liệu hoặc hàng đợi, khi tổ chức chọn mô hình hóa chúng.

Không phải thực thể nào cũng cần khai báo mọi quan hệ ngay từ đầu. Chọn dữ liệu tối thiểu có thể quản trị và chỉ mở rộng khi có nhu cầu tra cứu rõ ràng.

### 5.2. Software Templates: chuẩn hóa thao tác lặp lại

Một template có thể hướng dẫn người dùng nhập tên dự án, nhóm sở hữu và tham số cần thiết, sau đó tạo cấu trúc repository hoặc thực hiện các bước tự động hóa đã cấu hình. Giá trị nằm ở **quy trình có thể lặp lại**, chẳng hạn tạo kèm cấu hình kiểm thử, tệp metadata và khung tài liệu chuẩn.

Tuy nhiên, template không bảo đảm mọi dịch vụ cũ tự trở nên nhất quán; cần có chiến lược tiếp nhận những dịch vụ đã tồn tại và bảo trì các template khi tiêu chuẩn thay đổi.

### 5.3. TechDocs và plugin: thông tin đi cùng thực thể

TechDocs giúp người dùng đọc hướng dẫn kỹ thuật trong ngữ cảnh trang của một thành phần. Một plugin có thể bổ sung trạng thái pipeline hoặc liên kết tới hệ thống quan sát tương ứng. Hai khả năng này tạo lợi ích khi liên kết giữa tài liệu, dashboard và thực thể **đúng và được duy trì**. Nếu đường dẫn đã hỏng hoặc metadata sai, việc hiển thị chúng trong một giao diện đẹp không giải quyết được vấn đề gốc.

## 6. Ví dụ: xác định owner cho `checkout-api`

Giả sử tổ chức thống nhất rằng `team-checkout` chịu trách nhiệm dài hạn về dịch vụ `checkout-api`. Trong Backstage, một thành phần có thể được mô tả bằng metadata khai báo như sau:

```yaml
# catalog-info.yaml trong repository checkout-api (ví dụ minh họa)
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Dịch vụ xử lý luồng thanh toán của đơn hàng
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  system: checkout
```

Các trường mang ý nghĩa:

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `kind: Component` | Xác định đây là thành phần phần mềm | Loại thực thể cần phù hợp mục đích |
| `metadata.name` | Định danh ổn định của thành phần trong catalog | Nên có quy ước đặt tên và tránh trùng lặp |
| `spec.type: service` | Phân loại thành phần là dịch vụ | Giá trị type là quy ước mà tổ chức duy trì |
| `spec.lifecycle: production` | Cho biết giai đoạn vòng đời được khai báo | Phải cập nhật khi thực tế thay đổi |
| `spec.owner` | Tham chiếu tới Group chịu trách nhiệm | Group đó cần được đăng ký/đồng bộ để điều hướng hữu ích |
| `spec.system` | Gắn thành phần vào hệ thống nghiệp vụ/kỹ thuật | Hệ thống `checkout` cần có định nghĩa phù hợp |

Một thực thể Group tương ứng có thể được khai báo hoặc đưa vào catalog qua cơ chế đồng bộ tổ chức:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-checkout
spec:
  type: team
  profile:
    displayName: Checkout Team
  children: []
```

Ví dụ chỉ minh họa **mô hình metadata**; để xuất hiện trong portal, các thực thể phải được Backstage đăng ký hoặc nạp qua provider và xử lý thành công. Giá trị `default` là namespace được dùng trong ví dụ; môi trường thực tế có thể có quy ước namespace khác. Trường `system: checkout` cũng cần được nhất quán với thực thể System tương ứng. Không đặt token, mật khẩu hoặc dữ liệu bí mật vào tệp catalog.

Khi trang `checkout-api` có owner và liên kết được cấu hình đầy đủ, người dùng có thể bắt đầu từ tên dịch vụ để biết nhóm phụ trách, tìm mã nguồn, tài liệu kỹ thuật, dashboard hoặc pipeline. Backstage đóng vai trò **điểm nối ngữ cảnh**; việc chỉnh sửa mã, triển khai hay xử lý cảnh báo vẫn tuân theo quyền và quy trình của công cụ liên quan.

## 7. Thiết kế một “nguồn sự thật” có thể duy trì

Cụm từ *single source of truth* thường gây hiểu nhầm rằng mọi dữ liệu phải được sao chép về một cơ sở dữ liệu trung tâm. Với developer portal, cách tiếp cận thực tế hơn là **một điểm khám phá thống nhất, nhiều nguồn dữ liệu có thẩm quyền**:

- Repository hoặc catalog provider có thể là nguồn chuẩn cho định danh dịch vụ, metadata và liên kết.
- Hệ thống nhân sự/danh tính hoặc dữ liệu tổ chức có thể là nguồn chuẩn cho nhóm và thành viên.
- Hệ thống CI/CD là nguồn chuẩn cho trạng thái build và triển khai.
- Hệ thống giám sát là nguồn chuẩn cho metrics, log và cảnh báo.
- Repository tài liệu và quy trình xuất bản là nguồn chuẩn cho nội dung kỹ thuật.

Để các nguồn hoạt động cùng nhau, cần có **quy tắc sở hữu dữ liệu**. Ví dụ: khi đổi nhóm phụ trách, team chuyển giao phải cập nhật `spec.owner` trong cùng quy trình thay đổi; khi service ngừng chạy, trạng thái lifecycle phải được chỉnh sửa; khi dashboard chuyển vị trí, người sở hữu service hoặc tích hợp phải sửa liên kết.

Nên làm rõ từ đầu bốn câu hỏi quản trị:

1. Ai tạo bản ghi dịch vụ và ai có quyền sửa nó?
2. Thay đổi nào bắt buộc cập nhật metadata hoặc tài liệu?
3. Dữ liệu được kiểm tra tự động ở đâu: schema, tham chiếu owner, liên kết hay quy trình review?
4. Ai phát hiện và xử lý bản ghi lỗi thời, không có owner hoặc không còn tồn tại?

Nếu thiếu các quy tắc này, catalog dễ trở thành một danh bạ cũ khác. Nếu dữ liệu được duy trì gần với quy trình tạo, sửa và ngừng hoạt động của phần mềm, chất lượng sẽ bền vững hơn.

## 8. Ba hành trình tự phục vụ cần ưu tiên

### Hành trình A: tìm hiểu một dịch vụ đang tồn tại

Người dùng tìm `checkout-api` trong catalog, xác nhận mô tả và vòng đời, mở trang nhóm owner, đọc TechDocs, sau đó đi tới repository hoặc dashboard liên quan. Hành trình này kiểm tra chất lượng tìm kiếm, metadata và liên kết giữa các công cụ.

**Tiêu chí đạt:** một kỹ sư không quen dự án có thể xác định đúng nhóm chịu trách nhiệm và tìm được hướng dẫn chính mà không cần hỏi qua nhiều kênh chat.

### Hành trình B: tạo dịch vụ mới theo chuẩn tổ chức

Người dùng chọn Software Template phù hợp, nhập tên dịch vụ, owner và các tham số cần thiết. Workflow tự động hóa tạo bộ khung dự án; quy trình đăng ký đưa thành phần vào catalog; hướng dẫn ban đầu chỉ ra bước kiểm thử, triển khai và viết tài liệu.

**Tiêu chí đạt:** dự án mới có định danh và owner rõ ràng, có các thành phần cơ bản đúng tiêu chuẩn, đồng thời người dùng biết bước tiếp theo để đưa dự án vào vận hành. Các hành động nhạy cảm vẫn phải tuân theo quyền truy cập và phê duyệt được thiết kế.

### Hành trình C: ứng phó một sự cố

Từ tên dịch vụ xuất hiện trong cảnh báo, người trực mở catalog để xác nhận hệ thống và owner, truy cập dashboard hoặc runbook, rồi chuyển sang công cụ quan sát để điều tra. Nếu dữ liệu đáng tin cậy, việc tìm người và tìm tài liệu sẽ ít phụ thuộc hơn vào trí nhớ cá nhân.

**Tiêu chí đạt:** thông tin trên trang dịch vụ dẫn tới đúng đầu mối và đúng nguồn vận hành; mọi thay đổi khắc phục sự cố được thực hiện qua hệ thống có thẩm quyền.

## 9. Cách bắt đầu triển khai để giải đúng nhu cầu

Một chương trình áp dụng Backstage có thể bắt đầu hẹp rồi mở rộng:

| Giai đoạn | Việc cần thực hiện | Kết quả có thể kiểm tra |
| --- | --- | --- |
| **Khảo sát** | Liệt kê các câu hỏi mất nhiều thời gian nhất; chọn một nhóm dịch vụ đại diện | Có hành trình hiện tại, điểm nghẽn và số đo ban đầu |
| **Chuẩn hóa metadata** | Thống nhất tên, loại, lifecycle, owner và quy tắc tham chiếu | Các dịch vụ mẫu có bản ghi catalog và owner có thể truy cập |
| **Kết nối tài liệu/công cụ** | Thêm liên kết repository, TechDocs, CI/CD, dashboard theo nhu cầu ưu tiên | Người dùng hoàn thành được hành trình tìm hiểu dịch vụ |
| **Thêm tự phục vụ** | Xây một Software Template cho trường hợp tạo dự án thường gặp | Dự án mới được tạo nhất quán và đăng ký được vào catalog |
| **Vận hành và mở rộng** | Rà soát dữ liệu lỗi thời, kiểm soát quyền, theo dõi mức sử dụng và phản hồi | Chất lượng thông tin được duy trì khi số dịch vụ tăng |

Không nên bắt đầu bằng việc tích hợp mọi công cụ chỉ vì có plugin. Mỗi tích hợp cần trả lời một câu hỏi cụ thể của người dùng và có người chịu trách nhiệm vận hành. Chẳng hạn, nếu vấn đề lớn nhất là không tìm được owner, chuẩn hóa ownership và catalog có thể tạo ra giá trị trước khi đầu tư vào một bảng điều khiển triển khai phức tạp.

**Khía cạnh bảo mật:** portal tập hợp các liên kết và thao tác có giá trị, vì vậy cần xác thực phù hợp, kiểm soát truy cập, quản lý thông tin nhạy cảm và phân quyền cho các hành động tự động hóa. Không được suy ra rằng người có thể xem một bản ghi catalog cũng có quyền triển khai hoặc đọc bí mật của dịch vụ đó.

## 10. Đo lường hiệu quả bằng chỉ số thực tế

Tăng số lượng plugin hoặc số trang dịch vụ chưa chứng minh trải nghiệm tốt hơn. Nên đo cả **độ phủ dữ liệu** và **khả năng hoàn thành công việc**.

| Chỉ số | Cách định nghĩa gợi ý | Điều cần chú ý |
| --- | --- | --- |
| Tỷ lệ dịch vụ có owner hợp lệ | Số dịch vụ đang quản lý có owner tham chiếu được / tổng số dịch vụ trong phạm vi | Phải định nghĩa rõ danh sách dịch vụ gốc để tránh mẫu số sai |
| Tỷ lệ metadata được cập nhật | Số bản ghi được kiểm tra và xác nhận trong chu kỳ / tổng số bản ghi thuộc phạm vi | “Có trường dữ liệu” không đồng nghĩa với “dữ liệu đúng” |
| Thời gian tìm owner và runbook | Thời gian người tham gia hoàn thành bài tra cứu mẫu | Đo cùng tác vụ trước và sau thay đổi |
| Thời gian khởi tạo dịch vụ | Từ lúc bắt đầu quy trình tới khi có repository/cấu trúc ban đầu theo chuẩn | Phân biệt thời gian tạo khung với thời gian sẵn sàng production |
| Tỷ lệ dùng template | Số dịch vụ mới tạo qua template / tổng số dịch vụ mới cùng loại | Cần xem thêm số trường hợp phải sửa thủ công sau tạo |
| Mức độ thành công của hành trình | Tỷ lệ người dùng tìm được thông tin hoặc hoàn tất tác vụ tự phục vụ | Kết hợp quan sát thực tế và phản hồi người dùng |

Ví dụ, nếu một nhóm có 20 dịch vụ trong phạm vi thử nghiệm và 15 dịch vụ có owner hợp lệ, tỷ lệ bao phủ owner là `15 / 20 = 75%`. Đây chỉ là **ví dụ minh họa phép đo**, không phải số liệu về hiệu quả của Backstage. Mục tiêu tiếp theo là xác định năm bản ghi còn thiếu và lý do chưa thể gán owner, thay vì chỉ báo cáo tỷ lệ.

## 11. Những ngộ nhận và sai lầm thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Cài Backstage là có ngay bản đồ toàn bộ hệ thống.” | Catalog cần dữ liệu được khai báo, thu thập hoặc đồng bộ; chất lượng phụ thuộc vào nguồn và quy trình vận hành. |
| “`spec.owner` cho biết ai đang trực sự cố hoặc ai có quyền production.” | Owner thể hiện trách nhiệm được khai báo; lịch trực và quyền truy cập là các khái niệm khác. |
| “Càng nhiều plugin càng tốt.” | Chỉ tích hợp khi giúp giải quyết hành trình cụ thể; plugin cũng cần bảo trì, cấu hình và kiểm soát truy cập. |
| “Chỉ cần đăng ký metadata một lần.” | Dịch vụ thay đổi liên tục; cần cập nhật khi đổi owner, lifecycle, phụ thuộc hoặc liên kết. |
| “Portal thay thế Git, CI/CD, monitoring và tài liệu nguồn.” | Portal chủ yếu tổ chức trải nghiệm, dẫn đường và kết nối; nhiều thao tác và dữ liệu gốc vẫn nằm ở công cụ chuyên trách. |
| “Template bảo đảm mọi dự án đều chuẩn mãi mãi.” | Template chuẩn hóa lúc tạo; kiểm soát vòng đời, cập nhật và tuân thủ về sau vẫn cần quy trình riêng. |

## 12. Bài tập áp dụng: thiết kế điểm bắt đầu cho một dịch vụ

Chọn một dịch vụ giả định hoặc một dịch vụ được phép sử dụng trong môi trường học tập. Hoàn thiện bảng sau:

| Câu hỏi khảo sát | Thông tin cần điền |
| --- | --- |
| Dịch vụ có tên chuẩn nào? | Tên ổn định trong catalog và các tên khác đang được dùng |
| Ai sở hữu dịch vụ? | Tên Group, đầu mối cập nhật metadata và quy tắc chuyển giao |
| Dịch vụ thuộc hệ thống nào? | Tên System và những quan hệ quan trọng cần thể hiện |
| Người mới bắt đầu ở đâu? | Trang catalog, tài liệu giới thiệu, repository và hướng dẫn chạy cục bộ |
| Khi có sự cố thì mở gì? | Runbook, dashboard, nơi xem log/tracing và lịch trực nếu có |
| Tạo dịch vụ tương tự bằng cách nào? | Template hoặc các bước hiện có cần được chuẩn hóa |
| Dữ liệu nào có thể lỗi thời? | Owner, lifecycle, đường dẫn tài liệu, dashboard, trạng thái hệ thống |

Từ kết quả đó, hãy phác thảo một trang catalog tối thiểu cho dịch vụ và chọn **một hành trình** cần cải thiện trước. Đặt một tiêu chí đo được, chẳng hạn: “Kỹ sư mới tìm được owner và runbook trong một bài kiểm tra tra cứu mà không cần hỏi đồng nghiệp.” Sau đó chỉ ra ai chịu trách nhiệm cập nhật từng loại thông tin.

## 13. Những điểm cần nắm

Sự phân mảnh làm tổ chức tốn công **tìm đúng thông tin, xác định đúng người và điều hướng giữa các công cụ**. Software Catalog giúp mô hình hóa thực thể và ownership; TechDocs đưa tài liệu vào ngữ cảnh dịch vụ; Software Templates chuẩn hóa những bước khởi tạo lặp lại; plugin kết nối các hệ thống DevOps cần thiết. Để một portal hữu ích lâu dài, tổ chức còn phải có quy ước metadata, quy trình duy trì dữ liệu, danh tính và phân quyền phù hợp, cùng các chỉ số phản ánh công việc thực tế của lập trình viên.

Kiến thức này là nền tảng để tiếp tục học cách xây dựng Software Catalog, phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai Backstage an toàn trong module `DEVOPS_BACKSTAGE`.
