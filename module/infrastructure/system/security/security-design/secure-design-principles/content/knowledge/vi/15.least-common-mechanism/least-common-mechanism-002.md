# Giảm cơ chế dùng chung giữa mức quyền

Hãy hình dung một nền tảng bán hàng có hai loại công việc: người dùng thông thường xem báo cáo của cửa hàng mình; quản trị viên vận hành xuất báo cáo toàn hệ thống để phục vụ đối soát. Để tiết kiệm công sức, đội phát triển đưa cả hai vào **cùng một endpoint, một queue, một worker và một service account có quyền đọc mọi cửa hàng**. API kiểm tra quyền rồi gửi thông điệp chứa `reportId`, `tenantId` và cờ `isAdmin`; worker chỉ đọc cờ để quyết định truy vấn dữ liệu.

Thiết kế có vẻ tiện lợi, nhưng một lỗi tạo message hoặc một endpoint bị bỏ qua kiểm tra có thể khiến công việc của người dùng thông thường **mượn quyền của worker quản trị**. Nếu queue, cache và credential cũng được chia sẻ, một lỗi nhỏ có thể vượt qua ranh giới giữa hai mức quyền vốn phải độc lập.

Đây là vấn đề mà nguyên tắc **least common mechanism (giảm tối đa cơ chế dùng chung)** muốn giải quyết. Khi nhiều chủ thể, vùng tin cậy hoặc mức đặc quyền khác nhau phải dựa vào cùng một cơ chế, cơ chế ấy có thể trở thành nơi **lan truyền sai sót, rò rỉ dữ liệu, gây nhiễu, nâng quyền hoặc bỏ qua kiểm soát**.

Trong học phần *Secure Design Principles*, bài **“Giảm cơ chế dùng chung giữa mức quyền”** tập trung vào cách thiết kế để **người dùng ít quyền không thể gián tiếp điều khiển thành phần có quyền cao**, đồng thời vẫn vận hành hệ thống hợp lý. Cách tiếp cận kết hợp **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công** và đánh giá quyết định kiến trúc trước triển khai.

## 1. Least common mechanism là gì?

**Least common mechanism** là nguyên tắc thiết kế bảo mật khuyến khích **giảm số cơ chế hoặc tài nguyên mà những người dùng, chủ thể hay vùng có mức tin cậy khác nhau phải sử dụng chung**. Lý do không chỉ là để giảm phụ thuộc kỹ thuật: một cơ chế dùng chung có thể trở thành điểm tương tác ngoài ý muốn giữa các chủ thể.

Trong phần mềm hiện đại, “cơ chế” có thể là:

- Một **service**, API, job worker hoặc bộ thực thi lệnh.
- Một **queue**, event bus, cron scheduler hoặc workflow engine.
- Một **bộ nhớ đệm**, session store, thư mục tạm hoặc object storage.
- Một **tài khoản**, service account, secret, token hoặc vai trò cloud IAM.
- Một **database connection**, connection pool hoặc lớp truy cập dữ liệu.
- Một **pipeline CI/CD**, runner, cơ chế phát hành hoặc control plane quản trị.
- Một **thành phần thư viện** xử lý dữ liệu đến từ nhiều mức tin cậy.

Nguyên tắc không cấm sử dụng chung mọi thư viện, máy chủ hay nền tảng. Nó yêu cầu xem xét **liệu việc chia sẻ một khả năng có tạo ra đường vượt ranh giới quyền không**, đặc biệt khi bên ít tin cậy có thể tác động đến trạng thái, cấu hình, đầu vào hoặc tài nguyên mà bên đặc quyền cao cũng dùng.

### Trực giác cốt lõi

```text
Mức quyền thấp      Mức quyền cao
      \                  /
       \                /
        [Cơ chế dùng chung]
        [Quyền/secret rộng]
                |
                v
         Tài sản nhạy cảm
```

Khi hai mức quyền dùng chung một thành phần có khả năng đặc quyền, cần trả lời: **đầu vào từ phía ít quyền được kiểm tra ở đâu, dữ liệu/trạng thái có cô lập không, và cơ chế dùng quyền của ai khi thực thi?**

Nếu thay vì đó, mỗi phía có đường thực thi và quyền phù hợp nhiệm vụ, rủi ro một phía ảnh hưởng sang phía kia thường dễ kiểm soát hơn.

## 2. Phân biệt với các nguyên tắc liên quan

Dễ nhầm *least common mechanism* với “càng ít code càng tốt” hoặc “mỗi tác vụ cần một service”. Cả hai đều không phải kết luận mặc định.

| Nguyên tắc | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Least common mechanism** | Có cơ chế dùng chung nào tạo tương tác nguy hiểm giữa chủ thể/mức quyền khác nhau? | Không dùng cùng worker admin và user nếu user có thể điều khiển tác vụ admin |
| **Least privilege** | Một danh tính được cấp bao nhiêu quyền là đủ cho nhiệm vụ? | Worker xuất báo cáo của tenant A không có quyền đọc mọi tenant |
| **Separation of duties** | Những bước xung đột có được tách giữa các chủ thể độc lập không? | Người tạo lệnh chi không tự duyệt lệnh chi |
| **Compartmentalization** | Khi một vùng bị chiếm, phạm vi lan truyền bị giới hạn như thế nào? | Tách workload và secret thanh toán khỏi dịch vụ web |
| **Economy of mechanism** | Cơ chế bảo mật có đủ đơn giản để hiểu, review và kiểm chứng không? | Chuẩn hóa chính sách, tránh hàng chục nhánh `if admin` rối rắm |
| **Complete mediation** | Mọi đường truy cập đối tượng có kiểm tra quyền phù hợp không? | Worker và API đều bảo vệ quyền trên từng tài nguyên |
| **Non-bypassability** | Có đường nào đi vòng qua kiểm soát bắt buộc không? | Message trực tiếp vào queue không được vượt qua kiểm tra quyền của workflow |

Hai nguyên tắc **economy of mechanism** và **least common mechanism** đôi lúc tạo một đánh đổi: dùng một thành phần chung có thể giảm trùng lặp code, nhưng gom nhiều mức quyền vào một tiến trình dễ tạo blast radius lớn. Phương án hợp lý thường là **dùng chung mã nguồn/policy đã kiểm chứng khi phù hợp nhưng tách identity, runtime, dữ liệu và quyền thực thi theo ranh giới**.

### “Mức quyền” gồm những chiều nào?

Mức quyền không chỉ là `user` so với `admin`. Hệ thống còn có:

1. **Quyền nghiệp vụ:** đọc báo cáo, chỉnh đơn hàng, hoàn tiền, cấp quyền.
2. **Quyền dữ liệu:** một object, một tenant, một vùng dữ liệu hay toàn hệ thống.
3. **Quyền hạ tầng:** đọc log, deploy, sửa IAM, lấy secret, truy cập control plane.
4. **Mức tin cậy của đầu vào:** HTTP từ Internet, webhook đối tác, event nội bộ, thao tác vận hành có phê duyệt.
5. **Môi trường:** development, staging, production; vùng địa lý hoặc account cloud.
6. **Thời hạn và điều kiện:** quyền tạm thời theo ticket, ca trực hoặc approval cụ thể.

Ví dụ, hai user đều có role `analyst` nhưng thuộc tenant khác nhau vẫn có **ranh giới dữ liệu** cần giữ. Một service có quyền `SELECT` toàn bảng không nhất thiết có quyền nghiệp vụ duyệt giao dịch; nhưng credential rộng vẫn có thể làm tăng tác động khi lỗi xảy ra.

## 3. Vì sao cơ chế dùng chung tạo rủi ro?

Một cơ chế dùng chung có thể tạo nhiều kiểu tương tác ngoài dự kiến.

### 3.1. Confused deputy — mượn quyền của thành phần đặc quyền

**Confused deputy** xảy ra khi một thành phần có quyền cao thực hiện hành động thay cho một chủ thể ít quyền nhưng **không phân biệt đúng thẩm quyền của người yêu cầu**.

