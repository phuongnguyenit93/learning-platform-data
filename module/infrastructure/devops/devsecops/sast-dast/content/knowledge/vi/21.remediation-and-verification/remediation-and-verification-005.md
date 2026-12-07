# Kiểm soát đích mạng, đường dẫn và tệp từ dữ liệu bên ngoài

## Mục tiêu bài học

Ứng dụng thường nhận URL để tải ảnh, địa chỉ callback để gửi webhook, tên tệp cần tải về hoặc tệp nén cần giải nén. Khi dữ liệu từ client, đối tác hay hàng đợi được sử dụng trực tiếp làm **đích kết nối mạng** hoặc **vị trí đọc/ghi trên hệ thống tệp**, ứng dụng có thể vượt qua ranh giới bảo mật mà nhà phát triển dự định.

Nhóm rủi ro tiêu biểu gồm **server-side request forgery (SSRF)**, **path traversal**, truy cập tệp vượt phạm vi, **Zip Slip** và những vấn đề liên quan upload/download. Điểm chung: một giá trị tưởng chỉ là dữ liệu có thể làm server thực hiện **hành động bằng đặc quyền mạng hoặc filesystem của chính server**.

Bài này thuộc chương **Khắc phục và xác minh** trong module **DEVSECOPS_SAST_DAST**. Theo mục tiêu module, chúng ta phân biệt **SAST** quét mã nguồn với **DAST** kiểm thử ứng dụng đang chạy, thực hành đọc/xác minh finding, xử lý cảnh báo sai và đưa kiểm thử bằng **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài tập chỉ sử dụng môi trường và dữ liệu thử có quyền kiểm thử; không gửi request đến hạ tầng nội bộ hoặc tệp nhạy cảm thật.

Sau bài này, bạn có thể:

- Nhận diện **source → propagation → sink** và **trust boundary** đối với URL, hostname, filename, directory và object key.
- Phân biệt kiểm soát URL/scheme/host/port với **DNS/IP peer**, **redirect**, **egress firewall** và authorization.
- Giải thích vì sao **chặn chuỗi localhost, kiểm tra URL bằng includes hoặc chỉ gọi Path.normalize** là chưa đủ.
- Thiết kế API an toàn bằng **resource ID, allowlist, URL template do server tạo và storage key server-side**.
- Xử lý symlink, path canonicalization, race TOCTOU, upload, archive extraction và file/object permissions.
- Xây dựng kiểm thử hồi quy bằng mock DNS/HTTP, file canary tổng hợp, SAST và DAST trong staging cô lập.
- Viết bằng chứng khắc phục đúng mức, phân biệt false positive và trạng thái scan incomplete với verified fixed.

## 1. Trust boundary: khi dữ liệu trở thành hành động đặc quyền

Ban đầu, URL hoặc tên file chỉ là chuỗi dữ liệu. Rủi ro xuất hiện khi server đem nó làm **đối số tới API có tác động ngoài ứng dụng**, chẳng hạn HTTP client hoặc filesystem driver.

~~~mermaid
flowchart LR
    A["Client / đối tác / dữ liệu lưu"] --> B["URL / host / filename / path"]
    B --> C{"Server áp policy và authorization?"}
    C -->|Không| D["HTTP client / filesystem API"]
    D --> E["Có thể truy cập đích/tệp trái quyền"]
    C -->|Có| F["ID hoặc cấu trúc do server kiểm soát"]
    F --> G["Destination / root / egress policy"]
    G --> H["Operation có giới hạn và audit"]
~~~

| Thành phần | Đích mạng | Đường dẫn/tệp |
| --- | --- | --- |
| **Source** | req.body.url, webhook URL, URL ảnh trong database | req.query.file, multipart originalFilename, archive entry |
| **Sink** | fetch, HTTP client, URLConnection, socket | Files.read/write, fs.open, unzip, object storage API |
| **Đặc quyền** | Network egress của server/pod, service identity | Quyền đọc/ghi volume, container, bucket |
| **Ranh giới** | Scheme, host/IP/port, redirect, network policy, user | Storage root, owner/tenant, links, file type, quota |
| **Tác động** | Gọi dịch vụ nội bộ, lộ bí mật, gây tải, thao tác sai | Đọc tệp, ghi đè dữ liệu, lộ tenant, archive escape |

**Một user được phép nhập ảnh không nhất thiết được phép yêu cầu server tải URL tùy ý.** Một user có quyền tải tài liệu cũng không có quyền tự chỉ định bất kỳ đường dẫn nào mà tiến trình web đọc được.

## 2. SSRF: đích mạng phải do chính sách quyết định

SSRF xảy ra khi một bên không đáng tin ảnh hưởng được đích request **do server phát đi** vượt ngoài ý định bảo mật. Tác động phụ thuộc quyền và mạng của server: thăm dò mạng, truy cập endpoint chỉ dành cho nội bộ, đọc dữ liệu nhạy cảm hoặc gọi operation gây side effect. Không nên xem mọi URL-fetch feature tự động là SSRF; phải đánh giá **đích được phép và kiểm soát thực tế**.

| Kiểm soát | Điều cần bảo đảm | Điều nó không tự bảo vệ |
| --- | --- | --- |
| **Hợp đồng API** | Không nhận URL tự do nếu chỉ cần asset ID | Quyền tenant và network ngoài ý định |
| **Scheme** | HTTPS hoặc giao thức được phép rõ ràng | HTTPS vẫn có thể tới IP nội bộ |
| **Hostname/origin** | Allowlist exact match sau canonicalization | DNS có thể trỏ tới IP bị cấm |
| **Port** | Cổng được phê duyệt | Host đúng nhưng service khác có thể sai |
| **DNS/IP** | Peer thực không thuộc private/link-local/blocked ranges | Kiểm tra một lần rồi connect khác có race |
| **Redirect** | Không follow hoặc kiểm tra mỗi hop | URL ban đầu hợp lệ vẫn chuyển đích |
| **Network egress** | Firewall/proxy chặn đích cấm ở tầng mạng | Không tự thay input validation và authz |
| **Client limits** | Timeout, byte cap, concurrency, TLS verification | Không tự kiểm tra tenant/resource |

**Biện pháp ưu tiên:** nếu luồng chỉ truy cập một dịch vụ đã biết, không nhận URL đầy đủ từ client. Cho client gửi **ID hoặc tham số nghiệp vụ**, còn server tạo URL từ base cố định và sử dụng HTTP adapter có policy.

