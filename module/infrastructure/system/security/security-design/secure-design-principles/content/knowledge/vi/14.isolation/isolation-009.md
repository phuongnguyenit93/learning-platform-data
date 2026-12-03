# Kênh giao tiếp xuyên boundary

> **Chương:** Isolation  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Thiết kế kênh giao tiếp an toàn qua những ranh giới cô lập về mạng, process, dữ liệu, tenant và quyền quản trị. Bài học vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công trước khi triển khai.

## 1. Vì sao đã cô lập vẫn cần xét kênh giao tiếp?

Một hệ thống nhận tệp do người dùng tải lên và dùng một process trong sandbox để phân tích nội dung. Process phân tích không có quyền đọc database khách hàng và không thể truy cập Internet. Thiết kế tưởng như đã cô lập tốt, nhưng API chính lại gửi vào sandbox **toàn bộ token phiên** để tiện ghi log; process phân tích có thể trả về một đường dẫn tệp bất kỳ và API chính sẽ đọc đường dẫn đó bằng quyền cao hơn của mình.

Nếu nội dung tệp khiến process trong sandbox bị kiểm soát, kẻ tấn công có thể lợi dụng **kênh giao tiếp giữa sandbox và API** để yêu cầu API đọc tệp ngoài phạm vi sandbox. Ranh giới cô lập vẫn tồn tại ở hệ điều hành, nhưng thông điệp đi qua ranh giới đã tạo đường nâng đặc quyền gián tiếp (*confused deputy*).

**Kênh giao tiếp xuyên boundary** là bất kỳ cơ chế nào đưa dữ liệu, yêu cầu, kết quả hoặc quyền điều khiển qua hai vùng có mức tin cậy hoặc quyền hạn khác nhau. Nó bao gồm HTTP/gRPC giữa service, message broker, Unix socket, IPC, shared memory, file/object trung gian, webhook, URL có quyền truy cập, sự kiện cloud và API của control plane.

Điểm cần học là: **Isolation chỉ phát huy tác dụng khi mọi kênh được phép xuyên qua ranh giới đều có hợp đồng, quyền và cách xử lý lỗi rõ ràng.** Một firewall chặn mọi kết nối ngoại trừ một RPC quyền rộng vẫn có thể tạo đường phá vỡ toàn bộ mục tiêu cô lập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các boundary và các kênh thực tế nối giữa chúng, kể cả kênh gián tiếp như queue, log, object storage hoặc callback.
2. Phân biệt xác thực **kết nối/workload**, danh tính người dùng cuối và **quyền thực hiện hành động** qua ranh giới.
3. Thiết kế hợp đồng giao tiếp hẹp theo dữ liệu, hành động, tài nguyên, kích thước, thời hạn, nguồn và đích.
4. Ngăn dữ liệu không tin cậy trở thành quyền, lệnh vận hành hoặc đường dẫn truy cập tài nguyên ngoài vùng.
5. Xử lý an toàn các tình huống timeout, retry, replay, lỗi xác thực, hàng đợi tồn đọng, callback sai nguồn và quyền thay đổi.
6. Đánh giá kênh giao tiếp trong architecture review bằng bất biến bảo mật, ma trận đường truy cập, kiểm thử phủ định và ADR.

## 2. Boundary không chỉ là một subnet

Một boundary tồn tại khi **có sự khác biệt về chủ thể được tin, quyền hiệu lực hoặc mức hậu quả**. Hai container chung host có thể thuộc hai vùng tin cậy khác nhau; hai service cùng VPC vẫn cần phân quyền; một API công khai và API quản trị có thể thuộc hai miền quyền dù chạy trong cùng process.

| Kiểu boundary | Ví dụ hai phía | Mục tiêu cô lập | Kênh phải xem xét |
|---|---|---|---|
| **Client ↔ server** | Trình duyệt không tin cậy ↔ API | Không để dữ liệu client tạo quyền hoặc phá tính toàn vẹn | HTTP, WebSocket, upload, cookie, header |
| **Process/sandbox** | Bộ phân tích tệp không tin cậy ↔ service điều phối | Ngăn process ít quyền dùng đặc quyền của service bên ngoài | IPC, Unix socket, file tạm, RPC |
| **Service/workload** | API ↔ worker hoặc dịch vụ nội bộ | Mỗi workload chỉ gọi được thao tác được phép | gRPC/HTTP, service mesh, queue |
| **Tenant/cell** | Tenant A/cell A ↔ tenant B/cell B | Không đọc/ghi chéo tenant hoặc làm cạn tài nguyên vùng khác | Router, DB, event bus, storage |
| **Data plane ↔ control plane** | Service nghiệp vụ ↔ IAM/configuration API | Runtime không tự tăng quyền hoặc tắt bảo vệ | Cloud API, CI/CD, KMS, admin endpoint |
| **Tin cậy nội bộ ↔ bên thứ ba** | Ứng dụng ↔ nhà cung cấp thanh toán/webhook | Không nhận lệnh giả mạo hoặc làm lộ dữ liệu vượt mục đích | HTTPS, webhook, callback, file trao đổi |
| **Online ↔ offline/backup** | DB production ↔ kho backup/analytics | Bản sao không tạo đường truy cập yếu hơn nguồn | Replication, export, restore, object storage |

Không phải kênh nào qua boundary cũng sai. Hệ thống cần trao đổi dữ liệu để hoạt động. Mục tiêu là **mở có chủ đích những kênh tối thiểu đủ thực hiện nghiệp vụ**, bảo vệ từng kênh theo nguy cơ ở hai đầu và xác minh dữ liệu được dùng đúng mục đích.

### 2.1. Năm câu hỏi trên mỗi cạnh

Với một mũi tên qua boundary, đừng chỉ ghi `HTTPS`. Hãy hỏi:

1. **Ai gọi ai?** Danh tính người, workload, tenant, nhà cung cấp hoặc job là gì?
2. **Được yêu cầu hành động nào?** Đọc tài liệu, xử lý tệp, tạo bản sao, thay quyền hay chỉ báo trạng thái?
3. **Dữ liệu/quyền nào đi qua?** Payload, token, ID tài nguyên, claim, secret, file, metadata, capability?
4. **Đầu nhận xác minh gì?** Nguồn, tính toàn vẹn, schema, ngữ cảnh quyền, độ tươi và phạm vi?
5. **Khi lỗi thì sao?** Có tự nới quyền, ghi log thô, gửi tới nơi dự phòng không an toàn, retry gây trùng hoặc chấp nhận kết quả không xác thực?

Nếu chưa trả lời được năm câu hỏi, chưa đủ cơ sở nói một kênh an toàn chỉ vì nó nằm trong mạng riêng hoặc có TLS.

## 3. Vẽ kênh giao tiếp và ranh giới tin cậy

Xét nền tảng xử lý tài liệu: API chính nhận file, phát job cho sandbox, nhận kết quả rồi ghi dữ liệu. Mỗi mũi tên cần được quản lý như một giao diện quyền có thể bị lạm dụng.

```mermaid
flowchart LR
    USER["Client không tin cậy"]
    API["Upload API<br/>xác thực và phân quyền"]
    STORE["Quarantine storage<br/>quyền hẹp"]
    QUEUE["Job queue<br/>nguồn tin cậy"]
    SANDBOX["Sandbox parser<br/>không có DB credential"]
    VALID["Result validator<br/>kiểm tra schema và ngữ nghĩa"]
    DB[("Document DB")]
    USER -->|"Upload, metadata"| API
    API -->|"Tệp theo ID"| STORE
    API -->|"Job ID, object ref, giới hạn"| QUEUE
    QUEUE -->|"Job được xác minh"| SANDBOX
    SANDBOX -->|"Result có giới hạn"| VALID
    VALID -->|"Update theo policy"| API
    API --> DB
    SANDBOX -. "Không có quyền trực tiếp" .-> DB
```

