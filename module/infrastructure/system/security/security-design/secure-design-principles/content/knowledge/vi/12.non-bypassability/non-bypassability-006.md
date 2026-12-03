# Bảo vệ asynchronous path

Một ứng dụng cho phép người dùng xuất báo cáo chứa dữ liệu khách hàng. Khi người dùng nhấn **Xuất báo cáo**, API kiểm tra quyền rồi đẩy thông điệp `{ tenantId, reportId, email }` vào hàng đợi. Worker chạy vài phút sau, đọc thông điệp và tạo file. Đội phát triển cho rằng bước kiểm tra quyền ở API đã đủ.

Nhưng chuyện gì xảy ra nếu người dùng bị thu hồi quyền trước khi worker chạy? Nếu một service nội bộ khác có thể tự gửi thông điệp vào hàng đợi? Nếu worker tin `tenantId` hoặc `email` lấy trực tiếp từ payload? Nếu file báo cáo được đưa vào bucket công khai, dù API ban đầu kiểm tra quyền đúng?

Những tình huống này chỉ ra một nguyên tắc thiết kế: **đường xử lý bất đồng bộ (asynchronous path) cũng là đường truy cập tài nguyên cần được bảo vệ**. Việc đưa công việc qua queue, scheduler, event bus, webhook hay background job không được biến một thao tác cần phân quyền thành thao tác không cần phân quyền.

Trong chương *Non-bypassability* của học phần **Secure Design Principles**, bài học tập trung vào cách giữ các kiểm soát bảo mật **không thể bị bỏ qua** khi công việc rời khỏi luồng HTTP đồng bộ. Ta sẽ vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, phân tích ranh giới tin cậy và kiểm tra quyết định kiến trúc **trước triển khai**.

## 1. Non-bypassability trong xử lý bất đồng bộ là gì?

**Non-bypassability (không thể bỏ qua cơ chế bảo vệ)** đòi hỏi những con đường có thể dẫn tới hành động hoặc dữ liệu được bảo vệ **đều phải đi qua các kiểm soát bắt buộc**. Một endpoint được bảo vệ tốt nhưng một worker, cron job hoặc API nội bộ thực hiện cùng hành động mà không kiểm tra quyền là một thiết kế có đường bypass.

Một luồng đồng bộ thường dễ nhìn thấy:

```text
Client → API → xác thực → phân quyền → thao tác tài nguyên → trả kết quả
```

Trong luồng bất đồng bộ, có nhiều ranh giới và thời điểm khác nhau:

```text
Client → API → tạo job → queue/broker → worker → database/storage/đối tác
                    (t0)             (t1)              (t2)
```

Cần trả lời ba câu hỏi độc lập:

1. **Ai được phép khởi tạo công việc?** API, service hoặc scheduler có thực sự được ủy quyền tạo job cho tác vụ và tài nguyên này không?
2. **Ai được phép thực thi công việc?** Worker nhận thông điệp có danh tính workload và quyền truy cập đúng phạm vi không? Công việc còn hợp lệ khi bắt đầu xử lý không?
3. **Ai được phép truy cập kết quả?** File, thông báo, giao dịch hoặc thay đổi dữ liệu sinh ra có được bảo vệ đúng đối tượng, người nhận, tenant và vòng đời không?

Một kiểm soát ở bước tạo job **không tự động bảo vệ** mọi đường thực thi và đường truy cập kết quả.

### Asynchronous path bao gồm những gì?

| Đường xử lý | Ví dụ | Rủi ro bỏ qua kiểm soát |
| --- | --- | --- |
| Hàng đợi công việc | Export CSV, gửi email, xử lý ảnh | Worker tin dữ liệu tự khai hoặc chạy với quyền quá rộng |
| Event bus / pub-sub | Sự kiện `order.created`, `role.changed` | Producer giả mạo sự kiện hoặc consumer áp dụng side effect sai |
| Scheduled job / cron | Đối soát cuối ngày, xóa dữ liệu định kỳ | Tác vụ có phạm vi toàn hệ thống, thiếu owner hoặc policy |
| Workflow / orchestration | Thanh toán, phê duyệt, cấp tài nguyên | Bước sau không xác minh trạng thái hay quyền từ bước trước |
| Webhook vào | Đối tác báo trạng thái thanh toán | Dữ liệu gửi từ Internet bị coi là mệnh lệnh đáng tin |
| Callback / webhook ra | Gửi thông báo đến endpoint khách hàng | Rò secret, gửi dữ liệu ngoài phạm vi hoặc gọi đích không mong muốn |
| Retry / dead-letter queue | Gửi lại job lỗi, xử lý thủ công | Job cũ được replay sau khi quyền đã hết hạn hoặc thay đổi |
| Batch / migration / admin script | Sửa hàng loạt tài nguyên | Đường trực tiếp đến DB bỏ qua policy của API |

Không phải mọi job đều đại diện cho hành động của người dùng. Có job được hệ thống chủ động tạo theo chính sách, ví dụ dọn dữ liệu hết hạn. Khi đó vẫn cần **danh tính workload, phạm vi nhiệm vụ, nguồn kích hoạt và các giới hạn dữ liệu** được xác định rõ.

## 2. Tách ba lớp danh tính: requester, producer và executor

Một sai lầm phổ biến là coi “worker chạy trong backend” như bằng chứng worker có quyền làm mọi thứ. Nhưng trong một job cụ thể có ít nhất ba vai trò khác nhau:

- **Requester / initiating principal:** người dùng hoặc service có nhu cầu tạo tác vụ.
- **Producer:** thành phần đặt công việc vào broker hoặc lưu bản ghi job.
- **Executor / consumer:** workload đọc công việc và thực thi.

Ví dụ, người dùng A nhấn xuất hóa đơn. API `reports-api` tạo job và service `export-worker` xử lý. Những câu hỏi phân quyền khác nhau là:

| Vai trò | Danh tính cần xác minh | Quyền cần kiểm tra |
| --- | --- | --- |
| User A | Principal từ session/token đã xác thực | Có được tạo bản export cho các hóa đơn đã chọn? |
| `reports-api` | Service identity của API | Có được ghi job vào topic/queue export và tạo bản ghi job đúng scope? |
| `export-worker` | Workload identity của worker | Có được đọc queue đó, đọc dữ liệu báo cáo và ghi object vào prefix đích? |

**Workload identity không thay thế quyền nghiệp vụ của requester.** Một worker có quyền kỹ thuật đọc bảng hóa đơn không có nghĩa nó được tạo bản xuất toàn cục vì payload yêu cầu như vậy.

Ngược lại, **quyền của requester không thay thế quyền kỹ thuật của worker**. Nếu user được phép xuất một báo cáo nhưng worker dùng credential admin có thể xuất tất cả dữ liệu, lỗi trong worker vẫn có phạm vi tác động quá lớn.

### Sơ đồ luồng tin cậy

```mermaid
flowchart LR
    U[Người dùng / Client] -->|Yêu cầu chưa đáng tin| API[API: Authn + Authz]
    API -->|Tạo job đã xác minh| J[(Job store)]
    API -->|Thông báo jobId| Q[Queue / Broker]
    Q -->|Thông điệp chưa đủ là bằng chứng quyền| W[Worker: xác minh job + policy]
    W -->|Quyền đọc giới hạn| DB[(Database)]
    W -->|Quyền ghi giới hạn| S[(Private object storage)]
    W -->|Trạng thái + audit| J
    U -->|Yêu cầu tải kết quả| DL[Download API: kiểm tra quyền]
    DL --> S
```