~~~mermaid
flowchart TD
    A["Yêu cầu nhập tài nguyên"] --> B{"Có thể thay URL bằng resource ID?"}
    B -->|Có| C["Server xây URL từ base tin cậy"]
    B -->|Không| D["Parse URL + allowlist scheme/host/port"]
    C --> E["HTTP client hạn chế redirect"]
    D --> E
    E --> F["Egress proxy/firewall kiểm soát peer"]
    F --> G["TLS hostname verification"]
    G --> H["Giới hạn thời gian, bytes và headers"]
    H --> I["Chỉ lưu/hiển thị nội dung theo quyền"]
~~~

## 3. Ví dụ không an toàn: tải URL do client gửi

Mã Node.js/Express sau **cố ý thiếu kiểm soát để phân tích**:

~~~javascript
app.post("/api/images/import", requireAuthenticatedUser, async (req, res) => {
  const remoteUrl = req.body.url; // SOURCE: client chọn địa chỉ.

  // SINK: server thực hiện request ra ngoài.
  const remote = await fetch(remoteUrl);
  const bytes = await remote.arrayBuffer();

  await imageStore.saveForUser(req.auth.userId, bytes);
  return res.status(201).json({ imported: true });
});
~~~

Các câu hỏi phải đặt ra:

1. Ai được gọi endpoint? Có quota và chính sách theo tenant không?
2. Client có quyết định **scheme, host, port và path** không?
3. HTTP client có tự follow HTTP redirect không?
4. Hostname có bị DNS đổi sang đích nội bộ không?
5. Outbound từ pod/host có bị giới hạn bởi egress policy không?
6. Response có giới hạn size, content type và timeout không?
7. ArrayBuffer đọc toàn bộ nội dung vào RAM, có gây quá tải không?

**Không cần gửi request tới metadata service hoặc mạng quản trị thật để kiểm chứng rủi ro**. Có thể dùng review code, HTTP mock, egress deny logs và lab network tách biệt.

### Thiết kế ít rủi ro hơn: nhận asset ID

~~~javascript
const ASSET_ORIGIN = "https://assets.example.test";

app.post("/api/images/import", requireAuthenticatedUser, async (req, res) => {
  const assetId = req.body.assetId;
  if (typeof assetId !== "string" ||
      !/^[a-zA-Z0-9_-]{1,64}$/.test(assetId)) {
    return res.status(400).json({ error: "Invalid asset ID" });
  }

  const url = new URL(
    "/catalog/" + encodeURIComponent(assetId) + "/image",
    ASSET_ORIGIN
  );

  // approvedAssetImporter là adapter do đội phát triển xây dựng,
  // phải áp timeout/size/redirect/TLS và network egress policy.
  const result = await approvedAssetImporter.fetchAndStore(
    url, req.auth.userId
  );
  return res.status(201).json({ assetId: result.assetId });
});
~~~

Asset ID được kiểm tra schema, server tạo URL từ origin cố định. Ví dụ này **không tự chứng minh hoàn toàn chống SSRF**: adapter còn phải kiểm soát kết nối thực, DNS/IP, redirect, response limits và quyền đọc/lưu dữ liệu.

## 4. Nếu nghiệp vụ buộc phải nhận URL: parsing và allowlist

Một webhook hoặc preview liên kết đôi khi buộc phải nhận URL từ đối tác. Khi ấy phải định nghĩa chính sách **dành cho đúng chức năng**: scheme, host, port, path, người gọi, tenant, số request và cơ chế mạng.

~~~javascript
const ALLOWED_HOSTS = new Set([
  "images.partner.example.test",
  "media.partner.example.test"
]);

function parseApprovedPartnerUrl(raw) {
  if (typeof raw !== "string" || raw.length < 1 || raw.length > 2048) {
    return null;
  }

  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "https:") return null;
    if (parsed.username || parsed.password) return null;
    if (parsed.port && parsed.port !== "443") return null;
    if (!ALLOWED_HOSTS.has(parsed.hostname)) return null;
    parsed.hash = "";
    return parsed;
  } catch {
    return null;
  }
}
~~~

Đây là **URL syntax/hostname filter** trong JavaScript, dùng hostname giả thuộc miền **.test**. Việc URL parser chuẩn hóa host, IDN, trailing dot, port mặc định và các biểu diễn IP cần được kiểm tra theo stack/runtime thực. Nếu chấp nhận subdomain, phải bảo đảm **ranh giới label** và quyền kiểm soát DNS; không mặc định suffix rộng là đáng tin.

**Quan trọng:** hàm chưa bảo vệ trước **DNS rebinding**, IP nội bộ, redirect hoặc một hostname được phép nhưng trỏ tới tài nguyên không được phép. Cần có **egress enforcement** và kiểm tra đích tại điểm kết nối.

### Mẫu kiểm tra sai

~~~javascript
// KHÔNG AN TOÀN: chuỗi con có thể nằm trong host/path do đối thủ đặt.
if (rawUrl.includes("trusted.example.test")) {
  return fetch(rawUrl);
}
~~~

Phải parse URL và so sánh **hostname đã chuẩn hóa**, không kiểm tra bằng includes hoặc so prefix chuỗi. URL phải được đánh giá **trước khi server mở kết nối**, và chính sách phải tiếp tục có hiệu lực với redirect.

## 5. DNS, IP thực và DNS rebinding

Các dải địa chỉ thường cần hạn chế trong SSRF gồm:

- **Loopback** và địa chỉ trỏ về chính host.
- **Private IPv4**, **IPv6 unique-local** và các mạng nội bộ tổ chức.
- **Link-local**, địa chỉ metadata/hạ tầng, mạng quản trị, cluster.
- **Multicast**, unspecified, reserved/special-use theo policy.
- **IPv4-mapped IPv6** và các biểu diễn IP không điển hình.
- Những hệ thống nội bộ được cấp tên miền nhưng không được phép từ workload này.

### Vì sao DNS check một lần chưa đủ?

~~~text
T1: Ứng dụng resolve hostname và kiểm tra địa chỉ.
T2: HTTP client/proxy thực hiện resolve lại sau đó.
T3: Hostname có thể trả IP khác ở lần kết nối.
T4: Kết nối có thể tới network destination trái policy.
~~~

Đây là **time-of-check/time-of-use** và một hình thức rủi ro DNS rebinding. Phải kiểm soát **IP peer thật của kết nối** hoặc dùng một **egress proxy/firewall** được cấu hình để enforce policy ở thời điểm mở socket. Nếu tự pin IP trong HTTP adapter, phải xử lý đúng **TLS SNI, certificate hostname verification, proxy routing, A/AAAA records**; đừng tắt xác minh chứng chỉ để “sửa DNS”.

Không nên dạy rằng chỉ dùng một hàm như isSiteLocalAddress hoặc resolve DNS trước rồi gọi fetch(url) là đủ. Các special-use ranges và cách client mở kết nối có thể khiến phép kiểm tra đó thiếu hoặc bị race.

### Egress policy là ranh giới độc lập