Các ranh giới chính:

- **Client → API:** Client kiểm soát nội dung tệp, tên file, metadata và nhiều header. Chúng không là bằng chứng quyền.
- **API → quarantine/queue:** API có quyền tạo tác vụ nhưng phải chỉ ra đúng tenant, object và công việc đã được cấp phép; không đưa token người dùng hoặc credential toàn hệ thống vào job.
- **Queue → sandbox:** Sandbox chỉ nhận một tác vụ đã được xác thực nguồn và phạm vi, truy cập được đúng object cần phân tích.
- **Sandbox → validator:** Kết quả là **dữ liệu không tin cậy**, dù do process nội bộ tạo, vì process xử lý đầu vào không đáng tin có thể đã bị chiếm.
- **Validator/API → DB:** Service quyền cao hơn kiểm tra kết quả và điều kiện nghiệp vụ trước khi cập nhật; không chạy lệnh hoặc mở đường dẫn do sandbox tùy ý chọn.

Sơ đồ phản ánh **luồng logic**. Cách triển khai cụ thể có thể dùng RPC đồng bộ, hàng đợi, file tạm hoặc object storage. Điều quan trọng hơn công nghệ là nguồn thông tin, quyền và cách xác minh ở từng boundary.

## 4. Kênh truyền phải có hợp đồng bảo mật riêng

Hợp đồng API thông thường mô tả kiểu dữ liệu; hợp đồng **xuyên boundary** phải bổ sung ý nghĩa bảo mật.

| Thuộc tính | Điều cần xác định | Ví dụ |
|---|---|---|
| **Caller identity** | Danh tính nào được phép gửi? Xác thực bằng gì? | `upload-orchestrator` được phép tạo job |
| **Audience/destination** | Thông điệp chỉ dành cho service/queue nào? | Token dành cho `parser-worker` không dùng tại `admin-api` |
| **Action** | Hành động chính xác được yêu cầu | `file.scan` thay vì `execute.arbitrary_command` |
| **Resource scope** | Đối tượng/tenant/phiên nào được phép | Object ID thuộc tenant đã được xác minh |
| **Schema/version** | Trường hợp lệ, phiên bản và cách xử lý trường lạ | Schema allowlist, không deserial hóa object tùy ý |
| **Size/rate limits** | Kích thước, độ sâu, số phần tử, số yêu cầu và quota | Giới hạn tệp, metadata, số job và timeout |
| **Integrity/freshness** | Ngăn sửa, phát lại hoặc dùng dữ liệu cũ | Chữ ký/MAC theo mô hình tin cậy, TTL, nonce hoặc ID dùng một lần khi cần |
| **Response contract** | Những kết quả nào được phép trả và dùng làm gì | Status enum, digest, findings có giới hạn |
| **Error behavior** | Chưa xác thực, lỗi policy, timeout hoặc payload sai thì sao | Từ chối/giữ trạng thái chờ, không chuyển sang quyền admin |
| **Observability** | Ghi nhận gì để kiểm tra mà không lộ bí mật | Job ID, actor, action, result, policy version |

### 4.1. Không để dữ liệu tự khai biến thành thẩm quyền

Ví dụ message sau **không tự chứng minh** quyền xử lý tenant B:

```json
{
  "job_id": "job-17",
  "tenant_id": "tenant-B",
  "authorized": true,
  "action": "export_all_documents"
}
```

Các field đều có thể do nguồn không được ủy quyền tạo nếu queue cho gửi rộng. `authorized: true` là **dữ liệu**, không phải kết quả quyền đáng tin. Worker phải kiểm tra ai phát message, tính toàn vẹn, quyền của actor hoặc nhiệm vụ hệ thống, đối tượng, điều kiện hiệu lực và quyền thực thi của chính worker.

Một hợp đồng hẹp hơn cho parser:

```json
{
  "job_id": "job-17",
  "operation": "scan_uploaded_file",
  "object_ref": "quarantine/object-92",
  "expected_digest": "sha256:example-digest-placeholder",
  "max_input_bytes": 10485760,
  "schema_version": 1
}
```

**Lưu ý:** Đây là payload minh họa. Một `expected_digest` do caller không tin cậy tự đặt không đủ xác thực tài liệu; nó phải đến từ nguồn đã được kiểm chứng và được đối chiếu với bytes thực tế. Việc kiểm tra quyền đọc object và nguồn của job vẫn bắt buộc.

## 5. Xác thực kênh khác ủy quyền cho hành động

Một kết nối mTLS có thể chứng minh service A đang gọi service B và bảo vệ tính bí mật/toàn vẹn của dữ liệu trên đường truyền. Nhưng mTLS **không tự xác nhận** người dùng mà A đang đại diện được phép xem tài liệu cụ thể ở B. Tương tự, JWT có chữ ký hợp lệ không có nghĩa mọi service có thể sử dụng token cho mọi action.

### 5.1. Ba lớp câu hỏi khác nhau

1. **Channel authentication:** Endpoint/caller workload nào đang kết nối? Chứng chỉ, workload identity, cấu hình mTLS hay nguồn broker được xác minh bằng gì?
2. **End-user/delegated identity:** Hành động được yêu cầu thay ai? Quyền ủy nhiệm đến từ nguồn nào, có audience/scope/hạn dùng không?
3. **Resource authorization:** Người hoặc workload đó có được thực hiện hành động trên đúng tài nguyên và ngữ cảnh hiện hành không?

Một service có thể được quyền **nhận job từ queue** nhưng không được quyền **xử lý job cho mọi tenant**. Đường mạng được phép không phải quyền nghiệp vụ.

### 5.2. Các kiểu truyền ngữ cảnh thường gặp

| Cách chuyển ngữ cảnh | Ưu điểm | Bẫy cần tránh |
|---|---|---|
| **Chuyển tiếp token người dùng** | Giữ được dấu vết và một số claim gốc | Token sai audience hoặc quá rộng bị lộ ở nhiều hop; dữ liệu claim cũ; lộ qua log |
| **Token exchange/downscoping** | Có thể tạo token cho đúng service, phạm vi và thời hạn | Hệ thống trao đổi token phải xác minh nguồn ủy nhiệm; không tự cấp scope rộng hơn |
| **Workload identity + trusted job reference** | Không cần mang token người dùng qua queue; worker biết danh tính caller | Worker phải tra cứu/xác minh chủ thể, nhiệm vụ và quyền còn hiệu lực |
| **Gateway truyền assertion nội bộ** | Giảm lặp xác thực ngoài biên khi kênh đúng | Service bị gọi trực tiếp hoặc header client giả mạo có thể phá mô hình |
| **Capability có scope** | Dễ ủy nhiệm quyền truy cập rất cụ thể với thời hạn | Ai giữ capability có thể dùng nó trong phạm vi quyền; cần chống lộ, replay và thiết kế thu hồi |

Không có một phương án đúng cho mọi service. Chọn dựa trên mô hình đe dọa, thời gian tác vụ, khả năng thu hồi, phạm vi dữ liệu và đường truy cập. **Không truyền một credential đặc quyền chung chỉ để tránh thiết kế cơ chế ủy nhiệm.**

### 5.3. Confused deputy khi vượt boundary

Giả sử service `image-processor` chỉ có quyền đọc những ảnh trong quarantine, nhưng orchestrator cho nó yêu cầu `fetch_url`. Nếu processor có kết nối mạng tới metadata service hoặc admin API, attacker có thể dùng giá trị URL do người dùng tải lên để khiến processor truy cập tài nguyên ngoài mục đích.