Trong sơ đồ này, thông điệp ở broker **không tự mang quyền đầy đủ**. Worker phải đối chiếu công việc với trạng thái đã được ghi ở nguồn tin cậy và chính sách thực thi. Hàng đợi là cơ chế giao việc, không phải nguồn cấp phép độc lập.

## 3. Mô hình đe dọa: các cách async trở thành đường bypass

| Kịch bản | Giả định sai | Tác động có thể xảy ra | Kiểm soát thiết kế |
| --- | --- | --- | --- |
| Gửi message trực tiếp đến broker | “Chỉ API mới biết queue” | Tạo job trái phép không qua HTTP authorization | Broker ACL, workload identity, xác minh bản ghi job ở worker |
| Tự khai `tenantId` hoặc `isAdmin` | “Payload đến từ nội bộ nên đáng tin” | Truy cập chéo tenant, leo thang đặc quyền | Tenant và scope được xác định ở nguồn đáng tin |
| Job chạy sau khi mất quyền | “Đã duyệt ở t0 là mãi hợp lệ” | Xuất hoặc sửa dữ liệu sau thu hồi | Chính sách thời điểm hiệu lực, recheck hoặc grant giới hạn |
| Message phát lại nhiều lần | “Queue gửi đúng một lần” | Hoàn tiền/gửi email/thực hiện lệnh lặp | Idempotency, trạng thái bền vững, chống replay |
| Payload đổi nội dung sau khi duyệt | “Job ID vẫn đúng nên nội dung đúng” | Thay người nhận, số tiền, tài nguyên | Binding với job record, version/digest bất biến |
| Một consumer quá đặc quyền | “Worker đáng tin” | Đọc/xóa ngoài phạm vi nhiệm vụ | DB/IAM role tối thiểu, scope, cô lập tenant |
| DLQ được replay không kiểm tra | “Message trước đây từng hợp lệ” | Thực thi job hết hạn hoặc bị hủy | Re-authorization và kiểm tra trạng thái khi replay |
| File xuất công khai | “Đầu vào đã được auth” | Lộ kết quả cho người không có quyền | Private bucket, quyền tải, TTL, chính sách thu hồi |
| Webhook giả mạo | “Có event thì là đối tác gửi” | Cập nhật trạng thái/giao dịch sai | Chứng thực nguồn và ràng buộc object/state |
| Policy service lỗi | “Cho chạy để không kẹt queue” | Fail-open quy mô lớn | Không thực thi, retry có giới hạn, cảnh báo/DLQ |
| Job do admin tool gửi trực tiếp | “Script vận hành được ngoại lệ” | Bypass luồng kiểm soát thông thường | Quyền tối thiểu, break-glass có giám sát, policy chung |

**Giả định quan trọng:** broker ACL giúp giới hạn ai được publish/consume; nó **không chứng minh mọi thông điệp được gửi bởi producer đã được cấu hình là hợp lệ về mặt nghiệp vụ**. Producer có thể lỗi, bị chiếm quyền hoặc bị dùng trong một đường xử lý mới thiếu kiểm tra.

## 4. Tại thời điểm enqueue: kiểm tra quyền trước khi tạo công việc

Bước API nhận request thường là điểm đầu tiên kiểm tra danh tính và quyền theo đối tượng. Với export hóa đơn, cần kiểm tra:

1. Actor đã được xác thực, tài khoản/phiên hợp lệ.
2. Actor có quyền `invoice.export`, không chỉ `invoice.read` nếu chính sách phân biệt hai hành động.
3. Tập hóa đơn hoặc filter thuộc tenant và phạm vi được phép.
4. Số lượng, trường dữ liệu, mức phân loại và hạn mức export hợp lệ.
5. Nơi nhận, định dạng và mục tiêu lưu trữ được giới hạn; không tin trực tiếp tên bucket/đường dẫn tùy ý do client gửi.
6. Kết quả việc đánh giá không phải `ALLOW` thì không tạo job có thể thực thi.

Ví dụ sai:

```ts
// SAI: Client tự quyết định tenant và scope của worker.
app.post("/exports", requireLogin, async (req, res) => {
  await queue.send({
    tenantId: req.body.tenantId,
    query: req.body.query,
    outputBucket: req.body.outputBucket,
    approved: true
  });
  return res.sendStatus(202);
});
```

Hàm `requireLogin` chưa kiểm tra quyền trên tập dữ liệu hoặc nơi xuất. Worker có thể trở thành công cụ được dùng để đọc dữ liệu trái phép, ngay cả khi client không có quyền kết nối database.

### Thiết kế job record có phạm vi

Có thể dùng **bản ghi công việc đáng tin ở server** làm hợp đồng cho worker, thay vì truyền toàn bộ quyền qua payload:

```json
{
  "jobId": "exp_941",
  "type": "INVOICE_EXPORT",
  "requestedBy": "user_62",
  "tenantId": "tenant_A",
  "scope": {
    "invoiceIds": ["inv_A_11", "inv_A_12"],
    "fields": ["number", "date", "total"]
  },
  "authorizationModel": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

Các trường `requestedBy`, `tenantId` và `scope` phải do API xác minh rồi ghi vào kho dữ liệu tin cậy. `jobId` không tự là giấy phép: biết ID công việc không được phép thay scope, hủy job của người khác hoặc tải kết quả của họ.

Job record nên có **loại nhiệm vụ cố định, người yêu cầu, tenant, resource/action/scope, phiên bản nội dung, thời hạn và trạng thái**. Có thể bổ sung context của approval, chính sách và audit khi cần. Cấu trúc cần phù hợp công việc, không lưu access token của người dùng lâu dài hoặc những bí mật không cần thiết trong record.

### Queue chỉ mang tham chiếu tối thiểu

```json
{
  "jobId": "exp_941",
  "type": "INVOICE_EXPORT",
  "schemaVersion": 1
}
```

Một queue message đơn giản giảm dữ liệu nhạy cảm trong broker, nhưng **không tự đủ để chống giả mạo**: worker phải xác minh queue/source được phép và đọc đúng job record đang có hiệu lực. Nếu attacker có thể tạo job record bằng quyền DB rộng, việc giới hạn payload cũng không đủ. Cần giới hạn cả quyền tạo/sửa record.

## 5. Tại thời điểm execution: không tự suy ra quyền từ việc job tồn tại

Khi worker nhận `jobId`, nó phải xác minh công việc từ nguồn có thẩm quyền trước mọi side effect.

### Quy trình đề xuất

```mermaid
flowchart TD
    Q[Worker nhận jobId] --> A{Nguồn và loại job hợp lệ?}
    A -->|Không| X[Từ chối / cách ly / audit]
    A -->|Có| J[Đọc job record đáng tin]
    J --> B{Job còn hiệu lực, đúng trạng thái, đúng scope?}
    B -->|Không| X
    B -->|Có| C{Chính sách ở thời điểm thực thi cho phép?}
    C -->|Không hoặc không xác định| X
    C -->|Có| L[Claim job bằng cơ chế nguyên tử]
    L --> D[Truy xuất đúng dữ liệu trong phạm vi]
    D --> E[Ghi kết quả vào nơi riêng tư, giới hạn quyền]
    E --> F[Cập nhật trạng thái, audit, phát thông báo]