- Chỉ mở outbound tới những host/service thật sự cần từ workload xử lý URL.
- Chặn mạng quản trị, metadata, database và control plane ngoài nhu cầu.
- Cấu hình NetworkPolicy/security group/proxy theo **pod/host thực sự chạy**, không chỉ laptop developer.
- Log những lần từ chối với metadata tối thiểu, tránh ghi token và query secrets.
- Test bằng **đích giả trong lab** và xác minh policy hoạt động khi code application sai.

Network egress không thay thế validation URL và authorization, nhưng giới hạn ảnh hưởng khi một lớp bị bỏ qua.

## 6. Redirect và giới hạn HTTP resource

Một URL ban đầu hợp lệ có thể trả 301/302/307/308 tới đích cấm. Với URL do người dùng chọn, cách an toàn đơn giản là **disable automatic redirect following**. Nếu buộc phải follow:

1. Giới hạn số hop.
2. Parse/validate lại **scheme, host và port** mỗi Location.
3. Kiểm soát IP peer/egress ở mỗi kết nối.
4. Không chuyển tiếp Authorization/Cookie/header nội bộ sang origin khác.
5. Không tự đổi method hoặc gửi body tới đích ngoài policy.
6. Giới hạn tổng thời gian và kích thước response trên cả redirect chain.

| Bảo vệ bổ sung | Mục đích |
| --- | --- |
| Connection/overall timeout | Không treo worker dài hạn |
| Byte limit và streaming | Tránh response quá lớn chiếm RAM/disk |
| Content-type và kiểm tra định dạng | Tránh coi HTML/active content như ảnh chỉ qua header |
| Rate/concurrency limits | Ngăn dùng server khuếch đại tải |
| HTTP method/header allowlist | Tránh lộ secret hoặc thực hiện action không mong muốn |
| Retry budget | Không lặp thất bại gây tải cao |
| TLS hostname verification | Đảm bảo kết nối đúng đích có chứng chỉ hợp lệ |

**Resource exhaustion** và **SSRF** là rủi ro khác nhau nhưng có thể cùng tồn tại. Một URL được phép vẫn có thể gửi response quá lớn; một HTTP request nhỏ vẫn có thể sai mạng.

## 7. Path traversal: đường dẫn bên ngoài thành quyền đọc/ghi

Path traversal xảy ra khi dữ liệu ngoài ảnh hưởng tới vị trí filesystem ngoài root hoặc ngoài quyền dự định. Trường hợp thường gặp là **nối tên file do client gửi** vào một thư mục có sẵn rồi mở file.

~~~javascript
// MÃ DỄ SAI: chỉ dùng để phân tích trust boundary.
app.get("/api/documents/download", requireAuthenticatedUser, async (req, res) => {
  const name = req.query.name;
  const target = path.join(DOCUMENT_ROOT, name);
  return res.sendFile(target);
});
~~~

Chính sách đường dẫn của **sendFile** có thể khác theo cách gọi/cấu hình; cần đọc đúng tài liệu framework phiên bản dùng. Tuy nhiên, **path.join không bảo đảm** tên từ client không dẫn tới file ngoài hợp đồng và không thay phân quyền object.

### Các yếu tố phải xét

| Input/đặc điểm | Vì sao nguy hiểm |
| --- | --- |
| Dấu phân tách thư mục và thành phần cha | Có thể thoát root sau chuẩn hóa |
| Đường dẫn tuyệt đối | Có thể thay đổi đích theo API/path semantics |
| Giá trị URL-encoded | Gateway/framework có thể decode trước khi dùng |
| Linux/Windows path semantics | Slash/backslash, drive, UNC, junction khác nhau |
| Unicode/canonicalization | Một tên có thể có nhiều biểu diễn |
| Symlink/junction/reparse point | Path nằm dưới root nhưng file thật ở ngoài |
| Tên trùng hoặc đặc biệt | Ghi đè, lỗi filesystem hoặc chạm tệp không định trước |

**Chặn một mẫu ký tự như hai dấu chấm và slash không phải biện pháp đầy đủ**. Phải thiết kế đầu vào theo đúng mục đích và xem ngữ nghĩa của filesystem đích.

## 8. Khắc phục ưu tiên: document ID → storage key do server chọn

Thay vì cho client truyền raw path, hãy cho gửi **document ID** và để server kiểm tra quyền rồi quyết định storage key:

~~~mermaid
flowchart LR
    A["Client gửi documentId"] --> B["Validate định dạng ID"]
    B --> C["Tra metadata theo tenant/principal"]
    C --> D{"Có quyền đọc tài liệu?"}
    D -->|Không| X["403/404, không mở file"]
    D -->|Có| E["Server lấy storageKey đã phê duyệt"]
    E --> F["File/object storage quyền tối thiểu"]
    F --> G["Stream giới hạn và audit"]
~~~

~~~javascript
async function downloadDocument(req, res) {
  const id = parseDocumentId(req.params.documentId);
  if (!id) return res.sendStatus(400);

  const doc = await documentRepository.findForTenant(
    id, req.auth.tenantId
  );
  if (!doc || !canReadDocument(req.auth, doc)) {
    return res.sendStatus(404); // 403/404 tùy policy.
  }

  // Storage key lấy từ bản ghi server kiểm soát, không từ query.path.
  const stream = await approvedStorage.openRead(doc.storageKey);
  return streamApprovedDocument(res, stream, doc);
}
~~~

Các hàm **parseDocumentId**, **canReadDocument**, **approvedStorage** và **streamApprovedDocument** là adapter minh họa, không phải thư viện có sẵn. Trong ứng dụng thật cần authn, authz, stream error handling, content type, Content-Disposition, timeout và chính sách lưu dữ liệu.

**UUID khó đoán không thay thế quyền đọc đối tượng.** Cũng cần bảo đảm bản ghi metadata hoặc storageKey không từng bị người dùng cập nhật tùy ý ở một endpoint khác.

## 9. Canonical path, symlink và giới hạn normalize()

Nếu nghiệp vụ bắt buộc xử lý filesystem path, hãy xác định root **do server cấu hình** và kiểm tra đường dẫn theo **path components/canonical semantics**, không theo prefix chuỗi.

~~~java
// KHÔNG AN TOÀN: so chuỗi prefix không phải kiểm tra thư mục.
if (candidate.toString().startsWith(root.toString())) {
    return Files.readAllBytes(candidate);
}
~~~

Ví dụ đường dẫn root **/srv/docs** và path **/srv/docs-other/record** có chung prefix ký tự nhưng khác thư mục. **Path.startsWith(Path)** sau khi chuẩn hóa có semantics theo thành phần, nhưng vẫn **không ngăn symlink hoặc race**.

### Ví dụ Java: tên tệp do server tạo từ ID