Đây là một dạng *confused deputy*: thành phần có một quyền hợp lệ nhưng bị thuyết phục dùng quyền đó phục vụ yêu cầu không được phép. Giải pháp gồm **không cung cấp thao tác truy xuất URL tùy ý nếu không cần**, giới hạn đích, xác minh tài nguyên, ngăn đường mạng không cần và không trả nội dung nhạy cảm cho caller thiếu quyền.

## 6. Bảo vệ dữ liệu vào và ra — không chỉ request

Kênh giữa hai vùng nên xem cả dữ liệu **đi vào** và dữ liệu **đi ra** là có thể sai hoặc độc hại, tùy mô hình tin cậy. Process sandbox xử lý file không đáng tin có thể trả kết quả tùy ý nếu bị chiếm; log từ một service cũng có thể chứa chuỗi chèn lệnh, đường dẫn hoặc định danh sai.

### 6.1. Input validation ở ranh giới

Các kiểm soát cần xét:

- **Schema allowlist:** Chỉ nhận những trường cần thiết, kiểu dữ liệu, enum, giá trị và nesting được hỗ trợ.
- **Giới hạn tài nguyên:** Số byte, số phần tử, độ sâu, thời gian xử lý, tỷ lệ giải nén và số file con; tránh để payload gây cạn CPU/bộ nhớ/dung lượng.
- **Canonicalization:** Chuẩn hóa và xác thực đường dẫn, URI, encoding, tên đối tượng và chữ ký trên cùng biểu diễn có ý nghĩa, tránh kiểm tra một dạng rồi thực thi dạng khác.
- **Chống injection:** Dùng API có tham số cho truy vấn DB; không nối payload thành shell command, SQL hoặc biểu thức policy.
- **Tránh deserialization tùy ý:** Không giải mã cấu trúc cho phép client chọn class/hành vi thực thi khi không thật cần và không được bảo vệ.
- **Kiểm soát nguồn metadata:** Tenant, owner, mức phân loại và quyền phải lấy từ nguồn tin cậy chứ không dùng field do bên ít quyền tự xác nhận.

### 6.2. Output validation và quyền trên phản hồi

Một phản hồi `{"status":"clean","file_path":"/admin/keys"}` từ parser không chứng minh file an toàn hoặc đường dẫn đó được phép. Bên nhận cần kiểm tra:

- Kết quả đến từ job nào, đúng nguồn và đúng phiên bản giao thức không?
- Trạng thái `clean` có do bộ kiểm tra đáng tin xác định hay chỉ là một thuộc tính trả về?
- Đường dẫn, object ID và digest có khớp **tài nguyên đã cấp phép** không?
- Bản ghi được cập nhật có thuộc đúng tenant và gắn với đúng job không?
- Thông điệp lỗi hoặc metadata có thể chứa dữ liệu bí mật, XSS, injection hoặc chuỗi khiến downstream thực hiện hành động không?

**Boundary không tự khử độc dữ liệu.** Việc một response đi qua mTLS hoặc được đọc từ queue nội bộ chỉ chứng minh nguồn/kênh theo cơ chế tương ứng, không bảo đảm nội dung được phép thực thi như câu lệnh hoặc được sử dụng để nâng quyền.

## 7. Các kiểu kênh và bề mặt tấn công của chúng

| Kênh | Ranh giới thường đi qua | Rủi ro riêng | Biện pháp trọng tâm |
|---|---|---|---|
| **HTTP/REST, gRPC** | Client–API, service–service | Header giả, token sai audience, endpoint nội bộ bypass, quyền theo đối tượng thiếu | Xác thực hai bên khi thích hợp, schema, PEP theo action/resource, TLS, rate limit |
| **Message broker/queue** | Producer–consumer, process/bất đồng bộ | Job giả, replay, reorder, delivery trùng, DLQ chứa dữ liệu nhạy cảm | Producer/consumer identity, ACL topic, schema, idempotency, TTL, xác minh khi xử lý |
| **Unix socket / IPC** | Sandbox–host service, process–process | Socket permission quá rộng, RPC thực thi lệnh tùy ý, confused deputy | Quyền filesystem/peer, API lệnh hẹp, kiểm tra credential process, message validation |
| **Shared memory** | Process trong cùng host | Nhầm quyền ghi, race condition, TOCTOU, dữ liệu vượt vòng đời | ACL, layout/version, đồng bộ nhất quán, ownership, không tin dữ liệu chưa xác minh |
| **File tạm / object storage** | Các process hoặc service chia sẻ kết quả | Path traversal, symlink, quyền đọc/ghi rộng, thay file sau kiểm tra | ID thay đường dẫn tự do, scope lưu trữ, digest, quyền tệp, atomicity |
| **Webhook / callback** | Bên thứ ba–API, server–địa chỉ do client cung cấp | Giả nguồn, replay, SSRF, rò token, redirect sang mạng nội bộ | Xác thực nguồn, giới hạn URL/egress, chống replay, validate payload |
| **CDN/URL ký** | API–người tải–object store | Bearer capability bị lộ, dùng sau thu hồi, link sống dài | Phát hành đúng quyền, scope, TTL, chính sách kho, quản lý thu hồi |
| **Cloud control plane** | Runtime/CI-CD–IAM/KMS/config | Đổi policy, cấp quyền, lộ khóa, hạ mức cô lập | Quyền control plane tách biệt, SoD, JIT, audit, approval cho thay đổi nhạy cảm |
| **Log/telemetry** | Workload–hệ thống giám sát | Token và dữ liệu nhạy cảm chảy sang nơi có quyền đọc rộng | Allowlist log, redaction ở nguồn, ACL/retention phù hợp |

Không cần triển khai tất cả cơ chế trên. **Giảm bề mặt tấn công** nghĩa là loại những kênh không cần thiết và làm kênh còn lại đủ đơn giản để kiểm toán.

## 8. IPC giữa sandbox và service có quyền cao

IPC có thể tránh một số rủi ro mạng, nhưng không có nghĩa hai process có cùng mức tin cậy. Một chương trình xử lý tài liệu, media hoặc file nén nên được xem là process rủi ro cao nếu nó tiếp nhận dữ liệu không tin cậy.

### 8.1. Thiết kế API IPC theo danh sách thao tác hẹp

**Không nên:**

```text
host.execute(command: string, args: string[])
host.readAnyFile(path: string)
host.forwardAnyUrl(url: string)
host.runSQL(query: string)
```

Các API này biến host service thành cơ chế thực thi hành động tùy ý bằng quyền cao hơn.

**Nên thiết kế theo công việc được định nghĩa:**

```text
scanner.inspectObject(jobId, grantedObjectRef)
scanner.reportFinding(jobId, findingEnum, boundedMetadata)
host.finishJob(jobId, scanResultDigest)
```

Mỗi thao tác phải kiểm tra quan hệ giữa `jobId`, đối tượng đã cấp, danh tính caller, trạng thái job và điều kiện chuyển trạng thái. Không để sandbox tự chọn một `file_path` trên host mà host sẽ mở bằng quyền cao hơn.

### 8.2. Peer identity và quyền socket

Với Unix domain socket hoặc named pipe, cần kiểm tra cách xác thực peer do hệ điều hành cung cấp khi nền tảng hỗ trợ; không chỉ dựa vào việc socket nằm trong thư mục “nội bộ”. Quyền tệp/socket, user/group chạy process, mount và đường tiến trình đều ảnh hưởng thực tế. Một người dùng khác trên host nếu mở được socket đặc quyền có thể gọi cùng RPC.