```

Thứ tự cụ thể giữa **claim** và **kiểm tra quyền** tùy cách thiết kế transaction/lease để tránh nhiều worker xử lý đồng thời. Ví dụ có thể claim trạng thái tạm trước rồi đánh giá quyền trong phạm vi lease; nhưng **không được có tác dụng phụ không thể đảo ngược trước khi quyền và trạng thái được xác minh**.

### Pseudocode worker

```ts
// Pseudocode: các hàm phải hiện thực bằng transaction/IAM/policy thật.
async function handleExportJob(message, workerIdentity) {
  assertTrustedWorkload(workerIdentity, "export-worker");
  const jobId = parseJobId(message?.jobId);
  if (!jobId || message.type !== "INVOICE_EXPORT") {
    throw new InvalidJobMessage();
  }

  // Claim một cách nguyên tử để ngăn hai worker cùng bắt đầu.
  const lease = await jobStore.claimPending(jobId, {
    allowedType: "INVOICE_EXPORT",
    expectedStatus: "PENDING",
    leaseOwner: workerIdentity.id
  });
  if (!lease) return; // Đã xử lý, bị hủy hoặc không hợp lệ.

  try {
    const job = await jobStore.readTrustedSnapshot(jobId, lease);
    if (!job || job.expiresAt <= nowUtc()) {
      return await jobStore.markRejected(jobId, lease, "EXPIRED");
    }

    // Bắt buộc quyết định rõ ràng ở đúng thời điểm thực thi.
    const permission = await policy.evaluate({
      principalId: job.requestedBy,
      action: "invoice.export",
      tenantId: job.tenantId,
      resourceScope: job.scope,
      executionContext: { jobId, policyMode: job.authorizationModel }
    });
    if (permission !== "ALLOW") {
      return await jobStore.markRejected(jobId, lease, "NOT_AUTHORIZED");
    }

    // Data access tiếp tục buộc tenant, danh sách ID và field được phép.
    const rows = await invoiceRepo.readForExport({
      tenantId: job.tenantId,
      invoiceIds: job.scope.invoiceIds,
      allowedFields: job.scope.fields
    });

    await privateStorage.putExport({
      objectKey: safeServerGeneratedObjectKey(job),
      rows,
      tenantId: job.tenantId,
      jobId
    });

    await jobStore.markCompleted(jobId, lease);
  } catch (error) {
    await jobStore.markRetryableOrFailed(jobId, lease, error);
    throw error; // Broker retry/ack theo contract vận hành đã định.
  }
}
```

**Giới hạn của ví dụ:** đây không phải code production. Một hệ thống thực tế phải xác định cơ chế renew/expire lease, ngữ nghĩa ack, xử lý thất bại sau khi ghi object nhưng trước khi `markCompleted`, bảo vệ dữ liệu nhạy cảm trong exception, giới hạn thời gian chạy, quota và dọn output khi job bị hủy. `policy.evaluate` cần biết đủ resource metadata và trạng thái theo chính sách; không được xem mã số ID hay chuỗi tenant tự khai là bằng chứng quyền.

Cũng cần kiểm tra **khả năng lạm dụng của worker sau khi compromise**: ngay cả khi job hợp lệ, tài khoản worker không nên có quyền đọc/xóa mọi tenant nếu thiết kế cho phép hạn chế thêm bằng IAM/DB, role theo nhiệm vụ, view hoặc chính sách dữ liệu.

## 6. Quyền ở t0 và t1: khi nào kiểm tra lại?

Đây là quyết định kiến trúc quan trọng nhất với job kéo dài. User hợp lệ khi tạo job tại `t0` có thể bị xóa khỏi tenant hoặc thu hồi quyền trước khi job chạy tại `t1`.

**Không có một quy tắc duy nhất cho mọi loại công việc.** Cần quy định rõ mô hình ủy quyền và tác động của việc thu hồi quyền.

| Mô hình | Ý nghĩa | Khi phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Recheck at execution** | Xác minh lại quyền hoặc hiệu lực grant trước khi chạy | Export dữ liệu riêng tư, thao tác nhạy cảm, job có độ trễ | Policy service sẵn sàng; cách xử lý khi role/object đổi |
| **Scoped durable authorization** | Khi khởi tạo, cấp một ủy quyền công việc rõ phạm vi và có thời hạn, được kiểm chứng lúc chạy | Workflow đã được phê duyệt phải hoàn tất dù người đề xuất chuyển vai trò | Grant không được mở rộng; revoke/expiry/approval và audit |
| **System-owned scheduled task** | Workload thực thi quyền hệ thống được định nghĩa riêng, không thay mặt user tùy ý | Cleanup retention, backup/đối soát theo lịch | Danh tính job và quyền hệ thống có phạm vi, owner và lịch rõ ràng |
| **Re-approval khi thay đổi nhạy cảm** | Khi trạng thái dữ liệu/nội dung đổi, cần duyệt lại | Thanh toán, thay đổi quyền, chuyển tiền | Approval phải gắn đúng phiên bản đối tượng và actor |

**Ví dụ:** job xuất dữ liệu khách hàng thường nên kiểm tra quyền tại lúc thực thi, để việc thu hồi quyền có hiệu lực trước khi tạo bản xuất. Ngược lại, một lệnh thanh toán đã được phê duyệt theo quy trình có thể được thực thi bằng **quyền của workflow đã được duyệt** chứ không chỉ bằng role hiện tại của người đề xuất — nhưng phải có giới hạn số tiền, người nhận, phiên bản nội dung, thời hạn, quyền hủy và bằng chứng phê duyệt.

### Không giữ access token của người dùng như giấy phép vĩnh viễn

Lưu access token vào queue để worker chạy nhiều giờ sau có những vấn đề: token có thể hết hạn, bị lộ trong broker/log, có audience không phù hợp, và không đại diện rõ cho quyền của job. Thay vì tái sử dụng token tùy ý, nên thiết kế **ủy quyền công việc có phạm vi** hoặc kiểm tra lại principal từ nguồn quyền đáng tin.

Nếu hệ thống sử dụng delegation token riêng cho job, nó phải có **audience, scope, resource, hạn dùng, bảo vệ truyền/lưu và cơ chế thu hồi** tương xứng. Token đó là credential thực sự, không chỉ chuỗi `approved=true`.

### Race condition giữa recheck và side effect

Ngay sau khi policy trả `ALLOW`, quyền hoặc trạng thái object có thể thay đổi. Đối với thao tác nhạy cảm, cần thiết kế:

- Kiểm tra trạng thái và chuyển trạng thái nguyên tử, gắn version/lease khi có thể.
- Xác định quy tắc hiệu lực của quyền trong khoảng job thực thi.
- Kiểm tra lại gần thời điểm side effect không thể thu hồi, hoặc dùng approval/grant gắn với phiên bản dữ liệu đã được đóng băng.
- Không tự giả định transaction database bảo vệ một thao tác bên ngoài như gửi tiền hay email.
- Có cơ chế hủy, bù trừ hoặc đối soát phù hợp khi quyền bị thu hồi trong lúc job đang chạy.

Complete mediation và non-bypassability có liên hệ: **mọi điểm truy cập cần bảo vệ phải thực thi chính sách thích hợp**, chứ không nhất thiết mỗi bước đều gọi lại PDP qua mạng bất kể ngữ nghĩa.

## 7. Message integrity: không để queue quyết định nghiệp vụ

Message có thể bị lặp, thay đổi, truyền từ producer ngoài ý muốn hoặc đi qua đường vận hành/khôi phục. Worker không được tin rằng có message đồng nghĩa có quyền.

Những kiểm soát nên cân nhắc:

1. **Broker ACL:** chỉ producer được phê duyệt có quyền publish topic/queue cụ thể; consumer chỉ có quyền đọc queue cần thiết. Dùng identity riêng cho môi trường và workload.
2. **Kết nối được bảo vệ:** TLS và xác thực máy/dịch vụ phù hợp, không gửi credential trong cleartext.
3. **Schema và version:** chỉ chấp nhận loại job và trường dữ liệu hợp lệ; giới hạn kích thước, định dạng, số lượng phần tử, loại action và destination.
4. **Nguồn sự thật:** dùng job store hoặc trạng thái nghiệp vụ có thẩm quyền để xác minh scope và status thay vì cờ tự khai trong payload.
5. **Chống sửa đổi và replay:** nếu thông điệp đi qua bên không đủ tin cậy, cần cơ chế xác thực nguồn/toàn vẹn phù hợp, định danh sự kiện, thời hạn và kiểm tra xử lý trùng.
6. **Quyền worker:** kể cả message độc hại lọt tới consumer, worker chỉ có quyền kỹ thuật cần thiết, với điều kiện dữ liệu tiếp tục hạn chế phạm vi.
7. **Quan sát:** ghi producer identity, queue, jobId, trạng thái quyết định, lỗi schema và số lần retry; tránh ghi payload chứa dữ liệu nhạy cảm không cần thiết.

### Không coi chữ ký là phân quyền nghiệp vụ

Một message được ký hợp lệ chứng minh nó đến từ chủ thể nắm khóa ký và không bị sửa theo phạm vi chữ ký; **không chứng minh nội dung hợp lệ về quyền theo tài nguyên**. Một producer có khóa hợp lệ vẫn có thể bị lỗi, vượt quyền hoặc gửi job ngoài nhiệm vụ.

Ngược lại, chỉ kiểm tra payload có trường `source: "billing-api"` là vô nghĩa nếu caller tự đặt trường đó.

## 8. Chống replay, xử lý trùng và tác dụng phụ

Các broker phổ biến có thể giao message **ít nhất một lần (at-least-once)**, có retry khi worker lỗi hoặc khi ack không kịp. Một message có thể được giao lại; nhiều worker có thể xử lý gần đồng thời; hoặc một người vận hành replay message từ DLQ.

Nếu job chỉ đánh dấu `processed` trong bộ nhớ, restart sẽ làm mất trạng thái và công việc có thể chạy lại.

### Phân biệt ba khái niệm

| Khái niệm | Ý nghĩa | Cơ chế minh họa |
| --- | --- | --- |
| **Deduplication** | Nhận biết thông điệp hoặc job lặp | Event/job ID, trạng thái bền vững |
| **Idempotency** | Thực hiện lại cùng yêu cầu không tạo tác dụng phụ bổ sung ngoài ý muốn | Idempotency key gửi nhà cung cấp, unique constraint |
| **Authorization freshness** | Quyền vẫn hợp lệ khi xử lý lại | Kiểm tra trạng thái, thời hạn, quyền và approval tại thời điểm phù hợp |

Deduplication không tự bảo đảm idempotency. Ví dụ worker ghi `COMPLETED` sau khi đã hoàn tiền nhưng crash trước khi ghi; lúc retry, nếu không có idempotency key với bên thanh toán, giao dịch có thể bị thực hiện lần thứ hai.

### Sơ đồ trạng thái job

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Leased: Worker claim
    Leased --> Completed: Side effect được xác nhận
    Leased --> Retryable: Lỗi tạm thời
    Retryable --> Leased: Retry với xác minh lại
    Pending --> Cancelled: Hủy hợp lệ
    Retryable --> Cancelled: Hủy / hết hạn
    Leased --> Reconcile: Kết quả external chưa rõ
    Reconcile --> Completed: Đối soát thành công
    Reconcile --> Failed: Đối soát thất bại
    Pending --> Rejected: Không đủ quyền
    Leased --> Rejected: Không còn quyền / job sai
```