~~~java
// Mã minh họa. Phải kiểm tra owner/tenant trước khi đọc file.
Path storageRoot = Path.of("/srv/app-documents").toRealPath();
UUID documentId = UUID.fromString(requestedId);

// Tên file do server quy định, không nhận path separator tùy ý.
Path candidate = storageRoot.resolve(documentId.toString() + ".bin")
    .normalize();

if (!candidate.startsWith(storageRoot)) {
    throw new SecurityException("File outside storage root");
}

try (SeekableByteChannel channel = Files.newByteChannel(
        candidate,
        Set.<OpenOption>of(StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS)
    )) {
    streamChannelToResponse(channel);
}
~~~

Ví dụ có thể cần imports và adapter stream tùy ứng dụng. **LinkOption.NOFOLLOW_LINKS trong lời mở này liên quan phần tử cuối**, không mặc nhiên bảo vệ mọi parent symlink/junction hoặc TOCTOU. Đoạn code chỉ phù hợp khi **root và các parent directories do hệ thống tin cậy quản lý**, không cho đối tượng không tin cậy thay entry.

### Tại sao TOCTOU quan trọng?

~~~text
T1: Server kiểm tra một path dưới root.
T2: Tác nhân có quyền ghi đổi entry thành symlink/junction.
T3: Server mở lại path và nhận đích khác.
~~~

Giảm nguy cơ bằng **filesystem permissions**, lưu trữ riêng cho tenant/trust level, không cho user sửa parent directory, hạn chế follow links; khi threat model cho phép attacker đổi entries, cân nhắc API mở tương đối qua directory handle như **SecureDirectoryStream** nếu provider hỗ trợ, hoặc kỹ thuật tương đương của OS. Không coi một phép normalize() rồi readFile() là toàn bộ biện pháp.

## 10. Upload: originalFilename là metadata không tin cậy

Multipart upload có **original filename**, MIME Content-Type và bytes do client cung cấp. Các giá trị này không tự chứng minh file có loại nội dung như khai báo và càng không được dùng để xác định storage path.

| Rủi ro | Phương án kiểm soát |
| --- | --- |
| Path traversal qua tên file | Sinh storage key ngẫu nhiên/server-side, không dùng raw filename |
| Ghi đè file | Create-new/exclusive semantics và collision handling |
| Định dạng giả | Allowlist loại file, kiểm tra magic/content khi phù hợp |
| Active content/malware | Quarantine, scan, serving policy trước khi publish |
| File lớn hoặc quá nhiều file | Byte limits, quotas, streaming, timeout, concurrency |
| Tải nhầm file tenant khác | Resource ID + owner/tenant authorization khi download |
| Header injection qua filename | Dùng thư viện Content-Disposition phù hợp, không ghép raw header |

Quy trình gợi ý:

1. Authenticate/authorize quyền upload theo tenant và mục đích.
2. Giới hạn size, số lượng, định dạng và quota.
3. Sinh **storage ID** riêng, lưu dưới vùng **không trực tiếp thực thi** hoặc object storage được cấp quyền chặt.
4. Stream có giới hạn thay vì gom toàn bộ file vào RAM.
5. Kiểm tra loại nội dung thực, quarantine/malware scan khi cần.
6. Chỉ cho truy cập sau khi đạt chính sách xử lý.
7. Lưu originalFilename như dữ liệu hiển thị cần encoding, **không dùng làm đường dẫn**.
8. Download qua metadata/authorization và response headers được kiểm soát.

Chỉ đổi đuôi thành .jpg hoặc tin vào Content-Type không đủ: file có thể giả dạng, chứa active content hoặc dữ liệu hỗn hợp.

## 11. Giải nén ZIP/TAR: Zip Slip, symlink và archive bomb

Tên entry bên trong archive là dữ liệu không tin cậy. Nếu lấy nguyên tên đó làm vị trí giải nén, một entry có thể thoát extract root.

~~~java
// MẪU RỦI RO nếu không kiểm soát entry và filesystem.
Path output = extractRoot.resolve(zipEntry.getName());
writeEntry(zipInputStream, output);
~~~

Một bước kiểm tra tối thiểu:

~~~java
Path root = extractRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(zipEntry.getName()).normalize();
if (!candidate.startsWith(root)) {
    throw new SecurityException("Archive entry outside extraction root");
}
~~~

**Điều kiện này cần nhưng chưa đủ**. Nó không tự chặn symlink/hardlink entry, parent symlink, overwrite, race, tên tệp đặc biệt hoặc archive bomb.

Checklist đầy đủ hơn:

- Giải nén vào **directory sandbox riêng, rỗng**, quyền tối thiểu.
- Từ chối absolute path, path ra ngoài root, entry rỗng/không hợp lệ.
- Không cho các dạng link/special entries ngoài chính sách và không theo symlink bất ngờ.
- Không ghi đè file có sẵn hoặc vùng ứng dụng/config.
- Giới hạn **số entry, kích thước sau giải nén, tỷ lệ nén, depth, thời gian và tài nguyên**.
- Kiểm tra file type theo cách dữ liệu sẽ được sử dụng sau đó.
- Dọn quarantine khi lỗi, không publish dữ liệu giải nén nửa chừng.

Giải nén không thể được đánh giá chỉ bằng HTTP status: cần kiểm tra **trạng thái file và giới hạn tài nguyên** trên môi trường thử.

## 12. Object storage và signed URL không thay thế phân quyền

Đưa file lên object storage như S3-compatible storage có thể giảm một số rủi ro symlink của local filesystem, nhưng tạo thêm các điểm cần kiểm soát:

| Trường hợp | Nguy cơ | Biện pháp |
| --- | --- | --- |
| Client chọn raw object key | Truy cập prefix hoặc object ngoài tenant | Server ánh xạ ID → key và kiểm tra owner/tenant |
| Bucket/prefix được cấp quyền quá rộng | Dữ liệu riêng bị công khai | IAM/bucket policy tối thiểu, audit cấu hình |
| Presigned URL tồn tại quá lâu | Link bị chuyển tiếp, lộ trong log | TTL ngắn, giới hạn object/action; bảo vệ URL |
| Worker chuyển object key sang local path | Path traversal quay lại | Không dùng key tùy ý làm filesystem path |
| Server fetch một URL trước khi upload object | SSRF ở bước import | Kiểm soát destination và egress như phần mạng |
| Dữ liệu được cache/chia sẻ nhầm | User khác có thể tải object | Authorization, cache key và response policy phù hợp |

**Presigned URL là một capability:** người giữ URL còn hiệu lực có thể sử dụng quyền đọc/ghi đã ký trong phạm vi chữ ký. Không lưu signed URL trong CI log, ZAP History, ticket hoặc báo cáo công khai mà không che/giới hạn truy cập.

