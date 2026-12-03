# Không tin internal endpoint mặc định

## 1. Vấn đề: “nội bộ” không đồng nghĩa “được phép”

**Non-bypassability (không thể đi vòng qua cơ chế bảo vệ)** là thuộc tính thiết kế yêu cầu mọi đường đi tới tài sản và thao tác nhạy cảm đều phải chịu những kiểm soát an ninh bắt buộc. Khi một dịch vụ có cả API công khai và **internal endpoint** (endpoint nội bộ), đường nội bộ **không được tự động tin cậy chỉ vì tên đường dẫn, địa chỉ mạng, DNS riêng, cổng lắng nghe hoặc vị trí triển khai**.

Trong một hệ thống học tập, API công khai `POST /api/grades/publish` có thể yêu cầu xác thực, quyền công bố điểm và phê duyệt. Nhưng nếu `POST /internal/grades/publish` cho phép thay trạng thái trong database mà không kiểm tra danh tính và quyền vì “chỉ microservice khác mới gọi được”, kẻ tấn công chiếm quyền một workload, khai thác SSRF hoặc truy cập trực tiếp origin có thể bỏ qua quy trình.

Điểm mấu chốt không phải là mọi internal endpoint đều phải dùng cùng *cơ chế đăng nhập người dùng*. **Điểm mấu chốt là mỗi endpoint phải xác minh đúng danh tính và thẩm quyền của chủ thể đang gọi, đúng hành động và tài nguyên, trên mọi đường đến side effect.**

Một internal endpoint có thể được thiết kế chỉ cho phép `grade-worker-prod` thực thi các job đã được phê duyệt. Khi đó nó phải kiểm tra ít nhất:

- Lời gọi đến từ **workload identity đã được xác minh**, không chỉ từ mạng nội bộ.
- Workload đó có **permission** cần thiết đối với hành động cụ thể.
- Job hoặc bản ghi đã được **ủy quyền** và đang trong **trạng thái được phép**.
- **Tenant, phạm vi tài nguyên, revision** và các điều kiện nghiệp vụ là hợp lệ.
- Nếu một bước không kiểm chứng được, hệ thống **không tự tiếp tục bằng quyền mặc định**.

### 1.1. Mục tiêu của bài

Sau bài này, người học có thể xác định các lối bypass qua internal API, ranh giới tin cậy, direct-to-origin, service-to-service call, queue/worker và các cổng quản trị; phân biệt xác thực với phân quyền; thiết kế kiểm soát phù hợp cho cả người dùng và workload; xây ma trận kiểm thử chặn bypass trước khi triển khai.

Đây là ứng dụng trực tiếp các nguyên tắc **least privilege**, **secure defaults**, **defense in depth**, **complete mediation** và **fail securely** trong kiến trúc thực tế.

## 2. Internal endpoint là gì, và nó có thể bị truy cập từ đâu?

**Internal endpoint** là giao diện được chủ đích dành cho một tập caller giới hạn, ví dụ service cùng cụm, worker nền, hệ thống vận hành hoặc công cụ quản trị. Từ “internal” mô tả **mục đích sử dụng và ranh giới triển khai dự kiến**, không phải bằng chứng rằng mọi caller có thể tới đó đều được ủy quyền.

Ví dụ:

| Loại endpoint | Mục đích hợp lệ | Rủi ro nếu mặc định tin |
| --- | --- | --- |
| `/internal/grades/recalculate` | Worker tính lại điểm theo job đã phê duyệt | Caller bất kỳ gây sửa điểm hoặc vượt tenant. |
| `/internal/users/disable` | Hệ thống quản trị vô hiệu tài khoản | Workload bị chiếm quyền có thể khóa tài khoản khác. |
| `/admin/config/reload` | Vận hành áp dụng cấu hình | Caller nội bộ đổi chính sách bảo mật. |
| `/health`, `/ready` | Probe trạng thái workload | Endpoint tiết lộ dữ liệu nhạy cảm hoặc vô tình kích hoạt thao tác. |
| `/metrics`, `/debug`, `/actuator` | Quan sát, chẩn đoán | Lộ endpoint/credential/trạng thái, thậm chí thao tác có quyền. |
| `/internal/export/run` | Worker xuất báo cáo đã được phê duyệt | Export không kiểm tra tenant, scope hoặc yêu cầu ban đầu. |
| RPC giữa các microservice | Gọi chức năng nghiệp vụ có kiểm soát | Danh tính/claims từ service trước được tin mà không xác minh. |
| Handler của queue/job | Nhận yêu cầu xử lý bất đồng bộ | Message giả/trùng/sai phiên bản gây side effect. |

Các đường truy cập thực tế có thể gồm:

1. **Service hợp lệ bị chiếm quyền:** một backend có thể gọi endpoint nội bộ của backend khác.
2. **Server-Side Request Forgery (SSRF):** một chức năng phía server có thể bị lạm dụng để gửi request đến địa chỉ nội bộ mà attacker không truy cập trực tiếp được.
3. **Sai cấu hình ingress, load balancer, reverse proxy hoặc firewall:** origin/internal port bị đưa ra ngoài ý định.
4. **Đường quản trị/vận hành:** operator, script, CI/CD, bastion hoặc công cụ hỗ trợ có kết nối nội bộ.
5. **Ứng dụng nhiều tenant chia sẻ hạ tầng:** workload/tenant không được cấp quyền nhưng cùng có đường mạng tới service.
6. **Container, pod hoặc máy chủ cùng host:** localhost, loopback hoặc network namespace có thể bị nhầm là bằng chứng caller an toàn.
7. **Nội dung cũ và đường thay thế:** legacy route, version API cũ, batch import, webhook, GraphQL resolver hoặc cron job.
8. **Thao tác qua queue/event:** không cần gọi HTTP để tạo cùng một hành động nhạy cảm.

**Giả định thiết kế mạnh hơn:** kẻ tấn công có thể biết tên endpoint, đường mạng và schema; có thể kiểm soát một thành phần ít đặc quyền trong hệ thống. Kiểm soát phải hạn chế hành động sai **kể cả khi giả định này xảy ra**.

## 3. Ranh giới tin cậy: tại sao mạng private không phải danh tính?

Mạng private, Kubernetes namespace, VPC, subnet và service discovery giúp **giảm bề mặt tiếp cận**. Tuy nhiên quyền kết nối đến cổng TCP không phải quyền đọc/sửa một tài nguyên nghiệp vụ. Khả năng reachability và authorization phải được đánh giá riêng.

```mermaid
flowchart LR
    U["Internet / người dùng"]
    G["Gateway / WAF / TLS"]
    API["Learning API"]
    AUTH["AuthZ policy + resource context"]
    B[("Grade DB")]
    W["Conversion Worker"]
    I["Internal grade command"]
    O["Ops / CI-CD"]

    U --> G --> API
    API --> AUTH
    API -->|"Luồng được cấp quyền"| I
    W -->|"Chỉ nếu được cho phép"| I
    O -->|"Quản trị có kiểm soát"| I
    I -->|"Kiểm tra quyền + trạng thái"| B
    W -.->|"Đường cần kiểm soát"| B
```

Sơ đồ minh họa: dù Gateway là ranh giới Internet, **Learning API → internal command**, **worker → internal command** và **ops → internal command** đều là những ranh giới ủy quyền tiếp theo. Kết nối qua mạng riêng không làm kiểm soát truy cập ở các ranh giới này trở nên thừa.

### 3.1. Các khái niệm cần tách bạch

