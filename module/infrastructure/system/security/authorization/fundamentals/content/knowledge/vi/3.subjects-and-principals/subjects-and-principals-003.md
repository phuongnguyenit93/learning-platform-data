# Workload identity: danh tính của dịch vụ và tác vụ tự động

Trong một hệ thống hiện đại, không phải mọi yêu cầu truy cập đều do người dùng trực tiếp gửi. Một API có thể gọi API khác, một worker nền có thể xuất hóa đơn, một lịch chạy tự động có thể đồng bộ dữ liệu, hoặc một pipeline CI/CD có thể triển khai ứng dụng. Những thành phần đó cũng cần được **nhận diện, xác thực và cấp quyền**.

**Workload identity** là danh tính được cấp cho **khối lượng công việc đang chạy** (workload), chẳng hạn service, container, pod, job, function hoặc tác vụ tự động, để workload chứng minh nó là ai khi tương tác với hệ thống khác. Danh tính này có thể được thể hiện thông qua token ngắn hạn, chứng chỉ mTLS hoặc một cơ chế xác thực được nền tảng tin cậy. Sau khi xác thực, hệ thống đích phải quyết định workload **được làm gì trên tài nguyên nào trong ngữ cảnh nào**.

Trong chương **Subject và principal**, workload identity là trường hợp quan trọng của **chủ thể không phải con người** (non-human identity). Bài học kết nối workload identity với nền tảng authorization: **subject – action – resource – context**, RBAC, ABAC, quyền cấp đối tượng, phân vùng tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích workload identity và phân biệt nó với workload, runtime instance, service account, credential, subject và principal.
2. Mô tả luồng máy với máy: workload nhận bằng chứng định danh, bên nhận **xác thực** bằng chứng, ánh xạ thành principal rồi mới **cấp quyền**.
3. Nhận diện ưu nhược điểm của API key, client secret, token ngắn hạn, federation và chứng chỉ mTLS trong xác thực workload.
4. Thiết kế quyền cho service/worker theo nguyên tắc tối thiểu, có ranh giới môi trường, tenant, đối tượng và hành động.
5. Giải thích vì sao một danh tính workload hợp lệ **không tự động mang quyền của người dùng** mà workload đang xử lý tác vụ thay.
6. Đọc được ví dụ triển khai server, phát hiện lỗi lộ credential, giả mạo danh tính, cấp quyền quá rộng và sử dụng sai token.
7. Lập ma trận kiểm thử quyền giữa các service, tenant, tài nguyên và trạng thái job.

## 2. Workload identity là gì, và vì sao cần?

Hãy xét hệ thống hóa đơn phục vụ nhiều tenant:

- **Web API** nhận yêu cầu xuất hóa đơn từ người dùng.
- **Export worker** nhận một job đã được phê duyệt và tạo file PDF/CSV.
- **Notification service** gửi thông báo hoàn tất.
- **Deployment runner** triển khai phiên bản mới lên môi trường production.

Các thành phần trên là workload. Khi export worker kết nối đến kho hóa đơn, hệ thống cần biết **đúng worker nào đang gọi**, **worker đó thuộc môi trường và phạm vi nào**, và **worker được phép xử lý job nào**. Nếu tất cả cùng dùng một mật khẩu dùng chung, hệ thống khó tách quyền, thu hồi riêng và truy vết chính xác khi xảy ra sự cố.

Workload identity giải quyết bài toán **danh tính và tín nhiệm giữa các thành phần chạy tự động**. Nó tạo cơ sở để áp dụng các quyết định quyền khác nhau cho từng service, thay vì cho rằng “lưu lượng từ mạng nội bộ thì đáng tin”.

Một số ví dụ:

| Workload | Danh tính mong muốn | Quyền cần thiết |
|---|---|---|
| order-api trong production | production/order-api | Đọc/sửa đơn theo chính sách nghiệp vụ |
| invoice-export-worker | production/invoice-export-worker | Đọc hóa đơn của job đã được giao; ghi kết quả xuất |
| notification-worker | production/notification-worker | Đọc dữ liệu thông báo tối thiểu, gửi thông báo |
| backup-job | production/backup-job | Đọc dữ liệu sao lưu theo phạm vi và thời gian |
| ci-deploy-runner | CI/deploy-production | Triển khai phiên bản đã phê duyệt tới môi trường production |

Hai workload cùng thuộc một hệ thống không nhất thiết có cùng danh tính hoặc quyền. Nên cấp danh tính riêng cho các nhóm workload có trách nhiệm và mức rủi ro khác nhau.

## 3. Phân biệt workload, identity, credential, subject và principal

Những thuật ngữ này liên quan nhưng không đồng nghĩa.

| Thuật ngữ | Vai trò | Ví dụ |
|---|---|---|
| **Workload** | Phần mềm/tác vụ đang hoạt động | Container chạy invoice-export-worker |
| **Workload instance** | Một bản chạy cụ thể của workload | Pod export-worker-7f4 trong namespace production |
| **Workload identity** | Danh tính logic được nền tảng gắn cho workload | production/invoice-export-worker |
| **Service account** | Tài khoản kỹ thuật được quản lý bởi nền tảng hoặc hệ thống | Kubernetes ServiceAccount invoice-exporter hoặc tài khoản dịch vụ trong IAM |
| **Credential** | Bằng chứng dùng khi xác thực danh tính | Token, chứng chỉ và khóa riêng, API key |
| **Subject** | Thực thể đang yêu cầu thực hiện hành động | Workload export-worker được nhận diện |
| **Principal** | Biểu diễn danh tính đã được hệ thống tiếp nhận và tin cậy sau xác thực | Principal có id=svc-exporter-prod, type=workload, permissions được tra cứu |

