# Trách nhiệm của lập trình viên, nhóm nền tảng và nhóm bảo mật

> **Chương:** Tổng quan  
> **Mô-đun:** `DEVSECOPS_CONTAINER_SECURITY`

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao bảo mật container phải được chia trách nhiệm xuyên suốt quá trình **build → phân phối → triển khai → vận hành → ứng phó sự cố**.
2. Phân biệt phạm vi phụ trách và quyền ra quyết định của **lập trình viên**, **nhóm nền tảng (Platform/SRE/DevOps)** và **nhóm bảo mật (AppSec/CloudSec/SOC)**.
3. Áp dụng ma trận **RACI** để tránh khoảng trống trách nhiệm khi quét lỗ hổng, quản lý SBOM, bảo vệ registry, thực thi chính sách Pod và theo dõi runtime.
4. Thiết kế một quy trình bàn giao có bằng chứng, người chịu trách nhiệm và cách xử lý ngoại lệ rõ ràng.

## 1. Vì sao container security là trách nhiệm chung?

Container giúp đóng gói ứng dụng và các thư viện cần thiết thành image có thể phân phối, nhưng **image chạy được không đồng nghĩa image an toàn**. Rủi ro có thể xuất hiện ở mọi điểm:

- **Mã nguồn và dependency:** thư viện dễ bị khai thác, cấu hình ứng dụng thiếu an toàn, secret bị ghi vào mã nguồn.
- **Dockerfile và quá trình build:** image có công cụ thừa, chạy bằng `root`, lộ token trong layer hoặc log, sử dụng base image không đáng tin cậy.
- **Chuỗi cung ứng và registry:** image bị thay thế, tag bị cập nhật ngoài quy trình, quyền push/pull quá rộng, thiếu thông tin nguồn gốc và SBOM.
- **Triển khai Kubernetes:** Pod được phép chạy `privileged`, mount đường dẫn nhạy cảm từ host, dùng token service account không cần thiết, thiếu phân đoạn mạng.
- **Runtime và phản ứng:** tiến trình bất thường, truy cập dữ liệu vượt quyền, mã độc đào tiền ảo, image đã triển khai có CVE mới nhưng không ai nhận nhiệm vụ xử lý.

Một biện pháp ở một giai đoạn không thay thế được biện pháp ở giai đoạn khác. Ví dụ, **image được ký hợp lệ vẫn có thể chứa lỗ hổng**; image đã quét vẫn có thể được chạy với quyền quá cao; Pod đáp ứng `restricted` vẫn cần kiểm soát danh tính, mạng và secret.

Phạm vi của mô-đun này là xây dựng tư duy bảo mật container từ **thiết kế image, quét lỗ hổng, SBOM và registry** đến **đặc quyền Linux, secrets, Pod/Kubernetes policy, giám sát runtime và ứng phó sự cố**. Vì vậy, ta cần xác định ai sở hữu rủi ro, ai tạo kiểm soát và ai chứng minh kiểm soát có hiệu lực.

### Ba nguyên tắc phân công

1. **Người tạo ra thay đổi chịu trách nhiệm sửa phần mình kiểm soát.** Lập trình viên thường sửa code, Dockerfile và manifest của dịch vụ; nhóm nền tảng sửa CI runner, registry, cluster và guardrail; nhóm bảo mật xây dựng tiêu chuẩn, đánh giá rủi ro và dẫn dắt xử lý sự cố bảo mật.
2. **Kiểm soát chung phải được tự động hóa thành nền tảng dùng lại được.** Một nhóm sản phẩm không nên tự viết lại quy trình ký image, tạo SBOM, quản lý danh tính CI hoặc cấu hình admission cho từng ứng dụng.
3. **Một vấn đề cần có một người/chức năng chịu trách nhiệm cuối cùng.** Nhiều nhóm có thể cùng thực hiện, nhưng việc quyết định mức rủi ro chấp nhận, ngày hoàn thành và tiêu chí đóng sự cố phải được chỉ rõ.

> **Lưu ý:** Tên đội và cơ cấu tổ chức có thể khác nhau. Ở công ty nhỏ, cùng một người có thể kiêm nhiều vai trò; trách nhiệm và bằng chứng thực hiện vẫn cần tách bạch.

## 2. Lập trình viên: tạo workload an toàn ngay từ nguồn

Lập trình viên hiểu rõ chức năng, thư viện, luồng dữ liệu và nhu cầu quyền hạn của ứng dụng. Do đó, họ là người phù hợp nhất để **giảm bề mặt tấn công của chính workload**.

### 2.1. Mã nguồn, dependency và Dockerfile

Lập trình viên cần:

- Chọn base image từ nguồn được tổ chức cho phép, kiểm tra nguồn gốc và cập nhật định kỳ; ưu tiên image tối giản, nhiều giai đoạn build (`multi-stage`), không chứa compiler và trình quản trị gói trong image chạy nếu không cần.
- Khóa dependency bằng lockfile hoặc cơ chế tương ứng, theo dõi phiên bản và bản vá; tránh dùng tag mơ hồ như `latest` cho image được phát hành.
- Chạy ứng dụng bằng tài khoản không có quyền `root`, tránh yêu cầu `privileged`, không thêm capability của Linux chỉ vì ứng dụng khởi động thất bại.
- Không đưa password, API key, SSH key, file `.env` hoặc token registry vào image, build argument, source code và log. Nếu build cần secret, dùng cơ chế cấp secret tạm thời của build system; kiểm tra để secret không lưu vào layer/artifact.
- Tạo log ứng dụng đủ phục vụ điều tra nhưng không làm lộ token, dữ liệu nhạy cảm và thông tin xác thực.
- Chỉ yêu cầu quyền truy cập filesystem, mạng, API Kubernetes và secret thực sự cần để ứng dụng hoạt động.

**Ví dụ Dockerfile minh họa** cho ứng dụng Go có entry point `./cmd/server`:

```dockerfile
# Giai đoạn build: compiler không đi vào image chạy.
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server

# Giai đoạn chạy: image gọn và người dùng không phải root.
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

Đây là **mẫu định hướng**, không phải cấu hình mặc định cho mọi ngôn ngữ. Trong pipeline thật, cần chọn phiên bản còn được hỗ trợ, **pin base image theo digest đã kiểm duyệt**, kiểm thử tương thích và cập nhật digest khi có bản vá. Image distroless cũng không có shell để debug theo cách truyền thống; nhóm vận hành phải có quy trình debug riêng được kiểm soát.

### 2.2. Xử lý kết quả quét lỗ hổng và SBOM

**SBOM (Software Bill of Materials)** là danh mục thành phần phần mềm, phiên bản và thông tin liên quan của một bản build. Nó hỗ trợ truy vết tác động của CVE mới; **SBOM không chứng minh một image không có lỗ hổng**.

Lập trình viên cần đọc và phân loại phát hiện quét image/dependency của dịch vụ mình:

1. Xác nhận thành phần bị ảnh hưởng có nằm trong **digest image thực tế được phát hành** hay không.
2. Phân biệt lỗi ở **mã ứng dụng/dependency** (đội ứng dụng thường sửa) với lỗi ở **base image hoặc công cụ build do nền tảng quản lý** (phối hợp để cập nhật mẫu chung).
3. Đánh giá mức độ phơi lộ: thành phần có được nạp/chạy không, luồng tấn công có thể tiếp cận không, quyền process và dữ liệu bị ảnh hưởng là gì.
4. Ưu tiên nâng phiên bản, thay dependency hoặc loại bỏ thành phần không cần thiết; thêm kiểm thử để bảo đảm bản vá không làm hỏng nghiệp vụ.
5. Liên kết ticket với CVE, image digest, commit và bản triển khai; xây dựng image mới rồi quét lại để xác minh.

Không nên gắn nhãn “false positive” chỉ vì CVE thuộc thư viện gián tiếp. Quyết định chấp nhận rủi ro cần có **lý do, người phê duyệt, biện pháp bù trừ và thời hạn hết hiệu lực** theo quy trình của tổ chức.

### 2.3. Cấu hình workload và bằng chứng trong pull request

Người phát triển dịch vụ cần cung cấp cùng PR:

- Dockerfile và manifest/Helm chart đáp ứng baseline; mô tả rõ lý do nếu cần ghi vào filesystem, cổng đặc biệt hoặc quyền hệ thống.
- Đường dẫn tạo và tiêu thụ secret an toàn; không dùng quyền đọc tất cả Secret hay tài khoản Kubernetes quá rộng.
- Kết quả kiểm thử, quét image, thông tin SBOM liên kết với cùng digest, và ticket xử lý các phát hiện chưa đóng.
- Khai báo owner của dịch vụ, cách liên hệ khi có cảnh báo runtime và quy trình rollback bằng artifact đã kiểm chứng.

**Ranh giới quan trọng:** Lập trình viên quyết định ứng dụng *cần* gì; họ không tự ý bỏ qua chính sách cluster để đáp ứng nhu cầu đó.

## 3. Nhóm nền tảng: cung cấp đường triển khai an toàn theo mặc định

Nhóm nền tảng vận hành hạ tầng dùng chung: source-to-image pipeline, runner, artifact registry, hệ thống triển khai, cluster, node và khả năng quan sát. Vai trò của họ là biến quy tắc bảo mật thành **đường đi thuận tiện, lặp lại được và có thể kiểm chứng** cho các nhóm sản phẩm.

### 3.1. CI/CD và danh tính của quy trình build

Nhóm nền tảng nên:

- Cung cấp mẫu pipeline để build, test, quét dependency/image, xuất SBOM và thông tin nguồn gốc build (`provenance`), ký artifact trước khi phát hành.
- Cách ly runner, hạn chế khả năng truy cập mạng và quyền ghi; vá runner/build tool; kiểm soát plugin/action trong CI.
- Dùng danh tính workload và credential ngắn hạn (ví dụ OIDC khi nền tảng hỗ trợ), giảm secret dài hạn lưu trong biến CI; phân quyền rõ job nào được push image vào registry phát hành.
- Ràng buộc artifact phát hành với commit, build job và **digest**, tránh chuyện kiểm tra một image rồi triển khai image khác có cùng tag.
- Quản lý khóa ký hoặc danh tính ký, quy trình xoay vòng, thu hồi và phương án xử lý khi bộ phận ký bị xâm phạm.

Việc **có chữ ký** mới chỉ là bước đầu. Quy trình kiểm chứng phải đối chiếu đúng image digest và **đúng danh tính nhà phát hành đáng tin cậy**; chứng thư hoặc chữ ký của nguồn lạ không tự động đủ điều kiện chạy production.

### 3.2. Registry và vòng đời artifact

Nhóm nền tảng sở hữu cấu hình registry:

| Kiểm soát | Mục tiêu thực tế |
|---|---|
| Phân quyền push/pull theo repository, môi trường và danh tính | Giảm khả năng thay image hoặc đọc artifact trái phép |
| Token ngắn hạn, xoay vòng credential, kiểm soát robot/service account | Giảm thiệt hại khi thông tin xác thực bị lộ |
| Tag bất biến khi nền tảng hỗ trợ và triển khai theo digest | Giảm rủi ro thay nội dung sau khi quét/ký |
| Quét khi push và quét lại theo nguồn CVE mới | Phát hiện rủi ro xuất hiện sau ngày build |
| Lưu image, SBOM, chữ ký/attestation và audit log với thời gian phù hợp | Phục vụ truy vết, đối chiếu và khôi phục |
| Chính sách xóa artifact, dự phòng và phục hồi | Không để garbage collection xóa nhầm bản rollback cần thiết |

Lập trình viên vẫn chịu trách nhiệm sửa thành phần của ứng dụng khi registry báo CVE. **Registry an toàn không thay thế image an toàn.**

### 3.3. Kubernetes, Linux privilege và network

Nhóm nền tảng tạo **baseline chạy container** và chặn những cấu hình trái chính sách:

- Quản lý phiên bản, bản vá và cấu hình bảo mật của node, container runtime, kubelet và control plane theo trách nhiệm của mô hình hạ tầng đang dùng.
- Mặc định giới hạn quyền bằng Pod Security Admission (PSA), security context, seccomp, AppArmor/SELinux khi hỗ trợ; kiểm soát workload cần host namespace, hostPath hoặc quyền đặc biệt.
- Duy trì RBAC theo nguyên tắc đặc quyền tối thiểu, tách namespace và service account; tránh tự động mount token service account cho Pod không gọi Kubernetes API.
- Cung cấp cơ chế cấp secret theo danh tính workload và phân quyền; bật mã hóa Secret khi lưu trữ, bảo vệ khóa, audit truy cập.
- Định nghĩa chính sách mạng (`NetworkPolicy` hoặc cơ chế tương ứng của CNI), kiểm soát egress, tài nguyên CPU/RAM, quan sát và nhật ký kiểm toán.
- Triển khai admission policy cho yêu cầu **ngoài phạm vi PSA**, chẳng hạn chỉ cho phép registry tin cậy, xác thực chữ ký hoặc chặn cấu hình riêng của doanh nghiệp.

PSA có ba mức `privileged`, `baseline` và `restricted`; các chế độ `warn`, `audit` và `enforce` có mục đích khác nhau. `warn` hiển thị cảnh báo, `audit` ghi nhận vi phạm, còn `enforce` từ chối Pod không phù hợp. Trước khi bật `enforce=restricted` trên namespace đang dùng, cần đo mức tương thích và có kế hoạch sửa/di chuyển workload.

**Ranh giới quan trọng:** Nhóm nền tảng bảo đảm cluster có guardrail, nhưng không thể tự xác định một dịch vụ cần truy cập bảng dữ liệu hay endpoint nghiệp vụ nào. Việc cấp quyền chính xác phải phối hợp với đội sở hữu dịch vụ.

## 4. Nhóm bảo mật: đặt tiêu chuẩn, đánh giá rủi ro và điều phối ứng phó

Nhóm bảo mật chuyển rủi ro kỹ thuật thành quy tắc có thể thực thi và giám sát, đồng thời bảo đảm rằng các biện pháp ở build, registry, Kubernetes và runtime thống nhất với nhau.

### 4.1. Chính sách và mô hình đe dọa

Nhóm bảo mật chịu trách nhiệm:

- Xác định mối đe dọa đối với build runner, registry, image, quyền container, secret, API Kubernetes, network và node; ưu tiên theo mức quan trọng dữ liệu và dịch vụ.
- Công bố baseline có phiên bản: nguồn image được tin cậy, điều kiện ký và kiểm chứng, yêu cầu SBOM, tiêu chuẩn về đặc quyền, secret và log.
- Định nghĩa tiêu chí gate theo **ngữ cảnh rủi ro**, ví dụ khả năng khai thác, mức phơi lộ, bản vá hiện có, độ quan trọng của tài sản, thay vì dựa duy nhất vào điểm CVSS.
- Chỉ rõ loại vi phạm phải chặn deployment và loại có thể chấp nhận tạm thời; viết chính sách thành test/policy-as-code phối hợp cùng nền tảng.
- Đánh giá mức bao phủ, tình trạng sai lệch chính sách, chất lượng cảnh báo và hiệu quả khắc phục; định kỳ xem xét ngoại lệ.

Tiêu chuẩn cần giải thích **vì sao có kiểm soát, cách đội ứng dụng đạt yêu cầu và cách xin ngoại lệ**. Một rule không có hướng sửa và chủ sở hữu dễ tạo ra tình trạng tắt kiểm soát cho kịp tiến độ.

### 4.2. Quét, giám sát runtime và điều tra

- Bảo mật xác định chất lượng/độ bao phủ mong muốn của quét lỗ hổng, SCA, secret scanning, image signing và runtime detection; nền tảng tích hợp công cụ; đội ứng dụng xử lý phát hiện thuộc dịch vụ.
- SOC hoặc đội phản ứng sự cố viết quy tắc phát hiện hoạt động bất thường: chạy shell không mong đợi, tiến trình lạ, truy cập file nhạy cảm, kết nối egress bất thường, khai thác quyền container và thay đổi thành phần runtime.
- Xây dựng playbook có phân cấp mức độ, điều kiện cô lập Pod/node, bằng chứng cần giữ và kênh thông báo. Mỗi bước cô lập cần cân nhắc khả năng làm gián đoạn dịch vụ và mất dấu vết.
- Chủ trì điều tra và báo cáo khi có nghi vấn xâm nhập; phối hợp đội ứng dụng phân tích hành vi phần mềm và đội nền tảng kiểm tra node, cluster, log, credential.

**Ranh giới quan trọng:** Bảo mật đặt tiêu chuẩn và đánh giá việc đáp ứng; họ không nên trở thành người duy nhất sửa mọi Dockerfile, cập nhật mọi dependency hoặc vận hành mọi cluster.

## 5. Ma trận RACI: ai làm, ai chịu trách nhiệm cuối cùng?

RACI là cách gắn trách nhiệm cho từng hoạt động:

- **R — Responsible:** trực tiếp thực hiện công việc; có thể có nhiều R.
- **A — Accountable:** chịu trách nhiệm cuối cùng về kết quả/quyết định; mỗi hàng nên có một A.
- **C — Consulted:** cần được tham vấn trước quyết định.
- **I — Informed:** cần biết trạng thái/kết quả.

Ma trận tham khảo dưới đây giả định đội ứng dụng là **chủ dịch vụ**, nhóm nền tảng là **chủ công cụ/hạ tầng**, nhóm bảo mật là **chủ tiêu chuẩn an ninh**. Tổ chức có thể thay đổi phân vai, nhưng cần công bố lại người phê duyệt và thời gian phản hồi.

| Hoạt động/kiểm soát | Lập trình viên | Nền tảng | Bảo mật | Bằng chứng đầu ra |
|---|:---:|:---:|:---:|---|
| Thiết kế Dockerfile, cập nhật dependency, tạo image tối giản | **A/R** | C | C | PR, Dockerfile, kiểm thử |
| Chọn quyền ứng dụng và khai báo security context/manifest | **A/R** | C | C | Manifest/Helm chart được review |
| Thiết kế, vá và cách ly runner/CI template | C | **A/R** | C | Pipeline template, cấu hình runner |
| Tích hợp quét image, phát hành SBOM/provenance, ký artifact | C | **A/R** | C | Job log, SBOM, attestation, chữ ký |
| Phân loại và sửa CVE trong thư viện/mã nguồn ứng dụng | **A/R** | C | C | Ticket, PR vá, kết quả quét lại |
| Quản trị registry, quyền push/pull và vòng đời image | I | **A/R** | C | IAM, registry audit, lưu trữ |
| Ban hành tiêu chuẩn lỗ hổng, secret, chữ ký và quyền container | C | C | **A/R** | Chính sách có phiên bản |
| Vận hành admission policy, RBAC, node và phân đoạn mạng | C | **A/R** | C | Policy, audit, kiểm thử chặn |
| Duy trì pipeline telemetry/log runtime và hạ tầng phát hiện | I | **A/R** | C | Luồng log, health check, retention |
| Thiết kế quy tắc phát hiện, phân loại cảnh báo bảo mật | C | R | **A** | Rule, runbook, incident/ticket |
| Điều phối ứng phó sự cố bảo mật container | R | R | **A** | Incident log, timeline, postmortem |

**Giải thích một tình huống dễ nhầm:** Công cụ CI báo CVE nghiêm trọng trong dependency ứng dụng. Nền tảng chịu trách nhiệm công cụ quét chạy đúng và chặn theo policy; bảo mật xác lập mức ưu tiên và tư vấn khả năng khai thác; **đội ứng dụng chịu trách nhiệm sửa**, vì chỉ đội này đủ ngữ cảnh để chọn phiên bản thay thế và chạy kiểm thử.

Ma trận RACI không tự động trao quyền chấp nhận rủi ro kinh doanh. Trường hợp xin ngoại lệ, **chủ sở hữu dịch vụ/rủi ro** phải nhận trách nhiệm còn **nhóm bảo mật** thực hiện đánh giá/phê duyệt theo thẩm quyền đã ban hành; nền tảng thực thi thời hạn và điều kiện ngoại lệ. Nếu các vai trò đó thuộc bộ phận khác, bổ sung họ vào RACI chính thức.

## 6. Quy trình phối hợp từ commit đến production

```mermaid
flowchart LR
  A["Lập trình viên: code, Dockerfile, manifest"] --> B["CI nền tảng: build, test, scan"]
  B --> C["SBOM + provenance + ký image"]
  C --> D["Registry: lưu theo digest, phân quyền"]
  D --> E["Admission: kiểm chữ ký, policy, quyền Pod"]
  E --> F["Runtime: log, telemetry, phát hiện"]
  F --> G["Phân loại CVE/sự cố, sửa và rebuild"]
  G --> A
  S["Bảo mật: baseline, ngưỡng rủi ro, ngoại lệ, runbook"] -.-> B
  S -.-> E
  S -.-> F
