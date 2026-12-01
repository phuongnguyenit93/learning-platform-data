# Tránh buộc mọi ứng dụng dùng chung một kiến trúc hoặc công nghệ

Một Internal Developer Platform (IDP) cần giúp các nhóm phát triển làm việc nhanh hơn thông qua những lộ trình chuẩn (golden paths). Tuy nhiên, nếu một lộ trình buộc mọi ứng dụng dùng cùng ngôn ngữ, framework, kiểu triển khai và mô hình dữ liệu, nền tảng có thể tạo ra nhiều trở ngại hơn lợi ích. Một API xử lý giao dịch, một worker xử lý sự kiện, một tác vụ batch và một ứng dụng web có những yêu cầu khác nhau về độ trễ, khả năng mở rộng, trạng thái, lưu trữ và vận hành.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình được tổ chức hỗ trợ. Golden path cần chuẩn hóa những năng lực chung như danh tính, bảo mật, metadata, kiểm tra chất lượng, triển khai và khả năng quan sát, đồng thời cho phép mỗi loại ứng dụng chọn kiến trúc và công nghệ phù hợp. Mục tiêu là tạo ra cách làm được hỗ trợ và có thể lặp lại, chứ không biến một lựa chọn kỹ thuật thành quy tắc duy nhất cho mọi bài toán.

## 1. Vì sao không nên ép mọi ứng dụng vào một kiến trúc?

Các ứng dụng khác nhau được tạo ra để giải quyết những vấn đề khác nhau. Một dịch vụ HTTP cần phản hồi request trong thời gian ngắn; một consumer có thể xử lý sự kiện theo lô; một job batch chạy theo lịch và có thể cần nhiều giờ; một hệ thống dữ liệu có thể tối ưu cho thông lượng đọc/ghi hoặc xử lý song song.

Nếu tất cả phải dùng cùng một framework, runtime hoặc mô hình triển khai, nhóm phát triển có thể gặp những vấn đề sau:

- **Sai lệch với đặc tính tải:** framework phù hợp với request/response có thể không phù hợp với xử lý dữ liệu lớn hoặc tác vụ chạy theo lịch.
- **Phức tạp không cần thiết:** ứng dụng đơn giản phải mang theo nhiều thành phần, thư viện và quy trình vốn chỉ cần cho một loại workload khác.
- **Khó khai thác năng lực chuyên biệt:** một số công nghệ có lợi thế rõ ràng về xử lý sự kiện, truy vấn dữ liệu, giao diện hoặc tính toán song song.
- **Tăng rủi ro chuyển đổi:** buộc ứng dụng hiện hữu viết lại chỉ để tuân theo stack mới có thể làm gián đoạn sản phẩm và tạo lỗi.
- **Tạo đường đi ngoài nền tảng:** khi golden path không phù hợp, nhóm có thể tự xây pipeline, cấp tài nguyên bằng tài khoản riêng hoặc bỏ qua kiểm soát.
- **Tập trung rủi ro vào một stack:** một lỗi nghiêm trọng hoặc thay đổi lớn của công nghệ được dùng chung có thể ảnh hưởng đến nhiều hệ thống cùng lúc.

Điều này không có nghĩa tổ chức nên để mỗi nhóm tự chọn mọi thứ. Quá nhiều lựa chọn thiếu kiểm soát sẽ làm tăng chi phí hỗ trợ, khó tuyển dụng và luân chuyển nhân sự, tạo ra nhiều cách vận hành và làm giảm khả năng tái sử dụng. Bài toán là xác định phần nào cần thống nhất, phần nào được phép khác nhau và ai chịu trách nhiệm cho mỗi lựa chọn.

## 2. Golden path là lộ trình được hỗ trợ, không phải khuôn kiến trúc duy nhất

Golden path là cách làm được khuyến nghị cho một nhu cầu hoặc loại workload phổ biến. Nó kết hợp template, cấu hình mặc định, công cụ, kiểm tra, tài liệu và quy trình vận hành để nhóm có thể bắt đầu nhanh mà không phải tự ghép mọi thành phần.

Một golden path tốt có các đặc điểm:

- Giải quyết một công việc hoặc archetype cụ thể.
- Có cấu hình mặc định được kiểm tra và có chủ sở hữu.
- Tích hợp những kiểm soát bắt buộc của tổ chức.
- Nêu rõ các lựa chọn được hỗ trợ và giới hạn của chúng.
- Có hướng dẫn phát triển, triển khai, quan sát và khôi phục.
- Có phiên bản, lộ trình nâng cấp và cách yêu cầu ngoại lệ.