**Lưu ý:** với thao tác bên ngoài đã được thực hiện, không thể đơn giản chuyển sang `Cancelled` chỉ vì user bị thu hồi quyền. Job phải phản ánh trạng thái thực tế, đối soát hậu quả và ngăn thực thi thêm. Đối với thanh toán, cần ghi nhận kết quả từ nhà cung cấp, hạn chế retry bừa bãi, và thiết kế idempotency theo hợp đồng thực tế.

### Một mẫu claim bằng SQL

```sql
-- Ví dụ phác thảo PostgreSQL cho claim job theo trạng thái.
-- Phải dùng quyền DB tối thiểu và cơ chế lease/recovery riêng.
UPDATE export_jobs
SET status = 'RUNNING',
    lease_owner = $2,
    lease_until = $3,
    attempt_count = attempt_count + 1
WHERE job_id = $1
  AND status = 'PENDING'
  AND expires_at > CURRENT_TIMESTAMP
RETURNING job_id, tenant_id, requested_by, authorization_model;
```

Nếu không có hàng trả về, worker không được tự xử lý “theo payload” để khắc phục. Trong hệ thống thật, cần thiết kế cách phục hồi lease quá hạn, giới hạn attempt, chuyển trạng thái có điều kiện và đảm bảo không có hai worker gây side effect ngoài ý muốn.

## 9. DLQ và công cụ vận hành: đường bypass thường bị bỏ quên

**Dead-letter queue (DLQ)** chứa các công việc không xử lý thành công, thường được replay thủ công sau khi sửa lỗi. Đây là điểm dễ vô tình bỏ qua chính sách:

- Một job bị từ chối vì thiếu quyền được replay bằng quyền admin.
- Job chứa token/grant đã hết hạn nhưng công cụ replay chỉ kiểm tra schema.
- Kỹ sư sửa `tenantId` hoặc `amount` trực tiếp trong message để “chạy lại cho xong”.
- DLQ có dữ liệu nhạy cảm và được cấp quyền đọc rộng hơn queue chính.
- Tool vận hành có nút “Force execute” không audit, bỏ qua trạng thái và approval.

Quy tắc đề xuất:

1. Xem replay là **một lần đưa công việc quay lại điểm thực thi**, vẫn phải kiểm tra nguồn, trạng thái, scope và thời hạn.
2. Phân biệt lỗi tạm thời có thể retry với **từ chối quyền vĩnh viễn**; không lặp vô hạn yêu cầu trái chính sách.
3. Khi cần sửa payload, tạo **job mới có quyền và bằng chứng phê duyệt rõ ràng**, thay vì im lặng sửa message cũ.
4. Tool vận hành có identity riêng, quyền theo nhiệm vụ, audit, và có thể cần phê duyệt độc lập cho thao tác nhạy cảm.
5. DLQ, log và dashboard phải bảo vệ dữ liệu và không lưu access token không cần thiết.