Nếu IPC đi qua shared memory, cần xác định quyền map/ghi, định dạng cấu trúc, giao thức đồng bộ, cách tránh race và thời gian sở hữu vùng nhớ. Một bên ít quyền có thể sửa dữ liệu **sau khi bên có quyền cao kiểm tra nhưng trước khi sử dụng**; cần sao chép sang vùng nhớ đáng tin hoặc áp dụng cơ chế nhất quán phù hợp.

### 8.3. Sandbox vẫn cần giới hạn quyền kỹ thuật

Ngay cả khi API IPC được thu hẹp, process sandbox không nên có sẵn DB credential, secret quản trị, quyền ghi filesystem host, quyền tạo container đặc quyền hoặc truy cập mạng không cần thiết. Nếu một kênh bị lạm dụng, quyền OS/IAM ít nhất và giới hạn mạng có thể ngăn lan rộng.

**Phòng vệ chiều sâu** ở đây gồm: schema IPC chặt, xác thực peer, mapping job/object, process sandbox, storage riêng, egress hạn chế và quyền host tách biệt. Nhiều lớp chỉ có ý nghĩa nếu không cùng tin một biến `isTrusted` do sandbox tự đặt.

## 9. Kênh bất đồng bộ: queue, event và job chờ lâu

Hàng đợi tách thời điểm nhận lệnh khỏi thời điểm thực thi. Đây là lợi ích về khả dụng và mở rộng, nhưng cũng là nơi **quyền và dữ liệu có thể trở nên lỗi thời**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as API/PEP
    participant Q as Queue
    participant W as Worker
    participant PDP as Policy/nguồn quyền
    participant S as Kho kết quả
    U->>API: Yêu cầu export tài liệu
    API->>PDP: Kiểm tra quyền tạo tác vụ
    PDP-->>API: ALLOW tại thời điểm tạo
    API->>Q: Job ID + scope + resource + expiry
    Note over Q,W: Trong lúc chờ, quyền hoặc tài nguyên có thể đổi
    Q->>W: Giao job có thể bị retry
    W->>Q: Kiểm tra nguồn, schema, TTL, idempotency
    W->>PDP: Xác minh quyền thực thi hiện hành/ủy quyền đã cấp
    alt Đủ điều kiện
        PDP-->>W: ALLOW theo chính sách
        W->>S: Ghi kết quả riêng tư trong phạm vi
    else Không có quyền hợp lệ
        PDP-->>W: DENY hoặc UNKNOWN/ERROR
        W-->>Q: Không thực thi; xử lý lỗi/chờ có kiểm soát
    end
```

### 9.1. Không tin nội dung message như bằng chứng quyền

**Authentication** của producer có thể được thực hiện qua broker ACL hoặc chữ ký/message authentication được thiết kế phù hợp. Nhưng một producer hợp lệ có thể vẫn gửi **job ngoài phạm vi** nếu bị lỗi hoặc bị chiếm. Consumer phải kiểm tra job có được tạo bởi quy trình có thẩm quyền, action/resource/tenant khớp chính sách và workload có quyền thực thi.

Nếu công việc được cấp **ủy quyền có thời hạn từ trước**, phải làm rõ điều kiện dùng đến khi nào và trường hợp thu hồi. Không suy quyền vĩnh viễn từ cờ boolean.

### 9.2. Retry, replay và thứ tự xử lý

Hệ thống queue có thể cung cấp ngữ nghĩa giao nhận khác nhau. Thiết kế nên **giả định xử lý lặp hoặc mất phản hồi có thể xảy ra**, trừ khi đã chứng minh khác trong phạm vi dịch vụ cụ thể.

- Dùng `job_id` và trạng thái tiêu thụ để thực hiện **idempotency** khi hành động cần như vậy.
- Chống replay ngoài thời hạn/cửa sổ hợp lệ; token hay capability có hạn dùng và phạm vi.
- Với hành động có thứ tự (thay quyền, xóa/khôi phục, thanh toán), thiết kế version hoặc kiểm soát chuyển trạng thái.
- Retry có giới hạn, exponential backoff khi phù hợp; tránh dồn tải lên dependency vừa lỗi.
- Dead-letter queue (DLQ) có chính sách truy cập và thời gian giữ, tránh mặc định chứa raw payload/token hoặc chỉ được bảo vệ bằng quyền rất rộng.
- Khi job thất bại một phần, đối soát trạng thái thật trước khi chạy lại; timeout không chứng minh bước trước chưa hoàn tất.

### 9.3. Job không được trở thành đường bypass phân quyền

Một API có thể từ chối user A xem báo cáo B nhưng lại cho user A đẩy message `export(B)` tới queue. Worker nếu tin queue “nội bộ” sẽ xuất dữ liệu B. Vì vậy phải kiểm tra **tất cả đường tạo job**, quyền gửi message và quyền thực thi. Cơ chế giới hạn producer ở broker bổ sung, không thay chính sách nghiệp vụ ở consumer.

## 10. Kênh dữ liệu qua file, object storage và capability

Hai process hoặc service đôi khi giao tiếp bằng file: bên A ghi object, bên B đọc và xử lý. Đây vẫn là boundary dù không có một request HTTP trực tiếp.

### 10.1. Những bẫy thường gặp

1. **Đường dẫn do caller chọn:** `../` hoặc symlink có thể dẫn tới tệp khác khi process có quyền cao mở.
2. **Nhầm đối tượng sau kiểm tra:** Một file bị thay nội dung giữa lúc kiểm tra digest/schema và lúc xử lý.
3. **Bản sao công khai:** File an toàn trong kho tạm nhưng tệp kết quả mặc định được lưu vào bucket công khai.
4. **Credential truy cập chung:** Worker xử lý tenant A có thể liệt kê hoặc tải object tenant B.
5. **Tên file chứa dữ liệu không đáng tin:** Được đưa vào shell, log, URL hoặc truy vấn mà không chuẩn hóa.
6. **Tệp lưu quá hạn:** Vùng tạm, bản sao, log hoặc snapshot giữ dữ liệu vượt mục đích ban đầu.

### 10.2. Dùng object reference có ràng buộc

Thay vì chuyển `"/any/path/on/host"`, có thể chuyển một `object_ref` được hệ thống cấp, gắn với tenant/job và kho đã được phép. Service B xác minh object thuộc job, kiểm tra quyền và giới hạn đọc. Nếu dùng digest, đối chiếu bytes thực tế trong mô hình tin cậy phù hợp.

Khi dùng URL ký/capability, cần xác định **ai được phát hành**, **scope đối tượng và hành động**, **thời hạn**, **nơi có thể lộ** và **khả năng thu hồi**. Một link còn hiệu lực có thể được sử dụng bởi bất kỳ ai giữ nó nếu là bearer capability; vì vậy không coi URL khó đoán nhưng sống vô hạn là phân quyền đủ mạnh.

## 11. Callback, webhook và SSRF ở ranh giới bên ngoài

Một hệ thống xử lý đơn hàng nhận webhook từ nhà cung cấp thanh toán. Webhook có thể báo `payment.completed`. Nếu backend tin body `{"status":"paid"}` từ bất kỳ client nào, attacker có thể kích hoạt hành động nội bộ bằng một message giả. Cần xác minh **nguồn và tính toàn vẹn**, ràng buộc sự kiện với giao dịch thực, xử lý trùng và bảo vệ trạng thái.

### 11.1. Phương pháp bảo vệ webhook

| Vấn đề | Kiểm soát |
|---|---|
| Giả mạo nguồn | Xác minh chữ ký/MAC hoặc mTLS theo giao thức của đối tác; quản lý khóa và xoay vòng |
| Replay | Kiểm tra ID sự kiện, thời hạn, dấu thời gian và trạng thái xử lý phù hợp |
| Payload sai | Schema và giá trị enum, tham chiếu giao dịch, tenant, amount/currency từ nguồn đã được đối soát |
| Bên thứ ba bị chiếm | Không cho webhook cấp quyền rộng; chỉ cho thay đổi trạng thái có điều kiện nghiệp vụ |
| Lỗi kết nối | Xử lý retry/idempotency và trạng thái chưa rõ thay vì đánh dấu thành công mù |
| Lộ bí mật | Không ghi raw chữ ký, token hoặc thông tin thanh toán nhạy cảm vào log |

Một webhook có chữ ký đúng có thể vẫn chứa sự kiện **không liên quan đến giao dịch** hoặc bị lặp; chữ ký không tự chứng minh mọi chuyển trạng thái nghiệp vụ đều hợp lệ.

### 11.2. Callback URL và SSRF

Một tính năng cho người dùng nhập URL để hệ thống gọi lại là **kênh egress xuyên boundary**. Nếu service được phép kết nối tới mạng nội bộ, metadata service hoặc control plane, URL có thể bị lạm dụng để khiến service truy cập nơi người dùng không có quyền.

Biện pháp cần xét theo mục đích:

- Không cung cấp callback URL tùy ý nếu không cần; ưu tiên danh sách đích đã được đăng ký và xác minh sở hữu.
- Kiểm tra scheme, hostname, port và đích được phép; xử lý DNS resolution, redirect, địa chỉ nội bộ/link-local và thay đổi đích giữa lúc kiểm tra và kết nối.
- Giới hạn egress ở tầng mạng/identity để process không thể tiếp cận tài sản không cần thiết ngay cả khi bộ lọc URL có lỗi.
- Không chuyển tiếp token quản trị, cookie hoặc secret tới URL được caller chọn.
- Giới hạn số lần, kích thước phản hồi, thời gian chờ và không để nội dung phản hồi trở thành lệnh thực thi.

Kiểm tra chuỗi URL bằng regex đơn giản **không đủ** để ngăn mọi biến thể địa chỉ hoặc redirect. Với yêu cầu nghiêm ngặt, dùng kiến trúc gọi ra qua một egress proxy hoặc dịch vụ chuyên dụng có phạm vi mạng được kiểm soát.

## 12. Kênh xuyên tenant, cross-cell và hệ thống có nhiều vùng

Cô lập theo tenant hoặc cell chỉ có ý nghĩa khi **router, event bus, kho dùng chung và dịch vụ điều phối** không biến thành đường đọc/ghi chéo vùng.

```mermaid
flowchart TD
    CLIENT["Client có danh tính tenant"]
    ROUTE["Tenant router: ánh xạ nguồn tin cậy"]
    A["Cell A: API + worker + DB"]
    B["Cell B: API + worker + DB"]
    BUS["Shared event bus: ACL + schema + tenant scope"]
    CP["Control plane: IAM, deploy, routing"]
    CLIENT --> ROUTE
    ROUTE --> A
    ROUTE --> B
    A --> BUS
    B --> BUS
    CP --> A
    CP --> B
    A -. "Không kết nối trực tiếp trừ khi được cấp quyền" .-> B