Một workload identity có thể được dùng bởi nhiều **instance** hợp lệ của cùng một ứng dụng khi autoscale. Vì vậy, nó không nhất thiết xác định từng container duy nhất. Muốn truy vết đến bản chạy cụ thể, có thể ghi thêm workload instance ID, pod UID, job run ID hoặc request ID trong log, từ nguồn có thể tin cậy.

**Service account không đồng nghĩa với credential.** Service account là một thực thể định danh hoặc điểm gắn quyền; token/chứng chỉ là vật được dùng để chứng minh quyền sử dụng danh tính đó. Thay token có thể không đổi identity, còn thu hồi hoặc hạn chế service account có thể tác động tới mọi instance dùng identity đó.

**Principal không nên được tạo từ dữ liệu tự khai báo.** Một client gửi header **X-Service-Name: invoice-export-worker** mới chỉ đưa ra một chuỗi ký tự; server phải dùng bằng chứng mật mã hoặc cơ chế xác thực đáng tin cậy trước khi ánh xạ sang principal.

### Subject của một request không luôn là người dùng

Với request do người dùng tự gọi, subject thường là user. Với request máy với máy, subject có thể là service account hoặc workload. Với job chạy thay người dùng, hệ thống có thể cần **hai danh tính**:

- **Actor thực thi:** workload nào đang thực hiện lời gọi, ví dụ invoice-export-worker.
- **Initiator/delegator:** người dùng nào đã yêu cầu hoặc ủy quyền cho job, ví dụ U-17.

Danh tính người dùng khởi tạo **không tự chuyển thành** quyền của worker. Server phải xác minh cơ chế ủy quyền, thời hạn và phạm vi của job; sau đó quyết định quyền dựa trên actor, hành động, resource và ngữ cảnh đã được kiểm soát.

## 4. Chu trình định danh và quyết định quyền

Một mô hình tổng quát:

~~~mermaid
sequenceDiagram
    participant W as Workload gọi
    participant I as Nền tảng cấp danh tính
    participant A as API đích
    participant P as Policy/Quyền
    participant R as Resource store

    W->>I: Chứng minh môi trường và workload được gán
    I-->>W: Token/chứng chỉ hợp lệ có thời hạn
    W->>A: Gửi yêu cầu + bằng chứng danh tính
    A->>A: AuthN: kiểm tra issuer, chữ ký hoặc mTLS, audience, hạn dùng
    A->>P: Ánh xạ principal, action, resource, context
    P-->>A: Allow hoặc Deny
    alt Allow
        A->>R: Truy cập tài nguyên trong phạm vi cho phép
        R-->>A: Kết quả
        A-->>W: Thành công
    else Deny
        A-->>W: Từ chối
    end
~~~

Có bốn điểm tách biệt:

1. **Gắn danh tính cho workload:** Nền tảng xác định workload nào có quyền nhận token/chứng chỉ tương ứng. Đây là ranh giới tin cậy quan trọng: nếu pod/runner bất kỳ có thể nhận credential của worker nhạy cảm thì danh tính không còn ý nghĩa.
2. **Authentication (AuthN):** API kiểm tra bằng chứng để biết danh tính được xác thực. Ví dụ, chữ ký token phải hợp lệ, nhà phát hành được tin cậy, token được cấp đúng bên nhận, chưa hết hạn; hoặc chứng chỉ mTLS phải được xác minh theo chuỗi tín nhiệm và chính sách nhận dạng phù hợp.
3. **Principal mapping:** API ánh xạ danh tính ngoại vi đã xác minh sang principal nội bộ. Thông tin quyền có thể được tra từ directory/IAM/policy service. Không coi mọi claim do client gắn thêm là quyền đương nhiên.
4. **Authorization (AuthZ):** Dựa trên principal đã xác thực, hành động và tài nguyên thực tế, server đánh giá điều kiện quyền. **AuthN thành công vẫn có thể dẫn tới AuthZ từ chối**.

Nếu chính sách yêu cầu kiểm tra trạng thái hiện tại của resource, hãy đọc trạng thái đó từ nguồn đáng tin cậy. Token tự nó thường không chứng minh worker được truy cập **một hóa đơn cụ thể**.

## 5. Cơ chế chứng minh workload identity

Các cơ chế triển khai khác nhau ở thời hạn, độ gắn kết với môi trường và cách vận hành.