Không được gọi mọi lỗi authorization là lỗi tạm thời chỉ để tránh có nhiều job thất bại. Một hệ thống an toàn cần khả năng **từ chối có chủ đích** và cho người vận hành biết lý do phù hợp mà không tiết lộ bí mật.

## 10. Transactional outbox và thứ tự tin cậy của job

Khi API ghi job vào database và publish queue trong hai thao tác riêng biệt, có thể xảy ra:

- **DB commit thành công, queue publish thất bại:** công việc đã được chấp nhận nhưng không được worker nhìn thấy.
- **Queue publish thành công, DB rollback:** message tồn tại nhưng không có job record hợp lệ.
- **Retry publish:** tạo nhiều message cho cùng một công việc.

**Transactional outbox** có thể giúp ghi trạng thái nghiệp vụ và bản ghi “cần phát sự kiện” trong cùng một transaction; một publisher riêng đọc outbox rồi đưa message vào broker. Worker phải xử lý lặp an toàn.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant D as Database
    participant P as Outbox publisher
    participant Q as Broker
    participant W as Worker
    U->>A: POST /exports
    A->>A: Xác thực và kiểm tra quyền tạo job
    A->>D: Transaction: lưu job + outbox record
    D-->>A: Commit
    A-->>U: 202 + jobId
    P->>D: Đọc outbox đã commit
    P->>Q: Publish jobId
    Q->>W: Deliver jobId
    W->>D: Claim job và xác minh trạng thái/quyền
    W->>W: Thực thi trong phạm vi được phép
    W->>D: Lưu kết quả và audit