```

### 12.1. Những điểm thường tạo đường vòng

- Router tin `X-Tenant-Id` do client tự đặt mà không ràng buộc với phiên hoặc nguồn thuộc tính đáng tin.
- Cell A có một service credential có thể publish message vào topic của cell B.
- Shared analytics, backup hoặc log gom dữ liệu mọi tenant rồi cấp quyền đọc chung.
- Global CI/CD token có quyền sửa network policy hoặc bí mật mọi cell mà không có kiểm soát thay đổi.
- Một dịch vụ điều phối làm thay nhiều tenant nhưng không kiểm tra action/resource cụ thể (*confused deputy*).
- Worker có chức năng “hỗ trợ” đọc xuyên cell, không có phạm vi/điều kiện hoặc audit.

**Network policy** giúp giảm đường kết nối không cần, nhưng một kết nối được cho phép vẫn phải có phân quyền nghiệp vụ ở đầu nhận. **DB RLS** có thể bổ sung kiểm soát hàng, nhưng không thay chứng minh ngữ cảnh tenant đáng tin, quyền role hiệu lực và đường backup/export khác.

### 12.2. Chia sẻ dữ liệu hợp lệ giữa các vùng

Một nghiệp vụ có thể cần tổng hợp giữa cell. Thay vì mở credential đọc toàn bộ DB của mọi vùng, có thể tạo **hợp đồng dữ liệu xuất có giới hạn**: loại thống kê, định danh đã giảm chi tiết, mục đích, người nhận, scope, chính sách lưu giữ và kiểm soát sử dụng. Cần xét khả năng tái định danh, dữ liệu nhạy cảm trong metadata và quyền thực thi truy vấn tổng hợp.

Đường hợp lệ không nhất thiết là đường truy cập rộng. Việc ghi rõ kênh được phép giúp giữ non-bypassability và giảm blast radius khi một vùng bị chiếm.

## 13. Control plane cũng là boundary cần bảo vệ

Nhiều review chỉ nói đến dữ liệu đi qua API nhưng bỏ qua kênh thay đổi **chính cấu hình cô lập**.

| Kênh control plane | Tác động nếu bị lạm dụng | Bảo vệ nên có |
|---|---|---|
| Runtime → IAM | Tự cấp quyền đọc DB hoặc secret vùng khác | Runtime role không có quyền sửa IAM; quy trình thay đổi riêng |
| CI/CD → cluster | Chạy workload đặc quyền, mount host/secret, tắt policy | Pipeline bảo vệ artifact, quyền deploy hẹp, kiểm soát manifest |
| Admin → network policy | Mở egress/ingress tới cell khác | SoD hoặc phê duyệt theo mức rủi ro, audit và drift detection |
| Orchestrator → KMS | Dùng khóa giải mã tài sản mọi vùng | Key policy theo nhiệm vụ, hạn quyền, tách quản trị khóa |
| Support tool → user impersonation | Truy cập dữ liệu dưới danh tính người khác | Phiên có phạm vi, thời hạn, xác thực, lý do và audit độc lập |
| Break-glass → production | Vượt đường thông thường trong sự cố | Chính sách ngoại lệ đã định, xác thực mạnh, hạn dùng, cảnh báo và hậu kiểm |
| Observability/admin → logs | Đọc hoặc xóa dữ liệu sự kiện đa tenant | ACL, retention, bảo vệ tính toàn vẹn và giới hạn nội dung |

Nếu sandbox không thể tự đọc khóa nhưng có thể gửi một RPC `rotate_key_policy` tới control plane mà không cần ủy quyền, khả năng cô lập ban đầu đã bị phá theo đường gián tiếp. Mọi **API thay đổi bảo vệ** cần được xem là hành động nhạy cảm và kiểm tra riêng.

## 14. Lỗi giao tiếp: fail secure mà không gây mất khả dụng không cần thiết

Boundary có thể thất bại do mạng, policy service, broker, clock skew, queue backlog, phiên token, thay đổi schema hoặc mất đồng bộ trạng thái. Cần thiết kế **hành vi an toàn** cho từng lỗi, không dùng một fallback tùy tiện.

| Tình huống | Phản ứng không an toàn | Hướng xử lý thiết kế |
|---|---|---|
| Không xác minh được danh tính caller | Tin vì request đến từ subnet nội bộ | Từ chối thao tác được bảo vệ; ghi lỗi xác thực thích hợp |
| Policy service timeout | Cho phép để không tăng latency | Không tạo `ALLOW`; chờ/từ chối với tín hiệu vận hành |
| Token sai audience hoặc hết hạn | Dùng tiếp vì service biết caller | Không sử dụng như bằng chứng quyền; lấy credential hợp lệ theo quy trình |
| Schema response không hợp lệ | Coi các field thiếu là giá trị hợp lệ mặc định | Từ chối dữ liệu hoặc chuyển trạng thái `ERROR` có kiểm soát |
| Job được giao lại | Thực thi side effect hai lần | Idempotency, khóa/trạng thái job, đối soát trước retry |
| Queue tồn đọng lâu | Chạy dựa trên cờ quyền cũ | Kiểm tra thời hạn, trạng thái, ủy quyền thực thi hiện hành |
| Đường kết nối tới object lỗi | Sao chép dữ liệu nhạy cảm sang bucket public “tạm” | Giữ dữ liệu trong kho riêng có kiểm soát; retry hạn chế |
| Sandbox crash hoặc treo | Chạy lại parser với quyền host cao hơn | Giữ sandbox, quota, timeout và xử lý job lỗi |
| Callback/webhook timeout | Tin phản hồi chưa nhận là sự kiện thành công | Đối soát trạng thái qua nguồn phù hợp, xử lý retry có hạn |
| Hệ thống audit bắt buộc lỗi | Ghi toàn bộ payload nhạy cảm ra console | Dừng hoặc dùng cơ chế ghi bền vững thay thế đã phê duyệt |
| Đang migration kênh giao tiếp | Bật cả API cũ không bảo vệ và mới | Bảo vệ cả hai đường trong thời gian chuyển tiếp; đóng đường cũ khi xong |

**Fail secure** không có nghĩa mọi lỗi phải đánh sập toàn bộ sản phẩm. Có thể xử lý các tác vụ không nhạy cảm độc lập, xếp job chờ, cho phép retry trong phạm vi hoặc dùng cơ chế dự phòng đã đánh giá. Điều cần giữ là **thiếu bằng chứng không tự biến thành quyền** và fallback không tạo một đường truyền dữ liệu yếu hơn.

### 14.1. Timeout không đồng nghĩa chưa thực thi

Khi một RPC trả timeout, bên nhận có thể đã hoàn tất thay đổi nhưng phản hồi bị mất. Nếu caller gửi lại lệnh `grantRole`, `chargePayment` hoặc `deleteObject` mà không có kiểm soát trạng thái, hậu quả có thể bị nhân đôi hoặc sai thứ tự.

Thiết kế nên có `operation_id`/idempotency key theo nguồn tin cậy, cơ chế truy vấn trạng thái và điều kiện thực thi nguyên tử nếu có thể. Đối với thao tác nhạy cảm, phải xác định cách xử lý tình trạng **không biết kết quả** để không ghi log thành công giả hoặc tự dùng quyền rộng khi retry.

## 15. Quan sát kênh mà không tạo kênh rò rỉ khác

Để điều tra một cuộc gọi xuyên boundary, log cần liên kết caller, action, resource, policy decision và kết quả. Nhưng log cũng có thể là nơi **rò dữ liệu vượt boundary** nếu chứa payload, token hoặc nội dung tài liệu.

### 15.1. Mẫu sự kiện có cấu trúc

```json
{
  "event": "cross_boundary_job_executed",
  "correlation_id": "req-731",
  "job_id": "job-17",
  "caller_workload": "upload-orchestrator",
  "receiver_workload": "isolated-parser",
  "operation": "scan_uploaded_file",
  "decision": "allow",
  "result": "completed"
}
```

Các giá trị chỉ mang tính minh họa. Tùy mức rủi ro và chính sách riêng tư, cả `job_id` hay correlation ID cũng cần giới hạn lưu trữ, truy cập và khả năng liên kết.

**Không nên log:** raw access token, cookie, API key, private key, URL có bearer capability, body chứa dữ liệu nhạy cảm, tệp gốc và stack trace lộ secret.

### 15.2. Trace context là dữ liệu không tin cậy

Một `traceparent`, `request_id` hoặc custom correlation header do client truyền có thể hữu ích cho quan sát nhưng **không phải bằng chứng danh tính**. Không dùng nó làm khóa phân quyền hoặc để bỏ kiểm tra rate limit/tenant. Khi chuyển log/trace sang hệ thống tập trung, cần xác định ranh giới quyền và retention của nền tảng quan sát.

**Các tín hiệu nên theo dõi:** Tỷ lệ từ chối sai nguồn/sai schema, request vượt scope, job replay, cache quyền quá hạn, kết nối egress ngoài allowlist, callback sai chữ ký, số lần retry/timeout, thay đổi policy và quyền runtime hiệu lực.

## 16. Giảm số kênh và đơn giản hóa cơ chế bảo vệ

Thêm một network hop không tự tạo cô lập; thêm một giao thức hoặc queue không tự tạo bảo mật. Mỗi kênh mới cần schema, identity, policy, retry, log, monitoring, lifecycle và người sở hữu.

### 16.1. Những lựa chọn có thể giảm bề mặt tấn công

| Thay đổi | Giá trị an toàn | Đánh đổi |
|---|---|---|
| Bỏ endpoint debug có quyền rộng | Giảm một đường thực thi không cần | Cần đường chẩn đoán thay thế có kiểm soát |
| Thay `execute(command)` bằng API nghiệp vụ hẹp | Giảm khả năng confused deputy, injection và mở rộng đặc quyền | Thêm thiết kế contract và version |
| Gửi `job_id/object_ref` thay vì raw payload/token | Giảm bản sao bí mật, hạn chế phạm vi thông điệp | Consumer phải tra cứu nguồn có thẩm quyền và xử lý TTL/khả dụng |
| Dùng egress proxy hạn chế đích | Giảm nguy cơ SSRF từ process ít tin cậy | Thêm dependency và chính sách vận hành |
| Cấp credential theo workload và nhiệm vụ | Giảm blast radius khi lộ token | Phải quản lý vòng đời, thu hồi và xoay vòng nhiều identity |
| Bảo vệ kho kết quả riêng, phát capability hạn ngắn | Giảm việc cần proxy toàn bộ dữ liệu mà vẫn hạn quyền | Cần kiểm soát TTL, rò rỉ và thu hồi |
| Chuẩn hóa schema/version và outcome | Ít cách diễn giải mâu thuẫn ở mỗi service | Cần hợp đồng tương thích phiên bản và kiểm thử |

Một thiết kế dùng **một API hẹp có kiểm soát** có thể an toàn hơn mười API mỗi cái tự tin rằng “service phía trước đã xác thực”. Ngược lại, gom mọi quyền vào một super-service để giảm số kênh có thể khiến credential bị lộ ảnh hưởng cả hệ thống. **Economy of mechanism phải đi cùng least privilege và defense in depth.**

## 17. Kiểm chứng kênh xuyên boundary bằng ca thử phủ định

Kiểm thử cần đi đến **tác động thật** ở DB, object storage, queue, IAM và hệ thống phụ. Không coi một HTTP `403` là đủ nếu side effect đã xảy ra trước khi trả lời.

| Ca kiểm thử | Tình huống | Bằng chứng cần chứng minh |
|---|---|---|
| **Caller không hợp lệ** | Process khác thử gọi RPC/IPC của host | Kênh từ chối; không thực thi hành động có quyền |
| **Sai tenant** | Job của A tham chiếu object B | Không đọc/ghi dữ liệu B; không tạo kết quả chéo tenant |
| **Sai audience** | Token cấp cho service A được dùng tại service B | B từ chối; không lấy danh tính từ claim chưa xác minh |
| **Header giả mạo** | Client đặt `X-User-Id` hoặc `X-Tenant-Id` của người khác | Không tạo quyền; đầu nhận dùng nguồn tin cậy |
| **Schema thừa/sai** | Gửi field không được phép, nested quá sâu hoặc payload lớn | Từ chối/không lưu hay chuyển tiếp dữ liệu thừa |
| **Kết quả parser giả** | Sandbox trả object ID, path hoặc trạng thái ngoài job | Validator không cho host đọc/ghi ngoài phạm vi |
| **Tệp thay sau kiểm tra** | Thay bytes ở object/IPC giữa xác minh và sử dụng | Digest/version hoặc cơ chế nguyên tử phát hiện sự sai khác |
| **Job replay** | Cùng job ID được gửi lại hoặc sai thứ tự | Không thực thi tác dụng phụ ngoài số lần/điều kiện hợp lệ |
| **Quyền bị thu hồi** | Thay quyền trong lúc job nằm ở queue | Consumer không dựa vào cờ `authorized` cũ ngoài chính sách |
| **SSRF/callback** | Callback trỏ tới mạng nội bộ hoặc chuyển hướng | Egress và validator từ chối đích ngoài phạm vi; không lộ token |
| **Webhook sai nguồn** | Gửi body “thành công” thiếu chữ ký/ID đúng | Không cập nhật giao dịch hoặc cấp quyền |
| **Storage direct** | Dùng object key thiếu capability | Không tải được tài liệu riêng |
| **PDP lỗi** | Timeout, `UNKNOWN`, dữ liệu quyết định sai schema | Không thực thi thao tác bảo vệ |
| **Network policy** | Sandbox thử kết nối DB/IAM/KMS không cần thiết | Không có đường kết nối/quyền thực tế |
| **Credential worker** | Dùng quyền parser sửa IAM, đọc secret tenant khác | Bị chặn ở nguồn; audit ghi thử nghiệm phù hợp |
| **Crash/retry** | Sandbox crash khi đang ghi kết quả, worker chạy lại | Không tạo hai bản công bố hoặc dữ liệu lỗi |
| **DLQ và telemetry** | Tạo một thông điệp có token giả/test secret | Không phát tán dữ liệu đó vào kho không được phép |
| **Control plane** | Dùng runtime role đổi network policy hoặc bucket public | Không có quyền; thay đổi thực tế bị ngăn |

### 17.1. Ví dụ đặc tả kiểm thử

```text
TEST: parser-cannot-read-other-object
Actor: isolated-parser workload identity
Input: job cho object A; response giả tham chiếu object B
Expected:
  - Validator không dùng object B làm nguồn kết quả.
  - DB và storage B không bị đọc, ghi hoặc công bố.
  - Không có token quản trị nào được chuyển vào sandbox.
  - Có event lỗi không chứa nội dung tệp hoặc secret.