| Cơ chế | Cách hoạt động | Lưu ý về rủi ro và phạm vi |
|---|---|---|
| **API key** | Workload mang một chuỗi bí mật để server kiểm tra | Dễ triển khai nhưng thường là credential dài hạn; cần quản lý vòng đời, scope và tránh chia sẻ giữa service |
| **Client ID + client secret** | Client xác thực với authorization server để lấy access token, ví dụ theo OAuth 2.0 client credentials | Bảo vệ secret, giới hạn token theo audience/scope, luân phiên và thu hồi secret |
| **Token ngắn hạn do nền tảng cấp** | Runtime nhận token chứng thực workload/sa, dùng gọi dịch vụ đích | Kiểm tra issuer, audience, thời hạn, subject; việc phát token phải ràng buộc với đúng workload |
| **Federation/token exchange** | Workload dùng bằng chứng từ một miền tin cậy để đổi lấy credential ngắn hạn ở hệ thống khác | Chỉ tin issuer và điều kiện subject/audience đã cấu hình; hạn chế quyền của credential được đổi |
| **mTLS/X.509** | Hai bên dùng chứng chỉ trong bắt tay TLS; bên nhận xác minh chứng chỉ của client | Bảo vệ khóa riêng, kiểm tra danh tính trong chứng chỉ, trust domain và vòng đời chứng chỉ |
| **SPIFFE/SPIRE** | Chuẩn danh tính workload và cơ chế cấp SVID (ví dụ chứng chỉ X.509 hoặc JWT) cho workload hợp lệ | Bên nhận vẫn phải xác minh SVID và áp dụng policy cấp quyền riêng |

**Ưu tiên credential ngắn hạn, có phạm vi rõ và được cấp qua nền tảng đáng tin cậy** khi hạ tầng hỗ trợ. Chúng giảm nhu cầu lưu secret dài hạn trong mã nguồn, container image hoặc cấu hình. Tuy nhiên token ngắn hạn bị đánh cắp vẫn có thể bị lạm dụng trong thời gian hiệu lực; cần giảm khả năng lộ và giới hạn audience, phạm vi truy cập.

### 5.1. Danh tính workload trong Kubernetes

Kubernetes ServiceAccount là một ví dụ quen thuộc về danh tính gắn cho Pod. Pod có thể sử dụng token ServiceAccount dạng projected volume, thường với thời hạn và audience được yêu cầu, để xác thực với hệ thống hỗ trợ phù hợp.

Điều cần nhớ:

- ServiceAccount chỉ có ý nghĩa trong ranh giới tin cậy tương ứng. Một hệ thống bên ngoài không thể chỉ dựa vào chuỗi tên ServiceAccount tự khai báo để nhận diện workload.
- Bên nhận token phải xác minh **issuer đáng tin**, **chữ ký**, **audience**, **thời hạn** và các thông tin ràng buộc cần thiết; tùy mô hình còn phải xử lý việc token hoặc workload bị thu hồi/xóa.
- Không cho nhiều service trách nhiệm khác nhau dùng chung ServiceAccount đặc quyền nếu không cần thiết.
- Quyền của ServiceAccount với **Kubernetes API** (Kubernetes RBAC) **không mặc nhiên là quyền nghiệp vụ** với hóa đơn, tài liệu hoặc dữ liệu các tenant trong ứng dụng.
- Quyền mount credential và truy cập dữ liệu token trong pod cần được kiểm soát; tránh gửi token vào log hoặc truyền qua các hệ thống không cần đến nó.

Trong môi trường cloud, workload identity federation có thể ánh xạ danh tính Kubernetes hoặc OIDC từ runner sang một principal IAM bên ngoài. **Điều kiện tin cậy phải ràng buộc rõ issuer, subject và context**; nếu cấu hình rộng kiểu “mọi workload của cluster đều được nhận quyền production”, mục tiêu phân quyền bị phá vỡ.

### 5.2. Ví dụ khái niệm với SPIFFE ID

Một định danh dạng SPIFFE có thể là:

~~~text
spiffe://corp.example/ns/production/sa/invoice-export-worker
~~~

Đây là **ví dụ định danh logic**, không phải token hay chứng chỉ để xác thực. Bên nhận phải kiểm chứng SVID đi kèm theo trust bundle/trust domain thích hợp, sau đó quyết định quyền đối với SPIFFE ID đã xác minh. Không cấp quyền chỉ vì request tự khai báo chuỗi SPIFFE ID trong header.

## 6. Từ identity đến principal và quyền

Xét ví dụ:

| Trường | Giá trị mẫu |
|---|---|
| Identity đã xác thực | workload production/invoice-export-worker |
| Principal nội bộ | svc-exporter-prod |
| Permission được cấp | invoice:read:assigned, export-job:execute |
| Resource cần truy cập | ExportJob J-104 và Invoice I-509 |
| Tenant gắn với job | T-ALPHA |
| Điều kiện | Job được giao cho principal này, trạng thái queued, dữ liệu thuộc cùng tenant |

Một yêu cầu từ **svc-exporter-prod** tới job **J-104** chỉ được cho phép khi cả permission lẫn các điều kiện của job đều thỏa. Danh tính worker hợp lệ **không đủ** để tự chọn một invoiceId bất kỳ ở T-BETA rồi xuất dữ liệu.

Có thể biểu diễn policy:

~~~text
ALLOW run_export(subject, job, context)
  WHEN subject.type == "workload"
   AND subject.enabled
   AND subject.permissions contains "export-job:execute"
   AND job.assignedPrincipalId == subject.id
   AND job.status == "queued"
   AND job.tenantId == context.authorizedTenantId
   AND context.environment == "production"