```

Để không xảy ra “ai cũng tưởng người khác đã làm”, mỗi cổng nên có **đầu vào, đầu ra, chủ sở hữu và điều kiện thất bại**:

| Giai đoạn | Người phụ trách chính | Điều kiện hoàn thành cần quan sát |
|---|---|---|
| Trước merge | Lập trình viên | Code/Dockerfile/manifest được review; secret scan, kiểm thử và dependency scan có kết quả; yêu cầu đặc quyền được giải thích |
| Build và phát hành | Nền tảng | Build có nguồn gốc truy vết được; image digest xác định; quét và tạo SBOM; ký bằng danh tính được phép; bằng chứng lưu cùng artifact |
| Bảo quản artifact | Nền tảng | Registry có quyền truy cập hợp lý; image được tham chiếu theo digest; audit và chính sách retention hoạt động |
| Quyết định cho chạy | Nền tảng triển khai chính sách do bảo mật định nghĩa | Admission kiểm image/policy/namespace; deployment lỗi phải báo rõ lý do để đội ứng dụng sửa |
| Vận hành | Nền tảng thu thập, bảo mật giám sát, lập trình viên chịu trách nhiệm dịch vụ | Có log/audit/telemetry, người trực nhận alert, bản đồ image digest → workload → owner |
| CVE mới hoặc sự cố | Chủ dịch vụ phối hợp nền tảng và bảo mật | Có ticket/incident, mức ưu tiên, người quyết định, thời hạn, bản vá hoặc ngoại lệ có hạn |

Một **release manifest** tối thiểu nên cho phép truy vấn: “commit nào tạo ra digest đang chạy?”, “SBOM và kết quả quét của digest đó ở đâu?”, “ai đã ký/phê duyệt?”, “dịch vụ đang chạy trên namespace/node nào?”, “ai xử lý cảnh báo nếu có?”.

### Cổng quét lỗ hổng không nên chỉ kiểm tra một lần

Chuỗi kiểm soát hữu ích là:

1. **Trước merge:** tìm dependency yếu và secret bị commit.
2. **Sau build:** quét image cuối cùng, gắn kết quả với digest và tạo SBOM.
3. **Khi push vào registry:** đánh giá chữ ký, nguồn gốc, quyền truy cập và chính sách phát hành.
4. **Trước deployment:** đối chiếu digest, chữ ký/danh tính và ràng buộc runtime.
5. **Sau deployment:** quét lại khi có dữ liệu CVE mới, xác định workload đang bị ảnh hưởng từ SBOM và inventory; tiếp tục giám sát hành vi.

Ví dụ, một image hôm qua đạt kiểm tra vẫn có thể bị ảnh hưởng khi hôm nay công bố CVE mới. Quy trình phải tạo ticket đến **đúng owner ứng dụng**, không chỉ gửi báo cáo tổng hợp vào hộp thư chung.

## 7. Ví dụ thực hành: chuẩn hóa một Deployment Kubernetes

Giả sử dịch vụ `inventory-api` chỉ phục vụ HTTP cổng 8080, không cần gọi Kubernetes API, không cần ghi vào filesystem gốc. Lập trình viên có thể đưa các giới hạn sau vào manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Thay placeholder bằng digest SHA-256 thật của image đã phát hành.
          image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

**Ý nghĩa và giới hạn của ví dụ:**

- `runAsNonRoot` và `runAsUser` yêu cầu tiến trình có thể chạy bằng UID không đặc quyền; ứng dụng phải tự đáp ứng điều đó.
- `allowPrivilegeEscalation: false` và bỏ toàn bộ Linux capabilities giảm khả năng tăng đặc quyền; nếu cần capability thật, đội ứng dụng phải nêu cụ thể và được review.
- `seccompProfile: RuntimeDefault` áp dụng profile syscall mặc định của container runtime; profile chính xác phụ thuộc runtime/node.
- `readOnlyRootFilesystem` giảm khả năng ghi vào image filesystem. Nếu ứng dụng cần ghi cache tạm, nên thiết kế volume riêng với phạm vi ghi nhỏ, không vô hiệu hóa toàn bộ chính sách.
- `automountServiceAccountToken: false` phù hợp khi ứng dụng không cần truy cập Kubernetes API; ứng dụng có nhu cầu hợp lệ cần dùng service account và RBAC tối thiểu.
- `requests`/`limits` hỗ trợ cô lập tài nguyên, nhưng không bảo đảm miễn nhiễm tấn công DoS; giá trị cần đo theo tải thực tế.
- Manifest này **chưa triển khai NetworkPolicy, cấp secret, xác thực chữ ký image hay cơ chế phát hiện runtime**. Các kiểm soát đó cần bổ sung ở lớp phù hợp.

Với nhóm nền tảng, một cách triển khai PSA theo từng bước cho namespace `team-a` là:

```bash
# Giai đoạn quan sát: cảnh báo và audit các Pod không đạt restricted.
kubectl label --overwrite namespace team-a pod-security.kubernetes.io/warn=restricted pod-security.kubernetes.io/audit=restricted