Golden path không cần quy định mọi quyết định bên trong ứng dụng. Ví dụ, một lộ trình cho dịch vụ HTTP có thể quy định cách cấp danh tính workload, khai báo ownership, phát hành artifact, kiểm tra lỗ hổng, cung cấp telemetry và triển khai an toàn. Trong phạm vi đó, nhóm có thể chọn một trong vài runtime hoặc framework được hỗ trợ, miễn đáp ứng hợp đồng và yêu cầu vận hành.

### 2.1. Phân biệt guardrail, mặc định khuyến nghị và lựa chọn

Một cách thiết kế rõ ràng là chia quy tắc của nền tảng thành ba lớp:

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| **Guardrail bắt buộc** | Điều kiện phải đáp ứng vì liên quan đến bảo mật, tuân thủ hoặc độ tin cậy | Xác thực workload, quản lý secrets, owner, quét artifact, giới hạn quyền |
| **Mặc định khuyến nghị** | Cách làm được hỗ trợ tốt và nên dùng khi không có lý do khác | Một runtime LTS, cấu hình logging chuẩn, health endpoint hoặc chiến lược rollout mặc định |
| **Lựa chọn có hỗ trợ** | Những phương án đã được đánh giá và có hướng dẫn vận hành | Một số ngôn ngữ, framework, loại database hoặc mô hình xử lý được hỗ trợ |

Sự phân biệt này giúp người dùng hiểu điều gì là bắt buộc, điều gì có thể thay đổi và điều gì cần đánh giá thêm. Nếu mọi mặc định đều được trình bày như chính sách bắt buộc, nhóm sẽ khó phân biệt rủi ro thật với sở thích kỹ thuật.

### 2.2. Chuẩn hóa hợp đồng thay vì đồng nhất cách triển khai

Các ứng dụng có thể khác ngôn ngữ và kiến trúc nhưng vẫn tuân theo những hợp đồng chung:

- Có định danh dịch vụ, nhóm sở hữu và metadata trong service catalog.
- Có quy trình build, kiểm tra và tạo artifact có thể truy vết.
- Nhận danh tính workload và quyền truy cập theo nguyên tắc tối thiểu.
- Quản lý cấu hình và secrets qua cơ chế được tổ chức hỗ trợ.
- Xuất telemetry và thông tin sức khỏe theo chuẩn tích hợp.
- Có chiến lược triển khai, rollback và quản lý vòng đời.
- Có tài liệu hỗ trợ, runbook và người chịu trách nhiệm.

Những hợp đồng này tạo tính nhất quán ở ranh giới giữa ứng dụng với nền tảng. Bên trong ranh giới, mỗi workload vẫn có thể dùng cấu trúc mã nguồn, framework hoặc mô hình giao tiếp phù hợp.

## 3. Bắt đầu từ workload và yêu cầu, không bắt đầu từ tên công nghệ

Trước khi tạo golden path, hãy hiểu đặc tính của ứng dụng. Cùng một ngôn ngữ có thể được dùng cho nhiều workload rất khác nhau; ngược lại, nhiều ngôn ngữ có thể đáp ứng cùng một loại workload.

### 3.1. Những câu hỏi cần khám phá

Khi làm việc với nhóm ứng dụng, hãy tìm hiểu:

- Ứng dụng nhận request đồng bộ, xử lý sự kiện, chạy theo lịch hay thực hiện tác vụ nền?
- Độ trễ, thông lượng và khả năng tăng tải cần đạt là gì?
- Công việc có trạng thái kéo dài, cần checkpoint hoặc có thể chạy lại không?
- Dữ liệu được đọc/ghi theo mô hình nào? Có yêu cầu nhất quán, lưu giữ hoặc phân loại dữ liệu không?
- Ứng dụng cần mở rộng ngang, scale theo queue depth hay chạy với tài nguyên cố định?
- Có yêu cầu về mạng, vùng triển khai, GPU, bộ nhớ hoặc phần cứng đặc thù không?
- Cần giao tiếp với những dịch vụ và hệ thống nào?
- Nhóm hiện có năng lực vận hành, kinh nghiệm và công cụ gì?
- Thời gian hỗ trợ của công nghệ, lộ trình nâng cấp và mức độ trưởng thành của hệ sinh thái ra sao?