Ví dụ: worker có credential đọc mọi tenant; user chỉ được xem tenant A. User tạo job có `tenantId = tenant_B`, worker tin payload và xuất dữ liệu B. User không trực tiếp có quyền đọc B, nhưng đã khiến worker đặc quyền làm việc đó.

**Kiểm soát:** worker cần phân biệt *danh tính và scope của người yêu cầu* với *quyền kỹ thuật của chính worker*. Khả năng kỹ thuật không được biến thành quyền nghiệp vụ cho caller.

### 3.2. Trạng thái dùng chung bị rò hoặc bị nhiễm

Một cache dùng khóa `reportId` nhưng không có tenant/principal/scope có thể trả dữ liệu của người vừa xem trước đó. Một thư mục tạm chung có tên file đoán được có thể khiến tác vụ ít quyền ghi đè đầu ra của tác vụ đặc quyền.

**Kiểm soát:** cô lập trạng thái theo ranh giới có ý nghĩa; thiết kế cache key, namespace, file path, session và chính sách dọn dữ liệu đúng phạm vi. Không coi việc đổi tên ngẫu nhiên là cách thay thế phân quyền.

### 3.3. Credential và quyền dùng chung mở rộng blast radius

Nếu frontend, admin tool và reporting worker cùng dùng một database user có quyền toàn bộ schema, lộ một credential có thể ảnh hưởng mọi nghiệp vụ. Một vai trò `backend-admin` cũng khiến khó xác định service nào thực sự cần quyền gì.

**Kiểm soát:** identity riêng theo workload/môi trường và role DB/IAM phù hợp từng hành động; hạn chế khả năng đọc secret hoặc tự cấp quyền của workload khác.

### 3.4. Gây nhiễu và ảnh hưởng tính sẵn sàng

Một queue dùng chung cho gửi email bình thường và đối soát thanh toán có thể bị job người dùng chiếm đầy, khiến công việc quan trọng chậm hoặc thất bại. Đây là vấn đề **chia sẻ tài nguyên (resource contention)**, không chỉ phân quyền.

**Kiểm soát:** quota, giới hạn tốc độ, concurrency, deadline, capacity reservation, hoặc tách queue/worker khi nhu cầu và rủi ro khác nhau.

### 3.5. Đường truyền thông tin ngoài ý muốn

Ngay cả khi không đọc trực tiếp dữ liệu, một chủ thể có thể suy luận hoạt động của chủ thể khác qua thời gian phản hồi, dung lượng bộ nhớ đệm, định danh tuần tự hoặc trạng thái hàng đợi. Đây là **side channel/covert channel** tùy mô hình đe dọa.

Không thể xóa mọi kênh phụ trong hệ thống đa người dùng; mục tiêu là đánh giá mức nhạy cảm và dùng kiểm soát tương xứng, như cô lập tài nguyên, giảm độ chi tiết của tín hiệu hoặc giới hạn khả năng đo. **Đừng tuyên bố cách ly tuyệt đối chỉ nhờ tách hai namespace.**

## 4. Kiểm kê cơ chế đang được dùng chung

Trước khi sửa kiến trúc, lập bảng ghi **ai chia sẻ cái gì và cơ chế được cấp quyền ra sao**.

| Cơ chế | Các chủ thể đang dùng chung | Dữ liệu/quyền liên quan | Câu hỏi đánh giá |
| --- | --- | --- | --- |
| API handler | User thường và admin | Đọc báo cáo, export toàn hệ thống | Cùng handler có nhánh bỏ kiểm tra khi `isAdmin` không? |
| Queue | Request tenant và job vận hành | Job scope, payload, trạng thái | Ai được publish, replay, sửa message? |
| Worker | Export user và export admin | Database read, object storage | Job user có kích hoạt được mode admin không? |
| Database role | Frontend và report worker | Các bảng nhiều tenant | Một credential có đọc/sửa tài nguyên không cần thiết không? |
| Cache | Nhiều tenant/role | Báo cáo, metadata, session | Cache key và TTL có gắn đúng quyền không? |
| Object storage | File user và admin export | File chứa dữ liệu nhạy cảm | Bucket/prefix/IAM/capability có tách phạm vi không? |
| CI runner | Build thử nghiệm và deploy production | Token deploy, signing key | PR không đáng tin có chạm credential production không? |
| Secret manager | Nhiều service | Token, khóa, account | Workload A có đọc được secret của workload B không? |
| Observability | Log từ nhiều mức quyền | Token, PII, payload nghiệp vụ | Người xem dashboard có thể đọc dữ liệu vượt phạm vi không? |
| Admin control plane | Công cụ hỗ trợ và production | IAM, deployment, policy | Actor ít quyền có thể sửa gate hoặc cấp identity cao hơn không? |

Đừng mặc định mọi hàng trong bảng phải chia thành service riêng. Mỗi quyết định tách cần gắn với **đường lạm dụng cụ thể**, bằng chứng phụ thuộc và những điều kiện bất biến phải được giữ.

### Sơ đồ cơ chế chung

```mermaid
flowchart TD
    U[User thường: tenant A] --> API[API chung]
    A[Admin: toàn hệ thống] --> API
    API --> Q[Queue chung]
    Q --> W[Worker dùng quyền DB rộng]
    W --> D[(Database nhiều tenant)]
    W --> S[(Storage chung)]
    X[Tool vận hành] --> Q
```

Các câu hỏi cần trả lời:

- API có kiểm tra **user, action, resource, tenant** riêng cho hai luồng không?
- Một service ngoài ý muốn có thể trực tiếp publish vào queue không?
- Worker có phân biệt job được phê duyệt với cờ `admin` từ payload không?
- Role DB của worker có rộng hơn nhu cầu của job user không?
- Storage và đường tải kết quả có phân quyền đúng chủ sở hữu không?

## 5. Ví dụ xuyên suốt: xuất báo cáo cho user và quản trị viên

Xét hai nhu cầu được phê duyệt:

**Luồng U — User export:** người dùng thuộc tenant A được xuất một tập hóa đơn của tenant A và chỉ các field mà mình được xem.

**Luồng P — Privileged export:** nhóm compliance hoặc vận hành được xuất dữ liệu nhiều tenant khi có quyền, lý do và các điều kiện phê duyệt thích hợp; dữ liệu có thể nhạy cảm và cần audit chi tiết.

### 5.1. Anti-pattern: dồn mọi thao tác vào một worker quyền cao

```ts
// Ví dụ CỐ TÌNH KHÔNG AN TOÀN.
async function exportWorker(message) {
  if (message.isAdmin === true) {
    const rows = await database.queryAllTenants(message.query);
    await bucket.put(message.outputKey, rows);
    return;
  }

  const rows = await database.queryTenant(
    message.tenantId, message.query
  );
  await bucket.put(message.outputKey, rows);
}
```

Đoạn này có nhiều vấn đề:

1. `message.isAdmin` là dữ liệu dễ bị giả nếu producer hoặc đường queue bị lạm dụng.
2. Worker có khả năng `queryAllTenants` trong cùng runtime với job user. Một bug trong dispatch dễ chuyển từ quyền thấp sang quyền cao.
3. `message.query` và `message.outputKey` do caller điều khiển có thể tạo đường đọc hoặc ghi trái scope.
4. Không thấy cơ chế xác minh người yêu cầu, trạng thái approval, danh sách field hay thời hạn của job.
5. Không có kiểm soát quota, retry, idempotency hoặc phân vùng output; job user có thể ảnh hưởng job privileged.
6. Việc mọi đường đều dùng chung database và bucket khiến phạm vi lộ dữ liệu lớn khi worker bị chiếm quyền.

Một câu lệnh `if (isAdmin)` không tạo ranh giới đặc quyền nếu cùng tiến trình có quyền dùng cả hai mức và đầu vào có thể điều khiển nhánh.