ELSE DENY
~~~

Ví dụ trên giả định **authorizedTenantId** được server suy ra từ bản ghi job và cấu hình ủy quyền đáng tin cậy. Nếu chính sách cho phép worker đa tenant, cần thiết kế rõ cách ràng buộc mỗi job với đúng tenant, thay vì tin vào tenantId tự truyền trong request.

### 6.1. RBAC, ABAC và quyền cấp đối tượng

**RBAC:** Gán vai trò như **invoice-exporter** cho principal, vai trò cấp các permission cần thiết. Vai trò giúp quản lý quyền theo chức năng, nhưng chỉ nên có phạm vi tương ứng với service và môi trường.

**ABAC:** Thêm thuộc tính của principal, job, tài nguyên và môi trường. Ví dụ: Chỉ xử lý job đang **queued**, chỉ hoạt động trong **production** và chỉ xuất tài liệu ở mức phân loại phù hợp.

**Quyền cấp đối tượng/quan hệ:** Kiểm tra **job.assignedPrincipalId** bằng principal hiện tại, hoặc đối chiếu bảng phân công task/tenant; worker không được tự thay ID để chạy job của worker khác.

Trong multi-tenant, kiểm tra **tenant boundary** là điều kiện riêng cần có. Các permission như **invoice:read** không nên được hiểu là “đọc hóa đơn của mọi tenant”. Một cơ chế chia sẻ liên tenant nếu có phải được thiết kế, giới hạn và kiểm toán tường minh.

### 6.2. Quyền được phép truy cập khác với quyền ủy nhiệm

Có hai câu hỏi độc lập khi worker xử lý tác vụ thay người dùng:

1. **Worker được phép chạy loại tác vụ này và gọi API nào?** Đây là quyền của workload principal.
2. **Job cụ thể có được khởi tạo hợp lệ cho người dùng/tenant/tài nguyên đó không?** Đây là quyền tạo job, có thể gắn với user đã xác thực và policy nghiệp vụ.

Một job có thể lưu bằng chứng ủy quyền đã được server xác minh tại thời điểm tạo, hoặc hệ thống có thể kiểm tra lại quyền trước khi chạy. Cần lựa chọn rõ hành vi khi quyền người dùng bị thu hồi sau lúc xếp hàng, nhất là đối với thao tác nhạy cảm. Không ghi username vào request của worker rồi tự coi worker là người dùng đó.

## 7. Ví dụ triển khai phía server: export worker

Ví dụ TypeScript dưới đây minh họa **kết hợp AuthN với AuthZ**. Giả định middleware **authenticateWorkload** đã xác minh token/chứng chỉ dựa trên cấu hình tin cậy, ánh xạ identity tới principal đã đăng ký trong hệ thống và gắn **req.workloadPrincipal**. Ở ví dụ, tenant và phân công job được lấy từ cơ sở dữ liệu server.

~~~ts
type WorkloadPrincipal = {
  type: "workload";
  id: string;
  environment: "development" | "staging" | "production";
  permissions: ReadonlySet<string>;
  enabled: boolean;
};

type ExportJob = {
  id: string;
  tenantId: string;
  assignedPrincipalId: string;
  status: "queued" | "running" | "completed" | "failed";
  invoiceIds: readonly string[];
};

function canExecuteExport(
  principal: WorkloadPrincipal,
  job: ExportJob
): boolean {
  return (
    principal.type === "workload" &&
    principal.enabled &&
    principal.environment === "production" &&
    principal.permissions.has("export-job:execute") &&
    job.assignedPrincipalId === principal.id &&
    job.status === "queued"
  );
}

app.post(
  "/internal/export-jobs/:id/execute",
  authenticateWorkload,
  async (req, res) => {
    const principal = req.workloadPrincipal as WorkloadPrincipal;

    // Đọc job theo ID nhưng không tin các trường tenant/owner client gửi.
    const job = await exportJobs.findById(req.params.id);
    if (!job) return res.sendStatus(404);

    if (!canExecuteExport(principal, job)) {
      return res.sendStatus(403);
    }

    // Đặt job vào trạng thái running bằng cập nhật có điều kiện nguyên tử.
    // Repository phải xác minh lại assignedPrincipalId và status=queued.
    const reserved = await exportJobs.reserveIfQueuedAndAssigned(
      job.id,
      principal.id
    );
    if (!reserved) return res.sendStatus(409);

    // Hệ thống xử lý job phải truy vấn invoice theo tenantId của job
    // và xác minh các invoiceIds đều thuộc tenant và phạm vi hợp lệ.
    await exportQueue.enqueue({
      jobId: job.id,
      tenantId: job.tenantId,
    });

    return res.status(202).json({ jobId: job.id, status: "accepted" });
  }
);
~~~

Đây là đoạn **minh họa logic**, chưa phải ứng dụng hoàn chỉnh. Production cần cơ chế giao dịch/outbox hoặc cơ chế khôi phục nếu việc chuyển trạng thái job thành công nhưng enqueue thất bại, giới hạn quyền của worker thực sự đọc invoice, và kiểm soát đầu vào/job timeout/retry. Quan trọng hơn, **hệ thống chạy tác vụ sau khi enqueue cũng phải có danh tính riêng và áp dụng chính sách tương ứng**, không dựa vào việc endpoint trước đó đã kiểm tra quyền.