Các câu trả lời nên được ghi thành yêu cầu có thể đánh giá, ví dụ “p95 dưới 200 ms ở mức tải xác định” hoặc “có thể xử lý lại sự kiện mà không tạo giao dịch trùng”. Những yêu cầu cụ thể hữu ích hơn phát biểu chung như “cần công nghệ nhanh” hoặc “muốn dùng framework hiện đại”.

### 3.2. Phân loại theo archetype

Archetype là một nhóm workload có đặc tính và nhu cầu vận hành tương tự. Đây là cơ sở tốt để tạo các golden path khác nhau.

| Archetype | Đặc tính công việc | Mối quan tâm kiến trúc |
|---|---|---|
| Dịch vụ HTTP/API | Nhận request và trả response | Độ trễ, concurrency, timeout, rate limit, health check và scale theo tải |
| Event-driven worker | Nhận và xử lý message/event | Delivery semantics, idempotency, retry, dead-letter queue và backpressure |
| Batch hoặc scheduled job | Chạy theo lịch hoặc xử lý tập dữ liệu | Thời lượng chạy, checkpoint, retry, dữ liệu đầu vào/đầu ra và giới hạn tài nguyên |
| Web frontend | Phục vụ giao diện cho người dùng | Build assets, CDN, cache, bảo mật trình duyệt và chiến lược phát hành |
| Data processing pipeline | Biến đổi và di chuyển dữ liệu | Schema evolution, chất lượng dữ liệu, lineage, thông lượng và khả năng chạy lại |
| Stateful service | Duy trì trạng thái hoặc dữ liệu lâu dài | Backup, recovery, storage, migration và nhất quán |
| ML inference hoặc compute workload | Thực hiện tính toán chuyên biệt hoặc suy luận mô hình | GPU/accelerator, model artifact, latency, scaling và quản lý phiên bản |
| Ứng dụng legacy | Chạy trên runtime hoặc nền tảng cũ | Tương thích, cô lập, bảo mật, quan sát và lộ trình hiện đại hóa |

Một ứng dụng có thể thuộc nhiều archetype. Ví dụ, hệ thống thương mại điện tử có API, worker xử lý đơn hàng, job đối soát và frontend. Không nhất thiết ép toàn bộ thành một đơn vị triển khai; mỗi thành phần có thể đi theo lộ trình phù hợp nhưng vẫn liên kết trong service catalog và quy trình phát hành chung.

### 3.3. Tránh phân loại quá chi tiết

Nếu mỗi ứng dụng được xem là một archetype riêng, đội nền tảng sẽ phải duy trì quá nhiều template. Nếu chỉ có một archetype duy nhất, những khác biệt quan trọng sẽ bị che khuất.

Hãy nhóm các workload dựa trên khác biệt thực sự về cách xây dựng, triển khai hoặc vận hành. Một biến thể chỉ thay đổi tên dịch vụ hoặc một vài tham số không cần tạo thành golden path mới; nó có thể là cấu hình của một lộ trình hiện có.

## 4. Chọn công nghệ dựa trên yêu cầu và tổng chi phí sở hữu

Một công nghệ phù hợp không chỉ được đánh giá bằng hiệu năng hoặc mức độ phổ biến. Tổ chức cần cân nhắc khả năng vận hành trong nhiều năm, kỹ năng của đội ngũ, bảo mật, tích hợp và chi phí chuyển đổi.

### 4.1. Ma trận đánh giá công nghệ

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Mức phù hợp kỹ thuật | Công nghệ có đáp ứng latency, throughput, consistency, resource và scaling requirements không? |
| Độ trưởng thành | Có phiên bản ổn định, tài liệu, công cụ chẩn đoán và quy trình nâng cấp rõ không? |
| Bảo mật | Có bản vá, quy trình xử lý CVE, hỗ trợ identity, secrets và kiểm soát chuỗi cung ứng không? |
| Khả năng vận hành | Đội ngũ có thể triển khai, quan sát, backup, khôi phục và xử lý sự cố không? |
| Năng lực nhân sự | Có người đủ kỹ năng hoặc kế hoạch đào tạo và tuyển dụng phù hợp không? |
| Tích hợp | Có thể kết nối với CI/CD, service catalog, observability và hạ tầng hiện tại không? |
| Hệ sinh thái | Có thư viện, cộng đồng, hỗ trợ thương mại và lộ trình phát triển đáng tin cậy không? |
| Chi phí vòng đời | Chi phí license, hạ tầng, hỗ trợ, nâng cấp và bảo trì là bao nhiêu? |
| Khả năng thay thế | Có thể di chuyển dữ liệu, artifact hoặc workload nếu lựa chọn không còn phù hợp không? |