# Đánh giá tác động trước khi thiết lập chế độ chặn.
kubectl label --dry-run=server --overwrite namespace team-a pod-security.kubernetes.io/enforce=restricted

# Chỉ áp dụng sau khi workload/ngoại lệ đã được xử lý.
kubectl label --overwrite namespace team-a pod-security.kubernetes.io/enforce=restricted
```

Đây là cách minh họa trên cluster có **Pod Security Admission** và namespace đã tồn tại. Nên cân nhắc **pin phiên bản Pod Security Standards tương thích với phiên bản Kubernetes của cluster** khi triển khai thực tế; việc dùng mặc định `latest` có thể thay đổi kết quả sau nâng cấp. PSA không xác thực chữ ký image, không thay thế NetworkPolicy và không thay thế rule tùy chỉnh về registry.

**Phân vai khi lệnh `enforce` làm Pod bị từ chối:**

1. **Lập trình viên:** đọc thông điệp vi phạm, sửa chart/manifest hoặc ứng dụng để chạy với quyền ít hơn; kiểm thử trên môi trường thử nghiệm.
2. **Nền tảng:** xác định rule/phiên bản đang chặn, cung cấp thông tin rõ ràng và kiểm tra không có lỗi ở admission; hỗ trợ giải pháp phù hợp với cluster.
3. **Bảo mật:** xem xét nhu cầu đặc quyền nếu thật sự không thể loại bỏ, quyết định có phù hợp chính sách/điều kiện ngoại lệ hay không.

## 8. Xử lý ba tình huống thường gặp

### Tình huống A — CVE nghiêm trọng trong image đang chạy

Registry quét lại và phát hiện CVE mới ở thư viện được đóng gói trong một image của `payment-api`.

| Bước | Hành động | Đội dẫn dắt |
|---|---|---|
| Xác định tác động | Dùng digest/SBOM để tra dịch vụ, namespace và phiên bản đang chạy; đối chiếu thông tin CVE | Nền tảng cung cấp inventory; bảo mật xác lập mức độ |
| Phân loại | Kiểm tra đường khai thác, dữ liệu xử lý, mức phơi lộ và biện pháp giảm thiểu hiện hữu | Bảo mật cùng lập trình viên |
| Khắc phục | Nâng dependency/base image phù hợp, sửa code nếu cần, kiểm thử và build lại | Lập trình viên; nền tảng hỗ trợ base chung |
| Xác minh | Quét lại digest mới, tạo SBOM mới, ký và phát hành qua pipeline | Nền tảng cung cấp gate; lập trình viên xác nhận ứng dụng |
| Khép vòng | Xác nhận production không còn chạy digest bị ảnh hưởng hoặc ghi nhận ngoại lệ hợp lệ | Chủ dịch vụ và bảo mật |

Không có một SLA vá lỗi chung cho mọi doanh nghiệp. Thời hạn và cách chặn phải dựa trên chính sách nội bộ, mức độ ảnh hưởng và khả năng khai thác thực tế. Nếu chưa có bản vá, có thể hạn chế egress/ingress, tắt tính năng hoặc thay thế thành phần nhưng vẫn phải ghi nhận rủi ro còn lại.

### Tình huống B — Pod yêu cầu quyền `privileged` để “chạy cho được”

Một chart mới bật `privileged: true` và mount `/var/run/docker.sock` từ host. Đây là yêu cầu làm tăng mạnh rủi ro thoát cô lập hoặc điều khiển tác vụ trên host, không nên được coi như lỗi triển khai thông thường.

- **Lập trình viên** xác minh nhu cầu thực, bỏ cấu hình đặc quyền, chuyển tác vụ build/daemon sang cơ chế được nền tảng hỗ trợ hoặc tách thành workload chuyên biệt.
- **Nền tảng** chặn manifest không đáp ứng policy, cung cấp lựa chọn phù hợp và tách phạm vi namespace/node nếu thực sự có tác vụ đặc biệt được duyệt.
- **Bảo mật** phân tích kịch bản tấn công, phê duyệt hoặc bác ngoại lệ theo chính sách, yêu cầu hạn chế bổ sung và thời hạn xem xét lại.

Không giải quyết bằng cách tắt admission policy toàn cluster để triển khai một dịch vụ.

### Tình huống C — Token registry bị lộ trong log CI

Một job đăng nội dung token có quyền push image lên log pipeline mà nhiều thành viên có thể đọc.

1. **Nền tảng** khẩn trương thu hồi/xoay vòng token, kiểm tra audit push/pull, hạn chế quyền và xử lý log/artifact chứa secret theo khả năng hệ thống.
2. **Bảo mật** đánh giá khả năng token đã bị lạm dụng, xác lập phạm vi ảnh hưởng, điều phối điều tra và thông báo theo quy định.
3. **Lập trình viên** sửa job/script gây lộ, loại bỏ giá trị nhạy cảm khỏi output, kiểm tra image đã tạo, rebuild và phát hành lại nếu có nguy cơ image bị thay thế hoặc secret bị đóng gói.

Chỉ xóa dòng log không làm token cũ an toàn trở lại; phải xử lý credential đã lộ và xác minh artifact đáng tin cậy.

## 9. Cơ chế bàn giao, ngoại lệ và phản ứng sự cố

### 9.1. Một ticket đủ thông tin phải trả lời được gì?

Với một CVE, vi phạm policy hoặc cảnh báo runtime, ticket nên có:

| Trường | Ví dụ/ý nghĩa |
|---|---|
| Tài sản và chủ sở hữu | `payment-api`, nhóm ứng dụng liên hệ/on-call |
| Phạm vi | Cluster/namespace, image digest, phiên bản triển khai, thời gian phát hiện |
| Bằng chứng | CVE, SBOM entry, rule bị vi phạm hoặc event/alert ID; tránh đính kèm secret |
| Mức rủi ro | Khả năng khai thác, phạm vi phơi lộ, dữ liệu/quyền bị ảnh hưởng |
| Đơn vị xử lý và người quyết định | Ai tạo bản vá; ai phê duyệt rủi ro còn lại |
| Hạn và tiêu chí đóng | Ngày cần khắc phục; bằng chứng image mới, kiểm tra chính sách, xác nhận production |
| Ngoại lệ nếu có | Phạm vi hẹp, lý do, biện pháp bù trừ, người phê duyệt và ngày hết hạn |

Khi phát hiện thuộc về image dùng chung, nền tảng phải thông báo **tất cả dịch vụ đang sử dụng digest liên quan**. Khi lỗi phát sinh từ code ứng dụng, không chuyển ticket cho SOC chỉ vì được phát hiện bởi công cụ bảo mật.

### 9.2. Ngoại lệ bảo mật có thể quản trị được

Một ngoại lệ cần tối thiểu: mã policy, workload/digest/namespace cụ thể, nguyên nhân không đáp ứng, tác động dự kiến, biện pháp bù trừ, chủ sở hữu rủi ro, phê duyệt, thời điểm hết hạn và lịch đánh giá lại. Hết hạn phải tự tạo cảnh báo hoặc chuyển về cơ chế chặn theo quy trình.

**Không chấp nhận ngoại lệ vĩnh viễn chỉ ghi “business required”.** Ví dụ một workload thật sự cần capability riêng phải giải thích syscall/hoạt động liên quan, giới hạn node/namespace và chứng minh không có phương án an toàn hơn.

### 9.3. Quy trình ứng phó sự cố container

Các đội nên diễn tập trước, thống nhất quyền thao tác và kênh liên lạc:

1. **Phát hiện và xác minh:** SOC/bảo mật nhận alert, nền tảng xác thực log từ runtime/cluster, đội ứng dụng xác minh hành vi nghiệp vụ dự kiến.
2. **Khoanh vùng:** ghi nhận thời điểm, Pod, namespace, node, digest, process, network connection, tài khoản và secret liên quan; ưu tiên giữ bằng chứng cần thiết.
3. **Ngăn chặn lan rộng:** giới hạn mạng, thu hồi credential, chặn deploy digest nghi vấn hoặc cô lập workload/node theo runbook và mức độ khẩn cấp.
4. **Loại bỏ nguyên nhân:** vá CVE/misconfiguration, kiểm tra CI/registry và pipeline ký, xoay vòng credential, tạo image mới từ nguồn build đáng tin cậy.
5. **Khôi phục có giám sát:** chỉ đưa artifact đã kiểm chứng vào môi trường chạy; tăng giám sát, xác nhận dữ liệu và hành vi dịch vụ ổn định.
6. **Rút kinh nghiệm:** hoàn thiện rule phát hiện, chính sách, template và bài kiểm thử; phân công từng việc phòng tái diễn.

Không mặc định rằng xóa Pod là đủ: Pod có thể được scheduler tạo lại từ cùng image dễ bị khai thác, và việc xóa vội có thể làm mất dữ liệu phục vụ điều tra. Đội phản ứng sự cố cần quyết định trình tự lưu bằng chứng và cô lập theo tình hình thực tế.

## 10. Đo lường trách nhiệm bằng kết quả

Các chỉ số nên đo **mức bao phủ và thời gian giảm rủi ro**, tránh biến bảo mật thành cuộc đếm số cảnh báo:

| Chỉ số | Ý nghĩa | Người theo dõi chính |
|---|---|---|
| Tỷ lệ image production có owner, digest, SBOM và nguồn build truy vết được | Khả năng tìm đúng thành phần bị ảnh hưởng | Nền tảng, bảo mật |
| Tỷ lệ artifact production vượt qua kiểm chứng chữ ký/danh tính | Mức áp dụng kiểm soát chuỗi cung ứng | Nền tảng |
| Thời gian từ khi CVE được xác nhận ảnh hưởng đến khi workload chạy bản đã sửa | Khả năng khắc phục thực tế | Chủ dịch vụ |
| Số workload còn chạy `privileged`/có quyền thừa và số ngoại lệ quá hạn | Sai lệch cấu hình runtime | Nền tảng, bảo mật |
| Tỷ lệ namespace có policy quan sát/chặn theo mục tiêu | Độ bao phủ guardrail | Nền tảng |
| Thời gian phát hiện, khoanh vùng, kiểm soát sự cố và tỷ lệ alert hữu ích | Hiệu quả giám sát và điều tra | Bảo mật, SRE |

Các chỉ số cần có **mẫu số rõ ràng**: ví dụ 95 image có SBOM trên tổng 100 digest *đang chạy production*, thay vì trên tổng image được build trong tháng. Không nên giảm số cảnh báo bằng cách tắt quét hoặc hạ mức chính sách.

### Definition of Done đề xuất

**Với lập trình viên:** image và dependency có cơ chế cập nhật; secret không được đóng gói; ứng dụng chạy với quyền tối thiểu; manifest và kết quả quét đã được review; chủ sở hữu dịch vụ rõ ràng.

**Với nền tảng:** có mẫu CI/CD và ký/kiểm chứng image; registry, runner, cluster được quản trị; policy có khả năng báo lỗi rõ; tồn tại mapping digest → workload → owner; log/audit/telemetry có thể truy vấn.

**Với bảo mật:** baseline và ngưỡng quyết định đã công bố; phát hiện có quy trình phân loại; ngoại lệ có thời hạn; runbook và đầu mối ứng phó được diễn tập; có kiểm tra hiệu quả định kỳ.

## 11. Bài tập tình huống tự kiểm tra

**Bối cảnh:** Nhóm phát triển muốn phát hành bản mới của `orders-api`. Pipeline báo một CVE ở thư viện ứng dụng; image được ký, nhưng chart yêu cầu mount socket của host; registry đang dùng token push dài hạn. Đồng thời một cảnh báo runtime cho thấy Pod cũ tạo kết nối đến domain lạ.

Hãy lập bảng gồm **vấn đề → người thực hiện (R) → người chịu trách nhiệm cuối cùng (A) → bằng chứng cần thu → điều kiện cho phép tiếp tục**. Đối chiếu với gợi ý:

| Vấn đề | Hướng phân vai và xử lý hợp lý |
|---|---|
| CVE ở thư viện ứng dụng | Dev sửa và kiểm thử; bảo mật hỗ trợ đánh giá rủi ro; nền tảng quét/ghi nhận digest mới |
| Mount host socket | Dev loại bỏ yêu cầu hoặc thiết kế lại; nền tảng chặn ở admission; bảo mật đánh giá ngoại lệ đặc biệt |
| Token registry dài hạn | Nền tảng chuyển sang credential ngắn hạn và giới hạn quyền; bảo mật kiểm tra rủi ro/kiểm soát |
| Egress runtime bất thường | Bảo mật điều phối triage; nền tảng cung cấp log, network và cách cô lập; dev xác nhận hành vi ứng dụng |

**Câu hỏi suy ngẫm:** Vì sao không nên giao toàn bộ việc sửa CVE cho đội bảo mật? Vì sao không thể chỉ dựa vào chữ ký image để cho phép mọi Pod chạy? Nếu một ngoại lệ hết hạn mà vẫn được dùng, đội nào phát hiện và đội nào quyết định tiếp tục chấp nhận rủi ro?

## Tài liệu tham khảo

- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): các mức và chế độ `enforce`/`audit`/`warn`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các yêu cầu của `baseline` và `restricted`.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): mã hóa lưu trữ và phân quyền Secret.
- [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): kiểm chứng chữ ký và danh tính của artifact/image.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): khái niệm nguồn gốc build và bảo đảm chuỗi cung ứng phần mềm.

**Thông điệp cốt lõi:** Lập trình viên chịu trách nhiệm làm cho *workload của mình* an toàn; nhóm nền tảng xây dựng *hệ thống phân phối và vận hành* có kiểm soát; nhóm bảo mật xác định *mức rủi ro chấp nhận được* và điều phối khi kiểm soát thất bại. Chỉ khi mỗi giai đoạn có owner, bằng chứng và đường xử lý rõ ràng, bảo mật container mới trở thành một quy trình vận hành được.