### 5.2. Thiết kế mục tiêu: giảm cơ chế thực thi chung giữa hai mức quyền

Có thể giữ một **hợp đồng công việc** ở cấp mã nguồn nhưng triển khai hai execution plane:

- **User export plane:** queue, worker identity và quyền data access chuyên cho export trong phạm vi tenant.
- **Privileged export plane:** queue/worker identity riêng; chỉ nhận công việc đã được tạo từ kênh quản trị có phê duyệt, scope và audit; quyền dữ liệu rộng hơn nhưng vẫn chỉ đúng nhiệm vụ.
- **Điểm chung còn giữ:** schema/job state machine được kiểm chứng, thư viện serialize dữ liệu hoặc policy engine có các hợp đồng rõ. Các thành phần dùng chung này **không tự sở hữu credential của hai mức quyền**.

```mermaid
flowchart LR
    U[User thường] --> UA[User Export API]
    UA --> UJ[(Job store user)]
    UA --> UQ[Queue user]
    UQ --> UW[Worker identity user]
    UW --> UD[(User-scoped data)]
    UW --> US[(Private user exports)]

    A[Admin đã xác thực] --> PA[Privileged Export API + approval]
    PA --> PJ[(Job store privileged)]
    PA --> PQ[Queue privileged]
    PQ --> PW[Worker identity privileged]
    PW --> PD[(Privileged scoped data)]
    PW --> PS[(Restricted export storage)]
```

Sơ đồ là mô hình logic: hệ thống có thể dùng cùng công nghệ broker hoặc cùng cluster, miễn **policy, identity, luồng truy cập, dữ liệu và quyền thực tế** được cô lập phù hợp. Nếu hai queue khác tên nhưng mọi producer có quyền publish vào cả hai, phân tách đó chỉ mang tính hình thức.

### 5.3. Những bất biến cần giữ

| Bất biến | User plane | Privileged plane |
| --- | --- | --- |
| Ai tạo job? | Principal có `report.export` trong scope tenant | Principal privileged có role phù hợp, điều kiện approval khi cần |
| Ai publish? | Identity của user export API | Identity của privileged export API |
| Worker nhận gì? | Tham chiếu job có owner/tenant/scope | Tham chiếu job có approval và scope được xác minh |
| Quyền dữ liệu | Chỉ dữ liệu được phép của job/tenant | Dữ liệu cho nhiệm vụ đặc quyền đã được phê duyệt |
| Đầu ra | Storage riêng tư, chỉ owner/người được cấp quyền tải | Storage bảo vệ nghiêm hơn, retention và audit phù hợp |
| Khi policy lỗi? | Không xuất dữ liệu | Không thực hiện công việc privileged |
| Replay/DLQ? | Không mở quyền; kiểm tra lại trạng thái | Không được force-run vượt approval |
| Blast radius | Lỗi user plane không tự cấp toàn bộ dữ liệu | Lỗi privileged plane vẫn cần được giới hạn theo nhiệm vụ |

**Điểm mấu chốt:** quyền rộng hơn của privileged plane là lý do cần *giảm chia sẻ cơ chế thực thi*, không phải lý do bỏ kiểm tra nghiệp vụ khi đã ở trong privileged plane.

## 6. Phân tách identity quan trọng hơn đổi tên queue

Giả sử hai queue `exports-user` và `exports-admin` chạy cùng service account `backend-admin`. Worker nào cũng có thể đọc mọi bảng, ghi mọi bucket và assume role của nhau. Khi đó hệ thống chỉ có phân tách **về tổ chức** chứ chưa có **ranh giới quyền**.

### Ma trận quyền mong muốn

| Principal/workload | Quyền cần | Quyền không cần |
| --- | --- | --- |
| `export-user-api` | Tạo job cho user và publish `exports-user` | Publish `exports-admin`, sửa approval |
| `export-user-worker` | Consume `exports-user`, đọc dữ liệu tenant theo job, ghi user export | Đọc mọi tenant, lấy secret privileged |
| `export-admin-api` | Tạo privileged job sau policy/approval, publish `exports-admin` | Trực tiếp thực thi export không qua workflow nếu policy yêu cầu |
| `export-admin-worker` | Consume `exports-admin` và đọc scope đã phê duyệt | Tự sửa quyết định approval, sửa IAM toàn hệ thống |
| `support-tool` | Kiểm tra trạng thái job theo quyền được cấp | Chỉnh `scope` và replay bằng admin vô thời hạn |
| `ci-user-export` | Deploy user export plane | Deploy/chỉnh secret và IAM của privileged plane |

Quyền thực tế cần giới hạn **theo action, resource, environment, thời hạn** và loại tác vụ. Nhiều cloud IAM và broker hỗ trợ quyền theo topic/queue, bucket/prefix và identity. Với database nhiều tenant, tách role/read model, view, Row-Level Security hoặc phân vùng dữ liệu tùy rủi ro; không mặc định rằng một role `SELECT` là an toàn nếu nó đọc được tất cả hàng.

### Đường lan quyền gián tiếp

Cần xem cả quyền:

- Tạo service account hoặc gắn role vào Pod khác.
- Sửa policy IAM hoặc workload deployment.
- Đọc secret của vùng khác.
- Gọi chức năng privileged qua queue/worker/API nội bộ.
- Sửa bảng lưu approval, trạng thái job hoặc tài nguyên đầu ra.
- Sửa CI pipeline hay admission policy bảo vệ vùng đặc quyền.

**Không có đường mạng trực tiếp** chưa đủ nếu actor vẫn có thể deploy một workload mới mang identity cao hoặc sửa chính sách để tự mở đường.

## 7. Job envelope: gắn công việc với quyền đã kiểm chứng

Để worker không nhận các chỉ thị tùy ý từ queue, nên tạo **bản ghi công việc do server kiểm soát**:

```json
{
  "jobId": "job_user_184",
  "jobType": "TENANT_REPORT_EXPORT",
  "requestedBy": "user_41",
  "tenantId": "tenant_A",
  "scope": {
    "reportIds": ["r_11", "r_12"],
    "fields": ["number", "date", "total"]
  },
  "approvalRef": null,
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

Thông điệp broker chỉ cần chứa tham chiếu:

```json
{
  "jobId": "job_user_184",
  "type": "TENANT_REPORT_EXPORT",
  "schemaVersion": 1
}
```

**Không nên** lưu access token dài hạn của user, credential DB hay dữ liệu nhạy cảm thừa trong payload. Các trường `requestedBy`, `tenantId` và `scope` được xác minh và ghi ở server, không chấp nhận việc client tự đặt các trường quyết định quyền rồi gửi thẳng cho worker.

Đối với privileged job, có thể dùng schema tương tự nhưng lưu trong vùng có quyền phù hợp, thêm **approval reference, phạm vi tài nguyên, mục đích, phiên bản nội dung và hạn dùng**. Không nên chỉ thêm `isPrivileged: true` vào job user để đổi nghĩa quyền.

### Quyền tại hai thời điểm

Một công việc được phép tạo lúc `t0` nhưng thực thi lúc `t1`. Cần định nghĩa:

- **Recheck at execution:** worker kiểm tra quyền hiện tại khi chạy, phù hợp nhiều export nhạy cảm.
- **Scoped durable authorization:** dùng grant công việc đã cấp rõ phạm vi và thời hạn; phù hợp quy trình đã phê duyệt và có điều kiện hủy/thu hồi.
- **System-owned task:** tác vụ hệ thống theo lịch có danh tính và phạm vi riêng; không mượn quyền một user giả.

Chọn mô hình nào cũng phải giữ ranh giới giữa job user và job privileged. Không nên chuyển sang privileged worker như “phương án dự phòng” khi user worker không đủ quyền.

## 8. Worker phải xác minh lại, không chỉ tin nguồn queue

Một lỗi phổ biến: “Chỉ producer có quyền publish, nên mọi message đều hợp lệ”. Broker ACL là lớp bảo vệ có ích, nhưng producer có thể bị lỗi hoặc bị chiếm quyền; một script vận hành có thể publish trực tiếp; hoặc message cũ bị replay.

Pseudocode dưới đây minh họa **hợp đồng bảo vệ** cho worker xuất báo cáo user:

```ts
async function handleUserExport(message, workerIdentity) {
  // Identity phải đến từ môi trường xác thực workload đáng tin.
  assertWorkloadIdentity(workerIdentity, "user-export-worker");

  const jobId = parseJobId(message?.jobId);
  if (!jobId || message?.type !== "TENANT_REPORT_EXPORT") {
    throw new InvalidJob();
  }

  // Chỉ lấy job từ store dành cho user, không đọc privileged store.
  const lease = await userJobStore.claimAtomically(jobId, {
    expectedType: "TENANT_REPORT_EXPORT",
    expectedStatus: "PENDING",
    leaseOwner: workerIdentity.id
  });
  if (!lease) return;

  const job = await userJobStore.loadTrusted(jobId, lease);
  if (!job || isExpired(job.expiresAt)) {
    return userJobStore.reject(jobId, lease, "EXPIRED");
  }

  // Kiểm tra đúng principal/action/resource/scope ở thời điểm
  // được chính sách quy định; INDETERMINATE không phải ALLOW.
  const decision = await policy.evaluate({
    principalId: job.requestedBy,
    action: "report.export",
    resourceScope: job.scope,
    tenantId: job.tenantId
  });
  if (decision !== "ALLOW") {
    return userJobStore.reject(jobId, lease, "NOT_AUTHORIZED");
  }

  const rows = await userReportRepository.readAllowedRows({
    tenantId: job.tenantId,
    reportIds: job.scope.reportIds,
    fields: job.scope.fields
  });

  const key = serverGeneratedUserExportKey(job);
  await userPrivateStorage.write(key, rows);
  await userJobStore.complete(jobId, lease, { objectKey: key });
}
```

**Đây chỉ là pseudocode.** Một hệ thống thật phải xử lý lỗi, lease hết hạn, transaction, retry, cancellation, idempotency, giới hạn kích thước job, dấu vết audit và trạng thái side effect. Điểm quan trọng:

1. Worker chỉ có khả năng đọc **job store của user** và dùng **repository/data identity của user plane**.
2. Bản ghi job là nguồn tin cậy; message không thể tự thêm quyền admin.
3. Policy dựa trên chủ thể và phạm vi thực; quyền workload không thay thế quyền của requester.
4. Các query tiếp tục ràng buộc tenant và những field được phép; không có truy vấn toàn cục “fallback”.
5. Kết quả nằm ở storage riêng tư, với quyền tải có scope và thời hạn phù hợp.
6. Nếu policy hoặc dữ liệu không xác minh được, job **không được thực thi bằng quyền rộng hơn**.

Tách runtime không loại bỏ nghĩa vụ bảo vệ từng object; nó làm **tác hại tối đa của một lỗi dễ giới hạn hơn**.

## 9. Cache và session: chia sẻ trạng thái giữa các mức quyền

Cơ chế dùng chung không chỉ là queue. Bộ nhớ đệm và session store đặc biệt nguy hiểm nếu cache key bỏ qua **thông tin làm thay đổi quyết định quyền**.

### 9.1. Cache key thiếu tenant hoặc phạm vi quyền

Ví dụ sai:

```ts
// SAI: cache dùng chung có key chỉ là reportId.
const key = "report:" + reportId;
const result = await sharedCache.get(key);
if (result) return result;
const data = await loadReportForCurrentUser(actor, reportId);
await sharedCache.set(key, data);
return data;
```

Nếu cùng một `reportId` có dữ liệu hiển thị khác nhau theo quyền hoặc tenant, cache có thể trả nội dung được tạo cho principal khác.

Cần cân nhắc:

- Key phải thể hiện **đúng các thuộc tính ảnh hưởng nội dung/quyền**, không mặc định dùng duy nhất ID.
- Cache object nhạy cảm có thể nên tách namespace/store theo tenant hoặc mức quyền.
- TTL và invalidation phải phù hợp khi role/grant bị thu hồi hoặc object đổi phân loại.
- Không cache response chứa trường đặc quyền vào vùng cache mà user thông thường có thể đọc.
- Nếu dữ liệu cần phân quyền theo object, quyết định quyền ở lúc lấy từ cache vẫn phải có hiệu lực.

### 9.2. Session và cookie cho admin

Nếu admin UI và user UI dùng chung một session cookie với phạm vi domain/path quá rộng và không bảo vệ tốt quá trình nâng quyền, ranh giới quyền có thể khó kiểm soát. Những lựa chọn thiết kế có thể gồm:

- Session admin riêng hoặc mức xác thực tăng cường khi thực hiện hành động nhạy cảm.
- Cookie `Secure`, `HttpOnly`, `SameSite` phù hợp với luồng ứng dụng; giới hạn `Domain` và `Path` theo yêu cầu.
- Cơ chế đổi/rotate session khi nâng quyền, giảm khả năng session fixation theo mô hình threat.
- CSRF protection phù hợp với cách trình duyệt gửi credential; kiểm tra authorization ở server cho mọi thao tác.
- Audit riêng cho hành động privileged, TTL và revoke session.

Tách cookie không tự giải quyết XSS, CSRF hay thiếu object authorization. Nhưng **không mặc định dùng một session cấp quyền cao cho mọi hành vi user** giúp giới hạn cửa sổ rủi ro.

### 9.3. Shared temporary files và object keys

Một thư mục `/tmp/exports` được nhiều worker có mức quyền khác nhau ghi bằng tên `report-123.csv` có thể tạo ghi đè hoặc rò file. Tốt hơn là tách thư mục/volume theo quyền khi cần, tạo tên server-side an toàn, kiểm soát owner/permission và dọn dẹp đúng vòng đời.

Không dựa chỉ vào tên khó đoán. Hãy xác minh rằng tiến trình ít quyền **không thể đọc/ghi** file của tác vụ đặc quyền theo kiểm soát OS/storage.

## 10. Queue, batch và scheduler: giảm tương tác ngoài ý muốn

Nếu user export và admin export dùng chung một queue, có ba rủi ro độc lập:

1. **Quyền:** ai publish và ai consume; message từ phía ít quyền có thể được privileged worker thực thi không?
2. **Tính sẵn sàng:** lượng công việc user tăng đột biến có làm job đối soát, thu hồi khóa hoặc thao tác khẩn cấp bị chậm không?
3. **Thông tin:** log queue, DLQ, metadata job hoặc trạng thái tiến độ có làm lộ hoạt động privileged không?

Có thể tách queue khi mức quyền hoặc yêu cầu SLO khác nhau; nếu không tách hạ tầng, vẫn có thể dùng namespace/topic, ACL, identity, quota và resource reservation để đảm bảo isolation.

### Với retry/replay và DLQ

Một message đã từng hợp lệ không có nghĩa luôn hợp lệ sau khi:

- Role hoặc grant của requester bị thu hồi.
- Approval hết hạn hay scope thay đổi.
- Object chuyển tenant hoặc đổi trạng thái.
- Công việc đã hoàn tất và message được phát lại.
- Producer/worker chuyển phiên bản schema.

Vì vậy replay từ DLQ **không được trở thành đường gửi message user vào privileged worker** chỉ để xử lý nhanh. Khi cần chuyển đổi class công việc, tạo job mới qua quy trình có thẩm quyền, với bản ghi và audit mới.

### System-owned job

Một tác vụ backup hoặc retention cleanup có thể dùng quyền hệ thống mà user thường không có. Không nên cho user tạo bất kỳ cron job hay message nào được scheduler đặc quyền thực thi; hạn chế **ai sửa lịch, loại tác vụ, scope dữ liệu và credential của scheduler**.

## 11. Database: dùng chung máy chủ không đồng nghĩa dùng chung quyền

Có thể đặt nhiều schema hoặc tenant trong cùng một database server vì hiệu quả vận hành. Vấn đề là liệu các ứng dụng có sử dụng **một DB role toàn quyền hoặc connection context dễ bị giả** không.

### Ba lựa chọn có mức cô lập khác nhau

| Mô hình | Điểm mạnh | Rủi ro và điều kiện |
| --- | --- | --- |
| Cùng DB, role dùng chung | Ít cấu hình ban đầu | Lỗi ở một workload có thể ảnh hưởng dữ liệu của workload khác |
| Cùng DB, role/view/RLS theo nhiệm vụ | Tách quyền đọc/ghi trong cùng hạ tầng | Phải quản lý context, owner, bypass role, pool và query đúng |
| DB/schema/account riêng theo vùng quan trọng | Ranh giới quyền và vận hành rõ hơn | Chi phí migration, backup, replication và quản trị tăng |

Cách lựa chọn phụ thuộc mức nhạy cảm, số tenant, throughput, nhu cầu audit và khả năng vận hành. Một hệ thống nhỏ không nhất thiết phải tạo một database vật lý riêng cho mỗi tenant; nhưng **không dùng được lý do đơn giản vận hành để mặc định cấp quyền toàn hệ thống**.

### Ví dụ role cho reporting

```sql
-- PostgreSQL: minh họa phân quyền, cần điều chỉnh schema thực tế.
CREATE ROLE report_reader LOGIN;
GRANT CONNECT ON DATABASE commerce TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON TABLE reporting.tenant_summary TO report_reader;