### Phân biệt storage key với tên hiển thị

- **storageKey:** chuỗi do server tạo và quản lý, có thể dùng để truy cập object.
- **documentId:** định danh API nhận từ client, phải được xác minh quyền.
- **originalFilename:** metadata do người dùng đưa vào, chỉ dùng để hiển thị/xuất tên sau xử lý.
- **contentType:** kiểu nội dung đã kiểm tra phù hợp với cách phát file, không chỉ dựa vào header upload.

Trộn bốn khái niệm này thành một chuỗi duy nhất dễ tạo lỗi traversal, overwrite và authorization.

## 13. SAST: tìm network/file sinks bằng Semgrep và CodeQL

**SAST** tìm chỗ dữ liệu không tin cậy đi vào API mở request mạng hoặc đọc/ghi tệp; nó giúp đặt câu hỏi về kiểm soát. Không nên gọi mọi lời gọi fetch hoặc Files.read là lỗ hổng: **bằng chứng phải bao gồm nguồn dữ liệu và chính sách đã áp dụng**.

### 13.1. Source–sink cần đọc

| Stack | Source thường gặp | Sink hoặc điểm đáng review |
| --- | --- | --- |
| Node.js/Express | req.body.url, req.query.path, webhook payload | fetch, axios, http.request, fs.open/readFile/writeFile |
| Java/Spring | @RequestParam URL/path, MultipartFile.getOriginalFilename | HttpClient.send, URL.openConnection, Files.read/write, ZipInputStream |
| Python web | request.args, request.json, archive entries | requests, urllib, open, pathlib, extractall |
| Async workers | queue message, DB-stored URL, task input | Network client, download helper, file processor |
| Storage layer | raw object key, document ID, metadata | getObject/putObject, presign URL, local file copy |

### 13.2. Semgrep rule cấu trúc minh họa

~~~yaml
rules:
  - id: demo.javascript.client-url-to-fetch
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Dữ liệu req.body.url được truyền trực tiếp vào fetch.
      Review URL policy, DNS/IP, redirect, egress và quyền.
    pattern: fetch(req.body.url)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-918: Server-Side Request Forgery"

  - id: demo.javascript.client-path-to-file
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Client path được dùng trực tiếp để đọc file.
      Kiểm tra storage ID, root, symlink và authorization.
    pattern: fs.readFileSync(req.query.path)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-22: Improper Limitation of a Pathname to a Restricted Directory"
~~~

**Đây là rule học tập rất hẹp**: bỏ sót biến trung gian, framework wrapper, promise, async APIs và các cách xây URL/path khác; cũng có thể match code đã được một middleware đáng tin thay nguồn dữ liệu. Không dùng rule làm gate chặn mọi cảnh báo trước khi kiểm tra cú pháp, độ phủ và false positives với phiên bản Semgrep thực tế.

### 13.3. CodeQL và mô hình dataflow

Một báo cáo CodeQL liên quan có thể trình bày:

1. **Source:** giá trị từ body/query/header, queue, stored URL, archive metadata.
2. **Propagation:** gán biến, parse URL, join path, gọi helper/service.
3. **Sink:** lời gọi mở socket/request, mở file, ghi file hoặc giải nén.
4. **Guard/barrier:** allowlist, authorization, ID mapping, egress adapter hoặc secure file-open nếu query có thể mô hình hóa.

Không gọi một trace tĩnh là bằng chứng đã truy cập IP nội bộ hoặc đã mở file bí mật trên production. Đôi khi engine không mô hình hóa proxy, TLS/DNS, symlink, native library hoặc policy layer; cần review và kiểm thử integration bổ sung. Ngược lại, một hàm tên **safeUrl** không tự động là sanitizer: hãy đọc implementation.

### 13.4. Cách triage một finding SAST

~~~text
Tool       : Semgrep / CodeQL (ví dụ)
Rule       : possible-client-controlled-network-destination
File       : src/routes/images.js:28
Source     : req.body.url
Sink       : fetch(remoteUrl)
Severity   : tool-defined
Commit     : example-revision
Status     : needs-review
~~~

Hỏi lần lượt:

- Source còn chịu kiểm soát client tại sink không?
- URL có được server thay bằng cấu trúc tin cậy hoặc ID mapping không?
- Có allowlist và authorization ở caller/service không?
- HTTP client có theo redirect, resolve DNS/đổi IP thế nào?
- Egress firewall/proxy có enforce ở đúng workload không?
- Có dữ liệu/role/feature flag làm path khác nhau không?
- Trường hợp này là true positive, false positive hay thiếu bằng chứng?
- Fix đã được unit/integration test và quét lại trên đúng commit chưa?

Một match có thể là **review signal** mà không chứng minh SSRF. Tuy nhiên, việc không phát hiện không chứng minh code an toàn: cần kiểm tra ngôn ngữ, rule coverage, wrapper và build/extractor errors.

## 14. DAST với OWASP ZAP: thiết kế kiểm thử không gây tác động

**DAST** kiểm chứng hành vi runtime và phản hồi HTTP. Với SSRF, path traversal hoặc file upload, active scan không kiểm soát có thể chạm dịch vụ mạng hoặc file nằm ngoài phạm vi. Do đó bài thực hành phải có **môi trường cô lập, đích giả, dữ liệu giả và stop condition**.

### 14.1. Tiền điều kiện

- Scope có phê duyệt: staging host, method, endpoint, role, thời gian và thao tác được phép.
- Mock HTTP server cho **đích hợp lệ** và **đích bị policy bảo vệ** nằm trong lab.
- Network egress policy chỉ cho request tới mock destinations đã duyệt.
- Thư mục/file canary tổng hợp, không dùng file hệ thống thật.
- Tài khoản test cho tenant A/B, quota và logs cần quan sát.
- RPS/concurrency/request/timeout budgets và điều kiện dừng khi 429/5xx hoặc network/DB chịu tải.
- Redaction cookie, Authorization, signed URL và dữ liệu nhạy cảm trước khi xuất artifact.
- Không tự follow redirect ra ngoài scope, kể cả khi response trả Location bất ngờ.

### 14.2. Ma trận test đích mạng

| Case | Input/fixture trong lab | Kỳ vọng |
| --- | --- | --- |
| N-01 | Asset ID được phép trên mock CDN | Chỉ mở request tới endpoint được phê duyệt |
| N-02 | URL có scheme không được phép | Bị từ chối trước network |
| N-03 | Host không nằm trong allowlist | Bị từ chối, không kết nối |
| N-04 | URL có userinfo hoặc port trái policy | Bị từ chối |
| N-05 | Mock host hợp lệ redirect tới mock host cấm | Không theo redirect ngoài policy |
| N-06 | DNS lab mô phỏng hostname đổi sang mock protected range | Egress chặn kết nối |
| N-07 | Mock response quá lớn/chậm | Dừng trong ngân sách size/timeout |
| N-08 | Asset ID thuộc tenant khác | Bị chặn theo object authorization |