### 4.2. Tính đến tổng chi phí sở hữu (TCO)

TCO không chỉ là chi phí máy chủ hoặc license. Nó còn gồm thời gian kỹ sư xây dựng, vận hành, xử lý sự cố, cập nhật bảo mật, duy trì template, đào tạo và hỗ trợ người dùng.

Một stack mới có thể giảm chi phí runtime nhưng làm tăng số lượng công cụ và kỹ năng mà đội vận hành phải duy trì. Ngược lại, dùng một công nghệ phổ biến có thể giảm chi phí hỗ trợ nhưng không đáp ứng yêu cầu hiệu năng hoặc dữ liệu của một workload đặc thù.

Khi so sánh, hãy tính chi phí trên toàn vòng đời và ở quy mô sử dụng dự kiến. Không chọn công nghệ chỉ vì nhóm hiện tại đã quen dùng, cũng không chọn chỉ vì một benchmark đơn lẻ cho kết quả tốt.

### 4.3. Ưu tiên lựa chọn có thể được hỗ trợ lâu dài

Danh mục công nghệ được hỗ trợ nên có chủ sở hữu, phiên bản khuyến nghị, phiên bản còn được hỗ trợ, quy trình cập nhật và thời điểm kết thúc hỗ trợ. Đội nền tảng cần có khả năng xây dựng template, cung cấp tài liệu và xử lý sự cố cho mỗi lựa chọn đã công bố.

Nếu tổ chức chưa đủ năng lực vận hành một công nghệ, có thể cho phép nhóm thử nghiệm trong phạm vi giới hạn với trách nhiệm hỗ trợ rõ ràng. Không nên công bố nó như lựa chọn được hỗ trợ đầy đủ trước khi có năng lực thực tế.

## 5. Thiết kế nhiều golden path với phần lõi dùng chung

Thay vì tạo một template cho mọi thứ hoặc một template riêng cho từng ứng dụng, hãy thiết kế các lộ trình theo archetype và tái sử dụng năng lực nền tảng.

```mermaid
flowchart TD
    A[Developer chọn loại workload] --> B{Archetype phù hợp?}
    B -->|HTTP/API| C[Golden path API service]
    B -->|Event worker| D[Golden path event consumer]
    B -->|Batch| E[Golden path scheduled job]
    B -->|Frontend| F[Golden path web frontend]
    B -->|Legacy/đặc thù| G[Onboarding hoặc exception path]
    C --> H[Shared platform capabilities]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I[Identity, policy, catalog, CI/CD, observability]
    I --> J[Deploy and operate]
```

Mỗi golden path có thể có cấu hình và quy trình chuyên biệt, nhưng cùng dùng một số năng lực lõi:

- **Identity và access:** cấp danh tính workload, xác thực và phân quyền.
- **Service catalog:** đăng ký tên, owner, quan hệ và metadata.
- **Supply chain:** build, test, scan, ký và lưu artifact.
- **Policy và guardrails:** kiểm tra bảo mật, tài nguyên, tagging và quyền.
- **Delivery:** triển khai, rollout, rollback và quản lý môi trường.
- **Observability:** log, metric, trace, health và cảnh báo.
- **Support:** tài liệu, runbook, kênh hỗ trợ và quy trình sự cố.

Nhờ phần lõi dùng chung, đội nền tảng không phải duy trì toàn bộ hệ thống riêng cho từng công nghệ. Nhóm ứng dụng vẫn nhận được cấu hình phù hợp với workload của mình.

### 5.1. Ví dụ về các lộ trình khác nhau

| Golden path | Thành phần đặc thù | Phần dùng chung |
|---|---|---|
| API service | HTTP routing, request timeout, readiness/liveness, autoscaling theo tải | Identity, catalog, build/scan, deployment, telemetry |
| Event consumer | Consumer group, offset/ack, retry, dead-letter, idempotency | Identity, catalog, policy, artifact, deployment, telemetry |
| Batch job | Schedule, input/output contract, checkpoint, resource limit, retry window | Identity, catalog, secrets, artifact, audit và monitoring |
| Web frontend | Static build, asset versioning, CDN, browser security headers | Repository, CI/CD, policy, ownership, release history |
| Legacy application | Runtime compatibility, image hardening, network isolation, migration plan | Catalog, identity, vulnerability management, observability, support |