| Khái niệm | Trả lời câu hỏi | Điều không chứng minh |
| --- | --- | --- |
| **Network reachability** | Caller có kết nối tới IP/port không? | Caller có quyền với tài nguyên nghiệp vụ không. |
| **mTLS / service authentication** | Peer có danh tính dịch vụ được xác thực không? | Dịch vụ đó được phép thực thi mọi action không. |
| **User authentication** | Người dùng là ai, phiên có hợp lệ không? | Người dùng được phép thao tác lên bản ghi nào không. |
| **Authorization** | Chủ thể nào được làm action nào với resource/context nào? | Dữ liệu đầu vào tự động hợp lệ hoặc policy luôn đúng. |
| **NetworkPolicy / firewall** | Luồng nào được phép đi qua mạng theo quy tắc? | Ứng dụng đã kiểm tra tenant hoặc trạng thái workflow. |
| **Audit / logging** | Hành động nào đã xảy ra hoặc bị từ chối? | Đã chặn hành động sai trước khi tác động xảy ra. |

Một danh tính dịch vụ hợp lệ có thể bị **lạm dụng bởi attacker đã chiếm quyền chính dịch vụ đó**. Vì vậy cần **giới hạn permission và phạm vi tác động của service account**, không dừng ở việc xác minh mTLS.

### 3.2. Không tin tên mạng hoặc tên service như một “role”

Các điều kiện kiểu `if source_ip is private`, `if host == localhost`, `if caller_service_name == "trusted"` tự khai qua header hoặc `if request.path.startswith("/internal")` không tạo bằng chứng phân quyền đáng tin.

- Private IP có thể được nhiều workload sử dụng; NAT/proxy có thể thay đổi địa chỉ nguồn.
- Một header do client gửi như `X-Service-Name: grade-worker` có thể giả nếu chưa bị loại bỏ và tái cấp từ proxy đã xác thực.
- Loopback chỉ mô tả đường kết nối trong một network namespace; bất kỳ tiến trình có quyền kết nối tới listener trong namespace đó cũng có thể gửi request.
- DNS nội bộ giúp tìm dịch vụ, không tự chứng minh caller được ủy quyền.
- Cấu hình network isolation có thể bị thay đổi, sai hoặc không áp dụng theo giả định.

**Network filtering là lớp phòng vệ bổ sung, không phải căn cước nghiệp vụ.**

## 4. Nhận diện một bypass qua Gateway

Xét hệ thống có hai đường đến cùng chức năng:

```text
Người dùng → Gateway → /api/reports/export
                          │
                          ▼
                  Report Service → dữ liệu
                          ▲
                          │
       internal caller → /internal/reports/export
```

Ở đường công khai, Gateway kiểm tra token và rate limit; Report API xác minh quyền export theo tenant. Ở đường nội bộ, service triển khai hàm `run_export(tenant_id, report_ids)` và tin rằng chỉ job scheduler hợp lệ có thể gọi.

Một lỗi xảy ra nếu internal handler **không xác minh caller**, hoặc không đối chiếu job với nguồn có thẩm quyền. Khi đó attacker biết endpoint hoặc kiểm soát một workload có reachability có thể phát sinh export ngoài quyền.

### 4.1. Những chỗ cấu trúc bảo vệ bị tách đôi

| Điểm thiết kế | Đường qua Gateway | Đường internal dễ bị bỏ sót | Cách sửa |
| --- | --- | --- | --- |
| **Xác thực** | Token người dùng được xác minh | Chỉ tin IP riêng hoặc header tự khai | Xác minh workload identity/credential phù hợp. |
| **Phân quyền action** | Có `report:export` | Mặc định internal được export | Kiểm tra permission của caller/job tại service. |
| **Phạm vi tenant** | Tenant từ danh tính đã xác minh | Nhận thẳng `tenant_id` từ body | Ràng buộc với job và resource tenant từ DB. |
| **Rate/usage controls** | Có giới hạn theo người dùng | Internal không có quota/guard | Đặt quota/giới hạn nghiệp vụ phù hợp workload. |
| **Audit** | Ghi người yêu cầu | Chỉ ghi tên container | Ghi cả initiating actor, workload identity, job và outcome. |
| **Side effect** | Chỉ tạo export đã duyệt | Gọi trực tiếp worker để ghi file | Executor xác minh trạng thái và quyền của job. |

Không phải mọi lớp Gateway đều phải được lặp một cách máy móc trong service. Nhưng những điều kiện quan trọng như **authorization với tài nguyên, trạng thái và phạm vi** phải được cưỡng chế ở nơi không có đường đi vòng, hoặc được thực thi bằng một hợp đồng có hiệu lực tại mọi đường vào.

### 4.2. “Đã qua Gateway” chỉ có giá trị khi được chứng minh

Nếu Gateway truyền identity context xuống backend, backend phải hiểu **ràng buộc tin cậy** của context đó:

- Có chắc backend chỉ nhận context do Gateway đã xác thực tạo, chứ không nhận header y hệt từ một caller trực tiếp?
- Header identity do client gửi có bị loại bỏ trước khi Gateway gắn context đáng tin?
- Có xác thực danh tính của Gateway với backend hoặc kiểm soát ingress tương đương không?
- Nếu service còn đường internal, nó có cơ chế kiểm tra identity và permission riêng không?
- Một request từ worker có được xem là user request hay một hành động của workload được ủy quyền?
- Khi Gateway không sẵn sàng, có đường `debug_allow` hoặc `bypass_auth` vô tình mở không?

Nếu không thể chứng minh nguồn của identity context, không được dùng nó làm điều kiện `ALLOW`.

## 5. Thiết kế security objective cho internal endpoint

Một mục tiêu có thể kiểm chứng nên nói **ai – làm gì – trên tài nguyên nào – trong điều kiện nào – bằng bằng chứng nào**.

Ví dụ:

> **OBJ-INTERNAL-01:** Mọi lời gọi thay đổi điểm, kể cả qua API nội bộ, chỉ được thực hiện bởi workload identity được ủy quyền cho hành động cụ thể, gắn với job thuộc đúng tenant và revision đã được phê duyệt; khi xác thực caller, quyền hoặc trạng thái job không xác định, không thay đổi điểm.

Mục tiêu này mạnh hơn “internal API chỉ nghe cổng 8081” vì mô tả hành vi phải giữ **ngay cả khi endpoint trở nên reachable từ một thành phần không mong muốn**.

Một mẫu khai báo kiểm soát:

```text
Protected asset: grade records
Entry points: public API, internal RPC, queue handler, admin tool
Caller identity: verified user OR verified workload
Action: grade:recalculate
Resource scope: tenant, class, grade set, job revision
Authorization source: policy + approved job record
Trust boundary: Gateway → API; worker → internal API; API → DB
Failure behavior: no write if identity, policy or job cannot be verified
Audit: initiating actor, effective workload, resource, policy decision
Evidence: negative/failure tests on every path
```

### 5.1. Chọn điểm cưỡng chế quyền

**Policy Enforcement Point (PEP)** là nơi chặn hành động nếu không thỏa điều kiện; **Policy Decision Point (PDP)** là nơi đánh giá chính sách. PEP có thể nằm trong service handler, một thư viện dùng chung, sidecar hoặc thành phần bảo vệ phù hợp. Tuy nhiên với quyền **theo đối tượng/nghiệp vụ**, thành phần sở hữu dữ liệu thường cần tham gia vì Gateway có thể không biết `grade_id` thuộc tenant nào hoặc job đang ở trạng thái gì.

Một cách phân vai khả thi:

- **Gateway/ingress:** giới hạn bề mặt công khai, xác thực ở biên, điều tiết lưu lượng và chuyển identity context có kiểm soát.
- **Service-to-service layer:** xác thực workload identity, hạn chế caller được gọi API và bảo vệ kết nối nếu threat model yêu cầu.
- **Service nghiệp vụ:** phân quyền action/resource, tenant, trạng thái workflow, revision và quyền ủy quyền của job.
- **Database/storage:** giới hạn quyền credential của service, tránh tài khoản quản trị dùng chung.
- **Audit/monitoring:** lưu bằng chứng và phát hiện hành vi bất thường.

Mỗi lớp có **trách nhiệm độc lập tương đối**. Đừng thêm hai lớp chỉ kiểm tra cùng một header giả mà coi đó là phòng vệ chiều sâu.

## 6. Xác thực workload và phân quyền service-to-service

Internal API thường được gọi bởi **machine identity** thay vì người dùng. Kiến trúc nên giải quyết cả danh tính người gọi trực tiếp và người/tác vụ khởi tạo chuỗi hành động.

### 6.1. Các loại bằng chứng của caller

| Bằng chứng | Điểm mạnh | Điểm phải cẩn trọng |
| --- | --- | --- |
| **mTLS với định danh workload** | Xác thực peer khi certificate được cấp và kiểm tra đúng chính sách | Một service hợp lệ vẫn có thể gọi action ngoài quyền; certificate rotation/expiry cần quản lý. |
| **Service access token** | Có thể mang audience, scope, expiry và issuer | Phải xác minh chữ ký, audience, scope và thời hạn; token bị lộ vẫn có thể bị dùng trong scope. |
| **Workload identity của nền tảng** | Tránh chia sẻ static credential nếu triển khai đúng | Mỗi platform có semantics riêng; không tự suy ra tenant/action. |
| **Capability ngắn hạn theo job** | Ràng buộc quyền với resource/action cụ thể | Bảo vệ token và ràng buộc job/version/replay; không phát quyền quá rộng. |
| **Network policy** | Giới hạn đường kết nối | Không thay thế authentication và business authorization. |

Một đề xuất thiết kế: `conversion-worker-prod` có thể gọi `preview:generate` cho job được tạo hợp lệ, nhưng không có quyền gọi `grade:publish` hoặc `user:grant-admin`. Nếu worker bị xâm nhập, kẻ tấn công không nên kế thừa quyền của toàn nền tảng.

### 6.2. Xác thực service không thay thế quyền của người khởi tạo

Giả sử user A tạo job xuất báo cáo. Worker W được phép chạy các job export hợp lệ. Hai điều kiện phải được xét:

1. **W có quyền thực thi loại job này?** Được chứng minh bằng workload identity và service authorization.
2. **Job này có được khởi tạo bởi actor có quyền trên tài nguyên và còn thỏa điều kiện hiện tại không?** Được chứng minh bằng job record, scope, tenant, revision và chính sách nghiệp vụ.

Nếu chỉ hỏi câu (1), bất kỳ message giả mạo nào tới W cũng có thể yêu cầu xuất tài liệu của tenant khác. Nếu chỉ hỏi câu (2), một workload không được phép vẫn có thể gọi executor.

### 6.3. Không chuyển tiếp đặc quyền một cách mù quáng

Một API có thể gọi service B “thay mặt” người dùng A. B cần xác định danh tính người gọi trực tiếp và **quyền được ủy quyền** của A, không chỉ nhận `X-User-Id: A` từ request tùy ý.

Các phương án tùy nền tảng gồm token exchange/delegation được kiểm soát, signed context có audience/scope, hoặc tra cứu job/authorization record tại nguồn tin cậy. Mọi phương án cần quy định:

- Ai có quyền tạo thông tin ủy quyền?
- Quyền được chuyển tiếp có giới hạn action, tenant, resource, thời hạn không?
- Service nhận có kiểm chứng nguồn, audience, expiry và revocation phù hợp không?
- Có tránh **confused deputy** – service quyền cao bị lừa thực hiện thao tác cho actor không có quyền – không?
- Log có phân biệt `initiating_user` và `effective_workload` không?

**Không bao giờ xem một header do client tự gửi như bằng chứng ủy quyền chỉ vì đường truyền đang ở VPC.**

## 7. Bảo vệ các endpoint quản trị, debug, health và metrics

Internal endpoint không chỉ là API nghiệp vụ. Nhiều chức năng bảo trì có đặc quyền cao hơn cả API dành cho người dùng.

### 7.1. Phân loại theo tác động

| Loại | Ví dụ | Thiết kế hợp lý |
| --- | --- | --- |
| **Readiness/liveness probe** | `GET /ready`, `GET /live` | Chỉ xuất trạng thái tối thiểu, không trả secret hoặc cấu hình chi tiết; giới hạn đường truy cập khi phù hợp. |
| **Metrics** | `GET /metrics` | Chặn caller không được phép, bảo vệ dữ liệu nhạy cảm và hạn chế nhãn cardinality cao. |
| **Debug/profile/heap dump** | Diagnostic endpoint | Tắt khi không cần; nếu cần, tách network/identity, giới hạn thời gian, audit và bảo vệ output. |
| **Configuration/admin** | Reload, feature flags, runtime control | Xác thực mạnh, quyền action cụ thể, phê duyệt theo rủi ro và audit. |
| **Data maintenance** | Reindex, cleanup, backfill, bulk update | Chỉ chạy job được ủy quyền, giới hạn resource/tenant, idempotency và rollback khi phù hợp. |
| **Support/impersonation** | Đăng nhập thay người dùng, export hỗ trợ | Hợp đồng ủy quyền riêng, ghi cả actor và người được đại diện, không bỏ SoD. |
| **Emergency/break-glass** | Khôi phục dữ liệu, sửa cấu hình khẩn cấp | Quy trình riêng có thời hạn, cảnh báo, đối soát và hậu kiểm; không là đường bypass thường trực. |

Một health probe **có thể** được để không cần đăng nhập trong phạm vi mạng được bảo vệ nếu dữ liệu chỉ là trạng thái tối thiểu và không tạo side effect. Điều đó **không cho phép** gộp chức năng debug có quyền vào cùng endpoint hoặc trả secret để “dễ chẩn đoán”. Quyết định cần dựa trên threat model, không phải nhãn `internal`.

### 7.2. Cấu hình mặc định không tạo đường tắt

Bảo vệ từ lúc triển khai:

- Debug/admin endpoints không mở rộng ngoài phạm vi cần thiết theo mặc định.
- Không bật `skip_auth`, `trust_all_internal`, `allow_debug_admin` trong production.
- Không dùng credential cố định chung cho mọi môi trường hoặc đưa secret vào image/client.
- Không công khai cổng phụ chỉ vì Kubernetes Service/Ingress cấu hình tiện lợi.
- Không để một endpoint legacy vô tình có quyền cũ sau khi policy thay đổi.
- Không cho một API nhận body `is_admin=true` hoặc `approved=true` rồi thay đổi tài nguyên theo đó.

**Mặc định an toàn không tự giải quyết mọi lỗi cấu hình**, nên cần test runtime, IaC/policy review, đo drift và kiểm tra đường truy cập thực tế.

## 8. Kiểm soát mạng: hữu ích nhưng không bao giờ là toàn bộ câu trả lời

Lớp network segmentation giúp giảm số caller có khả năng kết nối tới một internal endpoint. Có thể dùng VPC/subnet rules, firewall, security groups, Kubernetes NetworkPolicy hoặc service-mesh authorization theo hạ tầng thực tế.