**Các bước kiểm tra cần giữ đúng thứ tự:**

1. Xác minh credential được phát cho workload hợp lệ, kiểm tra principal còn được phép hoạt động.
2. Xác định hành động cụ thể mà API thực thi (**export-job:execute**).
3. Lấy job từ dữ liệu tin cậy; đối chiếu principal được giao, trạng thái và môi trường.
4. Chốt điều kiện quan trọng tại thời điểm cập nhật để giảm lỗi **TOCTOU** (time of check/time of use).
5. Khi đọc hóa đơn, truy vấn giới hạn đúng **job.tenantId** và kiểm tra từng đối tượng theo policy của job.
6. Ghi audit actor là workload, kèm jobId, tenantId, quyết định và người khởi tạo nếu đã được xác minh.

### 7.1. AuthN cho token: kiểm tra gì?

Nếu API chấp nhận access token/JWT, phần xác thực phải do thư viện hoặc thành phần bảo mật được cấu hình đúng đảm trách. Các thông tin cần xác minh tùy giao thức:

| Nội dung | Ý nghĩa |
|---|---|
| Chữ ký và khóa tin cậy | Token thực sự do bên phát hành đáng tin cấp, không bị sửa |
| **iss** (issuer) | Token đến từ đúng nhà phát hành được cấu hình |
| **aud** (audience) | Token dành cho API hoặc tài nguyên đích này |
| **exp**, **nbf** (nếu áp dụng) | Token đang trong khoảng hiệu lực |
| **sub** (subject) | Danh tính đã được issuer xác nhận, dùng cùng issuer để ánh xạ tới workload |
| Loại token và cơ chế thu hồi | Access token hoặc SVID phải đúng mục đích; áp dụng chính sách thu hồi/trạng thái danh tính |
| Cấu hình thuật toán | Chỉ chấp nhận thuật toán/chế độ xác minh được cấu hình an toàn; không tin giá trị do token tự chỉ định ngoài chính sách |

Không nên chỉ giải mã Base64 payload rồi đọc **sub**; giải mã không phải xác minh. Không dùng **ID token** thay cho access token ở API nếu hệ thống không thiết kế và xác minh cho mục đích đó. Không chấp nhận token dành cho một dịch vụ khác chỉ vì chữ ký đúng: đó là lý do kiểm tra **audience** quan trọng.

Nếu dùng **mTLS**, phải xác minh chứng chỉ client và ánh xạ danh tính từ thuộc tính được PKI của hệ thống kiểm soát, không tin header biểu diễn certificate từ client trực tiếp. Khi đặt sau reverse proxy, thông tin danh tính được chuyển tiếp chỉ đáng tin nếu proxy đã xác thực và đường truyền nội bộ, header forwarding được bảo vệ thích hợp.

## 8. Federation và ranh giới tin cậy

Federation cho phép một workload đã có danh tính trong nền tảng A nhận quyền truy cập có giới hạn tại nền tảng B mà không phải nhúng một secret dài hạn của B vào mã hoặc CI/CD.

Ví dụ: runner CI có token danh tính từ một issuer đáng tin. Cloud IAM được cấu hình chỉ cho phép đổi token sang credential triển khai khi tất cả điều kiện đúng: issuer phù hợp, audience phù hợp, subject là đúng repository/workflow/branch hoặc môi trường đã cho phép, và quyền nhận được chỉ đủ deploy đúng mục tiêu.

~~~mermaid
flowchart LR
    W["Runner/Pod"] -->|"Bằng chứng danh tính ngắn hạn"| IDP["Issuer được tin cậy"]
    W -->|"Token đã cấp"| STS["Dịch vụ federation / token exchange"]
    IDP -.->|"Trust configuration"| STS
    STS -->|"Credential giới hạn quyền"| C["Cloud API"]
    C -->|"IAM policy + tài nguyên đích"| R["Deploy hoặc tác vụ"]
~~~

**Điểm cần phân biệt:** Một issuer được tin cậy không có nghĩa **mọi subject của issuer đều được cấp quyền cao**. Chính sách liên kết (trust policy) phải xác định workload, điều kiện môi trường, audience và các ràng buộc khác. Credential được cấp sau federation còn phải bị giới hạn bằng policy của hệ thống đích.

### 8.1. Trust domain và môi trường

Tránh dùng chung một identity đặc quyền cho development, staging và production. Định danh có thể chứa ngữ cảnh môi trường, nhưng **tên có chữ production không tự chứng minh workload thực sự chạy trong production**. Nền tảng cấp danh tính phải bảo đảm ràng buộc đó bằng cấu hình và kiểm tra thích hợp.

Đối với nhiều cluster/tenant, cần xác định trust domain rõ ràng để không vô tình coi hai ServiceAccount cùng tên nhưng thuộc nguồn khác nhau là cùng một principal.

### 8.2. Quyền tạm thời và thu hồi

Credential ngắn hạn giúp giảm thời gian lạm dụng nếu bị lộ nhưng có độ trễ thu hồi tùy cơ chế. Với quyền nhạy cảm, cần cân nhắc:

- Thời gian sống phù hợp với tác vụ, tự động gia hạn/luân phiên nếu cần.
- Vô hiệu hóa service account hoặc mapping principal đã bị thu hồi.
- Tra cứu quyền hiện thời hoặc dùng phiên bản policy phù hợp để giảm quyền cũ tồn tại trong cache.
- Thời gian đồng bộ clock, sai lệch thời gian cho phép và xử lý token sắp hết hạn.
- Quy trình khóa credential và tìm kiếm tác vụ liên quan khi phát hiện lộ bí mật.

## 9. Các lỗi bảo mật thường gặp với workload identity

### 9.1. Một credential dùng chung cho mọi service

Nếu order-api, invoice-worker và backup-job dùng cùng API key, bên nhận khó phân biệt hành vi, không thể thu hồi một service mà không ảnh hưởng các service còn lại, và dễ cấp quyền theo **mẫu số chung quá rộng**. Tách principal và credential theo trách nhiệm giúp áp dụng nguyên tắc **least privilege** và audit chính xác hơn.

### 9.2. Coi “chạy bên trong VPC/cluster” là đã xác thực

Vị trí mạng có thể là một lớp bảo vệ nhưng không xác minh ứng dụng cụ thể. Workload bị xâm nhập hoặc triển khai sai có thể gọi ngang tới dịch vụ khác. API nhạy cảm cần xác thực caller và quyết định quyền riêng, kể cả trên mạng nội bộ.

### 9.3. Tin header tự khai báo hoặc JWT chưa xác minh

~~~http
POST /internal/export-jobs/J-104/execute HTTP/1.1
X-Service-Name: invoice-export-worker
X-Tenant-Id: T-ALPHA
~~~

Hai header trên chỉ là **đầu vào có thể bị giả mạo** nếu client được gửi trực tiếp. Dùng principal từ cơ chế xác thực đáng tin và tenant từ dữ liệu phân công/server. Tương tự, không cấp quyền bằng cách đọc **sub**, **role**, **tenantId** từ JWT mà chưa xác minh issuer, chữ ký và audience.

### 9.4. Credential có quyền quá rộng hoặc lưu sai vị trí

Đặt API key cloud có quyền admin trong repository, container image, biến môi trường được in ra log hoặc secret dùng chung nhiều service làm tăng phạm vi ảnh hưởng nếu bị lộ. Khi khả thi, dùng identity gắn runtime và credential ngắn hạn; hạn chế quyền đọc secret, tránh xuất hiện token trong lỗi, trace hoặc artifact CI.

### 9.5. Confused deputy: dịch vụ có quyền mạnh làm hộ yêu cầu sai

Giả sử export-worker có quyền đọc nhiều hóa đơn để phục vụ job hợp lệ. Một service khác có quyền thấp gửi **invoiceId của tenant khác** và yêu cầu export-worker xuất giúp. Nếu export-worker chỉ kiểm tra danh tính của chính nó khi đọc DB mà không kiểm tra **job/ủy quyền và tenant của yêu cầu**, quyền cao của worker có thể bị lợi dụng. Đây là tình huống **confused deputy**.

Cách giảm rủi ro là xác thực caller, chỉ nhận tác vụ đã được ủy quyền từ nguồn đáng tin cậy, kiểm tra job được giao, tenant, danh sách đối tượng và hành động; không chấp nhận mục tiêu tùy ý chỉ vì worker có quyền kỹ thuật để truy cập.

### 9.6. Gộp danh tính người dùng và danh tính worker

Worker không được tự khai rằng “tôi là U-17” bằng request header để dùng quyền của U-17. Nếu có cơ chế **on behalf of**, thông tin ủy nhiệm phải được xác minh, ràng buộc audience, thời hạn và scope; hoặc job phải có bản ghi phê duyệt đáng tin, với chính sách rõ khi quyền của người dùng thay đổi.

### 9.7. Quên kiểm tra quyền ở các đường truy cập khác

Một service được chặn ở REST API nhưng có thể đọc DB trực tiếp bằng credential rộng, gọi GraphQL resolver khác, nhận event không được kiểm tra hay chạy tác vụ nền dưới principal quá mạnh. Cần kiểm soát tại **mọi ranh giới truy cập tài nguyên quan trọng**: API, hàng đợi, kho dữ liệu, storage và công cụ vận hành.

### 9.8. Token replay hoặc dùng nhầm audience

Bearer token bị đánh cắp có thể bị gửi lại trong thời hạn hiệu lực. Giới hạn TTL, audience và scope; bảo vệ đường truyền, nơi lưu trữ, log và quyền đọc token. Với hệ thống cần bảo đảm cao, cân nhắc credential có ràng buộc người giữ khóa hoặc mTLS tùy kiến trúc. Token dành cho notification-api không được dùng gọi billing-api nếu audience không phù hợp.

## 10. Kiểm toán workload: ghi rõ ai làm và làm thay ai