### 5.2. Dùng capability thay vì phụ thuộc vào một công cụ cụ thể

Năng lực nền tảng nên được mô tả theo kết quả cần cung cấp. Ví dụ, “quản lý secrets” là một capability; một công cụ secrets manager cụ thể chỉ là implementation. “Triển khai có rollback” là capability; Kubernetes, VM deployment hoặc một nền tảng serverless có thể thực hiện theo cách khác nhau.

Khi giao diện tự phục vụ gọi các API hoặc contract ổn định, đội nền tảng có thể thay implementation mà không bắt mọi ứng dụng thay đổi cùng lúc. Điều này giảm coupling và giúp tổ chức phát triển danh mục công nghệ có kiểm soát.

## 6. Ví dụ: cùng một sản phẩm, nhiều kiến trúc phù hợp

Giả sử sản phẩm quản lý đơn hàng có bốn thành phần:

1. `orders-api` nhận request từ ứng dụng khách hàng.
2. `orders-events-worker` xử lý sự kiện đơn hàng bất đồng bộ.
3. `daily-reconciliation` đối soát giao dịch theo lịch.
4. `orders-web` cung cấp giao diện quản trị.

Nếu ép cả bốn thành phần dùng cùng một kiểu triển khai, tổ chức có thể tạo ra sự phức tạp không cần thiết. Thay vào đó, mỗi thành phần dùng golden path riêng:

| Thành phần | Lựa chọn kiến trúc | Lý do |
|---|---|---|
| `orders-api` | Dịch vụ HTTP stateless, mở rộng theo request/concurrency | Phù hợp với giao tiếp đồng bộ và yêu cầu độ trễ |
| `orders-events-worker` | Event consumer, xử lý lặp an toàn và có dead-letter handling | Phù hợp với xử lý bất đồng bộ và khả năng retry |
| `daily-reconciliation` | Scheduled batch job, checkpoint và báo cáo kết quả | Phù hợp với công việc định kỳ, dữ liệu theo lô và thời lượng dài |
| `orders-web` | Frontend build thành static assets, phát hành qua CDN hoặc web hosting | Phù hợp với nội dung giao diện và cache phía người dùng |

Các thành phần có thể dùng ngôn ngữ hoặc framework khác nhau. Tuy nhiên, chúng vẫn cần tuân theo cùng yêu cầu về ownership, identity, secrets, artifact security, telemetry, môi trường và quản lý thay đổi.

```mermaid
flowchart LR
    U[Customer and operators] --> WEB[orders-web]
    WEB --> API[orders-api]
    API --> DB[(orders database)]
    API --> BUS[(event broker)]
    BUS --> WORKER[orders-events-worker]
    DB --> BATCH[daily-reconciliation]
    BATCH --> REPORT[(reconciliation results)]
```

Sơ đồ thể hiện quan hệ workload ở mức khái niệm. Mỗi thành phần có thể được triển khai và mở rộng độc lập theo golden path phù hợp. Service catalog liên kết chúng trong cùng một hệ thống sản phẩm, giúp người vận hành hiểu quan hệ phụ thuộc và owner.

## 7. Giữ các tiêu chuẩn chung ở ranh giới giữa ứng dụng và nền tảng

Khi cho phép đa dạng kiến trúc, tổ chức vẫn cần hợp đồng rõ để kiểm soát rủi ro. Những hợp đồng này nên tập trung vào cách ứng dụng tương tác với nền tảng và cách nền tảng quan sát, bảo vệ và vận hành workload.

### 7.1. Hợp đồng metadata và ownership

Mỗi workload cần có định danh ổn định, owner, loại workload, môi trường, lifecycle và criticality phù hợp. Quan hệ phụ thuộc nên được khai báo để đội vận hành biết phạm vi ảnh hưởng khi thay đổi.

Metadata không nên phụ thuộc vào tên framework hoặc cấu trúc repository cụ thể. Có thể dùng schema chung với trường mở rộng theo archetype.

### 7.2. Hợp đồng build và artifact

Mỗi golden path cần quy định cách tạo artifact có thể truy vết, kiểm tra và triển khai. Artifact có thể là container image, package, static bundle hoặc một định dạng khác phù hợp với workload.

Điều cần thống nhất là provenance, version, scan, ký hoặc xác minh nguồn gốc theo chính sách; không nhất thiết mọi ứng dụng phải đóng gói thành cùng một định dạng nếu cách đó không phù hợp.

### 7.3. Hợp đồng identity, secrets và network