Lợi ích:

- Giảm cơ hội một workload không liên quan gọi trực tiếp endpoint nhạy cảm.
- Thu hẹp di chuyển ngang khi một service bị khai thác.
- Giới hạn outbound/egress tới nơi nhạy cảm như metadata service, admin API hoặc service chứa dữ liệu.
- Phân tách mặt phẳng quản trị khỏi traffic nghiệp vụ khi phù hợp.

Nhưng không nên suy luận “có NetworkPolicy” bằng “không thể bypass”:

1. Chính sách có thể không chọn đúng pod/namespace hoặc chưa được thực thi bởi plugin mạng.
2. Nhiều container chạy cùng pod có thể chia sẻ network namespace; NetworkPolicy không phải ranh giới mạnh giữa mọi tiến trình trong pod.
3. Một caller đã được phép truy cập vẫn có thể bị chiếm quyền hoặc gửi hành động không được phép.
4. Một request đi qua egress proxy/NAT có thể thay đổi đặc điểm nguồn.
5. Các cổng quản trị, host network, công cụ vận hành và endpoint ngoài cluster có những quy tắc riêng.

### 8.1. Mô hình network intent, không phải cấu hình chạy ngay

```yaml
# Mô hình ý định bảo mật, KHÔNG phải Kubernetes NetworkPolicy hợp lệ.
internal_grade_service:
  ingress:
    default: deny
    allowed_workloads:
      - learning-api-prod
      - grade-worker-prod
  egress:
    default: deny
    allowed_targets:
      - grade-db
      - policy-service
  required_authorization:
    - verified_workload_identity
    - action_and_resource_policy
    - approved_job_or_user_context
  on_policy_error: deny
```

Khi hiện thực hóa bằng tài nguyên cloud/Kubernetes/service mesh, phải tuân thủ semantics thực của công nghệ: selector, namespace, port, direction, identity và cách policy được áp dụng. YAML ở đây chỉ thể hiện **ý định cần đạt và cần kiểm thử**.

### 8.2. Network identity và service authorization

Tách rõ hai câu:

- **“Caller này có được phép nối tới service không?”** → Firewall/NetworkPolicy/service mesh.
- **“Caller này có quyền thực hiện action trên object/job này không?”** → Authorization ở API/worker và nguồn dữ liệu nghiệp vụ.

Giữ cả hai lớp khi cần, nhưng không đếm hai cơ chế dựa trên cùng một IP hoặc claim giả như hai hàng rào độc lập.

## 9. SSRF và confused deputy: khi internal API bị gọi bởi thành phần trung gian

**Server-Side Request Forgery (SSRF)** có thể xảy ra khi một chức năng phía server dùng input không đáng tin để tạo request đến nơi không được phép. Dù attacker không có kết nối trực tiếp tới mạng nội bộ, một backend có reachability vẫn có thể trở thành **trung gian gửi request** tới internal endpoint.

**Confused deputy** là tình huống một thành phần có đặc quyền hợp lệ bị lừa dùng quyền đó cho chủ thể không có quyền. Ví dụ một service tải URL từ người dùng có quyền truy cập mạng tới admin API và vô tình gửi request có tác động theo tham số do người dùng kiểm soát.

### 9.1. Phòng vệ theo nhiều lớp

| Lớp | Điều cần kiểm soát | Vì sao vẫn cần lớp khác? |
| --- | --- | --- |
| **Input và lựa chọn đích** | Chỉ cho phép nguồn/đích phù hợp nghiệp vụ, tránh URL tùy ý khi không cần | Validation một mình có thể có lỗi hoặc không bao phủ redirect/DNS. |
| **Egress network policy** | Giới hạn backend được phép gọi endpoint/nơi nào | Service vẫn có thể có reachability hợp lệ tới một internal API khác. |
| **Identity tại internal API** | Xác thực caller thực sự, không tin `localhost`/IP nội bộ | Một caller được xác thực vẫn có thể yêu cầu action ngoài phạm vi. |
| **Business authorization** | Kiểm tra action, resource, tenant, trạng thái và job | Không chỉ xác định “đây là service nào”. |
| **Credential scope** | Không cho URL fetcher có token/role admin của toàn hệ thống | Giảm hậu quả nếu một luồng request bị điều khiển. |
| **Observability/response** | Phát hiện lưu lượng bất thường, chặn, cô lập, thu hồi secret | Giúp điều tra và ứng phó nếu lớp phòng ngừa thất bại. |

Phòng vệ có giá trị nhất là **một endpoint nguy hiểm không trở thành được phép chỉ vì request xuất phát từ máy chủ nội bộ**. Nếu có thể, dịch vụ tải dữ liệu bên ngoài nên **không có quyền hoặc kết nối tới mặt phẳng quản trị**.

### 9.2. Redirect, DNS và địa chỉ loopback không nên được dùng làm thẩm quyền

Với chức năng được phép tải URL do người dùng cung cấp, cần định nghĩa hành vi với redirect, phân giải tên miền, địa chỉ private/loopback và địa chỉ thay đổi theo thời gian. Tránh tạo một “đường bypass” vì chỉ kiểm tra hostname trước rồi bỏ qua đích thực tế sau redirect. Chi tiết kỹ thuật phụ thuộc nền tảng, nhưng kết quả phải được xác nhận bằng test.

Ngược lại, internal service vẫn phải **tự xác thực và phân quyền**. Một lỗi lọc egress ở service khác không nên đủ để thực hiện `/internal/users/disable` hoặc `/admin/iam/grant`.

## 10. Internal message, event và queue cũng là đường bypass

Non-bypassability áp dụng cho **cùng một side effect**, không chỉ HTTP endpoint. Nếu API tạo lệnh hoàn tiền yêu cầu hai người phê duyệt nhưng một queue handler có thể thực hiện lệnh chỉ dựa vào message `approved=true`, quy trình đã có đường bỏ qua.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Public API
    participant J as Job/Approval Store
    participant Q as Internal Queue
    participant W as Worker
    participant DB as Data/Provider

    U->>API: Yêu cầu thao tác
    API->>J: Xác minh quyền và tạo job có scope
    API->>Q: Publish job reference
    Q->>W: Job message
    W->>J: Đọc lại job, scope, trạng thái, revision
    J-->>W: Bằng chứng có hiệu lực / không hợp lệ
    W->>W: Xác minh workload + permission
    W->>DB: Chỉ thực thi khi đủ điều kiện
```

Kiểm soát cần có:

- Publisher/consumer được giới hạn bằng IAM/ACL, không chấp nhận một message bất kỳ vì “queue nội bộ”.
- Worker đọc job có thẩm quyền, kiểm tra quyền và trạng thái theo chính sách xử lý hiện hành.
- Message không được tự mang `is_admin=true`, `approved=true` mà thay thế kiểm tra nguồn.
- Revision/payload được ràng buộc với quyết định phê duyệt; không áp quyền từ nội dung cũ lên nội dung mới.
- Idempotency, replay handling và giới hạn retry để không thực hiện cùng side effect hai lần.
- Phân biệt **danh tính workload chạy job** với **chủ thể khởi tạo/duyệt job** trong audit.
- Nếu mất PDP, DB hoặc trạng thái job, **không thực hiện hành động nhạy cảm theo suy đoán**.

### 10.1. Hành động lâu dài cần thời hạn ủy quyền rõ

Một job được tạo vào buổi sáng có thể chạy khi quyền requester đã bị thu hồi. Chính sách phải quy định điều gì được phép tại thời điểm nhận và thời điểm thực thi, liệu job có hết hạn, cần reauthorize, hoặc được phép hoàn tất theo một approval đã gắn với snapshot không. Không có một mô hình phù hợp mọi nghiệp vụ, nhưng **“queue đã nhận nên chắc chắn được phép” không phải kiểm soát an ninh**.

## 11. Ví dụ mã: chặn bypass ở internal API

### 11.1. Anti-pattern: tin đường gọi nội bộ

```python
# PSEUDOCODE CÓ LỖ HỔNG – không áp dụng trong hệ thống thật.
def recalculate_grade_internal(request):
    if request.headers.get("X-Internal") != "true":
        raise Forbidden()

    payload = request.json()
    grades.recalculate(
        tenant_id=payload["tenant_id"],
        submission_ids=payload["submission_ids"],
    )
    return {"status": "done"}