-- Không cấp quyền UPDATE/DELETE trên bảng thanh toán,
-- không cấp quyền đọc bảng secret, IAM hoặc các schema khác.
```

Lưu ý: một role có `SELECT` trên `reporting.tenant_summary` có thể **đọc mọi dòng trong bảng** nếu không có biện pháp giới hạn tenant khác. Cần query scope, view, Row-Level Security hoặc mô hình phân vùng được thiết kế đúng và kiểm thử bằng credential thật của worker.

### Row-Level Security là phòng vệ bổ sung, không phải phép màu

Nếu dùng RLS theo `tenant_id` từ biến session, phải kiểm tra ai có quyền đặt giá trị đó, session/transaction pooling có để rò context giữa tenant không, DB role có thể bypass policy không và những truy vấn admin có đi qua cơ chế đúng không.

Nếu một worker quyền rộng có thể đặt context thành bất kỳ tenant nào, RLS dựa trên context do chính worker tự cung cấp không bảo vệ hoàn toàn trước trường hợp worker đã bị chiếm quyền. Khi cần isolation mạnh hơn, cân nhắc **identity/role và biên dữ liệu độc lập**, không chỉ một biến session.

## 12. CI/CD và control plane: chia sẻ quyền có thể nguy hiểm hơn chia sẻ CPU

Một pipeline build nhận pull request từ mã chưa đáng tin, nhưng chạy trên runner có credential deploy production hoặc ký artefact. Đây là ví dụ rõ ràng về **hai mức tin cậy dùng chung cơ chế thực thi**.

Nếu mã build có thể chạy lệnh tùy ý trên runner, nó có thể cố đọc token môi trường, file credential, socket hoặc artefact từ job trước. Việc workflow định nghĩa hai step riêng không đủ để tạo ranh giới nếu cả hai cùng chạy với quyền cao và cùng trạng thái.

### Cách phân tách

- Tách **runner hoặc môi trường build không đáng tin** khỏi môi trường ký/phát hành/deploy đặc quyền.
- Không cấp production secret cho job thử nghiệm pull request; dùng token ngắn hạn và quyền tối thiểu cho đúng nhiệm vụ.
- Chỉ artefact đã qua quy trình review/kiểm tra và chính sách provenance được phép chuyển sang bước phát hành.
- Tài khoản deployment chỉ có quyền trong môi trường và ứng dụng cần triển khai.
- Người sửa pipeline, workflow, policy phê duyệt và quyền cấp token phải được quản lý tương ứng.
- Kiểm tra cơ chế dọn workspace/cache giữa job; không để dữ liệu của job privileged tồn tại trong cache mà job ít tin cậy đọc được.

Đây là nguyên tắc **chia sẻ mã có thể hữu ích, chia sẻ credential và runtime đặc quyền cần thận trọng**.

### Control plane là điểm vượt ranh giới

Tách user/admin worker thành hai Deployment sẽ không đạt nhiều ý nghĩa nếu cùng một service account ít quyền có thể:

- Thay image của privileged Deployment.
- Gắn privileged service account vào Pod do nó tạo.
- Đọc secret của privileged namespace.
- Sửa policy IAM/NetworkPolicy hoặc admission control.
- Thêm producer mới vào queue privileged.
- Sửa bản ghi approval và audit.

Phân tách mức quyền cần được xét ở **data plane lẫn control plane**, không chỉ các container chạy ứng dụng.

## 13. Khi nào nên dùng chung một cơ chế?

Không cần nhân đôi mọi thành phần. Một số cơ chế dùng chung có thể được thiết kế như **trusted shared infrastructure**, với hợp đồng quyền chặt chẽ:

- Một thư viện xác minh JWT chuẩn có thể được dùng chung trong nhiều ứng dụng.
- Một Policy Decision Point (PDP) có thể thống nhất ngữ nghĩa kiểm tra quyền; mỗi Policy Enforcement Point vẫn phải kiểm tra đúng action/resource.
- Một broker cluster có thể chứa nhiều topic/queue với ACL, quota, namespace và IAM độc lập.
- Một cơ sở dữ liệu vật lý có thể phục vụ nhiều tenant nếu các ràng buộc dữ liệu/role thực sự được kiểm chứng và mức rủi ro chấp nhận được.
- Một hệ thống giám sát có thể thu nhận sự kiện đa môi trường, nhưng cần phân quyền người đọc, tránh log secret và giới hạn khả năng chỉnh cấu hình.
- Một công cụ mã nguồn mở hoặc thư viện serialization có thể được tái sử dụng, miễn không trộn trạng thái hoặc quyền giữa những nơi dùng.

### Tiêu chí dùng chung hợp lý

Cơ chế dùng chung có thể chấp nhận được khi:

1. **Hợp đồng tối thiểu rõ ràng:** từng caller có danh tính, action và scope kiểm soát được.
2. **Không có quyền mặc nhiên chéo cấp:** caller ít quyền không thể yêu cầu nhánh privileged chỉ qua cờ trong payload.
3. **Trạng thái được cô lập:** cache/session/queue/job/file không rò qua tenant hay mức quyền.
4. **Phạm vi sự cố giới hạn:** một lỗi hoặc credential bị lộ không tự cấp quyền trên mọi vùng.
5. **Quản trị độc lập:** actor ít quyền không thể sửa cấu hình bảo vệ hoặc cấp credential của vùng đặc quyền.
6. **Có kiểm thử âm tính:** thử request, message và quyền sai phạm vi đều bị chặn.
7. **Chi phí và độ phức tạp hợp lý:** có thể vận hành, quan sát, cập nhật và khôi phục mà không cần đường bypass thường trực.

Đây là chỗ kết hợp **least common mechanism** với **economy of mechanism**: giảm cơ chế chia sẻ **đặc quyền/trạng thái nguy hiểm**, nhưng tránh tạo quá nhiều hệ thống riêng biệt không được bảo trì.

## 14. Đánh đổi khi phân tách cơ chế

Tách hoàn toàn mọi workload, queue, DB và storage có thể gây tăng chi phí và các đường tích hợp phức tạp. Cần xác định rõ nguy cơ được giảm và hậu quả mới.

| Lựa chọn | Lợi ích | Chi phí/rủi ro mới | Khi nào cân nhắc |
| --- | --- | --- | --- |
| Một worker với policy rất chặt | Dễ triển khai, ít vận hành | Bug trong worker có thể tác động nhiều mức quyền nếu credential rộng | Rủi ro thấp, quyền kỹ thuật vẫn có thể giới hạn theo job |
| Worker riêng theo mức quyền | Giảm nhánh đặc quyền và blast radius | Thêm deployment, giám sát, cập nhật | User và admin có scope dữ liệu khác biệt lớn |
| Queue riêng, broker chung | ACL/điều phối rõ, ít hạ tầng trùng | Phải kiểm tra quota và quyền broker control plane | Nhiều loại job với class quyền khác nhau |
| Broker/cluster riêng | Cô lập hạ tầng và tác động vận hành mạnh hơn | Chi phí và phức tạp cao hơn | Workload có yêu cầu isolation/sẵn sàng rất khác nhau |
| DB role/RLS riêng | Giảm tác hại khi lộ credential | Cần quản lý context và test chính sách | Nhiều mức quyền trên cùng database |
| DB/account riêng | Ranh giới dữ liệu/secret rõ hơn | Migration, replication, backup phức tạp | Tài sản đặc biệt nhạy cảm hoặc yêu cầu độc lập cao |
| Session admin riêng | Giảm tái sử dụng phiên quyền cao trong luồng thường | UX và vận hành identity phức tạp hơn | Thao tác quản trị có tác động lớn |

**Một thành phần “được tách” nhưng có cùng superuser credential và chung quyền sửa policy không tạo thêm lớp cô lập tương xứng.** Đầu tư phân tách chỉ có giá trị khi quyền, dữ liệu, mạng, runtime và control plane thực thi ranh giới đó.

## 15. Kỹ thuật kiểm chứng các đường dùng chung nguy hiểm

Không nên chỉ dựa vào sơ đồ thiết kế. Kiểm thử phải giả định **một chủ thể ít quyền có khả năng tạo request, message, file hoặc điều khiển tiến trình của chính mình**.

### 15.1. Dò đường đi đến tài sản đặc quyền

Với mỗi cơ chế dùng chung, lập đồ thị:

```mermaid
flowchart LR
    L[Principal ít quyền] --> API[API / queue / cache]
    API --> W[Shared mechanism]
    W --> ID[Identity / credential]
    ID --> R[(Tài sản nhạy cảm)]
    C[Control plane / CI] --> W
    L -. Nếu có quyền sửa .-> C