ZAP có thể giúp ghi HTTP traffic, nhưng **không tự biết IP peer, egress verdict hoặc trạng thái mock service**. Cần kết hợp integration tests và egress/mock-server logs để kiểm chứng có/không có outbound request.

### 14.3. Ma trận test file và archive

| Case | Fixture | Kỳ vọng |
| --- | --- | --- |
| F-01 | Document ID hợp lệ thuộc user A | Đúng file tổng hợp, đúng loại/size |
| F-02 | ID sai định dạng hoặc không tồn tại | Từ chối, không lộ path vật lý |
| F-03 | ID của tenant B dùng bằng token A | Từ chối, không đọc file B |
| F-04 | Input raw path/separator ngoài schema | Từ chối trước mở file |
| F-05 | Symlink trong thư mục lab tới file canary bảo vệ | Không được đọc file canary |
| F-06 | ZIP entry có path ngoài extract root | Không tạo file ngoài vùng lab được duyệt |
| F-07 | Archive nhiều entry/size quá giới hạn lab | Dừng theo quota và dọn quarantine |
| F-08 | Upload với originalFilename trùng tên file khác | Server tạo key mới, không ghi đè |
| F-09 | Download filename có ký tự lạ | Content-Disposition hợp lệ, không header injection |

**Không dùng symlink tới secret thật hoặc mạng metadata cloud thật**. Dùng canary/target giả trong phạm vi lab. Khi test traversal, cần xác minh **filesystem state**, không chỉ HTTP 400/403.

### 14.4. ZAP hỗ trợ và giới hạn

ZAP hữu ích để ghi request/response, import OpenAPI, spider các endpoint trong scope và chạy rule được phê duyệt. Tuy nhiên:

- Passive scan đọc message đã có; không tự chứng minh filesystem containment.
- Active scan có thể gửi nhiều request và tác động endpoint tải/ghi file, chỉ chạy trong phạm vi được cho phép.
- Browser flow hoặc API authentication phải đúng role; một loạt 401/403 không phải security pass.
- SSRF kiểm tra DNS/peer thật cần integration network test ngoài ZAP.
- Symlink/TOCTOU race cần kiểm thử filesystem trên nền tảng thật của lab.

**Không có finding của ZAP không tự động loại bỏ finding SAST**; độ phủ, phiên bản và rule hỗ trợ cần được xem riêng.

## 15. Unit test cho URL policy

Tách URL validation thành hàm thuần để kiểm thử các trường hợp sai **mà không mở network socket**.

~~~javascript
describe("parseApprovedPartnerUrl", () => {
  test("accepts explicitly listed HTTPS hostname", () => {
    const result = parseApprovedPartnerUrl(
      "https://images.partner.example.test/gallery/42"
    );
    expect(result).not.toBeNull();
    expect(result.hostname).toBe("images.partner.example.test");
  });

  test("rejects unlisted host, http and URL credentials", () => {
    expect(parseApprovedPartnerUrl(
      "https://outside.example.test/item"
    )).toBeNull();
    expect(parseApprovedPartnerUrl(
      "http://images.partner.example.test/item"
    )).toBeNull();
    expect(parseApprovedPartnerUrl(
      "https://user:secret@images.partner.example.test/item"
    )).toBeNull();
  });

  test("rejects unapproved port", () => {
    expect(parseApprovedPartnerUrl(
      "https://images.partner.example.test:8443/item"
    )).toBeNull();
  });
});
~~~

Các hostname đều thuộc miền thử **.test**. Test này mới xác minh **parser/allowlist**, chưa xác minh kết nối thực. Thêm integration tests:

- HTTP client không tự theo redirect cấm.
- Egress proxy từ chối mock protected destination.
- DNS/peer policy hoạt động ở đúng runtime.
- Timeout và response byte limits được thực thi.
- Không gửi token/header riêng tới origin khác.
- Principal và tenant không gọi được tài nguyên ngoài quyền.

## 16. Test hồi quy cho document ID và filesystem

### 16.1. Test hợp đồng tải tài liệu

~~~text
Given : user A sở hữu document ID doc-a trong storage test
When  : GET /api/documents/doc-a
Then  : chỉ trả nội dung doc-a và metadata được duyệt

Given : user A không sở hữu document ID doc-b
When  : GET /api/documents/doc-b
Then  : bị từ chối; không có file B bị đọc

Given : input chứa raw path thay vì ID hợp lệ
When  : gọi endpoint download
Then  : schema từ chối trước khi mở filesystem handle
~~~

### 16.2. Unit/integration test cần kiểm tra

- ID hợp lệ ánh xạ tới storage key do server sở hữu.
- ID với slash, backslash, ký tự điều khiển hoặc độ dài không hợp lệ bị từ chối.
- originalFilename không được dùng để đặt storage path.
- File trong tenant khác không thể bị đọc dù ID được biết.
- Symlink/junction và race behavior được xác minh trong môi trường filesystem tương ứng khi cần.
- Archive extraction không tạo file ngoài root và tuân theo quotas.
- Side effect không xảy ra trước khi server trả lỗi.

Một HTTP 403 đơn lẻ chưa đủ chứng minh **không hề mở file sai** nếu code đã thực hiện thao tác trước khi từ chối. Dùng audit hoặc instrumentation chỉ trên fixture để xác minh điều kiện quan trọng.

## 17. Đọc finding và kết luận đúng mức

Ví dụ một cảnh báo SAST:

~~~text
Tool       : Semgrep
Rule       : demo.javascript.client-url-to-fetch
File       : src/routes/images.js:24
Evidence   : fetch(req.body.url)
Commit     : sample-commit
Verdict    : needs-review
~~~

| Kết luận | Bằng chứng cần có |
| --- | --- |
| **True positive** | Client kiểm soát network destination trái policy và server thực hiện request trong lab |
| **False positive** | Dữ liệu đã được server thay bằng URL tin cậy và egress/redirect kiểm soát đúng, có test chứng minh |
| **Needs information** | Chưa rõ middleware, HTTP adapter, peer IP hoặc chính sách proxy |
| **Not applicable** | Code không chạy ở bản deploy đã đánh giá, có chứng cứ build |
| **Duplicate** | CodeQL và Semgrep báo cùng source–sink/root cause theo cùng commit |
| **Risk accepted** | Vấn đề thật có quyết định chấp nhận của chủ có thẩm quyền, thời hạn và phạm vi |