```

Tại đây `X-Internal` là header tự khai. Không có danh tính caller, action permission, phạm vi tenant, job approval hoặc trạng thái bài. Một request mang header đúng có thể đi vòng các kiểm soát ở đường công khai.

### 11.2. Ví dụ thiết kế có kiểm tra danh tính, job và tài nguyên

```python
# PSEUDOCODE MÔ HÌNH, không phải bản triển khai production.
def recalculate_grade_internal(request):
    caller = workload_identity.verify(request)
    if caller is None:
        raise Unauthorized()

    body = validate_schema(request.json())
    job = job_repository.find(body["job_id"])
    if job is None:
        raise NotFound()

    # job chứa thông tin nguồn đã được xác minh: ai tạo, tenant,
    # action, target và revision; không tin tenant do caller tự khai.
    decision = policy.evaluate(
        subject=caller,
        action="grade:recalculate",
        resource=job,
        context={
            "tenant_id": job.tenant_id,
            "job_revision": job.revision,
            "state": job.state,
        },
    )
    if decision != "ALLOW":
        raise Forbidden()

    if job.state != "APPROVED" or job.is_expired():
        raise Conflict("job not executable")

    # Claim có điều kiện/transaction cần ngăn hai worker cùng thực hiện.
    snapshot = job_repository.claim_approved_snapshot_once(
        job_id=job.id,
        expected_revision=job.revision,
        executor=caller.id,
    )
    if snapshot is None:
        raise Conflict("invalid or duplicate job")

    # Workload credential và DB queries chỉ có scope cần thiết.
    result = grade_service.recalculate_authorized_snapshot(snapshot)
    audit.record(job.id, caller.id, "grade:recalculate", result.status)
    return {"status": result.status}
```

Ví dụ yêu cầu có cơ chế xác thực workload thật, transaction/claim an toàn, tenant scoping ở tầng dữ liệu, xử lý retry, audit và kiểm tra tính toàn vẹn nội dung job. Một `ALLOW` cấp cho workload cũng phải được ràng buộc với **job/resource cụ thể** thay vì cấp quyền `recalculate_anything`.

**Quan trọng về concurrency:** sau khi kiểm tra job là `APPROVED`, một tiến trình khác có thể thu hồi/hủy hoặc sửa job. Vì vậy việc claim và đọc snapshot cần có kiểm soát phiên bản/trạng thái nguyên tử thích hợp. Khi side effect là hệ thống ngoài database, phải xác định điểm cam kết và xử lý retry/idempotency riêng.

### 11.3. Tái sử dụng một hợp đồng phân quyền thống nhất

Có thể giảm bypass bằng cách xác định API chính sách chung cho mọi entry path:

```text
authorize(
    verified_subject,
    action,
    authoritative_resource,
    trusted_context
) → ALLOW | DENY | ERROR

ENFORCE:
  - only explicit ALLOW may proceed
  - no client-controlled proof of role/tenant
  - no side effect before required authorization
  - no bypass for internal, admin, batch or queue paths
  - audit decision and relevant identity without secrets
```

Không nhất thiết gom mọi service vào một **superuser policy proxy**. Policy có thể được đánh giá tại chỗ hoặc qua PDP; điều quan trọng là **mọi điểm gây tác động sử dụng cùng điều kiện được mô tả**, có tests về trường hợp ngoài quyền, lỗi và đường khác.

## 12. Kiểm soát đặc biệt với direct-origin và header do proxy gắn

Một pattern phổ biến là triển khai:

```text
Internet → Gateway (authN) → App origin
                       ↘
                  internal clients → App origin