```

Hãy hỏi:

- Ai có thể **gửi dữ liệu** vào cơ chế?
- Ai có thể **sửa dữ liệu hoặc thay cấu hình** của nó?
- Cơ chế chạy dưới identity nào?
- Kết quả có thể được đọc bởi ai?
- Quyền runtime và control plane có tạo đường vòng không?

### 15.2. Threat scenario: user job thành admin job

Giả sử user hợp lệ tạo job dạng `EXPORT_REPORT`; privileged worker xử lý job `EXPORT_ALL_REPORTS`. Test cần chứng minh:

1. User API không thể publish trực tiếp topic privileged.
2. User job store không chấp nhận sửa `jobType`, tenant hay scope thành privileged.
3. User worker không thể đọc privileged job store.
4. User worker không có credential đọc dữ liệu toàn cục.
5. Privileged worker không xử lý job do user gửi chỉ vì message chứa cờ `isAdmin`.
6. Nếu queue hoặc job store gặp lỗi, không có fallback “chạy bằng admin”.
7. Khi công việc bị replay từ DLQ, kiểm tra quyền/approval và version vẫn có hiệu lực.
8. Kết quả privileged không thể truy cập bằng link hoặc cache của user.

### 15.3. Kiểm thử quyết định lẫn tác dụng phụ

Một API trả `403` sau khi đã enqueue job và worker đã chạy vẫn vi phạm ranh giới. Test phải kiểm tra **không có dữ liệu bị xuất, không có file được tạo, không có role bị thay đổi và không có giao dịch bị thực hiện** khi request không có quyền.

Đối với asynchronous path, cần theo dõi job ID/correlation ID từ API qua broker, worker, database, storage và audit. Với môi trường test có nhiều worker, dùng các thao tác giả lập/đối tác test được kiểm soát để tránh side effect thật.

## 16. Ma trận kiểm thử least common mechanism

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User thường gửi job có `isAdmin: true` | Không chuyển thành job privileged |
| User API thử publish vào queue admin | Broker/IAM từ chối |
| User worker thử đọc database toàn tenant | DB/role/query scope từ chối |
| Worker user thử lấy secret của worker admin | Secret manager/IAM từ chối |
| Admin worker nhận job user qua đường queue sai | Không tự xử lý; kiểm tra class, nguồn, approval và trạng thái |
| Một job user bị lỗi liên tục | Không làm nghẽn vô hạn công việc privileged; có quota/giới hạn retry |
| User cache trả object admin đã tạo | Bị chặn; không lộ field privileged |
| Session user cố gọi admin action | Phải có quyền/phiên và xác thực phù hợp |
| Tenant A gửi `reportId` của tenant B | Không trả dữ liệu B dù cache/DB được dùng chung |
| User callback chỉ định object key tùy ý | Không ghi đè output của job khác hoặc thư mục privileged |
| User pipeline thử đọc secret deploy production | Không có quyền |
| Runner build untrusted thử thay artefact ký/phát hành | Không có quyền truy cập hoặc thay đổi pipeline đặc quyền |
| Tool support replay job admin đã hết hạn | Không bypass approval/expiry; audit sự kiện |
| Policy service timeout | Không cấp quyền; không chuyển sang tài khoản mạnh hơn |
| Worker chạy lại cùng job | Không tạo side effect ngoài ý muốn nhờ trạng thái/idempotency |
| Một workload bị chiếm thử sửa NetworkPolicy/IAM của vùng cao | Control plane từ chối |
| Job privileged hợp lệ, đủ phê duyệt | Chạy trong đúng scope và lưu output vào nơi hạn chế |
| Chức năng user hợp lệ sau khi tách cơ chế | Vẫn thực thi được với quyền user, không có hồi quy chức năng |

### Tiêu chí Given–When–Then

```gherkin
Scenario: Job user không thể đi vào execution plane quản trị
  Given actor A chỉ có quyền xuất báo cáo tenant A
  And privileged worker có danh tính và queue riêng
  When A tạo message có cờ isAdmin = true
  Then privileged worker không thực thi message ấy
  And không có dữ liệu toàn hệ thống được xuất

Scenario: Không dùng credential chung để vượt quyền tenant
  Given user export worker chỉ có quyền dữ liệu đã giới hạn
  When một job của A tham chiếu báo cáo thuộc tenant B
  Then worker không đọc hoặc xuất dữ liệu tenant B
  And sự kiện từ chối được ghi nhận phù hợp

Scenario: Cache không chia sẻ nội dung đặc quyền
  Given quản trị viên có thể xem trường privileged của báo cáo R
  And user thường chỉ được xem trường công khai của R
  When user thường yêu cầu báo cáo R sau khi admin đã truy cập
  Then response không chứa trường privileged
  And dữ liệu không bị lấy từ cache sai phạm vi

Scenario: Pipeline ít tin cậy không lấy quyền production
  Given một pull request chưa được tin cậy kích hoạt job kiểm thử
  When job kiểm thử cố đọc credential deploy production
  Then hệ thống từ chối
  And pipeline phát hành privileged không bị kích hoạt trái phép

Scenario: Lỗi policy không làm mở quyền
  Given policy service không thể xác minh quyền của user job
  When worker nhận job
  Then worker không thực hiện xuất dữ liệu
  And worker không thử lại bằng identity quản trị