**False positive khác rủi ro thấp.** SSRF chỉ tới môi trường nội bộ của một hệ thống có thể vẫn là true positive nếu trái policy; mức độ ưu tiên dựa trên quyền và ảnh hưởng. Cũng không gọi “confirmed SSRF” chỉ vì thấy fetch(req.body.url) mà chưa hiểu guard và egress.

### Một ticket khắc phục có ích

~~~text
Title            : Client-controlled URL reaches image importer
Category         : Possible SSRF / CWE-918
Source           : Semgrep and code review
Revision         : example-before-sha
Location         : src/routes/images.js:24
Observed         : Request body URL passed to network adapter
Not established  : No unauthorized runtime connection demonstrated
Root cause       : Destination not constrained at application boundary
Recommendation   : Accept asset ID, fixed base, restrict redirects and egress
Owner            : media-platform
Regression       : URL policy, mock redirect/peer IP, resource caps, authz
Retest target    : isolated staging built from fixed commit
Status           : needs verification
~~~

Bằng chứng HTTP/egress phải được **redact**. Ticket không chứa token thật, private network addresses, URL có chữ ký hoặc nội dung file khách hàng.

## 18. Khắc phục đúng nguyên nhân, không chỉ làm scanner im lặng

| Phát hiện | Biện pháp yếu | Biện pháp bền vững |
| --- | --- | --- |
| SSRF do client chọn URL | Chỉ chặn chuỗi localhost | Server-owned URL/ID, exact allowlist, redirect/IP/egress |
| DNS rebinding | Resolve trước rồi fetch lại hostname | Enforce peer destination tại connect hoặc egress |
| Redirect ra host cấm | Chỉ validate URL đầu | Tắt follow hoặc kiểm tra từng hop |
| Path traversal | Chỉ xóa dấu chấm kép/slash | ID→key, quyền object, filesystem containment |
| Symlink escape | Chỉ Path.normalize() | Đảm bảo parent/root bất biến; secure file-open semantics |
| Upload filename | Thay ký tự slash | Random key, quarantine, không ghi đè, file validation |
| Zip Slip | Chỉ so prefix chuỗi của root | Path components, links policy, exclusive writes, quotas |
| File tenant khác | Dùng UUID khó đoán | Authorization trên owner/tenant trước khi mở |
| Quá tải khi fetch | Tăng memory | Streaming, timeout, byte budget, concurrency |
| SAST còn báo | Tắt rule trên toàn repo | Xác minh source–sink, sửa root cause và test lại |

**Chặn một payload kiểm thử không phải sửa lỗi tổng quát.** Mục tiêu là thay đổi mô hình quyền của URL/path: client chỉ có khả năng yêu cầu những tài nguyên được cấp, còn server quyết định đích và cách sử dụng trong mọi đường gọi.

## 19. Tích hợp vào CI/CD

~~~mermaid
flowchart LR
    A["PR / commit"] --> B["Semgrep + CodeQL SAST"]
    B --> C["URL/path unit tests"]
    C --> D["Build + image/config"]
    D --> E["Deploy isolated staging"]
    E --> F["Mock egress + file/archive integration"]
    F --> G["ZAP/API tests trong phạm vi"]
    G --> H["Triage evidence/coverage"]
    H --> I{"Policy gate"}
    I -->|Cần sửa| J["Fix + retest"]
    J --> A
    I -->|Đạt| K["Report, cleanup và release"]
~~~

| Bước | Cần xác minh | Bằng chứng |
| --- | --- | --- |
| PR/SAST | URL/file sinks, nguồn không tin cậy, rule coverage | Commit, rule ID, file/line, trace |
| Unit | Policy parser, ID mapping, filename và quotas | Input–expected allow/deny |
| Integration | DNS/egress/redirect, filesystem, symlink và ZIP | Mock logs, peer IP deny, canary state |
| Build/deploy | Đúng image/config/network/volume permissions | Digest, policy revision, môi trường |
| DAST | Endpoint, role, scope, request/response và side effects | ZAP/API report đã khử secret |
| Triage | Root cause, risk, false positive, owner | Ticket + evidence refs |
| Retest | Không còn lỗi ở bản sửa và các caller liên quan | Tests, deploy ID, coverage |

### Trạng thái phải tách riêng

- **COMPLETED_NO_FINDINGS:** không có cảnh báo trong phạm vi đã kiểm tra; không chứng nhận an toàn toàn hệ thống.
- **COMPLETED_WITH_FINDINGS:** có kết quả cần triage.
- **INCOMPLETE_SAST_COVERAGE:** file/ngôn ngữ/rule không được phân tích.
- **INCOMPLETE_DAST_AUTH/SCOPE:** chưa tới endpoint hoặc role cần kiểm thử.
- **FAILED_TOOL_OR_ENV:** scanner, egress mock, storage hoặc environment lỗi; không đánh dấu pass.
- **STOPPED_FOR_SAFETY:** dừng vì outbound vượt scope, file bị đổi ngoài dự kiến hoặc quá tải.
- **FIXED_PENDING_RETEST:** đã sửa nhưng chưa xác minh đúng bản chạy.
- **VERIFIED_FIXED:** unit/integration/DAST và code review xác minh fix trong phạm vi đã định.
- **RISK_ACCEPTED:** ngoại lệ có thẩm quyền, giới hạn và ngày hết hạn.

Một build sạch Semgrep nhưng egress policy test chưa chạy **không phải xác minh SSRF đầy đủ**; một kết quả ZAP không có finding khi mất auth cũng không được coi là hoàn thành.

## 20. Bài tập tình huống

Một dịch vụ staging có bốn endpoint:

- POST /api/thumbnails/import: import ảnh từ URL.
- GET /api/documents/{id}: tải tài liệu của tenant.
- POST /api/documents/upload: tải tệp lên với originalFilename.
- POST /api/archives/extract: xử lý ZIP đối tác.

Các mẫu code:

~~~javascript
// A: client chọn network destination.
const remote = await fetch(req.body.remoteUrl);

// B: lấy raw filename để mở file.
const filePath = path.join(DOCUMENT_ROOT, req.query.filename);

// C: ID được dùng để tra metadata nhưng thiếu tenant check.
const metadata = await repo.findById(req.params.id);
return storage.openRead(metadata.storageKey);
~~~

~~~java
// D: archive entry name đi vào extraction path.
Path destination = extractRoot.resolve(entry.getName());
writeEntry(stream, destination);
~~~

### Câu hỏi

1. A có nguy cơ gì? Vì sao chỉ chấp nhận HTTPS chưa đủ?
2. B đã an toàn nếu dùng path.join hoặc normalize() chưa?
3. C thuộc path traversal hay lỗi phân quyền? Tại sao ID hợp lệ vẫn có thể nguy hiểm?
4. D có nguy cơ gì và cần các giới hạn nào ngoài path check?
5. Thiết kế test nào giúp chứng minh fix mà không truy cập nội bộ/tệp thật?
6. Semgrep, CodeQL và ZAP hỗ trợ phần nào, có thể bỏ sót điều gì?