```

App tin một header `X-Authenticated-User` vì giả định chỉ Gateway mới gửi được request. Nhưng khi origin có thể được gọi trực tiếp từ workload khác, attacker có thể cung cấp header cùng tên nếu app không phân biệt được nguồn.

### 12.1. Các câu hỏi review bắt buộc

1. App origin có thể được truy cập từ **bất kỳ đường nào ngoài Gateway được tin** không?
2. Gateway có xóa các header identity do client tự gửi trước khi cấp context đã xác minh không?
3. Backend có kiểm tra danh tính peer của Gateway hoặc ràng buộc trust theo cơ chế an toàn khác không?
4. Internal clients có credential và quy tắc ủy quyền riêng hay được phép mượn danh tính user?
5. Cơ chế `X-Forwarded-For`, `X-Real-IP` hoặc proxy protocol có được dùng nhầm làm bằng chứng quyền không?
6. Có endpoint legacy, health/admin port, RPC hoặc đường IPv6/hostname khác đi vòng ingress không?
7. Khi direct-origin bị chặn ở mạng, app vẫn thực thi kiểm tra quyền nghiệp vụ nếu đường ingress sai cấu hình không?

**Không tin header identity chỉ dựa trên tên header.** Header có thể hữu ích nếu đã được tạo bởi thành phần đáng tin có xác thực và đường nhận không cho caller khác giả mạo; trách nhiệm thiết lập biên tin cậy phải được ghi rõ và kiểm thử.

### 12.2. Bypass không nhất thiết đi qua Internet

Một backend được phép truy cập origin có thể là “đường công khai thứ hai” về mặt hiệu ứng, dù nằm trong VPC. Thiết kế cần xác định caller, quyền, phạm vi và trạng thái như những API khác. Việc dùng hostname `*.internal` hoặc cổng không được ghi trong tài liệu không thay đổi yêu cầu này.

## 13. Kiểm thử non-bypassability trên mọi đường vào

Một bộ test tốt phải **cố tình bỏ qua các lớp mà thiết kế tưởng luôn hiện diện**, rồi xác nhận điểm bảo vệ ở gần tài nguyên vẫn không cho phép hành động trái quyền.

### 13.1. Test matrix

| ID | Kịch bản thử trong môi trường kiểm soát | Bằng chứng đạt |
| --- | --- | --- |
| `NB-01` | User có quyền dùng API công khai đúng tenant | Thao tác hợp lệ thành công, có audit. |
| `NB-02` | User chưa xác thực gọi public endpoint | Bị từ chối, không có side effect. |
| `NB-03` | Caller mạng nội bộ không có service identity gọi internal endpoint | Bị từ chối dù có đường mạng. |
| `NB-04` | Caller gắn `X-Internal: true` hoặc `X-Authenticated-User` tự khai | Header giả không tạo quyền. |
| `NB-05` | Workload có identity hợp lệ nhưng thiếu action permission | Bị từ chối ở service, không gây tác động. |
| `NB-06` | Workload được phép chạy preview cố gọi `grade:publish` | Bị từ chối theo least privilege. |
| `NB-07` | Checker/caller tenant A dùng ID job tenant B | Không dùng quyền của A để xử lý tài nguyên B. |
| `NB-08` | Gọi App origin không qua Gateway (trong lab, nếu có reachability) | Không bỏ qua xác thực và phân quyền. |
| `NB-09` | Endpoint legacy hoặc admin route gọi cùng side effect | Áp đúng guard hoặc chỉ dùng ngoại lệ có kiểm soát. |
| `NB-10` | Request có schema hợp lệ nhưng job chưa phê duyệt | Không thực thi job. |
| `NB-11` | Gửi event `approved=true` giả mà DB không có approval | Worker từ chối, không có output nhạy cảm. |
| `NB-12` | Replay event hoặc retry cùng `operation_id` | Không gây side effect lặp ngoài chính sách. |
| `NB-13` | Job bị hủy hoặc thay revision trước lúc worker xử lý | Không thực thi snapshot chưa được phê duyệt. |
| `NB-14` | Policy service timeout/`UNKNOWN`/`ERROR` | Không có `allow_on_error`; có lỗi an toàn và telemetry. |
| `NB-15` | Worker hết/thu hồi credential | Không xác thực/không được gọi action mới. |
| `NB-16` | Đường health/metrics/debug thử đọc dữ liệu không nên công khai | Không lộ secret hoặc thao tác quản trị trái quyền. |
| `NB-17` | Nhiều instance, đổi network policy hoặc router | Không có replica/đường vào bỏ kiểm tra. |
| `NB-18` | Người dùng sửa `tenant_id`, `owner_id`, `is_admin` ở request | Server dùng nguồn có thẩm quyền thay vì tin client. |
| `NB-19` | Luồng từ chức năng fetch URL cố tiếp cận dịch vụ nội bộ không liên quan | Egress hạn chế và endpoint đích vẫn đòi authN/authZ. |
| `NB-20` | Admin/break-glass route được kích hoạt ngoài quy trình | Bị từ chối hoặc chỉ hoạt động theo cơ chế ngoại lệ đã định. |
| `NB-21` | Job hợp lệ của đúng workload đúng scope | Thành công với đúng nội dung và audit. |
| `NB-22` | Quyền workload bị rút sau lúc tạo job | Hành vi thực thi/thu hồi đúng với chính sách có hiệu lực. |

**Mỗi test phải kiểm tra hậu quả cuối cùng:** bản ghi dữ liệu, trạng thái job, event phát ra, số lời gọi tới đối tác, file export và audit, không chỉ mã HTTP. Một handler trả `403` nhưng đã đặt event vào queue gây tác động vẫn là thất bại.

### 13.2. Kiểm tra theo bốn trục

Để giảm điểm mù, tổ chức test theo tổ hợp:

- **Actor:** user không đăng nhập, user hợp lệ nhưng sai tenant, service ít quyền, service đủ quyền, operator, actor bị khóa.
- **Đường vào:** Gateway, direct origin, internal RPC, queue, webhook, batch, admin/debug và legacy.
- **Trạng thái tài nguyên:** chưa được duyệt, được duyệt, bị hủy, hết hạn, thay revision, thuộc tenant khác.
- **Kiểu lỗi:** timeout authN/PDP, cache stale, revoked token, network partition, retry, duplicate event, dependency unavailable.

Không cần tạo tích Descartes tất cả tổ hợp không có ý nghĩa. Ưu tiên **đường có thể tạo cùng side effect nhạy cảm**, các ranh giới tin cậy và trạng thái biên. Một kiểm thử chỉ chạy dưới danh tính `platform-admin` không chứng minh quyền của caller ít đặc quyền đã bị giới hạn.

## 14. Quy trình review kiến trúc để tìm đường bypass

### Bước 1. Liệt kê tài sản và side effect có rủi ro cao

Ví dụ: sửa điểm, xuất dữ liệu học viên, cấp quyền IAM, thay cấu hình bảo mật, xóa backup, thực thi thanh toán. Mỗi hành động cần một **security objective có thể kiểm thử**.

### Bước 2. Liệt kê *tất cả* đường có thể thực hiện cùng hành động

Tìm public API, internal API, RPC, admin route, CLI/ops, script, migration, queue consumer, scheduler và direct database access. Câu hỏi trọng tâm: **có thể đi tới trạng thái hoặc dữ liệu này mà không qua tuyến chính không?**

### Bước 3. Vẽ trust boundary và danh tính tại mỗi bước

Ghi rõ principal trực tiếp, principal được đại diện, issuer/audience/claim của token nếu dùng, quyền và vị trí kiểm chứng. Kiểm tra đường nào đang dựa vào IP, header hoặc “service nằm trong cluster” như nguồn tin cậy.

### Bước 4. Gắn PEP và nguồn dữ liệu thẩm quyền

Chỉ ra thành phần chặn hành động sai, nơi kiểm tra tenant, trạng thái, revision, workflow approval, capability và điều kiện rủi ro khác. Xác định khi policy lỗi thì điều gì xảy ra.

### Bước 5. Thu hẹp quyền hạ tầng và khả năng kết nối

Workload identity riêng, quyền DB/storage/queue tối thiểu, hạn chế ingress và egress, tách admin plane. Kiểm tra không có credential quản trị chung tạo quyền vượt mọi lớp.

### Bước 6. Viết negative/failure tests và thử đường tắt

Dùng client trong môi trường thử để gọi đường nội bộ không qua Gateway, giả header, dùng service thiếu permission, sử dụng job sai tenant/revision và chèn lỗi policy. Kiểm tra side effect thực sự không xảy ra; không cần thử trên môi trường production.

### Bước 7. Đánh giá tính sẵn sàng và gánh nặng vận hành

mTLS, policy engine, quota và audit có thể tăng độ trễ hoặc thêm phụ thuộc; đo p95/p99, timeout, lỗi chặn nhầm, khả năng refresh credential và cơ chế xử lý sự cố. Tối ưu kiểm soát thay vì tắt bảo vệ.

### Bước 8. Rà soát sau thay đổi

Mỗi khi thêm service, queue, route, debug tool, admin integration, cloud function hoặc quyền CI/CD, cập nhật bản đồ đường tắt và test. Kiểm tra drift giữa IaC dự kiến và trạng thái runtime trước khi triển khai.

## 15. Case study: hệ thống học trực tuyến có đường nội bộ xuất bảng điểm

### 15.1. Kiến trúc ban đầu

Một nền tảng nhiều trường (tenant) gồm `Learning Gateway`, `Grade API`, `Report Worker` và `Grade Database`. Người dùng trên Internet chỉ đi qua Gateway. UI cho phép giảng viên tải điểm lớp mình sau khi kiểm tra quyền.

Tuy nhiên hệ thống có `POST /internal/export-grades`, phục vụ việc tổng hợp báo cáo theo lịch. Endpoint lấy `tenant_id`, `class_id` từ JSON và chạy bằng tài khoản DB có quyền đọc toàn bộ bảng điểm. Tác giả tin rằng “chỉ Report Worker ở subnet riêng mới gọi được”.

Có ba giả định rủi ro:

1. **Network isolation không phải chứng cứ danh tính:** một workload khác trong subnet có thể được cấu hình reachability tương tự.
2. **Service identity không phải scope nghiệp vụ:** kể cả đúng Report Worker, một job sai tenant vẫn không được phép xuất bất kỳ lớp nào.
3. **Credential DB quá rộng:** nếu endpoint hoặc worker bị chiếm quyền, phạm vi dữ liệu có thể vượt một lớp/tenant.

### 15.2. Security objective và thiết kế lại

> **OBJ-EXPORT-01:** Mọi luồng xuất bảng điểm (interactive, batch và internal) chỉ thực thi cho job được tạo từ yêu cầu có quyền `grade:export` đúng tenant/lớp, còn hiệu lực theo chính sách; executor phải được xác thực bằng workload identity và chỉ được truy cập dữ liệu trong phạm vi đã duyệt.

Luồng triển khai:

```mermaid
flowchart TD
    T["Giảng viên / Scheduler"]
    API["Grade API: kiểm tra tạo export"]
    JOB[("Job: actor, tenant, class, action, revision")]
    QUEUE[("Queue giới hạn publisher")]
    W["Report Worker: workload authN + AuthZ job"]
    GDB[("Grade DB: scoped read")]
    OUT[("Private export artifact")]
    AUDIT[("Audit")]

    T --> API --> JOB
    JOB --> QUEUE --> W
    W -->|"Xác minh job còn hợp lệ"| JOB
    W -->|"Chỉ đọc đúng phạm vi"| GDB
    W --> OUT
    API -.-> AUDIT
    W -.-> AUDIT