Ứng dụng cần sử dụng cơ chế danh tính workload và quyền truy cập được tổ chức hỗ trợ. Secrets phải được lấy từ hệ thống chuyên dụng, có phân quyền và quy trình luân chuyển. Chính sách mạng cần xác định luồng giao tiếp được phép, nhưng có thể có profile khác nhau cho API công khai, worker nội bộ và batch job.

### 7.4. Hợp đồng observability

Các workload cần cung cấp đủ tín hiệu để vận hành và điều tra. Tuy nhiên, cách phát ra tín hiệu có thể khác nhau:

- API thường cần request rate, latency, error rate và saturation.
- Event consumer cần throughput, consumer lag, retry count và dead-letter count.
- Batch job cần thời gian chạy, số bản ghi xử lý, checkpoint và kết quả từng lần chạy.
- Frontend cần build/release status, client-side error và các chỉ số trải nghiệm phù hợp.

Nền tảng có thể chuẩn hóa cách gắn service ID, environment, version và trace context, đồng thời cung cấp dashboard theo archetype.

### 7.5. Hợp đồng vận hành và khôi phục

Mỗi loại workload cần định nghĩa health, deployment strategy, rollback hoặc recovery. Không nên áp dụng cùng một readiness check hoặc chiến lược restart cho mọi loại ứng dụng.

Ví dụ, API stateless có thể khởi động lại instance tương đối dễ dàng; batch job cần checkpoint để không xử lý lại toàn bộ dữ liệu; event consumer cần quản lý offset và idempotency để tránh tác động trùng.

## 8. Xử lý ứng dụng hiện hữu và trường hợp đặc thù

Không phải ứng dụng nào cũng phù hợp với golden path mới ngay lập tức. Hệ thống legacy có thể bị ràng buộc bởi phiên bản runtime, thư viện, thiết bị, hợp đồng dữ liệu hoặc yêu cầu nghiệp vụ. Một số workload đặc thù có thể cần công nghệ chưa nằm trong danh mục tiêu chuẩn.

### 8.1. Phân biệt adopt, adapt và exception

| Cách tiếp cận | Khi phù hợp | Ví dụ |
|---|---|---|
| Adopt | Ứng dụng phù hợp với golden path hiện có | Tạo API mới từ template dịch vụ HTTP |
| Adapt | Phần lớn lộ trình phù hợp nhưng cần cấu hình hoặc tích hợp bổ sung | Worker dùng broker khác nhưng vẫn áp dụng chung identity, build và observability contract |
| Exception | Có yêu cầu chính đáng chưa được lộ trình hỗ trợ | Workload cần GPU hoặc runtime chuyên biệt chưa có trong danh mục |
| Modernize | Ứng dụng cũ cần thay đổi theo từng giai đoạn | Chuyển dần từ VM sang container hoặc tách một thành phần batch |

Exception không nên đồng nghĩa với bỏ mọi kiểm soát. Một ngoại lệ cần nêu lý do, phạm vi, owner, rủi ro, biện pháp bù đắp và thời hạn xem xét lại. Những guardrail bắt buộc về bảo mật hoặc pháp lý vẫn phải được đáp ứng qua cách triển khai phù hợp.

### 8.2. Thiết kế quy trình xin ngoại lệ

Một quy trình ngoại lệ có thể gồm:

1. Nhóm mô tả workload, yêu cầu không được đáp ứng và lý do golden path hiện tại không phù hợp.
2. Cung cấp bằng chứng kỹ thuật hoặc nghiệp vụ, chẳng hạn yêu cầu latency, dữ liệu, phần cứng hoặc tương thích.
3. Xác định công nghệ đề xuất, người sở hữu và kế hoạch vận hành.
4. Đánh giá bảo mật, chi phí, khả năng hỗ trợ, rủi ro và phụ thuộc.
5. Xác định guardrail bắt buộc và biện pháp kiểm soát thay thế nếu có.
6. Ghi quyết định, thời hạn, điều kiện gia hạn và tiêu chí chuyển về lộ trình được hỗ trợ nếu phù hợp.

Không nên biến quy trình ngoại lệ thành một chuỗi phê duyệt dài cho mọi khác biệt nhỏ. Các lựa chọn đã được đánh giá và hỗ trợ có thể được đưa vào danh mục cấu hình để nhóm tự chọn mà không cần xin phép từng lần.

### 8.3. Không ép viết lại chỉ để đồng nhất stack