Với hoạt động máy với máy, log chỉ ghi **“system”** hoặc **“admin”** là quá ít thông tin. Audit nên thể hiện các thành phần được xác minh:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| actorType | workload | Cho biết tác nhân không phải người dùng |
| principalId / workloadId | svc-exporter-prod | Danh tính được xác thực |
| instanceId / runId | job-run-219 | Bản chạy cụ thể nếu có nguồn đáng tin |
| initiatorUserId | U-17 | Người khởi tạo tác vụ, nếu đã xác minh |
| action | export-job:execute | Thao tác được yêu cầu |
| resourceType / resourceId | ExportJob / J-104 | Đối tượng cụ thể |
| tenantId | T-ALPHA | Ranh giới dữ liệu |
| decision / reason | DENY / NOT_ASSIGNED | Kết quả và nguyên nhân |
| policyVersion / requestId | v12 / req-7b2 | Truy vết policy và liên kết các hệ thống |

Ví dụ một bản ghi kiểm toán tối giản:

~~~json
{
  "actorType": "workload",
  "principalId": "svc-exporter-prod",
  "initiatorUserId": "U-17",
  "action": "export-job:execute",
  "resourceType": "ExportJob",
  "resourceId": "J-104",
  "tenantId": "T-ALPHA",
  "decision": "DENY",
  "reason": "JOB_NOT_ASSIGNED",
  "policyVersion": "v12",
  "requestId": "req-7b2"
}
~~~

Audit không thay thế việc chặn hành động. Cần bảo vệ tính toàn vẹn/quyền đọc của log và **không ghi token, private key, client secret hoặc dữ liệu hóa đơn không cần thiết**. Tùy chính sách riêng tư và vận hành, có thể lưu tham chiếu thay vì lưu nội dung nhạy cảm.

## 11. Bộ ca kiểm thử workload identity

Thiết lập mô hình:

- **W-EXPORT-PROD** là workload xuất hóa đơn production, được gán permission **export-job:execute**, nhận job của mình.
- **W-NOTIFY-PROD** là workload gửi thông báo, chỉ có permission **notification:send**.
- **W-EXPORT-STAGING** là worker staging, không được gọi API production.
- Job **J-104** thuộc **T-ALPHA** và được giao W-EXPORT-PROD; job **J-205** thuộc **T-BETA** và được giao một worker khác.
- Job có thể ở trạng thái **queued**, **running** hoặc **completed**.

| Ca | Đầu vào / tình huống | Kết quả mong đợi |
|---|---|---|
| 1. Không có credential | Gọi API cần xác thực workload mà không có token/chứng chỉ | Từ chối xác thực, thường là 401 với API bearer |
| 2. Token không hợp lệ | Token sai chữ ký hoặc issuer không được tin cậy | Từ chối xác thực |
| 3. Sai audience | Token hợp lệ nhưng dành cho API khác | Từ chối xác thực |
| 4. Token hết hạn | Token quá exp hoặc chưa tới nbf | Từ chối xác thực |
| 5. Giả header | Gửi X-Service-Name: W-EXPORT-PROD mà không có bằng chứng hợp lệ | Không được nhận diện là W-EXPORT-PROD |
| 6. Đúng workload, đúng job | W-EXPORT-PROD chạy J-104 đang queued | Allow nếu các điều kiện và dữ liệu liên quan hợp lệ |
| 7. Khác workload | W-NOTIFY-PROD chạy J-104 | Deny, không tạo tác dụng phụ |
| 8. Khác assignment | W-EXPORT-PROD chạy job giao worker khác | Deny, có thể dùng 404 để che tồn tại |
| 9. Chéo tenant | W-EXPORT-PROD cố chạy J-205 của T-BETA | Deny và không xuất dữ liệu T-BETA |
| 10. Sai môi trường | W-EXPORT-STAGING gọi endpoint production bằng identity staging | Deny theo policy môi trường |
| 11. Sai trạng thái | W-EXPORT-PROD chạy lại J-104 đã completed | Không thực hiện lần nữa; phản hồi theo đặc tả |
| 12. Tranh chấp đồng thời | Hai instance cùng reserve J-104 | Chỉ một instance nhận job hợp lệ; không chạy trùng do race |
| 13. Quyền bị thu hồi | Principal W-EXPORT-PROD bị disable/revoke | Yêu cầu tiếp theo bị chặn theo cơ chế thu hồi được thiết kế |
| 14. Đổi tenant ở body | Gửi tenantId=T-BETA nhưng job được giao T-ALPHA | Tenant của job không bị client thay đổi |
| 15. Đổi invoiceId | Worker đưa thêm invoice ngoài danh sách/phạm vi của job | Không xuất invoice trái phép |
| 16. Giả người khởi tạo | Worker tự đưa initiatorUserId=admin | Không tự có quyền admin/người dùng |
| 17. Quyền của job đã thay đổi | Ủy quyền của user bị thu hồi trước khi job chạy | Quyết định theo chính sách thu hồi/kiểm tra lại đã công bố |
| 18. Đa đường truy cập | Worker gọi REST, queue consumer, object storage, DB | Mọi điểm nhạy cảm vẫn áp dụng ranh giới quyền |
| 19. Rò rỉ credential | Token xuất hiện trong debug log/error | Test/kiểm soát đảm bảo log không lộ secret |
| 20. Truy vết | Một lệnh export bị từ chối | Audit ghi actor, job, tenant, action, decision, requestId đúng |

Một test chức năng tốt phải kiểm tra **response, nội dung dữ liệu, trạng thái job, file xuất ra, quyền truy cập storage và audit**. Chỉ thấy HTTP 403 chưa đủ nếu dữ liệu đã bị xuất hoặc job đã thay đổi trước đó.