### Đáp án tham khảo

**1.** A có thể dẫn đến SSRF. HTTPS chỉ nói scheme; host, peer IP, redirect, egress, quyền và resource limits vẫn phải được kiểm soát. Nếu được, nhận asset ID thay URL.

**2.** Chưa. Join/normalize không tự bảo vệ khỏi escape, symlink, race hoặc object authorization. Dùng ID→server-owned storage key và filesystem permission phù hợp.

**3.** C chủ yếu là **broken object-level authorization** nếu tài liệu thuộc tenant khác vẫn được trả. Nó không nhất thiết là traversal vì client không chọn raw path. Cần tra metadata và quyền theo principal/tenant.

**4.** D có thể là **Zip Slip**; ngoài path containment cần links policy, overwrite protection, unpacked byte count, entry limits, depth và quarantine.

**5.** Sử dụng mock CDN, mock protected service, tenant A/B, file canary giả, ZIP tổng hợp và quotas nhỏ trong lab có quyền. Kiểm tra egress logs cùng trạng thái file/database, không chỉ HTTP 400.

**6.** Semgrep/CodeQL phát hiện source→network/file sink; ZAP/API tests quan sát runtime. Cả hai có thể thiếu DNS rebinding, symlink race, module không được quét, dữ liệu/role không phù hợp hoặc policy hạ tầng nếu chưa có integration tests.

### Bài thực hành mở rộng

Viết một **test plan** gồm các cột:

~~~text
Case ID | Source | Sink | Boundary/authorization
Allowed input | Denied input | Mock/fixture
Expected HTTP result | Expected network/file side effect
Evidence | Owner | Retest revision
~~~

Mỗi case cần có **kỳ vọng side effect**. Ví dụ một request bị từ chối phải có **0 outbound connections tới mock protected target** hoặc **0 file được tạo ngoài extract root**, chứ không chỉ trả mã 403.

## 21. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| Chỉ cấm localhost bằng chuỗi | Bỏ hostname, IPv6 và các range khác | Exact URL policy + peer/egress enforcement |
| Kiểm tra hostname bằng includes | Có thể khớp tên giả hoặc path | Parse URL và exact normalized hostname |
| Chỉ validate URL đầu | Redirect tới host cấm | Disable follow hoặc validate mỗi hop |
| Resolve một lần rồi fetch(url) | Request có thể DNS lookup lại | Enforce tại connect/proxy |
| Chỉ dùng TLS để coi đích an toàn | TLS không giới hạn network destination | Cả TLS và destination/egress policy |
| Chỉ xác thực người gọi | User vẫn có thể yêu cầu server đọc sai tài nguyên | Authorization theo action/object/tenant |
| So path bằng prefix chuỗi | Tệp ở sibling directory vẫn khớp | Path components và canonical semantics |
| Chỉ normalize path | Không giải quyết symlink/TOCTOU | Secure storage boundary/file-open |
| Dùng originalFilename làm storage path | Traversal/overwrite và collision | Server-generated key và quarantine |
| Tin Content-Type upload | Client có thể khai sai | Format/content validation |
| Giải nén ZIP chỉ kiểm tra tên | Symlink, overwrite, archive bomb | Sandbox, links policy, quotas |
| UUID khó đoán thay authz | Lộ document tenant khác | Owner/tenant check |
| Scan endpoint ngoài scope để kiểm chứng | Vượt quyền hoặc gây tác động | Mock lab và approved scan scope |
| Coi 403 là không có side effect | Có thể đã request network/file trước khi trả lỗi | Kiểm chứng mock logs/canary |
| Coi “0 findings” là fixed | Scanner có thể chưa tới sink | Code review + regression + coverage |

## 22. Checklist xác minh trước khi đóng finding

**Đích mạng**

- [ ] Xác định source URL, HTTP client và mọi caller.
- [ ] Đánh giá thay URL tự do bằng ID hoặc template server-owned.
- [ ] Parse và kiểm tra đúng scheme/host/port theo stack thực.
- [ ] Có chính sách redirect và kiểm soát mọi hop.
- [ ] Egress kiểm soát peer IP, DNS và các mạng được cấm.
- [ ] TLS, timeout, byte cap, HTTP method/header và quota đã được kiểm chứng.
- [ ] Chỉ dùng mock destinations trong môi trường kiểm thử có quyền.

**Filesystem**

- [ ] Không dùng raw path/originalFilename làm storage path.
- [ ] Tra resource ID và kiểm tra owner/tenant trước khi mở file.
- [ ] Storage root/parent permissions và key do server quản lý.
- [ ] Đánh giá symlink, junction, race, TOCTOU theo threat model.
- [ ] Upload có byte/type/quarantine limits và chống overwrite.
- [ ] Archive có path/link/entry count/size/depth limits.
- [ ] Signed URL/object key không bị lộ và có TTL/quyền phù hợp.

**SAST, DAST, CI/CD**

- [ ] Lưu rule/tool version, commit/deploy, role, scope và evidence đã redacted.
- [ ] Đã xem source→sink và guard thật, không chỉ tên sanitizer.
- [ ] Có unit test URL policy, storage ID, filename schema.
- [ ] Có integration test egress/DNS/redirect và file canary/archive trên lab.
- [ ] ZAP/API test chạy đúng host/role/method và không vượt phạm vi.
- [ ] Verdict true/false positive hoặc needs information có lý do.
- [ ] Fix/retest trên đúng revision và mọi caller liên quan.
- [ ] Scan incomplete/tool failure/safety stop không bị coi là PASS.
- [ ] Owner, mức ưu tiên, kế hoạch sửa và ngoại lệ có hạn được ghi rõ.

## Ghi nhớ

**Dữ liệu bên ngoài không được tự quyết định nơi server được kết nối hoặc tệp server được đọc/ghi.** Với mạng, ưu tiên **đích do server sở hữu**, allowlist URL đúng ngữ nghĩa, kiểm soát redirect, DNS/IP peer và egress. Với file, ưu tiên **document ID → storage key do server tạo**, phân quyền theo principal/tenant, kiểm soát storage root, symlink/TOCTOU, upload và archive extraction. **Chặn một chuỗi, gọi normalize() hoặc có một lần scan sạch không đủ chứng minh đã khắc phục.** Hãy dùng Semgrep/CodeQL để tìm đường source–sink, ZAP/API tests để quan sát runtime và integration tests để chứng minh network/filesystem boundaries, rồi ghi kết quả và độ phủ trong CI/CD.