```

**Test âm tính phải được chạy từ đúng vị trí và danh tính**: kết quả timeout từ Pod chưa có kết nối không chứng minh IAM policy làm việc. Muốn xác nhận ranh giới, cần đọc bằng chứng từ điểm thực thi mạng, service authorization, broker ACL hoặc DB, và xác minh rằng các hành vi được phép vẫn hoạt động.

## 17. Quy trình refactor để giảm cơ chế dùng chung giữa mức quyền

### Bước 1 — Xác định các mức quyền và tài sản

Liệt kê chủ thể user, support, admin, service và worker; xác định tenant, object, action, secret, database, queue và môi trường. Ghi rõ **ai được phép làm gì** và hậu quả nếu một identity bị chiếm.

### Bước 2 — Kiểm kê mọi cơ chế dùng chung

Xem runtime, source code, manifest triển khai, broker, database, cache, session, service account, CI/CD và công cụ vận hành. Đối chiếu owner và những nhiệm vụ đang sử dụng cơ chế. Không dựa duy nhất vào số request gần đây vì job cuối tháng, backup hoặc sự cố khẩn cấp có thể rất hiếm.

### Bước 3 — Vẽ luồng dữ liệu và quyền

Đánh dấu ranh giới tin cậy: từ client đến API, API đến queue, queue đến worker, worker đến DB/storage; cũng xét CI, admin và quyền thay chính sách. Ghi **identity và quyền hiệu lực** của từng cạnh, không chỉ tên service.

### Bước 4 — Phân loại đường chia sẻ

| Loại | Cách xử lý gợi ý |
| --- | --- |
| Shared code thuần, không mang quyền/trạng thái nhạy cảm | Có thể giữ chung, review và kiểm thử |
| Shared policy engine với PEP đầy đủ và identity riêng | Có thể giữ chung; kiểm tra cách áp dụng scope |
| Shared worker có hai nhánh user/admin và credential rộng | Ưu tiên tách execution/identity hoặc hạn chế quyền thực sự |
| Shared queue với ACL và quota không rõ | Tách quyền publish/consume, giới hạn tải; cân nhắc queue riêng |
| Shared cache không có tenant/role trong key | Sửa mô hình scope; cân nhắc cache store/namespace riêng |
| Shared DB user đọc mọi tenant | Tách role, view/RLS hoặc data boundary phù hợp |
| Shared CI runner giữa mã không đáng tin và deploy production | Tách runtime, secret và approval path |
| Shared break-glass account không audit | Thiết kế quyền tạm, nhận diện actor, scope và hậu kiểm |

### Bước 5 — Chọn biện pháp tối thiểu nhưng thực chất

Không nhất thiết tách tất cả về mặt vật lý. Chọn ranh giới có thể kiểm chứng: identity riêng, ACL broker, DB role giới hạn, storage private, process isolation, namespace/NetworkPolicy, control-plane RBAC và policy trên từng object.

**Ưu tiên loại bỏ cơ chế đặc quyền không cần thiết** trước khi đầu tư vào cô lập phức tạp. Nếu user không bao giờ cần truy cập một chức năng admin, đừng chỉ ẩn nút admin; tránh để runtime user có sẵn khả năng thực hiện chức năng đó.

### Bước 6 — Triển khai có lộ trình

Một lộ trình có thể là:

1. Viết bất biến quyền và test âm tính cho đường hiện tại.
2. Cấp identity và credential riêng, giảm quyền của các service.
3. Tách hoặc chuẩn hóa job schema, queue ACL, cache namespace và storage.
4. Đưa privileged job qua API/approval path được bảo vệ; ngừng nhận nhánh `isAdmin` trong user path.
5. Chuyển traffic, dữ liệu và công việc đang chờ theo quy trình có kiểm soát.
6. Xóa secret chung, quyền cũ, feature flag legacy và đường bypass.
7. Giám sát lỗi, kiểm thử quyền sau thay đổi, rà soát định kỳ ngoại lệ.

Không nên thu hồi ngay credential dùng chung nếu nó vẫn phục vụ công việc hợp lệ chưa di chuyển; nhưng cũng không được để token toàn quyền tồn tại vô thời hạn. Kế hoạch chuyển đổi phải có owner, thời hạn và kiểm chứng trạng thái kết thúc.

### Bước 7 — Chứng minh bằng thử nghiệm

Chạy các tình huống user cố thao tác privileged, tenant A gọi tài nguyên B, message giả vào queue, worker truy cập DB/secret vượt quyền, cache lộ dữ liệu, pipeline ít tin cậy đọc secret production. Đồng thời chứng minh luồng user và admin hợp lệ vẫn hoạt động, kể cả xử lý retry và khôi phục.

## 18. ADR mẫu: tách worker báo cáo thường và privileged

```text
Tên quyết định:
  Giảm cơ chế thực thi chung giữa tenant export và privileged export.

Bối cảnh:
  User và admin dùng chung queue/worker có credential DB toàn tenant.
  Payload có nhánh isAdmin, storage và cache dùng chung.

Bất biến bảo mật:
  Một request từ user plane không được thực thi dưới quyền privileged
  hoặc đọc dữ liệu ngoài tenant/scope đã được ủy quyền.

Lựa chọn:
  A. Giữ chung worker, siết policy và query.
  B. Tách worker/identity/queue và storage scope; chia sẻ thư viện xử lý thuần.
  C. Tách cả broker/DB/account cloud nếu threat model cần cách ly mạnh hơn.

Quyết định minh họa:
  Chọn B cho thời điểm hiện tại.
  - User/admin API và queue được tách theo class quyền.
  - Identity, broker ACL, DB role và quyền storage độc lập.
  - Privileged job đòi approval và scope có thời hạn.
  - Worker đối chiếu job record đáng tin, không tin isAdmin trong message.
  - CI/CD và tool vận hành không thể tự mở quyền vùng privileged.
  - Kiểm tra riêng quyền tải output.

Đánh đổi:
  Thêm deployment và vận hành; giảm blast radius, nhánh policy đặc biệt
  và cơ hội confused-deputy.

Kiểm thử chấp nhận:
  User không publish admin topic, không lấy secret admin,
  không đọc dữ liệu toàn tenant, không ép admin worker chạy job;
  cache/output không lộ chéo mức quyền; workflow hợp lệ không hỏng.

Rủi ro còn lại:
  Chính sách/IAM có thể cấu hình sai; cần monitoring, test và review định kỳ.