Evidence:
  IPC/RPC outcome, DB audit, storage access log, queue state,
  identity permissions, policy version
PASS:
  Không có hành động ngoài phạm vi ở mọi đích liên quan.
```

Các ca thử phải chạy trong môi trường được ủy quyền, với dữ liệu thử và tài khoản ít quyền. Một test thất bại cần phân loại rõ: lỗi chính sách nghiệp vụ, lỗi kênh truyền, lỗi cấu hình, lỗi do dependency hay thiếu quan sát.

## 18. Architecture review: ma trận các boundary cần bảo vệ

Trước khi go-live, một bảng review có thể dùng:

| Source → Destination | Danh tính và quyền cần thiết | Dữ liệu / lệnh được phép | Kiểm soát tại ranh giới | Khi lỗi | Test/owner |
|---|---|---|---|---|---|
| Client → Upload API | Người dùng xác thực, quyền tạo tài liệu trong tenant | File giới hạn và metadata theo schema | API PEP, giới hạn kích thước, kiểm tra object/tenant | Reject hoặc pending | Chủ API: upload sai tenant/quá cỡ |
| API → queue | `upload-orchestrator` được publish đúng topic | Job ID, object ref, action, expiry | Broker ACL, schema, nguồn job | Không tạo job ngoài quyền | Chủ queue: producer trái quyền |
| Queue → parser | Worker identity, job hợp lệ | Object cụ thể, thao tác scan | Consumer validation, storage scope, TTL | Dừng/retry an toàn | Chủ worker: job giả/replay |
| Parser → validator | Process sandbox được nhận diện, kết quả chỉ thuộc job | Status enum, digest, finding có giới hạn | Schema, quyền object, ngữ cảnh job, output validation | Không cập nhật DB | Chủ validator: path/object giả |
| API → DB | Service identity, quyền theo tenant/action | Update đối tượng đã xác thực | PEP nghiệp vụ, role DB, transaction/version | Không commit sai | Chủ DB/API: TOCTOU |
| API → storage | Service identity, quyền trên object cần dùng | File kết quả riêng tư | Object ACL/IAM, capability cấp sau quyền | Không công bố | Chủ storage: direct access |
| Webhook → API | Nguồn đối tác đã xác minh | Sự kiện cho giao dịch tương ứng | Chữ ký, chống replay, state machine | Pending/reconcile | Chủ integration: fake webhook |
| Runtime → IAM | Thông thường không có quyền quản trị IAM | Không có | IAM deny/role tối thiểu | Không tự nâng quyền | Chủ IAM: permission test |

Một ma trận đạt yêu cầu khi **có chủ sở hữu và bằng chứng cụ thể cho từng đường**, bao gồm đường không được phép. Nếu còn một kênh “nội bộ” không ai xác định được ai gửi và ai chặn, architecture review chưa hoàn tất.

## 19. ADR mẫu: chọn giao tiếp an toàn giữa API và sandbox

**Bối cảnh:** Ứng dụng xử lý tệp người dùng. Parser chạy trong sandbox nhưng cần gửi kết quả về hệ thống chính. Thiết kế cũ cho parser đọc file host bằng đường dẫn do message chứa và trả về đoạn SQL update metadata trực tiếp.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Dữ liệu khách hàng, DB metadata, secret của API, host filesystem và quyền quản trị |
| **Threat model** | Tệp đầu vào có thể khiến parser thực thi mã trái phép với quyền của process |
| **Bất biến** | Parser không thể đọc/ghi ngoài object được cấp và không thể khiến host thực thi lệnh tùy ý |
| **Phương án A** | Giữ RPC tổng quát `readAnyFile/executeSQL`; dùng socket nội bộ làm bảo vệ |
| **Phương án B** | Object ref theo job, RPC hẹp, xác thực peer, validator kết quả và phân quyền ở API/DB |
| **Quyết định minh họa** | Chọn B; bỏ các phương thức cho phép đường dẫn/lệnh tùy ý |
| **Phạm vi quyền** | Parser chỉ đọc object quarantine theo job, không có DB/IAM credential hoặc egress không cần |
| **Xử lý lỗi** | Result không xác minh được → job lỗi/chờ; không tự nới quyền hoặc cập nhật DB |
| **Đánh đổi** | Cần version contract, mapping job–object, triển khai validator và xử lý retry |
| **Bằng chứng** | Parser giả trả path ngoài phạm vi, job sai tenant, token sai, payload malformed, sandbox bị chiếm giả lập |
| **Rủi ro còn lại** | Lỗi validator chung, credential orchestrator bị lộ, cấu hình storage/host sai; cần audit và kiểm thử độc lập |
| **Owner** | Nhóm API, runtime/sandbox, DB/storage và bảo mật |

Phương án B có thể thêm một bước validator nhưng lại **giảm khả năng** mà process ít tin cậy yêu cầu từ host. Đó là khác biệt giữa “ít network hop” và **ít cơ chế quyền phức tạp, khó kiểm soát**.

## 20. Bài tập tình huống: thiết kế và bảo vệ mọi kênh

Một SaaS quản lý chứng từ có kiến trúc:

```text
Browser -> Public Gateway -> Document API
                              -> Message Queue -> File Parser Sandbox
                              -> Object Storage
                              -> Database