Với ứng dụng đang vận hành ổn định, chi phí và rủi ro viết lại có thể lớn hơn lợi ích của việc chuyển sang công nghệ chuẩn. Có thể tích hợp từng phần: đăng ký catalog, bổ sung ownership, đưa pipeline vào kiểm soát, thêm telemetry hoặc chuẩn hóa quản lý secrets trước.

Lộ trình hiện đại hóa nên dựa trên giá trị, rủi ro và thời điểm phù hợp. Việc thay đổi công nghệ cần có kế hoạch migration, kiểm thử tương thích, rollback và quản lý dữ liệu, không chỉ là thay template.

## 9. Quản trị danh mục golden path và công nghệ được hỗ trợ

Nhiều golden path chỉ bền vững khi có quy trình quản lý vòng đời. Mỗi lộ trình và lựa chọn công nghệ cần có người sở hữu, phạm vi hỗ trợ và cách thông báo thay đổi.

### 9.1. Công bố danh mục và mức hỗ trợ

Có thể phân loại lựa chọn thành:

| Mức hỗ trợ | Ý nghĩa |
|---|---|
| Recommended | Lựa chọn mặc định được khuyến nghị và có trải nghiệm đầy đủ |
| Supported | Được kiểm tra, có tài liệu và có nhóm chịu trách nhiệm hỗ trợ |
| Limited support | Chỉ hỗ trợ trong phạm vi hoặc điều kiện cụ thể |
| Experimental | Dành cho thử nghiệm có giới hạn; chưa cam kết hỗ trợ production |
| Deprecated | Không khuyến nghị cho dự án mới; có lộ trình thay thế |
| Retired | Đã kết thúc hỗ trợ; cần hoàn tất di chuyển hoặc ngừng sử dụng |

Mức hỗ trợ cần được công bố trong catalog cùng phiên bản runtime, framework hoặc template tương ứng. Không nên để người dùng suy ra mức hỗ trợ từ việc một template vẫn còn tồn tại.

### 9.2. Quản lý phiên bản và nâng cấp

Template và runtime có vòng đời riêng. Một template có thể dùng phiên bản framework cũ dù runtime vẫn còn được hỗ trợ. Do đó, cần theo dõi phiên bản từng thành phần, công bố thời hạn hỗ trợ và hướng dẫn nâng cấp.

Khi có phiên bản mới, đội nền tảng nên đánh giá tương thích, cập nhật template, kiểm tra golden path và cung cấp migration guidance. Với ứng dụng đang chạy, có thể dùng chính sách nâng cấp theo mức rủi ro hoặc criticality thay vì chuyển tất cả cùng lúc.

### 9.3. Duy trì số lượng lựa chọn ở mức có thể vận hành

Mỗi lựa chọn bổ sung tạo ra chi phí tài liệu, kiểm thử, hỗ trợ, bảo mật và nâng cấp. Trước khi thêm công nghệ mới, hãy xác định:

- Có use case nào chưa được lựa chọn hiện tại đáp ứng không?
- Lợi ích có đủ lớn và có thể kiểm chứng không?
- Có thể mở rộng một archetype hiện có thay vì tạo lộ trình mới không?
- Ai sở hữu template, runtime integration và hỗ trợ sự cố?
- Có cách loại bỏ lựa chọn cũ khi không còn người dùng không?

Không nên đo thành công bằng số lượng ngôn ngữ hoặc template. Một danh mục nhỏ nhưng được hỗ trợ tốt thường hữu ích hơn danh mục rộng mà người dùng không biết lựa chọn nào an toàn.

## 10. Đo lường mức độ phù hợp và chất lượng của golden path

Đo lường cần trả lời hai câu hỏi: lộ trình có giúp nhóm hoàn thành công việc tốt hơn không, và chi phí duy trì sự đa dạng công nghệ có nằm trong khả năng của tổ chức không?

| Khía cạnh | Chỉ số gợi ý | Cách diễn giải |
|---|---|---|
| Adoption | Số nhóm và dịch vụ sử dụng từng golden path | Cho biết mức tiếp nhận, cần đọc cùng bối cảnh workload |
| Time to first deploy | Thời gian từ khởi tạo đến triển khai đầu tiên | Đánh giá mức dễ bắt đầu |
| Self-service completion | Tỷ lệ workflow hoàn tất không cần can thiệp thủ công | Đánh giá chất lượng template và tích hợp |
| Developer experience | Mức dễ hoàn thành công việc và phản hồi định tính | Phát hiện điểm khó mà telemetry không thể hiện |
| Reliability | Tỷ lệ deploy thành công, rollback, incident và thời gian khôi phục | Đánh giá chất lượng vận hành theo archetype |
| Policy compliance | Tỷ lệ đáp ứng guardrail và số ngoại lệ | Đảm bảo đa dạng không làm suy giảm kiểm soát |
| Support cost | Ticket, thời gian hỗ trợ và effort duy trì theo lựa chọn công nghệ | Đánh giá chi phí danh mục |
| Upgrade health | Tỷ lệ workload ở phiên bản còn hỗ trợ | Theo dõi rủi ro từ công nghệ lỗi thời |