```

Outbox giải quyết một phần bài toán **tính tin cậy của việc giao việc**, không tự giải quyết xác thực, phân quyền hay exactly-once side effect. Nếu producer có quyền ghi bản ghi job giả, hoặc worker bỏ qua kiểm tra quyền, outbox không bảo vệ được điều đó.

## 11. Async path đến dữ liệu: DB, object storage và kết quả trả về

Giả sử worker tạo CSV thành công nhưng ghi vào bucket có quyền đọc public. Công việc đã vượt qua kiểm tra quyền tại API và worker, song dữ liệu vẫn bị lộ ở đầu ra.

### Kiểm soát theo từng lớp

| Lớp | Bất biến cần giữ | Biện pháp |
| --- | --- | --- |
| API | Chỉ người được phép tạo job đúng scope | Authentication, object-level authorization, quota |
| Job store | Không thể tự sửa tenant/scope/status | DB role, transaction, version, audit |
| Broker | Chỉ producer/consumer hợp lệ kết nối | Identity, ACL, TLS, schema, giới hạn payload |
| Worker | Không thực thi job không hợp lệ/hết quyền | Recheck/grant, trạng thái, lease, idempotency |
| Data | Worker chỉ đọc tài nguyên cần thiết | Query có scope, RLS khi phù hợp, DB role tối thiểu |
| Storage | Bản xuất nằm ở nơi riêng tư với quyền đúng | Bucket private, IAM scope, object key do server tạo |
| Download | Chỉ chủ thể được phép tải bản xuất | Authz khi download hoặc capability được cấp rõ ràng |
| Cleanup | Bản xuất không tồn tại quá vòng đời cần thiết | Retention, expiry, thu hồi link, xóa theo chính sách |
| Audit | Có thể truy dấu actor và job qua các lớp | Correlation ID, jobId, quyết định và kết quả |

**Signed URL** là một dạng bearer capability. Nó có thể cho phép tải dữ liệu trong giới hạn của chữ ký và thời hạn mà không gọi lại API authorization trên mỗi lần tải. Nếu dùng, phải xác định đây là **ủy quyền được cấp có chủ đích**, với scope/TTL phù hợp, nguy cơ lộ link, khả năng thu hồi và cách hạn chế dữ liệu nhạy cảm. Không nên phát link hạn rất dài rồi coi việc thu hồi quyền user ở API sẽ ngay lập tức làm link mất hiệu lực.

### Quyền DB và IAM của worker

Quyền đọc dữ liệu theo tenant có thể được thực thi thông qua query scope, role DB, Row-Level Security (RLS) hoặc phân tách database, tùy kiến trúc. Quyền ghi object nên hạn chế theo bucket/prefix hoặc identity công việc khi hạ tầng hỗ trợ. Mã chạy ở worker có thể có bug; **phòng vệ chiều sâu** giảm tác động của bug đó.

Nhưng nếu worker sử dụng một DB role có thể bypass mọi policy và một access key có quyền xóa mọi bucket, kiểm tra logic ở worker là lớp bảo vệ gần như duy nhất khi worker bị chiếm quyền.

## 12. Webhook cũng là đường bất đồng bộ cần bảo vệ

Webhook thường đi từ hệ thống khác vào ứng dụng, hoặc từ ứng dụng tới đối tác. Một event đến sau một khoảng thời gian, có thể bị gửi lại và có thể không đến theo thứ tự.

### Webhook vào từ đối tác

Ví dụ đối tác thanh toán gọi `POST /webhooks/payments` để báo giao dịch đã hoàn tất. Không thể chỉ tin JSON:

```json
{
  "eventType": "payment.succeeded",
  "paymentId": "pay_84",
  "amount": 1500000,
  "tenantId": "tenant_B"
}
```

Các bước bảo vệ theo hợp đồng đối tác:

1. **Xác minh nguồn và tính toàn vẹn** của webhook bằng cơ chế được nhà cung cấp hỗ trợ (ví dụ chữ ký HMAC trên raw body, mTLS hoặc xác thực tương đương), quản lý khóa và thời hạn.
2. **Chống replay:** xác minh timestamp/nonce/event ID và trạng thái đã xử lý phù hợp; không giả định một event chỉ đến một lần.
3. **Ràng buộc đối tượng:** tra `paymentId` trong database và xác minh tenant, người nhận, số tiền, loại tiền và trạng thái giao dịch từ nguồn có thẩm quyền; không tin hoàn toàn các trường do payload tự khai.
4. **Kiểm tra chuyển trạng thái:** chỉ cập nhật từ trạng thái hợp lệ; xử lý event đến trễ hoặc ngược thứ tự theo chính sách.
5. **Idempotency:** nhận lại cùng event không ghi nhận thành công hai lần hoặc phát side effect lặp.
6. **Xử lý lỗi:** chữ ký sai, event không thuộc giao dịch nào hoặc không thể xác minh thì không tự đánh dấu đã thanh toán.

Với HMAC, phải tính chữ ký trên **đúng byte của raw request** và so sánh theo cách chống lộ timing phù hợp thư viện; không parse rồi serialize lại và giả định cùng chuỗi sẽ tạo chữ ký giống. Cơ chế cụ thể phụ thuộc giao thức nhà cung cấp; không tự chế định dạng chữ ký nếu đã có tài liệu chuẩn.

**Chữ ký hợp lệ chỉ chứng minh nguồn theo cơ chế ký, không chứng minh trạng thái nghiệp vụ nên được áp dụng.** Nếu đối tác gửi event lỗi, hoặc attacker lạm dụng tài khoản đối tác hợp lệ, bất biến giao dịch vẫn phải bảo vệ.

### Webhook ra và SSRF

Khi ứng dụng gửi kết quả job đến callback URL do người dùng cung cấp, worker trở thành bên thực hiện kết nối mạng. Nếu gọi mọi URL tùy ý, nó có thể vô tình truy cập tài nguyên nội bộ hoặc gửi dữ liệu đến đích sai.

Cần xác định ai được đăng ký callback, loại URL/host nào được chấp nhận, cách xử lý DNS/redirect, network egress policy, hạn mức request và dữ liệu nào được phép gửi. Nếu có danh sách đích được phép, phải kiểm tra ở **lúc đăng ký và lúc thực thi** khi có khả năng đích thay đổi. Không tin rằng callback URL đã đi qua API login nên worker được phép gọi bất kỳ host nào.

## 13. Scheduler và system-owned job

Một số tác vụ không do người dùng trực tiếp kích hoạt: xóa dữ liệu hết hạn, chạy sao lưu, luân phiên secret, đối soát theo lịch.

Đừng gán cho chúng một tài khoản người dùng giả `admin` hoặc dùng credential toàn quyền không giới hạn. Nên thiết kế **danh tính workload và policy riêng**:

- Ai được phép tạo/sửa/xóa lịch chạy?
- Lịch áp dụng cho tenant, dự án hoặc tập dữ liệu nào?
- Ai phê duyệt thay đổi loại tác vụ có thể xóa hoặc xuất dữ liệu?
- Worker được phép thực hiện action nào, trên kho dữ liệu nào?
- Có cần cơ chế khóa khi nhiều instance cùng chạy?
- Có TTL, retry limit, audit và cách dừng job an toàn không?
- Job có thể bị dùng như một “API ngầm” để bỏ qua authorization của sản phẩm không?

Ví dụ: scheduler có quyền kích hoạt `retention.cleanup` theo chính sách lưu giữ, nhưng không tự có quyền tạo bản export dữ liệu khách hàng. Một service có thể bị lạm dụng khi hai action được gộp dưới một worker quá đặc quyền.

## 14. Fail securely trong hệ thống bất đồng bộ

Hệ thống async có đặc tính retry và chạy sau, vì vậy “từ chối an toàn” phải được gắn vào **trạng thái job, hành vi retry và các side effect**.

| Tình huống lỗi | Hành vi an toàn nên thiết kế | Điều cần tránh |
| --- | --- | --- |
| Không xác định được danh tính producer | Từ chối hoặc cách ly message | Mặc định producer là admin |
| Bản ghi job không tồn tại | Không thực thi, ghi nhận sự kiện bất thường | Tạo job mới từ payload chưa tin |
| Grant/policy hết hạn | Từ chối theo chính sách hoặc yêu cầu phê duyệt lại | Dùng quyền cũ vô thời hạn |
| Policy service timeout | Không thực hiện side effect; retry có giới hạn hoặc trạng thái chờ rõ | `catch { return true; }` |
| Lease bị mất | Dừng hoặc kiểm soát tiến trình để không thực thi song song ngoài ý muốn | Cứ tiếp tục dù job đã được worker khác claim |
| DB đọc dữ liệu sai tenant | Chặn kết quả và báo lỗi, không xuất file | Bỏ điều kiện tenant để “đủ bản ghi” |
| Storage ghi thành công, update job thất bại | Đối soát, tái sử dụng cùng output/idempotency, dọn dữ liệu khi cần | Tạo vô hạn bản xuất hoặc link công khai |
| Webhook không chứng thực được | Không thay đổi trạng thái nghiệp vụ | Tin `status=paid` trong JSON |
| DLQ replay job cũ | Kiểm tra lại trạng thái, scope, version và quyền | Chạy bằng quyền override không audit |
| Hủy job khi đã có side effect | Ghi trạng thái thực tế, bù trừ/đối soát | Xem hủy là đã đảo ngược mọi tác dụng |

Không phải mọi lỗi đều nên được retry. **Thiếu quyền rõ ràng** thường không tự sửa bằng retry; lỗi hạ tầng tạm thời có thể retry nhưng **vẫn không được thực thi** cho tới khi điều kiện cho phép được xác minh. Cần giới hạn số lần retry và tránh tạo vòng lặp ngốn tài nguyên.

## 15. Kiểm thử non-bypassability xuyên cả luồng

Chỉ kiểm thử API trả `401` hoặc `403` là chưa đủ. Phải thử khả năng bỏ qua qua broker, worker, replay, job store, storage và công cụ quản trị.

### Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| User hợp lệ xuất đúng dữ liệu của mình | Job được tạo, worker chỉ đọc dữ liệu cho phép, file riêng tư |
| User A cố tạo export của tenant B | API từ chối, không tạo job thực thi |
| Client tự sửa `tenantId` và `approved` trong body | Server bỏ qua/kiểm tra lại các trường nhạy cảm |
| Một service không có quyền publish gửi message | Broker từ chối |
| Attacker gửi `jobId` giả đến queue bằng đường thử có kiểm soát | Worker không có bản ghi hợp lệ thì không thực thi |
| Payload đổi `scope` hoặc `destination` so với job store | Worker dùng scope có thẩm quyền, không tin payload |
| Quyền user bị thu hồi sau enqueue nhưng trước execute | Theo policy recheck, job không xuất dữ liệu |
| Grant tạm hết hạn | Worker từ chối hoặc yêu cầu duyệt lại |
| Hai worker nhận cùng job | Chỉ một luồng claim hợp lệ; không nhân đôi side effect |
| Message lặp/replay qua DLQ | Kiểm tra trạng thái, quyền và idempotency trước khi chạy |
| Policy service timeout | Không đọc/xuất dữ liệu khi chưa có quyết định hợp lệ |
| Worker bị thử truy cập ngoài scope IAM/DB | Hạ tầng từ chối theo quyền workload |
| Message chứa hàng nghìn ID vượt quota | Worker/API từ chối và hạn chế tài nguyên |
| CSV đã tạo nhưng job thất bại giữa chừng | Không sinh nhiều bản công khai; có đối soát/dọn |
| Tệp export nằm trong private bucket | Không tải được khi không có quyền/link hợp lệ |
| Signed URL hết hạn hoặc bị thu hồi theo thiết kế | Không còn cấp quyền tải |
| Webhook giả chữ ký hoặc ID giao dịch không khớp | Không đổi trạng thái |
| Cùng webhook nhận lại hai lần | Không thực thi side effect nghiệp vụ trùng |
| Scheduler bị sửa sang tenant khác bởi actor thiếu quyền | Không cho thay đổi lịch hoặc scope |
| Admin replay job bị từ chối vì sai tenant | Không bypass; phải qua quy trình chính sách hợp lệ |

### Tiêu chí Given–When–Then

```gherkin
Scenario: Không thể bỏ qua API bằng message trực tiếp
  Given worker export chỉ chấp nhận job record hợp lệ
  And không có job record được ủy quyền với id X
  When một message jobId X được đưa tới queue qua môi trường kiểm thử
  Then worker không đọc hóa đơn
  And worker không tạo file export
  And sự kiện bị từ chối được ghi nhận phù hợp