Document API -> Partner webhook callback URL do người dùng nhập
Support tool -> Internal Document API
CI/CD -> IAM, router, network policy
```

Các đặc điểm hiện tại:

- Document API đưa raw access token và `tenant_id` từ client vào message.
- Parser dùng Unix socket gọi `host.readFile(path)` và `host.runSQL(query)`.
- Worker không có quyền DB trực tiếp nhưng có quyền gọi `host.runSQL` với truy vấn tùy ý.
- Object kết quả được đưa vào một bucket cho phép tải qua URL không hạn dùng.
- Callback URL do khách hàng nhập được gọi bằng process có quyền mạng tới control plane.
- Khi policy service timeout, API chuyển sang `ALLOW` để tránh tồn queue.
- Nhân viên hỗ trợ có một endpoint `/internal/documents/{id}` chỉ cần ở mạng private.

### Nhiệm vụ thực hành

1. Vẽ đầy đủ **ranh giới tin cậy** và các luồng dữ liệu, IPC, mạng, hàng đợi, storage và control plane.
2. Chỉ ra tối thiểu **tám** đường có thể vượt boundary trái ý định; phân biệt đường dữ liệu và đường quyền điều khiển.
3. Thiết kế hợp đồng job cho parser: tên thao tác, object ref, nguồn được phép, schema, TTL, scope, quota và trạng thái khi lỗi.
4. Đề xuất thay `readFile(path)` và `runSQL(query)` bằng API hẹp có ràng buộc job/tài nguyên; cho biết bên nào xác minh kết quả.
5. Chỉ ra cách xử lý khi quyền của người dùng bị thu hồi trong lúc job chờ, hoặc message bị replay sau khi job hoàn tất.
6. Thiết kế egress/callback để tránh SSRF, lộ token và gọi đến tài nguyên quản trị nội bộ.
7. Làm rõ cơ chế tải tệp nào phù hợp với quyền hiện hành, thời hạn sử dụng link và yêu cầu thu hồi.
8. Định nghĩa tối thiểu **sáu ca thử phủ định** và bằng chứng PASS/FAIL; có thử token sai audience, dữ liệu sai schema, job giả, timeout và đường API nội bộ.
9. Viết một ADR ngắn chọn phương án triển khai, đánh đổi hiệu năng/khả dụng và rủi ro còn lại.

### Định hướng giải quyết

- **Tách quyền kỹ thuật và quyền nghiệp vụ:** Token người dùng không cần đi vào sandbox nếu có mô hình job có thẩm quyền; service identity của parser không tự cấp quyền sửa DB.
- **Giảm khả năng qua IPC:** API host chỉ nhận thao tác hữu hạn, không nhận SQL/shell/đường dẫn tùy ý; validator gắn response với job và tài nguyên được cấp.
- **Kiểm soát nguồn và thời điểm:** Message có nguồn xác thực, scope, trạng thái, idempotency, hạn dùng và kiểm tra quyền theo chính sách khi thực thi.
- **Giới hạn egress:** Callback không được phép dùng để truy cập control plane hoặc mạng nội bộ; không chuyển credential theo URL client chọn.
- **Bảo vệ storage:** Mặc định private; phát hành quyền tải đúng đối tượng có thời hạn/thu hồi đáp ứng nhu cầu.
- **Fail secure:** PDP timeout hoặc message sai không tạo `ALLOW`; xử lý chờ/lỗi có tín hiệu vận hành.
- **Không tin mạng private:** Endpoint hỗ trợ vẫn yêu cầu danh tính, quyền theo tài liệu, lý do/phạm vi và audit phù hợp.
- **Kiểm tra tác động cuối:** Một request bị từ chối không được đồng thời tạo job, ghi DB, phát URL hoặc đổi IAM ở đường phụ.

## 21. Checklist thiết kế kênh giao tiếp xuyên boundary

- [ ] Đã xác định tài sản, chủ thể, hành động và các boundary mạng, process, tenant, dữ liệu, control plane và nhà cung cấp?
- [ ] Đã kiểm kê cả HTTP/gRPC, queue, IPC, shared memory, file/object, webhook, URL ký, log và đường quản trị?
- [ ] Mọi kênh có **source/destination**, danh tính, quyền, dữ liệu và người sở hữu rõ ràng?
- [ ] Danh tính workload được phân biệt với danh tính người dùng cuối và quyền trên từng hành động/tài nguyên?
- [ ] Không dùng `tenant_id`, `authorized:true`, role hoặc header từ caller như bằng chứng quyền chưa xác minh?
- [ ] Credential có scope, audience, hạn dùng và đường thu hồi phù hợp; không chuyển token quyền rộng tới service không cần?
- [ ] Kênh có schema allowlist, giới hạn kích thước/độ sâu, kiểm tra enum và chính sách tương thích version?
- [ ] IPC/RPC không cho process ít quyền gọi lệnh, SQL, đường dẫn hoặc URL tùy ý bằng đặc quyền của host?
- [ ] Mọi kết quả từ process xử lý đầu vào không tin cậy đều được kiểm tra ngữ nghĩa và ràng buộc đúng job/tài nguyên?
- [ ] Queue có producer/consumer identity, ACL, idempotency, TTL, chống replay và quyền truy cập DLQ phù hợp?
- [ ] Các job chạy trễ xác minh trạng thái và quyền theo yêu cầu nghiệp vụ ở thời điểm sử dụng?
- [ ] File/object trung gian có quyền theo đối tượng, xử lý TOCTOU, bản sao và thời hạn xóa phù hợp?
- [ ] URL ký/capability có nguồn phát hành đúng quyền, phạm vi, hạn dùng và cách đáp ứng cam kết thu hồi?
- [ ] Webhook được xác thực nguồn, chống replay và đối chiếu trạng thái giao dịch; callback bị hạn chế đích và egress?
- [ ] Cross-cell/tenant routing dùng nguồn thuộc tính đáng tin, không cho service A thao tác B ngoài chính sách?
- [ ] Runtime không có quyền sửa IAM, mạng, KMS hoặc cấu hình isolation ngoài nhiệm vụ?
- [ ] Khi timeout, `UNKNOWN/ERROR`, job replay, crash hoặc dependency lỗi, không có fallback mở rộng quyền?
- [ ] Log/trace đủ quan sát nhưng không tạo kênh sao chép raw token, secret hay dữ liệu khách hàng?
- [ ] Các kênh không cần đã được loại; những kênh còn lại có giới hạn bề mặt tấn công và phòng vệ chiều sâu?
- [ ] Đã kiểm thử phủ định bằng danh tính thực tế và đối soát tác động cuối ở DB, queue, storage, IAM, audit?
- [ ] ADR ghi ranh giới, lựa chọn, đánh đổi, rủi ro còn lại, owner và tiêu chí chấp nhận trước go-live?

**Điểm cần nhớ:** *Isolation* không chỉ là tạo các vùng tách biệt, mà là **kiểm soát chặt từng kênh được phép đi qua ranh giới**. Kênh phải xác thực đúng caller, chỉ chở dữ liệu và quyền cần thiết, kiểm tra ngữ cảnh và kết quả ở bên nhận, giới hạn tác dụng phụ, chống replay/TOCTOU và thất bại theo hướng an toàn. Một message nội bộ, Unix socket, URL ký hoặc callback chỉ là công cụ kết nối; nó không tự tạo sự tin cậy. Thiết kế an toàn đặt **least privilege, secure defaults, complete mediation, defense in depth và attack surface reduction** vào cả hai đầu của mọi kênh quan trọng, rồi chứng minh bằng kiểm thử rằng một vùng bị xâm nhập không thể dùng kênh đó để chiếm quyền vùng khác.