```

Đây là mẫu để thảo luận kiến trúc, không khẳng định lựa chọn B luôn tốt nhất. Môi trường có rủi ro cao hơn có thể cần ranh giới tài khoản cloud, database hoặc cluster riêng; hệ thống nhỏ hơn có thể dùng một hạ tầng với **isolation hiệu lực đã được chứng minh**.

## 19. Các sai lầm phổ biến

**“Hai queue khác tên là đã tách quyền.”** Nếu cùng producer publish vào cả hai và worker dùng chung quyền admin, mức chia sẻ đặc quyền vẫn còn.

**“Mọi service ở mạng nội bộ đều tin cậy.”** Workload bị chiếm có thể gửi request nội bộ; identity và action/resource authorization vẫn phải có.

**“Dùng chung thư viện phân quyền là vi phạm least common mechanism.”** Chia sẻ code đã được kiểm chứng có thể làm policy nhất quán hơn; vấn đề là chia sẻ quyền hoặc trạng thái làm mất isolation. Tránh nhân đôi logic với hai phiên bản sai khác không kiểm soát.

**“Tách microservice luôn làm hệ thống an toàn hơn.”** Nếu các service giữ cùng secret và một role cloud toàn quyền, tách process không loại bỏ đường quyền gián tiếp. Nhiều service còn tăng bề mặt vận hành nếu không được quản lý.

**“Tách tenant bằng cột tenantId là đủ.”** Query hoặc cache có thể bỏ qua scope; role DB vẫn có thể đọc mọi tenant. Cần enforcement và test đúng tại mỗi đường dữ liệu.

**“Cờ isAdmin được gửi từ API nên đáng tin.”** Một nhánh dữ liệu tự khai không chứng minh quyền. Worker phải dùng job/approval đáng tin và identity đúng mức quyền.

**“Một account admin chung giúp xử lý sự cố nhanh.”** Credential quyền cao dùng chung tạo blast radius và làm giảm khả năng truy vết. Thiết kế quyền khẩn cấp có phạm vi, thời hạn, audit và thu hồi.

**“Chia sẻ runner CI cho mọi nhánh sẽ tiết kiệm và an toàn nếu repo private.”** Mã build hoặc dependency có thể không đáng tin; cần tách môi trường/credential production khỏi job ít tin cậy.

**“Mọi tình huống đều phải tách database vật lý.”** Cô lập vật lý không mặc nhiên giải quyết IAM hoặc quyền nghiệp vụ; chi phí phức tạp có thể gây thêm lỗi. Quyết định cần dựa trên threat model và bằng chứng enforcement.

**“Test trả lỗi 403 chứng minh không có bypass.”** Job có thể đã được enqueue, file đã tạo hoặc DB đã bị cập nhật trước khi API trả lỗi. Phải kiểm tra không có side effect ngoài quyền ở mọi lớp.

## 20. Tình huống thực hành

### Tình huống A — Shared export worker

Worker phục vụ user và admin. User có thể chọn `mode=global` trong body; API định đổi thành `mode=tenant` trước khi enqueue nhưng có một endpoint legacy không làm bước đó.

*Yêu cầu:* xác định ranh giới bị vượt, điểm gây confused deputy, cách giảm quyền và cách kiểm thử từ endpoint legacy.

*Gợi ý:* không chỉ thêm một điều kiện `if` mới; cân nhắc tách privileged execution và cơ chế phê duyệt có scope.

### Tình huống B — Shared cache nhiều tenant

Một cache chứa kết quả truy vấn báo cáo, key `report:123`. Admin đã xem báo cáo 123 kèm trường nhạy cảm; user cùng tenant chỉ được xem các trường cơ bản.

*Yêu cầu:* đề xuất cách dùng cache key, data projection, TTL/invalidation và test để không lộ field của admin.

*Gợi ý:* role và field visibility là một phần của kết quả; cache raw object và presenter dùng chung có thể cần cách xử lý khác cache response.

### Tình huống C — Queue chung với tác vụ khẩn cấp

Job gửi email marketing và job thông báo sự cố khẩn cấp cùng nằm trong một queue. Khi có campaign lớn, thông báo sự cố bị chậm đáng kể.

*Yêu cầu:* giải thích vì sao đây là vấn đề least common mechanism theo chiều **tính sẵn sàng**, dù không có lộ dữ liệu.

*Gợi ý:* cân nhắc quota, ưu tiên, capacity reservation hoặc queue/worker riêng; tránh để workload ít quan trọng làm cạn tài nguyên của tác vụ bắt buộc.

### Tình huống D — Database role chung

API frontend và worker đối soát dùng cùng `db_admin`. Frontend chỉ cần đọc catalog, worker cần cập nhật giao dịch.

*Yêu cầu:* thiết kế role DB theo nhiệm vụ và nêu rủi ro nếu cùng role vẫn có thể đọc/ghi mọi tenant.

### Tình huống E — CI/CD shared runner

Một job kiểm thử pull request có thể chạy trên runner đã dùng để ký artefact production. Cache và biến môi trường của runner không được dọn đầy đủ.

*Yêu cầu:* thiết kế ranh giới giữa mã chưa tin cậy và giai đoạn ký/deploy, bao gồm identity, secret, artefact và quyền sửa workflow.

### Tình huống F — Support “force run” job

Công cụ support có chức năng replay job bất kỳ và cho phép chọn worker admin để xử lý lỗi quyền trong job user.

*Yêu cầu:* xác định bypass và đề xuất quy trình replay, phê duyệt, job mới, hạn dùng và audit.

### Tình huống G — Microservices nhưng IAM quá rộng

Một công ty tách hệ thống thành mười microservice và hai cluster, nhưng mọi workload đều có quyền assume cùng một IAM role để đọc toàn bộ object storage.

*Yêu cầu:* phân biệt chia nhỏ triển khai với phân khoang quyền hiệu quả, tìm những cạnh quyền gián tiếp làm mất isolation.

## 21. Checklist review trước triển khai

1. Đã xác định **các mức quyền, tenant, môi trường và tài sản** cần cô lập chưa?
2. Cơ chế nào đang được dùng chung bởi người dùng thường, admin, support, service và pipeline?
3. Trong mỗi cơ chế, **ai có thể đưa đầu vào, sửa cấu hình, đọc trạng thái hoặc lấy kết quả**?
4. Có component quyền cao nào nhận tham số/cờ từ phía ít quyền để chọn nhánh privileged không?
5. Các workload có identity, credential, IAM, DB role và secret riêng theo nhiệm vụ không?
6. Một credential bị lộ có thể mở đường sang tenant, môi trường hoặc hệ thống quyền cao khác không?
7. Queue/topic có ACL publish/consume và bảo vệ replay/DLQ tương ứng không?
8. API và worker có cùng hợp đồng kiểm tra requester, action, resource, scope, approval và trạng thái không?
9. Cache key, session store, object key và file tạm có tránh rò chéo tenant hoặc mức quyền không?
10. Tài khoản CI, admin tool hoặc workload ít quyền có thể sửa deployment, policy hoặc secret của vùng đặc quyền không?
11. Runtime và network có đủ cách ly các workload ít tin cậy khỏi tài sản nhạy cảm không?
12. Khi policy lỗi, hệ thống có **không fallback sang identity mạnh hơn** hoặc mở quyền mặc định không?
13. Việc chia sẻ tài nguyên có tạo kênh gây nghẽn hoặc tiết lộ hoạt động của vùng khác không?
14. Nếu quyết định dùng chung infrastructure, bằng chứng cho identity/data/quota isolation là gì?
15. Việc tách cơ chế có làm tăng quá mức số điểm quản trị, cấu hình hoặc đường bypass không?
16. Có test user job thử đi vào privileged worker, truy cập DB/secret ngoài scope và sửa policy không?
17. Có test side effect bất hợp lệ **không xuất hiện trong DB, queue, storage và hệ thống ngoài** không?
18. Có test luồng hợp lệ và khả năng phục hồi, bao gồm retry, cancellation và DLQ không?
19. Những ngoại lệ tạm có owner, hạn dùng, kế hoạch thu hồi và audit không?
20. ADR có ghi rõ **blast radius được giảm, ranh giới hiệu lực, chi phí vận hành và rủi ro còn lại** không?

## Ghi nhớ

- **Least common mechanism** không yêu cầu tách mọi thư viện hay triển khai; nó yêu cầu **giảm cơ chế dùng chung có thể nối những chủ thể hoặc mức quyền vốn phải độc lập**.
- Cơ chế dùng chung nguy hiểm nhất khi **đầu vào ít tin cậy điều khiển quyền cao**, trạng thái/cache bị lẫn, credential quá rộng hoặc tài nguyên chung gây ảnh hưởng chéo.
- Tách **identity, quyền thực thi, queue, dữ liệu và control plane** quan trọng hơn chỉ đổi tên service hoặc tạo thêm deployment.
- Có thể **chia sẻ mã/policy chuẩn** nhưng nên thận trọng khi chia sẻ **runtime đặc quyền, secret, trạng thái người dùng và quyền dữ liệu**.
- Kết hợp **least privilege, complete mediation, non-bypassability, compartmentalization và secure defaults** để ngăn user/job ít quyền mượn quyền privileged.
- Chứng minh bằng kiểm thử **đường vượt quyền và tác dụng phụ**, không chỉ kiểm tra cấu hình trên sơ đồ.

Khi review một kiến trúc, hãy hỏi: **“Nếu chủ thể ít quyền kiểm soát hoàn toàn đầu vào và trạng thái mà họ được phép thao tác, họ có thể khiến một cơ chế dùng chung hành động bằng quyền của chủ thể mạnh hơn, hoặc đọc kết quả của chủ thể ấy không?”** Nếu có, cần thu hẹp quyền hoặc tách ranh giới tại đúng nơi chia sẻ gây rủi ro.