Scenario: Thu hồi quyền trước khi job thực thi
  Given user A đã tạo job xuất dữ liệu tenant A theo mô hình recheck
  And quyền invoice.export của A đã bị thu hồi
  When worker nhận job đang chờ
  Then worker không xuất dữ liệu
  And job có trạng thái bị từ chối hoặc cần xử lý theo chính sách

Scenario: Replay không tạo tác dụng phụ trùng
  Given job thanh toán P đã được thực hiện thành công
  When broker gửi lại message của P
  Then hệ thống không tạo giao dịch thanh toán thứ hai
  And trạng thái và audit phản ánh kết quả đã có

Scenario: Không thể dùng webhook giả đổi trạng thái
  Given một request webhook có trường status = paid
  And không vượt qua xác minh nguồn/toàn vẹn
  When endpoint webhook tiếp nhận request
  Then giao dịch không chuyển sang trạng thái paid

Scenario: File export cần quyền ở đường tải
  Given job export của A đã hoàn tất
  And file nằm ở storage riêng tư
  When user B không có quyền yêu cầu tải file đó
  Then hệ thống không cung cấp dữ liệu hoặc capability tải hợp lệ
```

Ngoài response và status job, cần kiểm tra **trạng thái cuối ở DB, object storage, queue, email/đối tác và audit**. Một API trả lỗi nhưng worker đã tạo file nhạy cảm hoặc chuyển tiền vẫn không đáp ứng non-bypassability.

## 16. Thiết kế kiến trúc mẫu: xuất dữ liệu theo yêu cầu

Một bản thiết kế có thể được mô tả bằng các bất biến:

**Bất biến A — Tạo job:** chỉ requester được xác thực và có quyền `invoice.export` trên scope đã chọn mới tạo được job. Scope do server xác định và lưu trong bản ghi không cho client tùy ý sửa.

**Bất biến B — Thực thi:** worker chỉ xử lý job thuộc loại được phép, còn hiệu lực và có nguồn ủy quyền đúng theo mô hình đã công bố. Worker không tin `tenantId`, `isAdmin` hay `approved` tự khai trong message.

**Bất biến C — Dữ liệu:** mọi query và file export chỉ chứa dữ liệu, field trong scope của job; danh tính workload bị giới hạn quyền tại DB/storage.

**Bất biến D — Tác dụng phụ:** xử lý retry/replay không tạo bản xuất ngoài ý muốn; có trạng thái bền vững và idempotency/đối soát.

**Bất biến E — Kết quả:** người tải phải có quyền tương ứng hoặc capability hợp lệ, có hạn dùng và scope; output được lưu riêng tư và có vòng đời xóa/thu hồi.

**Bất biến F — Vận hành:** DLQ, console admin, cron và các đường nội bộ không được bỏ qua những kiểm tra bắt buộc; ngoại lệ khẩn cấp phải có phạm vi, chủ thể, audit và thời hạn.

### ADR (Architecture Decision Record) tham khảo

```text
Decision: Bảo vệ đường xuất hóa đơn bất đồng bộ

Bối cảnh:
  API tạo export; worker đọc queue và ghi file để tải sau.
  Dữ liệu có nhiều tenant và có thể thay đổi quyền trong lúc job chờ.

Rủi ro:
  Broker message giả, scope tự khai, quyền hết hạn,
  replay, worker quá đặc quyền, file xuất công khai.

Quyết định:
  - Authn/Authz tại API, job record đáng tin, queue chỉ chứa jobId.
  - Worker có identity riêng, claim job có kiểm soát, recheck quyền.
  - Query và object storage giới hạn đúng tenant/field/scope.
  - Retry, DLQ và download có chính sách riêng.
  - Audit theo actor, jobId, policy decision và kết quả.
  - Deny hoặc trạng thái chờ an toàn khi không xác minh được quyền.

Trade-offs:
  Tăng bước truy vấn quyền và chi phí vận hành job store;
  đổi lại thu hẹp rủi ro bypass và có bằng chứng kiểm thử.

Acceptance:
  Job giả không chạy; sai tenant bị từ chối; revoke có hiệu lực;
  replay không gây tác dụng phụ trùng; output không public;
  chức năng hợp lệ vẫn hoạt động.