Đối với identity federation, thêm ca kiểm thử trust policy với issuer, subject, audience và môi trường sai. Với mTLS, thử chứng chỉ hết hạn, CA không tin cậy và danh tính trong chứng chỉ không khớp policy. Với token ngắn hạn, kiểm tra luân phiên credential khi workload chạy lâu.

## 12. Tình huống áp dụng

### Tình huống A: Worker có quyền đọc mọi invoice nhưng phải làm đúng job

Một nhóm phát triển cho export-worker quyền truy cập cơ sở dữ liệu hóa đơn của tất cả tenant vì “worker cần xuất hóa đơn”. API nhận trực tiếp invoiceIds từ client và worker xuất mọi ID tìm được.

**Vấn đề:** AuthN có thể xác định đúng worker, nhưng AuthZ trên **job, invoice và tenant** thiếu hoặc quá rộng. Worker trở thành **confused deputy** cho các yêu cầu trái phép.

**Thiết kế phù hợp hơn:** Web API kiểm tra quyền người dùng lúc tạo job, gắn job với tenant và danh sách invoice đã cho phép; worker có identity riêng, chỉ nhận job được phân công và kiểm tra mọi invoice thuộc phạm vi. Quyền lưu trữ của worker cũng cần được hạn chế, ưu tiên truy cập qua API có policy hoặc cơ chế cấp quyền theo job thay vì credential DB toàn quyền.

### Tình huống B: Hai microservice có cùng service account

Order service và notification service chạy cùng một service account với quyền truy cập cả hóa đơn lẫn thông báo.

**Vấn đề:** Nếu notification service bị xâm nhập, kẻ tấn công có thể dùng credential để đọc hóa đơn. Log cũng không phân biệt service nếu đều hiện cùng principal.

**Thiết kế phù hợp hơn:** Tách identity, quyền, credential và phạm vi của từng workload; hạn chế khả năng cấp token của service account và bảo vệ ranh giới runtime. Chỉ cấp notification service quyền để hoàn thành chức năng thông báo.

### Tình huống C: Người dùng hủy job sau khi worker đã lấy token

User U-17 khởi tạo export job J-104, sau đó quyền export của U-17 bị thu hồi. Worker vẫn có workload identity hợp lệ.

**Vấn đề:** Quyền của worker và **quyền nghiệp vụ của job** là hai phạm vi khác nhau; token của worker hợp lệ không trả lời được job còn hợp lệ hay không.

**Thiết kế phù hợp hơn:** Đặc tả chính sách khi quyền người dùng thay đổi, ví dụ job nhạy cảm phải kiểm tra lại quyền tại thời điểm thực thi hoặc bị hủy khi quyền bị thu hồi. Lưu thông tin ủy quyền nguồn đáng tin, không dùng chuỗi userId tự khai báo.

## 13. Câu hỏi tự luyện

1. **Workload identity khác service account như thế nào?**  
   Workload identity là danh tính mà hệ thống sử dụng để nhận diện workload. Service account là cơ chế/tài khoản kỹ thuật có thể được gán cho workload, tùy nền tảng; credential do nền tảng cấp là bằng chứng xác thực danh tính đó.

2. **Tại sao xác thực token thành công vẫn chưa đủ để cấp quyền?**  
   Token giúp xác định principal; quyết định quyền còn cần hành động, resource, tenant, quan hệ sở hữu/phân công và ngữ cảnh.

3. **Vì sao nên xác minh audience?**  
   Để token phát hành cho dịch vụ A không bị tái sử dụng làm bằng chứng xác thực tại dịch vụ B ngoài mục đích cho phép.

4. **Kubernetes RBAC của ServiceAccount có tự cấp quyền đọc invoice trong ứng dụng không?**  
   Không. Kubernetes RBAC kiểm soát các thao tác với Kubernetes API theo chính sách của cluster; quyền nghiệp vụ phải được hệ thống ứng dụng định nghĩa và kiểm tra.

5. **Worker chạy “thay người dùng” nên ghi audit danh tính nào?**  
   Ghi rõ actor thực thi (workload principal) và người khởi tạo/ủy nhiệm đã được xác minh, cùng action, resource, tenant và quyết định.

6. **Một token ngắn hạn bị lộ có an toàn tuyệt đối không?**  
   Không. Trong thời gian còn hiệu lực, kẻ nắm bearer token có thể lạm dụng theo scope và audience của token. Cần bảo vệ nơi lưu, đường truyền, log và hạn chế quyền.

## Ghi nhớ

**Workload identity trả lời “workload nào đang gọi?”; authorization trả lời “workload đó được thực hiện hành động gì trên resource nào, thuộc tenant nào và trong điều kiện nào?”.** Danh tính cần được cấp và xác minh từ nguồn tin cậy, ánh xạ thành principal riêng, cấp quyền tối thiểu và thực thi policy tại server. Với tác vụ thay người dùng, phải giữ riêng **danh tính worker** và **ủy quyền của job/người khởi tạo**. Token hợp lệ, địa chỉ mạng nội bộ, service account hay tên service **không thay thế** việc kiểm tra quyền cấp đối tượng và tenant.