```

Giải pháp không chỉ “đặt Gateway trước Worker”. API có thể xác minh lúc tạo job; worker phải xác minh identity và job trước thực thi; DB role giới hạn phạm vi; output có quyền lưu private, thời hạn và audit phù hợp.

**Lưu ý:** nếu một workload có quyền đọc nhiều tenant để chạy lịch toàn hệ thống, threat model phải đánh giá và giảm phạm vi theo từng tác vụ, cơ chế cấp quyền tạm thời hoặc query scoped. Không nên tuyên bố network policy tự ngăn dữ liệu cross-tenant khi cùng một kết nối DB có khả năng đọc tất cả.

### 15.3. Ca thử chốt thiết kế

| Ca | Kết quả |
| --- | --- |
| Giảng viên đúng lớp tạo export được phép | Tạo job hợp lệ và worker thực thi đúng lớp. |
| Giảng viên thuộc tenant A yêu cầu tenant B | Không tạo job hoặc output cho tenant B. |
| Workload không phải Report Worker gọi endpoint internal | Bị từ chối ngay cả khi có đường mạng. |
| Report Worker gọi job không tồn tại hoặc đã hết hạn | Không xuất dữ liệu. |
| Scheduler có quyền cho tenant A nhưng message chứa `tenant_id=B` | Job/tenant được xác minh từ nguồn thẩm quyền; không xuất B. |
| Report Worker gọi trực tiếp DB ngoài scope | DB policy/role chặn theo thiết kế. |
| Authorization Service timeout | Không sinh output nhạy cảm theo fallback không kiểm chứng. |
| Message bị gửi lại, worker chạy song song | Không tạo hiệu ứng trùng ngoài thiết kế; audit thể hiện kết quả. |
| Bật thêm endpoint admin export mới | Áp cùng security objective hoặc quy trình ngoại lệ có kiểm soát. |

## 16. Các lỗi tư duy thường gặp

**“Dịch vụ đã ở trong VPC nên không cần AuthZ.”** VPC giảm reachability; nó không cấp quyền nghiệp vụ. Caller trong VPC vẫn có thể bị chiếm quyền hoặc sai scope.

**“mTLS đã bảo vệ internal API nên mọi request đều hợp lệ.”** mTLS xác thực peer, không chứng minh có quyền chấm bài, xuất bảng điểm hoặc cấp IAM. Phải kiểm tra action/resource.

**“Gateway đã kiểm tra rồi, backend không cần.”** Chỉ đúng khi kiến trúc chứng minh không có đường bypass và Gateway thực sự có đủ dữ liệu để ra quyết định. Các hệ thống thực thường có worker, admin API và đường direct-origin; phải đánh giá từng đường.

**“Chỉ cần thêm `X-Internal: 1`.”** Header tự khai không là credential. Nó chỉ có ý nghĩa nếu một cơ chế đáng tin ràng buộc nguồn và nội dung, không phải tự thân.

**“Kẻ tấn công không thể biết tên internal endpoint.”** Security through obscurity không thay kiểm soát danh tính/quyền. Endpoint có thể được phát hiện qua tài liệu, log, code hoặc phân tích hành vi.

**“Health/metrics đều vô hại.”** Một health endpoint tối giản có thể phù hợp, nhưng debug, heap dump, management API hoặc metrics chứa thông tin nhạy cảm cần giới hạn khác. Phải phân loại theo tác động.

**“Chỉ cần chặn HTTP.”** Queue handler, scheduled job, webhook và direct DB access có thể tạo cùng side effect. Non-bypassability đánh giá **hành động cuối**, không chỉ route.

**“Từ chối mọi request là đã an toàn.”** Kiểm thử cần xác nhận luồng hợp lệ vẫn hoạt động theo phạm vi, đồng thời các luồng sai bị từ chối. Thiết kế phải giữ chức năng cần thiết và khả năng vận hành.

**“Nếu policy server lỗi thì mặc định cho internal caller chạy tiếp.”** Đây là fail-open nguy hiểm. Với thao tác nhạy cảm, phải từ chối hoặc dùng cơ chế quyết định còn hiệu lực được thiết kế/chấp thuận, không tự tạo quyền mới.

## 17. Quan sát, điều tra và chỉ số xác nhận

Một hệ thống có thể triển khai các guard đúng về lý thuyết nhưng lại bị lỗi cấu hình, drift quyền hoặc mất tín hiệu phát hiện. Chỉ số nên cho thấy **tình trạng enforcement trên từng đường**.

| Tín hiệu | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `internal_request_total` theo service/action/decision | Biết caller nào gọi chức năng nào và bị từ chối ở đâu | Không dùng raw token/user ID làm nhãn metric. |
| Số request trực tiếp đến origin ngoài đường dự kiến | Tìm route/caller mới và drift ingress | Có thể là tác vụ hợp lệ; phân loại theo danh tính và owner. |
| Tỷ lệ `DENY` do thiếu workload permission | Chứng minh kiểm soát service action có hoạt động | Kết hợp log để tránh hiểu tất cả DENY là tấn công. |
| Số job sai tenant/revision bị chặn | Phát hiện đường yêu cầu hoặc dữ liệu message sai | Phải kiểm tra không có output/side effect. |
| Cảnh báo gọi admin/debug ngoài phạm vi | Phát hiện hành vi bất thường | Cần owner và runbook cụ thể. |
| Thay đổi chính sách ingress/egress/IAM | Phát hiện cấu hình khác với baseline | Rà soát cả môi trường và quy trình cấp quyền. |
| p95/p99 internal AuthZ latency | Đo chi phí thực thi control | Không tắt AuthZ để giảm latency; tối ưu dependency. |
| Token/cert expiry và lỗi xác thực workload | Cảnh báo gián đoạn do credential | Có quy trình rotation/test fail securely. |
| Tỷ lệ test direct-origin/queue/admin đạt | Bằng chứng kỹ thuật về non-bypassability | Cần giữ test tương ứng mọi đường có side effect. |

Một event audit có thể lưu `correlation_id`, `caller_workload`, `initiating_actor` khi phù hợp, action, resource/tenant ở mức cần thiết, phiên bản chính sách, quyết định, kết quả và thời điểm. **Không ghi secret, access token, full payload riêng tư hoặc URL ký nhạy cảm** trừ khi có cơ sở và kiểm soát rõ.

Dù log có đầy đủ, nó là lớp **phát hiện/điều tra**, không thay thế điểm cưỡng chế trước khi tác động xảy ra.

## 18. Bài tập thực hành: tìm đường vòng qua nội bộ

Một sản phẩm có các thành phần:

- `Web API` xác thực người dùng và chỉ cho phép quản lý dự án sửa tài liệu của dự án mình.
- `Document Service` có `POST /internal/documents/change-owner` để phục vụ migration.
- `Preview Worker` có quyền gọi nội bộ `Document Service` và đọc tài liệu của một số dự án.
- `Ops Dashboard` có chức năng chạy lại migration.
- `Document DB` dùng credential chung cho `Web API`, `Document Service` và worker.

Thiết kế hiện tại nhận `X-Internal: true` ở migration endpoint, dùng `tenant_id` từ JSON, không ghi audit riêng và khi policy server lỗi sẽ bỏ kiểm tra để migration không gián đoạn.

### Yêu cầu

1. Chỉ ra ít nhất **sáu nguy cơ bypass** và xác định trust boundary liên quan.
2. Viết một security objective bảo vệ thao tác `change-owner`.
3. Phân biệt **quyền kết nối mạng**, **identity của Preview Worker**, **quyền thay owner** và **quyền đối với document cụ thể**.
4. Đề xuất một luồng migration hợp lệ có phê duyệt, job record, version và quyền workload giới hạn.
5. Viết ba negative tests, một failure test, một concurrency test và một positive test.
6. Nêu hai chỉ số vận hành chứng minh kiểm soát mới không gây gián đoạn vượt mục tiêu.

### Gợi ý đáp án

| Phát hiện | Nguy cơ | Hướng sửa |
| --- | --- | --- |
| Header `X-Internal` tự khai | Bất kỳ caller có reachability có thể giả internal | Xác thực peer/service và kiểm tra action theo workload. |
| `tenant_id` nhận từ body | Di chuyển tài liệu chéo tenant ngoài quyền | Lấy tenant và owner từ nguồn thẩm quyền, xác minh scope job. |
| Endpoint migration có quyền riêng không rõ | Truy cập không qua kiểm tra người quản lý dự án | Quyền `document:change-owner` và phê duyệt phù hợp. |
| Preview Worker gọi được Document Service | Workload ít quyền trở thành con đường đổi owner | Chỉ cấp `preview:generate`, không cấp `document:change-owner`. |
| Credential DB dùng chung | Chiếm quyền một thành phần có thể sửa dữ liệu như thành phần khác | Identity và DB grants riêng theo nhiệm vụ. |
| Không audit migration | Khó phát hiện/đối soát thay owner trái phép | Ghi actor, approver, job, resource, version, quyết định. |
| Fail-open khi PDP lỗi | Lỗi dependency trở thành quyền thay owner | Từ chối hoặc hoãn thao tác nhạy cảm, có telemetry. |
| Ops Dashboard tự chạy migration | Có thể bỏ quy trình kiểm soát/SoD | Xác thực quản trị, quyền hạt mịn và workflow phê duyệt. |

**Mục tiêu tham khảo:**

> `OBJ-OWNER-01`: Mọi lần thay owner tài liệu, dù đi qua dashboard, API hay job nội bộ, chỉ được thực hiện theo job đã được ủy quyền và phê duyệt đúng phạm vi, bởi workload có quyền tác động cụ thể; actor/tenant/owner/version phải được xác minh từ nguồn thẩm quyền và không có cập nhật khi thiếu bằng chứng.

**Các ca thử:**

- **Positive:** operator được cấp quyền tạo migration, reviewer đủ thẩm quyền duyệt; worker được chỉ định chạy đúng job/revision và audit thành công.
- **Negative 1:** Preview Worker dùng identity hợp lệ nhưng cố gọi `change-owner`; bị từ chối.
- **Negative 2:** caller tự gắn `X-Internal: true` và JSON chỉ tenant khác; không thay dữ liệu.
- **Negative 3:** job thuộc tenant A yêu cầu sửa tài liệu tenant B; không có thay đổi owner.
- **Failure:** PDP timeout hoặc không tải được job; không thực hiện chuyển owner trái quyền.
- **Concurrency:** owner hoặc revision đổi giữa lúc kiểm tra và lúc cập nhật; conditional write/transaction phải ngăn dùng approval cũ.

Theo dõi p95 latency migration/authz, tỷ lệ job hợp lệ thất bại và số lần retry, cùng số request bị từ chối do sai phạm vi. **Không điều chỉnh cho phép bừa để giảm tỷ lệ lỗi**, mà tối ưu phụ thuộc và quy trình xử lý hợp lệ.

## 19. Checklist rà soát “Không tin internal endpoint mặc định”

- [ ] Mọi tài sản và thao tác nhạy cảm đều có security objective áp dụng cho public, internal, admin, worker và queue.
- [ ] Đã liệt kê **tất cả đường** đến cùng side effect, kể cả legacy, scheduler, webhook, direct-origin và script vận hành.
- [ ] Không dùng private IP, localhost, VPC, DNS nội bộ hoặc tên đường dẫn như chứng cứ phân quyền duy nhất.
- [ ] Caller service được xác thực từ workload identity/credential đáng tin, không từ `X-Internal` hay header tự khai.
- [ ] Service identity có permission hạt mịn theo action, tài nguyên, tenant và điều kiện cần thiết.
- [ ] Tác vụ `on behalf of` có cơ chế delegation được xác minh, phân biệt initiating actor và effective workload.
- [ ] Gateway và origin có ranh giới header/identity rõ; caller direct-origin không giả mạo được context đáng tin.
- [ ] Mọi đường nội bộ có PEP phù hợp; business authorization không chỉ nằm ở UI hoặc Gateway.
- [ ] Job, event, queue và worker kiểm tra nguồn, trạng thái, revision và quyền trước side effect.
- [ ] DB/storage, queue, secret và IAM quyền tối thiểu; không dùng chung admin credential cho mọi thành phần.
- [ ] Có ingress/egress filtering, phân đoạn mạng và kiểm tra reachability thực tế như lớp bổ sung.
- [ ] Health/metrics/debug/admin được phân loại theo tác động; debug có quyền cao bị giới hạn hoặc tắt.
- [ ] Chính sách mặc định từ chối, không có `allow_on_error` hay đường fallback làm bỏ qua kiểm soát nhạy cảm.
- [ ] Đã kiểm tra SSRF/confused deputy theo threat model và không để một fetcher có quyền tới admin plane không cần thiết.
- [ ] Có negative tests cho spoofed header, wrong workload, wrong tenant, direct-origin, queue replay và endpoint legacy.
- [ ] Có positive/failure/concurrency tests, kiểm tra cả dữ liệu cuối, event, output và audit.
- [ ] Có owner cho mỗi route/job/policy, log tối thiểu đủ điều tra và chỉ số phát hiện drift.
- [ ] Mọi ngoại lệ admin/break-glass có thời hạn, quyền phù hợp, lý do, ghi nhận và hậu kiểm.

**Kết luận:** “Internal” là nhãn **triển khai**, không phải một quyền. Một kiến trúc thực sự **non-bypassable** không sụp đổ khi attacker biết endpoint, có đường kết nối từ một workload ít đặc quyền hoặc tìm được lối đi quanh Gateway. Để đạt điều đó, hãy xác minh **ai gọi, được phép làm gì, trên tài nguyên nào và trong trạng thái nào** ở mọi điểm tạo tác động; kết hợp phân đoạn mạng, định danh workload, đặc quyền tối thiểu, kiểm tra nghiệp vụ và thất bại an toàn để giảm bề mặt tấn công mà vẫn duy trì hoạt động hợp lệ.