```

Mỗi hệ thống phải chọn rõ **thời điểm đánh giá quyền**. Nếu dùng grant bền vững thay vì recheck vai trò hiện tại, ADR phải ghi cách cấp grant, scope, hết hạn, thu hồi và xử lý khi nội dung giao dịch thay đổi.

## 17. Những ngộ nhận cần tránh

**“API đã kiểm tra quyền trước khi enqueue nên worker không cần kiểm tra gì nữa.”** API và worker chạy ở hai thời điểm và ranh giới khác nhau; worker phải xác minh job, trạng thái và mô hình ủy quyền áp dụng.

**“Hàng đợi ở mạng nội bộ nên không ai có thể gửi message giả.”** Sai cấu hình ACL, producer bị lỗi hoặc bị chiếm quyền, tool vận hành và môi trường phụ có thể tạo đường vào. Dù broker xác thực producer, authorization nghiệp vụ vẫn cần được kiểm soát.

**“Message có HMAC là đã đủ phân quyền.”** Chữ ký có thể xác minh nguồn và toàn vẹn, không chứng minh principal được xuất dữ liệu hoặc chuyển tiền trên object cụ thể.

**“Worker chạy bằng service account admin để tránh lỗi permission.”** Điều này mở phạm vi tác động khi worker bị khai thác hoặc nhận job sai. Credential nên giới hạn theo nhiệm vụ và môi trường.

**“Queue exactly-once nên không cần idempotency.”** Bảo đảm của broker (nếu có) không tự bao trùm các hệ thống bên ngoài như cổng thanh toán, email và database khác. Cần thiết kế chống side effect lặp theo nghiệp vụ.

**“Mất quyền của user nghĩa là mọi tác vụ phải bị hủy ngay.”** Không nhất thiết với những quy trình đã được phê duyệt và ủy quyền bền vững. Quan trọng là **quy tắc được định nghĩa rõ, có phạm vi, thời hạn và kiểm chứng ở điểm thực thi**.

**“Chuyển message sang DLQ là an toàn.”** DLQ là nơi lưu message thất bại, có thể chứa dữ liệu nhạy cảm và được replay. Quyền đọc/replay và chính sách tại thời điểm chạy lại phải được bảo vệ.

**“File đã qua API bảo mật nên không cần bảo vệ storage.”** Object xuất ra là tài sản riêng, có vòng đời và đường truy cập riêng. Bucket public hoặc URL tải quá dài hạn có thể làm lộ dữ liệu.

**“Khi policy timeout, cứ chạy job rồi kiểm tra sau.”** Với hành động cần xác minh quyền, kiểm tra sau side effect không sửa được việc dữ liệu đã lộ hoặc tiền đã chuyển.

## 18. Tình huống thực hành

### Tình huống A — Queue cho phép bất kỳ service nào publish

Một broker topic `export-jobs` nhận message từ tất cả workload trong cluster. Worker đọc `tenantId` từ message và truy vấn DB bằng tài khoản toàn quyền.

*Định hướng:* hạn chế publish/consume qua ACL, tạo job record ở server, kiểm tra quyền trên scope ở API và worker, dùng role DB/storage tối thiểu. Kiểm thử gửi message giả mà không có job hợp lệ.

### Tình huống B — Quyền thay đổi trong lúc chờ

User tạo export lúc 09:00; đến 09:05 bị thu hồi quyền; job chỉ bắt đầu lúc 09:10.

*Định hướng:* chọn mô hình ủy quyền rõ ràng. Nếu `RECHECK_AT_EXECUTION`, không tạo file. Nếu grant bền vững có chủ đích, phải xem grant còn hiệu lực không, có bị thu hồi/hết hạn không và dữ liệu có đúng phiên bản/scope không.

### Tình huống C — Worker thực hiện hoàn tiền hai lần

Worker gọi cổng thanh toán, nhận timeout và không ghi được trạng thái. Broker phát lại message; worker gửi lệnh hoàn tiền lần nữa.

*Định hướng:* dùng idempotency key ổn định cho yêu cầu hoàn tiền theo hợp đồng đối tác, trạng thái bền vững và đối soát kết quả trước retry. Không suy ra timeout nghĩa là giao dịch chưa xảy ra.

### Tình huống D — DLQ được xử lý bằng “force run”

Một công cụ cho phép support chọn message bất kỳ trong DLQ và chạy lại với danh tính admin mà không ghi audit.

*Định hướng:* đây là đường bypass. Giới hạn quyền tool, kiểm tra lại job và policy, buộc thay đổi scope phải tạo công việc/approval mới, audit và thời hạn cho quyền đặc biệt.

### Tình huống E — Webhook báo thanh toán thành công

Webhook payload có `paymentId` và `status=paid`, nhưng endpoint không xác minh chữ ký hay đối chiếu số tiền.

*Định hướng:* xác thực nguồn, chống replay, ràng buộc event với giao dịch có thẩm quyền, so khớp trạng thái/số tiền/tenant và tránh side effect lặp.

### Tình huống F — Bản xuất nằm trong bucket công khai

API và worker đã kiểm tra quyền đúng nhưng file được lưu ở bucket public, kèm tên file có `jobId`.

*Định hướng:* đường tải là đường truy cập mới. Dùng storage private, quyền trên file/tenant, cấp capability hạn dùng hoặc API download có authorization, cleanup và kiểm thử người dùng khác không tải được.

### Tình huống G — Worker có callback URL tùy ý

Một job gửi webhook kết quả tới URL do client truyền, worker có quyền truy cập mạng nội bộ.

*Định hướng:* kiểm tra quyền đăng ký callback và hạn chế host/protocol, redirect/DNS và egress; chỉ gửi dữ liệu được phép, bảo vệ secret webhook. Đừng lấy login ở API làm bằng chứng callback URL an toàn.

## 19. Checklist trước khi triển khai asynchronous path

1. Đã vẽ đủ luồng **request → API → job store → broker → worker → DB/storage/đối tác → download** chưa?
2. Có đường kích hoạt nào bỏ qua API (cron, nội bộ, webhook, DLQ replay, script, admin console) không?
3. Requester, producer và executor có **danh tính, nhiệm vụ và quyền riêng** không?
4. Job có owner, action, resource scope, tenant, trạng thái, hạn dùng và version từ nguồn đáng tin không?
5. Worker có xác minh nguồn công việc, job record, quyền ở thời điểm thực thi và những bất biến nghiệp vụ liên quan không?
6. Đã lựa chọn rõ **recheck hiện tại, durable grant có scope hoặc system-owned task** chưa?
7. Khi quyền thay đổi, job đang chờ/đang chạy hoặc kết quả đã phát hành được xử lý theo chính sách nào?
8. Broker ACL, connection identity, schema và giới hạn payload có ngăn producer/consumer ngoài phạm vi không?
9. Retry/replay, lease, DLQ và thao tác vận hành có ngăn side effect trùng và **không bypass authorization** không?
10. Các chuyển trạng thái job có được kiểm soát tính nhất quán, version và khả năng phục hồi sau crash không?
11. Worker, service và database có dùng **least privilege**, không có một credential admin dùng chung không cần thiết không?
12. Truy vấn dữ liệu có ràng buộc tenant, resource và field, kể cả khi payload chứa ID hợp lệ của tenant khác không?
13. File xuất, queue, log, cache và URL tải có được bảo vệ như những tài sản riêng, với retention/expiry phù hợp không?
14. Webhook vào có được xác thực nguồn, chống replay và kiểm tra trạng thái đối tượng không?
15. Callback URL đi ra có được kiểm soát để tránh kết nối đích hoặc gửi dữ liệu ngoài phạm vi không?
16. Khi policy, DB, broker hoặc storage lỗi, thao tác nhạy cảm có **không tự mở quyền** không?
17. Có đủ audit/correlation ID nối requester, job, worker, policy, side effect và kết quả để điều tra không?
18. Đã kiểm thử job giả, sai tenant, revoke giữa chừng, replay, DLQ, duplicate delivery, timeout, output public và đường gọi trực tiếp chưa?
19. Tình huống bị từ chối đã được kiểm tra **không phát sinh dữ liệu hoặc side effect trái phép**, không chỉ kiểm tra mã HTTP chưa?
20. Các quyết định, giới hạn và đánh đổi về độ trễ, quyền và khả năng khôi phục đã được ghi vào ADR/threat model chưa?

## Ghi nhớ

- **Non-bypassability** yêu cầu mọi đường dẫn tới một hành động hoặc dữ liệu được bảo vệ đều giữ các kiểm soát bắt buộc — bao gồm **queue, worker, cron, webhook, DLQ và công cụ vận hành**.
- **Message không phải giấy phép:** job tồn tại, topic nội bộ hoặc chữ ký hợp lệ không tự chứng minh quyền nghiệp vụ. Hãy xác minh principal, action, resource, scope và trạng thái từ nguồn có thẩm quyền.
- **T0 khác T1:** cần chính sách rõ về quyền khi tạo job và khi thực thi, kể cả cấp grant có phạm vi, thời hạn, thu hồi và thay đổi trạng thái.
- **Retry/replay là bình thường:** thiết kế lease, idempotency, đối soát và trạng thái bền vững để không lặp tác dụng phụ.
- **Kết quả cũng cần bảo vệ:** DB, object storage, file export, capability URL và đường tải tạo những ranh giới tin cậy mới.
- **Mặc định an toàn và phòng vệ chiều sâu:** không tự thực thi khi chưa xác minh được quyền; giới hạn IAM/DB và quan sát các đường bypass.

Khi review một workflow bất đồng bộ, hãy hỏi: **“Nếu attacker không gọi được API chính nhưng có thể gửi một message, replay một job cũ hoặc gọi trực tiếp worker/storage, kiểm soát nào vẫn ngăn hành động trái phép?”** Câu trả lời phải chỉ ra **điểm thực thi và kiểm thử cụ thể**, không chỉ là “API đã kiểm tra quyền trước khi đẩy vào queue”.