Không nên so sánh trực tiếp thời gian triển khai của API với batch job hoặc frontend. Hãy so sánh trong cùng archetype và xem xét yêu cầu đầu vào tương đương. Một workload mất nhiều thời gian hơn có thể do kiểm tra cần thiết hoặc tài nguyên lớn, không nhất thiết do golden path kém.

## 11. Những sai lầm thường gặp

- **Biến stack phổ biến thành stack bắt buộc:** lựa chọn hiện tại của một nhóm bị áp dụng cho mọi ứng dụng dù yêu cầu khác nhau.
- **Đồng nhất chuẩn hóa với đồng nhất công nghệ:** bỏ qua cơ hội chuẩn hóa hợp đồng, metadata, bảo mật và vận hành giữa nhiều stack.
- **Tạo quá nhiều golden path:** mỗi biến thể nhỏ có template riêng, làm tăng chi phí bảo trì và gây khó chọn lựa.
- **Để mọi thứ thành ngoại lệ:** không có danh mục lựa chọn được hỗ trợ khiến đội nền tảng không thể dự đoán chi phí vận hành.
- **Đánh giá công nghệ theo benchmark đơn lẻ:** bỏ qua kỹ năng, bảo mật, tích hợp, khả năng nâng cấp và TCO.
- **Ép ứng dụng legacy viết lại:** tạo rủi ro và chi phí lớn mà chưa chứng minh được giá trị.
- **Thiếu owner cho công nghệ được công bố:** người dùng chọn một lựa chọn nhưng không có nhóm chịu trách nhiệm khi gặp vấn đề.
- **Không quản lý vòng đời:** template và runtime cũ tiếp tục được tạo mới dù đã hết hỗ trợ.
- **Đo adoption mà bỏ qua kết quả:** nhiều nhóm dùng một template không có nghĩa lộ trình phù hợp hoặc giảm công sức.

## 12. Checklist thiết kế golden path linh hoạt

Trước khi công bố một golden path, hãy xác nhận:

- [ ] Đã xác định workload và công việc mà lộ trình phục vụ.
- [ ] Đã thu thập yêu cầu về hiệu năng, dữ liệu, scale, độ tin cậy và vận hành.
- [ ] Archetype phản ánh khác biệt thực sự, không chỉ khác tên công nghệ.
- [ ] Guardrail bắt buộc được tách khỏi mặc định khuyến nghị và lựa chọn tùy chọn.
- [ ] Các lựa chọn công nghệ đã được đánh giá về kỹ thuật, bảo mật, nhân lực và TCO.
- [ ] Những năng lực chung được cung cấp qua contract hoặc capability dùng lại.
- [ ] Template có phiên bản, tài liệu, ví dụ và nhóm sở hữu.
- [ ] Có hướng dẫn triển khai, quan sát, xử lý sự cố và khôi phục phù hợp với workload.
- [ ] Có quy trình ngoại lệ rõ ràng và biện pháp kiểm soát tương ứng.
- [ ] Ứng dụng hiện hữu có lộ trình adopt, adapt hoặc modernize phù hợp.
- [ ] Danh mục công nghệ có mức hỗ trợ và thời hạn vòng đời được công bố.
- [ ] Có chỉ số đánh giá trải nghiệm, độ tin cậy, tuân thủ và chi phí hỗ trợ.

Một IDP có nhiều golden path vẫn có thể tạo trải nghiệm nhất quán nếu các lộ trình cùng tuân theo hợp đồng nền tảng và những guardrail cần thiết. Khi bắt đầu từ đặc tính workload, giới hạn lựa chọn ở mức có thể hỗ trợ và cho phép ngoại lệ có trách nhiệm, tổ chức vừa giữ được tính linh hoạt kiến trúc vừa tránh để mỗi nhóm tự xây lại toàn bộ quy trình phát triển và vận hành.
